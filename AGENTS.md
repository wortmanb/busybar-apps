# busybar-apps

Community app gallery for BUSY Bar. Share your 72x16 LED apps via pull request.

## Language policy (HCB-455)

* **Prefer Go or Rust over Python wherever possible.** Write new services, CLIs, tools, scripts, and libraries in Go or Rust by default. Choose Python only for a concrete reason: a small change inside an existing Python codebase, a required library/SDK with no viable Go/Rust equivalent, or a task that explicitly requires Python. State that reason in your task update.
* **Existing Python code:** keep small fixes and features in Python; do not rewrite opportunistically.
* **Large or involved enhancements:** when an enhancement to a Python codebase is suitably large, consider migrating that codebase (or the affected component) to Rust as part of the work. Never start a migration on your own. Propose it with scope and a time estimate, and get explicit Board confirmation first (via Pythagoras, VP Engineering), especially when the timeline is short.

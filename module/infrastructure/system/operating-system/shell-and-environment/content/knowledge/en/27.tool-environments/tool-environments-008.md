# `.env` Files and the Requirement for a Configuration Loader

You create a file named `.env` in your project directory:

~~~dotenv
APP_PORT=8080
APP_MODE=development
LOG_LEVEL=info
~~~

Yet when you open a terminal and run:

~~~bash
printf '%s\n' "${APP_PORT-<unset>}"
~~~

the output is `<unset>`. The reason is not necessarily a malformed file or missing OS permissions: **a `.env` file does not automatically turn into environment variables simply by existing**. An **active component must read, parse, and apply the configuration**—such as a dotenv library, a runtime flag, a framework, a container launcher, or an explicit step in a shell script.

The lesson **"`.env` Files and the Requirement for a Configuration Loader"** belongs to the **Tool Environments** chapter in the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The module helps learners master shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, and exit codes; write scripts, control processes, configure `PATH`, and distinguish Bash from PowerShell. Here, the focus is **the path of configuration from file to the right process**: file bytes → parser/loader → environment or config object → application consuming those values.

> **Foundational principle:** `.env` is not a universal operating system standard and is not automatically loaded by Bash, CMD, PowerShell, or arbitrary applications. Syntax, precedence, and whether entries become environment variables depend on **the specific component reading the file**. Never run `source .env` or build a naive `=`-splitting parser for arbitrary `.env` files, especially when files come from untrusted sources.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain that `.env` is a text-based configuration convention, not an automatic operating system feature.
- Distinguish **configuration file**, **process environment**, **shell variable**, **exported variable**, and **application settings object**.
- Trace the data flow: `.env` file → parser/loader → process → child process.
- Identify **who** loads `.env`: shell, runtime, library, framework, Compose/container launcher, or script.
- Distinguish common dotenv syntax from shell syntax and recognize non-portable constructs.
- Explain why `VAR=value` in a file does not automatically appear when inspecting `env` or `$env:VAR`.
- Understand per-process scope and how child processes inherit environment at creation time.
- Explain why a child program cannot directly mutate an already-running parent process's environment.
- Distinguish **loading variables into process environment** from **parsing a file into a configuration object**.
- Check `cwd`, file paths, hidden dotfiles, and loader file-discovery rules.
- Understand precedence among existing environment variables, `.env` files, CLI arguments, defaults, and secret managers.
- Use Python `python-dotenv` and Node.js `dotenv` properly when installed as dependencies.
- Understand support boundaries of native `--env-file` flags in supporting runtime versions.
- Distinguish Docker Compose `.env` for interpolation from `env_file` for injecting container variables.
- Distinguish variable loading in CMD, PowerShell, and POSIX shells without mixing their syntaxes.
- Avoid pitfalls with quoting, spaces, `#`, `$`, expansion, line endings, and encoding.
- Prevent leaking secrets through Git, logs, process environments, crash reports, or CI pipelines.
- Build safe config checks that avoid printing raw sensitive values.
- Identify loaders, missing variables, fallbacks, boolean/numeric types, and config errors in practice.
- Diagnose "file exists yet app ignores it," "loader ran yet variable is missing," and "env changed yet app uses old value."
- Complete practical scenarios, exercises with answers, and checklists.

## 2. Four Distinct Layers to Separate

~~~mermaid
flowchart LR
    A[".env file on filesystem"] -->|"parser reads bytes/text"| B["Loader or config library"]
    B -->|"applies per API"| C["Process environment"]
    B -->|"or"| D["In-memory config object"]
    C --> E["Application reads variables"]
    C --> F["Child process inherits at spawn"]
    D --> E
~~~

| Layer | What is it? | Example |
| --- | --- | --- |
| **`.env` file** | Text storing config pairs per loader convention | `APP_PORT=8080` |
| **Parser/loader** | Code that reads the file and interprets syntax | `python-dotenv`, `dotenv`, runtime flag |
| **Process environment** | Process variables managed by OS/runtime | `process.env.APP_PORT`, `os.environ['APP_PORT']` |
| **Application config** | Validated/typed values consumed by business logic | `port: 8080` as an integer |

Two questions must remain separate:

1. **Was the file even read?** A program may never open `.env` at all.
2. **Where did parsed values go?** A loader may insert them into **the current process's environment**, or return a dictionary/object **without touching the process environment**.

You cannot conclude a file was loaded merely because it sits in the project root. Nor can you conclude a file was not loaded merely because the **parent terminal** does not show values that a child application received.

## 3. `.env` Is a Convention, Not a Single Syntax Standard

A `.env` file typically consists of text lines like:

~~~dotenv
APP_NAME=sample-service
APP_HOST=127.0.0.1
APP_PORT=8080
LOG_LEVEL=info
FEATURE_ENABLED=false
~~~

Yet **there is no single global dotenv specification** guaranteeing complete parser compatibility. Different loaders vary on whether they:

- Permit spaces around `=` or enforce stricter spacing.
- Handle `"` or `'` quoted values according to custom rules.
- Treat `#` after a value as an inline comment.
- Convert escaped `\n` inside double quotes into real newlines.
- Accept an optional `export KEY=value` prefix or reject it.
- Expand `${OTHER_VAR}` references or keep them literal.
- Handle duplicate keys, layered files, BOM/CRLF, and overrides.

### Simple and Reproducible Example

~~~dotenv
APP_MODE=development
APP_PORT=8080
LOG_LEVEL=debug
~~~

These lines avoid most ambiguous syntax: each line holds one simple key and one plain text value. For complex values containing URL query strings, whitespace, `#`, quotes, backslashes, or multiple lines, **consult your exact loader's documentation** instead of guessing from the file extension.

## 4. The `.env` Filename Has No Special Meaning to Shells

Bash has no rule saying "every time you `cd` into a folder, load `.env`." CMD does not automatically turn file lines into `%VAR%`, and PowerShell does not create `$env:VAR` just because a `.env` file exists.

~~~bash
ls -la -- .env
printf 'APP_MODE=%s\n' "${APP_MODE-<unset>}"
~~~

The first command checks file existence; the second reads **current environment/shell state**. They are completely independent.

In PowerShell:

~~~powershell
Test-Path -LiteralPath '.env'
$env:APP_MODE
~~~

`Test-Path` returning true confirms only that the path exists per provider and permissions. It does not populate `$env:APP_MODE`.

### Is a Dot-Prefixed Filename "Magic"?

On Unix-like systems, filenames beginning with `.` are hidden from default directory listings by convention, yet that is primarily a display convention. `.env` does not become an encrypted secret vault, is not auto-loaded by the kernel, and is not automatically ignored by Git.

## 5. Shell Variables Are Not Exported Environment Variables

In Bash:

~~~bash
APP_MODE=development
printf 'In shell: %s\n' "$APP_MODE"
~~~

`APP_MODE` is a variable in the current shell. Unless exported, a child process typically **does not receive that variable in its environment**.

~~~bash
APP_MODE=development
bash -c 'printf "In child: %s\n" "${APP_MODE-<unset>}"'
~~~

To place the value into the environment inherited by children:

~~~bash
export APP_MODE=development
bash -c 'printf "In child: %s\n" "$APP_MODE"'
~~~

### Command-Prefixed Assignment Has Different Scope

~~~bash
APP_MODE=development my-app
~~~

In supporting shells, an assignment preceding an executable sets the environment for that single command invocation instead of altering login-wide configuration.

**Key takeaway:** A line `APP_MODE=development` inside `.env` is just **text on disk** until some component reads and applies it. A program with its own loader can populate its process environment even if the parent shell never exported that variable.

## 6. Environment Flows One Way from Parent to Child at Process Creation

~~~mermaid
flowchart TD
    P["Terminal shell: APP_MODE=production"] -->|"Initializes child environment"| C["App process"]
    C -->|"Loader reads .env and updates app env"| C2["App sees APP_MODE=development if override enabled"]
    C2 -->|"Spawns child inheriting updated env"| G["Child tool may see development"]
    C2 -. "Cannot update parent directly" .-> P
~~~

For example, Python or Node.js may load `.env` into **the application process's own environment**. That does not cause the parent terminal to gain those variables:

~~~text
Parent shell  ──spawn──>  application
                               │
                               ├─ load .env into own environment
                               └─ spawn child with resulting environment
~~~

When the application exits, changes made to the environment **inside that process** do not flow back to alter the running parent shell.

### Why Does the App See It While Checking the Terminal Shows Unset?

~~~bash
python app.py
printf '%s\n' "${APP_MODE-<unset>}"
~~~

If `app.py` invokes a dotenv loader inside the Python process, the app uses `APP_MODE` while the subsequent `printf` in the terminal still sees unset. That can be **completely expected behavior**, not a broken loader.

## 7. Environment Values Are Strings, Not Business Data Types

Example:

~~~dotenv
APP_PORT=8080
FEATURE_ENABLED=false
REQUEST_TIMEOUT_SECONDS=5.5
~~~

Loaders place these into the environment as **strings** (per runtime APIs). Never assume:

- `APP_PORT` is automatically an integer.
- `FEATURE_ENABLED=false` is automatically Boolean false.
- `REQUEST_TIMEOUT_SECONDS` is automatically a decimal float.
- `EMPTY_VALUE=` automatically equals an unset variable.
- `NULL_VALUE=null` automatically equals JSON null.

### Booleans Are Especially Easy to Get Wrong

In Python:

~~~python
raw = "false"
print(bool(raw))  # True: non-empty string
~~~

In JavaScript:

~~~javascript
console.log(Boolean("false")); // true: non-empty string
~~~

Instead, parse per schema:

~~~python
raw = "false"
enabled = raw.strip().lower() == "true"
~~~

If an application accepts only `true`/`false`, **validate** and error on other values instead of treating every non-`"true"` string as false.

## 8. Configuration Has Multiple Sources and Needs Explicit Precedence

An application may read:

1. Hard-coded defaults.
2. `.env` file.
3. Pre-existing environment variables supplied by OS/launcher/CI/container.
4. Command-line arguments.
5. Secret stores or remote configuration services.

**There is no universal default precedence across all applications.** Some loaders **do not overwrite** pre-existing variables by default; others support an `override` flag; frameworks define their own order among `.env.local`, `.env.production`, and other files.

### Conflict Example

`.env` file:

~~~dotenv
APP_MODE=development
~~~

Launcher-provided environment:

~~~bash
APP_MODE=production my-app
~~~

If the loader **does not override** existing variables, the app sees `production`. If the loader is configured with **override**, the app sees `development`. Those two outcomes come directly from **loader policy**.

### Document Precedence Explicitly

Example intentional contract:

~~~text
CLI flags > deployment-injected env > optional local .env > application defaults
~~~

This contract is an **application design choice**, not a universal dotenv law. Do not guess precedence from filenames automatically.

## 9. Where Is the File Searched? CWD, Project Root, and Script Directory

A loader reading `.env` via a relative path may resolve from:

- **Current working directory** of the process.
- The script/module's directory.
- A framework-determined project root.
- Walking upward through parent directories.
- An explicit absolute path passed to the API/CLI.

Example:

~~~text
Project: /srv/app
  .env
  src/main.py

Caller working directory: /tmp
Command: python /srv/app/src/main.py
~~~

If the loader searches `/tmp`, it will **miss the file** in `/srv/app`. Another loader anchored to the script path might find it. Check how your exact loader determines the file location.

### Pattern to Avoid CWD Dependence When You Control the Code

In Python:

~~~python
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent
dotenv_file = project_root / ".env"
~~~

This illustrates path construction when `main.py` sits inside `src`. It does not load the file; pass `dotenv_file` to the loader after verifying the real project root.

### Diagnostic Rule

Before suspecting "cannot read file," verify the **exact absolute file path the loader is trying to open**, not just the file open in your editor.

## 10. Loaders Can Mutate Environment or Return a Dictionary

Two common models:

~~~text
A. .env → parser → mutate process environment
B. .env → parser → config object → app uses object
~~~

In model A, the app uses `process.env`/`os.environ`/`$env:...`. In model B, the app reads a dedicated object like `config["APP_PORT"]`, and the process environment remains **unchanged**.

### Why Does This Distinction Matter?

- Another module calling `os.getenv` sees only the process environment, not a private dictionary.
- Child executables inherit only the parent's process environment, not a library's in-memory config object.
- Checking `env` is not enough to tell whether the app parsed the file into a config object.
- Keeping a dedicated config object helps validate schemas and avoid global mutable environment state, yet requires explicitly passing it to components that need it.

**Never infer behavior from a function named `load_config`**; verify whether it updates the process environment or only returns data.

## 11. Empty Values, Absent Variables, and Fallbacks

Three distinct cases:

~~~dotenv
APP_NAME=demo
EMPTY_NOTE=
# OPTIONAL_TOKEN is omitted
~~~

| Case | Meaning in common models |
| --- | --- |
| Key with non-empty value | String value |
| Key with `=` and empty value | Empty string |
| Key omitted from file | Missing in file (though possibly present in outer env) |

In Bash:

~~~bash
printf 'unset or empty fallback: %s\n' "${EMPTY_NOTE:-default}"
printf 'unset only fallback: %s\n' "${EMPTY_NOTE-default}"
~~~

`:-` triggers fallback when **unset or empty**; `-` triggers fallback only when **unset**. This is **Bash/POSIX shell** syntax, not a guarantee that dotenv parsers support identical expressions.

### Why Does This Matter?

An application may use an empty string intentionally to **disable an optional feature**, while treating missing configuration as an error. If a parser conflates the two states, application behavior breaks.

## 12. Spaces in Values and Quoting

Suppose you want a message containing spaces:

~~~dotenv
WELCOME_MESSAGE="Hello from local development"
~~~

Many dotenv parsers accept quotes around values; however, **quote stripping**, escape characters, and trailing spaces must be verified per library.

### Warning on Unquoted Values

~~~dotenv
WELCOME_MESSAGE=Hello from local development
~~~

Some dotenv parsers treat everything after `=` as the value, whereas Bash **does not treat this as an equivalent simple string assignment** if you run `source`. In Bash, that line means setting `WELCOME_MESSAGE=Hello` for a **command named `from`**, causing an error or unintended command execution.

### Keep Values Simple When Possible

~~~dotenv
APP_MODE=development
APP_PORT=8080
CACHE_ENABLED=true
~~~

These values are clean, yet **still strings**. If a config needs multiline text, complex escapes, or structured placeholders, consider a format with a stricter spec like TOML, JSON, or YAML with an appropriate parser and validation.

## 13. `#`, Comments, and `=` Inside Values

Common examples:

~~~dotenv
# Comment line
APP_LABEL=demo
PUBLIC_URL=https://example.invalid/search?q=one&sort=two
GREETING="Hello #team"
~~~

### Do Not Assume a Universal "Cut at `#`" Rule

One parser treats `#` after whitespace as an inline comment; another differentiates quoted vs. unquoted contexts. If a value genuinely contains `#` (such as a URL fragment or password), **quote/escape it per your loader's rules**.

`=` can also appear inside values—for example query URLs or base64 strings. A homemade parser doing:

~~~text
split('=') and take only the second part
~~~

truncates everything after the second `=`. Any custom parser must handle lexical grammar, newlines, quoting, and comments properly; for production, **use a maintained library** instead of ad-hoc splitting/regex.

### Do Not Treat Special Characters as Commands in Data Parsers

A normal dotenv parser reads values as **data**, without running command substitution. In shells, `$()`, `;`, `&`, quotes, and redirects are **command syntax**. Mixing the two mental models invites bugs and unintended execution.

## 14. Variable Interpolation: `${VAR}` Does Not Work in Every Dotenv Parser

Suppose:

~~~dotenv
BASE_URL=https://example.invalid
API_URL=${BASE_URL}/api
~~~

Some libraries expand `${BASE_URL}`; others preserve the literal string `${BASE_URL}/api`. Frameworks add variations for fallbacks, escaping, and precedence between existing env and earlier file entries.

### Do Not Equate with Shell Expansion

In Bash:

~~~bash
BASE_URL=https://example.invalid
API_URL="${BASE_URL}/api"
~~~

that is shell parameter expansion **evaluated when the command runs**. By contrast, `${BASE_URL}` inside `.env` expands only if the **loader** supports and enables it.

In PowerShell:

~~~powershell
$env:BASE_URL = 'https://example.invalid'
$apiUrl = "$($env:BASE_URL)/api"
~~~

that is PowerShell string interpolation, not dotenv grammar.

### More Robust Design

When one value must be derived from another, consider computing it **after parsing** and validating individual components in application code. That eliminates loader-to-loader divergence and ensures URLs are assembled safely.

## 15. Is the `export` Prefix in `.env` Files Portable?

Some files contain:

~~~dotenv
export APP_MODE=development
export APP_PORT=8080
~~~

Some dotenv loaders strip an optional `export` prefix, yet **not every parser supports this syntax**. If a project uses multiple loaders (Python, Node, Docker Compose, native runtimes), stick to the **lowest-common-denominator syntax** and verify with tests.

### Two Distinct Meanings

- In a file **sourced by Bash** with valid shell syntax, `export` is a **Bash builtin** marking the variable for child inheritance.
- In a file read by a **dotenv parser**, `export` is merely a **syntax token** accepted or rejected by that library.

A parser accepting `export` **does not turn the file into a shell script**; and Bash successfully sourcing a file does not mean every dotenv parser shares that grammar.

## 16. Why `source .env` Is Not the Default Solution

In Bash, `.`/`source` means **read and execute the file's contents as shell code inside the current shell**:

~~~bash
. ./some-script.sh
~~~

It is not passive **key/value data parsing**.

### A File Can Contain Real Commands

~~~bash
# This is Bash code, NOT pure dotenv data:
printf 'This would run during sourcing\n'
APP_MODE=development
~~~

If you `source` that file, `printf` **executes**.

A `.env` file from an untrusted source can contain command substitutions or dangerous shell constructs. Never use `source` or `eval` as a "dotenv parser" for untrusted files.

### Even Non-Malicious Files Can Break Syntax

A dotenv loader may allow unquoted spaces, `#`, or quote styles that Bash parses differently. Conversely, a shell file may use arrays, command substitutions, and functions that dotenv parsers reject.

**Conclusion:** `source` a file only when you **explicitly verify it is trusted shell code**, never merely because its name ends in `.env`.

## 17. Sourcing a Controlled Shell-Compatible File

If a team **intentionally adopts trusted Bash syntax** to populate environment variables for child processes, keep it as an explicit shell env file:

~~~bash
# trusted-env.sh — controlled Bash syntax, not arbitrary dotenv
export APP_MODE=development
export APP_PORT=8080
~~~

Then source it inside a **subshell** to avoid polluting the parent terminal:

~~~bash
(
    . ./trusted-env.sh
    printf 'Mode inside scope: %s\n' "$APP_MODE"
)
~~~

This demonstrates **trusted shell sourcing**. It is not a general-purpose `.env` parser.

### Why Use a Subshell?

- Limits exported variables to the scope running that command group.
- Avoids altering the interactive shell after the command completes.
- Makes clear which component is responsible for loading the file.

If a real file holds secrets, **do not print values** as in the demo—check presence with a non-leaking validator. Also note that even inside a subshell, commands in the file can still perform external side effects (writing files, calling the network)—a subshell is **not a security sandbox**.

## 18. `set -a` and Why Not to Apply It Blindly

In Bash, `set -a`/`allexport` marks created or modified variables for export. Consequently, you sometimes see:

~~~bash
# Pattern illustration only; NEVER use on untrusted .env files.
(
    set -a
    . ./trusted-env.sh
    set +a
    my-app
)
~~~

This makes sense only when the file is **valid, trusted shell code**. It **does not** support all dotenv syntax variants, does not stop commands inside the file from executing, and can export unintended variables into child environments.

### Limitations

- Unquoted spaces cause shell errors.
- `$VAR` and `$(command)` are expanded/executed by the shell.
- Arbitrary commands inside the file still execute.
- `set +a` may never run if sourcing fails and the shell exits.
- Unrelated variables in the sourced file may get exported too.

**Choose the right dotenv library/runtime loader** when parsing data `.env` files. Use `source` only when the file's published contract is literally shell code.

## 19. Python: Using the `python-dotenv` Library

The Python standard library **does not load `.env` files automatically**. A common library is `python-dotenv`, which must be installed in the target Python environment.

Project dependency example:

~~~text
python-dotenv
~~~

In Python code:

~~~python
import os
from pathlib import Path
from dotenv import load_dotenv

env_path = Path(__file__).resolve().parent / ".env"
loaded = load_dotenv(dotenv_path=env_path, override=False, encoding="utf-8")

if not loaded:
    # Could be file missing or no variables were set/other library behavior.
    print("No dotenv settings were applied.")

mode = os.environ.get("APP_MODE", "production")
print(f"APP_MODE is {mode}")
~~~

### Why Specify `dotenv_path`?

To prevent working-directory differences or search traversal from opening a different file than expected. Here, the script and `.env` are assumed to **share the same directory**; adjust path construction if your project layout differs.

### Meaning of `override=False`

In `python-dotenv`, `override=False` generally means **do not overwrite existing environment variables**. Thus if CI already injected `APP_MODE=production`, the local file will not replace it on load.

**Note:** details of expansion, return values, and file search depend on library version. Pin the dependency version and write tests for key precedence behaviors.

## 20. Python: `dotenv_values` Parses Config Without Mutating Environment

If you want to **parse the file into a dictionary** without injecting values into `os.environ`:

~~~python
from pathlib import Path
from dotenv import dotenv_values

env_path = Path(__file__).resolve().parent / ".env"
values = dotenv_values(dotenv_path=env_path, encoding="utf-8")

print("APP_MODE key exists:", "APP_MODE" in values)
~~~

In this model, the application reads `values.get("APP_MODE")` or maps it into its own config object. **Do not** expect `os.getenv("APP_MODE")` to change after calling `dotenv_values`.

### Benefits

- Easy to inspect required keys.
- Explicit merging across multiple sources.
- Avoids mutating global process environment while building config.
- Enables constructing a typed, immutable settings object inside the app.

### Caution

Depending on version, some parsers return `None` or empty string for bare keys without `=`, which **differs** from omitted keys. When merging dictionaries across files and environment, document precedence clearly and avoid printing entire dictionaries if secrets exist.

## 21. Python: Validating Typed Config Instead of Trusting Raw Strings

Suppose a web service requires `APP_PORT` in 1–65535 and `FEATURE_ENABLED` strictly `true` or `false`:

~~~python
import os

def parse_port(raw: str) -> int:
    if not raw.isdecimal():
        raise ValueError("APP_PORT must contain decimal digits")
    port = int(raw)
    if not 1 <= port <= 65535:
        raise ValueError("APP_PORT must be between 1 and 65535")
    return port

def parse_boolean(raw: str) -> bool:
    value = raw.strip().lower()
    if value == "true":
        return True
    if value == "false":
        return False
    raise ValueError("FEATURE_ENABLED must be true or false")

port = parse_port(os.getenv("APP_PORT", "8080"))
feature_enabled = parse_boolean(os.getenv("FEATURE_ENABLED", "false"))

print(f"Config valid: port={port}, feature_enabled={feature_enabled}")
~~~

This is **post-load validation** after config reaches the environment or launcher. It does not discover `.env` itself.

### Why Not `bool(os.getenv(...))`?

`bool("false")` is `True` because the string is non-empty. Similarly, `int("8080")` succeeds while `int("eight thousand")` throws; input validation must separate **missing**, **empty**, **invalid**, and **out of range**.

### Handle Secrets Differently

For passwords and tokens, never print raw values in error messages. Report only the missing key name or general schema rule, and avoid logging exception objects containing secret strings.

## 22. Python: Which Environment Does a Child Process Receive?

Once a Python process has environment variables from a loader:

~~~python
import os
import subprocess

child_env = os.environ.copy()
child_env["APP_MODE"] = "test"

subprocess.run(
    ["python", "-c", "import os; print(os.getenv('APP_MODE'))"],
    env=child_env,
    check=True,
)
~~~

This illustrative snippet assumes `python` is on `PATH` and compatible. In real code, use `sys.executable` to invoke the parent's exact Python interpreter:

~~~python
import sys
import subprocess

subprocess.run(
    [sys.executable, "-c", "import os; print(os.getenv('APP_MODE'))"],
    env=child_env,
    check=True,
)
~~~

### Key Points

- `env=...` specifies the **child's environment** explicitly.
- `subprocess.run([...])` with an argument list (no shell by default) avoids many quoting/injection bugs.
- Children can receive extra, stripped, or overridden variables per the passed dictionary.
- Never pass secrets via command-line arguments or output logs.
- Changing environment inside Python never alters the parent terminal's environment.

## 23. Node.js: `process.env` Does Not Prove `.env` Was Read

In Node.js:

~~~javascript
console.log(process.env.APP_MODE);
~~~

`process.env` exposes the **Node process's** environment. A value there can come from the shell, CI, a container launcher, a dotenv library, a runtime flag, or direct code assignment. **Seeing `process.env.APP_MODE` does not prove it came from `.env`.**

### Values Still Need Type Conversion

~~~javascript
const raw = process.env.APP_PORT ?? "8080";
if (raw.trim() === "") throw new Error("APP_PORT must not be empty");

const port = Number(raw);
if (!Number.isInteger(port) || port < 1 || port > 65535) {
  throw new Error("APP_PORT must be an integer between 1 and 65535");
}
~~~

Because `Number("")` is `0` and `Number("abc")` is `NaN`, validate explicitly. Likewise, `Boolean("false")` is `true` in JavaScript.

## 24. Node.js: The `dotenv` Library Must Be Installed and Invoked

In a CommonJS project with `dotenv` installed:

~~~javascript
const path = require("node:path");
const dotenv = require("dotenv");

const envPath = path.join(__dirname, ".env");
const outcome = dotenv.config({ path: envPath, override: false });

if (outcome.error) {
  console.error("Local dotenv file could not be applied");
}

const mode = process.env.APP_MODE ?? "production";
console.log("APP_MODE is " + mode);
~~~

`config()` is the component reading and loading the file; Node itself does not auto-detect it. Here `.env` sits beside the JS file, so `__dirname` builds an absolute path.

### Load Order Matters Greatly

A module may read environment variables when imported:

~~~javascript
// Risks reading stale values if settings.js reads process.env at import time:
const settings = require("./settings");
require("dotenv").config();
~~~

In that case, load before importing:

~~~javascript
require("dotenv").config();
const settings = require("./settings");
~~~

ES modules (ESM) follow static import/evaluation rules; use a **dedicated preload entrypoint** or preload hook rather than swapping `require` for `import` and assuming identical timing.

### `override: false` Is a Policy Choice

When an environment variable already exists (e.g., injected by CI), `override: false` in `dotenv` keeps the existing value. With `override: true`, the file overwrites it. Write tests covering conflicts between file and environment.

## 25. Node.js Native `--env-file` Depends on Version

Node.js provides a native flag:

~~~bash
node --env-file=.env app.js
~~~

This feature arrived in **Node.js 20.6** with evolving syntax/behavior across releases; check the version and help of your **exact runtime**:

~~~bash
node --version
node --help
~~~

### Avoid Stacking Multiple Loaders Without Knowing Precedence

If an app launches with `--env-file` and also calls `require("dotenv").config()`, a key may pass through two readers with different rules. Pick one clear loading component or test the interaction explicitly.

### Not Every Node Tool Auto-Loads It

- `npm`/`npx` do not automatically mirror `node --env-file` across commands.
- Bundlers, test runners, and frameworks each have separate mechanisms.
- Older Node runtimes reject the flag.
- Plugins may support different variable expansion than native Node.

## 26. Build-Time Frontend Environment Differs from Server Runtime

Frontend build tools can inline environment variables **into client bundles at build time** based on naming prefixes or modes—for instance prefixes like `PUBLIC_` or `VITE_` in some frameworks.

~~~dotenv
PUBLIC_API_BASE_URL=https://api.example.invalid
INTERNAL_SERVICE_TOKEN=do-not-publish
~~~

Having both keys in the same file does not keep both server-only. If a build tool **embeds a token** into client JS, anyone downloading the bundle can read it.

| Location | Who can potentially see it? |
| --- | --- |
| Server environment | Server process and authorized components |
| Build job environment | Build process, scripts, and job plugins |
| Client JS bundle | Anyone accessing the published web asset |
| CI secret storage | Jobs/actions granted access per configuration |

**A filename like `.env.production` does not protect secrets.** Check your exact framework/version docs to separate public vs. server-only variables and inspect build outputs safely without using real secrets for tests.

## 27. Framework Auto-Loading Is a Framework-Specific Contract

Some frameworks look for:

~~~text
.env
.env.local
.env.development
.env.production
.env.test
~~~

Yet there is no universal law on which files exist, where they are searched, their precedence, or frontend exposure:

- A framework may search relative to project root.
- Test mode may skip `.env.local` overrides.
- Build-time loading differs from runtime loading.
- An entrypoint script may add a second loader.
- `.env.local` may be ignored or tracked depending on project policy.

### Framework Checklist

1. Confirm framework name and exact version.
2. Identify the official loader, load timing, and searched directory.
3. Verify file precedence and whether it overrides existing process env.
4. Separate server-only variables from client-exposed variables.
5. Verify with a **non-sensitive test variable**.
6. Document the verified behavior in project docs instead of relying on "frameworks usually do this."

## 28. Docker Compose: `.env` for Interpolation Does Not Mean Variables Inside Containers

A `.env` file used with Docker Compose can supply values for **Compose model interpolation**:

~~~dotenv
APP_PORT=8080
APP_MODE=development
~~~

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    ports:
      - "${APP_PORT:-8080}:8080"
~~~

In many Compose versions, `APP_PORT` from `.env` resolves `${APP_PORT:-8080}` in the port mapping.

**Common pitfall:** `ports` alone does not inject `APP_PORT` as an environment variable inside the container. That belongs to the Compose/launcher layer, not the container's app environment.

~~~mermaid
flowchart LR
    A["Host environment / .env"] --> B["Compose interpolation"]
    B --> C["Service model, ports, image..."]
    C --> D["Container creation"]
    E["service environment / env_file"] --> D
    D --> F["Container process environment"]
~~~

This diagram shows **logical roles**, not complete precedence rules for every Compose version.

## 29. Compose `environment:` Passes Values into the Container

For the app inside the container to receive `APP_MODE` and `APP_PORT`:

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    environment:
      APP_MODE: "${APP_MODE:-production}"
      APP_PORT: "${APP_PORT:-8080}"
~~~

Here `environment` defines entries passed into the container under Compose semantics. `${APP_MODE:-production}` may be interpolated from the host environment or Compose `.env`.

### Distinguish Two Steps

1. **Interpolation** resolves string config inside the Compose model.
2. **Environment injection** passes declared entries into the container at creation time.

A frequent mistake is writing only:

~~~yaml
ports:
  - "${APP_PORT:-8080}:8080"
~~~

and expecting in-container code to read `process.env.APP_PORT` or `os.getenv("APP_PORT")`. Port mapping does not imply container env injection.

### When Multiple Sources Define the Same Key

`environment`, `env_file`, image `ENV`, and CLI overrides follow Docker Compose precedence. Never guess the whole order just by looking at `.env`; Compose version and CLI invocation form part of the contract.

## 30. Compose `env_file:` Targets the Container Environment

Given `service.env`:

~~~dotenv
APP_MODE=development
LOG_LEVEL=info
~~~

Compose file:

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    env_file:
      - ./service.env
~~~

When Compose configures this service, `env_file` reads the file per Compose grammar and injects valid entries into the **container's environment**.

### Using `.env` Itself Inside `env_file`

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    env_file:
      - ./.env
~~~

This is valid if you intentionally want one physical file to serve both Compose interpolation and container environment injection. Still, **those two roles remain separate mechanisms**. For secrets, evaluate whether injecting the whole file into the container is appropriate.

### Path Resolution

Relative `env_file` paths typically resolve relative to the Compose file containing them, whereas `.env` for interpolation may be resolved via project/working directory and CLI flags. When hitting "file missing," check **which kind of env file** and which base path applies.

## 31. Compose CLI `--env-file` Differs from Service `env_file`

These two syntaxes:

~~~bash
docker compose --env-file ./compose-values.env config
~~~

and:

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    env_file:
      - ./service.env
~~~

share the words "env-file" yet carry different responsibilities.

| Where it appears | Typical target |
| --- | --- |
| `docker compose --env-file ...` | Selects the file supplying variables for **Compose CLI/interpolation** |
| `env_file: ...` under service | Selects file(s) for **container process environment** |
| `environment:` under service | Sets explicitly declared container environment entries |
| `.env` in project/working dir | Default source for certain Compose interpolation workflows |

Exact search paths, multi-file behavior, and precedence vary by Compose version; consult docs for your exact CLI.

### Secret Exposure Warning When "Debugging"

`docker compose config` can **display interpolated values, including secrets**. Never print resolved production Compose configs into CI logs or support tickets. Practice with dummy values or use org-approved redaction tools.

## 32. Docker `run --env-file` Has Its Own Grammar

Docker CLI syntax:

~~~bash
docker run --rm --env-file ./service.env example.invalid/team/web:demo
~~~

This is a **syntax example**, not a request to pull or run an image. `docker run --env-file` specifies a file parsed by Docker CLI under its own grammar to build the container's environment.

### Do Not Copy Quotes/Expansion Blindly from Compose

~~~dotenv
APP_MESSAGE="hello world"
API_URL=${BASE_URL}/api
~~~

Docker CLI, Compose, Node `dotenv`, and `python-dotenv` can treat quotes and variable expansion **differently**. When migrating environments, define a contract and test actual received values with dummy config instead of assuming identical `.env` parsing.

### Runtime Environment Is Not a Secret Store

Values injected into container environments can be read by the process, frameworks, debug tools, or anyone with inspect permissions. `--env-file` does not encrypt data.

## 33. PowerShell Does Not Automatically Create `$env:NAME` from `.env`

In PowerShell:

~~~powershell
$env:APP_MODE
[Environment]::GetEnvironmentVariable('APP_MODE', 'Process')
~~~

both inspect the session/process environment. Having a `.env` file on disk never causes these APIs to return values from the file automatically.

### Setting Variables for the Current Process

~~~powershell
$env:APP_MODE = 'development'
$env:APP_PORT = '8080'
~~~

Child processes spawned afterward inherit these variables. Neither assignment edits `.env`, nor updates persistent `User`/`Machine` variables.

### Scope

Another PowerShell process or previously opened terminal does not receive changes made in this process. A startup profile script could load a file on terminal launch, yet that is **custom user/tool configuration**, not PowerShell's default behavior.

## 34. `Get-Content` Reads Text, Not Dotenv Configuration

~~~powershell
Get-Content -LiteralPath '.env'
~~~

This returns text lines; it does not automatically:

- Assign keys into `$env:...`.
- Handle quotes, escaped newlines, or variable expansion per any dotenv parser.
- Validate schemas.
- Enforce file-vs-environment precedence.
- Protect secrets from appearing in terminal output.

### Naive Split Parsers Usually Fail

~~~powershell
# Avoid using as a general dotenv loader:
# Get-Content '.env' | ForEach-Object { $_ -split '=' }
~~~

It breaks values containing `=`, comments, spaces, quotes, and multiline syntax. When reading a specific dotenv grammar from PowerShell, use a documented loader/parser with clear test cases rather than inventing incompatible behavior.

### Different PowerShell Versions Handle Encoding Differently

Windows PowerShell 5.1 and PowerShell 7 have different defaults and Unicode handling. When files contain non-ASCII text or BOMs, specify encoding explicitly in supporting APIs and verify bytes instead of assuming `.env` guarantees UTF-8.

## 35. CMD `SET` Also Does Not Auto-Load `.env`

In Windows CMD:

~~~bat
set APP_MODE=development
echo %APP_MODE%
~~~

`SET` updates the current CMD process environment and future children under Windows rules; **it does not read `.env`**. Nor is a standalone `APP_MODE=development` line valid CMD assignment syntax like Bash.

### `SETX` Is Not Equivalent to `SET`

`setx` has modes updating persisted `User`/`Machine` environment depending on flags and permissions; changes do not apply retroactively to the running CMD session. It has length/expansion limits and side effects, making it unsuitable for "testing dotenv loading" in a workspace.

### Avoid Running `.env` as `.cmd`

`.env` is not a batch script. A makeshift "execute line by line" loop produces `not recognized as a command` or executes untrusted input.

## 36. Syntax for Passing Variables to Child Processes Differs by Shell

| Need | Bash / POSIX shell | PowerShell | CMD |
| --- | --- | --- | --- |
| Current process variable | `export APP_MODE=dev` | `$env:APP_MODE='dev'` | `set "APP_MODE=dev"` |
| Read current variable | `"$APP_MODE"` | `$env:APP_MODE` | `%APP_MODE%` |
| Single-command scoped env | `APP_MODE=dev myapp` | Scope/restore around invocation or explicit child-launch API | `setlocal` + `set` + invoke in scope |
| Auto-read dotenv? | **No** | **No** | **No** |
| Can framework/launcher load dotenv? | Yes, with a loader | Yes, with a loader | Yes, with a loader |
| Child inherits env? | Yes, per spawn semantics | Yes, per spawn semantics | Yes, per spawn semantics |
| Child directly alters parent env? | No | No | No |

### Watch Out for "One Command" in PowerShell

`$env:APP_MODE='dev'; & myapp` mutates the **current PowerShell process's environment** before running `myapp`; unless restored, the shell keeps the new value. When isolated scope is needed, launch a child process with explicit environment settings instead of altering global shell state.

### CMD and `%` Expansion

CMD uses **parse-time expansion** for `%VAR%` inside `(...)` blocks; values changed via `SET` inside the same block can appear stale. Any loader generating `SET` commands must account for CMD parser behavior.

## 37. Tools Like `direnv` Require Hooks and Explicit Trust

Some developer tools can **automatically adjust the environment when entering a directory** once installed and hooked into the shell; `direnv` is a common example.

However:

- You must install the tool, activate its shell hook, and approve config files under its workflow.
- `.envrc` can contain **shell code**, making it different from a pure-data `.env` file.
- Auto-loading/unloading on directory change is behavior of the **configured tool**, not native Bash/PowerShell behavior.
- Approving a shell environment file from someone else can execute code, so review contents before trusting.
- Without the tool and hook, a directory containing `.env` remains inert.

### Common Confusion

Developer A has `direnv` hooked so `cd project` populates variables; Developer B does not, so the same code sees missing variables. Concluding "Bash auto-reads `.env`" is wrong—the **installed tool and hook** performed the load.

## 38. `.env` Is Not an Encrypted Secret Vault

A typical `.env` file is **plaintext**. If it holds:

~~~dotenv
DATABASE_PASSWORD=replace-with-local-secret
API_TOKEN=replace-with-local-secret
~~~

anyone with read permissions on the file can read its contents. Starting a filename with a dot provides zero encryption.

### Commonly Overlooked Secret Leaks

- Committing real values into Git.
- Attaching files or screenshots in issues/chat.
- Printing `env`, `printenv`, `process.env`, or `os.environ` into logs.
- Logging parsed objects via `console.log(parsed)` or `print(config)`.
- Putting secrets into CLI arguments visible in logs/process viewers.
- Frontend builds embedding keys into public client JS bundles.
- Container `inspect`/config outputs or debug endpoints exposing environment.
- Process dumps, error trackers, or crash reports capturing environment.
- Placing `.env` inside a directory served statically by a web server.
- Backups or support bundles archiving files without data classification.

### Practical Rule

Avoid storing secrets in `.env` whenever your deployment provides a secret manager or service identity. When local files are unavoidable, restrict filesystem permissions, environment scope, backups, and lifetimes per policy.

## 39. `.gitignore` Helps, Yet Does Not Erase Git History

A repository `.gitignore` may contain:

~~~gitignore
.env
.env.*
!.env.example
~~~

This is a **policy example**: you may need to allow additional template suffixes or adjust exclusions per project. Always review which filenames are actually allowed to be committed.

### Two Cases

- **Untracked file:** ignore rules help prevent accidentally staging it during normal operations.
- **Already Git-tracked file:** adding its name to `.gitignore` **does not untrack it or scrub secrets from commit history**.

If a secret was ever committed, treat it as **credential exposure** and rotate/revoke per security policy. Renaming the file, making a follow-up commit, or editing `.gitignore` does not make the exposed secret safe.

### Keep Templates Free of Real Secrets

Create `.env.example` with **key names and dummy placeholders**:

~~~dotenv
APP_MODE=development
APP_PORT=8080
DATABASE_URL=replace-with-local-value
API_TOKEN=replace-locally
~~~

Never leave a real token labeled "example": it can be copied elsewhere or remain permanently in Git history.

## 40. Environment Variables Do Not Eliminate Secret Risk

Moving a secret from `.env` into the process environment changes the delivery channel, **not whether the secret exists in memory or can be observed**.

A running process must read the secret to connect to services; therefore:

- Appropriately privileged processes can inspect process memory/environment.
- Child processes inherit the environment unless explicitly filtered.
- OS/diagnostic tools may inspect environments under local permissions and policies.
- Logging or crash reporters may copy key/value pairs unintentionally.
- Build scripts, package hooks, or plugins in the same job can read environment variables.
- Privileged container/orchestration tooling can inspect workload env.

### Reducing Exposure Surface

- Provide secrets **only to processes/jobs that need them**.
- Prevent secrets from leaking into test helpers or unrelated subprocesses.
- Use secret managers, mounted secret volumes, file descriptors, or identity-based auth when suitable.
- Never print full environment lists in CI logs.
- Restrict access to logs, artifacts, and crash dumps.
- Use short-lived credentials and rotation whenever possible.
- Implement redaction, while recognizing redaction is not foolproof.

## 41. Development, Test, Staging, and Production Need Different Config Sources

A sound environment layout typically looks like:

| Context | Sources to consider | What to avoid |
| --- | --- | --- |
| Local development | Local `.env`/`.env.example` + loader | Committing real tokens |
| Unit tests | Fake values or explicit test env | Depending on production secrets |
| Integration tests | CI-injected scoped test credentials | Using production privileges |
| Staging | Deployment config/secret manager | Using personal `.env` files as source |
| Production | Managed orchestrator/secret manager/environment | Auto-reading stray `.env` from CWD |
| One-off CLI | Explicit flags/config paths or scoped env | Editing global User/Machine env |

### Two Principles

**First:** Every deployment environment must have a **clear owner responsible for supplying config**. Never let an app silently pick up an unreviewed local file in CWD and override production settings.

**Second:** The same schema can span environments, while **sources and value permissions** differ. A `.env` file convenient locally is rarely appropriate for production deployment.

## 42. CI/CD: A `.env` File May Not Exist at All

CI pipelines normally inject variables directly into the job/process environment without writing a `.env` file to disk.

Logical flow:

~~~text
CI secret store / job variables
  └──> job process environment
         └──> application
                └──> optional child processes
~~~

If an application demands "`.env` must exist on disk" even when CI already supplied every variable, you have coupled your workflow to an unnecessary file representation.

### Suitable Architecture

An application can:

1. Define safe defaults in code.
2. **In local development only**, optionally load a `.env` file.
3. In CI/production, prioritize the launcher-injected environment.
4. Validate all required keys and typed values after merging.
5. Fail fast on missing/invalid entries without printing secrets.

### An Ordering Hazard

A loader configured with `override=True` can overwrite CI-injected variables with a file committed or left in the workspace. Always verify override policies and file placement. Never assume "CI environment always wins" if a loader overrides it.

## 43. Do Not Confuse File Encoding with Environment Variables

A `.env` file may be saved as UTF-8, UTF-8 with BOM, UTF-16, or another encoding depending on editor settings. Loaders must **decode bytes into text** before parsing keys and values.

Symptoms of encoding mismatches:

- The loader misses the first key because BOM bytes attach to its name.
- Non-ASCII keys or values show mojibake.
- Process throws invalid-encoding or parser errors.
- A key looks right on screen yet fails exact string equality.
- CRLF line endings leave stray `\r` characters when handled poorly.

### Principles

- Choose an encoding **supported by your loader** (commonly UTF-8 in modern projects, though verify per parser).
- Standardize editor and source-control config.
- Avoid batch-converting encodings across an entire repo without approval.
- For non-ASCII values, test decoding and env passing on both Windows and Linux runtimes.
- Never try to fix mis-decoded bytes by changing `LC_COLLATE`.

### Watch Out for BOMs

A UTF-8 BOM may be stripped by one parser while another includes it in the first key's name. "First key missing while subsequent keys work" is a classic clue to inspect the **leading bytes of the file**, not immediately edit `PATH`.

## 44. CRLF, Newlines, and Multiline Values

Windows commonly uses CRLF (`\r\n`), while Unix-like systems commonly use LF (`\n`). Well-written dotenv parsers handle both, yet simple custom readers often get them wrong.

### The Trailing `\r` Bug

A naive parser splitting lines on `\n` without trimming `\r` can produce:

~~~text
APP_MODE → "development\r"
~~~

That string does not equal `"development"`. When string comparisons fail unexpectedly, inspect whitespace and control characters rather than elevating privileges or changing machine-wide settings.

### Multiline Strings

Some dotenv parsers support escaped newlines or quoted multiline values:

~~~dotenv
WELCOME_MESSAGE="First line\nSecond line"
~~~

Yet `\n` interpretation depends on parser, quoting, and version. For long multiline blobs like certificates or private keys, prefer **dedicated files or secret stores** with proper permissions instead of stuffing everything into a single dotenv line.

## 45. Do Not Force Every Kind of Data into `.env`

`.env` fits simple `NAME=value` pairs. It is poorly suited for many other needs:

| Need | Format / mechanism to consider |
| --- | --- |
| A few local config keys | Dotenv with an explicit loader |
| Nested objects or arrays | JSON, TOML, YAML + schema parser |
| Secret rotation and leases | Secret manager |
| Per-run CLI options | Validated flags/arguments |
| Per-user persistent settings | User config directory / settings API |
| Per-host service config | Service manager / orchestrator config |
| Public frontend settings | Reviewed build/runtime public config |
| Binary data or certificates | File / secret volume with access controls |

### Avoid Overloading Complex Strings

~~~dotenv
APP_SETTINGS={"limits":{"a":1},"servers":["a","b"]}
~~~

A loader reads that line as a **string**, not an automatically parsed JSON object. Turning it into an object requires a second JSON parse and double-escaping across both grammars.

The more parsing layers you stack, the higher the risk of version quirks and quoting bugs. Choose formats matching your consumers.

## 46. Application Startup and Ordered Config Validation

An application should follow a clear configuration pipeline:

~~~mermaid
flowchart TD
    A["Process starts with env from launcher"] --> B{"Local .env enabled?"}
    B -->|Yes| C["Parse .env via chosen loader"]
    B -->|No| D["Keep launcher environment"]
    C --> E["Merge according to documented precedence"]
    D --> E
    E --> F["Validate required keys and value types"]
    F --> G{"Valid?"}
    G -->|No| H["Fail with safe error: names/rules, not secrets"]
    G -->|Yes| I["Create typed immutable config"]
    I --> J["Initialize dependencies and application"]
~~~

### Why Validate Before Opening Connections?

If `DATABASE_URL` is missing or `APP_PORT` is invalid, the app should fail early before starting HTTP servers, database pools, or background workers.

### Illustrative Configuration Contract

| Key | Requirement | Type after validation |
| --- | --- | --- |
| `APP_MODE` | `development`, `test`, or `production` | Controlled enum/string |
| `APP_PORT` | Integer from 1 to 65535 | Number |
| `LOG_LEVEL` | One of `debug`, `info`, `warn`, `error` | Enum |
| `FEATURE_ENABLED` | Case-insensitive `true`/`false` | Boolean |
| `DATABASE_URL` | Required in relevant environments | Validated secret/URI |
| `REQUEST_TIMEOUT_MS` | Positive integer within allowed range | Number |

**Validation** must run regardless of whether values came from `.env`, CI, CLI, or a secret manager. A file-reading library never guarantees business validity.

## 47. The "Edited `.env` Yet App Still Uses Old Values" Error

Possible causes:

- The application reads `.env` **only at startup**; the running process has not been restarted or reloaded.
- You edited a different file from the **file the loader actually opens**.
- Existing environment variables won because `override=false`.
- The tool/framework loaded `.env.local` or a mode-specific file with higher precedence.
- A frontend build **baked values in at build time**.
- A running container keeps the environment from **when the container was created**, ignoring later host file edits.
- A process manager caches config or requires its own reload signal.
- A config module read env before the loader ran.
- The parser rejected the new key/value due to encoding, quotes, or whitespace.
- Another script overwrote the variable after the loader ran.

### Proper Fix

Verify the loader/version, file path, load timing, source precedence, and target process. **There is no need to alter machine-wide environment** to fix an un-restarted app; nor will a restart fix wrong precedence or editing the wrong file.

### For Containers

Editing a host `.env` file does not update a running container's environment. Perform the proper deployment/lifecycle operation to recreate the container/process with new config under controlled procedures. Do not assume `docker compose restart` reapplies every environment change; check how Compose recreates containers.

## 48. Loader Errors Are Not Operating System Errors

An error message like:

~~~text
Missing required setting: APP_PORT
~~~

often comes from the **application configuration validator**, even when `.env` sits right there on disk.

Possible causes:

- The file was never loaded.
- The file uses a different key name, e.g., `APP-PORT` instead of `APP_PORT`.
- The loader opened the wrong file.
- The variable has an empty or invalid value.
- Existing environment overrode it via precedence.
- The parser failed on BOM, quoting, or key format.
- Validation ran before the loader.
- The key lives in a config object while the app reads the process environment.

### Separating Error Sources

| Error | Likely layer |
| --- | --- |
| `ENOENT` opening `.env` | Path / filesystem / working directory |
| `EACCES` / Access denied reading file | Identity / permissions |
| Parser error | Encoding / grammar / loader |
| Missing key | Merge / precedence / key naming |
| Type validation error | Value / schema |
| Connection refused after load | Network / service, not necessarily env |
| App uses old config | Lifecycle / cache / override |
| Parent terminal lacks variable | Child env isolation, often expected |

Never alter file permissions just because the app reports a missing key; first prove the file **failed to open due to permissions**.

## 49. End-to-End Example: Separating Local Files, Environment, and Validation

Suppose a small Python application requires:

- `APP_MODE` in `development`, `test`, or `production`.
- `APP_PORT` as an integer 1–65535.
- `FEATURE_ENABLED` as a Boolean.
- A `.env` file loaded only when explicitly chosen in local workflows.
- Launcher-provided environment **taking precedence over the local file**.
- No secret printing, no parent-environment edits, and no file writes.

### Illustrative Layout

~~~text
demo-config/
  .env.example
  app.py
  .env                 # optional local-only; do not commit real values
~~~

`.env.example`:

~~~dotenv
APP_MODE=development
APP_PORT=8080
FEATURE_ENABLED=false
~~~

If a local `.env` exists, it uses similar dummy values. The code itself **never creates this file**; the developer/operator provides it explicitly per project workflow.

### `app.py` Code

~~~python
from __future__ import annotations

import os
from pathlib import Path
from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
LOCAL_ENV_FILE = HERE / ".env"

ALLOWED_MODES = {"development", "test", "production"}


def parse_mode(raw: str) -> str:
    mode = raw.strip().lower()
    if mode not in ALLOWED_MODES:
        raise ValueError("APP_MODE must be development, test, or production")
    return mode


def parse_port(raw: str) -> int:
    if not raw.isdecimal():
        raise ValueError("APP_PORT must contain decimal digits")
    port = int(raw)
    if not 1 <= port <= 65535:
        raise ValueError("APP_PORT must be between 1 and 65535")
    return port


def parse_bool(raw: str) -> bool:
    value = raw.strip().lower()
    if value == "true":
        return True
    if value == "false":
        return False
    raise ValueError("FEATURE_ENABLED must be true or false")


def build_settings() -> dict[str, object]:
    defaults = {
        "APP_MODE": "production",
        "APP_PORT": "8080",
        "FEATURE_ENABLED": "false",
    }

    # Only non-secret local settings for this teaching example.
    local_values = (
        dotenv_values(LOCAL_ENV_FILE, encoding="utf-8")
        if LOCAL_ENV_FILE.is_file()
        else {}
    )

    # Documented precedence: launcher's process env > .env > defaults.
    merged = {**defaults, **local_values, **os.environ}

    def required_string(name: str) -> str:
        value = merged.get(name)
        if not isinstance(value, str):
            raise ValueError(f"{name} must be a string")
        return value

    return {
        "mode": parse_mode(required_string("APP_MODE")),
        "port": parse_port(required_string("APP_PORT")),
        "feature_enabled": parse_bool(required_string("FEATURE_ENABLED")),
    }


if __name__ == "__main__":
    settings = build_settings()
    print(
        "Config validated:",
        "mode=" + settings["mode"],
        "port=" + str(settings["port"]),
        "feature_enabled=" + str(settings["feature_enabled"]),
    )
~~~

Running this example requires `python-dotenv` installed in the Python environment. It uses `dotenv_values` so it **does not mutate the process environment**, instead merging data into a dictionary. No secrets exist in this sample schema.

### Cases to Verify

1. With no `.env` and no launcher variables, the app uses defaults.
2. If local `.env` has `APP_PORT=9090`, the app uses 9090 when environment does not override.
3. If the launcher sets `APP_PORT=7070`, the app uses 7070 per documented precedence.
4. If `APP_PORT=wrong`, the app raises a validation error instead of silently picking another number.
5. If `FEATURE_ENABLED=False`, the parser returns Boolean `False` rather than `bool("False")` returning `True`.
6. If run from a different CWD than `.env`'s directory, the code still finds the file via `__file__`.
7. If the file contains a bare key without a value and the parser returns `None`, the validator raises a clear error.
8. Editing the file causes no automatic reload; the next process launch re-reads it.

### Limitations of This Example

- `Path.is_file()` and `dotenv_values()` are not atomic: the file could change between check and read.
- Use only with trusted local files; parsers may handle expansion differently by version.
- Production deployments might **skip reading `.env` altogether**, relying solely on launcher env or secret managers.
- No distributed config, encryption, or schema migration is included.
- Real apps must avoid printing full settings when secrets exist; here only three non-sensitive demo values are printed.
- Type annotation `dict[str, object]` requires a Python version supporting built-in generics (Python 3.9+; annotations here are illustrative).

## 50. Scenario A: File Exists, Yet Application Misses the Key

### Context

In the project root:

~~~dotenv
APP_MODE=development
~~~

Yet inside the application:

~~~python
import os
print(os.getenv("APP_MODE"))
~~~

returns `None`.

### Ordered Hypotheses

1. The application **never called a dotenv loader**.
2. The loader ran, yet looked in a **different CWD**.
3. The parser rejected or skipped the key due to grammar or encoding.
4. A module read `os.environ` before the loader executed.
5. The loader parsed into a **separate dictionary** instead of updating the environment.
6. The variable was loaded under a **different key name** from what the app reads.
7. A running process was never restarted/reloaded after the file was edited.

### Verification Steps

- Check the launch command and runtime/version.
- Confirm the exact absolute path the loader is reading.
- Inspect loader return values/errors **without printing secrets**.
- Test with a non-sensitive demo key `APP_MODE`.
- Distinguish `load_dotenv` from `dotenv_values`.
- Check the value after loading **inside the application process itself**, not just the parent terminal.

**Never run `chmod 777 .env` or `sudo`** without proof of a permission error. A readable file that was never opened by a loader still yields `None`.

## 51. Scenario B: Does the CI Variable Beat `.env`?

### Context

A CI job injects:

~~~text
APP_MODE=production
~~~

Yet `.env` in the workspace contains:

~~~dotenv
APP_MODE=development
~~~

The result depends on the loader and precedence:

| Policy | Possible outcome |
| --- | --- |
| Existing environment wins | `production` |
| Dotenv file overrides existing env | `development` |
| Framework-specific multi-file precedence | Depends on mode, file order, and tool version |
| App reads file into object and ignores env | Follows app-created config object |
| CLI flag beats everything | Follows defined flag |

### Designing to Avoid Surprises

1. Document the source ordering.
2. Disable loading local `.env` in production unless explicitly required.
3. Write unit tests for key collisions.
4. Fail fast if an essential value is invalid.
5. Never print secret values to prove precedence.
6. When origin tracing is needed, log **source categories** such as `source=CI` or `source=local_file`, never raw secret values.

### Note

Some tools allow override flags that let a local file overwrite CI environment variables even when a team assumed "CI always wins." Precedence **must be explicitly configured**, not merely hoped for.

## 52. Scenario C: Compose Maps Ports Right, Yet App Lacks `APP_PORT`

### Context

`.env` file:

~~~dotenv
APP_PORT=8080
~~~

Compose:

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    ports:
      - "${APP_PORT}:8080"
~~~

The host port interpolates properly, yet the process inside the container reports `APP_PORT` missing from its environment.

### Why?

Compose used `APP_PORT` solely to **render the port mapping**; nothing in the service config instructed Compose to create that environment variable inside the container.

### Fix at the Right Layer

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    ports:
      - "${APP_PORT:-8080}:8080"
    environment:
      APP_PORT: "${APP_PORT:-8080}"
~~~

Now service `environment` declares the variable. Container lifecycle, app listening port, and image settings still require verification. **A host port mapping does not guarantee the process listens on that port.**

### Never Use Resolved Production Configs as Screenshots/Examples

Real configs may hold secrets. Inspect using dummy environments and redaction; never post raw `docker compose config` output into tickets.

## 53. Scenario D: Edited `.env`, Yet App/Container Did Not Change

### Common Causes

- The loader runs only at startup.
- The app reads a different file.
- The new file value was overridden by existing env.
- Config lives in a cached module/object.
- Frontend needs rebuilding because values were bundled at build time.
- The container must be recreated with the updated environment.
- Process manager restarted/reloaded the wrong component.
- The app pulls config from a secret manager/remote source with higher precedence than local files.

### Safe Diagnosis

Check **read timing, running process, source precedence, and reload mechanism**. Use demo variables and inspect only key names and sources.

**Never randomly delete containers, edit the registry, disable execution policy, or restart production services** just because a value did not update. Follow deployment procedures and impact assessments for every lifecycle action.

## 54. Scenario E: Two Developers, Same File, Different Outcomes

### Context

Developer A opens a shell and sees `APP_MODE` set; Developer B `cd`s into the same project and sees nothing.

Possible reasons:

- A has a `direnv` hook installed; B does not.
- A had User/Machine environment variables set before opening the terminal.
- A runs via an IDE launch configuration that loads the file.
- A runs Docker Compose or a framework with auto-loading.
- B runs the script from PowerShell/CMD without an equivalent loader.
- A and B run different runtime/parser versions.
- The two machines actually have different `.env` files (since `.env` is gitignored).
- A and B have different CWDs and loader search paths.

### Workflow-Level Fix

Declare loaders and versions in project dependencies, provide a secret-free `.env.example`, and document file paths, precedence, and standard launch commands. Avoid asking everyone to customize global profiles for problems solvable within project tooling.

## 55. Decision Tree When `.env` Exists Yet Values Are Missing

~~~mermaid
flowchart TD
    A["App does not see expected config"] --> B{"Is there a loader or runtime --env-file?"}
    B -->|No| C["Install/choose and invoke a reader"]
    B -->|Yes| D{"Was the right file read?"}
    D -->|No| E["Check cwd, absolute path, mode"]
    D -->|Yes| F{"Did parser extract right key/value?"}
    F -->|No| G["Check encoding, quotes, comments, expansion"]
    F -->|Yes| H{"Where were values placed?"}
    H -->|Process env| I["Check current process, overrides, and timing"]
    H -->|Config object| J["Read config object instead of process env"]
    I --> K{"Do values pass validation?"}
    J --> K
    K -->|No| L["Check empty/missing, types, schema"]
    K -->|Yes| M["Check runtime lifecycle and consumer"]
~~~

### Quick Verification Questions

| Question | What to check |
| --- | --- |
| Which loader runs? | Dependency/API/CLI flag/framework behavior |
| Where is the file searched? | Absolute path of the file opened |
| Which grammar? | Quote/comment/expansion/CRLF rules |
| Where is it written? | Process env, config object, container env, or Compose interpolation |
| When is it loaded? | Startup, import, build, per request, or reload |
| Who wins precedence? | Current env, local file, flags, defaults, secrets |
| Is the data valid? | Type/range/enum/required keys |
| Any secrets involved? | Never print raw values or entire environment |
| Which target process? | Terminal, Node/Python app, container, worker, scheduled task |

Only after verifying these layers can you conclude whether the fault is a missing file, permissions, parser quirk, override, or wrong consumer.

## 56. Troubleshooting Table

| Symptom | Likely cause | Check / fix |
| --- | --- | --- |
| `.env` exists yet `printenv APP_MODE` is empty | Shell does not auto-load the file | Identify loader; shells do not auto-load |
| App sees value, parent shell sees empty | Loader updated app process environment | Normal parent/child scope |
| Python `os.getenv` empty after `dotenv_values` | Parsed into dictionary only | Read `values` or use `load_dotenv` per design |
| Node `process.env` empty | Missing loader, wrong path, loaded too late | Check entrypoint/import order/path/version |
| Node `--env-file` rejected | Older Node version / different flags | `node --version`, `node --help` |
| `.env` yields unexpected value | Precedence/override/multi-file | Check source order, test collision |
| CI variable overwritten by local file | Loader override enabled | Fix policy and test |
| `false` becomes Boolean true | Used string truthiness | Strict Boolean parser |
| `APP_PORT` type error | Environment values are strings | Parse integer and validate range |
| Empty value treated as missing | Fallback/validation conflated states | Distinguish empty from unset |
| URL with `#` truncated | Inline comment/quoting rules | Quote per exact loader |
| Value containing `=` truncated | Homemade parser split on all `=` | Use a maintained parser |
| `${VAR}` left unexpanded | Loader lacks expansion support | Compute post-parse or enable supported feature |
| `source .env` fails with command not found | File is not shell-compatible syntax | Do not `source`; use dotenv parser |
| `source .env` runs unexpected commands | `source` executes shell code | Source only trusted shell files |
| `set -a` leaves unwanted env vars | Auto-exported shell variables | Use isolated scope/loader |
| CMD `APP_MODE=dev` gives not recognized | Not CMD `SET` syntax | Use `set "APP_MODE=dev"` |
| PowerShell `Get-Content` shows text yet `$env:...` empty | `Get-Content` does not load env | Use a loader or explicit scope assignment |
| First key in file missing | BOM/encoding or parser issue | Inspect leading bytes and encoding |
| Value contains trailing `\r` | CRLF mishandled | Use parser/line-ending normalization |
| App misses file when launched from IDE | CWD differs from project root | Use absolute path / script root |
| File loaded yet another module keeps old config | Module read env before loader | Load earlier / initialize explicitly |
| Frontend runtime does not change | Values baked in at build time | Distinguish build-time vs. runtime |
| Compose port right yet container lacks env | Interpolation != container env | Use `environment`/`env_file` |
| `docker compose --env-file` didn't inject into app | Used for interpolation, not container env | Add service-level env injection |
| Container restarted yet kept old values | Restart does not always recreate container env | Check deployment lifecycle |
| `docker compose config` leaked secrets | Debug output prints resolved config | Use dummy values/redaction |
| File committed despite `.gitignore` | File was already tracked | Untrack/purge history and rotate credentials |
| Secret appeared in logs | Printed full env/config or raw errors | Redact and restrict access |
| Two shells give different results | Different hooks/profiles/User/Machine env | Compare exact launcher and process |
| Service-started app lacks env | Services skip user profiles and `.env` | Configure env/loader at service launch |
| Non-ASCII text garbled | Encoding/BOM/code page | Verify raw bytes and decoder |
| `source .env` ran yet child missed variables | Variables were not exported | Check scoping/exporting loader (trusted files only) |

## 57. Practice Exercises with Answers

These exercises use non-sensitive dummy values. Bash, Python, Node, Docker, and PowerShell steps require the **appropriate runtime/tool already installed**, without editing User/Machine environment, opening broad permissions, or creating real secrets. Work in an isolated learning directory and never run container or service commands on production environments.

### Exercise 1 — Does Having `.env` Automatically Create Variables?

**Question:** Create `.env` with `APP_MODE=development` and run `echo "$APP_MODE"` in Bash. Is it guaranteed to equal `development`?

**Answer:** No. The shell does not auto-load `.env`; a loader or explicit configuration step is required. Any existing value could also come from elsewhere.

### Exercise 2 — Responsible Component

**Requirement:** List three valid ways an application can receive values from `.env`.

**Answer:** Calling a dotenv library inside the app; a runtime flag like Node `--env-file` on supporting versions; a framework/launcher/container service configured to read the file. All require an active **reading component**.

### Exercise 3 — Shell Variable vs. Environment

**Scenario:** In Bash you run `APP_MODE=dev` and launch a child Bash; the child does not see the variable.

**Answer:** The variable was not exported. In a test shell:

~~~bash
export APP_MODE=dev
bash -c 'printf "%s\n" "$APP_MODE"'
~~~

The child inherits exported environment, rather than reading `.env` itself.

### Exercise 4 — Single-Command Scope

**Requirement:** Run a tool with `APP_MODE=test` without putting it in your login profile.

**Answer:**

~~~bash
APP_MODE=test my-app
~~~

This POSIX-like shell pattern scopes the environment variable to one command (assuming `my-app` exists and is trusted); it is not CMD or PowerShell syntax.

### Exercise 5 — Parent/Child Environment

**Question:** Python calls `load_dotenv()` and exits; does the variable appear in the terminal that launched Python?

**Answer:** No. The loader updates Python's process environment if configured to do so; a child cannot directly mutate an existing parent shell's environment.

### Exercise 6 — What Types Do Environment Values Have?

**Scenario:** `FEATURE_ENABLED=false`, yet Python `bool(os.getenv("FEATURE_ENABLED"))` returns `True`. Why?

**Answer:** `"false"` is a non-empty string. Parse `true`/`false` literals per schema and reject invalid values.

### Exercise 7 — Missing vs. Empty

**Question:** How does `OPTIONAL_NOTE=` differ from omitting `OPTIONAL_NOTE` entirely?

**Answer:** One is an empty string, while the other is missing from the file. Merging and validation must distinguish them; outer environment may still supply the key.

### Exercise 8 — Precedence Rule

**Scenario:** Shell injects `APP_PORT=7070`, `.env` has `APP_PORT=8080`, loader uses `override=False`.

**Answer:** Under a non-overriding loader policy, the process keeps `7070`. With override enabled, it could switch to `8080`; check your exact library and version.

### Exercise 9 — Wrong Working Directory

**Scenario:** App runs from `/tmp`, `.env` is in `/srv/app`, and the loader opens `./.env`.

**Answer:** It tries to open `/tmp/.env`. Pass an absolute path anchored to project/script root or configure the working directory explicitly, rather than altering file permissions first.

### Exercise 10 — Spaces in Values

**Requirement:** Represent a message containing spaces in a form accepted by many dotenv parsers.

**Answer:**

~~~dotenv
WELCOME_MESSAGE="Hello local environment"
~~~

Verify quote/escape grammar against your loader; never assume an unquoted line is a valid Bash assignment.

### Exercise 11 — Equals Signs in Values

**Scenario:** A homemade parser uses `line.split("=")[1]` on a URL containing multiple `=` characters.

**Answer:** The value gets truncated. Use a maintained dotenv parser with clear lexical rules instead of naive splitting.

### Exercise 12 — `#` in Values

**Question:** Why can `GREETING=Hello #team` differ from `GREETING="Hello #team"`?

**Answer:** Some parsers treat `#` in unquoted values as an inline comment depending on context. Quote/escape per your parser to preserve literal `#`.

### Exercise 13 — Expansion

**Scenario:** `API_URL=${BASE_URL}/api` still contains literal `${...}` after loading.

**Answer:** The loader may not support variable expansion or needs an extension/option. Compute derived strings in app code after parsing, or pick a loader with verified expansion semantics.

### Exercise 14 — Is `source .env` Safe on Untrusted Input?

**Answer:** No. Bash `source` executes the file as shell code, including command substitutions and arbitrary commands. Parse `.env` as data with a dotenv parser; never `eval`/`source` untrusted files.

### Exercise 15 — Shell-Compatible Env File

**Requirement:** State the conditions for using `. ./trusted-env.sh` safely.

**Answer:** The file must be a **trusted shell script intentionally permitted to execute**, not merely labeled dotenv. Account for side effects, exports, and scope; consider a subshell to bound environment changes.

### Exercise 16 — `set -a` Is Not a Parser

**Question:** Does `set -a; . ./.env; set +a` safely parse every dotenv grammar?

**Answer:** No. `source` remains shell evaluation, subject to shell quoting, expansion, and command execution. `set -a` simply auto-exports variables under shell semantics.

### Exercise 17 — Python Loader

**Requirement:** Load `.env` in the same directory as `app.py` via `python-dotenv` without overriding existing env.

**Answer:**

~~~python
from pathlib import Path
from dotenv import load_dotenv

env_file = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_file, override=False, encoding="utf-8")
~~~

Requires `python-dotenv` installed in the right Python environment.

### Exercise 18 — Python Dictionary Does Not Modify `os.environ`

**Question:** After `values = dotenv_values(".env")`, will `os.getenv("APP_MODE")` necessarily return the value from the file?

**Answer:** No. `dotenv_values` returns an independent mapping; the app must read `values` or call a loader that mutates the environment.

### Exercise 19 — Validating Port

**Requirement:** Validate `APP_PORT` as a valid number instead of using the raw string directly.

**Answer:**

~~~python
import os

raw = os.getenv("APP_PORT", "8080")
port = int(raw)
if not 1 <= port <= 65535:
    raise ValueError("APP_PORT out of range")
~~~

Minimal snippet: `int` raises on non-numeric input; production code should handle exceptions and validate empty/format cleanly.

### Exercise 20 — Node `process.env`

**Question:** Does `process.env.APP_MODE` existing prove `.env` was read?

**Answer:** No. It could come from the launcher, CI, other code, or a container; verify the source and loader.

### Exercise 21 — Node `dotenv`

**Requirement:** Use CommonJS `dotenv` with `.env` in CWD without overwriting existing variables.

**Answer:**

~~~javascript
require("dotenv").config({ path: ".env", override: false });
~~~

Requires `dotenv` installed; relative paths depend on working directory. Pass an absolute path when stability across launch directories is required.

### Exercise 22 — Node Native Env File

**Question:** Does `node --env-file=.env app.js` work on every Node version?

**Answer:** No. Introduced in Node.js 20.6; check your runtime's version, help output, grammar, and precedence.

### Exercise 23 — Import Order

**Scenario:** A Node module reads `process.env` on import, yet `dotenv` is called after requiring that module.

**Answer:** The module may have already read old values. Load env before evaluating config modules or initialize explicitly; in ESM, account for static import evaluation order.

### Exercise 24 — Frontend Secret

**Scenario:** A build tool embeds `API_TOKEN` from `.env` into browser JS. Is the secret still protected?

**Answer:** No. Anything in a client bundle is visible to users. Never expose secrets to frontend env builds; keep credentials server-side or in secret stores.

### Exercise 25 — Framework Autoload

**Question:** Why do some projects see env from files without calling `dotenv.config()`?

**Answer:** A framework, toolchain, or launcher may auto-load files. Verify the framework/version, searched files, mode, and precedence—never assume every Node/Python app auto-loads `.env`.

### Exercise 26 — Docker Compose Interpolation

**Scenario:** `.env` has `APP_PORT=8080`, Compose uses only `ports: ["${APP_PORT}:8080"]`. Will the container necessarily receive `APP_PORT`?

**Answer:** No. It may be used solely for **Compose interpolation** to build the port mapping. Add `environment` or `env_file` to pass the variable into the container.

### Exercise 27 — Docker Compose `environment`

**Requirement:** Declare an env entry in a Compose service pulled from a Compose variable with fallback 8080.

**Answer:**

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    environment:
      APP_PORT: "${APP_PORT:-8080}"
~~~

Illustrative config only; no need to run an image for the exercise.

### Exercise 28 — Compose `env_file`

**Requirement:** Use `./service.env` to supply variables to a container service.

**Answer:**

~~~yaml
services:
  web:
    image: example.invalid/team/web:demo
    env_file:
      - ./service.env
~~~

Follows Compose grammar and path resolution, not Bash `source` semantics.

### Exercise 29 — Two Types of Env File

**Question:** Is `docker compose --env-file ./x.env` automatically equivalent to `env_file: ./x.env` inside a service?

**Answer:** No. The CLI flag supplies an **interpolation** source, whereas the service field injects variables into the container. They operate at different layers.

### Exercise 30 — `docker run`

**Question:** Must `docker run --env-file local.env` use the exact same grammar as Node `dotenv` or Compose?

**Answer:** No. Docker CLI has its own parser and rules. Verify quotes, comments, and expansion against the Docker version in use.

### Exercise 31 — PowerShell and `.env`

**Question:** Does `Get-Content -LiteralPath ".env"` create `$env:APP_MODE`?

**Answer:** No. It reads text lines; setting environment requires a loader or controlled parser logic. Never build a general parser solely out of `-split '='`.

### Exercise 32 — Assigning Variables in PowerShell

**Requirement:** Set `APP_MODE=test` in the running PowerShell process.

**Answer:**

~~~powershell
$env:APP_MODE = 'test'
~~~

New child processes can inherit it, while other terminals and persistent `User`/`Machine` settings remain unchanged.

### Exercise 33 — CMD

**Requirement:** Set `APP_MODE=development` in a CMD script/session.

**Answer:**

~~~bat
set "APP_MODE=development"
echo %APP_MODE%
~~~

A bare `APP_MODE=development` line is not a CMD `SET` command.

### Exercise 34 — `setx`

**Question:** Is `setx` a good way to load a local `.env` for a test command?

**Answer:** No. `setx` mutates persisted environment per mode, has side effects, and does not update the current process environment directly like `set`. Use an appropriate scope, test shell, or loader.

### Exercise 35 — `direnv`

**Scenario:** `cd project` populates env on Machine A yet not on Machine B.

**Answer:** Machine A likely has a `direnv` shell hook or IDE integration configured; Bash/PowerShell themselves do not auto-load `.env`. Check tool hooks, trust approvals, and config files.

### Exercise 36 — `.gitignore`

**Question:** Does adding `.env` to `.gitignore` remove a previously committed secret from history?

**Answer:** No. Ignore rules affect untracked files; secret exposure requires credential rotation/revocation and remediation per source-control/security procedures.

### Exercise 37 — BOM and Encoding

**Scenario:** The first key in `.env` goes unrecognized, while later keys work.

**Answer:** Likely a UTF-8 BOM/encoding issue or stray leading character. Inspect raw bytes and parser options; do not assume permissions or `PATH` caused it.

### Exercise 38 — CRLF

**Scenario:** A value meant to be `development` arrives as `development\r`.

**Answer:** A line reader failed to strip CRLF properly. Use a dotenv parser tested against your encoding and line endings instead of stripping text on vague assumptions.

### Exercise 39 — Reload

**Question:** Does editing `.env` on the host automatically update a running container's environment?

**Answer:** No. Environment is established by process/container lifecycle; deploy, recreate, or reload via authorized mechanisms rather than merely editing a host file.

### Exercise 40 — Three Diagnostic Facts

**Requirement:** Name at least three pieces of evidence to gather before reporting "`.env` isn't working."

**Answer:** Identify **loader/framework/runtime**, **exact absolute file path and read timing**, **target process**, **active precedence**, **grammar/encoding**, and **post-validation values** (key names and status only, never secrets). Never draw conclusions from a terminal separate from the application process.

## 58. Checklist Before Using `.env` in a Project

- [ ] Understand `.env` is a config convention, not auto-loaded by OS or shell.
- [ ] Identified the exact **reading component** and loader version.
- [ ] Avoided assuming all dotenv parsers share identical syntax.
- [ ] Verified the exact absolute path of the `.env` file being read.
- [ ] Distinguished working directory, script directory, and project root.
- [ ] Checked whether the loader auto-discovers the file or requires an explicit path.
- [ ] Distinguished shell variables from exported environment variables.
- [ ] Understand children inherit env at spawn and cannot mutate an already-running parent.
- [ ] Verified whether the loader updates process env or returns a config object.
- [ ] Distinguished unset, empty, and non-empty values.
- [ ] Remembered env values are **strings** prior to typed schema parsing.
- [ ] Avoided using `"false"` string truthiness for Booleans.
- [ ] Validated numeric ranges, enums, and required keys.
- [ ] Established clear precedence among defaults, local files, deployment env, flags, and secrets.
- [ ] Tested collisions when the same key appears in multiple sources.
- [ ] Verified the library/runtime's `override` policy.
- [ ] Tested values with spaces, `#`, `=`, and quotes.
- [ ] Remembered `${KEY}` variable expansion is not universal across loaders.
- [ ] Avoided `source`/`eval` on untrusted `.env` files.
- [ ] Used `source` only on files intentionally written as trusted shell code.
- [ ] Avoided treating `set -a` as a dotenv parser.
- [ ] Installed `python-dotenv` in the exact target Python environment.
- [ ] Distinguished `load_dotenv` from `dotenv_values`.
- [ ] Ensured loaders run before modules reading configuration.
- [ ] Checked Node version before using `--env-file`.
- [ ] Avoided accidentally stacking two loaders with conflicting precedence.
- [ ] Checked framework mode-specific files and build-time vs. runtime distinctions.
- [ ] Kept secrets out of public frontend JS bundles.
- [ ] Understood Compose `.env` interpolation does not inject variables into containers automatically.
- [ ] Distinguished Compose CLI `--env-file` from service `env_file`.
- [ ] Used `environment`/`env_file` whenever container apps need variables.
- [ ] Verified path resolution rules for each Compose file.
- [ ] Avoided assuming Docker `run --env-file` grammar matches Compose or Node.
- [ ] Avoided printing raw `docker compose config` when secrets exist.
- [ ] Remembered PowerShell `Get-Content` only reads text.
- [ ] Remembered CMD `set` does not read dotenv files.
- [ ] Avoided using `setx` to test short-lived local variables.
- [ ] Distinguished `direnv`/IDE hooks from default shell behavior.
- [ ] Remembered `.env` is plaintext and exposed if saved in Git, artifacts, or logs.
- [ ] Kept `.env.example` free of real credentials.
- [ ] Remembered `.gitignore` does not remove previously tracked files or history.
- [ ] Treated exposed secrets as requiring revocation/rotation, not merely deleting the file.
- [ ] Never logged full `process.env`, `os.environ`, or settings objects.
- [ ] Scoped secrets to the exact processes that need them and limited child inheritance.
- [ ] Used deployment secret managers/identities when appropriate.
- [ ] Verified encoding, UTF-8 BOM, CRLF, and multiline grammar.
- [ ] Avoided re-encoding an entire repository just because one file had wrong line endings.
- [ ] Understood applications/containers may need reload/recreation after env edits.
- [ ] Verified the actual file, target process, load timing, and precedence.
- [ ] Validated merged config and failed fast without exposing raw secrets.
- [ ] Added unit tests for unset/empty/invalid/override cases using dummy values.
- [ ] Can clearly state **who loads, when it loads, where it loads into, and who reads the values**.

## 59. Key Takeaways

**A `.env` file by itself never creates environment variables.** It is merely data on disk. A configured **reading component**—a dotenv library, runtime flag, framework, process manager, container launcher, or application logic—must deliver keys and values to where they are consumed. Bash, CMD, and PowerShell do not scan folders and auto-load `.env` by default. When an app sees a variable, that value may come from the shell, CI, or container rather than a file.

**Separate the file, the process environment, and the config object.** `load_dotenv` can update the Python process's environment, while `dotenv_values` returns an isolated dictionary. Node.js exposes `process.env` and supports `dotenv` or `--env-file` on newer versions. A child cannot directly update a parent process's environment; variables pass to children at spawn time. All environment values require **validation and type parsing**: `"false"` is not automatically Boolean false, `"8080"` is not automatically an integer, and empty is not unset.

**There is no universal dotenv grammar or precedence across tools.** Quotes, `#`, escaped newlines, `${VAR}` expansion, `export` prefixes, BOM/CRLF, and duplicate keys are handled differently by different parsers. In Docker Compose, `.env` can drive **Compose interpolation**, whereas service `environment`/`env_file` configure the container environment. Docker `run --env-file`, Node, Python, and PowerShell all follow separate rules. Know **which loader, which version, which file, when it loads, and what override policy applies**.

**`.env` is not a secret-protection mechanism.** Files are generally plaintext; leading dots, `.gitignore`, or moving values into environment does not encrypt data. Never `source`/`eval` untrusted files, never dump entire environments or configs into logs, never embed secrets into frontend bundles, and never treat deleting a committed file as complete remediation for secret exposure. In production, rely on secret managers, least privilege, and deployment-controlled config sources.

The durable workflow is: **pick source → load with explicit component → merge per documented precedence → validate required keys and typed schema → build app config → pass only needed values to child processes**. When troubleshooting, gather evidence at the exact layer: which file path was opened, did the parser accept the key, is the variable in the process or an object, which source won collisions, and did the app/container reload or recreate at the right time. Separating those layers yields shell scripts and automation that are easy to verify, portable to deploy, and resistant to accidental secret leaks.

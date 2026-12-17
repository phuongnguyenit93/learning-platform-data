# Distinguishing Dotenv Syntax from Shell Script Syntax

A project has a `.env` file:

```dotenv
APP_MODE=development
PORT=8080
LOG_LEVEL=info
```

Learners see lines resembling Bash variable assignments and run `source .env`. Some values appear in their shell, yet child programs still miss them unless variables were **exported**; and when contents contain spaces, `#`, `$`, quotes, or shell commands, results diverge from expectations. Passing that same file to Docker Compose, a dotenv library, CMD, or PowerShell offers no guarantee of identical behavior.

**Why:** `.env` is typically a **configuration file format storing name–value pairs for a loader (dotenv parser)**, whereas a shell script is **executable program code** run by a shell with expansion, quoting, command execution, control flow, and process state. The two may look alike on simple lines yet are not the same language.

This lesson belongs to the **Tool Environments** chapter, module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, where you learn shells, `PATH`, quoting, environment variables, pipelines, exit codes, Bash, and PowerShell for safe, verifiable automation. Within this scope, `.env` is treated as **configuration input**, never assumed to be authorized executable code.

After this lesson, you will be able to:

- Distinguish **dotenv files**, **shell variables**, **process environment variables**, and **Bash/PowerShell/CMD scripts**.
- Explain why there is no single dotenv semantics shared across all parsers.
- Compare variable assignment, quoting, escaping, comments, variable interpolation, newlines, and `export` across environments.
- Use tool-appropriate loaders, verify precedence against existing variables, and pass variables to child processes.
- Recognize the risks of **`source .env` executing code**, command injection, secret exposure, and Unicode/CRLF mismatches.
- Design configurations with schemas, validation, defaults, and missing-variable policies testable across laptops, IDEs, CI, and containers.

## 1. Three Concepts to Keep Separate

| Concept | Nature | Example |
| --- | --- | --- |
| **Dotenv file** | Configuration text read by a tool's parser | `.env` containing `PORT=8080` |
| **Shell variable** | Named value inside shell state; may not be exported | Bash: `PORT=8080` |
| **Process environment variable** | Name–value pair provided by OS/runtime to a process and inheritable by children | `PORT` read via `os.environ` |

In Bash:

```bash
PORT=8080
printf 'Shell sees: %s\n' "$PORT"
```

This creates or updates the shell variable `PORT`. **It does not automatically prove** a `python3` or `node` process launched afterward receives `PORT` in its environment.

To pass it to children, a common approach is:

```bash
export PORT=8080
```

A dotenv library operates differently: **it reads the file and populates the application's config or process environment** per its API. Merely having `.env` beside a script does not mean the runtime automatically loaded it.

## 2. "Dotenv" Is a Family of Formats, Not a Standard Shell Language

Many libraries and tools accept lines like:

```dotenv
KEY=value
```

Yet they differ on:

- Whether `export KEY=value` is accepted.
- Whether leading/trailing whitespace around names and values is trimmed.
- When `#` starts a comment: start of line, after whitespace, or inside quotes.
- Whether single/double quotes are stripped and `\n` escapes become real newlines.
- Whether `$NAME` or `${NAME}` interpolates from other variables.
- Whether multiline values are supported.
- When two lines share the same key: later wins, earlier stays, or error.
- Whether pre-existing OS environment variables win or get overwritten by the file.
- How UTF-8 BOM, CRLF, or key names with dots/hyphens are handled.

**You cannot know the exact semantics from the `.env` extension alone.** Identify the **specific parser, version, and loader options** used by your application.

A file valid for Library A can be rejected, parsed differently, or ignored by Tool B. "Dotenv-compatible" is reliable only with **compatibility tests** or explicit documentation.

## 3. Shell Scripts Are Programs Capable of Side Effects

Consider this Bash snippet:

```bash
APP_MODE=development
export PORT=8080
printf '%s\n' "Script is running"
mkdir -p "./out"
```

When executed by Bash, it mutates variables, writes to stdout, and **creates a directory**. This is no longer a pure configuration data file.

Contrast with dotenv:

```dotenv
APP_MODE=development
PORT=8080
```

A properly scoped dotenv parser reads values and **must not execute shell commands**. A file containing `mkdir ...` or `$(command)` should never spawn processes simply from being read as configuration.

This distinction is vital when files arrive from repositories, downloads, artifact stores, or third parties: **reading data** and **executing code** must stay separate privileges.

## 4. Correct Pipeline: Loader → Application Environment → Child

```mermaid
flowchart LR
    A[".env file (data)"] --> B["Specific parser/loader"]
    B --> C{"Assigned where?"}
    C --> D["Internal application config"]
    C --> E["Current process environment"]
    E --> F["Newly spawned child"]
    G["Pre-existing OS environment"] --> B
    G --> E
```

One API may return a **dictionary** for the app to read without altering environment:

```text
config = parse_dotenv(".env")
port = validate_integer(config["PORT"])
```

Another API may insert values into the process environment so other libraries read them via `getenv`/`os.environ`/`process.env`. Both designs are valid, with **different contracts**.

A process **already running before the loader sets variables** will not automatically receive the new values. A child process **spawned after the environment is updated** generally inherits matching values per process-creation rules.

## 5. Quick Cross-Environment Comparison Table

| Task | Dotenv (specific parser) | Bash/POSIX shell | PowerShell | CMD batch |
| --- | --- | --- | --- | --- |
| Basic line | `PORT=8080` | `PORT=8080` | `$env:PORT = '8080'` | `set "PORT=8080"` |
| Let child read variable | Loader/process sets environment | `export PORT` or `PORT=... command` | `$env:PORT` in process | `set` in CMD process |
| Comments | Usually `#`, details parser-dependent | `#` where shell syntax applies | `#` outside strings | `rem` or `::` with caveats |
| Quotes | Parser-dependent | Quoting and expansion follow shell rules | Single vs. double quotes differ | Different quoting/`%VAR%` rules |
| Variable expansion | Optional, parser-dependent | `$VAR`/`${VAR}` and many expansions | `$env:VAR`, `${...}` per PS rules | `%VAR%`, `!VAR!` when delayed |
| Commands/conditionals/loops | Must **not** be treated as script code | Yes | Yes | Yes |
| Side effects | Config parser itself should not execute commands | Can run programs | Can run programs | Can run programs |

This table summarizes **common semantics**, not proof that all dotenv loaders agree. PowerShell and CMD examples must run in their **respective shells**—never copy commands from one column to another.

## 6. What Does `KEY=value` Mean in Bash?

In Bash and many POSIX shells, the syntax:

```bash
APP_MODE=development
PORT=8080
```

assigns values to **variables in the current shell**. Standard shell variable names use letters, digits, and underscores, never starting with a digit.

Making `export` explicit:

```bash
PORT=8080
export PORT

# Or combined on one line:
export APP_MODE=development
```

In Bash, `export` marks a name for child environments; it **does not write persistent User/Machine OS configuration**.

Assigning for a single invocation:

```bash
PORT=8080 python3 -c 'import os; print(os.environ.get("PORT"))'
```

The child application receives `PORT=8080` for that invocation. Once the command exits, this single-invocation assignment **does not persist `PORT` in the calling shell**.

## 7. `KEY=value` Is Not Assignment Syntax in PowerShell or CMD

In PowerShell:

```powershell
$env:APP_MODE = 'development'
$env:PORT = '8080'
$env:PORT
```

In CMD:

```bat
set "APP_MODE=development"
set "PORT=8080"
echo [%PORT%]
```

Typing `PORT=8080` as a standalone command in either shell **is not equivalent** to setting an environment variable as in Bash. PowerShell uses its own assignment syntax, and CMD uses the internal `set` command.

From PowerShell, `$env:PORT` can be inherited by child processes, whereas `$PORT` **is not synonymous** with `$env:PORT`: ordinary PowerShell variables and process environment occupy separate scopes.

In CMD, `set "NAME=value"` is recommended to avoid trailing spaces sneaking into the value; the outer quotes wrap the assignment expression and **do not become part of the value**.

## 8. `export` in Shell Is Not a Universal Dotenv Directive

Some dotenv libraries accept:

```dotenv
export APP_MODE=development
export PORT=8080
```

and strip the `export` prefix before extracting the value. **However, not all dotenv parsers permit this syntax.**

In Bash, `export PORT=8080` is a **shell command**. In a pure dotenv file, `export` means something only if the **parser explicitly defines** support for that prefix. Under a tool that rejects it, the entire line can fail or be skipped.

Therefore, when sharing one config across multiple loaders, a less ambiguous choice is usually:

```dotenv
APP_MODE=development
PORT=8080
```

and letting the **loader export or inject values into the process**. Adding `export` to the file does not force child programs to receive it; that depends on how the **loader runs and spawns processes**, not a keyword in the file.

## 9. Whitespace: Small Syntax Detail, Major Difference

Consider:

```dotenv
APP_TITLE=My Service
```

Some dotenv parsers read all of `My Service` as the value. Yet if that exact line executes in Bash:

```bash
APP_TITLE=My Service
```

the shell interprets `APP_TITLE=My` as a per-command assignment for a **command named `Service`**, and tries to invoke `Service`. That is not a space-containing string assignment in Bash.

Valid Bash syntax:

```bash
APP_TITLE='My Service'
export APP_TITLE
```

In dotenv, quote values containing spaces **per your exact parser's specification**:

```dotenv
APP_TITLE="My Service"
```

**Never deduce quote stripping, whitespace trimming, or trailing-space retention from Bash rules.** Whenever leading/trailing whitespace matters, write a test fixture verifying what gets parsed.

## 10. Comments `#`: Context Determines Meaning

In the shell, a separate comment or space-preceded comment:

```bash
# This is a comment.
PORT=8080 # Note for the reader.
```

is handled by Bash's comment rules. Yet a `#` **inside a word** can remain literal data:

```bash
COLOR=blue#dark
printf '%s\n' "$COLOR"
```

Output is typically `blue#dark`.

In dotenv:

```dotenv
COLOR=blue#dark
PORT=8080 # Server port
GREETING="hello # not a comment"
```

**When `#` starts a comment depends on the parser.** Some loaders treat `#` in unquoted values as a comment, some require preceding whitespace, and some offer options. A password or URL containing `#` can be **truncated** if the parser triggers comment rules unexpectedly.

Recommendation: for values containing `#`, quote per your parser's docs and **verify the parsed value via tests**. Never print real secrets to stdout during verification.

## 11. Single and Double Quotes Do Not Always Match Bash

In Bash:

```bash
NAME=Minh
SINGLE='Hello $NAME'
DOUBLE="Hello $NAME"
printf '%s\n' "$SINGLE" "$DOUBLE"
```

Single quotes preserve nearly everything literally; double quotes permit expansions such as `$NAME` and `${NAME}`. The shell **removes syntactic quote characters** before storing the value.

In some dotenv parsers:

```dotenv
NAME=Minh
SINGLE='Hello $NAME'
DOUBLE="Hello $NAME"
```

single and double quotes may be handled differently, yet **you cannot assume** `DOUBLE` becomes `Hello Minh` in every loader. A parser might:

- Keep `$NAME` literal.
- Expand `${NAME}` while leaving `$NAME` unexpanded.
- Expand only if an option or plugin is enabled.
- Look up only pre-existing environment variables rather than earlier lines in the file.

**Quoting belongs to the specific parser or shell reading the file, not a universal rule for any `=` file.**

## 12. Backslashes and Escape Sequences Easily Mangle Strings

Example:

```dotenv
MESSAGE="hello\nworld"
WINDOWS_PATH=C:\Tools\App\bin
```

In one parser, `\n` inside double quotes becomes a **real newline**. In another parser, it remains the two characters `\` and `n`. Windows paths containing backslashes also risk being treated as escape sequences when quoted under certain parsers.

Bash behavior:

```bash
MESSAGE="hello\nworld"
printf '%s\n' "$MESSAGE"
```

In standard Bash double quotes, `\n` in that assignment **does not automatically become a newline**; `printf '%b'`, ANSI-C quoting `$'...'`, and other utilities follow their own rules. Do not confuse `printf` behavior with `.env` parsing.

To represent Windows paths, choose escaping **according to your app's parser and any wrapping JSON/CSV format**; do not blindly sprinkle backslashes out of "Bash habit."

## 13. Variable Interpolation: `$VAR` and `${VAR}` Have No Single Rule

In Bash:

```bash
HOST=localhost
PORT=8080
URL="http://${HOST}:${PORT}/api"
printf '%s\n' "$URL"
```

The shell expands variables immediately when executing the assignment. In dotenv:

```dotenv
HOST=localhost
PORT=8080
URL=http://${HOST}:${PORT}/api
```

whether `URL` resolves completely **depends on the parser and interpolation settings**. Some loaders leave `${HOST}` untouched; others expand from already-parsed keys, process environment, or different precedence orders.

Even when interpolation is supported, you still must check:

1. Does a missing reference become empty string, stay literal, or error?
2. If a key exists in both file and environment, which wins?
3. Are circular references `A=${B}` and `B=${A}` allowed or rejected?
4. Is default syntax `${VAR:-default}` supported?
5. How do you escape a literal `$` that **must not** interpolate?

For critical configs, a simpler and more stable design is **avoiding interpolation inside dotenv altogether**, assembling composite strings **after** the loader parses and validates each variable in app code.

## 14. Command Substitution `$(...)` Is a Warning Sign

In Bash:

```bash
STAMP=$(date -u '+%Y%m%d')
```

`$(...)` is **command substitution**: Bash **executes** the inner command and substitutes its output. In a safe dotenv file, the parser **must not execute** command substitutions.

If someone stores:

```dotenv
STAMP=$(date -u '+%Y%m%d')
```

a dotenv parser might keep `$(...)` as literal text or handle it under custom rules, yet **there is no good reason to expect it to run like Bash by default**.

This is why you must never `source` a `.env` file from another party: if altered to contain shell expressions or commands, sourcing **executes arbitrary code with your current shell's privileges**.

## 15. `source .env` in Bash Does Not Mean "Parse Dotenv"

Bash provides:

```bash
source ./config.sh
# Or the equivalent keyword in Bash:
. ./config.sh
```

This **reads and runs the file's contents as a shell script inside the current shell**. It can define functions, alter `PATH`, change directory, invoke commands, install traps, alter shell options, and mutate extensive shell state.

A simple `.env` file may **coincidentally** be valid Bash, yet these cases behave quite differently:

| Line in file | Under Bash `source` | Under dotenv parser |
| --- | --- | --- |
| `NAME=alpha` | Assigns shell variable | Typically reads key–value pair |
| `NAME=hello world` | Not an intended space-containing string assignment | May treat all of `hello world` as value |
| `NAME=$(some-command)` | **Executes command substitution** | Should treat as data or reject |
| `export NAME=alpha` | Assigns and marks exported | Depends on whether parser accepts prefix |
| `cd /somewhere` | Changes CWD | Not a key–value config record |
| `exit` | Can terminate calling shell/script | Should not execute |

**Never run `source` on untrusted files**, even if named `.env` and meant "just to load config." A data file must not receive arbitrary code-execution rights inside your current shell context.

If you genuinely maintain a **controlled internal shell script**, name it clearly as `config.sh`, review it as code, and manage permissions—do not treat it as a portable dotenv format across tools.

## 16. `set -a; source ...; set +a` Still Executes Code

A common trick:

```bash
# Pattern demonstration only; DO NOT use on untrusted .env files.
set -a
source ./trusted-config.sh
set +a
```

`set -a` (Bash `allexport`) marks shell-assigned variables for export. That passes new variables to children, **yet does not turn `source` into a dotenv parser**.

Remaining problems:

- Contents still **execute as Bash code**, including command substitutions.
- Values with spaces, `&`, `#`, or multilines parse under shell rules, not dotenv.
- `set +a` **does not undo** variables or side effects already produced.
- If an error or `exit` occurs mid-file, shell options may not be restored as intended.
- If `allexport` was already enabled beforehand, calling `set +a` unconditionally alters the **caller shell's pre-existing state**.

When reading data configuration, use a **dotenv parser** or another properly parsed format. `set -a` does not solve the **separation between data and code**.

## 17. A Line Looking Like Data Can Become a Shell Command

Consider an unquoted URL value:

```dotenv
CALLBACK_URL=https://example.invalid/callback?x=1&y=2
```

A dotenv parser reads the entire string as the value. Yet if Bash executes that line as shell code, `&` is the **background-job control operator** in shell syntax, causing what follows to parse as another command.

Or:

```dotenv
PASSWORD=hello world
```

In a shell, that does not set a password containing a space; `world` can be interpreted as a command name to execute.

With untrusted data, **never look for a "universal shell quoting trick" to feed raw input into `eval` or `source`**. Use a data parser, validate the schema, and pass values as arguments or environment entries via proper APIs.

## 18. Loading Dotenv via Library: Separate Parsing from Mutating Environment

Python example using **`python-dotenv`** *when installed and chosen by the project*:

```python
from dotenv import dotenv_values

# Reads into a dictionary-like mapping; does not modify os.environ.
config = dotenv_values(
    ".env",
    encoding="utf-8",
    interpolate=False,
)

print("Configured keys:", sorted(config.keys()))
```

`dotenv_values` reads the file into a mapping. Here `interpolate=False` disables `${NAME}` expansion; that is a **choice for this specific parser**, not representative of every dotenv implementation.

Alternatively:

```python
import os
from dotenv import load_dotenv

loaded = load_dotenv(
    dotenv_path=".env",
    override=False,
    interpolate=False,
    encoding="utf-8",
)

print("Loaded config file:", loaded)
print("APP_MODE exists:", "APP_MODE" in os.environ)
```

`load_dotenv` populates `os.environ` in the **current Python process**, while `override=False` avoids overwriting pre-existing environment variables per library rules. Reading `os.environ` **does not replace** value validation.

Both snippets require `python-dotenv` and an appropriately placed `.env` file; they are **API examples**, not assertions that every Python project installs the library or auto-loads files.

## 19. Distinguishing a Config Mapping from Loaded Environment

In Python:

```python
from dotenv import dotenv_values
import os

file_config = dotenv_values(".env", interpolate=False)

# Prefer the process environment if the variable already exists.
def get_config(name):
    if name in os.environ:
        return os.environ[name]
    return file_config.get(name)
```

This function expresses an **application-defined precedence rule**, distinct from writing every file value into `os.environ`.

Points to consider next:

- If environment has `PORT=''`, that is a **present variable with an empty string**, not an absent variable.
- If the file has a bare key with no `=VALUE`, a parser may return `None` or another value.
- If the process already has `PORT` and the file also has `PORT`, decide **which source wins**.
- When applying defaults, distinguish **missing**, **empty**, and **invalid**.

Avoid `os.getenv("PORT") or "8080"` if your contract distinguishes **empty** from **unset**: `or` treats an empty string as falsy and substitutes the default.

## 20. Precedence Rules Should Be Documented Before Running

Example ordering from highest to lowest:

1. Explicit and valid **CLI option**.
2. **Process environment** supplied by CI/container/launcher.
3. **Local dotenv** for development.
4. **Hard-coded default**.

This is an **example policy**, not the universal default of every framework. A library with `override=True` can overwrite environment; a CLI tool may prioritize another file location; Docker Compose has separate interpolation and injection rules.

Basic test table:

| CLI | Environment | `.env` file | Default | Effective value under example policy |
| --- | --- | --- | --- | --- |
| `9000` | `8000` | `7000` | `8080` | `9000` |
| Absent | `8000` | `7000` | `8080` | `8000` |
| Absent | Absent | `7000` | `8080` | `7000` |
| Absent | Absent | Absent | `8080` | `8080` |
| Absent | Empty string | `7000` | `8080` | **Error** if empty `PORT` is disallowed |

Seeing `PORT` in the environment does not guarantee it is a valid integer. **Precedence selects the source; validation decides whether the value is acceptable.**

## 21. Values in Process Environment Are Strings

`.env` contains:

```dotenv
PORT=8080
DEBUG=false
TIMEOUT_SECONDS=2.5
ALLOWED_ORIGINS=["https://example.invalid"]
```

This **does not mean** the values carry types `int`, `bool`, `float`, or `list` automatically. In standard environments, values are **strings** read and explicitly converted by the program.

Python example:

```python
import os

raw_port = os.environ.get("PORT")
if raw_port is None:
    raise RuntimeError("PORT is not configured")

try:
    port = int(raw_port, 10)
except ValueError as exc:
    raise RuntimeError("PORT must be an integer") from exc

if not 1 <= port <= 65535:
    raise RuntimeError("PORT is out of valid range")
```

For Booleans, **never write `bool(os.getenv("DEBUG"))`**: in Python, `bool("false")` is `True` because it is a non-empty string. Parse explicitly:

```python
def parse_bool(raw: str) -> bool:
    normalized = raw.strip().lower()
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    raise ValueError("DEBUG must be true or false")
```

Likewise, `ALLOWED_ORIGINS` is a JSON-formatted string; parse it with a **JSON parser** and validate each element rather than calling `eval`.

## 22. Missing Variables, Empty Values, and Bare Keys Without `=`

Distinguish three cases:

```dotenv
PRESENT=value
EMPTY=
BARE
```

A dotenv parser may:

- Return `"value"` for `PRESENT`.
- Return empty string `""` for `EMPTY`.
- Return `None`/`null`, skip, or error for `BARE`, depending on implementation.

In the **process environment**, an absent variable and a present variable with an empty string carry different meanings to many programs. Windows and Unix also have distinct APIs/constraints for setting and deleting variables.

To keep an application predictable, adopt a clear policy such as:

```text
PORT: required, nonempty, integer in 1..65535
LOG_LEVEL: optional, default "info", enum debug/info/warn/error
API_TOKEN: required in production; never print value
EMPTY: allowed only if schema explicitly permits
BARE: invalid configuration record
```

This is an **example schema**. Parsers only tokenize syntax; the application decides whether `PORT=` is valid or an error.

## 23. Dotenv Key Names and Environment Names Should Follow Shared Conventions

In Bash, common shell variable names match:

```text
[A-Za-z_][A-Za-z0-9_]*
```

This describes typical **shell identifiers**, not a universal regex across all OS environment names. Some dotenv parsers accept keys like `app.name` or `APP-NAME`, yet those **are not Bash variable names you can assign via `APP-NAME=value`**.

When a file spans multiple runtimes, the least-surprising convention is:

```dotenv
APP_NAME=example
DATABASE_HOST=localhost
HTTP_PORT=8080
```

Use **uppercase letters, digits, and underscores**, no spaces, never starting with a digit, and avoid special shell/OS variables like `PATH` without clear necessity.

Windows typically treats **environment variable names case-insensitively**, while Unix is typically case-sensitive. `MY_KEY` and `my_key` can be two separate variables on Linux, yet should never be treated as independent settings when targeting Windows.

Never let untrusted config files supply variables such as `BASH_ENV`, `ENV`, `LD_PRELOAD`, or variables controlling **shell startup or command/library lookup**; those alter program execution rather than acting as passive data.

## 24. Duplicate Keys Require an Explicit Policy

File:

```dotenv
PORT=8080
PORT=9000
```

There is no universal guarantee every dotenv parser chooses `9000`. One loader takes the later line, another keeps the first, and another warns; behavior may also depend on whether `PORT` existed prior to loading.

Reliable systems **reject duplicate keys** where supported by the parser/validator, or document and test the exact rule. When overrides per environment are needed, use **layered files/configs** with documented precedence instead of two lines with the same key relying on accidental parser behavior.

Likewise, never silently lowercase `PORT` to `port` on Unix; that can merge two distinct keys.

## 25. Multiline Values: Parser-Dependent, Not Standard Shell Syntax

Some loaders allow:

```dotenv
NOTICE="Line one
Line two"
```

preserving a real newline inside quotes. Another loader reads **two separate lines** and errors on the second line.

Another form:

```dotenv
NOTICE="Line one\nLine two"
```

Here `\n` becomes an actual newline only if the **parser supports that escape sequence**. Standard Bash double quotes do not turn `\n` into a newline; PowerShell uses backtick escaping instead.

**Never assume you can store PEM certificates, private keys, or multiline JSON in arbitrary `.env` files.** For sensitive or multiline blobs, prefer:

- A secret manager or protected secret file delivery.
- A dedicated config file format with explicit schema and encoding.
- Base64 when the system **explicitly specifies** encoding and size limits; note base64 **is not encryption**.

Test your exact parser with fixtures containing LF/CRLF, quotes, `$`, and Unicode before production use.

## 26. CRLF, LF, BOM, and Encoding Are Not Quoting Issues

`.env` files are text, yet Windows and Unix use different line endings:

| Property | Bytes | Potential impact |
| --- | --- | --- |
| LF | `0A` | Common on Unix |
| CRLF | `0D 0A` | Common in Windows files |
| UTF-8 BOM | `EF BB BF` | Stripped by some parsers; attached to first key by others |
| UTF-16LE BOM | `FF FE` | Not UTF-8; breaks UTF-8 parsers |

A CRLF-aware parser strips trailing `CR` at line end, whereas a naive `split('\n')` leaves `'\r'` at the end of the value. Passwords or hostnames that look identical **actually carry stray bytes**.

A clean project contract typically specifies:

```text
encoding = UTF-8
bom = none
newline = LF
keys = ASCII uppercase + underscore
quotes/comments/expansion = per selected parser
```

This is a **project convention**, not a "global dotenv law." When reading files, choose an explicit codec and test invalid byte sequences. Never try to fix encoding errors by editing `PATH`, changing fonts, or elevating the shell.

## 27. `.env` Is Not Auto-Loaded Simply Because Its Name Starts with a Dot

On Unix, `.env` is a **hidden dotfile** in default directory listings. On Windows, a leading dot does not automatically set the Windows Hidden file attribute across tools.

The `.env` name **carries no magic for the kernel**: the OS does not hunt for it and inject variables into every process.

Actual loading mechanisms include:

- Frameworks searching relative to **CWD, project root, or explicit configuration**.
- CLI flags like `--env-file` with defined syntax and precedence.
- Applications calling `load_dotenv` or an equivalent parser API.
- Docker/Compose reading files under container/Compose rules.
- IDE **Run Configurations** specifying an env file or environment variables.

If the file sits in the right place yet the app still misses `PORT`, check **whether the loader was called, which path it searched, and whether parsing failed**. Do not jump to UAC or `export` as causes.

## 28. CWD and `.env` Path Resolution Cause Terminal vs. IDE Mismatches

Python example:

```python
from pathlib import Path
from dotenv import dotenv_values

config_path = Path.cwd() / ".env"
config = dotenv_values(config_path, interpolate=False)
```

This **intentionally loads from the current working directory**. If an IDE launches the program in a different directory from your terminal, `config_path` changes too.

If the file should travel with the Python script:

```python
from pathlib import Path
from dotenv import dotenv_values

config_path = Path(__file__).resolve().parent / ".env"
config = dotenv_values(config_path, interpolate=False)
```

The second pattern anchors on the Python file's location where `__file__` exists (notebooks/REPLs may lack `__file__`). There is no universal "project root" across all launchers; define **where the loader gets its path**.

To debug without exposing secrets, log **the chosen file path, whether it exists, expected key names, and parse error details**—never `API_TOKEN` values or full configs.

## 29. IDE Run Configurations Differ from Integrated Terminals

In an IDE, three places can hold different environments:

1. **Integrated terminal**, running a shell with its own profile/startup files.
2. **Run/Debug configuration**, launching a process with its own CWD and environment.
3. **Tasks/Build tools**, potentially launched by extensions or long-lived daemons.

A `.env` file specified in a **Run Configuration** is not automatically loaded when typing `python script.py` in the integrated terminal. Conversely, a variable you `export` in the terminal **does not enter** a Debug process launched independently by the IDE.

```text
Terminal:
    export PORT=9000
    python app.py      -> app sees PORT=9000

IDE Debug:
    IDE spawns new process from Run Configuration
    -> app may see PORT=8080 or miss PORT entirely
```

For consistency, specify **CWD, env file, loader version, precedence, and launcher behavior**. Never put project-specific settings into User/Machine environment just for one run configuration.

## 30. CI: Runner-Supplied Variables Can Override Development Files

In CI, environments typically come from **job variables, secret stores, runtime configs, and runner steps**. A loader with `override=False` lets CI's process environment **win** over `.env`.

Suppose:

```dotenv
# Development file
APP_MODE=development
PORT=8080
```

CI runner provides:

```text
APP_MODE=production
PORT=9000
```

If the app prioritizes **environment over dotenv**, the job gets `production/9000`. Yet switching loaders or enabling override can allow the local file to silently overwrite production config.

Safe practices:

- Specify explicitly **which files may be loaded** in development, test, and production.
- Never auto-load a stray `.env` in a checkout during sensitive tasks.
- In CI, supply credentials via **managed secret injection**, never committed real secrets.
- Validate configuration after merging sources, **before** opening connections or causing side effects.
- Log only **source names and key names**, never dumping the full environment.

**`.env.example` is a template**, not a production secret store. Keep dummy placeholders inside it with type/required notes, ensuring no script mistakes sample tokens for real credentials.

## 31. Docker Compose: `.env` for Interpolation Does Not Mean Injecting into Containers

In Docker Compose, shell environment variables and env files can supply values for **Compose model interpolation**, whereas container service environments are configured via `environment:` or `env_file:`.

Illustrative Compose example:

```yaml
services:
  app:
    image: example/app:1
    environment:
      APP_PORT: "${APP_PORT}"
    env_file:
      - ./app.env
```

Suppose the file for Compose interpolation is:

```dotenv
APP_PORT=8080
```

`${APP_PORT}` in the Compose model is **interpolated before container creation** according to Compose's sources and precedence. Simply having a key in `.env` **does not mean that key gets injected into every container**.

Here, `APP_PORT` enters the container **because `environment:` declared it**, while variables from `./app.env` enter via `env_file:` under Compose rules.

Compose has its own precedence across `environment`, `env_file`, image `ENV`, and interpolation sources. Do not mechanically copy `python-dotenv` precedence onto Compose; check your exact Compose version, the actual Compose model file used, and project docs.

## 32. `environment:`, `env_file:`, and `.env` Are Three Distinct Things

| Where it appears | Typical purpose in Compose | Common misconception |
| --- | --- | --- |
| `.env` file for Compose | Supplies variables for substitution inside the Compose model | Assuming all variables enter containers automatically |
| Service `environment:` | Declares environment entries passed into the container | Assuming keys become persistent host User environment |
| Service `env_file:` | Loads name–value pairs from files into the service's container env | Assuming parser/precedence matches shell `source` |
| Image `ENV` | Image-level runtime defaults where applicable | Assuming it always beats runtime overrides |

Example:

```yaml
services:
  app:
    image: example/app:1
    env_file:
      - ./app.env
    environment:
      LOG_LEVEL: warn
```

When `app.env` also defines `LOG_LEVEL=info`, Compose generally gives **service `environment` precedence** over `env_file`. Check your Compose version for empty/unset rules and multi-source precedence.

**Never print full Compose configs or container environments containing secrets into public logs.** Diagnose using dummy keys, or inspect key names and sources instead of raw values.

## 33. `docker run --env-file` Has Its Own Parser

Docker CLI supports:

```bash
# Illustrative only; does not require pulling an image or running a container.
# docker run --env-file ./app.env example/app:1
```

This passes environment variables to the container via Docker CLI, **different** from Bash executing `app.env`.

Do not assume quoting, comments, `export`, interpolation, or bare keys match Docker Compose `.env` or `python-dotenv`. Quoted values in one loader can stay quoted or strip differently in another.

For portable configs, stick to a minimal syntax subset and **test with the exact engine/CLI**. With sensitive tokens, never treat `--env-file` as a secret vault: protect files, process/container configs, and inspect permissions.

## 34. Node.js and Frameworks Require Checking the Exact Loader

In Node.js, supporting versions/runtimes offer `--env-file`, while many projects use `dotenv` or framework-provided loaders.

JavaScript example **reading only existing environment**:

```javascript
const rawPort = process.env.PORT;
if (rawPort === undefined || !/^[0-9]+$/.test(rawPort)) {
  throw new Error("PORT must be an unsigned decimal integer");
}

const port = Number(rawPort);
if (!Number.isSafeInteger(port) || port < 1 || port > 65535) {
  throw new Error("PORT out of range");
}
console.log("Validated PORT: " + port);
```

This snippet **calls no dotenv loader**, so `process.env.PORT` has a value only if the launcher, OS, or another loader configured it. Never assume Node.js auto-loads `.env` by filename unless the runtime was invoked to do so.

If a framework supports `.env.local`, `.env.test`, or layered files, **the framework dictates precedence**, which may differ from Node CLI or Docker Compose. Document runtime, loader, and paths—especially when **build-time** reads differ from **runtime** reads.

## 35. Passing Environment to a Child Without Turning `.env` into a Script

Instead of `source`-ing a file in the shell, an application can parse/validate config and construct a **dedicated environment for the child**:

```python
import os
import subprocess
import sys
from dotenv import dotenv_values

config = dotenv_values(".env", interpolate=False, encoding="utf-8")

raw_port = os.environ.get("PORT", config.get("PORT"))
if raw_port is None or not raw_port.isdecimal():
    raise ValueError("PORT must be an integer")
port = int(raw_port)
if not 1 <= port <= 65535:
    raise ValueError("PORT is out of valid range")

child_env = os.environ.copy()
child_env["PORT"] = str(port)

subprocess.run(
    [sys.executable, "worker.py"],
    env=child_env,
    check=True,
)
```

This requires `python-dotenv` and an actual `worker.py` in the test directory; **it is a structural example, not a command to run blindly on any machine**.

Key points:

- `dotenv_values` only **parses data**, never executing the file as a Bash script.
- `raw_port` is validated before passing onward.
- `os.environ.copy()` creates a dedicated mapping for the child, **without modifying the Python parent's environment**.
- `subprocess.run` accepts an **argv list**, avoiding shell string concatenation with untrusted inputs.
- `check=True` surfaces child non-zero exit codes to the caller.

A child inherits a copy of the environment at creation per OS/API rules; it **never pushes variable changes back to the parent** after exiting.

## 36. Process Variables Are Not Permanent System Configuration

Bash example:

```bash
PORT=8080 python3 -c 'import os; print(os.environ["PORT"])'
```

`PORT` is passed to **that process invocation**, without becoming persistent Windows User/Machine config or system-wide Linux config.

PowerShell example:

```powershell
$savedPort = [Environment]::GetEnvironmentVariable(
    'PORT', [EnvironmentVariableTarget]::Process
)

try {
    $env:PORT = '8080'
    # Example only for running a child process after setting the variable.
    # & 'C:\Tools\trusted-worker.exe'
}
finally {
    [Environment]::SetEnvironmentVariable(
        'PORT', $savedPort,
        [EnvironmentVariableTarget]::Process
    )
}
```

`$env:PORT` is scoped to the **current PowerShell process**; `finally` restores the prior value even if errors occur along normal unwinding paths.

In CMD batch, isolate via:

```bat
@echo off
setlocal
set "PORT=8080"
rem Children started inside this local scope inherit PORT.
endlocal
```

`endlocal` restores the caller CMD's environment, **without reverting file/registry edits** or updating already-running children. Never use `setx` to simulate a temporary dotenv variable: `setx` mutates persistent settings in the chosen scope.

## 37. Parser Rules Do Not Replace Schema Validation

After the loader reads:

```dotenv
HTTP_PORT=8080
DEBUG=false
LOG_LEVEL=warn
```

the application must **validate**:

| Key | Proposed schema | Invalid examples |
| --- | --- | --- |
| `HTTP_PORT` | Integer `1..65535` | `abc`, `0`, `65536` |
| `DEBUG` | String enum `true/false` parsed to Boolean | `yes` if schema forbids |
| `LOG_LEVEL` | Enum `debug/info/warn/error` | `verbose` if outside enum |
| `API_ENDPOINT` | URL with permitted scheme/host | Malformed URL, disallowed scheme |
| `API_TOKEN` | Present in production, non-empty, trusted source | Missing, hard-coded example, logged |

Never use `eval`/`Invoke-Expression` to convert dotenv strings into types or structures. Use a JSON parser for JSON-encoded lists, numeric parsers for numbers, and URL parsers with protocol/domain checks for URLs.

Crucially, **a dotenv parser returning a string does not make it safe for SQL, HTML, shell commands, or file paths**. Validate and escape at every consumption boundary independently.

## 38. `.env` Is Not a Secret Manager

A `.env` file may look like:

```dotenv
# Dummy example; NEVER store real secrets in documentation.
API_TOKEN=replace-with-secret-from-approved-store
```

**The `.env` extension neither encrypts nor protects values.** Secrets can leak via:

- Accidental Git commits, where **history retains them** even after deleting the file.
- Artifact backups, file sync tools, logs, screenshots, or shared directories.
- Child processes inheriting the environment.
- Debugging via `printenv`/`set` or dumping `os.environ` to logs.
- Container tooling authorized to inspect environment/config.
- Crash dumps or accounts/processes permitted to read process memory.

Better workflow:

1. Keep real secret files **outside source control**, with tight filesystem permissions.
2. Use your CI or runtime's **secret manager/secret injection** wherever available.
3. Provide `.env.example` containing **only dummy placeholders and variable names** to document the schema.
4. Never rely on `.gitignore` alone: it does not remove already-tracked files or Git history.
5. On suspected exposure, **revoke and rotate credentials**, rather than merely deleting the line in a new commit.

Just because an elevated process can read `.env` does not mean the file is properly secured. **Least privilege for secret files and secret stores** must be evaluated separately.

## 39. Putting Dotenv Variables into `PATH` or Runtime Settings Can Alter Security Behavior

Some environment variables govern **executable lookup, library loading, and shell startup**. For example, `PATH` controls where commands are searched; runtime-specific variables control modules, preloads, and plugins.

If a loader lets an untrusted file overwrite arbitrary variables like those, the program can:

- Run the wrong executable of the same name from a writable directory.
- Load modules or shared libraries from unintended sources.
- Alter proxy, certificate, or logging behavior.
- Contact an unexpected service or endpoint.

Therefore, sensitive processes should never **"load every key from a file and overwrite the entire environment"** without an allowlist and source validation. For privileged tools, pass only an **allowlisted set of keys**, build `PATH` from trusted directories, and resolve executables by absolute paths.

**Note:** many tools define runtime variables under their own rules, so not every name mentioned in this lesson acts identically across OSes. The core risk is **allowing an untrusted source to influence execution-critical configuration**.

## 40. Case Study: `source .env` Runs a Command the Reader Never Intended

**Context:** a developer downloads a project's config file and runs:

```bash
# DO NOT do this with unverified files:
# source .env
```

Inside the file is a line disguised as a value:

```dotenv
BUILD_TAG=$(date -u '+%Y%m%d')
```

When the shell `source`s it, `$(...)` executes as **command substitution**. If someone replaces the inner command with something malicious, the impact can be far worse.

This is a **data-vs.-code boundary failure**, not "a missing quote." Remediation:

1. Never `source` untrusted configs.
2. Use a dotenv parser that **never executes shell code**, disabling interpolation when unneeded.
3. Maintain an allowlist of keys, validate types, and bound process environment scope.
4. Use explicit file paths and control write permissions on config files.
5. If a file genuinely needs shell logic, isolate it as a controlled `config.sh` **executable script** subject to proper code review.

## 41. Case Study: `.env` Valid in a Loader Yet Broken Under `source`

Config file:

```dotenv
DISPLAY_NAME=My Test Server
CALLBACK_URL=https://example.invalid/callback?x=1&y=2
```

Some dotenv parsers read both strings cleanly. Yet Bash does not parse **unquoted** values the way dotenv loaders do:

- Spaces in `DISPLAY_NAME` make the shell attempt to invoke a command named `Test`.
- `&` in the URL is a shell background-job operator, not literal data by default.

Changing to:

```dotenv
DISPLAY_NAME="My Test Server"
CALLBACK_URL="https://example.invalid/callback?x=1&y=2"
```

can make it work in **some loaders**, yet **still does not make the file safe to `source`**, because arbitrary commands could still appear elsewhere in the file. The real fix is reading with the right data parser and verifying parsed string outputs in tests.

## 42. Case Study: `DEBUG=false` Yet the App Still Runs in Debug Mode

File:

```dotenv
DEBUG=false
```

Python code:

```python
import os

debug_enabled = bool(os.environ.get("DEBUG"))
```

The result is `True` because `"false"` is a **non-empty string**. This is a **type-conversion bug**, not a dotenv parser or environment bug.

Fix:

```python
import os

raw = os.environ.get("DEBUG", "false").strip().lower()
if raw not in {"true", "false"}:
    raise ValueError("DEBUG must be true or false")

debug_enabled = raw == "true"
```

Test `true`, `false`, empty string, missing variable, `TRUE`, and invalid inputs. If using a framework's built-in Boolean parser, **pin down the accepted literals** instead of assuming all frameworks agree.

## 43. Case Study: Docker Compose Reads `.env`, Yet App Inside Container Misses the Variable

**Context:** repository has:

```dotenv
APP_PORT=8080
```

The Compose model uses `${APP_PORT}` in a field, yet the app inside the container reading `APP_PORT` from environment reports it missing.

Cause: `.env` served **Compose interpolation**, which does not automatically inject `APP_PORT` into the service container's environment.

The right configuration for that requirement must declare it on the service:

```yaml
services:
  app:
    image: example/app:1
    environment:
      APP_PORT: "${APP_PORT}"
```

Or use `env_file` per service policy and its matching parser. Then verify using **a secret-free test container/config** and official tooling for your exact Compose version.

Never try to fix this by running `export APP_PORT=...` in another terminal and expecting an existing container to update: container environments are fixed when the container/process is created per runtime rules.

## 44. Case Study: App Runs from Terminal Yet Fails from IDE Debug Button

**Context:** in the terminal:

```bash
export DATABASE_HOST=localhost
python3 app.py
```

The app runs. Yet clicking **Debug** fails with missing `DATABASE_HOST`.

Diagnosis:

1. Do the terminal and the Run/Debug process actually share the same parent/environment?
2. Does Debug's CWD differ from `.env`'s location?
3. Does the IDE configure a loader/env file, and from which path?
4. `DATABASE_HOST` in the terminal was a **temporary shell export**, absent from an independent IDE-launched process.
5. Does the loader prioritize existing process variables or overwrite with the file?

Fix: configure the **Run Configuration** or the application's loader per the project contract, instead of modifying User/Machine environment just for one IDE session.

## 45. Case Study: `.env` Created on Windows Fails on Linux

**Context:** a file saved in an editor with UTF-8 BOM or CRLF is copied to a Linux container. The loader reports the first key missing or sees stray characters at the end of values.

Diagnostic steps:

1. Check the **actual codec, BOM, and newline bytes**, not merely how the text looks in an editor.
2. Check for `EF BB BF` before the first key or `0D 0A` at line ends.
3. Check how the **container's parser** handles BOM and CRLF.
4. Normalize the file per project contract (e.g., UTF-8 without BOM, LF), keeping data intact.
5. Re-test on the exact target container/OS and loader version.

**Never fix this by running `source` or blindly stripping every `\r`/`\n` inside values**: valid multiline quoted fields would break. Distinguish **record terminators** from **literal characters inside quoted values**.

## 46. Case Study: CI Supplies the Real Secret, Yet Loader Uses the Local File

**Context:** CI injects `API_TOKEN` from a secret store. A loader refactor flips `override=True`, overwriting the injected variable with `API_TOKEN=placeholder` from `.env`.

Consequences can include failed jobs, requests hitting wrong endpoints, or invalid credentials. If an untrusted contributor can edit the file, overwriting config also becomes a security issue.

Prevention:

- Document **precedence**: CI/production secret sources beat development files.
- Skip loading development files in production unless explicitly required.
- Use `override=False` where policy dictates, and still **verify exact loader/version behavior**.
- Log only the **config source** (CI environment, local dotenv, etc.), never token values.
- On missing or invalid inputs, **fail early** with clear exit codes.

Changing a loader call or `override` option must be treated as an **operational contract change**, not a trivial refactor.

## 47. Diagnostic Checklist When Dotenv Configuration Fails

When a program reports a missing variable, wrong value, or parser error:

1. **Locate the failing process:** shell, app, container, IDE Debug, CI step, or child process?
2. **Identify the exact parser/loader:** library, framework, Docker CLI, Docker Compose, or Node/Python runtime?
3. **Locate the actual file:** absolute path, CWD, filename, symlinks, and file existence?
4. **Confirm a loader was invoked:** naming a file `.env` does not load it into the OS environment.
5. **Check parser syntax rules:** are `KEY=value`, `export`, quotes, comments, escapes, and multilines supported?
6. **Check interpolation:** are `$VAR`/`${VAR}` expanded or literal? Where do referenced values come from?
7. **Check precedence:** CLI, process environment, file, fallback—which wins, and is `override` enabled?
8. **Check missing/empty:** omitted variable, `KEY=`, or bare key? Are empty values valid?
9. **Check case sensitivity:** do key names differ in casing across Windows vs. Unix?
10. **Check duplicate keys:** multiple lines for one key, or multiple config files declaring it?
11. **Check encoding:** UTF-8, BOM, CRLF/LF; does the parser strip `CR` and BOM cleanly?
12. **Check types:** is `DEBUG=false` parsed as Boolean `false` rather than a truthy string?
13. **Check child inheritance:** does the app pass the environment to children at spawn time?
14. **Check IDE/CI:** does the runner spawn a clean process skipping personal shell profiles or loaders?
15. **Check containers:** is the file for Compose interpolation or service `environment`/`env_file`?
16. **Check security:** who has write access to the file; could `source`, `eval`, or shell invocation treat it as code?
17. **Check diagnostics:** print only **key, source, format, and validation status**—never secrets.
18. **Check side effects and exit codes:** fail early before writing files, calling APIs, opening connections, or deploying to the wrong environment.

A reliable startup error message looks like:

```text
ERROR CONFIG: PORT must be an integer between 1 and 65535
source=process environment; key=PORT
```

Do not print the actual `PORT` value if the environment could be sensitive. For secrets, report only **missing/invalid** and the associated source.

## 48. Practice Exercises

These exercises use **dummy config files** with no real passwords or tokens. For `source` examples, analyze them conceptually or test only on shell files **you authored yourself and completely understand**—never `source` external files.

**Exercise 1 — Three Variable Types.** Distinguish a Bash shell variable, a process environment variable, and an entry in `.env`. State when a child process sees each value.

**Exercise 2 — Basic Syntax.** Create a test file with `APP_MODE=development` and `PORT=8080`. Why do two lines resembling Bash assignments still lack guaranteed compatibility across all dotenv parsers?

**Exercise 3 — Bash `export`.** Compare `PORT=8080` and `export PORT=8080`. Use a Python child reading `os.environ.get("PORT")` in a test environment to observe the difference.

**Exercise 4 — Single-Command Assignment.** Explain how `PORT=8080 python3 ...` differs from `export PORT=8080` in scope after the command exits.

**Exercise 5 — PowerShell.** Translate `PORT=8080` into valid PowerShell syntax, then distinguish `$PORT` from `$env:PORT`.

**Exercise 6 — CMD.** Translate `APP_TITLE=My Service` into `set "APP_TITLE=My Service"`. Why are outer quotes wrapped around the whole assignment?

**Exercise 7 — `export` Prefix.** A parser does not support `export NAME=value`. Predict what can happen and choose a more portable syntax subset.

**Exercise 8 — Whitespace.** Compare `APP_TITLE=My Service` when read by a dotenv loader versus executed directly by Bash. Write the valid Bash form.

**Exercise 9 — Comments.** Analyze `COLOR=blue#dark` and `PORT=8080 # comment`. Why must you verify comment rules for the exact dotenv parser?

**Exercise 10 — Quotes.** Compare Bash single/double quotes with possible dotenv loader behaviors. Put `$NAME` in a value and check the parsed result.

**Exercise 11 — Backslashes.** For `MESSAGE="line1\nline2"`, state two expectations: literal backslash vs. converted newline. Design a test distinguishing them.

**Exercise 12 — Interpolation.** Create `HOST=localhost` and `URL=http://${HOST}:8080`. List possible outcomes when a parser enables or disables interpolation.

**Exercise 13 — Missing Expansion.** If `URL=${UNDEFINED}/api`, what policy options exist for missing references? Why not let the parser guess without tests?

**Exercise 14 — Command Substitution.** Explain why `STAMP=$(date)` is **executed code** in Bash yet must not be executed by a dotenv parser.

**Exercise 15 — `source`.** A `.env` contains `cd`. What happens if you `source` it, and why must a pure dotenv parser refuse to treat it as code?

**Exercise 16 — `set -a`.** Explain the role of `set -a; source ...; set +a` and at least three reasons this pattern neither guarantees safety nor restores full state.

**Exercise 17 — Parse vs. Load.** In `python-dotenv`, compare `dotenv_values` and `load_dotenv`. Which returns a mapping only, and which mutates `os.environ`?

**Exercise 18 — Override.** Process has `PORT=9000` while `.env` has `PORT=8080`. Predict values with `override=False` and then `override=True` on test data.

**Exercise 19 — Empty vs. Unset.** Compare an absent variable, `EMPTY=`, and a bare line `BARE`. Define an explicit parser/validation policy instead of relying solely on truthiness.

**Exercise 20 — Data Types.** From `DEBUG=false`, `PORT=8080`, and `ALLOWED_ORIGINS=["https://example.invalid"]`, write parsers for Boolean, integer, and JSON array. Why does `bool("false")` miss the mark?

**Exercise 21 — Key Names.** A file has `APP.NAME=x` and `APP-NAME=y`. Which names violate standard Bash identifier rules? Propose a portable key naming convention.

**Exercise 22 — Duplicate Keys.** A file has two different `PORT` lines. Design a duplicate-detection strategy and error policy instead of silently relying on parser quirks.

**Exercise 23 — Multiline.** Compare a literal newline inside double quotes with two literal characters `\` and `n`. When should you switch to a separate file or secret manager?

**Exercise 24 — BOM/CRLF.** Explain why a BOM before the first key or a stray `CR` at the end of a value breaks config matching. Standardize test fixtures on UTF-8 without BOM and LF.

**Exercise 25 — CWD.** Write two ways to locate `.env` in Python: via `Path.cwd()` and via `Path(__file__).resolve().parent`. Which IDE/CI scenarios cause them to pick different files?

**Exercise 26 — CI Precedence.** CI injects `API_TOKEN` from a secret manager; the local file has `API_TOKEN=placeholder`. How should loader and validation be configured so placeholders never win and secrets never leak to logs?

**Exercise 27 — Docker Compose.** Distinguish `.env` for interpolation, `environment:` for container env declarations, and `env_file:` for loading variables from files. Why does `APP_PORT` in `.env` not prove the container receives it?

**Exercise 28 — Docker CLI.** Explain why `docker run --env-file` is not equivalent to `source .env`; list parser-specific syntax details to check when migrating from Compose.

**Exercise 29 — Passing Child Environment.** Use `dotenv_values` and `os.environ.copy()` in a test script, add validated `PORT`, and pass it to `subprocess.run(..., env=...)`. Why is `shell=True` unnecessary?

**Exercise 30 — Windows.** Write CMD `setlocal`/`endlocal` and PowerShell `try/finally` snippets to set a temporary variable, then explain why an already-running child's environment does not update after cleanup.

**Exercise 31 — Protecting Secrets.** A developer accidentally committed `.env` with a token and then added `.env` to `.gitignore`. Why is that insufficient? List credential and repository remediation steps per org policy.

**Exercise 32 — Environment Injection.** An untrusted config file could alter `PATH` and runtime-influencing variables. Explain the risk for elevated processes and propose an allowlist of permitted keys.

**Exercise 33 — IDE Bug.** Terminal sees `DATABASE_HOST` yet the Debug button does not. Build a checklist covering parent process, CWD, Run Configuration, loader, path, and precedence.

**Exercise 34 — Classifying Errors.** Classify these symptoms as parser, type, runtime/environment, or code execution errors: missing key, `PORT=abc`, value `#` truncated, Docker container missing variable, PowerShell rejecting `KEY=value`, and Bash `source` running command substitution.

**Exercise 35 — Comprehensive Design.** Design a config contract for a sample web app: `.env.example`, allowed keys, type/default schema, CLI–process–file–default precedence, secret policy, loader path, BOM/newline handling, missing/malformed behavior, child propagation, CI/Docker/IDE behavior, and negative tests. Demonstrate the app **starts consistently without ever running `source .env`**.

## 49. Key Takeaways

- **Dotenv is data for a specific parser, not a standard shell language.** The exact same `KEY=value` line can behave differently across loaders.
- **Shell variables, process environment, and `.env` entries are three separate concepts.** Files on disk are not automatically loaded into every process by the OS.
- **Bash `KEY=value` does not export by itself**; PowerShell requires `$env:KEY = 'value'`, and CMD requires `set "KEY=value"`.
- **Quoting, `#` comments, `\n` escapes, `export` prefixes, and `$VAR`/`${VAR}` interpolation are parser-dependent.** Never assume one loader matches Bash, Docker Compose, or another library.
- **`source .env` executes contents as shell code**, including command substitutions and side-effecting commands; it is **not a safe dotenv parser**.
- **`set -a` does not fix the data/code boundary** and does not revert variables, shell options, or side effects from `source`.
- **Separate parsing a mapping from mutating environment.** APIs like `dotenv_values` and `load_dotenv` carry different contracts; children inherit environment passed at creation time.
- **Precedence must be defined explicitly:** CLI, environment, dotenv, and defaults win according to app policy—no universal order spans all frameworks.
- **Environment values are strings.** `DEBUG=false` is not automatically Boolean false, and `PORT=8080` is not automatically an integer; always parse and validate before use.
- **Distinguish missing, empty, and invalid**, and verify duplicate keys, case sensitivity, and key names that clash between Windows and Unix.
- **UTF-8, BOM, CRLF/LF, and multilines must be verified at the byte level** when files cross Windows editors, Linux, and containers.
- **IDE terminals, Run/Debug processes, CI runners, and containers have distinct CWDs, environments, and loaders.** Never use a variable set in a different terminal as proof for a failing process.
- **Docker Compose `.env` for interpolation does not automatically inject variables into services.** `environment`, `env_file`, Docker CLI `--env-file`, and Node/Python loaders each require tool-specific understanding.
- **`.env` is not a secret manager**—it provides no encryption and is not secured by `.gitignore` alone; use secret injection, tight permissions, and rotation upon exposure.
- **Never allow untrusted config files to alter `PATH`, load arbitrary modules, or assemble shell commands** inside privileged processes.
- **Verify outcomes via parsed values, types, winning sources, live process environment, and exit statuses**, not merely what looks right in a terminal.

Clearly understanding the **difference between dotenv syntax and shell script syntax** keeps **configuration** cleanly separated from **executable code**. When the loader, schema, precedence, environment, and permissions are explicitly defined, the same application behaves predictably across Bash, PowerShell, CMD, IDEs, CI, and containers—without turning `.env` into a dangerous script.

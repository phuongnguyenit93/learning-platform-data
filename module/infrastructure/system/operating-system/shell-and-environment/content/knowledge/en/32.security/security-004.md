# Keeping Arguments Intact and Explicitly Identifying the Target Program

Suppose an automation application needs to open a file named `Báo cáo tháng 12; final.txt`. If the developer concatenates the filename into a command string and passes that string to a shell, spaces and the semicolon can be parsed as **control syntax** instead of part of **one filename argument**. Another risk arises when the application invokes `converter` by bare name: if `PATH` or the working directory is altered, the program executed **is not necessarily the executable the author intended to run**.

In the **Security** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson focuses on two foundational conditions for calling external tools safely:

1. **Preserving argument boundaries:** data is passed as a structured argument list (`argv`), never turned into shell code or unexpectedly split/merged.
2. **Explicitly identifying the target program:** the executable is chosen by a trusted path, provenance, and lookup environment, not merely by a bare name that could resolve to a different program.

These concerns relate directly to Bash, PowerShell, CMD, paths, quoting, environment variables, `PATH`, stdin/stdout/stderr streams, and exit status. A syntactically valid call that picks the wrong executable or feeds input into the wrong option can still cause serious side effects.

**Learning Objectives**

- Distinguish **command text**, **executable identity**, **argv**, **environment**, and **working directory**.
- Understand the difference between invoking an executable directly and invoking via a shell.
- Keep a single argument containing spaces, quotes, `$`, `&`, newlines, or wildcards from being split or re-interpolated.
- Recognize **shell injection**, **argument/option injection**, **PATH hijacking**, and mismatches caused by symlinks or wrapper tools.
- Construct safe invocations across Bash, POSIX `sh`, PowerShell, CMD, Python `subprocess`, and Node.js `child_process`.
- Apply program allowlists, path checks, `--` where supported by the tool, stdin passing, or structured data over APIs.
- Build a test suite covering unusual filenames, exit codes, stdout/stderr, Windows/Unix, and CI environments.

> **Safety note:** Test only with harmless commands, dummy files, and programs you own. This lesson does not ask you to execute code from untrusted sources, modify system-wide `PATH`, elevate privileges, or delete/overwrite real data.

## 1. A Process Invocation Has Multiple Distinct Parts

An application invoking an external tool can be modeled as:

```text
process invocation
    executable   : program to run
    arguments    : list of strings with per-element boundaries
    environment  : environment variables of the child process
    cwd          : working directory at process creation
    stdin        : input data or EOF
    stdout       : output data
    stderr       : diagnostic messages
    exit status  : process outcome per contract
```

**Not every component is a command string.** On POSIX systems, the `execve` family of APIs accepts an executable pathname, an `argv` array, and an environment. On Windows, `CreateProcess` has its own contract for application name and command line; runtimes typically provide argument-list APIs so developers do not have to concatenate strings manually.

A common mistake is collapsing all of the above into one string:

```text
"cd " + cwd + " && " + tool + " " + input + " > " + output
```

This is no longer structured data. The string requires a shell to parse syntax, expand variables, and apply control operators. Whenever `cwd`, `tool`, `input`, or `output` is not strictly controlled, the code/data boundary breaks easily.

## 2. "One Argument" Does Not Mean "One Word Without Spaces"

Consider three dummy filename strings:

```text
report final.txt
data;review.csv
team[2026]*.txt
```

In an **argument vector**, each of those strings can be **exactly one element**. In a command string read by a shell, spaces, `;`, `[`, and `*` can carry syntactic meaning or trigger expansion, depending on the shell.

For instance, a program receiving:

```text
argv[0] = "viewer"
argv[1] = "--input"
argv[2] = "report final.txt"
```

differs completely from:

```text
argv[0] = "viewer"
argv[1] = "--input"
argv[2] = "report"
argv[3] = "final.txt"
```

The visible characters are identical, yet the **argument count and boundaries differ**, causing the program to select a different input or fail.

## 3. Command Text Is a Language; `argv` Is Data

In Bash, the line:

```bash
printf '%s\n' alpha beta
```

is parsed by the shell into the executable/builtin `printf` and its arguments. The quotes in `'%s\n'` are **shell syntax**, not part of the format string value received.

In a direct-invocation API:

```python
import subprocess

subprocess.run(
    ["python3", "--version"],
    check=True,
)
```

the runtime takes **two elements** in the argument list and invokes the program via the process interface. It does not need to parse shell characters concatenated from user strings; however, **the name `python3` may still be resolved via `PATH`**. Keeping `argv` intact and selecting a trusted executable are **two separate responsibilities**.

A process can still receive an option with dangerous meaning even when `argv` is preserved properly. Thus "no shell" **eliminates one class of risk**, without replacing target-application validation.

## 4. Diagram of Two Trust Boundaries

```mermaid
flowchart TD
    A["User / config / CI input"] --> B["Validator / allowlist"]
    B --> C["Select trusted executable"]
    B --> D["Build argv element by element"]
    C --> E["Process creation API"]
    D --> E
    E --> F["Target program"]
    F --> G["Program's option parser"]
    G --> H["Files, network, data"]
    B -. "Avoid building command string" .-> I["Shell parser"]
    I -. "If misused" .-> F
```

Check each in turn:

- **Who is permitted to choose the executable?** Can users supply arbitrary paths?
- **Who determines options?** Could user data become a new flag?
- **Who parses the data?** Bash, PowerShell, CMD, the target program, or a library?
- **Under what privileges does the process run?** Which environment, `cwd`, `PATH`, and credentials are inherited?

No single quoting function answers all four questions.

## 5. Shell Injection and Argument Injection Are Two Different Bugs

**Shell injection** happens when unintended data becomes shell syntax. For example, a string containing `;`, `|`, or `$(...)` is concatenated into `bash -c`.

**Argument/option injection** happens when a value, though passed intact as one argument, is interpreted by the **target program's option parser** as a flag or different action. A filename like `--output=/somewhere` can be treated by the tool as an option if placed in the wrong position without a delimiter.

| Situation | Primary risk | How to handle |
| --- | --- | --- |
| Data concatenated into `sh -c` | Shell injection | Avoid shell; pass `argv` |
| Filename starting with `-` | Option injection | `--` if tool supports it, or `./...` path / appropriate API |
| Command name looked up via untrusted `PATH` | PATH hijacking | Trusted executable path, inspect lookup environment |
| Data becomes regex/SQL/URL inside tool | Tool-specific language injection | Specialized parser/schema/API, not just shell quoting |
| Process runs with high privileges | Larger side effects | Least privilege, verify identity and scope |

**Keeping `argv` intact is necessary but not sufficient** for safely calling an external tool.

## 6. Do Not Turn Input into Shell Code Just for String-Concatenation Convenience

Python example **not to use with arbitrary data**:

```python
import subprocess

user_filename = "report final.txt"

# NOT recommended: a string will be parsed by a shell.
# subprocess.run("viewer " + user_filename, shell=True)
```

If the value comes from an untrusted request or config, concatenation can alter the argument count or let shell characters form control operators. `shlex.quote` can assist in **some specific POSIX shell contexts**, yet it does not turn command-string concatenation into a safe cross-platform API.

Instead:

```python
# Illustrates structure only; do not execute "viewer" unless installed.
argv = ["/trusted/bin/viewer", "--input", user_filename]
```

When executing, ensure the executable path **truly belongs to a trusted area** and `--input` is supported by the program.

## 7. Shell Quoting Is Only One Layer of `argv` Preservation

In Bash:

```bash
name='report final.txt'
printf '<%s>\n' "$name"
```

`"$name"` keeps the variable's contents as **one argument**, preventing Bash word splitting and pathname expansion in ordinary contexts. By contrast:

```bash
# Counterexample only; not recommended:
# printf '<%s>\n' $name
```

Unquoted `$name` can split into multiple words and glob depending on its value. Remember that shell quoting does not replace **escaping for regex, URLs, JSON, SQL, or the target program's option parser**.

## 8. Bash: `argv` Arrays Instead of One String Containing the Entire Command

Bash supports indexed arrays. When multiple options are conditional, build an array:

```bash
#!/usr/bin/env bash
set -euo pipefail

input='report final.txt'
mode='summary'

# Demo command only prints each argument, does not modify files.
args=(--input "$input" --mode "$mode")
printf 'argument=<%s>\n' "${args[@]}"
```

`"${args[@]}"` expands to **exactly one argument per array element** (including empty values). Do not replace it with `${args[*]}` inside double quotes when the goal is preserving per-element boundaries; `"${args[*]}"` normally joins elements into **one string** using `IFS`'s separator.

To call a real tool, do so only after choosing a trusted executable:

```bash
# Illustrative syntax when the tool exists and is verified:
# "$trusted_executable" "${args[@]}"
```

Never store the entire command in `command="tool --input '$input'"` and run `$command` or `eval "$command"`. That loses argument boundaries and/or adds another shell parsing pass.

## 9. Bash: `"$@"` Differs from `"$*"`

Inside a Bash function:

```bash
show_args() {
    local index=0
    for arg in "$@"; do
        printf 'argv[%d]=<%s>\n' "$index" "$arg"
        index=$((index + 1))
    done
}

show_args 'a b' '' '*.txt' 'semi;colon'
```

Expect **four elements**, one of which is the empty string, and `*.txt` preserves its asterisk. `"$@"` forwards positional parameter boundaries intact.

Comparison:

| Bash syntax | Important behavior |
| --- | --- |
| `"$@"` | Each positional parameter becomes one argument |
| `"$*"` | One argument joining all positional parameters |
| Unquoted `$@` | Word splitting and pathname expansion can occur |
| Unquoted `${array[@]}` | Splitting/globbing can occur depending on contents and context |
| `"${array[@]}"` | Each array element is kept as one argument |

`"$@"` is the standard choice when **forwarding** arguments from a wrapper to another tool:

```bash
run_demo() {
    printf 'received: <%s>\n' "$@"
}
run_demo 'name with spaces' ''
```

POSIX `sh` supports `"$@"` yet **has no Bash arrays**. If the shebang is `#!/bin/sh`, do not write `args=(...)`.

## 10. Empty Data Is Also a Valid Argument

```bash
show_args 'before' '' 'after'
```

An application may use an empty argument to express "parameter supplied with an empty value". If a wrapper accidentally drops this element, the program receives arguments at shifted positions.

Python example:

```python
import sys

# Program receives an empty argument if the launcher passes argv properly.
for i, value in enumerate(sys.argv):
    print(f"arg[{i}]={value!r}")
```

**Never use truthiness to drop all empty arguments** if the tool's contract distinguishes empty from missing. Removal should follow the schema: which flags are omitted when absent, and which flags require an empty value.

On POSIX systems, you cannot embed a NUL byte (`\0`) inside an `argv` element because strings at the exec interface are NUL-terminated; Windows also has its own string representation rules. If data contains binary/NUL bytes, pass it via **stdin, files, or a protocol** instead of forcing raw bytes into `argv`.

## 11. Quotes Inside Data Are Not Always Syntax

A dummy filename:

```text
She said "hello".txt
```

In Bash:

```bash
name='She said "hello".txt'
printf '<%s>\n' "$name"
```

The double quotes inside `name` are **data characters**. Bash does not automatically re-parse a variable's value into a new layer of quotes after simple expansion. Therefore, do not try to "add quotes into a data string" expecting the shell to recognize them as syntax.

Counterexample:

```bash
# Flawed design if trying to quote to create argv boundaries:
# name='"a b"'
# some_tool $name
```

Those `"` characters inside the value do not turn into quoting syntax from the initial parse step. The right fix is **quoting the expansion** `"$name"` or passing separate elements in `argv`.

## 12. Bash: Command Substitution and Expansion Must Be Controlled

Before invoking an executable, Bash can perform:

- Parameter expansion `$VAR` and `${VAR}`.
- Command substitution `$(command)`.
- Arithmetic expansion `$((...))`.
- Filename expansion/globbing `*`, `?`, `[...]`.
- Word splitting on unquoted expansions.
- Process substitution in Bash where supported.

Harmless example:

```bash
pattern='*.txt'
printf 'literal=<%s>\n' "$pattern"
```

Prints literal `*.txt` without expanding a file list. Yet if you omit quotes in a pathname-expansion context, results can depend on **which files exist in CWD**.

**Never use `eval` to "restore quoting"**: it sends data through a new shell parsing pass, raising the risk of data becoming code.

## 13. Never Build a Command from Text and Call `eval`

A risky design:

```bash
# DO NOT RUN with external data:
# cmd="some_tool --input $user_value"
# eval "$cmd"
```

`eval` forces the shell to read data as **new syntax**. `;`, `|`, redirections, command substitutions, or variable expansions can execute in the shell during the second parse pass.

Replace with:

```bash
# Inspect argv structure using printf only.
user_value='safe name; still data.txt'
args=(--input "$user_value")
printf '<%s>\n' "${args[@]}"
```

If a workflow genuinely needs to express a pipeline, **write the pipeline structure in trusted code** or use APIs connecting processes via pipes. Never use user input to build a mini shell interpreter with `eval`.

## 14. POSIX `sh`: Preserving Arguments Without Bash Arrays

POSIX `sh` supports `set --` to rebuild positional parameters:

```sh
#!/bin/sh
set -eu

filename='a b; c.txt'
set -- --input "$filename" --mode summary

for arg do
    printf 'argument=<%s>\n' "$arg"
done
```

`set --` replaces the current positional parameters with the new list. `"$@"` likewise preserves each element:

```sh
printf 'argument=<%s>\n' "$@"
```

Consideration: calling `set --` inside a function or wrapper script **overwrites existing positional arguments in that scope**. When adding options, deliberately save/forward the proper list instead of silently clobbering caller-supplied arguments.

## 15. Shell Globbing Does Not Replace a Structured File List

```bash
printf '<%s>\n' ./*.txt
```

When a glob matches multiple files, the shell can generate multiple arguments. When nothing matches, depending on shell/options, the pattern may be **kept literal**, vanish, or error.

Furthermore, each filename can contain spaces/newlines/Unicode. If the goal is processing files **explicitly selected by the application**, pass the path list directly rather than globbing outside the permitted scope.

For files discovered via `find`, avoid:

```bash
# DO NOT use with arbitrary filenames:
# for file in $(find . -type f); do ...
```

Command substitution plus word splitting **destroys filename boundaries**. Use `find -exec ... {} +`, a NUL-delimited protocol when supported by the tools, or the application language's filesystem API.

## 16. The Target Program Is an Executable File, Not Just a Command Name

A command:

```bash
converter --input image.png
```

asks the shell to look up `converter`. That name can resolve to:

- A shell function or alias named `converter`.
- A shell builtin (for other command names).
- The first matching executable on `PATH`.
- A wrapper script calling another executable.
- A symlink to another binary.

Safe automation must know **which program is actually selected**, who has permission to modify that path, and under what privileges the process runs.

```mermaid
flowchart TD
    A["Tool name: converter"] --> B["Shell / PATH lookup"]
    B --> C["Alias or function?"]
    B --> D["Executable path"]
    D --> E["Symlink or wrapper?"]
    E --> F["Actual target program"]
    F --> G["Arguments and environment"]
    F --> H["File/network side effects"]
```

**A trusted absolute path is generally better than a bare name**, yet is still insufficient if the file or its containing directories can be modified by untrusted parties.

## 17. `PATH` Is a Security-Relevant Input

In Bash:

```bash
printf 'PATH entries (not for public logs): %s\n' "$PATH"
type -a python3
command -v python3
```

This snippet is for observation only, yet **never print `PATH` into public logs** if it exposes internal details or sensitive paths. `PATH` defines directories searched for commands, usually in order; an executable of the same name in a higher-precedence directory can be run instead.

Example:

```text
PATH=/workspace/bin:/usr/bin:/bin
       ^ can someone else modify this location?
```

If `/workspace/bin` belongs to a user-modifiable repository, a command named `git` or `converter` placed there can precede the trusted binary. **This is PATH hijacking**, even when `argv` and quoting are completely accurate.

Solution: select an **executable with controlled provenance**, avoid directories writable by untrusted actors early in `PATH`, restrict modification permissions on executables, and use absolute paths where appropriate.

## 18. Current Directory in Lookups Can Be an Attack Vector

On Unix, a `.` or empty entry in `PATH` can cause command lookup in the **current working directory** depending on environment/shell rules. On Windows, executable search order can also include the application directory, current directory, and other sources depending on the API/launcher.

If automation runs inside an untrusted source directory and invokes a bare command name, an attacker or input with write access to that directory can place an executable of the same name there.

Practices:

- Never rely on CWD to select sensitive executables.
- Use `./tool` **only when that specific file in CWD is controlled/accepted**; `./` does not make an executable safe by itself.
- Never prepend `.` to `PATH` for privileged tasks.
- Lock or validate the working directory, remembering that **CWD does not replace file permissions**.
- In CI environments, checked-out repositories can contain files introduced by untrusted pull requests; never run utility-named wrappers from the repo under privileges holding secrets.

## 19. Specifying an Absolute Path Avoids Ambiguity Yet Still Requires Write-Permission Checks

POSIX example:

```bash
/usr/bin/env --version
```

An absolute path pins the **initial file path** (on systems with that executable), bypassing `PATH` to locate `env`. However, `env` can still look up subsequent tools via `PATH`; and the file itself can be replaced if directories/files are writable.

A stronger contract checks:

1. The path comes from **trusted configuration**, never arbitrarily from requests.
2. Parent directories, executables, and symlink targets have **proper write restrictions**.
3. The binary was installed via a package/release system trusted by the organization.
4. When software supply-chain controls apply, enforce **signatures, hashes/attestations** per trusted workflow.
5. No channel can swap the executable between check and execution (or use system/handle APIs reducing TOCTOU where needed).

A path looking like `/usr/bin/tool` does not prove every Linux distro places the binary there. **Fail early** if a dependency is missing; do not fall back to searching by bare name without policy.

## 20. `command -v` and `which` Are Diagnostic Tools, Not Security Guarantees

```bash
command -v python3
type -a python3
```

`command -v` can return a function/builtin name or a path per shell rules; `which` is usually a separate external utility with different behavior that may miss shell aliases/functions.

Check at time T:

```text
T0: command -v converter -> /trusted/bin/converter
T1: file or symlink is replaced
T2: app launches the saved path
```

This is **time-of-check/time-of-use (TOCTOU)**. Checking paths before running helps diagnostics, yet cannot guarantee the file will not change if an adversary has write access.

For high-trust environments, control **directory/executable write permissions, packaging, sandboxing**, and consider descriptor/handle-based open/execute APIs where supported by the OS. Never build security solely by calling `which`.

## 21. Symlinks and Wrappers Can Redirect the Real Target

```text
/opt/tools/converter
    -> symlink to /opt/releases/converter-v2
         -> shell wrapper invoking another program
```

If you only check the string `/opt/tools/converter`, you may miss:

- A symlink whose target changes after deployment.
- A wrapper script calling `python`/`java` via `PATH`.
- A wrapper reading `.env`, shell profiles, or plugins from untrusted directories.
- Plugin loading or dynamic library mechanisms inside the real executable.

The solution is not "ban all symlinks", but **defining provenance and ownership for the entire chain**. Some workflows atomically swap release symlinks cleanly when parent directories and deployment pipelines are controlled.

Do not call `realpath` and consider security finished: results can change via filesystem races and do not verify executable contents.

## 22. Script Interpreters Are Another Target Layer

A file with a shebang:

```bash
#!/usr/bin/env python3
```

on Unix normally uses `/usr/bin/env` to **locate `python3` via environment/PATH**, instead of hardcoding `/usr/bin/python3`. This helps with virtualenvs, yet **adds another lookup** that must be trusted.

A shebang:

```bash
#!/bin/sh
```

selects an interpreter at a fixed path, though `/bin/sh` may be dash, Bash in compatibility mode, ash, or another tool depending on the system.

When security matters, verify **who controls and can edit both the script and interpreter**, and how environment variables influence startup. Adding a shebang does not make a script from an untrusted source safe.

## 23. Wrapper Scripts Easily Lose `argv` Boundaries by Accident

A dangerous wrapper:

```bash
#!/usr/bin/env bash
# Do not use:
# /trusted/bin/tool $*
```

Unquoted `$*` causes splitting/globbing; `"$*"` merges everything into one argument. Common pattern:

```bash
#!/usr/bin/env bash

# Illustrates forwarding only; do not call tool unless verified:
# exec /trusted/bin/tool "$@"
printf 'forwarded=<%s>\n' "$@"
```

`exec` here (if uncommented with a real executable) **replaces the shell process with the executable**, without spawning an extra shell, passing `"$@"` as separate arguments. Yet if the tool path is untrusted, `exec` only runs the wrong target faster.

A wrapper must preserve the child's exit code when not using `exec`, while avoiding printing raw `argv` that may contain secrets.

## 24. Argument Injection: Filenames Starting with a Hyphen

Consider filenames:

```text
-n
--version
--output=other.txt
```

If a tool takes a file as a positional argument yet its parser still checks for options, the filename can alter behavior. For example, `cat -n` does not read a file named `-n`; it enables line numbering.

Many Unix utilities support `--` to end option parsing:

```bash
# Illustration: read-only commands; require corresponding files to exist.
cat -- ./-n
grep -F -- 'needle' ./--version
```

For relative paths, `./-n` also helps tools unaware of `--` see a pathname not starting with `-`. However, **not every CLI supports `--`**, and a tool may have nested subcommands/option parsers.

When a tool handles untrusted input, read its exact contract: which options are allowed, where delimiters sit, and whether positional arguments are guaranteed to be treated as data.

## 25. `--` Does Not Protect Data Placed Before the Delimiter

Two structures:

```text
tool --format json -- input-filename
tool --format input-filename -- other-data
```

have different meanings. If `input-filename` sits in the value slot of an option, a trailing `--` **does not change how the earlier option is interpreted**.

Moreover, `--` only stops **option parsing** in tools that support it; it does not stop the application from:

- Interpreting the value as an expression/SQL/regex.
- Following a symbolic link to an out-of-scope file.
- Using the path for write/delete operations with side effects.
- Selecting an unauthorized plugin or URL.

A safe API must validate **argument semantics** after preserving boundaries: which files may be accessed, which schemes are permitted, and which parser handles the data.

## 26. Option Allowlists: Users Pick Values, Not Flags

Suppose an application allows converting images with:

```text
format ∈ {png, webp}
quality ∈ {1..100}
input_file ∈ designated upload directory
```

Instead of concatenating:

```text
"converter " + user_options
```

map schema fields to an argument list:

```python
def converter_args(format_name: str, quality: int, input_path: str):
    if format_name not in {"png", "webp"}:
        raise ValueError("Unsupported format")
    if not isinstance(quality, int) or isinstance(quality, bool):
        raise ValueError("Quality must be an integer")
    if not 1 <= quality <= 100:
        raise ValueError("Quality out of range")

    # Structural example; flag contract depends on the real tool.
    return ["--format", format_name, "--quality", str(quality),
            "--", input_path]
```

Do not invoke a fake executable from this example. The real tool must support `--format`, `--quality`, and `--`; **never assume flags exist**.

If a feature does not let users choose an output path, never expose an `extra_args` field passed directly into `argv`; that reopens arbitrary tool option selection.

## 27. Validate Paths Against Allowed Scope, Not Just Character Regexes

A filename with spaces, quotes, or Unicode **is not inherently dangerous**. A filename containing only `[A-Za-z0-9_]` can still point outside the allowed directory if the application joins paths improperly.

When a tool may only read under one directory:

1. Pick the base directory from **trusted configuration**.
2. Parse the user-supplied path under the target filesystem's rules.
3. Disallow traversal or out-of-scope absolute paths per policy.
4. Handle symlinks, reparse points, mount points, and races (TOCTOU).
5. When possible, open files using **directory-handle-based APIs** and check permissions instead of relying purely on string comparisons.
6. Pass the file descriptor/handle or carefully selected path to the child when supported by the tool.

Calling `Path.resolve()` then `is_relative_to()` helps check at one instant, yet **does not prevent filesystem changes between check and child open**. Never treat string-prefix checks like `path.startswith(base)` as reliable security boundaries.

## 28. Python: `subprocess.run` with an `argv` List and `shell=False`

A **safe, side-effect-free execution example**:

```python
import subprocess
import sys

values = ["report final.txt", "semi;colon", "*.txt", ""]

result = subprocess.run(
    [
        sys.executable, "-c",
        "import sys; print(repr(sys.argv[1:]))",
        *values,
    ],
    shell=False,
    check=True,
    capture_output=True,
    text=True,
    timeout=5,
)
print(result.stdout.strip())
```

The child prints **a four-element list**; there is no Bash globbing or command splitting on `;`. `sys.executable` invokes the current process's Python interpreter per runtime info, instead of looking up `python` via `PATH`.

**Note:** `shell=False` does not prove the current interpreter binary is signed or installed from a trusted source; that is the runtime environment/supply chain's responsibility. The argument-printing example uses dummy data only; real `argv` may hold sensitive details and **should not be logged raw**.

## 29. Python: `shlex.split` Is Not "Input Sanitization"

Some code receives a string:

```python
import shlex

text = "--format png --input 'a b.txt'"
parts = shlex.split(text)
print(parts)
```

`shlex.split` parses a string using **POSIX shell-like rules**, which can help when the explicit contract is "user enters a command" in a controlled environment. However:

- The result is a token list; **it does not validate** which tokens are permitted options.
- It can misparse strings meant for CMD/PowerShell or Windows native command-line syntax.
- It does not make an untrusted executable path trustworthy.
- If the app later joins tokens into a `shell=True` string, shell risk returns.

For form/API inputs, it is far better to **accept typed JSON fields** rather than letting users type a mini command language and trying to scrub it with `shlex`.

## 30. Python: Explicit Executable Path, `cwd`, and `env`

A design pattern:

```python
import os
import subprocess
import sys
from pathlib import Path

working_dir = Path.cwd()  # Demo only; real apps pick a trusted directory.

child_env = os.environ.copy()
child_env["APP_MODE"] = "test"

result = subprocess.run(
    [
        sys.executable, "-c",
        "import os; print(os.getcwd()); print(os.environ['APP_MODE'])",
    ],
    cwd=working_dir,
    env=child_env,
    stdin=subprocess.DEVNULL,
    timeout=5,
    check=True,
    text=True,
    capture_output=True,
)
print(result.stdout)
```

Here:

- `sys.executable` picks the Python interpreter already running, avoiding bare `python`.
- `cwd` is passed via API, avoiding `cd ... && command`.
- `env` is passed as a mapping, avoiding `export ...; command`.
- `stdin=DEVNULL` keeps the child from blocking on interactive input.
- `timeout` and `check` provide supervision per Python's contract.

**Do not copy `os.environ` wholesale into every child in production**: it can contain secrets, preload variables, or unneeded `PATH` entries. The example is illustrative only; real systems build a **per-tool and per-OS environment allowlist**, keeping required system variables (such as `SystemRoot` when needed on Windows).

## 31. Python: `executable=` Differs from `args[0]`

`subprocess.Popen` provides an `executable` parameter for cases where the launched program path must differ from `args[0]`:

```python
# API illustration, do not execute:
# subprocess.Popen(
#     args=["display-name", "--version"],
#     executable="/trusted/bin/actual-tool",
# )
```

Importantly, **the executed file** and **`argv[0]` seen by the process** need not be the same string (especially on POSIX). Some programs inspect `argv[0]` to choose modes, so separating the two should be done intentionally.

For most applications, the simplest pattern is placing the **verified executable path as the first element of `args`** and omitting `executable=` unless specifically needed. This is easier to review and less prone to surprises.

## 32. Windows: `CreateProcess` Does Not Receive POSIX `argv` the Same Way

On POSIX, `execve` accepts an **`argv` array** at the OS API boundary. On Windows, `CreateProcessW` takes parameters such as `lpApplicationName` and `lpCommandLine`; the target process/runtime then parses the command line into arguments under its own rules.

Consequences:

- Windows has no single kernel-level rule forcing every executable to parse command lines identically.
- Standard C/C++ programs follow runtime rules for quotes and backslashes.
- Applications with custom parsers may interpret arguments differently.
- `cmd.exe` and PowerShell have **their own syntax languages**, so one universal quote helper cannot cover every execution path.

Prefer the **language/runtime's argument-list API**, specify the executable path explicitly, and **inspect actual received `argv`** on Windows. Never write a DIY "quote Windows" function wrapping every string in `"` and assume every tool reads it right.

## 33. PowerShell: Call Operator `&` and Argument Lists

In PowerShell, `&` is the **call operator**. It can invoke an executable by path:

```powershell
# Structural pattern: do not run fake files.
$trustedExe = 'C:\Tools\Approved\viewer.exe'
$fileName = 'report final.txt'
$toolArgs = @('--input', $fileName)

# When the executable is installed/approved:
# & $trustedExe @toolArgs
```

`@toolArgs` is **array splatting**, passing elements as arguments to the PowerShell call. Do not write:

```powershell
# Wrong goal when expecting & to parse a string with both path and args:
# $command = 'C:\Tools\Approved\viewer.exe --input "report final.txt"'
# & $command
```

The call operator does not turn a **string containing path + arguments** into a re-parsed statement. That is why **executable** and **arguments** must stay separate.

**Native argument passing limits:** PowerShell 7.3+ provides `$PSNativeCommandArgumentPassing` with behavioral modes; Windows PowerShell 5.1 uses legacy rules. When arguments contain **embedded quotes, empty strings, or backslashes**, outcomes can differ. Test with an executable that receives and prints `argv` on the exact target version/runtime, using dummy data only.

## 34. PowerShell `Invoke-Expression` Is a Dangerous Boundary

`Invoke-Expression` and its alias `iex` parse a **string as PowerShell code**. Pattern to avoid:

```powershell
# DO NOT run with external data:
# $command = "viewer.exe --input $userFile"
# Invoke-Expression $command
```

When `$userFile` contains PowerShell control characters like `;` or expressions, data can become code.

Alternative:

```powershell
$tool = 'C:\Tools\Approved\viewer.exe'
$userFile = 'semi;colon.txt'
$argsList = @('--input', $userFile)

# When the tool is verified:
# & $tool @argsList
```

Even without `Invoke-Expression`, an argument can still be misinterpreted by **`viewer`'s option parser**; schema and path policies must still apply.

## 35. PowerShell `Start-Process -ArgumentList` Needs Joining Verification

A common mistake is assuming:

```powershell
# API illustration only, do not run fake exe:
# Start-Process -FilePath $trustedExe -ArgumentList @('--input', 'report final.txt')
```

preserves all native argument boundaries like a POSIX `argv` array. Depending on PowerShell version and how the cmdlet calls the OS, `-ArgumentList` may **join elements into a single command-line string**, requiring separate quoting for spaces and quotes.

On .NET runtimes supporting `System.Diagnostics.ProcessStartInfo.ArgumentList`, you can add each argument so the framework constructs the command line instead of manual concatenation:

```powershell
# Configuration template, DO NOT Start process:
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = 'C:\Tools\Approved\viewer.exe'
$psi.UseShellExecute = $false
# Requires .NET runtime with ArgumentList, not all PS 5.1 hosts:
$psi.ArgumentList.Add('--input')
$psi.ArgumentList.Add('report final.txt')
```

**Never call Start if the executable path has not been verified.** On Windows PowerShell 5.1/.NET Framework, `ArgumentList` may be unavailable; choose a verified library/passing mechanism rather than copying incompatible snippets.

## 36. PowerShell `--%` Is Not a Cross-Platform Quoting Solution

PowerShell on Windows provides the **stop-parsing token** `--%` for certain native command calls. It reduces PowerShell's interpretation of the remainder of the line under specific rules, yet:

- Does not serve as a general cross-platform argument-list API.
- Has special rules for environment expansion and stop-parsing scope.
- Does not disable the **target program's** own parser.
- Does not eliminate command/option injection at downstream layers.
- Cannot be ported verbatim to Bash, CMD, or cross-platform PowerShell scripts.

In automation, prefer separate executable/path and arguments; if `--%` is needed for a specific Windows tool, test the exact **PowerShell version and target runtime**.

## 37. CMD: `cmd.exe /c` Adds Another Parser Layer

In CMD, `&`, `|`, `<`, `>`, `^`, `%`, and `!` carry special meaning depending on context, quoting, and delayed-expansion state.

**Risk illustration, do not execute**:

```bat
rem DO NOT use untrusted variables in a command string:
rem cmd.exe /c "viewer.exe %USER_FILENAME%"
```

Filenames with special characters can be parsed by `cmd.exe` as syntax instead of one argument. `set "VAR=value"` helps assign variables cleanly in batch, yet does not guarantee **every `%VAR%` expansion** preserves `argv` intact.

On Windows, invoke **native executables directly from the runtime** whenever possible. When running `.cmd` or `.bat` is unavoidable, treat it as a **program executed by the CMD interpreter**, not a binary receiving `argv` under `.exe` rules.

## 38. Batch Files on Windows Are a Special Case

A batch file `run.cmd` or `run.bat` is **interpreted by CMD**. Across some process-launch paths, Windows may invoke batch files via a shell even when the caller did not explicitly set `shell=True`; therefore, never assume batch arguments are preserved identically to calling a native `.exe`.

If a wrapper exists only as `.cmd`:

1. Prefer an alternative official native executable or API for the tool, if one exists.
2. Verify the batch file is installed from a **trusted source**, not resolved from an arbitrary `PATH`.
3. Never pass untrusted input to CMD commands without understanding and testing **both the launcher's and the batch script's escaping rules**.
4. Test on real Windows/runtime targets rather than guessing from Linux/WSL results.
5. Document characters/scenarios the wrapper **cannot safely support** and reject such inputs instead of running ambiguously.

Runtime documentation often highlights batch caveats. For instance, **Python notes that batch files may go through the system shell on Windows even with `shell=False`**. Do not oversimplify that into "just use `shell=True`"; verify your exact Python version/contract and test with fixtures. Whenever possible, **avoid an intermediate batch layer** for untrusted input.

## 39. CMD Delayed Expansion Can Alter Data Containing `!`

In batch, `%VAR%` and `!VAR!` have distinct expansion phases, especially when `EnableDelayedExpansion` is active.

```bat
@echo off
setlocal DisableDelayedExpansion
set "DEMO_VALUE=hello!world"
echo DEMO_VALUE is configured
endlocal
```

This example **does not print the value**, showing how to avoid echoing data into logs. A batch script with delayed expansion enabled can handle `!` characters unexpectedly when variables or command lines are parsed.

Do not assume wrapping `%VAR%` in `"..."` handles all metacharacters, percent expansions, newlines, or nested `cmd /c`. If arbitrary filenames must be passed, use the language's **native process API/argument list** and test with an `argv`-printing executable on Windows.

## 40. Windows Lookups: `PATHEXT`, Directories, and Name Collisions

Windows command resolution also involves `PATHEXT`, file extensions, the command processor, PowerShell aliases/functions, and the calling API's search rules.

PowerShell diagnostic example:

```powershell
Get-Command python, git -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source
```

In CMD you can use:

```bat
where.exe python
where.exe git
```

These are **observation tools**, not guarantees that every launcher uses the same lookup order. `where.exe` searches by its own rules, PowerShell uses alias/cmdlet/function resolution, and application APIs may follow different logic.

To invoke a trusted utility in Windows automation, use a **managed native executable path** and verify its extension/path. Avoid relying on bare `tool` names when CWD or `PATH` could contain files placed by untrusted parties.

## 41. Node.js: `spawn` with an Arguments Array and `shell:false`

Node.js `child_process.spawn` provides an API accepting executable and arguments separately:

```javascript
const { spawn } = require("node:child_process");

const values = ["a b", "semi;colon", "*.txt", ""];
const child = spawn(
  process.execPath,
  ["-e", "console.log(JSON.stringify(process.argv))", "--", ...values],
  { shell: false, stdio: ["ignore", "pipe", "pipe"] },
);

let output = "";
child.stdout.setEncoding("utf8");
child.stdout.on("data", chunk => { output += chunk; });
child.stderr.resume();
child.on("error", err => console.error("spawn_error", err.code));
child.on("close", (code, signal) => {
  console.log({ code, signal, output: output.trim() });
});
```

This pattern spawns a **Node child using the same runtime** and prints `argv` for dummy data. `process.execPath` avoids looking up `node` via `PATH`. Output here is small; for children producing large output, cap byte counts and handle stream backpressure.

**`shell:false` does not remove the target program's option parser**; `-e` and `--` in the snippet are Node runtime options, not universal flags for every executable.

## 42. Node.js `exec` and `execFile` Differ at the Shell Boundary

| API | Common contract | Risks to verify |
| --- | --- | --- |
| `exec(commandString)` | Runs a string through a shell | Command/shell injection if content is concatenated from external input |
| `execFile(file, args)` | Runs an executable with arguments | Executable lookup, option injection, output buffer; platform-specific |
| `spawn(file, args, {shell:false})` | Child process with streams, `argv` | Stream/exit handling, lookup, option injection |
| `spawn(file, args, {shell:true})` | Invokes command via shell | Arguments can go through shell parser; not a safe default |

Never pass a string assembled from a web request into `exec(...)`. For Windows `.cmd`/`.bat`, use verified mechanisms per Node.js guidance and test argument boundaries; if a native `.exe` or alternative API exists, prefer it.

Depending on version/runtime, Node also has options like `windowsVerbatimArguments`. Enabling this option **shifts escaping/quoting responsibility onto the caller** rather than increasing safety. Use it only when you fully understand the target executable's parser.

## 43. Data File Paths and Executable Paths Need Different Policies

A file-processing program typically involves two paths:

```text
executable = /opt/approved/bin/analyzer
input      = /workspace/uploads/report final.txt
```

The **executable** must be trusted for its **code contents**, installation source, and write protections. The **input file** can be user-supplied, yet must be constrained by **path scope, permissions, and schema**, never promoted into code.

Never accept a user-supplied value as an executable path merely because it ends in `.exe` or has the executable bit set. That is equivalent to granting arbitrary program selection. If business logic permits picking among a few tools, use an allowlist:

```python
TOOLS = {
    "analyze": "/opt/approved/bin/analyzer",
    "inspect": "/opt/approved/bin/inspector",
}

requested_tool = "analyze"
tool_path = TOOLS[requested_tool]
```

This is a **mapping example**, not a file-existence check; actual paths must be provisioned, protected, and verified. **Never build the mapping from untrusted uploads or repositories** where someone could edit entries.

## 44. Do Not Pass Secrets in Raw `argv` When Better Channels Exist

Arguments are convenient for automation, yet depending on OS and permissions, **command-line arguments can appear in process inspection, diagnostic logs, CI traces, or crash reports**.

Pattern to avoid:

```text
approved-client --password=ACTUAL_SECRET
```

Replace with tool-supported mechanisms such as:

- The environment's secret manager or identity/token service.
- Passing the secret via stdin/dedicated pipe if supported by the protocol without echoing.
- A temporary secret file with strict ACL/mode, short lifetime, and cleanup.
- Environment scoped **strictly to the process needing it**, if accepted by the threat model.

Even when the argument list is preserved intact, **secrets can still leak**. Preserving `argv` is no substitute for secret-handling and logging design.

## 45. Environment Can Alter a Trusted Executable's Behavior

An absolute executable path may be right while the program is still influenced by:

- `PATH` when it invokes other utilities itself.
- Module/library search paths (such as runtime plugin paths).
- Proxy, CA/trust-store settings, locale, and timezone.
- Shell/runtime startup variables.
- `HOME` or configuration directories read by the process.

If a parent passes the entire environment from an untrusted source to a privileged child, certain values can affect executable/dynamic loading/command lookup **after spawning**.

Principle: **least-privilege environment**; construct a per-tool allowlist, remove unneeded risky variables, choose a trusted `cwd`, protect config/plugin files, and apply runtime isolation where appropriate. Never modify system-wide `PATH` or elevate privileges just to "make the command run".

## 46. Case Study: Filename with Semicolon Alters Command String

**Context:** a web service receives filename `report;final.txt`, builds `"converter " + filename`, and runs it through a shell.

If the filename contains characters such as `;`, `|`, or substitution syntax, the shell can split or re-interpret the string under its syntax. Even a benign name like `report final.txt` splits into **two arguments**.

**Correct analysis:** the flaw lies in **putting data into the shell language**. Wrapping the filename in a regex "filter special characters" does not solve it completely, especially across Unicode, quotes, whitespace, and Bash/PowerShell/CMD differences.

**Fix:**

1. Pick the executable path from a trusted allowlist.
2. Receive the filename as a data field and validate its file scope.
3. Pass `["--input", file_name]` to a process API without concatenating a command string.
4. Use the `--` delimiter when supported by the tool and placed appropriately.
5. Verify `argv` via a **test child that only prints arguments**, without real data or side-effecting commands.

## 47. Case Study: Filename Starting with `--output=` Remains Risky Despite Valid `argv`

**Context:** a service invokes a tool with:

```text
argv = ["viewer", "--open", "--output=other.txt"]
```

It intends to open a file literally named `--output=other.txt`. Yet the tool can interpret that argument as an **output flag** instead of a filename if its parser allows it.

**Root cause:** this is **option injection**, not necessarily shell injection. Passing one `argv` element cleanly does not turn an option into data.

**Fix:** use an explicit value-taking interface/flag, a properly positioned `--` delimiter if supported by the tool, or a relative `./` pathname per the tool's rules. Never accept raw client-chosen options when business logic only permits picking a filename.

If the target program has no safe way to distinguish options from filenames, consider **passing data via stdin or a file descriptor** supported by the tool.

## 48. Case Study: `shell=False` Yet Running the Wrong Executable from `PATH`

**Context:** a Python app calls:

```python
# Illustrative only:
# subprocess.run(["report-tool", "--version"], shell=False)
```

The app avoids shell injection, yet a directory early in `PATH` holds another executable named `report-tool`. The parent process runs with credential-reading privileges and the child may inherit its environment.

**Bug:** `shell=False` only avoids one layer of command-string parsing; it does not ensure a bare name resolves to a trusted executable.

**Fix:**

- Pick a provisioned and protected executable path.
- Verify write permissions on the executable and its parent directories.
- Give the child a minimal environment.
- Restrict service/job privileges.
- Log the **permitted tool identifier/version** instead of raw secrets.

Never fix by running the child elevated to "ensure the right tool": higher privileges only worsen the impact of selecting the wrong executable.

## 49. Case Study: PowerShell Receiving One String with Both Command and Arguments

**Context:** script:

```powershell
$command = 'C:\Tools\Approved\viewer.exe --input "report final.txt"'
# & $command
```

The author expected `&` to re-parse the text and run `viewer.exe`. However, PowerShell's call operator **is not `Invoke-Expression`**; it does not split a command string containing flags into an executable and argument list.

**Fix:**

```powershell
$exe = 'C:\Tools\Approved\viewer.exe'
$argsList = @('--input', 'report final.txt')
# & $exe @argsList
```

If targeting both Windows PowerShell 5.1 and PowerShell 7+, include an **`argv`-inspection executable** in your test matrix, as native quoting for embedded quotes and empty strings varies across versions.

## 50. Case Study: CMD Corrupts Filenames Containing `!` or `&`

**Context:** a batch wrapper receives a filename from the command line, uses `%1`/`%*`, and builds a downstream `cmd /c` string. On tests with `a.txt` everything works. With `a&b!.txt`, CMD handles metacharacters and delayed expansion unexpectedly.

**Root cause:** input crosses **multiple CMD parser layers**, no longer remaining intact data. Guessing and adding another pair of double quotes fails when strings contain quotes, percent signs, or delayed expansion.

**Fix:** avoid batch wrappers when possible; use an `.exe`/native API with explicit arguments and test on Windows. If batch is unavoidable, constrain the input contract and thoroughly test metacharacters/quoting on the target CMD version without injecting raw input into `cmd /c`.

Never treat CMD's `@echo off` as an anti-injection measure: it only suppresses command echoing, leaving parsing unchanged.

## 51. Case Study: Untrusted CI Checkout Placed Ahead of Toolchain

**Context:** a CI job processing pull requests prepends the repository's `./scripts` to `PATH` and invokes `git`, `node`, or `validator` by bare name. A pull request contributor can add an executable file with the same name.

**Risk:** the process picks the executable using current lookup order. If the job holds secrets or publish rights, untrusted code can run in an overly powerful context, even if the command's args are properly quoted.

**Better design:**

1. Use prepared, trusted runner/image/toolchains.
2. Never prepend pull-request-writable directories to `PATH` in privileged steps.
3. Run pull-request code in an environment **with no release secrets** and least privilege.
4. If publishing is required, separate the trusted release stage and check artifacts/approvals per policy.
5. Verify tool paths and package origins, not merely version strings printed to stdout.

A repository script is **executable code**, not harmless data; locking `PATH` does not replace sandboxing and review when PR scripts themselves are executed.

## 52. Case Study: Symlink Swapped After Validation

**Context:** an app checks that `/srv/uploads/current` sits inside an allowed directory, then passes the path to a higher-privilege tool. Between those two steps, another process swaps the symlink target.

**Root cause:** **TOCTOU**. Calling `realpath` or `resolve` beforehand does not pin the filesystem object at the moment the child opens the file.

**Mitigations by required rigor:**

- Remove/restrict write access from untrusted actors on related directories and symlinks.
- Avoid giving the child higher privileges than needed.
- Use APIs opening relative to a directory handle, flags disabling symlink following, or file descriptors where supported by platform/tool.
- Move the file into a staging area with dedicated ownership and permissions before processing, via safe operations.
- Verify outputs/artifacts and handle errors if the file vanishes or changes contents.

No simple string comparison can replace filesystem permission controls when objects can be modified **concurrently**.

## 53. Case Study: Node `exec` Concatenating Query into Command

**Context:** a Node API takes a filename string and executes:

```javascript
const { exec } = require("node:child_process");

// DO NOT do this with untrusted input:
// exec("approved-tool --input " + userFilename, callback);
```

The bug is that `exec` takes a **command string run through a shell**; request data can be parsed as syntax. Prefer `execFile(file, args)` or `spawn(file, args, {shell:false})` for native executables.

For target files with spaces, always test `argv`. On Windows, if the tool exists only as `.cmd`, use a verified mechanism instead; do not blindly assume native executable rules apply to batch files.

## 54. Case Study: Right Tool, Right Arguments, Yet Secrets Leak Through Arguments

**Context:** automation calls the right executable path with intact `argv`, yet passes an API token as `--token=...`. A process monitor, CI debug log, or exception/reporting tool captures raw arguments.

**Analysis:** meeting the two main conditions of this lesson — right tool, right arguments — is still **not enough to protect secrets**.

**Proper design:**

1. Prefer the tool's official identity or secret-injection mechanism.
2. When supported, pass secrets over stdin/pipe/secret files with minimal permissions.
3. Grant credentials only to processes that truly need them.
4. Never log raw `argv`, environment, command lines, or request headers.
5. If a real token ever appeared in logs, trigger incident response and rotate/revoke per policy.

Never rely on output masking as the sole safeguard: URL-escaped variants, split chunks, or collectors outside the masker's scope can go unredacted.

## 55. Safe Program Invocation Contract: From Input to Outcome

An application-level API can be described as:

```text
run_approved_tool(
    tool_id: enum,
    options: validated fields,
    input_path: constrained path or open handle,
    cwd: approved directory,
    env: allowlisted mapping,
    stdin: explicit data / DEVNULL,
    timeout: bounded duration,
) -> {
    status,
    exit_code_if_exited,
    stdout_in_validated_format,
    stderr_summary_without_secrets,
    elapsed_ms,
}
```

Sequence:

```mermaid
flowchart TD
    A["Request/config"] --> B["Validate schema and permissions"]
    B --> C["Map tool_id → approved executable"]
    C --> D["Define minimal cwd/env"]
    D --> E["Build argv array field by field"]
    E --> F["Spawn without shell when possible"]
    F --> G["Read bounded stdout/stderr"]
    G --> H["Wait/timeout/cancel/cleanup"]
    H --> I["Classify outcome, validate output"]
```

**Never merge** `tool_id`, options, filename, environment, and output redirection into a single command string. If a pipeline is needed, coordinate processes through pipe APIs or a **controlled** script, never code generated from raw input.

## 56. Pre-Invocation Checklist for Calling Executables

1. **Purpose:** which program is permitted to run, and why?
2. **Tool identity:** trusted provenance path or bare name subject to `PATH`?
3. **Ownership:** who can modify the binary, parent directories, symlinks, and wrappers?
4. **Interpreter:** does the shebang/launcher look up another shell/runtime via `PATH`?
5. **Runtime:** is it running on Linux, macOS, Windows, WSL, or inside a container?
6. **Shell:** are `bash -c`, `sh -c`, `cmd /c`, PowerShell `-Command`, or `Invoke-Expression` used?
7. **`argv`:** are all arguments built as discrete elements or concatenated into a command string?
8. **Empty values:** could empty strings be dropped or merged unexpectedly?
9. **Whitespace:** are spaces, tabs, and newlines preserved as data?
10. **Special characters:** could quotes, `$`, `%`, `!`, `&`, `;`, `|`, or wildcards be re-parsed?
11. **Options:** does the tool honor `--`; how are paths starting with `-` handled?
12. **Allowlist:** can users choose out-of-scope flags/options or executables?
13. **File scope:** have base dir, path traversal, symlinks, Windows reparse points, and TOCTOU been addressed?
14. **CWD:** is the directory explicitly set and non-writable by untrusted actors?
15. **Environment:** are unnecessary secrets, `PATH`, or runtime/plugin variables inherited?
16. **Privilege:** does the child run with more privileges than necessary?
17. **Windows native:** have `CreateProcess`/native arg parsing, PowerShell version, and batch semantics been tested?
18. **Streams:** do stdin, stdout, and stderr have explicit contracts and byte caps?
19. **Status:** are spawn failure, nonzero exit, timeout, cancel, and cleanup failure distinguished?
20. **Logging:** are `argv`/env/secrets printed into CI, process monitors, or exceptions?
21. **Dependencies:** are executable version, wrappers, and package provenance managed?
22. **CI:** can untrusted PRs/checkouts affect `PATH` or access release credentials?
23. **Tests:** have `argv`-inspection tests run on the target OS/runtime with dummy data?
24. **Failure policy:** if a security invariant cannot be proven, does it fail closed instead of falling back to shell text?

Saying "I quoted everything enough" is not a security conclusion. **Verify with tests** that the exact intended process ran, received the exact `argv`, under the expected environment/privileges, and classified outcomes properly.

## 57. Test Matrix for `argv`, Executables, and Environment

A good test suite uses a **test child that only prints `argv` and exit code**, avoiding tools with side effects. The values below are dummy data:

| Dummy input | Property | Expected `argv` |
| --- | --- | --- |
| `normal.txt` | Ordinary name | One argument |
| `report final.txt` | Contains spaces | One argument |
| `semi;colon.txt` | Shell control character | One argument, no extra command run |
| `pipe\|name.txt` | Contains pipe character | One argument |
| `literal*.txt` | Contains wildcard | One argument, not globbed |
| `say"hi".txt` | Embedded quotes in data | Quote characters preserved |
| `$HOME` | Dollar sign | Kept literal if input is literal |
| `empty=""` | Empty string | Not turned into a missing argument |
| `-n` | Leading hyphen | Not misinterpreted by option parser |
| `--output=other.txt` | Option-like string | Does not grant out-of-policy output selection |
| `Tên tiếng Việt.txt` | Unicode | Exact characters and encoding preserved |
| Name with newline | Newline character | One argument or explicitly rejected by schema |
| Name with tab | Unusual whitespace | One argument or rejected per policy |
| Symlink path pointing out of scope | Redirected file location | Rejected/checked per filesystem policy |
| Same-named executable earlier in `PATH` | PATH hijacking | Never runs non-allowlisted tool |
| Executable swapped after check | TOCTOU | Never treated as guaranteed by string checks |
| `APP_MODE=test` | Permitted environment | Only selected fields passed |
| Fake token in environment | Secret propagation | Child does not receive it if unneeded |

**Test across real combinations**: POSIX `sh`, Bash, PowerShell 5.1/7+, CMD/batch, Python/Node runtimes, and target CI systems. A test passing only on Linux proves nothing about Windows native argument splitting.

Simple Python child-inspection example:

```python
import json
import sys

# Save as a test program or run with -c via an argv list.
# Never use with arguments containing real secrets.
print(json.dumps(sys.argv[1:], ensure_ascii=False))
```

**Never run child-inspection output in production with secrets**. Tests compare **argument count, order, and content** using dummy data; avoid printing raw filenames holding personal data.

## 58. Hands-On Exercises

Exercises use **harmless executables, dummy files, and test environments you own**. For syntax involving `eval`, `Invoke-Expression`, `cmd /c`, or unsafe command strings, **analyze risk on paper only**—do not execute untrusted input. Never test PATH hijacking by placing fake executables into system directories or CI environments holding secrets.

**Exercise 1 — Decomposing an invocation.** What components make up an external tool call: executable, `argv`, `env`, `cwd`, stdin, stdout, stderr, and exit status? Why shouldn't all of them be merged into one string?

**Exercise 2 — `argv` boundaries.** Contrast three arguments `--input`, `report final.txt`, `--mode` against four arguments when the filename splits on whitespace. Which accurately represents the data?

**Exercise 3 — Two injection classes.** Explain the difference between shell injection and argument/option injection. Give an example filename containing `;` and one starting with `--output=`.

**Exercise 4 — Bash quoting.** Use `printf '<%s>\n' "$name"` with `name='a b; c.txt'`. Why can omitting quotes change the argument count?

**Exercise 5 — Bash arrays.** Build `args=(--input "$input" --mode summary)` using dummy data. Print each element with `"${args[@]}"` and explain why `"${args[*]}"` differs.

**Exercise 6 — Positional parameters.** Write a function taking four arguments, including an empty string. Verify `"$@"` keeps four elements while `"$*"` can merge them.

**Exercise 7 — Empty values.** A CLI treats `--prefix ""` differently from `--prefix` with no value. Design a schema for both cases and verify child `argv`.

**Exercise 8 — Quotes inside data.** Pass the filename `She said "hello".txt` as one proper Bash argument without introducing an `eval` pass.

**Exercise 9 — Wildcards.** Explain why `*.txt` can expand to multiple filenames when unquoted in a shell, yet stays literal when passed as one `argv` element.

**Exercise 10 — POSIX `sh`.** Use `set --` and `"$@"` to construct options without Bash arrays. Identify the risk of overwriting existing positional parameters.

**Exercise 11 — `eval`.** Analyze why `eval "$command"` on a string with user input crosses the data/code boundary. Rewrite it with a Bash array or POSIX positional args without running the counterexample.

**Exercise 12 — Option injection.** A file named `-n` is passed to `cat`. Fix using `--` or `./-n` in a supporting environment, and explain the limits of each choice.

**Exercise 13 — Flag allowlists.** From JSON request `{"format":"png","quality":50}`, map to `argv` with enum/range checks; disallow any `extra_args` field from clients.

**Exercise 14 — Path traversal.** A path contains `..` or a symlink pointing outside the upload area. Why is a string-prefix check insufficient? Describe directory-handle-based opening where OS/APIs allow.

**Exercise 15 — PATH lookup.** Run `type -a` and `command -v` in Bash in a test environment to observe multiple executables with the same name. Why can an unqualified command pick a different binary when `PATH` changes?

**Exercise 16 — PATH hijacking.** A CI step prepends a pull-request directory to `PATH` before publishing a release. Identify the trust boundary and propose runner isolation/tool allowlisting.

**Exercise 17 — Absolute executable path.** When does an absolute path prevent ambiguous lookups? Why must you still check write permissions, symlinks, wrappers, and package provenance?

**Exercise 18 — TOCTOU.** Describe a race where a symlink target changes after `realpath` yet before the program opens the file. Name at least two mitigations beyond string checks.

**Exercise 19 — Shebangs.** Contrast `#!/usr/bin/env python3` and `#!/usr/bin/python3` in terms of interpreter lookup. When does `env` improve portability yet introduce a dependency on `PATH`?

**Exercise 20 — Wrapper arguments.** One wrapper uses `tool $*`, another uses `tool "$@"`. Given two arguments `a b` and an empty string, explain which preserves boundaries.

**Exercise 21 — Python `subprocess`.** Test `subprocess.run([sys.executable, "-c", ... , *values], shell=False)` with dummy data. Verify the child receives the exact order, quotes, wildcards, and empty strings.

**Exercise 22 — Python `shlex`.** Analyze when `shlex.split` is helpful and why it does not validate executables, option allowlists, or CMD/PowerShell semantics.

**Exercise 23 — Python `env`/`cwd`.** Pass a trusted `cwd`, minimal `env`, and `stdin=DEVNULL`. Why is concatenating `cd ... && export ...` into a shell string less safe?

**Exercise 24 — `argv[0]`.** Explain why the executed file and the `argv[0]` string it observes can differ on POSIX. When should `Popen(..., executable=...)` be avoided?

**Exercise 25 — Windows `CreateProcess`.** Contrast `lpApplicationName` and `lpCommandLine`. Why doesn't a single DIY quoting function guarantee every native executable sees the same `argv`?

**Exercise 26 — PowerShell call operator.** Compare `& $exe @argsList`, `& $commandString`, and `Invoke-Expression $commandString`. Which keeps executable and data separate?

**Exercise 27 — PowerShell versions.** Design an `argv` test covering `a b`, empty strings, and embedded quotes on Windows PowerShell 5.1 and PowerShell 7.3+. Why can native invocation differ between those versions?

**Exercise 28 — `Start-Process`.** Explain the risk when `Start-Process -ArgumentList` accepts an array yet still joins a command line. On which .NET runtimes can `ProcessStartInfo.ArgumentList` be used?

**Exercise 29 — CMD metacharacters.** For a dummy filename containing `!`, `%`, `&`, `^`, describe why nested `cmd.exe /c` and delayed expansion complicate testing, without running untrusted statements.

**Exercise 30 — Batch invocation.** A Windows tool ships only as `tool.cmd`. Why doesn't `shell=False` in a caller guarantee the OS skips the command interpreter? How can risk be reduced?

**Exercise 31 — Node.js.** Use `spawn(process.execPath, args, {shell:false})` with a child printing JSON of dummy arguments. Compare `exec`, `execFile`, and `spawn` across the shell boundary.

**Exercise 32 — WSL and `PATH`.** Distinguish a Windows `python.exe` invoked from WSL from Linux `python3`. Why doesn't matching basename guarantee the right OS/process environment?

**Exercise 33 — Secrets.** A tool takes a token via `--token` and a wrapper prints raw `argv` into CI logs. Propose safer credential channels and the response procedure if a real token leaked.

**Exercise 34 — Negative tests.** Build a matrix with filenames containing spaces, newlines, leading `-`, wildcards, quotes, Unicode, and empty strings; add a same-named executable in an untrusted `PATH` entry. Which cases must fail closed?

**Exercise 35 — Capstone design.** Design `run_approved_tool(tool_id, options, input_file)` incorporating a tool allowlist, source provenance, path policy, `argv` array, env allowlist, explicit `cwd`, timeout, stream limits, and structured results. Check Bash/POSIX sh, PowerShell 5.1/7+, CMD/native Windows, Python/Node, and CI/WSL as applicable. Write tests proving **right binary, exact argument count/order, no shell injection, no option injection, no secret exposure**, and zero side effects on real data.

## 59. Key Takeaways

- **Two security questions must be answered independently:** which executable actually runs, and which exact arguments does the program receive?
- **Command strings are code for a shell to parse**, whereas argument lists hold discrete data elements. Never concatenate untrusted input into `sh -c`, `bash -c`, `cmd /c`, `Invoke-Expression`, or `exec(commandString)`.
- **Bash `"$@"` and `"${array[@]}"` preserve boundaries**, whereas `"$*"`, unquoted expansions, and command substitutions can merge or split data improperly.
- **POSIX `sh` has `"$@"` and `set --`**, not Bash arrays. Match your shebang to actual syntax.
- **Quotes are syntax at the shell layer where they are written**, not magic characters re-interpreted from argument text by every executable.
- **There is no single quoting style for Bash, PowerShell, CMD, and every native Windows executable.** Windows `CreateProcess` and runtimes have semantics distinct from POSIX exec `argv`.
- **`subprocess.run([...], shell=False)` and `spawn(file, args, {shell:false})` mitigate shell injection**, yet do not prevent option injection, PATH hijacking, file traversal, or poisoned environments.
- **PowerShell `& $exe @args` differs from `Invoke-Expression`**, and `Start-Process -ArgumentList` should not be assumed to be an absolute `argv` array; verify PowerShell/.NET versions.
- **Windows `.bat`/`.cmd` files use the CMD interpreter**, requiring metacharacter/delayed-expansion testing; prefer native executables or direct APIs for external input.
- **Filenames starting with `-` can be parsed as options**. Use `--` when supported and properly placed, or appropriate pathnames/APIs; validate option semantics.
- **`PATH`, CWD, aliases/functions, symlinks, wrappers, and shebangs can alter the target executable**. Absolute paths help, yet are trustworthy only when the file and entire deployment chain are protected.
- **`command -v`, `which`, `realpath`, and `hash` are point-in-time observations**, neither preventing TOCTOU nor replacing write-access controls.
- **Input file paths and executable paths follow separate policies**: files may come from users within permitted scope, while executed programs must come from trusted allowlists.
- **Environment and working directory are part of the security perimeter**. Restrict secrets, `PATH`, and unneeded runtime/plugin variables; apply least privilege.
- **Keeping `argv` intact does not make logging `argv` safe**: passwords and tokens can leak through process inspection and CI; use appropriate secret channels.
- **Measure with child `argv`-inspection and test on the target OS/runtime**, using diverse dummy inputs to verify count, order, bytes/Unicode, exit status, and actual executable.

**Keeping arguments intact and explicitly identifying the target program** is the foundation of testable, defensible automation. When you **never turn data into shell code**, **never delegate executable choice to untrusted `PATH` or input**, and **verify the target program's contract**, external tool calls become far more predictable across Bash, PowerShell, CMD, Windows, Linux, WSL, and CI.

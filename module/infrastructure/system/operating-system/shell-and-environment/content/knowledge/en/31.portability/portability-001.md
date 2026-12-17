# Choosing a POSIX contract or specifying a concrete shell

> **Chapter:** Portability  
> **Module:** OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT — mastering the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practicing scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, testable automation.

## 1. Learning objectives

After this lesson, you can:

1. Explain what a script's **execution contract** is and why "works on my machine" is not portability.
2. Decide when to choose **POSIX `sh`** to minimize dependencies, and when to require **Bash**, another Unix shell, or **PowerShell**.
3. Distinguish between the **POSIX Shell Command Language standard**, the `sh` executable name, actual implementations, and their versions.
4. Write shebangs and choose appropriate launchers; understand the differences between `./script.sh`, `sh script.sh`, `bash script.sh`, and `pwsh -File script.ps1`.
5. Recognize Bash extensions such as `[[ ... ]]`, `(( ... ))`, `declare -a`, `source`, `<<<`, `<(...)`, and `pipefail` to avoid confusing them with POSIX.
6. Use POSIX constructs such as `case`, `test`/`[`, `printf`, `. file`, `read -r`, and `"$@"` properly.
7. Distinguish **shell language portability** from **utility portability**: the same `/bin/sh` script can still depend on GNU-only flags of `sed`, `find`, `xargs`, or `date`.
8. Account for working directory, PATH, locale, newlines, file encoding, executable permissions, and launcher environments in CI/containers/services.
9. Build an appropriate **test matrix** to verify the chosen contract instead of testing only in interactive Bash.
10. Write explicit dependency commitments in documentation and make deliberate choices between **keeping POSIX**, **upgrading to Bash**, or **writing a separate PowerShell script**.

**Scope:** "POSIX" in this lesson refers to the standard requirements for the **shell and related utilities**, without claiming that every Unix or every Windows system installs the same implementation. "Bash script" means deliberately **requiring Bash** along with the needed versions/features. PowerShell is a separate scripting environment with an object pipeline, not an implementation of POSIX `sh`.

## 2. Portability is a contract, not an absolute adjective

A script might run on:

- A Linux machine using `bash` as the interactive shell.
- Debian/Ubuntu where `/bin/sh` typically points to `dash`.
- An Alpine container whose `/bin/sh` is provided by BusyBox `ash`.
- macOS with `/bin/sh` and a `bash` version different from your Linux machine's.
- A Windows host running PowerShell 7 or Windows PowerShell 5.1.

You cannot infer that the **same script file** will have the same semantics in all of those environments simply because its extension is `.sh` or because the author ran it successfully once.

### 2.1. Five contract layers to distinguish

| Layer | Question to answer | Examples |
|---|---|---|
| **Shell language** | Which parser and builtins understand the script? | POSIX `sh`, Bash, zsh, PowerShell. |
| **Launcher** | What actually selects the interpreter? | Shebang, `sh file`, cron, Docker `SHELL`, CI runner. |
| **External utilities** | Which commands/flags exist? | POSIX `grep` vs GNU `grep -P`. |
| **Execution environment** | PATH, locale, cwd, permissions, encoding, filesystem? | `LC_ALL=C`, Windows CRLF, missing `awk`. |
| **Invoked applications** | Are CLIs, APIs, and protocols identical? | `curl` version, Java/Python executable, cloud CLI. |

A script with POSIX syntax that requires `find -maxdepth`, `sed -i`, or `date -d` is not necessarily "POSIX portable": those utilities have extensions that vary across systems.

### 2.2. Three-choice decision model

~~~text
                    Where do you want the script to run?
                               |
                  +------------+-------------+
                  |                          |
           Multiple Unix-like          Only hosts with a
                  |                    predefined runtime
                  v                          |
        Need Bash-only features?             v
            /          \              Choose a specific runtime
           No          Yes            and pin its version
           |            |             (Bash/pwsh/...)
           v            v
      POSIX sh      Specify Bash
      + POSIX       + version
      utilities     + feature tests
~~~

When native Windows and PowerShell pipelines are needed, the appropriate approach is usually to **write a PowerShell script with an explicit version requirement**; directly translating Bash syntax into PowerShell is not "running a POSIX script on Windows."

### 2.3. Decision principles

Choose POSIX `sh` when the script primarily acts as **glue**: invoking commands, passing parameters, checking files, building text pipelines, performing basic string handling, needing to run across different Unix systems, and not requiring Bash extensions.

Choose Bash when the script genuinely needs **indexed/associative arrays**, `[[ ... ]]`, `=~`, `readarray`, process substitution, `pipefail`, or a specific Bash API — and you **control Bash installation**.

Choose PowerShell when the execution target is **Windows/PowerShell automation**, requiring .NET APIs, object pipelines, CIM/registry/providers, or workflows designed for `pwsh`. If cross-platform execution via PowerShell 7 is desired, explicitly document the **PowerShell 7+ requirement** and test on the intended OSes.

## 3. What does POSIX sh actually guarantee?

### 3.1. Standard vs. implementation

The **POSIX Shell Command Language** specifies many syntax elements, expansions, redirections, builtins, and shell behaviors. POSIX does not require every implementation to include Bash-like extra features, nor does it standardize every operating system detail outside the shell.

Implementations that may be invoked as `sh`:

| Shell | Relationship to POSIX | Notes |
|---|---|---|
| `dash` | Small design focused on running POSIX shell scripts | Does not support arrays, `[[`, and many Bashisms. |
| BusyBox `ash` | Small shell for minimal systems | Feature set depends on BusyBox version/build. |
| `bash` | Can execute POSIX syntax along with many extensions | When invoked as `sh`, certain startup modes differ; still must not be used to justify Bashisms. |
| `ksh` and variants | Supports most of POSIX along with its own extensions | Do not assume all Bash extensions work. |
| `zsh` | Feature-rich shell with many optional modes | Bash grammar/expansions are not directly equivalent. |
| PowerShell | Not a POSIX shell | Uses its own parser, cmdlets, pipeline objects, and variable syntax. |

**Do not test POSIX compatibility by only running `bash script.sh`.** Bash accepts many non-POSIX constructs, making tests prone to false positives.

### 3.2. POSIX is a contract of the code, not the filename

~~~sh
#!/bin/sh
printf '%s\n' 'hello'
~~~

This snippet uses syntax commonly supported in POSIX sh. But simply adding:

~~~bash
#!/bin/sh
values=(one two three)   # Bash array syntax: not part of POSIX sh.
printf '%s\n' "${values[0]}"
~~~

makes the file self-contradictory: the shebang declares POSIX-style `sh`, while the script requires Bash arrays. Some machines still run it if `/bin/sh` is Bash, but running through `dash` will fail.

### 3.3. The standard does not guarantee all utilities are installed

Even if `printf`, `test`, and `case` are written strictly in POSIX, the script can still fail because the host lacks `curl`, `git`, or `python3`. Tools outside the POSIX shell contract must be **listed as separate dependencies**, with a minimum version or capability test.

### 3.4. "Portable" must have a declared platform set

A good README states:

~~~text
Interpreter: POSIX-compatible /bin/sh
External tools: POSIX awk, sed, grep, sort, printf
Data: UTF-8 input; filenames without newline for this particular workflow
Validated hosts: selected Linux distro images + macOS version in CI
No GNU-only utility flags
~~~

This is far better than an unverifiable statement like "portable on any machine with a terminal."

## 4. Who actually chooses the shell? Shebang and invocation

### 4.1. Shebang is a file execution convention on supporting systems

On many Unix-like systems, the first two bytes `#!` tell the OS which interpreter to use when **executing the file as a program**:

~~~sh
#!/bin/sh
printf '%s\n' 'POSIX script'
~~~

Or selecting Bash:

~~~bash
#!/usr/bin/env bash
printf '%s\n' 'Bash script'
~~~

The `#!` mechanism is widely supported on Unix-like systems, but details of **shebang parsing/interpreter paths** are not fully specified by the POSIX Shell Command Language. Avoid shebangs with multiple arguments while expecting every OS to handle them identically.

### 4.2. Four ways to invoke a script are not identical

| Invocation | Who interprets the script? | Consequence |
|---|---|---|
| `./task.sh` | OS launcher via shebang if executable and supported by the system | Respects the interpreter path in the shebang. |
| `sh task.sh` | The `sh` executable specified by the caller | Shebang does not select the parser; Bashisms may break. |
| `bash task.sh` | The Bash specified by the caller | Can run Bashisms even if the shebang says `#!/bin/sh`. |
| `. ./task.sh` | Sourced in the current shell | Can modify variables and the caller's current directory. |

A file with `#!/usr/bin/env bash` can still fail if invoked via `sh task.sh`. **The caller decides** if it explicitly specifies an interpreter.

### 4.3. File extension does not select the parser

`.sh` is a filename convention, not a mandatory parser binding. An extensionless file `task` can still have a shebang. On Windows, `.ps1` belongs to PowerShell and is not interpreted as POSIX sh.

### 4.4. /bin/sh vs. /usr/bin/env bash

`#!/bin/sh` targets a POSIX-like shell at the traditional path on many Unix systems. It does not imply native Windows has `/bin/sh`.

`#!/usr/bin/env bash` asks `env` to locate Bash via `PATH`, which is useful when Bash is installed in varying locations. In return, it depends on `/usr/bin/env`, `PATH`, an executable named Bash, and the **actual version found**. If deployment controls `/bin/bash`, you can use an absolute interpreter path and document it.

### 4.5. Execute permissions and invoking via an interpreter

`./task.sh` on Unix normally requires executable permission; `sh task.sh` only needs the interpreter to read the file, so it does not necessarily require the executable bit. Only `chmod +x` the specific files permitted to be modified—never run it in bulk across a workspace.

### 4.6. CRLF, BOM, and shebang

A shebang with CRLF can cause the loader to look for an interpreter with a carriage return character in its path; a UTF-8 BOM before `#!` can prevent shebang recognition. When seeing `bad interpreter`, inspect raw bytes with `od -An -tx1`, then convert line endings to LF/UTF-8 without BOM only on files you are authorized to modify, if the toolchain requires it.

### 4.7. CI, Docker, and cron can ignore shebangs

A CI runner may wrap scripts in Bash/sh/PowerShell; Docker shell form `RUN command` / `CMD command` uses the image/configured default shell, whereas exec form invokes the executable directly. Cron may select a shell based on configuration and `SHELL=...`. Inspect the **actual launcher** rather than just reading the shebang.

## 5. Recommended POSIX sh syntax subset

### 5.1. Variable assignment, quoting, and printf

~~~sh
#!/bin/sh
name='Minh An'
printf 'Xin chao %s\n' "$name"
~~~

Variable assignments have no spaces around `=`. Quote expansions that may contain whitespace, globs, or empty strings. `printf` is preferable to `echo` when input may contain `-n` or backslashes, or when output must be predictable.

### 5.2. if/test/case

~~~sh
if [ -f "$path" ]; then
    printf '%s\n' 'regular file'
elif [ -d "$path" ]; then
    printf '%s\n' 'directory'
else
    printf '%s\n' 'other or missing'
fi

case "$mode" in
    dev|test|prod) : ;;
    *) printf '%s\n' 'invalid mode' >&2; exit 2 ;;
esac
~~~

`[ ... ]` is a form of `test` with its own argument parsing; spaces are required between `[`, operands, and `]`. `case` supports shell-pattern matching without needing `[[...]]`.

### 5.3. for/while and arithmetic expansion

~~~sh
for item in first second third; do
    printf 'item=%s\n' "$item"
done

count=0
while [ "$count" -lt 3 ]; do
    printf 'count=%s\n' "$count"
    count=$((count + 1))
done
~~~

`$((...))` is **POSIX arithmetic expansion**. Do not confuse it with the Bash arithmetic **command** `((...))` used as a standalone command.

### 5.4. Functions and scope

~~~sh
print_stage() {
    stage=$1
    printf 'stage=%s\n' "$stage"
}
print_stage 'test'
~~~

In this example, `stage` is an ordinary shell variable and can affect a variable of the same name outside the function. POSIX **does not guarantee the `local` keyword**. When assignment/cwd isolation is needed, consider a function whose body is a subshell:

~~~sh
show_stage() (
    stage=$1
    printf 'stage=%s\n' "$stage"
)
~~~

A subshell does not propagate changes back to the caller; evaluate the overhead and how exit statuses are handled.

### 5.5. Sourcing files with the dot command

~~~sh
. ./trusted-config.sh
~~~

POSIX has the special builtin `.`. Bash also has `source`, but `source` **is not part of POSIX sh**. Only dot-source trusted files because this operation **executes shell code in the current process**, rather than harmlessly parsing config data.

### 5.6. Forwarding positional parameters intact

~~~sh
for arg do
    printf 'arg=<%s>\n' "$arg"
done

some_tool "$@"
~~~

The form `for arg do ... done` iterates over positional parameters. `"$@"` preserves each individual argument, including spaces/empty strings; whereas `$*` and unquoted `$` expansions are prone to word splitting or pathname expansion. `some_tool` in the snippet above is only for syntax illustration; the executable must exist before running.

### 5.7. Standard redirections

~~~sh
printf '%s\n' 'message' >&2
# Syntax example, do not run on files containing important data:
# some_command >stdout.log 2>stderr.log
~~~

POSIX supports `>`, `>>`, `<`, `2>`, `2>&1`, and here-documents. Redirection order is significant. Do not assume every shell supports `&>` (a Bash extension).

## 6. When choosing Bash: more capability requires explicit dependencies

### 6.1. Bash extensions easily used accidentally in POSIX scripts

| Bash feature | Bash example | POSIX alternative or approach |
|---|---|---|
| Conditional `[[ ... ]]` | `[[ $x == a* ]]` | `case "$x" in a*) ... ;; esac`. |
| Regex `=~` | `[[ $x =~ ^[a-z]+$ ]]` | Use `case` for simple patterns; a documented regex tool if complex. |
| Indexed arrays | `a=(one two)` and `${a[0]}` | Positional parameters `set --` if only one list is needed; or another data structure. |
| Associative arrays | `declare -A map` | Text/map utility or explicitly target Bash 4+. |
| Arithmetic command | `(( count++ ))` | `count=$((count + 1))`. |
| Here-string | `cmd <<< "$data"` | `printf '%s\n' "$data" | cmd`, checking newline/protocol semantics. |
| Process substitution | `diff <(cmd1) <(cmd2)` | Controlled temporary files or a different pipeline design. |
| Source alias | `source ./config.sh` | `. ./config.sh`. |
| Local variables | `local x=1` | Not guaranteed by POSIX; isolate with subshells/redesign. |
| Read arrays | `mapfile -t rows` | POSIX `while IFS= read -r line` streaming. |
| Pipefail | `set -o pipefail` | Not mandated by POSIX; split steps/capture statuses or target Bash. |
| Extended globs | `shopt -s extglob` | Not POSIX standard; rewrite patterns/logic. |
| Bash-specific substitution | `${str//old/new}` | POSIX has `${var#pattern}`, `${var%pattern}`, `${var:-default}`, but not global replacement with this syntax. |

**Note:** The same `[[` token may be supported by ksh/zsh in their own ways, but that **does not make it POSIX** or prove that every shell produces the same result.

### 6.2. Checking Bash version with an explicit contract

If an application genuinely needs associative arrays:

~~~bash
#!/usr/bin/env bash
if (( BASH_VERSINFO[0] < 4 )); then
    printf 'Bash 4+ required\n' >&2
    exit 2
fi

declare -A colors=([ok]=green [bad]=red)
printf '%s\n' "${colors[ok]}"
~~~

This snippet is **intentionally not POSIX-portable**. It is portable **within hosts that have Bash 4+ and the required features**. Do not assume macOS has Bash 4+ by default or that every container installs Bash; verify the real deployment.

### 6.3. Using Bash still requires pinning other tools

Choosing `#!/usr/bin/env bash` does not make `sed -i`, `date -d`, or GNU `find -printf` magically appear on macOS/BSD. The **Bash parser** contract and the **external utilities** contract are two separate layers.

### 6.4. Bash invoked as sh does not make a script POSIX

Bash has POSIX-compatibility modes when invoked as `sh` or with POSIX mode enabled, yet still has extensions and behaviors that do not form a universal portable contract. Running a script with Bash in POSIX mode is only **one test**, not a replacement for testing under dash/ash and reviewing the POSIX spec.

### 6.5. Do not rely on ungrounded shell detection

Do not rely on `$SHELL` to determine the current syntax: this variable usually describes the **configured login shell**, not necessarily the interpreter executing the script. Bash has `BASH_VERSION` and `BASH_VERSINFO`, but they are **Bash-specific variables**, so only access them in scripts that already require Bash, or use feature detection with extreme caution.

## 7. Quoting and expansions: portability bugs often hide in data

### 7.1. Word splitting and glob expansion

~~~sh
#!/bin/sh
name='Bao cao 2026.txt'
printf 'name=<%s>\n' "$name"
# Calling a real tool requires quoting:
# some_tool -- "$name"
~~~

`"$name"` represents a single argument. Unquoted `$name` can split into multiple words according to `IFS` followed by pathname expansion; the bug might not surface on sample inputs without spaces.

### 7.2. Preserving positional arguments with "$@"

~~~sh
#!/bin/sh
printf 'argc=%s\n' "$#"
for arg do
    printf 'argument=[%s]\n' "$arg"
done
~~~

Use `"$@"` when forwarding argv: `target "$@"`. Using `"$*"` merges all arguments into a single string (joined by `IFS`), so it cannot be treated as equivalent when there are multiple arguments or empty strings.

### 7.3. POSIX parameter expansion

~~~sh
mode='test'
printf 'mode=%s\n' "${mode:-dev}"
printf 'length=%s\n' "${#mode}"
file='/tmp/report.log'
printf 'basename=%s\n' "${file##*/}"
printf 'extension=%s\n' "${file##*.}"
~~~

`${var:-word}`, `${var:=word}`, `${var:+word}`, `${var:?message}`, `${var#pattern}`, `${var##pattern}`, `${var%pattern}`, and `${var%%pattern}` are part of POSIX. However, how `${#var}` is computed depends on locale and how the shell handles characters—it is not necessarily the UTF-8 byte count.

### 7.4. Using command substitution within its limits

~~~sh
value=$(printf '%s\n' 'hello')
printf 'value=%s\n' "$value"
~~~

`$(...)` is POSIX; the older backtick syntax is harder to quote/nest and should be avoided. Command substitution strips **trailing newlines** from output; shell variables are not reliable containers for binary/NUL data. If you need byte-exact streaming, use an appropriate pipe/file/process API rather than storing binary data in a shell variable.

### 7.5. Here-documents with quoted delimiters

~~~sh
name='Lan'
cat <<'END_TEXT'
Variable name stays literal: $name
END_TEXT
~~~

If the delimiter is quoted, the body does not undergo parameter/command/arithmetic expansion per the corresponding rules; when unquoted, expansions can run. Never write a here-doc containing untrusted strings and carelessly omit quotes on the delimiter.

### 7.6. Paths with leading dashes and "--"

~~~sh
# Filenames starting with '-' must be treated as data, not options:
# tool -- "$filename"
~~~

`--` is common and supported by many utilities as the end-of-options marker, but **not every command/implementation accepts it**. In POSIX shells, a reliable approach for relative filenames starting with `-` is often using a `./-name` path form or supplying a full path; check the specific command.

## 8. Variables, scope, and process environment

### 8.1. Shell variables vs. exported environment

~~~sh
(
    DEMO_PORTABILITY_VAR='from-shell'
    /bin/sh -c 'printf "child-before=<%s>\n" "${DEMO_PORTABILITY_VAR-unset}"'
    export DEMO_PORTABILITY_VAR
    /bin/sh -c 'printf "child-after=<%s>\n" "${DEMO_PORTABILITY_VAR-unset}"'
)
~~~

If the variable name is not already set/exported outside the lab, the child before `export` sees it as missing, and after `export` sees the value. Changes inside the subshell do not automatically propagate back to the parent shell.

### 8.2. local is not POSIX-portable

In Bash:
~~~bash
show() {
    local scratch=one
    printf '%s\n' "$scratch"
}
~~~

However, POSIX does not require the `local` keyword. If per-function local variables are mandatory, **choose Bash and document the requirement**; do not merely change the shebang to `#!/bin/sh` and hope the implementation supports it.

### 8.3. Subshells to isolate cwd/environment changes

~~~sh
(
    cd /tmp || exit 1
    printf 'subshell-cwd=%s\n' "$(pwd)"
)
printf 'parent-cwd=%s\n' "$(pwd)"
~~~

This is an example of reading/changing directories inside a subshell without creating or deleting files. In environments lacking `/tmp`, substitute an existing demo directory. The parent's cwd is not altered by `cd` inside the subshell.

### 8.4. unset, readonly, export

`export`, `readonly`, and `unset` are POSIX shell builtins. However, `readonly` prevents a variable from being modified or unset in the shell; do not use it for demonstrations on critical system variables like `PATH` or `HOME` in a live session. To test it, use a separate child/subshell.

### 8.5. PATH and shell startup differ across contexts

`PATH` governs external command lookup according to the **target process's** environment. Interactive profiles may define aliases/functions, while CI, cron, or services may not read those files. `BASH_ENV` can affect non-interactive Bash; another POSIX shell has different startup rules. Never "fix" a portable script by sourcing an entire user profile.

## 9. Conditionals and comparisons: [ ] vs. [[ ]]

### 9.1. test/[ in POSIX, [[ in Bash/ksh/zsh

~~~sh
#!/bin/sh
if [ "$mode" = "prod" ]; then
    printf '%s\n' 'production mode'
fi
~~~

This is POSIX syntax; `=` is string comparison with `test`. The form:
~~~bash
if [[ $mode == prod ]]; then
    printf '%s\n' 'production mode'
fi
~~~
is Bash/ksh-style, **not part of the POSIX sh contract**. Inside `[[...]]`, Bash has different parsing, quoting, and pattern matching rules than `[... ]`; changing the brackets does not necessarily preserve semantics.

### 9.2. Avoid complex compound test expressions with -a/-o

~~~sh
# Avoid relying on hard-to-read precedence:
# [ "$a" = x -a "$b" = y ]
# Use separate tests:
if [ "$a" = x ] && [ "$b" = y ]; then
    printf 'both matched\n'
fi
~~~

POSIX recommends the explicit form using `&&`, `||`, and separate `test` invocations when needed to avoid ambiguity in argument counts and operators. Quote variables to reduce errors when values are empty or look like operators.

### 9.3. Pattern matching with case is not regex

~~~sh
case "$file" in
    *.txt) printf 'text file\n' ;;
    *.csv) printf 'csv file\n' ;;
    *) printf 'other file\n' ;;
esac
~~~

`case` uses **shell patterns**, not regular expressions. `*` matches any sequence of characters, but `+` and `?` in regex do not mean the exact same thing everywhere. If complex regex is required, declare a `grep`/`awk` dependency and verify regex engine compatibility.

### 9.4. Integer comparisons

~~~sh
n=12
if [ "$n" -ge 10 ]; then
    printf 'at least ten\n'
fi
~~~

Ensure the input is actually a valid integer. If `n=abc`, the result may be a `test` error (nonzero exit) rather than a business-logic false. Validate before numeric comparison and distinguish **invalid input** from a normal unmet condition.

## 10. File-reading loops: IFS, read -r, and pipeline subshells

### 10.1. Never write for item in $(cat file)

~~~sh
# DANGEROUS pattern when data has whitespace/globs:
# for item in $(cat input.txt); do ...; done
~~~

Command substitution strips trailing newlines, and then word splitting and pathname expansion can corrupt the input. The shell is unsuitable for holding binary/NUL data; when line-by-line file processing is needed, prefer controlled `read` or dedicated utilities.

### 10.2. POSIX pattern for reading line by line

~~~sh
#!/bin/sh
# This example only reads the input file you specify; it creates no output file.
input_file=$1
while IFS= read -r line || [ -n "$line" ]; do
    printf 'line=<%s>\n' "$line"
done < "$input_file"
~~~

`IFS=` prevents `read` from trimming leading/trailing IFS whitespace; `-r` preserves backslashes literally; the `|| [ -n "$line" ]` branch handles a final line not terminated by a newline. Choose an appropriate encoding and do not use this script for binary data or files containing NUL bytes.

### 10.3. Pipelines create subshells that can lose variables

~~~sh
count=0
printf '%s\n' a b | while IFS= read -r item; do
    count=$((count + 1))
done
printf 'count=%s\n' "$count"
~~~

Under POSIX, commands in a multi-command pipeline execute in a subshell environment; some extended implementations may run the last element in the current shell. **Do not rely on `count` being updated in the parent shell**; results can vary across shells/modes.

If `count` is needed outside the loop, read via file redirection, or design the loop to print the result to stdout:
~~~sh
# POSIX with a given input file:
count=0
while IFS= read -r item || [ -n "$item" ]; do
    count=$((count + 1))
done < "$input_file"
printf 'count=%s\n' "$count"
~~~

Note: `input_file` must be a valid, controlled path; do not use `<` redirection on important files if commands inside the loop have unauthorized side effects.

### 10.4. Distinguish while-read from readarray

`readarray`/`mapfile` are Bash builtins; when a large list must be kept in RAM, you can deliberately choose Bash, whereas POSIX sh is usually better suited for **streaming** line processing without arrays.

### 10.5. NUL-separated filenames are not universally POSIX sh portable

Unix filenames can contain newlines, and arbitrary filenames cannot be safely parsed as text lines. Many GNU/BSD systems have `find -print0` and `xargs -0`, but this pair of options is not in every baseline POSIX edition. POSIX shell variables cannot store NUL; if you need to handle **all possible filenames**, choose a tool/language/feature set documented and tested specifically on the target systems.

## 11. Pipelines, redirections, and exit statuses

### 11.1. POSIX pipeline status is normally the last element

~~~sh
# Any shell example:
false | true
printf 'pipeline-exit=%s\n' "$?"
~~~

Under POSIX, without `!` negation, a pipeline's exit status corresponds to the **last command**. Since `true` is the last command, the printed value is normally `0` even though `false` failed.

### 11.2. pipefail is an extension that must be specified

Bash supports:
~~~bash
set -o pipefail
false | true
printf 'pipeline-exit=%s\n' "$?"
~~~

With Bash `pipefail` enabled, pipeline status reflects the rightmost failing command or 0 if all succeed. **Do not put `set -o pipefail` in a script declaring POSIX sh** if you require compatibility with older POSIX shells; the shell may report an invalid option and abort. Some other shells support a similar extension, but it is not a portable guarantee across implementations/versions.

### 11.3. If per-step status is needed, separate the steps

~~~sh
#!/bin/sh
if ! first_step >first_output.txt; then
    printf 'first_step failed\n' >&2
    exit 1
fi

if ! second_step <first_output.txt; then
    printf 'second_step failed\n' >&2
    exit 1
fi
~~~

This is a **logic example**—do not run it as-is because it creates `first_output.txt`; in real programs use a unique temporary path with cleanup and overwrite management. Separating steps lets you check each status, but changes streaming characteristics and may increase disk usage; if high-performance pipelines and strict failure semantics are required, **explicitly choose Bash**.

### 11.4. Piped stdout and stderr do not automatically merge

~~~sh
# Redirection order differs:
# command >out.log 2>&1  # both stdout and stderr go to out.log
# command 2>&1 >out.log  # stderr keeps the previous stdout destination
~~~

These are POSIX redirection semantics, evaluated left-to-right. Do not use `&>` unless you choose Bash/ksh/an implementation that specifically supports it. Writing log files requires checking permissions and avoiding overwriting sensitive paths.

### 11.5. Forgetting to drain pipes can cause hangs

When a Java/Python/Node/.NET application invokes a shell command and redirects stdout/stderr to pipes, pipe buffers have finite capacity; if the parent waits for the child to exit without reading, the child may block on write. This is an OS/runtime I/O issue that **does not disappear** just because the script is POSIX-compliant. The parent design must drain/redirect streams and set appropriate timeouts.

## 12. Errors, set -e, traps, and cleanup: do not equate shells

### 12.1. set -e is not a comprehensive exception handler

~~~sh
#!/bin/sh
set -eu
run_step
printf 'finished\n'
~~~

`set -e` causes the shell to exit in many command-failure cases, but there are **exceptions** for conditional contexts, AND/OR lists, pipelines, negation, functions, and command substitutions. Shells differ in history and details; do not treat `set -e` as a guarantee that every failure is caught.

Better, at business-logic boundaries:
~~~sh
if ! run_step; then
    printf 'run_step failed\n' >&2
    exit 1
fi
~~~

In real code, preserve the original exit status or log sanitized errors if needed for diagnostics. Notably, `! command` inverts the exit status, so understand how it interacts with `$?`.

### 12.2. set -u and empty variables

`set -u` can cause a script to fail on expansion of an unset variable; however, some expansions provide a fallback `${var:-default}` or presence check `${var+x}` designed for when a variable is missing. Do not simply add `set -eu` and skip testing missing/empty arguments.

### 12.3. trap and signal handling are not completely identical

~~~sh
cleanup() {
    printf 'cleanup requested\n' >&2
}
trap cleanup 0
~~~

POSIX allows traps and signal names according to standard rules, but behavior with subshells, inherited traps, job control, and platform signals varies. `trap ... 0` executes the action on normal shell exit (and in some termination paths); it does not run after uncatchable events like SIGKILL.

### 12.4. Never assign dangerous cleanup to trap

If a script creates temporary files, set explicit cleanup on **unique paths owned by the script**. Never use:
~~~sh
# DO NOT run this bad example:
# trap 'rm -rf "$HOME"' EXIT
~~~

Even `trap ... EXIT` does not behave identically across every shell in syntax/timing; the numeric `0` form is widely used under POSIX. In Bash, `EXIT` is supported; check the script's requirements.

### 12.5. Signals are an OS interface, not a "Bash feature"

On Unix, `SIGTERM`, `SIGINT`, and `SIGKILL` are operating system signals, yet a script should not rely on raw signal numbers or exit statuses of the form `128+n` as an absolute portable contract across all shells. Under POSIX, a process terminated by a signal has an exit status greater than 128; exact formulas and full exit codes vary.

## 13. POSIX shell does not guarantee external utility flags

### 13.1. Distinguish shell grammar from utility commands

Example:
~~~sh
#!/bin/sh
find . -maxdepth 1 -type f -print
~~~

This shell syntax contains no Bashisms, yet `-maxdepth` is not an option present in every traditional POSIX `find` implementation. Therefore, writing `#!/bin/sh` **does not make the whole command portable**.

### 13.2. Table of commonly encountered extensions

| Tool | Syntax common on Linux/GNU | Issue when moving environments | Approach |
|---|---|---|---|
| `sed` | `sed -i 's/a/b/' file` | GNU/BSD `-i` differs on backup suffix handling; not in baseline POSIX contract | Write safely to a temporary file then replace per workflow, or pin GNU sed. |
| `grep` | `grep -P 'regex'` | PCRE flag is missing from some grep implementations | Choose standard BRE/ERE if sufficient, or declare a PCRE-capable dependency. |
| `find` | `-maxdepth`, `-printf` | Not portable across all POSIX find implementations | Adjust logic or declare GNU/BusyBox variant. |
| `xargs` | `-0`, `-r` | Support depends on version/system | Pin version or choose an alternative filename-handling API. |
| `date` | `date -d 'yesterday'` | GNU date differs from BSD/macOS | Use a datetime runtime with an explicit contract. |
| `readlink` | `readlink -f` | Inconsistent across Unix systems | Resolve paths using an appropriate API or pin the variant. |
| `stat` | `stat -c '%s' file` | GNU stat differs from BSD stat `-f` | Use CLI flags per detected platform. |
| `sort` | `sort -V` | Version sort can be an extension | Choose normalized data representation or pin coreutils. |
| `head` | `head -c N` | Byte-count option is not guaranteed on every POSIX utility version | Verify POSIX edition and target utilities. |
| `mktemp` | `mktemp -d` | Very common, but should not be assumed present on every minimal POSIX OS | Check presence and capabilities, or use a tempfile creation API. |

Do not assume every GNU option in the table is "unsupported on BSD": many systems support **some** options while lacking others. The contract must describe the **specific flags you use**, rather than lumping every utility of an OS under one label.

### 13.3. GNU grep -E vs. choosing a regex engine

~~~sh
printf '%s\n' 'abc123' | grep -E '^[[:alpha:]]+[[:digit:]]+$'
~~~

`grep -E` and POSIX ERE suit many basic regexes, whereas `grep -P` requires PCRE semantics from a supporting implementation. Character classes like `[[:alpha:]]` can depend on locale; set `LC_ALL=C` when deterministic byte/ASCII matching is needed.

### 13.4. sed -i and file overwrite risks

Modifying content **in-place** alters the file immediately; beyond flag portability, there is data-loss risk. A workflow can read the source file, write to a separate temporary file on the same filesystem (creating the path safely), validate, and rename via an appropriate API/command. Still, do not assume every rename is atomic on every filesystem, and handle ownership/permissions/ACLs/metadata.

### 13.5. Tool differences go beyond version strings

An executable named `awk` could be `mawk`, `nawk`, `gawk`, BusyBox awk, or another variant. In many cases, write against **POSIX awk** when portability is required rather than relying on GNU awk extensions like `gensub()`. If extensions are needed, document `gawk` as a dependency and test its version.

### 13.6. "--" and inconsistent option parsing

Many utilities understand `--` to terminate option parsing, but you must read the **specific command's** contract. Do not treat `--` as a magic transformation for every program. For filenames starting with `-`, you can choose a `./` path prefix if the command accepts pathnames normally.

### 13.7. When should you pin GNU coreutils?

When code genuinely depends on multiple GNU extensions and the target OS can install the GNU toolchain, you can **declare a requirement for specific GNU coreutils/findutils/grep/sed versions** rather than writing long, hard-to-test workarounds. This remains a clear contractual choice, albeit with narrower portability scope.

## 14. Locale, encoding, and text processing

### 14.1. LC_ALL can change the same command's result

~~~sh
LC_ALL=C sort <<'DATA'
B
a
A
DATA
~~~

This operation writes no files; sorting under the `C` locale typically differs from collation in a natural-language UTF-8 locale. `LANG`, `LC_COLLATE`, `LC_CTYPE`, and `LC_ALL` govern different behavior groups; do not assume every host has `C.UTF-8`.

### 14.2. POSIX contract does not specify Unicode grapheme counting

`wc -c` counts bytes; `wc -m` on compliant supporting utilities counts characters according to locale, **not grapheme clusters**. A filename that "looks like one character" may consist of multiple Unicode code points; shell string length is not terminal display width.

### 14.3. UTF-8 and terminal rendering are two layers

A script can emit valid UTF-8 bytes yet the console/terminal displays them incorrectly due to receiving-side encoding/locale/font settings. Specify encoding explicitly when the CLI/API allows; do not use `LC_ALL=C` for pipelines that must process Vietnamese text according to Unicode rules without verification.

### 14.4. Windows/Unix newline sequences

`.sh` scripts saved with CRLF can alter shebang or parser behavior; PowerShell and many text editors tolerate CRLF, but that is no proof a POSIX shell will ignore CR everywhere. In a repository, choose a line ending for shell scripts, test on target images/runners, and perform byte-level checks when encountering `^M` or `bad interpreter`.

### 14.5. Filenames and strings must be treated as data

Do not use `for f in $(ls)`; it splits words on whitespace, breaks filenames with spaces/newlines, and `ls` output is meant for humans. In POSIX shells, use pathname expansion `for f in ./*; do ...` when globbing fits, remembering the **no-match** case: the pattern may remain literal depending on the shell; check with:
~~~sh
for file in ./*; do
    [ -e "$file" ] || [ -L "$file" ] || continue
    printf 'found path=<%s>\n' "$file"
done
~~~

`[ -L ... ]` is described in modern POSIX editions for symbolic links; if targeting a very old spec, verify test support. **Do not** treat printing paths line-by-line as a safe encoding for exchanging arbitrary filenames containing newlines between processes.

## 15. Filesystems, paths, and permissions

### 15.1. Slash/backslash is platform syntax

Unix-like systems normally use `/` as separator; native Windows paths have `C:\...` and `\\server\share`. PowerShell accepts various path expressions through provider APIs, but Windows commands do not mean Bash understands Windows paths, or vice versa.

### 15.2. Case sensitivity and heterogeneous filesystems

Some filesystems distinguish `Readme` from `README`, while others do not. On macOS and Windows, behavior also depends on volume/configuration; do not hard-code a rule that "Linux is always case-sensitive, Windows is always case-insensitive" when high precision is required. Test on the target filesystem.

### 15.3. Symlinks, physical, and logical PWD

`pwd`, `pwd -P`, and the `PWD` variable may represent a logical/symlink path different from the physical path. When a script uses relative paths, define the **working directory**; do not assume the script automatically changes to the directory containing it.

### 15.4. Shell script path does not equal cwd automatically

~~~sh
#!/bin/sh
printf 'cwd=%s\n' "$(pwd)"
printf 'argv0=%s\n' "$0"
~~~

`$0` reflects how the script was invoked, not necessarily an absolute/canonical path, and it may contain symlinks. Deriving the script's directory from `$0` requires accounting for caller/loader, permissions, and symlink behavior; no simple `dirname "$0"` expression handles every launch context.

### 15.5. Permissions, owner, ACLs, and umask

POSIX permission bits, umask, symlinks, and file descriptors create real effects on scripts. `chmod +x` on Unix is not equivalent to PowerShell execution policy on Windows; the two mechanisms serve different goals. Omit permission-changing commands from labs unless needed, and never operate on real files.

### 15.6. Temporary files and race conditions

Never hard-code fixed temporary filenames like `/tmp/output.txt` in workflows that could run concurrently. On systems with `mktemp`, create paths safely, verify command success, and clean up **only paths created by the script**. `mktemp` is common, though not itself guaranteed by every POSIX edition, so you may pin a toolchain or use another language's API when portable security is required.

## 16. PowerShell is not POSIX sh on Windows

### 16.1. Different parser, quoting, and variable syntax

| Task | POSIX sh | PowerShell |
|---|---|---|
| Variable assignment | `mode=test` | `$mode = 'test'` |
| Environment variable | `export MODE=test` | `$env:MODE = 'test'` |
| Print text | `printf '%s\n' "$mode"` | `Write-Output $mode` |
| If | `if [ "$mode" = test ]; then ... fi` | `if ($mode -eq 'test') { ... }` |
| Loop | `for item in a b; do ...; done` | `foreach ($item in @('a','b')) { ... }` |
| Native exit status | `$?` after command | `$LASTEXITCODE` for native processes; `$?` is a success boolean in PowerShell context. |
| Pipeline | Primarily byte/text streams | Cmdlet pipeline passes **objects**; native commands have separate stream handling. |
| Script | `./task.sh` with Unix-like shebang | `pwsh -File ./task.ps1` (PowerShell 7+) or `powershell.exe` on Windows PowerShell. |

Do not port a Bash script to PowerShell simply by changing the file extension. Quoting, parsing, paths, and error handling must be redesigned.

### 16.2. PowerShell has two major version families

**Windows PowerShell 5.1** and **PowerShell 7+** differ in .NET runtime, default encoding, native command processing, and cross-platform capability. To run PowerShell across Linux/macOS/Windows, typically target `pwsh` 7+ and test against a minimum version. `powershell.exe` on Windows is not a universal name for PowerShell 7 across OSes.

### 16.3. Object pipelines vs. byte pipelines

~~~powershell
Get-Process | Where-Object { $_.CPU -gt 0 } |
    Select-Object -First 3 Name, Id
~~~

Cmdlets process objects with properties. In POSIX sh, `ps | grep` processes **text**, which differs in principle and carries parsing pitfalls. Never assume commands with similar names in both shells return the same data type.

### 16.4. Native command invocation and quoting

In PowerShell:
~~~powershell
$tool = 'git'
$args = @('--version')
& $tool @args
$code = $LASTEXITCODE
Write-Output "exit=$code"
~~~

`&` is the invocation operator and `@args` performs splatting; it is not equivalent to unquoted `$args` in POSIX. When invoking CLIs from an application, prefer an **argv array** and host API rather than building a command string for another shell to re-parse.

### 16.5. Do not equate exit statuses

POSIX sh `$?` is the numeric exit status of the last command/pipeline. In PowerShell, `$?` is the statement's success boolean, whereas `$LASTEXITCODE` typically holds the numeric exit code of the last native application; it may not be updated by cmdlets. When automation invokes a native tool, inspect the proper variable **immediately after the call** and select an error policy matching the PowerShell version.

### 16.6. PowerShell execution policy is not a sandbox

Execution policy on Windows/PowerShell helps govern script execution conditions in certain scenarios, but it does not replace OS permissions, signatures, sandboxing, or source control. Never enable a system-wide "bypass" policy just to resolve a launch error without verifying script origin and administrative authority.

## 17. Windows, WSL, Git Bash, and MSYS2: the same shell name is not enough

### 17.1. WSL is a Linux environment running on Windows

Inside WSL, `/bin/sh` and `bash` follow the active Linux distro rather than becoming Windows PowerShell. The filesystem, `/mnt/c/...` mount paths, permissions, and path translation when calling Windows executables have their own rules. A POSIX script running in WSL **does not** prove it can run under native CMD or PowerShell.

### 17.2. Git Bash provides a partial compatibility environment

Git for Windows typically provides Bash and many Unix-style utilities via an MSYS environment. That does not mean all behaviors match GNU/Linux or macOS:
- Path conversion and arguments when calling Windows native executables may differ.
- Symlinks, file permissions, CRLF, and executable resolution depend on the filesystem/environment.
- Bash and utility versions depend on the distribution bundle.
- Windows native programs retain their own conventions for paths, encoding, and process I/O.

If requiring Git Bash, document the **Git for Windows version/toolchain** and test on the exact target rather than merely saying "Bash is available on Windows."

### 17.3. MSYS2/Cygwin are platforms with distinct contracts

MSYS2, Cygwin, and WSL are not three names for the same thing. They provide different environment layers and ways of interacting with Windows; a binary or script running in one is not guaranteed to behave identically in the other two. Pick a target and document the runtime, paths, and native process behavior.

### 17.4. Classpath/PATH separators vary by OS

Unix typically uses `:` in `PATH`, while Windows uses `;`. Do not join `PATH` with a platform-agnostic formula. On Unix, directory names containing `:` complicate matters; on Windows, paths containing `;` may require special APIs/quoting. Use the platform's environment APIs when building a launcher instead of constructing untested strings.

## 18. Specifying the interpreter in CI, containers, cron, and applications

### 18.1. Shebang only takes effect if the runner actually executes the file

~~~text
script.sh --exec--> OS loader -> interpreter from shebang
script.sh --sh----> sh             (shebang does not choose parser)
CI run block ----> CI-selected shell
Docker CMD shell -> image-selected shell
Application API -> executable specified by code
~~~

Thus a CI task declaring `shell: bash` runs Bash even if the script could be POSIX, and `shell: sh` can break Bashisms. Never rely on opening a developer's interactive shell to infer runner configuration.

### 18.2. Provider-neutral CI contract example

~~~yaml
# ILLUSTRATION, not syntax for every CI provider:
job:
  interpreter: /bin/sh
  command: ./scripts/check.sh
  environment:
    LC_ALL: C
    PATH: /usr/bin:/bin
~~~

This is **pseudoconfiguration** representing a contract; do not paste it verbatim into a specific CI vendor. In real YAML, choose the property supported by the runner, such as `shell` or `run` with an interpreter path; verify how the runner passes scripts/argv and traps errors.

### 18.3. Minimal Docker images often lack Bash

A BusyBox/Alpine image may provide `/bin/sh` without `/bin/bash`. If a script needs Bash, you have two clear options:
1. **Install and pin Bash** in the image and use Bash as the interpreter.
2. **Rewrite in POSIX sh** if the features can be replaced with simpler constructs.

Never change `#!/usr/bin/env bash` to `#!/bin/sh` while keeping `[[...]]` or arrays.

### 18.4. Do not rely on shell profiles in cron/services

Cron normally uses a non-interactive shell and a different environment than a login terminal; a service manager may launch processes with distinct cwd/PATH/permissions. Explicitly configure:
- Executable/interpreter/version.
- Working directory.
- Minimal environment and toolchain path.
- Input/output streams and logging policy.
- Exit-code contract, timeout, and cleanup.

### 18.5. Applications invoking scripts: pass argv deliberately

In Python:
~~~python
import subprocess

result = subprocess.run(
    ["/bin/sh", "./scripts/check.sh", "argument with spaces"],
    check=False,
    capture_output=True,
    text=True,
    timeout=10,
)
~~~

This snippet **deliberately selects `/bin/sh`**, bypassing the shebang. If the script requires Bash, replace the executable with an installed/verified Bash. For large outputs, `capture_output=True` risks high RAM usage; use file/streaming readers and deadlines.

### 18.6. Node.js, Java, and PowerShell must also select executables explicitly

Node:
~~~javascript
const { spawn } = require("node:child_process");
const child = spawn("/bin/sh", ["./scripts/check.sh", "argument with spaces"], {
  shell: false,
  stdio: "inherit"
});
~~~

Java:
~~~java
ProcessBuilder pb = new ProcessBuilder(
    "/bin/sh", "./scripts/check.sh", "argument with spaces"
);
pb.inheritIO();
Process child = pb.start();
int exit = child.waitFor();
~~~

PowerShell 7 (when choosing to run a PowerShell script):
~~~powershell
& pwsh -NoProfile -File ./scripts/check.ps1 'argument with spaces'
$code = $LASTEXITCODE
~~~

These examples assume the executable/file exists and runs on an appropriate OS; `/bin/sh` is only for Unix-like targets. Production code needs timeouts, stdout/stderr handling, exit code validation, and controlled child invocation.

### 18.7. Container exec form and shell form differ

Syntactic Dockerfile example:
~~~dockerfile
# Shell form:
RUN echo hello
# Exec form (does not automatically run through a shell):
CMD ["./app", "--mode", "test"]
~~~

`RUN echo hello` is executed by the image's shell; `CMD ["./app", ...]` passes argv directly. Do not rely on variable expansion, pipes, or globs in exec form without explicitly invoking a shell. Base images may configure `SHELL`; inspect the effective shell of both build and runtime.

## 19. Choosing POSIX or Bash: script conversion workflow

### 19.1. Step 1 — list target platforms

Example:
~~~text
Targets: Debian dash, Alpine BusyBox ash, macOS /bin/sh
Not targeted: Windows-native CMD/PowerShell
External utilities: POSIX grep, sed, awk, sort, date
Inputs: UTF-8 text, filenames may contain spaces
~~~

A clearly declared target set enables concrete testing instead of a vague "every operating system" goal.

### 19.2. Step 2 — scan for Bash-specific syntax

Check for usage of:
- `[[...]]`, `((...))` as a command, `=~`.
- Arrays `a=(...)`, `declare`, `local`.
- `source`, `<<<`, `<(...)`, `>(...)`.
- `shopt`, `mapfile`, `readarray`, `BASH_REMATCH`.
- `set -o pipefail`, `&>`, `&>>`.
- Bash-specific substitutions `${var//pattern/replacement}`.
- Bash-specific `read -a`, `read -d`, `read -p`.

Do not simply `grep` for these tokens and replace them mechanically: they can appear in comments, text literals, or code blocks. Read the **semantics** before editing.

### 19.3. Step 3 — decide an approach for each feature

| If the script uses... | When targeting POSIX |
|---|---|
| `[[ "$x" == foo* ]]` | Use `case "$x" in foo*) ... ;; esac`. |
| `source file` | Use `. file`, verifying path lookup and trust. |
| `array=(...)` | If only an argument list is needed, use `set -- ...`; if random indexing/maps are needed, consider another language or keep Bash. |
| `here-string` | Use `printf '%s\n' "$input" | consumer` (check newline handling). |
| `local var` | Design with functions/subshells or distinct variable names; do not assume POSIX has `local`. |
| `pipefail` | Split steps to check exit statuses, or keep Bash if the semantics are required. |
| `sed -i` | Use a safe temporary file or pin a sed variant; do not just change shell syntax. |

### 19.4. Step 4 — lock in the invocation method

If choosing POSIX:
~~~sh
#!/bin/sh
~~~
and test both `sh script.sh` and direct shebang execution on target hosts.

If choosing Bash:
~~~bash
#!/usr/bin/env bash
~~~
and check Bash version/capabilities. Prevent CI from invoking a Bash-only script via `sh`.

### 19.5. Step 5 — test, don't just lint

Syntax checking helps:
~~~sh
sh -n ./scripts/check.sh
~~~
but **only proves the current `sh` parser can parse the file**; it does not prove logic, flags, quoting, or portability. Bash-only scripts can be checked with:
~~~bash
bash -n ./scripts/check.sh
~~~
This does not replace a shell matrix or runtime tests.

### 19.6. When should you avoid forcing POSIX?

If a script handles arrays/maps, hundreds of options, complex JSON, Unicode text normalization, arbitrary filenames, or concurrency, forcing everything into POSIX shell can make code harder to test and more hazardous. Consider Bash with an explicit contract or moving complex logic to Python/Node/PowerShell/a compiled utility, leaving POSIX sh solely as a launcher.

## 20. Security and accountability when narrowing/defining a contract

### 20.1. Never use eval on untrusted input

`eval` exists in POSIX shell, yet it **re-interprets data as shell code**. "Trying to stay portable" does not justify turning user input into executable commands. Keep data separate from code and quote argv properly.

### 20.2. PATH injection and executable shadowing

If `PATH` prioritizes the current directory or an untrusted directory, `tool` can resolve to a spoofed executable. Even a script with the right Bash shebang can run the wrong internal command. For critical automation, configure an approved PATH or use absolute executable paths.

### 20.3. Shell-specific startup hooks

`BASH_ENV`, `ENV`, and profile files can load code depending on shell/context. Never source profiles arbitrarily or forward every environment variable to children running untrusted tools. When a minimal environment is required, use a mechanism that constructs a **separate child environment** instead of wiping `PATH`/`HOME` in your working terminal.

### 20.4. Do not log secrets when debugging shell differences

`set -x` can print expanded commands containing credentials. During troubleshooting, log **command names, option types, exit codes**, and redacted values; never dump raw environments/argv containing secrets. Even if a shell script is portable, logging practices can still violate security policy.

### 20.5. When a script lacks permissions, do not self-elevate

Do not alter `sudo`/`runas`/OS permissions just to push a lab past a permission error. Distinguish failures caused by interpreter, filesystem ACL, executable bit, application policy, and security controls. Deployment contracts must specify the appropriate user/service account.

## 21. Lab 1 — A testable POSIX sh script

**Goal:** Use POSIX syntax to handle positional parameters, validation, quoting, and exit codes. Use no Bash-only features and do not read/write real data.

### 21.1. Prepare the file in an isolated lab directory

Create a new file `portable-check.sh` without overwriting existing files:

~~~sh
#!/bin/sh

usage() {
    printf 'usage: %s MODE [LABEL]\n' "$0" >&2
    exit 2
}

[ "$#" -ge 1 ] || usage
[ "$#" -le 2 ] || usage

mode=$1
label=${2-}

case "$mode" in
    dev|test|prod) ;;
    *) printf 'invalid mode\n' >&2; exit 2 ;;
esac

printf 'mode=%s\n' "$mode"
printf 'label=[%s]\n' "$label"

case "$label" in
    *' '*) printf 'label contains a space\n' ;;
esac
~~~

The `label=` line uses **POSIX parameter expansion** with an empty default for the second parameter. You do not need GNU utilities, Bash arrays, or external programs to run the script.

### 21.2. Run tests

~~~sh
sh -n ./portable-check.sh
sh ./portable-check.sh test 'nhan co khoang trang'
sh ./portable-check.sh prod
sh ./portable-check.sh invalid
~~~

Output for two valid runs and one invalid run:
~~~text
mode=test
label=[nhan co khoang trang]
label contains a space
mode=prod
label=[]
invalid mode
~~~

The invalid run prints the error to stderr and returns exit 2; the others expect exit 0. `sh -n` only parses syntax and does not guarantee runtime logic correctness.

### 21.3. Why is this POSIX-oriented?

- `case` instead of `[[...]]`.
- `printf` avoids `echo -e` discrepancies.
- Quoted expansions preserve argument boundaries.
- No arrays, here-strings, or process substitution.
- No reliance on GNU-only external flags.
- Invalid input is explicitly caught before executing work.

**Exercise:** Add tests for missing MODE, three excess arguments, and an empty label. Verify both stderr and exit codes. When the caller passes a label containing spaces, quote it to keep it as one argument.

## 22. Lab 2 — Explicitly choosing Bash when using arrays

**Goal:** Demonstrate a script that is **intentionally non-POSIX** and requires Bash 4+.

### 22.1. Create a separate Bash file

In the lab directory, create `bash-array-demo.sh`:

~~~bash
#!/usr/bin/env bash

if (( BASH_VERSINFO[0] < 4 )); then
    printf 'Bash 4+ required\n' >&2
    exit 2
fi

declare -a names=('Lan Anh' 'Minh' 'Hai')
for name in "${names[@]}"; do
    printf 'name=[%s]\n' "$name"
done

declare -A role=([reader]=read [writer]=write)
printf 'writer-role=%s\n' "${role[writer]}"
~~~

### 22.2. Verify with the right interpreter

~~~sh
bash --version
bash -n ./bash-array-demo.sh
bash ./bash-array-demo.sh
~~~

Expected output on Bash 4+:
~~~text
name=[Lan Anh]
name=[Minh]
name=[Hai]
writer-role=write
~~~

Do not "fix portability" by changing `#!/usr/bin/env bash` to `#!/bin/sh` while keeping the arrays. A machine where `/bin/sh` points to Bash may run it by accident, but it is not guaranteed on dash/ash.

### 22.3. Questions

1. Why is the version check needed? Bash 3 lacks associative arrays `declare -A`.
2. Why is `Lan Anh` a single array element? Bash quoting and expansion preserve boundaries.
3. What if a Mac installs a newer Bash via a package manager? Verify which `bash` is actually chosen by PATH/shebang and check version >= 4.
4. When should you keep Bash instead of rewriting? When the target has a clear Bash version and the features make the code easier to test.

## 23. Lab 3 — POSIX sh, Bash, and runtime checks matrix

**Goal:** Distinguish **syntax that runs** from **correct, portable behavior**.

### 23.1. Choose real targets

Example:
~~~text
Target A: Debian /bin/sh = dash
Target B: Alpine /bin/sh = BusyBox ash
Target C: Bash 5.x
Target D: macOS /bin/sh
Windows native: out of POSIX shell scope unless a compatibility environment is declared
~~~

Do not install extra shells on a production machine just to test. A CI/container matrix can use approved test images.

### 23.2. Syntax checks

~~~sh
sh -n ./portable-check.sh
# Only if the command exists:
bash -n ./portable-check.sh
# Only if dash is installed:
dash -n ./portable-check.sh
~~~

All three are only **parse checks**. They do not prove `sort`/`find` have the required flags, nor do they verify runtime quoting or filenames with spaces.

### 23.3. Runtime tests on data edges

~~~sh
sh ./portable-check.sh test 'nhan co khoang trang'
sh ./portable-check.sh prod ''
sh ./portable-check.sh invalid
~~~

Measure both exit status and output; add tests for labels containing tabs, missing/extra arguments, and different cwds if the script accesses files. Never mark PASS before running on the target host.

### 23.4. A Bashism for comparison

~~~bash
# Bash/ksh-like only, not POSIX sh:
[[ "abc" == a* ]] && printf 'match\n'
~~~

POSIX rewrite:
~~~sh
case "abc" in
    a*) printf 'match\n' ;;
esac
~~~

Do not take Bash parsing a script as proof that every POSIX sh can parse it.

### 23.5. Build the matrix

| Check | POSIX target A | POSIX target B | Bash target C | Windows native |
|---|---|---|---|---|
| Syntax of POSIX script | Measure directly | Measure directly | Measure directly | Not supported by default |
| Arguments with spaces | Measure directly | Measure directly | Measure directly | Not supported by default |
| Bash arrays | Not required | Not required | Bash 4+ | Needs separate Bash environment |
| GNU-only flags | Not guaranteed | Not guaranteed | Not decided by parser | Not supported by default |

`ShellCheck` can help detect Bashisms when configured for the target shell, but a linter does not replace actual execution and must be declared as a versioned dev dependency.

## 24. Common portability pitfalls

### 24.1. "#!/bin/sh but using [[ ]] still works on my machine"

**Cause:** `/bin/sh` on your machine may be Bash/ksh or an extended shell. **Fix:** Use `[ ... ]` or `case` per POSIX; if `[[ ]]` is needed, declare Bash and check the Bash version.

### 24.2. "Script runs with bash script.sh but ./script.sh fails"

**Cause:** Direct invocation lets the OS/shebang pick a different interpreter, or the file lacks executable permission or has wrong line endings. **Fix:** Check the launcher, shebang/permissions/raw bytes.

### 24.3. "sh script.sh ignores the Bash shebang"

**Cause:** The caller explicitly selected `sh`. **Fix:** Invoke `bash script.sh` for Bash-only scripts, or use the shebang by executing the file directly with proper permissions.

### 24.4. "bash not found inside container"

**Cause:** The image only includes `/bin/sh` (e.g., BusyBox). **Fix:** Install/pin Bash in the image or rewrite the code in POSIX sh.

### 24.5. "macOS reports declare -A invalid"

**Cause:** The Bash being run may be an older version without associative array support. **Fix:** Require Bash 4+ and verify the actual executable/version used.

### 24.6. "source: not found under dash"

**Cause:** `source` is a Bash extension. **Fix:** Use POSIX `. ./trusted-file`; only source trusted code.

### 24.7. "set -o pipefail reports Illegal option"

**Cause:** The target POSIX shell does not support the extension. **Fix:** Separate steps to check statuses or target Bash/ksh with `pipefail`.

### 24.8. "Pipeline returns 0 even though the first command failed"

**Cause:** POSIX pipeline status is normally the last command. **Fix:** Handle each command's status, or use Bash `pipefail` when that is the chosen contract.

### 24.9. "set -e is enabled but a failing command didn't exit the script"

**Cause:** Conditionals, pipelines, functions, or `-e` exception semantics. **Fix:** Use `if ! cmd; then ...` to check critical steps explicitly.

### 24.10. "Sourcing a config file altered the caller's environment"

**Cause:** Dot-sourcing runs directly in the current shell. **Fix:** Separate data config from shell code or run inside a subshell if state isolation is desired.

### 24.11. "Local variable disappeared or was overwritten"

**Cause:** POSIX does not standardize `local`; shell functions share variables. **Fix:** Choose Bash or use subshells/design to avoid global name collisions.

### 24.12. "count=... inside while read is not preserved after the pipeline"

**Cause:** Pipeline components may run in a subshell. **Fix:** Redirect input into the loop from a file, or emit the result via stdout; do not rely on implementation-specific `lastpipe`.

### 24.13. "for file in $(ls) splits filenames"

**Cause:** Word splitting, globbing, newlines, and unsafe delimiterless data. **Fix:** Use pathname expansion or a proper file enumeration API; do not parse `ls` output.

### 24.14. "read strips backslashes or leading whitespace"

**Cause:** Missing `IFS=` or `-r`. **Fix:** `while IFS= read -r line ...`.

### 24.15. "Final line without a trailing newline is skipped"

**Cause:** `read` returns nonzero on EOF after reading a line without a terminating newline. **Fix:** Condition `read -r line || [ -n "$line" ]` in the loop, with appropriate `IFS=`.

### 24.16. "grep -P works on Linux but not on macOS"

**Cause:** GNU/PCRE-specific flag not present in every grep. **Fix:** Use POSIX ERE/BRE when sufficient or require a grep implementation supporting PCRE.

### 24.17. "sed -i behaves differently between GNU and BSD"

**Cause:** Differences in parsing/backup suffix; not baseline POSIX syntax. **Fix:** Design safe file updates or pin the sed toolchain.

### 24.18. "date -d yesterday does not exist"

**Cause:** GNU-only date flag. **Fix:** Use a runtime datetime API or a declared utility/date implementation.

### 24.19. "find -maxdepth fails with unknown predicate"

**Cause:** The `find` implementation does not support the extension. **Fix:** Adjust the algorithm or pin the GNU/BusyBox feature set.

### 24.20. "xargs -r behaves differently"

**Cause:** Flags/behavior differ across implementations. **Fix:** Check empty input and the target `xargs` contract; do not assume empty-input behavior is identical.

### 24.21. "PATH resolves the wrong Bash version"

**Cause:** `/usr/bin/env bash` picks the first executable on PATH. **Fix:** Pin PATH, interpreter path, or verify version at startup.

### 24.22. "$SHELL is bash but the script still runs under sh"

**Cause:** `$SHELL` usually indicates the login shell preference, not the parser executing the script. **Fix:** Check launch method, interpreter executable, and shebang.

### 24.23. "CRLF causes bad interpreter"

**Cause:** Shebang has a trailing CR; the loader may misinterpret the path. **Fix:** Keep LF and UTF-8 without BOM for Unix scripts; inspect raw bytes.

### 24.24. "Script uses relative paths and fails in CI"

**Cause:** Runner CWD differs from terminal, not a shell parser issue. **Fix:** Configure working directory explicitly and control file paths per contract.

### 24.25. "printf and echo produce different output"

**Cause:** `echo` differs on `-n` and backslash escapes. **Fix:** Use `printf '%s\n' "$data"`.

### 24.26. "PowerShell script fails when copying $VAR syntax from Bash"

**Cause:** PowerShell differs in syntax, environment passing, and object pipelines. **Fix:** Write proper PowerShell syntax rather than only changing the extension.

### 24.27. "PowerShell reports $? true even though the real tool exited nonzero"

**Cause:** `$?` and `$LASTEXITCODE` differ from POSIX numeric status. **Fix:** Check native exit codes according to PowerShell version and error policy, immediately after the native command.

### 24.28. "Script uses POSIX but container still fails due to missing awk"

**Cause:** Portable shell grammar does not guarantee external tools exist. **Fix:** Declare external command dependencies/versions and test in the target image.

### 24.29. "I changed the shebang to Bash but unit tests still fail"

**Cause:** The issue may lie in locale, encoding, filesystem, tool flags, network, or source logic, not just the parser. **Fix:** Diagnose by layer; changing the interpreter does not automatically fix all dependencies.

### 24.30. "set -x leaks tokens in CI"

**Cause:** Tracing prints expanded command lines/arguments. **Fix:** Never trace commands with secrets; redact/log statuses and control log access.

### 24.31. "I sourced the profile so the command would work in CI"

**Cause:** Reliance on hidden shell state and user credentials. **Fix:** Set PATH, HOME, locale, working directory, and config explicitly in the launcher; test in a minimal environment.

### 24.32. "A script with a Bash shebang runs in WSL but not in CMD"

**Cause:** WSL provides Linux userland/Bash, whereas native Windows CMD lacks that parser. **Fix:** Specify WSL/Git Bash/MSYS2 as a dependency or write a separate PowerShell script.

### 24.33. "chmod +x does not make a PowerShell file runnable"

**Cause:** Windows native execution policy, file associations, and Unix execute permissions are different mechanisms. **Fix:** Run via the PowerShell host and adhere to organizational policy.

### 24.34. "ShellCheck reports clean but the job still fails"

**Cause:** Linting does not verify runtime deps, data edge cases, OS utilities, or external APIs. **Fix:** Run a CI matrix with real inputs/outputs and dependency checks; do not replace runtime tests with lint.

### 24.35. "Every script should be converted to sh for portability"

**Cause:** Confusing minimal syntax with quality/maintainability. **Fix:** When complex arrays/JSON/concurrency are needed, choose Bash or another language with a clear contract and full tests, rather than forcing POSIX with hard-to-verify code.

## 25. Self-check questions

1. Does "portable script" mean the script automatically runs on every operating system?
2. What are the five dependency layers to distinguish beyond shell syntax?
3. Are POSIX sh and the `bash` executable the same concept?
4. Why is running `bash script.sh` alone insufficient to prove POSIX portability?
5. What does `#!/bin/sh` promise about the parser?
6. When running `sh task.sh`, does the shebang choose the interpreter?
7. How does `./task.sh` differ from `. ./task.sh` in scope?
8. What does `#!/usr/bin/env bash` depend on?
9. Why should the `.sh` extension not be treated as interpreter selection?
10. Are Bash arrays part of POSIX sh?
11. What minimum Bash version does `declare -A` require?
12. Does `source config.sh` have a POSIX equivalent?
13. Are `[ ... ]` and `[[ ... ]]` completely identical?
14. In POSIX, what should replace `[[ "$x" == foo* ]]`?
15. Is `$((...))` POSIX?
16. Is `((count++))` as a command POSIX sh?
17. Is `local` guaranteed by POSIX inside shell functions?
18. Why is `"$@"` needed when forwarding arguments?
19. Why is `for f in $(ls)` unsafe for filenames?
20. What are the benefits of `IFS= read -r`?
21. Why might a variable assigned inside `while read` after a pipe not persist in the parent shell?
22. If the first command in a pipeline fails and the last succeeds, what is the normal POSIX status?
23. Is `set -o pipefail` available in every POSIX sh?
24. Why is `set -e` not a complete exception handler?
25. Why might `sed -i` and `grep -P` not be portable even if the script uses POSIX syntax?
26. Should `echo -e` be used when stable byte output is desired?
27. Is `LC_ALL=C` always suitable for Vietnamese Unicode text?
28. Why can a shebang with CRLF/BOM fail?
29. Does POSIX syntax guarantee that `python3` or `git` executables exist?
30. Does PowerShell use the same `$?` semantics as POSIX sh?
31. Does WSL prove a Bash script runs natively in CMD?
32. Why can a script with a different PATH pick a different tool version?
33. What does `sh -n` check, and what does it not check?
34. Why is a test matrix with spaces, empty, and invalid inputs needed?
35. When should you keep Bash instead of forcing POSIX?
36. To claim portability with evidence, what information must be documented?

## 26. Suggested answers

1. No. Portability must specify target platforms, interpreters, utilities, runtime environment, data, and concrete verification methods.
2. Shell language, launcher, external utilities, runtime environment, and application/tool contracts.
3. No. POSIX is a specification; Bash is an implementation with many extensions.
4. Because Bash accepts Bashisms that POSIX shells like dash/ash may reject.
5. The content must run under a POSIX-like shell invoked via `/bin/sh` on Unix targets; it does not guarantee GNU utilities or native Windows.
6. No. The caller explicitly specified the `sh` executable.
7. `./task.sh` normally spawns a script process per the shebang; `. ./task.sh` executes in the current shell and can alter the caller's variables/cwd.
8. `/usr/bin/env`, PATH, the resolved Bash executable, and its version/feature set.
9. The extension is just a convention; the launcher/shebang/caller determines the interpreter.
10. No. Array grammar/expansion is a Bash/ksh-style extension.
11. Bash 4+.
12. Yes: the dot builtin `. ./config.sh`, though only trusted code should be sourced.
13. No; `[[...]]` has its own grammar/quoting/pattern semantics in supporting shells, distinct from POSIX `test`.
14. `case "$x" in foo*) ... ;; esac`.
15. Yes, `$((...))` is POSIX arithmetic expansion.
16. Not POSIX; `((...))` is Bash/ksh arithmetic command syntax.
17. No. Use a subshell or target a specific shell that supports `local`.
18. Because each positional parameter stays a separate argument, including spaces/empty strings.
19. Because `ls`/command substitution output undergoes splitting, globbing, and newline stripping, failing to preserve filenames.
20. `IFS=` preserves whitespace; `-r` preserves backslashes; enables safer line-by-line processing.
21. Pipeline components may run in a subshell; assignments do not propagate back to the parent shell.
22. Under POSIX, normally the last command's status; if the last command succeeds, it is 0 (barring `!` or other contexts).
23. No. `pipefail` is an extension in Bash and a few other shells.
24. Because of exceptions in conditional contexts, AND/OR lists, pipelines, functions, substitutions, and implementation differences.
25. They are utility-implementation extensions/flags, not guarantees of the POSIX shell parser.
26. No; `echo` differs in `-n`/backslash handling. Use `printf`.
27. No; the `C` locale is usually not UTF-8 and does not handle all Unicode concerns.
28. Because the loader/parser sees CR at the end of the shebang or BOM before `#!`, misinterpreting the interpreter path.
29. No; those are external dependencies that must be installed/declared.
30. No; PowerShell `$?` is a success boolean, while the numeric native exit code is typically in `$LASTEXITCODE`.
31. No. WSL is a Linux compatibility/userland environment on Windows, distinct from native CMD.
32. PATH affects command resolution; the same name can resolve to a different executable/version.
33. It checks syntax parsing under the current interpreter, without running the application or proving utilities, platforms, or input cases.
34. Because splitting, empty/missing value, and input validation bugs often do not surface on the happy path.
35. When Bash features add real value and targets allow/pin the Bash version, or when a POSIX rewrite becomes hard to maintain.
36. Document interpreter/path/version, launcher, target OSes/implementations, external utilities/flags, environment/locale/encoding/cwd, input assumptions, validation cases, and CI matrix results.

## 27. Contract selection checklist and references

### 27.1. Decision checklist

| Question | Verification and action |
|---|---|
| **Which OSes must the script run on?** | List distros/hosts/versions explicitly; native Windows differs from WSL/Git Bash. |
| **Are Bash features truly needed?** | List arrays, `[[...]]`, `pipefail`, process substitution; if unneeded, consider POSIX. |
| **Does the shebang match the grammar?** | `#!/bin/sh` for POSIX; `#!/usr/bin/env bash` for declared Bash. |
| **Can the caller override the shebang?** | Check CI runner, `sh script`, Docker shell form, service manager. |
| **Is the Bash version suitable?** | Check `BASH_VERSINFO`/`bash --version`, especially for Bash 4+ arrays. |
| **Does PATH pick the right shell and utilities?** | Check the actual executable in the target process, not just the developer shell. |
| **Are Bashisms hidden in a POSIX script?** | Audit for `[[...]]`, arrays, `local`, `source`, `<<<`, `<(...)`, `pipefail`. |
| **Are there GNU-only flags?** | Check `sed -i`, `grep -P`, `find -maxdepth/-printf`, `date -d`. |
| **Are all expanded values quoted?** | Use `"$var"`, `"$@"`, distinguishing splitting/globbing. |
| **Are pipeline errors preserved?** | Pick an explicit status policy; do not assume `pipefail` in POSIX. |
| **Are you relying on set -e for all errors?** | Write explicit guards for critical steps. |
| **Are spaces, empty strings, and newlines handled?** | Test edge inputs; pick a parser/utility fit for filenames and encoding. |
| **Reading files with while-read?** | Use `IFS= read -r`, handle the final line; do not rely on subshell side effects. |
| **Need Unicode or a specific locale?** | Check `locale -a`, charmap, encoding/normalization per contract. |
| **Is temp-file safety required?** | Create unique safe paths, clean up strictly in scope; pin `mktemp` if used. |
| **Will the script run in a minimal container?** | Check installed Bash and external utilities, image version, shell path. |
| **Called from another application?** | Pass interpreter + explicit argv; handle timeout, stdout/stderr, exit status. |
| **Checked permissions/shebang raw bytes?** | Execute bit, LF and no BOM, interpreter path. |
| **Is PowerShell a target?** | If so, write/test a versioned PowerShell script; do not copy Bash syntax. |
| **Is there a test matrix beyond Bash?** | Dash/ash/macOS sh per target, behavioral tests with edge inputs. |
| **Linted for the right target shell?** | ShellCheck is useful, but does not replace runtime tests. |
| **Are secrets or special privileges involved?** | Do not trace raw argv/env; never elevate privileges to "fix" portability errors. |
| **Does the README document the contract?** | Record OS, interpreter version, utility dependencies, env, inputs, and test results. |

### 27.2. Sample contract: POSIX sh

~~~text
Script: scripts/portable-check.sh
Interpreter: POSIX-compatible /bin/sh on supported Unix-like targets
Excluded: native Windows CMD/PowerShell
External commands: none beyond shell builtins for this demo
Input: MODE required, LABEL optional; strings may contain spaces
Output: UTF-8 text if terminal supports it
Exit: 0 on valid input; 2 for invalid arguments
Validation: parse and runtime tests on target shells/OS
~~~

### 27.3. Sample contract: Bash 4+

~~~text
Script: scripts/bash-array-demo.sh
Interpreter: Bash >= 4, located by controlled PATH or explicit path
Requires: indexed and associative arrays
Excluded: POSIX sh/dash/ash alone; Bash 3
Data: strings with spaces preserved as array elements
Validation: bash -n, runtime assertions on supported target images
~~~

### 27.4. Standards and official documentation

- [POSIX Shell Command Language, The Open Group](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html): shell syntax, expansions, pipelines, redirections, functions, and command execution.
- [POSIX sh utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/sh.html): shell utility behavior and invocation.
- [POSIX test utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/test.html): `test`/`[ ... ]` and test syntax.
- [POSIX printf utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/printf.html): formatting and backslash escapes.
- [GNU Bash Manual — Bash POSIX Mode](https://www.gnu.org/software/bash/manual/html_node/Bash-POSIX-Mode.html): Bash POSIX compatibility mode and differences.
- [GNU Bash Manual — Shell Expansions](https://www.gnu.org/software/bash/manual/html_node/Shell-Expansions.html): parameter expansion, word splitting, command substitution, pathname expansion.
- [GNU Bash Manual — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html): invocation/login/interactive/BASH_ENV.
- [GNU Coreutils Manual](https://www.gnu.org/software/coreutils/manual/coreutils.html): GNU-specific utility options such as `sort`, `date`, and differences from POSIX utilities.
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): PowerShell tokenization, argument mode, and quoting.
- [Microsoft Learn — about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables): `$?`, `$LASTEXITCODE`, and automatic variables.
- [ShellCheck Wiki](https://www.shellcheck.net/wiki/): lint limitations, diagnosing Bashisms, and common quoting bugs.

**Note on versions:** Always consult the POSIX edition and runtime/utility documentation for the exact version you support. A feature introduced in a newer POSIX edition may not exist in older shells or images. Results from one version only provide evidence for that tested target.

## 28. Summary

**Portability is not forcing every script to run under `/bin/sh`.** It is a conscious choice between two sound contracts:

1. **POSIX shell + POSIX utilities** when logic is simple, multiple Unix-like targets must be supported, and avoiding extensions brings clear benefits.
2. **A specific shell + documented version/features**, such as Bash 4+ or PowerShell 7+, when the application genuinely needs those capabilities and the deployment environment can provide them.

Whichever direction you choose, you must still verify:
- Actual launcher: shebang, `sh file`, CI shell, Docker shell form, cron/service.
- Actual executable: PATH, version, permissions, and line endings.
- Grammar: `[[`/arrays/`pipefail`/`source` do not magically become POSIX.
- Utilities: GNU/BSD/BusyBox may differ on flags, regex, and sort/date semantics.
- Data and I/O: quoting, empty args, filenames, locale, encoding, stdout/stderr, and exit status.
- Runtime: working directory, environment, security boundary, resource quotas, and CI matrix.

~~~text
          Choose contract
                 |
          +------+------+
          |             |
       POSIX sh       Bash / pwsh / specific shell
          |             |
       Avoid          Pin interpreter + version
       extensions       |
          +------+------+
                 |
          Check utilities/flags
                 |
          Test OS + input edges
                 |
          Document contract in repo
~~~

**Final takeaway:** **If you want POSIX, write genuine POSIX and test across multiple POSIX shells; if you want Bash or PowerShell, specify the interpreter and version explicitly.** When errors occur, separate parser, launcher, external tool, environment, and data issues before editing — that is the foundation of portable, safe, and reproducible automation.

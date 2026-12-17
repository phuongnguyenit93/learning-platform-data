# Identifying out-of-target Bash extensions

> **Chapter:** Portability
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, testable automation.

A script starting with `#!/bin/sh` runs fine on a laptop but stops in CI with `Syntax error: "(" unexpected` or `[[: not found`. The cause is usually not that CI "lacks shell features" in general: the author wrote **Bash syntax** in a file declared as a **`/bin/sh` script**, while the actual runtime uses `dash`, `ash`, or another shell. A script can succeed under `bash script.sh` while failing under `sh script.sh`, even though the file contents are completely unchanged.

**Portability is a relationship between source code and a *target environment set*.** You must ask "which shells, versions, and operating systems must this program run on?" before concluding a construct is valid. `[[ ... ]]`, arrays, here-strings, and process substitution can be completely appropriate when the contract is **Bash 4+**, yet out-of-target when the contract is **POSIX sh on Linux/macOS/BusyBox**. Conversely, writing `#!/bin/bash` does not automatically resolve differences between GNU and BSD utilities such as `sed`, `date`, `stat`, or `readlink`.

This lesson teaches how to **identify Bash-specific constructs**, compare them against syntax sufficient for your target set, choose alternatives when portable sh is genuinely required, and establish a verification matrix using parsers, static analyzers, and runtime tests. Examples focus on controlled shell scripting, quoting, and exit-code handling. The labs are read-only observations or harmless code runs; there is no need to change your default shell, alter the `/bin/sh` symlink, use `sudo`, or modify system configuration.

## 1. Learning objectives

After this lesson, you can:

1. Clearly define a **target set**: POSIX sh, Bash with a minimum version, or specific shells/OSes.
2. Distinguish **shell syntax**, **shell builtins/options**, and **external utilities**.
3. Explain why a `#!/bin/sh` shebang does not mean Bash.
4. Distinguish `sh script.sh`, `bash script.sh`, `./script.sh`, and `. ./script.sh`.
5. Identify `[[ ... ]]`, `(( ... ))`, and `for ((...))` constructs.
6. Identify Bash indexed/associative arrays, `mapfile`, and `readarray`.
7. Identify `${var//x/y}`, `${var:offset}`, `${var,,}`, and indirect expansion.
8. Identify here-string `<<<` and process substitution `<(...)`, `>(...)`.
9. Identify `source`, `function`, `local`, `declare`, `typeset`, and `shopt`.
10. Identify `=~`, `BASH_REMATCH`, extglob, and `globstar`.
11. Distinguish the Bash arithmetic command `((...))` from POSIX arithmetic expansion `$((...))`.
12. Distinguish Bash `read -a/-d/-n/-t` from POSIX `IFS= read -r`.
13. Distinguish `echo -e` and Bash `printf %q` from more portable printing approaches.
14. Identify Bash-only variables such as `BASH_SOURCE`, `PIPESTATUS`, and `BASH_VERSINFO`.
15. Understand `pipefail`, pipelines/subshells, and practical portability boundaries.
16. Explain why `bash --posix` is not equivalent to testing under `dash`.
17. Choose `case`, `test`, positional parameters, `printf`, and `getopts` when appropriate.
18. Know when **keeping Bash** is a better decision than forcing POSIX sh.
19. Distinguish GNU/BSD requirements (`sed -i`, `readlink -f`, etc.) from Bash extensions.
20. Use `sh -n`, `bash -n`, `dash -n`, and ShellCheck appropriately.
21. Understand the limits of static analysis and syntax-only checks.
22. Build a test matrix covering all shells/OSes within the supported scope.
23. Prevent scripts from silently changing meaning when run on a different shell.
24. Pass variables and arguments safely via `"$@"`, `IFS= read -r`, and `case`.
25. Distinguish portability from security, idempotence, and business correctness.
26. Write a review workflow and checklist before promoting scripts to CI/production.

## 2. What does "out-of-target" mean?

There is no absolute "portable" label. Consider three contracts:

| Contract | Acceptable constructs | Constructs to avoid/verify |
| --- | --- | --- |
| **A: POSIX sh baseline** on the team's tested shells | `case`, `if`, `for name in`, `$(...)`, `$((...))`, `printf`, `test`. | Bash arrays, `[[...]]`, here-string, process substitution, `shopt`. |
| **B: Bash 4.4+** on Linux | Indexed/associative arrays, `[[...]]`, `=~`, `mapfile`, Bash parameter operations supported by the version. | Features introduced after 4.4; assumptions about GNU/BSD tools if deploying cross-OS. |
| **C: Preinstalled Bash on macOS and Linux** | Must check the actual Bash version on each OS. | Do not assume macOS provides Bash 4+ by default or supports GNU utility options. |

**Example:** Bash associative arrays (`declare -A`) are valid for B if the version is properly pinned, yet **outside A**. Meanwhile `sed -i` is an **external utility/OS** issue, not a Bash syntax feature, so even B does not guarantee its usage is portable to macOS.

### The target set must be documented

Example of an explicit contract:

```text
Language: POSIX shell, target sh on Debian (dash) and Alpine (BusyBox ash)
Platforms: Linux amd64/arm64
External utilities: POSIX find, grep, sed, awk, sort, cut, printf
Inputs: UTF-8 text; arbitrary filenames handled through approved API
Tests: shellcheck -s sh; dash -n; BusyBox sh parse + runtime tests
```

This is only a **sample contract** and does not guarantee tools are already installed. If the target shells include macOS `/bin/sh`, add it to the test matrix and determine actual version/behavior on a real machine.

## 3. Decision flowchart before editing code

```mermaid
flowchart TD
    A["Script has suspect syntax"] --> B{"Target set declared?"}
    B -->|"No"| C["Determine OS, shells, versions, utilities"]
    C --> D["Build feature support matrix"]
    B -->|"Yes"| D
    D --> E{"Is Bash in target?"}
    E -->|"Yes, version pinned"| F["Keep Bash with proper shebang\nand check version/features"]
    E -->|"No / POSIX sh"| G["Replace Bash extensions with\nsuitable syntax/design"]
    F --> H["Syntax + static analysis + runtime matrix"]
    G --> H
    H --> I{"Any output/status differences?"}
    I -->|"Yes"| J["Fix or narrow declared target"]
    I -->|"No"| K["Review quoting, errors, security, CI"]
```

Key mindset: **do not treat every Bash construct as an error**. It is only a contract violation when the target does not support it. The decision can be to refactor code **or** declare Bash as a mandatory runtime and verify its presence.

## 4. Portability has multiple layers

| Layer | Examples | How to verify |
| --- | --- | --- |
| Shell grammar | `[[ ... ]]`, `for (( ... ))`. | Target shell parser, static analyzer. |
| Shell builtins | `read`, `printf`, `local`, `declare`. | Builtin options/behavior of each shell. |
| Shell expansions | Arrays, brace expansion, `${x//a/b}`. | Parse and runtime tests with boundary data. |
| External utilities | GNU `sed -i`, BSD `stat`, `readlink -f`. | Manuals and tests on concrete OS/utilities. |
| Environment | `PATH`, locale, `$HOME`, `umask`, startup files. | Measure in the actual CI/service process. |
| Filesystem | Newlines in filenames, symlinks, modes. | Test on target filesystem/permissions. |
| Process model | Pipelines, subshells, signals, exit status. | Runtime tests, not just `-n`. |
| Policy/security | Executable path, permissions, trusted data. | Code review and threat model. |

A script can **parse under `dash`** yet still fail if it relies on how `echo -e` or `readlink -f` behaves. Therefore, syntax is only **one verification pass**.

## 5. `/bin/sh` is not an alias for Bash

Across different systems, `/bin/sh` can be a shell such as:

- `dash` on many Debian/Ubuntu systems.
- BusyBox `ash` in minimal environments.
- Bash running in an OS-configured compatibility mode.
- Another shell adhering to some level of POSIX.

**Never modify the `/bin/sh` symlink to make a script run.** If a script requires Bash, declare Bash explicitly or invoke Bash specifically. Changing the system-wide default shell can break OS scripts and other applications.

### Good contracts

If the script uses only POSIX sh:

```sh
#!/bin/sh
```

If the script deliberately requires Bash:

```bash
#!/usr/bin/env bash
```

`/usr/bin/env bash` depends on `env` and finding Bash on `PATH`; it does not pin a specific version or a verified executable. In environments requiring strict provenance, use a deployment-managed interpreter path.

## 6. Shebang only applies under the right invocation path

Given a file:

```sh
#!/usr/bin/env bash
echo "Hello"
```

The invocation method can change the interpreter:

| Invocation | Interpreter normally chosen by |
| --- | --- |
| `./script.sh` | Shebang, when the OS applies script execution and the file has execute permission. |
| `bash script.sh` | **Bash chosen by the caller**, regardless of shebang. |
| `sh script.sh` | **`sh` chosen by the caller**, even if the shebang says Bash. |
| `. ./script.sh` | **Current shell** reads/sources the file; shebang is just a comment in shell syntax. |
| `source ./script.sh` | Shell syntax supporting `source`, normally loaded into the current shell. |

Thus, a CI job configured with:

```text
shell: sh
command: sh ./script.sh
```

can cause a Bash-only script to fail, despite `#!/usr/bin/env bash` on line 1.

### Review rule

Verify the **exact production invocation**, not just the shebang line. For scripts that are sourced, the dialect must match the sourcing shell.

## 7. `bash --posix` does not replace testing with `dash`

Bash has a POSIX mode to adjust certain behaviors closer to POSIX:

```sh
bash --posix script.sh
```

Yet **Bash is still Bash**, with its parser and many extensions potentially still available. Likewise, when Bash is invoked as `sh`, it may change startup/behavior without turning into `dash`.

### Conclusion

- `bash -n`: checks Bash syntax.
- `bash --posix -n`: checks how Bash parses in POSIX mode.
- `dash -n`: checks syntax using **dash**, if available.
- `busybox sh -n`: a syntax check on BusyBox ash if the build/version supports it.
- `sh -n`: only checks whatever shell is named `sh` on the **current machine**.

No single parse check replaces runtime tests across **every shell in the target set**.

## 8. Distinguishing parse errors from runtime errors

Some Bash extensions cause other shells to **fail at parse time**, for example:

```bash
items=("one" "two")
```

On `dash`, this can report a syntax error at `(`.

Other constructs can be parsed by another shell as an **ordinary command name** but fail at runtime:

```bash
[[ "$name" == "ready" ]]
```

A shell without a `[[` builtin may report `[[ : not found` or a corresponding error. Some other shells also support `[[` with their own semantics.

### Consequences

- `sh -n` only checks **parseability**.
- A script passing `sh -n` can still invoke a nonexistent builtin/option.
- Pattern-based static analysis cannot trace every runtime branch.
- Tests must execute inputs exercising real conditional branches.

## 9. Quick-reference table of constructs outside the POSIX sh baseline

| Construct in script | Common meaning | Risk when targeting POSIX sh |
| --- | --- | --- |
| `[[ expression ]]` | Extended conditional syntax. | Support cannot be assumed. |
| `(( expression ))` | Arithmetic command. | Not portable arithmetic syntax in this form. |
| `for ((init;test;step))` | C-style loop. | Other shell parsers may report an error. |
| `array=(a b)` | Bash indexed array. | POSIX sh has no Bash-style arrays. |
| `declare -A map` | Bash associative array. | Support cannot be assumed. |
| `<<< "$value"` | Here-string. | Outside common POSIX sh target. |
| `<(command)` | Process substitution. | Support cannot be assumed. |
| `${x//old/new}` | Global string replacement. | Not part of baseline POSIX parameter expansion. |
| `${x:2:3}` | Substring extraction. | Support cannot be assumed. |
| `${x,,}` | Case conversion. | Support cannot be assumed. |
| `source file` | Load script in current shell. | Use `.` for POSIX sh. |
| `function name { ... }` | Bash/ksh-style function definition. | Use `name() { ...; }`. |
| `mapfile -t a` | Read lines into array. | Bash builtin, no direct POSIX equivalent. |
| `shopt -s nullglob` | Change Bash globbing policy. | Not a POSIX builtin. |
| `[[ $x =~ regex ]]` | Regex match. | No POSIX `[[ =~ ]]`. |
| `$BASH_SOURCE` | Script source path in Bash. | No universal POSIX variable equivalent. |
| `${PIPESTATUS[@]}` | Pipeline stage statuses in Bash. | No such array in POSIX sh baseline. |
| `read -d ''` | Read up to NUL in Bash. | Not a POSIX `read` option. |

**Do not assume these features are "Bash-only across the entire universe"**: ksh, zsh, or other shells may offer similar extensions. The accurate conclusion is that **they are outside the stated POSIX sh contract**, so they must be reviewed if the target does not guarantee support.

## 10. `[[ ... ]]` vs. `[ ... ]`

Bash:

```bash
if [[ -f "$file" && -r "$file" ]]; then
    printf 'readable file\n'
fi
```

A POSIX sh equivalent:

```sh
if [ -f "$file" ] && [ -r "$file" ]; then
    printf 'readable file\n'
fi
```

### Key differences

- `[[ ... ]]` is a conditional construct with its own expansion rules; do not convert it merely by **removing one `[`** and keeping everything inside.
- POSIX `[ ... ]` is the bracket form of `test`; spaces around `[` and `]` are mandatory.
- Using `-a` and `-o` inside a single `[` for complex expressions can be unportable/hard to read; chain `[ ... ]` commands with `&&`/`||`.
- Always quote string expansions inside `[ ... ]`, especially with empty strings or spaces.
- `[[ $x == pattern ]]` has pattern-matching semantics not equivalent to `[ "$x" = "$y" ]`.

**The right conversion depends on the comparison operation**, not just bracket formatting.

## 11. String comparison uses `=`, not `==`

Commonly seen in Bash:

```bash
if [[ "$state" == "ready" ]]; then
    printf 'ready\n'
fi
```

POSIX sh:

```sh
if [ "$state" = "ready" ]; then
    printf 'ready\n'
fi
```

`=` is the POSIX `test` string-equality operator. `==` may be accepted as an extension by some shells/test implementations, but **should not be used when the target requires baseline POSIX syntax**.

### Order and quoting

```sh
[ "$state" = "ready" ]
```

reads clearly even if `$state` is empty or contains spaces. `[` may be a builtin or external executable, and must obey its argument rules. Never rely on token count after an **unquoted expansion**.

## 12. Numeric comparisons use `-eq`, `-lt`, `-ge`

Bash:

```bash
if (( count >= 3 )); then
    printf 'enough\n'
fi
```

POSIX sh:

```sh
if [ "$count" -ge 3 ]; then
    printf 'enough\n'
fi
```

### Data validation required

If `count` may be empty or non-integer, `test` may raise an error. Simple validation example:

```sh
case $count in
    '' | *[!0-9]*)
        printf 'count must be a nonnegative integer\n' >&2
        exit 2
        ;;
esac
```

This check does not itself handle overflow or all shell integer limits. Define an explicit numeric input contract instead of letting arithmetic expressions process arbitrary text.

## 13. Pattern matching: `case` instead of `[[ x == glob ]]`

In Bash:

```bash
if [[ $file == *.csv ]]; then
    printf 'csv\n'
fi
```

In POSIX sh:

```sh
case $file in
    *.csv) printf 'csv\n' ;;
    *)     printf 'other\n' ;;
esac
```

`case` uses shell patterns, **not regular expressions**. In a pattern, `*` matches character sequences per shell globbing rules; do not assume `.` and `*` have regex meaning.

### Value of `case`

- Needs no external process.
- Evaluates input as a single value.
- Supports readable multi-branch dispatch.
- Suits classifying extensions, prefixes, or enum values.
- Appropriate for replacing many `[[ ... ]]` uses when targeting POSIX sh.

If true regular expressions are needed, evaluate appropriate data tools and the portability of `grep`, `awk`, or a programming runtime.

## 14. `=~` and `BASH_REMATCH` are not in the POSIX sh baseline

In Bash:

```bash
if [[ $version =~ ^[0-9]+\.[0-9]+$ ]]; then
    printf 'matches\n'
fi
```

To implement the logic in POSIX sh, you can use:

- `case` if expressible as a glob.
- `grep -E` using POSIX extended regular expressions when regex matching is required.
- `awk` following verified regex rules.
- A program parser instead of string regex when the data has a schema.

POSIX utility example:

```sh
if printf '%s\n' "$version" |
   grep -Eq '^[0-9]+\.[0-9]+$'; then
    printf 'matches\n'
fi
```

### Limitations

- This is a **pipeline invoking an external utility**, no longer pure builtins.
- `grep` exit codes must distinguish match/nomatch/error if used in critical logic.
- For values containing newlines, line-anchored regexes can yield different results than **whole-string** validation.
- Locale and regex dialect can affect matching.
- `BASH_REMATCH` captures have no direct counterpart in POSIX sh.

Do not write a "Bash-like" regex and assume every engine interprets it identically.

## 15. `(( ... ))` and `$(( ... ))` are two distinct cases

The Bash arithmetic command:

```bash
(( n += 1 ))
```

is not mandatory POSIX sh syntax.

In POSIX sh, **arithmetic expansion** is supported:

```sh
n=$((n + 1))
```

### Beware of exit status

In Bash, `(( expression ))` has exit status **0 when the expression evaluates nonzero**, and **1 when it evaluates to 0**. For example:

```bash
n=0
(( n++ ))
```

can return status 1 even though the increment occurred. With `set -e`, using it as a standalone command can cause unexpected script exit.

Assigning with `$((...))` clearly expresses the intent to update a value:

```sh
n=$((n + 1))
```

You still need to consider integer ranges and overflow behavior of the target shell.

## 16. `for ((...))` and `while` loops

Bash:

```bash
for ((i = 0; i < 3; i++)); do
    printf '%s\n' "$i"
done
```

POSIX sh:

```sh
i=0

while [ "$i" -lt 3 ]; do
    printf '%s\n' "$i"
    i=$((i + 1))
done
```

### Why not use `{0..2}` instead?

Sequence brace expansion is also **not guaranteed in a POSIX sh target**. Switching from a C-style loop to brace expansion may simply trade **one Bash extension for another**.

Target compatibility and clarity matter more than shaving a couple of lines.

## 17. Brace expansion differs from pathname globbing

Bash:

```bash
printf '%s\n' file-{a,b}.txt
```

can produce two words `file-a.txt` and `file-b.txt` via **brace expansion**, whether or not the corresponding files exist.

POSIX sh does not require this expansion. Another shell may preserve the literal `{a,b}`.

### Clear alternative

```sh
printf '%s\n' file-a.txt file-b.txt
```

For computed lists, use loops or structured input data. Do not confuse:

- `{a,b}`: Bash brace expansion.
- `*.txt`: shell pathname globbing.
- `case ... in *.txt)`: pattern match.
- `[ab]`: character class in a glob.

These are **different syntactic mechanisms** with different expansion timings.

## 18. Indexed arrays: the clearest sign of Bash

Bash:

```bash
files=("a b.txt" "report.csv")
printf '%s\n' "${files[@]}"
```

POSIX sh lacks this kind of indexed array.

### When an argument list is needed in POSIX sh

Use **positional parameters**:

```sh
set -- "a b.txt" "report.csv"

for file do
    printf 'file=<%s>\n' "$file"
done
```

`for file do ... done` iterates over the shell/function's positional parameters; you can write `for file in "$@"; do ...; done` explicitly for readability.

### Limitations

- `set --` replaces the current scope's positional parameters.
- There is no random-access operation equivalent to `${files[3]}`.
- It is not a map structure.
- For large datasets, argument length/size and memory must be considered.

**Never turn a list of arbitrary filenames into a space-delimited string.** Doing so breaks boundaries on names containing spaces or newlines.

## 19. Appending to a list using positional parameters

Inside a POSIX sh function:

```sh
print_records() {
    set -- "first item"

    set -- "$@" "second item"
    set -- "$@" "third item"

    for item do
        printf 'item=%s\n' "$item"
    done
}

print_records
```

Preserving `"$@"` keeps **one argument per element**.

### Never blindly replace `"$@"` with `$*`

- `"$@"` expands to each separate positional parameter.
- `"$*"` inside double quotes normally joins them into a single word using the separator character.
- Unquoted `$@` and `$*` are subject to field splitting and pathname expansion.
- In portable shell scripts, `"$@"` is essential when forwarding arguments.

If large data structures or random access are required, consider **keeping Bash as a dependency** or using another programming language.

## 20. Associative arrays and Bash version requirements

Bash:

```bash
declare -A status_by_name=()
status_by_name[alpha]=ready
status_by_name[beta]=pending

printf '%s\n' "${status_by_name[alpha]}"
```

Bash associative array support requires suitable Bash versions (Bash 4 and above). An environment having Bash **does not guarantee** the feature if the version is older.

### When targeting POSIX sh

- For small key sets, use an explicit `case`.
- For larger structured data, use a standard file format and an appropriate parser.
- For dynamic maps, a language with native dictionaries/hashmaps is usually simpler.
- Avoid writing ad-hoc `"key=value"` parsers without defining escaping, newlines, and duplicate keys.

**Do not try to reimplement a full hashmap in shell if the contract permits calling Python/Go/Java**; portability includes maintainability.

## 21. `${var//old/new}` and string replacement expansions

Bash:

```bash
result=${text//-/_}
```

can replace every `-` with `_` using Bash pattern-replacement rules. This syntax **is not part of the POSIX parameter expansion baseline**.

### Related POSIX parameter operations (not equivalent)

```sh
${name:-default}
${name:=default}
${name:+alternate}
${name:?message}
${name#pattern}
${name##pattern}
${name%pattern}
${name%%pattern}
```

POSIX pattern prefix/suffix trimming **does not provide Bash-like global replacement**.

### Right choices

- For simple cases, use `case` or change the data structure.
- If line-based text character replacement is needed, use `sed` with full escaping or a dedicated string API.
- If data contains newlines or arbitrary bytes, define the encoding/protocol.
- Never replace `${x//...}` with a `sed` command dynamically interpolating regex from untrusted input.

## 22. `${var:offset:length}` is not portable substring slicing

Bash:

```bash
part=${token:2:3}
```

is outside the POSIX sh baseline.

Options to consider in POSIX sh:

- `${token#prefix}` / `${token%pattern}` when the semantics are stripping a **well-structured** prefix/suffix.
- `cut` if the data consists of text lines and char/byte positions are fixed.
- `awk` or a runtime library if substring slicing with Unicode is needed.
- Keep Bash when offset/slicing is central and the version is pinned.

### Note on Unicode

Slicing by **byte**, **code point**, or **user-perceived character** are three different problems. Shell parameter length and `cut` may depend on locale/implementation. Do not use an ASCII snippet to claim correct handling of Vietnamese text with combining marks.

## 23. `${var,,}` and case conversion

Bash:

```bash
lower=${name,,}
upper=${name^^}
```

are Bash parameter transformations, not POSIX sh baseline.

A commonly available alternative is an external utility:

```sh
lower=$(printf '%s' "$name" | tr '[:upper:]' '[:lower:]')
```

### Limitations

- `tr` behavior depends on locale and implementation.
- Does not automatically guarantee proper Unicode case folding across all languages.
- Command substitution strips trailing newlines from output.
- If input has NUL bytes, shell variables cannot hold them.
- For multilingual business data, use a proper Unicode library.

**Portability at the shell syntax level is not enough to prove text-processing correctness.**

## 24. Indirect expansion and reflection

Bash allows:

```bash
var_name=APP_MODE
value=${!var_name}
```

to retrieve the value of the variable whose name is stored in `var_name`. This syntax is not in the POSIX sh baseline.

### Options

- For a small set of fields, an explicit `case` mapping.
- Pass the needed value directly instead of constructing dynamic variable names.
- Use a programming language's environment map if a dictionary is needed.
- If Bash must be kept, restrict variable names and assess risk for untrusted inputs.

Never use:

```sh
eval "value=\$$var_name"
```

as a "simple" portable conversion. `eval` turns a string into **shell source code**, widening the command injection surface and being unsuitable for user-derived names.

## 25. Here-string `<<<` and supplying stdin

Bash:

```bash
read -r value <<< "$text"
```

uses a here-string, which is not in the POSIX sh baseline.

A POSIX sh pattern can be:

```sh
printf '%s\n' "$text" | some_program
```

**However, it is not a 1:1 replacement in all cases**:

- A pipeline can run components in a subshell, meaning variables modified in `read` do not persist in the parent scope.
- `printf '%s\n'` deliberately appends a newline.
- `read` processes one line, with IFS/EOF semantics.
- Bash here-strings also have their own data/newline feeding rules.
- For arbitrary binary data, shell variables are not NUL-safe channels.

If you need to read a line into a **current shell variable** portably, design a file/redirection source or another API rather than mechanically replacing a here-string with a pipe.

## 26. Process substitution `<(...)` and `>(...)`

Bash supports:

```bash
diff <(sort file-a.txt) <(sort file-b.txt)
```

This is **process substitution**, not in the POSIX sh baseline. It may use named pipes or file-descriptor paths depending on the platform.

### Choosing alternatives

- If the tool accepts stdin and there is only one stream, a pipeline may work.
- If two input files are needed, create **two controlled temp files** then invoke the tool.
- For sensitive data, verify temp directory, permissions, cleanup, and producer process lifecycle.
- With multiple stages, check the exit statuses of **the producers**, not just the final command.
- Never hard-code `/tmp/shared-name`, which invites races or symlink attacks.

**Process substitution is not merely shorthand; it has lifecycle/I/O semantics**. When removing it, examine behavioral changes.

## 27. Here-documents are portable shell syntax under suitable targets

A POSIX here-document:

```sh
cat <<'END_TEXT'
Here $HOME is literal because the delimiter is quoted.
A&B is here-document data.
END_TEXT
```

### Points to distinguish

- `<<'END_TEXT'` keeps the here-document body free from shell parameter/command/arithmetic expansion per delimiter-quoting rules.
- `<<END_TEXT` allows certain expansions inside the body.
- `<<-` strips **leading tabs** by definition, not arbitrary spaces.
- The delimiter must appear in the exact position; an identical standalone line in the data terminates input early.
- A here-document is still **source code embedded in the script**, not an arbitrary-byte data-preserving API.

It is a good solution for **static text/script blocks**, not a reason to interpolate user data into shell code.

## 28. `source` and the dot operator `.`

In Bash:

```bash
source ./settings.sh
```

normally loads the file in the **current shell**.

POSIX sh supports the dot operator:

```sh
. ./settings.sh
```

### Things to remember

- `. ./settings.sh` can modify variables, functions, options, and cwd of the current shell.
- **File contents are executed as code**, not passively parsed as key/value data.
- If the path lacks `/`, PATH lookup behavior may differ across shells.
- Use an explicit path containing a slash when you do not want PATH search.
- Never source files controlled by untrusted users.
- The sourced `.sh` file must use a dialect supported by the **sourcing shell**.

A file containing Bash arrays does not become portable simply by changing `source` to `.`.

## 29. Function definitions: avoid the `function` keyword

Bash allows:

```bash
function greet {
    printf 'Hello\n'
}
```

POSIX sh:

```sh
greet() {
    printf 'Hello\n'
}
```

### Notes

- Function names must obey target shell syntax.
- Never use a reserved word as a function name.
- Variable scoping and positional parameter behavior on function calls must be checked per shell.
- `return` returns a status from a function or dot-sourced file in supported contexts.
- Calling an external command inside a function updates `$?`; capture statuses promptly.
- Avoid the `function` keyword unless the target guarantees the extension.

**Removing the `function` keyword is the easy step; managing variables inside is usually the hard part.**

## 30. `local` is widespread but should not be assumed in POSIX sh baseline

Bash:

```bash
greet() {
    local message=$1
    printf '%s\n' "$message"
}
```

Many shells beyond Bash also support `local`, yet **do not assume every `/bin/sh` target supports identical semantics**.

### Approaches without relying on `local`

- Pass arguments via function positional parameters.
- Use a subshell when side effects must be isolated:

```sh
show_value() (
    value=$1
    printf '%s\n' "$value"
)
```

The subshell function body `name() ( ... )` may be supported in POSIX shells, though for maximum clarity use braces with a subshell inside the function body:

```sh
show_value() {
    (
        value=$1
        printf '%s\n' "$value"
    )
}
```

**Limitation:** A subshell cannot return variable changes to the caller; this is a major difference that may fit or violate your contract. Do not convert every function to a subshell just to avoid `local` if parent shell state updates are needed.

## 31. `declare`, `typeset`, `readonly`, and `export`

Bash:

```bash
declare -i count=0
declare -A map
typeset -a values
```

are not general declaration commands in the POSIX sh baseline.

More portable shell constructs for simple cases:

```sh
name=example
readonly name
export APP_MODE=production
```

### Caution

- `readonly` and `export` are shell builtins, but combining assignment, scope, and error behavior must match the target.
- `declare -i` has integer-assignment semantics that `readonly` cannot replace.
- `declare -A` has no POSIX map equivalent.
- `typeset` exists in several shells with inconsistent options/semantics.
- Bash `declare` inside a function has local-scoping behavior to be aware of, unlike global assignment.

**Never refactor by 1:1 builtin renaming if the underlying data semantics differ.**

## 32. Portable `read`: use `IFS= read -r`

A POSIX shell pattern for reading text lines:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'line=<%s>\n' "$line"
done < input.txt
```

### Why is this pattern useful?

- `IFS=` avoids stripping leading/trailing whitespace via default field splitting.
- `-r` prevents `read` from treating backslashes as escape characters.
- `|| [ -n "$line" ]` handles a final line without a trailing newline, per contract.
- Redirecting on **the entire while loop** avoids a pipeline subshell losing updated variables.

### Limitations

- `input.txt` is an illustrative static path; for dynamic paths, quote and validate.
- Shell variables cannot store NUL bytes.
- Newline serves as record delimiter, so records containing newlines cannot be represented without another framing.
- `read -r` does not support all Bash `read` options.

## 33. `read` options to recognize

Bash supports options such as:

```bash
read -p "Name: " name
read -t 5 answer
read -n 1 key
read -a fields
read -d '' item
```

Do not assume they exist or share semantics across every POSIX sh target.

### Simple prompt replacement pattern

```sh
printf 'Name: ' >&2

if IFS= read -r name; then
    printf 'Hello, %s\n' "$name"
else
    printf 'No input received\n' >&2
    exit 1
fi
```

### No universal drop-in for every option

- Input timeouts require utility/API/runtime support, not every `read`.
- Reading until a NUL byte is difficult within shell variables.
- Reading a single keystroke in an interactive terminal may require terminal mode handling.
- Splitting CSV/JSON fields should not rely on `read -a` with IFS if escaping/quoting exists.

For complex business data, a dedicated data-processing language is usually better than forcing POSIX sh.

## 34. `mapfile`/`readarray` and the filenames problem

Bash:

```bash
mapfile -t lines < file.txt
```

reads lines into an array, which is not a POSIX sh builtin.

### If only sequential processing is needed

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf '%s\n' "$line"
done < file.txt
```

This does not create a random-access list. For records containing newlines or binary data, another protocol is required.

### Never use `for f in $(find ...)`

Command substitution and word splitting break filenames with spaces, tabs, or newlines; pathname expansion can further corrupt the list.

For arbitrary filenames, consider filesystem APIs in Python/Go or a NUL-delimited mechanism when **all target tools support it**. `find -print0`/`xargs -0` are often useful, though they should not be assumed mandatory on every legacy POSIX system.

## 35. `echo -e` and `printf`: common portability errors

Some scripts write:

```sh
echo -e "line1\nline2"
```

Handling of `-e`, `-n`, and backslashes by `echo` differs across shells and implementations. When output must be exact, prefer:

```sh
printf 'line1\nline2\n'
```

When printing arbitrary data:

```sh
printf '%s\n' "$value"
```

**Never write**:

```sh
printf "$value"
```

because the input gets interpreted as a **format string**.

### Beware of Bash `%q`

In Bash:

```bash
printf '%q\n' "$value"
```

prints a shell-quoted representation. `%q` is not in the POSIX `printf` baseline. Even output valid for Bash is not necessarily valid for CMD/PowerShell or another remote shell.

## 36. ANSI-C quoting `$'...'`

Bash supports:

```bash
message=$'first\nsecond'
```

to interpret escape sequences inside string literals. Do not assume this syntax is supported by **every shell in your target set**, even if newer standard editions/shells have adopted similar features.

A common portable alternative is:

```sh
message=$(printf 'first\nsecond')
```

yet it is **not completely equivalent**: command substitution strips trailing newlines; if a trailing newline must be preserved, use a different design.

### Lesson

Any syntax conversion must verify **output semantics**. Never replace an extension with `$(...)` while overlooking lost newlines, NULs, or exit statuses.

## 37. Bash globbing: `nullglob`, `failglob`, `globstar`

Bash provides:

```bash
shopt -s nullglob
shopt -s globstar
```

and globbing features like extended patterns when `extglob` is enabled.

POSIX shells are not required to have `shopt` or identical glob semantics.

### Key differences

- Default POSIX-style unmatched globs normally **keep the literal pattern**.
- `nullglob` turns an unmatched pattern into **zero words**.
- `failglob` turns an unmatched pattern into an error.
- `globstar` alters `**` semantics per configuration.
- Extended glob syntax may require enabling the option **before the shell parses** a function or body, not just before running the line.
- Other shells may offer glob features with different default settings.

**Never rely on unmatched glob results** without testing the target.

## 38. Handling unmatched globs in POSIX sh

Suppose you need to iterate `.log` files in a directory:

```sh
for file in "$dir"/*.log; do
    [ -f "$file" ] || continue
    printf 'log=<%s>\n' "$file"
done
```

### Explanation

- `"$dir"` is quoted so the directory part is not split.
- `*.log` is left unquoted in source because pathname expansion is intentional.
- If nothing matches, many POSIX shells preserve the literal pattern; `[ -f "$file" ]` skips it.
- If a directory happens to be named `.log`, `-f` skips it; if all entries are wanted, choose a different test.
- This does not handle arbitrary filenames if untrusted directories introduce symlinks/races/permission restrictions; check policy.

Do not use `ls "$dir"/*.log` and parse output to iterate filenames with spaces/newlines.

## 39. Extended globs and syntax that can fail at parse time

In Bash, extended patterns such as:

```text
@(red|blue)
!(tmp)
+(item)
```

can be used when `extglob` is supported and enabled.

For a POSIX sh target, `(`, `)`, or `|` in these positions may be treated by the parser as **shell syntax**, not patterns.

### Portable options

- Use `case` branches:

```sh
case $color in
    red | blue) printf 'accepted\n' ;;
    *)          printf 'rejected\n' ;;
esac
```

- For complex logic, use an appropriate parser/pattern engine.
- Do not treat `extglob` and regular expressions as the same pattern language.

Putting an extended glob into an unsupported shell can make the script fail at **parse time**, before any feature-detection check runs.

## 40. `pipefail`: define by shell/version set

In Bash:

```bash
set -o pipefail
```

changes how overall pipeline exit status is determined when an earlier stage fails.

**Important:** Support and semantics of `pipefail` differ across shells/versions/standards. Some modern shells support it, while some POSIX sh deployments do not or lack it in older builds. Thus, if the target is "run on `/bin/sh` across specified environments," **never assume `set -o pipefail` always works** simply because Bash has it.

### Two ways to structure

1. If **Bash is guaranteed**: use `set -o pipefail` where appropriate and inspect statuses properly.
2. If portable sh is required: avoid critical pipelines with multiple failure points; run stages separately with checks and managed temp files, or capture statuses via another application mechanism.

**Never ignore a producer failure just because the final command emitted output.**

## 41. Pipelines and subshells: variables can "vanish"

A pattern:

```sh
count=0
producer | while IFS= read -r line; do
    count=$((count + 1))
done

printf 'count=%s\n' "$count"
```

Results can vary by shell/optimization: many shells run the loop in a **subshell**, leaving `count` as `0` in the parent.

Bash has options/conditions like `lastpipe` that alter some cases, but **never rely on it when aiming for portable sh**.

### Pattern reading a file via direct redirection

```sh
count=0

while IFS= read -r line || [ -n "$line" ]; do
    count=$((count + 1))
done < input.txt

printf 'count=%s\n' "$count"
```

With no pipeline wrapping the loop, under normal conditions the variable updates in the shell executing the loop.

### For non-file producers

Design the protocol and how producer status is collected. Switching to process substitution just to preserve a variable goes back to a Bash extension.

## 42. `PIPESTATUS` is Bash-specific state

In Bash:

```bash
producer | consumer
printf 'stage statuses: %s\n' "${PIPESTATUS[*]}"
```

**The snippet above contains a latent logic bug:** `PIPESTATUS` is updated after every foreground pipeline/command; running `printf` before snapshotting can still capture the array during expansion, or intervening commands will overwrite it.

### Proper Bash pattern

```bash
producer | consumer
statuses=("${PIPESTATUS[@]}")

printf 'producer=%s consumer=%s\n' \
    "${statuses[0]}" "${statuses[1]}"
```

This is **Bash** code, not POSIX sh.

If the target lacks `PIPESTATUS`, you cannot replace it with `$?` and expect every stage's status. `$?` is a single number reflecting the pipeline according to shell/option rules, not an array of stage statuses.

## 43. Bash redirection shortcuts

Bash supports shortcuts such as:

```bash
command &> combined.log
command &>> combined.log
command 2>&1 | consumer
```

In baseline POSIX sh, the explicit way to redirect both stdout and stderr to the same file is:

```sh
command > combined.log 2>&1
```

To append:

```sh
command >> combined.log 2>&1
```

### Why does order matter?

```sh
command 2>&1 > output.txt
```

is not equivalent to:

```sh
command > output.txt 2>&1
```

The shell processes redirections left-to-right; stdout/stderr can end up at different destinations. This is a **semantic issue**, not merely syntax compatibility.

Bash also has `|&` to pipe both stdout and stderr; in POSIX shell, you can use:

```sh
command 2>&1 | consumer
```

However, verify status handling and stream-merging semantics as part of the contract.

## 44. `select`, `coproc`, and interactive helpers

Bash and some other shells support:

```bash
select choice in one two three; do
    printf 'selected=%s\n' "$choice"
    break
done
```

or `coproc` for communicating with a background process via file descriptors.

These features **are not part of the minimal POSIX sh baseline**.

### When porting code

- For very simple menus, use `printf` + `read` + `case`.
- For interactive protocols, consider an application runtime with proper I/O APIs.
- For complex coprocesses/IPC, use pipes/sockets/process APIs supported by the target.
- Never hard-code fixed FIFOs in `/tmp` without ownership, cleanup, and locking.
- Never assume a terminal is available in CI.

**Keeping Bash or moving to a suitable language** can be safer and more maintainable than rewriting a coprocess with obscure shell tricks.

## 45. `wait -n`, `read -t`, and `timeout` are three different things

In Bash, `wait -n` waits for an eligible child to finish per the Bash version's semantics. `read -t` adds an input timeout, which is not in the POSIX `read` baseline.

Meanwhile:

```sh
timeout 10 command
```

is normally an **external utility** (e.g., GNU coreutils), not Bash syntax. It is not installed by default on every macOS/BSD image.

### Lesson

A command that looks like a "shell builtin" may actually be an external program. Checking:

```sh
command -v timeout
```

only tells you how the command resolves in the current shell, not whether it is portable or trusted.

When timeout/parallel orchestration is critical, use scheduler/runtime APIs appropriate for the target set.

## 46. Traps and Bash-specific events

POSIX sh provides `trap` for signals and specific standard conditions. Bash adds traps/behaviors such as `ERR`, `DEBUG`, and `RETURN` with specific rules, plus options affecting inheritance.

### Do not write as if every shell behaves like Bash

```bash
trap 'printf "failed\n" >&2' ERR
```

is not part of a universal portable POSIX sh contract across all targets.

A POSIX-style cleanup:

```sh
cleanup() {
    rc=$?
    trap - 0
    printf 'cleanup (rc=%s)\n' "$rc" >&2
    exit "$rc"
}

trap 'cleanup' 0
```

This is an **illustrative skeleton** that does not yet clean real files. In production, cleanup must delete only resources created within controlled areas; never delete published output or touch unvalidated paths.

### Signals and crashes

No trap runs when a process receives `SIGKILL` or loses power. Trap portability is also a **lifecycle issue**, not just syntax.

## 47. `set -e` is not a portable solution for all errors

The syntax:

```sh
set -e
```

exists in POSIX shells, but **`errexit` behavior across many control-flow constructs is complex** and varies between shells.

Example:

```sh
set -e
do_work
rc=$?
```

may never reach capturing `rc` when `do_work` fails.

### Explicit pattern

```sh
if do_work; then
    rc=0
else
    rc=$?
fi
```

`do_work` here is a placeholder for a real task. The `if` pattern allows deliberate status handling, though functions and substitutions **inside** `do_work` still require careful design.

Do not treat adding `set -euo pipefail` to `#!/bin/sh` as a universal recipe: `pipefail` is absent on some targets, and `-e`/`-u` semantics require testing.

## 48. `$BASH_SOURCE` and locating the script directory

In Bash:

```bash
script_dir=${BASH_SOURCE[0]}
```

relies on a **Bash array variable**, absent from the POSIX sh baseline.

A POSIX-style pattern commonly used when a script is **executed as a file** derives from `$0`, but `$0` can be:

- A relative path.
- A command name resolved via PATH.
- A name set by the caller.
- Different when code is dot-sourced.
- Not reflective of actual symlink targets.

### Conclusion

There is no portable one-line POSIX sh formula guaranteed to always locate the **real physical source file directory** across all invocation methods, symlinks, and shell sourcing. Instead:

- Define clearly whether the script is **executed** or **sourced**.
- If data files are program inputs, let the caller pass their paths.
- If deployment co-locates scripts and data, supply the absolute directory from the launcher/config.
- If complex symlink resolution is needed, use a runtime path API.
- Never replace `$BASH_SOURCE` with `$0` and claim full equivalence.

## 49. Bash-specific variables to watch for

Names that commonly signal a Bash dependency or features outside the POSIX sh baseline:

```text
BASH_VERSION
BASH_VERSINFO
BASH_SOURCE
BASH_LINENO
FUNCNAME
BASH_REMATCH
BASHPID
PIPESTATUS
BASHOPTS
SHELLOPTS
EPOCHSECONDS
```

### Important warnings

- Not every variable exists in every Bash version.
- Other shells may define similar variables with different meanings.
- `LINENO`, `RANDOM`, and some familiar names have varied histories/standardization; do not classify solely by name.
- The presence of `BASH_VERSION` in the environment does not prove the script is **being executed by Bash** if a variable was inherited or arbitrarily assigned.
- `$0` does not let you reliably infer the interpreter.

If Bash is required, **invoke Bash deliberately and check needed features**, rather than using variable names as security proof.

## 50. Feature detection must run before unsupported syntax

A script starting with:

```sh
if command -v bash >/dev/null 2>&1; then
    # ...
fi
```

does not make Bash-only syntax **outside** or even inside the branch portable.

If the `/bin/sh` parser encounters:

```bash
files=("a" "b")
```

before executing the branch condition, it can fail with a syntax error, so checking "is Bash available?" does not help.

### Proper structure

1. **Small POSIX sh launcher**, containing only target-supported syntax.
2. The launcher selects Bash if permitted and a trusted executable is found.
3. The launcher **execs a separate Bash script** (packaged as its own file).
4. The Bash script has its own shebang, version requirement, and tests.

Conceptual example:

```sh
#!/bin/sh

if ! command -v bash >/dev/null 2>&1; then
    printf 'Bash is required but not available\n' >&2
    exit 127
fi

exec bash /opt/myapp/run-bash.sh "$@"
```

`/opt/myapp/run-bash.sh` is an **installed project file**, not a file to create in the lab. For targets lacking Bash, another choice is to fail early and report the requirement rather than attempting to parse Bash code inside `sh`.

## 51. External utilities: a separate failure class from Bash extensions

A `#!/bin/sh` script can still be unportable because utilities differ:

| Command/option | Common issue | Approach |
| --- | --- | --- |
| `sed -i` | GNU/BSD differ on backup suffix syntax. | Use temp + transform + atomic publication per policy. |
| `grep -P` | Perl-compatible regex is missing from some `grep` builds. | Use `grep -E` if sufficient, or a runtime regex with a contract. |
| `find -printf` | GNU find extension. | Use `find -exec`/API with an appropriate format. |
| `readlink -f` | Behavior not consistent by default on macOS/BSD. | Use a runtime path API or test the implementation. |
| `stat -c` | GNU/BSD use different options/formats. | Write a version-checked OS adapter. |
| `date -d` | GNU date option. | Use a runtime date/time library. |
| `xargs -r` | Not a universally supported option. | Choose a contracted empty-input handling method. |
| `sort -V` | Version sort is an extension on many systems. | Use a version comparison library. |
| `mktemp -d` | Common, though not guaranteed in every minimal POSIX sh set. | Verify utility in contract/deployment. |
| `timeout` | Present on many Linux systems, not default on all macOS setups. | Use an appropriate scheduler/runtime timeout. |

**Do not lump everything together as "Bash-only."** Accurate classification fixes the right layer: change shell grammar, add a GNU utility dependency, or write a portable utility adapter.

## 52. `sed -i`: example of a command that parses cleanly yet isn't portable

A line:

```sh
sed -i 's/old/new/g' config.txt
```

can **parse perfectly** in `dash`, because the sh parser only sees an executable with arguments. Yet how `-i` handles suffixes and arguments differs between GNU and BSD implementations.

### When editing critical files

- Read content via a format-aware parser API.
- Write new output into a program-owned temporary file.
- Validate before replacing.
- Use filesystem-appropriate publish/replace semantics.
- Preserve owner/mode/ACL if required by the contract.
- Manage concurrency and rollback.
- Never treat `sed -i` as a safe transaction.

`sh -n` cannot detect this discrepancy because it **does not check `sed` semantics**.

## 53. `echo`, `test`, and `printf` also need behavioral testing

Even when a utility/builtin name is in POSIX, differences remain:

- `echo`: `-n`, backslashes, and option handling are inconsistent across environments.
- `test`/`[`: fails on empty unquoted arguments, differs with extensions such as `==`.
- `printf`: keep format fixed, use `%s` for data, verify `%b` and encoding per contract.
- `command -v`: may return alias/function/builtin, not just a binary file path.
- `read`: IFS, backslashes, EOF, and shell variable limits.
- `trap`: signal names, EXIT behavior, and cleanup lifecycle.

### Principle

**Having a name in the standard does not mean every usage pattern is safe.** Test options, operands, data shapes, and exit statuses on target shells.

## 54. A self-contained sample POSIX sh script

This example accepts a label and reads text lines from stdin. It **touches no files**, making it lab-safe:

```sh
#!/bin/sh
set -u

usage() {
    printf 'Usage: %s LABEL\n' "$0" >&2
    exit 2
}

[ "$#" -eq 1 ] || usage

label=$1

case $label in
    '' | *[!A-Za-z0-9_-]*)
        printf 'LABEL must contain only ASCII letters, digits, _ or -\n' >&2
        exit 2
        ;;
esac

count=0

while IFS= read -r line || [ -n "$line" ]; do
    count=$((count + 1))
    printf '%s-%s: %s\n' "$label" "$count" "$line"
done

printf 'count=%s\n' "$count"
```

### Deliberate choices

- No arrays, `[[ ... ]]`, `((...))`, here-strings, or `mapfile`.
- `case` validates a **business label**; not a general security filter for arbitrary text/filenames.
- Text data comes via stdin, never interpolated into shell source.
- `IFS= read -r` preserves spaces and backslashes.
- `$((...))` is POSIX arithmetic expansion.
- The program operates line-by-line; it **does not** support records containing NUL or other framing.
- For huge input streams, the counter may hit the shell's integer limits.

**Untested means unverified as portable.** Use syntax checkers and a runtime matrix across the actual target shells.

## 55. When is intentionally using Bash justified?

If the workflow requires:

- Associative arrays.
- Regex captures in `BASH_REMATCH`.
- `mapfile`/`readarray`.
- Process substitution and multiple streams.
- Per-stage `PIPESTATUS`.
- Extensive string transformations.
- Bash-specific shell integration.
- Verified execution on a specific Bash version.

then **choosing Bash as a dependency** can be clearer and less error-prone than forcing everything into POSIX sh.

### Sample Bash contract

```text
Interpreter: Bash >= 4.4
Invocation: execute using bash, not sh
Platform: Linux distributions validated in CI
Shell features: arrays, [[ ]], mapfile, pipefail
External programs: specified separately
Test matrix: Bash min supported version + newer maintained version
```

Never write `#!/bin/sh` merely because the filename ends in `.sh`; the `.sh` extension **does not determine dialect**.

## 56. A Bash script with explicit dependencies

Example for Bash using arrays:

```bash
#!/usr/bin/env bash
set -u

if (( BASH_VERSINFO[0] < 4 )); then
    printf 'Bash 4+ required\n' >&2
    exit 2
fi

files=("a b.txt" "report.csv")

for file in "${files[@]}"; do
    printf 'file=<%s>\n' "$file"
done
```

### What it gets right

- Shebang declares Bash.
- Version guard protects the features used.
- Array keeps each argument separate.
- Does not falsely claim POSIX sh portability.

### What it **does not** yet guarantee

- That Bash is found in a trusted PATH directory.
- That Bash 4+ is installed on every host.
- That `BASH_VERSINFO` can protect **parse syntax** if the script is run via `sh` (it cannot).
- Filesystem read/write permissions and suitable external utilities.
- Security behavior of the entire application.

**Declaring dependencies explicitly is one valid way to achieve portability within a pinned target set.**

## 57. `ShellCheck` catches issues but does not replace runtime

ShellCheck can analyze shell scripts against a declared dialect:

```sh
shellcheck -s sh script.sh
```

when targeting POSIX sh, or:

```sh
shellcheck -s bash script.sh
```

when Bash is the declared interpreter.

### Things to know

- ShellCheck must be **installed and at a version supporting the desired analysis**.
- It relies on static analysis and does not observe every execution path.
- It can flag Bash extensions invalid in `sh` and many quoting mistakes.
- Some warnings are false positives or call for design explanations.
- `-s sh` does not guarantee `sed`, `find`, and `stat` match the target OS.
- ShellCheck's exit code reflects analysis results, not proof that the script runs correctly.

**Never disable all warnings just to turn CI green**. When suppressing a rule, document the specific reason and scope.

## 58. `checkbashisms` and `shfmt`: use for their intended purpose

You may encounter additional tools:

- **`checkbashisms`** (often packaged with `devscripts` on some distros): searches for patterns outside POSIX sh.
- **`shfmt`**: formats shell scripts and has parser language modes such as POSIX to assist syntax checking.
- **`shellcheck`**: static analysis focused on dialect and script bugs.
- **`dash -n` / shell `-n`**: syntax parser of the target shell.

### Limitations

- `checkbashisms` uses heuristics; it is not a formal proof.
- `shfmt` parsing successfully does not prove runtime behavior is identical across shells.
- A formatter may reformat style; do not autoformat an entire repo without authorization.
- Run checkers against the target shell; a Bash linter will not automatically warn you that you meant POSIX.
- Dynamically constructed code via `eval`/command strings is difficult for static tools to inspect fully.
- External utility options still require OS-level testing.

**A checker is a feedback layer, not a system-wide portability certificate.**

## 59. Checking syntax across multiple shells

Example commands that **only parse without running the script** when those shells/tools are present:

```sh
sh -n ./script.sh
bash -n ./script.sh
dash -n ./script.sh
```

### Interpret results properly

- `bash -n PASS` proves the Bash parser accepts the syntax at that version.
- `dash -n FAIL` may indicate Bash-only syntax or another shell error.
- `dash -n PASS` **does not** prove all builtin options, command lookups, and external tools will succeed.
- `sh -n` depends on whichever shell `/bin/sh` currently points to.
- A file sourced via `.`/`source` in real environments may be parsed in a different context.

If the machine lacks `dash`, **do not alter the system**; use a supported runner/container per project policy to test the target.

## 60. Runtime matrix must verify output and status

An example matrix:

| Environment | Syntax | Runtime | Edge cases |
| --- | --- | --- | --- |
| Debian/Ubuntu `/bin/sh` = dash in verified image | `dash -n` | Invoke script with sample data. | Empty arguments, spaces, EOF. |
| Alpine BusyBox ash | ash parser | Test inside pinned Alpine image. | Read behavior, utility limitations. |
| macOS target shell | Parser on macOS runner | Test actual toolchain. | BSD utilities, PATH, encoding. |
| Bash minimum supported version | `bash -n` | Test Bash features and version guard. | Arrays, globs, status. |
| Bash newer maintained version | `bash -n` | Regression test. | Future behavior/changes. |

### Every test should verify

- Standard output and standard error.
- Exit code per contract.
- Whether wrong files or side effects occurred.
- Working directory and environment.
- Empty strings, spaces, quotes, tabs, and newlines.
- Non-ASCII/Unicode where relevant.
- Nonexistent paths and permission errors.
- Pipelines, traps, and cleanup on failure.
- Whether external utilities actually exist on the target.

Never conclude from **a single successful run** that a script is portable for every data shape.

## 61. Lab 1 — Observe the interpreter without modifying the system

In an authorized terminal:

```sh
printf 'SHELL=%s\n' "${SHELL-<unset>}"
printf 'PATH=%s\n' "${PATH-<unset>}"

command -v sh
command -v bash
command -v dash
```

### Analysis

- `$SHELL` usually describes the login/user preference shell, **not proof of the current process's interpreter**.
- `command -v` can resolve commands/builtins/functions per shell, without proving version or trust.
- Not having `dash` on your machine **does not mean** the target set excludes dash.
- Do not run `sudo`, change symlinks, or install packages solely to finish the lab.

**Goal:** understand that the target set must be written explicitly, not inferred from one laptop's setup.

## 62. Lab 2 — Parse the difference in `[[ ... ]]`

A Bash snippet:

```bash
[[ "ready" == "ready" ]] && printf 'OK\n'
```

A POSIX sh snippet:

```sh
[ "ready" = "ready" ] && printf 'OK\n'
```

### Questions

- Why might the first snippet fail on `/bin/sh`?
- Does the second snippet require spaces around `[` and `]`?
- Why shouldn't you replace `==` with `=` if `[[...]]` was using a glob pattern?

**Answer:** `[[ ]]` is not in the POSIX sh baseline; `[`/`]` are whitespace-separated arguments; pattern matching in `[[...]]` must be converted using `case` or appropriate logic, not simple string equality.

## 63. Lab 3 — Comparing arithmetic with exit codes

In Bash:

```bash
n=0

if (( n++ )); then
    printf 'expression true\n'
else
    printf 'expression false (even though n changed)\n'
fi

printf 'n=%s\n' "$n"
```

In POSIX sh:

```sh
n=0
n=$((n + 1))

if [ "$n" -eq 1 ]; then
    printf 'incremented\n'
fi
```

### Conclusion

`(( n++ ))` and `n=$((n + 1))` differ in both **syntax** and **exit-status semantics**. Never "fix" it by changing a few characters while ignoring `set -e` and branching logic.

## 64. Lab 4 — Using positional parameters instead of an array

Bash:

```bash
items=("one item" "two")
printf 'Bash item: <%s>\n' "${items[@]}"
```

POSIX sh:

```sh
set -- "one item" "two"

for item in "$@"; do
    printf 'sh item: <%s>\n' "$item"
done
```

### Observations

- Both elements have clear boundaries.
- `"one item"` is not split into two words.
- If you need to preserve old positional parameters, use function/subshell scope or save them before `set --`.
- This replaces a **sequential list**, not a map or random-access array.

## 65. Lab 5 — `case` instead of Bash pattern matching

Bash:

```bash
filename="report-final.csv"

if [[ $filename == *.csv ]]; then
    printf 'CSV\n'
fi
```

POSIX sh:

```sh
filename="report-final.csv"

case $filename in
    *.csv) printf 'CSV\n' ;;
    *)     printf 'NOT CSV\n' ;;
esac
```

### Extra exercise

Given filenames `report.csv.bak` and `.csv`, predict which branch matches.

**Answer:** `report.csv.bak` **does not** end in `.csv`; `.csv` has the `.csv` suffix so it can match under shell pattern rules. If empty filenames or hidden dotfiles must be rejected, add **explicit business rules**.

## 66. Lab 6 — Reading a final line without a newline

A harmless shell snippet that creates no files:

```sh
printf '%s\n' 'one' 'two' |
    while IFS= read -r line; do
        printf 'line=<%s>\n' "$line"
    done
```

This pattern uses a pipeline, so variable changes inside the loop **should not be expected to propagate back to the parent shell** across all targets.

### Lesson

- `IFS= read -r` is portable for reading text lines.
- Each command reads data; Bash `mapfile` is unnecessary.
- Pipelines and shell variable scoping are separate concerns.
- If `count` is needed outside the loop, read from a file via `done < file` or redesign.
- Do not use this lab to infer the portability of external commands.

## 67. Lab 7 — Distinguishing Bash vs. GNU/BSD

Classify each construct:

| Construct | Issue category |
| --- | --- |
| `[[ "$x" == ready ]]` | Shell grammar/conditional extension. |
| `files=(a b)` | Bash array syntax. |
| `sed -i` | GNU/BSD external utility options. |
| `grep -P` | External regex utility feature. |
| `$(command)` | POSIX shell command substitution. |
| `readlink -f` | External utility behavior/availability. |
| `for ((i=0;i<3;i++))` | Bash arithmetic loop syntax. |
| `printf '%s\n' "$x"` | POSIX-compatible text output pattern. |
| `shopt -s globstar` | Bash builtin/option. |
| `date -d` | GNU-style date option, not Bash syntax. |

**Lesson:** Ask not only "does it error under sh?", but **which layer owns the error** so you fix the right thing.

## 68. Lab 8 — Designing a refactor

You encounter a Bash snippet:

```bash
declare -a files=("first file.txt" "second.txt")

for file in "${files[@]}"; do
    [[ -f $file ]] && printf '%s\n' "$file"
done
```

New requirement: run on POSIX sh with a **small fixed list**.

One solution:

```sh
set -- "first file.txt" "second.txt"

for file in "$@"; do
    if [ -f "$file" ]; then
        printf '%s\n' "$file"
    fi
done
```

### Things not to overlook

- If the list is dynamically built and needs random access, positional parameters may not fit.
- If a file does not exist, the snippet skips it; check whether that should be reported as an error.
- If filenames come from untrusted input, permissions and validation are still required.
- You do not need to drop Bash if the team still supports Bash and the code clearly benefits from it.

## 69. Lab 9 — Proposed test matrix

Take a POSIX sh snippet and record:

| Test | Shell A | Shell B | Shell C |
| --- | --- | --- | --- |
| Parser `-n` | Pass/Fail | Pass/Fail | Pass/Fail |
| Empty string input | Output/status | Output/status | Output/status |
| Spaces and quotes | Output/status | Output/status | Output/status |
| Input missing newline | Output/status | Output/status | Output/status |
| Invalid number | Output/status | Output/status | Output/status |
| Missing external utility | Error branch | Error branch | Error branch |
| Cleanup after failure | State | State | State |

Fill in results **from actual shells in the target set** rather than faking a passing target. No file-modifying commands need to be run in this lesson.

### Conclusion

The test suite must prove **both parsing and behavior**. `sh -n` does not check output with spaces and does not know whether the target has external utilities.

## 70. Lab 10 — Deciding to keep Bash or port to POSIX sh

Three scenarios:

**A.** A 15-line script using only `[[ -f ]]` and `echo -e`, which must run on BusyBox ash.

- Convert to `[ -f ]` and `printf`, then test in ash.

**B.** A complex script using associative arrays, `mapfile`, and regex captures, deployed strictly on packaged Bash 5.

- Keep Bash, declare the version and shebang/launcher, target Bash in the linter; do not pointlessly downgrade.

**C.** A `#!/bin/sh` script calling `sed -i` and `readlink -f`, running on Linux/macOS.

- Fix the **external utility assumptions** per OS, even though the shell syntax may already be POSIX.

### Conclusion

A portability review is **managing constraints and environments**, not a crusade to eliminate all Bash syntax.

## 71. Symptom and cause table

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `Syntax error: "(" unexpected` in `/bin/sh`. | Bash array/C-style loop/process substitution. | Clarify dialect, change script or invoke Bash properly. |
| `[[: not found`. | `[[ ]]` not supported by target shell. | Use `test`/`case` appropriately. |
| `source: not found`. | `source` is not portable. | Use `. ./file` if the file is real code in the right dialect. |
| `Bad substitution` on `${x//a/b}`. | Bash parameter expansion. | Choose a POSIX operation or Bash dependency. |
| `read: Illegal option -d`. | Bash `read -d` out of target. | Change data protocol/utility. |
| `shopt: not found`. | Bash glob option absent. | Remove dependency or declare Bash. |
| `set: Illegal option -o pipefail`. | Target shell/version lacks support. | Do not assume it; split stages and check statuses. |
| Counter in loop after pipe stays unchanged. | Loop runs in a subshell. | Redirect directly or redesign. |
| `BASH_SOURCE` empty/unset. | Script executed by another shell. | Clarify invocation and data path contract. |
| `declare: not found`. | Bash builtin unavailable. | Choose another data structure or use Bash. |
| `mapfile: not found`. | Missing Bash builtin. | Read sequentially or use another parser. |
| `echo -e` prints literal `-e`. | Differing `echo` semantics. | Fixed-format `printf`. |
| `for i in {1..3}` prints literal string. | No brace expansion. | Use `while` and `$((...))`. |
| `sed -i` fails only on macOS. | GNU/BSD option mismatch. | OS adapter/temp rewrite. |
| `grep -P` unsupported. | External utility extension. | Pick an appropriate regex contract. |
| `date -d` fails on BSD/macOS. | GNU date extension. | Runtime date API. |
| `readlink -f` fails on target system. | Differing utility semantics. | Path API or OS-specific adapter. |
| `bash -n` passes but `dash` fails. | Bash-specific syntax. | Use the target set as ground truth. |
| `bash --posix` passes but `dash` fails. | Bash still permits some extensions. | Test the actual shell in the target set. |
| CI runs `sh script.sh` despite Bash shebang. | Launcher overrides interpreter. | Fix the CI invocation. |
| Script parses cleanly but picks wrong `java`. | Different PATH/shim/profile. | Pin/verify executable and version. |
| Script fails on filenames with spaces. | Unquoted expansion or string-delimited list. | `"$@"`, quoting, data APIs. |
| Script breaks on filenames with newlines. | Line-based text protocol unsuitable. | Verified NUL-safe toolchain or runtime filesystem API. |
| `set -e` exits on `(( n++ ))`. | Arithmetic command returns status 1 on value 0. | Use `$((...))` assignment and explicit status checks. |
| Script passes linter but gives wrong output. | Static checks do not prove business semantics. | Runtime tests and contract review. |

## 72. Self-check exercises

### Exercise 1 — Target set

**Question:** Is a Bash-only construct inherently wrong when a script explicitly declares Bash 5?

**Answer:** No. It only violates contracts that do not support it; pinning Bash 5 allows using appropriate extensions.

### Exercise 2 — `/bin/sh`

**Question:** Does `#!/bin/sh` guarantee a Bash interpreter?

**Answer:** No. `/bin/sh` may be dash, ash, or another shell depending on the OS.

### Exercise 3 — Shebang

**Question:** Does `sh script.sh` follow a file's `#!/usr/bin/env bash` shebang?

**Answer:** No. The caller explicitly chose `sh` as the interpreter.

### Exercise 4 — Bash POSIX mode

**Question:** Does passing `bash --posix -n` prove a script runs on dash?

**Answer:** No. Bash POSIX mode is still Bash, not dash's parser/runtime.

### Exercise 5 — Conditional

**Question:** Is `[[ -f "$file" ]]` part of the POSIX sh baseline?

**Answer:** No. Use `[ -f "$file" ]` or `test -f "$file"` when the target requires it.

### Exercise 6 — Comparison

**Question:** What is the portable equality operator in POSIX `[ ... ]`?

**Answer:** `=`, for example `[ "$state" = ready ]`.

### Exercise 7 — Pattern

**Question:** What POSIX construct can replace `[[ $file == *.csv ]]`?

**Answer:** Use `case $file in *.csv) ... ;; esac`.

### Exercise 8 — Regex

**Question:** Do `[[ $x =~ regex ]]` and `case` use the same pattern language?

**Answer:** No. `=~` uses Bash regular expressions; `case` uses shell patterns/globs.

### Exercise 9 — Arithmetic

**Question:** Is `$((x + 1))` Bash-only like `((x++))`?

**Answer:** No. `$((...))` is POSIX arithmetic expansion; `((...))` as a command is not in the POSIX sh baseline.

### Exercise 10 — Increment

**Question:** Why can `(( n++ ))` cause `set -e` to exit when `n` starts at 0?

**Answer:** The expression evaluates to the old value 0, so the arithmetic command returns status 1.

### Exercise 11 — Braces

**Question:** Is `{1..3}` required by POSIX sh to expand to `1 2 3`?

**Answer:** No. Use a portable loop/arithmetic or declare Bash.

### Exercise 12 — Indexed arrays

**Question:** Does `files=("a b" c)` run on every POSIX sh?

**Answer:** No. Positional parameters via `set -- "a b" c` can be used for a sequential list.

### Exercise 13 — Associative arrays

**Question:** What minimum Bash version is conventionally required for `declare -A`?

**Answer:** Bash 4 and above; pin and verify the actual version at deployment.

### Exercise 14 — `$@`

**Question:** Why is `"$@"` useful in portable scripts?

**Answer:** It preserves each positional parameter as a separate argument.

### Exercise 15 — Parameter replacement

**Question:** Is `${name//a/b}` part of the POSIX sh baseline?

**Answer:** No. Define an equivalent data transformation or keep Bash.

### Exercise 16 — Here-string

**Question:** Is `command <<< "$text"` portable POSIX sh?

**Answer:** No. A pipe/stdin can be used, accounting for subshell and newline semantics.

### Exercise 17 — Process substitution

**Question:** Is `diff <(sort a) <(sort b)` in the POSIX sh baseline?

**Answer:** No. Managed temp files, another pipeline/API, or keeping Bash may be used.

### Exercise 18 — Source

**Question:** What command does POSIX sh use to load code into the current shell?

**Answer:** `.` with an explicit path, e.g., `. ./config.sh`, only for trusted sources.

### Exercise 19 — Function

**Question:** What is the POSIX-style function syntax?

**Answer:** `name() { commands; }`, without the `function` keyword.

### Exercise 20 — `local`

**Question:** Why shouldn't you assume `local` works identically across every `/bin/sh`?

**Answer:** It is a feature/semantics not guaranteed across all implementations in a POSIX sh baseline target, even though many shells support it.

### Exercise 21 — `read`

**Question:** Why is `IFS= read -r line` preferred when reading text lines?

**Answer:** It prevents IFS whitespace stripping and unwanted backslash escape processing.

### Exercise 22 — `mapfile`

**Question:** If only sequential line processing is needed on a POSIX sh target, what replaces `mapfile`?

**Answer:** A `while IFS= read -r line || [ -n "$line" ]; do ...; done < file` loop.

### Exercise 23 — `echo`

**Question:** Why shouldn't you rely on `echo -e` for exact text output?

**Answer:** `echo` handles `-e` and escapes differently; use fixed-format `printf`.

### Exercise 24 — Globbing

**Question:** Is `nullglob` required by the POSIX sh baseline?

**Answer:** No. Design a loop with appropriate file/directory checks or keep Bash.

### Exercise 25 — Pipefail

**Question:** Can you assume `set -o pipefail` works on every `#!/bin/sh` target?

**Answer:** No. Support depends on shell/version; verify the target and check each stage's status if needed.

### Exercise 26 — Pipeline subshell

**Question:** Why can a counter modified inside `producer | while read ...` remain 0 outside?

**Answer:** The loop can execute in a subshell; variable changes do not propagate back to the parent.

### Exercise 27 — Shell vs. utility

**Question:** Are `sed -i`, `date -d`, and `readlink -f` Bash extensions?

**Answer:** No. They are **external utilities/options** with their own GNU/BSD portability differences.

### Exercise 28 — Static check

**Question:** Are passing `shellcheck -s sh` and `dash -n` enough to prove a script is portable?

**Answer:** No. You need runtime tests, tool versions, environment checks, and edge cases on target shells.

### Exercise 29 — BASH_SOURCE

**Question:** Can `${BASH_SOURCE[0]}` be replaced with `$0` identically across sourcing, symlinks, and PATH lookups?

**Answer:** No. `$0` has different semantics; choose an explicit path contract and invocation method.

### Exercise 30 — Design decision

**Question:** When a script heavily uses associative arrays and deploys only to organization-managed Bash 5, what is reasonable?

**Answer:** Keep Bash, document the interpreter/version, and test under Bash; there is no need to force POSIX sh if the target does not require it.

## 73. Portability review checklist

- [ ] Defined target shells, OSes, architectures, and minimum versions?
- [ ] Distinguished the **POSIX sh baseline** from "the Bash installed on my machine"?
- [ ] Verified exact invocation: `sh`, `bash`, shebang execution, or sourcing?
- [ ] Avoided modifying the system-wide `/bin/sh` symlink to fix a script?
- [ ] If requiring Bash, are shebang/launcher and version guard explicit?
- [ ] If requiring POSIX sh, is `[[...]]` avoided?
- [ ] Avoided `((...))` commands or C-style loops outside the contract?
- [ ] Using `$((...))` with appropriate integer validation?
- [ ] Avoided brace expansion `{1..3}` if unsupported by the target?
- [ ] Avoided Bash indexed/associative arrays outside the contract?
- [ ] When using positional parameters, is `"$@"` preserved?
- [ ] Avoided `${var//...}`, `${var:...}`, `${var,,}` outside the contract?
- [ ] Avoided indirect expansion `${!var}` or replacing it with uncontrolled `eval`?
- [ ] Avoided here-strings `<<<` or process substitution outside the contract?
- [ ] Distinguished POSIX here-documents from Bash-specific redirections?
- [ ] Using `. ./file` instead of `source` in sh and sourcing only trusted files?
- [ ] Function definitions free of the `function` keyword?
- [ ] Checked `local`/`declare`/`typeset` against the target?
- [ ] Using `IFS= read -r` and handling EOF where needed?
- [ ] Avoided `read -a/-d/-p/-n/-t` when unsupported by the target shell?
- [ ] Avoided `mapfile`/`readarray` on POSIX sh targets?
- [ ] Avoided relying on `echo -e`/`echo -n` for exact output?
- [ ] Using `printf '%s' "$data"` with a fixed format string?
- [ ] Avoided using Bash `%q` as a generic encoder for other shells?
- [ ] Avoided ANSI-C quoting `$'...'` on unverified targets?
- [ ] Avoided `shopt`, `extglob`, `nullglob`, `globstar` outside the contract?
- [ ] Avoided `[[ =~ ]]`/`BASH_REMATCH` outside Bash targets?
- [ ] Checked `pipefail` against the actual target shell/version?
- [ ] Avoided relying on a pipeline loop preserving variables in the parent shell?
- [ ] Avoided `PIPESTATUS`, `coproc`, `select`, `wait -n` outside the contract?
- [ ] Avoided Bash-only `&>`/`&>>`/`|&` on sh targets?
- [ ] Checked stdout/stderr redirection ordering?
- [ ] Understood `set -e`/`set -u` and traps on the target?
- [ ] Avoided Bash-specific `ERR`/`DEBUG`/`RETURN` traps outside the contract?
- [ ] Avoided assuming `$BASH_SOURCE`/`BASH_VERSINFO` exist in sh?
- [ ] Checked external `sed`, `find`, `grep`, `date`, `stat`, `readlink` options?
- [ ] Distinguished GNU utility dependencies from Bash dependencies?
- [ ] Verified `PATH`/runtime executable/version in CI?
- [ ] Defined locale, encoding, timezone, and `umask` when affecting output?
- [ ] Preserved spaces, quotes, and newlines via a suitable data protocol?
- [ ] Avoided parsing `ls` or `for f in $(find ...)` for arbitrary filenames?
- [ ] Checked the script with target shell parsers (`-n`)?
- [ ] Ran static analysis with the right dialect (`-s sh` or `-s bash`)?
- [ ] Ran runtime tests on every shell/OS in the target set?
- [ ] Do tests verify stdout, stderr, exit codes, and edge cases?
- [ ] Tested missing external utilities or nonzero return codes?
- [ ] Checked cleanup and permissions/side effects?
- [ ] Every suppressed warning has a specific justification?
- [ ] When portability isn't feasible while keeping correctness, are dependencies explicitly declared?

## 74. References

When implementing, consult documentation for the **exact shell, OS, and utility versions**:

1. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): tokenization, expansions, conditionals, functions, redirections, and exit status.
2. [POSIX `test`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/test.html): string/numeric comparisons.
3. [POSIX `read`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/read.html): input fields, `-r`, and IFS.
4. [POSIX `printf`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/printf.html): output format and escapes.
5. [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/): `[[ ]]`, arrays, parameter expansion, `shopt`, pipelines, and POSIX mode.
6. [ShellCheck](https://www.shellcheck.net/): linting shell dialects and quoting/portability warnings.
7. [shfmt](https://github.com/mvdan/sh): shell parser/formatter and language modes.
8. [Debian `checkbashisms`](https://manpages.debian.org/testing/devscripts/checkbashisms.1.en.html): detecting Bashisms in scripts targeting `/bin/sh`.
9. [Debian dash](https://manpages.debian.org/dash): dash syntax/builtins and behavior.
10. [BusyBox ash](https://busybox.net/downloads/BusyBox.html): BusyBox applets/utilities and shell by build.
11. [GNU Coreutils Manual](https://www.gnu.org/software/coreutils/manual/): external tools and GNU utility extensions.
12. [The Open Group Base Specifications](https://pubs.opengroup.org/onlinepubs/9799919799/): shell and utility scope by standard edition.

**Limitation:** Features that were formerly shell extensions may gain broader support or be standardized in newer POSIX editions; that does not automatically make older deployments or existing shell builds support them. When referring to "outside the POSIX sh baseline," this lesson focuses on the **practical POSIX sh runtime set that must be tested**, without denying features of newer standard editions. Final decisions must rest on your **concrete target set and results on real shells/OSes**, not merely "Bash-only"/"POSIX" labels.

## 75. Summary

**Identifying out-of-target Bash extensions is a runtime-contract check, not an exercise in banning Bash.** When required to run on POSIX sh in environments such as dash, ash, or other system shells, audit `[[ ]]`, `(( ))`, arrays, here-strings, process substitution, `source`, `declare`, `mapfile`, `shopt`, `BASH_SOURCE`, `PIPESTATUS`, Bash parameter transformations, and unguaranteed options. Depending on the feature, substitute `test`/`case`, `$((...))`, positional parameters, `printf`, `IFS= read -r`, or a better data API. When Bash features are genuinely needed and the environment guarantees the right version, **declare Bash as a dependency** rather than writing a misleading `#!/bin/sh`.

At the same time, distinguish **shell language** from **external utilities**: `sed -i`, `grep -P`, `date -d`, and `readlink -f` are GNU/BSD/tool issues not solved by changing the shebang. Nor does `bash --posix` substitute for the real parser/runtime of `dash` or BusyBox ash. `sh -n` and ShellCheck catch bugs early, yet do not prove a script handles filenames, exit codes, PATH, locale, symlinks, or side effects properly.

An effective review workflow is: **declare target set → classify extensions → decide whether to keep dependencies or refactor → run syntax/static analysis → run the real shell and utility test matrix → verify output/status and boundary data**. Once the target set is clearly specified and verified, scripts can be operated, debugged, and reused without relying on luck with the author's laptop shell.

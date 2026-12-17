# Reviewing Quoting and Argument Boundaries

A file-copy script works fine for `report.txt` yet fails on `Quarter 1.txt`. A search command changes meaning when input contains `*`. A path starting with `-` is treated as an option by a utility. A system takes a value from YAML, passes it through Bash, SSH, and then PowerShell; each layer has different quoting rules. Quite a few bugs broadly labeled "bad quoting" are actually **broken argument boundaries**: the target program receives a different number, value, or type of arguments than the script author intended to pass.

The lesson **"Reviewing Quoting and Argument Boundaries"** belongs to the **Script Review** chapter in the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. Per the module's objectives, we connect shells, paths, quoting, environment variables, pipelines, exit codes, Bash, and PowerShell to perform evidence-based script reviews. The focus is not memorizing escape characters, but predicting **parsing outcomes across each layer** and verifying them with safe checks.

> **Core principle:** Argument boundaries are created when a shell or process API converts an expression into a list of arguments. Quotes can prevent word splitting/globbing in Bash, yet are not literal characters always passed to the program. Every shell, API, and version has its own rules. Do not "add another layer of escaping" without knowing which layer is parsing.

## 1. Learning objectives

After this lesson, you can:

- Distinguish shell source text from the arguments a command actually receives.
- Read a Bash line through expansion, word splitting, pathname expansion, and quote removal stages.
- Explain `"$var"`, `$var`, `'$var'`, `"\$var"`, and `"${var}"` in the right context.
- Recognize the differences among `$*`, `"$*"`, `$@`, `"$@"`, and Bash arrays.
- Handle filenames containing spaces, tabs, newlines, glob metacharacters, empty strings, Unicode, and leading dashes.
- Distinguish argument boundaries from option parsing and literal pathnames.
- Choose `--`, absolute/relative path prefixes, or literal-path APIs when supported by utilities.
- Understand the limits of `read`, `IFS`, command substitution, `xargs`, `find`, and NUL delimiters.
- Review pipelines, redirections, and subshells without losing exit status or data.
- Spot command injection via string concatenation followed by `eval`, `bash -c`, `sh -c`, or `Invoke-Expression`.
- Compare quoting/interpolation and command invocation in PowerShell.
- Understand PowerShell cmdlet parameters, wildcard `-Path`, `-LiteralPath`, arrays, splatting, and native executables.
- Understand differences between PowerShell 5.1 and 7.x when passing arguments to native commands.
- Recognize CMD traps with `%VAR%`, `!VAR!`, `^`, quotes, and batch blocks.
- Use Python `subprocess.run([...])` and Node.js `spawn(..., [...])` to preserve argument boundaries.
- Analyze multi-layer flows: YAML → shell → SSH/container → command.
- Design a review workflow: input provenance, tokenization, exact argv, errors, test cases, and rollback.
- Practice a non-destructive test suite and explain examples with answers.

## 2. Every command has at least three layers

~~~mermaid
flowchart LR
    A["Script source text"] --> B["Shell parser and expansions"]
    B --> C["Command and argument boundaries"]
    C --> D["Process launch / function / cmdlet binding"]
    D --> E["Application interprets options, paths and data"]
~~~

Bash example:

~~~bash
name='Quarter 1.txt'
viewer "$name"
~~~

The intent is to pass **one** argument with value `Quarter 1.txt` to `viewer`. Using `viewer $name` can produce **two words** in Bash because unquoted parameter expansion undergoes word splitting. If the value contains `*`, pathname expansion can also replace words with actual filenames in the current directory.

### Four questions during review

1. **Which syntax is being parsed?** Bash, POSIX `sh`, PowerShell, CMD, or an API?
2. **Where does the value come from?** Literal, user input, environment, file, command substitution?
3. **After parsing, how many arguments exist?** What bytes/strings land in each argv entry?
4. **How does the application interpret them?** Value or option, glob or literal path, one or multiple positions?

**Do not stop simply because a command "looks quoted".** Quotes can be valid for one shell and wrong for another, or stripped away by an earlier layer.

## 3. On Unix, argv has structural boundaries

Many native programs on Unix-like systems are launched via `execve`-style APIs taking an executable path, an argument array, and environment entries. Illustration:

~~~text
source:     tool --input "Quarter 1.txt" --mode fast

argv[0] = "tool"
argv[1] = "--input"
argv[2] = "Quarter 1.txt"
argv[3] = "--mode"
argv[4] = "fast"
~~~

Shell parsing occurs before the process receives arguments. The `"` characters in source normally **do not appear inside argv[2]**: they prevent the space from splitting the argument.

### A filename with a newline is not two argv entries

On Unix, argv entries are NUL-terminated, so an entry cannot contain NUL but can contain **spaces, tabs, newlines, and many other characters**. Hence "one text line per filename" is not a safe protocol for arbitrary filenames.

### Windows differs at the launch layer

Win32 process creation typically passes a **command-line string**, and the target runtime/application parses it into argv using its own rules. Do not apply the Unix `execve(argv)` model verbatim to every Windows native program.

## 4. Bash expansion can change the argument count

Relevant steps in Bash typically include parameter expansion, command substitution, arithmetic expansion, word splitting, pathname expansion, and quote removal; exceptions apply by context such as assignments or `[[...]]`.

| Source in Bash | Typical result |
| --- | --- |
| `"$name"` | One argument, preserving spaces and glob chars |
| `$name` | May produce zero, one, or more arguments after splitting/globbing |
| `'$name'` | Literal string `$name` |
| `"\$name"` | Literal string `$name` |
| `"${name}"` | One argument, explicit variable name boundary |
| `"${items[@]}"` | One argument per Bash array element |
| `"${items[*]}"` | One argument joining elements with `IFS`-related separator |
| `$((2+3))` | Arithmetic expansion producing numeric text |

**Not every position behaves like command arguments:** assignments, `case`, `[[...]]`, redirections, and certain shell constructs have separate expansion rules. Reviews must identify the exact context.

## 5. Single quotes in Bash preserve literal text

~~~bash
printf '%s\n' '$HOME'
~~~

Bash passes literal `$HOME` without variable expansion. Within a single-quoted span, backslashes cannot directly escape a literal single quote inside that span.

### Joining quoted segments into one word

~~~bash
printf '%s\n' 'it'"'"'s ready'
~~~

This forms one word joined from multiple segments with value `it's ready`.

### PowerShell uses different rules

In PowerShell, single-quoted strings also suppress `$var` expansion unlike double quotes, yet a literal single quote is escaped by doubling `''`. Do not copy Bash quote-joining syntax into PowerShell as a universal recipe.

## 6. Double quotes in Bash preserve word boundaries

~~~bash
path='Quarter 1.txt'
printf '<%s>\n' "$path"
~~~

One argument is passed with value `Quarter 1.txt`. Double quotes allow variable expansion while preventing word splitting/pathname expansion of the value in ordinary command argument contexts.

### Not a shield against every risk

- `"$(command)"` in Bash uses `$(command)` syntax to execute **command substitution** and place stdout into the quoted word; double quotes do not block execution of the inner command.
- Quoting does not eliminate command substitutions already written in script source.
- `"$untrusted"` preserves a single argv entry, yet the target application can still interpret it as an option, path traversal, or schema-invalid data.
- Quoting alone cannot make input trusted or lower the script's privileges.

~~~bash
result="$(printf 'safe data')"
printf '%s\n' "$result"
~~~

Command substitution executes the inner command and substitutes stdout into the value. In this specific case `printf` is harmless, yet another substitution could trigger side effects even inside double quotes.

## 7. Lab A — Print argument count and each value

Run in Bash inside a subshell, printing dummy data only:

~~~bash
(
    name='Quarter 1.txt'
    show() {
        printf 'argc=%d\n' "$#"
        local i=0
        for arg in "$@"; do
            printf 'arg[%d]=<%s>\n' "$i" "$arg"
            i=$((i + 1))
        done
    }

    printf 'unquoted:\n'
    show $name

    printf 'quoted:\n'
    show "$name"
)
~~~

### Prediction and answer

With default `IFS`, unquoted produces two arguments `Quarter` and `1.txt`; quoted produces **one argument** `Quarter 1.txt`. Because `show` is a Bash function, `"$@"` accurately represents the call's positional parameters.

Do not rely solely on echoed command lines in CI logs to infer argv: concatenated logs lose boundaries. In labs, log both argument count and each value using dummy data.

## 8. Lab B — Unquoted value containing a glob

Example creating files only inside a learner-owned temporary directory:

~~~bash
(
    lab=$(mktemp -d) || exit 1
    trap 'rm -f -- "$lab/a.txt" "$lab/b.txt"; rmdir -- "$lab"' EXIT

    : > "$lab/a.txt"
    : > "$lab/b.txt"
    cd "$lab" || exit 1
    value='*.txt'

    printf 'unquoted:\n'
    printf '<%s>\n' $value

    printf 'quoted:\n'
    printf '<%s>\n' "$value"
)
~~~

### Result

Unquoted `$value` can undergo pathname expansion into `a.txt` and `b.txt`. Quoted `"$value"` preserves literal `*.txt` in **one** argument. If the glob fails to match, Bash options like `nullglob` and `failglob` change behavior; do not rely on glob expansion of untrusted input as a safe protocol.

The lab creates and removes only its own files. On systems lacking `mktemp` or under special filesystem policies, analyze on paper; never alter system permissions or run `rm -rf`.

## 9. Empty string is a real argument

Bash distinguishes "no argument passed" from "one empty argument passed":

~~~bash
count_args() {
    printf 'argc=%d\n' "$#"
    for arg in "$@"; do printf 'value=<%s>\n' "$arg"; done
}
count_args
count_args ""
~~~

### Answer

The first call has `argc=0`; the second has `argc=1` with an empty value. An unquoted expansion of an empty variable in a normal command argument position can vanish completely, shifting options and values out of alignment.

If an application option treats an empty string as "clear filter", the caller must pass an empty argument rather than omitting the argument altogether.

## 10. `"$@"` preserves positional parameter boundaries

In Bash and many POSIX-like shells, `"$@"` forwards positional parameters with each field kept intact:

~~~bash
forward() {
    target "$@"
}
forward 'first file.txt' '' '*.json'
~~~

`target` will be invoked with three arguments if it exists: a filename with spaces, an empty string, and literal `*.json`.

| Expression in command-argument context | Typical meaning |
| --- | --- |
| `"$@"` | Each positional parameter as a separate argument |
| `"$*"` | Joins all into **one** argument, using `IFS`-related separator |
| `$@` or `$*` | Can split/glob, losing boundaries |
| `"${items[@]}"` | Each Bash array element as a separate argument |
| `"${items[*]}"` | Joins array elements into one argument |

### Zero arguments

When `$#=0`, `"$@"` expands to **zero arguments**, whereas `"$*"` can produce one empty argument per Bash semantics. Reviewers should check the edge case where a command requires an input.

## 11. Bash arrays preserve multiple distinct arguments

**Do not pack an argument list into one string and hope the shell splits it properly.**

~~~bash
# Wrong: cannot accurately preserve filename boundaries:
files='one.txt Quarter 1.txt'
tool $files

# Correct in Bash when each filename is already distinct data:
files=('one.txt' 'Quarter 1.txt')
tool "${files[@]}"
~~~

With option names and values:

~~~bash
args=(--format json --output 'Quarter 1.json')
tool "${args[@]}"
~~~

### Do not embed quotes inside a string

If a variable holds `files='"one.txt" "Quarter 1.txt"'`, `tool $files` does not reparse quotes originating from variable expansion as quote syntax. Trying to "fix" it with `eval` introduces a new parsing pass and opens command injection risk.

Arrays preserve **exact boundaries**, yet do not make data trusted. An element `--delete` can still be parsed by the target application as a dangerous option, because that is the **post-argv option-parsing layer**.

## 12. Quotes in source differ from literal quotes in data

~~~bash
message="hello world"
tool "$message"
~~~

Normally the application receives `hello world`, **not** the two `"` characters. If the two quote characters are meant as data:

~~~bash
literal='"hello world"'
printf 'payload=%s\n' "$literal"
~~~

Distinguish three layers: (1) quotes in shell source controlling parsing, (2) quotes inside variable values as data characters, and (3) the application potentially reparsing data in JSON/SQL/regex/another command language.

## 13. A quoted argument can still contain special characters

~~~bash
payload='a;b & c | *.txt'
printf '<%s>\n' "$payload"
~~~

That value does not become shell commands, pipelines, or globs upon quoted variable expansion. It remains **one argument**.

However, if the target application parses the value as regex, SQL, a template, a script, or a path, the application itself may assign special meaning. Never stop reviewing at the shell boundary and overlook subsequent protocols.

## 14. Filenames starting with `-`: quoting does not solve option parsing

Suppose the input filename is `-report.txt`. In Bash:

~~~bash
filename='-report.txt'
tool "$filename"
~~~

Bash passes **exactly one argument** `-report.txt`, yet the utility may treat it as an option because it starts with `-`.

### Two defenses depending on the utility

~~~bash
tool -- "$filename"
~~~

Many POSIX/GNU utilities support `--` to mark end-of-options. **Not every application supports it**: check help/manuals.

For a relative path to a file in cwd:

~~~bash
filename='-report.txt'
tool "./$filename"
~~~

The application receives `./-report.txt` instead of an argument starting with `-`. This helps for tools expecting paths, though it does not handle path traversal or protect against other syntaxes.

### Common mistake

`cp "$src" "$dst"` preserves boundaries, yet `src` can start with `-` if passed directly. With coreutils you can use `cp -- "$src" "$dst"`; for other utilities, look up the documented equivalent.

## 15. Globs, regex, and literal paths are three different languages

Example:

~~~bash
pattern='*.txt'
search-tool "$pattern"
~~~

Bash merely preserves literal `*.txt`; **search-tool** may interpret the argument as a glob or regex per its contract.

| Layer | Example | Who interprets it? |
| --- | --- | --- |
| Bash pathname expansion | Unquoted `$pattern` | Shell may expand pattern into filenames |
| Utility glob option | `tool --include '*.txt'` | Utility itself selects matching files |
| Regex data | `grep -E 'a.*b' file` | `grep` parses pattern |
| Literal path | `cat -- './*.txt'` | OS/filesystem looks up a real file with literal `*` if present |

Quoting controls only **shell expansion**; it cannot turn a regex into a literal match, nor prevent paths containing `..` or symlink traversal.

### Use the right flags

Many utilities offer flags distinguishing fixed-string patterns from regex/globs, such as `grep -F` vs `grep -E`. Reviewers should verify the command contract instead of adding arbitrary quotes.

## 16. Tabs, newlines, and IFS create subtle boundaries

A variable can contain a newline:

~~~bash
(
    value=$(printf 'part one\npart two')
    printf 'quoted=<%s>\n' "$value"
)
~~~

With default `IFS`, unquoted expansion splits on whitespace, destroying original boundaries.

### Why is `for file in $(ls)` unsafe?

~~~bash
# Do not use for arbitrary filenames:
for file in $(ls); do
    printf '%s\n' "$file"
done
~~~

`ls` output is formatted for human reading, and command substitution + splitting cannot distinguish filenames containing spaces/newlines from multiple names. Filenames with special characters may also be quoted/escaped depending on options/locale, causing mis-parsing.

### Use proper filesystem enumeration

In Bash, many cases simply need:

~~~bash
for file in ./*; do
    [[ -e "$file" || -L "$file" ]] || continue
    printf 'path=<%s>\n' "$file"
done
~~~

Here globbing is **intentionally** performed on the literal pattern `./*` in source. Each pathname expansion result becomes one word, and `"$file"` preserves it intact when used. Handle dotfiles, symlinks, and filesystem races according to requirements.

## 17. NUL-delimited filenames when passing arbitrary lists

Unix filenames can contain newlines but cannot contain NUL. Therefore `NUL` is generally the safe delimiter when streaming lists of filenames.

GNU/compatible tools:

~~~bash
find . -type f -print0 |
while IFS= read -r -d '' file; do
    printf 'file bytes represented safely by Bash variable: %q\n' "$file"
done
~~~

### Conditions

- `find -print0` is supported by GNU/BSD and many implementations, though not required by every older POSIX `find`.
- `read -d ''` is Bash-specific; POSIX `read` does not support it uniformly.
- A pipeline `while` loop in Bash normally runs in a subshell, so variables set inside do not automatically persist in the caller.
- `printf '%q'` is only a Bash-oriented debug representation.
- A NUL protocol preserves **record boundaries**, yet you still must quote the variable when using it.

### If using `xargs -0`

~~~bash
find . -type f -print0 | xargs -0 -r command
~~~

`-0` and `-r` have portability differences (for example `-r` is not uniform across BSD/macOS). `xargs` can batch multiple paths into a single invocation, altering command behavior. Do not use it when you require **exactly one process per file** unless batching is controlled.

## 18. Reading text lines with `read -r`, not `for x in $(cat file)`

For an authorized readable text file:

~~~bash
while IFS= read -r line || [[ -n "$line" ]]; do
    printf 'line=<%s>\n' "$line"
done < input.txt
~~~

`IFS=` prevents stripping leading/trailing IFS whitespace; `-r` stops backslash escapes from being interpreted by default `read` rules. `|| [[ -n "$line" ]]` handles a final line lacking a terminating newline.

### Do not apply to binary data

Bash variables cannot store NUL bytes and `read` has encoding/locale limitations. When input is binary or multiline CSV/JSON, use a **format-appropriate parser**, rather than assuming every line is one data record.

## 19. Command substitution strips trailing newlines

~~~bash
value=$(printf 'alpha\n\n')
printf '<%s>\n' "$value"
~~~

Bash command substitution normally removes **all trailing newline characters** from captured stdout. If trailing newlines are meaningful data, this transformation loses information.

### Do not use `$(cat binaryfile)`

Shell variables cannot hold NUL, and substitution can alter data. For byte-exact files, use file descriptors/pipes or application APIs accepting raw bytes directly.

### Boundaries still require quotes

~~~bash
value=$(printf 'Quarter 1')
tool "$value"
~~~

Command substitution produces a string, yet double quotes at the **use site** are what prevent ordinary splitting/globbing on that string. Placing a command inside `$(...)` does not automatically protect argument boundaries if the result is used unquoted.

## 20. Newlines in debug prints and printf format strings

A reviewer spots:

~~~bash
printf "$user_value"
~~~

This is a bad pattern if input is untrusted: `printf` parses the **format string** from the data, so `%s`, `\n`, and other directives can alter printing. It is not necessarily command injection, yet it can corrupt log/data integrity.

Better:

~~~bash
printf '%s\n' "$user_value"
~~~

### Principle

**Data belongs in argument data**, not in format-string, shell-source, regex-code, or option-syntax positions unless intentional and validated for that target language.

## 21. `eval`: turning data into new shell code

A dangerous pattern:

~~~bash
# DO NOT run with untrusted data:
cmd="tool --input $user_input"
eval "$cmd"
~~~

`eval` makes the shell **reparse** the string as source code. If `user_input` contains shell metacharacters, substitutions, or redirects, they can become active syntax instead of data.

### Why adding quotes to `eval` is not enough

~~~bash
eval "$cmd"
~~~

Double quotes on `"$cmd"` only pass the string as one argument to the `eval` builtin. `eval` itself **deliberately parses that argument as shell code**. Thus quoting does not protect the next boundary.

### Replace with an argv array

~~~bash
args=(--input "$user_input" --format json)
tool "${args[@]}"
~~~

Here `user_input` stays **one** argument; there is no shell-code reparsing pass. That does not replace validating `tool` if it accepts option names or handles sensitive paths.

### Review rule

Whenever you see `eval`, `source`, `bash -c`, `sh -c`, `Invoke-Expression`, or a template generating a shell script from data, stop and identify: **which input enters source-code position, who controls it, and is there an argv-style API alternative?**

## 22. `bash -c` requires separating script code from positional arguments

`bash -c` accepts a **script string**, followed by positional arguments; the first argument after the script becomes `$0`, and remaining arguments become `$1`, `$2`, and `$@`.

### Pattern keeping data outside script source

~~~bash
path='Quarter 1.txt'

bash -c '
    printf "arg1=<%s>\n" "$1"
' _ "$path"
~~~

Result in the child: one argument `Quarter 1.txt` as `$1`.

### Compare with the unsafe approach

~~~bash
# DO NOT use with untrusted values:
bash -c "printf '%s\n' $path"
~~~

In the second approach, the parent shell expands `$path` into the script string before the child Bash parses it. Input can alter the statement during that fresh parse pass.

### Purpose of the `_` placeholder

In the first pattern, `_` fills `$0` so `"$path"` becomes `$1`. Forgetting the placeholder and running `bash -c '...' "$path"` causes the child to assign the path to `$0` and leave `$1` empty.

## 23. `sh -c`/`sudo sh -c` changes where redirection executes

Consider the idea:

~~~bash
sudo tool >output.txt
~~~

The **current** shell processes `>output.txt` before/when launching `sudo`. The output file is opened with the calling shell's privileges, not automatically `tool`'s privileges.

Wrapping the entire command in an elevated shell:

~~~bash
# Concept only; do not run without authorization:
sudo sh -c 'tool > /protected/output.txt'
~~~

causes the inner shell to perform the redirection under the identity it actually runs with. This represents a **different privilege and shell-parsing boundary**.

### Security flaw

When user input is concatenated into `sh -c '...'`, data can become shell code at a higher privilege level. Never use the workaround "put everything into a sudo shell" to paper over quoting/permission errors.

### Better approach

Scope privileges to the minimal operation; use validated argv/IPC and utilities with explicit interfaces; never feed untrusted text into a privileged shell parser.

## 24. Quoting a path differs from validating a path

~~~bash
base='/srv/app/public'
relative='../secret.txt'
path="$base/$relative"
tool -- "$path"
~~~

Double quotes preserve one argv entry and `--` can block option parsing; **however**, `../secret.txt` still means traversal to the filesystem/application.

### String prefix checks alone are insufficient

`"$path"` does not prove the target stays under `base` after symlink resolution, bind mounts, canonicalization, or rename races. For untrusted paths, use validated resource identifiers and OS-level containment matched to your threat model.

### Distinguish lexical vs filesystem equality

Two different strings can point to the same file via symlinks or hard links. A string with spaces or different Unicode normalization cannot be "fixed" by adding or removing quotes once inside filesystem APIs.

## 25. An array does not mean the target utility handles it safely

Example:

~~~bash
args=(--output "$output_file" --input "$user_file")
report-tool "${args[@]}"
~~~

Bash preserves the field boundaries cleanly. Yet the reviewer still needs to check:

- Does `report-tool` support `--output` and `--input`?
- Could `$user_file` start with `-` and be misparsed by option grammar?
- Could `$output_file` point to a sensitive path or symlink?
- Should output parent directory, ownership, and permissions be verified?
- Does the application reparse the string as expressions, code, or a URL?
- Are exit status and stderr preserved across logging or pipelines?

**Quoting is a common prerequisite for preserving arguments, not a security certification for the entire task.**

## 26. Evaluate redirections before inspecting arguments

~~~bash
command --input "$input" >"$output" 2>"$error_log"
~~~

Here `"$input"` is a **command argument**, whereas `"$output"` and `"$error_log"` are **redirection operands opened by the shell**, not values passed via argv to the application.

### Consequences

- File creation/write permissions depend on the shell process identity.
- A redirection failure can prevent the command from **even starting**.
- The output file may be truncated before the command produces data.
- Proper quoting does not remove symlink attack, wrong cwd, or unintended overwrite risks.
- Command/wrapper status and stderr must be read separately.

### Additional check

If `2>&1` is used, inspect the **order** of redirects; `command >all.log 2>&1` differs from `command 2>&1 >out.log`. Mixing stdout and stderr into one stream can break downstream JSON parsers and lose stream identity.

## 27. PowerShell has expression mode and argument mode

PowerShell is not simply Bash with different variable syntax. It has its own parser, object pipeline, and command invocation model. Example:

~~~powershell
$name = 'Quarter 1.txt'
Write-Output $name
~~~

`$name` is a PowerShell variable. When passing a string value to a PowerShell cmdlet, PowerShell performs **parameter binding**; it does not apply Bash-style `IFS` word splitting and globbing to variable values.

### Data does not automatically split on spaces

~~~powershell
$name = 'Quarter 1.txt'
Write-Output "<$name>"
~~~

A string variable containing spaces remains a single string value under PowerShell expression semantics, unlike unquoted Bash `$name`.

### Yet native executables depend on version and host

When calling a native program, PowerShell passes argument values through process creation. On Windows, command-line encoding/parsing varies; do not assume a string displayed in PowerShell turns into identical argv across every native runtime.

### Context-aware review

Before changing quoting, verify whether the command is an **alias/function/cmdlet** or a **native executable**:

~~~powershell
Get-Command tool -All
~~~

This is a read-only lookup if the command exists; verify exact type and source.

## 28. Single- and double-quoted strings in PowerShell

~~~powershell
$name = 'Lan'
Write-Output 'Hello $name'
Write-Output "Hello $name"
~~~

Single-quoted strings produce literal `Hello $name`; double-quoted strings expand variables to `Hello Lan`.

### Double quotes and subexpressions

~~~powershell
$item = [pscustomobject]@{ Name = 'demo' }
Write-Output "Name: $($item.Name)"
~~~

`$(expression)` is PowerShell subexpression syntax inside expandable strings. Do not confuse this with Bash command substitution; expressions can invoke functions/methods and still produce side effects.

### Escaping quotes

~~~powershell
Write-Output 'It''s ready'
Write-Output "He said ""hello"""
~~~

In PowerShell, the language's escape character is the backtick (U+0060), not backslash. This example uses quote doubling to embed literal quotes without needing an escape character; when editing, follow PowerShell grammar strictly.

### Do not apply Bash backslash escaping

In PowerShell, backslash is normally a directory separator or literal character, not a universal escape character like in Bash. Quoting a Windows path with spaces is one step; handling cmdlet wildcard/option parsing is the next.

## 29. PowerShell `-Path` and `-LiteralPath`

PowerShell FileSystem provider cmdlets typically have a `-Path` parameter supporting wildcard patterns. If the real filename is `[report].txt`, passing it as a string argument **may not** be treated as a literal path.

~~~powershell
$name = '[report].txt'

# May treat [report] as a pattern per provider semantics:
Get-Item -Path $name

# Require a literal path when the cmdlet supports it:
Get-Item -LiteralPath $name
~~~

### Why is this different from Bash quoting?

Here wildcard interpretation occurs in the **PowerShell parameter/provider layer**, after the string argument has already been formed properly. Quoting only preserves the string; `-LiteralPath` changes cmdlet semantics.

### Review

- Does the cmdlet support `-LiteralPath`?
- Does the path contain wildcard metacharacters `*`, `?`, `[ ]`?
- Is the input a relative path, UNC, provider path, or URL?
- Must the application resolve links and enforce authorization/resource boundaries?

Do not blindly replace every `-Path` with `-LiteralPath`: when users deliberately intend wildcard enumeration, semantics must be explicitly specified.

## 30. PowerShell invocation operator `&` does not eval a whole command string

~~~powershell
$tool = 'git'
& $tool --version
~~~

`&` invokes a command from a string/command expression containing the **command name or path**. However:

~~~powershell
$whole = 'git --version'
& $whole
~~~

is not equivalent to shell-parsing `git --version`: PowerShell tries to locate a command whose name/path is the entire string `git --version` (or apply matching command discovery), instead of splitting it into executable and option.

### Better: keep command and arguments separate

~~~powershell
$tool = 'git'
$argv = @('--version')
& $tool @argv
~~~

Array splatting passes each element as an argument to the PowerShell invocation. Native program behavior still requires checking PS version/runtime and launcher semantics.

### Do not use `Invoke-Expression` to "turn a string into a command"

`Invoke-Expression $whole` parses and executes the string as PowerShell source code. If the string contains untrusted data, an injection layer appears. Replace it with `&` using a trusted command path and structured arguments; never let callers choose arbitrary privileged executables.

## 31. PowerShell arrays and splatting preserve intentional arguments

~~~powershell
$paths = @('Quarter 1.txt', '[report].txt', '')
$tool = 'some-native-tool'
& $tool @paths
~~~

Illustrative example; the hypothetical tool must exist and be authorized. Distinguish:

- `@paths` is **splatting** array elements into arguments for invocation.
- `$paths` as an expression can be handled by pipeline/parameter binding depending on command type and position.
- An empty array element can be passed as an empty argument in PowerShell versions/native argument modes that support it; some legacy native quoting behaviors may not preserve it as expected.
- Splatting a hashtable to a cmdlet binds **named parameters**.

### Named splatting on a cmdlet

~~~powershell
$options = @{
    LiteralPath = '.\Quarter 1.txt'
    ErrorAction = 'Stop'
}
Get-Item @options
~~~

A splatted hashtable is neither an OS environment nor a string command script; key/value binding is handled by PowerShell per the cmdlet's parameter contract.

### Error-handling note

Failure to spawn a command differs from a native executable spawning successfully and returning nonzero. During review, capture `$?`, `$LASTEXITCODE`, or terminating/non-terminating error records appropriate to the command type.

## 32. PowerShell argument boundaries with `--` and `--%`

PowerShell has an **end-of-parameters** marker `--` in certain contexts, while `--%` (the stop-parsing token) is a special mechanism for native commands on Windows.

### `--` is not identical across every layer

- With certain PowerShell cmdlets, `--` terminates parsing of named parameters.
- When invoking a native utility, the utility itself may also treat `--` as end-of-options if passed through.
- Not every command/tool supports the marker or matches POSIX semantics.
- Filenames starting with `-` still depend on the target tool's option parser.

### `--%` is not a portable solution

The `--%` token is tied to Windows native command invocation, has restrictions with interpolation and redirection, and is not a general mechanism on Linux/macOS PowerShell. Never insert `--%` into a cross-platform script just because a command contains a backslash.

**Review must verify:** Which shell parses the token, which version/OS, whether the token reaches the target, and whether the target handles empty quotes and backslashes properly.

## 33. PowerShell 5.1 and PowerShell 7.x: native argv is not completely uniform

PowerShell 7.3+ introduced improvements and options for passing arguments to native commands, where `$PSNativeCommandArgumentPassing` supports modes such as `Standard`, `Windows`, and `Legacy` depending on platform and version.

### Implications

- Preserving embedded quotes and empty-string arguments can differ between legacy behavior and newer modes.
- Native commands on Windows may use C runtime argv parsing or custom parsing.
- Batch/CMD invocations can be handled differently from regular executables.
- `Start-Process -ArgumentList` has joining/quoting rules and does not guarantee each array element becomes a separate OS argv entry in every scenario.

### Proper review approach

1. Record the PowerShell version and platform.
2. Identify the actual native executable invoked.
3. Use a **trusted argv echo tool in a lab** if argument boundaries affect business logic.
4. Test empty arguments, embedded quotes, trailing backslashes, and Unicode.
5. Document the deployment target contract instead of relying on console output on a dev machine.

### Recommendation

Prefer direct invocation with `&` and structured argument values rather than building a command-line string and calling `Invoke-Expression`. For native Windows apps with custom quoting rules, read the app's documentation and test on the target runtime.

## 34. CMD has different expansion rules from Bash/PowerShell

In Windows CMD, the syntax:

~~~bat
@echo off
set "LAB_NAME=Quarter 1.txt"
echo %LAB_NAME%
~~~

uses `%LAB_NAME%` to expand an environment variable. CMD also has **metacharacters** such as `&`, `|`, `<`, `>`, and parentheses inside batch blocks.

### Quoting in CMD

Double quotes can group a path containing spaces so a native tool receives a suitable command-line fragment, yet both CMD and the target app have their own parsing rules. Single quotes in CMD are **not** a quote delimiter equivalent to Bash.

### Do not copy Bash code into CMD

~~~bash
tool "$file"
~~~

is not how CMD passes environment variables. Conversely:

~~~bat
tool "%LAB_FILE%"
~~~

is not Bash variable syntax.

### Batch review

Before accepting paths containing `&` or `!`, check both CMD parse-time/delayed expansion and application argv parsing, not merely whether two double quotes are present.

## 35. CMD percent expansion and parenthesized blocks

CMD can expand `%VAR%` when parsing **an entire block** inside parentheses, before any `set` command inside executes.

~~~bat
@echo off
set "LAB_MODE=old"
(
    set "LAB_MODE=new"
    echo %LAB_MODE%
)
~~~

In many cases, `echo` still prints `old` because expansion occurred when the block was parsed. This is an expansion-timing bug, **not merely missing quotes**.

### Delayed expansion

CMD can use `setlocal EnableDelayedExpansion` and `!LAB_MODE!` to read the value at command execution time inside the block.

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "LAB_MODE=old"
(
    set "LAB_MODE=new"
    echo !LAB_MODE!
)
endlocal
~~~

### Pitfall

Delayed expansion can interpret `!` in data in ways that strip or corrupt contents. If filenames/arguments contain exclamation marks, do not blindly turn on delayed expansion and assume all cases are fixed. Design batch code per the exact input contract or move complex tasks to an API with explicit argv.

## 36. CMD escaping and batch parameters

In CMD, `^` can escape metacharacters in certain parsing contexts, yet when a command undergoes multiple parsing passes (batch, `call`, `cmd /c`, parentheses), the required escaping changes.

### Factors to inspect during review

- `%1` vs `%~1` in batch: variants handle surrounding quotes differently.
- `%*` represents command-line parameters under CMD/batch semantics, not equivalent to Bash `"$@"`.
- A variable containing `&` or `|` can affect the parser depending on position and expansion form.
- Paths with trailing backslashes/double quotes go through Windows-specific argv parsing.
- Batch has `setlocal/endlocal`, which is environment scoping rather than an argument tokenizer.

### Do not recommend homegrown escape strings

If automation must pass untrusted arbitrary filenames, use a Python/.NET/Node API designed to pass arguments separately and test against the target, or a native tool with an explicit input format. Batch quoting becomes deeply error-prone across nested layers.

## 37. Python `subprocess.run`: argument lists instead of shell strings

Python example:

~~~python
import subprocess

path = "Quarter 1.txt"
completed = subprocess.run(
    ["some-tool", "--input", path],
    check=False,
    capture_output=True,
    text=True,
)
print("status:", completed.returncode)
~~~

Here `path` is one entry in the list; Python does not split it into `Quarter` and `1.txt`.

### Never concatenate strings with `shell=True` for untrusted data

~~~python
# DO NOT use for untrusted data:
subprocess.run("some-tool --input " + path, shell=True)
~~~

The shell can reparse quotes, metacharacters, and substitutions; input crosses from **data** into part of the command source.

### Do not overstate what a list guarantees

- On POSIX, Python passes the list as argv to process-creation APIs.
- On Windows, Python must serialize the list into a command-line string for Windows process creation; most apps using conventional parsing receive the intended arguments, yet custom parsers can still differ.
- An argument starting with `-` can still be treated as a tool option.
- Executable `some-tool` can resolve differently based on PATH/working directory/environment.
- `capture_output=True` carries memory/secret/encoding considerations; never dump raw output unconditionally to logs.

## 38. Python `shlex` is not a general quoting tool for Windows

Python's `shlex` module is useful for POSIX shell-style parsing, yet `shlex.quote` is designed for POSIX shell quoting conventions, **not** Windows CMD/PowerShell quoting.

### Appropriate use case

When forced to build a POSIX shell command string in a controlled environment, `shlex.quote` can quote **one token** according to POSIX shell rules.

### Cases to avoid

- Sending `shlex.quote` output to PowerShell or CMD.
- Manually concatenating strings into nested SSH/`sh -c` and expecting one quote call to protect all layers.
- Passing regex/SQL/JSON values through shlex and assuming the target language is safe.
- Using `shlex.split` on a Windows command line and treating it as identical to target process argv.

**Best practice:** Pass an argument list directly whenever supported by the API; build a shell source string only when the task genuinely requires shell features.

## 39. Node.js `spawn` and `execFile` to preserve arguments

Node.js provides APIs taking a command and an argument list:

~~~javascript
const { spawn } = require("node:child_process");
const child = spawn(
  "some-tool",
  ["--input", "Quarter 1.txt"],
  { shell: false, stdio: ["ignore", "pipe", "pipe"] }
);
child.on("error", err => console.error("spawn:", err.code));
child.on("close", (code, signal) => console.log({ code, signal }));
~~~

### Meaning

- `spawn(command, args, {shell:false})` does not ask a shell to parse a string like `tool --input ...`.
- `execFile` also runs an executable with separate arguments and callback/capture semantics; suitable when bounded output capture is needed.
- `exec(commandString)` typically runs through a shell; if `commandString` is concatenated from untrusted input, review injection risk.

### Do not absolutize

On Windows, `.bat`/`.cmd` and some native programs have different invocation/parsing behaviors; process launch may require a shell or executable-specific handling, in which case apply input validation and platform-appropriate safe APIs. Always handle `error` (spawn failure), `close`, and exit status, not stdout alone.

## 40. Environment, working directory, and executable lookup are also inputs

Even when argv fields are exact, a command can still misbehave because:

- `PATH` points to another executable (or an attacker-writable directory).
- `cwd` differs between an interactive shell and a CI runner.
- `HOME`, locale, timezone, or encoding alters parsers/filenames.
- `IFS`/glob options in Bash alter expansion.
- The shebang interpreter differs across OSes/runners.
- Process privileges/ACLs block reading the file.
- Another tool version uses different option grammar.

### Review template

For command-sensitive automation, record **trusted executable path, argv list, cwd, environment subset, timeout, allowed resources, and expected exit statuses**. Inspecting one quoted line does not prove correctness or safety.

## 41. CI YAML can generate shell source at the next layer

In a CI workflow, YAML is parsed first; provider template expressions may be interpolated next; then Bash/PowerShell parses the `run` block.

~~~yaml
steps:
  - name: Run a fixed command
    shell: bash
    env:
      LAB_INPUT: "Quarter 1.txt"
    run: |
      printf 'input=<%s>\n' "$LAB_INPUT"
~~~

The runner injects the environment entry per provider semantics; Bash sees `"$LAB_INPUT"` as argument data and passes it to `printf`.

### Bug: inserting user data directly into shell source

~~~yaml
# DO NOT do this with untrusted event input:
run: echo "${{ github.event.issue.title }}"
~~~

Here the CI template engine can embed raw data into script text **before** the shell parses it. If the input contains quotes, substitutions, or newlines, the shell source can be altered. Use an environment field or provider data channel rather than building shell source from user-controlled text.

### Not every `$` is handled by the same parser

- `${{ ... }}` is an example of GitHub Actions expression syntax evaluated before Bash.
- `$VAR` is Bash parameter expansion.
- `$env:VAR` is PowerShell environment access.
- `%VAR%` is CMD expansion.

Reviewers must mark **each exact parser layer** and where data flows through it.

## 42. SSH remote commands add another parsing layer

~~~bash
ssh user@host.example.invalid 'printf "%s\n" "$HOME"'
~~~

Local Bash processes the single quotes to pass one argument to the SSH client; the remote side receives the command string and processes it per remote shell/command settings. `$HOME` is not expanded by local Bash, yet can be expanded by the remote shell.

### What to avoid

~~~bash
# DO NOT concatenate untrusted local input into remote shell code:
ssh user@host.example.invalid "tool --path $user_path"
~~~

Local quoting may keep a single argument passed to SSH, yet the remote shell **reparses** the string. Data can turn into remote shell syntax.

### Design

If the remote interface lacks an argv API, consider passing data over stdin/schema-validated config files or a dedicated remote service; keep the command text fixed. Validate for the target parser and enforce authentication, host-key checks, and permissions. A single `shlex.quote` does not solve arbitrary nested shells.

Hostname `host.example.invalid` is strictly a placeholder; never connect to unauthorized systems.

## 43. Docker `exec` and the `sh -c` layer

Against an existing authorized container:

~~~bash
docker exec example-container some-tool --input 'Quarter 1.txt'
~~~

Docker CLI passes the command and arguments per its interface to the runtime; it does not have to invoke `sh -c` to parse a script string.

Compare:

~~~bash
docker exec example-container sh -c 'some-tool --input "Quarter 1.txt"'
~~~

The second form deliberately invokes a shell inside the container, adding **another quoting/parsing layer**.

### Checklist

- Which shell exists inside the image (BusyBox sh, Bash, or no shell)?
- How does `sh -c` handle the script string and `$0`/`$1`?
- Do inputs with spaces, Unicode, quotes, or globs pass through both host and container shells?
- Are runtime cwd, user identity, mounts, and PATH appropriate?
- Are allowed resources constrained and secrets kept out of logs?

A string properly quoted on the host is not guaranteed to keep its boundaries when a shell inside the container reparses text containing data.

## 44. Docker Compose/Kubernetes: list form vs shell form differ

Docker Compose and Kubernetes support command/args settings as lists. In many cases, the list keeps **each element** as one argument rather than a shell command string.

Kubernetes Pod template example:

~~~yaml
containers:
  - name: app
    image: example.invalid/app:demo
    command: ["/app/tool"]
    args: ["--input", "Quarter 1.txt"]
~~~

This is merely a YAML example, not an image to pull. `args[1]` is a value containing a space. No extra "Bash quotes" are needed to preserve a list element.

### When a shell is present

If `command` is `["/bin/sh", "-c"]` and its argument contains script text, a **new shell parsing layer** appears. In that case, review the script string, command substitutions, variables, and positional parameters for the target shell.

### Source of truth

Do not judge merely by looking at quotes in YAML: determine whether the final orchestration API launches the process with an argument list or shell source, along with any launcher wrappers and image entrypoints.

## 45. Code review must trace data flow

~~~mermaid
flowchart TD
    A["User/CI/file/env input"] --> B{"Data or source code?"}
    B -->|Data| C["Preserve structured argument values"]
    B -->|Code| D["Trusted code path and review"]
    C --> E{"Further parser/interpreter?"}
    E -->|Yes| F["Validate for target language"]
    E -->|No| G["Check option and path semantics"]
    F --> G
    G --> H["Test actual argv and exit result"]
    D --> H
~~~

### Patterns to inspect closely

- Unquoted Bash expansion in command-argument context.
- `eval`, `source`, `sh -c` with untrusted data.
- `ssh ... "remote command ..."` with input concatenated into the command string.
- Python `subprocess(..., shell=True)` or Node `exec(commandString)` with untrusted input.
- PowerShell `Invoke-Expression` with strings built from data.
- CMD delayed expansion when input filenames contain `!`.
- `tool $list` instead of Bash `"${list[@]}"`.
- Paths with whitespace, Unicode, leading dashes, and wildcards.
- Producer exit status masked by `tee`/pipeline wrappers.
- Shell profiles/PATH causing a command name to point to the wrong executable.

### Not every "suspicious pattern" is a bug

An unquoted glob may be **intentionally** used to gather filenames. Always ask "is this literal data or an intended pattern language?" before mechanically editing it, or you risk silently changing semantics.

## 46. Linters are assistants, not substitutes for checking argv

For Bash, **ShellCheck** catches unquoted expansions, `for x in $(ls)`, argument lists, and many common traps. For PowerShell, **PSScriptAnalyzer** offers rules on syntax, reliability, style, and certain security practices.

### Workflow with linters

1. Identify the file/script, shebang, and exact interpreter/version.
2. Run tooling approved in CI.
3. Evaluate warnings in business context: is splitting/globbing intentional?
4. Review rule suppressions for valid justification.
5. Add argv echo/data fixtures and integration tests.
6. Verify process identity, PATH, and command side effects.

**Limitation:** A linter cannot prove boundaries hold across YAML → CI → SSH → container → nested shells, nor prove the target application processes values safely.

This lesson is a STEP 4 content-authoring artifact and does not run Content QA or linters against the workspace.

## 47. Command review checklist template

| Component | Reviewer must answer |
| --- | --- |
| Shell | Which Bash/POSIX sh/PowerShell/CMD and version parses it? |
| Command name | Which cmdlet/function/native executable? Is PATH trusted? |
| Input | Literal, CLI input, environment, file, CI expression, or network? |
| Boundaries | What are the expected argc and each argument value? |
| Expansion | Any splitting/globbing, subexpressions, or command substitution? |
| Data type | String, array, hashtable, path, regex, JSON, or shell code? |
| Options | Can the value start with `-`? Is `--` supported? |
| Reparse | Any `eval`, `-c`, SSH, CMD, or template interpolation? |
| Filesystem | Cwd, symlinks, permissions, path traversal? |
| Process | Environment, OS, identity, timeout, encoding? |
| Results | Are status/stdout/stderr of the actual command checked? |
| Security | Is input validated for the **target language**? |

### Useful review comments

Never write merely "add quotes". Point out **which input gets split**, **how argv changes**, **which argument could be misparsed as an option**, **what fix preserves intent**, and **which fixture verifies it**.

## 48. Scenario A — Filename with space split in two

**Code under review:**

~~~bash
input='Quarter 1.csv'
csv-tool --input $input
~~~

**Assessment:** Unquoted parameter expansion can split on whitespace. The utility may receive `--input`, `Quarter`, `1.csv` instead of the two arguments `--input` and `Quarter 1.csv`.

**Fix:**

~~~bash
csv-tool --input "$input"
~~~

**Test:** Using a dummy argv printer, compare `argc`/indices/lengths of each argument. Also test empty input and tabs. If `csv-tool` has specific option grammar, verify `--input=...` or `--input VALUE` per documentation.

**Do not assume:** Quotes do not verify the input path exists or is readable.

## 49. Scenario B — Wildcard in data expands into a file list

**Code under review:**

~~~bash
filter='*.csv'
report-tool --filter $filter
~~~

**Assessment:** The shell can expand `*.csv` into filenames in cwd. Then `report-tool` receives multiple filenames instead of the original pattern — quite different from the app expecting a glob for `--filter`.

**Fix if the pattern is processed by the application:**

~~~bash
report-tool --filter "$filter"
~~~

**Test:** Create a temp directory containing two dummy `.csv` files, test quoted vs unquoted with an argv printer. Check `nullglob`/`failglob` in Bash and `report-tool` option grammar.

## 50. Scenario C — Filename starting with `-`

**Code under review:**

~~~bash
filename='-notes.txt'
cat "$filename"
~~~

**Assessment:** The shell preserves one exact argument, yet the utility may treat `-notes.txt` as an option. This is an **option-boundary** bug, not word splitting.

**Fix on Unix-like systems when the utility supports the marker:**

~~~bash
cat -- "$filename"
~~~

Or for a real file in cwd, use `"./$filename"` as a path not starting with `-`.

**Test:** Test both ordinary filenames and leading-dash filenames; consult the manual when a utility lacks `--` support.

## 51. Scenario D — Empty string shifts positional arguments

**Code under review:**

~~~bash
optional=''
convert-tool --prefix $optional --output result.txt
~~~

**Assessment:** An unquoted empty expansion vanishes; the command receives `--prefix` followed by `--output`, making the parser read `--output` as the prefix value or report a missing argument.

**Fix if empty is a valid value:**

~~~bash
convert-tool --prefix "$optional" --output result.txt
~~~

**If empty means omit the option:** Build a Bash array conditionally instead of passing an option with an empty value.

~~~bash
args=(--output result.txt)
if [[ -n "$optional" ]]; then
    args=(--prefix "$optional" "${args[@]}")
fi
convert-tool "${args[@]}"
~~~

**Test:** No prefix, valid empty prefix, and prefix with spaces; clarify business semantics.

## 52. Scenario E — A list string breaks input boundaries

**Code under review:**

~~~bash
files='a.txt Quarter 1.txt'
archive-tool $files
~~~

**Assessment:** The script cannot tell `Quarter 1.txt` is one name inside a plain string list; whitespace splitting produces three arguments.

**Fix when each filename is known:**

~~~bash
files=('a.txt' 'Quarter 1.txt')
archive-tool "${files[@]}"
~~~

**If filenames come from the filesystem:** Use a glob array or NUL-delimited enumeration instead of parsing `ls` output line by line.

**Test:** Test names with spaces, tabs, newlines, and `*`; check max argv count/size and batching contracts when many files exist.

## 53. Scenario F — `eval` turns input into code

**Code under review:**

~~~bash
# DO NOT run with untrusted input:
command_text="tool --name $user_name"
eval "$command_text"
~~~

**Assessment:** Data no longer stays in an argv entry; `eval` reparses the entire string as Bash source. Input can inject shell syntax, command substitutions, or redirections.

**Fix:**

~~~bash
tool --name "$user_name"
~~~

If multiple dynamic options are needed, build a Bash array; if selecting among commands, use an **allowlist of command paths** and policy-backed lookup table rather than letting input choose arbitrary executables.

**Test:** Dummy inputs with spaces/quotes/semicolons; verify via an argv printer without running impactful payloads.

## 54. Scenario G — `bash -c` shifts `$0`/`$1`

**Code under review:**

~~~bash
name='Quarter 1.txt'
bash -c 'printf "file=<%s>\n" "$1"' "$name"
~~~

**Assessment:** With `bash -c script firstArg...`, the first argument after the script becomes `$0`, leaving `$1` without the intended value.

**Fix:**

~~~bash
bash -c 'printf "file=<%s>\n" "$1"' _ "$name"
~~~

**Test:** Pass an argument with spaces, empty, and wildcard; child prints `$0`, `$1`, `$#`. Never embed filenames directly inside the script source string.

## 55. Scenario H — PowerShell `-Path` treats a filename as a wildcard

**Code under review:**

~~~powershell
$filename = '[report].txt'
Get-Item -Path $filename
~~~

**Assessment:** The value can be treated by the FileSystem provider as a wildcard pattern; literal file `[report].txt` is not selected as intended.

**Fix when input is guaranteed to be a literal path:**

~~~powershell
Get-Item -LiteralPath $filename
~~~

**Test:** Inside a lab directory, compare a file with literal brackets against files named `r.txt`, `e.txt`, etc. that could match the wildcard pattern. Do not use production paths; read the cmdlet's help.

**Remember:** This is a **parameter/provider semantics issue after argv/values are formed**, not Bash word splitting.

## 56. Scenario I — PowerShell string holds both executable and options

**Code under review:**

~~~powershell
$command = 'git --version'
& $command
~~~

**Assessment:** `&` does not parse a whole string into executable plus options; PowerShell looks for a command named literally `git --version`.

**Fix:**

~~~powershell
$command = 'git'
$arguments = @('--version')
& $command @arguments
~~~

**Test:** Use the exact PowerShell version/cmdlet vs native tool; check return code if `git` is available, and test an executable path with spaces via `& 'C:\Path With Spaces\tool.exe' @arguments` in an authorized environment.

**Do not:** Use `Invoke-Expression` as a default fix; it introduces a new shell code parser and raises injection risk.

## 57. Scenario J — CMD batch corrupts `!` characters

**Context:** A script enables `EnableDelayedExpansion` to read `!VAR!` inside a parenthesized block. A user filename contains `!`.

**Assessment:** CMD may interpret `!` as a delayed-expansion delimiter, corrupting literal data depending on context.

**How to review:**

- Identify batch blocks, parsing phases, and when delayed expansion is enabled/disabled.
- Do not assume `"%VAR%"` solves everything since percent expansion has its own parse-time behavior.
- Use fixtures containing `!`, `&`, spaces, parentheses, and trailing backslashes.
- If complex arbitrary user paths must be handled, consider a process API taking an argument list and test on the Windows target.

**There is no single-character escape recipe that works across all nested CMD parsing contexts.**

## 58. Scenario K — CI template injects raw input into Bash

**Code under review:**

~~~yaml
# Design flaw example — do not use with untrusted input:
run: echo "${{ github.event.issue.title }}"
~~~

**Assessment:** The CI template can substitute the raw issue title into the script before Bash parses it. A title containing quotes/metacharacters can alter the shell source.

**Better data-channel design (GitHub Actions illustration):**

~~~yaml
env:
  ISSUE_TITLE: ${{ github.event.issue.title }}
run: |
  printf '%s\n' "$ISSUE_TITLE"
~~~

**Test:** Use fake event data containing spaces, quote chars, and `$(printf demo)` as literal text; expected output is that exact text without executing the substitution. Check every provider/runner layer against docs and never print private content to public CI logs.

## 59. Scenario L — Python `subprocess(shell=True)` with untrusted path

**Code under review:**

~~~python
# DO NOT concatenate untrusted data into shell source:
subprocess.run("tool --file " + path, shell=True)
~~~

**Assessment:** The command string is parsed by a shell; filenames with spaces lose boundaries and metacharacters can become syntax.

**Fix:**

~~~python
subprocess.run(["tool", "--file", path], check=True)
~~~

**Test:** Use a dummy argv-echo executable in an authorized environment; test empty paths, spaces, newlines, and leading dashes. Still validate the tool's option semantics; never treat an argv list alone as a path sandbox.

## 60. Scenario M — Node `exec` mixes data and command

**Code under review:**

~~~javascript
// Do not do this with untrusted text:
exec("tool --name " + userName, callback);
~~~

**Assessment:** `exec` executes the command string through a shell, allowing input to be reparsed.

**Fix when the tool has an executable interface:**

~~~javascript
const { spawn } = require("node:child_process");
const child = spawn("tool", ["--name", userName], { shell: false });
child.on("error", handleSpawnError);
child.on("close", handleExit);
~~~

`handleSpawnError` and `handleExit` are callbacks the application must implement, not built-in globals. Real production code also needs stream/backpressure handling, error capture, and timeouts. For Windows batch/native targets, test runtime parsing before claiming strict boundaries.

## 61. Matrix of symptoms → hypotheses → safe verification

| Symptom | Hypothesis | Safe verification |
| --- | --- | --- |
| File with space splits into two inputs | Bash unquoted expansion | Dummy argv printer + `argc` |
| `*.txt` turns into filenames | Unquoted glob | Temp dir with dummy files |
| Filename `-x` triggers unknown option | Target option parsing | Test `--` if supported, or `./-x` |
| Empty value shifts options | Empty argument disappeared | Compare call with `""` vs no arg |
| `"$*"` merges multiple paths | Wrong positional param forwarding | Compare `"$@"` with argv printer |
| Newline in filename breaks records | Line-delimited protocol | NUL-delimited fixture |
| Quotes inside variable have no effect | Quote text is not reparsed | Bash array, argv echo |
| `eval` executes unexpected syntax | Data reparsed as code | Static review and mock |
| `bash -c` misses `$1` | Forgot `$0` placeholder | Print `$0`, `$1`, `$#` |
| PowerShell `-Path` misreads brackets | Wildcard provider layer | `-LiteralPath` on dummy file |
| PowerShell `& $whole` fails options | Whole string treated as command name | Separate command and arguments |
| Windows native empty argument lost | PS/native version quoting | Test argv on actual runtime |
| CMD filename `!` corrupted | Delayed expansion | Batch fixture inside block |
| CI title alters script meaning | Template injects data into source | Environment data channel |
| SSH remote differs from local | Remote shell reparses | Trace every parser layer |
| Container `sh -c` differs from direct exec | Extra shell layer | Compare list-form args |
| Python `shell=True` hits metacharacters | String parsed by shell | Subprocess argv list |
| Node `exec` risks injection | Shell command string | `spawn`/`execFile` |
| Status 0 yet wrong data | Application schema/contract | Validate artifacts |
| Wrong executable runs | PATH/cwd/launcher context | Inspect executable provenance |

This table offers **hypotheses to investigate**, not proof of root cause. Reviewers must evaluate the exact OS, shell, version, and target command.

## 62. Capstone lab — Verifying argv in Bash

The lab only prints dummy data, uses no network, and modifies no files:

~~~bash
(
    show_args() {
        printf 'argc=%d\n' "$#"
        local i=0
        for item in "$@"; do
            printf '[%d] <%q>\n' "$i" "$item"
            i=$((i + 1))
        done
    }

    printf '\nCase 1: spaces\n'
    file='Quarter 1.txt'
    show_args "$file"

    printf '\nCase 2: empty\n'
    empty=''
    show_args "$empty"
    show_args

    printf '\nCase 3: literal glob\n'
    pattern='*.csv'
    show_args "$pattern"

    printf '\nCase 4: leading dash\n'
    show_args '-notes.txt'

    printf '\nCase 5: array boundaries\n'
    files=('first file' '' 'third*.txt')
    show_args "${files[@]}"

    printf '\nCase 6: forward params\n'
    forward() { show_args "$@"; }
    forward 'one two' 'three' ''
)
~~~

### Predictions

| Case | Argument count | Why |
| --- | ---: | --- |
| 1 | 1 | Space is data inside the value |
| 2 — call with `""` | 1 | Empty string is still an argument |
| 2 — call with no arg | 0 | No field passed |
| 3 | 1 | Quoted wildcard stays literal |
| 4 | 1 | `-notes.txt` is one field; target might treat as option |
| 5 | 3 | Array preserves empty element too |
| 6 | 3 | `"$@"` forwards each positional parameter |

### Limits

Bash `printf '%q'` prints values using Bash-oriented shell escaping. It is not JSON, is not portable to CMD/PowerShell, and can leak data if raw inputs are logged. The lab proves **what positional parameters the Bash function received**; it does not prove every Windows native executable or SSH remote command receives the exact same result.

### Extension

Use Bash `value=$'one\ntwo'` followed by `show_args "$value"` to verify a newline remains in one field. Test unquoted in the lab subshell to observe splitting without touching production filenames.

## 63. Practice exercises with answers

These questions only require analysis or a dummy argv printer. Never run untrusted scripts, never SSH to unknown hosts, and never change machine permissions or print secrets. When a hypothetical command has no real contract, answer from the model and state what must be verified.

### Exercise 1 — Source text and argv

**Question:** How many arguments (excluding argv[0]) does shell source `tool "Quarter 1.txt"` typically pass to `tool`?

**Answer:** One argument with value `Quarter 1.txt`. Quotes in source normally do not become literal characters in the argument.

### Exercise 2 — Unquoted variable

**Question:** With `name='Quarter 1.txt'`, how many arguments can `tool $name` pass?

**Answer:** Typically two under default `IFS`, though glob options/context also apply. Use `tool "$name"` to preserve one field.

### Exercise 3 — Bash single quotes

**Question:** Does `printf '%s\n' '$HOME'` print the HOME variable?

**Answer:** No; `$HOME` is literal text.

### Exercise 4 — Bash double quotes

**Question:** Does `printf '%s\n' "$HOME"` expand HOME?

**Answer:** Yes. The value remains one argument in command context.

### Exercise 5 — Quotes inside a variable

**Question:** Does storing `'"Quarter 1.txt"'` in a variable cause `tool $var` to preserve the file as one argument?

**Answer:** No. Quotes emerging from expansion are data and are not reparsed by Bash as syntax. Store a value without extra quotes and invoke `tool "$var"`.

### Exercise 6 — Globbing

**Question:** With `pattern='*.txt'`, how do `tool $pattern` and `tool "$pattern"` differ?

**Answer:** Unquoted can glob into filenames; quoted passes literal `*.txt`. You must know whether the target utility expects a glob pattern or a file list.

### Exercise 7 — Empty argument

**Question:** How does `show_args ""` differ from `show_args`?

**Answer:** The first call receives one empty argument; the second receives zero arguments.

### Exercise 8 — `"$@"`

**Question:** In a Bash wrapper, which expression forwards each positional argument without losing boundaries?

**Answer:** `"$@"`, not `"$*"` or unquoted `$@`.

### Exercise 9 — `"$*"`

**Question:** Given two positional args `one two` and `three`, how many arguments does `"$*"` pass?

**Answer:** One joined argument, using an `IFS`-based separator; it does not preserve the two boundaries.

### Exercise 10 — Bash array

**Requirement:** Pass two filenames `a.txt` and `Quarter 1.txt` as two arguments.

**Answer:**

~~~bash
files=('a.txt' 'Quarter 1.txt')
tool "${files[@]}"
~~~

Verify that `tool` supports multiple files and check its option grammar.

### Exercise 11 — Leading-dash filename

**Question:** Filename `-notes.txt` is quoted, yet the utility reports invalid option. Why?

**Answer:** That is post-shell option parsing. If the utility supports it, use `--`; for a path in cwd, use `./-notes.txt`.

### Exercise 12 — `--` is not universal

**Question:** Does every application support `--` to mark end-of-options?

**Answer:** No. You must check the target utility's documentation and tests.

### Exercise 13 — Newline filename

**Question:** Why should filenames not be read from `ls` with `for f in $(ls)`?

**Answer:** Word splitting and line formatting break record boundaries; names with spaces, newlines, or glob characters cannot be distinguished reliably.

### Exercise 14 — NUL delimiter

**Question:** Why are `find -print0` and `read -d ''` useful on Unix?

**Answer:** Filenames cannot contain NUL bytes, so NUL separates records more safely than newlines. Requires appropriate tool and shell support.

### Exercise 15 — `read -r`

**Question:** What does `IFS= read -r line` preserve?

**Answer:** Prevents trimming leading/trailing IFS whitespace and preserves literal backslashes per Bash `read` semantics, though it is not a binary parser.

### Exercise 16 — Command substitution

**Question:** Does `result=$(printf 'hi\n\n')` preserve both trailing newlines?

**Answer:** No. Bash command substitution strips trailing newlines from captured stdout.

### Exercise 17 — printf format

**Question:** Why can `printf "$user_value"` be inappropriate?

**Answer:** Input becomes the format string, so directives can alter output. Use `printf '%s\n' "$user_value"`.

### Exercise 18 — Redirection

**Question:** Does `tool "$input" >"$output"` pass `output` as an argument to `tool`?

**Answer:** No. The shell opens the output file for redirection; permissions, overwrite, and symlink handling require separate review.

### Exercise 19 — Path traversal

**Question:** Does `tool -- "$base/$relative"` automatically protect against `../secret`?

**Answer:** No. Quotes/`--` protect argument/option boundaries, not filesystem traversal. Policy-based containment is needed.

### Exercise 20 — `eval`

**Question:** Is `eval "$command_string"` safe just because the string is inside double quotes?

**Answer:** No. `eval` reparses the text as shell code. Prefer argv arrays and trusted command paths.

### Exercise 21 — `bash -c`

**Question:** Why can `bash -c 'echo "$1"' "$path"` print an empty string?

**Answer:** The argument after the script becomes `$0`, leaving `$1` unset. Add a `_` placeholder before `"$path"`.

### Exercise 22 — PowerShell single quotes

**Question:** Does PowerShell `'Hello $name'` interpolate `$name`?

**Answer:** No. Single-quoted strings preserve literal values under PowerShell grammar.

### Exercise 23 — PowerShell double quotes

**Question:** Does PowerShell `"Hello $name"` interpolate the variable?

**Answer:** Yes. For expressions or properties, use a subexpression `$(expression)` when needed.

### Exercise 24 — PowerShell literal quote

**Question:** How do you write a single-quoted PowerShell string containing `It's ready`?

**Answer:**

~~~powershell
'It''s ready'
~~~

### Exercise 25 — `-LiteralPath`

**Question:** Why might `Get-Item -Path '[report].txt'` fail to find the literal file?

**Answer:** FileSystem provider `-Path` uses wildcard semantics. Use `-LiteralPath` when the cmdlet supports it and a literal filename is intended.

### Exercise 26 — Invocation operator `&`

**Question:** Is `& 'git --version'` equivalent to `& 'git' '--version'`?

**Answer:** No. The first string combines name and option and may be searched as one command name. Separate executable and arguments.

### Exercise 27 — PowerShell splatting

**Requirement:** Pass two values—one with spaces and one empty string—as two argument elements.

**Answer:**

~~~powershell
$argv = @('Quarter 1.txt', '')
& $tool @argv
~~~

Preserving empty argv elements with native executables must be tested on the target PS version and runtime.

### Exercise 28 — Windows native app

**Question:** Why can PowerShell quoting differ between 5.1 and 7.3+?

**Answer:** Native argument-passing modes and Windows command-line parsing changed; test embedded quotes, empty args, and trailing backslashes on the target.

### Exercise 29 — CMD single quotes

**Question:** Does CMD treat `'Quarter 1.txt'` like Bash single-quote grouping?

**Answer:** No. CMD quoting differs from Bash; use syntax appropriate to CMD and the target program.

### Exercise 30 — Delayed expansion

**Question:** Why can a filename containing `!` get corrupted when CMD enables `EnableDelayedExpansion`?

**Answer:** `!` can participate in variable expansion during CMD parsing phases. Test inputs and choose a suitable argument-passing mechanism.

### Exercise 31 — Python process argv

**Question:** How does `subprocess.run(["tool","--file",path])` preserve a path with spaces?

**Answer:** The path is one element of the argument list; Python does not split it on spaces like unquoted Bash expansion. Target tool and Windows parsers still require verification.

### Exercise 32 — Python `shell=True`

**Question:** Why is concatenating `"tool --name " + userInput` with `shell=True` dangerous?

**Answer:** Input is reparsed by the shell as a command string, potentially altering syntax or causing command injection.

### Exercise 33 — `shlex.quote`

**Question:** Can `shlex.quote` output be used directly for CMD or PowerShell?

**Answer:** No. It targets POSIX shell quoting, not every shell or platform.

### Exercise 34 — Node `spawn`

**Question:** What is the key difference between `spawn("tool", ["--name", userName], {shell:false})` and `exec("tool --name " + userName)`?

**Answer:** `spawn` takes an argument list; `exec` typically uses a shell to parse a command string, introducing splitting and injection risks.

### Exercise 35 — GitHub Actions expression

**Question:** Why is inserting raw `${{ github.event.issue.title }}` directly into a Bash `run` block dangerous?

**Answer:** The expression can be expanded by the provider into raw shell source before Bash parses it. Pass values via controlled environment/data channels.

### Exercise 36 — SSH command string

**Question:** Does local Bash quoting prevent all remote shell parsing?

**Answer:** No. An SSH remote command can be reparsed by the remote shell; identify boundaries and use data protocols instead of concatenating input into source.

### Exercise 37 — Docker `sh -c`

**Question:** How does direct container executable invocation differ from `docker exec ... sh -c '...'`?

**Answer:** `sh -c` introduces an extra shell parser inside the container; list args/direct exec have different process argument semantics.

### Exercise 38 — Command log text

**Question:** Does a log entry `tool a b` prove the utility received exactly two arguments `a` and `b`?

**Answer:** No. Loggers may concatenate fields and lose quoting; test with an argc/argv printer in a lab using dummy data.

### Exercise 39 — Useful review comment

**Requirement:** List the elements needed in a comment fixing `tool $file`.

**Answer:** Input provenance, shell context, test cases with spaces/globs/empty, actual argv before/after, fix `tool "$file"`, option/path semantics, and verification test.

### Exercise 40 — Full boundary trace

**Requirement:** List at least six layers/sources to inspect when user input flows from CI to a remote command.

**Answer:** CI YAML parsing; provider template interpolation; runner shell; SSH client argv; remote server/shell command parsing; utility option/path parser; environment/PATH; filesystem privileges; stdout/stderr/status. Never quote at a single layer and declare the whole pipeline safe.

## 64. Checklist for reviewing quoting and argument boundaries

- [ ] I know whether the command is parsed by Bash, sh, PowerShell, CMD, or an API.
- [ ] I know the shell/PowerShell version and OS of the target runner.
- [ ] I distinguish source quotes from literal quote characters inside argv.
- [ ] I identify whether the input is data, a pattern, a path, or shell source code.
- [ ] I record the source and trust level of each input value.
- [ ] I know the expected argc and each argument value at the target.
- [ ] I do not rely on a concatenated log line of arguments to infer boundaries.
- [ ] I test spaces, tabs, newlines, and Unicode values.
- [ ] I test an empty string vs an omitted argument.
- [ ] I spot unquoted parameter expansions in Bash command contexts.
- [ ] I distinguish word splitting from pathname expansion.
- [ ] I check Bash IFS/glob options when behavior depends on them.
- [ ] I know double quotes preserve one field for scalar expansion.
- [ ] I know Bash single quotes suppress variable interpolation.
- [ ] I know quotes inside a variable are not reparsed as shell quotes.
- [ ] I do not use a single string as a list of multiple filenames.
- [ ] I use Bash arrays and `"${array[@]}"` for structured args.
- [ ] I use `"$@"` when forwarding positional arguments.
- [ ] I distinguish `"$@"` from `"$*"` and unquoted `$@`.
- [ ] I do not use `for f in $(ls)` to parse filenames.
- [ ] I know NUL-delimited record protocols when filenames may contain LF.
- [ ] I understand command substitution strips trailing newlines.
- [ ] I use `printf '%s'` with input data instead of arbitrary format strings.
- [ ] I distinguish literal filenames from glob/regex pattern inputs.
- [ ] I check `-`-prefixed paths against the target's option grammar.
- [ ] I verify whether the utility supports `--` before using it.
- [ ] I know quoting does not prevent path traversal/symlink/permission errors.
- [ ] I distinguish redirection operands from command arguments.
- [ ] I do not allow untrusted data to become `eval`/`sh -c` source.
- [ ] I know `bash -c` assigns the first argument after the script to `$0`.
- [ ] I do not treat one layer of quoting as enough across nested shells.
- [ ] I flag which processes execute code under elevated privileges.
- [ ] I verify PATH/command provenance when invoking executables.
- [ ] I do not habitually use `Invoke-Expression` to fix quoting.
- [ ] I distinguish PowerShell expression, argument, and native invocation modes.
- [ ] I understand PowerShell string variables can hold spaces without Bash IFS splitting.
- [ ] I know PowerShell single/double-quoted string semantics.
- [ ] I use `$()` when a subexpression is needed in an expandable PowerShell string.
- [ ] I use `-LiteralPath` for literal filenames when supported by the cmdlet.
- [ ] I do not treat `-LiteralPath` as replacing all application input validation.
- [ ] I know `& $tool @args` differs from `& 'tool --options'`.
- [ ] I use arrays/hashtable splatting per the command's parameter contract.
- [ ] I test empty arguments and embedded quotes on the PowerShell native target.
- [ ] I do not assume PS 5.1 and 7.x have identical native argument behavior.
- [ ] I know `$PSNativeCommandArgumentPassing` depends on version and platform.
- [ ] I do not misuse `--%` in cross-platform PowerShell scripts.
- [ ] I know CMD single quotes do not group text like Bash.
- [ ] I understand CMD parse-time percent expansion inside blocks.
- [ ] I check delayed expansion when data contains `!`.
- [ ] I do not invent an escape scheme intended for all nested CMD parsers.
- [ ] I prefer Python subprocess argv lists over `shell=True` for untrusted data.
- [ ] I do not use `shlex.quote` as a Windows PowerShell/CMD quoting tool.
- [ ] I prefer Node `spawn`/`execFile` when structured args are needed.
- [ ] I check `error`, exit status, and streams from the proper child process source.
- [ ] I distinguish JSON/YAML quoting from shell quoting.
- [ ] I do not embed untrusted CI expressions directly into shell source.
- [ ] I use provider environment/data channels when passing CI event values.
- [ ] I identify local-shell and remote-shell boundaries over SSH.
- [ ] I do not expect direct local quoting to stop remote command reparsing.
- [ ] I distinguish Docker direct exec from `sh -c` inside a container.
- [ ] I distinguish Kubernetes list-form args from a shell script string.
- [ ] I check executable path/cwd/env and runner/OS versions.
- [ ] I know a PATH containing user-writable directories risks command hijacking.
- [ ] I preserve stderr/stdout and exit status of the exact command while debugging.
- [ ] I check whether the target option parser can interpret data as options.
- [ ] I review filesystem/path permissions and symlink risks separately.
- [ ] I use dummy data and temporary directories when verifying argv.
- [ ] I do not run dangerous payloads to prove an injection risk.
- [ ] I do not print raw credentials, access tokens, or private user filenames into logs.
- [ ] I treat ShellCheck/PSScriptAnalyzer as aids, not replacements for review.
- [ ] I state root cause, fix, test inputs, and expected argv in review comments.
- [ ] I verify behavior after fixes on the actual deployment shell/OS/runtime.
- [ ] I know proper quoting is a common prerequisite, not an end-to-end security guarantee.

## 65. Key takeaways

**Proper quoting must be evaluated through actual argv.** In Bash, source quotes control shell parsing; quoted scalar expansion normally preserves one value, whereas unquoted expansion can undergo word splitting and pathname expansion. A filename with spaces, an empty string, a wildcard, or a newline must not turn into multiple arguments simply because a script used a string list, `for x in $(ls)`, or unquoted `$variable`. For multiple arguments, use a Bash array `"${array[@]}"` or `"$@"` to keep every boundary intact. For arbitrary Unix filenames, a NUL-delimited protocol prevents losing records to newlines.

**Preserving argument boundaries does not solve option parsing.** Quotes may ensure a utility receives `-notes.txt` as one argument, yet the target can still treat it as an option; `--` works only for tools that support it. Likewise, a quoted path containing `..` can still traverse directories; symlinks/ACLs, filesystem rules, and cwd must be reviewed separately. Regex, globs, JSON, and shell code are **different languages** evaluated after argv is built. Input must be validated at the final parser.

**Bash, PowerShell, CMD, and process APIs do not share one set of escaping rules.** PowerShell has object/parameter binding, `-LiteralPath`, and `&`/splatting; native executables on Windows involve additional command-line parsing and version-dependent behavior. CMD has percent/delayed expansion, where `!` and parenthesized blocks easily cause bugs. Python `subprocess.run([...])` and Node `spawn(command, args, {shell:false})` generally preserve structured arguments better than building shell command strings, yet still require checking application/Windows target parsers and process environments.

**Every additional parsing layer introduces a new boundary.** CI template expressions can be substituted before Bash runs; SSH remote commands can be reparsed by the remote shell; container `sh -c` adds another interpreter. `eval`, `Invoke-Expression`, and `shell=True` on untrusted strings feed data into source code, increasing command-injection risk. Prefer schema-checked argv/data-channel APIs, trusted executable paths, least privilege, and assertions on expected arguments instead of intuitively "adding more quotes".

**Best review workflow:** Identify shell/OS/command versions; trace input from origin to target; record expected `argc`/argv or named parameters; check splitting, globbing, empty values, leading dashes, redirections, nested parsers, and exit status; run fixtures in a safe environment; compare actual arguments with the contract; and fix **the exact layer at fault**. Never log raw secrets or run destructive tests to prove a quoting issue. That keeps Bash/PowerShell scripts accurate, portable, and diagnosable.

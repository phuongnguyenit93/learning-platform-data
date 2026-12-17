# Observing Arguments After Parsing

You type `tool "report final.txt"`, yet the program reports receiving **two** files; or a command looking like `--output ""` fails to receive the empty argument; or `*` unexpectedly expands into a list of hundreds of paths. To diagnose accurately, do not merely re-read the typed command line: determine **how many arguments the program actually received, what each argument contains, and at which step they were produced**.

In the **Troubleshooting** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson focuses on observing arguments **after the shell parses, expands, and prepares the invocation**. This is a foundational technique when handling quoting, paths with spaces, environment variables, pipelines, scripts, PATH, and exit codes, while distinguishing Bash, PowerShell, and Windows environments. You will build non-destructive tests, understand the limits of observation methods, and apply fixes **at the exact right layer**.

> **Safety:** Examples prioritize `printf`, shell functions, and test variables; there is no need to read secret files, disable security controls, or run programs that write/delete data. Argument-inspection tools can **print passwords, tokens, or internal details** if run with real values. Use **dummy arguments** only; in production never enable argv dumps or tracing on invocations containing secrets.

## 1. Learning Objectives

After this lesson, you can:

- Explain the flow **source text -> parser -> expansion -> arguments/argv -> program's option parser**.
- Distinguish one argument containing spaces, multiple arguments, an **empty argument `""`**, and **no argument**.
- Use Bash/POSIX shells to measure `$#`, iterate `"$@"`, print each argument with its index, and verify counts.
- Distinguish the shell stripping syntactic quotes from cases where **literal quote characters actually belong inside the argument**.
- Recognize how word splitting, pathname expansion/globbing, command substitution, tilde, brace expansion, and `IFS` affect results.
- Use `set --`/functions as a safe "observation station" without writing files or depending on what `ps` displays.
- Understand that `argv[0]`, script arguments, `$0`, `$1`, `"$@"`, exit status, and program name are related yet distinct concepts.
- Distinguish `argv` received by a program from **options the program parses itself** (`--`, `-x`, `-abc`, positional arguments).
- Point out differences among Bash, Zsh, Fish, PowerShell, and CMD; understand PowerShell's limitations when invoking native executables on Windows.
- Know why `ps`/Task Manager, `set -x`, or `echo "$*"` **are insufficient to confirm exact argument boundaries**.
- Diagnose multi-layer invocation chains: scripts, `bash -c`, PowerShell, `cmd /c`, SSH, `xargs`, and CI.
- Design **redacted**, data-minimized logging and regression tests for edge cases.

## 2. Accurate Model: Command Text Is Not `argv`

Suppose you are in **Bash** and type:

```bash
example-tool --output "build report.txt" --mode=fast
```

Bash does **not** send this raw line of text as a "single parameter." It parses syntax, performs applicable expansion steps, strips quotes used to protect syntax, and then prepares program execution.

```text
User / script:       example-tool --output "build report.txt" --mode=fast
                                  |
                                  v
                         Shell parsing / expansions
                                  |
                                  v
                       command + argument boundaries
                                  |
                     +------------+------------+
                     |            |            |
                  --output   build report.txt  --mode=fast
                     |            |            |
                     +------------+------------+
                                  |
                                  v
                       Process execution / argv
                                  |
                                  v
                     Application's option parser
                                  |
                                  v
                   output="build report.txt"; mode="fast"
```

In the POSIX model, a program receives an array of NUL-terminated character strings; for a normal native executable, `argv[0]` corresponds to the invocation name/path supplied by the launcher, and subsequent elements are arguments. **The meaning of `--output`/`--mode` is decided by the target program**, not by Bash.

### 2.1. Four Layers Very Easily Mixed Up

| Layer | Who Processes It? | What Can Change |
| --- | --- | --- |
| Source text | User, script, template | Quotes, backslashes, `$VAR`, `*`, `;`, `|` |
| Shell parsing/expansion | Bash/Zsh/Fish/CMD/PowerShell | Argument count, values, globs, redirections, pipelines |
| Process invocation | OS + runtime/launcher | Executable, argv/command line, cwd, environment, stdin/stdout/stderr |
| Application option parsing | `tool`/CLI library | Flags, option values, positional arguments, errors |

Observing `argv` shows only the **product after the shell prepared the call**. It does not reveal how the program interpreted `--foo`, nor can it reliably reconstruct how the user originally placed quotes.

### 2.2. Syntactic Quotes Usually Do Not Appear Inside Arguments

In Bash:

```bash
printf '<%s>\n' "alpha beta"
```

`printf` receives **one string** `alpha beta` containing a space, without the surrounding `"` characters. For quotes to become **data**, you must construct a string that actually contains them:

```bash
printf '<%s>\n' '"alpha beta"'
```

Illustrative output:

```text
<alpha beta>
<"alpha beta">
```

Do not infer from quotes appearing or disappearing in output that the program "read all arguments properly"; print the count and boundaries of every element.

### 2.3. What Does Not Belong to `argv`?

`> result.txt`, `< input.txt`, `| filter`, and `2>&1` on a Bash command line are normally **shell redirection/pipeline syntax**, not `argv` elements of the adjacent command. `APP_MODE=test tool` in Bourne-style shells normally sets environment for `tool`, not passing `APP_MODE=test` as an argument to `tool`.

Conversely, when quoted or escaped to become **data characters**, strings like `>` or `*` can be ordinary arguments. The difference lies in **which context the parser processes the character in**.

## 3. Three Questions to Answer Before Hunting the Bug

When a command behaves unexpectedly, ask:

1. **Who is the first parser?** Does the local terminal use Bash, Zsh, Fish, PowerShell, or CMD? Is the command in a file/script or typed directly?
2. **Which program does the call actually reach?** Alias, shell function, builtin, executable on PATH, wrapper script, or IDE/CI launcher?
3. **Which argument boundaries does the target program receive?** Element count, empty strings, whitespace, wildcards, literal quotes, bytes/encoding, and order?

Only then check whether the program's option parser requires `--`, `--name=value`, absolute paths, or another data format.

### 3.1. Do Not Rush to Edit `PATH` When the Bug Is Quoting

If the shell finds the right `python`, yet passes a path with spaces as two arguments, reinstalling Python or editing PATH will not alter how Bash performs word splitting. Conversely, if **no executable** exists in command lookup, printing another tool's argv will not fix the path.

### 3.2. "One Space" Does Not Mean "One Argument Separator"

In Bash, space and tab characters separate **syntactic words** when unquoted, whereas spaces inside `"..."` normally stay in the **same argument**. Moreover, unquoted expansion results can be split **after the variable expands**. Hence:

```bash
value='alpha beta'
printf '<%s>\n' "$value"  # one argument alpha beta
printf '<%s>\n' $value    # usually becomes two arguments alpha and beta
```

The exact same source string inside a variable can produce different boundaries depending on context.

## 4. Fundamental Measurement in Bash: `"$@"` and `$#`

Inside a Bash function, `$#` is the number of positional arguments; `"$@"` normally expands **each element preserving one argument**, including elements with spaces or empty strings.

```bash
inspect_args() {
    printf 'argc=%s\n' "$#"
    local index=0
    local argument
    for argument in "$@"; do
        printf 'arg[%s]=<%s>\n' "$index" "$argument"
        ((index += 1))
    done
}

inspect_args 'alpha beta' "" gamma
```

Output:

```text
argc=3
arg[0]=<alpha beta>
arg[1]=<>
arg[2]=<gamma>
```

**Important detail:** `<` and `>` here are **characters intentionally printed by `printf`** as visual delimiters; they are not part of the argument unless the caller passed them. `arg[1]=<>` represents **an argument of length 0**, not the absence of an argument.

### 4.1. Why Use `((index += 1))`?

In Bash, the arithmetic expression `((index++))` can return exit status `1` when the old expression value is `0`, causing early termination if the script uses `set -e` in certain contexts. Using `((index += 1))` here lets the loop start at `0` without accidentally signaling an error on the first increment.

### 4.2. Printing 1-Based Indices Is Also Possible

```bash
inspect_args_one_based() {
    local n=1
    local arg
    printf 'received %s arguments\n' "$#"
    for arg in "$@"; do
        printf 'argument %s: <%s>\n' "$n" "$arg"
        ((n += 1))
    done
}
```

Choose numbering by purpose: C `argv` normally starts at index `0` with the program name, while Bash script **positional arguments** `$1`, `$2` start at `1`. Do not conflate the two indexing schemes.

### 4.3. Testing Without Creating Files

You can invoke the function with dummy data:

```bash
inspect_args
inspect_args ""
inspect_args "x y"
inspect_args x y
inspect_args '--flag' '-n' 'file name.txt'
```

These calls touch no real data. Check `argc` first and then match each `arg[n]`; do not look only at printed text.

## 5. A Similar Measurement for POSIX `sh`

Not every environment has Bash installed. If you only need to count and list positional arguments, **POSIX shell** has suitable syntax without `local`, arrays, or `[[ ... ]]`:

```sh
inspect_posix() {
    printf 'argc=%s\n' "$#"
    index=1
    for argument do
        printf 'arg %s=<%s>\n' "$index" "$argument"
        index=$((index + 1))
    done
}

inspect_posix 'a b' '' c
```

`for argument do ... done` is a valid POSIX shell form to iterate over positional parameters, equivalent in intent to `for argument in "$@"; do ...; done`. In this example, `index` is a **normal shell variable**, which can affect the caller's scope if run in the same shell. To avoid side effects in real scripts, use a suitably namespaced variable or wrap the work in a **subshell** if no state return is needed.

### 5.1. POSIX `sh` Has No Bash `${array[@]}`

A file starting with `#!/bin/sh` **cannot depend** on:

```bash
# Bash-specific, not POSIX sh:
declare -a args=(alpha beta)
printf '%s\n' "${args[@]}"
```

However, POSIX `sh` still has **positional parameters**, `set --`, `$#`, `"$@"`, and `case` syntax, sufficient for building most argument-boundary tests.

### 5.2. Note `"$@"` When There Are Zero Arguments

In semantically compliant POSIX-like shells, `"$@"` when `$#` is `0` produces **zero elements**, not an empty string. That differs from `"$*"`, which joins arguments into a string.

## 6. Empty String vs Missing Argument: Two Different Cases

Test in Bash with the defined function:

```bash
inspect_args             # 0 arguments
inspect_args ""          # 1 empty argument
inspect_args '' ''       # 2 empty arguments
inspect_args " "         # 1 argument containing a single space
```

Corresponding table:

| Invocation | Argument Count | Characteristics |
| --- | ---: | --- |
| `inspect_args` | 0 | No positional arguments |
| `inspect_args ""` | 1 | One argument with `length=0` |
| `inspect_args '' ''` | 2 | Two arguments, each empty |
| `inspect_args " "` | 1 | One argument containing one space |
| `inspect_args "" x` | 2 | Empty argument followed by `x` |
| `inspect_args x ""` | 2 | `x` followed by empty argument |

An application may distinguish "option not passed" from "option passed with an empty value"; for instance, `--config ""` might mean an empty config path, whereas omitting `--config` uses a default. Final meaning depends on the **target program's option parser**.

### 6.1. Bash `"$var"` with Unset Variables and Empty Strings

```bash
(
    unset demo_value
    inspect_args "$demo_value"
    demo_value=""
    inspect_args "$demo_value"
    inspect_args "${demo_value-DEFAULT}"
)
```

If `set -u` is off, the first two calls pass **one empty argument**. `-DEFAULT` applies only when the variable is **unset**, so after setting the variable to empty string, `"${demo_value-DEFAULT}"` is also empty. Under Bash `set -u`, reading an unset variable directly can error; use `${demo_value-}` when you want to preserve an empty argument.

### 6.2. `${var-}` and `${var:-}` Are Not the Same

```bash
(
    demo_value=''
    inspect_args "${demo_value-FALLBACK}"
    inspect_args "${demo_value:-FALLBACK}"
)
```

Output:

```text
argc=1
arg[0]=<>
argc=1
arg[0]=<FALLBACK>
```

In Bash/POSIX parameter expansion, `-` handles unset, whereas `:-` handles unset **and null (empty)**. When the goal is observing whether an argument is empty, this difference cannot be overlooked.

### 6.3. `"$@"` Preserves Boundaries, `"$*"` Joins Them

```bash
show_forwarding() {
    inspect_args "$@"
    inspect_args "$*"
}

show_forwarding 'alpha beta' '' gamma
```

The call with `"$@"` normally keeps 3 arguments; the call with `"$*"` produces **one argument** after joining positional parameters with the `IFS` separator (usually space). The joined result loses the fact that the second argument was empty.

**Rule:** In Bash/POSIX shells, when **forwarding the full set of arguments** to another command, use `"$@"`, never `$*`, `"$*"`, or ad-hoc string concatenation.

## 7. Effects of Word Splitting, `IFS`, and Pathname Expansion

In Bash, the shell generally performs expansions in a defined order: brace, tilde, parameter/variable, arithmetic, command substitution, word splitting, filename expansion, and quote removal in applicable contexts. **Not every expansion happens in every syntactic position.**

### 7.1. Unquoted `$var` Can Spawn Multiple Arguments

```bash
(
    value='one two'
    inspect_args "$value"
    inspect_args $value
)
```

Expected under default `IFS`:

```text
argc=1
arg[0]=<one two>
argc=2
arg[0]=<one>
arg[1]=<two>
```

The application did not split the string itself. **Bash** turned an unquoted expansion into multiple words **before calling the function**.

### 7.2. Custom `IFS` Alters Splitting in Bash

```bash
(
    value='red:green:blue'
    IFS=:
    inspect_args $value
    inspect_args "$value"
)
```

In the example above, unquoted expansion yields **3 arguments** `red`, `green`, `blue`, while quoted expansion preserves **one** `red:green:blue`. `IFS` does not carry identical meaning for every expansion type, and has intricate rules around leading/trailing whitespace, empty fields, and non-whitespace `IFS` delimiters. Do not write a homegrown CSV/TSV parser by tweaking `IFS` and assuming empty cells and quotes work.

### 7.3. Globbing Can Unexpectedly Multiply Argument Counts

```bash
# No files needed: actual names depend on current directory.
inspect_args *
inspect_args '*'
```

In Bash when matching files exist, unquoted `*` can expand into **a list of many paths**. Quoted `'*'` is **one argument containing an asterisk**. When there are no matches, default Bash keeps the literal glob, though `nullglob` and `failglob` alter behavior; Zsh/Fish have different rules.

### 7.4. Do Not Use Real Filenames to Prove a Hypothesis

If the current directory holds sensitive data, `inspect_args *` can **print internal filenames**. Use a dedicated authorized test directory or **file-free dummy patterns** to test word splitting. Globbing itself requires real filesystem state, so avoid reproducing it in a production directory.

### 7.5. Command Substitution Can Strip Trailing Newlines

```bash
(
    value=$(printf 'alpha\n\n')
    inspect_args "$value"
)
```

In Bash, command substitution strips trailing newlines from stdout, so `value` may become just `alpha`. If a value contains **interior** newlines, quoted expansion can still keep them inside one argument; unquoted expansion may split on `IFS`. Use structured formats/NUL framing when handling data with newlines instead of inferring boundaries from truncated output.

## 8. Distinguishing Shell Metacharacters from Literal Arguments

In Bash:

```bash
# > inside quotes is data.
inspect_args '>'
```

Versus:

```bash
# COUNTEREXAMPLE: > outside quotes is REDIRECTION,
# not an argument. This command would create/truncate a file if run.
# inspect_args > output.txt
```

Similarly, `;` terminates a command, `|` connects a pipeline, `&` can background a job, `$(...)` runs command substitution, and backslashes strip special meaning depending on context.

### 8.1. A Literal `$` Character

```bash
inspect_args '$HOME'
inspect_args "$HOME"
```

The first passes the literal string `$HOME`. The second passes the **value of the shell's `HOME` variable**. The target program does not automatically expand `$HOME` inside an argument unless specifically designed to do so.

### 8.2. Literal Quotes Inside Arguments

```bash
inspect_args '"quoted text"'
inspect_args \"quoted\ text\"
```

In Bash, both forms create data containing **actual quote characters**; for instance, output may be `arg[0]=<"quoted text">`. That differs from `inspect_args "quoted text"`, which creates a single `quoted text` argument **without quotes**.

### 8.3. Tilde and Brace Expansion

```bash
(
    inspect_args ~
    inspect_args '~'
    inspect_args file-{a,b}.txt
    inspect_args 'file-{a,b}.txt'
)
```

In Bash, unquoted `~` in eligible positions expands to the home path, `file-{a,b}.txt` becomes **two arguments** even when no files exist, whereas quoted strings stay literal. Brace expansion is a **Bash/Zsh feature**, not a POSIX `sh` requirement.

## 9. More Accurate Observation: Length, Escaping, and Bytes

Angle brackets `<...>` reveal spaces and empty strings, yet cannot distinguish tabs from spaces, interior newlines inside an argument, or invisible Unicode characters. A good "observation station" should report **count, order, length, and an unambiguous representation**.

### 9.1. Bash `%q`: Representation Re-Quotable for Bash

```bash
inspect_bash_escaped() {
    local n=0 arg
    printf 'argc=%s\n' "$#"
    for arg in "$@"; do
        printf 'arg[%d]: length=%d, bash-escaped=%q\n' \
            "$n" "${#arg}" "$arg"
        ((n += 1))
    done
}

inspect_bash_escaped '' 'a b' $'line1\nline2' '*' 'a"b'
```

Output depends on Bash version/locale details, yet shows **5 arguments** and distinguishes empty strings, spaces, newlines, literal globs, and literal quotes. `%q` is a **Bash `printf` format extension**; do not assume identical behavior in POSIX `sh`, CMD, or PowerShell.

**Important:** `bash-escaped` output is a *representation* generated by Bash, not the raw byte string containing printed backslashes/quotes. Never feed `%q` output into `eval` or pass it to another shell. Just because a string can be re-quoted **does not make it safe to execute**.

### 9.2. `${#arg}` Is Shell Length, Not Necessarily Byte Count

```bash
inspect_bash_escaped 'café'
```

In an appropriate UTF-8 locale, Bash may count **characters** rather than UTF-8 **bytes**. For symbols combining multiple code points, character count also differs from user-perceived graphemes. Thus for byte-level protocol matching, do not use `${#arg}` as a checksum.

### 9.3. Measuring Bytes via Pipe with Dummy Data

```bash
(
    arg='a b'
    printf '%s' "$arg" | od -An -tx1
)
```

On systems with `od`, output typically shows hex bytes `61 20 62` for `a`, space, `b`. No trailing newline because `printf '%s'` adds none. `od` is an **external utility** that can vary by platform; in examples never send real secrets to stdout or hex dumps.

When checking whether an argument ends with a newline, avoid `echo` since it appends a newline itself. Use `printf '%s' "$arg"` to preserve argument-provided output, keeping encoding in mind.

### 9.4. Fundamental Limit: `argv` Cannot Contain Interior NUL Bytes

On POSIX, each `argv` element is a **NUL-terminated** (`\0`) string, so it cannot contain a NUL byte mid-argument. If source data contains NUL, APIs/shells will disallow, truncate, or error depending on runtime. To pass binary data with NUL, use **stdin/pipes, file descriptors, or appropriate files/APIs**, never forcing it into text arguments.

### 9.5. Observing Bytes Differs from Observing Visual Meaning

Two Unicode strings can **look identical** yet use different code point sequences (e.g., composed vs decomposed accents). Terminals and fonts may also hide control characters. When debugging filenames or API protocols, compare **length, escaped representation, and bytes/normalization** at the right layer; do not rely solely on looking at terminal screenshots.

## 10. `argv` Can Be Right While the Program's Option Parser Still Fails

Shells usually **do not interpret** `-n`, `--output`, or `--foo=bar` by application meaning. After receiving arguments, the application or CLI library itself decides whether they are options, positional operands, or errors.

### 10.1. `--` Ends Options When Supported by the Tool

With many POSIX/GNU-style CLIs:

```text
some-tool -- -strange-filename
```

`--` tells the program to treat subsequent arguments as operands/positional values instead of option flags. Yet **not every executable supports `--`**; check the actual program's help/spec.

Similarly, using `./-strange-filename` when that path is genuinely a file in the current directory avoids arguments starting with `-` without **depending** on every tool understanding `--`. This is an **illustrative path**, not a request to create files.

### 10.2. Option and Value Can Be Two Arguments or One

```text
some-tool --output report.txt
some-tool --output=report.txt
```

The first call normally has **two** arguments after the command, the second **one** argument after the command. Both can mean the same thing if supported by the tool. When an app reports "missing value," check whether it expects `--name=value` or `--name value`, and whether an empty argument disappeared or got globbed.

### 10.3. `-abc` Is Not Guaranteed to Mean Three Flags

Some tools bundle short options `-a -b -c` as `-abc`; others treat `-abc` as a single value or separate option name, and some accept only long options. **Bash does not decide bundling.** Check the receiving program's documentation.

### 10.4. Parser Exit Status Helps Classify Errors

A tool may return nonzero for bad flag syntax, missing files, lacking permissions, or unexecuted commands. Do not assume every CLI uses the same status convention. Capture **stderr + exit code** separately, without printing real secrets/arguments.

### 10.5. `printf` Also Has Its Own Grammar

In Bash, `printf` is a builtin whose first string is a **format**. If you write:

```bash
printf "$untrusted_value"
```

then `%` and escapes can be **interpreted as format specifiers** by `printf`; this is not safe printing for arbitrary data. Choose:

```bash
printf '%s\n' "$untrusted_value"
```

Here the format is fixed and input is a **data argument**. Neither should be used to print real secrets to logs.

## 11. Multiple Consecutive Parsers: `bash -c`, Wrappers, and SSH

A major cause of "dropped quote" bugs is **two or more interpreters** parsing a command across different layers.

### 11.1. Bash `-c`: The First Argument After Code Is `$0`

```bash
bash -c '
    printf "inner arg0=<%s>\n" "$0"
    printf "inner argc=%s\n" "$#"
    printf "inner arg1=<%s>\n" "${1-UNSET}"
' label 'alpha beta'
```

Expected:

```text
inner arg0=<label>
inner argc=1
inner arg1=<alpha beta>
```

With `bash -c 'CODE' NAME ARG1 ARG2 ...`, `NAME` becomes `$0` inside the inner Bash; `ARG1` is `$1`. A common mistake is thinking `NAME` is always the first argument and accidentally losing a value.

### 11.2. Safer Data Forwarding When Using Bash `-c`

```bash
(
    first='alpha beta'
    second=''
    bash -c '
        printf "inner argc=%s\n" "$#"
        n=1
        for arg in "$@"; do
            printf "arg%s=<%s>\n" "$n" "$arg"
            n=$((n + 1))
        done
    ' inner-label "$first" "$second"
)
```

The **outer** shell preserves argument boundaries via `"$first"` and `"$second"`; the **inner** shell iterates `"$@"`. This is far better than interpolating untrusted values directly into the `bash -c` code text.

### 11.3. The Bug of Concatenating Data into Code

Counterexample:

```bash
# COUNTEREXAMPLE: do not run with untrusted input.
# bash -c "some-command $user_input"
```

`$user_input` can contain characters meaningful when the **inner Bash** parses code. Quoting in the outer shell does not guarantee safety in the inner shell. Pass inputs as **positional arguments** to the inner script or use direct `exec`/spawn APIs with an `argv` array.

### 11.4. SSH Normally Adds a Shell Layer on the Remote Machine

```bash
# Illustrative; do not run without authorized remote host access.
ssh demo@host.example 'printf "%s\n" "$HOME"'
```

When local Bash parses this line, single quotes keep `$HOME` literal in the data sent to SSH. An appropriate remote launcher/shell expands `$HOME` **on the server**. Conversely:

```bash
# $HOME is expanded by LOCAL Bash before ssh receives the command string.
ssh demo@host.example "printf '%s\n' '$HOME'"
```

`ssh` typically forwards a **remote command string**, not guaranteeing preservation of every local shell `argv` boundary to the target executable. Hence testing "quoted command on laptop" is **insufficient**; verify the remote shell's parser and avoid embedding untrusted input into command strings.

### 11.5. `xargs` Spawns New Invocations

```bash
# Illustrative with dummy data; xargs/printf are external tools depending on platform.
printf '%s\n' alpha beta | xargs -n 1 printf 'item=<%s>\n'
```

`xargs` parses input, batches into invocations, and launches the program. It is **another argument-splitting/re-assembly layer**, not merely "passing stdout straight into argv." Filenames with spaces/newlines/quotes can break under whitespace-delimited input.

For genuine filename data, prefer producers/consumers supporting **NUL separators**, such as `find -print0` and `xargs -0` on supporting systems, or filesystem APIs. Do not assume NUL-delimited protocols automatically apply just because the shell uses UTF-8.

### 11.6. When Should You Use a Fixed Script Instead of a Command String?

When a command passes through CI YAML, Makefile, container exec, SSH, `cmd /c`, or `bash -c`, each layer may impose its own escaping rules. For complex data, put business logic in **a dedicated script with an explicit interpreter**, passing data via **separated arguments, schema-validated stdin/JSON, or authorized files**. Do not try to fix it by endlessly adding `\` without knowing which layer consumes it.

## 12. PowerShell: Argument Arrays, Functions, and Native Executables Differ

PowerShell has its own parser and object-oriented pipeline. Calling a PowerShell function/cmdlet **is not completely equivalent** to PowerShell constructing a command line for a native Windows executable.

### 12.1. Measuring Inside a PowerShell Function

```powershell
function Show-DemoArguments {
    param(
        [Parameter(ValueFromRemainingArguments = $true)]
        [object[]] $Remaining
    )

    $items = @($Remaining)
    'argc={0}' -f $items.Count

    for ($i = 0; $i -lt $items.Count; $i++) {
        $value = $items[$i]
        if ($null -eq $value) {
            'arg[{0}]=<NULL>' -f $i
        }
        else {
            'arg[{0}]=<{1}>' -f $i, [string]$value
        }
    }
}

Show-DemoArguments 'alpha beta' '' gamma
```

This tests **PowerShell function argument binding**, not byte-for-byte proof of a native process's `argv`. `ValueFromRemainingArguments`, parameter binding, array enumeration, and type conversion follow their own rules; for `-Parameter`, empty argument, or nested array edge cases, test on the target PowerShell version.

### 12.2. PowerShell Call Operator `&` Has Two Cases

```powershell
# Invoking a PowerShell script block in the SAME process:
& { param($value) 'value=<{0}>' -f $value } 'alpha beta'
```

```powershell
# Invoking a native executable if installed; creates a new process:
& git.exe --version
```

`&` is the **call operator**; it **does not by itself imply an OS child process**. For script blocks/`.ps1`, code normally runs in the same PowerShell process in a separate language scope; for native `.exe`, PowerShell asks the OS to launch a new program. When observing `argv`, determine the receiver type first.

### 12.3. Passing an Argument Array to a Native Command

```powershell
# Illustrative only, do not execute without verifying the program.
$arguments = @('--mode', 'test', '--output', 'report final.txt')
& some-tool.exe @arguments
```

Splatting an array expresses an **intentional argument list** at the PowerShell layer, rather than joining into one string with spaces. Even so, Windows native process invocation and PowerShell versions can alter how quotes/empty arguments serialize; **verify with the receiving program** on the real runtime.

Do not use:

```powershell
# COUNTEREXAMPLE: a single string joining arguments, losing explicit boundaries.
$all = '--mode test --output "report final.txt"'
# & some-tool.exe $all
```

An argument containing literal quotes does not split into four arguments just because a human sees spaces in it.

### 12.4. Windows PowerShell 5.1 and PowerShell 7.3+ Differ

On Windows, OS APIs like `CreateProcessW` take a **command-line string** rather than a native POSIX argv array; the target program/runtime may parse that string itself. Windows PowerShell 5.1 and PowerShell 7 handle native argument passing differently, especially with embedded quotes and empty arguments.

PowerShell 7.3+ provides the **`$PSNativeCommandArgumentPassing`** preference variable with modes such as `Legacy`, `Standard`, and `Windows` in supported versions. It can affect how arguments pass; on Windows, the chosen mode for certain executables like `.bat`/`.cmd` can differ from `.exe`. Do not assume the same PowerShell line yields identical argument boundaries across all versions.

### 12.5. `--%` Is a Special Stop-Parsing Token, Not a Universal Solution

Some PowerShell versions on Windows support the `--%` token to stop PowerShell from interpreting part of command text when invoking native applications. It has limitations around platforms, variable expansion, redirection, and dynamic values; **do not use it as a default for passing arbitrary data or secrets**.

When diagnosing native argument parsing, check **PowerShell version + native-argument-passing mode + receiver executable/runtime** rather than blindly inserting `--%`.

### 12.6. Do Not Rely on `Start-Process -ArgumentList` to Assume `argv` Boundaries Are Preserved

`Start-Process -ArgumentList` builds command lines in its own way; in PowerShell versions, a passed array may be joined and callers still need proper quoting. When you need a structured API to pass arguments, check `.NET ProcessStartInfo.ArgumentList` on supported runtimes or a process-spawn library with a clear semantic contract; do not assume that API exists in Windows PowerShell 5.1 on .NET Framework.

### 12.7. Note on Object Pipelines

PowerShell pipelines pass **objects**, not just strings; receiving a `string[]` via a function parameter differs from a native program reading text `argv`. If a command emits multiple output objects, `@(...)` creates a corresponding array, which is **pipeline output**, not the `argv` list of a launched program.

## 13. CMD and Batch: `%1`, `%*`, `%~1`, Quoting, and `cmd /c`

In Windows CMD, do not apply Bash `$@`/`IFS` rules to explain `%VAR%`, `%1`, or `^`. CMD has its own parser; `.bat`/`.cmd` scripts are interpreted by `cmd.exe` with parse-time expansions.

### 13.1. Positional Parameters in Batch

A batch file (illustrative, **no need to create a file** to understand) might contain:

```bat
@echo off
echo First as passed: [%1]
echo First with outer quotes removed: [%~1]
echo All batch parameters: [%*]
```

`%1` usually represents the first argument **as provided by the CMD/batch parser** and may include quotes. `%~1` can strip one outer pair of quotes from the argument. `%*` shows the combined argument string, **not an array structure with reliable boundary metadata** for debugging every edge case.

**Warning:** `echo` in batch is a **text observation after expansions**, not guaranteeing accurate distinction of empty arguments, escapes, `&`, `|`, `<`, `>`, or characters processed by the CMD parser. Never run test snippets with untrusted input interpolated into batch code.

### 13.2. `cmd /c` Adds Another Parsing Layer

```bat
rem Illustrative; child cmd.exe parses the command string.
cmd /d /c "echo hello"
```

If the local caller is PowerShell, PowerShell prepares the argument for `cmd.exe`, and then `cmd.exe` **re-parses** the string it receives. If the local caller is CMD, the parent CMD may also expand `%VAR%` according to its timing before the child parses the rest. Thus you cannot infer the final executable's `argv` solely from inspecting outer text.

### 13.3. `%VAR%` Inside Parentheses Can Expand Early

In CMD batch, `%VAR%` inside a parenthesized block can expand when the **entire block is parsed**, before an inner `set` executes. When using delayed expansion, `!VAR!` has different semantics and causes issues if real data contains `!`.

Do not blindly enable delayed expansion to handle user-supplied paths/secrets; first test **dummy data containing `!`, `%`, `^`, `&`, and spaces** in an appropriate environment.

### 13.4. `call` and Shell Processes

In batch, `call other.cmd` runs another batch file and returns to the caller; `cmd /c other.cmd` spawns a new CMD process. Whether process env persists differs; **that is process/scope behavior**, not just argument quoting. `setlocal`/`endlocal` can also restore batch variables.

### 13.5. Windows Executables Can Parse Command Lines Differently

Not every Windows executable uses the same C runtime and command-line parser. One program using the CRT, another using `CommandLineToArgvW`, and another reading `GetCommandLineW` directly can interpret quotes/backslashes by different rules. A test wrapper in another language may **not reproduce 100%** of the failing executable's parser.

When exact accuracy is required, the **actual receiver** must provide a safe argv debug mode, or you need an instrumented build/harness using the receiver's exact parser; do not treat Task Manager's command-line field as a parsed `argv` array.

## 14. Zsh and Fish: Similar Ideas, Different Syntax/Expansion from Bash

An invocation that works in Bash does not automatically produce the same arguments when entered in Zsh or Fish.

### 14.1. Zsh Does Not Split Scalars Like Bash by Default

```zsh
# Default Zsh without SH_WORD_SPLIT enabled:
value='alpha beta'
print -l -- $value
```

Zsh normally keeps `alpha beta` as **one argument** when a parameter expansion is unquoted, unlike Bash which can split it into two on `IFS`. Zsh has options such as `SH_WORD_SPLIT`, `KSH_ARRAYS`, and `NOMATCH` that alter semantics; do not assume one single mode across all Zsh sessions.

### 14.2. Zsh Arrays Normally Start at Index 1

```zsh
items=(alpha beta)
print -r -- "first=$items[1]"
```

By default in Zsh, `items[1]` is `alpha`; Bash indexed arrays normally start at `0`. Thus probing with `${items[1]}` can yield different results even when syntax looks similar.

### 14.3. Fish Uses `$argv` and List Semantics

Inside a **Fish function**:

```fish
function inspect_fish
    printf 'argc=%s\n' (count $argv)
    set -l n 1
    for argument in $argv
        printf 'arg[%s]=<%s>\n' $n "$argument"
        set n (math $n + 1)
    end
end

inspect_fish 'alpha beta' '' gamma
```

Fish has list variables indexed from `1`; `count $argv` counts elements, and `for argument in $argv` iterates items. Fish normally uses command substitution `(command)` instead of Bash `$(command)`, and lacks identical word splitting for an unquoted scalar. Tests with **empty items** and specific versions must still run on the target Fish runtime.

### 14.4. Unmatched Wildcards Behave Differently

Suppose no files match:

- Default Bash usually keeps the literal wildcard `*.nonexistent`.
- Default Zsh with `NOMATCH` can error with `no matches found`.
- Fish typically errors on unmatched wildcards in many command contexts, with some exceptions.

Thus if a glob produces **0 arguments, 1 literal argument, or an error**, the cause may lie in shell expansion before the executable is even invoked. Diagnostics must record exact shell, version, glob options, and current directory.

### 14.5. You Cannot Replace the Whole Lesson with One `echo "$@"`

Fish uses `$argv`; Zsh has array expansion differences; PowerShell has pipeline objects; CMD has `%*`. Pick a **probe tailored to the exact interpreter**, capturing counts and individual elements instead of copying Bash snippets verbatim to other shells.

## 15. Observing Inside the Receiving Program: More Reliable Than Process Lists

When you need to know **what the receiver actually gets**, a test program capable of printing its argument list after runtime parsing is much closer to the problem than re-reading command text. Do this only with dummy data. The examples below illustrate how to build a **receiver probe**; they do not prove every other program parses identically.

### 15.1. Python: `sys.argv` After Runtime Processing

A **one-liner runnable when Python is installed**:

```bash
# Local Bash; code snippet is an argument to Python -c.
python3 -c 'import sys; print(repr(sys.argv))' 'alpha beta' '' gamma
```

`sys.argv` is the list of arguments Python receives after runtime/OS/launcher preparation. In `python3 -c 'CODE' ARG...`, `sys.argv[0]` is typically `'-c'` and actual arguments follow. If you add `--` **after** `CODE`, do not assume the interpreter strips it: check `sys.argv` for that exact invocation syntax.

To focus strictly on user arguments:

```bash
python3 -c 'import sys; print("argc=",len(sys.argv[1:])); print(repr(sys.argv[1:]))' \
    'alpha beta' '' gamma
```

The second example expects **3 user arguments**: `'alpha beta'`, `''`, `'gamma'`. `repr` distinguishes empty strings and escape sequences, yet still prints values. **Never run with real passwords/tokens.** Python `sys.argv[0]` with `-c` is typically `'-c'`; not a script filename or the OS-invoked application name.

### 15.2. Node.js: `process.argv`

```bash
# Local Bash with Node.js installed:
node -e 'console.log(JSON.stringify(process.argv))' \
    'alpha beta' '' gamma
```

`process.argv` reflects the argv presented by the Node.js runtime after processing options like `-e`. Leading elements of `process.argv` with `-e` differ from running a `.js` file; **do not assume index `2` is always the first user argument** across all Node invocations. JSON representation distinguishes `""`, yet printing still exposes secrets if input is sensitive.

### 15.3. PowerShell as Receiver of a Local Call

```powershell
# A scriptblock with arguments, just to test parameter binding.
& {
    param([string]$First, [string]$Second, [string]$Third)
    'First=<{0}>' -f $First
    'Second=<{0}>' -f $Second
    'Third=<{0}>' -f $Third
} 'alpha beta' '' gamma
```

This is a **PowerShell scriptblock** in the same process; parameters bind per PowerShell semantics. It is a good measurement for diagnosing **PowerShell function invocations**, yet **does not replace** a native executable probe if the bug lies in how PowerShell serializes native arguments.

### 15.4. Measure the Exact Executable Version

If the real app is a Windows C/C++ program, a Python probe on the same machine may not use the same command-line parser. Likewise, Java, Go, or Rust programs may use different runtimes/launchers. When possible, add a **safe diagnostic mode** to the receiver itself (or a test build) to log `argc`, lengths, positional indices, and **redacted representations**.

Never deploy public endpoints/flags printing full `argv` in production. Restrict permissions, enable only in test environments, and purge test logs containing internal data.

## 16. Why `ps`, History, `set -x`, and Logs Do Not Prove `argv` Boundaries

Many diagnostic tools display a **formatted command-line string**, not a complete argument array.

### 16.1. `ps` Is Usually Formatted for Human Reading

```bash
# Illustrative command-list observation only:
ps -ef
```

Depending on OS/tool/options, process displays can join arguments with spaces, truncate output, drop original quotes, display OS-API command-line data, or be restricted by permissions. A line:

```text
tool alpha beta
```

cannot reliably distinguish `tool` receiving **two** arguments `alpha` and `beta` from **one** argument `alpha beta`.

### 16.2. `/proc/.../cmdline` on Linux Can Contain NUL-Separated Data

On Linux, `/proc/<pid>/cmdline` typically presents argument strings separated by NUL; however, the data can be overwritten by the process in argv memory, restricted by permissions/namespaces/containers, or unavailable for zombies. This is a **Linux-specific mechanism**, inapplicable across all Unix/Windows; values can hold secrets. Never dump a production process's `cmdline` into tickets.

### 16.3. Shell History Is Source Text, Not Real `argv`

Bash/Zsh/Fish history stores typed command lines per policy. History might show:

```text
tool "$PATH"
```

yet cannot tell what `$PATH` actually was at that moment, what command substitution emitted, which files a glob matched, or which shell options were active. History can omit commands from scripts/CI and can contain secrets. Use history to trace **command origin**, not as final proof of `argv`.

### 16.4. Bash `set -x` Is Closer to Expansion Yet Still Incomplete

```bash
# Example without secrets:
(
    set -x
    printf '<%s>\n' 'alpha beta' ''
    set +x
)
```

Xtrace shows a representation of the command after expansion; `PS4` format, Bash version, locale, shell output, and stderr redirection affect how it displays. It is **not an ABI-level argv serialization contract**. Furthermore, xtrace can print tokens/passwords after expansion, so **never use it with real credentials**.

### 16.5. `echo "$*"` Destroys Boundaries While Measuring

```bash
show_bad_probe() {
    printf 'joined=<%s>\n' "$*"
}
show_bad_probe 'a b' '' c
```

The joined string `a b  c` cannot accurately reconstruct the original list when items contain spaces. Good probes report **`argc`**, print **each argument separately**, and use escaped/byte formats when needed. Never re-parse `echo` output back into arguments to "verify."

### 16.6. Auditing and Security Logging Can Capture Sensitive Command Lines

Some EDRs, audit daemons, or process-monitoring agents can capture command lines/metadata at process start. There is no way to guarantee secrets passed via `argv` stay invisible just because the process runs fast, is hidden in a terminal, or is quoted. **Do not pass secrets via `argv`** when tools provide proper secret-delivery protocols.

## 17. Reproducible, Non-Destructive Diagnostic Workflow

### 17.1. Recommended Sequence

```text
Task receives wrong parameters
           |
           v
Identify parsing shell/launcher
           |
           v
Run probe with DUMMY DATA
           |
           v
Count argc, print each arg + escaped form
           |
           v
Identify expansion changing boundaries
           |
           v
Separate shell bugs from option-parser bugs
           |
           v
Fix quotes/array/argv API/launcher
           |
           v
Test empty, spaces, tabs, newlines, globs
           |
           v
Write secret-free regression test
```

If the bug happens only in CI/IDE/SSH, repeat the measurement **in that exact context** with dummy data, not only on a developer terminal.

### 17.2. A Minimal Test Matrix

| Test Case | Sample Bash Call | Expected Boundary |
| --- | --- | --- |
| No arguments | `inspect_args` | `0` |
| One empty | `inspect_args ''` | `1`, length `0` |
| Two empty | `inspect_args '' ""` | `2`, each empty |
| Space in path | `inspect_args 'a b.txt'` | `1` |
| Tab character | `inspect_args $'a\tb'` | `1`, contains tab |
| Internal newline | `inspect_args $'a\nb'` | `1`, contains newline |
| Literal wildcard | `inspect_args '*'` | `1`, literal `*` |
| Literal `$` | `inspect_args '$HOME'` | `1`, literal `$HOME` |
| Leading `-` | `inspect_args '-n'` | `1`, literal `-n` |
| Literal quotes | `inspect_args '"a b"'` | `1`, contains `"` |
| Value from variable | `inspect_args "$value"` | `1`, value intact |
| Multiple values | `inspect_args 'a b' '' c` | `3`, exact order |

Samples use Bash-specific `$'...'` when tabs/newlines are needed. Do not carry them into POSIX `sh`, Fish, PowerShell, or CMD unless that interpreter supports equivalent syntax.

### 17.3. Completion Criteria for a Fix

An "argument passing mismatch" bug should only be considered resolved when:

- The **exact executable/script** being invoked is verified.
- The **count and controlled content** of each argument is measured at the receiver/probe.
- The **layer** altering boundaries (local shell, wrapper, remote shell, or option parser) is identified.
- The fix avoids `eval` or uncontrolled string concatenation.
- Edge-case tests pass on all **target shells/runtimes/OSes**.
- No secrets are leaked and no real files/environments were mutated just to gather evidence.

## 18. Quick Symptom-Based Troubleshooting Table

| Symptom | Common Cause | Where to Observe or Fix |
| --- | --- | --- |
| Tool gets 2 paths instead of 1 | Bash unquoted variable splitting | Compare `inspect_args $path` vs `inspect_args "$path"` |
| `--name ""` treated as missing value | Empty argument dropped by wrapper, or app rejects empty | Measure receiver `argc`, then check CLI parser |
| Cannot tell empty from missing | Probe prints only `"$*"` or `echo` | Use `$#` and iterate `"$@"` |
| Tool sees literal `"` quotes | Quotes were escaped as data | Compare `'a b'` vs `'"a b"'` |
| `>` does not appear in `argv` | Shell created output redirection | Quote literal or move redirect as intended |
| `*` turns into multiple filenames | Unquoted glob expansion | Quote `'*'`; check `cwd`/shell options |
| Bash passes literal `*.log` on no match | Default Bash globbing | Check `nullglob`/`failglob`; do not infer from Zsh |
| Zsh reports `no matches found` | Default `NOMATCH` | Adjust glob logic for Zsh and test empty |
| Tabs/newlines in path look normal | Terminal output hides details | Use escaped representation/byte view with dummy data |
| `bash -c` loses first argument | First item after code is `$0` | Supply a `$0` label then pass `$1...` |
| `bash -c`/SSH has quote errors | Multiple parsers, concatenated string | Pass inputs via `argv`/stdin; check each layer |
| Python `sys.argv[0]` is not script name | Invoked with `-c` | Review interpreter CLI semantics |
| Unexpected Node `argv` index | `node -e` differs from running file | Check entry mode and actual array |
| PowerShell function works, `.exe` fails | Native argument serialization/runtime | Test with native receiver on exact version |
| PowerShell 5.1 differs from PowerShell 7 | Different native argument passing modes | Check `$PSVersionTable`, `$PSNativeCommandArgumentPassing` when available |
| CMD `%1` includes quotes while `%~1` doesn't | Batch parameter modifier | Inspect `%1`, `%~1`, yet never treat `%*` as an array |
| `%VAR%` in CMD block gives old value | Parse-time expansion | Check block expansion and delayed expansion |
| A `-filename` treated as an option | App option parser | `--` if tool supports it, or explicit path |
| `printf "$value"` prints wrong | Value used as format string | `printf '%s\n' "$value"` |
| Pipeline has output yet exits `0` | Last stage masks producer failure | Use `pipefail`/`PIPESTATUS` per shell |
| `ps` shows an ambiguous string | Formatter drops `argv` boundaries | Observe receiver with dummy values |
| Fails only in CI, works locally | Different shell, working dir, quoting, launcher | Build probe in exact CI job with dummy values |
| SSH prints local HOME instead of remote HOME | Local expansion occurred | Quote remote expression for right shell |
| Command runs alias/function instead of binary | Command lookup or startup files | Appropriate `type`, `command -v`, `Get-Command` |
| Secret appears in debug output | Trace/probe printing raw `argv` | Stop dump, rotate if exposed, use redacted probe |

### 18.1. Do Not Use One Observation Method to Solve Every Problem

If the bug is in **Bash expansion**, `inspect_args` may suffice. If the bug is in **Windows native command-line parsing**, you need a native receiver on the same runtime or app instrumentation. If the bug is in **CLI option parsing**, right `argc` can still fail option checks; inspect help, error codes, and tool semantics.

### 18.2. Adding Print Statements Can Alter Behavior

Adding `printf` or `echo` after a command can overwrite `$?` before you read it. `set -x` can leak data, and an added probe loop can shift bug timing. To preserve status:

```bash
some-tool --version
rc=$?
printf 'exit_status=%s\n' "$rc"
```

Verify `some-tool` is an authorized executable and prints no sensitive info. For pipelines, default `$?` may reflect only the last stage; measure each stage via the shell's mechanism.

### 18.3. Do Not Use Unescaped Delimiters in Real Logs

The `arg[0]=<...>` format is a **learning illustration**. If an argument contains `>`, newlines, terminal control sequences, or invisible bytes, output can be ambiguous. In real systems, use **structured logging** with lengths, indices, and redacted fields, rather than passing raw untrusted arguments through terminal formatters.

## 19. Practice Exercises with Solutions

All exercises use dummy data. Where Bash/PowerShell is unavailable on a machine, reason through first; if testing, run only in an authorized sandbox shell. Questions about **arguments received by a program** differ from **how the program interprets options**.

### Exercise 1 — Are Quotes Preserved in `argv`?

**Question:** Does `inspect_args "report final.txt"` send `"` characters inside the argument?

**Solution:** No. Bash uses quotes for grouping syntax, followed by **quote removal** before invoking the function. `argc=1`, value is `report final.txt`. To pass actual quote characters, use `inspect_args '"report final.txt"'`.

### Exercise 2 — No Arguments vs Empty String

**Question:** Compare `inspect_args` with `inspect_args ""`.

**Solution:** First has `$#=0`; second has `$#=1` with one length-`0` argument. Inspecting only via `printf '%s' "$1"` cannot distinguish the two cases.

### Exercise 3 — Two Empty Arguments

```bash
inspect_args '' ''
```

**Solution:** `argc=2`, both elements empty. Using `"$*"` loses the boundary between them because they get joined into one string.

### Exercise 4 — Path with Spaces

```bash
path='report final.txt'
inspect_args $path
inspect_args "$path"
```

**Solution:** Under default Bash `IFS`, the first line produces two args `report`, `final.txt`; the second keeps one arg `report final.txt`. This is a shell expansion mistake, not a bug in `inspect_args`.

### Exercise 5 — `"$@"` Differs from `"$*"`

**Question:** A function receives `a b` (one argument with space) and `c` (one argument). How do you forward them intact to a child Bash?

**Solution:** Use `child "$@"` to preserve **2 arguments**. `child "$*"` typically passes **1 joined string**; unquoted `child $*` also triggers word splitting/globbing.

### Exercise 6 — Unset and Null Variables

```bash
(
    value=''
    inspect_args "${value-x}"
    inspect_args "${value:-x}"
)
```

**Solution:** The first expression returns **one empty argument**, because `value` is set albeit empty. The second returns `x`, because `:-` handles null too.

### Exercise 7 — What Does `IFS=:` Change?

```bash
(
    value='a:b:c'
    IFS=:
    inspect_args $value
)
```

**Solution:** In Bash for this simple case, unquoted expansion yields 3 args `a`, `b`, `c`. Quote `"${value}"` to keep it as one string when intended.

### Exercise 8 — Is a Wildcard One Argument?

```bash
inspect_args '*'
inspect_args *
```

**Solution:** First line always passes literal `*` as one argument. Second line undergoes shell pathname expansion in the **current directory**; it may become many paths, stay literal, or error/empty depending on shell/options and matches. Do not run the second line in directories with sensitive filenames unless permitted to print them.

### Exercise 9 — Does Brace Expansion Require Existing Files?

```bash
inspect_args file-{a,b}.txt
```

**Solution:** In Bash, brace expansion produces **2 arguments** `file-a.txt`, `file-b.txt` even if no files exist. This is not `glob` matching the filesystem.

### Exercise 10 — Where Is Tilde Processed?

```bash
inspect_args ~
inspect_args '~'
```

**Solution:** Unquoted tilde in eligible positions is expanded by the shell to the home path. Quoted tilde is passed as literal `~`. Receivers do not expand `~` to `HOME` unless the app implements its own logic.

### Exercise 11 — Are Redirections in `argv`?

```bash
# Analyze on paper only: running would create/truncate a file.
# inspect_args 'hello' > output.txt
```

**Solution:** The function receives only argument `hello`; `>`/`output.txt` are **redirection syntax handled by Bash**. Do not count them as two positional arguments.

### Exercise 12 — `bash -c` and `$0`

```bash
bash -c 'printf "0=%s 1=%s argc=%s\n" "$0" "${1-UNSET}" "$#"' LABEL 'a b'
```

**Solution:** `$0=LABEL`, `$1='a b'`, `$#=1`. `LABEL` is not `$1`, so misusing it can drop a real argument.

### Exercise 13 — CLI Option Diagnosis

**Question:** A program receives exact `['--output', '']` yet reports `invalid output`. Is the bug definitely shell quoting?

**Solution:** No. The shell preserved the empty value; **option parser/application validation** may reject an empty path. Check the CLI contract instead of adding pointless quotes.

### Exercise 14 — Where Does `--` Work?

**Question:** Is `--` a construct forcing **every shell** to stop parsing options for every program?

**Solution:** No. `--` is a convention supported by **individual tools or builtins**. Shells have their own parsers; once `--` becomes an argument to an executable, the executable itself decides whether it ends options.

### Exercise 15 — Why Is `%*` Not Equivalent to `"$@"`?

**Solution:** CMD batch `%*` is a text representation of arguments, not an array with element boundaries preserving all escaping. Bash `"$@"` maintains each positional argument as a separate element. Never use `%*`/`echo` to assert exact `argv` received by a native Windows process.

### Exercise 16 — Do PowerShell Functions and Native Commands Share the Same Parser?

**Solution:** No. PowerShell functions/cmdlets use PowerShell language parameter binding; native executables receive command-line/argv per launcher, OS, and runtime rules. A passing scriptblock probe does not prove an `.exe` receives quotes/empty arguments identically, especially comparing Windows PowerShell 5.1 with PowerShell 7.3+.

### Exercise 17 — Does `ps` Show 1 or 2 Args When Spaces Are Present?

**Question:** Process list shows `some-tool alpha beta`. Does that prove the program received exactly 2 user arguments?

**Solution:** No. `ps` may format arguments into a single text line and cannot reliably reconstruct boundaries. An instrumented receiver with **dummy args** or an argv source with structured boundaries is far more trustworthy. Do not dump process arguments containing secrets into logs.

### Exercise 18 — Bug in SSH or Local Bash?

```bash
ssh demo@host.example "printf '%s\n' '$HOME'"
```

**Solution:** In local Bash, `$HOME` inside outer double quotes is **expanded locally first** before SSH receives the remote command string. To let a POSIX-compatible remote shell evaluate `$HOME`, typically use single quotes on the local side like `ssh host 'printf "%s\n" "$HOME"'`. This still requires checking the **actual remote shell** and policy; never run without SSH authorization.

### Exercise 19 — Why Is `printf "$value"` a Poor Probe?

**Solution:** Because `$value` becomes `printf`'s **format string**; `%` characters and backslash escapes can corrupt output or trigger unintended processing. Use a fixed format `printf '%s\n' "$value"`, capturing `argc` and individual items; never print real secrets.

### Exercise 20 — Designing Regression Tests for Complex Paths

**Scenario:** A CLI works in local Bash yet fails in CI. Inputs include paths with spaces, an optional argument that can be empty, and filenames that can start with `-`. How do you prove the fix is right?

**Suggested solution:**

1. Identify the CI shell/launcher and real executable/runtime, rather than inferring from a developer terminal.
2. Use dummy data such as `'report final.txt'`, `''`, `'-file.txt'`; **never production paths or secrets**.
3. Create a probe function/receiver printing `argc`, each argument index, length, and escaped representation.
4. Test local Bash, the CI shell, and any intermediate wrapper/launcher sequentially; isolate the **first layer altering boundaries**.
5. Fix at the right layer: quote `"$path"`/use `"$@"`, argv arrays, replacing string commands with structured spawn APIs when suitable.
6. If the CLI supports `--`, place it properly to separate `-`-prefixed paths from flags; if unsupported, specify the path explicitly per the tool's API.
7. Verify `''` passes through as an empty argument when contracted, or omit the option when required by the app—never conflating the two.
8. Test spaces, tabs, literal quotes, Unicode, glob characters, empty, and no-argument cases; check stderr/exit status.
9. Never use `set -x`/full argv dumps when real steps carry credentials; use redacted probes or dummy values.
10. Store regression tests in an authorized test suite and document minimum shell/runtime versions.

**Pass criteria:** The real CLI receives exact values per spec; the fix preserves argument boundaries in CI, and tests print no sensitive data.

## 20. Takeaways

- **Command text differs from `argv`.** Shells interpret quotes, expansions, redirections, and pipelines before a program receives arguments; the program's option parser handles another layer afterward.
- **Count first, print each element second.** Bash/POSIX `"$@"` preserves boundaries; `$#` separates no arguments from an empty argument. `"$*"` joins elements and is not a faithful probe.
- **Syntactic quotes normally vanish.** `tool "a b"` passes `a b` without quotes; `tool '"a b"'` passes quotes as data.
- **`""` differs from passing no argument.** An empty argument can affect how CLI parsers pick defaults and validate input.
- **Unquoted Bash variables can undergo splitting and globbing.** For paths/scalars you want kept intact, quote `"$var"`; `IFS` and shell options can alter results.
- **Wildcards and braces are not the same.** Globs depend on filesystem/options; Bash brace expansion generates multiple values without requiring files to exist.
- **Measure in the right place.** Shell functions test expansion; a matching native receiver is needed when the bug is in PowerShell/Windows command-line parsing or CLI runtimes.
- **`bash -c` adds another parser and its own `$0`.** The first element after the script text is `$0`, not `$1`. Use `"$@"` to forward arguments.
- **PowerShell functions/cmdlets and native `.exe`s are not uniform.** Check PowerShell version/mode and each Windows program's own command-line parsing.
- **CMD, Zsh, and Fish have their own syntax.** `%1`/`%*`/`%~1`, Zsh splitting/glob options, and Fish `$argv`/lists are not copies of Bash `$@`.
- **`ps`, history, and xtrace do not preserve exact `argv` boundaries.** They can format, truncate, or record secrets; probes have limited scope and should not run with real credentials.
- **Binary/newline data requires inspecting encoding and bytes.** `${#arg}` can count characters per locale rather than bytes; POSIX `argv` cannot hold NUL mid-argument.
- **Never use data as a format string or shell code.** Choose `printf '%s\n' "$value"`, structured argv APIs, and never `eval` untrusted input.
- **Correctness requires both layers:** right `argv` **and** right option-parser interpretation, plus matching exit status.
- **A reliable fix tests edge cases on the real launcher** using dummy data, not just visually inspecting source text.

## References

The following resources provide authoritative rules on shell parsing, process arguments, and version differences. When implementing, verify against the **actual runtime**:

- [GNU Bash Reference Manual — Shell Expansions](https://www.gnu.org/software/bash/manual/html_node/Shell-Expansions.html): expansion steps, word splitting, pathname expansion, and quote removal.
- [GNU Bash Reference Manual — Special Parameters](https://www.gnu.org/software/bash/manual/html_node/Special-Parameters.html): `$#`, `$*`, `$@`, `$?`, and `$0`.
- [GNU Bash Manual — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html): `set`, `shift`, `getopts`, and builtins.
- [The Open Group — Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): POSIX shell word expansion, `"$@"`, and redirections.
- [The Open Group — exec family](https://pubs.opengroup.org/onlinepubs/9799919799/functions/exec.html): passing `argv` and environment to processes.
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): PowerShell command/argument mode and escaping.
- [Microsoft Learn — about_Parameter_Binding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parameter_binding): parameter binding in PowerShell functions/cmdlets.
- [Microsoft Learn — about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables): `$PSNativeCommandArgumentPassing` when supported by runtime.
- [Microsoft Learn — CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw): Windows process creation and command line.
- [Microsoft Learn — Parsing C Command-Line Arguments](https://learn.microsoft.com/en-us/cpp/c-language/parsing-c-command-line-arguments): one set of Windows C runtime rules.
- [Microsoft Learn — CMD batch parameters](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/call): `call`, `%1`, `%*`, and modifiers.
- [Zsh Manual — Expansion](https://zsh.sourceforge.io/Doc/Release/Expansion.html): Zsh word splitting, arrays, and glob patterns.
- [Fish Documentation — Fish for Bash users](https://fishshell.com/docs/current/fish_for_bash_users.html): Fish arguments, variables, lists, and expansions.
- [Python Documentation — sys.argv](https://docs.python.org/3/library/sys.html#sys.argv): arguments presented to the Python interpreter.
- [Node.js Documentation — process.argv](https://nodejs.org/api/process.html#processargv): arguments presented to the Node.js runtime.

**Conclusion:** When you suspect a command is receiving wrong parameters, measure **"which elements does the receiver see?"** before editing quotes. Separate shell expansion, OS/runtime process invocation, and application option parsing; use probes matching the exact shell/receiver, dummy data, edge-case checks, and keep secrets out of logs. That turns a "mysterious quoting bug" into a repeatable, measurable, evidence-based fix.

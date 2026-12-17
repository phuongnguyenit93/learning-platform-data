# Version conditions for syntax and argument passing

## 1. Why does the same command work on this machine yet fail on another?

A script tested in Bash 5.x on Linux may use associative arrays, `[[ ... ]]`, and `set -o pipefail`. Yet when run via `/bin/sh` on a system using `dash`, the very first parse step can fail. Similarly, a PowerShell line using `&&` works in PowerShell 7+ yet is invalid syntax in Windows PowerShell 5.1. Even after parsing succeeds, **how arguments reach a native executable** can change across shell versions.

Consider a filename with spaces, embedded quotes, and an empty argument:

```text
Caller intent:
argv[0] = converter
argv[1] = --output
argv[2] = C:\Work Area\Report "final".json
argv[3] = --tag
argv[4] = ""       (a zero-length argument)
```

If the invoking layer drops quotes, splits on spaces, or strips `argv[4]`, the child program receives **a different input contract** even though the author sees the exact same command.

The lesson **"Version conditions for syntax and argument passing"** belongs to the **Portability** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. It connects knowledge of shells, quoting, environment variables, PATH, I/O, pipelines, and exit codes to writing verifiable scripts and process-spawning applications across Bash, PowerShell, CMD, and target deployment platforms.

## 2. Learning objectives

After this lesson, you can:

1. Separate portability **by shell language**, **by version**, and **by target executable**.
2. Identify what belongs to POSIX `sh`, Bash extensions, or PowerShell-specific syntax.
3. Identify constructs introduced only in Bash 4+, PowerShell 7+, or newer releases.
4. Explain why POSIX `argv` differs from how Windows turns a command line into arguments.
5. Describe the limits of quoting, splatting, `Start-Process -ArgumentList`, and process APIs.
6. Write preflight checks for shell/version/features before mutating data.
7. Test hard cases: paths with spaces, quotes, empty strings, `\`, Unicode, and names starting with `-`.
8. Choose between compatibility downgrades and documenting a clear minimum supported version.

## 3. Four compatibility layers to evaluate separately

| Layer | Question to answer | Example failure |
|---|---|---|
| **Shell grammar** | Does the interpreter parse this syntax? | `[[ ... ]]` under `dash` |
| **Shell version/feature** | Right shell, yet does it have the feature? | Bash 3.x lacks associative arrays |
| **Native command ABI/argv** | Do arguments arrive intact from caller to target? | Empty argument vanishes in legacy mode |
| **Utility/tool behavior** | Does the binary support that flag and protocol? | GNU `sed -i` differs from BSD `sed -i` |

Additional factors not to overlook: OS, encoding, newlines, filesystem path grammar, locale, and identity. **Syntactic compatibility does not automatically guarantee identical behavior or data.**

## 4. Writing a "version contract" for automation

Before deploying, specify at least:

```text
Shell:        Bash >= 4.0, or POSIX sh (choose one explicit contract)
OS:           Linux/macOS/Windows with actual feature set
CLI tools:    git, sed, find ... and exact options used
Runtime:      Minimum Python/Node/.NET/PowerShell version
Invocation:   direct argv vector or via shell?
Inputs:       quoting/encoding cases that must be supported
Exit/output:  error codes, stdout/stderr, encoding, and timeout
```

Version numbers in this template only illustrate **how to write a contract**, not universal requirements for every script in the module. Once you know the exact features used, verify features/versions on real runtimes instead of trusting labels like "Linux," "Bash," or "PowerShell."

## 5. Which shell is actually running?

On Unix, `/bin/sh` is normally a POSIX `sh`-compliant interpreter; depending on the system, it may be `dash`, `bash` in compatibility mode, or another shell. A file starting with:

```sh
#!/bin/sh
printf '%s\n' 'hello'
```

should never use Bash-only syntax simply because the developer types commands in Bash. If a caller runs the file via `sh script.sh`, the invoked `sh` binary parses the file even if the file carries a Bash shebang.

**The invocation command determines the interpreter.** Shebangs are used by the OS when a script is executed directly under the applicable mechanism; they do not force `sh file` to switch to Bash.

## 6. Bash, POSIX sh, PowerShell, and CMD are different languages

| Capability | POSIX `sh` | Bash | PowerShell | CMD/batch |
|---|---|---|---|---|
| Shell variables | `name=value`, `"$name"` | Like sh plus extensions | `$name`, `$env:NAME` | `set "NAME=value"`, `%NAME%` |
| Conditionals | `[ ... ]`, `case` | Adds `[[ ... ]]` | `if (...)` | `if`/`if errorlevel` |
| General arrays | No Bash-style arrays | Indexed, associative per version | Arrays/objects | No native array equivalent |
| Quoting | Single/double quotes per shell | Like sh, plus extra features | Single/double quotes, backtick escape | `"..."` with own parsing |
| Pipelines | Text/byte streams | Text/byte streams, optional pipefail | Object pipeline, text/bytes at native boundary per mode | Process text/byte pipes under CMD rules |
| Exit status | Numeric `$?` | Numeric `$?`, separate `PIPESTATUS` | Boolean `$?`; native `$LASTEXITCODE` | `%ERRORLEVEL%` |

**Never auto-translate syntax by swapping one character.** Bash `$?` and PowerShell `$?` share a name yet differ in type and meaning, while PowerShell pipelines carry objects so semantics diverge even when commands look similar.

## 7. Portability starts with the chosen interpreter

A script starting with:

```sh
#!/bin/sh
if [ -f "./config.json" ]; then
    printf '%s\n' 'config available'
fi
```

uses basic POSIX sh syntax. Conversely:

```bash
#!/usr/bin/env bash
if [[ -f "./config.json" ]]; then
    printf '%s\n' 'config available'
fi
```

`[[ ... ]]` is a Bash/ksh-style extension, **not POSIX sh**. If targeting minimal environments, POSIX sh may be wiser; if Bash arrays or options are needed, declare Bash honestly and check the version.

**A script valid in Bash is not automatically valid in every Bourne-like shell.**

## 8. Why doesn't `#!/usr/bin/env bash` pin the version?

The shebang:

```bash
#!/usr/bin/env bash
```

asks `env` to locate `bash` via environment/`PATH`, **without locking Bash 4 or 5**. macOS may ship Bash 3.2 by default in certain configurations even while Linux devs run newer Bash. Custom-installed Bash binaries may also sit at different `PATH` positions.

If a script requires Bash 4+ yet only puts this shebang without a runtime check, it can fail mid-execution. Solution: deployment pins the interpreter path/version or the script runs a preflight before side effects.

## 9. POSIX sh lacks Bash arrays

In Bash, indexed arrays preserve argument boundaries:

```bash
args=(--input 'My Reports/2026.csv' --tag '')
printf 'arg=<%s>\n' "${args[@]}"
```

`(...)` and `"${args[@]}"` **are not POSIX sh**. When supporting only POSIX sh, use positional parameters:

```sh
set -- --input 'My Reports/2026.csv' --tag ''
for arg do
    printf 'arg=<%s>\n' "$arg"
done
```

In POSIX sh, `"$@"` keeps each positional parameter as a distinct argument, **including empty strings**. This works cleanly when building argv without arrays, provided you isolate it in a function/subshell or manage overwriting caller positional parameters.

## 10. Bash associative arrays require Bash 4 or later

Example:

```bash
#!/usr/bin/env bash
# Run only when Bash supports associative arrays.
declare -A opts
opts[format]=json
opts[mode]=batch
printf '%s\n' "${opts[format]}"
```

`declare -A` is unsupported in Bash 3.2. **Detect the version before Bash parses syntax invalid in earlier contexts**, or structure code so fallback branches do not force the interpreter to parse unsupported syntax.

When data has only a few fixed keys, POSIX `case`/variables can be more portable than requiring associative arrays. If complex maps are genuinely needed, either accept Bash 4+ in the runtime contract or move the logic to a suitable data language.

## 11. Checking Bash major version via built-in variables

Inside a file **executed by Bash**:

```bash
#!/usr/bin/env bash
if (( BASH_VERSINFO[0] < 4 )); then
    printf 'Bash 4 or later is required\n' >&2
    exit 2
fi
```

`BASH_VERSINFO` is a read-only Bash array holding version components. Requiring Bash 4+ here illustrates guarding a specific feature, not a rule that all scripts need modern Bash.

**Never run this block inside a non-Bash `/bin/sh`** expecting it to detect Bash: `(( ... ))` grammar and `BASH_VERSINFO` are non-portable. To inspect an interpreter from another launcher, spawn the target Bash explicitly and check inside that Bash process.

## 12. Compare versions numerically, not as plain text strings

A buggy condition:

```text
"5.9" >= "5.10"  (lexicographic comparison gives the wrong answer)
```

Versions normally consist of major/minor/patch and occasionally prerelease/build metadata; parse according to each tool's scheme. In Bash, compare `BASH_VERSINFO` elements major first, then minor:

```bash
# Check Bash >= 4.3:
if (( BASH_VERSINFO[0] < 4 ||
      (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] < 3) )); then
    printf 'Bash >= 4.3 required\n' >&2
    exit 2
fi
```

In PowerShell, `$PSVersionTable.PSVersion` is a version object supporting version-aware comparisons. **Never force one parser** onto tools using different schemes such as semantic versioning, release dates, or vendor build strings.

## 13. Capability checks can be stronger than version checks

A tool may have backported features, different build options, or behavioral wrappers. When needing a flag, test the **actual feature** per documentation:

```bash
# Example inspecting a Bash shell option:
if shopt -q globstar; then
    printf 'globstar is currently enabled\n'
else
    printf 'globstar is off or unavailable\n'
fi
```

This only reports **option state** via exit code if the option is recognized; it does not inherently distinguish "currently off" from "absent." Run an isolated test against controlled input (where permitted) or check the tool's capability/version contract for real support.

**Avoid using side-effecting commands** like `rm`, deployment, or database writes to probe capabilities. Probes must be read-only or restricted to an isolated sandbox.

## 14. The chain: parse → expansion → argv → executable

```mermaid
flowchart LR
    A["Source code/script"] --> B["Parser of exact shell/version"]
    B --> C["Variable expansion, quoting, globbing"]
    C --> D["Invocation arguments"]
    D --> E["OS process creation ABI"]
    E --> F["Target executable parser/argv"]
    F --> G["Tool option & data processing"]
```

A script can **parse cleanly** yet fail while building argv. Conversely, a command with flawless argv can fail because that tool version lacks an option.

When debugging, ask: is the bug in **syntax**, **word splitting**, **argument escaping**, **native boundary**, or **tool semantics**? Never solve everything by tossing in extra quotes at random.

## 15. POSIX `"$@"` preserves argument boundaries

Inside a POSIX sh function, `"$@"` expands each positional parameter as a distinct argument. `"$*"` is different: when quoted, it joins all parameters into **a single string** using the first character of `IFS`.

```sh
show_args() {
    printf 'argc=%s\n' "$#"
    for item do
        printf 'arg=<%s>\n' "$item"
    done
}
show_args 'one two' '' 'three'
```

Expect three arguments, with the second empty. Use `show_args "$@"` to forward arguments. Never substitute `show_args $*`: unquoted expansion triggers word splitting and pathname expansion, destroying boundaries.

## 16. Leaving variables unquoted in Bash/POSIX sh alters argv

Example:

```sh
file='My Reports/2026.csv'
printf '<%s>\n' "$file"
```

`"$file"` yields one argument. Conversely, unquoted `$file` in command arguments undergoes **field splitting** on `IFS` and globbing, producing multiple arguments.

Key insight: quoting is a rule of the **shell parsing the command**; calling a process API with an argv array skips shell word splitting. Code should define argument boundaries once rather than joining strings and re-parsing them.

## 17. Empty arguments are real data, not "omitted"

Compare in POSIX shells:

```sh
set -- '--tag' '' 'tail'
printf 'count=%s\n' "$#"
for arg do printf 'arg=<%s>\n' "$arg"; done
```

Expect `count=3` with an empty argument in position two. A target program can distinguish `--tag ""` from passing no argument after `--tag`; that is a CLI contract, not cosmetic detail.

In PowerShell and certain legacy native argument-passing modes, preserving **empty string arguments** has historically been a major compatibility bug. Version tests must verify argument counts and lengths, not just printed non-empty values.

## 18. Single quotes, double quotes, and strings containing quotes

In POSIX-like shells:

```sh
literal='price $5 and "quote"'
printf '%s\n' "$literal"
```

Single quotes shield a literal string from shell expansion (though single-quoted literals cannot directly contain a single quote); double quotes preserve single-argument boundaries while permitting expansions like `$var`.

When input contains double quotes or backslashes, what matters is the **resulting string value after shell parsing**. Never "escape extra just to be safe": a string escaped for Bash will not fit CMD, PowerShell, or JSON.

## 19. `eval` adds parsing passes and breaks portability

Dangerous pattern:

```sh
# DO NOT RUN with user input:
# command_text="converter --input $filename"
# eval "$command_text"
```

`eval` re-parses the string as shell source code, inviting unintended word splitting, variable expansion, or command substitution. Because it relies on shell grammar, differences among Bash, POSIX sh, and PowerShell become even harder to predict.

**Alternative:** keep filenames and values in separate arguments; in POSIX shells use positional parameters, in Bash use arrays, and in Python/Node/.NET use argument-list APIs. Never treat `eval` as a cross-shell quoting adapter.

## 20. Bash arrays and `"$@"` build dynamic argv cleanly

In Bash, when conditionally appending options:

```bash
#!/usr/bin/env bash
args=(--format json)
if [[ -n "${CONFIG_FILE-}" ]]; then
    args+=(--config "$CONFIG_FILE")
fi
args+=(--tag '')

for arg in "${args[@]}"; do
    printf 'arg=<%s>\n' "$arg"
done
# When the tool is verified:
# /path/to/converter "${args[@]}"
```

This requires Bash indexed arrays, not POSIX sh. Each array element is **one argument**, even with spaces or empty strings. Never treat `"${args[*]}"` as equivalent: when quoted, it concatenates elements into a single string.

**Never treat `printf` output as proof every native executable on Windows receives identical boundaries**: Windows command-line serialization and target parsers still apply.

## 21. Bash 3.2, 4.x, and 5.x: example feature differences

| Feature | Compatibility condition | Notes |
|---|---|---|
| Indexed arrays | Available in Bash 3.2 | Not POSIX sh |
| Associative arrays, `declare -A` | Bash 4+ | Absent in Bash 3.2 |
| `mapfile`/`readarray` | Bash 4+ | Replaceable with `while IFS= read -r` |
| `globstar` option | Bash 4+ | Must enable `shopt -s globstar` if used |
| `wait -n` | Bash 4.3+ | Check when waiting for any background job |
| `wait -p` | Newer Bash, commonly Bash 5.1+ | Not for scripts targeting Bash 3 |
| `[[ ... ]]` | Bash extension | Fails in POSIX `sh` |
| `PIPESTATUS` | Bash-specific | Not portable to dash |

Use this table to **pick minimum requirements**; it does not cover every vendor patch or bugfix. Across multiple OSes, shipping a newer Bash can be simpler than maintaining fragile fallbacks, provided the right interpreter is guaranteed to run.

## 22. POSIX sh does not standardize `pipefail`

In Bash:

```bash
set -o pipefail
producer | consumer
status=$?
printf 'pipeline status=%s\n' "$status"
```

`pipefail` exists in Bash and certain other shells, yet **is not a universal requirement in traditional POSIX sh**. A `#!/bin/sh` script running under `dash` can fail immediately on `set -o pipefail`. Never enable it in scripts claiming compatibility with all POSIX sh implementations.

To inspect **every** stage's status in POSIX sh, run commands separately with safe intermediate files or manage pipelines/processes via a supporting runtime; never assume `$?` covers all stages.

## 23. Bash `PIPESTATUS` is easily overwritten by the next command

Immediately after a Bash pipeline, `PIPESTATUS` holds each element's exit status. Running any other command before capturing it overwrites the array.

```bash
# Structural illustration; do not run arbitrary producers:
# producer | consumer
# codes=( "${PIPESTATUS[@]}" )
# printf 'statuses: %s\n' "${codes[*]}"
```

In PowerShell, `$?` and `$LASTEXITCODE` follow a different status model; there is no exact `PIPESTATUS` equivalent across arbitrary native/object pipelines. Exit status handling also varies with shell version, native command settings, and command chaining.

Never treat an entire pipeline as "succeeded" solely because the final stage emitted output.

## 24. Bash globbing and `nullglob` depend on options, not just version

Example:

```bash
files=( ./*.txt )
for file in "${files[@]}"; do
    printf '%s\n' "$file"
done
```

When no file matches, default Bash preserves the literal pattern `./*.txt`. Enabling `nullglob` drops unmatched patterns; enabling `failglob` turns them into errors.

Both **shell option state** and version are script dependencies. For predictable behavior, scope options tightly and handle no-match cases explicitly rather than inheriting interactive startup settings.

POSIX sh lacks associative arrays and `shopt`, requiring portable loops or declaring Bash.

## 25. Regex `=~` in Bash is not equivalent to PowerShell `-match`

In Bash:

```bash
value='report-2026'
if [[ "$value" =~ ^report-[0-9]+$ ]]; then
    printf 'matched\n'
fi
```

`=~` and regex quoting rules are Bash syntax whose details evolved since early Bash releases. In PowerShell, `-match` uses .NET regular expressions and populates `$Matches` in relevant contexts with different semantics.

Never copy regexes or escape rules between Bash and PowerShell assuming boundaries, backslashes, and quoting match. Test regexes against valid and invalid inputs on the actual target version.

## 26. GNU/BSD `sed -i`: same tool name, different contract

`sed` versions differ on in-place editing syntax. Illustrative **only—never run on real files**:

```text
GNU sed:  sed -i 's/old/new/g' file.txt
BSD sed:  sed -i '' 's/old/new/g' file.txt
```

Passing an empty argument `''` is significant to some BSD `sed` builds as the backup extension. This illustrates why **preserving empty arguments** matters in both shells and process APIs.

Never pick syntax solely from Linux/macOS labels; inspect the shipped `sed` implementation/version. For critical files, transform to a new staging file, validate, and publish safely.

## 27. CLI flags carry no universal portability guarantee

| Tool | Implementation-sensitive option | Approach |
|---|---|---|
| `grep` | `-P` (PCRE) | Check support or use portable regexes |
| `sed` | `-i` formatting | Choose matching GNU/BSD syntax |
| `date` | `-d` and date parsing | Use runtime date API or branch per tool |
| `find` | `-print0` in many builds, yet absent from classic POSIX | Capability check when handling arbitrary filenames |
| `xargs` | `-0` absent from classic POSIX | Pair with `-print0` when both support it |
| `readlink` | `-f` differs/missing on many BSDs | Use `realpath` if supported or OS API |
| `stat` | GNU `-c` vs. BSD `-f` | Pick implementation or filesystem API |
| `cp` | `-a` semantics not uniform | Consider `-pR` per contract |

Matching tool names **never guarantee identical output, locale, exit codes, or optional flags**. For cross-platform programs, pin toolchains or avoid unportable flags.

## 28. `find ... -exec ... {} +` can replace unsafe pipelines

For filenames containing spaces/newlines, never rely on line-oriented `find` output followed by word splitting:

```sh
# Illustrative pattern; does not modify/delete files by itself:
# find . -type f -exec some-tool -- {} +
```

POSIX `find` supports `-exec utility_name [argument...] {} +` on compliant implementations, passing filenames directly as arguments without parsing newline-delimited text. Each target tool may still need `--` or have option restrictions.

This reduces reliance on `find -print0`/`xargs -0` when portability matters. Still handle paths starting with `-` and verify target command behavior.

## 29. Windows PowerShell 5.1 and PowerShell 7+ are not the same runtime

**Windows PowerShell 5.1** is the Windows-bundled branch built on .NET Framework. **PowerShell 7+** is the modern cross-platform branch built on modern .NET.

Both share many syntax elements, cmdlets, and automatic variables, yet differ in:

- Newer **operators and syntax** available only in PowerShell 7+.
- Native argument passing behavior, notably starting in PowerShell 7.3.
- Default text encoding and native stdout/stderr handling in several scenarios.
- Availability and behavior of cmdlets, parameters, and modules.
- OS filesystems, path grammars, provider behaviors, and installed CLIs.

Never treat a passing run in PowerShell 7 on macOS as proof the script works identically in Windows PowerShell 5.1.

## 30. Checking PowerShell version via `$PSVersionTable`

In PowerShell:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSVersionTable.Platform
```

`PSVersion` is a version object, not an arbitrary text string. `PSEdition` normally indicates `Core` or `Desktop`; `Platform` may not exist identically across every edition, so scripts supporting 5.1 must check availability before reading it.

Basic syntax-compatible preflight example:

```powershell
if ($PSVersionTable.PSVersion.Major -lt 7) {
    throw 'This script requires PowerShell 7 or later.'
}
```

**Note:** this check only works if the **entire running file already parses** under the older PowerShell. If PS7-only syntax appears elsewhere in the same file, the 5.1 parser fails before executing the check.

## 31. PowerShell `&&` and `||` operators are version-gated

In PowerShell 7+, pipeline chain operators allow:

```powershell
# Runs only in PowerShell 7+; illustration writing no files:
Write-Output 'first' && Write-Output 'second'
```

This **is not** valid syntax in Windows PowerShell 5.1. Furthermore, they evaluate PowerShell pipeline success/failure rather than acting as drop-in replacements for `sh` and `set -e`.

In scripts needing 5.1 compatibility, use compatible `if`:

```powershell
Write-Output 'first'
if ($?) {
    Write-Output 'second'
}
```

Evaluate how the real command signals nonzero native exits or PowerShell non-terminating errors; never treat `Write-Output` as a reliable stand-in for testing real executables.

## 32. `??`, `?.`, and ternary operators are PowerShell 7+ syntax

Features introduced in PowerShell 7:

- `$value ?? 'fallback'` returns fallback when left-hand side is null.
- Null-conditional member access like `$obj?.Property` in supporting syntax.
- Ternary `condition ? whenTrue : whenFalse`.

These constructs **fail to parse in Windows PowerShell 5.1**. Never apply Bash or JavaScript operator assumptions to PowerShell assuming matching syntax or precedence.

A 5.1-compatible fallback normally uses `if`:

```powershell
if ($null -eq $value) {
    $result = 'fallback'
}
else {
    $result = $value
}
```

In particular, **null** is neither an **empty string** nor Boolean `$false`. Any script wanting "fallback if empty" must state its exact rule.

## 33. Parse-time compatibility: a top-of-file guard cannot always save a script

Suppose a file contains:

```powershell
# WRONG idea if this file must run on PowerShell 5.1:
# if ($PSVersionTable.PSVersion.Major -lt 7) { exit 2 }
# Write-Output 'A' && Write-Output 'B'  # 5.1 parser still rejects unfamiliar syntax
```

PowerShell normally parses an entire script block/file before execution, so a syntax error inside "unreachable" branches prevents the guard itself from executing.

Two clean solutions:

1. **Pin shell at launcher:** invoke `pwsh` 7+ explicitly, not `powershell.exe` 5.1.
2. Use a **bootstrap script written in 5.1-compatible syntax** that verifies the version before invoking a separate file containing 7+ syntax.

Conceptual bootstrap example:

```powershell
if ($PSVersionTable.PSVersion.Major -lt 7) {
    throw 'PowerShell 7+ required to run the main script.'
}
$main = Join-Path $PSScriptRoot 'main-ps7.ps1'
& $main @args
```

No need to create that file in the lab; the goal is understanding **parse timing** when designing fallbacks.

## 34. `$PSNativeCommandArgumentPassing` since PowerShell 7.3+

PowerShell 7.3 introduced revised native argument passing governed by `$PSNativeCommandArgumentPassing`. Common modes:

| Mode | General meaning | Watch out for |
|---|---|---|
| `Legacy` | Historical native argument passing | May drop empty args/embedded quotes in several cases |
| `Standard` | Modern passing preserving more edge cases | Still depends on the target executable's parser |
| `Windows` | Modern passing with compatibility for specific Windows commands/scripts | Can fall back to Legacy for specific executables/extensions |

PowerShell 7.3+ normally defaults to `Windows` on Windows and `Standard` on other OSes. **Never assume this setting exists in Windows PowerShell 5.1 or PowerShell 7.0**; check version before reading or setting it.

Never mutate someone else's machine/session mode globally to "fix" an uninvestigated command. If setting a mode, scope it inside a controlled job and log the actual process value.

## 35. What does the new native argument passing fix, and what doesn't it fix?

PowerShell 7.3+ aims to preserve:

- **Empty arguments** when the caller deliberately passes `''`.
- **Embedded double quotes** as literal argument data.
- Argument boundaries in edge cases previously mangled by legacy serialization.

Yet it **does not guarantee** a Windows app with a custom command-line parser interprets strings identically. Nor does it alter stdin data formats, change how CLIs parse flags, or turn Windows paths into POSIX paths.

One critical case: `cmd.exe` and `.bat/.cmd` batch scripts can trigger Legacy fallback in Windows mode because they have their own parsing rules. Always **test the real native executable**, not merely a PowerShell function.

## 36. Splatting in PowerShell preserves argument lists at the shell level

```powershell
$cliArgs = @('--output', 'C:\Work Area\report.json',
             '--tag', '', '--label', 'say "hello"')

foreach ($arg in $cliArgs) {
    Write-Output "argument=<$arg>"
}

# Only run once the real executable is verified:
# & $tool @cliArgs
```

`@cliArgs` splats the array into an invocation, avoiding string concatenation with spaces. However, at the **native boundary** on Windows, PowerShell version and `$PSNativeCommandArgumentPassing` mode affect serialization.

In PowerShell 5.1, never claim `@cliArgs` preserves empty strings or embedded quotes identically to PowerShell 7.3+ Standard. Using arrays is sound design, yet **target argv must still be tested**.

## 37. `Start-Process -ArgumentList` is not a flawless argv-array API

`Start-Process` accepts `-ArgumentList` as a string or string array, yet the cmdlet documentation notes that in many cases it **joins array elements into one command-line string**. Therefore:

```powershell
# Illustrative syntax:
# Start-Process -FilePath $tool -ArgumentList @('--name', 'A B') -Wait
```

should not be treated as proof that both original arguments stay separated across every version/runtime, especially with empty strings or quotes.

When exact boundaries are mandatory, use `System.Diagnostics.ProcessStartInfo`/`ArgumentList` where supported with `UseShellExecute=false`, or another verified invocation API. On legacy Windows PowerShell 5.1/.NET Framework, `ArgumentList` is absent from `ProcessStartInfo` compared to modern .NET, so you must format the `Arguments` string per target API rules or upgrade the runtime.

## 38. `--%` (stop-parsing token) has narrow scope

PowerShell on Windows offers the stop-parsing token `--%` in specific native invocation contexts. It tells PowerShell not to parse the remainder of the line using normal PowerShell rules.

```powershell
# Conceptual example with a trusted native Windows executable:
# some.exe --% /literal:value "A B"
```

However, `--%` **is not a portable argv protocol**:

- Limited by OS and PowerShell syntax context.
- Expressions afterward stop behaving as normal PowerShell code.
- Windows-style env expansion and line boundaries carry special rules.
- Does not solve custom executable parsers.
- Does not replace safe APIs when arguments originate from untrusted data.

Never use `--%` to dodge understanding native quoting; it can make a script run on Windows and immediately break when moved to PowerShell on Unix.

## 39. `--` ends executable options, not a general escape

Many Unix programs accept `--` to mark the end of command options:

```sh
# If the tool supports it:
# some-tool -- '-leading-dash.txt'
```

PowerShell cmdlets use their own parameter binding and often offer `-LiteralPath` to suppress wildcard expansion. CMD/Windows CLIs may use `/option`.

**Never confuse `--` with `--%`**: the first is handled by the target executable as end-of-options, while the second alters PowerShell's parser in limited contexts. There is no guarantee every tool supports `--`.

## 40. Native stdout/stderr and exit status depend on PowerShell version

In PowerShell:

- `$?` reflects PowerShell success state of the last operation.
- `$LASTEXITCODE` holds the numeric exit code of the last native executable or certain script invocations.
- Whether nonzero native exits generate error records varies across PowerShell versions and `$PSNativeCommandUseErrorActionPreference` in supporting versions.
- Stdin pipeline encoding and output decoding also differ between Windows PowerShell 5.1 and PowerShell 7+.

Workflows should check status right after native calls and **record PowerShell version and argument mode** in test environments. Never treat `$?` as an identical mirror of `$LASTEXITCODE`, and never assume stderr text equals failure if the tool exited 0.

## 41. PowerShell text pipelines can alter bytes sent to native tools

PowerShell pipelines carry objects; at native boundaries, objects serialize into text lines. Encoding and formatting depend on version and `$OutputEncoding`.

```powershell
# When a compatible tool exists on PATH:
# @('alpha', 'beta') | native-tool
```

Never assume the native tool receives two raw byte buffers `alpha`/`beta` without newlines. When protocols require exact bytes or binary payloads, use byte-oriented stream/process APIs with explicit encoding, or binary input files.

**Version gating argument passing does not version-gate stdin conversion.** Both layers must be tested independently.

## 42. Windows PowerShell 5.1 and PowerShell 7+ have different default encodings

Under typical configurations:

- Windows PowerShell 5.1 has cmdlet- and Windows-code-page-dependent default encodings, not consistently UTF-8.
- PowerShell 7+ normally defaults to UTF-8 without BOM for many text operations.
- `Set-Content`, `Out-File`, or native pipelines can emit different bytes unless encoding is specified.

For automation exchanging JSON/CSV/configs or native text stdin, **specify encoding explicitly per API and verify bytes**. Never fix encoding corruption by tweaking argument quoting: they are separate issues.

## 43. Module/cmdlet availability differs from shell syntax

A command can parse cleanly yet not exist on the current host:

```powershell
Get-Command ForEach-Object
Get-Command Get-FileHash -ErrorAction SilentlyContinue
```

`Get-Command` only confirms the command exists in the session, not **which parameters** are supported. Cmdlets can change parameters across PowerShell editions, OSes, or module versions.

If `ForEach-Object -Parallel` is needed, require PowerShell 7+ and verify runtime/module support. Never assume `ForEach-Object` existing proves `-Parallel` exists.

## 44. PowerShell version and feature preflight before real mutations

Example using shared syntax in the preflight section:

```powershell
$version = $PSVersionTable.PSVersion
if ($version.Major -lt 7) {
    throw "PowerShell 7+ required; current version: $version"
}
if (-not (Get-Command 'Get-FileHash' -ErrorAction SilentlyContinue)) {
    throw 'Required cmdlet Get-FileHash is unavailable.'
}
Write-Output 'Basic runtime preflight passed.'
```

If the main script needs 7+-only syntax, ensure **older parsers never parse it before the preflight** (e.g., use a separate bootstrap script or invoke `pwsh` explicitly from the launcher).

For native argument passing, preflight should also check the active mode and run a **read-only probe** against the target process style when exact empty-string/quote preservation is critical.

## 45. CMD/batch has a different parser from Bash and PowerShell

In Windows CMD, `%NAME%` expansion, `^`, parentheses, pipes, `&`, and double quotes obey distinct rules. Example:

```bat
@echo off
setlocal DisableDelayedExpansion
set "FILE=C:\Work Area\report.csv"
echo "%FILE%"
endlocal
```

This is batch syntax, not PowerShell or Bash. CMD lacks POSIX-style literal single quotes; `'hello world'` is normally just text containing two apostrophes, not argument grouping.

**Never convert Bash scripts to CMD by changing `$VAR` to `%VAR%`** while leaving quotes/globs intact. Rewrite for the target environment's parser and semantics.

## 46. CMD: parse-time expansion of parenthesized blocks

An easily broken pattern:

```bat
@echo off
setlocal DisableDelayedExpansion
set "MODE=before"
(
    set "MODE=after"
    echo Inside block: %MODE%
)
echo After block: %MODE%
endlocal
```

In CMD, `%MODE%` expands when the parser **reads the entire block**, so `echo Inside block` can print `before` even though `set MODE=after` appeared earlier textually.

You can enable delayed expansion with `!MODE!`, yet that affects values containing `!`. For arbitrary filenames, do not enable delayed expansion reflexively; structure parsing cleanly or use a process API preserving arguments.

## 47. CMD: `%*` is not a typed argv object

In batch scripts, `%1`, `%2`, and `%*` reference script arguments, while `%~1` strips surrounding double quotes from argument 1 per CMD modifiers.

```bat
@echo off
setlocal DisableDelayedExpansion
echo First raw argument: %1
echo First without outer quotes: %~1
echo All arguments as command text: %*
endlocal
```

These `echo` statements are **suitable only for illustration with controlled arguments**: when metacharacters like `&`/`|` or percents appear, interpolating untrusted arguments into command lines triggers extra parsing or unintended behavior.

Never treat `%*` like a JSON array to forward into another shell; CMD command text and an API argv array have different boundaries.

## 48. CMD: `CALL` and `cmd /c` multiply parsing layers

When automation runs:

```text
PowerShell → cmd.exe /c → batch file → native executable
```

multiple expansion/quoting passes occur. `CALL` inside batch also adds an extra expansion pass in applicable contexts. `%`, `!`, `^`, `"`, or `&` can be transformed differently at each hop.

When the goal is simply invoking a native executable, **never wrap it in `cmd /c`** just to handle spaces in paths. Invoke the binary directly via the parent's argument-list API whenever possible.

If calling a batch file or CMD builtin is genuinely required, document that **CMD syntax is intentionally targeted** and apply escaping/validation matched to the data source.

## 49. Windows process creation: command-line string vs. POSIX argv vector

On POSIX systems, calls like `execve` receive a **separate argument array**. On Windows, `CreateProcessW` passes a single command-line string to the target process; the target program/runtime parses that string into arguments.

```text
POSIX:
caller argv[] → execve → child argv[]

Windows:
caller values → serialize command line → CreateProcessW
                                   → target parser/runtime → argv-like values
```

Windows C/C++ runtimes, `CommandLineToArgvW`, and apps with custom parsers **are not required to share identical quoting rules**. Thus arguments preserved in the caller API can still diverge inside a target executable's parser.

When preserving quotes, trailing backslashes, or empty arguments matters, **test argv inside the real target program** on Windows rather than just checking logged command strings.

## 50. Backslashes before double quotes on Windows easily cause bugs

In standard Windows CRT argument parsing rules, consecutive backslashes preceding `"` have special meaning: some sequences yield literal quotes, while others close the quoted region. A trailing `\` at the end of a quoted argument is a classic bug trigger.

Never apply a naive `" → \\"` replacement across all executables. Instead:

- Let a documented process API serialize argv per contract.
- Avoid hand-crafting command-line strings when an args array is supported.
- If a legacy runtime forces an `Arguments` string, follow escaping rules matching the **target tool's parser**.
- Write tests covering `C:\Work Area\`, `say "hello"`, empty strings, and consecutive `\`s.

**Quoting correctness must be measured by what the child receives**, not whether the command string "looks balanced."

## 51. Python `subprocess.run([...], shell=False)` avoids an extra shell parser

```python
import subprocess
import sys

payloads = ['one two', '', 'say "hello"', "C:\\Work Area\\"]
child = (
    "import sys, json; "
    "print(json.dumps(sys.argv[1:], ensure_ascii=False))"
)

result = subprocess.run(
    [sys.executable, "-c", child, *payloads],
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
    check=True,
)
print(result.stdout.strip())
```

This spawns **one Python child** using `sys.executable`, making no network or disk writes. With standard Python, the child prints all four arguments in exact order, including the empty string.

On POSIX, `subprocess` passes the argv array directly via the OS; on Windows, Python serializes a command line compatible with the target runtime. Testing with a **Python child** does not prove every other Windows executable uses the exact same parser.

## 52. Python `shell=True` adds a syntax layer and risks

In Python, `shell=True` hands the command to a platform shell, changing:

- How quotes, expansions, wildcards, and redirections are evaluated.
- Whether exit status reflects the subcommand or the shell.
- How executables/builtins are resolved.
- The command-injection surface if untrusted input is interpolated.

```python
# NEVER build command strings from user input:
# subprocess.run("converter --path " + filename, shell=True)
```

Unless shell features are truly required, prefer `shell=False` with an args list. If pipelines/redirections are mandatory, run a fixed reviewed script passing data via validated arguments/stdin/environment; never treat `shlex.quote` as a universal escaper for CMD or PowerShell.

## 53. Python's `shlex.split` does not parse Windows command lines accurately in all cases

`shlex` models POSIX-shell-like rules in its applicable modes. It **is not** the Windows CRT command-line parser and must not be used to predict how Windows apps split `argv`.

```python
import shlex
print(shlex.split("tool --name 'A B'"))
```

This parses a static string under POSIX-like syntax without launching any tool. For user-originated inputs, **never parse a string just to reconstruct a command blindly**; use a JSON array/list of distinct elements or typed flags/fields.

On every system, shell quotes need not remain part of argument values after parsing. When printing debug output, use `repr`/JSON so empty strings and literal quotes stay visible.

## 54. Node.js `spawn` and `execFile` differ from `exec` at the shell boundary

In Node.js:

- `spawn(file, args, {shell: false})` spawns a process with an args list, avoiding an extra shell parser over inputs.
- `execFile(file, args, ...)` also invokes executables directly and buffers output per API.
- `exec(command, ...)` invokes a shell to interpret a command string.

```javascript
const { spawn } = require("node:child_process");
const args = ["-e", "console.log(JSON.stringify(process.argv.slice(1)))",
              "one two", "", 'say "hello"'];
const child = spawn(process.execPath, args, {
  shell: false,
  stdio: ["ignore", "pipe", "pipe"],
});
child.stdout.setEncoding("utf8");
child.stdout.on("data", s => process.stdout.write(s));
child.stderr.on("data", s => process.stderr.write(s));
child.on("error", e => console.error("spawn error:", e.message));
```

This uses `process.execPath` to run Node itself. It demonstrates **using a list rather than string concatenation**; Node version and OS still govern process invocation and path handling details.

## 55. Windows `.bat/.cmd` scripts are not normal native executables

On Windows, `.bat` and `.cmd` files normally require **CMD** as interpreter. Some process APIs cannot execute batch files directly the way they run `.exe` binaries; wrappers may auto-invoke CMD, altering quoting/escaping.

With Node `spawn`/`execFile` and Python `subprocess` on Windows, check **how your exact API/runtime/version** handles batch files before deploying. Notably, untrusted input passed to batch arguments can hit `cmd.exe` parsing even when the caller tried to avoid a shell.

**Never slap `shell: true` or `cmd /c` onto code as a "patch" without controlling arguments and metacharacters.** Prefer native executables or programmatic APIs over batch wrappers whenever possible.

## 56. Node.js `windowsVerbatimArguments` is a niche mode, not a safety shortcut

Node.js provides `windowsVerbatimArguments` in certain process APIs: it tells Node **not to quote/escape arguments** before passing them to Windows.

This exists for specialized target parsers, **not because it preserves all arguments better**. Taking manual responsibility for command-line formatting makes it easy to break quotes, backslashes, or empty arguments.

Unless a tested requirement of the target binary demands it, let the runtime handle normal args arrays. Always test against the real target binary on supported Windows and Node versions.

## 57. .NET `ProcessStartInfo.ArgumentList` and `Arguments`

In modern .NET, `ProcessStartInfo.ArgumentList` accepts arguments as a collection; `ProcessStartInfo.Arguments` is a raw string requiring manual quoting.

```csharp
using System.Diagnostics;

var info = new ProcessStartInfo {
    FileName = "example-tool",
    UseShellExecute = false,
    RedirectStandardOutput = true
};
info.ArgumentList.Add("--name");
info.ArgumentList.Add("one two");
info.ArgumentList.Add("--tag");
info.ArgumentList.Add("");
// Configuration illustration; do not launch a fictional executable.
```

`ArgumentList` is unavailable on older .NET Framework releases, notably Windows PowerShell 5.1. **Verify the API for your exact runtime**; never mix `Arguments` and `ArgumentList` in a single invocation.

Even when using `ArgumentList`, target Windows programs can still run custom parsers, requiring end-to-end tests.

## 58. Java `ProcessBuilder` uses an argument list in code

```java
import java.util.List;

public class InvocationExample {
    public static void main(String[] args) throws Exception {
        ProcessBuilder builder = new ProcessBuilder(
            "example-tool", "--name", "one two", "--tag", ""
        );
        List<String> command = builder.command();
        System.out.println(command);
        // Do not call builder.start() in this example.
    }
}
```

This keeps arguments separated at the Java layer, while OS and target-process semantics still apply. In real apps, control executable paths, `directory()`, environment, stdin/stdout/stderr redirection, and exit status.

Never treat `String.join(" ", args)` passed to a shell as a safe substitute for an argument list.

## 59. Go `exec.Command` separates executable and args

```go
package main

import (
    "fmt"
    "os/exec"
)

func main() {
    cmd := exec.Command("example-tool", "--name", "one two", "--tag", "")
    fmt.Printf("args=%q\n", cmd.Args)
    // Inspect structure only, without cmd.Run().
}
```

`exec.Command(name, arg...)` builds an invocation without invoking a shell parser on the string. On Windows, process creation still faces OS and target parser rules. Real CLIs may differ on option syntax or empty arguments, so test the real binary.

When a child needs its own cwd, Go offers `cmd.Dir`; environment uses `cmd.Env`. Never forward the full parent environment containing secrets to untrusted children just because args were separated cleanly.

## 60. Rust `std::process::Command` passes structured arguments

```rust
use std::process::Command;

fn main() {
    let mut command = Command::new("example-tool");
    command.arg("--name")
        .arg("one two")
        .arg("--tag")
        .arg("");
    println!("{command:?}");
    // Do not spawn() since the example executable is a placeholder.
}
```

Rust `Command` offers `arg`, `args`, `current_dir`, `env`, and `stdin/stdout/stderr` builders. Using builder APIs eliminates a shell-parsing layer compared to formatting `sh -c`.

Still, **no builder API verifies tool versions, option support, file permissions, or custom command-line parsers**. End-to-end portability testing remains necessary.

## 61. Remote SSH adds an independent shell-parsing pass

A command sent over SSH from a local host travels through:

```mermaid
flowchart TD
    A["Local Bash/PowerShell/CMD"] --> B["ssh client args"]
    B --> C["Remote command string"]
    C --> D["Remote shell grammar/version"]
    D --> E["Remote executable argv parser"]
    E --> F["Tool option/data semantics"]
```

Local quoting preserving one argument **in the local shell** does not mean the remote shell receives one argument unchanged. Characters like `$`, `"`, `'`, `\`, and spaces get re-evaluated.

For remote paths from untrusted input, never interpolate directly into `ssh host "tool $path"`. Use SFTP/remote APIs taking typed path parameters, or pass framed/validated data via stdin. Only use remote shell commands with quoting verified for the **actual remote shell**, not guessed from the local shell.

## 62. Local `$HOME` differs from remote `$HOME`

From local Bash (illustrative, no connection needed):

```bash
# Local expands $HOME before sending the command:
# ssh example-host "printf 'home=%s\n' '$HOME'"

# Local preserves $HOME so remote sh/Bash expands it:
# ssh example-host 'printf "home=%s\n" "$HOME"'
```

These two lines differ only in local quotes yet can evaluate **two different `HOME` values**. If the remote server uses PowerShell or CMD as its default shell, syntax and interpolation change further.

Never treat `ssh` as "passing an exact argv array remotely" when the protocol transmits a command string expanded by a remote shell. A remote executable can lose empty arguments or quotes even when the local process API used an args list.

## 63. WSL invoking Windows executables may require separate path conversion

In WSL Bash, a Windows file has a WSL path like `/mnt/c/Work/Report.csv`, whereas the Windows executable may expect `C:\Work\Report.csv`.

```bash
# Illustration when wslpath is available in the distro:
# win_file="$(wslpath -w '/mnt/c/Work/Report.csv')"
# windows-tool.exe --input "$win_file"
```

**`wslpath` is a WSL mapping adapter**, not part of Bash quoting. A Linux CLI inside WSL normally wants `/mnt/c/...`, not the Windows form.

You must know **which executable receives argv**, not just which shell executes the command. Quoting and path mapping solve two different problems.

## 64. Git Bash/MSYS2 can automatically rewrite path-like arguments

When Bash in MSYS2/Git Bash invokes a native Windows executable, a runtime layer may convert Unix-looking path arguments into Windows paths. This can silently alter literal data:

```text
Caller intended literal argument:  /API/v1/records
Native target could receive a path-like converted form
```

Behavior depends on runtime, executable, and configuration. Environments often provide `MSYS2_ARG_CONV_EXCL` or `MSYS_NO_PATHCONV` with specific semantics to control conversion.

**Never disable conversion globally without confirming why**, because other commands in the script may rely on it. Test **argv inside the target Windows executable** using inputs containing slashes and colons.

## 65. Docker/Kubernetes exec-form vs. shell-form

Compare Dockerfile forms:

```dockerfile
# Exec form: arguments are JSON array elements.
ENTRYPOINT ["/app/worker"]
CMD ["--mode", "batch", "--tag", ""]

# Shell form is different; illustrative only, do not expect identical meaning:
# CMD /app/worker --mode batch
```

Exec form avoids unnecessary shell string parsing and clarifies argument boundaries. In Kubernetes, `command` and `args` are similarly string lists passed to the container process without defaulting to `/bin/sh -c`.

If a developer intentionally writes `command: ["/bin/sh", "-c", "..."]`, the shell parser and version **become dependencies again**. An image with `/bin/sh` as BusyBox `ash` cannot run Bash array syntax.

## 66. CI `shell: bash` does not guarantee the same Bash version

A CI workflow might declare:

```yaml
# Illustrative job/step snippet, not a complete deployment:
- name: Print shell version
  shell: bash
  run: |
    printf 'Bash version: %s\n' "$BASH_VERSION"
    printf 'Path to bash: '
    command -v bash
```

The `bash` label selects the interpreter family without pinning a build/version or guaranteeing GNU utilities. macOS runners may ship Bash 3.2 in some setups; Linux images may have Bash 5.x or different toolchains.

Where reproducibility matters, pin runner images/containers and package versions, then check required features explicitly rather than inferring versions from OS distribution names.

## 67. Separate the runner shell from commands inside a container

CI might run a shell step on the **host runner**, then call `docker run` to run a binary inside a container. Those are two environments:

| Component | Host runner | Container |
|---|---|---|
| Shell | Runner's Bash/PowerShell | Container image's shell, possibly absent |
| Cwd | Job workspace | `WORKDIR` or runtime override |
| Executables | Host toolchain | Image filesystem |
| PATH | Runner environment | Container environment |
| Arguments | Parsed by host shell first | Received by container process after runtime |
| Config/files | Runner workspace | Only what image/mounts provide |

Once host Bash quotes an argument, Docker CLI forwards it to the container process; yet adding `sh -c` inside the container introduces another parser pass. Never treat host `bash --version` as proof the container has the same Bash.

## 68. OS, shell, runtime, and CLI are four independent version numbers

Example Windows job:

```text
OS:               Windows build/version
Parent shell:     PowerShell 7.4
Target executable: example-cli 3.x
Target runtime:   .NET or native C runtime
```

Changing the PowerShell version changes native argument passing; changing `example-cli` changes options/parser; changing OS changes PATH/permissions; changing the target runtime changes command-line splitting.

Saying "tested on Windows" is insufficient for portability. Record version/feature details at **every layer that determines behavior**.

## 69. Command-line length and argument sizes also have limits

Even with perfect quoting, an oversized command fails on OS/runtime limits—such as POSIX `E2BIG` when argv/environment exceed kernel limits, or Windows process launcher command-line length caps.

Never pass megabytes of JSON in a CLI argument simply because an argument-list API accepts strings. Where supported, pass large payloads via **stdin**, job-owned input files, sockets/protocols, or purpose-built APIs.

Ensure the parent finishes writing and closes stdin promptly if the child reads to EOF; that I/O contract is **independent of whether the shell version supports argv syntax**.

## 70. Empty argv differs from empty stdin and omitted options

Compare three cases:

```text
A: tool --tag ""        (an empty argument after --tag)
B: tool --tag           (missing value after --tag)
C: tool                 (omitting --tag altogether)
```

A CLI may treat A as valid, B as an error, and C as default. Meanwhile, empty/EOF `stdin` is a completely separate channel.

Version compatibility tests must check **argument count, argument values, and ordering**, not just exit status. An executable might exit 0 while silently ignoring malformed options; verify actual behavior and outputs against the contract.

## 71. Proper quoting does not replace tool option parsing

A path `-archive.txt` can still be parsed as an option unless options are terminated or the path syntax complies with the tool:

```sh
# Illustrative only when supported by the tool:
# cat -- '-archive.txt'
```

On Windows, some CLIs use `/option`, PowerShell cmdlets use `-LiteralPath`, and Git uses its own option parser. Newer tool versions can add or change options.

**Putting a filename into its own argument does not automatically make the executable's parser treat it as a filename.** Follow the exact option/path contract of the target tool.

## 72. Build a compatibility matrix from observable test cases

A table defining tests prior to deployment:

| Case group | Example | What to verify |
|---|---|---|
| Spaces | `"A B"` | Exactly one argument |
| Empty | `""` | Zero-length argument still exists |
| Double quotes | `say "hello"` | Both quotes remain literal data |
| Trailing backslash | `C:\Work Area\` | Trailing `\` not lost |
| Unicode | `Báo cáo mùa hè` | Characters/bytes preserved per encoding |
| Leading dash | `-result.txt` | Tool handles filename per contract |
| Wildcards | `[final]*.csv` | Not accidentally globbed when literal |
| Newlines | String with LF | Not split into multiple arguments |
| Multiple shells | local → SSH remote | Not altered by second parser |
| Versions | PS 5.1, 7.2, 7.3+ | Modes and compatibility recorded |
| Utilities | GNU/BSD `sed` | Option semantics verified |
| Failures | Nonzero exit codes | Errors propagate properly |

The goal is **turning "should work" into measurable results**. For side-effecting tools, use an argv-echoing dummy tool or isolated sandbox rather than probing real deployments.

## 73. Practice A — POSIX shell preserving empty arguments and spaces

In `sh` or Bash:

```sh
set -- 'one two' '' 'say "hello"'
printf 'argc=%s\n' "$#"
for arg do
    printf 'arg=<%s>\n' "$arg"
done
```

**Expected:** `argc=3` and three lines, with the second line printing `arg=<>`. Creates no files and makes no network calls.

Explain why `"$@"` keeps three elements while `"$*"` cannot substitute when forwarding argv to another command. If a real script must preserve a filename containing newlines, should you parse `printf '%s\n'` output to rebuild argv? **No**, because embedded newlines would look like record separators.

## 74. Practice B — Check the current Bash version without modifying the environment

In Bash:

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Major: %s\n' "${BASH_VERSINFO[0]}"
printf 'Minor: %s\n' "${BASH_VERSINFO[1]}"
```

Observe differences between Bash 3.2 and Bash 4+/5+ if multiple environments are available. No new packages need to be installed for this exercise.

**Question:** if a script uses associative arrays, what minimum version is normally required? Bash 4+. Why isn't `#!/usr/bin/env bash` sufficient? Because it does not specify or enforce a major version.

## 75. Practice C — Check a Bash feature in preflight

```bash
#!/usr/bin/env bash
if (( BASH_VERSINFO[0] >= 4 )); then
    printf 'Associative-array feature is available in this Bash family\n'
else
    printf 'Associative arrays are not supported here\n'
fi
```

This only checks version and prints a message without touching files/system state. Where vendors backport patches or customize builds, **real capability** depends on the interpreter; this serves as a practical version gate for standard Bash features.

Never place commands using newer syntax **before** preflight, where older shells would fail at parse/runtime.

## 76. Practice D — PowerShell version and native argument passing mode

In PowerShell:

```powershell
Write-Output "PowerShell version: $($PSVersionTable.PSVersion)"
Write-Output "Edition: $($PSVersionTable.PSEdition)"

if ($PSVersionTable.PSVersion -ge [version]'7.3') {
    Write-Output "Argument mode: $PSNativeCommandArgumentPassing"
}
else {
    Write-Output 'New native argument mode unavailable on this version.'
}
```

Do not assign a new value to `$PSNativeCommandArgumentPassing`. On Windows PowerShell 5.1, the legacy branch runs; on PowerShell 7.3+, the session's active mode prints.

**Task:** if a bug occurs only when invoking `.cmd` in Windows mode, why must you record the **target executable type** rather than just PS version? Because `Windows` mode applies different compatibility handling for specific executables/scripts.

## 77. Practice E — Detect PowerShell parse-time differences

Inspect both program versions (without needing to run the unsupported one):

```powershell
# Compatible with Windows PowerShell 5.1:
Write-Output 'first'
if ($?) {
    Write-Output 'second'
}
```

```powershell
# PowerShell 7+ only:
Write-Output 'first' && Write-Output 'second'
```

Why can't you simply wrap `&&` inside `if ($PSVersionTable.PSVersion.Major -ge 7)` in the same file and claim the whole file parses on 5.1? Because the **5.1 parser rejects the syntax before running any conditional**.

Solution: write entirely in compatible syntax, or pin `pwsh` 7+ at the launcher/bootstrap.

## 78. Practice F — Python child echoing exact arguments

Run with Python 3 in a learning environment that has Python:

```python
import json
import subprocess
import sys

values = ["A B", "", 'say "hello"', "Báo cáo", "C:\\Work Area\\"]
program = (
    "import sys,json;"
    "print(json.dumps(sys.argv[1:], ensure_ascii=False))"
)

result = subprocess.run(
    [sys.executable, "-c", program, *values],
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
    check=True,
)

received = json.loads(result.stdout)
assert received == values
print("argv round-trip: PASS; argc =", len(received))
```

This only spawns a child of the same Python interpreter and compares string lists without touching files. Tests include spaces, an empty argument, double quotes, Unicode, and a trailing backslash.

**Limitation:** PASS for a Python child does not guarantee a legacy Windows executable with a custom parser receives identical argv. For real applications, substitute a **controlled argv-dump tool** sharing the target's native parsing rules or test the target directly.

## 79. Practice G — PowerShell inspecting a list before calling a native tool

```powershell
$items = @('A B', '', 'say "hello"', 'Báo cáo')
Write-Output "Count: $($items.Count)"

for ($i = 0; $i -lt $items.Count; $i++) {
    Write-Output "arg[$i] length=$($items[$i].Length) value=<$($items[$i])>"
}
```

This only inspects an **in-memory PowerShell list**, where versions normally preserve all elements. It hasn't crossed the native boundary and **cannot prove** PowerShell 5.1 or 7.3+ delivers identical arguments to an `.exe`.

Task: state the extra test step needed for evidence across the native boundary. Answer: invoke a **read-only native executable that echoes argv** and compare results across versions/modes rather than only printing variables inside PowerShell.

## 80. Practice H — CMD parse-time expansion in batch files

If practicing CMD/batch on Windows, **variable-printing only** example:

```bat
@echo off
setlocal DisableDelayedExpansion
set "DEMO=before"
(
  set "DEMO=after"
  echo Inside block = %DEMO%
)
echo Outside block = %DEMO%
endlocal
```

Inside CMD blocks, `%DEMO%` expands when the whole block is parsed, so "Inside" can still print `before`. Outside the block normally prints `after`.

Do not assume adding quotes around `%DEMO%` fixes parse-time expansion; it is how the parser works. Enabling delayed expansion changes behavior yet affects values containing `!`.

## 81. Practice I — Classify errors by layer

Examine these five cases:

| Scenario | Primary failure layer |
|---|---|
| `[[ ... ]]` errors in `dash` | Shell grammar/interpreter |
| Bash 3.2 reports no `declare -A` | Feature/version |
| PowerShell 5.1 calls native tool and drops `''` argument | Native argument passing |
| `sed -i ''` behaves differently between GNU/BSD | Tool option semantics |
| Python `subprocess.run` passes exact args yet tool rejects `--json` | Target CLI feature/version |

Explain why a generic **"not portable" label is insufficient** for debugging: each cause requires a different fix (change interpreter, enforce minimum version, switch API/mode, adjust options, or upgrade the tool).

## 82. Practice J — Write a compatibility contract for a sample project

Rewrite this underspecified claim:

```text
"Runs in shell on every machine, requires Python and sed."
```

into a verifiable contract, such as:

```yaml
example_job:
  interpreter: /bin/sh
  required_syntax: POSIX-compatible shell constructs
  python:
    version: ">=3.10"
    argv_api: subprocess.run with shell=false and list arguments
  sed:
    required_features: "POSIX subset only"
  input_contract:
    supports_empty_argument: true
    supports_unicode_filename: true
    uses_shell_eval: false
  verification:
    - print actual interpreter/tool versions
    - use controlled argv round-trip test
    - test output status and encoding
```

This is a **declaration template**—it does not generate real YAML or automatically pin executables. In real projects, choose exact minimum versions matching your source code and dependency lockfiles.

Ask yourself: who verifies `/bin/sh` on the runner honors the POSIX contract? Which `sed` flags are actually used? Can inputs ever pass through CMD/PowerShell/SSH adding another parser? Answer these before deploying.

## 83. Scenario 1 — Bash script runs on Linux yet fails on macOS

A script authored on Linux CI with modern Bash uses:

```bash
declare -A mapping
mapping[prod]='production'
printf '%s\n' "${mapping[prod]}"
```

On Bash 3.2, `declare -A` is unsupported. This is a **feature/version** failure, not quoting. Identify the interpreter via `BASH_VERSION`, document minimum Bash 4+, or rewrite using compatible constructs. Run version preflight before side effects and test on target hosts.

If the launcher actually runs `sh script.sh`, upgrading Bash on the machine **will not fix it**: `sh` still parses the file. That is an interpreter-layer mismatch separate from version.

## 84. Scenario 2 — PowerShell 5.1 drops an empty argument

A CLI distinguishes `--tag ""` from omitting `--tag`. The PowerShell caller builds:

```powershell
$argsForTool = @('--tag', '')
# & $tool @argsForTool
```

In Windows PowerShell 5.1, legacy native argument passing can drop the empty argument. PowerShell 7.3+ adds new modes, though `Windows` mode includes batch/CMD compatibility rules.

Verify with a **native test executable** reporting `argc` and each argument across 5.1 and 7.3+ with the active mode. Never use `$argsForTool.Count` as proof across the native boundary. If targeting `.cmd`, test CMD parsing separately.

## 85. Scenario 3 — Using `&&` breaks parsing on PowerShell 5.1

A developer on PowerShell 7 writes:

```powershell
# Valid on PowerShell 7+ only:
# & $tool '--validate' && Write-Output 'PASS'
```

PowerShell 5.1 raises a parse error **before** running a top-of-file version guard if 7-only syntax sits anywhere in the same file.

Two sound options: write strictly in 5.1-compatible syntax (using `if`/`try`/`catch` and explicit status checks) **or** pin `pwsh` 7+ at the launcher/bootstrap before parsing the newer file.

Never use `Invoke-Expression` on untrusted input to work around the parser.

## 86. Scenario 4 — `sed -i` differs between GNU and BSD

A GNU/Linux job uses `sed -i` to edit configs; moving to BSD/macOS fails because the option requires different syntax. This is a **utility implementation** failure, not necessarily Bash version.

Solution: pin one `sed` implementation, branch on safely tested features/OS, or transform via staging files in runtime code with validation/replacement per policy. Wrapping in `bash -c` does not turn BSD `sed` into GNU `sed`.

Never test directly on production files without verifying versions, backups, and side-effect flags.

## 87. Scenario 5 — SSH remote splits paths despite proper local quoting

A local caller holds `My Reports/2026.csv` as one argument to `ssh`, yet SSH concatenates a remote command **string** re-parsed by the remote shell. The path splits into two arguments or quotes are misinterpreted.

Distinguish: (1) local shell/parser, (2) protocol building the remote command string and remote shell, and (3) remote native program parser. For untrusted filenames, prefer SFTP APIs or explicit stdin/remote API protocols. When remote shell commands are unavoidable, escape specifically for the real remote shell and test quotes, spaces, newlines, and Unicode.

Bash escaping does not automatically apply to remote CMD or PowerShell.

## 88. Diagnostic matrix for syntax and argument portability

| Symptom | Likely root layer | What to inspect |
|---|---|---|
| `[[: not found` | POSIX `sh` rejects Bash syntax | Select Bash or use POSIX `[` |
| `declare: -A: invalid option` | Bash lacks associative arrays | Require Bash 4+ |
| `mapfile: command not found` | Older Bash lacks builtin | Require Bash 4+ or use `read` loop |
| `wait -n` unrecognized | Bash feature/version | Verify minimum version |
| `set -o pipefail` errors | Unsupported shell option | Avoid in classic POSIX sh |
| `sh script.sh` vs. `./script.sh` differ | Caller dictates interpreter | Check launcher and shebang |
| Bash glob matches unexpectedly | `nullglob`/`failglob` and file layout | Scope options explicitly |
| Bash regex differs from PowerShell | Different engines/quoting | Test each shell |
| `sed -i` fails on macOS | GNU/BSD option semantics | Pin tool or use right syntax |
| `grep -P` fails | `grep` lacks PCRE flag | Feature probe or fallback |
| `date -d` missing | GNU-specific option | Use API or portable parsing |
| `stat -c` fails | GNU/BSD flag mismatch | Inspect `stat` implementation |
| Tool exists on PATH yet output differs | Different binary/version/shadowing | Verify path and version |
| Bash array splits into words | Forgot quotes on expansion | Use `"${args[@]}"` |
| Bash drops empty argument | Used `$*`/word splitting | Use `"$@"` or arrays |
| Filename `-name` treated as option | Target CLI option parser | `--` if tool supports it |
| CMD prints stale value in block | `%VAR%` parse-time expansion | Restructure block |
| CMD path with `!` breaks | Delayed expansion enabled | Scope/parse inputs carefully |
| CMD `CALL` mutates text | Extra parsing pass | Avoid needless CMD nesting |
| PowerShell 5.1 errors on `&&` | 7+ syntax | Bootstrap or `if` |
| PS version guard still parse-fails | File holds unsupported syntax | Split bootstrap/main |
| PS 5.1 drops `''` argument | Legacy native serialization | Test target and upgrade/API |
| PS Windows mode differs on `.cmd` | Compatibility parsing | Check target type/mode |
| `$PSNativeCommandArgumentPassing` empty | Version pre-7.3 or different mode | Gate version before reading |
| `--%` fails on Unix | Windows-only stop-parsing token | Use argument APIs instead |
| `Start-Process -ArgumentList` merges args | Not an exact argv API | Use `ProcessStartInfo.ArgumentList` where supported |
| `$?` differs from Bash | PowerShell Boolean status | Inspect native exit code |
| `$LASTEXITCODE` holds stale value | Not captured right after native call | Capture immediately |
| PS pipeline alters input bytes | Object-to-text conversion/encoding | Use byte APIs/explicit encoding |
| PowerShell text file has odd BOM | Edition/cmdlet default encoding | Specify encoding explicitly |
| Python `shell=True` re-splits words | Extra shell parser | `shell=False` + args list |
| Python `shlex` mis-parses Windows | POSIX tokenizer ≠ Windows CRT | Test native process |
| Node `exec` evaluates metacharacters | Shell command string | Use `spawn`/`execFile` |
| Node batch doesn't launch directly | `.cmd` needs CMD interpreter | Safe, explicit wrapper |
| .NET `ArgumentList` missing | Legacy .NET runtime | Pin/upgrade runtime or compatible API |
| Windows quotes/backslashes mangled | Target executable parser differs | Test argv round-trip |
| Java/Go/Rust list accurate yet target wrong | Custom native parser | End-to-end target test |
| SSH path with spaces splits | Remote shell second parse | SFTP/API or remote-matched escape |
| MSYS turns `/API/v1` into a path | Argument conversion layer | Inspect runtime conversion |
| Docker exec form passes, shell form fails | Container shell version differs | Use exec form or exact interpreter |
| CI passes on one runner only | Shell/utility/runtime drift | Pin images and toolchains |
| Unicode filename fails on target | Encoding/path grammar | Test bytes and filesystem |
| Child exits 0 despite bad args | Tool silent defaults/ignored flags | Validate behavior and output |
| Tool upgraded, service unchanged | Stale process/runtime running | Controlled deploy/restart |
| Exit code lost before scheduler | Status masked by subsequent command | Capture and propagate |
| Right filename, stale content | Version gate passed, publish failed | Verify output freshness/checksum |

**Debugging order:** identify actual process/interpreter → find grammar/version bugs → compare argv before/after native boundaries → verify tool options → check encoding/path/locale → check exit status/output. Never tweak quotes before the file even parses, and never upgrade the shell to fix an option difference in `sed`.

## 89. Checklist for building version-aware scripts and CLI invocations

1. **Identify the interpreter** running the source: POSIX sh, Bash, PowerShell, or CMD.
2. **Never assume shebangs apply** when launchers invoke another interpreter directly.
3. **Document minimum shell versions** when using non-portable features.
4. **Pin interpreter paths/versions** in runners/images when reproducibility matters.
5. **Check shell versions before side effects**, not after writing files.
6. **Keep newer syntax out of bootstrap files** that older parsers must read.
7. **Separate grammar checks from runtime capability checks.**
8. **Never treat OS labels as Bash versions.**
9. **Use associative arrays only when Bash 4+ is guaranteed.**
10. **Verify `mapfile`/`readarray`/`wait -n` availability when used.**
11. **Avoid `[[ ... ]]` in scripts declared POSIX sh portable.**
12. **Avoid `set -o pipefail` in classic POSIX sh without conditions.**
13. **Understand `set -e` exceptions** and check critical errors explicitly.
14. **Use `"$@"` for positional parameters**, never unquoted `$*`.
15. **Use `"${args[@]}"` for Bash argument arrays.**
16. **Preserve empty arguments** when the CLI contract needs them.
17. **Test spaces, quotes, trailing backslashes, Unicode, and newlines in arguments.**
18. **Never use `eval` to build commands from untrusted data.**
19. **Never parse filenames by newlines** if filenames may contain newlines.
20. **Use `--` only when the native tool supports end-of-options.**
21. **Distinguish PowerShell `-LiteralPath` from executable `--`.**
22. **Distinguish PowerShell `--%` stop-parsing from argv APIs.**
23. **Check GNU/BSD variants and flags of target utilities.**
24. **Never assume `grep -P`, `sed -i`, or `date -d` exist everywhere.**
25. **Check `find`/`xargs` support for NUL delimiters if used.**
26. **Declare PowerShell edition/major/minor** for newer features.
27. **Keep 7-only `&&`/`??` out of scripts parsed by PowerShell 5.1.**
28. **Use `$PSVersionTable.PSVersion` for version-object comparisons.**
29. **Read `$PSNativeCommandArgumentPassing` only on supporting versions.**
30. **Record Legacy/Standard/Windows modes when debugging native invocations.**
31. **Never assume PowerShell splatting fixes all legacy Windows native parsing.**
32. **Test `.bat/.cmd` specifically against CMD parsing**, not `.exe` results.
33. **Never assume `Start-Process -ArgumentList` preserves exact argv arrays everywhere.**
34. **Use `ProcessStartInfo.ArgumentList` on supporting runtimes**, or tested alternatives.
35. **Capture `$LASTEXITCODE` immediately after native executables** for numeric exit codes.
36. **Distinguish PowerShell `$?` from Bash `$?`.**
37. **Specify encoding for PowerShell-to-native text pipelines and files.**
38. **Avoid CMD `CALL` or `cmd /c` when binaries can be invoked directly.**
39. **Understand CMD parse-time and delayed expansion**, especially paths containing `!`.
40. **Separate executable and args in Python `subprocess`, Node `spawn`, Go `exec`, Rust/Java APIs.**
41. **Never use `shlex.split` as a Windows CRT argv parser.**
42. **Never assume Windows `CreateProcessW` takes a POSIX argv vector.**
43. **Test at the target executable if it uses a custom argument parser.**
44. **Never slip in hidden shells via `shell=True`, `exec`, SSH, or container shell-form.**
45. **Separate local shell from remote shell/version** over SSH.
46. **Verify WSL/MSYS path conversion on the actual runtime**, separate from quoting.
47. **In Docker/K8s, prefer explicit exec-form argv when no shell is needed.**
48. **Record test matrices by OS/shell/runtime/tool versions**, not just "PASS" logs.
49. **Propagate exit codes, stdout/stderr, and errors per contract**, with timeouts.
50. **Verify real outputs and side effects** before declaring automation portable and successful.

### Minimum deployment documentation

Any job invoking native executables should record at least four verifiable items:

```text
(1) Interpreter + version/mode
(2) Executable path + version + option contract
(3) Argument round-trip contract (including empty, quotes, unicode if needed)
(4) Expected stdout/stderr/exit status and artifact outcome
```

Additionally, across remote/container hops, document the **target-side shell/namespace** rather than substituting local host details.

## 90. Self-check questions and suggested answers

1. Why can the same script source be parsed by Bash or `dash`?
2. Does a shebang take effect when invoking `sh script.sh`?
3. Is `[[ ... ]]` part of POSIX `sh`?
4. Are Bash indexed arrays portable to `dash`?
5. Which Bash major version does `declare -A` normally require?
6. What does `BASH_VERSINFO` help check?
7. Why doesn't `#!/usr/bin/env bash` automatically pin a major version?
8. Why is text comparison `"3.9"` vs. `"3.10"` wrong for versions?
9. Does a version gate replace testing actual capabilities?
10. How does Bash `"$@"` differ from `"$*"`?
11. How does a zero-length argument differ from a missing argument?
12. Why can unquoted variable expansion produce multiple arguments?
13. Why does `eval` increase injection risk and portability bugs?
14. Why is `"${args[@]}"` used to pass Bash arrays to commands?
15. Which version conditions apply to `mapfile`, `globstar`, and `wait -n`?
16. Is `pipefail` guaranteed on every `/bin/sh` under classic contracts?
17. Why must Bash `PIPESTATUS` be captured immediately?
18. What do `nullglob` and `failglob` do when no glob matches?
19. Do Bash `=~` and PowerShell `-match` share regex and quoting semantics?
20. Why can `sed -i` fail between GNU and BSD?
21. Is `grep -P` a mandatory portable option?
22. Why shouldn't `date -d` be used without checking the implementation?
23. Does a tool name existing on PATH prove an option is supported?
24. At which layers do Windows PowerShell 5.1 and PowerShell 7+ differ?
25. How do you check the PowerShell runtime version?
26. Why doesn't PowerShell 7+ `&&` run in Windows PowerShell 5.1?
27. Can a 5.1 version guard at the top of a file save a file containing 7-only syntax?
28. What kind of operator is `??` in PowerShell, and which branch introduced it?
29. Which PowerShell branch introduced `$PSNativeCommandArgumentPassing`?
30. How do `Legacy`, `Standard`, and `Windows` modes differ in goals?
31. Why can `Windows` mode behave differently for `.exe` vs. `.cmd`?
32. Does splatting `@args` alone prove a native child receives an empty argument?
33. Does `Start-Process -ArgumentList` guarantee preserving array boundaries everywhere?
34. Is `--%` a portable argument-passing API in PowerShell on Unix?
35. Are a CLI's `--` and PowerShell's `--%` the same?
36. How does Bash `$?` differ from PowerShell `$?` in value type?
37. Why must `$LASTEXITCODE` be captured right after a native invocation?
38. Is PowerShell's object pipeline an exact-byte stdin protocol by default?
39. Why must text encoding be declared explicitly across PowerShell 5.1 ↔ 7+?
40. Why can CMD `%VAR%` inside a parenthesized block print a stale value?
41. What risk does CMD delayed expansion with `!VAR!` pose to filenames?
42. Does Windows `CreateProcessW` take a POSIX-style argv array or a command-line string?
43. Can a Windows executable use its own custom argument parser?
44. Why doesn't testing a Python child on Windows prove legacy native CLIs parse identically?
45. What layer does Python `subprocess.run` with an args list and `shell=False` eliminate?
46. Should `shlex.split` be used to parse Windows CRT command lines?
47. How does Node `spawn` with `shell: false` differ from `exec`?
48. Why can a `.cmd` batch file require the CMD parser even when the caller passes list args?
49. If the local shell quoted properly, why can an SSH remote command still split a filename?
50. Describe the verification sequence for a portable invocation before production release.

**Suggested answers:**

1–5. Launchers select the interpreter; shebangs do not force `sh` to switch to Bash; `[[` and Bash arrays are not POSIX; associative arrays require Bash 4+.
6–10. `BASH_VERSINFO` exposes Bash version components; `env bash` follows PATH; compare versions numerically by components; capabilities/versions differ when backported; `"$@"` preserves separate arguments while quoted `"$*"` joins into one string.
11–15. An empty string is a real argument; unquoted expansion triggers word splitting/globbing; `eval` re-parses code; `"${args[@]}"` preserves array elements; `mapfile`/`globstar` require Bash 4+, `wait -n` Bash 4.3+.
16–20. Never assume `pipefail` on classic POSIX sh; `PIPESTATUS` is easily overwritten; `nullglob` removes unmatched globs while `failglob` errors; regex engines differ; GNU/BSD `sed` differ on option formats.
21–25. `grep -P`/`date -d` are not universal; tool lookup does not prove option capabilities; PowerShell editions differ in syntax/native args/encoding; check `$PSVersionTable.PSVersion`.
26–30. `&&` and `??` require PowerShell 7+; 5.1 parser fails before running guards; new native argument passing modes arrived in PowerShell 7.3 to preserve empty args/quotes and handle Windows compatibility.
31–35. `Windows` mode falls back for certain targets; splatting only preserves structure up to the native boundary; `Start-Process -ArgumentList` may join arrays; `--%` is Windows-scoped; `--` is typically end-of-options for the target tool.
36–40. Bash `$?` is a numeric exit code while PowerShell `$?` is Boolean; `$LASTEXITCODE` can go stale; PowerShell object-to-text conversion is not binary-transparent; default encodings differ across versions; CMD expands `%VAR%` before running a parenthesized block.
41–45. Delayed expansion can alter values containing `!`; Windows `CreateProcessW` takes a command-line string; native parsers can be custom; a Python child is only one target; Python `shell=False` eliminates the extra shell parser.
46–50. `shlex` does not replace Windows CRT parsing; `spawn` invokes directly while `exec` goes through a shell; batch files invoke CMD semantics; SSH remote adds a second shell parser; to verify: lock interpreter/version → native args mode → executable/version → test hard argv cases → verify stdout/stderr/exit/outputs → deploy cleanly.

## 91. Conclusion

**Portability does not simply mean a script "was written in Bash" or "runs in PowerShell."** It is a contract spanning the **actual interpreter, version and features, argument expansion/quoting, process-spawning API, and target executable parser**.

For POSIX sh and Bash, separate extensions like `[[ ... ]]`, arrays, `declare -A`, `mapfile`, `globstar`, `pipefail`, and minimum versions. For PowerShell, separate Windows PowerShell 5.1 from PowerShell 7/7.3+, especially native argument passing modes and newer syntax that fails **at parse time**. For CMD, understand parse-time expansion and nested command-string risks. For GNU/BSD utilities, the **target tool's** version matters as much as the shell. For Python, Node.js, Go, Java, Rust, and .NET, use separate-argument APIs rather than building shell command strings unnecessarily.

Practical rule to remember: **specify and measure argument boundaries**—including spaces, empty arguments, quotes, backslashes, and Unicode; check exact tool versions; verify exit statuses and outputs; and avoid extra parsing passes through `eval`, `cmd /c`, or SSH command strings when unneeded. In the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this mindset produces scripts and process invocations that are testable, reproducible, and safe to automate across platforms.

# When Patterns Match No Files and Each Shell's Options

When you type `ls *.log` in a directory with no `.log` files, Bash normally passes the literal string `*.log` to `ls`; Zsh by default reports **no matches found**; and Bash with `nullglob` enabled **removes the unmatched pattern from the argument list**. The exact same command can yield three behaviors: retain the pattern, drop the pattern, or fail at the expansion step.

Within the **Expression Expansion** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson focuses on **unmatched pathname globs**, options across Bash/POSIX `sh`/Zsh/Fish, how PowerShell and CMD handle wildcards, and techniques for writing safe, testable CI/CD automation scripts. This knowledge ties directly to quoting, paths, exit codes, and distinguishing Bash from PowerShell.

> **Core rule:** Never assume `*.log` evaluates to an empty list when no files are found. The result depends on the shell, quoting, and active glob options.

## 1. What Is a Glob and Who Expands the Pattern?

Common pathname glob characters:

| Character | General Meaning | Example |
| --- | --- | --- |
| `*` | Matches a sequence of characters in a path component | `*.log` |
| `?` | Matches one character | `file?.txt` |
| `[abc]` | Matches one character from the set | `file[12].txt` |
| `[a-z]` | Matches one character in the range, locale-dependent | `name[a-z].txt` |

Globs **differ from regex**. `*.log` in globbing means "names ending with `.log`," not `grep` regex syntax.

Suppose a directory contains:

```text
workspace/
├── app.log
├── error.log
├── notes.txt
└── .hidden.log
```

In default Bash:

```bash
printf '<%s>\n' *.log
```

Bash normally expands this to `app.log` and `error.log`. `.hidden.log` is not selected by ordinary `*` because names starting with a dot follow special rules.

```text
Command line:  printf '<%s>\n' *.log
                                   |
                                   v
Bash globbing:              app.log error.log
                                   |
                                   v
printf receives argv:        two filenames
```

Here **Bash** processes the glob first, and `printf` receives the arguments afterward. PowerShell or CMD may leave wildcard processing to **the cmdlet/provider/target application** rather than expanding at a Bash-like shell stage.

### 1.1. How Quoting Affects Globs

```bash
printf '<%s>\n' *.log
printf '<%s>\n' '*.log'
printf '<%s>\n' "*.log"
```

The first line allows globbing. The next two lines pass literal `*.log` because `*` is quoted. That is necessary when you want **another program** to receive the pattern and handle it itself:

```bash
find . -name '*.log' -print
```

`find` receives `*.log` and applies its own name-matching logic; without quotes, Bash could expand it before `find` is invoked.

## 2. Default Bash: Unmatched Patterns Are Retained Verbatim

In standard Bash configuration, a pathname glob matching no files is **retained verbatim as text**:

```bash
# Assume no files have this rare extension:
printf '<%s>\n' *.unlikely-lesson-xyz
```

Typical output:

```text
<*.unlikely-lesson-xyz>
```

That **does not prove a file named `*.unlikely-lesson-xyz` exists**. Bash attempted expansion, found no files, and passed the literal pattern to the program.

```bash
ls *.unlikely-lesson-xyz
```

Bash passes that literal string to `ls`, causing `ls` to report that the path cannot be opened. The error happens in the **receiving program**, not during glob expansion.

### 2.1. Arrays and Loops Can Also Be Fooled

```bash
files=( *.unlikely-lesson-xyz )
printf 'count=%d\n' "${#files[@]}"
```

When nothing matches under default Bash, `count` is **1** because the array holds **one literal string**—the pattern—rather than a real file.

```bash
for file in *.unlikely-lesson-xyz; do
  printf 'Would process: %s\n' "$file"
done
```

The loop runs once with `*.unlikely-lesson-xyz` instead of zero times. In automation, never treat iteration count as proof that files exist unless unmatched-glob mode is explicitly controlled.

## 3. Bash `nullglob`: Drop Unmatched Patterns

Bash provides the `shopt` builtin to enable options:

```bash
shopt -s nullglob
```

With `nullglob` enabled, a glob matching no files **produces zero arguments**. Example run inside a subshell so main-session options stay untouched:

```bash
(
  shopt -u failglob
  shopt -s nullglob
  files=( *.unlikely-lesson-xyz )
  printf 'matched count=%d\n' "${#files[@]}"
)
```

Expected output:

```text
matched count=0
```

`shopt -u failglob` disables `failglob` if it was previously enabled, preventing `failglob`'s error behavior from taking precedence.

| Case with `*.log` | Default Bash | Bash with `nullglob` |
| --- | --- | --- |
| `a.log` and `b.log` exist | Two filenames | Two filenames |
| No matching names | One literal string `*.log` | Produces zero words from pattern |
| Quoted `'*.log'` | One literal string | One literal string |
| Need 0 matches to be an error | Must check separately | Must check separately |

**`nullglob` does not automatically turn 0 matches into an error.** It merely makes the pattern disappear, so the invoked program may receive fewer arguments than expected.

### 3.1. Collect Matches into an Array and Check Count

```bash
(
  shopt -u failglob
  shopt -s nullglob
  files=( *.log )

  if (( ${#files[@]} == 0 )); then
    printf 'No matching files; skip processing\n'
  else
    printf 'Matching entries: %d\n' "${#files[@]}"
    for file in "${files[@]}"; do
      printf 'File: %s\n' "$file"
    done
  fi
)
```

`"${files[@]}"` preserves filename boundaries, including names with spaces. Use `"${#files[@]}"` to get the match count—**do not count output lines from `printf '%s\n' "${files[@]}"`**: Bash `printf` still emits a blank line if the format contains `%s` with zero arguments.

## 4. Bash `failglob`: Zero Matches Is an Expansion Error

When `failglob` is enabled:

```bash
shopt -s failglob
```

Bash raises an error **during pathname expansion** if a pattern matches nothing. It neither passes the literal pattern to the command nor silently drops it like `nullglob`.

Test in a **child Bash process** so your current shell options remain intact:

```bash
bash -c 'shopt -s failglob; printf "%s\n" *.unlikely-lesson-xyz'
printf 'child exit code=%s\n' "$?"
```

When no files match, the child Bash prints an expansion error and exits with a nonzero status. Its `printf` statement is never executed with the unmatched glob.

| Bash Mode | Result for Unmatched `*.log` |
| --- | --- |
| Default | Retains literal string `*.log` |
| `nullglob` | Removes glob string from argument list |
| `failglob` | Emits expansion error; skips running target command normally |

### 4.1. What If Both `failglob` and `nullglob` Are Enabled?

When both options are enabled, **`failglob` takes precedence** on unmatched patterns: Bash errors instead of dropping the pattern. To collect a potentially empty array intentionally, disable `failglob` and enable `nullglob`:

```bash
(
  shopt -u failglob
  shopt -s nullglob
  matches=( *.log )
  printf 'count=%d\n' "${#matches[@]}"
)
```

**Note on error handling:** expansion errors occur **before the target command runs**, unlike `ls` receiving a literal filename and returning an error code. When you want to check for matches without interrupting control flow, arrays with `nullglob` are generally easier to manage in `if` logic.

## 5. Bash/POSIX `set -f`: Disable Pathname Expansion Completely

`set -f` (also known as `noglob`) is not a "0-match mode"; it **disables pathname expansion** across the shell:

```bash
(
  set -f
  printf '<%s>\n' *.log
)
```

No matter how many `.log` files exist in the directory, `*.log` is passed **literally** because globbing is off.

```bash
(
  set -f
  printf 'literal=<%s>\n' *.log
  set +f
)
```

`set +f` re-enables pathname expansion. `set -f` exists across POSIX shells, whereas `nullglob`/`failglob` and `shopt` are **Bash** features.

**Choose sensibly:** if you simply want to pass one pattern as literal text to a tool, quoting `'*.log'` is usually sufficient without toggling shell-wide globbing state.

## 6. Bash Options That Change Whether Anything Matches

Whether a pattern "matches nothing" depends on the **active file-matching rules**. Beyond `nullglob`/`failglob`, Bash provides:

| Option | Role | Example Impact |
| --- | --- | --- |
| `dotglob` | Allows standard globs to match names starting with `.` | `*.log` can match `.hidden.log` |
| `globstar` | Allows `**` to recurse across path components | `**/*.log` can match at multiple depths |
| `nocaseglob` | Case-insensitive glob matching per environment | `*.log` can match `APP.LOG` |
| `extglob` | Enables extended patterns like `@(a\|b)` | Alters pattern syntax recognized by Bash |
| `nullglob` | Drops pattern on 0 matches | Resulting array can be empty |
| `failglob` | Raises error on 0 matches | Suits mandatory-match conditions |

Inspect option states:

```bash
shopt nullglob failglob dotglob globstar nocaseglob extglob
```

Test including hidden names inside a **subshell**:

```bash
(
  shopt -u failglob
  shopt -s nullglob dotglob
  logs=( *.log )
  printf 'Number of matching entries including dotfiles: %d\n' "${#logs[@]}"
)
```

Never assume `**` is always recursive: **in Bash `globstar` must be enabled**. When scanning entire trees, weigh performance, permissions, and large file counts.

### 6.1. Presence of Hidden Files Changes Outcomes

Suppose a directory contains **only** `.hidden.log`:

- Default Bash treats `*.log` as **0 matches** and keeps the literal pattern.
- Bash with `dotglob` treats `.hidden.log` as a match.
- Bash with both `dotglob` and `nullglob` collects one element, not 0.

When a script must handle hidden files, specify that requirement explicitly; **never treat default shell behavior as an implicit business contract**.

### 6.2. Avoid Depending on User Terminal Glob Settings

Interactive Bash sessions may have `nullglob`, `failglob`, `dotglob`, or `GLOBIGNORE` configured, altering the match set. CI runners might use non-interactive Bash, `sh`, Zsh, or differently configured containers.

In scripts requiring deterministic behavior:

1. Specify the exact interpreter, e.g., `#!/usr/bin/env bash` when using Bash features.
2. Set required glob options inside a **controlled scope**, such as a subshell.
3. Verify actual results before calling file-mutating tools.
4. Never depend on aliases, profiles, or options toggled manually in another terminal.

## 7. POSIX `sh`: No `nullglob`/`failglob` Like Bash

In POSIX shells, unmatched pathname globs are normally **retained literally**. You cannot put `shopt -s nullglob` into a `#!/bin/sh` script and expect it to exist.

A **POSIX-portable** loop pattern when handling **regular files** only:

```sh
#!/bin/sh

directory=${1:-.}

if [ ! -d "$directory" ]; then
  printf 'ERROR: directory not found: %s\n' "$directory" >&2
  exit 2
fi

found=0
for file in "$directory"/*.log; do
  [ -f "$file" ] || continue
  found=1
  printf 'File: %s\n' "$file"
done

if [ "$found" -eq 0 ]; then
  printf 'No regular .log files found\n'
fi
```

`"$directory"` protects the input directory path, while `/*.log` at the end stays **unquoted** so the shell globs it. If nothing matches, the loop receives a literal such as `./*.log`, which `[ -f "$file" ]` skips because it does not point to a regular file.

This pattern has **intentional limits**:

- It skips **directories** ending in `.log` because it checks `-f`.
- For symlinks pointing to regular files, `-f` succeeds; broken symlinks are not counted as regular files.
- It does not automatically include dotfiles in POSIX `sh`.
- If you want to handle **all entry types** rather than regular files only, choose existence and type checks to match your requirements.

**Key takeaway:** pure POSIX scripts filter unmatched globs by **testing each candidate** instead of relying on Bash options absent from the target shell.

## 8. Zsh: `NOMATCH`, `NULL_GLOB`, and `NONOMATCH`

Zsh is a different shell from Bash, with its own pathname globbing rules and options. In standard Zsh configurations, **`NOMATCH` is enabled**: if a pattern matches nothing, Zsh reports an error such as:

```text
zsh: no matches found: *.unlikely-lesson-xyz
```

This is an **error from the shell itself during glob expansion**, not the target program failing after receiving a literal string as in default Bash.

| Zsh Setting | If `*.log` Matches Nothing |
| --- | --- |
| `NOMATCH` (usually default) | Raises a no-matches error |
| `setopt NULL_GLOB` | Drops the pattern, generating zero arguments |
| `setopt NONOMATCH` or `unsetopt NOMATCH` | Retains the literal pattern |
| Zsh qualifier suffix `(N)` | Allows **that single pattern** to match nothing without error |

Observation example in a **child Zsh process**, if `zsh` is installed:

```zsh
zsh -fc 'setopt NULL_GLOB; files=( *.unlikely-lesson-xyz ); print -r -- "count=${#files}"'
```

For an unmatched pattern, the expected output is `count=0`.

Using a per-glob qualifier in Zsh:

```zsh
files=( *.log(N) )
print -r -- "count=${#files}"
```

In Zsh, the `(N)` qualifier requests **0 results instead of an error** for that one pattern without altering `NULL_GLOB` globally. This is **not Bash syntax**: Bash interprets `(` and `)` differently or reports a syntax error.

### 8.1. Picking the Option That Fits Your Goal

If **files are mandatory**, `NOMATCH` fits well by catching missing inputs early. If **an empty list is valid**, `(N)` on the pattern or scoped `NULL_GLOB` expresses intent cleanly.

When migrating a Bash script to Zsh, never just swap the shebang while keeping unmatched-glob assumptions. Review and declare the 0-match policy for each block, or pin the original shell for consistent behavior.

## 9. Fish: Zero Matches Usually Errors, With Contextual Exceptions

Fish has its own language and syntax and is **not POSIX `sh`- or Bash-compatible**. In an ordinary command with an unmatched wildcard, Fish normally reports an error instead of passing the literal pattern.

Illustrative Fish example:

```fish
printf '<%s>\n' *.unlikely-lesson-xyz
```

When nothing matches, Fish reports that no wildcard matched and does not execute the command with a literal glob argument like default Bash.

However, Fish makes **contextual exceptions** for constructs like `for`, `set`, and `count`, where a glob can evaluate to an empty list without throwing an error.

A familiar Fish loop:

```fish
for file in *.log
    printf 'File: %s\n' "$file"
end
```

If no files match, this loop runs **zero iterations**. Do not use this loop syntax in Bash; Bash requires `do` and `done`.

**Key difference:** do not assume Fish has `shopt -s nullglob` or `setopt NULL_GLOB`. Zero-match handling follows Fish's own rules and command contexts. For cross-shell automation, run scripts using an **explicitly specified interpreter** rather than relying on whatever interactive shell a user runs.

## 10. PowerShell: Provider/Cmdlet Wildcards Differ from Bash Globbing

PowerShell **does not expand `*.log` into a list of paths for every native executable by default** the way Bash does. Many PowerShell commands resolve wildcards via **providers**, such as `Get-ChildItem` using the FileSystem provider.

Example:

```powershell
Get-ChildItem -Path '.\*.log' -File
```

If the current directory has matching files, the cmdlet lists them. If no files match in an existing directory, it normally emits an **empty output set**. However, if the base path itself does not exist or the provider encounters an error, the cmdlet can raise an error. Do not assume every 0-result outcome means "no error."

### 10.1. In PowerShell, Quoting Does Not Disable Wildcards on `-Path`

Compare:

```powershell
Get-ChildItem -Path '*.log'
Get-ChildItem -LiteralPath '*.log'
```

- `-Path` **can interpret wildcards**, even when the string is inside single or double quotes in PowerShell.
- `-LiteralPath` requires treating the string **verbatim**, without treating `*`, `[`, or `]` as wildcards.

This is a major contrast with Bash: in Bash, `'*.log'` **prevents shell globbing**; in PowerShell, `'*.log'` is still **evaluated as a pattern by the cmdlet** when passed to `-Path`.

Literal-path example when a filename contains wildcard characters:

```powershell
$target = 'C:\Reports\plan[final].txt'
Test-Path -LiteralPath $target
```

`-LiteralPath` is right whenever the input variable holds a **specific filename** rather than a search pattern.

### 10.2. Wrap Results in an Array to Detect 0 Matches Reliably

When processing `.log` files in an explicit directory:

```powershell
$directory = '.'

if (-not (Test-Path -LiteralPath $directory -PathType Container)) {
    throw "Directory is missing: $directory"
}

$files = @(Get-ChildItem -LiteralPath $directory -Filter '*.log' -File -ErrorAction Stop)

if ($files.Count -eq 0) {
    Write-Output 'No .log files found'
}
else {
    foreach ($file in $files) {
        Write-Output ("File: {0}" -f $file.FullName)
    }
}
```

`@(...)` wraps output in an **array** so `.Count` works consistently for 0, 1, or many files. `-Filter` uses FileSystem provider filtering, while `-LiteralPath` anchors the **exact source directory**.

Another difference: PowerShell `Get-ChildItem` normally skips hidden items unless `-Force` is passed, and `-like` is case-insensitive by default—unlike typical Bash on Linux. Thus match counts on the same directory tree do not necessarily match Bash.

### 10.3. How Do Native Programs Receive Wildcards?

```powershell
& 'C:\Tools\reporter.exe' '*.log'
```

Here PowerShell passes the single argument string `*.log` to the native executable per PowerShell argument-passing rules. **There is no guarantee PowerShell will replace that argument with a Bash-style file list**. The native program may expand wildcards itself, treat them literally, or reject them; consult the target application's documentation.

**Distinction:** `Get-ChildItem -Path '*.log'` and `& $exe '*.log'` are **two different interfaces**. The first is a cmdlet evaluating wildcards through a provider; the second invokes a native executable.

## 11. Command Prompt: Wildcards Are Typically Handled by Commands

In `cmd.exe`, `*` and `?` are usually handled by **internal commands or external executables**. Never assume CMD performs Bash-style pathname expansion before invoking native executables.

Example:

```bat
dir /b *.log
```

`dir` is a built-in CMD command that supports wildcards. When nothing matches, `dir` prints `File Not Found`. That is not the same class of mechanism as Bash's `failglob`: CMD and `dir` follow their own rules.

Checking whether matching files exist without parsing localized `dir` output:

```bat
if exist "*.log" (
  echo Matching file or directory entry exists
) else (
  echo No matching entry found
)
```

CMD's `if exist` supports wildcards in existence checks. If you need **regular files only** or specific file-type filtering, add explicit checks; `if exist` alone does not distinguish file types fully.

### 11.1. Why Shouldn't You Infer CMD Behavior from Bash?

- CMD lacks Bash builtins like `shopt`, `nullglob`, and `failglob`.
- The built-in `dir` command interprets wildcards itself and prints a message when nothing matches.
- A Windows executable receiving `*.log` may expand the pattern itself or take it literally, depending on the program/runtime.
- CMD has its own rules for `^`, `%`, quotes, and paths.

When you need **consistent cross-platform results**, pick an explicit shell and use that shell's enumeration/validation idioms instead of expecting identical glob behavior across Bash, PowerShell, and CMD.

## 12. Comparison Table of Unmatched-Glob Behavior

This table summarizes **illustrative contexts** and does not claim every command or platform shares one parser.

| Shell / Tool | Unmatched `*.log` Behavior | How to Adjust |
| --- | --- | --- |
| Default Bash, unquoted glob | Keeps literal pattern string | Enable `nullglob` or `failglob` as needed |
| Bash with `nullglob` | Drops pattern; may produce 0 arguments | Check array length |
| Bash with `failglob` | Expansion error | Use when 0 matches must fail |
| Bash/POSIX `sh` with `set -f` | Disables globbing; keeps literal | `set +f` or quoting per goal |
| Standard POSIX `sh` | Unmatched pattern stays literal | Loop and check file type as desired |
| Standard Zsh with `NOMATCH` | No-match error | `NULL_GLOB`, `NONOMATCH`, or `(N)` |
| Fish, normal command | Typically no-matches error | Use `for`/`set` contexts when 0 matches is allowed |
| PowerShell `Get-ChildItem` with wildcard | Emits empty output if directory exists, or errors if path/provider is invalid | `-Filter` and `@(...)` for arrays; `-LiteralPath` for literal paths |
| CMD `dir *.log` | `dir` evaluates wildcard itself and may report not found | `if exist` for match existence |
| PowerShell calling native executable | Wildcard normally passed as argument; app decides | Do not assume Bash-style expansion |

**Syntaxes are not interchangeable:** `nullglob` and `failglob` are Bash options; `NULL_GLOB` and `NOMATCH` belong to Zsh; `-Path`/`-LiteralPath` belong to PowerShell cmdlets. Porting a script to another shell requires checking both quoting and zero-match policies.

## 13. Safe Bash Pattern When the File List May Be Empty

Example job that processes `.log` files if present, treating zero files as non-erroneous:

```bash
#!/usr/bin/env bash

directory=${1:-.}

if [[ ! -d "$directory" ]]; then
  printf 'ERROR: directory unavailable: %s\n' "$directory" >&2
  exit 2
fi

(
  shopt -u failglob
  shopt -s nullglob

  logs=( "$directory"/*.log )

  if (( ${#logs[@]} == 0 )); then
    printf 'No .log files to process\n'
    exit 0
  fi

  for file in "${logs[@]}"; do
    [[ -f "$file" ]] || continue
    printf 'Would process: %s\n' "$file"
  done
)
```

Characteristics of this pattern:

- `directory` is quoted to protect the directory portion, while `/*.log` stays unquoted so Bash performs globbing.
- `nullglob` makes the array have **0 elements** when nothing matches.
- Quoted array iteration preserves every filename even with spaces.
- `-f` skips directories matching the pattern when only regular files are wanted.
- The subshell keeps `shopt` mutations confined to the test block.
- Uses **Would process** to dry-run without deleting or overwriting data.

### 13.1. When Missing Files Must Error

```bash
(
  shopt -u failglob
  shopt -s nullglob
  logs=( *.log )

  if (( ${#logs[@]} == 0 )); then
    printf 'ERROR: at least one .log entry is required\n' >&2
    exit 3
  fi

  printf 'Found %d matching entries\n' "${#logs[@]}"
)
```

This controls the exact message and exit code; `failglob` also fails, though **at the expansion step**. If at least one **regular file** is required, filter with `-f` before counting since a directory named `old.log` also matches the glob.

### 13.2. When Exactly One File Is Required

```bash
(
  shopt -u failglob
  shopt -s nullglob
  candidates=( *.config.json )

  if (( ${#candidates[@]} != 1 )); then
    printf 'ERROR: expected one config, found %d\n' "${#candidates[@]}" >&2
    exit 3
  fi

  printf 'Selected: %s\n' "${candidates[0]}"
)
```

Never grab the first element before checking length; when multiple matches exist, picking the first arbitrarily without a criterion causes subtle bugs.

## 14. Patterns in Variables: Data or Shell Syntax?

A variable can hold a text pattern:

```bash
pattern='*.log'
printf 'Literal pattern: %s\n' "$pattern"
```

When quoted, Bash passes the string verbatim as **one argument**. Using unquoted `$pattern` as a command argument triggers **word splitting and pathname expansion** after parameter expansion. That causes data containing spaces, asterisks, or question marks to split uncontrollably.

When an application accepts a pattern interface, pass the pattern as **data**:

```bash
pattern='*.log'
directory='.'
find "$directory" -type f -name "$pattern" -print
```

Bash does not expand `"$pattern"`, while `find` applies it to filenames. `find` searches **recursively**, unlike the `*.log` glob in the current directory. Choose scope intentionally.

**Avoid `eval`** to "re-expand a glob stored in a string": it turns text into shell code and introduces injection risk.

## 15. Hidden Files, Case Sensitivity, and Entry Types

A glob can yield different outputs even on an unchanged directory tree because of:

1. **Leading dots:** default Bash excludes `.hidden.log` from `*.log` unless an option like `dotglob` is active.
2. **Case sensitivity:** Bash offers `nocaseglob`; PowerShell `-like` is case-insensitive by default.
3. **Files vs. directories:** wildcards can match directories, symlinks, or regular files. Filter explicitly if you want files only.
4. **Ordering:** never treat the first file as a business default without defining sort criteria.
5. **Locale and filesystem:** range patterns like `[a-z]` can depend on locale, and filesystems differ in case handling.

Specify requirements for hidden files, symlinks, recursion, and case sensitivity explicitly; they are **independent** of unmatched-glob policy.

## 16. Watch Out When `nullglob` Leaves a Command with Zero Arguments

`nullglob` can turn a command invocation expecting a file list into a call with **no file arguments at all**. Some utilities fail; others switch to reading stdin or fall back to listing the current directory.

```bash
(
  shopt -u failglob
  shopt -s nullglob
  files=( *.unlikely-lesson-xyz )

  if (( ${#files[@]} > 0 )); then
    printf 'Ready for %d entries\n' "${#files[@]}"
  else
    printf 'Skip processing: empty list\n'
  fi
)
```

Safety rules:

- **Check element count** before passing globs to commands that delete, overwrite, or publish data.
- Quote array elements to preserve argument boundaries and special characters.
- If filenames can begin with `-`, pass `--` before operands when supported, or prefix paths explicitly with `./`.
- Never concatenate filenames into a string and run `eval`.
- Pre-checking does not eliminate changes occurring between check and action (*race conditions*).

## 17. Diagnosing Unexpected Glob Results

When seeing errors or unexpected match counts, inspect in order:

| Symptom | Likely Cause to Check | Next Step |
| --- | --- | --- |
| Bash passes literal `*.log` to program | No match under default behavior | Check `shopt nullglob failglob` and array contents |
| Bash reports expansion no match error | `failglob` is enabled | Check `shopt failglob` |
| Zsh reports `no matches found` | `NOMATCH` is enabled | Inspect `setopt`; consider `(N)` qualifier |
| Fish reports wildcard did not match | Glob used in an ordinary command | Check `for`/`set` context and Fish syntax |
| PowerShell returns no files | Empty directory, wrong `-Path`, or provider error | Check directory, `Test-Path`, and Error stream |
| PowerShell treats filename as wildcard | Used `-Path` instead of `-LiteralPath` | Use literal parameter for concrete paths |
| CMD `dir` prints File Not Found | No matching entries in current directory | Check `cd` and `if exist` |
| Hidden files missing from matches | Dotfile/hidden rules differ | Check `dotglob`, `-Force`, or explicit conditions |
| Glob matches more than expected | Overly broad pattern, recursion, missing type filter | Narrow directory, check `globstar` and `-f` |

In Bash, inspect state without modifying it:

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
shopt nullglob failglob dotglob globstar nocaseglob
```

In PowerShell:

```powershell
$PSVersionTable.PSVersion
Get-Location
Test-Path -LiteralPath '.'
```

Never rely solely on `$SHELL` to determine which shell is **executing a script**: it reflects the login shell, not the active process. For automation, declare the interpreter explicitly and test in the actual target CI runner/container/shell.

## 18. Practice Exercises and Expected Results

### Exercise A — How Many Matches in Default Bash?

Suppose no `.lesson-no-match` files exist:

```bash
files=( *.lesson-no-match )
printf '%d\n' "${#files[@]}"
```

**Answer:** in default Bash, `1` because the array stores one **literal pattern** string rather than a real filename.

### Exercise B — `nullglob` Produces an Empty Array

```bash
(
  shopt -u failglob
  shopt -s nullglob
  files=( *.lesson-no-match )
  printf '%d\n' "${#files[@]}"
)
```

**Answer:** when nothing matches, prints `0`. The `shopt` change exists only inside the subshell.

### Exercise C — How Does `failglob` Differ?

```bash
bash -c 'shopt -s failglob; printf "%s\n" *.lesson-no-match'
printf 'Child exit code: %s\n' "$?"
```

**Answer:** the child Bash prints an expansion error and skips executing `printf` on the unmatched pattern. The child's exit code is nonzero.

### Exercise D — Does Quoting Make the Glob Disappear?

```bash
printf '<%s>\n' '*.log'
printf '<%s>\n' "*.log"
```

**Answer:** both print `<*.log>`. Because `*` is quoted, pathname expansion does not occur regardless of `nullglob`/`failglob`.

### Exercise E — POSIX `sh` Loop

```sh
for file in ./*.log; do
  [ -f "$file" ] || continue
  printf 'File: %s\n' "$file"
done
```

**Answer:** if no regular files match, nothing prints; literal `./*.log` is skipped by `-f`. If directories or broken symlinks must be handled, design the check accordingly.

### Exercise F — Can Zsh Allow One Glob to Match Nothing?

```zsh
files=( *.log(N) )
print -r -- "count=${#files}"
```

**Answer:** the `(N)` qualifier lets that individual pattern produce 0 matches instead of throwing `NOMATCH`. Use only when executing **Zsh**, never Bash.

### Exercise G — PowerShell `-Path` and `-LiteralPath`

```powershell
Get-ChildItem -Path '*.log' -File

# Query a literal path, not a wildcard:
Test-Path -LiteralPath '*.log'
```

**Answer:** `-Path` lets the FileSystem provider process wildcards; `-LiteralPath` checks whether a literal filename exists. Placing a string in single quotes **does not disable** wildcards on `-Path` in PowerShell.

### Exercise H — CMD Existence Check

```bat
if exist "*.log" (
  echo At least one matching entry exists
) else (
  echo No matching entry
)
```

**Answer:** `if exist` evaluates wildcards in CMD instead of parsing `dir` text. It does not distinguish whether matches are regular files or directories.

### Exercise I — Why Not Count `printf` Lines?

```bash
(
  shopt -u failglob
  shopt -s nullglob
  files=( *.lesson-no-match )

  printf 'count=%d\n' "${#files[@]}"
  printf 'item=<%s>\n' "${files[@]}"
)
```

**Answer:** `count` is `0`, yet the second `printf` still prints `item=<>` due to how Bash `printf` handles format strings with zero arguments. Always use **array length** when counting files.

## 19. Self-Check Questions

1. **What does default Bash do if a glob matches nothing?** Normally keeps the pattern string as one word/argument.
2. **What does `nullglob` do?** Removes unmatched patterns from expansion results.
3. **What does `failglob` do?** Raises an expansion error when a pattern matches nothing.
4. **What happens if both `nullglob` and `failglob` are enabled?** `failglob` takes precedence.
5. **Is `set -f` a mode that drops unmatched globs?** No, it disables pathname expansion completely.
6. **Does Bash expand `'*.log'`?** No, because `*` is quoted.
7. **Why can Bash run a `for` loop once even when no files match?** Because the pattern is retained verbatim.
8. **Why does `*.log` normally miss `.hidden.log` in default Bash?** Dotfile rules; controllable with `dotglob`.
9. **Does POSIX `sh` support `shopt -s nullglob`?** Never assume so; `shopt` is Bash-specific.
10. **What does default Zsh usually report on zero matches?** A `NOMATCH` error.
11. **What does `*.log(N)` mean in Zsh?** Allows 0 matches for that specific pattern.
12. **Does Fish always retain unmatched globs like Bash?** No; normal commands error, while `for` has exceptions.
13. **Do PowerShell single quotes around `*.log` disable wildcards on `-Path`?** No, wildcards are handled by the cmdlet/provider.
14. **In PowerShell, what should you use when you need a literal path?** `-LiteralPath` when supported by the cmdlet.
15. **Does CMD automatically glob for every native executable before running it?** No; internal commands or target apps handle wildcards themselves.
16. **How do you accurately detect 0 matches in Bash `nullglob`?** Collect into an array and check its element count.
17. **Why does `"$directory"/*.log` still glob `*.log`?** The directory variable is quoted while `*` stays outside quotes.
18. **Why avoid `eval` with dynamic patterns?** It turns data into shell code and introduces injection risk.

## 20. Pre-CI Script Checklist

- [ ] Verified which shell executes the script and whether glob options are supported?
- [ ] Chosen a **0-match** policy: skip, fail with error, or retain literal?
- [ ] Explicitly controlled `nullglob`/`failglob`/`set -f` or target-shell equivalent?
- [ ] Distinguished quoted literal patterns from unquoted shell-expanded globs?
- [ ] Used arrays/collections and element count instead of counting stdout lines?
- [ ] Decided on hidden files, directories, symlinks, case sensitivity, and recursion?
- [ ] Preserved boundaries for filenames with spaces, special characters, or leading `-`?
- [ ] Validated the source directory so missing-directory errors are not confused with empty results?
- [ ] Guarded against invoking write/delete tools when the file list is unexpectedly empty?
- [ ] Tested on the actual target Bash/Zsh/Fish/PowerShell/CMD CI runner?

**Key takeaway:** **no match does not mean the same thing across shells**. Default Bash retains the pattern, `nullglob` drops it, and `failglob` errors; Zsh has `NOMATCH` and `(N)`, Fish has contextual rules, and PowerShell/CMD delegate matching to cmdlets/providers or target commands. Pin the interpreter, quote what must stay literal, collect and validate lists before acting, and return clear exit codes so scripts run safely, stably, and testably.

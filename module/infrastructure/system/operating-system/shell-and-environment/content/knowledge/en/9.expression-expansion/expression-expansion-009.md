# Distinguishing Globs from Regular Expressions

The two patterns `*.log` and `.*\.log$` look similar, yet **they do not belong to the same pattern language**. The first is normally a **glob** for selecting filenames; the second is a **regular expression** (regex) for matching strings that end with `.log`. Confusing them can cause a script to read the wrong files, miss matches, or fail unexpectedly when moving between Bash and PowerShell.

This lesson belongs to the **Expression Expansion** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Its goal is to show how globs and regex work, identify **which component expands or evaluates the pattern**, distinguish filename patterns from content patterns, apply proper quoting and zero-match handling, and write safe, testable search commands and pipelines in Bash and PowerShell.

## 1. Globs and Regex Solve Different Problems

A **glob** is a pattern using wildcards to match **filenames, path components, or strings**, depending on the tool. In Bash, an unquoted glob in an ordinary argument can be **expanded into multiple real paths before the command runs**. That is *pathname expansion*.

A **regex** is a pattern language describing character sequences to inspect **text strings**. It is normally processed by `grep`, `sed`, `Select-String`, a regex library, or an operator like `-match`. Having a regex on the command line does not make Bash select files automatically.

Examples:

- Select `.log` files in the current directory: glob `*.log`.
- Find lines **starting** with `ERROR`: regex `^ERROR`, used with `grep -E` or a regex engine.
- Select `.log` files and then search for `ERROR` lines inside them: combine **both glob and regex**, each handling a separate part.

| Aspect | Glob | Regex |
| --- | --- | --- |
| Typical purpose | Select filenames/paths; wildcard string matching. | Search, validate, or extract text by structure. |
| `*` | Usually represents **0 or more characters** in the matched component. | Repeats the **preceding expression 0 or more times**. |
| `?` | Usually represents **exactly one character**. | Repeats the **preceding expression 0 or 1 time** in ERE/.NET. |
| `.` | Usually a **literal** dot in globs. | Usually **any single character**. |
| `[0-9]` | One character in the digit range. | One character in the digit range. |
| Negated character class | `[!0-9]` in Bash globs. | `[^0-9]` in regex. |
| Anchors | Wildcard matching usually covers the whole name/string depending on the tool. | Uses `^` and `$` to anchor start/end of line or string. |
| Processing component | Shell, filesystem provider, or glob-supporting app. | Regex engine, e.g., in `grep -E` or `-match`. |

**Important:** regex is not one identical language across every platform. `grep -E` uses *extended regular expressions* (ERE); PowerShell `-match` uses .NET regex; `grep -P` offers PCRE features if your `grep` build supports it. Patterns with `+`, `?`, `|`, or `\d` cannot be moved verbatim across every engine.

## 2. Common Glob Symbols in Bash

Suppose a directory contains:

```text
.
├── app.log
├── error.log
├── .hidden.log
├── notes.txt
├── file1.txt
├── file2.txt
├── report-2025.csv
├── report-2026.csv
└── archive/
    └── old.log
```

In Bash under typical glob settings:

| Glob Pattern | Illustrative Matches | Reason |
| --- | --- | --- |
| `*.log` | `app.log`, `error.log` | `*` matches 0 or more characters within a path component. |
| `file?.txt` | `file1.txt`, `file2.txt` | `?` matches one character. |
| `report-20??.csv` | `report-2025.csv` and `report-2026.csv` | Two `?` wildcards correspond to two characters. |
| `report-202[56].csv` | `report-2025.csv` and `report-2026.csv` | `[56]` allows `5` or `6`. |
| `file[!2].txt` | `file1.txt` | Character at that position is not `2`. |
| `archive/*.log` | `archive/old.log` | Matches entries directly inside `archive`. |

In **Bash pathname expansion**, standard single-component wildcards **do not cross `/`**. Therefore, `*.log` does not match `archive/old.log`. Also, Bash by default excludes filenames beginning with a dot (like `.hidden.log`) from `*.log`.

### 2.1. Observing the Shell Expand Globs Before Execution

If the current directory contains `.log` files:

```bash
printf 'File: [%s]\n' ./*.log
```

Bash expands `./*.log` into **filename arguments**, and only then invokes the `printf` builtin. `printf` does not search for files itself.

Contrast with:

```bash
printf 'Pattern literal: [%s]\n' './*.log'
printf 'Pattern literal: [%s]\n' "./*.log"
```

Single or double quotes tell Bash to **preserve `*` literally**, skipping pathname expansion at that position. This is the central rule: **quote globs when you want the program to receive the raw pattern; leave globs unquoted when you want the shell to replace them with filenames**.

### 2.2. Hidden Files and the `dotglob` Option

To match hidden filenames explicitly, start the pattern with a dot:

```bash
printf '%s\n' ./.*.log
```

If you need `*.log` in Bash to match dot-prefixed names as well, use `dotglob`:

```bash
(
  shopt -s dotglob
  printf '%s\n' ./*.log
)
```

Parentheses open a **subshell** so changing `dotglob` does not affect the parent Bash session. Other shells (POSIX `sh`, Zsh, Fish, PowerShell) have different hidden-file rules and options.

### 2.3. No Matching Files: `nullglob` and `failglob`

An easy-to-hit pitfall: Bash **retains the pattern verbatim by default** if a glob finds no matching names.

```bash
printf '[%s]\n' ./definitely-no-match-*.unlikely
```

The output normally contains `./definitely-no-match-*.unlikely` — not an empty list.

| Bash Setting | When Glob Matches Nothing |
| --- | --- |
| Default | Keeps the word containing the glob intact. |
| `shopt -s nullglob` | Removes the unmatched word; passes zero filename arguments from it. |
| `shopt -s failglob` | Reports an expansion error; does not run the command normally. |

You can test this with an array in **Bash**:

```bash
(
  shopt -s nullglob
  files=(./definitely-no-match-*.unlikely)
  printf 'So file: %s\n' "${#files[@]}"
)
```

With no matches, the output is `0`. `nullglob`, `shopt`, and arrays are Bash features, not portable POSIX `sh` syntax.

Without `nullglob`, a safer loop checks each file before using it:

```bash
for file in ./*.log; do
  [ -f "$file" ] || continue
  printf 'Found: %s\n' "$file"
done
```

Quoting `"$file"` preserves names with spaces. `-f` selects regular files only (including symlinks to regular files); adjust the test if handling directories or other entry types.

### 2.4. Recursive Matching

The glob `*.log` does not traverse an entire directory tree. Bash provides `globstar`:

```bash
(
  shopt -s globstar nullglob
  printf '%s\n' ./**/*.log
)
```

With `globstar` enabled, `**` in an eligible position can match **0 or more directory levels**. Hidden files, symbolic links, and related details depend on configuration.

If your script needs portability across Unix-like environments and explicit control over file discovery, `find` may be better suited:

```bash
find . -type f -name '*.log' -print
```

In this command, **`find`**, not Bash, processes the `*.log` pattern; the single quotes are intentional.

## 3. Regex: `.` and `*` Do Not Mean What They Mean in Globs

In ERE regex:

- `.` matches any single character per engine rules.
- `*` repeats the preceding expression 0 or more times.
- `.*` matches 0 or more arbitrary characters.
- `\.` matches a literal dot.
- `^` and `$` anchor the start/end of a line or string in the applicable context.

Therefore:

```text
Glob:  *.log
Regex: ^.*\.log$
```

The glob matches names ending with `.log` per the tool's wildcard rules; the regex `^.*\.log$` expresses an entire line/string ending with `.log`.

Do not write regex `*.log` to mimic a glob: `*` in regex needs a preceding token to repeat, and engines may reject the pattern as invalid.

### 3.1. Basic Regex Patterns with `grep -E`

| ERE Regex | Meaning | Illustrative Matching String |
| --- | --- | --- |
| `ERROR` | Substring `ERROR` anywhere on the line. | `[time] ERROR disk` |
| `^ERROR` | Line starts with `ERROR`. | `ERROR: disk full` |
| `ERROR$` | Line ends with `ERROR`. | `status=ERROR` |
| `^ERROR$` | Entire line is `ERROR`. | `ERROR` |
| `[0-9]{4}` | Exactly four consecutive digits. | `2026` |
| `(ERROR|WARN)` | `ERROR` or `WARN`. | `WARN: retry` |
| `colou?r` | Optional letter `u`. | `color`, `colour` |
| `\.log$` | Ends with `.log` at end of line. | `app.log` |

In regex, `(ERROR|WARN)` is an alternation group. **The regex `|` must stay inside quotes** when passed to `grep` so Bash does not interpret it as a pipeline operator.

### 3.2. Using `grep -E` to Search Content

```bash
printf '%s\n' \
  'ERROR: connection lost' \
  'INFO: completed' \
  'WARN: retry' |
  grep -E '^(ERROR|WARN):'
```

This prints the two lines starting with `ERROR:` or `WARN:`. In this snippet:

1. `printf` produces multi-line data.
2. `|` **outside quotes** is a pipeline handled by Bash.
3. `'^(ERROR|WARN):'` **inside single quotes** is the regex passed verbatim to `grep -E`.
4. `grep -E` runs the regex against **each line's content**.

`grep` does not turn a regex into a list of files. To search inside files, supply filenames as arguments or stream content via stdin.

### 3.3. Different Regex Engines

Default `grep` may use *basic regular expressions* (BRE), whereas `grep -E` uses ERE. Features like `\d` or lookaheads are not standard ERE syntax. `grep -P` is not available in every `grep` installation. PowerShell `-match` uses .NET regex, so supported features and some rules differ.

When writing cross-platform scripts, pick syntax according to the **actual tool**, rather than assuming everything called "regex" shares one symbol set.

## 4. When Does Bash Expand the Pattern vs. When Does the Program Handle It?

The following table shows **similar-looking patterns processed by different components**:

| Command | Who Processes the Pattern? | Purpose |
| --- | --- | --- |
| `printf '%s\n' ./*.log` | Bash expands the glob. | List matching filenames. |
| `printf '%s\n' './*.log'` | No glob expansion; prints pattern verbatim. | Observe literal value. |
| `grep -E 'ERROR' ./*.log` | Bash expands file list; `grep` evaluates regex `ERROR`. | Search content in log files. |
| `find . -name '*.log'` | `find` receives the glob as a string. | Traverse and filter by filename. |
| `[[ $name == *.log ]]` | Bash performs wildcard string matching inside `[[ ... ]]`. | Test name without needing files to exist. |
| `[[ $name =~ \.log$ ]]` | Bash uses ERE with the `=~` operator. | Test string against regex. |

Whether to **quote or not quote** depends on syntactic position:

- **Bash should pick filenames:** glob `./*.log` is normally unquoted.
- **`find -name` should process the pattern itself:** quote `'*.log'`.
- **`grep -E` should process the regex itself:** quote `'^(ERROR|WARN):'`.
- **A variable already holds a file path:** quote `"$file"` to keep one argument intact.
- **Inside Bash's `[[ ... ]]`:** the right-hand side of `==` and `=~` follows special pattern rules, distinct from normal command-argument expansion.

### 4.1. The `find -name` Trap

Correct syntax:

```bash
find . -type f -name '*.log' -print
```

Quotes protect `*.log` so `find` receives **one pattern** and matches it during traversal.

If quotes are omitted:

```bash
find . -type f -name *.log -print
```

Bash can expand `*.log` into multiple filenames right inside the current directory. Receiving malformed extra arguments can make `find` fail. When no files match, Bash leaves the pattern intact, making the script "work sometimes and fail other times."

One detail: how dot-prefixed filenames behave in `find -name` is decided by **`find`**; do not assume it mirrors Bash's `dotglob`.

### 4.2. Combining File Globs and Content Regex

```bash
grep -E '^(ERROR|WARN):' ./*.log
```

Here `'^(ERROR|WARN):'` is a quoted regex; `./*.log` is an unquoted glob expanded by Bash. Under default Bash, if no log files exist, the glob remains a non-existent path and `grep` reports an error. Handle that with `nullglob`, checking the file list, or using `find`.

## 5. Two Matching Styles Built Directly into Bash Conditionals

Bash supports both glob patterns and regex when testing **strings**, without touching the filesystem.

### 5.1. `[[ $name == pattern ]]` Uses Glob-Style Matching

```bash
name='report-2026.csv'

if [[ $name == report-*.csv ]]; then
  printf 'Khop glob\n'
fi
```

`report-*.csv` is a wildcard pattern for the `==` operator inside `[[ ... ]]`. Bash **does not** expand it into a list of paths here, and `report-2026.csv` does not need to exist.

If you quote the entire pattern:

```bash
if [[ $name == 'report-*.csv' ]]; then
  printf 'Khop chuoi literal\n'
fi
```

Quoted characters in the pattern are compared literally, so `report-2026.csv` will not match a literal string containing `*`. **This is a position with special quoting rules**: do not blindly apply "quote every variable and pattern" when intentionally using `==` for wildcard matching.

### 5.2. `[[ $name =~ regex ]]` Uses Regular Expressions

```bash
name='report-2026.csv'
regex='^report-[0-9]{4}\.csv$'

if [[ $name =~ $regex ]]; then
  printf 'Khop regex\n'
fi
```

Storing the regex in a variable avoids escaping ambiguity inside the Bash statement. **Do not quote `$regex`** on the right-hand side of `=~` when regex semantics are intended, because quoted portions can be matched literally. This rule is specific to `=~` and does not apply to normal command arguments.

### 5.3. Full-String Match vs. Partial Match

`[[ $name == *.csv ]]` checks the wildcard pattern against the **entire string**. Meanwhile, `[[ $name =~ csv ]]` succeeds if `csv` appears **anywhere** in the string. To make a regex match only names ending in `.csv`, use `\.csv$`. To enforce a full-string format, anchor both ends with `^` and `$`.

## 6. PowerShell: Wildcard `-like` Differs from Regex `-match`

PowerShell provides the **wildcard** operator `-like` and the **.NET regex** operator `-match`. Both test **strings** and do not search for files on disk.

```powershell
$name = 'report-2026.csv'
$name -like 'report-*.csv'
$name -match '^report-[0-9]{4}\.csv$'
```

Both normally return `True`. Yet the meaning of `*` differs:

| Requirement | Wildcard `-like` | Regex `-match` |
| --- | --- | --- |
| Starts with `report-` | `'report-*'` | `'^report-'` |
| Ends with `.csv` | `'*.csv'` | `'\.csv$'` |
| Contains `ERROR` anywhere | `'*ERROR*'` | `'ERROR'` |
| Four digits after `report-` | `'report-[0-9][0-9][0-9][0-9].csv'` | `'^report-[0-9]{4}\.csv$'` |
| Any single character | `?` | `.` |

`-like` matches the **entire string**, whereas `-match` succeeds if the regex matches any substring. For instance, `'PREFIX ERROR SUFFIX' -match 'ERROR'` is true, while `-like 'ERROR'` is false; to find `ERROR` in the middle with wildcards, use `-like '*ERROR*'`.

By default, `-like` and `-match` in PowerShell are **case-insensitive**. Use `-clike` and `-cmatch` when case sensitivity is required:

```powershell
'Error.log' -like '*.LOG'
'Error.log' -clike '*.LOG'
'Error.log' -match '\.LOG$'
'Error.log' -cmatch '\.LOG$'
```

The case-insensitive pair returns `True`; the `c`-prefixed pair returns `False` for this example.

### 6.1. Where Do `-Filter`, `-like`, and `-match` Apply?

```powershell
Get-ChildItem -File -Filter '*.log'
Get-ChildItem -File | Where-Object Name -like '*.log'
Get-ChildItem -File | Where-Object Name -match '^app-[0-9]{4}\.log$'
```

- `-Filter '*.log'`: the `Get-ChildItem` provider receives the filter pattern; on the FileSystem provider this is typically an efficient name filter.
- `Where-Object Name -like`: wildcard matches the `Name` property of each file object.
- `Where-Object Name -match`: .NET regex matches the `Name` property.
- Output is empty if nothing matches; these commands are read-only.

Do not assume `-Filter` across every provider shares regex syntax or semantics. When targeting a specific filename containing `[` or `]`, `-LiteralPath` is essential:

```powershell
Get-Item -LiteralPath '.\report[final].txt'
```

This example works only if that exact file exists. `-LiteralPath` instructs PowerShell to treat the path **verbatim**, disabling wildcard interpretation there.

### 6.2. Searching Content with Regex in PowerShell

```powershell
Get-ChildItem -File -Filter '*.log' |
    ForEach-Object {
        Select-String -LiteralPath $_.FullName -Pattern '^(ERROR|WARN)\b'
    }
```

`Get-ChildItem` selects **files using a wildcard**, and `Select-String` uses **regex** to search **content**. `-LiteralPath` prevents filenames from being re-interpreted as wildcards during file reading.

On a single string, `-match` returns a Boolean and populates `$Matches`. When the left-hand side is a collection, `-match` returns matching elements rather than a Boolean; know your input type when writing conditionals.

## 7. Windows CMD and Other Programs

In `cmd.exe`, built-in commands like `dir` handle wildcards themselves:

```bat
dir /b *.log
dir /b report-????.csv
```

However, CMD **does not expand globs into multiple arguments for every external program the way Bash does**. An executable receives the literal string `*.log` and decides whether to expand wildcards or not. Therefore, `dir *.log` working does not guarantee an arbitrary program will see the same file list.

CMD lacks a built-in general regex operator like PowerShell's `-match`. `findstr /R` supports a **limited custom regex dialect smaller than ERE/.NET**:

```bat
findstr /R "^ERROR" app.log
```

This searches for lines starting with `ERROR` in `app.log` if the file exists. Never copy a PCRE or .NET regex verbatim assuming `findstr` supports it.

## 8. Real-World Bugs from Confusing Globs and Regex

### Bug 1 — Using a Glob as a Regex

`grep -E '*.log' file.txt` does not mean "lines ending with `.log`." `*` in regex has no valid preceding expression to repeat. Replace with:

```bash
grep -E '\.log$' file.txt
```

`\.log$` requires a literal dot followed by `log` at end of line.

### Bug 2 — Leaving Regex Containing `|` Unquoted

```bash
grep -E '^(ERROR|WARN):' app.log
```

Single quotes ensure `|` and parentheses pass to `grep` instead of being parsed by the shell as pipeline or grouping syntax.

### Bug 3 — Quoting a Glob When Bash Should Pick Files

```bash
printf '%s\n' '*.log'
```

This prints literal `*.log` instead of a file list. Conversely, when `find` should interpret the pattern itself, you must quote `'*.log'`.

### Bug 4 — No Files Match Yet the Unmatched Glob Remains

```bash
for f in ./*.no-such-extension; do
  printf 'Candidate: %s\n' "$f"
done
```

Under default Bash, the loop still runs once with the unmatched pattern. To avoid processing phantom data, enable `nullglob` or check file existence.

### Bug 5 — Believing `*` Automatically Searches Recursively

`*.log` in Bash does not descend into all subdirectories. You need `globstar` enabled, `find`, or `Get-ChildItem -Recurse` for multi-level searches.

### Bug 6 — Neglecting Case Sensitivity

Filename globs on Linux filesystems are typically case-sensitive; PowerShell `-like` and `-match` are case-insensitive by default. Distinguish **string-matching rules** from **filesystem/provider rules**.

### Bug 7 — Using Regex When You Want a Literal Search

To search for literal `a+b`, use a literal search mode such as `grep -F`:

```bash
printf '%s\n' 'a+b' 'aaab' | grep -F 'a+b'
```

Only the `a+b` line matches. In PowerShell, `Select-String -SimpleMatch` likewise performs literal matching. Never pass untrusted user strings straight into regex engines: wrong-dialect or overly complex regexes can trigger errors or excessive resource consumption.

## 9. Combining Both Pattern Types in a Practical Task

### 9.1. Finding Log Files Containing `ERROR` on Unix-Like Systems

Use `find` to filter filenames by glob, then `grep` to search content:

```bash
find . -type f -name '*.log' -exec grep -Fl 'ERROR' -- {} +
```

Explanation:

1. `find .` traverses the directory tree under CWD.
2. `-type f -name '*.log'` filters regular files by **filename pattern**.
3. `grep -Fl 'ERROR'` searches for **literal `ERROR` in content** and prints matching file paths.
4. `--` separates `grep` options from filenames; `{} +` lets `find` batch multiple filenames per invocation when possible.

If you need a content regex like `^(ERROR|WARN):`, change the search command to `grep -El '^(ERROR|WARN):'`. The **filename** and **content** filters remain independent.

### 9.2. Validating Strings Without Disk Files

```bash
name='backup-2026.tar.gz'

if [[ $name == backup-*.tar.gz ]]; then
  printf 'Wildcards matched\n'
fi

regex='^backup-[0-9]{4}\.tar\.gz$'
if [[ $name =~ $regex ]]; then
  printf 'Regex matched\n'
fi
```

Both tests can succeed even when no file exists. Regex is helpful when enforcing exact **four digits**, whereas a glob is shorter when only a prefix/suffix check is needed.

### 9.3. Filtering Files and Content in PowerShell

```powershell
Get-ChildItem -File -Filter '*.log' |
    Where-Object Name -match '^service-' |
    ForEach-Object {
        Select-String -LiteralPath $_.FullName -Pattern '^(ERROR|WARN)\b'
    }
```

Step 1 filters names with the provider wildcard; step 2 filters names with regex; step 3 searches **content** with regex. This command is read-only.

## 10. Checklist for Choosing the Right Tool

When faced with a pattern containing `*`, `?`, `.`, or `[0-9]`, ask yourself:

1. **Selecting filenames or searching content?** Globs usually fit filename selection; regex or literal search fits content.
2. **Which component will evaluate the pattern?** Bash, `find -name`, `grep -E`, PowerShell `-like`, `-match`, or `-Filter`?
3. **Should the shell replace the pattern with a file list before calling the command?** If yes, keep the argument glob unquoted; if the program should receive the raw pattern, quote it.
4. **Full-string match or substring match?** In regex, use `^`/`$` to anchor; in wildcards, check the operator's semantics.
5. **Could there be hidden files, subdirectories, or zero matches?** Handle `dotglob`, `globstar`, `nullglob`, or use an explicit traversal tool.
6. **Do filenames have spaces or special characters?** Quote path variables and use `-LiteralPath` in PowerShell when appropriate.
7. **Are there case, filesystem, or regex-engine differences?** Test in the actual CI/terminal target environment.
8. **Is there a delete/write action?** Before feeding glob results to destructive commands, print/inspect the list and handle empty results. Never use `eval` to construct commands from untrusted data.

## 11. Practice Exercises

### Exercise A — Predict Globs from a Directory Tree

Using the file tree in Section 2, predict results for `*.log`, `file?.txt`, `report-20??.csv`, and `archive/*.log`. Why are `.hidden.log` and `archive/old.log` omitted from default `*.log`?

### Exercise B — Bash Wildcard vs. Literal

```bash
name='report-2026.csv'
[[ $name == report-*.csv ]]
printf 'Wildcard status: %s\n' "$?"

[[ $name == 'report-*.csv' ]]
printf 'Literal status: %s\n' "$?"
```

Explain why the first condition succeeds and the second fails. Try changing `name` to `report-2026.txt` and observe.

### Exercise C — `grep -E` Regex

```bash
printf '%s\n' \
  'ERROR: disk' \
  'INFO: ready' \
  'WARN: retry' \
  'prefix ERROR' |
  grep -E '^(ERROR|WARN):'
```

Predict which lines print. Remove `^` from the regex and compare. Why must patterns containing `|` be quoted in Bash commands?

### Exercise D — PowerShell `-like` and `-match`

```powershell
$name = 'Report-2026.csv'
$name -like 'report-*.csv'
$name -clike 'report-*.csv'
$name -match '^report-[0-9]{4}\.csv$'
$name -cmatch '^report-[0-9]{4}\.csv$'
```

Explain each result in terms of case sensitivity. If you rename it to `Report-ABCD.csv`, why does the four-digit regex no longer match?

### Exercise E — Diagnosing a Script That Fails Only When No Files Exist

A Bash script runs:

```bash
grep -E 'ERROR' *.log
```

When the directory has `.log` files, the command works. When none exist, `grep` reports it cannot find a file literally named `*.log`. Propose how to handle **zero matches** with `nullglob`/file arrays, or with `find`. In your answer, explicitly distinguish: `ERROR` is a **regex** inside `grep -E`, whereas `*.log` is a **filename glob** expanded by Bash.

**Expected outcome:** you can distinguish globs from regex, know **which layer evaluates each expression and when**, combine filename and content patterns properly, and avoid errors from unmatched globs, hidden files, paths with spaces, and differences among Bash, PowerShell, and CMD.

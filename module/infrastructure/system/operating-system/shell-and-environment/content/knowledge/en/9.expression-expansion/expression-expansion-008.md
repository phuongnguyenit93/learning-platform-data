# Filename Expansion with Wildcards

When you type `ls *.log` in a directory containing several log files, you normally get a list of `.log` files without typing each name. The reason is that the shell can perform **filename expansion** (*pathname expansion*, commonly called *globbing*): it matches a pattern containing wildcard characters against filesystem paths and replaces the pattern with the matching pathnames **before launching the command**.

This is an essential skill in the **Expression Expansion** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Understanding globbing helps you work with paths systematically, write safe Bash scripts, predict the arguments a program receives, and avoid confusing shell globs with regex, pipelines, quoting, or PowerShell wildcards.

**Learning objectives:**

- Understand when Bash expands `*`, `?`, and bracket expressions `[...]`.
- Distinguish glob patterns from literal filenames, quotes, shell variables, and application-handled patterns.
- Predict behavior when **no files match**, when encountering **hidden files**, subdirectories, and paths containing spaces.
- Use `nullglob`, `failglob`, and `globstar` cleanly in Bash while knowing portability limits.
- Preview path lists and process each file safely before moving to operations that modify or delete data.
- Distinguish Bash, POSIX `sh`, zsh, PowerShell, and tools like `find` and `grep`.

## 1. Globbing Modifies the Command Before the Program Runs

Suppose the `practice` directory contains:

~~~text
practice/
├── app.log
├── server.log
├── notes.txt
├── report1.csv
├── report2.csv
├── report[final].csv
├── .hidden.log
└── archive/
    └── old.log
~~~

When executed in Bash with default glob options:

~~~bash
printf '<%s>\n' ./practice/*.log
~~~

Bash matches `./practice/*.log` against entries **one level** inside `practice` and passes the resulting pathnames to `printf`. Illustrative output:

~~~text
<./practice/app.log>
<./practice/server.log>
~~~

`printf` does not search for `.log` files itself; Bash expanded the pattern into two arguments. Result ordering is affected by sorting/collation rules and shell configuration, so do not treat it as a strict contract if a workflow requires deterministic ordering.

Model:

~~~text
User:     printf '<%s>\n' ./practice/*.log
                               |
                     Bash pathname expansion
                               |
             ./practice/app.log  ./practice/server.log
                               |
              printf receives 2 pathname arguments
~~~

If the program is `cp`, `mv`, or `rm`, the **expanded pathnames** are the objects acted upon. Always preview the expanded list before introducing data-modifying operations.

## 2. Basic Wildcard Characters

The following symbols are supported in pathname patterns by Bash and many POSIX shells:

| Pattern | Meaning in Glob | Example | Key Note |
| --- | --- | --- | --- |
| `*` | Matches zero or more characters within **one path component** | `*.log` | Does not cross `/` by default |
| `?` | Matches any single character | `file?.txt` | `file10.txt` does not match this pattern |
| `[abc]` | Matches one character from the set | `report[12].csv` | Matches `report1.csv` or `report2.csv` |
| `[a-z]` | Matches one character in the range, locale-dependent | `[a-z]*.txt` | Range interpretation can vary by locale |
| `[!abc]` | Matches one character **not** in the set | `file[!0].txt` | `!` is the standard negation in bracket expressions |
| `[[:digit:]]` | Matches one character in the digit class | `item[[:digit:]].txt` | POSIX character class, subject to locale context |

These patterns operate on **pathnames**. They are not regex; for example, `*.log` is a standard glob, whereas in regex `*` is a quantifier applied to the preceding token.

### 2.1. The `*` Pattern

~~~bash
# Top-level entries in practice ending with .log.
printf '%s\n' ./practice/*.log

# Entries starting with report and ending with .csv.
printf '%s\n' ./practice/report*.csv
~~~

In the second case, `report1.csv`, `report2.csv`, and `report[final].csv` can all match, because square brackets **inside an actual filename** are still characters that `*` can match. Special `[` meaning arises only when it is part of the **glob pattern**, not when it sits inside a candidate filename.

### 2.2. The `?` Pattern

~~~bash
printf '%s\n' ./practice/report?.csv
~~~

This pattern matches `report1.csv` and `report2.csv`, but not `report10.csv` or `report[final].csv`: `?` represents **exactly one character**.

In Unicode environments, details of "one character" can involve locale, encoding, and shell implementation. Do not use `?` as a byte-counting tool for filenames.

### 2.3. Bracket Expressions `[...]`

~~~bash
printf '%s\n' ./practice/report[12].csv
printf '%s\n' ./practice/report[[:digit:]].csv
~~~

The first pattern selects only names having `1` or `2` at that position. The second demonstrates a numeric character class per bracket-expression rules.

Do not confuse:

- `[12]` is **one position** accepting `1` or `2`.
- `[12]*` is a `1`/`2` character followed by any matching string.
- `{1,2}` in Bash belongs to **brace expansion**, not bracket globbing.

When writing locale-sensitive patterns, consider `[[:digit:]]` or an explicit locale setting rather than assuming ranges like `[a-z]` always correspond to a fixed set of code points.

## 3. `/` Splits Paths into Components

Normally, `*` and `?` in pathname expansion **do not match the `/` slash**.

Example:

~~~bash
# Selects only .log entries directly inside practice.
printf '%s\n' ./practice/*.log

# Selects .log entries exactly one subdirectory deep.
printf '%s\n' ./practice/*/*.log
~~~

On the sample directory tree, the second command can match `./practice/archive/old.log`; the first cannot. Never assume `*.log` automatically searches files at arbitrary depths.

`./practice/*/*.log` also spans **only one subdirectory layer** between `practice` and the filename. For recursive traversal, use `find` or Bash's `globstar` option under an explicit policy.

On Windows, filesystem paths commonly use backslashes, yet **PowerShell's argument and wildcard rules differ from Bash**; do not transfer Unix pattern semantics directly to Windows CMD or PowerShell.

## 4. Creating a Controlled Practice Environment

To observe results without touching work files, create an isolated test directory. This example uses Bash on Linux/macOS/WSL and standard utilities; **do not run in directories holding important data**.

~~~bash
# Create a fresh test directory with a system-generated name.
lab=$(mktemp -d) || exit 1
printf 'Lab directory: %s\n' "$lab"

mkdir -p "$lab/archive"

touch "$lab/app.log" "$lab/server.log" "$lab/notes.txt"
touch "$lab/report1.csv" "$lab/report2.csv"
touch "$lab/report[final].csv" "$lab/.hidden.log"
touch "$lab/archive/old.log"
~~~

Use `"$lab"` as a path prefix to avoid working-directory mistakes. Subsequent examples can substitute `"$lab"` for `./practice`:

~~~bash
printf '<%s>\n' "$lab"/*.log
printf '<%s>\n' "$lab"/report?.csv
printf '<%s>\n' "$lab"/*/*.log
~~~

Notice `"$lab"/*.log` is written intentionally: **the directory variable is quoted**, while `*.log` stays outside quotes so Bash performs globbing on the filename component. Writing `"$lab/*.log"` quotes the asterisk and disables pathname expansion.

Automatic cleanup at the end is not required here: before deleting test files, inspect `"$lab"` and its exact contents.

## 5. Quoting Determines Whether a Pattern Expands

Compare:

~~~bash
printf '%s\n' ./practice/*.log
printf '%s\n' './practice/*.log'
printf '%s\n' "./practice/*.log"
printf '%s\n' ./practice/\*.log
~~~

- Line 1: `*` is unquoted, so Bash can expand it to pathnames.
- Lines 2, 3: the entire expression is quoted, so the program receives the literal string `./practice/*.log`.
- Line 4: the asterisk is escaped with a backslash, disabling globbing.

The same applies to `?` and `[ ... ]` when they must remain literal names.

### 5.1. Filenames Containing Literal `[` and `]`

Suppose a file is actually named `report[final].csv`:

~~~bash
# Quote the entire name to keep square brackets literal.
printf '%s\n' './practice/report[final].csv'

# Or quote a variable holding the full name:
filename='./practice/report[final].csv'
printf '%s\n' "$filename"
~~~

If you omit quotes and type `./practice/report[final].csv`, `[final]` may be interpreted as a **single-character set** (`f`, `i`, `n`, `a`, `l`); the shell will not necessarily find the file with literal brackets in its name.

### 5.2. Variables Containing Patterns: Quoted vs. Unquoted

~~~bash
pattern='./practice/*.log'

# Prints one literal string.
printf '<%s>\n' "$pattern"

# Bash can word-split and then pathname-expand the variable's value.
printf '<%s>\n' $pattern
~~~

The second line **can** expand the glob, yet it risks splitting names if the variable contains spaces. In file-processing scripts, it is safer to quote the **directory path** and write the glob pattern directly in syntax:

~~~bash
directory='./practice'
printf '<%s>\n' "$directory"/*.log
~~~

Separating the path base from the glob part this way prevents a directory whose **real name** contains spaces or `*` from being treated as a new pattern.

## 6. Where Does Bash Pathname Expansion Sit in the Expansion Pipeline?

For ordinary Bash words, the general order can be pictured as:

~~~text
Command parsing and quote recognition
      |
Brace expansion (if any)
      |
Tilde, parameter/variable, arithmetic, command substitution
      |
Word splitting (where applicable)
      |
Filename/pathname expansion (globbing)
      |
Quote removal
      |
Final arguments passed to command
~~~

This is a learning model and does not replace all specialized Bash rules. Contexts like variable assignments, `[[ ... ]]`, `case`, arrays, and special expansions follow different rules.

Example:

~~~bash
file_pattern='*.log'
printf '%s\n' $file_pattern
~~~

When the variable is expanded **unquoted**, Bash can perform word splitting and then globbing. With:

~~~bash
printf '%s\n' "$file_pattern"
~~~

Bash passes the exact string `*.log` without expanding filenames. Thus the claim "if a variable contains an asterisk, Bash will automatically glob it" is **false when the variable is properly quoted**.

### 6.1. Brace Expansion Is Not Globbing

~~~bash
printf '%s\n' file{1,2}.txt
~~~

In Bash, `{1,2}` creates two words, `file1.txt` and `file2.txt`, **even if those files do not exist**. That is *brace expansion*; it differs from `file[12].txt`, which expands to pathnames only when matching entries exist.

Brace expansion is not guaranteed by POSIX `sh`; use it only when the target shell supports it. Likewise, do not confuse `$(...)` (command substitution) with globbing: asterisks or brackets in a command do not have a single universal meaning.

## 7. When No Files Match: Three Common Bash Behaviors

This is one of the most frequent sources of automation bugs.

Suppose there are no `.missing` files in `practice`:

~~~bash
printf '<%s>\n' ./practice/*.missing
~~~

**Under default configuration, Bash retains the unmatched pattern** and prints:

~~~text
<./practice/*.missing>
~~~

That is very different from an "empty list." A script running `rm *.missing` can pass the literal string `*.missing` to `rm` when nothing matches; if a **real** file happened to have an asterisk in its name, extreme care would be needed.

Bash provides two options that change behavior when a glob fails to match:

| Bash Option | If Pattern Matches Nothing | When to Use |
| --- | --- | --- |
| Default (neither `nullglob` nor `failglob`) | Retains the pattern itself | Compatibility with standard behavior |
| `shopt -s nullglob` | Drops the word containing the unmatched pattern | Building file-list arrays, counting matches |
| `shopt -s failglob` | Raises an expansion error; command does not execute normally | Wanting immediate failure on unmatched patterns |

Do not enable multiple options together merely to feel "safer": they alter command semantics and can affect other commands if enabled in an interactive session.

### 7.1. Using `nullglob` Inside an Isolated Subshell

~~~bash
(
    shopt -s nullglob

    matches=(./practice/*.missing)
    printf 'Matching paths: %s\n' "${#matches[@]}"

    for item in "${matches[@]}"; do
        printf '<%s>\n' "$item"
    done
)
~~~

`( ... )` runs in a subshell so the `nullglob` change disappears when the block finishes. Assuming no files match, the array has length `0`. This is a clean way to avoid turning an unmatched pattern into a "filename" inside a script.

**Do not rely on `ls` to count when using `nullglob`:**

~~~bash
# Do not infer match count from this output:
# shopt -s nullglob
# ls ./practice/*.missing
~~~

When the pattern disappears, `ls` receives zero pathname arguments and can **list the entire current directory**. Collect matches into an array and check its length before acting.

### 7.2. `failglob` to Catch Errors Early

~~~bash
(
    shopt -s failglob
    printf '<%s>\n' ./practice/*.missing
)
~~~

If no files match, Bash can report an error like `no match` and skip executing `printf`. Because the error happens during the **expansion step**, handling it can differ from catching a non-zero exit code of an already-launched command. Use a separate subshell when testing so your current session is unaffected.

### 7.3. POSIX `sh` and zsh Differ

`nullglob`/`failglob` via `shopt` are **Bash-specific options**, absent from POSIX `sh`. POSIX pathname expansion generally preserves unmatched patterns per standard rules. zsh in many default configurations errors on unmatched globs (`NOMATCH`); zsh also offers its own configuration mechanisms.

When writing portable scripts, verify the **shell executing the script** rather than inferring from the shell shown in a terminal tab.

## 8. Hidden Files and Leading Dots

By default in Bash, patterns like `*` and `*.log` **do not match** names beginning with a dot, such as `.hidden.log`. Either the pattern must explicitly specify the leading dot, or an appropriate option must be enabled.

~~~bash
# Default: does not match .hidden.log.
printf '%s\n' ./practice/*.log

# Pattern starting with a dot: can match .hidden.log.
printf '%s\n' ./practice/.*.log
~~~

In Bash:

~~~bash
(
    shopt -s dotglob nullglob

    files=(./practice/*.log)
    printf 'Including dotfiles: %s\n' "${#files[@]}"

    for file in "${files[@]}"; do
        printf '%s\n' "$file"
    done
)
~~~

`dotglob` lets wildcards match dot-prefixed names in scenarios designed for it. Run inside a subshell so shell state restores automatically on exit.

**Never use `.*` carelessly for recursive or deletion operations:** the special `.` and `..` entries can affect results depending on shell/tool version and settings; newer Bash releases include `globskipdots` with its own rules. Always preview the list and constrain the scope.

Besides `dotglob`, `GLOBIGNORE` and other shell options can alter the match set. When debugging differences across machines, inspect shell state rather than assuming every Bash behaves identically.

## 9. Finding Files Across Multiple Levels: `globstar` and `find`

`*.log` is not automatically recursive. Bash offers the `globstar` extension:

~~~bash
(
    shopt -s globstar nullglob

    # ** as a path component: can match 0 or more directories.
    logs=(./practice/**/*.log)

    printf 'Matched .log files: %s\n' "${#logs[@]}"
    for file in "${logs[@]}"; do
        printf '%s\n' "$file"
    done
)
~~~

With the sample directory tree and suitable options, the list can include top-level `.log` files as well as files inside `archive`. `globstar` is a **Bash** extension, not standard POSIX `sh` globbing. Enable it via `shopt -s globstar` before expanding.

For hidden files, making `globstar` include dot-prefixed directories/files also requires considering `dotglob` and shell-version rules. Never assume `globstar` follows directory symlinks like `find -L`; they are different tools with different traversal policies.

### 9.1. When to Use `find`

`find` is the right fit when you need:

- Recursive traversal filtering by **file type**, depth, modification time, size, or permissions.
- Handling huge numbers of pathnames without cramming all of them onto one command line.
- Passing filenames safely to another program via `-exec ... {} +`.
- Explicit control over symlink-following policy via `find` options.

Read-only example:

~~~bash
find ./practice -type f -name '*.log' -print
~~~

Here **Bash does not expand** `'*.log'` because the pattern is quoted. Once launched, **`find` itself matches** `*.log` against entry names in the directories it traverses. This is not Bash pathname expansion.

When filenames can contain newlines, `-print` output is not a programmatically safe record-delimited format. Implementations supporting `-print0` separate names by NUL bytes; Bash provides `read -r -d ''` to read them safely.

~~~bash
# Read-only example, modifies no files:
while IFS= read -r -d '' file; do
    printf 'Found: %s\n' "$file"
done < <(find ./practice -type f -name '*.log' -print0)
~~~

Process substitution `<(...)` and `read -d ''` in this example are **Bash-specific**. When a program does not require the shell to read each filename, `find ... -exec command ... {} +` can be a better choice.

## 10. Filename Expansion Does Not Select Regular Files Only

Globbing matches **directory entry names**. A pattern can match:

- Regular files.
- Directories whose names match the pattern.
- Symbolic links.
- Other filesystem entry types, depending on the operating system.

For instance, `./practice/*` does not pick files only; it can include the `archive` directory. If a script requires **regular files only**, check explicitly:

~~~bash
for entry in ./practice/*; do
    # Skip unmatched pattern or non-regular-file entries.
    [[ -f "$entry" ]] || continue
    printf 'Regular file: %s\n' "$entry"
done
~~~

The `-f` test normally **follows symbolic links** to their target, so a symlink pointing to a regular file also passes. If policy forbids symlinks, check `-L` separately and consider real paths/target objects based on risk.

Not every glob-matched filename is **executable**, **readable**, or **writable**; permissions, mount points, and file state may vary. Previewing filenames does not by itself verify permissions or target stability.

## 11. Bash Arrays Preserve Individual Pathname Boundaries

When processing multiple files, a Bash array is far safer to manage than concatenating results into a string variable.

~~~bash
(
    shopt -s nullglob

    directory='./practice'
    files=("$directory"/*.log)

    printf 'Number of files: %s\n' "${#files[@]}"

    for file in "${files[@]}"; do
        printf 'File: <%s>\n' "$file"
    done
)
~~~

Key points:

1. `"$directory"` is quoted, so a directory path with spaces is never split.
2. `/*.log` is outside quotes, so globbing applies to **files directly under that directory**.
3. `files=( ... )` stores each pathname as its own array element, without splitting on newlines.
4. `"${files[@]}"` passes each array element as **a separate argument**.
5. `nullglob` ensures an empty array when nothing matches, instead of keeping the raw pattern.
6. `( ... )` isolates shell option changes inside a subshell.

**Common mistake:**

~~~bash
# Unsafe with filenames containing spaces or newlines:
# files=$(ls ./practice/*.log)
# for file in $files; do ...; done
~~~

Never parse `ls` output to obtain a list of pathnames. For very large counts, arrays also consume memory; consider `find` and NUL-delimited streaming instead.

## 12. Bash `extglob` and `nocaseglob`: Extra Features, Not Portable Defaults

Bash also provides extended options:

### 12.1. `nocaseglob`

~~~bash
(
    shopt -s nocaseglob nullglob

    # Can match app.LOG alongside app.log.
    files=(./practice/*.log)
    printf 'Matches ignoring case: %s\n' "${#files[@]}"
)
~~~

`nocaseglob` makes pathname expansion case-insensitive in cases Bash supports. It does not apply by default across all shells or matchers, nor does it mean the underlying filesystem changed case sensitivity.

### 12.2. `extglob`

Bash `extglob` adds extended patterns such as:

| Pattern | Meaning |
| --- | --- |
| `@(a|b)` | Matches exactly one of the alternatives |
| `?(pattern)` | Matches 0 or 1 occurrences of pattern group |
| `*(pattern)` | Matches 0 or more occurrences of pattern group |
| `+(pattern)` | Matches 1 or more occurrences of pattern group |
| `!(pattern)` | Matches anything not matching pattern per extglob rules |

Illustrative example requiring **Bash** with `extglob` enabled before the shell parses the extglob syntax:

~~~bash
# Run in Bash; enable at script level before defining
# functions or commands containing extglob.
shopt -s extglob

# Match either .log or .txt extension at this level.
printf '%s\n' ./practice/*.@(log|txt)
~~~

When unsure whether the target shell/version supports `extglob` or enables it before **parsing** the script, use two separate ordinary patterns or `find`. Note that in some contexts, enabling `extglob` inside the same already-parsed block is not sufficient; safe practice is enabling it at top level before functions containing extglob expressions.

For routine tasks, `*`, `?`, and `[...]` cover most needs.

## 13. Glob Patterns Are Not Regex

Despite sharing characters like `*` and square brackets, globs and regular expressions have different semantics:

| Intent | Bash Glob | Extended Regex (e.g., `grep -E`) |
| --- | --- | --- |
| Name ending in `.log` | `*.log` | `.*\.log$` |
| Any single character | `?` | `.` |
| Any sequence of characters | `*` | `.*` |
| One digit | `[[:digit:]]` | `[[:digit:]]` (inside a regex bracket class) |

In regex, `*` repeats the preceding token; in glob, `*` by itself stands for any character sequence. In regex, `.` usually means "any single character," whereas in glob it is a literal dot.

Example:

~~~bash
# Bash expands real pathnames in the working directory.
printf '%s\n' *.log

# grep takes a regex pattern and searches file contents.
grep -E '.*\.log$' index.txt

# find takes a glob-like pattern for each entry's basename.
find ./practice -type f -name '*.log' -print
~~~

Quoting `'*.log'` in `find` is needed so **Bash does not expand it early**; `find` itself still interprets it as a pattern. Likewise, quoting a regex for `grep` does not turn the regex into a literal string; use `grep -F` when searching for a fixed literal string.

## 14. Bash Contexts with Special Pattern Semantics

Seeing `*` does not automatically mean pathname expansion.

### 14.1. Patterns in `case`

~~~bash
filename='server.log'

case "$filename" in
    *.log) printf 'This is a log filename\n' ;;
    *)     printf 'Other filename\n' ;;
esac
~~~

`*.log` in `case` is a **string-matching pattern**; it is not expanded into a list of files in the working directory.

### 14.2. Right-Hand Side of `[[ == ]]`

~~~bash
filename='server.log'
pattern='*.log'

if [[ $filename == $pattern ]]; then
    printf 'Pattern matches\n'
fi

if [[ $filename == "$pattern" ]]; then
    printf 'Exact string matches\n'
fi
~~~

In Bash, the unquoted right-hand side of the first test performs **pattern matching**. The quoted right-hand side in the second test becomes a **literal string comparison** against `*.log`. Thus the rule "quote every wildcard" must be applied according to **syntactic context**.

### 14.3. Patterns in Conditionals Do Not Imply File Existence

`[[ ... ]]` and `case` match strings; they do not prove a file exists. Before opening, writing, deleting, or moving a file, verify the entry type and pathname scope separately.

## 15. PowerShell: Parameter Wildcards Differ from Bash Pathname Expansion

PowerShell supports wildcard matching, yet handling typically lives in the **cmdlet/provider** rather than having Bash expand every `*.log` path token before the program runs.

PowerShell example with the FileSystem provider:

~~~powershell
# Cmdlets supporting -Path can interpret * as a wildcard.
Get-ChildItem -Path '.\practice\*.log'

# -Filter lets the provider filter names.
Get-ChildItem -LiteralPath '.\practice' -File -Filter '*.log'
~~~

Even when `'.\practice\*.log'` is **single-quoted**, the `-Path` parameter of the cmdlet can still evaluate wildcards. Quoting in PowerShell only suppresses variable interpolation; it does not force `-Path` to treat the string as literal.

If a file is literally named `report[final].csv`:

~~~powershell
# Use -LiteralPath so [ ] in the name are not treated as a pattern.
Get-Item -LiteralPath '.\practice\report[final].csv'
~~~

`-LiteralPath` is not a globbing engine; it instructs supporting cmdlets to treat the input as a literal path. Not every cmdlet has identical parameters; check the cmdlet's syntax.

### 15.1. Filtering Objects After Listing

~~~powershell
Get-ChildItem -LiteralPath '.\practice' -File |
    Where-Object { $_.Extension -eq '.log' } |
    Select-Object FullName, Length
~~~

PowerShell pipelines pass **objects** between cmdlets rather than bare pathname strings as in Bash. Parameters like `-File` and filtering behavior depend on provider, PowerShell version, and OS.

For recursion, you can use `Get-ChildItem -LiteralPath $dir -File -Recurse`; symlink/junction traversal and permission handling must be checked separately rather than assumed identical to `globstar` or `find`.

### 15.2. Previewing Changes in PowerShell

With cmdlets supporting `-WhatIf`:

~~~powershell
# Simulates deletion only; does not delete data.
Get-ChildItem -LiteralPath '.\practice' -File -Filter '*.log' |
    Remove-Item -WhatIf
~~~

`-WhatIf` previews expected actions but **does not lock** the target set; files can change between preview and execution. For critical data, also verify real paths, permissions, and overwrite/delete policies.

## 16. Globbing Across zsh, POSIX `sh`, and Windows CMD

Shells share similar syntax while differing in behavior:

| Environment | Notable Behavior |
| --- | --- |
| POSIX `sh` | Basic globs `*`, `?`, bracket expressions; no standard `shopt`, Bash arrays, or `globstar` |
| Bash | Defaults to retaining unmatched patterns; offers `nullglob`, `failglob`, `dotglob`, `globstar` |
| zsh | Many configurations error on unmatched globs; has its own extended patterns |
| PowerShell | Wildcards generally handled by cmdlets/providers; `-Path` and `-LiteralPath` have distinct meanings |
| Windows CMD | Different wildcard and filename expansion rules from Bash; many programs handle wildcards themselves |

Do not copy a Bash snippet with `shopt -s nullglob` into a POSIX `sh` script expecting it to work. Likewise, a PowerShell string `'*.log'` is not equivalent to Bash quoting the same string in all contexts.

For cross-platform workflows, explicitly standardize the **shell and OS** supported, or move file traversal to library APIs such as Python's `pathlib`/`glob` or a suitable filesystem API. Even then, verify paths and permissions before mutating data.

## 17. Safe Previewing Before Copy/Move/Delete

Globbing is convenient, yet it can make a command act on **many more files than expected**. A safe workflow should include:

1. **Confirm working directory:** `pwd -P` or `Get-Location`. When using relative paths, know which directory they resolve from.
2. **Constrain scope:** use an explicit root directory; avoid expanding patterns in overly broad directories.
3. **Inspect the pathname list:** print matches to screen or controlled logs; check count and entry types.
4. **Check special names:** spaces, newlines, literal wildcards, hidden files, symlinks, and names starting with `-`.
5. **Check source and destination:** for copy/move, verify destination parent directory, overwrite policy, and permissions.
6. **Execute with safeguards:** use dry-run/simulation options or confirmation prompts where tools support them.
7. **Verify outcomes:** exit codes, remaining file counts, and data integrity if needed.

A **preview-only** Bash example:

~~~bash
(
    shopt -s nullglob

    directory='./practice'
    files=("$directory"/*.log)

    printf 'Would examine %s entries:\n' "${#files[@]}"

    for file in "${files[@]}"; do
        [[ -f "$file" ]] || continue
        printf '  %s\n' "$file"
    done

    printf 'Preview complete; no data changed\n'
)
~~~

Never turn a preview template into an automated `rm -rf` without strict scope verification and safeguards. On directory trees with symlinks or concurrent writers, previewing at one moment does not guarantee targets remain identical at execution time (**TOCTOU**).

### 17.1. Avoiding Filenames Starting with a Hyphen

Names like `-draft.log` can be mistaken for option flags by some programs if passed bare. When a pattern has a directory prefix such as `./practice/*.log`, expanded arguments start with `./practice/`, avoiding that issue; many CLIs also support `--` to end option parsing.

~~~bash
# Literal print example; does not delete:
printf '%s\n' './practice/-draft.log'

# Some tools support separating options with --.
ls -ld -- './practice/-draft.log'
~~~

Do not assume every program supports `--`. In scripts, always quote each array element's pathname when passing it to commands.

### 17.2. Large Globs and Argument Limits

If a glob matches hundreds of thousands of files, the shell can build an argument list too large for an external program, failing with an error like `Argument list too long` depending on OS and environment. In such cases, use `find ... -exec ... {} +` or streaming/NUL-delimited traversal instead of passing every filename at once.

Note: piping data does not preserve filenames safely if you use **newlines** as record delimiters. Unix-like filenames can contain newlines; choose NUL bytes or pathname-list APIs to avoid corruption.

## 18. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `*.log` printed verbatim | No match and Bash retained pattern by default, or pattern was quoted | Check actual files and glob/quote state |
| `ls` lists the whole directory instead of intended files | `nullglob` dropped the unmatched pattern, leaving `ls` with no pathnames | Capture into an array and check element count |
| `.hidden.log` does not appear | Leading dot not matched by default | Use a dot-prefixed pattern or controlled `dotglob` |
| Files in subdirectories do not appear | `*` does not match `/` | Use layered patterns, `globstar`, or `find` |
| `file?.txt` misses `file10.txt` | `?` matches only one character | Use a pattern matching the expected character count |
| `report[final].csv` handled wrongly | `[...]` acted as a bracket pattern | Quote literal names or use `-LiteralPath` in PowerShell |
| Names with spaces split into multiple arguments | Unquoted variable or parsed `ls` output | Use `"$directory"/*.log` and quoted arrays |
| File operation fails in another environment | Different CWD, host, shell, container, or permissions | Check `pwd`, user, shell, and execution context |
| `find -name *.log` behaves unexpectedly | Shell globbed before `find` received the pattern | Write `find ... -name '*.log'` |
| Bash script works but zsh/`sh` fails | Shell options and zero-match rules differ | Pin the target shell; avoid non-standard extensions |
| Previewed files still fail on action | Files/symlinks changed between steps | Account for TOCTOU and use atomic/transactional APIs when sensitive |

### 18.1. Quick Bash Diagnostics

~~~bash
# Check shell and working directory.
printf 'Bash version: %s\n' "$BASH_VERSION"
pwd -P

# Inspect key glob options.
shopt nullglob failglob dotglob globstar nocaseglob

# Preview expansion in the test directory.
printf '<%s>\n' ./practice/*.log
~~~

`shopt` can return a non-zero exit code when an option is off; in scripts with `set -e`, guard inspection calls inside conditionals or handle exit status deliberately. Do not toggle options interactively to "try things out" without knowing how they affect subsequent commands.

## 19. Self-Practice Exercises

### Exercise 1 — Predict Basic Globs

Suppose a directory holds `app.log`, `server.log`, `report1.csv`, `report2.csv`, and `notes.txt`. What do these patterns match?

~~~bash
printf '%s\n' *.log
printf '%s\n' report?.csv
printf '%s\n' 'report?.csv'
~~~

**Guidance:** the first selects the two log files; the second selects the two single-digit report files; the third prints literal `report?.csv`.

### Exercise 2 — Zero Matches

Suppose no `*.zip` files exist. Compare default Bash, `nullglob`, and `failglob` when running:

~~~bash
printf '<%s>\n' *.zip
~~~

**Guidance:** default Bash prints the pattern, `nullglob` drops the unmatched glob argument, and `failglob` fails with an expansion error before the command runs. Note that `printf` with a `%s` format and **zero data arguments** still prints one empty value, so use an **array and `${#array[@]}`** for accurate counting.

### Exercise 3 — Hidden Files

Why does `*.log` miss `.secret.log` in default Bash? Propose a read-only way to list it, and a way using `dotglob` in a subshell.

**Guidance:** dot-prefixed names require a pattern starting with a dot or an appropriate option.

### Exercise 4 — Preserving a Directory with Spaces

Variable `directory='./My Project/logs'`. Why is `"$directory"/*.log` preferable to `$directory/*.log`?

**Guidance:** quoting the variable preserves the directory name; leaving the asterisk unquoted still globs the filename portion.

### Exercise 5 — Patterns and `find`

Explain the difference between:

~~~bash
find ./practice -name *.log
find ./practice -name '*.log'
~~~

**Guidance:** in the first line, Bash can expand the pattern against the **current directory** before `find` runs; the second passes the pattern to `find` itself.

### Exercise 6 — Regex Is Not Glob

To match every line in `index.txt` ending with `.log`, why is `grep -E '*.log' index.txt` not a valid regex?

**Guidance:** regex requires `.*\.log$` to express any characters followed by a literal dot and `log` at end of line.

### Exercise 7 — Controlled Multi-File Processing

Write a Bash snippet that counts `.log` files in a directory whose name may contain spaces. The script must handle zero matches and neither write nor delete files.

**Reference answer:**

~~~bash
(
    shopt -s nullglob

    directory='./My Project/logs'
    files=("$directory"/*.log)

    printf 'Matched: %s\n' "${#files[@]}"
    printf '%s\n' "${files[@]}"
)
~~~

Note that the final `printf` when the array is empty can print a blank line; if nothing should be printed on zero matches, wrap it in `if (( ${#files[@]} > 0 )); then ... fi` or loop over the array with `for`.

### Exercise 8 — PowerShell `LiteralPath`

Suppose a file is named `report[final].csv`. Why might `Get-Item -Path 'report[final].csv'` fail to find it? Write the command with the proper parameter.

**Answer:** `Get-Item -LiteralPath 'report[final].csv'`.

### Exercise 9 — Filenames Containing Newlines

Why can capturing filenames via `for file in $(find ... )` fail? Propose a way to pass filenames without relying on spaces or newlines.

**Guidance:** use a Bash pathname array, `find -print0` paired with `read -d ''`, or `find -exec ... {} +`.

### Exercise 10 — Safety Scenario

A cleanup script runs `rm -rf "$root"/*`. Why is quoting `"$root"` **not enough** to guarantee you will not delete the wrong data?

**Guidance:** `*` still expands; `root` could point to the wrong directory, contain symlinks/mounts, or be overly broad; you must validate the real path, scope, target set, permissions, execution environment, and concurrent modifications. Do not run this delete command in the exercise.

## 20. Summary and Pre-Glob Checklist

| Question | What to Verify |
| --- | --- |
| Who expands the pattern? | Bash, `find`, `grep`, or a PowerShell cmdlet? |
| Is the pattern quoted? | Quoting keeps the argument literal unless the receiving tool parses patterns itself |
| What happens if no files match? | Default Bash, `nullglob`, or `failglob`? |
| Are there hidden files? | Dotfiles may be skipped by default globs |
| Must the pattern be recursive? | `*` does not cross `/`; need `globstar` or `find` |
| Are there spaces/newlines in names? | Quoted arrays, NUL streams, or pathname APIs rather than text splitting |
| Could directories/symlinks be matched unintentionally? | Globs match entry names without verifying entry type or target |
| Are there resource limits? | Globbing massive file sets can exceed argument limits |
| About to modify or delete? | Preview the list, check root/permissions, confirm, and handle errors |

**Core principle:** globbing is the process of **replacing a pattern with actual pathnames** before a command processes them, according to the shell's rules. Bash uses `*`, `?`, and `[...]` to select names, yet quoting, hidden files, zero-match handling, directory depth, and shell options all shape the final argument list. When automating with Bash or PowerShell, always verify **which layer interprets wildcards** and **preview real targets** before any data-mutating operation.

# Finding Files by Criteria While Preserving Filenames

When administering systems or processing data in the terminal, we often need to find files matching specific criteria: names ending in `.log`, residing in a specific directory, modified recently, exceeding a size threshold, or excluding cache directories. **Finding the right files** is only half the problem. The other half is **preserving the exact name and boundary of every pathname** when passing results to the next command.

A filename can contain spaces, tabs, quotes, dollar signs, asterisks, leading hyphens, or even newline characters on Unix-like systems. Seemingly simple patterns like `for f in $(find ...)` or splitting `ls` output by line can turn **one filename into multiple parts**, assemble wrong paths, or cause modify/delete operations to act on the wrong targets.

This lesson belongs to the **Data Processing** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to combine file searching, quoting, expansion, shell variables, pipelines, I/O streams, and exit codes, and to contrast Bash with PowerShell to build automation workflows that are **safe and verifiable**.

**After this lesson, you can:**

- Find files by name, type, path, size, modification time, and compound conditions.
- Explain why **one file per line** output is not a reliable pathname-passing interface.
- Use `find ... -print0` with Bash `read -r -d ''` or `find ... -exec ... {} +` to preserve boundaries.
- Keep paths intact across loops, arrays, pipes, and external program invocations.
- Use PowerShell `Get-ChildItem -LiteralPath`, `Where-Object`, and `FileInfo` objects instead of text parsing.
- Handle zero-match outcomes, permission errors, symbolic links, and files changing during traversal.
- Preview the target set and verify exit codes before any operation that risks modifying data.

## 1. Filenames Are Not Single Lines of Text

Consider an illustrative directory tree:

~~~text
workspace/
├── app.log
├── server error.log
├── report[final].log
├── -draft.log
├── .hidden.log
├── old.txt
├── two<LF>lines.log
└── archive/
    └── archived.log
~~~

The `<LF>` notation in the example represents **a literal newline character inside the filename**, not the characters `<` and `>`. This is possible on Unix-like systems. On Windows through standard Win32 file-naming APIs, control characters such as newlines are restricted; never assume both platforms share the same set of valid names.

A Unix-like filename is a pathname component containing neither a NUL byte nor `/`. Spaces, tabs, newlines, quotes, and shell-syntax-like characters can still be **normal name data**.

Bash example:

~~~bash
file='./workspace/server error.log'

# One pathname, not two arguments:
printf 'Filename: <%s>\n' "$file"
~~~

Quoting preserves a single argument boundary. Yet when `$file` is printed to the screen, if the value contains a newline, the output looks like multiple lines. Thus **representation for humans** and **representation for machine data transfer** must be chosen separately.

## 2. Fundamental Mistake: Parsing Name Lists by Whitespace/Newlines

Three error-prone patterns:

~~~bash
# DO NOT USE for arbitrary pathnames:
# for file in $(find ./workspace -type f); do
#     process "$file"
# done

# files=$(ls ./workspace)
# for file in $files; do
#     process "$file"
# done

# find ./workspace -type f | while read file; do
#     process "$file"
# done
~~~

Why are they wrong?

1. `$(find ...)` produces **one output string**, not an array of pathnames. Command substitution strips trailing newlines, and unquoted expansion performs word splitting by `IFS`.
2. `ls` is primarily for **human display**. Escaping, quoting, or line wrapping depends on tool/output conditions; its text output should not be used as a pathname exchange format.
3. `while read file` by default treats **newline as the record terminator**, splitting filenames containing newlines into multiple records. Omitting `-r` can also interpret backslashes unintentionally.
4. In `for file in $files`, spaces/tabs in names trigger word splitting; afterwards, **pathname expansion** may also expand `*`, `?`, and `[...]`.
5. When a script prepares to call `mv`, `cp`, `rm`, or a custom program, boundary bugs escalate from “ugly display” to **operating on the wrong file**.

Rule of thumb: **Do not convert a pathname list into line-delimited text and then try to reconstruct boundaries**, unless the data source has an explicit contract guaranteeing newlines cannot appear in names.

## 3. Distinguishing Search Criteria from Result Output Format

There are two separate questions:

- **Filter criteria:** which files are selected?
- **Result format/channel:** how are selected paths safely passed to the next step?

Example:

~~~bash
find ./workspace -type f -name '*.log' -print
~~~

In this command:

- `./workspace` is the starting point of the search.
- `-type f` selects only entries considered regular files per `find`'s link policy.
- `-name '*.log'` matches the pattern against the final pathname component.
- `-print` emits pathnames as **newline-terminated text**.

This command is very useful for **quick visual inspection**, yet `-print` output is unsafe to feed into a line-splitting parser if filenames can contain newlines.

Instead:

~~~bash
find ./workspace -type f -name '*.log' -print0
~~~

`-print0` terminates **each pathname with a NUL byte**. On systems supporting `find -print0` (common in GNU/BSD find), this format lets a receiver preserve boundaries even when names contain newlines.

Another option is **not serializing the list as text at all**, letting `find` pass pathnames directly as separate arguments via `-exec`.

## 4. Syntax for Finding by Name and Object Type with `find`

Basic syntax:

~~~text
find START_PATH [CONDITIONS] [ACTIONS]
~~~

**Read-only** examples:

~~~bash
# Regular files ending in .log.
find ./workspace -type f -name '*.log' -print

# Regular files ending in .csv or .txt.
find ./workspace -type f \( -name '*.csv' -o -name '*.txt' \) -print

# Directories, not regular files.
find ./workspace -type d -print

# Files whose names start with report.
find ./workspace -type f -name 'report*' -print
~~~

`\( ... \)` groups expressions to combine conditions; `\` protects parentheses from Bash syntax. `-o` is OR. Tests are evaluated according to `find`'s logic and precedence, so **group explicitly** when combining multiple conditions.

### 4.1. Why Must `'*.log'` Be Quoted?

~~~bash
# Recommended: shell preserves pattern and find applies it per entry.
find ./workspace -name '*.log' -print

# Not recommended: Bash may expand *.log in the working directory
# before find executes the search.
# find ./workspace -name *.log -print
~~~

This is the difference between **Bash globbing** and **pattern matching performed by `find`**. If the working directory contains multiple files matching `*.log`, the unquoted version can pass the wrong number of arguments to `find`.

### 4.2. `-name`, `-iname`, and `-path`

- `-name 'server*.log'` matches the **final component name** (basename) against a pattern.
- `-path '*/archive/*'` matches the **full path** under `find`'s pattern rules; `*` in `-path` can match across `/` depending on implementation, unlike normal shell pathname globbing.
- `-iname '*.LOG'` performs case-insensitive matching on implementations that support it, such as GNU/BSD; do not treat it as a mandatory POSIX feature.

Examples:

~~~bash
find ./workspace -type f -name 'app*.log' -print
find ./workspace -type f -iname '*.log' -print
find ./workspace -type f -path '*/archive/*' -print
~~~

**Beware root paths containing literal `*` or `[`:** if you concatenate user-supplied paths into a `-path` pattern, characters from the real name can be interpreted by `find` as wildcard syntax. When exact file matching is needed, use pathname APIs or appropriate literal checks rather than dynamically building patterns from untrusted input.

## 5. Filtering by Modification Time and Size

Examples with `find` in environments supporting the respective options:

~~~bash
# Files modified recently per find's -mtime logic.
find ./workspace -type f -mtime -1 -print

# Files larger than 10 M units in find.
find ./workspace -type f -size +10M -print

# Combined: logs modified recently and large enough.
find ./workspace -type f -name '*.log' -mtime -1 -size +1M -print
~~~

**Details to understand before using as an exact contract:**

- `find`'s `-mtime` typically counts in **24-hour** intervals, rounding to whole days per implementation rules. `-mtime -1` generally selects items modified less than one day unit ago, but should not be confused with arbitrary timestamp comparisons without understanding the rounding rules.
- For `-size`, suffixes like `M` usually count in `MiB` blocks in GNU find with block rounding; `-size +10M` is not a simple byte comparison against 10,000,000. When exact byte thresholds are required, use supported byte-unit checks or `stat` APIs.
- `-mmin` or `-maxdepth` are helpful but not supported by every minimal POSIX `find`. For broad portability, verify the target tools and adjust accordingly.
- While a file is actively being written, its timestamp/size can **change between scan time and processing time**.

For security logs or deleting old files, specify explicitly “older than how long, in which timezone, to what precision”, and test that condition before using it in data-modifying operations.

## 6. Combining AND, OR, and Pruning Directories

Under standard `find` rules, placing tests consecutively implies AND:

~~~bash
find ./workspace -type f -name '*.log' -size +1M -print
~~~

Selects only entries matching **all three** conditions: file type, name, and size. When using OR, group the branches:

~~~bash
find ./workspace -type f \
    \( -name '*.log' -o -name '*.txt' \) \
    -print
~~~

Do not write ungrouped ORs assuming other conditions apply to both branches: `find` associativity and precedence can yield unexpected results.

### 6.1. Using `-prune` to Skip Directories Without Traversing Them

Suppose you need to find `*.log` while **not descending into `.git` directories**:

~~~bash
find ./workspace \
    -type d -name '.git' -prune -o \
    -type f -name '*.log' -print
~~~

Explanation:

1. If an entry is a directory named `.git`, `-prune` instructs `find` not to descend into it.
2. `-o` separates the “skip directory” branch from the “select file” branch.
3. The right branch prints only regular files ending in `.log`.

Unlike filtering output **after traversal**, `-prune` can significantly reduce I/O cost and avoid visiting unneeded directory trees. However, when combined with `-depth` or symlink policies, pruning effectiveness must be verified; `-depth` can prevent `-prune` from excluding subtrees as intended.

Do not use a trailing `grep -v '.git'` after `find` as a substitute for skipping `.git`: that is only text filtering, can mistakenly filter names, and still wastes time traversing the directory tree.

## 7. Creating a Safe Practice Dataset

To observe how globs and `find` behave, create a **new directory separate from real data**. This example is for **Bash on Linux/macOS/WSL** with standard utilities:

~~~bash
lab=$(mktemp -d) || exit 1
printf 'Practice directory: <%s>\n' "$lab"

mkdir -p "$lab/archive" "$lab/.git/objects"

touch "$lab/app.log"
touch "$lab/server error.log"
touch "$lab/report[final].log"
touch "$lab/-draft.log"
touch "$lab/.hidden.log"
touch "$lab/old.txt"
touch "$lab/archive/archived.log"
touch "$lab/.git/objects/internal.log"

# Filename containing a real newline (only on platforms that allow it).
touch "$lab"/$'two\nlines.log'
~~~

These operations **create test data** in a path generated by `mktemp`, leaving work files untouched. Never automatically run delete commands without verifying directory ownership and actual contents.

Now test filtering:

~~~bash
# Display only, without processing files.
find "$lab" -type f -name '*.log' -print

# Skip .git directories.
find "$lab" -type d -name '.git' -prune -o \
    -type f -name '*.log' -print
~~~

Observe names like `server error.log` or `two<LF>lines.log`: **the search criteria may be right**, yet `-print` output cannot be parsed back merely by treating each line as a pathname.

One more note: `find -name '*.log'` applies the pattern to the basename and thus matches the hidden file `.hidden.log`, even though Bash's default `*.log` glob skips dotfiles. **Bash globbing and `find -name` have distinct rules**.

## 8. Using `-print0`: Each Filename Terminated by NUL

When processing in Bash, `find ... -print0` is one of the simplest and most reliable ways to feed filenames into a loop:

~~~bash
find "$lab" -type f -name '*.log' -print0
~~~

The output consists of bytes resembling:

~~~text
/path/app.log<NUL>/path/server error.log<NUL>/path/two<LF>lines.log<NUL>
~~~

Here `<NUL>` and `<LF>` are illustrative notations, not literal text. **The NUL byte marks the end of one pathname**, while LF inside a name remains ordinary data.

Why does NUL make sense?

- On Unix-like systems, ordinary filenames cannot contain a NUL byte.
- Filenames can still contain whitespace, quotes, wildcards, newlines, and even non-UTF-8 byte sequences.
- No other “newline-like” character is guaranteed absent from filenames.
- The consuming tool must explicitly support the **NUL delimiter**; you cannot use default `while read` and hope it guesses right.

`-print0` is provided by many GNU/BSD tools, though you should not assume every minimal `find` implementation supports it. When wide POSIX portability is required, `-exec` is a strong option to consider.

### 8.1. Bash: `read -r -d ''` to Receive Each Name Intact

~~~bash
while IFS= read -r -d '' path; do
    # Each iteration receives exactly one pathname, even with newlines.
    printf 'Selected: %q\n' "$path"
done < <(find "$lab" -type f -name '*.log' -print0)
~~~

Breakdown:

1. `-print0` produces NUL-delimited data.
2. Bash's `read -d ''` uses the NUL byte as the record terminator.
3. `-r` prevents `read` from interpreting backslashes in pathnames.
4. `IFS=` avoids stripping leading/trailing whitespace per `read` rules.
5. `"$path"` preserves each value as **a single argument**.
6. `printf '%q'` outputs a shell-escaped representation for visual inspection, even when names contain newlines.
7. `< <(...)` is Bash **process substitution**, not POSIX `sh` syntax.

When passing real filenames onward, pass `"$path"` directly to the target program rather than re-parsing `%q` output. `%q` is for **inspection**, not a universal filename storage format across languages.

### 8.2. Why Not Pipe Directly Without Thinking?

The syntax below also normally preserves filenames:

~~~bash
find "$lab" -type f -name '*.log' -print0 |
    while IFS= read -r -d '' path; do
        printf '%q\n' "$path"
    done
~~~

However, in standard Bash, a `while` loop on the right-hand side of a pipeline can run inside a **subshell**. A counter updated there may **not persist in the parent shell** after the pipeline:

~~~bash
count=0

find "$lab" -type f -print0 |
    while IFS= read -r -d '' path; do
        count=$((count + 1))
    done

# Do not assume count was incremented here.
printf 'Count in caller: %s\n' "$count"
~~~

Use **process substitution** like `done < <(find ...)` if the loop must run in the current shell, or use arrays/temp files depending on requirements. Bash has the `lastpipe` option that alters some behaviors, but scripts should not rely on it generally.

**More importantly:** with both pipelines and process substitution, consider how to capture **the exit status of `find` itself**. Permission errors or directories deleted mid-traversal can leave results **incomplete**; see the next section.

## 9. Checking `find` Errors Before Trusting the List

Suppose `find` hits `Permission denied` or a disappearing subtree mid-scan. It may have already emitted several pathnames before exiting non-zero. If a script only counts pathnames read, it could misinterpret **“found three files”** as **“scanned completely and only three files exist”**.

With process substitution:

~~~bash
while IFS= read -r -d '' path; do
    printf 'File: %q\n' "$path"
done < <(find "$lab" -type f -print0)
~~~

the exit code of the `while` loop **does not reliably reflect the exit code of `find` inside process substitution**. If a complete, verifiable scan is required, separate searching and consuming via a temporary file with appropriate permissions:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# != 1 )); then
    printf 'Usage: %s ROOT_DIRECTORY\n' "$0" >&2
    exit 2
fi

root=$1

if [[ ! -d "$root" ]]; then
    printf 'Not a directory: <%s>\n' "$root" >&2
    exit 2
fi

# Newly created temp file; contains only NUL-delimited pathnames.
results_file=$(mktemp) || exit 1

# Clean up only this script's temp file.
trap 'rm -f -- "$results_file"' EXIT

# Treat the list as valid only if find completed successfully.
if ! find "$root" -type f -name '*.log' -print0 > "$results_file"; then
    printf 'File search failed; results may be incomplete\n' >&2
    exit 1
fi

count=0
while IFS= read -r -d '' path; do
    printf 'Matched: %q\n' "$path"
    count=$((count + 1))
done < "$results_file"

printf 'Total matched: %d\n' "$count"
~~~

This example is for Bash on systems with `mktemp`, `find -print0`, and `rm` supporting `--`. It **does not modify found files**, only creates and cleans up a temporary file; in real workflows, also protect temp directory permissions and avoid leaking sensitive pathnames in logs. The script validates argument count before reading `$1`, allowing clear error reporting even with `set -u` enabled.

Key takeaway: **no matches** (0 pathnames, `find` exit code 0) is different from **incomplete search** (error, output may be missing entries).

## 10. `find -exec`: Avoiding Serializing Pathnames to Strings and Re-Parsing

If the downstream tool accepts pathnames via arguments, `find` can pass them directly:

~~~bash
# Only reads metadata of matched .log files.
find "$lab" -type f -name '*.log' \
    -exec ls -ld -- {} +
~~~

Meaning:

- `{}` is replaced by `find` with the actual pathname.
- `+` batches multiple pathnames into **argument groups** respecting system limits.
- Each pathname is passed as **a separate argument**, never split on spaces or newlines.
- `--` stops `ls` from treating a leading `-` in a path as an option, for tools supporting this convention.
- `find` may invoke the program one or more times depending on result count.

This is a **read operation**; do not use `rm` or `mv` in examples before a list-approval step exists.

### 10.1. Difference Between Semicolon and Plus Sign

~~~bash
# One ls invocation per pathname (can be resource-intensive).
find "$lab" -type f -name '*.log' -exec ls -ld -- {} \;

# Batch multiple pathnames per invocation (usually more efficient).
find "$lab" -type f -name '*.log' -exec ls -ld -- {} +
~~~

- `-exec ... {} \;` normally invokes the command **once per entry**.
- `-exec ... {} +` groups entries into one or more invocations, reducing process overhead.
- The two modes **differ in how `find`'s exit status and expression evaluation are determined**; do not treat them as identical when building result-checking logic.
- If no pathnames match, `-exec ... {} +` normally does not invoke the command at all. This differs from some `xargs` behaviors on empty stdin.

For operations needing per-file fine-grained control, `-exec ... {} \;` can be used, though overhead may be large for many files. Prefer `{} +` when the target tool accepts multiple pathnames per call.

### 10.2. When Shell Logic Is Needed, Use Fixed Code and Positional Args

Example printing the list for inspection:

~~~bash
find "$lab" -type f -name '*.log' -exec sh -c '
    for path do
        printf "Matched: <%s>\n" "$path"
    done
' sh {} +
~~~

`sh -c` is invoked with a **fixed script string**, while pathnames are passed as positional arguments to the child shell. The `sh` token after the code string becomes `$0` of the child shell; pathnames go into `"$@"`. This is far safer than **interpolating filenames into a shell command string to be re-executed**.

Dangerous pattern to avoid:

~~~bash
# DO NOT DO THIS: pathname data is injected into shell code.
# for file in $(find "$lab" -type f); do
#     eval "process $file"
# done
~~~

Quoting preserves boundaries, but does not replace file-handling policy checks. If the target command interprets a pathname as an option or URL itself, mechanisms constraining the target tool's behavior are still needed.

## 11. `find` and `xargs -0`: When Building an Argument List

Another approach is piping `find -print0` into `xargs -0`:

~~~bash
# Read-only; illustrates passing pathnames via NUL.
find "$lab" -type f -name '*.log' -print0 |
    xargs -0 -n 1 ls -ld --
~~~

`-0` instructs `xargs` to read NUL-terminated items. `-n 1` limits each `ls` call to one pathname; usually unnecessary when batching files, though helpful for observing examples clearly.

**Portability and error warnings:**

- `-0` is common in GNU/BSD `xargs`, though not present in minimal POSIX everywhere.
- On empty input, some `xargs` implementations may still invoke the command once with **no pathnames**, causing unexpected behavior. GNU `xargs -r` prevents this, though it is not universally portable.
- In multi-stage pipelines, check the exit codes of **both the search producer and the consuming program**. Bash `set -o pipefail` helps catch multi-stage failures; POSIX `sh` is not guaranteed to have `pipefail`.
- If the goal is simply running a command over found pathnames, `find ... -exec ... {} +` is often simpler and less error-prone.

Do not use default `xargs` (which splits on whitespace with its own quoting rules) for arbitrary pathnames from `find -print`.

## 12. Filenames Starting with Hyphens, Asterisks, or Brackets

Bash and many tools have **two separate parsing layers**: the shell expands wildcards and the command parses options.

### 12.1. Names Starting with a Hyphen

Example file named `-draft.log`:

~~~bash
file="$lab/-draft.log"

# Use a directory-prefixed path and quote it.
ls -ld -- "$file"
~~~

`"$file"` keeps the pathname as a single argument; `--` stops `ls` from interpreting it as an option. If a tool does not support `--`, follow its CLI documentation or use an absolute/prefixed path as appropriate.

### 12.2. Names with Glob-Like Characters

~~~bash
file="$lab/report[final].log"

# Quote so the literal name does not become a Bash bracket pattern.
if [[ -f "$file" ]]; then
    printf 'Found literal filename: %q\n' "$file"
fi
~~~

`find -name` has its own pattern semantics. If you need to select an **exact name containing brackets**, rather than stuffing it into a pattern, retrieve literal pathnames via filesystem APIs or use a function checking each entry's exact basename.

### 12.3. Quotes, Backslashes, and Dollar Signs

These characters are ordinary data when inside a properly quoted variable:

~~~bash
file="$lab/server error.log"
printf 'Selected: %q\n' "$file"

# Shell does not re-expand $ or quotes inside the value.
name='$HOME "report" *.log'
printf 'Literal value: %s\n' "$name"
~~~

Do not use `eval` or `bash -c "command $file"` to assemble commands from a pathname. That causes data to be **re-interpreted as shell syntax**, creating bugs or injection risks.

## 13. Bash Arrays: Holding Names Individually for Batch Processing

When the file count is **moderate** and you have a NUL list, you can collect them into a Bash array:

~~~bash
files=()

while IFS= read -r -d '' file; do
    files+=("$file")
done < <(find "$lab" -type f -name '*.log' -print0)

printf 'Number of files: %s\n' "${#files[@]}"

for file in "${files[@]}"; do
    printf 'File: %q\n' "$file"
done
~~~

Each array element holds **exactly one pathname**, even with whitespace or newlines. `"${files[@]}"` passes each element as **a separate argument**:

~~~bash
# Print metadata only, assuming ls supports --.
if (( ${#files[@]} > 0 )); then
    ls -ld -- "${files[@]}"
fi
~~~

Checking element count prevents accidentally calling `ls` with **no pathnames** when there are no matches. An empty array differs from an array containing one empty string; an empty pathname itself is not a valid filename in typical filesystem API calls.

**Important limitation:** if hundreds of thousands of files are found, an array can consume large amounts of memory and a command receiving the whole array can exceed argv size limits. In that case, use `find -exec ... {} +`, streaming, or directory-traversal APIs instead of passing the entire list in one call.

## 14. Zero Matches Is Not the Same as a Search Error

Consider three states:

| Condition | Meaning | Appropriate response |
| --- | --- | --- |
| Matching files found, search succeeded | List contains at least one pathname | Process selected list |
| No matching files, search succeeded | List is empty | Report “0 matches” or proceed per business logic |
| Search failed/incomplete | Results may be missing entries | Report error; do not treat as complete list |

Example:

~~~bash
# Display only; find returns its exit status to the shell.
find "$lab" -type f -name '*.not-existing' -print

status=$?
printf 'find exit status: %s\n' "$status"
~~~

Having no matches is normally not an error for `find`. If a program must distinguish “0 found” from “permission denied”, **check the exit code**, not just whether stdout is empty.

Filesystem traversal can fail due to permissions, broken pathnames, deleted directories, or I/O errors. Redirecting `2>/dev/null` to hide all errors and treating output as complete is dangerous in workflows requiring completeness.

## 15. Symbolic Links, Permissions, and Files Changing During Traversal

A matching name does not guarantee the target is readable, still exists, or remains unchanged during processing.

### 15.1. `-type f` and Symbolic Links

Under the default policy of many Unix-like `find` implementations, traversal **does not follow symbolic links automatically**; `-type f` does not select a symlink merely because its target is a regular file.

~~~bash
# Select regular files under current link policy.
find "$lab" -type f -name '*.log' -print

# Find symbolic links.
find "$lab" -type l -print
~~~

The `-L` option of `find` alters both what `-type` evaluates and symlink-directory traversal behavior. Do not enable link following without checking for escapes outside the root tree, loops, or permissions. Some implementations also support `-xdev` to avoid crossing filesystems/mount points; verify for your target tool and platform.

### 15.2. Checking Before Acting

~~~bash
while IFS= read -r -d '' path; do
    if [[ -f "$path" && ! -L "$path" ]]; then
        printf 'Regular non-symlink: %q\n' "$path"
    fi
done < <(find "$lab" -type f -name '*.log' -print0)
~~~

`-f` and `-L` test state **at a single point in time**. Afterwards, the file may be modified, moved, or replaced with a symlink (**TOCTOU**, *time of check to time of use*). For sensitive operations, use handle/file-descriptor APIs or appropriate filesystem policies; a single `[[ -f ]]` check is not an absolute safety guarantee.

### 15.3. Do Not Equate Permission Errors with “No Results”

If `find` encounters `Permission denied` in a subtree, previously emitted results may only be a **subset**. When a complete list is required, check errors and exit codes. Do not simply discard stderr and report 0 results.

## 16. PowerShell: `Get-ChildItem` Returns `FileInfo` Objects

PowerShell features an **object-oriented** pipeline. On the FileSystem provider, `Get-ChildItem` returns objects such as `FileInfo` and `DirectoryInfo`, containing properties like `FullName`, `Name`, `Length`, `LastWriteTimeUtc`, and `Attributes`.

Example:

~~~powershell
$root = './workspace'

Get-ChildItem -LiteralPath $root -File |
    Select-Object Name, FullName, Length
~~~

`-LiteralPath` treats the **root path as literal data**, without interpreting `[ ]`, `*`, or `?` inside the root path itself as wildcards. This differs from `-Path`.

Recursive search:

~~~powershell
Get-ChildItem -LiteralPath $root -Recurse -File |
    Select-Object FullName, Length, LastWriteTimeUtc
~~~

Each `FileInfo` object is **a distinct item** on the pipeline, even if `FullName` contains spaces or (on supporting systems) newlines. There is no need to construct a line-delimited filename string to filter.

### 16.1. `-Filter` Selects Patterns, `-LiteralPath` Preserves the Root

~~~powershell
Get-ChildItem -LiteralPath $root -Recurse -File -Filter '*.log' |
    ForEach-Object {
        "Selected: $($_.FullName)"
    }
~~~

Here:

- `-LiteralPath $root` preserves the starting directory pathname.
- `-Filter '*.log'` is interpreted by the FileSystem provider as a **name filter pattern**.
- `ForEach-Object` processes one `FileInfo` per iteration.

Do not assume single quotes around `'*.log'` make `-Filter` a literal search. PowerShell quoting and cmdlet/provider wildcard matching are **two separate layers**.

### 16.2. Hidden Files

PowerShell has `-Force` when hidden items must be included per FileSystem provider rules:

~~~powershell
Get-ChildItem -LiteralPath $root -Recurse -File -Force |
    Where-Object { $_.Name -like '*.log' } |
    Select-Object FullName
~~~

`-Force` does not bypass filesystem permissions. Hidden files on Windows may use Hidden/System attributes; on Unix-like systems, dot-prefixed names are also treated as hidden. Verify actual behavior on the target OS.

## 17. PowerShell Filtering by Properties Without Text Parsing

Because each file is represented as an object, PowerShell can filter with `Where-Object`.

### 17.1. By Size

~~~powershell
$root = './workspace'

Get-ChildItem -LiteralPath $root -Recurse -File |
    Where-Object { $_.Length -gt 10MB } |
    Select-Object FullName, Length
~~~

The `10MB` suffix in PowerShell equals `10 * 1024 * 1024` bytes in normal arithmetic. `Length` is the file size from metadata returned by the FileSystem provider.

### 17.2. By Modification Time

~~~powershell
$cutoffUtc = [DateTime]::UtcNow.AddDays(-7)

Get-ChildItem -LiteralPath $root -Recurse -File |
    Where-Object { $_.LastWriteTimeUtc -ge $cutoffUtc } |
    Select-Object FullName, LastWriteTimeUtc
~~~

Use UTC for both the threshold and property to avoid timezone mixing. Timestamps have filesystem-dependent precision limits and can change during scanning.

### 17.3. Combining Name, Size, and Time

~~~powershell
$cutoffUtc = [DateTime]::UtcNow.AddHours(-24)

Get-ChildItem -LiteralPath $root -Recurse -File -Force |
    Where-Object {
        $_.Name -like '*.log' -and
        $_.Length -gt 1MB -and
        $_.LastWriteTimeUtc -ge $cutoffUtc
    } |
    Select-Object FullName, Length, LastWriteTimeUtc
~~~

This selects `.log` files larger than 1 MiB modified in the last 24 hours, including hidden files via `-Force`. Default `-like` is typically **case-insensitive** in PowerShell; use `-clike` or another check if exact case sensitivity is required.

### 17.4. Filenames Containing Literal Square Brackets

~~~powershell
# If the real file is named report[final].log:
Get-Item -LiteralPath './workspace/report[final].log'
~~~

`Get-Item -Path './workspace/report[final].log'` can treat `[final]` as a wildcard pattern, even though the string is single-quoted. Choose `-LiteralPath` whenever the filename is already known verbatim.

## 18. PowerShell: Preserving Objects Across the Pipeline

A safe per-object processing pattern:

~~~powershell
Get-ChildItem -LiteralPath './workspace' -File -Recurse |
    Where-Object { $_.Extension -eq '.log' } |
    ForEach-Object {
        $file = $_
        Write-Output "Selected: $($file.FullName)"
    }
~~~

Inside the loop, `$file` is a `FileInfo`. `Write-Output` here is **for display only**; it is not meant to be split back into a list of filenames.

Do not convert to `Out-String` and parse back:

~~~powershell
# DO NOT DO THIS:
# $text = Get-ChildItem -LiteralPath './workspace' | Out-String
# $text -split "\n" | ForEach-Object { ... }
~~~

`Out-String` also adds columns, headers, indentation, and newlines for screen formatting. The result is not a stable structured pathname interface.

### 18.1. Invoking Native Programs per Object

~~~powershell
Get-ChildItem -LiteralPath './workspace' -File -Recurse |
    ForEach-Object {
        $fullPath = $_.FullName

        # Preview only; no data-processing tool is called yet.
        Write-Output "Would process: $fullPath"

        # Example invocation if a real native CLI exists:
        # & my-native-tool -- $fullPath
    }
~~~

Use `&` to invoke a command with `$fullPath` as an argument value, instead of concatenating strings and calling `Invoke-Expression`. Not every CLI supports `--` to stop option parsing; verify against the target program's docs.

With **native executables** on Windows, rules for passing quotes/empty strings also depend on PowerShell version and native argument-passing mode. For pathnames requiring exact preservation, test directly with the receiving process. Pipelines between PowerShell cmdlets are object-based; piping to native commands may serialize to text per the native program's interface.

## 19. PowerShell: Search Errors Are Not Zero Matches

When a complete scan is required, use proactive error handling:

~~~powershell
$root = './workspace'

try {
    $files = @(
        Get-ChildItem -LiteralPath $root -Recurse -File -Force `
            -ErrorAction Stop
    )

    Write-Output "Files found: $($files.Count)"
}
catch {
    throw "Search incomplete: $($_.Exception.Message)"
}
~~~

`-ErrorAction Stop` turns relevant non-terminating cmdlet errors into conditions `catch` can intercept. `@(...)` collects results into an array, suitable for **moderate** file counts; for massive sets, stream instead to avoid RAM overhead.

Searching only log files:

~~~powershell
try {
    $logFiles = @(
        Get-ChildItem -LiteralPath $root -Recurse -File -Filter '*.log' `
            -ErrorAction Stop
    )
    "Log files found: $($logFiles.Count)"
}
catch {
    throw "Cannot complete log search: $($_.Exception.Message)"
}
~~~

Do not set `-ErrorAction SilentlyContinue` and report 0 files when part of the directory tree was inaccessible. That is a search error, not necessarily “no files exist”.

### 19.1. Traversing Symlinks/Junctions in PowerShell

`Get-ChildItem -Recurse` and symbolic link/junction traversal follow specific rules depending on PowerShell version, FileSystem provider, and OS. Newer versions provide `-FollowSymlink` on the FileSystem provider, whereas legacy Windows PowerShell lacks the same feature.

If the requirement is not to access outside the root directory, test traversal policy on a tree with real symlinks/junctions. Filtering `FullName` **only after traversal** does not prove the process avoided entering unintended subtrees.

## 20. Choosing the Right Method for the Goal

| Problem | Usually appropriate approach | What to preserve |
| --- | --- | --- |
| Find `.log` files by criteria on Unix-like | `find` | Pattern quoted so `find` evaluates it |
| Pass files to a native command | `find -exec ... {} +` | Do not parse line-based lists |
| Process each file in Bash | `find -print0` + `read -r -d ''` | NUL separates pathnames |
| Collect moderate list in Bash | Array `files=(...)` | Quote `"${files[@]}"` when passing |
| Filter size/time in PowerShell | `Get-ChildItem` + `Where-Object` | Keep `FileInfo` across pipeline |
| Root with literal wildcards in PowerShell | `-LiteralPath` | Do not let `-Path` misinterpret root |
| Find huge file counts or need complex metadata | Filesystem/streaming APIs | Avoid loading all pathnames into memory |
| Sensitive files, no symlinks, or privileged ops | Handles/FDs and strict filesystem policies | Reduce TOCTOU, privilege, and traversal risks |

Choosing the right tool is only the first step. Before acting on found objects, still verify scope, permissions, whether data changed, and search completion status.

## 21. Safe Preview Workflow Before Data-Modifying Operations

Finding files by criteria is often the first step in larger tasks like moving logs, backing up configs, cleaning old builds, or classifying documents. For these tasks, an effective workflow separates:

1. **Specify root clearly:** use a quoted pathname, verify it exists and points to the intended directory.
2. **Define filter criteria:** name, type, timestamp, size, excluded subtrees; do not mix criteria with output formatting.
3. **Control symlinks and mount points:** know whether commands cross links or external storage boundaries.
4. **Run read-only and check exit code:** zero matches differs from permission or I/O errors.
5. **Preserve pathname boundaries:** use NUL, object pipelines, or direct argument lists; never convert to newline text and split.
6. **Preview the result set:** count entries, inspect unusual patterns, hidden files, and names starting with hyphens.
7. **Re-verify before modifying data:** files can change between scan and action; consider TOCTOU mitigations.
8. **Apply controlled operations:** avoid silent overwriting; use dry-run or confirmation prompts when supported.
9. **Check final outcomes:** inspect exit codes, stderr, file counts, and data integrity.

Read-only preview example in Bash:

~~~bash
root='./workspace'

if [[ ! -d "$root" ]]; then
    printf 'Directory does not exist: %s\n' "$root" >&2
    exit 2
fi

while IFS= read -r -d '' file; do
    printf 'Would inspect: %q\n' "$file"
done < <(find "$root" -type f -name '*.log' -print0)
~~~

This snippet works well for **quick previewing**, yet due to process substitution, `find`'s error code does not automatically propagate into the `while` loop's exit status. If verifying a complete scan is mandatory, write to a temp file and check the exit code as in section 9, or use `-exec` where appropriate.

PowerShell preview example:

~~~powershell
$root = './workspace'

Get-ChildItem -LiteralPath $root -Recurse -File -Filter '*.log' `
    -ErrorAction Stop |
    Select-Object FullName, Length, LastWriteTimeUtc
~~~

Objects still pass through the pipeline to `Select-Object`; this step only displays metadata without modifying files. If using `Format-Table` for readability, put it at the **end of the display pipeline**, never feeding formatted output into a program expecting pathnames.

## 22. Common Errors and Diagnostics

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `server error.log` splits into two items | Unquoted variable expansion, parsing `ls` output, or whitespace splitting | Use `"$path"`, NUL, or objects |
| Filename with newline processed twice | Using newline as delimiter | `-print0`/`read -d ''` or `-exec` |
| `[final]` causes wrong file selection | Shell wildcards or `-Path` parameter | Quote pathnames and use `-LiteralPath` in PowerShell |
| `find -name *.log` reports syntax error | Bash globs before `find` sees pattern | Write `-name '*.log'` |
| Bash glob misses hidden files | `*.log` normally skips dotfiles | Check glob/`dotglob` or use `find -name` |
| `xargs` runs even with zero matches | Empty-input behavior varies by implementation | Prefer `find -exec ... {} +` or use appropriate flags |
| Counter outside `while` stays 0 | `while` loop ran in a pipeline subshell | Use process substitution, arrays, or proper state passing |
| Reports 0 files despite permission denied | Scan error swallowed/hidden | Capture exit code, stderr, and fail loudly |
| Script finds right files yet acts on wrong target | Symlinks, `-`-prefixed names, file changed mid-run | Validate root/target, `--`, safe APIs |
| PowerShell outputs table yet parser misreads | `Format-Table`/`Out-String` are for display | Keep `FileInfo` objects, read properties directly |
| Results differ between Windows/Linux | Case sensitivity, valid names, symlinks, providers differ | Test on the exact target OS |
| Too many files prevent external command execution | argv list too long | Batch with `-exec ... {} +` or stream |

### 22.1. Checking Environment Before Concluding

In Bash:

~~~bash
printf 'Current directory: %s\n' "$PWD"
printf 'Bash version: %s\n' "$BASH_VERSION"

# Check match count in the test directory.
find "$lab" -type f -name '*.log' -print
printf 'find exit code: %d\n' "$?"
~~~

In PowerShell:

~~~powershell
$PSVersionTable.PSVersion
Get-Location

# Read metadata of a single literal file.
Get-Item -LiteralPath './workspace/report[final].log' `
    -ErrorAction Stop |
    Select-Object FullName, Length
~~~

Do not print secrets or sensitive full paths into public logs just to debug; log counts, error categories, and metadata consistent with security policy.

## 23. Self-Practice Exercises

### Exercise A — Finding Files with Spaces

In the practice dataset from section 7, find `server error.log` using `find` and pass the result to a read-only command without splitting the name in two.

**Reference answer:**

~~~bash
find "$lab" -type f -name 'server error.log' \
    -exec ls -ld -- {} +
~~~

### Exercise B — Names with Newlines

Why can `find "$lab" -name '*.log' -print | while read path` corrupt the name `two<LF>lines.log`?

**Guidance:** `-print` uses newlines to separate records, while the filename itself contains a newline; replace with `-print0` paired with `read -r -d ''` or use `-exec`.

### Exercise C — Finding Log Files While Skipping `.git`

Write a `find` command that does not descend into `.git` subtrees and prints only regular `*.log` files.

**Answer:**

~~~bash
find "$lab" -type d -name '.git' -prune -o \
    -type f -name '*.log' -print
~~~

### Exercise D — Search Returning No Matches

If `find` returns exit code `0` and emits no pathnames, can you conclude “no matching files”? What if it returns a non-zero exit code?

**Guidance:** exit code 0 normally indicates the search completed under current policy; a non-zero error code can indicate an incomplete scan and must not be trusted as an empty result.

### Exercise E — Bash Arrays and Special Names

Collect `*.log` names from `find -print0` into a Bash array, print the element count, and print each element with `printf '%q'`.

**Guidance:** use `files+=("$file")` inside `while IFS= read -r -d '' file`; pass `"${files[@]}"` when every pathname must remain intact.

### Exercise F — PowerShell by Size and Timestamp

Write a read-only query to retrieve `.log` files over 2 MiB modified within the last 48 hours. Do not parse names from text output.

**Reference answer:**

~~~powershell
$cutoff = [DateTime]::UtcNow.AddHours(-48)

Get-ChildItem -LiteralPath './workspace' -Recurse -File -Filter '*.log' |
    Where-Object {
        $_.Length -gt 2MB -and
        $_.LastWriteTimeUtc -ge $cutoff
    } |
    Select-Object FullName, Length, LastWriteTimeUtc
~~~

### Exercise G — Names Containing Square Brackets

In PowerShell, why might `Get-Item -Path 'report[final].log'` fail to select the actual file?

**Guidance:** `-Path` enables wildcard matching; quoting does not disable cmdlet wildcards. Use `Get-Item -LiteralPath 'report[final].log'`.

### Exercise H — TOCTOU and Symlinks

A script uses `find` to select old files, waits one minute, and then acts on them. Why might the results no longer be safe even though `-type f` was checked during search?

**Guidance:** files can change contents, be moved, or be replaced by symlinks after scanning; re-verify and use file-handle APIs suited to the risk level.

### Exercise I — Do Not Turn Names into Commands

An application takes a pathname from a user and calls `eval "process $path"`. Explain two risks and how to replace it.

**Guidance:** data gets re-parsed as code and easily loses boundaries via whitespace/globbing; pass the pathname as a quoted argument or via an argv API, and enforce option/path policies.

### Exercise J — When Should You Avoid Bash Arrays?

A directory contains millions of files. Why might `files=(...)` followed by a single `tool "${files[@]}"` be unsuitable?

**Guidance:** high RAM usage and total argv size limits; use `find -exec ... {} +` or boundary-safe streaming.

## 24. Retention Checklist

- [ ] Did I separate **file search criteria** from **pathname transfer format**?
- [ ] Is the root path quoted and verified to point to the intended location?
- [ ] Is the pattern for `find -name` quoted so Bash does not glob first?
- [ ] Did I avoid `for file in $(find ...)` and parsing `ls` output?
- [ ] If names can contain newlines, am I using NUL, `-exec`, or object pipelines?
- [ ] Does every pathname passed to another program remain **one separate argument**?
- [ ] Did I handle both **0 matches** and **search error codes**?
- [ ] Did I define policies for hidden files, symlinks, pruned subtrees, and permissions?
- [ ] In PowerShell, did literal roots use `-LiteralPath`?
- [ ] In PowerShell, am I keeping `FileInfo` objects rather than turning them into text to split?
- [ ] Do count/argv/memory limits call for streaming or batching?
- [ ] Before modifying/deleting, did I preview and verify permissions, boundaries, and current targets?
- [ ] Are steps that can fail reported via exit codes/stderr rather than hidden?
- [ ] Do logs avoid exposing unnecessary sensitive information?

**Conclusion:** to *find files by criteria while preserving filenames*, separate three steps: **filter accurately**, **pass pathnames without losing boundaries**, and **verify results before acting**. On Bash/Unix-like systems, `find -print0` paired with `read -r -d ''` or `find -exec ... {} +` cleanly solves whitespace and newline hazards. On PowerShell, `Get-ChildItem -LiteralPath` with `FileInfo` object pipelines lets you filter by properties without manual text splitting. Quoting, exit-code checking, symlink policy, and safe previews are the decisive steps that turn search commands into reliable automation.

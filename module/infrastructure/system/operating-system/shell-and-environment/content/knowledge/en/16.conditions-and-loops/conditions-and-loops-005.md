# Looping Over Lists of Elements

## 1. When Should You Iterate Elements Instead of Parsing a String?

An administrative task may need to process individual paths, process names, data lines, or objects output by a cmdlet. The problem is not only how many times to loop, but also **accurately preserving the unit of data being iterated**.

Consider a list with four values:

```text
1. "báo cáo tháng 12.csv"
2. ""
3. "-draft.txt"
4. "a*b"
```

The first value contains spaces, the second is empty, the third begins with a hyphen, and the fourth contains a wildcard character. If you concatenate them into one string and split again on spaces, you may no longer have **four elements**.

In Bash, indexed arrays and the `"${items[@]}"` expansion preserve boundaries. In PowerShell, `foreach` can iterate over an array of values or a collection of .NET objects; `ForEach-Object` can also process pipeline objects one by one. The two ecosystems have **not entirely identical** representations, expansions, conditions, and data streams.

This lesson belongs to the **Conditions and Loops** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; writing scripts, managing processes, configuring `PATH`, and distinguishing Bash from PowerShell for safe, testable automation.

**After this lesson, you will be able to:**

- Use Bash `for` loops with arrays, positional parameters, and globs without breaking filenames.
- Distinguish an **empty** list, a list with **one empty element**, and a list containing multi-space strings.
- Iterate data by line or by NUL when the input source is not an array.
- Use `foreach` and `ForEach-Object` in the right context in PowerShell.
- Handle objects with properties, hashtables, and system query results without parsing formatted display tables.
- Apply `continue`/`break`, error handling, result checking, and side-effect containment.
- Choose testable iteration approaches across Bash, POSIX `sh`, Windows PowerShell 5.1, and PowerShell 7+.

## 2. Distinguishing Four Common Input Sources

| Source | Form | Who defines element boundaries? |
|---|---|---|
| **Bash array** | `items=('a b' '' 'c')` | Elements when initialized/appended to the array |
| **POSIX shell positional parameters** | `"$@"` | Individual arguments passed by the caller |
| **Text stream** | Data on stdin or in a file | Parser reading lines, NUL, CSV, JSON, etc. |
| **PowerShell object collection** | `@(...)` or cmdlet output | PowerShell pipeline, enumerable, and object contract |

Do not confuse **text displayed as multiple words** with a **list containing multiple elements**.

```mermaid
flowchart TD
    A["Data source"] --> B{"Source data type?"}
    B -->|"Bash array / argv"| C["for item in quoted array or quoted $@"]
    B -->|"Glob filenames"| D["Glob creates elements; quote when using"]
    B -->|"Text lines"| E["while IFS= read -r"]
    B -->|"NUL-delimited filenames"| F["read -r -d '' in Bash"]
    B -->|"PowerShell objects"| G["foreach or ForEach-Object"]
    C --> H["Process exactly one element each time"]
    D --> H
    E --> H
    F --> H
    G --> H
```

Conditions and loops must be designed around the **actual input format**, not the text layout rendered by the terminal. POSIX filenames can contain LF characters; PowerShell objects can contain numeric or date properties rather than pre-split strings.

## 3. Bash: Initializing Arrays and Looping with `for ... in`

```bash
items=('báo cáo tháng 12.csv' '' '-draft.txt' 'a*b')

for item in "${items[@]}"; do
  printf 'Element: <%q>\n' "$item"
done
```

Bash runs **four iterations**. `%q` produces an escaped representation so data with spaces or special characters is clearly visible; it is for Bash debugging, not a universal interchange format across shells.

- `(...)` during assignment creates a Bash indexed array.
- `"${items[@]}"` expands **each element into exactly one argument**.
- `for ... do ... done` assigns each value in turn to `item`.
- `"$item"` when calling `printf` preserves the full value of one element.

You can append elements:

```bash
items=('A' 'B')
items+=('C D')
items+=('')
printf 'There are %s elements\n' "${#items[@]}"
```

The result has **4** elements. Assigning `items+=('')` appends a real empty element.

Array syntax `(...)` is a Bash feature, **not** portable POSIX `sh` syntax.

## 4. Four Bash Expansions That Are Not Interchangeable

| Syntax | Meaning in a loop |
|---|---|
| `"${items[@]}"` | One iteration per array element |
| `"${items[*]}"` | Typically joins the array into **one string** and one iteration |
| Unquoted `${items[@]}` | Risks word splitting and pathname expansion |
| `"$items"` | Usually only accesses index `0` of an indexed array |

Example:

```bash
items=('A B' '' '*.txt')

for x in "${items[@]}"; do
  printf '[%q]\n' "$x"
done
```

The output has three iterations: `A B`, the empty string, and literal `*.txt`. If quotes around `${items[@]}` are omitted, Bash can split `A B` into two words, drop the empty element, and expand `*.txt` into existing filenames.

**Practical takeaway:** when a list is already stored as an array, keep `"${items[@]}"` from loop entry through calling the target program. Do not join an array into a string just for convenient printing or re-parsing.

## 5. An Empty List Differs from One Empty-String Element

```bash
empty=()
one_empty=('')

printf 'Array empty has %s elements\n' "${#empty[@]}"
printf 'Array one_empty has %s elements\n' "${#one_empty[@]}"

count=0
for value in "${empty[@]}"; do
  ((count+=1))
done
printf 'Iterations empty=%s\n' "$count"

count=0
for value in "${one_empty[@]}"; do
  ((count+=1))
done
printf 'Iterations one_empty=%s\n' "$count"
```

Result: `empty` iterates **0 times**; `one_empty` iterates **1 time** even though the value is an empty string.

Do not use `printf '%s\n' "${empty[@]}"` alone to determine whether an array has elements. Bash `printf` can emit an empty line from its format string even with zero data arguments; check `${#array[@]}` or count loop iterations.

In applications, empty input may mean "no tasks", whereas one empty element may be invalid data requiring an error. The loop must **preserve the distinction** before validating.

## 6. Bash and POSIX `sh`: Looping Over Positional Parameters `"$@"`

Both Bash and POSIX `sh` support positional parameters. In a script:

```sh
#!/bin/sh

printf 'Received parameter count: %s\n' "$#"

index=1
for argument in "$@"; do
  printf 'Argument %s = <%s>\n' "$index" "$argument"
  index=$((index + 1))
done
```

If invoked as `script.sh 'file with spaces' '' '-draft'`, the loop runs **3 iterations**, including one empty argument. `$#` gives the argument count; `$1`, `$2`, … are individual positional parameters.

In POSIX shell, `for argument` (without `in ...`) also iterates over positional parameters, yet writing `for argument in "$@"` is clearer and less error-prone.

**Do not replace `"$@"` with `"$*"`:** `"$*"` merges all parameters into a single word according to `IFS`. If the task is to invoke a tool for each file passed by the caller, `"$@"` is the most natural form.

### Using `set --` to Test Without Changing Current Shell Parameters

```sh
(
  set -- 'a b' '' '-x'
  printf 'argc=%s\n' "$#"
  for x in "$@"; do
    printf 'item=<%s>\n' "$x"
  done
)
```

The `(...)` subshell scopes positional parameter changes to the test block. This approach is more portable than Bash indexed arrays when `/bin/sh` compatibility is required.

## 7. Looping Does Not Replace Data Validation

Preserving an element does not mean that element is valid. For example:

```bash
paths=('báo cáo.txt' '' '-n')

for path in "${paths[@]}"; do
  if [[ -z $path ]]; then
    printf 'Skipping empty filename\n' >&2
    continue
  fi

  printf 'Accepted name: <%q>\n' "$path"
done
```

Here `-z` checks for an empty string; `continue` skips the rest of the current iteration. If a name begins with `-` and must be passed to an external program, you must also consider that tool's **option parser**.

```bash
# Example tool supporting the end-of-options marker:
# some_tool -- "$path"

# You can also represent a relative path with a ./ prefix:
# some_tool "./-n"
```

Do not assume every tool supports `--`. **Quoting** preserves argument boundaries; **option validation** and **path validation** are separate validation layers.

## 8. Using an Array as a Conditional Task List

A script can build a list and process items sequentially:

```bash
tasks=('prepare')
run_report=true
run_cleanup=false

if [[ $run_report == true ]]; then
  tasks+=('report')
fi

if [[ $run_cleanup == true ]]; then
  tasks+=('cleanup')
fi

for task in "${tasks[@]}"; do
  case $task in
    prepare)
      printf 'Preparing data\n'
      ;;
    report)
      printf 'Generating report\n'
      ;;
    cleanup)
      printf 'Cleaning controlled resources\n'
      ;;
    *)
      printf 'Invalid task: <%s>\n' "$task" >&2
      ;;
  esac
done
```

This snippet only prints simulated steps; it **does not delete files** or execute command strings from external sources. `case` maps known task names to explicit actions; avoid `eval "$task"` which turns data into shell code.

Building the list before the loop makes the code easy to test per configuration. However, if values in the list come from users, allowlisting and validation are still required.

## 9. Bash: Looping Over Filename Globs

When processing a group of filenames in the working directory, Bash can generate the list via globbing:

```bash
for path in ./*.txt; do
  [[ -e $path || -L $path ]] || continue
  printf 'Filename: <%q>\n' "$path"
done
```

Bash performs **pathname expansion** on `./*.txt` before the loop starts; each matching filename becomes an independent element, even names with spaces or newlines. `"$path"` preserves the value intact on use.

In default Bash, an unmatched glob is kept as the literal string `./*.txt`. Checking `-e` or `-L` skips the no-match case (while still recognizing symbolic links whose target does not exist). If `nullglob` or `failglob` is enabled, non-matching behavior differs; know which shell options are active.

**Do not write:**

```bash
# Wrong for arbitrary filenames:
# for path in $(ls *.txt); do
#   ...
# done
```

`ls` outputs text for human reading; command substitution and word splitting can break filenames. Globbing itself produces a safer element list for files in the same directory.

### Globbing and Hidden Files

`./*.txt` normally does not match names starting with a dot in default Bash. If you want to process hidden files, decide an explicit policy for `dotglob` or use suitable patterns/traversal modes; do not assume hidden files were scanned automatically.

## 10. Path Lists with LF: Use a NUL Delimiter When Needed

On POSIX, filenames can contain spaces, tabs, and LF, yet **cannot contain a NUL byte**. Therefore, a newline-joined list of filenames cannot reliably distinguish "a newline inside a filename" from "a separator between two names".

When iterating from `find` on systems supporting `-print0`:

```bash
while IFS= read -r -d '' path; do
  printf 'Path: <%q>\n' "$path"
done < <(find . -type f -name '*.txt' -print0)
```

- `-print0` prints filenames terminated by NUL.
- `read -r -d ''` in Bash reads up to NUL without treating backslashes as escapes.
- `IFS=` preserves leading and trailing whitespace.
- `< <(...)` is Bash process substitution, not part of POSIX `sh`.

**Important limitation:** the exit status of `find` inside process substitution does not automatically become the status of the `while` loop. For workflows that must not ignore directory-traversal errors, check the producer by structuring the pipeline/processes and capturing status explicitly.

Do not pass arbitrary filenames through text and then use `eval` to "reconstruct" quoting. `printf '%q'` is for Bash debugging, not a reliable storage format across operating systems.

## 11. Reading Text Line by Line: `while IFS= read -r`, Not `for ... in $(...)`

When the original data genuinely consists of text lines, use a line-reading loop:

```bash
# Example only, with an existing and trusted input path.
input_file='./list.txt'

if [[ -r $input_file ]]; then
  while IFS= read -r line || [[ -n $line ]]; do
    printf 'Line: <%s>\n' "$line"
  done < "$input_file"
else
  printf 'Cannot read file: %s\n' "$input_file" >&2
fi
```

In this Bash pattern:

- `IFS=` avoids stripping leading/trailing whitespace on each line.
- `read -r` preserves backslashes as data.
- `|| [[ -n $line ]]` handles a final line that does not end with LF.
- `< "$input_file"` feeds the file into the loop's stdin; no whitespace splitting of filenames is needed.

**Do not use `for line in $(cat file)` or `for line in "$(cat file)"`.** The unquoted form suffers from word splitting/globbing; the quoted form collapses the entire output into one string and command substitution also strips trailing LFs. Neither is a proper parser for "one element per line".

### Limitations of a Line Parser

If a text record contains LF inside a field, a `read` loop only sees physical lines and does not understand multi-line record formats. When the input is CSV/JSON, use a proper parser. For files with CRLF, CR characters may remain at line endings; do not strip bytes blindly without knowing the source format.

## 12. Bash Variables in a `while` Loop After a Pipe May Not Persist Outside the Loop

Consider:

```bash
count=0

printf 'a\nb\n' |
while IFS= read -r line; do
  ((count+=1))
done

printf 'count=%s\n' "$count"
```

In many Bash configurations, the `while` loop in a pipeline runs in a **subshell**, so `count` after the pipeline remains `0` in the parent shell. Bash has the `lastpipe` option with job-control conditions, so do not assert this outcome is invariant across every configuration.

A Bash-specific approach when variables must remain in the current shell:

```bash
count=0

while IFS= read -r line; do
  ((count+=1))
done < <(printf 'a\nb\n')

printf 'count=%s\n' "$count"
```

When using process substitution, the producer's error status must be checked separately if the task is critical. For data already stored in an array, `for value in "${array[@]}"` avoids both text parsing and pipeline subshells.

## 13. Iterating Arrays by Index When Position Is Needed, Not to Re-Split

If a Bash array is dense (contiguous indices starting from 0), you can use:

```bash
items=('alpha' 'beta gamma' '')

for ((i=0; i<${#items[@]}; i++)); do
  printf 'items[%d]=<%q>\n' "$i" "${items[i]}"
done
```

This yields three indices `0`, `1`, `2`. `for ((...))` is Bash arithmetic loop syntax, not POSIX `sh`.

**Warning:** Bash indexed arrays can be **sparse**, meaning they have elements at indices `0` and `10` with nothing at `1`–`9`. Then `${#items[@]}` is the element count, **not necessarily highest index + 1**.

For sparse arrays, iterate over the actual indices:

```bash
unset -v items
items=()
items[0]='first'
items[10]='tenth'

for i in "${!items[@]}"; do
  printf 'Index=%s Value=<%q>\n' "$i" "${items[i]}"
done
```

If an application requires a guaranteed ascending index order, establish the order explicitly; do not rely on arbitrary index or filesystem enumeration order as business ordering unless it is part of the contract. For normal lists, iterating **values directly** is simpler.

## 14. `break`, `continue`, and Stopping Conditions Inside a Loop

```bash
items=('alpha' '' 'beta' 'STOP' 'gamma')

for item in "${items[@]}"; do
  if [[ -z $item ]]; then
    printf 'Skipping empty element\n'
    continue
  fi

  if [[ $item == STOP ]]; then
    printf 'Stopping at STOP\n'
    break
  fi

  printf 'Processing: %s\n' "$item"
done
```

- `continue` skips the rest of the **current iteration** and advances to the next element.
- `break` exits the loop.
- `if [[ ... ]]` evaluates the condition; in Bash `[[ ... ]]` returns a status for `if`.

When loops are deeply nested, Bash allows `break N` and `continue N` in certain cases; however, for readable code, prefer clear logic or extracting a function rather than relying on deep loop-level numbers.

In Bash, `return` exits a **function**; `exit` exits the shell/script depending on context. Do not use `exit` merely to skip an element, especially in an interactive session.

## 15. Per-Element Iteration and Per-Iteration Error Handling

If one element fails, the workflow must decide whether to **skip**, **record and keep processing**, or **stop entirely**.

```bash
process_item() {
  case $1 in
    fail) return 7 ;;
    *) printf 'OK: %s\n' "$1"; return 0 ;;
  esac
}

items=('a' 'fail' 'b')
failed=0

for item in "${items[@]}"; do
  if process_item "$item"; then
    :
  else
    code=$?
    printf 'Item <%s> failed, code %s\n' "$item" "$code" >&2
    ((failed+=1))
  fi
done

printf 'Failed item count: %s\n' "$failed"
unset -f process_item
```

`$?` must be captured **immediately inside the `else` branch** if you need `process_item`'s exit code. Calling `printf` first overwrites `$?`. Each value is quoted when passed to the function so it is not re-split.

In production scripts, if `failed>0`, the entrypoint must decide the exit code and output publishing policy; printing an error line alone does not guarantee CI fails. `set -e` does not replace designing loop error behavior in every context.

## 16. Counting, Filtering, and Building a Result Array Without Losing Elements

```bash
inputs=('apple' '' 'banana' 'apricot' 'a b')
selected=()

for item in "${inputs[@]}"; do
  [[ -n $item ]] || continue

  if [[ $item == a* ]]; then
    selected+=("$item")
  fi
done

printf 'Selected %s values\n' "${#selected[@]}"
for item in "${selected[@]}"; do
  printf '<%q>\n' "$item"
done
```

`[[ $item == a* ]]` is Bash pattern matching inside `[[ ]]`, not filesystem globbing. Expected matches: `apple`, `apricot`, and `a b`; the space in `a b` does not create an extra element.

Do not confuse `[[ $item == a* ]]` with `grep` regex or `-match` in PowerShell. Each shell has its own parser for conditions, patterns, and quoting.

The `selected` array preserves data intact so `"${selected[@]}"` can be passed directly to the next command. If you emit text lines and read them back, you must choose a format with delimiters safe for the data domain.

## 17. PowerShell: `foreach` Statement Iterates Over a Value Collection

`foreach` is a PowerShell **flow-control statement**:

```powershell
$items = @('báo cáo tháng 12.csv', '', '-draft.txt', 'a*b')

foreach ($item in $items) {
    Write-Output "Element: <$item>"
}
```

The statement iterates over four elements, preserving values with spaces, empty strings, and literal wildcards. PowerShell does not expand `a*b` into filenames just because the string is inside an array.

`@(...)` creates an array expression. For a sequence of results from a cmdlet, you can wrap it in `@(...)` to guarantee array structure and check `.Count`:

```powershell
$numbers = @(10, 20, 30)

Write-Output "Element count: $($numbers.Count)"

foreach ($number in $numbers) {
    Write-Output ($number * 2)
}
```

Expected output is `20`, `40`, `60` in turn. Here elements are numbers, not text lines. The loop can read properties or invoke methods on objects rather than parsing string representations.

### Distinguishing Empty from an Empty Element

```powershell
$none = @()
$oneEmptyString = @('')

Write-Output "none.Count=$($none.Count)"
Write-Output "oneEmptyString.Count=$($oneEmptyString.Count)"

foreach ($item in $none) {
    Write-Output 'Not printed.'
}

foreach ($item in $oneEmptyString) {
    Write-Output "One iteration, length=$($item.Length)"
}
```

`$none` has zero elements; `$oneEmptyString` contains one empty string. With sources that can return `$null`, explicitly define whether business logic treats it as **zero elements**, **one null value**, or **invalid data**. Null normalization must be intentional rather than silent deletion.

## 18. PowerShell: `foreach` Statement Differs from `ForEach-Object` Cmdlet

Both can iterate over elements, yet they are **two distinct syntactic mechanisms**:

```powershell
# foreach is a language keyword/statement:
$numbers = @(1, 2, 3)
foreach ($n in $numbers) {
    Write-Output ($n * 10)
}

# ForEach-Object is a cmdlet in a pipeline:
$numbers | ForEach-Object {
    $_ * 10
}
```

| Feature | `foreach ($x in $items) { ... }` | `$items \| ForEach-Object { ... }` |
|---|---|---|
| Syntax | Language loop statement | Cmdlet receiving input via pipeline |
| Current element | User-named `$x` | `$_` or `$PSItem` |
| Source | Determined enumerable | Objects arriving through pipeline |
| Output | Inner commands can emit output | Script block can emit output downstream |
| Streaming | Commonly used over a provided collection | Can process each object as it arrives |
| `break` / `continue` | Clear semantics for statement loop | Requires care with control flow inside pipeline script blocks |
| PowerShell 7+ parallel | Does not run in parallel automatically | Can use `ForEach-Object -Parallel` when appropriate |

**Do not read `foreach` at the start of a statement as a universal alias for every `ForEach-Object` case.** PowerShell has an alias `foreach` for the cmdlet in command contexts, yet the parser distinguishes the statement keyword from the pipeline command name.

In maintainable code, write out `ForEach-Object` instead of the `%` alias so newcomers immediately understand the intent.

## 19. PowerShell: `$_` and `$PSItem` Represent the Pipeline Element

```powershell
$items = @('alpha', 'beta gamma', '')

$items | ForEach-Object {
    Write-Output ("value=<{0}>; length={1}" -f $_, $_.Length)
}
```

`$_` (equivalent to `$PSItem` in the appropriate script block) references the object currently being processed. It is not a persistent loop variable outside the script block, and its binding can change inside nested blocks such as `Where-Object` or `catch`.

When a script block is complex, assign a clearly named variable:

```powershell
$items | ForEach-Object {
    $currentItem = $_
    Write-Output "Processing: <$currentItem>"
}
```

This reduces the chance of misreading `$_` across nested callbacks or blocks. In tested code, naming each element also makes logging clearer.

## 20. Filtering Objects Before or During Iteration

PowerShell can filter by **object properties** instead of splitting text into columns:

```powershell
$records = @(
    [pscustomobject]@{ Name='Lan'; Score=8; Active=$true }
    [pscustomobject]@{ Name='Minh'; Score=5; Active=$false }
    [pscustomobject]@{ Name='An'; Score=9; Active=$true }
)

$records |
    Where-Object { $_.Active -eq $true } |
    ForEach-Object {
        Write-Output ("{0}: {1}" -f $_.Name, $_.Score)
    }
```

Expected output is two lines for `Lan` and `An`. `Where-Object` inspects the Boolean `Active` property of each object; `ForEach-Object` processes `Name`/`Score` on the matching records.

Equivalent in intent to a `foreach` with `if`:

```powershell
foreach ($record in $records) {
    if (-not $record.Active) {
        continue
    }

    Write-Output ("{0}: {1}" -f $record.Name, $record.Score)
}
```

Neither option is always superior: `foreach` is clearer when per-iteration logic is complex, whereas `Where-Object | ForEach-Object` suits chaining small, focused object transformations.

**Avoid placing `Format-Table` before an iteration step that needs original properties.** `Format-Table` produces formatting objects for display; downstream steps no longer receive the original business records.

## 21. A List of Objects Is Not Necessarily a List of Strings

PowerShell example with custom objects:

```powershell
$servers = @(
    [pscustomobject]@{ Host='app-a'; Port=443; Enabled=$true }
    [pscustomobject]@{ Host='app-b'; Port=8443; Enabled=$false }
)

foreach ($server in $servers) {
    if ($server.Enabled) {
        Write-Output ("Target={0}:{1}" -f $server.Host, $server.Port)
    }
}
```

The object has a numeric `Port` property and a Boolean `Enabled` property. In PowerShell, a later step can query `$server.Host` without parsing strings like `Target=app-a:443`.

When emitting to stdout of a native program or saving CSV/JSON, you cross a **serialization** boundary. At that point you must define encoding, data types, delimiters, and parser contracts rather than sending .NET objects over a native pipe expecting the target app to understand those properties.

If human-readable output is needed, place `Format-Table` **at the end**; if machine-readable output is needed, choose `Export-Csv`, `ConvertTo-Json`, or a schema-defined format.

## 22. Hashtables and Ordered Dictionaries: Iterating Key–Value Pairs Properly

A hashtable can hold elements as key/value pairs:

```powershell
$settings = @{
    Host = 'app-a'
    Port = 443
    Enabled = $true
}

foreach ($entry in $settings.GetEnumerator()) {
    Write-Output ("key={0}, value={1}" -f $entry.Key, $entry.Value)
}
```

`GetEnumerator()` makes it explicit that you want to iterate **the entries**, rather than passing the entire hashtable as a single object or parsing its display layout. **Standard hashtables do not guarantee key ordering like an ordered list.**

If order truly matters:

```powershell
$ordered = [ordered]@{
    First = 'prepare'
    Second = 'validate'
    Third = 'publish'
}

foreach ($entry in $ordered.GetEnumerator()) {
    Write-Output ("{0}: {1}" -f $entry.Key, $entry.Value)
}
```

`[ordered]` creates an ordered dictionary that preserves insertion order. For business configs compared across platforms, defining explicit ordering is even clearer than relying on arbitrary source order.

When you only need the list of config names, you can iterate `$settings.Keys`; when you need both keys and values, `GetEnumerator()` avoids repeated lookups.

## 23. Reading File Lists in PowerShell: Keep `FileInfo` Objects

PowerShell can return objects representing files:

```powershell
$root = [IO.Path]::GetTempPath()

$files = @(
    Get-ChildItem -LiteralPath $root -File -ErrorAction Stop
)

foreach ($file in $files) {
    Write-Output ("Name=<{0}>; FullName=<{1}>" -f $file.Name, $file.FullName)
}
```

This example **reads metadata** without opening or deleting files. `Get-ChildItem` returns objects such as `FileInfo` with `Name`, `Length`, and `FullName` properties; there is no need to parse table text like terminal `dir`.

`-LiteralPath` prevents root directory names containing `[`, `]`, or wildcard characters from being parsed as patterns. When handling real files, check access permissions and consider symlinks and files changing between listing and processing.

### File Order Is Not a Filesystem Contract

Do not rely on the return order of `Get-ChildItem` if output must be deterministic. Sort explicitly:

```powershell
Get-ChildItem -LiteralPath $root -File |
    Sort-Object -Property FullName |
    ForEach-Object {
        Write-Output $_.FullName
    }
```

If byte-for-byte reproducibility across cultures/runtimes is needed, define a specific **comparison algorithm**; default `Sort-Object` can depend on culture and options. Do not assume "sorted" alone guarantees cross-platform reproducibility.

## 24. `foreach` on Pipeline Output: When to Collect an Array vs. Stream?

When complete results are needed for counting, sorting, or repeated use:

```powershell
$numbers = @(1..10)

foreach ($n in $numbers) {
    if (($n % 2) -eq 0) {
        Write-Output $n
    }
}
```

`@(...)` collects values from an expression into an array. For very large sources, collecting everything into an array can consume substantial memory.

When processing each object and immediately passing it downstream:

```powershell
1..10 |
    Where-Object { ($_ % 2) -eq 0 } |
    ForEach-Object { $_ * 100 }
```

Pipeline cmdlets can usually process one value at a time. However, commands such as `Sort-Object`/`Group-Object` must accumulate data and can break streaming across the chain.

**A pitfall:** `1..0` in PowerShell does **not** mean "empty array"; the range operator can produce `1,0`. For zero elements, use `@()` rather than a reversed range.

## 25. PowerShell Arrays and How Enumeration Can Change Data Shape

A PowerShell array can be **unrolled into multiple objects** when sent into a pipeline:

```powershell
$values = @('a b', '', '-n')

$values | ForEach-Object {
    Write-Output "Value=<$($_)>"
}
```

Depending on requirements, sometimes you want a **monolithic array as a single value**, such as passing it to a function's `[string[]]` parameter:

```powershell
function Show-Values {
    param([string[]]$Values)

    Write-Output "Count=$($Values.Count)"
}

Show-Values -Values $values
Remove-Item Function:Show-Values
```

This is **one parameter holding the entire array**, distinct from array splatting `@values` to pass multiple positional arguments to a function with a different signature.

When you need to output an array as a single element in a pipeline, PowerShell provides mechanisms like `Write-Output -NoEnumerate` or the unary comma, yet you should test how the consumer receives array types. Do not assume an array always retains its exact shape across every pipeline.

## 26. Iterating Text Lines in PowerShell: Do Not Confuse with File Objects

If the input **genuinely consists of text lines**, you can iterate:

```powershell
$lines = @('alpha', '', 'beta gamma')

foreach ($line in $lines) {
    Write-Output "Line=<$line>"
}
```

When reading a text file:

```powershell
$path = './list.txt'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Get-Content -LiteralPath $path |
        ForEach-Object {
            Write-Output "Line=<$($_)>"
        }
}
```

`Get-Content` by default emits one string per line of a text file. However, files with non-default encodings or records containing embedded LFs inside fields require an appropriate parser or API.

- `Get-Content -Raw` reads content as **a single string**, no longer one object per line; for large files this can consume significant memory.
- CRLF/LF line endings, BOM, and encoding differences between Windows PowerShell 5.1 and PowerShell 7+ can affect how text is interpreted.
- When input is CSV/JSON, use `Import-Csv`/`ConvertFrom-Json` instead of slicing substrings or splitting on spaces.

**The POSIX NUL-delimited filename problem** should not be handled via a default text-line pipeline. If raw bytes must be preserved intact, choose a byte API/schema-defined format verified on your platform.

## 27. PowerShell: `break` and `continue` in `foreach` Statements

```powershell
$items = @('alpha', '', 'beta', 'STOP', 'gamma')

foreach ($item in $items) {
    if ($item -eq '') {
        Write-Output 'Skipping empty string.'
        continue
    }

    if ($item -eq 'STOP') {
        Write-Output 'Stopping loop.'
        break
    }

    Write-Output "Processing: <$item>"
}
```

In a `foreach` statement, `continue` moves to the next iteration and `break` exits the running loop. `return` exits the function or script block depending on context; `exit` can terminate the script/process, not skip an item.

**Be especially cautious when translating the example above to `ForEach-Object`:** `break` or `continue` inside a pipeline script block can affect the caller's or pipeline's control flow unexpectedly, depending on context. When early stopping and complex state management are needed, prefer an explicit `foreach` statement.

For simple pipelines, `Where-Object` and `Select-Object -First N` may fit better than using `break` inside `ForEach-Object`.

## 28. PowerShell: Per-Item Errors, `try/catch`, and Native Exit Codes

To process each file, define what happens if one item fails:

```powershell
$paths = @('./input-a.txt', './input-b.txt')
$failed = 0

foreach ($path in $paths) {
    try {
        $item = Get-Item -LiteralPath $path -ErrorAction Stop
        Write-Output "OK: $($item.FullName)"
    }
    catch {
        $failed += 1
        Write-Warning "Failed to process <$path>: $($_.Exception.Message)"
    }
}

Write-Output "Failed items: $failed"
```

`-ErrorAction Stop` promotes many non-terminating cmdlet errors into terminating errors so `catch` handles them. Logging a warning with `Write-Warning` **does not automatically make a CI entrypoint return a failure exit code**. Production scripts must define an error-return policy after the loop.

If the loop invokes a **native executable**, capture its exit code **immediately after each call**:

```powershell
# Pattern for a verified executable and structured argv:
# foreach ($path in $paths) {
#     & $trustedTool '--input' $path
#     $code = $LASTEXITCODE
#     if ($code -ne 0) {
#         Write-Warning "Native failed for <$path>, code=$code"
#     }
# }
```

PowerShell's `$?` is the most recent Boolean status; `$LASTEXITCODE` is the native numeric exit code. Calling a cmdlet after a native executable can alter `$?`; another native call will overwrite `$LASTEXITCODE`. Do not infer failure solely from messages written to stderr.

## 29. Performance and Concurrency: Looping Does Not Mean Parallel Execution

| Approach | Best suited when | Watch out for |
|---|---|---|
| Bash `for` on small array | List is already in memory | Quote array expansion; large arrays use memory |
| Bash `while read` | Sequential text stream | Record format, encoding, subshell, and producer errors |
| PowerShell `foreach` statement | Complex per-iteration logic | Sequential execution, error/variable control |
| PowerShell `ForEach-Object` | Chaining object pipeline steps | Script block overhead, per-item data |
| PowerShell `ForEach-Object -Parallel` | Independent tasks benefiting from parallelism, PowerShell 7+ | Completion order, synchronization, variables, and resources |

Simple computations **do not** need parallelism:

```powershell
1..5 | ForEach-Object { $_ * $_ }
```

`ForEach-Object -Parallel` in PowerShell 7+ uses separate runspaces/execution mechanics, throttle limits, and rules for passing variables into script blocks such as `$using:`. It does not guarantee output in the same completion order as the input, and it does not make concurrent writes to the same file safe.

For very large PowerShell arrays, repeatedly using `$array += $item` incurs copy overhead because .NET arrays have fixed size. Consider `System.Collections.Generic.List[object]`, though avoid premature optimization when a list has only a few items.

## 30. Choose Loops by Data Source, Not by Habit

| Need | Bash/POSIX shell | PowerShell |
|---|---|---|
| Iterate script arguments | `for x in "$@"` | `foreach ($x in $args)` in appropriate contexts, or use `param(...)` |
| Iterate pre-built array | Bash `for x in "${arr[@]}"` | `foreach ($x in $arr)` |
| Iterate command results | Text stream needs parser; avoid `for x in $(cmd)` | `... \| ForEach-Object { ... }` |
| Iterate filenames in a directory | `for f in ./*.txt`, handle no-match | `Get-ChildItem -LiteralPath ... -File` |
| Iterate text input line by line | `while IFS= read -r` | `Get-Content ... \| ForEach-Object` |
| Iterate key/value pairs | Bash associative array when actually using Bash | Hashtable `GetEnumerator()` |
| Conditional early stop | `break` in `for`/`while` | `break` in `foreach` statement |
| Capture per-iteration native status | `$?` right after command | `$LASTEXITCODE` right after native call |

Note on the "PowerShell parameters" cell: `$args` is an automatic variable holding arguments not bound to declared parameters in certain contexts; it is **not always all arguments**. For scripts/functions with a clear interface, prefer `param(...)` and an array-typed parameter when iterating input data.

No single choice fits every case. What matters is matching the **exact source structure and consumer contract**.

## 31. Practice A: Verifying Bash Iteration Counts and Boundaries

This exercise **creates no files and changes no configuration**:

```bash
inspect_items() {
  printf 'argc=%s\n' "$#"
  local i=1
  local item

  for item in "$@"; do
    printf 'index=%d value=<%q>\n' "$i" "$item"
    ((i+=1))
  done
}

values=('a b' '' '-n' '*.txt' $'dòng 1\ndòng 2')

inspect_items "${values[@]}"
inspect_items

unset -f inspect_items
```

**Expected:** the first call has `argc=5`; the second call has `argc=0`. Names with spaces, literal wildcards, and LF characters do not automatically turn into separate arguments.

Try replacing `"${values[@]}"` with `"${values[*]}"`. Then one call receives **one joined string argument**, no longer five separate elements. You should be able to explain why the original boundaries cannot be reliably recovered from that string.

Try adding `'a b'`, `''`, and `$'a\tb'` and comparing iteration counts; the goal is **data preservation**, not merely making the command run.

## 32. Practice B: Bash Looping Over Filenames with Spaces and LF

The following practice creates only three files inside **one new temporary directory**; it uses a subshell to scope variables and deletes only the created files upon completion:

```bash
(
  lab_dir="$(mktemp -d)" || exit 1

  f1="$lab_dir/báo cáo tháng 12.txt"
  f2="$lab_dir/-draft.txt"
  f3="$lab_dir/"$'dòng 1\ndòng 2.txt'

  # Clean up exactly the declared paths even if a step fails.
  trap 'rm -f -- "$f1" "$f2" "$f3"; rmdir -- "$lab_dir"' EXIT

  # Start with a controlled list of paths.
  touch -- "$f1" "$f2" "$f3" || exit 1

  printf '%s\n' '--- Glob preserves filenames ---'
  for path in "$lab_dir"/*.txt; do
    [[ -e $path || -L $path ]] || continue
    printf 'Found: <%q>\n' "$path"
  done

  printf '%s\n' '--- find -print0 and read -d NUL ---'
  while IFS= read -r -d '' path; do
    printf 'NUL item: <%q>\n' "$path"
  done < <(find "$lab_dir" -type f -print0)

  # EXIT trap cleans up only the three newly created files and directory, no recursive delete.
)
```

**Expected:** both the glob loop and the NUL loop count three files, including the file with a newline in its name. The `%q` representation may print escaped sequences instead of raw line breaks.

**Warning:** this example is for Bash on a POSIX-style filesystem, where filenames containing LF are valid; Windows has different filename constraints. `trap` in a subshell handles cleanup if a step fails; if cleanup also fails, a production script must log the error and investigate, never running `rm -rf` on paths built from unverified input.

`find -print0` is a common GNU/BSD extension, not guaranteed in every minimal POSIX utility. Do not treat the code above as portable `sh` because it uses Bash array-like quoting features, `[[ ]]`, `$'...'`, and process substitution.

## 33. Practice C: PowerShell Iterating Objects and Filtering by Property

No files needed, no external executables invoked:

```powershell
$records = @(
    [pscustomobject]@{ Name='Lan'; Score=8; Passed=$true }
    [pscustomobject]@{ Name='Minh'; Score=5; Passed=$false }
    [pscustomobject]@{ Name='An'; Score=9; Passed=$true }
)

$selected = @()

foreach ($record in $records) {
    if (-not $record.Passed) {
        continue
    }

    $selected += $record.Name
    Write-Output ("{0}: {1}" -f $record.Name, $record.Score)
}

Write-Output "Selected count: $($selected.Count)"

$records |
    Where-Object { $_.Passed } |
    ForEach-Object { $_.Name }
```

**Expected:** `Lan` and `An` are selected, while `Minh` is skipped. `foreach` and `Where-Object | ForEach-Object` can express similar intent, yet they differ in execution model, input source, scope, and streaming behavior.

`$selected += ...` is acceptable for three illustrative items; for very large lists, consider fixed-size array complexity and evaluate `List[object]` or emitting pipeline output appropriately.

### Inspecting Types Instead of Parsing Tables

```powershell
$records | ForEach-Object {
    Write-Output ("Name={0}; Type={1}" -f $_.Name, $_.GetType().FullName)
}
```

The elements remain `PSCustomObject`; how they are formatted in the terminal does not define their underlying data types.

## 34. Practice D: PowerShell Iterating Files in a Temp Directory with Controlled Cleanup

This example uses a **random directory name** in the temp folder, creates only two files, and deletes only those files. It works in Windows PowerShell 5.1 and PowerShell 7+ on an appropriate filesystem:

```powershell
$folder = Join-Path ([IO.Path]::GetTempPath()) (
    'foreach-lab-' + [guid]::NewGuid().ToString('N')
)

$createdPaths = @()
$encoding = [System.Text.UTF8Encoding]::new($false)

try {
    [void][IO.Directory]::CreateDirectory($folder)

    $names = @('báo cáo cuối.txt', '-draft.txt')
    foreach ($name in $names) {
        $fullPath = Join-Path $folder $name
        $createdPaths += $fullPath

        [IO.File]::WriteAllText($fullPath, "demo`n", $encoding)
    }

    Get-ChildItem -LiteralPath $folder -File |
        ForEach-Object {
            Write-Output ("Name=<{0}>, bytes={1}" -f $_.Name, $_.Length)
        }
}
finally {
    foreach ($file in $createdPaths) {
        if (Test-Path -LiteralPath $file -PathType Leaf) {
            Remove-Item -LiteralPath $file -Force
        }
    }

    if (Test-Path -LiteralPath $folder -PathType Container) {
        Remove-Item -LiteralPath $folder
    }
}
```

```text
Points to observe:
- Both the space-containing name and the "-" prefixed name are preserved.
- Get-ChildItem iteration returns FileInfo objects.
- No splitting of filenames on spaces is needed.
- Removal commands target only the recorded list of temporary files just created.
```

If creating a file fails partway, `finally` still runs to attempt cleanup of recorded paths. In real systems, also check for cleanup errors, handle files being replaced or modified between steps, and avoid parallel tasks colliding in the same directory.

## 35. Diagnostic Table: Loop Runs the Wrong Number of Iterations

| Symptom | Common cause | Fix |
|---|---|---|
| Filename `a b.txt` iterated as two parts | Bash variable expansion missing quotes | `for x in "${array[@]}"` or `"$@"` |
| Array with one empty element disappears | Unquoted expansion or string join/split | Keep array and quote at point of use |
| Wildcard expands into many filenames | Word splitting + globbing in Bash | Quote variables; glob only intentionally |
| Glob loop runs on literal `*.txt` | No match; Bash keeps literal pattern by default | Check `-e`/`-L` or enable `nullglob` deliberately |
| `ls` loses names containing LF | Parsing display output by line/word | Glob, argv, or NUL-delimited stream |
| Reading file strips leading/trailing whitespace | `read` missing `IFS=` | `while IFS= read -r` |
| Backslashes in lines are altered | `read` missing `-r` | Use `read -r` |
| Final line without LF is dropped | Using bare `while read` | Add condition `\|\| [[ -n $line ]]` |
| `count` variable unchanged outside `while` | Bash subshell in pipeline | Read via redirection/process substitution if suitable |
| Sparse array misses elements | Assuming indices are `0..Count-1` | Iterate `"${!arr[@]}"` or values directly |
| PowerShell cannot see `Name` property | Input is formatted strings/records, not expected objects | `Get-Member`; keep objects before `Format-Table` |
| `break` in `ForEach-Object` stops too broadly | Pipeline script block control flow differs from `foreach` statement | Use explicit `foreach` when early exit is needed |
| PowerShell list contains unexpected `$null` | Null/empty rules undefined | Validate values and count contract |
| `1..0` loop runs two iterations | Reversed range is not an empty array | Use `@()` |
| Key/value iteration order changes across runs | Hashtable does not guarantee insertion order | `[ordered]` or sort by key |
| PowerShell file reading garbles accented characters | Encoding/PowerShell version mismatch | Choose proper encoding and parser |
| Failure of one file leaves task without failure status | Caught error and only logged, no aggregation | Count errors; entrypoint decides exit code |
| Native error ignored across iterations | Failed to capture `$LASTEXITCODE` promptly | Capture immediately after each native call |
| Result order differs in CI | Filesystem order/culture/parallel execution | Define sort/tie-breaker and limit parallelism |

A good diagnostic workflow starts with the **input data shape**: array, argv, text stream, or objects; then verifies **element count**, **individual element values**, **iteration mechanism**, **skip conditions**, **per-iteration status**, and **output ordering**.

## 36. Checklist Before Deploying Production Loops

1. **Identify the exact unit to iterate.** A record may contain spaces, LFs, wildcard characters, or multiple properties.
2. **In Bash, use `"${array[@]}"` and `"$@"`** to keep each value as one element; do not use `"${array[*]}"` for that purpose.
3. **Do not build lists via `$(ls)`** or parse text tables when globs, argv, objects, or list APIs exist.
4. **For arbitrary POSIX filenames**, prefer globs/argv or NUL delimiters; do not split by newline if names can contain LF.
5. **For text files**, use the appropriate parser: `read -r` for physical lines, CSV/JSON parsers for schema-based records.
6. **Distinguish zero items from one empty item**, and define empty/null data policies.
7. **Choose control flow explicitly:** skip with `continue`, stop with `break`, or fail the whole task after aggregation.
8. **Do not rely on `exit` to skip an item**; avoid unexpectedly terminating the session or script.
9. **In PowerShell, preserve objects through the pipeline**, reading properties directly; format for display only at the end.
10. **Use `foreach` when multi-branch logic/early stopping is needed**, and `ForEach-Object` for suitable per-object pipeline processing.
11. **Define ordering** if results must be reproducible: filesystem, hashtables, or parallel tasks should not be relied upon for default order.
12. **Capture exit codes after every external/native call** and set `ErrorAction` on cmdlets as needed.
13. **Do not concatenate input into commands for `eval`** or pass filenames starting with `-` to an option parser unchecked.
14. **Operate on files only within verified scope**, quote paths, and use `-LiteralPath` with PowerShell cmdlets.
15. **Test on the exact shell and version:** indexed arrays/`[[ ]]` are Bash; POSIX `sh` has `"$@"`; `ForEach-Object -Parallel` requires PowerShell 7+.

## 37. Self-Check Questions

1. Why must list iteration preserve element boundaries rather than merely preserving text?
2. How do Bash `"${array[@]}"` and `"${array[*]}"` differ?
3. How do an empty array and an array with one `''` element differ in `for` iteration count?
4. When iterating POSIX `sh` script arguments, which syntax is appropriate?
5. Why should `for f in $(ls)` not be used to handle arbitrary filenames?
6. What does Bash do when the glob `./*.txt` matches nothing and `nullglob` is disabled?
7. Why should both `-e` and `-L` be checked in a glob-iteration example?
8. Why use `find -print0` and `read -d ''` for filenames on POSIX?
9. What two aspects of data do `read -r` and `IFS=` protect?
10. What happens to the last line of a text file lacking an LF?
11. Why might a variable incremented in `while read` after a pipe stay unchanged in the parent shell?
12. For a sparse indexed array, why can you not deduce all indices from `${#array[@]}`?
13. In Bash, how do `continue` and `break` differ?
14. Where must `$?` be captured to know whether a per-element processing function failed?
15. Are PowerShell `foreach` and `ForEach-Object` the same syntax?
16. What is the role of `$_` inside `ForEach-Object`?
17. Why should object properties be used instead of parsing text tables from `Get-Process`?
18. Where should `Format-Table` be placed in a pipeline that still needs business data?
19. What is the benefit of iterating a hashtable with `GetEnumerator()`?
20. If deterministic key/value pair order is desired, what should you do?
21. When is `Get-Content -Raw` inappropriate?
22. Why is PowerShell's `1..0` not a zero-element list?
23. Why must `break` inside `ForEach-Object` be handled cautiously?
24. Does `ForEach-Object -Parallel` automatically guarantee output order and safety when writing to a shared file?
25. When one element fails while other elements continue processing, what does CI need to know?
26. Describe a minimal test covering an empty item, whitespace, a wildcard, and the name `-draft.txt`.

**Suggested answers:** (1) elements can contain text delimiters; (2) `@` keeps each element separate, `*` joins into one string when quoted; (3) 0 vs. 1; (4) `for x in "$@"`; (5) `ls` output is not a safe filename list; (6) may keep the literal pattern; (7) skip no-match while still accepting broken symlinks; (8) POSIX filenames cannot contain NUL but can contain LF; (9) literal backslashes and leading/trailing whitespace; (10) requires an extra condition to read the last line; (11) pipeline subshell scope; (12) count differs from highest index; (13) jump to next iteration vs. exit loop; (14) immediately after the failing call; (15) no, language statement vs. cmdlet; (16) current object; (17) objects retain properties and types; (18) at the very end when displaying; (19) iterates keys and values explicitly; (20) `[ordered]` or sorting; (21) when streaming large data; (22) range generates values; (23) pipeline script blocks have different semantics; (24) no; (25) aggregated status and entrypoint exit code; (26) verify iteration counts and that data values remain intact.

**Key takeaway:** iterating over lists means operating on **elements with explicit boundaries**, not "splitting a string on spaces". In Bash, use arrays, `"${array[@]}"`, and `"$@"`; for text use proper parsers, and for arbitrary POSIX filenames avoid splitting on LF. In PowerShell, choose `foreach` or `ForEach-Object` according to the object source and control-flow needs; keep typed data intact until serialization is truly required. Every loop iteration must have a clear error-checking, ordering, and side-effect policy so scripts remain safe and testable.

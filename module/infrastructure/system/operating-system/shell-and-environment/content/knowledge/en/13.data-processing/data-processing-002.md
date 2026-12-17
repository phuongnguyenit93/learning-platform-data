# Finding, Filtering, Selecting Columns, and Transforming Text

> **Chapter:** Data Processing
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice writing scripts, controlling processes, configuring PATH, and distinguishing Bash from PowerShell to automate tasks safely and verifiably.

A system generates thousands of log lines every day. You want to find connection errors, extract service names, count errors per service, or turn the data into a small report. You can do those things directly in the terminal by **searching** (`grep`), **selecting columns** (`cut`), **transforming** (`sed`, `tr`), **filtering and computing by field** (`awk`), and then **sorting and aggregating** (`sort`, `uniq`).

However, a short pipeline is not automatically a correct pipeline: delimiters may appear inside data, headers may be treated as records, spaces may break paths, the exit code of an earlier command may be masked, and error logs may mix into data. This lesson moves from plain POSIX/Bash text processing to **object-based** PowerShell pipelines while building a workflow verifiable at every step.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **string searching**, **line filtering**, **field/column selection**, and **text transformation**, instead of using one command for every problem.
2. Use `grep -F`, `grep -E`, `grep -v`, `grep -n`, `grep -c`, and check exit codes properly.
3. Use `cut -d -f` to select columns from simply delimited data and understand its limitations on real CSV data.
4. Use `sed` to select line ranges, perform substitutions, and transform text streams without modifying the original file by default.
5. Use `awk` to filter records by column values, create new columns, compute sums, and group data.
6. Combine `sort`, `uniq`, `tr`, `head`, `wc`, and pipelines to aggregate data in an auditable way.
7. Distinguish **data** on stdout, **diagnostics** on stderr, and **exit codes** of each stage.
8. Choose appropriate tools for TSV, character-delimited text, quoted CSV, JSON, and data containing Unicode characters.
9. Perform equivalent operations in PowerShell using `Select-String`, `Where-Object`, `Select-Object`, `Import-Csv`, and `Export-Csv`.
10. Avoid errors related to quoting, regex injection, pipelines, locale, encoding, and file overwriting.

## 2. The Stream-Based Data Processing Model

A workflow usually consists of several small steps, each addressing a specific requirement:

```mermaid
flowchart LR
    A["Log file or stdin"] --> B["Find / filter lines"]
    B --> C["Split and select fields"]
    C --> D["Transform values"]
    D --> E["Sort / count / aggregate"]
    E --> F["stdout or report file"]
    B -.-> G["stderr: error messages"]
    C -.-> G
    D -.-> G
    E -.-> G
```

In a POSIX shell, the `|` operator typically connects **stdout** of the command on the left to **stdin** of the command on the right. For example:

```sh
grep -F '|ERROR|' events.psv | cut -d '|' -f 3
```

The flow above:

1. `grep` outputs only lines containing the literal string `|ERROR|` to stdout.
2. `cut` reads those lines from stdin.
3. `cut` selects the third field, using `|` as the delimiter.
4. The result can be printed to the terminal, piped to another command, or redirected to a file.

This is a **line-based text** pipeline. It is not a general-purpose CSV/JSON parser and does not automatically validate the structure of every record.

## 3. Preparing a Small, Reproducible Dataset

To follow all examples, use a file with four columns: `timestamp`, `level`, `service`, `message`. Columns are separated by the `|` character. We call this simple **PSV** (*pipe-separated values*) data; in this example, field values **do not contain the `|` character**.

To avoid overwriting user files, run the following setup snippet in a practice directory. It stops if `./text-processing-lab` already exists, rather than overwriting old data:

```sh
#!/bin/sh

lab='./text-processing-lab'

if ! mkdir "$lab"; then
    printf 'Khong tao duoc thu muc moi: %s\n' "$lab" >&2
    exit 1
fi

cat > "$lab/events.psv" <<'EOF'
timestamp|level|service|message
2026-12-01T09:00:00Z|INFO|api|Request started
2026-12-01T09:00:01Z|WARN|api|Latency above threshold
2026-12-01T09:00:02Z|ERROR|db|Connection refused
2026-12-01T09:00:03Z|INFO|auth|Login ok
2026-12-01T09:00:04Z|ERROR|auth|Invalid token
2026-12-01T09:00:05Z|INFO|api|Request completed
2026-12-01T09:00:06Z|WARN|db|Connection pool busy
2026-12-01T09:00:07Z|ERROR|api|Upstream timeout
EOF

printf 'Da tao: %s\n' "$lab/events.psv"
```

The `<<'EOF'` pair keeps the here-document body literal, without variable expansion in the sample data. Subsequent sections assume commands are run **from the parent directory of `text-processing-lab`** and use:

```sh
file='./text-processing-lab/events.psv'
```

The data has **one header line and eight event lines**. Among them are three `INFO` lines, two `WARN` lines, and three `ERROR` lines; service `api` appears four times, `db` twice, and `auth` twice.

> **Scope of the example:** This is a simply delimited format for learning command-line tools. Do not infer that it is equivalent to standard CSV with quoted fields, delimiters inside values, newlines inside fields, or complex escaping rules.

## 4. Searching Literal Strings with `grep -F`

The `grep` command reads each line and prints those matching the search condition. When you need to search for an **exact literal character string**, rather than a regular expression, choose `-F` (*fixed strings*).

```sh
file='./text-processing-lab/events.psv'

grep -F '|ERROR|' "$file"
```

Output:

```text
2026-12-01T09:00:02Z|ERROR|db|Connection refused
2026-12-01T09:00:04Z|ERROR|auth|Invalid token
2026-12-01T09:00:07Z|ERROR|api|Upstream timeout
```

The `|` in `grep -F` is a literal character, not a regex operator. Choosing the pattern `|ERROR|` avoids accidentally matching messages that contain the word `ERROR` inside the `message` column, **provided the data follows the sample format**.

### Distinguishing `grep` Regex and Fixed Strings

```sh
# Search for a literal string:
grep -F 'Connection refused' "$file"

# Search with basic regex:
grep 'Connection.*' "$file"

# Search with extended regex:
grep -E 'Connection (refused|pool)' "$file"
```

- `grep -F` treats the pattern as a literal character string.
- Default `grep` typically uses **Basic Regular Expressions (BRE)**.
- `grep -E` uses **Extended Regular Expressions (ERE)** with constructs such as `(...)` and `|`.

If the search input comes from a user and is intended as **plain text**, use `grep -F` to avoid characters like `.`, `*`, and `[` being interpreted as regex.

### If the Pattern Starts with `-`

Use `-e` to declare that the following argument is the **search pattern**, even when it starts with `-`:

```sh
needle='-flag'

grep -F -e "$needle" "$file"
```

Quoting `"$needle"` protects spaces and globs in the variable at the shell layer. Depending on the use case, you still need to bound pattern size and control the amount of data searched.

## 5. Common `grep` Options

| Syntax | Purpose | Notes |
| --- | --- | --- |
| `grep -F 'text' file` | Literal search. | Does not interpret regex metacharacters. |
| `grep -i 'error' file` | Case-insensitive. | Matching details may depend on locale. |
| `grep -n 'error' file` | Show line numbers. | Line numbers count from the input file. |
| `grep -v 'DEBUG' file` | Select **non-matching** lines. | Useful for excluding records. |
| `grep -c 'ERROR' file` | Count **matching lines**. | Not the number of word occurrences within a line. |
| `grep -q 'ERROR' file` | Check whether a match exists, without printing results. | Check exit status rules, especially when I/O errors occur. |
| `grep -E 'a|b' file` | Use ERE. | The `|` acts as a regex operator when unescaped. |
| `grep -F -e "$term" file` | Search user-supplied strings. | Safer than interpolating variables into regex when literal search is needed. |

Example:

```sh
file='./text-processing-lab/events.psv'

grep -nF '|WARN|' "$file"
grep -cF '|ERROR|' "$file"
grep -vF '|INFO|' "$file"
```

With the sample data, `grep -cF '|ERROR|'` prints `3`. The command `grep -vF '|INFO|'` still keeps the **header line**, because the header does not contain `|INFO|`; that is something to keep in mind when processing tabular data.

### Filtering by Column Value Instead of Searching Full-Line Text

`grep -F '|ERROR|'` fits simple patterns. When you need an exact condition on a specific column, especially if the message column could also contain the word `ERROR`, `awk` or a format parser is clearer:

```sh
awk -F '[|]' 'NR > 1 && $2 == "ERROR" { print }' "$file"
```

Here `$2` is the `level` column, not an arbitrary substring anywhere in the line.

## 6. `grep` Exit Codes: Match, No Match, and Error

In standard usage, `grep` distinguishes:

| State | Common exit status |
| --- | --- |
| At least one matching line and no fatal error | `0` |
| No matching lines | `1` |
| File read, syntax, or environment error | Value greater than `1` (usually `2`) |

This is one reason “no data found” is **different** from “program failed”. Explicit check:

```sh
file='./text-processing-lab/events.psv'

grep -F '|ERROR|' "$file" > /dev/null
status=$?

case "$status" in
    0)
        printf 'Co ban ghi ERROR\n'
        ;;
    1)
        printf 'Khong co ban ghi ERROR\n'
        ;;
    *)
        printf 'Loi khi tim kiem (status=%s)\n' "$status" >&2
        exit "$status"
        ;;
esac
```

Save `$?` **immediately after the command being checked**, before running `printf` or any other command.

`grep -q` is convenient for checking existence, but has rules where it may return success as soon as a match is found even if a read error occurs elsewhere. If the task requires full I/O error diagnostics, do not assume `-q` is the only choice.

## 7. Simple Column Selection with `cut`

When data has a single fixed delimiter and no complex quoting, `cut -d` and `-f` select fields very quickly.

```sh
file='./text-processing-lab/events.psv'

# Column 2 = level, column 3 = service.
cut -d '|' -f 2,3 "$file"
```

Beginning of output:

```text
level|service
INFO|api
WARN|api
ERROR|db
INFO|auth
```

Explanation:

- `-d '|'` sets the field delimiter to the `|` character.
- `-f 2,3` selects the second and third fields.
- `cut` by default preserves the field order as positioned in the line; it is **not a general-purpose tool for arbitrarily reordering columns**.
- The header line is also processed like a normal line.

### Selecting One Column or a Range of Columns

```sh
# Only service name.
cut -d '|' -f 3 "$file"

# From column 3 onward, useful when the remainder may contain the delimiter.
cut -d '|' -f 3- "$file"

# Strip header with sed before selecting column.
sed '1d' "$file" | cut -d '|' -f 3
```

`cut` operates on **character-delimited structure**. If there is a message `Request | retry`, the message field will be split further on `|` and the column count changes. In that case, you must check whether the format supports escaping or choose an appropriate parser.

### Data Without the Delimiter

For a line without `|`, `cut -d '|' -f 3` may print the whole line by default; do not treat that as “a verified third column”. Some versions of `cut` have `-s` to suppress lines without the delimiter; still, you should validate line structure before analyzing critical data.

## 8. `cut -c`, `cut -b`, and Unicode Issues

Besides selecting **fields**, `cut` also has:

- `-b`: select **byte** positions.
- `-c`: select **character** positions according to rules/locale/implementation.

```sh
printf '%s\n' 'abcdef' | cut -b 1-3
printf '%s\n' 'abcdef' | cut -c 4-6
```

The outputs are `abc` and `def` respectively.

With UTF-8 Vietnamese text, an accented character can occupy **multiple bytes**. Using `cut -b` to slice between the bytes of one character can produce invalid UTF-8 output. The ability to distinguish `-c` and `-b` for multi-byte characters also depends on the actual tool and locale. When proper Unicode handling by **grapheme cluster** is needed (for example, one displayed character composed of multiple code points), `cut` is not a universal solution.

**Practical rule:** To select **logical** columns, prefer formats with explicit delimiters or structural parsers; do not slice strings by byte when data contains Unicode and the requirement is “number of visible characters”.

## 9. `sed`: Selecting Lines and Transforming a Text Stream

`sed` is a *stream editor*: it reads each text record, applies transformation commands, and writes the result to stdout. By default, `sed` **does not modify the original file** when invoked as:

```sh
file='./text-processing-lab/events.psv'

sed '1d' "$file"
```

The `1d` command deletes the **first line in the output**, thereby skipping the header. `events.psv` itself remains unchanged.

### Printing Only a Line Range

```sh
# -n: suppress default printing; p: explicitly print.
sed -n '2,5p' "$file"
```

The output consists of lines 2, 3, 4, and 5 of the file, i.e., the first four events without the header.

### Substituting Text

```sh
# Print preview: replace "timeout" with "TIMEOUT".
sed 's/timeout/TIMEOUT/g' "$file"
```

The `s/old/new/g` command replaces all matches **on each line**. It does not overwrite the source data; only the output is changed. If you want to select a line and then transform it:

```sh
sed -n '/|ERROR|/s/timeout/TIMEOUT/gp' "$file"
```

However, the pattern in the example is a `sed` regex pattern, not `grep -F`; characters with regex meaning must be accounted for when variables come from external input.

### Is `sed -i` POSIX?

Do not treat `sed -i` as universal POSIX syntax. GNU sed and BSD/macOS sed differ in their in-place backup syntax. For critical tasks, a safer approach is:

1. Generate new output into a **temporary file in a controlled directory**.
2. Verify that the command succeeded and the data is correct.
3. Replace the target file only after verification, with appropriate backup, permissions, and file-replacement policies.

Do not redirect reading and writing to the **same file** via `sed ... "$file" > "$file"`: the shell may truncate the destination **before sed reads it**, causing content loss.

## 10. `tr`: Translating Individual Characters and Simple Normalization

`tr` reads **stdin**, transforms characters according to specified sets, and writes to stdout. It is suitable for case conversion or simple character replacement tasks:

```sh
printf 'hello world\n' | tr '[:lower:]' '[:upper:]'
```

Output:

```text
HELLO WORLD
```

Example replacing `:` with `|`:

```sh
printf 'alpha:beta:gamma\n' | tr ':' '|'
```

Output is `alpha|beta|gamma`.

Some common usages:

| Syntax | Purpose |
| --- | --- |
| `tr '[:lower:]' '[:upper:]'` | Convert lowercase to uppercase per appropriate locale. |
| `tr -d '\r'` | Delete carriage return bytes/characters in simple text data; consider actual data carefully. |
| `tr -s ' '` | Squeeze consecutive spaces into a single space. |
| `tr ':' '|'` | Change one delimiter character to another. |

**Limitations:** `tr` does not understand rows, columns, CSV quoting, or JSON structure. Replacing every `,` with `|` in CSV can corrupt data if commas appear inside a quoted field. Unicode case conversion also depends on the environment and does not replace dedicated Unicode libraries.

## 11. `awk`: A Powerful Tool for Filtering and Processing by Column

When you need to check **a specific column's value**, reorder columns, or compute counts, `awk` is often more suitable than chaining multiple `grep`/`cut` calls.

The sample data is delimited by `|`; `awk -F` takes a **regular expression** to define the delimiter. To specify a literal pipe character, use the character class `[|]`:

```sh
file='./text-processing-lab/events.psv'

awk -F '[|]' 'NR > 1 && $2 == "ERROR" { print $3, $4 }' "$file"
```

Output:

```text
db Connection refused
auth Invalid token
api Upstream timeout
```

Symbols to understand:

| `awk` symbol | Meaning |
| --- | --- |
| `-F '[|]'` | Split fields based on literal `|`. |
| `$0` | The entire current record. |
| `$1`, `$2`, `$3` | Values of the first, second, and third fields. |
| `NF` | Number of fields in the current record. |
| `NR` | Number of records/lines read from the start of the input stream. |
| `FNR` | Record number in the **current file**; differs from `NR` when reading multiple files. |
| `BEGIN { ... }` | Block run before processing any records. |
| `END { ... }` | Block run after finishing reading input. |
| `print` | Print output. |
| `printf` | Formatted print; does not automatically add a newline unless specified in the format. |

`NR > 1` skips the header of the **first file**. If reading multiple files that each have a header, use a condition such as `FNR > 1` to skip each file's header.

### Why Not Use `grep ERROR | cut ...` for Everything?

Chaining `grep` then `cut` filters across the **entire line**, unable to guarantee that the word `ERROR` only appears in the `level` column. With `awk`, the condition `$2 == "ERROR"` directly expresses the business rule. When data has quoting or complex structure, even `awk -F` has limitations and needs a proper parser.

## 12. Selecting and Reordering Columns with `awk`

`cut` is suitable for selecting fields while keeping their existing order. With `awk`, you can produce output with a new column order and format:

```sh
file='./text-processing-lab/events.psv'

awk -F '[|]' '
BEGIN {
    OFS = "|"
}
NR == 1 {
    print "service", "level", "timestamp"
    next
}
{
    print $3, $2, $1
}
' "$file"
```

Beginning of output:

```text
service|level|timestamp
api|INFO|2026-12-01T09:00:00Z
api|WARN|2026-12-01T09:00:01Z
db|ERROR|2026-12-01T09:00:02Z
```

- `OFS` is the **Output Field Separator**; by default it is usually a space.
- `print $3, $2, $1` prints in the desired order and inserts `OFS` between values.
- `NR == 1` prints the new header and `next` skips the data record block.

If you write `print $3 "|" $2 "|" $1`, you are concatenating strings manually. Using `OFS` is cleaner when there are many columns.

### Creating a New Column

Example adding a column that flags error records:

```sh
awk -F '[|]' '
BEGIN { OFS = "|" }
NR == 1 {
    print $0, "is_error"
    next
}
{
    is_error = ($2 == "ERROR") ? 1 : 0
    print $0, is_error
}
' "$file"
```

The ternary expression `condition ? true_value : false_value` returns `1` if level is `ERROR`, and `0` otherwise. Notice `$0` prints the entire original record, and then `OFS` is inserted before the new column.

## 13. Filtering with Compound Conditions in `awk`

When combining multiple conditions, writing the expression directly in `awk` is usually clear:

```sh
# Only errors belonging to the api service.
awk -F '[|]' '
NR > 1 && $2 == "ERROR" && $3 == "api" {
    print $1, $4
}
' "$file"
```

Output:

```text
2026-12-01T09:00:07Z Upstream timeout
```

### String Comparison and Regex in awk

```sh
# Exact comparison on the level column:
awk -F '[|]' 'NR > 1 && $2 == "WARN" { print }' "$file"

# Regex match in the message column:
awk -F '[|]' 'NR > 1 && $4 ~ /Connection/ { print }' "$file"
```

`==` is string value comparison (in this condition), while `~ /Connection/` checks regex matching. For strings originating from users, clearly distinguish whether they enter a **literal** or a **regex**; do not carelessly concatenate untrusted values into `awk` code:

```text
# UNSAFE / ERROR-PRONE PATTERN — DO NOT USE:
awk '$3 == "'$USER_VALUE'" { print }' events.psv
```

If you need to use a validated value that does not contain characters with escape meaning, you can pass it via `-v`:

```sh
service='api'
awk -F '[|]' -v target="$service" '
NR > 1 && $3 == target { print }
' "$file"
```

Depending on the awk version, `-v` may interpret escape sequences such as `\n` and `\t`; it is **not an intact binary transport mechanism**. For arbitrary data, select an explicit data-passing protocol or appropriate parser.

## 14. Counting Records and Aggregating by Group

A major strength of `awk` is incrementing counters per key value:

```sh
awk -F '[|]' '
NR > 1 {
    count[$2]++
}
END {
    for (level in count) {
        print level, count[level]
    }
}
' "$file" | LC_ALL=C sort
```

Expected output:

```text
ERROR 3
INFO 3
WARN 2
```

Explanation:

- `count[$2]++` increments the line count per `level` column value.
- The associative array `count` has keys `"ERROR"`, `"INFO"`, `"WARN"`.
- Iteration order over an `awk` associative array **is not guaranteed**; therefore use `sort` if stable output is needed.
- `LC_ALL=C sort` sets the sorting locale for **that single sort command**, without modifying the entire shell environment.

### Counting by Service

```sh
awk -F '[|]' '
NR > 1 { count[$3]++ }
END {
    for (service in count) {
        print service, count[service]
    }
}
' "$file" | LC_ALL=C sort
```

Output:

```text
api 4
auth 2
db 2
```

When merely counting lines, you do not necessarily need `grep | wc -l`; a single counting pass in `awk` often avoids spawning multiple processes and expresses column conditions accurately.

## 15. `sort` and `uniq`: Sort First, Then Collapse Duplicates

`sort` sorts lines. `uniq` typically collapses only **adjacent duplicate lines**, so to count all identical values in an unsorted dataset, you must sort first:

```sh
sed '1d' "$file" |
    cut -d '|' -f 3 |
    LC_ALL=C sort |
    uniq -c
```

The output may have leading padding spaces:

```text
      4 api
      2 auth
      2 db
```

**If you omit `sort`**, non-contiguous occurrences of `api` in the sample data will not be grouped into a single count.

Common operations:

| Syntax | Purpose |
| --- | --- |
| `sort file` | Sort lines according to default locale rules. |
| `LC_ALL=C sort` | Sort according to the C locale rules, convenient for reproducible simple byte/ASCII results. |
| `sort -u file` | Sort and remove duplicate lines. |
| `uniq -c` | Count **adjacent** groups of identical lines. |
| `sort -n` | Sort by numeric value, different from lexicographical sort. |
| `sort -r` | Reverse sort order. |
| `sort -t '|' -k 2,2` | Use `|` as delimiter and choose the second field as sort key. |

### Do Not Sort the Header Like a Record

If you want to sort data by `level`, skip the header or handle it separately:

```sh
sed '1d' "$file" | LC_ALL=C sort -t '|' -k 2,2
```

If the requirement is to put the header back at the top of the report, print the header separately and then concatenate the sorted result — do not pass an arbitrary header into the same sort expecting it to naturally land at the top.

## 16. `wc`, `head`, `tail`, and Understanding “Counting”

Several small commands are very useful for inspecting data before writing a long pipeline:

```sh
# Number of lines in the file, including header.
wc -l < "$file"

# First five lines (including header).
head -n 5 "$file"

# Last three lines.
tail -n 3 "$file"
```

With the sample file and full trailing newline, `wc -l < "$file"` prints `9`, not `8`, because **the header is also a line**.

By POSIX rules, `wc -l` counts **newline characters**, which does not necessarily equal the logical record count if the last line does not end with a newline. In real data, to count records after the header you can use:

```sh
awk 'NR > 1 { count++ } END { print count + 0 }' "$file"
```

The output is `8`. Using `count + 0` ensures that when there are no data rows, `0` is printed instead of an empty string.

**Caution with pipelines containing `head`:** Once `head` has read enough lines, it may close the read end of the pipe. The producer process on the left may receive `SIGPIPE` or an unusual exit status; that is not necessarily a data error. For tasks requiring full source status verification, do not inspect only the exit status of `head`.

## 17. Building a Pipeline from Small Steps

Goal: **find error events, extract service names, and count errors per service**.

### Step 1 — Find Lines with Level ERROR

```sh
grep -F '|ERROR|' "$file"
```

In the sample dataset: three lines.

### Step 2 — Select Service Name

```sh
grep -F '|ERROR|' "$file" |
    cut -d '|' -f 3
```

Output:

```text
db
auth
api
```

### Step 3 — Sort

```sh
grep -F '|ERROR|' "$file" |
    cut -d '|' -f 3 |
    LC_ALL=C sort
```

Output:

```text
api
auth
db
```

### Step 4 — Count by Service

```sh
grep -F '|ERROR|' "$file" |
    cut -d '|' -f 3 |
    LC_ALL=C sort |
    uniq -c
```

Output:

```text
      1 api
      1 auth
      1 db
```

This pipeline works for simply formatted sample data. However, `grep` searches the entire line and `cut` does not parse standard CSV. If the requirement is that the `level` column must **equal `ERROR` exactly**, the `awk` version expresses the intent more clearly:

```sh
awk -F '[|]' '
NR > 1 && $2 == "ERROR" {
    count[$3]++
}
END {
    for (service in count) {
        print service, count[service]
    }
}
' "$file" | LC_ALL=C sort
```

Output:

```text
api 1
auth 1
db 1
```

## 18. Transforming the `message` Column Without Modifying the Original File

Goal: normalize messages containing the word `timeout` to uppercase so readers spot them easily, applying only to the `message` column.

One approach with `awk`:

```sh
awk -F '[|]' '
BEGIN { OFS = "|" }
NR == 1 {
    print
    next
}
{
    gsub(/timeout/, "TIMEOUT", $4)
    print $1, $2, $3, $4
}
' "$file"
```

`gsub` replaces every regex match in the specified variable/string; here `$4` is the message. The line with `Upstream timeout` becomes `Upstream TIMEOUT`. Other lines are printed across all four columns.

**Design limitation:** If a record has more than four columns because the message contains `|`, the snippet above will not automatically rejoin the extra parts. Do not use it on data not guaranteed to follow the schema.

### Using `sed` When Only Full-Line Substitution Is Needed

```sh
sed 's/timeout/TIMEOUT/g' "$file"
```

This is a shorter approach when the requirement does not depend on columns. Although this works for the sample file, you must check whether replacing **every occurrence** fits the business requirement.

## 19. Validating Data Structure Before Computing

For a reliable pipeline, the first step should detect malformed records. With the sample format specifying **exactly four fields, with no `|` inside fields**, you can validate:

```sh
awk -F '[|]' '
NF != 4 {
    printf "Bad row %d: found %d fields\n", NR, NF
    invalid = 1
}
END {
    exit invalid
}
' "$file" >&2

status=$?
if [ "$status" -ne 0 ]; then
    printf 'Du lieu khong dung dinh dang\n' >&2
    exit "$status"
fi
```

Here:

- `NF != 4` detects lines missing or having extra delimiters.
- `awk`'s `printf` emits the message; the outer `>&2` redirects **stdout of the entire awk command** to stderr to report errors.
- `END { exit invalid }` returns `0` if there are no errors, and `1` if errors occurred in this simple case.
- Do not use `grep` or `cut` to assume a file always has a fixed number of fields without verifying.

Checking field count is **not enough** to guarantee business validity. For example, a line with four fields but `level=OTHER` or an invalid timestamp still requires separate validation checks.

### Validating the Header

```sh
first_line=$(sed -n '1p' "$file")

if [ "$first_line" != 'timestamp|level|service|message' ]; then
    printf 'Header khong dung\n' >&2
    exit 2
fi
```

Command substitution strips the trailing newline from the result; for a simple single-line text header, this is appropriate. For binary data or arbitrary filenames, command substitution is not an intact transport mechanism.

## 20. Distinguishing Real CSV from “Delimiter-Separated Strings”

A CSV row can contain commas **inside double quotes**:

```csv
id,name,comment
1,"Lan, Nguyen","Need review"
2,Minh,"Done"
```

If you run:

```sh
cut -d ',' -f 2
```

on this CSV file, you will not extract the `name` column of the first record correctly: `cut` does not understand commas inside double quotes according to CSV rules.

Real CSV data may contain:

- Commas, semicolons, or custom delimiters **inside a quoted field**.
- Escaped quotes by doubling them: `""`.
- Newlines inside quoted fields.
- Encoding rules, BOM markers, and header rows.
- Empty fields or `NULL` values per system-specific conventions.

Therefore:

| Data type | Usually reasonable choice |
| --- | --- |
| Plain logs, one record per line, text search | `grep`, `sed`, `awk` |
| Simple TSV, no tabs inside fields | `cut -f`, `awk -F '\t'` with compatibility checks |
| Self-designed PSV, guaranteed no `|` inside fields | `cut -d '|'`, `awk -F '[|]'` |
| Standard quoted CSV | A CSV parser such as `Import-Csv` in PowerShell or a dedicated CSV library |
| JSON / JSON Lines | Appropriate JSON parser, e.g., `ConvertFrom-Json` or dedicated tooling |
| Binary data | Byte APIs or native binary tools; do not pass through text pipelines |

**Do not use manual splitting to process data with complex schemas.** Data that “looks like a table” is not necessarily parseable by a single delimiter.

## 21. Newlines, CRLF, Encoding, and Locale

POSIX utilities usually process data as **lines**. In practice, several differences easily cause bugs:

1. **LF** is the common line terminator on Unix.
2. **CRLF** is common in Windows files; the `CR` character may remain in the last field when POSIX tools split only on `LF`.
3. **UTF-8** has multi-byte characters; `cut -b` or tools in an unsuitable locale may mishandle “visible characters”.
4. **Locale** can affect regex character classes, case comparison, and `sort` ordering.
5. **BOM** at the beginning of a file can cause the first column name or comparison strings to fail to match.

For example, when a CRLF file is read in an environment that treats only LF as a line break, the last column `message` may end with a carriage return. The condition `$4 == "Upstream timeout"` may then fail to match even though the screen display looks identical.

### Reproducible Sorting for Simple ASCII Data

```sh
LC_ALL=C sort
```

sets the `C` locale only for the `sort` command when specified before the command. This keeps output stable in practice exercises, but is **not** a linguistic solution for sorting Vietnamese. If proper Vietnamese ordering per linguistic and Unicode rules is required, use a dedicated collation library or mechanism.

### Do Not Alter Bytes If You Only Want Text Search

Using `tr -d '\r'` to normalize CRLF can be useful for simple text logs, but deleting all CRs can alter data content if CR is allowed inside a field. Understand the format before normalizing.

## 22. Shell, Variables, and Quoting When Composing Pipelines

Three fundamental rules:

**1. Quote paths and data variables.**

```sh
file='./text-processing-lab/events.psv'
grep -F '|ERROR|' "$file"
```

If the path contains spaces, `"$file"` remains a single argument. Do not write `grep ERROR $file` if `file` is supplied externally.

**2. Do not concatenate data into shell code using `eval`.**

```text
# UNSAFE — DO NOT RUN:
eval "grep $user_pattern $file"
```

User-supplied data may contain characters that a fresh parsing pass interprets as commands. Pass values as **quoted arguments**, using `grep -F -e "$user_pattern" "$file"` when literal search is required.

**3. Do not read a file by splitting on spaces if you want to preserve each line intact.**

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'Line=<%s>\n' "$line"
done < "$file"
```

`IFS=` prevents `read` from stripping leading/trailing spaces per field-splitting rules; `-r` preserves literal backslashes; the extra condition handles a final line without a newline. The `done < "$file"` form typically runs the loop in the current shell, unlike some pipelines that place the `while` loop in a subshell.

## 23. Exit Codes in Pipelines: Do Not Look Only at the Last Stage

In many POSIX shells, the exit status of a normal pipeline is the exit status of the **last command**. For example:

```sh
grep -F 'NOT_PRESENT' "$file" | cut -d '|' -f 3
printf 'Pipeline status: %s\n' "$?"
```

If `grep` finds no lines, it returns `1`, yet `cut` may read empty input and finish successfully with status `0`. Thus the final printed line may be `Pipeline status: 0`. This does **not** prove the first command found any matches.

Bash can enable `set -o pipefail` to change how pipeline status is computed, but **this is not guaranteed to exist in every POSIX `sh`**. `pipefail` also does not automatically distinguish “no matching lines” from an “I/O error” by business logic.

### Checking Stages Separately in POSIX sh

```sh
file='./text-processing-lab/events.psv'

# Illustrates logic only; intermediate output can be handled separately.
if grep -F '|ERROR|' "$file" > /dev/null; then
    printf 'Found at least one error record\n'
else
    status=$?
    if [ "$status" -eq 1 ]; then
        printf 'No matching error record\n'
    else
        printf 'Search failed: %s\n' "$status" >&2
        exit "$status"
    fi
fi
```

In production workflows that must retain intermediate results, use a temporary file in a controlled directory and check each step before passing data to the next step. If **high reliability** is needed, do not merely write a long pipeline and trust the final command's status.

## 24. PowerShell: Filtering **Text Lines** with `Select-String`

PowerShell has the `Select-String` cmdlet with an idea close to `grep`, but its output is typically **`MatchInfo` objects**, not plain text.

```powershell
$file = './text-processing-lab/events.psv'

Select-String -Path $file -Pattern '|ERROR|' -SimpleMatch
```

`-SimpleMatch` requests a literal search, avoiding interpreting `|` as a regex operator. To extract only the **matched line content**:

```powershell
Select-String -Path $file -Pattern '|ERROR|' -SimpleMatch |
    Select-Object -ExpandProperty Line
```

The output consists of the three `ERROR` lines, matching the `grep -F` result. If you need the location or filename of a match, the `MatchInfo` object also contains properties such as `LineNumber`, `Path`, and `Matches` depending on how it is invoked.

### Using `Where-Object` with Text Strings

```powershell
Get-Content -LiteralPath $file |
    Where-Object { $_ -like '*|ERROR|*' }
```

Here:

- `Get-Content` reads text lines according to PowerShell's encoding rules.
- `$_` is the current value being evaluated in the pipeline.
- `-like` uses PowerShell wildcards, **not** POSIX regex.
- `*|ERROR|*` is a wildcard pattern containing literal `|`.

For regex, use `-match`; to compare a specific field accurately, parse the data into objects instead of searching the entire line.

## 25. PowerShell: Selecting Columns and Filtering Structured Records

Because the sample dataset has a header and fields separated by `|`, PowerShell can read it as CSV data using a custom delimiter, **provided the format complies with CSV parser rules**.

```powershell
$file = './text-processing-lab/events.psv'

$rows = Import-Csv -LiteralPath $file -Delimiter '|'

$rows |
    Where-Object { $_.level -eq 'ERROR' } |
    Select-Object timestamp, service, message
```

The result is three objects with `timestamp`, `service`, and `message` properties, not three text lines merely containing `|`.

### Difference Between Selecting Text Columns and Selecting Properties

| Requirement | POSIX/Bash | PowerShell |
| --- | --- | --- |
| Search literal in line | `grep -F '|ERROR|'` | `Select-String -SimpleMatch -Pattern '|ERROR|'` |
| Filter by `level` column | `awk -F '[|]' '$2=="ERROR"'` | `Where-Object { $_.level -eq 'ERROR' }` after `Import-Csv` |
| Select two columns | `cut -d '|' -f 2,3` | `Select-Object level, service` |
| Count records | `awk 'END{print NR}'` | `($rows | Measure-Object).Count` or `$rows.Count` when type is appropriate |
| Replace text in line | `sed 's/old/new/g'` | `-replace` operator with regex or `.Replace()` for literals |
| Export properly quoted CSV | Use a dedicated CSV parser/serializer | `Export-Csv -NoTypeInformation` |

**Important:** `Select-Object` selects **object properties**; it does not turn a string `"a|b|c"` into an object with columns `a`, `b`, `c`. The parse step (`Import-Csv`) provides the schema.

### Converting the Sample Dataset to Comma-Separated CSV

```powershell
$file = './text-processing-lab/events.psv'

Import-Csv -LiteralPath $file -Delimiter '|' |
    Where-Object { $_.level -eq 'ERROR' } |
    Select-Object timestamp, service, message |
    Export-Csv -LiteralPath './text-processing-lab/errors.csv' -NoTypeInformation
```

`Export-Csv` handles commas and quoting per the CSV format, which is far better than manual string concatenation. Default encoding/BOM of `Export-Csv` can differ between Windows PowerShell 5.1 and PowerShell 7; if the file is an interface to another program, encoding and newlines must be agreed upon in the requirements.

### Do Not Use `Format-Table` as a Structured Data Export Step

```powershell
$rows | Format-Table level, service
```

`Format-Table` produces presentation data for human readers. If you then `>` to a file, you save a **formatted text table**, not a CSV that can be reliably parsed back. To exchange data, use `Export-Csv`, `ConvertTo-Json`, or an appropriate serializer.

## 26. PowerShell: Transforming Values and Grouping by Column

PowerShell lets you create calculated properties when selecting data:

```powershell
$file = './text-processing-lab/events.psv'
$rows = Import-Csv -LiteralPath $file -Delimiter '|'

$rows |
    Select-Object timestamp, service, @{
        Name = 'is_error'
        Expression = { $_.level -eq 'ERROR' }
    }
```

The `is_error` property has a Boolean value (`True` or `False`) based on the `level` column.

### Counting by Level with Group-Object

```powershell
$rows |
    Group-Object -Property level |
    Sort-Object -Property Name |
    Select-Object Name, Count
```

The result has three groups: `ERROR = 3`, `INFO = 3`, `WARN = 2`. This groups **objects by property**, without needing to parse formatted output from `sort | uniq`.

### Literal String Transformation

For text data:

```powershell
$message = 'Upstream timeout'

# .Replace() replaces a literal string without regex.
$message.Replace('timeout', 'TIMEOUT')
```

If you use:

```powershell
$message -replace 'timeout', 'TIMEOUT'
```

PowerShell treats the search operand as **regex**. When the search value is user-supplied and intended as a literal, `.Replace()` or proper regex escaping expresses the intent more clearly.

## 27. Byte Streams vs. Object Streams When Using PowerShell

PowerShell pipelines between cmdlets **pass .NET objects**, rather than simply acting as a byte channel as POSIX pipelines typically do between native programs.

For example:

```powershell
Get-Process |
    Where-Object { $_.CPU -gt 0 } |
    Select-Object ProcessName, CPU
```

This command works with the numeric/nullable `CPU` property on process objects; there is no need to split text table columns by spaces.

Meanwhile in POSIX:

```sh
ps | grep ...
```

usually processes **formatted text** from `ps`; spacing in output and column layout can vary across platforms. In PowerShell tasks, prefer filtering objects **before** converting them to text.

### Caution When Using Native Tools in PowerShell

Native commands such as `grep.exe` or `sort.exe` are not identical to `Select-String`/`Sort-Object`. In PowerShell, `sort` is typically an alias for `Sort-Object`, not the Unix `sort` utility. `where` can also be an alias for `Where-Object`, different from `where.exe` on Windows.

To see which command is called:

```powershell
Get-Command sort -All
Get-Command Where-Object
```

On a machine with WSL/Git Bash, whether Unix tools exist and how stdout is decoded depend on the execution process. When binary byte processing is required, do not apply the text-splitting methods from this lesson.

## 28. A Practical Pipeline: Error Report by Service

Goal: output a report of **services and error counts** from `events.psv`, in a stable order. This can be solved in two ways.

### Approach A — POSIX sh with awk + sort

```sh
#!/bin/sh

file='./text-processing-lab/events.psv'

if [ ! -r "$file" ]; then
    printf 'Cannot read file: %s\n' "$file" >&2
    exit 1
fi

awk -F '[|]' '
NR == 1 { next }
$2 == "ERROR" {
    errors[$3]++
}
END {
    for (service in errors) {
        printf "%s|%d\n", service, errors[service]
    }
}
' "$file" | LC_ALL=C sort
```

Output:

```text
api|1
auth|1
db|1
```

This is a concise pipeline suitable for known sample data. However, if you need to **strictly catch read errors from awk**, you should not rely solely on the exit status of `sort` in a POSIX pipeline. You can split it into two steps via a controlled temporary file, checking `awk`'s status before sorting.

### Approach B — PowerShell with Objects

```powershell
$file = './text-processing-lab/events.psv'

Import-Csv -LiteralPath $file -Delimiter '|' |
    Where-Object { $_.level -eq 'ERROR' } |
    Group-Object -Property service |
    Sort-Object -Property Name |
    Select-Object @{Name='service';Expression={$_.Name}}, Count
```

With the sample data, the report also has `api 1`, `auth 1`, `db 1`. If you need to write to a CSV file, pipe to `Export-Csv` instead of using `Format-Table` as intermediate data.

**No single tool is always best.** If the source is plain text logs, POSIX tools are concise and easy to compose. If the source is data with clear columns or PowerShell cmdlets already returning objects, property-based processing typically reduces manual string parsing.

## 29. Checking Correctness, Performance, and Reproducibility

When a command works on 8 sample rows, it is not guaranteed to be right for 8 million rows. Consider:

### Memory Limits

- `grep`, `sed`, `cut`, `tr`, many `awk` expressions, and `read` loops can stream without holding the whole file.
- `sort` must organize data to sort it and may use memory/temporary files; its cost differs from simple filtering.
- `awk` grouping by key must store counters for encountered keys; a very large number of keys can consume significant memory.
- `Get-Content` in a pipeline can process sequentially, whereas `$rows = Import-Csv ...` usually holds all objects in a variable; consider data scale.

### Result Stability

- Use an explicit locale when reproducible ASCII `sort` ordering is desired.
- Do not rely on the iteration order of `awk` associative arrays.
- Do not assume `uniq` collapses non-adjacent records.
- Specify handling for headers, final lines without newlines, CRLF, BOM, and empty fields.
- Have a plan for handling bad files, duplicate filenames, untrusted paths, and non-zero exit codes.

### Testing Edge Cases

| Case | What to check |
| --- | --- |
| File with only a header | Count should be `0`, not a confusing empty string. |
| No ERROR lines | `grep` has status `1`; does business logic treat this as normal? |
| `message` column contains delimiter | Does the parser still distinguish fields correctly? |
| Final line missing newline | Do `wc -l` and `read` count/read the same way? |
| Filename contains spaces | Are all path variables quoted? |
| Search string starts with `-` or contains `*` | Are `-e` and `-F` used when searching literally? |
| Vietnamese text | Do the tool and locale handle Unicode as required? |
| First pipeline stage fails, last succeeds | Is the upstream error status missed? |
| Target file already exists | Can `>` redirection truncate old data? |

## 30. Common Mistakes

| Mistake | Consequence | Better approach |
| --- | --- | --- |
| `grep "$user_text"` when intending literal search | Regex characters can change search meaning. | `grep -F -e "$user_text"` |
| `cut -d ','` to parse CSV with quoted fields | Columns containing commas are split wrongly. | Use a CSV parser. |
| `grep ERROR | cut ...` to filter strictly on level column | May match `ERROR` in message column. | `awk -F '[|]' '$2=="ERROR"'` or a table parser. |
| `uniq -c` on unsorted data | Only collapses adjacent duplicate lines. | `sort | uniq -c` or key-based counter. |
| `sed ... "$file" > "$file"` | Shell truncates file before sed reads it. | Write new temp file, verify, then replace cleanly. |
| Using `tr` as a CSV parser | Does not understand quoting or column structure. | Format-appropriate parser. |
| Using `cut -b` to extract Vietnamese characters | May split in the middle of UTF-8 bytes. | Use Unicode-aware tools matching character requirements. |
| Not skipping header before aggregating | Header is counted as a data record. | Skip or handle header separately. |
| Not checking exit codes before using output | Intermediate file may be missing or wrong. | Check status, stderr, and schema. |
| Using `eval` with user-supplied search patterns | Data gets re-parsed as shell commands. | Pass data via quoted arguments. |
| Using `Format-Table > result.csv` in PowerShell | Saves a text table, not valid CSV. | `Export-Csv`. |
| Treating `Select-String` as returning plain strings | Downstream pipeline receives `MatchInfo` instead of String. | `Select-Object -ExpandProperty Line` when text is needed. |
| Assuming PowerShell `sort` is Unix `sort` | May invoke the `Sort-Object` alias. | Check `Get-Command`, use the tool appropriate to the language. |

## 31. Practice Exercises

### Exercise 1 — Find ERROR

**Requirement:** From `events.psv`, print all lines containing `|ERROR|` literally.

**Suggested answer:**

```sh
file='./text-processing-lab/events.psv'
grep -F '|ERROR|' "$file"
```

The output has three lines.

### Exercise 2 — Case-Insensitive Search

**Requirement:** Find lines containing `connection` regardless of case.

**Suggested answer:**

```sh
grep -iF 'connection' "$file"
```

On the sample data, the output includes `Connection refused` and `Connection pool busy`. With Unicode, case-matching rules also depend on locale.

### Exercise 3 — Select Columns

**Requirement:** Select the `level` and `service` columns in their original order, using `|` as the delimiter.

**Suggested answer:**

```sh
cut -d '|' -f 2,3 "$file"
```

The output includes the header `level|service`. To skip the header, add a `sed '1d'` step.

### Exercise 4 — Filter Exactly by Column

**Requirement:** Print `timestamp` and `message` for records with `level` equal to `WARN`.

**Suggested answer:**

```sh
awk -F '[|]' 'NR > 1 && $2 == "WARN" { print $1, $4 }' "$file"
```

There are two lines corresponding to the warning events from `api` and `db`.

### Exercise 5 — Aggregate Errors by Service

**Requirement:** Count errors by `service` and print sorted by service name.

**Suggested answer:**

```sh
awk -F '[|]' '
NR > 1 && $2 == "ERROR" { count[$3]++ }
END { for (service in count) print service, count[service] }
' "$file" | LC_ALL=C sort
```

The output includes `api 1`, `auth 1`, `db 1`.

### Exercise 6 — When Is `uniq` Not Yet Correct?

**Requirement:** Explain why `cut -d '|' -f 3 "$file" | uniq -c` may not give exact occurrence counts for each service.

**Suggested answer:** Rows with the same service are not contiguous; `uniq` only collapses **adjacent** duplicate lines. You need to remove the header and sort first:

```sh
sed '1d' "$file" | cut -d '|' -f 3 | LC_ALL=C sort | uniq -c
```

### Exercise 7 — Substitute Without Modifying Source File

**Requirement:** Preview changing every `timeout` to `TIMEOUT` without writing to `events.psv`.

**Suggested answer:**

```sh
sed 's/timeout/TIMEOUT/g' "$file"
```

`sed` prints the transformed output to stdout; the source file is unchanged.

### Exercise 8 — grep Exit Code

**Requirement:** `grep` returns status `1` when no lines match. Should you immediately report an infrastructure error?

**Suggested answer:** Not necessarily. `1` means no matching lines were found, which may be a valid business outcome. You need to distinguish `0` (match), `1` (no match), and I/O/syntax error statuses, and check `$?` immediately after `grep`.

### Exercise 9 — CSV with Commas Inside Data

**Requirement:** With row `1,"Lan, Nguyen","Need review"`, why does `cut -d ',' -f 2` fail to read the name column properly?

**Suggested answer:** Because the comma in `"Lan, Nguyen"` is **part of a quoted field** under CSV rules; `cut` does not understand those rules. Use a CSV parser.

### Exercise 10 — Filter Objects in PowerShell

**Requirement:** Read the sample file in PowerShell, select rows with `level=ERROR`, and output columns `timestamp`, `service`, and `message` as objects.

**Suggested answer:**

```powershell
Import-Csv -LiteralPath './text-processing-lab/events.psv' -Delimiter '|' |
    Where-Object { $_.level -eq 'ERROR' } |
    Select-Object timestamp, service, message
```

### Exercise 11 — Export CSV in PowerShell

**Requirement:** From the pipeline in Exercise 10, export data to a properly quoted CSV file without using `Format-Table`.

**Suggested answer:**

```powershell
Import-Csv -LiteralPath './text-processing-lab/events.psv' -Delimiter '|' |
    Where-Object { $_.level -eq 'ERROR' } |
    Select-Object timestamp, service, message |
    Export-Csv -LiteralPath './text-processing-lab/errors.csv' -NoTypeInformation
```

Pay attention to PowerShell version and encoding requirements when exchanging files with other systems.

### Exercise 12 — Writing a More Reliable Pipeline

**Requirement:** In what situations can the pipeline `grep ERROR "$file" | cut -d '|' -f 3 | sort | uniq -c` fail?

**Suggested answer:** It can mistakenly select the word `ERROR` in the message column, `cut` cannot parse fields with escaped delimiters, the header might be counted if logic changes, locale affects sort order, and `grep`'s exit status can be masked by the last command. For schema-backed data, use a parser or `awk` filtering the exact column; when critical, validate structure and exit codes at each step.

## 32. Summary

**Searching**, **filtering**, **selecting columns**, and **transforming** are four related but distinct operations:

- Use **`grep -F`** when searching literal strings, **`grep -E`** when intentionally using regex, and read exit statuses to distinguish match/no-match/error.
- Use **`cut`** when data genuinely has simple, fixed delimiters; do not treat `cut` as a full CSV parser.
- Use **`sed`** to select lines and substitute text in a stream; do not pass the same file as both input and output via `>`.
- Use **`awk`** when checking column values, reordering columns, creating new columns, computing counts, or grouping by key.
- Use **`sort | uniq -c`** to count repeated values after sorting, or count directly by key with `awk`.
- Use **PowerShell `Select-String`** for text, but prefer **`Import-Csv` + `Where-Object` + `Select-Object`** when you already have a schema and want **object-based** pipelines.
- Always consider **quoting, delimiters, newlines, encoding, locale, stderr, exit codes, and file-writing methods** when building production pipelines.

When data is described by clear rules, you can compose small tools into a transparent, verifiable, and safer processing workflow. The most important thing is not memorizing many commands, but accurately identifying the **source format, filtering conditions, target columns, transformations, and output contract** before writing the pipeline.

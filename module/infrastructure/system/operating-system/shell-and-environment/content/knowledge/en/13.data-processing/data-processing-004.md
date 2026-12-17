# Roles of grep, sed, awk, and Equivalent Tools

When reviewing a long log file, you may want to **keep only error lines**, **mask part of unnecessary information**, and then **count errors by service**. On a Unix shell, three tools often appear together:

- **`grep`**: find and filter lines matching a pattern.
- **`sed`**: transform, substitute, or selectively print text lines.
- **`awk`**: read each record, split it into fields, compute values, and generate reports.

Their capabilities overlap in part, yet no single tool is “best” for every data format. For instance, `grep` does not truly understand JSON structure, `sed` is not a full CSV parser, and `awk -F,` does not automatically handle commas inside a quoted CSV field.

In the **Data Processing** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson builds a methodology for choosing tools by task, understanding syntax and I/O streams, and combining them with pipelines, quoting, and exit codes. The final sections contrast **PowerShell**, **CMD/Windows**, and specialized tools so automation is safe, testable, and suited to the actual runtime environment.

## 1. Learning Objectives

After this lesson, you can:

- Explain the differences among **line filtering**, **text transformation**, and **field processing/data aggregation**.
- Use `grep` with fixed patterns, regular expressions, inverted matching, line numbers, and match existence checks.
- Use `sed` to select lines, replace one or all occurrences, and compose expressions without modifying the original file unintentionally.
- Use `awk` to select records by condition, access `$1`, `$2`, `$0`, `NF`, `NR`, compute sums, and count groups.
- Recognize differences across **POSIX**, **GNU**, **BSD/macOS**, and tool versions inside containers.
- Combine `grep | sed | awk` appropriately while knowing when a single tool suffices.
- Distinguish Unix byte/text pipelines from PowerShell object pipelines, and choose `Select-String`, `-replace`, `Where-Object`, `ForEach-Object`, `Group-Object`, and `Import-Csv` appropriately.
- Avoid pitfalls involving regex, quoting, delimiters, Unicode/locale, file overwriting, exit codes, and structured data.

## 2. Mental Model: One Data Stream, Three Processing Styles

Suppose each log line has four fields separated by a **single space**:

```text
2026-12-01 INFO api started
2026-12-01 WARN worker retry
2026-12-02 ERROR api timeout
2026-12-02 ERROR worker disk
2026-12-03 INFO api ready
```

A workflow might operate as follows:

```text
Log file / stdin
      |
      v
   grep
   Keep lines containing ERROR
      |
      v
   sed
   Change ERROR label to FAIL
      |
      v
   awk
   Select service field, count/format into report
      |
      v
   stdout / report file
```

**Distinguishing roles:**

| Tool | Primary question | Common unit of processing | Example |
| --- | --- | --- | --- |
| `grep` | **Which lines** match the condition? | Text lines | Extract only `ERROR` logs |
| `sed` | **What to change** in lines or which lines to print? | Text stream, typically line-by-line | Replace `ERROR` with `FAIL` |
| `awk` | **Which fields**, what to compute, how to aggregate? | Records and fields | Extract service column, count by category |

This division reflects **typical intent**, not rigid boundaries. `awk` can filter or substitute strings; `sed` can also filter; `grep` has options to print only matched parts. When a task requires only one operation, a single command is usually **easier to read and handle errors for** than a three-program chain.

### 2.1. Where Do Commands in the Examples Read From?

In Bash/POSIX `sh`, all three tools can typically read from **stdin**:

```bash
printf '%s\n' 'ERROR api timeout' 'INFO api ready' |
  grep 'ERROR'
```

Here `printf` generates illustrative data, `grep` reads through the pipe and prints matching lines to stdout. If a file `app.log` exists, many implementations support:

```bash
grep 'ERROR' app.log
grep 'ERROR' < app.log
```

The first command passes the **filename** as an argument to `grep`; the second lets **the shell open the file as stdin**. Both may yield the same matching lines, but the passed filename, message formatting, and multi-file behavior can differ.

## 3. `grep`: Keeping Lines That Match a Pattern

`grep` is commonly used to find **lines** satisfying a search condition.

```bash
printf '%s\n' \
  'INFO api started' \
  'ERROR api timeout' \
  'ERROR worker disk' |
  grep 'ERROR'
```

Output:

```text
ERROR api timeout
ERROR worker disk
```

Under typical defaults, `grep` reads line-by-line, tests the expression against line content, and prints the **entire line** on a match. If the goal is filtering an exact word or column, design the pattern carefully; searching for plain `ERROR` can also match a line like `ERROR_COUNT=5`.

### 3.1. Common `grep` Options

| Option | Purpose | Notes |
| --- | --- | --- |
| `-i` | Case-insensitive per locale/implementation rules | Unicode details may vary |
| `-n` | Print line numbers alongside matches | Line numbers are per input source |
| `-v` | Print lines that **do not** match | Inverted filtering, not shell command negation |
| `-c` | Count **matching lines** | Not total occurrences of the pattern |
| `-q` | **Match check** mode, print no lines | Uses exit code for control flow |
| `-F` | Interpret pattern as a **fixed string** | Appropriate for literal `.`, `[`, `*` |
| `-E` | Use **extended regular expression** (ERE) | Enables `|`, `+`, `?`, `(...)` grouping per ERE |
| `-e PATTERN` | Supply pattern explicitly; repeatable for multiple patterns | Useful when pattern starts with `-` |
| `-f FILE` | Read pattern list from a file | Pattern file should be controlled |

Examples:

```bash
printf '%s\n' 'INFO api ready' 'ERROR api timeout' 'error worker retry' |
  grep -in 'error'
```

Typically prints lines 2 and 3, along with input line numbers.

```bash
printf '%s\n' 'ERROR api' 'WARN worker' 'INFO api' |
  grep -v 'INFO'
```

Keeps `ERROR api` and `WARN worker`.

### 3.2. `grep -F`: Searching Literal Characters, Not Regex

```bash
printf '%s\n' 'api.v1' 'apiXv1' 'api-v1' |
  grep -F 'api.v1'
```

The output contains only `api.v1`. If you run `grep 'api.v1'`, the `.` in regex normally matches **any single character**, so it can match `apiXv1` or `api-v1` too.

When search input **comes from variables or users**, and the requirement is exact literal matching, usually use `grep -F -- "$literal"` when the utility supports `--`, or use `grep -F -e "$literal"` so a pattern starting with `-` is not mistaken for an option.

```bash
literal='-ERROR'
printf '%s\n' '-ERROR api' 'ERROR api' |
  grep -F -e "$literal"
```

`-e` is useful syntax because you do not rely on whether the tool accepts `--` in the pattern position.

### 3.3. `grep -E`: Filtering with Regular Expressions

```bash
printf '%s\n' 'INFO api' 'WARN worker' 'ERROR api' |
  grep -E '^(WARN|ERROR) '
```

Output includes lines starting with `WARN ` or `ERROR `. In ERE:

- `^` anchors **start of line**.
- `$` anchors **end of line**.
- `.` matches a character per regex rules.
- `[...]` is a character class.
- `(...)` groups expressions.
- `|` is alternation (OR).
- `*`, `+`, `?` are quantifiers per ERE syntax.

Example finding **status codes** from `500` to `599` in normalized data:

```bash
printf '%s\n' \
  'status=200' 'status=404' 'status=503' 'status=599' |
  grep -E '^status=5[0-9][0-9]$'
```

Matches only `status=503` and `status=599`. Regex does not parse schemas automatically, so add necessary anchors/boundaries to avoid unwanted matches.

### 3.4. Using `grep -q` for Decision Making

```bash
if printf '%s\n' 'WARN api' 'ERROR worker' | grep -q 'ERROR'; then
  printf 'Có ít nhất một lỗi\n'
else
  printf 'Không thấy lỗi, hoặc đã xảy ra vấn đề khi tìm\n'
fi
```

In common `grep` implementations, exit codes are typically:

| Code | Meaning |
| --- | --- |
| `0` | At least one matching line |
| `1` | No matching lines |
| `2` or code other than `1` | Search or I/O error, depending on implementation |

Thus `if grep ...; then ... else ... fi` **combines “not found” and “error”** into the `else` branch. When the outcome drives critical decisions, separate them:

```bash
printf '%s\n' 'INFO api ready' | grep -q 'ERROR'
status=$?

case "$status" in
  0) printf 'Đã tìm thấy\n' ;;
  1) printf 'Không tìm thấy\n' ;;
  *) printf 'Lỗi khi tìm: mã %s\n' "$status" >&2 ;;
esac
```

**Note on `set -e`:** a `grep` expected to return `1` can cause the script to exit before reading `$?` if it is not inside an appropriate conditional context. In scripts with `set -e`, place `grep` inside an `if` construct or a branch that explicitly handles status.

In addition, with GNU `grep -q`, a match can make the command return success **even if a read error occurs later or on another input source**. If detecting every I/O error is mandatory, do not rely exclusively on `-q`.

## 4. `sed`: Reading, Transforming, and Printing Lines in a Text Stream

`sed` (*stream editor*) applies a small editing program to data lines, and then typically prints results to **stdout**. Example:

```bash
printf '%s\n' 'ERROR api timeout' 'INFO api ready' |
  sed 's/ERROR/FAIL/'
```

Output:

```text
FAIL api timeout
INFO api ready
```

The command `s/ERROR/FAIL/` means “replace the **first occurrence** of `ERROR` with `FAIL` on each processed line”.

**Key point:** when running `sed 's/.../.../' input.txt` normally, `sed` prints transformed output to stdout; it **does not automatically edit the source file**. Adding `> output.txt` makes the shell write output to the target file. In-place editing is a separate feature/option with different risks.

### 4.1. `sed` Prints Results by Default; `-n` Suppresses Auto-Printing

```bash
printf '%s\n' 'một' 'hai' 'ba' |
  sed -n '2p'
```

Output is `hai`, because `-n` disables automatic line printing and `2p` prints only the second line.

Without `-n`:

```bash
printf '%s\n' 'một' 'hai' 'ba' |
  sed '2p'
```

Then the second line is printed **twice**: once by `p`, once by default auto-printing.

Another filtering pattern:

```bash
printf '%s\n' 'INFO api' 'ERROR worker' 'ERROR api' |
  sed -n '/ERROR/p'
```

This prints only lines matching `/ERROR/`, achieving an effect similar to a simple `grep 'ERROR'` call. When only line filtering is needed, using `grep` usually expresses the intent more clearly.

### 4.2. Replacing All Matches on Each Line with `g`

```bash
printf '%s\n' 'red red blue' |
  sed 's/red/green/'
```

Prints `green red blue` — replacing only the first match.

```bash
printf '%s\n' 'red red blue' |
  sed 's/red/green/g'
```

Prints `green green blue` — the `g` (*global*) flag applies to all matches **on each line**. It does not mean “replace across all files on the machine”.

### 4.3. Choosing an Appropriate Delimiter

`sed` commonly uses `/` in substitution expressions:

```bash
printf '%s\n' '/srv/old/config' |
  sed 's|/srv/old|/srv/new|'
```

Changing the delimiter to `|` avoids escaping multiple `/` characters in paths. However, `|` now has special meaning inside the `s` command; if data contains it, you still need escaping or another suitable delimiter.

**Do not concatenate untrusted data directly into a `sed` program**. In the regex and replacement sections, characters like `&`, `\`, the delimiter, and backreferences have special meaning. When you only need to replace a **fixed string** from a user, pick an appropriate literal-replacement API or escape for the exact context rather than evaluating data as syntax.

### 4.4. Substituting Only on Lines Matching a Condition

```bash
printf '%s\n' \
  'INFO api ready' \
  'ERROR api timeout' \
  'ERROR worker disk' |
  sed '/^ERROR /s/ERROR/FAIL/'
```

Only lines beginning with `ERROR ` have their label changed. The `/^ERROR /` part is `sed`'s **address/line selector**, while `s/.../.../` is the substitution action.

### 4.5. `sed` Can Execute Multiple Edit Commands

```bash
printf '%s\n' 'ERROR api timeout' |
  sed -e 's/ERROR/FAIL/' -e 's/timeout/slow-response/'
```

Output: `FAIL api slow-response`. Using multiple `-e` options can be easier to read and test than one long expression.

`sed` excels at pattern/line-based text transformations. However, when you need sums, grouping by field, or multi-column conditions, `awk` is usually a better fit.

## 5. `awk`: A Language for Processing Records and Fields

`awk` reads input as **records** (typically lines), then splits each record into **fields** based on a delimiter.

Example:

```bash
printf '%s\n' \
  '2026-12-01 INFO api started' \
  '2026-12-02 ERROR api timeout' \
  '2026-12-02 ERROR worker disk' |
  awk '$2 == "ERROR" { print $1, $3, $4 }'
```

Output:

```text
2026-12-02 api timeout
2026-12-02 worker disk
```

In this example, `awk` splits fields by whitespace under its common default:

- `$0`: the entire record.
- `$1`: the first field, here the date.
- `$2`: log level.
- `$3`: service.
- `$4`: a simple one-word message.
- `NF`: number of fields in the current record.
- `NR`: total records processed from the start of all sources.
- `FNR`: record number in the current file.

If the message contains multiple words, `$4` is only the **first word of the message** in the illustrative structure. Do not treat whitespace splitting as a reliable parser for arbitrary log formats.

### 5.1. `pattern { action }` Syntax

```awk
pattern { action }
```

For each record, `awk` evaluates the condition and executes the action if satisfied. Example:

```bash
printf '%s\n' 'INFO api' 'ERROR api' 'ERROR worker' |
  awk '$1 == "ERROR" { print $2 }'
```

Output:

```text
api
worker
```

`$1 == "ERROR"` is a **field comparison**, not searching for `ERROR` anywhere on the line.

If you want a regular expression:

```bash
printf '%s\n' 'INFO api' 'ERROR api' 'WARN worker' |
  awk '$0 ~ /^(ERROR|WARN) / { print $0 }'
```

`~` tests whether a string matches a regex, while `!~` tests non-matching. In POSIX `awk`, regex follows **ERE**; when using complex escapes or Unicode, check your awk variant and locale.

### 5.2. Choosing the Field Separator with `-F`

If fields are separated by `:` as in simple data:

```text
api:ERROR:2
worker:WARN:1
api:ERROR:3
```

you can write:

```bash
printf '%s\n' \
  'api:ERROR:2' 'worker:WARN:1' 'api:ERROR:3' |
  awk -F ':' '$2 == "ERROR" { print $1, $3 }'
```

Output:

```text
api 2
api 3
```

`-F ':'` sets **FS** (*input field separator*). This separator is typically an expression per awk rules; do not assume complex delimiters are treated purely as literal strings.

**Distinguishing `FS` and `OFS`:**

```bash
printf '%s\n' 'api:ERROR:2' |
  awk -F ':' 'BEGIN { OFS = "," } { print $1, $2, $3 }'
```

Output is `api,ERROR,2`: `FS` controls **how input fields are split**, whereas `OFS` controls **the separator inserted when printing multiple arguments with `print`**.

### 5.3. Using `BEGIN`, `END`, `NR`, `NF`

```bash
printf '%s\n' \
  'api:2' \
  'worker:5' \
  'api:3' |
  awk -F ':' '
    BEGIN { sum = 0; count = 0 }
    NF == 2 {
      sum += $2
      count++
    }
    END { printf "count=%d sum=%g\n", count, sum }
  '
```

Output:

```text
count=3 sum=10
```

`BEGIN` runs before processing the first record; `END` runs after finishing reading the input. `NF == 2` processes only lines split into exactly two fields. Using `$2` in arithmetic requires valid numeric data — in real data, **validate format** before summing so bad values are not silently coerced into unwanted numbers.

### 5.4. Counting by Group with Associative Arrays

```bash
printf '%s\n' \
  'ERROR api' \
  'WARN worker' \
  'ERROR api' \
  'ERROR worker' |
  awk '$1 == "ERROR" { count[$2]++ }
       END {
         for (service in count)
           printf "%s %d\n", service, count[service]
       }'
```

Output contains two groups:

```text
api 2
worker 1
```

**Iteration order from `for (key in array)` is not guaranteed by POSIX `awk`.** You might get `worker 1` before `api 2`. If stable output is needed for test comparisons, sort the output intentionally:

```bash
printf '%s\n' \
  'ERROR api' 'ERROR worker' 'ERROR api' |
  awk '$1 == "ERROR" { count[$2]++ }
       END { for (name in count) print name, count[name] }' |
  sort
```

Here `sort` uses **locale lexicographical order**. If consistent byte-order comparison across machines is needed and supported by the tool, consider `LC_ALL=C` specifically for the sort stage; avoid forcing C locale if business logic requires natural linguistic order.

### 5.5. Computing Averages with Division-by-Zero Checks

```bash
printf '%s\n' 'api:120' 'worker:240' 'api:180' |
  awk -F ':' '
    NF == 2 {
      total += $2
      count++
    }
    END {
      if (count > 0)
        printf "avg=%.2f\n", total / count
      else
        print "Không có bản ghi hợp lệ"
    }
  '
```

This example computes average `180.00` for the three sample values. With real data, `NF == 2` alone does not prove the second field is numeric: add input-format constraints and policies for empty/invalid values.

## 6. Comparing the Three Tools on One Log Dataset

Suppose the log is:

```text
2026-12-01 INFO api started
2026-12-01 WARN worker retry
2026-12-02 ERROR api timeout
2026-12-02 ERROR worker disk
2026-12-03 INFO api ready
```

### 6.1. Extract Only Error Lines: Choose `grep`

```bash
printf '%s\n' \
  '2026-12-01 INFO api started' \
  '2026-12-01 WARN worker retry' \
  '2026-12-02 ERROR api timeout' \
  '2026-12-02 ERROR worker disk' \
  '2026-12-03 INFO api ready' |
  grep -F ' ERROR '
```

Output:

```text
2026-12-02 ERROR api timeout
2026-12-02 ERROR worker disk
```

This is **line filtering**. `grep -F` fits searching for a fixed string surrounded by spaces to reduce false matches, though actual format should still be verified.

### 6.2. Rename Error Level: Choose `sed`

```bash
printf '%s\n' \
  'ERROR api timeout' \
  'INFO api ready' |
  sed 's/^ERROR /FAIL /'
```

Output:

```text
FAIL api timeout
INFO api ready
```

This is **text transformation**. The `^` anchors start of line, avoiding replacing the word `ERROR` inside a message that is not the log level.

### 6.3. Count Errors per Service: Choose `awk`

```bash
printf '%s\n' \
  '2026-12-01 INFO api started' \
  '2026-12-02 ERROR api timeout' \
  '2026-12-02 ERROR worker disk' |
  awk '$2 == "ERROR" { count[$3]++ }
       END { for (name in count) print name, count[name] }' |
  sort
```

Output:

```text
api 1
worker 1
```

Select by field `$2`, group by `$3`. That is why `awk` excels when data has **agreed columns or fields** and needs aggregation.

### 6.4. Do You Need All Three Together?

Not necessarily:

```bash
printf '%s\n' \
  '2026-12-02 ERROR api timeout' \
  '2026-12-02 ERROR worker disk' |
  awk '$2 == "ERROR" { count[$3]++ }
       END { for (name in count) print name, count[name] }'
```

`awk` alone can **filter by field** and **aggregate**. A `grep | sed | awk` pipeline is worth using only when each stage has a clear role that improves readability, maintainability, or reuse.

## 7. Regex Does Not Have One “Single Language” Across All Tools

This is a very common source of bugs when copying commands from blogs or other environments.

| Tool / mode | Typical regex dialect | Key things to remember |
| --- | --- | --- |
| Default `grep` | POSIX **BRE** (*basic regular expressions*) | `(` and `|` may require different escaping from ERE |
| `grep -E` | POSIX **ERE** (*extended regular expressions*) | Supports `(...)`, `|`, `+`, `?` per ERE |
| `grep -F` | **Fixed string**, not regex | `.` or `*` is literal text |
| Default `sed` | Usually POSIX **BRE** | Substitution `s/regex/repl/` uses BRE rules |
| `sed -E` (many modern versions) | ERE | Check version; avoid assuming every legacy environment supports it |
| `awk` | Usually uses **ERE** | Has pattern/action and `~` match operator |
| PowerShell `-match`, `Select-String`, `-replace` | **.NET** regex | Has features differing from POSIX; case-insensitive by default |
| CMD `findstr /R` | **Own limited** regex syntax | Not fully equivalent to POSIX ERE or .NET |

ERE regex example:

```bash
printf '%s\n' 'cat' 'car' 'cab' |
  grep -E '^ca(t|r)$'
```

Matches `cat` and `car`. An equivalent expression written for `sed` BRE, PowerShell .NET regex, or `findstr` may need different syntax. **Do not port complex regexes verbatim** across tools without testing.

### 7.1. Escaping Has Multiple Layers

The following command has at least two parsing layers:

```bash
grep -E '^api[0-9]+$' input.txt
```

1. **Bash** reads single quotes and keeps the regex text intact.
2. **`grep -E`** receives regex `^api[0-9]+$` and interprets `^`, `[]`, `+`, `$`.

If you **do not quote the regex**, characters such as `*`, `?`, `[ ]`, `|`, `(`, or spaces can be processed by the **shell** before reaching the program. In PowerShell, CMD, and when writing regex inside programming-language strings, escaping layers have their own rules as well.

If the goal is merely literal text search, `grep -F` or an appropriate literal search/replace API is usually much safer than dynamically constructed regex.

### 7.2. Case Sensitivity and Locale

```bash
printf '%s\n' 'Error' 'ERROR' 'error' |
  grep -i 'error'
```

Normally all three lines are selected. However, case folding for Unicode and character classes can depend on **locale**, regex library, and tool version.

`LC_ALL=C` often gives reproducible byte/ASCII behavior, yet may be **unsuitable for Vietnamese or Unicode text**. When results depend on alphabets, verify that a UTF-8 locale is actually present on the system and run tests on representative data.

## 8. Standard Input, Multiple Files, and Preserving Source Info

`grep`, `sed`, and `awk` can all operate by **reading stdin** or reading files passed as arguments, though how they attach source metadata differs.

```bash
# grep: search in a specified file
grep -n 'ERROR' app.log

# sed: substitute when printing to stdout, without modifying app.log
sed 's/ERROR/FAIL/' app.log

# awk: print service column from records at ERROR level
awk '$2 == "ERROR" { print $3 }' app.log
```

With multiple files:

```bash
grep -n 'ERROR' first.log second.log
awk 'FNR == 1 { print "Nguồn:", FILENAME }
     $2 == "ERROR" { print FNR, $3 }' first.log second.log
```

When reading multiple files, `awk` provides variables:

- `NR`: total records read across all sources.
- `FNR`: record number within the **current file**, resetting per file.
- `FILENAME`: current source name per awk rules.

`grep` typically prefixes filenames when searching multiple files; prefixing can depend on file count and options like `-H`/`-h` in some versions. If logs are machine-readable data, **define an explicit schema** rather than parsing default display output containing filenames and `:` separators.

### 8.1. Searching an Entire Directory: Mind Scope and Symlinks

GNU/BSD `grep` commonly provide options like `-r`/`-R` for recursive search, yet **details of symlink handling, hidden files, binary files, and unreadable files** can vary by implementation.

```bash
# Illustrates syntax only when local grep supports -r.
grep -r -n 'ERROR' ./logs
```

Do not run recursive searches across massive directories or sensitive data merely to experiment. In many source repositories, **`rg` (ripgrep)** is helpful because it is fast and applies ignore rules by default, though it is **not an exact drop-in equivalent to `grep -r`** (especially for hidden files, `.gitignore`, and binary data). Check `command -v rg` and documentation before swapping tools in CI.

## 9. Writing Results to Files: Distinguishing Filtering from Writing

`grep`, `sed`, and `awk` usually write to **stdout**. They **do not by default write to the input file** in basic invocations:

```bash
grep 'ERROR' app.log > errors.log
sed 's/ERROR/FAIL/' app.log > normalized.log
awk '$2 == "ERROR" { print $3 }' app.log > services.log
```

Here `>` is handled by the **shell**, which can **create or truncate the target file**. Names like `errors.log` and `services.log` are only examples: pick dedicated paths before running, since `>` can erase previous file contents.

### 9.1. Do Not Read and Overwrite the Same File

```bash
# DANGEROUS, DO NOT RUN on data you want to keep:
grep 'ERROR' app.log > app.log
sed 's/ERROR/FAIL/' app.log > app.log
awk '$2 == "ERROR"' app.log > app.log
```

The shell can open the write target and **truncate the very file the tool is about to read**, causing data loss.

Safer workflow:

1. Write to a **different file** in a test area.
2. Check exit code, stderr, line count, and output contents.
3. Only when authorized, use a backup/file-replacement workflow respecting permissions, symlinks, encoding, and system atomicity requirements.

### 9.2. `sed -i` Is Not Completely Portable

Some `sed` versions allow **in-place** editing with `-i`, but syntax between GNU `sed` and BSD/macOS `sed` differs, especially when **not creating a backup copy**.

Common syntax differences:

```text
GNU sed:        sed -i 's/old/new/' file.txt
BSD/macOS sed:  sed -i '' 's/old/new/' file.txt
```

Do not put a single form of `-i` into a cross-platform script assuming it works everywhere. For important files, explicitly **write a new file + verify** and manage backups by policy rather than relying on in-place edits.

## 10. Creating a Safe Practice Session with Self-Generated Data

To avoid overwriting real logs, create an **isolated temporary directory** and test all three tools:

```bash
(
  demo_dir="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$demo_dir"' EXIT

  input="$demo_dir/app.log"
  output="$demo_dir/report.txt"

  printf '%s\n' \
    '2026-12-01 INFO api started' \
    '2026-12-02 ERROR api timeout' \
    '2026-12-02 ERROR worker disk' \
    '2026-12-03 WARN api retry' \
    '2026-12-04 ERROR api unavailable' > "$input"

  # 1. grep keeps ERROR lines
  # 2. sed renames ERROR label to FAIL
  # 3. awk extracts service field, then sort for stable ordering
  grep -F ' ERROR ' "$input" |
    sed 's/ ERROR / FAIL /' |
    awk '{ print $3 }' |
    sort > "$output"

  printf 'Báo cáo dịch vụ có lỗi:\n'
  cat < "$output"
)
```

Output:

```text
Báo cáo dịch vụ có lỗi:
api
api
worker
```

Explanation:

1. `mktemp -d` creates a fresh temp directory; no real files are modified.
2. `trap ... EXIT` cleans up the directory created by this example. `(...)` scopes the trap and variables inside a **subshell**.
3. `grep` filters matching lines using a fixed string pattern.
4. `sed` changes the `ERROR` label to `FAIL` without altering the third field.
5. `awk` extracts `$3`, the service name.
6. `sort` stabilizes display order per the machine's locale rules.
7. `> "$output"` **overwrites the report file inside the temp directory**, not an effect of `awk` itself.

When moving a workflow to production, review whether keeping the changed error label is necessary. If the goal is only extracting services with errors, the middle `sed` **contributes nothing to the final output** and can be removed to reduce stages.

## 11. When Data Is CSV, TSV, JSON, or Binary

Do not reuse the same string-splitting trick for every format.

### 11.1. Quoted CSV Is Not Equivalent to `awk -F,`

CSV can contain:

```csv
service,message,count
api,"timeout, retry",3
worker,"disk, read error",2
```

If you run:

```bash
# Illustrates limitation, NOT a full CSV parser:
awk -F ',' '{ print $2 }' data.csv
```

field `$2` of `api,"timeout, retry",3` may turn out to be just `"timeout`, because `awk -F,` splits on **every comma**, including commas inside double quotes. It also does not handle CSV quote escaping or multi-line records.

**Solution:** use a compliant CSV library/parser, or `Import-Csv` in PowerShell. `awk` remains appropriate for data guaranteed to be **simply delimited text**, where the delimiter never appears in values.

### 11.2. JSON Needs a Structure-Aware Parser

```json
{"service":"api","level":"ERROR","message":"timeout"}
```

`grep '"level":"ERROR"'` only matches one **textual formatting layout**, and can fail when whitespace, field order, escaping, or multi-line JSON formatting changes.

For JSON, use a structure-aware tool such as `jq` (if installed), an application library, or `ConvertFrom-Json` in PowerShell. Do not use `sed` to edit JSON fields that must stay syntactically valid without proper parse/serialize and verification steps.

### 11.3. Binary Files, NUL, and Encoding

Line-based text tools have varying limitations with data containing **NUL bytes**, unusual newlines, CRLF, and invalid encodings. Some `grep` implementations have special policies for binary files; `sed`/`awk` also depend on encoding, locale, and runtime.

Do not pass binary files through text commands expecting **every byte** to be preserved. For binary data or special record delimiters, use tools/APIs designed for that format.

## 12. PowerShell: Equivalent Tools for Filtering and Transforming

PowerShell typically passes **objects** through its pipeline. When processing text files, you can use `Get-Content` to generate strings per line; when reporting, PowerShell can work directly with objects that have properties.

| Task | Bash/Unix | Common PowerShell |
| --- | --- | --- |
| Find lines by regex | `grep -E` | `Select-String -Pattern` |
| Filter lines by condition | `grep`, `awk` | `Where-Object`, `Select-String` |
| Replace text by regex | `sed 's/.../.../'` | `-replace` operator |
| Replace **literal** string | Custom logic, proper tool | `[string]` `.Replace(old,new)` method |
| Transform each element | `sed`, `awk` | `ForEach-Object` |
| Select object property | `awk '{print $2}'` for text | `Select-Object -Property ...` |
| Count, group by property | `awk` associative arrays | `Group-Object`, `Measure-Object` |
| Read structured CSV | Dedicated CSV parser | `Import-Csv` |
| Read structured JSON | Dedicated JSON parser | `ConvertFrom-Json` |

**There is no strict 1-to-1 mapping.** `Select-String` emits `MatchInfo` objects (with properties `Line`, `LineNumber`, etc.), unlike `grep` which normally prints plain text. `Import-Csv` creates objects with column properties, not a string where `$1`, `$2` are positional fields.

### 12.1. Filtering Lines with `Select-String`

```powershell
@(
    'INFO api ready'
    'ERROR api timeout'
    'ERROR worker disk'
) | Select-String -Pattern '^ERROR '
```

`Select-String` takes input strings and searches using **.NET regex**. When used with a file:

```powershell
Select-String -LiteralPath './app.log' -Pattern 'ERROR' |
    Select-Object LineNumber, Line
```

The `MatchInfo` object contains line number and line text. Select `Line` when you need a **plain string**:

```powershell
Select-String -LiteralPath './app.log' -Pattern 'ERROR' |
    ForEach-Object { $_.Line }
```

`Select-String` searches **case-insensitively by default** in PowerShell; when case sensitivity is needed, use `-CaseSensitive`. Conversely, `grep` is typically case-sensitive by default and uses `-i` to ignore case. Porting from Bash to PowerShell must account for this difference.

### 12.2. Using `Where-Object` Once You Have Strings or Objects

```powershell
@(
    'INFO api ready'
    'ERROR api timeout'
    'WARN worker retry'
) | Where-Object { $_ -like 'ERROR *' }
```

The `-like` operator is PowerShell **wildcard matching**, not regex. `-match` uses regex:

```powershell
@('ERROR api', 'WARN worker') |
    Where-Object { $_ -match '^ERROR ' }
```

PowerShell provides case-sensitive operators such as `-cmatch` and `-clike` when required by the data. Do not assume `-like`, `-match`, `grep -E`, or `findstr` share the same pattern syntax.

### 12.3. Replacing Text with `-replace` or `.Replace()`

```powershell
'ERROR api ERROR worker' -replace 'ERROR', 'FAIL'
```

Typically produces `FAIL api FAIL worker`. PowerShell's `-replace` uses **.NET regex**, and by default is **case-insensitive**; use `-creplace` when case sensitivity is needed.

When replacing a **literal string**, avoid regex:

```powershell
$text = 'api.v1'
$updated = $text.Replace('api.v1', 'api-v2')
$updated
```

In this example, `.` is a normal character in the input string; `.Replace()` is a .NET literal method and does not treat `.` as a regex wildcard. The output is `api-v2`.

Do not pass a user-supplied regex pattern to `-replace` when the requirement is only a fixed string search, unless properly validated and escaped per contract.

### 12.4. Grouping and Counting with Object Pipelines

```powershell
$events = @(
    [pscustomobject]@{ Level = 'ERROR'; Service = 'api' }
    [pscustomobject]@{ Level = 'WARN';  Service = 'worker' }
    [pscustomobject]@{ Level = 'ERROR'; Service = 'api' }
    [pscustomobject]@{ Level = 'ERROR'; Service = 'worker' }
)

$events |
    Where-Object { $_.Level -eq 'ERROR' } |
    Group-Object -Property Service |
    Sort-Object -Property Name |
    Select-Object Name, Count
```

The result has two groups: `api` (2) and `worker` (1). This is **property-based processing**, rather than splitting space-delimited lines and addressing `$2` as in `awk`.

### 12.5. CSV: Use `Import-Csv` When the File Is Actually CSV

```powershell
# Assuming data has header Service,Level,Count
Import-Csv -LiteralPath './events.csv' |
    Where-Object { $_.Level -eq 'ERROR' } |
    Group-Object -Property Service |
    Select-Object Name, Count
```

`Import-Csv` parses **quoted fields per CSV syntax**, making it more suitable than `awk -F,` for standard CSV. Still, column names, delimiters, encoding, and malformed data must be checked; `Import-Csv` does not guarantee every `.csv` file is valid.

### 12.6. Writing Files in PowerShell Does Not Guarantee Byte Preservation

```powershell
Get-Content -LiteralPath './input.txt' |
    Where-Object { $_ -match 'ERROR' } |
    Set-Content -LiteralPath './errors.txt' -Encoding UTF8
```

This command **overwrites** `errors.txt` under PowerShell's text rules. How UTF-8, BOM, and newlines are handled **differs between Windows PowerShell 5.1 and PowerShell 7+**. When exact byte preservation or strict file formatting is required, choose an appropriate API/encoding and inspect the output data.

Avoid reading and writing the **same file** in a pipeline without a controlled temporary-file mechanism.

## 13. CMD/Windows: `findstr`, `find`, `for /F`, and Limitations

In CMD, `grep`, `sed`, and `awk` are not standard built-in commands. They may exist if Git Bash, MSYS2, WSL, or external toolkits are installed, but do not assume a plain Windows host has those three commands.

| Need | Common CMD/Windows tool | Limitations |
| --- | --- | --- |
| Find lines containing a string | `find` | Simple string search, not POSIX regex |
| Find lines matching a pattern | `findstr` | Supports its own limited regex dialect, not equivalent to ERE/.NET |
| Process line-by-line / split tokens | `for /F` in batch | Dependent on quoting, delimiters, blank-line skipping |
| Short string substitution | Variable replacement `%var:old=new%` in CMD | Not a general stream editor |
| Parse structured CSV/JSON | PowerShell or dedicated program | CMD has no full structured data parser |

### 13.1. Using `findstr` to Filter Lines

```bat
REM Search ERROR in a file; /N prints line numbers, /I is case-insensitive.
findstr /N /I /C:"ERROR" "app.log"
```

`/C:"ERROR"` supplies the search string explicitly; when searching for strings **containing spaces**, `/C:"..."` is safer than unquoted multi-word arguments.

`findstr /R` enables regex mode using `findstr`'s own syntax, which **does not fully support groups, quantifiers, or features of POSIX ERE or .NET**. Do not copy complex `grep -E` expressions verbatim to `findstr /R`.

### 13.2. `for /F` Reads Data Under Batch Rules

Example in a **`.cmd`/`.bat` file**:

```bat
@echo off
for /F "usebackq tokens=1,2 delims=," %%A in ("events-simple.csv") do (
    echo Service=%%A Count=%%B
)
```

This is a demo for **very simple** `api,3` data, not a CSV parser:

- `for /F` can **skip blank lines** and applies comment-line rules (`eol`) depending on settings.
- Delimiters set in `delims` split fields by CMD token rules.
- Quoted CSV values containing commas are **not parsed accurately** by `tokens` alone.
- Typing `for` directly in interactive CMD uses `%A` instead of `%%A` in batch files.

For critical or multi-column data, **PowerShell + Import-Csv** or a dedicated parser is far more reliable.

## 14. Choosing the Right Tool by Data and Goal

| Scenario | Usually appropriate choice | Why |
| --- | --- | --- |
| Filter logs containing a fixed string | `grep -F`, `Select-String -SimpleMatch` | Avoids unintended regex interpretation |
| Search multiple regex patterns in text files | `grep -E`, `Select-String` | Strong at pattern-based line selection |
| Replace a word/label in text | `sed`, PowerShell `-replace` | Strong at transformation |
| Replace a **literal** with regex metacharacters | Literal API (`.Replace` in PowerShell) | Avoids escaping errors |
| Extract columns from simply delimited text | `awk -F ...` | Reads fields and supports field conditions |
| Count/aggregate by group in simple text | `awk` | Has variables, arithmetic, associative arrays |
| Filter/group by object property | `Where-Object`, `Group-Object` | Avoids manually splitting text into columns |
| CSV with quotes/escapes | `Import-Csv` or CSV library | Understands CSV record structure |
| JSON | `jq`, `ConvertFrom-Json`, JSON library | Understands objects/arrays instead of text matching |
| Search in large codebases | `rg` if available, or appropriate `grep` | Supports file-search workflows |
| Run scripts on minimal POSIX `sh` | Standard `grep`, `sed`, `awk` features | Avoids GNU-specific extensions |
| Windows CMD with only built-in OS tools | `findstr`, `for /F` for small tasks | Known regex and parsing limitations |

**Quick rule of thumb:** if the question is **“which lines?”**, think `grep`; if it is **“what text to change?”**, think `sed`; if it is **“which fields, what to compute?”**, think `awk`. When data already has a **schema**, use a schema-aware parser instead of forcing everything into `grep`/`sed`/`awk`.

## 15. Exit Codes, Pipelines, and Error Detection

A pipeline:

```bash
grep 'ERROR' app.log | sed 's/ERROR/FAIL/' | awk '{ print $3 }'
```

can encounter issues even without printing errors to the screen:

- `grep` finds no lines and returns `1` (which may be a **normal result**, not a business failure).
- `grep` fails to open the file; errors typically go to **stderr**.
- `sed` has a syntax error.
- `awk` receives a malformed line.
- Downstream consumer exits early, potentially causing a broken pipe in the producer.

In Bash, the **default pipeline exit code** is the status of the **last command**. Thus `awk` succeeding can mask `grep` failing.

### 15.1. Using `pipefail` When Appropriate

```bash
(
  set -o pipefail
  printf '%s\n' 'ERROR api timeout' |
    grep 'ERROR' |
    sed 's/ERROR/FAIL/' |
    awk '{ print $2 }'

  status=$?
  printf 'Mã thoát pipeline: %s\n' "$status"
)
```

`pipefail` is a **Bash** feature, not mandatory in POSIX `sh`. When enabled, an earlier stage's failure affects the overall status. However, **`grep` returning `1` for no match** can make the pipeline look failed even when business logic accepts “zero records”.

Therefore, deciding **“is empty data an error?”** must come from the script's contract. Do not enable `pipefail` and blindly treat every non-zero code as a system error.

### 15.2. Inspecting Each Stage with Bash `PIPESTATUS`

```bash
(
  printf '%s\n' 'INFO api' |
    grep 'ERROR' |
    sed 's/ERROR/FAIL/' |
    awk '{ print $1 }'

  # Capture status array immediately, before any other command:
  statuses=( "${PIPESTATUS[@]}" )
  printf 'Các mã thoát: %s\n' "${statuses[*]}"
)
```

The output typically reflects **four stages**, with `grep` returning `1` for no match and subsequent stages returning `0` after receiving EOF. For strict scripts, checking each stage distinguishes **no match, I/O error, syntax error, and true success**.

### 15.3. When `head` Closes Early

```bash
# Producer may receive SIGPIPE if head stops reading before producer finishes writing.
grep 'ERROR' very-large.log | head -n 1
```

`head` needs only one line and may close its read end. Under `pipefail`, pipeline status can be non-zero because the producer hit `SIGPIPE`; this is not always a business error. Conversely, a consumer closing early **due to a real error** can also trigger broken pipe in the producer. Check each stage's status and the task's goal rather than suppressing all errors with `|| true`.

## 16. Common Pitfalls and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| `grep 'api.v1'` also matches `apiXv1` | `.` is a wildcard in regex | Use `grep -F 'api.v1'` for literal search |
| Pattern starting with `-` is treated as option | `grep` parser treats it as a flag | Use `grep -e "$pattern"` or `--` if supported |
| `grep` prints nothing and returns `1` | No matching lines | Treat as data state or error per business contract |
| `grep` returns `0` despite read error elsewhere | `-q` used and exited on first match | Check I/O separately if full scan verification is required |
| `sed '2p'` prints line 2 twice | Forgot `-n` | Use `sed -n '2p'` |
| `sed 's/x/y/'` replaces only once | Missing `g` | Use `s/x/y/g` to replace all occurrences on a line |
| `sed -i` works on Linux but fails on macOS | GNU vs BSD flag differences | Use version-specific syntax or write a new file |
| `awk -F,` splits CSV wrongly | Commas inside quoted fields | Use a standard CSV parser |
| `awk` group output changes order | `for (key in array)` does not guarantee order | Sort output intentionally |
| Totals wrong when empty/bad values exist | Addition coerces strings to numbers | Validate schema and numbers before summing |
| PowerShell filtering differs in case from `grep` | `Select-String`/`-match` default to case-insensitive | Use `-CaseSensitive`, `-cmatch` when needed |
| `-replace` alters special characters wrongly | .NET regex used instead of literal | Use `.Replace()` for literals |
| `findstr` rejects regex copied from `grep -E` | CMD regex dialect is limited | Rewrite pattern or use PowerShell/suitable tool |
| Source file becomes empty after pipeline | `> input.txt` truncates file being read | Write a new file and verify before replacing |
| Unicode logs appear corrupted | Mismatched locale/encoding/line endings | Set encoding explicitly and test Vietnamese data |
| CI reports pipeline success despite first-stage failure | Bash defaults to last-stage status | Use `PIPESTATUS`, `pipefail`, and exit-code policy |

## 17. Practice Exercises with Solutions

### Exercise 1 — Choosing the Right Tool

You have a log file formatted as `date level service message`. Choose the primary tool when you need to: (a) extract only `ERROR` lines, (b) change `ERROR` to `FAIL`, (c) count errors per service.

**Answer:** (a) `grep` for line filtering; (b) `sed` for text replacement; (c) `awk` for reading level/service fields and incrementing per-group counters. PowerShell equivalents are `Select-String`/`Where-Object`, `-replace`, and `Group-Object` once data is parsed into objects.

### Exercise 2 — Literal vs. Regex

```bash
printf '%s\n' 'api.v1' 'apiXv1' |
  grep 'api.v1'
```

**Question:** Why can both lines match? How do you fix the command to match only literal `api.v1`?

**Answer:** In regex, `.` matches any single character. Use:

```bash
printf '%s\n' 'api.v1' 'apiXv1' |
  grep -F 'api.v1'
```

### Exercise 3 — What Does `grep -c` Count?

```bash
printf '%s\n' 'ERROR ERROR' 'ERROR' 'INFO' | grep -c 'ERROR'
```

**Answer:** `2`, because there are **two matching lines**, not three occurrences of the word `ERROR`.

### Exercise 4 — `sed -n` and Global Line Substitution

```bash
printf '%s\n' 'red red' 'blue' | sed 's/red/green/'
```

**Question:** What is the output? How do you replace both occurrences of `red`?

**Answer:** The original command prints `green red` and `blue`. Use `sed 's/red/green/g'` to print `green green` and `blue`.

### Exercise 5 — Why Does `sed '2p'` Duplicate Output?

```bash
printf '%s\n' 'a' 'b' 'c' | sed '2p'
```

**Answer:** Because `sed` prints every line by default; `2p` prints the second line one extra time. Use `sed -n '2p'` if you want only a single `b` line.

### Exercise 6 — Splitting Fields and Filtering by Condition

```bash
printf '%s\n' 'api:ERROR:2' 'worker:WARN:3' 'api:ERROR:4' |
  awk -F ':' '$2 == "ERROR" { print $1, $3 }'
```

**Answer:** Two lines: `api 2` and `api 4`. `-F ':'` splits fields; `$2` is log level, `$1` is service, `$3` is count.

### Exercise 7 — Computing Sum and Average

Input:

```text
api:100
worker:200
api:300
```

**Requirement:** Print sum and average of the second field using `awk`, handling the zero-record case.

**Suggested answer:**

```bash
printf '%s\n' 'api:100' 'worker:200' 'api:300' |
  awk -F ':' '
    NF == 2 { sum += $2; n++ }
    END {
      if (n > 0) printf "sum=%g avg=%.2f\n", sum, sum / n
      else print "Không có dữ liệu"
    }'
```

Output is `sum=600 avg=200.00`. With real data, add numeric validation instead of relying solely on `NF == 2`.

### Exercise 8 — Iteration Order of awk Associative Arrays

```awk
END { for (name in count) print name, count[name] }
```

**Question:** Can you rely on group output order for comparing test output files?

**Answer:** No. Array key iteration order is not guaranteed by POSIX `awk`. For stability, pipe output through `sort` with an appropriate locale or sort using a defined process.

### Exercise 9 — CSV with Commas Inside Values

```csv
api,"timeout, retry",3
```

**Question:** Why does `awk -F, '{print $2}'` fail to extract the full message?

**Answer:** `awk -F,` splits on every comma, including commas **inside quotation marks**. A standard CSV parser is needed, such as PowerShell `Import-Csv` when appropriate headers/config exist.

### Exercise 10 — Porting to PowerShell

**Requirement:** From an array of strings `'INFO api'`, `'ERROR api'`, `'ERROR worker'`, keep only strings starting with `ERROR ` and change `ERROR` to `FAIL`.

**Answer:**

```powershell
@('INFO api', 'ERROR api', 'ERROR worker') |
    Where-Object { $_ -cmatch '^ERROR ' } |
    ForEach-Object { $_ -creplace '^ERROR ', 'FAIL ' }
```

Output: `FAIL api` and `FAIL worker`. `-cmatch`/`-creplace` enforce case sensitivity, matching `grep`'s common default when `-i` is off.

### Exercise 11 — `grep` Exit Status and Pipelines

```bash
printf '%s\n' 'INFO only' | grep 'ERROR' | sed 's/ERROR/FAIL/'
```

**Question:** If nothing is printed and the pipeline returns `0`, is it certain that `grep` found a match?

**Answer:** No. `grep` may have returned `1` for **no match**, while `sed` at the end read EOF and succeeded, so Bash defaults to `sed`'s `0`. Use `PIPESTATUS` to inspect `grep`'s status separately, or `pipefail` with a “no match equals error” policy if required.

### Exercise 12 — Should You Always Use All Three Commands?

You only need to **count lines containing `ERROR`** in a simple text file. Do you need `grep | sed | awk`?

**Answer:** No. You can use `grep -c 'ERROR' file.txt` to **count matching lines**, or `awk '/ERROR/ {n++} END {print n+0}' file.txt` if you want room to extend conditions. Picking one sufficient tool reduces process count and failure points.

## 18. Takeaways

- **`grep` filters/finds lines**, **`sed` transforms text streams**, **`awk` processes records, fields, and aggregations**. Choose by task instead of always chaining all three.
- **Regex has multiple dialects**: `grep -F` searches literal strings, `grep -E` uses ERE, default `sed` typically uses BRE, `awk` uses ERE; PowerShell relies on .NET regex and CMD `findstr` has its own syntax.
- **Text does not mean standardized structured data**. Quoted CSV, JSON, Unicode/encoding, and binary data need matching parsers/tools; `awk -F,` is not a full CSV parser.
- **Tools normally print to stdout**, while `>` is shell redirection. Never read and overwrite the **same file**; check versions before using `sed -i`.
- **Exit codes must be interpreted per business logic**: `grep` returns `1` on no match, Bash pipelines default to the last command's status; `PIPESTATUS` and `pipefail` expose per-stage errors without replacing error-handling policy.
- **In PowerShell**, use `Select-String`, `Where-Object`, `ForEach-Object`, `Group-Object`, and `Import-Csv` according to data shape; in CMD, `findstr` and `for /F` cover only a limited set of text tasks.
- For safe automation, **quote patterns and paths, choose locale/encoding deliberately, test on synthetic data, inspect stderr and exit codes**, and only then apply to real files or CI pipelines.

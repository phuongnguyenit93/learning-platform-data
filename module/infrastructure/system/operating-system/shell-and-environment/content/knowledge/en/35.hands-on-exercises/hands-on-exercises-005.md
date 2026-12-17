# Building a Data-Filtering Pipeline with Exit Code Verification

A pipeline can read input data, filter the required records, sort the results, and write a report in just a few commands. Yet if the filter step encounters bad data, `sort` is missing, or the output file is unwritable, how do you know **the entire workflow failed** instead of seeing the last command return `0`? This hands-on exercise walks through building a pipeline with a **data contract, per-step status handling, failure-path testing, and publishing results only after every step succeeds**.

This lesson belongs to the **Hands-On Exercises** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. The module aims at mastering shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes, while practicing scripting, process control, `PATH` setup, and distinguishing Bash from PowerShell for safe, testable automation. The direct topic is **“Building a Data-Filtering Pipeline with Exit Code Verification.”**

> **Core principle:** A one-line pipeline is not a successful transaction merely because the destination file exists. You must validate the input, every processing step's exit code, the output data, and permission to publish the result. In Bash, `pipefail` helps detect failures in earlier stages; in POSIX `sh`, stages can be split and checked individually; in PowerShell, distinguish object pipelines, native process exit codes, and error records.

The exercises use dummy order data containing no personal information or secrets. All file writes target a **private sandbox directory managed by the learner**. Never run `rm`/`mv`/overwrite examples on production files.

## 1. Learning outcomes

After this lesson, you can:

1. Define TSV input, filter predicates, sort order, and expected output.
2. Use `awk` to validate and filter records, and `sort` to order them per contract.
3. Explain why a pipeline can mask an early stage's error if only the last stage's exit code is checked.
4. Use Bash `set -o pipefail`, `PIPESTATUS`, and capture `$?` accurately.
5. Write a Bash script checking dependencies, input, output, per-stage errors, and cleanup.
6. Publish output through a temporary file in the **same destination directory** to avoid publishing partial files.
7. Build a test dataset covering success, no-match, bad-header, bad-row, missing tool, sort fail, and output permission errors.
8. Distinguish implementations in Bash, POSIX `sh`, PowerShell, and Windows CMD.
9. Avoid leaking secrets or corrupting real files while debugging pipelines.
10. Record clear fail/skip reasons instead of abusing `|| true` or only grepping for the word “error.”

## 2. Problem statement and data contract

An operations team receives a TSV file of orders. It needs a report of **orders that are paid (`PAID`) with `units ≥ 100`**, sorted ascending by order ID, keeping only the three columns `order_id`, `team`, `units`.

### 2.1. Input schema

| Column | Example | Rule |
| --- | --- | --- |
| `order_id` | `A101` | Letter `A` followed by three digits, unique |
| `team` | `north` | One of `north`, `south`, `east` |
| `status` | `PAID` | One of `PAID`, `HOLD`, `CANCELLED` |
| `units` | `120` | Non-negative integer, ASCII digits only, up to six digits |

The file has a header of the exact four column names separated by **literal tab characters (U+0009)**, UTF-8 encoding without BOM, one record per line ending in LF. Embedded tabs, embedded newlines, or NUL bytes inside a field are disallowed. The format is intentionally simpler than standard CSV; **do not** use `awk -F,` claiming it is a full CSV parser.

### 2.2. Sample data

The table below is for readability; in the real TSV file, columns are separated by tabs, **not** `|` pipes.

| order_id | team | status | units | Keep? |
| --- | --- | --- | ---: | --- |
| A101 | north | PAID | 120 | Yes |
| A102 | south | HOLD | 300 | No |
| A103 | north | PAID | 85 | No |
| A104 | east | PAID | 500 | Yes |
| A105 | east | CANCELLED | 900 | No |
| A106 | south | PAID | 120 | Yes |
| A107 | north | PAID | 100 | Yes |
| A108 | south | PAID | 5 | No |

### 2.3. Expected result

| order_id | team | units |
| --- | --- | ---: |
| A101 | north | 120 |
| A104 | east | 500 |
| A106 | south | 120 |
| A107 | north | 100 |

Output must contain header `order_id<TAB>team<TAB>units` followed by the four selected lines. Each output line follows exact column order with no diagnostics or ANSI color.

### 2.4. Success and failure

| Scenario | Exercise rule |
| --- | --- |
| Valid matching records exist | Write header and records, exit 0 |
| Valid data but zero matching records | Write **header only**, exit 0 |
| Completely empty file | Fail, leave previous output untouched |
| Bad header or invalid records | Fail, leave previous output untouched |
| `awk` or `sort` cannot execute | Fail, leave previous output untouched |
| Cannot create/write temporary file | Fail with diagnostic |
| Cannot publish result | Fail, preserve or do not create target output |
| Process killed before publish | Do not treat temporary file as official result |

The “no-match is success” policy is a **business decision for this exercise**. In another task, no-match might be an error; update tests and contract alongside logic, never deciding arbitrarily based on `grep` returning 1.

## 3. Pipeline diagram and where errors arise

```text
                 [orders.tsv]
                      |
                      v
            [1] read and validate
                   awk
                      |  exit != 0: header/row/input error
                      v
            [2] filter PAID, units>=100
                   awk
                      |  stdout: valid records
                      v
            [3] sort by order_id
                  sort
                      |  exit != 0: sort/runtime error
                      v
             [4] temporary output
             + header + records
                      |
             check status and schema
                      |
         +------------+------------+
         |                         |
       PASS                       FAIL
         |                         |
         v                         v
  publish result             discard temp,
  to target file             preserve old output,
  at the end                 emit diagnostic
```

In the implementation sample, validation and filtering are combined inside one `awk` process; `sort` is the second stage. Steps outside the pipeline (creating temp files, writing header, publishing output) must also be checked.

### 3.1. Why is a temporary file needed?

If you run `awk ... | sort > report.tsv`, the shell can **open and truncate `report.tsv` before the pipeline finishes**. If `awk` hits an invalid row near the end of input, `report.tsv` may already hold partial data. For reports consumed downstream, a separate temporary file in the destination directory ensures publishing happens only once conditions pass.

### 3.2. A temporary file alone does not guarantee absolute atomicity

Renaming within the same filesystem is typically a relatively safe publish pattern; however, do not assume every `mv` on every OS, filesystem/network mount, and overwrite scenario is an atomic/durable transaction. Account for symlinks, existing directories, permissions, concurrent writers, crash durability, and checksum/schema checks if production systems demand them.

### 3.3. Why not jump straight to `grep ... | cut ... | sort ...`?

That works when formats are trivial and only string matching is needed, yet this exercise requires **validating the header and every record**, evaluating a numeric predicate, and distinguishing no-match from bad-row. `awk` fits this simple TSV contract well. For quoted/multiline CSV or complex JSON, use a standard parser instead of splitting columns with text utilities.

## 4. Preparing the workspace and fixtures safely

Choose a sandbox directory where you have write permission and no critical files exist. In the examples below, `LAB_DIR` points to a directory created **specifically for this exercise**.

### 4.1. Do not hardcode `/tmp` and recursively delete

Avoid `rm -rf "$LAB_DIR"` without checking the source and value of the variable. In learning environments, prefer a fresh uniquely named directory with restricted permissions and teardown deleting only files created by the lab.

### 4.2. Example creating a directory in Bash (GNU/BSD `mktemp`)

```bash
# Run in an authorized sandbox; not a production setup command.
LAB_DIR=$(mktemp -d) || {
  printf 'Cannot create lab directory\n' >&2
  exit 1
}
printf 'Lab directory created: %s\n' "$LAB_DIR"
```

`mktemp -d` exists on many GNU/BSD systems, though it is not an identical API across every POSIX target. When strict portability is required, use the test runner/framework's temporary directory API. Do not publish internal paths if your environment treats them as sensitive.

### 4.3. Generating a real TSV with `printf`

```bash
printf 'order_id\tteam\tstatus\tunits\n' > "$LAB_DIR/orders.tsv"
printf 'A101\tnorth\tPAID\t120\n' >> "$LAB_DIR/orders.tsv"
printf 'A102\tsouth\tHOLD\t300\n' >> "$LAB_DIR/orders.tsv"
printf 'A103\tnorth\tPAID\t85\n' >> "$LAB_DIR/orders.tsv"
printf 'A104\teast\tPAID\t500\n' >> "$LAB_DIR/orders.tsv"
printf 'A105\teast\tCANCELLED\t900\n' >> "$LAB_DIR/orders.tsv"
printf 'A106\tsouth\tPAID\t120\n' >> "$LAB_DIR/orders.tsv"
printf 'A107\tnorth\tPAID\t100\n' >> "$LAB_DIR/orders.tsv"
printf 'A108\tsouth\tPAID\t5\n' >> "$LAB_DIR/orders.tsv"
```

Use `printf '\t'` to write genuine tabs, never spaces. This is an ASCII fixture (also valid UTF-8). In a real script, check status throughout fixture creation; the snippet is laid out for readability so learners can inspect each record.

### 4.4. Visual inspection is not enough for encoding checks

`cat` can render tabs like spaces, and BOM/CRLF can be hard to spot. If real inputs might contain BOM, Windows CRLF, multiline fields, duplicate keys, or Unicode normalization variations, use a converter/parser tested on exact bytes. In this lesson, those variants belong in **negative tests** rather than being silently repaired.

## 5. From a minimal pipeline to an error-checked pipeline

### 5.1. Filter-only version, not yet safe enough

```bash
awk 'BEGIN {FS=OFS="\t"}
     NR>1 && $3=="PAID" && ($4+0)>=100 {print $1,$2,$4}' \
  "$LAB_DIR/orders.tsv" | LC_ALL=C sort
```

If input is completely clean, output is four headerless lines. However, `($4+0)` can silently coerce an invalid string into an unexpected number; header, column count, and duplicate IDs are unchecked. Therefore do not use this version on unvalidated data.

### 5.2. Pipeline with Bash `pipefail`

```bash
set -o pipefail

awk 'BEGIN {FS=OFS="\t"}
     NR>1 && $3=="PAID" && ($4+0)>=100 {print $1,$2,$4}' \
  "$LAB_DIR/orders.tsv" | LC_ALL=C sort

status=$?
printf 'pipeline status=%s\n' "$status"
```

With `pipefail` in Bash, if either `awk` or `sort` returns nonzero, the pipeline returns the **rightmost** failing stage's nonzero status. That alone does not validate schemas, automatically identify which stage failed, or prevent a destination file from being truncated if redirected directly.

### 5.3. Do not enable `pipefail` in POSIX `sh` assuming it works

`set -o pipefail` is a common feature in Bash and some other shells, not guaranteed across all `/bin/sh` implementations. This lesson provides a **sequential POSIX-style** option to check every status without relying on `pipefail`.

### 5.4. Checking for missing utilities before the pipeline

```bash
for tool in awk sort mktemp mv rm; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    printf 'E_DEPENDENCY_MISSING: %s\n' "$tool" >&2
    exit 20
  fi
done
```

This is a **preflight check**, not a substitute for checking actual invocation status. A shell function/alias/shim can make `command -v` succeed with something other than the expected executable; binary paths/signatures/package sources must be governed in production.

## 6. Exit code contract for the exercise program

So callers and CI can distinguish failures, we define custom exit codes:

| Code | Meaning in the exercise script | Action |
| ---: | --- | --- |
| 0 | Success; output has header and 0 or more records | Output safe to consume |
| 2 | Usage error / wrong argument count | Fix invocation |
| 20 | Required tool missing in `PATH` | Fix runner/image/setup |
| 21 | Empty input file or invalid header | Fix data source |
| 22 | One or more data records fail schema | Fix data |
| 30 | Unreadable input, invalid path, or input equals output | Fix path/permissions |
| 40 | Cannot create/write temp output | Fix permissions/disk space |
| 50 | `sort`/pipeline stage failed per script-level policy | Inspect stage diagnostics |
| 60 | Publishing output failed | Check output directory/rename |
| 70 | Cleanup error affecting outcome per policy (implementation-dependent) | Check test workspace |

These are **exercise-defined codes**, not a universal POSIX error table. Some codes like 21/22 come from inside `awk` and are intentionally propagated, though clear failure categories should be preferred over assuming code 22 means invalid row in any arbitrary program.

### 6.1. Capture exit code before logging

```bash
if some_command; then
  printf 'command succeeded\n'
else
  code=$?
  printf 'command failed with status=%s\n' "$code" >&2
fi
```

In the `else` branch, `$?` holds the status of the failing condition. Never insert a `printf` before capturing `$?`; `printf` overwrites the observed status.

### 6.2. `if ! command` inverts status

```bash
if ! sh -c 'exit 9'; then
  printf 'status after ! is %s\n' "$?"
fi
```

Inside `then`, `$?` is normally `0` because `!` negated failure into success. When you need the real code `9`, use `if command; then ... else code=$?; ... fi`.

### 6.3. Post-error side operations can also lose status

If `sort` fails and the script prints “finished,” or cleanup returns `0`, the job can report success if a wrapper uses the last command's status. The complete script **preserves one primary exit status** and runs controlled temp cleanup.

## 7. Complete Bash solution: `filter-orders.sh`

This is a **practice implementation ready to copy into a separate sandbox file**. It requires Bash, `awk`, `sort`, `mktemp`, `mv`, and `rm` per common GNU/BSD behavior. The sample cleanly separates bad data, stage failures, and publish failures; it does not solve every concurrent-writer, crash-durability, or untrusted-symlink-race scenario of production systems.

### 7.1. Source code

```bash
#!/usr/bin/env bash
# filter-orders.sh INPUT.tsv OUTPUT.tsv
# Requires Bash, awk, sort, mktemp, mv, rm.
# Input: UTF-8 without BOM, LF, four tab-delimited columns.
# Success: output is published only after both pipeline stages succeed.

set -u
set -o pipefail

usage() {
  printf 'Usage: %s INPUT.tsv OUTPUT.tsv\n' "$0" >&2
}

die() {
  local code=$1
  shift
  printf '%s\n' "$*" >&2
  exit "$code"
}

if (( $# != 2 )); then
  usage
  exit 2
fi

input=$1
output=$2

# Prevent leading '-' in relative filenames being read as options.
if [[ $input == -* ]]; then input="./$input"; fi
if [[ $output == -* ]]; then output="./$output"; fi

if [[ ! -f $input || ! -r $input ]]; then
  die 30 'E_INPUT: input is missing, not regular, or unreadable'
fi

if [[ -d $output || -L $output ]]; then
  die 30 'E_OUTPUT: output must not be a directory or symlink'
fi

# Refuse a source/destination that resolves to the same existing file.
if [[ $input == "$output" ]]; then
  die 30 'E_PATH: input and output must be different'
fi
if [[ -e $output && $input -ef $output ]]; then
  die 30 'E_PATH: input and output refer to the same file'
fi

for tool in awk sort mktemp mv rm; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    die 20 "E_DEPENDENCY_MISSING: $tool"
  fi
done

temp_out=''
temp_err=''

cleanup() {
  local final_status=$?
  trap - EXIT

  if [[ -n $temp_out && -e $temp_out ]]; then
    if ! rm -f -- "$temp_out"; then
      printf 'E_CLEANUP: cannot remove temporary output\n' >&2
      if (( final_status == 0 )); then final_status=70; fi
    fi
  fi
  if [[ -n $temp_err && -e $temp_err ]]; then
    if ! rm -f -- "$temp_err"; then
      printf 'E_CLEANUP: cannot remove diagnostic fixture\n' >&2
      if (( final_status == 0 )); then final_status=70; fi
    fi
  fi
  exit "$final_status"
}
trap cleanup EXIT

# Both temporary files are created next to the destination.
# GNU/BSD mktemp accepts a filename template ending in XXXXXX.
temp_out=$(mktemp "${output}.tmp.XXXXXXXX") ||
  die 40 'E_TEMP: cannot create output staging file'
temp_err=$(mktemp "${output}.err.XXXXXXXX") ||
  die 40 'E_TEMP: cannot create diagnostic staging file'

# The header is written only to the private staging output.
printf 'order_id\tteam\tunits\n' > "$temp_out" ||
  die 40 'E_TEMP: cannot write output header'

# awk validates before selecting; sort orders the selected lines.
# stderr of the awk interpreter is not redirected to stdout.
LC_ALL=C awk -v errors="$temp_err" '
  BEGIN {
    FS = OFS = "\t"
    failed = 0
  }

  function reject(message, code) {
    print message > errors
    failed = code
    exit code
  }

  NR == 1 {
    if ($0 != "order_id\tteam\tstatus\tunits") {
      reject("E_HEADER: expected four-column TSV header", 21)
    }
    next
  }

  {
    if (NF != 4 ||
        $1 !~ /^A[0-9][0-9][0-9]$/ ||
        $2 !~ /^(north|south|east)$/ ||
        $3 !~ /^(PAID|HOLD|CANCELLED)$/ ||
        $4 !~ /^[0-9]+$/ ||
        length($4) > 6) {
      reject("E_ROW: invalid TSV record at line " NR, 22)
    }

    if (seen[$1]++) {
      reject("E_ROW: duplicate order id at line " NR, 22)
    }

    if ($3 == "PAID" && ($4 + 0) >= 100) {
      print $1, $2, $4
    }
  }

  END {
    if (NR == 0 && failed == 0) {
      print "E_HEADER: empty input" > errors
      failed = 21
    }
    if (failed != 0) exit failed
  }
' "$input" | LC_ALL=C sort >> "$temp_out"

# Capture BOTH stage exit codes immediately after the pipeline.
stages=( "${PIPESTATUS[@]}" )
awk_code=${stages[0]}
sort_code=${stages[1]}

if (( awk_code != 0 )); then
  # The diagnostic file contains only fixed error codes and line numbers.
  while IFS= read -r message || [[ -n $message ]]; do
    printf '%s\n' "$message" >&2
  done < "$temp_err"

  printf 'E_AWK: stage exit=%s\n' "$awk_code" >&2
  case $awk_code in
    21|22) exit "$awk_code" ;;
    *)     exit 50 ;;
  esac
fi

if (( sort_code != 0 )); then
  die 50 "E_SORT: stage exit=$sort_code"
fi

# Re-check simple output conditions; do not publish on failed staging.
if [[ ! -s $temp_out ]]; then
  die 40 'E_TEMP: staging output is empty'
fi

# Publish only after validation, filtering and sorting succeeded.
# Same-directory rename is typically atomic on local filesystems.
if mv -f -- "$temp_out" "$output"; then
  temp_out=''
else
  die 60 'E_PUBLISH: cannot replace output'
fi

printf 'OK: filtered report published\n'
exit 0
```

### 7.2. Why not use `set -e` here?

The script needs to **explicitly inspect** pipeline statuses and classify errors. `set -e` has exceptions inside `if`, `&&`, `||`, functions, and substitutions, making behavior overly context-dependent. We use `set -u` to catch unset variable expansions early, enable `pipefail`, and **inspect both stages directly via `PIPESTATUS`**, then return custom codes.

### 7.3. Why not log the raw offending data row on parse failure?

Real data can contain sensitive details or untrusted payloads including control characters. The sample logs only `E_ROW` and the line number. To debug a specific field, do so in an authorized environment with escaping/redaction; never push raw records to CI logs by default.

### 7.4. How does this version handle no-match?

The header is written first. `awk` can read all valid records without selecting any line and exit 0, and `sort` also exits 0 on empty input; final output is **header-only**, which the contract treats as success. This is not an “empty data” error because the no-match condition was specified upfront.

### 7.5. Why check `-ef`, `-L`, and `-d` on the output?

- `-ef` in Bash detects when two paths point to the **same existing file** (including hardlinks per filesystem semantics).
- `-L` rejects a destination symlink.
- `-d` prevents `mv` from moving the temp file **into a directory** instead of replacing the output file itself.

These checks provide defense-in-depth and **do not completely eliminate TOCTOU**: another actor with write access to the directory could replace the path after the check. Production requires directory ownership/ACL controls and suitable atomic publish primitives.

### 7.6. Why must the temp file reside in the destination directory?

If the staging file sits on a different filesystem and `mv` targets the output, `mv` can degrade into copy+delete, losing atomic-replace semantics of a same-filesystem rename. Creating the temp file next to output increases the chance of a same-filesystem rename, though it does not by itself guarantee crash consistency, multi-writer synchronization, or remote/network filesystem correctness.

### 7.7. Why create a separate `temp_err`?

When `awk` detects an invalid row, diagnostics go to the temp file rather than stdout (which feeds `sort`). Thus diagnostics do not pollute output records. Errors emitted by `awk`/runtime itself on stderr still appear on the diagnostic stream.

### 7.8. Which exit code takes precedence?

If `awk` returns nonzero, the script checks `awk_code` first and returns `21`/`22` for schema errors; other `awk` errors map to `50`. If `awk` succeeds but `sort` fails, the script returns `50`. When both fail, `awk`'s error is reported as the primary job cause; logging the second stage can be added in production for fuller diagnostics.

### 7.9. Avoid printing sensitive directory/file paths in generic errors

Example messages report error IDs without printing raw input/output paths. When identifying a file is necessary, log an escaped/redacted path visible only to the job owner rather than mixing credentials or internal paths into public alerts.

## 8. Running the exercise on the created fixture

After saving the script in `"$LAB_DIR/filter-orders.sh"` and reviewing its contents, invoke it directly with Bash:

```bash
bash "$LAB_DIR/filter-orders.sh" \
  "$LAB_DIR/orders.tsv" \
  "$LAB_DIR/report.tsv"
```

The execute bit is not strictly required when calling `bash` directly, though **read permission** on the script and the Bash interpreter are needed. Running `./filter-orders.sh` via its shebang requires execute permission and proper shebang/LF bytes.

### 8.1. Expected output

```text
OK: filtered report published
```

`report.tsv` contains the header and four rows as in section 2.3's table, tab-delimited.

### 8.2. Creating exact-byte expected output

```bash
printf 'order_id\tteam\tunits\n' > "$LAB_DIR/expected.tsv"
printf 'A101\tnorth\t120\n' >> "$LAB_DIR/expected.tsv"
printf 'A104\teast\t500\n' >> "$LAB_DIR/expected.tsv"
printf 'A106\tsouth\t120\n' >> "$LAB_DIR/expected.tsv"
printf 'A107\tnorth\t100\n' >> "$LAB_DIR/expected.tsv"
```

### 8.3. Comparing files instead of just eyeballing the terminal

```bash
if cmp -s "$LAB_DIR/report.tsv" "$LAB_DIR/expected.tsv"; then
  printf 'PASS: output bytes match expected TSV\n'
else
  printf 'FAIL: output differs from expected\n' >&2
fi
```

`cmp -s` is present on many GNU/BSD/POSIX-like systems, though dependency/platform availability should be checked. Here we compare **exact bytes**, appropriate since inputs and outputs are locked to LF/tab/ASCII. For real data with Unicode normalization or timestamp variation, define comparison rules per business logic rather than normalizing carelessly and hiding bugs.

### 8.4. Checking the script's exit code at the right time

```bash
if bash "$LAB_DIR/filter-orders.sh" \
     "$LAB_DIR/orders.tsv" "$LAB_DIR/report.tsv"; then
  printf 'PASS: script exited 0\n'
else
  code=$?
  printf 'FAIL: script exited %s\n' "$code" >&2
fi
```

This tests the success path and does not replace the file-equality check. A command can exit 0 yet write bad output; therefore use both assertions together.

## 9. No-match test: success with header only

Create an input with zero matching records where **every record still satisfies the schema**:

```bash
printf 'order_id\tteam\tstatus\tunits\n' > "$LAB_DIR/no-match.tsv"
printf 'A201\tnorth\tHOLD\t800\n' >> "$LAB_DIR/no-match.tsv"
printf 'A202\tsouth\tPAID\t99\n' >> "$LAB_DIR/no-match.tsv"
```

Run:

```bash
bash "$LAB_DIR/filter-orders.sh" \
  "$LAB_DIR/no-match.tsv" \
  "$LAB_DIR/no-match-report.tsv"
```

Expected: exit `0`, file contains only `order_id<TAB>team<TAB>units` and a newline. This test guards against mistaking “zero filtered matches” for a system error.

### 9.1. Why not use `grep ... || true`?

When filtering with `grep`, exit code `1` can merely indicate no-match; many scripts write `grep ... || true` and accidentally swallow **unexpected errors too**. With `awk`, selecting zero records is explicitly success while schema errors exit nonzero; no unconditional suppression is needed.

## 10. Bad-header and empty-input tests

### 10.1. Bad header

```bash
printf 'id\tteam\tstatus\tunits\n' > "$LAB_DIR/bad-header.tsv"
printf 'A301\tnorth\tPAID\t120\n' >> "$LAB_DIR/bad-header.tsv"
```

When running the script on this file, expect:

- Diagnostic contains `E_HEADER`.
- Exit `21`.
- New output file is **not published**.
- If output already existed, its old contents **remain untouched**.

### 10.2. Empty file

```bash
: > "$LAB_DIR/empty.tsv"
```

`awk` sees `NR==0` at `END`; per our code, missing header raises error `21`. Tests must verify the script does not exit 0 simply because `sort` succeeds on empty input.

### 10.3. Never point error tests at production outputs

Running a `bad-header.tsv` test with the output set to a production report filename risks unintended disruption. Put outputs inside `LAB_DIR` and write a prior sentinel to verify the “preserve file on failure” policy.

## 11. Bad-row test and errors appearing after valid filtered rows

Create a file containing a valid record **before** an invalid record:

```bash
printf 'order_id\tteam\tstatus\tunits\n' > "$LAB_DIR/bad-row.tsv"
printf 'A401\tnorth\tPAID\t150\n' >> "$LAB_DIR/bad-row.tsv"
printf 'A402\tsouth\tPAID\tnot-a-number\n' >> "$LAB_DIR/bad-row.tsv"
```

Notice what happens: `awk` may have already sent `A401...` through the pipe before hitting the bad `A402` line. `sort` can still build partial staging output. **Because we do not publish early and check `awk_code`**, the script must exit `22` and discard the staging output.

### 11.1. Duplicate keys are also errors

```bash
printf 'order_id\tteam\tstatus\tunits\n' > "$LAB_DIR/duplicate.tsv"
printf 'A501\tnorth\tPAID\t120\n' >> "$LAB_DIR/duplicate.tsv"
printf 'A501\teast\tHOLD\t220\n' >> "$LAB_DIR/duplicate.tsv"
```

The contract disallows duplicate `order_id` even when one record would be filtered out. Thus `seen[$1]++` runs on **every valid data line**, not only `PAID` lines.

### 11.2. Validating `units` prevents silent numeric coercion

`-2`, `12x`, `NaN`, empty fields, and space-only strings all fail `^[0-9]+$`. Writing `($4 + 0) >= 100` on unvalidated strings can mask source-data corruption; here we validate before any numeric evaluation.

### 11.3. Overlong/out-of-range values

`units` allows at most six digits, bounding the value range in tests and avoiding precision surprises in AWK number types. If requirements change to huge integers or decimal currency, adopt an appropriate parser/type rather than endlessly widening the string-length cap.

## 12. Testing preservation of previous output when filtering fails

Before running the bad-row test, create a sentinel report file **inside the sandbox only**:

```bash
printf 'OLD_VALID_REPORT\n' > "$LAB_DIR/preserve.tsv"
```

Invoke the script with bad-row input:

```bash
if bash "$LAB_DIR/filter-orders.sh" \
     "$LAB_DIR/bad-row.tsv" "$LAB_DIR/preserve.tsv"; then
  printf 'FAIL: expected validation error\n' >&2
else
  code=$?
  if [[ $code -eq 22 ]]; then
    printf 'PASS: validation failed with code 22\n'
  else
    printf 'FAIL: expected 22, observed %s\n' "$code" >&2
  fi
fi
```

Verify the file contents remain the exact sentinel:

```bash
if [[ $(<"$LAB_DIR/preserve.tsv") == OLD_VALID_REPORT ]]; then
  printf 'PASS: previous output preserved\n'
else
  printf 'FAIL: previous output changed\n' >&2
fi
```

`$(<file)` is a Bash-specific convenience, not POSIX `sh`. Command substitution strips trailing newlines, so this comparison checks only the sentinel's logical text; for exact bytes, use `cmp` against an expected fixture.

### 12.1. Why is this a centerpiece test?

A script using `awk ... | sort > output` typically truncates `output` **the instant the command starts**. If `awk` fails after many lines, consumers could receive a truncated report with no clear warning. Staging + status verification draws the boundary **between temporary data and published results**.

## 13. Testing missing tools using a process-scoped `PATH`

To trigger a **genuine lookup failure** without removing `awk` or `sort` from the machine, prepare an empty directory inside the sandbox and run the script using an **explicit Bash executable**, altering `PATH` for that invocation only.

### 13.1. Method

```bash
# Every directory lives under LAB_DIR; never alter machine-wide PATH.
mkdir -p "$LAB_DIR/empty-bin"

# Bash provides $BASH, typically pointing to the current Bash executable.
if PATH="$LAB_DIR/empty-bin" "$BASH" \
     "$LAB_DIR/filter-orders.sh" \
     "$LAB_DIR/orders.tsv" "$LAB_DIR/missing-tool-output.tsv"; then
  printf 'FAIL: expected a missing-tool failure\n' >&2
else
  code=$?
  if [[ $code -eq 20 ]]; then
    printf 'PASS: missing dependency detected (exit 20)\n'
  else
    printf 'FAIL: expected 20, got %s\n' "$code" >&2
  fi
fi
```

**Explanation:** Inside the **child Bash** running the script, `command -v awk` fails because the child's `PATH` contains only an empty directory. The parent process keeps its normal `PATH`, so the lab does not disrupt your terminal or other apps.

### 13.2. Preconditions and limitations

- Verify `"$BASH"` is a valid path to a trusted Bash executable in your current environment.
- `LAB_DIR/empty-bin` must be empty and non-writable by others during the test.
- The script checks `awk` first in its dependency loop, so the expected error is `E_DEPENDENCY_MISSING: awk`.
- If the Bash executable cannot launch under a restricted `PATH` due to runtime or loader dependencies, classify that as a **harness/precondition failure**, never a false pass.
- This test does not prove whether `awk` is **installed on the host**; it proves only that the tool name fails lookup in the target process.

### 13.3. Verifying no result is published

Before the test, `missing-tool-output.tsv` should not exist; after the script exits 20, it must still not exist. To test preservation of old output, create a separate sentinel first and compare exact bytes afterward.

### 13.4. Do not rely on fake tool names that might exist

An odd name like `__missing_tool_123__` might already be registered by an alias/function/shim. When testing missing dependencies, **control the lookup environment** or verify preconditions rather than relying solely on a name that “looks absent.”

## 14. Testing `sort` stage failure using a private stub

To test the `sort_code != 0` branch, create a fake `sort` executable **strictly inside a lab-private directory**. This is controlled fault injection; never put a fake `sort` into persistent system `PATH`.

### 14.1. Creating the stub

```bash
mkdir -p "$LAB_DIR/stub-bin"

printf '#!/bin/sh\nprintf "E_TEST_SORT\\n" >&2\nexit 9\n' \
  > "$LAB_DIR/stub-bin/sort"

chmod 700 "$LAB_DIR/stub-bin/sort"
```

Note: The `printf` snippet uses `\\n` **inside a shell-escaped string** to write `\n` into the stub code; if copying/writing via another tool, verify actual bytes. You can also save the stub as a two-line script via an editor inside the sandbox.

### 14.2. Running the wrapper with PATH altered only for the child

```bash
printf 'OLD_REPORT\n' > "$LAB_DIR/sort-failure-output.tsv"

if PATH="$LAB_DIR/stub-bin:$PATH" "$BASH" \
     "$LAB_DIR/filter-orders.sh" \
     "$LAB_DIR/orders.tsv" "$LAB_DIR/sort-failure-output.tsv"; then
  printf 'FAIL: expected sort failure\n' >&2
else
  code=$?
  if [[ $code -eq 50 ]]; then
    printf 'PASS: sort failure propagated as 50\n'
  else
    printf 'FAIL: expected 50, got %s\n' "$code" >&2
  fi
fi
```

Expected: the wrapper still finds real `awk` and `mktemp` from the original `PATH`, while picking the `sort` stub first. The stub exits `9`; `PIPESTATUS` can show `awk_code=0`, `sort_code=9`; the script maps that to `50` and does not publish staging output.

### 14.3. If broken pipe occurs

When the downstream stage exits early, the upstream stage can sometimes receive `SIGPIPE` if it continues writing substantial data. In that case both stages may exit nonzero. The sample script checks `awk` first; anything other than `21`/`22` also maps to `50`. Assert that **the pipeline is rejected** and old output stays intact, rather than hardcoding identical stage codes across all input sizes.

### 14.4. Keep fake `sort` strictly inside the lab

Before running real operations, ensure `PATH` injection is scoped solely to the child process as shown. Never add `$LAB_DIR/stub-bin` to `~/.bashrc`, `/etc/profile`, Windows User `PATH`, or a shared CI runner environment.

## 15. Experimenting directly with `PIPESTATUS` and `pipefail`

### 15.1. Three-process pipeline with two failing stages

```bash
set -o pipefail

sh -c 'exit 3' | sh -c 'exit 5' | cat
codes=( "${PIPESTATUS[@]}" )

printf 'stage 1=%s, stage 2=%s, stage 3=%s\n' \
  "${codes[0]}" "${codes[1]}" "${codes[2]}"
```

Typical output is `3, 5, 0`. With two failing stages, `pipefail` makes the **pipeline exit status 5** (rightmost nonzero). Yet calling `printf` alters the shell's `PIPESTATUS`, so you must **copy the array immediately** as shown.

### 15.2. Why not save `$?` first and read `PIPESTATUS` afterward?

```bash
# Anti-pattern:
# false | true
# overall=$?
# stages=( "${PIPESTATUS[@]}" )
```

The assignment `overall=$?` is itself a simple command and can reset `PIPESTATUS`. When you need both, **copy the array first**, then compute overall per Bash `pipefail` rules or log from stage codes.

### 15.3. Computing overall from the saved array

```bash
codes=( 3 5 0 )
overall=0
for code in "${codes[@]}"; do
  if (( code != 0 )); then
    overall=$code
  fi
done
printf 'rightmost nonzero status=%s\n' "$overall"
```

Iterating left to right and overwriting `overall` on each nonzero yields the rightmost nonzero stage status. This illustrates Bash `pipefail` logic; applications should also store **stage names** to identify the error source.

### 15.4. Do not insert logging before saving the array

Even a `:` (no-op), `echo`, or assignment can wipe the previous pipeline's array. Place `codes=( "${PIPESTATUS[@]}" )` on the **very first line after the pipeline**.

## 16. Testing when `awk` fails while `sort` succeeds

A bad-header or bad-row file causes `awk` to exit nonzero. `sort` may still receive zero or partial records and exit `0`.

```bash
set -o pipefail

LC_ALL=C awk 'BEGIN {exit 22}' | LC_ALL=C sort
codes=( "${PIPESTATUS[@]}" )

printf 'awk=%s sort=%s\n' "${codes[0]}" "${codes[1]}"
```

In a Bash environment with `awk`/`sort` available, expect `awk=22, sort=0`. Without `pipefail`, `$?` of the pipeline would be `0`. This is precisely why the script blocks publishing after validation failure.

### 16.1. A stage fails after emitting valid partial stdout

For instance, `awk` can emit record `A101` before encountering invalid row `A402`. If downstream reads stdout and ignores status, the report can look plausible yet be **incomplete**. Checking stage status is mandatory whenever data can be partially processed.

### 16.2. A stage exits 0 yet output is still wrong

The `sort` stage can exit 0 on schema-invalid data because it merely sorts strings. Hence upstream schema validation and final expected-output assertions are required; `pipefail` is not a data validator.

## 17. Short checklist for every manual test run

Before moving to the POSIX `sh` guide, run this verification sequence:

1. **Start from private fixtures:** never use customer/production files.
2. **Record expected status:** success 0, missing tool 20, bad header 21, bad row 22, sort failure 50.
3. **Record expected stdout/stderr:** script success log on stdout; error identifier on stderr; report data inside output file.
4. **Check output wasn't truncated:** create an old sentinel and compare before/after negative cases.
5. **Observe cleanup:** `.tmp.XXXXXXXX` and `.err.XXXXXXXX` files created by the script should be cleaned per policy on normal exit.
6. **Restore test environment:** keep fake `PATH`s from leaking to other commands; use process-scoped assignments as shown.
7. **Verify CI harness:** tests expecting script failure **must make the harness PASS** when receiving the expected code, without falsely turning the test suite red.
8. **Record true root cause:** if the script reports an unexpected code, do not relax tests to pass; re-check preconditions, shell, runtime, or file permissions.

These steps turn “seeing an error message” into **testing with deterministic inputs, behavior, and postconditions**.

## 18. When only POSIX `sh` is available: split stages and check sequentially

Traditional POSIX `sh` is not required to support `pipefail` or Bash `PIPESTATUS`. A clear alternative is running **each stage as a separate command**, writing to test-owned temporary files, checking status immediately, and only then advancing to the next stage.

### 18.1. Structure

```text
INPUT.tsv
    |
    v
awk validate+filter -> temp_raw (check awk exit)
    |
    v
sort temp_raw -> temp_sorted (check sort exit)
    |
    v
printf header -> temp_final (check header write)
    |
    v
cat temp_sorted >> temp_final (check append)
    |
    v
mv temp_final OUTPUT (only when all PASS)
```

This structure is no longer a **direct `|` pipeline** between `awk` and `sort`, yet remains a **staged data-processing pipeline**. It illustrates a trade-off: extra temporary storage and I/O in exchange for unambiguous status checks in shells lacking `pipefail`.

### 18.2. POSIX-shell-style version

This sample uses portable `sh` syntax, POSIX-style `awk`/`sort`/`cat`/`mv`, and `mktemp` as a **non-POSIX external dependency** to verify per platform. Use only in a sandbox with a controlled writable directory.

```sh
#!/bin/sh
# filter-orders-portable.sh INPUT.tsv OUTPUT.tsv

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s INPUT.tsv OUTPUT.tsv\n' "$0" >&2
    exit 2
fi

input=$1
output=$2

# Make relative names beginning with '-' safe for ordinary utilities.
case $input in -*) input="./$input" ;; esac
case $output in -*) output="./$output" ;; esac

if [ ! -f "$input" ] || [ ! -r "$input" ]; then
    printf 'E_INPUT: not a readable regular file\n' >&2
    exit 30
fi

if [ -d "$output" ] || [ -L "$output" ]; then
    printf 'E_OUTPUT: directory or symlink is not allowed\n' >&2
    exit 30
fi

if [ "$input" = "$output" ]; then
    printf 'E_PATH: same input and output name\n' >&2
    exit 30
fi

for dependency in awk sort mktemp mv rm cat; do
    if ! command -v "$dependency" >/dev/null 2>&1; then
        printf 'E_DEPENDENCY_MISSING: %s\n' "$dependency" >&2
        exit 20
    fi
done

raw=''
sorted=''
final=''
errors=''

cleanup() {
    saved_status=$?
    trap - 0
    [ -z "$raw" ] || rm -f "$raw"
    [ -z "$sorted" ] || rm -f "$sorted"
    [ -z "$final" ] || rm -f "$final"
    [ -z "$errors" ] || rm -f "$errors"
    exit "$saved_status"
}
trap 'cleanup' 0

raw=$(mktemp "${output}.raw.XXXXXXXX") || exit 40
sorted=$(mktemp "${output}.sorted.XXXXXXXX") || exit 40
final=$(mktemp "${output}.final.XXXXXXXX") || exit 40
errors=$(mktemp "${output}.errors.XXXXXXXX") || exit 40

LC_ALL=C awk -v errors="$errors" '
  BEGIN { FS=OFS="\t"; failed=0 }

  function reject(message, code) {
    print message > errors
    failed=code
    exit code
  }

  NR == 1 {
    if ($0 != "order_id\tteam\tstatus\tunits")
      reject("E_HEADER: invalid header", 21)
    next
  }

  {
    if (NF!=4 ||
        $1 !~ /^A[0-9][0-9][0-9]$/ ||
        $2 !~ /^(north|south|east)$/ ||
        $3 !~ /^(PAID|HOLD|CANCELLED)$/ ||
        $4 !~ /^[0-9]+$/ || length($4)>6)
      reject("E_ROW: invalid row at line " NR, 22)

    if (seen[$1]++)
      reject("E_ROW: duplicate id at line " NR, 22)

    if ($3=="PAID" && ($4+0)>=100)
      print $1,$2,$4
  }

  END {
    if (NR==0 && failed==0) {
      print "E_HEADER: empty input" > errors
      failed=21
    }
    if (failed!=0) exit failed
  }
' "$input" > "$raw"
awk_status=$?

if [ "$awk_status" -ne 0 ]; then
    while IFS= read -r message || [ -n "$message" ]; do
        printf '%s\n' "$message" >&2
    done < "$errors"

    case $awk_status in
        21|22) exit "$awk_status" ;;
        *) printf 'E_AWK: failed\n' >&2; exit 50 ;;
    esac
fi

if ! LC_ALL=C sort "$raw" > "$sorted"; then
    printf 'E_SORT: failed\n' >&2
    exit 50
fi

printf 'order_id\tteam\tunits\n' > "$final" || exit 40
cat "$sorted" >> "$final" || exit 40

if ! mv -f "$final" "$output"; then
    printf 'E_PUBLISH: failed\n' >&2
    exit 60
fi
final=''
printf 'OK: report published\n'
exit 0
```

### 18.3. Portability limits must be stated explicitly

This sample **uses no Bash-only syntax**, yet using `#!/bin/sh` does not mean it “runs everywhere” automatically. `mktemp` template syntax, `test -L`, symlink behavior, filesystem semantics, and `awk`/`sort` availability can vary. If you must support a specific POSIX shell/image, verify in CI on that exact implementation.

### 18.4. Check cleanup failures in production

`cleanup` in the POSIX sample preserves the main exit code, yet does not classify file-removal failures in detail. When cleanup can impact safety/disk space/permissions, production needs explicit error codes and logging. Never use `rm -rf` on paths derived from untrusted input to “keep it simple.”

### 18.5. Comparison with the Bash pipeline version

| Criterion | Bash + `PIPESTATUS` | Sequential POSIX-style |
| --- | --- | --- |
| Data transport | Pipe between `awk` and `sort` | Temp files between stages |
| Per-stage observation | `PIPESTATUS` must be copied immediately | Capture `$?` after each command |
| Temp disk | Output/diagnostic | Raw/sorted/final/diagnostic |
| POSIX `sh` support | No, Bash-specific | Core syntax near POSIX |
| Seeing which stage failed | Needs array/status handling | Clear from execution order |
| Streaming capability | Better for some workloads | Extra disk I/O |
| Safe publishing | Requires staging/publish | Requires staging/publish |
| No-match handling | Both accept | Both accept |

### 18.6. No need to force one approach on every system

If Bash is a pinned dependency, pipeline + `pipefail`/`PIPESTATUS` is concise and expresses the stages naturally. If you must run across `sh` implementations, sequential staging checks every status without relying on extensions. When schemas grow more complex, consider writing the pipeline in Python/Rust/Go/.NET with strongly typed parsers and error handling.

## 19. Capturing stdout/stderr per stage separately

A pipeline normally sends `awk`'s stdout into `sort`'s stdin; each process's stderr defaults to the job's shared stderr. To tell which stage emitted a diagnostic, you can:

1. Run stages sequentially with per-stage stderr redirected to temp files inside the sandbox.
2. Have each stage wrapper emit standardized error identifiers.
3. Emit structured logs tagged with stage name/job ID.
4. Use a process supervisor/test harness supporting stream capture.

### 19.1. Do not merge stderr into pipeline data

```sh
# Anti-pattern when downstream expects TSV:
# awk ... 2>&1 | sort
```

If `awk` writes `E_ROW` to stderr, `2>&1` sends that diagnostic line into `sort` as if it were a data record. The result might look like TSV while violating the contract.

### 19.2. Log files are not report files

Scripts should separate streams: stdout/record data belongs to downstream consumers; stderr/log diagnostics belong to operators. When the report is written to an output file, wrapper stdout should emit only an `OK`/status summary, never mixing data records with warnings.

### 19.3. Be careful with `tee`

`tee` lets you view output and write a file simultaneously, yet introduces another stage that can fail. If `tee` fails while `sort` succeeds, default pipeline status can mask the error; check `pipefail`/`PIPESTATUS` and never point `tee` directly at the published output if avoiding partial writes matters.

### 19.4. Commands that only print warnings to stderr

A tool can exit `0` while printing warnings. Deciding whether warnings count as failure/skip must follow **the tool or product contract**, not simply `[ -s stderr.log ]`. Conversely, a tool exiting nonzero with empty stderr must still be caught.

## 20. When pipelines process large datasets

### 20.1. `awk` can stream, `sort` may require disk

`awk` can read line by line, filter records, and emit stdout incrementally, whereas `sort` typically buffers data or uses external merge/temp files depending on size. With millions of records, verify disk/temp-directory/quota limits and `sort` memory policies.

### 20.2. Numeric and field size limits

The exercise schema caps `units` at 6 digits for simple numeric comparisons. If `units` involves decimals, currency, or integers exceeding AWK/runtime precision, use an appropriate parser/data type. Never silently coerce unvalidated inputs numerically.

### 20.3. Never use `for line in $(cat file)`

This pattern breaks record boundaries on spaces, tabs, newlines, and command substitution. Use a streaming parser like `awk`, `while IFS= read -r` where formats permit, or a contract-compliant TSV/CSV/JSON library.

### 20.4. Duplicate checks consume memory

`seen[$1]++` retains all IDs in an associative array. On massive datasets, memory grows with record count. It can be replaced by sort+unique detection or a database, though each option carries its own error/streaming contract. Do not deploy unbenchmarked logic to production just because small fixtures pass.

### 20.5. Multiple writers and output consistency

Two jobs writing to the same output path can rename over each other even if each uses its own temp file. Production should use locks, unique per-run outputs, versioning, compare-and-swap, or publish manifests; never treat bare rename as complete concurrency control.

### 20.6. Early termination conditions

When `awk` detects an error early, it can stop while the pipeline processes buffered data. In tests, observe final statuses and cleanup without assuming all stages stop instantaneously in lockstep or that stderr is always ordered relative to stdout.

## 21. Missing-tool tests and stage-failure tests are two distinct test classes

| Question | Missing dependency test | Stage runtime failure test |
| --- | --- | --- |
| Executable found? | No (in target environment) | Yes |
| Tool process spawned? | Normally not yet | Yes |
| Expected exit code | Guard returns `20` | Wrapper maps `50` or schema error `21`/`22` |
| Key indicator | `E_DEPENDENCY_MISSING` | `E_AWK`/`E_SORT` or `E_ROW` |
| Fault injection | Process-scoped empty `PATH` | Private stub returning 9 |
| Main risk | Script continues without validator | Stage fails yet downstream returns 0 |
| Postcondition | Nothing published | Nothing published |
| Remediation | Fix image/`PATH` | Handle status/executability/tool contract |

### 21.1. Do not rely on exit 127 as sole proof

A program can **exit 127 itself** after successfully reaching `main`, and a shell can also return 127 on lookup failure. To prove “missing tool,” create an environment where lookup fails and observe the guard; to prove “tool ran and failed,” use a real stub executable returning a known exit code.

### 21.2. Never delete real utilities to simulate errors

Do not uninstall `awk`/`sort`/`git` on a shared runner, do not `chmod -x` system binaries, and do not modify Windows Machine `PATH`. Good tests are **repeatable** without harming other tasks.

## 22. PowerShell: object pipelines differ from Bash text pipelines

In PowerShell, cmdlets such as `Import-Csv`, `Where-Object`, `Sort-Object`, `Select-Object`, and `Export-Csv` typically pass **.NET objects** down the pipeline, rather than raw tab-delimited bytes. This excels when working with typed properties, yet differs from Bash's `awk | sort`.

### 22.1. Short illustration using an object pipeline

```powershell
# Conceptual illustration on a verified TSV file:
$rows = Import-Csv -LiteralPath './orders.tsv' -Delimiter "`t"
$selected = $rows |
    Where-Object {
        $_.status -ceq 'PAID' -and [int]$_.units -ge 100
    } |
    Sort-Object -Property order_id |
    Select-Object order_id, team, units
```

In this snippet, casting `[int]$_.units` can throw or coerce unexpectedly on malformed input. Thus **do not use this as a production validator**. `Export-Csv -Delimiter "`t"` can quote fields and vary in encoding/newlines across PowerShell versions, so it does not automatically yield the **exact same bytes** as the AWK report. For byte-level contracts, use an explicitly configured writer.

### 22.2. `$?` does not replace `$LASTEXITCODE`

- `$?` is PowerShell's Boolean success indicator for PowerShell commands/pipelines.
- `$LASTEXITCODE` is the most recent native executable exit code per PowerShell semantics.
- Cmdlet non-terminating errors might not become terminating exceptions unless `-ErrorAction Stop` or an equivalent mechanism is used.
- PowerShell 7.x has settings governing native command errors; do not assume PowerShell 7.x behaves identically to Windows PowerShell 5.1.

### 22.3. Capturing a native exit code immediately after a command

```powershell
# On Windows with verified ComSpec:
& $env:ComSpec /D /C 'exit /B 9'
$nativeCode = $LASTEXITCODE

if ($nativeCode -ne 9) {
    throw "Expected native exit 9; got $nativeCode"
}
Write-Output 'PASS: native stage failure captured'
```

This tests a native process on Windows, distinct from cmdlet error records from `Import-Csv`. On macOS/Linux PowerShell, use an OS-appropriate executable instead of assuming `cmd.exe` exists.

### 22.4. `-ErrorAction Stop` for required cmdlets

```powershell
try {
    $item = Get-Item -LiteralPath './input.tsv' -ErrorAction Stop
    Write-Output "Input exists: $($item.Name)"
}
catch {
    [Console]::Error.WriteLine('E_INPUT: cannot read required input')
    # Harness/application must translate into nonzero status per contract.
}
```

A `catch` block that only logs and lets the script continue can leave the job reporting success. Either `throw`, `exit nonzero`, or return an error record handled properly by the caller. Never write `catch { "PASS" }` across all exceptions in negative tests, as it masks harness failures.

## 23. PowerShell 7+ solution: validate TSV and emit UTF-8/LF

This is a **different-language implementation preserving the exact same data contract**. The sample requires PowerShell 7+ and **loads the entire file into memory**; it fits small fixtures rather than gigabyte-scale streaming. It does not invoke native `awk`/`sort`, so failure checks cover **.NET I/O and PowerShell logic** instead of `PIPESTATUS`.

### 23.1. Code `filter-orders.ps1`

```powershell
# Requires PowerShell 7+ for this training implementation.
param(
    [Parameter(Mandatory=$true)][string]$InputPath,
    [Parameter(Mandatory=$true)][string]$OutputPath
)

$ErrorActionPreference = 'Stop'
$status = 0
$tempPath = $null

try {
    $inputFull = [IO.Path]::GetFullPath($InputPath)
    $outputFull = [IO.Path]::GetFullPath($OutputPath)

    if ([StringComparer]::OrdinalIgnoreCase.Equals($inputFull, $outputFull)) {
        throw 'E_PATH: input and output must differ'
    }
    if (-not [IO.File]::Exists($inputFull)) {
        throw 'E_INPUT: input file is missing'
    }
    if ([IO.Directory]::Exists($outputFull)) {
        throw 'E_OUTPUT: destination is a directory'
    }

    # Reject a symbolic-link destination in this controlled lab.
    if ([IO.File]::Exists($outputFull)) {
        $attributes = [IO.File]::GetAttributes($outputFull)
        if (($attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw 'E_OUTPUT: destination is a symbolic link'
        }
    }

    $bytes = [IO.File]::ReadAllBytes($inputFull)
    if ($bytes.Length -eq 0) {
        throw 'E_HEADER: input is empty'
    }
    if ($bytes.Length -ge 3 -and
        $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and
        $bytes[2] -eq 0xBF) {
        throw 'E_ENCODING: UTF-8 BOM is not allowed'
    }

    $utf8Strict = [Text.UTF8Encoding]::new($false, $true)
    $data = $utf8Strict.GetString($bytes)

    if ($data.Contains("`r") -or -not $data.EndsWith("`n")) {
        throw 'E_FORMAT: require LF lines, ending with LF'
    }

    $lines = $data.Split([char]10)
    $expectedHeader = "order_id`tteam`tstatus`tunits"
    if ($lines[0] -cne $expectedHeader) {
        throw 'E_HEADER: invalid TSV header'
    }

    $seen = [Collections.Generic.HashSet[string]]::new(
        [StringComparer]::Ordinal
    )
    $selected = [Collections.Generic.List[object]]::new()

    # Final Split element is empty because the file ends in LF.
    for ($i = 1; $i -lt ($lines.Length - 1); $i++) {
        $parts = $lines[$i].Split([char]9)
        $lineNumber = $i + 1

        if ($parts.Length -ne 4 -or
            $parts[0] -cnotmatch '^A[0-9][0-9][0-9]$' -or
            $parts[1] -cnotmatch '^(north|south|east)$' -or
            $parts[2] -cnotmatch '^(PAID|HOLD|CANCELLED)$' -or
            $parts[3] -cnotmatch '^[0-9]+$' -or
            $parts[3].Length -gt 6) {
            throw "E_ROW: invalid TSV record at line $lineNumber"
        }

        if (-not $seen.Add($parts[0])) {
            throw "E_ROW: duplicate order id at line $lineNumber"
        }

        $units = [int]::Parse(
            $parts[3],
            [Globalization.CultureInfo]::InvariantCulture
        )

        if ($parts[2] -ceq 'PAID' -and $units -ge 100) {
            $selected.Add([PSCustomObject]@{
                order_id = $parts[0]
                team     = $parts[1]
                units    = $parts[3]
            })
        }
    }

    # IDs are fixed-format ASCII and sort consistently for this lab.
    $sorted = @($selected | Sort-Object -Property order_id)

    $outLines = [Collections.Generic.List[string]]::new()
    $outLines.Add("order_id`tteam`tunits")
    foreach ($record in $sorted) {
        $outLines.Add(
            "$($record.order_id)`t$($record.team)`t$($record.units)"
        )
    }

    $outputText = ($outLines -join "`n") + "`n"
    $parent = [IO.Path]::GetDirectoryName($outputFull)
    if (-not [IO.Directory]::Exists($parent)) {
        throw 'E_OUTPUT: destination directory does not exist'
    }

    # Same-directory, create-new staging file prevents overwrite.
    $tempPath = [IO.Path]::Combine(
        $parent, ('orders-' + [Guid]::NewGuid().ToString('N') + '.tmp')
    )
    $outputBytes = [Text.UTF8Encoding]::new($false).GetBytes($outputText)

    $stream = [IO.File]::Open(
        $tempPath,
        [IO.FileMode]::CreateNew,
        [IO.FileAccess]::Write,
        [IO.FileShare]::None
    )
    try {
        $stream.Write($outputBytes, 0, $outputBytes.Length)
    }
    finally {
        $stream.Dispose()
    }

    if ([IO.File]::Exists($outputFull)) {
        [IO.File]::Replace($tempPath, $outputFull, $null)
    }
    else {
        [IO.File]::Move($tempPath, $outputFull)
    }
    $tempPath = $null

    [Console]::Out.WriteLine('OK: report published')
}
catch {
    [Console]::Error.WriteLine('E_FILTER: ' + $_.Exception.Message)
    $status = 1
}
finally {
    if ($null -ne $tempPath -and [IO.File]::Exists($tempPath)) {
        try {
            [IO.File]::Delete($tempPath)
        }
        catch {
            [Console]::Error.WriteLine('E_CLEANUP: temp removal failed')
            if ($status -eq 0) { $status = 70 }
        }
    }
}

exit $status
```

### 23.2. Differences in error codes

The PowerShell version exits `1` for caught filter/I/O errors (and `70` on cleanup failure after success); it does not yet map the full `20`/`21`/`22`/`50` table of the Bash version. For a **cross-platform unified CLI contract**, define custom exceptions/error categories and map them to explicit exit codes, paired with integration tests on target OSes.

### 23.3. Byte-level output comparison

This version explicitly writes UTF-8 **without BOM** and `\n`; small-fixture outputs can be byte-compared directly against the Bash expected TSV. Switching to `Export-Csv` could introduce quoting or encoding/newline differences across versions; tests would have to adjust accordingly.

### 23.4. Output protection and atomicity limits

`File.Replace` and `File.Move` behaviors depend on .NET/OS/filesystem and permissions. For hardlinked destinations, concurrent writers, network filesystems, or raced symlinks, the sample is not a universal secure publish API. Use an application-managed output directory; production requires policies for locking, inode identity, durability, and permissions.

### 23.5. Why not just check `$?` after `Sort-Object` and declare success?

PowerShell can encounter terminating or non-terminating errors in earlier cmdlets, or yield collections failing business constraints. The script uses exceptions + full-input validation before publishing, providing clearer failure gates. If native executables enter the pipeline, check `$LASTEXITCODE` for that process per version.

### 23.6. Memory limit

The PowerShell implementation reads the entire file and allocates collections, so memory scales with input size. The Bash `awk | sort` version streams input and lets `sort` manage buffering/external merges. For large files, use streaming readers, external sorting, or a database while preserving error/publish contracts.

## 24. CMD: wrapper controlling PowerShell and preserving `ERRORLEVEL`

Windows CMD offers `findstr` and `sort.exe`, which are awkward for numeric/schema TSV validation compared to AWK or PowerShell objects. A batch wrapper can check the interpreter, invoke a reviewed PowerShell script, capture `ERRORLEVEL` immediately, and propagate it.

### 24.1. Illustrative batch wrapper

```bat
@echo off
setlocal

if "%~2"=="" (
    echo E_USAGE: input and output paths required 1>&2
    exit /B 2
)

where.exe pwsh.exe >nul 2>nul
if errorlevel 1 (
    echo E_DEPENDENCY_MISSING: pwsh.exe 1>&2
    exit /B 20
)

rem PowerShell script path must be controlled and reviewed.
pwsh.exe -NoProfile -File ".\filter-orders.ps1" "%~1" "%~2"
set "child_code=%ERRORLEVEL%"

if not "%child_code%"=="0" (
    echo E_PIPELINE: PowerShell returned %child_code% 1>&2
    exit /B %child_code%
)

echo OK: wrapper completed
exit /B 0
```

This snippet uses Windows CMD semantics, not `/bin/sh`. It assumes `pwsh.exe` is installed and `filter-orders.ps1` resides in the expected **working directory**; production should use a trusted absolute script path per deployment rather than relying on CWD.

### 24.2. Why save `%ERRORLEVEL%` immediately?

`echo`, `where.exe`, or other commands overwrite status. `set "child_code=%ERRORLEVEL%"` sits **immediately after `pwsh.exe` and outside any parenthesized block**, avoiding CMD percent-expansion at block parse time.

### 24.3. `if errorlevel 1` does not mean “equals 1”

`if errorlevel N` in CMD normally checks whether status is at least `N`. To distinguish codes 20 and 50, capture the status and compare per batch expansion rules. Note that an environment variable literally named `ERRORLEVEL` can shadow `%ERRORLEVEL%` in some cases.

### 24.4. CMD pipelines can also mask errors

In batch `producer | sort.exe > report.txt`, the final status lacks per-stage codes like Bash's `PIPESTATUS`. Do not port the Bash solution directly to CMD; separate stages and check each command, or use PowerShell/.NET with explicit error contracts.

### 24.5. Code 9009 does not replace discovery tests

CMD often uses status `9009` when a command is not found in certain contexts, yet that is neither POSIX 127 nor a universal code across Windows launchers. Wrapper tests should check `where.exe`/API semantics and emit an app-defined error identifier.

## 25. Testing the PowerShell script on the same fixture

### 25.1. Invocation

```powershell
# PowerShell 7+; fixtures reside in the sandbox:
& pwsh -NoProfile -File './filter-orders.ps1' `
    './orders.tsv' './report-from-powershell.tsv'
$code = $LASTEXITCODE

if ($code -ne 0) {
    throw "Expected success but got exit $code"
}
```

`& pwsh ...` spawns a native child process from the PowerShell parent, making `$LASTEXITCODE` the primary check. Dot-sourcing or running in the same session changes error propagation; test the exact invocation style used by CI/Task Scheduler.

### 25.2. Negative test with bad header

```powershell
& pwsh -NoProfile -File './filter-orders.ps1' `
    './bad-header.tsv' './existing-report.tsv'
$code = $LASTEXITCODE

if ($code -eq 0) {
    throw 'FAIL: bad header unexpectedly accepted'
}
Write-Output "PASS: bad header rejected (exit $code)"
```

The PowerShell sample returns `1` for input errors instead of Bash's `21`. When downstream cares about error categories, assert stable error IDs on a controlled diagnostic channel, or extend the script to map uniform exit codes.

### 25.3. Do not assume PowerShell 5.1 behaves like 7+

`[Text.UTF8Encoding]::new`, default encodings, `Export-Csv`, and native `argv`/error preferences differ across versions. If Windows PowerShell 5.1 is a target, write and test a compatible variant rather than claiming 7+ code is portable.

### 25.4. Testing zero/one/many output records

PowerShell pipelines can yield 0, 1, or many objects. `@(...)` preserves array shape in the sample, yet you should still test no-match, single-match, and multi-match cases against distinct expected outputs.

### 25.5. Checking bytes on Windows

If a fixture is created in a Windows editor, it may accidentally gain CRLF/BOM. The PowerShell sample deliberately rejects such input instead of normalizing silently. Use a fixture generator with exact bytes; never assume “tabs look right visually” is enough.

## 26. Comparing Bash, POSIX `sh`, PowerShell, and CMD

| Item | Bash | Sequential POSIX `sh` | PowerShell 7+ | CMD |
| --- | --- | --- | --- | --- |
| Data between stages | Byte/text pipe | Temp files | Objects or .NET bytes | Byte/text streams |
| Numeric TSV filtering | `awk` | `awk` | .NET parsing/objects | Often external tools |
| Sorting | `sort` | `sort` | `Sort-Object` | `sort.exe` or external tool |
| Capturing pipeline status | `pipefail`/`PIPESTATUS` | Separate invocations | Cmdlet exceptions and native `$LASTEXITCODE` | `ERRORLEVEL` of last command |
| Separating stdout/stderr | File descriptors 1/2 | Same | Success/error streams and native streams | Redirection 1/2 |
| Avoiding publish on error | Temp + status check | Staged files + checks | Temp + exception/status | Wrapper must propagate |
| Missing-tool check | `command -v` | `command -v` | `Get-Command` | `where.exe` |
| Encoding normalization | Input contract + locale | Input contract + locale | Explicit UTF-8 APIs | Watch code pages |
| Common pitfalls | Early stage masked | Forgetting status checks | Non-terminating errors/native exit | Block expansion, stale `ERRORLEVEL` |
| Runs everywhere? | Not automatically | Check utilities/FS | Needs matching PowerShell/runtime | Windows CMD |

### 26.1. One command name can point to different tools

`sort` on GNU/Linux, macOS, BusyBox, and Windows CMD/PowerShell has different implementations, options, and locales. Passing tests on a laptop do not prove the script works inside a production container.

### 26.2. Exact bytes across every version are not always mandatory

If the contract states “right records and order,” schema-parsed logical values can be compared. If the contract states “UTF-8 LF TSV without BOM,” compare exact bytes or decode strictly and verify line endings/tabs as done here.

## 27. Test matrix for the pipeline

| Test ID | Input / condition | Expected Bash exit | Output/postcondition |
| --- | --- | ---: | --- |
| T01 | Sample 8-record file | 0 | 4 selected lines + header, ordered |
| T02 | File with zero matching records | 0 | Header only |
| T03 | Completely empty file | 21 | Not published |
| T04 | Header with one wrong column name | 21 | Not published |
| T05 | Wrong column count | 22 | Not published |
| T06 | Non-integer `units` | 22 | Not published |
| T07 | Negative or overlong `units` | 22 | Not published |
| T08 | Duplicate `order_id` | 22 | Not published |
| T09 | Bad record after a valid record | 22 | Prior output preserved |
| T10 | `awk` missing in child `PATH` | 20 | No result created |
| T11 | `sort` stub returns exit 9 | 50 | Prior result unchanged |
| T12 | Missing/unreadable input | 30 | Clear diagnostic |
| T13 | Input and output same file/inode | 30 | Input preserved |
| T14 | Output is directory or symlink | 30 | Not published |
| T15 | Destination directory unwritable | 40 or 60 depending on fail point | Never reported as success |
| T16 | Temp write denied / disk full | 40 or 50 depending on stage | Not published |
| T17 | Tool exits 0 yet writes wrong data | Depends on harness | Equality/schema test must FAIL |
| T18 | Input has CRLF/BOM | 21 or 22 depending on bytes | Not published |
| T19 | Exactly one matching record | 0 | Header + one record |
| T20 | Thousands of records | 0 within limits | Sorted, no duplicates |
| T21 | Two jobs writing same path | Needs dedicated policy | Temp rename alone is insufficient |
| T22 | Stage crash/timeout | Nonzero/harness timeout | Cleanup and no success report |
| T23 | Running `sh` on Bash-only script | Nonzero | Must not publish |
| T24 | Missing `mktemp` or `mv` | 20 | Fail-fast before processing |

### 27.1. Separate environment tests from data tests

A bad-row test is meaningful only if `awk`/`sort` work in the test environment. If `PATH` lacks `awk`, expecting 22 and getting 20 is a **harness precondition failure**, not proof the validation code failed.

### 27.2. Permission tests must run under an appropriate identity

An “unwritable directory” test running as `root` may still succeed due to privileges; Windows ACLs and `noexec` differ from Unix. Use a disposable environment and an ordinary user with controlled permissions.

### 27.3. Requirement changes must update the test contract

If product changes the filter from `units>=100` to `units>=200`, update expected results, fixtures, error policies, and documentation together. Never “patch tests to green” when logic diverged.

## 28. Reproducible test harness structure

```text
test-suite/
  fixtures/
    orders-good.tsv
    orders-no-match.tsv
    orders-bad-header.tsv
    orders-bad-row.tsv
    orders-duplicate.tsv
  expected/
    report-good.tsv
    report-header-only.tsv
  run/
    <private-per-test-directory>
  scripts/
    filter-orders.sh
    filter-orders.ps1
  tests/
    test-success
    test-missing-tool
    test-sort-failure
    test-no-partial-publish
```

This layout is structural guidance only; within the current worker task scope, **only the assigned Markdown documentation files are written**—do not create these illustrative files/folders inside the real repository.

### 28.1. Dedicated workspace per test

If multiple CI jobs share `report.tsv`, tests can overwrite one another. Use a private workspace or unique output path per test/job to avoid false passes/failures from contention.

### 28.2. Golden files and exact bytes

When the contract locks UTF-8 LF, generate expected files with an appropriate generator and check bytes. Never let an editor silently convert LF to CRLF without updating the expected contract.

### 28.3. Harness must return its own status

When a script is deliberately expected to exit 22, the harness itself must exit `0` if the code matches and output is untouched; exit nonzero if the script unexpectedly succeeds. Never let an “expected failure” turn the whole suite red when the application behaved properly.

### 28.4. Use explicit assertions

`set -e` has exceptions in `if`, `&&`/`||`, and functions. For negative tests, use `if script; then fail; else code=$?; assert; fi` so statuses are never missed.

### 28.5. Do not assert exact localized error text

Utilities can emit differing diagnostics across GNU/BSD/locales. For self-authored code, use error identifiers like `E_ROW`/`E_SORT`; avoid asserting full system wording unnecessarily.

## 29. Building a small assertion harness for CI

When testing a script **expected to fail**, the test itself must return `0` when the script behaves properly and nonzero when it misbehaves. You can write a Bash helper like:

```bash
assert_exit() {
  local expected=$1
  shift

  local observed=0
  if "$@"; then
    observed=0
  else
    observed=$?
  fi

  if (( observed != expected )); then
    printf 'FAIL: expected exit %s, got %s\n' \
      "$expected" "$observed" >&2
    return 1
  fi

  printf 'PASS: observed expected exit %s\n' "$expected"
  return 0
}
```

Example using stub `sh -c 'exit N'` with no system side effects:

```bash
assert_exit 0 sh -c 'exit 0'
assert_exit 9 sh -c 'exit 9'
```

### 29.1. Using the helper with the lab script

```bash
assert_exit 0 "$BASH" "$LAB_DIR/filter-orders.sh" \
  "$LAB_DIR/orders.tsv" "$LAB_DIR/ci-good.tsv"

assert_exit 22 "$BASH" "$LAB_DIR/filter-orders.sh" \
  "$LAB_DIR/bad-row.tsv" "$LAB_DIR/ci-bad.tsv"
```

This **asserts only the exit code**. Add `cmp`/schema checks and verify “not published” before declaring the test complete.

### 29.2. Call the helper in CI so failures are never masked

If you follow `assert_exit ...` with an unconditional `echo done` and `exit 0`, the test suite can still report green when an assertion failed. The CI harness must propagate error status from the test helper. Use a test framework or check each testcase's explicit exit rather than looking for `PASS` in logs.

### 29.3. Valid data but wrong output

A stub could exit `0` while writing garbage text. `assert_exit 0` would still PASS, so you need an **oracle**: expected bytes, schema, row counts, sort order, and filter accuracy. That is the difference between **process success** and **application correctness**.

### 29.4. Tests must not expose sensitive data

When testing inputs containing secrets in real systems, never log raw command arguments, the full environment, or data rows to CI logs. This exercise uses sentinels and non-sensitive fixtures so expected statuses can be printed safely.

## 30. Raising difficulty: changing rules while preserving error policy

A reliable pipeline adapts when business rules change without losing validation or categorized error handling.

### 30.1. Parameterizing the filter threshold

Suppose the threshold `100` is no longer hardcoded, but passed via CLI:

```text
filter-orders.sh INPUT.tsv OUTPUT.tsv MIN_UNITS
```

New requirements:

- `MIN_UNITS` must be a non-negative ASCII integer within the supported range.
- If missing/invalid, return a usage code before touching output.
- Threshold `0` permits all valid `PAID` orders.
- A threshold larger than all `units` produces a valid header-only output.
- Never splice the parameter value directly into an AWK source-code snippet.

### 30.2. Passing parameters into AWK without `eval`

After validating the CLI input, use `-v`:

```bash
# Illustrates replacing hardcoded 100:
min_units=200

LC_ALL=C awk -v threshold="$min_units" '
  BEGIN {FS=OFS="\t"}
  NR>1 && $3=="PAID" && ($4+0)>=threshold {
    print $1,$2,$4
  }
' "$LAB_DIR/orders.tsv"
```

This illustrates **parameterization** after input validation; it omits the full script's validation/atomic publishing from section 7. Never inject untrusted values into dynamic AWK program strings or shell `eval`.

### 30.3. Switching to group aggregation

Replace the record-level requirement with `total_units_by_team` for `PAID` orders. This is an aggregation task requiring decisions on:

- Filter by threshold before summing or not?
- Team output order: alphabetical or business priority?
- Teams with zero valid orders: printed as 0 or omitted?
- Can sums overflow the runtime's numeric type?
- If a record fails schema, should partial sums computed earlier be emitted?

Aggregator tests should include expected sums from fixtures and an invalid-row case appearing **after** valid records. Never publish partial sums.

### 30.4. Adding warnings without corrupting stdout

A new requirement might warn on `HOLD` records while still filtering `PAID`. If warnings go to stderr and exit stays `0` per contract, tests must accept that while verifying report stdout/file contains no warning text.

### 30.5. Never turn no-match into an error arbitrarily

If `PAID` orders with `units>=200` leave one record, output has one row. Above 500, output may be header-only—still success under the current contract. Never let a non-matching `grep` or empty array accidentally trip `set -e` and turn this into a failure.

## 31. Twelve scenarios assessing pipeline understanding

### Scenario 1 — Pipeline prints four lines, yet first stage exited nonzero

`awk` wrote four records then exited `22` on a trailing bad row; `sort` printed four neat lines.

**Conclusion:** Pretty output does not prove valid input. Check `awk_code`/pipeline status and discard staging without publishing.

### Scenario 2 — `sort` missing from cron's `PATH`

A Bash terminal has `sort`, yet the cron runner cannot find it.

**Conclusion:** Dependency checks must run in the **job process**, not the developer's terminal. Fix managed `PATH`/runner/image; test missing dependencies with child-scoped `PATH`.

### Scenario 3 — `sort` executable exists yet exits 9

The dependency guard passes; the command runs and fails.

**Conclusion:** Do not classify as “missing tool.” Stage runtime failure must exit nonzero, discard staging, and preserve the old report.

### Scenario 4 — Adding `tee report.tsv` to the pipeline

`awk | sort | tee report.tsv` displays output while writing published output.

**Conclusion:** `tee` introduces another stage that can fail, and the report can be partially written before other stages are checked. Use staging/publish and capture every status; `tee` does not replace transaction semantics.

### Scenario 5 — Using `grep PAID` instead of numeric filtering

`grep PAID` can match a substring in another column or produce false matches, and ignores `units ≥ 100`.

**Conclusion:** Filter by **schema/fields**, not bare substrings. Use a record-aware parser.

### Scenario 6 — CSV data with commas in customer names

A colleague switches TSV to CSV while keeping `awk -F,`.

**Conclusion:** CSV has quoting/multiline rules; naive delimiter splitting breaks. Switch parsers and test malformed/escaped fields per CSV specs.

### Scenario 7 — Old report exists; bad-row test exits 22

A script catches the bad row properly, yet already truncated the old report before failing.

**Conclusion:** The test still FAILS on postcondition. The right exit code alone is not enough; old output must stay intact.

### Scenario 8 — `false | true` exits 0

The left stage fails; the right stage succeeds.

**Conclusion:** Default pipeline status in many POSIX shells is the last stage. Bash `pipefail` or sequential staging catches the failure.

### Scenario 9 — Test checks only stderr and ignores code

The app prints nothing to stderr yet exits `50`.

**Conclusion:** Still a failure. Tests must check numeric exit and postconditions, not just grep for “error.”

### Scenario 10 — PowerShell `Sort-Object` succeeds with bad data

Output objects look ordered, yet a `units` field was coerced before validation.

**Conclusion:** Sort succeeding does not prove filtering is right. Validate schema/types first, then compare expected output.

### Scenario 11 — CMD batch reads `%ERRORLEVEL%` inside a block

The batch runs a child inside `(...)` and prints a stale code.

**Conclusion:** CMD percent expansion happens at block parse time; structure batch to capture outside blocks or use delayed expansion safely with data.

### Scenario 12 — Two CI jobs write to the same output path

Each job uses its own temp file, yet the last publish overwrites the earlier job's result.

**Conclusion:** Staging + rename is not concurrency control. Use unique per-run outputs, locks, or versioned publication per contract.

## 32. Practice exercises with answers (A–AN)

The exercises below use **fixtures and code from this lesson**, without modifying machine-wide `PATH` or touching production data. When asked to “test run,” learners can simulate in a sandbox and check against the answers. Outputs and statuses assume the **Bash contract from sections 6–7** unless stated otherwise.

### Exercise A — Counting kept records

From the eight sample records, how many orders are kept for `status=PAID` and `units>=100`?

**Answer:** 4, namely A101, A104, A106, and A107.

### Exercise B — Output line order

If the input order is reversed to A107, A104, A101, A106, does output keep that order?

**Answer:** No; `LC_ALL=C sort` on lines starting with `Axxx` sorts ascending into A101, A104, A106, A107.

### Exercise C — Role of the header

Why not pipe header `order_id\tteam\tunits` through `sort` alongside data?

**Answer:** The header is output metadata, not a data record. If sorted together, the header could end up in the middle or end of the file. Write the header to staging first and sort only records.

### Exercise D — Header-only input

The file contains only `order_id<TAB>team<TAB>status<TAB>units` and zero records. Per contract, is that an error?

**Answer:** No; a valid header with zero records is a valid empty dataset, producing header-only output and exit 0.

### Exercise E — Completely empty file

```bash
: > "$LAB_DIR/blank.tsv"
```

Expected exit code?

**Answer:** Exit 21, due to missing header.

### Exercise F — No matches

Input has only `A201 north HOLD 800` and `A202 south PAID 99`, valid TSV. Outcome?

**Answer:** Exit 0, header-only output. Never treat no-match as an error.

### Exercise G — Wrong field count

A record `A301<TAB>north<TAB>PAID` is missing `units`.

**Answer:** `NF != 4`, error `E_ROW`, exit 22; report is not published.

### Exercise H — Negative units

Input `A302 north PAID -20`.

**Answer:** Regex `^[0-9]+$` rejects the minus sign, exit 22.

### Exercise I — Invalid units

Input `A303 south PAID 120abc`.

**Answer:** Invalid numeric field, exit 22. Never coerce `$4+0` before validation because it hides data corruption.

### Exercise J — Out-of-range units

Input `A304 east PAID 1234567`.

**Answer:** Seven digits exceed the six-digit limit, exit 22.

### Exercise K — Duplicate order ID on filtered-out row

Line 1 `A305 north PAID 120`, line 2 `A305 south HOLD 200`.

**Answer:** Exit 22 even though the second line would not be selected; duplicate IDs violate **whole-input schema**.

### Exercise L — Units exactly 100

Is record `A306 north PAID 100` kept?

**Answer:** Yes, because the predicate is `>=100`, not `>100`.

### Exercise M — Units 099

Is record `A307 south PAID 099` valid? Is it kept?

**Answer:** Valid per contract “ASCII digits only, up to six digits” (leading zeros are not banned); numeric value is 99 so **not kept**. If leading zeros should be banned, update the schema/tests.

### Exercise N — CRLF input

A file's header ends in `\r\n`, while the script expects LF.

**Answer:** `awk` sees `\r` at the end of the header, so the header fails equality; exit 21. Workflows needing CRLF support must implement explicit normalization/validation rather than fixing silently.

### Exercise O — Output matches input

```bash
# Do not run if input is an important file:
# bash filter-orders.sh orders.tsv orders.tsv
```

**Answer:** The script detects matching names and exits 30 before creating staging. When two distinct names point to the same inode/hardlink, Bash `-ef` catches it too.

### Exercise P — Output is a directory

The output argument points to `LAB_DIR` rather than a file.

**Answer:** The script detects `-d` and exits 30, avoiding moving the temp file into the directory.

### Exercise Q — `awk` not found

Run the script with a child `PATH` pointing to an empty directory only.

**Answer:** Dependency guard exits 20; no new output created. No need to uninstall `awk` on the host.

### Exercise R — `sort` stub exits 9

Via a private `stub-bin` on the **child's** `PATH`, `sort` runs and exits 9.

**Answer:** Script exits 50; stderr has `E_SORT`; old output stays intact and temp files are cleaned on normal exit.

### Exercise S — Why copy `PIPESTATUS` immediately?

If you run `awk | sort` and then `printf 'done'` before `stages=(...)`, what happens?

**Answer:** `PIPESTATUS` may already reflect `printf` instead of the pipeline. Copy the array immediately after the pipeline with no intervening logging/assignment.

### Exercise T — `set -o pipefail` is not enough

A pipeline's stages all exit 0, yet `awk` skipped an invalid record due to numeric coercion.

**Answer:** `pipefail` still reports success. You need **schema validation and expected-output assertions**, not status checks alone.

### Exercise U — First stage exits 22, last stage exits 0

Without `pipefail`, `awk` returns 22, `sort` returns 0.

**Answer:** Default pipeline exit in many POSIX shells is 0 (last stage), risking a bad publish. Enable `pipefail` or copy `PIPESTATUS` in Bash; check each stage sequentially in POSIX `sh`.

### Exercise V — Both stages fail

`awk` exits 22, `sort` exits 9; which error does the sample script prioritize?

**Answer:** It checks `awk_code` first and exits 22, treating invalid input as root cause per lesson policy. Production can log both stage IDs for investigation.

### Exercise W — Does Bash `if ! pipeline` expose the original code?

**Answer:** No. `!` inverts the pipeline result; `$?` inside the `then` branch can be 0. To get the real code, capture without inverting or save `PIPESTATUS` immediately.

### Exercise X — `|| true` after validator

A script runs `awk ... | sort ... || true` and finally exits 0.

**Answer:** Risks masking every failure and publishing partial reports. Suppress only **specific codes** when allowed by contract; this exercise forbids ignoring schema errors.

### Exercise Y — Why not write directly via `awk ... | sort > report.tsv`?

**Answer:** The shell can truncate the target report before knowing whether stages succeed. Same-directory staging, full status checks, and delayed publish keep old output safe on failure.

### Exercise Z — Temp file and atomic rename

If a temp file is on another filesystem and `mv` moves it to the target, is it guaranteed atomic?

**Answer:** No. `mv` can fall back to copy+delete. Use the same filesystem and review OS/filesystem semantics; locking and crash durability may also be needed.

### Exercise AA — Locale-aware sorting

Why does the sample use `LC_ALL=C sort`?

**Answer:** For deterministic byte/ASCII order on `Axxx` IDs independent of user collation locales. It is not Vietnamese dictionary collation.

### Exercise AB — Quoting an output path with spaces

```bash
output="$LAB_DIR/weekly report.tsv"
```

**Answer:** The script wraps `"$output"` in quotes when passing to commands, keeping the path as one argument. Unquoted usage triggers word splitting/pathname expansion.

### Exercise AC — Output path starting with a hyphen

Filename `-report.tsv` can be misread as an option.

**Answer:** The script prepends `./` to relative filenames starting with `-`, and uses `--` with supporting Bash/GNU/BSD utilities. Do not assume `--` works universally on every CLI.

### Exercise AD — Bash pipelines and POSIX `sh`

Can `stages=( "${PIPESTATUS[@]}" )` be ported straight to `/bin/sh`?

**Answer:** No. Bash arrays and `PIPESTATUS` are Bash-specific. For POSIX `sh`, run sequential stages and save `$?` individually.

### Exercise AE — Does PowerShell need `PIPESTATUS` to filter object pipelines?

**Answer:** PowerShell has no Bash `PIPESTATUS`. It handles cmdlet errors, object validation, and native command numeric exits via `$LASTEXITCODE` when native processes are involved.

### Exercise AF — Does `Get-Command` prove a native tool will execute?

**Answer:** No. It mainly handles command discovery; execution can still fail due to permissions, architecture, runtime dependencies, and option incompatibility.

### Exercise AG — How do `$?` and `$LASTEXITCODE` differ?

**Answer:** In PowerShell, `$?` is a Boolean success indicator per PowerShell rules; `$LASTEXITCODE` is the numeric native exit code. Do not mix them when checking codes like 9 or 22.

### Exercise AH — Does CMD `if errorlevel 1` mean exact code 1?

**Answer:** No. It typically checks status greater than or equal to 1; for exact-code checks, capture and compare explicitly while watching block expansion.

### Exercise AI — CMD runs a PowerShell script then `echo done`

If batch fails to capture `%ERRORLEVEL%` before `echo`/another command, what can happen?

**Answer:** Batch can lose the PowerShell child's error status, causing CI to report a false pass. Capture status right after invocation and propagate it.

### Exercise AJ — Adding `tee` at the end of a pipeline

Does `awk | sort | tee report.tsv` guarantee the report remains intact if `awk` fails?

**Answer:** No. `tee` can overwrite the published file when upstream fails. The extra stage can also fail; use staging and per-stage status checks.

### Exercise AK — Timeout test vs nonzero-exit test

**Answer:** Yes, they differ. A timeout may not yield a normal exit status; handle deadline/cancellation, confirm the child stopped, clean up, and leave no side effects.

### Exercise AL — CI test expecting exit 22

If the child exits 22 as expected, what status should the test harness return?

**Answer:** The harness should exit 0 (PASS) after confirming old output is unchanged and diagnostics match; child nonzero is test data, not a test failure.

### Exercise AM — A test checking only `$? == 0`

Will it catch `sort` producing the wrong order while exiting 0?

**Answer:** No. Assert expected data, ordering, and exact bytes/schema—not just the exit code.

### Exercise AN — What to test after modifying the script?

**Answer:** At least success on 4 records, no-match, invalid header, late invalid row, duplicate IDs, missing utility, sort failure, prior output preservation, and cleanup; then test on all supported target shells/OSes/CI runners.

## 33. Self-check questions

1. **What problem does this pipeline solve?** Filters PAID orders with units≥100, sorts by `order_id`, and produces a TSV.
2. **What input format is used?** Four-column TSV, literal tabs, UTF-8 without BOM, LF endings.
3. **Why not use `grep PAID` for every problem?** Because field-level filtering and numeric validation are required.
4. **Why not use `awk -F,` to parse standard CSV?** CSV has quoting/escaping/multiline rules.
5. **Which columns are required in the input header?** `order_id`, `team`, `status`, `units`.
6. **Which columns appear in the output?** `order_id`, `team`, `units`.
7. **How many fixture records are kept?** Four.
8. **Does the comparison threshold include exactly 100?** Yes, using `>=100`.
9. **Is no-match treated as success?** Yes, header-only report.
10. **How is a completely empty file handled?** Fails with 21 due to missing header.
11. **What code is returned for a bad input header?** 21 in the sample Bash script.
12. **What code is returned for a schema-invalid record?** 22 in the sample Bash script.
13. **Why are duplicate IDs rejected even when unmatched?** Because schema rules apply across the entire input.
14. **Is a `units` field `"120x"` valid?** No; must be ASCII digits only.
15. **Are negative numbers accepted?** No per lesson contract.
16. **Is there a length cap on `units`?** Yes, up to six digits.
17. **Why validate before numeric comparison?** To prevent silent coercion of corrupted data.
18. **What does `awk` do?** Validates records, filters, and projects columns.
19. **What does `sort` do?** Orders text output by ID.
20. **What does `LC_ALL=C` provide?** Consistent byte/ASCII collation across the dataset.
21. **In a traditional POSIX pipeline, what is the exit status?** Normally the last command's status.
22. **What does Bash `pipefail` change?** Pipeline is nonzero when any stage fails, using rightmost nonzero.
23. **What is `PIPESTATUS`?** A Bash array holding each command's status from the most recent pipeline.
24. **Why copy `PIPESTATUS` immediately?** The very next command overwrites the array.
25. **Does POSIX `sh` have `PIPESTATUS`?** Not guaranteed by the POSIX `sh` standard.
26. **Does `if ! tool` keep the original code in `$?`?** No, the status has been inverted.
27. **Does `set -e` replace explicit status assertions?** No.
28. **What hazard does `|| true` introduce?** Masks validation/processing errors.
29. **How do stderr and stdout differ in a pipeline?** Stderr diagnostics must not mix into TSV data.
30. **Is non-empty stderr always a failure?** No; warnings may exist per contract.
31. **Is nonzero status with empty stderr a failure?** Possible; always check status.
32. **Why use a temporary output file?** Preserves previous output until every stage succeeds.
33. **What does creating temp in the destination directory help with?** Increases the likelihood of a same-filesystem rename.
34. **Does rename always guarantee crash durability?** No.
35. **Does rename handle concurrent writers?** No.
36. **Is `mktemp` a Bash builtin?** No, typically an external utility.
37. **If `mktemp` is missing, what does the script exit with?** 20 per the dependency guard.
38. **If the `sort` stub exits 9, what does the wrapper return?** 50 per sample policy.
39. **If `awk` hits a bad row after several records, is output published?** No.
40. **Why compare against expected output?** Exit 0 does not prove data correctness.
41. **How does the POSIX-style solution avoid `pipefail`?** Sequential stages via temp files with per-stage status checks.
42. **Does PowerShell pass object pipelines?** Yes, with cmdlets like `Where-Object`/`Sort-Object`.
43. **What is PowerShell `$LASTEXITCODE` for?** Checking the numeric exit code of native children.
44. **Does PowerShell `$?` replace `$LASTEXITCODE`?** No.
45. **Does CMD `if errorlevel 1` mean exact equality to 1?** No, typically `>=1`.
46. **Does Windows PowerShell 5.1 match PowerShell 7+ on encoding?** Not always.
47. **What should a test expecting child failure return when behaving properly?** Harness exit 0.
48. **Why avoid machine-wide `PATH` injection?** Can cause other commands to hit stubs and trigger side effects.
49. **How does the Bash script handle filenames starting with a hyphen?** Prepends `./` for relative names and quotes.
50. **How does a launch error differ from a runtime error?** Tool never started vs started and returned nonzero.
51. **Does timeout always equal exit code 124 on every platform?** No.
52. **When should an optional preview tool be skipped?** When allowed by contract and logged with diagnostics.
53. **When should you fail fast?** When a validator or required dependency is missing.
54. **Why limit logging raw data?** It can hold sensitive data or awkward control characters.
55. **When is a pipeline truly complete?** When input is valid, every stage succeeded, output matches schema/order, publishing succeeded, and postconditions hold.

## 34. Acceptance checklist for the data-filtering pipeline

- [ ] Input TSV and output TSV contracts clearly defined?
- [ ] Status checked for both `awk` and `sort`?
- [ ] Verified old report stays untouched on error?
- [ ] Tested success on the four sample records and compared exact expected output?
- [ ] Tested no-match yields header only and exit 0?
- [ ] Tested empty file and bad header return 21?
- [ ] Tested wrong column count, invalid `units`, and duplicate ID return 22?
- [ ] Tested late bad-row does not publish partial data?
- [ ] Tested missing `awk` via child-only `PATH` without altering machine `PATH`?
- [ ] Tested `sort` stub returning 9 causes script stage error 50?
- [ ] Verified temporary files, cleanup, and output paths?
- [ ] Avoided redirecting straight into the published report before stages are validated?
- [ ] Verified stdout/stderr keep data and diagnostics separate?
- [ ] Defined behavior for unwritable destination, timeout, or cancellation?
- [ ] Aware that POSIX `sh` does not guarantee `PIPESTATUS`/`pipefail`?
- [ ] Distinguished PowerShell objects, native exit codes, and CMD `ERRORLEVEL`?
- [ ] Ran tests in the supported target shell/OS/toolchain?
- [ ] Test harness exits 0 when expected failures occur properly and nonzero when assertions fail?
- [ ] Prevented shell tracing/logs from leaking secrets and avoided production data?
- [ ] Verified publish, cleanup, and postconditions before declaring success?

**Remember:** A proper pipeline **filters data against a schema, tracks every stage's status, never publishes when upstream fails, and proves all of this with tests**. Bash uses `pipefail`/`PIPESTATUS`, POSIX `sh` can split stages, PowerShell checks error objects and native `$LASTEXITCODE`, and CMD captures `%ERRORLEVEL%` immediately. Never stop at seeing an `OK` line or an output file appearing; verify output, exit codes, and postconditions on the real runner with isolated fixtures and no harm to the system.

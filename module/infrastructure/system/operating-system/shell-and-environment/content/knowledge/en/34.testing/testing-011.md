# Comparing Output, Exit Codes, and Side Effects

## 1. A Script Printing the Expected Message May Still Have Run Wrong

Suppose a script generates a CSV report, prints <code>Done</code> to the terminal, and CI marks the job green. An administrator soon spots three bugs: the report contains corrupt data, an earlier validation command exited with an error, and the temporary directory still holds leftover files. If tests only compare the line <code>Done</code> against an expected string, all three bugs go unnoticed.

For shell automation, every execution produces **at least three result dimensions that must be verified**:

1. **Output:** stdout data, stderr diagnostics, and any generated artifacts.
2. **Exit codes:** the numeric exit status returned by the process to its launcher; in shell pipelines, per-stage statuses and cmdlet errors as well.
3. **Side effects:** external changes beyond return values, such as creating/modifying/deleting files, changing permissions, spawning processes, writing databases, making network calls, mutating the environment, or leaving resources uncleaned.

These three dimensions do not substitute for one another. A program can return <code>0</code> while writing a bad file, return <code>1</code> while producing a valid artifact, or write warnings to stderr while succeeding under its tool contract.

The lesson **"Comparing Output, Exit Codes, and Side Effects"** belongs to the **Testing** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module's goal is mastering shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practicing scripting, process management, PATH configuration, and distinguishing Bash from PowerShell for safe, testable automation. Accordingly, this lesson focuses on turning real script behavior into **clear, automated, reproducible test assertions**.

**After this lesson, you will be able to:**

- Define a **test contract** covering stdout, stderr, exit status, and side effects.
- Choose comparisons for **bytes, text, structured data, and semantic values** fitting each contract.
- Test Bash commands, pipelines, command substitutions, and <code>pipefail</code> without masking upstream failures.
- Distinguish PowerShell ErrorRecord, <code>$?</code>, <code>$LASTEXITCODE</code>, exceptions, and process exit codes.
- Compare pre-run and post-run states for files/directories, permissions, processes, and external service calls.
- Use fixtures, isolated workspaces, safe cleanup, and assertions without touching production.
- Write golden and regression tests that control variations from encoding, locale, paths, and time.
- Spot tests that hide bugs through stream redirection, cleanup, or logging.
- Build a test matrix across Linux, Windows, CI, and non-interactive shells.
- Design diagnosable failure reports without leaking secrets.

**Safety boundary:** Examples use dummy data, private test directories, and ordinary user permissions. Never test side effects by deleting production files, altering live services/registries/ACLs, calling mutating endpoints, or printing credentials to logs. When network calls, privileged operations, or destructive actions must be observed, use authorized mocks/staging with clear rollback.

## 2. Result Contract: Not One Variable, But an Observation Tuple

Formulate a general model for a single execution:

\[
\mathrm{Run}(C, I, E, S_0) \rightarrow (O_{\mathrm{out}}, O_{\mathrm{err}}, R, S_1)
\]

Where:

- <code>C</code> is the script/command together with the interpreter version.
- <code>I</code> is input supplied via arguments, stdin, files, or APIs.
- <code>E</code> is the environment: shell, cwd, PATH, OS, locale, permissions, TTY, limits, and dependencies.
- <code>S_0</code> is the external pre-execution state.
- <code>O_out</code> is the bytes/data written to stdout.
- <code>O_err</code> is the bytes/diagnostics written to stderr.
- <code>R</code> is the numeric process exit status or a well-defined error contract.
- <code>S_1</code> is the external post-execution state.

A **test contract** is the set of assertions over this tuple. Example:

~~~text
Input:
  --input fixture.csv --output report.json
Expected stdout:
  exactly one JSON object with {"status":"ok","rows":2}
Expected stderr:
  empty for successful run
Expected process exit:
  0
Expected side effects:
  report.json exists and validates against schema v1
  content contains exactly two records
  no unexpected files, network calls or leftover child processes
Preconditions:
  project-scoped temp dir, no network, noninteractive shell
~~~

A test checking only stdout verifies just **part** of the contract. A test checking only the exit code is weaker still when business truth lives in the artifact.

### 2.1. What Exit 0 Means—and Does Not Mean

For most tools, zero indicates completion by convention while nonzero indicates another outcome. However, each native binary can define custom meanings: search tools may return `1` for "no match" as normal domain output, and copy tools may encode statuses via exit bitmasks.

Never hardcode a blanket rule that "every nonzero exit means the same failure" across all binaries. **Read the executable's own contract** and map codes into pass, fail, or expected special cases.

### 2.2. Non-Empty stderr Does Not Automatically Mean Failure

Some tools print progress, warnings, or version banners to stderr while returning `0`. When consumers require clean JSON on stdout, stdout must remain strictly schema-valid while stderr carries diagnostics. Individual tests can require empty stderr under a **dedicated contract**, but never assume that rule for every native binary.

### 2.3. Side Effects Often Matter More Than Console Text

If a backup script exits `0` yet fails to create a verified backup, the test has failed. If a script creates a temporary file and leaves credentials inside, the side-effect contract is broken even if stdout looks clean. Side effects span **what must happen, what must never happen, and what must be cleaned up**.

## 3. Classifying Contract Assertions

| Class | Core Question | Example Assertion |
| --- | --- | --- |
| Stdout exact | Must bytes/text match identically? | Single line <code>OK</code> terminated with LF |
| Stdout structured | Does data match schema/values? | JSON key <code>count</code> equals integer 2 |
| Stderr | Expected warning/error category? | Regex matches error code, independent of locale |
| Process status | What exit code reaches the launcher? | Exit 2 for invalid arguments |
| Per-stage status | Did a pipeline mask an upstream error? | Stage 1 nonzero exit is caught |
| Files created | Is the artifact at the right place? | Path exists and is a regular file |
| File content | Does the artifact contain valid data? | CSV headers, record count, UTF-8 no BOM |
| Mutations forbidden | Was untouched data preserved? | Input file hash remains unchanged |
| Processes | Are any resources leaked? | Zero job child processes alive past deadline |
| Network | Only authorized calls made? | Fake endpoint receives exactly one request |
| Environment | Did changes leak to caller? | Parent shell PATH unchanged |
| Security | Were secrets logged or ACLs widened? | Secret absent from logs |
| Timing | Did the job respect its deadline? | Timeout reported with safe cleanup |
| Idempotency | Do repeated runs duplicate effects? | Second run creates zero extra records |

**Not every command needs every row tested.** A pure string-formatting tool may need only stdout and exit code checks. A script generating artifacts and calling APIs needs independent state checks as well.

## 4. Data Flow Inside a Test Harness

~~~mermaid
flowchart TD
    A["Test fixture + sandbox state S0"] --> B["Launcher pins shell/version/cwd/env"]
    B --> C["Command or shell script under test"]
    C --> D["stdout"]
    C --> E["stderr"]
    C --> F["Process exit code"]
    C --> G["Side effects: files/process/network"]
    D --> H["Oracle: compare bytes/text/schema"]
    E --> I["Oracle: diagnostics contract"]
    F --> J["Oracle: status contract"]
    G --> K["Oracle: state diff S1-S0"]
    H --> L{"All assertions valid?"}
    I --> L
    J --> L
    K --> L
    L -->|Yes| M["PASS + cleanup"]
    L -->|No| N["FAIL + redacted evidence + cleanup"]
~~~

### 4.1. Collect Evidence Before Cleanup

Cleaning up before saving artifact metadata and statuses destroys diagnostic evidence. Follow this sequence:

1. Set up fixtures and baseline state.
2. Launch the command under test cleanly.
3. **Immediately capture the exit status** if the runtime easily overwrites it on subsequent commands.
4. Save stdout, stderr, artifact observations, and state diffs.
5. Evaluate all assertions.
6. Clean up strictly test-owned resources.
7. Return the **test harness's final status**, preventing logging or cleanup commands from masking errors.

### 4.2. Ensure the Test Harness Cannot False-Pass

A buggy harness might misparse stdout, ignore nonzero exits, or mistake stale artifacts for fresh outputs. Test the harness itself with negative controls—forcing exit `7`, broken output files, stray stderr, and missing fixtures.

## 5. Choosing an Oracle: Exact, Structured, Property, or Differential

An **oracle** decides pass versus fail. Common levels:

| Oracle Type | Best Fit | Risk |
| --- | --- | --- |
| Exact bytes | Protocols, binaries, BOM/EOL, checksums | Too brittle against permitted byte differences |
| Exact text | CLIs with stable text contracts | Locale/spacing/newline shifts cause false failures |
| Parsed JSON/CSV | Structured data | Parsers may drop duplicate keys or alter types/order |
| Invariant/property | Outputs with dynamic times or IDs | Weak assertions can miss real bugs |
| Golden/snapshot | Large, slow-changing, reviewable output | Snapshot updates can rubber-stamp regressions |
| Differential | Comparing two implementations/versions | Both implementations can share the same bug |
| Metamorphic | Input transforms with predictable output relations | Wrong relation assumptions |
| State transition | Operations with side effects | Missing state sources or races |

### 5.1. Exact Comparison When Byte Format Is Contracted

If a downstream Unix parser requires UTF-8 without BOM and LF endings, looking right in an editor is insufficient. Assert bytes, BOM absence, line endings, trailing newlines, and permissions where needed.

### 5.2. Structured Comparison When Formatting Is Flexible

When JSON objects allow flexible key order or whitespace, comparing raw strings produces false failures. Parse JSON and assert types, keys, and values while preserving array ordering when ordered. Verify duplicate keys, key casing, dates, and numeric precision per the **real consumer's schema**.

### 5.3. Never Normalize Blindly

Stripping all whitespace, sorting every line, or lowercasing everything just to force tests green hides real bugs. Normalize **only variations permitted by the contract**. Sorting keys of an unordered JSON object makes sense; sorting a priority list destroys meaningful ordering.

## 6. Comparing stdout by Byte and by Line

Stdout is a raw process byte stream. Readable text on a terminal **does not prove** exact expected bytes. Subtle differences frequently missed include:

- CRLF instead of LF.
- Presence or absence of a trailing newline.
- UTF-8 BOM or UTF-16LE BOM.
- NUL bytes, non-ASCII text, and Unicode normalization forms.
- Trailing spaces, tabs, and ANSI color escapes.
- Progress bars or diagnostics leaking into data streams.
- Buffered, partial, or reordered writes.

### 6.1. Byte-Exact Comparison with `cmp`

~~~bash
# Run only in an isolated lab folder with nonexistent files.
printf 'OK\n' > expected.out
printf 'OK\n' > actual.out

if cmp -s -- expected.out actual.out; then
    printf 'byte-identical\n'
else
    printf 'bytes differ\n' >&2
fi
~~~

<code>cmp</code> checks byte-for-byte equality; flags like <code>-s</code> can differ slightly across implementations, so verify tool versions when strict portability matters. **Never rely solely on text diff for binary output**, since text tools may reformat or skip details.

### 6.2. Line Comparison with Contracted `diff`

~~~bash
# Test files already created in a safe workspace:
diff -u -- expected.txt actual.txt
rc=$?

case $rc in
    0) printf 'same content\n' ;;
    1) printf 'text differs\n' >&2 ;;
    *) printf 'diff could not compare files: %s\n' "$rc" >&2 ;;
esac
~~~

GNU <code>diff</code> normally exits `0` when identical, `1` when different, and `>1` on comparison errors. Separate **content mismatch** from **test-tool failure**.

### 6.3. Command Substitution Drops Trailing Newlines

~~~bash
a=$(printf 'hello')
b=$(printf 'hello\n')
if [ "$a" = "$b" ]; then
    printf 'The shell strings appear equal\n'
fi
~~~

Bash command substitution strips trailing newlines, collapsing byte-distinct outputs into **identical shell strings**. Shell variables also cannot hold NUL bytes reliably. When exact bytes matter, redirect stdout to test files and compare bytes directly.

### 6.4. Byte Counts and Checksums Are Secondary Evidence

~~~bash
# Test artifacts only:
wc -c < actual.out
# sha256sum actual.out        # Only where available and trusted
~~~

Differing sizes guarantee byte mismatch; matching sizes prove nothing about content. Cryptographic hashes fingerprint exact bytes against an independent expected digest, without validating schemas or proving provenance on their own.

## 7. Structured Data: Semantic JSON/CSV Assertions

A JSON payload may reorder keys or whitespace while remaining semantically identical under schema rules. String matching would fail falsely here.

### 7.1. JSON: Checking Types and Values

~~~json
{"status":"ok","count":2,"items":["alpha","beta"]}
~~~

The oracle should verify:

- <code>status</code> is the exact string <code>ok</code>.
- <code>count</code> is numeric `2`, not the string <code>"2"</code> if the schema specifies a number.
- <code>items</code> is a two-element array, preserving order if ordered.
- Required fields exist, with unexpected fields handled per schema rules.
- No debug banners precede or trail the JSON on stdout.
- Duplicate keys, case sensitivity, and numeric precision follow the target parser's rules.

~~~powershell
$json = '{"status":"ok","count":2,"items":["alpha","beta"]}'
$obj = ConvertFrom-Json -InputObject $json -ErrorAction Stop

if ($obj.status -cne 'ok') { throw 'Unexpected status' }
if ($obj.count -ne 2) { throw 'Unexpected count' }
if (@($obj.items).Count -ne 2) { throw 'Wrong number of items' }
~~~

PowerShell's <code>ConvertFrom-Json</code> differs between Windows PowerShell 5.1 and 7.x. When duplicate keys, strict casing, or exact number types matter, pick a parser/schema validator matching those rules rather than guessing from dynamic properties.

### 7.2. CSV: Headers, Delimiters, Quoting, Types, and Encoding

~~~powershell
# String literal sample avoiding PowerShell here-string syntax.
$csv = @(
    'Name,Count',
    'alpha,2',
    'beta,3'
) -join [Environment]::NewLine

$rows = @($csv | ConvertFrom-Csv)
if ($rows.Count -ne 2) { throw 'Wrong number of rows' }
if ($rows[0].Name -cne 'alpha') { throw 'Wrong first record' }
if ($rows[0].Count -cne '2') { throw 'Wrong CSV string value' }
~~~

Properties parsed by <code>ConvertFrom-Csv</code> default to strings; never equate string <code>'2'</code> with integer `2` if downstream expects numeric typing. Exporting CSV also differs in default metadata and encoding between Windows PowerShell 5.1 and 7.x; check BOM, delimiters, quoting, and raw bytes when consumers depend on them.

### 7.3. Normalize Only Where Contract Permits

Normalizing unordered JSON object keys before comparison is valid. **Never sort JSON arrays or CSV rows** if ordering carries business meaning. Never strip all log whitespace if spacing or delimiters define structure.

## 8. Stderr and Diagnostic Messages: Assert at a Stable Abstraction Level

Stderr carries errors and diagnostics without a universal format. Volatile details include file paths, PIDs, timestamps, locale messages, stack traces, and ANSI color/progress escapes.

| Contract | Suggested Assertion | Avoid |
| --- | --- | --- |
| Clean success | Empty stderr if required | Assuming every stderr line means failure everywhere |
| Missing input | Exit `2` + stable error code/category | Matching full localized English sentences |
| Timeout | Timeout category + explicit status | Exact millisecond equality |
| Permitted warning | Matching warning code, no secrets | Blindly ignoring all warnings |
| Auth failure | Exact status/transport category | Logging real tokens or passwords |

### 8.1. Capture Streams Independently

~~~bash
# Using an approved test command only:
# some_approved_tool > stdout.txt 2> stderr.txt
# rc=$?
~~~

When stdout must deliver clean JSON, never merge `2>&1` ahead of the parser, as stderr corrupts JSON parsing. Separating streams also verifies **which stream** emitted each line.

### 8.2. Empty stderr Does Not Prove Success

Programs can fail silently with nothing on stderr, or send diagnostics to a separate log system. Likewise, stdout may hold partial data alongside exit `7`. Always assert **status and artifacts** when part of the contract.

## 9. Exit Codes in Bash/POSIX Shells: Capture Immediately

For most tools, zero means success by convention and nonzero means another contracted outcome. Distinguish **the command's exit status**, pipeline exit status, wrapper script exit status, and the status ultimately observed by the launcher.

### 9.1. Preserving the Original Numeric Code

~~~bash
/bin/sh -c 'exit 7'
rc=$?
printf 'Child status=%s\n' "$rc"
~~~

**Expected:** prints `7`. Running `printf` before `rc=$?` overwrites the exit status with `0`, yielding a false read.

### 9.2. Expected Failures Must Not Abort the Harness Early

~~~bash
(
    set -e

    if /bin/sh -c 'exit 7'; then
        printf 'Expected nonzero, got success\n' >&2
        exit 1
    else
        rc=$?
        if [ "$rc" -ne 7 ]; then
            printf 'Expected 7, got %s\n' "$rc" >&2
            exit 1
        fi
        printf 'Observed expected error 7\n'
    fi
)
~~~

Placing the command inside `if` lets the harness inspect expected failures under `set -e`. When testing `errexit` behavior itself, however, keep the command in its real control-flow context rather than changing its semantics with `if`.

### 9.3. `!` Fits Boolean Checks, Not Capturing Original Codes

~~~bash
if ! /bin/sh -c 'exit 7'; then
    printf 'child failed\n'
fi
~~~

After `!`, the branch observes the negated status (`0`), not `7`. To inspect the true numeric code, use `if command; then ... else rc=$?; fi` or temporarily disable errexit inside a scoped subshell before capturing.

### 9.4. Codes 126, 127, and Signal Codes

Bash typically reports `127` for command not found and `126` for non-executable commands. Signal terminations often follow `128 + signal number`, though neither convention should be hardcoded blindly across all tools and OSes. Test against the **contract of the target binary, shell, and platform**.

## 10. Pipelines Can Mask Upstream Failures

In Bash, pipeline exit status defaults to the final stage's status. With `pipefail`, it reflects the rightmost failing stage. Baseline POSIX sh is not required to support `pipefail`.

### 10.1. Testing Across Two Subshells

~~~bash
(
    set +e
    set +o pipefail
    false | cat
    printf 'default=%s\n' "$?"
)

(
    set +e
    set -o pipefail
    false | cat
    printf 'pipefail=%s\n' "$?"
)
~~~

Expected in Bash: `0` first because `cat` succeeded; nonzero second.

### 10.2. Using `PIPESTATUS` to Identify Which Stage Failed

~~~bash
(
    set +e
    set +o pipefail
    false | cat
    codes=( "${PIPESTATUS[@]}" )
    printf 'stage1=%s, stage2=%s\n' "${codes[0]}" "${codes[1]}"
)
~~~

`PIPESTATUS` is a Bash array. Copy it **immediately after the pipeline** before any logging overwrites it. Save multi-stage statuses before invoking subsequent commands.

### 10.3. Pipeline Tests Must Look Beyond stdout

~~~bash
# First stage fails while second stage exits cleanly:
false | cat
~~~

Tests checking only empty stdout and exit `0` think the pipeline passed. Note that for tools like `grep` or `head`, nonzero or `SIGPIPE` can be legitimate per pipeline design; never slap `pipefail` everywhere and misclassify normal early-exit stops as bugs.

### 10.4. Process Substitution and Command Substitution Carry Separate Statuses

A failing command wrapped inside command substitution can still emit output:

~~~bash
output=$(/bin/sh -c 'printf "partial"; exit 7')
rc=$?
printf 'stdout=%s status=%s\n' "$output" "$rc"
~~~

`partial` appears in `$output` alongside exit `7`. In real scripts, assignment structure, command substitution, and shell options change error propagation; preserve that exact structure in tests.

## 11. PowerShell: `ErrorRecord`, `$?`, `$LASTEXITCODE`, and `exit` Are Not Uniform

PowerShell runs an object pipeline. Cmdlets emit **non-terminating errors**, terminating exceptions, or warning/error records; native programs return **numeric process exit codes**.

| Mechanism | Meaning | Notes |
| --- | --- | --- |
| <code>$LASTEXITCODE</code> | Exit code of most recent relevant native executable | Retains stale values if no native program ran |
| <code>$?</code> | Boolean success of previous statement/pipeline | Does not preserve numeric exit code |
| <code>$ErrorActionPreference</code> | Policy governing PowerShell non-terminating errors | Does not treat native exits identically across versions |
| <code>-ErrorAction Stop</code> | Promotes eligible cmdlet errors to terminating | Does not override shell/filesystem permissions |
| <code>throw</code> | Raises a terminating PowerShell error | Launcher must handle error/exit mapping |
| <code>exit N</code> | Sets script/process exit code per context | Use only when terminating that script/process intentionally |

### 11.1. Capture Native Exit Code 7 Immediately

~~~powershell
# Windows-only illustration using built-in cmd.exe:
& cmd.exe /d /c exit /b 7
$nativeCode = $LASTEXITCODE

if ($nativeCode -ne 7) {
    throw "Expected native exit 7, got $nativeCode"
}
~~~

PowerShell 7.3+ updated native argument passing, and modern PowerShell 7 versions also expose native error action preferences. **Never rely on unpinned settings** or assume nonzero native exit automatically becomes a terminating exception everywhere.

### 11.2. Test Cmdlet Non-Terminating Errors Separately

~~~powershell
try {
    Get-Item -LiteralPath './fixture-that-does-not-exist.txt' -ErrorAction Stop |
        Out-Null
    throw 'Expected Get-Item to fail'
}
catch {
    if ($_.Exception.Message -eq 'Expected Get-Item to fail') {
        throw
    }
    Write-Output 'Observed missing file'
}
~~~

Using a missing path inside a lab workspace demonstrates error capture. Production tests should match stable **error categories or identifiers** instead of fragile localized English messages.

### 11.3. Never Let `Write-Output` Mask a Native Failure

~~~powershell
# Wrapper pattern to avoid:
# & some-native-tool.exe --check
# Write-Output 'Completed'
~~~

Printing `Completed` after a native tool fails without returning the nonzero code makes CI report false success. Capture `$LASTEXITCODE` right after the call, check against contract, and call `exit N` or `throw` cleanly at the entrypoint.

### 11.4. PowerShell Scripts and Child `pwsh` Processes

`pwsh -File` and `pwsh -Command` follow distinct CLI and exit-propagation rules; never assume caller `$?` alone reveals full child behavior. For end-to-end checks, invoke the **exact launcher command**, capture numeric `$LASTEXITCODE` after exit, and inspect stdout, stderr, and artifacts.

## 12. CMD/Batch: `ERRORLEVEL` and Expansion Timing

In CMD, `ERRORLEVEL` reflects command status per interpreter rules; `%ERRORLEVEL%`, `IF ERRORLEVEL N`, and delayed expansion frequently surprise authors inside parenthesized blocks.

### 12.1. Testing a Child Returning Code 7

~~~bat
@echo off
setlocal
cmd.exe /d /c exit /b 7
set "RC=%ERRORLEVEL%"
echo Child status=%RC%
endlocal & exit /b %RC%
~~~

Intended for a **standalone `.cmd` file**. Status is captured immediately before intermediate commands alter it. Inside parenthesized blocks, percent expansion happens at parse time; switching to delayed expansion requires checking whether fixture data contains `!`.

### 12.2. `IF ERRORLEVEL` Tests a Threshold

~~~bat
rem IF ERRORLEVEL 7 means ERRORLEVEL >= 7 in CMD conventions.
rem It does not mean "equal to 7".
~~~

When an exact `7` is required, capture and compare with version/context-safe syntax or verify from an outer test harness. Never substitute a `>=` threshold check and call it exact equality.

### 12.3. Never Reuse One Quoting Pattern Across Bash, CMD, and PowerShell

PowerShell invocation, CMD parsing, and Bash word splitting obey distinct rules. Minimal reproductions of argument bugs must preserve the real caller shell, binary, argument layout, and OS—translating shells often erases the bug.

## 13. Capturing stdout, stderr, and Status Together in Bash

A small harness collects all three channels cleanly without merging:

~~~bash
# Inside an isolated lab folder with fresh filenames:
(
    printf 'DATA\n'
    printf 'DIAG\n' >&2
    exit 7
) > out.txt 2> err.txt

rc=$?

printf 'rc=%s\n' "$rc"
printf 'stdout bytes=%s\n' "$(wc -c < out.txt)"
printf 'stderr bytes=%s\n' "$(wc -c < err.txt)"
~~~

**Expected:** status `7`, one `DATA` line on stdout, one `DIAG` line on stderr. When the expectation is `DATA\n` and empty stderr, this fails on **two dimensions**: exit status and stderr. Checking only one would miss half the failure.

### 13.1. Cleanup Commands Must Never Turn Tests Green

~~~bash
# Buggy pattern:
# failing-command > out.txt
# rm -f tmp-file
# echo "Done"
# exit $?
~~~

After `echo`, `$?` is normally `0`, erasing `failing-command`'s code. Capture and check exit status before cleanup, and report cleanup errors independently.

### 13.2. Avoid Distorting Contracts Merely to Measure Them

Redirecting stdout from a terminal to a file causes many programs to disable progress/color, change buffering, or skip prompts. Record whether tests use a PTY or pipe and run UI tests separately where needed; **never assume PTY and non-PTY output are byte-identical**.

## 14. Rich Exit Contracts: Multiple Expected Failure Modes

A CLI may define:

| Outcome Class | Illustrative Exit Code | Additional Oracle |
| --- | --- | --- |
| Valid, succeeded | 0 | Valid JSON schema and artifact |
| Invalid flags | 2 | No artifact created, stderr states error category |
| Missing input file | 3 | Other files untouched |
| Business validation failure | 10 | Diagnostic file matches error schema if required |
| Interrupted/timeout | Launcher-specific code/reason | Zero duplicate effects, cleanup completed |
| Native dependency failure | Tool-mapped code | Stable error message, uncommitted transaction |

Numbers above illustrate **sample contract codes**, not universal CLI standards. In review, confirm every outcome maps clearly, has tests, and isn't rewritten accidentally by wrappers or schedulers.

### 14.1. Never Test Only the "Happy Path"

Testing only valid inputs leaves missing files, corrupt JSON, permission errors, and failing tools untested. Cover at least:

- Valid input.
- Missing or unreadable input.
- Empty or malformed data.
- Denied or pre-existing output path.
- Dependency command failure.
- Cleanup on failure.
- Re-runs when artifacts already exist.
- Interruption/timeout where contracted.

### 14.2. Separate Expected Domain Nonzero from System Failures

In search tools, "zero matches" can be an expected domain result, whereas "unreadable file" is a system failure. When both return nonzero, harnesses rely on contracted exit codes and stable diagnostics rather than lumping both together.

## 15. Side Effects: Modeling Pre-Run and Post-Run State

A command acts as a state transition:

\[
S_0 \xrightarrow{\text{command}} S_1
\]

`S_0` is the pre-run state; `S_1` is the post-run state. Side-effect oracles assert the **allowed state delta**, not merely the presence of an output file.

### 15.1. State Categories to Inspect

| Category | Expected Side Effect | Forbidden Side Effect |
| --- | --- | --- |
| Filesystem | Creates exact <code>report.json</code> | Modifies input, deletes unrelated files |
| Directory | Creates private run workspace | Creates files outside allowed root |
| Permissions | Secret file restricted | World-writable or FullControl granted |
| Processes | Spawns helper and awaits exit | Leaves orphan processes or stray listeners |
| Environment | Adjusts child env as needed | Mutates caller's persistent PATH |
| Network | Sends one call to fake endpoint | Hits production API, leaks secrets |
| Database | Inserts one sandbox test record | Commits duplicates or production rows |
| Scheduler/service | Updates authorized test job | Stops/restarts live services |
| Logs | Records clear diagnostics | Logs tokens, passwords, or customer PII |
| Cache | Writes namespaced test cache | Pollutes shared caches of other jobs |

### 15.2. Contracts Combine Presence and Absence Assertions

For a script outputting one artifact, check more than `-f report.json`:

1. Confirm the artifact did not exist pre-run.
2. Confirm it exists post-run at the exact path and file type.
3. Verify schema, content, and bytes.
4. Confirm input files and non-allowlisted directories remained unchanged.
5. Confirm zero stray temp files or processes persist beyond policy.
6. Verify re-runs obey idempotency rules.

**Leftover files from earlier runs** cause false PASSes. Start each run in a fresh workspace or reset state under verified ownership.

## 16. Observing Filesystem Side Effects with Fixtures and Manifests

Inside a test-owned lab directory, compare file lists, sizes, checksums, or contents before and after execution. Remember these checks are **point-in-time snapshots**, not race-proof audits.

### 16.1. Isolate Every Lab in Its Own Directory

~~~bash
# Unix-like example using installed tooling only:
lab=$(mktemp -d) || exit 2

# All created files remain strictly inside $lab.
printf 'alpha\n' > "$lab/input.txt"
printf 'expected\n' > "$lab/expected.txt"

# Track exact filenames created so cleanup remains strictly scoped.
printf 'Lab created: %s\n' "$lab"
~~~

Confirm `mktemp -d` succeeded before continuing. Never populate `$lab` from untrusted inputs and pass it to `rm -rf` in cleanup.

### 16.2. Snapshot Input Bytes Before Execution

~~~bash
# Copy fixture bytes using cmp or checksum for comparison:
cp -- "$lab/input.txt" "$lab/input.before"
~~~

After executing the command under test:

~~~bash
if ! cmp -s -- "$lab/input.before" "$lab/input.txt"; then
    printf 'Input was unexpectedly modified\n' >&2
    exit 1
fi
~~~

Comparing copies detects net byte changes. If a buggy script modifies and then restores identical bytes, end-state checks miss it; when **zero write attempts** are mandatory, enforce read-only mounts, ACLs, or filesystem audits in the sandbox.

### 16.3. Include Hidden Files and Symlinks in Directory Listings

Plain `ls` skips dot-files. Tools may drop `.cache`, lock files, or symlinks. When asserting **zero unexpected files**, enumerate entries via workspace-scoped APIs with explicit rules for hidden items, symlinks, and subdirectories.

Never scan an entire home directory for side effects when only one lab folder is in scope.

### 16.4. `mtime` Alone Is Not Proof

File sizes and modification timestamps can stay unchanged despite altered bytes, depending on clock granularity or deliberate timestamp resets. Assert exact contents/metadata; enforce permissions or audits when zero write attempts are required.

## 17. Verifying Artifact Bytes, Encoding, and Line Endings

Output reading `Tiếng Việt` cleanly in an editor may fail downstream consumers over byte encoding. Check:

- UTF-8 with or without BOM.
- UTF-16 or legacy code pages.
- CRLF vs. LF.
- Presence of trailing newline.
- NUL or control bytes.
- Stray ANSI escape sequences in data files.

### 17.1. Inspect Raw Bytes with Built-In Tools

~~~bash
# Lab files without secrets only:
od -An -tx1 "$lab/report.txt"
wc -c < "$lab/report.txt"
~~~

`od` prints hex bytes so `0d 0a` (CRLF) stands out from `0a` (LF). In PowerShell, inspect lab artifacts via `[IO.File]::ReadAllBytes` without dumping sensitive payloads to logs.

### 17.2. PowerShell Encodings Vary Across Versions

Windows PowerShell 5.1 and PowerShell 7.x differ in default encodings on `Out-File`, `Export-Csv`, and redirection. Specify explicit encoding APIs and assert output bytes:

~~~powershell
# Applies strictly inside a newly created temp lab path:
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText($artifactPath, 'demo', $utf8NoBom)
~~~

Notice source `.ps1` files containing Unicode under Windows PowerShell 5.1 may require a UTF-8 BOM for the parser itself; **source file encoding** and **artifact encoding** are separate concerns.

### 17.3. Should Byte Differences Always Fail?

Only when the byte format is contracted. If consumers parse CSV across LF and CRLF, semantic parsed comparisons avoid brittle failures. Conversely, signed or hashed artifacts break on a single changed byte. **Match the oracle to the real consumer** rather than normalizing blindly.

## 18. Side Effects on Environment Variables and Working Directory

Environment variables belong to each process and pass down to children per launcher rules. Scripts sourced into the current shell mutate caller state, whereas scripts spawned as child processes normally cannot mutate the parent process's environment directly.

### 18.1. Bash: Sourcing Mutates Caller Shell State

~~~bash
# Subshell demonstration protecting your interactive terminal:
(
    OLD_VALUE=$PATH

    # Simulates a sourced script altering caller PATH:
    PATH=/usr/bin:/bin

    if [ "$PATH" = "$OLD_VALUE" ]; then
        printf 'PATH unchanged\n'
    else
        printf 'PATH changed inside test subshell\n'
    fi
)
~~~

When testing a sourced library, assert **permitted variable changes** while ensuring shell options, traps, functions, and CWD remain intact. Running a sourced library only inside a child shell misses state leaks affecting callers.

### 18.2. PowerShell: Dot-Sourcing vs. Subprocess Invocation

~~~powershell
# Dot-sourcing in PowerShell modifies the caller scope:
# . './trusted-library.ps1'
# & './trusted-library.ps1'
~~~

Call operators isolate scopes differently from spawning a `pwsh` child process, though neither isolates filesystems or networks alone. Match the test invocation model to how **session state** is consumed.

### 18.3. Never Dump the Entire Environment to Test It

Raw environments contain tokens, proxy credentials, and internal paths. Assert an **allowlisted set of variables**, verify expected types/values, and sanitize logs—using fake mock tokens when presence/format checks suffice.

## 19. Testing Side Effects on Processes, Signals, and Open Handles

A CLI can exit cleanly yet leak background children, lock files, open file descriptors, or sockets. Checking only stdout and parent exit code misses all of them.

### 19.1. Questions to Answer

- Which child processes spawned, and **who owns them**?
- Did the parent properly wait for child completion?
- On timeout, do any children keep running unnoticed?
- Does a surviving descendant hold stdout/stderr pipes open?
- Were temp files, locks, sockets, and file handles closed/cleaned?
- On interrupt, does rollback or safe recovery exist?
- Does cleanup race with a worker still touching an artifact?

### 19.2. Track Processes by Ownership, Not Generic Names

~~~bash
# Print metadata solely for the current shell process:
printf 'shell pid=%s parent=%s\n' "$$" "$PPID"
# Where ps supports it, inspect only the known test PID:
# ps -o pid,ppid,stat,command -p "$$"
~~~

Never call `pkill tool-name` or `killall` in cleanup: they hit unrelated processes. Record PIDs/handles of **harness-spawned children** at creation time and apply scoped cancellation and timeout policies.

### 19.3. Parent Exit 0 Does Not Guarantee Background Completion

~~~bash
# PATTERN FOR ANALYSIS — never use as a completion test:
# long_job &
# echo "started"
# exit 0
~~~

Exit `0` may confirm only **job launch**, not completion. Asynchronous workflows require job IDs, status checks, completion events, or explicit waits. Even over SSH, dropping a client connection does not guarantee remote tasks stopped.

### 19.4. Design Cleanup for Partial Failures

Bash `trap EXIT` and PowerShell `try/finally` handle normal and many error exits, yet `SIGKILL`, host crashes, or forced kills skip them. Sandbox workspaces require **out-of-band lifecycle and orphan-reaping policies** rather than relying solely on traps.

## 20. Network and External Side Effects: Test Doubles, Calls, and Credentials

Jobs often call APIs, send emails, open tickets, update databases, publish artifacts, or restart services. Never test those side effects directly against production.

### 20.1. Three Observation Tiers

| Tier | Implementation | Verified Scope |
| --- | --- | --- |
| Pure unit test | Inject fake client/function | Inputs, expected calls, zero unexpected calls |
| Component/integration | Local mock service / sandbox DB | Request schemas, counts, state transitions |
| End-to-end staging | Dedicated staging endpoint + test creds | Real auth, TLS, permissions, live side effects |

No single tier replaces the others. Mocks run fast and deterministically yet **miss TLS, DNS, host-key, and live schema drift**. Integration tests narrow that gap while keeping credentials and side effects strictly sandboxed.

### 20.2. Call-Count Oracle

Suppose business rules require **exactly one** notification request on success:

~~~text
Given:
  data fixture has two valid rows

When:
  report job completes

Then:
  exit = 0
  stdout is valid JSON
  fake notifier receives exactly one request
  request body matches schema
  no requests go to external endpoints
  input files unchanged
~~~

Assert **no second request occurred** and no secrets entered the body—not merely "at least one request arrived".

### 20.3. Timeouts Leave Remote Side Effects Uncertain

If a client times out after transmitting a request, the server **may have committed** even though the response vanished. Blind retries risk duplicate records, payments, or deploys. Simulate "committed remotely, response lost" in tests to verify idempotency keys, reconciliation, or state queries per contract.

### 20.4. Don't Enable Network Access "For Convenience"

A JSON parser test needs neither DNS, API tokens, nor internet access. Stripping network access speeds tests and improves safety. Conversely, SSH/TLS tests must validate real test trust anchors rather than disabling certificate verification to force tests green.

## 21. Idempotency: Compare State Transitions Across Re-Runs

An operation is **idempotent** if repeating it under specified conditions introduces no additional business side effects beyond the target outcome. This governs state transitions, not merely stdout strings.

### 21.1. Two-Run Model

~~~text
S0: no report exists
Run 1: report created, one metadata record registered
S1: report valid, one metadata record
Run 2: same input / same operation key
S2: report valid, still one metadata record
~~~

If Run 2 prints `Already processed` and exits `0`, stdout differs from Run 1 while **the state contract still passes**. Conversely, printing `OK` twice while inserting two metadata records is a bug.

### 21.2. Idempotency Assertions

- Record counts and object sets **do not grow unintentionally**.
- Output artifacts preserve contracted content and identity.
- Duplicate notifications are suppressed if policy forbids them.
- Unrelated files stay untouched.
- Second-run exit status matches contract.
- Corrupted pre-existing state triggers a clear failure or policy-defined repair.

### 21.3. Native Retries Give At-Least-Once, Not Exactly-Once

Distributed workflows typically offer at-least-once delivery at best. Achieving logical exactly-once effects requires idempotency keys, transactions, or receiver deduplication. Test retry and lost-response paths explicitly instead of guessing with `sleep` or trusting transport guarantees.

## 22. Separating Setup, Action, Observe, Assert, and Teardown

A clean side-effect test follows an explicit lifecycle:

~~~mermaid
flowchart TD
    A["SETUP: new private workspace, fixture state S0"] --> B["ACT: run exact shell/tool"]
    B --> C["OBSERVE: status/stdout/stderr/S1"]
    C --> D["ASSERT: output, exit, allowed state diff"]
    D --> E["TEARDOWN: owned resources only"]
    E --> F{"Assertions/cleanup succeeded?"}
    F -->|Yes| G["PASS"]
    F -->|No| H["FAIL + sanitized evidence"]
~~~

### 22.1. Setup Must Never Rely on Stale Artifacts

If a prior run left `output.json`, a weak check like `test -f output.json` passes even when the current run created nothing. Provision a **fresh workspace per test** or verify an empty baseline, checking timestamps/run IDs where needed.

### 22.2. Observe Before Teardown

Deleting the workspace before recording side effects destroys all proof. Capture file lists, hashes, permissions, and mock request logs into memory or a dedicated diagnostic artifact prior to cleanup.

### 22.3. Teardown Must Not Mask Test Failures

If a test fails with `7` and cleanup exits `0`, returning cleanup's status makes CI report a false pass. Conversely, if business checks pass yet cleanup fails to release a critical lock or temp artifact, report the cleanup failure per policy.

### 22.4. Scope Temporary Resources by Ownership

Create directories with `mktemp -d` in approved locations and remove strictly test-created entries. Never invoke `rm -rf "$USER_INPUT"` or `Remove-Item -Recurse` on unverified paths. On Windows, use `New-Item` inside a dedicated temp root, validate paths, and remove via `Remove-Item -LiteralPath` once ownership is confirmed.

## 23. Determinism, Clocks, Locales, Randomness, and Parallel Runs

Golden comparisons commonly fail from environmental jitter rather than logic bugs:

- Timestamps and timezones/DST.
- Random IDs/UUIDs.
- PIDs, hostnames, and temp paths.
- Directory enumeration ordering.
- Locale and collation rules.
- Network jitter and retry backoff.
- Scheduler concurrency.
- Tool versions, OSes, and CPU architectures.

### 23.1. Fix Inputs Rather Than Scrubbing Outputs Blindly

When code accepts clocks or RNGs via dependency injection, pass **fixed clocks and seeds** in tests. Where impossible, assert value types, relations, or bounded ranges rather than hardcoded timestamps.

### 23.2. Locale and Encoding Are Independent Variables

Passing `LC_ALL=C` to a child ensures byte-order sorting without altering machine-wide settings—yet UTF-8 collation still differs across OSes. In PowerShell, `Get-Culture` and globalization libraries affect date and number formatting too.

### 23.3. Unstable Order May Be Permitted or Broken

When output represents an unordered set, normalize **as a set** before comparing. When output is a ranked list or priority queue, order is part of the contract and **tests must never sort away ordering bugs**.

### 23.4. Parallel Runs Expose Shared-State Collisions

Tests sharing `/tmp/report.txt`, a local port, an env variable, or a fake DB pass sequentially yet corrupt each other in parallel. Use test-scoped names, ports, and databases, isolated fixtures, locks where needed, and strict cleanup ownership.

## 24. Golden Files and Snapshot Tests: Use with Discipline

A **golden file** is a human-reviewed reference output for a fixed fixture. It fits CLIs emitting mostly stable text, JSON, or CSV.

### 24.1. Golden Workflow

~~~text
Fixture input --run pinned CLI--> actual.txt
Golden expected.txt ----compare----> PASS/FAIL
~~~

When diffs appear, reviewers diagnose whether they show:

- A true regression.
- An approved contract update.
- Nondeterministic formatting requiring a semantic/property oracle.
- A broken fixture or stale baseline.

**Never auto-update snapshots on failure** just to clear CI—that freezes new bugs as expected baselines.

### 24.2. Goldens Must Be Independently Verified

Generating a golden directly from buggy code bakes bugs in forever. Derive baselines from **specifications, schemas, independent calculations, or reviewed reference code**, auditing key business invariants even on large files.

### 24.3. Byte-Level vs. Semantic-Level Snapshots

Git or editors converting CRLF to LF change file bytes. Byte tests catch this rightly if strict LF/BOM is required, yet fail noisily if only parsed records matter. Document the **exact comparison tier** rather than applying sloppy normalizations.

### 24.4. Version Golden Files Across Schema Changes

During a `v1` to `v2` schema shift, keep both golden sets or migration tests while old consumers remain supported. Reviewers should see clear explanations in PRs rather than blind thousand-line snapshot diffs.

## 25. Property-Based and Metamorphic Tests for Shell Scripts

When diverse inputs, dynamic timestamps, or generated IDs prevent exact snapshot matching, test **invariants** and cross-run relations.

### 25.1. Useful Invariants

For a list-sorting CLI:

- Output contains the exact same **multiset** of items as input (no drops or duplicates).
- Order increases monotonically per the declared comparator.
- Identical inputs and pinned environment yield identical output if determinism is contracted.
- Zero writes occur outside authorized output paths.
- Invalid input yields an explicit contracted exit code.

Asserting "output has N lines" alone is too weak, because dropping one record while duplicating another preserves line count.

### 25.2. Metamorphic Relations

If a record-counting script is order-independent, reversing input lines must **preserve the exact total**. Appending one valid record must increment the count by `1`. Such relations catch errors across arbitrary inputs without maintaining huge golden catalogs.

### 25.3. Combining Multiple Oracle Layers

~~~text
For every fixture with N valid input rows:
  exit_code == 0
  parsed_json.rows == N
  stdout contains exactly one JSON document
  input bytes remain unchanged
  exactly one report artifact is created
  no forbidden external calls occur
  repeated invocation follows idempotency contract
~~~

Layered oracles resist brittle formatting churn while catching far deeper bugs than raw snapshots.

### 25.4. Side-Effect Property Tests Must Reset State

Scripts mutating databases or caches are not pure functions; identical inputs yield different results across states. Property tests must explicitly reset **initial states/preconditions**, isolate workspaces, and clean up rather than confusing state drift with nondeterminism.

## 26. Self-Contained Bash Harness: Checking stdout, stderr, Status, and Filesystem

This standalone example uses `mktemp -d` for a **single fresh temp directory**, writes fixtures and a sample script, and exercises **both success and failure paths** with zero network calls, zero elevated privileges, and zero edits outside the lab folder.

### 26.1. Contract Under Test

Inputs:

- Arg 1: path to a text file holding record lines.
- Arg 2: output report file path.

Expected success:

- Stdout is exactly `ok` + LF.
- Stderr is empty.
- Exit code `0`.
- Output file contains `records=N` + LF.
- Input file bytes unchanged.

Expected invalid input:

- Stdout is empty.
- Stderr is `Invalid input` + LF.
- Exit code `2`.
- Zero new report files created.

### 26.2. Harness and Sample Script

~~~bash
(
    set -eu
    lab=$(mktemp -d) || exit 2

    cleanup() {
        # Remove strictly known paths inside the newly created directory.
        rm -f -- "$lab/input.txt" "$lab/input.before" \
            "$lab/make-report.sh" "$lab/expected.out" \
            "$lab/expected.err" "$lab/expected.report" \
            "$lab/actual.out" "$lab/actual.err" \
            "$lab/report.txt" "$lab/negative.out" \
            "$lab/negative.err" "$lab/no-report.txt"
        rmdir -- "$lab" 2>/dev/null || :
    }
    trap cleanup EXIT

    printf 'alpha\nbeta\n' > "$lab/input.txt"
    cp -- "$lab/input.txt" "$lab/input.before"
    printf 'ok\n' > "$lab/expected.out"
    printf 'Invalid input\n' > "$lab/expected.err"
    printf 'records=2\n' > "$lab/expected.report"

    cat > "$lab/make-report.sh" <<'APP'
#!/bin/sh
set -eu
if [ "$#" -ne 2 ] || [ ! -f "$1" ]; then
    printf 'Invalid input\n' >&2
    exit 2
fi
count=$(awk 'END { print NR }' "$1")
printf 'records=%s\n' "$count" > "$2"
printf 'ok\n'
APP

    failed=0

    # PASS case: isolate streams and capture status immediately.
    if /bin/sh "$lab/make-report.sh" \
         "$lab/input.txt" "$lab/report.txt" \
         > "$lab/actual.out" 2> "$lab/actual.err"; then
        code=0
    else
        code=$?
    fi

    if [ "$code" -ne 0 ]; then
        printf 'FAIL: success-case exit=%s\n' "$code" >&2
        failed=1
    fi

    if ! cmp -s -- "$lab/expected.out" "$lab/actual.out"; then
        printf 'FAIL: stdout bytes\n' >&2
        failed=1
    fi

    if [ -s "$lab/actual.err" ]; then
        printf 'FAIL: stderr not empty\n' >&2
        failed=1
    fi

    if [ ! -f "$lab/report.txt" ] ||
       ! cmp -s -- "$lab/expected.report" "$lab/report.txt"; then
        printf 'FAIL: report content\n' >&2
        failed=1
    fi

    if ! cmp -s -- "$lab/input.before" "$lab/input.txt"; then
        printf 'FAIL: input unexpectedly modified\n' >&2
        failed=1
    fi

    # Negative case: missing input path inside the same lab.
    if /bin/sh "$lab/make-report.sh" \
         "$lab/missing.txt" "$lab/no-report.txt" \
         > "$lab/negative.out" 2> "$lab/negative.err"; then
        bad_code=0
    else
        bad_code=$?
    fi

    if [ "$bad_code" -ne 2 ]; then
        printf 'FAIL: negative exit=%s\n' "$bad_code" >&2
        failed=1
    fi

    if [ -s "$lab/negative.out" ]; then
        printf 'FAIL: negative stdout not empty\n' >&2
        failed=1
    fi

    if ! cmp -s -- "$lab/expected.err" "$lab/negative.err"; then
        printf 'FAIL: negative stderr\n' >&2
        failed=1
    fi

    if [ -e "$lab/no-report.txt" ]; then
        printf 'FAIL: negative case created an artifact\n' >&2
        failed=1
    fi

    if [ "$failed" -ne 0 ]; then
        printf 'TEST FAIL\n' >&2
        exit 1
    fi

    printf 'TEST PASS\n'
)
~~~

### 26.3. Why This Beats Simple Exit-Code Checking

This harness independently catches:

1. Wrong exit status.
2. Incorrect stdout bytes or missing LF.
3. Unexpected warnings leaking onto stderr.
4. Missing, stale, or corrupt report artifacts.
5. Unexpected input mutations.
6. Unclassified missing-input errors.
7. Stray artifacts generated on negative paths.

Everything runs **strictly inside a private lab workspace** without touching external resources.

### 26.4. Practical Limits and Production Enhancements

This is an instructional demo, not an audited test framework. Real production suites add:

- Platform verification for `mktemp`, `awk`, `cmp`, and shell options.
- Verification that tools/fixtures are regular test-owned files, never untrusted symlinks.
- Bounded output size and execution timeouts.
- Assertions confirming zero unexpected files or subdirectories.
- Artifact permission/ownership assertions where relevant.
- Explicit cleanup-failure reporting when residual state matters.
- Unique per-run workspaces for parallel CI.
- Non-ASCII encoding, BOM, and line-ending cases.
- Strict avoidance of `rm -rf` on externally derived paths.

**Important:** Cleanup above deletes only listed filenames inside `lab`; if the script under test writes unexpected extra files, `rmdir` fails and preserves the folder for inspection. Production harnesses handle residuals per policy without blindly deleting unowned files.

## 27. PowerShell Harness: Separating Exit Codes, Streams, and Artifacts

Because PowerShell handles pipeline objects and `ErrorRecord`s, PowerShell tests must distinguish **object output**, **numeric native child statuses**, **diagnostics**, and **file side effects**.

The example below writes an ASCII `.ps1` in a private temp folder, launches the active PowerShell binary as a **child process**, and verifies streams and artifacts without elevated privileges or network calls.

### 27.1. Ownership-Scoped PowerShell Harness

~~~powershell
$ErrorActionPreference = 'Stop'

$lab = Join-Path ([IO.Path]::GetTempPath()) (
    'shell-contract-' + [Guid]::NewGuid().ToString('N')
)
New-Item -ItemType Directory -Path $lab -ErrorAction Stop | Out-Null

$scriptPath = Join-Path $lab 'tool.ps1'
$outPath = Join-Path $lab 'stdout.txt'
$errPath = Join-Path $lab 'stderr.txt'
$artifact = Join-Path $lab 'artifact.txt'

try {
    # Pure ASCII source for compatibility across Windows PS 5.1 and PS 7.
    $lines = @(
        'param([string] $OutputPath)',
        '$utf8 = New-Object System.Text.UTF8Encoding($false)',
        '[IO.File]::WriteAllText($OutputPath, "ok", $utf8)',
        'Write-Output "SUCCESS"',
        'exit 0'
    )

    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [IO.File]::WriteAllLines($scriptPath, $lines, $utf8NoBom)

    $enginePath = (Get-Process -Id $PID).Path
    if ([string]::IsNullOrWhiteSpace($enginePath)) {
        throw 'Cannot resolve PowerShell executable'
    }

    & $enginePath -NoProfile -NonInteractive -File $scriptPath -OutputPath $artifact 1> $outPath 2> $errPath
    $rc = $LASTEXITCODE

    if ($rc -ne 0) {
        throw "Child returned status $rc"
    }

    # Compare semantic text without assuming > redirection byte formatting.
    $stdoutText = Get-Content -LiteralPath $outPath -Raw
    if ($stdoutText.Trim() -cne 'SUCCESS') {
        throw 'Unexpected stdout'
    }

    $stderrText = if (Test-Path -LiteralPath $errPath) {
        Get-Content -LiteralPath $errPath -Raw
    }
    else {
        ''
    }

    if (-not [string]::IsNullOrWhiteSpace($stderrText)) {
        throw 'Unexpected stderr'
    }

    if (-not (Test-Path -LiteralPath $artifact -PathType Leaf)) {
        throw 'Missing output artifact'
    }

    $actual = [IO.File]::ReadAllText($artifact, $utf8NoBom)
    if ($actual -cne 'ok') {
        throw 'Wrong artifact contents'
    }

    Write-Output 'TEST PASS'
}
finally {
    foreach ($p in @($scriptPath, $outPath, $errPath, $artifact)) {
        if (Test-Path -LiteralPath $p -PathType Leaf) {
            Remove-Item -LiteralPath $p -Force -ErrorAction Stop
        }
    }
    Remove-Item -LiteralPath $lab -ErrorAction Stop
}
~~~

### 27.2. Why Launch a Child Process?

- Runs the script under the **exact target executable/engine** rather than confusing host terminals with engines.
- `-NoProfile -NonInteractive` strips startup profile and prompt interference.
- Captures **numeric exit status** rather than treating printed `SUCCESS` as proof.
- Redirects stdout and stderr separately.
- Verifies artifacts independently of console streams.
- Uses a uniquely named temp folder to avoid stale collisions.

### 27.3. Controls and Caveats

- `(Get-Process -Id $PID).Path` can be empty or inappropriate inside embedded hosts; pin an approved binary path via CI config.
- PowerShell `1>`/`2>` redirection encoding varies across editions/versions. This example reads **semantic text** via `Get-Content`; strict byte checks should use byte-safe capture APIs.
- `Trim()` fits only when **exact trailing whitespace/EOL is not contracted**; skip trimming for strict protocols.
- Cleanup cannot run on forced termination; locked files still fail cleanup and require separate reporting.
- Cover negative paths too: `exit 7`, error categories, and **absence of artifacts**.
- When loading modules, DLLs, or native binaries, pin them alongside `PATH`/`PSModulePath` and test under real permissions.

## 28. Test Matrix Across Shells, OSes, and Launchers

There is no single "universal environment". Build the matrix strictly from **environments your script commits to support**, not every imaginable permutation.

| Dimension | Sample Values | What to Compare |
| --- | --- | --- |
| Shell | POSIX sh, Bash, Windows PS 5.1, PS 7, CMD | Parsing, error handling, exit status |
| OS | Linux, Windows, macOS | Paths, permissions, utility availability |
| Launcher | Terminal, CI, cron, service, SSH | CWD, env, stdin/TTY, exit propagation |
| Input | Valid, empty, malformed, missing | stdout, stderr, status, state |
| Encoding | UTF-8 BOM/no BOM, CRLF/LF | Bytes, parsing, artifacts |
| Permissions | Read-only input, unwritable output | Forbidden paths remain untouched |
| PATH | Binary present/missing/alternate version | Intended command resolution |
| TTY | stdin/out/err attached to TTY vs. pipe | Interactive vs. non-interactive behavior |
| Process | Single, concurrent, interrupted | Cleanup and zero duplicate effects |
| Network | Mock success/error/timeout | Call count, zero secret leaks |
| Existing state | Artifact absent/present/stale | Zero false passes, overwrite/idempotency |
| Locale/time | Supported cultures/timezones | Formatting and sorting order |

### 28.1. Scope the Matrix to Support Commitments and Risk

A script running exclusively under non-interactive Linux Bash CI need not simulate Windows PowerShell. Still, test the exact **Bash version/runner image, CWD/PATH, permissions, and I/O contract**.

For cross-platform CLIs, verify **native argv, encoding, paths, and error propagation** on every contracted shell/OS—never assume Bash success implies PowerShell 7 or CMD compatibility.

### 28.2. CI Must Propagate the Test Suite's Exit Code

A pipeline printing `Upload complete` after failed tests must not turn green. Inspect the test harness's process exit code rather than grepping logs for `PASS`.

### 28.3. Successful Artifact Upload Does Not Mean Valid Artifacts

CI can upload an empty or schema-invalid report after failure. Validate **test exit status, artifact existence, parsed schema, and access permissions** before publishing, retaining sanitized diagnostics for triage.

### 28.4. Parallel Tests Require Namespaced Resources

Tests sharing `/tmp/output.txt`, mock ports, or DB tables collide. Isolate via per-run workspaces/namespaces, sandboxed services, or bounded concurrency—never touch live production resources.

## 29. Failure Reporting: Actionable Evidence Without Secret Leaks

Readable, reproducible failure report example:

~~~text
Test: report-cli-invalid-input
Runtime: Bash 5.x, pinned Linux runner
Fixture: missing input, unique output workspace
Expected exit: 2
Actual exit: 0
Expected stdout: empty
Actual stdout: "OK" + LF
Expected stderr: InvalidInput category
Actual stderr: empty
Expected side effects: no report.json, no external calls
Actual side effects: report.json created
Evidence: sanitized stream diff and artifact metadata
~~~

This is **illustrative text**, not live machine telemetry.

### 29.1. Failure Taxonomy

- **Assertion failed:** command ran, outputs or state violated contract.
- **Setup failed:** failed to create fixtures/workspaces.
- **Tool unavailable:** missing interpreter or binary (do not label a business bug).
- **Timeout:** process missed deadline (remote effects may remain live).
- **Cleanup failed:** business checks passed yet leftover resources remained.
- **Test harness bug:** flawed fixture, oracle, or parser.
- **Infrastructure failure:** runner, disk, mock network, or environment permission outage.

### 29.2. Preserve Evidence Before Cleanup

Record exit status, sanitized stdout/stderr, artifact types/sizes/hashes/schemas, mock call counts, and key diffs before removing temp workspaces. Retain only policy-approved evidence—never raw tokens, private keys, full environments, or unrestricted core dumps.

### 29.3. Binary stdout

Never dump raw ZIP/image/binary payloads as text into public CI logs. Log byte length, hash, limited hex excerpts when helpful, and archive artifacts under access controls. Debug binary diffs with format-aware tools, not terminal screenshots.

### 29.4. Flaky Tests

Record run counts, failure rates, concurrency, seeds, platforms, versions, and failure signatures. One pass does not disprove a race. Never hike timeouts endlessly to paper over flakiness—diagnose the timing contract and stray side effects.

## 30. Diagnostic Matrix: Which Dimension Broke?

| Symptom | Likely Cause | First Check |
| --- | --- | --- |
| Stdout looks right yet status nonzero | App wrote partial output before failing | Capture immediate exit code and inspect artifact |
| Status `0` yet report missing | Stale CWD or wrong output path | Resolve absolute paths and verify existence/schema |
| Stderr has warnings alongside exit `0` | Tool logs progress/warnings to stderr | Check tool contract |
| CI green despite native binary failure | Subsequent command clobbered `$LASTEXITCODE`/`$?` | Capture native status right at call site |
| Bash pipeline passes despite stage 1 error | `pipefail` disabled and `PIPESTATUS` unread | Inspect per-stage status |
| Invalid JSON when logging enabled | Diagnostics leaked into stdout | Separate stdout and stderr |
| Exact text fails after OS migration | CRLF, UTF-8 BOM, or locale shift | Inspect raw bytes and schema |
| Output order shifts | Concurrency or locale collation nondeterminism | Confirm whether order is contracted |
| Snapshots drift every run | Embedded PID, timestamp, RNG, or temp path | Fix clock/seed or use property oracle |
| File content valid, permissions wrong | Writer umask or ACL differs | Check permission metadata |
| Artifact present pre-run | Unisolated workspace | Switch to fresh per-test workspace |
| Negative test "passes" via stale report | Artifact left from prior run | Assert artifact absence in `S_0` |
| Input silently mutated | Script ran an in-place tool | Compare pre/post input bytes and metadata |
| Race appears only in CI | Parallel tests share `/tmp` names | Per-run folders and controlled concurrency |
| Cleanup resets suite status to `0` | Shell returned cleanup's exit status | Save test code before cleanup |
| Background worker still alive | Parent awaited launcher only | Track owned job IDs/PIDs/handles |
| Network retries create duplicates | Remote committed before response loss | Test fake endpoint + idempotency |
| Test hangs reading stdin pipe | Writer left stdin open or binary prompted | Check EOF, TTY, and deadlines |
| Permission denied only under scheduler | Different service account | Check job identity, ACLs, and CWD |
| Tool output differs by version | Wrong binary via PATH/module resolution | Pin tool versions and paths |
| CMD misreads `ERRORLEVEL` in block | Parse-time percent expansion | Inspect blocks and delayed expansion |
| PowerShell object output misses text assertions | Formatting/serialization differences | Assert object properties and types |
| Over-aggressive `Normalize-All` hides bugs | Overly permissive oracle | Normalize only contracted variations |
| Cleanup wipes unrelated files | Path assembled from external input | Scope cleanup to test-owned workspace |

### 30.1. Suggested Diagnostic Order

1. **What actually ran?** Shell, executable path, version, and CWD.
2. **What arrived as input?** Args, stdin, files, encoding, environment.
3. **What status returned?** Numeric code, terminating errors, wrapper overrides.
4. **What went to streams?** Were stdout/stderr merged, buffered, or transcoded?
5. **What happened to artifacts?** Created in this run, valid content/schema/permissions?
6. **How did state change?** Input bytes, temp leftovers, network calls, stray children?
7. **Is the oracle trustworthy?** Are expected fixtures independent and accurate?
8. **How did cleanup and retries behave?** Any masked failures or duplicates?
9. **Reproducible?** Does it repeat in a fresh workspace matching the runner contract?
10. **Regression guarded?** Does an automated test prevent recurrence?

## 31. Scenario A — Pipeline Prints Valid-Looking Output While Losing Upstream Errors

### 31.1. Symptom

A Bash pipeline:

~~~bash
# Lab illustration: stage 1 emits partial data and fails.
(
    printf 'partial\n'
    exit 8
) | cat
~~~

Without `pipefail`, `cat` succeeds and the pipeline returns `0`. Tests checking only `partial` on stdout or pipeline code `0` falsely pass.

### 31.2. Which Oracles Were Missing?

- **Stdout:** emitted a line, even when the contract demands a complete report.
- **Exit code:** stage 1 returned `8`, yet the aggregate pipeline status hid it.
- **Side effect:** redirecting the pipeline into a file leaves a partial artifact on disk.

### 31.3. Minimal Reproduction

~~~bash
(
    set +e
    set +o pipefail

    ( printf 'partial\n'; exit 8 ) | cat
    codes=( "${PIPESTATUS[@]}" )

    printf 'producer=%s consumer=%s\n' "${codes[0]}" "${codes[1]}"
)
~~~

**Expected:** producer `8`, consumer `0`. Capturing `PIPESTATUS` immediately isolates both stages.

### 31.4. Remediation and Regression Test

If upstream failure must fail the report, propagate status (`pipefail` in Bash or explicit child tracking) and **publish artifacts only after validation**.

Assert in tests that pipeline failures **never** leave a report in the final publish path. Write to staging and promote atomically only when upstream statuses, schema, and content pass—enforcing side-effect atomicity rather than adding another print line.

### 31.5. Anti-Patterns to Avoid

Never append `|| true` just to pass CI. Never merge stderr into JSON stdout "to keep logs together". Never save a partial report as an expected snapshot.

## 32. Scenario B — PowerShell Prints `Completed` After a Native Binary Fails

### 32.1. Symptom

A PowerShell wrapper:

~~~powershell
# Anti-pattern assuming validator exits nonzero:
# & validator.exe --check './fixture.json'
# Write-Output 'Completed'
~~~

Errors appear on console, yet the scheduler sees `Completed` and marks the job succeeded.

### 32.2. Isolating Numeric Exit Codes

~~~powershell
# Windows-only safe test using cmd.exe:
& cmd.exe /d /c exit /b 7
$rc = $LASTEXITCODE

if ($rc -ne 7) {
    throw "Unexpected native status: $rc"
}
Write-Output 'Observed native failure 7'
~~~

**Expected:** diagnostic prints without turning exit `7` into business success. Production wrappers must call `exit` or `throw` per contract instead of merely logging.

### 32.3. Separate Cmdlet Errors from Native Process Exits

For cmdlets, handle `-ErrorAction Stop` and `ErrorRecord`s. For native binaries, capture `$LASTEXITCODE` immediately. Modern PowerShell 7 releases add native error preferences whose defaults vary by version—pin the runtime and test the exact tool.

### 32.4. Post-Fix Verification Matrix

- Native code `0` → wrapper exits `0` with schema-valid output.
- Native code `7` → wrapper maps to contracted nonzero exit with zero success artifacts.
- Other native codes → governed by policy, never swallowed.
- Stderr exposes no sensitive tokens or private paths.
- Task Scheduler/CI reads the real process exit status, not just console text.
- Output files are created once on success.

## 33. Scenario C — Valid Output Artifact While Mutating Input Unexpectedly

### 33.1. Symptom

A CSV-to-JSON script writes `report.json` with exact record counts, yet normalizes `source.csv` in place beforehand. Re-running reveals input bytes were altered.

### 33.2. Why Output/Status Assertions Miss It

Checking only:

~~~text
exit_code == 0
parsed_report.records == 2
~~~

passes, even though modifying read-only inputs violates the **state transition contract**.

### 33.3. Proper Fixture and Assertion

~~~bash
# Using a lab-created input fixture only:
cp -- source.csv source.before

# Run reviewed command writing to a distinct output path.

if ! cmp -s -- source.before source.csv; then
    printf 'FAIL: source file mutated\n' >&2
fi
~~~

Verify permissions/ownership alongside bytes when specified. If zero write attempts are required, run under read-only mounts/ACLs or filesystem auditing in the sandbox.

### 33.4. Architectural Fix

- Separate read-only input paths from writable output directories.
- Perform any normalization on temporary copies inside the job workspace.
- Restrict writes strictly to approved staging/output paths.
- Publish only after schema and exit checks pass.
- Include BOM, CRLF, and missing-EOF-newline input fixtures to verify normalization edge cases.

### 33.5. Takeaway

Forbidden side effects can happen even alongside **accurate output**. Tests must actively guard inputs and resources the script has no permission to touch.

## 34. Scenario D — Retry After Timeout Triggers Duplicate Side Effects

### 34.1. Symptom

A job calls a remote API to create a record. The server commits the record, then the response drops. The client times out, retries, and creates a second duplicate record.

### 34.2. Safe Repro Without Production Impact

Fake service contract:

~~~text
Request 1:
  receive operation_id=A
  commit record A
  intentionally drop response

Client:
  observes timeout
  retries operation_id=A

Request 2:
  receive operation_id=A
  return committed result

Expected:
  one logical record for operation A
  no duplicate
~~~

This specifies a **test double** without live requests. If an upstream API lacks idempotency, this test exposes unsafe retries—no Bash or PowerShell flag magically grants exactly-once remote semantics.

### 34.3. Verification Dimensions

| Dimension | Expected Outcome |
| --- | --- |
| Stdout | Valid single schema result, zero leaked credentials |
| Stderr | Timeout/retry diagnostics if contracted |
| Process exit | `0` once commit verified; nonzero/unknown if unconfirmed |
| Remote state | Exactly one logical record |
| Request count | Up to 2 transport calls, at most 1 business commit |
| Cleanup | No hanging jobs or locks |
| Audit | Recorded operation ID for reconciliation |

### 34.4. When a Test Cannot Conclude Success

If connectivity breaks before the client can query remote state, exiting `0` merely because "a retry was sent" violates commit-confirmation contracts. Expose an explicit `unknown` status and reconciliation flow, honoring **distributed-systems uncertainty**.

### 34.5. Takeaway

Clean stdout and exit `0` can still hide duplicate commits, just as timeouts can hide already-committed mutations. For stateful external tasks, **side-effect and idempotency tests** are mandatory parts of the contract.

## 35. Twenty-Two Guided Practical Experiments

Every experiment uses dummy data only. Whenever creating files, work inside an **isolated lab directory** with fresh filenames—never production paths, live networks, `root`, or Administrator. When a shell or tool is missing, document the limitation rather than elevating privileges to install software.

### 35.1. Experiment A — One Command, Three Observation Channels

~~~bash
(
    printf 'DATA\n'
    printf 'WARNING\n' >&2
    exit 7
) > ./lab-a.out 2> ./lab-a.err
rc=$?
printf 'code=%s\n' "$rc"
~~~

**Question:** Can stdout and stderr both carry text while exit code is nonzero? **Answer:** Yes. Exit `7`, stdout `DATA`, stderr `WARNING`—all three must be checked separately.

### 35.2. Experiment B — Identical Display, Different Bytes

~~~bash
printf 'OK'   > ./lab-b1.out
printf 'OK\n' > ./lab-b2.out
cmp -s -- ./lab-b1.out ./lab-b2.out
rc=$?
printf 'byte comparison code=%s\n' "$rc"
~~~

**Expected:** files differ on the trailing newline despite looking identical in terminals. `cmp`'s nonzero return is the **oracle result**, not a script failure.

### 35.3. Experiment C — Command Substitution Strips Newlines

~~~bash
a=$(printf 'hello')
b=$(printf 'hello\n')
if [ "$a" = "$b" ]; then
    echo 'same shell string'
fi
~~~

**Answer:** shell strings compare equal because command substitution strips trailing newlines; use file/byte oracles when exact EOL matters.

### 35.4. Experiment D — CRLF vs. LF

~~~bash
printf 'a\r\n' > ./lab-d-crlf.txt
printf 'a\n'   > ./lab-d-lf.txt
od -An -tx1 ./lab-d-crlf.txt
od -An -tx1 ./lab-d-lf.txt
~~~

**Expected:** CRLF ends in `0d 0a`, LF ends in `0a`. Preserve exact fixture bytes when testing parsers.

### 35.5. Experiment E — Capture Status Before Logging

~~~bash
/bin/sh -c 'exit 9'
rc=$?
printf 'log line\n'
printf 'captured child code=%s\n' "$rc"
~~~

**Answer:** prints `9`. Reading `$?` after `printf` would capture `0` instead of `9`.

### 35.6. Experiment F — Expected Nonzero Under `errexit`

~~~bash
(
    set -e
    if /bin/sh -c 'exit 4'; then
        echo 'unexpected pass'
        exit 1
    else
        code=$?
        [ "$code" -eq 4 ]
    fi
)
~~~

**Expected:** passes when status equals `4`. `if` lets the harness verify expected failures without exiting immediately under `set -e`.

### 35.7. Experiment G — Stage 1 Fails Yet Pipeline Exits 0

~~~bash
(
    set +e
    set +o pipefail
    false | cat
    printf 'default=%s\n' "$?"

    set -o pipefail
    false | cat
    printf 'pipefail=%s\n' "$?"
)
~~~

**Answer:** in Bash, default prints `0` while `pipefail` prints nonzero. Never assume `set -o pipefail` works in POSIX sh without verifying shell support.

### 35.8. Experiment H — Save `PIPESTATUS` Immediately

~~~bash
false | cat
codes=( "${PIPESTATUS[@]}" )
printf 'producer=%s consumer=%s\n' "${codes[0]}" "${codes[1]}"
~~~

**Expected:** producer nonzero, consumer `0`. Logging before saving `PIPESTATUS` overwrites stage statuses.

### 35.9. Experiment I — Empty stderr Despite Process Failure

~~~bash
/bin/sh -c 'exit 5' > ./lab-i.out 2> ./lab-i.err
rc=$?
printf 'code=%s\n' "$rc"
~~~

**Answer:** status `5` with an empty stderr file. Checking only for stderr error text misses silent failures.

### 35.10. Experiment J — stdout Has Output Despite Failure

~~~bash
/bin/sh -c 'printf "partial\n"; exit 8' > ./lab-j.out
rc=$?
printf 'status=%s\n' "$rc"
~~~

**Expected:** file exists with one line alongside exit `8`. Never publish partial output just because an artifact appeared.

### 35.11. Experiment K — Stale Artifact Causes False PASS

**Scenario:** `report.json` remained from an earlier run; the current command fails without writing, and the test checks only `test -f report.json`.

**Answer:** false PASS. Provision fresh per-case workspaces or confirm `S_0` lacks the output, then assert post-run content/schema.

### 35.12. Experiment L — Input Must Remain Unchanged

~~~bash
# Using a lab-created fixture file:
cp -- ./lab-input.txt ./lab-input.before
# Run script under test with read-only input.
cmp -s -- ./lab-input.before ./lab-input.txt
~~~

**Answer:** mismatched bytes break the read-only input contract. End-state equality alone misses overwrite-then-restore bugs; use OS isolation or audits where zero write attempts are strict.

### 35.13. Experiment M — Emit JSON and Verify Fields

~~~powershell
$data = [pscustomobject]@{ Status = 'ok'; Rows = 2 }
$json = $data | ConvertTo-Json -Compress
$parsed = ConvertFrom-Json -InputObject $json

if ($parsed.Status -cne 'ok') { throw 'Wrong status' }
if ($parsed.Rows -ne 2) { throw 'Wrong count' }
~~~

**Expected:** passes. This checks semantic structure without proving UTF-8/BOM encoding until bytes are written and checked.

### 35.14. Experiment N — CSV Field Types After Parsing

~~~powershell
$rows = @('Name,Count','a,2') | ConvertFrom-Csv
$rows[0].Count.GetType().Name
~~~

**Answer:** parsed CSV properties are strings here. Tests checking only displayed `'2'` miss type mismatches if consumers require integers.

### 35.15. Experiment O — PowerShell Numeric Native Status

~~~powershell
# Windows-only:
& cmd.exe /d /c exit /b 7
$rc = $LASTEXITCODE
if ($rc -ne 7) { throw 'Unexpected code' }
~~~

**Expected:** code `7`. Distinguish `$LASTEXITCODE` from `$?` and PowerShell `ErrorRecord`s.

### 35.16. Experiment P — CMD `ERRORLEVEL` Is Not Equality

~~~bat
@echo off
setlocal
cmd.exe /d /c exit /b 9
if errorlevel 7 echo Code is at least 7
endlocal
~~~

**Answer:** condition matches because `9 >= 7`, not `9 == 7`. Capture and compare explicitly within CMD's expansion rules when exact codes matter.

### 35.17. Experiment Q — Confirming Scripts Cannot Mutate Caller Environment

A Bash function mutates `PATH` inside a subshell, while the parent prints `PATH` before and after.

**Guided answer:** child processes/subshells cannot alter parent `PATH` through standard inheritance. However, if production **sources** the script directly into the caller, test within caller scope rather than substituting a subprocess test.

### 35.18. Experiment R — Negative Test with Missing Input

**Task:** Run Section 26's demo script with `missing.txt` and a fresh output path. Assert exit `2`, empty stdout, `Invalid input` on stderr, and zero new report files.

**Answer:** proper negative tests verify **what did not happen**. Getting exit `2` while still creating a report file is a test failure.

### 35.19. Experiment S — Evaluating Snapshot Diffs

A golden diff flags 500 changed timestamps alongside `count` shifting from `2` to `3`. The team suggests updating the whole snapshot.

**Answer:** never blindly overwrite. Pin clocks or normalize contracted timestamps, then verify `count` against a business oracle because `2 -> 3` could be a real bug.

### 35.20. Experiment T — Simulating Retry Idempotency

A mock endpoint receives two requests sharing one operation ID after dropping the first response.

**Answer:** transport request count may be `2`, yet logical commit count must stay `1` under idempotency. Assert remote state and error handling, not just client stdout.

### 35.21. Experiment U — Concurrent Tests Writing One Temp File

**Scenario:** Tests 1 and 2 both write `/tmp/output.txt`; each passes alone yet parallel runs fail intermittently.

**Answer:** assign unique per-run directories/IDs with scoped cleanup. When shared state itself is contracted, test concurrency with explicit locks or atomic operations rather than random `sleep`s.

### 35.22. Experiment V — Designing a Three-Dimensional Test Plan

**Task:** `report-tool --input fixture.csv --output report.json` must process two records, leave input intact, and make zero network calls.

**Guided plan:**

- Stdout: exact JSON schema or empty per contract.
- Stderr: empty on success, stable error category on failure.
- Exit: `0` on success, distinct codes for missing/invalid inputs.
- Artifact: 2 records with exact contracted bytes/encoding.
- Forbidden side effects: input bytes untouched, no stray files or network calls.
- Repeats: matches idempotency/overwrite contract.
- Runtime: pinned shell/tool versions, CWD, `PATH`, and fixtures.

If any key assertion fails, the suite **must fail even if stdout says `OK`**.

## 36. Twenty Self-Check Questions with Answers

### Question 1. Why is exit `0` insufficient proof that a test passed?

**Answer:** exit `0` only reflects the process's reported status. A script can exit `0` while printing wrong JSON, reading stale artifacts, writing the wrong path, corrupting input, or leaking background processes. Tests must verify contracted outputs and side effects, not numbers alone.

### Question 2. Are stdout and stderr string variables?

**Answer:** at the process level they are **byte streams**. Shells, terminals, and PowerShell decode/encode text by their own rules. When exact bytes matter, avoid shell command substitution or terminal display as oracles; capture byte-safely and compare bytes.

### Question 3. Does non-empty stderr always signify failure?

**Answer:** no. Many native binaries log progress or warnings to stderr while exiting `0`, whereas silent failures exit nonzero with empty stderr. Check the tool contract, exit code, and artifacts; stderr policy is its **own separate assertion**.

### Question 4. Why does command substitution fail for checking trailing newlines?

**Answer:** Bash command substitution strips trailing newlines, collapsing `hello` and `hello` + LF into identical strings. Redirect to private workspace files and compare with `cmp` or byte APIs.

### Question 5. When should you compare exact bytes instead of parsed JSON?

**Answer:** when encoding/BOM/EOL, signatures/hashes, binary framing, or exact formatting are contracted. When consumers only read JSON values and ignore key order, parsed schema assertions prevent noisy false failures. Pick the oracle fitting the contract.

### Question 6. Why shouldn't tests sort all output lines beforehand?

**Answer:** many outputs carry semantic ordering: rankings, priorities, time series, or ordered JSON arrays. Blind sorting masks ordering bugs. Normalize order only when the contract defines an unordered set/multiset.

### Question 7. Does nonzero `diff` always mean file contents differ?

**Answer:** no. GNU `diff` uses `0` for identical, `1` for different, and `>1` for errors. A missing expected file breaks the oracle itself, requiring a setup/infrastructure failure rather than misreporting a data mismatch.

### Question 8. Does a Bash pipeline returning `0` prove every stage succeeded?

**Answer:** no. Default pipeline status matches the last stage. Enable `pipefail` to catch upstream failures or capture `PIPESTATUS` per stage. Remember POSIX sh is not required to support `pipefail`.

### Question 9. Why capture `PIPESTATUS` immediately?

**Answer:** Bash updates `PIPESTATUS` after subsequent commands/pipelines. Logging with `echo` beforehand overwrites the pipeline's statuses. Copy the array immediately before printing.

### Question 10. Are `$LASTEXITCODE` and `$?` equivalent in PowerShell?

**Answer:** no. `$LASTEXITCODE` holds the last native executable's numeric exit code, whereas `$?` holds PowerShell Boolean statement status. Cmdlet `ErrorRecord`s and `-ErrorAction` operate separately. Capture `$LASTEXITCODE` right after native calls.

### Question 11. Why can `Write-Output Completed` trick CI into passing?

**Answer:** if the wrapper fails to convert a native failure into a process failure, CI sees exit `0` even though validation failed. Text logs don't set exit statuses. Assert the **wrapper's process exit code** and artifacts instead of grepping for `Completed`.

### Question 12. Does CMD `IF ERRORLEVEL 7` check equality with `7`?

**Answer:** no; `IF ERRORLEVEL 7` checks a threshold (`>= 7`). To match exact `7`, capture and compare within CMD's parsing and block-expansion rules. Watch for parse-time percent expansion inside parenthesized blocks.

### Question 13. If an artifact exists post-run, did the current run create it?

**Answer:** not necessarily—it may be stale from an earlier run. Use fresh workspaces, assert absence in `S_0`, and verify content/bytes/schemas post-run, adding run IDs or markers where helpful.

### Question 14. Why do output-only tests miss input corruption bugs?

**Answer:** a script can produce valid output while mutating input files in place. Read-only input contracts require comparing baseline input bytes/metadata, backed by read-only sandbox mounts or audits when zero writes are strict.

### Question 15. Should output from a freshly edited script automatically become the new golden file?

**Answer:** no. Buggy code creates buggy snapshots. Reviewers must check diffs against specs and fixtures, updating goldens only after deliberate review—never automatically to turn CI green.

### Question 16. Why can repeated identical runs legitimately vary in output?

**Answer:** timestamps, random IDs, PIDs, locales, directory traversal order, scheduling, or remote state can change. Fix clocks/seeds or use property/schema oracles unless ordering or timestamps themselves are contracted invariants.

### Question 17. What must idempotency tests verify?

**Answer:** **state transitions across multiple runs**: record counts, artifact identity/content, notification counts, zero duplicate effects, and second-run statuses. Identical stdout strings prove nothing if a database gained two rows.

### Question 18. Does a timeout always mean the remote operation did not run?

**Answer:** no. The server may have committed before the response dropped, making blind retries duplicate actions. Simulate commit-then-response-loss with idempotency keys, query remote state, and surface explicit uncertainty/reconciliation when unverified.

### Question 19. How should a test harness clean up?

**Answer:** remove only resources it created inside a verified workspace via `trap`/`finally`, paired with policies for forced kills. Capture business status beforehand and report cleanup errors cleanly—never run recursive deletes on untrusted paths or kill processes by shared names.

### Question 20. How do you know all three dimensions were adequately tested?

**Answer:** test specs verify (1) stdout/stderr via proper byte/text/schema oracles; (2) numeric exit codes, pipeline stages, wrappers, and launchers across outcomes; and (3) **allowed/forbidden side effects** covering artifacts, inputs, processes, environment, network, and cleanup—including negative cases, retries, stale states, and target CI environments. Failing any core assertion fails the suite.

## 37. Pre-CI Shell Test Review Checklist

### 37.1. Contracts and Expected Outcomes

- **Define the exact command under test**, interpreter/binary, arguments, and supported versions.
- **Include at least one positive case** with independently reviewed expected outputs.
- **Include negative cases** for missing inputs, invalid flags, permission denials, or dependency failures where applicable.
- **Separate process status from text output**; never treat printed `OK`/`Done` as success.
- **Document tool-specific special exit codes** and map them accurately.
- **Prevent cleanup/logging from masking exit codes**, especially in shell scripts.
- **When wrappers spawn children**, capture both child status and final wrapper exit status.
- **Never treat any arbitrary trailing runner line as overall business success.**

### 37.2. stdout, stderr, and Byte/Text Oracles

- **Capture stdout and stderr separately** unless merging is contracted.
- **Classify outputs as byte streams vs. structured text** before selecting an oracle.
- **For exact bytes**, verify BOM, EOL, trailing newline, and control bytes.
- **For JSON**, check schema, types, arrays, and key semantics.
- **For CSV**, check headers, delimiters, quoted fields, and encoding.
- **Avoid command substitution** when checking trailing newlines or NUL bytes.
- **Never use `Format-Table`, ANSI colors, or progress UI as machine protocols.**
- **Normalize only contract-permitted differences**; never sort every output blindly.
- **Do not apply `"non-empty stderr = failure"` universally** without reading tool contracts.
- **Never silently ignore every line mentioning warning/error.**
- **Keep raw binaries and secrets out of public logs.**

### 37.3. Bash/POSIX sh and Pipelines

- **Capture `$?` immediately** after the command under measurement.
- **Protect expected failures under `set -e`** using controlled constructs so the harness inspects them.
- **Never capture `$?` after `!` expecting the original exit code.**
- **Verify whether pipelines use `pipefail`** on the exact target interpreter.
- **Capture Bash `PIPESTATUS` immediately** after pipelines when per-stage status is required.
- **Do not assume POSIX sh includes Bash arrays or `pipefail`.**
- **Check more than stdout across multi-stage pipelines.**
- **Account for how command substitutions and subshells affect output, status, and state.**
- **Do not ignore `SIGPIPE` or timeouts when downstream stages exit early.**

### 37.4. PowerShell and CMD

- **Distinguish cmdlet errors, terminating exceptions, and native exit codes.**
- **Capture `$LASTEXITCODE` immediately** after native calls.
- **Never substitute `$?` for `$LASTEXITCODE`** when numeric codes matter.
- **Log whether PowerShell 5.1 or 7.x ran**, not just "terminal".
- **Verify version-specific native argument and error preferences** when relevant.
- **Apply `-ErrorAction Stop` properly** on critical cmdlet failures.
- **Keep `ErrorRecord`s out of JSON stdout streams.**
- **Do not assume default redirection encoding matches across PS 5.1 and PS 7.**
- **Remember CMD `IF ERRORLEVEL` is a threshold**, not equality.
- **Inspect CMD block percent vs. delayed expansion** when capturing codes.
- **Pin native tools, modules, `PATH`, and `PSModulePath`** in managed runners.

### 37.5. Filesystem, Artifacts, and Side Effects

- **Create fresh per-test/per-run workspaces** to prevent stale artifacts.
- **Record `S_0` and `S_1`** across contracted resources.
- **Verify artifacts exist at exact paths and types**, not bare filenames.
- **Verify artifact content, schema, encoding, and permissions** per consumer.
- **Verify read-only inputs retained identical bytes and metadata.**
- **Confirm zero stray files, subdirectories, or secret leaks.**
- **Never trust timestamps alone** to prove files stayed unchanged.
- **Define trust and path semantics** whenever symlinks/reparse points exist.
- **Forbid writes outside the assigned test workspace.**
- **Never treat hashes as provenance proof** without a trusted expected digest source.

### 37.6. Network, Processes, and Idempotency

- **Prefer mock endpoints and dummy credentials** for mutating calls.
- **Assert exact request counts and payload schemas**, not merely "called at least once".
- **Never embed real credentials in fixtures or logs.**
- **Never disable TLS/SSH certificate verification** just to pass tests.
- **Test remote commit followed by lost response** whenever retries exist.
- **Include idempotency keys/operation IDs** per contract to block duplicates.
- **Enforce explicit timeouts/deadlines** so runners never hang indefinitely.
- **Track child processes by owned PIDs/handles**, never killing by generic names.
- **Clean up on failure and timeout**, reporting cleanup failures distinctly.
- **Isolate concurrent tests via namespaced state** rather than `sleep` workarounds.
- **Never use production resources to test destructive operations.**

### 37.7. Golden Tests, Property Tests, and Regression

- **Review goldens independently** rather than generating baselines blindly from current code.
- **Never update snapshots solely to green CI.**
- **Version contracts and fixtures together** when schemas evolve.
- **Use property oracles or fixed clocks/seeds** for dynamic outputs.
- **Preserve ordering** whenever order carries meaning; never sort blindly.
- **Check no-duplicate and no-data-loss invariants** where applicable.
- **Preserve fixtures from past bugs** as regression tests.
- **Include negative controls on the test harness itself** to prove it fails when output/status breaks.
- **Reproduce on supported OSes, engines, and CI runners**, not just dev laptops.
- **Document untested limits** without overclaiming coverage.

### 37.8. Reporting and Resource Hygiene

- **Include expected vs. actual across all three dimensions** in failure reports.
- **Separate assertion, setup/infra, timeout, and cleanup failures.**
- **Provide sanitized stdout/stderr and artifact metadata** for reproduction.
- **Keep raw environments, private keys, tokens, and customer data out of CI logs.**
- **Collect evidence before cleanup**, then delete only test-owned resources.
- **Assign owners and clear purpose to every test**; never leave flaky tests ignored.
- **Pair every bug fix with a regression test** guarding that exact failure mode.
- **Plan rollbacks/canaries** when fixes touch schedulers, deploys, or services.

### 37.9. Oracle Selection Decision Tree

~~~mermaid
flowchart TD
    A["Does script emit output/data?"] --> B{"Consumer needs exact bytes?"}
    B -->|Yes| C["Compare bytes/BOM/EOL and exit code"]
    B -->|No| D{"Output has schema?"}
    D -->|Yes| E["Parse + validate schema/types/ordering"]
    D -->|No| F["Compare allowed text or properties"]
    C --> G{"Has side effects?"}
    E --> G
    F --> G
    G -->|No| H["Combine status/stdout/stderr assertions"]
    G -->|Yes| I["Snapshot S0/S1 + allow/deny state diff"]
    I --> J{"Retries/concurrency/timeouts?"}
    J -->|Yes| K["Idempotency, process lifecycle, and cleanup"]
    J -->|No| L["Artifact content/permissions/no mutation"]
    H --> M["Run positive + negative cases"]
    K --> M
    L --> M
    M --> N["CI version matrix + redacted reporting"]
~~~

This flowchart is a starting guide. **Stdout may be empty**, yet a batch job still needs deep external-state checks. Conversely, a pure stdin-to-stdout filter may need minimal filesystem checks.

### 37.10. Eight Final Questions Before Approving

1. **Exact command and interpreter?** Does the runner invoke the contracted file and version?
2. **Right stdout oracle?** Bytes, text, or structured schema—including strict BOM/EOL where needed?
3. **Proper stderr handling?** Permitted warnings/progress vs. tested error categories?
4. **Status captured safely?** Free from masking by pipelines, native wrappers, CMD blocks, or cleanup?
5. **State transitions checked?** Accurate `S_0 -> S_1` diffs with zero forbidden mutations?
6. **Re-runs and timeouts safe?** Zero duplicates, stale leftovers, orphan processes, or hidden uncertainty?
7. **Safe to repeat?** Isolated workspace, dummy data, least privilege, zero production side effects?
8. **Catches regressions?** Would forcing exit `7` or bad artifacts make the suite fail loudly?

**Until all eight are answered, `"All tests passed"` does not prove compliance with the operational contract.**

## 38. Glossary, References, and Conclusion

### 38.1. Terms to Distinguish Precisely

| Term | Meaning Here | Do Not Infer |
| --- | --- | --- |
| **Stdout** | Output stream for primary data per contract | Non-empty stdout proves success |
| **Stderr** | Stream for diagnostics/errors per tool | Any stderr implies failure |
| **Exit status** | Numeric process/command completion status | `0` guarantees valid artifacts |
| **ErrorRecord** | PowerShell cmdlet/runtime error object | Equivalent to native process exit code |
| **Oracle** | Criterion deciding test pass vs. fail | One oracle checks every property |
| **Golden file** | Human-reviewed reference output | Auto-updated snapshots are trustworthy |
| **Property test** | Invariant check across varied inputs | Replaces concrete example tests |
| **Metamorphic test** | Expected relation across input variations | Wrong relations create false confidence |
| **Side effect** | State altered or observed outside output | Side effects are inherently bad |
| **S0/S1** | Pre-run and post-run external state | Snapshots catch every mid-run event |
| **Idempotency** | Repeated runs cause zero extra contracted effects | Identical stdout proves idempotency |
| **Fixture** | Controlled test data and initial state | Production dumps are safe defaults |
| **Test harness** | Code that sets up, invokes, collects, and asserts | Harnesses themselves cannot have bugs |
| **Stale artifact** | File left behind from an earlier run | File presence proves this run created it |
| **Flaky test** | Inconsistent pass/fail under identical contract | Safe to ignore because it passes sometimes |
| **Byte equality** | Exact byte-for-byte match | Proves semantic correctness alone |
| **Cleanup** | Removing resources owned by the test | Deleting files outside test ownership |

### 38.2. Official Version-Specific References

1. [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html): pipeline semantics, exit statuses, and <code>pipefail</code>.
2. [GNU Bash Manual — Bash Variables](https://www.gnu.org/software/bash/manual/html_node/Bash-Variables.html): <code>PIPESTATUS</code> and related variables.
3. [GNU Bash Manual — Command Substitution](https://www.gnu.org/software/bash/manual/html_node/Command-Substitution.html): trailing newline stripping and parser boundaries.
4. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): shell commands, redirection, and exit semantics.
5. [GNU Coreutils — cmp](https://www.gnu.org/software/diffutils/manual/html_node/Invoking-cmp.html): byte-level comparison.
6. [GNU Diffutils — diff](https://www.gnu.org/software/diffutils/manual/html_node/Invoking-diff.html): text diffing, exit codes, and options.
7. [Microsoft Learn — about_Redirection](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection): streams and redirection behavior.
8. [Microsoft Learn — about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables): <code>$?</code>, <code>$LASTEXITCODE</code>, and PowerShell variables.
9. [Microsoft Learn — about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables): <code>$ErrorActionPreference</code> and native error handling.
10. [Microsoft Learn — about_Character_Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding): encoding defaults and BOM behavior in PowerShell.
11. [Microsoft Learn — ConvertFrom-Json](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/convertfrom-json): JSON parsing differences by version.
12. [Microsoft Learn — about_Pwsh](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh): invoking PowerShell, script files, and CLI options.

**When consulting docs:** PowerShell branches (`5.1` vs. `7.x`) diverge noticeably on native arguments, redirection, and encodings—always match the exact CI version. GNU and BSD/macOS utilities also differ in flags; never mistake GNU extensions for universal POSIX behavior.

### 38.3. Limitations of Examples in This Lesson

- Sample scripts are **instructional guides**, not audited production test frameworks.
- Pre/post state snapshots do not automatically catch every transient write or race.
- Byte comparison does not replace schema validation.
- Identical byte output does not prove zero network calls or external state changes.
- Mock APIs do not prove identical production TLS, permissions, latency, or request behavior.
- A timeout alone cannot tell whether a remote commit succeeded.
- Passing Bash tests does not prove PowerShell or CMD shares identical quoting, encoding, or exit semantics.
- Every test capable of writing or deleting must enforce strict scope, least privilege, and policy rollback.

---

**Key takeaway:** Testing shell automation means verifying **three distinct yet connected dimensions**: **(1) stdout/stderr against exact byte, text, or schema contracts; (2) exit status and error handling across commands, pipeline stages, wrappers, and launchers; and (3) side effects across files, permissions, processes, environments, and external systems**. Printing <code>OK</code>, exiting `0`, or finding a file on disk are each **insufficient** on their own. Provision safe fixtures and isolated workspaces, capture statuses immediately, keep streams separated, verify artifacts from **the current run**, compare pre/post state, exercise negative and retry cases, and clean up strictly test-owned resources. In Bash, understand <code>pipefail</code> and <code>PIPESTATUS</code>; in PowerShell, distinguish <code>$LASTEXITCODE</code>, <code>$?</code>, and `ErrorRecord`s; in CMD, understand <code>ERRORLEVEL</code> and expansion timing. Combined with versioned CI matrices and regression tests, scripts earn evidence that they **succeed accurately, fail cleanly, and cause zero unintended side effects**.

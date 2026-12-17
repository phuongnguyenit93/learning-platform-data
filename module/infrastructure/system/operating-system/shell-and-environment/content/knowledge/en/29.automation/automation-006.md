# Designing Machine-Readable Output and Meaningful Exit Codes

A command run from a terminal may look perfectly clear to a human: it prints "Processed 12 items" and exits. Yet when that command is invoked by a Bash script, PowerShell, a CI pipeline, or a monitoring service, the system needs to know **what data 12 represents, whether the result is complete, whether the command succeeded or failed, and what to do next**. A human-friendly message does not answer those questions by itself.

The lesson **"Designing Machine-Readable Output and Meaningful Exit Codes"** belongs to the **Automation** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module focuses on the shell, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripting, and processes, while distinguishing Bash from PowerShell for safe, testable automation. This lesson guides you in designing **command-line program output interfaces** so other applications can consume them reliably.

**After studying this lesson, you will be able to:**

- Distinguish the three channels: **stdout (data), stderr (diagnostics), and exit status (completion state)**.
- Choose JSON, JSON Lines/NDJSON, CSV/TSV, or plain text according to consumer characteristics.
- Design schemas, data types, encoding, field names, versioning, and compatibility guarantees.
- Return exit code 0 and nonzero values **per business contract**, rather than relying on the word "Success" in output.
- Distinguish **no valid matches**, **empty results**, **errors**, **warnings**, and **partial data**.
- Keep stdout clean of logs/progress/ANSI colors, and keep stderr clean of leaked tokens or sensitive info.
- Handle pipelines, redirection, streaming, broken pipes, timeouts, and signals without falsely reporting success.
- Write a complete Python program emitting JSON/JSONL, self-test it with `subprocess`, and invoke it safely from Bash/PowerShell/CMD.
- Write contract tests covering payloads, error codes, schemas, and output integrity.
- Design CI/automation rules that are debuggable and cleanly version-evolvable.

## 1. Why Does Machine Output Differ From Human Output?

A human can read:

~~~text
Checking...
Found 3 items.
Processing complete!
~~~

Yet another program cannot reliably tell:

- Which line contains the primary data?
- Is "3" a count or part of prose?
- Did the command return all items or just print a summary message?
- On error, if the wording is localized to another language, how will the parser cope?
- If console formatting adds colors, progress bars, or timestamps, will the parser break?

A machine-readable interface should have a **published, tested contract**, rather than forcing consumers to rely on exact wording of console messages.

### 1.1. One Command Can Have Two Kinds of Consumers

| Consumer | Information Needed | Appropriate Design |
| --- | --- | --- |
| Human | Summaries, explanations, progress | `--human` or friendly diagnostics |
| Scripts, CI, API gateways | Fixed schema, status, structured data | `--format json` / `--format jsonl`, exit contract |
| Stream filtering tools | One record per line | JSON Lines or TSV per contract |
| Monitoring systems | Status, counts, durations | Structured events/metrics and exit status |
| Post-processors | Complete data, easy to validate | JSON document with schema and version |

A single CLI is not forced to support every format. A small tool may need only one stable standard format, provided **it clearly documents what it emits**.

### 1.2. "Machine-Readable" Does Not Mean "Numbers Only"

For example, JSON can represent UTF-8 strings, booleans, numbers, arrays, and objects. What matters is that the consumer knows the **schema** and the parser supports the encoding—not that the program prints only ASCII.

### 1.3. A Program Can Still Remain Human-Friendly

A helpful CLI can select output formats via flags, for instance:

~~~text
mytool scan --format json
mytool scan --format jsonl
mytool scan --format human
~~~

This is an **illustrative interface we designed**, not syntax supported by every tool. In scripts, always select the format explicitly rather than relying on whether stdout is attached to a TTY.

## 2. Three Independent Channels: stdout, stderr, and Exit Status

~~~text
                  process / CLI
                       |
           +-----------+------------+
           |           |            |
           v           v            v
        stdout       stderr      exit status
        (fd 1)       (fd 2)      (on process
         data      diagnostics    exit)
           |           |            |
           +--> parser |            +--> control flow
                       +--> logs / operator
~~~

On POSIX and many shell environments, stdout is file descriptor 1 and stderr is descriptor 2. On Windows, standard output/error handles carry corresponding roles, though not every Windows API maps directly to POSIX FDs.

### 2.1. Practical Rules

- **stdout:** valid data stream matching the format requested by the consumer.
- **stderr:** diagnostic messages, warnings, and progress where appropriate, with sensitive info redacted.
- **exit status:** concise answer regarding *the outcome of the entire operation* per the program's contract.

If a tool returns JSON, stdout must contain **valid JSON and only JSON**. A `Loading...` line inserted before JSON will break the parser.

### 2.2. stderr Is Not a "Failure Bit"

A command can write warnings to stderr and exit 0 when the data remains valid. Conversely, a command can exit 4 with empty stderr because the error was reported elsewhere. **Never infer success/failure merely from whether stderr is empty.**

### 2.3. stdout Is Not a Completion Signal

A process can print `{"status":"ok"}` and then be killed before committing an output file. The caller must observe **process termination** and, when business logic requires it, **output post-conditions**. Seeing payload text alone does not prove the operation completed.

### 2.4. Observe the Exact Target Process

If a wrapper calls a child, the exit code CI observes may be **the wrapper's code**, not the child's. The wrapper must explicitly propagate or map errors; if the wrapper always exits 0, status information is lost.

## 3. Minimum Contract Before Writing Code

Before picking `print`/`Write-Output` calls, lock down a contract:

| Component | Decision Question |
| --- | --- |
| Command/flags | Which commands? Which `--format` values? |
| stdout format | Single JSON document or one record per line? |
| Schema | Required fields, types, meanings, units |
| Empty result | `[]`, object with count 0, or zero lines? |
| Error behavior | Empty stdout, partial data, or error envelope? |
| stderr | Human messages, diagnostic codes, progress allowed? |
| Exit status | When 0? Are nonzero codes categorized? |
| Versioning | How are new fields or type changes handled? |
| Encoding | UTF-8, LF, BOM, or OS locale assumptions? |
| Resource limits | Size caps, timeouts, max records |
| Security | Any secrets/PII? When is logging permitted? |
| Completion | What proves the payload is complete? |

### 3.1. An Explicit Demo Contract

This lesson uses a hypothetical program `record-report`:

~~~text
Input: --count N, --format json|jsonl, --verbose, --simulate-error
N: integer from 0 to 10
Success: code 0, emits data matching schema
Invalid invocation/config: code 2, empty stdout, error on stderr
Simulated operation failure: code 4, empty stdout, error on stderr
Diagnostic verbosity: stderr, without altering stdout schema
~~~

These codes are **defined by us for this demo**, not universal conventions for all applications. The hands-on section implements this contract and tests it.

### 3.2. Document Consumer Expectations

A consumer following the contract above should:

1. Launch the tool with an explicit format flag.
2. Wait for process exit with a timeout.
3. Check the exit status.
4. Parse stdout as JSON/JSONL only when contract rules permit.
5. Validate schema, data types, and counts.
6. Use stderr for troubleshooting, never treating stderr as data.
7. Never commit incomplete results.

Processing order can change for large streams, yet **the condition for declaring success** must stay fixed.

## 4. JSON Documents: Ideal for Bounded Results

Example of a complete JSON payload:

~~~json
{
  "schema_version": 1,
  "status": "ok",
  "count": 2,
  "items": [
    {"id": 1, "label": "item-1"},
    {"id": 2, "label": "item-2"}
  ]
}
~~~

Advantages:

- Represents nested data, arrays, strings, numbers, booleans, and null.
- Standard parsers exist in Python, JavaScript, PowerShell, and many other languages.
- Supports validating types, required fields, and semantic invariants.
- A document is considered complete only after parsing succeeds and the process exits cleanly.

### 4.1. JSON Must Be Real JSON, Not "Almost JSON"

~~~text
{count: 2}           # invalid JSON: unquoted key
{'count': 2}         # single quotes invalid
{"count": 2,}        # trailing comma invalid
{"count": NaN}       # NaN invalid in standard JSON
~~~

These are **invalid examples**. Never hand-build JSON via string interpolation with unescaped data. Use a standard serializer configured to emit valid JSON, disallowing non-standard NaN/Infinity.

### 4.2. JSON Strings and Unicode

The string `"tiếng Việt"` is valid JSON; it can be emitted directly in UTF-8 or escaped as `\u...`. Consumers must apply matching encoding/decoding conventions, especially when output passes through Windows consoles or files.

### 4.3. JSON Numbers and Cross-Language Precision

Some JavaScript consumers represent numbers as IEEE-754 doubles, so integers beyond `2^53-1` lose precision as regular Numbers. For very large IDs, consider **schema-defined strings** rather than JSON numbers that force consumers to guess.

### 4.4. Do Not Break Schema Just to Make Labels Prettier for Humans

If `count` means "number of records", do not rename it to `total_items` without versioning/migration. A minor wording tweak in a console UI becomes a **breaking API contract change** for automated consumers.

## 5. JSON Lines (NDJSON): Many Records, One JSON Value per Line

JSON Lines/NDJSON shines when record counts are large or streaming immediately is preferable to buffering an entire array:

~~~jsonl
{"schema_version":1,"type":"item","id":1,"label":"item-1"}
{"schema_version":1,"type":"item","id":2,"label":"item-2"}
{"schema_version":1,"type":"summary","count":2}
~~~

Each line above is **one JSON value**; consumers read along line boundaries. JSON Lines and NDJSON share similar conventions while exact strictness depends on the contract; document your tool's rules explicitly.

### 5.1. One Physical Line Must Contain One Complete Record

If a field contains a newline, the serializer must escape it as `\n` **inside the JSON string**, never emitting a literal physical newline. This preserves the one-line-equals-one-record invariant.

### 5.2. Empty Results Still Need Definition

In the demo:

~~~json
{"schema_version":1,"type":"summary","count":0}
~~~

There are zero items, yet a **summary record** confirms the stream ended cleanly. Another tool might emit zero lines for "none found", so consumers must know the rule upfront.

### 5.3. Provide a Way to Confirm Stream Completion

If a process streams two items and is killed, the consumer has already seen some items even though the job is incomplete. The demo uses a **final summary record** plus **exit code 0**; consumers commit only after seeing all expected records and the summary. The summary alone does not validate output if the process still fails—both conditions are needed.

### 5.4. Do Not Concatenate JSON Documents Arbitrarily

~~~text
{"id":1}{"id":2}
~~~

This is neither a single valid JSON document nor two NDJSON lines. Once choosing JSONL, every record must end with the proper delimiter, including the final record.

## 6. CSV/TSV: Tabular Data Requires a Real Parser

When results are flat rows/columns, CSV or TSV can be handier than JSON:

~~~csv
id,name,count
1,"Alice, A.",4
2,"Dòng ""đặc biệt""",0
~~~

In CSV, commas, quotes, and newlines can live **inside a cell**; you cannot parse generally using `line.split(',')`. Use a standard CSV library and specify delimiter, quoting, encoding, header, column types, and null/empty representation.

### 6.1. Data Types and Leading Zeros

CSV transmits text; when a consumer silently converts `00124` into integer `124`, it can corrupt an ID. Specify which fields must stay strings, which are numbers, and how booleans and timestamps are encoded. Column order is also part of the contract.

### 6.2. A Header Does Not Prove the File Is Complete

A process can print the CSV header and crash on row two. Partial CSV may still parse cleanly without meaning the batch succeeded. Consumers need exit status, expected counts, or completion markers.

### 6.3. Formula Injection When Opened in Spreadsheets

A cell from untrusted input starting with `=`, `+`, `-`, or `@` may be evaluated as a formula by spreadsheet apps depending on version/settings. **Syntactically valid CSV is not automatically safe in spreadsheets**; if targeting spreadsheets, establish a mitigation policy and test with target consumers.

### 6.4. Choosing the Right Format

| Need | Typical Choice |
| --- | --- |
| Nested objects, booleans/nulls/lists | JSON |
| Streaming millions of records | JSONL/NDJSON |
| Flat data for spreadsheets | CSV/TSV with explicit schema |
| Single scalar value, simple script | Plain text with published grammar |

## 7. Plain Text Still Needs a Contract

An output of `42` works if the contract states: "stdout contains one base-10 integer, trailing newline, no extra lines". If tomorrow it changes to `42 items`, a script running `int(output)` breaks.

### 7.1. `key=value` Does Not Automatically Make a Standard Format

~~~text
count=42
status=ok
~~~

You must specify `=` inside values, newlines, whitespace, duplicate keys, and encoding. Otherwise every consumer writes a different ad-hoc parser. For multiple fields, JSON/CSV with standard parsers is usually easier to maintain.

### 7.2. Colors and Progress Must Never Intrude on Machine-Readable stdout

ANSI escapes, spinners, or progress bars break JSON parsers. When a tool supports `--format json`, keep stdout strictly payload-only. Diagnostics belong on stderr with `--quiet`/`--no-color` per contract.

### 7.3. TTY Detection Does Not Replace Explicit Format Selection

A tool may auto-select human formatting when stdout is a TTY. Scripts should pass `--format json` or an equivalent flag explicitly rather than relying on terminal/pipe detection, which can vary across local, CI, and service runners.

## 8. Schema: Structure, Types, and Invariants

Consider this JSON:

~~~json
{
  "schema_version": 1,
  "status": "ok",
  "count": 2,
  "items": [
    {"id": 1, "label": "item-1"},
    {"id": 2, "label": "item-2"}
  ]
}
~~~

| Key | Type | Required | Meaning |
| --- | --- | --- | --- |
| `schema_version` | integer | Yes | Schema version |
| `status` | string enum | Yes | In success payloads, `ok` |
| `count` | integer ≥ 0 | Yes | Number of records |
| `items` | array | Yes | Record list |
| `items[].id` | integer ≥ 1 | Yes | Demo record ID |
| `items[].label` | string | Yes | Demo label |

Invariant: `count == len(items)` and IDs in the example are `1,2,...,count`. **Valid JSON syntax alone is insufficient** if `count` contradicts the data.

### 8.1. Missing, Null, Empty, and Zero Differ

`{"count":0,"items":[]}` is a **valid** empty result; `{"count":null,"items":null}` or an object missing keys represents a different schema. Specify optional/nullable semantics explicitly rather than guessing from truthiness.

### 8.2. Do Not Emit Strings Instead of Booleans or Numbers

`{"enabled":false}` and `{"enabled":"false"}` have different types. Durations should include units in the key (e.g., `duration_ms`); timestamps should include explicit timezone info such as ISO 8601 with `Z`/offset.

### 8.3. Ordering and Precision

Consumers should not rely on key order inside JSON objects, whereas **element order inside arrays** may carry meaning. Integers exceeding `2^53-1` can lose precision as JavaScript Numbers; consider emitting strings for large cross-language integer IDs.

## 9. Exit Codes: Outcome Signal, Not a Payload Replacement

Common convention is **0 for success**, nonzero for conditions requiring handling. Yet there is no universal code table forced on all programs: `grep` returns 1 on no match; `diff` returns 1 when two files differ; tools like `robocopy` have custom bitmask codes. Read each tool's contract before interpreting its codes.

### 9.1. Demo Exit Code Contract

| Code | Meaning | stdout | stderr |
| --- | --- | --- | --- |
| 0 | Operation completed per contract | Valid JSON/JSONL | Optional diagnostics if verbose |
| 2 | Invalid CLI usage/value | Empty | Usage/error |
| 4 | Simulated operation failure | Empty | Diagnostic |
| Other | Other launch/runtime/wrapper error | Must not be assumed | Rely on trustworthy diagnostics |

Codes `2` and `4` are **this demo program's convention**, not a law for every CLI.

### 9.2. Empty Data Can Still Be Success

Listing an empty collection can return `0` with `[]` or `count=0`. Yet "required record not found" in another workflow might be an error. Define this by business semantics rather than gut feel.

### 9.3. Keep Error Codes Few and Clear

If you pick `2=usage`, `3=missing resource`, `4=processing failed`, document trigger conditions, retryability, severity, and caller handling. Avoid inventing dozens of codes with no practical distinction.

### 9.4. Never Return 0 to Mask Errors

A wrapper printing `Failed` and exiting `0` tricks the scheduler into marking the job successful. **Propagate child codes or map them** to workflow codes—never default to 0 just because the script reached the final line.

## 10. OS and Shell Exit Status Characteristics

### 10.1. POSIX and 0–255 Codes

In common Unix-like shells, exit statuses are normally represented in 0–255, with out-of-range values wrapped/truncated. For portable CLIs, keep codes small and avoid ranges easily confused with signals/launchers.

### 10.2. Signal Termination Differs From Explicit Exit

Bash can represent signal termination with codes ≥128 tied to signal numbers; Python `subprocess.returncode` on POSIX can be negative. These are **two ways of representing signal termination**, not two different `exit` calls made by the child.

### 10.3. Windows Uses 32-Bit Exit Codes

Windows processes have 32-bit exit codes; CMD/PowerShell or language wrappers may display signed/unsigned forms differently. Never apply Unix shells' modulo-256 assumptions to all Windows applications.

### 10.4. `sysexits` Is Not a Mandatory Standard

Some environments reference `sysexits.h`, yet many tools ignore it. If a project adopts that table, document the dependency; otherwise, publish your own table.

### 10.5. Launch Failures May Have No Child Exit Code

Missing executables or OS process-creation denials are **launcher failures**, surfacing via exceptions or shell/wrapper-generated codes. Do not mistake them for exit codes returned by a running child.

## 11. Errors, Warnings, and Data: Which Channel Belongs Where?

Do not dump everything to stdout simply because `print` is convenient.

| Information | Recommended Channel | Condition |
| --- | --- | --- |
| Result JSON | stdout | Matches chosen schema |
| Progress "10/100" | stderr or telemetry channel | Never pollutes stdout |
| Recoverable warning | stderr | Can still exit 0 if contract allows |
| CLI validation error | stderr | Nonzero, emit no success payload |
| Internal stack trace | Protected stderr/logs | No secret leaks; redact/omit in prod |
| Large binary data | stdout bytes or files | Never mix text; use clear protocol |
| Empty business result | stdout per schema | Code 0 or nonzero per contract |

### 11.1. Channel Separation Is Not Automatic in Every Language

Python `print` defaults to stdout, while `print(..., file=sys.stderr)` writes to stderr. Bash `printf ... >&2` writes to stderr. PowerShell has separate output streams, and native executables are not handled identically to PowerShell cmdlets; inspect the exact layer.

### 11.2. Warnings Still Need Clear Codes/Types

A "cache stale" warning may be acceptable if data stays valid; "checksum mismatch" might be fatal. If a warning impacts trustworthiness, do not simply print one line and exit 0 without reflecting that condition in a payload field or exit code.

### 11.3. Diagnostics Are Not a Default Machine-Readable Schema

Never write automation regex-matching `"Error: file missing"` when messages can be localized or reworded. Use exit codes/documented error envelopes; if machine-readable errors are needed, define a dedicated error schema or structured JSON error response.

## 12. Atomicity: Is the Result Complete Yet?

**Atomic output** in contract terms means the consumer accepts/commits results only after completion conditions hold. It does not imply every command provides atomic file writes or distributed transactions.

~~~text
Producer                             Consumer
   |                                     |
   |----> stdout bytes ----------------> | buffer/parse
   |                                     | validate schema
   |----> process exit status ---------> |
   |                                     | check success
   |                                     v
   |                                  commit/use result
~~~

### 12.1. For Small JSON Documents

You can build the entire payload in memory, serialize completely, write to stdout, and exit 0. If interrupted mid-write, stdout becomes a **truncated JSON document**, which the parser rejects.

### 12.2. For JSONL Streaming

Consumers can process items incrementally yet should **avoid irreversible commits** until receiving the final summary + status 0, unless the protocol provides idempotency/recovery. Define the sentinel record and how counts or checksums are validated.

### 12.3. For Important Output Files

A common pattern: write a temporary file **on the same filesystem and appropriate directory**, flush/close, validate, and rename/replace per OS capabilities. **Rename/replace atomicity and durability** depend on OS/filesystem/APIs; never assume network paths or cross-volume renames are atomic/durable. Sync or use transactions if strict durability is required.

### 12.4. Consumers Must Not "Commit" Upon Seeing the First Line

If a process prints:

~~~jsonl
{"type":"item","id":1}
{"type":"item","id":2}
~~~

and gets killed, each emitted record is valid JSON, yet **the result stream is incomplete** under a summary-based contract. Consumers must detect the missing summary and nonzero status.

### 12.5. Success Must Encompass Business Post-Conditions

Code 0 for an export command should mean all requested data/objects were exported completely per definition. If an output file was created yet checksums fail, the tool must return an error rather than claiming "success" merely because writes executed.

## 13. Flushing, Buffering, Backpressure, and Broken Pipes

### 13.1. Buffering Improves Throughput Yet Affects Latency

stdout attached to a terminal, pipe, or file uses different buffering modes depending on runtime. Programs emitting JSONL over time may need to flush per batch/record when consumers require timely updates. Over-flushing increases overhead.

### 13.2. Pipes Have Finite Capacity

If a child writes stdout faster than the consumer reads, the producer can **block** (backpressure). This is normal stream behavior, not necessarily a bug. An unthrottled producer can consume excessive memory if a library buffers unboundedly.

### 13.3. Consumer Closes the Pipe Early

Example:

~~~bash
# Pipe consumer reads only one line:
producer | head -n 1
~~~

When `head` closes its read end after one line, the producer may receive SIGPIPE or a write error like `BrokenPipeError`. That may be intentional consumer behavior. **Never treat the pipeline as wholly successful just because `head` returned 0**; know which components must finish.

### 13.4. Do Not Print Tracebacks to stdout on Broken Pipes

If writing to stdout fails, the tool must not emit a bogus "success" JSON. Wrappers may handle Broken Pipe per policy, yet must never mask a failed business operation or record false status without understanding why.

### 13.5. Bound and Test Large Outputs

A single giant JSON document can exhaust RAM on both producer and consumer; JSONL enables streaming yet needs count/size caps, event IDs, and summaries. When a child produces unbounded output, supervisors need timeouts/quotas and clean termination.

## 14. Pipes and Exit Codes: Where Bash Easily Drops Errors

Bash pipeline:

~~~bash
producer | consumer
~~~

Under default settings, pipeline status reflects the **last** command, not automatically "all commands succeeded". If the producer fails while the consumer exits 0, automation can falsely mark success.

### 14.1. Enable `pipefail` Deliberately

~~~bash
#!/usr/bin/env bash
set -o pipefail

# When real tools exist in the project:
# producer --format json | consumer
# rc=$?
~~~

With `pipefail` in Bash, the pipeline returns the status of the **rightmost nonzero command** (if any), else 0. Never assume this exists in POSIX `sh` or every shell.

### 14.2. When Per-Process Codes Are Needed

~~~bash
# Example commands that only print text / alter no data:
bash -c 'exit 7' | cat >/dev/null
statuses=("${PIPESTATUS[@]}")

printf 'producer=%s consumer=%s\n' "${statuses[0]}" "${statuses[1]}"
~~~

`PIPESTATUS` is a Bash array holding exit statuses of the most recent pipeline's components. **Capture it immediately after the pipeline**, before another command overwrites it. Here code 7 comes intentionally from the demo producer; consumer `cat` returns 0.

### 14.3. `set -e` Is Not an Automatic Error Classifier

`set -e` has exceptions/subtleties inside `if`, `&&`, `||`, pipelines, and functions. Never treat it as a replacement for contract-driven return-code checking. For critical workflows, inspect and propagate statuses explicitly.

### 14.4. `grep` or `diff` Returning 1 Is Not Tool Failure

`grep` with no match normally returns 1; `diff` detecting differences returns 1. Under `pipefail`, know whether "1" is a **normal business outcome** inside the pipeline so consumers/wrappers do not mishandle it.

## 15. Bash Redirection: Keeping Data Clean and Status Accurate

Example sending JSON to a file and errors to stderr/logs:

~~~bash
# Illustration only once tool and writable output directory exist:
# mytool --format json > ./result.json 2> ./diagnostics.log
# rc=$?
~~~

### 15.1. Redirection Does Not Validate JSON

`> result.json` creates/truncates the output file; the file may still end up empty or hold partial JSON if the process fails. Consumers must check exit code, parse, and validate before trusting the file.

### 15.2. One Progress Line on stdout Breaks JSON

~~~bash
# Do NOT do this in a JSON-emitting wrapper:
# echo "Starting..."
# mytool --format json
~~~

Send diagnostics to stderr instead:

~~~bash
# Illustration only:
# printf '%s\n' 'Starting...' >&2
# mytool --format json
~~~

### 15.3. Avoid Losing Main Command Status While Logging

~~~bash
# Sketch:
# mytool --format json >result.json
# rc=$?
# printf 'mytool exit=%s\n' "$rc" >&2
# exit "$rc"
~~~

`rc=$?` must happen **immediately after the command** before `printf`/cleanup overwrites last status. Callers still need file validation rather than forwarding exit codes alone.

### 15.4. Avoid Mixing Wrapper stdout With Child stdout

If a wrapper itself prints `Running tool...` to stdout, the consumer receives non-JSON text. Rule: wrappers with machine-output contracts must **emit nothing extra to stdout**, unless constructing a new payload matching a published schema.

## 16. Complete Python Program: Contract-Driven JSON/JSONL and Exit Codes

Save the following script as `record_report.py` **inside your lab directory**. It generates synthetic records in memory only, prints to stdout, and if requested prints diagnostics to stderr. It **reads/deletes/modifies no files, makes no network calls, and elevates no privileges**.

~~~python
#!/usr/bin/env python3
"""Demo machine-readable CLI. Python 3.10+; no external packages."""

import argparse
import json
import re
import sys


SCHEMA_VERSION = 1


def count_value(text: str) -> int:
    # Only ASCII decimal digits, no leading zeros except "0".
    if re.fullmatch(r"(?:0|[1-9][0-9]*)", text) is None:
        raise argparse.ArgumentTypeError(
            "count must be an integer written in decimal"
        )

    value = int(text)
    if not 0 <= value <= 10:
        raise argparse.ArgumentTypeError(
            "count must be between 0 and 10"
        )
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="record-report",
        description="Output synthetic records as JSON or JSONL",
    )
    parser.add_argument(
        "--count",
        type=count_value,
        default=2,
        help="number of synthetic records, from 0 to 10",
    )
    parser.add_argument(
        "--format",
        choices=("json", "jsonl"),
        default="json",
        help="machine output format",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="write a diagnostic to stderr",
    )
    parser.add_argument(
        "--simulate-error",
        action="store_true",
        help="fail before emitting any data",
    )
    return parser


def write_json(value: dict) -> None:
    # Do not permit NaN/Infinity, which are not valid standard JSON.
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )
    print(encoded)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    # All expected errors happen BEFORE writing machine output.
    if args.simulate_error:
        print(
            "error: simulated processing failure",
            file=sys.stderr,
        )
        return 4

    items = [
        {"id": index, "label": f"item-{index}"}
        for index in range(1, args.count + 1)
    ]

    if args.verbose:
        print(
            f"info: generated {len(items)} synthetic records",
            file=sys.stderr,
        )

    if args.format == "json":
        write_json({
            "schema_version": SCHEMA_VERSION,
            "status": "ok",
            "count": len(items),
            "items": items,
        })
    else:
        for item in items:
            write_json({
                "schema_version": SCHEMA_VERSION,
                "type": "item",
                **item,
            })

        write_json({
            "schema_version": SCHEMA_VERSION,
            "type": "summary",
            "count": len(items),
        })

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
~~~

### 16.1. Why Doesn't the Program Hand-Concatenate JSON Text?

`json.dumps` handles escaping quotes, newlines, and Unicode. `allow_nan=False` avoids emitting non-standard NaN/Infinity. Output is built via objects and serialized, never assembled from raw input fragments.

### 16.2. Why Use an Argument Parser?

`argparse` validates flag names and formats of `--count` and `--format`. Invalid values cause usage/errors to go to **stderr** and exit with code 2 per standard `argparse` behavior. This distinguishes CLI misuse from simulated operational failures returning code 4.

### 16.3. Why Does the Simulated Error Happen Before Printing Records?

With `--simulate-error`, the program returns `4`, stderr receives a diagnostic, and stdout stays **empty**. This cleanly prevents consumers from seeing a "success" payload during deliberate failure tests.

### 16.4. Why Always Emit a Summary in JSONL?

With `--count 0`, JSONL format still emits a summary with count 0. With count >0, the summary follows all items. Consumers can validate order, IDs, and record count before publishing results.

### 16.5. Exception: `--help` Is a Human-Facing Interface

`argparse` provides `--help`: it prints help text to stdout and exits 0. That is **a separate control mode**, not a JSON/JSONL data call. Consumers must never pass `--help` and try to parse help text as JSON. If an app strictly requires "every exit-0 call emits JSON", design a stricter protocol for help/version; this demo uses standard UX.

### 16.6. Limitations of the Python Example

- Generates synthetic data only, with no real business transactions.
- Buffering, stdout encoding, closed pipes, and OS kills can still leave incomplete output; consumers must validate.
- Does not explicitly catch all unexpected runtime errors; unhandled errors may exit nonzero with tracebacks on stderr.
- Handles no secrets, input paths, network, or output files. Adding those requires validation, identity control, size caps, and cleanup.
- JSONL can be read as a stream, yet exit code 0 is known **only after process exit**; the summary alone does not replace exit status.

## 17. Contract Testing From a Parent Process

To objectively verify all three channels, save `test_record_report.py` alongside `record_report.py`. This script uses the current Python runtime to invoke the lab program and assert status, stdout, stderr, and schema.

~~~python
#!/usr/bin/env python3
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).with_name("record_report.py").resolve(
    strict=True
)


def run_tool(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=5,
    )


def test_json_success():
    result = run_tool("--format", "json", "--count", "2")
    assert result.returncode == 0
    assert result.stderr == ""
    obj = json.loads(result.stdout)
    assert obj["schema_version"] == 1
    assert obj["status"] == "ok"
    assert type(obj["count"]) is int
    assert obj["count"] == 2
    assert obj["items"] == [
        {"id": 1, "label": "item-1"},
        {"id": 2, "label": "item-2"},
    ]


def test_empty_result():
    result = run_tool("--count", "0")
    assert result.returncode == 0
    assert json.loads(result.stdout)["items"] == []


def test_jsonl():
    result = run_tool("--format", "jsonl", "--count", "2")
    assert result.returncode == 0
    records = [json.loads(x) for x in result.stdout.splitlines()]
    assert [x["type"] for x in records] == [
        "item", "item", "summary"
    ]
    assert [x["id"] for x in records[:-1]] == [1, 2]
    assert records[-1]["count"] == 2
    assert all(x["schema_version"] == 1 for x in records)


def test_jsonl_empty():
    result = run_tool("--format", "jsonl", "--count", "0")
    assert result.returncode == 0
    records = [json.loads(x) for x in result.stdout.splitlines()]
    assert records == [{
        "schema_version": 1,
        "type": "summary",
        "count": 0,
    }]


def test_expected_errors():
    failure = run_tool("--simulate-error")
    assert failure.returncode == 4
    assert failure.stdout == ""
    assert "simulated" in failure.stderr

    bad_input = run_tool("--count", "01")
    assert bad_input.returncode == 2
    assert bad_input.stdout == ""
    assert "count" in bad_input.stderr


def test_verbose_keeps_stdout_clean():
    result = run_tool("--verbose", "--count", "1")
    assert result.returncode == 0
    assert "generated" in result.stderr
    assert json.loads(result.stdout)["count"] == 1


if __name__ == "__main__":
    test_json_success()
    test_empty_result()
    test_jsonl()
    test_jsonl_empty()
    test_expected_errors()
    test_verbose_keeps_stdout_clean()
    print("All contract tests passed")
~~~

### 17.1. What Is Proven?

| Test | Verification |
| --- | --- |
| JSON success | Code 0, empty stderr, exact types/count/items |
| JSON empty | Code 0 and empty array |
| JSONL | Item records + final summary, matching count |
| JSONL count 0 | Summary present, no items |
| Simulated error | Code 4, empty stdout |
| Invalid input | Code 2, diagnostic on stderr |
| Verbose | Diagnostics strictly on stderr |

### 17.2. Why `check=False`?

Tests need to **observe** codes 2 and 4, so we do not set `check=True` which would raise before assertions run. In a production wrapper, `check=True` may fit when any nonzero must abort, yet contract tests must differentiate error categories.

### 17.3. Why Use `sys.executable` and `timeout`?

`sys.executable` points to the interpreter running the tests, avoiding PATH resolving a different Python. `timeout=5` prevents hung tests, though it does not guarantee exact wall-time bounds or automatically kill grandchildren if a child spawns more processes.

### 17.4. Not All Failure Modes Were Tested

The demo does not test SIGPIPE, SIGKILL, huge outputs, legacy console encodings, disk full, filesystem races, or retries. Those require dedicated integration/chaos tests per production needs.

## 18. Bash Wrapper: Publish Only Validated Payloads

In Bash, a wrapper can capture JSON, check the child exit code, and validate the structure before forwarding stdout to a consumer:

~~~bash
#!/usr/bin/env bash
set -u

# Child stderr continues to wrapper stderr.
payload=$(python3 ./record_report.py --format json --count 2)
rc=$?

if (( rc != 0 )); then
    printf 'error: producer returned %s\n' "$rc" >&2
    exit "$rc"
fi

if ! python3 -c '
import json
import sys

data = json.load(sys.stdin)
if not isinstance(data, dict):
    raise SystemExit(1)
items = data.get("items")
count = data.get("count")
if (
    data.get("schema_version") != 1
    or data.get("status") != "ok"
    or type(count) is not int
    or not isinstance(items, list)
    or count != len(items)
):
    raise SystemExit(1)
' <<< "$payload"; then
    printf '%s\n' 'error: invalid machine output' >&2
    exit 5
fi

printf '%s\n' "$payload"
exit 0
~~~

### 18.1. Capture Status Immediately After the Command

`rc=$?` must immediately follow command substitution, with no `echo` or other command inserted in between. If the child fails, the wrapper returns the matching code and withholds output.

### 18.2. Why Not `echo "Starting"` on stdout?

The wrapper has a JSON contract; adding progress to stdout breaks parsing. Diagnostics use `>&2`. Only after status and validation pass does the wrapper forward JSON to stdout.

### 18.3. Limitations of Command Substitution

`$(...)` holds text and strips trailing newlines; it is unsuitable for binary/NUL bytes. For small demo JSON documents it works; for large JSONL streams, use a streaming consumer with dedicated summary and final exit-code verification.

### 18.4. When Validation Fails After Exit Code 0

The wrapper chooses code `5` for invalid payloads, a **wrapper-defined** code. If the underlying tool returns 0 yet emits malformed output, the wrapper must not exit 0 simply because the child claimed success.

## 19. PowerShell: Success Stream, Error Stream, and Native Exit Codes

PowerShell has success, error, warning, verbose, debug, and information streams. When invoking native executables, stdout and stderr remain the target process's streams. Do not assume they behave identically to PowerShell cmdlet object streams.

| Mechanism | Role |
| --- | --- |
| `Write-Output` | Success output |
| `Write-Error` | Error stream; often a non-terminating error |
| `Write-Warning` | Warning stream |
| `Write-Verbose` | Verbose diagnostics |
| `$LASTEXITCODE` | Exit code of the most recent native program that updated it |
| `$?` | Boolean status of the latest PowerShell command/pipeline |

### 19.1. Reading JSON From a Native CLI

Place this in a **PowerShell script entry point**, avoiding careless `exit` calls inside library modules/functions:

~~~powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source

$raw = & $python .\record_report.py --format json --count 2
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    [Console]::Error.WriteLine("record-report failed: $rc")
    exit $rc
}

try {
    $text = $raw -join [Environment]::NewLine
    $data = $text | ConvertFrom-Json -ErrorAction Stop

    if ($data.schema_version -ne 1 -or $data.status -ne 'ok') {
        throw 'schema mismatch'
    }
    if ($data.count -ne @($data.items).Count) {
        throw 'count mismatch'
    }
}
catch {
    [Console]::Error.WriteLine('invalid machine output')
    exit 5
}

[Console]::Out.WriteLine($text)
exit 0
~~~

### 19.2. Capture `$LASTEXITCODE` Right After Native Commands

Another call can overwrite `$LASTEXITCODE`. `$?` is Boolean and does not store integer codes. Capture immediately after the exact child so you never forward another tool's status.

### 19.3. Error Stream Does Not Guarantee Nonzero Process Exit

`Write-Error` can emit a non-terminating error in a PowerShell script while execution continues. Entry points must convert fatal states into explicit `exit N` or managed terminating exceptions; never assume red terminal text means CI received nonzero.

### 19.4. `ConvertTo-Json` Requires Checking `-Depth` and Types

When emitting JSON from PowerShell objects, too small a `-Depth` truncates nested objects. Use a proper serializer, check array vs. scalar behavior, and test output with a parser/schema validator.

### 19.5. Never Merge stderr Into JSON

`2>&1` can mix diagnostics with stdout. When consumers expect JSON, avoid merging the two channels or redirecting errors into the payload; handle them separately.

## 20. CMD/Batch: Preserving `ERRORLEVEL`

A batch wrapper `run-report.bat` can forward the Python demo's result:

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Run in the lab folder when python and record_report.py exist.
python record_report.py --format json --count 2
set "report_rc=%ERRORLEVEL%"

if not "%report_rc%"=="0" (
    echo error: producer returned %report_rc% 1>&2
)

endlocal & exit /b %report_rc%
~~~

### 20.1. Wrapper Preserves Exit Code Yet Does Not Validate JSON

Batch forwards child stdout to the caller and returns the child's code. It **does not parse JSON**; if the child prints an invalid schema while exiting 0, the wrapper still returns 0. Use a dedicated consumer if pre-commit validation is required.

### 20.2. `IF ERRORLEVEL` Checks Thresholds

~~~bat
rem True when internal errorlevel >= 2:
if errorlevel 2 echo Code at least 2
~~~

`if errorlevel N` tests **>= N**, not equal to N. When classifying multiple codes, test thresholds in descending order or compare `%ERRORLEVEL%` explicitly.

### 20.3. Capture Status Before Running Other Commands

`set "report_rc=%ERRORLEVEL%"` should appear immediately after the child. `setlocal`, cleanup, or later commands can alter the observed code. `endlocal & exit /b %report_rc%` carries the saved value across the local scope boundary.

### 20.4. An Environment Variable Named `ERRORLEVEL` Can Shadow Dynamic Expansion

If someone manually defines an environment variable named `ERRORLEVEL`, `%ERRORLEVEL%` can expand to that static string instead of the dynamic exit code. Never use that name for ordinary data variables; distinguish the variable from internal exit state when diagnosing.

### 20.5. Use `CALL` When One Batch File Invokes Another

If a parent batch file must invoke a child batch file and resume on the next line, use `call child.bat`. Without `CALL`, control transfers permanently to the child batch. The outermost wrapper must return a meaningful exit code, never an unconditional 0.

## 21. Structured Pipelines Need Both Data and Status

~~~text
producer --format jsonl
        |
        v
validator / transformer
        |
        v
consumer / storage
~~~

Every component can fail. Never inspect only the final consumer's stdout and assume the entire pipeline succeeded.

### 21.1. Bash `pipefail`

~~~bash
#!/usr/bin/env bash
set -o pipefail

# When real tools exist:
# producer --format jsonl | consumer
# rc=$?
~~~

`pipefail` in Bash returns the status of the **rightmost failing command** or 0 if all succeeded. To inspect individual component codes, read Bash `PIPESTATUS` immediately after the pipeline; POSIX `sh` does not guarantee either mechanism.

### 21.2. PowerShell Pipelines Have Different Rules

PowerShell cmdlets pass objects, whereas native programs exchange bytes/text. A native-to-cmdlet pipeline does not automatically enforce Bash `pipefail`. When native status matters, invoke explicitly, capture `$LASTEXITCODE` on time, and validate payloads before passing them to later stages.

### 21.3. Consumer Closes Pipe Early

When a consumer like `head` closes the pipe, the producer may receive SIGPIPE/`BrokenPipeError`. Depending on the contract, this is either expected behavior or data loss. Never blindly generalize "SIGPIPE is always fatal" or "consumer exited 0 so everything succeeded".

### 21.4. Do Not Parse JSON Using `grep` String Matching

A `grep "count":` check cannot distinguish nested fields, formatting, or data types. Use a real JSON parser, validate fields, and verify the entire stream summary.

### 21.5. Console Decoration Breaks Protocols

ANSI colors, progress bars, timestamps, or `Started...` banners on stdout break parsers. When claiming machine-readability, output must adhere to the format regardless of terminal, TTY, or localization.

## 22. Schema Versioning and Compatibility

Machine-readable output is an **API**: renaming fields or changing types can break consumers even when humans still understand the text.

| Change | Impact |
| --- | --- |
| Adding an optional field | Compatible if consumers ignore unknown fields |
| Removing a required field | Breaking change |
| Changing `count` from integer to string | Breaking change |
| Changing `duration_seconds` to milliseconds while keeping name | Dangerous semantic bug |
| Changing enum `ok` to `success` | Can break consumers |
| Changing array to object | Breaks structure-dependent consumers |
| Adding a new event type in JSONL | Requires an unknown-type policy |
| Changing meaning of exit status 1 | Breaks wrapper control flow |

### 22.1. `schema_version` Does Not Replace Documentation

`schema_version: 1` helps consumers validate, yet you still must document required fields, types, units, enums, ranges, nullability, and record ordering.

### 22.2. Strict vs. Lenient Strategies

One consumer may ignore unknown fields while **failing** on missing required fields. Another using `additionalProperties=false` will reject new fields. Choose compatibility policies upfront rather than claiming "adding fields is always safe".

### 22.3. Schema Version Differs From Program Version

Tool version 2.1 may still emit stable schema 1. When making breaking schema changes, bump the schema version or let consumers request a version via an explicit flag, and test both real producers and consumers.

### 22.4. Never Localize Field Names

Diagnostics on stderr can be localized, yet published `schema_version`, `status`, and enum values must stay fixed. Likewise, JSON numbers must never gain localized thousands separators or comma decimal points.

## 23. Designing Machine-Readable Error Protocols

There are three common approaches; **pick one consistent contract**.

### 23.1. Nonzero + stderr, Empty stdout

~~~text
stdout: (empty)
stderr: error: invalid input
exit:   2
~~~

This is the demo's approach. Benefit: stdout contains only success payloads. Limitation: free-form stderr text may be insufficiently structured for fine-grained programmatic error classification.

### 23.2. JSON Error Envelope on stdout

~~~json
{
  "schema_version": 1,
  "status": "error",
  "error": {
    "code": "INVALID_INPUT",
    "retryable": false
  }
}
~~~

If chosen, consumers must be allowed to parse error payloads **even when the process exits nonzero**. Never silently switch from approach 23.1 to this one, as that is a breaking change.

### 23.3. Structured JSON Diagnostics on stderr

Some apps define JSON Lines on stderr for warnings/errors. Keep that schema stable and avoid mixing free-form tracebacks/progress lines when consumers parse stderr.

### 23.4. Never Let Status and Payload Contradict Each Other

If JSON says `"status":"ok"` while exit code is 4, consumers should default to **not committing success** unless partial semantics are explicitly documented. When maintaining both string error codes and exit codes, publish a mapping table and test consistency.

## 24. Retries, Idempotency, and Partial Data

**A nonzero exit does not prove all side effects were rolled back.**

~~~text
Step 1: wrote 2/3 records successfully
Step 2: failed writing third record
Step 3: process exited with code 4
~~~

If the caller retries the whole batch, the two committed records may be duplicated. Hence automation must distinguish **errors**, **committed state**, and **safe retry actions**.

### 24.1. Retries Need Their Own Policy

Transient network errors may be retried with backoff; invalid schemas generally fail identically on retry. When retrying, define timeouts, max attempts, idempotency keys, safe-to-retry conditions, and deadlines.

### 24.2. Exit Code 0 Does Not Automatically Prove Business Output

An export command may exit 0 while the file fails checksum, has the wrong record count, or is not yet durable on a remote server. Producers should verify before returning 0; critical consumers can independently validate post-conditions.

### 24.3. Timeouts Do Not Auto-Rollback

SIGKILL/OS termination can prevent cleanup/`finally`. Use staging, atomic commit, recovery/reconciliation, or transactional APIs suited to the business domain.

### 24.4. If Partial Results Are Allowed, State It Explicitly

If a tool supports partial results, the schema should expose `processed_count`, `failed_count`, `is_complete`/status, error lists, and exit code semantics. Never emit generic `status=ok` when consumers require complete results.

## 25. CI and Schedulers Must Receive Accurate Status

A workflow can turn green merely because **the final wrapper exits 0**, even though a critical child failed.

### 25.1. Anti-Pattern: Print Message and Exit 0 Unconditionally

~~~bash
#!/usr/bin/env bash
# Wrong example, do not use as a CI script.
python3 ./record_report.py --simulate-error
printf '%s\n' 'Job finished'
exit 0
~~~

### 25.2. Propagate Status Properly

~~~bash
#!/usr/bin/env bash

python3 ./record_report.py --format json --count 2
rc=$?

if (( rc != 0 )); then
    printf 'error: report failed, code=%s\n' "$rc" >&2
    exit "$rc"
fi

exit 0
~~~

This snippet forwards exit status yet **does not validate JSON**; when output is a critical artifact, add the validator step from sections 17–18.

### 25.3. Do Not Confuse Shells and Environments

Bash has `pipefail`, POSIX `sh` does not require it; PowerShell and CMD have their own status rules. CI runners may use a different shell than a developer's terminal. Specify shell/runtime explicitly and test on the deployment target.

### 25.4. Redirection Can Create a File Before the Tool Succeeds

~~~bash
# Illustration only:
# python3 record_report.py >report.json
~~~

The shell creates/truncates `report.json` before Python even runs. On failure, the file may sit empty or half-written. Check status, validate schema, and publish artifacts only after completion via staging/commit.

### 25.5. Exit Code Is Only One Part of the Success Contract

Beyond exit codes, CI can verify file existence, checksums, record counts, schemas, test results, deployment health, and remote state. Never use the word "SUCCESS" or green UI text as a success protocol.

## 26. Security of Machine-Readable Data

### 26.1. Valid JSON Can Still Leak Secrets

Payloads holding passwords, tokens, private paths, or customer data still parse flawlessly. Restrict fields by consumer and least privilege. JSON encoding is not security encryption.

### 26.2. stderr Can Also Be Retained Long-Term

CI/log aggregators store stderr and share it internally. Never print entire environments, authentication headers, private keys, raw request bodies, or stack traces containing secrets just to debug.

### 26.3. A Valid Serializer Is Not Enough When Output Crosses Contexts

JSON escaping differs from HTML escaping, shell quoting, SQL parameterization, and CSV-for-spreadsheet safety. When consumers pass values onward into another system, apply validation/escaping **for that target context**.

### 26.4. Resource Limits and Huge Outputs

A producer can emit unbounded output, filling disk/pipes or exhausting RAM. Enforce count/byte caps, timeouts, streaming/backpressure, and process-tree management; never capture unbounded output into RAM.

### 26.5. Output From External Programs Is Not Automatically Trusted

Even when schema parses cleanly, values can still be wrong, contain dangerous paths, or specify unreasonable counts. Consumers must validate ranges, file ownership, and authorization before mutating systems automatically.

### 26.6. Diagnostics Need Not Expose Internal Root Causes to Unprivileged Callers

You can return an error class and correlation ID instead of exposing internal paths/credentials/host topology to unprivileged consumers; log deeper details only in access-controlled stores per retention policy.

## 27. Diagnostic Workflow When Automation Misreads Output or Reports Wrong Status

When a pipeline appears to run yet the consumer fails to parse or CI marks status inaccurately, diagnose **the exact process and channel** rather than rewriting the whole command.

1. **Identify the real producer's executable, version, and shell**.
2. **Identify the requested format**: JSON, JSONL, CSV, or human text; never guess from file extension.
3. **Separate stdout and stderr** to see whether logs leaked into data.
4. **Capture exit status immediately on process exit**, before another command overwrites the status variable.
5. **Check whether a wrapper** dropped the error code or printed extra lines to stdout.
6. **Check command/argument boundaries**: did the program actually receive `--format json`?
7. **Check `schema_version`** before reading fields.
8. **Parse with a standard parser**, not regexes or manual splitting on complex formats.
9. **Validate data types**, required fields, enums, counts, and units.
10. **Distinguish empty success** (count 0) from missing payload/errors.
11. **Check for partial output**: truncated JSON, JSONL missing summary, or uncommitted temp files.
12. **Check pipeline status**, `pipefail`/`PIPESTATUS` if using Bash.
13. **Check PowerShell `$LASTEXITCODE`** right after native commands, without confusing it with `$?`.
14. **Check CMD `ERRORLEVEL`** and watch for block expansion or shadowing variables.
15. **Check locale/encoding**: UTF-8, CRLF, BOM, text-mode decoding vs. binary mode.
16. **Check ANSI escapes/progress/TTY detection** polluting stdout.
17. **Check pipes/backpressure**, early consumer exit, Broken Pipe, or output truncation.
18. **Check timeouts/signals/launch failures** vs. child-returned nonzero codes.
19. **Check resources and permissions**: disk full, permissions, working directory, env, executable path.
20. **Check secrets in logs/artifacts**, redaction, and access scopes.
21. **Compare tool contract against business contract**, especially "no match", partial results, and retries.
22. **Create a minimal reproduction test** using synthetic non-sensitive data.
23. **Fix only the identified root cause**, then re-run success/failure/empty/schema tests.
24. **Preserve safe evidence**: version, code, error class, byte/record counts—never raw tokens.
25. **Assess rollback/cleanup** if side effects occurred.

### 27.1. Symptom Matrix

| Symptom | Common Cause | Check First |
| --- | --- | --- |
| JSON parser fails at character 0 | "Starting..." or ANSI color before JSON | Inspect raw stdout bytes |
| JSON parses yet fields are missing | Schema version mismatch or incomplete output | Schema and required fields |
| Script gets 0 though child exited 4 | Wrapper failed to propagate status | Capture `rc` right after child |
| Errors on empty result | Consumer forbids `count=0` | Business empty contract |
| Bash pipeline returns 0 though producer failed | Status comes from final consumer | `pipefail`/`PIPESTATUS` |
| PowerShell receives stale code | `$LASTEXITCODE` not captured promptly | Latest native call/variable |
| CMD `if errorlevel 1` catches code 5 too | Comparison is `>=` | Condition ordering |
| JSONL has 10 items yet lacks summary | Producer died mid-stream | Exit code, final sentinel |
| CSV has wrong column count | Comma/newline inside quoted cell | Standard CSV parser |
| Vietnamese labels garbled | Encoding mismatch | Raw bytes and UTF-8 config |
| stderr has warning, exit code 0 | Warning non-fatal per contract | Exit policy/tool manual |
| Empty stderr yet nonzero exit | Minimal diagnostics or launch error | Process exception/status |
| Tool hangs while capturing output | Full pipe/deadlock | Concurrent read/`communicate` |
| Consumer reads line 1, producer gets SIGPIPE | Pipe reader closed early | Intended early termination? |
| Report file exists yet is empty | Redirection created file before child failed | Code/parse/schema |
| CI green despite broken JSON output | Checked exit code only, skipped validation | Add validator |
| Logs leaked token | Raw stderr/argv/environment logged | Containment/rotation policy |

### 27.2. Multiple Bugs Can Coexist

A job might simultaneously run an old tool version, print progress to stdout, and misread `PIPESTATUS`. Fixing one issue does not prove the whole workflow is sound. Maintain an evidence table: **which command, format, byte count, schema, exit code, file/artifact, and stage**.

### 27.3. Do Not "Fix" by Arbitrarily Stripping Leading Lines

A workaround like `tail -n +2` to skip "Starting" breaks immediately if the message is localized or progress spans multiple lines. Fix the **producer** to keep stdout clean or use an official format, rather than teaching consumers to skip undocumented banners.

## 28. Real-World Scenarios and Design Decisions

### 28.1. Case A — Job Exits 0 Yet Lacks Mandatory Data

An export command prints `{"count":0,"items":[]}` and exits 0. For "list existing files", that may be success. For "must produce at least one backup", the consumer must add the invariant `count >= 1` and fail the workflow if unmet.

**Conclusion:** producer success differs from caller business requirements.

### 28.2. Case B — Logs Mixed Into JSON

~~~text
Starting...
{"count":2,"items":[...]}
~~~

The producer polluted stdout; the consumer cannot parse a JSON document. Do not patch around it with a regex stripping "Starting" without a schema.

**Design:** stdout carries JSON only; progress goes to stderr or telemetry. Test `json.loads(stdout)` in both normal and verbose modes.

### 28.3. Case C — Two JSONL Events Received, No Summary Yet

The consumer streams two records and then the producer terminates before emitting the summary. Each line being valid JSON **does not prove the whole report is complete**.

**Design:** require final summary + exit code 0 + exact count, or an appropriate transaction/commit protocol.

### 28.4. Case D — Bash Wrapper Loses Errors

~~~bash
python3 record_report.py --simulate-error
printf '%s\n' "Finished"
~~~

If the wrapper exits right after `printf`, the final code can be 0 even though Python returned 4.

**Design:** capture `rc=$?` immediately after Python, log to stderr, then `exit "$rc"`. If cleanup runs, track `work_rc` and `cleanup_rc` separately.

### 28.5. Case E — PowerShell Error Stream Does Not Equal Exit 1

A script emits `Write-Error`, continues running, and exits without setting an explicit code. A scheduler inspecting only the process exit code may mark success depending on how the script terminates.

**Design:** at the entry point, decide fatal conditions, stop or throw/exit per policy, and capture native `$LASTEXITCODE` separately.

### 28.6. Case F — CSV Exported for Excel

A record contains text starting with `=`, serialized with valid CSV syntax. When opened in a spreadsheet, some configurations treat it as a formula.

**Design:** distinguish machine-to-machine data files from spreadsheet-targeted files, and enforce formula-injection policies for the target format.

### 28.7. Case G — Search Command "No Match"

A search tool returns code 1 when nothing matches. Workflow A requires a match and treats 1 as failure; Workflow B merely aggregates stats and treats "no match" as valid data.

**Design:** read the tool's exit-code table, map codes to workflow business meaning—never blindly convert all nonzeros to 0 or all code 1s to fatal errors.

### 28.8. Case H — Timeout While Writing Artifact

The producer creates `result.json` yet times out mid-write. The file exists on disk, incomplete.

**Design:** validate the file before publishing, use filesystem-appropriate staging + rename/commit, manage the process tree, and handle cleanup/recovery.

### 28.9. Case I — Schema Version Changed Silently

The consumer expects `duration_ms` while the producer switches to `duration_seconds`—both are numbers, so JSON parses cleanly yet math breaks silently.

**Design:** version schemas, keep field names/units stable, and test compatibility in CI.

### 28.10. Case J — Secret Appears on stderr

A child error logs a URL containing an access token to stderr, which CI stores as a long-lived artifact.

**Design:** redact at the source, restrict log access, and follow secret-exposure incident procedures (usually revoke/rotate), rather than merely deleting one line in a new run's report.

## 29. Practice Exercises and Answers

The questions below assume **this lesson's `record_report.py` contract**, unless a question names another tool. No destructive or privileged commands are needed to answer.

### Exercise A — Three Channels?

**Question:** A program prints JSON to stdout, a warning to stderr, and returns code 0. Should the consumer parse stderr as part of the JSON?

**Answer:** No. stdout holds the schema payload; stderr holds diagnostics. Code 0 means the operation completed per contract, without guaranteeing empty stderr.

### Exercise B — Is the Word "SUCCESS" Enough?

**Question:** A program prints `SUCCESS` and then returns code 4.

**Answer:** Never mark success based on text; code 4 is a processing failure per the demo contract. The consumer must also handle partial payload/side effects per policy.

### Exercise C — Empty Result

`record_report.py --count 0 --format json` returns:

~~~json
{"schema_version":1,"status":"ok","count":0,"items":[]}
~~~

**Answer:** This is a valid **empty success**, code 0—not a parse error or missing output.

### Exercise D — Empty JSONL

**Question:** With `--format jsonl --count 0`, how many items and which records appear?

**Answer:** Zero item records, and **one summary record** with count 0 per the demo.

### Exercise E — Truncated JSONL

The producer emits two items and is killed before emitting the summary.

**Answer:** Do not commit the full report: the final summary and successful termination status per contract are missing.

### Exercise F — Banner Before JSON

~~~text
Processing...
{"count":2}
~~~

**Question:** Will a standard JSON document parser read that stdout as one valid JSON document?

**Answer:** No. Diagnostics must go to stderr; stdout must contain only the chosen format.

### Exercise G — Type Mismatch

~~~json
{"count":"2","items":[{},{}]}
~~~

**Question:** Does this match a schema specifying `count` as an integer?

**Answer:** No. JSON string `"2"` differs from JSON number `2`. Validate types rather than silently coercing unless the contract specifies it.

### Exercise H — Very Large JSON Numbers

**Question:** Are integer IDs larger than `2^53-1` guaranteed to remain exact when parsed as JavaScript Numbers?

**Answer:** No. For cross-language lossless IDs, consider schema-defined strings.

### Exercise I — What Error Does `grep` 1 Mean?

A `grep` search returns code 1.

**Answer:** Usually "no match"; do not assume the process crashed. Callers map "no match" per business logic, distinguishing it from real tool errors (>1).

### Exercise J — Error Code Strategy

**Question:** Why did the demo pick 2 for usage and 4 for processing failure?

**Answer:** This is a **demo-defined code table** letting consumers distinguish bad arguments from business failures. It is not a universal rule; document and test it.

### Exercise K — Bash Losing Error Codes

~~~bash
false
echo "finished"
echo "$?"
~~~

**Question:** Which command's status does the last line print?

**Answer:** That of the most recent `echo "finished"`, usually 0—not `false`. Always capture status immediately after the command being checked.

### Exercise L — Bash Pipelines

~~~bash
bash -c 'exit 7' | cat >/dev/null
~~~

**Question:** Without `pipefail`, what is the pipeline status usually?

**Answer:** Usually 0 from `cat`, even though the producer exited 7. Use `pipefail` or capture `PIPESTATUS` as required.

### Exercise M — PowerShell Native Codes

**Question:** Why can't `$?` replace `$LASTEXITCODE` when distinguishing codes 2 and 4?

**Answer:** `$?` is a Boolean and holds no integer error value; `$LASTEXITCODE` stores the code of the latest native command that updated it and must be captured on time.

### Exercise N — CMD `if errorlevel`

CMD currently has internal ERRORLEVEL = 4.

~~~bat
if errorlevel 2 echo At least 2
if errorlevel 5 echo At least 5
~~~

**Answer:** The first line matches; the second does not. `if errorlevel N` tests **>= N**.

### Exercise O — stderr Has WARNING, Exit Code 0

**Question:** Must a job always fail whenever stderr is non-empty?

**Answer:** No. If a warning does not invalidate success per the tool contract, code 0 can be valid. If a warning indicates corrupt data, business rules need explicit validation and error policy.

### Exercise P — Output File Exists

A command writing via `>report.json` fails, yet the file exists.

**Answer:** Redirection created/truncated the file before the producer ran. File existence does not prove success; verify exit status, JSON/schema, and commit state.

### Exercise Q — CSV With Commas

A name is `Alice, A.`, written into CSV unquoted.

**Answer:** Parsers may split it into two columns. Use a standard CSV library to quote/escape per chosen dialect.

### Exercise R — Adding an Optional Field

**Question:** Is adding an optional field to JSON always backward compatible?

**Answer:** Not guaranteed. Strict-schema consumers may reject unknown fields; establish compatibility policies and run real tests.

### Exercise S — Secret Inside stderr

**Question:** Is it safe because stdout is clean?

**Answer:** No. CI stores stderr/logs; redact secrets, restrict log access, and rotate credentials if exposed.

### Exercise T — Retrying on Nonzero

A CLI wrote two records and failed on the third, returning 4. Should you immediately retry the whole batch?

**Answer:** Not without checking idempotency/partial commits. It may create duplicate records. Use state tracking, rollback/reconciliation, or idempotency keys per policy.

### Exercise U — Valid stdout JSON, Exit Code 5

**Question:** Can it be parsed and published as a successful report?

**Answer:** No per standard demo contract. A wrapper may exit 5 for invalid payloads or failed post-conditions; inspect the error contract.

### Exercise V — When JSONL Summary Arrives

The consumer receives summary count 100 while the process has not exited yet.

**Answer:** Do not commit success on the summary alone; wait for exit code 0 and verify record counts/invariants.

### Exercise W — Buffering

**Question:** Why might a JSONL producer logically emit 100 records without the consumer seeing them promptly?

**Answer:** Likely stdout buffering or backpressure; for near-real-time delivery, flush per batch/record and measure latency without flushing unnecessarily per byte.

### Exercise X — Logs "script completed" Yet Job Is Green

A Bash wrapper invokes a failing child, runs cleanup successfully, and calls `exit 0`.

**Answer:** It discarded the main task's exit status. Save `work_rc` before cleanup and decide the final status per policy.

### 29.1. True/False Self-Check Table

| Statement | True/False | Explanation |
| --- | --- | --- |
| "Printing 'Success' proves a command succeeded" | False | Needs exit code/validation |
| "Non-empty stderr means exit code is always nonzero" | False | Warnings can accompany code 0 |
| "stdout can hold arbitrary logs and still be one JSON doc" | False | JSON parser will fail |
| "0 always means the exact same thing across all apps" | False | Meaning of success depends on contract |
| "Some tools use code 1 for no match/differences" | True | Tool-specific contract |
| "JSONL is one large pretty-printed JSON object" | False | One JSON value per line |
| "JSONL needs a way to know the stream ended completely" | True | Summary + code/commit |
| "Valid JSON parse proves `count` is right" | False | Requires invariant validation |
| "Empty success and failure are the same state" | False | Different codes/schemas |
| "Large JSON integers are always lossless in JS Numbers" | False | Precision limit |
| "CSV can always be parsed with `split(',')`" | False | Quotes/newlines/delimiters |
| "CSV opened in spreadsheets can carry formula risks" | True | App/version dependent |
| "Bash pipelines aggregate all stage errors by default" | False | Usually last stage's status |
| "`PIPESTATUS` must be captured promptly" | True | Later commands overwrite it |
| "PowerShell `$?` is the numeric native exit code" | False | Boolean |
| "CMD `if errorlevel N` tests equal to N" | False | `>= N` |
| "File existence proves the producer wrote completely" | False | May be partial/truncated |
| "Valid JSON with nonzero code can still be failure" | True | Check contract |
| "Exit status automatically rolls back side effects" | False | Needs transactions/recovery |
| "`schema_version` alone guarantees compatibility" | False | Needs tests/schema docs |
| "Tokens on stderr can still leak" | True | Logs capture stderr |
| "Large JSONL streams need output limits" | True | Backpressure/memory/disk |
| "Green CI jobs need no artifact validation" | False | Separate business contract |
| "Reports should commit only after completion checks pass" | True | Avoids partial success |

## 30. Checklist Before Putting a CLI Into Automation

- [ ] Have I identified **which consumer** reads the output rather than optimizing only for human console display?
- [ ] Have I published a clear machine-readable format such as JSON, JSONL, or CSV?
- [ ] Am I avoiding assuming every tool supports `--format json` if docs don't say so?
- [ ] Does stdout contain **strictly** data in the chosen format with zero logs/progress mixed in?
- [ ] Are diagnostics and warnings kept from corrupting stdout, even under verbose mode?
- [ ] Do I treat stdout, stderr, and exit status as three independent channels?
- [ ] Am I avoiding treating non-empty stderr as always meaning failure?
- [ ] Am I avoiding using the word "SUCCESS" in place of exit codes?
- [ ] Have I defined success by **business contract**, not merely process exit?
- [ ] Do I know exactly what code 0 means for the invoked tool?
- [ ] Have I documented nonzero codes and caller handling policies for each case?
- [ ] Am I avoiding applying the demo's code table to `grep`, `diff`, `git`, or `robocopy`?
- [ ] Am I avoiding using code 0 to mask errors from important children or stages?
- [ ] Have I distinguished launch failures, timeouts, signals, nonzero exits, and invalid payloads?
- [ ] Do I understand status differences across POSIX, Windows, Bash, CMD, and PowerShell?
- [ ] Do I capture child codes immediately after invocation, before logging/cleanup?
- [ ] For Bash pipelines, have I considered `pipefail` or `PIPESTATUS`?
- [ ] Am I avoiding treating `set -e` as a substitute for error-handling design?
- [ ] For PowerShell native commands, do I use `$LASTEXITCODE` when needing numeric codes?
- [ ] Am I avoiding treating PowerShell `$?` as a native numeric exit code?
- [ ] For CMD, do I remember `if errorlevel N` checks `>= N`?
- [ ] Am I avoiding creating an environment variable named `ERRORLEVEL` for app data?
- [ ] Does my wrapper avoid printing extra stdout when forwarding a child's JSON?
- [ ] Have I verified the program supports an **explicit** machine-output mode?
- [ ] Am I avoiding relying solely on TTY/color detection as the contract?
- [ ] Do I have a schema specifying required fields, types, enums, ranges, and meanings?
- [ ] Do I distinguish missing/null/empty/zero/false accurately per schema?
- [ ] Have I specified units such as milliseconds, bytes, and timezones?
- [ ] Do I know JSON object key order cannot be relied upon for logic?
- [ ] Do I prevent large integer IDs from losing precision in consumers?
- [ ] Have I defined `schema_version` and a backward-compatibility policy?
- [ ] Have I tested consumers against added optional fields and unknown enums/events?
- [ ] Am I avoiding silently renaming fields/types/units just to make output "look nicer"?
- [ ] Do I use a JSON serializer instead of manual string concatenation?
- [ ] For JSONL, does every line hold one complete JSON value with proper delimiters?
- [ ] For JSONL, do consumers know how to verify stream completion and the final/summary record?
- [ ] Do I avoid committing incomplete streamed data when the protocol demands completeness?
- [ ] Do I validate that `count` matches the actual number of received items?
- [ ] Do I treat exit code 0 with an invalid schema as a distinct failure?
- [ ] Do I distinguish valid empty results from ungenerated results?
- [ ] For CSV/TSV, do I use standard parsers/serializers and document the dialect?
- [ ] If CSV is opened in spreadsheets, have I addressed formula injection?
- [ ] Are UTF-8 encoding, BOM, newlines, and locale verified on the target OS/runtime?
- [ ] Have I disabled ANSI colors/progress when emitting machine-readable data?
- [ ] Do I keep secrets, raw tokens/credentials, and sensitive data out of stdout?
- [ ] Do I avoid printing secrets onto stderr/CI logs when debugging?
- [ ] Do I enforce redaction, access control, and retention on logs/artifacts?
- [ ] If a secret ever leaked, do I know the reporting and revoke/rotate procedure?
- [ ] Have I accounted for backpressure, flushing, and Broken Pipe in streaming?
- [ ] Have I bounded stdout/stderr sizes as needed?
- [ ] When capturing child output, do I avoid blocking on full pipes?
- [ ] Do I enforce timeouts, cancellation, and process-tree cleanup when needed?
- [ ] Do I recognize timeouts/nonzeros **do not auto-rollback** committed side effects?
- [ ] Do I have idempotency/retry/backoff policies if the job has side effects?
- [ ] Have I defined when partial results are acceptable vs. must be discarded?
- [ ] When writing files, do I check exit code/schema before publishing artifacts?
- [ ] Have I considered staging/atomic replace compatible with the filesystem and durability needs?
- [ ] Have I tested success, empty, usage error, processing failure, and verbose modes?
- [ ] Have I tested truncated streams, invalid JSON, and schema mismatches?
- [ ] Have I verified wrapper/CI status rather than only terminal exit codes?
- [ ] Do I distinguish producer success from consumer business requirements?
- [ ] Do I log sufficient debug metadata: tool version, schema, status, record count, error class?
- [ ] Do I avoid logging raw argv/environments containing sensitive data?
- [ ] Do I apply fixes only after pinning down the true source: producer, wrapper, shell, consumer, or scheduler?

### 30.1. Final Decision Flow

~~~text
          Did the process exit?
                 |
           +-----+------+
           |            |
          No           Yes
           |            |
    Timeout/recovery   Is exit code acceptable?
                        |
                    +---+----+
                    |        |
                   No       Yes
                    |        |
             Error policy   Does payload match format/schema?
                             |
                         +---+---+
                         |       |
                        No      Yes
                         |       |
                  Invalid data  Complete records, not partial?
                                 |
                             +---+---+
                             |       |
                            No      Yes
                             |       |
                       Retry/recover  Business invariants satisfied?
                                          |
                                      +---+---+
                                      |       |
                                     No      Yes
                                      |       |
                                   Fail    Commit/use
~~~

This diagram illustrates a workflow requiring **complete results**. Any application deliberately supporting partial results or long-running streams must publish its own explicit policy rather than silently skipping verification.

### 30.2. Remember Three Core Questions

| Question | Answer That Must Be Verified |
| --- | --- |
| **What** will the machine read? | stdout payload has a stable format/schema |
| Did the job **succeed or fail**? | Exit status per contract, never guessed from text |
| Is the result **actually usable**? | Validation, completeness, business invariants, and permissions |

**Conclusion:** A CLI trustworthy for **automation** must provide **machine-readable output** (clear schema, types, encoding, and versioning), **stderr reserved for diagnostics** without polluting data, and **meaningful exit codes** so callers can decide whether to proceed or stop. JSON/JSON Lines/CSV solve data representation, yet do not replace exit statuses, payload validation, completeness checks, or partial-data handling. Bash, PowerShell, and CMD follow different status/pipeline rules, so wrappers must capture and propagate codes accurately; CI must check both payloads and business post-conditions. Use non-sensitive lab data, test success/failure/empty/partial cases thoroughly, and uphold least privilege so automation systems remain verifiable, diagnosable, and safe to recover.
# Reviewing stdin, stdout, stderr, and Exit Codes

## 1. Why must a script review examine these four interfaces?

A script may run fine in a terminal yet break when used in a pipeline, CI, or cron. The cause does not have to lie in the algorithm: the script may **read from the wrong stdin source**, print logs to stdout causing a JSON parser to fail, send errors down the data channel, or return **exit code 0 when the job actually failed**.

Suppose a step receives records, converts them to JSON, and is invoked by another program:

```text
Producer ──stdin──> Script ──stdout──> Consumer
                         │
                         └──stderr──> Log / diagnostic collector
                         │
                         └──exit status──> Scheduler / parent process
```

The consumer needs valid data, the scheduler needs truthful status, and the operator needs diagnostic information that does not corrupt results. If a script collapses all of these into one channel, those contracts break.

The lesson **"Reviewing stdin, stdout, stderr, and Exit Codes"** belongs to the **Script Review** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module focuses on shells, paths, quoting, environment variables, streams, pipelines, exit codes, Bash, and PowerShell for safe, verifiable automation. This lesson turns that knowledge into a **review workflow with PASS/FAIL criteria and observable tests**.

## 2. Learning objectives

After completing this lesson, learners can:

1. Read a script and write a concise **stdin/stdout/stderr/exit status contract**.
2. Identify when stdin is a pipe, file, terminal, closed stream, or empty data.
3. Distinguish text data, bytes, EOF, encoding, and record delimiters.
4. Verify stdout preserves its schema without diagnostic noise.
5. Identify stderr as serving warnings/errors, while **not** assuming all stderr output means failure.
6. Distinguish shell redirection, file descriptors, pipelines, and process exit codes.
7. Detect overwritten Bash `$?`, masked pipeline errors, and the real scope of `set -e`.
8. Understand differences between PowerShell's **object pipeline** and success/error/verbose/debug streams vs native command byte streams.
9. Distinguish PowerShell `$?` from `$LASTEXITCODE`, and CMD `%ERRORLEVEL%` from Bash `$?`.
10. Build a test suite covering success, failure, EOF, binary, encoding, and timeout, and evaluate evidence after each case.
11. Prevent leakage via raw logs, xtrace, or stdout containing secrets.
12. Deliver specific code review comments with severity, evidence, and actionable fixes.

## 3. Four axes required in a script contract

| Axis | Review question | Example contract |
|---|---|---|
| stdin | Where is input read from, and how is EOF handled? | Accept UTF-8 text via pipe or specified file |
| stdout | What strictly goes here, and in what format? | One valid JSON object with trailing newline |
| stderr | What kind of information is logged? | Diagnostics without secrets, including stage/code |
| exit status | Which codes indicate success or failure? | 0 for valid output; nonzero on processing failure |

Before reading source code line by line, determine whether **the script acts as a data-returning CLI**, **a pipeline filter**, **an operational command**, or **an interactive prompt**. These interfaces follow different conventions, yet each must be explicitly specified.

For example, a purely interactive CLI may prompt a user at a terminal, whereas a filter must never block indefinitely waiting for user input when stdin is redirected from an empty file.

## 4. Why review behavior instead of syntax alone?

Both snippets are valid Bash syntax:

```bash
printf 'processing...\n'
printf '{"ok":true}\n'
```

and

```bash
printf 'processing...\n' >&2
printf '{"ok":true}\n'
```

The first **breaks stdout if the consumer only accepts JSON**, while the second keeps stdout strictly for data and sends messages to stderr. Even so, stderr can still be saved by collectors or piped onward; never use it to print tokens, passwords, or private content.

Reviews should run or simulate an actual consumer rather than accepting "output looked fine to me in the terminal".

## 5. Basic file descriptor model on Unix

A typical process starts with standard descriptors:

| Descriptor | Symbol | Typical role |
|---|---|---|
| 0 | stdin | Standard input data source |
| 1 | stdout | Standard output result |
| 2 | stderr | Diagnostics, warnings, errors |

On Unix, a file descriptor is a reference to an *open file description* or I/O object such as a pipe, terminal, or socket. Shell redirections change where these descriptors point **before the child process executes** (per shell syntax).

```mermaid
flowchart LR
    P["Producer"] -->|"pipe to fd 0"| S["Script/CLI"]
    S -->|"fd 1"| C["Consumer"]
    S -->|"fd 2"| L["Diagnostic sink"]
    S -->|"numeric status"| W["Parent / scheduler"]
```

Exit status is **not** a file descriptor and not a printed line of text. The parent/shell collects status via wait/process APIs; printing `"SUCCESS"` to stdout does not turn the exit code into 0.

## 6. stdin is a stream, not a "keyboard file"

Stdin data can originate from:

- An interactive terminal.
- A pipe from another process.
- A file opened by redirection.
- A here-document or here-string (shell-dependent).
- A socket/IPC supplied by a launcher.
- An empty/closed stream yielding immediate EOF.
- `/dev/null` on Unix; equivalents in other runtimes.

A script must not assume stdin can always prompt a human. When stdin is a pipe fed by CI, `read` may hit EOF immediately or block longer than expected. The contract must state: **is empty input allowed, is non-TTY stdin allowed, and how long should it wait?**

## 7. stdout is a machine-readable interface when a consumer exists

If stdout has a JSON, CSV, TSV, or NDJSON contract, every byte sent through descriptor 1 must conform to that contract.

```text
Valid stdout sample (JSON Lines):
{"id":1,"status":"ok"}
{"id":2,"status":"ok"}

Invalid stdout if consumer only accepts JSON Lines:
Starting...
{"id":1,"status":"ok"}
Finished!
```

A script acting as a filter should design the **data channel first**: how each record is encoded, line endings, error-input behavior, whether partial output is permitted, stream ordering, and whether buffering matters.

Never allow `set -x`, `echo "debug"`, or progress bars to write randomly to a data CLI's stdout.

## 8. stderr does not automatically signify failure

A tool can print warnings to stderr and still finish with exit code 0. Conversely, a tool can exit nonzero while printing nothing to stderr.

```text
Case A: stdout=valid report; stderr="warning: optional cache missed"; exit=0
Case B: stdout=empty; stderr=empty; exit=2
Case C: stdout=partial report; stderr="parse error"; exit=1
```

Reviews must rely on **exit status combined with the output contract**, not a simplistic rule like "nonempty stderr means the script failed". Some programs also have legacy behavior writing progress to stderr even on success.

That does not mean stderr can print anything at all: if CI collectors and support tickets store stderr, sensitive data must be filtered out.

## 9. Exit status is a control result, distinct from output text

On most Unix systems, status 0 indicates success and nonzero indicates an error or difference according to the **specific command's** contract. Not every nonzero code is a "crash": `grep` uses 1 to indicate no match, for instance; `diff` uses codes to distinguish differences from errors.

When a program is terminated by a signal, shells often display status as `128 + signal number`, though exact details and numbers are not identical across all APIs/OSes.

A job that prints `"OK"` and exits 1 has a contradictory contract if the consumer trusts text while the scheduler trusts status. Review rule: **the final status must match the meaning of the declared output.**

## 10. Output can be partially emitted when a job fails

A streaming command may emit several records and then fail:

```text
stdout: record 1, record 2, record 3
stderr: invalid record 4
exit:   2
```

For a stream consumer, some records have already arrived and cannot be "recalled". Therefore clearly decide:

- **Streaming contract:** does the consumer handle partial success or stop/retry from an offset?
- **All-or-nothing contract:** the script stages output temporarily, validates, and only then publishes; never let downstream read partial output.
- **Retry/idempotency:** how are duplicate record processings prevented?
- **Backpressure:** if the consumer stops reading, how does the producer block or handle broken pipe?

Never write directly to `report.json` from the start if readers could observe a half-written file.

## 11. Error codes should map to actionable meanings

A CLI might define:

| Status | Illustrative meaning | What the consumer should do |
|---|---|---|
| 0 | Work complete, output valid | Accept data |
| 2 | Invalid input data | Fix input, do not retry blindly |
| 3 | Dependency/config unavailable | Check environment |
| 4 | Non-transient I/O error | Investigate filesystem/permissions |
| 5 | Transient external dependency failure | Bounded retry where appropriate |

This is an **example table for a hypothetical tool**, not a universal standard. Some tools use status 1 for "no match" and 2 for errors; PowerShell cmdlets also have *non-terminating errors* that do not map to a single numeric status like Bash.

Reviews should check the exit-code contract of invoked commands, distinguishing retryable errors from input errors; do not collapse every nonzero code into 1 and lose actionability.

## 12. Reviewing does not mean logging everything to debug

When noticing a script swallowing errors, a reviewer might ask to enable tracing to inspect arguments. Yet Bash `set -x` prints expanded values, PowerShell `Trace-Command` or transcripts can log credentials/private paths, and native tools can print URLs/headers to stderr.

For safe debugging, prefer:

```text
event=process_started tool=validator
event=process_failed stage=read_input exit_code=2
event=cleanup_completed
```

Do not print `env`, raw inputs containing PII, bearer tokens, or unclassified full error objects. A log collector is not a secret store.

## 13. Evidence-based review cycle

```mermaid
flowchart TD
    A["Define CLI contract"] --> B["Review input sources/EOF"]
    B --> C["Review stdout format and FD routing"]
    C --> D["Review stderr/error metadata"]
    D --> E["Review exit status propagation"]
    E --> F["Test success/failure/edge cases"]
    F --> G{"Meets contract?"}
    G -->|"No"| H["Comment with reproduction and fix"]
    H --> F
    G -->|"Yes"| I["Record evidence + remaining risks"]
```

A useful code review comment specifies **the faulty line/logic, reproduction input, actual stdout/stderr, expected status, and minimal change**. Never just say "please improve error handling".

## 14. Review the stdin contract before choosing how to read

For a script reading stdin, answer:

| Question | Example contract specification |
|---|---|
| Does data come from pipe, file, or terminal? | Prefer pipe, allow file via dedicated option |
| How are records delimited? | Newline `\n`, do not auto-split on spaces |
| What is the data encoding? | UTF-8, no BOM or BOM handled explicitly |
| Is empty input accepted? | Empty input yields empty output, status 0 |
| What are the size limits? | Stream line by line, do not buffer unboundedly in RAM |
| What happens on invalid input? | Log diagnostic to stderr, exit code 2 |
| What if the final newline is missing? | Process the final record per contract |
| Is TTY interaction required? | No; batch mode never prompts |
| What if the consumer stops early? | Stop producer or handle broken pipe |

Without these answers, testing with one "nice" file does not prove the script is an integrable filter.

## 15. EOF is not a character inside the content

EOF is the stream condition when reading finds no more bytes—not synonymous with a blank line or newline character.

```text
Input A: bytes "alpha\nbeta\n"
Input B: bytes "alpha\nbeta"
Input C: bytes ""
Input D: bytes "\n"
```

A has two newline-terminated lines; B has a final record without a newline; C is zero-byte input; D is one **empty** newline-terminated line.

Reviews must ask whether the parser treats B as a valid record, and whether C means a valid empty dataset or missing required data. A `while read` loop written without final-record handling drops `beta` from B.

## 16. Bash: reading line by line while preserving spaces and backslashes

A Bash pattern for text line records:

```bash
#!/usr/bin/env bash
set -euo pipefail

while IFS= read -r line || [[ -n "$line" ]]; do
    printf 'record_bytes=%s\n' "${#line}"
done
```

`IFS=` prevents stripping leading/trailing whitespace by `read`; `-r` prevents interpreting backslashes as escapes. The extra condition `[[ -n "$line" ]]` processes a final record lacking a newline. **Sample data must be text** without NUL; Bash variables cannot hold NUL bytes in a binary-safe manner.

`${#line}` counts string length per Bash locale semantics, **not necessarily UTF-8 byte count**. Therefore the field name `record_bytes` in this snippet is misleading under multibyte locales: in review, rename it to `record_length` or use a byte-counting API if the contract truly requires bytes.

## 17. Immediately fixing a misnamed log unit

The line:

```bash
printf 'record_bytes=%s\n' "${#line}"
```

runs yet **mislabels the field** for accented characters in a UTF-8 locale. An appropriate fix if only Bash string length is needed:

```bash
printf 'record_length=%s\n' "${#line}" >&2
```

Moving the event to stderr also protects stdout if the script is a data filter. This is an important review takeaway: **syntactically valid output may still have the wrong semantics or wrong channel**.

If the goal is measuring actual bytes, use a byte-stream counting API/command with a clear contract rather than counting characters and relabeling them.

## 18. Bash: a valid line parser is not automatically suitable for binary streams

A text-line parser using `read`/`printf '%s'` is not a binary-safe pipeline:

- Bash variables cannot retain NUL bytes intact.
- Locales can alter length, case conversion, or pattern semantics.
- Passing bytes through command substitution strips trailing newlines.
- `echo` lacks portable behavior for strings starting with `-n` or containing backslashes.
- Consumers may require exact bytes without added newlines.

If the contract is **binary passthrough**, simply using `cat` or a byte-stream API makes more sense than reading line by line:

```bash
# Use when the intent is forwarding stdin bytes verbatim to stdout.
cat
```

The Bash script above just invokes external `cat`; you must still check status, stderr, and broken-pipe behavior. Never print "starting" to stdout when passing raw bytes through.

## 19. NUL-delimited filenames and newlines inside filenames

On Unix, filenames can contain newlines, tabs, or spaces, but not NUL. When a pipeline passes a **list of filenames**, newline-delimited formats cannot distinguish a filename containing a newline.

When both producer and consumer support it, a NUL delimiter is safer for path lists:

```bash
# NUL-delimited read loop pattern (Bash):
while IFS= read -r -d '' file; do
    printf 'received one filename with %s characters\n' "${#file}" >&2
done
```

`read -d ''` uses a NUL delimiter in Bash and is not portable to every `/bin/sh`. **Do not** feed `$file` into `rm -rf` or destructive commands without confirming ownership; parsing filenames safely solves argument boundaries, not authorization to delete.

## 20. Non-terminal stdin: detecting TTY properly

Bash can check:

```bash
if [[ -t 0 ]]; then
    printf 'stdin_is_tty=true\n' >&2
else
    printf 'stdin_is_tty=false\n' >&2
fi
```

`-t 0` checks whether descriptor stdin is connected to a terminal. When false, stdin can be a file, pipe, socket, or empty; **do not** assume data is always waiting. When true, the script still must not require interactive input if contracted for non-interactive mode.

A well-behaved batch script should offer an explicit flag like `--non-interactive` or handle EOF intentionally, rather than hanging indefinitely on a prompt when the data source is closed.

## 21. One command reading stdin starves the next command

Hypothetical example:

```bash
# ERROR-PRONE PATTERN if both commands need the full input:
# validator <&0
# transformer <&0
```

stdin is a consumed stream. Once `validator` reads to EOF, `transformer` cannot automatically rewind and re-read from the same pipe.

Design options depending on contract:

1. Combine validator and transformer in a **single streaming pass**.
2. Create a **safe staging file** when re-reading is needed, with size/retention limits.
3. Use `tee` to duplicate the stream when consumer/protocol permits, without assuming automatic splitting across multi-process pipelines.
4. Use a seekable file input if re-reading is required.
5. Accept an explicit input path instead of implicitly reading fd 0 multiple times.

During review, check every command that can read fd 0, including `ssh`, `cat`, CLI prompts, and subprocesses inheriting stdin unexpectedly.

## 22. Pipelines and backpressure: slow consumers can block producers

In a pipeline:

```bash
producer | transformer | consumer
```

each stage can run at different speeds. If the consumer stops reading, pipe buffers can fill, blocking the producer or causing broken pipe when the reader closes. That error can be **normal behavior** when a command intentionally takes partial output (like `head`), or a sign of pipeline failure when all data should have been consumed.

Reviews must check: does the producer handle `SIGPIPE`/`EPIPE` properly; does the script distinguish intentional early consumer exit from write failures; and how is pipeline status collected? Never insert random `sleep` calls to "fix" backpressure.

## 23. Never mix prompts or progress into a filter's stdout

A script might try:

```bash
printf 'Enter API key: '
IFS= read -r api_key
```

If stdout feeds a JSON parser, the prompt becomes garbage data. If stdin is a pipe, `read` may consume the first data record instead of a password. Both break the contract.

For genuinely interactive commands, the protocol may open `/dev/tty` on Unix when authorized and check availability; in automation, use an appropriate credential-supply channel instead of prompting on data stdin. Never save `api_key` in raw traces.

Review fix: **separate interactive and filter modes**; fail fast with a clear error when config is missing in batch mode rather than guessing input sources.

## 24. Input redirection can accidentally point to the wrong data source

In Bash:

```bash
tool < input.txt
tool < /dev/null
producer | tool
```

These three invocations can feed different inputs to the same `tool`. A review must test file/pipe/EOF separately and verify **working directory**, since `input.txt` is relative and CI/cron cwd differs from terminals.

When a filename has spaces or starts with `-`, quote it and use end-of-options where CLI arguments apply. In redirection `< "file name.txt"`, the shell opens the file directly without passing through the tool's option parser.

## 25. Locale and encoding can change record interpretation

`LC_ALL`/`LANG`, console code pages, UTF-8 BOM, CRLF, and Unicode characters affect certain tools. For strict data contracts:

- Specify the exact encoding, typically UTF-8.
- Test inputs with Vietnamese text, spaces, tabs, and Unicode characters.
- Test CRLF vs LF if the consumer distinguishes them.
- Test invalid byte sequences and define explicit fail/replace behavior.
- Do not rely on locale-default `sort` or case conversion when deterministic output is required.
- For binary data, use byte APIs instead of accidental text decoding.

PowerShell pipelines typically pass **objects/text**, not automatically equivalent to raw Unix byte pipes; later sections review this separately.

## 26. Checklist of common stdin review bugs

| Indicator | Why it is a problem | Check to add |
|---|---|---|
| `read line` without `IFS=`, missing `-r` | Trims spaces / mangles backslashes | Leading spaces, backslash |
| `while read` drops final record | Fails to handle EOF without newline | File lacking trailing newline |
| Using `$(cat file)` on binary | NUL/newlines/size can be altered | Binary fixture |
| Reading stdin twice from a pipe | Stream is not seekable | Validator then transformer |
| Prompting during CI | No TTY, pipeline can hang | `stdin=/dev/null` |
| Unchecked read failure | I/O error mistaken for EOF | Fault injection |
| Newline as path delimiter | Filenames can contain newlines | NUL-delimited list |
| Unspecified input locale | Text parsing varies across hosts | Pin encoding/locale per contract |
| Child tool inherits stdin | Steals main step's data | Explicitly redirect fd 0 |
| Unbounded record size | Memory exhaustion | Long-record fixture and limit |

## 27. Review stdout as a public script API

If a consumer reads stdout, every byte on this stream is part of the interface. During review, ask:

1. Does the script print headers/progress/debug with `echo` before data?
2. Is the format a single JSON document, NDJSON, CSV, or plain text?
3. Is there a trailing newline? If so, exactly one or more?
4. When there are zero records, is stdout empty or a JSON array `[]`?
5. If an error hits mid-stream, is partial output emitted?
6. Is output order deterministic, or dependent on parallel completion?
7. Are encoding, locale, and line endings specified?
8. Does the script emit ANSI/color codes when stdout is not a terminal?
9. Are there output size limits, or can consumers stop reading early?
10. Could sensitive data leak via progress or error messages?

A script printing `{"ok":true}` followed by a line `"done"` may still be readable to a human, yet it is **not a single valid JSON document**.

## 28. Bash: `printf` is more predictable than `echo`

`echo` has implementation differences when arguments start with `-n` or contain backslashes. `printf` uses an explicit format string:

```bash
value='-n \ sample'
printf '%s\n' "$value"
```

**Never** use a user-controlled string directly as the format string:

```bash
# Do not do this: format comes from untrusted input.
# printf "$value"
```

If `value` contains `%s`/`\n`, it changes format parsing behavior. Reviews require a constant format `'%s\n'` with data passed as an argument. That preserves text values per contract and avoids subtle output bugs.

## 29. Bash: data stdout and diagnostic stderr

A channel-clean pattern:

```bash
#!/usr/bin/env bash
set -euo pipefail

printf 'stage=load status=started\n' >&2
printf '{"records":2,"status":"ok"}\n'
printf 'stage=load status=completed\n' >&2
```

When stdout is captured, it contains only JSON. Still, stderr is recorded by CI/log collectors; **never print secrets** or full raw inputs there.

To test, redirect to two separate files in a test directory:

```bash
bash ./example.sh > output.json 2> diagnostics.log
```

This shows the invocation form; `example.sh` is purely illustrative. Each redirect creates/truncates files in the caller's cwd, so in real use choose a safe location, check permissions, and avoid overwriting important data.

## 30. Redirection order in Bash determines the destination

These two commands **differ**:

```bash
command > output.log 2>&1
command 2>&1 > output.log
```

In the first command, the shell redirects stdout to `output.log` and then duplicates descriptor 2 to **where fd 1 currently points**, so both stdout and stderr go to the file.

In the second command, fd 2 is first duplicated to the **old destination of fd 1** (usually the terminal), and only then is fd 1 redirected to the file; stderr therefore still goes to the terminal unless redirected earlier by the launcher.

`2>&1` **copies the descriptor connection at that moment**; it does not create a dynamic link where fd 2 permanently follows future changes to fd 1.

## 31. Redirection observation exercise using dummy data only

Test with a small Bash process:

```bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' > both.log 2>&1
```

`both.log` contains both OUT and ERR (typically in print order, though real multi-process buffering makes strict cross-stream ordering non-guaranteed). This creates **a file in cwd**, so run only in a test directory where no real `both.log` needs keeping.

Compare in a test environment:

```bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > only-out.log
```

If fd 1 starts as a terminal, ERR still appears on the terminal while `only-out.log` holds OUT. Never use these commands to claim host/CI always keeps stderr/stdout separate, because collectors may merge streams at another layer.

## 32. `|&` and `2>&1 |` have stream-channel consequences

Bash supports `|&`, typically equivalent to piping both stdout and stderr of the left command to stdin of the right command under Bash redirection rules.

```bash
# Illustrating stream merging:
bash -c 'printf "DATA\n"; printf "WARN\n" >&2' 2>&1 | cat
```

Consumer `cat` receives both DATA and WARN. If the consumer strictly requires **data only**, merging breaks the contract. Never run `2>&1 | jq ...` when stderr may emit warnings: the JSON parser will choke on non-JSON lines.

**Merge streams only when combined display/logging is intended**, not when preserving a data protocol.

## 33. Reviewing `tee`: duplicating stdout can duplicate sensitive data

In Bash:

```bash
producer | tee capture.txt | consumer
```

`tee` reads stdin and writes to both a file and stdout. If stdout contains credentials or PII, `capture.txt` becomes **a sensitive data copy needing protection**, not an automatically safe log.

Furthermore, pipeline status may reflect only `consumer` unless per-stage status collection is enabled. Reviews must check what happens if `tee` fails to write the file: does the script detect the failure? If `consumer` stops reading early, do `tee` and `producer` handle broken pipe properly?

In this lesson, `producer` and `consumer` are illustrative names, not default system executables.

## 34. Do not assume stdout/stderr remain "isolated" if the collector merges them

An application may use descriptor 1 for JSON and descriptor 2 for diagnostics. Yet in CI, service managers, or container runtimes, both can be captured into the **same job log**.

Separating streams in code keeps machine consumers clean, yet does not replace:

- Log viewer ACLs/RBAC.
- Redaction/retention rules.
- Cross-stream display ordering.
- Policies against printing secrets, raw requests, URLs, or environments.
- Ownership/permissions of transcript/debug files.
- Independent logging by native child processes.

Review **both source logic** and **actual deployment paths** whenever sensitive data is involved.

## 35. stdout and stderr have different buffering

When writing to a terminal, text may appear immediately; when redirected to a file or pipe, runtimes buffer output differently. Many runtimes' stdio implementations switch between line-buffering and block-buffering depending on TTY status and configuration.

If a script runs:

```text
write stdout "A"
write stderr "warning"
write stdout "B"
```

and a logger merges both streams, the received order may not match source call order. Never rely on ordering between stderr and stdout from two independent FDs as a strict happens-before guarantee.

If strict ordering is required by the protocol, use one event channel with sequence numbers, explicit flush policies, or a single framed writer instead of mixing log and data channels just to see line order.

## 36. Redirecting stdout to a file does not mean the file was published properly

Example:

```bash
producer > report.json
```

The shell can create/truncate `report.json` **before `producer` runs**, even if `producer` fails immediately. Readers can observe an empty or partial file. For critical data:

```text
secure temp creation
  → write to staging
  → confirm process exit and validate schema
  → publish with authorized collision policy
  → cleanup staging
```

Atomic creation of staging does not guarantee atomic publish; cross-volume renames may not be atomic; persistence across power loss still requires sync per filesystem contract. Reviews must inspect the output lifecycle, not just redirection syntax.

## 37. Binary stdout must preserve exact bytes without accidental text conversions

If a CLI emits images, archives, protobufs, or compressed bytes on stdout, a `Write-Output`, `echo`, text decoding, or added newline can corrupt the data.

```text
Binary producer → raw byte pipe → binary consumer
```

In Bash, redirects/pipelines between native commands normally pass bytes, yet inserting `read`/`printf` through shell variables breaks binary transparency. In PowerShell, pipelines are object pipelines and native stdout/redirection behavior depends on version; test byte-for-byte on the target runtime.

Never rely on "it looked right in the terminal" as proof for binary data; compare bytes/hashes using non-sensitive fixtures.

## 38. stdout is not the place to report an error and return status 0

Anti-pattern:

```bash
#!/usr/bin/env bash
if false; then
    printf '{"ok":true}\n'
else
    printf 'ERROR: processing failed\n'
fi
```

This script can exit with status **0** because the final `printf` succeeded, even though `false` intentionally failed. A consumer sees `"ERROR"` text on stdout while the scheduler sees success.

Fix:

```bash
#!/usr/bin/env bash
if false; then
    printf '{"ok":true}\n'
else
    rc=$?
    printf 'stage=process status=failed code=%s\n' "$rc" >&2
    exit "$rc"
fi
```

Errors go to the diagnostic channel and exit status matches. In a real CLI, dependency status codes may need mapping per the script's contract rather than blindly exposing an internal tool's code.

## 39. stderr can also be structured JSON or another format

Some tools emit machine-readable diagnostics on stderr as JSON events. Do not assume stderr is always plain text. Reviews must verify declared schemas on both streams.

Example:

```text
stdout: {"result":"ok"}
stderr: {"event":"warning","code":"CACHE_MISS"}
exit:   0
```

This is valid when clearly documented. However, when wrapping a native tool, never append raw plain-text lines onto a JSON stderr protocol and break collector parsing.

## 40. stderr is diagnostic data and also needs bounded size

A failure can produce megabytes of stack traces or infinite warning loops. CI logs enforce quotas and truncation; buffering all stderr into memory can exhaust test/harness RAM.

Reviews should require:

- Bounded log sizes and collection timeouts.
- Event-style error records with IDs and stage names.
- Filtering/redacting credentials, URL queries, and object dumps.
- Distinguishing diagnostic truncation from application failure.
- Never printing raw terminal control sequences from untrusted input.
- Separate **privileged storage** if full details are genuinely needed.

When logs are truncated, "no errors seen" does not prove the script raised none.

## 41. Color, carriage returns, and terminal control characters

A CLI may output ANSI color codes, `\r` progress spinners, or escape sequences to update lines in place. Useful in terminals, they break schemas when sent into pipes/files.

Depending on the application, reviews should require **disabling color/progress when stdout is not a TTY**, or supporting `--no-color`/`--quiet` flags—without guessing every CLI already has them.

When data originates from users, printing raw control characters also creates *log injection* or UI-spoofing risks. Structured logging must escape control chars and log allowlisted fields.

## 42. stdout/stderr anti-pattern table

| Code or behavior | Contract flaw | Remediation |
|---|---|---|
| `echo debug` before JSON | Diagnostics mixed into stdout | Send to stderr or disable |
| `tool 2>&1` then JSON parse | Error text enters data channel | Keep fd 2 separate |
| `cmd >file 2>&1` used as output API | Data/logs mixed | Separate files/channels by purpose |
| `cmd 2>&1 >file` expecting merge | Wrong FD order | Apply left-to-right redirect order |
| `echo "$binary"` | Drops bytes/NUL, adds newline | Raw stream API |
| `printf "$input"` | Input interpreted as format string | `printf '%s' "$input"` |
| `tee` writes private data to shared file | Creates sensitive copy | Control storage path and permissions |
| Direct write to final output path | Partial output visible | Stage, validate, publish |
| ANSI progress when stdout is a pipe | Breaks consumer parser | Disable progress on non-TTY |
| Unbounded stderr | Truncation/resource exhaustion | Bounded diagnostics |
| Logging raw exceptions/configs | Leaks secrets/PII | Allowlists, restricted details |
| Treating nonempty stderr as test fail | Valid warnings treated as errors | Assert exit status + schema |

## 43. Reviewing the final exit status of a Bash script

Without an explicit `exit N`, Bash normally exits with the status of the last executed command (subject to trap/function rules). Example:

```bash
#!/usr/bin/env bash
false
printf 'done\n'
```

`false` exits nonzero, yet `printf` succeeds so the final status may be 0. This happens often in cleanup/logging: the main job fails, and a trailing `"done"` print accidentally hides the error code.

During code review, locate every `exit`, `return`, `$?`, `if`, `&&`/`||`, and trailing print statement; build a control-flow table: **on each branch, which command determines the final status?**

## 44. Capture `$?` immediately after the checked command

In Bash, `$?` holds the numeric status of the most recently completed command/pipeline. Any subsequent command overwrites it:

```bash
false
rc=$?
printf 'status=%s\n' "$rc" >&2
exit "$rc"
```

This sequence preserves `false`'s original status. Placing `printf` or another assignment/test between `false` and `rc=$?` replaces the captured code.

In real scripts using `set -e`, calling `false` at top level exits immediately before capture; use `if command; then ... else rc=$? ... fi` to handle expected failures explicitly.

## 45. Why is `if ! command; then rc=$?` a trap?

Example:

```bash
if ! false; then
    rc=$?
    printf 'observed=%s\n' "$rc"
fi
```

`!` **negates** the status of `false` in the conditional expression. When the `then` branch runs, `$?` is typically 0, not `false`'s original exit code.

To preserve the real code:

```bash
if false; then
    printf 'operation=ok\n' >&2
else
    rc=$?
    printf 'operation=failed code=%s\n' "$rc" >&2
fi
```

This is a frequent review bug where code appears to handle failure while saving the wrong code.

## 46. `set -e` is not a complete error-handling contract

`set -e` (`errexit`) has numerous contextual exceptions, including `if` conditions, certain pipeline stages, and `&&`/`||` lists. A function containing a failing command can also keep executing when invoked in a context where errexit is suppressed.

```bash
#!/usr/bin/env bash
set -e

do_work() {
    false
    printf 'still reached in some conditional contexts\n'
}

# Not executed in this example:
# if do_work; then
#     printf 'function looks successful\n'
# fi
```

For critical steps, reviews require **explicit status handling at the call site**, not merely adding `set -e` and claiming all errors are caught. Never rely on errexit to replace a cleanup/rollback contract.

## 47. Default Bash pipelines can mask early stage failures

Bash pipeline:

```bash
false | true
printf 'pipeline_status=%s\n' "$?"
```

When `pipefail` is off, pipeline status is normally the **last command's** status, yielding 0 above even though `false` failed.

Enabling Bash `pipefail`:

```bash
set -o pipefail
false | true
rc=$?
printf 'pipeline_status_with_pipefail=%s\n' "$rc"
```

With `pipefail`, a pipeline returns the nonzero status of the rightmost failing command (or 0 if all stages succeed), per Bash semantics. A data-parsing/filtering pipeline can silently drop records if upstream fails while downstream exits 0.

`pipefail` is **not a required option** in every POSIX `sh`; never switch shebang to `/bin/sh` while keeping `set -o pipefail` without checking the target shell.

## 48. Bash `PIPESTATUS` reports each stage's status

When you need to know exactly which stage failed, Bash provides the `PIPESTATUS` array:

```bash
false | true | true
stages=("${PIPESTATUS[@]}")
printf 'stage0=%s stage1=%s stage2=%s\n' "${stages[0]}" "${stages[1]}" "${stages[2]}"
```

The typical result is `stage0=1 stage1=0 stage2=0`. Read `PIPESTATUS` **immediately after the pipeline**, before any other command: `printf`, `echo`, or another assignment updates the shell-recorded array. Copying into `stages` on the very first statement preserves the values for subsequent lines.

`PIPESTATUS` is Bash-specific; scripts requiring POSIX `sh` need another design when per-stage status must be checked.

## 49. Even a logging statement can clobber `PIPESTATUS`

Anti-pattern:

```bash
false | true
printf 'pipeline finished\n' >&2
codes=("${PIPESTATUS[@]}")
```

By the time `codes` is assigned, `PIPESTATUS` reflects the `printf` command, **no longer the original pipeline exit codes**. Fix:

```bash
false | true
codes=("${PIPESTATUS[@]}")
printf 'first=%s last=%s\n' "${codes[0]}" "${codes[1]}" >&2
```

Reviews should check not only whether `pipefail` is enabled, but **exactly when status is captured**. Pipeline tests must correlate each stage's status with stdout/stderr outcomes.

## 50. POSIX sh: when `PIPESTATUS` and `pipefail` are absent

Bash-specific features such as `PIPESTATUS` do not exist in POSIX `sh`. A script targeting `/bin/sh` must not rely on `[[ ... ]]`, array syntax, or `PIPESTATUS` without a compatibility plan.

More portable designs include:

- Avoid chaining critical steps in a pipeline when individual exit codes must be checked.
- Write output to a safe staging file before running the next step, checking each status separately.
- Use a supported helper with an explicit pipeline error-propagation contract.
- When the environment guarantees Bash, declare a Bash shebang and test the shell version.

Do not recommend replacing every pipeline with temp files for sensitive or large data without addressing ownership, ACLs, quotas, and cleanup.

## 51. Command substitution can hide exit status

Consider:

```bash
result="$(false)"
rc=$?
printf 'command_substitution_status=%s\n' "$rc"
```

In a plain assignment, `$?` typically reflects the command substitution's status. Yet mixing in a declaration builtin:

```bash
# EASILY MASKS ERRORS:
# local result="$(false)"
```

can yield status 0 from `local` even though `false` failed.

Clear review/fix inside a Bash function:

```bash
check_value() {
    local result
    if result="$(false)"; then
        printf 'result=%s\n' "$result"
    else
        local rc=$?
        printf 'subcommand_failed=%s\n' "$rc" >&2
        return "$rc"
    fi
}
```

This function is self-contained and not invoked automatically. Rule: **never combine a declaration builtin with command substitution when inspecting the inner command's exit status**.

## 52. `$(...)` can also alter stdout data

Beyond exit status, command substitution **strips trailing newlines** from stdout. Thus:

```bash
content="$(printf 'a\n\n')"
printf 'length=%s\n' "${#content}"
```

does not retain both trailing newlines. When a tool outputs binary bytes, NUL, large payloads, or meaningful trailing newlines, use direct pipes/redirections or byte streams instead of command substitution.

Reviews must check whether **output shape changes** when passing through a shell variable, not only whether the command succeeded.

## 53. Background children: status arrives at `wait`, not at spawn

Bash:

```bash
sleep 1 &
pid=$!
if wait "$pid"; then
    printf 'owned_child=completed\n' >&2
else
    rc=$?
    printf 'owned_child=failed code=%s\n' "$rc" >&2
fi
```

`$!` holds the PID/job most recently started in the background per Bash semantics. Spawning successfully does not prove the child **finished successfully**.

Never use `kill -0` on a long-saved PID as absolute identity proof: PIDs can be reused. Never run bare `wait` without arguments if the shell session holds unrelated background jobs.

## 54. SIGPIPE and exit status 141: an example not to assert rigidly

When a consumer closes a pipe early, the producer can receive SIGPIPE. In Bash on many Unix systems, the reported status may be 141 (=128+13), yet **is not guaranteed to always be 141**: the producer may finish writing before pipe closure or handle EPIPE per its own contract.

```bash
# Observation pattern with dummy data; results can vary by timing:
# producer | head -n 1
```

Reviews must distinguish a consumer intentionally reading one record from a genuine producer failure; blindly enabling `pipefail` can cause a `head -n 1` pipeline to be treated as failing from SIGPIPE even when the intended output succeeded.

## 55. `grep` "no match" is a meaningful status of its own

Across many implementations, `grep` uses:

- 0: at least one match found.
- 1: no match found.
- 2 or other codes: I/O or syntax error depending on implementation.

Example:

```bash
if printf 'alpha\n' | grep -q 'beta'; then
    printf 'match=true\n'
else
    rc=$?
    if (( rc == 1 )); then
        printf 'match=false\n'
    else
        printf 'grep_failed code=%s\n' "$rc" >&2
        exit "$rc"
    fi
fi
```

Do not treat every nonzero exit from `grep` as a "suite crash" when no-match is a valid business outcome. Conversely, do not treat every nonzero code as "no match" and swallow permission or regex syntax errors.

## 56. `&&` and `||` can obscure return status

A common Bash pattern:

```bash
command_a && command_b || command_c
```

If `command_b` fails, `command_c` can execute as a fallback even though `command_a` succeeded. Thus this chain is not fully equivalent to `if A then B else C`.

In reviews, prefer explicit branching:

```bash
if command_a; then
    if command_b; then
        printf 'both succeeded\n' >&2
    else
        rc=$?
        printf 'B failed with %s\n' "$rc" >&2
        exit "$rc"
    fi
else
    rc=$?
    printf 'A failed with %s\n' "$rc" >&2
    exit "$rc"
fi
```

`command_a` and `command_b` are conceptual placeholders, not commands to run. Prefer explicit status mapping and avoid mixing stdout data with diagnostics.

## 57. `trap EXIT` can clobber errors or log to the wrong channel

Safer Bash cleanup captures status at the top of the handler:

```bash
cleanup() {
    local main_rc=$?
    trap - EXIT
    if ! rm -f -- "$temporary_file"; then
        printf 'cleanup_failed=true\n' >&2
        if (( main_rc == 0 )); then main_rc=70; fi
    fi
    exit "$main_rc"
}
```

This is a **structural pattern**: use only once `temporary_file` has been created and verified as owned by the job, with the trap registered at the right moment. Never apply to arbitrary paths or production files.

Reviews must ask: if main exits nonzero and cleanup succeeds, does the script still return nonzero? If main succeeds and critical cleanup fails, what is the exit status? Is cleanup failure logged and is orphan recovery present?

## 58. Shell redirection can fail before the program starts

```bash
tool > /restricted/path/output.txt
```

If the shell cannot open the output file, `tool` may **never even start**. The exit status reflects the shell redirection failure, not an error code from `tool`.

Similarly, `tool < missing-file` can fail at stdin open time. Reviews must separate:

- Dependency failed to start due to path/permissions.
- Tool started and returned an error.
- Tool started and succeeded yet emitted invalid output schema.
- Stale output file from a prior run mistaken for fresh output.

Avoid writing outputs to fixed shared paths during tests. Use a privately provisioned workspace and verify output freshness.

## 59. Timeout: "wait expired" does not guarantee the child stopped

A wrapper or API might **return due to a wait timeout** while the native child keeps running and writing to stdout/files.

Semantics to distinguish:

| Tool/API | What is the timeout? | Effect on child |
|---|---|---|
| GNU `timeout` | Execution limit via wrapper | Normally sends signal per options |
| Bash `wait` | Waits for child | No portable built-in deadline |
| PowerShell `Wait-Job -Timeout` | Stops waiting after N seconds | Does not automatically stop the job |
| .NET `Process.WaitForExit(ms)` | Wait limit | Does not automatically kill |
| Python `subprocess.run(timeout=)` | Wait/communicate limit | Kills and waits direct child per API |
| Python `Popen.communicate(timeout=)` | I/O wait limit | Caller must terminate/kill and reap |
| Node timer/AbortSignal | Caller/API/version-dependent | No guarantee for descendants |

A proper status review checks that **the child actually stopped/was reaped** and partial output is never published, rather than merely logging `timed_out=true`.

## 60. Shell exit codes should be paired with output validation

Even when exit status is 0, output can still be schema-invalid or unexpectedly empty. Reviews need two assertion layers:

```text
process_status == expected_status
AND
stdout_matches_schema_or_expected_absence
AND
stderr_matches_diagnostic_contract
AND
no_unexpected_side_effects
```

Never use `exit=0` as sole proof for a JSON-producing tool. Conversely, on nonzero exit, consumers must not parse partial JSON as valid results unless the contract explicitly supports streaming partial results.

## 61. PowerShell pipelines are not Bash byte pipelines

In PowerShell, pipelines primarily pass **.NET objects**, not just text byte lines. Example:

```powershell
Get-Item -LiteralPath . | Select-Object -Property Name, FullName
```

Commands emit objects carrying properties; the formatting system renders text only when displayed on a terminal. An object formatted nicely on console does not mean stdout satisfies a **JSON/CSV text contract** for a native consumer.

Bash `grep`/`awk`/`cat` normally read byte/text streams from pipelines. PowerShell cmdlets involve parameter binding and object processing, so review **types, enumeration, serialization, formatting, and error streams** before treating them as a data CLI.

## 62. PowerShell streams and their numbers

| Stream | Number | Contents |
|---|---:|---|
| Success | 1 | Objects/data |
| Error | 2 | ErrorRecords |
| Warning | 3 | Warnings |
| Verbose | 4 | Verbose messages |
| Debug | 5 | Debug messages |
| Information | 6 | Information records (PowerShell 5+) |
| Progress | Not a standard numbered redirect stream 1–6 | Host progress records |

PowerShell redirections use numbers like `2>`, `3>`, `4>`, `5>`, `6>`, `*>`, and `2>&1` under PowerShell rules. **Do not mechanically map Bash file-descriptor semantics onto PowerShell's object/error pipeline.**

In code review, identify which stream each message goes to and how the host/runner renders it. Separate streams do not guarantee every log collector stores them separately.

## 63. `Write-Output`, `Write-Error`, and `Write-Warning` are different contracts

```powershell
Write-Output 'DATA:ok'
Write-Warning 'CACHE_MISS'
Write-Error 'INPUT_INVALID' -ErrorAction Continue
```

`Write-Output` sends data to the success pipeline; `Write-Warning` and `Write-Error` use their respective streams. Yet seeing `Write-Error` does not imply every PowerShell invocation automatically returns a nonzero numeric exit code to an external process.

`Write-Error` produces a **non-terminating error** by default. For a batch CLI, explicitly define error reporting and exit codes for the host/process, rather than just emitting an error line.

## 64. PowerShell `try/catch` does not automatically catch every non-terminating error

Example with a nonexistent dummy filename:

```powershell
try {
    Get-Content -LiteralPath './__no_such_lab_file__.txt' -ErrorAction Stop | Out-Null
    Write-Output 'unexpected success'
}
catch {
    Write-Error 'stage=load status=failed' -ErrorAction Continue
}
```

`-ErrorAction Stop` promotes certain cmdlet non-terminating errors to terminating errors so `catch` receives them. In the snippet, only a chosen diagnostic is emitted; never dump `$_`, full stacks, or secret configs.

Even so, **emitting `Write-Error` inside `catch` is not an exit contract** for an executable script called from CI. If the script must report numeric failure, call `exit N` per the application contract or throw/handle at the right boundary.

## 65. `$?` and `$LASTEXITCODE` in PowerShell

| Variable | Type/source | Common mistake |
|---|---|---|
| `$?` | Boolean success of most recent PowerShell operation | Mistaken for Unix numeric exit status |
| `$LASTEXITCODE` | Numeric code of most recent native process/script per PS semantics | Reading stale value after a cmdlet that did not update it |
| `$Error` | Collection of error records in session | Dumping all records and leaking data |
| `$ErrorActionPreference` | Policy for handling non-terminating errors | Assuming identical behavior across all native commands/versions |

Clarifying example:

```powershell
# After a verified native executable:
# & $trustedTool '--check'
# $nativeCode = $LASTEXITCODE
# if ($nativeCode -ne 0) {
#     Write-Error "stage=check code=$nativeCode" -ErrorAction Continue
#     exit $nativeCode
# }
```

Capture `$LASTEXITCODE` **immediately after the native invocation**, before calling other cmdlets. Never use PowerShell `$?` as if it were Bash's numeric `$?`.

## 66. PowerShell: when a CLI needs to return a numeric exit code

A `.ps1` file acting as a CLI can define:

```powershell
param([ValidateSet('ok', 'fail')][string] $Mode = 'ok')

if ($Mode -eq 'fail') {
    [Console]::Error.WriteLine('stage=validate status=failed')
    exit 2
}

[Console]::Out.WriteLine('{"ok":true}')
exit 0
```

This uses `[Console]::Out` and `[Console]::Error` as **text streams** to illustrate a CLI host process, rather than emitting PowerShell objects to a runspace consumer. Running via a separate launcher (`pwsh -NoProfile -File script.ps1 ...` or Windows PowerShell equivalent) lets the parent observe the process exit code.

If dot-sourced or run in an interactive session, `exit` can close the shell/process scope depending on context; **never dot-source CLI samples into your active working terminal**. Test in a separate process.

## 67. PowerShell pipeline objects can be enumerated

In PowerShell, `Write-Output` can unroll collection elements onto the pipeline per cmdlet semantics. A function returning an array can accidentally send multiple objects downstream instead of one object.

```powershell
$items = @(1, 2, 3)
Write-Output $items
```

Reviews must clarify whether the output contract is **one array** or **three records**. When the consumer expects JSON, serialize at the boundary:

```powershell
$payload = [pscustomobject]@{
    items = @(1, 2, 3)
}
$payload | ConvertTo-Json -Compress -Depth 3
```

`ConvertTo-Json` produces JSON **text**. Formatting cmdlets like `Format-Table` produce formatting objects in the PowerShell pipeline and must never be fed straight into serialized API responses.

## 68. Object pipelines into native processes require explicit encoding awareness

PowerShell converts objects to text when piping into a native executable's stdin. Versions differ on `$OutputEncoding`, newlines, encoding, and redirection rules.

```text
PowerShell objects
  → conversion/format to text
  → encoding into native stdin bytes
  → native tool parses those bytes
```

Thus a pipeline working on PowerShell 7+ may emit different bytes on Windows PowerShell 5.1. Tests should include **Vietnamese text, CRLF/LF, NUL bytes if binary, and trailing-newline fixtures**, comparing actual output on the target runtime.

For raw binary, prefer byte-stream APIs/`System.IO.Stream` or verified native-to-native pipes; never insert `Out-String` casually.

## 69. PowerShell stdin from files/pipes and line-by-line reading

In a PowerShell script launched to receive **data on standard input**, text can be read via .NET Console:

```powershell
while ($true) {
    $line = [Console]::In.ReadLine()
    if ($null -eq $line) { break }
    [Console]::Error.WriteLine("read_line_length=$($line.Length)")
}
```

`ReadLine()` returns `$null` at EOF, while an empty line is `''` and still gets processed. This is a **text parser** that strips line terminators and is not binary passthrough. The code logs only length, never raw text.

How PowerShell is invoked matters greatly: `pwsh -File script.ps1` differs from `pwsh -Command -` (where stdin can be read as script commands by the interpreter) and from `-Command`/`-EncodedCommand`. **Never run one invocation mode and assume stdin behaves as data across all launcher modes.**

## 70. PowerShell redirection and version-dependent encoding

Practical differences to review:

- Windows PowerShell 5.1 uses different default encodings than PowerShell 7+ in several cmdlets and redirections.
- `>`/`Out-File` in older Windows PowerShell can write UTF-16LE, whereas PowerShell 7+ normally defaults to UTF-8 without BOM for text output.
- PowerShell 7.4 added improvements preserving raw byte streams from native stdout when redirecting to files in supported paths.
- `2>&1` in PowerShell handles ErrorRecords/object streams and should not be assumed byte-for-byte identical to Bash.
- Host rendering/formatting can inject layout changes when output consists of objects.

**Tests must record exact `$PSVersionTable.PSVersion` and OS**, not merely "PowerShell". For portability, specify encodings explicitly when writing files and inspect bytes on both Windows PowerShell 5.1 and PowerShell 7+ if both are supported.

## 71. PowerShell: passing objects while keeping diagnostics separate

```powershell
function Convert-SafeRecord {
    param(
        [Parameter(ValueFromPipeline)]
        [string] $InputObject
    )
    process {
        Write-Verbose 'stage=convert state=processing'
        [pscustomobject]@{
            length = $InputObject.Length
        }
    }
}

'abc' | Convert-SafeRecord | ConvertTo-Json -Compress
```

Given input `abc`, stdout is expected to be a JSON object with `length` equal to 3. `Write-Verbose` is not success output by default and appears only if the caller enables `-Verbose`.

Reviews must still check that no function accidentally emits extra objects or logs raw secrets to verbose/debug streams; a CLI wrapping this function must explicitly handle **empty input, parse errors, and exit codes** at the outer boundary.

## 72. `Write-Host` is not a substitute stdout contract

`Write-Host` targets host-facing output. In modern PowerShell versions it connects to the information stream, yet lacks `Write-Output`'s pipeline semantics.

```powershell
Write-Host 'status=started'
Write-Output '{"ok":true}'
```

In a host or CI runner, both may appear in the console log. Thus `Write-Host` does not guarantee "this message will never be captured", nor should host-facing progress pollute a CLI data protocol.

When exact native process stdout/stderr separation is required, use `[Console]::Out`/`[Console]::Error` or an appropriate stream API and test **from the parent process**.

## 73. PowerShell `*>` and stream merging can break data protocols

PowerShell redirection `*>` captures multiple streams into one file. This serves **combined diagnostics**, not automatic JSON response formatting.

```powershell
# PATTERN THAT EASILY BREAKS API OUTPUT:
# & ./script.ps1 *> combined.log
```

If the script writes JSON success, warnings, errors, or verbose records across streams, `combined.log` mixes data and diagnostics. When two separate files are needed, choose success/error redirections per contract while verifying streams 3–6 and native child semantics on the exact PowerShell version.

Never pass a combined output file into `ConvertFrom-Json` without ensuring it contains strictly JSON.

## 74. PowerShell native stderr and cmdlet errors differ

A native tool writing bytes to stderr does not automatically raise a PowerShell `ErrorRecord` with the same semantics as `Write-Error`. Behavior varies across Windows PowerShell 5.1, PowerShell 7.x, and native-command error handling settings.

Reviews should not assume seeing `ERROR` on stderr means PowerShell's `catch` triggered. Capture the **numeric native exit code**, inspect error data, and map to terminating exceptions or wrapper exit codes per contract.

## 75. A PowerShell CLI can succeed yet emit the wrong format

A script returning `[pscustomobject]` that the host formats as a table:

```powershell
[pscustomobject]@{
    Id = 12
    Name = 'demo'
}
```

looks neat in a terminal yet is **not JSON bytes** for a Linux consumer. If the contract expects a JSON document, serialize explicitly:

```powershell
[pscustomobject]@{
    Id = 12
    Name = 'demo'
} | ConvertTo-Json -Compress
```

Tests must go beyond matching terminal text to verify consumer parsing succeeds and field types/encodings match.

## 76. Matrix of PowerShell errors to spot

| Indicator | Cause | Review direction |
|---|---|---|
| `Write-Error` prints error yet process exits 0 | Non-terminating error / unmapped exit | Explicit boundary status |
| `try/catch` skipped | Cmdlet error is non-terminating | `-ErrorAction Stop` where appropriate |
| `$LASTEXITCODE` is stale | No new native invocation ran | Capture immediately after tool |
| `$?` compared numerically | Different from Bash status model | Keep Boolean and native code separate |
| Output object renders as table | Data not serialized | `ConvertTo-Json`/CSV contract |
| Native stdin receives garbled chars | Text encoding mismatch | Test exact bytes on target version |
| `*>` file mixes warnings/errors/data | Merged streams | Keep data channel separate |
| Transcript/log contains secrets | Unfiltered logging | Allowlist, scope, ACLs |
| `Wait-Job -Timeout` leaves job running | Only stops waiting | Stop/confirm owned job |
| `Remove-Item -Path` matches multiple paths | Wildcard expansion | `-LiteralPath` and ownership |

## 77. CMD/batch has its own syntax and status model

In Windows CMD/batch:

- `%ERRORLEVEL%` is commonly used to read the numeric return code of the latest command.
- `exit /b N` exits a batch script/subroutine with code N without closing the entire terminal when called from another batch file.
- `1>file`/`2>file`/`2>&1` perform stdout/stderr redirection per CMD parsing.
- `@echo off` suppresses echoing command lines in batch execution, without stopping native tools from printing stdout/stderr.
- `set /p` reads text input per CMD semantics and is not a binary stream parser.
- `for /f` performs parsing/tokenization and does not preserve every line/byte like a clean filter by default.

Never copy Bash `set -euo pipefail` into a `.cmd` file. To review portability, identify the exact interpreter: `cmd.exe`, PowerShell, or Bash.

## 78. CMD: returning exit codes with `exit /b`

A self-contained batch file generating a dummy status only:

```bat
@echo off
setlocal
cmd /c exit /b 7
set "rc=%ERRORLEVEL%"
1>&2 echo stage=demo exit_code=%rc%
exit /b %rc%
```

Inside a batch file, `cmd /c exit /b 7` launches a CMD child intentionally returning 7; status is saved immediately before diagnostic commands can alter the return code. `1>&2 echo` writes to descriptor 2.

This is a code-observation example touching no files or services. Another shell/caller must read the batch's **process exit status**, not parse `"exit_code=7"` text as truth.

## 79. CMD: `if errorlevel N` is not an equality check with N

In CMD:

```bat
@echo off
cmd /c exit /b 7
if errorlevel 1 echo last-command-failed-or-at-least-one
```

`if errorlevel 1` tests whether `ERRORLEVEL` is **greater than or equal to 1**, not equal to 1. To distinguish exact codes, capture the code and compare using appropriate CMD syntax.

In batch files with parenthesized blocks, `%VAR%` is typically expanded **when the whole block is parsed**, before inner commands execute. An `echo %ERRORLEVEL%` inside the same block can print a stale value instead of the preceding command's status.

CMD reviews must inspect both **parse-time expansion** and `setlocal EnableDelayedExpansion` where used, remembering delayed expansion alters data containing `!`. Never turn it on blindly for untrusted input.

## 80. CMD: stdout/stderr redirection and order

```bat
@echo off
echo DATA
1>&2 echo diagnostic message
```

The first line writes to stdout, the second sends diagnostics to stderr per CMD. With:

```text
my-job.cmd 1>data.txt 2>errors.txt
my-job.cmd 1>combined.txt 2>&1
my-job.cmd 2>&1 1>data.txt
```

redirection order determines destination, following the same descriptor-duplication principle. Never mix `cmd.exe` syntax with PowerShell `Write-Error`.

During reviews, inspect resulting files **only in a test directory**, never overwriting production files through fixed names like `data.txt`.

## 81. CMD `for /f` does not preserve full stdin text

`for /f` in batch scripts parses text lines using default rules for blank lines, delimiters, and comment prefixes. A batch snippet using:

```bat
@echo off
for /f %%A in ('echo hello world') do echo %%A
```

is not a raw stdin passthrough. Inside batch files, loop variables use `%%A`; at interactive CMD prompts, syntax differs (`%A`).

If the contract requires processing all bytes or preserving whitespace/newlines, pick a CLI/runtime with proper stream APIs instead of forcing `for /f` to act as a binary parser.

## 82. CMD, code pages, and Unicode

Windows console code pages, `.cmd` file encodings, native processes, and redirections affect Vietnamese text transmission. `chcp` switches active code pages in some contexts yet does not force every application to read/write UTF-8 cleanly.

Reviews should not demand changing the **global** code page to fix a single test; instead define the runtime/encoding contract and test end-to-end on real Windows.

If a pipeline combines Windows CMD, PowerShell, and Bash in WSL/Git Bash, verify **every encoding boundary**; looking right in a terminal does not prove file/memory bytes are intact.

## 83. Comparison table: Bash, PowerShell, and CMD

| Need | Bash | PowerShell | CMD |
|---|---|---|---|
| Print data | `printf '%s\n'` | `Write-Output` or `Console.Out` for text CLIs | `echo` |
| Print diagnostics | `printf ... >&2` | `Write-Error`/`Console.Error` per contract | `1>&2 echo` |
| Read native status | `$?` right after command | `$LASTEXITCODE` | `%ERRORLEVEL%` |
| Check success | Numeric 0 | Boolean `$?` or native code | `if errorlevel` threshold |
| Redirect stdout | `>` | `>` with PS serialization semantics | `1>` |
| Redirect stderr | `2>` | `2>` PS/native error stream per version | `2>` |
| Merge streams | `2>&1` | `2>&1` with differing object semantics | `2>&1` |
| Pipeline | Bytes/text between processes | .NET objects between cmdlets | Text/byte process pipes via CMD |
| Read stdin by line | `IFS= read -r` | `Console.In.ReadLine` or pipeline binding | `set /p`/`for /f` (limited) |
| Exit with code | `exit N` | `exit N` at script/process boundary | `exit /b N` |

This table is a **review reference**, not a substitute for version-specific docs. Whenever a codebase mixes Bash and PowerShell, test **interfaces at process boundaries** rather than assuming objects/bytes carry over unchanged.

## 84. Script wrappers must preserve inner executable status

An error-prone wrapper:

```text
run native CLI
print friendly message
return success because print succeeded
```

Review questions:

- Is native status captured **before calling the next command**?
- If the native tool's stderr contains secrets, does the wrapper accidentally `tee` everything?
- When the native child fails, does the wrapper still print `"success"`?
- If the tool fails to start due to PATH/permissions, is spawn failure distinguished?
- On timeout, can the child keep running after the wrapper exits?
- Is the tool's stdout schema preserved without injected progress lines?

A proper wrapper does not have to pass every raw code unchanged: it may map codes per its API contract, yet **must never silently turn failure into success**.

## 85. Distinguish process launcher errors from script errors

When invoking a tool, failure layers include:

| Layer | Example | Evidence |
|---|---|---|
| Lookup | Executable not found on PATH | Command-not-found/exception before process |
| Permission | Lacks execute permission on binary | OS/shell spawn error |
| Syntax | Shell parser rejects command | Parser error, logic never runs |
| Input | Data fails schema/encoding | Application diagnostic and exit code |
| Runtime | Tool exception/native failure | Nonzero/exception/partial output |
| I/O redirection | Cannot open file/pipe | Shell/host I/O error |
| Timeout/cancel | Only stops waiting vs stops process | Deadline event, process state |
| Publish | Tool finishes yet output uncommitted | File/checksum/transaction state |

Reviews should separate these layers before saying "the script failed": a PATH or redirection error can happen **before the script body begins**, whereas a post-publish crash requires entirely different handling.

## 86. Do not rely on grepping `"error"` as sole status detector

A log grep like:

```bash
# ILLUSTRATES an anti-pattern only:
# command 2>&1 | grep -i error
```

can misclassify when:

- A warning contains the word `"error"` even though the job succeeded.
- A real error omits that keyword.
- Logs appear in another language or locale.
- Output is binary or structured JSON.
- Pipeline status of the command is masked by `grep`.
- Failure occurs before the command starts and bypasses the pipeline.

Use **contracted exit codes + schema validation + structured error event codes** rather than heuristics on free-form text.

## 87. Practice 1 — writing a contract for a realistic filter

Suppose we review a CLI named `review_filter.sh` with contract:

| Element | Specification |
|---|---|
| Input | UTF-8 text via stdin, one record per line |
| Missing final newline | Still process the final record |
| Blank line | One record of length 0 |
| String `INVALID` | Data error, report on stderr, status 2 |
| Stdout | NDJSON: each valid record becomes one JSON object |
| Stderr | Event `event=complete` or `event=input_invalid`, never print raw record |
| Empty input | Empty stdout, stderr reports 0 records, exit 0 |
| Exit codes | 0 success, 2 invalid data, 64 invocation/setup error; I/O failure per shell |
| Binary input | **Unsupported**, reject/separate contract when NUL bytes present |
| Mid-stream error | Earlier streamed records may already appear |

This is a **streaming contract**, not all-or-nothing. Consumers must verify exit status before publishing the final dataset, or use staging if atomic publication is required.

## 88. Practice 2 — complete reviewable Bash filter

In a learner-owned practice directory, create `review_filter.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# != 0 )); then
    printf 'event=usage_error\n' >&2
    exit 64
fi
if [[ -t 0 ]]; then
    printf 'event=stdin_requires_redirection\n' >&2
    exit 64
fi

count=0
while IFS= read -r line || [[ -n "$line" ]]; do
    if [[ "$line" == 'INVALID' ]]; then
        printf 'event=input_invalid record=%s\n' "$((count + 1))" >&2
        exit 2
    fi
    count=$((count + 1))
    printf '{"index":%d,"characters":%d}\n' "$count" "${#line}"
done

printf 'event=complete records=%d\n' "$count" >&2
```

**Stated limitations:** `${#line}` measures string length per Bash/locale, not guaranteed UTF-8 byte count or grapheme clusters. The tool declares a **character-count-style metric** for text data and must not be used to compute UTF-8 byte sizes. For content containing NUL/binary, Bash `read`/shell variables do not preserve exact bytes; the input contract excludes those cases.

`set -euo pipefail` catches some errors, yet **does not replace distinguishing stdin read errors from EOF** or schema errors. Production code needs record size limits and a streaming parser differentiating I/O failures via runtime APIs.

## 89. Why doesn't the Bash filter print raw input to stderr?

On seeing `INVALID`, the filter logs only `event=input_invalid record=N`. It does not print the full line, customer path, or token. This is an intentional review choice:

- Sufficient to know which record triggered the error.
- Avoids dumping sensitive data into job logs.
- Stdout still contains strictly NDJSON of valid records processed prior to the error.
- Code 2 informs the parent the dataset is incomplete.
- If a consumer requires all-or-nothing, it must buffer/stage outside the filter before publishing.

When testing, use `INVALID` as a **dummy lab-only string**; never feed production data into logs.

## 90. Practice 3 — checking stdout/stderr/exit using separate files

To test a JSON Lines CLI, inspecting terminal output alone is insufficient. An illustrative Bash invocation:

```bash
printf 'aa\nbbb\n' | bash ./review_filter.sh > stdout.ndjson 2> stderr.log
rc=$?
printf 'observed_exit=%s\n' "$rc"
```

When run for real, both destination files are created/truncated in cwd; run inside a test directory without overwriting important files. Expected stdout:

```json
{"index":1,"characters":2}
{"index":2,"characters":3}
```

Stderr:

```text
event=complete records=2
```

Exit code: 0. Never append a `"success"` line onto stdout just to show a human the script finished.

## 91. Practice 4 — building a Bash harness with an isolated test directory

Create `verify_filter.sh` in the exercise directory:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

root="${TMPDIR:-/tmp}"
[[ "$root" = /* && -d "$root" && -w "$root" ]] || exit 73
workdir="$(mktemp -d "${root%/}/review-stream.XXXXXXXX")" || exit 73

cleanup() {
    local main_rc=$?
    local failed=0
    trap - EXIT
    if ! rm -f -- "$workdir/input.txt" "$workdir/out.txt" \
            "$workdir/err.txt" "$workdir/expected.txt"; then
        failed=1
    fi
    if ! rmdir -- "$workdir"; then
        failed=1
    fi
    if (( failed != 0 && main_rc == 0 )); then main_rc=70; fi
    exit "$main_rc"
}
trap cleanup EXIT

assert_output() {
    if ! cmp -s -- "$workdir/out.txt" "$workdir/expected.txt"; then
        printf 'FAIL: stdout content mismatch\n' >&2
        exit 1
    fi
}

printf 'aa\nbbb\n' > "$workdir/input.txt"
bash ./review_filter.sh < "$workdir/input.txt" \
    > "$workdir/out.txt" 2> "$workdir/err.txt"

printf '{"index":1,"characters":2}\n{"index":2,"characters":3}\n' \
    > "$workdir/expected.txt"
assert_output
grep -Fxq 'event=complete records=2' "$workdir/err.txt"
printf 'PASS: success case\n'

printf 'aa\nINVALID\n' > "$workdir/input.txt"
if bash ./review_filter.sh < "$workdir/input.txt" \
    > "$workdir/out.txt" 2> "$workdir/err.txt"; then
    printf 'FAIL: invalid input returned 0\n' >&2
    exit 1
else
    observed=$?
fi
[[ "$observed" -eq 2 ]]
printf '{"index":1,"characters":2}\n' > "$workdir/expected.txt"
assert_output
grep -Fxq 'event=input_invalid record=2' "$workdir/err.txt"
printf 'PASS: failure status + partial stdout contract\n'

printf 'last' > "$workdir/input.txt"
bash ./review_filter.sh < "$workdir/input.txt" \
    > "$workdir/out.txt" 2> "$workdir/err.txt"
printf '{"index":1,"characters":4}\n' > "$workdir/expected.txt"
assert_output
grep -Fxq 'event=complete records=1' "$workdir/err.txt"
printf 'PASS: final line without newline\n'

: > "$workdir/input.txt"
bash ./review_filter.sh < "$workdir/input.txt" \
    > "$workdir/out.txt" 2> "$workdir/err.txt"
[[ ! -s "$workdir/out.txt" ]]
grep -Fxq 'event=complete records=0' "$workdir/err.txt"
printf 'PASS: empty input\n'
```

The harness only creates, reads, and removes `input.txt`, `out.txt`, `err.txt`, and `expected.txt` **inside the fresh directory provisioned by `mktemp -d`**. It never deletes the temp root or other files. When an assertion fails, the `EXIT` handler removes only those known files and preserves the main failure status.

Dependencies: Bash, `mktemp`, `cmp`, `grep`, `rm`, and `rmdir` per the test machine's implementations. **Do not execute automated script steps during STEP 4 lesson authoring**; learners or later QA stages can verify when authorized.

## 92. Practice 5 — reading harness results properly

From a Bash terminal inside the directory holding **both scripts**:

```bash
bash ./verify_filter.sh
rc=$?
printf 'harness_status=%s\n' "$rc"
```

In an environment meeting dependencies and contract, expected output is:

```text
PASS: success case
PASS: failure status + partial stdout contract
PASS: final line without newline
PASS: empty input
harness_status=0
```

If an assertion fails, `set -e` makes the harness exit nonzero while registered cleanup runs. Never patch failures by appending `|| true`, as that masks bugs. Reviews require **capturing input case, separate stdout/stderr, and expected/observed status** for the test environment.

## 93. Practice 6 — change one line to reproduce stdout/stderr mixing

In a **copy of the lab script**, replace:

```bash
printf 'event=complete records=%d\n' "$count" >&2
```

with:

```bash
printf 'event=complete records=%d\n' "$count"
```

The harness expects stdout to hold strictly NDJSON and catches the **stdout mismatch**. The diagnostic line may look fine in a terminal yet breaks the consumer's contract.

**Never edit production scripts** for this exercise. This simple fault injection proves why full stdout bytes must be asserted instead of checking exit status 0 alone.

## 94. Practice 7 — deliberately dropping an exit code

A common anti-pattern:

```bash
# BAD PATTERN for learner review, do not put in the main script:
# if invalid_input; then
#     printf 'error\n' >&2
# fi
# printf 'done\n'
```

When `invalid_input` fails yet the script ends with a succeeding `printf 'done\n'`, the status can be 0. In the correct `review_filter.sh`, the `INVALID` branch runs `exit 2` before printing `event=complete`.

**Exercise:** modify a copy to introduce the bug "omit `exit 2` on the INVALID branch" and predict the harness outcome: status 0 or altered output, false success event, and assertions must FAIL. This proves **exit codes are an API**, not decoration.

## 95. Practice 8 — using Vietnamese data to check measurement units

```bash
printf 'đ\n' | bash ./review_filter.sh
```

In a typical UTF-8 locale, Bash `${#line}` counts characters per locale rather than UTF-8 bytes; the character `đ` takes multiple bytes. Therefore the `characters` field in the lab must not be renamed to `bytes`.

**Review lesson:** if the real business contract demands input byte count, propose replacing the implementation with a verifiable byte API or measuring bytes before text decoding. Never relabel a metric while the code counts a different unit.

## 96. Practice 9 — inspecting per-stage pipeline status

In Bash:

```bash
false | true | true
codes=("${PIPESTATUS[@]}")
printf 'codes=%s,%s,%s\n' "${codes[0]}" "${codes[1]}" "${codes[2]}"
```

Illustrative result: `codes=1,0,0`. If a reviewer inserts `echo "debug"` between the pipeline and `codes=...`, the array will no longer reflect the three pipeline stages.

This uses only builtins without touching files. When real pipelines handle secrets or customer data, never enable `set -x` to log raw arguments; selectively capture status and stage IDs.

## 97. Practice 10 — proving stderr does not imply nonzero exit

A dummy Bash child:

```bash
bash -c 'printf "warning: cache unavailable\n" >&2; exit 0'
rc=$?
printf 'exit=%s\n' "$rc"
```

Result produces a warning on stderr yet `exit=0`. Reviews cannot impose an "empty stderr" rule on every command. Only if the application's own contract forbids warnings does nonempty stderr become a dedicated failure check.

## 98. Practice 11 — testing partial stdout failure and avoiding premature publish

Given input:

```text
aa
INVALID
```

the script emits the JSON object for `aa`, then hits `INVALID` and exits 2. A streaming consumer reading before knowing exit status will already have received the first record.

**Exercise:** if the system requires all-or-nothing, design a wrapper:

```text
create private staging safely
run filter with stdin fixture, stdout to staging, stderr to restricted log
wait for process completion and capture exit status
if exit=0: validate full staged NDJSON
if validated: publish with approved collision/idempotency policy
else: discard staging, do not publish
cleanup owned temp resources
```

This is a paper design; do not modify production reports. **Never** conclude `set -e` alone is enough: partial bytes were already written before the failure, and consumers may already have read them.

## 99. Practice 12 — PowerShell CLI using text stdin/stdout/stderr

In the exercise directory, create `review_filter.ps1`:

```powershell
param(
    [ValidateSet('ok','fail')][string] $Mode = 'ok'
)

try {
    $count = 0
    while ($true) {
        $line = [Console]::In.ReadLine()
        if ($null -eq $line) { break }
        if ($line -ceq 'INVALID' -or $Mode -eq 'fail') {
            [Console]::Error.WriteLine("event=invalid record=$($count + 1)")
            exit 2
        }

        $count++
        $record = [pscustomobject]@{
            index = $count
            string_units = $line.Length
        }
        [Console]::Out.WriteLine(
            (ConvertTo-Json -InputObject $record -Compress)
        )
    }

    [Console]::Error.WriteLine("event=complete records=$count")
    exit 0
}
catch {
    [Console]::Error.WriteLine('event=processing_exception')
    exit 3
}
```

This example is a **text CLI** run via a dedicated PowerShell process with standard streams (such as `pwsh -NoProfile -File ...`), not a function returning objects through a runspace. `ReadLine()` returns `$null` at EOF, while blank lines are `''`. The `string_units` metric represents .NET `String.Length` UTF-16 code units, **not UTF-8 bytes or grapheme counts**.

In PowerShell ISE, embedded hosts, or launcher modes reading commands from stdin, `Console.In` may behave differently; test on the target runtime/host before assuming portability.

## 100. Practice 13 — comparing JSON by schema instead of field order

Input:

```text
aa
bbb
```

Contract for the PowerShell CLI:

```text
stdout record 1: JSON object with index=1, string_units=2
stdout record 2: JSON object with index=2, string_units=3
stderr: event=complete records=2
exit: 0
```

If JSON serialization reorders properties while preserving values, **do not treat it as a bug** when the API contract specifies semantic JSON only. Parse each NDJSON line in tests and assert types, counts, values, stderr, and exit code.

If byte-identical output between Bash and PowerShell is required, align encoding, newlines, field names, string-length definitions, and serialization. Specifically, Bash `${#line}` may count locale characters whereas PowerShell `$line.Length` counts UTF-16 units.

## 101. Practice 14 — native status must not be replaced by `$?` after a cmdlet

PowerShell anti-pattern:

```powershell
# DO NOT DO THIS:
# & $nativeTool '--check'
# Write-Output 'done'
# if ($?) { exit 0 }
```

Here `$?` reflects the most recent PowerShell operation, not the numeric native status. Review fix:

```powershell
# Structural skeleton with verified executable:
# & $nativeTool '--check'
# $code = $LASTEXITCODE
# if ($code -ne 0) {
#     [Console]::Error.WriteLine("event=tool_failed exit=$code")
#     exit $code
# }
# [Console]::Out.WriteLine('{"ok":true}')
# exit 0
```

For a **cmdlet** rather than an executable, use PowerShell error handling such as `-ErrorAction Stop`/terminating exceptions and map to exit status at the outer boundary; `$LASTEXITCODE` can be stale on cmdlet failures.

## 102. Practice 15 — CMD status can be verified externally

Create `review_status.cmd`:

```bat
@echo off
setlocal
cmd /c exit /b 9
set "rc=%ERRORLEVEL%"
if "%rc%"=="9" (
  1>&2 echo event=synthetic_failure code=9
)
exit /b %rc%
```

A caller can verify process status 9 and the corresponding stderr event. Do not swap `cmd /c exit /b 9` for a production process just to run this check.

In CMD, `%VAR%` inside a `(...)` block can expand at **block parse time**, not immediately before each statement; this example intentionally captures `rc` outside the block to preserve the code.

## 103. Practice 16 — writing a comment for mixed stdout and lost status

Bash snippet:

```bash
#!/usr/bin/env bash
printf 'starting\n'
if false; then
    printf '{"ok":true}\n'
else
    printf 'failed\n'
fi
```

The reviewer should state:

- **Reproduction input:** none required; builtin `false` always returns nonzero.
- **Evidence:** stdout contains plain-text diagnostics instead of JSON; final status is normally 0 because `printf` succeeds.
- **Impact:** JSON consumers fail to parse; schedulers can record false success.
- **Fix:** move diagnostics to stderr, capture/set failure codes per contract, and do not emit fake JSON success.
- **Test:** assert stdout format, stderr diagnostics, and exit status.

## 104. Practice 17 — pipeline masking failure twice

Snippet:

```bash
#!/usr/bin/env bash
false | cat
printf 'processed\n'
```

By default, the pipeline takes `cat`'s status, which can be 0; the final `printf` also succeeds. Reviewers must point out both places where status is lost.

In Bash, `pipefail` **paired with immediate post-pipeline status handling** solves the first loss; adding `set -o pipefail` while still unconditionally printing the trailing message is insufficient. In POSIX `sh`, use a portable design to capture upstream status. Test synthetic upstream failures expecting nonzero wrapper exit and no false success on stdout.

## 105. Diagnostic matrix for stdin, stdout, stderr, and exit codes

| Review symptom | Common root cause | Evidence/remediation |
|---|---|---|
| JSON parser rejects unexpected char at start | Script prints progress to stdout | Data only on stdout |
| JSON parser errors at end of file | Script prints `"done"` after output | Move diagnostics to stderr |
| Empty stdout despite script reporting OK | Nothing printed or wrong redirect | Inspect FD 1 and schema |
| Stderr has warning yet exit 0 | Tool permits warnings | Do not treat nonempty stderr as failure by default |
| Exit 0 despite app error | Trailing log command masked status | Capture status and exit explicitly |
| Exit 0 after `false` in pipeline | Last stage returned 0 | Bash `pipefail`/`PIPESTATUS` |
| `PIPESTATUS` holds only one value | `printf` ran before capture | Save array right after pipeline |
| `if ! command` records code 0 | `!` inverted status | Use `if/else` and `$?` in `else` |
| `set -e` fails to abort as expected | Contextual errexit exceptions | Check critical status at call site |
| `local x=$(...)` reports false success | `local` masked substitution code | Declare separately, assign separately |
| Shell variable drops trailing newline | Command substitution strips trailing LFs | Use pipe/file/byte stream |
| Final text line skipped | `read` returns false without trailing LF | Handle trailing record |
| Input backslashes mangled | `read` missing `-r` | `IFS= read -r` |
| Leading spaces stripped | `read` splits on IFS | `IFS=` / proper text parser |
| Empty input treated as one line | Confusing EOF with newline | Test zero bytes vs single LF |
| Script hangs waiting in CI | Prompt/TTY assumption | Non-interactive mode and EOF policy |
| Child tool steals stdin | Inherited fd 0 | Redirect child fd 0 explicitly |
| Validator runs leaving transformer empty | Pipe already consumed | One-pass or staging strategy |
| Filename with newline splits badly | Newline delimiter for paths | Supported NUL delimiter |
| NUL bytes vanish in Bash variable | Shell variable not binary-safe | Raw byte API |
| Wrong UTF-8 length | Counting characters as bytes | Change unit/API |
| CRLF breaks parser matching | Retained CR in text | Define newline contract |
| Output varies across hosts | Locale/encoding mismatch | Pin/verify runtime |
| Terminal prints colors into JSON | ANSI progress output | No-color non-TTY mode |
| Binary output corrupted | Accidental text conversion/newlines | Byte-for-byte test |
| `tee` file captures secrets | Data channel holds sensitive data | Manage copies/ACLs |
| `2>&1` corrupts JSON | Merged stderr into stdout | Keep streams separate |
| `2>&1 >file` fails to merge | Descriptor duplication ran first | Use proper redirect order |
| Stderr missing from file | FD 2 points to old terminal | Inspect each sink |
| Redirection failure before tool starts | Shell failed to open input/output | Classify launcher error |
| Empty stdout file when tool failed | Shell truncated before launching tool | Staging and freshness check |
| Final file holds half-written data | Direct write to output path | Validate before publishing |
| Consumer receives partial records on error | Streaming contract | Staging or idempotent consumer |
| Collector merges streams out of order | Buffering/collector scheduling | Sequence/event protocol |
| `grep` no-match treated as crash | Unclassified status 1 | Handle tool-specific statuses |
| `grep` error treated as no-match | Swallowed all nonzero exits | Branch on codes other than 1 |
| Producer hits SIGPIPE on early close | Broken pipe | Evaluate early-termination contract |
| Background Bash child fails yet wrapper passes | Missing `wait`/status capture | Wait owned child |
| Parent times out yet child keeps running | Timeout only stopped waiting | Stop/reap per API |
| PowerShell error printed, exit stays 0 | Non-terminating cmdlet error | Explicit process-boundary status |
| PowerShell `catch` skipped | Missing `-ErrorAction Stop` | Promote errors where appropriate |
| Stale `$LASTEXITCODE` | Cmdlet did not update numeric code | Capture right after native tool |
| PowerShell `$?` checked numerically | Boolean success semantics | Separate native status |
| PS object formats as table instead of JSON | Host formatting, unserialized | `ConvertTo-Json` |
| PS native stdin gets garbled text | Encoding/`$OutputEncoding` | Test exact bytes on target version |
| Windows PS output has BOM/UTF-16 | 5.1 vs 7+ differences | Specify encoding explicitly |
| `Write-Host` appears in CI log | Host output captured | Never print secrets |
| PS `*>` file mixes warnings/data | Merged multiple streams | Use dedicated data sink |
| CMD code changes before logging | `%ERRORLEVEL%` not captured promptly | Save code right after child |
| CMD `if errorlevel 1` matches 7 | Condition is `>=1` | Exact comparison where needed |
| CMD block prints stale status | Block parse-time expansion | Capture outside block, check delayed expansion |
| CMD `for /f` skips blank lines | Parser tokenization | Use another runtime text parser |
| CMD/PS/Bash differ on Unicode bytes | Code page/runtime differences | End-to-end encoding fixture |
| CI passes despite invalid stdout schema | Only asserted exit 0 | Parse/validate output |
| Job log leaks bearer token | Trace/diagnostic printed raw value | Allowlist events, incident response |
| Logs truncated, error lost | Output quota/collector limits | Bounded logs and error IDs |
| Passes on laptop, fails in CI | Different cwd/env/locale/TTY | Record runtime metadata and fixtures |

**Diagnostic sequence:** confirm actual interpreter and stdin → check stdout schema → inspect stderr for sensitive data or errors → capture exact numeric status → verify pipelines/children/timeouts → verify published output. Do not modify all four axes at once before isolating the failing layer.

## 106. 50-point checklist for reviewing a script across the four interfaces

1. **Identify the actual interpreter**: Bash, POSIX sh, PowerShell, CMD, or another runtime.
2. **Document the script's role**: filter, data CLI, batch job, or interactive tool.
3. **Identify stdin source**: terminal, pipe, file, or EOF.
4. **Specify stdin encoding** and invalid-byte handling.
5. **Define record delimiter**: newline, NUL, length-prefix, or other protocol.
6. **Test zero-byte input** to separate EOF from an empty line.
7. **Test blank lines** inside data.
8. **Test a final record without a trailing newline**.
9. **Test leading/trailing spaces, tabs, and backslashes**.
10. **Test Unicode/Vietnamese characters** and specify length units.
11. **Do not force Bash variables to hold binary NUL data**.
12. **Do not treat command substitution as byte-preserving**.
13. **Do not use newline-delimited filenames when names can contain LF**.
14. **Verify child native tools do not steal stdin unintentionally**.
15. **Do not let batch filters prompt indefinitely** on non-interactive stdin.
16. **Enforce input/record size limits** or streaming backpressure policy.
17. **Define stdout schema**: JSON, NDJSON, CSV, text, binary.
18. **Do not print progress/debug to machine-readable stdout**.
19. **Use `printf` with constant format strings for Bash text output**.
20. **Do not emit ANSI controls into data streams** unless permitted by protocol.
21. **Do not treat `echo` as a binary-safe output API**.
22. **Verify empty-output case** and trailing newlines.
23. **Define partial-output behavior** on mid-stream errors.
24. **Publish only validated data** if the contract demands all-or-nothing.
25. **Do not write directly to final output files** bypassing staging/commit policies.
26. **Classify stderr as diagnostics**, not automatically treating every byte as failure.
27. **Never print raw secrets/PII to stderr, traces, or transcripts**.
28. **Verify stdout/stderr separation right at the process boundary** in tests.
29. **Remember `>file 2>&1` differs from `2>&1 >file`**.
30. **Do not merge stderr into a JSON parser's stdin** without framing.
31. **Check where `tee` creates copies and with what permissions**.
32. **Do not assume strict global line ordering when collectors merge two streams**.
33. **Bound diagnostic sizes** to prevent log-flood/truncation issues.
34. **Capture numeric exit status immediately after the checked command**.
35. **Do not let trailing logging/cleanup mask the primary error**.
36. **Do not use `if ! command` and then read `$?` expecting the original code**.
37. **Do not rely on `set -e` to catch every failure**.
38. **For Bash pipelines, check `pipefail` and `PIPESTATUS` at the exact moment**.
39. **For POSIX sh, do not implicitly rely on Bash-only features**.
40. **Classify tool-specific exit codes for `grep`, `diff`, and dependencies**.
41. **Do not combine declaration builtins with command substitution when checking status**.
42. **If spawning background children, `wait` and capture each owned process's status**.
43. **Distinguish wait timeout from terminating/reaping the process**.
44. **In PowerShell, separate cmdlet errors from native `$LASTEXITCODE`**.
45. **In PowerShell, verify object serialization, streams 1–6, and version-specific encoding**.
46. **In CMD, inspect `%ERRORLEVEL%`, `exit /b`, and block expansion**.
47. **Add tests for lookup/permission/redirection failures before the CLI starts**.
48. **Never use raw stdout/stderr keyword strings as the sole success oracle**.
49. **Verify postconditions**: output validity, side effects, temp files, running children.
5. **Write code review comments with repro inputs, actual/expected results, impact, and fix**.

### Short review contract template

```text
script: review_filter
runtime: Bash version verified
stdin:
  mode: UTF-8 line records
  empty: allowed
  missing_final_newline: accepted
stdout:
  format: NDJSON
  diagnostic_noise: forbidden
  partial_output_on_failure: possible
stderr:
  format: event fields only
  secrets: forbidden
exit_status:
  0: complete
  2: invalid record
  64: invalid invocation
verification:
  assert stdout schema + stderr policy + status + cleanup
```

This template is strictly a **documentation example**, not proof that a running program behaves accordingly. For any script, customize every field from real requirements and observations; never copy `review_filter`'s contract blindly onto every CLI.

## 107. Self-check questions

1. Which four interfaces must be checked when reviewing a script?
2. Why does printing `"SUCCESS"` to stdout not prove a process succeeded?
3. When does stdin receive immediate EOF instead of data?
4. How do a blank line and zero-byte stdin differ?
5. Why does a file lacking a trailing newline risk losing its last record in a `while read` loop?
6. Which two issues does `IFS= read -r` solve?
7. Why is a Bash variable unsafe for holding binary NUL bytes?
8. When passing a list of filenames through a pipeline on Unix, when should a NUL delimiter be used?
9. What does `-t 0` test in Bash?
10. Why can a child tool inheriting stdin break the parent's pipeline?
11. What producer behavior can backpressure trigger?
12. Why can `head` exiting early cause SIGPIPE?
13. Is stdout containing JSON followed by a debug line still a single JSON document?
14. Where can `echo` be less predictable than `printf '%s\n'`?
15. Why is `printf "$userInput"` unsafe for printing text?
16. Does a warning on stderr always mean a nonzero exit code?
17. Must a process exiting with code 2 always print to stderr?
18. Which descriptor's destination does `2>&1` duplicate in Bash?
19. How do `>file 2>&1` and `2>&1 >file` differ?
20. When does merging stderr into stdout break a JSON parser?
21. How can `tee` multiply copies of sensitive data?
22. When a collector merges stdout and stderr, is source line order guaranteed?
23. Why should binary output never pass through automatic text decoding?
24. Why stage output before publishing the final file?
25. In Bash, which stage normally determines default pipeline status?
26. How does `set -o pipefail` change pipeline status evaluation?
27. When must `PIPESTATUS` be read?
28. Why is placing `printf 'debug'` between a pipeline and `PIPESTATUS` a bug?
29. How can `if ! command; then rc=$?` capture the wrong status?
30. Does `set -e` act like try/catch for every Bash command?
31. Why can `local value="$(tool)"` mask `tool`'s exit code?
32. Does command substitution preserve trailing newlines from stdout?
33. Why do background processes require `wait` to obtain the final result?
34. Which status does `grep` typically use for no-match, and is it a crash?
35. When can shell redirection fail before the executable runs?
36. Why does exit 0 not prove output matches its schema?
37. How does a PowerShell object pipeline differ from a Unix byte pipe?
38. Which streams do `Write-Output`, `Write-Error`, and `Write-Warning` use?
39. What type is PowerShell `$?` and how does it differ from Bash `$?`?
40. When must `$LASTEXITCODE` be captured?
41. Does PowerShell `Write-Error` throw a terminating exception by default?
42. When is `-ErrorAction Stop` useful?
43. Do `Start-Transcript` or `Write-Host` guarantee secrets are never logged?
44. Why is `Format-Table` output not automatically a JSON API?
45. What encoding risks exist between Windows PowerShell 5.1 and PowerShell 7+?
46. Does `Wait-Job -Timeout` automatically stop the job?
47. Does CMD `if errorlevel 1` check `ERRORLEVEL==1`?
48. Why can `%ERRORLEVEL%` inside a CMD parenthesized block be stale?
49. When a script times out, what postconditions besides exit status must be checked?
50. Describe a complete code review comment for stdout mixing diagnostics with JSON and returning exit 0 on failure.

## 108. Suggested answers and self-assessment guide

- **1–5:** Stdin, stdout, stderr, and numeric exit status. `"SUCCESS"` is text; parents read status via process APIs. EOF occurs when the input stream ends or is closed. A blank line contains a newline whereas zero-byte input has no records. `read` can return false on a final record missing a newline, requiring explicit handling of the read buffer.
- **6–10:** `IFS=` preserves whitespace, `-r` preserves backslashes. Bash variables cannot retain NUL. NUL delimiters distinguish filenames containing newlines on Unix. `-t 0` checks whether stdin is a terminal. A child can consume pipe bytes before the main step.
- **11–15:** Slow consumers fill pipe buffers and block producers; early consumer close can trigger SIGPIPE/EPIPE. Debug lines break JSON protocols. `echo` option/escape behavior varies by implementation. `printf` needs a constant format string so input is not parsed as directives.
- **16–20:** Stderr can hold warnings; nonzero exits need not write stderr. `2>&1` copies fd 1's current target to stderr at execution time. Redirection order changes destinations. Merging streams breaks JSON when diagnostics violate schema.
- **21–25:** `tee` writes an extra file/log copy; independent streams/collectors buffer separately. Text conversion corrupts binary bytes. Staging prevents partial final output. Default Bash pipelines normally take the last stage's status.
- **26–30:** `pipefail` reflects the rightmost nonzero stage; `PIPESTATUS` must be read immediately. Any logging command overwrites the status array. `!` inverts status. Errexit has contextual exceptions and does not replace explicit error checks.
- **31–35:** `local` can exit 0 and mask command substitution; `$(...)` strips trailing newlines. `wait` collects child status. `grep` 1 normally means no-match, not a crash. Shell can fail opening redirection files before starting the program.
- **36–40:** Exit 0 does not prove schema; PowerShell pipelines pass .NET objects. Success/error/warning correspond to streams 1/2/3. PowerShell `$?` is Boolean, Bash `$?` is numeric. Capture `$LASTEXITCODE` immediately after native commands.
- **41–45:** Cmdlet errors are typically non-terminating; `-ErrorAction Stop` allows `catch` handling where appropriate. Host/transcripts still capture data. `Format-Table` emits formatting objects, not JSON. PowerShell 5.1/7+ differ on default encodings, native stdout redirection, and BOMs.
- **46–50:** `Wait-Job` timeout only limits waiting; owned jobs must be stopped separately. CMD `if errorlevel 1` means greater than or equal to 1; block percent expansion can use earlier values. Timeouts require verifying the child stopped/was reaped, temp resources, and output state. Review comments must give repro inputs, actual/expected stdout/stderr/status, impact, fix, and test case.

Reciting definitions alone does not prove a script has been reviewed. For Question 50, provide **at least one concrete stdin case, results per stream, exit status, and post-fix verification**. If tests have not run on the target runtime, mark `"NOT VERIFIED"` instead of PASS.

## 109. Ready-to-use code review report template

```text
REVIEW_TARGET: <script path or component ID>
RUNTIME: <Bash/POSIX sh/PowerShell/CMD + version>
USE_CASE: <filter, CLI, batch, interactive>
SEVERITY: <critical, high, medium, low>
CONTRACT:
  stdin: <source, encoding, delimiter, EOF rules>
  stdout: <schema/bytes, empty/partial policy>
  stderr: <diagnostics and data-classification>
  exit: <success/failure codes>
REPRO:
  invocation: <safe fixture command>
  input_case: <dummy data only>
OBSERVED:
  stdout: <sanitized value or schema failure>
  stderr: <sanitized diagnostic>
  status: <numeric code>
EXPECTED:
  stdout: <schema or absence>
  stderr: <diagnostic policy>
  status: <numeric code>
IMPACT: <consumer failure, success false-positive, data leak>
FIX: <minimal code change with boundary ownership>
TESTS: <success/error/empty/no-final-newline/encoding/timeout>
EVIDENCE: <observed or NOT VERIFIED>
```

**Suggested severity:** critical/high when the script can publish corrupt data, delete wrong outputs, mask deployment failures, or leak secrets; medium when breaking a parser in a defined workflow; low for inconsistent diagnostic naming that does not affect the API. Real severity also depends on organizational impact and context, not merely bug names.

Never include raw credentials, customer inputs, or private paths in the report. If a bug stems from a specific CI runner or OS, record version, invocation mode, and observed constraints.

## 110. Conclusion

**Reviewing a script across stdin, stdout, stderr, and exit codes means reviewing inter-process interfaces, not merely checking syntax per line.** Stdin can be an empty pipe, file, terminal, or text/binary protocol with specific EOF rules. Stdout must preserve the exact data format expected by consumers. Stderr serves diagnostics, yet neither automatically implies failure nor permits dumping sensitive information. Exit codes must reflect real outcomes even when pipelines, wrappers, cleanups, or native processes fail.

In **Bash**, verify `IFS= read -r`, file descriptors, `2>&1`, `$?`, `pipefail`, `PIPESTATUS`, command substitution, and `wait`. In **PowerShell**, separate object pipelines from native text/byte streams, `Write-Output`/`Write-Error`, `$?` vs `$LASTEXITCODE`, encodings, and process-boundary exits. In **CMD/batch**, understand `%ERRORLEVEL%`, `exit /b`, expansion passes, and redirections.

A valuable review proves behavior with **fixtures, separated stdout/stderr, numeric status, schema validation, and postconditions**, while recognizing when partial output requires staging before publish. This brings together shell, quoting, PATH, streams, pipelines, processes, and exit-code knowledge from **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** to produce automation that is **easy to integrate, easy to test, and never hides errors**.

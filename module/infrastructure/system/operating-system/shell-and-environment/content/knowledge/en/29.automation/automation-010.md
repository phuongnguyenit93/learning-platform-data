# Controlled Logging and Secret Redaction

An automation script can succeed hundreds of times and then suddenly fail in CI. Operators need to know **which command ran, which step failed, and the real exit code**. Yet enabling `set -x` in Bash, `Start-Transcript` in PowerShell, or printing the entire environment to debug can accidentally spill API tokens, connection strings, passwords, or personal data into logs. A single log line shipped to a central collector can outlive the job run and be readable by far more people than the original config file.

Within the **Automation** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson builds a language-agnostic approach to **logging enough to diagnose failures without leaking sensitive data**. It combines shell and runtime fundamentals: environment variables, quoting, command arguments, stdin/stdout/stderr, pipelines, exit status, Bash, PowerShell, and CMD.

By the end of this lesson, you will be able to:

- Identify **the audience, severity level, and purpose** of a log event before emitting it.
- Design a log contract: levels, timestamps, event codes, correlation IDs, status, and output channels.
- Prioritize **never emitting secrets into logs** rather than relying solely on post-hoc masking after leakage.
- Explain risks from `set -x`, verbose/debug modes, PowerShell transcripts, CMD echo, shell history, argv, environment, and child processes.
- Distinguish **redaction**, **masking**, **pseudonymization**, **hashing**, and **secret rotation**.
- Write safe logging examples in Bash, PowerShell, CMD, and subprocess-spawning apps while preserving exit codes.
- Control bytes/encoding, log injection, high-volume output, access permissions, retention, and CI behavior.
- Test logging with **dummy sentinels** across failure scenarios, including transformed or multi-line secrets.

> **Security principle:** Never use real passwords, API keys, or tokens in exercises. Strings such as `DEMO_SECRET_DO_NOT_USE` are purely fake test values. When a real secret leaks, **masking logs afterward is not enough**; revoke/rotate it per incident procedure.

## 1. Logging Is Part of the Automation Contract

A script executes a pipeline:

```text
read config -> validate -> invoke tool -> process output -> publish result
```

When it fails, administrators usually want to know:

1. **Which step** started and finished?
2. **Which outcomes** were confirmed, and which remain uncertain?
3. What was the **error code or exit code**?
4. Did a **timeout/cancellation** or retry occur?
5. Can we trace **one request/job** across multiple processes?
6. Did **sensitive data** leak onto any channel?

Logs must not be a copy of the entire environment or every byte processed by the app. A **logging contract** defines which fields are logged, access scope, retention period, and what is strictly forbidden.

## 2. Why Are Command-Line Tool Logs High Risk?

A workflow spans multiple layers:

```mermaid
flowchart LR
    A["Launcher / IDE / CI"] --> B["Bash / PowerShell / CMD"]
    B --> C["Native process"]
    C --> D["stdout"]
    C --> E["stderr"]
    B --> F["Wrapper diagnostics"]
    D --> G["Collector / log file"]
    E --> G
    F --> G
    G --> H["Dashboard / storage / backup"]
```

Secrets can appear in more places than just `echo`:

- Command lines reprinted by debug tooling.
- Stack traces or exceptions embedding request URLs with tokens.
- Child processes dumping their own configuration.
- Bash xtrace, CI runner tracing, or PowerShell transcripts.
- Filenames/paths embedding sensitive IDs.
- HTTP headers, database connection strings, or payloads.
- Centralized logs copied into backups, tickets, chats, and artifacts.

**The more places logs are copied, the harder revocation becomes.** Good log design minimizes sensitive data right at the **emission source**, before it ever hits a collector.

## 3. Useful Logs Do Not Need the Original Payload

Consider a failed API call:

| Uncontrolled Log | Controlled Log |
| --- | --- |
| Full request URL with token | `event=api_request_failed` |
| HTTP Authorization header | `auth_present=true`, value omitted |
| Customer JSON body | `body_bytes=845`, `schema_valid=false` |
| Full connection string | `db_host_alias=primary` or non-sensitive identifier |
| Stack trace with config values | Filtered error code/class |
| Line `curl ... -H 'Authorization: ...'` | Tool name, operation ID, and exit code |

Logs can include **record counts, duration, stage, retry count, status codes, and event codes**. Those fields normally support troubleshooting better than dumping raw secrets.

Values classified as sensitive must be **omitted or replaced at the source**. Never store raw requests first hoping a downstream collector will "scrub" every copy.

## 4. Classify Data Before Designing Logs

Illustrative matrix:

| Category | Examples | Recommended Policy |
| --- | --- | --- |
| **Public/low risk** | Event codes, processing steps, generic action names | Log per contract |
| **Operational metadata** | Duration, exit code, tool version, counts | Log as needed |
| **Internal/restricted** | Internal hosts, full paths, account names, IPs, project IDs | Restrict access, truncate, or replace with aliases |
| **Personal data** | Emails, phone numbers, user identifiers | Log only with clear purpose/legal basis; minimize |
| **Secrets** | Passwords, API keys, access tokens, private keys, session cookies | **Never log values** |
| **High-risk payloads** | Customer content, database rows, headers, bodies, memory dumps | Never log by default; requires explicit approval/design |

This is a practical framework, not a substitute for organizational policies or legal obligations. **A file path can contain usernames or tokens**, so never assume paths are always harmless.

## 5. Usefulness and Safety Are Simultaneous Goals

An under-informative log:

```text
ERROR: failed
```

is hard to investigate. An over-informative log:

```text
DEBUG: every environment variable, full arguments, complete API response
```

causes data leaks. Emit **structured events**:

```json
{
  "timestamp": "2026-12-04T02:30:00Z",
  "level": "ERROR",
  "event": "conversion_failed",
  "job_id": "job-demo-001",
  "tool": "file-converter",
  "exit_code": 7,
  "elapsed_ms": 3200,
  "secret_fields_redacted": true
}
```

This is **illustrative data**, not a universal standard for all products. Names like `job_id` and `tool` must be **log-safe identifiers** containing no tokens or sensitive customer details.

## 6. Do Not Turn Log Readers Into Secret Readers

Distinguish:

- **Users authorized to trigger the task**.
- **Processes granted tokens/secrets to execute**.
- **Users able to view CI logs**.
- **Users allowed to download artifacts, backups, or crash dumps**.
- **Central log-ingestion systems**.

These can be **distinct permission sets**. A program permitted to use credentials does not mean everyone reading logs may see those credentials.

Practical rule: *log sensitivity must stay at or below the clearance of every user allowed to read those logs*. If an event cannot be sanitized adequately, **do not emit it onto standard channels**.

## 7. Minimize Collection Right at the Source

Priority-ordered strategy:

1. **Never place sensitive values inside log payloads.**
2. **Select only approved fields** (allowlist).
3. **Transform intentionally** into low-sensitivity metadata (e.g., counts, statuses, Booleans).
4. If untrusted strings must be logged, apply **redaction to classified fields** before serializing/emitting.
5. Restrict **view access, storage, transport, and retention** across all log channels.
6. Maintain an incident response plan when a real secret leaks anyway.

Relying on downstream regexes to catch every secret should only be an **extra defense layer**, never the sole protection. Secrets can appear encoded, line-wrapped, case-shifted, URL-escaped, partial, or emitted by third-party tools.

## 8. Log Levels Must Have Consistent Meaning

A common policy:

| Level | Purpose | Permitted Examples |
| --- | --- | --- |
| `ERROR` | Task failed or violated conditions | `export_failed`, error code, stage |
| `WARN` | Recoverable anomaly | `retry_scheduled`, retry count |
| `INFO` | Major operational milestones | `job_started`, `job_completed`, duration |
| `DEBUG` | Sanitized extra diagnostics | Option names, parse state, config source |
| `TRACE` | Deep detail under strict policy | Non-sensitive state-machine transitions |

`DEBUG` **never grants permission to leak secrets**. Raising verbosity may increase the volume of **safe events**, never relax data-protection rules.

Across multi-layer call stacks, avoid printing the same `ERROR` event at every function and generating hundreds of duplicate lines: log at **the boundary with the best context**, or attach event IDs to correlate without duplicating data.

## 9. Structured Logs Reduce Fragile Free-Text Parsing

A JSONL event:

```json
{"ts":"2026-12-04T02:30:00Z","level":"INFO","event":"tool_started","run_id":"demo-42","tool":"archive"}
```

Recommended protocol:

- **UTF-8**; omit BOM consistently if consumers require it.
- **One JSON object per line**, terminated by LF.
- `ts` is an ISO 8601 timestamp with explicit offset/UTC.
- `event` is a **machine-readable code**, not a localized prose sentence.
- `level` is a consistent enum.
- `run_id` is a random identifier avoiding PII whenever possible.
- Fields appear only when covered by an explicit **data policy**.

When multiple processes append to the same file, **never assume writing a long object is atomic** across writers on every platform. Use a collector/queue/writer with concurrency control, or separate per-process streams.

## 10. Timestamps, Timezones, and Durations Mean Different Things

| Field | Definition | Example |
| --- | --- | --- |
| `timestamp` | Instant the event was recorded | `2026-12-04T02:30:00Z` |
| `elapsed_ms` | Elapsed duration measured via monotonic clock | `235` |
| `deadline_ms` | Remaining budget or step timeout per contract | `3000` |

In automation, **timestamps** correlate events across hosts; **elapsed** measures performance accurately even if the wall clock jumps. If events buffer before emission, clarify whether `timestamp` reflects **occurrence time** or **collector receipt time**.

Never format `date`/`Get-Date` in a default local culture and parse downstream expecting `dd/MM/yyyy` vs. `MM/dd/yyyy`. For stability, use UTC/explicit offsets and fixed serializers.

Never slap `Z` onto local wall-clock time without converting to UTC. That single bug makes logs across servers appear out of order.

## 11. Correlation IDs and Trace IDs Must Be Treated as Data

A `run_id` ties events together:

```text
run_id=demo-42 job_started
run_id=demo-42 tool_started
run_id=demo-42 tool_failed
run_id=demo-42 job_finished
```

Never use **access tokens, emails, session cookies, or arbitrary client-supplied strings** as `run_id`. When accepting external request IDs, validate length/character set, strip control characters, and consider **generating internal IDs separately**.

Distributed tracing systems use `trace_id`/`span_id` per protocol. Never dump raw unvalidated trace headers into logs, as malicious clients can use them for **log injection** or cardinality explosions.

## 12. stdout, stderr, and Log Files Serve Distinct Roles

For CLIs emitting machine-readable data:

```text
stdout (fd 1) -> JSON/CSV/records parsed by consumers
stderr (fd 2) -> diagnostics/logs, never mixed into data
exit status   -> success/failure per contract
```

Example:

```bash
printf '%s\n' '{"status":"ok","count":2}'
printf 'INFO processed 2 records\n' >&2
```

Here JSON goes to stdout and the diagnostic goes to stderr. In `producer | consumer`, the consumer receives only the producer's stdout by default.

**stderr is not automatically safe for secrets.** CI runners and terminals still capture and display stderr; separating streams preserves **the data contract**, not secrecy.

## 13. Check Exit Status Independently of Log Text

A script can print "Success" and return a nonzero exit code, or print warnings to stderr and exit 0. **Never parse log text to determine job outcome** when the tool has an exit status contract.

Bash example:

```bash
if some_tool --safe-option; then
    printf '%s\n' 'INFO tool_completed' >&2
else
    rc=$?
    printf 'ERROR tool_failed exit_code=%s\n' "$rc" >&2
    exit "$rc"
fi
```

`some_tool` is an **illustrative name**, not a real command. In real jobs, verify trusted tools/paths, quoting, and the tool's exit-code semantics.

`rc=$?` runs immediately inside the `else` branch to capture the condition's exit code. Putting an `echo` or helper before saving `$?` overwrites `$?` with the **logger's status**, losing the real error.

## 14. Redaction, Masking, Hashing, and Rotation Differ

| Term | Meaning | Limitations |
| --- | --- | --- |
| **Omission** | Omit the field from logs completely | Usually the safest choice |
| **Masking** | Show `****` or a replacement label | Can still leak length, prefixes/suffixes if partial |
| **Redaction** | Strip/replace sensitive spans by rule | Can miss unfamiliar variants |
| **Pseudonymization** | Replace IDs with mapped pseudonyms | Still personal data; mapping table needs protection |
| **Hashing** | Compute digest of a value | Low-entropy inputs fall to dictionary guessing; not automatically anonymous |
| **Rotation/revocation** | Replace or invalidate leaked credentials | Mitigates exposure, does not erase leaked log copies |

Never treat `hash(secret)` as unconditionally safe to log. A deterministic hash of an email, customer ID, or token becomes a **tracking identifier**; guessable inputs can be reversed offline. When equality checks are required without keeping raw values, use managed HMAC/tokenization with explicit purpose and retention.

## 15. Secret Forms to Recognize

Common sources that can carry secrets:

| Source | Illustrative Example | Policy |
| --- | --- | --- |
| Environment variable | `API_TOKEN=DEMO_SECRET_DO_NOT_USE` | Never log value |
| URL with credentials | `https://user:password@example.invalid` | Log only service alias or approved host |
| Query string | `?access_token=...` | Never print raw URL |
| HTTP header | `Authorization: Bearer ...` | Drop field or log `auth_present=true` only |
| Cookie | `Cookie: session=...` | Never log session ID |
| Connection string | `Server=...;Password=...` | Never log raw string |
| Keys/certificates | PEM private key, client cert | Never log material, even multiline |
| Command line | `--password=...` | Never log raw argv |
| Stack trace/exception | Error message embedding token or URL | Log filtered metadata only |

Secrets can be **split across pieces**, base64-encoded, URL-encoded, JSON-escaped, or partially masked. A regex scanning only `password=` never proves logs are secret-free.

## 16. Masking After Printing Cannot Recall Leaked Secrets

A broken workflow:

```text
Tool prints token -> terminal/CI collector receives token
           |
           +-> Script calls replace() on its own later copy
```

Even if the script swaps the token for `[REDACTED]` before writing a local file, **the upstream collector already saw the raw original**. The same happens when a tool or logger flushes events over the network before downstream middleware runs.

Therefore, the strongest defense is **preventing secrets from entering log channels at the source**. Disable verbose flags on third-party tools that print sensitive headers/configs, or pick quieter APIs. If filtering is unavoidable, control **the entire byte path** before anything reaches terminals or collectors.

## 17. Masking Known Literal Values Has Many Gaps

A common tactic replaces exact known values:

```text
input:   "operation failed for token DEMO_SECRET_DO_NOT_USE"
output:  "operation failed for token [REDACTED]"
```

Weaknesses:

- The tool may print **only part** of the token.
- The tool may URL-encode or base64-encode the token.
- The secret may wrap across lines.
- A logger may Unicode- or JSON-escape characters before the filter runs.
- Streamed data may split the token across two buffer chunks.
- Secrets may acquire prefixes/suffixes or control characters.

Streaming redactors require **stateful chunk-boundary-aware algorithms**, not naive `chunk.replace(secret, mask)`. Even strong filters cannot catch unknown encodings from uncontrolled output.

## 18. Never Dump the Entire Environment to Debug

In Bash:

```bash
# Do not use in CI holding secrets:
# env
# printenv
# export -p
```

In PowerShell:

```powershell
# Do not emit to public logs:
# Get-ChildItem Env:
```

In CMD:

```bat
rem Do not dump the whole environment:
rem set
```

These commands can expose credentials, authenticated proxy URLs, internal endpoints, or sensitive config. Console/log readers often hold **broader access than secret stores**, multiplying leak impact.

Replace with targeted checks:

```bash
if [[ -v API_TOKEN ]]; then
    printf '%s\n' 'INFO API_TOKEN configured' >&2
else
    printf '%s\n' 'ERROR API_TOKEN missing' >&2
fi
```

`[[ -v VAR ]]` is **Bash** syntax, not standard POSIX `sh`. Log **only presence**, never values. Even logging `present` can reveal sensitive configuration topology in some organizations.

## 19. Child Process Environments Are a Separate Leak Vector

An application can load environment variables and spawn children with **the entire inherited environment**. A child might turn on debug mode and dump env, or receive tokens it never needed.

Python example with a restricted allowlist:

```python
import os
import subprocess
import sys

child_env = {
    "PATH": os.environ.get("PATH", ""),
    "APP_MODE": "test",
}

subprocess.run(
    [sys.executable, "-c", "print('hello from child')"],
    env=child_env,
    check=True,
)
```

This is a minimal **allowlist environment** example, not a complete variable set for every app. On Windows, variables like `SystemRoot` or runtime essentials may be required for children to launch. Choose an allowlist **suited to OS and tool**, rather than cloning secrets into unneeded children.

When a child genuinely requires a secret, use secret injection, file descriptors/pipes, or strictly ACL'd files if supported—always reviewing the **threat model** since the receiving process itself can read it.

## 20. Command-Line Arguments Can Be Captured Outside Application Logs

Discouraged pattern:

```bash
# NEVER pass real secrets like this:
# trusted-tool --password 'DEMO_SECRET_DO_NOT_USE'
```

Depending on OS, privileges, policy, and tools, argv can show up in process listings, shell history, debug traces, and crash reports. **Hiding `echo` does not scrub argv from OS process tables.**

Prefer safer channels supported by the tool:

- Stdin/pipe secret APIs without echoing.
- Tightly ACL'd short-lived secret files with safe cleanup.
- Secret managers / managed identities / workload credentials.
- Environment variables only when required by tool contract and risk-accepted.

Never push secrets through `bash -c "..."` or `powershell -Command "..."` just for convenience; commands and args get parsed, expanded, and logged across layers.

## 21. Shell History Outlives Your Terminal Session

In interactive shells, typed commands land in history depending on shell configuration. Putting a token in an argument or assignment can linger in:

- History files.
- Terminal scrollback buffers.
- Screenshots or support-call recordings.
- Remote session recordings.
- IDE integrated terminal histories.

Never rely on leading spaces or deleting lines from history to claim a secret is safe; behavior varies by shell, settings, integrations, and storage.

When entering secrets, use non-echoing prompts, credential stores, or approved secret injection; avoid instructing users to paste secrets directly into terminal commands.

## 22. Bash `set -x` and `bash -x` Print Values After Expansion

Example:

```bash
TOKEN='DEMO_SECRET_DO_NOT_USE'
set -x
printf '%s\n' "token configured"
set +x
```

In Bash, `set -x` (*xtrace*) prints commands after expansion per trace rules; any command referencing `$TOKEN` in its arguments prints **the expanded secret into trace output**, even if the tool itself prints nothing.

**Never enable xtrace around credential-handling code in CI or production.** If a workflow enabled xtrace earlier, protect secret-handling sections before any expansion occurs. Avoid storing secrets inside shell lines, here-documents, or traced command substitutions.

Calling `set +x` does not erase bytes already logged. Disabling tracing stops only **future trace lines in that scope**; any prior leak still requires incident response.

## 23. Bash: Safe Logger With Structured Metadata

A simple logger can log **chosen event codes, counts, and exit codes**, without taking secret variables:

```bash
#!/usr/bin/env bash
set -u

log_event() {
    local level=$1
    local event=$2
    local detail=$3
    # Pass only controlled fields, never raw input or secrets.
    printf 'level=%s event=%s detail=%s\n' \
        "$level" "$event" "$detail" >&2
}

log_event INFO job_started "stage=validation"

if test 1 -eq 1; then
    log_event INFO validation_completed "records=1"
else
    log_event ERROR validation_failed "error_code=invalid_input"
fi
```

This is a **simple plain-text logger**, not a JSONL serializer or log-injection defense. Never pass arbitrary unvalidated user data into it, as newlines/tabs/control chars break log structure.

For machine-readable logs, use a vetted JSON encoder/structured logger with schema validation; never format JSON via `printf '{"message":"%s"}'` when messages can hold quotes, backslashes, or newlines.

## 24. Bash: Preserve Accurate Error Codes While Logging

Clean command-checking pattern:

```bash
#!/usr/bin/env bash

if command -v python3 >/dev/null 2>&1; then
    printf '%s\n' 'INFO python_available' >&2
else
    rc=$?
    printf 'ERROR python_unavailable exit_code=%s\n' "$rc" >&2
    exit "$rc"
fi
```

Key details:

1. `command -v` checks lookup without invoking Python or dumping environment.
2. `rc=$?` saves status **immediately inside the failure branch**.
3. The logger prints only the selected error code, never raw `PATH` or sensitive paths.
4. `exit "$rc"` preserves the failure code instead of letting `printf` become the last command.

In Bash pipelines, default exit status comes from the **last command**, not all stages. To catch upstream failures, use `set -o pipefail` in Bash and understand pipeline exit rules before logging.

## 25. Bash: Narrowly Scoped Tracing Instead of Global xtrace

When debugging a non-sensitive branch:

```bash
#!/usr/bin/env bash

# Never put secrets in traced variables or commands.
demo_value="not-secret"

set -x
printf 'demo=%s\n' "$demo_value" >/dev/null
set +x

printf '%s\n' 'INFO debug_section_completed' >&2
```

**This pattern is for understanding mechanics only**; in shared scripts, check initial xtrace state so you do not accidentally **disable a caller's intentional xtrace**. Libraries should manage trace state carefully rather than calling `set +x` unconditionally.

Bash offers `BASH_XTRACEFD` to direct xtrace to a chosen file descriptor in certain scenarios. **Redirecting trace output does not make tracing secret-safe**: the new log file still captures secrets unless guarded by permissions, descriptor control, and cleanup.

A wrapper logging argv must **allowlist permitted flag names** like `--mode` or `--format`, never dumping `"$@"` blindly when any argument might be a token or password.

## 26. PowerShell: Distinguish Output Streams and Host Messages

PowerShell defines multiple streams:

| Stream / Concept | Purpose |
| --- | --- |
| Success output | Values/objects passed down the pipeline to consumers |
| Error | `Write-Error` and runtime errors |
| Warning | `Write-Warning` |
| Verbose | `Write-Verbose` when enabled |
| Debug | `Write-Debug` when enabled |
| Information | `Write-Information` / host messages |

`Write-Host` interacts with the host/information stream depending on PowerShell version; **never treat it as a machine-readable data channel**.

When emitting JSON on the success stream, keep diagnostics out of it:

```powershell
Write-Verbose 'Starting sample operation'

[pscustomobject]@{
    schema_version = 1
    status = 'ok'
    count = 2
} | ConvertTo-Json -Compress
```

`Write-Verbose` must carry **non-sensitive** info only. Never put `$env:API_TOKEN` or raw Authorization headers in `Write-Verbose` assuming verbose is hidden by default; CI can enable or redirect that stream.

## 27. PowerShell: Never Print Entire Exceptions, Requests, or Unfiltered Objects

Scripts can inadvertently leak data via:

```powershell
# NOT recommended in systems handling sensitive data:
# Write-Verbose ($request | ConvertTo-Json -Depth 99)
# Write-Error $_
```

Debugging can serialize whole objects containing headers, credentials, request bodies, or tokens. Exception messages may also embed URLs with sensitive query strings.

Prefer events built from **safe fields**:

```powershell
try {
    $n = [int]::Parse('not-an-integer')
}
catch {
    [pscustomobject]@{
        event = 'integer_parse_failed'
        error_type = $_.Exception.GetType().Name
        stage = 'input_validation'
    } | ConvertTo-Json -Compress
}
```

This intentionally fails parsing a dummy string without calling any API. It records only **error type and stage** rather than serializing the full error record. If extra detail is needed, include only **error codes, operation IDs, and approved fields**.

## 28. PowerShell `Start-Transcript` Is Not Secret-Safe Logging

PowerShell transcripts record session activity in supporting hosts. Because transcripts can capture **commands, outputs, and user details** per host/version behavior:

- Never assume transcripts mask secrets.
- Never use transcripts as an excuse to dump `Get-ChildItem Env:` or raw credentials.
- Control **file location**, ACLs, retention, and copying.
- Never disable mandatory organizational auditing just to hide a command containing a password; **fix how the program receives secrets**.
- Under mandatory transcript policies, ensure sensitive tasks **never place secrets in command text**.

`Stop-Transcript` closes the transcript per API yet cannot erase bytes already written or shipped elsewhere. Organizational logging policies may keep independent records outside script transcripts.

## 29. PowerShell: A Logger Accepting Event Codes, Never Secrets

Example:

```powershell
function Write-SafeLog {
    param(
        [ValidateSet('INFO','WARN','ERROR')]
        [string]$Level,
        [ValidatePattern('^[a-z0-9_]+$')]
        [string]$Event,
        [int]$ExitCode = 0
    )

    $record = [pscustomobject]@{
        ts = [DateTimeOffset]::UtcNow.ToString(
            'o', [Globalization.CultureInfo]::InvariantCulture
        )
        level = $Level
        event = $Event
        exit_code = $ExitCode
    }
    $record | ConvertTo-Json -Compress -Depth 5
}

Write-SafeLog -Level INFO -Event job_started
```

This function **deliberately accepts no arbitrary message string** or credential parameter. `ValidatePattern` constrains event codes to a small safe alphabet, reducing log injection risk in that field.

Because this emits JSON onto the **success output stream**, **do not drop it verbatim into a pipeline whose stdout is reserved for data**. Route logs to a dedicated writer/stream with a proper JSON encoder and encoding. Decide upfront whether the app emits JSONL logs or JSON data before picking streams.

## 30. CMD: `@echo off` Suppresses Command Echoing, Yet Does Not Mask Secrets

In batch:

```bat
@echo off
setlocal DisableDelayedExpansion

rem Dummy variable only, holds no secret.
set "JOB_STAGE=validate"
1>&2 echo INFO job_started stage=validate

endlocal
exit /b 0
```

`@echo off` stops CMD from echoing batch lines normally. However, it **does not prevent**:

- Intentional or accidental `echo %TOKEN%` printing the value.
- A child executable printing environment/arguments.
- Wrappers or CI runners recording commands in their own trace.
- Loggers that already wrote to files or emitted on stdout/stderr.

`setlocal` scopes environment mutations in batch yet **does not stop data inside that scope from being logged or inherited by children**. `DisableDelayedExpansion` avoids `!` expansion quirks, not masking or encryption.

## 31. CMD: Preserve `ERRORLEVEL` and Avoid Logging Sensitive Variables

In CMD batch after running a tool:

```bat
@echo off
setlocal

rem Safe test tool, simply exits with code 7.
cmd /d /c exit /b 7
set "RC=%ERRORLEVEL%"

1>&2 echo ERROR demo_child_failed exit_code=%RC%
endlocal & exit /b %RC%
```

`set "RC=%ERRORLEVEL%"` must run **immediately after the tool** so other commands don't clobber it. `endlocal & exit /b %RC%` carries a **controlled numeric code** across the scope boundary.

Inside `(...)` blocks, `%VAR%` expands **when the block is parsed**, missing assignments made mid-block. Loops updating variables need delayed expansion; never turn on `EnableDelayedExpansion` carelessly around paths/data containing `!`.

Never write `echo %PASSWORD%` to verify a variable exists. Values containing `&`, `|`, `>`, or newlines can also break CMD command syntax.

## 32. Redirecting stderr in Bash, PowerShell, and CMD Must Be Handled Precisely

In Bash and CMD, common patterns:

```bash
# Command stderr to a separate file:
some_tool 2>tool-errors.log

# stdout to data file, stderr to diagnostics file:
some_tool >tool-data.jsonl 2>tool-errors.log
```

Never run `some_tool` without verifying the right executable and ensuring output targets won't overwrite data you need.

PowerShell supports multi-stream redirection, and native stdout/stderr handling varies by PowerShell version. Pattern:

```powershell
# Path illustration only; do not run nonexistent tools.
# & 'C:\Tools\trusted-tool.exe' 2> '.\tool-errors.log'
```

does not guarantee `tool-errors.log` is secret-free. **Redirection only moves data**, never filters it. In PowerShell, `2>&1` merges error stream into success stream, corrupting JSONL contracts; in Bash/CMD, `2>&1` merges stderr into stdout per redirection order.

When stdout carries machine-readable data, verify **which stream reaches the parser/consumer** before adding any redirection operators.

## 33. Spawning Subprocesses: Never Log Raw argv and Environment

Python example with **allowlisted metadata**:

```python
import subprocess
import sys
import time

started = time.monotonic()
result = subprocess.run(
    [sys.executable, "-c", "import sys; sys.exit(2)"],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    timeout=5,
    check=False,
)

event = {
    "event": "child_finished",
    "tool": "python_demo",
    "exit_code": result.returncode,
    "elapsed_ms": round((time.monotonic() - started) * 1000),
    "stdout_bytes": len(result.stdout),
    "stderr_bytes": len(result.stderr),
}
print(event)
```

This spawns a Python child exiting `2` without touching files. It logs **only selected metadata**, omitting `result.stdout`/`result.stderr` and the raw command line.

Limitation: `stdout=PIPE`, `stderr=PIPE` with `subprocess.run` **buffers all output in RAM**; use only when child output is small and bounded. For large outputs, stream with byte caps or redirect to protected storage.

In real apps, `timeout=5` raises `TimeoutExpired`; catch it explicitly and log `TIMED_OUT` rather than expecting a `CompletedProcess`. Keep secrets out of exception objects, command fields, and raw output logs.

## 34. Bounding Log Size, Rate, and Cardinality

Secrets are not the only hazard. A failing loop can emit millions of log lines:

- Filling disks or spiking collector bills.
- Drowning out critical failure events.
- Slowing the tool until timeouts fire.
- Exhausting RAM when `capture_output=True`.
- Exploding metric/index cardinality when user input enters event names or labels.

Common mitigations:

| Mechanism | Goal |
| --- | --- |
| Rate limiting | Cap events of the same type per time window |
| Sampling | Log a subset of noisy repetitive events |
| Byte/line caps | Prevent single events from growing unboundedly |
| Flagged truncation | Emit `truncated=true`, never pretend output is complete |
| Deduplication | Collapse identical errors with an occurrence count |
| Bounded queues | Prevent infinite memory backlogs |
| Separate audit channel | Preserve critical audit events per policy |

**Truncating output does not make secrets safe**: token prefixes can still be sensitive, and mid-string cuts can break JSON escaping/delimiters. For binary or Unicode text, slice at **encoding/record boundaries** rather than cutting raw bytes blindly and assuming valid JSON.

## 35. Encoding, Newlines, and Unicode Belong in the Log Contract

Automation logs can flow across Bash, Windows PowerShell 5.1, PowerShell 7+, CMD, and native executables. Specify:

```text
encoding=UTF-8
bom=none
newline=LF
format=JSON Lines
timestamp=UTC with explicit offset
one_record_per_line=true
secret_fields=never serialized
```

This is an **example contract** for machine-readable logs. When writing text files, PowerShell versions have different default encodings; `Out-File` in Windows PowerShell 5.1 often defaults to UTF-16LE with BOM, whereas newer PowerShell defaults differently.

Never try to "fix" encoding by switching terminal fonts. A JSONL parser may accept UTF-8 yet reject BOMs or non-JSON `INFO` banners; that is a **bytes/format** bug, not a console font issue.

## 36. Log Injection: Newlines and Control Characters Forge Events

Suppose an application interpolates user input into logs:

```text
INFO login failed for user=<untrusted_input>
```

If input includes a newline followed by `ERROR admin_action_succeeded`, someone reading plain-text logs can be **tricked into believing another event occurred**.

Characters to watch:

- LF/CR and tabs break record/column boundaries.
- ANSI escapes change colors, clear text, or reposition cursors in supporting terminals.
- Control characters/backspaces alter visible text relative to raw bytes.
- Unicode bidi controls reorder visual text misleadingly.
- Huge strings flood screens and hide real events.

Mitigation: use **escaping serializers**, validate event identifiers, strip/render control characters visibly in viewers, and never put raw input in `event` or `level`.

A JSON encoder escapes newlines and quotes inside JSON strings, yet **JSON serialization does not classify sensitive data**. A secret remains a secret even inside valid JSON.

## 37. CI Masking Reduces Blast Radius, Never Guarantees Zero Leaks

Many CI systems **mask/redact registered secrets** when printed to logs. Never assume masking catches everything:

- URL- or base64-encoded or transformed tokens.
- Values split across multiple stream writes.
- Multiline strings or partially truncated secrets.
- Secrets fetched dynamically over the network, unregistered with CI.
- Secrets written into artifacts, caches, test reports, crash dumps, or output files.
- Output copied to dashboards outside CI.
- Logs printed before CI learns the secret value.

The right policy is **never emitting secrets from the application**, treating CI masking purely as defense-in-depth. When runners offer debug/trace flags, check whether they widen what gets logged.

Never drop a real secret into a test command "to check whether CI masks it"; use **fake sentinel strings with obvious markers** in isolated environments.

## 38. One Pipeline Step Can Leak Another Step's Data

In CI or chained scripts:

```text
step 1: secret injected into process
step 2: wrapper invokes native tool
step 3: tool prints diagnostic
step 4: aggregator captures stdout + stderr
step 5: artifact uploader publishes logs
```

Boundaries to inspect:

1. Which **process** receives the secret, and do children inherit it?
2. Does the tool print **argv, headers, URLs, or environment** in error modes?
3. Does the wrapper enable trace/xtrace, echo, or transcripts?
4. Does output pass through auto-`tee`/redirect/cache/artifact uploaders?
5. Does the collector scrub before or after **saving raw bytes**?
6. Who can read those logs and artifacts?

Security requires auditing **the entire byte path**, not only the `print` calls you wrote yourself. An app may never call `print(secret)` yet still leak sensitive headers through a misconfigured HTTP client logger.

## 39. Log Access Permissions and Retention Must Be Defined

When logging to files:

- Store logs inside **controlled directories**, never world-readable locations.
- Verify ownership and ACLs/permissions per platform.
- Never create world-readable files and tighten permissions after writing contents.
- Define retention lifetimes, deletion criteria, and backup handling.
- Ship logs to collectors over secure transport channels.
- Separate long-term audit logs from short-lived debug logs.

On POSIX, `umask` influences new file permissions; on Windows, configure NTFS ACLs explicitly. **Never claim a single `umask` solves all log permissions across containers, volumes, and network shares.**

A file that already held a secret **does not become safe simply by restricting its permissions afterward**. If backed up or uploaded, manage all copies and rotate credentials as appropriate.

## 40. Rotation, Deletion, and Audit Integrity

Log rotation caps file size and age, which is **separate** from secret redaction. Policies may cover:

| Situation | Action |
| --- | --- |
| Log reaches threshold | Rotate/rollover per policy without losing mandatory events |
| Expired debug logs | Purge per retention schedule |
| Mandatory audit events | Retain for required duration with tamper protection |
| Secret discovered in logs | Stop further emission, restrict access, assess copies, rotate credentials |
| Purging leaked logs | Check collectors, archives, backups, artifacts, and distributed copies |

Deleting a file at the source **does not delete copies in backups, filesystem snapshots, or collectors**. Follow formal incident procedures and evidence-preservation rules when exposure occurs.

## 41. What to Do When a Real Secret Appears in Logs?

General workflow (follow your organization's policy):

1. **Stop the leak source**: disable unsafe tracing/logging or isolate the job.
2. **Do not copy-paste further**: never paste leaked log lines into chat, issues, or public tickets.
3. **Notify security contacts** with minimal info, avoiding repeating the secret.
4. **Revoke/rotate affected credentials** through the secret management system.
5. Audit for anomalous access or usage of the credential per investigation policy.
6. Restrict access and remediate **logs/artifacts/backups** per retention, legal, and audit rules.
7. Fix the **root emission path** and add regression tests.

Any real secret printed to a log must be treated as **potentially compromised**, even if the CI UI displays `****`. UI masking does not prove raw copies were purged everywhere.

## 42. Testing Redaction Using Fake Sentinels

Instead of real tokens, define an obviously fake non-credential string:

```text
FAKE_TOKEN_ABC_123_NOT_A_CREDENTIAL
```

Test design:

1. Pass the sentinel into a **secret-marked field**.
2. Run the logger at `INFO`, `DEBUG`, and `ERROR` in a sandbox.
3. Trigger controlled errors across spawn failures, timeouts, nonzero exits, and exceptions.
4. Collect all **stdout, stderr, log files, and artifacts** in the test environment.
5. Assert **zero occurrences of the sentinel** in any emitted output.
6. Test URL-escaped, JSON-escaped, newline-containing, and chunk-split variants **if the architecture emits raw strings anywhere**.
7. Assert **useful operational fields** like event, exit code, and duration remain intact.

Passing a sentinel test **does not prove all secrets are redacted**. It is just one piece alongside data allowlists, path reviews, library log audits, and collector policies.

## 43. Case Study: Bash `set -x` Leaks a Token in CI

**Scenario:** a script pulls `API_TOKEN` from a secret store, then turns on `set -x` to debug an error. When running a command passing the token as a parameter, xtrace prints the **post-expansion** command to stderr.

**Problem:** the author assumed "if the tool doesn't echo the token, it's safe". Yet the outer shell layer logged the arguments before the tool even started.

**Design fix:**

- Never enable xtrace around credential-handling sections.
- Log **event codes, stages, and exit codes** instead of raw argv.
- Pass secrets via tool-supported secret channels rather than command strings.
- Inspect both CI runner tracing and stdout/stderr collectors.
- If a real token leaked, execute **rotation and incident response**, not merely deleting a log line.

Never run `set +x` **after** a token command was traced and claim the leak is fixed: prevention must happen **before the shell expands and prints sensitive commands**.

## 44. Case Study: URL With Access Token Appears in an Exception

**Scenario:** an app calls an API using a query string `?access_token=...`. On connection failure, the HTTP client prints the **full URL** inside the exception, and the wrapper calls `Write-Error $_` or `print(exc)`.

**Problem:** even though the developer never logged the token directly, the library's exception embedded potentially sensitive raw request details.

**Fix:**

1. Use proper authentication headers/mechanisms rather than URL query tokens where supported.
2. Never log raw exception strings when they may contain request details.
3. Log only approved error codes, operation IDs, and HTTP statuses.
4. Where exception details are required, sanitize **before emitting events** per schema and policy.
5. Add negative tests using **fake** URLs/query strings asserting no tokens reach stdout/stderr/collectors.

Never write a naive regex "strip everything after `?` in URLs" and assume safety: URLs also carry userinfo, fragments, encodings, or values outside URLs.

## 45. Case Study: `DEBUG=false` Yet the Logger Enables Verbose Mode

**Scenario:** `.env` contains:

```dotenv
DEBUG=false
```

Python app runs:

```python
# DO NOT use to parse debug from strings:
# debug_enabled = bool(os.environ.get("DEBUG"))
```

Because `"false"` is a non-empty string, `bool("false")` evaluates to `True`. The app unexpectedly turns on verbose logging, potentially emitting restricted data.

**Fix:** parse Booleans explicitly:

```python
import os

raw = os.environ.get("DEBUG", "false").strip().lower()
if raw not in {"true", "false"}:
    raise ValueError("DEBUG must be true or false")

debug_enabled = raw == "true"
```

Even with `debug_enabled=True`, the app must obey **field allowlists and zero secret logging**. Raising verbosity must never weaken data classification rules.

## 46. Case Study: One Log Line Injected Into Three Events

**Scenario:** a user-supplied resource name contains newlines:

```text
resource-name
ERROR deployment_succeeded
INFO fake_job_completed
```

A logger running `printf "INFO resource=%s\n" "$name"` prints three physical lines, tricking readers into seeing the latter two as real events.

**Fix:**

- Never accept untrusted input as event codes or levels.
- Serialize text with a **JSON encoder** so newlines escape inside JSONL strings.
- Cap lengths and strip/escape control characters at display layers.
- Assign event IDs unmodifiable by user input.
- Test CR, LF, ANSI escapes, Unicode bidi controls, and oversized strings.

**Note:** a JSON encoder preserves **record boundaries**; it does not redact sensitive data. A `name` containing an email or token still must be omitted or replaced.

## 47. Case Study: Child Tool Prints Config to stderr on Error

**Scenario:** a wrapper invokes a native CLI, sending stdout to JSONL and stderr to a log file. On failure, the CLI dumps its entire config—including an API key—to stderr.

The wrapper has no `echo $API_TOKEN`, yet secrets leak through **child output**. Redirecting stderr to a file merely moves **where the secret lands**.

Solutions:

1. Check tool docs/flags and disable verbose/config-dumping modes.
2. Upgrade/configure the tool so it logs safely.
3. If the tool cannot guarantee clean stderr, never forward raw stderr to broad-access collectors.
4. Put an adapter/proxy with **source-level parsing and filtering**, and tighten output access rights.
5. If clean sanitization is impossible, **re-evaluate the tool or workflow**.

Never assume secrets live only on stdout. In many CI environments, **both stdout and stderr are captured and displayed**.

## 48. Case Study: Renaming a Log File Does Not Erase Credentials

**Scenario:** a secret accidentally lands in `build.log`. An operator renames it to `build.old` or deletes the current file and closes the incident.

In reality, copies may still exist in:

- Per-step CI job logs.
- Central log collectors and dashboards.
- Artifacts, archives, backups, and snapshots.
- Files already downloaded by users.
- Tickets, chats, or screenshots quoting log snippets.

**Proper handling:** identify emission window and path, stop further leaks, revoke/rotate credentials, restrict viewer access, coordinate with security, and remediate all copies per policy. Never destroy incident evidence contrary to audit/investigation rules.

## 49. Case Study: Logger Drops the Exit Code

**Bash scenario:**

```bash
false
printf '%s\n' 'ERROR command_failed' >&2
rc=$?
printf 'exit_code=%s\n' "$rc" >&2
```

Here `rc` captures `printf`'s success code, **losing `false`'s exit code**. The exact same bug occurs in CMD with `%ERRORLEVEL%` and in PowerShell when reading status after another command.

**Bash fix:**

```bash
false
rc=$?
printf 'ERROR command_failed exit_code=%s\n' "$rc" >&2
exit "$rc"
```

This illustrative script exits with code `1` when saved in a file. Never paste `exit` directly into an important interactive shell; test inside a separate script file.

**Lesson:** log enough info without **corrupting the source of truth for execution status**. Exit codes and structured error handling matter more than seeing the word `ERROR` in a terminal.

## 50. Controlled Logging Design Checklist

Before shipping a workflow to CI/production, verify:

1. **Purpose:** is the log for error debugging, auditing, metrics, or business data? Each needs its own schema/access controls.
2. **Field allowlist:** every event emits only approved fields.
3. **Classification:** which fields are secrets, personal data, or restricted metadata?
4. **Zero secret logging:** never print passwords, tokens, private keys, cookies, Authorization headers, or raw connection strings.
5. **Exit status:** captured right after the command; distinguishes tool failure, timeout, cancellation, and wrapper failure.
6. **Streams:** is stdout reserved for machine-readable data or logs? Is stderr defined and sanitized?
7. **Tracing:** have Bash `set -x`, PowerShell transcripts, CMD echo, and tool verbose flags been reviewed?
8. **Arguments/env:** does anything print `"$@"`, full argv, `env`, `printenv`, `Get-ChildItem Env:`, or `set`?
9. **Child inheritance:** do child processes receive only the secrets they genuinely need?
10. **Exceptions:** could stack traces/URLs/request objects leak secrets?
11. **Masking:** CI maskers are backup only; could encoded/split values slip past?
12. **Encoding:** UTF-8, BOM, newlines, Unicode, and JSONL escaping contracted?
13. **Injection:** how are inputs with CR/LF/ANSI escapes/bidi controls and huge lengths handled?
14. **Volume:** are byte caps, rate limits, and truncation indicators enforced?
15. **Access:** who can read log files, dashboards, artifacts, and backups?
16. **Retention:** do storage/deletion periods match the sensitivity of log contents?
17. **Transport:** do collectors receive logs over secured channels without premature raw copies?
18. **Correlation:** do run IDs, stages, and tool versions suffice for triage without raw payloads?
19. **Incident plan:** if a real secret leaks, who owns containment and rotation?
20. **Tests:** are fake sentinels absent from all outputs across INFO/DEBUG/ERROR and failure branches?

Specifically, if a third-party tool's stderr cannot be controlled, treat it as a **potential leak channel for sensitive data**, not harmless debug text.

## 51. Practice Exercises

Exercises use **fake data** and learner-owned test directories only; never put real tokens, real accounts, customer data, or production environment variables in any output. Snippets containing `exit` must run inside **dedicated test script files**, never pasted directly into an important open shell.

**Exercise 1 — Log contract.** Design a log contract for a backup script: level, event, run ID, UTC timestamp, exit code, duration, output channel, and secret policy.

**Exercise 2 — Classification.** Classify `exit_code`, a fake `run_id`, internal hostname, path containing username, email, API token, and count across four appropriate data sensitivity tiers.

**Exercise 3 — Minimization.** A wrapper logs raw HTTP requests/responses. Refactor it into an event containing stage, status code, response size, and a non-sensitive operation ID.

**Exercise 4 — Levels.** Assign `ERROR`, `WARN`, `INFO`, or `DEBUG` to: retry, tool failure, job start, field validation. Why are secrets still forbidden at `DEBUG`?

**Exercise 5 — JSONL.** Emit three JSON objects, one event per line. Why does printing `Processing...` to stdout break JSONL parsers?

**Exercise 6 — Timing.** Explain the difference between a UTC timestamp and `elapsed_ms`. Why measure duration with a monotonic clock?

**Exercise 7 — Correlation.** Design a fake `run_id` containing no email/session tokens, pass it through three processes, and correlate their logs by ID.

**Exercise 8 — stdout/stderr.** Write a Bash script emitting JSON strictly to stdout and `INFO` logs to stderr; verify output when piped into a consumer.

**Exercise 9 — Exit status.** Fix `false; printf ...; rc=$?` in Bash to preserve `false`'s exit code. Why is logging before reading `$?` a bug?

**Exercise 10 — Masking.** Distinguish omission, redaction, masking, hashing, and rotation. Pick the safest option when logging a secret's value is unnecessary.

**Exercise 11 — Hashing.** Why doesn't hashing an email or short password guarantee anonymity? When should HMAC/tokenization be evaluated instead of plain hashing?

**Exercise 12 — Secret forms.** List at least six channels where a token can enter logs besides `echo`: argv, exceptions, request URLs, headers, child stderr, CI traces...

**Exercise 13 — String masking.** Using fake sentinel `FAKE_TOKEN_ABC_123_NOT_A_CREDENTIAL`, write a function replacing that exact string with `[REDACTED]`, then name three variants it could miss.

**Exercise 14 — Streaming.** A token splits across two stdout chunks. Why is `chunk.replace(token, mask)` unreliable as a streaming redactor?

**Exercise 15 — Environment.** Explain why `env`, `printenv`, `Get-ChildItem Env:`, and bare `set` are unsuitable to write into CI logs holding secrets.

**Exercise 16 — Presence check.** Write a check reporting only whether a test variable exists in Bash and PowerShell without printing its value. When should even `configured` status be kept private?

**Exercise 17 — Child environment.** In Python, build `child_env` from an allowlist of test keys and launch a child that needs no secrets. Why can passing full `os.environ` widen access?

**Exercise 18 — argv.** A CLI supports both `--password=...` and a secret file/secure input. Compare secret exposure via process inspection, traces, and logs across both methods.

**Exercise 19 — History.** Someone types a token in a terminal and deletes the line from history. Why isn't that enough to ensure the secret didn't leak via scrollback, session recordings, or logs?

**Exercise 20 — Bash xtrace.** Using a fake variable in a separate script, observe `set -x` printing commands to stderr. Why never enable xtrace in credential-handling regions?

**Exercise 21 — Bash logger.** Write a `log_event` function taking level, event code, and exit code while rejecting arbitrary raw user strings. Restrict event codes to an allowed character set.

**Exercise 22 — PowerShell streams.** Distinguish success, error, warning, verbose, debug, and information streams. Why doesn't passing `-Verbose` authorize printing secrets?

**Exercise 23 — PowerShell transcripts.** Build a checklist protecting transcripts in a test setup: capture scope, storage path, ACLs, retention, and commands risking credential capture.

**Exercise 24 — PowerShell JSON.** Use `ConvertTo-Json` to emit an object with UTC timestamp, event code, and fake exit code. Distinguish a JSON serializer from data masking.

**Exercise 25 — CMD echo.** Explain which outputs `@echo off` suppresses and which it does not. Why doesn't `setlocal` mean secret encryption or masking?

**Exercise 26 — CMD ERRORLEVEL.** Run `cmd /d /c exit /b 7` in a test batch file, save `%ERRORLEVEL%` immediately, print an ERROR event, and return `7` via `endlocal & exit /b %RC%`.

**Exercise 27 — Redirection.** Compare `some_tool >data.jsonl 2>error.log` with `some_tool 2>&1 | consumer`. When stdout is reserved for JSONL, which preserves the format? Which still requires secret checks?

**Exercise 28 — Python subprocess.** Spawn a Python child exiting `2`, log `elapsed_ms` and byte counts of stdout/stderr, without printing raw output or argv.

**Exercise 29 — Byte limits.** A tool prints 300 MB to stderr in one minute. Why isn't `timeout=60` enough to bound RAM, disk, or log collectors?

**Exercise 30 — Log injection.** Use fake input containing LF and `ERROR fake_success`. Compare string-concatenated logging against a JSON serializer, and identify the serializer's limits.

**Exercise 31 — CI masking.** Use a fake sentinel in a sandbox job to test raw, URL-escaped, JSON-escaped, and chunk-split variants. Why doesn't one passing test prove all secrets are safe?

**Exercise 32 — Incident response.** Describe the steps when a real token lands in logs: halt leak, report, rotate, audit logs/artifacts/backups, and add regression tests. Never repost the secret in your writeup.

**Exercise 33 — Retention.** Contrast debug log retention with audit log retention: who may view, when to rotate/delete, and what happens to backups.

**Exercise 34 — Case study.** A tool raises an exception containing a URL with a query token and the wrapper logs `str(exc)`. Propose a replacement event schema and negative test suite.

**Exercise 35 — Capstone design.** Build a sample workflow invoking an external tool with config/CI inputs, UTF-8 JSONL logging, explicit exit status and timeouts, zero raw argv/env/headers, byte caps, least-privilege log permissions, retention, a secret rotation plan, and sentinel tests. Test success, nonzero, cancel, parse errors, stray stdout lines, child stderr secrets, log injection, and accidentally enabled xtrace. Use fake data only.

## 52. Key Takeaways

- **Logs are an output product with their own contract and access controls**, not a verbatim dump of everything the program touched.
- **Preventing secret emission at the source** is the top priority. Masking/redaction is defense-in-depth only and cannot catch every variant or recall already-sent data.
- **Classify every field**: events, statuses, counts, and durations help; passwords, tokens, private keys, cookies, Authorization headers, and raw payloads must not be logged.
- **Separate machine-readable stdout from diagnostic stderr**, yet remember **stderr is not inherently safe**. Both are captured by CI and collectors.
- **Never enable xtrace/verbose/transcripts carelessly** around credentials. Bash `set -x` prints expanded commands; CMD `@echo off` does not block all output; PowerShell streams do not replace data policies.
- **Never dump entire environments or argv**, as secrets propagate to children, history, process tables, CI logs, and crash reports.
- **Capture exit status immediately after the main tool** before loggers mutate shell status. Printing `ERROR` does not replace an exit code.
- **Use structured loggers/JSON serializers**, UTF-8, UTC/offset timestamps, event codes, and non-sensitive correlation IDs to diagnose without raw payloads.
- **Defend against log injection** across CR/LF, ANSI escapes, Unicode controls, and oversized strings; serializers escape syntax without detecting secrets.
- **Enforce byte caps, rate limits, and clean truncation** to avoid OOM, full disks, and buried critical events.
- **Enforce access control, retention, rotation, and secure transport** across artifacts, collectors, and backups—not merely local source log files.
- **If a real secret leaks, execute incident response and rotate/revoke appropriately**. Renaming or deleting one log file never erases every copy.
- **Test with fake sentinels across all output channels** covering success, failures, timeouts, cancellations, xtrace, child errors, and encoding edge cases.

**Controlled logging and secret redaction** balance diagnosability against exposure risk. A trustworthy automation workflow answers **what it did, at which stage, for how long, and how it ended**, without forcing log readers to inherit **the process's credentials or sensitive data**.
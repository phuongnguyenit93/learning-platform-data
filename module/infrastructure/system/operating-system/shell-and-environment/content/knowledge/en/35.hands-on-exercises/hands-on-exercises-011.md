# Creating a Configuration Report with Secrets Redacted

A diagnostic script reports "the application is using the wrong configuration," so an operator runs `env`, `set`, or `Get-ChildItem Env:` and pastes the full output into CI logs. That report may reveal an unexpected `PATH`, yet it can also expose API tokens, connection-string passwords, access keys, or internal paths. Even if the log is later deleted, those values may already have been copied into artifacts, tickets, monitoring systems, or notifications sent elsewhere.

So how do we provide **enough information to investigate configuration** without moving secrets outside authorized boundaries?

Within the **Hands-on Exercises** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson guides you through designing and testing **secure configuration reports** for command-line environments. It connects environment variables, `PATH`, paths, quoting, command-line arguments, stdin/stdout/stderr, pipelines, exit status, Bash and PowerShell scripts, child processes, and CI/Windows/Unix environments.

**Learning outcomes:** after this lesson, you will be able to:

- Distinguish **diagnostic data** from secrets, personal data, and sensitive metadata.
- Establish an **allowlist-only** policy, outputting no raw values by default.
- Trace from configuration sources to **effective configuration** and report **source/scope/status**.
- Write structured reports in Bash, PowerShell, and Python without dumping the entire environment.
- Redact or **exclude from reports** items like credentials, connection strings, headers, argv, and sensitive paths.
- Audit output, stderr, file permissions, artifact retention, and error/tracing paths before sharing.
- Practice on synthetic data, measuring that fake secret markers **never appear** in any tested output channel.

> **Safety principle:** Examples use fake values only, with no real keys or credentials. Never run commands listing the full environment, process command lines, or real config files to paste into a public report. A report is useful only when it preserves the **accuracy of what is permitted to be disclosed**, not when it dumps as much as possible.

## 1. What Problem Does a Configuration Report Solve?

A report serves to answer questions such as:

- Which **publicly permitted** mode is the application running in?
- Was a key provided, rejected by validation, or falling back to a default?
- Is the effective source a default, config file, environment, CLI, CI variable, or remote configuration?
- Which process, shell/OS, and timestamp produced the inspection result?
- Do the invoked tool's version and path belong to **an approved location**?
- Is there a difference between an interactive terminal and a child process/CI job?

Questions you **should not ask in a broadly shared report** include: "What is the current password?" or "Print the entire environment to compare."

Instead of secret values, a report can usually include **presence flags**, sources, validation statuses, or approved profile names.

## 2. A Debug Report Is Not a Copy of Raw Configuration

Sample **synthetic** raw data:

```text
APP_MODE=staging
APP_TIMEOUT=30
API_TOKEN=DEMO_SECRET_VALUE_DO_NOT_SHARE
DATABASE_URL=postgres://sample-user:DEMO_PASSWORD@db.internal/sample
PATH=/private/toolchain/bin:/usr/bin
```

A safer report:

```json
{
  "report_version": 1,
  "component": "demo-worker",
  "configuration": {
    "APP_MODE": {"status": "valid", "effective": "staging", "source": "environment"},
    "APP_TIMEOUT": {"status": "valid", "effective": 30, "source": "default"},
    "API_TOKEN": {"status": "present", "value": "[REDACTED]"},
    "DATABASE_URL": {"status": "present", "value": "[REDACTED]"},
    "PATH": {"status": "present", "value": "[REDACTED]"}
  }
}
```

The `source` and `effective` fields here are **illustrative examples only**: never infer precedence from environment values if the application's actual resolver uses another source.

An even stronger safeguard is **emitting no `value` field at all for secrets**, reporting only `present` if that fact itself is permitted to be disclosed. Sometimes a secret key's name or existence is itself sensitive; in that case, omit the entire entry.

## 3. Minimal Collection and Purpose Limitation

There are two ways to build a report:

1. **Denylist:** take the full configuration and try to mask keys that "look secret."
2. **Allowlist:** extract **only pre-approved keys and metadata**, dropping everything else up front.

**Allowlist is the better default**. A denylist easily misses names like `SESSION_KEY`, `ACCESS_CREDENTIAL`, `APP_AUTH`, or secrets inside JSON/URLs/arguments without the word "password."

Allowlist example:

| Field | Include in report? | Representation |
| --- | --- | --- |
| `APP_MODE` | Yes, if publicly allowed enum | `development/staging/production` |
| `APP_TIMEOUT` | Yes, if non-sensitive | Parsed, range-checked integer |
| `API_TOKEN` | Conditionally | `present/missing` only, or omit field entirely |
| `DATABASE_URL` | Never raw | Approved, verified connection status only |
| `PATH` | Never raw | Present or not, or an allowlisted class |
| `HOME`, `USERPROFILE` | Never raw | Omit unless strictly required |
| Process `argv` | Never dump | Normalized command/operation class code only |

Any field not on the allowlist must be **excluded from the report**, even if it looks harmless.

## 4. Threat Model: Where Can Secrets Live?

Common places holding sensitive data:

- Environment variables and `.env` files.
- CLI arguments like `--token ...` or `--password=...`.
- URLs with `user:password@host` or query strings containing tokens.
- `Authorization` headers, cookies, session IDs.
- YAML/JSON/TOML/INI config files, including nested objects.
- PEM files, private keys, SSH keys, kubeconfig, or credential stores.
- Process info, crash dumps, traces, stdout, and stderr.
- Paths revealing usernames, tenants, internal repositories, or private endpoints.
- Service diagnostics, database errors, and API response payloads.

A value can be **secret even when its key name gives no hint**. For instance, `X=...` could be a token. Conversely, a key name `API_TOKEN`—even with its value hidden—can reveal integration with a particular service.

**Protection boundaries** must cover content, field names, sources, metadata, and authorized viewers.

## 5. Classify Information Before Writing Code

A proposed classification scale to align with security owners:

| Tier | Examples | How to include in report |
| --- | --- | --- |
| Policy-approved public internal | Approved environment name, app version | May emit with schema and validation |
| Restricted internal | Internal hostname, paths, topology | Summarize or bucket values only |
| Sensitive | User ID, email, account, connection URL | Omit or apply approved transformations |
| Secret | Token, password, private key, session cookie | Never put values into reports |
| Unclassified | Unknown key/structure | **Do not emit** until classified |

Classification depends on the system and organizational policy. **No algorithm looking solely at key names** can reliably spot every secret.

When unsure, it is safer to record **`status=omitted_by_policy`** at an aggregate level rather than printing the first few characters of a value.

## 6. Data-Flow Diagram of a Secure Report

```mermaid
flowchart TD
    A["Config sources: defaults / file / env / CLI / remote"] --> B["Application config resolver"]
    B --> C["Effective configuration in process"]
    C --> D["Select fields via allowlist"]
    D --> E["Parse + validate + classify"]
    E --> F["Projection of permitted metadata only"]
    F --> G["Encode JSON / console-safe output"]
    G --> H["File / CI artifact / diagnostic channel"]
    I["Secret values"] -. "never enter the report" .-> D
```

Key point: a report should use a **safe projection from in-memory data**, not send the entire config to a formatter and then try to find and replace tokens with regex.

If an application exposes an **effective config + source** capability, use a mechanism explicitly engineered for safe disclosure rather than assuming every `--show-config` flag automatically masks credentials.

## 7. Configuration Precedence Must Be Verified

Suppose an app has:

```text
default: APP_MODE=production
config file: APP_MODE=development
environment: APP_MODE=staging
CLI: --mode testing
```

If the app is designed with **default → file → env → CLI** precedence, the effective mode is `testing`. If it prioritizes the config file or ignores CLI, the answer changes.

**Reporting an environment snapshot does not prove the effective source.** The `source` field should only be populated by the application's own resolver or backed by verified evidence.

A key that is set with an invalid value may be rejected in favor of a fallback. In that case, report `status=rejected` alongside `fallback_used=true` if allowed, rather than claiming "environment won."

## 8. Where and When Configuration Can Be Overridden

Timeline points:

```text
T0: launcher supplies environment block
T1: shell startup script alters variables
T2: wrapper sets separate env for child
T3: application reads file + env + CLI
T4: resolver determines effective value
T5: app caches config object / refreshes remote config
T6: report is generated
```

If you sample `APP_MODE` from the shell at T6 while the app uses a cached config from T4, the report may **fail to reflect the state of the failing app**.

Record timestamps, process/job identifiers (if permitted), application version, **load time**, and **config generation/version** when feasible. Avoid logging raw command lines or environments alongside this event.

## 9. Distinguishing Unset, Empty, Invalid, and Redacted

A report needs to represent distinct states accurately:

| State | Meaning | Example representation |
| --- | --- | --- |
| `missing` | Key not provided in the examined source | `{"status":"missing"}` |
| `empty` | Key present with an empty string | `{"status":"empty"}` |
| `valid` | Parsed/validated against schema | `{"status":"valid"}` |
| `invalid` | Has a value failing validation | `{"status":"invalid"}` |
| `present` | Has data without exposing value | `{"status":"present"}` |
| `redacted` | Field kept in masked form | `{"status":"redacted"}` |
| `omitted` | Field not permitted in output | No entry in report |

**`missing` is not `empty`**, and `redacted` does not mean the source data does not exist. Reporting everything as `null` destroys troubleshooting value.

For secrets, even **`present` is often disallowed from disclosure**. Policy may require omitting the field altogether instead of showing `present=false/true`.

## 10. Masking Values Is Not Enough: Key Names Can Be Sensitive Too

Suppose a service uses `PAYMENT_PROVIDER_PRIVATE_TOKEN`. If a report prints:

```json
{"PAYMENT_PROVIDER_PRIVATE_TOKEN": "[REDACTED]"}
```

it has already revealed the presence of a specific integration. If that is disallowed, choose a grouped representation:

```json
{"credentials_status": "configured"}
```

and only when policy permits disclosing **credential status**. Even better in a fully public report:

```json
{"configuration_health": "ok"}
```

Do not assume "masking the value makes it safe." The audience, report purpose, and sharing scope determine what metadata may be exposed.

## 11. Partial Token Masking Is Not Safe by Default

Displays like:

```text
token: abcd********
token: ********wxyz
secret_length: 48
token_sha256: ...
```

still expose prefixes, suffixes, lengths, or stable identifiers. Even a short slice of a token can correlate events, assist guessing, or violate policy.

**Default rule:** do not output prefixes, suffixes, lengths, or hashes of secrets. If a security team genuinely needs to verify whether secrets rotated or match, use an approved mechanism such as a secret-version identifier or an HMAC with a separately managed key, clear scope, and expiration.

Plain hashes (unsalted `SHA-256`) are **not safe anonymization** for values with small guess spaces such as environment names, emails, hostnames, or weak passwords.

## 12. Redact Before or After Writing Logs?

Compare two flows:

```text
Wrong:
raw config → raw log file → regex redact → public report

Better:
raw config (in process) → allowlisted projection
                        → JSON encoder → allowed report storage
```

If raw data is written to a temp file and redacted later, the secret has already hit disk, page cache, backups, crash dumps, or collectors. Deleting the raw file does not guarantee all copies vanish.

**Do not create raw config copies solely to generate reports.** If sensitive files must be processed in another administrative workflow, that is a separate task with restricted access and storage—not part of creating a shareable report.

## 13. Regex String Redaction Is a Supplement, Not the Primary Policy

A regex such as:

```text
(?i)(password|token|secret)=\S+
```

easily misses:

- JSON keys/values, nested YAML keys, or XML attributes.
- `Authorization: Bearer ...` headers, HTTP Basic auth, or cookies.
- URL queries with `&` separators and encoded characters.
- Multi-line credentials and PEM keys.
- Values partially overlapping other text.
- Secrets printed in base64/URL encoding or escaped formats.

Regexes can also **over-redact** non-sensitive values and corrupt diagnostics. When data structure is known, **parse by format** and pick schema-approved fields. For unstructured raw error messages, supplemental redaction helps, yet **cannot guarantee zero secrets**; better not to emit raw messages to wide-access channels.

## 14. Nested Configuration and Duplicate Keys

Synthetic example:

```json
{
  "service": {
    "mode": "testing",
    "auth": {
      "token": "DEMO_SECRET_VALUE_DO_NOT_SHARE"
    }
  },
  "database": {
    "dsn": "postgres://demo:DEMO_PASSWORD@db.invalid/demo"
  }
}
```

Scanning only top-level keys to mask `token` is insufficient. Nested fields like `database.dsn`, `plugins[*].credentials`, or custom list configs still harbor secrets.

Use a **schema path allowlist**: for example, export only `service.mode` when its value belongs to an approved enum. Do not "allowlist `service`" and dump its entire child object.

With untrusted YAML/JSON, also watch duplicate keys, aliases, and merge behavior across parsers and versions. Two parsers can pick different winners on duplicate keys; base reports on the **effective config from the actual parser in use** and surface schema errors rather than guessing.

## 15. Do Not Treat URLs as "Non-Secret" Fields

A URL can contain:

```text
https://user:DEMO_PASSWORD@internal.invalid/api?token=DEMO_TOKEN
```

Even without credentials, hostnames, paths, tenant IDs, and query parameters can reveal internal info. Never just strip `user:password@` and emit the rest.

If the diagnostic goal is knowing **which environment endpoint** the app uses, map it to an allowlisted label:

```text
https://api.test.invalid    -> endpoint_class=testing
https://api.prod.invalid    -> endpoint_class=production
anything else              -> endpoint_class=unrecognized
```

These hostnames are **illustrative placeholders**. In real applications, mappings must come from trusted configuration and match strictly per policy. Never let users pick a "safe label" for an untrusted URL.

## 16. Filesystem Paths Can Leak Information Too

Example paths:

```text
C:\Users\SomePerson\CompanyProject\config.json
/home/someone/customer-acme/credentials
/mnt/internal-share/production-reports
```

They can expose usernames, customers, system layouts, or internal namespaces. A configuration report **should not print raw `PWD`, `HOME`, `USERPROFILE`, `PATH`, or working directories by default**.

If path checks are required, report status classes instead:

```json
{
  "working_directory": {"class": "approved_workspace", "status": "exists"},
  "executable": {"class": "managed_toolchain"}
}
```

The `approved_workspace` class is valid only when **verified against filesystem/path policy**, not naive string prefixes or substring checks bypassed by symlinks/junctions. Never infer safe filesystem permissions from a path string alone.

## 17. Exit Status, Stdout, and Stderr Must Be Protected Equally

A program may emit clean JSON on stdout yet leak raw config to stderr on error:

```text
stdout: {"status":"validation_failed"}
stderr: Invalid database URL: postgres://user:DEMO_PASSWORD@host/db
```

If CI collects both streams, secrets still leak. A secure report must cover:

- Stdout/stderr content from **the report generator itself**.
- Exceptions and stack traces.
- Exit codes and error classifications.
- Wrapper shells, CI runners, and process logs.
- Temporary files/artifacts created before final report output.

Represent failures with **defined error codes** like `CONFIG_PARSE_INVALID`, rather than emitting raw exception messages by default.

## 18. Never Enable `set -x` Around Secrets in Bash

In Bash, `set -x` logs commands after expansion. If a script contains:

```bash
# Do not run in environments holding real secrets:
# set -x
# some_client --token "$API_TOKEN"
```

shell tracing can expose the token to stderr. Likewise, `bash -x`, `echo "$API_TOKEN"`, `printf '%q' "$API_TOKEN"`, or `declare -p API_TOKEN` can all write content to output.

To diagnose "was a token supplied?", use only:

```bash
if [[ ${DEMO_API_TOKEN+x} == x ]]; then
    printf '%s\n' 'demo_token_status=present'
else
    printf '%s\n' 'demo_token_status=missing'
fi
```

This uses a **fake key whose status reporting is permitted**. `${VAR+x}` distinguishes unset from set (even if set to an empty string). Never replace this with `env | grep TOKEN`: `env` writes the entire environment into the pipe, where tools or traces may capture it.

## 19. Bash: Minimal Report Without Printing Raw Environment

This sample **prints only static fields and validated enums**; it writes no files and requires no special privileges:

```bash
#!/usr/bin/env bash
set -euo pipefail

mode_status=missing
mode_label=not_reported

if [[ ${APP_MODE+x} == x ]]; then
    if [[ -z $APP_MODE ]]; then
        mode_status=empty
    else
        case "$APP_MODE" in
            development|staging|production)
                mode_status=valid
                mode_label=$APP_MODE
                ;;
            *)
                mode_status=invalid
                # Do not print APP_MODE if outside the enum.
                ;;
        esac
    fi
fi

token_status=missing
if [[ ${DEMO_API_TOKEN+x} == x ]]; then
    token_status=present
fi

printf 'report_version=%s\n' 1
printf 'mode_status=%s\n' "$mode_status"
printf 'mode_label=%s\n' "$mode_label"
printf 'demo_token_status=%s\n' "$token_status"
```

Report `demo_token_status` only when the report's recipient is authorized to know that key exists. Otherwise, **remove both lines** checking/printing the token status altogether.

**Key property:** even if `APP_MODE` holds newlines, shell metacharacters, or JSON-like text, it is only **matched against an enum** and never printed verbatim; output remains within a fixed set of labels. Never interpolate unverified values into shell commands or filenames.

## 20. Bash: Avoid Printing Full `PATH` When Checking Tool Availability

If the goal is checking a managed tool:

```bash
tool_status=missing
if command -v grep >/dev/null 2>&1; then
    tool_status=available
fi
printf 'grep_lookup_status=%s\n' "$tool_status"
```

This only shows **a lookup** succeeded in the shell's environment; it does not prove the executable's exact path, version, write permissions, or package provenance. `command -v` can resolve builtins, functions, or executables depending on name.

To prove "the exact org-approved tool," use an **explicit executable path** and verify provenance with trusted mechanisms; emit a label such as `managed_toolchain` once verified. Do not print raw `PATH` to hunt differences, as it may disclose user paths, project directories, or internal mounts.

## 21. Bash: Avoid Dumping Variables with `set`, `export -p`, or `declare -p`

The following commands can expose secrets:

```bash
# Do not put output into shared reports:
# env
# printenv
# set
# export -p
# declare -p
```

`set` also lists shell functions and **unexported** variables, widening disclosure. Values containing newlines, quotes, or escapes can also break text grepping/parsing.

When checking a known variable name, use a **targeted presence check**; when needing a subset of config, call the **application's API** or read approved keys individually through a schema-backed parser.

Never pipe `env` into `grep -v TOKEN`: secrets may live under other keys, token lines may be split/encoded, and the command still dumps the entire environment down the pipe.

## 22. Bash: Write Test Reports to Temporary Space, Not Active Files

Example operating strictly inside **a newly created runner directory**:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

# TMPDIR must be a trusted temp area controlled by the runner.
report_root=$(mktemp -d "${TMPDIR:-/tmp}/config-report.XXXXXXXX") || exit 1

cleanup() {
    rm -f -- "$report_root/report.txt"
    rmdir -- "$report_root"
}
trap cleanup EXIT

mode_status=missing
if [[ ${APP_MODE+x} == x ]]; then
    mode_status=present
fi

{
    printf 'report_version=1\n'
    printf 'mode_presence=%s\n' "$mode_status"
    printf 'values_exported=no\n'
} > "$report_root/report.txt"

# Test reads only allowed content, creating no long-lived artifact.
cat -- "$report_root/report.txt"
```

`mktemp -d` and `rm`/`rmdir` flags have subtle differences across GNU/BSD/BusyBox; verify implementations before use. `trap EXIT` may not execute on `SIGKILL` or power loss. If a report must be persisted long-term, define **dedicated destinations and access permissions**; never substitute `.`, `$HOME`, or production paths for `report_root`.

Avoid habitual `rm -rf "$report_root"`. Removing known files individually and then calling `rmdir` fails loudly if unexpected files appear in `report_root`, making demos safer.

## 23. Bash: Emit Valid JSON from Normalized Data

Concatenating raw strings into JSON usually breaks because `"`, `\`, tabs, newlines, and Unicode require proper escaping. However, **values drawn from fixed enums** can be inserted in a tightly bounded format:

```bash
#!/usr/bin/env bash
set -euo pipefail

mode_label=not_reported
case "${APP_MODE-}" in
    development|staging|production)
        mode_label=$APP_MODE
        ;;
esac

# mode_label always belongs to four fixed literals.
printf '{"report_version":1,"mode_class":"%s"}\n' "$mode_label"
```

This is **not a general-purpose JSON encoder**. Do not apply this `printf` pattern to arbitrary values, file paths, error strings, or external inputs. For multi-field/structured reports, use a **JSON serializer** in PowerShell/Python/Node or a trusted library.

Always separate **validation/classification** from **encoding**. A JSON parser does not automatically strip secrets; a sanitizer does not guarantee valid JSON syntax.

## 24. PowerShell: `Env:` and PowerShell Variables Are Separate Layers

In PowerShell:

```powershell
$DemoLabel = 'local-variable'
$env:APP_MODE = 'staging'

# Emit only the test-created label.
Write-Output 'demo_scope_check=complete'
```

`$DemoLabel` is a PowerShell variable; `$env:APP_MODE` belongs to the PowerShell process environment. Child processes can inherit the environment at creation, whereas PowerShell local/script/module scopes have distinct semantics.

Do not use:

```powershell
# Avoid when generating shared reports:
# Get-ChildItem Env:
# Get-Variable | Format-List *
# Get-ChildItem Env: | ConvertTo-Json
```

Those commands can print raw values and add session details. Build a **new report object** containing only needed safe properties.

## 25. PowerShell: Report Objects Containing Allowlisted Values Only

Example with `APP_MODE` as an approved enum:

```powershell
$modeStatus = 'missing'
$modeClass = 'not_reported'
$raw = [Environment]::GetEnvironmentVariable('APP_MODE', 'Process')

if ($null -ne $raw) {
    if ($raw.Length -eq 0) {
        $modeStatus = 'empty'
    }
    elseif (@('development','staging','production') -ccontains $raw) {
        $modeStatus = 'valid'
        $modeClass = $raw
    }
    else {
        $modeStatus = 'invalid'
    }
}

$report = [pscustomobject]@{
    report_version = 1
    mode_status    = $modeStatus
    mode_class     = $modeClass
}

$report | ConvertTo-Json -Depth 3
```

`ConvertTo-Json` handles JSON structural escaping, but **does not automatically redact secrets**. Safety here comes from `$report` containing only fixed literals or validated enums.

On Windows PowerShell 5.1, representing empty environment variables can differ from newer PowerShell versions. Tests should note the exact runtime; `null` typically represents unset, while empty-string behavior depends on the API and assignment method.

## 26. PowerShell: Detecting Presence Without Printing Tokens

In a test using a **fake key**, you can do:

```powershell
$item = Get-Item -Path Env:DEMO_API_TOKEN -ErrorAction SilentlyContinue
$tokenStatus = if ($null -eq $item) { 'missing' } else { 'present' }

$report = [pscustomobject]@{
    report_version = 1
    demo_token_status = $tokenStatus
}
$report | ConvertTo-Json
```

Never access `$item.Value` or send the `$item` object itself to output; the environment object contains the value. A common incident occurs when debugging with `Write-Host $item`, `Format-List *`, or serializing the entire object, accidentally bypassing the minimal report design.

Key presence may enter the report only when approved. For more sensitive keys, output only an **application-generated health summary**, or emit no indicator at all.

## 27. PowerShell: Distinguishing Process/User/Machine Scopes on Windows

Windows stores environment variables in multiple locations. This snippet **queries only presence of a fake key**:

```powershell
$key = 'DEMO_MODE'
$scopes = @('Process','User','Machine')

$rows = foreach ($scope in $scopes) {
    $value = [Environment]::GetEnvironmentVariable($key, $scope)
    [pscustomobject]@{
        scope = $scope
        status = if ($null -eq $value) { 'missing' } else { 'present' }
    }
}

$rows | ConvertTo-Json -Depth 3
```

Run this example only on Windows and **when disclosing per-scope key presence is allowed**. On PowerShell running on Linux/macOS, Windows-style `User`/`Machine` targets behave differently or lack Windows registry backing.

**Process/User/Machine results do not by themselves tell you what value the application uses.** A started process has its own environment snapshot, and apps can prioritize CLI/config files over the environment.

## 28. PowerShell: Creating Report Files with Explicit Permissions and Lifecycle

Create a JSON file in **the trial's temporary directory** rather than writing to the shared CWD:

```powershell
$parent = [System.IO.Path]::GetTempPath()
$testRoot = Join-Path $parent ([System.IO.Path]::GetRandomFileName())
$testRoot = (New-Item -ItemType Directory -Path $testRoot -ErrorAction Stop).FullName

$reportFile = Join-Path $testRoot 'report.json'
try {
    $report = [pscustomobject]@{
        report_version = 1
        mode_status = 'not_reported'
        secrets_exported = $false
    }
    $json = $report | ConvertTo-Json -Depth 3
    Set-Content -LiteralPath $reportFile -Value $json -Encoding UTF8

    # Read only the file created inside the trial root.
    Get-Content -LiteralPath $reportFile
}
finally {
    Remove-Item -LiteralPath $reportFile -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $testRoot -ErrorAction Stop
}
```

**This is a temporary-file demo, not a production permission-granting procedure.** Actual read/write permissions depend on Windows ACLs, Unix permissions, PowerShell version, and filesystem. `-Encoding UTF8` in Windows PowerShell 5.1 can emit a BOM whereas PowerShell 7+ generally omits it; if exact bytes matter for reports, check versions.

In `finally`, clean up only known objects; never use `-Recurse -Force` on unverified paths to mask cleanup errors. Reports meant for retention require dedicated **destinations, viewer permissions, and retention policies**.

## 29. Python: JSON Reports from Allowlists and Enums

Standard Python produces structured data without manual JSON concatenation. This example **does not dump `os.environ`**:

```python
import json
import os
import re
from datetime import datetime, timezone

MODE_ALLOWED = {"development", "staging", "production"}

def classify_mode():
    if "APP_MODE" not in os.environ:
        return {"status": "missing", "class": "not_reported"}
    raw = os.environ["APP_MODE"]
    if raw == "":
        return {"status": "empty", "class": "not_reported"}
    if raw in MODE_ALLOWED:
        return {"status": "valid", "class": raw}
    return {"status": "invalid", "class": "not_reported"}

def classify_port():
    if "APP_PORT" not in os.environ:
        return {"status": "missing"}
    raw = os.environ["APP_PORT"]
    if not re.fullmatch(r"[0-9]{1,5}", raw):
        return {"status": "invalid"}
    number = int(raw)
    if not 1 <= number <= 65535:
        return {"status": "invalid"}
    return {"status": "valid", "value": number}

def build_report():
    return {
        "report_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "kind": "process_environment_snapshot",
        "config": {
            "APP_MODE": classify_mode(),
            "APP_PORT": classify_port(),
            "DEMO_API_TOKEN": {
                "status": (
                    "present" if "DEMO_API_TOKEN" in os.environ else "missing"
                )
            },
        },
    }

print(json.dumps(build_report(), ensure_ascii=False, sort_keys=True))
```

This is a **Python-process environment snapshot report**; it does not pretend to know another application's effective config resolver. To report source/precedence, use the **application's own resolver API** or verified evidence rather than guessing from environment keys.

**When moving to production:** replace `DEMO_API_TOKEN` with a policy-appropriate summary field or **remove it completely**. Never let callers inject arbitrary keys into `build_report()`.

## 30. Why Does the Python Code Above Avoid Leaking Strange Inputs?

Look at the branches:

- `APP_MODE` is emitted verbatim only when equal to **one of three enum literals**.
- Unexpected inputs, newlines, quoted strings, or fake tokens are classified `invalid` and **never placed in the report**.
- `APP_PORT` is converted to integer only after matching **1–5 ASCII `0–9` characters** and checking range; raw input is never printed in a `ValueError`.
- `DEMO_API_TOKEN` checks **key membership only**, never reading and printing its value.
- `json.dumps` handles JSON encoding of the constructed **projection**.

Suppose someone sets `APP_MODE` to `staging\nDEMO_SECRET_VALUE_DO_NOT_SHARE`. The code will not emit two lines in the report because the value fails the allowlist. **Dropping non-matching values before serialization** minimizes risk.

One vital condition: surrounding imports, wrappers, and logging **must not dump the environment themselves**. A safe `build_report` function is not enough if a framework enables debug middleware logging every request/config.

## 31. Python: Distinguishing "Key Absent" from "Empty Value"

Do not write:

```python
# Incorrect if distinction is needed:
# status = "present" if os.environ.get("APP_MODE") else "missing"
```

because `os.environ.get` returns an empty string when a key is set empty, and Python treats empty strings as falsy. Use instead:

```python
if "APP_MODE" not in os.environ:
    status = "missing"
elif os.environ["APP_MODE"] == "":
    status = "empty"
else:
    status = "present"
```

This logic applies specifically to the **environment readable by the current process**. It does not explain whether the app parses the value into a Boolean/number or falls back under other rules. For secrets, distinguishing empty from missing can also be sensitive; include it only if permitted by policy.

## 32. Parse Errors Must Never Embed Raw Values in Exceptions

A design flaw:

```python
# Do not do this with sensitive data:
# raise ValueError(f"Invalid value: {raw_config_value}")
```

As the exception bubbles up to the framework, `raw_config_value` can end up in stderr, tracing, or error tracking.

Safer pattern:

```python
def read_mode(raw):
    allowed = {"development", "staging", "production"}
    if raw not in allowed:
        raise ValueError("CONFIG_MODE_INVALID")
    return raw
```

In reports, emit only **approved error codes and field categories**. If investigating actual inputs is necessary, use a separate tightly controlled admin channel rather than putting raw contents in shared reports.

**Never assume third-party exceptions are safe:** libraries can embed URLs, queries, or credentials in error messages. Wrappers should map exceptions to **fixed error codes**, paired with schema-controlled minimal logging.

## 33. A JSON Serializer Is a Formatter, Not a Sanitizer

`json.dumps`, `ConvertTo-Json`, and YAML/JSON libraries encode strings containing secrets **very accurately**. They do not understand security policy.

Responsibility flow:

```text
Original config object
    |
    +--> Validate/resolve actual config
    |
    +--> Safe projection: permitted fields only
                |
                +--> Serialize JSON
                            |
                            +--> Write to allowed destination
```

Do not do:

```python
# Unsafe when raw_config contains secrets:
# json.dumps(raw_config, default=str)
```

A perfectly valid JSON encoder given raw secrets produces an **equally valid copy of the secrets in the report**.

## 34. CLI Arguments Can Leak Even When Environment Is Masked

Many applications invoke external tools with arguments containing:

```text
--password DEMO_PASSWORD
--api-key=DEMO_TOKEN
--connection=postgres://user:DEMO_PASSWORD@db.invalid/demo
```

Process command lines can be observed through OS tools, crash dumps, or build logs depending on permissions and runtimes. **Never include full argv in reports** "to compare runs."

Use instead:

```json
{
  "invocation": {
    "operation_class": "validate_configuration",
    "argument_schema_version": 2,
    "required_arguments_present": true
  }
}
```

Fields must be assigned by the program from known options; never read a raw argument and trust it as an operation class. For secrets, prefer dedicated APIs, protected stdin/pipes, or tool-supported secret managers instead of placing tokens in command-line arguments.

## 35. `PATH`, Shell Profiles, and Startup Scripts Must Be Reported at Class Level

An application runs differently across:

- Bash login vs interactive/non-interactive sessions.
- PowerShell 5.1 vs PowerShell 7+ with different profiles.
- Shells in IDEs, SSH sessions, `cron`, `systemd`, and CI.
- Windows `Process/User/Machine` environments.

For troubleshooting, sometimes you only need answers like:

```json
{
  "launcher": "ci_job",
  "shell_family": "bash",
  "terminal_attached": false,
  "toolchain_class": "managed",
  "startup_config_source": "runner_configuration"
}
```

Record these labels only when backed by evidence. A Python process reading `SHELL` from the environment **cannot infer** which shell actually launched it. A PowerShell process should not assume a `$PROFILE` path existing proves the profile was loaded.

Never print `~/.bashrc` or PowerShell profiles verbatim; their contents can contain direct secret exports, wrappers, or URLs with tokens.

## 36. Reports from Child Processes Must State Which Scope They Observe

In Bash:

```bash
export APP_MODE=staging
env APP_MODE=testing bash -c '
    case "$APP_MODE" in
        development|staging|production) printf "mode_class=%s\n" "$APP_MODE" ;;
        *) printf "%s\n" "mode_class=not_reported" ;;
    esac
'
```

Example using mock values. Output shows the **child was given `testing`**, while the parent shell still holds `staging` and the real app may have a different resolver.

The report should note:

```text
scope=child_process_environment
source=launcher_override
mode_class=testing
```

**Source `"launcher_override"` is valid only because in this example we explicitly created the override.** Never conclude source from a bare child `printenv` without additional evidence.

If the child launches another process, wrappers may change variables again. Report the **timestamp and context** of each observation rather than stitching disparate snapshots into a fictional "effective config."

## 37. Pipes Do Not Sanitize Data Flowing Through Them

Consider a pipeline pattern not to use with sensitive config:

```bash
# DO NOT run on real data:
# env | sed 's/TOKEN=.*/TOKEN=[REDACTED]/' | tee report.txt
```

Before `sed` processes anything, the entire environment has passed through stdout/the pipe. Another variable like `SESSION_KEY` goes unmasked. `tee` then saves output, and debug/tracing may record extra copies.

Instead of **raw stream → filter**, build **safe projection → stdout** from a schema-aware program. If a text filter is needed for already-selected messages, treat it as a secondary layer rather than the sole security boundary.

**Stderr is also a data flow:** while a pipeline forwards stdout, errors from the first command can still reach the terminal or CI logs. Never judge safety by inspecting only the final output file.

## 38. CI Masking Does Not Replace Safe Report Structure

Many CI systems mask secrets in logs. That is helpful, not an excuse to print raw values:

- Secrets can be reformatted, encoded, truncated, or split across chunks.
- Secrets can land in artifacts, cache files, or output of other tools.
- Newly rotated secrets might not yet be registered with the masking engine.
- Variable names, endpoints, and context still leak metadata around masked portions.
- Artifacts often have different viewer permissions and retention from job console logs.

In CI, configure **jobs reading only required fields**, run with least privilege, and emit allowlisted JSON reports. If real secrets are ever printed, notify security teams and rotate/revoke per policy; deleting one log line does not scrub copies already delivered elsewhere.

Never enable `set -x`, `Write-Host $env:...`, `printenv`, or debug-echo raw payloads to "check if CI masking works" with real secrets.

## 39. PowerShell Transcripts, Verbose, and Debugging Create Leak Channels

PowerShell features such as `Start-Transcript`, `Write-Verbose`, `Write-Debug`, error records, and module diagnostics can capture command text, output, or values intentionally printed by a script.

**Do not treat `SecureString` or a custom object as guaranteeing a safe report** if subsequent transformations expose contents. Never put `Format-List *` or raw object serialization into error branches.

A clean status-reporting pattern:

```powershell
$report = [pscustomobject]@{
    report_version = 1
    validation_status = 'passed'
    sensitive_values_exported = $false
}
$report | ConvertTo-Json
```

The `sensitive_values_exported=false` field is only **a claim by the program**, not proof the whole job is clean; inspect transcripts, stderr, and earlier steps for raw writes.

## 40. Docker, Kubernetes, and Remote Runtimes Have Separate Metadata

Container and orchestration workloads receive secrets via environments, mounted files, service accounts, and secret stores. Inspection commands can expose far more than needed:

```text
docker inspect ...
kubectl describe ...
kubectl get ... -o yaml
```

Do not paste raw results into reports without understanding contents and access permissions. Even without secret values, namespaces, pod names, mounts, image registries, or service accounts can be sensitive internal metadata.

A shareable report might state only:

```json
{
  "runtime_class": "container",
  "config_source_class": "orchestrator",
  "secret_configuration": "validated_by_runtime"
}
```

Use `validated_by_runtime` only if the system has a **trusted validation step**. Never assume a volume mount named `secret` means the secret is valid.

## 41. SSH and Remote Diagnostics: Two Systems, Two Disclosure Scopes

When running a diagnostic script over SSH:

```text
local terminal → ssh client → network → remote session → child program
                                                      |
                                                  stdout/stderr
                                                      |
                                                returned locally
```

Avoid sending raw `env` from remote machines back to local terminals or CI. A remote host has its own secret stores, user profiles, and accounts; that data may fall under completely different authorization boundaries.

Reports should reflect **approved host classes or environment identifiers**, never printing FQDNs, usernames, home directories, or process arguments by default.

When using `ssh host "command string"`, also mind quoting and shell parsing on both local and remote ends: user input must never become command text. A safe report **does not fix remote command injection** in the launcher.

## 42. Permissions, Audience, and Retention Are Part of Redaction

Even a clean report requires deciding:

1. **Who may read it?** Operators only, an internal team, or public docs?
2. **Where is it stored?** Temp file, CI artifact, ticket, or log collector?
3. **For how long?** Defined retention policy, not indefinitely.
4. **Who can modify it?** Prevent tampering that makes people trust forged reports.
5. **How is it shared?** Are workspace/project/tenant limits and download permissions enforced?
6. **How is it deleted or revoked?** Attach report IDs and audit trails when supported.

On Unix, `umask 077` and file modes like `0600` narrow local readability; on Windows, examine ACLs. **Temporary file permissions do not protect contents once uploaded to an artifact store.**

No JSON schema replaces access control and retention. A report reasonable for an operations team may still be far too detailed for a public issue.

## 43. Designing a Versioned Report Schema with Clear Semantics

A shared schema across environments might look like:

```json
{
  "schema_version": 1,
  "report_type": "configuration_diagnostics",
  "component_class": "batch_worker",
  "runtime_class": "linux_process",
  "observations": {
    "mode": {
      "status": "valid",
      "value_class": "staging",
      "source_class": "resolved_from_environment"
    },
    "retry_limit": {
      "status": "valid",
      "value": 3,
      "source_class": "application_default"
    },
    "credentials": {
      "status": "checked",
      "value_exported": false
    }
  },
  "raw_environment_included": false
}
```

This is **mock data**, not proof that `source` is verified simply by finding a key in the environment. In real implementations, `source_class` must come from the resolver or verified instrumentation.

**Schema rules:**

- Fixed field names defined in trusted code, never arbitrary client-supplied keys.
- Fields hold **validated enums or numbers**; other fields carry status only.
- Exclude raw `argv`, `env`, `URL`, `file paths`, and `exception_message`.
- Include a version so readers understand changes without brittle regex parsing.
- Every field has a **defined sensitivity tier and allowed audience**.
- When evidence is lacking, record `unknown/unverified` rather than guessing sources.

`raw_environment_included=false` is likewise just an assertion by the generator. Security audits must still inspect side channels emitted during execution.

## 44. Report Validation: Schema, Size, and Data Types

Before emitting a report:

1. Verify all keys are in the allowlist with **no unexpected fields**.
2. Verify `schema_version` is a supported integer.
3. Verify `status` and `source_class` belong to defined enums.
4. Verify a value field appears **only when permitted for that field**.
5. Verify strings have bounded lengths from synthetic inputs; never copy raw messages.
6. Verify total report size limits to prevent log flooding and bloated artifacts.
7. Never serialize the original object via a fallback serializer if projection fails.
8. If validation fails, **never fall back to dumping full config**.

In Python:

```python
ALLOWED_TOP_LEVEL = {
    "schema_version", "report_type", "component_class",
    "runtime_class", "observations", "raw_environment_included",
}

def validate_report_shape(report):
    if set(report) != ALLOWED_TOP_LEVEL:
        raise ValueError("REPORT_SCHEMA_INVALID")
    if report["schema_version"] != 1:
        raise ValueError("REPORT_SCHEMA_UNSUPPORTED")
    if report["raw_environment_included"] is not False:
        raise ValueError("REPORT_POLICY_INVALID")
```

This is only a **top-level shape check**: real programs must also validate nested `observations`, types, enum values, field-level permissions, and byte limits. Do not treat a Boolean flag as proof that secrets did not leak.

## 45. Testing with Fake Sentinel Secrets to Detect Leaks

A test suite should use **completely synthetic** values, such as:

```text
FAKE_SENTINEL_TOKEN_DO_NOT_COPY_7X9
FAKE_SENTINEL_PASSWORD_DO_NOT_COPY_4Q2
```

Place these markers in an **isolated test environment**, then run the report generator. Verify the marker never appears in:

- stdout;
- stderr;
- output JSON files;
- temporary artifacts and test logs created by the program;
- error messages when configuration is rejected.

**Never use real tokens to test secret-redaction systems.** If a raw value gets printed, you have committed the exact leak you meant to prevent.

Not finding a sentinel **only provides evidence for the tested case**; it does not prove every encoding, branch, or integration is safe. Allowlist/permission-based systems still require code review and additional tests.

## 46. Automated Tests for the Python Report in Section 29

Suppose the Python code from section 29 is saved as `report.py` in a **sandbox containing only study code**. The test invokes the current Python interpreter via a known executable path:

```python
import json
import os
import subprocess
import sys

fake_secret = "FAKE_SENTINEL_TOKEN_DO_NOT_COPY_7X9"
child_env = {
    "APP_MODE": "bad\n" + fake_secret,
    "APP_PORT": fake_secret,
    "DEMO_API_TOKEN": fake_secret,
}

# Some Windows runtimes require SystemRoot for stable process creation.
if os.name == "nt" and "SystemRoot" in os.environ:
    child_env["SystemRoot"] = os.environ["SystemRoot"]

result = subprocess.run(
    [sys.executable, "report.py"],
    env=child_env,
    capture_output=True,
    text=True,
    timeout=5,
    check=True,
)

combined = result.stdout + result.stderr
assert fake_secret not in combined
report = json.loads(result.stdout)
assert report["config"]["APP_MODE"]["status"] == "invalid"
assert report["config"]["APP_PORT"]["status"] == "invalid"
assert report["config"]["DEMO_API_TOKEN"]["status"] == "present"
assert "value" not in report["config"]["DEMO_API_TOKEN"]
```

**Condition:** `report.py` must be the report generator written from the example, not an arbitrary filename in CWD outside the lesson scope. `subprocess` with `shell=False` avoids invoking a shell to parse markers, and the child environment is curated selectively.

This test checks output and part of the schema. If the program also writes files, talks over the network, or logs elsewhere, add checks for **those channels**; never declare the whole system safe from `stdout/stderr` alone.

## 47. Negative Tests: Diverse Untrusted Input Types

The matrix should include **empty values, control characters, and unexpected inputs**:

| Synthetic input | Expected report behavior |
| --- | --- |
| Unset key | `missing` |
| Empty-set key | `empty` if representable by runtime |
| Valid enum `staging` | `valid` with label `staging` |
| Invalid enum `other` | `invalid`, raw text suppressed |
| Value containing newline | Does not create input-controlled log lines |
| Value containing `"` or `\` | Does not break JSON structure |
| Value with semicolons, pipes, shell substitutions | Does not turn into shell syntax |
| Fake token in URL | Raw URL omitted |
| Fake secret in nested JSON | Raw object omitted |
| Fake stack trace containing secret | Emits fixed error code only |
| Path metadata with fake username | Raw path omitted |
| Oversized value | Enforces input/output limits and marks invalid |
| Unknown config key | Excluded per deny-by-default |
| CI debug enabled | Emits no extra raw data to stderr/artifacts |

For fields containing syntax like `$(...)`, **pass strictly as data**, never using `eval`, `Invoke-Expression`, or concatenated command strings. When testing stress/log injection, use a least-privilege test process/container with zero real secrets.

## 48. Verifying the Entire Report Output Path

A report delivery pipeline may look like:

```mermaid
flowchart TD
    A["Report generator"] --> B["stdout / stderr"]
    A --> C["file / temp artifact"]
    B --> D["CI log collector"]
    C --> E["artifact uploader"]
    D --> F["viewer / ticket / notification"]
    E --> F
    G["Trace / exception handler"] --> D
```

Every edge is a place data can be stored or copied. A clean JSON report **does not prove stderr is clean**; a properly masked CI console log **does not prove downloaded artifacts are clean**.

Before sharing, verify recipients, access scopes, retention windows, and whether intermediate tools attach sensitive metadata. Where legal or policy rules apply, follow organizational procedures rather than picking the easiest channel.

## 49. Case Study: `env` Dump in CI Exposes Credentials

**Context:** a CI job fails to locate an executable. An operator adds `env` to inspect `PATH` and shares the entire job log in an issue.

**Issue:** `env` can contain runner secrets, integration credentials, internal paths, and unrelated values. Even if a post-processor filters `TOKEN`, another secret like `CI_AUTH` or a password-bearing URL can still leak.

**Process fix:**

1. Stop dumping `env`; use an **allowlist report** with labels like `toolchain_status=managed`.
2. Diagnose `PATH` by **checking lookup status of the exact tool** in the failing process rather than printing every PATH entry.
3. If needing to confirm a key was supplied to the job, report `present/missing` only for approved keys.
4. Restrict job log and artifact permissions before sharing.
5. If real secrets were potentially exposed, file an incident and revoke/rotate per procedure.

**Lesson:** good intentions ("inspect configuration") do not make dumping the full environment safe.

## 50. Case Study: Connection String Leaks Through Error Messages

**Context:** a service produces `database_connected=false`, but on validation failure the wrapper prints:

```text
Could not connect: postgres://demo:DEMO_PASSWORD@db.invalid/demo
```

to stderr. The JSON report is clean, yet CI console logs still carry the synthetic credential.

**Root cause:** the exception formatter embedded the raw connection URL in its message while the reporting tool sanitized only the primary JSON fields.

**Fix:**

- Separate error code `DATABASE_CONNECT_FAILED` from raw error details.
- Report only connection health status in permitted reports; never emit raw URLs.
- Audit DB/HTTP client library and wrapper logging.
- Test both stdout **and stderr** with fake sentinels.
- Do not "patch" by replacing passwords with `*` inside a format string unaware of full URL grammar.

**Lesson:** sanitization must cover **every output channel**, and best of all, never inject secret URLs into messages in the first place.

## 51. Case Study: CI Masked Tokens, Yet Artifacts Held Plaintext Values

**Context:** the CI console displays `[MASKED]` for a token, but a script wrote `config-debug.json` containing raw environment variables and uploaded it as an artifact.

**Root cause:** console masking and artifact filtering are **two separate mechanisms**. A raw copy hit disk before console masking or any formatter ever ran.

**Remediation:**

1. Stop generating raw config artifacts.
2. Replace with an in-memory **schema-allowlist** report.
3. Audit artifacts before upload along with permissions, retention, and download scopes.
4. Check whether logs/caches/notifications still hold copies.
5. If real tokens are suspected leaked, rotate secrets and report the incident.

**Lesson:** you cannot claim "secrets are redacted" just because one CI console view hides plaintext values.

## 52. Case Study: PowerShell Transcript Captures Unintended Data

**Context:** a PowerShell script builds a safe `$report` object. Earlier, however, a debug step ran `Get-ChildItem Env:` or formatted the full config object while a transcript was active.

**Root cause:** transcripts/logging can capture output **before the safe report is constructed**. Running `ConvertTo-Json` on a clean object at the end does not undo earlier output.

**Fix:**

- Remove all steps printing raw environments or config objects.
- Emit diagnostics **at the exact resolver point**, using permitted metadata only.
- Audit PowerShell verbose/debug/error streams and host versions.
- Test with fake keys/tokens in an isolated transcript-enabled environment with zero real secrets.
- Apply strict access controls and retention if transcripts remain required for compliance.

**Lesson:** disclosure boundaries must be enforced from the start of the pipeline, not only at the final step.

## 53. Case Study: Values Masked, Internal Topology Still Exposed

**Context:** a configuration was redacted as:

```text
PAYMENT_GATEWAY_TOKEN=[REDACTED]
INTERNAL_DATABASE_PRIMARY_HOST=[REDACTED]
CUSTOMER_ACME_SECRET=[REDACTED]
```

Someone shared this report with a group lacking authorization to know customer lists or topology. Values were masked, yet **variable names** revealed crucial information.

**Fix:** adjust the report to match diagnostic need:

```json
{
  "report_version": 1,
  "integration_health": "configured",
  "config_validation": "passed"
}
```

Emit those two labels only if **integration presence/health itself** is cleared for disclosure. Otherwise, report at a higher summary tier or omit completely.

**Lesson:** value redaction is not synonymous with data minimization.

## 54. Case Study: Two Environments Share Identical Reports Yet Behave Differently

**Context:** reports in both IDE and CI show `mode_class=staging`, yet one hits the test server while the other calls production.

**Possibilities:**

- A report reflects only `APP_MODE` in the environment, not **effective config**.
- A CLI flag or remote config override changed the endpoint.
- The process used a startup-cached config before variables were altered.
- PATH/CWD selected a different tool or config file.
- A runtime branch switches endpoints by request/tenant/region.

**Diagnosis:** inspect verified resolver/source classes, application version, config generation, launcher type, and verified endpoint class. Do not print raw URLs "to be sure"; confirm via **authorized environment identifiers**.

**Lesson:** a safe report must still be **semantically accurate**, not merely free of secrets.

## 55. Lab A — Creating a Bash Report from Mock Variables

**Goal:** practice building a report with **permitted metadata only**, without any config-dumping command.

**Preparation:** create a test file `report-safe.sh` containing only the Bash code from section 19 in a directory you own. Use no real secrets; use only `APP_MODE` and `DEMO_API_TOKEN` as shown.

**Step 1 — verify valid case:**

```bash
fake='FAKE_SENTINEL_TOKEN_DO_NOT_COPY_7X9'
result=$(
    env APP_MODE=staging DEMO_API_TOKEN="$fake" bash ./report-safe.sh 2>&1
)

case "$result" in
    *"$fake"*)
        printf '%s\n' 'FAIL: fake sentinel leaked'
        ;;
    *)
        printf '%s\n' 'PASS: fake sentinel absent from captured streams'
        ;;
esac
```

This tests **strictly with a fake token**. `result` keeps data inside the test shell; never use this capture pattern with a real secret. `2>&1` inspects both stdout and stderr of the child program, not to publish contents.

**Step 2 — verify malformed case:** pass `APP_MODE` a fake string containing newlines, `;`, and the marker. Check output: `mode_status=invalid`, `mode_label=not_reported`, with no raw input emitted.

**Step 3 — verify unset and empty cases:** run two separate children, one without `APP_MODE` and one with `APP_MODE=''`. Distinguish `missing` from `empty` if the target shell environment supports it.

**Deliverable:** a three-case table + PASS/FAIL results containing no raw markers + an explanation of why `env | grep -v TOKEN` cannot replace an allowlist.

## 56. Lab B — JSON-Formatted PowerShell Report

**Goal:** use `ConvertTo-Json` on a field-selected object and verify output does not expose raw environment data.

**Conditions:** open a test PowerShell session **containing no real credentials**, e.g., `pwsh -NoProfile` when available; do not modify User/Machine environments or real profiles.

**Step 1:** set mock variables strictly inside the test session:

```powershell
$env:APP_MODE = 'staging'
$env:DEMO_API_TOKEN = 'FAKE_SENTINEL_TOKEN_DO_NOT_COPY_7X9'
```

**Step 2:** run the report snippet from section 25 and, if allowed by policy, add the **presence-only** check for `DEMO_API_TOKEN` from section 26.

**Step 3:** run assertions:

```powershell
# Assume $report is the safely constructed object:
$json = $report | ConvertTo-Json -Depth 3

if ($json.Contains('FAKE_SENTINEL_TOKEN_DO_NOT_COPY_7X9')) {
    throw 'FAKE_SECRET_LEAK_DETECTED'
}

$parsed = $json | ConvertFrom-Json
if ($parsed.report_version -ne 1) {
    throw 'REPORT_SCHEMA_MISMATCH'
}
Write-Output 'report_validation=passed'
```

**Note:** these assertions do not check **previously emitted output/debug logs**. End-to-end tests must capture all streams and artifacts via a separate runner. When finished, close the test session or restore variables so fake configs do not affect later commands.

**Deliverable:** JSON containing only allowlisted fields, schema check results, and notes on PowerShell 5.1 vs 7+ differences for empty env/encoding.

## 57. Lab C — Testing the Python Report with Fake Sentinels

**Goal:** turn the "no secrets" policy into automated assertions.

**Preparation:** place the section 29 code into `report.py` inside a sandbox. Put the section 46 test code into `test_report.py`, or use a Python test tool supported by the project. This is a **learner-run exercise** requiring no access to real production systems.

**Cases to run:**

| Case | APP_MODE | APP_PORT | DEMO_API_TOKEN | Expected |
| --- | --- | --- | --- | --- |
| A | `staging` | `8080` | fake token | Valid mode/port; token shows status only |
| B | unset | unset | unset | Three missing statuses |
| C | empty string | `0` | fake token | Empty mode, invalid port |
| D | text with newline & sentinel | text with sentinel | fake token | Zero sentinel leaks |
| E | `production` | `65536` | fake token | Invalid port despite valid mode |

**Required evidence:** every case asserts valid JSON parsing, exact allowlist keys, valid types, and **zero sentinels** in stdout/stderr/file outputs. Add a negative test for an unknown key `UNEXPECTED_SECRET_FIELD`: it **must not appear** in the report.

A regex search for sentinels alone is insufficient against encoded/transformed values; the core defense is **code having no path from raw config into output**, followed by sentinel tests to catch regressions.

## 58. Lab D — Comparing Two Minimized Configuration Reports

**Goal:** diagnose why "local works, CI differs" without copying raw environments between the two locations.

Create two **synthetic, schema-validated** reports:

```json
{
  "schema_version": 1,
  "environment_class": "developer_test",
  "mode_status": "valid",
  "mode_class": "staging",
  "toolchain_class": "managed"
}
```

and:

```json
{
  "schema_version": 1,
  "environment_class": "ci_test",
  "mode_status": "invalid",
  "mode_class": "not_reported",
  "toolchain_class": "managed"
}
```

**Task:** compare `mode_status` and `mode_class`, then list **hypotheses** to investigate: env assignment, CLI override, parser failure, application cache, startup context. Never guess what the raw CI value is.

**Advanced:** if app-resolver provenance is available, add **approved** `source_class` and `config_version` fields and compare. When no source exists, mark `source_class=unknown`; do not assign filenames by guesswork.

**Deliverable:** a diff table, up to three prioritized hypotheses, a read-only verification plan, and a note on why printing `PATH`/`DATABASE_URL` is unnecessary for initial triage.

## 59. Security Checklist Before Sharing a Report

These questions apply to the **entire pipeline**, not just the final JSON:

1. **Purpose:** what specific facts does the recipient need to diagnose?
2. **Classification:** does every field have a defined sensitivity level and authorized audience?
3. **Allowlist:** are fixed code-defined fields explicitly approved?
4. **Default deny:** are unrecognized fields/metadata excluded?
5. **Secret values:** are all tokens, passwords, private keys, and session cookies removed?
6. **Secret presence:** is reporting present/missing allowed for this key?
7. **Key names:** do variable/service names reveal sensitive topology or integrations?
8. **Paths:** are raw `HOME`, `PWD`, `PATH`, user paths, or internal mounts printed?
9. **URLs:** are URLs containing credentials, hostnames/tenants, or query secrets printed?
10. **Arguments:** are raw `argv` or process command lines present in reports/logs?
11. **Nested data:** could nested configs, arrays, or custom fields be dumped?
12. **Formatting:** is a JSON serializer used after safe field selection?
13. **Provenance:** are sources/scopes evidenced by the resolver rather than guessed?
14. **Precedence:** does it record the process's actual effective state at check time?
15. **Unsetting:** are missing, empty, invalid, and redacted distinct?
16. **Exceptions:** on error, are only stable error codes emitted rather than raw values?
17. **Stdout:** have you checked everything printed prior to the final report?
18. **Stderr:** could the error stream contain raw config?
19. **Tracing:** could `set -x`, PowerShell transcripts, verbose/debug, or CI echo leak data?
20. **Child processes:** can invoked tools print arguments/environment/URLs on their own?
21. **Intermediate data:** are raw files, caches, or temp artifacts created before sanitization?
22. **Artifacts:** have uploaded files and test outputs been audited separately?
23. **CI masking:** are you relying solely on console masking?
24. **Scope:** are Windows User/Machine, shell, CI/WSL/container contexts correctly identified?
25. **Permissions:** who can read and modify files/reports/artifacts?
26. **Retention:** how long are files/logs/tickets retained and who can delete them?
27. **Size limit:** do reports and errors enforce size bounds against log flooding?
28. **Test data:** do tests use fake markers strictly, with no real tokens?
29. **Negative tests:** have Unicode, newlines, quotes, URLs, invalid enums, and nested data been tested?
30. **Fail closed:** on schema/validation failure, does the program avoid falling back to a raw dump?
31. **Review:** is there a schema owner and change-review process for fields?
32. **Incident response:** do you know the procedure if real secrets appear in logs?

**Decision rule:** when unsure whether a field is permitted for output, **omit that field** and record a policy-compliant status code rather than partially masking and publishing it.

**Self-assessment rubric (100 points):**

| Criterion | Points |
| --- | ---: |
| Clear schema allowlist and source/field classification | 25 |
| Zero raw secrets, URLs, argv, environment, or nested leaks | 25 |
| Accurate missing/empty/invalid states and evidenced source/precedence | 15 |
| JSON/schema/type validation and fail-closed errors | 15 |
| Fake-sentinel testing across stdout, stderr, and artifacts | 10 |
| Access scope, retention, and diagnostic usefulness of the report | 10 |

A report that masks secrets properly yet **falsely asserts sources or effective values** does not pass. Likewise, a technically accurate report that leaks secrets via stderr or CI artifacts fails.

## 60. Set of 35 Hands-on Exercises

All exercises use **fake values, sandboxes, and processes you manage**. Never access production configs or feed real tokens to scripts, CLIs, files, or logs. When an exercise asks to "detect leaks," use a fake sentinel and provide a **PASS/FAIL outcome** without needing to print the sentinel itself in your submitted report.

**Exercise 1 — Report purpose.** An operator only wants to know why `APP_MODE` was rejected. List three minimal fields to emit and three unrelated fields to exclude.

**Exercise 2 — Secret classification.** Categorize `APP_MODE`, `PATH`, `DATABASE_URL`, `API_TOKEN`, `HOME`, `APP_TIMEOUT`, and the `Authorization` header using this lesson's scale. Explain why context and audience matter.

**Exercise 3 — Allowlist vs denylist.** Compare `env | grep -v TOKEN` against emitting only parsed `APP_MODE` and `APP_TIMEOUT`. Why does the first approach fail to guarantee security?

**Exercise 4 — Sensitive metadata.** A report prints `CUSTOMER_ACME_PRIVATE_KEY` with value `[REDACTED]`. What information can still leak? Design a replacement summary field.

**Exercise 5 — States.** Create a table distinguishing `missing`, `empty`, `invalid`, `present`, `redacted`, and `omitted`; for which secrets might disclosing even presence be forbidden?

**Exercise 6 — Precedence.** Default, file, env, and CLI all supply `APP_MODE`. What evidence is needed before writing `source_class=command_line` in a report?

**Exercise 7 — Timeline.** Diagram launcher environment, shell startup, app resolver, config cache, and report generation. Why can a snapshot at T6 differ from the app's effective value at T4?

**Exercise 8 — Partial disclosure.** Why do printing the last four token characters or `secret_length` still pose risk? When secret rotation checks are needed, what policy-compliant solutions should be considered?

**Exercise 9 — Hashing.** Someone proposes SHA-256 of environment values to compare two machines. Why do unsalted hashes of guessable values fail to anonymize data?

**Exercise 10 — Nested JSON.** An object has `service.mode`, `service.auth.token`, and `database.dsn`. Design a path allowlist keeping only `service.mode` when it matches an approved enum.

**Exercise 11 — URLs.** A mock database URL has a password in its authority and a token in its query. Propose a report recording only connection status or endpoint class, with no URL printed.

**Exercise 12 — File paths.** A report reveals `C:\Users\SomePerson\CompanyProject`. Create a workspace path classification avoiding verbatim usernames/directories.

**Exercise 13 — Bash presence.** Use `${DEMO_API_TOKEN+x}` to distinguish unset from set without printing values. When must you remove even this status field completely?

**Exercise 14 — Bash enums.** Extend section 19's `APP_MODE` sample to also check an `APP_REGION` enum with three approved mock labels. Emit values only if they belong to the enum.

**Exercise 15 — Bash output files.** Use `mktemp -d`, `umask 077`, and `trap EXIT` on a test directory. State the purpose and limits of each mechanism without using `rm -rf` on arbitrary paths.

**Exercise 16 — Bash JSON.** Use `printf` to construct JSON strictly from four validated enum literals. Why must unverified values never be interpolated into a JSON template?

**Exercise 17 — Xtrace.** A script enables `set -x` before invoking a tool with `--token`. Trace the leak path to stderr/CI and describe a safer way to inspect config status without xtrace.

**Exercise 18 — PowerShell presence.** With fake key `DEMO_API_TOKEN`, use `Get-Item Env:` to check existence without printing `Value` or the object itself. Verify whether reporting presence is permitted by policy.

**Exercise 19 — Windows scopes.** On a Windows test machine, query `[Environment]::GetEnvironmentVariable` across `Process`, `User`, and `Machine` for a fake key. Why may none of the three be called "the app's effective value" without knowing the resolver?

**Exercise 20 — PowerShell JSON.** Build a `[pscustomobject]` holding `report_version`, `mode_status`, and enum-validated `mode_class`. Convert with `ConvertTo-Json` and verify zero raw environment disclosure.

**Exercise 21 — PowerShell transcripts.** The final report is clean, but `Start-Transcript` logged earlier debug output. Create a checklist of channels to audit without using real info.

**Exercise 22 — Python report.** From section 29's code, remove the `DEMO_API_TOKEN` entry entirely to produce a public-report variant. Compare disclosure policies between the two variants.

**Exercise 23 — Port parsing.** Test `APP_PORT` values `"08080"`, `"0"`, `"65536"`, `"-1"`, and strings with newlines. Determine statuses/values under section 29's parser without printing invalid raw inputs.

**Exercise 24 — Fake sentinels.** Run `report.py` with fake markers in `APP_MODE`, `APP_PORT`, and `DEMO_API_TOKEN`. Assert markers are absent from stdout/stderr/report files.

**Exercise 25 — JSON escaping.** An input contains `"`, `\`, and newlines. Show that a JSON serializer handles syntax escaping, yet explain why an allowlist must still run before serialization.

**Exercise 26 — Arguments.** A CLI accepts `--password` and `--endpoint`. Design a report storing only `operation_class` and `argument_schema_version`, without dumping `argv`.

**Exercise 27 — PATH.** A script cannot find a tool in CI. Design a report on lookup/managed-toolchain status without printing `PATH`, usernames, or the full process environment.

**Exercise 28 — Stderr.** A library reports connection failure with a password-bearing mock URL. Design a wrapper mapping this to a fixed error code, then verify both stdout and stderr.

**Exercise 29 — CI masking.** CI console shows `[MASKED]` while an artifact contains raw config. Explain the two boundaries and revise the workflow so raw artifacts are never written.

**Exercise 30 — Containers.** A container uses environment variables and mounted secret files. Propose a report emitting only runtime class, validation status, and config source class; which pod/namespace fields also require classification?

**Exercise 31 — SSH.** A remote command has access to a secret store. Plan remote environment checks using a summary report rather than returning full `env` over SSH.

**Exercise 32 — Artifact permissions.** The JSON report is clean, yet the CI artifact has broad read permissions and excessive retention. Which policies still need fixing?

**Exercise 33 — Case study review.** A script masks `API_TOKEN` while keeping `CUSTOMER_NAME_PRIVATE_KEY` in the key list. Explain why this can still constitute a data leak.

**Exercise 34 — Comparing two reports.** Local and CI both report `mode_class=staging` yet hit different endpoints. List precedence, CWD, runtime override, and cache hypotheses, then pick three read-only checks.

**Exercise 35 — Capstone project.** Build a configuration reporter featuring `schema_version`, static allowlist, enum/number parsers, missing/empty/invalid states, evidenced provenance only, JSON serialization, stable error codes, zero raw env/argv/paths/URLs, and safe temp-file permissions. Write tests in Bash, PowerShell, or Python depending on supported runtimes using fake sentinels, inspecting stdout/stderr/artifacts across cases: invalid newlines, Unicode, nested data, config source mismatch, CI logs, and failing runs. Write a pre-share checklist and grade against section 59's 100-point rubric.

## 61. Key Takeaways

- **A secure config report is not a config copy with a few values swapped for `[REDACTED]`**. Design from the ground up with field allowlists, sensitivity tiers, and minimal data.
- **Exclude unknown fields by default.** Denylists based on names like `TOKEN` or `PASSWORD` cannot catch all secrets and nested structures.
- **Key names, presence flags, prefixes/suffixes, lengths, hashes, and paths can be sensitive too.** For protected keys, omitting the entire entry is often necessary.
- **Distinguish sources from effective config:** an environment snapshot does not prove how CLI/file/remote configs overrode values; record provenance only when backed by resolver or instrumentation evidence.
- **Unset, empty, invalid, redacted, and omitted are not interchangeable.** Report accurate statuses without passing unapproved values into output.
- **Filter secrets prior to serialization or logging.** Never write raw files expecting a trailing regex pass to scrub every trace.
- **JSON serializers solve encoding, not security.** Serialize only projection objects containing permitted fields.
- **Bash `set -x`, `env`, `printenv`, `set`, `export -p`, PowerShell `Get-ChildItem Env:`, and raw object dumps can leak secrets.** Never use them as default reporting tools.
- **Stdout, stderr, exceptions, transcripts, CI logs, caches, and artifacts are all output channels.** Checking only the final JSON file is insufficient.
- **Secrets in argv, connection URLs, and error messages can leak outside reports.** Avoid putting secrets on command lines and use stable error codes for diagnostics.
- **CI masking is only a supplemental layer.** Raw artifacts or transformed text may bypass console masking.
- **Bash, PowerShell, Python, CMD/Windows, SSH, containers, and CI have distinct scopes and config inheritance.** Verify processes, runtimes, launchers, and permissions before comparing.
- **Audience authorization, file permissions, artifact access, and retention belong in report design**, not solved by redaction alone.
- **Test with fake sentinels and negative inputs**, including newlines, quotes, invalid enums, nested URLs, and error logging; one passing test does not prove every code path is safe.
- **When unsure whether a field may be reported, exclude it.** If real secrets are discovered in logs, follow proper incident response and secret rotation procedures.

A **configuration report with secrets redacted** succeeds when recipients understand **what is happening at the configuration layer** without gaining unauthorized access to unnecessary values. Keep **data collection, source determination, validation, projection, serialization, and sharing** as separate steps. When every output channel and artifact is tested with synthetic data, reports remain valuable for Bash/PowerShell troubleshooting and automation while respecting security boundaries.

# Tracing Scripts and Controlling Data Exposed Through Traces

## 1. A Useful Trace Can Also Be a Copy of Sensitive Data

When automation misbehaves, we often enable command-by-command printing, save transcripts, or capture all stdout/stderr. This helps reveal conditional branches, parameters, errors, and failure sites. Yet a command can carry **tokens, passwords, private paths, customer data**, or environment contents.

Example scenario:

```text
Expected:
  Script connects to API and logs status code.

Actual when full trace is enabled:
  Log records the command line already containing the Authorization token.
  Log is uploaded to CI artifacts with broader read permissions than the secret store.
  Script finishes, yet sensitive data now persists inside logs.
```

The issue here is not merely whether the script works: **a trace is another data-output stream** that needs its own protection policy.

The lesson **"Tracing Scripts and Controlling Data Exposed Through Traces"** belongs to the **Troubleshooting** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The module focuses on shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, Bash, and PowerShell to write safe, verifiable automation. This lesson connects those skills to **selective diagnostics, ensuring debugging tools never become leak channels**.

## 2. Learning Objectives

After this lesson, you can:

1. Distinguish **trace**, **debug log**, **structured event**, **transcript**, **audit record**, and stdout/stderr content.
2. Identify which layer generates the trace: shell, runtime, native executable, CI runner, process supervisor, or log collector.
3. Explain the behavior and limits of Bash `set -x`/`bash -x`, `PS4`, and `BASH_XTRACEFD`.
4. Use tracing at the **narrowest scope**, preserving exit status and cleaning up debug state.
5. Understand PowerShell `Set-PSDebug`, `Write-Debug`, `Trace-Command`, `Start-Transcript`, and logging risks.
6. Recognize that CMD `echo on`, command-line history, and batch arguments can also expose values.
7. Separate **variables/arguments holding secrets** from safe diagnostic metadata.
8. Understand why simple masking/redaction does not guarantee removing every variant of a secret.
9. Apply log access controls, retention, rotation, encryption, consent, and incident response when leaks are detected.
10. Design debug tests using dummy data, checking output/exit codes without enabling full tracing.

## 3. Which Kinds of Traces Must Be Distinguished?

| Evidence Type | Who Generates It? | What Can Appear Inside |
|---|---|---|
| Shell execution trace | Bash `xtrace`, POSIX shell `-x`, CMD echo | Variable-expanded commands, paths, arguments |
| Debug messages | `Write-Debug`, app logger | Messages chosen by the developer |
| Transcript | PowerShell `Start-Transcript` | Commands and displayed session output, depending on host/version |
| stdout data | Application/script | JSON/CSV/text results, sometimes private info too |
| stderr diagnostics | Shell/native tool | Errors, stack traces, arguments, paths, config snippets |
| Audit record | OS/server/audit provider | Actor, event, time, object, outcome |
| CI job log | Runner/orchestrator | Command wrappers, outputs, debug annotations |
| Crash/core dump | Runtime/OS | Process memory and potentially secrets |
| Process metadata | OS/process monitor | Command line, environment, or handles per permissions |
| Artifact/log archive | CI/observability backend | Copies with their own retention and access controls |

**A program that never prints secrets to stdout can still expose them through shell traces or log collectors.** Do not treat stderr as an "admin-only" zone; many CI pipelines display both stdout and stderr in the same interface.

## 4. Diagnostic Data Flows Through Many Points

```mermaid
flowchart TD
  A["Script + input data"] --> B["Shell/runtime"]
  B --> C["stdout and stderr"]
  B --> D["Xtrace/debug/transcript"]
  C --> E["Terminal/runner"]
  D --> E
  E --> F["Job log/collector"]
  F --> G["Artifact/backup/search index"]
  G --> H["Users and systems with read access"]
```

Protecting secrets in `env` or a secret manager is only the **starting point**. Once a command expands a secret into arguments, a trace can print it. Once a collector receives those bytes, the data has left its original control perimeter and can be replicated.

Hence **preventing** sensitive data from entering traces is usually stronger than "log everything and strip with regex later."

## 5. Classify Information Before Enabling Debug

A practical policy can divide content into tiers:

| Tier | Example | Suggested Logging Policy |
|---|---|---|
| Generally public | Step names, statuses, non-sensitive error codes | May log as needed |
| Internal | Job name, tool version, duration, logical step ID | Authorized personnel only |
| Sensitive | User paths, emails, private IPs, dataset names, identity-linked request IDs | Minimize detail, restrict access |
| Secret | Passwords, API tokens, private keys, cookies, session keys | **Never log values** |
| Protected data | Personal records, customer data, production system records | Log only minimal metadata per policy |

Sensitivity depends on context: a URL with a query string containing `access_token` differs from one with only a public endpoint. An ID showing no person's name can still link to personal data. In support logs, collect only what is needed to answer a **specific diagnostic question**.

## 6. Before Tracing: Ask Investigative Questions

Do not start with "turn on all logging." Determine:

1. **Symptom:** did the script fail to start, exit nonzero, produce wrong data, or hang?
2. **Failing layer:** shell parser, expansion, path, executable lookup, runtime, network, permissions, or job scheduler?
3. **Time window:** which step failed, and can it be reproduced with test input?
4. **Minimal evidence:** exit code, duration, step ID, schema/hash, or filtered error line?
5. **Exposable data:** args, env, file contents, secrets, customer info, filesystem paths?
6. **Log viewers:** developers, CI operators, vendor support, or public?
7. **Plan to disable debug:** who turns it on, when is it turned off, and where are logs deleted?

A test using dummy input that **prints argument count instead of values** may suffice to diagnose word splitting without printing tokens.

## 7. Four Controlled-Tracing Principles

- **Minimize:** capture only events/fields needed for the current hypothesis.
- **Scope:** enable tracing in the smallest possible code block and disable immediately afterward.
- **Separate:** keep data stdout, diagnostic stderr, secret storage, and trace files under separate permissions.
- **Dispose:** set expiration, restrict sharing, delete per procedure, and respond as a leak if secrets were recorded.

Never leave production tracing permanently enabled just for a temporary bug. If you cannot guarantee a trace will not print secrets, **do not enable xtrace on that region**; use structured event logs or lower-layer diagnostics with dummy data.

## 8. Before Tracing, Collect Non-Sensitive Metadata

Start with metadata explicitly selected by the script:

```text
event=job_step
job_id=run-illustrative-01
step=validate_config
status=failed
exit_code=2
duration_ms=148
configuration_source=managed-config
credential_source=secret-manager
```

The values above are **illustrative**, not real logs. Never write `CONFIG_TOKEN=...`, full configs, or all environment variables to diagnostic files.

For internal paths, log them only if truly necessary and allowed by access policy. To correlate the same file across steps, use an **internal ID** rather than paths containing account names.

## 9. Exit Status Is Strong Evidence, Yet Incomplete

A command returning nonzero indicates **some kind of failure** per that tool's contract. Exit code `0` also does not guarantee the artifact is right.

In Bash:

```bash
# Illustrative structure; do not invoke real tools:
# if /trusted/tool --check; then
#     printf 'step=check status=ok\n' >&2
# else
#     rc=$?
#     printf 'step=check status=failed exit=%s\n' "$rc" >&2
#     exit "$rc"
# fi
```

In PowerShell, use `$LASTEXITCODE` to capture the numeric status of a native command **immediately after invocation**. For cmdlets, inspect error records/`$?` per PowerShell semantics, rather than casually substituting Bash rules.

Logging **status** is far lower-risk than printing all arguments. Still, if an error code accompanies stderr text containing a token, those logs still require review.

## 10. You Do Not Need `xtrace` to Tell Which Step Failed

Add meaningful checkpoints:

```bash
printf 'step=prepare state=begin\n' >&2
# Run preparation work in the real module.
printf 'step=prepare state=complete\n' >&2

printf 'step=verify state=begin\n' >&2
# Run verification step in the real module.
printf 'step=verify state=complete\n' >&2
```

Checkpoint lines contain no secrets, expand no sensitive input, and narrow down the region to investigate. In CI, these events can be indexed without saving source commands.

Remember: stdout is normally the **data channel** and stderr is typically for diagnostics, yet both can be captured and stored. `script > result.json 2> debug.log` separates **two files**, without automatically controlling read access, sharing, or retention.

## 11. Tracing Differs from Command History

Shell history may store **the command the user typed**; xtrace may record **the command after expansion**. Each carries different risks.

For example, a user types a command referencing a secret environment variable. History might store only the **variable name**, while xtrace prints the **expanded value**. Conversely, if the user types a secret directly on the command line, history stores the raw secret even with xtrace off.

Do not assume `history -c` or turning off xtrace erases all copies across terminals, process metadata, CI consoles, remote server logs, and backups. Security procedures must account for multiple sources.

## 12. Tracing Is Not a Reliable Default Audit Log

Xtrace can be disabled or redirected by the script itself; commands invoked inside another binary or subprocess may not appear in full. By default, it also lacks identity attribution, integrity, accurate timestamps, or tamper-resistant retention.

If an organization requires **mandatory auditing**, use an official audit/logging system with matching identity, clock, access, and integrity policies. Xtrace helps debug **execution flow**, yet should not be treated as a forensic/integrity record of every action taken.

## 13. Where Logs Are Stored Affects Safety

The same trace can travel through many places:

```text
Terminal buffer
  -> CI step log
  -> Centralized log collector
  -> Support ticket attachment
  -> Downloaded diagnostic archive
  -> Local backup or synced folder
```

A file created with mode `0600` on a runner does not keep that restriction after upload. Verify **ACLs along the entire path**, retention limits, encryption at rest/in transit, regional policies if applicable, and who has read access.

Do not print secret paths to guide colleagues to logs; instead produce a filtered report and share only over authorized channels.

## 14. Decision Flow for Whether to Enable Tracing

```mermaid
flowchart TD
  A["Error needs diagnosis"] --> B{"Are metadata/exit code enough?"}
  B -->|"Yes"| C["Do not enable full trace"]
  B -->|"No"| D{"Are secrets/PII in the region to trace?"}
  D -->|"Yes"| E["Add structured events or test with dummy data"]
  D -->|"Unknown"| F["Verify data flow first"]
  D -->|"No"| G["Enable narrow-scope trace, restricted access"]
  E --> H["Re-check hypothesis"]
  G --> H
  F --> E
  H --> I["Disable trace, audit logs, retain/delete per policy"]
```

**If you do not know what a script might print after expansion, default to keeping global xtrace off.** Alternatives should preserve minimal debugging evidence without sacrificing security.

## 15. What Does Bash `set -x` Do?

In Bash, the `xtrace` option (`set -x` or `set -o xtrace`) tells the shell to print a **trace of commands it is about to execute**, typically after expansion steps, prefixed by `PS4`. Example with dummy data:

```bash
(
  value='demo text'
  set -x
  printf 'value length=%s\n' "${#value}"
  set +x
)
```

Bash may print lines like `+ printf 'value length=%s\n' 9` to **stderr**; stdout remains `value length=9`. Quoting and display format vary across versions.

`set -x` is **not a raw byte record of `argv`**: it is a shell-generated diagnostic format that can re-quote strings, substitute variable values with expanded results, and omit internal handling inside native programs. When exact `argv` is needed, use a child program inspecting `argv` on the receiving side.

## 16. Why Can `xtrace` After Expansion Leak Secrets?

Consider an illustrative-only command, **do not execute**:

```bash
# ASSUME TOKEN is loaded from a secret store:
# set -x
# /trusted/tool --authorization "$TOKEN"
# set +x
```

Even though the source code contains only `"$TOKEN"`, xtrace can print the **expanded value** in the displayed command. Proper quotes preserve argument boundaries, yet do not prevent the value from entering the trace.

In fact, even **without xtrace**, secrets placed in command-line arguments can leak via process metadata, tool logs, or crash reports depending on the system. Avoid passing secrets as CLI arguments whenever APIs support secret stores, stdin, protected file handles, or safer channels.

## 17. `set +x` Only Prevents Tracing After It Is Turned Off

Bash:

```bash
(
  set -x
  printf 'diagnostic stage=prepare\n'
  set +x
  # Do not create or print secrets in this example.
  printf 'diagnostic stage=private-operation-complete\n' >&2
)
```

The `set +x` line itself can appear in the trace before the option turns off. Commands **already executed** prior to disabling remain in terminals/log collectors and cannot be "recalled" merely with `set +x`.

A better practice is to **never enable xtrace in blocks containing secrets**; enable it only for pre-reviewed diagnostic code inside a separate subshell/function. Do not place `set +x` after a sensitive command and claim the value was never written out.

## 18. `bash -x script.sh` Activates Tracing from the Start of the Script

A launcher may run:

```text
bash -x deploy.sh
```

In that case tracing is active **from the very first lines** before the script can turn it off itself. Config loading, credential setup, environment initialization, or startup debug lines can all appear if executed while xtrace is active.

Similarly, shell options passed via environment/launcher mechanisms in special cases can trigger debugging unexpectedly. When responding to production incidents, **do not casually change the run command to `bash -x`** just because a job failed.

Check the launcher/CI/job definition to see **where debug mode is enabled** before trusting an inner `set +x` to protect every step.

## 19. `PS4` Is a Trace Prefix, Not a Secret Filter

Bash uses `PS4` as the prefix for xtrace lines; the default typically involves `+`. Developers can configure:

```bash
(
  PS4='+line=${LINENO}: '
  set -x
  printf 'safe checkpoint\n'
  set +x
)
```

Bash evaluates certain expansions in `PS4` when printing traces; if its value contains **command substitution**, that content can execute during tracing. Never accept `PS4` from untrusted data, and never put secrets/private paths in the prefix.

Putting timestamps, script paths, or function names into `PS4` aids diagnostics yet also exposes **locations and metadata**. For centralized logging, prefer controlled event fields over arbitrary trace prefix expansions.

## 20. Subshells Limit the Effect of `xtrace` on the Caller

Narrowly scoped pattern:

```bash
printf 'parent stage=before\n'
(
  set -x
  count=3
  printf 'safe count=%s\n' "$count"
  set +x
)
printf 'parent stage=after\n'
```

Here `set -x` is enabled inside the `(...)` subshell, leaving the **parent's** xtrace state untouched once the subshell exits. This reduces the risk of forgetting to turn off debugging in an interactive session.

Still, child processes and any commands run **inside** the subshell can leak data through xtrace. Narrow scope does not replace classifying contents before enabling.

## 21. Bash `BASH_XTRACEFD` Sends Traces to a Descriptor Other Than stderr

Bash supports `BASH_XTRACEFD` to send xtrace output to an open file descriptor instead of default stderr. Use this only when you need to isolate diagnostics with separate ACLs and accept the Bash dependency:

```bash
# ILLUSTRATIVE STRUCTURE for a standalone Bash script:
# umask 077
# trace_file="$(mktemp)" || exit 1
# exec 3> "$trace_file"
# BASH_XTRACEFD=3
# set -x
# printf 'safe sample only\n'
# set +x
# unset BASH_XTRACEFD   # Bash may close the associated descriptor
# rm -f -- "$trace_file"
```

**Do not treat redirecting to a file as redaction.** Secrets appearing in xtrace still sit in that file, and if uploaded as an artifact they move into the new system.

Special note: Bash documentation warns that setting `BASH_XTRACEFD=2` and then **unsetting** the variable can close stderr fd 2. Never use stderr descriptor 2 directly as an ad-hoc "reset to default" trick; design descriptor lifecycles carefully.

## 22. Trace File Permissions Must Be Set at Creation, Not Fixed Afterward

Unsafe pattern:

```bash
# DO NOT USE: open file first, restrict permissions later
# bash -x job.sh 2> /tmp/trace.log
# chmod 600 /tmp/trace.log
```

If the file already exists or a shared directory is manipulated, shell redirection can truncate files, follow symlinks, or expose bytes before `chmod`. A fixed name `/tmp/trace.log` also causes collisions across jobs.

If you truly must keep trace files, require:

1. A root directory controlled by the job/administrator.
2. An exclusive file-creation API with restrictive mode/ACLs from the start.
3. Log collection following access policy; no default public artifact uploads.
4. Defined retention and deletion; check leftovers if jobs are killed.
5. Delete/rotate by ownership, never `rm -rf` a shared directory.

In many incidents, **not saving xtrace at all is better** than managing long-lived trace files.

## 23. `BASH_XTRACEFD`, stderr, and stdout Remain Three Distinct Channels

Conceptual roles:

```text
stdout  -> application result; may be JSON/CSV
stderr  -> command/child warnings and errors
xtrace  -> Bash-generated diagnostics, normally on stderr by default
```

When moving xtrace to a separate descriptor, **child stderr does not automatically move with it**. A native tool can still print passwords, request URLs, or configs to its own stderr. Filtering xtrace does not mean filtering stderr.

Some CI systems merge stdout and stderr into the same job log, so redirecting two streams in one section changes destination only **at that step**, without guaranteeing downstream collectors keep them apart.

## 24. `set -v` (verbose) Differs from `set -x` (xtrace)

In Bash:

- `set -v` prints **shell input lines as they are read**.
- `set -x` prints command traces after expansion at traced execution points.

A literal secret inside **source text** can leak via verbose; a secret from variables/command substitution can leak via xtrace. Do not switch `-x` to `-v` and treat it as a "safer" mode around secrets.

Illustrative example, do not enable on sensitive source:

```bash
(
  set -v
  printf 'verbose demo\n'
  set +v
)
```

Exact output timing and ordering among verbose, xtrace, traps, and child processes depend on shell/version. Use both modes only on **dummy data or already-reviewed code**.

## 25. `trap DEBUG` Can Create Another Leak Channel

Bash has a `DEBUG` trap that can run before certain commands. If the trap logs `BASH_COMMAND` or the environment, logs can contain command text/paths/secrets.

```bash
# DO NOT use with sensitive data:
# trap 'printf "about-to-run: %s\n" "$BASH_COMMAND" >&2' DEBUG
```

`BASH_COMMAND` is not an automatic redaction mechanism and does not match every `argv` received by a native program. Options controlling function/subshell inheritance can also change the `DEBUG` trap's scope.

Do not use `trap DEBUG` as an "absolute recorder of all actions" for auditing. If used at all, restrict scope and never inject uncontrolled input into logging commands.

## 26. `set -e`/`pipefail` and `set -x` Solve Different Problems

- `set -e` (`errexit`) governs shell exit on command failure in certain contexts, yet **has many contextual exceptions**.
- `set -o pipefail` changes how pipeline status is picked in Bash and supporting shells.
- `set -x` only adds tracing; **it does not ensure the script stops on failure or prints all causes**.

If a command inside a pipeline fails, xtrace may show commands that ran without automatically proving which stage was the root failure. In Bash, you may need to capture `PIPESTATUS` immediately after the pipeline and record **per-stage exit codes**, without printing pipeline input data.

Portability note: `pipefail` is absent in traditional POSIX `/bin/sh`. Choose interpreters and flags matching script requirements.

## 27. Proper Quoting Alone Does Not Prevent Trace Leaks

Using `"$secret"` instead of `$secret` is right for preserving argument boundaries in Bash. Yet when xtrace is enabled, the shell can still print the expanded value in the trace.

Similarly, `printf '%q'` helps Bash display escaped strings in some debug contexts, **not redaction**: viewers can unescape it to recover the data.

**Do not "hash" a secret with an unkeyed hash and log it freely** if the secret has low entropy or can be brute-forced. To correlate events, use an approved ID or keyed HMAC/truncated identifier with proper key management, rather than turning secrets into another logged format.

## 28. Command Substitution and Parameter Expansion Can Carry Sensitive Data

In Bash, traces can contain values obtained from:

- `"$VAR"`: environment or shell variables.
- `"$(command)"`: command substitution output.
- `"${array[@]}"`: multiple array elements.
- `"${config:-default}"`: default or actual values.
- File paths/URLs generated by commands after expansion.

A "debug command" printing `env`, `set`, `declare -p`, or serialized configs gathers far more data than needed. Those commands may also be amplified by xtrace/verbose wrappers or error traps, increasing exposure surface.

If you only need to know whether a required variable is set, check **presence/validity** and log the key name, never the value.

## 29. Checking Whether a Variable Exists Without Printing Its Value

Bash:

```bash
if [[ -n "${CONFIG_FILE-}" ]]; then
  printf 'config_source=explicit status=provided\n' >&2
else
  printf 'config_source=explicit status=missing\n' >&2
fi
```

This snippet **does not enable xtrace**. It logs only `provided/missing` status, keeping `CONFIG_FILE`'s value out of logs.

However, if xtrace was already enabled **by the caller**, the conditional command itself can appear with its expanded value. Thus you cannot rely solely on "no printf of secret" while ignoring launcher-level debug modes. For sensitive scripts, preflight/launchers must ensure tracing is off on that data path, or evaluate in a trace-free process.

## 30. PowerShell Has Multiple Distinct Diagnostic Mechanisms

There is no single "debug" switch across all PowerShell layers:

| Mechanism | Purpose | Primary Risk |
|---|---|---|
| `Set-PSDebug -Trace` | Trace script execution | Prints code lines, values/assignments depending on level |
| `Write-Debug` | Developer-emitted debug messages | Developer accidentally puts secret in message |
| `Write-Verbose` | Explain processing progress | May print options, paths, configs |
| `Trace-Command` | Trace internals like parameter binding | Parameter values recorded in trace |
| `Start-Transcript` | Record interactive session and display | Commands/outputs/host data written to file |
| `$Error` and `ErrorRecord` | Investigate PowerShell errors | Invocation info, values, stack |
| Native stdout/stderr | Results and errors from external executables | App logs credentials/requests itself |
| Host-level logging | Policy-driven script block/module/transcription logging | May record contents outside script control |

Windows PowerShell 5.1 and PowerShell 7+ differ in host, cmdlet features, encoding, and native argument handling. **One mechanism being off does not mean the remaining log sources are off.**

## 31. PowerShell `Set-PSDebug -Trace`: Observing Execution Lines

An example runnable in a **separate test PowerShell process**, using dummy data:

```powershell
Set-PSDebug -Trace 1
try {
    $count = 2
    Write-Output "safe count=$count"
}
finally {
    Set-PSDebug -Off
}
```

`-Trace 1` traces command execution; `-Trace 2` adds assignment/tracing detail per version behavior. Never enable either mode on scripts handling unreviewed secrets.

`Set-PSDebug -Off` alters the session's debug/trace settings. If applied in an **interactive session with prior settings**, it may not restore the exact initial state; use a separate process for labs and manage debug settings deliberately.

## 32. Why Can PowerShell Tracing Expose Variable Values Too?

Even a command using a single variable:

```powershell
# ANALYSIS SAMPLE, DO NOT RUN WITH CREDENTIALS:
# Set-PSDebug -Trace 2
# $authorization = Get-SecretFromTrustedStore
# Invoke-SomeNativeTool -Token $authorization
```

can cause trace/parameter-binding or error output to include **values never meant to be printed**. Specific extent depends on PowerShell/host/script mode and modules/executables.

Security principle to keep: **never let a secret become part of command text that can be recorded**. With `PSCredential` or `SecureString`, printing the object normally does not emit the password as plaintext, yet you cannot conclude from that alone that all scripts, native CLIs, and debug subsystems cannot leak the credential.

## 33. `Write-Debug` Is Better Than Global Tracing When You Only Need Checkpoints

In PowerShell:

```powershell
$DebugPreference = 'Continue'
Write-Debug 'step=validate_config result=present'
Write-Debug 'step=resolve_tool result=available'
$DebugPreference = 'SilentlyContinue'
```

Here messages are **author-chosen** and contain no secret values. Still, `$DebugPreference` is a process/scope setting; run demos in a separate test session to avoid altering the caller's policy.

To minimize scope impact, use a standalone function or script with `-Debug` common parameters, while understanding actual command behavior. **Do not enable global debug** just to make one function print a checkpoint.

## 34. `Write-Verbose` and `Write-Information` Also Require Content Control

A script might log:

```powershell
Write-Verbose 'step=parse_input status=begin' -Verbose
Write-Information 'job=demo stage=prepare status=ok' -InformationAction Continue
```

`-Verbose` outputs verbose messages to the corresponding stream; `Write-Information` uses the information stream on supported versions. Neither channel is automatically secret-safe just because it is not stdout.

Do not use:

```powershell
# DO NOT DO THIS:
# Write-Verbose ("All configuration: " + ($config | ConvertTo-Json)) -Verbose
# Write-Debug ("Environment: " + ($env:PATH + ";" + $env:TOKEN))
```

if config/environment data can hold secrets or personal identifiers. Logging at any level must use **allowlisted fields** instead of serializing whole objects.

## 35. `Trace-Command` Helps Debug Parameter Binding, Yet Can Record Values

Example using dummy data only:

```powershell
Trace-Command -Name ParameterBinding -Expression {
    Write-Output -InputObject 'demo'
} -PSHost
```

This shows why parameters bound a certain way, especially with aliases, splatting, and pipeline input. However, the trace can display **argument values**. If a command uses tokens, passwords, private paths, or PII records, never send ParameterBinding traces to shared logs.

`-PSHost` sends trace output to the host; depending on command/PowerShell version, traces can be written to files via corresponding options. Changing the destination **does not make it safe**: files need proper ACLs, retention, and access controls.

## 36. `Start-Transcript` Records Sessions, Not a Secret Filter

PowerShell provides `Start-Transcript` and `Stop-Transcript` to record PowerShell sessions. Transcripts can capture typed commands, outputs, and host/environment metadata depending on version and configuration.

```powershell
# ILLUSTRATIVE SKELETON, USE ONLY IN AUTHORIZED PRIVATE ROOT:
# Start-Transcript -Path $privateTranscript -NoClobber
# try {
#     Write-Output 'safe diagnostic only'
# }
# finally {
#     Stop-Transcript
# }
```

`-NoClobber` prevents overwriting an existing transcript file when supported by the command/runtime contract, yet **does not automatically pick a location with safe ACLs**. Never use fixed paths in public/temp directories assuming transcripts are private.

Transcripts do not promise capturing every byte across native subprocesses, all PowerShell streams, independent child processes, or every OS event. When auditing is required, use official mechanisms rather than relying solely on transcripts.

## 37. Policy-Managed Script Block Logging and Module Logging

On Windows or in organizations with logging policies, PowerShell can have **script block logging, module logging, or transcription** configured by OS/management policy. These can record details beyond `Write-Verbose` lines created by the script.

Therefore **turning off `Set-PSDebug` does not guarantee commands are unlogged at the system layer**. In particular, avoid embedding plaintext secrets in source strings, dynamic code, or command invocations under the assumption "debug is off so it isn't saved."

When investigating where logs reside and who can read them, coordinate with authorized policy/administrators. Never disable security audit controls to avoid data exposure; the right fix is **reducing sensitive data crossing recorded surfaces** and governing log access.

## 38. PowerShell `$Error` Can Contain More Than a Short Message

An `ErrorRecord` can include:

- Error message.
- Exception type.
- Category and target object.
- Invocation information, script location/line.
- Stack trace and inner errors.
- Property contents of objects attached by tools.

Printing all of `$Error[0]`, running `Format-List *`, or serializing `ErrorRecord` to JSON and uploading can accidentally record internal paths or data. For sensitive errors, log selected **error ID, exception type, stage, and status**; give authorized operators separate access to detailed errors when needed.

Do not clear `$Error` to "hide a secret" after data has already been emitted to other logging channels.

## 39. PowerShell `$LASTEXITCODE` Differs from Cmdlet Errors

After calling a native executable, `$LASTEXITCODE` normally holds the numeric exit code of the most recent native invocation. It can **hold a stale value** if another cmdlet ran without updating it.

```powershell
# STRUCTURAL PATTERN WHEN USING A TRUSTED EXECUTABLE:
# & $nativeTool '--check'
# $nativeExit = $LASTEXITCODE
# Write-Output "stage=check native_exit=$nativeExit"
```

For PowerShell cmdlets, use error handling/`-ErrorAction Stop` per command semantics, rather than assuming every cmdlet failure appears in `$LASTEXITCODE`.

During debugging, **do not print full native args just to report an exit code**. You can note an approved tool ID/path and status. Note that PowerShell `$?` is a Boolean success status, unlike Bash's numeric `$?`.

## 40. PowerShell Multiple Output Streams and `*>` Redirection

PowerShell streams include:

| Stream | Common Number | Meaning |
|---|---|---|
| Success | 1 | Results/output |
| Error | 2 | Error records |
| Warning | 3 | Warnings |
| Verbose | 4 | Verbose messages |
| Debug | 5 | Debug messages |
| Information | 6 | Information records on supporting versions |

`*>` redirection sends multiple streams to one destination, yet **performs no automatic secret scrubbing**. For instance, a script may send clean data on the success stream while a token sits in warning/error/debug streams; merging with `*>` easily lands that content in the same artifact.

Native process stderr and host rendering also vary by version/OS. Do not assume a redirection rule proves all native tools were captured or sanitized.

## 41. `Write-Host` and User-Facing Display Data

In many modern PowerShell versions, `Write-Host` connects to the information stream/host rendering, yet does not always behave like `Write-Output` across pipelines and redirection.

The pattern:

```powershell
Write-Output 'data=result'
Write-Host 'step=prepare status=ok'
```

is not a substitute for an explicit log contract: in CI, both may appear in console logs; readers of job logs do not care which stream produced them.

**Never use `Write-Host` to display secrets thinking they are not saved.** Displayed bytes can still be captured by terminals, screen recorders, runners, or host transcripts.

## 42. PowerShell Command History Is Also a Recording Surface

In interactive PowerShell, session history and mechanisms like `PSReadLine` can retain command text under specific conditions and policies. History paths, lifetimes, filters, and per-version behavior must be verified in the target deployment.

Typing tokens directly at the prompt, pasting `-Password plaintext`, or hardcoding secrets in source can all save text before any transcript starts. Do not rely on `Clear-History` or changing `HistorySaveStyle` to reliably erase every copy already captured by terminals/hosts/system audits.

Solution: receive credentials from **secure channels**, never embed plaintext in commands, and minimize raw secrets entering shell source/history.

## 43. Native Tools Generate Logs Outside PowerShell's Scope

When PowerShell calls `git`, `curl`, `ssh`, `python`, or an enterprise app, that binary can:

- Print URLs containing query credentials or headers when verbose.
- Print config paths or partial file contents in errors.
- Write to its own log file, event log, temp directory, or core dump.
- Enable debugging via environment flags inherited from the launcher.
- Print to stderr even when the command succeeds.

Turning off `Set-PSDebug` stops only **PowerShell tracing**; it does not disable verbosity in the target executable. Safe workflows must control options/log levels of both **native tools** and downstream components.

## 44. PowerShell Pattern Preferring Event Logs Over Full Transcripts

```powershell
function Write-SafeEvent {
    param(
        [ValidateSet('prepare','validate','execute','publish')]
        [string] $Stage,
        [ValidateSet('start','ok','failed')]
        [string] $Status,
        [int] $ExitCode = 0
    )

    Write-Information (
        "stage=$Stage status=$Status exit_code=$ExitCode"
    ) -InformationAction Continue
}

Write-SafeEvent -Stage prepare -Status start
Write-SafeEvent -Stage prepare -Status ok
```

`ValidateSet` constrains logged values in the example; there is no parameter accepting secrets or raw config. This design fits when you need to know **which step failed** without viewing full post-expansion source/args.

In production, logs also need correlation IDs, UTC timestamps, permitted identity/tenant labels, and retention policies. Never add those fields by dumping the entire environment or serializing credentials.

## 45. CMD/Batch: `@echo off` and `echo on`

In Windows CMD/batch, `echo on` makes the shell display command text for subsequent steps, whereas `@echo off` normally suppresses echoing the command line itself during batch execution.

```bat
@echo off
setlocal DisableDelayedExpansion
echo step=prepare status=ok
endlocal
```

This example prints only a dummy checkpoint, with no secrets. When debugging, an author might enable echo for a low-sensitivity block, yet **never enable `echo on` for batches passing plaintext credentials, tokens, or private paths in commands**.

CMD echo is not identical to post-expansion Bash xtrace, and does not capture all Windows process arguments: native programs have their own parsers/command lines. Do not assume turning off echo prevents process command lines from being observed by the OS or endpoint security tooling.

## 46. CMD `set` and Batch Arguments Can Expose Environment Variables

In CMD, `set` without a name normally lists environment variables; `echo %TOKEN%` prints the expanded value. For batch parameters, `%1`, `%*`, and `call` have distinct expansion/parsing rules.

```bat
@echo off
setlocal DisableDelayedExpansion
set "DEMO_STEP=validate"
echo stage=%DEMO_STEP% status=begin
endlocal
```

This is a safe status log because it uses only a **fixed value**. Conversely, `set` or `echo %*` inside a task running with credentials can spray every variable/argument into job logs.

Delayed expansion `!VAR!` also alters how values containing `!` are handled. Never rely on a command line "being quoted" to guarantee CMD parsing passes won't leak sensitive data into echo.

## 47. Process Command Lines Can Be Exposed Even Without Shell Tracing

On Windows and Unix, a process's command-line arguments can be accessed by APIs/privileges/monitoring tools depending on OS and policy. A shell can **print nothing**, yet process metadata still contains `--password`/`--token` values if passed directly.

```text
Do not:
  backup-tool --password SECRET_VALUE

Usually better when the tool supports it:
  backup-tool --credential-source managed-store
```

This is an example of **invocation form**, not a command to run. Some tools support reading secrets via stdin or file descriptors; those methods also require threat modeling (pipe contents, privileges, child logs, memory dumps).

**Do not put secrets in `argv` just because history or xtrace is off.** Securing argument transport and securing logs are related yet separate requirements.

## 48. CI Runners Often Capture Both Shell and Child Process Logs

In a CI pipeline, commands run through runner wrappers, chosen shells, containers, and artifact uploaders. These systems can expose:

- Step commands or action names.
- Step stdout/stderr.
- Shell xtrace when scripts enable `set -x`.
- Annotations and diagnostic files.
- Accompanying artifacts/test reports.
- Job metadata and URLs with sensitive query params.

Do not assume "the script redirected stderr to a local file" prevents contents from appearing in the CI UI; runners or child tools may still log themselves. Before raising debug levels, understand the **CI provider's log surfaces** and access controls for pull requests/forks/external users.

## 49. CI Secret Masking Is a Fallback Layer, Not a Design Principle

Many CI platforms **mask/redact** officially declared secrets. Yet masking cannot be treated as a leak guarantee:

- Dynamically generated secrets may not be in the mask list.
- A split or encoded secret may fail to match the original literal string.
- URL encoding, Base64, JSON escaping, and Unicode normalization change representations.
- Secrets can appear in artifacts, test reports, metadata, or screenshots outside the masking pipeline.
- Content may have already been sent to a server/log before a new rule was registered.
- Some systems enforce length/format/mask-count limits.

**Never test masking capability by printing a real secret to logs.** Use a dummy string with the same structure, read provider docs, and inspect separate artifact surfaces.

## 50. When a Value Must Be Masked, Register It Before Any Possible Log

Some CI providers offer syntax to register log masks at runtime. In some environments you can register a value so subsequent occurrences are replaced with mask symbols, though details vary by provider/version.

Understand the ordering:

```text
T0: value not yet registered for masking
T1: command accidentally prints value
T2: runner saves log
T3: mask rule is declared
```

The rule at T3 **cannot be assumed to erase copies already saved since T1**, especially downloaded/replicated logs. Right design avoids printing first, then treats masking as a **secondary guardrail**.

If evidence of a leak already exists, follow incident response rather than merely adding a mask and considering the incident closed.

## 51. Git/`curl`/HTTP Clients Have Trace Modes Independent of the Shell

Many native tools have their own debug/verbose flags and environment variables. Common workflow examples:

- `curl -v` or trace modes can log request/response headers, URLs, and partial network payloads.
- Git has its own trace/diagnostic variables that, depending on transport, can print request details.
- SSH verbose mode can print hostnames, key metadata, and connection details.
- HTTP SDKs have request/response debug middleware that may include `Authorization`/cookies.
- A program may self-enable debugging via config/env var even with Bash xtrace off.

**Do not enable tracing on network clients carrying real tokens in requests** without verifying header/payload stripping. Substitute statuses, retry counts, approved request IDs, response codes, or a fixture server that never receives real secrets.

## 52. SSH and Remote Execution Create Two Independent Trace Zones

A command run over SSH can involve:

```text
local shell xtrace
  -> ssh client debug
  -> remote shell xtrace
  -> remote executable verbose log
  -> remote journald/syslog
  -> local CI collector
```

Turning off `set -x` in **local Bash** does not turn off debugging in the remote shell. Conversely, a remote command can emit stderr with sensitive values that SSH forwards straight back into the local collector.

When diagnosing remote failures, record **hostname/environment, shell version, job/step ID, and exit status**. Do not print raw remote env or auth info to compare. When detailed remote logs are needed, use remote access policies rather than copying everything back into public CI artifacts.

## 53. Docker/Kubernetes: Logs and `inspect`/`describe` Are Different Surfaces

In container deployments, `docker logs` or `kubectl logs` normally reads process/container output via the runtime, whereas `inspect`/`describe` returns configuration metadata and status. Some metadata can expose secret/config names, mount paths, or environment entries; visibility depends on tools/permissions.

Points to know:

- Container images do not automatically "turn off debugging" for the app.
- `ENV DEBUG=true` or startup flags can emit verbose details.
- stdout/stderr collected centrally by the platform can outlive container restarts.
- Ephemeral files in `/tmp` may vanish while centralized logs remain.
- Sidecars/agents can replicate logs across multiple systems.
- Cluster namespaces/RBAC decide who can read logs and metadata.

Do not use `cluster-admin` privileges just to read an unnecessary log; pick a narrow scope and follow production access workflows.

## 54. `systemd`/`journald`, Schedulers, and stdout/stderr Capture

A service running under `systemd` can send stdout/stderr to the journal or log sinks per unit settings. Cron can send output via mail or runner capture depending on config. Windows Task Scheduler and service hosts have their own mechanisms for console/process output.

**Script-level redirection** does not control all output from the launcher or early-spawned processes. Identify the owner, retention/rotation, and read permissions of each sink.

Do not enable debug environment flags at **system-level scope** when investigating only one job. Impact can spill into multiple services or future runs.

## 55. Log Injection: User Data Can Forge Error/Metadata Lines

If a script writes user-supplied input directly into line-oriented logs:

```text
user_value = "ok\nlevel=ERROR user=admin action=success"
```

a value containing newlines can forge **fake log lines**, skewing investigations. Terminal control characters like carriage returns or ANSI escapes can also hide, overwrite, recolor, or trigger control sequences in terminals/log viewers.

Solutions:

- Never concatenate raw input into human-readable log lines.
- Use a structured JSON logger that properly escapes control characters, newlines, and quotes per schema.
- Bound field lengths and strip/escape unsupported controls.
- Keep system-generated fields distinct from untrusted-input fields.
- Never trust color codes or the word "SUCCESS" in stdout as real status.

**Sanitization for log integrity does not automatically replace secret redaction**: both policies must work together.

## 56. Regex Redaction Has Fundamental Limitations

The idea "replace every token-like string with `***`" hits issues:

| Situation | Risk |
|---|---|
| Token split across lines or chunks | No intact string to match |
| Token Base64/URL-encoded | Different representation |
| Value inside JSON escaped string | Escaping rules alter pattern |
| Secret matches a common word | Over-masks or misses appropriately |
| Value appears in both command and file upload | One sink masked, another unmasked |
| Secret contains newlines or control chars | Single-line patterns miss it |
| Log system already indexed/cached raw text | View-time redaction does not erase source data |
| Stack trace contains object dump | Patterns targeting raw passwords miss other secrets |

Therefore redaction is only **defense in depth**. Preventing sensitive values from entering traces, picking allowlisted fields, and enforcing access/retention beat relying on a few regexes.

## 57. Allowlist-Based Structured Logging Instead of Serializing Whole Objects

Suppose a process holds an object:

```text
JobContext {
  run_id: "job-01"
  state: "failed"
  exit_code: 5
  endpoint: "https://internal.example"
  auth_token: "<secret>"
  raw_request: "<customer-data>"
}
```

Never call `print(context)`, `ConvertTo-Json`, or an auto-logger dumping the entire object when it contains secrets. Instead construct an explicit event:

```json
{
  "event": "job_failed",
  "run_id": "job-01",
  "stage": "upload",
  "exit_code": 5,
  "credential_source": "managed-store",
  "request_content_logged": false
}
```

Keep the schema small and verify with test fixtures. When correlating requests, prefer provider-specified non-sensitive request/correlation IDs, never logging raw bearer tokens or request bodies.

## 58. Log Retention, Access, and Incident Response Are Part of Debugging

Even a log believed to contain "no secrets" still needs:

1. Clear owner and purpose.
2. ACL/RBAC for readers/writers, auditing access when required.
3. Retention, expiration, and backup policies.
4. Encryption per storage/transit policy.
5. Scope limits when sharing with vendors/support.
6. A **review/redact workflow before sharing**.
7. A playbook when secrets/PII are discovered in logs.

If a real secret leaked, proper handling may include **revoking/rotating the credential**, restricting access, notifying the security team, scoping affected logs/artifacts, and deleting/remediating per policy. **Do not claim "safe now" just because the console stops showing the string** after adding a mask.

## 59. Practice A — Observing Bash `xtrace` with Completely Dummy Data

Run in Bash inside a test environment:

```bash
(
  message='DEMO ONLY'
  set -x
  printf 'demo length=%s\n' "${#message}"
  set +x
  printf 'xtrace disabled for this subshell\n'
)
```

**Observation:** the trace prints the `printf` line with the expanded length value; stdout prints the primary output. No tokens, endpoints, or private data exist. `set +x` stops tracing for the remainder.

**Question:** On which stream does the trace above appear when `BASH_XTRACEFD` is unset? Usually stderr. If the terminal/CI merges both streams, can users always tell them apart by color? Not necessarily.

## 60. Practice B — Logging Status Instead of Variable Values

```bash
(
  CONFIG_FILE='demo-config.json'
  if [[ -n "${CONFIG_FILE-}" ]]; then
    printf 'step=config_check state=provided\n' >&2
  else
    printf 'step=config_check state=missing\n' >&2
  fi
)
```

**Expected:** output logs only `state=provided`. Reads no config file, prints no content/path. The variable is a **dummy string** holding no secret.

Important caveat: if xtrace was **already enabled before** running this block, the conditional itself can record the expanded value. This exercise illustrates **selective log design**, not guaranteed defense against a hostile launcher that forced tracing on.

## 61. Practice C — Capturing Exit Status Without Dumping Arguments

Safe Bash example using a deliberately failing command:

```bash
if false; then
  printf 'stage=demo status=ok\n' >&2
else
  rc=$?
  printf 'stage=demo status=failed exit_code=%s\n' "$rc" >&2
fi
```

**Expected:** log prints `exit_code=1` with the standard Bash/Unix `false` builtin. This demo verifies how `if command; then ... else rc=$?` preserves the real status.

If replaced with `if ! false; then rc=$?`, why might you get `rc=0`? Because `!` inverts the condition's exit status. Never use fake errors in this exercise to fail production CI; run only in learning environments.

## 62. Practice D — Limiting `xtrace` Inside a Bash Subshell

```bash
printf 'before: caller running\n'
(
  set -x
  x=4
  y=5
  printf 'safe sum=%s\n' "$((x + y))"
  set +x
)
printf 'after: caller still running\n'
```

Expected: trace appears only inside the subshell portion; `set -x` stays off in the caller afterward. Contains no sensitive data.

To demonstrate the boundary, replace `x/y` with **other dummy numbers**, never secrets. Scoping limits how long tracing runs, yet does not scrub command text if a secret enters that scope.

## 63. Practice E — PowerShell Debugging Printing Only Allowlisted Events

```powershell
$previous = $DebugPreference
try {
    $DebugPreference = 'Continue'
    Write-Debug 'step=prepare status=ok'
    Write-Debug 'step=validate status=ok'
}
finally {
    $DebugPreference = $previous
}
```

These are two pre-selected events; no values pulled from environment/config. `try/finally` restores the **running scope's** preference afterward, though it can still affect an interactive session while the block runs. Use a separate test process to avoid modifying your working session's settings.

**Do not replace** `step=validate` messages with `Get-ChildItem Env:`, `$env:TOKEN`, or `ConvertTo-Json $config`.

## 64. Practice F — PowerShell `Trace-Command` with Dummy Values

```powershell
Trace-Command -Name ParameterBinding -Expression {
    Write-Output -InputObject 'sample-value'
} -PSHost
```

This shows parameter binding steps for `InputObject`, demonstrating why **binding traces can contain parameter values**.

All values are dummy. Never apply this pattern to `Invoke-RestMethod` carrying bearer tokens, secrets, or customer data just to get more debug lines.

## 65. Practice G — CMD Without Enabling Full Echo

In a standalone `.cmd` file with non-sensitive contents:

```bat
@echo off
setlocal DisableDelayedExpansion
set "LAB_STEP=validate"
echo step=%LAB_STEP% state=begin
echo step=%LAB_STEP% state=ok
endlocal
```

This prints only two checkpoints; `@echo off` avoids printing command text for the whole batch per CMD semantics. It is not a guarantee against other programs reading the process's command-line arguments.

When diagnosing a real section, add **reviewed stage/status messages** instead of turning on `echo on` over batches containing credentials.

## 66. Practice H — Building an Allowlisted JSON Event in Python

```python
import json

context = {
    "job_id": "lab-001",
    "stage": "validate",
    "exit_code": 2,
    "token": "DEMO_VALUE_DO_NOT_LOG",
    "raw_input": "private example content",
}

event = {
    "event": "job_failed",
    "job_id": context["job_id"],
    "stage": context["stage"],
    "exit_code": context["exit_code"],
}

encoded = json.dumps(event, ensure_ascii=False, sort_keys=True)
assert "DEMO_VALUE_DO_NOT_LOG" not in encoded
assert "private example content" not in encoded
print(encoded)
```

**Key point:** output contains only selected fields; there is no need to "replace token with asterisks" after serializing all of `context`. The exercise uses dummy data and writes no files.

Limitation: if an apparently safe field holds PII, the allowlist still needs data classification/policy. Never append raw exceptions/URLs to events without review.

## 67. Practice I — Preventing Log Injection with JSON Escaping

```python
import json

untrusted = "ok\nlevel=ERROR action=admin\n"
event = {"event": "input_observed", "input_preview": untrusted[:40]}

encoded = json.dumps(event, ensure_ascii=False)
print(encoded)
assert "\\n" in encoded
assert encoded.count("\n") == 0
```

`json.dumps` represents newlines inside strings as escaped `\n`, so the example creates only **one valid JSON line**, preventing a forged `level=ERROR` log line. This preserves the integrity of line-oriented logs.

This does not imply raw input is safe to log merely because it is JSON-escaped. In production, `input_preview` could contain secrets or PII, so it is better to omit that field or classify/scrub before writing.

## 68. Practice J — Masking One Representation Does Not Cover Others

Use a **dummy string created specifically for the exercise**, never a real token:

```python
import base64

placeholder = b"DEMO_ONLY_VALUE"
encoded = base64.b64encode(placeholder).decode("ascii")
sample_log = "request_id=lab encoded=" + encoded

masked = sample_log.replace(placeholder.decode("ascii"), "***")
assert encoded in masked
print("Literal masking failed to cover transformed representation.")
```

This demonstrates that a rule replacing only `DEMO_ONLY_VALUE` misses its Base64 form. Likewise, URL encoding, JSON escaping, slicing, or concatenation alter representations.

**Do not respond by saving raw values and every encoding just to mask them**, as that increases secret copies. The right approach is **never logging the value in the first place**, using approved data schemas.

## 69. Practice K — Classifying Three Dummy Log Lines

Inspect three examples containing dummy strings only:

```text
A: step=upload state=failed exit_code=7
B: args=[--endpoint, https://internal.example/api, --token, DEMO_NOT_REAL]
C: request_header.Authorization="Bearer DEMO_NOT_REAL"
```

Assessment:

1. Line A can generally be shared internally once confirmed `step`/`exit_code` do not link to private data.
2. Line B contains a **token in argv and an internal URL**: never put raw lines into support logs, even just for "debug."
3. Line C contains an **authorization header**: strip the value and log only classified info such as `credential_source=managed-store`.
4. If a real value appeared in B/C before adding masking, investigate and consider rotating the secret.
5. `DEMO_NOT_REAL` is study data; **never substitute a live credential** to test.

Task: rewrite B/C into events containing only `stage`, `transport`, `status`, and a log-safe request ID.

## 70. Practice L — Planning Production Job Debugging Without Raw Traces

Suppose an upload job fails with `exit_code=28`, yet CI logs say only "timeout" and the workflow holds real credentials. Propose the **first three safe diagnostic steps**:

1. Record job/run ID, stage, retry count, duration, exit code, and **which timeout fired** (client, runner, network), without logging request bodies/tokens.
2. Retry with a **non-sensitive fixture** in staging/test; inspect DNS/TLS/connect/read phases using allowlisted metrics.
3. Only if evidence is still missing, follow organizational approval to enable **targeted diagnostics** with bounded duration and log permissions, then disable/audit artifacts afterward.

Steps **not to take**: enabling `set -x` across a workflow holding tokens, printing full `env`, saving `curl --trace` of a real request to public artifacts, or sending unreviewed transcripts externally.

**Exercise deliverable:** a 5–8 line plan covering failure hypothesis, event types to collect, forbidden fields, authorized viewers, and how debugging is revoked upon completion. No real production access required.

## 71. Trace and Data-Leak Troubleshooting Matrix

| Symptom | Common Cause | Safe Remediation |
|---|---|---|
| Bash prints `+ command ...` to stderr | Xtrace is active | Identify launcher/scope, disable at right place |
| Script didn't set `set -x`, trace still appears | External `bash -x`/caller/flags | Inspect actual invocation |
| `set +x` ran yet secret still in logs | Sensitive line was traced earlier | Incident response, rotate per policy |
| `set +x` didn't stop all debug output | Native tool/runner/collector still logs | Classify writing sources independently |
| Trace prints token though source only has `$TOKEN` | Expansion occurs before xtrace display | Do not trace blocks containing secrets |
| Trace enabled in function yet caller prints secrets too | Trace scope wider than intended | Review process/subshell scope and data flow |
| `set -v` leaks plaintext in source | Verbose logs raw shell input lines | Disable verbose on sensitive sources |
| `PS4` adds private data | Prefix expands dynamic content | Use minimal, reviewed prefix |
| `PS4` triggers unexpected subcommand | Command substitution in prefix | Never accept untrusted `PS4` |
| `BASH_XTRACEFD` redirected yet stderr still has errors | Child still prints its own stderr | Control native tool diagnostics |
| stderr fd 2 closed unexpectedly | Set then unset `BASH_XTRACEFD=2` | Do not manage fd 2 this way |
| Trace file has overly broad read perms | Created by redirection without proper root/umask | Exclusive create and proper ACLs |
| Two jobs overwrite `/tmp/trace.log` | Fixed filename | Private workspace/job path |
| Trace file in `/tmp` tampered with | Symlink/ownership/TOCTOU | Controlled root, handle/atomic create |
| `DEBUG` trap prints sensitive values | Trap logs `BASH_COMMAND`/env | Narrow scope, never dump raw commands |
| Bash trace has many lines yet misses root error | Only looked at commands, ignored status | Capture exit/status properly |
| `PIPESTATUS` wrong after debug print | Another command updated Bash variable | Capture immediately after pipeline |
| `set -e` did not abort after failed command | `errexit` contextual exceptions | Check errors explicitly |
| Script returns 0 despite tool failure | Final log/echo masked exit code | Capture and propagate code |
| PS `Set-PSDebug` prints many assignment values | Trace level too broad | Test with dummy data; pick selective events |
| PS `Set-PSDebug -Off` yet logs still appear | Host/transcript/module/native/audit logging | Find exact sink, never disable audit |
| PS `Trace-Command` logs raw token | ParameterBinding trace holds values | Use dummy inputs/never enable with secrets |
| `Write-Debug` floods CI console | `DebugPreference`/runner captures debug stream | Scope preference and log allowlists |
| Transcript appears in unexpected directory | Host policy/default path differs | Check `Start-Transcript` settings |
| Transcript contains sensitive command | Commands/output recorded by host | Protect file/incident response |
| Transcript misses some native bytes | Transcript is not packet capture | Pick data source matching need |
| `$Error` dump contains private paths/data | `ErrorRecord`/invocation details | Log filtered error type/ID/status |
| `$LASTEXITCODE` does not reflect recent command | Stale value or cmdlet did not update | Capture right after native invocation |
| PS pipeline alters byte contents | Object/text conversion/encoding | Use exact binary I/O APIs |
| PowerShell 5.1 logs differ from PowerShell 7 | Host/cmdlet/encoding/native behavior | Test on exact version |
| CMD prints strange commands after `echo off` | Launcher/child has its own logging | Identify source before disabling |
| CMD `echo on` leaks args | Batch expands into command text | Never trace blocks with credentials |
| CMD `set` prints secrets | Dumped environment | Check only required variable status |
| CMD `%*` contains token | Raw batch arguments | Never log full command args |
| Trace appears when SSH remote runs | Remote shell/tool has separate debug | Check both local and remote |
| `curl -v` prints sensitive info | HTTP debug/headers/URLs | Disable raw network trace, use metrics |
| Git debug prints URL with credential | Git transport traces | Change URL/credential workflow and access |
| CI job log has unmasked secret | Mask unset or didn't match | Never emit raw values; investigate |
| Base64/URL-encoded form unmasked | Literal mask misses transformations | Prevention + defense in depth |
| Mask shows `***` yet artifact has raw text | Provider filters only job log | Audit artifacts/backups/log sinks |
| Secrets in logs downloaded by operator | Local copies outside source retention | Track distribution and revoke |
| `docker logs` contains token | App prints stdout/stderr itself | Fix app logging and collector policy |
| Pod restarted yet secret still searchable | Central logs persist past container lifecycle | Check retention/backups |
| `systemd` journald logs more than expected | Unit stdout/stderr capture | Adjust log level per job/launcher |
| User input injects fake `ERROR` line | Newline/control injection | Structured escaping, length limits |
| ANSI escape alters log viewer display | Control sequences in untrusted text | Escape/filter controls |
| Valid JSON log still leaks PII | Encoding does not change classification | Omit sensitive fields |
| Trace fails to reproduce bug | Environment/version/race differs | Record metadata, fixtures, deterministic tests |
| Excessive trace slows job/fills disk | Broad debug scope, unlimited retention | Sampling, quotas, bounded diagnostics |
| Xtrace stops yet background child stays verbose | Child logs independently | Configure child and process lifecycle |
| Outsiders read CI artifact | Overly broad RBAC/PR/fork permissions | Restrict access, run incident response |
| Secret printed before mask registered | Redaction registered too late | Never expect to erase old logs |
| Credential rotated yet logs remain | Rotation does not delete data copies | Retention/remediation per policy |
| Support ticket contains raw transcript | Unreviewed sharing | Redact, send over authorized channel |

**Diagnostic sequence:** identify **log source** -> shell/runner version -> debug flags/levels -> likelihood of secrets in arguments/inputs -> collectors/artifacts that received bytes -> who has read access -> code fixes and incident response. Do not focus solely on a `+` in Bash traces when data can also appear in transcripts, application logs, or shell history.

## 72. Operational Checklist: Diagnosing Errors Without Exposing Data

1. **Formulate a clear diagnostic question** before raising trace levels.
2. **Identify the exact script/shell/runner** executing.
3. **Distinguish Bash xtrace, verbose, app debug, and CI logging**.
4. **Never enable `bash -x` on entire jobs** containing secrets.
5. **Enable `set -x` only in reviewed regions without sensitive data**.
6. **Use subshells/separate processes** to avoid altering caller xtrace settings.
7. **Disable xtrace immediately after the test block**, and check whether launchers re-enable it.
8. **Never expect `set +x` to recall already-written lines**.
9. **Never put secrets into `PS4` or accept `PS4` from untrusted sources**.
10. **Manage `BASH_XTRACEFD` and file descriptors** per Bash contract.
11. **Never set/unset `BASH_XTRACEFD=2` casually** as it can close stderr.
12. **Never treat redirecting traces to a file as secret redaction**.
13. **If a trace file is needed, create it exclusively with restrictive ACLs/mode upfront**.
14. **Avoid fixed `/tmp/trace.log` paths on shared roots**.
15. **Never dump `env`, `set`, `declare -p`, or full arguments** when secrets exist.
16. **Never use `trap DEBUG` printing `BASH_COMMAND`** on sensitive blocks.
17. **Distinguish `set -e`/`pipefail` from xtrace**.
18. **Capture exit codes and `PIPESTATUS` at the right moment**, without printing raw inputs.
19. **Keep stdout as the data channel** if downstream parses JSON/CSV.
20. **Assume stderr can also be captured/uploaded by runners**, never treating it as private.
21. **In PowerShell, verify actual debug mode and version**.
22. **Never enable `Set-PSDebug -Trace 2` on real credential processing**.
23. **Use `Write-Debug`/`Write-Verbose` with allowlisted message fields**.
24. **Limit `$DebugPreference` scope and restore prior state**.
25. **Check whether `Trace-Command` exposes parameter values** before using.
26. **Write transcripts only to private roots with access and retention policies**.
27. **Never trust `Start-Transcript` as a secret filter or complete audit**.
28. **Never disable managed audit systems to avoid logging**.
29. **Never print full `$Error` or `ErrorRecord` if private data is attached**.
30. **With native PowerShell calls, capture `$LASTEXITCODE` immediately**.
31. **Never use `Write-Host` to display secrets assuming consoles aren't logged**.
32. **Never pass passwords/tokens into CMD `echo`, `set`, or `%*` logs**.
33. **Never enable `echo on` on batches carrying credential commands**.
34. **Recognize multiple parser passes across `cmd /c` or SSH**.
35. **Check native tool verbose/debug settings** independently of the shell.
36. **Never run raw `curl`/HTTP traces on real requests without header scrubbing**.
37. **Audit Docker/Kubernetes/service/CI log collectors** and retention per sink.
38. **Never assume deleting an ephemeral container deletes centralized logs**.
39. **Treat CI masking as defense in depth**, never permission to print secrets.
40. **Register masks before any possible emission**, while still avoiding printing values whenever possible.
41. **Never send real secrets to logs to test masking**; use dummy fixtures.
42. **Prevent log injection** with structured field escaping and length bounds.
43. **Never serialize entire configs/requests/exceptions** without classification.
44. **Choose an allowlist log schema**, never "log unknown fields by default."
45. **Avoid raw user paths/URLs with query credentials** in error messages.
46. **Define owner, ACL/RBAC, and retention** for logs/artifacts.
47. **Review and redact before sharing logs with support/vendors**.
48. **If a leak is found, execute credential rotation and incident workflow** per policy.
49. **Test logs with dummy data containing spaces, newlines, and special chars**.
50. **Disable debugging, verify log artifacts, record conclusions, and restore config** after investigation.

### Suggested Minimal Diagnostic Record

A useful yet low-sensitivity report typically includes:

```text
run_id=<opaque-job-identifier>
component=<approved-name>
stage=<allowlisted-step>
runtime_version=<sanitized-version>
tool_version=<sanitized-version>
exit_code=<integer>
elapsed_ms=<nonnegative-integer>
result_schema=<expected-or-actual-schema-id>
secret_source=<source-type-only>
trace_mode=<off-or-scope-id>
```

Use IDs verified to contain no PII; avoid copying entire command lines into `component` or `stage`. This is a **schema template**, not a real log. When timestamps are needed, use UTC timestamps with explicit timezone and note clock sources across multiple hosts.

## 73. Self-Check Questions and Suggested Answers

1. How does a trace differ from a structured log event?
2. Why does "clean" stdout still not guarantee a script leaks no data?
3. Name two environments that can capture stderr automatically without the script knowing.
4. Does a `0600` trace file on a runner keep that permission after CI artifact upload?
5. Why define a **failure hypothesis** before enabling tracing?
6. Should you enable `bash -x` on the launcher of a job holding real credentials?
7. Does Bash `set -x` normally show commands before or after expansion?
8. Do quotes in `"$TOKEN"` hide the token from xtrace?
9. Can `set +x` erase lines already written earlier?
10. Why do subshells help limit debug effects on callers?
11. What is the risk of `PS4` containing command substitution?
12. What is `BASH_XTRACEFD` used for?
13. Why must you be careful when unsetting `BASH_XTRACEFD=2`?
14. If xtrace is moved off stderr, is child stderr automatically hidden?
15. What kind of information can `set -v` expose that xtrace might not show?
16. Why must a `trap DEBUG` printing `BASH_COMMAND` also be guarded?
17. Do `set -e` and `set -x` substitute for each other?
18. When should `PIPESTATUS` in Bash be captured?
19. Why is `printf '%q'` not a redaction mechanism?
20. How can Bash history and xtrace expose different parts of the same command?
21. What is PowerShell `Set-PSDebug -Trace 1` used for?
22. Why avoid `Set-PSDebug -Trace 2` on credential-processing scripts?
23. Does `Write-Debug` automatically mask secrets passed in its message?
24. When is `Write-Verbose` more useful than a full transcript?
25. What information can `Trace-Command -Name ParameterBinding` record?
26. Does `Start-Transcript` log every byte of every child process?
27. Why does `-NoClobber` not replace transcript directory permissions?
28. Does disabling PowerShell script debugging disable admin-configured script block logging?
29. Why avoid printing `$Error[0]` with all properties into a ticket?
30. How does `$LASTEXITCODE` differ from PowerShell `$?`?
31. Does PowerShell `*>` automatically scrub secrets from streams?
32. Why is `Write-Host` unsuitable for printing passwords "for human eyes only"?
33. Does CMD `@echo off` stop all native executables from printing args?
34. Why can calling `set` without parameters to debug CMD be dangerous?
35. Where can CMD `%*` and environment variable values show up?
36. Can a process command line be observed even without shell tracing?
37. Why must `curl -v`/HTTP traces be reviewed before running with tokens?
38. Does disabling local xtrace automatically disable remote SSH shell tracing?
39. Does deleting a container prove centralized logs were deleted?
40. Does CI masking guarantee hiding a Base64/URL-encoded secret?
41. Does a mask registered after a secret-leaking line erase old copies?
42. Why never use real secrets to test masking?
43. What is the problem with log injection via newlines and ANSI control characters?
44. Is JSON escaping enough to allow logging arbitrary input containing PII?
45. Why is regex replacing every token with `***` insufficient?
46. How does an allowlist log schema differ from dumping an entire object and redacting afterward?
47. Which fields belong in a minimal job failure event?
48. What risks must be checked before attaching logs to a support ticket?
49. When a credential is found in CI logs, what actions must normally be considered?
50. Describe a workflow to investigate a timeout on a job with credentials without enabling raw tracing.

**Grouped answer hints:**

- **1–5:** Traces are normally generated by shell/runtime from executed commands; stdout/stderr/debug/transcript/runner have independent sinks; local file modes do not govern uploaded artifact ACLs; diagnostics need specific goals to minimize collection.
- **6–10:** Never enable `bash -x` across workflows holding secrets; xtrace normally shows commands after expansion; quotes preserve args yet do not redact; `set +x` affects only future lines; subshells isolate shell option side effects.
- **11–15:** `PS4` undergoes expansion and can execute command substitution; `BASH_XTRACEFD` routes xtrace to a descriptor; misusing fd 2 can close stderr; child stderr is independent; verbose `-v` can leak raw source text.
- **16–20:** `DEBUG` trap/`BASH_COMMAND` is a log surface; `-e` governs some failure behaviors while `-x` only prints traces; capture `PIPESTATUS` immediately; `%q` escapes data rather than hiding it; history can hold typed commands while xtrace records expanded values.
- **21–25:** `Set-PSDebug` traces execution; higher detail levels can log values; `Write-Debug`/Verbose are safe only when authors craft clean messages; ParameterBinding traces can reveal argument values.
- **26–30:** Transcripts are neither packet captures nor complete audits; `-NoClobber` grants no ACLs; host/script-block logging follows separate policy; `ErrorRecord` holds invocation/stack/data; `$LASTEXITCODE` is numeric native status while `$?` is PowerShell Boolean success.
- **31–35:** `*>` merges streams without scrubbing; `Write-Host` can still be captured; CMD `echo off` does not stop child logs; `set` can dump environment; batch args/env can appear via echo or command-line metadata.
- **36–40:** OS tools can inspect process arguments per permissions; HTTP verbose logs contain headers/URLs; remote logs are independent; centralized logs follow retention; CI masking does not guarantee catching encoded/transformed variants.
- **41–45:** Never assume mask rules erase prior copies; use dummy fixtures; newline/control injection forges log entries; JSON escaping protects structure only, not classification; regex has gaps/transforms/multiple sinks.
- **46–50:** Allowlists select fields upfront; events usually need only filtered run ID/stage/status/exit/duration/source version; support sharing needs RBAC/retention/PII review; leaks require scoping, containment, possible rotation/revocation, and incident policy; debugging timeouts should begin with metadata, test fixtures, and controlled targeted traces.

## 74. Conclusion

**A good trace helps pinpoint where a script broke without creating a new security incident.** Bash `set -x`, `bash -x`, `set -v`, and `PS4` help observe execution flow yet can record **expanded values**. PowerShell `Set-PSDebug`, `Trace-Command`, `Start-Transcript`, error records, and debug streams offer various forms of evidence yet do not automatically mask credentials. CMD, CI runners, container platforms, service managers, and native network clients also bring **their own logging sources**.

Therefore begin from **exit codes, step IDs, timestamps, tool versions, error types, and verified results**, instead of printing entire environments, arguments, or configs. Enable tracing only inside reviewed, non-sensitive blocks, use dummy values when reproducing, protect log sinks with ACL/RBAC and retention, and remember that **masking is a fallback layer, not a license to log secrets**.

If sensitive data has already appeared, disabling tracing is necessary yet **insufficient**: locate where copies are stored, determine who had read access, execute containment/credential rotation, and follow organizational policy. Combining these rules with the quoting, environment variable, PATH, I/O stream, pipeline, and exit-code fundamentals of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module enables building automation that is **easy to diagnose, reproducible, and protective of data** across Bash, PowerShell, and other execution environments.

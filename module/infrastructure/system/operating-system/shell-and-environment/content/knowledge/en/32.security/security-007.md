# Secrets in Arguments, Environment, History, and Logs

A command that succeeds is not necessarily a command that ran securely. API tokens, passwords, private keys, cookies, or database connection strings can accidentally appear in **process arguments**, **environment variables**, **shell history**, **debug logs**, CI records, or temporary files. Once a secret has entered these places, clearing the command line from the terminal does not mean every copy has disappeared.

In the **Security** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson focuses on the lifecycle of secrets when working with shells, scripts, and child programs. The goal is to understand where data travels, who can observe it, how to limit exposure scope, and how to respond when a secret has been leaked.

> **Practice principle:** all names such as `DEMO_TOKEN`, `API_SECRET`, and values in examples are placeholders, not real credentials. Do not enter real secrets into the command line, examples, chat, source code, or logs for testing. If a credential is suspected of being exposed, revoke/rotate it according to the procedure of the system that owns the credential.

## 1. Learning Objectives

After this lesson, you can:

- Identify secret exposure surfaces in **argv, process inspection, environment, shell history, terminal transcripts, tracing, logs, and crash dumps**.
- Explain why quoting and escaping only protect syntactic boundaries and **do not make a secret confidential**.
- Distinguish shell variables, process environment, program arguments, stdin, file descriptors, and configuration files.
- Understand that child processes can inherit the environment and why putting a secret into the environment is not a secret store.
- Recognize how Bash, Zsh, Fish, CMD, and PowerShell store history or record transcripts.
- Disable/restrict debug modes that may print expanded values, especially `set -x`, PowerShell tracing, and CI shell tracing.
- Design structured logging, field-level redaction, and appropriate retention.
- Provision secrets using a secret manager, OS credential store, CI secret integration, or workload identity with least privilege/minimal scope.
- Choose a less-exposed way to pass sensitive data for a specific process or job.
- Know the limitations of stdin, pipes, temporary files, `chmod 600`, and `SecureString`.
- Respond when a secret has appeared in history/logs/artifacts: revoke, rotate, audit usage, and handle copies.

## 2. What Is a Secret and Why Must It Be Protected?

A **secret** is data that, if known or used by an unauthorized party, can cause harm if obtained. Examples:

| Type | Example | Risk if exposed |
| --- | --- | --- |
| Password | Account/service password | Unauthorized login |
| API token | Service invocation token | Unauthorized API usage or quota consumption |
| Private key | SSH/TLS/signing key | Identity impersonation or decryption/signing with the key's permissions |
| Session cookie | Login session cookie | Hijacking an active session |
| Database credential | Username/password/connection string | Reading, modifying, or deleting data |
| Cloud credential | Access key, refresh token | Access to cloud resources |
| Signing secret | HMAC/JWT signing key | Forging messages or tokens |
| Recovery code | Recovery code | Bypassing certain verification steps |

Not every configuration value is a secret. Hostnames, ports, environment names, or paths may not grant authentication, yet can still be **internal information**. Classify data according to your organization's policy; do not assume a value that is "not a password" is always safe to make public.

### 2.1. Three Core Properties

- **Confidentiality:** only authorized principals can read it.
- **Integrity:** the secret is not replaced or modified without authorization.
- **Availability:** authorized users/applications can retrieve and use the secret when needed.

A protection measure that only keeps a value confidential while preventing the application from obtaining the credential at runtime does not fully solve the operational problem. Protection, provisioning capability, rotation, and revocation must be balanced.

### 2.2. Secrets Have a Lifecycle

```text
Create/provision
    |
    v
Store in secret manager / OS store
    |
    v
Grant access to the exact user / job / process
    |
    v
Application uses it for a short duration
    |
    v
Revoke / rotate / expire
    |
    v
Handle copies, logs, and artifacts per policy
```

A secret must be protected from creation until expiration, along with all copies produced along the way. Simply deleting a variable from the shell does not erase the credential from logs, history, configuration files, backups, or artifacts.

## 3. Secret Exposure Surfaces

A secret can pass through multiple layers:

```text
User / secret manager
          |
          v
Shell command line  ------> Shell history
          |
          v
Executable argv    ------> Process inspection / audit
          |
          +----> Environment ------> Child process inheritance
          |
          +----> stdin / pipe ------> Receiver / debug capture
          |
          +----> File descriptor / temp file
          |
          v
Application / build tool
          |
          +----> Debug tracing / transcript
          +----> Application logs
          +----> CI logs / artifacts / crash dump
```

Each arrow is an opportunity for data to be copied, recorded, inherited, or accessed by another principal. **There is no single transmission method that is automatically safe under every threat model.**

### 3.1. Command Line and Arguments

Example of **what not to do**:

```bash
# ANTI-PATTERN: do not place real secrets in an argument.
some-client --token "DEMO_TOKEN_VALUE"
```

The secret may appear in:

- Process/command line listings such as `ps`, process administration tools, or Task Manager UI.
- Audit records, process accounting, telemetry, endpoint security, or monitoring tools.
- Shell tracing, CI command echo, exception messages, or wrapper logs.
- Process launch records and crash diagnostics.

Whether others can read the command line depends on the OS, permissions, namespaces, configuration, and observation tools. On some systems, users under the same account or privileged principals can read it; on others, restriction mechanisms exist. **Do not rely on "my machine doesn't show it in ps" to conclude it is safe.**

### 3.2. Quoting Does Not Hide Arguments

```bash
# Quotes keep the token as a single argument, but do not hide it from process inspection.
some-client --token "$DEMO_TOKEN"
```

Quotes help the shell preserve argument boundaries and avoid word splitting/globbing. After invoking the executable, the program still receives the value in **argv**. The secret can be observed via the command line or logged by the tool.

### 3.3. Environment Variables

```bash
export DEMO_TOKEN='placeholder-only'
some-client
```

Environment variables do not automatically appear in the command line, but child processes typically **inherit the environment passed at launch**. Secrets can enter:

- Child processes that do not actually need the credential.
- Diagnostic output, process inspection, or crash dumps.
- Build/test scripts, plugins, hooks, and subprocesses.
- Container metadata, job configuration, or `inspect` tools.

Environment variables are useful for runtime configuration, but they are not a **dedicated secret vault**. Limit the set of variables passed to children and use a secret manager/credential provider when supported by the system.

### 3.4. Shell History

A shell can save entered commands for reuse. If a user types a literal secret on the command line, it can end up in the history file, dotfile sync, backups, or configuration management systems.

### 3.5. Logs and Tracing

Even when a secret is not in argv/history, a wrapper can print:

- The entire environment.
- Arguments before invoking a tool.
- HTTP headers or connection strings.
- Request/response bodies.
- Expanded commands during shell debugging.
- Exceptions containing URLs or authentication details.

Logs may be forwarded to a log aggregator, SIEM, support system, tickets, dashboards, or retention archives. **Redacting after logs have already been distributed does not guarantee revocation of every copy.**

## 4. Arguments: Exposure Paths and Alternative Designs

An executable receives arguments as strings/arguments provided by the runtime. If a secret is passed via an option like `--password`, it becomes part of the **command invocation** data.

### 4.1. Do Not Pass Passwords/Tokens Directly

Avoid:

```text
client --password ACTUAL_PASSWORD
client --api-key ACTUAL_API_KEY
```

Do not use variants such as:

```text
client --password="$PASSWORD"
client --api-key %API_KEY%
```

Placing the value in quotes or referencing a variable does not change the fact that **the tool receives the secret in arguments**.

### 4.2. Prefer a Credential Provider or Supported File Descriptor

The order of preference depends on the tool, but consider:

1. Built-in **OS credential store/secret manager** API or workload identity.
2. The tool's official credential helper/agent mechanism.
3. An interface to read secrets from **stdin or a file descriptor** if supported by the tool and it does not log the contents.
4. A configuration/credential file with proper ACLs and permissions, if the tool requires a file.
5. Narrowly scoped environment variables, if the tool only supports this method and the risk is acceptable.

Not every tool supports stdin/FD; do not invent a `--password-stdin` option for a tool that does not have it. Read the contract/documentation for the actual program version.

### 4.3. Secret Prompts Are Safer Than Typing on the Command Line

A program can display its own masked-input prompt, retrieve credentials via an appropriate API, or use an OS credential provider. Prompts keep secrets out of command text/history, but you still need to consider **terminal recording, screen sharing, clipboard managers, keyloggers, and memory**.

Do not enter passwords into a spoofed prompt from an unreviewed script. Verify the program and endpoint before entering credentials.

### 4.4. URLs Containing Credentials Are Especially Prone to Logging

Avoid:

```text
https://username:password@example.invalid/path
https://service.invalid/path?access_token=SECRET
```

URLs can be recorded in browser history, proxy logs, server access logs, referrers, exceptions, telemetry, and command lines. **Do not place passwords/tokens in URL query strings or user-info** when the protocol/tool offers a safer header or credential provider option.

## 5. Environment Variables: Convenient for Configuration, Not a Secret Vault

The environment is passed to a process at launch. On Unix-like systems, the shell marks variables for export so children receive them; on Windows, a process receives an environment block via the API/launcher. After creation, a process has its own environment, and changing a variable in the parent does not automatically update already-running processes.

### 5.1. Exported Variables Are Inherited

```bash
# Bash/Zsh: illustration using a placeholder value only.
DEMO_MODE='test'
export DEMO_MODE
some-command
```

If `some-command` spawns additional child processes, those child processes can continue inheriting `DEMO_MODE` depending on how the launcher passes the environment. Even if `some-command` does not need this variable, it can still receive extraneous data.

### 5.2. Pass Only an Allowlist to Children

If the tool supports it, build a minimal environment specifically for that child instead of copying all secrets from the shell:

```bash
# Unix illustration; pass only selected variables.
env -i PATH='/usr/bin:/bin' DEMO_MODE='test' some-command
```

`env -i` launches the command with a cleared environment and then adds the specified variables. This can strip `HOME`, locale, temp directory, certificate settings, or other needed variables; you must **determine the allowlist per runtime**, rather than copying blindly. `DEMO_MODE` is a dummy value, not a credential.

In Python/Node.js applications, spawn APIs can accept a dedicated environment mapping. This design avoids mutating the process-wide environment and avoids passing every parent variable to every child.

### 5.3. PowerShell Process/User/Machine Scopes

On Windows, distinguish between:

```powershell
# Read only a dummy variable in the scopes shown:
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'Process')
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'User')
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'Machine')
```

`Process` is the environment of the current process; `User`/`Machine` are persistent OS configuration stores. Writing secrets into `User` or `Machine` can make credentials persist long-term, get loaded by other processes in the future, or be read by administrative tools. Do not use persistent environments as a secret store.

### 5.4. `setx` Is Not a Secret Manager

`setx` writes persistent environment variables for future sessions; it does not remove the secret from command history, the command line, or already-created logs. Furthermore, passing a sensitive value as a command argument to `setx` can still expose it in the process command line/telemetry.

Do not write real passwords/tokens into `setx`, the Registry, `.bashrc`, `.zshrc`, `config.fish`, PowerShell profiles, or similar startup files for "automatic login."

### 5.5. Container Environments Can Also Be Inspected

Environment variables configured when creating a container can appear in metadata/config inspect output, orchestration APIs, or diagnostics depending on platform and permissions. Avoid placing long-lived secrets in image `ENV`, Dockerfiles, build arguments, or widely shared manifests. Use runtime-supported secrets integration/mounts or workload identity.

### 5.6. Environment Can Still Leak via Dumps or Diagnostics

The process environment can be captured in crash dumps, support bundles, memory snapshots, or debug logs. Restrict who can read dumps/artifacts; set appropriate retention and do not upload them to shared locations without reviewing for sensitive contents.

## 6. Shell History: Do Not Type Secrets Into Commands

Shell history is designed to remember commands. History filtering mechanisms are merely **convenience features**, not reliable security controls.

### 6.1. Bash History

Bash can save commands in `HISTFILE` when the shell exits or via append/configuration mechanisms. Options such as `HISTCONTROL=ignorespace`, `ignoredups`, and `HISTIGNORE` can change which commands are recorded, but:

- They do not protect against terminal recording, shell tracing, auditing, or program logs.
- Some commands may already be written/synced elsewhere before you clear history.
- Multiple shell sessions can append history at different times and cause discrepancies.
- A user might forget the leading space or the shell might not have that option enabled.

**Do not put a secret into a command and rely on a leading space to skip history.**

### 6.2. Zsh History

Zsh can use `HISTFILE`, `SAVEHIST`, `HISTSIZE`, and extended history with timestamps/durations depending on configuration. Disabling or deleting an entry in history does not retract logs in terminal emulators, sync services, backups, or process audits.

### 6.3. Fish History

Fish has its own history storage mechanism, typically in the user's configuration directory. Do not assume Bash's `HISTFILE` or `HISTCONTROL` variables control Fish. Fish history is also not a place to store secrets.

### 6.4. PowerShell and PSReadLine

PowerShell in many configurations uses **PSReadLine** to store interactive history. The history file may reside in the user's profile and persist across sessions. `Clear-History` does not necessarily clear the PSReadLine history file; these are two different layers.

Do not type:

```powershell
# ANTI-PATTERN: the real value may be saved in command history.
some-command -Token 'ACTUAL_SECRET'
```

If a command requires credentials, prefer a credential provider or the tool's built-in prompt/secret store.

### 6.5. CMD and Terminal Emulators

CMD has per-session interactive history (for example `doskey /history` when used), but terminal emulators, IDEs, remote consoles, or session-recording tools can store input/output in their own ways. You cannot deduce that because "CMD has no default history file," the secret is safe.

### 6.6. Clearing History After Accidental Entry Is Not Enough

If a secret has been entered at a prompt, assume it may have been copied. **Rotate/revoke the credential first**, then handle history/log storage locations per policy. Do not merely delete the history file and conclude the incident is resolved.

## 7. Shell Tracing, Verbose Mode, and Transcripts

Debug modes are useful for troubleshooting, but they can print **commands after expansion** or sensitive contents.

### 7.1. Bash/Zsh `set -x`

```bash
# Example without secrets: enabling tracing prints commands before execution.
set -x
printf 'diagnostic\n'
set +x
```

When a command references a sensitive variable, the trace can display the expanded value. Bash has `BASH_XTRACEFD` and `PS4` to control the trace destination/format, but redirecting the trace to another file **does not automatically make it safe**. Zsh has its own xtrace options/settings.

Do not run `bash -x`, `zsh -x`, or `set -x` in jobs handling secrets without a redaction and log-control plan.

### 7.2. PowerShell Tracing and Verbose Output

PowerShell provides `Set-PSDebug -Trace`, and many cmdlets/modules support `-Verbose`, `-Debug`, and `Start-Transcript`. These tools can record statements, parameters, output, and environment data. `Start-Transcript` is useful for auditing, but must follow policies on **secret redaction, storage location, ACLs, and retention**.

Do not enable full-session transcripts by default if users may enter passwords/tokens or handle sensitive data.

### 7.3. CI Shell Tracing

CI pipelines can enable tracing via runner configuration or shell options. For instance, some runners support `set -x` or debug-variable modes. When debugging:

- Disable tracing before handling secrets if the system allows it.
- Avoid echoing variables or printing interpolated command strings.
- Do not assume secret masking catches every variant/encoding/substring.
- Use protected logs, short retention, and access controls.
- Create a test job with a **dummy secret** to verify behavior before applying it.

### 7.4. Verbose Does Not Mean Redacted

A tool might mask the `Authorization` field in normal logs yet print the raw request in debug mode. Read the logging/redaction documentation for that exact tool/version; if unsure, test with **dummy values** and do not enable debugging on real credentials.

## 8. Logs, Telemetry, and Artifacts

Logs are routinely copied off the machine running the application: collection agents, log aggregators, SIEMs, dashboards, tickets, alert emails, object storage, and backups. Once a secret appears in an emitted log, **deleting the original cannot be treated as revoking all copies**.

### 8.1. Do Not Log the Entire Environment

Avoid:

```bash
# ANTI-PATTERN: can print the entire environment, including credentials.
env
printenv
```

```powershell
# ANTI-PATTERN: can display sensitive variables.
Get-ChildItem Env:
```

When diagnosing, check **a specific variable name** or report only present/absent without printing the value:

```bash
# Report only whether the variable is set, without printing its value.
if printenv DEMO_TOKEN >/dev/null 2>&1; then
    printf 'DEMO_TOKEN is present\n'
else
    printf 'DEMO_TOKEN is absent\n'
fi
```

```powershell
# Check only for existence in the Process scope.
$present = $null -ne [Environment]::GetEnvironmentVariable(
    'DEMO_TOKEN', 'Process'
)
Write-Output "DEMO_TOKEN present: $present"
```

Even variable names can reveal internal information in some organizations. Check policy before putting results into tickets/logs.

### 8.2. Structured Logging and Field Allowlists

Design event logs to record only necessary fields:

```json
{
  "event": "api_request_failed",
  "service": "demo-worker",
  "environment": "test",
  "request_id": "example-id",
  "status_code": 503,
  "credential_source": "workload_identity"
}
```

The example **contains no token, password, or Authorization header**. A structured field allowlist is generally safer than logging raw requests/responses and attempting regex redaction afterward.

### 8.3. Redaction Must Understand the Data

Regexes such as replacing any string matching `token=...` can miss:

- Authorization headers in different forms/letter casings.
- Nested JSON fields.
- URL user-info/query parameters.
- Base64/URL-encoded values.
- Secrets split across multiple lines or truncated.
- Values containing quotes/escapes/Unicode.

Redaction should be performed **before logs are written/distributed**, based on schema and data type. Use tests with dummy secrets to verify the log formatter. Do not treat a single regex or CI masking feature as an absolute guarantee.

### 8.4. Sanitize User-Supplied Data

Input can contain CR/LF, ANSI escapes, or control characters that forge log lines, cause log injection, or break parsers. Before writing input to logs, sanitize/encode it into the proper format, enforce length limits, and strip/escape control characters per policy.

### 8.5. Logs, Artifacts, and Crash Dumps Carry the Same Sensitivity Level

Files such as:

- Test reports, coverage, build artifacts.
- Core dumps, memory dumps, crash reports.
- Support bundles, diagnostic archives.
- Shell transcripts, terminal recordings.
- Package caches, temporary build directories.

can contain environment variables, arguments, source snippets, file paths, credentials, or user data. Classify them and restrict ACLs, retention, and sharing similarly to logs.

### 8.6. Avoid Logging Secrets via Exceptions

Do not construct errors like:

```text
Authentication failed for URL https://user:password@host/...
```

or:

```text
Request failed; headers={Authorization: Bearer ...}
```

Instead use a safe message such as:

```text
Authentication failed for configured credential source; request_id=example-id
```

Preserve enough information for diagnosis (service, error category, request ID) without recording credentials or URLs containing secrets.

## 9. stdin, Pipes, and File Descriptors: Reducing argv Exposure Still Requires Control

Passing a secret via stdin/pipe can keep it out of the command line, but **does not make the data invisible**. The receiving process still reads the content; debugging/logging in the receiver may record it.

### 9.1. stdin Is Not a Command Argument

```bash
# Illustration using dummy data, not real credentials.
printf '%s\n' 'dummy-input' | some-command-that-reads-stdin
```

The value travels via **pipe/stdin** rather than `argv`. This reduces one class of leakage through process command lines, but you still need to check:

- Does the receiving program echo or log stdin?
- Does a wrapper capture and print input on failure?
- Does the pipe pass through another process or a CI log collector?
- Does a child process forward the data?
- Is the buffer saved to a temporary file or dump?

### 9.2. Do Not Embed Literal Secrets in Here-Documents

```bash
# ANTI-PATTERN: a literal secret in a script still resides in source/history.
some-command <<'END_SECRET'
ACTUAL_SECRET_VALUE
END_SECRET
```

Here-documents can be useful for non-sensitive input, but placing a literal credential inside one only moves the exposure from argv to **script text, terminal input, or source files**. Do not put a secret into a heredoc merely to hide it from the process list.

### 9.3. Dedicated File Descriptors

Some tools support receiving data over an open file descriptor or handle. This design can reduce writing secrets to argv and the filesystem, but requires:

- Restricting which processes inherit the descriptor/handle.
- Closing the descriptor in processes that do not need it.
- Not keeping the descriptor open longer than necessary.
- Verifying that the tool actually reads from that descriptor and does not log the value.
- Controlling access rights and the lifecycle of the IPC/pipe.

Do not assume every tool has `--password-fd`, `--token-fd`, or a similar option. Only use mechanisms supported by **official documentation**.

### 9.4. PowerShell Pipelines and Object Streams

PowerShell pipelines typically pass objects between cmdlets; when an object contains a secret, a downstream cmdlet might serialize, format, or log its properties. Avoid:

```powershell
# ANTI-PATTERN: can put secrets into formatted output/logs.
$credential | Format-List *
```

Select only non-sensitive properties, and do not pass an entire credential object to `ConvertTo-Json`/`Out-String` for debugging.

### 9.5. stdin Can Also Be Consumed by the Wrong Process

If a script both reads stdin and invokes a child process, the child may consume the remaining data. If that data is a secret, this can break the protocol or send the secret to **the wrong program**. Clearly define the reader, framing, length limits, and which process is permitted to receive input.

## 10. Temporary Files and Credential Configuration Files

Some tools only support credentials via a file. When using a file is unavoidable, protect **file creation, access permissions, reading, cleanup, and backups**.

### 10.1. Do Not Use Predictable Temporary Filenames

Avoid:

```bash
# ANTI-PATTERN: a fixed name can be pre-created or misread/overwritten.
secret_file=/tmp/my-secret.txt
```

Fixed names in shared directories can enable race conditions, symlink attacks, or accidental overwrites of other data. Use a secure temporary-file API/utility, create it in a controlled directory, and do not rely on appending a PID to a filename as sufficient security.

### 10.2. Permissions and ACLs

On Unix-like systems, `umask 077` can restrict default permissions for newly created files/directories within the process:

```bash
# Apply only within a test shell/process.
umask 077
```

If a tool creates a credential file, verify **actual mode, owner, group, parent directory permissions, and ACLs**. `chmod 600` can be a helpful step on a file you own, but it is not a complete solution: root, the same user, backups, filesystem snapshots, or privileged processes can still access it.

On Windows, use ACLs scoped to the identity/service account, avoid granting `Everyone`/broad groups, and inspect inheritance from the parent directory.

### 10.3. Cleanup Does Not Mean Secure Erase

Deleting a temporary file after use reduces its lifetime, but does not guarantee the data disappears from SSDs, journaling filesystems, snapshots, backups, or storage replication. Use encryption-at-rest, appropriate retention, and secret lifecycles; do not promote `shred`/overwriting as a guarantee across all storage media.

### 10.4. If a Credential File Must Be Used

Minimum checklist:

1. The file is generated from a trusted secret store or provider, with no literals in the repository.
2. The path resides in a dedicated directory with restricted permissions.
3. The file is created using a safe API, avoiding races/symlinks.
4. File permissions/ACLs are correct before writing data.
5. The tool is configured to read the exact file and does not echo its contents.
6. The file is excluded from artifacts, out-of-policy backups, or diagnostic bundles.
7. Clean up upon completion; if the credential risks exposure, **rotate** it rather than merely deleting the file.

## 11. Secret Managers, Credential Helpers, and Workload Identity

The preferred solution is **not storing long-lived secrets in shell profiles or source code at all**. Use the platform-supported credential/identity management service.

### 11.1. Secret Managers

A secret manager typically provides:

- Encrypted storage and access control.
- Auditing of who/which application read the secret.
- Versioning, rotation, and expiration.
- Policies scoped by project/environment/service identity.
- Runtime/SDK integration to fetch secrets when needed.

Applications still need to avoid printing secrets after retrieval. A secret manager cannot stop a program authorized to read a secret from deliberately logging it.

### 11.2. OS Credential Store/Keychain

Windows Credential Manager, macOS Keychain, and equivalent credential stores can hold credentials under user/OS control. Prefer official APIs/CLIs for retrieval instead of manually writing passwords into profiles. Understand user context, unlock/session behavior, access ACLs, and backup policies.

### 11.3. Credential Helpers

Some tools like Git provide credential helpers to integrate with stores/managers. Helpers can reduce typing passwords per command, but you must verify the **helper executable, config precedence, scope, and storage location**. Do not use helpers of unknown origin or helpers that write plaintext credentials to shared files.

### 11.4. Workload Identity and Short-Lived Credentials

In CI/cloud, workload identity or short-lived tokens can eliminate storing long-lived access keys. Grant permissions by service/job identity, and limit audience/scope, lifetime, and target resources. A short-lived token is still a **secret while valid**: do not log it, put it in argv, or pass it to unnecessary children.

### 11.5. CI Secret Integration

CI providers can supply secrets as masked variables, protected variables, mounted files, or identity federation. Prefer official mechanisms and:

- Grant secrets only to authorized jobs/branches/environments.
- Restrict untrusted forks/PRs from accessing secrets.
- Avoid printing values, even for debugging.
- Do not store secrets in caches/artifacts.
- Use short-lived environment/file scopes and clean up after the job.
- Do not rely on masking as the sole layer of defense.

### 11.6. Secret Rotation

When exposure is suspected:

1. Revoke the old token/key or reduce permissions immediately per incident policy.
2. Create a new credential through a trusted source.
3. Update consumers and verify functionality.
4. Verify the old credential is no longer accepted.
5. Review logs/artifacts/history and copies according to retention procedures.
6. Investigate the leak path and fix the transport mechanism to prevent recurrence.




## 12. Entering Secrets Interactively Without Putting Them in Command History

When no credential provider is available, a program can ask the user to enter a secret through a hidden-character prompt. This reduces the risk of the secret appearing in command text/history, but **does not eliminate all observation channels**.

### 12.1. Bash

```bash
# Example reads input only; do not print or export the value.
IFS= read -r -s -p 'Enter demo secret: ' demo_secret
printf '\n'
```

`read -s` does not echo typed characters to the terminal. The value still lives in **shell memory** and can leak if the script traces/prints the variable, core dumps, or a process with appropriate privileges inspects memory. Do not pass this variable to logs, argv, or export it to unnecessary children.

### 12.2. Zsh

Zsh supports `read -s` for non-echoed input in appropriate versions:

```zsh
# Example reads input only; do not print or export the value.
read -rs 'demo_secret?Enter demo secret: '
print
```

`read` prompt syntax in Zsh differs from Bash. Do not assume copying Bash `read -p` directly to Zsh always has the same semantics.

### 12.3. Fish

Fish has `read --silent` to disable echo:

```fish
# Example reads input only; do not print or export the value.
read --silent --prompt-str 'Enter demo secret: ' demo_secret
echo
```

Check `help read` for your actual Fish version; prompt options and usage may differ in older versions. The `demo_secret` variable still exists in Fish scope and should not be printed or added to history.

### 12.4. PowerShell

PowerShell has a prompt cmdlet:

```powershell
# Returns a SecureString; do not print its contents.
$secureValue = Read-Host 'Enter demo secret' -AsSecureString
```

`SecureString` is not a magic bullet across all runtimes/platforms. When converting it to plaintext to invoke a native tool, its benefit can be lost; avoid manual conversion if the consumer API supports a secure credential/secret provider. Follow guidance from the application and operating system.

### 12.5. Not Every Prompt Is Safe

Before typing:

- Verify the exact executable, publisher, and endpoint.
- Check that the prompt belongs to a trusted application, not a spoofed script.
- Check whether the terminal/session is being recorded, screen-shared, or transcribed.
- Do not paste secrets via the clipboard if the clipboard manager/sync has not been evaluated.
- Remove the variable from scope after use when no longer needed, while still treating memory/process dumps as a separate risk.

If a tool supports **OS credential stores or browser/device authorization**, prefer that over manually reading passwords in the shell.

## 13. Shell Variables, Process Memory, and Lifetime

Storing a secret in a shell variable avoids some forms of command-line leakage, but the value still sits in **the shell process's memory**. A script can accidentally:

- `printf`/`echo` the variable.
- Enable xtrace after setting the variable.
- Pass the variable through the environment to all children.
- Save it in command substitution output.
- Include it in exceptions or debug messages.
- Produce a core dump or memory snapshot containing the value.

### 13.1. Unset Reduces Retention Time, Does Not Revoke the Secret

```bash
# Removes only the dummy variable from the current shell.
unset demo_secret
```

```fish
# Fish: erase variable in the appropriate scope.
set -e demo_secret
```

```powershell
# Remove variable in the current PowerShell process.
Remove-Item Env:DEMO_SECRET -ErrorAction SilentlyContinue
```

`unset`/`set -e`/`Remove-Item Env:` does not delete copies already received by children, written logs, created files, or credentials still accepted by the server. **Revoking/rotating at the secret-issuing system** is what invalidates the old credential.

### 13.2. Do Not Share the Environment More Broadly Than Necessary

If a shell already holds multiple credentials, a command spawning a child may pass all exported variables by default. Use a separate environment mapping/allowlist for the child and avoid passing all parent variables to every child.

### 13.3. Same-User Access and Elevated Privileges

On many OSes, principals running as the same user or with admin/root rights can observe processes, files, memory, or diagnostics to varying degrees. ACLs and isolation reduce the surface area but do not replace trusting the identity running the code. Do not run untrusted plugins/scripts under the same identity holding high-privilege secrets.

### 13.4. Core Dumps and Crash Reporting

Crash dumps can contain memory contents, including tokens, decrypted configs, and buffers. Configure core dump/diagnostic collection per policy; restrict who can download/view them, enforce encryption, and control retention. Do not upload dumps to public support services without inspecting for sensitive data.

## 14. Quoting, Injection, and Secrets in Shell Commands

Proper quoting ensures a command is parsed as intended; it **does not hide a secret**. Conversely, when concatenating untrusted data into a command string, quoting errors can become command injection.

### 14.1. Distinguish Data From Syntax

```bash
# Non-sensitive data example:
file_name='report final.txt'
printf 'File: %s\n' "$file_name"
```

Quotes keep the filename as a single argument. If you replace `file_name` with a real token, quotes do not prevent the program from receiving the token and do not prevent logs/argv inspection from seeing it.

### 14.2. Do Not Use `eval` on Data

```bash
# ANTI-PATTERN: never eval data received from users/network.
eval "$untrusted_text"
```

`eval` turns a string into shell code under the privileges of the current process. If the data contains metacharacters, command substitution, or redirection, it can execute unintended commands. Secrets in variables can also be exposed via tracing or the generated command.

Prefer **array/list arguments**, shell-free APIs, or schema-validated data formats. When invoking a remote shell is unavoidable, handle each layer of quoting and validate input against an allowlist.

### 14.3. PowerShell String Interpolation

PowerShell double-quoted strings can expand `$variable`; single-quoted strings stay literal. However, when invoking native executables, version-dependent rules govern how arguments are passed to the command line. Do not build a native command string by concatenating strings containing secrets or user input.

### 14.4. Bash Command Substitution and xtrace

```bash
# Example producing dummy output only:
demo_value=$(printf 'placeholder')
```

Command substitution stores output in a variable. If `set -x` is enabled or the script prints variables for debugging, the value can appear in logs. Do not use `set -x` around code that retrieves secrets.

### 14.5. SQL, URLs, and Shell Are Three Different Layers

Shell quoting does not replace parameterized queries in SQL; URL encoding does not replace authentication/authorization; shell escaping does not make data safe in JSON/logs. Each parser has **its own context and rules**. Use the consumer's parameter-binding/API mechanisms instead of string concatenation.

## 15. CI/CD: Secret Masking Is Not an Absolute Guarantee

A CI runner can mask certain secret values in logs, but masking usually relies on known values/formats. It may fail to recognize:

- Encoded, split, truncated, or transformed values.
- Secrets appearing inside JSON/XML/URLs or stack traces.
- Data written by a subprocess that bypasses the log filter.
- Secrets in artifacts, caches, test reports, or core dumps.
- Dynamically generated values not yet registered for masking.

### 15.1. Scope Secrets by Job/Environment

Prefer scoping secrets strictly by repository/project, environment, branch/protected context, and service identity. Jobs from untrusted forks or PRs should not receive production secrets.

### 15.2. Do Not Echo Variables to Confirm Presence

Avoid:

```bash
# ANTI-PATTERN:
echo "$DEMO_TOKEN"
```

If you need to verify integration, only confirm **whether it has been provisioned** or call a health/check endpoint that does not return the secret. Do not print token prefixes/suffixes if policy forbids it; partial tokens can still help identify or weaken credentials.

### 15.3. Do Not Save Secrets Into Artifacts/Caches

Check directories commonly uploaded automatically:

- `.env`, rendered configs, credential files.
- Build outputs, package metadata, test reports.
- Debug logs, screenshots, terminal recordings.
- Workspace caches, dependency caches, Docker build contexts.

Exclude sensitive files from artifacts/caches using official mechanisms and test with a **dummy marker**. Do not rely on `.gitignore` as the sole protection; it does not stop CI from uploading files.

### 15.4. Masking Does Not Replace Rotation

If a token has been printed, treat it as **exposed** even if the log UI displays `***`. Masking only alters how certain records are rendered; it does not prove the value was never sent to the log backend or a third party. Rotate/revoke the credential per incident procedure.

## 16. Containers, Docker, and Kubernetes

Containers encapsulate process/filesystem/network namespaces, but **do not automatically make environment secrets safe**.

### 16.1. Dockerfile `ENV` and Build Arguments

Do not hardcode secrets in:

```dockerfile
# ANTI-PATTERN:
ENV API_TOKEN=ACTUAL_SECRET
ARG BUILD_PASSWORD=ACTUAL_SECRET
```

Image/layer metadata, build logs, caches, and registries can retain the data. Docker build secrets/SSH mounts or credential providers are designed to supply temporary data to build steps; use official mechanisms and verify the secret is not copied into layers/outputs.

### 16.2. Container Environments Can Be Inspected

Environment variables configured at container creation can appear in metadata/config inspect output, orchestration APIs, or diagnostics depending on platform and permissions. Avoid putting long-lived secrets into image `ENV`, Dockerfiles, build arguments, or widely shared manifests. Use runtime-supported secrets integration/mounts or workload identity.

### 16.3. Kubernetes Secrets and RBAC

A Kubernetes Secret is a resource that can be mounted or exposed to containers according to configuration. You should:

- Restrict RBAC for who can `get`, `list`, and `watch` secrets.
- Enable encryption at rest appropriate to the cluster and manage keys.
- Mount secrets only into containers that need them.
- Avoid placing values in Pod specs, annotations, labels, command args, or logs.
- Check volume mount permissions and service accounts.
- Use external secret managers/workload identity when appropriate.

Base64 encoding in a manifest is not encryption.

### 16.4. Passing Secrets to Children Inside Containers

A process inside a container can spawn children and pass its environment. Children can continue inheriting unnecessary secrets. Limit the process tree, run as a non-root user, and pass minimal variables to each child.
## 17. When a Secret Has Been Exposed: Credential Lifecycle Response

If a token/password appears in history, a command line, logs, screenshots, artifacts, or tickets, treat it as **potentially compromised**. That the value appears masked in a UI or the source file has been deleted is insufficient proof that no one accessed it.

### 17.1. Initial Response

1. **Identify the credential type, owner, and permissions.** Do not copy the secret value into a ticket to ask for support.
2. **Revoke or rotate** the credential following the issuing system's procedure. If ongoing unauthorized access is possible, prioritize blocking/reducing permissions quickly.
3. Generate a new credential from a trusted source, grant minimal scope, and update consumers.
4. Verify the old credential no longer works and legitimate applications have switched to the new one.
5. Preserve appropriate evidence without duplicating the secret; restrict who handles the incident.
6. Investigate the leak path and fix the root cause (argv, env, history, tracing, logs, artifacts, or files).

### 17.2. Handling History and Logs

- Identify **all copies** that may exist: history files, transcripts, terminal recordings, CI logs, log aggregators, backups, tickets, emails, caches, artifacts, and support bundles.
- Restrict access/retention or request deletion per organizational procedures and legal requirements.
- Do not alter/delete audit records in a way that destroys evidence or violates policy.
- If a log backend has ingested the data, work with the log system owner to handle indexes, replicas, archives, and retention.
- Do not ask others to resend the secret to verify a record; use request IDs/timestamps and dummy markers when testing pipelines.

### 17.3. Auditing Credential Usage

If the system supports auditing, review:

- When the credential was read/authenticated/used.
- Identity, source IP, client/service, resources, and scopes accessed.
- Whether permissions changed, new keys/tokens were created, or anomalous behavior occurred.
- Which environments still accept the old credential.

Do not assume every credential provider has complete audit logs. If logs are absent, document the visibility gap and tighten controls for the next issuance.

### 17.4. Secrets Committed to a Git Repository

If a credential was committed:

1. **Rotate/revoke first**; rewriting Git history does not invalidate the old credential.
2. Remove the secret from current files and replace it with a secret-injection mechanism.
3. Following repository procedures, handle commits/history, tags, forks, clones, caches, and CI artifacts.
4. Notify maintainers/consumers who need to re-clone or update.
5. Add appropriate secret scanning/pre-commit/CI checks, without treating scanners as a substitute for credential management.

Do not force-push or rewrite history in a shared repository without approval and a coordinated plan.

## 18. Diagnostic Table: Where Might the Secret Be?

| Symptom | Possible exposure surface | Action |
| --- | --- | --- |
| Token visible in `ps`/Task Manager | argv/process command line | Rotate, switch to supported credential provider/stdin/FD |
| Secret visible in `.bash_history`/Zsh/Fish history | Shell history | Rotate, handle all history copies per policy |
| PowerShell command saved token | PSReadLine history | Rotate, handle history/transcripts and logs |
| Secret appears in CI console | Command echo, xtrace, missed by masking | Revoke, restrict log access, fix tracing/step |
| Secret only appears during debug | xtrace, verbose, transcript, debug HTTP | Disable debug before secret flow, test with dummy values |
| Child process receives extra credentials | Environment inheritance | Use child env allowlist or separate identity |
| Docker image contains credential | Dockerfile `ENV`/`ARG`, layers/cache | Rotate, rebuild image, handle registry/cache |
| Container inspect shows token | Runtime env/metadata | Rotate, use secret mount/provider, restrict inspect RBAC |
| Request log has URL user-info | URL containing password | Rotate, switch to proper credential provider/header |
| Crash dump contains secret | Process memory/core dump | Restrict artifact access/retention, rotate credential |
| Temp file contains credential | Temp file/ACL/backup | Rotate if exposed, handle replicas, fix secure file lifecycle |
| Secret in screenshot/chat/ticket | Clipboard/screen/log copy | Rotate, restrict sharing, handle copies per policy |
| Secret exposed in Git | Commit/history/forks/clones | Rotate first, then clean up repository history and clones |
| `set -x` prints expanded value | Shell tracing | Stop trace, rotate if exposed, fix logging |
| `Start-Transcript` records credential | PowerShell transcript | Rotate, protect/handle transcript and retention |
| Mask shows `***` yet secret was used | CI masking is presentation-only | Still treat as potentially exposed, check backend and rotate if needed |

### 18.1. Script Review Checklist

Before deploying a script to CI or production, verify:

- [ ] No literal passwords/tokens/private keys in source, arguments, or URLs.
- [ ] Does not echo the entire environment or credential objects.
- [ ] Does not enable `set -x`, `bash -x`, or PowerShell tracing/transcripts around secret flows without controls.
- [ ] Grants credentials only to needed processes/jobs; child env uses an allowlist.
- [ ] Does not use `eval`/shell command strings on untrusted data.
- [ ] Any unavoidable credential file has clear ACLs/permissions, lifecycle, and cleanup.
- [ ] Logs/artifacts/caches contain no secrets; redaction is tested with a dummy marker.
- [ ] Secrets have an owner, scope, expiration/rotation, and revocation procedure.
- [ ] Debug/error messages use request IDs/categories and do not print headers or connection strings.
- [ ] CI forks/PRs and untrusted users do not receive production secrets.

### 18.2. Log Pipeline Review Checklist

1. Enumerate log sources: shells, tools, child processes, CI runners, container runtimes, applications, reverse proxies, and crash collectors.
2. Identify **redaction points prior to writing**.
3. Check sensitive fields by schema, not solely by generic regexes.
4. Test using dummy markers and multiple encoding/escaping variants.
5. Check artifacts, archives, replicas, and retention.
6. Restrict RBAC/ACLs and audit log access.
7. Have a procedure to delete/suppress sensitive records per policy.

### 18.3. Do Not Print the Value Just to Check Redaction

Use a **dummy secret marker** only in test environments. Verify output contains no marker across all sinks. In production, use metadata and request IDs for correlation; never emit new logs containing a secret just to prove old logs contained one.

## 19. Practice Exercises With Solutions

Examples use placeholder names/values. Do not enter real credentials and do not run anti-pattern commands. The goal is to identify exposure surfaces and choose appropriate designs.

### Exercise 1 — Is a Secret in an Argument Hidden by Quotes?

**Prompt:** A command takes `--token "$DEMO_TOKEN"`. Do double quotes prevent same-machine users from reading the token via the process command line?

**Answer:** No. Quotes tell the shell to pass the value as one argument, but the executable still receives the token in **argv**. Depending on OS/permissions, process inspection/auditing can read it. Use a credential provider or an officially supported stdin/FD method.

### Exercise 2 — Why Should You Not Type Passwords Directly?

**Answer:** The command line can be saved in shell history, terminal recordings, CI logs, process launch records, or telemetry. Use a prompt/credential helper/secret manager; if already entered, treat the credential as potentially compromised and rotate per policy.

### Exercise 3 — Are Environment Variables Absolutely Safer Than argv?

**Answer:** Not absolutely. Environment variables avoid some command-line exposure cases, but are commonly inherited by child processes and can appear in diagnostics, dumps, inspect APIs, or logs. They suit narrowly scoped configuration, not replacing a secret manager.

### Exercise 4 — Do Child Processes Receive Exported Secrets?

**Answer:** Possibly. Exported variables are normally included in the environment passed when spawning a child; the child can pass them on to its own children. Provide only needed variables and use a dedicated child environment mapping/allowlist.

### Exercise 5 — Does `unset` Revoke an API Token?

**Answer:** No. `unset` only removes the variable from the current shell. The token may already have been copied to children, files, logs, or history, or remain valid at the service. You must **revoke/rotate at the credential issuer**.

### Exercise 6 — Does `HISTCONTROL=ignorespace` Protect Passwords?

**Answer:** No. It is only an option affecting certain commands in Bash history depending on config/session; it does not prevent process listing, tracing, transcripts, CI logs, terminal recording, or other copies. Do not type secrets on the command line.

### Exercise 7 — Does PowerShell `Clear-History` Delete the PSReadLine File?

**Answer:** Not necessarily. `Clear-History` and PSReadLine persistent history are two separate mechanisms; transcripts/terminal recordings are yet another surface. If a secret was entered, rotate first and then handle copies per policy.

### Exercise 8 — Why Is `set -x` Dangerous?

**Answer:** Xtrace can print commands after the shell expands variables. A line using `$DEMO_TOKEN` can cause the value to appear in logs. Do not enable tracing around secret flows; use dummy values to test logging.

### Exercise 9 — Should `env`/`printenv` Be Used in CI Debugging?

**Answer:** Do not print the entire environment because it may include credentials, proxy URLs, internal paths, and metadata. Only check a specific variable name or its presence without printing its value.

### Exercise 10 — What Are the Risks of Secrets in URL Queries?

**Answer:** URLs can appear in browser history, proxy/server logs, referrers, telemetry, exceptions, and command lines. Do not place passwords/tokens in URL user-info/query parameters when a safer credential provider or header mechanism exists.

### Exercise 11 — Is Piping via stdin Automatically Safe?

**Answer:** It can avoid argv exposure, but the receiver and intermediate processes can still read the data; debug logs or transcripts may capture it. Verify the tool supports stdin, does not echo/log input, and does not misroute it to another child.

### Exercise 12 — Is `chmod 600` on a Temporary File Enough?

**Answer:** No. You must check owner, parent directory, ACLs, symlinks/races, backups/snapshots, same-user/root access, and cleanup. `chmod 600` is useful but not an absolute guarantee; prefer a secret store or safe file APIs.

### Exercise 13 — CI Masking Shows `***`, So Is the Token Safe?

**Answer:** You cannot conclude that. Masking can miss encodings, substrings, structured fields, subprocess output, artifacts, or log backends. If the token was printed, treat it as potentially exposed and rotate per incident policy.

### Exercise 14 — Why Keep Secrets Out of Dockerfile `ARG`?

**Answer:** Build args/layers/logs/caches/metadata can retain the value depending on build method and tooling. Use supported build secret mounts/credential integrations, ensuring the secret is never copied into the image or output.

### Exercise 15 — Is Base64 in Kubernetes Secrets Encryption?

**Answer:** No. Base64 is encoding. You need RBAC, encryption at rest, key management, mounting only into the right containers, appropriate service accounts, and external secret managers/workload identity when appropriate.

### Exercise 16 — Is PowerShell `SecureString` Always Safe?

**Answer:** No. Behavior depends on platform/runtime; when converted to plaintext to invoke native tools, benefits can be lost. Prefer APIs/credential providers that support secrets directly and do not serialize/print values.

### Exercise 17 — If a Token Was Committed to Git, Is Deleting the Commit Enough?

**Answer:** No. Clones, forks, tags, CI artifacts, caches, and backups can retain old copies. **Rotate/revoke the token first**, then handle repository history and copies per repository procedures.

### Exercise 18 — What Should an Error Log Record Instead of an Authorization Header?

**Answer:** Record the request ID, service, error category/status code, timestamp, and non-sensitive credential source/identity. Do not log headers, passwords, tokens, raw URLs containing secrets, or full requests.

### Exercise 19 — A Script Needs to Pass a Credential to Exactly One Child

**Answer:** Prefer spawn APIs with an explicit environment mapping or a dedicated credential channel for that child; do not export the variable into the long-lived shell if unnecessary. Pass only the exact secret that child needs, close FDs/handles after use, and ensure the child does not log/forward it.

### Exercise 20 — Responding When a Secret Appears in Production CI Logs

**Suggested solution:**

1. Identify the credential type and owner without copying the value into the incident ticket.
2. Revoke/rotate immediately based on privilege level and the issuing system's procedure.
3. Update consumers with the new credential; verify the old credential is rejected.
4. Restrict CI log/artifact access and work with owners to clean up indexes/replicas/archives/retention.
5. Review audit usage from the time the credential could have been exposed.
6. Find the root cause: command args, `set -x`, env dump, transcript, subprocess, or masking gap.
7. Replace with secret integration/workload identity or a tool-supported channel.
8. Add a regression test using a dummy marker to ensure the log formatter does not print secrets.
9. Do not enable tracing in production to reproduce; use a test environment with dummy data.
10. Document scope, timeline, revocation actions, and recurrence-prevention controls per incident policy.

**Completion criteria:** the old credential is no longer valid, consumers use the new credential, logs/artifacts are handled per policy, and the leak source has been fixed.

## 20. Takeaways

- **Quoting does not protect secrets.** It controls parsing/arguments; if a secret is passed in argv, the tool still receives it and process inspection/logs can observe it.
- **Do not type passwords/tokens directly on the command line.** Shell history, terminal recordings, CI echo, audits, and telemetry can store the command line.
- **The environment is not a secret vault.** Child processes can inherit it; diagnostics, crash dumps, container inspect, or logs can expose it.
- **stdin/pipes/FDs reduce some argv exposure but are not automatically safe.** Receivers, intermediate processes, tracing, and memory can still see the data.
- **Credential files require ACLs/permissions, a secure directory, lifecycle management, and cleanup.** `chmod 600` or deleting the file does not guarantee erasing all copies.
- **Bash/Zsh/Fish/PowerShell have different history and tracing mechanisms.** `HIST*`, PSReadLine, `set -x`, `Set-PSDebug`, and transcripts all require control.
- **Do not dump entire environments, arguments, headers, or credential objects into logs.** Use field allowlists and redact before writing.
- **CI secret masking is not a guarantee.** Do not echo secrets, do not put them into artifacts/caches, and do not grant them to untrusted jobs.
- **Docker/Kubernetes require secret integration, RBAC, and encryption at rest.** Base64 is not encryption; environment metadata can be inspected.
- **Prefer secret managers, OS credential stores, credential helpers, and workload identity.** Limit scope, lifetime, audience, and permissions.
- **If a secret is exposed, rotate/revoke first.** Deleting history/logs/files does not revoke the credential; copies and audit usage must be checked.
- **Design scripts with least privilege and data minimization.** Pass secrets only to the exact process that needs them, for the shortest possible duration.

## References

The following official sources help verify behavior by platform and version:

- [GNU Bash Manual — Bash History Facilities](https://www.gnu.org/software/bash/manual/html_node/Bash-History-Facilities.html): history variables, history file, and options.
- [GNU Bash Manual — The Set Builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html): `-x`/xtrace and shell options.
- [Zsh Manual — Options](https://zsh.sourceforge.io/Doc/Release/Options.html): history, xtrace, and shell options.
- [Fish Documentation — Interactive use](https://fishshell.com/docs/current/interactive.html): Fish history and interactive shell behavior.
- [Microsoft Learn — PSReadLine](https://learn.microsoft.com/en-us/powershell/module/psreadline/): PowerShell history and interactive configuration.
- [Microsoft Learn — Read-Host](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/read-host): reading input and `SecureString`.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lifecycle, rotation, least privilege, and secret storage.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data not to log, sanitization, and log controls.
- [Docker Build secrets](https://docs.docker.com/build/building/secrets/): providing temporary secrets to builds.
- [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): usage, access permissions, and protecting Secret resources.
- [Git Credential Storage](https://git-scm.com/docs/gitcredentials): credential helpers and how Git manages credentials.

**Conclusion:** Protect secrets by controlling **where they are entered, which channels they travel through, which processes receive them, who can observe them, and how long copies persist**. Avoid argv/history/logs, limit environment inheritance, use dedicated credential providers, and maintain a rotate/revoke procedure. When unsure whether a tool masks or redacts data, test with dummy values before introducing real credentials into the workflow.

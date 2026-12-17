# Reviewing Secrets, Privileges, and Configuration Sources

A backup script may produce the right output in a terminal and still fail review: it turns on `set -x`, exposing tokens in logs; resolves executable names from a `PATH` controlled by an untrusted workspace directory; `source`s a `.env` file edited by a pull-request author; and finishes by calling `sudo -E` to execute everything as root. Successful backup output **does not prove secrets, privileges, and configuration are handled safely**.

This **Script Review** lesson belongs to the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: applying knowledge of shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, process management, PATH, and Bash–PowerShell differences to conduct an evidence-based review. The goal is not to label every script using the environment as dangerous, nor to ban all privileged operations. The goal is **knowing which boundaries secrets can cross, which privileges are genuinely required, and which configuration data may influence sensitive decisions**.

This document teaches how to build a trust model, read code, detect flaws, classify severity, propose minimal fixes, verify regressions, and report residual risks. Unsafe code examples are labeled **DO NOT RUN**; there are no real credentials, account manipulations, or production service edits.

> **Practice rule:** inspect only data and scripts within your authorized review scope. Never dump full `env`, shell history, process arguments, CI logs, or secret stores into documents. If you suspect a real credential was exposed, follow your organization's approved incident/revocation/rotation workflow; never reuse a credential to "test whether it works". All credential-shaped values in this lesson are dummy fixtures.

## 1. Three mandatory questions before approving a script

A reviewer must answer simultaneously:

1. **Secrets:** through which channels do secrets enter the script, and could they appear in argv, environment, stdout/stderr, logs, temporary files, artifacts, child processes, or crash dumps?
2. **Privileges:** under which account/token does the process run, does it hold root/admin rights, on which line are privileges elevated, for how long, and which children inherit them?
3. **Configuration sources:** which files, environment variables, command-line args, profiles, CI variables, or remote secret providers determine execution paths; who can modify each source, and is that source authorized to enable sensitive modes?

These three axes are not independent. **An environment variable set by an untrusted source can swap the executable run with elevated privileges; a privileged process can inherit secrets down to an attacker-controlled child.**

### 1.1. Review is not syntax checking alone

`bash -n` partially validates Bash syntax; a script can still contain `eval "$input"` or `set -x` before an API call. Likewise, the PowerShell parser or PSScriptAnalyzer catches certain patterns without proving config sources are trusted or CI accounts are least-privileged.

### 1.2. Outcomes must be stated clearly

A strong review ends with **concrete evidence**, such as: "variable `DEPLOY_TOKEN` is supplied to the PR build step and the helper receives the entire environment despite not needing the token", rather than a vague "script is insecure".

## 2. Establish trust boundaries before reading line by line

```mermaid
flowchart TD
    A["Repo / PR / user input / .env"] -->|"may be untrusted"| B["Parser and configuration contract"]
    C["CI runner / scheduler"] -->|"provides user, PATH, environment"| B
    D["Secret manager"] -->|"authorized access"| E["Process needing secret"]
    B --> F["Command selection / path resolution"]
    F --> G["Child process / native tool"]
    E --> G
    G --> H["stdout, stderr, logs, artifacts, network"]
    I["sudo / UAC / service account"] -->|"changes privilege"| G
```

A **trust boundary** is where data or privilege crosses from one trust domain into another, such as:

- A user enters `OUTPUT_DIR` and a privileged script writes to that path.
- A pull request edits a YAML config read by CI inside a job holding deploy secrets.
- A non-interactive shell loads `BASH_ENV` from an untrusted workspace.
- `sudo` runs an executable under another user.
- `ssh` turns a local command string into commands parsed by a remote shell.
- A build step resolves a tool through a `PATH` headed by a repo directory.

During review, mark **origin**, **forwarding edges**, **parsers**, **privileges at execution time**, and **sinks**.

## 3. Classifying inputs by level of control

| Source | Who can influence it | Risks to evaluate |
| --- | --- | --- |
| Literal in reviewed script | Anyone authorized to edit source/release. | Hardcoded tokens, stale logic, missed reviews. |
| CLI arguments | Caller or user. | String concatenation, option injection, path traversal. |
| Process environment | Parent, CI, scheduler, launcher. | Secret inheritance, PATH/BASH_ENV/PSModulePath injection. |
| `.env`/config beside repo | Anyone who can edit the file or branch. | Not automatically trusted; `source` executes code. |
| System config / root-owned file | Administrators and equivalent actors. | Writable parent dirs, symlinks, races, stale config. |
| Secret manager | Principals permitted by policy. | Overly broad access, audit/rotation gaps, log leaks. |
| Network response / API | Remote service and transport/policy. | Authenticity, schema, data fed into parsers. |
| SSH remote environment | SSH server/account policy. | Does not inherit all local env; remote shell differs. |
| CI pull request | Potentially untrusted contributors. | PR code executing inside privileged/secret-bearing jobs. |

Trust **does not depend on filename alone**. `/etc/app.conf` can still be tampered with if its parent directory is writable; a config in a repo may be reviewed and commit-pinned yet still should not self-authorize access to deploy secrets.

## 4. Mapping sensitive data flows

A simple review table:

| Data item | Source | Used by | Potential exposure points | Rule |
| --- | --- | --- | --- | --- |
| `DEPLOY_TOKEN` | Secret manager/CI | Deploy step. | `set -x`, argv, child env, logs, artifacts. | Grant only to deploy in trusted jobs. |
| `APP_MODE` | Config file/env | Validator. | Logs, bad fallbacks, enabling prod mode. | Strict enum; reject typos. |
| `OUTPUT_DIR` | CLI/env | File writer. | Path injection, symlinks, privileged writes. | Validate path/ownership and writable scope. |
| `TOOL_PATH` | Provisioned config | Launcher. | PATH hijacking, binary replacement. | Use trusted executable, pin version where needed. |
| `DEBUG` | Env | Trace/logging. | Sensitive info written to logs. | Never let low-trust sources enable secret tracing. |

Do not just search for `TOKEN=` in source. Secrets can arrive via:

- File descriptors or pipes.
- Credential helpers.
- Mounted files.
- Cloud instance identity.
- Environments provisioned by CI or container runtimes.
- PowerShell credential objects.
- Remote providers or libraries.

For every secret, ask **at which stages it exists and who can read it at that moment**.

## 5. Secrets, sensitive configuration, and public data

**Secrets** are not limited to strings named `PASSWORD`. They include API tokens, private keys, signing keys, access cookies, database credentials, recovery codes, password-bearing connection strings, and certain bearer URLs.

**Sensitive configuration** may not be a secret itself yet still helps attackers: internal hostnames, account IDs, secret store paths, admin URLs, deployment modes, and artifact locations.

**Public configuration** such as `APP_COLOR=blue` generally carries lower risk, yet if interpolated into a **shell command path**, it can still become an injection source.

### 5.1. Do not treat every "random-looking" value as a real secret

Secret scanners produce false positives: checksums, UUIDs, fixtures, and sample keys. Reviewers must verify origin/scope without spreading suspect values. When unsure whether a credential is still live, **follow safe incident procedures** rather than testing logins with it.

### 5.2. Values that should never be printed

- Full tokens, passwords, or private keys.
- Secret hashes/digests when policy forbids or entropy is low.
- Exact token lengths if they reveal credential types.
- Command lines containing `--password ...`.
- Environment dumps containing secrets.
- Production `.env` file contents.

Even `SECRET_STATUS=present` requires context; it is far less sensitive than the value itself yet still reveals system state.

## 6. How do secrets enter a script?

| Mechanism | Advantages | Risks |
| --- | --- | --- |
| CLI argument | Easy to pass, explicit interface. | Exposed in process command lines, history/logs, crash reports. |
| Environment | Convenient for CI/process spawns. | Child inheritance, env dumps, debuggers, runner logs. |
| Tightly permissioned file | Separates data from command lines. | File permissions, symlinks, backup/artifact leaks, incomplete deletion. |
| stdin/pipe | Kept out of argv; passed on demand. | Producer/consumer logging, FD inheritance, newline/encoding. |
| Secret manager/runtime identity | Policy, audit, rotation, principal-scoped. | Misconfigured permissions; still exposable once read in-process. |
| Interactive credential prompt | Avoids typing secrets on command line. | Unsuitable for CI; history/transcripts/terminal capture still apply. |

**No single channel makes every script safe.** A process receiving a secret can still send it over the network or print it to logs. The primary defense is **narrowing which processes receive secrets and for how long**, then shrinking exposure surfaces.

## 7. Locating secret leaks during source review

Start with observable sinks:

- Stdout: `echo`, `printf`, `Write-Output`, `Write-Host`, `set`, `env`.
- Stderr/error handlers: dumping exceptions, arguments, or stack traces containing data.
- Tracing: `set -x`, `bash -x`, `PSDebug`, `Trace-Command`, verbose logs.
- Process listings: command-line arguments and parent-child process metadata.
- Files: logs, debug artifacts, temporary configs, copied `.env` files, shell history.
- CI: step logs, annotations, artifacts, caches, test snapshots.
- Network: URL query strings, HTTP headers, telemetry, bug reports.
- Child environments: build steps, hooks, or plugins that receive secrets despite not needing them.

Ask **"where does this value appear when a command fails?"**. Error paths frequently log more diagnostics than happy paths.

### 7.1. Experimenting without real tokens

Use a dummy fixture `demo-only-NOT-A-SECRET` and assert it **never appears** in stdout, stderr, or artifacts. This verifies log-leakage paths without claiming hidden channels like memory, debuggers, and network calls are immune.

## 8. `set -x` and `bash -x` expose more than you think

Pattern to block in reviews:

```bash
# DO NOT RUN with real credentials:
# set -x
# TOKEN=$DEPLOY_TOKEN
# some-tool --token "$TOKEN"
```

Bash xtrace prints expanded commands to stderr. Running `set +x` **after** a secret-bearing command already ran does not un-log earlier lines.

### 8.1. Why inspect `PS4` as well?

`PS4` is Bash's xtrace prompt and can be set from the environment; when tracing is active, its value or evaluated expressions in related config can emit extra information. Never embed sensitive secrets or timestamps into `PS4` without controlling where logs land.

### 8.2. Do not look only for `set -x` lines

Tracing can also be enabled by:

- `bash -x script.sh`.
- A wrapper calling Bash with xtrace flags.
- CI runner/action debug toggles.
- Startup files/flags injected by a launcher.
- Debug helpers invoked before/after the script.

Always inspect the **actual invocation**, not just the script file.

### 8.3. Remediation

Disable command tracing across **credential-handling regions** by design, restrict logging, and emit structured logs for non-sensitive states. Never keep secrets on the command line simply because xtrace is off: process arguments remain a separate exposure risk.

## 9. Secrets in argv, URLs, and process inspection

A pattern wrongly assumed safe:

```text
trusted-tool --api-token VERY-SENSITIVE-TOKEN
```

When a token travels via argv:

- It can appear in process listings or telemetry depending on OS/permissions.
- It can land in shell history if typed interactively.
- It can appear in logs saved by launchers or CI recording command invocations.
- Frameworks may embed it inside error reports.

Putting credentials into **URL query strings** also risks exposure in proxy/access logs, analytics, redirects, and traces.

### 9.1. Replace with tool-supported interfaces

Prefer official tool mechanisms such as credential helpers, restricted secret files/FDs, stdin, or managed-identity authenticated clients. **Never assume** every tool supports `--token-stdin` or `--password-file`; check the target CLI's docs.

### 9.2. `ps`, `Get-CimInstance`, and `Get-Process`

Process inspection commands can also expose command lines. Never dump full process tables into public logs to "prove the token passed"; record only process IDs, binary identity, and non-sensitive flags inside protected diagnostic channels.

## 10. Environment belongs to the process, not a private vault

On Unix-like systems, exported shell variables pass into children's environments at spawn; on Windows, launchers inherit or supply environment blocks. Thus:

```text
CI job (DEPLOY_TOKEN available)
      |
      +-- build process
             |
             +-- helper/plugin child
```

If a helper inherits the same environment, it can read the secret under the process's privileges. This risk **does not vanish just because the token is absent from CLI arguments**.

### 10.1. Inheritance does not sync backward

A child modifying or unsetting a variable does not update the parent's environment. Calling `unset DEPLOY_TOKEN` inside a child afterward does not revoke credentials already handed to sibling processes or earlier logs.

### 10.2. Provision on a need-to-know basis

Separate subprocesses into two tiers:

- Tools **not needing secrets**: construct an environment allowlist excluding tokens.
- Tools **needing secrets**: inject as close to execution time as possible, with minimal account and network scope.

An environment allowlist does not sandbox a child: if the child has filesystem permissions to read secret files directly, exposure remains.

## 11. Never print the entire environment in CI

Commands often added during debugging:

```sh
# DO NOT RUN on runners holding secrets:
# env
# printenv
# set
# export -p
```

In PowerShell:

```powershell
# DO NOT RUN on runners holding secrets:
# Get-ChildItem Env:
# Get-Variable
```

In CMD:

```bat
rem DO NOT RUN on runners holding secrets:
rem set
```

These commands can expose secrets, internal paths, and host configuration. Moreover, PowerShell `Get-Variable` reveals regular runspace variables outside the environment too.

### 11.1. Replace with selective presence fingerprints

Bash example logging only the presence of a **demo variable**:

```bash
if [[ ${LAB_CONFIG+x} ]]; then
    printf '%s\n' 'LAB_CONFIG=present' >&2
else
    printf '%s\n' 'LAB_CONFIG=absent' >&2
fi
```

Never log the secret value. For sensitive variables, even logging present/absent must consider who can read the logs.

### 11.2. Do not trust CI secret masking blindly

Many CI providers mask registered secret patterns, yet cannot guarantee masking every encoded, split, reformatted, or artifact-written variant. **Masking is defense-in-depth, never an excuse to print tokens.**

## 12. Log injection, escape sequences, and error messages

Untrusted data can carry newlines, carriage returns, ANSI control sequences, and Unicode control characters. If a script writes:

```bash
# Illustrative example, prints no secret:
printf 'Failed for input: %s\n' "$input" >&2
```

input containing newlines can forge bogus log lines resembling separate events.

### 12.1. Review log formatting

- When untrusted values must be logged, serialize/escape them per the log format.
- Prefer structured identifiers and separate fields over free-form string concatenation.
- Enforce field length limits.
- Never interpolate user input into messages alongside credentials.
- View logs in safe viewers that do not execute risky control sequences.

### 12.2. Errors must not reveal full context

A `Permission denied` error should provide enough detail to fix permissions without dumping full secret paths, tokens, or credential-bearing remote URLs.

## 13. Shell history and interactive debugging

Typing a token directly into a terminal:

```text
tool --password ...
```

can store the token in shell history or terminal/remote session recorders depending on configuration. Prefixing a command with a leading space is not a portable security control; history-control rules differ across Bash, zsh, PowerShell, CMD, and hosts.

### 13.1. Why "clearing history" is not a complete fix

History is only **one place** a secret may land. It could already sit in command logs, process telemetry, clipboards, session recordings, or CI. When exposure is suspected, follow incident response and rotation instead of merely wiping local history.

### 13.2. Prompts and interaction

Bash `read -s` is Bash-specific for non-echoed input in certain terminals; PowerShell `Read-Host -AsSecureString` has its own semantics. Neither fits unattended CI jobs nor replaces privilege and logging restrictions.

## 14. Temporary files and artifacts: never assume "deleted means gone"

A script might write credentials to:

```text
/tmp/config.txt
./debug.env
./deploy-credentials.json
artifacts/build.env
```

Risks include:

- Overly broad file/directory read permissions.
- Files residing on shared runners or workspaces accessible to other jobs.
- Symlinks/races redirecting writes elsewhere.
- Accidental upload into artifacts or caches.
- Backups, snapshots, or histories retaining copies.
- Open file descriptors letting a process keep reading after unlink.

### 14.1. Inspect file ownership, modes, and parent directories

On POSIX-like systems, mode `0600` is useless if contents get copied into a public artifact; conversely, a tightly permissioned file inside a writable parent directory risks link swapping or races.

### 14.2. Rules for temporary files

- Create inside appropriately permissioned directories.
- Use unique, exclusive file-creation APIs whenever possible.
- Apply restrictive permissions before writing secrets.
- Clean up immediately after use, with `trap`/`finally` on error paths.
- Never reuse fixed filenames vulnerable to symlink pre-creation.
- Ensure the target tool does not copy secrets into logs or crash dumps.

### 14.3. `umask 077` is not a universal cure

On Unix, `umask 077` narrows default permissions on newly created files/directories per honoring APIs, yet leaves existing file permissions untouched and does not stop artifact uploads. Each child process inherits or alters umask per process rules; verify exact behavior.

## 15. Is a config source data or code?

A crucial distinction:

```bash
# DO NOT USE on .env/config files editable by untrusted actors:
# source "./app.env"
```

In Bash/POSIX shells, `source` or the dot command `.` **executes shell code in the current session**. If the file contains command substitutions, functions, or file write/delete commands, they execute immediately.

### 15.1. `source .env` is not safe key/value parsing

Even when a file looks like:

```text
APP_MODE=prod
OUTPUT_DIR=./out
```

`source` uses shell semantics, not a "read plain text" parser. Dotenv libraries also span multiple dialects; never assume every `.env` is safe or shares identical quoting rules.

### 15.2. For untrusted configs

Use a **data-only** parser with a strict schema, rejecting unknown keys where appropriate and validating values before converting them into paths or flags. Never run `eval`, `Invoke-Expression`, or dynamic script text to "parse config".

## 16. Config source precedence must be documented as a contract

One system might order sources as:

```text
CLI arguments > process environment > config file > built-in default
```

Another gives a secret manager or managed identity higher authority. **There is no universal precedence order**; policy must be defined and tested by the system.

### 16.1. Also check "who is allowed to write" each source

A config file in a pull request might outrank defaults in the parser, yet **must never have authority to decide whether a job elevates privileges or outputs a deploy token**.

Precedence answers **which value wins when multiple values exist**; authorization answers **whether that source is allowed to dictate this action**. Never conflate the two.

### 16.2. Fields can have differing override authority

| Field | Can PR/caller override? | Review rule |
| --- | --- | --- |
| `REPORT_FORMAT` | Possibly. | Validate enum/schema. |
| `OUTPUT_DIR` | Possibly within isolated workspace. | Restrict destination; prevent traversal/symlinks when privileged. |
| `DEPLOY_ENV` | Normally no PR self-selection of production. | Gate by branch/tag/protected approvals. |
| `ENABLE_DEBUG` | Conditionally. | Never enable secret tracing. |
| `SERVICE_ACCOUNT` | Never from arbitrary input. | Controlled deployment policy. |
| `SECRET_REF` | Carefully restricted. | Prevent untrusted configs from requesting out-of-scope secrets. |
| `SKIP_VERIFY_TLS` | Never toggleable by low-trust sources. | Reject or gate behind policy. |

## 17. Missing, empty, blank, and invalid are not synonymous

A variable like `APP_MODE` has distinct states:

```text
Unset                 key absent from environment
APP_MODE=             key present with empty value (per OS/launcher)
APP_MODE="   "        whitespace only
APP_MODE=prd          typo / invalid enum
APP_MODE=prod         valid per policy
```

### 17.1. POSIX shell

| Expansion | Unset | Present-empty |
| --- | --- | --- |
| `${VAR-default}` | `default` | empty |
| `${VAR:-default}` | `default` | `default` |
| `${VAR+x}` | empty | `x` |
| `${VAR:+x}` | empty | empty |

For sensitive fields, using `:-` can **mask an empty misconfiguration** with a fallback default. Tests must verify the policy: should missing use a default? Is empty a valid "disable" setting or an error?

### 17.2. PowerShell and CMD

PowerShell `$env:NAME` behavior for empty vs null varies across versions, notably older versions vs PowerShell 7.5; never assume Windows PowerShell 5.1 matches PS7.5. CMD `set "NAME="` typically deletes the variable. Reviews must check **effective process environment** on the actual runtime rather than inferring from syntax on another OS.

### 17.3. Validate at a clean, testable boundary

Parse into a **validated config object/snapshot**, instead of letting every function independently read the environment and interpret `false`, `0`, empty, or paths differently.

## 18. From configuration to command execution: spot where data turns into code

APIs/idioms needing strict scrutiny:

```bash
# DO NOT RUN with untrusted command text:
# eval "$CONFIG_TASK"
# sh -c "$CONFIG_TASK"
# bash -c "$CONFIG_TASK"
```

```powershell
# DO NOT RUN with untrusted command text:
# Invoke-Expression $ConfigTask
# pwsh -Command $ConfigTask
```

```bat
rem DO NOT RUN when user values are concatenated into command strings:
rem cmd.exe /C <dynamic command>
```

**Quoting cannot fix feeding input into a second parser pass.** Once data is concatenated into command text, it can act as shell metacharacters, variable expansions, or command substitutions.

### 18.1. Remediation principles

- Pick fixed, policy-trusted executables.
- Pass arguments **as separate elements**, never concatenated command strings.
- Validate allowed operations via an enum/dispatch table rather than arbitrary shell code.
- Enforce least privilege at process boundaries.
- Check for CLI option injection even when using argument arrays.

## 19. Bash quoting, arrays, and protection boundaries

A safer pattern:

```bash
args=(--input "$input_file" --mode "$mode")
# "/trusted/bin/report-tool" "${args[@]}"
```

Each Bash array element maps to one argument via `"${args[@]}"`, preserving spaces, empty strings, and special characters across shell parsing.

### 19.1. Never flatten an array into a string to re-execute

Wrong:

```bash
# DO NOT RUN:
# command_text="/trusted/bin/report-tool --input $input_file"
# eval "$command_text"
```

This feeds data back into a command parser; even quoted filenames or quote-containing variables can be misinterpreted.

### 19.2. Option injection remains

Filenames like `--help` or `-output` can be parsed by native tools as options. If the CLI supports `--`, terminate options before operands; otherwise pass paths formatted safely per the tool's contract. **Never assume every CLI supports `--`.**

### 19.3. Never invoke an untrusted helper even with quoted args

Executable provenance still matters. `"$program" "${args[@]}"` is unsafe if a PR config can freely choose `$program` while the script holds elevated privileges.

## 20. Bash PATH, working directory, and executable identity

When a privileged script calls:

```sh
tool-name
```

the shell searches PATH for the executable; if a lower-trust workspace directory precedes the real binary in PATH, the script can execute a different binary with the same name.

### 20.1. Review questions

1. Where does the **running process's** PATH originate?
2. Are `.`, empty entries, or relative directories present in PATH?
3. Are leading directories writable by lower-privileged accounts?
4. Can shell aliases, functions, or command hashes alter lookup?
5. Which executable actually runs in CI/schedulers?
6. Are parent directories, symlinks, file owners, and permissions trustworthy?
7. Is a dedicated PATH used for privileged helpers?

### 20.2. `command -v` and `Get-Command` are observations

They help inspect command lookup in a session, yet do not prove a binary cannot be swapped afterward. Privileged operations require deployment/provisioning controls and trusted files/directories rather than printing `command -v` and trusting the name.

### 20.3. Current directory is also an input

A relative input path resolves differently when a scheduler/CI runs from a different CWD. If a privileged process uses `./config.sh` or `./tool`, control over CWD becomes a **trust boundary**.

## 21. Environment variables that affect code loading

Beyond `PATH`, reviewers must know variables that alter module, script, or library loading:

| Environment | Examples | Why review it |
| --- | --- | --- |
| Bash | `BASH_ENV`, `ENV` in applicable modes/shells. | Can load startup code on shell launch. |
| PowerShell | `PSModulePath` and profile paths. | Can affect which modules are found/imported. |
| Python | `PYTHONPATH`, startup/import paths. | Can shadow modules. |
| Node.js | `NODE_OPTIONS` and module loading mechanics. | Can pass flags affecting runtime startup. |
| Native Linux | `LD_PRELOAD`, `LD_LIBRARY_PATH`. | Can alter dynamic loading in permitted contexts. |
| macOS | `DYLD_*` variables subject to SIP/secure execution. | Restricted by system policy; do not assume either way. |
| Windows | PATH and DLL search mechanics. | Carries DLL/executable hijacking risk. |

**Do not assume every variable always takes effect in privileged execution:** `sudo`, setuid, macOS SIP, loader secure-execution mode, and shell privilege rules may strip or alter them. Equally, never **rely on OS stripping** as an excuse to skip reviewing input environments.

## 22. Startup profiles and non-interactive workflows

Bash startup files depend on login/interactive modes and invocation names like `sh`. Non-interactive Bash may consult `BASH_ENV` under applicable conditions. PowerShell has `$PROFILE` per host and `-NoProfile`. CMD has the AutoRun registry setting and `/D`.

### 22.1. Never `source ~/.bashrc` in CI just to get PATH

Personal profiles can hold aliases, functions, prompt code, machine-specific PATHs, command substitutions, and secrets. CI should configure **explicit toolchains and environments**, rather than running arbitrary shared-account shell startup code.

### 22.2. `--noprofile --norc` is not a sandbox

These suppress certain startup files per Bash options, yet **do not** sanitize all inherited variables or rule out `BASH_ENV` in every mode. Nor does `pwsh -NoProfile` clear `$env:...` or stop scripts from importing modules themselves.

### 22.3. CMD `/D` applies only to CMD AutoRun

It does not sanitize inherited PATH, disable every OS autorun mechanism, or protect a `.cmd` script edited by an untrusted source.

## 23. Reviewing `sudo`: which exact operations need elevation?

A pattern to challenge:

```sh
# DO NOT RUN; overly broad if only one step truly needs root:
# sudo bash ./whole-workflow.sh
```

If a workflow parses config, runs tests, builds packages, reads secrets, and writes one system file, **none of the non-privileged steps need root**.

### 23.1. Separation-of-duties design

```mermaid
flowchart TD
    A["Unprivileged: read input and validate"] --> B["Unprivileged: build / test"]
    B --> C["Produce verified artifact"]
    C --> D{"Approval and policy"}
    D -->|"Allowed"| E["Small privileged helper, narrow interface"]
    D -->|"Denied"| F["Stop, return nonzero status"]
    E --> G["Perform strictly elevated action"]
```

### 23.2. Never elevate privileges over a raw command string

Good designs invoke a root-owned helper exposing fixed operations, never accepting arbitrary shell code or attacker-controlled paths. `sudo -- /trusted/path/helper ...` helps only when binary, ownership, arguments, and authorization are tightly controlled; **`--` syntax alone does not establish least privilege**.

### 23.3. Sudoers must be reviewed against real policy

`sudo` enforces `secure_path`, `env_reset`, `SETENV`, allowed commands, and target users/groups per configuration. Reviewers must never guess whether `sudo` always keeps or strips a variable. Check the **effective environment** and allowed command list with appropriate config-reading rights.

## 24. Why must `sudo -E` be scrutinized closely?

`sudo -E` requests preserving the caller's environment where permitted by policy, potentially handing variables from a lower-privilege context to a privileged process.

Items to review:

- User- or workspace-controlled PATH.
- Variables affecting loaders, modules, or startup.
- HOME and config paths read by privileged tools.
- Proxy variables capable of redirecting traffic.
- Locale or tool flags altering parser behavior.
- Credentials/secret keys forwarded to subprocesses.

### 24.1. Not every variable should be stripped blindly

A privileged helper might legitimately need locale, a config path, or a specific descriptor. The right approach is a **verified minimal allowlist**, neither blindly running `sudo -E` on everything nor wiping everything without checking dependencies.

### 24.2. `sudo -H` and `sudo -u` are policy choices too

They affect HOME and target user per sudo rules, without proving root-owned configs are read safely. Still check executable identity, file ownership, relative paths, and helper logic.

## 25. Account rights, ACLs, and capabilities

Do not search only for the string `"sudo"`:

- Scripts running directly as root/admin in CI runners or system services.
- Containers running as root or with expanded capabilities.
- Windows service accounts holding broad data access.
- Files with setuid/setgid or special ACLs.
- Cloud service principals with high IAM privileges even when the OS process is unprivileged.
- Kubernetes service accounts with broad RBAC.
- Scheduled Tasks configured to run with "highest privileges".
- Remote hosts invoking privileged helpers via SSH forced commands.

**Privilege spans OS rights, filesystems, networks, and remote API permissions**, not merely UID 0.

### 25.1. Least-privilege rules

For each process, answer:

1. Which exact files/paths does it need?
2. Does it need write access or read-only?
3. Does it need to spawn children?
4. Which network endpoints must it reach?
5. Which secrets does it need, and for how long?
6. Does it require an elevated OS identity at all?
7. Who can modify its code and environment?

## 26. Script file permissions and parent directories

A script with mode `0700` can still be replaced if another account can write to its **parent directory**, or if its executable path traverses a symlink into an untrusted location.

### 26.1. On Unix-like systems

Inspect with authorized read-only tools:

```sh
# Example on test files you own.
ls -ld ./review-lab
ls -l ./review-lab/example.sh
```

`ls` permissions omit full ACLs, mount options, and namespaces. Never treat `ls -l` output as absolute proof.

### 26.2. On Windows

NTFS ACLs, reparse points, ownership, and inherited permissions govern trust for scripts, profiles, module paths, and output directories. The `ReadOnly` file attribute does not stop an authorized writer from replacing the file in its parent directory.

### 26.3. Race between validation and use

Checking a path and using it afterward creates a **TOCTOU** race if attackers can swap files or links. Privileged file operations require trusted directory ownership and proper OS APIs, not `Test-Path` or `[ -f ]` alone.

## 27. PowerShell: secrets in strings and environment

A PowerShell script may reference:

```powershell
$env:APP_TOKEN
$token
$credential
```

These are not equivalent:

- `$env:APP_TOKEN` lives in the process environment if supplied.
- `$token` is a PowerShell variable scoped to the runspace/scope.
- `$credential` may be a `PSCredential` object or another type depending on code.

**Copying a secret from the environment into `$token` does not remove it from the environment.** When the script spawns a child, the environment entry can still pass down.

### 27.1. Never print `Get-ChildItem Env:` or `Get-Variable` unconditionally

These commands dump sensitive values. When debugging, pick strictly non-secret fields and control log retention.

### 27.2. Secrets are not automatically safe just by using `SecureString`

`SecureString`/`PSCredential` support certain APIs/flows, yet **do not guarantee end-to-end secrecy**, replace account permissions, or defend against code running under the same privilege. On non-Windows platforms, `SecureString` protection has documented platform limits; never claim it is always encrypted at rest or immune to memory disclosure.

### 27.3. `[Convert]` and plaintext conversion

A code path converting `SecureString`/credentials to plaintext to call an external tool places the plaintext secret in memory, logs, or argv. Reviews must follow the **actual conversion step** and lifetime, not merely object types at the top of the pipeline.

## 28. PowerShell logging, transcripts, and error records

Places to inspect:

- `Start-Transcript` or session transcript policies.
- `Write-Verbose`, `Write-Debug`, `Write-Information`, `Write-Host`.
- Error records and exception formatting.
- PowerShell history, module logging, and script block logging per policy.
- CI/task scheduler stdout/stderr capture.
- `Trace-Command`, `Set-PSDebug`.
- Native subprocess command lines.

### 28.1. Never use `$ErrorActionPreference = 'SilentlyContinue'` to hide security errors

Silencing exceptions can make a job report success even though a secret provider failed, validation skipped, or a privileged step aborted. Fail cleanly with clear codes and secret-free messages.

### 28.2. `-NoProfile` does not disable auditing

PowerShell profile loading is separate; OS logging, transcript group policies, and SIEMs still capture events. Never suggest disabling audit logging to hide secret leaks; fix the script so **secrets never enter logged channels**.

## 29. PowerShell `Invoke-Expression` and dynamic commands

Dangerous review pattern:

```powershell
# DO NOT RUN:
# $command = "trusted-tool --output $env:OUTPUT_DIR"
# Invoke-Expression $command
```

`$env:OUTPUT_DIR` can contain characters interpreted as syntax when the expression is reparsed. Use **controlled command discovery and separate argument values** instead of assembling one PowerShell statement string.

### 29.1. Call operator and arrays

```powershell
# Illustrative pattern, does not execute a native tool:
$arguments = @('--output', './lab output', '--mode', 'test')
$arguments.Count
```

Once the tool/path is trusted and provisioned:

```powershell
# & $trustedExecutable @arguments
```

PowerShell 7.3+ improved native argument passing, yet Windows `.cmd`/`.bat` files follow different parsing rules than `.exe`; an argument array **does not guarantee** the child receives exact strings across multiple runtime parsers. Verify with an argv inspector in the target environment.

## 30. PowerShell profiles, module resolution, and code provenance

A PowerShell job can load modules from `PSModulePath`, profiles, or `Import-Module` by path/name. Reviewers must ask:

- Are modules version/hash-pinned from trusted sources?
- Are module directories writable by lower-privileged actors?
- Are profiles loaded by the specific host (`pwsh`, VS Code, remoting)?
- Does the job run Windows PowerShell 5.1 or PowerShell 7+?
- Does the script specify appropriate `#requires` statements?
- Is `-NoProfile` used for deterministic startup?
- Can untrusted config pick module paths?

### 30.1. PSScriptAnalyzer is an aid

PSScriptAnalyzer flags issues in PowerShell code, provided the package/tool itself comes from a trusted source and verified version. Clean lint results do not replace reviewing **deployment permissions and config provenance**.

### 30.2. Execution policy is not a complete security boundary

PowerShell execution policy helps prevent accidental script execution in certain contexts, yet does not restrict data access or sandbox malicious scripts once executed. Never recommend `Set-ExecutionPolicy Bypass` reflexively to make automation run.

## 31. PowerShell privilege: UAC, `RunAs`, and task identities

On Windows:

- `Start-Process -Verb RunAs` can prompt for UAC elevation in supporting interactive contexts.
- Task Scheduler offers account and elevated-execution settings.
- Windows service accounts have distinct security tokens and ACLs.
- PowerShell remoting enforces endpoint/identity policies.
- `runas`/credential flows and process tokens operate below PowerShell language scope.

### 31.1. Never elevate automatically just because a cmdlet reports Access Denied

If the task only needs to write to a test directory, fixing the path or least-privilege permissions is safer than admin. If system configuration truly must change, isolate a **small, approved privileged step** instead of running the whole script elevated.

### 31.2. Never expect interactive UAC in CI

Non-interactive jobs normally cannot click UAC prompts. Use appropriately scoped service accounts, approval pipelines, or agent capabilities instead of hanging on prompts or attempting policy bypasses.

## 32. CMD and batch: echo, delayed expansion, `%`, and `!`

In CMD:

```bat
rem NEVER print secrets:
rem echo %APP_TOKEN%
rem set
```

`%NAME%` expansion and delayed expansion `!NAME!` alter strings; `&`, `|`, `<`, `>`, `^`, and `"` have special parsing rules. Never concatenate user-supplied values directly into `cmd /c` command strings.

### 32.1. `@echo off` does not erase exposed data

It suppresses batch command echoing only; it does not hide command-line arguments from OS process listings, CI wrapper logs, or tool stderr.

### 32.2. `setlocal` does not isolate privileges

`setlocal` limits environment mutations to the batch scope, yet children spawned while a variable is set still inherit it. `endlocal` cannot revoke secrets already passed to a child.

### 32.3. Never force secrets through `%VAR%` inside arbitrary strings

Characters like `%`, `!`, or quotes inside secrets can be corrupted during batch parsing passes. Prefer credential APIs/transports supported by the target tool instead of crafting manual CMD escaping.

## 33. CI/CD: separating untrusted builds from privileged deploys

In a pipeline:

```text
PR code -> build/test -> artifact -> approval -> deploy
```

Never grant **production deployment tokens** to a build step executing untrusted PR code. Attackers do not need to find tokens in source if they can already run code inside a token-bearing job.

### 33.1. Stage separation

- **Build/test:** runners hold zero deploy secrets, minimal read permissions, and restricted network where appropriate.
- **Artifact:** verify integrity/provenance per workflow.
- **Approval:** protected environments/branches/tags and authorized approvers.
- **Deploy:** narrowly scoped runner/service identity, only post-approval; obtain secrets just in time.
- **Cleanup/revocation:** short-lived credentials and policy rotation.

### 33.2. `pull_request_target` and equivalent workflows

Some CI providers offer events executing workflows in a higher-trust context than the PR branch. Checking out and running PR code **inside a context holding privileged tokens** crosses a critical trust boundary. Review the exact provider's security model, not just workflow filenames.

### 33.3. Reusable actions and toolchains

Version tags are not guaranteed immutable. For sensitive action/runner dependencies, verify commit pinning and provenance per supply-chain policy.

## 34. Containers and Kubernetes: env, mounted secrets, and service accounts

A container can receive secrets via env vars, files/volumes, runtime identities, or provider integrations. When container processes spawn children or plugins, secrets can be inherited or read via filesystem/identity.

### 34.1. Dockerfile `ENV` is not for hardcoded secrets

Image layers and build caches retain metadata and values, letting secrets outlive runtime. Never bake production credentials into `Dockerfile ENV`, build args, or image layers without understanding dedicated build-secret mounts and artifact retention.

### 34.2. Secret mounts require permission controls too

Mounted secret files alone do not prevent:

- Containers running as root reading excessive secrets.
- Overly broad directory/shared-volume permissions.
- Plugins having read access to the mounted file.
- Applications copying secret contents into logs.
- Ambiguous secret rotation/reload behavior.

### 34.3. Service accounts and RBAC

A process with zero token env vars can still hold broad workload identity or RBAC allowing privileged cloud/Kubernetes API calls. Review **identity**, not merely `.env` files.

## 35. SSH, remote commands, and privilege boundaries

A launcher chain:

```text
local shell -> ssh client -> remote shell -> sudo -> remote tool
```

crosses multiple parsers and identity transitions.

### 35.1. Do not treat SSH as forwarding the whole env automatically

SSH follows `SendEnv`/`AcceptEnv` and server policies; local `export` does not guarantee the remote side sees a variable. Embedding secrets into the command string "to make sure they arrive" exposes them in argv/logs and risks injection.

### 35.2. Never concatenate data into remote shell code

When a remote command needs a user-supplied path, pass it via a contracted transport/protocol, fixed remote script, and validated/encoded arguments. SSH remote commands are not automatically a safe argv protocol across all shells.

### 35.3. Remote privileges require separate review

Remote accounts, sudoers, file ownership, PATH, and secret managers on the target host must all be verified. Local code review cannot confirm least privilege remotely without inspecting server configuration.

## 36. Git history, repository artifacts, and committed secrets

A secret committed once and removed in HEAD **may still exist in history**, forks, caches, or artifacts.

### 36.1. Proper response steps

1. Never paste the secret into issues or public chat.
2. Report through the approved incident process.
3. Assess scope and revoke/rotate the credential per type/scope.
4. Check exposure across Git history, logs, artifacts, and caches.
5. Scrub history when needed via coordinated procedures; scrubbing **never** replaces rotation.
6. Add preventive scanning/gating going forward.

### 36.2. Secret scanners are imperfect

Regex/entropy scanners produce false positives and false negatives; custom tokens miss patterns while test fixtures resemble real keys. Reviews need triage rather than trusting "scanner PASS" as proof source is secret-free.

### 36.3. Never rewrite Git history casually during a review

Rewriting history, force-pushing, or deleting artifacts disrupts teams. This lesson focuses on **reading, evaluating, and recommending**; actual cleanup requires authorized owners and recovery plans.

## 37. Bash code example to review: reading from untrusted sources

The snippet below is **intentionally flawed pseudocode**; **DO NOT RUN**.

```bash
#!/usr/bin/env bash
# BAD EXAMPLE -- DO NOT RUN

set -x
source "./deploy.env"

TOKEN=$1
OUTPUT_DIR=${OUTPUT_DIR:-/srv/reports}

sudo -E bash -c "report-tool --out $OUTPUT_DIR --token $TOKEN"
echo "done token=$TOKEN"
```

### 37.1. Bugs identifiable without executing

| Line/group | Issue | Consequence |
| --- | --- | --- |
| `set -x` | Logs expanded commands/arguments. | Exposes token/paths to CI stderr. |
| `source "./deploy.env"` | Runs shell code from CWD. | Config file elevated to executable code. |
| `TOKEN=$1` | Token passed via argv. | Exposed in process listings/history. |
| `${OUTPUT_DIR:-...}` | Empty treated as missing. | Can mask explicit invalid empty values. |
| `sudo -E` | Broad elevation preserving env per policy. | Privileged process gets caller PATH/loader configs. |
| `bash -c "..."` | Data turned into shell command text. | Injection/word-splitting/parser risks. |
| `echo "done token=..."` | Prints token to stdout. | Direct leak into logs/artifacts. |

**No exploit payload needs to be run to prove this architecture broken.** The path from secret into argv and `echo` already mandates redesign.

### 37.2. What lacks sufficient evidence to claim?

Reading the snippet alone does not tell whether a real token leaked, whether sudo accepts `-E`, or which `report-tool` ran. Reviews must state **conditional risks and evidence to collect**: CI invocation, sudoers policy, effective PATH, file ownership, and log retention.

## 38. Proposed Bash refactor: validate first, avoid self-elevating privileged actions

This sample validates only **non-sensitive config + token presence** and prints demo output. It is **not a complete deploy tool**.

```bash
#!/usr/bin/env bash
set -u

fail_config() {
    printf 'CONFIG_ERROR[%s]: %s\n' "$1" "$2" >&2
    exit 64
}

# Use strictly environment inputs with a defined contract.
# APP_MODE: missing => dev, empty/invalid => error.
mode=${APP_MODE-dev}
case "$mode" in
    dev|test|prod) ;;
    *) fail_config invalid 'APP_MODE must be dev, test, or prod' ;;
esac

# APP_TOKEN: required, never print its contents.
if [[ ${APP_TOKEN+x} != x ]]; then
    fail_config missing 'APP_TOKEN is required'
fi

if [[ -z $APP_TOKEN ]]; then
    fail_config invalid 'APP_TOKEN must not be empty'
fi

# Print strictly non-sensitive data; never enable xtrace.
printf 'CONFIG_OK mode=%s token_present=yes\n' "$mode"
exit 0
```

### 38.1. Risks reduced by this fix

- No tokens accepted from command-line arguments.
- No echoing of tokens.
- No xtrace enabled.
- No `.env` sourcing as shell code.
- No `eval` or `bash -c` on config strings.
- No root operations executed here.
- Distinguishes unset `APP_MODE` from empty.

### 38.2. Risks NOT yet solved

- `APP_TOKEN` in environment can still inherit into subsequent children.
- Tokens might contain whitespace/control chars needing format validation.
- Does not verify secret origin, TTL, rotation, or authorization.
- Does not verify TLS, endpoints, or path ownership.
- No privileged helper implementation included, since that needs dedicated policy/approval design.

This is a **reviewable refactor step**, not an "absolutely secure" certification.

## 39. PowerShell sample for review and critique

**DO NOT RUN** the following:

```powershell
# BAD EXAMPLE -- DO NOT RUN

$ErrorActionPreference = 'SilentlyContinue'
$token = $env:DEPLOY_TOKEN
$command = "deploy-tool --token $token --target $env:TARGET"
Write-Host "Running: $command"
Invoke-Expression $command
Write-Host "deploy finished"
```

Risks:

- Secret concatenated into command string and logged.
- `Invoke-Expression` reparses data as code.
- `$ErrorActionPreference='SilentlyContinue'` hides PowerShell errors without verifying native tool success.
- `$LASTEXITCODE` is never checked.
- `$env:TARGET` is unvalidated against enum/path rules.
- `deploy-tool` can resolve from an untrusted PATH.
- `"deploy finished"` prints even if deployment failed.

### 39.1. Do not just swap `Write-Host` for `Write-Verbose`

If CI enables verbose logging, the secret still leaks. **Remove the secret from the message**, rather than merely switching streams.

## 40. Redesigning the PowerShell validation with minimal state

Example **validating config only**, invoking no native deploy tool and needing no real tokens:

```powershell
#requires -Version 7.0
$ErrorActionPreference = 'Stop'

function Fail-Config {
    param([string]$Kind, [string]$Message)

    [Console]::Error.WriteLine(
        ('CONFIG_ERROR[{0}]: {1}' -f $Kind, $Message)
    )
    exit 64
}

$target = $env:TARGET
if ($target -cnotin @('dev', 'test', 'prod')) {
    Fail-Config 'invalid' 'TARGET must be dev, test, or prod'
}

if ([string]::IsNullOrEmpty($env:DEPLOY_TOKEN)) {
    Fail-Config 'missing' 'DEPLOY_TOKEN is required'
}

'CONFIG_OK target={0} token_present=yes' -f $target
exit 0
```

### 40.1. Items still needing production resolution

- Token enters via environment and is not yet stripped from children.
- Sample collapses missing and empty tokens into one error kind (per demo policy).
- Secure credential transport to the target tool is not implemented yet.
- Executor / trusted executable path not yet wired.
- Deploy approvals, identity, audit, and rollback remain outside scope.
- Native exit status behavior must be tested on the target OS and PowerShell version.

### 40.2. Why avoid `[bool]$env:ENABLE_PROD`?

In PowerShell, the string `"false"` evaluates to Boolean `True` because it is non-empty. For sensitive flags, parse exact `"true"`/`"false"` strings per contract rather than relying on truthiness to trigger production deploys.

## 41. Granting privileges by stage: build, package, and deploy

Review design:

| Stage | Input | Identity / privileges | Secrets |
| --- | --- | --- | --- |
| Parse/validate | PR code/config. | Unprivileged test identity. | No deploy token needed. |
| Build/test | Checked-out source. | Low-privilege runner. | Only minimal non-sensitive creds if needed. |
| Package | Generated artifacts. | Build identity. | No production deploy credentials. |
| Review/approval | Build metadata, checksums. | Reviewer/approval policy. | Never log secrets. |
| Deploy | Approved artifact. | Scoped deploy identity. | Grant secret/ephemeral identity just in time. |
| Post-deploy | Health/status. | Read-only monitoring identity where sufficient. | Do not retain deploy secrets unnecessarily. |

**A green job does not prove privileges are scoped properly.** Reviews must map every stage to its real principal and resources.

## 42. Testing secret leakage with dummy fixtures

A negative test needs no real credentials:

1. Pick a clearly marked dummy string, such as `demo-only-NOT-A-SECRET`.
2. Pass it into the test variable inside a **sandboxed child process**.
3. Run validation logic with zero external side effects.
4. Capture stdout and stderr separately.
5. Assert neither **contains the marker**.
6. Assert exit code per error/mode.
7. Confirm no unexpected artifacts or log files were created.
8. Never publish test output containing markers if a test fails.

### 42.1. Test cases to include

| Case | Input | Expected |
| --- | --- | --- |
| S01 | Token unset | Reports missing, nonzero, prints no token. |
| S02 | Token empty | Reports invalid/missing per contract, prints no token. |
| S03 | Valid dummy token | Succeeds or enters mock step, prints no value. |
| S04 | Token with spaces/quotes | Never turns into command syntax, never logged. |
| S05 | Launcher enables tracing | Test detects leak or policy rejects. |
| S06 | Child not needing token | Child env excludes token. |
| S07 | Error path/exception | Never dumps args/env holding token. |
| S08 | CI artifact collection | Never accidentally uploads file holding dummy token. |

If S05 fails, **never fix by redacting just one final log line**: find where the token enters traceable strings and change the transport/launch mechanism.

## 43. Testing least privilege without real privilege elevation

Review tests can use **mocked privileges and read-only assertions**:

- Stub the privileged helper to count invocations.
- On invalid config, assert the stub is **never** called.
- On valid config, assert the stub receives only a controlled enum/action.
- Run build/test under an identity lacking write access to production directories.
- Verify the launcher never demands admin/root on unprivileged happy paths.
- Audit policy confirming deploy jobs run only on approved refs.
- Verify artifacts cannot deploy prior to approval.

You never need `sudo`, `RunAs`, or edits to real system files to prove a parser fails before side effects.

### 43.1. Permission test matrix

| Case | Condition | Expected |
| --- | --- | --- |
| P01 | Unprivileged build | Requires no root rights. |
| P02 | Invalid config | Privileged helper not invoked. |
| P03 | Untrusted PR | Receives no deploy secrets. |
| P04 | Unapproved deploy | Zero privileged actions executed. |
| P05 | Approved deploy | Only scoped helper invoked. |
| P06 | Workspace-controlled PATH | Untrusted executable rejected. |
| P07 | Out-of-bounds output path | Rejected before writing. |
| P08 | Trusted helper returns nonzero | CI fails and keeps redacted diagnostics. |

## 44. Testing configuration sources and precedence

Key cases:

| Case | Config source | Expected |
| --- | --- | --- |
| C01 | Missing optional mode | Uses documented contract default. |
| C02 | Empty mode | Default or error **per policy**, never guessed. |
| C03 | Typo mode `prdo` | Reject invalid, never silently default to `dev`. |
| C04 | CLI overrides regular field | Follows defined precedence. |
| C05 | PR config asks for prod deploy | Rejected/gated by protected policy. |
| C06 | Config path from untrusted workspace | Never `source`/`eval`. |
| C07 | Extra unknown sensitive key | Rejected under strict schema. |
| C08 | Config file swapped between check and open | Race handled per design. |
| C09 | Env flag contains `"false"` | Parses as False, not truthy nonempty. |
| C10 | Out-of-scope secret reference | Never fetched solely because config asked. |

### 44.1. Never test under broad privileges

A script passing C01–C04 as root **does not verify least privilege**. Separate business config logic tests from launcher/identity/trust-boundary tests.

## 45. Static review: trace data flow instead of grepping alone

An ordered workflow:

1. Read launcher, scheduler, and CI contexts the reviewer is authorized to access.
2. Identify Bash/PowerShell/CMD entrypoint, version, and profile mode.
3. Classify config sources and who can edit each.
4. Mark secret sources and where plaintext conversions occur.
5. Trace flows into stdout, stderr, logs, argv, files, artifacts, and network.
6. Locate `eval`, dynamic shell commands, and subprocess creation.
7. Check privileges at every sink call site.
8. Inspect PATH, module/loader paths, and file ownership.
9. Inspect error handling, cleanup, and exit status propagation.
10. Build a test matrix prioritizing failure paths.
11. Propose minimal fixes and document residual risks.
12. Run dynamic tests strictly inside appropriate sandboxes.

### 45.1. Selective pattern searching

In authorized source reviews, search for terms such as:

```text
set -x
bash -x
eval
source
sudo
sudo -E
Invoke-Expression
Start-Process
-Verb RunAs
Write-Host
DEPLOY_TOKEN
BASH_ENV
PSModulePath
```

This is a **search checklist**, not proof that any line containing a keyword is a bug. A comment `# do not use eval` matches text searches too. Read surrounding context and data flows.

### 45.2. Never paste raw findings into open chat or logs

If source holds real secrets, conduct searches inside authorized environments with redacted output. Never copy `.env` files or sensitive lines into unapproved channels just to request review feedback.

## 46. Supporting tools and their limits

| Category | Example | What it cannot prove alone |
| --- | --- | --- |
| Bash syntax | `bash -n` | Does not prove secrets will not leak. |
| Shell static analysis | ShellCheck (if installed). | Blind to full config/CI trust levels. |
| PowerShell static analysis | PSScriptAnalyzer (if installed). | Blind to real identities and remote permissions. |
| Secret scanning | Pattern/entropy scanners. | Misses custom tokens; produces false positives. |
| Dependency scanning | SBOM/vulnerability checks. | Does not verify PATH resolution/runtime state. |
| Unit tests | Parser/validator tests. | Cannot replace end-to-end privilege tests. |
| Integration tests | CI process/OS-specific tests. | May not reflect production policy/permissions. |
| Runtime audit | Authorized process/file/network telemetry. | Can itself hold sensitive data needing protection. |

**Never reflexively install unapproved tools on production runners.** Use trusted versions/sources, separate privileges, and record results.

## 47. Finding severity and remediation prioritization

A reference rubric:

| Level | Example finding | Suggested action |
| --- | --- | --- |
| **Critical** | Untrusted PR can execute code with production deploy secrets and prod write rights. | Block merge/deploy, fix privilege boundaries, assess exposure. |
| **High** | Root script `source`s config writable by low-trust users; token printed to shared CI logs. | Fix before release, assess exposure scope. |
| **Medium** | Tool resolved via unpinned PATH in sensitive job, or temp file permissions unclear. | Add controls and tests per threat model. |
| **Low** | Inconsistent error messages, confusing comments without security impact. | Improve during maintenance. |
| **Info** | Recommendations to pin runtimes or document precedence. | Log for follow-up. |

This is an **evaluation framework**, not a rigid scoring machine. Actual severity depends on who can modify the source, process privileges, exposure paths, compensating controls, and impact.

### 47.1. Do not inflate every best practice into Critical

A local test script holding no secrets or privileges differs from a root deploy job with production access. Assign severity conditionally with supporting evidence.

## 48. Scenario A: PR enables debug mode and leaks CI tokens

**Context:** a PR test workflow holds an overly broad token and the script accepts `DEBUG=true` from the PR config to turn on xtrace.

**Risk:** a PR author can make the job print credentials or spawn a subprocess to exfiltrate them under the same privileges. Removing `set -x` alone is insufficient if arbitrary PR code still receives the token.

**Remediation:**

1. Separate PR build/test jobs from deploy-secret jobs.
2. Scope down token permissions in test contexts.
3. Supply production credentials strictly in protected deploy stages.
4. Never let PR configs turn on secret tracing.
5. Use dummy tokens in negative tests.
6. If real exposure is suspected, trigger incident response/rotation per policy.

## 49. Scenario B: `sudo -E` + workspace PATH

**Context:** a script invokes a privileged tool by bare name while runner PATH includes an editable build output directory upfront.

**Risk:** executable shadowing/hijacking if the privileged process actually honors that PATH and sudo policy fails to strip risky entries.

**Verify:**

- Effective sudoers environment handling.
- Which executable path resolves, plus owner/permissions.
- PATH directories and ordering.
- Whether callers can modify the selected file/link.
- Whether `BASH_ENV`/module/loader variables apply.

**Fix:** root-owned helper in a trusted path, sanitized environment, input validation, strict sudoers command allowlist, and separated privilege stages.

## 50. Scenario C: `.env` in repo is `source`d as root

**Context:** `config/deploy.env` comes from a PR branch and gets `source`d inside a root shell. A reviewer saw `NAME=value` lines and assumed it was pure data.

**Risk:** dot-sourcing executes shell code; inputs can alter PATH, functions, traps, or run commands depending on contents.

**Fix:**

1. Never source untrusted configs.
2. Parse with a data-only schema parser.
3. Verify ownership/immutability of policy configs read by privileged helpers.
4. Validate known keys and values.
5. Never let config enable shell `eval` or arbitrary executor paths.
6. Test malicious-looking strings strictly as data, never executed as code.

## 51. Scenario D: PowerShell automation reports false success

**Context:** a PowerShell script invokes a native deploy tool with `$ErrorActionPreference='SilentlyContinue'` and `Write-Host "complete"`, never checking `$LASTEXITCODE`.

**Risk:** the native tool can exit 1/3/5 while logs still print `"complete"`; CI treats the deploy as green unless the wrapper propagates status.

**Fix:** capture the code immediately after invocation, map failures to secret-free stderr identifiers, and `exit` nonzero per contract. Test with stub helpers returning varied exit codes. Never enable verbose logs dumping command-line secrets.

## 52. Scenario E: container mounts secrets and loads plugins

**Context:** the main app needs a secret for API calls, yet a workspace-loaded plugin shares the same environment or mounted secrets directory.

**Risk:** the plugin/child receives broader access than needed. Moving the token from env vars into a mounted file **fails** to isolate the plugin if it can still read that file.

**Fix:** separate container/process identities, filesystem permissions, secret access policies, and network rules; grant secrets strictly to components needing them; review plugin code provenance and supply chain.

## 53. Scenario F: wrong config precedence enables production mode

**Context:** the system defaults to `DEPLOY_ENV=dev`, yet an arbitrary repo YAML overrides it to `prod` while CI only verifies the variable is non-empty.

**Risk:** a low-trust config source triggers privileged actions. `prod` is a valid enum value yet **unauthorized** from that origin.

**Fix:** separate validation ("is this a valid value?") from authorization ("is this source allowed to request it?"). Use protected branches/tags/environment approvals or scoped policy tokens; reject overrides from PRs.

## 54. Reporting template for each review finding

An actionable finding report should include:

| Field | What to record |
| --- | --- |
| ID and severity | e.g., `SR-008`, High per explained rubric. |
| File/code snippet | Authorized path and line references; redacted if secrets present. |
| Current behavior | Specific origin → transform → sink flow. |
| Trust boundary | Who controls input, under which privileges the process runs. |
| Impact | Secret leak, injection, privilege escalation, wrong config. |
| Conditions | Which launcher/CI/sudo policies must hold for exploitation. |
| Evidence | Static flow, sandbox test, or policy readback; never print tokens. |
| Proposed fix | Minimal, correctly layered action with owner. |
| Regression test | Case count/assertions for status, stderr, and zero side effects. |
| Residual risk | Risks outside the scope of the fix. |
| Status | Open, mitigated, accepted-with-approval, verified. |

### 54.1. Distinguish inference from observation

Write "`sudo -E` **may** preserve caller PATH if sudoers policy allows; verify effective environment" instead of "`sudo -E` always keeps every variable and the script is definitely hijacked".

Write "`echo` has a code path logging the token in source" instead of claiming the token appeared in production logs without evidence.

## 55. Secrets review checklist

- [ ] Are all secret sources inventoried, not just hardcoded password literals?
- [ ] Do any credentials enter CLI arguments or URL query strings?
- [ ] Does the script print the full environment or process metadata?
- [ ] Are `set -x`, `bash -x`, or PowerShell tracing/transcript debugging active?
- [ ] Can secrets leak into stdout/stderr on failure paths?
- [ ] Do error handlers or logs dump raw configs/exceptions containing secrets?
- [ ] Do temp files, backups, artifacts, or caches retain secrets?
- [ ] Do children or plugins inherit secrets they do not need?
- [ ] Are dummy tokens used to test log leaks and error paths?
- [ ] Are secret manager permissions, TTLs, and rotation controlled?
- [ ] Are suspected real leaks triaged via incident response?
- [ ] Are secrets kept out of issues and chat during review?

## 56. Privileges review checklist

- [ ] Are OS accounts, service identities, and remote/cloud principals known?
- [ ] Does the script already start with root/admin tokens?
- [ ] Which exact commands genuinely need elevated privileges?
- [ ] Is the whole workflow unnecessarily wrapped in `sudo`/UAC?
- [ ] Is `sudo -E` or uncontrolled env inheritance used?
- [ ] Are `sudoers`, CI permissions, and IAM/RBAC reviewed in context?
- [ ] Do privileged helper paths come from trusted sources?
- [ ] Are PATH/module/loader paths writable by lower-privileged actors?
- [ ] Are input paths, file permissions, symlinks, and races evaluated?
- [ ] Are invalid configs rejected before privileged side effects?
- [ ] Are PRs/untrusted code isolated from deploy identities and secrets?
- [ ] Are approvals, rollback, and artifact provenance enforced on deploy?

## 57. Configuration sources review checklist

- [ ] Are all CLI/env/file/profile/CI/secret-manager sources known?
- [ ] Is precedence explicitly documented?
- [ ] Is precedence separated from authorization?
- [ ] Is it clear who can edit each source and which sources are pinned/reviewed?
- [ ] Are `source`, dot-sourcing, `eval`, or `Invoke-Expression` used on configs?
- [ ] Is there a data-only schema with known keys?
- [ ] Are missing, empty, blank, and invalid states governed by explicit policies?
- [ ] Does Boolean `"false"` parse accurately as False?
- [ ] Are invalid enum values rejected instead of falling back silently?
- [ ] Can low-trust sources override sensitive fields?
- [ ] Are path traversal, symlinks, and option injection checked on config values?
- [ ] Is a validated config snapshot created before use?
- [ ] Is effective launcher environment tested across CI/scheduler/SSH/containers?
- [ ] Are Bash/PowerShell/CMD versions and startup flags documented?

## 58. Practice exercises A–Z

### Exercise A — Build a threat model

Diagram `PR config → CI runner → Bash → sudo → helper → logs`. For each edge, identify the principal and data crossing it, then mark the three most critical trust boundaries.

### Exercise B — Identify secrets

Classify: signing key, SHA-256 checksum, access token, deployment hostname, credential URL, test UUID. Separate into secrets, sensitive config, and public data; note which need verification.

### Exercise C — Token exposure paths

A script takes `TOKEN` via argv, passes it to a tool, and runs `echo done`. List at least four places the token can leak even though `echo done` prints nothing sensitive.

### Exercise D — `set -x`

When a script enables xtrace, why does disabling it at the end fail to erase exposed logs? Design a test using `demo-only-NOT-A-SECRET`.

### Exercise E — Environment inheritance

A CI job holds a secret and then launches a build plugin that does not need it. Why can the plugin read the token? Propose a child environment allowlist and an assertion to verify it.

### Exercise F — Secret files

Compare environment secrets against permission-restricted files and secret managers. What trade-offs exist across process access, artifacts, symlinks, and rotation?

### Exercise G — Shell history

Why is prepending a space to a command not a portable security control for tokens? State what actions are needed if a token may have entered history or logs.

### Exercise H — `.env` as data vs code

Explain why `source ./config.env` is code execution. Propose a schema-checked data-only parser and separate low-trust config from production deploy policies.

### Exercise I — Precedence

An app declares CLI > ENV > file > default. ENV sets `OUTPUT_DIR=` and the file sets `OUTPUT_DIR=/tmp/demo`. How might two effective-config policies differ, and how do you test them?

### Exercise J — Authorization differs from validation

`DEPLOY_ENV=prod` is a valid enum value. Why might a request from PR YAML still be rejected? Demonstrate why source authority must be checked alongside value validity.

### Exercise K — Bash quoting

A Bash helper holds `$output_file` with spaces. Compare `tool --out $output_file`, `tool --out "$output_file"`, and an `args` array. Does quoting stop option injection?

### Exercise L — `eval`

Given a script concatenating config strings into `eval`, design a dispatch table of valid actions. Why can a "dangerous character regex filter" never replace removing the second shell parser?

### Exercise M — PATH hijacking

In CI, PATH puts a writable repo folder before trusted binaries. What happens if a privileged step runs a bare tool name? Which path/owner properties must be checked?

### Exercise N — `BASH_ENV` and `PSModulePath`

Through which mechanisms can non-interactive Bash and PowerShell jobs load code? Are `--noprofile --norc` and `-NoProfile` sandboxes?

### Exercise O — `sudo -E`

Why can `sudo -E` neither be assumed to preserve all variables nor strip all variables? Which policies must be inspected, and how should privileged helpers be designed?

### Exercise P — Least privilege

A workflow parses YAML, runs tests, builds artifacts, and writes one system-owned config file. Which step alone might need elevated privilege? Design the stage split.

### Exercise Q — Temp files

A privileged script creates `/tmp/credentials.txt` at a fixed path. Analyze permission, symlink pre-creation, backup, and cleanup risks, and fix using unique temp-file APIs.

### Exercise R — PowerShell secret scope

Distinguish `$env:API_TOKEN`, `$token`, and `PSCredential`. Why does copying a token from the environment into `$token` fail to remove it from child environments?

### Exercise S — SecureString

A review comment states "it uses `SecureString`, so the token is definitely encrypted and cannot leak". Critique this using platform limits and plaintext/argv conversion steps.

### Exercise T — PowerShell dynamic commands

A script interpolates `$env:TARGET` into `Invoke-Expression`. Write an enum-parsing design passing arguments safely to a trusted executable without turning user input into PowerShell code.

### Exercise U — CMD delayed expansion

A batch file passes a secret containing `!` through `cmd /c` with delayed expansion enabled. Why can the payload be corrupted, and how do you avoid CMD string parsing?

### Exercise V — CI PR workflows

Design a pipeline separating secret-free PR tests from protected approval deploys. Define a test verifying PR code never receives privileged tokens.

### Exercise W — Container identity

A container uses a secret mount yet a plugin has permissions to read the same volume. Why does moving secrets from env to file mounts fall short? Propose isolation.

### Exercise X — Git history

A secret was committed and removed in HEAD. Why must rotation and artifact exposure still be assessed? List actions a reviewer without incident authority should not take unilaterally.

### Exercise Y — Classifying severity

Assign conditional severity and list needed evidence for three findings: `set -x` in a local secret-free test, `source`ing a low-privilege writable config as root, and an undocumented default `APP_COLOR=blue`.

### Exercise Z — Capstone review project

You are assigned to review a Bash deploy script and a PowerShell automation script from the same system without production deploy access. Plan how to:

1. Identify launchers, shell/engine versions, UID/Windows tokens, and cloud identities.
2. Map secret sources and sinks across stdout/stderr/argv/env/files/network.
3. Audit tracing, debug logs, CI artifacts, transcripts, and history risks.
4. Document config sources and who can modify each.
5. Verify precedence, missing/empty semantics, and privileged-field authorization.
6. Locate dynamic code execution (`source`, `eval`, `Invoke-Expression`, `sh -c`).
7. Inspect PATH/module/loader paths and executable identities.
8. Inspect sudoers, approval gates, CI token permissions, and process inheritance.
9. Propose a fail-before-side-effects refactor.
10. Use dummy secret markers to build negative leak-free tests.
11. Verify stderr/exit codes and zero privileged calls on invalid config.
12. Produce a report with severity, conditions, redacted evidence, and residual risks.
13. Mark PASS only on executed runtime tests; mark unverified permissions/policies as needing verification.
14. Never rewrite Git history or rotate live credentials without proper incident authorization.

**PASS criteria:** the review traces **data flow from origin to sink, actual privileges at use time, and config source authority**, rather than merely flagging keywords. Every fix is verifiable via secret-free sandbox tests; every suspected exposure is categorized and routed to the right owner.

## 59. Review quick-reference map

| Scenario | Decision question | Remediation |
| --- | --- | --- |
| Token printed to logs | Which stream/trace exposed the token? | Stop logging value; handle exposure per policy. |
| Script needs root | Which exact command needs elevated rights? | Split out a narrowly scoped helper. |
| `.env` from PR | Is this data or shell code? | Parse data-only, restrict authority. |
| `sudo -E` | Which env vars pass under policy? | Allowlist, trusted executable. |
| PowerShell `Invoke-Expression` | Which input became code? | Remove dynamic shell parsing. |
| Workspace-influenced PATH | Which binary resolves? | Trusted paths and permissions. |
| Secret env in CI | Which children inherit it? | Split jobs, scope identities/secrets. |
| Invalid config | Does it fail before side effects? | Validate all inputs before elevation. |
| Empty vs missing | Do defaults mask errors? | Explicit contract and negative tests. |
| Committed secret | Still in history/artifacts? | Incident response, rotation per policy. |
| Job green despite error | Was exit status masked? | Capture native/shell status promptly. |

## 60. Conclusion

A secure script review does not end at valid syntax, adequate quotes, or clean lint checks. Reviewers must **know who controls inputs, whether data enters execution or secret-logging sinks, and what privileges the process holds there**. Only then can you decide whether code needs data-only parsing instead of `source`, removing dynamic shell strings, trimming inherited environments, splitting build from deploy, dropping process privileges, protecting secret files, fixing error handling, or enforcing authorization policies.

This lesson laid out a structured review methodology, unsafe Bash and PowerShell examples alongside bounded refactors, test matrices for secrets/permissions/config, scenarios covering CI, sudo, containers, SSH, temp files, and Git history, plus checklists and A–Z exercises. The goal is producing **an evidence-backed, reproducible test report**, without guessing or overreaching into live systems.

**Outcome:** learners can audit **secrets, privileges, and configuration sources** before approving scripts; trace data flows to logs/argv/env/children/files/network; classify root/admin/cloud identities; distinguish precedence from authorization; inspect `PATH`, `sudo -E`, `BASH_ENV`, PowerShell modules, CI secrets, and config files; propose least-privilege refactors; run dummy-data tests; and document residual risks with evidence without exposing data or touching production.

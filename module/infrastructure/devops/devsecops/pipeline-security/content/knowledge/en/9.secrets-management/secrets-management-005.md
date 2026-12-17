# Risks When Secrets Appear in Environment Variables, Files, and Command Arguments

Secrets in CI/CD pipelines are typically provisioned to jobs to access repositories, registries, cloud platforms, signing systems, or deployment environments. Secrets can be tokens, passwords, private keys, certificates, webhook secrets, connection strings, or other authentication data. Passing a secret into an automated step is necessary in some processes, yet how it is transmitted and stored determines where the secret can be exposed.

Three common locations are environment variables, files, and command-line arguments. Each location carries distinct leak paths. Environment variables can be inherited by child processes and appear in dumps or diagnostic data. Files can be read from workspaces, caches, artifacts, backups, or subsequent jobs. Command arguments can appear in process listings, logs, shell history, or monitoring systems. A CI platform masking a secret string in logs does not eliminate these leak paths.

The goal of this lesson is to design secret provisioning so only the exact process needing it can access it, for the shortest duration, with the smallest permission scope. Consider the secret's path before, during, and after command execution: where the secret comes from, how it is passed, which processes receive it, whether data is copied or written to disk, and what evidence proves the secret was handled safely.

## 1. Mapping Secret Lifecycle and Exposure Surfaces

A secret typically passes through several components before use:

1. An administrator or system provisions the secret in a secret manager.
2. The CI/CD platform retrieves the secret using the job's identity.
3. The workflow passes the secret into the execution environment or a configuration file.
4. Shells, actions, scripts, or build tools receive the secret.
5. Child processes may inherit or copy the secret.
6. Tools may write data to logs, caches, workspaces, dumps, or artifacts.
7. The job ends, yet runners, processes, or temporary files may still persist.
8. The secret is rotated or revoked when no longer needed.

Every step is a potential exposure point. Map the secret's path rather than checking only its initial storage location.

| Location | How Secrets May Appear | Key Risks |
|---|---|---|
| Environment variables | Job or child process environment | Unintended inheritance, dumps, diagnostics, process read permissions |
| Command arguments | Parameters following program names | Process listings, audits, telemetry, execution logs |
| Configuration files | `.env` files, configs, credential files | Workspace exposure, file permissions, backups, caches, artifacts |
| Standard input | Data sent to stdin | Tools or wrappers may record data; intermediate processes may read |
| Pipes or file descriptors | Data streams between processes | Descriptor inheritance, debug output, or unwanted processes |
| Logs and reports | Shell, test, build, or debug output | Direct exposure or after encoding/formatting |
| Caches and artifacts | Files or layers saved for reuse | Secrets outlive jobs and get shared with other jobs |
| Crash dumps and telemetry | Memory snapshots or diagnostic data | Secrets in memory may be written to storage systems |

A secret does not have to be printed verbatim to be exposed. It can be Base64-encoded, split into parts, concatenated into URLs, serialized to JSON, logged in stack traces, or sent to external endpoints. Thus, the primary control is limiting accessibility and preventing sensitive data from entering unnecessary channels.

## 2. Risks of Passing Secrets via Environment Variables

Environment variables are convenient for many tools because applications can read configurations without command parameters. However, the environment is data attached to a process and is commonly inherited by child processes. When a job has multiple steps or runs untrusted scripts, secrets can travel farther than intended.

Key risks:

- **Inheritance by child processes:** scripts invoking other tools can pass the entire environment or portions of it to new processes.
- **Readable by same-privilege processes:** on certain operating systems and configurations, processes with appropriate permissions can read another process's environment.
- **Appearance in dumps:** crash dumps, core dumps, memory snapshots, or diagnostic tools can record environment contents and memory.
- **Debugging and telemetry:** frameworks, actions, or scripts may print environments for troubleshooting.
- **Shared runners:** if jobs are not properly isolated, other processes may access lingering data or resources.
- **Overly broad environment:** secrets declared at the workflow level become available to jobs or steps that do not need them.

Not every platform allows ordinary users to read every process's environment. Read permissions depend on OS, namespaces, containers, users, runners, and isolation mechanisms. However, when untrusted code runs in the same job or under the same execution account, assume it can read the environment provisioned to that job.

### 2.1 Scoping Down the Environment

- Map secrets only into jobs needing them; do not declare at the workflow level if multiple jobs do not need them.
- Inject secrets into the exact step using them when supported by the platform, rather than keeping them across the whole job.
- Separate jobs running untrusted pull request code from jobs holding secrets.
- Use ephemeral runners and isolate by trust level.
- Unset variables from the process environment upon completion if supported by applications and platforms; do not rely on this to wipe all copies in memory.
- Disable or restrict dumps, shell tracing, and debug output on runners handling secrets.
- Do not pass the entire environment to child processes when only a few variables are needed.

Example GitHub Actions configuration illustrating scoping a secret to a single step:

~~~yaml
jobs:
  publish:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Publish package
        env:
          REGISTRY_TOKEN: SECRET_VALUE_FROM_CI
        run: ./scripts/publish.sh
~~~

This example illustrates declaration scope only. In real workflows, values must be referenced from the platform's secret store. Verify the behavior of shells, scripts, and invoked tools. If a script runs subcommands or enables debugging, secrets can still be inherited or written out. The publish job must also have restricted triggers and permissions so untrusted code cannot run this step.

## 3. Environment Variables Are Not a Secret Store

An environment variable name does not make its value secure. A variable may be hidden from UI displays yet still exist inside the process environment.

Distinguish between:

- **Secret storage:** where encrypted values and access controls reside.
- **Secret distribution:** mechanisms delivering secrets to workloads.
- **Secret usage:** processes reading and using values.
- **Process observability:** what the OS, runners, monitoring agents, or other processes can inspect.
- **Post-use retention:** whether secrets remain in memory, dumps, files, or logs after a job ends.

A secret manager solves storage and provisioning, yet does not automatically protect everywhere a secret goes after delivery. If a secret manager injects values into a job's environment, inheritance, dump, and debug risks still require mitigation.

Do not treat environment variables as the default secret-passing mechanism for every tool. Choose mechanisms per tool capabilities: credential helpers, sockets, file descriptors, stdin, or secret mounts can constrain scope better in certain cases. Regardless of mechanism, verify whether wrappers or tools copy data to logs, files, or child processes.

## 4. Risks of Passing Secrets via Command-Line Arguments

Command-line arguments are easy to write and inspect, yet placing secrets directly after a program name can expose them across many channels.

Insecure example:

~~~bash
deploy-tool login --token "$DEPLOY_TOKEN"
~~~

Depending on the OS and configuration, arguments may appear in:

- Process listings, such as tools displaying running command lines.
- OS or container runtime process management tables.
- Logs of runners, monitoring agents, EDRs, or command auditing tools.
- Shell tracing or debug output.
- Shell history if commands are entered directly or recorded.
- Error reports, crash reports, or application telemetry.
- Task management or orchestration systems recording raw command lines.

Even though the shell expands variables before executing the program, the target process typically receives the expanded value in `argv`. Therefore, putting the token inside quotes does not remove it from the argument list. Using a shell variable avoids hardcoding in source code, yet does not resolve passing the secret through `argv`.

### 4.1 Safer Passing Methods

Prefer mechanisms supported by the tool in an appropriate order:

- Use credential helpers or workload identity login so the tool fetches credentials itself.
- Use stdin if the tool reads secrets from standard input without logging the contents.
- Use file descriptors or access-restricted sockets if supported by the tool.
- Use mounted secret files with restricted read permissions if the tool strictly requires a file path.
- Use environment variables only for the necessary process, after evaluating inheritance and process visibility.
- Use `argv` only for non-sensitive data or when the tool has clearly verified protection mechanisms.

Example passing via stdin, if supported by the tool:

~~~bash
printf '%s' "$DEPLOY_TOKEN" | deploy-tool login --token-stdin
~~~

This is an illustrative pattern only; option names depend on the tool. Verify that the tool reads from stdin without recording data to logs, temporary files, or telemetry. Do not mechanically swap token options for stdin options if the tool does not support them.

If a tool supports no safer passing mechanism, evaluate vendor-supported wrappers or credential helpers. Do not build custom complex wrappers without testing logging, process, and file behavior.

## 5. Risks of Storing Secrets in Files

Some tools only accept credentials from configuration files or key files. Files may be necessary, yet if placed in shared workspaces or default paths, they can be collected alongside source code, caches, or artifacts.

Risks include:

- Files created in repositories or build directories and accidentally committed.
- Files packaged into artifacts, container images, or archives.
- Files put into caches for reuse across jobs.
- Files with broad read permissions allowing other processes access.
- Files persisting after job completion or runner reuse.
- Files copied to backups, snapshots, or synchronization systems.
- Temporary files monitored by antivirus, indexing, or diagnostic tools.
- Symlinks or path traversal causing files to be written to unintended locations.
- Crash dumps or logs containing file contents when tools throw errors.

Do not place secret files under source directories whenever avoidable. If unavoidable, use a job-private temporary directory outside upload or cache regions, and ensure read permissions apply strictly to the executing user.

## 6. File Permissions, Temporary Directories, and Secret File Lifecycle

When a tool requires a file, manage both file permissions and parent directory permissions. Tight file permissions are insufficient if other users can replace the directory, create symlinks, or list files.

Measures:

1. Create files inside a job-private temporary directory or platform-managed secret mount.
2. Create the directory with permissions accessible only to the job's user.
3. Set minimal file permissions, e.g., owner read-only.
4. Create files in ways that avoid race conditions; prefer secure file creation APIs over predictable names followed by writes.
5. Do not use fixed filenames in shared directories if multiple jobs can run concurrently.
6. Avoid following untrusted symlinks when writing secret files.
7. Do not upload temporary directories, caches, or workspaces containing secrets.
8. Clean up files on completion, handling error, timeout, and cancel paths.
9. Destroy runners or temporary volumes after jobs if the environment may hold sensitive data.
10. Inspect logs, artifacts, and caches to confirm files were not copied elsewhere.

Example on Unix systems:

~~~bash
umask 077
secret_file="$(mktemp)"
trap 'rm -f "$secret_file"' EXIT
printf '%s' "$DEPLOY_KEY" > "$secret_file"
chmod 600 "$secret_file"
deploy-tool --key-file "$secret_file"
~~~

This example reduces the chance of other users reading the file while the job runs and removes the filename when the shell exits. It does not guarantee data is physically wiped from SSDs, snapshots, or backups; nor does it protect if another process runs as the same user or if the file was already copied. For sensitive data, prefer platform-managed secret mounts or ephemeral volumes combined with isolated runners and no caching.

On Windows, use ACLs to restrict file read permissions to the job's identity, create files in a private temporary directory, and clean up inside `finally` blocks or equivalent cleanup mechanisms. Deleting files with standard commands does not guarantee physical erasure from all copies or snapshots.

## 7. Keeping Secrets Out of Docker Build Contexts and Image Layers

Container builds create additional exposure surfaces. If secrets are placed in build contexts, `COPY`, `ARG`, `ENV`, or commands inside a Dockerfile, they can be saved in layers, image metadata, build logs, or caches.

Avoid patterns like:

~~~dockerfile
ARG REGISTRY_TOKEN
ENV REGISTRY_TOKEN=$REGISTRY_TOKEN
COPY .env /app/.env
RUN deploy-tool login --token "$REGISTRY_TOKEN"
~~~

Risks:

- `ARG` or `ENV` can appear in image metadata or configuration depending on the build method.
- `COPY` writes the secret file into a layer; deleting the file in a subsequent layer does not remove data from earlier layers.
- Build logs can print values or expanded commands.
- Build caches can retain data from steps holding secrets.
- Images pushed to registries can distribute secrets to anyone pulling the images.
- Contexts containing unnecessary files can send secrets to builders.

Prefer dedicated build secret mounts, such as BuildKit secret mounts when supported by the platform. Secrets are mounted only into the required step and do not become part of resulting layers. Verify build commands do not copy secrets into outputs or logs.

Illustrative example:

~~~dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=registry_token \
    deploy-tool login --token-file /run/secrets/registry_token
~~~

Build configurations must pass secrets through the builder's secret mount mechanism and ensure tools read the file without packaging it into outputs. Syntax and support depend on builder versions. Inspect final images, layers, build caches, and logs after building.

Use `.dockerignore` or equivalent mechanisms to exclude secret files from build contexts, but do not treat it as the sole safeguard. If a file already entered a context or layer, assess exposure potential and treat the credential as compromised.

## 8. Risks from Shells, Quoting, and Variable Expansion

Shells expand variables, interpret special characters, and pass data to child processes. Mistakes in quoting or string handling can cause secrets to appear in commands, logs, or files.

Situations to avoid:

- Enabling trace modes such as `set -x` causing the shell to print commands after variable expansion.
- Using `echo` or `Write-Output` to inspect secrets.
- Using `eval` on strings containing secrets or untrusted inputs.
- Concatenating secrets into URLs, query strings, or command arguments.
- Putting secrets into command substitutions and logging the results.
- Dumping entire environments or configs during error handling.
- Using shared shell scripts callable by untrusted jobs.
- Passing secrets via global variables or unscoped config files.

Insecure shell example:

~~~bash
set -x
curl -H "Authorization: Bearer $API_TOKEN" https://service.example/api
~~~

Even though the header is quoted, tracing can print the command after variable expansion. Disable tracing around secret usage and avoid enabling global debugging in jobs holding credentials.

PowerShell has similar channels: transcripts, verbose/debug output, exception messages, command history, and module logs. Do not write secrets to the output pipeline or transcripts. Control logging options and error handling according to the actual execution environment.

## 9. Log Masking Is Not a Security Boundary

CI/CD platforms commonly support masking registered secret values from logs. This feature helps reduce accidental leaks, yet cannot replace access controls.

Common limitations:

- Masking recognizes only registered values or representations known to the platform.
- Values that are encoded, concatenated, split, or transformed may not be masked.
- Secrets can appear in artifact files, caches, telemetry, or process listings without passing through log filters.
- A malicious process can send secrets over the network or encrypt them before outputting.
- Secrets can be logged in exceptions, crash dumps, or external tool logs.
- Masking does not revoke an already-exposed credential.

Do not use masking as a rationale to grant secrets to jobs running untrusted code. Safe principles:

- Never intentionally print secrets, even for debugging.
- Do not place secrets in job names, annotations, outputs, summaries, or artifact names.
- Do not store secrets in structured logs or test reports.
- Disable shell tracing and debug modes when handling credentials.
- Use mock data in tests and verify masking separately.
- If a secret appears in logs, treat it as exposed and perform revoke/rotate.

## 10. Leak Channels Outside Primary Logs

A secret review must examine multiple places where pipelines or runners store information:

| Channel | Why It May Contain Secrets | Control |
|---|---|---|
| Process table | `argv` and certain process details may be observable | Do not pass secrets via `argv`; isolate users/processes |
| Shell history | Commands entered or recorded | Do not enter secrets directly; disable history during appropriate tasks |
| Runner diagnostics | Environments, commands, and outputs captured during debug | Restrict debugging, protect logs, and purge sensitive data |
| Crash/core dumps | Process memory may contain secrets | Restrict dumps, protect dumps, and limit retention |
| Workspace | Temporary configs or credential files | Private directories, restricted permissions, cleanup |
| Cache | Files or directories saved for reuse | Exclude secrets from caches; partition caches by trust boundary |
| Artifacts | Secret files packaged with outputs | Allowlist files to publish, scan artifacts |
| Container layers | Secrets written in layers or metadata | Secret mounts, context exclusions, layer/cache inspection |
| Test reports | Test frameworks logging requests, configs, or exceptions | Redact sensitive data and use mock fixtures |
| Telemetry/EDR | Command lines or environments collected | Configure minimal collection and control access |
| Backups/snapshots | Workspaces or volumes backed up | Do not store secrets on persistent volumes; manage retention |
| Clipboard or terminal transcripts | Operators copying and recording commands | Avoid manual secret handling; use secret managers |

Not every channel exists on every runner. Determine actual policies of the OS, agents, CI provider, and endpoint security tools.

## 11. Separating Jobs and Processes by Trust Level

If one job runs both untrusted code and steps using secrets, untrusted code can attempt to read secrets from the environment, files, processes, or workspace. An effective risk reduction is separating stages with different trust levels.

A reference model:

- Pull request check job: no release secrets, read-only tokens, ephemeral runners.
- Build job from protected branches: read access to source and dependencies; outputs bound to commit SHAs.
- Publish job: receives only necessary registry credentials after security gates pass.
- Deploy job: receives dedicated workload identity after artifacts are verified and approvals completed.
- Signing job: uses a signing service or KMS/HSM with signing permissions restricted by artifact and workflow.

Do not share environments, workspaces, caches, or writable volumes between untrusted jobs and high-privilege jobs. If outputs must be passed, pass only identified and verified artifacts; do not pass entire working directories that might hold secrets.

Within the same job, scope secrets to the step using them. Separate privileged scripts from dependency installation or test execution steps controlled by source code. If a build tool executes hooks or plugins itself, treat it as code capable of reading any credential accessible to that process.

## 12. Handling Secrets in Tools and Subsystems

Many tools have their own credential mechanisms. Read documentation and verify behavior instead of assuming every option is safe.

| Tool or Task Type | Preferred Secret Input | What to Verify |
|---|---|---|
| Git | Credential helper or per-job short-lived token | Do not write tokens into remote URLs or workspace config files |
| Cloud CLI | OIDC/workload identity or credential process | Tokens are not saved in long-lived profiles or caches |
| Container registry | Credential helper or stdin if supported | Auth configs are not written to artifacts or caches |
| Package manager | Temporary secret config or credential provider | Do not commit config files, do not print debug |
| SSH | Agent/socket or temporary key file with strict ACLs | Agent sockets are not shared; private keys stay out of workspaces |
| Database migration | Secret mount or per-process environment | Connection strings do not appear in `argv` or exceptions |
| Signing tool | KMS/HSM or signing service | Private keys are not exported to runners |
| Deployment CLI | OIDC and short-lived session credentials | Do not pass tokens directly on the command line |

If a tool only accepts secrets via arguments, check for supported stdin, file, or credential helper modes. If none exist, evaluate `argv` risks on actual runners, restrict process access permissions, lifetime, and logs. Record exceptions with compensating controls rather than accepting by default.

## 13. Detecting Secrets in Source, Workspaces, Logs, and Artifacts

Detection must cover both source code and data generated during the pipeline. A secret may be absent from Git yet appear in build files or reports.

Verification layers:

- Secret scanning before merge and periodically across repository history.
- Post-build workspace checks using appropriate patterns or scanners.
- Scanning artifacts and container images before publishing.
- Checking logs, test reports, and tool outputs via processes that do not further expose secrets.
- Scanning container configs and build contexts to detect secret files.
- Monitoring secret managers and credential inventories to spot ownerless or expired tokens.
- Using harmless canary credentials to detect access or exfiltration where appropriate.
- Inspecting caches and temporary directories in runner security testing.

Scanners can produce false positives and miss transformed secret forms. Thus, establish verification workflows, revoke real credentials when necessary, and record where copies appeared. Do not put secret values into tickets; use fingerprints or secret IDs.

## 14. Designing Policies per Secret Passing Location

Use the following matrix when reviewing workflows:

| Passing Location | When Acceptable | Mandatory Controls |
|---|---|---|
| Single-step environment | Tool requires env vars and job is trusted | Narrow step scope, no untrusted code, tracing off, restrict child processes |
| Whole-job environment | Multiple steps truly need the same secret | Prove all steps are trusted; do not share job with untrusted tests or scripts |
| Command-line argument | No alternative exists and runner/processes are controlled | Evaluate process visibility, avoid logs/history, very short TTL, documented exception |
| Temporary file | Tool only accepts files or needs file config | Private directory, minimal ACLs/permissions, no cache/artifact, cleanup and ephemeral runners |
| Secret mount | Platform/builder supports controlled mounts | Mount only in needed step, do not copy to outputs, inspect layers/caches |
| Standard input | Tool supports reading secrets from stdin | Verify tool does not log or save input, prevent outside processes from reading pipe |
| Workload identity | Target service supports federation | Narrow trust policy, exact audience, minimal TTL and role |

If a location can be accessed by untrusted code, secrets should not be provisioned there. Change the architecture or split jobs before opening permissions.

## 15. Responding When Secrets Appear in argv, Environments, or Files

When a secret is discovered in an unauthorized place, treat the credential as potentially compromised. Merely deleting a log line or file does not ensure no other copies exist.

Reference procedure:

1. **Identify the secret:** determine secret ID, credential type, issuer, owner, scope, and possible exposure time.
2. **Identify the channel:** environment, `argv`, workspace, temporary file, cache, artifact, log, dump, or telemetry.
3. **Preserve evidence:** record run ID, process, file path, artifact digest, log location, and timestamp; do not copy the secret value.
4. **Containment:** revoke tokens/keys, disable principals, or restrict permissions at the issuer/resource server.
5. **Stop continued exposure:** disable debugging, stop jobs, isolate runners, or prevent artifact/cache uploads.
6. **Locate copies:** inspect workspaces, caches, artifacts, image layers, logs, reports, dumps, backups, and telemetry systems.
7. **Replace credential:** issue a new credential with narrower permissions and update verified consumers.
8. **Inspect abnormal usage:** check repository, registry, cloud, and target service audits.
9. **Verify remediation:** confirm old credentials are rejected; confirm copies were handled per policy.
10. **Prevent recurrence:** fix workflows, scripts, runners, or passing mechanisms; add tests and scanners.

If a secret appeared in Git history or distributed artifacts, deleting current copies is insufficient. The credential must be revoked or rotated, and copies handled under retention, backup, and incident response policies.

## 16. Testing and Verification Evidence

Secure designs must be tested in representative environments. Use low-privilege test credentials, not production secrets, to test leak channels.

Suggested test matrix:

| Case | Expected Result |
|---|---|
| Job not needing secret | Environment and files do not contain that secret |
| Pull request job from fork | Receives no release secrets or cloud credentials |
| Step using secret | Only the required step receives the value |
| Shell tracing/debug enabled by mistake | Policy or configuration checks detect and block |
| Secret passed via `argv` | Scanner/policy detects; design replaced with safer mechanism |
| Secret file created | Read permissions restricted, outside uploaded workspaces |
| Job canceled or timed out | Cleanup invoked; ephemeral runner destroyed |
| Cache created | Contains no secret files or variables |
| Artifact published | Contains no credentials or secret config files |
| Container image built | No secrets in layers, configs, or metadata |
| Test credential appears in logs | Alerts and revocation workflows trigger |
| Old secret revoked | Resource server rejects old credential |
| Runner reused | No processes, files, or data remain from previous job |

Evidence can include workflow permissions, secret mapping configs, runner images, file ACLs/permissions, artifact scan results, audit logs, old-credential rejection tests, and confirmation that caches contain no secrets. Evidence must link to run IDs and commit SHAs for auditability.

Do not prove safety by printing real secrets to logs to check whether masking works. Use dummy secrets or harmless canaries to test masking and detection mechanisms.

## 17. Secret Risk Management Metrics

Metrics to track:

- Percentage of untrusted jobs receiving no secrets.
- Percentage of secrets mapped only to the required job or step.
- Number of workflows using shell tracing, PowerShell transcripts, or debug mode in credential-bearing regions.
- Number of secrets appearing in `argv` per configuration checks.
- Number of secret files created in workspaces or uploadable directories.
- Percentage of ephemeral runners with post-job cleanup.
- Number of artifacts/caches detected containing sensitive files.
- Time from secret exposure detection to revocation.
- Percentage of old credentials rejected after revocation.
- Number of undocumented or expiration-less exceptions for passing secrets via `argv` or files.
- Percentage of workflows tested for cleanup on cancellation/timeout.

Metrics must be evaluated alongside evidence quality. Do not optimize for low detection counts by turning off scanners or skipping data regions. A sound process may detect many issues initially, then trend downward as secret-passing architecture improves.

## 18. Common Mistakes

- **Assuming environments are safe because they are hidden in the UI:** child processes or dumps can still contain secrets.
- **Putting tokens directly in `argv`:** exposes them via process listings, telemetry, or execution logs.
- **Using secret files in the workspace:** files get swept into caches, artifacts, or backups.
- **Deleting secrets in later Dockerfile layers:** data can still persist in earlier layers.
- **Trusting log masking:** ignores non-log leak paths or transformed secret forms.
- **Enabling shell tracing in release jobs:** expanded commands can contain secret values.
- **Provisioning secrets at the workflow level:** unrelated jobs or untrusted code may access them.
- **Sharing runners and workspaces:** residual data from prior jobs can be read by later jobs.
- **Deleting files only on success:** failure, cancellation, or timeout paths skip cleanup.
- **Not checking third-party tools:** CLIs, actions, or test frameworks can log configs and credentials.
- **Deleting copies without revoking:** tokens remain valid at target systems.
- **Not inspecting artifacts and caches:** secrets have already left the runner undetected.

## 19. Criteria for Completing a Secret Protection Cycle

A workflow can be considered to handle secrets in a controlled manner when:

1. Every secret has a clear owner, purpose, scope, and issuing source.
2. Secrets are provisioned only to necessary jobs and steps.
3. Jobs processing untrusted code receive no sensitive credentials.
4. Passing via environment, `argv`, files, stdin, or mounts is selected according to tool capability and actual risk.
5. No secrets appear in command lines, shell history, debug logs, or unprotected telemetry.
6. Secret files have minimal permissions, stay outside upload/cache regions, and are cleaned up upon completion.
7. Container builds keep secrets out of contexts, layers, image metadata, and caches.
8. Runners are isolated and handle cancellation, timeout, and crashes.
9. Log masking is only a supplementary layer; access permissions and exfiltration paths are controlled separately.
10. Artifacts, caches, reports, and dumps are inspected per policy.
11. Revoke/rotate runbooks and evidence of old-credential rejection exist.
12. Positive/negative tests demonstrate secrets do not appear in unauthorized locations.

If a risky passing method cannot yet be eliminated, document the tool, justification, scope, compensating controls, owner, and review date. Never mark a risk resolved solely because the value is masked in logs.

## 20. Frameworks and References

The following resources support designing and reviewing secret-passing practices:

- **OWASP Secrets Management Cheat Sheet:** principles for storing, provisioning, using, rotating, and revoking secrets.
- **OWASP CI/CD Security Cheat Sheet:** risks and mitigations for pipelines, runners, and credentials.
- **GitHub Actions – Secure use reference:** guidance on protecting secrets, tokens, workflows, and inputs.
- **GitHub Actions – Using secrets in GitHub Actions:** referencing secrets and limitations around log masking.
- **Docker Build documentation – Build secrets:** mechanisms to pass secrets safely into build steps without putting secrets into image layers.
- **NIST SP 800-53 Rev. 5:** controls for authenticator protection, access control, auditing, and monitoring.
- **CIS Controls:** practices for account management, access control, and data protection.

Specific behavior of environments, process listings, file permissions, dumps, and secret mounts depends on the OS, runner, container runtime, and CI/CD provider. Check current documentation and test on representative runners. The goal is ensuring secrets appear only within the required process scope and duration, without entering logs, artifacts, caches, or unintended retention channels.

# Preventing Secrets from Appearing in Commands, Logs, and Test Results

A deployment can succeed yet still expose credentials if a script prints environment variables, a shell enables debug tracing, a tool logs full requests, or a test embeds a token inside an assertion failure message. Secrets frequently surface in places intended strictly for diagnostics: command lines, terminal histories, CI/CD logs, temporary files, screenshots, test reports, and pipeline artifacts.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, secret protection is integral to deployment workflows. Credentials must be issued just in time, to the right workload, with least privilege and appropriate lifetimes. Scripts, tools, and tests must consume secrets without emitting secret values into output. If any leak is suspected, treat the secret as compromised, revoke or rotate it, and inspect everywhere the data was stored.

This lesson focuses on preventing secrets from appearing in commands, logs, and test outputs, while covering safer secret passing, output controls, artifact protection, and incident handling.

## 1. What is a secret and why must it be protected?

A secret is confidential information not meant for broad visibility that can be used to authenticate, authorize, or decrypt data. Examples include:

- Passwords and database connection credentials.
- API keys, access tokens, refresh tokens, and OAuth client secrets.
- Private keys, signing keys, and certificate key material.
- Registry credentials and package repository tokens.
- Cloud access keys, service account keys, and CI runner credentials.
- Encryption keys, webhook signing secrets, and recovery codes.
- Credentials for administrative accounts or third-party systems.

An exposed secret can enable unauthorized access, reading or altering data, publishing forged artifacts, modifying production configuration, or lateral movement into other systems.

### Distinguishing secrets from ordinary configuration

Some configuration values are non-secret, such as service names, regions, or timeouts. Values like passwords, tokens, and private keys must be governed under secret policy.

Do not mark every config field as a secret unnecessarily, as that adds operational friction. Equally, never assume a value is safe simply because it is labeled "config." Connection strings may embed usernames and passwords; URLs may embed tokens; headers or query parameters may carry credentials.

### Classifying by impact scope

Secrets can be classified by privilege scope:

- **Low-scope credential:** accesses a single test service or sandbox environment.
- **Production workload credential:** lets an application access production data.
- **Deployment credential:** allows altering infrastructure, images, or configuration.
- **Privileged credential:** holds broad admin rights or artifact signing/publishing authority.

The broader the permissions, longer the lifetime, or harder the revocation, the stricter the protection required. Avoid sharing one credential across multiple services and environments.

## 2. Channels where secrets can leak

Secrets do not leak only when someone explicitly prints them. Shells, process managers, loggers, test frameworks, and artifact archivers can capture them automatically.

| Surface | Common leak vector | Control measure |
|---|---|---|
| Command line | Passing passwords/tokens as arguments | Use workload identity, stdin, or protected credential files |
| Shell history | Typing literal secrets into commands | Never enter secret literals on command lines |
| Debug trace | `set -x`, verbose flags, or transcripts printing variables | Disable tracing in sensitive sections and limit debug output |
| Environment | Printing entire environment or process dumps | Supply only required variables; never dump env |
| CI logs | Echoing secrets or tools logging requests/headers | Combine masking with source-level redaction |
| Test output | Assertions, snapshots, or fixtures containing tokens | Use fake credentials and sanitizers |
| Temporary files | Writing secrets to broadly readable files | Use secret mounts/restricted file permissions and cleanup |
| Crash dumps | Memory/process dumps holding credentials | Control dump creation, access permissions, and retention |
| Artifacts | Packaging `.env`, configs, or test reports with secrets | Exclude sensitive files and scan artifacts |
| Screenshots/recordings | Capturing terminals or dashboards showing secrets | Mask UIs and review before sharing |

### Secrets can outlive command execution

CI logs, build artifacts, test reports, caches, shell histories, and backups can persist for days or months. Deleting a log line in a web UI does not necessarily remove copies in archives, exports, or downstream systems.

Prevent secrets from entering output at the source, and maintain an incident procedure whenever external recording is suspected.

## 3. Never pass secrets in command-line arguments

Many operating systems permit sufficiently privileged users to inspect process command lines. Monitoring tools, process listings, crash reports, and execution logs also record arguments.

Examples to avoid:

~~~bash
deploy-tool --password "$DEPLOY_PASSWORD"
curl --header "Authorization: Bearer $API_TOKEN" https://api.example.test
~~~

Even when a variable originates from a secret manager, once the shell expands it into an argument, the raw value appears on the process command line. Never assume using a variable instead of a literal keeps arguments confidential.

### Prefer non-argument secret mechanisms

In order of preference, depending on tool support:

1. Workload identity or integrated credential provider, requiring no passed secret.
2. SDK fetching short-lived credentials directly from the identity provider.
3. Reading from standard input (`stdin`) if supported by the tool.
4. Credential file mounted or created with restricted permissions.
5. Environment variable when the tool supports no alternative and the runtime environment is hardened.

For example, Docker supports reading passwords via stdin:

~~~bash
printf '%s' "$REGISTRY_PASSWORD" |
  docker login registry.example.com --username "$REGISTRY_USERNAME" --password-stdin
~~~

Here the password flows via stdin rather than an argument. Ensure shell tracing is disabled around this block, pipe contents are never logged, and the variable is supplied only to jobs needing registry login.

Not every CLI supports stdin. Use the tool's official authentication mechanism rather than writing a custom wrapper that might inadvertently log the secret.

## 4. Never enter literal secrets into shell history

Shells commonly persist commands to history files or terminal session logs. Typing a token directly into a command can leave that token behind long after the terminal closes.

Avoid:

~~~bash
deploy-tool --token "secret-value"
export API_TOKEN="secret-value"
~~~

Command history, terminal recordings, and clipboard history can all retain the string.

Instead:

- Fetch secrets from a secret manager or workload identity.
- Use secure prompts only when interactive input is genuinely required.
- Keep literal secrets out of scripts, Makefiles, task definitions, and pipeline YAML.
- Never pass secrets in URL query strings.
- Never paste secrets into tickets, chat messages, or commits.
- Use short-lived, revocable credentials.

If manual entry is unavoidable, use non-echoing prompts or approved credential helpers. Never assume deleting history afterward removes every copy.

## 5. Debug tracing and verbose output

Debug traces aid troubleshooting yet often print each command after shell variable expansion.

In Bash, **`set -x`** displays commands and expanded arguments before execution. If a variable holding a token is expanded into an argument, the trace prints the token into the log.

Example to avoid:

~~~bash
set -x
deploy-tool --token "$DEPLOY_TOKEN"
set +x
~~~

### Disable tracing in sensitive sections

If a script needs tracing for non-sensitive steps, disable it before accessing secrets and re-enable it only after sensitive values leave context:

~~~bash
set +x
# Read credential and perform authenticated operation here.
# Do not print the credential or the expanded command.
set -x
~~~

This is strictly illustrative. If the shell launches with `xtrace` enabled externally or the runner captures all I/O, harden that execution layer too. Better yet, design commands that avoid secrets in arguments altogether rather than relying on remembering trace toggles.

### Tool verbose modes

Flags such as **`--verbose`**, **`--debug`**, **`--trace`**, **`--dump-headers`**, or **`--show-config`** can print request headers, bodies, connection strings, and responses holding sensitive data.

Before enabling debug flags:

- Read tool documentation on what gets logged.
- Use test environments and dummy credentials whenever possible.
- Redact sensitive headers and fields in loggers.
- Bound debug duration and scope.
- Never turn on global verbose logging in production.
- Inspect logs before sharing.

Do not immediately enable debug mode just because a command fails. Start with error codes, correlation IDs, and redacted logs.

## 6. Environment variables: useful, yet not a secret vault

Some tools accept credentials solely via environment variables. While this usually keeps secrets out of command-line arguments, environment variables carry risks:

- Child processes may inherit variables.
- Scripts may dump the entire environment.
- Crash dumps or diagnostic bundles may capture process environments.
- Runners or plugins may print environments in debug mode.
- Other sufficiently privileged processes may read process environment data.
- Values may persist in shell sessions or configuration files.

When environment variables are necessary:

- Scope them strictly to the step needing them.
- Use the narrowest job/step scope supported by CI.
- Never export globally across the entire pipeline.
- Avoid running `env`, `printenv`, `Get-ChildItem Env:`, or equivalent dumps in sensitive contexts.
- Avoid passing variables to child processes that do not need credentials.
- Unset or clear variables once finished where appropriate.
- Run isolated runners with restricted process inspection rights.

An environment variable is a transport mechanism, not a secret manager.

## 7. Using secret managers and workload identities

Secret managers store, distribute, enforce access control on, and rotate secrets. Workload identities let workloads prove their identity to obtain credentials without storing long-lived keys inside repositories or pipelines.

### Secret managers

A secret management system should support:

- Encryption at rest and in transit.
- Access control per workload, service, and environment.
- Auditing who or which workload read each secret.
- Versioning and rotation.
- Credential revocation or invalidation.
- TTL policies and secret leases where supported.
- Separation between secret administration and secret consumption.

Applications should read only the secrets they require. An invoice worker does not need access to deployment pipeline credentials or database admin passwords.

### Workload identity

Instead of storing cloud access keys in CI, runners use platform-issued identities to obtain short-lived tokens for specific operations.

Benefits:

- Fewer long-lived secrets stored.
- Credentials bound to identities and policies.
- Short token lifetimes.
- Straightforward auditing and access revocation.
- Scoping by repository, branch, environment, or workload.

Configure trust policies accurately. If every branch's identity can obtain production permissions, adopting workload identity has not reduced risk.

### Secret references in configuration

Deployment configurations should reference secret names/versions or external secret resources rather than embedding values:

~~~yaml
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-api-db
        key: password
~~~

This example references a Kubernetes Secret. While no secret value appears in the manifest, you must still protect Kubernetes Secrets via RBAC, encryption at rest, and cluster read restrictions. Base64 encoding is not encryption.

With GitOps, use external secret controllers to sync from a secret manager. If storing encrypted secrets in Git via tools like SOPS, protect decryption keys and restrict who/what can decrypt in CI or clusters.

## 8. Protecting secret files and temporary files

Some tools only accept credentials via files. Secret files must be created with tight permissions and kept outside directories automatically uploaded as artifacts or workspaces.

Core principles:

- Create files in protected temporary directories.
- Restrict permissions to owner read/write only, such as `umask 077` on Unix.
- Avoid predictable filenames in shared directories.
- Never commit or cache credential files.
- Keep secret files out of Docker build contexts.
- Remove files on exit using cleanup traps or `finally` blocks.
- Account for backups, snapshots, and forensic collections.

Illustrative Bash temporary-file pattern:

~~~bash
umask 077
credential_file="$(mktemp)"
cleanup() {
  rm -f -- "$credential_file"
}
trap cleanup EXIT

# Write credential only if the consuming tool requires a file.
# Keep the value out of command arguments and logs.
secret-provider read --output-file "$credential_file"
secure-tool --credential-file "$credential_file"
~~~

Verify that `secret-provider` writes directly to the file without echoing values to stdout/stderr. Never run `cat` on a secret file to verify its contents. Deleting files is essential hygiene, yet on SSDs, filesystem snapshots, or volume journals, unlinking does not guarantee immediate physical erasure; storage encryption and access controls remain vital.

### Never bake secrets into images

Dockerfiles and build scripts must never `COPY` `.env` files, private keys, or credentials into images. Deleting a file in a later layer does not remove it from earlier layers.

Use your builder's build-secret mechanism when builds need credentials, ensuring secrets never land in layers, caches, build logs, or package outputs. Supply runtime secrets at container startup via secret managers, mounted volumes, or identity providers.

## 9. Preventing secrets in CI/CD logs

CI/CD systems retain per-step logs and frequently allow broad team viewing or downloads. One log line containing a token expands access far beyond operations owners.

### Never print sensitive values

Avoid commands such as:

~~~bash
echo "$API_TOKEN"
printf '%s\n' "$DATABASE_URL"
env
printenv
set
~~~

In PowerShell, avoid dumping full environments or credential objects:

~~~powershell
Get-ChildItem Env:
$PSBoundParameters
$credential
~~~

Do not log whole objects if properties contain tokens, passwords, or connection strings. Select only safe fields to log.

### Masking is not a standalone defense

CI platforms can mask registered secrets, yet masking has limits:

- Encoded or transformed values may go unrecognized.
- Secrets split across multiple lines may bypass masking.
- Substrings or concatenated outputs may slip through.
- Child tool output may flush before masking runs.
- Unregistered secrets appear in plaintext.

Never intentionally print a secret expecting CI masking to hide it. Masking is a secondary safety net; apply redaction at the source and design logs to exclude secrets altogether.

### Restrict log read access

- Grant log-viewing rights only to groups needing them.
- Restrict downloads of artifacts and test reports.
- Enforce appropriate retention windows.
- Protect downstream log exports and integrations.
- Audit access to sensitive logs.
- Separate production logs from non-production logs if policy requires.

## 10. Source-level redaction and safe log structure

Loggers should strip or mask sensitive data before emitting output rather than waiting for centralized log collectors to scrub tokens downstream.

### Fields requiring redaction

Depending on the application, sensitive fields typically include:

- `Authorization`, `Cookie`, and `Set-Cookie` headers.
- `password`, `secret`, `token`, `api_key`, and `private_key`.
- Database connection strings.
- Query parameters carrying credentials.
- Request/response bodies holding personal or payment data.
- Cloud metadata tokens.
- Client secrets and signed URLs.
- Session IDs and refresh tokens.

Do not rely strictly on field names. Secrets can appear inside `url`, `message`, `error`, or `details` strings.

### Safe log allowlisting

Prefer explicitly allowlisting safe fields rather than logging entire objects and trying to strip sensitive keys.

Example:

~~~json
{
  "event": "deployment_step_failed",
  "service": "orders-api",
  "environment": "staging",
  "release_id": "rel-2026-12-02-014",
  "step": "smoke_test",
  "error_code": "HTTP_503",
  "correlation_id": "c-7f21",
  "duration_ms": 1840
}
~~~

This log supplies sufficient data to trace the failing step without exposing tokens, headers, or request bodies. Correlation IDs should be random or non-sensitive identifiers rather than encoded personal data.

### Redaction requires testing

Write logger unit tests confirming secret formats do not appear in output:

- Secrets in headers.
- Secrets in URL query strings.
- Secrets inside nested objects.
- Secrets embedded in exception messages.
- Secrets in varied formats or encodings.
- Secrets split across lines where multiline logging is supported.

Verify application logs, proxies, test runners, and CI wrappers alike. Redaction in one layer will not protect logs emitted independently by another tool.

## 11. Secrets in tests, assertions, and snapshots

Tests can inadvertently turn secrets into persistent outputs. An assertion diffing a full response may print tokens in both expected and actual values. Snapshot tests can commit credentials directly into the repository.

### Use dummy credentials

Unit and integration tests should use synthetic tokens, test keys, or sandbox credentials. Test secrets must hold zero production access and never be shared across environments.

Do not use a production token in a test merely to verify header formatting. Verify header names and request structure using mock transports without real credentials.

### Avoid asserting entire objects

Instead of comparing full responses holding tokens, assert only required fields or pass values through a redacting helper.

Pseudocode example:

~~~text
assert response.status == 200
assert response.headers contains "authorization"
assert redact(response.headers["authorization"]) == "[REDACTED]"
~~~

Keep token values out of assertion messages. On failure, test reports should display only field names, failure categories, and correlation IDs.

### Snapshots and golden files

Before saving snapshots:

- Strip tokens, cookies, and session identifiers.
- Replace personal IDs with stable synthetic data.
- Scan snapshot files with a secret scanner.
- Never snapshot entire environments or raw request headers.
- Review snapshot diffs as carefully as source code changes.

### Test reports and coverage artifacts

JUnit XML, HTML reports, traces, videos, and coverage artifacts can capture stdout/stderr or request payloads. Inspect contents before uploading and enforce proper retention and access controls.

## 12. Exceptions, stack traces, and crash dumps

Exception messages frequently interpolate request or dependency details. For instance, HTTP clients may embed full URLs; database drivers may include connection strings; SDKs may serialize request metadata.

You must:

- Catch errors at appropriate boundaries and map them to safe error categories.
- Retain detailed raw exceptions only inside access-controlled log stores when genuinely required for debugging.
- Never return full stack traces to end users or public endpoints.
- Configure SDKs not to log `Authorization` headers or sensitive bodies.
- Inspect crash dumps and diagnostic bundles before sharing.
- Restrict read permissions and retention on dumps.
- Maintain a procedure to delete or quarantine diagnostic artifacts containing secrets.

Do not strip away all error context. Keep error codes, service names, dependency names, operations, correlation IDs, and timestamps for diagnosis without exposing credentials.

## 13. Secrets in GitOps and Kubernetes

GitOps stores desired state in Git, meaning plaintext secrets in manifests propagate across commit histories, forks, clones, caches, and backups.

### Never commit plaintext secrets

Avoid:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-api-db
stringData:
  password: "real-password-value"
~~~

Even if the file is deleted in a later commit, the value persists in Git history and existing clones. Once committed, treat the secret as exposed, rotate/revoke it, and handle repository history per incident procedure; deleting the file in a subsequent commit is not enough.

### Base64 in Kubernetes Secrets is not encryption

Kubernetes Secrets typically use base64 in manifests and API payloads. Base64 is encoding, not encryption. You must:

- Enable encryption at rest for Secret data in etcd per cluster configuration.
- Restrict RBAC `get`/`list`/`watch` permissions on Secrets.
- Scope service accounts to read only required Secrets.
- Protect etcd backups and snapshots.
- Control `exec`/debug access to Pods.
- Use external secret managers or proper Git encryption mechanisms.
- Avoid mounting all namespace secrets into every workload.

### External secret references

Configurations can reference external secrets instead:

~~~yaml
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: orders-api-db
spec:
  secretStoreRef:
    name: production-secret-store
    kind: ClusterSecretStore
  target:
    name: orders-api-db
  data:
    - secretKey: password
      remoteRef:
        key: production/orders-api/database
        property: password
~~~

This is a conceptual example; API versions and schemas depend on your External Secrets Operator version. Verify CRDs, identities, and controller permissions inside the cluster. Git stores only references; the secret manager holds actual values.

## 14. Protecting secrets in Docker and build pipelines

Secrets can leak inside image layers, build caches, build logs, or CI-produced artifacts.

Core principles:

- Do not pass secrets via Dockerfile `ARG` when build systems retain metadata or history.
- Do not use `ENV` in Dockerfiles to store credentials.
- Never `COPY` `.env` files, SSH keys, or cloud credentials into build contexts.
- Use the build engine's secret mount feature when private package repository access is required during builds.
- Never print commands or URLs containing tokens in build logs.
- Inspect image layers and artifact filesystems.
- Restrict access to build caches and runner workspaces.
- Clean workspaces after jobs if runners are reused.
- Use short-lived credentials for registries and package repositories.

Build secret mechanisms supply data to a build step without baking it into image layers in the standard way. Even so, scripts executing within that step can still print or copy the secret into outputs; govern commands and logs inside the build step itself.

## 15. PowerShell and Windows-specific exposure

On Windows, secrets can surface in command history, process arguments, transcripts, diagnostic outputs, and environment variables.

Key precautions:

- Never put literal passwords or tokens on command lines.
- Do not enable transcripts or verbose logging in sensitive sections without redaction.
- Never dump `$env:` or credential objects wholesale.
- Avoid `Write-Host`, `Write-Output`, or `Format-List *` on objects holding secrets.
- Scrutinize native command arguments since process listings expose them.
- Use Windows Credential Manager, workload identities, or secret managers per policy.
- Restrict ACLs on credential files and temporary directories.
- Never store secrets in profile scripts or user configuration files.
- Keep secrets out of crash dumps and shared transcripts.

PowerShell `SecureString` does not automatically solve everything. Once converted to plaintext to pass to a native tool, the value can still leak through however that tool receives input. Choose the tool's safest input mechanism and minimize plaintext lifetime.

## 16. Secrets in URLs, HTTP headers, and network test outputs

Never pass tokens in query strings such as:

~~~text
https://api.example.test/deploy?access_token=...
~~~

URLs are routinely recorded in access logs, proxy logs, browser histories, tracing spans, and error reports. Use `Authorization` headers or official client authentication mechanisms, then configure logger redaction to omit those headers.

### HTTP tracing

HTTP clients and proxies may log:

- Request URLs and query parameters.
- `Authorization` and `Cookie` headers.
- Request bodies.
- Response bodies.
- TLS/session metadata.
- Redirect locations.

Configure tracing via allowlists and redact headers/bodies. If tests verify request signing, assert signature presence or verification results rather than printing raw secrets or full signatures.

### Signed URLs

Signed URLs often carry tokens or signatures in query strings. Treat them as time-limited secrets. Never log full signed URLs into logs, tickets, or test reports; log only host, sanitized path without sensitive identifiers, expiration bucket, and correlation ID.

## 17. Redaction, masking, and secret scanning

These three controls complement each other:

- **Redaction:** stripping or replacing sensitive values prior to emitting output.
- **Masking:** partially displaying or replacing values with placeholders in UIs/logs.
- **Secret scanning:** detecting credential patterns in source, commits, artifacts, or saved logs.

None replaces the others. Secret scanning typically detects leaks after data was written; redaction prevents writing; masking reduces visual exposure in interfaces.

### Secret scanning in pipelines

Scan:

- Git diffs prior to merge.
- Full repositories and Git history per policy.
- Container images and filesystem layers.
- Build artifacts and packages.
- Test reports, log exports, and diagnostic files.
- Infrastructure and configuration outputs.

Scanners produce both false positives and false negatives. Maintain a triage workflow with justified, owner-backed allowlists. Never allow suppressing findings solely via unreviewed inline annotations.

### When a scanner finds a secret

If a real secret was committed or uploaded:

1. Identify the secret type and its permissions.
2. Revoke or rotate the credential.
3. Inspect audit logs for anomalous usage.
4. Locate affected repositories, logs, artifacts, caches, and copies.
5. Isolate or restrict access to exposed data.
6. Delete or expire copies per policy—never treat deletion as a substitute for rotation.
7. Add controls to prevent recurrence.

Never paste raw secret values into tickets or incident notifications. Reference secrets by fingerprint, credential name, and protected store paths.

## 18. Rotation and leak incident response

A secret may already be compromised even after logs are deleted. Whenever evidence or reasonable suspicion exists, assume the credential can be used by unauthorized actors.

### Response workflow

1. Identify the credential, owner, scope, and environment.
2. Revoke or rotate according to urgency.
3. Issue replacement credentials to required workloads.
4. Verify applications are using the new credentials.
5. Check audit logs, login histories, and actions performed with the old credential.
6. Revoke dependent sessions/tokens if needed.
7. Quarantine logs/artifacts holding the secret and restrict access.
8. Handle downstream copies, caches, exports, and backups per policy.
9. Document root cause and strengthen redaction/CI policies.

### Zero-downtime rotation

For database or API credentials, an overlap window where both credentials remain valid may be needed:

1. Create the new credential with equal or narrower permissions.
2. Update the secret manager.
3. Roll out workloads to pick up the new credential.
4. Verify all instances have switched.
5. Revoke the old credential.
6. Confirm no clients continue attempting the old credential.

If a leaked credential is under active exploitation, do not keep it alive merely to avoid downtime. Prioritize containment per incident policy and execute appropriate emergency cutover.

## 19. Access control, retention, and environment separation

Secrets must be safeguarded throughout their entire lifecycle: creation, storage, reading, usage, rotation, and destruction.

### Least privilege

- Give every service its own identity.
- Grant credentials only strictly needed permissions.
- Separate secret read access from secret administration.
- Separate dev, staging, and production.
- Restrict who can download logs, test reports, and artifacts.
- Enforce approval or break-glass policies for privileged actions.
- Audit secret access and changes.

### Retention

Retain logs and artifacts long enough for operations, audits, and investigations, not indefinitely. Define retention for:

- CI job logs.
- Test reports and screenshots.
- Build artifacts and caches.
- Crash dumps and diagnostic bundles.
- Shell/terminal recordings.
- Log aggregations and backups.

During a secret leak, track down downstream copies and backups that may contain the value. Deletion workflows must align with storage system capabilities and organizational policy.

### Environment separation

Never use production credentials in dev/test without approved justification. Each environment should maintain distinct secrets, synthetic test data, and dedicated identities. Copying production data to test environments requires proper data masking or tokenization.

## 20. Example: deployment pipeline without printing registry credentials

A pipeline needs to log into a registry, update manifests, and verify workloads. Registry credentials are supplied by a secret manager within a tightly scoped step.

Conceptual flow:

~~~text
1. Runner obtains a short-lived workload identity.
2. Identity exchanges for a scoped registry token.
3. Token is passed to the registry client through stdin or supported credential helper.
4. Client pulls/pushes the image without printing the token.
5. Token is revoked or expires after the job.
6. Pipeline logs only registry host, image digest, release ID and result.
7. Secret scanning checks repository changes and produced artifacts.
~~~

Bash example using stdin:

~~~bash
set +x
set -o pipefail

if printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com --username "$REGISTRY_USERNAME" --password-stdin; then
  login_rc=0
else
  login_rc=$?
fi
unset REGISTRY_TOKEN

if (( login_rc != 0 )); then
  printf 'registry authentication failed (exit=%s)\n' "$login_rc" >&2
  exit "$login_rc"
fi

printf 'registry authentication completed\n'
~~~

This example assumes the token was issued within the job's scope. Verify that `docker login` does not persist plaintext credentials into workspaces or artifacts; Docker credential stores/helpers and runner settings must match the environment. Calling `unset` shortens the variable's lifetime in the shell, though it does not scrub every copy from process memory or diagnostic dumps. Under Bash strict mode, handle exit codes consistently with `errexit` settings.

## 21. Common mistakes

- **Passing passwords/tokens as arguments:** secrets can surface in process listings or command logs.
- **Typing literal secrets into terminals:** shell history and session recordings retain them.
- **Enabling `set -x` around sensitive commands:** expanded commands print credentials.
- **Using verbose/trace flags carelessly:** tools dump headers, bodies, or configs.
- **Dumping full environments:** credential variables land in logs.
- **Trusting CI masking unconditionally:** encoded, split, or unregistered values slip through.
- **Logging entire requests or exceptions:** tokens or connection strings hide inside URLs, bodies, or messages.
- **Using production secrets in tests:** test reports and snapshots capture live credentials.
- **Committing a secret and only deleting the file:** Git history and clones still retain the old value.
- **Treating base64 as encryption:** anyone reading the manifest can decode it.
- **Copying secrets into images (`COPY`):** layers and build caches retain the data.
- **Saving credential files inside workspaces:** artifact uploads can package those files.
- **Deleting leaks without rotating:** old credentials remain usable.
- **Sharing one credential across services:** obscures blast radius and complicates revocation.
- **Ignoring downstream logs:** secrets persist in exports, archives, or SIEMs.
- **Purging logs without auditing:** destroys forensic evidence while leaving the credential valid.

## 22. Pre-pipeline checklist

### Issuing and passing secrets

- [ ] Prefer workload identities or short-lived credentials.
- [ ] Supply secrets strictly to steps needing them.
- [ ] Never pass secrets via command-line arguments.
- [ ] Never embed literal secrets in commands or scripts.
- [ ] Use stdin, credential helpers, or protected files where appropriate.
- [ ] Never use production credentials in tests without approval.

### Commands and tools

- [ ] Debug tracing is disabled across sensitive sections.
- [ ] Verbose/trace flags do not emit headers, bodies, or secrets.
- [ ] Environments are never dumped.
- [ ] Command wrappers do not print sensitive arguments.
- [ ] Temporary files use restricted permissions and cleanup.
- [ ] Secrets never enter Docker build contexts or image layers.

### Logs and test outputs

- [ ] Loggers use field allowlists and redaction.
- [ ] `Authorization`, `Cookie`, tokens, and connection strings are redacted.
- [ ] Assertions and test reports contain no secrets.
- [ ] Snapshots/fixtures use synthetic credentials.
- [ ] CI masking is enabled as a supplemental layer.
- [ ] Logs, artifacts, dumps, and exports enforce access control and retention.
- [ ] Secret scanning runs across source and artifacts.

### GitOps and Kubernetes

- [ ] No plaintext secrets are committed.
- [ ] External secret references or encryption mechanisms are properly configured.
- [ ] Kubernetes Secrets are protected via RBAC and encryption at rest.
- [ ] Service accounts read only necessary Secrets.
- [ ] Secrets are separated per environment.
- [ ] Secrets are never mounted into workloads that do not need them.

### Rotation and incident response

- [ ] Owners and rotation procedures exist.
- [ ] Leaked credentials can be revoked.
- [ ] Audit logs capture credential usage.
- [ ] Storage locations of logs, artifacts, caches, and backups are documented.
- [ ] Procedures exist to quarantine and remediate exposed copies.
- [ ] Owners are designated to verify workloads switched to new credentials.

## Conclusion

Preventing secret leakage during deployment begins with keeping confidential values out of commands, histories, debug traces, and outputs. Prefer workload identities and short-lived credentials; when passing secrets directly is unavoidable, use stdin, credential helpers, or protected files per tool support. Environment variables and CI masking help in specific contexts, yet cannot replace secret managers, least privilege, and source-level redaction.

Logs, test reports, snapshots, crash dumps, and build artifacts can retain secrets long term. Emit only allowlisted log fields, use dummy credentials in tests, scan source and artifacts, protect GitOps/Kubernetes secrets, and restrict diagnostic data access. When a secret leaks, rotate or revoke first, then clean up copies and investigate. A secure pipeline enables operators to diagnose failures without ever seeing credentials.

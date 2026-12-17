# Passing Secrets Through Appropriate Channels Without Storing Them in Job Outputs

Within the **DEVSECOPS_PIPELINE_SECURITY** module, secrets often must pass through multiple steps so a pipeline can access repositories, download private dependencies, send reports, sign artifacts, or deploy software. Risk arises when secret values are transmitted through inappropriate channels or written into job outputs such as logs, step/job outputs, artifacts, caches, report files, or build images.

The goal is not merely hiding secrets in the UI. Pipelines must control where secrets are retrieved, which identities may receive them, how long secrets remain in processes, how they are passed to target tools, and where data could be retained. Whenever possible, use workload identities and short-lived credentials to avoid passing static secrets. When a secret is still required, inject it only into the exact job and step needing it, through a channel suited to the tool, and prevent it from entering any output or intermediate data.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish secret values, secret references, and non-sensitive metadata.
- Select appropriate transmission channels such as secret managers, CI secret stores, narrowly scoped environment variables, protected temporary files, or standard input.
- Identify leak paths via logs, command lines, job outputs, artifacts, caches, environment files, reports, and container layers.
- Configure pipelines so secrets appear only in the necessary job/step and are not forwarded as raw values.
- Verify secrets do not appear in outputs while controlling masking, debugging, and runner access permissions.
- Handle, revoke, and rotate credentials when a secret is suspected of being written out.

## 1. Secret Value, Reference, and Metadata

A secret is authentication or confidential data that can grant access or authorize protected actions. Examples include API tokens, passwords, SSH private keys, deploy keys, certificate private keys, webhook signing secrets, cloud credentials, and encryption keys.

When designing data flows, distinguish three types of information:

| Type | Examples | Handling |
|---|---|---|
| Secret value | Actual token, password, private key, or certificate contents with private key | Retrieve only when needed, restrict recipients, and never write to outputs/logs/artifacts/caches. |
| Secret reference | Secret name in vault, credential ID, or managed variable name | Can pass between jobs if it does not itself reveal a secret; the receiving job uses its own identity to fetch the value. |
| Metadata | Owner, purpose, expiration date, scope, version, rotation status | Can be logged in inventories/audits per policy, without secret values. |

For example, a build job can output `credential_ref=registry-read-service-api` so the next job knows which credential to retrieve. The next job uses its own workload identity to query the secret manager. This avoids passing raw tokens via job outputs. Ensure the reference is not itself a bearer credential and that the recipient is still authenticated and authorized at the secret manager.

An encrypted or Base64-encoded secret is still a secret if it can be decoded to recover the original value. Changing formats, splitting, or encoding does not make data safe to write to logs or artifacts.

## 2. Selecting Transmission Channels by Need

Transmission channels must match how the tool accepts credentials and the job's lifecycle. No single mechanism fits every secret.

| Channel | When Appropriate | Points to Control |
|---|---|---|
| Workload identity/OIDC | Job needs access to cloud, registries, or services supporting federation | Constrain issuer, audience, repository, workflow, ref, and environment; short-lived credentials and narrow scope. |
| Secret manager/CI secret store | Static secrets still must be stored and provisioned to jobs | Read permissions by job/environment, owner, rotation, audit, and lifetime. |
| Step/job-scoped environment variables | Tool supports reading credentials from environment | Limit scope; child processes can inherit; avoid environment dumps or enabling shell tracing. |
| Temporary file or file mount | Tool needs certificates, keys, configs, or multiline data | Tight file permissions, private temporary directory, no upload/cache; delete after use and prefer tmpfs/memory where possible. |
| Standard input (stdin) | Tool supports receiving secrets via stdin | Do not put secrets in arguments; disable tracing; ensure tool does not echo or save stdin. |
| Agent/sidecar or secret CSI mount | Workload runs in an environment with supporting agents or orchestration | Identity authorization, read-only mounts, process/container restrictions, and access audits. |

Prefer mechanisms requiring no static secrets. If a job needs to call cloud APIs, OIDC federation is typically preferable to storing long-lived access keys. If a tool needs a private key for signing, prefer a remote signing service that receives a digest and returns a signature; do not download private keys onto runners unnecessarily.

### Channel Selection Questions

Before configuring, answer:

1. In what format does the tool require the secret: environment, file, stdin, or API call?
2. Can the job receive short-lived credentials instead of a static secret?
3. Which processes inside the job can read the secret once provisioned?
4. Is the runner ephemeral, or does it have long-lived workspaces/caches?
5. Could the secret appear in command lines, logs, exceptions, core dumps, or reports?
6. Does the job truly need the secret value, or only a reference to obtain permissions at runtime?

If you cannot determine where the secret may travel, do not provision the secret to that job yet.

## 3. Retrieving Secrets from a Centralized Managed Source

Secrets should be managed in a secret manager or a CI platform's built-in secret store. Do not commit secrets to Git, and do not place them directly inside workflow YAML, Dockerfiles, scripts, sample config files, or plain-text pipeline variables.

An adequate secret manager should support:

- User/workload identity authentication and read authorization per secret or secret group.
- Separation of development, test, staging, and production environments.
- Versioning, rotation, revocation, and access history.
- Auditing who or which workload read a secret, when, and for what purpose.
- Short-lived credentials or dynamic secrets when supported by target systems.
- Policies for owners, expiration dates, and alerts for unrotated secrets.

Do not use one shared secret across all jobs just because it is already available in CI settings. A job reading private dependencies may need a registry read-only token; a publish job needs a package write token; a deploy job needs an environment-specific identity. Separating secrets by task limits impact if one job is compromised.

### Just-in-Time Retrieval

Do not load all secrets at the start of a workflow. Retrieve secrets immediately before the operation needing them and keep them in the smallest possible scope. If a job has multiple steps, only the step needing the credential receives the corresponding variable or file. Afterward, drop references, delete temporary files, and terminate the secret-using process.

For jobs running multiple independent tasks, consider splitting into separate jobs so credentials no longer reside in the environment of other steps. Specifically, never let one job parse untrusted data while also holding signing keys or production credentials.

## 4. Restricting Secret Scope by Job and Step

Secrets should only be provisioned to the identities and tasks needing them. Avoid declaring them at broad workflow or environment levels if many jobs do not need access.

Principles:

- Do not pass secrets to jobs handling pull requests from forks or untrusted code.
- Provision production secrets only to jobs that have passed review conditions, security gates, and environment approvals.
- Use tokens with read/write scopes matching the exact resource; never use personal PATs or admin tokens for the entire pipeline.
- Use separate secrets per environment and service; do not reuse passwords between staging and production.
- Avoid forwarding all caller secrets into reusable workflows; pass only each required secret.
- Limit secrets to the step level if supported by the platform; do not set variables broader than needed.
- Do not put secrets into job outputs, workflow outputs, environment files, or artifacts for other jobs to use.
- If a downstream job needs the same permission, let it authenticate independently and retrieve the secret/reference from the secret manager.

### GitHub Actions Example: Provisioning Secret at the Exact Step

The following example illustrates a step sending a report using a token with permission only to submit reports. The `report-client` tool is assumed to support reading the token from environment or stdin; use the mechanism supported by your actual tool:

```yaml
permissions: {}

jobs:
  publish_report:
    runs-on: ubuntu-latest
    steps:
      - name: Upload report
        env:
          REPORT_TOKEN: ${{ secrets.REPORTING_API_TOKEN }}
        run: |
          set +x
          test -n "$REPORT_TOKEN"
          printf '%s' "$REPORT_TOKEN" | ./trusted-tools/report-client --token-stdin
```

In this example, the token is injected only into the step needing it and passed via stdin rather than command-line arguments. Do not enable `set -x`, `ACTIONS_STEP_DEBUG`, or verbose modes that can print environments. Tools must be pinned or supplied from managed images, never taken from untrusted pull request code. `test -n` only checks that the variable is non-empty; it does not print the value to logs.

If a tool accepts only environment variables, step-scoped variables can be used as above, understanding that child processes of the step can inherit that variable. Keep steps short, avoid running unnecessary third-party scripts or actions in the same step, and use isolated runners.

## 5. Why Secrets Must Not Be Saved in Job Outputs

Job outputs are often retained longer than the processes that produced them. Logs can be retained for months; artifacts can be downloaded; caches can be reused in future runs; job outputs can pass to other workflows; images can be pushed to registries. If a secret appears in any of these places, ending the job does not make it disappear.

Output channels that must not contain secret values:

| Output Channel | Leak Example | Preventive Measure |
|---|---|---|
| Console logs | `echo $TOKEN`, HTTP errors printing headers, debug traces | Do not print secrets; disable trace/verbose; filter error data before logging. |
| Command line/process arguments | `curl --token "$TOKEN"` or `tool --password=...` | Use stdin, file mounts, or secret-channel APIs; avoid putting values in `argv`. |
| Job/workflow outputs | Writing tokens to `GITHUB_OUTPUT`, dotenv reports, or output variables | Pass only non-sensitive references/IDs; downstream jobs fetch secrets themselves. |
| Environment files | Writing tokens to `GITHUB_ENV`, `.env`, or shared export files | Do not use environment files to transport secrets between steps/jobs. |
| Artifacts/reports | Uploading `.env`, configs, crash dumps, or test reports with tokens | Allowlist paths; filter and scan contents before uploading. |
| Caches | Caching directories containing credentials, registry configs, or home directories | Do not cache secrets; partition caches by trust boundary; check paths. |
| Container images/layers | Putting secrets in Docker `ARG`, `ENV`, or copying key files into images | Use BuildKit secret mounts or fetch credentials at runtime; never bake secrets into images. |
| Workspace/temp files | Writing tokens to files in uploaded or runner-retained directories | Use private temporary files, strict permissions, no upload/cache, and clean up. |
| Job summaries/notifications | Inserting tokens into Markdown, query links, or notification payloads | Send only status and filtered references; omit sensitive raw responses. |
| Test/exception outputs | Frameworks printing entire requests, configs, or environments on failure | Disable sensitive dumps; use reporters configured with redaction. |

A secret written to outputs can be read by people authorized to view logs/artifacts who are not authorized to access the secret manager. Therefore, log and artifact view permissions must also be treated as part of secret controls.

## 6. Masking Does Not Replace Data-Flow Controls

CI platforms often support masking or redacting secret values in logs. This is a helpful risk-reduction layer, yet not a guarantee that secrets cannot be exposed.

Masking can fail when:

- Secrets are transformed, encoded, decoded, compressed, split, or concatenated with other strings.
- Tools log secrets piecemeal or in formats differing from the registered value.
- Secrets appear in URLs, stack traces, artifact files, caches, or metadata bypassing log filters.
- An action writes data somewhere other than console logs.
- Debug traces display commands with expanded variables before masking applies.

Therefore:

- Never deliberately print secrets assuming the platform will mask them.
- Never use masking as a justification to place secrets in job outputs or artifacts.
- If creating derived tokens or new secrets at runtime, register masking where required by the platform while still upholding the rule against writing values to outputs.
- Disable shell tracing, debug logging, and request/response dumps in secret-bearing steps.
- Inspect logs, artifacts, and caches in testing to confirm no secret data is present.

When a secret is found in logs or artifacts, consider that credential exposed. Masking after the fact does not revoke copies already downloaded or stored in other systems.

## 7. Avoiding Secret Exposure via Shells and Command Lines

Shells can inadvertently write secret values to logs or place them into process arguments. Common mistakes include:

- Enabling `set -x` in Bash or PowerShell transcription/debug tracing when secrets are present.
- Using `echo`, `Write-Host`, `printenv`, `env`, or dumping full configurations.
- Interpolating secrets into CLI commands like `tool --password="$PASSWORD"`.
- Putting secrets into URL query strings, where they can be recorded in proxy logs, shell history, or error reports.
- Writing secrets to config files and then uploading the directory as an artifact.
- Running `set` or debug commands that display environment variables.

Prefer APIs/SDKs with mechanisms accepting credentials via environment, stdin, or file descriptors. If a CLI must be used, consult the tool's documentation to choose a safe passing channel; do not assume options like `--password-stdin` or similar are universally available.

### Minimal Shell Pattern

```bash
set +x
umask 077

if [ -z "${SERVICE_TOKEN:-}" ]; then
  echo "Required credential is unavailable" >&2
  exit 1
fi

printf '%s' "$SERVICE_TOKEN" | ./trusted-tools/service-client --credential-stdin
unset SERVICE_TOKEN
```

This pattern does not print the token value; it writes only a generic message if the variable is missing. The tool is assumed to support stdin. `unset` shortens how long the variable remains in the current shell, yet does not erase copies already read by child processes or copies in memory. Runners must be isolated and terminated after sensitive jobs.

Avoid interpolating secrets into command strings even when log masking is enabled. On certain operating systems, users with appropriate privileges or processes under the same account can observe command lines or environments of running processes.

## 8. Using Temporary Files for Certificates and Multiline Secrets

Some tools require certificate files, private keys, or multiline configs. When secret manager agents or direct file mounts cannot be used, a temporary file can be created in a protected directory.

Principles:

- Use a job-private temporary directory, never the source workspace or artifact directory.
- Set minimal file permissions immediately upon creation; on Unix, use `umask 077` and mode `0600`.
- Never place the file in directories that are cached, uploaded as artifacts, or included in Docker build contexts.
- Only the required process may read the file; avoid sharing runners across jobs of differing trust levels.
- Delete the file during cleanup immediately after use; use ephemeral runners to eliminate residual state.
- For high-value private keys, prefer remote signing services or hardware-backed keys instead of writing raw keys onto runners.

Bash example illustrating a temporary file for a tool requiring a certificate:

```bash
set +x
umask 077
CERT_FILE="$(mktemp "${RUNNER_TEMP:-/tmp}/client-cert.XXXXXX")"
trap 'rm -f "$CERT_FILE"' EXIT

printf '%s' "$CLIENT_CERTIFICATE" > "$CERT_FILE"
./trusted-tools/client --certificate-file "$CERT_FILE"
unset CLIENT_CERTIFICATE
```

This example is only suitable when `RUNNER_TEMP` resides on protected ephemeral storage that is not uploaded or cached. Deleting a file does not guarantee physical erasure across all filesystems or drives; ephemeral runners and storage encryption provide additional safeguards. Do not use this pattern to write production private keys if a remote signing service can meet the need.

## 9. Do Not Pass Secrets Between Jobs via Outputs or Artifacts

Job outputs and artifacts are designed to exchange data between steps, not serve as credential transport channels. Never write raw secrets to:

- `GITHUB_OUTPUT`, `GITHUB_ENV`, or job outputs.
- GitLab dotenv reports or `.env`-style artifacts.
- Jenkins stash/archive or build parameters.
- Azure DevOps logging commands creating output variables.
- Pipeline artifacts, caches, release assets, or build config files.

Platforms may block or redact certain secret outputs, yet this behavior is not a guaranteed transport channel and can vary by platform. Never rely on outputs being "masked" to pass secrets.

### Proper Way to Pass Access Between Jobs

If job B needs the same credential that job A used, let job B authenticate independently:

1. Job A outputs only a non-sensitive reference or necessary metadata.
2. Job B obtains its own identity via OIDC/service identity.
3. Job B requests the credential with appropriate scope and lifetime from the secret manager.
4. The secret exists only inside the step needing it in job B.
5. Audits log the new access event without logging the secret value.

If the platform does not support direct credential issuance, use the built-in secret store with separate access permissions per job. Never transfer raw tokens through artifacts simply because two jobs run on different runners.

## 10. GitHub Actions: Pitfalls to Avoid

In GitHub Actions, several mechanisms are commonly misused as secret-passing channels:

| Mechanism | Purpose | Safe Usage with Secrets |
|---|---|---|
| `secrets` context | Read secrets configured at repository, organization, or environment | Reference in the exact job/step needing it; do not write values to outputs. |
| `env` | Pass environment variables to workflow/job/step | Prefer step scope; remember child processes can inherit variables. |
| `GITHUB_ENV` | Set environment variables for subsequent steps in the same job | Do not use to move secrets between steps or jobs; avoid writing secrets to this file. |
| `GITHUB_OUTPUT` | Produce step/job outputs | Output only non-sensitive metadata/references. |
| Artifacts | Store and transfer files between jobs | Never upload files containing secrets, `.env`, private keys, or credential configs. |
| Caches | Reuse data across runs | Never cache secrets, home directories with credentials, or private registry config files. |
| Mask command | Add values to mask in logs | Only a log risk-reduction layer; does not make secrets safe to store elsewhere. |

### Insecure Example

```yaml
- name: Expose token to later job
  run: echo "token=${{ secrets.DEPLOY_TOKEN }}" >> "$GITHUB_OUTPUT"
```

This snippet puts a secret value into the step output mechanism. Never use outputs to transfer credentials.

### Safer Example

```yaml
jobs:
  request_deploy:
    runs-on: ubuntu-latest
    permissions:
      id-token: write
    steps:
      - name: Request short-lived deployment credential
        run: ./trusted-tools/request-deploy-identity
```

This example illustrates only the federation concept: the job receives a short-lived credential from the target service via OIDC, without writing credentials to outputs. Trust policies on the target service must bind the exact repository, workflow, ref, and environment. If the target system does not support federation, use a secret manager with dedicated read permissions for the job.

## 11. GitLab CI, Jenkins, and Other Platforms

Feature names differ across platforms, yet the principle stays constant: secrets must travel through protected secret mechanisms, carry narrow scopes, and never be written into outputs.

### GitLab CI/CD

- Use CI/CD variables marked masked/protected where appropriate and scoped by environment.
- Prefer external secrets integration so jobs retrieve secrets from a vault using issued identities.
- File-type variables can suit certificates/configs needing files; control file permissions and do not upload into artifacts.
- Do not put secrets into `artifacts:reports:dotenv`, job artifacts, caches, or `CI_DEBUG_TRACE` output.
- Do not grant protected variables to pipelines from forks or unprotected refs.
- Use minimally scoped tokens/job identities and restrict secret read permissions by project/environment.

Masking does not replace data controls. If a job enables debug tracing or scripts print variables, secrets can appear transformed or slip past unmasked channels.

### Jenkins

- Use Credentials Store and `withCredentials` to limit how long credentials are bound to the required block.
- Avoid direct Groovy interpolation of secrets into command strings; use shell scripts with proper quoting and environment variables provided by the binding.
- Disable `set -x` and avoid enabling shell tracing inside blocks holding credentials.
- Do not store secrets in build parameters, stashes, archived artifacts, shared workspaces, or console logs.
- Use dedicated agents or isolated workspaces for sensitive jobs; clean credential files after use.
- Restrict access to the Jenkins controller, credential domains, and plugins capable of reading credentials.

### Azure DevOps and Other CI Services

- Use managed secret variables/variable groups, secure files, or service connections; restrict which pipelines are permitted to use them.
- Map secrets into the exact task's environment instead of writing to logging commands or output variables.
- Do not use `##vso[task.setvariable ...]` to export secret values to other steps as a transport channel.
- Prefer workload federation/service connections without long-lived secrets where supported by target services.
- Protect pipeline YAML, environment approvals, variable groups, and permissions to edit service connections.

Before applying platform-specific examples, check current documentation because attribute names, masking, and permission scopes can change across versions and organizational configurations.

## 12. Secrets in Docker and Image Build Processes

A common mistake is placing secrets into Docker build arguments or environment variables inside Dockerfiles. `ARG`/`ENV` values can appear in metadata, layer history, or image configs depending on the build method. Deleting a secret in a subsequent layer does not remove it from earlier layers.

Do not use patterns like:

```dockerfile
ARG NPM_TOKEN
ENV NPM_TOKEN=$NPM_TOKEN
RUN npm install
```

Do not pass credentials via `docker build --build-arg TOKEN=...` when an appropriate secret mount mechanism exists.

With BuildKit, secret mounts can supply config files strictly during the build step needing them:

```dockerfile
# syntax=docker/dockerfile:1.7
FROM node:22
WORKDIR /app
COPY package*.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true npm ci
COPY . .
RUN npm run build
```

Example build:

```bash
docker build --secret id=npmrc,src="$NPMRC_FILE" -t service-api:build .
```

Secret mounts do not protect automatically if build commands copy file contents into layers, print tokens to logs, or write into uncontrolled caches. Build processes and installed dependencies can still read the secret while mounted. Therefore, provision only dependency-read credentials, avoid publish/production tokens, control install scripts, and inspect images/layers post-build.

### Build Context and Cache

- Add `.env`, private keys, credential files, and temporary directories to `.dockerignore`.
- Do not `COPY` secrets into an image and delete them in a later instruction.
- Do not put secrets into labels, image metadata, or build logs.
- Restrict read permissions on build caches; caches can contain sensitive intermediate data.
- Use dependency-read-only tokens scoped to the exact registry/namespace with short expirations.
- Inspect image history, layers, and filesystems after building using appropriate tools.

## 13. Passing Private Keys, Certificates, and Sensitive Data

Private keys carry high value because holders can sign, decrypt, or authenticate on behalf of systems. Whenever possible, keep raw private keys off runners.

Preferred options:

1. Use a remote signing service or HSM/KMS where the runner sends a digest and receives a signature.
2. Use workload identity to request the service to perform operations under constrained policies.
3. If downloading a key is unavoidable, provision only to verified signing jobs, use protected file mounts/secret files, and destroy the environment after use.
4. Never place private keys into artifacts, caches, images, shared workspaces, or outputs.
5. Track key versions, owners, usage permissions, rotation, and signing request audits.

Public certificates may not be secrets, yet accompanying private keys remain confidential. Also distinguish config files containing endpoints/usernames from files containing tokens/passwords; never label a file "config" and skip data classification.

## 14. Controlling Logs, Artifacts, and Diagnostic Data

Leaks often happen not during secret provisioning, but during error handling. An HTTP client may log request headers; a test framework may dump environment variables; a build tool may print registry configs; a crash dump may capture process memory.

Before uploading logs or artifacts:

- Specify which files are allowed for upload via a path allowlist.
- Exclude `.env`, `.npmrc`, `.pypirc`, `.netrc`, SSH directories, cloud configs, credential helpers, and key files.
- Disable debug/verbose modes and request/response body logging when secrets are present.
- Use reporters configured with redaction; never assume every library masks headers automatically.
- Restrict readers of diagnostic artifacts; enforce short retention and audit downloads.
- Never upload the entire workspace or home directory for troubleshooting convenience.
- Inspect actual artifacts in a test environment before enabling automatic uploads.

Do not send secrets in query strings. URLs are frequently recorded in reverse proxies, browser histories, access logs, and telemetry. Use headers or authentication mechanisms supported by the tool; still avoid logging headers.

## 15. Verifying Secrets Do Not Enter Job Outputs

Controls must be tested, not assumed from YAML reviews. A workflow might never call `echo $TOKEN`, yet an action or sub-tool could still write the token to logs or files.

Verification steps:

1. Use a test secret with zero real permissions, an easily recognizable marker, and revocability.
2. Run the job with debug/verbose settings matching production configuration; confirm debug modes are disallowed in sensitive jobs.
3. Inspect console logs, step outputs, job outputs, workflow outputs, and job summaries.
4. Inspect artifacts, reports, caches, Docker images/layers, workspaces, and temporary files.
5. Search for both raw values and common transformed forms in test data; never print real values for debugging.
6. Verify other jobs cannot read the secret via outputs or artifacts.
7. Check permissions of users able to download logs/artifacts and retention periods.
8. Save test results, run IDs, commit SHAs, and relevant configs without storing secret values.

### Verification Matrix

| Scenario | Expected Result |
|---|---|
| Secret bound to one step | Only that step and necessary child processes receive the value. |
| Job attempts to write secret to `GITHUB_OUTPUT`/dotenv | Policy or test detects; design does not use outputs as a transport channel. |
| Shell tracing enabled in sensitive step | Config check fails or job refuses to run; tracing is disallowed. |
| Tool fails and creates request dump | Secret does not appear in logs/exceptions/artifacts. |
| Artifact contains `.env` or key file | Upload is excluded or check step rejects it. |
| Cache restored in another job | No credentials in cache; namespaces partitioned by trust boundary. |
| Docker build uses secret mount | Secret does not appear in image layers/history or build output. |
| Downstream job needs credential | Job authenticates independently and fetches secret; receives no raw value via outputs. |
| Test secret deliberately injected into output in sandbox | Test pinpoints leak path and confirms revoke/rotation procedure works. |

Testing must use dummy secrets or test credentials. Never deliberately log production secrets to see whether masking works.

## 16. Responding When a Secret Is Written to Outputs

When a secret appears in logs, artifacts, caches, images, or outputs, consider that value exposed. Deleting a log line or artifact does not ensure all copies vanished; users, storage systems, or caches may already have downloaded the data.

Response procedure:

1. **Containment:** revoke or disable the credential at the issuing source; if needed, pause jobs or pipelines that may keep using it.
2. **Scope identification:** find run IDs, commit SHAs, jobs, secret references, logs/artifacts/caches/images, and users with access.
3. **Rotation:** create a new credential with a narrower scope; update the secret manager and pipelines after verifying configs.
4. **Usage investigation:** inspect target service audit logs for anomalous actions since the time of exposure.
5. **Copy handling:** restrict access, delete artifacts/caches per policy, and request provider assistance if immutable logs contain secrets.
6. **Recovery:** re-run jobs with the new credential, confirming the secret no longer appears in outputs.
7. **Prevent recurrence:** fix passing channels, disable debugging, add artifact/log checks, and update review procedures.

Do not merely remove the secret from YAML or Git history. If the credential was used or could have been read, revoke the old value. For signing private keys, evaluate artifacts signed during the suspected window and handle under key management procedures.

## 17. Checklist for Safe Secret Passing

- [ ] Secret values, references, owners, purposes, scopes, and lifetimes are identified.
- [ ] OIDC/workload identity or short-lived credentials are preferred over static secrets.
- [ ] Secrets come from a secret manager/CI secret store; never committed to source, YAML, scripts, or Dockerfiles.
- [ ] Only required jobs/steps receive secrets; fork jobs or untrusted code receive no sensitive secrets.
- [ ] Tokens carry purpose-specific permissions: dependency reading, report submission, publishing, signing, and deploying are separated.
- [ ] Secrets do not appear in command-line arguments, URL queries, shell traces, or debug logs.
- [ ] Secrets are never written to job/workflow outputs, `GITHUB_ENV`, dotenv reports, artifacts, caches, or job summaries.
- [ ] Secret files have minimal access permissions, stay outside workspaces/artifacts/caches, and are cleaned up after use.
- [ ] Docker builds use appropriate secret mounts; never store secrets in `ARG`, `ENV`, layers, or image metadata.
- [ ] Masking is secondary only; logs, reports, exceptions, and artifacts are controlled by data flow.
- [ ] Downstream jobs authenticate independently and retrieve secrets using their own identities, receiving no raw values via outputs.
- [ ] Tests with dummy secrets cover logs, outputs, artifacts, caches, images, and workspaces.
- [ ] Revoke/rotation, audit investigation, and copy-handling procedures exist when leaks are detected.

If an item is unmet, record the secret reference, job/step, passing channel, potential retention location, owner, and remediation plan. Prioritize secrets with permissions to write source, publish packages, sign artifacts, or deploy to production.

## Conclusion

Secrets must be retrieved from a centrally managed source or provisioned via workload identity, passed through channels suited to the tool, and exist only within the required job/step scope. Never use logs, command lines, job outputs, environment files, artifacts, caches, or container layers as storage or forwarding channels for secret values. When a subsequent job needs credentials, let it authenticate independently and retrieve secrets under its own permissions. Combining output testing, auditing, short-lived credentials, and revocation workflows lets pipelines use secrets without turning job outputs into a credential leak source.

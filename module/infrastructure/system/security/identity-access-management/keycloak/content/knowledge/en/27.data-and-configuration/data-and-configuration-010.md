# Do Not Store Secrets in Configuration Repositories or CI/CD Output

A Keycloak deployment may use database passwords, client secrets, LDAP/SMTP credentials, administrative tokens, and private keys. The repository must describe the deployment, and the pipeline needs sufficient permissions to build or deploy. Neither requirement demands that secret values appear in committed configuration files, job logs, artifacts, or container images.

In the **Data and Configuration** chapter, this lesson shows how to keep secret values out of configuration repositories and CI/CD output while still enabling Keycloak automation. The content focuses on data boundaries and multi-environment operations; it does not depend on Java or Spring.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish secret values from references, public keys, and ordinary configuration data.
- Identify copies that can be created during build, render, apply, and debug steps.
- Supply secrets at the right time and within the required scope of use.
- Understand limitations of masking, environment variables, and sensitive labels.
- Design logs, artifacts, and deployment evidence free of secret values.
- Test pipelines and respond when a secret has been exposed.

Examples use only dummy variable names, references, and fake data. Feature names, secret scopes, and tool capabilities must be verified against the exact Keycloak version and CI/CD platform in use.

## 2. Which Data Needs Protection?

| Data | Examples in a Keycloak System | How to Treat It |
|---|---|---|
| Connection passwords | Database, LDAP bind, SMTP | Secret of the corresponding service account |
| Client secrets | Confidential apps or IdP brokers | Used for client authentication in relevant flows |
| Tokens | Access/refresh tokens, registration access tokens, automation tokens | Can grant permissions or contain sensitive data |
| Private keys and keystore passwords | Signing keys, TLS private keys, keystore unlock credentials | Can compromise trust and enable impersonation |
| Bootstrap/admin credentials | Temporary accounts or admin service accounts | High impact; restrict lifetime and permissions |
| User credentials | Password hashes, OTP shared secrets if present in processed data | Never place in config repos or logs |
| Public keys/certificates | Public keys in JWKS | Not secret, yet require integrity and provenance protection |
| Secret references | Secret name, key, or path in a secret manager | Not the secret value, though still potentially internal metadata |

Not every string named `key` is a secret. Conversely, a generically named field like `value` may contain a secret. Classify by meaning and effect, not just field name.

A Base64url-encoded access token is still a token. A Base64-encoded password is still a recoverable password. Encoding does not provide confidentiality.

## 3. Trace the Entire Path of a Secret

A delivery path might look like:

```text
Authoritative secret store
    → job identity permitted to fetch value
    → memory or restricted temporary space of job/runtime
    → deployment tool or Keycloak process
    → secret consumed
```

Unwanted branches to control:

```text
Secret value
    ├─ traced shell commands
    ├─ verbatim-printed API responses
    ├─ post-render configuration files
    ├─ job artifacts/caches
    ├─ image layers or build metadata
    ├─ IaC tool state/plan files
    └─ debug dumps, support bundles, or error messages
```

Moving secrets out of Git addresses only one source of copies. If the pipeline fetches a secret, writes the raw value into `deployment-rendered.yaml`, and uploads that file as a broadly readable artifact, the protection boundary is still broken.

For every secret, know the authoritative source, who can read it, where values materialize, lifetime, and revocation method. Long-lived unmanaged copies without owners should not exist.

## 4. Repositories Store References and Structure

Repositories may store non-sensitive configurations, reference names, and required schemas. Example `keycloak.conf` snippet:

```properties
hostname=https://sso.example.net
db-url-host=database.internal.example.net
db-username=keycloak_service
db-password=${DEPLOY_KEYCLOAK_DB_PASSWORD}
```

`DEPLOY_KEYCLOAK_DB_PASSWORD` must be supplied at runtime from a managed source. Never replace placeholders with real passwords before committing. Never use fallbacks containing shared credentials to mask missing-secret errors.

Kubernetes example referencing only an existing Secret:

```yaml
env:
  - name: KC_DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: keycloak-database-credentials
        key: password
```

The manifest above contains no password value. However, permissions to read Secrets and run workloads accessing Secrets must still be governed. A Kubernetes Secret object with Base64 `data` is not safe to commit publicly either.

### Sample Files and Ignore Rules

`.env.example` files should have variable names with dummy values or commented blanks. Real `.env` files containing secrets must stay outside commit paths, have tight permissions, and be handled as sensitive data.

Ignore rules reduce accidental commits, yet do not remove files already tracked by Git, do not stop every forced `add`, and do not purge data from history. Combine pre-commit/pre-push checks with repository scanning and review workflows.

### If the Organization Uses Encrypted Configuration

Ciphertext may be managed in a repository under a designed workflow, provided decryption keys and decryption permissions are separated and controlled. Know who can obtain both ciphertext and keys, where pipelines produce plaintext, and post-decryption artifacts.

An encrypted file does not erase earlier plaintext copies or post-decryption outputs. Never commit the decryption key beside the file and consider the secret protected.

## 5. Separate Build from Keycloak Runtime Secrets

Build artifacts should contain the application, providers/themes, and non-sensitive build options. Database passwords or environment credentials are supplied at runtime via supported configuration sources.

Keycloak stores build options in plaintext and advises against placing sensitive data into build options, even when input comes from a keystore. [Keycloak — Optimized build configuration](https://www.keycloak.org/server/configuration#_creating_an_optimized_keycloak_build).

A Keycloak build pipeline does not need permission to read all production secrets merely because the artifact will later run in production. Separating build permissions, deployment secret-fetch permissions, and realm modification permissions narrows impact if one job is compromised.

### Container Images and Build Cache

Never pass secrets via `ARG`/`ENV` in a Dockerfile or copy credentials into a layer and delete them in a later layer. Values can linger in metadata, layers, or caches. Docker provides secret mounts/SSH mounts for credentials genuinely needed in a single build instruction. [Docker — Build secrets](https://docs.docker.com/build/building/secrets).

Secret mounts do not stop a build command from printing or copying secret contents into output. Inspect commands consuming secrets and files copied into the final image.

If a build only needs to read a private artifact registry, grant narrowly scoped read credentials for that registry. Never grant Keycloak admin credentials in place of dependency-download credentials.

## 6. Supply Secrets with Least Scope and Just-in-Time

A sound model separates job groups:

| Job Group | Suitable Secret Permissions |
|---|---|
| Config schema/lint checks | Usually needs no real secrets |
| Build/test without production integration | Test credentials or required artifact read access |
| Staging integration testing | Scoped staging secrets |
| Production deployment | Only production secrets and required deploy permissions |
| Automated realm administration | Dedicated identity with resource permissions sufficient for task |
| Bootstrap or recovery | Temporary credentials under dedicated workflow |

Scope secrets to the smallest job/step or workload supported by the platform. Never expose all production secrets to every job in a workflow if only one step needs them.

Once a secret enters a process, all code running within readable reach becomes part of the trust boundary. Masking does not stop malicious code from exfiltrating the secret to an external endpoint.

### Workload Identities and Short-Lived Tokens

If the secret manager or deployment system supports CI federation, use job identities to obtain short-lived access instead of storing a shared long-lived credential. Trust policies must bind the exact issuer, audience, repository/workflow/environment, and appropriate claims.

GitHub Actions is one example supporting OIDC for workflows to exchange identities with trust-configured targets. Capabilities and claims must match actual configuration. [GitHub Actions — OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect).

A CI OIDC token does not automatically become a Keycloak admin token. Integration requires configuring supported authentication and authorization on each side; do not just enable a workflow permission and assume admin rights.

## 7. Do Not Let Command Lines and Shell Tracing Leak Values

Secrets can appear in logs when shells run with tracing enabled, tools echo commands, or arguments are recorded by process managers. Proper quoting preserves values but does not keep an argument secret once placed on the command line.

Prefer tool-supported mechanisms such as narrowly scoped environment variables, stdin, protected temporary files, or in-memory SDK reads. Each mechanism still carries risks; inspect logging and error behaviors.

Example Bash runtime wrapper that only verifies secret presence before launching Keycloak:

```bash
set +x

if [ -z "${KC_DB_PASSWORD:-}" ]; then
  printf '%s\n' 'Missing required database credential' >&2
  exit 1
fi

exec /opt/keycloak/bin/kc.sh start --optimized
```

The example assumes runtime supplied `KC_DB_PASSWORD`, and artifacts and other configs are prepared. It prints no values and passes no password via arguments. Still, process environments and memory require protection; `set +x` does not control every log emitted by child tools.

Never run commands dumping the entire environment, HTTP traces with `Authorization` headers, or full commands as default debugging. During investigations, emit only permitted non-sensitive fields.

## 8. API Responses, Outputs, and Generated Tokens Are Also Secrets

A job creating a client or rotating credentials may receive a response carrying a new secret. A job obtaining an access token receives JSON containing the token. If the next step needs only one value, do not print the entire response to logs to pass data between steps.

Handling principles:

- Parse responses in memory or tightly scoped temporary storage.
- Transfer values to the target store or process via controlled mechanisms.
- Log only client IDs, change IDs, or necessary non-sensitive results.
- Handle errors without attaching raw requests/responses containing credentials.
- Assign lifecycles and revocation policies to newly generated tokens/secrets.

CI output systems, job summaries, annotations, or status notifications are not secret stores by default. Never print tokens to output for operators to copy, or save client secrets in a job summary as a deployment result.

### Newly Generated Secrets Must Be Protected Immediately

A token created by a job may not be registered in the runner's masking list. Base64, URL-encoded values, or JWTs signed by a secret can also constitute new sensitive data.

If using dynamic mask registration, register before any logging is possible and verify platform behavior. This is a defense-in-depth layer; primary design remains never printing values.

## 9. Masking Is Not a Complete Security Boundary

Masking typically relies on recognizing registered values. It can miss transformations, substrings, newly generated values, or secrets embedded differently in structured data.

GitHub notes that automatic redaction is not guaranteed when secrets are transformed; JSON/XML/YAML holding multiple secrets can degrade matching. The docs also recommend checking both success and failure logs. [GitHub Actions — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use).

| Control | Effect | Limitation |
|---|---|---|
| Mask known values | Reduces chance of literal string appearing in logs | Does not block code from reading or exfiltrating secrets |
| `set +x` | Disables shell xtrace within that shell | Child tools can still log independently |
| Log allowlisted fields | Reduces emitted data from the start | Requires maintaining schemas and checking error branches |
| Job secret store | Protects source delivery and platform access control | Injected secrets still exist on the runner |
| Short-lived tokens | Limits usable window of copied credentials | Still abusable while valid |

Never test masking by printing a production secret. Use a non-privileged test string in a test environment to verify logging behavior.

## 10. Artifacts, Caches, and IaC State Need Dedicated Policies

### Artifacts and Caches

Files that can contain secrets include rendered configurations, realm exports, API responses, credential files, support bundles, kubeconfigs, or connection files. Never use wildcards uploading the entire workspace as artifacts, as they easily sweep in such files.

Valid artifacts need an explicit allowlist, data classification, read permissions, and retention. Caches meant to speed up builds are not a place to persist credentials across jobs or branches.

A cleanup step at the end of a job does not guarantee deletion of copies in caches, runner snapshots, or already-uploaded artifacts. Prevent creating unnecessary copies and govern every storage location.

### Infrastructure Tool State and Plans

A provider managing Keycloak may accept or retain client secrets in state/plan files depending on schema and tool capabilities. A `sensitive` label may mask UI/CLI output without preventing the value from being persisted.

Terraform notes that state and plans can contain sensitive data; protect backends, access controls, and data on disk. Some ephemeral or write-only capabilities also depend on versions and providers. [Terraform — Manage sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data).

Never promise "secrets are not persisted" based solely on a template flag. Inspect actual state/files in a test environment and verify capabilities of the provider in use.

### Deployment Evidence Does Not Need Secrets

You can store artifact digests, config revisions, secret reference names, displayable version IDs, change IDs, and test results. Never store credential values or full token responses to prove a deployment succeeded.

## 11. Protect Runners and Code Authorized to Use Secrets

When a job has permission to read secrets, all scripts, actions, plugins, dependency hooks, and runners executing in that scope must be scrutinized. An action that prints clean logs can still send secrets out over the network.

Design requires:

- Separating jobs running untrusted code from jobs holding production credentials.
- Reviewing workflow and deployment script changes as high-privilege changes.
- Pinning dependencies/actions by suitable identifiers, verifying provenance and permission scope.
- Restricting repositories/environments allowed to request secrets.
- Restricting runner egress to deployment needs if infrastructure supports it.
- Controlling self-hosted runners, workspaces, and leftover credentials between jobs.

Never run code from untrusted pull requests inside a context carrying production secrets merely for testing convenience. An event running with elevated rights or a job permitted to check out code does not prove the code is safe.

### Dedicated Admin Credentials for Automation

Automation needs a dedicated identity with permissions scoped to its task, separated per environment. Never use personal admin accounts or a single full-privilege master-realm credential across every pipeline.

For each credential, record owner, purpose, managed resources, expiration, and revocation workflow. If a job only updates a test client in staging, those permissions must never also allow altering production authentication flows.

## 12. Bootstrap and Recovery Credentials Must Have Short Lifecycles

Keycloak provides methods to create temporary admin accounts for bootstrapping or recovery. Documentation states these accounts should exist only as long as needed and be deleted manually once safer administrative access is established. Startup bootstrap variables are not a mechanism to reset existing account passwords on every restart. [Keycloak — Bootstrapping and recovering admin access](https://www.keycloak.org/server/bootstrap-admin-recovery).

For bootstrap pipelines:

1. Create/supply temporary credentials via a managed source.
2. Allow only the designated job to fetch the value.
3. Establish long-term admin permissions per chosen workflow.
4. Verify new administrative access.
5. Delete the temporary account and revoke the unneeded provisioning source.
6. Keep credential-free audit logs.

Never leave bootstrap passwords in manifests because they are "one-time only." Values and accounts can persist far longer than expected if the final step is skipped or the job fails midway.

## 13. Test for Leaks on Both Success and Failure Paths

Use dummy test secrets without real data access, formatted realistically enough to exercise pipeline handling. After each scenario, inspect storage locations using tools running in an appropriately privileged scope; reports must not reprint discovered values.

| Test Scenario | Where to Inspect |
|---|---|
| Successful job | Logs, summaries, artifacts, rendered files, and caches |
| Missing secret | Error message only states missing field, without dumping environment |
| API returns error | Debug requests/responses contain no tokens, passwords, or Authorization headers |
| Malformed response | Parser does not print raw sensitive body on failure |
| Tool times out | Temporary files, crash dumps, and outputs remain protected |
| Secret with special characters | Not mutated, truncated on newlines, or exposed via shell expansion |
| Newly created credential | Does not leak through inter-step outputs or artifacts |
| Cleanup skipped due to killed job | Leftover runner/workspace exposes no out-of-scope data |

Repository scanning must cover history per audit objectives; artifact scanning must inspect final shared artifacts. Do not scan only unrendered templates.

Secret scanners may miss randomized client secrets or fields with custom names. Combine schema checks, policies, and data-path reviews. Scanners themselves must be configured not to emit discovered secrets into unprotected logs/reports.

## 14. If a Secret Appeared in Repositories or Outputs

Limit ongoing access and spread, while identifying the exposed credential to revoke or rotate it. Never treat deleting a log line or committing a file deletion as invalidating the old value.

Response steps to consider:

1. Identify the secret, environment, permission scope, and remaining validity window.
2. Revoke or reissue credentials in an order ensuring control and service recovery.
3. Update consumers, confirming the old value is rejected by the relevant mechanism.
4. Locate copies in history, artifacts, caches, registries, runners, and support systems.
5. Restrict or purge exposed data where manageable, preserving needed evidence within scope.
6. Inspect access logs and possible unauthorized changes.
7. Fix the leakage vector and re-test before using the new credential.

Issued tokens, existing sessions, and leaked private keys may require separate remedies. Rotating a client secret does not automatically revoke all prior access tokens; updating URLs or deleting logs does not recall already-copied data.

If Git history must be cleaned, coordinate across clones, branches, tags, and hosting services. GitHub advises revoking/rotating secrets first; rewriting history cannot revoke copies others already fetched. [GitHub Docs — Removing sensitive data](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).

## 15. Acceptance Criteria for a Deployment Path

A Keycloak administration or deployment pipeline must prove:

- The repository contains only structure, non-sensitive values, and permitted references.
- Builds do not require or receive production secrets unnecessarily.
- Secrets are supplied to the right environment, right job, and narrowly scoped identity.
- Command lines, shell traces, HTTP debug, and errors emit no values to output.
- Newly generated secrets receive the same protection level as input secrets.
- Artifacts/caches/images/state have clear permissions, retention, and data scope.
- Code and runners authorized to read secrets are isolated from untrusted code.
- Failure-path tests and verified revocation procedures are in place.

Keeping secrets out of configuration repositories and CI/CD outputs means controlling the entire data path, from provisioning source to point of consumption and intermediate copies. When pipelines emit only necessary evidence and secret values reach only the processes that need them, Keycloak automation remains reproducible, auditable, and operable without turning logs or artifacts into unintended credential stores.
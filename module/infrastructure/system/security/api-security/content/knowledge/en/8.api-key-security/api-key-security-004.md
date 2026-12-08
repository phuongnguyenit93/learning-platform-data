# Never Commit Keys to Source or Pipeline Logs

## 1. Why must API keys and secrets be managed separately?

API keys, client secrets, access tokens, signing keys, database passwords, and webhook secrets are all authentication credentials. Anyone who obtains a valid credential can call APIs, read data, create transactions, or deploy code with the permissions of the system that owns it. A key leaked in Git or pipeline logs can be copied and used from outside without needing to directly compromise the server.

Credentials often appear in many places across the development lifecycle:

- Source code, configuration files, `.env` files, README examples, test fixtures, and migration scripts.
- Git commits, pull requests, branches, tags, forks, patches, code reviews, and repository history.
- CI/CD variables, command lines, shell traces, build logs, test logs, artifacts, and caches.
- Dockerfiles, build arguments, image layers, container environments, crash dumps, and diagnostic bundles.
- Tickets, chats, pastes, screenshots, and shared documents.

A credential deleted from the current file can still exist in old commits, forks, caches, or stored logs. Therefore, the safety rule is never to put secrets into source, Git history, build output, or log contents in the first place. If a key has been exposed, treat it as no longer secret and handle it through the incident response procedure.

## 2. Identifying data that needs protection

Not every string that looks like a key has the same sensitivity level. Classify based on usability and the permissions the credential grants:

| Data type | Examples | Handling approach |
|---|---|---|
| API key with service access | Key calling payment, email, cloud, or AI services. | Store in a secret manager; restrict scope, quota, IP/audience if supported; rotate when needed. |
| OAuth client secret | Secret of a confidential client. | Store on server/secret manager; never package into SPAs, mobile apps, or publicly distributed desktop apps. |
| Access token / refresh token | Token accessing an API or renewing a session. | Never commit or log; restrict audience, scope, lifetime, and revocation capability. |
| Private signing key | Key signing JWTs, webhooks, or data. | Use KMS/HSM or protected key store; never store plaintext in repositories or pipelines. |
| Passwords and connection strings | Database password, Redis password, JDBC URL containing credentials. | Provision at runtime; mask/redact the entire value in logs and diagnostic configs. |
| Webhook secret | Secret verifying webhook signatures. | Manage like a cryptographic key; support rotation and secure signature verification. |
| Public identifier | Client ID, key ID, or secret name without authentication capability. | May appear in config if genuinely non-sensitive; still avoid confusing it with secrets. |

Variable names like `API_KEY`, `TOKEN`, or `PASSWORD` do not automatically prove data is a secret. Conversely, a sensitive value can be given a very ordinary name. Classify by function and actual permissions, not solely by field name.

## 3. Never put keys into source code or committed configs

### Insecure approach

```java
public final class PaymentClientConfig {
    // Illustrative fake value example; never use real keys here.
    private static final String API_KEY = "sk_example_do_not_use_123456";
}
```

Credentials in source can be replicated across every clone, fork, build, and deployment environment. A private repository does not eliminate risk: repository read permissions can change, developer machines can be compromised, or logs/patches can be shared externally.

Locations to avoid include:

- Constants in Java, JavaScript, Python, or other source code.
- `application.yml`, `application.properties`, and per-environment config files containing real values.
- `.env` files containing real keys, JSON credential files, `.p12`/`.jks` files with private keys, and export files from secret managers.
- Unit tests, integration tests, snapshots, fixtures, mock servers, or sample data using real keys.
- READMEs, onboarding docs, command examples, commit messages, issues, and pull request descriptions.
- URL query strings like `?api_key=...`; URLs are often recorded in access logs, proxy logs, browser history, and analytics systems.

### Safer approach

Source only references a config name or secret reference. The application receives the secret from the runtime environment through a secret manager, workload identity, or appropriate provisioning mechanism.

```yaml
# application.yml: declare only the property name, never put secret values.
payment:
  api-key: ${PAYMENT_API_KEY}
```

```java
@ConfigurationProperties(prefix = "payment")
public record PaymentProperties(String apiKey) {
    public PaymentProperties {
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalStateException("Payment API credential is not configured");
        }
    }
}
```

The example above only illustrates injecting configuration. In production, `PAYMENT_API_KEY` should be provisioned by a secret manager or deployment platform with restricted read access. Do not log property values when debugging configuration, dumping objects, or handling errors.

For applications needing to call third-party APIs, only a trusted backend should hold secret keys. If a key is embedded in JavaScript, a mobile app, or a binary distributed to users, attackers can extract it; obfuscation does not make a client-side secret truly secret.

### What `.gitignore` does and does not help with

Local secret files can be ignored:

```gitignore
.env
.env.*
!.env.example
*.p12
*.jks
secrets/
```

`.env.example` should only contain variable names and placeholder values, such as `PAYMENT_API_KEY=replace-me`. Ignore rules do not remove a file already tracked by Git from the index or history; already-committed files still need separate handling. Nor should `.gitignore` be relied upon as the sole barrier: secrets can be copied into other files or passed directly via the command line.

## 4. Never expose keys in pipeline logs

CI/CD often has access to repositories, registries, cloud accounts, and deployment environments. Pipeline logs can be retained for a long time, shared with many people, or automatically shipped to observability systems. A seemingly harmless debug command can print the entire environment and leak a slew of credentials.

### Common leak sources

- Shell tracing such as `set -x`, verbose mode, or debug commands printing expanded variable values.
- `echo`, `printf`, `env`, `printenv`, `set`, `export -p`, or commands dumping the full configuration.
- Passing keys directly in command-line arguments; process listings or diagnostic outputs can display arguments.
- Putting secrets into URLs, query strings, HTTP header dumps, curl verbose output, or exception messages.
- Failing tests printing full requests/responses, `ConfigurationProperties` objects, environments, or connection strings.
- Build tools printing resolved configurations; malicious plugins, scripts, or dependencies reading environment variables.
- Uploading logs, test reports, crash dumps, artifacts, caches, or Docker image layers containing expanded data.
- Pipelines enabling debug traces or sharing logs/artifacts more broadly than secret access permissions allow.

### Passing secrets in a controlled way

The example below illustrates a GitHub Actions job. The secret value is placed in the environment of only the step that needs it; the script does not print that value:

```yaml
jobs:
  integration-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Run integration tests
        env:
          PAYMENT_API_KEY: ${{ secrets.PAYMENT_API_KEY }}
        run: ./gradlew integrationTest
```

This is a syntax example for GitHub Actions; adapt it to your action/version pinning policy and CI platform in use. Provision secrets only to the jobs/steps that need them. For pull requests from forks or untrusted source code, never provide production credentials. Do not print variables, do not dump environments, and do not enable shell tracing around code handling secrets.

Do not rely entirely on CI masking features. Masking usually hides only the exact registered string; transformations like Base64, URL encoding, string slicing, adding spaces, or printing piece by piece can bypass filters. Masking is a damage-mitigation layer, not permission to print secrets.

### Rules for logs and errors

- Log the secret name, secret reference, key ID, or an approved fingerprint instead of the credential value.
- Do not log `Authorization`, `Cookie`, `Set-Cookie`, private keys, refresh tokens, passwords, or request headers containing secrets.
- When logging requests/responses, use an allowlist of necessary fields and redact sensitive fields before serialization.
- Do not concatenate secret values into exceptions, assertion messages, test reports, or error messages returned to clients.
- Disable verbose HTTP/TLS logging in production or configure tested sensitive-data filters.
- Restrict who can view logs, retention duration, download capabilities, and artifact sharing permissions.
- When debugging is needed, reproduce using low-privilege fake credentials in a test environment.

An example data-masking helper should only be viewed as an additional defense layer:

```java
private static String safeAuthorizationLog(String authorization) {
    if (authorization == null || authorization.isBlank()) {
        return "<absent>";
    }
    return "<redacted>";
}
```

In practice, it is better not to put sensitive headers into log objects in the first place. A redaction filter can miss differently cased header names, nested fields, or encoded data; a safe-logging allowlist is usually easier to control than a blacklist.

## 5. Managing secrets in CI/CD and the build process

### Storing API keys issued by your own system

Distinguish keys that the application **issues to authenticate callers** from keys that the application **receives from providers to call other services**:

- For high-entropy random keys issued by the system that only need to be compared when callers send them, store a secure hash of the key instead of plaintext. When creating a key, display the full value only once; store metadata such as key ID/prefix, owner, scope, expiration, status, and last-used timestamp. When authenticating, look up the record by key ID/prefix and compare hashes securely.
- For third-party credentials that the backend must retrieve to sign requests or call upstream APIs, a one-way hash is not enough. Store the value in a secret manager or protected encrypted store, restrict which workloads can read it, and never put it in databases/logs in plaintext.

In both cases, API keys must have scopes, quotas, expiration, and a revocation mechanism. Do not use the full key itself as a display ID in UIs or logs; use a non-sensitive prefix or separate key ID.

### Secret managers and least privilege

Store secrets in a dedicated vault such as a cloud secret manager, HashiCorp Vault, or the deployment platform's secret mechanism. The organization needs to control:

- Who can create, read, update, rotate, and revoke secrets.
- Which workloads can read which secrets, in which environments, and during what timeframes.
- Whether secrets are separated across dev, test, staging, production, and per application.
- Who accessed the secret, at what time, and from which workload.
- How long secrets are cached in memory, and how applications pick up new values upon rotation.

Do not use a shared production key across developer laptops, CI, staging, and all services. Each workload should have its own credential, narrow scopes, and appropriate quotas to limit blast radius if leaked.

### Prefer short-lived credentials

If the platform supports workload identity or federation, use workload identity to exchange for short-lived tokens rather than storing long-lived cloud access keys in CI. For example, OIDC federation allows pipelines to prove identity via issuer, repository, branch/environment, or bound claims; cloud IAM grants short-lived permissions according to policy.

This reduces the number of long-lived secrets that must be stored and rotated. However, trust policies must restrict to the exact repository, workflow, branch, or environment; an overly broad OIDC trust rule can still let unintended pipelines obtain credentials. Do not grant production permissions to every branch or every pull request.

### Do not package secrets into images or artifacts

Do not pass secrets via Docker `ARG` or write them to `ENV` in a Dockerfile for build-time use. Values can appear in metadata, layers, history, or remain inside the image. Use BuildKit secret mounts or provide secrets at runtime. Do not copy `.env`, keystores, or credential files into the build context; restrict the context with `.dockerignore`.

Artifacts and caches must be treated as potentially leakable data. Do not upload resolved config files, runner home directories, environment dumps, keystores, or reports containing real requests. Retain only necessary artifacts and set appropriate access permissions and retention periods.

### Segregating pipelines by trust level

- Pull requests running from forks may only use dummy data and dependencies without production access.
- Build/test jobs that do not need deploy credentials must not receive deploy credentials.
- Production deploy jobs run only after approvals and environment policies.
- Use dedicated or ephemeral runners for sensitive work; clean workspaces, temporary credentials, and caches after jobs.
- Pin critical actions/plugins/dependencies, control pipeline changes, and restrict third-party scripts running in jobs that have secrets.

## 6. Secret scanning and preventing leaks before push

Secret scanning should have multiple layers because no single tool catches every format or every leak path.

| Control layer | Timing | Goal |
|---|---|---|
| Developer review and pre-commit hook | Before commit | Detect secrets in diffs when remediation cost is low. |
| Local secret scanning | Before push | Scan staged files and optionally local history per policy. |
| Push protection/server-side scanning | On push or PR open | Block recognizable credentials before they enter the central repository. |
| CI secret scan | In pipeline | Scan diffs, source, configs, IaC, and relevant artifacts. |
| Periodic repository/history scan | Periodically | Detect old secrets, missed secrets, or newly added credentials. |
| Runtime detection and auditing | At runtime | Detect keys used from anomalous sources, times, or volumes. |

Tools can include built-in Git platform secret scanning, Gitleaks, TruffleHog, or organization-approved scanners. Rules and baselines must be configured carefully to reduce false positives; never put real secret values into allowlists or suppression files. When a false positive must be ignored, document the reason and suppress only the specific fingerprint/path following a review process.

Secret scanning has limitations: custom keys may not match patterns; encoded or split secrets may go undetected; tools do not prove whether a key is still active. A "no findings" result does not replace proper secret management.

## 7. If a key has already been committed or appeared in logs

Treat it as a credential incident. Deleting the secret line from the current file is not enough.

1. **Revoke or disable the exposed key immediately:** use the management console/API of the provider or issuing system. If service continuity is required, create a replacement credential with least privilege and switch the application to the new key before revoking the old one when procedure allows.
2. **Determine the scope:** which environment the key belongs to, what permissions it has, which commits/branches/tags/forks/logs/artifacts/caches contain it, who could read it, and how long it was exposed.
3. **Investigate usage:** examine audit logs, IPs/identities, timestamps, APIs called, quotas, and resulting side effects. Consider activity not visible in logs as not ruled out if logs are incomplete.
4. **Reissue and restrict permissions:** create a new key dedicated to the needed workload; reduce scope/quota; update the secret manager and pipeline; confirm the application works with the new credential.
5. **Clean up copies:** remove the secret from current source, Git history, branches/tags, PR diffs, artifacts, caches, and logs as supported by the platform. Rewriting history requires coordinating with repository maintainers because it affects clones/forks and active contributors.
6. **Re-verify:** run secret scans across the working tree and history within scope; verify the old key is no longer accepted; verify pipelines do not continue printing secrets.
7. **Document and improve:** create a timeline, root cause, blast radius, remediation actions, and add missing push protection, policies, or tests.

The priority order is disabling credential usability first, then cleaning up copies. Rewriting Git history or deleting logs cannot make a key that has already been copied safe again. If the key belongs to a partner or customer, execute notification procedures per contracts and organizational incident policy.

## 8. Example of a secure pipeline workflow

A deployment pipeline should fetch credentials just in time, use them within a narrow scope, and never write values to output:

```mermaid
flowchart TD
    A[Pull request / commit] --> B[Secret scan on diff]
    B -->|Secret detected| C[Block pipeline and handle credential]
    B -->|None detected| D[Build and test with dummy data]
    D --> E[Artifacts contain no secrets]
    E --> F{Allowed to deploy?}
    F -->|No| G[End job]
    F -->|Yes| H[Workload identity / secret manager]
    H --> I[Receive short-lived credential or runtime secret]
    I --> J[Deploy with least privilege]
    J --> K[Redacted logs + audit]
```

Pipelines must ensure secrets are not passed to jobs that do not need them. If multiple jobs share a workspace, check whether temporary files and environment variables are cleaned up properly. Never use the log of an earlier job as a place to exchange secrets between jobs.

## 9. Testing and monitoring

Secret controls need to be tested using clearly marked fake values, never with real production keys.

| Test case | Action | Expected result |
|---|---|---|
| Secret in staged file | Add a fake string with a secret pattern to a file and run pre-commit/scan. | Scanner detects or blocks according to policy. |
| Secret in Git diff | Try pushing a commit containing a fake credential. | Push protection or CI scan detects it. |
| Secret in logs | Run a test job with a fake secret variable and trigger a controlled error. | Logs/reports contain neither the original value nor easily reversible variants. |
| Shell tracing | Enable debug in a test environment and verify policy prevents printing secrets. | Sensitive jobs do not trace commands containing secrets; pipeline policy detects dangerous configs. |
| Pull request from fork | Create a PR from an untrusted source. | No production secrets or deploy permissions are granted. |
| Artifacts and caches | Inspect uploaded files and caches after build. | No `.env`, keystores, environment dumps, or credentials. |
| Secret manager permissions | Workload without permission tries to read another service's secret. | Access is denied and an audit event is recorded. |
| Rotation | Replace key per procedure and revoke old key. | Workload switches to new key; old key can no longer authenticate. |
| Incident simulation | Use a fake key marked as compromised. | Runbook identifies revoke, investigation, and verification actions. |

Monitoring should record secret access by principal/workload, secret reference, read/rotate/revoke actions, timestamp, and result. Watch for keys used from unfamiliar sources, request spikes, quota breaches, unusual secret access permissions, and rotation failures. Do not log the secret value itself in audit logs.

## 10. Checklist for repositories and pipelines

- [ ] Source code contains only config names or secret references, never real credentials?
- [ ] `.env`, keystores, credential files, and sensitive outputs are ignored from Git?
- [ ] `.env.example` and test fixtures contain only dummy data?
- [ ] Keys are never passed via URLs, command-line arguments, commit messages, or pull requests?
- [ ] Pipelines do not dump environments, echo secrets, or enable shell tracing around secrets?
- [ ] Logs, test reports, artifacts, caches, and Docker images contain no secrets?
- [ ] CI provisions secrets only to the right jobs/steps and never to untrusted pull requests?
- [ ] Secrets are stored in a secret manager or equivalent protected mechanism with least privilege?
- [ ] Workload identity/short-lived credentials are preferred when supported by the platform?
- [ ] Secret scanning runs before commit/push, on the server, and in CI?
- [ ] Rotation, revocation, auditing, and a leaked-key runbook are in place?
- [ ] New/old keys are managed separately by service, environment, and scope?

Never committing keys to source or pipeline logs is a requirement across the entire development lifecycle. Secret managers, workload identities, least privilege, secret scanning, and log redaction help reduce the chance of leakage; revocation/rotation procedures help limit damage if a credential is still exposed. Each endpoint and workload needs its own credential, clear permissions, and usage monitoring.

# Keeping Secrets Out of Source, Reports, and Public Artifacts

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, test runs frequently require credentials to call APIs, access databases, read package registries, connect to sandbox services, or provision temporary environments. Values such as passwords, API tokens, private keys, certificates, signing keys, session cookies, and connection strings containing credentials are all **secrets**. If a secret appears in source code, test fixtures, logs, reports, screenshots, or publicly shareable artifacts, unauthorized parties may use it to access systems or data.

The core principle is to supply secrets only to the right process, in the right environment, at the right time, and with the minimum required scope. Source code should only reference configuration names or secret references; the secret management system supplies values at runtime. Reports and artifacts must contain only the evidence needed for investigation, never reusable credentials. Whenever a secret is exposed, treat it as a security incident: revoke or rotate it, investigate its usage scope, and check all distributed copies.

## 1. Distinguishing Secrets from Ordinary Configuration

Not every configuration value is a secret. Proper classification determines what can live in a repository and what requires protection.

| Data Type | Examples | Management Approach |
|---|---|---|
| Non-sensitive configuration | Service name, port, timeout, non-secret feature flags | May be stored in source or versioned config if policy permits |
| Authentication secrets | Passwords, API tokens, OAuth client secrets, session cookies | Secret manager or secure credential injection mechanisms |
| Cryptographic keys | Private keys, signing keys, encryption keys | KMS/HSM or secret manager with access control and auditing |
| Certificates and credential bundles | Client certificates with private keys, sensitive trust material | Certificate store or secret manager; manage expiry and rotation |
| Sensitive data | PII, payment data, production data | Data governance, masking/tokenization, and access control; do not treat all sensitive data as secrets by default |
| Secret references | Secret names, paths, or vault identifiers | May be stored in config provided the reference itself grants no access |

A string such as `PAYMENT_API_URL` is typically configuration; `PAYMENT_API_TOKEN` is a secret. A connection string may contain a non-sensitive hostname and database name yet still be a secret if it embeds a username/password. Evaluate based on whether the string grants access or bypasses access controls, not solely by variable name.

## 2. Where Secrets Commonly Leak in the Testing Lifecycle

Secrets can traverse multiple layers from developer machines to CI/CD and evidence storage:

- Source code, configuration files, test helpers, fixtures, snapshots, and scripts.
- `.env` files, temporary files, shell history, command-line arguments, and process environments.
- Pull requests, commit messages, review comments, issues, or chat logs.
- CI variables, job traces, debug outputs, runner workspaces, and caches.
- Test reports, stack traces, HTTP dumps, database dumps, and application logs.
- Screenshots, browser videos, HAR/network captures, and trace spans.
- Build artifacts, packages, container layers, test bundles, and crash dumps.
- Downloaded artifacts, ticket attachments, files shared with vendors, or public pages.

Secrets are not dangerous only when printed in plaintext. Tokens can appear inside URL query strings, Basic Authorization headers, cookies, JSON responses, dumped environment variables, encoded values, or parts of connection strings. Screenshots can expose credentials inside form fields or developer tools.

## 3. Never Put Secrets in Source Code or Repositories

Never hardcode secrets in application code, test code, Dockerfiles, workflows, notebooks, READMEs, fixtures, or committed configuration files. Unsafe example:

```ts
// Do not do this: credentials are stored in source history.
const apiToken = "REPLACE_WITH_A_REAL_TOKEN";
const databaseUrl = "postgres://user:password@db.example.invalid/test";
```

Replace with configuration references supplied at runtime:

```ts
const apiToken = process.env.PAYMENT_API_TOKEN;
if (!apiToken) {
  throw new Error("Missing PAYMENT_API_TOKEN");
}
```

The snippet above only illustrates reading configuration. In production systems, verify that the variable comes from a trusted source, has an appropriate scope, and is not printed to logs when missing or invalid. Error messages should mention only the variable name or secret reference, never the secret value.

For local development, a local `.env` file may be used, provided files containing real values are excluded from version control. Commit a template file containing only variable names and instructions:

```dotenv
# .env.example - placeholders only, no credentials.
PAYMENT_API_TOKEN=
TEST_DATABASE_URL=
OAUTH_CLIENT_SECRET=
```

Example `.gitignore`:

```gitignore
.env
.env.*
!.env.example
*.pem
*.key
secrets/
```

Adapt ignore patterns to your repository's conventions. Do not make ignore rules so broad that they accidentally exclude template files or documentation needing review. Importantly, `.gitignore` only prevents untracked files from being added; it does not remove already committed files or secrets present in Git history.

## 4. Using a Secret Manager or Platform Credential Mechanism

Secrets should be stored in a system designed to protect and manage credential lifecycles, such as a cloud secret manager, internal vault, KMS/HSM, or CI-integrated secret store. Source code and pipelines hold only references or secret names.

A suitable secret manager typically supports:

- Encryption at rest and in transit.
- Access control by identity, role, project, environment, and secret path.
- Audit logs for reading, updating, rotating, and revoking secrets.
- Versioning and controlled rotation.
- Issuing temporary or dynamic credentials if supported.
- Expiration policies and upcoming-expiry alerts.
- Separation between secret administration and secret usage permissions.

Do not grant read access to the entire vault to every runner just because one job needs one token. Scope tightly by service and environment; each job should receive only the secrets its tests actually require.

## 5. Preferring Short-Lived Credentials and Federated Identities

When supported by the platform, prefer short-lived credentials issued via workload identities or OpenID Connect (OIDC) instead of long-lived access keys stored in CI settings. The CI job authenticates with an identity provider, receives a token with restricted audience/scope, and exchanges it for temporary credentials scoped to the target resource.

Benefits of short-lived credentials:

- Reduces the window during which an exposed credential can be exploited.
- Eliminates copying a long-lived access key across multiple repositories or runners.
- Can be constrained by project, branch, environment, workflow, or service account.
- Simplifies session revocation and tracing the originating identity of access.

OIDC is not automatically secure if the trust policy is overly broad. Verify issuer, audience, subject, repository/project, branch, or environment claims per platform capabilities. Never allow arbitrary branches or forks to receive production deployment credentials.

If static secrets must be used, define expiry, least privilege, owner, rotation schedule, and revocation procedures. Never reuse the same credential across local, CI, staging, and production.

## 6. Supplying Secrets Safely in CI/CD

CI/CD pipelines involve multiple jobs, workers, and artifacts. Each pipeline must receive only the secrets appropriate to its execution context.

Practical guidelines:

1. Use platform-supported secret stores or retrieve secrets from a vault via workload identity.
2. Supply secrets only to jobs that require them; avoid passing an entire secret set at the workflow level unnecessarily.
3. Separate credentials by environment and service; test jobs must not use production credentials.
4. Restrict which jobs can access secrets by branch, protected environment, and approval gates.
5. Never expose secrets to pipelines triggered from untrusted forks or pull requests.
6. Never leave secrets in artifacts, caches, output variables, or uploaded files.
7. Disable debug logging or shell tracing in sections handling credentials.
8. Clean up temporary files and sensitive workspaces after the job per runner policy.
9. Use isolated runners for high-privilege jobs; avoid untrusted shared runners.
10. Record which secret reference/version was used without logging the secret value.

Conceptual workflow example:

```yaml
jobs:
  integration-test:
    environment: staging-test
    permissions:
      id-token: write
      contents: read
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Exchange workload identity and run test
        run: ./scripts/run-integration-with-credential.sh
      - name: Publish redacted test summary
        if: always()
        run: ./scripts/publish-redacted-test-summary.sh
```

This is an illustrative example. The script `run-integration-with-credential.sh` represents authenticating via workload identity, fetching a short-lived credential from a secret broker, and passing it directly to the test process without writing it to logs or artifacts. OIDC/secret-injection syntax and mechanics depend on your CI platform; do not copy this template verbatim without configuring trust policies, protected environments, and least-privilege permissions. If the platform uses static secrets instead of OIDC, inject secrets only in the step that genuinely needs them and constrain permissions/lifetimes by policy.

## 7. Controlling Secrets in Pull Requests and Fork Pipelines

Pull requests from forks or untrusted branches may alter workflows, test scripts, or dependencies to attempt reading and exfiltrating secrets. Therefore:

- Never supply production secrets to fork pipelines.
- Never run workflows with write or deploy permissions against unreviewed code.
- Separate validation that needs no secrets from integration tests that require credentials.
- Use sandboxes or fake services for external pull requests.
- Run high-privilege jobs only after code approval and in accordance with branch/environment protection policies.
- Review all changes to workflows, permissions, actions/plugins, and invoked scripts.
- Pin actions/dependencies to trusted revisions as required by policy.

Do not assume secret masking protects credentials if code running inside the job can read the secret. Malicious scripts can encode or transmit secrets over the network without printing the raw string. The critical security boundary is controlling which code is permitted to run with credentials.

## 8. Keeping Secrets Out of Logs and Test Reports

Logs and reports are typically shared more broadly than the test execution environment. Log only the data necessary for investigation. Never log entire requests/responses if they contain Authorization headers, cookies, tokens, or sensitive data.

Control points:

- Redact `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, and custom headers carrying credentials.
- Strip tokens, passwords, and connection strings from exception messages.
- Never dump all environment variables when debugging.
- Mask sensitive query parameters before logging URLs.
- Never print full configuration objects if they contain secrets.
- Avoid logging request/response bodies containing unnecessary credentials or PII.
- Configure loggers and test reporters to mask sensitive data across multiple layers.
- Inspect logs from both the test runner and supporting services.

Simple header redaction example for logs:

```ts
function redactHeaders(headers: Record<string, string>) {
  const sensitive = new Set([
    "authorization",
    "proxy-authorization",
    "cookie",
    "set-cookie",
    "x-api-key"
  ]);

  return Object.fromEntries(
    Object.entries(headers).map(([key, value]) => [
      key,
      sensitive.has(key.toLowerCase()) ? "[REDACTED]" : value
    ])
  );
}
```

This is only an illustrative safeguard, not a complete filter. Custom header names, tokens inside bodies or query strings, nested objects, binary payloads, and other formats can still slip through. Use centralized, schema-aware redaction mechanisms and test them with synthetic data matching secret patterns.

## 9. Protecting Screenshots, Videos, Traces, and Network Captures

Visual and trace artifacts can leak secrets even when text logs are masked:

- Login page screenshots may capture token or password values.
- Browser videos may record credentials being pasted.
- HAR files may store request headers, cookies, and bodies.
- Trace spans may record sensitive URL queries or request attributes.
- Crash dumps or heap dumps may contain secrets residing in memory.

Before uploading artifacts:

1. Identify what data your reporter/capture tool collects.
2. Disable capturing sensitive request bodies or headers when unnecessary.
3. Apply masking/screenshot redaction over input fields and identifying information.
4. Filter query parameters and span attributes.
5. Verify access controls, retention periods, and public link exposure.
6. Share only approved artifacts; keep sensitive copies in restricted storage if genuinely needed for investigation.

Do not assume internal artifacts are safe to make public. Internal access must also follow least privilege and retention limits.

## 10. Managing Test Data and Synthetic Credentials

Tests should use synthetic data and dedicated test-environment credentials. Never copy production passwords, access tokens, private keys, or session cookies into fixtures to make tests "realistic."

Appropriate alternatives:

- Provision dedicated test accounts with least privilege and non-real-user data.
- Use vendor-provided sandbox credentials isolated from production.
- Use fake tokens or stubs in unit/component tests when real authentication is unnecessary.
- Use temporary or dynamic database credentials for integration jobs.
- Use synthetic PII and fake payment data following test rules.
- Reset or expire credentials after tests when supported by the platform.

Fake tokens should still follow recognizable formats so secret scanners do not confuse them with real credentials, or be placed under controlled allowlists. Never use an expired real token as a public fixture; old credentials may retain access in other systems or reveal sensitive formats.

## 11. Controlling Secret Access and Scope

Apply the principle of least privilege:

- A test job should only have permission to call APIs and resources needed for that test.
- Credentials should only hold access to the test project, tenant, namespace, or database.
- Avoid administrator rights if tests only need to read or write a narrow set of resources.
- Separate secrets across environments: local, CI, integration, staging, and production.
- Limit lifetime and reusability.
- Separate permissions to read secrets, modify secrets, and administer policies.
- Record audit logs for credential access and changes.
- Review permissions periodically and revoke credentials lacking an owner or purpose.

If multiple tests share a single credential, compromising one test impacts the entire suite. Where possible, issue credentials per job/run or worker to shrink the blast radius. Under parallel execution, avoid sharing mutable-state accounts across workers if it causes contention or hinders traceability.

## 12. Managing Secrets in Containers, Images, and Build Artifacts

Never pass secrets via Docker build arguments or write secrets into image layers. Build arguments can appear in metadata, build history, or caches depending on the builder; files copied in and deleted in a subsequent layer still persist in the earlier layer.

Principles:

- Build images without runtime credentials whenever possible.
- Use build-system-supported secret mounts when credentials are required during build, with bounded scope and lifetime.
- Never `COPY` `.env` files, private keys, or vault exports into images.
- Never leave secrets inside packages, source maps, test bundles, or generated configs.
- Inspect image layers, package contents, and artifacts before publishing.
- Avoid writing secrets into caches shared across different projects or tenants.
- Use runtime injection from a secret manager or orchestrator.

A secret file deleted in a Dockerfile after being added to a layer is not removed. Remove the secret from the build process, rebuild a clean image, and revoke the credential if its value was ever embedded into an artifact.

## 13. Secret Scanning in the Development Workflow

Secret scanning detects credentials accidentally added to source or artifacts. It can be deployed at multiple checkpoints:

| Checkpoint | Objective | Action on Detection |
|---|---|---|
| Pre-commit/local hook | Catch early before committing | Block commit, guide developer to use secret manager |
| Pull request | Scan diffs and new files | Block merge per policy, create finding with owner |
| CI repository scan | Periodically scan source tree and history | Triage finding and determine if secret is active |
| Container/package scan | Inspect layers, bundles, and packages | Block publish or pull down artifact containing secret |
| Artifact/report scan | Detect credentials in logs, reports, and attachments | Restrict access, redact, and trigger incident response |
| Public repository monitoring | Detect publicly exposed secrets | Revoke immediately, investigate, and clean history per procedure |

Scanners can yield false positives and false negatives. Never ignore a finding merely because the filename looks like a test fixture; verify whether it is a clear placeholder or a usable credential. Allowlists must be scoped by fingerprint, file, rule, and expiration; never create blanket ignores for entire test or report directories.

Secret scanning does not replace access control design. A secret can still leak through runtime logs or memory unseen by source scanners.

## 14. Handling Secrets Already Committed or Made Public

If a secret is committed, deleting the line in a subsequent commit is not enough. The credential may still remain in Git history, forks, clones, caches, pull request diffs, artifacts, and mirrors.

Response procedure:

1. Identify the secret type, target system, owner, and permission scope.
2. Assess whether the credential is active or already revoked; never test it by attempting unauthorized logins.
3. Revoke or rotate immediately according to risk severity; prioritize disabling usage before cleaning history.
4. Inspect audit logs for anomalous access during the potential exposure window.
5. Locate everywhere the secret appeared: repository history, branches, forks, CI logs, caches, artifacts, reports, packages, and public links.
6. Restrict access or remove public artifacts following incident response procedures.
7. Scrub history and copies per repository policy; coordinate with owners because rewriting history impacts other clones and branches.
8. Re-scan all possible locations and verify the old secret no longer works.
9. Document the incident, root cause, impact scope, and preventive measures.

The priority order is to invalidate the exposed credential first, then clean up copies. Rewriting Git history cannot guarantee deletion of every clone, cache, or download; rotating/revoking renders the old value powerless.

## 15. Secret Rotation and Lifecycle

Secrets need an owner, purpose, scope, expiration, and replacement process. A lifecycle may include:

1. **Provision:** create the secret in the secret manager with least privilege.
2. **Distribute:** provide a reference or temporary credential to authorized workloads.
3. **Use:** use only in required jobs/processes; never write values to logs or artifacts.
4. **Monitor:** track access, expiry, authentication errors, and anomalous behavior.
5. **Rotate:** generate a new value, update consumers, verify operation, then invalidate the old value.
6. **Revoke:** revoke immediately if exposure is suspected or access is no longer needed.
7. **Audit/retire:** retain history and remove unused references/permissions.

For scheduled rotations, avoid abrupt uncoordinated swaps that disrupt tests and releases. Use a brief overlap procedure when supported by the platform: create the new credential, migrate consumers, verify, and then revoke the old credential. If a secret was compromised, do not extend the overlap window unnecessarily.

## 16. Designing Tests to Verify No Secret Leakage

Security checks can be added for the pipeline and test harness itself:

- Create fake canary tokens without real permissions to verify loggers and reporters perform redaction.
- Send requests with synthetic headers and verify reports do not contain the canary value.
- Trigger exceptions containing sensitive markers in a test environment and verify outputs are masked.
- Verify screenshots/videos do not capture values in sensitive fields.
- Scan post-test artifacts with a secret scanner.
- Verify images/packages contain no `.env` files, private keys, or secret patterns.
- Confirm fork PR jobs do not receive protected-environment secrets.
- Verify service account permissions are limited strictly to the test scope.

Canary tokens must be synthetic non-privileged data created solely for redaction testing and must not collide with real credentials. Tests must not broadcast markers to external public systems if doing so could trigger false alerts or disclose internal information.

## 17. Common Mistakes

- Hardcoding tokens or passwords in source code, tests, or fixtures.
- Assuming `.gitignore` removes secrets already committed.
- Using the same credentials across local, CI, staging, and production.
- Passing secrets via Docker build arguments or baking them into container layers.
- Believing CI masking catches all encoded or partial outputs.
- Granting secrets to workflows triggered from forks or untrusted code.
- Dumping full environments or raw requests/responses while debugging.
- Uploading HARs, screenshots, videos, or traces without checking for sensitive data.
- Deleting a secret from a file without rotating/revoking the credential.
- Defining overly broad scanner allowlists that mask real findings.
- Leaving credentials without owners, expiries, or rotation policies.
- Putting production data or credentials into test sandboxes for realism.

## 18. Pre-Test and Pre-Publish Artifact Checklist

- [ ] Source code, workflows, fixtures, and documentation contain no real secrets.
- [ ] Local `.env` and key files are untracked; template files contain placeholders only.
- [ ] Secrets are retrieved from a secret manager or controlled workload identity.
- [ ] Credentials have appropriate scope, environment, owner, and lifetime.
- [ ] Jobs from forks or untrusted code receive no protected secrets.
- [ ] Secrets are not passed via command-line arguments, shell history, or debug output when safer options exist.
- [ ] Loggers and reporters mask Authorization, cookies, tokens, passwords, and connection strings.
- [ ] Screenshots, videos, HARs, traces, crash dumps, and test reports are checked before uploading.
- [ ] Test data is synthetic/sandboxed and contains no production credentials.
- [ ] Images, packages, caches, and artifacts contain no secrets in layers or bundles.
- [ ] Secret scanning runs at appropriate checkpoints and findings have assigned owners.
- [ ] Allowlists have narrow scope, justification, and review expiration dates.
- [ ] Rotation/revocation and incident response procedures are defined.
- [ ] Artifacts are shared only on a need-to-know basis, with retention limits and auditing.
- [ ] Canary tests exist to verify redaction and pipeline access boundaries.

## 19. Example Safe Workflow for an Integration Test

Suppose an integration test needs to call a payment sandbox. An appropriate flow:

1. Developers run unit tests using stubs, requiring no credentials.
2. Pull requests run static tests and contract tests requiring no secrets.
3. Once code is approved per policy, a protected CI job authenticates using workload identity.
4. The job obtains short-lived credentials scoped strictly to the sandbox project.
5. Tests receive credentials via secret injection; loggers mask sensitive headers and responses.
6. The test report records only test ID, status, request correlation ID, and redacted results.
7. An artifact scan inspects logs, reports, and bundles prior to upload.
8. When the job ends, credentials expire or are revoked; sensitive workspaces are cleaned up per runner policy.
9. The dashboard stores run ID, secret reference/version, and environment metadata—never the secret value.

This flow lets teams trace which credential type and environment were used without putting secret values into reports. If deeper investigation is required, keep filtered traces in restricted-access storage with short retention per policy.

## 20. Exposed Secret Response Checklist

- [ ] Record where and when the secret was found, the repository/artifact/report, and secret type.
- [ ] Identify the owner, target system, permissions, and potentially impacted scope.
- [ ] Revoke or rotate the credential according to urgency.
- [ ] Inspect audit logs for suspicious access.
- [ ] Inventory all branches, forks, clones, CI logs, caches, artifacts, packages, and public copies that may hold the secret.
- [ ] Restrict access or take down public copies following incident procedures.
- [ ] Clean history and copies through coordinated procedures.
- [ ] Re-scan and confirm the old credential is no longer valid.
- [ ] Fix the failing test, scanner, redaction rule, or policy.
- [ ] Document root cause, impact scope, and preventive actions.

Keeping secrets out of source, reports, and public artifacts is a continuous requirement across the testing lifecycle. Secret managers, workload identities, least privilege, and short-lived credentials reduce exposure risk; redaction, scanning, and artifact inspection keep sensitive data out of shared locations; rotation/revocation and auditing support rapid response when incidents occur. When every job receives only the credentials it needs and all evidence is vetted before publication, teams preserve reproducibility and traceability without turning reports or artifacts into secret distribution channels.
# Do Not Embed Secrets in Source

> **Chapter:** Case study secrets  
> **Module:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Orientation:** Apply least privilege, secure defaults, defense in depth, and fail-secure error handling; identify trust boundaries, reduce attack surface, and evaluate architectural decisions before deployment.

## 1. Problem: One Line of Configuration Can Become a Security Incident

Suppose the online learning platform team has an `enrollment-api` service that needs to connect to PostgreSQL and verify payment webhooks. A developer quickly writes:

```typescript
// ANTI-PATTERN: never put code like this into a repository.
const dbPassword = "real-password-from-prod";
const webhookSigningKey = "real-signing-key-from-provider";
```

These two values are illustrative placeholders, not usable credentials. However, if replaced with real values, risk arises the moment they are committed: repository readers, CI/CD systems, code mirroring tools, builds, images, logs, backups, or distributed Git histories can all retain copies of the secret.

A **secret** is data that must be kept confidential to protect an access right, a signing/verification operation, or other sensitive information. Examples: database passwords, privileged API keys, refresh tokens, private keys, webhook HMAC secrets, and service account credentials.

**Core principle:** source code describes **how to use a secret**, not **live secret values**. Secrets must be delivered at runtime or at the exact step needed, from a trusted source, within the narrowest privilege scope, and under a controlled issuance–rotation–revocation lifecycle.

Merely moving a secret from a code string into a config file still committed to the same repository **fails the objective**. Preventing embedded secrets must cover source code, revision history, test fixtures, scripts, IaC files, CI, containers, clients, and published artifacts.

### Learning Objectives

After completing this lesson, learners will be able to:

1. Identify types of secrets and where they can leak into source/build/runtime.
2. Explain why `.gitignore`, private repositories, or simple encryption are insufficient to resolve all risks.
3. Design trust boundaries across code, CI/CD, secret managers, runtime, and external services.
4. Choose secret delivery methods based on workload identity, least privilege, TTL, rotation, and auditing.
5. Write code that receives secrets at runtime without hardcoding, logging, or exposing them in responses.
6. Distinguish true secrets from public identifiers and scenarios where public clients cannot keep secrets.
7. Handle committed or leaked secrets in the proper order: isolation, rotation, history inspection, and recurrence prevention.
8. Design tests and review checklists for a real API service.

## 2. Distinguishing Secrets, Identifiers, and Configuration Data

Not every key-like string needs to be kept secret. Proper classification prevents misdirected protection or real data exposure.

| Data type | Example | Must be secret? | How to handle |
|---|---|---|---|
| **Privileged credential** | Database password, bearer token, cloud access key | Yes | Never commit; deliver over protected channels; rotate/revoke |
| **Private key** | Private key for signing tokens/certificates | Yes | Protect in appropriate KMS/HSM/secret store; restrict key usage rights |
| **Webhook signing secret** | HMAC secret from provider | Yes | Provide only to valid verifiers; never ship to frontend |
| **Encryption key/DEK** | Key decrypting internal data | Yes | Manage lifecycle and decrypt permissions; keep out of code/logs |
| **Confidential OAuth client secret** | Backend application secret | Yes | Place only in components capable of protecting credentials |
| **Public OAuth client ID** | Application ID | Usually no | May reside in public config, though still guard against callback spoofing |
| **Public API endpoint/hostname** | `https://api.example.org` | Not necessarily | May be configured in code; do not confuse with a credential |
| **Public verification key** | Public key for verifying signatures | Not confidential itself | Must ensure correct issuer/trust root and prevent tampering |
| **Secret reference** | `prod/learning/enrollment/db` | Contains no secret bytes, though topology may be sensitive | Configurable; manage access permissions and avoid unnecessary disclosure |
| **Fake test fixture** | `DUMMY_TEST_TOKEN_NOT_VALID` | Holds no real authority | Acceptable when guaranteed fake and never reused in production |

Point to remember: a **non-secret** value still requires **integrity**. For example, a JWT verification public key can be public, yet if an attacker substitutes a trusted key, the system may accept forged signatures.

A “test token” used once in production becomes a real credential. Neither the filename `test` nor the prefix `dummy` determines sensitivity; **the ability to perform actions in the system does**.

## 3. Why Private Repositories Are Still Unsuitable for Storing Secrets

A private repository reduces who can access it, but does not guarantee secrets remain undistributed or short-lived.

Common leakage paths:

- Readers with repository access who do not need production access still see credentials.
- Code is cloned to workstations, CI runners, partner machines, or backup tools.
- Pull requests, commit diffs, code reviews, notification emails, and search indexes store copies.
- CI artifacts, Docker build contexts/layers, source maps, or published packages can include secrets.
- A repository may be made public, forked, or synced to another platform.
- Developers copy snippets into tickets, documentation, chat, or external analysis tools.
- Even after a line is deleted, commits/tags/branches and existing clones can retain old values.
- A compromised Git account can read secrets across many systems if source holds multiple credentials.

**Source read permission and production secret usage permission are two distinct scopes.** Least privilege requires not granting the latter merely because someone needs the former.

### Common Mistake

> “The repository only has 12 members, so putting the password in the config file is fine.”

It is not fine. If one member or CI runner is compromised, an attacker obtains credentials without even attacking the secret manager or live runtime environment. Moreover, credentials in Git are hard to rotate because multiple components may depend on an old copy.

## 4. Threat Model: Once an Attacker Gets the Secret, What Can They Do?

Assessment must start from **the authority the secret unlocks**, not merely where it sits.

| Actor / exposure path | Assumed capability | Consequence if secret is over-privileged |
|---|---|---|
| Source reader without runtime access | Clones repository or inspects history | Accesses databases/cloud beyond job duties |
| Compromised CI runner | Reads build vars, workspace, or artifacts | Obtains production credentials, injects forged data |
| Lost developer workstation | Holds checkouts and cached config files | Uses unexpired tokens, extracts DB |
| Client downloading web/mobile app | Inspects JS bundle, network, binary, resources | Extracts keys embedded in frontend |
| Compromised runtime workload | Reads secrets issued to that process | Lateral movement if keys are shared or overly broad |
| Person with log read access | Queries logs/traces/crash reports | Reuses live tokens or credentials |
| Attacker controlling a pull request | Edits build/test scripts or dependencies | Exfiltrates CI secrets if workflows lack trust boundaries |
| Person with IaC state read access | Downloads state or plan/debug output | Captures unprotected credentials/ciphertext and metadata |
| Attacker holding build/image | Analyzes layers, binaries, or source maps | Finds keys/credentials embedded during build |

### Three Questions to Evaluate

1. **Confidentiality:** Who can view the secret value outside the component that needs it?
2. **Authorization:** With that secret, what can an attacker do to databases, cloud APIs, payment providers, or secret stores?
3. **Lifecycle:** When exposure is detected, can you revoke, replace, segregate permissions, and prove the old value is invalid?

Do not merely check whether a secret appears in a file; evaluate the **blast radius** if an account or credential is compromised.

## 5. Trust Boundaries Across Source, Build, Deploy, and Runtime

A proper design separates distinct management domains:

```mermaid
flowchart LR
    D["Developer + source repository"] -->|Code, manifests, secret references| C["CI / build"]
    C -->|Secret-free artifact| A["Artifact registry"]
    A --> R["Runtime workload"]
    I["Workload identity / IAM"] -->|Short-lived identity| R
    R -->|Authenticated request| S["Secret manager / KMS"]
    S -->|Scoped secret or key operation result| R
    R -->|TLS + credential| B["Database / payment API"]
    L["Audit / telemetry"] -.-> R
    L -.-> S
```

**Diagram principles:**

- Source and artifacts carry **code plus configuration references**, never production secrets.
- CI receives only secrets genuinely required for a **specific build/deploy step**, never default access to read all runtime secrets.
- Runtime proves its workload identity before receiving secrets; the secret manager verifies the principal and policy.
- Where possible, use **federated identity, managed identity, workload identity**, or short-lived credentials instead of static secrets.
- Only workloads that need a secret have read permission; separate `dev`, `staging`, and `prod` environments.
- Telemetry receives limited metadata and **never collects secret values**.

### What Cannot Be Guaranteed

If a process genuinely needs to read a plaintext database password to connect, compromising that process can expose that password. A secret manager cannot turn a compromised process into a fully trusted environment.

Therefore, simultaneously reduce **credential permissions**, **validity lifetime**, **network paths to targets**, **callable features**, and improve **revocability**. For operations performable via remote signing/decryption, consider KMS/HSM so workloads receive only **scoped key-usage rights** without receiving private key bytes.

## 6. Establishing Security Invariants Before Editing Code

An **invariant** is something that must hold across every execution path, including failed builds, restarts, rollbacks, and secret transitions.

| Code | Invariant | How to gather evidence |
|---|---|---|
| SEC-SRC-01 | No live production credentials in source, test fixtures, manifests, or shared history | Secret scans, reviews, history remediation workflow |
| SEC-SRC-02 | Frontend/mobile never receive credentials meant for confidential backends | Bundle/binary analysis, API tests |
| SEC-RUN-01 | Each workload retrieves only secrets matching its role and environment | IAM policies and negative tests |
| SEC-RUN-02 | No shared fallback password when the secret provider is unavailable | Fault injection and config reviews |
| SEC-RUN-03 | Secrets are never printed into logs, traces, error responses, or crash diagnostics | Canary tests, redaction tests |
| SEC-ROT-01 | Replaced/revoked credentials can no longer perform new operations within policy limits | Post-revocation integration tests |
| SEC-ROT-02 | Rotation never requires granting wildcard permissions to keep services running | Canary with existing narrow permissions and DENY tests |
| SEC-CI-01 | Untrusted pull requests never automatically receive production secrets | CI trigger/permission reviews and sandbox tests |
| SEC-IAC-01 | IaC state, plans, and artifacts do not expose credentials beyond authorized roles | Access/state handling checks |
| SEC-OPS-01 | If the secret manager dependency fails, sensitive tasks do not fall back to weak credentials | Failure-mode tests |

Each invariant yields negative tests. For instance, `SEC-RUN-01` requires attempting from `enrollment-api` to read `payment/refund/admin` and confirming denial **at the secret manager itself**, not only in the UI.

## 7. Case Study: Payment Keys and DB Passwords of Enrollment Service

Suppose the system has four components:

- `enrollment-api`: saves enrollment orders and reads learning entitlement status.
- `payment-webhook`: verifies webhook signatures sent by the payment provider.
- `payment-refund-worker`: executes approved refunds.
- `reporting-worker`: reads aggregated reports, with no payment privileges.

Potential secrets:

| Secret | Authorized workload | Minimum permissions | Must not be granted to |
|---|---|---|---|
| `enrollment/db-runtime` | `enrollment-api` | Connect to enrollment DB with a narrow role | Frontend, reporting, refund |
| `payment/webhook-hmac` | `payment-webhook` | Verify webhooks from designated source | Frontend, enrollment, and reporting |
| `payment/refund-api` if provider requires static credential | `payment-refund-worker` | Refund within scope, limits, and approvals | Webhook verifier and enrollment |
| `reporting/read-only-db` if truly needed | `reporting-worker` | Read approved projections | Enrollment API and clients |
| Private signing key if held in-system | Dedicated service or KMS/HSM | Sign using approved algorithm/purpose | Any service only verifying public keys |

There should not be a single `PAYMENT_SECRET` variable shared across webhook verification, refunds, and transaction reads. A shared secret expands the blast radius: a leak in webhook verification code can compromise refund authority.

### An Unauthorized Access Scenario

If `reporting-worker` can read `payment/refund-api` from the secret manager merely because they share a namespace, removing hardcoding from source still fails **least privilege**. Check both **who is granted the secret** and **what permissions the secret holds at the target**.

## 8. Choosing Appropriate Storage and Secret Delivery Strategies

| Option | When appropriate | What to verify |
|---|---|---|
| **Workload identity / managed identity** | Target service supports authentication without static passwords | Identity binding, trust policy, token TTL, scope |
| **Dedicated secret manager** | Need per-workload distribution of DB passwords/API keys/certs | IAM, TLS, versioning, audit, rotation, outage behavior |
| **KMS/HSM operation** | Need signing/decryption without distributing private keys | Policies on `Sign/Decrypt`, key usage, audit |
| **Secret mount/CSI via orchestrator** | Process expects runtime secret files | Mount rights, file permissions, version updates, volume leakage |
| **Runtime environment variable** | Legacy applications or simple deployments | Never commit; process env/debug/crash dumps can still leak |
| **Encrypted config in repository** | Only with strict encryption/decryption and key management workflows | Where the decryption key resides, CI rights, ciphertext/state spread |
| **Local developer secrets** | Need local runs with sandbox credentials | Outside Git, test-only scope, TTL, device hygiene |

**No single location is universally safe for all secrets.** Prefer eliminating static secrets when the platform supports workload identity; where secrets remain necessary, deliver them at the time needed with bounded scope and lifetime.

### References Only, Never Embedded Values

For example, source code may contain a **reference identifier**:

```typescript
// Configuration reference, not a password:
const DB_SECRET_REF = "prod/learning/enrollment/db-runtime";
```

However, permission to resolve that reference must be enforced by IAM on the workload. Knowing a secret's name must never be enough to obtain its value.

## 9. TypeScript Sample: Retrieving Secrets via Trusted Identity

Suppose runtime uses a secret provider capable of authenticating via workload identity. Pseudocode:

```typescript
type DatabaseCredential = {
  username: string;
  password: string;
  expiresAt?: string;
};

interface SecretProvider {
  readJson<T>(reference: string): Promise<T>;
}

async function makeEnrollmentDbPool(provider: SecretProvider) {
  // Configurable reference name; contains no live password.
  const reference = "prod/learning/enrollment/db-runtime";

  // Provider authenticates workload and checks IAM server-side.
  const credential = await provider.readJson<DatabaseCredential>(reference);
  if (!credential.username || !credential.password) {
    throw new Error("DB_CREDENTIAL_UNAVAILABLE");
  }

  const pool = createDbPool({
    host: "enrollment-db.internal.example",
    database: "learning",
    username: credential.username,
    password: credential.password,
    tls: { verifyServerIdentity: true },
  });

  // Never log credentials, password-bearing connection strings, or
  // serialize the entire pool configuration inside exceptions.
  return pool;
}
```

This is **architectural pseudocode**, not a ready-to-run SDK. `SecretProvider` must implement anti-spoofing identity enforcement, TLS server verification, timeouts, caching/refresh, and per-workload permissions. `createDbPool` represents a driver configured with proper TLS server verification, not a specific library API.

### What If the Secret Fails to Load?

**Never** fall back to a production password embedded in code:

```typescript
// ANTI-PATTERN:
const dbPassword = await loadFromManager().catch(
  () => "hardcoded-prod-fallback-password"
);
```

Replace with controlled configuration errors, bounded retries, or using a **valid, unexpired credential previously issued** under approved policy. Never self-grant new privileges when authentication evidence is missing.

### Environment Variable Case

If deployment architecture forces using environment variables, code can read variables **injected at runtime** without committing values:

```typescript
function runtimeDatabasePassword(): string {
  const password = process.env.DB_PASSWORD;
  if (!password) throw new Error("DB_PASSWORD_NOT_CONFIGURED");
  return password;
}
```

Environment variables solve **not hardcoding in source**, yet are **not a secret store**: they can leak via process inspection, crash dumps, diagnostics, config dumps, or misdeployment. Never log `process.env` or dump full config; consider file mounts or identity-based authentication when stronger protection is needed.

## 10. Python Sample: Avoiding Secret Exposure on Error

In legacy Python applications, separating secrets from source still requires controlling exceptions and logging:

```python
import os

def get_webhook_signing_secret() -> bytes:
    # Value injected via runtime; absent from source.
    raw = os.environ.get("WEBHOOK_SIGNING_SECRET")
    if not raw:
        raise RuntimeError("WEBHOOK_SECRET_UNAVAILABLE")
    return raw.encode("utf-8")

def start_webhook_verifier() -> None:
    secret = get_webhook_signing_secret()
    verifier = WebhookVerifier(secret=secret)  # Illustrates internal interface
    verifier.start()

# Never do:
# logger.info("webhook secret = %s", secret)
# raise RuntimeError(f"bad secret: {secret!r}")
```

This is likewise **illustrative pseudocode** since `WebhookVerifier` is undefined. Secret values must be parsed in the exact format/encoding defined by the provider contract (for instance, decoding base64 if the provider issues base64-encoded keys), rather than guessing types.

When using third-party libraries, inspect whether exceptions include credentials, request headers, full URLs, or connection strings. Middleware that re-throws raw exceptions into responses can leak secrets even without hardcoding in source.

## 11. `.env` Files and Local Configuration: Convenient, Yet Requiring Boundaries

A `.env` file can assist local developer ergonomics, but **putting secrets in `.env` is not automatically safe**.

### Recommended Rules

- `.env.example` holds only **variable names** and obvious dummy values, never usable credentials.
- `.env.local` holds needed sandbox credentials, stays outside Git, and has proper file permissions.
- `.gitignore` only prevents **untracked files** from being added by default; it does not remove already-tracked files or old history.
- Never commit `.env.prod`, Docker Compose overrides containing passwords, IDE launch configs with credentials, or test backup files.
- Issue developers narrow-scope, short-lived secrets separating synthetic data from production.
- Provide safe local onboarding: MFA-authenticated developer identity, sandbox secret managers, or mock providers.

Example:

```dotenv
# .env.example (DESCRIPTIVE VARIABLES ONLY; DO NOT FILL REAL VALUES)
DB_HOST=localhost
DB_NAME=learning_dev
DB_USER=learning_dev
DB_PASSWORD=SET_FROM_LOCAL_SECRET_STORE
WEBHOOK_SIGNING_SECRET=SET_FAKE_VALUE_FOR_LOCAL_TEST_ONLY
```

Strings like `SET_FROM_*` are placeholders, **not deployable default passwords**. If an application encounters a placeholder and still runs accepting it as a secret, that is a design bug.

### Example `.gitignore` Rules

```gitignore
.env
.env.*
!.env.example
*.pem
*.p12
local-secrets/
```

A rule like `*.pem` might block **public certificates** that belong in commits; tailor it to your project layout. Conversely, secrets can appear under any extension, so `.gitignore` cannot replace secret scanning or code review. If a file was already tracked, handle it separately and treat any previously exposed credential as requiring evaluation/rotation.

## 12. Git and History: Deleting a Line Does Not Revoke a Secret

Once a secret is committed, multiple potential copies exist:

```mermaid
flowchart TD
  A["Secret committed"] --> B["Branches / tags / Git history"]
  A --> C["Pull requests / code reviews"]
  A --> D["CI runners / artifacts"]
  A --> E["Developer clones / forks"]
  A --> F["Build images / packages / source maps"]
  B --> G["Credential must be treated as compromised"]
  C --> G
  D --> G
  E --> G
  F --> G
```

### Proper Remediation Sequence

1. **Scope** the credential, environment, potentially impacted resources, and distribution points.
2. **Revoke/rotate the secret** per playbook; if actively abused, isolate or lock immediately and transition safely to a new credential.
3. Inspect logs/audit trails for unauthorized credential use, data alterations, or permission changes.
4. **Remove the value from current source, config, logs, and artifacts**, replacing it with a reference.
5. Consider scrubbing from Git history via approved tools/procedures if needed to reduce secondary exposure.
6. Notify repository owners, downstream clones, and relevant administrators to purge copies per procedure.
7. Add guardrails preventing the secret from being committed again.

**Cleaning history does not replace revocation.** A secret present in a commit may live on in clones, forks, PRs, CI caches, backups, or screenshots outside your control. Never conclude “removed from main branch so no longer exposed.”

### Caution When Rewriting History

Rewriting Git history alters commit hashes, breaks branch/tag references, affects CI, and disrupts active collaborators. It is an operation coordinated with repository owners and governance, never the sole fix for an exposed secret. Most critical is **invalidating the old credential** per policy and proving revocation took effect.

## 13. Secret Scanning: Prevention, Detection, and Handling False Positives

**Secret scanning** detects strings likely to be credentials in source, commits, diffs, artifacts, or repository history. Tools typically rely on pattern rules, entropy, format signatures, or authorized token validity checks.

### Three Checkpoints

| Stage | Goal | Limitation |
|---|---|---|
| Local/pre-commit | Catch mistakes before push | Can be bypassed; not a trust root |
| Pull request/CI | Block secret-bearing changes before merge | Misses non-standard formats or indirect data paths |
| Repository/history/artifact scan | Find legacy secrets, embedded files, or build leaks | Has false positives/negatives; requires triage workflow |

A pipeline must not run secret scanning with permissions to read all production secrets merely to “check whether a key is valid.” Live token verification must follow policy and avoid sending values to untrusted services.

### Workflow Upon Finding

1. Determine whether the string is a live secret, expired credential, public identifier, or fake fixture.
2. **Never paste the secret** into tickets or chat to ask for review.
3. If it is live or usability cannot be ruled out, treat it as an exposure: revoke and investigate.
4. Assess distribution paths: commits, PRs, artifacts, CI logs, and downstream systems.
5. Document false positives or exemptions narrowly with an owner and expiration date; never disable entire rules globally.
6. Add tests or policy rules for new secret types.

### Scanners Do Not Replace Security Design

A secret can be assembled from fragments, encoded, fetched inside build scripts, or emitted to logs in ways scanners miss. Conversely, not every high-entropy string is a credential. Effective **guardrails** combine training, code review, runtime identity, IAM, and testing.

## 14. CI/CD: Do Not Turn Pipelines into Long-Lived Credential Vaults

Pipelines may require permissions to pull dependencies, sign artifacts, deploy, or obtain short-lived tokens. A major risk is granting overly broad secrets to all workflows.

### Anti-Pattern Scenarios

- Every pull request has production cloud keys in its environment.
- A frontend library build job has read access to the production database.
- Workflows print all environment variables for diagnostics.
- Pipelines write credentials to files and package the entire workspace as an artifact.
- Docker builds use `ARG DB_PASSWORD` and bake values into image layers.
- Untrusted pull-request test scripts can call the secret manager using a production-privileged CI token.
- A deploy token can create/modify IAM policies broader than needed for deployment.

### Better Design

- Separate **untrusted build/test** from **trusted deploy**.
- Prefer OIDC/workload federation issuing **short-lived, audience-scoped credentials** to trusted runners/jobs.
- Only approved deployment jobs receive production permissions; lock environments, branches/refs, and reviewers per policy.
- Never grant production secrets to workflows running untrusted code from pull requests/forks.
- Give each job narrow permission scopes, timeouts, and inspected artifact outputs.
- Never write tokens to logs, caches, artifacts, or build outputs; redaction is not the sole defense.
- Separate CI identities from runtime identities; deploy jobs do not automatically need DB credential read rights.
- Configure rotation/revocation and alerts for anomalous CI credential usage.

### Why OIDC Helps

Under federation, a runner receives a short-lived job identity assertion and exchanges it for appropriate permissions under a trust policy. This reduces the need to store long-lived cloud access keys in repositories or CI settings. However, trust policies must constrain **issuer, audience, repository/ref/environment/workflow** properly; an overly broad trust policy still allows untrusted jobs to assume privileges.

## 15. Container Images and Docker Builds

Containers can contain secrets even when main source is clean—for example, if the build context copies `.env` into the image or a `RUN` command writes credentials into a layer.

### Anti-Pattern

```dockerfile
# ANTI-PATTERN: never pass production passwords via ARG.
ARG DB_PASSWORD
ENV DB_PASSWORD=$DB_PASSWORD
COPY . .
```

Build args and environment variables can persist in image history/metadata or layers depending on how builds run. Even if a subsequent layer deletes a file, prior layers or build caches may still retain the contents.

### Deployment Principles

- Images must be **immutable and secret-free** across all environments.
- Use `.dockerignore` to exclude local secret files from build contexts; still inspect artifacts where files might already exist.
- Never pass production credentials via `ARG`/`ENV` at build time.
- If credentials are **strictly required** solely to fetch private dependencies during build, use the builder's secret mount/credential helper properly, avoid writing to layers/logs, and minimize scope/lifetime.
- Separate build identity from runtime identity.
- Deliver runtime secrets post-deployment via workload identity, secret managers, or controlled mounts.
- Inspect Docker image layers, build logs, and registry permissions for previously exposed values.

### Example `.dockerignore`

```gitignore
.git
.env
.env.*
!.env.example
local-secrets/
*.key
*.p12
```

Even when files are excluded from build context, credentials hardcoded directly in source still enter the image. Artifact scanning and source reviews remain essential.

## 16. Kubernetes Secrets: Base64 Is Not Secret Encryption

A Kubernetes `Secret` is a data object distributable to pods per configuration. Values under `data` are base64-encoded in manifests; **base64 is encoding, not encryption**.

### Anti-Pattern

```yaml
# ANTI-PATTERN: never commit a manifest containing real secret values.
apiVersion: v1
kind: Secret
metadata:
  name: enrollment-db
type: Opaque
stringData:
  password: "REAL_PRODUCTION_PASSWORD_HERE"
```

The value in this example is a placeholder, not a real secret. Switching from `stringData` to base64-encoded `data` does **not** make committing the manifest safe.

### Proper Design Approach

- Use an external secret manager or organization-approved secret distribution system.
- When using Kubernetes Secrets, protect them with **RBAC**, namespace/trust-domain separation, datastore encryption at rest as required, and API access policies.
- Only authorized workloads may mount/receive a secret; pods in the same namespace do not need default permission to read all secrets.
- Evaluate CSI/external secret integrations and synchronization behavior when the provider disconnects.
- Prevent debug jobs, telemetry agents, or unneeded sidecars from reading secret-bearing mounts.
- Restrict pod/deployment creation rights: permission to create pods can grant ability to mount service accounts/secrets if admission/RBAC is weak.
- Check update strategies: secrets injected as environment variables typically require restarting processes/pods to pick up new versions; file mounts may update via specific mechanisms, yet the app must still reload safely.
- Design rotation and revocation at the **secret's target system** (database/provider), not merely deleting the Kubernetes Secret.

### Defense in Depth

A compromised pod can read secrets mounted into it. Hence workload isolation and least privilege at the **final target** are vital. A read-only database credential cannot become a `DROP TABLE` account merely because it sits in a Kubernetes Secret.

## 17. Infrastructure as Code and State Files

Beyond application code, Terraform/Helm/Ansible files or deployment templates can also carry secrets.

### Commonly Overlooked Spots

- `password = "..."` values written directly inside IaC files.
- `*.tfvars`, Helm values, or `inventory` files containing credentials.
- Terraform state storing sensitive resource/provider attributes even when the CLI masks them on screen.
- Plan outputs, debug outputs, policy violation reports, or pipeline artifacts containing values.
- Encrypted values files committed alongside their decryption keys.
- Bootstrap scripts creating secrets and printing them to stdout.
- Templates rendering secrets into ConfigMaps or client-side variables.
- Contractors/partners granted state/plan read access broader than needed for operations.

### Controls

1. Separate non-secret configuration from secret bytes.
2. Use secret references, external providers, or approved secret management mechanisms.
3. Protect remote state, encrypt at rest and in transit, enforce IAM, and audit access.
4. Never publish sensitive state/plan files into public artifacts or tickets.
5. Scope deployment permissions per environment; avoid long-lived admin credentials across pipelines.
6. Scan repositories and risky artifacts; assess where providers write secrets into state.
7. Grant state read access only to the few principals who truly require it; state can hold sensitive resources even when source is clean.

**A tool's `"sensitive"` attribute does not necessarily keep secrets out of state.** Understand storage semantics rather than inferring safety from `***` masked CLI output.

## 18. Frontend and Mobile: Public Clients Cannot Hold Private Secrets

All code, build variables, or artifacts shipped to browsers/mobile apps must be treated as **inspectable by users**.

### Bad Example

```javascript
// ANTI-PATTERN: frontends cannot hide backend keys.
const PAYMENT_PROVIDER_SECRET = "SERVER_SECRET_HERE";
fetch("https://payment-provider.example/refunds", {
  headers: { Authorization: "Bearer " + PAYMENT_PROVIDER_SECRET }
});
```

Even when minified, obfuscated, split across strings, or fetched at runtime from an unauthenticated endpoint, secrets can still be extracted via bundles, network traces, or debuggers.

### Proper Architecture Pattern

```mermaid
flowchart LR
  B["Browser / mobile app"] -->|User access token| API["Backend API"]
  API -->|Verified workload identity + scope| V["Secret manager"]
  API -->|Authorized operation + credential| P["Payment provider"]
  API -->|Public sanitized result| B
```

- Browser/mobile sends business requests to the backend.
- Backend authenticates the user and checks authorization per action/resource/tenant.
- Backend retrieves its own workload credential if needed and calls the provider.
- Client receives **sanitized results**, never private API keys.
- For OAuth in public clients, prefer **Authorization Code + PKCE** and proper client-type settings; never assume an embedded mobile client secret stays confidential.

### What About Public Keys / Identifiers?

A public client ID, a key used to render public data, or a public verification key may be non-secret. However, providers may attach quotas/restrictions by origin, bundle ID, or API key; understand the exact contract rather than labeling anything named `API_KEY` a “secret safe to hide in the frontend.”

## 19. Webhook Signing Secrets and Message Authentication Boundaries

When receiving payment webhooks, the service must verify the message truly came from the provider and was not tampered with or replayed against policy. With HMAC, the secret must be issued **only to the verifier**, never committed to code or frontends.

### Reference Verification Flow

1. Receive raw request body within a size limit.
2. Extract signature/timestamp headers per the provider spec.
3. Select the permitted secret version.
4. Verify HMAC using canonicalization and algorithms matching the contract.
5. Perform near-constant-time comparison where appropriate, avoiding timing leaks in string comparisons.
6. Check freshness, event ID/replay protection, and idempotency.
7. Only after proving authenticity/integrity, run business validation and state transitions.

### Illustrative Pseudocode

```typescript
import { createHmac, timingSafeEqual } from "node:crypto";

function verifySignature(
  rawBody: Buffer,
  receivedHex: string,
  signingSecret: Buffer,
): boolean {
  if (!/^[a-f0-9]{64}$/i.test(receivedHex)) return false;
  const expected = createHmac("sha256", signingSecret)
    .update(rawBody)
    .digest();
  const received = Buffer.from(receivedHex, "hex");
  return received.length === expected.length &&
    timingSafeEqual(received, expected);
}
```

This illustrates **HMAC-SHA256 over the raw body**; it fits only if the provider **actually** signs payloads in this exact format. Many providers include timestamps or canonical strings; follow provider documentation. Never design a production protocol solely from an example.

**Protecting the secret does not replace other checks**: sender event permissions, transaction state, tenant/order matching, freshness, and event deduplication must still be verified. If the provider secret leaks, rotate keys and inspect replay/forged-event risks during the exposure window.

## 20. Rotation: Replacing Secrets Without Disrupting Legitimate Traffic

A good secret manager helps govern the **lifecycle**, not just store values.

### Core States

```mermaid
stateDiagram-v2
  [*] --> Issued
  Issued --> Active
  Active --> Overlap: Prepare replacement
  Overlap --> Retired: All consumers switched
  Retired --> Revoked: Disable at provider/database
  Revoked --> [*]
```

This diagram is an illustrative framework. For a compromised secret, you may need to transition **directly** to revocation/emergency rotation rather than extending overlap.

### Controlled Rotation Workflow

1. Identify which service owns the secret, which principals use it, and what permissions exist at the target.
2. Create a new credential/key with scope **no broader** than the old one.
3. Deliver the new version to the exact workloads; use a canary to verify connectivity.
4. Where appropriate, allow a **short controlled overlap** for clients to transition.
5. Switch connection pools/jobs/webhook verifiers to the new version.
6. Revoke the old version at the **provider/database/IAM**, not merely deleting a reference file.
7. Verify the old credential is rejected, the new credential works, and business flows remain intact.
8. Purge old copies from logs, artifacts, and vault versions per approved retention.
9. Audit timestamps, owners, and any sources still attempting to use the old credential.

### Differences by Secret Type

| Type | Rotation characteristics |
|---|---|
| Database password | Must switch pools/connections; check role permissions and existing sessions |
| Provider API key | Can create a new key in parallel; check quotas/scopes and each client |
| Webhook HMAC secret | Verifier may need to accept old/new keys briefly, with clear key IDs/versions |
| JWT signing private key | Has a cycle to publish/withdraw public verification keys and honor token TTLs; never accept untrusted keys |
| mTLS/workload cert | Automatically issued/rotated by identity; verify trust roots and revocation/expiry |
| Encryption key/KMS | Define data migration, envelope encryption, or rewrap; never delete keys needed for legitimate decryption |

Rotation must never justify **hardcoded fallbacks**. If a provider does not support two simultaneous credentials, plan a controlled cutover/maintenance window rather than placing a shared admin password in code.

## 21. When a Secret Leak Is Detected: Responding in the Right Order

Suppose a scanner finds a production database password in a commit from three weeks ago. This is a potential security incident, not merely a “clean code bug.”

### Reference Playbook

**Phase A — Triage and containment**

- Verify the secret type, environment, account, permissions, and whether it remains valid without spreading the value.
- Classify urgency based on actionable privileges and repository/artifact exposure.
- Notify owners/security responders per procedure.
- If risk is active, block or revoke the credential immediately, isolate access paths, and issue a safe replacement credential.
- Never paste the full secret into tickets, logs, or chat when asking for help.

**Phase B — Rotation/revocation**

- Issue a properly scoped replacement, update workloads, and test.
- Revoke the old version at the target.
- Verify the old version actually fails to connect/sign/call APIs per policy.
- Assess impacts from existing sessions, tokens issued under the leaked secret, and potentially abused privileges.

**Phase C — Investigation**

- Check database/provider audits, IPs/workloads, timestamps, and anomalous actions during the exposure window.
- Search for other leak sources: Git history, PRs, CI, images, logs, artifacts, backups, and knowledge bases.
- Reconcile data impact; where applicable, trigger organizational/regulatory incident reporting procedures.
- Do not assume no unauthorized access occurred merely because logs are missing; document investigation limits.

**Phase D — Recurrence prevention**

- Refactor source to use secret references/runtime identity.
- Add scanners, CI rules, and review gates.
- Narrow account permissions and separate secrets per workload.
- Update rotation runbooks, alerts, and access-denial tests.

### What Not to Do

- Only deleting the line containing the secret and closing the ticket.
- Force-pushing to hide commits while leaving old credentials active.
- Disabling all secret scanning because of a false positive.
- Reusing one new secret across all services to save configuration effort.
- Writing the new secret into tickets or CI logs while fixing production.

## 22. Logging, Telemetry, and Errors Must Not Leak Secrets

Many leak incidents begin not in source code, but in **error handling** or debugging code.

### Anti-Pattern

```typescript
// ANTI-PATTERN:
logger.info({ config: process.env });
logger.error({ url: dbConnectionStringWithPassword });
res.status(500).json({ details: error, config: runtimeConfig });
```

### Better Design

- Define public error codes like `SECRET_UNAVAILABLE` or `DEPENDENCY_UNAVAILABLE` without echoing raw exceptions.
- Loggers capture only resource references, error codes, principal classes, request IDs, and **safe secret version/IDs** when needed.
- Redact `Authorization`, `Cookie`, and `Set-Cookie` headers, variables named secret/password/token, and PII fields.
- Never log full environments, sensitive request bodies, raw webhook payloads, or connection strings containing credentials.
- Check whether telemetry agents, APMs, crash dumps, profilers, or debug endpoints can inspect process memory/env.
- Restrict log access and retention appropriately; triage alerts without exposing secrets on screen.
- In CI, avoid `set -x` or verbose modes that echo commands containing credentials to stdout.

**Redaction is not a standalone defense**: libraries can log fields under unexpected keys or inside stack traces. Limit content **at the source** and verify with fake canary tests that nothing leaks.

## 23. Failing Securely When the Secret Manager Is Unavailable

Failure modes must be defined **before deployment**.

| Failure | Anti-pattern | Secure behavior |
|---|---|---|
| Secret manager timeout | Falling back to hardcoded production password | Fail request/startup, or use a previously issued valid unexpired credential per policy |
| Expired identity token | Bypassing workload authentication to fetch secret | Refuse new secret issuance when identity cannot be proven |
| Missing secret | Setting a guessable default password | Fail configuration/operation; alert owner |
| Wrong secret version received | Trying every secret in the namespace | Reject; verify reference and policy |
| Database rejects new credential | Falling back to superuser account from backup file | Roll back with **proper permissions** or fix rotation safely |
| Webhook key fails to load | Disabling signature verification | Reject/quarantine messages; bounded retry |
| KMS `Decrypt` returns DENY | Logging both ciphertext and key or returning them to client | Keep internal error neutral; never bypass |
| Secret cache expired | Using cached secret indefinitely | Enforce TTL/refresh/revocation and defined risk limits |
| Empty secret mount | Starting service with auth disabled | Fail readiness or disable endpoints requiring the secret |
| Policy change breaks service access | Granting namespace-wide wildcard as quick fix | Review exact workload/reference; restore narrow permissions |

### Is Secret Caching Acceptable?

Yes, if policy permits and memory/TTL are protected. However, a cache is a **copy of the secret**, not an exemption from the threat model. Specify reload triggers, whether cached secrets remain usable during emergency revocation, and maximum acceptable lifetime for stale credentials.

### Graceful Degradation

If reporting does not need the payment key, reporting can continue operating when the payment secret provider fails. Separating secrets by workload prevents one failing dependency from taking down all features. For operations requiring a key to protect transactions, temporary refusal is safer than skipping verification.

## 24. Designing IAM and Reducing Blast Radius

Suppose the secret manager contains:

```text
prod/learning/enrollment/db-runtime
prod/learning/payment/webhook-hmac
prod/learning/payment/refund-api
prod/learning/reporting/read-only
staging/learning/enrollment/db-runtime
```

These lines are **illustrative reference names**, not secret values.

### Illustrative Permission Matrix

| Principal | Read enrollment DB secret | Read webhook HMAC | Read refund API key | Read reporting secret |
|---|---|---|---|---|
| `enrollment-api-prod` | ALLOW | DENY | DENY | DENY |
| `payment-webhook-prod` | DENY | ALLOW | DENY | DENY |
| `payment-refund-prod` | DENY | DENY | ALLOW | DENY |
| `reporting-worker-prod` | DENY | DENY | DENY | ALLOW |
| `enrollment-api-staging` | DENY on prod secrets | DENY | DENY | DENY |
| `ci-build-untrusted` | DENY | DENY | DENY | DENY |
| `ci-deploy-approved` | Metadata/deployment perms only | Per approved task | Cannot read runtime secrets | Per approved task |

### Verifying Two Permission Layers

- **Secret retrieval rights:** IAM/secret manager decides which workloads can receive values or invoke KMS operations.
- **Secret usage rights at target:** database/payment provider/KMS constrains operations, resources, and lifetimes.

If a refund secret leaks and carries unlimited refund rights, blocking secret manager access **is insufficient** once the attacker holds a copy. Enforce provider-side limits, business approvals, rate/amount thresholds, anomaly detection, and revocation.

### Environment Separation

Never grant `prod/*` to `staging` merely because both share one cloud account. IAM boundaries, trust domains, secret namespaces, and networks must align; production credentials must never appear in test fixtures or smoke tests of lower-trust environments.

## 25. Testing: Proving Secrets Are Gone from Source and Artifacts

Tests must include **positive cases** (authorized services still work) and **negative cases** (out-of-scope workloads/consumers cannot obtain secrets).

### Test Matrix

| Case | How to test in an authorized environment | Expectation |
|---|---|---|
| New source secret scan | Scan diffs, files, configs, commits | No live secrets committed |
| History secret scan | Scan repo history/scope per procedure | Identifies historical leaks and triggers incident remediation |
| Source artifact | Inspect bundles/packages/source maps | Contains no backend secrets |
| Container layers | Scan images and metadata/build logs | No passwords/keys in layers or image ENV |
| CI pull request | Untrusted PR attempts to use runtime secrets | No access to production secrets |
| Runtime identity | `enrollment-api` reads its DB secret | ALLOW and connects to DB with proper role |
| Negative IAM | `reporting-worker` reads refund key | DENY |
| Cross-environment | `staging` reads `prod` secret | DENY |
| Rotation positive | Workload uses new credential | ALLOW on scoped operations |
| Rotation negative | Old credential post-revocation | DENY on new connections/transactions |
| Secret store outage | Provider timeout | No hardcoded fallback or admin escalation |
| Error/log canary | Inject fake string into controlled error | Never appears in public responses or unauthorized logs |
| Frontend/mobile scan | Analyze bundles and network traffic | No private backend credentials |
| Helm/IaC/state scan | Inspect rendered manifests/state permissions | No unauthorized secret exposure; base64 not treated as encryption |
| Webhook verification | Valid/invalid signatures, replays, key versions | Accepts only policy-compliant messages |
| Connection pool rotation | Pool switches to new credential | Stops using old account within policy deadline |

### Test with Fake Canaries, Never Real Secrets

A string like `DUMMY_SECRET_CANARY_FOR_TEST_ONLY` is designed to **never carry real authority**. Tests route it through sandbox error paths and verify it does not surface in public responses, error telemetry, or out-of-scope artifacts.

Never use production credentials as canaries, as running tests would create new leak surfaces.

### Test Behavior, Not Just Grep

Not finding `password=` in a repository does not prove no secret exists. Secrets can be constructed from pieces, encoded, baked into built artifacts, or logged dynamically on runtime failure. Test **at build, deploy, runtime, and rotation**.

## 26. Safe Development Workflows for the Whole Team

Good design makes the right thing easy in daily workflows, rather than relying on developers remembering every rule.

### Developer Onboarding

1. Provision developer identities and least-privilege sandbox environments.
2. Supply sample scripts/configs containing **only references and placeholders**.
3. Document how to authenticate to the secret manager/credential broker per organizational process.
4. Ensure local secret files are ignored by Git and given strict file permissions.
5. Enable local scanners/pre-commit guardrails and CI scanning.
6. Document how to rotate or report accidentally pasted secrets.
7. Use fake fixtures in unit tests rather than production data/credentials.
8. For integration tests, issue short-lived test-environment tokens.

### Compact Code Review Checklist

- Are there values resembling passwords, private keys, tokens, or webhook secrets in diffs or test fixtures?
- Are any environment variables **logged** or reflected in exceptions?
- Are secrets scoped to the exact workload, environment, and action?
- Do Dockerfiles/IaC/CI place secrets into images, state, artifacts, or untrusted workflows?
- Can build dependencies or postinstall scripts access runtime secrets?
- Are there hardcoded “fallbacks” when the secret provider fails?
- Can secrets be rotated/revoked without editing source and rebuilding all clients?
- Are features not needing this secret unaffected when it is unavailable?
- Have old-credential rejection and new-key least-privilege operation been tested?
- Is someone accountable for triaging scanner findings and privilege drift?

### Enforcing Secure Defaults

Applications should **fail startup/readiness** or disable sensitive actions when mandatory credentials are missing. Never use shared default passwords, generate production API keys at runtime from fixed seeds, or allow debug-mode bypasses. If a local mode exists, require strong environment detection so it cannot be triggered accidentally in production.

## 27. Comprehensive Case Study: Removing Secrets from Enrollment Service

### Assumed Current State

The `learning-platform` repository contains:

- `src/config.ts` defining live database passwords and webhook signing keys.
- `docker-compose.yml` containing a real `PAYMENT_KEY` variable.
- `.env.production` previously committed and deleted in a recent commit.
- CI runners using a long-lived cloud access key to deploy all services.
- A frontend bundle containing a provider API key with server-side privileges.
- A shared `learning-admin` role used across API, webhook, and reporting.
- Error middleware logging `process.env` on startup failure.
- Docker images containing local config files from `COPY . .`.
- No rotation plan and unknown dependencies on old keys.

### Step 1 — Risk Triage

Classify each secret by privilege and scope:

| Issue | Priority | First action |
|---|---|---|
| Production database password in commit | High | Isolate if needed; rotate/revoke and investigate access |
| Payment server key in frontend | High | Revoke immediately per risk; move logic to backend |
| Webhook secret shared across services | High | Separate privileges, rotate, protect verifier |
| Long-lived CI cloud key | High | Migrate to federated identity, revoke old key |
| Production `.env` in Git history | High | Identify all contained credentials, rotate before history cleanup |
| Docker image containing credentials | High | Revoke, rebuild/redeploy clean artifacts, audit registries/caches |
| Error logger printing environment | High | Disable secret output, remediate existing logs |
| Public client ID in frontend | Not inherently secret | Check provider contract and configuration integrity |

“High” assumes credentials **are live with production permissions**. In practice, assess exposure level, permissions, usage evidence, and organizational response requirements.

### Step 2 — Target Architecture Design

```mermaid
flowchart TD
    Git["Repository: code + secret references"] --> CI["Build receives no runtime secrets"]
    CI --> Image["Signed/verified secret-free image"]
    Image --> E["Enrollment API"]
    Image --> W["Payment Webhook"]
    Image --> R["Reporting Worker"]
    E -->|Workload identity E| V["Secret manager"]
    W -->|Workload identity W| V
    R -->|Workload identity R| V
    V -->|DB secret E only| E
    V -->|Webhook HMAC W only| W
    V -->|Read-only reporting credential| R
    E --> DB[("Enrollment database")]
    W --> Q["Verified payment events"]
    R --> RP[("Approved reporting projection")]
```

Design points to verify:

- The runtime image is identical across environments at the code level and contains no credentials.
- Secret delivery depends on the identity of the **running instance/workload**, not repository read permissions.
- The webhook verifier has no refund rights, and reporting cannot read Enrollment API's database password.
- Secret rotation requires neither source commits nor new frontend releases.
- No `ALLOW_ALL_WHEN_SECRET_MISSING` flag can activate when the provider fails.

### Step 3 — Rollout Plan

1. **Revoke exposed credentials** per runbook, provisioning replacements in parallel where safety allows.
2. Refactor code to use secret references and runtime providers; split accounts.
3. Configure workload identity trust policies and minimal IAM.
4. Update CI/CD: untrusted PRs receive no secrets; deploy uses short-lived identity.
5. Block local secret files via ignore rules + scanning; fix Docker build context.
6. Test ALLOW/DENY roles, provider failures, rotation, and webhook verification.
7. Canary deploy and reconcile service connections, error rates, and access audits.
8. Revoke old credentials at DB/providers; verify they no longer work.
9. Audit Git history/artifacts/logs/registries; handle copies per procedure.
10. Remove shared accounts/legacy flags and re-verify full scope.

### Step 4 — Acceptance Criteria

| Criterion | Evidence |
|---|---|
| No live secrets in new source and artifacts | Scan results, manual review of high-risk areas |
| Old credentials no longer usable | Negative tests at DB/provider post-revocation |
| Enrollment API runs with narrow account | Integration tests and principal audits |
| Webhook verifier holds only needed key | IAM negative tests, signature and replay tests |
| Reporting lacks refund/DB admin privileges | Policies and DENY tests |
| Untrusted PR CI receives no prod rights | Workflow review and permission tests |
| No secret leaks in errors/logs/bundles | Canary scans, telemetry and artifact checks |
| Rotation/failures open no bypasses | Fault injection and rehearsed runbooks |
| Secrets have owners and review dates | Inventory, policies, audit events |

## 28. Self-Practice Exercises

### Exercise A — Locate Hardcoded Secrets and Secondary Storage Paths

Given a hypothetical project layout:

```text
learning-app/
  src/config.ts
  src/webhook.ts
  public/app.bundle.js
  test/fixtures/auth.json
  .env.example
  .env.production
  Dockerfile
  .dockerignore
  infra/terraform/
  .github/workflows/deploy.yml
```

Identify which files need review to remove secrets, which may safely hold references, and where distribution risks exist via images, state, CI, or frontend. Remember that **a file not named “secret” can still contain credentials**.

### Exercise B — Draw IAM Boundaries

You have three workloads (`enrollment-api`, `payment-webhook`, `reporting-worker`) and three secrets (DB, webhook, reporting). Build an ALLOW/DENY matrix, then add tests for:

- Webhook workload attempting to read the DB secret.
- Reporting attempting to obtain the webhook signing key.
- Staging identity attempting to read production secrets.
- CI build from an untrusted pull request attempting to fetch the refund key.
- Continued attempts to use a revoked credential.

All tests must run with sandbox/authorized identities without accessing real production secrets out of scope.

### Exercise C — Handle a Commit Containing a Secret

Suppose a scanner finds a webhook HMAC secret formerly used in production inside an old commit. Write an ordered playbook:

1. Verify whether the secret remains valid and its exposure scope.
2. Block/rotate/revoke based on risk and impact.
3. Check for forged/replayed events that may have occurred.
4. Clean source/artifacts/logs/history per procedure.
5. Add guardrails and tests proving the old key is no longer accepted.

Explain why “deleting the commit” is insufficient and how to avoid unnecessary disruption to legitimate users.

## 29. Pre-Release Review Checklist

- [ ] Inventory lists secret types, owners, consuming workloads, target permissions, environments, and rotation dates.
- [ ] No live production credentials in source, test fixtures, config files, IaC, Dockerfiles, or samples.
- [ ] Reviewed Git history, PRs, clones, artifacts, images, CI logs, and previously distributed copies.
- [ ] Secrets do not enter frontend/mobile bundles or source maps.
- [ ] Public identifiers and true secrets are accurately classified.
- [ ] Source contains only code and secret references, no secret bytes.
- [ ] Workloads receive secrets via strong identity and policy, not repository read rights.
- [ ] Untrusted CI builds have no access to production secrets.
- [ ] CI/deploy uses least privilege and short-lived credentials wherever possible.
- [ ] Local `.env`/IDE configs are untracked; `.gitignore` is not relied upon as the sole barrier.
- [ ] Docker build contexts, image metadata, layers, and caches carry no secrets.
- [ ] Kubernetes Secrets are not committed as `stringData` or base64 treated as “encrypted.”
- [ ] IaC state/plans/Helm values are protected commensurately with the sensitive data they hold.
- [ ] Runtime workloads read only task-specific secrets, with no namespace-wide wildcards.
- [ ] Tested DENY for secrets belonging to other workloads/tenants/environments.
- [ ] Target secrets carry minimal scope, with admin/refund privileges separated.
- [ ] Rotation/revocation has owners, playbooks, old-key DENY tests, and new-key ALLOW tests.
- [ ] Secret provider/KMS failures trigger no hardcoded fallbacks or verification bypasses.
- [ ] Logging, tracing, responses, crash dumps, and telemetry store no live credentials.
- [ ] Webhook verification enforces signatures, freshness, replay protection, and business invariants per provider.
- [ ] Public clients use proper OAuth flows without relying on embedded client secrets.
- [ ] Tests cover build, deploy, runtime, failures, rotation, and side effects.
- [ ] Incident response plan covers credentials that previously appeared in Git history or artifacts.
- [ ] Post-cutover, old credentials and shared privileges are properly revoked.

## 30. Key Takeaways

**Do not embed secrets in source** is an architectural decision separating **source code read access** from **authority to use system credentials**. Secrets must be managed across issuance, storage, distribution, usage, monitoring, rotation, and revocation; source code only describes how to retrieve and use secrets across a proper trust boundary.

Moving a password from a constant into a committed `.env`, Docker layer, base64 Kubernetes Secret, or IaC state file does not stop leaks. Similarly, adopting a secret manager while letting every workload read everything still fails **least privilege**. Secure design combines secret references, workload identities, least privilege at both source and target, verified rotation, trust-segmented CI/CD, and **failing securely** when credentials are unavailable.

Verifiable evidence must prove **both sides**: authorized services still complete business workflows with valid new credentials, while source/artifacts and unauthorized workloads cannot obtain or use secrets out of scope.

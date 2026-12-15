# Hard-Coded Credentials in Source Code: An Anti-Pattern in IAM Identity Lifecycle Management

## 1. What Are Hard-Coded Credentials in Source Code?

In **Identity and Access Management (IAM)**, a credential is information or cryptographic material used to **prove an identity**, **obtain a token**, or **access a resource**. Credentials include passwords, API keys, personal access tokens (PATs), OAuth client secrets, cloud access keys, SSH private keys, certificate private keys, JWT signing keys, and database connection secrets.

**"Hard-coded credentials in source code"** is the anti-pattern where secret values are written directly into Java, YAML, JSON, properties, scripts, notebooks, Dockerfiles, test fixtures, or any file committed to version control, packaged into artifacts, or shared with people who do not need to know them. The harm does not depend on whether the file is named `application.yml`, `secrets.json`, or `config-prod.java`: once it holds a **real credential value**, it can be copied, searched, and used outside its intended scope.

The negative example below uses an **inert placeholder value**, not a real credential:

```java
// WRONG: secret value embedded directly in source code.
class PartnerClientConfig {
    static final String API_TOKEN = "<hard-coded-secret>";
}
```

In the **Joiner–Mover–Leaver (JML)** identity lifecycle module, this anti-pattern is particularly dangerous because credentials in source code live independently of their creator. When the creator changes roles or leaves the organization, the key may keep working; when a role is removed in the IdP, an app or script can still use the old secret to access resources.

Lesson objectives:

- Identify embedded credential patterns and distinguish secrets from public identifiers.
- Understand exposure paths across Git, pull requests, CI/CD, logs, images, and artifacts.
- Design lifecycle-governed secret management with owners, permission scopes, expirations, and audits.
- Connect IdP, SSO, SCIM, RBAC/ABAC, and workload identities to preventing residual access.
- Respond to exposed secrets in sequence: **revoke/rotate → verify → purge exposure paths → investigate and prevent**, avoiding mistaking deleting a line of code for complete remediation.

## 2. Classifying Sensitive Data Accurately

Not every token-like string is a secret. Accurate classification improves detection and prevents breaking public configuration.

| Type | Example role | Usually must remain secret? | Notes |
|---|---|---|---|
| User/database password | Login or establishing connection | **Yes** | Never share human credentials with applications |
| API key/PAT | Authorize API or repository calls | **Yes**, if key authenticates | Grant only required scope and TTL |
| OAuth `client_secret` | Prove confidential client identity | **Yes** | `client_id` is usually an identifier, not a secret itself |
| Cloud access key + secret key | Sign requests to cloud APIs | **Yes**, especially the secret part | Prefer short-lived roles/identities and federation where supported |
| SSH private key | Authenticate and sign connections | **Yes** | SSH public keys are generally safe to share |
| TLS private key | Prove key ownership for a certificate | **Yes** | A public certificate does not make the private key public |
| JWT signing / HMAC key | Sign or verify token signatures | **Yes** | Asymmetric public verification keys may be distributed |
| Webhook signing secret | Verify messages from external systems | **Yes** | Do not confuse with public endpoint URLs |
| Resource IDs, hostnames, `client_id` | Routing, configuration | **Not by default** | May still be internal information; classify separately |
| Dummy password in unit tests | Local testing, non-functional | **No if genuinely inert** | Avoid reusing real secrets or confusing formats |

Encodings such as **Base64, hex, URL encoding, compression, "splitting and concatenating strings," or symmetric encryption with the key in the same repository** do not make credentials safe. They merely change representation; anyone with source access can usually recover the value.

Even in a **private** repository, credentials are not automatically safe: developers with read access, local clones, CI accounts, caches, backups, and commit history can all hold copies. Source read access and production execution access are distinct needs that must be separated.

## 3. How Do Secrets Enter the Development Ecosystem?

| Location | Example cause | Possible outcome |
|---|---|---|
| Java/Kotlin/JavaScript files | Setting a token as a constant for "quick testing" and forgetting to remove it | Secret gets committed and compiled into binaries |
| `application.yml`, `.properties`, JSON | Putting production DB password in config files | Anyone with source/CI read access sees the credential |
| `.env` committed to Git | Confusing real environment files with sample templates | Secret spreads to clones, forks, and PRs |
| Unit/integration tests | Using real accounts due to missing test doubles | Secrets leak into fixtures, logs, or test reports |
| Deploy scripts, IaC, Dockerfiles | `ARG`/`ENV` or commands containing passwords | Exposed in image metadata/layers, build logs, and caches |
| CI/CD workflows | Writing tokens directly in YAML or echoing variables to logs | Secrets persist in build history, artifacts, and CI viewers |
| Notebooks, docs, and comments | Pasting debug output containing credentials | Documentation readers or search indexes expose secrets |
| `git stash`, old commits, side branches | Deleted from HEAD yet still in Git objects | Anyone with clones or history access can extract them |
| Backup/export files | Copying `config-prod.yml` into release folders | Release artifacts ship unintended secrets |

A common variant is **leaving a "fallback password" in configuration**:

```java
// WRONG: when the environment variable is missing, the app falls back to a fixed secret.
String dbPassword = System.getenv("DB_PASSWORD");
if (dbPassword == null) {
    dbPassword = "<fallback-production-password>";
}
```

A missing secret should cause the process to **fail to start or raise a controlled configuration error**, rather than silently falling back to a fixed credential. Never print secret values in error messages.

## 4. Scenario: Employee Departs Yet Token Remains in Repository

A company runs an app syncing orders to a reporting system. At **Joiner**, engineer An receives deploy permissions and an API key to test the integration. An embeds the key in a Java config file and pushes to an internal repository.

Subsequently:

1. **Month 1 — Joiner:** An's key holds production order-read rights, no expiration, and no recorded integration owner.
2. **Month 3 — Mover:** An transfers teams. His IdP groups are removed, yet the secret stays in code and the sync job keeps calling the API.
3. **Month 5 — Leaver:** An's SSO account is disabled. Nobody inventories API keys he created; CI/CD continues deploying from the repository.
4. **Month 6 — Discovery:** A secret scanner flags a credential-like string in commit history. On the target system, the key is still active with recent usage.

This exposes two compounded issues: **a secret leaked via source code** and **credential lifecycle detached from identity/owner lifecycle**. An `employee=TERMINATED` or `idpUser=DISABLED` record does not prove the key was revoked.

Simply deleting the key in a new commit labeled "fix security" leaves risks intact:

- Git history, PR diffs, forks, and old clones still hold copies.
- The active key is still accepted by the API.
- Already-built binaries/images/containers may still embed the key.
- Other scripts may have copied the secret and kept using it.

Proper remediation starts by **scoping and revoking or rotating the key at the issuer/target**, moving the workload to managed credentials, and only then scrubbing traces and checking remaining copies.

## 5. Why Do Secrets in Code Multiply Risk?

### 5.1. Git Creates Hard-to-Revoke Copies

Git is distributed: clones, forks, commits, tags, and backups retain objects that once held secrets. Deleting a line in HEAD **does not delete distributed copies**. Rewriting history also requires coordination across clones, CI caches, mirrors, and branches; people who already downloaded the secret cannot be forced to "forget" it.

### 5.2. Code Read Access Is Confused with Production Access

Developers, reviewers, contractors, or CI systems may need to read source code without needing production data access. Hard-coded secrets inadvertently grant login or API access to anyone viewing the value, bypassing IdP/SSO controls.

### 5.3. Static Secrets Are Hard to Rotate and Live Too Long

Credentials in code are tightly coupled to deployments. Changing a secret requires config edits, rebuilds, deploys, and multi-environment coordination. When rotation is painful, teams leave credentials unchanged for years, creating unnecessary **standing access**.

### 5.4. Secret Permissions Are Often Overly Broad

An administrator's PAT or cloud key may be embedded to run a simple read task. Anyone capturing that credential inherits **the credential's permissions**, not the narrower intent of the script author. Design must apply RBAC/ABAC or resource policies at issuance to minimize scope.

### 5.5. Data Can Leak Through Builds and Runtimes

Secrets can surface in class files, JARs, client bundles, Docker layers, image history, crash dumps, error logs, traces, build caches, and CI artifacts. Specifically, **any secret bundled into browser/mobile code must be treated as extractable by users**: frontend "obfuscation" cannot protect a client secret.

### 5.6. Difficult Auditing and Accountability

When multiple deployments share one token, target API logs typically record only the **service principal/token ID**. They do not show who copied the key, who issued which command via the key, or who still retains old copies. Naming owners, tracking usage sites, and scoping permissions are foundational for investigations.

## 6. Attack Flow and Blast Radius

```mermaid
flowchart TD
    A[Secret written in source/config] --> B[Committed to Git or packaged]
    B --> C[Clones / forks / PRs / CI / images / artifacts]
    C --> D[Unauthorized party reads secret]
    D --> E{Secret still accepted?}
    E -->|No| F[Revoked secret fails]
    E -->|Yes| G[Authenticate to target with secret]
    G --> H{Effective secret permissions?}
    H --> I[Read / modify data]
    H --> J[Alter config / grant extra access]
    H --> K[Pivot via inherited rights]
    I --> L[Audit and incident response]
    J --> L
    K --> L
```

During investigations, distinguish **potential exposure** from **evidence of abuse**. An active secret in a repository poses risk even without anomalous activity. Conversely, the absence of anomalous logs does not prove safety, since telemetry may be missing or malicious requests may resemble routine jobs.

Remediation priority typically depends on:

| Factor | Risk rises when |
|---|---|
| Source accessibility | Public repository, many forks/clones, or broadly distributed artifacts |
| Credential permissions | Admin rights, write/delete, sensitive data access, cross-tenant/environment scope |
| Validity lifetime | No expiration, no rotation, years without review |
| Exploitability | Callable over the internet, no workload/device/network constraints |
| Revocation difficulty | Unknown usage locations, no owner, many dependent systems |
| Activity evidence | Logs show unexpected times/sources, new token creation, or policy changes |

Never rely on string entropy alone to judge severity: **actual permissions and whether the secret remains valid** matter far more than surface formatting.

## 7. Alternative Architecture: Source Contains Only Secret References

The design principle is **never placing plaintext credentials in source, public artifacts, or code distribution channels**. Applications use a **workload identity** to fetch secrets at startup or obtain short-lived credentials from authenticated infrastructure.

```mermaid
flowchart TD
    DEV[Developer / repository] --> BUILD[Build & CI/CD]
    BUILD --> ARTIFACT[Artifact with no plaintext secrets]
    ARTIFACT --> RUNTIME[Runtime / workload]
    IDP[IdP / IAM: workload trust & policies] --> AUTH[Workload authentication]
    RUNTIME --> AUTH
    AUTH --> MANAGER[Secrets manager / token issuer]
    MANAGER -->|Secret or short-lived token| RUNTIME
    RUNTIME --> API[Database / API / cloud resource]
    OWNER[Business & technical owner] --> POLICY[RBAC / ABAC / rotation / TTL]
    POLICY --> IDP
    POLICY --> MANAGER
    MANAGER --> AUDIT[Audit: workload, target, issuance, revoke]
    API --> AUDIT
```

Components:

1. **Source repository** stores config keys, non-sensitive endpoints, and secret *references* like `orders/prod/db/read-only`, never confidential values.
2. **Workload identity** verifies the app runs in a trusted environment—such as managed identity, bound Kubernetes service accounts, or OIDC workload federation depending on the platform.
3. **Issuer/secrets manager** checks the workload's authorization and delivers scoped, TTL-bounded secrets or tokens.
4. **RBAC/ABAC** restricts resources, actions, environments, namespaces, projects, or supported target conditions.
5. **Runtime** receives secrets over secure channels, keeps them in memory or controlled mounts, avoids logging them, and releases/rotates per lifecycle.
6. **Audit and owners** track who may change secrets, which workloads retrieve them, issuance/usage timestamps, and revocation.

**A secrets manager does not automatically fix overly broad permissions.** If every workload can read every production secret, the anti-pattern merely moves from Git to the vault. Separate roles by application, environment, and duty.

## 8. Prefer Secretless Design First: Workload Federation

Where supported, avoid minting static keys stored in vaults if **workload identity federation** or managed identities can be used.

Example workflow:

1. CI or the application runs in an environment with a managed identity.
2. The platform issues a **short-lived assertion/token** stating workload, issuer, audience, and trusted claims.
3. The target IAM service checks its trust policy: issuer, subject, audience, branch/environment, or equivalent conditions.
4. IAM issues **temporary credentials** scoped to exact resources.
5. The workload uses the credentials; after TTL expires, it re-acquires them per policy.

```mermaid
sequenceDiagram
    participant W as CI / workload
    participant O as OIDC issuer / platform
    participant I as Target IAM
    participant T as API / resource
    W->>O: Request assertion for workload identity
    O-->>W: Signed short-lived token
    W->>I: Exchange assertion for scoped credentials
    I->>I: Verify issuer, audience, subject, policy
    I-->>W: Temporary credentials / expiry
    W->>T: Call API with temporary credentials
    T-->>W: Response per granted permissions
```

Federation **does not automatically make every token safe**. Over-permissive subject/branch/repository trust rules, overly broad audiences, untrusted runners, or over-privileged target roles still let unauthorized workloads obtain credentials. Secure pipelines, review trust relations, and verify effective target permissions.

When federation is unavailable, a secrets manager offering **bounded credentials, automated rotation, workload-scoped read policies, and audits** is a solid choice; long-term roadmaps should reduce reliance on static keys.

## 9. Java/Spring Boot Configuration Without Embedded Passwords

A Java program should receive configuration from its execution environment or a secret provider per policy. Minimal example using environment variables:

```java
public final class DbCredentialConfig {
    private DbCredentialConfig() {}

    public static String requiredDbPassword() {
        String value = System.getenv("DB_PASSWORD");
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing database credential");
        }
        return value;
    }
}
```

This snippet illustrates **separating credential sources from code** and failing safely on missing config. Production applications should use framework config binding or integrated secret providers; never write the returned value into logs, exception messages, debug endpoints, or public fields.

In Spring Boot, framework binding can inject `SPRING_DATASOURCE_PASSWORD` at runtime without declaring password values in YAML. Example connection config:

```yaml
spring:
  datasource:
    url: "jdbc:postgresql://db.internal:5432/orders"
    username: "orders_runtime"
# Password is supplied via SPRING_DATASOURCE_PASSWORD at runtime.
```

**Do not treat environment variables as a secure vault by default.** Values can leak via process-env inspection, debug endpoints, crash dumps, CI scripts, or logs. Protect the runtime environment, variable-read permissions, secret injection, and rotation lifecycle. For stricter security requirements, direct secrets manager integration or short-lived workload-identity credentials are preferred.

### 9.1. Examples of Wrong vs. Appropriate Approaches

| Approach | Assessment | Reason |
|---|---|---|
| Writing `password: "<actual-password>"` in YAML committed to Git | **Wrong** | Plaintext secret spreads across source and history |
| Base64-encoding and hard-coding the password | **Wrong** | Trivially decoded; changes nothing about access |
| Putting secrets in `.env` and committing it | **Wrong** | Still plaintext inside the repository |
| Local uncommitted `.env` with restricted file permissions | **Suited only to some dev setups** | Must still guard against backups, sharing, and accidental commits |
| CI injecting vault secrets at runtime | **Better** | Keeps secrets out of code; must guard CI logs/artifacts and vault read policies |
| Workload fetching short-lived tokens via federation | **Preferred when supported** | Eliminates static credentials; enforces workload trust and scoping |
| Storing ciphertext in repo with independent key management | **Conditionally viable if designed properly** | Repo holds only ciphertext; decryption rights, key rotation, audits, and pipelines must be governed |

Encrypting secrets as ciphertext inside a repo is conditional. If the decryption key sits in the same repo or every reviewer can decrypt production secrets, security gains largely vanish.

## 10. Git and History: Why Deleting from HEAD Is Not Enough

When a credential is committed, at least four areas must be addressed:

- **Working tree/HEAD**: current code version.
- **Git history and refs**: older commits, tags, branches, reflogs, forks, mirrors.
- **Development ecosystem**: PR diffs, review comments, issues, chat, CI logs, job caches, artifacts, search indexes.
- **Artifacts and runtime**: JARs, image layers, build caches, containers, hosts, backups.

When a real secret leaks, the priority sequence is **revoke/rotate at the issuer**, update code to fetch the new secret via managed channels, check dependencies, and only then scrub repository/history per approved procedures. **Rewriting history never replaces rotation** because old copies may still exist outside control.

When Git history must be rewritten to reduce ongoing plaintext exposure, coordinate with repository owners, protected branches, external commit references, forks/mirrors, and CI history. Rewriting alters commit hashes and affects active contributors. Preserve forensic evidence required by incident procedures rather than wiping traces mid-investigation.

Preventively, `.gitignore` blocks **untracked files** from being added, yet **neither removes already-committed files nor protects secrets inside tracked files**. Combine repository policies, pre-commit checks, PR scanners, and history checks.

## 11. CI/CD: Where Secrets Spread Outside Source

CI systems typically read source, run scripts, build artifacts, and deploy. Using one long-lived production key across workflows lets a compromised PR or runner threaten target systems.

Core principles:

1. **Separate environments:** build/test pipelines must not hold production deploy credentials by default; deploy environments require branch/tag checks and approvals.
2. **Restrict job permissions:** grant minimal repository permissions and identity-token issuance only where needed.
3. **Prefer OIDC federation:** CI exchanges workload assertions for short-lived scoped target credentials.
4. **Never expose secrets to untrusted code:** guard fork PRs, build plugins, dependencies, and third-party steps.
5. **Never print credentials to logs:** avoid `echo`, verbose tracing, full env dumps, `set -x`, or passwords on command lines.
6. **Never bake secrets into artifacts:** check Dockerfiles, build `ARG`/`ENV`, image layers, test outputs, source maps, client bundles, and caches.
7. **Restrict storage access:** protect artifacts, logs, runners, and deploy environments according to sensitivity.
8. **Maintain owners and evidence:** record workload ID, repo/workflow, target, permission scope, issuance/revocation times, and deploy traceability.

Illustrative CI workflow showing minimal permissions without vendor lock-in:

```yaml
name: deploy-with-workload-identity
permissions:
  contents: read
  id-token: write
jobs:
  deploy:
    runs-on: ubuntu-latest
    environment: production
    steps:
      - name: Check out source
        uses: actions/checkout@v4
      - name: Acquire short-lived credentials and deploy
        run: ./scripts/deploy-with-federation.sh
```

This example expresses **configuration intent only**. Workload federation works only when the script, target IAM, and trust policy are properly configured to validate issuer/subject/audience; `id-token: write` alone enables nothing automatically, and must itself be restricted to jobs/environments that truly need it.

## 12. Managing Credentials by Lifecycle and Ownership

A properly designed credential tracks **issuer, consumer subject, owner, scope, issue date, expiration/rotation, usage locations, and revocation method**.

| Stage | Required actions | Required evidence |
|---|---|---|
| **Request** | Identify workload, resource, actions, and accountable owner | Ticket, owner, justification |
| **Issuance** | Mint credential via valid issuer with proper scope and TTL | Credential ID, policy, issuance timestamp |
| **Distribution** | Deliver to runtime via secrets manager/federation, never source/chat | Retrieval audit or token exchange log |
| **Usage** | Control execution environment, effective permissions, logs, anomalies | Workload ID, session/correlation ID |
| **Rotation** | Issue new secret, switch consumers, verify, disable old secret | Cutover timestamp, target confirmation |
| **Revocation** | Revoke on workload retirement, owner change, leak, or expiry | Issuer/target status, post-revoke usage check |
| **Review** | Inspect owner, permissions, TTL, usage sites, dormant objects | Review decisions and remediation |

When rotating secrets on systems lacking dual-active support, plan cutovers to avoid downtime, yet **never allow transition delays to drag on indefinitely**. If a leaked secret is actively exploited, prioritize urgent containment and revocation per risk while coordinating service recovery.

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Issued: Check owner and policy
    Issued --> Active: Securely delivered to workload
    Active --> Rotating: Scheduled or risk detected
    Rotating --> Active: Consumer uses new credential
    Rotating --> Revoked: Old credential disabled
    Active --> Revoked: Leaver / workload retired / incident
    Active --> Expired: TTL elapsed
    Revoked --> Verified: Confirm no longer valid
    Expired --> Verified: Confirm expiration behavior
    Verified --> [*]
```

These illustrative states apply **per credential version**: on rotation, the old version transitions to `Revoked` while the new version follows its own `Issued → Active` lifecycle. A revoked credential must never revert to active.

## 13. Joiner–Mover–Leaver: Handling Human-Created Secrets

### 13.1. Joiner — Grant Access, Not a "Shared Key"

New hires receive personal IdP accounts, SSO/MFA login, and job-appropriate roles. A developer may receive rights to **manage secret metadata or deploy in dev**, without default read access to plaintext production secrets.

When creating a new integration, record **business owner, technical owner, and workload identity**, avoiding treating the creator's personal credential as a long-term service account. Rights to administer secrets-manager configs should be separated from runtime secret retrieval.

### 13.2. Mover — Transition Roles and Review All Access Paths

When an employee switches teams or projects, remove old roles and review secret read/edit rights, deploy permissions, service principals they managed, and personal tokens. If a workload stays active, hand over ownership and trim rights to actual need; never leave an old team's API key alive merely because a pipeline still runs.

### 13.3. Leaver — Revoke Out-of-Band Credentials Too

Disabling the IdP and blocking SSO logins are necessary, yet do not reliably revoke:

- PATs/API tokens created by the user in external systems.
- Cloud access keys or SSH private keys used for direct access.
- Local accounts, sessions, refresh tokens, certificates, and secondary keys.
- Shared secrets or service-account passwords previously known by the user.
- Vault retrieval rights, CI/CD configs, or impersonation paths.

At departure, **revoke personal credentials and secret read/modify permissions**, evaluate rotating any secrets the person knew, and **hand over workload ownership**. An application service account must not be blindly deleted merely because its human owner departed; verify dependencies and transition safely.

### 13.4. External and Contractor Accounts

Contractors may not appear in employee HRIS yet hold repo access, secret access, or vendor tokens. Require an internal sponsor, contract expiration, end timestamp, and dedicated deprovisioning. When a sponsor transfers or departs, contractor access and review accountability must also be re-evaluated.

## 14. What IdP, SSO, SCIM, and RBAC/ABAC Do—and Do Not—Solve

| Component | Role | Limitation regarding hard-coded credentials |
|---|---|---|
| **IdP** | Manages identities, workforce status, and authentication | API keys decoupled from IdP stay active after account lock |
| **SSO/MFA** | Protects IdP-integrated login flows | Hard-coded secrets calling APIs directly bypass MFA and SSO |
| **SCIM/provisioning** | Creates/updates/disables supported app users, groups, attributes | Does not revoke all secrets, PATs, sessions, or integration keys |
| **RBAC** | Bounds secret-access, admin, and resource rights | Over-broad roles give leaked secrets a massive blast radius |
| **ABAC** | Enforces workload, environment, time, and resource conditions | Stale attributes or missing target enforcement nullify controls |
| **PAM/PIM** | Governs privileges, checkouts/rotation, JIT | Previously committed secrets must still be revoked even after moving to a vault |
| **IGA/access review** | Certifies owners, purpose, permissions, and revocation | Reviews fail if revoke decisions never execute at targets |
| **Secrets manager / issuer** | Mints, stores, rotates, and revokes audited credentials | Still requires sound trust, policy, identity, and runtime config |

Core takeaway: **secure SSO logins cannot excuse a production API key sitting in Git**. That credential's authentication path is an independent entry vector and must be governed across its own lifecycle.

## 15. Early Detection via Secret Scanning and Context Checks

### 15.1. Detection Layers

Implement scanning across:

1. **Editor/pre-commit:** warn developers before committing secret patterns or private keys.
2. **Pull request/CI:** scan diffs and sensitive files; enforce merge blocks when a real secret is confirmed.
3. **Repository/history:** scan existing branches, tags, and commits; correlate alerts from Git hosting.
4. **Artifacts/containers:** inspect images, bundles, layers, build outputs, configs, or accidentally packaged files.
5. **Runtime/issuer:** inventory active credentials, lifetimes, usage, and unowned credentials.
6. **Events/incidents:** monitor provider alerts when secrets surface or exhibit anomalous use.

Scanners usually combine **format patterns, entropy, context checks, and validity verification**. Dummy data, hashes, public IDs, and random strings can trigger false positives. Triage workflows must clearly distinguish `SUSPECTED`, `VERIFIED_SECRET`, `REVOKED`, and `FALSE_POSITIVE`; never silently dismiss findings merely to unblock a pipeline.

**Never paste real secrets into issues, PR comments, tickets, or scanner logs** to explain a finding. Reports should reference safe fingerprints/IDs, restricted file paths/locations, issuer, risk level, and remediation status.

### 15.2. Illustrative Scanner Policy

```yaml
secretScanningPolicy:
  scan:
    - "pre-commit"
    - "pull-request"
    - "repository-history"
    - "build-artifacts"
  verifiedSecret:
    mergeAllowed: false
    notify: "security-and-resource-owner"
    requiredActions:
      - "REVOKE_OR_ROTATE"
      - "VERIFY_TARGET_CREDENTIAL_INVALID"
      - "REMOVE_SECRET_FROM_DELIVERY_PATH"
      - "REVIEW_EXPOSURE_AND_LOGS"
  falsePositive:
    requireReason: true
    recordReviewer: true
```

This is an **illustrative policy expressing concepts**, not a drop-in config for a specific secret scanner. Verify tool names, rule syntax, and validation features per platform.

## 16. Incident Response After Committing a Credential

Once a real credential appears in source or an artifact, assume anyone with read access to that copy **may have seen the value**. Act according to sensitivity and evidence:

### Step 1 — Identify Secret, Owner, and Scope

Determine credential type, issuer, resource, owning person/workload, effective permissions, issuance time, usage history, affected repos/commits/artifacts, public/private exposure, and downstream copies. Never post the full secret in reporting channels.

### Step 2 — Block Use of the Exposed Credential

**Revoke immediately** if abuse is suspected or risk is high; if a critical production credential is active, coordinate issuing a replacement and switching consumers within incident tolerances. Some systems support dual-version safe rotation; others require cutting access first and restoring service afterward. Protecting systems and data takes priority per incident response policy.

### Step 3 — Issue a Safe Replacement Credential

Migrate the app to workload identity, federation, or a vault. The new credential must differ from the old value, carry least-privilege scope and TTL, and reach only authorized workloads. Never commit the new secret as a "quick fix," which repeats the incident.

### Step 4 — Verify Revocation at the Target

Check issuer status, effective permissions, related sessions/tokens, and post-revocation usage logs. Where API verification is impossible, document the limitation and apply owned compensating controls. **A successful revoke API call does not always prove existing sessions or derived credentials are invalidated.**

### Step 5 — Clean Exposure Paths

Refactor code to avoid embedded secrets, purge plaintext from configs and pipelines, and inspect PRs, CI logs, caches, images, artifacts, and mirrors. If history rewriting is needed, coordinate under repository governance while preserving forensic evidence. Restrict read access to uncleaned sources.

### Step 6 — Investigate Unauthorized Usage

Inspect issuer/API audit logs, network sources, resources, actions since potential exposure, newly minted tokens/roles, and config/data changes. Escalate incident severity if credible abuse indicators appear. Never conclude "no breach" solely from missing logs.

### Step 7 — Prevent Recurrence

Add secret scanning, branch policies, CI permission bounds, owner inventories, credential reviews, standardized rotation, and developer guidance. Avoid relying solely on training while keeping workflows that force engineers to hard-code static secrets.

```mermaid
sequenceDiagram
    participant S as Secret scanner
    participant O as Owner / Security
    participant I as Credential issuer
    participant W as Workload / CI
    participant R as Repository / artifacts
    S->>O: Suspected secret detected in commit
    O->>I: Verify ID, scope, and active status
    I-->>O: Credential active and permission scope
    O->>I: Revoke / rotate per risk
    I-->>O: Old credential status
    O->>W: Migrate to federation or new secret
    W-->>O: Consumer running with new credential
    O->>I: Verify old credential no longer valid
    O->>R: Purge plaintext and check related copies
    O->>O: Review logs, store evidence, close remediation
```

## 17. Auditing and Tracking Data

A secret inventory record should contain:

| Attribute | Purpose |
|---|---|
| `credentialId` / safe fingerprint | Identify and reconcile without exposing the secret |
| `issuer` / `targetSystem` | Know where to authenticate, revoke, and query logs |
| `workloadId` / `subjectId` | Identity represented by the credential |
| `businessOwnerId` / `technicalOwnerId` | Purpose decision maker and technical operator |
| `resourceScope` / `permissions` | Assess least privilege and blast radius |
| `createdAt` / `expiresAt` / `lastRotatedAt` | Track lifecycle and overdue credentials |
| `lastUsedAt` / `allowedSources` | Evaluate usage, anomalies, and dependencies |
| `distributionMethod` | Vault, federation, runtime injection, or legacy |
| `exposureStatus` / `incidentId` | Track exposed secrets and remediation |
| `revokedAt` / `targetVerifiedAt` | Confirm revocation was enforced |

Never put **plaintext secrets** into registries or logs for reconciliation convenience. Records may reference a secrets-manager path or credential ID; viewing actual values must require separate controlled access.

### Query to Detect Expired or Ownerless Credentials

Assume an internal table `credential_inventory`. The SQL uses PostgreSQL-like syntax and is illustrative only:

```sql
SELECT credential_id, issuer, workload_id,
       business_owner_id, expires_at, last_rotated_at
FROM credential_inventory
WHERE status = 'ACTIVE'
  AND (
      business_owner_id IS NULL
      OR (expires_at IS NOT NULL AND expires_at < CURRENT_TIMESTAMP)
      OR (secret_type = 'STATIC' AND last_rotated_at IS NULL)
  );
```

This produces an **investigation list**, not a conclusion that every flagged credential is leaked. Inventory data may lag behind issuers; read back actual state. An expiring access token does not rotate like a static password; governance must classify credential types before acting.

### Query to Find Keys Active After Creator Departure

```sql
SELECT c.credential_id, c.issuer, c.workload_id,
       c.created_by_person_id, p.employment_status
FROM credential_inventory c
JOIN people p ON p.person_id = c.created_by_person_id
WHERE c.status = 'ACTIVE'
  AND p.employment_status = 'TERMINATED';
```

This signals a need to **inspect ownership and dependencies**. Not every service credential created by a former employee should be deleted immediately: the workload may still validly run. Hand over ownership, verify usage sites, and rotate if the departed person could retain a copy.

## 18. Plan to Eliminate Hard-Coded Secrets from Projects

### Phase 1 — Inventory and Block New Secrets

Catalog repositories, CI, artifacts, images, configs, and credential issuers. Enable pre-commit and PR scanning and establish rules banning plaintext secrets in code. Confirmed findings require owners, deadlines, and risk tiers.

### Phase 2 — Map Dependencies

For each credential, locate consuming workloads and environments; inspect distribution, required permissions, rotation capability, dependent sessions/tokens, and migration plans. Watch for secrets copied across multiple apps requiring phased consumer cutovers.

### Phase 3 — Build Secure Credential Delivery Channels

Prefer managed identities/federation. Where secrets remain necessary, deploy a secrets manager with workload-scoped read policies. Avoid one "omnipotent vault account" shared across apps. Configure runtime retrieval and remove hard-coded fallbacks.

### Phase 4 — Rotate and Revoke Old Credentials

Issue new least-privilege credentials, switch consumers, verify behavior, and disable old ones per risk. Never commit new credentials to repos. If abuse is suspected, initiate incident response and prioritize urgent revocation.

### Phase 5 — Scrub Copies and Verify

Check HEAD, history, artifacts, CI logs, and published images. Coordinate history rewrites with repo owners and active branch users. Confirm at issuers that old secrets fail, monitor API calls attempting revoked credentials, and resolve remaining errors.

### Phase 6 — Sustain Controls

Register credentials in an owned inventory and review scopes/lifecycles periodically. Tie JML events to personal rights, personally created tokens, and workload handovers; alert on unrotated secrets, ownerless secrets, and active keys for retired integrations.

## 19. Post-Migration Solution Testing

| Test | Expected result |
|---|---|
| Fresh clone of repository | No plaintext secrets in current files |
| Secret scanner on PRs and relevant history | Detects or blocks real secrets, with false-positive workflow |
| Build artifacts and container images | Contain no confidential credentials |
| Runtime starts without supplied secret | Startup or sensitive task fails safely without hard-coded fallback |
| Runtime with valid workload identity | Receives scoped credential and connects to intended target |
| Spoofed wrong workload/namespace/repo | Cannot obtain another workload's credentials |
| Read-only workload | Write/delete attempts denied at target system |
| Revoked old secret | Rejected by issuer/target; dependent sessions/tokens handled per design |
| Newly rotated secret | Valid consumer continues; old version disabled and audited |
| Owner Mover or Leaver | Personal access revoked, workload handed over, old secrets reviewed |
| Pipeline triggered from untrusted source | Cannot access production secrets or deploy federation roles |
| Logs and crash reports | Contain no plaintext credentials or full tokens |

Test using **test credentials, controlled environments, and authorized resources**. Never paste real secrets into tickets or ask others to test leaked keys outside approved procedures.

## 20. Metrics and Improvement Targets

Programs reducing hard-coded credentials can track:

- **Active real secrets detected in repositories** and time from detection to issuer revocation.
- **Percentage of workloads using federation/managed identities** versus static credentials.
- **Percentage of credentials with explicit owner, TTL/rotation, and scope**.
- **Exposed secrets lacking verified revocation**, separating "removed from code" from "still active."
- **Over-privileged, unused, or unattached credentials**.
- **Personal keys/PATs used in CI/CD**, especially after creator Mover/Leaver.
- **PR scan coverage**, triage time, false-positive rate, and pre-merge fix rate.
- **Secret leaks via images, logs, and artifacts**, governing delivery paths beyond Git.

Never judge effectiveness by scanner alert counts alone: higher alerts may reflect expanded scanning scope. Better indicators are **exposed credentials actually invalidated**, narrower scopes, and fewer ownerless static secrets.

## 21. Self-Check Scenarios

**Scenario A.** A development team deletes a production password from `application.yml` and commits the change. The old password still works. Is remediation done?

**No.** Revoke/rotate at the issuer, update consumers, inspect Git history/CI/artifacts, and verify the old password no longer works.

**Scenario B.** An API key is Base64-encoded and hard-coded in `Config.java`. Is it safer?

**Not for confidentiality.** Base64 decodes directly; the secret still spreads via source and artifacts.

**Scenario C.** CI pulls secrets from a vault, yet runs workflows with production vault read access on every forked pull request. Is this sound?

**No.** Restrict access by trusted source, environment, subject/audience, and approval workflow; a vault cannot compensate for an overly permissive trust policy.

**Scenario D.** A 15-minute token is obtained via workload federation, yet its target role holds tenant-wide admin rights. What flaw remains?

**Over-broad permissions.** Short-lived tokens limit credential lifetime, yet least privilege must still be enforced on resources and actions.

**Scenario E.** A departing employee created an API key for a backup job. IAM plans to delete the key immediately without checking the job. Is that right?

**Assess dependencies and risk first.** Revoke personal access, hand over ownership, and migrate to a valid workload identity; if the key leaked or shows abuse, prioritize containment/revocation per incident response.

**Scenario F.** A password moves from source code into a CI environment variable; the pipeline still runs `echo` on all env vars in logs. Is the problem solved?

**No.** The secret still leaks via logs. Control log access, block environment dumps, use safe runtime injection, and reduce static-secret reliance.

**Scenario G.** Repository history was rewritten. Since main branches no longer contain the token, can rotation be skipped?

**No.** Clones, forks, and old copies may still hold the token. Only revocation/rotation and issuer verification stop the old credential from working.

**Scenario H.** Frontend JavaScript fetches an OAuth client secret from an API and uses it directly to request access tokens. Should this be done?

**No.** Client-side code and data sent to browsers can be extracted. Public clients should use appropriate flows (e.g., Authorization Code with PKCE where applicable) and keep confidential client secrets on protected server-side components.

## Conclusion

**Hard-coded credentials in source code are an IAM anti-pattern because they turn access rights into copyable values outside identity lifecycles and approval controls.** Deleting a string from a file does not invalidate a credential; it must be revoked or rotated at the issuer, checked across copies, artifacts, and logs, and verified at target systems. Sustainable design prioritizes **workload identity/federation, short-lived credentials, RBAC/ABAC-governed secrets managers, clear owners, auditing, and end-to-end CI/CD secret scanning**. Tying those controls to **Joiner–Mover–Leaver, IdP/SSO/SCIM, and access reviews** cuts orphaned secrets, residual privileges, and unauthorized access after role changes or departures.

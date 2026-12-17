# Do Not Use Default Credentials

## Learning Objectives

After this lesson, you can:

1. Identify **default credentials** across applications, appliances, containers, databases, CI/CD pipelines, and cloud services; explain why they create vulnerabilities even before active exploitation.
2. Distinguish vendor-wide shared credentials, sample credentials, per-installation generated credentials, and dynamically issued service identities.
3. Design **initial provisioning (bootstrap)**, storage, usage, rotation, and revocation workflows following secure defaults and least privilege.
4. Apply the rule **without valid credentials, refuse to start or refuse authenticated operations** rather than falling back to backup passwords.
5. Define testing criteria and architecture review evidence before deployment.

## 1. What Are Default Credentials and Where Is the Danger?

A **credential** is authentication material used to prove identity or access rights: passwords, API keys, access tokens, private keys, SSH keys, certificates paired with private keys, or service-to-service secrets.

A **default credential** is a credential shipped out of the box or used as a fallback before a deployer provisions a proper one. The greatest risk arises when **multiple installations share a known, guessable secret discoverable in documentation, source code, images, or sample configs**.

Examples:

- An administrative account with a shared sample password across every installation.
- An application automatically using `changeme` when the `DB_PASSWORD` environment variable is unset.
- A demo API key baked into an image and accidentally accepted in production.
- Devices or appliances sharing one SSH private key copied across every unit.
- Staging and production sharing one service token created from a sample config.
- Initial bootstrap accounts or tokens remaining valid after setup finishes.

**An account name like `admin` is not itself a secret.** The core issue lies in the authentication mechanism, privileges, and accompanying secret: whether it is guessable, shared, leaked, left active unnecessarily, or unreplaced. Renaming the user is insufficient if the password stays identical across systems.

### Distinguishing Cases That Are Often Conflated

| Type | Example | Assessment |
|---|---|---|
| Shared default secret | Same admin password across every installation | **Unacceptable** for live environments; anyone knowing the secret in one place can try it everywhere. |
| Sample secret in docs | `YOUR_PASSWORD_HERE` or `changeme` | Guidance placeholder only; the system must reject it if used as a real credential. |
| Per-install randomly generated secret | Each device receives a distinct, strong initial password | Suitable for bootstrap if delivered securely, permission-scoped, and rotated/revoked per policy. |
| One-time temporary credential | Account-setup invite token, time-bound and subject-bound | Useful for onboarding when generated securely, purpose-scoped, expired, and single-use. |
| Dynamically issued workload identity | Workload identity or short-lived token issued by a trusted system | Often preferable to static long-lived secrets, though permissions, issuer auth, and lifecycle still need management. |

Never evaluate solely by password length. A long password that is **identical across environments**, stored in source repos, or previously leaked is still wrong.

## 2. An Incident Starting from a Fallback Value

Suppose a team builds a scheduling app using PostgreSQL. For local convenience, initial config says:

```python
# INSECURE EXAMPLE — for analysis only
import os

db_user = os.getenv("DB_USER", "scheduler")
db_password = os.getenv("DB_PASSWORD", "changeme")
```

During production deploy, the pipeline forgets to pass `DB_PASSWORD`. The app still starts and tries connecting with the sample password. If the database was initialized by an installer using the matching value, the system runs unintentionally with a predictable credential. The flaw lies not in user login, but in the **architectural decision on missing-config behavior**.

A possible attack scenario:

1. An attacker locates an accessible service or administrative port.
2. They check publicly documented defaults for that software or image.
3. If the sample credential remains active, they authenticate as a legitimate account.
4. Broad privileges on that account turn an initial config slip into data reads, config edits, or lateral movement.

The diagram shows the relationship between decisions:

```mermaid
flowchart TD
    A["Deploy new installation"] --> B{"Valid credential provisioned?"}
    B -- "No" --> C["Refuse to start sensitive component"]
    B -- "Yes" --> D{"Credential scope and identity valid?"}
    D -- "No" --> C
    D -- "Yes" --> E["Connect to target service"]
    E --> F["Check action/resource permissions"]
    F --> G["Execute permitted operation"]
```

The rule here is **fail closed**: missing or unretrievable required credentials must produce an observable failure, never activate a shared credential as a fallback. Refusing to start a required component may temporarily lower availability, yet prevents running with unmanaged identities.

## 3. Identifying Where Default Credentials Can Exist

Checking login forms alone is insufficient. A system can hold many credential types across trust boundaries.

| Component | Credentials to Review | Typical Risk |
|---|---|---|
| **Web apps and APIs** | Admin accounts, API keys, session/JWT signing secrets, support accounts | Anyone knowing a shared secret can forge accounts or sessions. |
| **Databases / caches / message brokers** | App account passwords, root/admin accounts, management tokens | Direct access to data or system control. |
| **Containers / VMs / appliances** | Default passwords, SSH private keys, sample image accounts | Multiple machines accessible via the same secret. |
| **Cloud / IaC** | Access keys, service account credentials, secrets in Terraform vars or manifests | Credentials leaked via Git, state files, logs, and config copies. |
| **CI/CD** | Deploy tokens, runner credentials, sample pipeline variables | One reused token can impact multiple environments or projects. |
| **Third-party systems** | Sandbox API keys, plugin or dashboard admin passwords | Test keys mistakenly accepted or retaining permissions in live environments. |
| **Setup and recovery flows** | Invite codes, bootstrap passwords, recovery keys | One-time secrets becoming permanent backdoors. |

Secondary surfaces to watch include published container images, sample configs copied to production, VM snapshots, backups, artifact registries, commit histories, and startup scripts.

### Trust Boundaries to State Explicitly

In a browser → API → database app, the browser is **not** a place to hold server secrets. Any secret shipped in client-side JavaScript, public mobile apps, or HTML UI must be treated as **extractable**, even if named `CLIENT_SECRET`.

Likewise, traversing an internal network does not make a default credential safe. If one workload is compromised, a shared secret can allow access to other workloads. Separating identities, secrets, and permissions per workload limits blast radius.

## 4. Designing Initial Provisioning (Secure Bootstrap)

The practical challenge: when a system starts with no accounts or secrets yet, how do you establish access safely without shipping a shared password?

The flow can include these stages:

```mermaid
stateDiagram-v2
    [*] --> Unconfigured
    Unconfigured --> PendingVerification: Begin provisioning
    PendingVerification --> Ready: Valid identity, unique secret
    PendingVerification --> Expired: Bootstrap token expires
    Expired --> PendingVerification: Controlled re-provisioning workflow
    Ready --> Rotating: Rotate credential or key
    Rotating --> Ready: Verify new key and revoke old key
```

### 4.1. Verify Who or What Is Permitted to Bootstrap

Appropriate methods vary by environment:

- **SaaS:** invite the first administrator via a verified channel with a single-use, time-bound setup code; enforce appropriate authentication policies such as MFA for privileged accounts.
- **Devices:** use a setup code or strong credential **unique per device**, delivered via a device-bound channel; bind activation to an authorized owner. Avoid batch-wide shared secrets.
- **Service-to-service:** prefer workload identities, infrastructure-bound identities, or short-lived certificates/tokens issued by a trusted authority rather than baking API keys into images.
- **Self-hosted systems:** operators provision unique credentials from a secret manager before startup; the first step has no unrevocable shared "rescue account."

Never use guessable security questions, non-expiring invite codes, or unauthenticated public activation endpoints to bypass bootstrap verification.

### 4.2. Generate Unique and Sufficiently Strong Credentials

If static secrets are unavoidable, generate them using a **cryptographically secure pseudorandom number generator (CSPRNG)** uniquely per subject or installation. Python example illustrating random generation:

```python
import secrets

def create_service_secret() -> str:
    # 32 random bytes from a cryptographic source;
    # this illustrates generation only, excluding storage.
    return secrets.token_urlsafe(32)

# Transfer directly to the secret manager over a secure channel.
# Never print secrets to logs, commit to Git, or bake into images.
```

Credential length, format, and policy must match the verifying system. For **human-entered passwords**, use setup and verification mechanisms matching the password policy; random machine tokens and human passwords differ in UX, recovery, and guessing-defense needs.

Never print generated secrets to pipeline stdout, public artifact paths, or shell commands captured in history. If an initial handoff is required, use a protected secret channel with restricted viewers.

### 4.3. Close the Bootstrap Flow Upon Completion

Once official identities are created:

1. Revoke or expire the initialization token.
2. Stop registering `/setup` endpoints for regular users; if retained, independently verify both state and privileges.
3. Verify sample accounts, invite tokens, and old credentials can no longer be used.
4. Record the setup event and acting principal in an audit log **without logging secret values**.
5. Maintain a separate admin recovery process with identity verification and approval, never reusing a shared setup password.

Requiring users to "change password on first login" is only one layer. If a shared password still allows login prior to that change, it can be exploited between installation and first login.

## 5. Safe Configuration: No Secret Means No Fake Session

A common mistake treats missing secrets as a developer convenience fallback:

```python
# INSECURE: fallback lets production boot with a sample secret
password = os.getenv("DATABASE_PASSWORD") or "example-password"
```

A better design fetches secrets from an authorized source, verifies presence, and refuses to start dependent components when missing:

```python
from collections.abc import Callable


class MissingCredentialError(RuntimeError):
    pass


def require_database_password(
    read_secret: Callable[[str], str | None]
) -> str:
    # read_secret is an adapter to a secret manager or protected provisioning mechanism.
    password = read_secret("orders/database/app-password")
    if not password:
        # Error message never includes secret values.
        raise MissingCredentialError(
            "Database credential has not been provisioned"
        )
    return password
```

This snippet illustrates **one mandatory check** (secret exists). It does not prove the secret is strong, unique, or unleaked. Those properties must be ensured by **provisioning workflows**, management policies, and target service validation. Never validate strength merely by comparing against a tiny list of common strings: shared or leaked secrets can still slip past.

### Secure Defaults Differ Across Configuration Cases

| Case | Recommended Behavior |
|---|---|
| Missing required secret for production DB | Refuse to start dependent component; emit operational alert without leaking secret. |
| Cannot reach credential provisioning system | Do not substitute a sample secret; bound retries or hold component unready. |
| Cannot verify API caller token | Deny request; never fall back to a high-privilege anonymous identity. |
| No initial admin exists yet | Route to verified bootstrap flow; never open a shared admin account. |
| Credential expired or revoked | Stop using old credential, fetch new one per process; never keep old key indefinitely. |
| Dev environment needs test data | Generate environment-specific credentials guaranteed unusable in staging or production. |

**Never log secret values in error messages.** Operational telemetry needs enough context to know *which secret is unprovisioned* and *which component is unready*, without exposing passwords, tokens, or private keys.

## 6. Storing and Using Credentials Across Trust Boundaries

Generating a strong secret and putting it into Git or an image is still insecure. Trace the secret's path from provisioning through revocation.

### 6.1. Provisioning Sources

Architectures often use an access-controlled **secret manager**: workloads authenticate using infrastructure-assigned identities and read only secrets needed for their role. Certificate authorities or identity providers can issue dynamic credentials where supported.

For instance, `orders-api` should hold read rights to `orders/prod/database-app` only for its production workload identity. An invoice worker uses a distinct identity and secret. Never grant every app read rights to the entire secret store.

### 6.2. Delivering Secrets to Workloads

The Kubernetes manifest below **references** an existing secret without embedding real passwords:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      containers:
        - name: api
          image: registry.example.org/orders-api:1.0.0
          env:
            - name: DATABASE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-database
                  key: app-password
                  optional: false
```

Significance: if the reference does not exist, the container will not run normally with a fallback password. However:

- Kubernetes **Secrets do not automatically guarantee strong encryption everywhere**; manage RBAC, encryption at rest where supported/configured, node access, and delivery methods.
- Environment variables can surface via diagnostics, crash dumps, or process inspection. For higher risk, consider permission-restricted file mounts, secret providers, or dynamic credentials.
- The image address above is illustrative only; real deployments need image verification and supply-chain controls.
- Create secrets via secure channels—**never** commit Base64-encoded strings to Git and call it encryption.

### 6.3. Permission Models

Least privilege must apply **after** authentication succeeds. Even with a unique DB password, connecting under an admin role means any API flaw threatens the entire database.

| Identity | Permissions to Grant | Permissions to Strip Unless Needed |
|---|---|---|
| Order API | Read/write required business tables within permitted tenant scope | Superuser rights, role creation, access to all databases |
| Report worker | Read authorized dataset; write only to target report store | IAM management, cloud config edits, delete all buckets |
| Deployment pipeline | Deploy versions of designated service and environment only | Read all projects' secrets; org-wide admin privileges |
| Operators | Role-based admin rights with strong auth and auditing | Unattributed shared accounts |

Unique credentials curb mass compromise; **scoping permissions** limits damage if one credential still leaks.

## 7. Lifecycle Management: Beyond Changing the First Password

Avoiding default credentials is an ongoing operational requirement.

### 7.1. Inventory

For each credential, store *non-sensitive* metadata: owner identity, consuming component, purpose, permission scope, environment, issuer, replacement procedure, expiration/revocation policy, and operational contact. **Never store actual secret values in the inventory.**

### 7.2. Rotation

For credentials requiring updates on staff changes, suspected leaks, or scheduled policies, a safe rotation flow includes:

1. Provision a new credential independent of the old one, with equal or narrower permissions.
2. Update references in workloads and verify connectivity with the new credential.
3. Roll over instances, background jobs, and pipelines per plan.
4. Revoke the old credential once everything has migrated; if compromised, prioritize rapid revocation even with controlled disruption.
5. Verify the old credential no longer works and record the result without exposing values.

Some systems support overlapping dual credentials for zero downtime; others do not. **Never assume** zero-downtime rotation is always possible; decide based on service behavior and risk. With short-lived dynamic tokens, issuance/revocation flows can be platform-managed rather than manual password rotations.

### 7.3. Revocation and Recovery

When retiring a workload, ending an integration, or offboarding staff, disable the corresponding credential. Restoring an old backup must never resurrect revoked credentials. Recovery keys and "break-glass" access need dedicated owners, custody channels, approvals, and audits—avoid turning them into new default passwords.

### 7.4. Abuse Detection

Monitor anomalous logins, repeated auth failures, credentials used outside expected environments or locations, permission changes, and unauthorized secret-manager reads. Curb guessing via appropriate rate limits, MFA, network controls, and policy lockouts, remembering that default credential scanning is primarily a **configuration prevention** issue, not just a monitoring problem.

## 8. Comparing Service-to-Service Authentication Options

Suppose `orders-api` calls `billing-api`. Three options exist:

| Option | Characteristics | Trade-offs / Risks |
|---|---|---|
| **One system-wide shared API key** | Easy initial setup | Compromise in any service affects everything; hard to attribute or selectively revoke. |
| **Per-workload API keys in a secret manager** | Scoped and revocable per identity; rotated per service | Requires provisioning, distribution, and rotation management. |
| **Workload identity + short-lived tokens or mTLS** | Reduces long-lived static secrets; identity bound to workload | Requires trust infrastructure, issuer/audience checks, cert/token lifecycle, and grant policies. |

Every option must specify:

- **Who issues the identity?** Why can that issuer be trusted?
- **What does the receiver verify?** Signature, issuer, audience, expiration, peer identity, and revocation status as applicable.
- **What is the permission scope?** Which actions and data may the caller access?
- **What happens if issuance or verification fails?** Deny sensitive operations and log appropriate operational errors.

In multi-tenant systems, a service credential **does not automatically confer access to all tenants**. Services must still confirm the user or task is authorized for the specific tenant and resource.

## 9. Designing So Default Credentials Never Reappear

A release that is safe today can regress when adding modules, copying configs, swapping images, or restoring backups. Embed requirements into **change and deployment workflows** rather than relying on one-off manual fixes.

### 9.1. Before Build

- Review images, dependencies, and sample configs; strip demo accounts and test secrets from released artifacts.
- Forbid real secrets in source code and IaC templates; run secret scanning in repos and pipelines alongside code review since scanners can miss patterns.
- Ensure code has no `password = config or SAMPLE_PASSWORD` or fallback privileged logins.
- Document initial bootstrap and recovery channels before first run.

### 9.2. Before Production Promotion

- Provision dedicated production identities independent of local, test, and staging.
- Confirm credentials come from trusted sources, policies match purpose, and secret-access paths are restricted.
- Test deploying in a production-equivalent environment **without supplying secrets**; the system must fail safely without using samples.
- Confirm demo accounts, setup endpoints, test keys, and old credentials are disabled.
- Verify no secrets appear in container images, public config files, logs, traces, metrics, error messages, or pipeline artifacts.

### 9.3. Post-Deployment

- Monitor credential issuance, rotation, and usage by workload identity.
- Detect ownerless shared accounts, expanded privileges, and overdue secrets.
- Periodically verify bootstrap is closed, old credentials are revoked, and backup restores do not re-enable invalid rights.
- Upon suspected compromise, revoke/rotate and investigate blast radius, including pipeline caches and observability logs.

## 10. Practice Scenario: Sales Application Installer

A team prepares to release a sales application with these traits:

1. The installer creates an admin account with the same password for all customers.
2. Backend reads `DATABASE_PASSWORD`; if empty, it uses a sample password.
3. Worker and API share one API key permitted to read all secrets.
4. CI/CD copies the same set of config variables from staging to production.
5. `/setup/admin` can be called again even after an admin exists.
6. Operators rotate passwords by editing a config file and restarting the service.

### Redesign Task

Propose changes ensuring no shared credentials remain valid post-deployment. Each change must note the **trust boundary**, **failure behavior**, and **verification evidence**.

### Solution Guidance

| Issue | Architectural Decision | Acceptance Evidence |
|---|---|---|
| Shared admin password | Remove sample password. Provision admin via verified invite or unique per-install random credential; apply risk-appropriate MFA. | Two installations share no secrets; sample credential cannot log in. |
| DB password fallback | Require pre-provisioned secret; if missing, app stays unready and never connects with sample password. | Test removing input secret; startup fails cleanly, logs reveal no value. |
| Broad shared key | Separate worker and API identities; grant access only to needed secrets/APIs, preferring short-lived credentials. | Worker cannot read API secrets or other environments. |
| Reused staging config | Partition secret stores and permissions per environment; provision unique production credentials. | Staging credentials fail authentication in production. |
| Lingering setup endpoint | Allow verified, single-use/expiring bootstrap only; close or reject flow once complete. | After admin creation, old bootstrap token is invalidated. |
| Manual file edits | Use controlled provisioning and rotation channels, updating instances intentionally and revoking old keys. | Change audit; verify new key works and old key is rejected. |

This scenario highlights that **unique passwords at the app layer alone are insufficient** if the API and worker share privileged credentials or pipelines reuse secrets across environments.

## 11. Essential Test Matrix

| Test Case | Execution | Expected Result |
|---|---|---|
| Missing required credential | Remove secret reference from test run config. | Dependent component refuses to start or stay ready; no fallback. |
| Sample credential probe | Try documented/installer example values in an authorized test environment. | Cannot authenticate; no sample login works. |
| Cross-install credentials | Provision two independent instances and compare secrets via protected test channel. | Two instances never share the same static credential. |
| Cross-environment credential | Use staging identity against production resource in authorized test. | Denied due to distinct permission boundary or trust issuer. |
| Post-bootstrap check | Reuse init token or hit setup endpoint. | Cannot create a second administrator. |
| Rotation | Issue new credential, migrate workloads, revoke old credential. | New credential works within scope; old one is rejected. |
| Secret system outage | Simulate secret manager failure in test environment. | Never falls back to sample key; clear error and operational signal. |
| Log/artifact leakage | Inspect build outputs, logs, traces, images, manifests, and error responses. | No credential values or private keys appear. |
| Out-of-scope privilege | Use worker identity to access out-of-scope secrets or resources. | Action denied. |
| Backup restore | Restore a snapshot taken before an old credential was revoked. | Revoked credential does not regain validity. |

Execute tests only against authorized environments and accounts; the goal is verifying design decisions, not probing credentials outside scope.

## 12. Architecture Review Checklist

Before approving a design or release, confirm:

- [ ] No passwords, API keys, tokens, or SSH private keys **shared across installations** are accepted in live environments.
- [ ] Example credentials do not appear in runtime config or act as fallbacks when values are missing.
- [ ] Each installation, environment, and workload has its own identity and scoped permissions.
- [ ] A secure bootstrap process exists for initial accounts/rights, verifying the initiator and invalidating one-time credentials.
- [ ] Missing, expired, or unretrievable secrets lead to fail-closed behavior and actionable errors; no implicit privilege path exists.
- [ ] Credentials are generated from proper cryptographic randomness or issued by a trusted identity provider/secret manager.
- [ ] Secrets are never committed to repos, baked into images, sent to clients, or written to logs/build artifacts.
- [ ] Users and service accounts hold only needed rights; demo accounts, shared admins, and ownerless privileges are removed.
- [ ] Revocation/rotation capabilities handle leaks, lifecycle expiry, or permission changes.
- [ ] Recovery, backup, onboarding, and new rollouts never resurrect disabled credentials.
- [ ] Tests cover missing secrets, sample credentials, cross-environment isolation, post-bootstrap, revocation, and scope limits.
- [ ] Runtime state evidence and an accountable owner exist to maintain controls post-release.

**Remember:** "Do not use default credentials" is a decision about **identity lifecycle and access design**, not merely changing one password. A secure system must issue **unique, scoped, time-bound or revocable** credentials, protect them throughout use, and refuse sensitive operations without valid authentication evidence. That combines secure defaults, least privilege, defense in depth, and fail secure from the architecture onward.
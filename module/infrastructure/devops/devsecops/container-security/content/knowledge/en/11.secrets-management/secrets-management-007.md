# Rotating, Revoking, and Replacing Secrets

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Securing containers across build, distribution, and workload runtime: image design, vulnerability scanning, SBOMs, registries, Linux privilege restriction, secrets management, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Secrets Management.  
> **Focus:** Designing and operating the **rotation, revocation, and replacement** lifecycle for passwords, API tokens, access keys, signing keys, certificates, and workload identities; preserving availability during planned updates and minimizing the window an attacker can exploit an exposed credential.

## 1. Introduction: Changing a Secret Does Not Automatically Invalidate the Old One

A payment API on Kubernetes uses a database password. Operations discovers an older configuration value was accidentally written into CI logs. They generate a new password, update the Kubernetes Secret, and announce completion.

In reality, however:

- Running Pods received the password via **environment variables**, so values inside processes **do not auto-update**.
- Other Pods hold open connection pools authenticated with the old credential.
- The database still accepts the old password during an unmonitored overlap.
- Old logs and backups containing the old credential remain elsewhere.
- If an attacker already stole the credential, updating a Kubernetes Secret does not terminate open connections or external tokens.
- A second cluster and a scheduled job have not yet switched to the new credential.

**Core lesson:** A rotation succeeds only when **every new consumer receives and uses the new credential, the old credential is invalidated per security goals, and verification evidence exists at the target system**.

### Learning Objectives

After this lesson, learners can:

1. Distinguish secret, secret version, consumer, source of truth, issuer, and target system.
2. Distinguish planned rotation, emergency revocation, replacement, and short-lived credential renewal.
3. Design a `prepare -> distribute -> switch -> verify -> revoke -> cleanup` workflow with conditional rollback.
4. Select update strategies tailored to database passwords, API keys, OAuth tokens, TLS/mTLS certificates, SSH keys, JWT signing keys, cloud credentials, and registry tokens.
5. Explain Kubernetes Secret limitations: Base64 is not encryption; updating a Secret does not refresh environment variables; projected volumes have sync latency.
6. Deliver secrets safely in Kubernetes, secret managers, and CI without putting secrets into images, Git, or logs.
7. Choose TTLs, overlap windows, deadlines, sync latency budgets, error thresholds, and rollback criteria.
8. Identify what must be done **differently** between routine rotation and suspected credential compromise.
9. Test, monitor, and collect audit evidence sufficient to verify revocation.
10. Practice simulated rotation plans and incident response playbooks without using real secrets.

## 2. Terms That Must Not Be Used Interchangeably

| Term | Meaning | Example |
|---|---|---|
| **Secret** | Sensitive value enabling authentication, decryption, or signing | Database password, API token, private key |
| **Credential** | Authentication proof/object that may hold a secret or keypair | OAuth client credential, X.509 certificate + private key |
| **Secret version** | A specific generation of a secret that may coexist with another | `db-password-v17`, `db-password-v18` |
| **Rotation** | Issuing a new version and migrating consumers per procedure | Periodic DB password change |
| **Renewal/refresh** | Extending or fetching a new credential per lease/token flow | Refreshing a short-lived cloud session |
| **Revocation** | Causing the verifier to reject an older credential | Disabling an old API key or revoking a DB user |
| **Replacement** | Swapping credentials, identities, or issuers when warranted | Migrating from static access keys to workload identity |
| **Expiration/TTL** | Time-based expiry enforced by the verifier | 15-minute access token |
| **Overlap window** | Period during which two versions are simultaneously accepted | API keys A and B both valid |
| **Cutover/switch** | Moving consumers onto the new credential | Updating `activeVersion` or rolling out Pods |
| **Consumer** | Application, job, or agent using the credential | Deployment, CronJob, CI runner |
| **Issuer/authority** | Component issuing and governing credentials | DB, IAM, secret manager, CA, IdP |
| **Source of truth** | Authoritative store tracking versions, owners, and status | Vault, cloud secret manager, IAM inventory |

### 2.1. Three Distinct Actions

**Rotation:** prepare a new credential and switch to it. The workflow may briefly keep the old credential valid to prevent disruption.

**Revocation:** render the old credential unable to authenticate further, ideally at the **final verification point**, not merely deleting a local copy.

**Replacement:** can involve swapping keys, accounts, secret providers, or the entire auth method—for example, replacing a shared DB password with per-workload TTL-bound DB identities.

Running `kubectl delete secret` only removes a distribution object. It **does not revoke** the database password or an external provider's API token.

## 3. Threat Model: Exposure Window and Blast Radius

Secrets can leak via:

- Dockerfile `ARG`/`ENV`, image layers, artifacts, or build caches.
- Git repositories, PR diffs, CI/CD logs, and pipeline variables.
- Kubernetes Secrets read through overly broad RBAC or indirectly via Pod creation rights.
- Debug dumps, process environments, exception messages, and application logs.
- Compromised Pods reading mounted files or credentials in memory.
- Compromised nodes/hosts, backups/snapshots, or over-privileged administrators.
- Laptops, local `.env` files, shell history, and clipboards.
- Network exfiltration from workloads with unrestricted egress.
- Credentials shared across staging and production or across multiple apps.

```mermaid
flowchart LR
    LEAK["Secret exposed"]
    USE["Attacker uses still-valid credential"]
    TARGET["Database / API / registry / cloud IAM"]
    ROTATE["Issue new secret"]
    SWITCH["Switch consumers"]
    REVOKE["Target system rejects old secret"]
    MON["Audit + detect unauthorized use"]
    LEAK --> USE --> TARGET
    LEAK --> ROTATE --> SWITCH --> REVOKE
    TARGET -. "Access trail" .-> MON
    REVOKE -. "Verify rejection" .-> MON
```

The **exposure window** spans from when a secret leaks until revocation takes effect, shaped by detection delay, issuance time, consumer cutover, and verifier revocation enforcement. Rotation limits how long a static credential lives, yet **does not fix the underlying leak** if pipelines keep logging the new credential.

### 3.1. Impact Varies by Credential Type

| Credential | Risky Privileges | Actual Revocation Point |
|---|---|---|
| DB password | Read/write data per DB user and grants | Database auth/user/password/session policy |
| Cloud access key | Call cloud APIs per IAM policy | Cloud IAM/key status and session semantics |
| Registry token | Pull/push images, alter artifacts per scope | Registry/IdP token revocation |
| Service-to-service API key | Call downstream app endpoints | API gateway / authorization service |
| JWT signing private key | Sign tokens accepted by verifiers | Verifier JWKS/trust keys and token policy |
| TLS private key | Impersonate endpoint or client under trust conditions | Certificate trust/revocation, key replacement, network controls |
| SSH private key | Log in while public key/cert stays trusted | `authorized_keys`, SSH CA/principal policy, host authorization |
| Kubernetes ServiceAccount token | Call Kubernetes API per RBAC | Token validity, ServiceAccount/Pod binding, RBAC, API verifier |

**There is no single "revoke all secrets" button.** Each issuer and verifier keeps its own state, caches, and open sessions.

## 4. Standard Lifecycle: From Provisioning to Safe Retirement

A lifecycle breaks down into:

1. **Inventory and classify:** what is the secret, who issues it, where is it used, and which trust zone does it belong to?
2. **Issue/generate:** create a new version via approved cryptographic/CSPRNG mechanisms or issuers.
3. **Store:** persist in a secret manager or protected source per policy.
4. **Distribute:** deliver to authorized consumers via identity and access policies.
5. **Activate:** update apps, Pods, jobs, or verifiers in a safe sequence.
6. **Verify:** confirm new connections succeed with the new credential and no clients still use the old one.
7. **Revoke:** invalidate the old credential at the issuer.
8. **Cleanup:** remove unneeded copies and old secrets across distribution stores, caches, logs, and backups per policy.
9. **Audit/review:** archive evidence, update inventory, alert thresholds, and next rotation date.

```mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> NewIssued: generate / issue
    NewIssued --> Distributed: protect + deliver
    Distributed --> ActiveNew: switch consumers
    ActiveNew --> Verified: functionality + usage evidence
    Verified --> OldRevoked: revoke old at issuer
    OldRevoked --> Closed: cleanup + audit
    Closed --> [*]
    Distributed --> RolledBack: validation failed and old still safe
    ActiveNew --> RolledBack: safe rollback permitted
    RolledBack --> Planned: diagnose and retry
```

**Note:** This rollback diagram describes **planned rotation when the old credential is uncompromised**. When compromise is suspected, restoring the old version is unsafe; follow the emergency procedure instead.

## 5. Inventory and Ownership Are Prerequisites

You cannot rotate a secret safely without knowing every consumer using it.

### 5.1. Recommended Record Fields

| Field | Example |
|---|---|
| Secret ID | `payments/prod/db/reader` |
| Credential type | Database username/password |
| Issuer/verifier | PostgreSQL service |
| Owner | Payments platform team |
| Environment | Production, regions A and B |
| Consumers | Deployment `payments-api`, CronJob `settlement` |
| Storage | Approved secret manager, version 18 |
| Delivery | CSI/projected file or approved operator |
| Scope | Read-only on assigned schema |
| TTL/rotation policy | Per risk classification and issuer capability |
| Last/next rotation | Timestamps in change system |
| Evidence | Change ID, auth logs, rollout status |
| Recovery | Staged new credential or controlled break-glass |

Never put **real secret values** into the inventory. Store metadata, paths/references, owners, versions, and scopes only.

### 5.2. Finding Indirect Consumers

Beyond primary Deployments, check:

- CronJobs, batch jobs, and one-off migrations.
- Sidecars, agents, and admission webhooks.
- Build pipelines and release automation.
- Backup/restore agents, ETL, and reporting workers.
- Disaster recovery clusters, shared staging (avoid), and unmigrated regions.
- Service meshes/ingress controllers, registry mirroring, and image pulls.
- External SaaS integrations and third-party clients.

A secret may look "rotated" for the primary API yet **remain unrotated** for a weekly job. Inspect across windows covering full operational cadences or maintain an active inventory.

## 6. Rotation Types: Scheduled, Event-Driven, and Emergency

### 6.1. Scheduled / Risk-Based

Periodic rotation helps long-lived, high-impact static credentials. Cadence depends on:

- Support for concurrent parallel versions.
- Data value/risk and organizational policy.
- Current TTL and exposure surface across CI, logs, and backups.
- Operational and testing overhead.
- Detection coverage for credential misuse.

No single 30/60/90-day cadence fits every secret. For short-lived tokens and workload identities, **automatic expiration and safe re-issuance** generally beat manual scheduled swaps.

### 6.2. Event-Driven

Rotate when:

- Personnel or service owners leave.
- Access scopes or trust boundaries change.
- A credential was copied to an unintended environment.
- Publishers, CAs, IdPs, or signing processes rotate keys.
- New capabilities enable narrower rights or migrating static secrets to dynamic ones.
- Releases/upgrades alter cryptographic algorithms or compliance rules.

### 6.3. Emergency Response on Suspected Exposure

When a secret may be stolen, **limiting ongoing usability takes priority** over a seamless overlap. You may need to:

- Disable the old key/account immediately if risk is high.
- Block network/API paths temporarily.
- Provision clean credentials with narrowed scope to consumers.
- Terminate or isolate live sessions/connections where supported.
- Preserve audit evidence and locate the leak source.
- Rotate related credentials if the attacker could pivot further.

Any trade-off between availability and containment must match incident severity and be documented by the incident commander or system owner.

## 7. Low-Disruption Pattern: Expand -> Switch -> Verify -> Revoke

This fits when the target system **supports multiple active credentials concurrently** or parallel identities can be created.

```mermaid
flowchart TB
    OLD["Credential A currently in use"]
    NEW["Issue credential B; equal or narrower permissions"]
    TEST["Validate B in staging/canary"]
    PUBLISH["Distribute B via secret manager"]
    SWITCH["Reload/roll out all consumers to B"]
    OBSERVE["Monitor connections, errors, A/B usage"]
    REVOKE["Disable/revoke A at verifier"]
    FINAL["Verify A is rejected; cleanup + audit"]
    OLD --> NEW --> TEST --> PUBLISH --> SWITCH --> OBSERVE --> REVOKE --> FINAL
```

### 7.1. Invariants to Maintain

- Only approved issuers/secret managers generate credential B.
- Credential B carries equal or narrower scope than A—never gratuitously wider rights.
- Consumers never receive B via images, commits, or logs.
- Every consumer switches and authenticates cleanly before scheduled revocation of A.
- Post-revocation, verify **the target system actively rejects A**, not merely that the secret source updated.
- If A was exposed, do not stretch overlap beyond strict necessity.
- Audits log **IDs/versions**, never plaintext values.

### 7.2. Overlap Windows Must Have Deadlines

Conceptual planning formula:

\[
T_{\text{overlap}} \ge T_{\text{distribution}} + T_{\text{rollout}} + T_{\text{validation}} + T_{\text{buffer}}
\]

Variables represent measured system properties, not universal constants:

- `T_distribution`: secret manager, sync, and cache propagation latency.
- `T_rollout`: deployment duration and connection draining.
- `T_validation`: observation time across APIs, jobs, and batch paths.
- `T_buffer`: margin for retries or slower regions.

During compromise incidents, security teams may shrink `T_overlap` close to or equal to 0, accepting controlled disruption to stop misuse of the exposed secret.

### 7.3. Set Hard Deadlines

Never leave A and B active indefinitely because "nobody dared turn off A." Every rotation requires an owner, cutover deadline, revocation deadline, and escalation path if a consumer stalls.

## 8. What If a System Supports Only One Password at a Time?

Some services allow only **one active password** per account. Changing it immediately breaks new connections from Pods still holding the old value.

Options:

1. **Create a second account** with identical least-privilege grants and migrate consumers onto it. Usually the cleanest approach where DB/app policies allow.
2. Use a credential broker/proxy supporting leased auth to eliminate static passwords in apps.
3. Where parallel identities are impossible, perform coordinated maintenance: throttle traffic, update verifier, and roll out consumers within an approved maintenance window.
4. Design apps to re-fetch credentials from the secret manager upon controlled auth failures, avoiding retry storms.
5. Plan long-term migration to short-lived/dynamic credentials or workload federation.

**Never assume** one database user can hold two simultaneous passwords unless the engine/provider explicitly supports it. Dual-user examples later in this lesson are conditional patterns.

### 8.1. Connection Pooling Complicates Rotation

Already-authenticated DB connections can remain alive even after a password changes (depending on engine, server policy, and session behavior). Therefore:

- Test **new connection authentication** with the new credential.
- Test idle connections, reconnection behavior, and pool max lifetimes/recycling.
- Measure surviving sessions under identity A.
- During compromises, evaluate terminating active sessions for identity A.
- Never equate "new logins with A fail" with "all old A sessions are closed."

## 9. Secret Governance Components: Issuer, Distribution, Verifier

### 9.1. Three Components Are Not Necessarily One System

| Role | Example | Responsibility |
|---|---|---|
| **Issuer/authority** | DB, IAM, CA, API provider | Creates, scopes, and invalidates credentials |
| **Secret manager** | Vault / cloud secret manager | Stores versions, ACLs, leases, audits |
| **Delivery mechanism** | Kubernetes Secret, CSI, SDK/agent | Brings versions to workloads |
| **Verifier** | DB / API gateway / TLS peer | Decides whether a presented credential is accepted |
| **Consumer** | App process, Pod, job | Reads/reloads and presents credentials |

A secret manager tagging a version `current` **does not disable** an old database user. Rotation coordinators must track issuer, delivery, and verifier together.

### 9.2. Dynamic Secrets / Leases

Secret managers can issue leased DB credentials or time-bounded STS/cloud credentials. Upon lease expiration or revocation, providers/brokers perform cleanup depending on integration. Account for:

- Lease TTL and renewal mechanics.
- Max TTL and behavior when renewal fails.
- Revocation semantics, server sessions, and eventual consistency.
- Retry/backoff, jitter, and stale caches.
- Network partitions and fail-closed/fail-open policies per risk appetite.

Dynamic secrets shorten credential lifetimes, yet still require app reconnection logic and observability. Never equate **lease expiration** with instantaneous termination of every open session.

## 10. Generating New Secrets Without Leaking Them

### 10.1. Prefer Issuer Generation or Secret Manager Issuance

Platforms like IAM, DBs, CAs, and token providers offer native generation APIs. For random passwords/tokens:

- Use a CSPRNG or platform/library-recommended generator.
- Size entropy and length per issuer requirements and risk tier.
- Never derive "randomness" from timestamps, predictable UUIDs, or user attributes.
- Avoid passing secrets as CLI arguments when safer channels exist.
- Never print secrets into CI consoles, audit reports, Slack, or tickets.

### 10.2. Never Copy Credentials Across Environments

Production, staging, and dev require distinct identities and secrets. Never share registry tokens, DB passwords, TLS private keys, or signing keys across environments just to reduce overhead.

### 10.3. Never Generate or Rotate Secrets Inside a Docker Image

A Dockerfile `RUN` step is the wrong place to embed runtime credentials. Writing a secret into a layer and deleting it later can leave bytes in layers or caches. Build credentials belong strictly in ephemeral build steps and must never enter published artifacts.

### 10.4. Secret Version IDs Are Not Secret Values

Track and audit by ID—such as `db-key-v18` or a version UUID—but **never use version names as passwords**. Values come from the issuer/CSPRNG; version metadata drives transitions, monitoring, and revocation.

## 11. Kubernetes Secrets: Distribution Tool, Not Remote Revocation

Kubernetes Secrets store credentials as API resources; containers read them via:

- Environment variables from `secretKeyRef`/`envFrom`.
- Mounted Secret volumes.
- Projected volumes or platform-provided CSI drivers.
- Operators/external secret controllers syncing from secret managers.

**Important:** YAML `data` fields use Base64 representation, **not encryption**. Protection demands tight RBAC, encryption at rest in control-plane/etcd per cluster setup, transport TLS, auditing, and restricting which workloads can consume Secrets.

### 11.1. Indirect Access Paths

An actor lacking `get secrets` yet allowed to create or edit Pods in a Secret's namespace may launch a workload mounting that Secret depending on admission and RBAC rules. Review `pods/create`, `deployments/update`, service accounts, and admission policies—never stop at `secrets/get` roles.

### 11.2. Naming and Versioning

A Secret like `payments-db-credentials` can hold the active value. For blue/green transitions or explicit version pinning, separate objects like `payments-db-v17` and `payments-db-v18` can be referenced and swapped in Deployments. Choose per controller/rollout policy, and ensure old Secrets do not linger indefinitely.

### 11.3. Updating a Secret Is Not Restarting a Pod

- Environment variables are captured at container startup and **do not change automatically** when a Kubernetes Secret updates.
- Standard Secret volumes update via kubelet **after sync latency** depending on watch/cache/sync and runtime.
- Secrets mounted via **`subPath` do not receive automatic updates** like standard Secret volumes.
- Apps holding open file descriptors to old inodes or reading only at startup continue using stale values even after volume updates.
- CSI and external secret drivers maintain their own refresh intervals and caching semantics; check current docs and test empirically.

Hence, **a "Secret updated" event is not proof that consumers switched credentials**.

## 12. Kubernetes Example: Application Receiving Secrets via Env Vars

Illustrative manifest:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-db-credentials-v18
  namespace: demo-security
type: Opaque
stringData:
  username: demo_reader_b
  password: PLACEHOLDER_ONLY_NOT_A_REAL_PASSWORD
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-api
  namespace: demo-security
spec:
  replicas: 2
  selector:
    matchLabels:
      app: demo-api
  template:
    metadata:
      labels:
        app: demo-api
    spec:
      containers:
        - name: api
          image: registry.example.invalid/team/demo-api@sha256:<approved-digest>
          env:
            - name: DB_USER
              valueFrom:
                secretKeyRef:
                  name: demo-db-credentials-v18
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: demo-db-credentials-v18
                  key: password
```

**Illustration only; do not apply verbatim:** namespace, image digest, and demo database must exist; `PLACEHOLDER_ONLY_NOT_A_REAL_PASSWORD` is not a credential. Never commit real Secrets with `stringData` to Git. In production, Secrets are normally synced via approved controllers/secret managers rather than plaintext YAML.

### 12.1. Migrating From v17 to v18

1. Issue credential B in the DB and verify permissions.
2. Provision `demo-db-credentials-v18` via a controlled workflow.
3. Update the Secret reference in the **Pod template** from v17 to v18.
4. Kubernetes creates new Pods via its rollout strategy; old Pods retain v17 env until terminated.
5. Verify new Pods log in with B, pass readiness, handle traffic, and run background jobs.
6. Once zero A consumers remain and overlap policy permits, revoke A at the DB.
7. Verify the DB rejects A, inspect lingering sessions, and retire v17 per policy.
8. Record change ID, image digest, Deployment revision, and audit trail.

### 12.2. What If You Mutate Data in a Same-Named Secret?

If the Deployment points to a fixed Secret name, updating its data does not trigger new Pods to refresh env vars. Trigger a **controlled rollout/restart**, or use a controller that updates Pod templates when secret versions change. Never assume every cluster runs an automatic secret reloader.

### 12.3. Avoiding Uncontrolled Restart Storms

Use rolling update strategies, readiness probes, PodDisruptionBudgets as needed, canaries, and DB connection-rate monitoring. Verify the app operates cleanly with concurrent old/new credentials during overlap. Mass simultaneous Pod restarts can cause outages if DB connection limits or startup storms aren't accounted for.

## 13. Kubernetes Secret Volumes: Updated Files Do Not Mean Apps Reloaded

When mounting a Secret as a volume (without `subPath`), kubelet updates contents via sync/atomic writer with potential latency. The application must **re-read** to adopt the new value.

Example Pod fragment:

```yaml
spec:
  containers:
    - name: api
      image: registry.example.invalid/team/demo-api@sha256:<approved-digest>
      volumeMounts:
        - name: db-creds
          mountPath: /var/run/app-secrets
          readOnly: true
  volumes:
    - name: db-creds
      secret:
        secretName: demo-db-credentials-v18
        defaultMode: 0400
```

**Note on YAML and file permissions:** `defaultMode: 0400` in YAML can be affected by tool-specific octal parsing; JSON typically requires decimal notation. Furthermore, `0400` owned by root can render files **unreadable to non-root containers** unless ownership/group/CSI semantics align. Never copy this snippet to production without testing actual UID/GID, `fsGroup`, provider semantics, and admission rules. Modes must permit target process reads without opening access wider than required.

### 13.1. Reload Strategies

- Watch the path and **reopen files by path name**, never clinging to an old file descriptor.
- Trigger config/credential reload via OS signals or access-restricted admin endpoints.
- Sidecars/agents detect updates and notify the app via authenticated local APIs.
- Rolling Pod restarts against versioned file names.
- SDKs/agents fetch directly from the secret manager with short TTL caching and safe retries.

### 13.2. Common Failure Modes

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Secret object changed, env still old | Env captured at process start | Roll out Pods or switch delivery mechanism |
| Volume updated, app still sends old auth | App reads only at startup or caches open FD | Implement reload/reopen or controlled restart |
| `subPath` mount never updates | Mount semantics skip standard Secret volume updates | Avoid `subPath` for secrets needing refresh |
| Non-root process cannot read file | Mismatched owner/mode/group | Align file permissions, CSI, and UID/GID |
| Some Pods update slowly | Kubelet sync, controller cache, node lag | Measure propagation, monitor per-Pod versions |
| CSI secret lags | Provider polling/rotation interval or auth error | Inspect CSI provider status, cache, and leases |
| Secret expires during manager outage | App lacks retry or lease renewal failed | Backoff, prefetching, health alerts, fail policy |

### 13.3. Never Accumulate Unbounded Old Versions in One Volume

If multiple versions remain mounted in one directory, consumers can accidentally keep reading stale ones. Keep explicit references to the active version and clean up retired ones on schedule—without removing old versions prematurely while workloads or valid rollbacks still depend on them.

## 14. CSI Drivers, External Secrets, and Secret Managers

When the authoritative Secret lives outside the cluster, options include:

- Secrets Store CSI driver/provider for configured file mounts.
- External Secrets controller syncing from secret managers into Kubernetes Secrets.
- Agents/sidecars fetching and holding credentials in memory/files per TTL.
- Apps calling secret manager SDKs directly via workload identity.

Every mechanism introduces **two lifecycles** to monitor: source version and Pod-delivered version.

```mermaid
flowchart LR
    ISSUER["DB/IAM/CA issuer"]
    MANAGER["External secret manager"]
    SYNC["CSI / external-secret controller / agent"]
    K8S["Kubernetes Secret or projected file"]
    APP["App reloads / reconnects"]
    VERIFY["Verifier accepts new credential"]
    AUDIT["Audit + version health"]
    ISSUER --> MANAGER --> SYNC --> K8S --> APP --> VERIFY
    MANAGER -. "Version" .-> AUDIT
    SYNC -. "Sync status" .-> AUDIT
    APP -. "Active version signal" .-> AUDIT
```

### 14.1. Never Assume Drivers Auto-Rotate Out of the Box

Auto-rotation, polling intervals, Secret object syncing, and error reporting vary by CSI driver, provider, and version. Some setups require opt-in flags or workload restarts. Measure time-to-propagate in staging, alert on controller errors, and verify app reload.

### 14.2. IAM and Namespace Controls

Secret read access must bind to workload identities/ServiceAccounts and exact secret paths—never org-wide wildcards. Review controller RBAC, CSI providers, cloud IAM, node privileges, and admission policies together.

### 14.3. Handling Secret Manager Outages

If the manager is unreachable during refresh:

- Short-lived credentials may expire and break upstream calls.
- Short-term caches can bridge brief outages, never exceeding verifier TTLs.
- Use backoff + jitter on retries to prevent thundering herds.
- Alert ahead of expiry and on refresh errors.
- Define fail policies/runbooks per sensitivity; never widen access or keep compromised credentials alive indefinitely just for uptime.

## 15. Databases: Controlled Dual-User Rotation

Suppose an API needs read access to a set of tables, and the database permits creating two users with identical least-privilege grants. Rather than mutating one user's password in place, create a second user for overlap.

```mermaid
sequenceDiagram
    participant Ops as Rotation controller/Operator
    participant DB as Database
    participant SM as Secret Manager
    participant App as API Pods/Jobs
    Ops->>DB: Create identity B (least privilege)
    Ops->>SM: Store new version credential B
    Ops->>App: Rollout/canary referencing B
    App->>DB: Open new connections with B
    DB-->>App: Accept B
    App-->>Ops: Readiness + traffic OK
    Ops->>DB: Revoke grants / disable A
    Ops->>DB: Verify new logins with A fail
    Ops->>SM: Retire version A + audit
```

### 15.1. Checkpoints

- User B holds **exact** required permissions/schemas, role memberships, and network restrictions.
- Every service, job, and backup agent has switched.
- Logins as B succeed and DB health metrics hold steady.
- Existing open sessions under A are handled per engine/server policy.
- DB auth logs distinguish user A vs. B without printing passwords.
- Revoking A has a firm deadline and owner.
- If B fails, rolling back to A is valid **only if A was not compromised or revoked**.

### 15.2. Never Copy SQL Blindly Across Database Engines

PostgreSQL, MySQL, SQL Server, and managed DBs differ in user creation, grants, disabling logins, and terminating sessions. This lesson outlines the abstract workflow; real execution must use engine/version-specific runbooks and verify effective privileges. Never run unreviewed privileged snippets copied from the Internet.

### 15.3. Connection Pools and Transactions

Improve resilience by ensuring:

- New connections try B once the new version arrives.
- Pools recycle/drain on max lifetime rather than holding A forever.
- Auth retries use bounded backoff.
- Requests do not simultaneously stampede during credential transitions.
- Auth failures, pool saturation, and transaction error rates are monitored during cutover.

## 16. API Keys and Tokens From External Systems

Many SaaS platforms and API gateways permit multiple active API keys per app, enabling low-downtime rotation.

### 16.1. Key A -> Key B Workflow

1. Create B with minimal scope, expiry, and owner.
2. Distribute B to authorized consumers.
3. Validate B in staging/canary without pasting secrets into tickets or logs.
4. Switch all callers to B.
5. Confirm per-key audit metrics show requests using A drop to 0.
6. Revoke A in the issuer console/API.
7. Verify A is rejected at the exact target endpoints and verifiers.
8. Delete A from secret stores and local copies per retention policy.

### 16.2. When Providers Lack Per-Key Usage Logs

- Instrument consumers to log **credential version IDs**, never key values.
- Correlate traces/requests by app and owner.
- Inventory every client and test via controlled canaries.
- Enforce a revocation deadline backed by rollback/runbooks.
- Never extend overlap indefinitely over missing telemetry; file an engineering action item to add version telemetry.

### 16.3. OAuth Access and Refresh Tokens

**Short-lived access tokens** carry brief TTLs; refresh tokens or client secrets often live longer with different revocation mechanics.

- Rotating a client secret does not automatically revoke previously issued access tokens.
- Revoking a refresh token blocks future access tokens, yet existing access tokens may stay valid until expiry depending on issuer/verifier.
- Offline JWT verification cannot "notice revocation" immediately without introspection, denylists, short TTLs, or key removal.
- User session, device, and client credential revocation must follow the provider's exact API/contract.

Never lump `access_token`, `refresh_token`, and `client_secret` into one generic "password" column; each has distinct authority and TTLs.

## 17. Cloud IAM: Prefer Short-Lived Credentials Over Static Access Keys

When Kubernetes workloads run in the cloud, identity federation / bound service accounts / workload identities typically supply **temporary credentials** rather than storing static cloud access keys in Secrets.

### 17.1. Layers to Understand

- Kubernetes ServiceAccount identity and Pod-issued tokens.
- Cloud identity mapping / role trust policies.
- Temporary session tokens issued by STS/IAM.
- IAM policies and resource scopes.
- SDK refresh logic and credential caches.
- Token expiration and session revocation semantics.

### 17.2. When a Static Access Key Leaks

Depending on cloud provider:

1. Create key B for that principal if policy/quotas permit.
2. Distribute B via a secret manager—never casually via env, logs, or images.
3. Migrate workloads and verify API calls.
4. Disable/delete key A urgently per severity.
5. Check previously issued sessions; some temporary credentials remain valid per session policies.
6. Review CloudTrail or equivalent audits and IAM grants; rotate other reachable credentials if pivot risk exists.
7. Prioritize replacing static keys altogether with workload identity where possible.

**Never assume** deleting a long-term key immediately kills every session or temporary token derived from it. Verify provider-specific semantics.

## 18. TLS/mTLS Certificates: Renewal, Key Rotation, and Revocation

A certificate pairs a public cert with a private key. **Certificate renewal** may issue a new cert for the same key or a new key depending on workflow. If the private key may be exposed, renewing the cert while **reusing the old key** does not achieve containment.

### 18.1. Certificate Lifecycle

- Generate private key and CSR in an appropriately protected environment.
- CA issues certificate with accurate DNS/SAN, KeyUsage, and ExtendedKeyUsage.
- Verify certificate chain and cert/key match.
- Distribute key/cert securely; restrict who can read the private key.
- Reload TLS endpoints before expiration.
- Monitor successful client handshakes; support trust overlap during CA rotation.
- Revoke old certificates when needed (CRL/OCSP/policy) and confirm verifiers enforce revocation checks.
- Clean up old keys, backups, and copies per risk/retention policy.

### 18.2. Do Not Confuse Revocation With Expiration

A CA revoking a certificate does not guarantee every client stops trusting it immediately: many clients cache certs, skip CRL/OCSP checks, or fail open. On key compromise incidents, go beyond revocation:

- Rotate the keypair.
- Take down or isolate the exposed endpoint/identity.
- Update trust policies or mTLS authorization rules.
- Restrict network reachability to the service.
- Alert on presentations of the old certificate identity.
- Verify real client verification behavior.

### 18.3. CA Rotation Requires a Trust Bundle Cycle

When replacing a CA:

1. Distribute a trust bundle accepting the new CA to clients.
2. Verify clients reloaded and trust the new chain.
3. Issue and cut over to new leaf certificates.
4. Once all endpoints migrate, remove the old CA from trust stores on schedule.
5. Verify certificates signed by the old CA are rejected where policy requires.

On CA compromise, you may need to remove the old CA rapidly and manage outages per incident plans rather than keeping a long convenience overlap.

## 19. JWT Signing Keys: Verify Both Signer and Verifier

An issuer service holds a private signing key; verifiers validate JWTs via public keys/JWKS or a shared symmetric secret. Successful rotation requires coordinating both sides.

### 19.1. Safe Pattern Using `kid`

- Signer prepares key B with a unique key ID (e.g., `kid-b`).
- Public key B is published to verifiers/JWKS prior to cutover.
- Verifiers accept B while retaining A to verify existing valid tokens during overlap.
- Signer begins signing new tokens with B.
- Once **all valid tokens signed with A have expired** (plus clock skew/cache budget), retire A from trusted keys.
- Monitor verification failures and token `kid` claims without logging raw JWTs.

```mermaid
sequenceDiagram
    participant S as JWT Signer
    participant J as JWKS / Trust Store
    participant V as Verifier
    S->>J: Publish public key B (kid-b)
    V->>J: Refresh key set A+B
    S->>V: New tokens signed with B
    V-->>S: Verification with B succeeds
    Note over S,V: Wait for A-signed tokens to expire per TTL/cache policy
    J-->>V: Retire public key A
    V->>V: Reject new or lingering A-signed tokens per policy
```

### 19.2. JWT Revocation Nuances

- Offline-verified JWTs normally lack instant per-token revocation without state lookups.
- Removing signing key A rejects **all** tokens signed by A, including legitimate users' tokens.
- If private key A is compromised, do not wait passively for planned expiry; evaluate **urgent removal of trust for A**, short TTLs, introspection/denylists, blast-radius controls, and client notifications.
- Enforce an explicit `alg` allowlist and tightly govern `kid` -> trusted-key mapping; never accept attacker-specified algorithms or key URLs.
- With symmetric `HS256` secrets, verifiers possess the shared secret and can also sign tokens; key access and rotation scope differ from asymmetric signing.

### 19.3. JWKS Caching Adds Propagation Latency

Verifiers cache JWKS responses; if the signer switches to B before verifiers fetch B, requests fail. Therefore **publish B before cutover** and verify cache refresh. During incidents, know cache lifetimes and how to force refresh/purge trust so exposed keys do not linger.

## 20. SSH Credentials, Registry Tokens, and ImagePullSecrets

### 20.1. SSH User Keys and Host Keys

- Rotate **user keys**: add public key B to trust stores/`authorized_keys` cleanly, test login with B, then remove A and close suspect sessions per policy.
- Short-lived SSH certificates: govern CA, principals, expiry, and revocation lists per implementation—do not merely delete a local private key.
- Rotate **host keys**: distribute new trust/fingerprints/certificates to clients before swapping or schedule maintenance; investigate host-key mismatch warnings to prevent MITM.
- If key A leaks, prioritize disabling A and auditing affected hosts/agents/caches.

### 20.2. Registry Credentials

Pull and push require distinct scopes:

| Token | Intended Permissions | Rotation Specifics |
|---|---|---|
| Runtime image pull | Pull only required repositories | Issue B, update pull identity/Secret, test new Pod pull |
| CI image push | Push only target repo/namespace | Separate from runtime; use short-lived workload federation where available |
| Registry admin | Manage users and replication | Keep out of pipelines; gate under break-glass |
| Signing/publisher key | Sign images/attestations | Trust rotation, key custody, provenance verification |

When Kubernetes uses `imagePullSecrets`, updating the Secret does not prove every node can pull new images; test fresh pulls per node pool and check registry auth caches. Deleting an old token **neither deletes images already cached on nodes** nor recalls published releases.

### 20.3. Separate Build Secrets From Runtime Secrets

Credentials used in Docker builds to fetch private dependencies must never be copied into final images. When rotating build credentials, inspect:

- CI secret stores and runner permissions.
- Caches, layers, history, and logs for residual credentials.
- Tokens for remote caches, registries, and artifact repositories.
- Legacy jobs injecting credentials via env or config files.
- Whether protected release branches and untrusted PRs share access.

If an old secret entered an image artifact, **rebuild cleanly and rotate** rather than merely editing YAML tokens.

## 21. TTL, Overlap Windows, and Exposure Duration

For long-lived credentials, measure **from issuance until verifiers actually stop accepting them**. Planned rotations may briefly keep A and B valid together to prevent downtime, though that extends how long A could be abused.

| Milestone | Event | What You Cannot Infer |
|---|---|---|
| Issue B | Issuer creates credential B | That B reached consumers |
| Distribute B | Manager/controller pushes B to delivery channel | That the app reloaded |
| Cutover | Pods/jobs start using B | That every client dropped A |
| Revoke A | Issuer receives disable/revoke command for A | That sessions/caches cleared |
| Revoke effective | Verifier actively rejects A | That prior accessed data was untouched |

For leak incidents, a useful metric is:

\[
T_{\text{exposure}} = T_{\text{revoke-effective}} - T_{\text{first-exposure}}
\]

`T_first-exposure` is often uncertain. Never report "blocked in 5 minutes" as "only exposed for 5 minutes" if the token may have sat in logs for days beforehand.

### 21.1. Time-Boxed Overlap Windows

Planning calculation:

\[
T_{\text{overlap}} \ge T_{\text{distribution}}+T_{\text{rollout}}+T_{\text{validation}}+T_{\text{buffer}}
\]

This is a **planning formula**, not a rigid constant across all applications:

- `T_distribution`: secret manager, CSI, controller, kubelet caches.
- `T_rollout`: Pod/service rollouts, connection draining, and regions.
- `T_validation`: APIs, jobs, backups, and error paths.
- `T_buffer`: margin for slower Pods or retries.

Assign a deadline and owner so A never survives indefinitely. When A is suspected compromised, incident response may shorten overlap drastically or **revoke prior to rollout** using controlled continuity plans.

## 22. Version Metadata and State

Suggested state model:

```text
PLANNED → ISSUED → DISTRIBUTED → ACTIVE → RETIRING → REVOKED → CLEANED
                      ↘ FAILED_VALIDATION
```

This is not a universal schema across secret managers; providers vary between current/previous labels, lease IDs, or numeric versions.

### 22.1. Never Confuse "Current" With "In Use"

A `current=B` pointer in a secret manager tracks only the manager's pointer. It does not prove:

- Pods received B.
- Every app and CronJob reloaded B.
- The DB/API accepted B.
- A was revoked at the issuer.
- Existing sessions for A terminated.

Rotation completion requires combined evidence across **issuer + consumer + verifier**.

### 22.2. Opaque Version IDs Instead of Secret Values

Use identifiers like `secret-version-18`, never logging tokens or token prefixes. For low-entropy passwords, even raw SHA-256 hashes allow offline brute-forcing; never emit weak-password hashes as metric labels. If fingerprinting is required, design a security-reviewed mechanism.

### 22.3. Retention and Backups

- Non-sensitive metadata may be retained for audits.
- Old secret values should be restricted or purged per policy.
- Backups/snapshots may retain older versions until expiry; protect encryption/ACLs and test restores.
- For KMS/data encryption keys, **deleting key material** can render historical data and backups unreadable. Plan key rewrapping/re-encryption before retiring roots of trust.

## 23. Canaries, Rollouts, and Cutover Verification

A proper rollout does more than update config and stop:

1. Issue B with exact permissions and network scope.
2. Test a fresh login with B against the real verifier path.
3. Pick a canary consumer inside the matching permission/network zone.
4. Push B through the secret manager and reload/restart the canary.
5. Check auth successes, error rates, latency, and connection pool behavior.
6. Roll out to remaining regions/Pods/jobs in waves.
7. Reconcile consumer active versions, Deployment revisions, and auth logs.
8. Revoke A by the scheduled deadline.
9. Perform a safe verification check confirming A is rejected.
10. Clean up/retire copies and archive audit evidence.

### 23.1. `/healthz` 200 Does Not Prove DB Credentials Work

An app might return 200 on `/healthz` based solely on process liveness. Verify credentials via dedicated tests exercising **new connections to the issuer**, or a low-privilege canary call. Avoid tying liveness probes strictly to flaky upstreams to prevent cascading restart loops.

### 23.2. Infrequent Jobs and Disaster Recovery

A monthly CronJob may still rely on A long after API Pods switched to B. Inventories must cover batch jobs, backup/restore agents, and DR clusters. Missing them turns revoking A into a delayed outage when the job or failover later triggers.

### 23.3. Authentication Error Budgets

Set thresholds to pause rollouts if `authentication_failure_rate` spikes or ready Pods drop. Never rush through a failing rollout just because a change window is closing. Ensure connection pools and retries implement backoff/jitter so simultaneous re-authentication does not overwhelm the DB.

## 24. Rollback: Conditions and Limits

### 24.1. Routine Rotation Where A Is Uncompromised

During overlap while A remains active and safe, if B fails you can temporarily roll back to A **with approval and auditing**, fix the root cause, and retry. Once A is revoked, restoring A's value into a Secret **will not** make verifiers accept A again.

### 24.2. If A Is Compromised

Never roll back to A merely to restore uptime. Alternatives:

- Issue a clean credential C.
- Fix B's permissions or networking.
- Temporarily degrade non-essential features.
- Invoke prepared, time-boxed, audited break-glass procedures.
- Isolate affected endpoints or tenants.

Restoring an exposed credential reopens the attack vector. Availability-vs.-containment decisions require explicit incident-owner sign-off and documented risk.

### 24.3. Signing, JWT, and KMS Keys Have Special Rollback Constraints

- Compromised JWT signing key A: restoring trust for A allows forged tokens.
- Compromised TLS CA/key: standard trust overlap cannot remain open safely.
- Old KMS keys: deletion causes permanent data loss; rollbacks require pre-approved key custody and backup plans.
- Registry admin token: reusing A restores compromised push access.

## 25. Emergency Runbook for Exposed Secrets

```mermaid
flowchart TD
    ALERT["Leak or credential abuse detected"]
    SCOPE["Identify issuer, permission scope, consumers, version"]
    HIGH{"Signs of active abuse or high privilege?"}
    STOP["Restrict/revoke A or block access paths"]
    ISSUE["Issue clean B from trusted environment"]
    CUT["Migrate consumers and verify B"]
    CHECK["Verify A rejected; check sessions/token caches"]
    EVIDENCE["Preserve logs, investigate leak source"]
    FIX["Fix leak path, rebuild/rotate next, postmortem"]
    ALERT --> SCOPE --> HIGH
    HIGH -->|"Yes"| STOP --> ISSUE
    HIGH -->|"Unclear, coordinate"| ISSUE
    ISSUE --> CUT --> CHECK --> EVIDENCE --> FIX
    STOP -. "Preserve evidence in parallel" .-> EVIDENCE
```

### 25.1. Step 1 — Triage

Record **metadata**, never pasting secret values:

- Secret ID/version, issuer/verifier, owning team/service.
- Scope, environment, network boundary, consumers.
- Exposure source: Git, image layers, CI logs, Pod/node, laptop, third party.
- Exposure timeline and evidence confidence.
- Any suspicious or anomalous requests from that credential?
- Could sibling credentials sharing the same source, runner, or issuer be exposed?

### 25.2. Step 2 — Containment

May include disabling/revoking A, tightening IAM/RBAC/network rules, terminating sessions, halting pipelines, or isolating Pods/runners. **Never delete audit logs** before preserving evidence. Some systems cannot instantly revoke JWTs or access tokens, requiring denylists, introspection, short TTLs, or trust-key removal matched to risk.

### 25.3. Step 3 — Issue and Cutover

Issue B via an approved issuer/secret manager with equal or narrower rights, distribute to exact consumers, verify fresh connections and business functionality. If compromise remains ongoing, issue C or switch issuers as needed.

### 25.4. Step 4 — Verify Whether A Still Works

A revocation API returning "success" confirms **the command was processed**, not that every session vanished. Inspect active DB sessions, cloud sessions, JWKS caches, TLS trust/CRL/OCSP, registry tokens, and SSH sessions per credential class.

### 25.5. Step 5 — Prevent Re-Exposure

If the secret leaked via `set -x`, image layers, `kubectl get secret -o yaml`, or app exception logs, **fix the leak path** before or alongside distributing B. Update scanners, redaction, image builds, and retention. Close the incident with a timeline, blast radius, revocation evidence, and owner.

## 26. Systems Exhibit Different Revocation Latencies

| System | How A Might Keep Working | Evidence Needed |
|---|---|---|
| DB | Existing open connections/sessions stay alive | New login fails with A; session inventory/termination |
| OAuth | Previously issued access tokens retain TTL | Provider token/session revocation semantics |
| Offline JWT | Verifier hasn't refreshed JWKS; no denylist | Trust set, TTL, cache invalidation |
| Cloud IAM | Temporary STS sessions stay alive | Session policies, IAM audits |
| TLS | Clients skip revocation checks or cache certs | CA/CRL/OCSP/client trust configs |
| SSH | Sessions opened before removing authorized key | Server session state; terminate as needed |
| Registry | Images already pulled and cached on nodes | Fresh pull test, registry auth logs |
| K8s Secret | Pods hold old env or un-reloaded files | Pod templates/restarts, CSI/controller state |

Never apply a single revocation assumption across every system.

## 27. Signing Keys, Encryption Keys, and CA Trust Differ From Passwords

### 27.1. KMS Encryption Keys

An encryption key may wrap numerous DEKs and backups. Creating key B and deleting key A while ciphertext still depends on A renders data permanently undecryptable.

A safe workflow requires:

1. Inventory ciphertext, DEKs/wrapping keys, and backups.
2. Provision key B per policy.
3. Rewrap DEKs or re-encrypt per system architecture.
4. Test decryption on controlled samples.
5. Switch write paths to B while retaining read access across required versions.
6. Account for retention, backup, and restore windows.
7. Retire A only when zero dependencies remain and approval is granted.

### 27.2. JWT Signing Keys

Signers must sign with B, and verifiers must hold public key B. For planned rotation, publish B first, switch signer, and keep A until all A-signed tokens expire and caches sync. If **private key A is compromised**, consider dropping trust in A early, forcing reauthentication, or changing validation controls.

### 27.3. CA / TLS Keys

Renewing a certificate does not necessarily change its private key. Key exposure requires a fresh keypair and client revocation/trust updates. A compromised CA may require replacing root/intermediate CAs, distributing new trust bundles, and revoking old trust quickly—an incident far broader than a single API key leak.

## 28. Logging and Metrics to Verify Rotation Without Leaking Secrets

Log:

- `rotation_id` / `change_id`.
- Opaque `secret_ref`, `version_id`, and issuer resource ID.
- Consumer/workload/Pod/region and Deployment revision.
- Issue/activate/revoke timestamps.
- API auth success/failure broken down by version ID where supported.
- Secret sync lag, refresh errors, and time-to-expiry.
- Old-version usage count after cutover.
- Actor performing credential issuance/revocation.

**Never log** raw tokens, passwords, private keys, refresh tokens, full JWTs, HTTP `Authorization` headers, env dumps, or unredacted secret manager responses.

### 28.1. Avoid Secret-Derived Metric Labels

An unsalted hash of a low-entropy password can be brute-forced offline. Use version metadata or opaque IDs revealing nothing about contents.

### 28.2. Recommended Metrics

| Sample Metric | Question Answered |
|---|---|
| `secret_seconds_until_expiry` | How long until the secret expires? |
| `secret_sync_lag_seconds` | How slowly do CSI/controllers/apps receive updates? |
| `secret_refresh_failures_total` | Which consumers fail to refresh? |
| `old_credential_use_total` | Are clients still using A past the deadline? |
| `rotation_duration_seconds` | How long from issuing B to effective revocation? |
| `orphaned_secret_version_count` | Are versions left with no owner or consumer? |
| `auth_failure_ratio` | Did rotation increase auth errors? |

Metric names are suggestions; tailor them to your issuer telemetry and safe collection boundaries.

## 29. Lab A — Two Synthetic Versioned Secrets in Kubernetes

> **Scope:** Dedicated authorized Kubernetes lab. Values below are **non-sensitive demo strings only**. Never put production secrets into YAML, Git, or terminal history.

### 29.1. Objective

Understand why an **updated** Kubernetes Secret does not update container environment variables automatically, and why updating the Pod template reference triggers a rollout.

### 29.2. Two Secrets With Synthetic Data

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-credentials-v1
  namespace: demo-security
type: Opaque
stringData:
  credential: DEMO_PUBLIC_VALUE_V1_NOT_SECRET
---
apiVersion: v1
kind: Secret
metadata:
  name: demo-credentials-v2
  namespace: demo-security
type: Opaque
stringData:
  credential: DEMO_PUBLIC_VALUE_V2_NOT_SECRET
```

Do not apply verbatim to production. The `namespace` must exist, and manifests belong strictly inside lab workflows.

### 29.3. Simulated Deployment Reading Env

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-rotation
  namespace: demo-security
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-rotation
  template:
    metadata:
      labels:
        app: demo-rotation
    spec:
      containers:
        - name: app
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args: ["echo 'Demo started'; sleep 3600"]
          env:
            - name: DEMO_CREDENTIAL
              valueFrom:
                secretKeyRef:
                  name: demo-credentials-v1
                  key: credential
```

`busybox` and shell commands are for lab observation only, not production runtime images. With real secrets, apps **must never print env values**. This lab uses synthetic strings that pose no exposure.

### 29.4. Observation Steps

1. Create v1 and the demo Pod in the lab.
2. Edit `demo-credentials-v1` data without modifying the Pod template.
3. Explain why env inside the running process did not change automatically.
4. Change `secretKeyRef.name` to v2 and perform a controlled rollout.
5. Inspect the new Pod and Deployment revision.
6. Compare **mutating a same-named Secret** vs. **updating references to a new Secret version**.

### 29.5. Answer

Environment variables are snapshotted when the container starts; editing the Secret object does not update a running process's environment. Rolling out creates new containers receiving the updated reference. Real rotation must also migrate the issuer, test B, revoke A, and audit.

## 30. Lab B — Secret Volumes and `subPath`

Using synthetic data `DEMO_PUBLIC...`:

**Option A — Directory Secret mount:**

```yaml
volumeMounts:
  - name: demo
    mountPath: /var/run/demo
    readOnly: true
volumes:
  - name: demo
    secret:
      secretName: demo-credentials-v1
```

**Option B — Single-file mount via `subPath`:**

```yaml
volumeMounts:
  - name: demo
    mountPath: /var/run/app/credential
    subPath: credential
    readOnly: true
volumes:
  - name: demo
    secret:
      secretName: demo-credentials-v1
```

Questions: which file receives updates after the Secret object changes; will an app reading only at startup adopt the new version automatically; and can non-root processes read under current file modes?

**Answer:** Standard Secret volumes update after kubelet sync latency, provided the app reopens/reloads the file. `subPath` does not receive automatic updates. If owner/mode mismatches UID/GID, the app cannot read the file; verify on your actual cluster/provider.

## 31. Lab C — Mapping DB Credential Cutover A -> B

**Synthetic scenario:** API `invoice-api` runs two replicas alongside CronJob `invoice-report`; the DB allows users `invoice_reader_a` and `invoice_reader_b` with identical restricted read grants.

| Phase | A | B | API | CronJob | Evidence |
|---|---|---|---|---|---|
| Initial | Active | Nonexistent | A | A | Current auth as A |
| Issue | Active | Issued | A | A | B has exact permissions |
| Canary | Active | Active | Canary B | A | New logins as B |
| Cutover | Active | Active | All B | B | Zero requests from A |
| Revoke | Revoked | Active | B | B | Logins as A rejected |
| Cleanup | Removed | Active | B | B | Retention and audit |

### Questions

- If the CronJob runs only at month-end, how do you prove it uses B?
- If a DR Pod has not rolled out yet, what must happen before scheduled revocation?
- If A leaks during overlap, can you roll back to A?
- If DB sessions using A persist post-revocation, what policy is needed?
- If B accidentally received write permissions beyond A, should cutover proceed?

**Answers:** Trigger controlled test runs of the job/DR rather than waiting for the calendar. During planned rotation you may delay revocation within an approved window to fix consumers, never indefinitely. On compromise, prioritize containment and never roll back to A. Apply engine-specific session termination. Fix B's excessive permissions before cutover.

## 32. Lab D — JWT Signing Keys and JWKS Caching

A signer serves three verifiers, each caching JWKS with different intervals.

**Case 1 (planned):** Signer wants to adopt key B. Publish public key B, wait for verifiers to refresh, issue canary tokens signed with B, then switch the signer. After A's tokens expire and cache TTLs elapse, retire A.

**Case 2 (compromise):** Private key A leaks. Do not wait out normal overlap; evaluate urgently removing trust in A, token introspection/denylists, short TTLs, and forcing user reauthentication.

**Case 3 (cache mismatch):** Verifier V3 does not yet recognize B. Investigate cache/refresh headers, trust stores, `kid`, and algorithm allowlists; never switch all signing to B before verifiers are ready.

**Core lesson:** Signing key rotation is a trust transition between the issuer and every verifier, not merely swapping a private key on the signer.

## 33. Lab E — Registry Credentials and `imagePullSecrets`

**Context:** CI uses token P to push images; Kubernetes uses token R to pull.

Tasks:

1. Explain why P and R must carry different permissions.
2. Issue separate new tokens per role with minimum scope.
3. Update CI/registry secret stores without putting tokens into source or images.
4. Test pushing an authorized test artifact using new P.
5. Update pull identities or `imagePullSecrets`, and test a **fresh image pull** on target nodes/pools with new R.
6. Revoke old P/R at the registry.
7. Inspect registry auth logs, image caches, and token scopes.
8. Record digest/version, owner, and deadlines.

**Answer:** Nodes with cached images skip pulling from the registry, so running Pods **do not prove new R works**. Test a controlled fresh pull, and never give Pods a registry admin token.

## 34. Lab F — Secret Found in a Docker Image Layer

**Simulated incident:** A scanner finds a token inside a final image pushed to a staging registry and potentially deployed in an earlier release.

Draft the runbook:

1. Identify token issuer, owner, and scope without pasting the token.
2. Locate image digests, registry pull logs, CI build logs, and caches.
3. Revoke the token at the issuer and verify invalidation.
4. Identify dependent consumers and replace with clean B via a secret manager.
5. Fix Dockerfiles/CI so secrets are never copied.
6. Rebuild cleanly from trusted sources and base images.
7. Scan layers/history and verify the new digest.
8. Investigate whether further credentials were exposed via that token.
9. Preserve evidence and execute rollbacks/incident actions where required.

**Wrong answers:** "just run `RUN rm token` in a later layer," "just re-tag," "just update the K8s Secret," "disable the secret scanner."

## 35. Troubleshooting: Issuer, Distribution, or Consumer Error?

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Secret object updated, env stays stale | Env snapshotted at container start | Pod start/revision and rollout |
| Volume updated, app still sends old auth | App skips reload or keeps old FD | Reopen path and version ID telemetry |
| `subPath` never updates | Does not receive automatic updates | Mount configuration |
| CSI lags on updates | Provider interval, cache, or error | Controller status, sync lag |
| Non-root cannot read file | Owner, mode, group, or CSI semantics | UID/GID, mount permissions |
| DB auth fails on canary | B unactivated or wrong scope | DB auth logs, role grants |
| Connection A stays alive | Sessions not terminated on password swap | DB session inventory |
| JWT B rejected by verifier | JWKS cache lacks B, wrong `kid`/alg | Key set and refresh status |
| Revoked A then rollback failed | A already invalidated at issuer | Issue C; never restore plaintext A |
| TLS cert B rejected | CA bundle, SAN, or key mismatch | Handshakes and trust store |
| Cloud key disabled yet API calls continue | Temporary sessions still valid | Provider IAM/session audit |
| Image pull succeeds from cache | Node skipped registry pull | Fresh pull test |
| Secret manager outage | Lease renewal or cache failure | TTLs, retries, provider metrics |
| Unexpected restart storm | Overly broad automatic reloader rollouts | Controller events, PDBs, probes |
| Old KMS key undeletable | Old ciphertext/backups still require it | Key usage / re-encryption inventory |

Diagnostic sequence: **classify credential -> identify issuer/verifier -> check manager/consumer versions -> inspect TTLs/caches/sessions -> test B succeeds and A fails -> record evidence**. Never use a compromised old secret to "debug quickly."

## 36. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Changing a Kubernetes Secret changes the DB password." | K8s distributes values; DB passwords must be rotated/revoked separately. |
| "Base64 encrypts secrets." | Base64 is encoding; encryption at rest and RBAC are required. |
| "Env vars auto-update when a Secret changes." | No; new containers or a different delivery mechanism are needed. |
| "When a Secret volume updates, apps automatically use the new value." | Apps must reload; `subPath` has update caveats. |
| "One click on revoke closes every active session." | Across DBs, cloud, JWT, TLS, and SSH, sessions/caches can persist. |
| "Updating the `current` label means every consumer switched." | Requires consumer and verifier evidence. |
| "Longer overlap is always safer." | Cuts downtime while lengthening how long A can be abused. |
| "You can always roll back to secret A." | Not if A was revoked or compromised. |
| "Short-TTL tokens need no monitoring." | Monitor refreshes, expiries, failures, and scopes. |
| "Renewing a certificate rotates its private key." | Keys may be reused; compromise incidents require key rotation. |
| "Deleting a KMS key is like deleting an API key." | Can permanently lock out ciphertext and backups. |
| "Dropping public signing key A affects no clients." | Valid tokens/signatures from A will suddenly fail. |
| "Overwriting an image tag fixes a token in an older layer." | Old digests and caches can retain the secret. |
| "Healthcheck 200 proves DB credentials work." | Healthchecks may not authenticate to the DB. |
| "Zero usage of A in logs means zero orphan clients." | Logs may lack coverage or scheduled jobs may not have run yet. |

## 37. Rotation Record Template

```text
ROTATION-ID:
Service / environment / owner:
Secret reference (must contain no secret value):
Credential type:
Issuer / verifier:
Old version ID:
New version ID:
Scopes / permissions:
Reason: scheduled / policy change / compromise
Exposure suspected: YES / NO / UNKNOWN
Consumer inventory (Pod, batch, CI, DR, regions):
Delivery: secret manager / Kubernetes / CSI / SDK:
Refresh / reload method:
Overlap allowed? Planned deadline:
Canary auth success:
Rollout / cutover timestamp:
Old-version usage / outstanding sessions:
Revoke action + verifier evidence:
Rollback condition and approver:
Incident containment if leak:
Backup / logs / cache disposition:
Audit reference / postmortem:
Status: PLANNED / ACTIVE / PARTIAL / REVOKED / CLOSED:
```

This form captures metadata only—never tokens, passwords, private keys, or Kubernetes Secret values.

## 38. Pre-, During-, and Post-Rotation Checklists

### Before Issuing B

- [ ] Issuer, verifier, owner, and A's scope are clear.
- [ ] All consumers, regions, CronJobs, and DR clusters are inventoried.
- [ ] Classified as scheduled, event-driven, or compromise.
- [ ] Confirmed whether the backend supports two concurrent credentials or single-password accounts.
- [ ] Propagation/reload strategy defined across env, Secret volumes, CSI, and SDKs.
- [ ] TTL, overlap deadline, cache lifetimes, and session behavior defined.
- [ ] Canary/auth tests, SLOs, audits, and rollback rules ready.
- [ ] Secret manager, IAM, and RBAC follow least privilege.

### During Issuance and Cutover

- [ ] B generated by a trusted issuer or CSPRNG.
- [ ] B never logged or written to Git, images, tickets, or metrics.
- [ ] B holds permissions no broader than necessary.
- [ ] Canary authenticates cleanly against the real verifier.
- [ ] Pods, jobs, and DR migrated; edge code paths tested.
- [ ] Rollout avoids restart or reconnection storms.
- [ ] Consumer version adoption evidence captured.
- [ ] On compromise, containment takes priority over overlap.

### During Revocation and Cleanup

- [ ] A revoked at the issuer, not merely deleted from local copies.
- [ ] Verification test confirms A is rejected on the target auth path.
- [ ] Existing sessions, tokens, JWKS, CRL, and OCSP evaluated.
- [ ] No legitimate orphaned consumer remains on A.
- [ ] Old secrets and copies cleaned per retention/backup policies.
- [ ] CI, image layers, caches, and logs inspected if exposure occurred.
- [ ] Audit records version, timestamp, owner, and tests without values.
- [ ] Alerts, rotation schedule, and incident follow-ups updated.

## 39. Self-Check Questions With Answers

**1.** Does editing a Kubernetes Secret referenced via env automatically update running Pods' environment variables?  
**Answer:** No. New containers or another delivery mechanism are required.

**2.** Does a refreshed Secret volume prove the app uses B?  
**Answer:** No. Apps can hold open file descriptors or read only at startup; `subPath` also skips auto-updates.

**3.** Does deleting a Kubernetes Secret revoke an API key at a SaaS provider?  
**Answer:** No; revocation must occur at the issuer.

**4.** Why do planned rotations favor an A/B overlap?  
**Answer:** Enables gradual canaries and rollouts without downtime where supported, provided a revocation deadline is enforced.

**5.** If A leaked into CI logs, is rolling back to A after B fails safe?  
**Answer:** No; prioritize containment and issue a clean C.

**6.** Does changing a DB password always terminate existing DB connections?  
**Answer:** Depends on engine/session policy; verify session behavior explicitly.

**7.** Does revoking an OAuth refresh token instantly invalidate access tokens?  
**Answer:** Not always; access tokens carry independent TTLs and validation paths.

**8.** During planned JWT key rotation, when should public key B be published?  
**Answer:** Before the signer starts signing with B and early enough for verifiers to fetch B.

**9.** Does renewing a certificate while reusing the old private key remediate key compromise?  
**Answer:** No; a new keypair and revocation/trust transition are needed.

**10.** What happens if an old KMS key is deleted immediately?  
**Answer:** Ciphertext and backups still wrapped by A become undecryptable.

**11.** After updating `imagePullSecrets` to B, does a running Pod using cached images prove B can pull?  
**Answer:** No; run a controlled fresh pull test.

**12.** Is `current_version=B` in a secret manager enough to mark rotation complete?  
**Answer:** No. You need B auth success, A rejection at the verifier, and full consumer coverage.

## 40. References for Implementation Verification

Because secret managers, Kubernetes distributions, and issuers vary by version, always verify against official documentation for your stack:

- Kubernetes Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes ServiceAccounts and projected tokens: https://kubernetes.io/docs/concepts/security/service-accounts/
- Encryption at rest for Kubernetes: https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/
- Secrets Store CSI Driver: https://secrets-store-csi-driver.sigs.k8s.io/
- Vault leases/dynamic secrets: https://developer.hashicorp.com/vault/docs/concepts/lease
- JWT RFC 7519: https://www.rfc-editor.org/rfc/rfc7519
- JSON Web Key RFC 7517: https://www.rfc-editor.org/rfc/rfc7517
- OAuth token revocation RFC 7009: https://www.rfc-editor.org/rfc/rfc7009
- Docker Build secrets: https://docs.docker.com/build/building/secrets/

These links provide technical reference for implementation, not configuration proof for any specific cluster or vendor. All credentials, endpoints, and values in lab exercises are synthetic placeholders.

## 41. Summary: Done Only When the Old Credential Is Rejected

Rotating, revoking, and replacing secrets is a **multi-system workflow**: issuers create credentials, secret managers track versions, Kubernetes/CSI/SDKs deliver them, applications reload them, verifiers accept or reject them, and audits prove the result.

Seven principles to remember:

1. **Inventory first:** know every secret, owner, consumer, and granted privilege.
2. **Separate planned rotation from compromise:** planned overlap differs from urgent leak containment.
3. **Expand -> Switch -> Verify -> Revoke:** close a rotation only after B works cleanly and A is rejected.
4. **Know delivery differences:** env, volumes, `subPath`, CSI, SDKs, and app reload each behave differently.
5. **Tailor by credential type:** databases, APIs, cloud IAM, JWTs, TLS, SSH, registries, and KMS follow distinct revocation/expiry rules.
6. **Avoid new leaks mid-rotation:** protect CI, logs, image layers, backups, token values, and secret-read rights.
7. **Keep verifier-backed evidence:** version IDs, auth outcomes, sessions, expiries, owners, and audit timelines.

**Core message:** Rotation is not swapping a string in a Kubernetes Secret. DevSecOps teams must know **who still uses the old version, when the new version is truly active, and what evidence proves the old version is rejected**. Combining lifecycle governance with least privilege, workload identity, image/registry security, and runtime monitoring shrinks the window attackers can exploit exposed secrets while maintaining controlled service availability.

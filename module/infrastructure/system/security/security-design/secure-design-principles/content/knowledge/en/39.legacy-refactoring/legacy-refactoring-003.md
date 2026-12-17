# Refactoring Shared Credentials

In a long-lived system, multiple services, cron jobs, servers, and even operations staff may all use the same database account `app_admin`, a single API key, or a shared password to connect to partner systems. This approach is easy to set up initially, but if one process is compromised, **every component sharing that secret falls within the blast radius**. The organization also cannot tell who actually triggered an action, cannot revoke one consumer's access without breaking other consumers, and is often reluctant to rotate keys for fear of causing an outage.

**Refactoring shared credentials** is the process of replacing a model where multiple principals share a single credential with **distinct identities and appropriate privileges for each workload or subject**, alongside a credential lifecycle mechanism that supports rotation, revocation, monitoring, and verification. This is not merely renaming environment variables or copying one secret into multiple secrets with the same value. Security value comes from **separating verifiable identities, separating enforced privileges, and shrinking the blast radius if a credential is exposed**.

This lesson belongs to the **Legacy refactoring** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. The transition must apply **least privilege**, **secure defaults**, **defense in depth**, **fail-secure error handling**, clear **trust boundaries**, and **attack surface reduction**, while respecting real-world legacy constraints: inability to tolerate long downtime, long-lived connections, missing owners, distributed configurations, and third-party dependencies that are hard to change.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish shared credentials, shared accounts, workload identities, secrets, tokens, service principals, and effective privileges of an account.
2. Inventory all subjects using a shared credential and trace the secret's path from build/deploy to runtime, logs, backups, and operational tools.
3. Analyze risks of secret exposure, overprivilege, lack of accountability, difficult revocation, and hidden dependencies in legacy systems.
4. Design a replacement model with dedicated identities, minimal policies, short-lived credentials, or federation mechanisms where feasible.
5. Plan an incremental migration: creating new identities, verifying privileges, cutting over consumers, monitoring, revoking legacy accounts, and handling safe rollbacks.
6. Prove through negative tests, audits, and incident drills that each consumer can only perform its explicitly granted functions.
7. Recognize when a legacy service cannot support separate identities and choose a protected broker or adapter as a time-bounded temporary isolation measure.

## 2. What Is a Shared Credential and How Does It Differ from a Shared Secret?

A **credential** is information or proof used to authenticate a subject: password, API key, access token, client certificate, or a combination of factors. A **secret** is confidential data that must be kept private; many credentials contain secrets, though some identity mechanisms rely on hardware-backed keys or platform-issued credentials that do not require the application to store long-lived passwords.

A **shared credential** in this lesson is a credential used simultaneously by **multiple independent subjects** so that the target system recognizes them as one identity or one shared privilege group. Distinguish these cases:

| Case | Example | Primary Risk |
| --- | --- | --- |
| Multiple services use one DB user | API, worker, and cron all log in as `legacy_app` | One compromised service can exercise the privileges of all three |
| Multiple staff use a shared admin account | `root-support` | No individual accountability; hard to revoke when staff leave |
| Multiple tenants share one API key | All tenants call a partner gateway with one key | Hard to isolate tenants; one key leak impacts every tenant |
| CI and runtime share the same secret | Build pipeline and production app use the same token | A CI dependency script can obtain production privileges |
| Multiple processes hold copies of the same secret | Each container has `SHARED_PASSWORD` | Copying to multiple places does not create independent identities |
| Different secrets mapped to the same broad role | Worker A/B have distinct keys, both are global admin | Partial audit separation, yet blast radius remains excessive |

An application may use **the same IdP or the same credential manager** without sharing credentials: each service receives its own identity, audience, scope, and permissions. Conversely, placing different strings into two config variables that still authenticate as the same superuser has not achieved the goal.

### 2.1. Why Were Shared Credentials Once Common?

In legacy systems, this pattern often emerged to simplify connection setup, because drivers only supported username/password, no workload identity platform existed, batch tasks were copied from the main app, or teams avoided downtime during changes. Reviewers should understand the technical causes to choose a realistic migration path, **not** automatically assume sharing happened due to developer carelessness.

## 3. Security and Operational Consequences

### 3.1. Expanded Blast Radius on Compromise

If a service that only generates thumbnails holds a DB credential able to read all financial records, exploiting an image parser can expose data far outside its purpose. Shared credentials turn **the strongest application privilege** into the default privilege of every consumer.

### 3.2. Lack of Accurate Accountability

Database logs record `actor=legacy_app` when the API, cron, and worker share that account. Supplementary logs might attach `service_name`, but a self-declared field from application code does not replace an identity verified by the target system. If a consumer is compromised, the attacker can spoof the application label.

### 3.3. Revocation and Key Rotation Become High-Risk Operations

When trying to block a compromised worker, disabling the shared user cuts off the legitimate API too. Operations teams tend to delay revocation, keep secrets long-lived, or maintain compatibility backdoors. This is **security risk caused by architectural debt**.

### 3.4. Secret Sprawl Across Environments

Secrets can appear in environment variables, config files, images, job schedulers, CI runners, support tools, backups, dumps, and deployment docs. Even after changing the DB credential, old copies may still be usable if the account has not been disabled.

### 3.5. Crossing Separation-of-Duties Boundaries

An account used simultaneously to read data, alter schemas, run migrations, and perform backups prevents separation of duties. An API-layer vulnerability can be leveraged to alter schemas or drop tables even though the API has no need to perform those actions.

## 4. Preflight Before Refactoring: Do Not Change Passwords Blindly

Rotating a shared credential immediately without knowing every consumer can break infrequent weekly/monthly jobs, a recovery tool, or an integration used only during incidents. Before changing anything, build an **evidence-backed inventory**.

### 4.1. Identifying Where the Credential Is Used

| Item | Questions to Answer | Evidence |
| --- | --- | --- |
| Principal at target system | Which user/role/key does the credential map to? | Identity list and effective permissions |
| Consumers | Which services, jobs, hosts, tools, or groups use it? | Connection metadata, deployment configs, owner verification |
| Environments | Do production/staging/dev share it? | Secret reference inventory and environments |
| Storage locations | Secret manager, files, env, CI variables, personal laptops? | Location metadata, never output plaintext |
| Current permissions | Specific SELECT/INSERT/UPDATE/DELETE/admin/list/export? | Policies/IAM/DB grants and verification tests |
| Actual activity | Frequency, target tables/APIs, run times, exceptions? | Target system audits, job schedules, metrics |
| Hidden dependencies | Backup agents, migrations, monitoring, recovery? | Checks with operations and infrequent jobs |
| Upgradability | Do drivers support re-auth, certs, tokens, secret reload? | Test results in a controlled environment |

**Do not** print credentials to screen, commit them into documentation, or send them to monitoring systems during inventory. Collect **reference identifiers, privilege scopes, and usage evidence**, not secret values.

### 4.2. Be Careful with Log Information

A shared credential may only reveal a username at the server, which is insufficient to identify the consumer. You can correlate source addresses, workload metadata, job schedules, and source-side audits, but do not treat IP addresses or client-declared `application_name` as a security identity. If an exact source cannot be traced, record `UNKNOWN_OWNER` as a **cutover blocker** rather than assuming the credential is unused.

### 4.3. Minimal Inventory Table

```text
Legacy identity: legacy_orders_rw
Target resource: orders database
Current privileges: SELECT/INSERT/UPDATE/DELETE across multiple schemas
Consumers:
  - order-api (continuous, owner Backend)
  - invoice-worker (queue-driven, owner Billing)
  - nightly-report (nightly, owner Data)
  - migration-runner (per release, owner Platform)
  - unknown legacy cron (unverified, status BLOCKED)
Secret references: vault path ref, env key name (contains no values)
Cutover prerequisite: identify cron owner and true permissions per consumer
```

An inventory is only complete once each consumer has an owner, purpose, access requirement, environment, re-issuance method, and post-cutover verification plan.

## 5. Threat Model and Trust Boundaries of Shared Credentials

Diagram the paths through which the credential travels and the resources it can unlock:

```mermaid
flowchart LR
    CI[CI / deploy pipeline] --> CFG[Secrets / config distribution]
    CFG --> API[Order API]
    CFG --> WRK[Invoice worker]
    CFG --> JOB[Nightly job]
    CFG --> MIG[Migration runner]
    API --> DB[(DB: shared principal)]
    WRK --> DB
    JOB --> DB
    MIG --> DB
    DB --> AUD[(DB audit)]
    O[Operators / scripts] --> CFG
```

The legacy diagram shows multiple paths that can expose the same secret; the DB sees one principal despite different callers. Based on the diagram, evaluate:

1. **Human → tool boundary:** can staff view/copy the secret, or only trigger authorized actions?
2. **CI → production:** can build scripts read production secrets?
3. **Control plane → runtime:** who can modify secret references, policies, or service identities?
4. **Service → database/cloud:** does the DB/API know exactly which service is calling?
5. **Tenant → service:** does the shared credential bypass tenant policies at the data layer?
6. **Backup/restore:** can old secrets or sessions return from backup images/configs?

A useful threat model must include at least: a worker suffering arbitrary code execution, a compromised CI account, a former employee retaining a secret, a token appearing in logs, and a staging environment accidentally holding production permissions.

## 6. Establishing Security Invariants for the Target State

Before choosing a vault or IAM product, define what **must always hold** after refactoring:

```text
INV-01. Each production workload has its own verifiable identity.
INV-02. No business workload uses a DB admin credential.
INV-03. APIs, workers, and report jobs only hold permissions matching their tasks.
INV-04. No service can use another service's identity
        without valid, verified delegation.
INV-05. Revoking one worker's identity does not automatically break other APIs.
INV-06. No secret is shared between CI builds and production runtime.
INV-07. Sensitive operations have audits identifying the actual principal,
        timestamp, resource, and outcome.
INV-08. When credentials are missing or authorization fails, the system
        does not fall back to the legacy superuser.
INV-09. No old secret remains valid after cutover completes.
```

Invariants must be tailored to the target system contract. For instance, in an older app the DB might only support basic roles; in that case an intermediate broker may be needed to enforce per-job permissions. Do not mark an invariant complete merely by adding a `service_name` field to the connection string.

### 6.1. Clarity on Limitations

Using a separate DB principal per service reduces privileges and improves auditing, yet **does not automatically authorize individual end users**. If the same `orders_api` identity can view all tenants, the API must still check `actor + action + resource + tenant` at access time; in high-risk cases, add DB/row-level policies or a broker.

## 7. Target State Design: Separate Identities and Least Privilege

An illustrative target diagram:

```mermaid
flowchart LR
    A[Order API: order-api identity] --> PA[API policy / authz]
    PA --> DB[(Orders DB)]
    B[Invoice worker: invoice-worker identity] --> PB[Per-job policy]
    PB --> DB
    C[Reporting job: report-reader identity] --> DB
    D[Migration runner: temporary migration identity] --> DB
    IDP[Workload identity / IAM] --> A
    IDP --> B
    IDP --> C
    IDP --> D
    DB --> AUD[(Per-principal audit)]
```

Each path has different effective privileges:

| Proposed Principal | Purpose | Example Permissions | Must Be Denied |
| --- | --- | --- | --- |
| `orders_api` | Create and update orders | Read/write order tables in required schemas | Alter DB roles, modify schemas, delete backups |
| `invoice_worker` | Generate invoices | Read specific orders to process, write invoice status | Read unrelated records, edit ACLs, create DB users |
| `report_reader` | Export approved reports | Read scoped views/procedures | `UPDATE`/`DELETE` transactional data |
| `migration_operator` | Upgrade schemas per approved release | Time-bounded DDL on target DB/schema | Never retain admin privileges for daily app runtime |
| `backup_operator` | Backup/restore per procedure | Task-specific granted permissions | Arbitrary browsing of data outside tasks |

A permission model is only meaningful if enforced at the target system. "Read-only" does not automatically restrict data if the account can read entire sensitive tables; use scoped views/procedures, tenant conditions, RLS where appropriate, or a verified broker.

### 7.1. Prefer Identities Without Long-Lived Secrets

When the platform and target service support it, use **workload identity federation**, short-lived temporary credentials, or authentication based on the execution environment identity instead of a shared multi-year password. For example, a service receives a platform identity and uses an authenticated exchange to obtain a short-lived token for the exact target audience/resource.

Benefits include fewer secrets stored on disk, shorter exposure windows for leaked credentials, and easier per-workload policy separation. However, this only holds when the source identity is trustworthy, federation permissions are properly scoped, tokens are bound, and the receiver validates `issuer`, `audience`, subject, and expiration. Short-lived tokens can still be abused within their validity window.

### 7.2. When Username/Password Must Still Be Used

Some older DBs or partners only support passwords/API keys. Even then, significant improvements are possible:

- One user/key or distinct scope per consumer if the target system supports it.
- Secrets stored in a centralized manager accessed via workload identity.
- Never put secrets in images, repositories, command-line arguments, or logs.
- Schedule rotation and recovery procedures for each consumer.
- Separate production, staging, and dev environments; never reuse passwords across zones.
- Where target systems lack multi-key support, consider a server-side adapter/broker rather than copying a broad credential across consumers.

## 8. Security Separation Between Humans and Services

Accounts shared among staff are a different problem from accounts shared among microservices. Humans need individual identities, appropriate authentication, role/context-based permissions, and audits traceable to the person acting. Service accounts should not be used for routine interactive logins.

| Subject | Preferred Design | Notes |
| --- | --- | --- |
| Operations staff | Individual accounts via SSO/MFA, appropriate roles | Do not share an `admin` password |
| Automation | Dedicated workload identity, short-lived per-job grants | Do not use an employee's personal token |
| Migration | Elevated privileges with approval, time bounds, and defined purpose | Separate from runtime API privileges |
| Emergency support | Break-glass under audited, monitored, post-reviewed process | Never treat as a shared daily credential |
| Partners | Per-app/tenant/scope credentials where supported | Limit quotas, audience, origin, and expiration |

**Break-glass** is an exception designed for extraordinary incidents. It requires strong authentication/controls, protected storage, appropriate scope, usage monitoring, alerts, and drills. Never hard-code emergency credentials into applications as a "fallback" when authorization fails.

## 9. Restricting Permissions at the Database and Target Resources

Splitting credentials without changing policies is **splitting identity only, not completing least privilege**. Some DBs scope roles by schema, object, or statement; cloud APIs use IAM by action/resource; third parties offer API key scopes. Build a **consumer × action × resource × condition** matrix, then enforce it at the receiver:

| Consumer | Granted Operations | Valid Scope | Verification |
| --- | --- | --- | --- |
| Order API | `SELECT/INSERT/UPDATE` orders | Order tables/views; tenant verified at API | Reading HR tables or altering schema must be denied |
| Invoice worker | Read orders, create invoices | Granted job only; only needed tables/regions | Out-of-tenant job rejected at broker or DB |
| Report reader | `SELECT` reporting views | Approved fields and scope | `UPDATE/DELETE` and raw tables rejected |
| Migration runner | DDL on target schema/release | Approved window and change process | Expired token loses DDL rights |
| Support | Actions per assigned case | Not the entire DB | Record actor, reason, TTL, and audit |

### 9.1. SQL Illustration of Role Separation

The following example illustrates **intent** in a DBMS supporting roles and `GRANT`; exact syntax and default privileges vary by version and configuration:

```sql
-- Conceptual example; do not run verbatim in production.
CREATE ROLE report_reader LOGIN;
GRANT CONNECT ON DATABASE orders TO report_reader;
GRANT USAGE ON SCHEMA reporting TO report_reader;
GRANT SELECT ON reporting.approved_order_summary TO report_reader;

-- Do not grant DDL, write privileges, or admin inheritance.
-- Review default privileges, role inheritance, and PUBLIC grants.
```

Do not inspect only the new `GRANT` statements. Verify **effective privileges** arising from role inheritance, membership, default/`PUBLIC` privileges, owner privileges, security-definer procedures, view permissions, and roles eligible for `SET ROLE`/assumption. A role named `readonly` can still read all sensitive data if `SELECT` is overly broad.

### 9.2. Tenant Isolation Does Not Emerge Automatically from Changing DB Users

If each service gets its own identity yet the main service can still read all tenants, an API IDOR/BOLA flaw can still leak cross-tenant data. Check actor, tenant, action, and resource at enforcement points; where risk warrants, add row-level security or access via scoped procedures/views. With connection pools, ensure tenant context never leaks between requests.

### 9.3. Checking Infrequent Connections

Backups, migrations, and inventory tasks may need different privileges than normal requests. Never grant elevated rights to every app instance just because an infrequent script needs them. Separate the principal and enforce short-lived grants with approval, auditing, and revocability.

## 10. When the Target System Only Supports One Credential: Brokers and Adapters

A legacy ERP or partner system may issue only **one API key** for the entire organization. In that case, you cannot create isolation on the target system simply by issuing multiple "internal tokens" to consumers. One option is building a privileged **credential broker / adapter** that holds the root key and exposes narrow business APIs to consumers.

```mermaid
flowchart LR
    A[Service A: identity A] --> G[Gateway / broker with authz]
    B[Service B: identity B] --> G
    C[Job C: identity C] --> G
    G --> Q[Quota, action, tenant, validation, audit]
    Q --> L[Single legacy adapter holding root credential]
    L --> P[Legacy external API]
    Q --> AUD[(Dedicated audit)]
```

The broker must:

1. Authenticate caller/workload origin; never trust a `service_name` self-declared in the payload.
2. Bind verified action, tenant, resource, and purpose to caller permissions.
3. Expose only specific business operations; avoid unrestricted `path + method + body` proxying.
4. Validate objects, parameters, outputs, quotas, rate limits, and fan-out caps.
5. Keep the secret inside a dedicated workload; never send the raw credential to clients/services.
6. Protect egress, network access, logs/audits, and outbound authentication to the legacy service.
7. Provide a mechanism to revoke one consumer even while the underlying key remains shared.
8. Maintain a long-term plan to replace the protocol or integration to eliminate the remaining shared point.

**Limitation:** the broker is a high-privilege component, becoming a critical target and potential single point of failure. If compromised, the root key can still be abused. Thus this pattern **reduces credential distribution**, which is not equivalent to full partner-side isolation. Strict hardening, independent auditing, network policies, resource limits, and lifecycle governance are required.

### 10.1. Preventing Confused Deputy

Do not let service A, authorized only to read tenant A's documents, pass `documentId=B` to the broker and trick the privileged broker into fetching data B. The broker must verify permissions on the actual resource, derive the tenant from an authoritative context, and bind the request to the granted operation. Naming an endpoint `secureProxy` does not prove controls exist.

## 11. Incremental Refactoring Roadmap Instead of Big-Bang

A safe transition must shrink the window during which old credentials remain valid while avoiding breaking consumers not yet migrated. It can be broken into gated phases:

```mermaid
flowchart TD
    I[Inventory consumers, permissions, secret paths] --> M[Threat model and invariants]
    M --> N[Create dedicated principals, minimal grants]
    N --> T[Run negative permission tests in controlled env]
    T --> D[Provision secret ref / workload federation]
    D --> C[Canary one consumer with clear owner]
    C --> O{Auth, function, audit, and permissions pass?}
    O -->|No| R[Halt expansion, investigate, controlled rollback]
    O -->|Yes| E[Migrate remaining consumers and verify]
    E --> U[Check if legacy identity still has traffic]
    U --> V{All dependencies gone and rare paths handled?}
    V -->|No| E
    V -->|Yes| X[Disable/revoke legacy credential]
    X --> Z[Verify system still works and old rights are denied]
```

### Phase 0 — Set Preconditions and Rollback Boundaries

Agree on non-negotiable requirements: do not weaken access controls, do not temporarily grant superuser to the app, do not send secrets through logs. Define change windows, authorized approvers, verification dashboards, stop conditions, and migration-failure runbooks.

### Phase 1 — Inventory and Baseline Measurement

Record current connections, call sources, job frequencies, auth failures, effective permissions, data flows, and long-lived sessions. Save baselines per principal/consumer for before-and-after comparison, without logging credential values.

### Phase 2 — Create Policies and New Identities Before Shifting Traffic

Create dedicated principals, grant minimal privileges, and test connectivity. Verify both that **valid paths work** and **unauthorized paths fail**. Do not deploy an under-permissioned new credential and "fix" errors by granting admin.

### Phase 3 — Canary Consumer

Migrate one workload with a clear owner and bounded traffic. Verify the identity at the **target system**, not just an app config variable. Ensure there is no silent fallback to the old shared credential.

### Phase 4 — Migrate Dependency Groups Incrementally

Migrate APIs, workers, batch jobs, pipelines, and support tools according to plan. For rare jobs, require a controlled test execution or owner-verified evidence. Monitor each new consumer to confirm it logs in with the right principal, holds right permissions, and does not increase business errors.

### Phase 5 — Revoke and Eliminate the Shared Credential

Once you have proved no legitimate consumer still uses the old credential, **disable the principal or revoke the credential at the target system**. Clean up old secret copies/references, pipelines, and configs. Re-run negative tests to prove the old credential cannot authenticate while new consumers continue operating.

### Phase 6 — Sustain and Monitor

Establish rotation, expiration, ownership, and alerts for failed logins or anomalous privileges; update recovery runbooks and new-service onboarding so the system does not drift back to shared credentials after a few months.

## 12. Rotation Strategies Without Unintended Outages

**Rotation** replaces the value of a credential that may remain authorized; **revocation** eliminates usability. Both must be applied at the authenticating target system, not just by editing client config files.

### 12.1. When the System Supports Multiple Keys for One Principal

A feasible strategy:

```text
1. Verify owner, scope, TTL, and rollback policy.
2. Create new key (without deleting old key) with no broader privileges.
3. Store new key in secret manager; grant read access only to target consumer.
4. Deploy/reload consumer, verify connections and operations using new key.
5. Monitor where the old key is still used, including slow/infrequent jobs.
6. Once exit criteria are met, revoke old key at target system.
7. Verify attempts with old key are denied; new key still works.
8. Remove old references and inspect audits.
```

**Two different keys mapped to one principal** can reduce rotation downtime, yet do not create independent identities across services. Therefore, this is a supporting technique, not a substitute for separating principals/roles.

### 12.2. When the System Only Supports One Password

Updating the password can break new connections from unmigrated consumers. Planning must account for connection pools, session lifetimes, driver reconnect behavior, job schedulers, and credential reload triggers. You may need to migrate across multiple new users if the DB supports it, or use a broker/temporary compatibility boundary before revoking the old account.

Do not promise "zero downtime" if the target cannot simultaneously accept old and new keys and there is no way to shift connections by group. Schedule an appropriate window and communicate expected disruption.

### 12.3. Watch Out for Still-Valid Tokens and Long-Lived Sessions

Changing a source secret does not always terminate active sessions, access tokens, open connections, or pre-signed URLs. Identify target-side revocation mechanisms: closing sessions, invalidating tokens, rotating signing keys, epoch/deny lists, TTLs, or terminating affected processes. Measure revocation state **at the point of use**, rather than inferring it from a secret manager dashboard.

## 13. Secure Secret Management During Transition

A key rule: **never send credential values through refactoring docs, chats, tickets, commits, PRs, logs, or pipeline outputs**. Processes should pass **secret references** (paths/identifiers) and access grants rather than passing plaintext through human hands.

### 13.1. Secret Metadata Template

```yaml
# Illustrative data; contains no real credentials.
service: invoice-worker
environment: production
credential_reference: secrets/prod/invoice-worker/db
principal: invoice_worker
target: orders-db
allowed_operations:
  - read_order_for_invoice
  - write_invoice_status
rotation_owner: platform-secrets
review_due: policy_defined
```

Metadata supports reviewing permissions, owners, and lifecycles; `credential_reference` itself can reveal internal structure, so it still requires appropriate read permissions.

### 13.2. Separation of Duties in Secret Provisioning

Application authors may propose scopes, without necessarily having permission to read production secrets. Deployment pipelines can bind workload identities to secret references without printing plaintext in logs. Policy changes require risk-appropriate auditing and approval; runtime applications typically only need to **read their own secret**, not create, delete, or list all secrets.

### 13.3. Avoiding Debug Leak Paths

Secrets can leak through:

- Printing environment variables on startup failure, running `set`, `env`, or dumping config.
- Writing full connection strings containing passwords into exceptions/traces.
- Capturing heap/core dumps, memory debug output, or build-machine log files.
- Passing secrets via command-line arguments visible in process metadata.
- Packaging secrets into Docker images, artifacts, or uncontrolled backups.

Refactoring must be paired with redaction tests, collector configuration, and log access controls. Deleting a single log line without revoking an already-exposed credential does not resolve the lingering risk.

## 14. Connection Pools, Caches, and Hard-to-See Authenticated Sessions

A legacy app may use a connection pool keeping multiple DB sessions open under the shared user. After switching config to the new principal, old connections remain active until the pool closes them or the server terminates them. Checking only that the app dashboard shows updated environment variables can falsely indicate cutover is complete.

Verify:

1. Does the driver support live credential reload?
2. Under what rules does the pool create new sessions and reuse existing ones?
3. How long can long transactions or streaming queries hold old sessions open?
4. When the secret is revoked, are existing sessions still permitted under DB policy?
5. Is a rolling restart, connection drain, or forced close within an approved window required?
6. If the DB uses session-level tenant context, are safeguards preventing context leaks across requests?

### 14.1. Do Not Verify Based on Variable Names

For example, a service has `DB_USER=invoice_worker` after deploy, yet DB audits still log `legacy_app` because the connection pool has not reopened connections. **Cutover evidence must come from the target system**: actual principal on new sessions, effective permissions, and target access, then compared against app-side configuration.

### 14.2. Rolling Migration Across Multi-Replica Systems

Canarying one pod does not mean all replicas have switched credentials. During rollout, record workload instance, image version, secret reference, connecting principal, traffic percentage, and health status. Do not disable the old user until legitimate replicas have switched or drained, except in security emergencies requiring immediate cutoff while accepting disruption.

## 15. Handling CI/CD, Migration Runners, and Operational Tools

Shared credentials frequently persist in pipelines because deploy runners "need access to everything." This is a high-consequence boundary: a malicious dependency install script or compromised repo account can read production tokens.

The new design should:

- Separate **build/test** jobs having no production credentials from **release/deploy** jobs using dedicated identities.
- Use short-lived credentials and audience/environment binding where the platform supports it.
- Ensure untrusted branches or PRs cannot automatically trigger jobs carrying production secrets.
- Separate DDL-capable migration runners from runtime APIs; require approvals for schema changes.
- For support/recovery tools, use personal/JIT identities and audits rather than putting DB admin passwords in runbooks.
- Bind the built/tested artifact to the deployed artifact to avoid fetching new unverified dependencies outside the test flow.

### 15.1. Testing Build Abuse Paths

In a test environment, a build script representing an untrusted dependency must **fail to read production deploy tokens**, lack secret export permissions, and be blocked from modifying production infrastructure configs. Check runner host permissions, environment variables, secret mounts, and metadata APIs. If the pipeline merely renames stages while the same process/runner retains broad tokens, the boundary may not be real.

## 16. Fallbacks and Credential Errors: Maintaining Secure Defaults

One of the most dangerous anti-patterns is:

```text
connectWithNewIdentity()
if failed:
    connectWithLegacySuperuser()  # wrong: errors create a privilege escalation path
```

Depending on the task, fallbacks may be needed, **never by silently expanding privileges**. Error design should classify scenarios:

| Situation | What Not to Do | Recommended Protective Behavior |
| --- | --- | --- |
| New identity lacks required `SELECT` | Grant admin for speed | Fix narrow policy with review and testing |
| Secret manager timeout | Read shared password from hard-coded file | Defer sensitive requests/jobs, bounded retry per policy |
| Expired token | Skip auth or borrow another service's token | Refresh via valid channel, deny if unverifiable |
| DB rejects new role | Execute command as `legacy_app` to avoid errors | Stop canary expansion, investigate permissions/schema |
| One consumer still uses old secret | Extend old rights indefinitely without tracking | Identify owner, manage time-boxed exception, measure and migrate |
| Rotation breaks a connection | Disable audit/logging to reduce load | Bounded retry/reconnect, preserve evidence |
| Broker cannot authenticate caller | Trust service name in body | Refuse privileged operation |
| IAM infrastructure unavailable | Grant broad temporary privileges | Use degraded-mode runbook or approved break-glass |

**Fail secure** does not mean halting the entire application: public data may keep rendering if no new credential is needed, while sensitive export jobs stay `pending`. Sensitive paths must never convert `UNKNOWN` into `ALLOW` or fall back to a shared superuser by habit.

## 17. Safe Rollback Does Not Mean Reverting to Overbroad Privileges

Legacy refactoring may require rollback, yet "reverting all services to the shared password" typically restores the original vulnerability. Prepare options by risk level:

1. **Roll back code while keeping the new principal:** when new code has an identity-unrelated bug, the older version can run with narrow privileges if compatible.
2. **Switch the consumer to read-only/paused:** when write permissions are missing, degrade temporarily instead of granting admin.
3. **Repair the new configuration properly:** fix policies/secret references with review and monitoring, without copying the shared secret.
4. **Temporarily retain the legacy credential conditionally:** only when immediate cutover causes severe harm, with owner, deadline, source restrictions, audit, alerts, and retirement plan.
5. **Responding to key compromise:** never restore a suspected compromised key just to preserve rollback; prioritize revocation/isolation, investigation, and graceful degradation.

Each option must define when it is allowed, who approves, scope, business impact, post-action verification, and termination conditions. Once the shared identity is revoked and confirmed unused, **do not keep an unmanaged valid backup password around**.

## 18. Audit and Observability: Proving New Identities Are Used

A refactoring declared complete because config files changed while the DB still sees the old account is **incomplete**. Observe actual behavior at the target system rather than relying solely on self-reported application logs.

### 18.1. Before-and-After Evidence

| Evidence | Before Transition | Expected After Transition |
| --- | --- | --- |
| Principal on DB/API connections | `legacy_app` across multiple consumers | Separate `orders_api`, `invoice_worker`, `report_reader` |
| Actual permission grants | Broad SELECT/UPDATE/DDL | Each principal holds only needed actions/resources |
| Secret paths and consumer ACLs | One secret granted to many workloads | References and read policies separated per workload |
| Operation audits | All requests share one username | Distinct source principal, correlation ID, action/resource |
| Old credential usage | Requests, logins, periodic jobs | Zero valid usage over an appropriate observation window |
| Login with revoked credential | Succeeded | Rejected at target system |
| Business operations | Baseline error rate/latency | Monitored and within approved thresholds |

Do not include secrets or full connection strings in verification reports. Audits can record principal, workload source, resource, action, outcome, policy version, timestamp, and correlation ID; those values must also be protected according to data policy.

### 18.2. Operational Metrics

| Metric | Purpose | Limitation |
| --- | --- | --- |
| Principals still used by multiple consumers | Track remaining shared identities | Requires accurate consumer inventory |
| Cutover consumers / total verified consumers | Transition progress | Do not count unknown consumers as "done" |
| Logins/operations using old principal | Detect remaining dependencies | Rare tasks require long enough observation |
| Remaining admin/broad wildcard rights | Track blast radius | Must account for inherited and effective rights |
| Authn/authz errors on new principal | Detect missing scopes or misconfig | Never grant broad rights just to reduce errors |
| Time to revoke a credential | Incident response readiness | Must measure active sessions/tokens too |
| Workloads with rotation owner and expiry | Ensure post-refactor sustainability | Complete metadata does not prove rotation runs |
| Sensitive actions audited per principal | Accountability | Needs target-system audits, not self-reports alone |

If metrics attach raw user IDs, detailed secret references, or session IDs as very high-cardinality labels, observability becomes both costly and a data-leak channel. Choose appropriate granularity and store audit logs in access-restricted storage.

### 18.3. Confirming Revocation with Negative Evidence

Seeing zero usage of the old account for a few minutes **does not prove** it is disabled: a monthly job may not have run yet, long-lived sessions may persist, or an uninventoried client may be idle. After confirming dependencies have migrated, **actually revoke** the old credential and attempt authentication with it in a controlled environment to confirm the target rejects it. You may also need to check whether previously issued sessions and tokens remain valid.

## 19. End-to-End Example: Splitting One DB Account Across Four Services

### 19.1. Context

An order-processing platform has four consumers sharing `legacy_orders_rw`:

- `order-api`: handles checkout, reads and updates orders.
- `invoice-worker`: reads order data to generate invoices.
- `report-job`: reads data nightly for aggregation.
- `schema-migrator`: runs DDL during each release.

The account currently has read/write across all schemas, some role management rights, and access to every tenant's data. Its password resides in a shared secret reference; CI builds, deploy jobs, and the application all have read access "to simplify deployment."

**Abuse case 1:** a parser in `invoice-worker` is exploited; the attacker reads the shared password and accesses the DB to alter orders or view all tenants. **Abuse case 2:** a pipeline dependency install script captures the production credential. **Abuse case 3:** when suspected exposure requires revocation, operations dares not lock the user because it would halt the entire platform.

### 19.2. Target Privilege Matrix

| Consumer | Needs to Read | Needs to Write | Must Not Be Allowed |
| --- | --- | --- | --- |
| Order API | Orders in verified scope, necessary product data | Create/update orders within policy | DDL, alter users/roles, read secrets and sensitive audit tables |
| Invoice worker | Orders matching job and minimal invoice data | Required invoice statuses | Read other tenants' records, edit all orders, DDL |
| Report job | Approved reporting views | No writes to transactional DB | `UPDATE`, `DELETE`, schema admin |
| Schema migrator | Schema metadata needed for migration | DDL per release plan | Account permanently present in runtime API |

Exact permissions must be grounded in observation and schema review. DB-side restrictions are helpful, yet do not replace API-side authz to know whether the end user is authorized for a given order.

### 19.3. Illustrating the Cutover Flow

```mermaid
sequenceDiagram
    participant P as Platform / Security
    participant S as Secrets + IAM
    participant O as Order API
    participant W as Invoice Worker
    participant DB as Database Authority
    P->>DB: Create new principals with least privilege
    P->>S: Provision separate secret references or federation
    S-->>O: Receive order-api credential via dedicated identity
    O->>DB: Connect / valid query as new principal
    DB-->>O: Success
    O->>DB: Attempt unauthorized DDL
    DB-->>O: Denied
    S-->>W: Receive invoice-worker identity
    W->>DB: Query within valid job scope
    DB-->>W: Success
    W->>DB: Attempt out-of-scope protected read
    DB-->>W: Denied
    P->>DB: Check remaining consumers on legacy identity
    P->>DB: Revoke legacy identity once criteria met
    DB-->>P: Legacy login rejected
```

The diagram depicts logical flow, not strictly synchronous execution in one request. When tenant permissions are enforced by an API or broker, the "worker out-of-scope query" test must verify that component denies it; do not claim the DB blocked it if the DB lacks such a policy.

### 19.4. Phased Plan

**Wave 1 – Report job:** migrate read-only tasks first, grant `report_reader` `SELECT` on appropriate views, test write denial, and compare outputs. Also verify it covers the actual nightly run rather than only manual tests.

**Wave 2 – Invoice worker:** use a dedicated identity, shrink readable and writable tables, constrain queue/DB per job. While some workers still run old code, tag versions and observe actual principals at the DB.

**Wave 3 – Order API:** separate credentials, verify critical transactions, pool reconnects, user authorization, tenant scopes, and non-privileged rollbacks. Because the API handles high traffic, roll out canary instances with clear health/guardrails.

**Wave 4 – Schema migrator:** separate DDL role into release-time jobs, removing migration secrets from runtime. Grant permissions only for approved changes and revoke afterward.

**Wave 5 – Retire old credential:** verify weekly/monthly jobs, support tools, migrations, and backups. Once evidence suffices, revoke `legacy_orders_rw`, confirm old logins are rejected, and ensure no unauthorized old sessions linger.

### 19.5. When an Unmigrated Worker Is Discovered

Suppose at cutover time, a quarterly/monthly batch report scheduled on the 1st still uses the old account. Do not assume the credential can be revoked immediately just because a 7-day dashboard shows no connections. Identify the owner and test in an approved environment with the new identity, or manage a time-boxed exception while narrowing the old account's rights where feasible. If a security incident forces urgent revocation, accept stopping the batch and follow the runbook rather than leaving a leaked credential open.

## 20. Special Scenarios: Multi-Tenant SaaS, Partner API Keys, and Legacy Monoliths

### 20.1. Multiple Tenants Sharing One Partner Key

If the partner supports per-tenant keys, provision separate keys, bound quotas and scopes, and manage lifecycles independently. If only one enterprise key exists, never send it to browsers or embed it in mobile apps. Keep the key in a server-side adapter/broker, authenticate callers by tenant, validate operations, and track usage. Document the residual risk: the partner still sees one shared identity, so tenant isolation depends on the broker.

### 20.2. Monolith with Multiple Modules in One Process

If modules run in the same process sharing one DB connection pool, logging `module_name` does not give each module an independent DB principal. You can:

- Immediately funnel access through policy-enforced repository APIs and reduce the **whole process's** privileges.
- Extract risky tasks (reporting, import, preview) into separate workers/processes/services with dedicated identities.
- Gradually replace arbitrary SQL calls with scoped business APIs.
- Remove DDL, backup, and administrative privileges from runtime.

**Limitation to state openly:** while all modules share OS privileges and process credentials, in-process software boundaries cannot stop malicious code from accessing process-wide resources. Future architecture needs infrastructure separation if risk warrants.

### 20.3. Client-Certificate Credentials

Moving from a shared mTLS certificate to per-workload certificates improves identity and revocation. Still verify the CA/trust chain, how subject/SANs are validated and mapped to policies, private key lifecycles, renewal/revocation mechanisms, and the risk of a shared proxy representing multiple services without preserving original caller identity. Having separate certificates yet still granting `admin` to every client at the receiver is insufficient.

## 21. Test Matrix for Shared Credential Refactoring

A verification program must prove **valid paths keep working**, **over-privileged paths are denied**, and **the old account is truly unusable**.

| Test ID | Scenario | Oracle / Expected Evidence |
| --- | --- | --- |
| CRED-01 | Order API authenticates with new identity | Target logs `orders_api` principal; legitimate flows succeed |
| CRED-02 | Order API attempts DDL | DB denies; schema unchanged |
| CRED-03 | Invoice worker queries unrelated table | DB/broker denies per scope |
| CRED-04 | Report reader attempts `UPDATE` | Denied; row count unchanged |
| CRED-05 | Tenant A job requests tenant B data | Corresponding API/broker/DB policy blocks; no export |
| CRED-06 | Workload A tries reading B's secret | Secret manager/IAM denies |
| CRED-07 | Runtime worker tries cloud admin actions | IAM denies; no resources created |
| CRED-08 | CI build script tries accessing deploy secret | No permission or secret absent in build context |
| CRED-09 | Secret manager timeout | Does not fall back to legacy credential |
| CRED-10 | New token/secret revoked | New requests denied; existing sessions handled per policy |
| CRED-11 | Key rotated with active connection pool | Worker reconnects with right principal; errors within approved threshold |
| CRED-12 | One replica has not received new secret | Canary/monitor detects; does not fall back to broad rights |
| CRED-13 | Scheduled job after cutover | Executes under new principal with right privileges |
| CRED-14 | Legacy credential revoked | New login using old credential fails at target |
| CRED-15 | Post-refactor audit | Accurately distinguishes principal, action, resource, and outcome |
| CRED-16 | Break-glass invoked | Only authorized person/condition/process succeeds, with post-review |
| CRED-17 | Target infra denies a missing valid permission | Rollout halts, finding logged; no superuser granted |
| CRED-18 | Rollback executed after cutover | Does not restore policy-violating shared secret |

### 21.1. Verifying Effective Privileges Instead of Role Names

Querying current config to see `invoice_worker` holds role `restricted` is only **partial** evidence. Tests must attempt real operations in a controlled environment as that principal. Also inspect role inheritance, grants to `PUBLIC`, owner-executed stored procedures, IAM wildcards, and role assumption paths. These indirect paths can make effective privileges broader than intended.

### 21.2. Preventing Drift Between Test and Production

If staging uses a different DB policy, a passing negative test in staging does not prove production permissions. Run policy-as-code diffs and runtime verification with equivalent principals/roles and synthetic data in production-like or safely authorized production checks. Record results with commit, policy version, image, timestamp, environment, and owner; never run destructive tests against real customer data.

## 22. Incident Response If a Shared Credential Leaks Mid-Transition

Suspected exposure of a shared secret is **not** a routine rotation. Prioritize impact containment and evidence preservation over completing a neat technical roadmap.

1. **Triage incident:** which credential, what privileges, likely leak source, potential abuse window, and affected assets?
2. **Restrict usage:** block origin or credential usability via approved mechanisms; consider immediate revocation when keeping the credential causes greater harm than disruption.
3. **Preserve independent audits:** login records, DB audits, IAM, egress, policy changes, open connections; do not paste secrets into tickets.
4. **Provision controlled replacement identities:** to restore functions, issue narrow dedicated privileges to legitimate workloads; do not create another shared superuser.
5. **Handle sessions/tokens:** revoke or expire per system capabilities, close suspicious connections, check permissions where the credential is used.
6. **Investigate impact:** data read/exported, commands run, resources modified, secondary credentials possibly harvested.
7. **Restore per function:** verify legitimate workers and APIs, quotas, audits, business errors; avoid restoring the suspected compromised secret.
8. **Post-incident review:** add tests, update inventory, alert rules, runbooks, and plans to eliminate remaining shared principals.

For critical systems, coordinate with legal, information security, operations, and data governance teams per applicable responsibilities. Never declare an incident over after a single password change: attackers may have created secondary credentials, exfiltrated data, or kept valid sessions alive.

## 23. Cutover Record Template and Closure Criteria

To hand over each consumer cleanly, use a concise verification record instead of marking a generic "migrated":

```yaml
# Example metadata. Do not store passwords/keys/tokens here.
consumer: invoice-worker
legacy_principal: legacy_orders_rw
new_principal: invoice_worker
owner: billing-team
environment: production
intended_permissions:
  - order.read_for_invoice
  - invoice_status.write
expected_denials:
  - database.ddl
  - other_tenant.read
  - secret.other_workload.read
test_evidence:
  positive: CRED-01-equivalent
  negative: [CRED-03, CRED-05, CRED-06]
runtime_principal_verified: true
legacy_usage_verified_absent: true
release_gate: approved
```

This example illustrates record structure; `true` values are only filled in when real evidence exists. In practice, also record version/image/policy, observation window, old-session verification results, approver, open risks, and links to protected audits.

### 23.1. Completion Criteria for the Whole Shared Identity

A migration should only be marked **closed** when:

- Every consumer has an owner and verified investigation; unknown dependencies have been resolved or converted into risk decisions by proper authority.
- Dedicated principals hold true task-aligned privileges; over-privilege negative tests pass.
- All legitimate consumers have migrated and new identities are observed at the target.
- Read access to the shared secret has been removed from CI, runtime, support tools, and unneeded places.
- The legacy credential has been revoked/disabled at the target system, not merely deleted from env vars.
- Old sessions/tokens/keys are handled per contract; new auth attempts using old credentials are denied.
- No hidden fallback to over-privileged credentials exists; incident runbooks and rotation owners are updated.
- Unresolved cases document impact, deadline, and risk approval; they are not equated with completion.

## 24. Common Refactoring Pitfalls

| Pitfall | Why It Is Still Insecure | Correction |
| --- | --- | --- |
| Only renaming `DB_PASSWORD` to `SERVICE_PASSWORD` | Still one secret across all services | Create distinct identities and policies |
| Copying the shared secret into separate vault paths | Target value and privileges remain unchanged | Scope a distinct principal/key per workload |
| Separate keys, yet every key is admin | Blast radius remains large | Reduce effective privileges per principal |
| Authenticate with new key, fall back to old key | Failures become privilege escalation | Never fail open; stop/defer sensitive functions |
| Accepting on login success alone | Fails to catch excessive permissions | Out-of-scope access attempts must be denied |
| Ignoring rare jobs and recovery tools | Accidentally breaks hidden consumers | Inventory owners, job schedules, wave testing |
| Only deleting secret from source code | Old key still accepted by target | Revoke and handle active sessions/tokens |
| Changing password without draining pool | Sessions keep using old principal | Verify actual principal and manage connections |
| One service identity for all microservices | Cannot audit or revoke independently | Separate identities/workloads by risk |
| Moving admin rights to a broker that acts as a blind proxy | Confused deputy can still act out of scope | Narrow business contracts, check authz at broker |
| Failing to separate CI and runtime privileges | Build dependencies can reach production | Split build/deploy stages, short-lived tokens |
| Reverting to superuser during rollback | Restores the remediated vulnerability | Roll back code on narrow identity or degrade features |
| Logging full connection strings during debugging | Creates uncontrolled secret copies | Redact, rotate/revoke once exposed |
| Marking complete when old secret "shows no traffic" | Misses live sessions, rare jobs, or valid keys | Actually revoke, negative test, observe long enough |

## 25. Practical Exercise

### Scenario

An enterprise operates a multi-tenant commerce platform with an API, invoice-sending worker, monthly export job, support tool, and deployment pipeline. Every component uses the DB account `business_admin`. Its password is stored in a CI variable, a shared secret manager path, and config files on legacy job hosts. The account has `SELECT/UPDATE/DELETE` across all tables plus DDL. Operations wants separate identities without downtime; a payment partner only supports one API key for the whole company. There is an ownerless job running at quarter-end.

**Requirements:**

1. Build an inventory of at least **six consumers/storage locations** and mark evidence confidence.
2. Diagram the legacy credential flow and target architecture, highlighting trust boundaries and potential secret/data leak paths.
3. Write a matrix of new principals, actions/resources, environments, and prohibited privileges; distinguish end users from workload identities.
4. State at least eight security invariants, including no admin in runtime, no cross-tenant reads, and no fallback to the old key.
5. Propose an incremental cutover roadmap for the API, worker, quarterly job, migration, and support; identify the ownerless job as a blocker.
6. Design rotation for three cases: DB allows two concurrent users, DB allows only one password, and connection pools hold long sessions.
7. Propose a broker for the shared payment API key: authentication, per-action/tenant authorization, limits, auditing, and residual risk boundaries.
8. Draft at least ten negative tests; verify DB/IAM/secret-manager policies and prove the old credential no longer works.
9. Propose guardrails/metrics to halt rollout, detect unmigrated consumers, or catch overly broad new privileges.
10. Write two short runbooks: canary authorization failure and suspected shared-password leak mid-migration.
11. Define closure criteria, explicitly listing what cannot yet be proven and how exceptions are handled.

### Reference Guidance

Focus on splitting `business_admin` into principals for API, invoicing, reporting, migration, and support with task-aligned permissions and no wildcard admin. Shared password sources in CI and old job hosts must be addressed; merely moving vault paths while keeping the same key fails requirements. The quarter-end job is an unverified dependency, so migration cannot be marked complete. The single-key partner requires a broker with per-caller policies, not handing the key to every service. Include positive tests ensuring valid flows work, negative tests proving out-of-scope access fails, principal-distinct audits, and DB-level revocation evidence for the old credential. On a key leak incident, prioritize blocking abuse and protecting data over zero downtime at all costs.

## 26. Pre- and Post-Cutover Review Checklist

- [ ] Identified all direct consumers, rare jobs, operators, and storage locations of the shared credential.
- [ ] No plaintext secrets stored in docs, repositories, tickets, or logs.
- [ ] Listed effective privileges at target, including inherited roles, `PUBLIC`, wildcards, and implicit rights.
- [ ] Threat model covers compromise of a single credential and privilege escalation paths.
- [ ] Each workload has an owner, dedicated identity, and action/resource/tenant scopes where appropriate.
- [ ] Human users and operators have individual identities rather than sharing service accounts.
- [ ] CI builds cannot access production secrets unless genuinely required; deployments use a separate identity.
- [ ] Runtime workers do not hold migration/admin credentials or unrelated secrets.
- [ ] Secret manager restricts who can read secrets and audits sensitive accesses.
- [ ] Rotation/revocation plans exist for each identity and for tokens/sessions surviving changes.
- [ ] New credentials pass both positive and negative tests before canary.
- [ ] Evidence of actual principal verified at target DB/API, not only app environment variables.
- [ ] Connection pools, long-running jobs, replicas, and infrequent schedules accounted for in cutover.
- [ ] No silent fallback to shared superuser on authn/authz failures.
- [ ] Each rollout stage has guardrails, an owner, stop conditions, and non-escalating rollback.
- [ ] If the target system supports only one key, a broker/adapter enforces narrow policies and documented limits.
- [ ] Tested that users/tenants cannot escalate privileges after refactoring.
- [ ] Audits record principal, action, resource, outcome, and correlation ID at a trusted boundary.
- [ ] Partially separated areas are recorded as time-bounded risks, never declared complete.
- [ ] Legacy shared credential is revoked at target and reuse attempts fail.
- [ ] Post-revocation, legitimate consumers continue working per policy without unintended data side effects.
- [ ] Onboarding, rotation, incident, and decommissioning procedures updated to prevent recreating shared accounts.

## 27. Key Takeaways

**Refactoring shared credentials** replaces an overly broad trust point with verifiable identities, least-privilege permissions, and independent issuance/revocation lifecycles. Multiple secret references do not equal multiple identities, and multiple identities do not equal least privilege if target privileges remain admin. Start with a complete inventory, threat model, and security invariants; then design dedicated identities, bound privileges, migrate consumers incrementally, test both valid and over-privileged paths, verify actual principals at the target system, and **revoke the legacy credential with evidence**.

For legacy systems that do not yet support multiple accounts, a privilege-bounded broker reduces secret sprawl while acknowledging remaining shared risk. A safe transition does not revert to superuser under downtime pressure; it relies on runbooks, controlled rollbacks, audits, and clear closure criteria. The key outcome is not merely that the app still runs, but that **one compromised consumer no longer automatically inherits the privileges of every other consumer**.

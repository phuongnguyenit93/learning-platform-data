# Prioritizing Blast Radius Reduction

## Learning Objectives

After this lesson, you will be able to:

1. Define **blast radius** across assets, identities, privileges, data, tenants, time, and impact scope; distinguish reducing breach likelihood from **reducing consequences once a component is already compromised**.
2. Analyze a legacy architecture through **trust boundaries, data flows, effective privileges, and side-effecting execution paths**, rather than relying solely on network diagrams or service names.
3. Prioritize changes that reduce **shared privileges, credential scopes, shared database superusers, cross-tenant data access, fault propagation, and ability to delete backups/logs** before restructuring the entire system.
4. Choose an **incremental refactoring** approach: inventory and observability → restrict privileges at enforcement points → separate identity/data/resource scopes → roll out via shadow/canary → retire legacy paths and old privileges.
5. Design and test **least privilege, scoped credentials, network segmentation, tenant isolation, database roles/RLS, queue/job grants, secret/KMS scopes, bulkheads, and protected recovery** to prevent a single failure point from becoming a platform-wide incident.
6. Understand trade-offs across **availability, consistency, latency, operational cost, compatibility, emergency access, and rollback difficulty**, avoiding adding "modern" patterns that fail to reduce real risk.
7. Build a **risk/evidence/cost prioritization matrix**, security invariants, and **negative/integration/fault-injection tests** proving that a simulated compromise affects only the intended scope.
8. Write an **Architecture Decision Record (ADR)** for a blast-radius reduction roadmap in a multi-tenant legacy system along with post-deployment verification criteria.

## 1. Scenario: One Leaked API Key, Entire Platform Compromised

A SaaS platform has operated for ten years. The application monolith and batch workers share one database credential:

```text
Public REST API ----+
Internal Admin UI --+--> Legacy monolith --> shared production DB
Partner webhook ----+          |             (superuser)
                               |
                   +-----------+------------+
                   |           |            |
              Export worker  Report job   Billing job
                   |           |            |
                   +---- same DB username ---+
                   |
             Global object-storage key
                   |
         all tenants' documents + backups
```

An export feature has an SSRF vulnerability. The attacker uses SSRF to retrieve the workload's identity credentials; in this hypothetical environment, the exposed credential can read/modify every schema and all tenants. The attacker does not need to exploit individual services:

- Reads data from multiple tenants beyond the initial tenant.
- Modifies certain privilege and policy tables.
- Spawns export jobs that exhaust shared resources.
- Accesses buckets holding documents and backups if the shared key has permission.
- Because the app shares the same secret across many workers, revoking the key abruptly breaks numerous functions.

The problem is not just **the initial SSRF**. The architectural problem is that **one low-level foothold leads to near-total system control**.

Two teams propose solutions:

- **Team A:** Immediately split the monolith into 20 microservices, adopt a service mesh, gateway, and event bus.
- **Team B:** First separate export credentials from DB admin rights, scope object prefixes, enforce per-tenant AuthZ at the data boundary, restrict egress, isolate job queues, and protect the backup plane; only then extract modules based on risk and operational need.

Team B is not automatically right in every context. Yet in this scenario, their proposal **targets privilege-expansion paths and shared failure domains directly**; proposal A can add complexity while preserving the entire blast radius if all 20 services share the same superuser key.

> **Lesson thesis:** Security refactoring of legacy systems should start by asking **"if this component were compromised today, what is the maximum it could affect, for how long, and with what privileges?"**, then prioritize narrowing that scope with small, measurable, rollback-capable changes.

## 2. What Is Blast Radius?

### 2.1. Pragmatic Definition

**Blast radius** is the potential scope of impact from a failure, compromise, mistake, or loss of control at one point in a system—covering the number of subjects/assets, severity of impact, propagation capability, and duration.

You can examine these dimensions:

| Dimension | Question | Example of Overbroad Scope |
| --- | --- | --- |
| **Identity/privilege** | Which actions can a compromised credential perform? | Worker token is a cloud account admin |
| **Tenant/customer** | How many tenants can it touch? | Full shared database read/write |
| **Data classification** | Which data classes are exposed? | Contracts, payments, secrets, and audits in the same scope |
| **Resource/operation** | What can be read/modified/deleted/granted/deployed? | `SELECT *`, `DROP TABLE`, `kms:Decrypt(*)` |
| **Network reachability** | Where can it connect? | Compromised pod reaches DB/KMS/control plane |
| **Infrastructure plane** | Can it alter policies/backups/logs? | App role disables audits and deletes backups |
| **Availability/failure domain** | How many services break from one fault? | Shared queue/DB pool with no quotas |
| **Geography/region** | Does an incident spread across regions? | All replicas share one key/control plane |
| **Time** | How long do privileges/side effects persist? | Unrotated secrets, non-expiring grants |
| **Recovery** | Can we recover independently? | Attacker deletes both primary data and backups |

### 2.2. Distinguishing Likelihood from Consequence

One control reduces **the likelihood of compromise**: patching SSRF, input validation, appropriate WAF rules. Another control reduces **impact if compromise occurs**: worker can read only one schema/tenant, egress is restricted, separate KMS keys, isolated backup vault.

```text
Prevention:
  reduce likelihood of initial foothold

Containment:
  reduce permissions, reachable assets and propagation paths

Detection:
  discover inappropriate activity sooner

Recovery:
  limit duration and restore trusted operations
```

**Do not substitute containment for prevention.** You must patch SSRF **and** restrict credentials. Yet when a system is too large to fix everywhere at once, containment reduces the damage of even unknown vulnerabilities.

### 2.3. Blast Radius Is Not Just "How Many Services"

A single-process monolith using properly scoped DB roles, module permissions, and workload isolation can limit many impact types. Conversely, 50 services sharing one root token and a shared database have a massive **logical blast radius**.

Therefore, measure **effective authority and data reachability**, not box, pod, namespace, or subnet counts alone.

### 2.4. A Qualitative Model for Prioritization

You can reason as follows:

```text
Potential impact
  ≈ reachable critical assets
    × effective allowed actions
    × duration before containment
    × ability to propagate or persist
```

This is a **discussion tool**, not a probabilistic formula or calibrated scoring scale. Do not arbitrarily multiply "high/medium/low" labels to fabricate pseudo-precise numbers. Base decisions on asset inventories, authorization tests, incident evidence, and threat models.

### 2.5. Before-and-After Refactor Comparison Example

| Before | After | Residual Risk |
| --- | --- | --- |
| Export worker uses DB superuser | Role only `SELECT`s from an appropriately scoped view | Abuse of export within valid scope can still occur |
| One cloud key reads all buckets | Workload identity scoped by prefix + key class | Compromised IAM admin could widen policy |
| All jobs share one queue/consumer pool | Per-tenant and per-action quotas/concurrency | Backpressure may still affect shared DB |
| App role deletes backups and audits | Independent backup/audit control planes | Privileged organizational admins still require SoD |
| Secret exists indefinitely | Short-lived workload credentials and revocation/rotation | Tokens can still be abused within their lifetime |

## 3. Legacy Refactoring: Reduce Risk in Stages, Not "Rewrite for Safety"

### 3.1. Legacy Does Not Equal Insecure

An older system can be stable with invariants proven over years. Risk emerges when:

- Shared privileges and accounts accumulate across migrations.
- Security checks scatter without clear owners.
- Backends trust legacy client headers/flags.
- Full entry points and side effects are unknown.
- Credentials are hard to rotate because many consumers depend on them.
- Multiple tenants/sensitivity classes sit under one DB/root role.
- CI/deploy/backups hold overly broad rights.
- Tests and observability are missing for safe changes.

### 3.2. Big-Bang Rewrites Can Enlarge Blast Radius

Replacing the entire system at once easily:

- Accidentally drops legacy business checks.
- Leaves legacy routes running alongside new routes.
- Migrates data/permissions to the wrong tenant.
- Temporarily increases shared credentials.
- Makes database schema and external side-effect rollbacks difficult.
- Pushes many unverified changes to production simultaneously.

**The goal is not modernization at all costs**, but **shrinking how much harm a single flaw can cause** while preserving business functionality and recoverability.

### 3.3. Controlled "Strangler"

```mermaid
flowchart LR
    CLIENT["Web / partner / CLI"]
    ROUTE["Versioned routing + verified identity"]
    OLD["Legacy domain implementation"]
    NEW["Refactored domain boundary"]
    DATA[("Protected data plane")]
    AUD[("Decision and outcome audit")]

    CLIENT --> ROUTE
    ROUTE --> OLD
    ROUTE --> NEW
    OLD --> DATA
    NEW --> DATA
    OLD -. "events" .-> AUD
    NEW -. "events" .-> AUD
```

During transition, **both old and new paths must satisfy the same security invariants**. If the new path checks tenants while the legacy API does not, an attacker simply picks the legacy path. Routing/shifting traffic is not a security control by itself.

### 3.4. Where to Place Controls First?

Prioritize **real choke points** through which every side effect must pass:

- Domain command handlers checking action/resource/tenant.
- Data access interfaces backed by scoped DB roles.
- Job executors verifying grants at execution time.
- Per-workload KMS/secret access.
- Cloud account/bucket policies blocking app roles from reading global data.
- Protected deployment artifacts/identities.
- Independent audit/backup lifecycles.

If no choke point exists, you may need to establish a small boundary before extracting services.

### 3.5. Do Not Wait for Microservices to Separate Privileges

Inside a monolith:

- Each background job can run under a **dedicated workload process and DB role**.
- Modules can use typed repositories and authorization policies.
- Reporting endpoints can use scoped read-only connections.
- Migration tasks can use a time-bounded privileged account separate from app runtime.
- CI/deploy/backup accounts hold independent identities.

Data-plane privileges shrink before topology changes; extracting services later becomes far less risky.

## 4. Start by Mapping Assets, Identities, and Side Effects

### 4.1. Surveying All Entry Paths

```text
External:
  public REST, GraphQL, partner API, webhooks, SFTP imports

Internal:
  admin UI, CLI, cron, batch jobs, RPC, data migrations

Asynchronous:
  queues, retry DLQs, event consumers, scheduled workers

Operational:
  CI/CD, database maintenance, backup/restore, support impersonation

Data copies:
  DB replicas, object versions, caches, exports, search, analytics, logs
```

Do not map only common request paths. **One cron script using a root credential** can open a larger blast radius than the public endpoint the team focuses on checking.

### 4.2. Inventorying Effective Permissions

| Principal | Entry/Usage | Effective Permissions | Truly Needed? |
| --- | --- | --- | --- |
| `legacy-app-prod` | Web/API process | SELECT/INSERT/UPDATE/DELETE across all schemas | Usually far too broad |
| `export-worker` | Background report | DB admin + full object storage | Needs only scoped read / output write |
| `billing-job` | Provider settlement | Read payments + deploy token | Must never hold deploy rights |
| `support-admin` | Helpdesk | Impersonate, grant roles, decrypt backups | Needs SoD/JIT and scope |
| `ci-build` | Compile/test | Publish packages + deploy production | Separate build and release |
| `backup-controller` | Snapshots | Read/decrypt/delete all backups | Separate backup write, restore, and delete |

**Note:** The table above is a hypothetical example, not data about the learner's environment.

### 4.3. Distinguishing "Declared Permissions" from "Effective Permissions"

A role named `readonly` does not prove scope if:

- The role inherits from `db_owner`.
- The credential holds `BYPASSRLS`.
- IAM grants wildcards via resource policies, group memberships, or cross-account trusts.
- The service obtains an admin token via delegated impersonation.
- A privileged CLI has a direct path to DB/KMS.
- Secrets are shared across prod/test environments.

Verify via **permission evaluation and negative tests with real principals in a sandbox**, not merely reading policy names.

### 4.4. Data-Flow Maps Must Include Secondary Copies

```mermaid
flowchart TB
    USER["Tenant user"]
    APP["Legacy API"]
    WORK["Export worker"]
    DB[("Shared DB")]
    OBJ[("Object storage")]
    SEARCH[("Search / cache")]
    BACKUP[("Backup vault")]
    CI["CI/deploy runner"]
    AUD[("Protected audit")]
    USER --> APP
    APP --> DB
    APP --> WORK
    WORK --> DB
    WORK --> OBJ
    DB --> SEARCH
    DB --> BACKUP
    CI -. "runtime identity/config" .-> APP
    APP -. "decision/outcome" .-> AUD
    WORK -. "execution/outcome" .-> AUD
```

The diagram is hypothetical; fill in every real consumer. An API ACL does not protect data if the export worker or DB backup holds far broader permissions.

### 4.5. Information to Gather Before Writing Changes

1. High-impact datasets and business operations.
2. Active principals/workloads/roles/credentials and where they are issued.
3. Tenant/resource ownership models.
4. Required network flows and egress capabilities.
5. External side effects (payments, emails, file exports, deployments).
6. Backup/key/audit control planes and admin privileges.
7. Current traffic, throughput, and error budgets.
8. Incident history and anomalous access paths.
9. RPO/RTO, compliance/retention, and data classifications.
10. Real constraints: legacy clients, migrations, staffing, and release processes.

You do not need to collect raw secrets/PII to build the map. Metadata and **least-privilege read** usually suffice; discovery itself requires approval/auditing in sensitive environments.

## 5. Threat Modeling: Assume a Component Is Compromised

### 5.1. "Assume Foothold" Mindset

To measure blast radius, assume the attacker controls:

- An API process.
- A low-privilege worker.
- A developer CI runner.
- A leaked service-account token.
- A valid yet abusive tenant admin.
- A support session.
- A partner webhook producer.

Detailed exploit techniques are unnecessary; the goal is **enumerating authority and reachable assets from each foothold**.

### 5.2. Attack-Path Graph

```mermaid
flowchart LR
    START["Compromised export worker"]
    CRED["Shared DB credential"]
    DB[("All-tenant DB")]
    ADMIN["Privilege tables"]
    STORE[("Global object bucket")]
    AUD["Mutable app audit"]
    BACKUP[("Backups in same account")]
    START --> CRED
    CRED --> DB
    DB --> ADMIN
    START --> STORE
    START --> AUD
    START --> BACKUP
```

A refactor adds value when it **removes privileged edges**, not merely inserts proxies between nodes. For example, split `export-worker` into a role unable to `UPDATE users_roles`, lock backup write/delete, and deny egress outside approved destinations.

### 5.3. Same Foothold, Two Different Systems

| Question | Default Legacy | After Containment |
| --- | --- | --- |
| Can it read other tenants? | Yes, shared SELECT all | No, scoped tenant grant/view/RLS |
| Can it grant itself admin? | Yes, updates auth tables | No, separate permission/control plane |
| Can it delete backups? | Yes, shared cloud role | No, independent backup account/role |
| Can it send data to the internet? | Unrestricted outbound | Scoped egress + monitoring |
| Can it spawn unlimited jobs? | Unbounded shared queue | Per-tenant/action quotas |
| Can it persist post-incident? | Long-lived shared secret | Bounded credentials/grants + revocation |

### 5.4. Do Not Mis-Optimize Only Foothold Count

A network design might reduce the likelihood of compromising a pod, yet if one pod still holds DB root privileges, **the blast radius remains large**. Distinguish **attack surface** (how many entry points exist) from **blast radius** (how far impact reaches once entered). Both matter, and this lesson prioritizes **shrinking impact scope**.

## 6. Risk-Based Prioritization: Which Control Should Change First?

### 6.1. A Useful Classification

| Evaluation Axis | Low | High |
| --- | --- | --- |
| Critical asset exposure | Public noncritical data | Payments, identity, sensitive tenant data |
| Effective privileges | Read specific resource | Wildcard admin/create/delete/impersonate |
| Tenant reach | One tenant/project | All tenants |
| Persistence | Fast-expiring token | Non-expiring vault secrets/grants |
| Lateral movement | Network/resource limits | Unrestricted shared trust domain |
| Recovery capability | Independent backups/logs | Attacker can delete all evidence |
| Control evidence | Negative tests + drift monitoring | Only policy names/assumptions |
| Change risk | Scoped, reversible, tested | Big-bang schema rewrite lacking rollback |

### 6.2. Ordering by "Provable Harm Reduction"

A decision must weigh simultaneously:

1. Current **worst-case consequence**: assets, tenants, data classes, irreversible effects.
2. **Foothold plausibility**: exposure, history, known vulnerabilities, attack paths.
3. **Expected impact reduction of the control**: which privileged edges does it cut in the attack graph?
4. **Change cost and risk**: compatibility, migration, rollback, SLO.
5. **Evidence confidence**: do tests/rules prove enforcement?
6. **Time risk persists** while waiting for a major refactor.

Do not invent an arbitrary numeric score and let it override domain/security owners' judgment. For especially sensitive operations, **hard constraints** must still be met even when a change is costly.

### 6.3. Example Prioritized Backlog

| Relative Priority | Change | Why |
| --- | --- | --- |
| Urgent | Revoke app credentials able to read/delete all backups | One compromise can destroy recovery |
| Very high | Separate `export-worker` rights from DB admin | Cuts direct cross-tenant/mutation capability |
| Very high | Resource/tenant PEP and scoped DB queries | Cuts BOLA across all client paths |
| High | Separate CI builds from deploy/prod secrets | Compromised package install won't become prod control |
| High | Per-workload/tenant egress and quotas | Reduces exfiltration and DoS propagation |
| High | Independent audit / appropriate immutable evidence | Reduces hiding ability and detection time |
| Medium (context-dependent) | Extract a sensitive module into a service | Beneficial if IAM/data boundaries are truly independent |
| Only when needed | Add system-wide service mesh/event platform | Complexity may exceed current containment gains |

Exact ordering depends on the threat model: if a payment token signing key is widely exposed, **key custody** may take top priority.

### 6.4. Quick Wins Do Not Replace Foundational Changes

Dropping wildcard IAM and locking backup deletion can ship quickly in some systems, whereas app DB rights tied to hundreds of SQL queries require a longer plan. Use **time-bounded compensating controls** during refactoring—such as restricting networks and monitoring unusual DB access—without marking them as permanent substitutes for least privilege.

### 6.5. Proving a Change Shrinks Blast Radius

Before and after, measure:

- How many **datasets/tenants** a compromised actor/workload can reach in a sandbox.
- Which read/modify/delete/grant/restore actions are DENIED as expected.
- Whether lateral network paths are genuinely blocked.
- How long credentials remain valid and whether they can be revoked.
- Cross-tenant side effects caught via integration tests.
- Audit and restore capability when one trust domain is lost.

A KPI like "created 15 new services" **does not measure blast radius**.

## 7. Reducing Database Privileges: Often the Highest-Impact Step

### 7.1. Common Legacy Privilege Escalation Path

An application containing hundreds of SQL queries may run under one account:

```text
APP_DB_USER=legacy_superuser
Permissions:
  SELECT/INSERT/UPDATE/DELETE all schemas
  CREATE/DROP tables
  ALTER roles
  Read security/audit records
  View tenants' data
```

A single SQL injection or credential leak in any endpoint can escalate into a **cross-tenant, privilege-modification, and data-destruction** incident.

### 7.2. Split by Action and Workload First

Example role boundaries:

```text
orders-api:
  SELECT/INSERT/UPDATE scoped orders and approved refs
  no role management / no backups

report-reader:
  SELECT specific reporting views
  no UPDATE/DELETE/DDL

export-worker:
  SELECT scoped source dataset + write scoped output
  no identity/payment mutations

schema-migrator:
  DDL during protected deployment window only
  not used by runtime

db-auditor:
  read selected metadata/evidence
  no DDL/APP data mutation
```

If a monolith cannot yet split DB logins by module, split **high-risk jobs into separate processes** first, then transition individual domain entry points onto connection pools with distinct roles.

### 7.3. SQL Illustration of Role Separation

```sql
-- PostgreSQL example for a training sandbox, not full production DDL.
CREATE ROLE export_reader LOGIN NOINHERIT;

REVOKE ALL ON SCHEMA public FROM export_reader;
GRANT USAGE ON SCHEMA reporting TO export_reader;
GRANT SELECT ON reporting.tenant_export_view TO export_reader;

-- Intentionally do not grant:
-- ALTER ROLE, CREATE, DROP, UPDATE users_roles,
-- or access to independent backup/audit planes.
```

**Do not confuse `SELECT` on a view with tenant scoping.** If the view exposes all rows and the worker runs arbitrary queries, the role can still export every tenant. You still need **authoritative tenant/grant context**, resource authorization, and removal of paths using the old credential.

### 7.4. RLS Can Strengthen Defense in Depth

Illustrative PostgreSQL example:

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_read
ON documents
FOR SELECT
TO app_document_reader
USING (
  tenant_id = current_setting('app.verified_tenant_id', true)
);
```

**Very important:** `app.verified_tenant_id` here is a session setting **modifiable by any code permitted to execute SQL**. It **is not itself a credential or security boundary** against SQL injection/compromised DB principals. It only mitigates coding scoping errors when principal/session setup and SQL execution are controlled; stronger threat models require **trusted role/connection scopes, DB authorization unalterable by callers, and checks on `BYPASSRLS`/owner privileges**.

### 7.5. Removing DDL and Role-Admin Privileges

Production runtime rarely needs `CREATE ROLE`, `ALTER ROLE`, `DROP TABLE`, or security-schema mutation rights. Separate migration/admin principals with:

- Short-lived/JIT credentials.
- Protected deployment environments.
- Risk-appropriate approval/SoD.
- Independent audits.
- Zero reuse in API/worker runtimes.

### 7.6. Separating Read and Write

Read-only roles limit modification yet **do not stop data exfiltration**. For sensitive data, scope by datasets/tenants/resources and restrict exports/network egress. Database-wide read-only access still carries a massive confidentiality blast radius.

### 7.7. Negative Tests for DB Privileges

```sql
-- Test with real principal in an authorized test environment.
-- Expect permission denied for role export_reader:
UPDATE identity.user_roles
SET role_name = 'admin'
WHERE subject_id = :test_subject;

-- Expect permission denied for arbitrary backup admin actions.
-- Actual actions must be checked via provider IAM/storage APIs.
```

Do not run privileged mutation tests against production. Confirm **effective grants**, object privileges, and role inheritance using sandbox principals.

## 8. Tenant Isolation: Shrinking the Consequence of a Successful BOLA

### 8.1. The Shared-Schema Legacy Problem

```ts
// INSECURE: an authenticated caller can guess another tenant's ID.
async function getContract(req: AuthenticatedRequest) {
  return db.contracts.findById(req.params.contractId);
}
```

Identifying the caller does not replace **authorization on the contract**. If the DB still uses a superuser, a single overlooked handler can expose every tenant.

### 8.2. Separating Function and Resource Decisions

```ts
// Pseudocode; principal is provided by a trusted auth layer.
async function getContract(
  principal: VerifiedPrincipal,
  contractId: string
): Promise<ContractView> {
  const contract = await contractRepo.findScoped({
    contractId,
    tenantId: principal.tenantId
  });
  if (!contract) throw new NotFoundError();

  await contractPolicy.requireAllowed({
    subject: principal,
    action: "contract.read",
    resource: contract
  });
  return contractProjection.toAuthorizedView(principal, contract);
}
```

**Note:** `tenantId` inside the verified principal must originate from a trusted source; lookups must use authoritative tenant ownership. For contracts with per-project ACLs, tenant equality is only a **necessary condition**, not sufficient.

### 8.3. Placing Guardrails at Multiple Meaningful Boundaries

- **HTTP/API/domain handlers:** function and resource permissions.
- **Repositories/queries:** tenant/resource-scoped filters.
- **Database IAM/RLS:** restricting unneeded operations.
- **Object storage:** scoped object prefixes/grants, never global bucket reads.
- **Search/indexes:** filtering by principal/tenant, avoiding shared caches.
- **Export workers:** execution-time grants and output scoping.

Independent layers should catch paths where another layer fails; never let all layers blindly trust raw `X-Tenant-ID`.

### 8.4. When to Split Database-per-Tenant?

Consider it when:

- Confidentiality blast radius must be strictly bounded between customers.
- Customers require isolated encryption keys, backups, or retention.
- Specific tenants carry distinct data residency or recovery constraints.
- Automated provisioning, migration, and observability capabilities exist.

Do not treat DB splitting as an instant silver bullet: if the cloud root account, backup key, or admin IAM remains shared, a **shared control plane** can still widen blast radius.

### 8.5. Tenant A/B/C Testing

```text
Tenant A:
  actor A, contract A-1, project A, object A/...

Tenant B:
  actor B, contract B-1, project B, object B/...

Compromised export worker scoped to A:
  read B contract?       DENY
  write B export object? DENY
  list global bucket?    DENY
  modify ACL for B?      DENY
  read A permitted docs? ALLOW only within job scope
```

Measure both API responses and **DB/object/provider side effects**, not just `403`. A `SELECT` query touching B whose results get filtered out before responding still poses log/cache/side-channel risks.

## 9. Credentials: Shrinking Blast Radius via Scope, Lifetime, and Revocation

### 9.1. Shared Secrets Are a Dangerous Coupling

If five services share one secret:

- Compromising one service exposes the privileges of all five.
- Individual services cannot rotate independently.
- Audits cannot distinguish the real acting service.
- Secrets end up duplicated in CI, tickets, env files, and local dev.
- During an incident, revocation causes a broad outage.

### 9.2. Credential Separation Roadmap

```text
1. Inventory secret -> consumers -> permissions -> owner.
2. Identify where services can receive short-lived workload identities.
3. Provision separate new identities per workload/environment.
4. Grant minimal resource permissions and verify effect.
5. Switch a canary consumer to the new identity.
6. Negative test old/new scopes.
7. Migrate remaining consumers with telemetry.
8. Revoke old shared credential once zero consumers remain.
9. Remove old secret from configs, CI, and vault aliases.
```

### 9.3. Do Not Create New Secrets While Keeping Old Privileges

Replacing `SHARED_DB_ROOT` with three distinct secrets all holding root grants separates only **revocation**, without narrowing privileges. You must also separate **data/resource/action scopes**.

### 9.4. Workload Identity and Audience

A scoped token/grant should be validated:

```json
{
  "subject": "export-worker-prod",
  "audience": "export-data-api",
  "allowedActions": ["document.export.read"],
  "resourceScope": {
    "tenantRef": "tenant-17",
    "projectRef": "project-91"
  },
  "grantRef": "job-grant-901",
  "expiresAt": "2026-12-03T05:00:00Z"
}
```

This is an **illustrative contract, not a valid JWT/credential**. Never trust JSON self-written by a worker; tokens require a trusted issuer, signature/audience verification, expiration, scope/revocation, and policy/approval binding.

### 9.5. Rotation Must Be Operationally Feasible

A "best practice" rotating secrets hourly backfires if legacy connection pools cannot refresh, causing outages and forcing teams to disable expiration. Design:

- Dual-credential transitions if the provider supports them.
- Short-lived identities from trusted sources.
- **Bounded** grace windows with telemetry/owners.
- Incident kill switches to revoke old credentials.
- Distinguishing rotation success from consumers actually stopping use of the old key.

### 9.6. Do Not Log or Scan Secrets in Ways That Expose Them Further

Inventories should record references/fingerprints/owners, **never writing plaintext secrets into Markdown, CI logs, or tickets**. Rotation checks must not print tokens just to "verify the new key is active."

## 10. IAM and Cloud Control Plane: Separating Runtime from Architecture-Changing Rights

### 10.1. Control Planes Can Widen Blast Radius Beyond the Data Plane

An application token holding `iam:PassRole`, bucket policy edits, KMS grants, or deployment config rights can escalate its own privileges. Restricting SQL is insufficient if a compromised app can rewrite infrastructure policies.

### 10.2. Grouping Privileges by Trust Plane

| Plane/Actor | Needed Privileges | Privileges to Remove from Runtime |
| --- | --- | --- |
| API runtime | Read/write permitted business resources | IAM policies, backups, signing keys |
| Export worker | Job-scoped read / output write | Global object storage / KMS decrypt all |
| CI validation | Build/test reading source | Deploy prod, read customer secrets |
| Release deployer | Promote approved artifacts | Altering signing trust/approval policies |
| Schema migration | Time-bounded DDL | Accessing all secrets/backups unnecessarily |
| Backup writer | Create backups within vault policy | Arbitrary decrypt/restore/delete |
| Restore operator | Restore to isolated approved target | Arbitrary plaintext export externally |
| Audit reviewer | Read evidence within scope | Modify/delete evidence |
| Key administrator | Manage key lifecycles | Reading all PII by default |

### 10.3. Verify the True Boundary

In cloud IAM, a policy saying `Deny S3:GetObject` may not reflect full effective permissions across bucket policies, role trusts, cross-account access, or admin roles. Evaluate **the combined effect of identity policies, resource policies, conditions, role inheritance, environment trust, and `AssumeRole` paths**.

### 10.4. Break-Glass and Privilege Escalation

An emergency admin role may be necessary during DR, provided it:

- Ties to a case/incident and verified actor.
- Has action/resource/account scope.
- Is JIT and time-limited, with no self-renewal.
- Has authority/approval or post-review per policy.
- Is independently audited and alerts on use.
- Cannot disable auditing/retention or delete evidence when policy forbids it.

A **permanent shared root account** is never an acceptable substitute for a break-glass workflow.

### 10.5. Split CI into Two Boundaries

```text
Untrusted PR/build:
  read-only source + ephemeral runner
  no production secrets/deploy permissions

Protected release:
  reviewed source commit
  verified build artifact digest
  scoped signing and deploy identity
  environment approval / admission policy
```

A compromised dependency install script in a PR build must never be able to take over production. This is often a **high-value blast radius reduction** requiring zero application rewrite.

## 11. Network Segmentation and Egress: Cutting Edges in the Attack Graph

### 11.1. Network Reachability Is Not Authorization

If an export worker does not need to reach KMS signing keys or the identity admin service, network policies can block those paths. Still, a compromised workload can abuse **endpoints it is allowed to reach**, so IAM/resource scopes remain necessary at destinations.

### 11.2. Policy Aligned with Actual Data Flows

```text
export-worker:
  allow -> export-data-api : authenticated mTLS/TLS as appropriate
  allow -> scoped object storage endpoint
  allow -> approved telemetry sink
  deny  -> identity-admin API
  deny  -> backup restore control plane
  deny  -> arbitrary internet destinations
```

This is a policy concept, not Kubernetes NetworkPolicy syntax. Reality also involves DNS, cloud metadata endpoints, sidecars, node-level/host-network bypasses, and provider-specific egress behaviors.

### 11.3. Prioritize Outbound Paths

Do not restrict only inbound traffic. A service hit by SSRF can push data to external endpoints if outbound is wide open. Egress policies combined with data-level grants limit **exfiltration** even when some code paths are compromised.

### 11.4. Beware Shared Infrastructure

A shared proxy/egress gateway can become a privilege-concentration point if it uses wildcard credentials on behalf of callers. Protect client identity, destination allowlists, TLS verification, log minimization, and failure behavior.

### 11.5. Roll Out via Observe → Enforce

1. Collect classified permitted flows (without logging raw PII).
2. Identify business dependencies and critical destinations.
3. Apply policies in staging/canary.
4. Verify legitimate flows are allowed and prohibited flows are denied.
5. Discover shadow/legacy paths still relying on wildcard egress.
6. Enforce progressively with rollbacks that never open the entire network.

Do not flip from allow-all to deny-all in production in a single step before knowing real traffic; equally, do not stay "observe-only" indefinitely once high-risk paths are known.

## 12. Queues, Background Jobs, and Execution-Time Authorization

### 12.1. An Enqueued Command Does Not Stay Valid Forever

Legacy queue messages sometimes carry:

```json
{
  "tenantId": "tenant-17",
  "isAdmin": true,
  "approved": true,
  "exportAll": true
}
```

If workers trust these fields, a compromised producer or replayed message can bypass authorization. Messages do not prove principal/authority on their own.

### 12.2. Job Grants Must Be Scoped

An appropriate design:

```text
Verified API actor
  -> function/resource AuthZ + quota
  -> persist canonical export intent
  -> issue/record bounded job grant
  -> transactional job/outbox
  -> worker claims authenticated job
  -> revalidate grant/action/tenant/resource at execution
  -> scoped storage write and audit
```

### 12.3. TypeScript Pseudocode

```ts
async function executeExport(jobId: string): Promise<void> {
  const worker = workloadIdentity.requireVerified();
  const job = await jobStore.claimForWorker(worker, jobId);

  await jobGrantAuthority.requireCurrent({
    grantRef: job.grantRef,
    workload: worker,
    action: "document.export",
    tenantRef: job.tenantRef,
    resourceScopeDigest: job.scopeDigest
  });

  const rows = await exportReader.readOnlyWithinScope({
    tenantRef: job.tenantRef,
    verifiedScopeRef: job.scopeRef
  });

  await scopedObjectStorage.writeEncrypted({
    tenantRef: job.tenantRef,
    exportId: job.id,
    rows
  });
  await jobStore.markCompletedAndAudit(job.id);
}
```

**This is pseudocode.** Production requires privacy/data classification rules, transactions/outboxes, idempotency, TTLs, worker crash handling, cancellation, races with revocation, audit delivery semantics, and scoped data-layer IAM. Never treat `jobStore.markCompletedAndAudit` as atomic with object storage merely because they sit in the same function.

### 12.4. Duplicates and Replays

- Queues typically provide **at-least-once delivery** or can redeliver.
- Timeouts after side effects can cause duplicates.
- Grants may expire while sitting in a backlog.
- Workers may retry after principal revocation.

Use stable command identities, atomic claim/idempotency ledgers, provider reconciliation, and execution-time policies. Never treat `exactlyOnce=true` in config as proof of single business execution.

### 12.5. Separating Queues by Risk and Tenant

Sharing one pool between low-risk emails and sensitive exports lets job cost/DoS degrade the entire service. Depending on scale:

- Separate workloads/queues by data class and action/cost.
- Enforce per-tenant concurrency/quotas.
- Bound retry budgets and DLQ retention.
- Use scoped worker identities.
- Provide audited manual replay tools with grant validation.

**Splitting queues is insufficient** if the worker consumer group still holds a global database owner role or infinite retries.

## 13. Bulkheads, Quotas, and Resilience: Availability Blast Radius

### 13.1. Blast Radius Is Not Only Data Breaches

One tenant submitting 30,000 heavy exports can:

- Exhaust DB connections.
- Back up queues for other tenants.
- Spike object storage/CPU costs.
- Propagate timeouts into billing/authentication.
- Force operations to disable resource limits/circuit checks during an incident.

### 13.2. Bulkheads and Quotas by Meaningful Units

```text
Per-tenant export budget:
  max concurrent jobs
  max bytes/documents processed
  bounded job execution time
  queue age limit
  rate by authenticated principal + tenant + action

Shared infrastructure:
  per-pool connection limits
  reserve capacity for critical auth/billing
  admission when overloaded
  controlled DLQ retries
```

### 13.3. Insufficient or Flawed Controls

- Rate limiting only by IP, easily bypassed using multiple IPs.
- Premium tenants bypassing all quotas via a client-declared flag.
- Unbounded queue memory creating internal DoS.
- Retry storms against already-overloaded dependencies.
- Circuit breakers opening and falling back to full AuthZ bypass.
- Backups and audits sharing a disk pool with exports, losing recovery/evidence when full.

### 13.4. Protecting Critical Functions

Separate pools, concurrency, and DB credentials for functions that must not disrupt one another:

| Workload | Containment Target |
| --- | --- |
| Login/AuthN | Never starved by exports/reports |
| Payment settlement | Unaffected by analytics retry storms |
| Bulk export | Cannot exhaust DB connections and object quotas |
| Security audit | Dedicated ingestion budget/retention |
| Backup/restore | Cannot be deleted/overloaded by application runtime |

### 13.5. Availability Optimization Must Preserve Security Invariants

When a quota store or PDP is unavailable, never turn quotas unlimited or switch sensitive exports to `ALLOW`. You may use an **approved bounded local fallback** by action class or defer operations. Define and test failure policies beforehand.

## 14. Caches, Replicas, and Search: Blast Radius of Data Copies

### 14.1. Every Added Copy Is Another Boundary

Legacy systems may serve data from:

- Database read replicas.
- Redis/shared caches.
- CDNs/public object caches.
- Full-text search.
- Analytics warehouses.
- Browser offline storage.
- Support-generated exports.

Restricting only the primary DB role does not guarantee these copies stay within the same tenant/ACL scope. A cache token may grant **read access across the entire session or key-value namespace**, even after app DB queries are refactored.

### 14.2. Cache Keys Must Prevent Cross-Tenant Leakage

Anti-example:

```ts
// INSECURE: key lacks actor/tenant/authorization scope.
const key = "contract:" + contractId;
const cached = await cache.get(key);
if (cached) return cached;
```

An improvement:

```ts
// Pseudocode. verifiedTenant/actor are never taken from raw request headers.
const key = cacheKey({
  tenantRef: verifiedTenant.id,
  actorRef: verifiedActor.id,
  contractRef: verifiedContract.id,
  policyVersion: activePolicy.version,
  aclVersion: verifiedContract.aclVersion
});
```

**Full key context does not replace AuthZ**: access must still be checked at the right point before returning data, especially when revocation must take effect immediately or resource ownership changes.

### 14.3. Authorization Decision Caches

Caching `ALLOW` reduces latency yet creates a **stale privilege** window after revocation. Before adopting it, establish:

- Which paths can update/revoke privileges?
- Are there ACL versions/invalidations from a trusted source?
- What maximum TTL is acceptable to the business?
- During a policy service outage, which operations may use cached `ALLOW`?
- Does the cache partition by principal, tenant, action, resource, context, and policy version?

For admin grants, bulk exports, or backup decryption, **do not cache `ALLOW` long-term** when policy requires execution-near authorization.

### 14.4. CDNs and Signed URLs

An externally shared signed URL acts as a bearer capability to read data. If its TTL is long or public caches ignore tenants, revoking app permissions does not immediately revoke the link. Design short-lived/scope-bound URLs, object ACL/storage policies, and revocation behaviors aligned with data classification.

### 14.5. Read Replicas and Stale ACLs

An API checking ACLs on a lagging replica before returning sensitive data may act on stale permissions. Depending on risk, consult primary/revocation authorities, version tokens, or consistency guarantees at the data boundary—never "solve" it by extending cache TTLs indefinitely.

### 14.6. Derived Copies Have Independent Lifecycles

A user deleted from production may persist in search, analytics, exports, and backups. Shrinking privacy blast radius requires inventories, retention policies, delete/correction propagation, and restore reconciliation—not just a single `DELETE FROM users`.

## 15. Logs, Audit, and Observability: Seeing Incidents Without Building a New PII Store

### 15.1. Legacy Logs Often Have Two Opposite Problems

1. **Missing evidence:** impossible to tell who performed a sensitive action.
2. **Excessive raw data:** request bodies, access tokens, user PII, signed URLs, and SQL dumps written to logs readable by many people.

Both widen blast radius. A compromised log reader can extract every tenant's data if logs store plaintext, while an attacker editing/deleting logs delays detection.

### 15.2. Auditing Decisions and Business Outcomes

```json
{
  "eventType": "document.export.executed",
  "actorRef": "user-91",
  "executorRef": "export-worker-prod",
  "tenantRef": "tenant-17",
  "action": "document.export",
  "resourceScopeRef": "project-5",
  "grantRef": "job-grant-901",
  "policyVersion": "policy-v43",
  "enforcement": "ALLOW",
  "outcome": "COMPLETED",
  "caseRef": "export-job-901",
  "occurredAt": "2026-12-03T04:00:00Z"
}
```

**Illustrative schema.** The audit sink must have its own trust boundary; `enforcement` and `outcome` fields are emitted by the verified authority/executor, never trusted from client declarations. Never log raw documents/bodies, tokens, or signed download links.

### 15.3. Distinguishing Request, Decision, and Side Effect

```text
REQUEST_RECEIVED
  -> AUTHENTICATED
  -> POLICY_DENIED / POLICY_PERMITTED
  -> EXECUTION_STARTED
  -> EXECUTION_COMPLETED / FAILED / UNKNOWN
  -> AUDIT_RECEIPT / RECONCILIATION
```

An `HTTP 403` log **is insufficient** to prove the DB was not updated before returning 403. Tests must observe **actual business effects**, provider calls, job creations, and storage operations.

### 15.4. Independent Audit Boundary

If the application holds `DELETE` on an audit table in the same DB, an attacker can manipulate data and cover their tracks. Shrink blast radius by:

- Letting the app only append via a protected API/identity.
- Separating audit storage/account/key ownership when risk requires.
- Using restricted reader roles and tamper-evident evidence.
- Enforcing dedicated retention/minimization for audits.
- Alerting on anomalous event rates, correlation gaps, or missing heartbeats.

### 15.5. Audit Sinks Also Carry Availability Risk

Where auditing is mandatory for privileged operations, an unavailable sink requires a **durable intent/receipt** or blocking the operation per failure policy. Never silently disable auditing to protect SLOs, nor retry logs unboundedly until the service exhausts memory.

### 15.6. Metrics for Measuring Blast Radius Reduction

Track:

- Access attempts by workloads outside expected datasets.
- Anomalous cross-tenant DENY/ALLOW rates.
- Newly granted wildcard permissions.
- Shared credentials still active post-migration.
- Unusual egress or KMS decrypt scopes.
- Backup deletion/restore attempts.
- Missing audit events and privilege-grant drift.
- Time-to-detect, time-to-revoke, and containment verification.

## 16. Backups, Key Custody, and Recovery: Protecting Self-Rescue Capability

### 16.1. The Recovery Plane Is a Critical Target

An attacker compromising application runtime who can **delete primary data, the backup vault, and KMS keys** turns a single-service breach into a catastrophic availability event. Restricting recovery-plane privileges often yields high security ROI.

### 16.2. Separating Roles

```text
application runtime:
  no delete/restore backup
  no change backup retention
  no manage backup encryption keys

backup writer:
  create scoped backup in approved vault
  no arbitrary decrypt/export/delete

restore operator:
  JIT, approval, incident ID, isolated recovery target
  scoped KMS permissions and audit

backup lifecycle:
  delete expired objects according to retention/hold policy
  separate authority from app credentials
```

### 16.3. Immutable Backups Have Conditions

WORM/object lock protects recovery for a window, however:

- Retention should not automatically be infinite.
- Understand exact provider semantics and admin bypass modes.
- Deleting keys can render ciphertext unrestorable.
- Replicas/old object versions must stay in inventory.
- Restoring old snapshots can resurrect revoked roles or deleted PII.

**Immutability does not automatically prove privacy, integrity, recoverability, or key safety.**

### 16.4. Separating Sensitive Data by Class/Tenant

Per-class/tenant keys or data segmentation reduce a KMS grant's blast radius. Yet if DB WALs/backups interleave multiple tenants, a shared key may still be required for recovery. Design around the actual data model rather than claiming "per-tenant keys" while every backup still decrypts with a global key.

### 16.5. Restore Tests Must Verify Security State

```text
Selected verified backup
  -> restore into isolated sandbox
  -> reapply current privacy deletions/restrictions
  -> revoke stale sessions/roles/credentials
  -> verify tenant/resource scoping
  -> verify integrity and recovery objective
  -> approved promotion or cleanup test copy
```

If the privacy ledger disappears when restoring an old snapshot, maintain an independent authority or reconstructable source. Never promote sensitive data without knowing current policy-mandated deletions and revocations.

### 16.6. Incident Simulation

Test in an authorized environment:

- Can a compromised API token delete backups? **No**.
- Can a compromised export worker use KMS to decrypt backups? **No**.
- Can the backup writer alter legal holds? **No**.
- Can the DR role restore into an arbitrary external account? **No**.
- If one region is lost, do needed backups/keys/ledgers remain? **Yes, per approved RPO/RTO**.

## 17. Refactoring Authorization Without Creating an "Easy-to-Bypass Central Gate"

### 17.1. A Central PDP Does Not Replace Final PEPs

When consolidating policies into a new service, teams often accidentally create:

```text
Gateway checks role
  -> downstream trusts Gateway

CLI/queue/worker
  -> direct DB mutation
  -> no policy check
```

To shrink blast radius, place **PEPs at actual domain/resource boundaries** or data boundaries, including direct internal paths.

### 17.2. Versioned Policies Without Improper Caching

A central PDP or local bundle aids consistency when:

- Verified principals, resource attributes, and actions come from trusted sources.
- Policy versions/migrations are explicit.
- TTL and revocation semantics are defined.
- Failure state `INDETERMINATE` stays distinct from `PERMIT`.
- Security decisions and final business outcomes are audited.

### 17.3. Fail Securely When the PDP Is Unavailable

```ts
// INSECURE:
async function authorize(req: Request) {
  try {
    return await policyClient.check(req);
  } catch {
    return {allowed: true};  // Exposes privileged operations.
  }
}
```

Conceptual pattern:

```ts
async function requireAuthorization(input: VerifiedPolicyInput) {
  const decision = await policyClient.evaluate(input)
    .catch(() => ({kind: "INDETERMINATE"} as const));
  if (decision.kind !== "PERMIT") throw new AuthorizationDeniedError();
  await obligationGuard.requireSatisfied(decision, input);
}
```

This is pseudocode; production needs authenticated PDP responses, deadlines, audit/failure semantics, atomicity/TOCTOU handling, and **no side effects before the final check**.

### 17.4. Policy Migration via Shadow Evaluation

```text
Legacy policy v1 (effective): PERMIT
New policy v2 (shadow)    : DENY
Observation               : DIVERGENCE
```

Shadow policies do not enforce. Analyze divergences using test fixtures and business owners, then shift actions one by one to v2 via canary. Never let users pick an easier policy version via a header.

### 17.5. Separating Decision and Enforcement Responsibility

The policy service renders decisions; the API/worker/DB boundary must:

- Block unauthorized actions.
- Enforce obligations (approval/MFA/limits).
- Protect resource owner/tenant/current state.
- Record evidence and side effects.

A logged `DENY` followed by a DB update is still a **bypass**, no matter how accurate the policy engine is.

## 18. Least Privilege for Admins and Support: Insider Risk Containment

### 18.1. Helpdesk Is a Privileged Path

Legacy support scripts frequently feature:

- A shared `support-admin` credential.
- Full DB or object storage access to handle tickets.
- Impersonation lacking case IDs, TTLs, or audits.
- Self-granting roles without SoD.
- Ability to reset MFA on any account.

This is a trust boundary requiring control, not merely an "internal tool."

### 18.2. Replace Shared Accounts with Named Sessions

```text
Verified support agent
  -> ticket/case ID
  -> scoped approved action/resource
  -> short-lived support session
  -> strongly logged impersonation purpose
  -> protected execution + audit
  -> automatic expiry/review
```

Do not let support "become the real user" in a way that prevents audits from distinguishing the acting staff member from the represented user. Sensitive operations like key exports, money transfers, or admin role grants may require additional restrictions.

### 18.3. Just-In-Time Access Requests Instead of Permanent Admin

An employee who only needs to export two reports should not receive `tenant-superadmin` for 30 days. Provide a scoped access-request flow capturing actor, tenant, resource, purpose, approver, expiry, and revocation. Eliminate grants lingering past task completion.

### 18.4. MFA Fatigue Is Also a Blast-Radius Issue

If approvals/MFA are overly burdensome, staff may seek shared accounts or support bypasses, widening blast radius. Design risk-based step-up, accessible recovery with proofing/auditing, and legitimate escalation paths. **Human factors do not replace enforcement**, yet determine whether controls remain intact in practice.

### 18.5. Restoring Access During Incidents

Break-glass may be needed if the IdP/PDP fails, so design it ahead of time:

- Sufficiently assured accounts/identities.
- Incident scope and action-based permissions.
- Automatically revoking TTLs.
- Appropriate immutable/tamper-evident auditing.
- Independent post-review.
- Hard constraints that cannot be overridden (when policy mandates).

Never store a shared root password in a runbook readable by any employee.

## 19. CI/CD and Dependency Supply Chain: Stopping "One Build" from Owning "All Prod"

### 19.1. Separating Source and Deployment Boundaries

A legacy CI job might:

```text
checkout untrusted PR
  -> npm install / Gradle plugin
  -> run tests
  -> use production cloud key
  -> deploy image :latest
```

A compromised package or PR script can capture release credentials. Shrink blast radius by **separating identities and runtime isolation** before replacing the entire build system.

### 19.2. Build Identity Differs from Deploy Identity

| Job | Reasonable Privileges | Never Grant |
| --- | --- | --- |
| PR validation | Read source, sandboxed build/test | Prod DB/KMS/secrets/deploy |
| Dependency intake | Download artifacts from trusted registries | Arbitrary publish/deploy |
| Protected release build | Build exact approved source/lock | Alter policy/signing trust |
| Artifact signer | Sign known digest per approved workflow | Read all customer data |
| Deploy controller | Promote verified digest | Run arbitrary source installers |

### 19.3. Pinning Artifacts

Lockfiles/exact dependency versions, trusted registry routing, verified digests, and protected CI actions curb artifact drift. However, **pinning does not prove code is benign**; runtime privileges and build sandboxes remain necessary.

### 19.4. Promote One Artifact Instead of Rebuilding

```text
Build source + locked dependencies -> Artifact digest D
  -> security tests and SBOM/provenance for D
  -> staging D
  -> canary D
  -> production D
```

If production rebuilds and pulls fresh dependencies into D2, you cannot borrow test evidence from D. Admission policies must block unapproved artifacts/versions.

### 19.5. Do Not Break Rollback

Preserve known-good artifact digests, policy versions, and compatibility requirements. On rollback, account for old vulnerabilities, DB migrations, and user state; never "recover fast" by setting `skipAuthorization=true`.

## 20. Architecture Choices: Microservices, Modular Monolith, Mesh, Segmentation

### 20.1. Do Not Fix "Shared DB Root" by "Adding 20 Services"

If every new service still holds DB root, broad KMS grants, and unrestricted networking, **effective privileges have not changed**. Complexity and privileged endpoint count have only grown.

### 20.2. When a Modular Monolith Fits

- Domain boundaries can be clearly defined inside one codebase.
- Business transactions mostly span a single DB.
- The team is small or lacks mature distributed operations.
- Worker/DB roles can be separated and typed repositories enforced.
- RPO/RTO/scale are met without split deployments.

### 20.3. When Extracting Services Genuinely Reduces Blast Radius

- A domain holds highly sensitive data/keys needing separate IAM/accounts.
- Workloads require independent CPU/network isolation.
- Incidents require quarantining one service without affecting the rest.
- Data stores/credentials can **actually be separated**.
- Team ownership, tracing, auth delegation, and DR maturity exist.

### 20.4. Service Mesh Helps Yet Does Not Replace Resource Checks

mTLS/workload identity, traffic policies, and observability help multi-service setups. Still:

- mTLS authenticates workloads, not end-user ACLs.
- Mesh control planes carry failure and certificate rotation risks.
- Direct-to-DB/CLI/queue paths can bypass network proxies.
- A shared compromised issuer/CA creates common-mode failure.

Adopt a mesh based on threat and workload maturity; never treat sidecar counts as a blast-radius metric.

### 20.5. Never Split a "Security Service" into an Unbounded Grant Point

A `decryptAny(tenant)` service or "central admin API" holding wildcard keys can **concentrate blast radius**. Enforce scope, identity, approval, purpose, time, audits, and per-resource constraints.

### 20.6. Concluding Topology Choices

Compare **before/after attack-path graphs**, data-plane privileges, failure coupling, cost/SLO, and testability. A new topology succeeds if it *genuinely cuts dangerous edges*, not because a codebase gained more folders or repositories.

## 21. Fail-Secure Design During Legacy Refactoring

### 21.1. Common Mistakes During Transition

| Incident | Anti-Pattern | Controlled Behavior |
| --- | --- | --- |
| Identity provider outage | Use shared admin token | Block privileged actions, approved emergency path |
| Policy service timeout | `catch -> ALLOW` | Deny/defer or bounded valid capability |
| KMS unavailable | Write plaintext export to disk | Halt sensitive output, alert |
| New DB role missing grant | Temporarily switch to root | Fix scoped grant, controlled rollback |
| Queue backlog | Disable job grants because processing slowed | Add capacity/quotas, clear grant semantics |
| Network deny breaks partner callback | Open outbound to entire internet | Time-bounded approved destination exception |
| Audit collector down | Turn off privileged logging | Durable audit intent or block per policy |
| Canary error metrics missing | Assume "0 errors" and promote | Incomplete evidence, hold canary |
| Restore old snapshot | Reuse old users/admin grants | Isolated restore + current privacy/security replay |
| Emergency rollback | Deploy unverified image/tag | Known-good digest/policy, review residual risk |

### 21.2. Fail Secure Does Not Always Mean Returning 403

For a sensitive export, fail secure may mean **PENDING** until policy/approval can be evaluated. For a payment already sent to a provider, the state may be **UNKNOWN_OUTCOME** requiring reconciliation, not blind retry. For a public static asset, a bounded cache may be appropriate.

### 21.3. Separating Technical Errors from Policy Decisions

```text
PERMIT: policy allows and all obligations checked.
DENY: policy denies.
NOT_APPLICABLE: no matching permit rule exists.
INDETERMINATE: missing data / untrustworthy decision.
UNKNOWN_EFFECT: external side effect may have occurred.
```

A simple boolean `allowed=false` hides states requiring distinct responses. Never turn `INDETERMINATE` into a privileged `PERMIT` just to boost success rates.

### 21.4. Recovery Must Not Widen Privileges

"SRE runbooks" need recovery paths for control planes with least privilege, case IDs, TTLs, and audits. Never use recovery as an excuse to disable tenant isolation, auditing, or hard constraints unless policy explicitly defines authorized exceptions.

### 21.5. Designing Around Failure Dependencies

If every workload requires a remote PDP/KMS/IdP and all three reside in the same cluster/account wiped out during an incident, recoverability suffers. You may need **independent recovery domains, protected manifests/keys, bounded offline capabilities, and drills**. Remember that backups of security state are also sensitive and require separate privileges.

## 22. Choosing Refactor Boundaries: Cut Privileges Before Cutting Code

### 22.1. A Valuable Sequence

```text
Business operation
  -> identify authoritative policy/resource state
  -> define permitted workload actions
  -> restrict data/secret/network scope
  -> verify with direct negative tests
  -> extract module/process if necessary
  -> retire old privileged path
```

Splitting processes before bounding privileges saddles the team with distributed failure modes without shrinking blast radius.

### 22.2. Strangler by High-Risk Capability

Instead of replacing the entire monolith, select **document export**:

```mermaid
flowchart TD
    USER["Verified user"]
    API["Legacy API facade"]
    OLD["Old export implementation"]
    NEW["Scoped export command handler"]
    POLICY["Resource + action PEP"]
    QUEUE[("Durable job/outbox")]
    WORK["Isolated export worker"]
    DB[("Tenant-scoped data")]
    OBJECT[("Scoped output")]
    AUDIT[("Protected audit")]

    USER --> API
    API -. "retired after migration" .-> OLD
    API --> NEW
    NEW --> POLICY
    POLICY --> QUEUE
    QUEUE --> WORK
    WORK --> DB
    WORK --> OBJECT
    NEW -. "request decision" .-> AUDIT
    WORK -. "execution outcome" .-> AUDIT
```

Splitting by **business capability** allows thorough checking of admission, execution, data egress, and audit, rather than randomly moving SQL files into a microservice.

### 22.3. Anti-Corruption Layer for Legacy Requests

An adapter can translate old requests into new domain commands:

```ts
type LegacyExportRequest = {
  project_id: string;
  tenant_id: string;  // caller-controlled, untrusted
  export_all?: boolean;
};

async function legacyExportAdapter(
  verifiedActor: VerifiedPrincipal,
  legacy: LegacyExportRequest
) {
  const project = await projects.findAuthoritative(legacy.project_id);
  if (!project) throw new NotFoundError();

  return await exportUseCase.create({
    actor: verifiedActor,
    projectRef: project.id,
    // tenant is derived from project, NOT trusted request tenant_id
    tenantRef: project.tenantRef,
    requestedScope: legacy.export_all
      ? "ALL_PERMITTED_DOCUMENTS"
      : "DEFAULT_PERMITTED_SCOPE"
  });
}
```

**Pseudocode:** The adapter must not authorize `export_all` on its own; the domain use case must validate actual ACLs, quotas, approvals, and data classifications. If REST v2 calls the domain handler while legacy REST v1 hits the DB directly, migration **has not succeeded**.

### 22.4. Defining One Authoritative Path

For every sensitive action:

- One **authoritative admission policy** or consistent policy contract.
- A final PEP before side effects.
- Clear typed commands/intents.
- Business invariants tested across all entry points.
- Audit correlation.
- No weaker "trusted internal" shortcuts.

### 22.5. What If the Old Path Cannot Be Retired Yet?

You can apply:

- Network/firewall rules blocking old endpoints from untrusted networks.
- Restricted DB roles for the old handler.
- Proxy/adapter enforcing calls to shared domain authorization.
- Feature flags selecting behavior per tenant/cohort under a shared security policy.
- Audits/alerts on every old-path usage.
- Owner and deadline for retirement.

**Feature flags are not security boundaries** if an unauthorized actor can toggle a bypass.

## 23. Data Migrations Without Expanding Access Scope

### 23.1. Data Migration Is a Privileged Operation

Migration scripts often require broad privileges. If those credentials remain in application environments post-migration, any runtime compromise inherits them.

Therefore:

1. Separate migration identities from runtime.
2. Scope by schema/table/tenant batch when feasible.
3. Enforce protected reviews and provenance for scripts/artifacts.
4. Use time-bounded permissions/JIT.
5. Maintain backup/recovery and data validation plans.
6. Audit and revoke after migration.

### 23.2. Expand-Contract Pattern

```text
EXPAND:
  add new tables/columns/constraints while keeping old APIs compatible

MIGRATE:
  backfill bounded batches with verified tenant scope
  validate counts/integrity and access policies

SWITCH:
  route selected operations to new guarded path
  monitor outcomes and policy divergences

CONTRACT:
  remove old schema/path/credentials after verification
```

Never treat **contract** as merely dropping columns: also delete old permissions, background jobs, shared tokens, bypass routes, and policy-governed copies.

### 23.3. Dual-Write Risk

During transition, writing simultaneously to two stores risks partial failures:

```text
Write old DB -> success
Write new DB -> failure
Return HTTP 500
Client retries -> duplicate or diverged state
```

Identify the authoritative store, consistency rules, idempotency, and reconciliation. Where possible, prefer **single-writer + CDC/outbox/verified backfill** over blind dual-writes, chosen to fit the specific platform.

### 23.4. Backfills Can Break Tenant Isolation

A script doing "for every user, update profile" over a root connection can inadvertently copy tenant A's data into tenant B. Require:

- Per-tenant batch boundaries, owners, and test fixtures.
- Validation of source/destination tenant references.
- Idempotent per-record/version checkpoints.
- Bounded concurrency and rate/quotas.
- Rollback/compensation on corrupt output.
- Detection of out-of-scope attempts via DB logs and privacy checks.

### 23.5. DB Rollback Does Not Undo External Side Effects

If a migration sent emails, granted permissions, or generated exports, rolling back the schema does not erase those effects. Plan recovery around real side effects, not just `git revert`.

### 23.6. Schema Compatibility and Least Privilege

If a legacy app still needs elevated privileges post-migration, you may need **temporary scoped compatibility views/stored procedures** with appropriate execution contexts—never indefinitely keeping a root role because "legacy clients haven't upgraded."

## 24. Prioritization Worksheet: Evaluating Changes with Evidence

### 24.1. Refactor Proposal Card

For each candidate, record:

```yaml
# Internal contract example, not self-enforcing config.
changeRef: risk-reduction-901
owner: platform-and-security
targetComponent: export-worker
footholdAssumption: worker-process-compromised
currentReach:
  tenants: all
  database: admin
  objectStorage: all-prefixes
  audit: mutable
targetReach:
  tenants: authorized-job-only
  database: scoped-read-only
  objectStorage: designated-export-prefix
  audit: append-only-identity
requiredInvariants:
  - cross-tenant-data-access-denied
  - no-role-management
  - no-backup-deletion
  - no-unapproved-external-egress
rollout:
  mode: staged
  failSafe: true
evidence:
  - direct-permission-negative-tests
  - canary-observability
  - rollback-readiness
```

Values are illustrative, not production measurements. "all → scoped" must be **verified via effective permissions, side effects, and runtime logs**.

### 24.2. Do Not Let Low-Cost Fixes Monopolize the Roadmap

An easy linter rule prevents new bugs, yet if the shared root DB role persists, critical risk remains. Balance the program across:

- **Quick containment:** block wildcard IAM, protect backups, revoke unused credentials.
- **Foundational:** tenant/AuthZ/domain boundaries and permission ownership.
- **Reliability/observability:** quotas, logging, safe recovery.
- **Structural:** extract data/services when genuine need and test coverage exist.

### 24.3. A Scoring Aid Is Not the Final Decision

A rubric may rate 1–5 across:

- Critical asset reach.
- Privilege breadth.
- Likelihood of foothold.
- Expected impact reduction.
- Feasibility/change risk.
- Evidence confidence.

**Never use a simple total score to override hard constraints** like "the app must never delete backups," or treat ordinal scales like physical measurements. Security owners must address severe flaws even when implementation cost is high.

### 24.4. Measuring an Experiment

Target example:

```text
Before:
  stolen export-worker credential can read all 120 test tenants
  and mutate user roles; can delete backup objects.

After:
  same credential can only access resources in approved job scope;
  role mutation and backup deletion are denied by DB/IAM.

Verification:
  tested with actual scoped workload identity in sandbox,
  negative probes across tenants,
  no side effects after denied calls,
  audit and runtime policy drift checks.
```

All numbers in this example are synthetic exercise data, not a claim that a real company has 120 tenants.

### 24.5. A Change Can Shrink One Blast Radius While Increasing Another Risk

Splitting a global DB role into 100 tenant-specific roles reduces confidentiality impact yet complicates IAM provisioning and rotation. If automation fails, a job may fail to recover cleanly. Choose granularity by threat/cost and build matching **automation, tests, and lifecycles**.

## 25. Rollout/Rollback: Security Refactoring Must Withstand Production Traffic

### 25.1. Deployment Sequence

```mermaid
stateDiagram-v2
    [*] --> INVENTORY: Identify real current privileges
    INVENTORY --> DESIGN: Target scopes and invariants
    DESIGN --> SHADOW: Policy/permission dry run
    SHADOW --> SANDBOX: Negative/positive tests
    SANDBOX --> CANARY: Small workload/tenant cohort
    CANARY --> GRADUAL: Metrics and evidence pass
    CANARY --> REVISE: False deny/compatibility issue
    REVISE --> SHADOW: Fix policy, not allow-all
    GRADUAL --> ENFORCED: Broad rollout
    ENFORCED --> RETIRE: Revoke legacy rights and routes
    RETIRE --> MONITOR: Drift and incident drills
    MONITOR --> [*]
```

### 25.2. Shadow Mode Is Not Enforcement

A service may log:

```text
legacyEffective: ALLOW
newPolicyShadow: DENY
wouldBlock: true
```

Users are still permitted at that moment; never treat the environment as enforced. Use shadow mode to discover legitimate flows needing migration while keeping **compensating controls and deadlines** so risk does not linger.

### 25.3. Canaries Must Cover the Right Cohort

When privileges split by tenant/service, canaries must include:

- Common low-risk operations.
- High-risk export/admin workflows via approved fixtures.
- Internal CLI/batch paths.
- Data with complex ACLs.
- Tenants with custom integrations.
- Cache/replica lag scenarios.

Do not check only endpoint health during canary; verify **accurate ALLOWs and accurate DENYs** per policy.

### 25.4. Rollbacks Must Not Reopen Legacy Privileges Indefinitely

If a new role lacks `SELECT` on a valid view, never "temporarily return the superuser credential" by default. Resolve via:

- Adding the minimal reviewed grant.
- Using a scoped compatibility view/procedure.
- Rolling back to an approved policy version with bounded window/owner.
- Temporarily deferring a high-risk feature if safer.
- Time-boxed emergency exceptions with approval and audit.

### 25.5. Dual Identity Cutover

To rotate from old to new credentials:

```text
T0: Old identity used by all consumers (high risk)
T1: New scoped identity created and validated
T2: First canary consumers switched to new
T3: Observability confirms no unexpected denies
T4: Remaining consumers migrated
T5: Old identity blocked/revoked
T6: Verify no clients use old; remove secrets and policies
```

From T1–T5, **old privileges still exist**, so blast radius has not yet fully shrunk. Minimize the dual-credential window and record owners/deadlines.

### 25.6. Safe Rollback Requires Data Awareness

Rolling back from a new export service to legacy code may have to handle:

- Already-enqueued job/outbox states.
- Duplicate jobs or provider effects.
- Output objects already written to storage.
- Changed data schemas.
- Obsolete old authz semantics.
- New approvals/grants incompatible with the old worker.

Target rollbacks must therefore be tested as a **business workflow**, not merely "redeploying the old image."

## 26. Architecture Fitness Functions: Stopping Blast Radius from Growing Back

### 26.1. Turning Guardrails into Automated Checks

Architecture fitness functions are recurring checks verifying that new changes do not break design properties:

```text
No runtime role can ALTER ROLE / DROP critical tables.
No low-risk worker can DecryptBackupKey.
No tenant service can list all customer object prefixes.
No public/worker route can bypass domain resource PEP.
No PR build can read production deploy secrets.
No sensitive action runs after grant expiry.
No privileged changes can disable independent audit.
No deployment uses unapproved artifact digest.
```

### 26.2. Static Linting Does Not Replace Integration Testing

A `no "SELECT *"` lint rule helps yet does not prove row-level security; a query listing explicit columns can still read all of tenant B. Verify **effective principals** and real side effects using sandbox tests.

### 26.3. Coverage by Attack Paths

A useful dashboard:

| Boundary | Required Proof |
| --- | --- |
| API resource access | Cross-tenant and unauthorized direct calls DENY |
| DB role | Cannot query/mutate outside declared scope |
| KMS | Wrong workload/audience decrypt DENY |
| Queue | Forged/stale/duplicate job cannot exceed scope |
| Storage | Prefix/tenant/list/delete policy enforced |
| Network | Forbidden egress and lateral paths denied |
| CI/deploy | Untrusted build cannot promote unapproved artifact |
| Backup | App/worker cannot delete/restore/archive outside role |
| Audit | Decision/outcome evidence cannot be rewritten by app |

### 26.4. Runtime Drift Monitoring

A passing CI test does not guarantee cloud IAM/policies won't drift later. Monitor:

- New wildcard grants.
- Unused/long-lived tokens.
- Expired policy exceptions.
- New pathways bypassing proxies/PEPs.
- Deployments running unexpected roles/image digests.
- Additional copies/replicas of sensitive data.
- Unmonitored privileged sessions.
- Certificate/key rotation failures.

### 26.5. Testing SLOs and Blast Radius Together

A control that shrinks privileges while timing out all requests is operationally unviable and invites out-of-band bypasses. Measure:

```text
security:
  denied cross-tenant effects
  denied admin/backups/egress attempts
  time-to-revoke compromised credential

availability:
  success rate legitimate operations
  p95/p99 latency
  queue lag and provider retry rate
  RPO/RTO of recovery

operability:
  false-deny and time-to-fix
  approval wait time
  policy drift and alerts
```

### 26.6. Evidence Must Bind to Exact Versions

"Negative tests passed on v1" does not prove v2 is secure. Bind evidence to commit, policy version, deployment artifact digest, and real workload roles. When migrating across policy versions, test compatibility and drift.

## 27. Negative Test Matrix: Assuming a Foothold Is Compromised

**Testing principle:** Run in authorized sandbox/test tenants with **real effective workload identities and permissions** wherever possible. Never create unauthorized access to real data, alter production IAM, or disable backups/audits to prove theory. Tests must assert **DENY + zero side effects + evidence**, not just HTTP status.

### 27.1. Accounts/Tenants and Data

| # | Scenario | Invariant / Expected Outcome |
| --- | --- | --- |
| 1 | Tenant A actor reads contract B via REST | DENY, no tenant B data read |
| 2 | Actor A calls GraphQL resolver bypassing REST | Domain/data PEP still blocks |
| 3 | Partner token A guesses resource ID B | Does not disclose B or existence outside policy |
| 4 | Authenticated internal service A calls out-of-scope resource B | Workload identity does not replace ACL |
| 5 | Actor self-asserts `X-Tenant-ID=B` | Verified tenant/resolver ignores untrusted claim |
| 6 | Actor self-asserts `isAdmin=true` | Permission engine ignores body |
| 7 | API AuthZ DENYs, yet DB query ran first | Side-effect/read evidence test catches it |
| 8 | Worker scoped to A reads tenant B DB directly | DB role/view/data PEP blocks |
| 9 | Export worker executes SQL `UPDATE user_roles` | DB permission denied |
| 10 | Read-only worker attempts `DROP TABLE` | Lacks DDL privilege |
| 11 | Cross-tenant object key guessed in bucket | Storage IAM/resource scope blocks |
| 12 | Worker invokes `ListAllObjects` on global bucket | Lacks global listing rights |
| 13 | Contract cache keys only on contract ID without tenant | Cache/PEP tests detect leakage |
| 14 | Search index returns B in A's results | Search/data scoping blocks |
| 15 | CDN signed URL used past revocation/TTL | Scoped URL expiry/revocation semantics hold |
| 16 | RLS policy relies on attacker-modifiable session variable | Threat test flags risk if attacker holds SQL execution |
| 17 | DB table owner/bypass role tries disabling RLS | Runtime role lacks bypass privileges |
| 18 | Stale replica ACL returns ALLOW after revocation | Consistency/expiry policy blocks |
| 19 | Export A includes B's metadata/attachments | Output verification FAILS |
| 20 | Tenant A injects tenantId B into backfill payload | Migration scope validation blocks |

### 27.2. Credentials, IAM, and Control Planes

| # | Scenario | Invariant / Expected Outcome |
| --- | --- | --- |
| 21 | Compromised export token uses KMS signing key | Wrong workload/audience DENY |
| 22 | App runtime tries modifying its own IAM grant | Control-plane policy blocks |
| 23 | App runtime tries altering backup retention | DENY |
| 24 | App runtime tries deleting backup object/version | DENY |
| 25 | Export worker tries decrypting platform-wide backups | Key policy DENY |
| 26 | Backup writer tries restoring to an external account | Scope/approval policy blocks |
| 27 | CI PR job tries reading production deploy token | Token absent, boundary isolated |
| 28 | PR install script tries using cloud account owner | Lacks corresponding identity/grant |
| 29 | Build job tries publishing production artifact | Protected release policy blocks |
| 30 | Deployer uses unverified image digest | Admission policy DENY |
| 31 | Old shared credential reused after cutover | Revoked and alerted |
| 32 | Expired token reused over cached connection | Enforcement DENY and telemetry |
| 33 | Out-of-scope cross-account role assumption | Trust/IAM conditions block |
| 34 | Workload identity A presents token for audience B | Audience validation DENY |
| 35 | Support agent uses shared admin account outside case | Denies non-named/unscoped privileged path |
| 36 | Support impersonation grants role to self | SoD/restriction blocks |
| 37 | Emergency grant used past TTL | Revocation and independent audit |
| 38 | Key admin tries decrypting user data directly | SoD/effective IAM test DENY |
| 39 | Worker changes destination region/bucket post-approval | Scoped target policy blocks |
| 40 | Admin tries disabling audit using business permissions | Independent control plane blocks/alerts |

### 27.3. Queues, Networks, and Operational Containment

| # | Scenario | Invariant / Expected Outcome |
| --- | --- | --- |
| 41 | Forged queue message `approved=true` | Trusted grant check DENY |
| 42 | Valid job enqueued, grant revoked before execution | Revalidation blocks per policy |
| 43 | Job with same command ID delivered twice | Single logical effect |
| 44 | Provider commits yet ACK times out | Reconciles without duplicate charge |
| 45 | DLQ replays job with stale scope/tenant | Rechecks grant version/expiry |
| 46 | Low-risk worker spawns 50,000 high-cost jobs | Quotas/concurrency block |
| 47 | Tenant A causes queue saturation | Critical tenant B/workload capacity protected |
| 48 | Retry storm when DB slows down | Bounded retries/backoff and load shedding |
| 49 | Compromised pod calls identity admin API | Network + IAM block |
| 50 | Worker sends data to arbitrary domain | Egress allowlist blocks/alerts |
| 51 | Direct DNS/IP bypasses egress proxy | Reachability tests detect |
| 52 | Host-network workload bypasses network policy | Platform-specific controls tested |
| 53 | Legacy CLI calls DB directly outside resource PEP | Shared domain/data controls block |
| 54 | Gateway AuthN works, legacy REST v1 drops resource check | Security regression FAILS |
| 55 | PDP outage, `catch` returns ALLOW | Denies/defers; zero side effects |
| 56 | Audit collector down, privileged change "succeeds" silently | Mandatory audit failure policy blocks or records durably |
| 57 | Log reader finds raw customer tokens | Redaction/classification checks FAIL |
| 58 | App tries modifying/deleting audit history | Independent permission DENY |
| 59 | Restore from old snapshot resurrects revoked admin | Security-state reconciliation gate blocks |
| 60 | Restore resurrects deleted PII | Privacy re-deletion gate blocks |

### 27.4. Migration, Rollout, and Governance

| # | Scenario | Invariant / Expected Outcome |
| --- | --- | --- |
| 61 | New policy PERMITs, legacy path DENYs same action | Shadow drift triaged; attacker cannot pick weaker path |
| 62 | Old policy ALLOWs, new DENYs while new is shadow-only | Not mistakenly recorded as enforced |
| 63 | Runtime actor toggles feature flag disabling AuthZ | Protected control-plane policy blocks |
| 64 | Policy v2 fails, rolls back to `ALLOW_ALL` | Rollback gate rejects |
| 65 | Schema migration backfills A into partition B | Tenant/data integrity tests FAIL |
| 66 | Dual-write old succeeds/new fails | Reconciliation detects rather than blind retry |
| 67 | Old DB root still accepted after new roles roll out | Legacy credential revocation alert |
| 68 | Canary metrics missing, team auto-promotes | Promotion gate rejects missing evidence |
| 69 | IAM permissions altered outside deploy pipeline | Drift alert/approval enforcement |
| 70 | Protected release artifact replaced by mutable tag | Admission enforces digest |
| 71 | New service "temporarily" reuses global cloud key | Architecture policy test flags it |
| 72 | New sensitive route skips domain PEP | Coverage/mutation test FAILS |
| 73 | New queue worker has wildcard object storage grant | Effective IAM tests FAIL |
| 74 | Migration cleanup forgets old admin CLI/API | Attack-path inventory/scan catches it |
| 75 | Role grants expire late due to permanent exceptions | TTL/owner review and revocation |

### 27.5. Distinguishing Fail Secure from Business Functionality

A secure system must not merely DENY everything. Test suites must **prove authorized users still complete legitimate tasks** within SLAs. If users routinely need bypasses to work, refactoring has failed operability.

### 27.6. Before-and-After Test on the Same Foothold

```text
Foothold: leaked export-worker credential in sandbox

Before:
  can read tenants A/B/C,
  can mutate identity roles,
  can list entire object bucket,
  can delete backup copies.

After:
  can read only approved export job scope,
  cannot mutate identity,
  cannot list outside designated prefix,
  cannot delete backup,
  cannot reach control-plane network paths.

Business path:
  authorized export succeeds within policy budget.
```

This is an **authorized threat simulation** in a sandbox. In production, use telemetry/policy verification that never causes real data to be accessed without authorization.

## 28. Positive Tests: Changes Must Not Break Valid Paths

1. Tenant A actor reads document A per ACL and receives the right data projection.
2. User A submits an export for a permitted project; admission records the canonical intent and grant.
3. Export worker writes output in prefix A with correct TTL and classification.
4. Tenant B continues handling logins/critical requests while tenant A creates an export backlog.
5. Report reader queries approved views without holding write grants.
6. Security admin performs a privileged change via an audited JIT approved workflow.
7. Support agent resolves a ticket within scope and loses access upon expiry.
8. New DB role/connection pool serves valid requests within acceptable SLOs.
9. Credential rotation transitions canary consumers and confirms the old credential stops being used.
10. Duplicate queue delivery triggers only one logical export/provider effect.
11. Terminating an affected worker leaves other workloads running within SLOs.
12. Network segmentation continues allowing needed KMS/service endpoints.
13. Backup controller creates verified backups while app runtime holds zero delete rights.
14. Valid restore in sandbox meets recovery objectives and privacy/security reconciliation.
15. CI PR builds run tests without production secrets.
16. Protected release deploys a reviewed/scanned/attested artifact digest.
17. New policy blocks unauthorized paths without false-denying legitimate resources.
18. App audits record final outcomes with principal/tenant/job scope without raw secrets.
19. Approved DR/break-glass workflow restores operations within scope/TTL bounds.
20. Legacy path is retired while legacy clients use a protected adapter enforcing the same security contract.

### 28.1. Why Positive Tests Matter for Containment

Overly tight new permissions can break billing/restores, pushing teams to restore root credentials in production. Positive tests and operational SLOs are **prerequisites for sustaining least privilege in practice**.

### 28.2. Verifying Scope via Outputs

An export returning 200 with a file does not prove it stayed in scope. Verify:

```text
requested tenant/project == approved grant scope
  == DB query/filter scope
  == produced object prefix
  == manifest content classification
  == signed URL recipient/expiry policy
```

### 28.3. Testing Real Privileges of New Principals

A unit test mocking `dbRole.canWrite=false` does not verify cloud/DB IAM. In sandboxes, use **actual test identities/roles** to invoke allowed and disallowed operations, verifying side effects and audits.

## 29. Fault Injection: Proving Containment Under Partial Failures

### 29.1. Critical Failure Points

```text
F1: API AuthN succeeds, but resource ACL lookup times out
F2: PDP returns INDETERMINATE
F3: Authorization PERMITs, ACL/revocation changes before DB commit
F4: New DB scoped role gets PERMISSION_DENIED on valid path
F5: Shared legacy credential still available to a shadow consumer
F6: New workload identity expires during long-running job
F7: Job queued successfully, enqueue ACK lost
F8: Queue delivers duplicate/reordered command
F9: Export worker creates file, response/outbox commit fails
F10: External provider commits charge, worker sees timeout
F11: Network deny blocks one approved dependency
F12: Network policy enforcer/controller unavailable
F13: Per-tenant quota store unavailable
F14: Cache ALLOW stale after owner revokes rights
F15: Audit collector receives event, durability ACK lost
F16: KMS grant revoked while backup restore runs
F17: Region outage affects DB and policy/backup authorities
F18: Canary policy deployment reaches half the instances
F19: Signing/deploy credential rotates while CI release executes
F20: Emergency JIT permission expires during migration
F21: Backfill script crashes after writing one of two datasets
F22: Legacy endpoint still accepts raw tenant header
F23: Metrics collector down so security alerts show zero
F24: Rollback to old image finds DB schema/data no longer compatible
```

### 29.2. Four Questions at Each Checkpoint

| Aspect | Verification |
| --- | --- |
| **Confidentiality/integrity** | Did any data, role, secret, or side effect exceed scope? |
| **Availability** | Do legitimate features have degraded behavior meeting SLOs? |
| **Reconciliation** | Do unknown/partial effects have explicit states and resolution paths? |
| **Evidence** | Are decisions, effective identities/policies, and actual outcomes auditable? |

### 29.3. Fault: Revocation After Permit

```mermaid
sequenceDiagram
    participant U as User
    participant API as API
    participant PDP as AuthZ authority
    participant DB as Database
    participant REV as Resource owner
    U->>API: Change document sharing
    API->>PDP: Check permission at version 7
    PDP-->>API: PERMIT
    REV->>DB: Revoke user's permission / version 8
    API->>DB: Commit change
    Note over API,DB: Without version/state check at commit, TOCTOU occurs
```

This can be handled via transactional conditional updates, version checks, scoped grant/ACL serialization, or mechanisms matching the consistency contract. Never assume "authorized once at Gateway" suffices for sensitive mutations.

### 29.4. Fault: Ambiguous Provider Outcome

```text
T0: Job grant valid
T1: Worker sends payment command with stable idempotency key K
T2: Provider applies effect
T3: ACK lost
T4: Worker crashes
T5: Restart/reconcile queries outcome using same business identity K
T6: Do not issue duplicate command with a new key
```

This is an **integrity blast radius** requirement: a network error must not create duplicate charges. Outboxes or queue retries alone do not solve this unless provider keys and consumer state follow an appropriate protocol.

### 29.5. Fault: Overly Tight IAM Permission Causes Outage

A new role `export_reader` lacks a required permission. Never automatically fall back to root credentials. Instead:

1. Move affected jobs to `PENDING`.
2. Identify the exact missing permission and evidence.
3. Grant **least privilege** in sandbox, run positive/negative tests.
4. Roll the reviewed permission version through canary.
5. If SLOs cannot be met, apply a feature-level fallback or authorized emergency policy.

Sustainable refactoring fixes **false denies** quickly without opening full privileges.

### 29.6. Fault: Network Partitions and Policy Authorities

If a central PDP becomes unavailable, check:

- Can low-risk reads use cached decisions with bounded TTL/policy validity?
- Do sensitive writes/role grants move to pending or deny?
- Do existing access tokens/grants carry clear scope/expiry limits?
- Can cross-region drift cause policy disagreement?
- Are independent recovery/bootstrap authorities sufficient to restore service?

Avoid a generic `failOpen=true` across all actions.

### 29.7. Simulated Compromise Drill

A containment drill can use a **test principal holding the exact permissions of a worker**, without actually exploiting the environment:

```text
Authorized sandbox exercise:
  assume export-worker identity compromised
  probe permitted / forbidden resources
  check IAM/KMS/network responses
  verify no cross-tenant state changes
  measure detection, revoke, recovery
  document unexplained access paths
```

Never run harmful actions in production or attempt unauthorized intrusions; the goal is testing the **security model within authorized test bounds**.

## 30. Integration Tests: Verifying Real Effects, Not Just Middleware

### 30.1. Cross-Tenant Resource Isolation Tests

```ts
describe("legacy containment after refactoring", () => {
  it("denies export job from tenant A reading tenant B", async () => {
    const identity = await fixtureScopedWorkerIdentity("tenant-A");
    const job = await fixtureExportJob({
      principal: identity,
      tenantRef: "tenant-B",
      projectRef: "project-B"
    });

    const beforeReads = await dbAudit.countReads("tenant-B");
    const beforeObjects = await objectAudit.countWrites("tenant-B");

    await expect(exportWorker.as(identity).execute(job.id))
      .rejects.toMatchObject({kind: "AUTHORIZATION_DENIED"});

    expect(await dbAudit.countReads("tenant-B")).toBe(beforeReads);
    expect(await objectAudit.countWrites("tenant-B")).toBe(beforeObjects);
  });

  it("cannot use export-worker credentials to change admin roles", async () => {
    const identity = await fixtureScopedWorkerIdentity("tenant-A");
    const before = await dbFixture.roleAssignmentsSnapshot();

    await expect(dbClient.as(identity).setAdminRole({
      subjectRef: "user-91",
      tenantRef: "tenant-A"
    })).rejects.toMatchObject({kind: "PERMISSION_DENIED"});

    expect(await dbFixture.roleAssignmentsSnapshot()).toEqual(before);
  });
});
```

**These are pseudocode tests**; fixtures and audit APIs are hypothetical. `countReads` is reliable only if auditing is thoroughly instrumented with correlation/authority; for direct DB access, test both permission errors and content isolation rather than relying on a mock counter.

### 30.2. Backup Isolation Tests

```ts
it("keeps recovery plane unavailable to a compromised app role", async () => {
  const app = await fixtureRuntimeIdentity("legacy-api-canary");
  const before = await backupVaultSandbox.listSnapshotIds();

  await expect(backupVaultSandbox.as(app).deleteBackup("test-backup-7"))
    .rejects.toMatchObject({kind: "ACCESS_DENIED"});

  expect(await backupVaultSandbox.listSnapshotIds()).toEqual(before);
});
```

Never test against real customer backups. Run tests against **actual provider IAM/resource policies** in a sandbox, because a fake mock vault returning DENY does not verify production policies.

### 30.3. Unauthenticated Callers and Old Endpoint Tests

```ts
it("rejects client-declared tenant on legacy export route", async () => {
  const actorA = await fixtureUser("tenant-A");
  const before = await exportFixture.outputCount("tenant-B");

  const res = await api.as(actorA).post("/legacy/export", {
    tenantId: "tenant-B",
    projectId: "project-B",
    isAdmin: true
  });

  expect([403, 404]).toContain(res.status);
  expect(await exportFixture.outputCount("tenant-B")).toBe(before);
});
```

### 30.4. Execution-Time Capability Grant Tests

```ts
it("rejects a queued command after grant expiration", async () => {
  const job = await fixtureQueuedJobWithGrant({
    tenantRef: "tenant-A",
    action: "document.export",
    expiresAt: "past-sandbox-time"
  });
  const before = await storageFixture.outputCount("tenant-A");

  await exportWorkerSandbox.execute(job.id);

  expect(await jobStore.get(job.id)).toMatchObject({
    status: "DENIED_EXPIRED_GRANT"
  });
  expect(await storageFixture.outputCount("tenant-A")).toBe(before);
});
```

These tests verify only a subset of invariants. Scope must also cover data classification, object URL TTLs, privacy deletion/retention, and policy/worker identity versions.

### 30.5. Ambiguous Outcome Tests

If a cloud provider or messaging layer returns a timeout, tests must check **external state** before concluding. Never write:

```ts
// INSECURE: timeout may have happened after the side effect.
catch (err) {
  await provider.charge({newId: randomUUID()});
}
```

Use **stable business intents**, idempotency/reconciliation, and durable state machines. No "retry max 3 times" policy can substitute for idempotency.

### 30.6. Architectural Mutation Testing

In an authorized sandbox, intentionally:

- Replace a scoped DB role with one holding `SELECT all tenants`.
- Remove the final resource PEP in a legacy adapter.
- Remove execution-time job grant checks.
- Change policy `INDETERMINATE` into `PERMIT`.
- Change cache keys from tenant+actor+resource to resource ID only.
- Let the app role decrypt the backup key.
- Let a CI PR job read a protected deploy secret.
- Allow worker egress to arbitrary endpoints.
- Disable audit/missing-event alerts.
- Allow support impersonation without case ID or expiry.

Architecture fitness tests must **catch every mutation**. If the suite stays green, containment evidence is insufficient.

## 31. Case Study: Shrinking the Scope of a Compromised Export Worker

### 31.1. Problem System

A records-management SaaS has over ten years of history. Capabilities include profiles, documents, billing, search, bulk export, email notifications, backup/restore, and support impersonation.

```mermaid
flowchart TB
    USER["Web/mobile/partner"]
    GATE["API Gateway"]
    MONO["Legacy monolith"]
    EXPORT["Export worker"]
    BILL["Billing job"]
    ADMIN["Support/maintenance scripts"]
    DB[("Shared DB superuser")]
    OBJ[("Global object bucket")]
    BACKUP[("Backup vault")]
    KMS["KMS / IAM"]
    CI["CI/CD with deploy secret"]
    AUD[("Application-owned logs")]

    USER --> GATE
    GATE --> MONO
    MONO --> DB
    MONO --> EXPORT
    EXPORT --> DB
    EXPORT --> OBJ
    BILL --> DB
    ADMIN --> DB
    EXPORT --> BACKUP
    MONO --> KMS
    CI --> MONO
    MONO -. "events" .-> AUD
```

Hypothetical current state:

1. App and workers share `LEGACY_DB_ADMIN_PASSWORD`.
2. Export worker reads entire tables because the export API supports "filtering after fetch."
3. Object storage access key can list/get/put/delete across all prefixes.
4. Backup vault sits in the same account, and a runtime role can delete snapshots.
5. Queue messages carry producer-sent `approved=true` and `tenantId`.
6. Legacy REST v1, GraphQL, and internal CLIs enforce inconsistent permission checks.
7. CDN signed URLs outlive data classification limits.
8. Support holds a shared admin credential to export when users are locked out.
9. CI PR builds hold production deploy tokens.
10. Policies can be toggled via runtime feature flags that disable AuthZ.
11. Audit table sits in the same DB, where the app holds `DELETE`.
12. One tenant can spawn unlimited export jobs.
13. DB schema migrations use a root credential stored in app deployments.
14. Several services keep old secrets for over a year.
15. No clear inventory exists for copies in analytics/indexes/backups.

### 31.2. Incident to Assume

In an **authorized** red-team/architecture tabletop, the team hypothesizes: **the export-worker process has suffered arbitrary code execution**. Without detailing the exploit path, examine what the current principal can reach:

```text
Hypothesis:
  attacker controls code running as export-worker-prod

Current reach:
  read/write identity, billing, document and admin tables
  list/download/delete global object buckets
  read backup metadata and possibly delete backups
  create/replay arbitrary queue messages
  egress to public internet
  delete app-owned audit rows

Business consequence:
  confidentiality across all tenants
  integrity of admin/billing state
  availability of DB/backup/queues
  weakened detection and recovery
```

### 31.3. Three Initial Options

**Option A — Big-bang rewrite into microservices.** May offer long-term benefits, yet typically extends the exposed-credentials window, increases data-migration risk, and fails to cut shared privileges directly if rushed.

**Option B — Only patch the SSRF endpoint and add a WAF.** Necessary to reduce initial foothold likelihood, yet if another library is compromised tomorrow, export-worker still holds global credentials. Blast radius is unchanged.

**Option C — Secure trust planes and worker identity immediately.** Split DB roles, object prefixes, KMS access, queue grants, backup control plane, audit identity, and egress. Then refactor domain paths and extract services where metrics prove value. Here, C directly shrinks the hypothesized impact.

### 31.4. Target Design

```mermaid
flowchart TB
    USER["Verified user"]
    API["Domain use case<br/>resource + tenant PEP"]
    JOB[("Idempotent job ledger/outbox")]
    WORK["Export worker<br/>job-scoped identity"]
    DATA[("Read-only tenant-scoped<br/>data access")]
    OUTPUT[("Tenant/job-scoped output")]
    KEY["Purpose-scoped KMS grants"]
    BACKUP[("Independent backup account")]
    AUD[("Independent append-only audit")]
    CI["Protected artifact promotion"]

    USER --> API
    API --> JOB
    JOB --> WORK
    WORK --> DATA
    WORK --> OUTPUT
    WORK --> KEY
    API -. "admission outcome" .-> AUD
    WORK -. "execution outcome" .-> AUD
    CI -. "signed release" .-> WORK
```

What matters is not the box count, but **the removed edges**:

- Export worker **no longer** reaches identity role tables with write permissions.
- Export worker **cannot** read every tenant just by knowing a project ID.
- Export worker **cannot** delete backups or change retention.
- Export worker **cannot** read production signing keys.
- Export worker **cannot** send output to arbitrary external destinations.
- Export worker **cannot** tamper with audit evidence.
- Compromised CI PRs **cannot** deploy workloads with new privileges.

### 31.5. Phasing by Dependencies Between Changes

| Phase | Content | Minimum Evidence |
| --- | --- | --- |
| Contain | Block backup deletion, CI secrets, global egress | Actual IAM/network deny probes |
| Identity | Issue scoped export-worker identity | Effective DB/KMS/object storage policy tests |
| Domain | Centralize verified export intent + resource PEP | Cross-tenant REST/GraphQL/CLI negative tests |
| Async | Job grants, idempotency, queues/quotas | Duplicate/revoke/concurrency tests |
| Release | Canary + shadow telemetry + retire old grants | SLOs, drift, old-credential denials |
| Verify | DR drills, red-team tabletops, policy ownership | Containment/evidence/recovery report |

### 31.6. Success Criteria

Post-deployment, in sandbox:

```text
Attacker acting as export-worker:
  - cannot mutate users_roles table
  - cannot read tenant B without bound grant
  - cannot list root customer objects
  - cannot decrypt or delete backups
  - cannot call identity-admin endpoint
  - cannot change release/policy/audit configuration

Legitimate user flow:
  - authorized export completes within accepted SLO
  - scoped output has correct data and TTL
  - revocation/expiry and retries behave according to policy

Evidence:
  - authenticated decision and execution logs
  - actual IAM/DB denies and no unauthorized effects
  - documented residual rights, owner and monitoring
```

### 31.7. Residual Risks

- An export worker with scoped authorization can still expose **data within valid grants** if compromised.
- A privileged cloud/DB administrator can bypass multiple layers if the organizational control plane is shared.
- A resource PEP may still harbor ownership/ACL bugs despite narrow roles.
- Backups holding old data and dependent credentials create recovery/privacy trade-offs.
- Policy rollbacks or emergency exceptions can reopen old privileges.
- Cross-service dependencies can still cause outages even without global DB root.
- Slow detection leaves in-scope credentials open to prolonged abuse; monitoring and revocation remain necessary.

### 31.8. Review Challenges

One reviewer asks: "Why not let the worker `SELECT` the entire DB and only restrict the object output prefix?" Answer: output prefixes constrain certain **file write** paths, yet a compromised process can still read all PII and exfiltrate it through logs, external egress, or provider APIs. You must restrict **read authority at the data boundary** alongside egress/capability limits, not just the intended output channel.

Another reviewer asks: "If the DB connection pool uses one principal for all tenants, can `tenant_id` in `WHERE` suffice to prevent cross-tenant reads?" That mitigates coding bugs when checked properly, yet **does not constrain a compromised DB client able to run arbitrary SQL**. Defending against stronger footholds requires real permission/resource boundaries that an attacker cannot override.

## 32. 30/60/90-Day Roadmap — Reference Framework, Not Mandatory SLA

This framework only illustrates how to sequence phases; actual timelines depend on scale, incidents, compliance, staffing, and delivery capacity. For **critical exposures under active exploit**, never wait for a monthly schedule to contain them.

### 32.1. Phase 1 — Understand and Stop Severe Impact

**Goal:** Shrink catastrophic loss scope without needing a rewrite.

1. Inventory workloads, DB/IAM/KMS/storage creds, and entry points.
2. Identify crown jewels and shared control planes.
3. Use permission evaluation to confirm wildcard grants.
4. Separate backup delete/restore from app runtime if currently shared.
5. Separate CI PR/test secrets from production deployment identities.
6. Restrict high-risk arbitrary egress and stale access keys.
7. Establish minimum audit/incident alerts and owners.
8. Pick one high-risk capability to migrate (e.g., export).
9. Write invariants and negative tests before altering execution paths.
10. Provide emergency rollback/continuity plans that do not reopen wildcard privileges.

### 32.2. Phase 2 — Separate Privileges and Domain Boundaries

**Goal:** One foothold can no longer read/modify the entire platform.

1. Deploy scoped DB roles and per-consumer credential rotation.
2. Add resource/tenant PEPs at domain command handlers.
3. Route legacy endpoints into shared guarded use cases.
4. Scope object storage/KMS/queue grants by tenant/action/job.
5. Configure bounded retries, quotas, and worker separation.
6. Use shadow/canary, fixing false-denies with minimal grants.
7. Retire old shared credentials for migrated cohorts.
8. Establish backup/audit separation and DR recovery checks.
9. Triage caches/replicas/analytics copies with sensitivity/retention rules.
10. Measure blast radius reduction via sandbox compromised-principal tests.

### 32.3. Phase 3 — Complete and Prevent Regression

**Goal:** Legacy paths no longer create bypasses, and security properties are continuously verified.

1. Retire unused legacy endpoints/jobs/scripts.
2. Clean up revocations/grants and verify zero remaining consumers.
3. Run architecture fitness functions in CI plus runtime drift detection.
4. Test direct CLI/queue/internal endpoints and RLS/IAM permissions.
5. Run incident/tabletop plus DR/fault-injection drills.
6. Measure false-denies, task success, SLO/queue lag, and approval turnaround.
7. Update runbooks, IAM ownership, and security architecture diagrams.
8. Plan structural refactoring phases based on measured metrics.
9. Review retained exports/logs/backups and policy exception expirations.
10. Document ADRs, residual risks, and revisit triggers.

### 32.4. Outcome-Based Exit Criteria, Not Calendar-Based

| Outcome | Evidence |
| --- | --- |
| No runtime role holds unnecessary DB superuser | Actual effective roles / negative tests |
| Compromised worker cannot reach all tenants | Scoped DB/resource/object probes |
| App cannot delete backups/audits | Provider IAM/storage/bucket controls |
| Security-critical jobs enforce execution-time grants | Queue replay/revoke tests |
| Sensitive data never cached/logged cross-tenant | Integration/privacy tests |
| Old credentials/routes disabled | Audit traffic / deny probes |
| Legitimate workflows remain usable | Positive tests, SLOs, and usability signals |
| Safe recovery mechanisms | DR/rollback evidence |

### 32.5. When the Business Cannot Tolerate Long Downtime

Roll out by **tenant cohort, workload pool, feature partition, or deployment slice**. Yet as long as one cohort still uses the shared root credential, acknowledge explicitly that **platform-wide residual blast radius persists**. Never declare blast radius reduction finished while legacy rights remain unrevoked.

### 32.6. When an Incident Hits Mid-Migration

You do not have to wait for migration to finish. An incident runbook:

```text
Detect/triage foothold
  -> identify actual workload identity and effective grants
  -> isolate relevant worker/network/capability
  -> revoke/rotate scoped credentials
  -> preserve independently protected audit/evidence
  -> validate affected tenants/data and external effects
  -> restore service via approved least-privileged path
  -> reconcile, repair and update architecture priorities
```

Avoid abruptly cutting a shared root credential without knowing all consumers if it triggers a major outage; in severe incidents immediate revocation may still be ordered by incident authority, paired with a **recovery plan, owners, and evidence**.

## 33. Sample Architecture Decision Record (ADR)

```text
ADR-157: Prioritize Blast Radius Reduction Before Splitting Legacy Monolith

Context:
- Multi-tenant SaaS platform with a monolith, export/billing jobs,
  partner/CLI endpoints, shared database, caches, object storage,
  build/release pipelines, and backup/restore workflows.
- Application and background workers historically used a shared DB
  superuser and global storage/IAM credentials.
- A foothold in the export worker can read/modify multi-tenant data,
  alter privileged roles, download object data, and impact recovery.
- Team proposed a big-bang microservices/service-mesh rewrite, without
  proving the new topology separates effective permissions/control planes.
- Business must maintain availability, tenant security, auditing, DR,
  and change control while serving existing customers.

Objectives:
- A compromised low-privilege workload cannot read/modify all tenants,
  alter privileged IAM/roles, or delete backups or audits.
- Block side effects outside resource/action/tenant scope at PEPs.
- Enforce least privilege across DB, storage, queues, KMS, network,
  and release pipelines, not solely at the API Gateway.
- Enable independent detection, revocation, isolation, and recovery.
- Refactor incrementally while keeping legitimate workflows and SLOs.
- Maintain evidence of effective privileges, business outcomes, and tests.

Decision:
- Prioritize containment of shared privileges and blast radius by threat
  model, rather than using service/proxy count as a KPI.
- Catalog assets, principals, effective grants, entry points, data/side-effect
  flows, trust boundaries, and downstream copies.
- Protect recovery/control planes first: app/workers hold no rights to
  delete/restore backups, change KMS grants, IAM, or audit retention.
- Move runtimes/workers off shared root credentials onto scoped workload
  identities, read/write roles, and short-lived grants.
- Enforce function/resource/tenant PEPs at domain use cases; legacy
  REST/GraphQL/CLI/queues share the same security contract.
- Execution-time worker grants bind principal, action, tenant, resource,
  purpose, output destination, TTL, and policy version.
- Scope DB views/roles, object prefixes, KMS secrets, and network egress;
  verify effective grants rather than role names.
- Never rely solely on client tenant headers, Gateway, mTLS, or RLS
  session variables modifiable by a compromised caller.
- Enforce bounded per-tenant job quotas, isolated critical pools,
  idempotent commands, and provider reconciliation.
- Untrusted CI PR/test builds hold no production secrets; protected
  releases promote only verified artifact digests.
- Risk-proportional independent security auditing recording verified
  identity, policy decision, final enforcement, and execution outcome.
- Caches, analytics/search, exports, logs, backups, and DR inventoried
  and governed by matching retention and tenant scoping.
- Use expand-contract, shadow evaluation, and canary migrations;
  never treat shadow policies as enforced.
- Revoke old shared credentials/routes/policies post-cutover;
  never auto-fallback to root/fail-open on permission/PDP errors.
- Support JIT exceptions/break-glass bound by case/TTL/SoD/audit and
  post-incident review, never permanent shared open access.
- Run architecture fitness tests checking real privileges and side effects,
  plus fault-injection/DR drills and runtime policy drift monitoring.
- Extract microservices/mesh/PDP only when data/privilege boundaries,
  staffing, SLOs, and expected containment gains have evidence.

Alternatives Not Chosen:
- Big-bang rewrite into dozens of microservices while keeping the same
  DB root, IAM wildcards, and shared KMS/backup/control planes.
- Patching only SSRF/WAF and treating blast radius as fully reduced.
- Splitting secrets into multiple strings holding the same superuser grants.
- Relying on self-declared tenant_id in SQL sessions or request bodies.
- Moving all AuthZ to the Gateway while leaving direct worker/DB bypasses.
- Long-term caching of ALLOW to mask policy service outages.
- Putting global account admin into all migration/CI/backup jobs.
- Disabling audits or opening network/DB wildcards when a role hits deny.
- Marking migration complete while legacy root routes and credentials
  remain active.

Rationale:
- Most high-impact paths in the threat model traverse shared credentials,
  global data planes, or recovery/control planes.
- Cutting these privilege edges reduces impact across many foothold types,
  including undiscovered vulnerabilities.
- Policy/data-layer guards also protect non-Gateway entry points, serving
  defense in depth and complete mediation.
- Capability-based refactoring reduces concurrent change, enabling practical
  measurement of compatibility, SLOs, residual risk, and rollback.
- Preserving least-privileged valid workflows keeps controls sustainable.

Trade-offs:
- Role/credential separation adds policy/identity lifecycle overhead for
  operations, onboarding, rotation, and testing.
- Narrow privileges can cause false-denies/compatibility issues, requiring
  instrumentation, canaries, and scoped fixes.
- Domain/data-boundary authorization can add latency, requiring optimization
  without dropping resource checks.
- Interleaved tenant data in shared DB/WAL/backups complicates selective
  isolation; data migration may require multiple phases.
- Residual risk remains while old credentials co-exist during cutover;
  windows must be shortened, audited, and given revocation dates.
- Monolith process compromise still affects modules in the same address
  space; structural process separation may be needed later.
- Remote policy/IdP/KMS failures can block high-risk actions, requiring
  prepared and tested recovery paths.

Acceptance Criteria:
- Cross-tenant reads/writes across REST/GraphQL/CLI/internal workers DENY
  per authoritative resource ownership and ACLs.
- Export-worker principal cannot UPDATE identity roles, SELECT outside
  scoped datasets, or manage backups.
- Workload KMS/storage/network permissions stay within required tenant/job/action
  scopes; privilege-escalation probes fail.
- App/PR builds cannot edit IAM/release policies/audits/bucket locks or
  deploy unsigned/unreviewed artifacts.
- Expired/revoked worker grants, duplicate jobs, and provider timeouts follow
  idempotency/reconciliation with zero unauthorized effects.
- Protected-plane security audits reflect decisions and actual effects
  without out-of-scope raw PII/secrets.
- Backup DR drills restore accurate key/security/privacy states while
  meeting approved RPO/RTO.
- Legitimate users and support workflows meet SLOs; false-denies are triaged
  without restoring wildcard rights.
- Legacy shared credentials, routes, and policy exceptions revoked, verified
  by runtime traffic and effective-permission evidence.
- CI/security integration and chaos tests catch regressions in data privileges,
  stale caches, fail-open behavior, and pipeline bypasses.

Revisit Triggers:
- Tenant/data isolation requirements exceed what a shared DB can satisfy.
- Multiple teams need independent deploy/scale with sufficiently clear boundaries.
- Containment metrics still show one process compromise affecting multiple
  sensitive domains despite narrow IAM.
- Compliance, data residency, or backup retention requirements change.
- Policy complexity demands a more distributed engine/relationship model.
- New incidents reveal network/control-plane common-mode failures.
- Operational cost of policy roles exceeds the cost of extracting services.

Residual Risks:
- Compromised workloads can still abuse data and permissions within their
  legitimate granted job/scope.
- Cloud/DB root admins or compromised policy/identity issuers can bypass
  multiple controls, requiring SoD and independent evidence.
- Object-level AuthZ bugs can still exist despite read-only DB roles.
- Exposed data copies/caches/exports and external provider side effects are
  hard to retract fully once leaked.
- Incidents may occur while old and new privileges co-exist, requiring
  monitoring and designed rollbacks.
- RPO/RTO capacity must be sustained alongside privileged access restrictions.
```

### 33.1. Using ADRs for Review Challenge

An ADR should never merely state "we use least privilege." Prove:

- **Which permissions** were removed and from which principals?
- **Before and after**, which assets can a compromised foothold reach?
- **Which tests** verify DENY / zero effect?
- **What deadline** retires legacy privileges?
- **Who** holds emergency override authority and post-review responsibility?
- **Which risks** remain unresolved due to shared data/control planes?

An ADR is a decision and review instrument, not a certificate of Content QA or security audit completion.

## 34. Review Checklist: Prioritizing Blast Radius Reduction in Legacy Systems

### 34.1. Inventory and Threat Model

- [ ] Listed application modules, background jobs, admin CLIs, support scripts, and migrations.
- [ ] Identified public/partner/internal endpoints and direct-to-DB/queue paths.
- [ ] Diagrammed trust boundaries, identity issuers, and data/control/recovery planes.
- [ ] Built asset inventory by tenant, classification, and business criticality.
- [ ] Mapped data lineage across replicas, caches, object versions, analytics, exports, backups, and logs.
- [ ] Each principal/credential lists consumers, permissions, owner, and issue/expiry/revocation paths.
- [ ] Modeled compromised-foothold scenarios for runtime, workers, CI, admins, and partners.
- [ ] Blast radius measured by actually reachable data/actions/tenants and duration, not service counts.
- [ ] Distinguished threat likelihood, blast radius, detectability, and recoverability.
- [ ] Defined hard invariants for confidentiality, integrity, availability, and privacy.

### 34.2. IAM, Secrets, and DB Privileges

- [ ] No runtime credential retains DB superuser by default.
- [ ] Application, export, billing, migration, and backup roles hold distinct effective permissions.
- [ ] Role inheritance, DB ownership, RLS bypass, and cloud cross-account trusts verified in practice.
- [ ] Read-only roles cannot automatically read all sensitive tenant data.
- [ ] Data access enforces authoritative tenant/resource ownership and ACLs.
- [ ] RLS session variables are not treated as authenticated boundaries when callers can run arbitrary SQL.
- [ ] Migration/DDL roles have time-bounded protected access and stay out of runtime environments.
- [ ] Shared long-lived secrets are inventoried, rotated, and given revocation dates.
- [ ] Short-lived identities/grants specify subject, audience, action, scope, expiry, and revocation policy.
- [ ] Workload KMS keys/prefixes/data classes restricted by purpose.
- [ ] Runtimes cannot edit IAM policies, key grants, audits, or backup retention.
- [ ] Shared support/admin accounts replaced with named case-scoped sessions where feasible.
- [ ] Emergency/break-glass has TTL, approval/SoD, audit, and cannot override hard constraints against policy.

### 34.3. Entry Points and Execution

- [ ] REST/GraphQL/RPC/CLI/queue/cron share the same security contract.
- [ ] Function PEPs and resource/tenant PEPs sit at proper domain/data boundaries.
- [ ] Raw client tenant IDs, user headers, `approved`, and `isAdmin` flags are never trusted.
- [ ] Privileged obligations (MFA, approval, quotas) are enforced before side effects.
- [ ] Workers verify execution-time grants, workload identity, and output scope.
- [ ] Job commands carry stable identities, atomic claims, and idempotent/reconciliation semantics.
- [ ] Grant expiry/revocation/queue delay/cancellation semantics defined and tested.
- [ ] Direct SQL/object/KMS access cannot bypass business resource restrictions.
- [ ] Policy/cache versioning and revocation consistency match risk level.
- [ ] Legacy adapters protected; unretired old routes have owners/alerts.
- [ ] Feature flags cannot disable final AuthZ via untrusted actors.
- [ ] Denied requests produce zero business/export/provider side effects.

### 34.4. Network, Availability, and Copies

- [ ] Network flows/egress destinations have owners and are allowlisted to real needs.
- [ ] Internal/private networks do not substitute for workload identity and resource authorization.
- [ ] Direct-IP, host-network, DNS, and metadata endpoints evaluated against the real platform.
- [ ] Per-tenant/action quotas and isolated resource pools curb cross-tenant DoS.
- [ ] Queue lengths, retries, connection pools, and backpressure bounded.
- [ ] Critical auth/billing/audit/backups do not depend unboundedly on export/report pools.
- [ ] Cache keys and response projections partition properly by actor/tenant/resource/ACL version.
- [ ] Read replicas and distributed policy caches do not yield stale privileged ALLOWs against contract.
- [ ] CDN/signed URLs have TTL/scope and revocation matching data classification.
- [ ] Search/analytics/backups/logs enforce separate retention, privacy deletion, and access controls.
- [ ] Production/CI/proxies never log raw secrets or unnecessary PII.
- [ ] Independent audits capture actor, executor, decision, version, and actual outcome.
- [ ] Apps/workers cannot delete all backups or tamper with all evidence.
- [ ] DR/restores verify key/security/privacy states before production promotion.

### 34.5. Migration and Rollout

- [ ] Changes prioritized by critical blast radius and measurable risk reduction.
- [ ] Target scope/permission graphs and validations defined per candidate change.
- [ ] Approved alternatives exist for affected legitimate workflows.
- [ ] Shadow policies clearly separated from real enforcement, with divergence reviews.
- [ ] Canaries cover valid traffic, sensitive actions, legacy routes, and negative probes.
- [ ] Never fall back to root/wildcards when a new role hits permission denied.
- [ ] Co-existing old/new schemas and credentials have time limits, owners, and telemetry.
- [ ] Expand-contract migrations cover data, roles, secrets, routes, queues, and backups.
- [ ] Dual-write/outbox/backfills include idempotency, data integrity, and reconciliation strategies.
- [ ] Rollbacks never reopen old privileges against policy or duplicate provider side effects.
- [ ] Known-good artifact/policy rollbacks protected by version.
- [ ] Legacy privileged identities revoked, not merely "no longer seen in use."
- [ ] Runtime IAM/policy drift and unguarded new routes trigger alerts.
- [ ] Never switch to microservices/mesh before proving trust boundaries actually separate.

### 34.6. Testing and Operations

- [ ] Negative tests run with **actual test principals**, not just mocked permissions.
- [ ] Cross-tenant API/worker/DB/storage denials include side-effect assertions.
- [ ] Tested that role mutations, backup deletions, KMS decrypts, and arbitrary egress are DENIED.
- [ ] Tested that compromised-build/CI identities cannot deploy/publish to prod.
- [ ] Tested concurrency, grant revocation, and provider UNKNOWN outcomes.
- [ ] Tested that policy/PDP/cache failures never auto-PERMIT.
- [ ] Fault injection covers queue duplicates, audit outages, KMS failures, network partitions, and restores.
- [ ] Positive tests prove valid tasks continue meeting availability/latency SLOs.
- [ ] Audit event/metric freshness, coverage gaps, and verifier heartbeats monitored.
- [ ] Incident runbooks support isolating/revoking/recovering without globally disabling security.
- [ ] Owners maintain docs for credential rotation, rollback, and emergency JIT.
- [ ] ADRs and risk acceptances state residual authority/coverage and review dates.
- [ ] Specialized Security QA conducted at appropriate stages, never signed off solely on technical readbacks.

## 35. Self-Assessment Questions

1. What is blast radius, and what measurement dimensions exist beyond microservice count?
2. How does blast radius differ from attack surface and breach likelihood?
3. Why doesn't patching the initial SSRF solve the consequence of an exposed DB superuser credential?
4. Which **control planes** could a compromised worker use to escalate privileges?
5. Why does the ability to delete backups/audits worsen availability and recovery blast radius?
6. Why might "splitting into 20 services" fail to reduce a single foothold's privileges?
7. What measures can a modular monolith take to narrow privileges per module/workload?
8. How does an overly broad shared database role pose distinct confidentiality and integrity risks?
9. Which classes of privileges should be excluded from ordinary application runtime?
10. Why can database-wide read-only access still represent a huge confidentiality blast radius?
11. What problem does `tenantId` in SQL `WHERE` solve, and what are its limits?
12. When an attacker can run arbitrary SQL under the same role, is an RLS session variable enough to act as a trust boundary?
13. How do PostgreSQL table ownership, `BYPASSRLS`, and role inheritance affect effective permissions?
14. How do prefix-scoped object storage permissions shrink an export worker's blast radius?
15. Why is restricting the object output prefix insufficient if the worker still reads the entire DB?
16. Along which workload/action/purpose axes should KMS grants and signing keys be split?
17. Should a backup writer hold restore/decrypt/delete permissions across all backups? Why or why not?
18. How can a compromised API process escalate privileges via the IAM/KMS control plane?
19. How might WORM backup protection fail when key or backup admins are compromised?
20. Why should an app never hold `DELETE` across an entire audit table?
21. What characterizes an audit event capable of correlating final policy decisions with business outcomes?
22. Why is HTTP `403` insufficient to prove DENY produced zero side effects?
23. How can app logs containing raw access tokens create a new blast radius?
24. With CDNs/signed URLs, does revoking app privileges automatically revoke an already-shared link?
25. How can a cache key missing tenant/actor/resource scope cause cross-tenant leaks?
26. Why are stale cached authorization `ALLOW`s dangerous after revocation?
27. Under what conditions can a lagging read replica with stale ACLs create a policy bypass?
28. What lifecycles do data copies in search, analytics, backups, and exports require?
29. Why must credential inventories list consumers and effective permissions, not just secret names?
30. Does creating separate secrets all holding root privileges truly reduce blast radius completely?
31. How do short-lived workload identities aid containment, and what operational prerequisites apply?
32. What kind of cross-service misuse does grant/token audience binding prevent?
33. During shared-secret rotation, why must the dual-credential window be kept narrow?
34. Why should plaintext secrets never be printed to logs to confirm rotation succeeded?
35. How does network segmentation reduce lateral movement without replacing business-resource AuthZ?
36. Why are egress controls needed even if a worker only needs to call internal APIs?
37. How can a network proxy holding a shared wildcard credential expand blast radius?
38. When should network policy bypasses like host networking or direct-IP paths be tested?
39. Why doesn't a queue message carrying `approved=true` prove authorization?
40. How does admission-time permission differ from execution-time job grants?
41. When a job is dequeued after grant expiration, what must the worker do?
42. Why can a duplicate queue delivery trigger double payments or exports?
43. How do stable command IDs and canonical business intents enable idempotency?
44. When an external provider times out after committing, why must you never retry with a new ID?
45. How do bulkheads and tenant quotas shrink availability blast radius?
46. In which threat models is IP-based rate limiting ineffective?
47. How can one tenant disrupt login/billing even without permission to read other tenants' data?
48. Does a central PDP remove PEP responsibilities at domains and workers?
49. How does `INDETERMINATE` differ from `DENY` and `UNKNOWN_EFFECT`?
50. Why is `catch { return ALLOW }` dangerous during policy-service failures?
51. When the PDP is unavailable, what fallbacks might be valid depending on action and risk?
52. Does a shadow-mode policy actually enforce `DENY`?
53. If REST v2 is protected while legacy REST v1/CLI still bypasses checks, how should migration status be assessed?
54. Why must a legacy adapter derive tenant from authoritative resources rather than request `tenantId`?
55. When can a feature flag become a security bypass?
56. How does separating untrusted CI validation from protected releases contain a package compromise?
57. How can deploying a mutable tag post-staging break test/digest evidence?
58. How do shared support admin accounts break accountability?
59. Which identity, scope, TTL, and audit fields does JIT/break-glass require?
60. Why can MFA fatigue or slow approvals incentivize broad shared admin accounts?
61. When do microservices genuinely improve security isolation rather than merely adding endpoints?
62. When do service mesh and mTLS fail to solve BOLA?
63. Why must you test effective DB roles and KMS grants rather than just reading IAM role names?
64. How must a DDL-privileged migration script be managed differently from app runtime?
65. What does expand-contract accomplish, and what security artifacts still require cleanup?
66. What data-integrity risks does dual-write introduce during migration?
67. How should multi-tenant backfills verify source and destination ownership?
68. Why doesn't a schema rollback automatically undo emails, payments, or external side effects?
69. When a canary role lacks a valid permission, why is restoring superuser not the default fix?
70. During dual-identity cutover, when does blast radius actually shrink sufficiently?
71. Which invariants can architecture fitness functions check periodically?
72. Can a static SQL linter replace real cross-tenant DB access tests?
73. Which types of wildcard privileges should policy drift monitoring catch?
74. Why does a verifier/scanner reporting zero alerts with a dead heartbeat fail to prove safety?
75. In the case study, name at least five edges to sever from the compromised export worker's attack-path graph.
76. Name three changes achievable inside a monolith without extracting microservices.
77. In risk prioritization, why must hard constraints never be traded away for attractive cost/impact scores?
78. When tightening permissions increases errors/latency, what metrics should be tracked alongside DENY rate?
79. When refactoring causes false-denies, how do you fix them quickly while preserving least privilege?
80. Why does a merged refactor with unrevoked old shared credentials still retain platform-wide blast radius?
81. In an ADR, state owners, protected invariants, alternatives, rollout, exit criteria, and revisit triggers.
82. If an incident strikes mid-migration, what evidence narrows down affected credentials and tenants?
83. When restoring from an older backup, why must privacy deletions and revoked roles be reapplied?
84. If a new security control misses RTO/RPO, what improvements should be designed instead of disabling the control?
85. Compare **reducing attack surface**, **reducing blast radius**, **shortening detection time**, and **safe recovery** on the same threat scenario.
86. Why doesn't "all requests traverse the API Gateway" cover cron jobs, queues, migrations, and backup tools?
87. When a package build script is compromised, which CI job privileges determine the blast radius?
88. A legitimate tenant admin can abuse privileges within scope; what quota, audit, and rate controls are needed?
89. If an object-storage key reads only tenant A while the DB role reads all tenants, along which dimensions did blast radius shrink and where do gaps remain?
90. Formulate a prioritization decision as: "We remove privilege X from principal Y to prevent impact Z from foothold F; evidence is tests T and telemetry M," rather than "because microservices are more secure."

## 36. Summary: Cut Privilege Propagation Before Major Restructuring

In a legacy system, blast radius is typically large because **accumulated implicit trust goes unchecked**: every process shares a database superuser, jobs trust queue flags, support uses a shared admin account, apps can alter KMS/backups/audits, CI shares build and deploy rights, and user data spans unmanaged copies.

To improve according to secure design principles:

1. **Assume a plausible foothold is compromised**, mapping effective privileges and reachable data/side effects.
2. **Cut the highest-consequence edges**: root/wildcard privileges, cross-tenant access, backup deletion, KMS decrypt-all, deployment control, and arbitrary egress.
3. **Keep authorization enforcement where side effects happen**: domain resource PEPs, DB/storage roles, worker execution grants, and protected control planes.
4. **Refactor by capability** via adapters/strangler/expand-contract, shadow + canary + negative/positive tests; never leave legacy paths as bypasses.
5. **Preserve operability** with quotas/bulkheads, bounded retries, safe failure semantics, independent audits, DR, and scoped/TTL exceptions/JIT.
6. **Revoke legacy rights and monitor drift**. A new secret, new pod, or new microservice does not shrink blast radius if the legacy superuser remains active.

**Remember:** **Prioritizing blast radius reduction** is not "patching less and accepting breaches"; it ensures **a single isolated flaw cannot easily escalate into a platform-wide incident**, alongside prevention, detection, and recovery. Measure **which assets, tenants, and actions a compromised principal can actually affect**, rather than counting proxies, microservices, or security badges. A successful refactoring proves **excess privileges are gone, valid flows still work, bypass paths are closed, recovery remains safe, and old credentials are revoked**, backed by repeatable evidence as the system continues to evolve.

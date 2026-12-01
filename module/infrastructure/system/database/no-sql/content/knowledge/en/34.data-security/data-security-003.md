# Separating Application, Administrative, Backup, and Reconciliation Privileges

## 1. One Database Account That Can Do Everything: Convenient Today, Risky Tomorrow

Suppose a Java application uses MongoDB to store orders, Redis for caching, and a managed NoSQL service to store processing state. During development, the engineering team creates an `app_admin` account that can:

- Read and write every collection, table, and key.
- Create/drop indices, alter schemas, and manage accounts.
- Drop databases or collections.
- Run backups and export all data to object storage.
- Restore backups over live production data.
- Run reconciliation and automatically modify mismatched records.

The Java application, nightly backup job, and weekend reconciliation script all share the same credentials. This setup looks simple—until:

1. An injection flaw or remote code execution lets an attacker exercise the application's permissions.
2. A malformed request triggers an accidental delete across the entire database.
3. A buggy reconciliation script modifies millions of records instead of merely recording discrepancies.
4. A backup archive is copied to an external storage account outside the organization.
5. An operator accidentally runs a restore command against production.
6. Nobody can tell **who** or **which process** modified the data because every operation used the same identity.

A configuration shortcut has turned into **a single point of failure for both security and operations**.

The safer approach is to establish **separate identities, permissions, credentials, approval workflows, and audit logs** for each purpose. That is the core topic of **"Separating Application, Administrative, Backup, and Reconciliation Privileges"** in the **Data Security** chapter of the **Database NoSQL** module.

> **Principle:** Permissions must be granted by minimal action, minimal resource, and minimal duration. A component that **observes** data to detect drift does not thereby need permission to **modify** data; a service that **creates backups** does not inherently need permission to **restore over production**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain **least privilege**, **separation of duties (SoD)**, **blast radius**, **default deny**, **just-in-time access**, and **break-glass**.
2. Define minimal permissions for **runtime app**, **migration/admin**, **backup**, **restore**, **reconciliation reader**, and **repair executor**.
3. Distinguish database RBAC, IAM/ABAC, resource policies, network policies, and encryption/KMS permissions.
4. Understand why protecting an application account with a scoped read/write role differs from authenticating end users.
5. Design identity separation across MongoDB, DynamoDB/AWS IAM, Cassandra, and Redis ACLs.
6. Understand the differences among logical/physical backups, snapshots/PITR, exports, copies, restores, and decryption privileges.
7. Know which read permissions reconciliation requires and why **data repair** must be a separately approved workflow.
8. Design secrets rotation, workload identities, network boundaries, MFA/PAM/JIT, and audit logs.
9. Write Java applications using appropriate credentials without embedding admin privileges in source code.
10. Verify policies through **positive/negative authorization tests** and recovery drills.
11. Respond to credential leaks, accidental deletions, or data drift without arbitrarily widening privileges.
12. Build a role matrix, implementation checklist, and migration plan away from shared accounts.

## 2. Four Duties, Four Risk Zones

Imagine an e-commerce platform with the following data:

```text
orders            order source of truth
payments          payment status
inventory         inventory by SKU
order_search      projection serving search
reconciliation    discrepancy inspection results
backups           snapshots/archives and metadata
```

Each type of work has a different operational need:

| Role | Primary Need | Should Not Have by Default |
|---|---|---|
| **Runtime application** | Read/write the exact data served by the API | Manage users, alter schemas, export/backup everything, drop databases |
| **Admin/migration** | Modify configs, indices/schemas, users/roles under controlled change | Credentials embedded in runtime app, always-on access |
| **Backup** | Read/snapshot designated data and store encrypted backups | Mutate source data, overwrite production via restore, share archives publicly |
| **Reconciliation** | Read source/target state, compute differences, write findings to a separate store | Mutate source/target directly or grant DB privileges |
| **Restore** | Restore data to an approved target during incidents | Arbitrarily overwrite production, delete backups, administer IAM |
| **Data repair** | Apply specific approved corrections | Full admin, unbounded bulk writes, bypassing CAS/version checks |
| **Audit/security** | Inspect audit logs, permissions, and change history | Modify/delete audit logs or business data |

**Separating privileges** does not necessarily mean each role has a single statement. It means never granting a powerful bundle **just for convenience**, and never letting one identity execute an entire high-risk action end-to-end when independent control is needed.

## 3. Identity Separation Architecture Diagram

```mermaid
flowchart TB
    U["Users/customers"] --> API["API / Java Service"]
    API --> APP["Runtime app identity: scoped read/write"]
    APP --> SRC[("NoSQL source")]

    CI["CI/CD migration workflow"] --> ADM["Migration/admin identity: JIT"]
    ADM --> SRC

    SCH["Backup scheduler"] --> BAK["Backup identity"]
    BAK --> SRC
    BAK --> VAULT[("Backup vault / object storage")]

    RECON["Reconciliation scheduler"] --> READ["Recon read-only identity"]
    READ --> SRC
    READ --> VIEW[("Read model / projection")]
    READ --> REPORT[("Reconciliation findings store")]

    APV["Repair approver"] --> FIX["Scoped repair identity"]
    FIX --> SRC

    DR["Incident commander + restore approval"] --> RESTORE["Restore identity: time-bound"]
    RESTORE --> DEST[("Isolated restore destination")]

    SEC["Security / Audit role"] --> AUDIT[("Tamper-resistant audit store")]
    APP -. "audit events" .-> AUDIT
    ADM -. "audit events" .-> AUDIT
    BAK -. "audit events" .-> AUDIT
    READ -. "audit events" .-> AUDIT
    RESTORE -. "audit events" .-> AUDIT
```

In this diagram, the default restore path targets an **isolated environment**. Cutover or direct restoration into production requires separate privileges and approvals, never occurring as an automatic side effect of having backups.

### 3.1. Add Identities, Not Just Environment Variables

Renaming `DB_ADMIN_USER` to `DB_BACKUP_USER` in a config file **creates zero separation** if both users hold the admin role or share one secret across every service.

True separation requires:

- Distinct identities.
- Distinct database/IAM permissions.
- Appropriate credential issuers and lifetimes.
- Separate deployment/run targets where needed.
- Distinct network and secret accessibility.
- Clear audit trails recording principal and action.
- Controlled privilege elevation workflows.

### 3.2. Never Treat a Role Named "readOnly" as Proof

A custom role named `readOnly` can still include `delete` or `export`. Security reviews must inspect **effective permissions** after combining all direct/inherited roles, resource policies, and permission boundaries.

### 3.3. Distinguish Control Plane from Data Plane

- **Data plane:** get/query/insert/update/conditional write on business data.
- **Control plane:** create databases/tables, modify indices, change policies, manage backups/PITR, delete resources, configure replication, create users.

An application needing `Query` on the `orders` table does not thereby need `CreateTable` or `DeleteTable`. Yet some managed operations/backup APIs do not split cleanly along a single line; verify **every action** and resource permission on the actual platform.

## 4. How Do Least Privilege and Separation of Duties Differ?

### 4.1. Least Privilege

Grant only the permissions needed for **a specific job**:

```text
Order API:
  can GetItem(order)
  can PutItem(order) with conditions
  cannot DeleteTable
  cannot CreateBackup
  cannot Modify IAM
```

### 4.2. Separation of Duties

Divide responsibility across identities or approvers so no single actor can **unilaterally complete** a high-risk action:

```text
Person A proposes restore
Person B approves environment/destination
Restore job uses a temporary role only during the maintenance window
Independent audit principal records the outcome
```

Least privilege governs **narrowness of rights**; SoD governs **how capabilities and responsibilities are divided**. The two principles reinforce each other.

### 4.3. At Which Layers Should Separation Apply?

1. **People:** developers, DBAs, SREs, security, auditors, incident commanders.
2. **Workloads:** APIs, migrators, backup jobs, recon workers, repair workers.
3. **Identities:** service accounts, IAM roles, database principals, workload federation.
4. **Resources:** DBs/tables/collections/indices/namespaces/buckets/keys/tenants.
5. **Actions:** read/write/delete/schema/export/backup/restore/grant.
6. **Time:** granting permissions only for a needed window.
7. **Environments:** isolated dev/staging/production.
8. **Network:** connection paths/endpoints/trust boundaries.
9. **Audit:** observation rights separated from log-altering/deleting rights.

### 4.4. Why Are Multiple Layers Needed?

A NoSQL role restricted to reading one collection remains risky if the network endpoint is public and credentials leak. An IAM role allowing `RestoreTableFromBackup` without KMS key permissions may fail to restore encrypted backups. Strong database policies cannot compensate for a public S3 backup bucket.

## 5. Threat Model: What Happens When One Component Is Compromised?

Design under an **assume breach** mindset: suppose a credential or service is exposed—what can the attacker do?

| Compromised Credential | With Proper Separation | With Shared Admin Account |
|---|---|---|
| Runtime API | Reads/writes the API's assigned dataset, further bounded by app/server validation | Drops databases, exports everything, grants new permissions |
| Backup worker | Creates/copies backups to permitted vault within service/IAM limits | Overwrites production via restore, deletes sources/backups, alters users |
| Reconciliation reader | Reads permitted views, writes findings to a separate store | Modifies/rolls back source data |
| Migration job | Runs DDL on approved resources within its window | Leaves permanent admin rights inside the service |
| Repair executor | Modifies approved IDs with CAS | Arbitrary bulk updates/deletes |
| Restore worker | Restores to approved sandbox destinations | Overwrites production at will |
| Audit viewer | Views filtered records per policy | Alters/deletes evidence |

**Reducing blast radius** does not make a leaked application credential harmless. If the runtime must read all customer profiles, that read privilege remains a major risk requiring tenant authorization, data minimization, network rules, egress controls, alerting, and rate limits.

### 5.1. App-Level Authorization Differs from DB Roles

The app's database principal may have read access to the `orders` collection. Yet Customer A may only read Customer A's orders. That is an **application authorization** rule (or DB row/tenant policy if supported by the engine), not an automatic consequence of having `find` on the collection.

### 5.2. Every Security Control Has Dependencies

To prevent exfiltration, examine together:

- API database permissions.
- Whether the API allows bulk exports/scans.
- Whether bucket/backup secrets are readable from runtime.
- Outbound network egress to the Internet.
- Audit/traffic anomaly detection.
- Tenant scoping.
- Client identity and token handling.

Never inspect a role table alone and conclude data is fully protected.

## 6. Designing the Runtime Application Identity

A Java API typically reads and writes along defined access patterns.

Example:

```text
OrderService runtime:
  read orders by tenant + order ID
  create order if absent
  conditionally update state
  write outbox event as part of transaction (if supported by architecture)
  NOT create/delete index
  NOT drop collection/table
  NOT list all databases
  NOT create DB user
  NOT backup/restore
  NOT read payroll/audit/backups
```

### 6.1. Never Merge All Microservices Into One DB Identity

`order-service`, `inventory-service`, and `notification-service` have distinct access patterns. If all three share `shared-app-user` with combined permissions, compromising one service exposes all of their data.

### 6.2. Scope to Real Resources

Separate by:

- Database/schema.
- Collection/table.
- Keyspace.
- Key prefix.
- IAM resource ARN.
- Tenant/partition key conditions where accurately supported by the engine.
- Index/resource policies.
- Read/write operations.

Not all NoSQL engines support row-level permissions identically. When a service must hold broad DB permissions, application authorization and tenant-isolation tests become even more critical.

### 6.3. Add Operations Only as Use Cases Require

If an API only performs reads and conditional updates, omit `delete`. If a new feature requires deleting orders, the policy change should go through review rather than granting delete upfront on day one.

### 6.4. Separate Startup Dependencies

An anti-pattern is having the application **create tables/indices on startup** using an admin role. Long-term, separate:

```text
Deployment/migration job: create/update schema/index
Application: verify required schema is ready, then serve
```

If an index is missing, runtime should fail readiness or surface a deployment blocker—**never silently request full admin**.

### 6.5. Never Grant Backup Read Access to Runtime

Backups hold vastly larger datasets than a single request response, including records deleted or revoked under retention policies. Normal APIs have no business reading backup vaults or object storage.

## 7. Administration and Migrations Require Separate Identities

Administration may include:

- Creating/modifying users and roles.
- Creating/modifying databases, collections, tables, and indices.
- Changing replication/cluster settings.
- Running schema migrations.
- Managing backup retention/PITR.
- Restoring data.
- Changing KMS key policies and network settings.

**Never bundle all of these into a single "admin job"** in large systems or for critical data.

### 7.1. A DBA Is Not Necessarily a Security Administrator

A DBA may need to tune indices and operate clusters without needing the ability to grant another user access to sensitive data. IAM/security admins can manage grants without reading business records, depending on engine/service support.

### 7.2. Migration ≠ Account Administration

A job creating the `orders_by_customer` index may only need `createIndex` on that specific collection. It does not need `grantRole` or `dropDatabase`.

### 7.3. Run Within Deployment Workflows

Give the migration job a dedicated identity during release rollout:

```text
CI/CD release gate
  -> approved migration plan
  -> short-lived migration credentials
  -> apply index/schema changes
  -> validate readiness
  -> revoke/expire elevated access
  -> app resumes/serves
```

### 7.4. Prefer JIT/PAM

**Just-in-time** access opens elevated rights for a bounded period with justification, approval, MFA, and auditing. It reduces the risk of powerful credentials sitting idle in configs for months.

### 7.5. Prohibit Reusing Admin Credentials in APIs

Never copy `admin-prod` secrets into runtime Kubernetes Secrets just because migrations used to run from a startup hook. Deployments can split into two workloads with distinct roles.

### 7.6. "Unauthorized" Should Be an Expected Outcome

If the application attempts `createIndex` or `dropDatabase` and receives `Unauthorized`, that is **evidence the policy works**, not a reason to grant the app admin. Fix the architecture so the operation belongs to an approved migration job.

## 8. Distinguishing Backups, Exports, Snapshots, Restores, and Recovery

Several similar-sounding permissions carry drastically different consequences.

| Operation | Purpose | Key Risks |
|---|---|---|
| **Snapshot/backup** | Preserve recovery state | Full dataset exposure, retention/quota |
| **PITR** | Recover to a point in time | Requires accurate logs/retention/permissions |
| **Export** | Copy data to another format/system | Exfiltration/PII, query overhead |
| **Copy backup cross-account/region** | DR, failure-domain isolation | KMS/key/bucket policies, cross-border |
| **Restore** | Recreate data at a target | Overwrite, stale resurrection, privilege escalation |
| **Delete backup** | Enforce retention cleanup | Destroys recovery capability |
| **Modify backup retention** | Alter retention duration | Compliance/DR capability |
| **Decrypt backup** | Read backup contents | Massive data access privilege |
| **Validate restore** | Test recoverability | Requires sandbox, safe data scanning |

### 8.1. Backup Identity Must Not Be Restore Identity

A nightly job only needs to create backups. If that same account can restore over production, a leaked secret can destroy live data.

### 8.2. Backups Are Not Copies Anyone Can Read

Archives can contain records purged from the online DB by policy, transaction history, or fields hidden by APIs. They require separate encryption, RBAC, auditing, and retention.

### 8.3. Creating Backups May Implicitly Allow Bulk Reading

In many systems, taking a logical dump requires broad data reads. With managed snapshot APIs, backup execution rights may differ from table `Scan` permissions. Even then, an actor creating backups might control **destination locations** or sharing; restrict resources and export destinations to prevent exfiltration.

### 8.4. Restore Privileges Can Grant Indirect Access

If an actor can restore a backup into an account or region they control, they can read the restored copy's data. Therefore, merely blocking "reading the production table" is **insufficient** if they can clone it anywhere they choose.

### 8.5. Never Combine Backup Deletion with Backup Writing

Backup jobs normally do not need ad-hoc snapshot deletion rights. Retention lifecycles can be enforced by vault policies; a separate retention-admin role with approvals handles genuine exceptions.

## 9. Logical Backups vs. Managed Snapshots Need Different Permissions

### 9.1. Logical Backup

For example, a program exporting documents:

```text
SELECT/Find/Scan records
  -> serialize
  -> encrypt
  -> write object storage
```

It needs read rights for the backed-up scope, write rights to the exact prefix/bucket/vault, KMS key permissions if required, and a network route. It should have zero permission to modify source records.

### 9.2. Managed Snapshot

A cloud service can take control-plane snapshots without granting the application item-level read permissions. The backup role needs only the right service/API permissions (and KMS/vault settings as applicable); **do not grant Scan/GetItem** unnecessarily.

### 9.3. Cluster/Physical Backup

Some engines require rights to read metadata, transaction logs, snapshot/replica state, filesystems, or cloud disk snapshots. Grant permissions **for the exact backup mechanism**, rather than reusing a generic logical-export policy.

### 9.4. Backup Consistency Is a Separate Requirement

Having backup permissions does not ensure cross-shard or cross-table consistency. Verify point-in-time consistency, transaction logs/PITR, cutover, and restore correctness for your engine.

### 9.5. Backup Keys vs. Database Keys

Backups can use a dedicated KMS key to reduce blast radius:

```text
Source DB encryption key: K_db
Backup vault encryption key: K_backup
DR replica key: K_dr
```

Not every environment requires three separate keys, yet `Encrypt`, `Decrypt`, `GenerateDataKey`, `CreateGrant`, rotation, and cross-region copy permissions must match the actual API. **A KMS permission does not grant database commands**, and vice versa.

### 9.6. Restore Validation Must Be Drilled

A backup that succeeds on creation yet cannot restore due to missing KMS keys, schema metadata, or WAL/changelogs fails DR objectives. Test restores into a sandbox using a dedicated identity.

## 10. Reconciliation: Read to Detect Drift, Do Not Self-Repair

**Reconciliation** compares two or more state sources and identifies discrepancies needing attention.

Example:

```text
NoSQL authoritative orders
      |
      v
  Recon reader --------> Findings store
      ^
      |
Search projection / warehouse
```

Many outages happen when a "reconciliation" script is allowed to update both source and target in the same function.

### 10.1. A Reconciliation Task Has Two Distinct Phases

**Phase A — Detect (read and report):**

- Read source and target within required scope.
- Capture watermark/version/snapshot cutoff.
- Compare counts, checksums, or business fields.
- Emit findings with provenance.
- Never mutate source or target.

**Phase B — Repair (authorized and controlled):**

- Human or policy approves each repair category.
- Repair executor runs under a separate role.
- Recheck authoritative state at repair time.
- Apply CAS/conditional writes and idempotency.
- Safely audit before/after state.
- Verify postconditions; halt/escalate on failure.

### 10.2. "Read-Only" Can Still Cause Harm

An actor reading full PII still holds sensitive access. Moreover, heavy scans can degrade production throughput, caches, and latency.

Constrain:

- Datasets, fields, and tenants.
- Query/scan throughput.
- Time windows.
- Parallelism/pagination.
- Rate limits.
- Findings output destinations.
- Retention of reconciliation results.

### 10.3. Source of Truth Matters More Than "Whichever Is Newer"

Never see a difference between target and source and blindly overwrite source with target. Sometimes target lags behind replication/CDC; sometimes source is authoritative. Architecture must define directionality and consistency contracts.

### 10.4. Findings Are Separate Data, Not Mutation Rights

A finding:

```json
{
  "findingId": "diff-203",
  "entityRef": "order:O42",
  "sourceVersion": 19,
  "targetVersion": 17,
  "differenceType": "STALE_TARGET",
  "detectedAt": "2026-11-14T10:00:00Z",
  "sourceWatermark": "opaque",
  "resolutionStatus": "OPEN"
}
```

The recon reader may write to `reconciliation_findings`, yet **needs no `update` permission** on `orders` or `order_search`. Findings must respect PII/tenant boundaries and never dump full records.

### 10.5. Reconciliation and Replay

When a target is stale, recovery may involve replaying events, rebuilding projections, or targeted writes. Each action maps to its own privilege and requires deduplication/version checks.

## 11. Reference Permission Matrix

Illustrative least-privilege table, not a ready-to-run policy for every NoSQL engine.

| Permission / Task | App runtime | Migration | Backup | Recon reader | Repair | Restore |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Read right collections/tables | Yes | When needed | Depends on backup method | Yes, bounded | Yes, for CAS | For verification |
| Conditional insert/update business | Yes | When migration needs | No | No | Yes, bounded | No by default |
| Unbounded bulk write | No | Only when approved | No | No | No by default | No |
| Delete business record | Per use case | Per migration | No | No | Per approved plan | No |
| Create/drop index/schema | No | Scoped | No | No | No | Per restore workflow |
| Create/grant database roles | No | No by default | No | No | No | No |
| Export/backup full dataset | No | No | Yes | No | No | No |
| Read backup archive | No | No | Only per mechanism | No | No | Yes when needed |
| Restore to isolated target | No | No | No | No | No | Yes |
| Overwrite production | No | No | No | No | No | JIT + special approvals |
| Delete backups/vault | No | No | No | No | No | No |
| Write findings store | No | No | No | Yes | Yes, outcome | No |
| Apply repair plan | No | No | No | No | Yes | No |
| View audit logs | Scoped | Scoped | Scoped | Possibly | Possibly | Possibly |
| Modify/delete audit logs | No | No | No | No | No | No |

### 11.1. "App Runtime Has Write" Does Not Mean Full DB

The Order Service application may write to `orders` and `order_outbox`, while having zero access to `payments`, `identity_credentials`, or `security_audit`.

### 11.2. Roles per Service, Environment, and Tenant When Needed

Do not stop at 6 users for the whole company. Examples:

```text
order-api-prod
inventory-api-prod
orders-migrator-prod
orders-backup-prod
orders-reconciler-prod
orders-repair-prod
orders-restore-prod
```

Staging has separate identities and never reuses production secrets.

### 11.3. Never Copy Policies Blindly

Some engines require permissions on database metadata or auxiliary tables for commands to run. Define roles using **verified execution paths**, never guessing "read means find only" without testing the real backup tool, client, driver, and version.

## 12. Database, Cloud IAM, and Filesystem Permissions Are Separate Layers

An account may combine:

```text
Network path to DB
Database role: read on orders
IAM role: write to backup bucket
KMS key policy: decrypt backup key
Cluster/container filesystem permissions
Cloud control-plane permissions
```

Effective risk is the sum and interaction across all layers, not just the DB account.

### 12.1. Default Deny, Allow by Task

- Never create `*:*` accounts just to make an app run.
- Never use resource `*` when the API supports tighter scoping.
- Apply explicit denies/boundaries where architecture demands strict controls.
- Watch out for permissions merged across multiple roles/groups.
- Distinguish resource ownership, cross-account trust, and identity policies.

### 12.2. Networks Do Not Replace Authorization

Restricting DB access to a private subnet is valuable, yet if the API credential holds admin rights, compromising the API lets an attacker exercise those rights over the valid network. Network segmentation supports—never replaces—RBAC/IAM.

### 12.3. KMS Does Not Replace Database Authorization

Encryption at rest protects media and backups per the threat model. An application authorized by the database to read normally receives decrypted plaintext. KMS key policies do not enforce row-level business permissions.

### 12.4. Every Data Copy Needs Controls

- Primary cluster.
- Read replicas.
- Materialized views/search indices.
- Snapshots/PITR.
- Data lake exports.
- Reconciliation reports.
- Audit logs.
- Temporary restore sandboxes.
- Developer local data extracts.

Locking down the primary fails if a warehouse copy sits wide open.

## 13. Credential Lifecycle Rules

### 13.1. Workload Identities Beat Hard-Coded Secrets

Where supported, use managed identities, IAM roles, or workload federation instead of passwords/keys committed in repositories.

Example:

```text
Kubernetes service account
   -> workload identity
   -> cloud role (scoped)
   -> NoSQL/managed API
```

Applications receive time-limited credentials bound to trust policies instead of static keys stored indefinitely.

### 13.2. Secrets Manager When Passwords Are Required

If the engine uses usernames/passwords:

- Store in a secrets manager.
- Grant secret read access only to workloads that need it.
- Rotate periodically and upon incidents.
- Plan rollout/connection refresh mechanics.
- Never log URIs containing passwords.
- Never copy backup/admin secrets into runtime.
- Maintain a clear break-glass procedure if the secret service fails.

### 13.3. Identities per Environment

`order-api-dev` must have zero access to production databases. Use separate accounts/projects/tenants, secrets, and endpoints. A label like `environment=prod` is metadata, not a permission boundary.

### 13.4. Rotation Is More Than Swapping a String

Drivers maintain connection pools and sessions. After rotation, test client reconnects with new credentials, revoke old principals, and monitor errors. Never leave old secrets active for months out of "fear of downtime."

### 13.5. Backup Credentials Differ from Restore Credentials

Automated backup jobs need accounts with their own lifecycle; restores are rare, approved, short-lived operations whose keys must not sit inside schedulers.

## 14. Audit Trails Must Be Independent of the Actor Making Changes

A sample audit event:

```json
{
  "time": "2026-11-14T11:00:00Z",
  "principal": "orders-repair-prod",
  "action": "UpdateOrderStatus",
  "resource": "orders/O42",
  "environment": "production",
  "approvalId": "change-2026-017",
  "operationId": "repair-550",
  "result": "COMMITTED",
  "beforeVersion": 19,
  "afterVersion": 20
}
```

### 14.1. Audit Identities Must Trace Back to Source

Include principal, assumed role/session, workload, requester, approver, timestamp, source network/client context, resource, and outcome. Never log full raw PII unnecessarily.

### 14.2. Never Let Actors Delete Their Own Evidence

A repair job must have no permission to delete audit logs. If an actor can both mutate business data and destroy audit history, security monitoring loses its value.

### 14.3. Audit Storage Needs Tamper Resistance

Use append-only/WORM/object lock, immutable retention, or a separate log account depending on compliance and service features. Separate permissions for reading, writing, lifecycle management, cryptographic access, and retention.

### 14.4. Audit Logs Differ from Operational Application Logs

Operational logs may be sampled or rate-limited to save cost. Sensitive actions such as restores, privilege grants, and repairs require durable, tamper-resistant, independently queryable audit trails.

### 14.5. Metadata Can Be Sensitive Too

Tenant IDs, resource paths, business statuses, and correlation IDs can leak context. Audit requirements and privacy policies must be evaluated together.

## 15. MongoDB: Custom Roles per Collection and Action

MongoDB provides role-based access control (RBAC) with **privileges** scoped to specific resources such as databases and collections. Production deployments should use appropriate server/driver versions with authentication and TLS, provisioning users through dedicated security administration workflows.

For example, an order service needs to read, insert, and update `orders` and write to `outbox`, without dropping collections or managing users.

### 15.1. Application Custom Role

Illustrative code executed in an authorized administrative context—**never embedded in the Java runtime app**:

```javascript
use orders

db.createRole({
  role: "orderApiRuntime",
  privileges: [
    {
      resource: { db: "orders", collection: "orders" },
      actions: ["find", "insert", "update"]
    },
    {
      resource: { db: "orders", collection: "order_outbox" },
      actions: ["find", "insert", "update"]
    }
  ],
  roles: []
});
```

This role excludes `remove`, `dropCollection`, `createIndex`, `createUser`, and `grantRole`, and grants no permissions on other databases.

**Technical note:** syntax and privilege action names illustrate MongoDB server roles; real application operations may require additional privileges depending on APIs/features and version. Test with the exact commands your driver sends rather than blindly adding admin rights on an authorization error.

### 15.2. Read-Only Role for Reconciliation

```javascript
use orders

db.createRole({
  role: "ordersReconReader",
  privileges: [
    {
      resource: { db: "orders", collection: "orders" },
      actions: ["find"]
    },
    {
      resource: {
        db: "orders",
        collection: "order_outbox"
      },
      actions: ["find"]
    }
  ],
  roles: []
});
```

The recon role reads `orders` and `order_outbox` to compare sequence/versions if needed. To record findings, grant `insert` on a **separate findings collection**, or better yet write through an isolated sink service/store. No write access to `orders` is needed.

### 15.3. Migration Role

An index-creation job may need `createIndex` on an approved collection. Complex migrations may require `collMod`, `createCollection`, or metadata access. Manifest migration commands and grant only matching privileges **during the deployment window**.

Never use `root`/`dbOwner` for every migration out of convenience.

### 15.4. Backup Roles

MongoDB offers built-in `backup`/`restore` roles and other admin roles, though exact privileges and deployment compatibility depend on version and features. They are **not necessarily restricted to reading one collection**. Inspect role definitions/effective actions against the real requirements of `mongodump`, filesystem/Atlas backups, or managed snapshots.

Do not force a backup needing multiple collections/system metadata down to simple `find` and break backups; equally, do not leave a long-lived `root` credential inside a backup container.

### 15.5. Restore Rights Do Not Imply Backup Rights

`mongorestore` may require create/index/insert rights and metadata operations depending on mode. Restore identities should operate on isolated target environments and only after approval. Nightly backup accounts have no need to restore onto production.

### 15.6. Practical Deny Verification

For the application principal:

```text
ALLOW:
  find orders
  insert order
  update order

DENY:
  dropDatabase
  drop orders
  createUser
  grantRole
  createIndex
  read security_audit
```

In testing, execute deny tests against an **isolated test database** using the real runtime user; never send destructive commands to production just to prove they are rejected.

### 15.7. MongoDB Roles Do Not Replace Per-Tenant Authorization

A role with `find` across `orders` can still read documents belonging to multiple tenants. Queries must bind `tenantId`, application authorization must be tested, or appropriate data-isolation features/architectures must be used. Never mistake collection-level permission for row-level protection.

## 16. AWS DynamoDB: IAM Policies by API and ARN

With DynamoDB, access is primarily governed at the **AWS IAM** layer and related policies. For example, a Java service may need only `GetItem`, `Query`, `PutItem`, and `UpdateItem` on the `Orders` table.

### 16.1. Sample Table-Scoped Identity-Based Policy

**Illustrative example**, not a verified permission set for all SDK calls:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "OrderRuntimeDataPlane",
      "Effect": "Allow",
      "Action": [
        "dynamodb:GetItem",
        "dynamodb:Query",
        "dynamodb:PutItem",
        "dynamodb:UpdateItem"
      ],
      "Resource": [
        "arn:aws:dynamodb:ap-southeast-1:123456789012:table/Orders",
        "arn:aws:dynamodb:ap-southeast-1:123456789012:table/Orders/index/ByTenant"
      ]
    }
  ]
}
```

Substitute real account, region, and table/index ARNs, and align index permissions with access patterns. If the app uses `TransactWriteItems`, permission evaluation may require the corresponding item-level actions across every table/item in the transaction. Never guess that one generic action covers everything.

### 16.2. What This Policy Does Not Grant

The example above **omits**:

```text
dynamodb:CreateTable
dynamodb:DeleteTable
dynamodb:UpdateTable
dynamodb:CreateBackup
dynamodb:DeleteBackup
dynamodb:RestoreTableFromBackup
iam:PassRole
kms:Decrypt on arbitrary keys
s3:PutObject to arbitrary buckets
```

Still, effective permissions depend on all attached policies/assumed roles, permission boundaries, SCPs/resource policies, session policies, and explicit denies. Review the **entire IAM context**.

### 16.3. Table-Level CRUD Can Still Be Overly Broad

A service holding `Query` on `Orders` does not automatically read only the logged-in tenant's orders. IAM provides condition keys like `dynamodb:LeadingKeys` for suitable scenarios, working only when **partition key design** and request semantics align.

For example, if the partition key equals `tenantId`, a tenant-isolated policy can use an IAM principal tag or session attribute to constrain leading keys once condition evaluation is verified. If the partition key is a global `orderId`, `LeadingKeys=tenantId` cannot enforce isolation.

### 16.4. `Scan` Deserves Special Scrutiny

An API reading orders by key has no need for `Scan` across all rows. Backup/recon jobs may require scoped scans, yet must control throughput, pagination, PII exposure, and resource limits.

### 16.5. Backups/Restores in Managed Services

Multiple mechanisms exist:

- DynamoDB on-demand backup/PITR APIs.
- AWS Backup plans/vaults/restore jobs.
- Export to S3.
- Cross-account/cross-region copies.

**Each mechanism has distinct IAM actions, service roles, KMS grants, and resource policies.** A role able to create a backup may lack rights to read its contents; a role exporting to S3 can move data externally unless bucket/policies restrict destinations.

Backup schedulers should hold permissions only for the designated backup plan/resource and vault, never `DeleteTable` or broad `RestoreTableFromBackup` by default.

### 16.6. AWS SDK for Java 2.x Credential Provider Chain

Example:

```java
import software.amazon.awssdk.auth.credentials
    .DefaultCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb
    .DynamoDbClient;

public final class DynamoClients {
    public static DynamoDbClient newRuntimeClient() {
        return DynamoDbClient.builder()
            .region(Region.AP_SOUTHEAST_1)
            .credentialsProvider(
                DefaultCredentialsProvider.create()
            )
            .build();
    }
}
```

In real Java, `import` lines cannot wrap mid-package/type as formatted above; place each `import` on a valid single line:

```java
import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

DynamoDbClient client = DynamoDbClient.builder()
    .region(Region.AP_SOUTHEAST_1)
    .credentialsProvider(DefaultCredentialsProvider.create())
    .build();
```

The credential provider chain supports workload roles and configured sources, yet **does not guarantee the resolved role is least-privileged**. Attaching the right IAM role and ensuring local profiles/admin credentials never leak into production remain deployment responsibilities.

### 16.7. IAM Tests Must Use the Real Principal

A unit test running an SDK client with developer admin rights passes even when the production runtime role would be denied. Integration/staging authorization tests must **assume the exact role** the application/job uses and verify both Allow and Deny.

## 17. Apache Cassandra: Permissions by Keyspace and Table

In Cassandra CQL, access can use role-based authentication/authorization depending on cluster configuration. Common permissions include `SELECT`, `MODIFY`, `CREATE`, `ALTER`, `DROP`, and `AUTHORIZE` per resource and version.

### 17.1. Runtime Application Role

Assume role `orders_api` was provisioned through administrative controls (password/secret supplied separately):

```sql
GRANT SELECT ON TABLE orders.orders_by_customer
TO orders_api;

GRANT MODIFY ON TABLE orders.orders_by_customer
TO orders_api;
```

### 17.2. Major Warning: `MODIFY` Is Not Just `UPDATE`

In Cassandra, table-level `MODIFY` generally permits data-mutating operations such as insert, update, and delete depending on version/features; it **is not a single-field update-only permission**.

If a business API requires "never delete," Cassandra table-level privileges alone may be **insufficient** to express that rule. Combine:

- Isolating tables/mutation routes.
- Service-side authorization.
- Conditional updates/validation.
- Application protocols and integration tests.
- Audits/alerts on delete operations.
- Data models avoiding unnecessary destructive paths.

Never promise granular row/column ACLs if the engine does not support them in the way you require.

### 17.3. Read-Only Reconciliation Role

```sql
GRANT SELECT ON TABLE orders.orders_by_customer
TO orders_recon_reader;
```

The recon role needs neither `MODIFY`, `ALTER`, nor `AUTHORIZE`. If it must read multiple keyspaces, grant only the required tables per inventory.

### 17.4. Schema/Migration Role

`ALTER TABLE`, `CREATE TABLE`, `CREATE INDEX`, and keyspace changes require appropriate rights. Separate them from the runtime API and bind them to release workflows.

### 17.5. Cluster/File Backup Rights Differ from CQL Grants

Backing up SSTables/snapshots/commit logs can rely on OS/filesystem/cluster management privileges rather than CQL `SELECT`. Anyone able to read raw snapshot files can read raw data bypassing CQL authorization; protect storage, volumes, object archives, and encryption keys.

### 17.6. Java Drivers Hold the Right Identity

Retrieve credentials or authentication providers from secrets managers or workload setups. Never embed `orders_admin` usernames/passwords in application code examples to avoid "temporary workarounds" shipping to production.

### 17.7. Multi-DC and Node Configuration

Right CQL roles do not replace network security, TLS, internode encryption, replication, and auditing. Verify authentication is genuinely enabled on the cluster; if test environments disable auth, tests check only query semantics and do not prove permission separation.

## 18. Redis ACLs: Command Categories and Key Patterns

Redis provides Access Control Lists to restrict commands and key patterns per user (depending on Redis version and deployment). An API using Redis as a cache needs neither `CONFIG`, `FLUSHALL`, `ACL SETUSER`, nor `EVAL` unless executing scripts.

### 18.1. Sample Runtime Permissions

Example **illustrating rule commands only**—provision passwords/credentials separately and verify against your deployment/version:

```text
ACL SETUSER orders_api on -@all ~orders:cache:* +get +set +expire +ttl
```

- `-@all`: start from an empty command permission set.
- `~orders:cache:*`: permitted key pattern.
- `+get +set +expire +ttl`: enable only required commands.
- Credentials are omitted here: **never deploy this user as a complete production config**; enforce passwords/credentials/key policies and hardening.
- Permission evaluation for every command, subcommand, and key pattern must be tested on your target Redis version.

### 18.2. Never Grant `+@all` for One New Command

Command categories like `+@write` or `+@admin` can include more operations than intended. Review command lists, subcommands, and key-pattern semantics. If only cache reads are needed, grant `+get` on the namespace alone.

### 18.3. Redis Key-Prefix ACLs Do Not Govern RDB/AOF Backups

RDB/AOF snapshot backups involve server/OS/config/storage privileges; do not assume "the ACL restricts keys to orders, so physical snapshots contain only orders." Backup archives require dedicated permissions, destinations, and encryption.

### 18.4. Reconciling Redis Caches

A recon worker usually reads the source of truth and compares against cache; it may need `GET`/`MGET` on the namespace. Never grant `FLUSHDB` or `KEYS *` just to "clean up" or scan the whole keyspace in production without assessing performance and ACL scope.

### 18.5. Redis Cluster, Scripts, and Permissions

A Lua script can touch multiple keys and commands. ACL command/key restrictions still matter; granting `+eval` can widen capabilities unexpectedly. Redis Cluster also enforces hash-slot constraints and topology rules. Test with exact scripts and client requests rather than merely reading ACL rules.

### 18.6. Namespaces Are Not Automatic Tenant Security Boundaries

If multiple tenants share a Redis instance and ACL key patterns do not reliably isolate tenants, a compromised API service can read other tenants' cached data. Design key prefixes, user mappings, isolation, and app authorization properly; never treat prefixes as a substitute for strong tenant isolation when the threat model demands it.

## 19. Search/Read Models and Log Stores Need Dedicated Roles Too

A common pipeline:

```text
Source NoSQL orders
   -> Outbox/CDC
      -> Kafka
         -> Search projector
            -> OpenSearch/Elasticsearch
         -> BI warehouse
            -> Analytics read API
```

### 19.1. Search Writer

The projector only needs to create/update/delete documents in **scoped target indices/aliases**. It does not need to create cluster-wide users, delete arbitrary indices, or read source secrets.

### 19.2. Search Reader

A search API may only need index query privileges, without reindex, delete, or index-management permissions. A search API with query capabilities must still enforce field-level and tenant visibility.

### 19.3. Reindex/Migration Operator

An index rebuild job may need to create indices, write new indices, and swap aliases. That is a **separate migration task** and should not share credentials with the production search API.

### 19.4. Recon Reader

It may read source and target and write findings, without mutating targets. A repair/rebuild job holds separate rights to refresh the index from source versions.

### 19.5. Logs and Traces

Never grant applications `delete` rights on audit logs or full log indices. Applications should only **emit** telemetry via collectors or append-only endpoints, without managing retention, deleting records, or reading other services' logs.

## 20. Java Services: Injecting Secrets Properly and Protecting Client Lifecycles

For example, a MongoDB app can build its client from environment settings supplied by a secrets manager or deployment, **without hard-coding credentials**:

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

public final class RuntimeMongoClientFactory {
    public static MongoClient create() {
        String uri = System.getenv("ORDERS_MONGO_URI");

        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException(
                "Orders MongoDB credentials are not configured"
            );
        }

        // Never log uri: it may contain username/password.
        return MongoClients.create(uri);
    }
}
```

### 20.1. Environment Variables Are Not a Secrets Manager

Environment variables can leak via debug dumps, process inspection, deployment metadata, or auxiliary tools depending on platform. Enforce controls over config access, log destinations, runtime secret mounting, and rotation.

### 20.2. Fail Closed on Missing Config

If `ORDERS_MONGO_URI` is missing, never fall back to `MONGO_ADMIN_URI` or a development superuser just to start the app. Fail readiness/deployment and report an error without leaking credentials.

### 20.3. Never Create a Client per Request

DB clients own connection pools and lifecycles. Initialize via application dependency injection and close on shutdown. During credential rotation, operations need a strategy to refresh or recreate clients.

### 20.4. Never "Escalate on Unauthorized"

If runtime receives `Unauthorized` attempting to create an index, never read an admin secret or assume an admin role automatically. Fix the deployment/migration contract or adjust scoped resource permissions.

### 20.5. Separate Runtime and Jobs Even in One Codebase

One codebase may contain:

```text
OrderApplication
OrdersMigrationCommand
OrdersBackupWorker
OrdersReconReader
OrdersRepairExecutor
OrdersRestoreCommand
```

Yet each entrypoint runs under a **different service account**, deploys separately, and receives distinct secrets/roles. Sharing Java libraries is fine as long as privilege boundaries remain real.

## 21. Safe Reconciliation: Consistency and Read Privileges

Comparing two databases with different replication latencies easily produces false positives.

Example:

```text
Source order.version = 20
Search order.version = 19
CDC lag = 15 seconds
```

A version mismatch does not always mean the target is broken. Understand freshness SLAs and source watermarks.

### 21.1. Compare at Consistent Timestamps/Offsets

A recon worker should establish a snapshot cutoff or watermark. If the source keeps mutating during a scan, comparing a record read at 10:00 against a target read at 10:05 creates false discrepancies.

### 21.2. Bounded Scans

Never scan 100 million items during peak traffic just to find discrepancies. Use:

- Partition/range incremental checks.
- CDC/event-driven reconciliation.
- Risk-based sampling.
- Periodic off-peak full audits.
- Checksums and manifest/version comparisons.
- Efficient server-side queries/indices.
- Rate limiting and capacity reservations.

### 21.3. Recon Readers Do Not Need Unnecessary Fields

If checking index completeness only requires IDs, source versions, and deletion markers, do not fetch full customer emails, phones, or payment details. Projections or secure views minimize exposure.

### 21.4. Sensitive Reads Still Require Auditing

Monitor recon read volumes, export destinations, principals, source/target datasets, and unusual scans. Reconciliation itself can become an exfiltration channel if it generates reports holding raw data.

### 21.5. Data Correctness Requires Clear Authority

For example, inventory and reservations satisfy an invariant:

\[
available = initial - committedReservations + validReleases
\]

Recon jobs compute outcomes against the authoritative ledger rather than picking whichever record has the largest `updatedAt` (clock skew or retries can invert timestamps).

### 21.6. Never Auto-Apply Corrections Without Proving Actual Drift

If source is v20 and target is v19, a background projector may deliver v20 within seconds. Repair writers should check expected target versions and event/source watermarks to avoid colliding with healthy replication.

## 22. Separating Repair Privileges from Reconciliation Privileges

A safe pattern creates an approved **repair plan**:

```json
{
  "repairPlanId": "repair-plan-018",
  "requestedBy": "recon-job",
  "approvedBy": "reviewer-independent",
  "target": "order_search",
  "entityRef": "O42",
  "expectedSourceVersion": 20,
  "expectedTargetVersion": 19,
  "desiredAction": "REBUILD_TARGET_FROM_SOURCE",
  "expiresAt": "2026-11-14T16:00:00Z",
  "reason": "STALE_PROJECTION"
}
```

### 22.1. Plans Are Not Arbitrary Scripts

Never accept `desiredAction="run arbitrary SQL/CQL/JS"`. Use an allowlisted set of repair operations, input validation, resource bounds, and approvals.

### 22.2. Narrowly Scoped Repair Executor

It may update `order_search` from source versions while lacking permission to edit the authoritative `orders` store. If the source itself ever truly requires repair, handle that via a stricter separate procedure.

### 22.3. Use CAS/Conditional Writes

Suppose target was v19 when approved, yet reached v21 by execution time. A repair plan built for v19 **must not overwrite v21**.

```text
UPDATE target
IF target.version == 19
SET target = authoritative projection of version 20
```

If the condition fails, re-evaluate state rather than looping blindly.

### 22.4. Idempotency

A repair plan retried after a timeout must not increment counters twice or emit duplicate business events. Use repair operation IDs, conditional writes/ledgers, and reconciliation for unknown commits.

### 22.5. Auditing and Rollback

Log requester, approver, executing principal, before/after versions, record counts, errors, and verification. Bulk repairs require dry runs, batch limits, pause/abort switches, progress checkpoints, and post-checks.

### 22.6. Never Approve Unchecked Self-Generated Reports

Recon workers can have bugs or be compromised. Repair executors should re-read authoritative state/versions and verify plan constraints rather than trusting every field in findings.

## 23. Backups and Reconciliation Must Not Share an Identity

At first glance, both jobs "just read lots of data," tempting teams to merge their roles. Yet they differ fundamentally:

| Criterion | Backup | Reconciliation |
|---|---|---|
| Destination | Backup vault/object archive | Findings store/dashboard |
| Data | May need full data for restore | Only verification fields needed |
| Write rights | Write backup archive | Write findings |
| Retention | Per DR/compliance | Per operational investigation |
| Encryption | Backup-specific keys | Findings-specific controls |
| Frequency | Snapshot/PITR schedule | Incremental/periodic |
| Leak impact | Exposes entire archive/keys | Exposes read data scopes |
| Dangerous actions | Export/share/copy backup | Bulk scan, or repair if mis-scoped |
| Approver | DR/security | Data owner/operations |
| Restore ability | Not by default | Never |

### 23.1. Backup Vault Writers Are Not Findings Writers

If a recon worker can write to a backup bucket, it can corrupt manifests/retention or exfiltrate data. If a backup worker can write findings, a bug can corrupt reconciliation evidence.

### 23.2. Backup Data Spans Different Time Horizons

Backups may hold records already deleted from the online database. Recon reports typically need current state and a limited history window. Never grant archive access just for "completeness."

### 23.3. Cross-Region/Cross-Account Replication

Backup copies may require service roles, destination vault policies, and KMS grants. Restrict endpoints and destinations. Recon jobs never need to copy entire datasets across regions just to compare values.

## 24. Encryption and KMS: Key Permissions Must Also Be Separated

An application `readWrite` policy does not tell you who can obtain plaintext from backups or exports.

### 24.1. Distinct Key Operations

- Encrypt/GenerateDataKey for writing data.
- Decrypt for reading encrypted data.
- ReEncrypt for cross-context/region transfers.
- CreateGrant/RetireGrant.
- Rotate/Disable/DeleteKey.
- Read key policies/metadata.
- Modify key policies.

Never grant `kms:*` to a backup worker just because "backups are encrypted."

### 24.2. Envelope Encryption

```text
Data key encrypts backup blocks
KMS key protects/wraps data key
Backup metadata references key
Restore identity needs authorized decrypt path
```

Having permission to read ciphertext backup bytes without decrypt rights lowers risk in some threat models, though metadata leaks and shared credentials still warrant caution. Conversely, KMS Decrypt without backup object read access cannot fetch contents alone.

### 24.3. Key Separation by Purpose

Separate application keys, backup keys, and DR destination keys where appropriate. For cross-account restores, prepare exact grants/policies and test restores rather than opening key policies to every principal to "avoid errors."

### 24.4. Deleting/Disabling Keys Is Extremely Dangerous

A security admin can inadvertently render backups undecryptable. Key lifecycle/deletion requires waiting periods, approvals, backup-reference inventories, and drills depending on the KMS provider.

### 24.5. Encryption Cannot Stop a Principal Authorized to Decrypt

If an attacker holds both bucket read and KMS Decrypt, encryption at rest does not stop them from reading data. Inspect **effective combined privileges**.

## 25. Network Segmentation and Private Endpoints

Permission separation should align with network paths:

```text
Application subnet -> NoSQL data endpoint
Backup worker subnet -> snapshot/backup endpoint + vault
Recon worker subnet -> source read endpoint + target read + findings
Migration runner -> admin control plane within window
Restore runner -> isolated DR target
```

### 25.1. Private Connectivity

Use private endpoints, VPC networking, firewalls/security groups, and TLS where supported. Open routes only from required workloads; never let every CI runner reach production data.

### 25.2. Outbound Data Exfiltration

A backup worker able to read the whole DB and reach arbitrary external domains can exfiltrate archives even with a `read`-only DB role. Restrict destination buckets/vaults, accounts/regions, and network egress, and monitor unusual transfers.

### 25.3. Network Identities Do Not Replace Users

An IP allowlist blocks only certain network sources; it does not replace authentication or authorization. A compromised pod inside an allowed subnet can still issue commands using its pod credentials.

### 25.4. Reconciliation Scans Need Resource Safety

Even with legitimate SELECT/Query permissions, large scans can degrade availability. Use dedicated capacity/replicas if feasible, rate limits, pagination, and off-peak scheduling.

## 26. Restore: Rare Work, High Privilege

**Restores** are usually riskier than backups because they can create or overwrite authoritative state.

### 26.1. A Safe Restore Workflow

```mermaid
flowchart TD
    I["Incident / Restore request"] --> A["Approval + target verification"]
    A --> T["Issue time-bound restore identity"]
    T --> D["Restore into isolated environment"]
    D --> V["Validate checksums + schema + invariants"]
    V --> P{"Ready for production cutover?"}
    P -- No --> Q["Quarantine, fix, re-test"]
    P -- Yes --> C["Separate controlled cutover"]
    C --> R["Reconcile post-backup changes/deletions"]
    R --> U["Revoke temporary access + audit review"]
```

### 26.2. Never Overwrite Production by Default

Restoring into a sandbox allows inspecting data corruption, malicious payloads, schema migrations, and deletion ledgers before shifting traffic. When an emergency direct restore is unavoidable, follow break-glass/runbooks with strict target verification.

### 26.3. Restore Roles Need Resource Constraints

- Specific backup source.
- Target environment/account/database.
- Target naming conventions.
- Required KMS keys.
- Time window.
- No production overwrites without special approval.
- Audited session.
- Post-restore verification.

### 26.4. RPO/RTO Are About More Than Permissions

Having sufficient permissions does not guarantee meeting restore SLAs. Test restore speed, backup completeness, changelogs/PITR, index rebuilding, credentials, schema versions, DNS/cutover, and health checks.

### 26.5. Restoring Old Backups Can Resurrect Deleted Data

If a backup predates a privacy deletion request, restoring it can bring deleted data back. Maintain deletion ledgers/suppression and verify recovery compliance before serving users.

### 26.6. Separate Approver from Executor for High-Risk Restores

For critical data, enforce a "two-person rule" or dual control on restores and cutovers. Never let one principal grant access, run the restore, declare success, and delete audits.

## 27. Break-Glass: Emergency Access, Not Permanent Access

Production may hit an outage requiring rights beyond normal operational roles. **Break-glass access** is an emergency workflow, not an alias for an everyday admin account.

### 27.1. When Might Break-Glass Be Needed?

- A database cluster cannot recover via standard runbooks.
- Misconfigured credentials/authorization lock out all standard admin accounts.
- Urgent data recovery is needed before RTO expires.
- A severe incident requires repairing privileges/state to stop major damage.
- Forensics collection is required under a dedicated security workflow.

### 27.2. Properties of a Sound Process

- Controlled emergency identity, never hard-coded in source.
- MFA or strong authentication per system capability.
- Approval/dual control where feasible.
- Stated reason and incident/change ticket.
- Time-bound session revoked immediately upon completion.
- Network/source restrictions.
- Session recording or detailed auditing.
- Immediate alerts to security/on-call.
- Post-incident review.
- Operators cannot delete their own evidence.

### 27.3. Never Let Break-Glass Become a Shortcut

If every index creation uses break-glass root because the migration role lacks `createIndex`, fix the role/migration pipeline. Emergency access retains value only when **rarely used and always visible**.

### 27.4. Temporary Access Leaves Risk After Expiry

An admin can create a permanent user/service account or alter a resource policy during a 15-minute session. Revoking the session alone is insufficient; audit **changes to enduring grants, trust relationships, and external exports**.

### 27.5. Investigate Every Usage

Audits must record principal/session, ticket, scope, key commands/actions, timestamps, and follow-up review. An entry saying only "admin logged in" is inadequate if key policies, backup vault sharing, or role assignments changed.

## 28. Privilege Escalation: Beyond Direct CRUD Commands

An account lacking direct DB read access may still **obtain** it indirectly through another service.

### 28.1. Role Chaining and Assume-Role

If a recon worker lacks write rights yet can `AssumeRole` into an admin role without trust/condition checks, separation exists only on paper.

### 28.2. PassRole / Service Roles

In managed services, creating a job/export/backup may let the caller specify a role the service assumes. If an actor can attach a powerful role or pick an arbitrary output destination, they can indirectly exfiltrate data. Constrain trust policies, `iam:PassRole`, and resource policies.

### 28.3. Secrets Access

An app without IAM admin rights that can read the secret `orders_admin_password` holds **effective privileges** near DB admin. When reviewing permissions, inspect secrets managers too.

### 28.4. KMS Access

An account without `db:Read` that holds `s3:GetObject` on backups and `kms:Decrypt` on the backup key still has a path to decrypted data. Risk lies in **combined privileges**.

### 28.5. Code Execution via Migration Jobs

If an actor is only allowed to "trigger migrations" yet can swap the arbitrary script/image artifact that an admin job executes, trigger rights become admin rights. Enforce pipeline signing, approvals, artifact provenance, and input bounds.

### 28.6. SQL/NoSQL Injection Through Services

An app with a reasonable runtime role whose endpoints accept arbitrary client query filters, collection names, or update operators remains dangerous. Least privilege caps blast radius, yet input validation, query allowlists, and authorization remain mandatory.

### 28.7. Backup Destination Hijacking

If a backup worker can write to any object bucket, an attacker can redirect backups to an external account. Restrict destination ARNs/paths/vaults/accounts/regions and check whether the role can create presigned URLs or share/copy backups.

### 28.8. Reconciliation as a Hidden Exfiltration Channel

A "source read-only" recon tool that lets users export millions of CSV rows to an arbitrary URL still carries exfiltration risk. Constrain fields, output destinations, quotas, and approvals.

## 29. Defining Resources: Database, Collection, Keyspace, Table, and Item

Least privilege depends on each engine's resource granularity.

| Engine/System | Typical Permission Unit | Limitations to Remember |
|---|---|---|
| MongoDB | Database, collection, cluster resources/actions | Collection roles do not enforce tenant filters automatically |
| DynamoDB | IAM table/index ARNs, API actions, condition keys | LeadingKeys works only when key schemas/conditions align |
| Cassandra | Keyspace/table and permission types | `MODIFY` may cover multiple mutation types |
| Redis | Command/subcommand categories and key patterns/channels per version | Key patterns do not replace tenant/row policies |
| Search engine | Index/alias, cluster privileges, field/document security per edition | Separate search queries from index management |
| Object storage backups | Bucket, prefix/object, vault/account/region | Control/share/export/copy rights are also sensitive |
| KMS | Keys/grants/actions | Decrypt rights combined with ciphertext reads expose data |
| Kafka/event brokers | Topics/groups/transactional IDs and permissions | Raw event streams may hold stale data/PII |

### 29.1. Limits of Table/Collection Names

If multi-tenant data resides in one collection, granting `find` does not restrict each request to its own tenant. Application authorization or properly supported engine-native row/field controls are required.

### 29.2. Key Prefixes Are Untrusted Tenant IDs When Client-Controlled

Suppose a Redis service uses `tenant:{tenantId}:session:{id}` yet accepts any `tenantId` from the caller; the ACL role only bounds the shared prefix. Unless `tenantId` comes from an authenticated principal, an attacker can touch another tenant's keys.

### 29.3. Multiple Versions/Indices

During a v2 schema rollout, runtime roles may need to read both v1 and v2 indices while rolling out. Grant time-windowed rights, update policies upon cutover, and retire legacy grants on schedule instead of leaving them forever.

## 30. Reconciliation Permissions for Encrypted Data

Sometimes reconciliation only needs checksums or versions, not plaintext.

### 30.1. Compare Hashes Instead of Full Payloads

Suppose source and target both store a canonical hash of selected fields:

```text
source: id=O42, version=20, contentHash=H(...)
target: id=O42, version=20, contentHash=H(...)
```

Recon compares versions/hashes to detect drift, opening detailed read access only for the subset needing investigation.

### 30.2. Never Hash Arbitrary Raw JSON

JSON field order, float formatting, timezones, or encodings can differ while carrying identical semantics. Define a stable canonicalization/hashing contract covering the exact fields belonging to business integrity.

### 30.3. Hashes Do Not Prove the Source Is Right

Two stores sharing the same hash over wrong data are still wrong; hashing unnecessary PII into inputs can also create privacy/compliance issues. Use hashes as a reconciliation aid, not a substitute for domain invariants or audits.

### 30.4. Keyed Digests and Sensitive Lookups

Hashes of emails/phones are not automatically anonymous. If using digests for correlation, consider keyed HMACs, secret lifecycles, access control, and deletion rules. Recon roles should not receive KMS Decrypt across all backups merely to compare hashes.

### 30.5. Data Lineage

Findings should record source, cutoff, version, and checksum algorithm version. If the canonicalization algorithm changes, differing hashes do not automatically mean data drift. Distinguish `hashSchemaVersion` from DB record revision.

## 31. Java Workflow Separating Read-Only Reconciliation and Scoped Repair

Given source `orders` and target `order_search`, split into two executables.

### 31.1. Reader Interface

```java
import java.util.List;

public interface ReconReader {
    List<OrderProjectionDifference> compare(
        String tenantId,
        String rangeStart,
        String rangeEnd
    );
}

public record OrderProjectionDifference(
    String entityId,
    long sourceVersion,
    long targetVersion,
    String differenceType
) {}
```

The reader receives only read-privileged dependencies. If a compiler or DI container hands it a `MongoClient` with full admin credentials, the `ReconReader` interface alone gives zero protection; a **real database role** enforcing denies is required.

### 31.2. Findings Writer

```java
public interface FindingWriter {
    void record(
        String reconciliationRunId,
        OrderProjectionDifference difference
    );
}
```

This writer may only write to `reconciliation_findings` collections/tables, sharing no credentials with source CRUD.

### 31.3. Repair Plan DTO

```java
import java.time.Instant;

public record RepairPlan(
    String planId,
    String tenantId,
    String entityId,
    long expectedSourceVersion,
    long expectedTargetVersion,
    String action,
    String approvalId,
    Instant expiresAt
) {}
```

A plan is not an arbitrary script. In real implementations, `action` should be an allowlisted enum (`REBUILD_SEARCH_DOC`, `REPLAY_EVENT`, etc.) rather than a free-form string.

### 31.4. Repair Executor (Conceptual Logic)

```java
public final class ScopedRepairService {
    private final SourceReader authoritativeSource;
    private final TargetRepairWriter target;
    private final ApprovalVerifier approvals;
    private final AuditRecorder audit;

    public ScopedRepairService(
            SourceReader authoritativeSource,
            TargetRepairWriter target,
            ApprovalVerifier approvals,
            AuditRecorder audit) {
        this.authoritativeSource = authoritativeSource;
        this.target = target;
        this.approvals = approvals;
        this.audit = audit;
    }

    public boolean apply(RepairPlan plan) {
        approvals.requireApprovedAndNotExpired(plan);

        // Do not trust stale reports; re-read authoritative state.
        SourceOrder latest = authoritativeSource.load(
            plan.tenantId(), plan.entityId()
        );

        if (latest.version() !=
                plan.expectedSourceVersion()) {
            return false; // Plan is stale; requires re-review.
        }

        boolean updated = target.compareAndReplace(
            plan.tenantId(),
            plan.entityId(),
            plan.expectedTargetVersion(),
            latest.asProjection()
        );

        audit.recordRepairOutcome(
            plan.planId(), updated, latest.version()
        );
        return updated;
    }
}
```

This is **pseudo-production Java**: `SourceReader`, `TargetRepairWriter`, `ApprovalVerifier`, `AuditRecorder`, and `SourceOrder` are application interfaces/types to implement. Production safety also requires transaction/outbox semantics, idempotency, unknown-commit reconciliation, and durable auditing of failed steps alongside DB authorization.

### 31.5. Never Invoke Repair Under the Recon Reader's Role

If recon code also holds a `TargetRepairWriter` with repair secrets, a bug or compromise can invoke the writer unexpectedly. Use separate processes/workloads, roles, approvals, and network policies.

### 31.6. Expiry and Scope

Repair plans have `expiresAt` and approved IDs. Repair actors should receive time-bound roles; application-level validation **never replaces** resource-scoped IAM/DB permissions.

### 31.7. Unknown Outcomes

A `compareAndReplace` timeout after writing may still have committed. The executor must query target status or a repair ledger instead of blindly generating a new plan and overwriting. Audit `UNKNOWN` and reconcile before retrying.

## 32. Financial Reconciliation: Read-Only First, Ultra-Narrow Repair Rights

A monetary reconciliation bug can trigger erroneous ledger entries or duplicate refunds.

### 32.1. Define Authority

Example:

```text
Payment provider settlement -> authoritative external fact
Payment ledger               -> internal authoritative accounting state
Order read model             -> derived view
Search index                 -> derived view
```

If a search index misses a payment status, repairing the target from the ledger is safe. If the payment ledger and provider disagree, never blindly overwrite history with the latest provider webhook.

### 32.2. Never Auto-Apply Arbitrary ± Adjustments

Finding a 10,000-unit gap does not justify inserting a +10,000 payment transaction. Distinguish reversals, refunds, captures, and pending/unknown outcomes.

### 32.3. Two-Person Workflows

High-value financial corrections call for independent reviewers, thresholds, settlement evidence, and append-only ledger adjustments rather than in-place updates where the domain requires it.

### 32.4. Read-Only Needs Minimal Sensitive Data

Recon only compares `paymentId`, `status`, `amountMinor`, `currency`, and `providerReference` per policy; no full card data is needed. Protect exports and findings.

### 32.5. Audits Must Never Mask Discrepancies

Never log `SUCCESS` simply because the script exited cleanly. Record open/resolved/escalated findings, approvals, and post-correction verification.

## 33. Permission Testing: Positive and Negative Authorization Tests

Policies existing on paper are insufficient. Test with the **real workload principal's credentials** for both allowed and denied commands.

### 33.1. Positive Tests

Runtime app examples:

- Can read designated orders.
- Can insert orders in the right collection/table.
- Can conditionally update state.
- Can emit outbox events per transaction design.
- Can read/write via designated KMS grants/endpoints.
- Executes under the workload role (not an admin key).

### 33.2. Negative Tests

Runtime app examples:

- Cannot drop databases/tables.
- Cannot create indices, users, or roles.
- Cannot read backup vaults or admin secrets.
- Cannot access another service's collections/tables.
- Cannot restore or export full datasets.
- Cannot delete audit logs.
- Cannot assume admin roles.
- Cannot write outside resource scope.

### 33.3. Testing the Recon Role

- Reads exact needed source/target fields.
- Writes findings to an isolated store.
- **Denied** updating/deleting source records.
- **Denied** updating target projections.
- **Denied** unneeded KMS decrypt on backups.
- **Denied** arbitrary exports/shares.
- Tests scan throttling and pagination per policy.

### 33.4. Testing the Backup Role

- Creates backups using the real backup mechanism.
- Backups are encrypted and sent to locked destinations.
- Cannot overwrite production via restore.
- Cannot delete backups or vaults.
- Cannot send archives to foreign buckets/accounts.
- Cannot modify security policies.
- Tests restores using a **separate restore role**, never borrowing the backup role.

### 33.5. Testing the Migration Role

- Approved migration commands succeed.
- Cannot grant users/roles unless required.
- Cannot alter backup retention if out of scope.
- Sessions expire after the window.
- Cannot be assumed by the runtime app.

### 33.6. Testing the Restore Role

- Restores into allowlisted **sandbox destinations**.
- Cannot restore into production without elevated approval.
- Cannot delete source snapshots.
- Cannot access out-of-scope backups.
- Requests and outcomes are fully audited.

### 33.7. Never Run Destructive Negative Tests on Production

A test trying `DeleteTable` or `dropDatabase` will succeed if a policy was accidentally left wide open! **Run only in isolated test environments**, or use IAM policy simulators/dry-runs and policy evaluation rather than sending live destructive commands.

### 33.8. Unit Mocks Are Not Enough for RBAC/IAM

Mocking `when(db).thenThrow(Unauthorized)` only tests application error mapping. Real authorization requires staging/test principals, resources, and real engine configurations.

## 34. Production-Like Test Environments That Stay Safe

### 34.1. Create Dedicated Test Resources

```text
test account/project
  DynamoDB OrdersTest
  MongoDB orders_test
  Redis namespace test:*
  BackupVault test-backups
  KMS Key test-backup-key
```

Never use production credentials for tests with mutate/delete/restore capabilities.

### 34.2. Multi-Layer Testing

| Layer | Objective |
|---|---|
| Unit | Authorization mapping, plan validation, approval state |
| Engine integration | DB role restrictions across collections/tables/keyspaces |
| Cloud IAM tests | Actual role trust, ARNs, conditions, and KMS |
| Secure staging | Network endpoints, TLS, secrets, identity rollout |
| Restore drill | Backup completeness, decryption, recovery |
| Chaos/security drills | Credential revocation, KMS access denied, blocked egress |
| Audit review | Grant changes and principal traceability |

### 34.3. Never Use Developer Admin Users to "Test the App"

If app tests run as admin, they only prove admin can query. They prove neither that the runtime role has sufficient rights nor that dangerous rights are absent.

### 34.4. Verify Denies Happen for the Right Reason

For example, a `GetItem` denial might stem from a missing KMS grant or a policy condition; distinguish:

- Network connection failure.
- Authentication failure.
- Authorization denied.
- Resource not found.
- Business conditional failure.
- Capacity throttling.

Never treat every error as "permission test passed."

### 34.5. Observe Expected Denies

Negative authorization tests should tag "expected DENY" so security monitoring does not treat them as production attacks. Yet identical denials outside test identities/windows must trigger alerts and reviews.

## 35. When One Service Needs Both Read-Only and Write Scopes

A service may expose several endpoints, e.g.:

```text
GET /orders
POST /orders
GET /orders/export
```

It does not necessarily need one super-role for the entire service.

### 35.1. Split Workloads by Risk

- `orders-read-api`: read-only.
- `orders-command-api`: conditional create/update.
- `orders-export-job`: scoped export, approvals/limits.
- `orders-admin-console`: never uses runtime credentials.

This adds operational complexity while shrinking blast radius.

### 35.2. Account Separation vs. Process Separation

If both read and write clients run in the same JVM holding both credentials, any RCE inside that JVM can exercise both. **Two client objects with different roles do not create process isolation.**

When the threat model demands hard isolation, use separate workloads/pods/VMs/accounts and network boundaries.

### 35.3. One Service with One Role Can Still Make Sense

Not every endpoint needs splitting into its own microservice. If one trusted workload requires a narrow set of rights, a single role can be sensible. Decide based on risk, team ownership, scale, and operational cost.

### 35.4. Never Use "Double Roles" to Bypass Review

If a developer attaches both `orders_read` and `orders_admin` to the app principal, effective rights are the union; the read role name provides zero actual restriction.

## 36. Tenant and Environment Scoping

### 36.1. Tenant Isolation Is a Separate Policy

Collection-level DB roles do not distinguish end users. A Java service able to reach orders across tenants must enforce:

- Authenticated tenant ID.
- Query filters/partition key constraints.
- Tenant-specific encryption/access policies where needed.
- Response field filtering.
- Tenant-aware auditing.
- Negative cross-tenant tests.

### 36.2. IAM Condition Keys Help but Do Not Replace Data Modeling

If the DynamoDB partition key is `tenantId` and principal/session tags are properly authenticated, leading keys can be constrained via matching policies. If the data model or query paths do not align, never rely on that condition to assume items are isolated.

### 36.3. Multi-Tenant Backups Have Broad Scope

A whole-table snapshot spans multiple tenants. Never give tenant admins whole-table backup rights and treat that as tenant-scoped export. Use controlled logical exports or storage-level isolation where appropriate.

### 36.4. Production and Staging Must Never Share Secrets

Staging environments are typically easier to reach; reusing production DB passwords or backup encryption keys lets staging compromises reach production. Separate identities, keys, and resources.

### 36.5. Cross-Account DR

DR accounts often receive cross-account backups; configure trust, vault policies, and KMS grants carefully. Verify data residency and privacy obligations before copying across regions.

## 37. Managing Permission Changes with GitOps/IaC

Permissions should be reviewed like source code, not clicked in consoles.

### 37.1. Versioned Policy Changes

Example pull request updating a policy:

```text
Before:
  dynamodb:GetItem, dynamodb:Query

After:
  dynamodb:GetItem, dynamodb:Query, dynamodb:UpdateItem
```

Reviews should answer:

- Which feature needs `UpdateItem`?
- Which resources/tables/indices?
- Are condition expressions/CAS enforced in the app?
- Are principals/environments bounded?
- Are destructive actions covered by deny tests?
- Is there an expiry if this is a migration grant?

### 37.2. Static Policy Linting

Flag patterns like:

- Unjustified `Action: "*"` or `Resource: "*"`.
- Admin/root roles bound to runtime workloads.
- Overly broad cross-account trusts.
- Wildcard secrets manager reads.
- Writing backups to arbitrary object storage locations.
- KMS decrypt across all keys.
- Roles allowed to modify their own policies.
- DB roles unnecessarily allowing `dropDatabase`/`AUTHORIZE`.

### 37.3. Policy Drift

Operators editing IAM/DB roles directly during an incident cause IaC to diverge from effective permissions. Run scheduled drift detection, auditing, and governed reconciliation rather than blindly reverting mid-incident before assessing risk.

### 37.4. Roll Back Permissions and Code Together

If new code accesses an extra table, rolling back code allows removing that table permission once no workers still use it. Never strip permissions before rolling deployments complete; equally, never leave legacy grants forever.

### 37.5. Clear Ownership

Every privileged role needs an owner, purpose, approved resources/actions, expiry/review cadence, test evidence, and incident contact.

## 38. Periodic Access Reviews and "Toxic Combinations"

Individual permissions may look reasonable yet combine dangerously.

| Combination | Risk | Control |
|---|---|---|
| Backup read + arbitrary external write | Exfiltration | Restrict destination + egress |
| Create backup + share snapshot | Cross-account data leak | Vault/resource policies |
| Restore + production overwrite | Data destruction | JIT + sandbox-first |
| Read sensitive table + decrypt all keys | Broad plaintext access | Scoped KMS/data permissions |
| App write + schema admin | Abuse/error impact widens | Separate migration |
| Recon read + repair write | Unreviewed mass modification | Separate identities/approval |
| IAM PassRole + create arbitrary job | Privilege escalation | Role allowlist/trust |
| Secret read + admin DB password | Indirect DBA | Secret namespace restrictions |
| Grant permissions + delete audit | Concealed privilege changes | Independent audit admin |
| Backup delete + alter retention | Destroy recovery capability | Two-person control/WORM |
| Migration job trigger + arbitrary script upload | Remote admin via pipeline | Artifact signing/review |
| Write source + write target + edit findings | Self-validated tampering | Independent verification |
| Production data access + broad staging access | Uncontrolled copying | Environment separation |
| Create KMS grants + read backup | Indirect decrypt/exfiltration | Key policy review |

### 38.1. Effective Permissions Are the Union, Not the Role Label

A principal holding one read-only role and one admin role effectively holds admin rights. Review IAM policies, inherited DB roles, and secret access as a single graph.

### 38.2. Time Limits Do Not Erase Permanent Changes

JIT admin open for 30 minutes still allows an attacker to mint a long-lived access key that survives session expiry. Audit newly created credentials, roles, and grants and revoke them completely.

### 38.3. Review Beyond Human Users

Service accounts, CI runners, data export jobs, retired workloads, and backup agents are easily forgotten. Inventory every principal with access to NoSQL or backups.

## 39. Runbook: Leaked Application Credential

Suppose the `order-api-prod` secret leaked in CI logs.

### Step 1 — Determine Scope

- Which principal, service, and environment owns the credential?
- Which DBs/tables/collections/actions are allowed?
- Can it read secrets, backups, or assume other roles?
- Does it span multiple tenants?
- Does the attacker have a reachable network path?

### Step 2 — Block Access

Revoke/rotate the secret, invalidate sessions where possible, disable the compromised principal, or restrict network access. Handle graceful rotation if rapid coordination preserves availability safely.

### Step 3 — Inspect Events

Examine audit logs: logins, anomalous reads/scans, exports, writes, new users/roles, backups, IAM grants, KMS decrypts, unusual egress.

### Step 4 — Verify Data and Correctness

- Were records modified or deleted?
- Was sensitive data exported?
- Were backups/restores or indices altered?
- Can operation ledgers and CDC aid reconciliation?
- Is a controlled reconciliation/rebuild needed?

### Step 5 — Reissue Proper Credentials/Permissions

Issue new credentials via secrets manager/workload identity. Never fall back to admin just to "bring the system back fast" unless genuinely required.

### Step 6 — Preserve Evidence

Retain logs/audits per policy and incident workflows. Attackers may try to erase tracks, making independent audit sinks and retention critical.

### Step 7 — Fix Root Cause

Fix CI masking, repo secret scanning, deployment policies, secrets rotation, least privilege, network egress, monitoring, and response runbooks.

### Step 8 — Post-Incident Review

Assess real blast radius, what policies blocked, remaining toxic combinations, and re-drill credential revocation.

## 40. If Backup Credentials Leak: Different Risks Than App Credentials

Suppose the `backup-nightly` job reads snapshots and writes to a backup vault, and an attacker obtains its credentials.

### 40.1. First Investigative Questions

- Can the role read the plaintext source database?
- Can it create new backup snapshots?
- Can it copy/share backups to another account?
- Can it change destination buckets/vaults?
- Does it hold `kms:Decrypt` or grant-creation rights?
- Can it delete backups, alter retention, or disable PITR?
- Can it restore into an attacker-controlled table/cluster?
- How long do the credentials remain valid?
- Is there outbound egress to the Internet or external storage?

### 40.2. Why Separating Backup and Restore Helps

If the backup role can only write backups into a locked vault and **cannot** restore, copy, share, or delete, attackers have far fewer destructive or exfiltration paths. Still inspect service APIs and resource/KMS policies to prove this; no role name protects by itself.

### 40.3. Response

1. Disable/revoke credentials and pause the job as needed.
2. Inspect the backup schedule and backups created during the exposure window.
3. Check for unusual snapshots, exports, or vault policy edits.
4. Review KMS usage and cross-account accesses.
5. Protect/freeze audit evidence.
6. Verify the latest clean backup and restore viability.
7. Reissue scoped roles/credentials.
8. Run a sandbox restore drill to confirm RPO/RTO.
9. Report data exposure per incident/privacy policies if applicable.

### 40.4. The Opposite Failure: Under-Privileged Backup Role

If a backup job fails due to missing permissions after tightening roles, **never immediately grant admin**. Pinpoint the exact denied API/metadata/KMS operation and resource scope, test in staging with the backup role, and add only what is truly needed.

## 41. When Reconciliation Finds Millions of Mismatched Records

A recon job compares source order data and search projections and finds 2 million version mismatches overnight.

### 41.1. Never Immediately Grant Write Access to the Recon Job

Discrepancies may stem from:

- Consumer lag relative to watermark.
- Non-aligned snapshot/read cutoffs.
- CDC retention gaps.
- Projection schema evolution.
- Key/tenant normalization mismatches.
- A failed batch of target updates.
- A recent source restore.
- A report bug comparing timestamps, schemas, or field order wrongly.

If the recon job can write to targets, a bug can corrupt data further and hide the root cause.

### 41.2. Diagnostic Workflow

1. Throttle/bound scans to protect source load.
2. Pick consistent cutoffs and sample by partition/tenant.
3. Compare source versions, target versions, event IDs, and deletion markers.
4. Inspect CDC/outbox lag, DLQs, and data retention.
5. Classify drift: `STALE_TARGET`, `MISSING_TARGET`, `INVALID_TARGET`, `EXTRA_TARGET`, `SCHEMA_MISMATCH`.
6. Emit findings with provenance and checksums.
7. Assess blast radius and business impact.
8. Propose remediation (replay, rebuild, targeted conditional writes).
9. Approve separately per scope/threshold.
10. Repair executor applies changes with CAS/version guards and post-verification.

### 41.3. Mismatches Do Not Always Require Writes

If target is v19 while source is v20 and the CDC consumer lags by 10 seconds inside a 60-second SLO, waiting may suffice. If the source record was deleted yet sensitive data lingers in the target, prioritize authorization/fail-closed protection to prevent exposure, then fix the pipeline.

### 41.4. Rebuilds Are Privileged Tasks

A reindex job may need to create new indices, bulk-write, switch aliases, and drop old indices. It **must not use the read-only recon role**, nor share the production search API identity.

### 41.5. Safeguards Against Over-Correction

Repair plans require max records, resource prefixes, version ceilings/cutoffs, rate limits, dry runs, pause/abort controls, idempotency, and auditing. Never run NoSQL equivalents of `UPDATE ... WHERE 1=1` across millions of records without guards.

## 42. Plan to Migrate from One Shared Admin Account to Scoped Roles

Many teams run systems on one overly powerful credential. You cannot simply delete that account without knowing who uses it.

### Phase 1 — Inventory

List:

- Java services and background workers.
- Cron/backup jobs, scripts, and manual tools.
- CI/CD and migration jobs.
- BI/reconciliation consumers.
- Vendor integrations.
- Secrets stores and environments.
- Collections/tables/keyspaces/indices and API operations.
- Backup vaults, KMS keys, and destinations.
- Human accounts and inherited grants.

Produce a table: **principal → task → required resource/action → credential source → owner**.

### Phase 2 — Observe Actual Usage

Record actual DB commands/API calls, IAM evaluation/audit logs, and query shapes over a representative period without logging sensitive data. Watch for seasonal jobs like monthly billing, quarterly backups, or rare restores absent from a normal week.

### Phase 3 — Design the Role Matrix

Create:

```text
order-runtime-rw
orders-migration
orders-backup
orders-recon-read
orders-repair
orders-restore
orders-audit-read
```

and constrain by environment, resource, data sensitivity, network, and time.

### Phase 4 — Build and Test New Roles in Test/Staging

- Positive tests for needed behavior.
- Negative tests for dangerous actions.
- Backup jobs succeeding via the right mechanism.
- Sandbox restores using a dedicated role.
- Recon reading only approved datasets and writing findings.
- Repair executing approved plans + CAS.

### Phase 5 — Migrate Workload by Workload

1. Inject the new secret/assumed role into one service.
2. Canary a subset of instances.
3. Monitor authorization errors, query failures, and pool reconnects.
4. Roll out fully.
5. Move to the next job.
6. Audit principals to confirm zero remaining usage of the old credential.

### Phase 6 — Revoke the Shared Admin Credential

Do not revoke while dependencies remain unmigrated. Once verified no valid actor still uses it:

- Disable/revoke.
- Rotate any leaked/known secrets.
- Remove from CI, configs, and local environments.
- Update runbooks and documentation.
- Alert if the old account is ever attempted again.
- Maintain break-glass under its own policy without reusing the old secret.

### Phase 7 — Prevent Regression After Migration

Permissions drift as new features ship. Enforce policy-as-code reviews, scheduled access recertification, CI authorization tests, and audit alerts to prevent a second "shared admin" from emerging.

## 43. Task- and Resource-Based Controls: Sample Policy Contract

Before translating a role into IAM/DB commands, write a readable policy specification for review.

```yaml
principal: orders-recon-prod
owner: data-platform
environment: production
purpose: "Compare source orders with search projection"
allowed:
  - action: read
    resource: "orders.orders"
    fields: ["tenantId", "orderId", "revision", "status"]
  - action: read
    resource: "search.orders_projection"
    fields: ["tenantId", "orderId", "sourceVersion", "status"]
  - action: insert
    resource: "ops.reconciliation_findings"
denied_by_design:
  - update source orders
  - delete source orders
  - update search projection
  - restore backup
  - modify database roles
  - read secrets
  - copy data to arbitrary external destinations
network:
  source: "authorized recon workload"
  destinations: ["orders-read-endpoint", "search-read-endpoint", "findings-store"]
lifecycle:
  credentials: "short-lived workload identity"
  review: "periodic"
  audit: true
```

This is a **contract description**, not syntax directly enforced by every engine. Specifically, MongoDB roles or Cassandra `SELECT` may **not enforce the field-level allowlist** from the YAML above; where unsupported, use views/derived datasets, application projections, authorization layers, or storage separation.

### 43.1. Every Permission Needs a Reason

For example, what business purpose does `dynamodb:Scan` serve? How long does it run, on which table, under what throughput cap, and to what destination? If you cannot answer, there is no justification to grant it.

### 43.2. Understand the Impact of Explicit Denies

Overly broad denies can block system operations needed by managed services. Test policies with real workloads and managed service roles, not just syntax checks.

### 43.3. Effective Permissions Override Declared Policies

Beyond the policy file, check:

- Role inheritance/group grants.
- IAM trust paths.
- Resource policies.
- SCPs/permission boundaries.
- KMS grants.
- Secrets access.
- Backup copy/share permissions.
- Network/egress.
- Actual runtime principals.

If a principal has multiple paths to the same action, it remains permitted if any path allows it without an applicable explicit deny.

## 44. Monitoring and Detecting Privilege Abuse

Even a well-separated permission model must track who uses privileges and when.

### 44.1. Events Worth Tracking

- DB user/role creation/deletion, grants/revocations.
- Runtime principals running unexpected DDL commands.
- Recon roles receiving authorization denials when attempting source updates.
- Backup roles invoking out-of-policy restore/share/copy calls.
- Anomalous spikes in KMS decrypt volume.
- Backup deletions or retention policy changes.
- Unusual export dataset sizes or destinations.
- New cross-account role assumptions.
- Admin/JIT sessions opened outside approved windows.
- Restore targets pointing at production resources.
- Large scans and data egress spikes.
- Repair runs exceeding record thresholds.
- Unauthorized role changes post-deploy.
- Access from anomalous regions, IPs, or namespaces.
- IaC drift compared to effective grants.

### 44.2. Permission-Focused Metrics and Alerts

Conceptual metric examples:

```text
security_permission_denied_total{
  workload="orders-recon",
  action_class="write"
}

backup_job_success_total{
  backup_plan="orders-daily"
}

restore_drill_age_days{
  environment="dr-sandbox"
}

reconciliation_findings_total{
  difference_type="STALE_TARGET"
}

privileged_session_open_total{
  role_class="break_glass"
}
```

Never place raw user, token, or order IDs into metric labels. Use low-cardinality dimensions and inspect protected logs/audits for deep investigation.

### 44.3. Denials Can Be Healthy Signals

If a runtime app attempts `DropTable` and gets denied, the permission boundary worked. Still alert security: **why did the app attempt DropTable?** It could be a bug, unsafe migration code, or an intrusion.

### 44.4. Monitoring Does Not Replace Enforcement

A dashboard alerting "a backup was copied to an unknown account" after the copy finishes is far weaker than resource/KMS policies blocking the copy upfront. Design **prevent → detect → respond**, not detect alone.

### 44.5. Audit Logs Must Resist Tampering

Audited actors must never be able to delete audit records arbitrarily. Use independent storage/collectors, retention, access reviews, and incident evidence policies.

## 45. Detailed Authorization Test Suite

### Case 1 — Runtime Reads Permitted Resources

`orders-api-prod` reads `orders` successfully. Run the test under the real role, not developer admin.

### Case 2 — Runtime Cannot Create Indices

`orders-api-prod` attempts `createIndex` on a sandbox collection and must be denied.

### Case 3 — Runtime Cannot Drop Tables

Verify via policy simulator, test-only DB, or isolated environment; **never send destructive commands to production**.

### Case 4 — Runtime Cannot Read Backup Secrets

Service credentials cannot read `backup-vault-key` or admin secrets.

### Case 5 — Recon Role Is Read-Only

Reads source/target and writes findings cleanly; updates/deletes against source and target are denied.

### Case 6 — Recon Cannot Export Arbitrarily

A recon script attempting to write CSVs to non-allowlisted external storage must be blocked.

### Case 7 — Backup Writer

Job creates snapshots/writes archives cleanly; backup deletion and production restore are denied.

### Case 8 — Cross-Account Backup Copy

Copying to the approved DR vault succeeds; copying to an unapproved account is denied.

### Case 9 — Sandbox Restore

Restoring into an isolated destination succeeds; overwriting production without approval is denied.

### Case 10 — KMS Decrypt

Restore role decrypts only in-scope backup keys; decrypting another workload's key is denied.

### Case 11 — Role Trust

Recon workload cannot assume admin or repair roles outside approved workflows.

### Case 12 — Secret Rotation

After rotation, runtime keeps connecting; old credentials are revoked and stop working permanently.

### Case 13 — App Credential Leak

Simulate a credential compromise in staging; verify blast radius and blocked actions without touching prod.

### Case 14 — Backup Credential Leak

Verify the job cannot share, delete, or restore arbitrary backups; inspect audit destinations.

### Case 15 — MongoDB RBAC

`orderApiRuntime` runs find/insert/update on designated collections; cannot create users or drop collections.

### Case 16 — DynamoDB IAM

Service runs `GetItem/Query/PutItem/UpdateItem` on the right table; cannot run `DeleteTable`/`RestoreTableFromBackup`/arbitrary exports.

### Case 17 — Cassandra MODIFY

Test `MODIFY`'s real behavior across insert/update/delete in a sandbox and document limits of granular controls.

### Case 18 — Redis ACL

`orders_api` runs only granted commands and key patterns; `FLUSHALL`, `CONFIG`, `ACL`, and arbitrary Lua are denied unless needed.

### Case 19 — Multi-Tenant

Same order ID across two tenants. Even with collection permissions, runtime must enforce authenticated tenant scope to block cross-tenant reads/updates.

### Case 20 — Migration Deployment

Migration role creates indices cleanly; runtime app needs no admin. Once the JIT session expires, the migration principal loses elevated rights.

### Case 21 — Stale Repair Plan

Plan built for target version 19 while target has reached 21. CAS rejects it without overwriting.

### Case 22 — Duplicate Repair Retry

Repair update commits while ACK is lost; retrying with the same plan ID produces no second side effect.

### Case 23 — Privacy Deletion During Restore

Restore an old backup into a sandbox; apply the deletion ledger before the restored source serves production.

### Case 24 — Recon Scan Load

Job scans 10 million records within bounded read capacity/parallelism without pushing API p99 over threshold.

### Case 25 — Audit Tampering

Repair account cannot delete or modify audit records or storage retention.

### Case 26 — IaC Drift

Someone attaches a broad role directly; drift detection and reviews catch it.

### Case 27 — Supply-Chain Migration

CI runner can trigger migrations for approved artifacts; cannot inject arbitrary scripts under an admin service role.

### Case 28 — Disaster Recovery Drill

Restore using exact restore identity, encryption keys, schemas/indices, and checksums; measure real RPO/RTO.

### Case 29 — Quotas/Retention

Backup writers cannot shorten retention to erase history; lifecycle belongs to an independent policy.

### Case 30 — Operational Incident

When an unexpected IAM deny breaks an app, the team does not grant `*:*`. They identify the exact action/resource and grant minimal scope through change control.

## 46. Hands-On Exercises

### Exercise 1 — Splitting a Shared Account

A Java service, backup cronjob, and recon script all share `db_admin`.

**Task:** propose new identities, minimal privileges, secrets sources, and a rollback plan for the transition.

### Exercise 2 — MongoDB Custom Roles

An application only needs `find`, `insert`, and `update` on `orders`, with no deletes.

**Task:** write `createRole` and negative tests for `remove`, `dropCollection`, and `createUser`.

### Exercise 3 — Cassandra MODIFY

A role is granted `MODIFY` to update orders.

**Task:** explain how it goes beyond updates and how to limit blast radius without per-mutation-type DB grants.

### Exercise 4 — DynamoDB IAM

A role holds `dynamodb:*` on `Resource:"*"`.

**Task:** trim down to `GetItem`, `Query`, `PutItem`, and `UpdateItem` on the right table/index; list unneeded backup/restore/DDL actions.

### Exercise 5 — DynamoDB Tenant Scope

The partition key is `tenantId`. The app gets the tenant from the authenticated principal.

**Task:** evaluate using `dynamodb:LeadingKeys`/principal tags and identify access patterns where that condition is insufficient.

### Exercise 6 — Redis ACL

A cache client only uses `GET`, `SET`, and `EXPIRE` on `orders:cache:*`.

**Task:** build an ACL rule starting from deny-all, omitting `FLUSHALL`/`CONFIG`, and verify in a Redis sandbox.

### Exercise 7 — Backup Exfiltration

A backup role only has `CreateBackup` yet can also copy/share snapshots to an external account.

**Task:** explain why it remains dangerous and design resource/vault/destination controls.

### Exercise 8 — KMS Separation

A backup vault is encrypted with `K_backup`.

**Task:** define who gets Encrypt/GenerateDataKey/Decrypt/CreateGrant/DeleteKey and which privileges require separate approval.

### Exercise 9 — Overwriting Production on Restore

A restore job can select an arbitrary target database.

**Task:** design a destination allowlist, sandbox-first flow, approval, audit, and cutover.

### Exercise 10 — Recon Reader

A job compares `orders` and `order_search` by `sourceVersion`.

**Task:** build a read/write permission matrix and a findings model that avoids exposing raw customer data.

### Exercise 11 — Recon False Positives

Source is version 20, search target is version 19, and CDC lag is within SLA.

**Task:** choose watermarks/cutoffs, wait windows, and criteria for creating a repair plan.

### Exercise 12 — Repair CAS

A plan was approved at target v19, yet by apply time target is v21.

**Task:** write the condition preventing overwriting the newer version and specify retry behavior when commit outcomes are unknown.

### Exercise 13 — Financial Reconciliation

The payment ledger and external settlement amounts differ.

**Task:** explain why you must not blindly post credit/debit entries to make "the two numbers match," and design review, adjustment events, and auditing.

### Exercise 14 — Indirect Privilege Escalation

A recon principal has no DB write access yet can read the `orders_admin_password` secret.

**Task:** determine effective privilege and the remediation policy.

### Exercise 15 — IaC Review

A PR grants `iam:PassRole` and permission to create export jobs.

**Task:** analyze exfiltration/privilege escalation paths, trust conditions, and approvals.

### Exercise 16 — Credential Rotation

MongoDB runtime clients use connection pools, and the password is rotated.

**Task:** design a two-phase rollout, revocation of the old secret, health checks, and auditing.

### Exercise 17 — Multi-Tenant Backups

A customer requests an export of their tenant's data, while snapshots hold multiple tenants.

**Task:** explain why full snapshots cannot be shared and how to build a secure scoped export.

### Exercise 18 — Independent Auditing

A repair actor can both edit orders and delete logs.

**Task:** design an append-only audit sink/independent RBAC and dual control.

### Exercise 19 — Break-Glass

A DB cluster suffers an outage requiring an urgent restore.

**Task:** outline incident tickets, MFA/JIT, time-bound roles, sandbox verification, revocation, and postmortem.

### Exercise 20 — Restore After Privacy Deletion

An old backup holds records deleted at a user's request.

**Task:** design a suppression/deletion ledger, pre-cutover checks, and retention policies.

### Exercise 21 — Secret in CI Logs

A MongoDB URI with credentials is printed in build logs.

**Task:** list containment, rotation, scope review, auditing, and security hardening steps.

### Exercise 22 — Recon Performance

A recon scan quadruples API p99 latency.

**Task:** apply rate limits, bounded pagination, separate capacity, or off-peak scheduling; explain why "read-only" still impacts services.

### Exercise 23 — Deny Tests

An app policy is expected to block `DropTable`.

**Task:** build tests in a sandbox/policy simulator and explain why destructive negative tests must never run in production.

### Exercise 24 — Permission Migration Plan

12 services and 3 background jobs share one database admin user.

**Task:** outline inventory, actual access observation, role matrix, staging tests, canary rollout, credential revocation, and drift detection.

### Exercise 25 — Security Policy Contract

Write YAML specifying that principal `orders-recon-prod` can only read source/target, write findings, and cannot restore/copy backups.

**Task:** specify which parts are enforced by IAM/DB and which require app/egress policies.

### Exercise 26 — Lifecycle Permission Control

A migration needs to create an index within exactly 30 minutes.

**Task:** design JIT credentials, approvals, TTL/session expiry, auditing, and how to confirm the app no longer holds that privilege.

### Exercise 27 — Finding Toxic Permissions

A principal holds `s3:GetObject` on backups, `kms:Decrypt`, and arbitrary network egress.

**Task:** analyze the combined permissions, deny tests, and separation plan.

### Exercise 28 — Complete Matrix

Design a NoSQL architecture comprising MongoDB orders, Redis cache, Cassandra read table, DynamoDB inventory, Kafka CDC, backup vault, and BI.

**Task:** define at least 8 identities, resources/actions, trust boundaries, secret/key access, risks, integration tests, audits, DR, and reconciliation workflows.

## 47. Implementation Checklist

### Role Classification

- [ ] Does each runtime application have its own service identity?
- [ ] Are administration/schema migrations separated from the app?
- [ ] Do backup writers lack default production restore rights?
- [ ] Is restore a rare/JIT role requiring approval?
- [ ] Do recon readers lack source/target write access?
- [ ] Is the repair executor a separate workload/role?
- [ ] Are security audit viewers prevented from modifying/deleting logs?
- [ ] Does every principal have an owner and business purpose?

### Permission Scope

- [ ] Are exact actions mapped to real resources?
- [ ] Are unneeded actions denied: drop, DDL, grant, export, delete?
- [ ] Has combined effective access across multiple roles/policies been inspected?
- [ ] Are `*:*` and root/admin excluded from runtime?
- [ ] Are secrets manager permissions and assume-role paths checked?
- [ ] Are KMS grants/decrypt/copy/share rights checked?
- [ ] Are backup destinations and network egress restricted?
- [ ] Are table/collection permissions distinguished from tenant row-level scope?
- [ ] Are bulk data scans/exports constrained?
- [ ] Are derived stores, logs, and archives also protected?

### Applications and Jobs

- [ ] Does Java code avoid hard-coding admin credentials?
- [ ] Does runtime fail closed when secrets are missing?
- [ ] Is the connection pool/rotation lifecycle designed?
- [ ] Do migration jobs use separate entrypoints/deployments?
- [ ] Does recon only write findings without executing repairs?
- [ ] Do repair plans carry approval, expiry, and allowlisted actions?
- [ ] Do repairs apply CAS and idempotency?
- [ ] Are restores staged into a sandbox before cutover where feasible?
- [ ] Do backup snapshots, retention, and keys meet RPO/RTO?

### Testing

- [ ] Do positive tests run as the real runtime principal?
- [ ] Do negative tests run in sandboxes/simulators, never production?
- [ ] Are MongoDB roles tested against real commands?
- [ ] Are DynamoDB IAM ARNs, actions, conditions, and KMS tested?
- [ ] Are Cassandra `SELECT`/`MODIFY` limits understood?
- [ ] Are Redis ACL command/key permissions tested?
- [ ] Are recon write/update/delete denials verified?
- [ ] Are unauthorized backup shares/copies verified blocked?
- [ ] Are arbitrary production overwrites by restore roles blocked?
- [ ] Are cross-tenant isolation and PII minimization tested?
- [ ] Have restore drills been practiced with the real identity and keys?

### Operations / Security

- [ ] Is MFA/JIT/break-glass auditing in place where needed?
- [ ] Are secrets rotated and expired automatically?
- [ ] Are policy-as-code reviews and drift detection active?
- [ ] Do grant/role changes and backup exports trigger alerts?
- [ ] Is there an immutable/tamper-resistant audit trail per policy?
- [ ] Do runtime attempts at admin actions trigger alerts?
- [ ] Are key lifecycles, snapshot retention, and privacy deletes inventoried?
- [ ] Do runbooks exist for credential compromises and backup leaks?
- [ ] Is periodic access recertification scheduled?
- [ ] Are toxic combinations across policies and secret access checked?

## 48. References

Commands and permissions in this lesson illustrate principles; before production use, verify **exact engine/version, IAM resource constraints, authentication mode, and backup mechanisms**:

- [NIST SP 800-53 Rev.5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — access control, separation of duties, least privilege, and auditing.
- [NIST Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final) — identity, access boundaries, and continuous verification.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — storing, distributing, rotating, and revoking secrets.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — access control and deny by default.
- [MongoDB Role-Based Access Control](https://www.mongodb.com/docs/manual/core/authorization/) — authorization and resources.
- [MongoDB Create User-Defined Roles](https://www.mongodb.com/docs/manual/tutorial/define-roles/) — custom role privileges.
- [MongoDB Built-In Roles](https://www.mongodb.com/docs/manual/reference/built-in-roles/) — backup/restore, read/write, and cluster roles.
- [MongoDB Security Checklist](https://www.mongodb.com/docs/manual/administration/security-checklist/) — authentication, networking, and auditing.
- [DynamoDB Identity-Based Policy Examples](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/using-identity-based-policies.html) — IAM action/resource/condition patterns.
- [DynamoDB Fine-Grained Access Control](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/specifying-conditions.html) — `LeadingKeys` and conditions.
- [DynamoDB Backup and Restore](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Backup-and-Restore.html) — snapshots/PITR/restores.
- [AWS Backup Documentation](https://docs.aws.amazon.com/aws-backup/latest/devguide/whatisbackup.html) — backup plans, vaults, and restores.
- [AWS IAM Best Practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html) — temporary credentials, least privilege, MFA.
- [AWS KMS Permissions](https://docs.aws.amazon.com/kms/latest/developerguide/key-policies.html) — key policies, IAM, and grants.
- [AWS SDK for Java 2.x Credentials Chain](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/credentials-chain.html) — Java workload credential provider configuration.
- [Apache Cassandra Security](https://cassandra.apache.org/doc/latest/cassandra/managing/security.html) — authentication/authorization and CQL roles by version.
- [Redis ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/) — command/key/channel permissions.
- [Redis Security](https://redis.io/docs/latest/operate/oss_and_stack/management/security/) — networking, authentication, and TLS.
- [OpenSearch Security](https://opensearch.org/docs/latest/security/) — security roles, index access, and auditing.
- [Google SRE Books](https://sre.google/books/) — recovery, operations, incident response, and risk.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — distributed data correctness, recovery, and derived views.

Some documentation URLs may vary by vendor version. When configuring permissions, check the official documentation of **your running deployment** and test in a safe environment before rollout.

## 49. Conclusion

In NoSQL systems, data security is far more than "setting a database password." A service running CRUD, a backup job copying the whole dataset, an admin altering schemas, a recon script reading data, and a restore job bringing history back into production perform **tasks with completely different risk profiles**.

To shrink blast radius and keep data recoverable, design from the start:

1. **Runtime application:** read/write only required resources and actions; zero admin, full-system backup, or restore permissions.
2. **Administration/migration:** separate identities and approval workflows; prefer JIT/time-bound privileges.
3. **Backups:** rights to create/copy backups into locked vaults with encryption, retention, and audits; no default arbitrary restore, delete, or share permissions.
4. **Restores:** dedicated role, defaulting to sandbox restores first; production cutovers require strict controls and verification.
5. **Reconciliation:** read-only on source/target, optionally writing findings to an isolated store; read by watermark with load and PII limits.
6. **Data repair:** approved repair plans, separate executor, authoritative state rechecks, CAS/version guards, and idempotency.
7. **Identity + IAM/DB ACL/KMS/network:** check both direct rights and indirect escalation paths; never trust role names alone.
8. **Auditing and testing:** positive/negative authorization tests under real principals, restore drills, access reviews, and incident runbooks.

Separating privileges carries operational overhead for roles, pipelines, and secrets. Its core benefit is turning a bug, credential leak, or operator mistake from **a system-wide catastrophe** into **an incident bounded within a designed perimeter**.

Test your design with one question:

> **If tomorrow the account running the API, backup job, or recon worker is compromised, what data can the attacker read, edit, export, delete, or restore—and what in the system genuinely blocks the rest without relying on humans reacting in time?**

If you can answer using effective permissions, negative authorization tests, audit evidence, and recovery drills, then **separating application, administrative, backup, and reconciliation privileges** has become real protection rather than just an org-chart diagram.




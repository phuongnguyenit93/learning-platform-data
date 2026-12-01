# Service Accounts, Roles, and the Principle of Least Privilege

A Java API connecting to NoSQL typically runs under a technical identity: a **service account**, database user, IAM role, or workload identity. That identity can read, write, or administer the resources the application needs. If every microservice is given the same `admin` account, a vulnerability in an API that only performs lookups can escalate into **deleting all data**, **reading every tenant's data**, **altering schemas**, or **disabling security controls**.

For example, an e-commerce application has very different tasks:

```text
order-query-api
    -> reads certain tables/collections to view orders.

order-command-api
    -> creates and conditionally updates orders; writes to outbox.

inventory-reservation-worker
    -> reserves/releases inventory via conditional operations.

cdc-projection-worker
    -> reads the change stream, writes read models.

schema-migrator
    -> creates/alters indices, tables, collections, or schemas.

backup-agent
    -> performs backups via approved mechanisms.

security-administrator
    -> creates/revokes permissions, investigates incidents.
```

There is no default reason for all of them to share a principal with administrative privileges across every resource.

The lesson **Database NoSQL → Data Security → Service Accounts, Roles, and the Principle of Least Privilege** guides you on designing machine identities, assigning permissions by function and data scope, implementing them across common NoSQL families, managing credential lifecycles, monitoring privileges, and verifying with both **allow** and **deny** tests.

> Foundational principle: **each workload holds only the permissions it needs, with the narrowest scope, for as long as needed**. Succeeding at connection authentication does not mean broad permissions should be granted. The MongoDB, DynamoDB, Cassandra/ScyllaDB, and Redis examples are illustrative; commands, authorization features, and policies depend on engine version, deployment mode, and vendor. Before production, verify against the official tools and documentation of your actual environment.

---

## 1. What Is a Service Account?

A **service account** is an identity used by an application, server, job, or workload where a human does not directly enter credentials on each run.

Example:

```text
Identity: order-reader-prod
Workload: Java service reading orders
Environment: production
Allowed: read orders_by_customer
Denied: delete orders, change schema, manage users
Credential: managed workload identity or short-lived secret
```

An identity can take many forms:

- Database-native user/role.
- Cloud IAM role assigned to a workload.
- Kubernetes service account bound to a workload identity.
- Short-lived access token or workload credential.
- X.509 client certificate in mTLS where supported by the database.
- Service principal from an identity provider.
- Dedicated account for a connector, backup job, or CDC tool.

**A service account does not mean a file containing a username and password.** Where supported, prefer short-lived identity mechanisms over static secrets.

## 2. Three Questions Before Granting Any Permission

For any access request, separate:

1. **Who is connecting?** The identity of the Java pod, worker, connector, or operator.
2. **What action is requested?** Reading records, conditional writes, deleting, managing indices, taking backups, changing permissions.
3. **On which resource and under what conditions?** Which database, collection, table, index, key prefix, Region, tenant, time window, or network boundary.

General form:

\[
\mathrm{Permit}(principal,action,resource,context)
\]

A grant decision is valid only if every component satisfies organizational policy and the system's actual enforcement capabilities.

Example:

```text
Principal: catalog-search-api-prod
Action: read
Resource: catalog_search_projection
Context: production, approved workload identity
Decision: ALLOW
```

Whereas:

```text
Principal: catalog-search-api-prod
Action: dropCollection
Resource: orders
Decision: DENY
```

## 3. Authentication and Authorization Are Two Distinct Steps

**Authentication (AuthN)** verifies who a party is:

```text
Java service -> MongoDB:
    authenticate as order_reader_prod
```

**Authorization (AuthZ)** decides what that identity is allowed to do:

```text
Can order_reader_prod find() on orders_by_customer?
Can it update() on orders?
Can it createUser()?
```

A system may authenticate successfully yet reject `INSERT`:

```text
Connection established = SUCCESS
SELECT permitted       = YES
UPDATE permitted       = NO
```

That is a sound security configuration, not a connection error.

Never fix an `Unauthorized` error by switching to a `root` user just to make a job pass.

## 4. Database Authorization Differs from End-User Authorization

This is the most frequently confused boundary.

```text
Authenticated User A
    |
    v
Java order-query-api
    |
    v
Database account order-query-prod
    |
    v
NoSQL orders collection
```

The database sees the **workload principal** `order-query-prod`; it does not automatically know that User A may only view Tenant T1's orders.

The application must protect **end-user/tenant authorization**:

```text
User A:
    membership tenant T1
    can view orders for tenant T1 only

Database principal:
    can read collection orders_by_customer
```

If the app takes `tenantId` from the URL and queries without verifying the user is authorized for that tenant, the service account can become a **confused deputy** — using its broad data access on behalf of an unauthorized user.

**The database account's permissions are the workload's ceiling; they do not replace business-layer authorization checks.**

## 5. Least Privilege Across Multiple Dimensions

Least privilege is not merely "read-only instead of read-write."

Consider:

| Dimension | Question |
| --- | --- |
| Principal | Which workload needs the permission? |
| Action | GET/FIND, QUERY, INSERT, UPDATE, DELETE, DDL, or ADMIN? |
| Resource | Which database/collection/table/index/key prefix? |
| Data scope | Which tenant, partition, or record subset? |
| Condition | Allowed to write only when which session/role/workload context holds? |
| Environment | Dev, staging, or production? |
| Time | Permanent permission or time-bound grant for migration? |
| Network | Only from approved workloads/networks? |
| Credential lifetime | Static secret or short-lived token? |
| Propagation | Once revoked, how long do existing connections/sessions remain valid? |
| Audit | Who granted it, why, and when was it used? |

Not every NoSQL engine supports fine-grained conditions or row-level authorization. When the database cannot enforce tenant scope, **combine database restrictions with application-level protections and data layout** — and explicitly document the limits of each layer.

## 6. Default Deny and Allowlisting

A sound policy starts with:

```text
DENY all unless explicitly permitted.
```

Then grant exact permissions:

```text
order-reader:
    ALLOW read orders_by_customer
    DENY writes
    DENY schema changes
    DENY security administration
```

Avoid designs like:

```text
ALLOW all
DENY a few dangerous commands
```

because new commands or endpoints may not appear on the denylist.

Check **engine semantics**: some systems use permission allowlists, while others have deny rules, role inheritance, or grant unions. "Default deny" is the policy goal; actual configuration must follow the engine's real mechanics.

## 7. RBAC: Grouping Permissions into Roles

**Role-Based Access Control (RBAC)** attaches permissions to roles, then assigns roles to principals.

```mermaid
flowchart LR
    A[Java order-query-api] --> B[order_read_role]
    B --> C[Read orders_by_customer]
    B --> D[Read order_status_projection]
    E[Java order-command-api] --> F[order_write_role]
    F --> G[Conditional write orders]
    F --> H[Write order_outbox]
```

Benefits:

- Roles express a clear function.
- Easy to audit for reviews and drift.
- Reusable across replicas of the **same workload**.
- Avoids granting permissions manually per pod.
- Supports workload onboarding/offboarding.

Risks:

- Roles grow overly broad when shared by multiple services.
- Role inheritance accumulates permissions.
- A database-managed `readWrite` role may allow more operations than business intent.
- "App roles" absorbing schema migration rights to avoid issuing a separate role.

**Roles must reflect actual functions and resources, not generic team names.**

## 8. ABAC and Attribute-Based Conditions

**Attribute-Based Access Control (ABAC)** evaluates attributes of the principal, resource, or request:

```text
principal.environment = prod
resource.environment = prod
principal.team = orders
resource.ownerTeam = orders
requestedAction = read
```

Some cloud IAM systems enforce conditions based on tags or resource attributes. Some databases themselves do not support policies conditioned on row/document tenant attributes.

Distinguish between:

- **Authority-enforced policy conditions**: the database/cloud genuinely rejects invalid requests.
- **Application-added filters**: strong when code is sound, but cannot be called DB row-level security if the DB does not enforce it.
- **UI button hiding**: not an authorization boundary.

Client-derived attributes must be verified; never treat a browser-sent `X-Role: admin` header as proof of permission.

## 9. End-to-End IAM Model from User to Data

```mermaid
flowchart TD
    U[End user] --> API[Java API: authentication + tenant authorization]
    API --> WI[Workload identity]
    WI --> AUTH[Database/cloud authorization]
    AUTH --> DB[(NoSQL data)]
    API --> AUDIT[App audit]
    AUTH --> DBAUDIT[DB / control-plane audit]
```

Multiple boundaries exist:

1. User identity -> business permission.
2. Workload identity -> database permission.
3. Network identity -> endpoint reachability.
4. Data-plane request -> key/record access.
5. Operations/control-plane -> configuration and role management.

**Defense in depth** does not mean pushing all responsibility onto a single layer.

## 10. Separate Service Identities per Environment

Avoid:

```text
order-service account:
    used in dev, staging and production.
```

If dev CI is compromised, an attacker can use the same credential against production.

Maintain distinct identities:

```text
order-query-dev
order-query-staging
order-query-prod

order-command-dev
order-command-staging
order-command-prod
```

Logical names can be templated by IaC, while IDs, trust relationships, permissions, and secrets remain isolated.

Other boundaries to consider:

- Region.
- Cluster.
- Namespace.
- Tenant tier or sensitive data classification.
- Human-operated tools vs. automated workloads.
- Production data exports vs. masked staging data.
- Break-glass administrative access.

Never use a production service account to run integration tests from a laptop when safer options exist.

## 11. Accounts by Function, Not by Monorepo

A monorepo may contain:

```text
order-query-service
order-command-service
billing-worker
search-indexer
```

Even in the same Git repo and team, they have **different NoSQL access paths**.

Each workload should have its own identity and role where possible:

```text
order-query:
    read orders_by_customer

order-command:
    read/write orders + outbox

billing-worker:
    read payments, write billing-ledger

search-indexer:
    read CDC, write search_projection
```

If all share `shop-app-admin`, an RCE flaw in `query-service` opens full write access to billing.

Some systems limit principal counts or increase management overhead; replicas sharing the exact same role may share an identity, provided trade-offs are documented and convenience never turns into blanket admin.

## 12. Separating Read and Write Permissions

For a read-only workload:

```text
ALLOW:
    SELECT/FIND/GET/QUERY on designated read tables

DENY:
    INSERT/UPDATE/DELETE
    index/schema changes
    user/role management
    backup/export outside policy
```

Still check:

- Can reads access PII or payment data?
- Can it scan **all tenants**?
- Can `SCAN`, `KEYS`, or `HGETALL` exfiltrate bulk data?
- Does a read replica hold secrets the API should not see?
- Do GSI queries return sensitive fields?
- Do debug/aggregation privileges expose data beyond business purpose?

**Read-only does not mean low-risk.** Reading millions of records is still a severe security incident.

## 13. Separating DML, DDL, and Administration

A normal runtime service needs **data operations**:

```text
GET / FIND / QUERY
bounded INSERT / UPDATE / DELETE
```

It normally does not need:

```text
CREATE TABLE / COLLECTION
DROP TABLE / COLLECTION
CREATE INDEX
ALTER SCHEMA
GRANT / REVOKE
CREATE USER / ROLE
CHANGE AUDIT CONFIG
EXPORT FULL DATABASE
RESTORE BACKUP
```

Create distinct workloads/roles:

```text
runtime-reader
runtime-writer
schema-migrator
security-admin
backup-operator
```

The more administrative permissions a runtime credential holds, the larger the blast radius if the app is exploited.

## 14. Time-Bound Migration Accounts

Migrations require stronger privileges:

```text
create/alter index
create new collection
backfill data
adjust schema-related metadata
```

Do not leave these permissions permanently attached to the runtime API app.

A safer workflow:

```text
1. Review migration plan and affected resources.
2. Approve temporary role/identity.
3. Execute from a controlled pipeline.
4. Record change, audit, and rollback info.
5. Revoke or expire elevated privilege.
6. Verify runtime principal cannot perform DDL.
```

In some NoSQL systems, large backfills require source read and target write rights; a separate migration identity distinct from the DDL identity may be warranted to isolate scope.

**Temporary privileges still require resource bounds and auditing**, never defaulting to full-cluster root.

## 15. Backup and Restore Accounts Have Different Risks

Backups may require read privileges or control-plane snapshot permissions. Restores can overwrite or delete live data.

Do not merge:

```text
backup-reader
restore-operator
cluster-admin
```

into one role unnecessarily.

Risks:

- Backups hold sensitive information and must be encrypted, with storage location and read access restricted.
- Anyone authorized to create exports can copy the entire dataset.
- Restores can corrupt current data or erase audit history.
- Backup jobs can rely on cloud snapshot mechanisms without needing item-level query credentials.
- Object storage exports need separate IAM policies.
- Permission to delete backups is also dangerous.

Establish **approvals, auditing, integrity checks, and recovery drills**, while keeping each operation's effective rights minimal.

## 16. CDC Connectors: Reading a Change Stream Is Not Full-DB Read

A CDC worker may need:

```text
Read database change feed / stream
Read snapshot at bootstrap if necessary
Store resume token/checkpoint
Publish events to broker
```

It normally does not need:

```text
Modify business records
Delete source database
Create users
Change encryption settings
```

However, CDC payloads can carry **before/after values of sensitive data**. Access to change streams can also become an exfiltration channel; therefore:

- Scope by table/collection where the engine supports it.
- Redact/mask fields on publish.
- Encrypt transport and downstream storage.
- Enforce broker/topic access control.
- Rotate connector credentials.
- Audit initial snapshots, replays, and DLQs.
- Store checkpoints in isolated storage with dedicated permissions.
- Enforce retention and deletion propagation for event data.

**Never treat a CDC role as "harmless read-only."**

## 17. Read Model Updaters and Separation of Duties

An updater:

```text
Source stream: orders
Target: orders_by_customer_projection
```

Needs:

```text
READ designated source changes.
WRITE designated projection.
```

It does not necessarily need permission to update the `orders` source.

If one consumer holds write permissions on both source and projection, a bug or exploit can cause:

- CDC feedback loops.
- Overwriting authoritative state with stale projections.
- Cross-tenant data mixing.
- Breaking delete/tombstone semantics.

Separate **source read** and **target write** permissions and establish clear data authority.

## 18. Data Accounts for Multi-Tenant Systems

A service serving tenants:

```text
T1, T2, T3...
```

Three common patterns:

1. **Shared database + shared tables**, `tenantId` in keys/filters.
2. **Shared cluster, separate databases/tables/collections per tenant**.
3. **Dedicated cluster or account per tenant**.

Stronger isolation increases operational cost.

Ask:

- Does the database enforce per-tenant row/item conditions?
- Can roles scope by table, collection, or key prefix?
- Does partition key ordering support tenant isolation?
- Can we prevent one account from reading all tenants?
- Must a service be trusted to enforce tenant filters?
- Are encryption keys, audits, and backups separately scoped?
- If a tenant demands strong isolation, are separate accounts or clusters needed?

Never rely solely on a `tenantId` field to claim isolation if credentials can still scan all records.

## 19. Confused Deputy: Why App Authorization Must Be Right

Flawed example:

```http
GET /v1/orders?tenantId=T2
Authorization: Bearer <token-of-user-in-T1>
```

Repository:

```java
return orders.findByTenantId(request.tenantId());
```

Without checking:

```text
User belongs to T2?
```

the app exercises its broad DB rights to read T2's data on behalf of an unauthorized user.

Solution:

- Resolve tenant scope from a verified authentication/authorization context.
- Validate membership, role, and ownership against the right authority.
- Always bind the server-validated tenant ID into queries.
- Never let callers pass arbitrary database tables or key prefixes.
- Test cross-tenant access and enumeration.
- Safely attach end-user identity to application audit logs/traces.
- Consider database data-plane conditions where engine support fits.

**A read-only DB role can still leak data if the app acts as an arbitrary proxy.**

## 20. Collection/Table Permissions Are Not Enough for Sensitive Fields

Suppose the `users` collection contains:

```json
{
  "userId": "U-101",
  "displayName": "Minh Anh",
  "email": "private@example.invalid",
  "passwordHash": "<redacted>",
  "mfaRecoveryData": "<redacted>"
}
```

An API displaying only `displayName` should not be able to arbitrarily dump the whole document if architecture allows tighter separation.

Options:

- Separate public profile views from credentials/security records.
- Isolate collections/tables holding highly sensitive data.
- Restrict roles to read models containing only necessary data.
- Use field-level access controls where properly supported by the engine.
- Use query projections to trim transferred data — **noting that code-side projection is not DB-level field security**.
- Encrypt fields with proper key management.
- Keep secrets/security fields out of CDC and search projections.

If everything lives in one collection and the DB principal has `find`, it can potentially read more than the API needs; document that risk explicitly.

## 21. Additive Roles and Accumulated Permissions

Many RBAC engines allow a principal to hold multiple roles:

```text
Role A: read orders.
Role B: readWrite all shop collections.
```

An account holding both A + B still effectively holds broad `readWrite` rights.

Never inspect Role A in isolation and conclude the principal is read-only.

Inspect:

- Direct role grants.
- Inherited roles.
- Group/IAM policy attachments.
- Resource policies.
- Cloud permission boundaries/SCPs where applicable.
- Temporary credentials and assume-role paths.
- Grants added during migrations.
- Existing database sessions or cached privileges.

**Effective permissions are the union of allowed paths subject to explicit denies, conditions, and boundaries in the real engine**, not just the intended policy file.

## 22. Wildcards and Overly Broad Roles

Warning patterns:

```text
Action: "*"
Resource: "*"

Database role: root/admin
Collection scope: entire cluster
Redis key pattern: all keys
CQL GRANT ALL on all keyspaces
```

Problems:

- Compromising one service creates a massive blast radius.
- Future resources automatically fall under existing grants.
- Easy to read data from unrelated modules.
- Easy to alter schemas or delete data.
- Hard to prove segregation of duties.

Wildcards are not banned in every system: certain actions lack resource-level restriction or discovery tools require them; when used, document **reason, secondary conditions, expiry, network scope, and owner**. Never use `*` out of convenience because exact resources were not inventoried.

## 23. Least Privilege Is More Than a Permission List

A principal limited to:

```text
READ 1 table
```

can still cause an incident if that table holds 100 million sensitive records.

A principal limited to:

```text
UPDATE 1 table
```

can still corrupt every order in the table.

Also enforce:

- Sound data partitioning/isolation models.
- Application authorization.
- Request validation.
- Conditional writes and invariants.
- Query rate/concurrency limits.
- Field separation.
- Auditing.
- Network egress restrictions.
- Short credential lifetimes.
- Detection and incident response.

**Least privilege limits blast radius, but does not automatically guarantee every business operation is valid.**

## 24. Least-Privilege Matrix for an Ordering System

| Workload/principal | Orders source | Order read view | Inventory | Outbox/CDC | DDL/Admin |
| --- | --- | --- | --- | --- | --- |
| `order-query-prod` | Not needed if view suffices | Read | None | None | None |
| `order-command-prod` | Scoped read/conditional write | None | None or separate command API | Write order outbox | None |
| `inventory-worker-prod` | None | None | Conditional read/write | Write inventory events | None |
| `orders-projector-prod` | Read source changes | Write | None | Read event stream | None |
| `schema-migrator-prod` | Scoped migration | Scoped migration | Per migration | Per migration | Scoped DDL within time window |
| `backup-agent-prod` | Approved snapshot/read only | Per scope | Per scope | Per scope | No security-admin needed |
| `security-admin` | No default content read | No default read | No default read | Audit/config | Role/security operations |

This matrix is an **initial design**. A service may require extra rights justified by tests and operational contracts, subject to review. `conditional write` expresses intent; database RBAC may only enforce `UPDATE`, while state conditions are enforced by queries or transactions.

## 25. MongoDB: Authentication Database and Role Scope

MongoDB provides users/roles, built-in roles, and custom roles scoped to databases/resources. An application account may be created in one authentication database and assigned roles on another database depending on configuration.

Illustrative connection URI structure:

```text
mongodb://<user>:<secret>@db-host.example.invalid:27017/shop?authSource=admin&tls=true
```

Never place URIs containing secrets into source code or logs. Hostnames and values are placeholders; driver version and environment determine exact options.

Questions:

- Where does the account authenticate (`authSource`/mechanism)?
- Is the role scoped to `shop` or cluster-wide?
- Which collections require `find`, `insert`, `update`, or `remove`?
- Does it truly need `listCollections`, `createIndex`, or `dropCollection`?
- If using change streams, what permissions are required by topology/version?
- Does the application access the `admin` database?
- Do connections to different replicas/shards carry different rights?

Never default to built-in `readWrite` for a workload that only updates a single collection.

## 26. MongoDB: Custom Role for Restricted Reads

A conceptual read privilege on collection `orders_by_customer` in database `shop`:

```javascript
db.getSiblingDB("shop").createRole({
  role: "order_view_reader",
  privileges: [
    {
      resource: { db: "shop", collection: "orders_by_customer" },
      actions: [ "find" ]
    }
  ],
  roles: []
});
```

An authorized DBA/provisioner then assigns this role to the appropriate application principal. Never run `createRole` from the runtime API.

Keep in mind:

- Collection-level `find` does not automatically restrict tenant ID or fields.
- Indexing, change streams, or bulk actions may require specific actions per API.
- An API may need to read another collection to build responses; document this explicitly.
- In a multi-tenant shared collection, a DB role can read all tenants unless the engine enforces appropriate row-level scoping.
- Custom roles must be tested in a deployment with the actual auth mechanism and version.

**The example illustrates bounding resources/actions, not a complete production provisioning script.**

## 27. MongoDB: Writer Role Without DDL

Example writer permitted on `orders` and `order_outbox`:

```javascript
db.getSiblingDB("shop").createRole({
  role: "order_command_writer",
  privileges: [
    {
      resource: { db: "shop", collection: "orders" },
      actions: [ "find", "insert", "update" ]
    },
    {
      resource: { db: "shop", collection: "order_outbox" },
      actions: [ "find", "insert" ]
    }
  ],
  roles: []
});
```

Omit `remove`, `createIndex`, `dropCollection`, and `createUser` if unneeded.

However, **allowing `update` does not enforce conditional business updates**. If the app sends an update with a bad filter, it can modify many records within that scope. Combine with:

```text
source constraint / unique index
authorization guard
CAS/version predicate
idempotency ledger
transaction consistency
```

Custom roles reduce blast radius; business invariants must be protected independently.

## 28. MongoDB: Verifying Negative Permissions

Do not test only:

```text
order_reader can find orders -> PASS
```

Also test:

```text
order_reader cannot insert orders.
order_reader cannot delete orders.
order_reader cannot createIndex.
order_reader cannot list security users.
order_reader cannot query payments collection.
```

using a real test principal and sandbox resources.

Note: certain commands require metadata or system-level permissions; when a test fails, identify the minimal missing permission instead of switching the account to `dbOwner` or `root`.

## 29. MongoDB: Transactions and Change Streams

An API running a transaction may read/write across multiple collections:

```text
orders
payment_intents
order_outbox
processed_operations
```

Inventory every operation inside the transaction. If the role lacks rights on one collection, the transaction can abort or raise an auth error.

Do not solve this with a database-wide role before identifying which collection is missing.

CDC/change stream principals must also have permissions and API restrictions checked per version/configuration. Ability to watch a collection does not mean the connector should see every collection containing sensitive data.

## 30. DynamoDB: IAM Roles Differ from Application User Tables

With DynamoDB, AWS API access is typically governed by IAM principals and policies. In Java running on a cloud workload, prefer **workload IAM roles and short-lived credentials** over storing static AWS access keys in application config.

Example:

```text
order-query workload
    -> assumed IAM role
    -> DynamoDB GetItem/Query on approved table/index
```

Distinct pieces:

- IAM role/trust policy decides **who may assume the role**.
- Identity/resource policies decide **actions, resources, and conditions**.
- Table/index ARNs identify the resources.
- Service Control Policies/permission boundaries can further cap access in an organization.
- App code must still enforce user/tenant authorization if IAM policies cannot cover row scope.

Never share an IAM user with long-lived static access keys across all pods just for convenience.

## 31. DynamoDB: Illustrative Restricted Read IAM Policy

Illustrative policy for an order-reading workload in a **hypothetical** Region and account:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadOrderTableAndApprovedIndex",
      "Effect": "Allow",
      "Action": [
        "dynamodb:GetItem",
        "dynamodb:Query"
      ],
      "Resource": [
        "arn:aws:dynamodb:ap-southeast-1:111122223333:table/Orders",
        "arn:aws:dynamodb:ap-southeast-1:111122223333:table/Orders/index/ByCustomer"
      ]
    }
  ]
}
```

`dynamodb:Scan`, `PutItem`, `UpdateItem`, `DeleteItem`, `CreateTable`, `DeleteTable`, and `iam:*` are absent in this example.

**Important warnings:**

- Table/index ARNs are illustrative only.
- Exact indices and invoked operations must match.
- IAM policy evaluation semantics are complex (identity, resource, boundaries, explicit deny, role trust).
- A `Query` on a table can return multiple tenants if partition keys/schemas do not separate them.
- Omitting `Scan` does not guarantee bulk reading is impossible: a client can query many partition keys if keys are known.
- Do not treat an example policy as a complete production deployment configuration.

## 32. DynamoDB: Constraining LeadingKeys with Conditions

DynamoDB offers IAM condition keys for fine-grained access based on request characteristics, including `dynamodb:LeadingKeys` for fitting patterns.

Conceptual example:

```json
{
  "Condition": {
    "ForAllValues:StringEquals": {
      "dynamodb:LeadingKeys": [
        "${aws:PrincipalTag/tenantId}"
      ]
    }
  }
}
```

Such a design **is meaningful only if**:

1. The data partition key genuinely represents the tenant under policy semantics.
2. The principal tag is trusted and cannot be arbitrarily altered.
3. All relevant APIs, batch calls, and index accesses are reviewed.
4. No other attached policy opens a bypass path.
5. The condition is verified via allow/deny tests against the real API.
6. Platform/admin jobs needing multiple tenants are handled separately.

If the key is `TENANT#T1` while the tag is `T1`, the string comparison in the example will not match. If the partition key is an orderId without tenant context, this condition cannot create tenant isolation.

**IAM conditions cannot replace sound partition key design and user authorization checks.**

## 33. DynamoDB: Transaction, Streams, and Export Permissions

A workload may need:

```text
TransactWriteItems / TransactGetItems
```

Examine permissions across the involved operations and resources per the API.

A CDC worker may use DynamoDB Streams with specific stream-reading permissions; by default it does not need `UpdateItem` on the source table.

A backup/export task needs policies for the corresponding backup/export mechanism and object storage destination, not necessarily `Scan` on every table.

Assign roles by function:

```text
runtime_data_read
runtime_transaction_write
stream_consumer
backup_export
schema_provisioner
security_auditor
```

Never grant `dynamodb:*` simply because exact actions are not yet known; start from an access inventory, run workflows, and examine deny logs in a safe environment.

## 34. AWS SDK for Java: Avoiding Hard-Coded Credentials

Java example using the environment credential provider chain (requires the appropriate AWS SDK dependency):

```java
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

public final class DynamoClientFactory {
    public static DynamoDbClient create() {
        return DynamoDbClient.builder()
            .region(Region.AP_SOUTHEAST_1)
            .build();
    }
}
```

This snippet has no access keys in source code. When run on a properly configured cloud workload, the SDK resolves credentials via the SDK version's provider chain.

However:

- Local developer profiles/env credentials may differ from the production workload role.
- The SDK chain has precedence and fallbacks; verify the **actual caller identity** in the real environment.
- Never log credentials or tokens.
- Never let the app assume an unintended admin role.
- Never let production CI credentials leak via build logs or artifacts.
- Token rotation/expiration must be handled cleanly by the SDK/provider.

A `DefaultCredentialsProvider` or default builder **does not guarantee least privilege** if the identity it resolves is overly powerful.

## 35. Kubernetes Service Accounts Are Not DB Roles

A Kubernetes service account is an identity within the control plane/workload environment. The database still requires an accepted authentication mechanism.

A common chain:

```text
Kubernetes ServiceAccount
    |
    v
Workload identity federation / projected credential
    |
    v
Cloud IAM role or database auth token
    |
    v
NoSQL API/cluster
```

Control:

- Namespace and service account identity.
- OIDC trust/audience/subject bindings.
- Which pods may use that identity.
- ServiceAccount token exposure.
- Admission/namespace policies and secret mounting.
- NetworkPolicy/egress restrictions.
- Cloud role trust policies.
- Role permission scope.
- Rollout, rotation, and revocation.

Naming a Kubernetes service account `db-reader` **does not create a database reader permission** if trust links and DB policies are misconfigured.

## 36. Cassandra/ScyllaDB: ROLE and CQL GRANT

In deployments using database-native authorization, Cassandra/ScyllaDB provide roles and GRANT/REVOKE permissions on resources such as keyspaces/tables. Exact feature sets depend on engine/version and security configuration.

A DBA might grant read rights to a reader role:

```sql
GRANT SELECT
ON TABLE shop.orders_by_customer
TO order_reader;
```

And a writer:

```sql
GRANT MODIFY
ON TABLE shop.order_outbox
TO order_outbox_writer;
```

`MODIFY` is not an insert-only permission in the sense that every engine separates each verb individually; it can allow updates and deletes within CQL permission scope. If business rules require "insert-only, no delete" and the DB role cannot enforce it:

- Design append-only/unique-identity data models.
- Enforce command restrictions at a service boundary.
- Build auditing and anomaly detection.
- Evaluate another engine or authority if the invariant cannot be adequately protected.

Never assume CQL roles and SQL row-level security are the same feature.

## 37. Cassandra/ScyllaDB: Verify Authentication Is Truly Enabled

A dangerous misconfiguration is defining roles on paper while the cluster runs an authenticator/authorizer allowing unauthenticated connections or skipping expected permission checks.

Verify:

- Authentication mode.
- Authorization mode.
- Superuser/initial admin handling.
- Node-to-node and client-to-node TLS.
- Driver credentials/certificates.
- Effective permissions.
- Role inheritance.
- Deployment/upgrade continuity.
- Audit/logging plugins or access-recording mechanisms.

`GRANT SELECT` protects data only when enforcement is active on the access path the application uses.

Never alter authentication/authorization on a live cluster casually; follow a rollout runbook with administrative recovery capability.

## 38. Cassandra/ScyllaDB: Broad Keyspace Permissions

A role:

```sql
GRANT SELECT ON KEYSPACE shop TO order_reader;
```

may be broader than intended if keyspace `shop` also contains:

```text
orders_by_customer
payments
users
credentials_metadata
```

In many cases, grant per table instead of across an entire keyspace, or separate keyspaces by classification/sensitivity.

Still, excessive role/grant counts complicate administration; base decisions on true data boundaries and workloads.

**Naming tables by module is not enough if role scope remains the whole keyspace.**

## 39. Redis: ACLs by Command and Key Pattern

Redis ACLs can restrict users by commands, key patterns, and other scopes depending on version.

A conceptual ACL user definition:

```text
user profile_reader on >REPLACE_WITH_SECRET ~profiles:* -@all +get +mget +ttl
```

This is **descriptive syntax for an ACL configuration**, not a safe command to paste verbatim into a shell; substitute secrets from a secrets manager and verify against your Redis version first.

Intent:

```text
User: profile_reader
Allowed keys: profiles:*
Allowed commands: GET, MGET, TTL
Everything else: denied by default
```

Watch out for:

- `profiles:*` is a key-prefix scope, not tenant verification.
- `MGET` across multiple keys remains subject to ACL scope semantics.
- `+@read` is typically broader than an allowlist of a few commands.
- `+@write` can include unwanted delete/write commands.
- Scripts (`EVAL`, functions) carry distinct behavioral/permission implications.
- A Redis account used for both cache and queues should split rights by workload where possible.

**Never allow a cache reader app to run every Redis command just because Redis is in a private network.**

## 40. Redis ACLs: Beware Key Namespaces

Suppose:

```text
profiles:T1:U-101
profiles:T2:U-202
```

An ACL:

```text
~profiles:*
```

allows the same principal to access both T1 and T2, providing no tenant isolation.

Options:

- Use principal/key patterns per tenant group when required.
- Separate Redis databases/clusters/accounts by sensitivity.
- Ensure app authorization and key construction are right.
- Never let users supply raw Redis keys directly.
- Use server-derived tenant scopes rather than client-provided prefixes.
- Check for key pattern collisions and Unicode/encoding issues.
- Review script, pattern, and Redis cluster topology scopes.

**Key-prefix security is valuable but does not replace end-user authorization**, especially in a shared cache.

## 41. Redis: Avoid an Over-Privileged Default Account

A Redis cache may run for years with one password and one broad default user. When multiple workloads share it, leaking that secret exposes far more than any single feature needs.

Example separation:

```text
profile_cache_reader:
    GET, MGET on profiles:*

profile_cache_writer:
    GET, SET, DEL on profiles:* if required

rate_limit_worker:
    allowed operations/functions on ratelimit:*

stream_consumer:
    narrowly scoped stream commands/keys

redis_operator:
    administration under controlled access
```

Exact command lists must be verified against Redis ACL rules and versions. Never leave `CONFIG`, `FLUSHALL`, `ACL`, arbitrary scripting, or keyspace-wide destructive operations open to a request-handling account.

Use ACL dry-run/permission diagnostics where supported by your version rather than treating "no errors observed" as proof.

## 42. Graph NoSQL and Permissions per Graph/Database

In graph databases, permissions may be partitioned by database, graph, label/type, property, procedure, or query capability depending on product and edition.

A service that only needs:

```text
read neighbor recommendations
```

should not automatically be allowed to:

```text
delete all vertices/edges
modify schema
call arbitrary admin procedures
```

Yet even a valid traversal query can touch millions of edges or cross into another tenant's data if the graph model lacks clear boundaries.

Separate:

- Graph/database permissions.
- Procedure execution rights.
- Property-level sensitivity.
- Tenant partitioning/traversal guards.
- Query depth/fan-out limits.
- Auditing.

Never assume all graph products implement the same row/edge-level RBAC model.

## 43. Managing Passwords and Connection Secrets

Secrets may include:

```text
Database password
Cloud access key
OAuth/client secret
Private key for mTLS
Short-lived access token
Encryption key material
```

Principles:

- Prefer workload identity/short-lived credentials where available.
- Use an approved secrets manager or secret delivery mechanism.
- Never commit secrets to Git, sample YAML, Markdown, container images, or build artifacts.
- Never write them into logs, exception text, telemetry, or crash dumps.
- Restrict who can read or rotate secrets.
- Use TLS and verify certificates/server identity.
- Never reuse the same secret across environments.
- Maintain rotation and incident response processes.
- Treat exposed secrets as incidents requiring revocation, not just changing where they are stored.

Environment variables can be convenient but risk exposure through process inspection, debug dumps, and deployment configs; never assume ENV is a secrets manager.

## 44. Java and Connection Pools: Where Credentials Live

A Java service typically creates a long-lived connection pool/client:

```text
Spring Boot startup
    -> create NoSQL client
    -> credentials/config
    -> establish pooled connections
    -> reuse for requests
```

When rotating secrets:

- Existing connections may keep using already-authenticated credentials/sessions.
- Pools may not re-read a new secret until the client is recreated.
- Short-lived tokens may be refreshed by the SDK per provider.
- Specific drivers support different mechanisms; check driver version.
- Never assume "updating the secret in the manager" means every pod is already using the new secret.
- Have a way to verify old credentials are invalidated.
- Reconnect behavior can trigger spikes if all pods restart simultaneously.

**Credential rotation is a distributed change across connection pools and pods**, not a single password string update.

## 45. Rotation with Controlled Overlap

A sample procedure when the DB allows two credentials/identities to coexist:

```text
T0: old credential works.
T1: provision new credential with same intended minimal privileges.
T2: validate new credential from canary workload.
T3: roll out new credential to all pods/workers.
T4: confirm new connections use new identity.
T5: revoke old credential.
T6: test old credential no longer works.
T7: audit and remove temporary accesses.
```

If the engine does not allow overlapping passwords on the same principal, create a **new service principal** and migrate. Watch owner/role tags/conditions, network allowlists, and auth caches.

During severe secret leaks, do not stretch out overlap for scheduling convenience; immediate revocation and controlled degradation may be necessary.

## 46. Token Lifetimes and Refresh Failures

Short-lived credentials reduce the exposure window of leaked secrets, but introduce failure modes:

```text
Token expires.
Refresh endpoint temporarily unavailable.
Java client cannot authenticate new connections.
```

Ensure:

- Credential providers refresh reliably on their own.
- Token caching has bounded lifetimes.
- Fail-safe behavior when refresh fails.
- Never log raw tokens during retries.
- Monitor auth failures and token refresh latency.
- Never fall back to a hidden static admin secret.
- Alert ahead of credential expiry where supported.
- Test expiry/rotation in staging.

Never extend token lifetimes indefinitely just to avoid handling refresh logic.

## 47. Secret Rotation Does Not Replace Role Review

If a principal holds:

```text
readWrite all databases
```

rotating the password every 30 days still leaves excessive permissions in place.

Maintain two independent tracks:

```text
Credential hygiene:
    secret lifetime, storage, revocation

Authorization hygiene:
    action/resource/condition scope, role inheritance, review
```

**Rotating keys does not shrink the blast radius of overly broad permissions.**

## 48. Trust Boundaries of Workload Identity Federation

An organization may use Kubernetes OIDC or workload federation to issue cloud roles.

Verify:

- Trust policies accept only exact issuers, audiences, and subjects.
- Service accounts/namespaces cannot be impersonated by other workloads.
- Privileged service accounts cannot be arbitrarily attached to pods.
- CI runners cannot assume production roles without approval.
- Role session tags/tenant attributes are trustworthy.
- Token files are not mounted into unneeded sidecars.
- Egress to identity/token endpoints is properly controlled.
- Audits record who assumed which role from which workload.

**A narrowly scoped role policy can still be abused if the trust policy lets too many workloads borrow that identity.**

## 49. CI/CD Identities and Deployment Privileges

Pipelines typically need two kinds of permissions:

```text
Deployment identity:
    deploy app, set workload role binding, update config.

Runtime identity:
    read/write bounded data at request time.
```

Neither build runners nor runtime API applications should share a production admin principal.

A migration pipeline may receive DB DDL privileges during an approved step, while runtime pods never receive those privileges in their environment variables.

Separate:

- Build artifact access.
- Deployment authority.
- Secret read/rotate.
- Database migration.
- Runtime data plane.
- Emergency security administration.

If a pipeline is compromised, its privilege scope must remain bounded and auditable.

## 50. Break-Glass Access

Occasionally operators need high privileges to rescue a system:

```text
Restore data.
Revoke compromised account.
Repair access control.
Rotate cluster certificates.
```

This is **break-glass**, not a daily-use account.

Procedure:

1. Define conditions permitting use.
2. Require approval from authorized owners or emergency protocol.
3. Grant temporary privileges under monitoring.
4. Log operator identity, reason, ticket, and timestamps.
5. Enforce MFA/strong authentication where supported.
6. Restrict allowed networks and tools.
7. Remove privileges immediately upon completion.
8. Review actions in a post-incident audit.

Never embed break-glass secrets in application configs as a hidden fallback to bypass `Unauthorized`.

## 51. Least Privilege and Network Security Complement Each Other

Suppose a reader account leaks, yet the database only accepts connections from an approved private network.

That reduces risk, yet **does not replace authorization**:

- An attacker may have already compromised a pod inside that network.
- SSRF/RCE can traverse valid network paths.
- Credentials can be abused through a trusted bastion or service.
- Network rules can be accidentally opened during an incident.

Combine:

```text
Strong workload identity
Scoped DB/IAM role
TLS/mTLS where supported
Network segmentation
Egress filtering
Audit and anomaly detection
Secret rotation
```

Never grant root privileges merely because the database lacks a public IP.

## 52. Auditing: Who Did What, Where, and When?

A useful audit event:

```json
{
  "timestamp": "2026-11-14T10:00:00Z",
  "principal": "order-command-prod",
  "workload": "order-command-service",
  "action": "update",
  "resource": "shop.orders",
  "decision": "ALLOW",
  "traceId": "req-781",
  "operation": "orders.confirm",
  "environment": "production"
}
```

Do not log full documents, passwords, payment tokens, or sensitive query parameters just for auditing.

Correlate two sources:

- **Application audit**: user/tenant/business intent/operation ID.
- **Database/cloud audit**: workload principal, DB action, resource, allow/deny.

A database audit seeing only the service principal may not know the end user; an app log seeing only the user does not prove what the DB principal actually executed. Link them with safe trace/correlation IDs.

## 53. Logging Denied Operations Without Leaking Data

A helpful log:

```text
AUTHORIZATION_DENIED
principal=order_reader_prod
action=delete
resource=shop.orders
traceId=req-781
```

Avoid:

```text
AUTHORIZATION_DENIED
password=...
document={"fullUserProfile":...}
```

Deny logs can become a data leak channel or generate massive cardinality and cost if an attacker sends millions of probes.

Ensure:

- Structured logs.
- Redaction.
- Rate-limited logging.
- Behavioral pattern alerts.
- Retention and access controls.
- Never attach raw sensitive resource IDs to public metrics.
- Separate expected-deny test noise from suspicious-deny spikes.

## 54. Warning Signals of Privilege Abuse

Example metrics/alerts:

```text
db_auth_failures_total
db_authorization_denied_total
db_role_grants_changed_total
db_admin_operations_total
db_schema_mutations_total
service_account_credential_rotations_total
service_account_last_used_age
unexpected_database_access_paths_total
data_export_volume_bytes
high_volume_full_scans_by_principal
cross_tenant_access_denied_total
cdc_export_lag_and_volume
unusual_region_source_auth_total
```

These are suggested names, not defaults across all engines.

Key alerts:

- A runtime reader begins calling `DROP`/`CREATE USER`.
- A service that has never read payments attempts to query payments.
- A principal suddenly generates high scan/export volume.
- A new role grant contains wildcard admin rights.
- A secret/access key is used from an unusual source.
- An old credential continues working after revocation.
- A runtime pod unexpectedly assumes a different role.
- Denies spike after a deployment.

Do not look solely at `Unauthorized` counts; examine **actions, scope, behavioral shifts, and trust metadata**.

## 55. Never Auto-Escalate Permissions When Errors Happen

A dangerous deployment pattern:

```text
Application fails with unauthorized.
Engineer grants admin temporarily.
App works.
Temporary grant never removed.
```

A sound workflow:

1. Identify the exact command being denied.
2. Confirm that command is legitimate business behavior.
3. Determine the smallest resource/action to grant.
4. Test in staging with an equivalent principal and policy.
5. Review the diff via IaC/approval.
6. Deploy the narrow grant.
7. Run positive and negative tests.
8. Set expiry/review for any temporary privilege.
9. Check effective permissions after role inheritance.

**An `Unauthorized` error may be a sign that security is working properly**, not always a missing configuration.

## 56. Permission Creep Over Time

Initially:

```text
order-query:
    read orders_by_customer
```

After 2 years:

```text
read orders_by_customer
read orders
read customers
read payment_intents
write temp_export
create index
```

Each permission was added "just this once" and never removed.

Remedies:

- Per-workload permission inventory.
- Periodic access reviews.
- Last-used/access telemetry with awareness of its limits.
- Post-migration cleanup.
- IaC policy diffs.
- Owner accountability.
- Expiring privileged grants.
- Tests asserting denies for unneeded actions.
- Reviewing role inheritance whenever new services are added.

**Least privilege is an ongoing maintenance discipline**, not a one-time setup at project kickoff.

## 57. "Unused" Permissions Might Still Be Needed

Do not blindly delete a permission just because 7 days of telemetry show zero usage.

Rare operations include:

```text
Disaster recovery.
Periodic monthly reconciliation.
Index repair.
On-call incident action.
Annual audit export.
```

Review with the owner:

- Is this a runtime or emergency permission?
- Can it move to a temporary elevated role?
- Are there tests proving the rare job works?
- Can time/resource/approval bounds replace blind deletion?
- Do logs have sampling or visibility gaps?

"Last used" conclusions must be verified against the business lifecycle rather than automatically stripping critical recovery rights without a plan.

## 58. Distinguishing Read Replicas from Source Authority

A catalog-display service can read an eventual projection.

A payment-confirmation service must read a more authoritative status.

Database permissions can be split by endpoint:

```text
catalog-view:
    read catalog_projection

payment-status:
    read authoritative payment ledger
```

Both are `read`, yet sensitivity and consistency requirements differ.

However, granting read access to a strong source does not automatically guarantee the client uses the right consistency level; matching driver settings and read paths are also required.

**Least privilege protects access, while consistency contracts protect the correctness of business decisions.**

## 59. Never Connect Client Apps Directly to NoSQL with an Admin Secret

Pattern to avoid:

```text
Web browser/mobile app
    -> database with bundled static credential
```

Reasons:

- Secrets can be extracted from the client.
- Users can send requests outside the UI.
- Tenant/field filtering is easily bypassed.
- Credential rotation is difficult.
- Broad permissions create severe risk.
- Auditing cannot reliably distinguish end users.

Use an API/service boundary enforcing end-user authorization and workload identity, or a client-direct database service purposefully built with per-user identity and row-level security per its contract. Never distribute admin secrets to client apps.

## 60. Token Propagation and Identity Confusion

An API may receive an end-user token:

```text
Authorization: Bearer user-token
```

Do not automatically forward that token to databases, brokers, and every downstream service if they lack matching trust/audience rules.

Distinguish:

- End-user identity.
- Calling service identity.
- Downstream service identity.
- Delegated access/on-behalf-of identity when needed.
- Database credentials.

A service may pass user context **as controlled metadata** for auditing or authorization, while DB permissions remain governed by the workload principal if the architecture uses service identities.

Never set `currentUserRole=ADMIN` in a CQL/Mongo/Redis connection session based on an unverified header.

## 61. Identity Lifecycle: From Creation to Destruction

A service account has a lifecycle:

```text
REQUESTED
    |
APPROVED
    |
PROVISIONED
    |
BOUND_TO_WORKLOAD
    |
ACTIVE
    |
ROTATED / REVIEWED
    |
DEPRECATED
    |
REVOKED
    |
DELETED / AUDIT RETAINED
```

Each stage needs an owner and evidence.

Lifecycle change events:

- New service.
- Splitting read/write services.
- Region/cluster moves.
- Secret leak incidents.
- Migration completion.
- Service retirement.
- Vendor/connector offboarding.
- Team ownership changes.
- Cloud account reorganization.
- Major database upgrades.

A decommissioned service whose credentials stay active for years is an **orphaned service account**.

## 62. IaC and Policy-as-Code

Roles and policies should flow through a versioned process:

```text
Access request
    -> policy definition
    -> review/security approval
    -> automated deployment
    -> effective-permission verification
    -> audit
```

Conceptual manifest example:

```yaml
serviceIdentity: order-query-prod
environment: production
ownerTeam: orders
purpose: Read customer orders
trust:
  workload: order-query-api
  namespace: orders-prod
resources:
  - name: orders_by_customer
    operations:
      - READ
deniedCapabilities:
  - DELETE
  - SCHEMA_ADMIN
  - SECURITY_ADMIN
rotationPolicy: managed-workload-identity
reviewCadence: quarterly
```

This is **not** a real Terraform/IAM/MongoDB schema. It is a declarative specification for review. Enforcement still requires real configs and effective-policy checks.

## 63. CI Role Changes Must Include Negative Tests

A policy diff:

```text
Before:
    read orders_by_customer.

After:
    read orders_by_customer.
    write orders.
```

This is a significant privilege increase requiring justification and approval.

CI can check:

- Does the new role contain wildcards?
- Does it grant DDL/admin rights to runtime?
- Does it read sensitive collections outside scope?
- Does the trust policy widen to other namespaces or runners?
- Were resource conditions removed?
- Is a temporary migration role becoming permanent?
- Are negative permission tests included?
- Are owner, ticket, and time-bound exceptions documented?

However, static policy linting **does not replace runtime enforcement tests**, since effective access can stem from inherited roles or separate resource policies.

## 64. Java: An Explicit Authorization Contract at the Repository Boundary

Example interfaces:

```java
public enum WorkloadCapability {
    READ_ORDER_VIEW,
    WRITE_ORDER,
    WRITE_ORDER_OUTBOX,
    READ_CDC,
    APPLY_PROJECTION,
    ALTER_SCHEMA,
    MANAGE_DB_USERS
}

public record WorkloadIdentity(
        String name,
        String environment) {
}

public interface PermissionChecker {
    boolean isAllowed(
            WorkloadIdentity identity,
            WorkloadCapability capability);
}
```

This model documents expected permissions in code and tests; it is not a replacement for DB/IAM authorization.

In production, permissions must be **enforced at the database/cloud authority**; Java checks help fail fast and test policies, but a compromised process can bypass code checks if its DB credentials are overly broad.

## 65. Java 17 Runnable Demo: Allow/Deny Permission Matrix

The following snippet compiles standalone on Java 17. It demonstrates how a test harness asserts **expected allows and denies** across workload identities. This demo models policy within a single JVM and does not test live NoSQL permissions directly.

```java
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.Map;
import java.util.Set;

public final class LeastPrivilegeMatrixDemo {

    enum Role {
        ORDER_READER,
        ORDER_WRITER,
        PROJECTION_WORKER,
        MIGRATOR
    }

    enum Action {
        READ_ORDER_VIEW,
        WRITE_ORDER,
        WRITE_OUTBOX,
        WRITE_PROJECTION,
        CREATE_INDEX,
        DELETE_DATABASE,
        MANAGE_USERS
    }

    private static final Map<Role, Set<Action>> POLICY =
            new EnumMap<>(Role.class);

    static {
        POLICY.put(
            Role.ORDER_READER,
            EnumSet.of(Action.READ_ORDER_VIEW));
        POLICY.put(
            Role.ORDER_WRITER,
            EnumSet.of(Action.WRITE_ORDER, Action.WRITE_OUTBOX));
        POLICY.put(
            Role.PROJECTION_WORKER,
            EnumSet.of(Action.WRITE_PROJECTION));
        POLICY.put(
            Role.MIGRATOR,
            EnumSet.of(Action.CREATE_INDEX));
    }

    static void require(
            Role role, Action action, boolean expected) {

        boolean actual = POLICY.get(role).contains(action);

        if (actual != expected) {
            throw new AssertionError(
                    role + " " + action +
                    " expected=" + expected +
                    " actual=" + actual);
        }

        System.out.printf(
                "%s %-18s %s%n",
                role,
                action,
                actual ? "ALLOW" : "DENY");
    }

    public static void main(String[] args) {
        require(Role.ORDER_READER,
                Action.READ_ORDER_VIEW, true);
        require(Role.ORDER_READER,
                Action.WRITE_ORDER, false);
        require(Role.ORDER_READER,
                Action.DELETE_DATABASE, false);
        require(Role.ORDER_WRITER,
                Action.WRITE_ORDER, true);
        require(Role.ORDER_WRITER,
                Action.MANAGE_USERS, false);
        require(Role.PROJECTION_WORKER,
                Action.CREATE_INDEX, false);
        require(Role.MIGRATOR,
                Action.CREATE_INDEX, true);
        require(Role.MIGRATOR,
                Action.DELETE_DATABASE, false);

        System.out.println("Policy expectations passed.");
    }
}
```

Conceptual output:

```text
ORDER_READER READ_ORDER_VIEW    ALLOW
ORDER_READER WRITE_ORDER       DENY
ORDER_READER DELETE_DATABASE   DENY
ORDER_WRITER WRITE_ORDER       ALLOW
ORDER_WRITER MANAGE_USERS      DENY
PROJECTION_WORKER CREATE_INDEX DENY
MIGRATOR CREATE_INDEX          ALLOW
MIGRATOR DELETE_DATABASE       DENY
Policy expectations passed.
```

**Limitation:** this is only a unit test of policy expectations and does not verify actual IAM/DB policies; it excludes tenant context, role inheritance, policy conditions, and live credentials. Real integration tests must run with the exact principal and APIs used in production.

## 66. Integration Tests: Authenticate as the Real Principal and Test Denies

A test suite for the reader principal should run in isolated staging:

```text
CONNECT AS order_reader
    -> succeeds.

READ approved order view
    -> succeeds.

READ secret payment credentials
    -> denied.

WRITE order
    -> denied.

DELETE order
    -> denied.

CREATE INDEX
    -> denied.

CHANGE USER ROLE
    -> denied.
```

For the writer:

```text
WRITE approved table
    -> permitted.

DELETE unrelated payments table
    -> denied.

CREATE USER
    -> denied.
```

Never use a client with cached admin credentials during testing. Always verify **caller identity** to avoid false passes.

Negative tests must be safe: never run `DROP` against production just to prove a deny; use staging/test resources or approved policy simulation mechanisms.

## 67. IAM Policy Simulation Does Not Replace End-to-End Testing

An IAM simulator or static linter may report:

```text
ALLOW dynamodb:GetItem on Orders
DENY dynamodb:DeleteTable on Orders
```

This is useful evidence, yet also examine:

- Role trust/assume-role identity.
- Session tags.
- Permission boundaries/resource policies.
- VPC endpoint policies if present.
- SDK endpoint, Region, and account.
- DynamoDB index ARNs.
- Fine-grained condition keys.
- Multi-tenant requests.
- Runtime credential provider chain.

Similarly, MongoDB role definitions on paper do not prove runtime uses the right database user if the connection URI points to a different `authSource`.

**Effective access is proven on the real execution path**, not just in a policy file.

## 68. Threat Model Matrix for Service Accounts

| Threat | If Privileges Are Too Broad | Risk Mitigation |
| --- | --- | --- |
| RCE in query API | Deletes/modifies all orders | Reader-only role and runtime sandbox |
| Secret leaked in CI logs | Attacker connects to DB | Short-lived identity, redaction, revocation |
| Leaked Redis password | Reads all keys / flushes cache | ACL command/key scope, isolated credentials |
| SSRF from pod | Accesses metadata/identity endpoints | Hardened workload identity, egress controls |
| Manipulated Tenant ID | Reads another tenant's data | Server-authenticated tenant scope |
| Compromised CDC connector | Exfiltrates all source changes | Scoped streams, sensitive-field filtering |
| Buggy migration script | Drops production tables by mistake | Time-bound scoped DDL, reviews |
| Leaked backup credential | Exfiltrates data externally | Object storage scope, encryption, audit |
| Orphaned service account | Silent long-term access | Inventory, expiry, offboarding |
| Stale IAM trust policy | Unrelated workload assumes role | Narrow subject/audience bindings |
| Role creep | Data outside module exposed | Periodic effective-access review |
| Overly verbose deny logs | Leaks tokens/PII into SIEM | Redaction and retention |
| Routine use of admin break-glass | Hard to audit, large blast radius | Approval/MFA/JIT, separate principals |
| Client app embeds DB secret | Anyone can extract and call DB | Service boundary and authZ |

## 69. Test Case: Service Account Used Outside Its Environment

```text
Given:
    order-reader-staging credential.

When:
    attempt to access production DB.

Then:
    DENY based on identity/resource/trust/network controls.
```

Do not check only DNS hostnames: if two environments share a credential or IAM role, an attacker can switch endpoints.

Expectations:

- Staging role has no production permissions.
- Production trust rejects staging workloads.
- Secrets are never shared.
- Audits record the denied attempt.
- No fallback to an admin principal.

## 70. Test Case: Read-Only Account Reading Too Many Tenants

```text
Given:
    User A belongs to tenant T1.
    order-query DB principal can read shared collection.

When:
    API request asks for T2 order ID.

Then:
    API authorization DENY.
    No T2 record/body leaks.
```

If DB row-level/partition conditions exist, also test at the data plane; if absent, document the shared-collection risk and enforce application-layer protections.

Also verify:

- Point lookup by ID.
- List queries.
- Bulk exports.
- Search indices.
- Cache keys.
- Pagination cursors.
- Error-message side channels.

## 71. Test Case: Rotating Credentials While Pods Are Running

```text
1. Start 3 pods using old credential.
2. Provision new identity/credential.
3. Rotate 1 canary pod.
4. Run allowed/denied tests.
5. Roll remaining pods.
6. Revoke old credential.
7. Force reconnection on old pool.
8. Verify old credential no longer works.
```

Expectations:

- Zero downtime beyond agreed SLO.
- Old credential rejected after revocation per engine semantics.
- No fallback to an admin secret.
- Audits and alerts fire properly.
- Tokens/certs are never logged.
- Retries do not turn auth failures into a storm.

If all pods require restarts, perform a staggered rollout rather than disconnecting the whole fleet at once when possible.

## 72. Test Case: Temporary Privileges Not Left Behind

```text
Migration requires CREATE INDEX on orders.
Temporary migrator role granted for approved window.
Migration completed.
```

Afterward:

```text
Runtime order API cannot create index.
Migrator privilege expired/revoked.
Logs show who performed migration.
Schema/index state matches expected.
```

If temporary privileges remain active without reason, flag for remediation rather than assuming "nobody uses this anymore" is safe.

## 73. Test Case: CDC Connector Cannot Write to Source

```text
CDC principal:
    may read approved source change stream.
    may write its own checkpoint storage.
    may publish approved topic.
```

At the same time:

```text
UPDATE business orders -> DENIED.
DROP business collection -> DENIED.
READ unrelated sensitive source -> DENIED if supported.
```

Also verify that output topics/DLQs omit forbidden fields and replays preserve security/tenant scope.

A CDC principal allowed to read broad data while filtering downstream still carries a significant blast radius if compromised; consider masking or source separation when needed.

## 74. Test Case: Role Inheritance Creating Unexpected Privileges

```text
Principal order-reader:
    Role A = READ order view.
    Role B = READWRITE all shop.
```

Even if a review inspects only Role A, the principal's effective access is broader.

Test:

```text
Attempt UPDATE orders -> should DENY.
```

If it ALLOWs, inspect all grants, groups, resource/identity policies, default roles, inherited privileges, and cached sessions.

A positive `GET succeeds` test will not catch this flaw.

## 75. Test Case: Redis ACLs and Out-of-Scope Scripts

A worker only needs:

```text
GET profiles:T1:U-1
```

Test in an isolated environment:

```text
GET approved key -> ALLOW.
GET unrelated keys -> DENY according to policy.
SET approved key -> DENY for reader.
CONFIG SET ... -> DENY.
FLUSHALL -> DENY.
EVAL unrestricted script -> DENY if not part of contract.
```

Never run destructive commands against production. Redis ACL effective evaluation depends on version; review all commands, scripts, and functions permitted to the app.

## 76. Test Case: DynamoDB IAM LeadingKeys

Suppose the partition key is truly the tenant ID:

```text
principal tag tenantId=T1
```

Test:

```text
GetItem PK=T1 -> ALLOW.
Query PK=T1 -> ALLOW if index/policy permits.
GetItem PK=T2 -> DENY.
Query PK=T2 -> DENY.
Scan -> DENY unless separately approved.
```

If the real key uses another prefix, adapt tests to match the actual schema and conditions.

Test base tables, GSIs, and relevant batch/transaction actions. Never assume `LeadingKeys` automatically enforces every request without verification.

## 77. Test Case: Java Runtime Resolving the Wrong Credential Chain

Example:

```text
Local dev has administrator AWS profile.
Deployment accidentally mounts same credentials.
```

The app still connects cleanly, yet actually holds overly broad permissions.

A safe startup/diagnostic check can inspect **identity metadata** against an expected allowlist without logging secrets. Never print access tokens to debug.

In production, ensure:

- No static dev keys in images or configs.
- Roles/trust match the service and environment.
- The credentials provider chain does not fall back unexpectedly.
- Job and sidecar identities are verified.
- Access audits cover the runtime principal.

## 78. Both Positive and Negative Tests Are Mandatory

Positive tests alone:

```text
Service can read orders -> PASS
```

do not prove least privilege.

Negative tests alone:

```text
Service cannot delete database -> PASS
```

do not prove it has enough permissions to function.

A sound policy must satisfy:

\[
\text{Required Operations} \subseteq \text{Effective Allowed Operations}
\]

and within expected policy scope:

\[
\text{Forbidden Operations} \cap \text{Effective Allowed Operations} = \varnothing
\]

This is a logical relation over defined and tested operations; it does not mean every conceivable attack vector has been modeled. Re-review whenever the application changes so required/forbidden lists do not go stale.

## 79. Deployment Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| T01 | Reader reads approved collection | ALLOW |
| T02 | Reader updates/deletes | DENY |
| T03 | Reader creates index/user | DENY |
| T04 | Writer writes approved resource | ALLOW |
| T05 | Writer deletes unrelated resource | DENY |
| T06 | Runtime runs DDL | DENY |
| T07 | Migrator runs approved DDL | ALLOW within scope/time |
| T08 | Migrator expires | Privilege revoked |
| T09 | Backup reads/copies approved dataset | ALLOW per policy |
| T10 | Backup alters users/roles | DENY |
| T11 | CDC reads approved changes | ALLOW |
| T12 | CDC updates source | DENY |
| T13 | Staging role reaches production | DENY |
| T14 | Different workload assumes privileged role | DENY |
| T15 | Cross-tenant point lookup | DENY |
| T16 | Cross-tenant list/export/search | DENY |
| T17 | Reader accesses sensitive data out of scope | DENY |
| T18 | Redis ACL GET approved prefix | ALLOW |
| T19 | Redis ACL write/admin commands | DENY |
| T20 | DynamoDB GSI outside resource policy | DENY |
| T21 | DynamoDB LeadingKeys mismatch | DENY |
| T22 | Cassandra role without MODIFY | UPDATE DENY |
| T23 | Mongo inherited role overly broad | Detection/rollback |
| T24 | Rotate credentials across multiple pods | Zero unexpected admin fallback |
| T25 | Old secret after revocation | DENY per contract |
| T26 | SDK credential chain resolves wrong identity | Detection |
| T27 | High-volume export by reader | Alert/quota/action |
| T28 | Forgotten temporary grant | Detected/revoked |
| T29 | Orphaned account after service retirement | Disabled/deleted |
| T30 | Auth disabled in test topology | Detection, no false PASS |
| T31 | Deny logs contain secrets/PII | Zero leakage |
| T32 | Role policy drift after deploy | Diff + alert |

Destructive tests must run on isolated test resources or approved policy simulations, never issuing commands that destroy live data.

## 80. Acceptance Criteria

| ID | Criterion | Evidence |
| --- | --- | --- |
| AC-01 | Every workload has an owner and managed identity | Service account inventory |
| AC-02 | Prod/staging/dev identities are isolated | Cross-environment deny tests |
| AC-03 | Runtime never uses root/admin | Effective permission inspection |
| AC-04 | Read/write/DDL/admin separated by duty | Role matrix |
| AC-05 | Reader has clear negative permissions | Integration tests |
| AC-06 | Writer writes only to approved resources | Integration tests |
| AC-07 | CDC lacks unnecessary source write privileges | Connector account tests |
| AC-08 | Backup/export roles and outputs are scoped | Backup audit |
| AC-09 | IAM trust/assume paths restrict workloads | Trust policy tests |
| AC-10 | Zero hard-coded secrets in Git/images | Secret scan |
| AC-11 | Credentials rotate and revoke cleanly | Rotation drill |
| AC-12 | Old credentials stop working after revocation | Auth test |
| AC-13 | Role inheritance and effective grants are inspected | Effective-access report |
| AC-14 | Permission changes go through review/IaC | Change audit |
| AC-15 | Temporary elevated grants have expiry | Approval/access logs |
| AC-16 | Break-glass is isolated from runtime | Incident runbook |
| AC-17 | Tenant authorization does not trust client headers | Cross-tenant tests |
| AC-18 | Sensitive data does not leak via read projections/CDC | Data-classification tests |
| AC-19 | DynamoDB table/index/condition policies are accurate | IAM integration tests |
| AC-20 | MongoDB roles are scoped by collection | Auth tests |
| AC-21 | Cassandra/ScyllaDB authN/authZ truly enabled | Cluster settings + test |
| AC-22 | Redis command/key ACLs are accurate | ACL dry-run/integration tests |
| AC-23 | Network/TLS and workload identity reinforce each other | Deployment security review |
| AC-24 | Audits link principals to business operations | Trace/audit drill |
| AC-25 | Anomalous privileges/exports trigger alerts | Monitoring test |
| AC-26 | Orphaned accounts are detected | Offboarding review |
| AC-27 | Rate limits/quotas protect broad reads | Abuse/load tests |
| AC-28 | Principals cannot self-escalate privileges | Privilege escalation tests |
| AC-29 | Tests contain no destructive production commands | CI/test isolation |
| AC-30 | Security policies match real versions/topologies | Environment verification |
| AC-31 | Positive functional success is not confused with least privilege | Test evidence review |
| AC-32 | Rollback/recovery exists for faulty grant changes | Access incident drill |

Specific thresholds (review cadence, token lifetime, revocation SLA, audit retention) must be set by the organization based on risk classification and compliance obligations; there is no single safe default for every system.

## 81. Exercise 1: Designing a Role Matrix for Java Microservices

System components:

```text
catalog-api
order-query-api
order-command-api
payment-worker
search-projector
schema-migrator
backup-agent
```

Resources:

```text
catalog
orders
order_outbox
payment_ledger
orders_search
change_stream
```

Requirements:

1. Give each workload its own service identity.
2. List read, write, delete, DDL, and admin per resource.
3. Specify environment and owner.
4. Identify the two privilege groups with the largest blast radius.
5. Separate continuous permissions from temporary migration permissions.
6. Write at least three negative permission tests per workload.
7. Propose credential management and rotation.
8. State clearly which permissions the database enforces and which the application enforces.

## 82. Exercise 2: Fixing an Overly Broad Account

A read-only service:

```text
Principal: report-api
Granted: dbAdmin, readWrite all shop DBs
```

Requirements:

- List the excessive actions.
- Identify the collections/tables that truly need read access.
- If reports export 2 million records monthly, should they share the same API account?
- Create a dedicated reader role and separate export job identity.
- Plan a zero-downtime credential migration.
- Propose tests verifying DELETE and CREATE INDEX are denied.
- Assess whether the report API should read PII and how to separate data.

## 83. Exercise 3: DynamoDB IAM and Tenant Isolation

A table has:

```text
PK = tenantId
SK = orderId
```

Role `orders-api-prod` has:

```text
dynamodb:GetItem, Query, UpdateItem on table Orders
```

Tasks:

1. Distinguish IAM role scope from end users T1/T2.
2. State when `LeadingKeys` can be used.
3. If all requests use one multi-tenant service role, is that enough to isolate individual tenant users?
4. Propose an application authorization guard.
5. Write an integration test where user T1 tries to read T2's order.
6. Review GSI access and transaction policies.
7. If the app needs `Scan` for migration, which role should hold it?

## 84. Exercise 4: MongoDB Custom Roles

Collections:

```text
orders
orders_by_customer
payment_ledger
order_outbox
```

Design:

```text
order_reader:
    find orders_by_customer only

order_writer:
    find/insert/update orders, insert outbox only

payment_ledger_reader:
    find payment_ledger only

schema_migrator:
    approved schema/index changes
```

Requirements:

- Write equivalent role definitions for your MongoDB version.
- Verify `authSource`.
- Test positive and negative operations.
- Check role inheritance.
- Handle transactions spanning multiple collections.
- Never grant `createUser` or `dropDatabase` to runtime accounts.

## 85. Exercise 5: Redis ACLs and Key Prefixes

Redis keys:

```text
profiles:T1:U-101
profiles:T2:U-202
ratelimit:T1:api
queue:notifications
```

Design:

- Reader only GETs profiles within permitted scope.
- Rate-limit worker only touches bucket keys and required commands.
- Queue consumer only runs permitted stream operations.
- Separate operator ACL and ADMIN role.

Answer:

1. Does `~profiles:*` block tenant T2 on a shared principal?
2. Why can `+@all` or `+@write` be too broad?
3. If a worker runs Lua `EVAL`, what must be evaluated?
4. How do you test auth denials on your current Redis version?
5. Why must a cache-only Redis instance never hold a shared production admin secret?

## 86. Exercise 6: Secret Leak Incident

An access key for `order-command-prod` appeared in a build log. The organization does not yet know whether it was used externally.

Design the response:

1. Identify the affected principal, actions, resources, and trust scope.
2. Revoke/disable the compromised credential per emergency procedure.
3. Rotate/replace the workload identity.
4. Check for connections/pods still using the old credential.
5. Inspect audit logs for anomalous reads, writes, or exports.
6. Reconcile critical business records.
7. Avoid logging the secret again while debugging.
8. Restrict build runners from holding production access.
9. Update secret scanning and runbooks.
10. Evaluate how overly broad privileges expanded the blast radius.

## 87. Exercise 7: Migration and Break-Glass

A migration must add an index to the `orders` collection and backfill a projection. During deployment, the worker returns unauthorized.

Tasks:

- Identify which account needs `createIndex` and which needs projection read/write.
- Check whether the error is a real missing permission or a wrong identity/authSource.
- Never grant `root` to all APIs to clear the error.
- Define approval and expiry for elevated access.
- Test mutations and delayed retries during migration.
- Verify role cleanup after deploy.
- Prepare rollback and auditing plans.

## 88. Runbook When a Java Service Receives `Unauthorized`

### Phase A — Stay Safe

1. Do not switch connections to an admin user as a workaround.
2. Confirm service/workload, environment, Region, and target DB.
3. Check the actual principal (without printing secrets).
4. Record operation name, action, resource, and timestamp.
5. Distinguish authentication failure from authorization denied.
6. Do not enable full query payload logging containing PII.

### Phase B — Isolate Scope

7. Check recent deployments or role changes.
8. Check credential rotation and expiry.
9. Check workload identity trust/session.
10. Check Mongo `authSource`/DB roles or Dynamo IAM roles.
11. Check CQL authN/authZ mode and Redis ACLs.
12. Check whether resource ARNs, indices, tables, collections, or key scopes changed.
13. Check inherited grants and explicit denies/conditions.
14. Verify whether the request is genuinely permitted by business rules.

### Phase C — Choose the Fix

15. If the request is invalid: fix the application so it stops invoking unauthorized actions.
16. If the service needs a valid action: add the **smallest permission** with review.
17. If the role targets the wrong environment: fix bindings/trust; never open cross-env access.
18. If a token expired: fix the credential provider/rotation.
19. If schema migration needs elevated rights: use a temporary migrator.
20. If the engine cannot enforce tenant scope: add app/security boundaries or revisit the data model.
21. Avoid expanding rights with timeless wildcards.

### Phase D — Verify

22. Run positive tests for the business operation.
23. Run negative tests for DELETE/DDL/admin/out-of-scope resources.
24. Verify production runtime uses the right principal.
25. Confirm auth errors return to expected levels.
26. Check logs/audits contain no secrets.
27. Confirm cross-tenant isolation is unaffected.
28. Verify behavior across all pods, workers, and Regions in scope.

### Phase E — Post-Incident Review

29. Update the role matrix and permission inventory.
30. Record owner, reason, approval, and expiry for any new grant.
31. Add regression tests preventing broad permissions from returning.
32. Evaluate whether workloads/credentials can be split cleaner.
33. Check policy-as-code drift.
34. Review revocation and last-used telemetry.
35. Update runbooks so similar incidents never lead to blind `grant admin`.

## 89. Runbook When a Service Account Compromise Is Suspected

1. Identify affected credentials/tokens and principals.
2. Compute blast radius from **effective permissions**, not just role names.
3. Identify sensitive resources, backups/exports, and affected tenants.
4. Revoke/disable credentials and assume paths per emergency procedure.
5. Isolate workloads/network paths if needed per the response plan.
6. Preserve audit logs, access history, and evidence under restricted access.
7. Search for anomalous activity: scans/exports, DDL, deletes, security role changes.
8. Reconcile writes that may have committed even if ACKs were lost.
9. Provision a new narrow identity and roll it out per environment.
10. Never re-enable broad admin grants simply because a service is failing.
11. Audit secrets across logs, artifacts, and CI.
12. Evaluate notification and legal/compliance obligations if data was impacted.
13. Set alerts for old credentials and unusual sources.
14. Run allow/deny validation and recovery checks.
15. Document root cause and fix IAM trust, role scope, and app boundaries.

## 90. Misconceptions to Eliminate

**"The database has a password so everything is safe."** Passwords only authenticate; allowed actions depend on roles and policies.

**"One readWrite account for all services is easier to operate."** It multiplies the damage whenever a single service is exploited.

**"Read-only is harmless."** It can still read and exfiltrate all sensitive data.

**"The app authenticates users, so the DB account can use root."** User auth and workload authorization are two separate boundaries.

**"A Tenant ID in JSON creates isolation by itself."** Not if the DB credential can access other records and the app fails to check.

**"A role named `reader` probably reads only a few fields."** Check effective permissions and field/data layout.

**"MongoDB `readWrite` only writes to one table."** Scope depends on the database resource/role and may be much broader.

**"DynamoDB IAM Query returns only the principal's tenant."** Only when keys, schemas, and policy conditions actually enforce it.

**"Redis `~profiles:*` means each user sees only their own profile."** Prefix ACLs have no awareness of end users.

**"CQL MODIFY is always insert-only."** Verify your engine's CQL permission semantics.

**"Public internet is off, so using admin credentials in the app is fine."** RCE, SSRF, and lateral movement can still abuse them.

**"Enabling debug tracing makes logging DB passwords okay."** Never; avoid secrets and PII in logs.

**"Rotating passwords removes excessive permissions."** No; authorization scope does not change.

**"Updating a secret in the manager immediately revokes all live connections."** Connections, tokens, and session caches have their own lifecycles.

**"Using the SDK default credential chain guarantees a minimal role."** It only selects a credential provider; effective rights depend on the assigned identity.

**"A policy file with no wildcards proves narrow effective access."** Inherited roles, resource policies, or broad trust may still exist.

**"Running positive tests is enough."** Negative tests are what catch over-provisioned permissions.

**"When migration fails, give the API root until it finishes."** DDL belongs in a controlled migrator.

**"A role unused for 7 days can be deleted immediately."** Rare restore/batch permissions need lifecycle evaluation and a plan.

**"Service accounts without owners are normal."** Orphaned identities create uncontrolled access risks.

**"An IAM role allowing a DB operation means business rules allow it."** Database authorization does not enforce business invariants.

## 91. Implementation Checklist

```text
[ ] Every workload has a service identity, owner, purpose, and environment.
[ ] Never use database root/admin for runtime APIs.
[ ] Separate reader, writer, CDC, migration, backup, and security-admin where appropriate.
[ ] Role scopes specify exact actions and resources.
[ ] Data sensitivity and tenant boundaries are modeled.
[ ] App authenticates and authorizes end users independently of the DB principal.
[ ] NoSQL enforcement capabilities and limitations are explicitly documented.
[ ] No broad wildcards without approval.
[ ] Role inheritance and effective permissions are checked.
[ ] Trust policies accept only approved workloads.
[ ] Dev/staging/prod credentials are never reused.
[ ] Prefer workload identities/short-lived credentials where available.
[ ] Zero secrets in source, images, logs, or traces.
[ ] TLS and network segmentation match policy.
[ ] Credential rotation and revocation are drilled.
[ ] Existing connection/session behavior after revocation is understood.
[ ] Migrations use temporary scoped identities and cleanup.
[ ] Backups/exports have dedicated data restrictions and auditing.
[ ] CDC reads only needed sources/fields and target pipelines are protected.
[ ] MongoDB users/roles/authSource are verified.
[ ] DynamoDB IAM tables/indices/conditions are verified.
[ ] Cassandra/ScyllaDB authentication/authorization are genuinely enabled.
[ ] Redis ACL command/key patterns are tested.
[ ] Positive tests for allowed operations are executed.
[ ] Negative tests for out-of-scope operations are executed.
[ ] Cross-tenant tests cover point lookups, lists, search, caches, and exports.
[ ] Audits safely record principal, resource, action, and decision.
[ ] Alerts cover privileged operations, scans/exports, and role drift.
[ ] Orphaned identities are revoked during offboarding.
[ ] Runbooks exist for Unauthorized errors, secret leaks, and break-glass.
[ ] Least-privilege reviews repeat after schema, driver, or workload changes.
```

## Conclusion

**Service accounts, roles, and the principle of least privilege** form the foundation for limiting risk when a Java workload or connector interacts with NoSQL. The starting point is **giving every service a clear identity**, defining rights by **action, resource, data scope, environment, and duration**, and separating runtime readers/writers, CDC, migrations, backups, and administration. An identity can authenticate successfully yet still be denied when attempting an operation outside its job.

NoSQL systems implement authorization differently: MongoDB provides database users/roles and custom privilege actions; DynamoDB relies on IAM roles, resource ARNs, and conditions; Cassandra/ScyllaDB provide CQL roles and GRANT/REVOKE within engine-supported scopes; Redis provides ACL commands and key patterns. Regardless of mechanism, **database workload authorization never replaces end-user/tenant authorization**, and "read-only" privileges can still be overly broad if they expose sensitive data or all tenants.

A strong design requires **credential lifecycle management and rotation/revocation**, short-lived workload identities where feasible, TLS/network controls, policy-as-code, auditing, permission-drift monitoring, and **both positive and negative tests** using real principals. Elevated privileges for migrations or break-glass must be **purpose-bound, time-bound, and revocable**. Never fix `Unauthorized` errors by blindly granting admin rights, and never treat the mere presence of a policy file as proof of right effective access.

The ultimate goal is simple: **every workload performs the exact job approved for it, cannot easily act outside its scope, and if compromised or buggy, the resulting damage can be contained, detected, and resolved**.

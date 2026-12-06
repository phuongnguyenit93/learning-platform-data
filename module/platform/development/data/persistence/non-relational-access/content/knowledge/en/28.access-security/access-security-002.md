# Separating Read, Write, Admin, and Data Migration Accounts

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access multiple NoSQL models: MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). Each management system has its own **authentication and authorization model**. However, the general design principle of the **Access Security** chapter is: **a component receives only the permissions needed to perform its own job**, never sharing the same administrative account across HTTP APIs, write workers, and schema migration tools.

Suppose a Java API only needs to display order status. If the API connects to MongoDB with an account that can drop collections, modify accounts, create indexes, and operate across all databases, then an SQL/NoSQL injection vulnerability, programming bug, or environment variable leak can turn a read path into a data-destruction incident. Separating identities helps limit the **blast radius** of any single failure. Yet it **does not by itself replace** user authentication, tenant checks, and business rules.

**Key takeaway:** *Authorize by workload identity, by resource, and by action; reserve administrative and data-migration privileges for separate, time-bounded, audited, and approval-gated processes. Never use a single "read/write/admin-everything" account for convenience.*

## Learning Objectives

After this lesson, the learner will be able to:

- Design separate **service identities** for reading, writing, administration, migration/backfill, and data synchronization tasks.
- Build a **permission matrix** by use case, database/collection/key pattern/table/graph, and environment.
- Explain the limitations of **MongoDB roles**, **Redis ACL**, **Cassandra role-based access control**, and **Neo4j privileges**; never assume different systems share the same authorization granularity.
- Configure Java clients/pools, secrets management, and TLS without embedding passwords in source code, Git, logs, or shared URLs.
- Execute migrations following **expand → migrate/backfill → verify → contract**, keeping migration credentials isolated from application runtime.
- Write **negative tests**: read accounts must be denied on writes; write accounts cannot create users or drop schemas; migration accounts lose privileges after the job finishes.
- Handle permission errors as configuration/security issues requiring investigation rather than silently falling back to an admin account.

Administrative commands in this lesson **are lab-environment examples only**, containing placeholders rather than real passwords; syntax, permissions, and fine-grained authorization capabilities vary by version, edition, and cloud service. Before applying to production, verify official documentation, the database version, and the active authentication configuration. Do not run permission changes or account resets in shared environments without approval.

## 1. Starting from Assets, Risks, and Trust Boundaries

### 1.1. A Java System Has Multiple Data Access Paths

~~~text
                           Human administrator
                                   |
                                   v
                              Admin console
                                   |
      HTTP requests                | time-bound operations
            |                      |
            v                      v
    API / BFF services       Schema migration job
       /          \\                |
  GET/read      commands           |
      |            |               |
      v            v               v
  READ identity WRITE identity  MIGRATION identity
      |            |               |
      +------------+---------------+
                   |
          NoSQL databases
  MongoDB / Redis / Cassandra / Neo4j
                   ^
                   |
          CDC / projector identity
                   ^
                   |
             Outbox / event log
~~~

This is a **logical role** diagram; not every service needs to hold simultaneous connections to all four stores. An API that only reads MongoDB does not need Neo4j credentials. A worker moving MongoDB events to Neo4j typically needs **restricted read access at the source and restricted write access at the target**; it does not need admin privileges on either system.

### 1.2. Incident Types That Must Be Contained

| Risk | With an All-Powerful Account | With Proper Separation |
| --- | --- | --- |
| Read API exploited | Attacker can delete data/alter schema | Only has read permission on the granted resource set |
| Bug in write worker | Can create/drop users/indexes | Can only write to target collection/table/graph |
| CI credentials leaked | Can access entire cluster indefinitely | Separate migration credentials, expired and narrowly scoped |
| Cross-tenant query bug | Can read all tenants if role is broad | Stronger tenant isolation via resource scope, yet **still requires business authorization** |
| Misbehaving CDC worker | Can mutate source and target | Source is read/stream-only, target only writes its own projection |
| Faulty backfill command | Can corrupt entire DB | Scoped to specific table/collection with guards/preview/rollback |
| Single secret leaked | Entire application and admin impacted | Only permissions bound to the leaked principal, revocable independently |

The goal is not "no credential ever has elevated privileges." The goal is **putting elevated privileges in the right process, at the right time, on the right resource, with the right approver**, while keeping normal runtime paths free of them.

### 1.3. Three Protection Layers That Must Not Be Conflated

1. **User identity:** which actor is calling the HTTP API, and what roles/claims do they hold?
2. **Service identity:** which credentials does the Java process use to connect to MongoDB/Redis/Cassandra/Neo4j?
3. **Data rules:** is the actor allowed to view Order O-101 of tenant A, update its status field, or delete this graph link?

A database `read` role usually only knows that the service is allowed to run a command type on a resource; it **does not automatically know** whether the current HTTP user belongs to tenant A, is allowed a refund, or has a locked account. Conversely, `@PreAuthorize` in Java does not compensate for a leaked database credential that holds `DROP DATABASE`.

## 2. Separating Identities by Workload Instead of Sharing a Superuser

A minimal system should consider the following identities:

| Logical Identity | Job | Expected Maximum Permissions | Should Not Have |
| --- | --- | --- | --- |
| `order-api-reader` | API fetching Orders, looking up status | Read required Orders/projections | Insert/update/delete, DDL, user management |
| `order-command-writer` | Applying validated commands | Necessary read + scoped insert/update on Order | Drop collection, create user, grant role, cluster admin |
| `order-history-consumer` | Writing history/read models | Read permitted stream/outbox + write target history | Permission to edit source Orders if only a projector |
| `data-backfill-runner` | Migrating data per plan | Read source and write target per job, possibly narrow metadata access | Cluster-wide admin and permanent credentials |
| `schema-migrator` | Creating indexes/tables/constraints per release | DDL scoped by schema/collection/graph | Reading secrets or data outside migration scope |
| `db-operator` | Backup, restore, monitoring, rotation | Corresponding operational task permissions | Used from HTTP applications |
| `security-admin` | Creating accounts/roles, granting and revoking permissions | IAM/DB security management permissions | Default access to business processing flows |
| `break-glass-admin` | Controlled emergency recovery | Elevated privileges in short-lived sessions | Permanent credentials inside pods/jobs |

These names are **naming patterns**, not built-in roles of the four databases. A deployment may further separate `inventory-reserver`, `fraud-readonly`, `audit-reader`, or `billing-writer` according to **different data and business scopes**. Do not create excessive ownerless accounts; each account needs a purpose, accountable owner, lifecycle, and revocation policy.

### 2.1. Separating by Application, Environment, Task Type, and Resource

~~~text
prod/order-api-reader        ≠ staging/order-api-reader
prod/order-api-reader        ≠ prod/inventory-api-reader
prod/order-api-reader        ≠ prod/order-command-writer
prod/order-command-writer    ≠ prod/schema-migrator
human/alice                  ≠ service/order-api
~~~

A secret shared across dev/staging/prod increases blast radius; credentials shared among multiple services break audit attribution and make independent revocation difficult. **Role names** can be shared, but **principals/credentials** should have distinct ownership and lifecycles.

### 2.2. Role and Principal Are Two Distinct Concepts

A **role** describes a group of permissions. A **principal/account** is an authenticated entity assigned that role. Multiple service accounts can belong to a single read role, enabling systematic policy updates. However, services should not share **the same username/password**, because logs and audits cannot distinguish who issued a command.

~~~text
role: commerce_order_reader
  - read orders within selected resource scope

principal: prod-orders-http-read
  -> commerce_order_reader

principal: prod-reconciliation-read
  -> commerce_order_reader

principal: prod-orders-command
  -> commerce_order_writer (separate role/secret)
~~~

### 2.3. Excessive Permissions Often Hide in Convenience Features

A developer might grant `readWrite` or `admin` because ORM startup "auto-creates indexes," the driver "performs metadata discovery," a health check "needs a command," or an integration test "lacks permission." Instead of opening full privileges:

1. Identify the **exact denied command**, resource, and execution phase.
2. Check whether index/schema creation can be moved to a **migration job**.
3. Check which metadata/handshake permissions the driver requires for its version.
4. Grant **only that narrow permission** or change the health-check method; never turn runtime into admin.
5. Add negative tests so privileges are not "re-opened" in future releases.

## 3. Building a Permission Matrix Based on Commands and Resources

An authorization design must describe **who does what on what**. Example for Order operations:

| Workload | Read Order | Write Order | Read Event Log | Write History/Graph | Create Index/Schema | Create User/Grant |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| HTTP read service | ✓ | — | — | — | — | — |
| Order command service | ✓ | ✓ | — | — | — | — |
| CDC publisher | As required | — | ✓ | — | — | — |
| History projector | — | — | ✓ | ✓ at target | — | — |
| Schema migration job | Per migration | Limited if backfilling | — | Limited | ✓ scoped | — |
| Database security admin | Not by default | Not by default | — | — | Per task | ✓ |
| Break-glass session | Per incident | Per incident | Per incident | Per incident | Per incident | Per incident |

In the matrix, ✓ **never** means "every database, every collection, every key." It must be specified down to:

- MongoDB: database, collection, action (`find`, `insert`, `update`, `remove`, `createIndex`...).
- Redis: username, commands/command categories, key patterns, and channel patterns if using Pub/Sub.
- Cassandra: keyspace/table/role and resource permissions (e.g., `SELECT`, `MODIFY`, `ALTER`).
- Neo4j: database, graph, label/relationship type/property, and privileges supported by the edition/version.

### 3.1. Explicitly Specify Read Permissions Needed for Writes

In practice, a writer may need to read the current version, look up an idempotency receipt, or check if a row exists. A writer does not have to be **strictly write-only** if the business flow requires reads. The rule is to **grant only the scoped reads the writer genuinely needs**, not turn the writer into a system-wide reader.

### 3.2. Do Not Assign Permissions Mechanically from HTTP Verbs

`GET /orders` might write an audit entry, refresh a cache, or update a rate-limit counter. `POST /search` might be read-only. Database roles must reflect the **operations actually executed on the backend**, not the HTTP method name. Offload audit/cache mutations to appropriate adapters/workers instead of granting full Order DB write permissions to a search endpoint.

### 3.3. Tracing Backward from Queries to Permissions

~~~text
API route + trusted principal
      |
      v
Application command/query
      |
      v
DAO / driver method
      |
      v
Database resource + operation
      |
      v
Expected allow/deny
~~~

An effective practice is maintaining a **test-driven permission manifest** listing expected allowed operations and expected denied operations. After every migration or driver change, run integration tests in an isolated environment with the **exact production-like principal**—do not run tests with an admin account and assume read-only will also work.

## 4. User Authentication Layer vs. Database Authorization Layer

### 4.1. Example of Leaking Across Tenants

Incorrect:

~~~java
OrderDoc findOrder(String orderId) {
    return orders.find(eq("_id", orderId)).first();
}
~~~

Even if the Java principal only has `find` permission on the `orders` collection, it can still read **another tenant's Order** if the query is unscoped and the DB lacks an appropriate row-level policy. A read role is not a tenant policy.

Minimal read path:

~~~java
OrderDoc findOrder(
        String authorizedTenantId, String orderId) {
    return orders.find(and(
        eq("tenantId", authorizedTenantId),
        eq("_id", orderId)
    )).first();
}
~~~

`authorizedTenantId` must be derived from the **authenticated security context** and application policy; never blindly trust an arbitrary user-supplied `X-Tenant-Id`. Parameter binding prevents injection but **does not grant authorization on its own**.

### 4.2. Service Identity Does Not Replace Business Approval

A writer permitted by the DB to run `update` on `orders` can still mistakenly change `status` from `CANCELLED` to `PAID`. The database does not understand the Order state machine. The application must verify:

- Does the actor have permission to perform the action?
- Does the Order belong to the right tenant?
- Is the transition from the old state to the new state valid?
- Do version/preconditions protect concurrent updates?
- Does operation ID/idempotency prevent duplicate submissions?
- Does transaction confirmation draw evidence from the **source-of-truth**, not from Redis cache or a search projection?

### 4.3. Re-Checking Permissions When Data Changes

Checking permissions once at the start of an HTTP request is insufficient for all long workflows. If an ACL is revoked or an object changes owner, specify when to re-check, token/policy freshness, and transaction semantics. For private data or irreversible commands, **fail closed** when permissions cannot be verified per the threat model; never fall back to admin credentials to "maintain uptime."

## 5. Controlled Permission Granting Process

A logical manifest helps security admins review requests:

~~~yaml
identity: prod-order-command
ownerTeam: order-platform
environment: production
purpose: "Apply validated order state transitions"
expiresAt: null
authentication: "secret-manager-managed"
resources:
  - engine: mongodb
    database: commerce
    collection: orders
    actions: [find, insert, update]
  - engine: mongodb
    database: commerce
    collection: operation_receipts
    actions: [find, insert]
deniedExamples:
  - mongodb: "drop collection or database"
  - mongodb: "create role/user or grant privileges"
  - redis: "not required, no Redis credential issued"
reviewCadence: "quarterly"
~~~

This is an **illustrative policy manifest sample**, not a format automatically ingested by the four DBs. `expiresAt: null` here represents a long-lived production identity with **mandatory secret rotation** and clear ownership; migrations/break-glass identities should have short lifetimes. Permission verbs express design intent and are not proven valid until actual roles and negative tests are verified.

### 5.1. Service Principal Lifecycle

~~~text
Ticket / approved change request
   -> define owner, resource and actions
   -> peer/security review
   -> provision identity + narrow roles
   -> store secret / workload identity
   -> test ALLOW and DENY
   -> deploy and monitor auth errors
   -> periodically review / rotate
   -> revoke when workload retired
~~~

**Orphaned accounts** or credentials granted and never revoked are a form of security debt. Administrators need an identity inventory keyed by application/environment/owning team, last-used timestamp, and rotation date—not just database usernames.

### 5.2. Human Accounts and Machine Accounts Are Different

Humans use personal accounts via SSO/MFA with audited administrative activity; services use machine credentials or workload identities issued to processes. Never share a human admin account for CI to run migrations, and never grant a human account permanent superuser access just to ease debugging.

### 5.3. Preventing Privilege Creep

When an application reports `Unauthorized`, do not "temporarily add an admin role to test" and forget to revoke it. The proper workflow is to identify the actual missing permission, adjust migration/health check/connection config, or add the **smallest action on the smallest resource**, with expiry/review and negative tests confirming dangerous privileges remain denied.

## 6. MongoDB: Authorizing by Database, Collection, and Privilege Action

MongoDB has **users** (principals) assigned **roles**; each role consists of permissions by **resource** and **action**. Built-in roles such as `read`, `readWrite`, `dbAdmin`, `userAdmin`, `clusterMonitor`, or `root` grant different access levels. Choosing the right role does not mean every deployment needs custom roles, but for strictly scoped applications, a **custom role on specific collections** makes proving blast radius much easier than a broad database-wide role.

### 6.1. Distinguishing `read` and `readWrite`

| Goal | Option to Consider | Misconception to Avoid |
| --- | --- | --- |
| Read a permitted database | Built-in `read` or custom `find` | Can write, create users, or alter schema |
| CRUD on a database | `readWrite` or custom per-collection permissions | Every writer needs permission to drop all collections |
| Create/modify indexes, schema/collection metadata | DDL permissions or narrow DB admin role | Runtime CRUD should run under `dbAdmin` |
| Manage users/roles | User/role management privileges, dedicated security account | `userAdmin` is a "small," non-dangerous permission |
| Server monitoring | Narrow monitor permissions | Monitoring agent needs `root` |

Note: `userAdmin` or user/role management privileges can **enable indirect privilege escalation** by granting new roles; never treat it as a type of reader. `dbAdmin` focuses on DB resource and metadata administration, not application runtime accounts; exact permissions of built-in roles must be verified against the MongoDB/server/Atlas version.

### 6.2. Creating a Single-Collection Read-Only Role

In **mongosh in a lab environment** using an account authorized to create roles:

~~~javascript
use commerce

db.createRole({
  role: "orders_reader",
  privileges: [{
    resource: { db: "commerce", collection: "orders" },
    actions: ["find"]
  }],
  roles: []
});
~~~

This role illustrates a backend reader restricted to `find` on `commerce.orders`. An application might also need to read `order_receipts` or other collections; in that case, grant each specific resource per use case rather than granting cluster-wide `find` just to avoid configuration errors.

**Mandatory negative tests:** for a principal assigned this role, `find` on the permitted collection must succeed; `insertOne`, `updateOne`, `deleteOne`, `createIndex`, and `drop` must be denied. An application startup attempting to create an index under a reader role is a **signal to move DDL into a migration**, not a reason to grant DDL to the reader.

### 6.3. Creating a Writer Role Without DDL

~~~javascript
use commerce

db.createRole({
  role: "orders_command_writer",
  privileges: [
    {
      resource: { db: "commerce", collection: "orders" },
      actions: ["find", "insert", "update"]
    },
    {
      resource: {
        db: "commerce", collection: "operation_receipts"
      },
      actions: ["find", "insert"]
    }
  ],
  roles: []
});
~~~

The writer application can read Orders to check versions and write receipts, but **cannot** run `remove`, `dropCollection`, `createIndex`, `createUser`, or grant roles. If business logic genuinely requires deleting a document type, consider a dedicated adapter/principal with `remove` on that specific collection; do not open delete privileges across all collections.

**An important limitation:** the MongoDB `update` privilege action on a collection **does not automatically restrict which fields are modified** or enforce state transitions. If a writer has update permission on Order, it can still alter unintended fields unless protected by other layers (validation/schema, domain policy, separate collections...). Protect **business invariants** with input validation, conditional updates/versioning, and auditing.

### 6.4. Independent Principals for Reader and Writer

Example creating users for the roles above via securely administered mongosh:

~~~javascript
use commerce

// Run in an admin tool with interactive secret input.
db.createUser({
  user: "svc_orders_read",
  pwd: passwordPrompt(),
  roles: [{ role: "orders_reader", db: "commerce" }]
});

db.createUser({
  user: "svc_orders_write",
  pwd: passwordPrompt(),
  roles: [{
    role: "orders_command_writer", db: "commerce"
  }]
});
~~~

`passwordPrompt()` is an interactive mongosh helper; automated provisioning environments normally integrate a secrets manager/IAM instead of waiting for prompts. Never commit passwords or leave passwords in shell history; avoid `pwd: "123456"` in scripts. On Atlas, UI/API capabilities and constraints for database users and roles differ from self-managed; map to the actual control plane rather than assuming `db.createRole` is available on every managed tier.

### 6.5. MongoDB Migrations Require Permissions Different from CRUD

A release may require:

~~~text
Create index on orders(tenantId, orderId)
Add / change document validator
Backfill sourceVersion field in older Order documents
Verify counts, duplicates and query plans
~~~

Index creation needs the corresponding `createIndex` privilege, changing a validator may need `collMod`, and backfilling may need `find/update` on the collection. Do not add these to `orders_command_writer` just because application deployment calls `ensureIndex`. Create a **migration identity** with scoped permissions, run it under a change ticket/maintenance window, and revoke it upon completion.

If the migration needs to create a new collection, that privilege differs from `createIndex` on an existing collection. If `dropIndex`/`dropCollection` is needed for a contract phase, treat it as a **high-risk** step with backup/rollback and separate approval.

### 6.6. Change Streams and CDC Require Separately Defined Privileges

A consumer using MongoDB change streams may require `find` and `changeStream` on the monitored resource depending on server/version. Never assign `root` by default to a CDC worker because "the stream couldn't read." Scope the stream to collection, database, or deployment; verify matching roles/permissions, resume tokens, lag, permission to read event payloads, and the scope of synchronized data.

Reading change streams from MongoDB **does not grant write permissions** to Redis, Cassandra, or Neo4j. The projector holds **separate credentials for each target**, authorized only to update the read models it owns.

### 6.7. MongoDB Authorization Does Not Prove Tenant Isolation

If multiple tenants are stored in the same collection, a reader role with `find` on the collection can query all documents; filtering by `tenantId` belongs to the application. When the threat model demands strong isolation between tenants, consider database/collection separation, database-native controls, network isolation, or dedicated architectures rather than relying solely on `tenantId` in queries. Every change must be weighed against operational and schema migration costs.

## 7. Redis: ACLs Restrict Commands, Key Patterns, and Channels

Redis ACLs (from Redis 6 onward, with detailed features depending on version) support authorization by **user**, **command/category**, and **key pattern**; newer versions add scoping for **Pub/Sub channel patterns**. Unlike MongoDB, Redis has no table/schema to grant `SELECT` on a collection; you must proactively design **key namespaces** and permitted commands.

### 7.1. Design the Namespace Before Writing ACLs

~~~text
commerce:orders:shop-a:O-101:summary
commerce:orders:shop-a:O-102:summary
commerce:orders:shop-b:O-201:summary

commerce:inventory:shop-a:SKU-42
commerce:sessions:shop-a:user-17
commerce:ops:checkpoint:worker-5
~~~

A principal dedicated to the Orders read path does not need `GET commerce:sessions:*` or `DEL commerce:ops:*`. However, Redis key naming **does not provide authorization by itself** if the application accepts arbitrary key names directly from clients. Query construction must take the tenant from the verified principal.

### 7.2. Illustrative ACL for a Reader

In **interactive redis-cli**, using admin credentials in lab only:

~~~text
ACL SETUSER svc_orders_read reset on >REPLACE_WITH_RANDOM_SECRET ~commerce:orders:* +GET +MGET +PTTL +PING
~~~

The intent:

- `reset on` resets flags and enables the user.
- `>...` sets a new password (placeholder only; use secure secret provisioning).
- `~commerce:orders:*` restricts keys to matching patterns for commands taking key arguments.
- `+GET +MGET +PTTL +PING` enables only the commands the reader needs.

**Do not paste lines containing `>` directly into an OS shell** assuming it will not be interpreted as redirection; use a compatible interface/CLI and password provisioning mechanisms that keep secrets out of history/logs. Never use an example secret as a real password.

### 7.3. Redis Writers Receive Only Necessary Commands

~~~text
ACL SETUSER svc_orders_cache_write reset on >REPLACE_WITH_ANOTHER_SECRET ~commerce:orders:* +GET +SET +DEL +EXPIRE +PTTL +PING
~~~

This example permits writing/deleting keys in the `commerce:orders:*` namespace, **not** `FLUSHALL`, `CONFIG`, `ACL`, `SHUTDOWN`, or arbitrary admin commands. Yet `+SET` allows overwriting **any value in the namespace**; ACLs do not automatically restrict the writer to updating only a status field or applying only higher versions. Design narrow key scopes, use-case validation, appropriate CAS/Lua/transactions, and negative tests.

### 7.4. Never Grant `+@all` or `allcommands` to Applications

Redis categories such as `@read`, `@write`, and `@admin` cover sets of commands that vary by version. A broad category may inadvertently expose new commands upon upgrade. For sensitive workloads, **allowlisting specific commands** is easier to verify. Drivers may need `HELLO`, `CLIENT SETINFO`, or handshake/topology commands; if missing, inspect actual requests instead of opening `+@all`.

### 7.5. EVAL/Lua, Pub/Sub, and Redis Streams Require Separate Review

- `EVAL`/`EVALSHA` runs scripts that can invoke multiple commands; accessed commands and keys are still subject to ACL constraints, but granting scripting capability expands the risk surface and requires thorough testing.
- Redis Pub/Sub distinguishes publish/subscribe permissions and **channel patterns** on supported versions. Grant `SUBSCRIBE`/`PUBLISH` and patterns only for channels owned by the service.
- Redis Streams consumers may need `XREADGROUP`, `XACK`, or `XAUTOCLAIM` on the corresponding stream/key scope; they do not necessarily need `XADD` or `DEL`.
- Connections using `MULTI/EXEC` or scripts accessing multiple keys must ensure all keys match ACL patterns, Redis Cluster hash slots, and script atomicity requirements.

Never include `EVAL`, `KEYS`, `FLUSHDB`, `ACL SETUSER`, or `CONFIG SET` in the "default allowed commands" of every Redis app just because an integration test ran under default admin.

### 7.6. ACLs, the Default User, and Cutover Considerations

Do not disable the default user or alter ACLs on production Redis serving live traffic until you know all clients have moved to new credentials. A migration sequence:

1. Provision restricted users and separate secrets.
2. Test application allow/deny behavior on a compatible test Redis.
3. Deploy clients using the new username/password and monitor auth failures.
4. Confirm all services/scripts/monitoring have migrated.
5. Only then revoke the shared/default account under a change window and rollback plan.

In Redis Cluster, ensure ACLs are managed/synced properly across nodes according to topology and managed service behavior. **Permission errors** must never cause an application to fall back to the default user with elevated privileges.

### 7.7. Do Not Use Redis ACLs Like a Bank Vault Guardrail

A Java service granted `+INCRBY` on a given namespace can increment a counter multiple times if the client retries after a timeout. **ACLs only decide whether a command may be invoked; they do not prove idempotency or prevent exceeding quotas.** For balances, access rights, and critical business state, maintain the source of truth, conditional writes, and operation ledgers in the authoritative system.

## 8. Cassandra: Roles and Permissions on Keyspaces and Tables

Apache Cassandra enforces authorization using roles and permissions when the cluster is **configured with the appropriate authenticator and authorizer**. If a self-managed cluster has authentication/authorization disabled, `GRANT` statements do not create end-to-end security; confirm server configuration, network/TLS, permission model, and managed service governance.

### 8.1. Common CQL Permissions

| Permission | Example Purpose | Caveat |
| --- | --- | --- |
| `SELECT` | Read rows from the granted table | Does not imply a row-level tenant filter |
| `MODIFY` | INSERT/UPDATE/DELETE on resource | Typically does not separate "INSERT-only" from DELETE via a basic role |
| `CREATE` | Create tables or scoped resources | Do not grant to HTTP readers |
| `ALTER` | Modify schema/table | Approved migration process only |
| `DROP` | Delete table/keyspace | High-risk permission; never use at runtime |
| `AUTHORIZE` | Grant permissions to other principals | Can lead to privilege escalation; unneeded by apps |
| `DESCRIBE` and role-management privileges | Inspect metadata/roles depending on version | Do not equate with data-read-only |

Cassandra has keyspaces, tables, and role hierarchies. A permission at the **keyspace** level can span multiple tables, whereas table-level permissions have a smaller blast radius. Never grant `ALL PERMISSIONS ON ALL KEYSPACES` to resolve a missing `SELECT` on one table.

### 8.2. Granting a Table-Scoped Reader Role

In **cqlsh on a test cluster**, using an account authorized to create roles and run `GRANT`:

~~~sql
CREATE ROLE IF NOT EXISTS svc_orders_read
WITH LOGIN = true
AND SUPERUSER = false
AND PASSWORD = 'REPLACE_VIA_SECRET_PROVISIONING';

GRANT SELECT ON TABLE commerce.orders_by_id
TO svc_orders_read;
~~~

This illustrates syntax only and contains a **placeholder password**. Never store real secrets in CQL files, command logs, terminal history, or source repositories; production provisioning must use an appropriate secrets manager. Tests must prove the user can `SELECT commerce.orders_by_id` while being denied `INSERT`, `TRUNCATE`, `ALTER`, and `DROP` under the real configuration.

### 8.3. Cassandra Writers and the Limits of `MODIFY`

~~~sql
CREATE ROLE IF NOT EXISTS svc_history_write
WITH LOGIN = true
AND SUPERUSER = false
AND PASSWORD = 'REPLACE_VIA_SECRET_PROVISIONING';

GRANT SELECT ON TABLE commerce.order_events_by_order
TO svc_history_write;

GRANT MODIFY ON TABLE commerce.order_events_by_order
TO svc_history_write;
~~~

If a writer only needs to insert events, Cassandra's `MODIFY` on a table is **broader than INSERT alone** in typical SQL privilege models. It can cover updates and deletes on the table. Reduce blast radius using **dedicated tables, narrow role scopes, event identity, validation, LWT/idempotency, auditing, and network controls**; never claim the permission engine itself enforces immutable events.

### 8.4. Schema Migrations on Cassandra

~~~sql
-- A migration role may need ALTER permission on
-- the specific table to add a column, depending on schema change.
GRANT ALTER ON TABLE commerce.order_events_by_order
TO svc_history_migrator;
~~~

Migrations creating new tables may need `CREATE` on the keyspace; migrations dropping old tables need `DROP` with special approval. Never grant `AUTHORIZE` or `SUPERUSER` to a migration if all it needs is adding a column or index. Cassandra DDL coordinates schema propagation across nodes; migrations must verify schema agreement, compatibility, rollback/retry, and wait times before the app reads the new schema.

### 8.5. Consistency and Security Are Two Separate Problems

`LOCAL_QUORUM`, `ONE`, `SERIAL`, or `LOCAL_SERIAL` are choices governing consistency and conditional writes, **not permission levels**. A `SELECT` role has no awareness of business invariants. An LWT `IF NOT EXISTS` still requires checking `[applied]` and reconciling when the client loses an ACK. Never use consistency levels as a substitute for RBAC or user authorization.

### 8.6. Partitioning and Row-Level Isolation

If two tenants coexist in `commerce.orders_by_id` with partition key `(tenant_id, order_id)`, a service account with `SELECT` on the table **is not inherently restricted to a single tenant**. You must supply the tenant from a trusted principal, use prepared queries with the full partition key, and run negative tests. When strong isolation is required, evaluate keyspace/cluster-per-tenant or dedicated policy mechanisms, weighing schema, repair, replication, and operational costs.

### 8.7. Cassandra CDC Is More Than `SELECT` on a Table

Cassandra CDC architectures can involve filesystem CDC logs, connectors, or streaming pipelines requiring operational permissions **different from CQL SELECT**. Depending on the implementation, readers may need dedicated filesystem/agent/broker permissions and network access. Never grant `SUPERUSER` to a CDC container to solve a path-permission issue. Design CDC permissions based on the specific event source, topology, and lifecycle.

## 9. Neo4j: Database Access, Graph Privileges, and Tenant Policy

Neo4j provides roles and privileges for databases and graphs; **fine-grained role-based access control** capabilities depend on edition, deployment, and version. Product built-in roles/privilege groups are not the default choice for every service. For graphs holding customer data, examine the exact **database, labels, relationship types, properties**, and **traversals** the workload genuinely needs.

### 9.1. Graph Entities and Two Access Paths

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[:ASSIGNED_TO]->(c:Courier)
RETURN o.orderId AS orderId,
       o.status AS status,
       c.courierId AS courierId;
~~~

A service that only reads Order/Courier relationships does not need to create or delete nodes. A command service running `MERGE`, `CREATE`, or `DELETE relationship` needs a **narrower** write scope than an account allowed to create users, alter database privileges, or wipe the entire graph.

### 9.2. Designing Roles Using the Privilege Vocabulary

| Logical Role | Target Permissions | Not Needed |
| --- | --- | --- |
| `order_graph_reader` | DB access, traverse/match/read properties for Order, Courier, and required relationships | Create/Delete/SET properties, user management |
| `order_graph_writer` | Necessary match/read + create/delete business relationship types; set permitted properties | DDL, user admin, graph-wide DELETE |
| `graph_schema_migrator` | Create/modify constraints/indexes per deployment | System-wide runtime permissions post-migration |
| `graph_security_admin` | Manage users/roles and DB privileges | Default connector for Java APIs |

If the edition does not support label/property-level privileges, do not claim a role can only modify `ASSIGNED_TO` in a shared graph. Evaluate **database isolation**, service boundary separation, a write gateway enforcing domain authorization, or upgrading the edition/managed tier per security requirements.

### 9.3. Illustrating a Read-Only Role with Supported RBAC

On a Neo4j edition/version supporting the corresponding graph privileges, an administrative workflow might look like:

~~~cypher
// Conceptual example; verify syntax for your Neo4j version/edition.
CREATE ROLE order_graph_reader IF NOT EXISTS;

GRANT ACCESS ON DATABASE commerce
TO order_graph_reader;

GRANT MATCH {*} ON GRAPH commerce NODES Order
TO order_graph_reader;

GRANT MATCH {*} ON GRAPH commerce NODES Courier
TO order_graph_reader;
~~~

Queries involving relationship traversals also require privileges on relationship types/properties depending on the version and actual query; **never assume the two commands above suffice for all queries**. Inspect `SHOW ROLE ... PRIVILEGES` and run tests with the **real service principal**. Privileges can interact with the `PUBLIC` role or other assigned roles; effective permissions are not determined solely by the `GRANT` statements in one standalone file.

### 9.4. Permission to Create Relationships Does Not Enforce Business Policy

A writer permitted by the DB to `CREATE` an `ASSIGNED_TO` relationship can still create:

~~~text
Order tenant=shop-a ---ASSIGNED_TO---> Courier tenant=shop-b
~~~

if tenant checks are not enforced on both endpoints. Furthermore, Neo4j can hold **multiple relationships of the same type** between two nodes; `MERGE` alone does not guarantee invariants such as "at most one Courier per Order." Scoped queries, version/CAS/locking protocols, and concurrency tests are required. **RBAC guards the operation type**, while the business service guards the **meaning of the operation**.

### 9.5. Neo4j Migration Identity

Creating uniqueness constraints/indexes, changing model labels/relationships, or backfilling the graph is a separate task:

~~~cypher
CREATE CONSTRAINT order_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

This DDL command requires appropriate schema privileges depending on edition/version. Never grant HTTP read/write accounts permission to create/drop constraints just because the deployment project runs DDL at startup. A migration job may briefly require graph write + schema privileges, but granting and revoking must belong to an **independent approval workflow**.

### 9.6. Neo4j User Roles Do Not Replace Graph Tenant Attributes

If an application uses one service credential to read the graph for thousands of HTTP users, the database sees only **one service principal**. Checking which organization a user belongs to, whether they are blocked, and which relationships they may view must be handled by the policy engine/app. Every user-facing query must be scoped by trusted tenant/actor; cache/projection lag can leave old memberships visible and requires a revocation policy.

## 10. Comparing the Four Authorization Models Accurately

| Feature | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Principal | User/database user | ACL user | CQL role with LOGIN | DB user/role |
| Common authorization unit | Role + action/resource | Commands, keys, channels | Resource permissions: keyspace/table/role | Database/graph/label/relationship/property per edition |
| Read | `find` or built-in `read` | `GET`, `MGET`... | `SELECT` | Graph `MATCH`/traversal/read |
| Write | `insert/update/remove` | `SET`, `DEL`, Lua commands... | `MODIFY` | Graph create/set/delete/write privileges |
| DDL | `createIndex`, `collMod`... | No SQL schema; separate admin commands | `CREATE/ALTER/DROP` | Constraints/indexes/schema privileges |
| Identity administration | User/role management privileges | `ACL` commands | Role management/`AUTHORIZE` | User/role and DB management |
| Tenant row filtering | Not automatic from collection roles | Key patterns do not understand tenants | Table permission does not filter rows | Label/graph privilege does not enforce all business tenants |
| Replay/counter protection | Needs idempotency/unique/CAS | Needs scripts/ledgers for `INCR` | LWT/identity, no blind counter retries | MERGE/constraints/CAS/transactions |
| Key verification point | MongoDB server vs. Atlas roles | Redis version/Cluster ACL | Authenticator/authorizer and role caches | Edition/version and effective graph privileges |

**Table conclusion:** "read account" or "write account" is a **conceptual design**; you cannot copy the same `GRANT` command across all four stores. Translate the **required set of commands and resources** into each database's policy engine, then prove it with negative tests and effective-role checks.

## 11. Java Clients: Role Separation Must Exist at the Connection Layer

Having multiple DAOs in a codebase does not mean permissions are separated if **every DAO shares a single `MongoClient`/Redis connection/Cassandra session/Neo4j Driver with admin privileges**. Look at processes, connection pools, and credentials:

~~~text
OrdersReadService (separate deployment)
  MongoClient -> svc_orders_read -> find orders

OrdersCommandService (separate deployment)
  MongoClient -> svc_orders_write -> find/insert/update orders

SchemaMigrationJob (short-lived)
  MongoClient -> svc_orders_migrate -> scoped DDL/backfill

DB/IAM Admin workflow
  privileged principal -> create/revoke roles; audited
~~~

**Process/deployment separation** is a stronger boundary than merely declaring two `MongoClient` instances inside the same JVM: if the same process holds both read and write secrets, Remote Code Execution in that process can access the **union** of their privileges. Using separate clients within the same JVM still aids code clarity and observability, but never claim it equals isolating workloads via service identities in independent deployments.

### 11.1. Creating a MongoDB Client from Managed Secrets

~~~java
import com.mongodb.MongoClientSettings;
import com.mongodb.MongoCredential;
import com.mongodb.ConnectionString;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

record DbCredentials(
    String username,
    String authenticationDatabase,
    char[] password
) {}

final class MongoClientFactory {
    MongoClient create(
            String endpointWithoutCredentials,
            DbCredentials credentials) {
        MongoCredential credential =
            MongoCredential.createCredential(
                credentials.username(),
                credentials.authenticationDatabase(),
                credentials.password()
            );
        MongoClientSettings settings =
            MongoClientSettings.builder()
                .applyConnectionString(
                    new ConnectionString(endpointWithoutCredentials))
                .credential(credential)
                .build();
        return MongoClients.create(settings);
    }
}
~~~

`endpointWithoutCredentials` is a connection string configured outside source code—for example containing only hostname/port/replica-set and TLS options, **with no password**. `credentials` are loaded from a secrets manager/workload identity at startup. In real environments, add server/TLS certificate verification, host allowlisting, timeouts, pool sizing, and rotation. This code is not a complete secret loader; never log `DbCredentials` objects, as doing so can inadvertently print passwords.

A `MongoClient` should be reused across the application lifecycle rather than created per HTTP request; during credential rotation/cutover, close the **old pool** safely once traffic uses the new client. A client may keep authenticated connections alive beyond the new secret's rollout if not closed and recreated properly.

### 11.2. Separating Read DAO and Write DAO in Java APIs

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

final class OrderReadDao {
    private final MongoCollection<Document> orders;

    OrderReadDao(MongoClient readClient) {
        this.orders = readClient.getDatabase("commerce")
            .getCollection("orders");
    }

    Document read(
            String authorizedTenantId, String orderId) {
        return orders.find(and(
            eq("tenantId", authorizedTenantId),
            eq("_id", orderId)
        )).first();
    }
}
~~~

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

final class OrderCommandDao {
    private final MongoCollection<Document> orders;

    OrderCommandDao(MongoClient writeClient) {
        this.orders = writeClient.getDatabase("commerce")
            .getCollection("orders");
    }

    boolean markReady(
            String authorizedTenantId, String orderId,
            long expectedVersion) {
        UpdateResult result = orders.updateOne(
            and(
                eq("tenantId", authorizedTenantId),
                eq("_id", orderId),
                eq("version", expectedVersion),
                eq("status", "NEW")
            ),
            combine(
                set("status", "READY"),
                inc("version", 1L)
            )
        );
        return result.getMatchedCount() == 1L;
    }
}
~~~

In this example:

- `OrderReadDao` is provisioned only with read credentials at startup.
- `OrderCommandDao` receives the write credentials of the **command service** and must not be deployed in read-only services.
- Both take `authorizedTenantId` from a trusted security context.
- The writer uses **expectedVersion + expectedStatus** to prevent lost updates, though when `matchedCount == 0` you must distinguish **NotFound / VersionConflict / InvalidTransition** by reading the appropriate source rather than assuming all zero matches are NotFound.
- Multi-document transactions or idempotency keys require additional design; single-document CAS does not create distributed transactions.

**Java note:** the two illustrative classes can live in separate modules/deployments. Even if shown side-by-side here for learning, a read production deployment **must not** inject `writeClient` just because a class is on the classpath.

### 11.3. Never Put Credentials in Logged Connection Strings

Incorrect:

~~~java
String uri = "mongodb://admin:secret@db.example:27017/";
logger.info("Connecting to {}", uri); // Credential leak.
~~~

Better: retrieve secrets outside the repository, avoid serializing `MongoCredential`, mask/sanitize connection diagnostics, and restrict runtime environment visibility. `mongodb+srv`, TLS, and the MongoDB authentication database must match deployment configuration; a user created in `commerce` has a different auth database than one created in `admin`.

### 11.4. Cassandra Java Driver: Do Not Share a Superuser `CqlSession`

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

CqlSession readSession = CqlSession.builder()
    .addContactPoint(new InetSocketAddress(dbHost, 9042))
    .withLocalDatacenter(localDc)
    .withAuthCredentials(readUsername, readPassword)
    .build();

// Reuse the session for the application lifecycle and close on shutdown.
// Authentication/authorization must be enabled on the cluster.
~~~

`withAuthCredentials` is a Java Driver 4.x example accepting Strings; never print secrets or pass them through arbitrary query parameters. Configure TLS and driver settings appropriately for the environment. A reader `CqlSession` must not be used for DDL; migration jobs create a separate session with a migration principal. Each session consumes resources/pools that must be monitored—do not spawn unbounded sessions trying to create "one identity per request."

### 11.5. Lettuce Redis: Each Principal Has Its Own Connection/Auth Scope

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;

RedisURI uri = RedisURI.Builder.redis(redisHost, 6379)
    .withAuthentication(readUsername, readPassword)
    .withSsl(true)
    .build();

RedisClient client = RedisClient.create(uri);
StatefulRedisConnection<String, String> connection =
    client.connect();

// Create only at app startup; close connection/client on shutdown.
~~~

This example targets a specific Redis endpoint/TLS topology; Cluster/Sentinel have different clients/configs. Lettuce versions support different password types; verify API overloads, authentication handshakes, and TLS server verification. Whichever Redis ACL user a connection authenticates as, **every command on that connection** is bound by that user's permissions; swapping Java DAOs does not switch the connection's role.

### 11.6. Neo4j Java Driver: Separate Pools by Credential

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

Driver readDriver = GraphDatabase.driver(
    neo4jUri,
    AuthTokens.basic(readUsername, readPassword)
);

// Services must not create one Driver as admin and share it
// across all Sessions during HTTP request handling.
~~~

`Driver` is typically a long-lived resource holding the connection pool; `Session` instances are opened/closed per unit of work. A `Session` is not a "role override" if the underlying Driver still holds broad read/write credentials. Manage driver lifecycle, encrypted Bolt/TLS, database selection, routing/bookmarks, and pool thresholds per environment.

### 11.7. Do Not Merge Permissions When Deploying a Service

A process reading MongoDB and writing Redis projections can legitimately hold **two different identities across the two stores**. However, **never** add a MongoDB write principal just to "fix a Redis cache miss," nor provide Neo4j admin credentials to a service that only needs to query the graph.

## 12. Managing Secrets, Certificates, and Network Boundaries

Separating accounts only helps if credentials can be provisioned, accessed, and revoked **independently**. Minimum principles:

- **Never hardcode** passwords, API keys, private keys, or tokens in Java, Git, Docker images, committed YAML configs, or logs.
- Use a **secrets manager**/workload identity with auditing and per-service-account access control. Where drivers support non-password authentication, evaluate mTLS, cloud IAM, or short-lived credentials per deployment.
- Enable **proper TLS** between service and database; verify server identity/certificate chain, and never disable hostname verification "to make connections work."
- Restrict **network reachability** to database endpoints (VPC rules, firewalls, mTLS/service mesh where appropriate). RBAC does not replace network isolation.
- Never pass database credentials through user-submitted HTTP requests; database credentials belong to the deployment, not individual client requests unless the architecture intentionally implements secure delegation.
- Separate secrets across production/staging/dev, and separate read/write/migrate/admin.
- Redact URIs, tokens, passwords, and sensitive data in exceptions, traces, support tickets, and crash dumps.

### 12.1. Rotation Must Not Drop Traffic

~~~text
T0: provision new secret / principal credentials
T1: deploy new app instances with new credentials
T2: verify health + read/write business probes and negative tests
T3: drain old connection pools and sessions
T4: revoke old credentials
T5: verify old credentials denied, watch auth-error metrics
~~~

Depending on the database/secrets manager, you can rotate a user's password or provision a parallel principal. **Never revoke old credentials before ensuring new clients are ready**, unless handling an emergency compromise. Conversely, old deployments still holding revoked connections/secrets must be drained or rotated per backend mechanics and runbooks; never assume changing a secret in Vault automatically closes existing connections.

### 12.2. Secret Rotation Is Not a Permission Review

Rotating a superuser account's password weekly still leaves an HTTP API holding superuser privileges. Perform **two independent activities**: scope permissions by role/resource and rotate credentials over their lifecycle. Every long-lived identity needs an owner and a permission review schedule, even if secrets rotate automatically.

### 12.3. Logs and Exceptions Must Not Leak Passwords

Incorrect:

~~~java
logger.error("Mongo URI={}, password={}, exception={}",
    rawMongoUri, credentials.password(), failure);
~~~

Instead, log service identity **without secrets**, logical database name, filtered command name, error code, and correlation ID; route raw stack traces/diagnostics only to restricted-access channels. In multi-tenant systems, never use user IDs or operation IDs as high-cardinality metric labels or leak sensitive values in 403 error responses to clients.

## 13. Separating Migration Accounts from Runtime Permissions

**Migrations** are one-off tasks per release that modify schemas, indexes, constraints, or data structures; **backfills** convert older records across versions. Both tasks may require higher privileges than HTTP APIs, yet there is no reason to leave those privileges **on application pods permanently**.

### 13.1. Practical Scenario: Adding the `sourceVersion` Field

The new application expects Order documents to have:

~~~json
{
  "_id": "O-101",
  "tenantId": "shop-a",
  "status": "READY",
  "version": 7,
  "sourceVersion": 2
}
~~~

Previously, Orders lacked `sourceVersion`. A safe plan can follow:

1. **Expand:** deploy readers that tolerate both old and new documents; create indexes/validators in a compatible order.
2. **Migrate/backfill:** read old documents in bounded cursors/batches and update the new field using appropriate version/schema conditions.
3. **Verify:** validate counts, checksums/invariants, cross-tenant samples, and performance—do not merely check that the job exited 0.
4. **Contract:** after every app version reads the new schema and data is verified, remove old fields/indexes (if needed) in a separate change.

Each phase has **different permissions**; creating indexes or validators must not be an ad-hoc operation executed by every app instance at startup.

### 13.2. Accounts by Phase

| Phase | Identity | Permissions to Consider | When Do Privileges Expire? |
| --- | --- | --- | --- |
| Old/new app versions | Runtime read/write | CRUD on specific collections/tables, no DDL | Across the deployment |
| Expand schema | `schema-migrator` | Scoped create index/table/constraint | Immediately when the change finishes |
| Backfill data | `data-backfill-runner` | Scoped source find + conditional target update | Once checkpoint/verification completes |
| Verify | `migration-verifier` | Required read/metadata/aggregate | Once sign-off finishes |
| Contract/destructive change | `schema-contract-operator` | Drop index/column under separate approval | After execution and verification |

You do not necessarily need five distinct users for a small migration; you can grant **phase-specific time-bounded roles/credentials** to a job, provided you prove elevated privileges **never leak to application runtime** and are audited. Migrations requiring `DROP` should have independent approval and a backup/rollback plan beforehand.

### 13.3. A Conditional MongoDB Backfill, Not a Blind Overwrite

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.exists;
import static com.mongodb.client.model.Updates.set;

void backfillOne(
        MongoCollection<Document> orders,
        String tenantId, String orderId) {

    UpdateResult changed = orders.updateOne(
        and(
            eq("tenantId", tenantId),
            eq("_id", orderId),
            exists("sourceVersion", false)
        ),
        set("sourceVersion", 2)
    );

    // matchedCount==0 can mean the record was already backfilled,
    // Order does not exist, or another writer modified it.
    // Reconcile per policy rather than treating all as errors.
}
~~~

Re-running with the same input **does not overwrite an already backfilled field** because of `exists(..., false)`. This is only an example for a default field; when backfilling from mutating data across multiple fields, you need source versions/CAS, lineage, stable cursors, retries, event ordering, and business invariant checks. Restricting `update sourceVersion` at the application level is not easily enforced via a generic MongoDB `update` privilege, so dedicated migration policies, validators, and monitoring are required.

### 13.4. Checkpoints Must Be Durable and Restart-Safe

If a backfill scans 10 million documents:

~~~text
cursor nextKey -> batch size 500
  -> conditional updates
  -> compare counts / validate
  -> checkpoint progress
  -> next batch
~~~

Never use large offset pagination or store `lastIndex` only in memory: documents can change or the job can restart. Use ordered keysets/resume positions with stable identities; if scan snapshots are not guaranteed, run a reconciliation pass. Persist progress only after target data satisfies the contract; if crashing before checkpointing, re-run the batch with idempotent writes.

### 13.5. Migration DDL and Overly Broad Privileges

A migration that only needs to create a compound index on `commerce.orders` does not need:

- `root` on the MongoDB cluster.
- `ACL SETUSER` on Redis.
- Cassandra `SUPERUSER`.
- Permission to create Neo4j users or drop all graphs.

Never use a "universal migrator" with admin connections to all four stores when each change affects a single store. By separating identities per-store/per-change, a bug in a Neo4j script holds no credentials to delete MongoDB data.

### 13.6. Revoking Privileges After Migration

After a successful job, **revoke** migration privileges in the secrets manager/database, cancel temporary tokens, close sessions/pools, and confirm empirically that DDL commands fail under the old principal. Merely disabling a CI job while leaving long-lived credentials intact **is not** privilege revocation.

### 13.7. Rollback Plans Must Identify Irreversible Operations

Adding an index can be rolled back by dropping the index (with potential query performance risk). Changing document formats or deleting old fields may lack a safe inverse if data was lost. Rehearse backup/restore, use checkpoints, preserve schema compatibility, use feature flags, and require approval for destructive phases. Never grant runtime admin privileges to apps for "automatic rollback" in all cases; rollback is its own scoped, reviewed workflow.

## 14. CDC, Outbox, and Data Transformation: Separating Source Reader from Target Writer

Data synchronization pipelines typically span **at least two permission boundaries**:

~~~text
Authoritative MongoDB
  |
  | read change stream / outbox only
  v
CDC / projector worker
  |        |       |
  |        |       +-- Redis write cache namespace only
  |        +---------- Cassandra MODIFY history table only
  +------------------- Neo4j CREATE/MERGE target graph scope only
~~~

A projector **does not need write permission on the source MongoDB Orders** just because it writes to Redis/Cassandra/Neo4j. If a target fails, the worker can retry/redeliver the event at the target using a stable operation ID—it must never synthesize a new business command at the source.

### 14.1. Projector Credential Matrix

| Source/Target | Identity | Allowed | Denied |
| --- | --- | --- | --- |
| MongoDB source | `orders-outbox-reader` | Read granted outbox/change stream | Update Order, create users/indexes |
| Redis projection | `orders-cache-projector` | `SET/DEL/EXPIRE` on Order cache namespace | `FLUSHALL`, sessions, other tenant keys |
| Cassandra history | `orders-history-writer` | `MODIFY` history table, read receipt if needed | ALTER/DROP keyspace, write source Order |
| Neo4j graph | `orders-graph-projector` | MERGE OrderView/relationships in target graph | User/DB admin, unrelated graphs |
| Work ledger | `projection-progress-writer` | Claim/checkpoint scoped workload | Mutate business decisions at source |

If each target is an independent source-of-truth for a different domain, do not call it a projection; establish separate workflows and trust boundaries. This table assumes MongoDB is the authoritative Order store and the remaining stores hold read models.

### 14.2. Data Transformations Can Become a Leak Vector

An ETL reading all Customer PII to build a search index or recommendation graph can **copy sensitive data into a store with weaker ACLs**. Never grant `find` on an entire collection when only ID/status is needed; apply data minimization, projection allowlists, retention, masking, and target-side authorization checks. **Having technical permission to read** does not mean **being authorized to use the data for any purpose**.

### 14.3. Backfill and CDC Running Concurrently

During live migrations, a backfill snapshot (version 10) can overwrite a newer CDC event (version 11) if the target writer lacks a version guard. Even when both identities can only write to the right target, **monotonic source versions/conditional applies** and reconciliation are still required; RBAC does not protect data from stale overwrites.

### 14.4. "Read-Only CDC" Accounts Can Be Highly Sensitive

Permission to read change streams/outboxes can expose **every change**, including prices, PII, and access permissions. Restrict stream scope, filters, and who can view outputs, logs, and retained data. A credential that cannot write still carries major **exfiltration** risk if allowed to read confidential data.

## 15. Application Startup, Health Checks, and Least Privilege

A common source of over-privileged accounts is framework/ORM auto-configuration:

~~~text
Application startup
  |
  +-- ensure/create collection/index
  +-- inspect schema or list databases
  +-- ping database
  +-- warm cache or write test key
  +-- start CDC/change stream
~~~

If the runtime account is read-only, steps like **createIndex or write health checks** may be denied. Never resolve this by granting `dbAdmin` to all applications. Instead:

1. Move DDL/schema initialization to a **migration job** executed before rollout.
2. Design **read-only readiness checks** targeting the proper resource, or narrow monitoring privileges if needed.
3. Move cache warm-ups/writes to a worker with scoped write credentials.
4. For health probes, avoid writing/deleting production data just to "ping."
5. Test application boot with the exact intended reader/writer roles; never run an integration suite as admin and assume every role is fine.

### 15.1. Never Fall Back to Higher Privileges

Incorrect:

~~~java
try {
    return readClient.getDatabase("commerce") /* ... */;
} catch (SecurityException forbidden) {
    return adminClient.getDatabase("commerce") /* ... */;
}
~~~

A permission denied error is not a signal to "try admin." It may indicate a deployment bug, out-of-policy access, or compromise. **Fail safely**, return an appropriate error code, emit structured logs, alert, and have an authorized operator fix configuration—never open a privileged path inside request handling.

### 15.2. Managing Client Pools When Splitting Accounts

Separating read/write identities can create **two connection pools** instead of one. Calculate `instances × pools × max connections` to avoid overloading the database. Never create a MongoClient/CqlSession/Neo4j Driver or Lettuce RedisClient **per HTTP request** just to get one session per request: service principals belong to the workload lifecycle, whereas the actor/tenant is passed per request and checked separately.

### 15.3. What If a Service Needs Both Permissions?

A workload may genuinely need to read from a source and write to a target, or read/write the same collection. Options:

- Keep **two separate credentials across stores** when two trust scopes differ.
- Grant a **minimal combined custom role** on the specific resource if an operation within the same DB needs both find and update.
- Split into separate query and command processes when strict blast-radius isolation is required.
- Never combine `read, write, DDL, user-admin` simply to avoid configuring multiple pools.

## 16. Testing Permissions: Include Both Allowed and Denied Cases

A policy file stating "Readers cannot write" is not enough. For proof, **authenticate as the restricted principal** and test both permitted and prohibited operations against a test environment. Running tests as database admin renders RBAC verification meaningless.

### 16.1. Minimum Test Matrix by Principal

| Principal | Allowed Operations | Operations That Must Be Denied |
| --- | --- | --- |
| MongoDB `svc_orders_read` | Find Orders in permitted collection | Insert/Update/Delete, createIndex, drop, createUser |
| MongoDB `svc_orders_write` | Find/Insert/Update Orders and receipts per role | Drop collection, user management, write out-of-scope collections |
| Redis `svc_orders_read` | GET/MGET keys `commerce:orders:*` | SET/DEL, GET sessions, ACL/CONFIG/FLUSHALL |
| Redis `svc_orders_cache_write` | SET/DEL inside Order cache namespace | FLUSHDB, out-of-namespace keys, ACL management |
| Cassandra `svc_orders_read` | SELECT granted Order table | MODIFY/DROP/ALTER, SELECT other sensitive tables |
| Cassandra `svc_history_write` | SELECT/MODIFY target history table | ALTER/DROP, CREATE ROLE, MODIFY other tables |
| Neo4j `order_graph_reader` | MATCH permitted nodes/edges/properties | CREATE/DELETE/SET PROPERTY, create user/constraint |
| Neo4j `order_graph_writer` | Graph mutations within granted role scope | Admin users/roles, DDL, other graphs |
| Migration principal | Scoped DDL/backfill during job window | Resources outside manifest, further DDL after revocation |

**Passing criterion for a negative test:** the connection to the real test database authenticated successfully, the test object/resource exists, and the command was rejected **due to lack of permission**. If the backend is down or the query has invalid syntax, throwing an exception **does not** prove authorization works.

### 16.2. JUnit 5: MongoDB Reader Cannot Write

~~~java
import com.mongodb.MongoException;
import com.mongodb.client.MongoClient;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MongoRoleIntegrationTest {
    private MongoClient readOnlyClient; // Provided by test harness.

    @Test
    void readerCanFindButCannotInsert() {
        var orders = readOnlyClient
            .getDatabase("commerce")
            .getCollection("orders");

        // Test environment has seeded Order and healthy connection.
        assertNotNull(orders.find(
            new Document("_id", "O-seeded")).first());

        MongoException denied = assertThrows(
            MongoException.class,
            () -> orders.insertOne(
                new Document("_id", "O-unauthorized-insert")
                    .append("tenantId", "shop-test"))
        );
        assertEquals(13, denied.getCode()); // Mongo Unauthorized.
    }
}
~~~

This test pattern requires an **isolated integration database** and matching roles; if `readOnlyClient` is not injected, the test cannot run. MongoDB error code `13` typically represents `Unauthorized`; verify error mappings against your pinned driver/server version. Tests must also cover the reader running `createIndex` and the writer being denied `drop`/`createUser`; testing `insertOne` alone does not cover the entire role.

### 16.3. Never Let Negative Tests Destroy Real Data If Policy Is Misconfigured

A dangerous anti-pattern is running:

~~~javascript
db.orders.drop();
// Expect "Unauthorized"; if the role is misconfigured,
// the production collection is actually dropped!
~~~

**Never run destructive negative tests against production.** Use dedicated test containers/databases, isolated fixture names, and no real data. If a test "expected to fail" is actually permitted, it will execute a real mutation—which is why tests need sandboxing, backups, cleanup, and environment guards.

### 16.4. Redis ACL: Testing Commands and Key Patterns

~~~text
AUTH svc_orders_read <test-secret>

GET commerce:orders:shop-test:O-101:summary
  -> OK / nil per fixture

SET commerce:orders:shop-test:O-101:summary anything
  -> NOPERM

GET commerce:sessions:shop-test:user-1
  -> NOPERM

ACL SETUSER another_user on
  -> NOPERM
~~~

`<test-secret>` is a placeholder for a **test secret**, not a string pasted directly into CLI history. In Redis tests, a `GET` returning `nil` because the key does not exist **without `NOPERM`** proves the command is permitted, not that the data is correct. Negative tests must assert Redis returns a **permission** error rather than a connection timeout or key miss.

If the Redis/client version needs `HELLO`/metadata commands, test the exact handshake under the configured auth profile. Never enable `+@all` to mask a missing initialization command.

### 16.5. Cassandra Authorization: Testing CQL on Permitted and Denied Tables

~~~sql
-- Under role svc_orders_read on test cluster:
SELECT * FROM commerce.orders_by_id
WHERE tenant_id = 'shop-test' AND order_id = 'O-101';

-- Must be denied when role only has SELECT:
INSERT INTO commerce.orders_by_id (
  tenant_id, order_id, status
) VALUES ('shop-test', 'O-denied', 'NEW');
~~~

The schema/table columns in the example must match the real CQL fixture; if the table lacks columns, a parser error does not prove the role was denied. Tests must verify the Cassandra authorization error from the driver, and also test that `DROP`/`ALTER` are denied and `SELECT` on other sensitive tables is denied.

### 16.6. Neo4j: Verifying Graph Privileges and Effective Roles

On a test database with a supporting edition, using the reader principal:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
RETURN o.orderId AS id;
~~~

Then attempt a mutation on a dedicated fixture:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
SET o.status = 'MUTATED_WITHOUT_PERMISSION';
~~~

Expect the reader to be denied the mutation due to **permission**, rather than merely returning 0 rows because the role cannot see the node. Neo4j also has graph filtering/visibility semantics that can make certain queries see different subsets of data; distinguish a **permission-denied error** from "no matching node observed." Separately test that readers cannot create users, drop databases, or create constraints. Inspect effective roles, inherited privileges, and edition/version behavior.

### 16.7. Two Different Test Suites: DB Roles vs. Tenant ACLs

A reader can pass "cannot write to MongoDB" yet still read another tenant's Order because it has `find` across the whole collection. Therefore:

| Test Suite | Question |
| --- | --- |
| **Database RBAC** | Is the principal restricted to allowed commands and resources? |
| **Application authorization** | Is actor A blocked from accessing actor/tenant B's Order? |
| **Concurrency/invariants** | Is the writer blocked on stale version/status or replayed operation ID? |
| **Data minimization** | Does CDC/projector leak PII into an unauthorized target? |

Never substitute one suite for another. A DB reader can be strictly read-only and still leak confidential records if the HTTP layer accepts arbitrary `tenantId` values.

## 17. Denied Permissions Are Technical and Security Signals to Classify

Errors that look similar on the surface require different responses:

| Situation | Possible Cause | Response |
| --- | --- | --- |
| `401` at HTTP API | User failed authentication | Handle AuthN at the edge |
| `403` at HTTP API | User lacks business permission | Block action; do not touch DB roles |
| MongoDB `Unauthorized` | Service principal lacks action/resource | Check manifest; never fall back to admin |
| Redis `NOPERM` | Command/key/channel disallowed by ACL | Fix scope/command per actual need and review |
| Cassandra Unauthorized | CQL role lacks permission or authorizer cache | Check table/resource/permission and cluster config |
| Neo4j security forbidden | Graph/DB privilege blocked | Check effective role/edition and query path |
| Network timeout | Did not reach DB/auth service or lost response | Do not automatically conclude 403/404 |
| TLS certificate error | Server identity could not be verified | Abort connection; never disable TLS verification as a quick fix |
| Credential expired/rotated | Client pool still holds old secret | Rotate/reconnect per runbook |
| Row not found | Query succeeded with empty result | May be NotFound/projection lag, **not a permission denial by default** |

### 17.1. Do Not Map Every Database Exception to 404

Incorrect:

~~~java
try {
    return orderReader.read(tenantId, orderId);
} catch (Exception ignored) {
    return null; // Can mask Unauthorized/timeout as NotFound.
}
~~~

Instead, classify domain and infrastructure errors:

~~~java
sealed interface ReadOutcome
    permits ReadOutcome.Found,
            ReadOutcome.NotFound,
            ReadOutcome.Unavailable {

    record Found(String orderId, String status)
        implements ReadOutcome {}
    record NotFound() implements ReadOutcome {}
    record Unavailable(String incidentCode)
        implements ReadOutcome {}
}
~~~

In the application, **database permission denied** is usually a severe deployment/credential/configuration failure, classified via internal exceptions and alerted; return a safe infrastructure error response to the client (without leaking role details). Never treat every DB `Unauthorized` as "the HTTP user is forbidden," because the backend cannot directly attribute it to a single end user when multiple HTTP users share a service principal.

### 17.2. Do Not Blindly Retry Permission Configuration Errors Indefinitely

If a token/secret/role permanently lacks permission, retrying the same command hundreds of times only adds load and masks the fault. Stop, alert, and inspect provisioning/rotation. For expired tokens with a valid refresh mechanism, attempt bounded refreshes—**never switch to an admin principal**.

### 17.3. Deny by Default When the Authorization Source Is Unavailable

If the application cannot verify user identity/tenant or policy for a sensitive operation, do not serve private data from Redis cache or Neo4j projections "because the backend didn't respond in time." Design fail-closed behavior or an approved authorization fallback per explicit policy; caching permission decisions requires dedicated TTL/revocation contracts, never default-allow.

## 18. Checking for Permission Drift After Deployment

Roles can expand during incident mitigation, driver changes, database upgrades, or copying staging setups. Periodically compare the **desired privilege manifest** against **effective privileges**:

~~~text
Desired policy (reviewed)
           |
           v
 Provision + role assignment
           |
           v
   Inspect effective rights
           |
           +-- unexpected GRANT? -> alert/revoke via approval
           +-- expected DENY gone? -> test fails
           +-- missing necessary right? -> fix narrow policy
           |
           v
      Audit and attest
~~~

### 18.1. Changes Must Have Provenance

Record who created the user, who granted the role, which ticket authorized it, which resource was opened, timestamp, reason, and expiration. A change granting temporary DDL privileges must carry an **expiry** and revocation proof, not merely a ticket note saying "will revoke after deploy."

### 18.2. Do Not Inspect Only Single Role Definitions

Effective permissions can stem from **multiple roles**, inheritance, built-in roles, public/default access, out-of-database policies, and network/IAM control planes. A reader role declared correctly still leaves **over-broad total permissions** if the principal is also assigned an admin role.

Audits must examine the full picture:

~~~text
principal=svc_orders_read
assignedRoles:
   - orders_reader           // expected
   - dbAdmin                 // unexpected, investigate

result: FAIL least-privilege review
~~~

For Redis, inspect ACL users and actual command/category/key patterns; for Cassandra, role inheritance and resource grants; for Neo4j, effective database/graph roles and privilege precedence per edition.

### 18.3. Do Not Turn Policy Scans into Secret Stores

Manifest/audit reports should record **identifiers and permission sets**, never raw passwords, tokens, connection strings with credentials, or raw event payloads. Permission diff outputs may still list sensitive database names, tenants, or services; protect artifact access and retention.

### 18.4. Testing Across Server and Driver Versions

When upgrading MongoDB/Redis/Cassandra/Neo4j or changing Java drivers:

1. Pin versions in staging.
2. Run positive and negative permission integration tests.
3. Check whether new startup/handshake commands are required.
4. Check whether role/category semantics changed.
5. Deploy a canary with restricted principals and watch for 401/403/NOPERM/Unauthorized.
6. Grant only permissions proven strictly necessary.

Never use "upgrade first, and if anything breaks temporarily grant admin" as a migration plan.

## 19. Auditing and Observability for NoSQL Access

Auditing is most valuable when accounts are separated: it answers **which principal ran which command, when, on which resource, and whether it was allowed or denied**. Suggested fields:

~~~json
{
  "timestamp": "2026-11-29T10:15:00Z",
  "service": "orders-command",
  "environment": "production",
  "dbEngine": "mongodb",
  "dbPrincipal": "svc_orders_write",
  "operation": "update",
  "resource": "commerce.orders",
  "authDecision": "ALLOW",
  "result": "VERSION_CONFLICT",
  "traceId": "trace-redacted",
  "changeTicket": null
}
~~~

`authDecision=ALLOW` means the database permitted the command; `result=VERSION_CONFLICT` means business logic rejected the update precondition. These do not conflict: **having permission to execute a command** differs from **whether the command satisfies invariants**. Logs need not include raw Order payloads, passwords, connection URIs, or access tokens.

### 19.1. Separating Audit Events and Metrics

| Observation | Example | Response |
| --- | --- | --- |
| Role/user changes | Principal assigned an admin role | Change approval; alert if outside maintenance window |
| Unusual permission denied | Reader attempts `DROP` or `FLUSHALL` | Investigate bug/compromise; never auto-elevate |
| Spike in auth failures | Expired credential or brute force | Rotation/runbook, rate limiting, and alert |
| Out-of-hours secret reads | Migration secret read with no active job | Security alert |
| Wrong namespace query | Redis writer accesses `sessions:*` | Block/investigate tenant or key builder |
| DDL outside migration window | CreateIndex/ALTER/DROP | Block via policy/alert if triggered |
| Off-path network access | Read pod connects to DB admin endpoint | Network policy/identity review |
| Excessive cross-tenant denied calls | HTTP actor probes multiple tenants | Audit business authorization/enumeration |

### 19.2. Recommended Telemetry

~~~text
db_auth_failed_total{engine,service,reasonClass}
db_permission_denied_total{engine,service,operationClass}
db_role_change_total{engine,changeType,environment}
db_secret_rotation_failure_total{service,engine}
db_admin_session_started_total{environment}
db_migration_credential_active_seconds{jobType}
db_unexpected_resource_access_total{service,engine}
db_connection_pool_in_use{service,engine,credentialClass}
~~~

These are **illustrative application/collector metric names**, not provided out-of-the-box by every database exporter. Never place raw `orderId`, `userId`, tokens, connection URIs, or millions of principal IDs into metric labels; for detailed audits, use access-controlled logs/tracing with proper retention.

### 19.3. Do Not Log All Queries Containing PII Just for Debugging Convenience

MongoDB filters, Cassandra CQL bound values, Neo4j Cypher parameters, and Redis key names can contain sensitive information. Log query shapes and normalized operation names; apply redaction/allowlisting when recording parameter values. Profilers or slow-query logging must undergo access and retention review—never leak secrets in support channels.

### 19.4. Audits Do Not Replace Transaction Receipts

An audit log stating "worker called update" **does not prove the DB committed**. Critical business operations require decision/operation ledgers, transaction outcomes, and reconciliation for unknown commits. Audits support traceability and investigation; never rely on them as the source determining whether an Order is `PAID` if logs can be lost or delayed.

## 20. When Credentials Leak: Revoke the Specific Principal Without Halting the Whole System

Scenario: the secret for `orders-api-reader` leaks in a log. With proper separation, the attacker is confined to **read permissions on a specific set of collections/tables/keys/graphs**, rather than automatically gaining permission to delete data or grant superuser access. However, **unauthorized reads can still cause severe exfiltration**; separating permissions reduces blast radius, not turn a secret leak into a minor event.

### 20.1. Prioritized Response Workflow

~~~text
Credential exposure detected
          |
          v
  Validate incident scope
  (service principal, resources, time)
          |
          v
  Contain: block/revoke compromised identity
  and unauthorized network paths
          |
          v
  Provision replacement restricted identity
          |
          v
  Rotate applications / close old pools
          |
          v
  Verify old credential denied,
  new credential ALLOW/DENY tests pass
          |
          v
  Investigate reads/writes and data exposure
          |
          v
  Recover, document, prevent recurrence
~~~

In real incidents, **containment and availability** may require executing steps in parallel. Never delay revoking a secret actively abused by an attacker just to keep a service online. Prepare canary/failover credential procedures beforehand to minimize downtime.

### 20.2. Assessing Effective Permissions at the Time of Exposure

Review:

- Which roles were directly assigned to the principal?
- Did those roles carry inheritance or public/default privileges?
- Could the credential be used from external networks, or was it restricted by IP/VPC/mTLS?
- Were there recent denied commands like `DROP`, `ACL`, `CREATE USER`?
- Were there unusual bulk reads, exports, or queries involving PII/other tenants?
- Must existing connections/long-lived sessions be forcibly closed?
- Are there backups, connectors, or copies of the secret in CI, cron jobs, or support tickets?

Simply changing the password in the secrets manager is insufficient if the database user has not rotated credentials, old connections remain open, or the secret persists in logs/images.

### 20.3. Example: Leaked Migration Privileges Are Riskier Than a Reader

A migration account holds `ALTER` on tables/Cypher constraints or `createIndex/collMod` for a brief window. If leaked, risks include **destructive schema changes, altered indexes/validators, unauthorized business writes, or backfill exfiltration**. Therefore, enforce time-boxed credentials, approvals, auditing, isolated runners, network policies, job-only secret injection, and post-job revocation.

### 20.4. Break-Glass Is an Exception Path, Not a Fallback

Emergency access may require `root`/`SUPERUSER` or equivalent privileges, but must:

1. Require strong authentication and appropriate approval/just-in-time access.
2. Reference a ticket/incident ID and clear session expiration.
3. Log complete audits, monitor actions, and protect artifacts.
4. Never store break-glass credentials in HTTP service code or pod environments.
5. Be revoked after mitigation and have executed commands reviewed.

Never program "if reader is denied, use break-glass admin" inside a Java request handler. That creates a control bypass.

## 21. Scenarios Requiring Additional Design

### 21.1. Application Sharing One Account Across Multiple Tenants

If the Order API serves tenants A and B, it may use a MongoDB principal with `find` on a shared collection. DB roles **do not isolate tenants automatically**, so application policy must scope queries and verify ownership. If tenant-level isolation is a strict threat-model requirement, evaluate:

- Database/keyspace/schema per tenant or dedicated deployments.
- Per-tenant credentials if scale and operations allow.
- Are the store's role/resource boundaries narrow enough?
- Is routing/connection pool selection per tenant secure?
- Do cross-tenant negative tests and backup/restore/migrations stay properly scoped?

Never configure a Redis ACL key pattern like `commerce:*` and assume business tenants are isolated. Never let clients supply database/graph/collection names and have the driver open connections to those names bypassing authorization.

### 21.2. Query Service That Needs to Read and Sync Cache

A GET endpoint may populate the cache after reading MongoDB. If the process holds MongoDB read credentials alongside Redis cache write credentials, explicitly justify **why Redis SET is needed**, the key scope, and TTL. Never grant MongoDB update permissions to the API just because it writes to Redis cache. Classify cache errors appropriately; never turn a cache error into "MongoDB Order NotFound."

### 21.3. Workers Performing Retention-Based Data Deletion

Legal/retention deletion tasks may need `remove` in MongoDB, `DEL` in Redis, row deletes/tombstones in Cassandra, and relationship/node deletes in Neo4j. This is a dedicated **privacy/lifecycle deletion workflow** requiring approvals, auditing, and per-store scoping:

~~~text
Approved deletion request
    -> check legal hold / retention
    -> authoritative deletion decision
    -> per-store deletion commands
    -> progress receipts and reconciliation
    -> verify no unauthorized resurrection after restore
~~~

Never grant bulk delete permissions to HTTP readers or general projectors for cleanup convenience. Account for cache copies, backups, and audit retention per policy; Cassandra tombstones/compaction, Redis TTLs, MongoDB backups, and Neo4j relationships have different semantics.

### 21.4. Admin Tools and Database GUIs on Laptops

An operator investigating production via GUI/cqlsh/mongosh should use an appropriately authorized **human identity**, with MFA/SSO/approval where supported; never copy production service secrets onto a laptop. Afterward, logs must show **who** read the data. Developers needing only metadata or query explanations should get restricted read/monitor access, never default admin delete permissions.

### 21.5. Backup/Restore Is a Highly Sensitive Privilege

Reading backups can expose **all data that reader apps normally cannot see**; restoring can overwrite collections/clusters and break business invariants. Backup operators require dedicated principals/credentials, storage bucket/IAM policies, and KMS controls, with auditing and encryption. Never treat backups as "harmless read-only" operations.

### 21.6. Data Migrations Can Bypass Tenant Boundaries Even Without Admin

A backfill runner permitted to read all documents in a collection can accidentally copy tenant A's data into tenant B's graph due to a mapping bug. Proper DDL permissions do not guarantee correct business migrations. Enforce tenant-aware data validation, sampling, source/target counts, version guards, checkpoints, and **cross-tenant post-conditions**.

### 21.7. IAM/VPC Does Not Replace Database Permissions

Cloud IAM allowing a workload to open TCP to the DB does not restrict `DELETE`/`DROP` inside the DB if the server principal still holds those rights. Conversely, a database permitting only `find` while exposed on a public network with guessable secrets remains an exfiltration risk. Apply **defense in depth**: network, TLS, service identity, database roles, application authorization, and auditing.

## 22. Deployment Matrix for a Multi-Store NoSQL System

Suppose a Java Order platform consists of these components:

| Component | Input/Output | Required DB Principal | Not Needed |
| --- | --- | --- | --- |
| `orders-query-api` | HTTP GET, MongoDB OrderView | MongoDB read; Redis cache read if used | MongoDB write, Redis admin, migration |
| `orders-command-api` | HTTP POST/PATCH, MongoDB Order mutation | MongoDB scoped find/insert/update + receipt | MongoDB userAdmin, drop, Neo4j admin |
| `event-dispatcher` | MongoDB outbox → event bus | MongoDB outbox read/change stream | MongoDB Order update or schema DDL |
| `orders-redis-projector` | Event bus → Redis cache | Redis SET/DEL/EXPIRE on Order namespace | Redis FLUSHALL/ACL/CONFIG |
| `orders-cassandra-projector` | Event bus → history table | Cassandra scoped MODIFY/SELECT on history | Cassandra ALTER/DROP/CREATE ROLE |
| `orders-neo4j-projector` | Event bus → graph Order relation | Neo4j graph privileges on exact labels/types | Neo4j user admin and DB drop |
| `schema-migration-job` | Release schema/index change | Per-store scoped DDL, time-limited | Shared human admin secrets; HTTP runtime |
| `backfill-runner` | Old data → new versioned representation | Read source + conditional write target | DDL/drop/user admin outside job |
| `backup-operator` | Backup/restore per runbook | Backup/restore + storage/KMS permissions | Embedded secrets in applications |
| `security-operator` | Provision/revoke identities | Audited identity/role management | Business HTTP request path |

### 22.1. Granting Permissions from Per-Workload Manifests

Each deployment manifest should define:

~~~yaml
workload: orders-redis-projector
environment: production
principal: svc_orders_cache_write
databaseEngine: redis
purpose: "Apply Order projection events to cache"
allow:
  commands: [GET, SET, DEL, EXPIRE, PTTL, PING]
  keyPatterns:
    - "commerce:orders:*"
denyIntent:
  commands: [FLUSHALL, FLUSHDB, CONFIG, ACL, SHUTDOWN]
  keyPatterns:
    - "commerce:sessions:*"
    - "commerce:inventory:*"
requires:
  tls: true
  secretsFrom: workloadSecretManager
  sourceEventDeduplication: true
  observedAuthErrorsAlert: true
~~~

This is a **policy template for security review**, not actual ACL syntax or a tool-ingested file format in this lesson. Omitting a command from the allowlist does not replace checking the **effective ACL**; tests must prove dangerous commands are actually denied.

### 22.2. When to Use Separate Deployments Instead of Only Separate DAOs

- **Sensitive data boundary:** a process that only reads public data should not hold secrets for writing private data.
- **Lifecycle boundary:** a migration job living for minutes should not run permanently like an API.
- **Incident boundary:** a CDC worker exposed to potentially malicious stream inputs should not share a process with admin credentials.
- **Responsibility boundary:** query teams, command teams, DBAs, and security teams have different owners and approvals.
- **Load boundary:** separating pools and credentials aids traffic attribution/limiting, though total connections must stay within DB capacity.

Do not split processes just because "microservices are always better"; weigh complexity, availability, network hops, and operational overhead. What remains mandatory is that **runtime never holds unnecessary privileges**.

### 22.3. Cross-Store Consistency Still Needs Its Own Mechanisms

MongoDB Orders committed while Redis/Cassandra/Neo4j lag behind is a projection-lag problem, **not a problem solved by granting more permissions**. Granting MongoDB write to every projector so it can "fix the source Order" increases double-write risk. Design outboxes, event IDs, idempotent consumers, version checks, and reconciliation under each domain's owner.

## 23. Practice Exercises

### 23.1. Prompt

Build a Java system with four endpoints and two background jobs:

~~~text
GET   /orders/{orderId}
PATCH /orders/{orderId}/status
GET   /orders/{orderId}/history
GET   /orders/{orderId}/courier

JOB-1: event projector MongoDB outbox -> Redis/Cassandra/Neo4j
JOB-2: release migration add sourceVersion/index
~~~

Data model:

- MongoDB `commerce.orders`: Order source-of-truth, `tenantId`, `orderId`, `status`, `version`.
- MongoDB `commerce.operation_receipts` and `outbox`: idempotency/sync.
- Redis `commerce:orders:<tenant>:<order>:summary`: cache.
- Cassandra `commerce.order_events_by_order`: history by partition key.
- Neo4j `(:Order)-[:ASSIGNED_TO]->(:Courier)`: graph projection.

Learners must design principals, roles, credentials, and processing flows **without sharing an admin account**.

### 23.2. Exercise 1 — Build the Permission Table

List every backend call across the 4 endpoints and 2 jobs, mapping:

~~~text
HTTP route/job
   -> authenticated actor / service principal
   -> DAO/query/command
   -> database/collection/table/key/graph resource
   -> allowed actions
   -> denied actions
~~~

Ensure `GET /orders/{id}` holds no MongoDB write credentials, and the migration uses no runtime app secrets. If an HTTP service both reads and writes MongoDB, explain why it should or cannot be split into separate query/command deployments.

### 23.3. Exercise 2 — MongoDB Roles

1. Create `orders_reader` with only `find` on `commerce.orders`.
2. Create `orders_command_writer` with `find/insert/update` scoped to the collection and receipts.
3. Create a migration role with `createIndex` on the Order collection, adding update permission only if backfilling needs it.
4. Create separate principals and consume credentials from a secrets store in integration tests.
5. Run tests: reader succeeds on reads, reader write is rejected with `Unauthorized`, writer cannot drop collections, migrator only runs scoped DDL.
6. Revoke migration permissions and verify subsequent `createIndex` fails; never run destructive tests on production.

### 23.4. Exercise 3 — Redis ACLs

1. Define separate key namespaces for Order, Session, and Inventory.
2. Grant the reader user only `GET/MGET/PTTL` on `commerce:orders:*`.
3. Grant the writer `SET/DEL/EXPIRE` on the exact namespace.
4. Test reader calling SET → NOPERM, writer calling GET on sessions → NOPERM.
5. Check client handshake/health commands without needlessly granting `+@all`.
6. Simulate a cache miss/Redis outage and prove there is no admin fallback; Order authority remains in MongoDB.

### 23.5. Exercise 4 — Cassandra Roles

1. Enable the proper authenticator/authorizer on a test cluster.
2. Grant `SELECT` on `orders_by_id` to the reader, `SELECT/MODIFY` on `order_events_by_order` to the projector.
3. Prove the writer cannot `ALTER/DROP`, and the reader cannot `MODIFY`.
4. Attempt a cross-tenant query using a reader with table-level SELECT, and explain why trusted tenant scope is still needed in Java.
5. Create an LWT `IF NOT EXISTS` with `operationId`, distinguishing business idempotency from database roles.

### 23.6. Exercise 5 — Neo4j Privileges

1. Verify whether your Neo4j edition/version supports the required graph privileges.
2. Create a reader role scoped to `Order/Courier`, and a writer role for creating/updating model relationships.
3. Run negative tests: reader cannot SET properties, cannot CREATE/DELETE edges, and cannot create constraints or users.
4. Enforce source identity and tenant checks on **both endpoints** of a relationship.
5. Race two Courier reassignments and check version/graph invariants; RBAC does not handle concurrency on its own.

### 23.7. Exercise 6 — Migration and Revocation

Plan:

~~~text
expand schema
  -> run backfill (checkpoint every N items)
  -> reconcile old/new versions
  -> verify counts and tenant scope
  -> deploy version that relies on new data
  -> contract old schema
  -> revoke migration credentials
~~~

Kill the job mid-batch, restart, and verify no duplicate writes or backward overwrites occur. Verify DDL privileges are denied **after revocation**. Write a rollback/backup runbook, limit destructive permissions, and assess impact on still-running old app versions.

### 23.8. Exercise 7 — Credential Exposure Incident

Simulate a reader credential leaking in a test log:

1. Identify which resources and actions could be abused.
2. Revoke/rotate the affected identity without blindly resetting all principals.
3. Close old connection pools and verify old credentials no longer authenticate.
4. Audit read activity, network sources, and timestamps.
5. Prove runtime services hold no migration/admin secrets.
6. Write a report on the bounded blast radius and remaining exfiltration risks.

### 23.9. Evaluation Criteria

| Criterion | Passed When |
| --- | --- |
| Separation of duties | Read/write/admin/migration each have appropriate distinct owners/principals |
| Least privilege | Roles bind exact actions and resources, never full-cluster defaults |
| Database-specific semantics | Redis ACLs, Cassandra `MODIFY`, and Neo4j graph privileges are not treated identically |
| Java clients | Per-process credentials, proper pool lifecycles, no secret logging |
| Business authorization | Tenant/ownership/state transitions remain enforced outside DB RBAC |
| Migration control | DDL/backfill governed by approvals, time windows, checkpoints, and revocation |
| CDC/projector | Source read-only, target write-scoped, no unauthorized source mutation |
| Negative tests | Denied **because of permissions**, not timeouts or schema errors |
| Incident response | Rotate/revoke runbooks exist, old credentials verified denied |
| Auditing | Tracks role changes and DB authorization errors without leaking PII/secrets |
| Recovery | Backups/reconciliation exist; no admin fallback to mask errors |

## 24. Misconceptions to Avoid

### 24.1. "We have `@PreAuthorize`, so database roles don't matter"

A code bug, library vulnerability, or RCE can bypass annotations and invoke the driver directly with service credentials. If those credentials are broad, the impact is severe. **Both application authorization and DB least privilege are needed.**

### 24.2. "Read-only means zero risk"

A reader can scan all PII, misstored API keys, or confidential business data. Enforce resource scoping, data minimization, network restrictions, auditing, rate limiting, and retention. Read-only **only removes write capabilities**, not exfiltration risk.

### 24.3. "Writers should never read any data"

Many writers must inspect versions, receipts, or current state. Narrow `find` permissions are legitimate; do not force a writer to be strictly write-only and break concurrency control. The mistake is **granting DB-wide reads when only one collection is needed**.

### 24.4. "Migrations use admin, and once finished everything is safe"

If credentials remain in CI variables, Kubernetes Secrets, or logs, elevated privileges persist. Revoke/time-box them, test that old credentials fail, close pools, and retain audits. A finished job **does not mean credentials were revoked**.

### 24.5. "Redis ACL key patterns are enough to isolate tenants"

Key patterns restrict which keys a client can access by prefix, yet if multiple tenants share a pattern or Java takes tenants from arbitrary headers, cross-tenant leaks still happen. Combine key naming, principal scoping, trusted tenants, and business policy.

### 24.6. "Cassandra `GRANT MODIFY` means INSERT-only"

`MODIFY` can cover multiple DML writes on a resource. If immutable events are required, enforce them with table design, conditional writes, and domain controls; never claim a Cassandra table role blocks all UPDATE/DELETE operations.

### 24.7. "Neo4j `MERGE` and a writer role prevent duplicate relationships"

Roles only confirm permission to mutate; `MERGE` on one pattern does not guarantee graph-wide cardinality when targets change or writers run concurrently. Use appropriate constraints, locking/CAS/versioning, and integrity tests.

### 24.8. "Just grant admin when framework startup fails"

If an ORM auto-creates schemas/indexes or a health check tries to write, move schema steps to deployment/migrations or fix the health check. Granting admin to runtime merely hides broken separation of duties.

### 24.9. "Creating two clients in the same JVM achieves isolation"

Two clients/credentials improve code clarity, but a compromised JVM can access both secrets. For strong security boundaries, isolate processes/deployments, secret access scopes, networks, and operations.

### 24.10. "`GRANT` is all you need for security"

Roles do not provide TLS, secret protection, auditing, backup encryption, threat detection, domain authorization, idempotency, or tenant ownership. Access security is multi-layered—**each layer prevents a different class of failure**.

## 25. Code Review and Production Readiness Checklist

- [ ] No superuser/admin accounts are passed into HTTP API runtime.
- [ ] Separate identities exist for reader, writer, migration, operator, and projector matching real workloads.
- [ ] Roles are scoped by collection/key pattern/table/graph/commands, never habitual "all permissions."
- [ ] Every principal has an owner, environment, lifecycle, audit trail, and secret rotation policy.
- [ ] No credentials are stored in Git, images, logs, shared connection URIs, or tickets.
- [ ] TLS/network policies are configured and server identities verified.
- [ ] All user-facing queries enforce trusted tenant/actor authorization; DB roles are never treated as row-level ACLs.
- [ ] Business mutations enforce versioning/CAS/idempotency and clear source-of-truth boundaries.
- [ ] Negative tests prove readers cannot write, writers cannot run DDL/user-admin, and migrations lose privileges after completion.
- [ ] Tests run under restricted roles against real test DBs, not solely mocks or admin accounts.
- [ ] No fallback to admin occurs if the database returns Unauthorized/NOPERM.
- [ ] Migrations/DDL/backfills have approvals, rollback plans, checkpoints, verification, and time-limited identities.
- [ ] CDC/projectors read sources and write targets using distinct credentials, without source mutation rights unless needed.
- [ ] Audits record identity/operation/resource without exposing passwords, secrets, or raw PII.
- [ ] Alerts exist for unusual role changes, failed auth, permission denied spikes, and old-credential usage.
- [ ] Rotation/revocation is tested including active sessions/pools and legacy clients.
- [ ] Backup/restore, human admins, and break-glass follow separate policies without using service credentials.
- [ ] After driver/server upgrades, permission regression tests are re-run.

## 26. Summary and References

A Java system using MongoDB, Redis, Cassandra, and Neo4j must never use **one all-powerful credential for every task**. Permissions must be designed by **workload identity, resource scope, and action**, then verified through **both permitted and denied operations**.

Key principles:

1. **Readers** hold read permissions only on needed data; `find/SELECT/GET/MATCH` does not automatically enforce tenant authorization.
2. **Writers** hold read/write permissions for exact resources and business commands, without administrative privileges. Domain state, versioning, idempotency, and transactions must still be verified separately.
3. **Admin/security operators** manage identities and systems via audited workflows; never supply those credentials to HTTP runtime.
4. **Migrations/backfills** hold higher privileges that are **time-bounded and approved**, isolated from application deployment. Follow expand–migrate–verify–contract and revoke privileges afterward.
5. **CDC/projectors** hold read permissions at the source and write permissions at targets; each store maintains its own consistency/idempotency and failure semantics.
6. **Java connection pools** must be built with the workload's exact credentials, never log secrets, and close/rotate cleanly across lifecycles.
7. **Negative tests, audits, and incident runbooks** are proof that permissions are enforced, not merely architectural claims.

### Official Technical References (Verify Against Product Versions)

- [MongoDB — Role-Based Access Control](https://www.mongodb.com/docs/manual/core/authorization/): users, roles, resources, and privilege actions.
- [MongoDB — Built-In Roles](https://www.mongodb.com/docs/manual/reference/built-in-roles/): `read`, `readWrite`, `dbAdmin`, `userAdmin`, and operational roles.
- [MongoDB — db.createRole](https://www.mongodb.com/docs/manual/reference/method/db.createRole/): custom roles and scoping.
- [MongoDB — Change Streams](https://www.mongodb.com/docs/manual/changeStreams/): access permissions, source events, and cursor lifecycles.
- [Redis — Access Control Lists](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/): users, commands, and key/channel patterns.
- [Redis — Security](https://redis.io/docs/latest/operate/oss_and_stack/management/security/): authentication, network exposure, TLS, and threat model.
- [Apache Cassandra — Security](https://cassandra.apache.org/doc/latest/cassandra/operating/security.html): authentication, authorization, and cluster protection.
- [Apache Cassandra — CQL Roles and Permissions](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/security.html): `CREATE ROLE`, `GRANT`, and permission resources.
- [Neo4j — Operations Manual / Access Control](https://neo4j.com/docs/operations-manual/current/authentication-authorization/access-control/): RBAC, database, and graph privileges.
- [Neo4j — Cypher Manual / Administration](https://neo4j.com/docs/cypher-manual/current/administration/): administrative commands and scopes.
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/): authentication, authorization, and method-level security for Java.
- [OWASP — Principle of Least Privilege](https://owasp.org/www-community/controls/Least_Privilege_Principle): rationale and privilege-reduction practices.

**Final takeaway:** *Read/write permissions serve the application; administrative and data-migration permissions serve controlled tasks. When each principal can only perform its exact job, a Java bug, leaked credential, or faulty migration can no longer arbitrarily destroy all NoSQL data.*

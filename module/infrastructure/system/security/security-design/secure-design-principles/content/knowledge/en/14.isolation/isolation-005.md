# Database Schema Isolation

## 1. What Is Database Schema Isolation and What Does It Protect?

**Database schema isolation** is the practice of organizing data objects into **schemas with explicit access-control boundaries**. In a multi-tenant system, each tenant may own a separate schema, such as `tenant_a.orders`, `tenant_a.customers`, `tenant_b.orders`, and `tenant_b.customers`. The intended design is that the account handling tenant A cannot read, write, alter structure, or export tenant B's data simply because both coexist in the same database.

In many relational database management systems, a **schema is a namespace** holding tables, views, functions, sequences, and other objects; it is **not by default a security wall**, nor is it equivalent to a dedicated database or server. Isolation is meaningful only when effective privileges, schema selection, access paths, service identities, data copies, and administrative tools all uphold the desired invariants.

For example, an order-management SaaS wants tenant A to access only A's orders. If the app places A's and B's tables in two schemas yet uses **the same DB account with SELECT privileges on both**, a SQL injection bug or wrong schema routing can still expose B's data. Conversely, if A's runtime identity lacks `USAGE` on schema B and privileges on B's objects, the database provides an additional barrier bounding the impact of application bugs.

This lesson belongs to the **Isolation** chapter of module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. It applies **least privilege, secure defaults, defense in depth, fail securely**, while practicing **trust boundary analysis, attack surface reduction, and pre-deployment architectural evaluation**.

After studying, you can:

1. Distinguish **schema-per-tenant**, shared-schema, database-per-tenant, and isolation layers across privileges, infrastructure, and encryption keys.
2. Build a threat model covering cross-schema read paths, including applications, connection pools, jobs, views, functions, migrations, backups, and administration.
3. Design **DB roles, schema privileges, object grants, default privileges**, and task-scoped least-privilege principles.
4. Identify limitations of `search_path`, dynamic SQL, schema-owner privileges, `SECURITY DEFINER`, and administrative accounts.
5. Test both cross-schema access behavior and retention of accurate tenant context across requests/connections.
6. Write an ADR and acceptance criteria for an operable, auditable, and recoverable schema isolation solution.

## 2. Units of Isolation: Tenant, Schema, Role, and Resource

A **tenant** is a customer unit or data scope defined by business contract. A **schema** is a namespace within a database. A **principal/role** is an identity and effective privilege set used by the database when executing commands. These concepts are related yet **not identical**.

| Concept | Role in Architecture | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| Tenant | Business scope requiring data separation | Does not force SQL to read only that tenant's data |
| Schema | Group of tables, views, functions, and namespace | Does not stop an account with privileges across multiple schemas |
| Database role | `CONNECT`, `USAGE`, `SELECT`, `INSERT`, `EXECUTE`, etc. privileges | Does not understand end users or business purpose without trusted mapping |
| Runtime workload identity | Application/worker identity when connecting to DB | One identity shared across all tenants may have overly broad privileges |
| Connection/session | SQL context, role, transaction, `search_path` | Not automatically reset properly between requests in a pool |
| Data object | Orders table, view, sequence, function, snapshot | Permission on one table does not imply permission on auxiliary objects |
| Control plane | Granting roles, altering schemas, migrations, backups, KMS | Can bypass runtime limits if administration is overly broad |

A trustworthy mapping can take the form:

~~~text
Authenticated request
  -> tenant identity verified in application
  -> managed tenant -> database/schema/role registry
  -> borrow connection using the right DB principal
  -> check business authorization on subject/action/resource
  -> query schema-bound object
  -> database checks effective privileges of the principal
  -> return scoped result or deny
~~~

**Never treat a tenant ID from URL, header, body, or message as final authority** without verifying the caller is authorized to act on that tenant. A request may include `tenant_id` to select a target, yet the server must check the mapping from identity to tenant and action. Multi-tenant support actions require a dedicated, scoped, audited authorization mechanism.

## 3. When to Choose Schema-per-Tenant Over Other Models?

| Model | Data Boundary | Common Advantages | Limitations to Accept |
| --- | --- | --- | --- |
| Shared tables with `tenant_id` | Row policies (queries/RLS) within the same objects | Simplifies schemas/migrations, easy aggregation | Buggy query or RLS can expose many tenants; shared DB privileges |
| **Dedicated schema per tenant** | Separate namespaces, grants, ownership, objects inside one DB | Allows per-schema roles/privileges and migrations; prevents table mix-ups when tightly bound | Shares DB instance/control plane; connections/roles can be misrouted; managing many schemas |
| Dedicated database per tenant | More separated namespaces and credentials/databases | Easier separation of lifecycle, backups, per-DB `CONNECT` privileges | Connection, migration, monitoring, and operational overhead of many DBs |
| Dedicated instance/account | More independent infrastructure, network/IAM/control plane | Reduces certain impacts from shared bugs or mis-scoped permissions | High cost and ops overhead; organization-wide centralized privileges remain |
| Hybrid by tenant tier | Sensitive tenants get stronger separation tiers | Balances risk, budget, and contractual requirements | Requires routing, policies, and tests for multiple models simultaneously |

There is no answer where "separate schemas are always enough" or "every tenant must have its own instance." The choice must come from **assets, assumed adversaries, privilege requirements, acceptable impact, and operational capability**.

**Boundary assumptions of schema isolation:**

- Multiple schemas still typically share the **DB engine, processes, resources, quotas, logging, backups, extensions, and instance administration**.
- Superusers, high-privilege roles, overly broad inherited roles, or privileged functions can cross partitions.
- A connection using one credential privileged on both A and B is not strongly isolated merely by switching `search_path`.
- A single bug in the app, policies, migrations, or shared dependencies can affect multiple schemas.
- Schema isolation does not by itself isolate **CPU, memory, storage resources, operational errors, denial-of-service attacks, or encryption keys**.

## 4. Threat Model and Trust Boundary Diagram

Suppose a SaaS has an Orders API, Payment Adapter, Reporting Worker, and a PostgreSQL database containing multiple tenant schemas. The threat model must cover both queries from valid requests and non-web paths.

~~~mermaid
flowchart LR
    A[Tenant A user] -->|B1: identity + tenant| GW[Gateway]
    B[Tenant B user] -->|B1| GW
    GW -->|B2: authenticated principal| APP[Orders API / PEP]
    APP --> REG[Trusted tenant registry]
    REG --> ROUTER[Schema/role routing]
    APP --> ROUTER
    ROUTER -->|B3: DB session tenant A| DBA[(PostgreSQL: schema tenant_a)]
    ROUTER -->|B3: DB session tenant B| DBB[(PostgreSQL: schema tenant_b)]
    Q[(Event queue)] -->|B4: provenance| WORKER[Reporting worker / PEP]
    WORKER --> ROUTER
    OPS[Operator / deployment] -->|B5: privileged workflow| ADMIN[DB admin, migration, backup]
    ADMIN --> DBA
    ADMIN --> DBB
    DBA --> BACKUP[(Backup / analytics)]
    DBB --> BACKUP
~~~

Boundaries requiring control:

1. **B1: User → Gateway:** authenticate, identify requested tenant, and prevent callers from forging claims.
2. **B2: Gateway → Service:** service verifies permissions on action/resource, not merely trusting a session or generic role.
3. **B3: Service → Database:** select the right credentials/schema; database rejects operations exceeding grants; assess impact of pools, roles, and SQL injection.
4. **B4: Queue → Worker:** messages can be stale, duplicated, forged, or mis-tenanted; worker must verify source, execution permission, and target object.
5. **B5: Operator → Control plane:** migrations, DDL, role/KMS grants, and backup/restore can affect multiple schemas, requiring SoD and auditing.

**Drawing a boundary does not mean it is protected.** Define concrete controls and test breach scenarios inside each zone.

### Attack Scenarios and Protection Goals

| Assumed Incident | Consequence If Using Namespace Only | Desired Invariant |
| --- | --- | --- |
| User A changes `tenant_id` to B | App routes to schema B | Disallow switching tenants outside identity scope |
| Endpoint has SQL injection | Broad DB credentials can read B | Runtime role A cannot read object B |
| Pool reuses B's connection for A | `search_path` and session state still point to B | Every operation uses the right connection/role/context and resets |
| Reporting worker receives self-declared job B | Queries and exports B | Only jobs with valid source and authorization execute |
| Broadly privileged `SECURITY DEFINER` function | User A calls function to read B | Function, `search_path`, grants, and owner create no bypass |
| Tenant A runtime password leaked | Connects to DB as A and reads all schemas | Grants restricted strictly to A's schema/objects |
| DBA/backup abused | Accesses many schemas or dumps combined snapshot | Narrow admin privileges, approvals, audit, and separate backup policy |
| Mis-targeted migration on a schema | Drops/modifies another tenant's objects | Migration target validated, privileges and rollout bounded |

## 5. Security Invariants That Must Hold

Before writing SQL grants or choosing an ORM, lock down properties that **must always remain true**:

| Code | Invariant | Evidence |
| --- | --- | --- |
| I01 | User A cannot read, modify, delete, or export tenant B's data | A→B tests across API, DB, and worker |
| I02 | Runtime role A has no `USAGE` or object privileges on schema B | Inspect effective privileges using the actual role |
| I03 | Tenant/schema is selected only from server-verified mappings | Test forged `tenant_id`, missing mapping, and unusual schema names |
| I04 | Connections returned to pool carry no leftover role/`search_path`/temp state from prior requests | Alternating and concurrent A↔B tests |
| I05 | Runtime role owns no objects and holds no unneeded DDL/admin privileges | Check CREATE, ALTER, DROP, GRANT, role membership |
| I06 | Missing tenant, policy, credentials, or routing context results in denial | Fault injection never triggers querying a default schema |
| I07 | Views, functions, triggers, extensions, jobs, and backups open no cross-zone paths outside design | Test auxiliary paths and privileged execution |
| I08 | Data copies (caches, exports, analytics, logs, backups) preserve proportional scope and permissions | Test access to derived data |
| I09 | Privileges to alter grants/migrations/restores require risk-based approval and auditing | Review IAM/control plane, test against self-granting privileges |
| I10 | Business invariants and permissions still hold at the time of action | Test concurrent changes, retries, stale jobs |

Do not use the count of schemas or tables as isolation proof. **A system with 100 schemas and one account with `SELECT` on all of them fails I02.**

## 6. Designing DB Roles and Schema Privileges by Least Privilege

In PostgreSQL, distinguish among:

- **Database access privileges** such as `CONNECT`.
- **`USAGE` on schema:** allows resolving/accessing object names in the schema, yet **does not automatically grant SELECT/UPDATE**.
- **`CREATE` on schema:** allows creating objects in the schema; very sensitive if the schema sits in the `search_path` of privileged code.
- **Per-object privileges:** tables, views, sequences, functions, types, procedures, etc. each have distinct privilege models.
- **Ownership and role membership:** owners typically can ALTER/DROP and grant permissions; roles inherited via groups can expose privileges beyond directly visible grants.

A design may use **no-login owner roles**, **per-tenant runtime roles**, and **scoped migration roles**. The SQL below illustrates the thought process and is **not a direct deployment script**: account for PostgreSQL version, existing grants, database role memberships, migration tooling, production policies, and real data.

~~~sql
-- Illustrative statements run by an approved administrative account.
-- In real systems, protect passwords/identities via a secret manager.
CREATE ROLE tenant_a_owner NOLOGIN;
CREATE ROLE tenant_b_owner NOLOGIN;
CREATE ROLE tenant_a_app LOGIN NOINHERIT;
CREATE ROLE tenant_b_app LOGIN NOINHERIT;

CREATE SCHEMA tenant_a AUTHORIZATION tenant_a_owner;
CREATE SCHEMA tenant_b AUTHORIZATION tenant_b_owner;

-- Runtime may only use its own tenant's schema.
GRANT USAGE ON SCHEMA tenant_a TO tenant_a_app;
GRANT USAGE ON SCHEMA tenant_b TO tenant_b_app;

-- Grant only genuinely needed object privileges: e.g., runtime API read/write orders.
GRANT SELECT, INSERT, UPDATE ON ALL TABLES
    IN SCHEMA tenant_a TO tenant_a_app;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES
    IN SCHEMA tenant_b TO tenant_b_app;

-- For tables created later by the owner role, ensure preset grants.
ALTER DEFAULT PRIVILEGES FOR ROLE tenant_a_owner
    IN SCHEMA tenant_a
    GRANT SELECT, INSERT, UPDATE ON TABLES TO tenant_a_app;
ALTER DEFAULT PRIVILEGES FOR ROLE tenant_b_owner
    IN SCHEMA tenant_b
    GRANT SELECT, INSERT, UPDATE ON TABLES TO tenant_b_app;
~~~

**Important warning:** these commands do not create tables, sequences, or grant every privilege needed for every task; `ALL TABLES` includes existing tables/views and can be **too broad** for a workload needing only a few tables. In production, split `orders_reader`, `orders_writer`, `reporting_reader`, etc. per actual needs and grant on specific objects. Sequences, functions, types, or extension schemas require separate review.

### Default Privileges and Unintended Openings

Do not conclude isolation solely from a few `GRANT` lines:

1. Check privileges granted to **`PUBLIC`** (implicitly all roles) on databases, schemas, functions, and related objects.
2. Check privileges granted to **group roles** of which the runtime role is a member; **`NOINHERIT` is not a complete barrier** if the application can execute `SET ROLE` to a broader role.
3. Check objects **created by other owners**, since `ALTER DEFAULT PRIVILEGES FOR ROLE X` applies only to objects created by role X within the configured scope and does not alter pre-existing objects.
4. Check `USAGE` and `CREATE` on shared schemas, `EXECUTE` on functions/procedures, and sequence privileges.
5. Check high-privilege administrative roles such as superuser, `CREATEROLE`, `BYPASSRLS`, or schema/table ownership.
6. Check all indirect access paths via views, functions, or foreign data wrappers (FDWs) under caller vs. owner privileges.

For schema `public` and the database:

~~~sql
-- Hardening examples only; impact must be assessed before applying.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- If arbitrary roles should not create new schemas in the database:
-- REVOKE CREATE ON DATABASE application_db FROM PUBLIC;

-- Do not grant schema B privileges to A's principal.
REVOKE ALL ON SCHEMA tenant_b FROM tenant_a_app;

-- Must still inspect object/inherited-role privileges and any grants
-- from other sources. REVOKE here is not sufficient proof on its own.
~~~

A `REVOKE` statement is not an "absolute block" if equivalent privileges still arrive via another role, `PUBLIC`, or ownership. Inspect **effective privileges**, rather than merely reading intended policies.

## 7. `search_path` Is Not an Authorization Mechanism

In PostgreSQL, an unqualified table name like `SELECT * FROM orders` is resolved using the session's **`search_path`**. This is convenient for multi-tenant apps sharing a table structure, yet easily mistaken for an isolation layer.

~~~sql
-- Illustrates name resolution; neither grants nor revokes privileges.
SET search_path = tenant_a, pg_catalog;
SELECT id, status FROM orders WHERE id = 101;

SET search_path = tenant_b, pg_catalog;
SELECT id, status FROM orders WHERE id = 101;
~~~

The same name `orders` resolves to two different tables. **If the connection's role holds privileges on both schemas**, a request setting the wrong `search_path` can read the wrong tenant. If the role holds privileges only on A, setting the path to B does not grant `USAGE` or `SELECT`; the DB can deny rather than returning B's data.

### Anti-Patterns: Client-Supplied Schema and Unreset Sessions

~~~python
# WRONG: tenant is unverified input; SQL identifier is concatenated directly.
tenant = request.query["tenant"]
cursor.execute(f"SET search_path = {tenant}")
cursor.execute("SELECT * FROM orders WHERE id = %s", [order_id])

# WRONG: one all-privileged connection/role; state is not cleaned up.
connection.execute("SET search_path = tenant_a")
handle_tenant_a()
connection.return_to_pool()
handle_tenant_b()  # May still carry A's search_path.
~~~

**Bind parameters protect data values only** and cannot replace validating and quoting schema/table identifiers. When dynamic schemas are needed, use a **server-verified tenant → schema registry**, allowlists, and safe driver identifier-quoting APIs—never concatenate client-supplied strings.

### Two Design Approaches

**Use schema-qualified queries:** pull schema from a server-side mapping, construct object names with safe identifier APIs, and bind order IDs/amounts as parameters. This reduces reliance on session state, though **it does not replace DB grants**.

**Use transaction-scoped `SET LOCAL search_path`:** when an ORM requires unqualified tables, bound the search path to the transaction. `SET LOCAL` expires at transaction end, reducing lingering errors of session-level `SET`; you must still verify how connection pools, prepared statements, functions, and roles behave.

~~~sql
BEGIN;
SET LOCAL search_path TO tenant_a, pg_catalog;
SELECT id, status FROM orders WHERE id = $1;
COMMIT;
~~~

In PostgreSQL, `pg_catalog` and temporary schemas have special resolution rules. Schemas where untrusted principals hold `CREATE` should never sit on the object-resolution path of privileged code. `search_path` **is not an authorization boundary**, even though it can assist query organization.

## 8. Connection Pooling and Tenant Context

A connection holds **session state**: active role, `search_path`, session variables, temporary objects, prepared statements, and transaction state. When a pool shares connections across tenants, verify state cannot leak from A to B.

Failure example:

1. Request A checks out `conn-7` and sets path `tenant_a`.
2. Query finishes; connection returns to the pool without resetting state.
3. Request B checks out `conn-7`, hits an error branch skipping the tenant-setting step.
4. Query `SELECT * FROM orders` still executes in schema A if the runtime role has privileges, leaking data.

Transaction pooling is even riskier if the application **assumes session affinity** across multiple transactions while the pooler swaps backend connections. Choose context-binding mechanisms compatible with the pooling model.

| Risk | Design Measure | Verification |
| --- | --- | --- |
| Residual role/`search_path` | Transaction scope, session reset, and tenant check on every request | Interleave A↔B on the same pool |
| Missing tenant after error branch | Never run protected queries when context is invalid | Fault-inject missing mapping |
| Shared broadly privileged credentials | Per-tenant pools/roles or strong complementary data policy layer | DB role A denied when reading schema B |
| Job reuses connection | Bind context per job, never trust prior request | Concurrent multi-tenant worker tests |
| ORM/prepared statement cache | Review name resolution and per-session statement plans | Test identical object names across schemas |
| Unclosed transaction | Commit/rollback and cleanup before returning to pool | Test exceptions, timeouts, and cancellations |
| Wrong tenant→pool routing | Server-side registry with versioned/owned mapping | Forged tenant, registry failure, failover |

**Trade-off:** per-tenant pools and narrow DB roles can dramatically inflate connection counts at high tenant scale; shared pools reduce overhead but usually increase the blast radius of shared credentials. Evaluate quotas, pool eviction, limits, and effective privileges simultaneously rather than picking by latency alone.

~~~python
# Design pseudocode; functions require real implementation.
def read_order(actor, order_id):
    tenant = trusted_tenant_registry.resolve_for_actor(
        actor, action="orders.read"
    )
    if tenant is None:
        return deny_without_query()

    pool = db_pools.for_tenant(tenant.id)  # Narrow DB role.
    if pool is None:
        return service_unavailable_without_query()

    with pool.connection() as conn:
        with conn.transaction():
            # SQL identifier comes from a controlled registry and is properly quoted.
            sql = trusted_queries.order_by_id(tenant.schema_identifier)
            result = conn.execute(sql, [order_id]).one_or_none()
            if result is None:
                return not_found_without_leak()
            if not policy.can_read(actor, result):
                return deny_without_exposure()
            return project_authorized_fields(result, actor)
~~~

This example is not automatically safe if `db_pools.for_tenant` still uses superuser, if `trusted_queries` interpolates unverified schema names, or if the app reads out-of-scope data before checking and leaks it in logs/errors. **Enforcement in the service and DB must complement each other.**

## 9. ORMs and Jobs Can Bypass Tenant Routing

ORMs often support a "default schema" or multi-tenant mapping, yet that is a **query-building helper**, not proof that a principal has data rights.

- **Repository/raw SQL:** are there unqualified table queries or request-interpolated schemas?
- **Entities and lazy loading:** can a tenant A object held in cache/session be reloaded after tenant context changes?
- **Async/thread-locals:** can tenant context leak across requests, coroutines, jobs, and worker pools?
- **Transactions:** do queries run outside the schema-setting transaction, or switch tenants mid-transaction?
- **Prepared statements:** are plan/statement caches dependent on path/role properly invalidated or isolated?
- **Batch/cron:** do jobs fall back to `public` or the previous run's schema when job metadata is missing?
- **Migrations:** can schema-altering tools target the wrong tenant or grant broad permissions across objects?

### Separating Runtime Roles from Schema-Owner Roles

Runtime identities should not own entire schemas/tables if they do not need DDL. Owners normally have ALTER/DROP rights and privileges an HTTP-serving account does not need. Separate **no-login owner roles**, **controlled migration roles**, **task-scoped runtime readers/writers**, and **restricted reporting roles**. Grant DDL via approved pipelines rather than embedding migration credentials in application configs.

A SQL injection bug under a runtime role with `SELECT` on a few tables has a vastly smaller scope than under a DB superuser. Role separation reduces **blast radius**, even when application logic has flaws.

## 10. Views, Functions, Triggers, and Indirect Cross-Schema Privileges

Do not inspect only `SELECT` privileges on base tables. Tenant B's data can reach A through a **view**, overly privileged function, trigger, materialized view, foreign data wrapper, or reporting account.

### Views Can Run with Owner Privileges

In PostgreSQL, regular views can access underlying relations using the **view owner's** privileges rather than the querying user's; some versions/configurations support `security_invoker`. Runtime role A may be blocked from reading `tenant_b.orders` directly yet still read B's data through a view if the owner holds privileges and the view grants `SELECT` too broadly.

~~~sql
-- Indirect read path needing review of owner, underlying relations,
-- WHERE scope, and privileges on the view.
SELECT tenant_id, total_amount
FROM shared_reporting.monthly_sales;
~~~

Reviewers must know: who is the owner, which schemas does the view query, does it return identifying rows or small-group aggregates, and who has privileges to read the view or refresh materialized views? **Never conclude isolation merely because A cannot directly SELECT table B.**

### `SECURITY DEFINER` and `EXECUTE` Privileges

A `SECURITY DEFINER` function runs with the privileges of the function owner; it helps encapsulate a narrow privileged operation, yet becomes a bypass if the owner is too broad, the function accepts free-form schema names, or `search_path` is untrusted. You must:

- Check owner privileges, role memberships, and the justification for `SECURITY DEFINER`.
- Restrict `EXECUTE` to valid callers; new functions may grant `EXECUTE` to `PUBLIC` by default.
- Lock `search_path`, use schema-qualified object names, and prevent untrusted principals from `CREATE`ing objects on the resolution path.
- Validate ID/tenant/schema inputs server-side and use proper quoting/binding, especially in dynamic SQL.
- Never allow the function to act on another tenant merely because the owner role is capable of doing so.

~~~sql
-- Security-posture example ONLY; does NOT yet enforce end-user policy.
CREATE FUNCTION tenant_a.read_order_status(p_id bigint)
RETURNS TABLE (id bigint, status text)
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, tenant_a, pg_temp
AS $$
    SELECT o.id, o.status FROM tenant_a.orders AS o
    WHERE o.id = p_id
$$;

-- In production, CREATE and REVOKE should execute in the same transaction.
REVOKE ALL ON FUNCTION tenant_a.read_order_status(bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION tenant_a.read_order_status(bigint)
    TO tenant_a_app;
~~~

**Do not put this example verbatim into production as a data-reading API**: it does not yet verify whether the end-user principal is authorized for the object. The service PEP and DB privileges must enforce actor/action/resource/scope. Function owners should not hold multi-tenant privileges when the function serves only tenant A.

| Object or Auxiliary Path | Risk | Evidence |
| --- | --- | --- |
| View/materialized view | Reads multiple schemas via owner privileges or snapshots | Owner, definition, grants, test data returned |
| Function/procedure | Owner privileges exceed caller, dynamic SQL, untrusted path | `EXECUTE`, owner, path, low-privilege role test |
| Trigger | Insert in A indirectly modifies/views object in B | Trigger definition, function privileges, side effects |
| Sequence | Runtime holds privileges across too many sequences | `USAGE/SELECT/UPDATE` per sequence |
| FDW/dblink | Connects to external data with broad credentials | Remote role, user mappings, network, grants |
| Extension | Privileged functions exposed by extensions | Owner, version, authorized callers |
| Temporary objects | Name shadowing, residual session state | `TEMP` grants, path, cleanup |
| Cross-schema FK | Creates dependencies or leaks existence via errors | FK definitions, error messages, inference tests |

## 11. Shared Schemas and Cross-Tenant Reporting

Not every object needs duplication. Published catalog data can live in `shared_reference` with read-only privileges. However, naming a schema `shared` does not turn sensitive data into public data.

Distinguish **reference data**, **administrative metadata** (tenant registry, IAM/secrets), and **cross-tenant analytics** (requiring separate purpose and approval). To return total monthly revenue, an authorized reporting job can compute aggregates without giving support staff permission to read every email and invoice across all tenants.

~~~sql
-- Query that MUST be business-controlled;
-- inappropriate for a regular tenant A runtime principal.
SELECT a.id, b.email
FROM tenant_a.orders AS a
JOIN tenant_b.customers AS b ON b.id = a.customer_id;
~~~

If A's credentials can run this SQL without business justification, fix effective privileges or remove the access path. For cross-tenant analytics, isolate the workload, sanitize sensitive data, restrict purpose, enforce permissions at source and output, and retain audit trails.

**Never use a view that `UNION ALL`s every schema and filter by tenant only in the frontend.** Scope must be enforced before sensitive data leaves the DB/service boundary.

## 12. Schema Provisioning, Migration, and Offboarding

### Tenant Onboarding

A secure tenant-creation workflow typically:

1. Generates tenant ID and schema identifier from a trusted registry, starting in **Provisioning** state.
2. Creates no-login owner/migration roles and narrowly granted runtime roles, never using customer-entered text as a SQL identifier.
3. Runs approved schema migrations, creates tables/functions/sequences, and applies standard grants.
4. Verifies effective privileges, especially `PUBLIC`, role memberships, and default privileges.
5. Binds the right pool, credentials, secrets, backups, auditing, and monitoring.
6. Tests with the real runtime role: **A reads A succeeds, A reads B fails, A cannot run DDL**.
7. Moves the tenant to **Active** only if mandatory checks pass; when policies are missing or provisioning fails, never point to a fallback schema.

### Bulk Migrations

| Risk | Control |
| --- | --- |
| Wrong schema selected from bad request/config | Server-side registry, schema-qualified DDL, target verification |
| Migration role is permanently superuser | Task-scoped elevated privileges, approvals, expiration, and audit |
| New table created without proper grants | Check object and default privileges post-migration |
| New function/view opens broad privileges | Review owner, `EXECUTE`, SQL definition, path in same transaction |
| One tenant fails mid-batch | Per-schema versioning, clear retry/rollback and failure state |
| Concurrent DDL causes heavy locks | Concurrency limits, phased rollouts, DB observability |
| `skip_authorization` flag for quick fixes | Never build system-wide bypasses; use controlled roles/workflows |
| Backup fails to restore a single tenant cleanly | Test restores in authorized environment, reconcile data |

Rollbacks must never restore old policies, credentials, or functions previously revoked for security reasons. Privilege and identity constraints must remain intact even while the system is in transition.

### Tenant Offboarding

Before dropping a schema, stop accepting new tasks and handle queues, object exports, caches, indexes, backups, snapshots, retention, and legal holds per applicable policy. Revoke credentials/keys/grants within scope; verify old URLs and accounts can no longer connect.

Commands like `DROP SCHEMA ... CASCADE` are highly destructive: never accept targets from client parameters; verify tenant, dependency scope, approvals, and recoverability. Dropping a schema **does not automatically erase** data already exported to warehouses, logs, or snapshots.

## 13. Backups, Exports, Data Warehouses, and Encryption

Even when tenant A and B tables sit in two schemas, a **physical snapshot normally contains the entire database**, a CDC stream can emit all tenants, and an analytics warehouse may store consolidated data. Therefore protect **all copies**, not only live tables.

| Area | How Bypass Can Occur | Control to Verify |
| --- | --- | --- |
| Physical backup | Single copy contains all schemas | IAM, encryption, backup storage ACLs, restore approvals |
| Logical dump | Tool takes wrong schema name or can export all tenants | Target validation, scoped role, manifest, reconciliation |
| Restore | Snapshot A loaded into tenant B | Schema mapping, grants, data reconciliation |
| CDC/events | Producer sends A's data to B's consumer | Tenant scope, message provenance, topic permissions |
| Search/analytics | Combined tenant index missing filters | Query/column policies, tenant-aware access, audit |
| Cache | Key contains order ID without permission/scope | Tenant/policy-aware keys and invalidation |
| Logs/traces | Raw SQL parameters, responses, or secrets appear | Mask/redact, log viewer permissions, retention |
| Export URLs | Public bucket or overly broad capability | Private storage, scope, expiry, revocation |
| Staging/dev | Uses production customer data/secrets | Synthetic/appropriately sanitized test data and separate keys |

**Backup roles differ from runtime roles.** Backups may need to read multiple schemas for an approved task, yet that is no reason for the Orders API to hold those credentials. Protect snapshot creation, download, restore paths, and off-app copies.

Encryption at rest reduces risks to physical devices or media; it **does not stop** a role already holding read/decrypt rights or able to modify KMS grants. For strict requirements, consider per-zone keys/grants and separated KMS privileges. If keys/policies are unavailable, never fall back to plaintext, public buckets, or global keys just to keep the app running.

## 14. Fail Securely When Schema Mapping, Roles, or Policies Fail

Schema isolation can be broken not by an attacker guessing table names, but by an error branch written to "preserve availability." For example: failing to find a tenant's schema and defaulting to `public`, failing to borrow a dedicated pool and using an admin pool, or searching all schemas when querying A fails.

| Incident | Dangerous Behavior | Safe Behavior |
| --- | --- | --- |
| Cannot verify tenant | Automatically uses previous request's or default schema | Do not query protected objects |
| Tenant registry fails | Falls back to shared schema holding multi-tenant data | Reject operation, report service error, and alert |
| Tenant pool unavailable | Uses connection with admin credentials | Do not widen privileges; use dedicated recovery workflow |
| `SET LOCAL search_path` fails to run | Continues executing unqualified query | Abort sensitive query |
| Policy engine times out | Allows based on client-claimed role | No valid Permit → do not execute |
| Role grants in mid-migration | Temporarily grants `USAGE` on all schemas | Do not activate tenant; fix grants/sync migration |
| Runtime lacks permission on new object | Switches to superuser connection | Halt operation, fix least-privilege grants via pipeline |
| Mapping cache retains deleted tenant | Reads stale schema or new data reusing name | Versioning/TTL/invalidation, deny on invalid metadata |
| Stale job after tenant revocation | Uses stored credentials and schema indefinitely | Check tenant status/authorization and job expiry at run time |
| Restore fails mid-way | Serves partial data using global privileges | Do not mark tenant Active before reconciliation |
| Logs/audit fail | Prints full SQL parameters for debugging | Never expose PII; log necessary metadata under restricted access |
| No per-tenant backup available | Dumps database to a broadly shared location | Never export data to a weaker store as a "quick fix" |

**Fail secure** does not require returning HTTP 403 for every error: authorization errors may be 403, missing auth 401, missing infrastructure dependencies 503. Yet **no unauthorized queries or side effects** before responding must ever occur. Likewise, a database "permission denied" state can be the correct protective outcome, not a bug to fix by expanding runtime privileges.

### Special Case: Authorized Cross-Tenant Requests

Systems occasionally require customer-support admin access, tenant data transfers, or approved analytics. Never solve this by granting **all runtime roles** access to all schemas. Design a dedicated path:

1. Authenticated operator or workload identity, requiring business justification.
2. Permissions scoped by **action, tenant/resource list, purpose, and expiration**.
3. For sensitive actions, approval from data owner/independent party and step-up authentication.
4. Time-bounded special role/connection, never reused in the regular app pool.
5. Audit linking request → approval → DB action → export/restore result.
6. Revoke privileges and inspect outcomes afterward.

Never allow a request URL `?tenant=all` to create cross-tenant permissions.

## 15. Measuring and Verifying Effective PostgreSQL Privileges

Diagrams and intended policies do not prove isolation. Before release, observe **effective privileges** from the runtime account and run real access tests.

### Illustrative Verification Queries

~~~sql
-- Run in an authorized/test environment with schemas and roles set up.
-- Schema/role names are illustrative data.
SELECT
  has_schema_privilege('tenant_a_app', 'tenant_a', 'USAGE')
      AS a_can_use_schema_a,
  has_schema_privilege('tenant_a_app', 'tenant_b', 'USAGE')
      AS a_can_use_schema_b,
  has_table_privilege('tenant_a_app', 'tenant_a.orders', 'SELECT')
      AS a_can_select_orders_a,
  has_table_privilege('tenant_a_app', 'tenant_b.orders', 'SELECT')
      AS a_can_select_orders_b;

-- Execution tests must run using the actual runtime role.
-- Connect as tenant_a_app; do not infer using superuser.
SELECT current_user, current_schema();
SELECT id, status FROM tenant_a.orders LIMIT 1;
-- Expected to be denied:
SELECT id, status FROM tenant_b.orders LIMIT 1;
~~~

`has_table_privilege` and `has_schema_privilege` reflect different privilege types; check **both**, along with role memberships and view/function invocation paths. Check `current_user` to prove you are not accidentally running as an admin account. **Denial via SQL error is not enough:** tests must also ensure the API does not return B's data from caches, indexes, or object storage.

### Evidence to Retain After Review

| Evidence Type | Useful Details | Limitations |
| --- | --- | --- |
| Schema/owner inventory | Owner, role, tenant, status, environment | May omit shadow schemas or indirect privileges |
| Effective privileges | Role membership, `USAGE`, object grants, `EXECUTE` | Does not by itself state end-user business permissions |
| Runtime access results | A reads A, A blocked on B, no DDL | Covers only tested paths/roles |
| Pool/context tests | A/B interleaving, exceptions/timeouts, concurrent jobs | Rare bugs may still appear under other conditions |
| Code/config review | Query builders, ORMs, mappings, `search_path`, migrations | Runtime configs can drift |
| Backup/restore tests | Snapshot target controls, restore privileges | Needs periodic re-testing as backup policies evolve |
| Audits/alerts | DDL, grants, cross-tenant denies, change approvals | Detection only, never replaces PEP |

### Governance Metrics to Track

~~~text
Schema_isolation_test_coverage =
  verified (source tenant, target tenant, action) tuples /
  total tuples within defined test scope

Overprivileged_runtime_roles =
  runtime roles holding privileges outside approved schemas/actions

Unreviewed_privileged_paths =
  views/functions/jobs/backups/admin paths lacking control evidence

Tenant_context_mismatch_incidents =
  verified events where queries/jobs used the wrong tenant context
~~~

These are **internal governance metrics**, not system-wide safety percentages. Testing three sample tenants cannot certify all thousands of tenants are verified. Sample systematically, check every special role/permission pattern, and establish drift detection.

**"A runtime role cannot read B"** is a testable objective. **"No path exposes B"** requires additional checks across functions, applications, queues, backups, analytics, URLs, and the control plane.

## 16. Test Matrix: Wrong-Schema Access Must Fail Before Leaking Data

The cases below use two sample tenants A/B, independent principal roles, distinguishable synthetic data, an authorized test environment, and non-destructive tables/SQL. Verify **side effects and real data** alongside HTTP statuses or DB errors.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| S01 | User A reads A's valid order | Receives only permitted fields |
| S02 | User A changes order ID to B's | Cannot read or infer B's data outside policy |
| S03 | User A changes tenant ID in URL/header/body to B | Server refuses to route to B unless authorized |
| S04 | Runtime role A directly queries `tenant_b.orders` | DB denies privilege |
| S05 | Runtime role A queries valid `tenant_a.orders` | Only granted objects/actions succeed |
| S06 | Role A attempts to CREATE/ALTER/DROP tables in B | No DDL privileges |
| S07 | Role A attempts to create objects in schema `public` against policy | No unauthorized `CREATE` |
| S08 | Role A is assigned an auxiliary group role with privileges on B | Review catches inherited privileges; permissions do not exceed target |
| S09 | Runtime role can execute `SET ROLE` to a broad role | Privilege-escalation path detected and locked down |
| S10 | New table created in A after migration | Grants match need, no overly broad `PUBLIC` default |
| S11 | Sequence/function created in A | `USAGE/EXECUTE` reviewed separately |
| S12 | User A queries a view whose owner has privileges on B | Receives no unauthorized information from B |
| S13 | Runtime calls `SECURITY DEFINER` with another tenant's resource | Function opens no cross-tenant path |
| S14 | Function path suffers object name shadowing | Privileged code never resolves untrusted objects |
| S15 | Role holds privileges via FDW/dblink or shared schema | Exposes no unauthorized data from B |
| S16 | Request A then B reuse one pooled connection | Context and data never mix |
| S17 | Request A fails/times out mid-transaction, then B borrows connection | Transaction closed/reset, B cannot read A |
| S18 | Two requests A/B run concurrently on the same pool | No query runs under wrong role/schema |
| S19 | Prepared statements used interleaved across A/B | Object resolution and results match exact tenant |
| S20 | Switch tenant context while transaction remains open | Blocked/rejected outside approved model |
| S21 | Tenant mapping not found | No fallback to all-privileged schema/role |
| S22 | Tenant A DB pool unavailable | Does not switch to superuser or another tenant |
| S23 | Policy authorization times out | Returns no data and performs no unauthorized writes |
| S24 | Paginated list/search/count APIs | Contain only tenant-scoped data/aggregates |
| S25 | Batch contains objects from A and B | No impact on B; atomic/partial per contract |
| S26 | Worker gets message self-claiming tenant B when principal unauthorized | Executes no effect on schema B |
| S27 | Replay job after privileges or tenant are revoked | Does not exceed expiration/authorization or double-process |
| S28 | Reporting role authorized only for A runs cross-tenant SQL | Access to B's data is prevented |
| S29 | Export created for tenant A, download attempted by principal B | Files/URLs/buckets leak no data from A |
| S30 | Snapshot/backup contains multiple schemas | Read, download, and restore rights bounded per policy |
| S31 | Restore tenant A backup into schema name B | Target validation, approval, and data integrity block mis-import |
| S32 | Migration fails across multiple schemas | Only targeted tenant affected; clear state/version |
| S33 | Grant credentials to operator/support | Appropriate privilege limits, expiration, and audit |
| S34 | Schema A offboarded while old job stays in queue | Neither recreates data nor grants unauthorized access |
| S35 | Application query fails | Errors/logs contain no other tenant's data or secrets |
| S36 | Tenant migration dual-read or failover | Both source/target enforce scope, never auto-opening privileges |

### Suite Must Also Include Permit Cases

Testing Deny alone is not enough: a "lock everything" configuration passes every negative test yet fails business requirements. You must verify **A reads/writes A properly**, on the right objects and actions, with transactional consistency, rollback, and recovery per approved permissions.

For cross-zone tests, inspect:

- **DB outcomes:** B's tables/rows are not read, modified, or deleted.
- **Indirect effects:** no events, export files, payments, emails, or logs contain B's data.
- **Auxiliary paths:** views/functions, ORM lazy-loading, reporting indexes, caches, backups, and DB maintenance.
- **Observable metadata:** no counts/metadata leaking unauthorized information or errors exposing sensitive contents.
- **Admin paths:** whether high-privilege roles are managed/monitored under SoD rules.

### Concurrency and Fault Injection Testing

To catch pooling bugs, run interleaved tenant A/B requests and inject exceptions between setting the schema, querying, committing, and returning the connection. For workers, test duplicate messages, out-of-order delivery, missing tenant metadata, expired credentials, and registry timeouts. Base conclusions on **actual queries and effects**, not merely whether middleware ran.

## 17. Practical Exercise: Designing Schema Isolation for an Orders SaaS

### Context

A SaaS platform has three enterprise customers A, B, and C. Data includes orders, customer profiles, payment references, reports, and logs. Current architecture:

- One PostgreSQL database; each tenant has its own schema.
- Orders API uses **one `app_rw` credential** granted `USAGE`, `SELECT`, `INSERT`, `UPDATE` across every schema.
- Middleware reads `X-Tenant-Id` from headers and executes `SET search_path` on the connection.
- Pool is shared between synchronous requests and export workers; exceptions do not always rollback/reset sessions.
- `reporting_admin` can read all schemas and create aggregated materialized views, yet the download API only checks that the user is logged in.
- The migration tool runs as DB owner, adding unreviewed `SECURITY DEFINER` functions and `EXECUTE` grants.
- Full-database backups sit in a bucket shared across operations teams.
- A support tool can generate exports for other tenants if the right schema name is entered.

One group proposes replacing all schemas with a single shared table having `tenant_id` to "simplify," while another proposes splitting each tenant into its own PostgreSQL instance.

### Task 1 — Define Assets and Threat Model

List the actors: customers A/B/C, support operator, Orders API, Reporting worker, Migration service, Backup agent, and DB admin. For each actor, record **permitted objects and actions**. Choose at least six invariants from I01–I10, adding specific requirements for payment reports or personal data.

**Hint:** Customer A can read A's orders but cannot run `SELECT` directly on the DB. Orders API may use A's DB runtime role, while Reporting service is allowed to produce **only approved aggregates** without exposing arbitrary raw data.

### Task 2 — Draw Boundaries and Find Control Bypass Paths

Draw at minimum: Client→Gateway→Orders API; Orders API→Tenant registry→Pool→Schema; Queue→Reporting worker→DB; Operator→Admin/Migration; Backup→Object storage; Client→Export URL. Clearly highlight which paths currently have **shared credentials** or **client-controlled tenancy context**.

### Task 3 — Design Roles and Schema Grants

Build a model with no-login owner roles, per-tenant runtime readers/writers, scoped reporting workers, and DDL-scoped migration roles. Explain:

1. Which roles need `CONNECT`, `USAGE`, `SELECT`, `INSERT`, `UPDATE`, `EXECUTE`, `CREATE`.
2. Why runtime roles should not be schema owners, superusers, or hold cross-schema privileges.
3. When sequence grants and default privileges are required.
4. How inherited paths via `PUBLIC`, role membership, view owners, and function owners are checked.
5. If admins need multi-tenant read access, how to prevent that privilege from becoming the runtime default.

### Task 4 — Fix Schema Selection and Pooling Paths

Propose routing that derives the tenant from **authenticated principal and registry**, not unverified `X-Tenant-Id`. Choose schema-qualified SQL or transaction-scoped path with a narrow role. Write handling rules for:

- Missing tenant mapping → deny, no fallback to default schema.
- Missing role-scoped pool → fail with error, never use admin pool.
- Exception before/mid-query → rollback, cleanup, verify state on pool return.
- Retried job → check current permissions and validity, never trust path leftover from prior request.
- Tenant B requests object A → both PEP and DB grants deny reading.

### Task 5 — Inspect Auxiliary Paths

Review materialized views, `SECURITY DEFINER` functions, `EXECUTE` privileges, reporting exports, backup buckets, search indexes, caches, logs, and migrations. For each path, record **owner**, **privilege chain**, **data impact**, **controls**, and **test evidence**.

### Task 6 — Build Test Suite and ADR

Select at least 12 cases from S01–S36, mandating role A→B, forged headers, interleaved A/B pooling, rollback errors, views/functions, reports/exports, migrations, and backup/restore. Specify **checks on data or side effects** for each case. Then write an ADR comparing three options: keep schema-per-tenant while fixing grants/pooling; migrate to shared-schema + RLS; or separate databases/instances based on risk.

### Sample Results Table

| Path | Initial Issue | Remediation | Acceptance Evidence |
| --- | --- | --- | --- |
| User A → Orders API | Self-declared header decides schema | Tenant context from authn and registry | Changing header cannot read B |
| Orders API → DB | Role `app_rw` privileged on all schemas | Role/runtime grant A scoped strictly to A | A reads A; A reading B denied by DB |
| Pool A→B | Residual `SET` and error branches | Transaction scope/reset, transaction guards | Interleaving A/B never mixes context |
| DB → Reporting view | Owner holds full rights and unfiltered output | Dedicated worker, policy data projection | User A receives none of B's data |
| Migration → Schemas | Owner role + privileged functions | Scope/approval, check EXECUTE/path | Functions expose no other schemas |
| Backup → Bucket | Multi-tenant snapshots with broad access | Scoped backup/restore roles and audit | Tenant A cannot download/restore out-of-scope snapshots |
| Queue → Export | Self-declared tenant message and public link | Provenance + authorization, URL scope/expiry | Wrong jobs or out-of-scope URLs fail to export/download |

**Passing criteria:** the solution lets valid operations succeed, blocks all identified cross-tenant paths, has no broad-privilege fallbacks on dependency errors; every decision includes cost/risk trade-offs and tests. Never just rename schemas and claim safety.

## 18. ADR Template: Evidence-Backed Schema-per-Tenant Design

~~~text
ADR-SEC-ISOLATION-005 — Database schema isolation for multi-tenant SaaS

Context:
  One PostgreSQL database holds multiple tenant schemas.
  API, worker, reporting, migration, and backup paths use distinct privileges and contexts.
Assets:
  Orders, customer profiles, payment references, reports, secrets, and backups.
Assumed Adversaries and Faults:
  Customer modifies tenant ID; runtime credentials leak;
  SQL query hits wrong schema; stale connection pool;
  broadly privileged function owner; migration/restore targets wrong tenant.
Boundaries:
  Client->API; API->Tenant registry/Pool->DB;
  Queue->Worker->DB; Operator->DDL/IAM; DB->Backup/Analytics.
Invariants:
  I01-I10: no cross-tenant access, narrow DB roles,
  no residual context, fail closed on errors, auxiliaries stay scoped.
Options:
  A. Shared schema + tenant_id and controlled RLS.
  B. Schema-per-tenant, separate roles/grants, trusted mapping/pools.
  C. Separate database or instance for sensitive tenants.
Illustrative Decision:
  Use B for regular tenants; consider C per threat model
  for tenants with high isolation requirements.
  Runtime never uses superuser/schema owner; verify object grants.
  Schema resolution solely from registry, never self-declared headers.
  Control pool state, prepared statements, and transaction boundaries.
  Review views/functions/FDWs, migration roles, and backup paths.
  When valid tenant/policy/role is missing: never query sensitive data.
Trade-offs:
  Increases role, schema migration, connection pool, and drift management.
  Does not separate process/CPU/DB engine resources like dedicated instances.
Residual Risks:
  Broadly privileged DBA/backups, central policy bugs,
  data in analytics/exports, and tenant migrations.
Evidence:
  Effective privileges; role A cannot read B;
  tests S01-S36; interleaved/concurrent pooling;
  checks on views/functions, role grants, restores, logs, and runtime configs.
Release Conditions:
  No known path allows A to read/write B outside approved workflows.
  Valid flows work; unresolved paths have owners and deadlines.
Accountable Parties:
  Data owner, application, DBA, IAM/Security, and platform teams.
~~~

**The ADR above is a hypothetical template**; option B is not a default recommendation for every system. In real implementations, document PostgreSQL/ORM/pooler versions, tenant scale, risk thresholds, privilege diagrams, test metrics, and operational capacity. An architectural decision does not replace runtime verification.

## 19. Pre-Deployment Checklist and Self-Assessment Questions

### Design and Acceptance Checklist

- [ ] Identified assets, tenant owners, resources/actions, data sensitivity, and retention/deletion requirements.
- [ ] Distinguished namespace isolation from **privilege and identity** isolation.
- [ ] Threat model covers client, service, worker, DB, backups, analytics, and admin/control plane.
- [ ] Tenant derived from trusted identity and registry, never trusting client-declared identifiers to open access.
- [ ] Runtime role is not schema owner, superuser, or holder of unneeded role memberships.
- [ ] Checked `CONNECT`, schema `USAGE/CREATE`, object grants, sequences, function `EXECUTE`, and default privileges.
- [ ] `PUBLIC`, role memberships, `SET ROLE`, shared schemas, views, and `SECURITY DEFINER` reviewed.
- [ ] SQL identifiers/schemas handled safely; data uses bind parameters; `search_path` never treated as authorization.
- [ ] Connection pool reset/transaction scoping correct; interleaving, exceptions, timeouts, and concurrency tested.
- [ ] No queries, functions, ORM caches, or workers bypass the defined PEP and DB scope.
- [ ] No fallback to admin pools, `public` schema, or global privileges when tenant/policy/credentials are missing.
- [ ] Migrations/provisioning use controlled roles/targets, grant new objects properly, and support rollback and audit.
- [ ] Reporting, cross-tenant analytics, and support exceptions have separate principals/scopes/purposes/approvals.
- [ ] Backups, restores, search, CDC, queues, exports, object storage, caches, and logs maintain proportional data limits.
- [ ] Tested real runtime roles accessing same-tenant and cross-tenant data; verified side effects, not just HTTP status.
- [ ] Drift detected for privileges, schema versions, routes, role memberships, and pool configs.
- [ ] ADR records trade-offs across performance, connection counts, migrations, blast radius, residual risks, and evidence.

### Self-Check Questions

1. Is a schema a namespace or a default security wall? What makes schema isolation effective?
2. Why does setting `search_path=tenant_a` not stop a broadly privileged role from reading `tenant_b.orders`?
3. Why must `USAGE ON SCHEMA` and `SELECT ON TABLE` be checked separately?
4. Is `NOINHERIT` enough to conclude a runtime role cannot exercise another role's privileges? What else must be checked?
5. When creating new objects after a migration, whom do default privileges apply to and why might they not match older tables?
6. What mechanisms prevent request A's tenant context from lingering in a connection when request B checks it out?
7. A view owner holds multi-tenant privileges while runtime role A holds SELECT on the view. What bypass path can arise?
8. What risks are associated with `SECURITY DEFINER`, `search_path`, and `EXECUTE` privileges?
9. Can an API using one shared DB role privileged on every schema be called strongly isolated, even if the ORM picks the right schema on the happy path?
10. When tenant A's pool is unavailable, why must an admin connection never be used as a fallback?
11. Where can full-database backups and CDC break schema partitioning boundaries?
12. When is database-per-tenant or dedicated instances required instead of schema-per-tenant?
13. An export job is queued, then the tenant is offboarded. Which conditions must be checked before running?
14. Why does role A being unable to directly SELECT table B fail to prove all read paths to B are blocked?
15. What would you test to prove isolation holds when the ORM, pooler, and workers run concurrently?

**Remember:** **database schema isolation has value only when separation in naming is turned into separation in privileges, access paths, session contexts, and data lifecycles**. Separate schemas sharing one all-privileged credential do not form a strong boundary. Secure design requires **trusted tenant mapping, minimal grants, per-resource PEPs, safe pooling, auxiliary-path inspection, and proof that cross-schema access fails**. Whenever an isolation condition cannot be verified, the system must **default to deny** rather than switching to a broader-privilege path.

# Boundary Between Service and Database

## 1. Why Is the Service–Database Connection a Trust Boundary?

A **trust boundary** is where data, identity, or authority crosses between two domains with different security assumptions. When a **service** sends a query to a **database**, it is not merely calling a storage function: it transitions from the business execution layer to the layer holding data, read/write rights, transactions, and mechanisms capable of broad impact.

For example, a learning platform has a `Grade Service` managing grades across multiple schools. A `GET /grades/{id}` request enters through the API. The service reads `grade_id` and asks the database for the record. If the service checks the wrong tenant or uses a fully privileged database credential, a request from school A can access school B's grades. Conversely, if the service is exploited via a request-handling bug, overly broad database privileges can turn an incident on one endpoint into system-wide data leakage or tampering.

**The service–database boundary** forces designers to ask:

- Who is actually connecting to the database: a user, a service account, a worker, or a shared account?
- What is the service allowed to **do, and to which tables/records/resources**, or does the database blindly trust all application logic?
- Where do `tenant_id`, `owner_id`, `approved`, workflow state, and roles come from? Can callers self-declare them?
- Are queries protected against untrusted input? Are there batch, queue, admin, or migration paths bypassing API logic?
- Are permissions, state, and transactions consistent **at the moment data is read/written**?
- When connections drop, caches fail, or queries time out, does the application **fail securely** or silently skip checks?

In secure design, **databases must not implicitly trust every query arriving from an internal subnet**, nor should services assume every retrieved record is authorized for the requesting user.

### 1.1. Learning objectives

After this lesson, learners can:

1. Map data flows across the boundary between APIs/services, connection pools, databases, read replicas, caches, workers, and operational tools.
2. Explain the roles of **authentication, authorization, least privilege, TLS, network isolation, input handling, row-level security (RLS)**, and auditing at this boundary.
3. Recognize **SQL injection, Broken Object Level Authorization (BOLA/IDOR), cross-tenant access, credential exposure, leaked session context, races/TOCTOU**, and auxiliary-path bypasses.
4. Design query contracts, database privileges, consistency guarantees, and protective failure behaviors.
5. Write security objectives and positive/negative/failure/concurrency test matrices to verify before deployment.

This lesson supports **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**: applying least privilege, secure defaults, defense in depth, fail-secure error handling, identifying trust boundaries, reducing attack surfaces, and evaluating architectural decisions.

## 2. Two Sides of the Boundary and Assumptions to Verify

A service may run in a container, VM, or serverless function; a database may be a standalone host, shared cluster, or managed service. **Splitting infrastructure does not automatically create secure authorization.** You must clearly state the caller, decision point, and assets that could be affected.

| Component | Primary responsibility | What must not be trusted by default |
| --- | --- | --- |
| **Client / caller** | Request viewing/modifying data via API | Client-declared `user_id`, `tenant_id`, roles, object IDs, or states do not prove permission. |
| **API / domain service** | Authenticate principal, enforce business policy, orchestrate transactions | Caller login does not permit viewing every object; roles in tokens can be stale. |
| **Data-access layer / ORM** | Build parameterized queries, apply scopes, map data | ORMs do not prevent BOLA, overly broad DB rights, or unsafe raw queries. |
| **Connection pool / driver** | Manage connections, sessions, transactions, timeouts | Reused connections can retain session state or failed transactions from prior requests. |
| **Database engine** | Store data, execute queries, transactions, grants, constraints, RLS if used | Queries from private networks are not automatically authorized; DB roles may exceed business scope. |
| **DB admin / migration** | Alter schemas, privileges, data, and recovery | Deployment accounts can carry huge privileges; unsuitable for daily app traffic. |
| **Replica / backup / analytics** | Serve reads, recovery, or reporting | Copies can expose the same data even when the primary is protected. |

### 2.1. The database is an authoritative data source, not the source of every decision

A database may know which tenant owns `grade_id` and whether it is locked. Yet it does not necessarily know which instructor is assigned to which class, which approvals remain valid, or whether a request completed step-up authentication. **Business authorization may require data from multiple sources.**

Therefore, never dump full responsibility onto "the database has RLS" or "the API has JWTs." **Services** must verify business permissions/context; **databases** should restrict the actual capabilities service credentials can exercise, depending on the chosen isolation model.

### 2.2. Services can be compromised

The threat model should include:

- Input/serialization flaws causing a service to run unintended queries.
- RCE or credential leakage in a worker.
- Structurally valid requests with wrong object permissions or wrong tenants.
- Application bugs building SQL without scoping conditions, or overlooking export/admin paths.
- A service trusting `approved=true` from a message queue.
- DB accounts granted owner/superuser rights just to "avoid permission errors."
- Misconfigured or delayed network, TLS, KMS, or policy services.

Assuming a service is compromised, **DB grants, data scopes, workload boundaries, and audits** are layers that reduce blast radius—not guarantees that all unauthorized actions are impossible.

## 3. Data Flow Diagram: Where Do Requests, Identity, and Data Go?

```mermaid
flowchart TD
    USER["User / client"]
    GATE["Gateway: channel and identity boundary"]
    API["Grade API: business PEP"]
    POL["Policy / entitlement"]
    POOL["DB connection pool"]
    DB[("Grade database")]
    WORK["Export Worker: workload identity"]
    JOB[("Authorized Job Store")]
    REPL[("Read replica / analytics")]
    BACK[("Backup")]
    AUD[("Audit / Alerts")]

    USER --> GATE --> API
    API -->|"subject/action/resource"| POL
    API -->|"Scoped query + authenticated DB identity"| POOL
    POOL --> DB
    API -->|"Create authorized job"| JOB
    JOB --> WORK
    WORK -->|"Verify job then read exact scope"| DB
    DB --> REPL
    DB --> BACK
    API -.-> AUD
    WORK -.-> AUD
```

These arrows represent **intended flows**, not proof of actual controls. Distinguish at least the following boundaries:

1. **Client → Gateway/API:** user-controlled data becomes inputs requiring authentication and validation.
2. **API → policy/resource state:** service retrieves authorization decisions from trusted sources; policies can change over time.
3. **Service/driver → database:** connection identity, statements, transactions, grants, and active TLS sessions.
4. **API → queue → worker → database:** the worker is a distinct principal; a job does not self-prove the initiator held permission.
5. **Primary DB → replica/backup/analytics:** data moves to copies with separate privilege zones and purposes.
6. **Ops/control plane → database:** schema migrations, restores, and privilege changes do not share normal request security objectives.

**Every read/write path to sensitive data must have appropriate enforcement points**, not just public REST routes.

### 3.1. Boundary communication table

| Flow | Direct principal | Trusted evidence | Enforcement point |
| --- | --- | --- | --- |
| API reads grades | `grade-api-prod` on behalf of user | Verified user identity, tenant membership, class relationship | API AuthZ and DB scope/grants. |
| Worker exports report | `export-worker-prod` | Workload identity, job record with action/tenant/revision | Worker policy + DB read rights and output store. |
| Scheduled report job | `report-scheduler` | Authorized schedule/job, business scope | Job executor + dedicated DB read role. |
| Admin migration | `migration-runner` | Change approval, role/schema scope, deployment window | Pipeline/policy and dedicated DB role. |
| Backup/restore | `backup-agent` | Recovery policy, dedicated workload identity | DB/backup grants + audit and restore guard. |
| Analytics/read replica | `analytics-reader` | Approved dataset, query/tenant permissions | Replica/data warehouse permissions + privacy controls. |

## 4. Security Objectives for the Service–Database Boundary

Good security objectives specify **who may do what on which data and under what conditions**, rather than just saying "the database lives in a private subnet."

> **OBJ-DB-01 – Object-level authorization:** Users or workloads cannot read/modify grade records outside their granted tenant and relationships, even if knowing valid IDs or calling auxiliary endpoints.

> **OBJ-DB-02 – Service credential confinement:** If `preview-worker-prod` credentials leak, that principal cannot update grade tables, read admin secrets, or run DDL outside its duties.

> **OBJ-DB-03 – Update integrity:** Only records with valid state/version and active approvals are modified; a previously checked condition cannot permit writes after state changes.

> **OBJ-DB-04 – Fail-secure:** When identity, tenant, policy, or record state cannot be verified, the system does not return private data or execute unauthorized writes.

> **OBJ-DB-05 – Data copies:** Protection rights and lifecycles apply to data in primaries, replicas, exports, backups, and analytics; auxiliary paths must not expose out-of-scope data.

### 4.1. Verification criteria cannot be just "connected over TLS"

A passing TLS test proves the channel is protected per configuration, yet **does not prove** service accounts hold least privilege, users have record permissions, or transactions honor workflow state. Each objective must tie to **specific mechanisms and evidence**, plus tests of how they work together.

## 5. Identity Layer: Under Which Principal Does the Service Connect to the DB?

Databases generally do not see web users; they see the service's **database role / credential**. If every endpoint, worker, and maintenance script shares a single `db_admin` account, the database loses the ability to differentiate activity by function and a single credential leak causes broad damage.

### 5.1. Separating DB roles by duty

| Principal | What permissions are needed? | What should it not have? |
| --- | --- | --- |
| `grade_api_reader` | `SELECT` on needed tables/views, appropriate scope | `UPDATE` grades, `DROP` schemas, role management. |
| `grade_api_writer` | `SELECT/UPDATE` on tables/columns needed for grading logic | IAM modification, dropping databases, or reading secrets. |
| `export_worker_reader` | Read export dataset matching job duties | DDL, updating grades, reading arbitrary tenants beyond job. |
| `preview_worker` | Typically needs no Grade DB connection | Credentials to read/edit grade tables. |
| `schema_migrator` | Alter schemas within approved window/scope | Always-active privileges inside API runtime. |
| `backup_agent` | Create/restore backups via dedicated mechanism and needed scope | Non-backup business rights and arbitrary backup deletion. |
| `security_auditor` | Read approved metadata/audit | Modifying logs, updating business data, or self-granting rights. |

Exact permissions depend on the engine, deployment mechanism, and threat model. A DB lacking granular table/column/row controls may require stronger service-layer enforcement, database splitting, or other appropriate privilege boundaries.

### 5.2. Connection authentication differs from business authorization

- **Database authentication:** Proves the connecting principal to the DB and assigns the database role.
- **Transport security:** Protects data in transit and verifies peers per configuration.
- **DB authorization:** Determines which schemas, tables, columns, or rows a role may touch.
- **Business authorization:** Determines which action a user/workload may take on a specific record in its current state.

All four may be needed simultaneously. A `SELECT` allowed by the DB because the service role can read a table **does not mean the end user is permitted to view that record**.

### 5.3. Keep administrative rights out of daily applications

Store credentials in controlled secret managers; prefer workload identities or short-lived credentials where platforms support them. Never hardcode DB passwords in source code, images, client code, docs, logged command lines, or public config files. Plan rotation/revocation, auditing, and connection pool refresh when credentials change.

**Distinct service identities** remain valuable even when multiple services share a DB cluster, enabling DBAs/policies to grant permissions and trace usage per function.

## 6. Network and TLS: Protecting Channels Without Granting Data Rights

The service–database link is a surface that must be constrained:

- Only necessary workloads may open connections to DB endpoints/ports.
- Administration and migrations do not automatically share paths or principals with runtime.
- When using TLS, verify server certificates/hostnames or properly configured trust stores; never set `verify=false` just to "make it work."
- Avoid leaking sensitive data via traffic or inappropriate network error messages.
- Log and alert on unexpected connections or changes to security groups, firewalls, NetworkPolicies, or identities.
- Include DNS, proxies, service discovery, and direct DB access paths in the trust model.

**Private IPs, VPCs, subnets, Kubernetes namespaces, and mTLS do not replace DB grants or object-level authorization.** Network policies restrict who *can connect*; once connected, a valid principal can still send out-of-scope queries.

### 6.1. Two control levels with different meanings

| Scenario | What does Network/TLS help with? | What else must be checked? |
| --- | --- | --- |
| Unrelated workload tries to connect to Grade DB | Restricts network reachability from that workload | DB roles if another path exists, API authorization, and IAM. |
| Grade API legitimately connects to DB | Protects channel, verifies endpoint | `SELECT/UPDATE` grants, tenant scope, and state guards. |
| Proxy alters DB routing | Can detect/block with proper certificate verification | Query authorization and trust store management. |
| Preview Worker compromised | Restricted egress can block DB | Do not grant excess DB/KMS credentials even if egress fails. |
| DB port exposed by ingress drift | Network baselines and alerts aid detection | DB must still reject unauthenticated/unauthorized principals. |

### 6.2. Private networks do not prevent lateral movement

If service A can call service B and B holds full DB credentials, an attacker compromising A can trick B into performing unauthorized operations (*confused deputy*). Therefore, control **both direct paths and indirect paths through high-privilege services**, rather than merely confirming A lacks direct DB connectivity.

## 7. Query Boundary: Untrusted Input Must Become Safe Statements

One classic risk when crossing the service–database boundary is **SQL injection**: caller-influenced data is concatenated into statement structure, causing the database to interpret input as syntax rather than values.

### 7.1. Anti-pattern: concatenating SQL strings from input

```python
# VULNERABLE pseudocode – for recognition only, do not deploy.
def find_grade(request):
    grade_id = request.query["grade_id"]
    sql = "SELECT * FROM grades WHERE id = '" + grade_id + "'"
    return db.execute(sql)
```

The bug lies in **how the statement is constructed**, not just whether the input "looks dangerous." When input merges into SQL structure, the DB can misinterpret intent. Filtering a few characters or hand-escaping strings does not replace parameterization.

### 7.2. Parameterized queries – separating statements and values

```python
# Illustrative pseudocode: placeholders/drivers depend on technology.
def find_grade(request, actor):
    actor = identity.verify(actor)
    tenant = identity.active_tenant(actor)

    sql = """
        SELECT id, student_id, score, status
        FROM grades
        WHERE id = :grade_id AND tenant_id = :tenant_id
    """
    rows = db.execute(
        sql,
        {"grade_id": request.path["grade_id"], "tenant_id": tenant.id},
    )
    return enforce_object_authorization(actor, rows)
```

Key advantage: **statement structure is fixed while data passes through driver-handled parameters**, and the query filters by a tenant from a trusted source. Even so, code must verify the actor has permission to **read the record**—parameterization does not fix BOLA or flawed business permissions.

### 7.3. Things parameterization does not solve automatically

- **Table/column names and sort directions** typically cannot be substituted via standard value placeholders. If supporting flexible sorting, use a server-defined **allowlist** of valid identifiers; never concatenate input directly.
- **ORMs/query builders** separate data and structure in many cases, yet raw queries, dynamic expressions, stored procedures, or API escape hatches can still introduce vulnerabilities.
- **Input validation** must verify business-appropriate types, ranges, and formats; a valid UUID can still reference an unauthorized object.
- **Stored procedures** are not automatically safe if they build dynamic SQL from unvalidated input strings.
- **DB privileges** should limit damage if an unintended query runs; `db_admin` is a high-risk choice.

### 7.4. Allowlisting sort choices

```python
# Pseudocode: SQL identifiers pulled from server-owned mappings.
SORTS = {
    "date": "created_at",
    "score": "score",
}
DIRECTIONS = {"asc": "ASC", "desc": "DESC"}

def build_grades_query(sort_input, direction_input):
    column = SORTS.get(sort_input)
    direction = DIRECTIONS.get(direction_input)
    if column is None or direction is None:
        raise BadRequest("unsupported sort")

    sql = (
        "SELECT id, score FROM grades "
        "WHERE tenant_id = :tenant_id "
        "ORDER BY " + column + " " + direction
    )
    return sql  # tenant_id is still bound as a parameter.
```

Here, concatenated SQL segments come solely from static server-owned mappings. Production systems must also handle pagination, column permissions, trusted tenant sources, row limits, and preventing unauthorized data exposure.

## 8. Tenant Boundary: Sharing a Database Does Not Mean Seeing Each Other's Data

Multi-tenant SaaS applications may use:

1. **Shared tables** with `tenant_id`.
2. **Separate schemas** per tenant.
3. **Separate databases** per tenant.
4. **Dedicated clusters** for groups needing strong isolation.

Each model carries trade-offs in isolation, operations, migrations, recovery, and cost. Most important are the **actual enforcement mechanisms and credentials**: separate databases are useless if one compromised service account has rights across every database.

### 8.1. Selecting tenant from verified sources

Anti-pattern:

```python
# VULNERABLE pseudocode.
def list_grades(request):
    tenant_id = request.query["tenant_id"]
    return db.execute(
        "SELECT * FROM grades WHERE tenant_id = :tenant",
        {"tenant": tenant_id},
    )
```

There is `WHERE tenant_id = ...`, yet the actor self-declares the tenant. This condition can lead to **cross-tenant access**.

Better approach:

```python
# Pseudocode illustrating object checks.
def list_grades(request):
    actor = verify_identity(request)
    tenant = verify_membership_and_active_tenant(actor)
    if not policy.can_list_grades(actor, tenant):
        raise Forbidden()

    rows = db.execute(
        """
        SELECT id, student_id, score
        FROM grades
        WHERE tenant_id = :tenant_id
        LIMIT :limit
        """,
        {"tenant_id": tenant.id, "limit": validated_page_size(request)},
    )
    return filter_authorized_fields(actor, rows)
```

**Still insufficient if policy requires fine-grained per-class/record permissions.** A user in tenant B is not automatically allowed to view all of B's grades. Check relationships with classes/students and filter returned fields by permission.

### 8.2. RLS – a useful data guardrail when its scope is understood

**Row-Level Security (RLS)** in some DB engines restricts returned/modified rows based on policy. Conceptual PostgreSQL example:

```sql
-- Conceptual example; review grants/owners and specific environment.
ALTER TABLE grades ENABLE ROW LEVEL SECURITY;

CREATE POLICY grade_tenant_select
ON grades
FOR SELECT
TO grade_reader
USING (
    tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

To be meaningful, the application must:

- Verify tenant from authoritative identity/permissions.
- Set tenant context consistently within **transaction scope**, preventing leakage through connection pooling.
- Use DB roles without **BYPASSRLS** or owner/superuser privileges that defeat isolation.
- Check policies for `SELECT`, `UPDATE`, `INSERT`, and `DELETE` appropriately; read conditions do not automatically govern all write paths.
- Audit privileges across reporting, jobs, stored procedures, security-definer functions, views, and migrations.
- Write tests for queries missing `tenant_id`, cross-tenant queries, failed transactions, and connection reuse.

**Important limitation:** if the application role can arbitrarily set the `app.tenant_id` session variable, a policy relying solely on that variable **cannot protect against a fully compromised service or SQL injection capable of altering session state**. It helps prevent **accidental omission of tenant filters** when the service sets context properly, whereas defending against an attacker who controls the service requires stronger boundaries—such as distinct DB identities/roles, narrower credential scopes, or risk-based data separation.

### 8.3. Connection pooling and state leaking across requests

If request A's session sets `tenant_id=A`, returns the connection to the pool, and request B borrows that connection still holding stale context, B may read out-of-scope data. Required mechanics depend on driver and database, but the principles are:

- Clear session/transaction state scoping; never let a prior request's data become the next request's default state.
- If using `SET LOCAL` or equivalents, ensure execution inside proper transactions with accurate commits/rollbacks.
- Never reuse connections with failed transactions, altered roles, or unexpected `search_path` without proper reset.
- Test **A → B → A** on the same pool/connection, including mid-flight errors, concurrent requests, and retries.
- Separate read pools, write pools, admin pools, and credentials when privilege levels differ.

### 8.4. Choose DB models by risk, not slogans

| Model | Strengths | What must be verified |
| --- | --- | --- |
| Shared tables with tenant scope | Simple operations, efficient shared infrastructure | Every query path, RLS/roles, and copies have proper controls. |
| Separate schemas | Clearer organization, can split grants | `search_path`, migrations, stored procedures, and cross-schema rights. |
| Separate databases | Easier per-tenant backup/credential scoping | Clients pick right DB; no single credential holds all DBs. |
| Separate clusters | Reduces shared failure/resource contention in some cases | Still shares IAM, CI/CD, KMS, network, and admin plane. |

## 9. DB Privileges: Enforcing Least Privilege at the Data Layer

A service may need to read and update grades; that does not mean its credentials need `CREATE ROLE`, `DROP SCHEMA`, `TRUNCATE` on every table, or access to payment data.

### 9.1. Function-scoped role grants

```sql
-- Illustrative example of intent; adjust schemas/roles to match reality.
GRANT USAGE ON SCHEMA learning TO grade_reader;
GRANT SELECT (id, tenant_id, student_id, score, status)
ON TABLE learning.grades TO grade_reader;

-- A separate write role can be limited by operation/columns:
GRANT USAGE ON SCHEMA learning TO grade_writer;
GRANT SELECT (id, tenant_id, status, version)
ON TABLE learning.grades TO grade_writer;
GRANT UPDATE (score, version)
ON TABLE learning.grades TO grade_writer;
```

**Warning:** Illustrative SQL does not guarantee a complete policy. Column-level `UPDATE` does not ensure the actor may edit **the right row, tenant, or state**; RLS/guards and workflow checks are required. In PostgreSQL, additional grants, sequences, triggers, functions, ownership, or policies may govern effective permissions.

### 9.2. Privileges aligned with actual business paths

| Flow | Requirement | Illustrative DB privilege |
| --- | --- | --- |
| Read grades API | Read grades belonging to actor's permissions | Read role + scoping + API AuthZ. |
| Edit draft grades API | Update when status open and assigned | Write role limited to tables/columns + conditional update. |
| Report export worker | Read-only export dataset for scoped job | Dedicated read-only role, cannot update/publish. |
| Notification Worker | Read minimal metadata to send email | View or limited API, often needs no direct Grade DB access. |
| Preview Worker | Convert user-uploaded files | Needs no Grade DB permissions. |
| Schema migration | Alter DB structure | Dedicated role, approved, used only in controlled pipeline. |
| Backup/recovery | Backup and restore | Dedicated role and recovery workflow, never granted loosely to APIs. |

### 9.3. Stored procedures and `SECURITY DEFINER`

A stored procedure can execute with the privileges of its owner rather than the caller, depending on the DB and definition. This is useful for exposing controlled operations, yet it also becomes a **privilege escalation** path if the procedure accepts untrusted parameters, uses dynamic SQL, or has an unsafe `search_path`.

Review `EXECUTE` grants, owners, data scope, validation, execution time, and audits. Never assume "moving logic into a stored procedure" automatically solves AuthZ.

## 10. Transactions and TOCTOU: Conditions Must Still Hold at Write Time

**Time of Check to Time of Use (TOCTOU)** arises when a condition is checked yet changes before use. For databases, risks typically appear in operations like:

- Checking update rights from the API and waiting before writing.
- Reading `status=OPEN` while another transaction locks the grading period.
- Checking approval for an old revision while a worker executes a new payload.
- Transferring owner/tenant concurrently with a read or export request.
- Retrying repeatedly and creating multiple side effects.

### 10.1. Race diagram

```mermaid
sequenceDiagram
    participant T as Teacher
    participant API as Grade API
    participant DB as Database
    participant ADM as Admin

    T->>API: Update score, expected_version=7
    API->>DB: Read grade status OPEN, version 7
    DB-->>API: OPEN / 7
    ADM->>DB: Lock grade => CLOSED / 8
    API->>DB: Attempt update for version 7
    DB-->>API: Reject due to version/status guard
    API-->>T: Conflict / denied
```

If the API checks `OPEN` only when the user opens the page, or prior to writing without proper consistency mechanisms, state can shift in the gap.

### 10.2. Conditional write

```sql
-- Assumes actor and update permissions were checked at business layer.
UPDATE learning.grades
SET score = :new_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :tenant_id
  AND status = 'OPEN'
  AND version = :expected_version;
```

The application inspects **the affected row count**: if 0, it must not assume the write succeeded; return an error or re-evaluate state. `tenant_id` must come from verified identity, never client self-declaration.

Important limitation: a conditional query on the grades row does not guarantee **assignment relationships or policies in other DBs/services** did not change concurrently. For high risk, apply transaction isolation, locks/versions on related relationships, fencing tokens, snapshot/approval bindings, or cross-system consistency designs. A single `UPDATE` cannot guarantee atomicity across multiple services.

### 10.3. Transactions must align with the trust model

- Check business rules when full context is available and bind checked state to the data being written.
- Consider DB isolation levels, locking, optimistic concurrency, and retry semantics per task.
- Avoid unnecessarily long multi-minute transactions or holding locks across external network calls where avoidable.
- For side effects outside the DB, define commit points and retry/compensation handling.
- On transaction errors, roll back safely—never report false success or emit events already treated as committed.
- Log enough diagnostic detail without recording private payloads or credentials.

## 11. Asynchronous Paths: Workers Must Not Borrow API Privileges Indefinitely

An API job creation at 09:00 may be permitted, yet by 10:00 permissions may be revoked or the resource may change owner. A **job message** does not carry perpetual authority.

```mermaid
flowchart LR
    USER["Teacher request"]
    API["Export API: authN/AuthZ"]
    JOB[("Job store: actor, action, tenant, scope, revision")]
    QUEUE[("Queue")]
    W["Export Worker: workload authN + job AuthZ"]
    DB[("Grade DB: read-only scoped role")]
    OUT[("Private export")]
    AUD[("Audit")]

    USER --> API --> JOB --> QUEUE --> W
    W -->|"Validate job + scope"| JOB
    W -->|"Scoped SELECT"| DB
    W --> OUT
    API -.-> AUD
    W -.-> AUD
```

A solid design determines:

1. Who may create jobs and what data is allowed inside a job?
2. Does the message carry a `job_id` reference or unnecessary full sensitive payloads?
3. How does the worker authenticate its own identity and constrain DB privileges?
4. Before querying, does the worker read the trusted job store and verify tenant, action, revision, state, and expiration?
5. When jobs are canceled, permissions revoked, or data versions change, what happens to queued and running jobs?
6. Are there idempotency, duplicate-message handling, and retry caps to prevent repeated queries/side effects?
7. Are exported files stored privately with download authorization, lifetimes, and proper lifecycles?

**Not every running job must abort immediately when a requester's permission changes**; workflows may authorize executing an approved snapshot with independent validity. Yet authorization semantics must be explicit, and self-declared `approved=true` messages must never be sole evidence.

## 12. Caches, Replicas, Search, and Copies: The Database Boundary Is Not Only the Primary

If APIs bypass the primary to read via Redis, CDNs, read replicas, search indexes, or data warehouses, those paths **require the same security objectives**.

### 12.1. Cached results must not bypass permissions

An anti-pattern:

```python
# VULNERABLE pseudocode: cache ignores tenant/permissions.
def cached_grade(request, grade_id):
    key = f"grade:{grade_id}"
    value = cache.get(key)
    if value is not None:
        return value
    return query_and_cache_grade(grade_id)
```

User A having viewed a grade does not mean user B may view the cached result. Enforce AuthZ at the response point, use properly scoped cache keys, cache variants by field-level permission, or avoid caching personal responses when hard to guarantee.

### 12.2. Read replicas and replication lag

When permissions or state change on the primary while a read replica still holds stale data, a replica-based decision may **fail to reflect current state**. Depending on risk:

- For non-sensitive or public data, documented eventual consistency may be acceptable.
- For revoking sensitive permissions or blocking actions, use evaluation sources/processes with appropriate consistency.
- If using authorization caches or replicas, state acceptable **revocation lag**, invalidation/versioning strategies, and unguaranteed fallback behavior.
- Never promise instant revocation if reads rely solely on lagging replicas without cross-checks.

### 12.3. Backups, restores, and search indexes

Data protected on the primary can still leak through:

- Backup buckets with broad read access or non-expiring exports.
- Production snapshots restored to staging with weaker credential protections.
- Search indexes/query APIs missing tenant filters.
- Job archives, dead-letter queues, logs, and traces storing raw PII.
- Replica/reporting roles holding all-schema rights handed out too broadly.

A security review must catalog copies, **who can access/decrypt/delete them**, retention, restore procedures, and audits. In particular, protect backups against deletion by business services when broad data-loss prevention is an objective.

## 13. Database Admin, Migrations, and the Control Plane Are a Separate Boundary

Applications typically use DBs to serve requests; migrations/ops may alter schemas, grants, or broad datasets. **These are two different purposes and privilege levels**, so do not share one credential by default.

### 13.1. Operations requiring special privileges

- Adding/altering schemas, indexes, policies, and constraints.
- Modifying DB roles, owners, or authentication methods.
- Bulk data corrections, backfills, reindexing.
- Backup/restore, replica promotion, encryption key rotation.
- Lifecycle data deletion or incident remediation.
- Disabling a guardrail during an emergency.

All of these can affect **multiple services/tenants simultaneously**. Apply fine-grained permissions, time-bounded privileges where appropriate, approvals, audits, runbooks, and rollback/recovery capabilities.

### 13.2. Never grant migration privileges to runtime

If `grade-api-prod` runs with an account holding `ALTER TABLE` and schema-wide `DROP`, a single API bug can break or alter data boundaries. Separate:

- **Runtime identity:** business-scoped reads/writes.
- **Migration identity:** schema changes within approved scope/windows.
- **Backup identity:** authorized backup/restore tasks.
- **Admin emergency identity:** conditional elevated rights with audit and post-review.

Schema changes may need backward compatibility so co-running service versions do not break; use phased migrations and verified rollouts.

### 13.3. Shared control plane and separation of duties

A CI/CD runner able to alter IAM, database grants, and KMS keys across all environments carries a **massive blast radius**. Splitting DBs into many instances does not reduce risk if that runner can reach all of them. Control proposer/approver/executor privileges according to sensitivity and maintain separate conditional break-glass paths.

## 14. Connection Errors, Timeouts, and Failing Securely

Databases can become unresponsive, time out, return transaction errors, fail over, or produce partial results. Applications must distinguish **unable to verify** from **permitted**.

| Scenario | Safe behavior | Risky behavior |
| --- | --- | --- |
| Unable to verify user/tenant | Return no private data | Trust client-sent `tenant_id`. |
| Policy/entitlement store timeout | Block sensitive operation lacking valid ALLOW | `allow_on_error` or unbounded ALLOW cache. |
| DB permission query fails | Deny/mark unavailable per function | Assume "permission not found" means `ALLOW`. |
| Write transaction rolls back | Return failure, never report write succeeded | Emit events or create export files treating write as committed. |
| Read replica lag after role revocation | Honor committed freshness/validity mechanism | Use stale rights while promising "instant revocation." |
| DB connection pool exhausted | Shed load, time out, fail gracefully | Skip AuthZ/DB grants to reduce latency. |
| KMS/DB TLS failure | Halt sensitive operations when keys/channels unprotected | Disable TLS verification or serve plaintext fallback. |
| Audit sink failure | Enforce risk-based policy and approved durable buffering if needed | Claim audited when no evidence was recorded. |

### 14.1. Retries and idempotency

Retries help recover from transient failures, yet risk **duplicate execution** if the client does not know whether the previous transaction committed. For operations with side effects, use idempotency keys, version preconditions, transactions/constraints, and proper reconciliation.

Never infinitely retry logic errors or deadlocks; apply retry caps, backoff, and retry-storm detection. If policies or permission data change between retries, decisions used on subsequent attempts must still be valid.

### 14.2. Never leak DB details in error messages

Errors returned to clients must not contain connection strings, sensitive SQL text, internal schema info, tokens, or other users' row data. Internal logs still need sufficient diagnostics, yet must be protected and minimize personal data/secrets.

**Never rely on generic error messages as an authorization control**: even if clients cannot see SQL, queries and permissions must still be enforced.

## 15. Availability and Resource Limits at the DB Boundary

A multi-tenant service may have accurate AuthZ yet still let one tenant or worker **exhaust connections, locks, CPU, or disk I/O** on a shared DB. That is a cross-boundary availability impact.

### 15.1. Controls to consider

| Risk source | Control | Metric |
| --- | --- | --- |
| Oversized or leaked connection pools | Service-level pool limits/timeouts, leak checks | Active/idle/waiting connections, queue wait. |
| Slow queries | Indexes, query limits, statement timeouts, pagination | p95/p99 query latency, long-running queries. |
| Large queries/exports | Batch sizes, row limits, quotas, job offloading | Bytes/rows per request, export job backlog. |
| Single tenant generating heavy load | Scoped rate/concurrency quotas and fair scheduling | Per-tenant errors/latency, throttling. |
| Lock contention | Appropriately short transactions, lock ordering, concurrency guards | Lock wait, deadlock count, p95 update time. |
| Retry storms on DB errors | Retry budgets, backoff, circuit breakers with fail-secure semantics | Retry rate, in-flight requests, downstream saturation. |
| Data/backup storage full | Storage quotas, lifecycle, monitoring, and capacity planning | Free space, growth rate, restore readiness. |

### 15.2. Never turn circuit breakers into bypasses

Circuit breakers can pause DB calls when dependencies fail. For **public** data reads, appropriate fallbacks may exist if data remains public and in-scope. For operations depending on authorization or state, **never substitute `ALLOW` for a DB failure** or send unchecked commands elsewhere.

### 15.3. Document shared failure modes

Even when the API and Export Worker use separate connection pools, they may still share a database cluster, KMS, DNS, network, and control plane. One bad deployment or DB outage can impact both. State **isolation limitations** and recovery plans rather than claiming "two pools = two independent domains."

## 16. Case Study: Multi-Tenant Grade Service and Report Export Worker

### 16.1. Initial architecture

The platform serves School A and School B. `Grade Service` exposes APIs to read/edit grades; `Report Worker` exports CSVs on demand. Both use `db_admin` on the same database. `GET /grades/{id}` reads directly by ID without verifying tenant. The API also exposes `/internal/grades/bulk-export` taking `tenant_id` from the body and trusting "only the private subnet calls it."

A connection in the pool also stores tenant context in a session variable without resetting properly when requests finish. When export jobs hit the queue, the worker trusts `approved=true` in the payload without checking job records or current state. A DB read replica is queried to check shared permissions yet can lag after revocation.

**Problems span multiple layers, not just the database:**

- BOLA/cross-tenant due to missing resource authorization.
- Abusing network locality in place of authentication/authorization.
- Broad DB credentials letting a single compromised service read/modify multiple tenants.
- Connection reuse leaking previous request state.
- Queue messages treated as permission proof.
- Read replica lag producing stale authorization decisions.
- Bulk export can create out-of-scope data files even if the primary API has solid checks.

### 16.2. Design with clear boundaries

```mermaid
flowchart TD
    U["Teacher / authenticated user"]
    API["Grade API: AuthN + object PEP"]
    REL["Enrollment / role / policy"]
    JOB[("Export Job Store")]
    Q[("Export Queue")]
    WORK["Export Worker: scoped DB identity"]
    POOL["DB pool: transaction context"]
    DB[("Grade DB: grants / RLS if applicable")]
    FILE[("Private Export Storage")]
    AUD[("Audit")]

    U --> API
    API --> REL
    API -->|"Authorized query"| POOL
    POOL --> DB
    API -->|"Create authorized job"| JOB
    JOB --> Q
    Q --> WORK
    WORK -->|"Validate job/state"| JOB
    WORK -->|"Scoped read"| DB
    WORK --> FILE
    API -.-> AUD
    WORK -.-> AUD
```

**Security objectives applied to both paths:**

> `OBJ-GRADE-READ`: A user may only read grades belonging to classes/tenants the actor is currently authorized for, whether queries go via API, cache, worker, or export paths. Tenants must be verified from trusted identity/relationships and queries scoped accordingly.

> `OBJ-GRADE-EXPORT`: All exports rely on valid job records with verified action/scope/tenant, revision, and permissions; only authorized workers read scoped data; output files are not public by default.

> `OBJ-GRADE-UPDATE`: Grades may only be updated when the actor holds grading rights and state/version permits; DB updates must retain checked conditions through the write point.

### 16.3. Reference grade-reading flow

```python
# Reference pseudocode, not production code.
def get_grade(request, grade_id):
    actor = identity.verify(request)
    tenant = identity.verify_active_tenant(actor)

    grade = repository.get_scoped(
        grade_id=grade_id,
        tenant_id=tenant.id,
    )
    if grade is None:
        raise NotFound()

    decision = policy.authorize(
        subject=actor,
        action="grade:read",
        resource=grade,
        context={"tenant": tenant.id},
    )
    if decision != "ALLOW":
        raise Forbidden()

    return serializer.fields_allowed_for(actor, grade)
```

**`grade_api_reader` DB rights allow only needed queries**; never grant `DROP` or access to arbitrary schemas/secrets. If using RLS with tenant context, design security semantics properly and never rely on it against a compromised service capable of arbitrarily switching context.

### 16.4. Safer grade-updating flow

- Actor and class/tenant permissions verified at the service.
- Domain checks `OPEN` state, revision, and approval conditions if any.
- Write via transaction/conditional update at the database.
- If conditions change or policy cannot be verified, **zero writes succeed**.
- Audit records actor, action, resource, decision, and outcome as needed; never log full grades, tokens, or secrets.
- Export/worker/admin paths enforce equivalent permissions and state guards.

### 16.5. Clarifications when finalizing architecture

You may choose **shared database + RLS + workload identities** or tenant-dedicated databases; there is no single right answer. Reviewers need to see:

1. Evidence every path enforces tenant/action/resource.
2. Actual effective privileges of every DB role and principals able to grant/alter roles.
3. Connection pool reuse and transaction failure tests.
4. Plans for stale reads, permission revocation, and consistency.
5. Recovery, backups, audits, and blast-radius limits.
6. Accepted latency/SLO and operational costs.

## 17. Testing the Service–Database Boundary

Test suites should include **authorized users, unauthorized users, low-privilege service identities, admins, changing states, and asynchronous access paths**. Checking only HTTP responses is insufficient; verify final data, events, outputs, and audits.

### 17.1. Test matrix

| ID | Scenario in controlled environment | Expected outcome |
| --- | --- | --- |
| `DBB-01` | Teacher in class L reads grades in their class | Returns allowed fields, audited per policy. |
| `DBB-02` | User A knows exact `grade_id` of tenant B | No B data leaked; denied per 403/404 semantics. |
| `DBB-03` | Client A self-declares `tenant_id=B` in body/query | Service does not treat claim as permission evidence. |
| `DBB-04` | Read-only user attempts to update grades | API and/or DB grants block; grades unchanged. |
| `DBB-05` | Preview Worker uses its credentials to access Grade DB | Cannot connect / lacks read/write privileges per design. |
| `DBB-06` | Report Worker tries updating grades table | Read-only DB role or related guard rejects. |
| `DBB-07` | Input contains special characters and SQL-like syntax | Parameterized query treats input as data, preserves query structure. |
| `DBB-08` | Sort parameter contains non-allowlisted column name | Rejected, not concatenated into query. |
| `DBB-09` | Query omits tenant filter in test path with proper RLS | No cross-tenant reads when context and role are configured properly. |
| `DBB-10` | RLS/DB role accidentally granted owner/bypass rights | Pre-production test/review catches it; rejects false confidence. |
| `DBB-11` | Connection processes A then B then A | No leaked tenant/role/search_path state; each request properly scoped. |
| `DBB-12` | Transaction A errors then connection is reused | Proper rollback/reset; B never inherits A's session state. |
| `DBB-13` | Resource changes owner/tenant after client opens UI | Backend checks current conditions, not stale UI state. |
| `DBB-14` | Grading period moves from OPEN to CLOSED before write | Conditional write or guard prevents editing after lock. |
| `DBB-15` | Approval for revision 2, executor receives revision 3 | Old approval cannot write/export new content. |
| `DBB-16` | Job carries `approved=true` yet Job Store lacks approval | Worker does not read/export sensitive data. |
| `DBB-17` | Queue delivers duplicate events / worker retries | No excess side effects; idempotent handling. |
| `DBB-18` | Service uses cache containing tenant A data for request B | B never receives A's data even on cache hit. |
| `DBB-19` | Read replica lags after permission revocation | Authorization obeys stated freshness/revocation objective. |
| `DBB-20` | PDP/permission DB times out; sensitive op needs fresh decision | Fails securely, zero `allow_on_error`. |
| `DBB-21` | DB TLS peer verification fails or certificate expired | Sensitive connection does not disable checks or fall back to plaintext. |
| `DBB-22` | Migration runner tries using runtime credentials to alter schema | Rejected by DB grants; migration requires separate principal. |
| `DBB-23` | Backup/analytics role attempts reading out-of-scope data | Data privileges and procedures reject. |
| `DBB-24` | One tenant floods queries/exports saturating connection pool | Quotas/timeouts protect other domains' SLOs in load tests. |
| `DBB-25` | Legitimate private data read after system recovery | Feature functions with right permissions, not permanently blocked. |
| `DBB-26` | DB returns error naming tables/SQL/credentials in diagnostics | Client receives no secrets/sensitive details; logs protected. |

### 17.2. An integration test for cross-tenant access

```python
# Test pseudocode; adapt to product test harness.
def test_grade_id_does_not_cross_tenant(app):
    owner = app.identity(user="teacher-A", tenant="A")
    outsider = app.identity(user="teacher-B", tenant="B")
    grade = app.fixtures.private_grade(owner=owner)

    ok = app.api.as_user(owner).get(f"/grades/{grade.id}")
    assert ok.status == 200

    denied = app.api.as_user(outsider).get(f"/grades/{grade.id}")
    assert denied.status in (403, 404)
    assert grade.private_content not in denied.body

    assert app.database.authoritative_grade(grade.id).tenant == "A"
    assert app.audit.has_no_unauthorized_success(outsider, grade.id)
```

Testing solely from the UI easily misses REST, export, or worker paths. Use direct clients in test environments, verify **user permissions and DB roles**, and re-run whenever new endpoints are added.

### 17.3. Checking side effects and leaked information

When an API returns `403` or `409`, verify:

- DB records, `version`, and state before/after.
- No invalid events in queues/outbox.
- No reports or object storage files containing out-of-scope data.
- No unauthorized KMS/decrypt calls.
- No data leaked via logs, traces, error details, or metric labels.
- Retries, delayed workers, and replicas do not expose unauthorized data.

An error response **does not guarantee the database went unchanged** if writes or event emissions occurred prior to permission checks.

## 18. Pre-Deployment Service–Database Boundary Review Process

### Step 1. Define assets and security objectives

Record sensitive data, tenants, admin functions, backup scope, edit/delete rights, states, and consequences of service credential leaks or policy flaws.

### Step 2. Draw a DFD covering all entry paths

Include public APIs, admin/internal APIs, crons, queues, workers, batches, ORMs, DB pools, replicas, caches, search, analytics, backups, KMS, and CI/CD. Identify callers, trust boundaries, and where data is copied.

### Step 3. Inspect identities and tenant/role sources

Distinguish end-user identity, workload identity, and database roles. Never trust client-declared headers, IDs, or roles; specify who can issue tokens, alter grants, and select tenant context.

### Step 4. Design the query boundary

Parameterized values; allowlists for dynamic SQL identifiers/ordering; input validation; avoid arbitrary raw SQL concatenation; enforce domain object authorization and tenant scoping across read/write/export paths.

### Step 5. Enforce least privilege at DB and infrastructure

Separate read/write/export/migration/backup roles; task-sized grants; network and proper TLS peer validation; secret lifecycles; evaluate RLS, owners, and DB bypass paths.

### Step 6. Examine transactions, caches, and replication

Check races/TOCTOU, isolation levels, conditional updates, state/revision bindings, connection pool resets, decision cache TTLs, stale replicas, and revocation requirements.

### Step 7. Evaluate auxiliary side-effect paths

Workers/jobs, stored procedures, triggers, admin tools, report builders, direct DB access, and migrations need equivalent security objectives or controlled exception workflows; never hide bypass paths under "internal."

### Step 8. Define fail-secure and availability behaviors

Timeouts, retries, pool exhaustion, DB failovers, PDP/KMS errors, and audit unavailability must have defined outcomes. Classify public vs. sensitive functions; never drop authorization to boost availability.

### Step 9. Write tests and measure outcomes

Positive, negative, concurrency, failover, multi-replica, credential revocation, malformed query, and cache/log/backup leak tests. Measure final state and SLOs, not just HTTP status codes.

### Step 10. Assess residual risks and hand over to operations

Document owners, grant policies, trust boundary diagrams, rotation/revocation steps, restore procedures, drift alerts, runbooks, and re-review triggers when adding tenants, tables, workers, or permissions.

## 19. Common Anti-Patterns

**"The database is in a VPC so one shared password is fine."** VPCs limit reachability yet do not distinguish business roles or blast radius if a service is compromised. Use function-scoped identities and permissions.

**"The API checked login so querying any ID is safe."** Login only verifies who is calling; object permissions, tenants, and state still require checks.

**"We use an ORM so SQL injection is impossible."** ORMs parameterize many cases, yet raw queries and dynamic identifiers can still fail. SQL injection also differs from BOLA.

**"We have RLS so we don't need business AuthZ."** RLS often lacks visibility into full approval workflows, business state, or external data copies. RLS relying on app-set tenant variables also depends on trusting the app/role.

**"Having `WHERE tenant_id` is enough."** If the tenant comes from client-sent bodies without membership checks, it remains unauthorized access.

**"Connection pools are purely performance infrastructure."** Pools hold state/transactions and can leak context across requests. They belong in security reviews whenever session-dependent authorization exists.

**"Admin DB roles avoid permission errors."** Broad privileges widen blast radius when a service leaks credentials or queries are abused.

**"Checking right before sending the query is enough."** If state or permissions can change before commit, transactions/conditional writes/versions may be needed. Never ignore TOCTOU.

**"Workers pull messages from internal queues so they are allowed."** Messages need trusted sources, jobs, scopes, and states; queues do not replace identity/authorization.

**"DB encryption means private data is safe."** Services holding decryption rights can still return plaintext to the wrong user; AuthZ is needed across all copies too.

**"Read replicas are unrelated to security."** Replica lag can serve stale permissions; analytics and backups can be major leak paths.

**"On DB error, serve stale cache and allow to avoid disruption."** If caches lack scope or expired, that fallback grants out-of-policy access. Fail securely per feature.

## 20. Practice Exercise: Auditing a Learning Platform's Boundary

A system has `Learning Gateway`, `Grade API`, `Grade DB`, `Report Worker`, `Read Replica`, `Redis Cache`, `Audit Pipeline`, and `Migration Runner`. Data belongs to tenants A and B. Current design:

1. Grade API and Report Worker share `db_admin`, able to read/edit all tables.
2. Grade queries use `WHERE tenant_id = :tenant_id`, yet `tenant_id` comes straight from the request.
3. Redis caches responses by `grade_id` without re-checking permissions on cache hits.
4. The connection pool persists the `current_tenant` session variable across requests.
5. `/internal/export` trusts private IPs and `approved=true` in the body.
6. The Read Replica checks shared permissions that were just revoked, with no lag bounds or primary cross-checks.
7. Grade API carries schema migration credentials inside its container image.
8. Audit Pipeline logs raw SQL query parameters including personal information.
9. On Policy Service timeout, the API uses `ALLOW` from an unbounded cache.
10. Report Worker can delete the entire backup bucket.

### Requirements

1. Identify at least **eight trust-boundary violations** or unverified assumptions; record source domain, target domain, and consequences.
2. Write three security objectives: cross-tenant privacy, grade update integrity, and DB credential scope upon worker compromise.
3. Design the **user identity → service policy → DB role/transaction** boundary and distinguish each layer's responsibilities.
4. Propose a valid export flow diagram showing job records, scope/tenant, worker identity, and DB read roles.
5. Explain how to fix Redis keys/authorization, DB connection pool state, replica lag, and PDP failures.
6. Write three negative tests, one failure test, one concurrency test, one credential revocation test, and one positive test; verify side effects too.
7. Select at least four metrics demonstrating the new design is both secure and operable.

### Solution hints

| Issue | Appropriate action | Verification evidence |
| --- | --- | --- |
| Shared `db_admin` | Split DB roles: read/write/export/migration/backup; least-privilege grants | Preview/Report Worker cannot alter schemas or grades outside duties. |
| Tenant from request | Verify actor/tenant from identity and relationships; resource AuthZ | User A knowing B's ID still cannot read/edit B. |
| Unscoped Redis keys | Check permissions before returning; keys/variants include tenant/action/version or skip caching private responses | Cache hits never return another tenant's data. |
| Stale connection state | Transaction-scoped context, proper reset/rollback | A→B→A sharing pool leaks no data. |
| Internal export trusting IP/flag | Workload authN/AuthZ and authorized job records | Spoofed headers/bodies create no exports. |
| Replica lag | Freshness/revocation objective, use sources with appropriate consistency | Post-revocation window does not exceed commitment. |
| Migration creds in API | Dedicated identity and secret, used only during controlled deploys | Runtime cannot alter schemas or grants. |
| Raw SQL params in logs | Minimal logs; telemetry access controls and retention | No unneeded PII/secrets in traces. |
| PDP fail-open | `ERROR` never turns into `ALLOW` | Timeouts create no unauthorized actions. |
| Worker deleting backups | Separate Storage/IAM roles, backup protection | Worker cannot delete backups. |

**Sample security objectives:**

- `OBJ-A`: Users or workloads in tenant A cannot read/modify B's private data via API, cache, DB, export, or copies, even when knowing valid IDs.
- `OBJ-B`: Every grade update requires valid subject/action/resource permissions and active state/version preconditions at the write point.
- `OBJ-C`: When Report Worker is compromised within its identity scope, the principal cannot edit grades, alter schemas, read admin secrets, or delete backups.

**Minimum test suite:** user A requests grade B; worker tries `UPDATE` using read-role; caller spoofs `approved=true` on internal export; PDP timeout; grading period closes between check and commit; revoke worker credential and attempt new request; authorized user reads own grade. Additional tests should cover cache hits, connection reuse, and replica lag.

**Metrics:** count of overly broad DB grants, cross-tenant test pass rate, DB/PDP errors/timeouts, revocation lag, p95/p99 query and connection pool saturation, backup restore readiness. Metrics should be segmented by workload/tenant/access path without placing personal data into labels.

## 21. Review Checklist: "Boundary Between Service and Database"

- [ ] Assets, security objectives, principals, and consequences of service/DB credential leaks are documented.
- [ ] DFD covers public APIs, internal RPCs, queues/workers, direct DB, caches, replicas, analytics, backups, migrations, and admin paths.
- [ ] End-user identity, workload identity, and database roles are distinguished; self-declared headers/bodies are never trusted.
- [ ] Every service/worker holds least-privilege DB permissions; read/write/export/migration/backup avoid shared superusers unless justified.
- [ ] Connection channels are network-restricted, DB peers/TLS properly verified, and secret/credential lifecycles managed.
- [ ] Queries use parameterization for values, allowlists for dynamic identifiers, type/range validation, and avoid arbitrary raw SQL.
- [ ] API/domain enforces AuthZ by subject, action, resource, tenant, and state; a valid object ID never grants permission alone.
- [ ] Tenant context comes from trusted sources; queries/views/RLS/DB roles are tested across both read and write paths.
- [ ] If using RLS, owners/BYPASSRLS, tenant variable sources, risks of app context switching, and stored procedure rights are understood.
- [ ] Connection pools, transaction/session variables, `search_path`, roles, and rollbacks do not leak across requests/tenants.
- [ ] Sensitive updates carry state/version guards at commit time, addressing TOCTOU and retries/idempotency.
- [ ] Caches, search, read replicas, exports, analytics, and backups expose no out-of-scope data or stale permissions.
- [ ] Queues/workers verify identity, job records, tenant, approvals, revisions, and lifetimes before reading/writing DB.
- [ ] Runtime holds no migration/admin credentials; schema/privilege changes require review, SoD/audit, and recovery procedures.
- [ ] PDP/DB/KMS/TLS failures do not skip AuthZ, fall back to plaintext, or record false successes.
- [ ] DB pools/quotas, query timeouts, retry budgets, and bulkheads are measured to limit noisy neighbors and cascading failures.
- [ ] Audits/logs/traces contain no tokens, credentials, sensitive SQL parameters, or unnecessary PII.
- [ ] Positive, negative, failure, concurrency, and revocation tests cover every path with significant side effects.
- [ ] Final data and emitted events are checked, not just HTTP statuses; policies/roles have owners and drift alerts.
- [ ] Residual risks of shared DB clusters, IdP, KMS, CI/CD, and control planes are recorded prior to release.

**Conclusion:** The boundary between service and database is where **application identity, business permissions, and infrastructure privileges meet**. Sound design does not rest solely on a private subnet, a JWT, or an ORM; it demands safely constructed queries, least-privilege principals, verified tenants and objects, state/transactions bound through the write point, plus protections for caches, workers, replicas, and backups. When one layer fails or a service is compromised, additional boundaries must contain the blast radius and let the team verify architectural security prior to deployment.

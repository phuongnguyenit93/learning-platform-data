# Process and Database Account Permissions

> **Chapter:** Least privilege  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Goal:** Apply least privilege when designing permissions for application processes and database accounts; identify trust boundaries, minimize attack surface, combine secure defaults, defense in depth, and fail-secure error handling **before deployment**.

## 1. Why Must Permissions Be Evaluated at Both Layers?

A service may check user permissions thoroughly yet still cause severe impact if its processing code is exploited and the process runs with OS administrator privileges, or if the service's database account can read/delete all tables. A flaw in one place then turns into the ability to perform many actions outside design intent.

**The principle of least privilege (PoLP)** requires each subject to be granted only **the permissions genuinely needed to complete authorized work**, on the right resources, under the right conditions, and for the required duration. In this lesson, two subjects are especially important:

- **Process:** a running program with an OS identity and a specific set of permissions over files, devices, networking, system resources, container mechanisms, and secrets.
- **Database account:** the identity a process uses to connect to the DBMS; its account or roles determine whether and at what level it may connect, use schemas, read/write tables, invoke functions, alter structure, or administer data.

Permissions at the two layers are **distinct and complementary**. Running an application under a non-root OS user does not automatically make its DB account low-privilege. A DB account with read access to one table does not stop a process from reading other secrets on the machine if OS permissions are overly broad.

**After this lesson, learners will be able to:**

1. Distinguish end-user identity, process identity, service identity, and database account.
2. Build permission matrices along **subject – action – resource – condition – duration**.
3. Explain why processes should not run with admin privileges and DB accounts should not use owner/superuser privileges for routine business operations.
4. Design separated permissions across APIs, workers, reporting, schema migrations, and emergency administrative actions.
5. Analyze the impact when a process or DB credential is compromised; propose blast-radius limits and verification methods.

## 2. Trust Boundaries and Identities to Distinguish

Suppose a sales application receives requests via an API, stores orders in a database, has a worker generating invoices, and runs a deployment task that alters schemas.

```mermaid
flowchart LR
    U["End User"] -->|"Token/request"| A["Orders API process"]
    A -->|"Account orders_api"| DB[("Orders database")]
    W["Invoice worker process"] -->|"Account invoice_worker"| DB
    R["Reporting process"] -->|"Account report_reader"| DB
    M["Migration job"] -->|"Account schema_migrator"| DB
    A -. "Runs with separate OS identity" .-> OS["OS / container runtime"]
    W -. "Runs with separate OS identity" .-> OS
    R -. "Runs with separate OS identity" .-> OS
```

The diagram shows at least four boundaries:

1. **User → Orders API:** authenticate the caller and verify which specific orders they have permission on. A user token is not equivalent to a DB account.
2. **Orders API → OS/container:** which files, secrets, sockets, networks, and resources the process may access.
3. **Process → database:** which statements and operations the DB identity may run on which objects.
4. **Different job roles → DB:** reporting, business updates, invoice generation, and migrations require different privilege levels; do not share an account just because they access the same DB.

Never assume the internal network or container is an absolute trust zone. A vulnerability in an API, library, worker, or deployment flow can cause commands to execute with the **effective permissions of the process** and the DB credentials that process uses.

## 3. Principles for Designing a Minimal Permission Set

When granting permissions, specify these dimensions:

| Dimension | Question | Example |
|---|---|---|
| **Subject** | Which process, service account, DB role, or operator needs the permission? | `orders-api`, `invoice-worker`, `report-job` |
| **Resource** | Which objects must be operated on? | `sales.orders` table, an invoice bucket, `/tmp` directory |
| **Action** | Read, create, update, delete, execute functions, or alter structure? | `SELECT`, `UPDATE(status)`, write temp files |
| **Scope** | Which tenant, record subset, columns, path prefix, or namespace? | Only orders of the verified tenant |
| **Condition** | Which user permissions, business state, or trusted source are required? | Only transition `PENDING → PAID` after payment verification |
| **Time** | Is standing permission needed or only for a single run? | Migration activated within deployment window |
| **Revocation and observability** | Who can revoke, and how is anomalous usage detected? | Rotate credentials, audit schema changes, alert on broad queries |

A permission is **minimal** only when tied to a task justification with scope examined. For instance, `SELECT` on a table holding all tenants' data, though "read-only", can still be overly broad for a worker that only needs to read orders currently being processed.

### Effective permissions differ from declared permissions

Effective permissions can come from many places: OS groups, file permissions, Linux capabilities, inherited DB roles, `PUBLIC` privileges, object ownership, RLS policies, platform service accounts, tokens mounted into containers, and leftover credentials from other tasks.

Therefore, evaluate **actual usable permissions**, including through role memberships, accessible secrets, and calls to higher-privileged services—not just by reading one `runAsNonRoot: true` line or one `GRANT SELECT` statement.

## 4. Designing Process Permissions

### 4.1. Run under dedicated identities, avoid admin rights

Routine application processes do not need to run as root/Administrator. Running under a dedicated identity limits the ability to alter system files, install services, change networking, or read other processes' data. In multi-service systems, consider **one OS identity or appropriate sandbox per service**, avoiding a single user owning all files and secrets.

For example, a process reading HTTP requests and writing temp files might need:

- Read access to code/binaries and authorized configuration files.
- Write access to a dedicated temp or state directory, with appropriate quotas/limits.
- Network connections to the DB and permitted dependencies.
- Access to a credential used strictly by that service.

This process **does not need** the ability to overwrite its own executable, read another service's secrets, mount host filesystems, load kernel modules, control the container runtime, or reconfigure the entire firewall.

**Design rule:** Separate *read* resources from *write* resources. Code and config paths can be read-only; temp data directories are writable within a narrow scope. When filesystem writes are unneeded, deploy with a read-only root filesystem and create dedicated writable mounts.

### 4.2. Restricting OS permissions, capabilities, and resources

Common mechanisms (platform-dependent) include:

| Mechanism | Goal | What to Verify |
|---|---|---|
| **Dedicated OS user/group** | Separate file and process access | Service cannot read secrets/directories of other services |
| **File/ACL permissions** | Grant read/write strictly by path and principal | No write access to code directories or security configs |
| **Linux capabilities** | Split up certain root privileges | Drop unneeded capabilities; never grant `SYS_ADMIN` just to bypass errors |
| **No-new-privileges** | Prevent programs from gaining new privileges via exec | Process cannot escalate through blocked privilege-inheritance mechanisms |
| **seccomp/LSM** | Narrow allowed system calls or OS behaviors | Policy supports functionality while blocking unneeded operations |
| **Namespaces/container sandbox** | Isolate processes, filesystems, and resources | No admin sockets or sensitive hostPaths mounted; privileged mode off |
| **Network segmentation/egress** | Reduce addresses and ports a process can reach | Connects only to required services, ports, and destinations |
| **CPU/RAM/PID/FD limits** | Prevent buggy or abused processes from exhausting resources | Limits, timeouts, and threshold alerting configured |

These are complementary defense layers. A non-root container **does not guarantee** host isolation if it still mounts the Docker socket, sensitive hostPaths, or broad privilege settings. Conversely, tight file permissions do not replace egress filtering if a process can exfiltrate data over the network.

### 4.3. Example process configuration in Kubernetes

The following config illustrates how to express part of runtime permissions. Image names, UIDs, and writable paths must be adjusted to the real application:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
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
      automountServiceAccountToken: false # If Kubernetes API access is unneeded
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
      containers:
        - name: api
          image: registry.example.local/orders-api:1.0 # Illustrative address
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
          volumeMounts:
            - name: temp-data
              mountPath: /tmp
      volumes:
        - name: temp-data
          emptyDir:
            sizeLimit: 128Mi
```

**Evaluate the design, do not copy mechanically:**

- UID/GID must align with image, runtime directory, and writable directory permissions; otherwise the app may fail to access needed files.
- `automountServiceAccountToken: false` fits when the app needs no Kubernetes API access. If needed, assign a service account with minimal RBAC rather than an admin identity.
- `readOnlyRootFilesystem` helps only once real writable paths are defined; temporary volumes also need size limits and sensitive-data controls.
- Network policies, secret protection, admission policies, pod/container runtime settings, and resource limits require separate evaluation; the options above do not form a complete deployment alone.
- Setting `runAsNonRoot` only governs process identity; it **does not restrict DB account permissions stored in the process's secrets**.

## 5. Database Account Permissions

### 5.1. Connection accounts should not be owner or superuser

A common design mistake is using the database-creation or migration account to run all production queries. That account can create/drop tables, alter schemas, grant roles to others, or bypass certain safeguards. If the process is hijacked, an attacker inherits those exact capabilities.

Distinguish these groups:

| Account/Role Group | Work | Target Permissions |
|---|---|---|
| **Application API** | Query and update business data | Only required `SELECT/INSERT/UPDATE/DELETE` on appropriate objects, columns, or functions |
| **Read-only report** | Run approved analytics queries | Read-only on approved views/summary tables; cannot alter data or schema |
| **Background worker** | Perform one specific task type | Only resources and operations needed for the task |
| **Schema migration** | Planned structural changes | DDL/object ownership privileges during deployment phase; never used as permanent API runtime credential |
| **Database administration** | Maintenance, role management, backup/restore | Admin rights reserved for authorized people/workflows, controlled and audited |
| **Emergency access** | Approved incident recovery | Temporary, approved, time-bounded, logged, and revoked after use |

With a specific DBMS, role names and enforcement differ: PostgreSQL uses `GRANT`, role membership, ownership, and Row-Level Security; MySQL, SQL Server, Oracle, or managed databases have their own models and defaults. Check the corresponding documentation at implementation time. The shared principle remains **never grant broad privileges for a rare task**.

### 5.2. Designing permissions at the object and action level

Distinguish permissions:

- **Connection/schema privileges:** allow opening connections, locating or using objects; does not imply permission to read or modify all tables.
- **DML (Data Manipulation Language):** `SELECT`, `INSERT`, `UPDATE`, `DELETE` on required tables or columns.
- **Function/procedure execution:** may modify data or run with owner privileges; inspect actual side effects.
- **DDL/administration:** `CREATE`, `ALTER`, `DROP`, granting privileges, role management, extensions; keep separate from request-handling accounts.
- **Row/tenant-level permissions:** an account with only `SELECT` on a table can still view all rows unless a corresponding data-restriction policy exists.

Do not use `GRANT ALL`, ownership of all tables, `SUPERUSER`, `DB_OWNER`, or equivalents in business code for development convenience. Missing permissions must be caught via testing required flows and resolved with **a justified specific grant**, not escalated to full admin rights.

## 6. Illustrative Permission Matrix for an Order System

Suppose an application has an Orders API, an invoice generation worker, a reporting job, and a migration job. This matrix is a **design output** for the implementation team to refine:

| Subject | Permitted OS/Process | Permitted DB | Forbidden |
|---|---|---|---|
| `orders-api` | Run under dedicated user; read own configs, write limited temp dir; call DB and required payment API | Read displayable order fields; create orders; update status per workflow | Read other workers' secrets, edit binaries, drop schemas, manage DB roles |
| `invoice-worker` | Read invoice-creation events; write output to dedicated invoice store; no host admin | Read orders needing invoicing; write invoice metadata | Read all out-of-scope customer data; change user permissions |
| `report-job` | Run periodically under dedicated identity; write reports to authorized store | Only `SELECT` on approved views/aggregates | `INSERT/UPDATE/DELETE`, alter tables, grant permissions |
| `schema-migrator` | Run in controlled deployment step; receive dedicated short-lived credentials | Only DDL/managed schema scope per process | Use as API credential while serving requests |
| `db-admin` | Access via authenticated, audited admin channel | Approved operational tasks | Log in with admin credentials from long-running business processes |

The matrix lets you verify two layers: if the API is exploited, it still **lacks OS rights to read all secrets** and **lacks DB rights to drop schemas**. If reports need an extra column, adjust permissions on the exact needed object after review rather than making every account an owner.

### 6.1. Row-level access remains a separate problem

The `orders-api` account may need to read data across multiple tenants to serve a multi-tenant app. Then the service DB role is a boundary constraining **process permissions**, yet **does not authorize individual end users**.

Example:

```sql
-- Illustrative query with tenant condition taken from verified context.
SELECT id, tenant_id, status, total
FROM sales.orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id;
```

This condition helps, yet does not prove everyone in the tenant may view every order. Object-level policies, ownership relationships, and business state still need verification at the authoritative layer. If the API suffers SQL injection or allows arbitrary queries, DB role bounds and appropriate row-level isolation limit blast radius; they do not replace safe input handling.

## 7. PostgreSQL Role-Based Authorization Example

The SQL below illustrates **selective permission granting**; DB, schema, column, and role names are hypothetical for explanation. Not a complete production deployment script.

```sql
-- Permission-grouping role, not used directly for login.
CREATE ROLE orders_data_access NOLOGIN;

-- Dedicated login role for Orders API.
CREATE ROLE orders_api LOGIN;

-- Appropriate connection and schema access rights.
GRANT CONNECT ON DATABASE shopdb TO orders_api;
GRANT USAGE ON SCHEMA sales TO orders_data_access;

-- Select only columns needed for the illustrated flow.
GRANT SELECT (id, tenant_id, status, total)
    ON TABLE sales.orders TO orders_data_access;

-- Modify only permitted field at DB level; business policy
-- and row-level rights still need dedicated controls.
GRANT UPDATE (status)
    ON TABLE sales.orders TO orders_data_access;

-- API account inherits the approved permission set.
GRANT orders_data_access TO orders_api;
```

**Limits of the example to understand clearly:**

1. This SQL has not granted `INSERT` because it illustrates only reading and status updates. A real API must separate order creation, updates, and related-table permissions only after defining business needs.
2. `UPDATE(status)` restricts which column can change; it **does not automatically restrict which rows** can change and does not block invalid business state transitions. When update expressions read other columns, the DBMS may also require corresponding `SELECT` rights.
3. Permissions can originate from other roles, existing object ownership, default privileges granted to `PUBLIC`, or prior grants. **Inventory all effective permissions**, avoiding judging from one new script alone.
4. Never hardcode passwords or secrets in docs/scripts. Credential creation, distribution, and rotation belong in a dedicated protection workflow.
5. A DB account may still need permissions on sequences, views, functions, or related tables to complete tasks. Each additional grant requires justification and testing; avoid `ALL PRIVILEGES` as a quick fix.
6. When creating new tables, default privileges and grant policies must be reviewed. Do not auto-grant access on **all future tables** if the service's responsibilities do not cover them.

### 7.1. Dedicated permissions for reporting

Create a role reading only a vetted summary view instead of granting `SELECT` on the entire customer table:

```sql
CREATE ROLE report_view_reader NOLOGIN;
CREATE ROLE reporting_job LOGIN;

GRANT CONNECT ON DATABASE shopdb TO reporting_job;
GRANT USAGE ON SCHEMA reports TO report_view_reader;
GRANT SELECT ON TABLE reports.daily_order_summary TO report_view_reader;
GRANT report_view_reader TO reporting_job;
```

The view must be designed to expose only permitted columns and data; inspect view-owner permissions, `security_invoker` settings if used, relevant RLS policies, and permissions of functions called by the view. Granting access on a view does not automatically guarantee underlying data is properly filtered by user or tenant.

### 7.2. Separating migrations from standing privileges

Migration tasks often need to create or alter schema objects. Designs should use a separate account scoped to managing the needed objects, activated only during an approved, audited deployment pipeline. Request-serving applications **do not need** schema ownership or role-creation rights just to run business code.

If a schema migration fails, do not grant DDL rights to Orders API to "push through in time". Halt deployment in a controlled state, reconcile schema versions, and recover per procedure so runtime accounts do not gain long-term privilege expansion.

## 8. Avoiding a Misconception: Low-Privilege DB Accounts Alone Do Not Stop Cross-Tenant Access

In multi-tenant apps, mechanisms usually work together:

| Layer | What Is Controlled? | Limitation Alone |
|---|---|---|
| API authorization | What permissions does the user have on the order and action? | A bug can skip a check on one endpoint |
| Tenant-scoped query | Restricts retrieved data by trusted tenant | Condition can be missed in another query or given wrong tenant |
| Low-privilege DB role | Lets account invoke only required operations and objects | Account can still read multiple rows in granted tables |
| Row-Level Security (RLS), if fitting | Pushes certain row access conditions down to DBMS | Requires right policies, trusted context management, bypass handling |
| Isolated stores and secrets | Limits data/keys/processes accessible outside the DB | Cannot fix an API returning data to the wrong user |

With PostgreSQL, RLS requires careful inspection of **owner privileges**, `BYPASSRLS` roles, `USING/WITH CHECK` policies, and function privileges. A design relying solely on a session variable that the application itself can arbitrarily set to `tenant_id` may fail to protect against a compromised process setting another tenant's value. Clarify the **threat level**: is RLS guarding against ordinary query bugs, tenant logic flaws, or a compromised process? Different goals may demand different account/role splits and context origins.

**Not every system needs a separate DB account per end user.** Architectures using connection pools and service accounts can remain appropriate, provided application-level user authorization and risk-aligned data safeguards are designed. What matters is never claiming "we have a SELECT role, so we have least privilege" when actual access remains overly broad.

## 9. When a Process Is Compromised: Containing the Blast Radius

Analyze a scenario where Orders API is exploited to run commands within the process context. This visually verifies the value of two permission layers.

```mermaid
flowchart TD
    X["Vulnerability in Orders API"] --> P["Code runs with process permissions"]
    P --> O["Attempts to read files / secrets / host sockets"]
    P --> N["Attempts to call other systems over network"]
    P --> D["Uses Orders API DB credentials"]
    O --> OS{"OS / container permissions"}
    N --> NP{"Egress / network policy"}
    D --> DB{"DB GRANT / roles / data policies"}
    OS -->|"Restricted"| L["Blast radius narrowed"]
    NP -->|"Restricted"| L
    DB -->|"Restricted"| L
```

The layers have practical effect if:

- The process is non-root, unable to modify configs, read another job's secrets, or access the container runtime.
- No default network path reaches all internal systems; only required dependencies are reachable.
- DB credentials permit only approved operations; cannot `DROP TABLE`, grant roles, or read tables outside responsibilities.
- User/tenant records retain business permission checks and corresponding data restrictions.
- Anomalous behavior is logged, with capability to revoke credentials, isolate processes, and recover data.

**Clear limitation:** If an attacker has full code execution inside a service account permitted to read a multi-tenant table, they can still abuse that valid read permission. Least privilege **reduces** impact; it does not eliminate all risk. When data is highly sensitive, consider splitting services or accounts by data zone, protecting keys, business approvals, and stricter access controls.

## 10. Permission Lifecycle: Grant, Use, Check, and Revoke

Least privilege is a **state to maintain**, not just an initial configuration. Accounts and tasks evolve; temporary privileges always risk lasting longer than needed.

### 10.1. Granting by need and evidence

For a request like "the reporting job needs access to another table", designers should require:

1. Job name, owner, objective, and needed data fields.
2. Required action: `SELECT` only, and can a filtered view be used instead of the base table?
3. Data scope: tenant, date range, sensitive fields, record types.
4. Usage duration: recurring schedule or one-time analysis?
5. Risk if credentials leak; privilege-minimization plan and test strategy.

Once agreed, grant exact permissions and verify the job works. A `permission denied` error is a signal to review the requirement, **not grounds to grant `SUPERUSER` or `GRANT ALL`**.

### 10.2. Managing secrets and connection sessions

DB credentials are bearer capabilities: any process that can read the credential can exercise the DB permissions. Therefore:

- Separate credentials by service and environment; never share one production account across multiple workloads.
- Store and distribute via an appropriate secrets manager; only authorized processes may read them, with access logged.
- Use encrypted connections and verify server identity as required; avoid disabling TLS verification during incidents.
- Plan credential rotation/revocation, accounting for connection pools and lingering old sessions.
- Never write secrets into logs, public config variables, repositories, or error messages.
- Consider workload identities and short-lived credentials where infrastructure supports them, while still restricting DB role privileges.

### 10.3. Temporary privileges and emergency operations

Some situations need elevated permissions: migrations, change-ticket data fixes, or incident rescue. The solution is a **controlled elevation mechanism**, not keeping high privileges permanently in runtime:

- Require explicit requests and approvals with reason, scope, and duration.
- Use dedicated identities, strong authentication, and protected admin channels.
- Log actions, outcomes, and accountable individuals; monitor sensitive operations.
- Revoke privileges upon completion; verify whether lingering sessions/credentials exist.
- Have a safe recovery procedure if a task fails mid-way.

## 11. Fail Secure When Permissions Are Missing or Dependencies Fail

Access controls and error-handling design must stay consistent. When a service starts, encounters missing permissions, the DB policy fails to respond, or credentials expire, never automatically fall back to a broader account.

| Situation | Behavior That Should Not Happen | Appropriate Architectural Behavior |
|---|---|---|
| API hits `permission denied` on query | Retry using a stored owner/superuser account | Return controlled error, log missing permission, fix grants via review |
| DB credential expired | Use hardcoded fallback password or downgrade TLS | Temporarily halt DB-dependent action, raise error, restore/rotate credential |
| Migration fails mid-way | Give runtime API DDL rights to self-complete | Stop or roll back/reconcile per migration design |
| Process cannot write temp file | Mount entire host filesystem writable | Provide small writable region with right UID/GID and quota; keep rest read-only |
| DB policy or tenant context undetermined | Drop tenant filter to "avoid blocking users" | Return no private data; log incident, re-verify permissions |
| Worker slows down or retries | Grant all-data permissions to avoid sub-job errors | Keep task identity and scope, bound retries and permissions |
| Reporting account needs new data | Temporarily grant `SELECT` on all schemas | Vet fields, create dedicated view/grant, then test |

**Fail secure does not mean permanent outage.** Designs recover by fixing configs, granting the exact needed privilege, restarting sessions, or rerunning tasks under control. What must hold is that errors never turn into out-of-policy privileges.

## 12. Reviewing an Architectural Decision with a Short ADR

**Context:** An order application currently uses one process running with admin privileges in a container and a DB account owning the entire schema. The team wants to reuse this account for API, reporting jobs, and migrations to cut configuration effort.

| Field | Content |
|---|---|
| **Assets** | Orders and customer info; DB schema management rights; service secrets |
| **Risk** | Compromising Orders API enables reading/editing entire DB, altering schemas, or accessing secrets/host via process rights |
| **Option A** | Keep one shared high-privilege OS/DB identity |
| **Option B** | Separate process identities and DB roles across API/worker/report/migration; grant by action and data |
| **Decision** | Choose B; prioritize defining permission matrix and testing real access paths |
| **Security Benefit** | Reduces process rights on host and possible DB actions if one service is exploited |
| **Trade-offs** | Adds role/secret management workflow, handling missing permissions, and testing schema changes |
| **Open Items** | If API still reads multi-tenant data, user authorization and row-level controls are needed; splitting roles alone is insufficient |
| **Evidence** | API runs non-root; attempts to read other secrets denied; DDL via API account fails; report job cannot write data; API completes valid use cases |
| **Residual Risks** | Business flaws, leaked credentials, DBMS bugs, or mis-grants can still cause impact; requires monitoring and revocation |

### 12.1. Key review questions

- If the process's code were replaced for one minute, which resources could it read or alter using **its current permissions**?
- If the DB credential leaked, which statements could an attacker run without bypassing any policy?
- Which permissions can be removed without losing valid functionality? Can base tables be replaced by restricted views or procedures?
- Which permissions are granted permanently solely for rare migrations or incident response?
- If one safeguard fails, which independent layer still limits harm (DB grants, tenant policy, OS limits, network segmentation)?
- Do protective layers share the same admin secret or bypass path?

## 13. Pre-Deployment Verification: Behavioral Permission Testing

Do not merely read config files. Run tests with the **exact runtime identity** in a controlled environment.

| Test | Action | Expected Result |
|---|---|---|
| Process permissions | Use API identity to try writing to code/binary directory | Denied |
| Secret separation | Use API process to try reading reporting job credentials | Denied |
| System privileges | Try unneeded actions like mounting filesystems or accessing admin sockets | Denied by sandbox and deployment config |
| DB connectivity | Use reporting job credentials to connect to unapproved DB/scope | Disallowed outside granted scope |
| Data permissions | Use reporting job to try `UPDATE` or `DELETE` on records | Denied |
| DDL permissions | Use API account to try `ALTER/DROP TABLE` | Denied |
| Column permissions | Account limited to approved view/table/columns tries querying other sensitive columns | Denied or absent from permitted view |
| Tenant isolation | Tenant A user token calls API to read tenant B order | Returns no data, even when process uses one DB connection pool |
| Expired credentials | Revoke/rotate credentials in test environment | Fails safely without falling back to broad account |
| Migration | Run migration with dedicated account and disable credentials post-deploy | Migration succeeds in scope; runtime still lacks DDL |

Verify **effective permissions** after factoring in role memberships, inherited objects, `PUBLIC` rights, ownership, and legacy grants. Where DB uses RLS or views, test under the exact real account and tenant context; never run only under an admin account that can bypass controls.

Verification must also include **valid paths**: if restricting permissions forces operations to run under admin accounts to work around failures, the design is not ready. The goal is a permission set sufficient for required functions and insufficient for out-of-scope actions.

## 14. Scenario Exercise

A document management system has three processes:

- `upload-api` receives files and creates metadata.
- `preview-worker` generates previews from untrusted files.
- `report-job` compiles daily file count statistics.

All three currently run under the same OS user, have write access to the code directory, and share one DB account with `SELECT/INSERT/UPDATE/DELETE` on all tables plus schema-altering rights. Users can send arbitrary files to `preview-worker`.

**Requirements:** Redesign permissions according to least privilege.

1. What permissions does `preview-worker` need on filesystem, network, DB, file store, and secrets? Which should be removed?
2. `report-job` only aggregates, so why can `SELECT` on whole tables still be too broad?
3. How should migration accounts and runtime accounts be separated?
4. If the worker is compromised via a malicious file, which protective layers still limit impact?
5. What should be done if a service hits a missing-permission error after deployment while still preserving fail secure?

**Design hints:**

- `upload-api` writes files only to an isolated zone and metadata within the verified user scope; holds no power to make arbitrary files public.
- `preview-worker` runs under a dedicated process identity with restricted filesystem, CPU/memory, network, and storage; reads only the target file and writes previews to an authorized area; holds no admin or publishing-policy rights.
- `report-job` reads only required summary views/tables, with no write DML or DDL; avoids accessing file contents or unneeded PII.
- Migrations have their own account/job and process; runtime credentials carry no schema-altering rights.
- On missing permissions, log the error and update the permission matrix via review; never use broad credentials as a fallback. Verify unapproved files remain isolated and user permissions remain enforced.

## 15. Practical Checklist

- [ ] Have end-user, process, service account, database account identities, and trust boundaries been identified?
- [ ] Does each process have a dedicated OS identity or suitable sandbox, avoiding root/Administrator when unnecessary?
- [ ] Are write paths, file access, capabilities, networking, and resources bounded by task?
- [ ] Are there no out-of-scope host sockets, mounts, or secrets accessible to the process?
- [ ] Do runtime DB accounts lack owner/superuser, DDL, or role-management rights unless required by business logic?
- [ ] Are `CONNECT/USAGE/SELECT/INSERT/UPDATE/DELETE/EXECUTE` granted strictly on the right objects, columns, functions, and scope?
- [ ] Have effective permissions from `PUBLIC`, role memberships, ownership, and legacy grants been inventoried?
- [ ] Are API, worker, reporting, migration, and emergency admin roles separated?
- [ ] Are user and tenant permissions verified; are limits of DB roles, views, and RLS understood?
- [ ] Are credentials protected, individually distributed, rotated/revoked; are secrets kept out of logs and source code?
- [ ] If permissions are missing or dependencies fail, does the system refrain from self-escalating or widening access?
- [ ] Have both allowed and forbidden actions been tested using the exact process/DB accounts in a test environment?
- [ ] Have trade-offs, residual risks, accountable owners, and permission update processes been documented?

**Key takeaway:** A process that only runs business logic should not carry host admin privileges; a DB account that only needs scoped reads/writes should not carry system-wide owner rights. Design permissions at both the **process** and **database account** layers, inventory effective permissions, separate identities by duty, protect credentials, and verify denied operations. Least privilege narrows blast radius when a component is compromised and works with secure defaults, defense in depth, and fail-secure handling to protect the system.

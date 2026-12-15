# Production Checklist: Least Privilege Applied — Verifying Minimal Privileges Before Deployment

> **Chapter:** Production Checklist  
> **Lesson:** Least privilege applied  
> **Module:** SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION  
> **Scope:** Verifying the principle of least privilege in production applications to contain the impact of SQL/NoSQL injection, OS command injection, LDAP/XPath, template injection, XSS, SSRF, path traversal, and prompt injection. This lesson links permissions across APIs, databases, operating systems, containers, cloud IAM, networks, secrets, CI/CD, workers, and LLM tools with test evidence, release gates, monitoring, and incident response.

## Learning Objectives

After this lesson, you can:

1. Interpret **least privilege** across **subject – action – resource – condition – lifetime** rather than merely saying "use a non-admin account."
2. Distinguish **preventing an injection vulnerability** from **containing damage if an injection is exploited**.
3. Build a permission matrix per workload/API/worker covering DB roles, host UIDs, containers, IAM service principals, outbound network, and tools.
4. Verify **runtime effective privileges**, rather than inferring from config files or role names.
5. Spot anti-patterns such as DB superusers, shared credentials, cluster-admin, write access to all buckets, shell access from user data, IAM wildcards, or unchecked tool executors.
6. Enforce **resource/tenant/ownership** constraints without confusing service permissions with end-user permissions.
7. Design separate privileges across read-only endpoints, mutation workflows, migrations, background jobs, and incident break-glass access.
8. Understand why **default deny, scoped credentials, short-lived tokens, isolation, egress controls, and independent AuthZ** must coexist.
9. Write positive and negative tests proving legitimate work succeeds while out-of-scope operations fail at the authoritative layer.
10. Build release checklists, sign-off evidence, drift detection, and privilege-tightening playbooks when injection occurs.

## 1. What Must "Least Privilege Applied" Prove?

In production, **least privilege** means every principal (user, service, workload, job, tool, or pipeline) can perform **only the actions needed** on the **exact intended resources** under the **right conditions** and **duration**.

It is not enough to reply:

> "The app doesn't run as root" or "The DB uses its own account."

The right question is:

> "If untrusted input ever reaches a SQL interpreter, shell, file API, or LLM tool executor, **do the effective permissions of the executing principal allow any action beyond the approved task?**"

A valid production check requires **policy, principal inventory, effective grants/permissions, both positive and negative tests, telemetry, an owner, and a permission-change process**.

**Least privilege is defense in depth**; it never replaces parameterized queries, output encoding, input checks, or business-layer object authorization.

## 2. Five-Axis Principle of Least Privilege

| Axis | Question | Examples |
| --- | --- | --- |
| **Subject** | Who actually executes? | `api-search-sa`, `report-worker`, DB role |
| **Action** | What can it do? | `SELECT`, `INSERT`, read object, enqueue job |
| **Resource** | On which objects? | Allowed tables, bucket prefixes, queues, API methods |
| **Condition** | Under what constraints? | Tenant, identity, environment, network, approval |
| **Lifetime** | How long does access last? | Per-request scoped token, job lease, JIT elevation |

"Storage read" applied across **every bucket in a cloud account** is no longer minimal if the task only reads one object prefix. A "DB reader" role with `SELECT` across tables holding secrets is also not minimal.

**Evaluation must match real workload tasks**, not harmless-sounding role names.

## 3. How Are Least Privilege and Injection Related?

Injection happens when untrusted data is interpreted as unintended syntax or actions. Least privilege limits the consequences of that failure.

```mermaid
flowchart TD
  A[Untrusted input] --> B{Safe API / validation / encoding?}
  B -->|Correct| C[Data remains data]
  B -->|Missing or bypassed| D[Interpreter executes unintended syntax]
  D --> E{Effective principal permissions}
  E -->|Minimal| F[Restricted resource/action scope]
  E -->|Excessive| G[Wider data access / writes / network / tools]
  H[AuthZ, sandbox, egress, audit] --> E
```

Examples:

- SQL injection in a service holding only `SELECT` on a product catalog table remains a **SQL injection vulnerability**, yet that role can prevent `UPDATE` statements or reads from out-of-scope tables.
- Command injection inside a non-root worker with a read-only filesystem, zero secret mounts, and blocked egress limits blast radius, yet **never makes command injection safe**.
- Prompt injection nudging a model to send email does not mean the tool can send it; backend policy can deny requests outside user authority.

**Never mark "SQLi fixed" merely because the DB user lost privileges.** Fix root causes via parameterization while keeping least privilege in place.

## 4. Least Privilege Does Not Mean Zero Privilege

Too little privilege breaks workflows or causes service failures; too much expands blast radius. Good design balances:

1. Enumerate required business operations.
2. Identify APIs and data resources each workflow touches.
3. Grant exact actions and scopes.
4. Run positive tests: valid workflows complete cleanly.
5. Run negative tests: unauthorized operations fail cleanly.
6. Monitor drift when business contracts evolve.
7. Maintain controlled escalation plans for fixes/restores rather than permanent elevated roles.

**Do not "harden" by stripping random privileges until production breaks**, only to restore wildcard grants under schedule pressure. Rely on measurements and tests.

## 5. Distinguish Authentication, Authorization, and Least Privilege

**Authentication (AuthN)** verifies the principal. **Authorization (AuthZ)** decides what that principal may do on a specific resource. **Least privilege** guides how permissions are provisioned.

```text
Client request
  → authenticate principal
  → authorize action + resource + tenant
  → enforce data access via scoped service identity
  → call safe interpreter API
  → record decision/outcome
```

An authenticated user **must not pick arbitrary tenant IDs** to access other objects. Likewise, a service account holding DB `SELECT` on `orders` does not guarantee the app filters strictly to the caller's tenant.

All four layers are required:

- **API/object-level AuthZ** before access.
- **Server-enforced tenant scope** along query/storage paths.
- **Scoped service account grants** enabling only required operations.
- **Parameterized/bound query values** preventing SQL injection.

These layers complement rather than replace one another.

## 6. Default Deny and Positive Allowlists

Permission policies should explicitly list **permitted actions**; everything else defaults to deny.

Example:

```text
Workload: public-catalog-api
Allowed:
  DB SELECT on catalog.products_public
  Read public catalog media objects
  Outbound connect to primary DB only
Denied:
  DB ALTER/DROP/CREATE/GRANT
  Read customer payment data
  Write admin audit records
  Spawn arbitrary shell commands
  Fetch arbitrary external URLs
```

This is an **illustrative** profile, not copy-paste syntax for every platform. Proving effectiveness requires inspecting **explicit grants, inherited grants, group memberships, default permissions, resource policies, and alternate access paths**.

**Deny-by-default only holds when every route to a resource passes real enforcement**, not solely UI checks or documentation.

## 7. Split Privileges by Function Instead of One Shared Credential

An application spans multiple business flows:

| Workload | Actual Need | Anti-Pattern |
| --- | --- | --- |
| Public search | Read public catalog | Using DB owner/superuser |
| Order API | Read/write orders by user and tenant | Using cross-tenant role lacking AuthZ |
| Report generation | Read approved datasets, write dedicated output | Reading PII and deleting buckets simultaneously |
| Image conversion | Read source blob, write derivative | Full host filesystem + Internet |
| Schema migration | DDL via release pipeline | API runtime retaining DDL rights |
| Notification sender | Send via approved templates/recipients | Letting LLM/web input pick arbitrary recipients |
| Support/admin | Audited/JIT actions | Permanent shared admin token |
| CI/CD | Deploy to target environment/artifact | Long-lived cloud account admin |

**Split by real runtime identity, not just source folders.** If every service shares one powerful credential, code boundaries shrink zero blast radius.

## 8. Source–Interpreter–Authority: Privilege Map

A direct review approach:

```mermaid
flowchart LR
  A[HTTP / file / webhook / LLM tool args] --> B[Business validation]
  B --> C[SQL / NoSQL / OS / LDAP / XPath / template / URL]
  C --> D[Runtime principal]
  D --> E[(Database role)]
  D --> F[Filesystem / process UID]
  D --> G[Cloud IAM]
  D --> H[Network egress]
  D --> I[Tool action policy]
  J[AuthZ per user/tenant/resource] --> B
  K[Audit effective permissions] --> D
```

Pick a sensitive endpoint and **walk from input to executing principal**. Ask:

- Under which credential does the API call execute?
- Does the principal change upon entering a queue/worker?
- Can wrappers/proxies escalate privileges?
- Does the database invoke `SECURITY DEFINER` functions or stored procedures under another role?
- Do tools run under user, service, or admin authority?
- Do external URLs/requests leak instance roles or shared secrets?

**The principal at the end of the execution chain dictates potential blast radius**, not necessarily the caller at request ingress.

## 9. Identity Inventory: Starting Point of Production Checks

Minimal inventory table:

| Principal ID | Kind | Owner | Resource | Allowed Actions | Credential Lifetime | Review Date |
| --- | --- | --- | --- | --- | --- | --- |
| `catalog-api-prod` | Workload | Catalog team | Product view | Read | Short-lived | Per policy |
| `order-api-prod` | Workload | Order team | Orders tables | Scoped CRUD | Short-lived | Per policy |
| `report-job-prod` | Worker | Analytics | Report dataset/output | Restricted read/write | Job-bounded | Per policy |
| `schema-migrator` | Deploy job | Platform | DDL/migration scope | Temporary DDL | Job lifetime | Every release |
| `incident-breakglass` | Human/JIT | Security | Emergency actions | Approved elevation | Time-bounded | Every activation |

Names and scopes above are **hypothetical**. Real inventories add environment, tenant, cloud account/project, rotation owner, service bindings, trust policies, and verification log sources.

A checklist fails if any **ownerless principal** exists or credentials are overly shared.

## 10. Prove "Effective Privilege," Never Read Only Git Policies

Repository policies reflect **intent**. Live runtimes diverge due to:

- Role inheritance / group membership.
- Legacy lingering grants.
- Default schema/table privileges.
- Wildcard resources.
- Cloud role assumption or missing permission boundaries.
- Default Kubernetes service accounts.
- Mounted secrets and instance metadata credentials.
- Runtime fallback connection strings.
- Unrevoked emergency elevations.
- Secondary/replica databases using different credentials.
- Queue consumers or background jobs running under different identities.

**Strong evidence:** Query effective permissions directly from live authorities, paired with audited positive/negative tests in an authorized environment.

## 11. Environment Permission Matrix

Never share credentials across development, staging, and production.

| Environment | Principle | Why |
| --- | --- | --- |
| Local dev | Synthetic/disposable resources, minimal grants | Avoid touching production accidentally |
| CI tests | Dedicated test DB/bucket, short-lived creds | Prevent leaking prod secrets |
| Staging | Production-like role structure, synthetic data | Test policies and compatibility |
| Production | Service-specific restricted identities | Contain blast radius |
| Incident investigation | Read-only or approved JIT | Preserve evidence integrity |
| Migration/release | Separate runtime vs. temporary DDL grants | Keep schema privileges out of APIs |

**"Staging mirrors production" does not mean staging holds production secrets and PII.** Match policy structures while keeping data and credentials strictly separated.

## 12. Runtime Principals Differ from Deployment Principals

A common anti-pattern:

```text
CI/CD deployment role:
  may create infrastructure and update schema

Application runtime:
  reuses same credential/role
```

An API flaw—SSRF, command injection, template injection, or tool misuse—then inherits **infrastructure deployment privileges**.

Better design:

- Use build/deploy principals strictly inside approved pipelines.
- Scope runtime principals strictly to runtime business needs.
- Separate migration accounts from runtime DB roles.
- Never bake CI/CD secrets into images/containers.
- Use OIDC/workload federation or short-lived tokens where supported.
- Prevent runtimes from assuming deployment admin roles via overly broad trust policies.
- Audit role-assumption events.

## 13. SQL Injection: Contain Blast Radius via DB Roles

SQL injection is a **query-syntax risk**, and DB privileges bound accessible data/actions if untrusted syntax enters the interpreter.

Example: a search service needing read access only to approved catalog products:

```text
SELECT catalog.products_public        ALLOW
SELECT finance.payment_methods        DENY
INSERT/UPDATE/DELETE products         DENY
CREATE/DROP/ALTER schema              DENY
EXECUTE privileged routines           DENY
GRANT roles                           DENY
Copy to external file/network         DENY where applicable
```

Defense in two layers:

1. **Parameterized queries** stop user text from becoming SQL grammar.
2. **Restricted DB roles** cap damage if a raw SQL escape hatch or separate flaw appears.

**Never grant application accounts DB admin "to stop permission errors."** Find the exact missing privilege and scope narrowly.

## 14. Review SQL Grants in Depth

A database role can acquire rights via:

- Direct table/view/sequence grants.
- Default privileges on future objects.
- Membership inside parent roles.
- Schema `USAGE`/`CREATE` rights.
- `EXECUTE` privileges on functions/procedures.
- Object ownership and `SECURITY DEFINER` / `EXECUTE AS` semantics.
- Database-level privileges.
- Replication, maintenance, or external file/network extensions.
- Views lacking proper tenant filters.
- External foreign data wrappers or linked databases.

**Never read `GRANT SELECT ON products` alone and declare no other reads exist.** Effective rights can widen through inheritance or high-privilege routines.

## 15. PostgreSQL: Separate Runtime and Migrator Roles

**Illustrative example for a managed database/schema**:

```sql
-- Execute as an authorized admin, never during an API request.
CREATE ROLE catalog_reader LOGIN NOINHERIT PASSWORD 'replace-in-secret-manager';

REVOKE ALL ON SCHEMA catalog FROM PUBLIC;
GRANT USAGE ON SCHEMA catalog TO catalog_reader;

GRANT SELECT ON TABLE catalog.products_public
TO catalog_reader;

-- Do not grant CREATE/ALTER/DROP or access to payment tables.
-- Admins must still inspect inherited roles,
-- public/default privileges, routine execution, and future objects.
```

**Do not copy-paste blindly into production**: evaluate default roles, DB grants, view ownership, `NOINHERIT`/membership semantics, schema grants, default privileges, and PostgreSQL version carefully. Password literals here are placeholders; provision real credentials via secrets management.

Before changing grants, verify business needs and existing grants. **`REVOKE` on schemas** can disrupt other principals; deploy via reviewed migrations with compatibility checks.

## 16. PostgreSQL: Keep DDL Out of Runtime

Rights an ordinary CRUD API role should avoid permanently:

- `CREATE DATABASE` or superuser status.
- Unneeded `CREATE` inside business schemas.
- `ALTER`/`DROP` on tables, sequences, or schemas.
- Ability to reassign owners or alter roles.
- Executing extensions/procedures causing out-of-scope side effects.
- Read access across all schemas or secret tables.
- Replication/backup access when unneeded.

Run schema migrations under a **dedicated principal** scoped by environment, pipeline approval, change review, and lifetime. Post-migration, confirm the API still runs under low privileges.

**If an app auto-migrates schemas on startup, treat that as a high-privilege decision demanding explicit review**, never leaving it permanently enabled out of convenience.

## 17. SQL `SECURITY DEFINER` and Stored Routines Can Elevate Caller Rights

A role lacking direct `SELECT` on sensitive tables might still execute a function/procedure running as its owner or `SECURITY DEFINER`, depending on DB engine.

For PostgreSQL:

- `SECURITY DEFINER` functions run with the function owner's privileges.
- Lock down `search_path` and explicitly qualify referenced objects.
- Restrict `EXECUTE` grants tightly.
- Still validate and parameterize function inputs.
- Dynamic SQL inside stored procedures remains injectable if concatenated.
- Review ownership, revocation, and default execute privileges.

**Least privilege must cover indirect rights via routines, views, and delegations.** "DB account only has `SELECT`" can mislead if routines run with higher privileges.

## 18. Row-Level Security (RLS) and Tenant Isolation

Multi-tenant apps must prevent cross-tenant reads even if code forgets a filter. RLS in supporting DBs can act as an **additional layer**, though configuration is nuanced.

Verify:

- Tenant identity comes from authenticated backend context, **never raw request fields**.
- Session variables / connection pools cannot leak tenant scope across requests.
- Runtime roles cannot bypass RLS (`BYPASSRLS` disabled).
- Table owners / privileged roles behave as understood on that DB engine.
- Policies cover reads and writes (`USING` and `WITH CHECK` as needed).
- Views/functions do not unintentionally elevate execution rights past RLS.
- Background/reporting jobs carry valid auth context.
- Tests verify cross-tenant reads, updates, inserts, and error paths.

**Never claim "RLS is on, we're safe"** if the API connects as a superuser/bypass role or trusts client-supplied tenant IDs.

## 19. Control "What May Be Read" via Business-Scoped Views and Policies

A sales-summary service needs **order totals**, not customer emails, street addresses, or tokens. Instead of granting `SELECT` on the full table, consider:

- Views exposing only required columns.
- Row-level filters and role-specific DB grants.
- Stored queries / service APIs returning aggregated data.
- Data minimization and access auditing.
- Evaluating inference risks from aggregates.
- Capping query cost and returned row counts.
- Column-level privileges where supported and maintainable.

Views do not prevent attackers from exploiting SQL injection against **columns exposed inside the view**. Safe queries and minimal privileges remain jointly required.

## 20. Positive and Negative DB Permission Tests

A test suite must prove:

```text
Runtime credential:
  SELECT allowed catalog view      -> success
  SELECT restricted finance table   -> permission denied
  UPDATE catalog record             -> permission denied
  ALTER catalog table               -> permission denied
  EXECUTE unapproved routine        -> permission denied
```

Python/DB-API test pattern on a **test database**:

```python
import pytest

def test_catalog_reader_can_read(test_catalog_connection):
    cur = test_catalog_connection.cursor()
    cur.execute(
        "SELECT id FROM catalog.products_public LIMIT 1"
    )
    assert cur.description is not None

def test_catalog_reader_cannot_modify(test_catalog_connection):
    cur = test_catalog_connection.cursor()
    with pytest.raises(Exception) as excinfo:
        cur.execute(
            "UPDATE catalog.products_public "
            "SET name = name WHERE id = -1"
        )
    # In real suites, assert specific SQLSTATE/permission error.
    assert excinfo.value is not None
    test_catalog_connection.rollback()
```

**Limitation:** The second test proves only an error occurred—catching `Exception` cannot prove **permission denied** vs. syntax or connection errors. Production suites should assert driver-specific error classes or `SQLSTATE` codes. Run on **disposable test DBs with synthetic data**, never test mutations on production.

## 21. DB Read Privilege Is Not Data Export Privilege

An app with legitimate `SELECT` access can still leak data if:

- API skips object authorization.
- Queries omit tenant filters.
- Responses dump extra columns/rows beyond need.
- Export workers write to out-of-policy destinations.
- Logs/traces record row data or DB bind parameters.
- Browser renders raw text causing XSS.
- SSRF/tool endpoints read reports and exfiltrate them.

Thus "DB read-only" **does not guarantee confidentiality**. Least privilege extends to **what data is read, what is emitted, and who receives it**.

## 22. Write Access Does Not Mean Unrestricted Write Access

An order-creation service does not need `UPDATE` or `DELETE` across every table.

Think per operation:

| Business Flow | Needed | Unneeded by Default |
| --- | --- | --- |
| Create order | `INSERT` into valid orders/items | `DROP`, editing payment records directly |
| Update status | `UPDATE` status column per state machine | Editing prices, owners, or tenants |
| Cancel order | AuthZ-scoped status update | Deleting audit trails |
| Save comment | `INSERT` validated record | Writing security config |
| Process refund | Call payment service per policy | Full payment DB admin |
| Build report | `SELECT` from views | Writing source tables |

Apply column grants, routines, or service boundaries as appropriate; enforce business invariants and transactions at the **application/database layers**, not via coarse CRUD rights alone.

## 23. NoSQL Injection: Collection Rights and Query Scope

In document databases, risks emerge when user inputs become query objects or operators. Least privilege should include:

- Workload-specific accounts granted only required collections.
- Operations scoped to business needs, never database admin.
- No user/role/index/server management privileges when unneeded.
- Restricted dynamic aggregation / server-side execution where engines support disabling them.
- Typed query builders and strict schemas in code.
- Server-enforced tenant filters and object AuthZ.
- Resource bounds on deep queries, regexes, and aggregations.
- Audited effective permissions on the exact database/cluster.

**Never infer from a collection-scoped role that every document belongs to one tenant.** Multi-tenant collections still require document-level authorization at enforcement points.

## 24. NoSQL: Never Hand Query Structure to Callers

Conceptual example:

```javascript
// DO NOT: caller controls object and operator grammar.
const rows = await users.find(req.body.filter).toArray();
```

Replace with:

```javascript
const { username } = req.body ?? {};
if (typeof username !== "string" ||
    !/^[A-Za-z0-9_-]{1,40}$/.test(username)) {
  return res.status(422).json({ code: "INVALID_USERNAME" });
}

const rows = await users.find(
  { username, tenantId: req.auth.tenantId },
  { projection: { _id: 1, username: 1 } }
).limit(20).toArray();
```

Assumes trusted `req.auth`, auth middleware, and accurate driver semantics. **`tenantId` must originate from the verified principal**, never the request body. The DB role still needs scoped collection privileges and query cost limits.

**Least privilege shrinks NoSQL injection blast radius; typed schema construction stops raw operators from reaching the engine.**

## 25. Database Connection Pools and Effective Session Rights

Pooled connections reuse sessions carrying:

- Role/session authorization state.
- Tenant session variables.
- Prepared statements.
- Temporary objects.
- `search_path` / session settings.
- Elevated grants or switched roles.
- Unfinished transaction state.

If code sets `tenant_id` on the session without resetting on return, subsequent requests may read the prior tenant. If runtime SQL can `SET ROLE` to a higher role, boundaries break.

Requirements:

1. Understand exact pool/driver reuse behavior.
2. Reset session context on connection release or use strictly transaction-scoped settings.
3. Never let user values select privileged roles.
4. Test interleaved two-tenant requests.
5. Verify DB accounts hold no surprise role memberships.
6. Audit service identities across separate pools.
7. Confirm read replicas and backup connections avoid admin roles.
8. Fail closed when tenant context is unset.

## 26. LDAP/Directory Permissions: Bind Users Should Search Only What Is Needed

LDAP injection turns user input into filter or DN syntax. Alongside **contextual LDAP filter/DN escaping**, the bind identity should:

- Hold read/search rights strictly on required OUs and attributes.
- Never read password hashes, secrets, or confidential attributes.
- Hold zero directory-modify or password-reset rights if only performing lookups.
- Enforce search base, scope, and size/time limits.
- Prevent users from choosing arbitrary base DNs or filter structures.
- Separate directory administration from search-only apps.
- Audit bind/search outcomes where directories support logging.

If an app authenticates logins, avoid reusing one privileged bind credential for both searches and user modifications.

**A search-only LDAP bind still cannot prevent filter injection from leaking records inside that search scope**; filter inputs still require contextual encoding/binding.

## 27. XPath/XML Parser Permissions and External Resource Access

Services parsing XML and running XPath should:

- Block XML input from loading external DTDs/entities.
- Keep XPath expression source developer-owned; bind variables or map trusted constants.
- Prevent XML parsers/validators/XSLT engines from fetching arbitrary files or network URLs.
- Avoid unneeded secret file mounts inside the workload.
- Cap resources against entity expansion and deeply nested XML.
- Use trusted local catalogs with tight file permissions if schemas are needed.
- Prohibit compiling arbitrary XPath/XSLT from users without a dedicated sandbox.

**Never give a parser network/file access simply because a document contains a URI.** That is direct least privilege at the interpreter boundary.

## 28. OS Command Injection: Process Identity Governs Blast Radius

When a service invokes a CLI tool for image compression, conversion, or diagnostics:

| Control | Goal |
| --- | --- |
| Non-root/non-admin user | Cannot take over the whole host |
| Fixed executable | Users cannot select binaries |
| Typed argv + allowlists | Data cannot become shell commands or flags |
| Restricted working directory | Avoids dangerous CWD assumptions |
| Sandboxed filesystem | Read/write strictly job-owned files |
| No secret mounts | Cannot grab unneeded credentials |
| No network unless required | Limits SSRF/exfiltration |
| CPU/memory/time budgets | Limits DoS |
| Per-job identity | Reduces cross-tenant exposure |
| Process execution auditing | Traces actions and owners |

Even with `shell=False`, arguments starting with `-` can be parsed as **options**, and filenames/paths can escape intended directories. Low process rights shrink damage without replacing input grammar policies.

## 29. Python Subprocesses: Safe Code Still Needs a Runtime Sandbox

Illustrative model:

```python
import subprocess

ALLOWED_REPORT_TYPES = {
    "daily": "--daily",
    "monthly": "--monthly",
}

def run_report(report_type: str) -> str:
    flag = ALLOWED_REPORT_TYPES.get(report_type)
    if flag is None:
        raise ValueError("INVALID_REPORT_TYPE")

    result = subprocess.run(
        ["/usr/local/bin/report-tool", flag],
        shell=False,
        cwd="/srv/report-work",
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )
    return result.stdout[:2_048]
```

Executables, flags, and `cwd` must match system architecture. In production:

- Run workers non-root.
- Scope `cwd` and outputs to minimal-privilege job directories.
- Deny file reads outside the workspace.
- Disable network access if the tool does not need it.
- Cap file sizes and process counts.
- Never feed untrusted `stdout` into shells, templates, or unescaped HTML parsers.
- Audit side effects alongside authorized user/job IDs.

**Fixed argv code prevents command injection; runtime sandboxing bounds damage.**

## 30. Filesystem ACLs and Path Traversal

File servers and upload processors should:

- Use server-generated object IDs rather than raw filenames as paths.
- Authorize file ownership/tenant before opening/reading/writing.
- Confine processes to the narrowest necessary root directory.
- Deny reads of `/etc`, home directories, and unneeded secret mounts.
- Deny writes to executable code or config directories.
- Handle symlinks, hardlinks, and races safely using proper filesystem APIs.
- Treat original filenames strictly as metadata, never as storage path selectors.
- Protect temp directories and archive extraction outputs.
- Enforce retention, quarantine, and malware/active-content policies where needed.

**Running non-root does not prevent path traversal**, because non-root processes can still read their own files and world-readable files. Containment, AuthZ, and safe path APIs remain essential.

## 31. Linux Capabilities: Non-Root Can Still Hold Dangerous Power

On Linux, effective privileges go beyond UID:

- Supplementary groups.
- File ownership/permissions.
- Linux capabilities (such as `CAP_SYS_ADMIN`, `CAP_NET_ADMIN`, and related rights).
- User namespaces.
- `setuid` binaries.
- Mounts and device nodes.
- `seccomp` / LSM / AppArmor / SELinux policies.
- Cgroup and process quotas.
- Kernel/runtime exposure.

A non-root UID retaining broad capabilities or permissive mounts still carries a wide blast radius.

**Production checklists should inspect effective UID/GID/capabilities and mounts**, not just `runAsNonRoot: true`.

## 32. Containers: Rootless and Read-Only Are Not Enough If Credentials Are Strong

A container can:

- Run non-root.
- Mount a read-only root filesystem.
- Strip shell binaries.
- Drop capabilities.

yet still **hold cloud credentials able to read all buckets** or DB superuser creds in env vars. An SSRF or tool injection can exploit network APIs with those credentials without ever needing a shell.

Inspect the full stack:

1. Process privileges and container runtime constraints.
2. File/secret mounts and environment variables.
3. Cloud IAM / workload identities.
4. Database credentials.
5. Network egress / service mesh policies.
6. API/tool authorization.
7. Cluster/node access.
8. Logging/telemetry permissions.

**Least privilege is a cross-layer privilege graph**, never a single Dockerfile flag.

## 33. Kubernetes SecurityContext: Restricted Profile Example

**Illustrative** fragment for a workload requiring no host privileges:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: document-worker-example
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: example.invalid/document-worker@sha256:EXAMPLE_DIGEST_REPLACE
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "500m"
          memory: "512Mi"
```

**Educational YAML, not deployable verbatim.** The image digest is a placeholder; apps may require properly ACLed writable temp/cache volumes. `automountServiceAccountToken: false` will break workloads needing the Kubernetes API; for those, bind a dedicated ServiceAccount with minimal RBAC.

Verify Pod Security Admission, image users, base images, filesystem ownership, seccomp profiles, admission controllers, and cluster defaults on real environments.

## 34. Kubernetes RBAC: Service Accounts Are Not `cluster-admin`

An API server/workload needing `get` on specific objects should never be granted:

```text
verbs: ["*"]
resources: ["*"]
apiGroups: ["*"]
```

That anti-pattern enables cluster- or namespace-wide compromise if the service is breached.

Tighten policies to:

- Namespace scope when work stays inside one namespace.
- Exact required API groups/resources.
- Explicit verbs (`get`, `list`, `watch`, `create`, ...).
- `resourceNames` where supported and aligned with verb semantics.
- Distinct accounts for controllers, jobs, and APIs.
- No Secrets read access unless truly needed.
- Disabled automatic token mounting when unused.
- Audited RBAC changes and effective bindings.

**Kubernetes RBAC does not govern DB or cloud bucket access**; configure independent policies for those authorities.

## 35. Kubernetes Role/RoleBinding: Reading a Single Approved ConfigMap

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: operations
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: one-configmap-reader
  namespace: operations
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-settings-binding
  namespace: operations
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: operations
roleRef:
  kind: Role
  name: one-configmap-reader
  apiGroup: rbac.authorization.k8s.io
```

Illustrates **K8s API permissions**, not process/cloud permissions. Avoid combining `list`/`watch` with `resourceNames` blindly without checking semantics, as list/watch verbs interact specially with field selectors. Verify via `SelfSubjectAccessReview` / authorizer checks in test clusters using the exact account.

**Never reuse a namespace's `default` ServiceAccount across workloads** merely because "it isn't admin." Audit actual RoleBindings/ClusterRoleBindings.

## 36. Kubernetes Admission / Posture Does Not Replace Runtime AuthZ

Controls like Pod Security Admission, restricted security contexts, seccomp, and read-only root filesystems reduce host privilege, yet:

- The service may still hold broad DB write permissions.
- The container may still reach internal network services.
- The app may still lack object-level AuthZ.
- An LLM tool runner may still execute arbitrary actions.
- The K8s ServiceAccount might still create pods or read Secrets.
- Mounted files outside intended scope may remain readable by the process UID.

**Verify each control at its specific resource authority**; never collapse a "restricted pod" label into approval for all production least privilege.

## 37. Cloud IAM: "Has Its Own Role" Does Not Equal Minimal

In cloud IAM, effective privileges often stem from:

- Role/user policies.
- Trust policies and role-assumption permissions.
- Groups, inherited roles, and resource-level grants.
- Organization/account/project guardrails.
- Permission boundaries and service control policies.
- Resource policies on storage, queues, secrets, and keys.
- Cross-account / cross-project trust.
- Temporary credentials and token audiences.
- Instance/workload metadata access.
- Network identity and non-IAM service APIs.

**A dedicated workload identity carrying account-wide wildcard admin permissions still fails least privilege.** Trace indirect escalation paths: can the principal edit policies, assume stronger roles, or mint resources bearing fresh credentials?

## 38. Cloud Storage: Narrow Bucket, Prefix, and Actions

A report worker exporting output for one tenant/job into a designated bucket/prefix does not need `s3:*` across all resources.

**Illustrative** AWS IAM snippet granting object writes inside one prefix, assuming managed buckets/prefixes:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "WriteApprovedReportOutputs",
      "Effect": "Allow",
      "Action": ["s3:PutObject"],
      "Resource": [
        "arn:aws:s3:::example-report-bucket/reports/approved-workload/*"
      ]
    }
  ]
}
```

This is **only one fragment** of a policy, not a complete deployment. Also audit bucket policies, KMS key policies, ownership/ACLs, object tags, multipart behavior, list/read needs, org guardrails, and trust policies.

**An `approved-workload` prefix never replaces tenant/object-level AuthZ** if the app lets users pick arbitrary object keys; servers must derive scoped keys from verified principals/jobs.

## 39. Conditional IAM Does Not Replace Input Validation

An IAM policy can constrain resource ARNs or request contexts, yet the application must still confirm:

- Does the target bucket/object/queue belong to the caller's task?
- Did Tenant ID originate from authenticated context?
- Does the operation require read or write?
- Was the prefix/path canonicalized safely?
- Do signed URLs enforce tight expiries, resources, and verbs?
- Were cross-account principals unintentionally permitted?
- Does the app hold the right workload credential?
- Can the service assume a stronger role?

An IAM `AccessDenied` shows the IAM boundary worked in that single test, yet **does not prove all unauthorized object reads are blocked** if wildcards remain elsewhere.

## 40. Workload Identity and Short-Lived Credentials

Strong design prefers:

- Platform-native workload identity / federation.
- Short-lived tokens with explicit audiences and scopes.
- Identities bound per service/job rather than baked across shared images.
- Role trust policies allowing assumption strictly by approved workloads.
- Rotation, revocation, and anomaly alerts.
- Zero credentials committed to source code, container images, or logs.
- Workload-specific principals instead of `shared-prod-admin`.
- Audit trails linking actions to exact deployments/jobs.

Short-lived tokens **do not equal least privilege** if the token holds `*:*` while valid. Privileges, targets, and lifetimes are separate axes.

## 41. Metadata Services and SSRF: Keep URL Inputs Away from Role Credentials

SSRF can trick an application into calling internal endpoints unreachable directly from outside. If the workload holds broad IAM permissions, damage escalates rapidly.

Layered defenses:

1. Never accept arbitrary URLs from input unless required.
2. Validate scheme, host, IP, port, and redirects at request logic.
3. Restrict network egress and internal destinations via policy.
4. Harden cloud metadata/token endpoint flows per cloud provider guidance.
5. Minimize IAM actions/resources attached to the workload role.
6. Never log tokens or credential payloads.
7. Account for proxy/sidecar behavior and DNS rebinding protections.
8. Monitor denied egress, unexpected role assumptions, and secret access.
9. Never pass metadata-derived service credentials down to end users.
10. Test inside isolated environments rather than hitting real credential endpoints.

**Least privilege shrinks SSRF blast radius, yet never replaces blocking unapproved URLs.**

## 42. Network Egress Is a Privilege

Many apps receive unrestricted outbound internet access "for convenience." During injection, wide egress enables:

- SSRF targeting private/internal services.
- Data exfiltration via HTTP clients/tools.
- Template/XXE external resource fetches.
- Unexpected script/package downloads.
- Reverse connections from compromised processes.
- Prompt-injected tools sending data to unauthorized endpoints.

Specify explicit network needs:

| Workload | Allowed Destinations | Default |
| --- | --- | --- |
| Product API | Specific DB/cache, approved telemetry | Deny all other egress |
| Image converter | Policy-approved object storage/queues | Zero Internet if unneeded |
| Payment connector | Approved provider endpoints | Deny arbitrary hosts |
| XML importer | Trusted internal sources if needed | Never fetch external DTDs |
| LLM tool executor | Destinations per tool/tenant/workflow | No generic arbitrary URL fetch |
| Incident collector | Approved forensic store | No arbitrary uploads |

**Network configurations must account for DNS, redirects, and proxy/service-mesh mechanics**, not merely a hostname written in docs.

## 43. Kubernetes NetworkPolicy: Default-Deny Egress Example

Basic template:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: application
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

This is a **policy template denying egress** for selected pods when supported properly by the CNI. It is **not enough to run a live service**: add explicit allow policies for DNS, DBs, queues, telemetry, and approved dependencies. Verify exact CNI support, semantics, host networking, node traffic, service mesh, and platform behavior.

**Never cite a YAML NetworkPolicy file as proof traffic is blocked.** Verify allowed and denied destinations on staging using real network telemetry.

## 44. DNS, Redirects, and Allowed Destinations

Hostname-based network allowlists can fail when:

- DNS resolves to disallowed internal/private IPs.
- Hostnames swap IPs between validation and connect (rebinding).
- HTTP clients follow redirects to another destination.
- Proxies parse hostnames or IDNA differently than app parsers.
- IPv6 slips past IPv4-only checks.
- Network policies filter by IP rather than hostname.
- Cloud endpoints change across regions.
- Connection reuse or virtual hosts shift routing.

Network least privilege arises from **validated destinations + egress enforcement + authorized intent**, never just a URL regex.

## 45. Secrets: Scope Access Strictly to the Task

Apps may avoid root yet still mount all secrets:

- DB superuser passwords.
- CI deployment tokens.
- Multiple third-party API keys.
- Admin OAuth client secrets.
- Tenant-specific private keys.
- Storage signed URLs or KMS credentials.
- Backup/replication secrets.

Upon command/template injection or SSRF, secrets are prime targets. Enforce:

1. Inventory secrets and owners.
2. Provision service-specific scoped credentials.
3. Never mount or expose unneeded secrets.
4. Maintain rotation and revocation workflows.
5. Restrict secret manager `GetSecretValue` rights per resource.
6. Scope KMS decrypt permissions by purpose.
7. Restrict secret access inside CI/debug environments.
8. Never log secrets, raw env vars, or full request bodies.
9. Alert on unusual secret reads.
10. Never share credentials between admin tasks and runtimes.

**Secrets are both protected assets and capability tokens**, so govern them alongside IAM and DB roles.

## 46. Encryption/KMS: Decrypt Privileges Must Also Be Minimal

Services solely encrypting data may need **encrypt** without needing **decrypt** across all ciphertexts. Depending on provider/needs:

- Separate KMS keys by data domain and environment.
- Scope `Decrypt` by service/tenant and encryption context where supported.
- Never grant `kms:*` or key-management rights to runtimes.
- Audit unusual key activity.
- Never write decrypted secrets into logs/caches.
- Review envelope encryption and data-key handling.
- Withhold direct decrypt capabilities from tools/LLM runtimes unless strictly required.
- Maintain key rotation and recovery policies.

**Encryption at rest does not stop SQLi from reading plaintext** if the app/DB still decrypts and returns results. Scope data access and output policies directly.

## 47. API Gateways and Service-to-Service AuthZ

Backends frequently over-trust "internal services":

```text
Public gateway validates user
  → internal service call uses shared admin token
  → downstream skips per-object authorization
```

Upon injection, SSRF, or service compromise, shared tokens multiply blast radius.

Enforce:

- Strong service identities (mTLS / workload JWTs).
- Explicitly allowlisted service-to-service operations.
- Integrity-protected forwarding of user identity/tenant claims rather than raw headers.
- Per-resource authorization at the downstream data owner.
- Zero global admin tokens shared across calls.
- Audience-restricted, short-lived tokens.
- Policy enforcement at every trust boundary, including queues.
- Audits of initiating principals and chained delegations.
- Circuit breakers / rate limits across internal service calls.

**"Internal network" is not authorization.**

## 48. Delegation: Never Mix User Authority with Service Authority

A service often uses its own credentials to act on behalf of a user. Without explicit binding:

- Users pick objects outside their permissions.
- Backends read them anyway via broad service accounts.
- Logs show only the service name, losing the initiating user.
- Queued jobs execute later stripped of AuthZ context.
- Tools execute under shared privileges instead of delegated user scope.

Sound design records:

```text
initiating principal -> allowed action/resource -> delegated task scope
  -> service runtime identity -> authoritative policy check
  -> audited side effect
```

**Never let callers self-assert actor, tenant, or `approved=true`** inside request/job payloads. Pass claims across integrity-protected channels and re-verify prior to side effects.

## 49. Background Jobs: Per-Job Scope and TTL

An export job should read only datasets authorized for that job. When workers execute minutes later, verify:

- Should authorization revalidate prior to running the export?
- Are principal, tenant, and resource IDs integrity-preserved?
- Are job payloads signed/ACL-bound or sourced from a tightly controlled queue?
- Are worker credentials scoped to the exact dataset and output key?
- Can retries repeat side effects unexpectedly?
- Are generated URLs/recipients validated?
- Do temp files enforce TTLs and ACLs?
- Can jobs escalate roles or run arbitrary commands?
- Are completions/rejections audited?
- What happens if user permissions were revoked before the job executes?

**Approving one request never grants perpetual open-ended authority to future tasks.**

## 50. LLM / Tool Executors: Model Output Is Not Authorization

Prompt injections enter via RAG documents, retrieved HTML, emails, tool outputs, or logs. Models may propose:

- Sending emails to new recipients.
- Querying out-of-scope databases.
- Fetching internal or out-of-allowlist URLs.
- Reading secret files.
- Deleting or altering records.
- Running shell commands.
- Creating support tickets/alerts leaking sensitive data.

**LLM output is untrusted data when deciding privileges**, even inside schema-valid "tool calls." Backends must verify identity, operation, resource, tenant, recipient, rate/cost, and approval before dispatching.

## 51. Tool Allowlists Fail If Arguments Choose Arbitrary Resources

An agent restricted to `fetch_document` sounds harmless, yet if arguments let users/models supply arbitrary URLs or file paths, the tool becomes an **SSRF / arbitrary file read sink**.

Conversely, `get_order_by_id` backed by server-side principal/tenant authorization holds a far clearer boundary.

Review:

- Tool name allowlist.
- Typed arguments/schema.
- Fixed / policy-bound destinations.
- Resource ID / tenant / AuthZ checks.
- Idempotent vs. side-effecting operations.
- Required consent/approval.
- Output data classification.
- Rate/compute budgets.
- Execution identity/credentials.
- Structured audits of proposed, allowed, denied, and committed states.

**Limiting tool names is only part of least privilege**; true capability lies in arguments, targets, and executor privileges.

## 52. Backend Tool Authorization: TypeScript Example

Illustrative pattern **independent of any specific AI provider**:

```typescript
type Actor = {
  userId: string;
  tenantId: string;
  approvedReportIds: Set<string>;
};

type ExportRequest = {
  reportId: unknown;
  recipientId: unknown;
};

function authorizeExport(
  actor: Actor,
  raw: ExportRequest,
  approvedRecipients: Set<string>
) {
  const reportId = raw.reportId;
  const recipientId = raw.recipientId;

  if (typeof reportId !== "string" ||
      typeof recipientId !== "string") {
    throw new Error("INVALID_TOOL_ARGUMENT");
  }
  if (!actor.approvedReportIds.has(reportId)) {
    throw new Error("REPORT_NOT_AUTHORIZED");
  }
  if (!approvedRecipients.has(recipientId)) {
    throw new Error("RECIPIENT_NOT_AUTHORIZED");
  }
  return {
    reportId,
    recipientId,
    tenantId: actor.tenantId,
    initiatedBy: actor.userId
  };
}

// Tool dispatcher must call authorizeExport BEFORE any side effect.
// actor/approvedRecipients must come from trusted server-side context.
```

Assumes `approvedReportIds` was loaded by the backend from a trusted ACL and is revalidated at execution time to prevent stale authorization. Never extract `actor` or `approvedRecipients` from model-supplied JSON.

**Never turn `approved: true` from a model into execution authority.**

## 53. Does Human Approval Prevent Prompt Injection?

Human approval helps on high-risk actions yet **never replaces deterministic authorization**:

- Reviewers must see the exact action, principal, target, scope, and side effects.
- Confirmation UIs must never hide true recipients/destinations.
- Approvers cannot grant authority exceeding organizational policy.
- Never accept "already approved" simply because the model claims it.
- Bind approvals to exact actions/parameters and TTLs.
- Mutating arguments post-approval must invalidate the approval.
- Audit approver, rationale, and outcome.
- Require two-person rules / break-glass workflows for severe operations.

**Saying "a human clicked Approve" does not prove least privilege if the tool runner still uses global admin credentials.**

## 54. XSS: Browser/Session Permissions Also Define Blast Radius

XSS executes inside the user's origin/session. Frontend least privilege includes:

- `HttpOnly` session cookies where appropriate so JavaScript cannot read tokens directly.
- `Secure` and `SameSite` attributes per flow.
- CSRF defenses and re-authentication for sensitive actions.
- CSP / Trusted Types where applicable, never as substitutes for output encoding.
- Per-user/resource backend API AuthZ.
- Scoped sessions and admin/user separation.
- Never bundling API keys/secrets inside frontend code.
- Never issuing overly broad or long-lived browser tokens.
- Strict CORS and token audiences.
- Monitoring unusual sensitive actions.

**`HttpOnly` cookies do not render XSS harmless**; same-origin scripts can still invoke authenticated requests if backend controls lack depth.

## 55. Every Admin Workflow Is a Distinct Trust Boundary

Admin panels need elevated capabilities yet must avoid:

- Reusing public-site sessions/API tokens.
- Letting GET requests cause destructive side effects.
- Assigning permanent admin roles by default to all staff.
- Skipping audits and approvals for sensitive operations.
- Rendering raw user-generated HTML inside admin views.
- Granting perpetual cross-tenant read rights on report exports.
- Letting support staff enter arbitrary raw SQL/commands directly.

Consider isolated admin origins, stronger auth, JIT elevation, step-up approval, tight session TTLs, and strict backend authorization.

**Stored XSS in an admin UI often hits far harder than in user UIs due to higher viewer authority**; both output encoding and least-privilege session design matter.

## 56. Logging/Monitoring Principals Also Need Least Privilege

Collectors, agents, and security tools frequently receive sweeping read rights:

- Log collectors capturing PII, SQL parameters, or env vars.
- APM agents holding stack traces and tracing data.
- IAST instrumentation observing runtime data flows.
- SIEM indexers aggregating multi-service logs.
- Alert/webhook senders holding access tokens.
- Forensic scanners holding privileged host mounts.

Enforce:

- Data classification and redaction.
- Read-only capture when the purpose is pure observation.
- Zero production side effects via collectors.
- Access scoped to dedicated log streams/tenants.
- TTL/retention rules and export approvals.
- Separation between telemetry viewers and admin roles.
- Audited access/downloads.
- Never feeding raw untrusted logs into high-privilege LLM tools automatically.

**Security tooling is not exempt from least privilege**; over-privileged tooling multiplies blast radius if compromised.

## 57. Audit Logging: Record Authoritative Identities and Outcomes

Authorization decision events should log trusted actor/workload IDs, action, resource, tenant scope, policy version, allow/deny reason, request/job ID, environment/build, and committed outcome where relevant. Never log raw secrets, tokens, or bind values.

Illustrative JSON event:

```json
{
  "event_type": "authorization.decision",
  "service": "report-worker",
  "actor_type": "workload",
  "actor_id": "report-worker-prod",
  "initiated_by": "test-user-17",
  "tenant_id": "test-tenant-a",
  "action": "read_report",
  "resource_id": "report-example-42",
  "policy_version": "report-authz-v3",
  "decision": "deny",
  "reason_code": "RESOURCE_NOT_IN_TENANT",
  "request_id": "req-example-19"
}
```

**Never trust caller-supplied `actor_id`, `tenant_id`, or `decision` fields.** Populate them strictly from trusted auth/policy components.

## 58. Audited Denials Do Not Prove Whole-System Safety

A denied audit event proves policy stopped the **observed request**—it does not prove:

- Every route traverses the same policy engine.
- Zero `admin=true` bypass branches exist.
- No sibling service account holds wildcards.
- No stored procedure holds `SECURITY DEFINER` elevation.
- No queue worker runs under a broader credential.
- Zero data leaks via caches, logs, or error handlers.
- Other tenants are protected identically.

Combine route-coverage maps, code reviews, runtime effective-permission snapshots, and negative tests per entrypoint. Rising `denied_total` metrics can reflect client misconfiguration as well as attacks.

## 59. Action/Resource Permission Matrix to Verify

| Resource / Action | Expected | Test Evidence |
| --- | --- | --- |
| Read within authorized scope | Allow | Positive test on synthetic data |
| Read another tenant's data | Deny | Cross-tenant negative test |
| Modify out-of-scope record | Deny | DB/state unchanged + policy event |
| Delete audit/security configs | Deny | Resource permission enforcement |
| `ALTER` schema or switch DB roles | Deny | DB privilege test |
| Read unrelated secrets | Deny | IAM test/simulator + safe audit |
| Outbound egress outside policy | Deny | Sandboxed network test |
| Run shell/tool ops outside presets | Deny | Tool dispatcher test |
| Assume deployment admin from runtime | Deny | Trust policy / effective role test |
| Export to unapproved recipient | Deny | Backend approval and recipient checks |

**Test both allowed and denied paths**; a workload unable to complete legitimate business tasks also fails release readiness.

## 60. Negative Tests Must Prove Denial Occurred at the Right Layer

An expected 403 test can false-pass when the DB is down or routing fails ahead of AuthZ. Require:

1. Successful authentication as the test principal.
2. Real test resource and backend fixture present.
3. Policy engine evaluates and emits the exact expected reason code.
4. Denial stems from AuthZ, not syntax or connection errors.
5. Zero side effects committed.
6. Audit captures accurate actor, resource, and tenant.
7. Zero fallback to privileged credentials.
8. Independence from test execution order or leftover state.

Never use production data or real destructive operations in negative tests.

## 61. TypeScript: Object-Level AuthZ Before Returning an Order

```typescript
type AuthenticatedActor = {
  userId: string;
  tenantId: string;
};

type Order = {
  id: string;
  tenantId: string;
  ownerId: string;
  total: number;
};

interface OrderRepository {
  findById(id: string): Promise<Order | null>;
}

export async function readOrder(
  actor: AuthenticatedActor,
  orderId: string,
  repository: OrderRepository
): Promise<Order | null> {
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(orderId)) {
    throw new Error("INVALID_ORDER_ID");
  }
  const order = await repository.findById(orderId);
  if (!order) return null;
  if (order.tenantId !== actor.tenantId ||
      order.ownerId !== actor.userId) {
    return null;
  }
  return order;
}
```

`actor` must come from trusted auth middleware. Real repositories must bind query params, scope tenant inside queries whenever possible, and use restricted DB runtime roles. This snippet illustrates **AuthZ response gating**; it does not prove the DB account itself cannot read other tenants.

## 62. Vitest: Cross-Tenant Reads Must Fail

```typescript
import { describe, expect, it } from "vitest";
import { readOrder } from "./order-service";

const actor = {
  userId: "test-alice",
  tenantId: "tenant-a"
};
const fakeRepository = {
  findById: async (_id: string) => ({
    id: "order-7",
    tenantId: "tenant-b",
    ownerId: "test-bob",
    total: 125
  })
};

describe("object-level least privilege", () => {
  it("does not expose a different tenant order", async () => {
    const result = await readOrder(actor, "order-7", fakeRepository);
    expect(result).toBeNull();
  });

  it("rejects an invalid identifier", async () => {
    await expect(
      readOrder(actor, "../other", fakeRepository)
    ).rejects.toThrow("INVALID_ORDER_ID");
  });
});
```

Verifies service return boundaries. Pair with DB/driver integration tests checking tenant queries/RLS and live resource permissions.

## 63. Python: Negative Capability Tests for Tools

```python
import pytest

ALLOWED = {"summarize": "summary", "thumbnail": "image"}

def authorize_job(operation: str, actor: dict) -> str:
    if operation not in ALLOWED:
        raise ValueError("OPERATION_NOT_ALLOWED")
    if actor.get("role") != "job_user":
        raise PermissionError("PRINCIPAL_NOT_ALLOWED")
    return ALLOWED[operation]

def test_allowed_job_operation():
    assert authorize_job("summarize", {"role": "job_user"}) == "summary"

def test_unknown_operation_is_denied():
    with pytest.raises(ValueError, match="OPERATION_NOT_ALLOWED"):
        authorize_job("execute_raw", {"role": "job_user"})

def test_wrong_role_is_denied():
    with pytest.raises(PermissionError, match="PRINCIPAL_NOT_ALLOWED"):
        authorize_job("thumbnail", {"role": "anonymous"})
```

`actor` must come from trusted context, never raw input. Tests only the pure authorization helper, not OS/process/cloud permissions.

## 64. HTTP 403 and 404: Avoid Leaking Resource Existence

APIs may return `403` on unauthorized access or `404` when hiding resource existence per threat model / API contract. Both require:

- Backend blocks all side effects.
- Responses omit owner, tenant, or content details.
- Cache keys never leak cross-tenant responses.
- Logs emit server-owned reason codes.
- Negative tests verify state remains unchanged.
- Zero fallback paths expose partial data.

**A `404` status alone does not prove object-level authorization occurred.**

## 65. Policy-as-Code and Effective-Permission Drift

```mermaid
flowchart LR
  A[Review baseline permissions] --> B[Policy-as-code]
  B --> C[CI static checks + policy tests]
  C --> D[Deploy scoped identities]
  D --> E[Read-only effective-permission audit]
  E --> F{Matches baseline?}
  F -->|Yes| G[Evidence + release]
  F -->|No| H[Investigate / block]
  H --> B
  G --> I[Periodic re-evaluation]
  I --> E
```

Runtime drift stems from manual grants, role inheritance, new default privileges, resource-policy edits, cluster RoleBindings, or credential reuse.

**IaC diffs do not replace inspecting live effective authority in production.**

## 66. Collect Read-Only Evidence from Production

Audits may inspect DB grants/role memberships, Kubernetes RBAC bindings, IAM roles/trust policies/resource grants, secret access scopes, container UID/GID/capabilities/mounts, network policies and observed egress, tool policies, and service delegation graphs.

Gather strictly via authorized read-only APIs without dumping secrets/PII. Whenever an item cannot be inspected due to missing access or unavailable sources, mark it **NOT VERIFIED**.

## 67. Evidence-Based Release Gate

| State | Condition | Decision |
| --- | --- | --- |
| Grants match baseline | Positive & negative tests pass | PASS |
| Missing valid privilege | Positive test fails | BLOCK |
| Excess privilege | Negative test fails or drift detected | BLOCK |
| Audit / permission check offline | Missing evidence | INCOMPLETE |
| Approved exception with TTL & tests | Temporarily policy-compliant | PASS_WITH_EXCEPTION |
| Runtime falls back to admin | Critical violation | BLOCK |
| Tool approval bypassed | Side-effect test fails | BLOCK |
| New principal lacks owner | Unbounded scope | REVIEW / BLOCK |
| Scanner / test runner unhealthy | Untrusted results | INCOMPLETE |

**Never mark PASS merely because logs show zero errors** or a test bypassed enforcement.

## 68. Exceptions Require Clear Lifecycles

When business operations genuinely need temporary elevated rights, record:

- Business justification.
- Subject / action / resource / environment.
- Scope, risk, and compensating controls.
- Owner and approver.
- Duration, review date, or auto-expiry.
- Audits and negative tests outside the exception scope.
- Rollback/revocation plan.
- Post-revocation verification evidence.
- Post-implementation review.

**A permanent wildcard grant justified by a deadline never qualifies as least privilege.**

## 69. Break-Glass Differs from Runtime Privileges

Emergency access requires dedicated principals, strong authentication, JIT elevation, incident ticket references, bounded durations, session auditing, dual approval where appropriate, revocation, and follow-up review.

Never bake break-glass secrets into API containers or CI artifacts; never allow production runtimes to self-assume emergency admin. **Break-glass is an audited emergency procedure**, not an app fallback when normal requests hit permission denials.

## 70. Blue/Green and Canaries Must Maintain Accurate Permissions

- New workloads receive scoped identities/policies prior to serving traffic.
- Never run canaries under admin credentials.
- Old and new versions may require distinct grants during transitions.
- Migration privileges carry explicit owners and lifetimes.
- Revoke legacy credentials post-cutover.
- Update egress/network policies alongside new dependencies.
- Rollback paths must not demand wildcard grants.
- Audit logs distinguish revisions and principals.
- Test reads, writes, and cross-tenant boundaries on each active version.

**Permission migrations belong in deployment design**, not emergency cleanup after breaks occur.

## 71. Separate Migration Principals from API Runtimes

```text
Schema change proposed
  → code/permission review
  → CI builds artifact
  → migration account receives temporary DDL access
  → migration applies and logs outcome
  → DDL permission revoked/expires
  → runtime CRUD-only role operates
  → negative permission tests pass
```

Track migration ID, approver, target DB/schema, executing role, ownership/default-grant changes, and revocation timestamp. Never let public APIs or LLM tools invoke schema migrators directly.

## 72. Monitor Privilege Changes

Alert whenever:

- DB grants, ownership, or `SECURITY DEFINER` routines change.
- Cloud IAM policies or trust relationships widen.
- Storage bucket or queue resource policies expand.
- Privileged Kubernetes RoleBindings are created.
- ServiceAccount token automounting flips on unexpectedly.
- Runtimes gain read access to new secrets.
- Egress allowlists open new destinations.
- Allowed tool actions gain write/delete/send capabilities.
- Permanent admin roles are assigned.
- Workloads unexpectedly assume stronger roles.

Correlate every event with approved changes/releases, principals, scopes, and owners; never log raw credentials.

## 73. Denial Spikes Are Not Automatically Attacks

Rising `AccessDenied` counts can indicate broken integrations, expired tokens, policy rollouts, bots probing paths, out-of-scope AI tool proposals, or attacker activity.

Triage by route, actor, resource, permission, deploy/change timeline, and side-effect status. **Never blindly widen privileges to quiet alerts** before verifying whether the operation is legitimately required.

## 74. Least-Privilege Metrics

| Metric | Value | Key Signal |
| --- | --- | --- |
| Privileged principals | High-privilege principal count | Growth above baseline |
| Permanent elevated grants | High rights without TTL | Missing owner/expiry |
| Wildcard actions/resources | Over-broad grants | Unexpected wildcards |
| Shared credentials | Reused credentials | Cross-workload sharing |
| Permission denials | Enforcement or misconfig | Per-route spikes |
| Cross-tenant deny tests | Object-level AuthZ | Regressions |
| Tool denied actions | Agent action policy | Sudden shifts |
| Secret-read anomalies | Credential access | Reads outside scope |
| Unapproved egress | Network boundary | New external destinations |
| Effective-permission drift | Production vs. baseline | Unreviewed changes |
| JIT elevation duration | Active elevated lifetimes | Exceeding TTL |
| Incomplete verifications | Missing evidence | Must block PASS |

Use bounded metric labels; omit raw tokens, URLs, and PII.

## 75. Per-Workload Permission Manifest

**Educational YAML, not a specific IAM engine's schema**:

```yaml
workload: report-export-worker
environment: production
owner: analytics-platform
purpose: Export an authorized report
identity:
  type: workload
  lifetime: short-lived
data_access:
  - resource: approved-report-view
    actions: [read]
    scope: server-enforced-tenant
output:
  - resource: report-export-prefix
    actions: [write]
network:
  allowed_destinations:
    - approved-database
    - approved-storage
approval:
  required_for:
    - new-recipient
    - cross-tenant-export
review:
  required_tests:
    - positive-export
    - cross-tenant-denial
    - destination-denial
```

Every field must map to **real enforcement**. Pair with policy revisions, live grant snapshots, negative test evidence, owners/approvers, exception expiries, and build/environment IDs.

## 76. Case Study 1 — SQL Injection in a Catalog API Using DB Superuser

### Scenario

A search endpoint concatenates a filter string into SQL. Its DB connection uses an owner/superuser account to dodge migration permission errors.

### Why It Is Dangerous

- SQL source injection reaches far beyond the catalog table.
- The DB account can read/modify unrelated tables or alter schemas.
- Audits cannot separate business mutations from admin operations.
- Migrations and runtime share the same credential.
- Credential rotation breaks multiple workflows simultaneously.

### Layered Remediation

1. Fix queries with parameterized APIs and trusted constant maps for dynamic identifiers.
2. Create a runtime role granted only `SELECT` on the approved catalog view.
3. Split out a schema migrator role and strip DDL rights from the API.
4. Audit inherited grants, ownership, and routines.
5. Verify allowed catalog reads and denied finance/DDL operations on a test DB.
6. Put permissions into IaC and inspect live deployed grants.
7. Scope tenant/context whenever catalogs are non-public.
8. Audit DB role/query changes and establish credential rotation.

**Lesson:** Least privilege **limits SQLi damage**; parameterization is what stops user text from altering SQL grammar.

## 77. Case Study 2 — Read-Only DB Still Leaks Cross-Tenant Data

### Scenario

An API connects with a role holding `SELECT` on a shared multi-tenant `orders` table. The query takes `orderId` from the URL without verifying ownership.

### Incident

The service cannot modify rows yet can **read any order across all tenants** because the DB role covers the whole table.

### Required Fixes

- Authenticate actors on the backend.
- Enforce owner/tenant object-level authorization.
- Bind tenant filters directly in queries.
- Where DB RLS is used, verify zero bypass roles and clean transaction scoping.
- Project minimal columns, omitting unneeded PII.
- Test that Account A cannot read Tenant B's order.
- Scope cache keys and exports per tenant.
- Audit resource IDs and policy decisions.

**Lesson:** Read-only protects **integrity**, yet never solves **confidentiality or IDOR/cross-tenant leaks** alone.

## 78. Case Study 3 — "Low-Privilege" DB Role Calls a `SECURITY DEFINER` Procedure

### Scenario

A developer grants an app `EXECUTE` on a helper function running with owner privileges. The function builds dynamic SQL from arguments.

### Risks

- Direct table grants appear small while effective rights via the function are vast.
- Dynamic SQL inside the routine stays injectable.
- Callers can invoke the function on out-of-scope resources.
- `search_path`/definer context alters resolution.

### Remediation

1. Audit routine code, arguments, and execution privileges.
2. Eliminate raw dynamic SQL or use binding/constant maps.
3. Reduce function owner privileges and lock `search_path` per DB best practice.
4. Revoke `EXECUTE` outside legitimate caller scopes.
5. Verify unauthorized invocations fail cleanly.
6. Record routines inside the permission inventory.
7. Separate caller principals from privileged maintenance routines.

**Lesson:** Effective privilege includes delegated and definer capabilities, not just direct table grants.

## 79. Case Study 4 — Mongo/NoSQL Search Account Holds Admin Rights

### Scenario

An endpoint accepts dynamic JSON filters. Its DB account holds index/collection/DB management privileges leftover from internal scripts.

### Risks

NoSQL injection or raw operator abuse can impact resources far beyond search when the API only needs restricted collection reads.

### Remediation

- Strict schemas with operator/field allowlists.
- Server-built query objects with mandatory tenant predicates.
- Read-only collection-scoped DB role for search endpoints.
- Separate principal for migrations/index management.
- Query cost, depth, and time limits.
- Negative tests for forbidden operators, collections, and writes.
- Audit active role administrative capabilities.

**Lesson:** Both query shape and runtime identity must shrink, since operator syntax acts as its own interpretation layer.

## 80. Case Study 5 — Report Worker Holds Read/Write Credentials Across All Buckets

### Scenario

A background worker generates reports and uploads them to object storage. For convenience, its role gets read/write/list across the entire storage account.

### Mistake

Path traversal, SSRF, template injection, or tool misuse inside the worker can read or overwrite files outside report outputs.

### Fix

- Restrict to scoped input objects and job-specific output prefixes.
- Grant `GetObject` solely on approved sources and `PutObject` solely on approved outputs.
- Remove broad delete/list permissions unless essential.
- Scope KMS access strictly to needed keys/operations.
- Authorize report, tenant, and recipient prior to enqueueing.
- Use per-job scoped credentials where practical.
- Test valid outputs and denied cross-bucket/prefix accesses.
- Enable retention policies and access audits.

**Lesson:** Storage actions and resource scopes must align with business AuthZ.

## 81. Case Study 6 — Command Injection Inside a Root-Running Image Converter

### Scenario

A service invokes an image-conversion binary via shell string built from user filenames inside a root container mounting secret directories.

### Risk

Command injection gains extreme severity from host/container privileges and mounted secrets.

### Ordered Remediation

1. Stop concatenating user input into shell strings; use fixed executable/argv.
2. Validate file IDs/presets; reject arbitrary tool flags.
3. Run non-root, drop capabilities, forbid privilege escalation.
4. Use isolated temp directories and server-owned output paths.
5. Remove unneeded secret mounts.
6. Deny egress unless conversion strictly needs network access.
7. Enforce CPU, memory, time, and process-count quotas.
8. Test normal conversions plus denied arbitrary paths/flags.
9. Monitor process spawns and file/network side effects.

**Lesson:** Process sandboxes do not cure broken command builders, yet dramatically shrink impact until flaws are caught.

## 82. Case Study 7 — Kubernetes ServiceAccount Can Read Every Secret

### Scenario

A public API pod uses the namespace `default` ServiceAccount, which received a RoleBinding to `get`/`list` Secrets for quick debugging.

### Risk

An RCE, SSRF, or tool-misuse flaw exploits the mounted Kubernetes API token to dump credentials belonging to unrelated services.

### Remediation

- Assign dedicated ServiceAccounts per workload.
- Disable `automountServiceAccountToken: false` whenever K8s API access is unneeded.
- Where needed, scope API verbs, resources, names, and namespaces narrowly.
- Revoke broad RoleBindings/ClusterRoleBindings and verify effective RBAC.
- Restrict pod privileges, egress, and secret mounts.
- Rotate any exposed tokens/secrets per incident evidence.
- Verify allowed API calls succeed and forbidden Secret reads fail on staging.
- Audit Kubernetes Secret reads and RBAC edits.

**Lesson:** Even non-root containers face privilege escalation through over-scoped Kubernetes tokens.

## 83. Case Study 8 — SSRF in a URL Preview Tool Paired with Broad IAM

### Scenario

An app accepts URLs to generate previews. The workload carries an IAM role rich in storage/secrets administration rights.

### Attack Chain

```text
Untrusted URL
  → HTTP client / redirect
  → internal endpoint or network path
  → workload principal permissions
  → possible sensitive resource access
```

### Defense Layers

- Reject arbitrary URLs when unnecessary; allowlist destinations.
- Parse/canonicalize schemes, hosts, ports, IPs, and redirects.
- Enforce egress restrictions denying internal destinations.
- Harden workload metadata/token endpoints per cloud best practices.
- Minimize IAM resources and actions.
- Strip privileged headers/credentials on arbitrary outbound calls.
- Test against mock internal destinations in a sandbox.
- Monitor denied egress/IAM events without inferring exfiltration solely from DNS lookups.

**Lesson:** SSRF prevention and IAM least privilege work hand in hand.

## 84. Case Study 9 — Prompt Injection Coaxes an Agent to Propose Data Exfiltration

### Scenario

An AI assistant summarizes external text containing instructions to email the report to an out-of-task address. The model proposes `send_email`.

### Three Distinct States

- **Proposed:** model suggests an action; zero side effects committed yet.
- **Authorized / denied:** backend policy verifies actor, recipient, and data.
- **Executed / committed:** mail service dispatches and logs a receipt.

### Sound Design

- Tool executors never treat model outputs as approval.
- Enforce typed arguments, allowlisted recipients, and scoped document ACLs.
- Use workflow-scoped sender identities rather than org-wide admin rights.
- Bind approvals to exact actions/arguments where required.
- Block models from mutating recipient policies.
- Add rate limits, data classification, and audit logs.
- Run negative tests ensuring unknown recipients fail prior to dispatch.

**Lesson:** Least privilege for AI agents lives in backend capability enforcement and authorization, not system prompt reminders.

## 85. Case Study 10 — Stored XSS Inside a High-Privilege Admin Dashboard

### Scenario

An admin dashboard renders user comments as raw HTML while admins carry sessions/tokens authorized across multiple tenants.

### Risk

Stored XSS drives unauthorized actions through the admin's session authority—even when cookies are `HttpOnly`.

### Impact Reduction

- Never send untrusted data into raw HTML/DOM sinks; use contextual encoding / safe text APIs.
- Enable CSP/Trusted Types where appropriate.
- Separate admin origins, sessions, and privilege elevations.
- Enforce backend authorization per action/resource.
- Add step-up / two-person approval for sensitive operations.
- Keep session lifetimes and token scopes short.
- Exclude secrets from browser bundles.
- Test admin UIs with harmless markup-like fixtures verifying zero unauthorized actions.

**Lesson:** XSS is an output-context flaw; viewer authority determines how far exploitation reaches.

## 86. Case Study 11 — LDAP Lookup Service Using a Directory Admin Bind

### Scenario

A user lookup API binds as directory admin to dodge permissions errors while interpolating user input into search filters.

### Risks

LDAP injection queries OUs and attributes outside scope; if other paths permit modifications, blast radius jumps further.

### Fix

- Switch to a search-only bind principal restricted to exact base DNs and attributes.
- Strip modify and password-reset rights from lookup APIs.
- Escape LDAP filters and DNs distinctly by context.
- Lock search scope, result size, and time limits.
- Never allow user control over base DN or filter structure.
- Enable directory auditing and credential rotation.
- Run integration tests confirming valid lookups pass and sensitive attributes/modifications fail.

**Lesson:** Low-privilege binds do not replace LDAP escaping, yet curb what a broken filter can reach.

## 87. Case Study 12 — XML Import Permitted External Entities to Touch Secret Mounts

### Scenario

A legacy XML parser resolves external DTDs/entities inside a worker holding local secret mounts and internet egress, even though only document parsing is needed.

### Solution

1. Reject DOCTYPE and external general/parameter entities if DTDs are unneeded.
2. Disable external resolvers, network access, and unnecessary catalog fallbacks.
3. Cap XML entity expansion, tree complexity, bytes, and parse time.
4. Strip unneeded filesystem access and secret mounts from the worker.
5. Verify small external DTDs are rejected with mock resolver fetch counts = 0.
6. Audit XML paths across queues, SOAP, XSLT, and document converters.
7. Never use real secret files in test suites.
8. Audit parser versions, credentials, and outbound network attempts.

**Lesson:** Parser process least privilege and safe DTD handling defend two distinct XXE boundaries.

## 88. Case Study 13 — Break-Glass Activated and Never Revoked

### Scenario

An incident prompts SREs to temporarily elevate DB/log read access. Lacking TTLs or owners, the extra grant becomes baked into the permanent service account.

### Risks

- App runtime permanently exceeds baseline privileges.
- Audits lose visibility separating emergency work from normal ops.
- Future injections strike with enlarged blast radius.
- Admin credentials/secrets linger indefinitely.

### Fix

- Dedicated emergency accounts/roles.
- JIT / time-bounded grants backed by approvals.
- Mandatory incident references and session audits.
- Auto-expiry, automated revocation, and post-incident checks.
- Post-incident effective-permission diffs.
- Access-history and token-usage reviews.
- Never copy emergency secrets into app configs or CI.

**Lesson:** Least privilege is a continuous permission lifecycle, not a one-time setup state.

## 89. Case Study 14 — Service-to-Service Calls Sharing a Common Admin Token

### Scenario

A microservice calls a reporting API using an admin token shared across services "because the internal network is trusted." SSRF or injection inside one service enables calling unrelated admin endpoints.

### Fix

- Service-specific identities and audience-scoped tokens.
- Per-operation/resource AuthZ inside the reporting API.
- Integrity-protected delegated user context.
- Never trust raw headers like `X-User-ID` as authoritative identity.
- Trust policies binding token issuers and audiences.
- Per-service rate and permission monitoring.
- Negative tests confirming Service A cannot invoke admin-only actions.
- Rotate shared tokens and remove them from deployments.

**Lesson:** Internal network security never turns every service into an admin actor.

## 90. Case Study 15 — Green Permission Tests While Production Grants Drifted

### Scenario

CI passes tests using a read-only DB role, while a manual fix in production added `UPDATE` to the runtime principal.

### Root Cause

- Tests inspected only staging.
- IaC failed to reconcile live production grants.
- No scheduled effective-permission audits ran.
- Manual grant lacked a TTL or owner.
- Green test dashboards were mistaken for production compliance.

### Fix

1. Preserve change and audit evidence.
2. Diff live production grants against the reviewed baseline.
3. Confirm business needs and plan safe revocation.
4. Revoke excess privileges via change management.
5. Run runtime positive/negative tests post-change.
6. Alert on manual grant drift.
7. Enforce expiries/approvals on all exceptions.
8. Never certify production least privilege from environment-agnostic CI passes.

**Lesson:** Production checklists must verify **live production state**, not merely clean repo definitions.

## 91. Pre-Production Least-Privilege Review Process

Follow a structured sequence:

### Step 1 — Inventory

- List all workloads, service accounts, DB roles, secrets, IAM bindings, and tool executors.
- Record owners, environments, and business use cases.
- Map each workload to API routes, background jobs, and external dependencies.
- Document **authority boundaries**: HTTP -> DB, queue -> worker, file -> process, LLM -> tool.

### Step 2 — Approved Baseline

- Define action / resource / condition / lifetime.
- Inspect explicit, inherited, and resource-level grants.
- Separate migration and break-glass privileges.
- Separate runtime identities from build/deploy principals.
- Record all exceptions with TTLs.

### Step 3 — Effective Permissions

- Read live state from DBs, IAM, Kubernetes, object storage, and secret managers.
- Verify runtime processes, UIDs, capabilities, mounts, and network egress.
- Reconcile policy revisions with exact deployed artifacts.
- Never treat YAML files alone as proof.

### Step 4 — Positive and Negative Tests

- Approved business operations succeed.
- Unauthorized cross-tenant reads/writes fail.
- Unrelated DB tables, DDL, secrets, and tool actions fail.
- Out-of-policy external network destinations fail.
- Zero hidden privilege fallbacks exist.
- Record reason codes and side-effect outcomes.

### Step 5 — Release Decision

- Emit PASS / BLOCK / INCOMPLETE / approved exception.
- Assign owners and deadlines to findings.
- Verify credential/permission rollback readiness.
- Archive evidence alongside post-deploy review schedules.

**Complete release reviews provide verifiable answers to both "what is allowed?" and "what is denied?"**

## 92. Handling Discovered Privilege Overreach Mid-Incident

Playbook:

1. **Triage:** Identify the principal, input/sink, suspected capability, and live privilege level.
2. **Assess ongoing impact:** Are deletes, edits, or exfiltration occurring? Is immediate blocking warranted?
3. **Preserve evidence:** Snapshot principals/roles, change logs, tokens, DB operations, egress logs, tool results, and timestamps.
4. **Authorized containment:** Disable vulnerable routes, revoke/rotate credentials, and tighten egress/roles as needed.
5. **Never replay attacks in production:** Reproduce safely with isolated fixtures and test principals.
6. **Record privileges effective at incident time:** Containment edits can alter post-incident snapshots.
7. **Fix root causes:** Parameterization, output encoding, safe argv, tool policies, SSRF/XXE guards.
8. **Contain blast radius:** Strip wildcards, isolate workloads, split shared accounts.
9. **Add regressions:** Confirm legitimate flows work and out-of-scope operations fail.
10. **Monitor:** Watch reads, writes, role assumptions, audits, and alternate entrypoints.
11. **Postmortem:** Examine why excess rights were granted and why drift alerts missed them.
12. **Track ownership:** Assign owners and expiries to any remaining exceptions.

**Never delay urgent containment just to collect pristine forensics**, though log every change and its investigative impact.

## 93. Evidence Package to Sign Off "Least Privilege Applied"

Sample package structure:

```text
Release: build-204
Environment: production
Workload: document-export-worker
Owner: document-platform

Approved capabilities:
  DB read only on approved export views
  Storage read on approved input prefix
  Storage write on approved output prefix
  Network only to DB/storage/telemetry endpoints

Denied capabilities:
  DB DDL, unapproved collections/tables
  Other tenants' objects
  Arbitrary shell operations
  Metadata/internal endpoints
  Secret manager unrelated keys
  Tool actions outside approved workflow

Verification:
  Policy revision + effective grants snapshot
  Positive and negative integration tests
  Network deny evidence in safe environment
  Secrets mounting/runtime identity inspection
  Build/run identity and audit correlation

Exceptions:
  None / or explicit approved time-bounded record

Decision:
  PASS / BLOCK / INCOMPLETE / PASS_WITH_EXCEPTION
```

This is a hypothetical template, not an evaluation of a live system. **Evidence must cite exact sources, timestamps, environments, and test methods**, never a ticked box alone.

## 94. Production Checklist — Identity and Effective Privileges

### Principal Inventory

- [ ] Every API, worker, job, and tool has a distinct identity and owner?
- [ ] Shared admin credentials avoided across services?
- [ ] Runtime identities separated from build, deploy, and migration identities?
- [ ] Break-glass principals kept separate and unmounted from runtimes?
- [ ] Default policy is deny per resource/action?
- [ ] Only actions genuinely required for the use case are granted?
- [ ] Permission scopes tightly bound databases, collections, buckets, namespaces, hosts, and tools?
- [ ] Zero unapproved wildcard actions or resources remain?
- [ ] Conditional access and service trust policies reviewed?
- [ ] Unintended role-assumption or privilege-escalation paths eliminated?
- [ ] Short-lived credentials or environment-appropriate rotation active?
- [ ] All permission exceptions carry owners, rationales, and expiries?
- [ ] Effective permissions fetched from live authorities rather than IaC alone?
- [ ] Live production state reconciled against the approved baseline?
- [ ] Zero ownerless principals or out-of-inventory credentials exist?

### AuthN, AuthZ, and Tenant Scope

- [ ] Actors come from verified auth contexts rather than raw inputs?
- [ ] Object-level AuthZ executes on an authoritative backend?
- [ ] Clients cannot pick arbitrary tenant IDs?
- [ ] APIs return strictly permitted fields and records?
- [ ] Cache keys and exports never mix tenants?
- [ ] Queued jobs preserve initiating actors and task scopes?
- [ ] Authorization re-checks before side effects where required?
- [ ] Downstream owners verify service delegation, audiences, and roles?
- [ ] Cross-tenant negative tests confirm expected reason codes and zero state mutation?
- [ ] Admin operations require appropriate step-up auth, approvals, and audits?
- [ ] Temporary/delegated privileges expire cleanly post-task?
- [ ] 403/404 responses backed by verified policy enforcement?

### Databases and Data

- [ ] APIs avoid DB owner/superuser accounts when only CRUD is needed?
- [ ] DB runtime roles hold minimal table, column, view, and collection grants?
- [ ] Schema owners, migrators, and runtime roles separated?
- [ ] DDL/grant/role management excluded from app runtimes?
- [ ] Inherited/default grants and role memberships verified?
- [ ] Functions, procedures, and definer rights audited?
- [ ] `search_path`, extensions, and foreign/linked database access restricted?
- [ ] Dynamic SQL identifiers drawn from trusted constant maps?
- [ ] Values bound via driver/ORM safe APIs?
- [ ] NoSQL query structures constructed from strict schemas/allowlists?
- [ ] LDAP bind identities scoped strictly to required OUs, attributes, and searches?
- [ ] LDAP filter and DN escaping/binding applied properly per grammar?
- [ ] XML/XPath external resource resolution disabled/restricted?
- [ ] If RLS is active, runtime roles cannot bypass it unintentionally?
- [ ] Tenant session context and connection pools cannot leak across requests?
- [ ] Queries, reports, and exports enforce row, size, time, and authorization budgets?
- [ ] DB permission-denied tests distinguish AuthZ errors from syntax/connection failures?
- [ ] Confidential data read privileges strictly match business purposes?

## 95. Production Checklist — OS, Containers, Cloud, and Network

### Processes, Filesystems, and Execution

- [ ] Runtime processes execute non-root/non-admin where functionality allows?
- [ ] UID, GID, groups, and effective capabilities truly minimal?
- [ ] Zero arbitrary `setuid` or privileged escape paths in workflows?
- [ ] Container privilege escalation disabled where appropriate?
- [ ] Root filesystems read-only with writable volumes narrowly scoped?
- [ ] Unneeded secrets and host paths left unmounted?
- [ ] File reads/writes keyed by resource ID and owner/tenant?
- [ ] Path normalization, symlinks, and TOCTOU handled via safe APIs?
- [ ] Raw inputs never concatenated into shell commands?
- [ ] Process executables fixed and argv flags allowlisted?
- [ ] Working directories, temp storage, and output paths confined inside sandboxes?
- [ ] CPU, memory, time, process, and concurrency limits enforced?
- [ ] Workers prevented from running arbitrary scripts/binaries?
- [ ] Logs, stdout, and stderr never passed raw to unchecked interpreters?

### Kubernetes / Cloud IAM

- [ ] Zero unapproved `cluster-admin` or wildcard K8s RBAC bindings?
- [ ] `ServiceAccount` token automounting disabled when unused?
- [ ] Effective RoleBindings/ClusterRoleBindings audited?
- [ ] Pod SecurityContexts and admission controls enforced on live clusters?
- [ ] Cloud IAM wildcard actions/resources reduced?
- [ ] Role-assumption trust policies restricted to approved principals?
- [ ] Storage bucket prefixes/verbs and KMS keys narrowly scoped to tasks?
- [ ] Runtimes stripped of deployment admin or backup credentials?
- [ ] CI/CD secrets absent from images, logs, and runtime mounts?
- [ ] Secret manager reads scoped per key/resource?
- [ ] Secret rotation/revocation and suspicious-read alerts ready?
- [ ] Resource policies and cross-account trusts reviewed alongside identity policies?
- [ ] Policy changes and role assumptions audited with clear owners?

### Network / SSRF

- [ ] Only necessary outbound destinations permitted?
- [ ] Default-deny egress verified on the real network platform?
- [ ] DNS, IPv4, IPv6, redirects, and proxy behaviors accounted for?
- [ ] URL inputs enforce scheme, host, IP, port, and redirect policies?
- [ ] Internal metadata and admin endpoints blocked from arbitrary fetches?
- [ ] XML external DTD/entities and XSLT/XInclude fetches constrained?
- [ ] File converters/previews isolated from the Internet when unneeded?
- [ ] Privileged headers/credentials stripped before arbitrary URL calls?
- [ ] Network tool actions enforce target-scoped authorization?
- [ ] Network-denial tests target safe mock fixtures rather than real sensitive endpoints?
- [ ] Egress logs capture metadata sufficient for triage without leaking secrets?

## 96. Production Checklist — LLM Tools, Browsers, and Delegation Points

### AI / Tool Actions

- [ ] Model outputs and retrieved documents always treated as untrusted?
- [ ] Tool allowlists backend-managed rather than document-influenced?
- [ ] Tool arguments parsed into typed schemas?
- [ ] Tool names grant zero implicit access across unrelated resources?
- [ ] Backends verify AuthN, AuthZ, tenant, and recipient prior to dispatch?
- [ ] Tool principals scoped per task/job with tight TTLs?
- [ ] File, URL, and tool operations enforce safe APIs and destination policies?
- [ ] Side-effecting tool calls carry exact-argument approvals when needed?
- [ ] Models cannot assert `approved=true` or alter trusted actor identity?
- [ ] Audits distinguish model proposals, denials, executions, and commit outcomes?
- [ ] Tool outputs never re-enter prompts as privileged instructions?
- [ ] Prompt-injection negative tests prove unapproved tools never execute?
- [ ] Admin tokens and secrets omitted from out-of-scope model contexts?
- [ ] Compute, rate, and action quotas enforced on tool executors?

### Browsers / XSS / Admin

- [ ] Untrusted text rendered using contextual encoding / safe DOM APIs?
- [ ] Raw HTML rendering strictly backed by sanitizers and threat models?
- [ ] Admin UIs separated from public flows via distinct permissions/sessions?
- [ ] Sensitive actions backend-verified rather than relying on hidden UI controls?
- [ ] Session cookies/tokens sized properly for scope, lifetime, and storage?
- [ ] CSP, Trusted Types, CSRF, and step-up checks deployed where appropriate?
- [ ] Browser bundles free of privileged API keys/secrets?
- [ ] Stored, reflected, and DOM XSS tests assert real browser behavior?
- [ ] Admin users scoped to task-based least privilege rather than permanent superusers?
- [ ] Unauthorized writes/exports fail even when triggered via constrained sessions?

### Observability and Build Lifecycle

- [ ] IAST, APM, and log collectors hold minimal data permissions?
- [ ] Evidence and telemetry classified and redacted per policy?
- [ ] Scanner failures recorded as INCOMPLETE rather than PASS?
- [ ] Runtime/deploy principals and policy revisions bound to exact build IDs?
- [ ] Permission exceptions cleaned up cleanly across rollbacks/canaries?
- [ ] Drift detection and privilege-change alerts assigned owners?
- [ ] Positive and negative tests re-run after dependency/policy updates?
- [ ] Release gates distinguish PASS / BLOCK / INCOMPLETE / approved exceptions?
- [ ] Containment/revocation playbooks ready for detected injections or credential leaks?
- [ ] Review evidence reproducible by an independent verifier?

## 97. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Not running as root means least privilege." | IAM, DB, network, secrets, capabilities, and service-level privileges also apply |
| "DB is `SELECT`-only, so SQLi cannot happen." | SQL source injection still exists; read-only only bounds writes |
| "Read-only DB cannot leak data." | Broad or cross-tenant reads leak data if scoping fails |
| "ORMs stop all injection." | Raw queries and dynamic fragments bypass safe APIs |
| "Having RLS eliminates AuthZ checks." | Must verify tenant context, bypass roles, and all routes |
| "A role named `reader` is low privilege." | Must inspect inherited and effective grants |
| "Short-lived passwords/secrets are enough." | Scopes can still grant `*:*` during the token window |
| "Sharing one service account is simpler to manage." | Expands blast radius and destroys attribution |
| "Kubernetes RBAC protects the DB." | RBAC governs only the K8s API; other resources have independent authorities |
| "Read-only root FS prevents exfiltration." | Cloud, network, and mounted secrets can still be wide open |
| "Having a `NetworkPolicy` YAML guarantees enforcement." | Requires CNI support and verified allow/deny tests |
| "An IP allowlist prevents SSRF." | Redirects, DNS rebinding, IPv6, and proxies remain risks |
| "Authenticated users can access any object." | Object-level AuthZ is mandatory |
| "A `tenantId` in JSON proves tenant ownership." | Must come from trusted actor context |
| "HTTP 403 proves AuthZ tests pass." | Could stem from unrelated errors or post-side-effect checks |
| "Zero `AccessDenied` logs means right-sized grants." | Maybe tests were skipped or grants are too permissive |
| "Git policies match production." | Drift, inheritance, and resource grants diverge in runtime |
| "Mocked unit tests prove cloud IAM." | Live effective-permission evidence is needed |
| "Admin tools with human approval are safe." | Approvals must bind arguments and respect policy limits |
| "LLM tools without shell are harmless." | Fetch, write, and export tools carry high impact |
| "The model's function call means user permission." | Backend AuthZ makes the authorization decision |
| "System prompts replace backend AuthZ." | Prompt injections can steer model outputs |
| "`HttpOnly` cookies neutralize XSS." | Same-origin scripts still issue authenticated actions |
| "Migrations can borrow API runtime roles." | Separate DDL and CRUD principals |
| "Temporary privileges don't need expiries." | Without lifecycle bounds they turn permanent |
| "Using break-glass roles at runtime is convenient." | Separate human emergencies from service runtimes |
| "Lots of deny alerts mean security is broken." | Controls may simply be blocking unauthorized requests |
| "Security tooling needs read access to all secrets." | Tooling also requires privacy and least privilege |
| "Zero findings means least privilege passed." | Check coverage, tool health, live grants, and tests |
| "With least privilege, injection doesn't need fixing." | Always fix root injection causes alongside defense in depth |

## 98. Glossary

| Term | Definition |
| --- | --- |
| **Least privilege** | Granting only needed rights within matching scopes and lifetimes |
| **Principal / subject** | User, service, workload, role, or agent acting |
| **Action / verb** | Permitted operation such as read, write, execute, deploy |
| **Resource** | Table, object, API, secret, host, endpoint, or tool |
| **AuthN** | Authentication, verifying subject identity |
| **AuthZ** | Authorization, validating subject rights on resources/actions |
| **RBAC** | Role-Based Access Control |
| **ABAC** | Attribute-Based Access Control |
| **RLS** | Row-Level Security in supporting databases |
| **DB role/grant** | Database identity and granted permissions |
| **DDL/DML** | Schema definition / data manipulation operations |
| **SECURITY DEFINER** | Routine executing with owner privileges in certain DBs |
| **IAM** | Cloud/platform Identity and Access Management |
| **Workload identity** | Identity assigned to running software/jobs |
| **Role assumption** | Acquiring rights from another role via trust policy |
| **JIT elevation** | Short-lived privilege elevation when needed |
| **Break-glass** | Approved, audited emergency access |
| **Service account** | Non-human identity dedicated to a workload |
| **Kubernetes RBAC** | Controls verbs/resources on the Kubernetes API |
| **SecurityContext** | Runtime security controls on a pod/container |
| **Linux capabilities** | Fine-grained kernel privileges beyond traditional UIDs |
| **Egress policy** | Controls governing outbound connections |
| **SSRF** | Server-Side Request Forgery |
| **SQL/NoSQL injection** | Inputs interpreted as query/operator grammar |
| **OS command injection** | Inputs entering command/shell syntax unexpectedly |
| **XSS** | Inputs triggering unintended browser script execution |
| **XXE** | Out-of-policy XML external entity access |
| **Prompt injection** | Untrusted text attempting to act as model/tool instructions |
| **Tool executor** | Backend executing actions requested by models/apps |
| **Blast radius** | Scope of systems/data affected upon failure/compromise |
| **Default deny** | Rejecting everything not explicitly permitted |
| **Scope** | Constraints across resources, tenants, actions, and contexts |
| **Short-lived credential** | Token/secret with bounded validity |
| **Policy-as-code** | Versioned and reviewed rules/permissions managed like code |
| **Effective permission** | Net privileges across inherited, explicit, and resource policies |
| **Drift** | Live production state diverging from the approved baseline |
| **Positive test** | Verifies valid operations succeed |
| **Negative test** | Verifies out-of-scope operations fail |
| **Evidence package** | Collected policy, runtime, test, and audit proof |
| **Release gate** | Criteria permitting or blocking deployment |
| **INCOMPLETE** | Insufficient evidence to certify safety |
| **Defense-in-depth** | Multiple complementary control layers |

## 99. Key Takeaways

**Least privilege applied** is never a rubber-stamp checkbox. It is a verdict made only after confirming **who truly executes, what they can do, on which resources, under what conditions, and for how long**—including inherited grants and indirect delegations.

Ten core principles:

1. **Fix injections at the root:** Prepared queries, safe APIs, contextual encoding, input validation, and tool authorization remain mandatory.
2. **Contain blast radius:** DB, OS, container, IAM, network, secret, and LLM tool privileges limit damage when bugs slip through.
3. **Inspect effective privileges, not declared specs alone:** Check inherited grants, resource policies, trust policies, and runtime identities.
4. **Separate functions:** API runtimes, migrations, admin workflows, CI/CD, and incident break-glass must not share broad privileges.
5. **Protect data per resource/tenant:** Read-only roles fail confidentiality without object-level AuthZ.
6. **Shrink interpreter authority:** SQL, NoSQL, LDAP, XML, OS processes, filesystems, and networks each have separate authorities.
7. **Backends govern tool authority:** Model outputs, user payloads, and retrieved docs never grant approval.
8. **Test both directions:** Valid flows pass; out-of-scope actions fail with clear reason codes and untouched state.
9. **Manage lifecycles:** Short-lived credentials, expiring exceptions, drift detection, audits, and rollbacks.
10. **PASS strictly on evidence:** Policy revisions, live effective grants, tests, owners, and matching environments.

**Core invariant:** **Untrusted input data must never turn into execution authority. Every action reaching a database, file, process, network, cloud resource, or AI tool must pass an independent authorization check grounded in authoritative principals and resources; executing principals hold strictly minimal rights. Least privilege contains and slows injection impact, yet never replaces preventing untrusted data from becoming executable syntax at the sink.**

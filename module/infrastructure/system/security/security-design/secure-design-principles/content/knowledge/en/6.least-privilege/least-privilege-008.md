# Avoiding Root Accounts or Global Permissions Under Least Privilege

An account holding **root**, **superuser**, **Owner**, **Administrator**, or **organization-wide** permissions can do far more than any single routine task requires. If that account's credentials leak, an application bug occurs, or an operator runs the wrong command, blast radius can spread from one resource across the entire system.

**Least Privilege** requires every user, process, service, and automated task to receive only **the permissions needed to complete authorized work**, on **the right resource scope**, and **for the required duration**. For the *Secure Design Principles* module, this minimizes attack surface, limits damage when a trust boundary is crossed, and supports secure defaults and defense in depth right from architectural design.

This lesson focuses on the practical question: **how do we avoid using root or global permissions for daily operations while still operating, deploying, and handling incidents safely?**

## 1. Why Must Root and Global Permissions Be Restricted?

In Linux/Unix, the **root** account typically has UID 0 and broad OS administrative rights. In databases, a **superuser** can bypass many normal authorization rules. On cloud platforms, a **cloud account root** or broad admin role can manage resources, access policies, and sometimes security controls themselves. In Kubernetes, the **cluster-admin** role holds cluster-wide control.

These concepts are **not strictly equivalent**: root inside a container is not automatically root on the host; cloud IAM permissions are not OS root privileges. Yet they raise the same question to evaluate: **if this identity is abused, which resources and functions can it affect?**

### Three common consequences of overly broad permissions

1. **Wide intrusion spread:** an attacker compromises a reporting account yet can read all buckets, alter policies, delete backups, or create extra privileged accounts.
2. **Magnified mistakes:** a task meant to delete temp files running as root can wipe critical data or alter system configurations.
3. **Difficult auditing and revocation:** multiple humans sharing an admin account or services holding a global token obscures who did what, and revoking access disrupts unrelated functions.

**Design principle:** permissions must attach to **business purpose**, rather than granting strong permissions for "convenience", "to avoid permission denied errors", or "in case needed later".

## 2. Least Privilege Has Multiple Dimensions

Least privilege is more than picking a `viewer` role over `admin`. A permission decision must answer all of these dimensions:

| Dimension | Verification Question | Narrow Permission Example |
| --- | --- | --- |
| **Subject (who)** | Which human, service, or task identity genuinely needs access? | `report-exporter` has its own identity, not using an admin's account |
| **Action (what)** | Need to read, create, update, delete, or administer policies? | Only `read` and `create export`, not `delete` or `grant permission` |
| **Resource (where)** | Which project, folder, table, bucket, or tenant does access cover? | Only the `exports/approved/` folder of one permitted store |
| **Time (when)** | How long must the permission exist? | Elevated rights expire after an approved maintenance session |
| **Context (under what conditions)** | Is MFA, managed device, work state, or approval required? | Data export allowed only when session meets auth policy and task is approved |
| **Delegation capability** | May the identity create or grant further permissions? | Worker executes work only, cannot create admin accounts |

A service allowed to read all data without writing **still holds overly broad permissions** if its task only requires reading one subset of records. Similarly, permissions on the right resource that never expire may become inappropriate once work finishes.

### Distinguishing related mechanisms

- **RBAC (Role-Based Access Control):** groups permissions into task-aligned roles such as "report viewer" or "payment approver". Avoid overly broad roles created solely for convenience.
- **ABAC (Attribute-Based Access Control):** additionally checks attributes such as organization, owner, resource state, or time. Attributes affecting access must come from trusted sources.
- **Scoped credentials:** tokens or identities restricted to needed actions/resources; avoid one shared secret across all services.
- **JIT/JEA (Just-In-Time/Just-Enough Administration):** grants only needed admin rights at the needed moment, bounded in duration and scope.
- **Separation of Duties:** splits proposer, approver, and executor for high-risk changes so one account cannot both initiate and self-approve every action.

These mechanisms can work together. However, having RBAC or an IAM system does not prove least privilege if the default role remains `Administrator` or every service shares the same role.

## 3. Common Areas Where Global Permissions Are Abused

| Context | Practice to Avoid | Better Design Decision |
| --- | --- | --- |
| Linux Server | Running web apps or long-lived workers as root | Dedicated system account with read/write limited to needed directories and devices |
| Cloud | Using root/owner account for daily work, embedding full-privilege access keys in apps | Dedicated workload identities and IAM roles bound to allowed actions and resources |
| Kubernetes | Running all workloads under `cluster-admin` or over-privileged default service accounts | Per-workload service accounts, namespace/resource/action RBAC, restricted container privileges |
| Database | Web app connecting as DB superuser, or one account altering schemas and reading all tables | Separate migration and runtime accounts; `SELECT/INSERT/UPDATE` only on needed tables |
| CI/CD | Build pipeline holding production deploy rights, IAM edits, and full resource deletion | Separate build/test/deploy rights, scoped by environment and allowed changes only |
| Object Storage | Service handling one folder holding read/delete across the whole bucket | Grant only required actions and object prefixes; buckets private by default |
| Support Tools | Support agents viewing all customer data to solve one ticket | Ticket/tenant-scoped access, masked sensitive fields, expiration, and access trails |
| Scheduled Jobs | Backup job using a token able to delete both source data and backups | Dedicated identity, write-only backup per policy, separate delete rights |

**Watch out:** A "read-only" system still must restrict **what may be read**. For personal data or multi-tenant data, global read access can cause severe damage even without write rights.

## 4. Workflow to Transition from Global to Minimal Permissions

### Step 1: List tasks and data genuinely needed

Analyze each usage flow:

1. **Who executes?** End user, service, worker, deployment tool, or operator.
2. **What action?** E.g., `report.read`, `invoice.create`, `schema.migrate`, `secret.rotate`.
3. **Where?** Tenant, project, resource ID, table, bucket, namespace, or host.
4. **When?** Scheduled, per-request, during a deployment window, or during an incident.
5. **What happens if abused?** Cross-tenant reads, record deletion, secret theft, or access-control tampering.

Record findings as a **subject – action – resource – condition matrix**, rather than describing one generic "backend" role for everything.

### Step 2: Identify trust boundaries

For instance, untrusted browsers send requests to an API; the API uses a service identity toward the DB and object store; CI/CD pipelines publish deployments. Every handoff point needs an appropriate identity and policy.

Never let clients self-assert `role=admin` or `tenantId` as proof of permission. Avoid forwarding full admin tokens from APIs to queues or workers when the task only needs to read one resource. User permissions to **initiate** a task and service account permissions to **execute** it are two separate decisions.

### Step 3: Create separate identities and roles per task

Separate at least these identity classes:

- **Runtime:** read/write application data within business scope.
- **Migration:** alter schemas or configs during release workflows, lacking standing runtime activity.
- **Deploy:** update app versions in permitted environments, lacking default customer data access.
- **Monitoring:** read required metrics/logs, lacking rights to alter production resources.
- **Emergency administration:** activated via dedicated workflow, limited in users and duration.

One powerful identity shared across all five purposes turns every access path into a high-risk path. Separation of responsibilities limits impact if one path is compromised.

### Step 4: Default deny, grant specific permissions

Start from a **no-access** policy and add permissions per verified task. Apply tenant, action, state, environment, and time conditions where appropriate. Never treat a policy-lookup error as grounds to escalate privileges.

If a task reports missing permissions, identify **which exact permission is needed and where**, then add that exact permission. Never resolve every `permission denied` error by assigning `admin` or `*:*`.

### Step 5: Bound duration and prevent privilege accumulation

Elevated permissions for maintenance should be granted briefly, tied to personal identities and work tickets. When staff switch roles, projects conclude, or workloads retire, revoke matching permissions and credentials.

Use workload identities or short-lived tokens where infrastructure supports them; store secrets in a proper secrets manager rather than repositories, logs, public environment variables, or shared scripts.

### Step 6: Verify and monitor effective permissions

Review both granted permission lists **and** real behavior under normal conditions, component failures, and deliberate out-of-scope attempts. Add alerts for special-privilege usage, sudden privilege spikes, and unusual policy changes.

**Example matrix for a reporting application**

| Identity | Permissions to Grant | Permissions to Deny | Scope |
| --- | --- | --- | --- |
| `report-api` | Read report metadata for verified tenant | Delete buckets, edit IAM, migrate DB | Runtime API |
| `report-exporter` | Read report data within valid job scope; write output files in allowed zone | Read other tenants, delete backups, edit policies | Per-job and per-tenant worker |
| `schema-migrator` | Run approved migrations | Log in to serve daily user requests | Deployment sessions only |
| `release-agent` | Update app version in specified environment | Read customer data, assign global IAM roles | Per-environment deployment rights |
| `incident-admin` | Approved remediation actions | Unaudited free-form operations | Temporary rights, individual identity |

## 5. Practical Configuration Examples

The configs below demonstrate **permission-scoping concepts**; using them in production requires checking exact platform, version, access needs, paths, and operational constraints. Never copy samples blindly to replace application-level authorization checks.

### 5.1. Linux: application process running under a dedicated identity

Suppose a periodic worker generates reports and only needs to write to `/var/lib/report-worker`. Instead of running the entire app as UID 0, configure the service with an unprivileged `report-worker` account:

```ini
# Illustrates the [Service] section in a systemd unit;
# accounts and directories must be created/permissioned properly at deployment.
[Service]
User=report-worker
Group=report-worker
WorkingDirectory=/opt/report-worker
ExecStart=/opt/report-worker/bin/worker

# Restrict gaining new privileges and modifiable system areas.
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/var/lib/report-worker
```

Hardening options must be tested on the target OS version and deployment setup. Setting `User=` alone is insufficient if code directories, secret keys, or resources of that account remain overly permissive. Check **file permissions, groups, sockets, network, devices, secrets, and child commands** invoked by the process.

Maintenance tasks genuinely needing system privileges can run via **specific elevation mechanisms** instead of leaving the entire web server running permanently as root. For example, a controlled operator can use `sudo` to run only an approved command.

```bash
# Illustration: verify identity and permissions before maintenance.
id
sudo -l

# One specific admin command, only when permitted by sudo policy.
sudo systemctl restart report-worker.service
```

Never configure `sudo ALL=(ALL) NOPASSWD: ALL` globally just for a service restart. When permitting specific commands, evaluate **arguments, environment, subshell spawning, and binary editability**: a seemingly narrow command that accepts arbitrary config files or runs other programs can still open an escalation path.

### 5.2. Containers/Kubernetes: distinguishing UID from cluster permissions

Running container processes with a non-zero UID reduces risk in many cases, yet distinguish two layers:

1. **In-container privileges:** UID, Linux capabilities, privilege escalation flags, writable paths, and mounts.
2. **Kubernetes control-plane privileges:** whether the service account may read secrets, create pods, edit deployments, or access namespaces or the entire cluster.

Not running as root inside a container **does not automatically** remove cluster-admin rights if the service account remains overly powerful. Conversely, a UID 0 process inside a container does not inherently hold full host privileges; real impact depends on isolation, mounts, capabilities, and runtime configuration.

Example Pod configuration for a worker needing no Kubernetes API access:

```yaml
# Illustrative config; add image/volumes fitting the workload.
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: example/report-worker:1.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

If the app needs temp files, supply **scoped volumes and writable paths** rather than stripping all protections. If the worker truly needs to call the Kubernetes API, assign a dedicated service account with Role/RoleBinding scoped to exact **verbs, resources, and namespace**; never default to a ClusterRoleBinding to `cluster-admin`.

Example Role permitting only **reading one ConfigMap** in a namespace, without listing secrets or modifying workloads:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-config-reader
  namespace: reports
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-settings"]
    verbs: ["get"]
```

This Role **grants no permissions to any service account yet**; using it requires a separate RoleBinding to the exact service account. The example shows a narrow permission and does not imply ConfigMaps are suitable for storing secrets. Inspect effective permissions of the workload's identity, especially when inherited via other bindings.

### 5.3. Cloud IAM: restricting actions and objects

Suppose a service only needs to **read approved report files** in one object-storage prefix. Illustrative policy in S3 IAM syntax:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadApprovedExportsOnly",
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": [
        "arn:aws:s3:::example-report-bucket/exports/approved/*"
      ]
    }
  ]
}
```

Meaning:

- Permits only reading objects via `GetObject`, denying deletion, writes, or bucket policy edits.
- Resource binds to **one specific prefix** rather than the whole bucket or all resources.
- This is a narrow *allow* example; effective access also depends on resource policies, explicit denies, organizational controls, encryption keys, and other conditions.

Never blindly add `s3:*` or `Resource: "*"` when an authorization error occurs. If `ListBucket` or encryption key rights are needed, identify the **exact action, matching resource type, and needed conditions**. Use workload identities and short-lived credentials appropriately, keeping broad keys out of source code and shared environment variables.

**In multi-tenant systems:** a service-level prefix may not suffice for cross-tenant isolation. Add tenant/resource constraints at authorization points and data controls, avoiding letting apps read all tenants based purely on client-sent input variables.

### 5.4. Database: separating runtime from superuser

Suppose a reporting app only queries a published summary table, while schema migrations run in a separate pipeline. The runtime account does not need superuser:

```sql
-- PostgreSQL illustration: GRANT executed by an authorized admin account.
-- report_runtime is a LOGIN role created via a separate process.
CREATE ROLE report_reader NOLOGIN;
GRANT USAGE ON SCHEMA reports TO report_reader;
GRANT SELECT ON TABLE reports.published_summary TO report_reader;
GRANT report_reader TO report_runtime;
```

Do not grant `SUPERUSER`, `CREATEDB`, `CREATEROLE`, schema edits, or access to all tables for runtime simply because deployments once ran migrations. In multi-tenant systems, `SELECT` on a table can still be overly broad: design **object-level authorization and data isolation**, such as scoped queries and row-level protection policies where fitting.

This example does not establish tenant separation by itself. Moreover, effective permissions depend on other grants, inherited roles, and existing policies. Inspect **effective privileges** rather than only looking at the most recent grant statements.

### 5.5. CI/CD: separating build from deployment

A pull-request test job typically needs only to read code and run tests. If that same job holds production deploy tokens, an attacker can exploit build scripts or dependencies to abuse the token.

A better design:

```mermaid
flowchart LR
    PR["Pull request / untrusted source"] --> B["Build & test job<br/>minimal read rights"]
    B --> A["Verified artifact"]
    A --> G{"Release gates<br/>and approval"}
    G -->|"Pass"| D["Deploy job<br/>dedicated identity, per-environment rights"]
    G -->|"Fail"| S["Stop"]
    D --> P["Permitted environment"]
```

Deployment workflows should not carry full cloud-account admin rights. If deployment only updates one service, the deploy role should be constrained to that service/environment; IAM changes, customer data reads, or backup deletions require separate evaluation. When jobs need temporary rights, ensure trusted job triggers, proper approval rules, and credentials never leaking into logs or artifacts.

## 6. End-to-End Example: Report Processing in a Multi-Org SaaS

### Context and risks

A SaaS product serves organizations A and B. Users click "Export Report"; the API creates a job, and a worker queries data, writes output files, and supplies controlled download links.

**High-risk initial design:** API and worker share one cloud account with admin rights over all buckets; DB connects as superuser; jobs accept `tenantId` straight from the client. If the worker is exploited or a job parameter is tampered with, it can read B's data, delete buckets, or alter configs to maintain persistence.

**Least-privilege design:**

```mermaid
flowchart LR
    U["User / client"] -->|"Request with session"| API["API: auth and report permissions"]
    API -->|"Job with subject, tenant,<br/>resource, and action"| Q["Queue"]
    Q --> W["Dedicated-identity worker"]
    W -->|"Narrow query rights"| DB[("Restricted database")]
    W -->|"Create files only in allowed zone"| O[("Private object storage")]
    API -->|"Check download rights"| O
    API --> L["Security events"]
    W --> L
```

In this model:

1. **User:** must be authenticated and authorized to export the specific report of the allowed tenant; `tenantId` comes from the verified session, never client-asserted flags.
2. **API:** authorized to create jobs and read needed metadata; needs no cloud admin role or global file-delete rights.
3. **Worker:** uses a dedicated identity, allowed only to read authorized data sources and write results within scope; never uses operator production credentials.
4. **DB:** runtime lacks superuser and cannot alter authorization policies; data layer supports tenant isolation per architecture.
5. **Storage:** private by default; never uses accounts with full read/delete rights when only writing output files to an allowed zone.
6. **File download path:** verifies recipient permissions and object scope; temporary links (if used) carry appropriate expiry, object target, and scope.

**Model limitation:** granting a worker access on a shared bucket can still allow cross-tenant reads if constraints are incomplete. Choose designs separating tenants and enforcing boundaries at the service or data level. **A role smaller than admin is not automatically small enough.**

### Before and after permission matrix

| Subject | Before: Global Permissions | After: Task-Scoped Permissions | Errors Contained |
| --- | --- | --- | --- |
| API | Cloud admin and full DB access | Check user permissions, read metadata, create jobs | API bugs unlikely to lead straight to deleting backups or altering IAM |
| Worker | Admin on all buckets, DB superuser | Read allowed report data, write results in bounded zone | Compromised credential has smaller blast radius |
| Pipeline | Build and deploy under owner account | Read-only builds; separate deploy identity and environment | PR code lacks path to production credentials |
| Support Agent | View all reports across all orgs | View only approved ticket resources for needed duration | Reduces accidental or over-scoped access |

**Testable invariant:** when a worker is asked to delete a bucket, create an IAM policy, or read another tenant's report, the system must deny at the appropriate enforcement layer. When the API cannot verify user permissions, no sensitive export job may be created.

## 7. When Are Root or High Admin Privileges Still Needed?

Some tasks genuinely require high privileges: installing system components, configuring platforms, recovering admin access post-incident, or fixing misconfigured policies. **Least privilege does not ban all administrative actions**; it requires strong permissions to be **bounded to the exact task, person, moment, and controls**.

### Controlled elevation workflow

1. **Define the task:** describe the change needed and why current permissions fall short.
2. **Pick the narrowest level:** prefer permissions on one service, namespace, resource, or vetted command set rather than full host, cluster, or account.
3. **Tie to personal identity:** use an elevation mechanism with proportional authentication and individual accountability—never shared root passwords or a shared admin account.
4. **Grant temporarily:** set start time, expiry, and scope for the operation. Restrict self-renewal or self-escalation.
5. **Execute and log:** record ticket, approval if needed, actual actions, resulting changes, and outcomes. Sensitive commands may use session recording per org policy.
6. **Revoke and verify:** auto-expire/revoke credentials, confirm desired system state, and verify no lingering privileges remain.

### Break-glass: emergency accounts differ from daily accounts

**Break-glass** is an emergency access mechanism when normal admin paths fail—such as an identity-system outage blocking operations from restoring services. A sound design requires:

- Defining **which situations genuinely qualify** and who may activate them.
- Protecting credentials/auth devices via isolated methods matching risk; avoid storing them in the exact system an outage affects.
- Limiting the number of emergency identities and eligible holders; immediate monitoring/alerts on activation and forensic trails.
- Processes to **rotate/recover credentials** after every use; review all changes made by the emergency account.
- Periodic drills under controlled conditions to ensure usability when normal systems fail.

Break-glass accounts are not "backup admins" to grab whenever task-scoped elevation takes a few minutes. Conversely, **eliminating all emergency recovery paths** without a recovery plan can turn an ordinary failure into a prolonged outage. Balance recoverability against leaving standing, easily abused privileges around.

### Global roles and individual accountability

Sometimes a cloud Owner role or DB superuser must exist due to platform requirements. The goal is **avoiding it for daily tasks**, protecting access, and minimizing usage frequency. Never assume "disabling root login" finishes the job: other accounts holding equivalent power (such as roles able to grant themselves admin) pose the same risk.

## 8. Do Not Grant Permissions When Failures Occur

Permission restrictions must hold when a component malfunctions:

| Error or Anomaly | Insecure Reaction | Least Privilege & Fail-Secure Reaction |
| --- | --- | --- |
| Policy service times out | Allow access to "avoid outage" | Deny/defer unverified privileged actions; log error |
| Worker hits `permission denied` | Switch immediately to root or attach admin role | Identify missing action, resource, and permission; request controlled change |
| Cannot read user roles | Default to `admin` or `all-tenants` | Grant no new permissions; return proper error without leaking data |
| Temporary token expires | Fall back to long-lived admin key in code | Refresh credentials via verified identity mechanism within job scope |
| Service account cannot call Kubernetes API | Grant `cluster-admin` as quick fix | Identify missing `verb/resource/namespace`, grant narrow Role/Binding |
| Staff lacks production access | Share team admin account | Use access flow with personal identity, approval, and expiration |
| Audit system fails | Skip permission checks or disable audit indefinitely | Keep enforcing permissions; handle audit failure per designed constraints |

**Security invariant:** missing permissions or errors verifying permissions **are never reasons to escalate privilege**. If an urgent task needs high privileges, it must follow a dedicated emergency workflow with clear scope and accountability.

### Cached permissions and revocation

An account that once held `read` access is not guaranteed to retain it after role changes. If the system caches `Permit` decisions, define expiration, context keys, and revocation mechanisms. For sensitive operations, consider fresh checks right before writing or releasing data. **Stale cached permissions are not default grounds to allow access when the current verification source errors.**

Asynchronous tasks also need clear policies: are permissions locked at job creation or re-verified when the worker runs? If permissions are revoked between the two moments, design and test behavior upfront—especially for exports, bulk deletions, or hard-to-reverse actions.

## 9. Checking Effective Permissions Instead of Only Reading Configs

A role assigned a narrow policy **can still receive high privileges elsewhere**: user groups, inherited roles, resource-attached policies, admin capabilities via another service, bucket configs, or rights to edit the role itself. Reviews must therefore focus on **effective permissions**.

Inspect actual execution paths:

- Which **data can the account access**, including via APIs/SDKs or intermediate resources?
- Can it **modify permission policies**, mint new credentials, or self-escalate?
- Can it **impersonate / assume roles** of a stronger identity?
- Can it **read secrets** containing privileged credentials?
- Can it **modify code, container images, pipelines, or configs** to run commands under another identity's privileges?
- If credentials are stolen, can they be used from a context outside the original task?

For example, a pipeline not granted `Administrator` that can fully edit the IAM role used by a production worker still forms an indirect privilege-escalation path. A role allowed only to read secrets where a secret holds DB superuser keys is not truly "low-privilege" either.

### Permission testing matrix

| Scenario | Expected Result | Evidence |
| --- | --- | --- |
| Worker reads task-appropriate, tenant-appropriate resource | Succeeds | Retrieves exact permitted data |
| Worker reads another tenant's data | Denied | Returns no records or sensitive content |
| Worker attempts to delete bucket or backups | Denied | No objects deleted |
| Worker attempts to edit IAM policies or create admin | Denied | Zero policy/account changes |
| Runtime DB attempts `DROP TABLE` or schema edit | Denied | Schema unchanged |
| Runtime DB reads table outside business scope | Denied | No data retrieved |
| Pull-request build job attempts using production deploy rights | Denied | No deploy credentials in build environment |
| Staff attempts privileged action after elevation window ends | Denied | Permissions actually expired and revoked |
| User permissions revoked before job executes | Matches defined execution-time policy | Job stays within valid permission bounds |
| Policy check service errors | Access does not open | Zero side effects on sensitive resources |

For write/delete actions, verify **post-test data state**, not just returned error codes. For read rights, verify responses, download links, caches, and alternate paths. Scenarios should use mock resources or test environments with identities matching real roles without altering production data.

### Illustrative test example

```ts
// Pseudocode illustrating requirements; not bound to a specific SDK.
test("worker cannot delete backups", async () => {
  const worker = identities.as("report-exporter");
  const backup = fixtures.backup("protected-backup");

  const result = await storage.tryDelete(worker, backup);

  expect(result.allowed).toBe(false);
  expect(await storage.exists(backup)).toBe(true);
});

test("elevated permission expires after maintenance session", async () => {
  const operator = identities.as("maintenance-operator");
  await privileges.issueScopedGrant(operator, {
    action: "service.restart",
    resource: "report-worker",
    expiresAt: clock.afterMinutes(15)
  });

  clock.advanceMinutes(16);

  const decision = await privileges.evaluate(operator, {
    action: "service.restart",
    resource: "report-worker"
  });
  expect(decision).toBe("DENY");
});
```

Issuing a time-bounded grant does not guarantee all old sessions or tokens invalidate immediately. Tests must evaluate **real revocation effectiveness**, session lifetimes, cache behavior, and indirect delegation paths on the target platform.

## 10. Detecting Excess Permissions and Managing Privilege Drift

**Privilege drift** is permissions creeping upward over time even though tasks remain unchanged: during troubleshooting an operator adds a broad grant, a service shifts roles without dropping old rights, or groups gain roles for convenience.

To curb it:

1. **Identity and permission inventory:** track which service accounts, IAM roles, DB accounts, CI/CD credentials, and admin accounts remain active.
2. **Permissions tied to owners:** every identity/role has an accountable person or team, documented business purpose, and scope.
3. **Reviewed configuration-as-code permissions:** grant/RBAC/IAM changes are versioned and reviewed, catching new wildcards or self-escalation capabilities.
4. **Periodic and event-driven reviews:** review on system changes, staff role changes, service retirement, and post-incident.
5. **Usage evidence:** rarely used permissions signal review, yet never auto-delete designed emergency recovery rights without confirmation.
6. **Anomaly alerts:** detect runtime accounts suddenly gaining admin rights, minting long-lived keys, or trust-policy edits.
7. **Verifiable incremental revocation:** test in appropriate environments, monitor business errors, and strip unneeded grants without falling back to `admin` shortcuts during issues.

Suggested metrics: share of workloads using dedicated identities; count of roles with wildcards; root/owner usages in routine tasks; orphaned long-lived credentials; JIT grant lifetimes; deny-test pass rate; and overdue high-privilege exceptions. **Counting few roles does not prove safety** if those few roles hold global privileges.

## 11. Common Misconceptions

| Misconception | Why It Is Wrong | How to Check |
| --- | --- | --- |
| "Just avoid naming an account root." | Other roles with equivalent power still enlarge blast radius | Inspect effective permissions and escalation paths |
| "Read-only is least privilege." | Reading all tenants or secrets can still be overly broad | Inspect data scope and access conditions |
| "Non-root container is completely safe." | Service account, mounts, capabilities, and host/cluster rights may remain broad | Inspect runtime, Kubernetes RBAC, data, and network |
| "Shared admin account simplifies auditing." | Breaks tying actions to individual human identities | Dedicated identities, audit trails, and per-session grants |
| "Fix all permission errors with admin." | Hides broken permission design and opens new attack paths | Pinpoint exact missing action, resource, and condition |
| "Temporary grants are always safe." | Tokens may be reused or permissions not effectively revoked | Test post-expiry, inspect caches/sessions, and verify revocation |
| "Frontend permission checks are enough." | Users can call APIs directly | Enforce at backend and data enforcement points |
| "A role smaller than admin is minimal." | Role may read many assets, self-escalate, or inherit grants | Review by task and complete effective permissions |

## 12. Practice Exercise: Replacing Global Accounts

**Context:** A team deploys a document management system with an API, file-processing worker, DB, and object storage. Currently:

- The API connects to the DB as superuser.
- The worker uses cloud credentials with `*` permissions on all resources.
- CI builds pull requests and deploys production with the same token.
- Support staff share an `admin-shared` account to handle all customer requests.
- Certain emergency recovery tasks require admin access with no dedicated workflow.

**Requirements:**

1. Build a **subject – action – resource – time – condition** matrix for at least API, worker, pipeline, and support staff.
2. Identify **two trust boundaries** where using global accounts raises lateral-movement risk.
3. Propose how to replace the runtime DB superuser with narrow rights; separate business runtime rights from migration rights.
4. Design cloud permissions for the worker processing only files within permitted scope; state how to block cross-tenant reads and out-of-scope bucket deletion.
5. Separate build from production deploy rights; specify how pipeline credentials are protected and issued.
6. Propose per-ticket support access flow and a **break-glass** plan when the identity service is down.
7. Write at least **six test scenarios**, covering valid actions, privilege-exceeding attempts, expired grants, and policy-service failures.

**Reference hints:** API needs no schema-admin rights to read/write business records; migration accounts activate inside release workflows. Workers need dedicated identities and action/resource policies without full-storage deletion rights. Builds must never hold production deploy credentials; deploy rights bind to environment and release gates. Support staff receive ticket-approved, time-bounded, individually audited permissions. Break-glass requires protected credentials, alerts on use, and post-use revocation/review.

## 13. Architecture Decision Review Checklist

Before deploying a feature or workload, answer:

1. **Which task** compels this identity to need access, and **which resources** lie in scope?
2. Does the identity hold `root`, `admin`, `superuser`, `cluster-admin`, or `*`? If yes, what justifies it and how can it be narrowed?
3. Can **runtime, deploy, migration, monitoring, and emergency** be split into separate identities/roles?
4. For **how long** are permissions granted? Are revocation and expiry actually enforced?
5. Are there **indirect escalation paths** via policies, secrets, pipelines, service accounts, or role assumptions?
6. If one credential leaks, what is the **maximum blast radius** across data, environments, and actions?
7. If authorization or credential issuance fails, does the app **fail secure**, or fall back to global permissions?
8. Are both **permitted** and **must-deny** operations tested, including via async jobs?
9. Who owns reviewing permissions, monitoring changes, and handling exceptions?
10. Are emergency recovery paths tested and monitored without becoming everyday accounts?

## Takeaways

**Avoiding root accounts or global permissions** is a design decision to shrink blast radius and ensure each identity holds only capabilities for its task. Apply least privilege with **permissions scoped by subject, action, resource, time, and context**; split identities by function, bound effective permissions, fail securely without escalating on errors, and reserve high admin powers for controlled workflows. A design is trustworthy only when forbidden actions are **proven denied via tests**, expired grants are actually revoked, and indirect escalation paths have been examined.

# Read, Write, Execute, and Administer Permissions

## Learning Objectives

After this lesson, you will be able to:

- Accurately distinguish **read**, **write**, **execute**, and **administer** permissions across data, APIs, operating systems, databases, and infrastructure.
- Explain why over-granting even a single permission category enlarges the attack surface and blast radius when an account or service is compromised.
- Design permissions along **subject – action – resource – condition** following the *least privilege* principle.
- Analyze trust boundaries across users, APIs, workers, data stores, and operators; choose controls at the right layer.
- Author permission matrices, identify privilege escalation risks, and propose tests verifying operations that **must be denied**.

## 1. Least Privilege Starts With Who Can Do What

**The principle of least privilege** requires every user, application, process, and service identity to receive only **the permissions needed to complete its authorized task**, on **the right resource scope**, within **the appropriate time window**. A permission useful for task A is not automatically needed for task B.

For example, a reporting service needs to read authorized records and write report files to an output zone. That service does not inherently need permissions to delete source data, execute arbitrary OS commands, modify IAM policies, or grant permissions to others. If the same service account can do all of those things, compromising the reporting service creates far greater consequences than its assigned function warrants.

To discuss permissions concretely, first separate four action groups:

| Permission Group | Typical Meaning | Valid Example | Risk When Over-Granted |
| --- | --- | --- | --- |
| **Read** | View, fetch, or extract protected content or metadata | User reads their own document | Exposure of secrets, customer data, keys, internal reports |
| **Write** | Create or alter data and state; includes delete depending on system | User edits an assigned document | Tampering with figures, injecting malicious content, destroying data, changing ownership |
| **Execute** | Trigger a program, command, job, or business action | Worker runs report aggregation job | Running malicious code, triggering side effects, resource abuse |
| **Administer** | Change config, policies, roles, keys, identities, or others' permissions | Admin grants roles to approved members | Privilege escalation, disabling safeguards, opening system-wide access |

**Important note:** These are four *conceptual categories*, not four standardized permissions implemented identically by every technology. A Linux file's `execute` bit, calling a business API, and running a DB stored procedure have different semantics. Delete may be a separate action rather than bundled under `write`; administration may split into multiple independent actions. Always read the permission definitions **of the specific platform** before applying policies.

### Permissions need all four components

A statement like *the user has read permission* lacks detail. Clarify:

1. **Subject / principal:** which human or machine identity is permitted?
2. **Action:** read, update, download, export, execute, delete, change permissions, or which exact operation?
3. **Resource:** which exact record, file, project, bucket, table, tenant, or resource set?
4. **Context / condition:** during which time window, state, through which boundary, and requiring what authentication or extra approval?

A sufficiently clear statement: *the report export worker's service account may read approved report records in tenant X, create files in tenant X's `exports/X/` prefix, and may not delete source data or alter sharing policies*.

## 2. Read Permissions: Limiting Both Content and Observation Scope

**Read** permissions are often underestimated because they do not alter data. Yet for assets requiring confidentiality, a single unauthorized read can cause irreversible harm: exposed tokens must be revoked, and copied personal data cannot be guaranteed fully erased.

Actions falling under read scope to review include: `get`, `list`, `search`, `download`, `preview`, database queries, report exports, fetching metadata, accessing logs, and reading backups. Not every system bundles all of these into one permission.

**Privilege separation example:** a support agent may view order status and a partially masked recipient name, yet cannot download full national ID numbers or private attachments. `list` permissions must also be evaluated: lists of filenames, owners, or transaction IDs can leak sensitive info even when file contents are unreadable.

Verification questions for read permissions:

- Which **specific objects** may the person view, or can they view the whole tenant/organization?
- Does the API enforce permissions during **previews, searches, direct downloads, and exports**, or only on the main screen?
- Do internal workers and dashboards follow the same permission boundaries as public APIs?
- Does read permission include **listing metadata** and reading backups, logs, or exported outputs?
- If a user's permission is revoked, how long do caches or signed URLs still allow reading?

Good practice is checking permissions **at the object and action level** wherever possible, restricting returned fields by role, and separating reading sensitive contents from viewing aggregated statistics.

## 3. Write Permissions: Separating Create, Update, Delete, and State Transitions

**Write** permissions impact **integrity** and sometimes **availability**. An account that only needs to update task status should not be able to change resource owners, alter amounts, drop entire tables, or edit access policies.

In application design, separate actions by business meaning:

| Action | Example | Why Separate |
| --- | --- | --- |
| **Create** | Create one's own document | Does not imply creating documents for others or in other tenants |
| **Update content** | Edit a request's description | Does not imply approving requests or changing owners |
| **Delete** | Delete one's own draft | Consequences differ from editing; may need confirmation or recovery |
| **Change state** | Approve an invoice, close a ticket | May carry business conditions, role limits, and prior-state checks |
| **Grant/share** | Share a document with other members | Alters access control; needs stricter controls than routine content writes |

Do not infer `delete` from `update` without a business requirement. Likewise, writing an object in storage does not necessarily equal deleting objects or editing access policies. For async jobs, determine who approved the operation and whether permissions remain valid when the job executes.

**Common risk:** An API accepts `ownerId`, `tenantId`, or `isAdmin` from the payload and writes them straight to the DB. Even with permission to edit only one document, a user can exploit this to swap owners or elevate roles. Sensitive authorization attributes must go through dedicated actions with server-side permission checks.

## 4. Execute Permissions: Distinguishing Code Execution from Business Actions

**Execute** is not always a single blanket flag. Distinguish:

- **Program/command execution:** running binaries, scripts, shells, containers, or processes. Dangerous when components handling untrusted input can run arbitrary code.
- **Business task execution:** invoking `approveInvoice`, `startExport`, `rotateKey`, or `deployRelease`. The user may lack a shell, yet the API runs privileged tasks on their behalf.
- **DB routine execution:** calling stored procedures or functions; verify whether they run with caller or owner privileges and what changes they perform.
- **CI/CD execution:** running pipelines, workflows, deployment commands, or scripts with environment access tokens. Pipeline-triggering rights can lead to wielding powerful credentials.

Example: a PDF parser service must process user-uploaded files. Allowing it to run the parser in an isolated sandbox with bounded CPU/memory, filesystem, and network may be necessary. However, **permission to run a file-processing tool does not mean** permission to spawn arbitrary shells, deploy new releases, read system secrets, or alter IAM.

A background job can be triggered by an HTTP request or queue message. Bind the job to its requester, tenant, action type, and data scope. Permission to **enqueue a job** and permission for the **worker to execute the action** must be designed separately; otherwise, the queue becomes a bypass around API authorization.

### Avoid confusing execution with process privilege

Just because a program needs to run does not mean it must run as `root`, `Administrator`, or an infrastructure-wide service identity. OS, filesystem, secret, and network permissions must match actual work. If processing code is exploited, that boundary determines spread and damage.

## 5. Administer Permissions: Authority to Change the Security Boundaries Themselves

**Administer** is especially sensitive because administrators can often **grant rights to others, edit policies, alter configurations, or disable controls**. In many systems, rights to change IAM, login session configs, or encryption keys have wider impact than direct read/write access on a single object.

Separate at least these groups when meaningful for the business:

| Admin Group | Actions | Limits to Consider |
| --- | --- | --- |
| **Member management** | Invite, lock accounts, change basic roles | Only members in managed unit; cannot grant roles higher than own |
| **Authorization management** | Assign roles, edit policies, grant share permissions | Sensitive action, mandatory audit; may require independent approval |
| **Infrastructure management** | Change networks, configure storage, scale services | Scoped by environment/project; separated from reading customer data |
| **Secrets management** | Create, rotate, revoke secrets/keys | Does not necessarily allow reading secret contents of every app |
| **Data management** | Backup, restore, bulk delete data | May need confirmation mechanisms, separation of duties, and backup protection |
| **Deployment management** | Release versions, configure pipelines | Separate approver and executor for high risk; restrict pipeline tokens |

Never build a single all-powerful `admin` role merely for implementation ease. Multiple admin roles may be needed by specialty, environment, and tenant scope. Temporary administrative access (*just-in-time privilege*) can be granted per approved request with expiration and auto-revocation. Emergency accounts (*break-glass*) must be independently controlled, monitored, and rehearsed, since incident recovery is not a license to hold standing elevated access.

**Separation of duties** prevents one person from both creating and approving high-risk changes—such as requesting and approving a payment, or editing and approving an IAM policy. This complements least privilege when impact warrants two-person control.

## 6. Permission Matrix by Role, Action, and Resource

Consider a multi-tenant document system with document owners, invited viewers, a file scanning service, a report export service, and organization admins. A matrix should show **specific actions** and **actual scope**, rather than generically ticking `read/write/execute/admin` for each role.

| Subject | Read | Write | Execute Task | Administer | Scope |
| --- | --- | --- | --- | --- | --- |
| **Document Owner** | Own documents | Create/edit own content; delete per policy | Request export of authorized documents | Not tenant admin by default | Per document and tenant |
| **Invited Viewer** | Active shared documents | No | Cannot initiate bulk export jobs | No | Specific document, share duration |
| **File Scan Worker** | Read files in pending-scan zone | Write scan status/results for exact job | Run scanner in isolated sandbox | No | Assigned queue/job and object zone |
| **Report Export Worker** | Read authorized dataset for job | Write export to target zone | Run approved export job | No | Job, tenant, dataset, and TTL |
| **Organization Admin** | Metadata needed for management; content per separate policy | Manage assigned members/policies | Trigger permitted admin functions | Admin rights **within organization** | Never cross-tenant; does not read all secrets by default |
| **Deploy Pipeline** | Read build packages and needed configs | Update designated deployment targets | Deploy approved version | Cannot arbitrarily alter policies across all environments | Per project/environment |

This matrix is **an architectural example**, not a universal product default. Specific permissions depend on system features and governance requirements.

### Must evaluate complete paths

Suppose an invited viewer can open a single document in the UI, yet can call an endpoint to export an entire folder via `folderId`. If the export API fails to check object-level permissions properly, narrow read permissions have been bypassed via a task-execution path. Likewise, a worker holding bucket-wide object-storage read rights while handling narrow jobs still leaves a large gap if compromised.

Permissions must be expressed across **multiple layers**: caller authentication, resource-based business authorization, machine identity rights, network/storage/DB permissions, and rules for async job execution. These layers support each other without replacing one another.

## 7. Trust Boundaries and Privilege Escalation Paths

The diagram depicts a document export request via API and worker, highlighting permission check points.

```mermaid
flowchart LR
    U["User"] -->|"Document export request"| A["Export API"]
    A -->|"principal/action/resource/tenant"| P["Policy Evaluator"]
    P -->|"ALLOW or DENY / ERROR"| A
    A -->|"Only after ALLOW: scoped job"| Q["Queue"]
    Q --> W["Export Worker"]
    W -->|"Read scoped data"| D[("Private Data Store")]
    W -->|"Write export"| O[("Export Store")]
    A -.-> L["Audit / monitoring"]
    W -.-> L
```

Key trust boundaries are client → API, API → policy, API → queue → worker, worker → data, and worker → output. An initial request is **not an unbounded privileged command**: the worker must validate job eligibility, origin, tenant, and data scope. For delayed jobs, decide explicitly whether permissions must be re-evaluated at execution time.

### From excess permission to consequence

| Attack Path | Abused Permission | Potential Damage | Design Control |
| --- | --- | --- | --- |
| Viewer guesses another tenant's document ID | Role-based read lacking object checks | Cross-tenant data leak | Object-level authorization on all download/preview/export paths |
| Editor updates `role`/`ownerId` fields | Write beyond permitted data fields | Document or account takeover | Allowlist editable fields; separate permission-changing actions |
| User submits arbitrary jobs to queue | Execute via privileged worker identity | Out-of-scope task runs, data read or export | Block invalid publishers, validate job schema/authz, restrict worker rights |
| Compromised worker uses credentials to wipe bucket | Overly broad machine Write/Delete | Widespread data loss | Separate read/write/delete, restrict prefix/tenant, independent backups |
| Operator can edit policies and read all secrets | Overly broad Admin | Alter policy to self-grant more permissions | Separate roles, temporary grants, change control, audit |
| Pipeline can freely deploy and edit production IAM | Combined Execute + Admin | Deploy unreviewed code, escalate environment privileges | Separate approval/deploy/IAM; restrict environment and pipeline identity |

Risk assessments must consider the **privileges of the receiving component**. An API may expose only a narrow user action yet run under a broad service account; if the API allows unintended operations or is exploited, the machine identity widens the blast radius. This is why least privilege applies to **humans, machines, and data paths**.

## 8. Illustrating Scoped and Default-Deny Policies

A verifiable policy must express **conditional allowances**, not just role names. The model data example below uses **illustrative syntax**, not a specific cloud provider's IAM format:

```yaml
# Illustrative policy, not directly applicable to a cloud product.
default_decision: deny
roles:
  document_viewer:
    allows:
      - actions: [document:read, document:preview]
        resource_scope: explicitly_shared_documents
        conditions:
          sharing_must_be_active: true

  document_editor:
    allows:
      - actions: [document:read, document:preview, document:update_content]
        resource_scope: owned_or_assigned_documents
        conditions:
          tenant_match_required: true

service_identities:
  file_scan_worker:
    allows:
      - actions: [object:read]
        resource_scope: pending_scan_prefix
      - actions: [scan_result:write]
        resource_scope: assigned_job_only
    denies:
      - actions: [object:delete, iam:grant, iam:change_policy]
        resource_scope: all
```

The core meaning is *if no matching allow rule exists, deny*. Explicit denies can add guardrails, yet never assume every platform shares the same precedence between allow and deny; inspect the platform's evaluation model.

In code, decisions should bind to `principal`, `action`, `resource`, and `context`. Python pseudocode for a document-reading API:

```python
def read_document(identity, document_id, repository, policy):
    if identity is None or not identity.is_verified:
        raise Unauthorized()

    # Metadata comes from a trusted system; never accept client-claimed
    # tenant or owner as proof of permission.
    doc = repository.get_metadata(document_id)
    if doc is None:
        raise NotFound()

    try:
        decision = policy.evaluate(
            principal=identity.id,
            action="document:read",
            resource=doc.id,
            context={"tenant_id": doc.tenant_id},
        )
    except PolicyUnavailable:
        raise ServiceUnavailable()  # Never self-grant on error.

    if decision != "ALLOW":
        raise Forbidden()  # Covers DENY and unclear outcomes.

    return repository.read_content(doc.storage_key)
```

In real applications, handle abnormal errors safely without granting access, limit service account privileges, mask document existence per response policy, prevent permission drift between check and action, and apply guards on **every** read path. Never infer `read` permission solely because a user is logged in or sends a valid `documentId`.

### Why avoid wildcard permissions?

Permissions like `resource:*` or `action:*` can grant far more capability than a function genuinely needs. When broad rights are unavoidable at one infrastructure layer, constrain them via other truly enforced conditions: resource, tenant, network, environment, time, credential protection, and monitoring. Never use UI checks to compensate for overly broad machine permissions.

## 9. Same Read/Write/Execute Concepts, Different Semantics per Platform

### 9.1. File and directory permissions on Unix-like OSes

The `r`, `w`, `x` bits on a **file** typically mean reading contents, modifying contents, and executing the file as a program. On a **directory**, semantics differ: `r` allows listing entry names, `w` allows modifying entries within the directory when paired with appropriate conditions, and `x` allows *traverse/search* to pass through and access items along a path when other permissions allow. Parent directory permissions and mechanisms like ACLs can affect outcomes.

Illustrative example of common Unix permissions:

```bash
# Example only of how permission bits are interpreted on Unix.
# Config file: owner read/write; group read-only; others none.
chmod 640 app.conf

# Directory: owner read/write/traverse; group read/traverse; others none.
chmod 750 reports/
```

`chmod 750 reports/` does **not** let group members write inside `reports/`; the group can read/list and traverse the directory per the expressed bits. A directory with `w` without `x` also does not simply mean creating/deleting arbitrary entries. During implementation, consider owner, group, ACLs, special bits, mounts, and extra security policies.

In container environments, minimal file permissions are insufficient if the process still runs with an overly strong identity or can access out-of-scope host/sockets and networks.

### 9.2. Database permissions

In relational databases, permissions typically divide by table, schema, function, or procedure. For example, a reporting identity may only need `SELECT` on an allowed set of tables or views; a business writer identity may need `INSERT`/`UPDATE` on specific tables. Delete (`DELETE`), schema changes (`ALTER`), object creation (`CREATE`), or privilege management (`GRANT`) require separate review per DBMS.

```sql
-- Conceptual illustration, not an as-is script for every DBMS.
-- Grant read access strictly to the reporting view.
GRANT SELECT ON reporting_view TO reporting_reader;

-- Do not automatically grant write, delete, or schema admin to reporting_reader.
```

If an API must read and update data under one DB identity, still restrict tables, columns, or routines per platform capabilities and separate connections/identities for sensitive tasks. Watch **indirect permissions**: a stored procedure granted `EXECUTE` may read or write data with the owner's privileges depending on the DBMS mechanism. Inspect procedure contents, not just permission names.

### 9.3. Cloud IAM and API permissions

In cloud infrastructure, each service defines granular actions like reading objects, listing buckets, writing objects, deleting objects, launching instances, impersonating service identities, or editing policies. Generic `read/write/admin` labels help classify; **underlying actions and resource conditions** decide actual effect.

An identity allowed to read objects is not necessarily allowed to list object names; an identity allowed to launch VMs combined with assigning a powerful service account can indirectly escalate privileges. When reviewing permissions, inspect **combined action chains**, including delegation/impersonation, swapping executed code, or editing policies without initial direct read rights.

## 10. Permission Lifecycle: Grant, Use, Review, and Revoke

Least privilege is an ongoing process. Permissions appropriate today can become excessive when users switch roles, change organizations, or services retire old features.

| Stage | Question | Recommended Control |
| --- | --- | --- |
| **Account/resource creation** | What default permissions suffice? | Low-privilege roles, private-by-default resources, default deny |
| **New permission request** | Which task, resource, and duration? | Justification, accountable owner, explicit scope and expiry |
| **Granting** | Who approves and who provisions? | Separation of duties when needed, audit, exact-scope provisioning |
| **Usage** | Are permissions used as intended? | Monitor critical actions; alert on misuse |
| **Role change/offboarding** | Are old permissions still needed? | Timely revocation, update roles, credentials, and sessions |
| **Periodic review** | Which permissions are stale or overbroad? | Re-certification, inspect actually used rights and exceptions |
| **Incident and recovery** | What emergency rights are needed, when revoked? | Logged, time-bounded break-glass with post-incident review |

Avoid sharing one account across multiple humans when it breaks accountability and revocation. For machine services, prefer dedicated workload identities and short-lived credentials when supported; avoid hardcoding static keys or sharing one secret across environments.

### Temporary vs. standing permissions

Bulk data deletion may need admin privileges during a maintenance window without needing permanent assignment. Implement a request – approval – time-bounded grant – auto-revocation – audit workflow. Policies must also guard against **partial provisioning failures** or **failed revocations**, as lingering privileges are a real risk source.

## 11. Verifying Least Privilege with Threat Modeling and Negative Testing

When reviewing an architectural change, trace **assets and permission paths** and ask, if an identity were compromised, what it could **read, modify, execute, and administer**. Consider combined permissions leading to indirect escalation.

### Short review workflow

1. **List subjects:** users, roles, services, workers, jobs, pipelines, emergency accounts.
2. **Define tasks:** concrete authorized actions; never start by picking the widest existing role.
3. **List resources and boundaries:** tenants, data objects, tables, directories, buckets/prefixes, queues, secrets, and environments.
4. **Map permissions:** separate read, create/update/delete, business/program execute, policy changes, and administration; record time conditions.
5. **Test privilege-exceeding scenarios:** cross-tenant users, hijacked workers, spoofed jobs, stale tokens, unguarded new routes, revoked rights, policy service timeouts.
6. **Narrow scope:** remove unnecessary actions, split identities, separate approval duties, bound resources and time, isolate components.
7. **Verify behaviorally:** negative tests against real APIs and IAM; verify side effects, audits, revocation capability; record owners and residual risks.

### Practical testing matrix

| Subject and Attempted Action | Expected Result | Verified Control Layer |
| --- | --- | --- |
| Viewer opens validly shared file | Reads exact file within permission window | Object- and condition-level authorization |
| Viewer modifies/deletes newly shared document | Denied; records/files unchanged | Write/Delete separated from Read |
| User A reads tenant B document ID | Denied across all read/export/preview paths | Tenant boundary and object-level authorization |
| Editor sends payload changing `ownerId` or `role` | No unauthorized permission/owner change | Field-level authorization and separate admin action |
| Scan worker reads object outside assigned job | Blocked by app and/or IAM policy as designed | Machine identity data permissions |
| Worker attempts to delete source data or edit IAM | Denied at storage/IAM layer | Read/Write/Admin separation |
| Regular member calls role-change endpoint | Denied; zero side effects | Admin authorization and default deny |
| Policy service times out before granting permission | Sensitive action not executed | Fail secure at authorization boundary |
| Staging deploy pipeline tries altering production IAM | Denied directly at platform | Environment scope and pipeline identity |
| Temporary permission expires or is revoked | Action no longer succeeds outside allowed window | Revocation and permission validity |

**Inspecting post-test state** matters more than checking HTTP status codes alone. An API can return `403` after enqueuing a job, minting a signed URL, or modifying a record before denying. Inspect DB, queues, storage, and audit logs to confirm zero unauthorized actions occurred.

For object-level security, users must be blocked **even when they guess the exact ID**. Random IDs, conditional UI buttons, and hidden frontend features never replace server-side authorization checks.

## 12. Practice Exercise: Designing Permissions for an Invoice Processing System

**Context:** A multi-tenant application lets staff upload invoices, accountants review them, chief accountants approve payments, a worker generates report files, and operations manages environments. Currently, all components share one service account with read, write, delete rights on all invoices and access-policy modification rights.

**Tasks:**

1. Build a matrix for at least four roles: invoice uploader, accountant, chief accountant, reporting worker. Distinguish `invoice:read`, `invoice:create`, `invoice:update`, `invoice:approve`, `report:execute`, and `iam:manage`.
2. Specify who may view/modify data **within the same tenant**, who may approve, who may only run jobs, and who needs zero IAM admin permissions.
3. Identify at least three scenarios if the shared service account is compromised or users attempt API privilege escalation.
4. Propose separated machine identities, data scopes, time bounds, and auditing for invoice approval.
5. Write at least four negative tests, including tests ensuring invoice creators cannot self-approve, workers cannot edit IAM, and tenant A users cannot read tenant B invoices.

**Suggested answers:** Uploaders can create and read their own invoices; accountants view and update business fields of assigned invoices; chief accountants approve valid invoices within tenant scope; the reporting worker reads authorized datasets and generates reports for approved jobs. None of these four roles need infrastructure IAM admin permissions for the described duties. Separate service identities for API, reporting worker, and infrastructure admin; scope resources by tenant/job, separate delete from routine writes, and audit approval actions. For sensitive approvals, consider separating creator and approver alongside invoice state checks.

Example negative tests: (1) invoice creator cannot call the approval endpoint without the proper role; (2) reporting worker cannot delete original invoices or edit policies; (3) tenant A user cannot read or export tenant B data; (4) chief accountant cannot approve another tenant's invoice; (5) when the authorization service times out, the invoice does not transition to `approved`. Confirm **zero unauthorized state changes or payment events**.

## 13. Pre-Deployment Least Privilege Checklist

- [ ] Does every human and machine identity have a clearly defined task, resource, and validity duration?
- [ ] Are read, create, update, delete, execute, and administer actions separated according to platform semantics?
- [ ] Are read permissions bounded by object/tenant and enforced across search, preview, download, and export paths?
- [ ] Do write permissions avoid implicitly allowing edits to owner, role, policy fields, or out-of-task deletions?
- [ ] Do permissions to run jobs, stored procedures, pipelines, or programs avoid pulling in higher system/credential privileges?
- [ ] Are admin roles split by function, scope, and environment; do sensitive actions have auditing and approvals where needed?
- [ ] Are service identities separated and IAM/storage/DB/network restricted to limit blast radius if one component is compromised?
- [ ] Are missing policy or timeout states prevented from granting default access; do critical controls fail securely?
- [ ] Do time-bound grants, revocation, and residual-permission reviews exist; are emergency accounts governed separately?
- [ ] Have public APIs, internal APIs, queues/workers, and pipelines been tested, verifying real post-test state on denied attempts?
- [ ] Do expanded permissions or exceptions carry business justification, accountable owners, verification evidence, and review deadlines?

## Conclusion

**Read, write, execute, and administer permissions** are capability categories with distinct impacts on confidentiality, integrity, and availability. Applying **least privilege** goes beyond assigning a restrictive-sounding role name: it requires defining precisely **which subject performs which action on which resource under which conditions**, then verifying what they **may not do**. Separating permissions by function, tenant, environment, and time; restricting service identities; controlling async job paths; enforcing default deny; and handling errors safely all shrink the attack surface and keep blast radius manageable when one protection layer fails.

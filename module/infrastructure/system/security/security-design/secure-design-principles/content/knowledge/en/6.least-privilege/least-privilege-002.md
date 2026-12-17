# Task-Scoped Least Privilege

A customer support agent needs to view order status and submit a refund request. If their account is granted `admin` permissions for "convenience", they can read unrelated customers' information, change product prices, or execute refunds beyond their authority. A report export process that only needs to read aggregated data faces the same issue if run under an account with permissions to modify or delete the entire database.

**Task-scoped least privilege** means each user, service, and process is only allowed to use **the permissions genuinely needed for its assigned work**, on **the right resources**, in **the right context**, and for **the right duration**. Unnecessary permissions are not pre-granted just in case of an undefined future need.

This is a direct application of the *least privilege* principle in secure design. Applied alongside **secure defaults**, **defense in depth**, **fail securely**, **clear trust boundaries**, and **attack surface minimization**, task-scoped least privilege reduces both the likelihood of legitimate-access abuse and the severity of damage when an account or service is compromised.

## 1. From Role Names to Actual Job Needs

Statements like "support staff need system access" or "the service needs database permissions" are too broad to turn into a secure policy. A permission requirement can be broken down into five parts:

| Component | Design Question | Example |
| --- | --- | --- |
| **Principal** | Who performs the task? | Support agent A, refund processing service |
| **Action** | What exactly needs to be done? | `order.read_summary`, `refund.request` |
| **Resource** | On which data or object? | Orders of the customer being assisted in tenant A |
| **Conditions** | When, why, and under what limits? | Ticket is open; order is eligible for refund; amount is within limit |
| **Duration** | Until when is the permission valid? | During the shift, ticket-handling session, or temporary grant window |

For granted permissions, you also need to consider **approval source**, **enforcement path**, and **revocation method**. Having the `support_agent` role is only one input; deciding "whether this order may be viewed" also requires checking customer relationship, organization, specific task, and current state.

A clear policy statement:

> Support staff in tenant A may read necessary fields of orders belonging to tenant A while working on a valid support ticket; staff may only create refund requests, not self-approve or execute fund transfers.

The **what is not allowed** part helps define task boundaries and prevents over-provisioning.

### How do task-scoped permissions differ from plain authorization?

Authorization answers **who can do what**; task-scoped least privilege answers more deeply **why that permission must be granted, where it is bounded, and when it must be revoked**. A system with RBAC that only has two roles, `user` and `admin`, can still apply least privilege very poorly.

Similarly, read and write permissions need separation. An auditor needs to view figures without modifying transactions; an email-sending service needs to read appropriate recipient addresses without accessing payment tokens or password tables.

## 2. Core Design Principles

### 2.1. Default deny, purposeful grant

When creating a new account, token, or service, do not automatically inherit all system permissions. Define the smallest initial permission set sufficient for valid initialization. Every additional permission must have a business justification, an appropriate approver, and a defined scope.

At the enforcement layer, when no matching policy is found, the permission is not on the allow list, or the authorization source errors, the protected operation must **be denied**. Do not infer "no configuration means allowed".

### 2.2. Minimal privilege includes both action and scope

An `invoice.read` permission across all invoices is too broad if the task only requires reading one specific invoice. Constraints typically combine:

- **Action:** view only, create request, approve, execute, or revoke.
- **Object:** specific order, project, folder, bucket, repository, or resource.
- **Organization:** tenant, department, project, or user group the subject is authorized for.
- **Data:** only necessary fields, avoiding excess export of personal data, secrets, or payment details.
- **Environment:** staging differs from production; production admin access must be a separate decision.
- **Time:** valid while the task runs, with an expiration and a revocation mechanism.

Do not rigidly enforce "one role per operation" if that creates unmanageable role proliferation. The goal is **only the needed capability**, small enough to govern and clear enough to test.

### 2.3. Permissions belong to specific identities, not shared

Users, applications, servers, workers, and deployment pipelines should have distinct identities where that aids control and traceability. Using one `root` account or one shared API key across multiple services increases blast radius when credentials leak and prevents audits from identifying the source of an action.

For systems supporting workload identity, prefer short-lived, automatically issued credentials bound to the right workload/audience over static secrets reused everywhere. These mechanisms still require lifecycle management and appropriate grant policies.

### 2.4. Reduce permissions once the task ends

A permission granted for an incident response should not become a permanent privilege. Required controls include: expiration, session termination, revoking permissions when a ticket closes, and re-checking when a user transfers departments or leaves.

## 3. End-to-End Example: E-Commerce Refund Workflow

Consider a system with functions: customer support, order processing, refund approval, and calling the payment provider. If the entire team shares an `order_admin` role, any compromised account can create and execute refunds.

We separate duties so **each step uses the right permissions**:

| Subject | Valid Task | Needed Permissions | Unneeded Permissions |
| --- | --- | --- | --- |
| Support Agent | Look up order per ticket, create refund request | `order.read_limited`, `refund.request` on orders in assigned scope | `refund.approve`, `refund.execute`, viewing full payment data |
| Approver | Review evidence and decide on refund | `refund.review`, `refund.approve` within assigned limit and scope | Modifying original payment data or editing approval history |
| Refund Service | Execute approved requests | `refund.execute_approved` on eligible transactions | Reading full customer directory, editing user roles |
| Reporting Service | Aggregate refund status | Read only aggregated data needed for reports | Creating, approving, executing, or deleting refund requests |
| Infrastructure Admin | Operate technical components | Specific infrastructure permissions per duty shift | Business permissions to issue refunds or edit orders |

**Separation of duties** complements least privilege: the requester must not self-approve their own request when policy requires two independent people. However, separating permissions must be paired with identity verification and object constraints; two different roles that one person can assign to themselves still defeat the control.

### Processing flow and decision points

```mermaid
flowchart TD
    A[Support agent receives ticket] --> B{Has order read access and valid ticket?}
    B -->|No| X[Deny and log]
    B -->|Yes| C[Create scoped refund request]
    C --> D{Approver authorized and independent?}
    D -->|No| X
    D -->|Yes| E[Approve request within limit]
    E --> F{Service verifies request valid and unprocessed?}
    F -->|No| X
    F -->|Yes| G[Call payment provider with restricted permissions]
    G --> H[Reconcile status and write audit]
```

Boundaries to watch:

- `orderId`, `refundAmount`, or `role` sent by the browser are all **untrusted data**; the server must look up the resource and verify permissions based on identity and policy.
- Approvers need just enough evidence; having approval permission does not by default grant reading all customer data.
- Queue workers do not go through confirmation screens; they must verify source, approval status, amount, object, limit, and uniqueness of the request before calling the payment provider.
- Provider credentials only need refund permissions within the scope supported by the provider; separate test and production credentials.
- Refund commands must be protected against duplicate processing (e.g., idempotency keys and durable transaction state), because network retries can cause financial side effects.

Each checkpoint both protects **task-scoped permissions** and limits impact if a component fails.

## 4. Choosing the Right Policy Model: RBAC, ABAC, and Relationships

Authorization models support one another; choose based on the information the task actually needs.

| Model | Core Idea | Works Well When | Limitations if Used Alone |
| --- | --- | --- | --- |
| **RBAC** (role-based) | Roles map to allowed actions | Task groups are relatively stable: support, approver, auditor | `approver` is not enough to decide *which* transactions they may approve |
| **ABAC** (attribute-based) | Decisions based on subject, resource, action, and context attributes | Limits, tenant, region, order status, environment, time | Complex if attributes are untrusted or updated slowly |
| **ReBAC** (relationship-based) | Permissions based on relationship between subject and resource | Project owner, team member, ticket assignee | Requires relationship lifecycle management and updates; does not handle limits alone |

For example: "Support agents may create refund requests for orders belonging to their tenant that have an assigned ticket" can combine **RBAC** (`support_agent`), **ABAC** (tenant, order status), and **ReBAC** (assigned ticket). A small application does not necessarily need a complex policy engine; however, rules must be clear, centralized where needed, and testable.

### From requirement to invariant

A testable invariant:

> No subject may execute `refund.execute` if the refund request is not validly approved per policy, exceeds the limit, belongs to the wrong tenant, or has already been executed.

This invariant should be applied consistently across APIs, background jobs, and service-to-service calls. Merely hiding the `Execute` button in the UI creates no real security constraint.

## 5. Code Illustration: Verifying Permissions on the Exact Task

The following TypeScript example is **design pseudocode**, not complete production code. Authentication, policy checks, transactions, and auditing must be implemented, tested, and wired to real infrastructure.

```ts
async function submitRefundRequest(req, res) {
  const actor = requireAuthenticatedPrincipal(req);

  const orderId = parseOrderId(req.params.orderId);
  const amount = parseMoney(req.body?.amount); // Constrain type, currency, range
  if (!orderId || !amount) return res.sendStatus(400);

  // Tenant comes from server-side identity/policy, do not trust client input.
  const order = await orders.findAuthorizedTenantOrder(
    actor.tenantId,
    orderId
  );
  if (!order) return res.sendStatus(404);

  const access = await policy.evaluate({
    principal: actor,
    action: "refund.request",
    resource: order,
    context: { amount, ticketId: req.body?.ticketId }
  });

  // Unknown value or policy error is not "allow".
  if (access !== "ALLOW") return res.sendStatus(403);

  // Service continues verifying ticket, order status, amount,
  // limit, and creates request inside an appropriate transaction.
  const refund = await refundRequests.createValidated({
    actorId: actor.id,
    orderId: order.id,
    amount,
    ticketId: req.body.ticketId
  });

  return res.status(201).json({ refundRequestId: refund.id });
}
```

Design details that matter more than the snippet's syntax:

1. **Do not take permissions from the request.** Never let the client pass `isAdmin: true`, `allowedScopes`, or `tenantId` and treat them as trusted decisions.
2. **Check permissions on the exact resource.** `refund.request` for this order differs from the same action for an order in another tenant.
3. **Separate creating a request from executing a refund.** The API above does not directly call the payment provider; approval and execution are separate tasks.
4. **Limits must be evaluated against trusted sources.** User-submitted values are only inputs; policy must check against the refundable amount and the actor's limit, avoiding currency-unit or negative-number bugs.
5. **Prevent errors at time of use as well.** If permissions are revoked while a request waits in a queue, the executing service must verify status and authorization according to the action's rules, not merely trust a self-asserted "approved" flag.
6. **Prevent race / TOCTOU conditions.** When approval or execution can happen concurrently, use transactions, locks/state conditions, or equivalent mechanisms to prevent duplicate refunds or exceeding limits.

This structure makes **task-appropriate permissions** explicit in the API contract, rather than assuming "this user is logged in".

## 6. Restricting Permissions at Each Architectural Layer

Least privilege is only truly effective when enforced across **multiple trust boundaries**.

### 6.1. Edge and API gateway

The gateway can restrict admin endpoints to allowed identity groups or networks; verify tokens/audiences at the appropriate boundary; rate-limit; and block direct access to services that need not be public.

However, the gateway typically lacks context on "which refund request this user is approved for". **Gateway authentication does not replace business authorization in the service.** Headers carrying role, tenant, or user ID must have their origin protected and verified before trusting; proxies must strip or handle spoofed headers from clients.

### 6.2. Services and background tasks

Services use dedicated identities and check permissions for each sensitive action. Background tasks need a **workload identity**, an execution reason, and a clear scope of work. A "refund processing" worker does not need permissions to edit products, manage account roles, or download the entire customer database.

Permissions must be considered in both directions:

- **Inbound:** which service or actor may call the API?
- **Outbound:** which APIs, hosts, queues, or data may the service call?

For queue messages, `approvedBy` in the payload does not by itself prove that person approved it. The worker needs to fetch or verify approval status from a trusted source and re-check conditions at execution time.

### 6.3. Database and object storage

Accounts used by APIs should only be granted necessary table, operation, and object permissions. For instance, a reporting account does not need `UPDATE`/`DELETE` permissions on transaction tables.

```sql
-- Illustrative PostgreSQL example; actual role/schema design may differ.
CREATE ROLE report_reader LOGIN;

GRANT CONNECT ON DATABASE shop TO report_reader;
GRANT USAGE ON SCHEMA reporting TO report_reader;
GRANT SELECT ON TABLE reporting.refund_summary TO report_reader;

-- Do not grant INSERT, UPDATE, DELETE, or permissions on other sensitive tables.
-- In production, passwords/credentials must be managed via a trusted mechanism.
```

`GRANT SELECT` here still allows reading **every row and every column** of `reporting.refund_summary`. Thus, tables/views should contain only permitted data; when tenant scoping is needed, controlled views, Row-Level Security (RLS) policies, or another access model tested with proper context and DB roles can be used. Do not treat `SELECT` permission alone as a guarantee of tenant isolation.

For object storage, a worker that only generates PDF invoices does not need permissions to list or delete all buckets. Restrict actions, prefixes/objects, calling accounts, buckets, and environments according to the actual IAM model. Also check copies, backups, caches, and export files: data moved to another store must not implicitly widen permissions.

### 6.4. Operating system, containers, and infrastructure

A typical web application does not need to run as `root`, mount org-wide credentials, or hold host privileges. Use restricted OS accounts and filesystem permissions; when operating containers or orchestrators, configure service accounts, API permissions, volumes, network egress, and execution capabilities to match the task.

Similarly, a pipeline that only deploys one application should not have permission to edit every repository, secret, and environment. **Deployment execution permissions** should be separated from **authorization policy modification permissions** if risk and organizational structure warrant it.

## 7. Temporary Permissions: Just-in-Time and Special Access

Some tasks occur rarely yet require elevated permissions, such as data recovery, incident investigation, or running migrations. Granting permanent elevated permissions increases abuse risk. A better approach can be **just-in-time (JIT) access**: granting permissions only when needed, for a bounded time, and revocable.

Reference workflow:

```mermaid
flowchart LR
    A[Request special task] --> B{Subject eligible?}
    B -->|No| X[Deny]
    B -->|Yes| C[Approve per policy]
    C --> D[Grant exact operations and scope]
    D --> E[Perform task and audit]
    E --> F[Expire or revoke permission]
    F --> G[Check for residual permissions]
```

Information to record for temporary grants: **requester, approver if needed, reason, ticket, resource, action, duration, and usage events**. Not every task requires two-person approval; assurance levels should match the consequences.

Also distinguish:

- **Temporary user permissions:** used only during an incident shift or approved time window.
- **Short-lived workload credentials:** scoped to the task/job, appropriate audience, and scope.
- **Break-glass access:** controlled emergency permissions to recover systems. This is an exceptional case and should be protected by dedicated conditions and monitoring, not a permanent exception for every administrator.

Writing an expiration on a grant ticket is not enough: the enforcement system must **actually deny** once the permission expires. For issued tokens, understand their lifetime characteristics, revocation capability, and policy-update lag; highly sensitive operations may require direct permission checks at time of use.

## 8. Tying Permissions to Task and Identity Lifecycle

Least privilege is not a one-time configuration. Over time, permissions easily accumulate due to role transfers, ended projects, added integrations, or troubleshooting.

| Event | Decision Required | Risk if Skipped |
| --- | --- | --- |
| New account created | Grant minimal default permissions for assigned function | Broad permissions exist as soon as the account exists |
| Ticket or project assigned | Grant/resolve exact resource scope | Unassigned individuals still see data |
| Department transfer | Review and revoke old permissions before/when granting new ones | *Privilege creep*: accumulating permissions across many tasks |
| Ticket closed or shift ended | Revoke temporary permissions and related access relationships | Residual permissions after the need has passed |
| New service deployed | Create dedicated identity/credentials and specific policy | Reusing admin keys or shared roles |
| API, tenant, or data change | Assess impact on policies, caches, exports, and jobs | Old permissions expand scope unintentionally |
| Departure or integration offboarded | Disable corresponding permissions, sessions, tokens, and secrets | Old identities retain access capability |

**Periodic permission reviews** should rely on task needs, accountable owners, and appropriate usage evidence. "Not seen used in 90 days" is a review signal, not automatic proof that a permission is useless in all cases; emergency tasks and business cycles must be considered.

## 9. When Combined Permissions Create Paths Past Controls

A subject holding multiple seemingly harmless individual permissions can combine them to obtain higher privileges. For example:

- Permission to edit a job definition *and* permission to run that job under a privileged service account.
- Permission to create tokens for an application *and* permission to edit the application's default scopes.
- Permission to change a resource's owner *and* permission to approve requests on resources one owns.
- Permission to update an IAM policy *and* assign that policy to oneself.

Therefore, checking least privilege cannot just count permissions or inspect each permission in isolation. You must inspect **privilege escalation paths**, delegation rights, identity-modification rights, policy-editing rights, and the ability to make a privileged process execute on your behalf.

**Separation of duties example:** a pipeline author can propose a workflow, while modifying production deployment policies must be guarded by appropriate permissions, code review, or approvals. The pipeline account must not use permissions outside project scope by altering environments or secrets itself.

A grant decision should evaluate the **combined effect with existing permissions**, not just assess the new permission in isolation.

## 10. Fail Securely: Missing Permissions or Verification Errors Do Not Become Allow

Some systems choose to continue processing when the policy service fails in order to increase availability. For operations requiring authorization checks, this destroys the purpose of task-scoped least privilege.

**Wrong example:**

```ts
// WRONG: permission check error turns into allow.
async function canApproveRefund(actor, refund) {
  try {
    return await policy.can(actor, "refund.approve", refund);
  } catch {
    return true;
  }
}
```

**More principled design:**

```ts
async function canApproveRefund(actor, refund) {
  try {
    return (await policy.can(actor, "refund.approve", refund)) === true;
  } catch (error) {
    reportPolicyFailure(error); // Do not log sensitive info
    return false;
  }
}
```

In production, callers need to distinguish **denied due to missing permission** from **unable to evaluate due to system error** for proper response/monitoring (e.g., `403` vs. `503`). Yet in both cases, the protected action must **not be executed**.

Scenarios to design for:

- Policy has no matching rule: deny, do not grant default access.
- Cannot determine tenant or owner: do not drop resource-filtering conditions.
- Expired token, wrong audience, missing scope: deny per authentication policy.
- Service account lacks DB permission: error and alert; do not fall back to a full-privilege credential.
- Permission was revoked while a job sits in the queue: verify execution conditions remain valid, or protect with a well-designed bounded authorization mechanism.
- Audit is mandatory for a special task: if auditing cannot be guaranteed, do not proceed as if nothing is wrong.

Fail securely must be paired with availability planning, recovery procedures, and monitoring. Properly denying when a policy fails may disrupt functionality, but that is a constraint to handle in infrastructure design rather than silently skipping authorization verification.

## 11. Evaluating an Architecture Decision Before Deployment

Suppose a team wants to build a `bulk-export` service to export all invoices for financial reporting.

**Initial proposal:** the service uses DB credentials with read access across all tenants' data, writes files to a shared bucket, and logs download keys so operations can handle issues easily.

This design is simple but creates a large blast radius if the service is buggy or credentials leak.

### Analyzing options

| Item | Broad Permissions | Task-Scoped |
| --- | --- | --- |
| Identity | Shared DB admin account | Dedicated workload identity for bulk-export |
| Data | Read all tables and all tenants | Only required reporting data, per approved tenant/task |
| Actions | Read, modify, delete freely | Read source only; create objects only at required prefix |
| Inputs | Client sends `tenantId` and file path | Server verifies tenant scope; object identifiers generated by service |
| Duration | Long-lived static credentials | Short-lived credentials and per-export scoped permissions where feasible |
| Export path | Broadly scoped bucket/links | Private bucket, tenant-bound objects, time- and permission-limited download links |
| Observability | Log all data and URLs | Audit actor, purpose, data type, object ID; protect secrets |

Every option has operational trade-offs. For instance, creating separate identities/roles adds management overhead, while checking permissions per tenant adds steps. However, **restricting permissions at the source** usually cuts impact dramatically if the export service is exploited.

### A short ADR should record

1. Specific task and exact data types that must be processed.
2. Which identities request/approve/process, and which trust boundaries are crossed.
3. Minimal permissions by **action + resource + condition + duration**.
4. Enforcement mechanisms: service policy, IAM/DB permissions, network controls, bucket, and caches.
5. Exception/bypass paths (admin, background jobs, migrations, direct access).
6. Error cases, revocation method, auditing, and operational cost.
7. Acceptance criteria proving permissions are sufficient for valid tasks and deny out-of-scope requests.

## 12. Verifying Least Privilege Through Testing

A good policy must support legitimate tasks while denying out-of-task actions. Testing only "API succeeds as admin" does not prove the design is secure.

| Scenario | Expected Result |
| --- | --- |
| Support agent creates refund request for an assigned order | Allowed if status and limit are valid |
| Support tries to approve or execute refund | Denied; no transaction generated |
| Approver approves a request they created under separation-of-duties policy | Denied |
| Approver approves above limit | Denied or routed to higher approval workflow |
| User A tries to read tenant B's order using a known ID | Returns no tenant B data |
| Ticket-scoped permission has expired | No further access granted on that ticket |
| Worker receives message claiming `approved: true` while source status is unapproved | Does not execute refund |
| Worker tries accessing DB table outside its task | Denied by DB/IAM |
| Policy service errors or cannot determine permission | Action is not executed |
| Permission revoked while job is queued | Job cannot bypass effective policy during processing |
| Report export account tries `DELETE` on transactions table | Denied by DB permissions |
| Service receives valid-signature token with wrong `audience` or `scope` | Denied before processing privileged functionality |

### Sample acceptance criteria

```gherkin
Scenario: Support agent only creates request, does not self-execute refund
  Given agent S belongs to tenant A and is assigned ticket T for order O
  When S submits a valid refund request for O
  Then the system only creates the request in pending-approval status
  And has not called fund transfer execution

Scenario: Approver cannot exceed authority
  Given agent S has refund.request but not refund.approve
  When S sends an approval request for a request S created
  Then the system denies it
  And the refund request status remains unchanged

Scenario: Temporary permission revocation
  Given user M is granted refund.approve until time T
  When M tries to approve after time T
  Then the system denies it
  And no valid approval is recorded

Scenario: Authorization service unavailable
  Given the policy service cannot produce a decision
  When a task requiring refund.execute runs
  Then no new refund transaction occurs
  And the error is recorded per operational policy
```

When testing, verify **no side effects**: no status updates, no external outbound calls, no cross-tenant writes. Also test non-UI paths such as batch jobs, internal APIs, and queue workers.

## 13. Misconceptions to Avoid

**"A non-admin account already has minimal privileges."** Role names do not prove actual scope. A `viewer` role might still read all customer data or internal secrets.

**"Having read access means reading all data."** Read permissions also need restriction by resource, tenant, data column, time, and business purpose.

**"Using RBAC means no need to check resource relationships."** Roles express general capabilities; ownership, tenant, limits, and state rules may require additional evaluation.

**"With mTLS, a service can call any internal API."** mTLS authenticates peers and protects the channel. Endpoint or resource permissions must still be restricted per task.

**"One-off service accounts can be granted broad permissions."** A temporary job can still fail, be compromised, or leak credentials. Permissions should be minimal and valid only for the needed duration.

**"Adding more approval steps is enough."** If an approver can also self-elevate, forge evidence, or execute outside the workflow, multiple checkboxes do not create real separation of duties.

**"Grant broad permissions to avoid operational errors."** This hides missing permission design and creates severe escalation paths. When a legitimate function is denied, add the exact missing permission, test it, and govern it by policy.

## 14. Scenario Exercises

### Scenario A — Thumbnail generation service

A worker only reads images from an upload bucket and writes resized images to a thumbnail bucket. The team proposes granting full object storage admin permissions to avoid permission errors.

*Hint:* identify required read and write operations on the exact buckets/prefixes using a dedicated workload identity; restrict list/delete permissions, disallow access to other buckets, and inspect egress paths.

### Scenario B — Employee transfers departments

An employee moves from support to finance. The system grants the new role while keeping all previous support roles intact.

*Hint:* review and revoke permissions no longer serving the task; check ticket-based permissions, active tokens, and combined roles that could create a privilege escalation path.

### Scenario C — Refund approval API

A user with `refund.approve` submits a refund approval for another tenant, with an amount ten times their limit.

*Hint:* permission name alone is insufficient. Check tenant, relationship to request, limit, state, and separation of duties; fail securely with no side effects.

### Scenario D — Emergency production access

Operations needs to fix a production configuration during a brief incident, but current accounts lack permission.

*Hint:* design JIT/break-glass access with an owner, scope, duration, auditing, and revocation; do not permanently grant the highest admin role to everyone.

### Scenario E — Pipeline capable of escalating privileges

A CI job cannot edit IAM policies, yet has permission to edit the configuration of a service running under an admin role and trigger deployment of that role.

*Hint:* evaluate combined permission effects and indirect execution paths with high privilege. Protect edits to workload identities, job definitions, and deployments; restrict strictly to permissions serving the pipeline.

## 15. Pre-Deployment Design Checklist

1. Are business tasks specifically described, or is a generic role like `operator`/`admin` used?
2. Have **principal, action, resource, condition, duration** been listed for each critical permission?
3. Are permissions separated by tenant, resource, operation, environment, and required data type?
4. Can anyone approve and execute the same transaction in violation of separation-of-duties policy?
5. Are identities of users, services, jobs, and pipelines distinguished with proper credential management?
6. Do paths like internal APIs, queues, databases, caches, object storage, and migrations have corresponding controls?
7. When rules are missing, context is absent, timeouts occur, or tokens expire, are privileged operations denied?
8. Are temporary permissions, exception grants, and post-transfer permissions revoked on time?
9. Can new permissions combine with old ones to cause indirect escalation?
10. Do tests genuinely prove **permitted tasks work** and **out-of-scope tasks are denied without side effects**?

## Takeaways

- **Task-scoped least privilege** means granting the exact capability needed for the job: **who**, **does what**, **on which resource**, **under what conditions**, and **for how long**.
- RBAC is one tool; when a task depends on tenant, owner, limits, or state, combine it with appropriate attribute- and relationship-based controls.
- Permissions of **services, workers, pipelines, and database accounts** must also be minimal; UI authorization does not protect direct access paths.
- Permissions should only exist while needed; manage **granting, usage, review, expiration, and revocation**.
- When permissions cannot be verified, **do not allow sensitive actions**. Defense in depth across services, data, and infrastructure limits impact if a check is missed.

Before approving a new permission, ask: **"If this identity were compromised today, what could an attacker do beyond the task we just assigned?"** Any excess capabilities in that answer are the starting point for narrowing permissions right at the design stage.

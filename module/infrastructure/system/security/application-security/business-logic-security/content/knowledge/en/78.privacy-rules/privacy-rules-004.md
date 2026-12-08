# Purpose based access

## 1. Data access by business purpose

**Purpose based access** is access control based on a system-verified data usage purpose within a specific business context. A decision must answer simultaneously: who is acting, what action, on which object, to accomplish which task, and which data is needed for that task.

For example, a support agent is tasked with handling a customer's delivery complaint. In this task, they may need to view delivery status and partial contact details. Holding support permissions does not automatically grant permission to export the entire customer list to run a promotional campaign.

Two actions may both read the `customer` table yet serve different purposes, require different data scopes, and have different approval conditions. A system that merely checks `role=SUPPORT` before every customer query easily grants broader permissions than the task being performed.

In the **Privacy Rules** chapter of the business logic security module, the goal is to turn data usage rules into enforceable and testable conditions. The topic combines business invariants, object-level authorization, task state machines, transactions, idempotency, and logic abuse testing.

After this lesson, learners should be able to:

- Express purposes using clear policies and workflow evidence.
- Bind permissions to subject, tenant, task, object, data fields, and expiration.
- Enforce decisions across APIs, queries, background tasks, and outputs such as export files.
- Test relabeling purpose, switching objects, replaying decisions, or diverting data to another task.

## 2. Roles, actions, purposes, and data usage conditions

These concepts must be distinguished to avoid using one label for every decision:

| Concept | Question | Example |
|---|---|---|
| Subject | Who is requesting? | Support agent A, data export worker |
| Role or capability | Which kind of work can the subject perform? | Order support, privacy request handling |
| Action | What do they want to do with the resource? | Read, update, search, export, send to recipient |
| Object | Which data scope is targeted? | Customer C, order O, tenant T |
| Purpose | What outcome does using the data achieve? | Resolving delivery complaint for order O |
| Task context | What evidence proves the task is valid? | Assigned ticket, active status, valid time window |
| Data condition | Which data may be used and which outputs are permitted? | Order status, partially masked phone, no export |

A purpose should be concrete enough to drive authorization decisions. Labels like `BUSINESS`, `INTERNAL_USE`, or `CUSTOMER_CARE` are usually too broad without detailed rules behind them.

Business purpose must also be distinguished from organization-defined data usage conditions. The system may need to check contact permission status, sharing scope, or processing approvals under applicable policy. A string `purpose=SUPPORT` does not prove those conditions are satisfied. Do not assume every activity uses the same consent mechanism, nor assume one consent allows all future uses.

NIST describes ABAC as deciding access by evaluating attributes of subjects, objects, operations, and environmental conditions against policy. Verified purpose can be implemented as part of this model's context; this is a design choice, not a claim that merely adding a `purpose` attribute solves privacy control. See [NIST SP 800-162 — Guide to Attribute Based Access Control](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

## 3. Building a purpose and data-scope matrix

Before writing code, build a matrix for tasks that actually exist. The following table is a hypothetical policy for a commerce platform:

| Purpose code | Business evidence | Required objects and data | Permitted actions | Additional restrictions |
|---|---|---|---|---|
| `DELIVERY_SUPPORT` | Active delivery ticket assigned to handler | Related order; delivery status, display name, contact info per handling step | Read needed data, add valid responses | No customer list export; expand fields only when step requires |
| `REFUND_REVIEW` | Refund request in review step with assigned reviewer | Order, payment reference, and required evidence | View review record, record decision per permission | Cannot bypass approval or alter locked amounts |
| `PRIVACY_REQUEST_FULFILLMENT` | Request with verified requester and scope | Exact person's data within approved scope | Produce output fulfilling request | Separately check export permission and recipient |
| `SERVICE_ANALYTICS` | Approved analytics job | Permitted datasets and aggregations | Read analytics output per policy | Does not automatically unlock detailed identified profiles |
| `CAMPAIGN_CONTACT` | Approved campaign with valid contact conditions | Contact list in permitted segment | Send via designated service | Re-check conditions at execution time |

The table must be tailored to the specific system. A field needed at delivery verification is not implicitly needed on every support screen. Partially masked data can still be sensitive in certain contexts.

If an employee holds both support and marketing roles, a ticket-handling request must derive permissions from the active support context. Do not merge fields across all purposes the person has ever been allowed to perform and return a full profile.

With multiple purposes in one batch, separate the sub-tasks and corresponding decisions, or define an explicitly approved combined task. Clients must not append a broad purpose to a list to elevate permissions across every item in the batch.

## 4. Invariants that must hold

The grant condition can be expressed as a conjunction of conditions:

```text
ALLOW if and only if an allow rule exists and all required conditions hold:
  subject is appropriately authenticated
  AND within permitted tenant scope
  AND authorized to perform the action
  AND task exists, is active, and is validly assigned or delegated
  AND task purpose permits the action on the requested object
  AND data fields and result scope are within bounds
  AND current data usage conditions are satisfied
  AND no mandatory deny condition applies.
```

Key invariants include:

1. **No self-certified purpose:** client-supplied values are merely proposals or references for the server to verify.
2. **No cross-object leakage:** permission in a task for customer A does not apply to customer B.
3. **No cross-tenant leakage:** tasks or resource identifiers in another tenant do not expand permissions.
4. **No action escalation:** read permission on one screen does not allow export, sharing, or updates.
5. **No excess data:** return only rows and fields needed for the current step.
6. **No lingering context:** completed, expired, or revoked tasks do not keep granting access through new requests.
7. **No purpose drift via outputs:** caches, files, events, or search results must be controlled per corresponding usage scope.
8. **Fail closed on missing info:** missing tasks, unrecognized purposes, or unavailable required attributes must result in denial or temporary error per contract.

Purpose control cannot read intent inside a user's mind. The system enforces it by binding permissions to evidenced tasks, minimizing retrievable data, recording activity, and controlling outputs. Data already shown to a person can be memorized or copied, so design must narrow scope and combine operational accountability.

## 5. Deriving purpose evidence from workflows

### 5.1. Client-sent data vs. server-trusted data

An API may receive:

```http
GET /support/tasks/T-42/orders/O-17/view
Authorization: Bearer <access-token>
```

`T-42` and `O-17` remain untrusted inputs. The server must load the task in the right tenant, verify the assignee, status, and relationship between the task and the order. Only then is the effective purpose determined.

Example server-constructed context:

```json
{
  "subjectId": "agent-7",
  "tenantId": "tenant-a",
  "action": "SUPPORT_ORDER_VIEW",
  "taskId": "T-42",
  "taskVersion": 8,
  "purpose": "DELIVERY_SUPPORT",
  "resourceScope": { "orderIds": ["O-17"] },
  "workflowStep": "INVESTIGATE_DELIVERY",
  "expiresAt": "2026-12-01T09:30:00Z"
}
```

This JSON illustrates verified internal data. Sending the same structure from a browser does not make it trusted context. `action` must be mapped from the actual API operation; never let the client switch to a less restricted action while the server still runs a sensitive query.

Attribute sources can be specified as follows:

| Attribute | Expected trusted source | What to check |
|---|---|---|
| Subject and session | Authentication system | Session still valid; do not use body IDs to impersonate |
| Tenant | Session and verified membership | Chosen tenant must be within subject's scope |
| Task assignment | Workflow store | Matches current authorized person or group |
| Purpose, handling step | Workflow definition and task state | Cannot self-edit labels or skip approval steps |
| Object scope | Task data relationships | Cannot use arbitrary IDs to expand scope |
| Data classification and conditions | Policy store and governance metadata | Current value, clear source, and version |
| Time and environment context | Trusted system | Do not use self-reported timestamps or device info as sole proof |

### 5.2. Preventing fake task creation for access

If any employee can open a ticket for any customer and assign it to themselves to view full profiles, having a `taskId` ceases to be a useful barrier.

Task creation and assignment workflows also need rules: who may open tasks, what linked evidence is required, initial scope, when approval is needed, and who may expand data. A free-text note like “needed for work” can support auditing but does not replace grant conditions.

Data classification labels and usage conditions must also be protected. Someone wanting to read a restricted field must not also hold permission to relabel it as public data within the same request.

## 6. State machine for purpose-based authorization

An illustrative model for tasks requiring approval:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Authorized approver
    APPROVED --> ACTIVE: Start exact task
    ACTIVE --> COMPLETED: Completed
    ACTIVE --> REVOKED: Revoked
    ACTIVE --> EXPIRED: Expired
    REQUESTED --> REJECTED: Rejected
```

In this model, only `ACTIVE` can grant purpose-based data access, and remaining conditions must still be satisfied. A simpler system might omit a separate `APPROVED` state, yet must explicitly define when work takes effect.

These operations must be controlled:

- Approval and activation must not be performed by subjects lacking authority.
- Reassigning handlers must update permissions for old and new handlers under the same rules.
- Expanding customer, field, or action scope requires corresponding authority.
- Completion or revocation must stop issuing new decisions under that task.
- Reopening a task requires valid conditions and a new version when policy demands; old requests must not revive automatically.
- Editing a purpose's display name must not silently change the meaning of the policy code.

For sensitive data, extra approval or separating requester from approver may be required. Emergency exception mechanisms must be a dedicated workflow with their own permissions, expiration, scope, and auditing; do not use a client-sent `breakGlass=true` flag to bypass all policy.

## 7. Decision and enforcement architecture

The system can be organized into these roles:

- **Policy Enforcement Point (PEP):** protects actual operations at the service or data access layer.
- **Policy Decision Point (PDP):** evaluates attributes and returns decisions.
- **Attribute sources:** provide task status, assignment, classification, and data usage conditions.
- **Policy management store:** holds purpose definitions, rules, and approved versions.

```mermaid
flowchart TD
    A[Request or background job] --> B[Authenticate and determine actual action]
    B --> C[Load task context and trusted attributes]
    C --> D[Evaluate policy]
    D -->|Deny or missing conditions| E[Do not read sensitive data]
    D -->|Allow with constraints| F[Apply row, field, and obligation scopes]
    F --> G[Controlled data query or mutation]
    G --> H[Purpose-aligned output and audit record]
```

A useful decision usually needs more than a boolean:

```text
effect: ALLOW or DENY
action: evaluated action
tenantScope: permitted tenant
resourceConstraint: permitted object constraints
allowedFields: set of fields permitted to read or update
transformations: mandatory masking or aggregation
outputConstraints: row limits, export limits, recipients
taskVersion and policyVersion: versions used
validUntil: time limit of the decision
auditRequirements: recording obligations to enforce
```

The PEP must deny if it cannot fulfill a mandatory obligation. Returning `ALLOW` with `mask phone` is unsafe if the application layer skips masking.

OWASP recommends denying by default and checking authorization on every request. Under this model, requests to check include detail APIs, search, GraphQL, file downloads, admin tasks, and background workers; see [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Do not check only at the UI or gateway and assume all internal calls serve the right purpose. The data-owning service needs controls matching the objects and actions it executes.

## 8. Applying row, field, and action limits to data

### 8.1. Filter before fetching sensitive data

An easy-to-miss flaw is loading the entire profile and deleting a few fields in the UI. Data has already passed through application memory, logs, caches, or another serializer.

Queries should be built from verified decisions, fetching only needed data. The SQL example below illustrates reading display name and order status for a delivery task:

```sql
SELECT o.id AS order_id,
       o.delivery_status,
       c.display_name
FROM workflow_task t
JOIN task_assignment a
  ON a.tenant_id = t.tenant_id
 AND a.task_id = t.id
JOIN task_order_scope s
  ON s.tenant_id = t.tenant_id
 AND s.task_id = t.id
JOIN orders o
  ON o.tenant_id = s.tenant_id
 AND o.id = s.order_id
JOIN customer c
  ON c.tenant_id = o.tenant_id
 AND c.id = o.customer_id
WHERE t.tenant_id = :trustedTenantId
  AND t.id = :requestedTaskId
  AND a.subject_id = :authenticatedSubjectId
  AND a.active = TRUE
  AND t.status = 'ACTIVE'
  AND t.purpose = 'DELIVERY_SUPPORT'
  AND t.expires_at > CURRENT_TIMESTAMP
  AND o.id = :requestedOrderId;
```

`requestedTaskId` and `requestedOrderId` are bound input parameters in the query; naming does not make them trusted. Relational and tenant conditions are what constrain them to permitted scope. `trustedTenantId` and `authenticatedSubjectId` come from verified context.

The query illustrates only part of the conditions. It must accompany checks on role, action, workflow step, current policy, and other obligations. Key constraints and data relationships must prevent duplicate assignment or scope records from inflating results unexpectedly.

When projections vary by purpose, map field names via a server-managed allowlist. Never concatenate `fields` from the request directly as SQL column names. Use parameters for values and construct query structures under strict control.

### 8.2. Filtering indirect inference paths too

These paths can also leak data:

- `count`, pagination, or totals computed over a set broader than permitted view scope.
- Filtering or sorting by a field the user is not authorized to know.
- Search suggestions, snippets, validation errors, and “object exists but is blocked” messages.
- GraphQL resolvers returning restricted fields via another branch.
- Endpoints downloading attachments, images, or change histories belonging to restricted objects.

For example, masking birth date in responses while allowing customer filtering by exact birth date still discloses information through search results. Thus, policies must cover returned fields, filterable fields, and permitted aggregations.

For analytical data, assess the risk of inferring an individual from overly small groups or combined queries. An isolated group-size threshold does not prove data is safely anonymous for all uses.

### 8.3. Restricting modifiable fields

Read permission on a record does not allow modifying every attribute of that record. For update tasks, use an allowlist of modifiable fields, validate new values, and check valid state transitions.

Never let a support request self-modify `purpose`, `customerId`, data classification labels, or contact-permission evidence. These fields can themselves be grant conditions and require separate administrative flows.

## 9. Illustrating Java flow and consistency boundaries

The pseudocode below illustrates a task-scoped read path. The APIs represent design contracts, not complete copy-and-run code:

```java
SupportOrderView readDeliveryOrder(Principal principal,
                                  TaskId requestedTask,
                                  OrderId requestedOrder) {
    var scope = trustedScope.from(principal);
    var action = Action.SUPPORT_ORDER_VIEW; // Determined by endpoint.

    return transactions.withAuthorizationBoundary(() -> {
        var task = tasks.requireCurrentTaskForAccess(scope, requestedTask);
        var metadata = orders.requirePolicyMetadataWithinTask(
            scope, task, requestedOrder);

        var context = purposes.fromVerifiedWorkflow(scope, task, action);
        var decision = policy.requireAllowed(
            context, metadata, SupportOrderFields.forCurrentStep(task));

        var plan = queryPlans.compileAllowlistedProjectionAndScope(
            scope, task, requestedOrder, decision);
        var rows = orders.fetchAuthorizedProjection(plan);
        var view = views.applyRequiredTransformations(rows, decision);

        authorizationBoundary.requireStillValid(context, decision);
        audit.appendRequiredReadEvent(context, decision, view.recordCount());
        return view;
    });
}
```

Components must uphold these contracts:

- `requireCurrentTaskForAccess` checks tenant, subject or assignment, state, and expiration rather than merely returning records by ID.
- `requirePolicyMetadataWithinTask` fetches only minimal metadata needed for the decision within task scope; never load full private profiles before checking authorization.
- `fromVerifiedWorkflow` derives purpose from trusted state; never copy arbitrary client `X-Purpose`.
- `compileAllowlistedProjectionAndScope` applies the decision's row and field conditions to the actual query.
- `applyRequiredTransformations` enforces masking or transformation obligations and never serializes full entities afterward.
- `withAuthorizationBoundary` and `requireStillValid` must have concrete consistency guarantees described for the architecture; method names alone create no guarantee.
- Denial events need an appropriate separate recording path; do not place all denial logs inside a transaction that rolls back with the request.

### 9.1. When tasks and data are in the same database

Appropriate locks, versions, or conditional updates can coordinate decisions with operations. Paths that change assignments, revoke tasks, and expand scope must follow the same synchronization protocol.

For instance, if a data update requires `taskVersion=8`, the task advancing to version 9 before the write must cause the operation to re-check or fail per contract. Never read the version and ignore it on update.

Locking a task row does not automatically lock every attribute source. Membership rights or policies in other services still need corresponding change-handling mechanisms. Transaction isolation levels must also be understood correctly; a transaction annotation does not automatically synchronize across services.

### 9.2. When attributes reside across multiple services

Define when decisions take effect, maximum acceptable revocation latency, and how stale attributes are detected. Policy versions, permission versions, revocation events, and short lifetimes with current-state checks can be used.

A signed token only proves data was issued by a trusted source under the corresponding verification method. An unexpired token does not prove the task is currently active. Where revocation before expiration is needed, an appropriate check or revocation enforcement mechanism must exist.

Data a user has already received cannot be retracted merely by changing a status in the database. Revocation policies must describe which future requests and effects are blocked, along with how system-managed copies are handled.

For long flows or data streams, re-checking can occur in chunks bounded by size and time. Never claim absolute instant revocation if check intervals, caches, or data already sent before revocation exist.

## 10. Propagating context across services and background jobs

A service with broad read privileges can become an abuse point if it trusts all internal calls. For example, a front-end API attaches `purpose=DELIVERY_SUPPORT` and asks the customer service to export all data using service account permissions.

When delegating, keep clear:

```text
Who initiated the operation?
Which service or worker is executing?
Which task, purpose, tenant, and objects are permitted?
Which actions, fields, and outputs are permitted?
Until when is delegation valid and how is it revoked?
```

Context may be passed via a reference to a durable task or protected delegation proof. If tokens are used, verify issuer, audience, executing subject, scope, expiration, and current revocation status per contract. Never pass raw user tokens to every worker just to keep broad permissions handy.

Workers must authenticate their own service identity and verify assigned work. Both worker permissions and delegated permissions must allow the operation; a technically broad service account must not expand the assigned scope.

For export jobs running after a user clicks a button:

1. At job creation, verify export request permission and store the verified context reference.
2. When the worker starts, reload the current task, permissions, and data conditions.
3. While reading in chunks, ensure pagination or filter changes do not expand scope.
4. Before publishing the file, verify permissions and output conditions per contract.
5. At file download, verify the downloader's permissions and artifact state.

A job accepted into a queue does not mean it must be completed at all costs after permissions are revoked. Intermediate data and unpublished files need cleanup policies, access rights, and retention limits.

## 11. Idempotency, caches, and output files

### 11.1. Stale results still need current permissions

Idempotency prevents retries from creating extra jobs or business effects, yet does not grant perpetual permission to read old results.

For instance, someone validly created an export file and was later removed from the task. Retrying the same idempotency key may be recognized as the same operation, yet the system must still check permissions before returning sensitive data or download paths. Only a minimal receipt may be returned if they remain permitted to view receipts per policy; never default to replaying the entire cached response.

Idempotency scope and fingerprints must bind meaningful values:

```text
tenant + subject + action + task + effective purpose
+ object scope + projection + filters + approved destination
```

Context versions must be stored to detect changes in content or permissions. Using the same key while changing purpose, recipient, or filters must not silently reuse or overwrite results. When current permissions no longer allow access, recognizing a duplicate key does not override a denial decision.

### 11.2. Caches must carry permission scope

Caching solely by `customerId` can let a full result from one task serve another less-privileged task. Depending on design, cache keys and metadata must reflect tenant, subject scope or proven equivalent permission group, purpose, object, fields, transformations, and relevant policy versions.

Never put secrets or raw personal data into cache keys just to separate scopes. Private caches also require access permissions and retention limits.

Allow-decision caches need expiration or invalidation aligned with revocation requirements. A TTL longer than acceptable revocation latency creates a window where stale permissions stay effective. Merely adding `policyVersion` to the key does not help if services keep fetching the old version indefinitely.

Distinguish internal source-data caches from authorized-result caches. A service caching source data must still apply current policy before releasing data to callers.

### 11.3. Files are resources that need protection

Each sensitive artifact should have an owner, tenant, source task, purpose, data scope, permitted recipients, status, and expiration. Screen-read permission does not automatically permit creating or downloading artifacts.

If direct signed URLs to object storage are used, understand the true validity duration and revocation capabilities of that mechanism. A URL still working after APIs deny access can keep leaking the file. When current permissions must be checked on each download, an authenticated download gateway or revocable reference fitting the architecture can be used.

Never send sensitive download links to addresses arbitrarily altered by clients. Destinations must be verified and within approved scope. Expiration or revocation must address both the artifact record and underlying data accessibility.

## 12. Data reuse, derived outputs, and logging

Data read for one purpose does not become freely usable data across all downstream systems. Track points where copies or new data are created:

- Analytics warehouses, search indexes, and reporting replicas.
- Temporary files, attachments, or content sent via notifications.
- Aggregated data, search vectors, or inputs to automated classification systems.
- Technical logs and audit events.

Removing names or replacing customers with an ID does not guarantee data is anonymous. Evaluate linkability, remaining attributes, usage scope, and permitted outputs. Derived outputs can also contain sensitive information.

If data moves to a new task, evaluate the new purpose, applicable conditions, data scope, and recipient rights. Never merely relabel metadata on a copy and treat the new usage as valid.

Audit policies must record enough to answer who, what, under which task, under which purpose and version, in which scope, and with what outcome. Example:

```json
{
  "eventType": "PURPOSE_ACCESS_DECISION",
  "subjectId": "agent-7",
  "tenantId": "tenant-a",
  "taskId": "T-42",
  "purpose": "DELIVERY_SUPPORT",
  "action": "SUPPORT_ORDER_VIEW",
  "resourceRef": "O-17",
  "decision": "ALLOW",
  "reasonCode": "ASSIGNED_ACTIVE_TASK",
  "policyVersion": "delivery-policy-12",
  "taskVersion": 8,
  "fieldSetId": "delivery-summary-v2",
  "recordCount": 1
}
```

There is no need to copy entire customer profiles into events to prove authorization was checked. Identifiers in audit logs still need protection; audit read rights, retention periods, and tamper-detection capabilities must be managed.

If audit recording is a mandatory obligation of an action, define the response when the logging system is unavailable. Do not silently drop the obligation, nor use an unbounded buffer as a new resource-exhaustion point.

Observing patterns such as an employee opening many unrelated tasks, repeatedly requesting field expansions, or exporting right before closing tasks can aid investigation. Behavioral signals supplement authorization decisions; they do not replace mandatory checks before reading data.

## 13. Handling errors, exceptions, and policy changes

| Scenario | Behavior to define |
|---|---|
| Unrecognized purpose or missing task | Deny; do not fall back to a broadly privileged default purpose |
| Lacking object permission | Deny under resource-protection contract without leaking data in errors |
| Failed to load required attributes or PDP error | Temporary error or deny per policy; do not default to allow |
| Failed to execute data-masking obligation | Do not return raw data as a fallback |
| Task completed, expired, or revoked | Issue no new decisions from stale context |
| Decision expired or version mismatch | Re-evaluate or deny |
| Valid exception workflow exists | Apply approved scope, expiration, and auditing for the exception |

Operations can distinguish lack-of-permission errors from dependency errors while avoiding disclosing the existence of private records in responses. Detailed reason codes for investigation must be protected, not automatically exposed to clients.

Every policy change must assess impacts on active tasks, pending jobs, caches, and existing artifacts. One management approach uses stable purpose codes, rule versions, and controlled release processes.

New policies should be tested against both allowed and denied cases. If running shadow evaluations to observe impact, the currently effective decision must still be enforced. Never let testing mechanisms become paths returning data forbidden by active policy.

Emergency exceptions require clear usage conditions, proper verification, minimal scope, expiration, and post-use review. Having an emergency reason does not authorize skipping tenant checks, pulling unrelated data, or exporting to arbitrary destinations.

## 14. Logic attack scenario testing

Every test must inspect data actually read and emitted, state changes, audits, and background tasks. A `403` response is insufficient if data was already written to logs or files beforehand.

### 14.1. Creating sample dataset and permissions

```text
Tenant A:
  Customer C1 has order O1; customer C2 has order O2.
  Employee S1 has support role.
  Task T1: DELIVERY_SUPPORT, ACTIVE, assigned to S1, scope O1.
  Task T2: ACTIVE but assigned to another employee.

Tenant B:
  Customer C3 has order O3 and its own tasks.

Policy:
  T1 permits viewing O1's delivery summary.
  T1 forbids export, forbids full email, forbids changing data classification.
```

First test the valid case: S1 reads O1 via T1 and receives the exact projection. Queries do not load forbidden fields, transformations run, and audit contains accurate context.

### 14.2. Authorization and purpose test matrix

| Scenario | Expectation |
|---|---|
| Change header or body to broader purpose | Does not change T1's effective purpose |
| Use T1 but swap O1 for O2 | Cannot read out-of-scope order |
| Use task or order from tenant B | No cross-tenant access |
| Use T2 assigned to someone else | Denied without valid delegation |
| Self-create and self-assign task to view arbitrary customer | Creation and assignment flow grants no unauthorized scope |
| Send `status=ACTIVE` for unapproved task | Cannot bypass state machine |
| Request full email via `fields` or GraphQL | Denied or restricted per contract; forbidden field not exposed |
| Filter or sort by forbidden field | Creates no out-of-policy inference path |
| Call export endpoint using screen-view permission | Requires separate export action permission and workflow |
| Use multiple purposes in same request | Does not merge permissions into broader dataset |
| Employee holds multiple roles | Decided by currently verified task |
| Call data service directly or via internal API | Purpose and object controls still enforced |
| Send signed context to wrong receiving service | Denied per delegation scope |
| Worker uses broadly privileged service account | Does not exceed assigned task scope |
| Query count, search, or download related files | Equally adheres to permitted scope and actions |
| PDP or attribute source unavailable | Does not return data via default-allow branch |
| Transformer or mandatory audit write fails | Handled per obligation; never returns raw data or skips controls |

### 14.3. Testing revocation, concurrency, and retries

1. Valid read via T1, then revoke T1. New requests must be blocked per effective time and committed revocation latency, even with cached data.
2. Reassign handler while an operation is running. Verify locking or version protocol gives correct outcome under defined consistency boundary.
3. Change projection policy, then call again from an instance that has not received the update event. Must not retain stale permissions beyond allowed limit.
4. Create valid export job, revoke task before worker starts. Worker does not proceed using broad service privileges.
5. Revoke while a long export is running. Verify re-evaluation points, intermediate data, publish step, and defined stop latency.
6. Create artifact, then remove creator's permissions. Download API and all file access paths must reflect designed actual revocation capabilities.
7. Replay same idempotency key after losing permission. Never replay sensitive content simply because the previous attempt was permitted.
8. Use same key with different purpose, filters, projection, or recipient. Never overwrite or replay out-of-scope results.
9. Make data-mutating transaction fail after permission check. No business effects or success events contradicting commit outcome.
10. Replay background event via another worker. Delegated permission and idempotency must both hold, creating no extra outputs or expanding recipients.

Include tests for rows, columns, and indirect effects. Use repository spies, query projection assertions, or test file stores to prove forbidden data never traverses protected processing paths.

## 15. Designs that undermine the meaning of purpose

| Design | Logic flaw | Fix |
|---|---|
| Trusting client-asserted `purpose` | Anyone can pick a broad-privilege purpose | Derive and verify from workflow |
| Having support role allows reading all customers | Lacks task relationship and object scope | Combine role, task, tenant, and relationships |
| Checking only that purpose string is in enum | Valid string does not prove valid work | Verify task evidence and state |
| Providing all fields then hiding in UI | API, logs, or serializers still have data | Server-enforced projections and obligations |
| Checking permissions only at job creation | Permissions can expire before read or release | Check across job lifecycle and output |
| Caching by object ID | Mixes data across purposes and permission groups | Properly scoped, versioned, revocable caches |
| Signed token alone is enough | May target wrong recipient, exceed scope, or be revoked | Check full required context and current status |
| Retries replay full stale response | Current read permissions may be gone | Verify permissions before replaying data |
| Relabeling copy with new purpose | Fails to check new usage conditions | Evaluate purpose and permissions of downstream output |
| Staff self-approving every expansion | Workflow stops being independent evidence | Separate authority by risk level |
| Emergency flag skipping all controls | Exceptions become full-bypass paths | Scoped and time-limited exception workflow |

## 16. Design exercise

A platform has three staff groups: delivery support, refund review, and campaign outreach operations. One person can belong to multiple groups. Customer data resides in a shared store, while workflows, policies, and export jobs run in separate services.

Design:

1. Purpose catalog, actions, fields, and object scopes for each job.
2. Trusted attribute sources and how to prevent creating fake tasks to read profiles.
3. State machine for granting, reassigning, expanding scope, and revoking permissions.
4. Policy decisions with projections, row conditions, transformations, and output constraints.
5. Consistency boundaries for reads, updates, and revocations when attribute sources span multiple services.
6. How delegation is passed to workers, idempotency handling, and checks before publishing or downloading exports.
7. Caching strategy, auditing, and intermediate data handling after permission changes.
8. At least one purpose-switching test, one cross-object test, and one post-revocation replay test.

The design must prove where purpose evidence comes from, where permissions are bounded, and what prevents data from flowing to another task outside permitted scope. Purpose-based access is effective when paired with controlled workflows, minimal queries, consistent state, and output checks throughout the data lifecycle.

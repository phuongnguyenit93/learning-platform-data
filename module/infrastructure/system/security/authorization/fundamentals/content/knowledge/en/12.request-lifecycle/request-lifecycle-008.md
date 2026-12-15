# Audit Logging in the Authorization Request Lifecycle

A contract-management application receives `POST /contracts/C-17/approve`. The caller is logged in, yet holds only contract-read permission, not approval permission. The server returns `403 Forbidden`. Days later, the security team needs to know: **who attempted to approve**, **under which role**, **on which contract**, **in which tenant**, **what the system decided**, and **whether any data changed**.

If logs show only `POST /contracts/C-17/approve 403`, investigators lack context. If events are recorded only after successful updates, denied attempts leave no trace. If the system logs "approved" immediately when the PDP returns `ALLOW` while the database update fails, the audit holds false records.

**Audit logging** in the *request lifecycle* means producing a structured trail of **identity, authorization decision, actual action, and outcome** at key points of a request. Audits support compliance reviews, incident investigation, detecting privilege-bypass attempts, and proving policy enforcement. They **do not replace** server-side permission checks: unauthorized access must be blocked before data is leaked or altered.

## 1. How Does Auditing Relate to Authentication and Authorization?

A request is evaluated as:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

In real systems, policy engines may use richer internal effects such as `PERMIT`, `DENY`, `NOT_APPLICABLE` (no policy applies), and `INDETERMINATE` (unable to evaluate due to error). These outcomes are distinct from whether the **business operation actually completed**.

| Concept | Role in request | What should be stored in audit |
| --- | --- | --- |
| **Authentication** | Identify calling user or service, verify session/token | Verified identity or failure reason code, never raw tokens |
| **Authorization (PDP)** | Evaluate subject–action–resource–context | Decision effect, reason code, policy version |
| **Enforcement (PEP)** | Block or allow action to proceed, fulfill mandatory obligations | Whether decision was enforced, which obligations were required/completed |
| **Business execution** | Read, update, approve, grant permission, or export data | Real outcome, state/version change, never confuse ALLOW with success |
| **Audit storage/monitoring** | Persist trail and supply evidence to authorized parties | Event ID, timestamp, trace/correlation ID, integrity and storage status |

Key point: **PDP allow** only means the request *may* proceed if all other conditions hold. It does not prove the database committed, a file was generated, or the user received the data. Therefore, distinguish **decision events** from **execution events**.

Example:

```text
AUTHORIZATION_DECIDED  effect=PERMIT  action=invoice.approve
BUSINESS_ACTION_FAILED  reason=STALE_INVOICE_VERSION

Must NOT record:
INVOICE_APPROVED          // because the invoice was not actually approved
```

For a denied access attempt:

```text
AUTHORIZATION_DECIDED  effect=DENY  reason=ACTION_NOT_GRANTED
ACTION_BLOCKED          action=invoice.approve
No INVOICE_APPROVED event
```

## 2. Audit Logs vs. Access Logs, Application Logs, and Tracing

Different telemetry types complement each other without fully replacing one another:

| Trail type | Purpose | Example | Limitations |
| --- | --- | --- | --- |
| **Access log** | Know which requests hit the API, when, and HTTP status | `PATCH /documents/D-10 → 403` | Usually lacks policy, subject, scope, and reason |
| **Application log** | Diagnose program behavior and errors | `Database timeout on update` | Changes with code, lacks a stable audit contract |
| **Distributed trace** | Follow hops across services and latency | `gateway → policy → documents → db` | Traces may be sampled or retained briefly |
| **Security/audit event** | Trace security- and business-significant decisions and actions | `user-42 attempted document.update on D-20; DENY` | Requires explicit schema, access control, integrity, and retention |

Never rely solely on **trace sampling** to capture evidence of approvals or permission changes: traces can be dropped by sampling. Audits need collection/retention policies matched to risk; some events require durable persistence even when tracing is overloaded.

One HTTP request can generate **multiple audit events**. Conversely, a background job with no active HTTP request still needs an audit trail because it executes a protected action.

## 3. Where Should Audits Be Recorded in the Request Lifecycle?

Illustrative flow for updating document D-10:

```mermaid
sequenceDiagram
    actor U as Caller
    participant API as API / PEP
    participant PDP as Policy Decision
    participant DB as Business Data
    participant AUD as Audit Store
    U->>API: PATCH /documents/D-10
    API->>API: Authenticate, generate requestId
    API->>DB: Load membership/resource from trusted source
    API->>PDP: subject + action + resource + context
    PDP-->>API: PERMIT/DENY/INDETERMINATE + reason
    alt Not PERMIT
        API->>AUD: Record decision / appropriate reason
        API-->>U: Reject or error, no data write
    else PERMIT
        API->>API: Check obligations, input, version
        API->>DB: Transaction: update + mandatory audit/outbox
        alt Commit succeeded
            DB-->>API: Committed
            API-->>U: Success response
        else Conflict / error
            DB-->>API: Rollback
            API->>AUD: Record appropriate failure event
            API-->>U: Conflict / error, do not report updated
        end
    end
```

The diagram separates **decision auditing** from **business-change auditing**. Whether audits are written inside the database transaction or to a separate audit store depends on the architecture and how mandatory each event is.

| Point in lifecycle | Notable events | Example |
| --- | --- | --- |
| **Request received** | Generate `requestId`/`correlationId` to link steps | `REQUEST_RECEIVED` (typically telemetry; not every request needs durable audit) |
| **Authentication** | Failed login, invalid token, resolved subject | `AUTHENTICATION_FAILED` |
| **Attribute loading** | No valid membership found, missing permission data, source failure | `SUBJECT_SCOPE_INVALID` or `POLICY_ATTRIBUTE_UNAVAILABLE` |
| **PDP decision** | Permit, Deny, NotApplicable, Indeterminate, and reason | `AUTHORIZATION_DECIDED` |
| **PEP enforcement** | Blocked, unable to mask, unable to fulfill mandatory audit | `ACTION_BLOCKED` / `ENFORCEMENT_FAILED` |
| **Business operation** | Read released, update/approve/grant committed | `DOCUMENT_READ_RELEASED` / `INVOICE_APPROVED` |
| **Async task** | Job accepted, executed, failed, or completed | `EXPORT_QUEUED`, `EXPORT_COMPLETED` |
| **Revocation/policy admin** | Permission, role, ownership, or policy changed | `PERMISSION_REVOKED`, `POLICY_UPDATED` |

You do not need to log every item on every endpoint. Identify **security-relevant events** and those required for accountability; avoid dumping unnecessary personal data indiscriminately.

### DENY Requests Must Still Be Observable

If someone probes other users' object IDs repeatedly, logging only `ALLOW` misses BOLA/IDOR attack signals. Record and detect Deny events involving sensitive actions, cross-tenant attempts, and unauthorized permission changes.

When the caller cannot be authenticated, record `actorId: null` alongside permitted network metadata and a reason code like `INVALID_TOKEN`. **Never populate actor from an unverified `userId` field in the request.**

### Audits Must Not Leak Information via Errors

An API may return `404 Not Found` to conceal another tenant's resource. Internal audits can still capture the true reason code when policy allows, **but never expose that sensitive detail in responses**, headers, or broadly accessible logs.

## 4. Designing an Audit Schema Around Subject, Action, Resource, and Context

A stable schema simplifies searching, correlation, and cross-service investigations.

| Field group | Examples | Meaning |
| --- | --- | --- |
| **Event identity** | `eventId`, `occurredAt`, `schemaVersion` | Identify event, timestamp, and parsing rules |
| **Request identity** | `requestId`, `correlationId`, `traceId` | Link events across the same request and multiple hops |
| **Actor** | `actorType`, `actorId` | Who directly sent the request or executed the step |
| **Delegated subject** | `subjectId` when distinct from actor, `delegationGrantId` | On whose behalf and under which delegated grant |
| **Action** | `document.update`, `report.export` | Business action, not just HTTP method |
| **Resource** | `resourceType`, `resourceId` | Specific object requested |
| **Scope** | `tenantId`, `projectId` if needed | Organization/project scope from trusted data |
| **Policy** | `decision`, `reasonCode`, `policyVersion` | Basis of the authorization decision |
| **Enforcement** | `obligationsRequired`, `obligationsCompleted` | Which obligations the PEP fulfilled |
| **Business outcome** | `statusBefore`, `statusAfter`, `resourceVersion` | Actual state when a write committed |
| **Correlation** | `approvalRequestId`, `jobId`, `idempotencyKeyId` | Trace long-running workflows and retries |
| **Operational context** | `serviceId`, `requestChannel` | Where the action executed |

Include only fields **truly required** for auditing and permitted under the organization's privacy policy. Not every system must collect IP addresses, user-agents, or device info; if collected, assess sensitivity and retention limits.

A denied decision event:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-7831",
  "occurredAt": "2026-11-28T10:00:00Z",
  "requestId": "req-502",
  "correlationId": "corr-502",
  "actorType": "user",
  "actorId": "user-lan",
  "tenantId": "tenant-A",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-20",
  "eventType": "AUTHORIZATION_DECIDED",
  "decision": "DENY",
  "reasonCode": "OBJECT_ACCESS_DENIED",
  "policyVersion": "document-access-v6",
  "actionExecuted": false
}
```

A success event must be created only once the actual result is guaranteed by contract:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-7832",
  "occurredAt": "2026-11-28T10:01:00Z",
  "requestId": "req-503",
  "actorType": "user",
  "actorId": "user-mai",
  "tenantId": "tenant-A",
  "action": "invoice.approve",
  "resourceType": "invoice",
  "resourceId": "INV-17",
  "eventType": "BUSINESS_ACTION_COMMITTED",
  "decision": "PERMIT",
  "reasonCode": "APPROVAL_AUTHORIZED",
  "statusBefore": "submitted",
  "statusAfter": "approved",
  "resourceVersion": 8,
  "policyVersion": "invoice-approval-v4"
}
```

In the second example, `PERMIT` is the applied decision; **`BUSINESS_ACTION_COMMITTED`** states that the change committed. If commit fails, record a failure event instead of keeping a false success event.

### Actor and Subject Are Not Always Identical

For a PDF-generation service acting on a user's behalf:

```text
actorId            = pdf-service
delegatedSubjectId = user-lan
delegationGrantId  = grant-218
action             = report.read
resourceId         = R-17
tenantId           = tenant-A
```

Recording only `user-lan` hides which service called the API. Recording only `pdf-service` loses who initiated it. For delegation, support impersonation, or workers, retain a verified **delegation provenance chain**. Never trust a client-supplied `X-User-Id` header.

## 5. How Much Is Enough? Data Minimization and Log Protection

Audit logs are themselves **sensitive resources**. Centralized logs can reveal user behavior, tenant structure, document titles, or HR events. Over-logging inadvertently creates a high-value data store needing strict protection.

**Do NOT log:**

- Passwords, access/refresh tokens, session cookies, API keys, secret keys, OTP codes, or account-recovery answers.
- Full request/response bodies containing HR data, medical records, account numbers, salaries, or internal documents.
- URL query strings containing tokens or secrets unless scrubbed.
- Before/after values of sensitive fields merely to prove an update happened.
- Stack traces containing sensitive contents in audit events visible to unauthorized log readers.

**Prefer:**

- Stable, scoped identifiers with access controls; pseudonymize where appropriate.
- Standardized `action` and `reasonCode` enums rather than free-form client strings.
- Resource type, tenant, policy version, record ID, and approval IDs needed for traceability.
- Change metadata like `changedFields: ["title", "status"]`, omitting old/new contents unless genuinely needed.
- Trusted UTC timestamps, request correlation, and verified actor/subject.

### Sensitivity of Reason Codes Themselves

Codes like `TENANT_MISMATCH` or `DOCUMENT_CLASSIFIED_RESTRICTED` aid security investigations, yet could leak object existence if returned to callers. Therefore **log contents and API messages need not match**. Separate audit read permissions, scoping access for operations, security, and auditors on a least-privilege basis.

If users are allowed to view a document's own activity history, expose a dedicated **authorized history API**, never direct access to the internal audit store.

## 6. Auditing Permit, Deny, Indeterminate, and Execution

A trustworthy system separates two questions:

1. **What did the policy decide?**
2. **What did the PEP and business logic actually do?**

| Policy result | Enforcement outcome | What audit must reflect |
| --- | --- | --- |
| PERMIT | Data legitimately released | Permit decision and data-release event if required by policy |
| PERMIT | Database rollback due to version conflict | Valid Permit yet action failed; do not record "updated" |
| PERMIT | Failed to complete mask/audit obligation | Unprotected data withheld; record enforcement failure |
| DENY | Request blocked | Deny, reason code; no business changes |
| NOT_APPLICABLE | No granting policy | Not executed; log missing policy/mapping |
| INDETERMINATE | PDP timeout or missing facts | Not executed; log evaluation failure and raise ops alert |
| Unauthenticated | Request blocked prior to policy | Authentication failure; do not fabricate identity |
| Resource not found | Not executed | Distinguish true non-existence from concealed resource per log policy |

**Deny by default** and **fail closed** still apply. When a decision fails due to an error, never convert it to Permit to preserve UX. However, distinguish operational errors from genuine Denies so audit metrics aren't skewed and security teams aren't misled.

### Obligations: When Auditing Is Mandatory

A policy may return Permit with an **audit obligation**. The PEP must ensure this obligation finishes **before the deadline defined in the contract**. For highly sensitive data access, durable audit persistence may be required before sending the response. If the audit store fails, the API must never quietly send raw data and log later.

Not every telemetry log is a mandatory obligation. Distinguish:

- **Mandatory audit:** without it, the action cannot complete per policy.
- **Best-effort telemetry:** used for metrics and observability; telemetry failures do not necessarily block the action if policy does not require it.
- **Deny audits:** if audit writing fails, the action must still **never be allowed**; alert operations rather than turning Deny into Permit.

Avoid requiring hard-to-guarantee states like "email delivered to recipient inbox" synchronously if the system lacks confirmation. For async flows, define the obligation as **durably recording an event in the outbox**.

## 7. TypeScript Example: PEP Audits Decisions Before Returning Data

Scenario: a user requests an HR profile with `name` and `salary`. Regular viewers receive only `name`; payroll staff may also see `salary`. Policy returns Permit/Deny and requires auditing; the PEP must **check the exact decision**, project returned fields, and withhold the response if mandatory auditing fails.

Below is framework-agnostic TypeScript pseudocode. Infrastructure helpers (`authenticate`, `loadMembership`, `loadEmployee`, `auditWriter`, etc.) must be implemented in the application.

```ts
type Action = "employee.read";
type Role = "viewer" | "payroll";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Employee = {
  id: string;
  tenantId: string;
  name: string;
  salary: number;
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reasonCode: string;
  policyVersion: string;
};

type AuditEvent = {
  eventId: string;
  requestId: string;
  actorId: string;
  tenantId: string;
  action: Action;
  resourceId: string;
  eventType: "AUTHORIZATION_DECIDED";
  decision: Decision["effect"];
  reasonCode: string;
  policyVersion: string;
};

function decideRead(
  member: Membership,
  employee: Employee,
): Decision {
  if (!member.active || member.tenantId !== employee.tenantId) {
    return {
      effect: "DENY",
      reasonCode: "MEMBERSHIP_OR_TENANT_INVALID",
      policyVersion: "employee-v3",
    };
  }

  if (member.role !== "viewer" && member.role !== "payroll") {
    return {
      effect: "DENY",
      reasonCode: "ROLE_NOT_GRANTED",
      policyVersion: "employee-v3",
    };
  }

  return {
    effect: "PERMIT",
    reasonCode: "READ_AUTHORIZED",
    policyVersion: "employee-v3",
  };
}

async function readEmployee(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized(); // 401

  const requestId = trustedRequestId(request);
  let member: Membership | null;
  let employee: Employee | null;

  try {
    member = await loadMembership(
      principal.id,
      request.params.tenantId,
    );
    if (!member) return forbidden();

    // Load scoped by verified tenant, never trust tenantId in body.
    employee = await loadEmployee({
      id: request.params.employeeId,
      tenantId: member.tenantId,
    });
    if (!employee) return notFound();
  } catch (error) {
    await reportOperationalFailureSafely(
      requestId, "ATTRIBUTE_LOAD_FAILED", error,
    );
    return serviceUnavailable();
  }

  const decision = decideRead(member, employee);

  const event: AuditEvent = {
    eventId: createEventId(),
    requestId,
    actorId: principal.id,
    tenantId: employee.tenantId,
    action: "employee.read",
    resourceId: employee.id,
    eventType: "AUTHORIZATION_DECIDED",
    decision: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: decision.policyVersion,
  };

  if (decision.effect !== "PERMIT") {
    // Audit failures must never turn DENY into read access.
    try {
      await auditWriter.append(event);
    } catch (error) {
      await alertAuditFailureSafely(requestId, error);
    }
    return forbidden();
  }

  // Never return raw entity. Build response strictly with granted fields.
  const body =
    member.role === "payroll"
      ? { id: employee.id, name: employee.name, salary: employee.salary }
      : { id: employee.id, name: employee.name };

  try {
    // Example policy requires mandatory audit before releasing data.
    await auditWriter.append(event);
  } catch (error) {
    await alertAuditFailureSafely(requestId, error);
    return serviceUnavailable();
  }

  return ok(body);
}
```

**Limitations of the example:** the illustrative policy assumes `viewer`/`payroll` roles were loaded reliably for the exact tenant; production systems also check **object-specific permissions**, membership status, field sensitivity, purpose of use, or other ABAC rules. Production code must also distinguish attribute-load errors from missing permissions. When `append` succeeds, its contract must clarify whether it performs **durable persistence** or only buffers temporarily.

With an out-of-process PDP, validate the decision schema at runtime and handle `INDETERMINATE`/timeouts; TypeScript types alone are insufficient. Any outcome other than a valid `PERMIT` must **release no data**.

### Do Not Equate Auditing with Business Success

Audit `AUTHORIZATION_DECIDED / PERMIT` confirms only that policy allowed the read. If serialization or network transport fails before the client receives the body, do not infer `EMPLOYEE_READ_DELIVERED` from that event. If business rules require counting **released accesses** or **completed downloads**, define separate checkpoints and note server observability limits (e.g., the server cannot prove a human read the content after delivery to the browser).

## 8. Write Operations: Audits Must Be Transactionally Consistent

For `invoice.approve`, `permission.grant`, or `document.delete`, auditing may be a mandatory accountability record. A dangerous design bug:

```text
1. Check authorization -> PERMIT.
2. UPDATE invoices SET state='approved'; COMMIT.
3. INSERT audit_event fails.
4. API returns error, yet invoice is approved with no trace.
```

When an audit must coexist with a mutation, write **the business record and the audit in the same transaction** if in the same datastore, or use a **transactional outbox** for external audit systems.

```mermaid
flowchart TD
    A["Authenticated + PDP Permit"] --> B["BEGIN transaction"]
    B --> C["Lock/verify state, version, still-valid permissions"]
    C --> D{"Valid?"}
    D -- "No" --> X["ROLLBACK / DENY or CONFLICT"]
    D -- "Yes" --> E["Write business mutation"]
    E --> F["Write audit row + outbox event"]
    F --> G{"All steps succeeded?"}
    G -- "No" --> X
    G -- "Yes" --> H["COMMIT"]
    H --> I["Return committed result"]
    I --> J["Worker delivers outbox to audit store / monitoring"]
```

TypeScript pseudocode:

```ts
async function approveInvoice(request: Request) {
  const actor = await authenticate(request);
  if (!actor) return unauthorized();

  return db.transaction(async (tx) => {
    const invoice = await tx.invoices.findForUpdate(
      request.params.tenantId,
      request.params.invoiceId,
    );
    if (!invoice) return notFound();

    const membership = await tx.memberships.findActive({
      userId: actor.id,
      tenantId: invoice.tenantId,
    });
    const decision = authorizeApproval(membership, invoice);

    if (decision.effect !== "PERMIT") return forbidden();

    const changed = await tx.invoices.approveConditionally({
      id: invoice.id,
      tenantId: invoice.tenantId,
      expectedState: "submitted",
      expectedVersion: invoice.version,
      approverId: actor.id,
    });
    if (!changed) return conflict();

    const eventId = createEventId();
    await tx.auditEvents.insert({
      eventId,
      actorId: actor.id,
      action: "invoice.approve",
      tenantId: invoice.tenantId,
      resourceId: invoice.id,
      resourceVersion: invoice.version + 1,
      eventType: "BUSINESS_ACTION_COMMITTED",
      policyVersion: decision.policyVersion,
    });

    await tx.outbox.insert({
      eventId,
      eventType: "invoice.approved",
      resourceId: invoice.id,
    });

    return ok({ invoiceId: invoice.id });
  });
}
```

This is **pseudocode** for a real transaction: `findForUpdate`, `approveConditionally`, and `db.transaction` are not a specific library API. If audit/outbox insertion fails, the transaction must **rollback** the update as well; if update preconditions no longer match, never write a committed approval event. If permissions/memberships change concurrently, application consistency rules must ensure the decision remains valid at commit per policy.

**Note on event naming:** inserting `BUSINESS_ACTION_COMMITTED` inside a transaction is a **commit-conditional intent**. It persists durably only if the commit succeeds; workers or other systems must never read or publish it prior to commit.

### Transactional Outbox Does Not Mean Exactly-Once Delivery

A worker may re-read the same outbox row after sending yet before marking it sent. Therefore, the audit sink or consumer needs **idempotency by `eventId`**, retries, backlog monitoring, and dead-letter handling. "Outbox committed" proves the event was durably queued, **not that the external audit system has ingested it yet**.

If policy requires auditing in the destination system **before executing the action**, committing an outbox alone and returning success may be **insufficient**. Design an appropriate guarantee level, or share the durable audit store with the transaction. The audit obligation contract must define exact completion criteria.

### Should Failed Requests Be Audited?

Events like `BUSINESS_ACTION_FAILED` or `APPROVAL_CONFLICT` can be written via a separate path after rollback. Never try writing a "failed" event inside a transaction about to roll back and assume it was saved. Diagnostic failure events can go to an independent audit sink with documented reliability guarantees.

## 9. Multi-Step Requests, Service-to-Service Calls, and Background Tasks

In a distributed system, an export operation might traverse:

```text
Browser -> API Gateway -> Reports API -> Export Worker -> Object Storage
            requestId        jobId            exportId
```

Auditing only at the API Gateway misses which permissions the worker used, which reports were read, and whether a file was produced. Auditing only at the worker can lose the initiating user and delegation proof.

**Maintain a controlled correlation chain:**

- `correlationId`: groups steps of the same overall workflow.
- `requestId`: identifies each individual service call.
- `jobId`: correlates an asynchronous task.
- `actorId`: service/user executing the current hop.
- `delegatedSubjectId` and `delegationGrantId` when acting on a user's behalf.
- `action`, `resourceId`, `tenantId`: bound to the exact object and scope.
- `decision` and `policyVersion` at **every enforcement point** making its own decision.

A request may succeed at **queuing the job**, yet the job may fail later. Audits should distinguish:

```text
EXPORT_JOB_ACCEPTED  -> system accepted and persisted the job
EXPORT_JOB_STARTED   -> worker started processing
EXPORT_JOB_BLOCKED   -> denied during worker authorization evaluation
EXPORT_JOB_COMPLETED -> file completed per contract
DOWNLOAD_GRANTED     -> download URL/access authorized
```

Never log `EXPORT_COMPLETED` just because a queue message was created. If permissions are revoked while queued, the worker must re-evaluate per policy; audits should show it **did not execute** rather than silently continuing on stale grants.

## 10. Protecting Audit Logs from Tampering and Unauthorized Access

Someone privileged enough to alter business data might try to erase their tracks. Therefore, the audit store needs independence and proper trust boundaries.

| Measure | Meaning |
| --- | --- |
| **Append-oriented/immutable storage** | Restrict editing/deleting written events; audit modifications require special governance |
| **Separation of duties** | People able to modify business data cannot trivially edit/delete audits |
| **Service account controls** | Audit-writing workers hold only insert privileges, not full store administration |
| **Integrity checks** | Signatures, hash chains, external cross-checks, or suitable verification mechanisms |
| **Trusted timestamps** | Use server UTC time, never trust client-submitted `occurredAt` |
| **Policy-driven retention and deletion** | Retain long enough for audits; do not keep indefinitely in violation of rules |
| **Encryption and read access controls** | Only authorized teams view user and resource details |
| **Monitoring** | Alert on audit writer failures, outbox backlogs, or anomalous events |
| **Schema versioning** | Remain able to parse historical events as schemas evolve |
| **Recovery / backup** | Restore logs and verify continuity per organizational requirements |

**No single technique automatically provides universal "non-repudiation."** Hash chains help only if keys, anchor points, and storage are protected; overly broad admin privileges or ability to wipe the entire chain remain risks. Accurately state the guarantees your system actually provides.

### Who May View Audits?

A `tenant_admin` may need to see data-change history within tenant A, but must never read tenant B's audits or internal security events outside their authority. Audit query APIs also need **authorization by subject–action–resource–context** and tenant/object filtering.

Avoid letting regular users see `DENY` details for hidden resources, since that can confirm the existence of unauthorized documents.

## 11. Testing Auditing in the Request Lifecycle

Unit tests on event-builder functions do not prove auditing actually runs. Test **API entry points**, durable event persistence, and the absence of side effects upon Deny or failure.

| Case | Request or error | Expectation |
| --- | --- | --- |
| 1 | User A reads an authorized document | Permit decision; data returned within scope |
| 2 | User A edits user B's document with same role | Deny with proper trail; document B unchanged |
| 3 | Tenant A user requests tenant B resource | No data leaked; audit records safe reason per policy |
| 4 | Invalid token | No spoofed identity attributed; may record `AUTHENTICATION_FAILED` |
| 5 | PDP timeout | No execution; evaluation failure event/alert recorded |
| 6 | PDP returns `NOT_APPLICABLE` | No default Permit; appropriate reason code recorded |
| 7 | Policy Permit yet masking obligation fails | Unmasked data withheld; enforcement audit/alert |
| 8 | Policy Permit yet mandatory pre-read audit write fails | Sensitive response withheld |
| 9 | Update Permitted yet database conflict | No `BUSINESS_ACTION_COMMITTED` event written |
| 10 | Audit/outbox insert fails in transaction | Business change rolled back |
| 11 | Client retries same request after timeout | Business operation not duplicated; audit notes retry if needed |
| 12 | Worker re-processes outbox row with same `eventId` | Sink avoids duplicate events per idempotency contract |
| 13 | Long-queued export job after grant revoked | Worker does not exceed permissions; blocked/failure event recorded |
| 14 | Client sends spoofed `X-User-Id` or `tenantId` | Audit records verified identity/scope |
| 15 | Logs/tracing run at debug level | No tokens, cookies, or salaries appear in logs |
| 16 | User A calls audit API for tenant B | DENY per audit policy |
| 17 | Policy/schema evolves | Events retain versions and consumers parse cleanly |
| 18 | Outbox backlog/consumer error | Ops alerts fire and retry/reconciliation works |

Tests must inspect **the database, outbox, export files, and audit sink**, not just HTTP status codes. For events requiring durable persistence, verify the exact completion checkpoint.

### Pseudocode Transaction Test Hints

```ts
test("does not approve invoice if mandatory audit write fails", async () => {
  auditRepository.failNextInsert("database unavailable");

  const res = await api.post("/invoices/INV-17/approve")
    .asAuthorizedApprover("user-mai");

  expect(res.status).not.toBe(200);
  expect(await invoices.stateOf("INV-17")).toBe("submitted");
  expect(await outbox.countFor("INV-17")).toBe(0);
});

test("Deny produces neither mutations nor success events", async () => {
  const res = await api.patch("/documents/D-20")
    .asUser("user-lan")
    .withBody({ title: "Modified" });

  expect(res.status).toBe(403);
  expect(await documents.titleOf("D-20")).not.toBe("Modified");
  expect(await audit.count({
    action: "document.update",
    eventType: "BUSINESS_ACTION_COMMITTED",
    resourceId: "D-20",
  })).toBe(0);
});
```

This is **test pseudocode**; replace helpers with your concrete framework and database. Also assert that Deny events appear as required by audit policy, rather than checking only the absence of success events.

## 12. Scenario Exercise

An expense-management app has two tenants A and B. The API handles:

- `expense.read`: view expense claims within permission scope.
- `expense.approve`: approve based on role, limit, and no-self-approval rule.
- `expense.export`: export data, requiring mandatory audit before releasing the file.
- `permission.grant`: grant scoped permissions, recording grantor and approval proof.

**Scenario A:** Minh, an employee in tenant A, tries to approve a claim he created himself. The server returns `403`.

**Scenario B:** Mai, a manager in A, receives Permit to approve E-21. At update time, the database detects a stale version and rolls back.

**Scenario C:** Mai receives Permit to export E-21, yet the mandatory audit store is down.

**Scenario D:** A PDF worker reads E-21 on Mai's behalf; the job was queued while Mai had permission, yet by execution time her permission was revoked.

**Answer:**

1. For each scenario, which decision event and execution event must be recorded? Which event **must NOT appear**?
2. For A and B, why might both requests "fail" yet require distinct reason codes?
3. For C, can you release the file and audit later? What condition decides?
4. For D, how must the audit capture actor, delegated subject, grant, job ID, and decisions at each hop?

### Suggested Answers

| Scenario | Appropriate decisions and audits |
| --- | --- |
| **A** | `AUTHORIZATION_DECIDED / DENY / SELF_APPROVAL_FORBIDDEN`; no `EXPENSE_APPROVED` |
| **B** | `AUTHORIZATION_DECIDED / PERMIT`, then `BUSINESS_ACTION_FAILED / STALE_VERSION`; no committed success event |
| **C** | Do not release file if audit is an obligation that must complete before export; record/alert enforcement failure, never report exported |
| **D** | Worker must verify active permissions per policy; record worker actor, represented user Mai, grant/job/correlation IDs, and blocked outcome if permission was lost |

Scenario C also highlights the difference between a **mandatory audit record durably persisted** and **best-effort asynchronous telemetry**. Know which milestone the product's obligation contract requires, and never treat the two as interchangeable.

## Key Takeaway

**Audit logging in the request lifecycle** must reflect **who acted, what action, on which resource/tenant, what policy decided, and what actually happened**. Separate `PERMIT/DENY` decisions from whether actions committed or data was released. Audits must cover denied requests, evaluation failures, and background tasks; preserve actor/delegated-subject provenance, correlation IDs, policy versions, and strictly necessary metadata. When auditing is a mandatory obligation, the PEP must enforce the exact completion checkpoint per contract; for data mutations, use transactions/outboxes and idempotency to avoid lost trails or false success logs. Finally, **audit logs are sensitive data themselves**: never log secrets, and protect read/write access, integrity, and retention.

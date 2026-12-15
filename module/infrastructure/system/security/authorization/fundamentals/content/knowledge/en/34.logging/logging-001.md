# Log permit decision: Recording access allow decisions

## 1. Context and objectives

In the **Logging** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, **Log permit decision** refers to recording a **PERMIT** (allow) authorization decision so you know which subject was permitted to perform which action, on which resource, in which context, and based on which policy.

A permit decision is not simply an "HTTP 200" or a "successful login". For example, Alice is authenticated, holds the Analyst role in tenant A, and has been shared report R17. The backend allows Alice to run the report scoped to department D1's data. A useful log must reflect the **report:run → PERMIT** decision on R17, along with the tenant boundary and the applicable policy. This log should not contain the returned sales data rows or Alice's access token.

The purpose of logging PERMIT decisions is to support **auditing, incident investigation, anomaly detection, verifying that policies behave as intended, and analyzing the impact of permission changes**. Logging does not replace server-side authorization checks, and a past PERMIT event does not by itself grant access to a current request.

This lesson connects directly to the **subject – action – resource – context** model, the boundary between authentication and authorization, RBAC, ABAC, object-level permissions, tenant isolation, server-side enforcement, and testing for access control vulnerabilities.

After completing this lesson, you will be able to:

1. Distinguish which events represent a **PERMIT decision** and which represent **actual action completion**.
2. Design a log schema sufficient to trace decisions without leaking sensitive data.
3. Place appropriate logging points at the PDP, PEP, service, API, and background job layers.
4. Link PERMIT events with the policy version, granted data scope, and request/trace ID.
5. Choose granularity, retention periods, protection mechanisms, and handling strategies when the log/audit sink is unavailable.
6. Test to detect incorrect allow decisions, missing logs, and discrepancies between decisions and enforcement.

## 2. PERMIT is a policy result, not a business outcome

When receiving a request, an application typically goes through these steps:

1. **Authentication:** verify identity or session credentials.
2. **Authorization:** check permissions by subject, action, resource, and context.
3. **Enforcement:** apply the decision along with any row/column restrictions, tenant boundaries, conditions, or additional obligations.
4. **Execution:** execute the action such as reading a report, modifying a resource, or generating an export.
5. **Result:** return a response or job outcome.

A **PERMIT** decision at step 2 means **the policy allowed the action in the evaluated context**. It does not guarantee that step 4 succeeded: the database might time out, the object's state might change, or an additional check might reject the operation before commit.

| Event | Question answered | Example | Should it replace a PERMIT log? |
| --- | --- | --- | --- |
| **Authentication success** | Who authenticated? | Alice logged in with MFA | No; does not prove permission on R17 |
| **Authorization decision: PERMIT** | Does the policy allow this specific action on this resource? | Alice is permitted to run R17 in tenant A | This is the event to record |
| **Authorization decision: DENY** | What did the policy deny? | Bob is not allowed to download R17 | Different from PERMIT, but also important |
| **Action started** | Has the backend begun execution? | Report query sent to the database | No; may only reflect execution state |
| **Action succeeded** | Did the operation complete? | Report file generated successfully | Complements PERMIT, does not replace it |
| **Action failed** | Why did the operation fail? | Database timeout even though policy allowed it | Does not mean the PERMIT decision was wrong |

Example:

~~~text
10:00:00.110  AUTHENTICATION_SUCCESS  Alice
10:00:00.116  AUTHORIZATION_DECISION PERMIT  report:export  R17
10:00:00.120  EXPORT_JOB_CREATED  job-924
10:00:02.800  EXPORT_JOB_FAILED  DATA_SOURCE_UNAVAILABLE
~~~

This log proves that export permission was granted at evaluation time, but **does not prove the file was exported successfully**. Therefore, do not rely solely on HTTP status codes, the count of 200 responses, or "request completed" logs to infer how many times access was granted.

## 3. Which questions should a PERMIT log answer?

A PERMIT event is valuable when it supports concrete investigative questions:

- **Who?** Is the subject a user, a service identity, or a delegated account? Who is the initiator in cases of impersonation or delegation?
- **What were they permitted to do?** A normalized action such as invoice:read, report:export, role:grant, or policy:update.
- **On which resource?** Resource type, resource ID, owning tenant, and, if needed, the resource version.
- **In what context?** Active tenant, channel type (API/job), sensitivity level, and conditions used by the policy.
- **Why was it permitted?** Policy ID, version, rule, or a stable reason code—not necessarily the entire policy body.
- **What constraints apply?** Which fields are readable, which department scope applies, and which step-up/approval obligations were satisfied?
- **What happened afterward?** Request ID, operation ID, job ID, or trace ID linking to execution events.
- **When?** The time the decision occurred and the time the system recorded it, accurate enough for correlation.

### Multi-tenant scenario

Alice belongs to tenant A, while Bob belongs to tenant B. Both have the same Analyst role, but different data scopes. If you only log:

~~~text
user=alice action=report:run decision=PERMIT
~~~

it is very hard to tell which report Alice was permitted to view and whether data boundaries were properly maintained. A better record must include tenant, resource, policy version, and a trace of the granted data scope, while **not logging the full report output data**.

## 4. PDP, PEP, and logging points

The **Policy Decision Point (PDP)** computes the decision; the **Policy Enforcement Point (PEP)** enforces it. In a monolith, both may run in the same process; in microservices, the PDP may be a separate service. Log design must reflect this distinction.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as PEP / API Service
    participant D as PDP / Policy Engine
    participant R as Resource Store
    participant L as Log / Audit Sink

    C->>P: Request action + resource ID
    P->>P: Authenticate, resolve trusted principal/tenant
    P->>R: Load resource within tenant/scope
    P->>D: Evaluate subject, action, resource, context
    D-->>P: PERMIT + scope + policyVersion + decisionId
    P->>P: Validate obligations and enforce scope
    P->>L: AUTHORIZATION_DECISION(PERMIT)
    P->>R: Execute with permitted data scope
    R-->>P: Result
    P->>L: ACTION_SUCCEEDED / ACTION_FAILED
    P-->>C: Response
~~~

### Where should you log?

| Location | Advantages | Caveats |
| --- | --- | --- |
| **PDP** | Knows which policy/rule produced PERMIT | Not guaranteed the PEP received or used the result |
| **PEP / authorization service** | Knows which request the decision was applied to | Must prove obligations/scope were actually enforced |
| **Business service** | Tied to the specific operation and outcome | Logging only after success misses PERMITs that led to business errors |
| **Database/RLS audit** | Can observe low-level data access | Hard to tie to end users when using a shared service account |
| **Background worker** | Tracks decisions at job execution time | Must store trustworthy actor/tenant and policy context |

For critical systems, **decision ID and correlation ID** link PDP logs with PEP logs and business actions. If both the PDP and PEP log PERMIT, attach **eventSource** or **decisionId** to avoid double-counting a single grant as two separate authorizations.

**There is no invariant that logging PERMIT at the PDP means data was returned.** Separate events reflecting PEP enforcement and operation completion are needed when investigation goals require them.

## 5. Designing a PERMIT event schema

A schema should be stable enough for automated querying and reconciliation, while recording only data genuinely needed for operations and auditing.

| Suggested field | Meaning | Source of truth |
| --- | --- | --- |
| **eventType / eventVersion** | Event type and schema version | Backend logging component |
| **eventId** | Unique identifier for the log record | Backend / audit service |
| **decisionId** | ID of the authorization evaluation | PDP or authorization service |
| **requestId / traceId** | Links steps within a request | Trusted tracing middleware |
| **occurredAt** | Timestamp of the decision | Processing component's clock |
| **actorId / principalType** | Subject being evaluated | Authenticated principal |
| **tenantId** | Active tenant, with verified usage rights | Trusted server-side context |
| **action** | Normalized action name | Server / policy vocabulary |
| **resourceType / resourceId** | Target object type and identifier | Resource loaded and matched against tenant |
| **decision** | PERMIT | Validated policy result |
| **reasonCode** | Reason code or rule category | Policy engine, not arbitrary error strings |
| **policyId / policyVersion** | Policy that produced the decision | Policy repository |
| **scopeRef / scopeFingerprint** | Reference or fingerprint of the permitted scope | Effective scope computed by PDP/PEP |
| **obligationsSatisfied** | Obligations such as step-up/approval met | Enforcement layer |
| **channel / serviceName** | API, job, message, originating service | Backend runtime |
| **outcomeRef** | Link to execution outcome if any | Operation/job layer |

This is a reference field set; a system may minimize it for routine access and expand it for sensitive actions. Every logged field should have a defined **data classification, authorized readers, and retention period**.

### Safe JSON event example

~~~json
{
  "eventType": "AUTHORIZATION_DECISION",
  "eventVersion": 1,
  "eventId": "evt-demo-540",
  "decisionId": "dec-demo-122",
  "requestId": "req-demo-8a0",
  "occurredAt": "2026-11-28T09:30:00Z",
  "serviceName": "report-api",
  "principalType": "user",
  "actorId": "user-84",
  "tenantId": "tenant-a",
  "action": "report:run",
  "resourceType": "report",
  "resourceId": "report-r17",
  "decision": "PERMIT",
  "reasonCode": "REPORT_ACL_AND_DATA_SCOPE_GRANTED",
  "policyId": "report-access-policy",
  "policyVersion": "v12",
  "scopeFingerprint": "scope-digest-demo",
  "obligationsSatisfied": [],
  "channel": "api"
}
~~~

In real systems, **scopeFingerprint** may be an HMAC or a reference ID to a protected scope record. Do not log an unkeyed hash of predictable values and assume it is anonymized. This example uses synthetic IDs and contains no passwords, tokens, raw queries, or personal data from the report.

### Data you must carefully avoid logging

Do not log the following values verbatim into authorization decision logs without a valid audit justification and dedicated protections:

- Access tokens, refresh tokens, session cookies, authorization headers, API keys, passwords, OTPs, WebAuthn secrets.
- Raw request/response bodies containing personal data, medical records, account numbers, or report contents.
- Full SQL queries with sensitive parameters or complete result sets.
- Full policy evaluation traces containing secrets/sensitive attributes; unnecessary lists of internal groups or permissions.
- User-controlled data that could inject newline characters, spoof log formats, or carry attack payloads.

If risk context attributes must be stored, prefer normalized codes such as **assurance=phishing-resistant**, **riskTier=high**, or **dataClass=restricted** instead of storing full device fingerprints or secondary identifiers.

## 6. Logging PERMIT with real-world data restrictions

A permit decision may carry **obligations** or restrictions:

~~~text
subject: user-84 / tenant-a / role=analyst
action: report:run
resource: report-r17 / tenant-a
decision: PERMIT
effectiveDataScope: department D1, D2 (checked by policy)
visibleFields: date, department, totalRevenue
excludedFields: customerEmail, personalPhone
~~~

In this case, logging a generic **PERMIT** without knowing what data restrictions were applied makes it hard to explain why the system returned a particular result. However, **logging the full list of every permitted data row** can turn logs into a replica of sensitive data.

A common design pattern is:

1. **Decision event** records the policy ID and minimal scope or scope fingerprint.
2. **Enforcement event** records that the query builder/serializer applied the scope, the result row count if appropriate, and the corresponding scope identifier.
3. **Access/result event** records the operation type, outcome, and operation ID, avoiding logging the full data.

If a user is granted **report:view**, that does not imply **report:export**; each action requires its own decision. If a report is shared with Alice but the underlying data belongs to tenant B, the tenant condition must deny access rather than logging PERMIT based solely on the report ACL.

### Why does logging scope affect security?

Suppose two users with the same Analyst role run the same report but are permitted to view different departments. If the event only logs **role=Analyst** and PERMIT, an investigator could mistakenly infer that both were granted access to all departments. Logging the **enforced effective scope** distinguishes functional permissions from row/column-level data permissions.

## 7. TypeScript example: checking permissions and emitting a PERMIT event

The following example illustrates a simplified backend flow. The interfaces and repositories are illustrative components; production implementations require additional data protection, concurrency safeguards, and policy contract compliance.

~~~typescript
type Principal = {
  userId: string;
  tenantId: string;
  principalType: "user" | "service";
};

type Report = {
  id: string;
  tenantId: string;
  version: number;
};

type Permit = {
  kind: "PERMIT";
  decisionId: string;
  policyId: string;
  policyVersion: string;
  reasonCode: string;
  effectiveScope: {
    departmentIds: string[];
    visibleFields: string[];
  };
};

type Decision =
  | Permit
  | { kind: "DENY"; decisionId: string; reasonCode: string }
  | { kind: "INDETERMINATE"; reasonCode: string };

async function runReport(
  actor: Principal,
  reportId: string,
  requestId: string
) {
  // The resource must be loaded within the authenticated tenant.
  const report: Report | null = await reportRepo.findWithinTenant(
    reportId,
    actor.tenantId
  );
  if (!report) throw new Error("NOT_FOUND");

  const decision: Decision = await policy.evaluate({
    subject: actor,
    action: "report:run",
    resource: report,
    context: { tenantId: actor.tenantId }
  });

  if (decision.kind !== "PERMIT") {
    await authorizationEvents.recordDeniedOrUnavailable({
      requestId,
      actor,
      action: "report:run",
      report,
      decision
    });
    throw new Error(
      decision.kind === "DENY" ? "FORBIDDEN" : "AUTHORIZATION_UNAVAILABLE"
    );
  }

  // Validate and apply scope on the same data query path.
  const scope = validateAndNormalizeScope(
    actor, report, decision.effectiveScope
  );

  await authorizationEvents.recordPermit({
    eventType: "AUTHORIZATION_DECISION",
    decision: "PERMIT",
    eventVersion: 1,
    requestId,
    decisionId: decision.decisionId,
    actorId: actor.userId,
    principalType: actor.principalType,
    tenantId: actor.tenantId,
    action: "report:run",
    resourceType: "report",
    resourceId: report.id,
    resourceVersion: report.version,
    policyId: decision.policyId,
    policyVersion: decision.policyVersion,
    reasonCode: decision.reasonCode,
    scopeFingerprint: scopeFingerprint(scope)
  });

  try {
    const result = await reportQuery.executeAuthorized({
      reportId: report.id,
      tenantId: actor.tenantId,
      departmentIds: scope.departmentIds,
      visibleFields: scope.visibleFields
    });

    await operationEvents.recordOutcome({
      requestId,
      decisionId: decision.decisionId,
      outcome: "SUCCEEDED",
      rowsReturned: result.rows.length
    });
    return result;
  } catch (error) {
    await operationEvents.recordOutcome({
      requestId,
      decisionId: decision.decisionId,
      outcome: "FAILED",
      reasonCode: classifyOperationalError(error)
    });
    throw error;
  }
}
~~~

**Notes when applying this example:**

- **recordPermit** only logs the event; it must never grant additional permissions or return a Permit itself. The PERMIT decision must come from the evaluated policy.
- Scope computation and enforcement must happen on the backend. If scope cannot be verified or applied, **do not query** with broader permissions.
- **authorizationEvents** should use a fixed schema and normalize/strip control characters in client-influenced strings to prevent log injection.
- The **PERMIT** event reflects the decision point and effective constraints. The **SUCCEEDED/FAILED** event reflects execution outcome, linked via requestId/decisionId.
- If policy requires durable audit recording before high-risk operations, design a transactionally durable write path; an **await** call to a logging library does not by itself prove durable storage.
- If permissions or resources can change before a write, re-check per policy using appropriate locking/versioning or transactions (TOCTOU).

## 8. Permit logs vs. audit logs: shared data, different goals

**Operational logs** serve diagnostics and application observability. **Authorization audit logs** provide accountability evidence for decisions and actions, usually requiring stricter completeness, integrity, read access control, and retention.

| Criterion | Operational logging | Authorization audit |
| --- | --- | --- |
| Purpose | Debugging, performance, monitoring | Tracing who was permitted to do what, on which resource |
| Data | Can be aggregated, detail reduced by severity | Stable schema, sufficient for decision reconciliation |
| Volume | Can be very large on read endpoints | Completeness chosen by risk/regulation |
| Sampling | May be appropriate for low-risk events | Do not sample mandatory audit events |
| Durability | Can be asynchronous, accepting bounded loss per ops goals | May require durable, tamper-resistant storage and retrievability |
| Read access | Authorized operations teams | Audit, security teams, or authorized personnel |
| Retention | Based on diagnostic needs and cost | Based on regulations and organizational policy |

A system may emit the same normalized PERMIT event to both pipelines, but must clearly define **which source constitutes authoritative audit evidence**. Do not assume every console log line is reliable enough as audit evidence.

### Risk-based coverage

Prioritize full logging of permit decisions involving:

- Role grant/revocation, policy updates, delegation, or impersonation.
- Access to highly sensitive data, bulk data exports, or beneficiary changes.
- API key, secret, credential, and security configuration management.
- Break-glass actions, temporary privilege elevation, and approval of high-risk tasks.

For very high-frequency read access, detailed logging can use sampling or aggregation if policy permits. Any sampling must be **explicitly documented and consistent**; never use it to skip mandatory audit events or obscure high-risk access paths.

## 9. Correlation, retries, and counting decisions accurately

A single request may undergo multiple authorization checks: gateway, service A, service B, and the database. Retries can also produce additional evaluations. Therefore:

| ID | What does it distinguish? |
| --- | --- |
| **eventId** | A specific log record, used for deduplication in the log pipeline |
| **decisionId** | A single policy evaluation; multiple components may reference the same ID |
| **requestId / traceId** | The entire request processing path; may contain multiple decisions |
| **operationId** | One business intent or job; may span multiple requests/retries |
| **challengeId / approvalId** | Step-up or approval evidence when required by the action |

Example:

~~~text
operationId = op-24
  requestId=req-1, decisionId=dec-a, PERMIT
  requestId=req-1, decisionId=dec-b, PERMIT at downstream service
  requestId=req-2, decisionId=dec-c, PERMIT after retry
  operationId=op-24, outcome=SUCCEEDED once
~~~

There are **three decision events** but only **one succeeded operation**. If a report on "number of permitted transactions" simply counts every PERMIT line, the result can be inflated. You must choose the right unit of measurement: decisions, distinct requests, or distinct operations.

**Do not accept client-supplied requestId or decisionId and trust them unconditionally.** Client-supplied trace fields can assist correlation, but must undergo format validation, size limits, and clear separation between backend-generated IDs and partner-provided IDs. Never use an ID as proof of authorization.

## 10. Protecting log integrity, availability, and privacy

A good permit log can become a sensitive information asset: who administers which resources, which tenant owns which reports, when privileged actions occur, and even hints about user attributes. Protecting logs is therefore part of the design.

### Access control and tenant isolation

- Only allow authorized operations/audit groups to view relevant logs; never allow a tenant A user to query tenant B's PERMIT logs.
- If exposing an "Activity history" UI to customers, enforce authorization on that UI by tenant, object, and information detail level.
- Log search, log export, and audit download APIs must also enforce server-side authorization.
- Apply least privilege to log writers and readers; grant append-only write access where appropriate and restrict modification/deletion.

### Data minimization and retention

Do not treat logs as a replica of requests/responses. Retain only identifiers or reason codes needed for investigation; consider pseudonymization, tokenization, HMAC, or a protected reference store to preserve traceability while reducing exposure. Set retention and deletion policies considering legal requirements, investigation windows, and sensitivity; no single number of days fits every system.

### Integrity

Systems requiring strong audit evidence can use append-only storage, strict access control, versioning, immutable retention, event-chain signing/hashing, backups, and tamper monitoring. Every design must account for clock synchronization, late-arriving events, event loss, and recovery paths.

### Log injection and untrusted data

Inputs such as userAgent, URLs, resource names, or user-supplied descriptions can contain control characters or payloads designed to forge log entries. Use **structured logging**, escape/normalize data at the appropriate sink, enforce size limits, and avoid concatenating raw strings into free-form log lines.

## 11. Handling logging or audit sink failures

When logging fails, two separate questions arise:

1. **Is the action permitted by policy?** This is the authorization decision.
2. **May it execute if audit recording cannot be guaranteed?** This is the audit/control requirement for that specific action.

For a low-risk public read endpoint, an operational logger error may be recorded via counters and alerts while the request proceeds if policy permits. For administrative role grants or fund transfers where the organization requires durable audit storage, failure to record the audit event may be a **condition that blocks commit**.

### Tiered handling examples

| Action | Audit expectation | Behavior when sink fails |
| --- | --- | --- |
| Low-sensitivity, high-frequency reads | Aggregated operational events may suffice | Depends on policy; alert and bound log loss |
| Viewing or exporting sensitive data | Full traceability required by policy | Block or use an approved durable fallback store |
| Granting privileged roles, editing policies | Usually mandatory audit | Do not commit if audit event cannot be guaranteed per policy |
| Background jobs processing high-risk commands | Need decision linked to execution | Persist event with intent/outbox and reconcile |

Writing **await logger.info(...)** and assuming durability is insufficient. Logging libraries may buffer in memory; networks may fail after return. Operations requiring strict auditability should write the event into a **transactional outbox** alongside the business change, or design a durable audit write with consistency guarantees appropriate to the system.

~~~mermaid
flowchart TD
    A[Role change request] --> B[Check permissions and step-up obligations]
    B --> C{Valid PERMIT?}
    C -- No --> D[DENY, log appropriate event]
    C -- Yes --> E[Database transaction]
    E --> F[Change role and write audit outbox]
    F --> G{Commit succeeded?}
    G -- No --> H[Rollback, role unchanged]
    G -- Yes --> I[Return result]
    I --> J[Publisher sends audit from outbox]
    J --> K[Audit store persists durably]
~~~

An outbox guarantees a durable audit intent record alongside the business transaction, **not immediate receipt by the audit store**. Monitor outbox backlog, use idempotent retries, and configure alert thresholds; if policy mandates acknowledgement from the remote audit store before permitting, the architecture must satisfy that condition explicitly.

## 12. Special cases: caching, microservices, jobs, and delegation

### Caching PERMIT decisions

When using authorization caching, events should indicate whether the decision was **reused from cache** or freshly evaluated by the policy engine. Log the policy version, decision creation timestamp, and validity window if needed to investigate cases where permissions changed while an old Permit lingered.

The cache key must depend on all attributes affecting authorization: subject, tenant, action, resource, scope, and policy version. Never treat an old PERMIT as perpetual proof after permissions are revoked.

### Microservices

Service A may authorize the request to a report, while Service B owns the actual data. Service B must verify the calling service and trusted end-user context; depending on architecture, B performs its own evaluation or verifies a decision token with full audience, scope, TTL, and bindings.

Logs at B must distinguish the **service identity** from the **effective end-user principal**, avoiding attributing all actions to a shared service account without traceability to the requester. However, never trust a spoofable actor ID from client headers.

### Background jobs

An export job may be created while a user still holds permissions and execute minutes later. A PERMIT log at job creation time may not suffice. If policy requires re-evaluation at execution time, emit an event for **job execution authorization** followed by the export completion or denial event.

Log jobId, initiatingActor, runAs identity, tenant, policy/version, resource, and effective scope per policy. Do not allow workers to use broad database privileges that bypass the requester's scope.

### Delegation and impersonation

When an administrator acts on behalf of another user, distinguish the **actor** (who actually sent the request) from the **effective subject** (whose permissions are being exercised). Logging only the effective subject can cause investigators to falsely attribute the action to the represented user.

Example log fields:

~~~json
{
  "actorId": "support-agent-3",
  "effectiveSubjectId": "user-84",
  "delegationId": "delegation-8",
  "tenantId": "tenant-a",
  "action": "report:view",
  "decision": "PERMIT",
  "policyId": "delegated-report-read"
}
~~~

Do not treat the presence of a delegation ID as sufficient authorization: the server must still validate delegation scope, expiration, target resource, and sensitive restrictions.

## 13. Anomaly detection from PERMIT logs

Not only DENY decisions are useful for monitoring. PERMIT logs can reveal **authorized yet noteworthy permission usage**, such as:

- An account newly granted a privileged role immediately exporting bulk data.
- The same principal continuously receiving PERMIT across many sensitive resources in a short window.
- Sudden spikes in PERMIT counts for actions like secret:read, user:impersonate, or role:grant.
- Interactive-looking actions from a normally non-interactive service account, or PERMITs outside normal operational cadence.
- Decisions permitted by a new policy version showing a markedly different distribution from the prior version.

These findings are **investigative signals**, not standalone proof of abuse. Correlate with business context, approvals, and execution outcomes. Do not automatically revoke all permissions based on a single statistical spike without appropriate false-positive handling.

### Suggested operational metrics

| Metric | Meaning and limitations |
| --- | --- |
| PERMITs by action/resource class | Track permission usage; avoid double-counting across multiple PDPs/PEPs |
| PERMIT/DENY/INDETERMINATE ratio | Detect policy shifts or PDP outages |
| PERMITs without an outcome after a timeout threshold | Detect broken correlation or incomplete operations |
| Sensitive actions missing audit events | Verify pipeline coverage |
| Latency from decision to audit sink | Track backlog and evidence retrieval lag |
| Duplicate audit events by eventId | Monitor pipeline retries/deduplication |

When a dashboard shows an increase in PERMIT rates, check changes in sampling, request volume, application structure, and policy before concluding permissions were broadened.

## 14. Testing PERMIT decision logs

Testing must verify that **the right decision is logged, with accurate context, zero data leaks, and no divergence from enforcement**. Prefer integration tests at the API/service level with a test log sink using the same schema, rather than merely mocking a logger call.

| Scenario | Expected outcome |
| --- | --- |
| Alice has report:run on R17 in tenant A | PERMIT logged with actor, action, resource, tenant, policyVersion |
| Bob lacks permission on R17 | No PERMIT logged for Bob's request; appropriate DENY logged |
| Alice has view permission but not export | View PERMIT is not reused as an export PERMIT |
| Alice reads report restricted to department D1 | Log references effective scope D1; query reads nothing outside D1 |
| Tenant B principal attempts tenant A resource | No erroneous PERMIT logged; no tenant A details leaked |
| PDP times out or returns malformed data | No PERMIT; request fails closed |
| PERMIT granted but database query fails | Separate PERMIT decision and FAILED action events |
| Job created while permitted, permission revoked before run | New decision at job execution denies if required by policy |
| Two services log the same decisionId | Sources can be reconciled without counting two independent grants |
| Retries with the same operationId | Multiple decision events may exist, but only one business effect |
| Input contains newlines or log-spoofing content | Structured log preserves a single event; no injected fake events |
| Access token/raw response with personal data | Never appears in the decision event |
| Log/audit sink fails during privileged role grant | Does not commit if policy requires durable audit |
| Tenant A user calls API to view tenant B audits | Denied without leaking audit data |

### Integration test example (illustrative)

~~~typescript
it("records a scoped PERMIT without leaking report data", async () => {
  const report = await fixture.report({
    tenantId: "tenant-a",
    id: "report-r17",
    departmentIds: ["D1", "D2"]
  });
  await fixture.allowReportRun({
    actorId: "alice",
    reportId: report.id,
    departmentIds: ["D1"]
  });

  const response = await api.runReportAs("alice", report.id);
  expect(response.status).toBe(200);
  expect(response.body.rows.every(
    (row: { departmentId: string }) => row.departmentId === "D1"
  )).toBe(true);

  const events = await auditSink.findByRequestId(
    response.headers["x-request-id"]
  );
  const permit = events.find(
    (event: any) =>
      event.eventType === "AUTHORIZATION_DECISION" &&
      event.action === "report:run" &&
      event.decision === "PERMIT"
  );

  expect(permit).toMatchObject({
    actorId: "alice",
    tenantId: "tenant-a",
    resourceId: report.id
  });
  expect(permit.policyVersion).toBeDefined();
  expect(permit.scopeFingerprint).toBeDefined();
  expect(JSON.stringify(permit)).not.toContain("customerEmail");
  expect(JSON.stringify(permit)).not.toContain("Authorization: Bearer");
});
~~~

This example verifies several key invariants. Real systems should also test data classification, specific sensitive fields, multiple tenants, behavior on audit write failures, and deduplication. Do not expect log row counts to equal request counts when an architecture legitimately produces multiple policy decisions per request.

## 15. Practice scenario: report export and admin role grant

A SaaS system has tenants A and B. Within tenant A:

- **Alice** is an Analyst, allowed to run report R17 for department D1; no export permission.
- **Bob** is a Finance Manager, allowed to run and export R17 scoped to D1 and D2.
- **Carol** is a Tenant Admin, eligible for role:grant after completing step-up authentication and obtaining policy-required approval.
- **Dave** is an employee in tenant B who knows the URL for report R17 but has no permissions in tenant A.

**Requirement:** design decision logging to distinguish view, run, export, privilege grants, and successful execution.

Answer the following questions:

1. Alice runs R17, receives D1 data, and the API returns HTTP 200. What is the minimum needed in the PERMIT log?
2. Alice calls the R17 export API directly even though the frontend hides the button. Should an export PERMIT be logged?
3. Bob receives PERMIT for report:export, but the export job fails due to a data warehouse outage. How should logs reflect this?
4. Dave swaps the ID in the URL and calls R17. Why must a PERMIT not be logged?
5. Carol has completed MFA but lacks the mandatory approval to grant a role. Should PERMIT be logged for role:grant?
6. Carol gets PERMIT and the role grant is ready, but the mandatory audit sink is unavailable before commit. How must the system behave under a durable audit policy?
7. A job retries three times after receiving PERMIT. Why should this not be counted as three successful business operations?

**Suggested answers:**

1. Log actorId, tenantId, action=report:run, resourceId=R17, decision=PERMIT, policy ID/version, request/decision IDs, and a reference to the enforced D1 scope; do not log report contents.
2. **No.** The export request must go through its own policy check and be denied for lacking permission; log an appropriate DENY.
3. Log **AUTHORIZATION_DECISION=PERMIT** and **EXPORT_JOB_FAILED** sharing the same operation ID; do not turn a business/operational failure into a fake DENY.
4. Tenant and object permissions are invalid; the system must DENY or return 404 per concealment policy. Knowing a URL does not grant permission.
5. **Not yet.** MFA satisfies only one obligation; without the required approval, authorization to execute the action is incomplete.
6. Do not commit when policy requires durable audit and it cannot be guaranteed. If using a transactional outbox, the audit intent and role change must be written in the same transaction.
7. Retries can generate multiple requests and decision IDs, while the operation ID and idempotency remain the same; outcome events are needed to count actual business effects.

## 16. Implementation checklist

- [ ] Distinguish AUTHENTICATION_SUCCESS, AUTHORIZATION_PERMIT, ACTION_STARTED, and ACTION_SUCCEEDED.
- [ ] Define a standard event schema with actor, tenant, action, resource, decision, policy version, and correlation IDs.
- [ ] Log server-verified information; never trust client-asserted tenant, role, or decision values.
- [ ] Record effective scope/obligations when they affect authorization outcomes, without logging raw data.
- [ ] Cover sensitive actions: role grants, policy edits, exports, deletions, delegation, secret access, and break-glass.
- [ ] Link PDP, PEP, API, worker, and action outcomes with appropriate IDs to prevent double-counting.
- [ ] Never log credentials, tokens, OTPs, sensitive request/response bodies, or unnecessary full policy traces.
- [ ] Use structured logging, mitigate log injection, standardize reason codes, and classify log data.
- [ ] Enforce tenant-scoped log read access, retention/deletion policies, and integrity protections.
- [ ] Define which audits are mandatory and how the system behaves when the audit sink fails.
- [ ] Reflect accurate versions, effective permissions, and decision timestamps across policy caches and background jobs.
- [ ] Test accurate PERMITs, ensure DENYs never become PERMITs, verify PDP outages fail closed, and confirm logs leak no data.

**Key takeaway:** A **PERMIT** record is a trace of an **allow decision in a specific context**, not proof that an operation succeeded and not a reusable permission. Record sufficient subject, action, resource, tenant, policy, and enforced scope details; protect logs as sensitive data, link them to business outcomes, and enforce mandatory audit requirements.

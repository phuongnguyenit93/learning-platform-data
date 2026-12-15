# Log reason: Recording the reason for an authorization decision

## 1. What is log reason and why is it needed?

In the **Logging** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, **log reason** is the practice of recording a **structured reason** explaining why the system made a specific authorization decision. A log entry might state that Alice was permitted to read report R17, yet for investigations and testing, operators also need to know **which rule permitted it**, **which condition failed**, or **why permissions could not be evaluated**.

This module models authorization through **subject, action, resource, and context**. Reasons in logs must accurately reflect those components: RBAC permissions, ABAC attributes, object-level permissions, tenant boundaries, step-up obligations, and server-side enforcement.

**Example:** Alice belongs to tenant A, holds the Analyst role, and has been shared report R17. The server allows Alice to run the report because both the ACL and data scope are valid. An audit event might contain:

~~~text
decision = PERMIT
action = report:run
resource = R17
reasonCode = REPORT_ACL_AND_DATA_SCOPE_GRANTED
policyVersion = v12
~~~

Conversely, Bob attempts to download the same report without export permission:

~~~text
decision = DENY
action = report:export
resource = R17
reasonCode = MISSING_REQUIRED_PERMISSION
policyVersion = v12
~~~

**Reason codes are not user-facing messages.** Users may simply see "You do not have permission to perform this action", while internal logs store the exact reason code so operations teams can reconcile against policy. Separating these avoids disclosing role structures, ACLs, or the existence of cross-tenant resources.

After this lesson, learners will be able to:

1. Distinguish **decision**, **reason**, **error**, and **action outcome**.
2. Design a stable reason code taxonomy for PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE, and additional verification requirements.
3. Determine where reasons are generated, verified, and logged from the PDP to the PEP.
4. Translate internal reasons into safe HTTP responses without leaking unauthorized information.
5. Record sufficient context for auditing, detecting policy misconfigurations, and tracing errors without storing secrets.
6. Test accuracy, completeness, stability, and tenant boundaries of reason logs.

## 2. Distinguishing decision, reason, error, and outcome

These concepts should be stored in separate fields:

| Concept | Question | Example |
| --- | --- | --- |
| **Decision** | Is performing the action permitted? | PERMIT, DENY, INDETERMINATE |
| **Reason** | Why did policy produce that decision? | MISSING_REQUIRED_PERMISSION, TENANT_MISMATCH |
| **Error** | Did a technical error occur during evaluation or execution? | POLICY_STORE_TIMEOUT, INVALID_POLICY_RESPONSE |
| **Outcome** | Did the business action complete after the decision? | SUCCEEDED, FAILED, CANCELLED |

Suppose policy returns PERMIT for a data export request. The job later fails due to a database timeout. Both facts are true and must be logged separately:

~~~text
AUTHORIZATION_DECISION  PERMIT  EXPORT_PERMISSION_GRANTED
EXPORT_JOB_OUTCOME      FAILED  DATA_SOURCE_TIMEOUT
~~~

Never turn a database error into a **DENY** when policy permitted the request; nor treat PERMIT as proof the job finished. Across retries, one intent may be evaluated multiple times yet produce only one business outcome.

**Reason codes must reflect the grounds actually checked by the system.** If the backend never evaluated ownership, never log OWNERSHIP_CONFIRMED merely because the user holds an Editor role. Inaccurate reason logs distort audits and create a false sense of protection while enforcement has a gap.

## 3. Authorization reason taxonomy

A system should define a **controlled set of reason codes** rather than inventing arbitrary strings in each controller. Names below are **illustrative patterns**, not mandatory standards of any specific protocol or framework.

| Decision or status | Illustrative reason code | Meaning |
| --- | --- | --- |
| PERMIT | ROLE_PERMISSION_GRANTED | Active role grants action permission |
| PERMIT | RESOURCE_ACL_GRANTED | Object ACL allows the operation |
| PERMIT | OWNER_AND_SCOPE_GRANTED | Ownership and data scope satisfy policy |
| PERMIT | APPROVED_ELEVATION_ACTIVE | Valid temporary grant within scope and expiry |
| DENY | MISSING_REQUIRED_PERMISSION | Lacks required functional permission |
| DENY | RESOURCE_ACL_NOT_GRANTED | Object ACL does not grant access |
| DENY | TENANT_SCOPE_VIOLATION | Resource lies outside permitted tenant |
| DENY | DATA_SCOPE_VIOLATION | Requested rows/columns exceed permitted scope |
| DENY | SEPARATION_OF_DUTIES_VIOLATION | Requester cannot self-approve |
| DENY | RESOURCE_STATE_RESTRICTED | Object's current state forbids the action |
| NOT_APPLICABLE | NO_APPLICABLE_POLICY | No rule applies to the request |
| INDETERMINATE | POLICY_DECISION_UNAVAILABLE | Could not obtain a trustworthy policy decision |
| INDETERMINATE | REQUIRED_ATTRIBUTE_UNAVAILABLE | Required attribute missing and unverifiable |
| STEP_UP_REQUIRED | AUTHENTICATION_ASSURANCE_INSUFFICIENT | Authentication assurance level too low |
| APPROVAL_REQUIRED | INDEPENDENT_APPROVAL_MISSING | Required independent approval incomplete |

**Authentication failures** should also have their own taxonomy, such as NO_VALID_SESSION or TOKEN_EXPIRED. Those explain **why the subject could not be authenticated**, not why policy decided Deny for a verified subject. Mixing the two makes it hard for log readers to tell which check occurred.

### Primary reasons and contributing reasons

A request can violate multiple conditions simultaneously. For instance, Bob may both lack `report:export` and request a report from another tenant. Policy must deny in either case, yet logs need a consistent **primaryReasonCode** for metrics analysis.

One prioritization order could be:

1. No trusted principal → reject at authentication; policy not evaluated yet.
2. Tenant and resource cannot be verified in scope → deny or return "not visible".
3. Access to object exists, but action permission missing → MISSING_REQUIRED_PERMISSION.
4. Functional permission exists, but data scope/condition/approval missing → specialized reason code.
5. Infrastructure failure during evaluation → INDETERMINATE with technical cause code.

This is merely a **reason-selection policy**, not a mandatory universal order. What matters is that the final decision and corresponding reason code are accurate. Standardized **contributingReasonCodes** may also be stored, provided the system never collects unauthorized cross-tenant information solely to enrich explanations.

## 4. Who generates reasons and who is trusted?

The **Policy Decision Point (PDP)** evaluates rules; the **Policy Enforcement Point (PEP)** enforces decisions at the API, service, data-access, or worker layer. Reasons must originate from that **trusted context**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as API / PEP
    participant D as PDP / Policy Engine
    participant L as Log / Audit Pipeline
    participant S as Resource Service

    C->>P: Request action on resource
    P->>P: Authenticate and load tenant from principal
    P->>S: Load resource within tenant/scope
    P->>D: Evaluate subject/action/resource/context
    D-->>P: decision + primaryReasonCode + policyVersion
    P->>P: Validate decision, enforce scope/obligations
    P->>L: Record normalized decision + reason
    alt PERMIT with all conditions met
        P->>S: Execute within valid scope
        S-->>P: Outcome
    else DENY or INDETERMINATE
        P-->>C: Appropriate public error
    end
~~~

The server must never trust client-asserted fields such as:

~~~json
{
  "actorId": "admin",
  "tenantId": "tenant-a",
  "decision": "PERMIT",
  "reasonCode": "ADMIN_OVERRIDE"
}
~~~

Such a payload is merely **user-controlled input**, not a system decision. When receiving reason fields from another service, verify **service identity**, scope, and message validity; never accept arbitrary browser headers as audit sources.

**Trusted sources** for typical fields are:

- actorId, tenantId, sessionId: from verified authentication middleware and tenant context.
- action: from server-defined handlers or policy vocabulary.
- resourceId, resourceOwner, resourceTenant: from the real object queried within a trusted scope.
- decision, primaryReasonCode, policyId/version: from the PDP or authorization layer after type/schema validation.
- enforcementScope: from the PEP after computing and applying scope.
- requestId/traceId: from controlled middleware/tracing mechanisms.

## 5. Designing the reason log schema

A structured record should suffice to **reconstruct the decision path** without storing full sensitive data.

| Field | Purpose | Notes |
| --- | --- | --- |
| eventType, eventVersion | Classify and version the log schema | E.g., AUTHORIZATION_DECISION, version 1 |
| eventId | Unique record identifier | Used for deduplication in the log pipeline |
| decisionId | ID of a single authorization evaluation | Multiple PDP/PEP events can reference the same ID |
| occurredAt | Timestamp of decision | From trusted server clock |
| requestId, traceId, operationId | Correlate requests, jobs, or business operations | IDs are not proof of permission |
| actorId, principalType | Subject evaluated | May need to distinguish user and service |
| tenantId | Protected tenant | Never taken raw from unverified body/query |
| action | Normalized action | E.g., invoice:read, role:grant |
| resourceType, resourceId | Specific target object | May need hashing/masking per data classification |
| decision | Evaluation result | PERMIT/DENY/... enum |
| primaryReasonCode | Primary reason from taxonomy | Versioned enum |
| contributingReasonCodes | Secondary reasons, if needed | Limit count/sensitivity |
| policyId, policyVersion | Applied policy | Trace policy changes |
| evaluator, enforcementPoint | Decision and enforcement locations | Investigate PDP/PEP divergence |
| scopeRef or scopeFingerprint | Reference to effective data scope | Avoid logging lists of sensitive records |
| obligations | Conditions like MFA/approval required | Log status, never proof/OTP |
| evaluationStatus | Whether evaluation completed or errored | Separate from business outcome |

### Example PERMIT with reason

~~~json
{
  "eventType": "AUTHORIZATION_DECISION",
  "eventVersion": 1,
  "eventId": "evt-1001",
  "decisionId": "dec-2001",
  "requestId": "req-3001",
  "occurredAt": "2026-11-28T10:01:00Z",
  "actorId": "user-84",
  "principalType": "user",
  "tenantId": "tenant-a",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceId": "inv-42",
  "decision": "PERMIT",
  "primaryReasonCode": "RESOURCE_ACL_GRANTED",
  "policyId": "invoice-access",
  "policyVersion": "v7",
  "evaluationStatus": "COMPLETE",
  "enforcementPoint": "invoice-api",
  "scopeFingerprint": "scope-ref-a10"
}
~~~

### Example DENY with internal reason

~~~json
{
  "eventType": "AUTHORIZATION_DECISION",
  "eventVersion": 1,
  "eventId": "evt-1002",
  "decisionId": "dec-2002",
  "requestId": "req-3002",
  "occurredAt": "2026-11-28T10:01:20Z",
  "actorId": "user-85",
  "principalType": "user",
  "tenantId": "tenant-b",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceId": "restricted-resource-ref",
  "decision": "DENY",
  "primaryReasonCode": "TENANT_SCOPE_VIOLATION",
  "policyId": "invoice-access",
  "policyVersion": "v7",
  "evaluationStatus": "COMPLETE",
  "enforcementPoint": "invoice-api"
}
~~~

In this example, **restricted-resource-ref** is a controlled reference replacing the real ID where audit scope forbids further disclosure. Do not query cross-tenant resource metadata merely to embellish logs. A request returning nothing in scope may be logged as **RESOURCE_NOT_VISIBLE** instead of asserting TENANT_SCOPE_VIOLATION, since the system may not know whether the object exists in another tenant.

## 6. Internal reasons vs. public notices

**Do not serialize internal `reasonCode` values into responses by default.** Many security reasons help administrators yet should never be exposed to callers.

| Internal reason | What to keep confidential | Example public response |
| --- | --- | --- |
| RESOURCE_ACL_NOT_GRANTED | Who owns/shares the object | 403 ACCESS_DENIED |
| TENANT_SCOPE_VIOLATION | Whether the object exists in another tenant | 404 NOT_FOUND if policy conceals existence |
| MISSING_REQUIRED_PERMISSION | Sensitive permission/role names | 403 ACCESS_DENIED |
| DATA_SCOPE_VIOLATION | Unauthorized departments or record sets | 403 ACCESS_DENIED |
| AUTHENTICATION_ASSURANCE_INSUFFICIENT | Detailed risk policies | 403 STEP_UP_REQUIRED, only after base permissions pass |
| POLICY_DECISION_UNAVAILABLE | Internal infra, PDP addresses, or stack traces | 503 SERVICE_UNAVAILABLE |

**401 Unauthorized** applies when valid authentication is absent; **403 Forbidden** when the subject is known but disallowed; **404 Not Found** may conceal resource existence; **503 Service Unavailable** signals temporary authorization evaluation outages. HTTP status codes do not replace enforcement. Whenever authorization cannot be reliably granted, stop the protected operation.

Sample response:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: req-3002

{
  "error": {
    "code": "ACCESS_DENIED",
    "message": "You do not have permission to perform this action.",
    "requestId": "req-3002"
  }
}
~~~

Internal logs retain granular `reasonCode` values for analysis; clients receive only stable public codes. When choosing **404 to conceal existence**, response bodies, messages, and observable timings/headers must match truly nonexistent resources. Even when returning 404, audits can still log the appropriate denial within permitted data boundaries.

## 7. Mistakes when generating reason codes from exceptions

A technical failure does not prove the user **lacks permission**. Distinguish:

**Grounded Deny:** PDP received complete inputs and determined the resource ACL forbids the action. Reason should be RESOURCE_ACL_NOT_GRANTED.

**Policy Not Applicable:** No rule applies to the resource. Under default deny, the PEP denies with NO_APPLICABLE_POLICY.

**Unable to Evaluate:** PDP timeout, missing required attribute, or malformed policy response. Result is INDETERMINATE with POLICY_DECISION_UNAVAILABLE or REQUIRED_ATTRIBUTE_UNAVAILABLE, **fail closed**.

Avoid this dangerous pattern:

~~~typescript
// WRONG: infrastructure failure turned into an allow reason.
try {
  return await policyEngine.evaluate(input);
} catch {
  return { decision: "PERMIT", reasonCode: "POLICY_FALLBACK" };
}
~~~

Also avoid catching all exceptions and tagging them `reasonCode=MISSING_REQUIRED_PERMISSION`: that misleads operations into seeing normal policy denials while the authorization service is actually down.

### Separating multiple reason layers

A query can be rejected by **resource state** before policy runs, by a **PDP Deny**, or because the **PEP cannot enforce scope**. Record **evaluationStage** to avoid misinterpretation:

~~~text
AUTHENTICATION
RESOURCE_RESOLUTION
POLICY_EVALUATION
OBLIGATION_CHECK
DATA_SCOPE_ENFORCEMENT
OPERATION_EXECUTION
~~~

If the data access layer rejects an operation because a row filter cannot be applied, the reason must reflect **DATA_SCOPE_ENFORCEMENT**, never claiming "PDP returned DENY" when the PDP never produced that result.

## 8. TypeScript example: safe reason codes and strict checks

This example uses strongly typed results. Interfaces and repositories are simulated, while the security sequence applies directly to real backends.

~~~typescript
type Principal = {
  id: string;
  tenantId: string;
  roles: string[];
};

type DocumentResource = {
  id: string;
  tenantId: string;
  ownerId: string;
  sharedWith: string[];
  classification: "internal" | "restricted";
};

type PermitReason =
  | "RESOURCE_ACL_GRANTED"
  | "OWNER_AND_SCOPE_GRANTED";

type DenyReason =
  | "MISSING_REQUIRED_PERMISSION"
  | "RESOURCE_ACL_NOT_GRANTED"
  | "DATA_SCOPE_VIOLATION";

type IndeterminateReason =
  | "POLICY_DECISION_UNAVAILABLE"
  | "REQUIRED_ATTRIBUTE_UNAVAILABLE";

type AuthzDecision =
  | { kind: "PERMIT"; reasonCode: PermitReason; policyVersion: string }
  | { kind: "DENY"; reasonCode: DenyReason; policyVersion: string }
  | { kind: "NOT_APPLICABLE"; reasonCode: "NO_APPLICABLE_POLICY" }
  | { kind: "INDETERMINATE"; reasonCode: IndeterminateReason };

async function evaluateDocumentRead(
  principal: Principal,
  document: DocumentResource
): Promise<AuthzDecision> {
  // Block cross-tenant access before evaluating object permissions.
  // Caller must enforce resource visibility and log reasons
  // without exposing IDs of cross-tenant objects.
  if (document.tenantId !== principal.tenantId) {
    return {
      kind: "DENY",
      reasonCode: "DATA_SCOPE_VIOLATION",
      policyVersion: "v5"
    };
  }

  try {
    return await policyService.evaluate({
      subject: principal,
      action: "document:read",
      resource: document,
      context: { tenantId: principal.tenantId }
    });
  } catch (error) {
    operationalLogger.error("POLICY_EVALUATION_FAILED", {
      safeErrorClass: classifyErrorWithoutSecrets(error)
    });
    return {
      kind: "INDETERMINATE",
      reasonCode: "POLICY_DECISION_UNAVAILABLE"
    };
  }
}

async function readDocument(
  principal: Principal,
  documentId: string,
  requestId: string
) {
  // Never query cross-tenant resources merely to learn if they exist.
  const document = await documentRepo.findWithinTenant(
    documentId,
    principal.tenantId
  );
  if (!document) {
    await audit.record({
      eventType: "AUTHORIZATION_PRECHECK",
      requestId,
      actorId: principal.id,
      tenantId: principal.tenantId,
      action: "document:read",
      decision: "DENY",
      primaryReasonCode: "RESOURCE_NOT_VISIBLE"
    });
    throw publicNotFound();
  }

  const decision = await evaluateDocumentRead(principal, document);

  // Record normalized reason with trusted context.
  await audit.record({
    eventType: "AUTHORIZATION_DECISION",
    requestId,
    actorId: principal.id,
    tenantId: principal.tenantId,
    action: "document:read",
    resourceType: "document",
    resourceId: document.id,
    decision: decision.kind,
    primaryReasonCode: decision.reasonCode,
    policyVersion:
      "policyVersion" in decision ? decision.policyVersion : null
  });

  switch (decision.kind) {
    case "PERMIT":
      return documentService.readWithinAuthorizedScope(
        principal, document
      );
    case "DENY":
    case "NOT_APPLICABLE":
      throw publicAccessDenied();
    case "INDETERMINATE":
      throw publicAuthorizationUnavailable();
    default:
      // No default allow branch.
      throw publicAuthorizationUnavailable();
  }
}
~~~

**Limitations of this example:** Production implementations must validate the PDP response schema and `reasonCode` validity before logging; never cast arbitrary responses into `AuthzDecision`. A PERMIT result may include row/column scopes and mandatory obligations; **readWithinAuthorizedScope** must enforce those limits rather than reading the entire document simply because PERMIT was returned. Choosing `DATA_SCOPE_VIOLATION` for tenant mismatch in the helper can be replaced with `TENANT_SCOPE_VIOLATION` when expanding the taxonomy enum; what matters is consistent definitions across services.

Large systems should isolate **ReasonCode enums**, **PublicErrorCode enums**, and **OperationalErrorCode enums** into clear structures. Centralize mapping logic in one tested module so endpoints do not invent different error codes for identical conditions.

## 9. Reasons for RBAC, ABAC, ACL, and data scope

For reason logs to support investigation, it must be clear **which type of check** drove the decision:

| Mechanism | Permit scenario | Deny scenario |
| --- | --- | --- |
| **RBAC** | Analyst role includes report:run | Missing report:export |
| **ABAC** | Meets classification, department, time/context | Missing attribute or dataClass exceeds clearance |
| **Object-level ACL** | Report R17 shared with Alice | Bob has same role, lacks ACL on R17 |
| **Tenant isolation** | Subject and resource share valid tenant | Tenant B user attempts tenant A resource |
| **Ownership** | Owner allowed to edit own object | User tries to edit someone else's object |
| **Separation of duties** | Independent approver authorized to approve | Creator attempts self-approval |

Example denial with candidate reasons:

~~~text
primaryReasonCode: RESOURCE_ACL_NOT_GRANTED
contributingReasonCodes:
  - MISSING_REQUIRED_PERMISSION
policyId: report-export-policy
policyVersion: v12
~~~

Log **contributingReasonCodes** only if the engine genuinely evaluated them and privacy rules allow it. Under short-circuit evaluation, if policy stops at the tenant check, never guess role/ACL status on an unauthorized resource.

### PERMIT with additional obligations

A decision may look like:

~~~text
basePermission = GRANTED
obligation = STEP_UP_REQUIRED
effectiveExecution = BLOCKED_UNTIL_STEP_UP
~~~

In this case, **never emit a final PERMIT event for an action not yet allowed to execute**. Emit an intermediate result with `reasonCode=AUTHENTICATION_ASSURANCE_INSUFFICIENT` and status `STEP_UP_REQUIRED`. Only once the subject fulfills the obligation, policy re-evaluates, and the PEP permits execution should the corresponding execution PERMIT be logged.

For temporary elevations or break-glass access, reasons may reference the approved temporary grant, grantor, scope, and expiration via protected IDs. Never store authentication secrets or full approval ticket texts in reason logs.

## 10. When to keep raw traces vs. logging codes only

A PDP sometimes emits a **policy evaluation trace**: rules traversed, user attributes, Boolean expressions, data versions, and object details. Traces help debugging yet can contain abundant sensitive data.

Separate three tiers:

1. **Standard reason event:** decision, primaryReasonCode, policy/version, actor, action, resource reference, requestId. Used routinely.
2. **Controlled diagnostic metadata:** rule ID, evaluation stage, evaluation duration, failed dependency code, scope fingerprint. Enabled only when needed and controlled.
3. **Detailed policy trace:** reserved for approved investigations with time limits, strict access control, and filtering; never automatically sent to general logs.

**Never use `exception.message` or `JSON.stringify` of entire principal/resource objects as a reason.** Messages can expose emails, tokens, SQL parameters, internal paths, customer records, or sensitive policy structures. Never expose unauthorized resource addresses in logs downloadable by customers.

In multi-tenant systems, even `actorId` and `resourceId` can be sensitive, requiring log access controls, retention policies, and data minimization.

## 11. Reason codes must remain consistent across caches, microservices, and jobs

### Cached decisions

When a cache holds a PERMIT or DENY, logs must reveal the **decision source**:

~~~json
{
  "decision": "PERMIT",
  "primaryReasonCode": "RESOURCE_ACL_GRANTED",
  "decisionSource": "CACHE",
  "policyVersion": "v12",
  "decisionCreatedAt": "2026-11-28T09:00:00Z",
  "requestId": "req-3003"
}
~~~

A cached decision is valid only if its key covers all permission-affecting attributes: subject, tenant, action, resource, data scope, and policy version where applicable. Reason logs do not validate stale results. Design TTLs/invalidation so permission revocations take effect per policy; for high-risk actions, require re-evaluation before commit.

### Microservices

Service A authenticates the caller; Service B owns the resource. When B evaluates policy, B's authoritative reason must be logged at B where real resource context lives. A must not rewrite a **403** from B into "user not logged in" if authentication succeeded.

Logs should contain **sourceService**, **decisionId**, **requestId/traceId**, **evaluationStage**, and distinguish:

- **callingServiceId:** workload/service identity making the call.
- **effectiveSubjectId:** end user or subject whose permissions are evaluated.
- **initiatingActorId:** who actually initiated in delegation/impersonation cases.

Attach these fields only from verified authorization context, never from arbitrary client headers.

### Background jobs

An export job may be created while Alice holds permissions, then execute after Alice loses them. The creation-time reason log does not prove execution-time authority. If policy requires re-checking, the worker must log a **new decision** at execution time, including `jobId`, `initiatingActorId`, `tenantId`, `policyVersion`, and its own reason.

Retries can produce multiple decision events. Retain **operationId** to distinguish authorization check counts from business effect counts; reason logs are not synonymous with action outcomes.

## 12. Protecting reason logs and preventing information leaks

Reason logs are high-value security data. Records can reveal who holds special privileges, which resources exist, which roles are granted, what was denied, and internal policy design.

Safeguards:

- **Data minimization:** store only necessary attributes; use enum codes, references, or protected fingerprints for sensitive data.
- **Structured logging:** fix schemas, types, and length limits; escape/normalize untrusted strings to defeat log injection.
- **Authorization on log APIs:** only authorized operators/auditors may view, search, or export logs; maintain tenant isolation.
- **Retention:** define storage durations by risk, investigative needs, and applicable regulations; avoid indefinite retention of identifying data.
- **Integrity:** restrict edits/deletions, separate write privileges, and use append-only or tamper-evident storage as needed.
- **Secrets redaction:** never log credentials, cookies, bearer tokens, OTPs, secrets, sensitive raw payloads, or full account numbers.
- **Safe correlation:** use `requestId` and `decisionId` for lookups, never as authorization proof.

### Enumeration issues

If an API returns:

~~~text
404: Report R18 does not exist.
403: Report R17 exists but belongs to another tenant.
~~~

callers can probe which resources exist. Under concealment policies, both branches must return a consistent public response such as **NOT_FOUND**. Internal logs record only what is truly known, e.g., RESOURCE_NOT_VISIBLE. If the server cannot query outside the tenant, **never assume** the resource belongs to another tenant.

## 13. Reason log reliability and handling logging failures

A system can **compute the right decision yet fail to write the log**. Pre-define handling by risk tier:

| Situation | Recommended behavior |
| --- | --- |
| Operational log write fails on low-sensitivity read endpoint | May proceed if policy allows, while alerting/emitting metrics |
| Audit mandatory for privileged role grant | Do not commit when policy-mandated audit cannot be guaranteed |
| PDP timeout; reasonCode unavailable | Fail closed; log INDETERMINATE/UNAVAILABLE from enforcement layer if possible |
| Audit sink temporarily down after commit with outbox | Keep event durable in outbox; retry and monitor backlog |
| Exception cannot be classified | Use stable code UNKNOWN_EVALUATION_FAILURE; never leak raw exception |

For sensitive mutations, write **authorization decision + business mutation + audit outbox** inside the same database transaction, then relay events to the audit store. This prevents committed changes from lacking corresponding events. However, an outbox guarantees persistence in the business DB, **not immediate delivery** to the audit store; monitor retries, lag, and dead-letter handling.

Never treat successful logging as a permission signal. **The PEP must block or allow based on a valid policy decision**, even if a reason event fails to reach an aggregator.

## 14. Monitoring taxonomy quality and detecting anomalies

Reason codes are useful for tracking trends:

| Metric | What it can reveal |
| --- | --- |
| DENYs by primaryReasonCode | Which policies deny most often; where UI guides users wrongly |
| INDETERMINATE/POLICY_DECISION_UNAVAILABLE | PDP/attribute provider outages or integration bugs |
| Spike in NO_APPLICABLE_POLICY after deploy | Missing rules for new actions/resources |
| Spike in TENANT_SCOPE_VIOLATION or RESOURCE_NOT_VISIBLE | IDOR/BOLA probes, broken links, or wrong-tenant access |
| Spike in STEP_UP_REQUIRED | Risk policy shifts or user behavior changes |
| Spike in PERMIT via temporary grants | JIT/break-glass privilege use needing review |
| Spike in UNKNOWN reasons | Schema bugs, mapping gaps, or missing instrumentation |

Never conclude an attack from a single reason code; access denials often come from client bugs, stale bookmarks, or legitimate permission changes. Correlate frequency, subject, request source, policy version, action, resource, and business outcome.

### Cardinality control

Never embed `resourceId`, `userId`, or free-form messages into **reasonCode names** or metric aggregation labels. A metric like:

~~~text
authorization_decisions_total{
  decision="DENY",
  reason="RESOURCE_ACL_NOT_GRANTED",
  action="report:export"
}
~~~

aggregates far better than creating per-user or per-report reasons. Detailed IDs belong in secured logs/audits, while metrics use bounded-cardinality labels.

When modifying the taxonomy, version the schema, publish valid codes, and update dashboards/tests together. Never silently change the meaning of **MISSING_REQUIRED_PERMISSION** across policy versions.

## 15. Practice scenario: multi-tenant report access

A SaaS platform has two tenants **T-A** and **T-B**:

| Subject or resource | Details |
| --- | --- |
| Alice | Analyst in T-A, has `report:run` and access to R17, restricted to D1 |
| Bob | Analyst in T-A, has `report:run` but R17 is not shared with him |
| Carol | Exporter in T-A, has `report:run` and `report:export` on R17 |
| Dave | Admin in T-B, has no permissions on T-A resources |
| Report R17 | Belongs to T-A, contains data D1 and D2 |

The backend loads reports scoped by tenant, evaluates RBAC/ACL/ABAC, enforces data scope, and returns decisions. Active policy version is v12.

### Exercises

Determine the **decision**, internal **primaryReasonCode**, **public response**, and execution behavior for each case:

1. Alice runs R17 requesting D1 data.
2. Alice runs R17 and tries to fetch D2 data too.
3. Bob calls the R17 run API directly by ID.
4. Dave alters `tenantId` in the URL and calls R17.
5. Carol is permitted to export R17, but the data warehouse times out during job execution.
6. The policy engine errors while evaluating Carol's `report:export`.
7. An authorized exporter is required to step up authentication but has not completed it yet.
8. Alice runs the same report across two services; both PDP and PEP log reasons for one `decisionId`.

### Suggested answers

| Case | Decision / reason | Public response and execution |
| --- | --- | --- |
| 1 | PERMIT / RESOURCE_ACL_GRANTED or code matching ACL + data scope | Return D1 only; log enforced scope |
| 2 | DENY / DATA_SCOPE_VIOLATION, or PERMIT for valid intersection if API contract specifies filtering | Never return D2; log exact behavior chosen |
| 3 | DENY / RESOURCE_ACL_NOT_GRANTED | 403 or 404 per policy; do not read R17 |
| 4 | DENY / RESOURCE_NOT_VISIBLE, or TENANT_SCOPE_VIOLATION if validly verified | Conceal existence per policy; never touch tenant A |
| 5 | PERMIT / EXPORT_PERMISSION_GRANTED, then outcome FAILED / DATA_SOURCE_TIMEOUT | Do not log a fake policy DENY; correlate events via operationId |
| 6 | INDETERMINATE / POLICY_DECISION_UNAVAILABLE | 503 or appropriate error; fail closed, no export |
| 7 | STEP_UP_REQUIRED / AUTHENTICATION_ASSURANCE_INSUFFICIENT | Block execution; initiate verification only if base permissions pass |
| 8 | Both events can reference the same decisionId and distinguish eventSource | Do not double-count as two independent grants |

## 16. Test matrix for log reason

| Test | Expectation |
| --- | --- |
| PERMIT via valid role | Reason reflects checked permission, includes policy version |
| PERMIT via object ACL | Permit reason matches ACL, not merely inferred from role |
| User lacks action permission | DENY with stable internal code; no granular permissions exposed to client |
| Cross-tenant resource access | Resource undisclosed; reason leaks no unauthorized details |
| Request exceeds row/field scope | Forbidden data omitted; reason reflects constraint |
| PDP returns NOT_APPLICABLE | Default deny; logs NO_APPLICABLE_POLICY |
| PDP timeout or malformed schema | Fails closed; appropriate INDETERMINATE reason |
| Authentication failed before PDP | No fabricated PERMIT/DENY from unevaluated policy |
| Step-up or approval unmet | No final PERMIT logged for unexecuted action |
| Policy version changes post-deploy | Reason attaches the exact version used for evaluation |
| Cache returns expired decision | Does not rely on stale PERMIT; logs decision source and re-checks |
| Job runs after permission revoked | Execution-time decision reflects new permissions |
| Two services log same decisionId | Linkable and source-distinguishable; no double-counting |
| Client sends forged reasonCode | Backend rejects client-claimed reason |
| Reason contains newline or control chars | Structured log prevents injected lines |
| Audit sink down on mandatory-audit action | Does not commit if audit requirements cannot be met |
| Request carries token, personal data | Reason logs leak no secrets/raw payloads |

Tests should run at the **API/service integration level** with multiple principals, at least two tenants, and explicit policy rules. Beyond verifying logged events, assert **permissions were actually enforced**; a DENY event is still unsafe if the endpoint returned data.

### Test assertion example

~~~typescript
it("logs a stable deny reason without revealing ACL details", async () => {
  await fixture.createReport({
    id: "R17",
    tenantId: "T-A"
  });
  await fixture.createUser({
    id: "bob",
    tenantId: "T-A",
    permissions: ["report:run"]
  });

  const response = await api.runReportAs("bob", "R17");

  expect(response.status).toBe(403);
  expect(response.body.error.code).toBe("ACCESS_DENIED");
  expect(JSON.stringify(response.body)).not.toContain(
    "RESOURCE_ACL_NOT_GRANTED"
  );

  const events = await auditSink.byRequestId(
    response.headers["x-request-id"]
  );
  const deny = events.find(
    (event: any) => event.eventType === "AUTHORIZATION_DECISION"
  );

  expect(deny).toMatchObject({
    actorId: "bob",
    tenantId: "T-A",
    action: "report:run",
    resourceId: "R17",
    decision: "DENY",
    primaryReasonCode: "RESOURCE_ACL_NOT_GRANTED"
  });
  expect(deny.policyVersion).toBeDefined();
});
~~~

This illustrative test assumes the API contract returns 403 for missing ACLs. If a product conceals resources, tests may expect 404 with `NOT_FOUND`; **internal events and actual enforcement must still follow policy**.

## 17. Production readiness checklist

- [ ] Every critical decision has a stable `reasonCode` generated by the actual check.
- [ ] Decision, reason, operational error, and business outcome are separated.
- [ ] Taxonomies exist for PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE, and obligations.
- [ ] Reason codes are centrally defined and versioned; free-form messages are never used as enums.
- [ ] A selection policy governs primary and contributing reasons without guessing unevaluated checks.
- [ ] Actor, tenant, action, resource reference, policy ID/version, `decisionId`, and `requestId` come from trusted sources.
- [ ] Public responses use separate error codes revealing neither ACLs, other tenants, nor internal rules.
- [ ] PDP, PEP, services, and jobs log their respective evaluation stages, reconcilable by ID.
- [ ] Reasons bind to effective data scopes and obligations whenever they affect authorization.
- [ ] Logs exclude tokens, credentials, raw requests, sensitive data, and unnecessary policy traces.
- [ ] Log search, export, and viewing enforce authorization and tenant isolation; schemas resist log injection.
- [ ] Mandatory audits have durable storage and defined sink-failure handling.
- [ ] Reason metrics maintain bounded cardinality and avoid double-counting across retries/microservices.
- [ ] Tests verify both logged reasons and actual server-side allow/block behavior.

**Key takeaway:** Authorization reason logging answers **why** the system allowed, denied, or could not determine access. A trustworthy reason log binds to the real decision, carries trusted context and policy version, avoids disclosing unauthorized data, and reconciles with the action enforced by the PEP.

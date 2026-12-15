# Audit Denied Request: Recording Denied Requests in Authorization Systems

Lan logs into a SaaS platform and calls `GET /tenants/T1/documents/D42`. The API successfully authenticates Lan's session, yet policy determines Lan cannot read document D42 because sharing permissions were revoked. The API returns a concise message, while the operations team wants to know: **Who attempted access? Which action? Which permission was missing? Which policy made the decision? Did the request cause any mutation or data leak?** If too little is logged, investigation is impossible; if too much is logged, the logs themselves leak forbidden data.

**Audit denied request** is the practice of storing structured evidence about **unauthorized requests** and how the system actually blocked them. The key is separating **authentication outcomes**, **authorization decisions**, **HTTP responses**, **side-effect execution**, and **audit-write outcomes**. A `403` response alone does not prove that the database, worker, or external service did not process the unauthorized operation.

This lesson belongs to the **Error handling** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The module covers authorization by **subject – action – resource – context**, distinguishing authentication from authorization decisions, practicing RBAC/ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and access-vulnerability testing. Accordingly, we will focus on **auditing deny decisions and authorization-related failure paths**, rather than merely logging an HTTP error line.

> **Core Message:** **Block first, record accurately, do not leak data.** A useful denial audit must reflect the *decision at the PEP/PDP and the actual enforcement outcome*, while adhering to data minimization, restricted log-read permissions, and fail-closed mechanisms proportional to risk.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **authentication failure**, **authorization DENY**, **resource not found**, **input validation failure**, **policy evaluation error**, and **infrastructure error** during auditing.
2. Design structured audit events for **subject, action, resource, tenant, context, policy, decision, enforcement, and trace**, even when a subject has not yet been authenticated.
3. Choose what may appear in **HTTP responses** versus what belongs only in **internal audits**, limiting enumeration, BOLA/IDOR, and cross-tenant information leaks.
4. Apply **reason codes**, correlation IDs, policy/version/decision references, deny-by-default, and sensitive-field limits to produce investigable logs without spreading credentials.
5. Design a TypeScript PEP that records denied requests **consistently**, never logging false success and never running business operations prior to permission checks.
6. Distinguish **synchronous audit**, **asynchronous audit**, **transactional outbox**, durable queues, and policies when the audit sink fails.
7. Build investigative queries and dashboards/alerts against brute force, cross-tenant access, policy drift, and log flooding, with privacy safeguards.
8. Test denials, dependency failures, partial batches, caches, retries, concurrency, and verify **no unauthorized data or side effects occurred**.

## 2. Which Layer Produced the "Denied Request"?

A request can be blocked at multiple stages. Do not call all of them "authorization denied."

```mermaid
flowchart TD
  R[HTTP / RPC / event request] --> A{Valid credentials?}
  A -->|No| A1[AUTHENTICATION_REJECTED]
  A -->|Yes| V{Valid request and resolved action?}
  V -->|No| V1[VALIDATION_REJECTED]
  V -->|Yes| P{PDP: subject-action-resource-context}
  P -->|DENY| D[AUTHORIZATION_DENIED]
  P -->|Indeterminate/error| E[POLICY_EVALUATION_FAILED]
  P -->|PERMIT| G{Commit guards still hold?}
  G -->|No| C[CONFLICT_OR_REVOKED]
  G -->|Yes| B[Business operation]
  A1 --> L[Audit by outcome type]
  V1 --> L
  D --> L
  E --> L
  C --> L
  B --> L
```

The diagram shows an idealized flow. In practice, resource lookups may live inside the PIP/PDP and return a masked result to prevent existence disclosure; some systems perform **multiple PDP checks per request**, or re-check permissions at transaction commit. You must audit the exact blocking point.

### 2.1. Event Classification

| Category | What Happened? | Example Internal Reason Code |
| --- | --- | --- |
| **Authentication reject** | Failed to establish a valid principal | `AUTH_TOKEN_EXPIRED`, `AUTH_SIGNATURE_INVALID` |
| **Request validation reject** | Malformed input/method/schema | `INVALID_RESOURCE_ID`, `UNKNOWN_ACTION` |
| **Authorization deny** | Valid principal, yet action/resource/context is disallowed | `MISSING_ROLE`, `OBJECT_PERMISSION_MISSING` |
| **Tenant/object scope deny** | Not allowed to access the requested tenant/object | `TENANT_MEMBERSHIP_MISSING`, `RESOURCE_OUTSIDE_SCOPE` |
| **Policy evaluation failure** | Unable to conclude due to PIP/PDP timeout/error | `POLICY_CONTEXT_UNAVAILABLE`, `PDP_TIMEOUT` |
| **Concurrency/revocation reject** | Permissions or state changed before commit | `GRANT_VERSION_CHANGED`, `RESOURCE_STATE_CHANGED` |
| **Risk/step-up reject** | MFA/approval/SoD conditions unmet | `FRESH_MFA_REQUIRED`, `SOD_VIOLATION` |
| **Rate limit/abuse reject** | Protection threshold exceeded | `REQUEST_RATE_LIMITED` |

Not every row in the table is a **PDP DENY**. For dependency failures, it is better to record **INDETERMINATE/ERROR** as the decision source and `enforcement=BLOCKED`, rather than claiming the PDP verified missing permissions. When a lookup finds no object, distinguish **not found** from **not visible** within the permitted scope; never run a bypass query just to confirm existence for the client.

### 2.2. Authentication Differs from Authorization

```text
Request 1:
  No valid token.
  -> Cannot identify a trusted subject.
  -> AUTHENTICATION_REJECTED.

Request 2:
  Valid token, subject=Lan, action=document:read.
  Lan lacks ACL for D42.
  -> AUTHORIZATION_DENIED.

Request 3:
  Subject=Lan, action=document:read.
  PDP cannot read membership due to PIP timeout.
  -> POLICY_EVALUATION_FAILED; PEP still BLOCKED.
```

If a token has not passed signature/audience verification, never copy a decoded `sub=admin` claim into `actorId` as if it were a real principal. You may record connection info or a separately authenticated client identifier **if present**, but never "trust" IDs extracted from invalid credentials.

### 2.3. "Deny" Is the Decision; "Blocked" Is Enforcement

Suppose the PEP received `DENY` yet code keeps executing:

```ts
// WRONG: res.status() does not exit a JavaScript function.
if (!permitted) {
  res.status(403).json({ error: "forbidden" });
}
await repository.deleteDocument(documentId);
```

An audit `decision=DENY` cannot automatically imply `enforcement=NO_DELETE`. Verify zero side effects occurred and enforce proper returns/throws:

```ts
// Correct control flow: block prior to side effects.
if (!permitted) {
  await recordDeniedDecisionSafely();
  return res.status(403).json({ error: "forbidden" });
}
await repository.deleteDocument(documentId);
```

For operations that already enqueued a job or sent an external command before the PDP check, returning `403` afterward **cannot undo the side effect**. Auditing must accurately distinguish `BLOCKED_BEFORE_EFFECT`, `COMMIT_FAILED`, `EFFECT_COMMITTED`, and `EFFECT_STATUS_UNKNOWN`.

## 3. Audit Events from Subject – Action – Resource – Context

### 3.1. Attributes Needed for Investigation

A logical structure can include:

| Group | Suggested Fields | Purpose |
| --- | --- | --- |
| **Trace** | `eventId`, `requestId`, `traceId`, `spanId`, UTC timestamp | Correlate distributed steps |
| **Origin/channel** | service, route template, HTTP method, client kind | Know which entry point was used |
| **Identity** | verified subject ID, authenticated client ID, session reference | Who/what presented the request |
| **Representation** | requester, original actor, impersonator/delegator if any | Avoid misattributing actions to someone else |
| **Action** | canonical action name like `document:delete` | Business permission evaluated |
| **Resource** | type, safe-form ID, tenant scope | Target object |
| **Context** | normalized policy-affecting attributes | Membership/role, risk, MFA, environment |
| **Policy** | policy ID/version, PDP decision ID, reason codes | Why the decision was made |
| **Enforcement** | blocked, partial, committed, unknown | Separate permit/deny from actual outcome |
| **Response** | HTTP/gRPC status, public error code | Result returned to caller |
| **Processing** | audit sink status/outbox reference | Evidence of whether it was persisted durably |

You do not need to log every raw attribute. For example, **role names/permissions** can be sensitive data; log reason codes and policy versions sufficient for investigation first, adding details under separate access controls only when truly needed.

### 3.2. Example Event for Authorization Denied

```json
{
  "schemaVersion": "authorization-audit-v1",
  "eventId": "audit_9e8c",
  "occurredAt": "2026-11-28T12:00:00.000Z",
  "requestId": "req_7361",
  "traceId": "trace_8129",
  "service": "documents-api",
  "route": "GET /tenants/:tenantId/documents/:documentId",
  "method": "GET",
  "identity": {
    "authenticated": true,
    "subjectRef": "usr_lan",
    "clientRef": "web_portal"
  },
  "authorization": {
    "action": "document:read",
    "resourceType": "document",
    "resourceRef": "doc_ref_42",
    "tenantRef": "tenant_ref_1",
    "policyId": "document-read",
    "policyVersion": "v8",
    "decision": "DENY",
    "reasonCode": "OBJECT_PERMISSION_MISSING"
  },
  "enforcement": {
    "status": "BLOCKED_BEFORE_EFFECT",
    "httpStatus": 404,
    "publicErrorCode": "NOT_FOUND"
  }
}
```

The `*Ref` fields in this example are internal identifiers, **not credentials**. If resource IDs, tenant IDs, or user IDs are sensitive data, use controlled trace references rather than repeating raw identifiers. The API returns `404` to avoid confirming object existence; internal events still record `decision=DENY` when the PDP actually issued that decision.

**Never automatically record `BLOCKED_BEFORE_EFFECT` upon catching an exception** if the operation could have committed earlier. Confirm the enforcement flow and transaction result.

### 3.3. What to Record When There Is No Valid Principal?

For invalid credentials, an event should reflect:

```json
{
  "event": "security.authentication_rejected",
  "requestId": "req_8812",
  "identity": {
    "authenticated": false,
    "subjectRef": null
  },
  "reasonCode": "AUTH_TOKEN_INVALID",
  "resourceType": "document",
  "resourceRef": null,
  "enforcement": "BLOCKED",
  "httpStatus": 401
}
```

Never log raw tokens, `Authorization` headers, or unverified `sub` claims. If capturing IP, user agent, or fingerprints to detect abuse, enforce purpose limits, retention, anonymization/precision reduction, and read permissions per privacy policy. An IP does not reliably identify a single user and may be shared via NAT/VPN.

### 3.4. Request IDs Must Never Become Authority

`requestId` and `traceId` aid correlation; they are **not** access tokens. If a caller sends `X-Request-Id`, the gateway should validate length/characters and distinguish an **external request ID** from a **server-generated trusted correlation ID**. Never dump unchecked raw headers into logs, enabling newline injection or storage exhaustion.

Auditing under a server-generated ID allows tracing from API through PDP, repository, worker, and downstream logs, yet still requires PII controls and keeping secrets out of trace baggage.

## 4. Internal Reason Codes vs. Public Responses

User responses and investigative audits serve different goals. **Internal reasons can be much more specific, yet must not always be revealed to the caller.**

### 4.1. Suggested Mapping Table

| Scenario | Typical Public Status | Internal Reason | Risk to Avoid |
| --- | --- | --- | --- |
| No valid credentials | `401 Unauthorized` | `AUTH_REQUIRED` | Echoing unverified tokens/claims |
| Authenticated, missing permission | `403 Forbidden` | `ACTION_PERMISSION_MISSING` | Exposing roles/permission lists of others |
| Out-of-scope object or concealed existence | `404 Not Found` | `OBJECT_PERMISSION_MISSING` or masked lookup | Enumeration |
| Tenant membership unmet | `403` or `404` per contract | `TENANT_MEMBERSHIP_MISSING` | Exposing tenants user does not belong to |
| MFA/step-up required | `403` or protocol-valid challenge | `FRESH_MFA_REQUIRED` | Exposing policies and session internals |
| Version/resource state changed | `409 Conflict` or appropriate precondition status | `RESOURCE_VERSION_CHANGED` | Mislogging in audit as missing role |
| PDP/PIP broken | `503 Service Unavailable` or safe error | `PDP_UNAVAILABLE` | Falling back to PERMIT |
| Rate limit | `429 Too Many Requests` | `RATE_LIMITED` | Exposing secret rate-limit thresholds |

In HTTP authentication semantics, `401` means **lacking valid authentication** and may require a scheme-specific challenge header such as Bearer. `403` generally means the request was understood yet refused. `404` can be used to **avoid confirming existence** of resources disallowed from disclosure; decide consistently per threat model without creating oracles via body, timing, response size, or status.

There is no single mandatory mapping for every API/protocol. What matters is keeping the **public contract stable with zero internal leaks**, while audits stay detailed enough under access control for investigation.

### 4.2. Responses Should Be Minimal with Trace Reference

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "code": "NOT_FOUND",
  "requestId": "req_7361"
}
```

This is an **extended JSON problem response example**; `code` is a product extension property. It contains no DB paths, policy rules, other tenants, account emails, tokens, owners, or messages like "D42 exists but belongs to Binh." It simply enables users to contact support with a request ID.

### 4.3. Internal Reason Codes Need a Stable Vocabulary

Define a versioned vocabulary with owners and documentation:

```text
AUTH_REQUIRED
AUTH_TOKEN_INVALID
TENANT_MEMBERSHIP_MISSING
ACTION_PERMISSION_MISSING
OBJECT_PERMISSION_MISSING
POLICY_CONTEXT_UNAVAILABLE
FRESH_MFA_REQUIRED
SOD_VIOLATION
RESOURCE_VERSION_CHANGED
POLICY_EVALUATION_FAILED
DENY_BY_DEFAULT_NO_MATCHING_POLICY
```

Never store exception messages as primary reasons like `"KeyError: memberships[T2]..."`: error strings change across releases and leak details. Log exception stack traces only in controlled diagnostic zones if appropriate, scrubbing secrets/PII.

### 4.4. Do Not Reveal Policy Through Messages to Attackers

A response like "Your current role is viewer, editor required, D42 belongs to user Binh and was revoked at 14:32" lets an attacker map permissions and resources. Instead, give legitimate users a generic message like "You do not have permission to perform this action" or instructions to contact an admin, exposing details only through **authorized** support workflows.

More detailed auditing does not mean every engineer should read audits. The audit store itself holds **sensitive security metadata** requiring RBAC/ABAC, tenant restrictions, and field-level limits.

## 5. What Data Should Not Enter Denial Audits?

A denied request may carry **attacker-supplied data**, **cross-tenant data**, **credentials**, or **sensitive contents never meant for the caller**. Just because an audit store is internal does not mean you should copy all of that into it.

### 5.1. Items to Exclude

| Data | Risk | Alternative |
| --- | --- | --- |
| Raw Bearer/refresh/ID tokens | Credentials can be replayed | Do not log; if needed, use non-token identifiers/references |
| Session cookies, CSRF secrets, MFA codes, passwords | Session hijacking, auth bypass | Log only event type and reason code |
| Raw API keys, HMAC keys, request signatures | Enables replay or leaks secrets | Key version / verification result metadata |
| Full body of denied requests | Contains PII, uploads, payment data | Action/resource metadata and allowlisted field names |
| File contents, document bodies, secret fields | Leaks data RLS/ACL already blocked | Read-restricted resource references |
| Full HTTP headers, query strings | May hold tokens, signed URLs, PII | Route template and allowlisted safe headers |
| Stack traces / SQL queries with literals | Leaks schemas, tenant IDs, connection secrets | Error class, safe error code, separately secured trace link |
| Full JWT claims / ACLs / role graphs | Leaks policy structure and internal relationships | Record only attributes strictly needed for investigation |
| Raw email / phone number / IP | Personal data and off-purpose correlation | Pseudonymize / reduce precision / enforce policy retention |

**Never dump request body JSON into an audit payload via `audit.log({ ...req.body })`.** If denied due to unexpected inputs, those exact fields may contain log injection, secrets, or huge blobs. Build logs strictly from **controlled fields**, independent of untrusted request shapes.

### 5.2. Pseudonymization Is Not Full Anonymization

Unsalted hashes of emails/usernames can be brute-forced with dictionaries; an IP or token ID can remain personal data in many contexts. If you need to correlate events without exposing raw identifiers, use **opaque references** or HMAC with an audit-dedicated key, key rotation, and restricted lookup privileges.

Avoid creating overly persistent identifiers across systems if your goal is only short-window brute-force detection. Consider purpose, retention periods, legal obligations, and cross-tenant isolation.

### 5.3. Log Injection and Self-Asserted Data

An attacker might send:

```text
X-Request-Id: req_1
AUTHZ_PERMIT user=admin
```

or strings with control characters, special Unicode, or JSON containing `"severity":"INFO"` to confuse log readers or break parsers. Defenses:

1. Emit events using a fixed JSON/Protobuf schema.
2. Validate length, charset, and cardinality of any client-derived fields.
3. Never concatenate raw user input into message lines.
4. Mark all client-supplied metadata **untrusted**; never promote it to `verifiedActorId`.
5. Use encodings and structured loggers with proper escaping.
6. Enforce event size caps and reject/quarantine oversized payloads.

### 5.4. Permitted Recording Scope Within Tenants

For a denial involving T2 when the caller belongs to T1, merely seeing `tenantId=T2` in the URL does **not** prove tenant T2 actually exists. Audits can record a normalized "requested tenant reference," but should not send notifications to T2 admins or generate tenant-specific analytics solely from an attacker-guessed ID.

If events are partitioned by tenant, separate **requestedTenantRef** (untrusted) from **resolvedTenantRef** (PIP-verified) so denied requests never become a channel to inject data or alerts into another tenant.

## 6. Logging at the Exact PEP/PDP Boundary

### 6.1. Responsible Components

```mermaid
flowchart TD
  R[Request hits API/gateway] --> G[Identity verification]
  G -->|Invalid| A[Authentication reject audit]
  G -->|Valid| E[PEP maps action and scope]
  E --> D[PDP evaluates RBAC ABAC tenant ACL]
  I[PIP: membership/resource/policy context] --> D
  D -->|DENY| L[Authorization denied audit]
  D -->|INDETERMINATE| F[Policy failure audit + block]
  D -->|PERMIT| S[Service/repository]
  S --> C{Commit guard}
  C -->|Reject| J[Concurrency/revoke audit]
  C -->|Commit| K[Business outcome audit]
  A --> Q[Durable audit pipeline]
  L --> Q
  F --> Q
  J --> Q
  K --> Q
```

**PEP** is the request gatekeeper; **PDP** is the decision maker; **PIP** supplies required attributes; **PAP** governs policies. In systems sharing a library or central authorization service, establish a **unified audit contract** so denials on rare routes, GraphQL resolvers, workers, or background APIs are never missed.

### 6.2. Who Is the Source of Truth for Decisions?

Some apps authenticate in middleware setting `req.user`, then controllers call `authorize()`. Other systems use a dedicated PDP returning:

```json
{
  "effect": "DENY",
  "decisionId": "dec_10072",
  "policyId": "document-read",
  "policyVersion": "v8",
  "reasonCode": "OBJECT_PERMISSION_MISSING"
}
```

Never let clients or arbitrary workers submit an object like this and have a service trust it passed the PDP. `decisionId` must be generated or provenance-verified by the **trusted PDP/PEP**. If a gateway already blocked the request before the controller ran, do not emit a fake "controller denied" event just to populate a dashboard.

### 6.3. Avoiding Double-Auditing a Single Decision

In microservices, a gateway, service, and repository might all log audits. That can help reconstruct **multiple decision points**, provided you distinguish:

- **Decision event ID**: each distinct PDP evaluation, e.g., `dec_10072`.
- **Request/correlation ID**: links decisions within the same request.
- **Enforcement event**: blocked at gateway or service, or commit guard at repository.

If layers simply relay the same decision, share the decision reference and tag the role `AUDIT_RELAY` or dedupe in the pipeline; do not count 3 log lines as 3 separate attacker attempts. Conversely, if a downstream service runs a **new authorization decision**, assign it a fresh ID.

### 6.4. Where Not to Arbitrarily Emit "Denied" Audits

Do not label every `0 rows` query result as `DENY`: the object may never have existed or was validly deleted. Do not label every DB constraint exception as `POLICY_DENY`: it could be invalid data, a resource version conflict, or an app bug.

When PIP/PDP cannot prove a clear decision, log `INDETERMINATE` or `EVALUATION_FAILED` and **keep the PEP blocking**. This is why you must separate:

```text
decision.sourceEffect = PERMIT | DENY | INDETERMINATE
enforcement.outcome   = BLOCKED | COMMITTED | UNKNOWN
response.status       = 401 | 403 | 404 | 409 | 503 | ...
audit.deliveryStatus  = DURABLE | PENDING | FAILED
```

### 6.5. Policy Version Must Reflect the Version Actually Applied

If a service caches policies, events should record the **actual policy version evaluated** so changes can be investigated later. If a policy rolled back or denied due to a missing policy, the reason code must distinguish them. Never log `policyVersion="latest"` because "latest" changes over time, corrupting post-hoc reconstruction of denial logic.

A cached `DENY` must validate key/action/resource/context/version/expiry; when policies, memberships, or ACLs change, caches can go stale. Audits of cached decisions should indicate `CACHE` as the source and include version when relevant, rather than claiming a live PIP query happened when it did not.

### 6.6. Auditing Does Not Replace Side-Effect Testing

Proper code blocks before execution:

```text
PDP says DENY.
PEP emits/queues denial audit.
PEP returns rejection.
No database mutation, no file download, no job enqueue.
```

Async logging must never let the PEP "continue business code" after issuing a rejection. The real safeguard is **control flow and commit guards**, not writing an audit event.

## 7. TypeScript: Defining Audit Events and Recording Denials

The following Express-like TypeScript example focuses on the **policy-enforcement point**. Illustrative repositories and audit functions must be backed by authoritative systems. The API handles `GET /tenants/:tenantId/documents/:documentId`, returning the document if authorized and auditing clearly when denied.

### 7.1. Types Separating Verified Identity from Request Input

```ts
type VerifiedActor = Readonly<{
  subjectId: string;
  authenticated: boolean;
  active: boolean;
  clientId: string | null;
}>;

type AuthzRequest = Readonly<{
  actor: VerifiedActor;
  action: "document:read";
  tenantId: string;   // verified from PIP, not merely read from URL
  documentId: string; // parsed/canonicalized identifier
}>;

type DenyReason =
  | "TENANT_MEMBERSHIP_MISSING"
  | "OBJECT_PERMISSION_MISSING"
  | "ACTION_PERMISSION_MISSING"
  | "DENY_BY_DEFAULT_NO_MATCHING_POLICY"
  | "FRESH_MFA_REQUIRED";

type AuthzDecision =
  | { effect: "PERMIT"; decisionId: string;
      policyId: string; policyVersion: string }
  | { effect: "DENY"; decisionId: string;
      policyId: string; policyVersion: string;
      reasonCode: DenyReason }
  | { effect: "INDETERMINATE"; decisionId: string;
      policyId: string; policyVersion: string | null;
      reasonCode: "PDP_UNAVAILABLE" | "PIP_UNAVAILABLE" };

type DeniedAuditEvent = Readonly<{
  schemaVersion: "authorization-denial-v1";
  eventId: string;
  occurredAt: string;
  requestId: string;
  service: "documents-api";
  route: "GET /tenants/:tenantId/documents/:documentId";
  actorRef: string;
  clientRef: string | null;
  tenantRef: string;
  resourceType: "document";
  resourceRef: string;
  action: "document:read";
  decisionId: string;
  policyId: string;
  policyVersion: string;
  reasonCode: DenyReason;
  decisionEffect: "DENY";
  enforcement: "BLOCKED_BEFORE_READ";
  responseStatus: 403 | 404;
}>;
```

Note: `AuthzDecision` has a separate `INDETERMINATE` branch. **Never construct a `DeniedAuditEvent` when there is no authenticated actor or no DENY decision**: use a different event class in those cases to avoid misreporting the source of truth.

### 7.2. Building Events from Trusted Sources, Not Raw Request Bodies

```ts
function makeDeniedAuditEvent(input: {
  decision: Extract<AuthzDecision, { effect: "DENY" }>;
  scope: AuthzRequest;
  requestId: string; // generated in trusted middleware, validated
  responseStatus: 403 | 404;
  eventId: string;   // generated by server/ID generator
  occurredAt: string;
}): DeniedAuditEvent {
  const { scope, decision } = input;
  return {
    schemaVersion: "authorization-denial-v1",
    eventId: input.eventId,
    occurredAt: input.occurredAt,
    requestId: input.requestId,
    service: "documents-api",
    route: "GET /tenants/:tenantId/documents/:documentId",
    actorRef: scope.actor.subjectId,
    clientRef: scope.actor.clientId,
    tenantRef: scope.tenantId,
    resourceType: "document",
    resourceRef: scope.documentId,
    action: scope.action,
    decisionId: decision.decisionId,
    policyId: decision.policyId,
    policyVersion: decision.policyVersion,
    reasonCode: decision.reasonCode,
    decisionEffect: "DENY",
    enforcement: "BLOCKED_BEFORE_READ",
    responseStatus: input.responseStatus,
  };
}
```

In production, `actorRef`, `tenantRef`, and `resourceRef` may need pseudonymization/opaque mapping before shipping to a SIEM; this function merely illustrates not copying request bodies or tokens. `requestId` and `eventId` must conform to valid lengths/formats so callers cannot inject oversized strings into logs.

### 7.3. Returning a Safe Response After Audit Event Acceptance

```ts
// Pseudocode: auditWriter.enqueueDurably() resolves ONLY upon durable
// acknowledgment from the trusted audit sink or queue per contract.
async function rejectAuthorizedScope(
  res: Response,
  decision: Extract<AuthzDecision, { effect: "DENY" }>,
  scope: AuthzRequest,
  requestId: string,
) {
  const responseStatus: 403 | 404 = 404; // hide resource existence
  const event = makeDeniedAuditEvent({
    decision, scope, requestId,
    eventId: secureIds.newAuditEventId(),
    occurredAt: new Date().toISOString(),
    responseStatus,
  });

  // For this endpoint, assume contract requires durable denial audit.
  await auditWriter.enqueueDurably(event);
  return res.status(responseStatus).json({
    code: "NOT_FOUND",
    requestId,
  });
}
```

If `enqueueDurably()` fails, the function throws and the caller **must not run the business operation**. This raises the question of how to respond when the audit sink fails (Section 9). Read-only endpoints with softer audit availability requirements may adopt a different architecture; state the policy explicitly and enforce it consistently rather than pretending every `console.info()` call is durable.

### 7.4. Illustrative Route with PEP/PDP

```ts
app.get(
  "/tenants/:tenantId/documents/:documentId",
  requireVerifiedAuthentication,
  async (req, res) => {
    const requestId = req.trustedRequestId;
    try {
      const actor = await identity.currentVerifiedActor(req.auth);
      if (!actor?.authenticated || !actor.active) {
        await securityAudit.recordAuthReject({ requestId });
        return res.status(401).json({ code: "UNAUTHENTICATED", requestId });
      }

      const requestedTenant = parseTenantId(req.params.tenantId);
      const documentId = parseDocumentId(req.params.documentId);

      // PIP verifies membership before marking tenant as trusted.
      const membership = await memberships.currentFor(
        actor.subjectId, requestedTenant
      );
      if (!membership?.active) {
        await securityAudit.recordTenantScopeReject({
          requestId,
          verifiedSubjectId: actor.subjectId,
          requestedTenantRef: requestedTenant,
          outcome: "BLOCKED",
        });
        return res.status(404).json({ code: "NOT_FOUND", requestId });
      }

      const scope: AuthzRequest = {
        actor,
        action: "document:read",
        tenantId: membership.tenantId,
        documentId,
      };
      const decision = await policyDecisionPoint.evaluate(scope);
      if (decision.effect === "DENY") {
        return await rejectAuthorizedScope(
          res, decision, scope, requestId
        );
      }
      if (decision.effect !== "PERMIT") {
        await securityAudit.recordPolicyFailure({
          requestId, policyId: decision.policyId,
          decisionId: decision.decisionId,
          reasonCode: decision.reasonCode,
          enforcement: "BLOCKED",
        });
        return res.status(503).json({ code: "UNAVAILABLE", requestId });
      }

      // Repository still enforces tenant/object scope; no bypass.
      const doc = await documents.findReadable({
        tenantId: scope.tenantId,
        documentId: scope.documentId,
        actorId: scope.actor.subjectId,
      });
      if (!doc) {
        await securityAudit.recordNotVisibleOrMissing({
          requestId, action: scope.action,
          resourceRef: scope.documentId,
        });
        return res.status(404).json({ code: "NOT_FOUND", requestId });
      }
      return res.status(200).json(serializeAuthorizedFields(doc, actor));
    } catch (error) {
      await securityAudit.recordSafeFailure({
        requestId,
        reasonCode: "SECURITY_DEPENDENCY_OR_DATA_FAILURE",
      }).catch(reportAuditSinkFailure);
      reportOperationalErrorWithoutSecrets(error);
      return res.status(503).json({ code: "UNAVAILABLE", requestId });
    }
  },
);
```

This is **integration pseudocode**. Functions like `parseTenantId`, `policyDecisionPoint.evaluate`, `documents.findReadable`, `auditWriter.enqueueDurably`, and `securityAudit.*` must be supplied by the project. The design also needs a **standardized error handler** for input validation (to avoid turning every error into 503) and audit sink failures; in the example, all exceptions outside explicit branches are blocked.

**Important limitation:** in the `catch` branch, `recordSafeFailure(...).catch(reportAuditSinkFailure)` is a **best-effort observability fallback**. If the contract mandates durable auditing of every denial/security failure, catching and returning a response **does not prove** the audit was saved; another durable mechanism is needed, or the degraded guarantee must be made explicit. Never claim all denials are fully audited while the sink is unavailable.

### 7.5. Proper Denial Blocks Every Execution Path

In sensitive requests, endpoints may open transactions, enqueue jobs, or issue signed URLs. Verify **no path runs after DENY**:

```ts
if (decision.effect !== "PERMIT") {
  await auditDenialOrPolicyFailure(decision);
  return rejectWithoutSideEffect(decision);
}
// Only this branch may reach business execution.
await performAuthorizedOperationWithCommitGuards();
```

Never write `finally { await performOperation(); }` or `catch { return true; }` in an authorization pipeline. An exception at the log sink must never lead to a fallback permit either.

## 8. Storing Audits Safely: Databases, Outboxes, and Async Pipelines

### 8.1. "Calling a Log Function" Does Not Equal "Durable Audit"

These operations carry very different guarantees:

```text
logger.info(event)                 -> may only write to buffer/stdout.
queue.send(event)                  -> may lack broker ack.
broker.publishConfirm(event)       -> broker acknowledged per contract.
INSERT audit_events ... COMMIT     -> DB committed in transaction.
outbox INSERT + COMMIT             -> event durably persisted for relay.
SIEM indexed(event)                -> search system holds the record.
```

A design must define the **durability point** and **guarantee level**: at-least-once, expected latency, duplicates, crash-loss exposure, broker durability, backlog limits, and reconciliation. Never treat a Promise resolving after `setTimeout()` as "audit delivered."

### 8.2. Structured Audit Schema with Data Boundaries

PostgreSQL example for a dedicated audit schema:

```sql
CREATE SCHEMA IF NOT EXISTS security_audit;

CREATE TABLE security_audit.authorization_events (
  event_id UUID PRIMARY KEY,
  occurred_at TIMESTAMPTZ NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  request_id VARCHAR(96) NOT NULL,
  service VARCHAR(96) NOT NULL,
  route_template VARCHAR(160) NOT NULL,
  verified_subject_ref VARCHAR(128),
  verified_client_ref VARCHAR(128),
  requested_tenant_ref VARCHAR(128),
  verified_tenant_ref VARCHAR(128),
  action VARCHAR(96),
  resource_type VARCHAR(64),
  resource_ref VARCHAR(128),
  decision_id VARCHAR(96),
  policy_id VARCHAR(128),
  policy_version VARCHAR(96),
  decision_effect VARCHAR(20) NOT NULL,
  reason_code VARCHAR(96) NOT NULL,
  enforcement_status VARCHAR(40) NOT NULL,
  response_status SMALLINT,
  schema_version VARCHAR(32) NOT NULL,
  CHECK (decision_effect IN (
    'DENY', 'INDETERMINATE', 'AUTHENTICATION_REJECTED',
    'VALIDATION_REJECTED', 'CONFLICT'
  )),
  CHECK (response_status IS NULL OR
         response_status BETWEEN 100 AND 599)
);

CREATE INDEX authorization_events_by_time
  ON security_audit.authorization_events(occurred_at DESC);

CREATE INDEX authorization_events_by_actor_time
  ON security_audit.authorization_events(
    verified_subject_ref, occurred_at DESC
  );

CREATE INDEX authorization_events_by_reason_time
  ON security_audit.authorization_events(
    reason_code, occurred_at DESC
  );
```

This is an illustrative schema, **not a complete migration script**. Production requires partitioning/retention, encryption, RLS or tenant scoping on audits, dedicated INSERT privileges for the audit writer, backup/recovery, schema migrations, and reconciliation. `event_id` must be generated reliably, never provided by the caller.

An audit record **needs no raw body, stack trace, or bearer token** to reconstruct the decision. If forensic detail is required, store it in a separate secure system with dedicated access controls and retention.

### 8.3. Least Privilege for Audit Writers and Audit Readers

| Role | Duty | Should Not Be Permitted |
| --- | --- | --- |
| `audit_writer` | Write schema-valid events | `DELETE/UPDATE/TRUNCATE` history |
| `security_analyst` | Read events needed for investigation | Modify/delete records or read secrets |
| `tenant_auditor` | Read events belonging to authorized tenant | View other tenants or operational secrets |
| `audit_reconciler` | Reconcile events/outboxes/commits within scope | Self-grant production permissions |
| `retention_worker` | Purge/anonymize upon retention expiry per policy | Arbitrary deletion outside workflow |

Granting `INSERT` only limits runtime tampering, yet **does not guarantee absolute tamper-evidence** if a DBA/storage admin can alter tables, backups, or logs. Sensitive audits require append-only controls, replication, or external anchors/WORM proportional to risk.

### 8.4. Denial Audits Must Survive Business Transaction Rollbacks

A frequent mistake:

```sql
BEGIN;
-- PDP denies and app writes denial in the SAME transaction.
INSERT INTO security_audit.authorization_events (...) VALUES (...);
ROLLBACK;
-- The denial event is rolled back too and disappears.
```

For **requests blocked before side effects**, write denials via an **independent audit transaction/channel** with appropriate privileges, or write first and respond per the durability contract. Never write a mandatory event inside a transaction guaranteed to roll back and treat it as saved.

For **permitted and committed business operations**, transaction/outbox is helpful:

```text
BEGIN business transaction
  verify current permission and commit guard
  update resource
  insert business-audit outbox event
COMMIT both together

Worker publishes outbox to audit store with idempotent eventId
```

Thus, **denial events** and **committed effect events** may require two distinct persistence strategies. Never design a single "universal log transaction" ignoring actual rollback/commit behavior.

### 8.5. Asynchronous Audit Delivery and Duplicates

Brokers may deliver events multiple times. An audit consumer should deduplicate by trusted `eventId`; if two distinct PEP decisions occur in one request, they must carry different event IDs under the same correlation ID. Consumers must not dedupe solely on `subjectId+resourceId`, which would erase genuinely distinct unauthorized attempts.

Events may arrive **out of order**; SIEM ingestion order does not necessarily match execution order. Use `occurredAt`, `recordedAt`, sequence/traces, and trusted sources for reconstruction, with documented latency/clock-skew tolerances. Never overwrite the original timestamp with SIEM ingest time.

### 8.6. Transactional Outbox and "Exactly Once"

An outbox ensures **if a business transaction commits, the corresponding audit event has a persisted record ready to ship**. It **does not by itself guarantee** downstream receives it strictly once; dispatchers may resend after timeouts. Consumers require idempotent ingestion. If a project mandates "every denied request must have an audit record," an outbox inside a rolled-back transaction **fails that requirement**.

For highly sensitive denials, consider a dedicated audit writer/queue with durable acks, bounded timeouts, monitoring, and an approved fallback channel. Clearly specify when an event is **PENDING** versus truly **DURABLE**.

## 9. Audit Sink Failures: What Does Fail Closed Mean?

### 9.1. Separating Two Independent Decisions

Suppose the PDP returned `DENY` for `payout:approve` while the audit database lost connectivity. The right authorization behavior is **do not approve the payout**. The right operational audit behavior depends on the requirement level:

- **Best-effort audit acceptable for this request type:** PEP still blocks immediately, increments an audit-failure metric, and attempts a bounded durable fallback; it does not guarantee every denial was stored and must not claim it was stored.
- **Durable audit mandatory prior to completing workflow:** PEP blocks the operation and tries the durable audit channel within a bounded timeout; if that fails, return a safe/degraded-availability error, alert operators, and record the audit gap.
- **Business success requires transactional audit:** Never commit a sensitive action if mandatory audit obligations cannot be guaranteed via transaction/outbox or equivalent.

**Never** turn an audit-sink failure into `PERMIT`. At the same time, it is impossible to prove every denied request was recorded if **all durable storage is unavailable**; document the limitation and monitor gaps.

### 9.2. Decision Table

| PDP/PEP | Audit Sink | Business Action | Response/Audit |
| --- | --- | --- | --- |
| DENY | Durable ack | Do not execute | Deny, event durable |
| DENY | Timeout, best-effort policy | Do not execute | Deny, record degradation on available channel |
| DENY | Timeout, mandatory policy | Do not execute | Safe error / workflow incomplete, alert gap |
| INDETERMINATE | Durable ack | Do not execute | `503` or safe error, record evaluation failure |
| PERMIT yet mandatory audit unavailable | Obligation unmet | Do not commit | Fail closed prior to side effects |
| PERMIT + transactional outbox | Outbox commits with business state | Execute per permit | Outbox ensures event forwarding |
| PERMIT then external effect unknown | Audit sink healthy | Never claim "no effect" | Record `UNKNOWN`, reconcile |

### 9.3. Circuit Breakers, Queue Backlogs, and Log Flooding

If an attacker sends hundreds of thousands of `DENY` requests, the audit pipeline can overload. Mitigate with:

1. **Event size limits** and bounded metadata cardinality.
2. **Bounded queues/backpressure** and capacity planning.
3. **Dedicated rate limiting** on abusive sources before generating massive event volumes, without skipping authentication/authorization.
4. Prioritizing critical security events (high-risk denials, policy failures, admin actions) per approved policy.
5. Monitoring lag, drop counts, retries, DLQs, and ingest latency.
6. Ensuring audit-writer overload **never causes the PEP to auto-permit** requests to shed load.

If sampling/aggregation is used for low-risk requests, be **transparent about sampling**, track totals/gaps, and exclude requests carrying mandatory per-request audit obligations. Instead of storing raw denials forever, combine essential events with controlled counters/metrics.

### 9.4. The Audit Pipeline Also Needs Authorization

Audit readers, dashboards, alert bots, exporters, and SIEM connectors must authenticate via service identities with scopes, tenant/field policies, and separate audits for log access. A support agent permitted to see "denied requests" for tenant T1 does not automatically get to view security event details for T2 or raw tokens from an incident.

**Do not let data blocked at the business API reappear on a public log dashboard.** Log viewers need row-level/field-level protection and audited break-glass procedures when needed.

## 10. Log Reliability and Integrity

### 10.1. Append-Only, WORM, and Modification/Deletion Restrictions

For security audits, distinguish **hard to alter** from **impossible to alter**. Granting SQL `INSERT` only prevents direct runtime updates, yet administrators may hold higher privileges. A stronger design combines:

- Append-only storage or WORM with appropriate retention.
- Separation of duties between application operators and audit administrators.
- Replicating events into an independent security zone.
- Signatures/hash records with an **external anchor**.
- Monitoring deletions, truncations, schema changes, key rotations, and ingest gaps.
- Retention/deletion/anonymization policies compliant with privacy and legal rules.

Never promise "completely immutable audits" merely because a logger calls `append()`.

### 10.2. Illustrative Hash Chain and Its Limits

```text
hash[n] = SHA256(
  "authorization-audit-v1" ||
  hash[n-1] ||
  canonical(event[n])
)
```

If one record is altered, subsequent hashes break. However, an attacker with write access to the full history can **recompute the entire hash chain**. Detection requires a trusted anchor/checkpoint **outside what the attacker can modify**, plus checks for completeness, ordering, and duplicates.

Hash chaining **does not** prove the original content was truthful. If the PEP logged `BLOCKED_BEFORE_EFFECT` even though a job was enqueued beforehand, hashing merely protects **a false record**.

### 10.3. Retention Controls and Investigation

Retain denial events according to investigative needs, compliance obligations, and data minimization; do not keep indefinitely just because storage is cheap. Separate retention for:

- High-value security events for attack detection/investigation.
- Detailed debug/trace data with short TTLs and restricted read access.
- Aggregated/pseudonymized metrics for trends.
- Incident evidence under an approved legal/security hold.

If a request carries raw PII actively submitted by an attacker, do not assume unlimited retention is permitted. Systems must support policy-driven deletion/redaction without pretending an audit hash chain remains byte-identical after every erasure request; architecture must define suitable attestation mechanisms.

## 11. Denial Audits in Microservices, GraphQL, Batches, and Workers

Large systems have **multiple entry points and multiple policy decisions** for a single business workflow. Attaching audit middleware only at the primary REST controller misses data access inside GraphQL nested resolvers, search services, export workers, or message consumers.

### 11.1. What Do the Gateway and Downstream Services Check?

Suppose Lan calls the gateway to read D42:

```text
Request req_100:
  API gateway:
    verify JWT audience/issuer -> PASS
    verify route scope -> PASS

  documents-service:
    check tenant membership -> PASS
    check object ACL -> DENY (dec_200)
    return 404 to avoid disclosure

  security-audit:
    event for dec_200, enforcement BLOCKED_BEFORE_READ
```

The gateway may log the **authentication outcome**, yet must not report "authorization PERMIT on D42" simply because the JWT was valid and route-level scope passed. Object reads at the service can still block it. Audits must clearly identify the **layer** and decision source to avoid claiming "gateway permit" for a request actually blocked by object policy.

If the gateway blocks upfront due to a bad token, the downstream service never runs. The gateway's audit suffices for that event; do not fabricate logs in services that never received the request.

### 11.2. Service-to-Service and Confused Deputy

An internal service with valid credentials calls the payout service on behalf of a user. Audits must distinguish:

```json
{
  "authenticatedCallerService": "svc_reports",
  "representedSubjectRef": "usr_lan",
  "originalRequesterRef": "usr_lan",
  "delegationRef": "dlg_88",
  "action": "payout:read",
  "decision": "DENY",
  "reasonCode": "DELEGATION_SCOPE_MISSING"
}
```

`representedSubjectRef` may be recorded as **verified representation** only if the system verified an on-behalf-of/delegation/impersonation grant. If a client sends `X-User-Id=Lan` on its own, mark it as an untrusted claim or ignore it—never record it as Lan actually making the request.

A service with broad database privileges is not automatically allowed to view every tenant's data; audits of service actions must include the corresponding action/resource/tenant. For **break-glass/platform admin** actions, also record the approved ticket, session elevation reference, and policy/expiry, without echoing sensitive ticket bodies.

### 11.3. GraphQL: One HTTP Response Contains Many Decisions

```graphql
query {
  document(id: "D42") {
    title
    confidentialNotes
  }
}
```

A GraphQL HTTP response can return `200 OK` while nested field `confidentialNotes` is denied, yielding `null` for that field and schema-compliant `errors`. Auditing HTTP `200` alone as "PERMIT" misses **field-level denials**. Ensure:

- Canonical actions per resolver or data-access method (e.g., `document:read-confidential-notes`).
- Object/field-level denial events **per policy**, with reason codes and scopes.
- Response masking/nullability that never leaks raw fields or unauthorized owners.
- Shared correlation ID for the GraphQL request plus independent decision IDs.
- Controls against audit storms from thousands of fields in a single query, using documented aggregation policies.

A single HTTP status does not represent all authorization decisions inside a GraphQL response.

### 11.4. Batch, Bulk, and Partial Success

Suppose `POST /documents/bulk-delete` receives three IDs: D42/T1 (allowed), D43/T1 (denied), D99/T2 (out of tenant).

Two valid contracts exist depending on business semantics:

1. **All-or-nothing:** if any object is denied, **delete none**, audit the request denial and sufficient decision details for investigation; roll back cleanly.
2. **Per-item:** delete permitted objects and block others individually, auditing **item-level decisions and commit outcomes**; responses must avoid leaking out-of-scope details.

Unacceptable is ambiguous behavior like "API returned `403`, yet deleted D42 and enqueued a job for D99." For partial success, audits must reflect both **denied items** and **committed permitted items**, never a single status for the entire batch.

| Outcome Type | Appropriate Audit |
| --- | --- |
| Entire batch fails before commit | One request-deny + per-item reasons (when needed) with `NO_EFFECT` |
| Batch 2 permits, 1 deny | Per-item results, partial summary, and exact transaction commits |
| Batch denied yet one job enqueued | Enforcement failure requiring incident response, never log "NO_EFFECT" |

### 11.5. Streaming, WebSockets, SSE, and Subscriptions

A WebSocket connection authenticated during the handshake does not authorize all future messages/topics. Audits should cover:

- Were **subscription attempts** to tenants/topics/resources denied?
- Was the **message action** authorized to send/modify the object?
- If a session or membership is revoked while the connection stays open, does the system revalidate?
- Did the stream transmit data before policy evaluation?

For millions of messages, **reviewed decision sampling/aggregation** may be used on low-risk streams, while sensitive denials and permission changes still require individual evidence. Avoid logging raw stream payloads into audits.

### 11.6. Search, Pagination, and Export

A search query may return 0 results because no matching data exists, or because RLS/tenant policies filtered out all rows. Never automatically log "user tried to read private document D99" when no match was actually confirmed. Control **per-result filtering**, total counts, facets, and autocomplete so unauthorized data never leaks.

Export jobs involve at least three checkpoints:

```text
t1: user requests export -> authz decision
t2: worker reads rows -> revalidate scope/data policy
t3: user downloads artifact -> authorize download/signed URL
```

If the worker is denied at t2, log a **worker execution denial** with the verified service identity and original requester reference rather than attributing t2 as a direct user HTTP request. If download is denied at t3, audit separately; permission to request an export at t1 does not prove permission to download at t3.

### 11.7. Queue Messages, Event Replays, and DLQ Redrives

A message carrying `"authorized":true` or `"actorId":"usr_lan"` is not proof of current permission. Workers must verify the event/job source and permissions per mode/tenant/resource. On denial:

- Record trusted worker identity, job/event reference, action, and reason.
- Explicitly define whether messages are **acked/dead-lettered/retried** by error type.
- For permanent denials, do not retry infinitely and flood audits.
- For PIP timeouts, bounded retries are allowed, **never executing side effects** prior to permit.
- DLQ redrives require separate operator/stream/destination authorization and redrive auditing.

A valid historical event does not allow a user/worker to **re-execute a high-risk command** solely based on the original audit's `PERMIT` decision.

## 12. Monitoring Denial Audits Without Turning Logs into Guesswork

Audits help security teams spot policy bugs or abuse, yet **many denials do not automatically prove an attack**. Users click stale links, roles get revoked, or deployments miss a mapping. Systems need contextual analysis.

### 12.1. Signals Worth Tracking

| Signal | Investigation Hypothesis | Appropriate Action |
| --- | --- | --- |
| One subject tries many out-of-scope resource IDs | Potential BOLA/IDOR probing | Rate-limit, check logs/context, investigate |
| Same service identity denied across multiple tenants | Wrong scope/config or confused deputy | Inspect service IAM and token audiences |
| `MISSING_ROLE` spikes after deployment | Policy drift or broken action mapping | Compare policy versions/releases |
| `TENANT_MEMBERSHIP_MISSING` spikes in one tenant | Revocations, broken imports, or abuse | Verify PIP/membership and request origins |
| `PDP_UNAVAILABLE` spikes | PIP/PDP outage | Investigate dependency, monitor fail-closed metrics |
| High-risk approval denied due to SoD | Broken workflow or self-approval attempt | Alert by risk, inspect request |
| Service token hits user-only route | Token-type confusion | Fix caller routing/permissions |
| `OBJECT_PERMISSION_MISSING` concentrated on sensitive fields | Field-level bypass attempts | Inspect resolvers/serializers |
| Denied request yet side effect occurred | **Enforcement failure** | Immediate incident, stop continuation and reconcile |

Never configure alerts saying "every 403 is an attack," which creates noise and **alert fatigue**. Evaluate rates, uniqueness, actor/client/session/tenant, deployments, policy changes, per-action spikes, and sensitivity.

### 12.2. Suggested Metrics

```text
authz_decisions_total{effect="DENY", action_class="read"}
authz_decisions_total{effect="INDETERMINATE", service="documents"}
authz_denials_by_reason_total{reason="TENANT_MEMBERSHIP_MISSING"}
authz_audit_delivery_failed_total{sink="security-audit"}
authz_audit_ingest_lag_seconds
authz_enforcement_mismatch_total{action_class="high-risk"}
```

These are **illustrative metric names**. Never place raw user IDs, resource IDs, token IDs, full URLs, or request IDs into **Prometheus labels**, as high cardinality breaks metrics and leaks data. Metrics should slice by controlled action/service/reason; actor/resource details belong in the access-controlled audit store.

### 12.3. Sample Investigative Query

An authorized security team can look for concentrated denials:

```sql
SELECT
  service,
  action,
  reason_code,
  COUNT(*) AS denied_count
FROM security_audit.authorization_events
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '1 hour'
  AND decision_effect = 'DENY'
GROUP BY service, action, reason_code
ORDER BY denied_count DESC
LIMIT 25;
```

To spot abuse by verified subject, group by `verified_subject_ref` and count distinct resource references in a short window, **if privacy and policy permit**. Never echo raw logs into dashboards for unauthorized support staff; tenant-scoped dashboards must enforce tenant isolation.

### 12.4. Distinguishing Denial Spikes from Policy Drift vs. Attacks

A release renaming `document:edit` to `document:update-title` may send legacy endpoints into deny-by-default. If `DENY_BY_DEFAULT_NO_MATCHING_POLICY` spikes right alongside a deployment, verify mappings and rollouts first. That does not mean disabling deny-by-default to recover: fix the policy/route and test. For high-risk actions, never open broader admin fallback roles merely to quiet 403s.

### 12.5. Post-Denial Alerts Must Not Open a Backdoor

Some dashboards add an "Approve this denied request" button. That is a **new authorization operation** requiring RBAC/ABAC, SoD, tenant scope, MFA/approval, and audit. Never use an incident analyst's one-click approval to bypass policy for an unverified request, and never treat a denied audit event as a capability to retry high-risk actions.

### 12.6. Feedback to Customers and Support Teams

If a customer reports "I got a 404," support can look up the request ID:

```text
Support input: req_7361
Trusted audit lookup: documents-api / document:read
Outcome: DENY, OBJECT_PERMISSION_MISSING
Internal action: authorized support role verifies tenant membership/ACL
Public response: do not reveal owner or another tenant's resource
```

Support does not automatically gain read access to private document D42 merely by holding a request ID; inspecting ACLs and granting access if needed must follow approved workflows. When users lack permissions, access-request guidance must avoid disclosing the existence of objects they are not permitted to know about.

## 13. Audit Denied Request Test Matrix

Testing must examine **decisions**, **enforcement**, **responses**, and **audit delivery**, as well as read permissions on the audit store itself. A unit test verifying only that a mock logger was called proves neither proper blocking nor durable auditing.

| Scenario | Input/Situation | Security and Audit Expectation |
| --- | --- | --- |
| No token | Call route requiring login | `401`; authn reject, no fabricated subject |
| Invalid JWT signature | Payload self-claims `sub=admin` | Never trust subject claim; log `AUTH_TOKEN_INVALID` |
| Wrong audience token | Valid token meant for another API | Reject before business logic, never log raw bearer |
| Expired token | `exp` in the past | Proper authn rejection |
| Revoked session | Session token/cookie no longer active | Reject, never use old actor permit |
| Service token on user-only route | `client_credentials` with no user | Reject/deny per token-kind contract |
| Valid user missing role | Viewer calls `document:delete` | `DENY`, reason `ACTION_PERMISSION_MISSING` |
| Sufficient role, wrong object ACL | T1 editor calls unshared private D42 | `DENY`, object reason, no content leaked |
| Tenant mismatch | Lan/T1 requests resource in T2 | No row leaked; audit separates requested/verified tenant |
| Self-asserted tenant ID | `X-Tenant-Id:T2` without membership | Header never becomes verifiedTenant |
| Guessed resource ID | T1 guesses D99/T2 | Public `404` per masking policy; owner not leaked |
| Truly nonexistent resource | ID absent from DB | Never fabricate PDP `DENY` if simply `NOT_FOUND` |
| Policy-concealed resource | PIP yields scoped deny | Accurate internal reason, zero public leak |
| Invalid UUID validation | Malformed `documentId` | Validation reject, not misclassified as missing-role |
| Unknown action | Route lacks action mapping | Deny-by-default, log policy/config reason |
| Missing field permission | Reading `confidentialNotes` | Field-level denial audited, field omitted |
| Cross-tenant count | Search returns counts/facets | Never leak T2 data via counts; log scoped properly |
| Revoked grant | Cached old permit, grant removed | Cached allow unusable post-revocation |
| Cached deny | New policy granted access, cache still denies | Audit notes cache source/version; investigate staleness |
| No matching policy | No policy for new action | `DENY_BY_DEFAULT_NO_MATCHING_POLICY` |
| PDP returns DENY | Standard middleware | Business handler never executed |
| PDP returns INDETERMINATE | PIP timeout | Block and log evaluation failure; never fabricate "missing role" |
| PIP membership failure | DB/service error | Fail closed, audit dependency reason if available |
| Audit sink fails on DENY | PDP returned DENY | Never permit; delivery status not falsely marked DURABLE |
| Mandatory audit fails | High-risk workflow requiring durability | Do not commit; clear audit gap/health state |
| Best-effort audit fails | Low-risk denied read per policy | Never permit; log metric/gap, never claim full audit |
| Audit sink error then fallback | Error handler | Never have `catch { return true; }` |
| Denial audit inside rollback | Audit insert inside rolled-back transaction | Test catches lost event; use independent channel |
| Committed effect needing audit | Business commit with outbox | Outbox event and business state commit together |
| Business DB rollback | Business update fails | No false "COMMITTED" event |
| 403 response after side effect | Handler missing `return` | Test detects DB/job changed anyway and fails |
| Permission changes before commit | PDP permit then role revoked | Commit guard blocks; proper conflict/revocation audit |
| 404-masked status | Out-of-scope private object | Public response leaks no existence/owner/policy |
| 403 with raw reason | "requires admin role on tenant T2" | Public response sanitization test fails |
| Stack trace in error response | SQL/PIP exception | Zero stack, queries, or tenant IDs leaked |
| Authorization header logged | Request logger middleware | Redaction; token absent from audits/traces |
| Raw cookie or CSRF | Cookie-authenticated API | Never log session/CSRF secrets |
| Raw request body logged | Body contains PII or accounts | Audit logs only allowlisted metadata |
| Signed URL in query | Failed export download request | Never log URL containing signature |
| Malformed user agent | Oversized string/control chars | Normalize/truncate/escape; never break logs |
| X-Request-Id injection | Client sends newlines/JSON escapes | Server trusts its own ID, no line injection |
| Invalid JWT sub | `sub=admin` in bad-signature token | Never log verified subject as admin |
| Pseudonymization | Email/subject refs in logs | Avoid weak guessable hashes when policy requires |
| Duplicate audit event | Broker delivery retry | Dedupe by event ID without losing valid decisions |
| Two decisions in one request | Independent role and field checks | Distinct decision IDs, shared request ID |
| One decision across three services | Relayed same decision | Avoid inadvertently counting as three attacks |
| GraphQL denied field | HTTP 200, field null/error | Audit per-field denial despite 200 status |
| GraphQL nested query | Resolver missing PEP | Integration test catches bypass |
| All-or-nothing batch | One unauthorized ID | Zero rows deleted; properly aggregated audit |
| Partial batch | Some permitted, some DENIED | Per-item decisions and side effects accurately reflected |
| Export job permission revoked | Worker runs post-revocation | Worker DENIES; no file created |
| Export artifact download denied | User lost download permission | Audit download denial separately, leak no URL |
| Unauthorized WebSocket subscribe | Valid session, cross-tenant topic | Subscription DENIED; zero data streamed |
| Forged actor in queue | Self-claimed `actorId=Lan` message | Never treated as verified actor |
| Impersonation without grant | Support calls on user's behalf | DENY, audit support actor and invalid delegation |
| Out-of-scope break-glass | Platform operator lacks ticket | DENY, no bypass; safe ticket reference audited |
| Rate limit | Caller floods 403/404 | Throttled per policy; audit pipeline stays healthy |
| Denial storm | Millions of unique request IDs | Bounded queues/cardinality/metrics |
| Mandatory event sampled | Policy requires every event | Test catches completeness gap |
| Audit gap during outage | Sink unavailable | Alert gap, never claim event is durable |
| Audit store permissions | T1 tenant auditor reads T2 events | Denied separately at audit API |
| Audit store update/delete | Runtime writer attempts to edit events | Privileges block it per contract |
| Audit hash chain tampered | Attacker recomputes hashes | External anchor detects tampering |
| Alert false positive | Policy release spikes 403s | Triaged by version/deployment, no auto-unlock |
| Audit timestamps | Two services with clock skew | Record both occurredAt/ingestedAt and bound ordering inference |
| Sensitive role details | Logs accidentally dump full ACLs | Field allowlists and reader scopes block it |
| Trace sampling | High-risk denial lost to trace drop | Audits decoupled from sampled tracing |
| Monitoring release | Unmapped new reason | Schema versioning/backward compatibility and alerts |
| Side-effect test | API returns DENY, DB unchanged yet queue enqueued | Test detects and fails |

**Core point:** tests must traverse **HTTP/RPC boundaries**, **PEP/PDP/PIP**, **databases/queues/outboxes**, **audit writers/consumers**, and **SIEM/dashboards** if present. Asserting only `status === 403` or `logger.calledOnce` is far too weak.

### 13.1. Unit Test for Decision Classification

```ts
// Test-runner pseudocode, not a standalone runnable file.
const actor = fakeVerifiedActor({
  subjectId: "usr_lan",
  clientId: "web_portal",
});
const scope = fakeAuthzScope(actor, {
  action: "document:read",
  tenantId: "T1",
  documentId: "D42",
});
const deniedDecision = {
  effect: "DENY" as const,
  decisionId: "dec_100",
  policyId: "documents-read",
  policyVersion: "v8",
  reasonCode: "OBJECT_PERMISSION_MISSING" as const,
};

const event = makeDeniedAuditEvent({
  decision: deniedDecision,
  scope,
  requestId: "req_1",
  eventId: "evt_1",
  occurredAt: "2026-11-28T12:00:00.000Z",
  responseStatus: 404,
});

expect(event.decisionEffect).toBe("DENY");
expect(event.reasonCode).toBe("OBJECT_PERMISSION_MISSING");
expect(event.enforcement).toBe("BLOCKED_BEFORE_READ");
expect(JSON.stringify(event)).not.toContain("Bearer ");
expect(JSON.stringify(event)).not.toContain("sessionCookie");
```

`fakeVerifiedActor`/`fakeAuthzScope` are test fixtures; never accept "verified" values from request bodies outside tests. Add negative tests ensuring **no `DeniedAuditEvent` is created** from `INDETERMINATE` or unauthenticated tokens.

### 13.2. Integration Test for Zero Side Effects After DENY

```ts
// Connects real test API, DB, audit store, and queue.
const beforeDoc = await adminTestFixture.readDocument("D42");
const beforeJobs = await jobQueueTestFixture.count();
const beforeAudit = await auditTestFixture.count();

const response = await apiAs("usr_an").delete(
  "/tenants/T1/documents/D42"
);

expect([403, 404]).toContain(response.status);
expect(await adminTestFixture.readDocument("D42")).toEqual(beforeDoc);
expect(await jobQueueTestFixture.count()).toBe(beforeJobs);

const newEvents = await auditTestFixture.findAfter(beforeAudit);
expect(newEvents).toContainEqual(
  expect.objectContaining({
    action: "document:delete",
    decisionEffect: "DENY",
    enforcement: "BLOCKED_BEFORE_EFFECT",
  })
);
```

This is pseudocode. With async audits, tests must **wait for durable ack or poll with a bounded timeout** before asserting; never use arbitrary sleeps or assume instant indexing. Test DB admin credentials are solely for inspecting state, never used by the production API.

### 13.3. Testing PIP/PDP Outage

```ts
await pipFixture.makeUnavailable();
const before = await adminTestFixture.readDocument("D42");

const response = await apiAs("usr_an").patch(
  "/tenants/T1/documents/D42",
  { title: "Forbidden fallback test" }
);

expect([403, 503]).toContain(response.status);
expect(await adminTestFixture.readDocument("D42")).toEqual(before);
expect(await auditTestFixture.hasSafePolicyFailure()).toBe(true);
```

Here `403` vs. `503` depends on the API contract, yet **no PERMIT fallback path exists**. When auditing is mandatory and the audit sink also fails, assertions must reflect the **audit gap** rather than expecting an unpersistable event.

### 13.4. Testing Public Masking and Cross-Tenant Isolation

```text
Case A: D99 belongs to T2; Lan belongs only to T1.
  GET /tenants/T1/documents/D99 -> generic 404.

Case B: D100 does not exist in any tenant.
  GET /tenants/T1/documents/D100 -> generic 404.

Assert:
  No body/header distinguishes owner, tenant, or ACL.
  No unauthorized document fields returned.
  Internal audit does not mislabel requested tenant as verified tenant.
```

Making two code paths match timing identically is hard; review meaningful leak sources and avoid privileged lookups on public paths. Never run bypass queries "to make audits more detailed" if those queries risk leaking data.

### 13.5. Testing Audit Storage and Read Permissions

A thorough test creates three identities:

- Runtime audit writer holding only insert/append privileges per schema.
- Security analyst authorized to view relevant incident events.
- Tenant auditor for T1 authorized to view only verified T1 events and permitted fields.

Verify `UPDATE/DELETE/TRUNCATE` under the writer are blocked, the tenant auditor cannot see T2, the retention worker purges only per policy, and hash chains (if used) detect tampering. Run these tests under **real DB/service identities**, not mocked authorization.

## 14. Case Study Exercise: From a Denied Request to an Investigation Report

### 14.1. Context

A multi-tenant document management app has:

- **T1:** Lan is `viewer`, An is `editor`; private document `D42` belongs to An and is not shared with Lan.
- **T2:** Binh is `editor`, owning private document `D99`.
- The API checks authentication, tenant membership, RBAC, and object ACLs server-side; the database enforces RLS by tenant.
- The audit system has an append-only writer, durable queue, and role-protected dashboard.
- To prevent enumeration, the document read endpoint can return `404` when a resource is out of scope.

Events occur over time:

```text
12:00:00 Lan uses a valid session to GET T1/D42.
         Object ACL -> DENY.

12:00:05 Lan uses a valid session to GET T1/D99.
         D99 actually belongs to T2; scoped lookup returns no row.

12:01:00 A forged token with sub="platform_admin"
         calls DELETE T1/D42.
         Authentication -> REJECTED.

12:02:00 An uses a valid session to DELETE T1/D42,
         but document:delete permission has not been granted.
         PDP -> DENY.

12:03:00 An retries DELETE.
         PDP times out because membership PIP failed.
         PEP BLOCKED, audit sink also times out.

12:04:00 An old background export job of Lan runs.
         Export permission was revoked.
         Worker -> DENY, no file created.
```

### 14.2. Questions

1. Is event 12:00:00 an authentication failure or an authorization DENY? What should the API return?
2. For 12:00:05, may the response say "D99 is Binh's private document in T2"? How should audits distinguish requested vs. verified tenant?
3. At 12:01:00, may `verifiedSubjectRef="platform_admin"` be logged because the token payload held that claim?
4. At 12:02:00, when PDP DENIES, what must the service verify beyond HTTP status?
5. At 12:03:00, should PDP timeout record `MISSING_ROLE` or `PDP_UNAVAILABLE`? When the audit sink also fails, may deletion proceed?
6. If the product requires **durable auditing for every high-risk deny**, can 12:03:00 be claimed as successfully audited?
7. At 12:04:00, is the actor of the denied action Lan or the worker? What information must be stored for traceability?
8. If the security dashboard aggregates both the gateway and document service, how do you prevent double-counting one request?
9. May a T1 tenant auditor view raw events about D99/T2?
10. If REST returns 404 while a GraphQL nested resolver returns `null + errors` inside HTTP 200, should auditing be skipped because status is 200?

### 14.3. Solutions

| Q | Solution |
| --- | --- |
| 1 | **Authorization DENY** because Lan authenticated, yet lacks object ACL. Concise public response, potentially `404` per masking contract; audit `OBJECT_PERMISSION_MISSING` with verified actor and blocked enforcement |
| 2 | **Never** reveal actual owner/tenant to an out-of-scope caller. Audits can record requestedTenantRef T1 and normalized resourceRef; D99's verifiedTenantRef may be logged only if reading/verifying that metadata is permitted, never inferred from URL |
| 3 | **No.** The forged token's claims are unverified, so identity is `authenticated=false`, verified subject null; reason `AUTH_TOKEN_INVALID` |
| 4 | Prove **no rows deleted, no jobs enqueued, no notifications sent**. Record decision ID/policy version and actual blocked outcome |
| 5 | `PDP_UNAVAILABLE`/`INDETERMINATE`, never fabricate missing roles. PEP **fails closed**; audit sink errors **never grant access** either |
| 6 | **No.** Without durable ack/fallback, record the limitation/gap and alert once the channel recovers; never falsely claim persistence |
| 7 | **Authenticated executor** is the worker service; **original requester** is Lan if verified from a trusted job. Record job/event reference, tenant, action, revocation policy, and enforcement; never pretend the worker is using Lan's live session |
| 8 | Use correlation/request ID for the same operation, distinct decision IDs for each real check, event IDs, and stage/source; relay events can be deduped without collapsing distinct decisions |
| 9 | Not by default. View only events permitted by tenant scoping/field policies; a T1 caller guessing D99/T2 does not authorize viewing T2 audit data |
| 10 | **No.** Field-level decisions can DENY even on HTTP 200. Audit inside resolvers/services by action/field while maintaining correlation with the HTTP request |

### 14.4. Writing a Sample Audit Event

Fill in the missing fields for scenario 12:02:00:

```json
{
  "event": "authorization.decision",
  "requestId": "req_120200",
  "service": "documents-api",
  "verifiedSubjectRef": "usr_an",
  "action": "document:delete",
  "tenantRef": "T1",
  "resourceRef": "doc_ref_42",
  "decision": "DENY",
  "reasonCode": "ACTION_PERMISSION_MISSING",
  "enforcement": "BLOCKED_BEFORE_EFFECT",
  "responseStatus": 403,
  "policyVersion": "document-delete-v3"
}
```

This event is valid only when the **PDP returned DENY**, `policyVersion` matches what was actually evaluated, and the controller performed no delete. In production, add event ID, timestamp, trace, policy/decision references, and schema-required fields. Never copy raw bodies or session cookies.

### 14.5. Escalation: Document Deleted Before Writing Audit

Suppose in another incident, missing `return` caused code to delete D42 before calling the logger and still return `403`. Identify the failures:

- **Business enforcement:** `DENY` was not enforced; this is a **security incident**, not merely a "bad audit."
- **Auditing:** cannot log `BLOCKED_BEFORE_EFFECT`; must reconcile database/outbox and record what actually happened, including that the effect committed.
- **Remediation:** place the PEP gate ahead of operations, add conditional transaction/commit guards, add side-effect tests, and alert on `authz_enforcement_mismatch_total`.
- **Lost data:** recovery requires a separate authorized workflow; you cannot "undo it by editing the audit log."

## 15. Audit Denied Request Implementation Checklist

### 15.1. Design and Development

1. **Classify outcomes:** authentication reject, validation reject, PDP deny, indeterminate, commit conflict, and rate limit are distinct states.
2. **Canonical actions:** routes/services determine the action; never take actions from request bodies or untrusted headers.
3. **Trusted identity:** actor/client/represented subject come from verified authentication and delegation; invalid tokens yield no verified subject.
4. **Tenant/object context:** distinguish requested vs. verified tenant/resource; never run bypass queries just to enrich audits.
5. **Reason vocabulary:** use stable error codes, policy ID/version, and decision references; never use raw exceptions as primary reasons.
6. **Public masking:** 401/403/404 and bodies follow contract without leaking owners, policy internals, role graphs, or unauthorized existence.
7. **Zero side effects:** PEP blocks before read/write/enqueue/dispatch; recheck conditions at commit if permissions/state can change.
8. **All entry points:** REST, GraphQL, WebSockets, RPC, queue workers, search, exports, scheduled jobs, and admin routes are protected.

### 15.2. Audit Data and Storage Systems

9. **Structured schema:** standardized event ID, timestamp, request ID, source, actor/action/resource, decision, reason, enforcement, and response.
10. **Data minimization:** never log raw bearers/cookies, passwords, API keys, MFA codes, signed URLs, full request bodies, or private document fields.
11. **Log injection:** validate/truncate client metadata and use structured encoding, never concatenating raw user input.
12. **Durability contract:** define audit ack points, queues/outboxes/retries, duplicate semantics, and when best-effort applies.
13. **Rollback semantics:** never put denial audits inside a rolled-back transaction while claiming persistence; committed business events need transactional outboxes per policy.
14. **Audit failures:** never turn DENY/INDETERMINATE into PERMIT; surface delivery gaps/health and mandatory audit obligations.
15. **Least privilege:** audit writers cannot arbitrarily edit/delete; audit readers have tenant/field restrictions and clear retention.
16. **Tamper-evidence:** where required, use append-only/WORM/external anchors and completeness checks, without confusing hash chains with proof of truthful content.

### 15.3. Operations and Testing

17. **Correlation:** use server-generated request/decision/event IDs to link layers without double-counting decisions.
18. **Metrics and alerts:** track denies, indeterminates, audit sink failures, lag, and enforcement mismatches without raw IDs in metric labels.
19. **Log flooding:** bounded queues, rate limits, backpressure, and reviewed sampling/aggregation policies.
20. **Revocations/caches:** log actual policy version, cache source when applicable, and test stale permissions and commit consistency.
21. **Positive/negative tests:** authorized/unauthorized users, wrong tenant, invalid tokens, revoked ACLs, PIP/PDP timeouts, policy errors, partial batches, and GraphQL fields.
22. **Side-effect assertions:** denied requests do not mutate DBs, enqueue jobs, emit exports/payments/webhooks, or leak payloads.
23. **Audit integration tests:** durable sinks, retries, dedupe, rollbacks, log redaction, audit-dashboard read permissions, and audit outages.
24. **Periodic reviews:** whenever adding actions/policies/schemas/tenants or changing architecture, update event catalogs, retention, and test matrices.

### 15.4. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "HTTP 403 means nothing happened." | Must verify databases, queues, external side effects, and control flow |
| "PDP timeout is also missing permission." | It is an evaluation failure; PEP still blocks, yet reason differs |
| "Logging full request bodies helps investigations." | Spreads tokens/PII and enables log injection; log minimal metadata only |
| "Calling a log function means the audit persisted." | Must verify actual durable ack/transaction/outbox |
| "A denial audit in a rolled-back transaction survives." | If in the same rolled-back transaction, the event rolls back too |
| "Error responses should explain who owns the resource." | Creates BOLA/existence oracles and leaks tenants |
| "If an audit event has userId, userId is verified." | Only principals from trusted authentication are verified |
| "If the audit sink breaks, skip the check to keep running." | Audit failures never grant permission; fail closed |
| "GraphQL HTTP 200 means all fields were PERMIT." | Resolvers can deny individual fields or return partial responses |
| "A hash chain means nobody can tamper with logs." | Requires trust anchors and independent storage/privilege controls |

**Key Takeaways:**

- **Auditing denied requests provides security evidence of both a decision and a blocking action**, not merely the string "403 Forbidden."
- **Authentication rejects, authorization DENYs, indeterminates, and conflicts differ**; capture accurate reason codes, policy versions, and trace sources.
- **Actor, action, resource, tenant, and context** must be normalized from trusted sources; never log unverified claims as authenticated identities.
- **Minimal public responses, controlled internal audits:** never disclose object existence, detailed permissions, PII, bearer tokens, or private fields.
- **PDP decisions and enforcement outcomes are independent.** A DENY request must not read/write/enqueue/dispatch out of scope, and audits must reflect true side effects.
- **Write audits with explicit durability and failure contracts:** avoid rollbacks wiping out denial events, use outboxes for commit events, and handle sink timeouts without opening permissions.
- **Reconciliation, monitoring, access restrictions, and bypass-path testing** distinguish attacks, policy bugs, dependency outages, and audit failures.

**Conclusion:** A trustworthy authorization system must be able to answer **why a request was blocked, what made the decision, which policy/context applied, whether the request was actually stopped prior to side effects, and at what guarantee level the audit evidence was persisted**. When permissions cannot be verified, the system must **deny by default / fail closed**; when audit persistence cannot be confirmed, it must **honestly report the limitation and handle the gap**, never fabricating success.

# Log deny decision: recording access denial decisions for auditing and investigation

An API returns **403 Forbidden** when a member lacks permission to delete a document. If the system only logs `HTTP 403 /documents/123`, operators struggle to answer: who made the call, which tenant they belonged to, what action was denied, which policy made the decision, and whether this was an accidental click or a sequence of privilege-escalation probes. Conversely, logging the entire request, access token, and document data turns the logging system itself into a data leak vector.

**Log deny decision** is the structured recording of an **authorization denial decision (DENY)** at the server point that actually enforces policy. The record needs enough data for traceability and testing, while protecting identities, secrets, tenant data, and the existence of sensitive resources.

This lesson belongs to the **Logging** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. We apply subject–action–resource–context, RBAC, ABAC, object-level permissions, and tenant boundaries to design logs that support permission enforcement, auditing, and detection of flaws such as IDOR/BOLA.

## 1. What is a deny decision?

An authorization decision is evaluated across four components:

| Component | Meaning | Example |
|---|---|---|
| **Subject** | Authenticated principal requesting access | `user-42`, `service-reporting` |
| **Action** | Operation actually attempted | `document.read`, `document.delete` |
| **Resource** | Target object acted upon | `document-137`, owned by `tenant-A` |
| **Context** | Contextual state affecting policy | Active membership, role, document state, time |

Example policy:

- A user must be an **active member** of the tenant containing the document.
- The `reader` role may only read accessible documents.
- `editor` may edit drafts they own.
- `admin` may delete unlocked documents within the tenant.
- If qualifying conditions are missing, **deny by default**.

When `reader` calls `DELETE /tenants/A/documents/137`, the Policy Enforcement Point (**PEP**) should block the command and record an event for the `DENY` decision. The log explains *the access control decision* that occurred; there is no need to embed the full document or login credentials.

**Distinguish three critical cases:**

| Case | Internal classification | Typical API response | Logging implication |
|---|---|---|---|
| No valid Bearer token | `authentication.failed` | **401** with appropriate `WWW-Authenticate` | No trustworthy authenticated subject yet; do not label as an authorization `DENY` |
| Valid token, policy forbids the action | `authorization.decision` with `effect=DENY` | **403**, sometimes **404** | Authorization decision based on subject, action, resource, and context |
| Policy engine/database cannot evaluate safely | `authorization.evaluation_error` and denied enforcement outcome | **403/404/503** per security contract | **Fail closed**; distinguish infrastructure errors from missing roles |

A single request may generate multiple related events, such as `authentication.failed` and a request summary, but do not count an authentication failure as a successfully evaluated policy decision. For policy errors, the **blocked enforcement state** may deny access, yet the cause must clearly state `EVALUATION_ERROR`, not falsely report `ROLE_MISSING`.

## 2. Where in the execution flow should you log?

Log at the server point **that can confirm the enforcement result**. The Policy Decision Point (**PDP**) makes the allow/deny judgment; the PEP forces the request to obey that judgment.

~~~mermaid
flowchart TD
    A[Request reaches API] --> B[Authentication]
    B -->|Invalid credentials| C[401 + authentication.failed]
    B -->|Authenticated| D[PEP identifies action and resource]
    D --> E[PDP evaluates RBAC / ABAC / tenant]
    E -->|ALLOW| F[Proceed with business logic]
    E -->|DENY| G[PEP blocks operation]
    E -->|Cannot evaluate| H[PEP fails closed]
    G --> I[Record authorization.decision]
    H --> J[Record authorization.evaluation_error]
    I --> K[403 or 404 per policy]
    J --> L[Safe error response]
~~~

In a microservices architecture, the gateway may check authentication and coarse functional permissions, while the service or repository must still verify **object-level and tenant-level** permissions. You need visibility into the final decision point; logging only "user authenticated" at the gateway misses IDOR/BOLA inside the service.

Two common organizational patterns:

1. **PEP logs the primary event:** the PEP knows which request was actually blocked and can record `httpStatus`, endpoint, `decisionId`, and `requestId`. The PDP returns `effect`, `reasonCode`, and `policyId` / `policyVersion`.
2. **PDP logs detailed evaluation, PEP logs enforcement outcome:** both share the same `decisionId` / `traceId` and use distinct `eventType` values so they are not double-counted as two independent denials.

With a SQL statement like `UPDATE ... WHERE tenant_id = ... AND owner_id = ...`, updating 0 rows may mean the resource does not exist, permissions are lacking, or the state changed. **Do not definitively infer `TENANT_MISMATCH` from `rowCount=0` alone.** Log `RESOURCE_NOT_VISIBLE_OR_NOT_FOUND` or a neutral code when evidence is insufficient; never issue an unauthorized extra query just to make the log message more specific.

### Decision vs. HTTP status

A **404** response may conceal the existence of a resource belonging to another tenant, yet restricted-access auditing still needs to know the internal `DENY` result if policy actually determined it. Conversely, a 404 due to a nonexistent resource is **not automatically a deny decision**.

List/search operations typically filter out unreadable rows directly in SQL. You do not need to log a `DENY` event for **every excluded row**; high volume creates noise and may even assist probing of restricted data. You can log a `list.read` event for the endpoint decision, along with the count of permitted results and safe aggregate metrics. Log object-level denials only when a specific denial decision requires auditing.

## 3. Designing a structured deny record

A stable event schema enables cross-service search, reconciliation, and anomaly detection. Example:

~~~json
{
  "schemaVersion": "1",
  "eventType": "authorization.decision",
  "eventId": "evt-9021",
  "timestamp": "2026-11-28T12:00:00.000Z",
  "requestId": "req-8ac4",
  "traceId": "trace-55d2",
  "decisionId": "dec-fba2",
  "service": "document-api",
  "enforcementPoint": "document.delete",
  "subject": {
    "type": "user",
    "id": "user-42"
  },
  "tenantId": "tenant-A",
  "action": "document.delete",
  "resource": {
    "type": "document",
    "id": "document-137"
  },
  "effect": "DENY",
  "reasonCode": "ROLE_INSUFFICIENT",
  "policyId": "tenant-document-policy",
  "policyVersion": "2026-11-28.1",
  "httpStatus": 403,
  "result": "blocked"
}
~~~

The IDs and timestamps above are illustrative only. Production schemas should choose appropriate ID formats and apply protections matching sensitivity.

| Field group | Implementation hint | Why it is needed |
|---|---|---|
| **Event identity** | `eventId`, UTC `timestamp`, `schemaVersion` | Deduplication, ordering, and parser evolution |
| **Correlation** | `requestId`, `traceId`, `decisionId` | Correlate API gateway, service, PDP, and audit |
| **Actor** | Verified `subject.type`, `subject.id` | Analyze denials per user/service |
| **Tenant** | Verified tenant or loggable tenant context | Detect cross-tenant attempts; scope log read access |
| **Operation** | `action`, `resource.type`, ID or surrogate identifier | Trace object-level authorization |
| **Policy** | `effect=DENY`, `reasonCode`, `policyId`, `policyVersion` | Know which policy was enforced |
| **Enforcement** | `service`, `enforcementPoint`, `result=blocked`, `httpStatus` | Reconcile decisions against API outcomes |
| **Optional context** | Authentication assurance level, verified role, request category | Record only when needed and properly classified |

**Not every field is always present.** For unauthenticated requests, there is no trustworthy `subject.id`. For object IDs in another tenant, the **ID itself** may be sensitive; depending on the system, log an HMAC/tokenized ID or omit the ID in broadly accessible logs while keeping details in a restricted audit store.

Do not populate `tenantId` directly from the URL and present it as a verified tenant. If you need to preserve the client-requested value, store a separate `requestedTenantId` labeled **untrusted** and restrict log read access. A `verifiedTenantId` field should appear only after the server has verified membership/context.

## 4. Reason codes: sufficient for investigation, never for public messages

Define reason codes that are **finite, consistent, and independent of prose wording**:

| `reasonCode` | When to use | Precondition before asserting |
|---|---|---|
| `ROLE_INSUFFICIENT` | Role lacks permission for the action | Server looked up current, trustworthy roles |
| `TENANT_ACCESS_DENIED` | No access in the requested tenant | Tenant boundary/membership checked |
| `OWNERSHIP_REQUIRED` | Only the object owner may perform this | Owner verified from trusted source |
| `RESOURCE_STATE_RESTRICTED` | Resource state prohibits the action | Policy read valid state |
| `POLICY_DEFAULT_DENY` | No rule grants permission | PDP returned default deny |
| `RESOURCE_NOT_VISIBLE_OR_NOT_FOUND` | Scoped query returned zero rows | Do not assert resource existence |
| `EVALUATION_ERROR` | Missing dependency/data needed to decide | Record evaluation error separately; still block execution |

Do not use `authentication.required` as an authorization reason when the PDP was never called. Likewise, do not assign `ROLE_INSUFFICIENT` when the actual condition is a policy engine failure: misclassification misleads investigations and alerts.

**Separate logs from responses:** the client may receive only:

~~~http
HTTP/1.1 404 Not Found
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "Resource not found."
}
~~~

A restricted audit store can save the true reason **once determined**. Never put `policyId`, private group lists, another user's role, owner ID, or unauthorized tenant into the HTTP body. For support inquiries, returning a public `requestId` is enough for authorized staff to locate the event.

## 5. TypeScript example: logging deny at the enforcement point

Assume the document API has authenticated the caller. The service calls the PDP to decide `document.delete`; `actor` comes from authentication middleware, and document attributes come from a controlled repository. The following is **illustrative code** for PEP responsibilities; interfaces are implemented by the application.

~~~typescript
type Principal = { id: string; type: "user" | "service" };

type RequestContext = {
  actor: Principal;           // Created only after successful authentication
  verifiedTenantId: string;   // Server-verified tenant context
  requestId: string;          // Generated by trusted gateway/middleware
  traceId?: string;
};

type PolicyDecision =
  | { effect: "ALLOW"; policyId: string; policyVersion: string }
  | {
      effect: "DENY";
      reasonCode: string;
      policyId: string;
      policyVersion: string;
      maskAsNotFound: boolean;
    };

interface PolicyEngine {
  decide(input: {
    decisionId: string;
    actor: Principal;
    tenantId: string;
    action: "document.delete";
    resourceId: string;
  }): Promise<PolicyDecision>;
}

interface SecurityAudit {
  write(event: Record<string, unknown>): Promise<void>;
}

class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly publicCode: string
  ) {
    super(publicCode);
  }
}

async function authorizeDocumentDelete(
  ctx: RequestContext,
  documentId: string,
  policy: PolicyEngine,
  audit: SecurityAudit
): Promise<void> {
  const decisionId = createSecureEventId();
  let decision: PolicyDecision;
  let evaluationError = false;

  try {
    decision = await policy.decide({
      decisionId,
      actor: ctx.actor,
      tenantId: ctx.verifiedTenantId,
      action: "document.delete",
      resourceId: documentId
    });
  } catch {
    // Never grant access when the policy engine is unavailable.
    evaluationError = true;
    decision = {
      effect: "DENY",
      reasonCode: "EVALUATION_ERROR",
      policyId: "document-policy",
      policyVersion: "unknown",
      maskAsNotFound: true
    };
  }

  if (decision.effect === "ALLOW") return;

  const status = decision.maskAsNotFound ? 404 : 403;
  const event = {
    schemaVersion: "1",
    eventType: evaluationError
      ? "authorization.evaluation_error"
      : "authorization.decision",
    eventId: createSecureEventId(),
    decisionId,
    timestamp: new Date().toISOString(),
    requestId: ctx.requestId,
    traceId: ctx.traceId,
    subject: { type: ctx.actor.type, id: ctx.actor.id },
    verifiedTenantId: ctx.verifiedTenantId,
    action: "document.delete",
    resource: { type: "document", id: sanitizeOpaqueId(documentId) },
    effect: "DENY",
    reasonCode: decision.reasonCode,
    policyId: decision.policyId,
    policyVersion: decision.policyVersion,
    httpStatus: status,
    result: "blocked"
  };

  try {
    await audit.write(event);
  } catch {
    // Report failure via independent monitoring channel; never ALLOW.
    metrics.increment("security_audit_write_failed");
    // For operations requiring mandatory durable audit, design fail-closed
    // behavior and a fallback durable path rather than ignoring the failure.
  }

  throw new ApiError(
    status,
    status === 404 ? "NOT_FOUND" : "ACCESS_DENIED"
  );
}
~~~

In this example, `createSecureEventId`, `sanitizeOpaqueId`, and `metrics` are hypothetical helpers. `sanitizeOpaqueId` must validate format/length or tokenize identifiers—**never** copy arbitrary client strings verbatim. `audit.write` should use a JSON serializer and a controlled transport rather than string concatenation.

A production implementation needs these additional constraints:

1. **Do not grant access on log errors:** the exception handler for `audit.write` must never turn `DENY` into `ALLOW`.
2. **Do not misclassify errors:** PDP failures are logged as `authorization.evaluation_error`, not disguised as missing roles.
3. **Log at the enforcement point:** if the decision was `ALLOW` but the database write fails due to DB-level permissions/tenant scope, record the actual execution outcome; do not falsely log `ALLOW executed`.
4. **Re-check when necessary:** authorization checks before writes must coordinate with transactions, SQL constraints, or locks/versions to prevent concurrent state changes (TOCTOU).
5. **Do not leak resource existence:** when returning 404 per policy, send only safe data to the client; detailed logs must have separate access control.

This example focuses on **deciding and logging DENY**. For workflows with legal or business requirements for **durable auditing**, you cannot simply `catch` and continue normally: you must design a guaranteed write path, monitor dropped events, and define a policy for audit store unavailability.

## 6. Keeping logs useful without leaking secrets

Security logs often have different readers, search tools, storage environments, and lifecycles than business databases. Treat logs as **controlled sensitive data**.

| Do not log directly | Reason | Appropriate alternative |
|---|---|---|
| `Authorization` header, access/refresh tokens, cookies, OTPs | Can be replayed to hijack sessions | Log only credential scheme or normalized error code |
| Passwords, API keys, private keys, step-up secrets | Exposes authentication capability | Log only authentication status and assurance level if needed |
| Full request bodies or document responses | Personal/business data gets replicated into logs | `action`, resource type, protected ID, reason code |
| Raw SQL, connection strings, or ORM dumps | Contains tokens, data predicates, and secret values | Stable operation/query template name |
| Roles/groups/owners of unauthorized objects in responses | Indirect information disclosure | Generic public reason code |
| Unnormalized and unbounded IP/User-Agent | PII, log injection, unbounded length | Filter/normalize, protect per policy, and minimize |

**Pay special attention to log injection:** fields like `documentId`, URL, User-Agent, username, and filename may contain newlines or strings formatted to impersonate another log entry. Use escaped JSON formatting, schema validation, length limits, and never concatenate untrusted fields into free-form log messages.

Do not assume "hashing every ID" is harmless. Unkeyed hashes over small domains are easily brute-forced; if correlation is needed without storing real IDs, use **keyed HMAC/tokenization with managed keys** and proper rotation policies. Apply only when needed and assess re-identification risk.

Restrict event read access by **role and tenant**. An admin of tenant A must not automatically read audit events containing tenant B resource IDs. Consider separating security audit stores from operational logs, encrypting in transit/at rest, enforcing retention, masking on export, and deleting per applicable legal policy.

## 7. When are synchronous writes and durability guarantees required?

DENY decisions can occur at high rates, especially during ID-scanning bot activity. If every request synchronously waits on a remote log store, logging bottlenecks can degrade the service. Yet purely best-effort logging risks losing critical events during outages.

Common patterns:

| Pattern | Advantages | Limitations / mitigations |
|---|---|---|
| Write JSON events to service stdout | Easy collector agent integration | Can be lost before agent ships; not inherently durable |
| Bounded internal queue | Decouples API latency from log output | Overload or crash can drop events; measure drop rate |
| Durable broker / security event pipeline | Supports retries and controlled consumption | Requires deduplication, backlog monitoring, outage handling |
| Dedicated append-only audit store | Easy history preservation, edit/delete control | Higher operational cost and complexity |
| Transactional outbox for data mutations | Commits business change and event in one DB transaction | Consumers may receive duplicates; must be idempotent |

For a **denied** request, the server usually writes no business mutation, yet may still require an independent audit event. For **permitted** high-risk actions requiring transactional auditability, write the event/outbox entry alongside the main update in a single transaction.

**Never let logging become a reason to grant access.** If logging fails and the system mandates durable auditing for critical operations, design fail-closed policies or an approved durable fallback before launch. For denied requests, keep blocking access even when logging fails, while emitting metrics and alerts on the audit gap.

Operational properties to observe: ingested events, failed deliveries, pipeline latency, drop rate, retry count, backlog age, and queryability for investigations. Trustworthy server timestamps and `decisionId` help correlate events across services with different latencies.

## 8. Anomaly detection from deny logs

Structured logs help detect common patterns:

- **One actor querying many unfamiliar resourceIds in a short window:** possible IDOR/BOLA probing; correlate signals rather than automatically concluding an attack.
- **One actor repeatedly denied across multiple tenants:** possible cross-tenant access attempts, misconfigured client, or privilege probing.
- **Spike in `ROLE_INSUFFICIENT` after deployment:** a new policy may be misapplied to legitimate users.
- **Increase in `EVALUATION_ERROR`:** policy engine outage, membership store issue, or DB connectivity problem.
- **`effect=DENY` paired with a successful API response:** potential PEP enforcement failure or mislabeled log; investigate with high priority.
- **Spike in `authentication.failed` or expired tokens:** review authentication config, refresh logic, and anomalous behavior.

Distinguish **risk-based alerting** from **accurate audit retention**. You may sample debug logs or rate-limit repetitive telemetry to protect storage, but never silently sample away events required by audit regulations. For events requiring deduplication, use `eventId` / `decisionId` at the consumer without losing visibility into actual request counts.

Do not place high-cardinality values like `resourceId` or `actorId` into Prometheus metric labels or dynamic metric names; that causes cardinality explosions. Use low-cardinality labels such as `action`, `service`, `reasonCategory`, and `status`, keeping detailed IDs in secured security logs.

## 9. Common implementation mistakes and how to avoid them

| Common mistake | Consequence | Fix |
|---|---|---|
| Logging only `403` and URL | Unknown actor, action, or policy | Log events with subject, action, resource type, reason, policy/version |
| Logging role sent by client in request body | Corrupted audit, aids spoofing | Log only server-verified attributes |
| Logging raw tokens and payloads | Logs become a secret store | Schema allowlist; exclude secrets and sensitive data |
| Returning "document B exists in another tenant" in body | Leaks resource existence | Mask with 404 where appropriate; keep details in protected audit |
| Logging `TENANT_MISMATCH` when scoped SELECT returns 0 rows | Asserts an unproven fact | Use neutral reason; never bypass scope to verify |
| Both PDP and PEP log deny without `decisionId` | Double-counting, false alerts | Correlate/define eventType and source of truth |
| Logging only at the API gateway | Misses denials in services, repositories, or background jobs | Instrument the PEPs actually protecting the action |
| Falling back to `ALLOW` on policy engine error | Privilege bypass during dependency outage | Fail closed; log evaluation error separately |
| Logger exception crashes request handling uncontrolled | DoS or loss of observability | Circuit breaker/queue and explicit audit failure policy |
| Swallowing logger exceptions without metrics | Silent audit loss | Track write failures, drops, backlog, and alert |
| Free-form string concatenation in text logs | Log injection, breaks parsers | JSON serializer, escaping, length limits |
| Shared log store open to all tenants | Cross-tenant data leak via observability tools | Enforce role/tenant/purpose-based log access control |

## 10. Test matrix: log deny decision

Set up at least two tenants (A and B), users with reader/editor/admin roles, tenant-public and private documents, a nonexistent document, and a way to induce policy engine errors. Verify **both HTTP responses and log events**, not just the return value of `policy.evaluate`.

| Scenario | Expected HTTP / execution behavior | Expected event |
|---|---|---|
| Missing credentials | 401; access denied | `authentication.failed`, no fabricated principal |
| Invalid token signature | 401 | `authentication.failed`, no raw token logged |
| Reader A tries to delete document A | 403; not deleted | DENY, action `document.delete`, reason `ROLE_INSUFFICIENT` |
| Editor A edits an unowned draft | 403 or 404 per policy | DENY, reason `OWNERSHIP_REQUIRED` if owner verified |
| Admin A accesses private document in B | 404 per resource-concealment policy | Access blocked; detailed reason only with safe evidence |
| User whose membership in A was revoked | 403 or 404 | DENY reflecting current membership, not stale role cache |
| Completely nonexistent Document ID | 404 | Not found or neutral reason; no fabricated cross-tenant deny |
| PDP timeout | Safely denied; not executed | `authorization.evaluation_error`, `EVALUATION_ERROR` |
| Policy returns DENY while client alters status/role in body | Still blocked | Event uses server principal and policy, not client-claimed role |
| Log collector unavailable | Denied request remains blocked | Audit write failure / backlog reported via monitoring channel |
| Two PEPs log events for one decision | Does not alter grant outcome | `decisionId` and eventType distinguish/deduplicate them |
| URL, ID, or User-Agent contains newlines | No log injection | JSON escaping, schema validation, bounded data |
| API returns 404 to hide cross-tenant resource | Body contains no owner/tenant B | Detailed event exists only in authorized log store |

Beyond functional tests, run integration tests against the actual log collector or a test sink:

1. **Schema:** field names, types, timestamps, `eventId`, `decisionId`, `reasonCode`, and `policyVersion` are consistent across services.
2. **Correlation:** locate denied requests by `requestId` and trace without exposing data from other tenants.
3. **Data minimization:** no secrets, tokens, cookies, OTPs, or confidential request bodies appear in logs, errors, traces, or retry queues.
4. **Race/concurrency:** revoking a role mid-request does not cause events to falsely claim an enforced decision.
5. **Log store security:** only authorized roles read detailed events; tenant A admins cannot view B's confidential data.
6. **Durability:** test collector shutdown, full queues, service restarts, retries, and duplicate deliveries; verify chosen loss/dedup guarantees.
7. **Event-to-execution reconciliation:** no sequence exists where PEP logged `effect=DENY` for an operation yet the data mutation succeeded.

## 11. Pre-production checklist

- [ ] Clearly define `authentication.failed`, `authorization.decision=DENY`, and `authorization.evaluation_error`.
- [ ] Log at the PEP that actually blocks the action, linked to the PDP via `decisionId` / `requestId`.
- [ ] Use only **verified** subject, tenant, role, policy, and resource metadata; isolate untrusted inputs if truly needed.
- [ ] Use a JSON schema, stable reason codes, policy/version, UTC timestamps, and execution outcome codes.
- [ ] Never log secrets; bound and escape client-controllable fields; restrict log read access.
- [ ] Client-facing 403/404 responses reveal neither policy conditions nor resource existence.
- [ ] Policy evaluation errors fail closed; audit write failures never turn DENY into ALLOW.
- [ ] Define retention, event durability, event-loss metrics, and anomaly alerts.
- [ ] Thoroughly test API, repository, background job, cross-tenant, and concurrent flows.

### Self-check

1. Should a request receiving 401 due to an expired token be logged as `authorization.decision=DENY`? Why or why not?
2. When a tenant-scoped query returns 0 rows, is there sufficient basis to log `TENANT_MISMATCH`?
3. An API returns 404 instead of 403 to conceal document existence; how should internal logs handle this so investigations still work without leaking the document?
4. If the policy engine times out, what is the difference between `POLICY_DEFAULT_DENY` and `EVALUATION_ERROR`?
5. Why must a logger or audit pipeline failure never turn a denied request into an allowed one? When is durability stronger than best-effort required?
6. When one request produces two events from the gateway and a service, how should they be linked so they are not misread as two separate denials?

**Conclusion:** Logging deny decisions is valuable when it tells you **which decision was enforced, for which subject–action–resource–context, under which policy**, without creating a new data leak channel. Log data must be trustworthy enough to support auditing and access-control flaw detection, and logging must stay consistent with server-side access blocking.

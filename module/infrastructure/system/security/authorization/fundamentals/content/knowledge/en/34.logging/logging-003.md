# Log actor: recording the right acting subject in authorization

## Lesson objectives

In the **Logging** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson focuses on answering **"Who actually initiated or performed this action?"** when writing security logs. This is foundational for explaining authorization decisions by **subject, action, resource, and context**, especially across RBAC, ABAC, object-level permissions, tenant isolation, and multi-service calls.

After this lesson, you will be able to:

- Identify the trustworthy **actor** in direct requests, service-to-service calls, background tasks, and delegation or impersonation scenarios.
- Distinguish the actor from the represented user (*effective subject*), the calling service, the resource owner, and a prior job initiator.
- Design structured actor log fields sufficient to trace **ALLOW/DENY** decisions without over-recording sensitive data.
- Log the actor at the actual server-side authorization enforcement point; prevent identity spoofing via headers, payloads, or logs.
- Test the accuracy, completeness, and safety of actor logs across flows involving tenants, delegation, background jobs, and authentication failures.

## 1. Who is the actor and why log it?

Suppose a system exposes the API:

```http
PATCH /tenants/tenant-a/invoices/INV-42
Authorization: Bearer <access-token>
```

A log entry like `"update invoice failed"` does not say who sent the request. `"userId=alice"` looks more specific, yet remains insufficient: did Alice call the API directly, or is a support agent acting on Alice's behalf? Did a background service act under its own authority? And was the action **allowed**, **denied**, or **did it actually modify data**?

In this lesson, the **actor** is defined as **the authenticated principal responsible for initiating the action being recorded**. An actor may be a human user, a service account, or an automated workload. When delegation is involved, log the actor alongside related identities to avoid misattributing actions to the represented user.

An authorization event can be modeled as:

```text
authorization_event = {
  actor,             // Who actually initiated the action?
  effective_subject, // Whose permissions are being evaluated?
  caller_service,    // Which service directly called the enforcement point?
  action,            // What action?
  resource,          // Which resource?
  context,           // What tenant and trusted context?
  decision           // ALLOW, DENY, or indeterminate
}
```

Successful login only verifies identity at an appropriate assurance level; **it does not mean the actor is authorized to perform the action**. Logs must reflect the server's authorization check result rather than treating a valid token as proof of permission.

## 2. Distinguishing easily confused identities

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Actor** | Who initiated the action under evaluation? | Alice requests a report export; or `scheduler-worker` runs reconciliation |
| **Effective subject** | Whose permissions is policy checking? | Alice; or customer Bob when an authorized admin acts on Bob's behalf |
| **Caller service / workload** | Which component directly sent the call? | `report-service` calls `invoice-service` |
| **Initiated by** | Who created the task processed later? | Alice creates a job at 09:00, `export-worker` executes at 09:10 |
| **Resource owner** | Who owns the target data? | Bob owns invoice `INV-42` |
| **Target user** | Whose account is being modified? | Admin locks Bob's account |

**Resource owners and target users are not actors merely because they appear on the resource.** For instance, when an admin locks Bob's account, the actor is the admin, while Bob is the target subject.

In many systems, `subject` is used generically for the user or service requesting access. To avoid ambiguity in logs, **define each field's meaning clearly** and apply it consistently across services. No single field name is mandatory across all platforms; accurate representation of relationships between identities is what matters.

### Four common scenarios

| Scenario | Actor to log | Additional identities to log |
| --- | --- | --- |
| Alice calls the API directly using her own permissions | `user:alice` | `effective_subject=user:alice`, tenant, action |
| Alice asks Report Service to read an invoice via Invoice Service | `user:alice` as original request actor | `caller_service=report-service`, `effective_subject=user:alice`, delegation context |
| Support agent Carol impersonates Bob using granted authority | `user:carol` | `effective_subject=user:bob`, impersonation mode, delegation session, business reason if required by policy |
| `settlement-worker` runs on schedule with no user | `service:settlement-worker` | `effective_subject=service:settlement-worker` or policy-defined system identity; job/run ID |

Do not default `actor=admin` for userless tasks, and do not record Bob as the actor during impersonation. Both corrupt investigations of who actually performed the action.

## 3. Which sources of actor identity are trustworthy?

Actor logs are only useful when identity comes from **verified authentication results**, such as:

- A login session validated by the server and bound to the current principal.
- An access token whose signature, issuer, audience, expiration, token type, and relevant claims have been verified.
- Workload identity/mTLS authenticating a service identity within a configured trust boundary.
- An impersonation/delegation context established by an authorized, bounded, auditable workflow.

Do not read actor identity directly from client-supplied headers:

```http
X-User-Id: admin
X-Actor: ceo
X-Tenant-Id: other-tenant
```

Such headers can be useful **after** being normalized and protected by a trusted component per the architecture, but are **not proof of identity when freely supplied by a client**. At the trust boundary, the service must verify the token or delegation context, strip spoofable headers, and reconstruct trustworthy identity data.

Unsafe handling example:

```typescript
// WRONG: client can forge X-Actor.
logger.info({
  action: "invoice:delete",
  actorId: request.headers["x-actor"],
  invoiceId: request.params.invoiceId
});
```

The right approach is to pass a `VerifiedAuthContext` produced by authentication middleware into both authorization logic and the logger:

```typescript
type Principal = {
  kind: "user" | "service";
  id: string;           // Stable ID within the identity system
  issuer?: string;      // Needed when multiple identity sources exist
};

type VerifiedAuthContext = {
  actor: Principal;
  effectiveSubject: Principal;
  callerService?: Principal;
  tenantId: string;     // Verified scope, not taken blindly from URL
  delegationMode: "direct" | "on_behalf_of" | "impersonation" | "service";
};

// Produced by trusted middleware; does not read client X-Actor.
const auth: VerifiedAuthContext = await requireVerifiedContext(request);

logger.info({
  eventType: "authorization.context",
  actor: auth.actor,
  effectiveSubject: auth.effectiveSubject,
  callerService: auth.callerService,
  delegationMode: auth.delegationMode
});
```

**Note:** This snippet illustrates trusted data sources and schema, not the full authorization flow. Action, resource, and tenant permissions must still be checked before making changes.

### How to log the actor when authentication fails?

When credentials are invalid, the server **has not authenticated an actor**. You can log:

```json
{
  "event_type": "authentication.failure",
  "actor": null,
  "authenticated": false,
  "reason_code": "INVALID_TOKEN",
  "request_id": "req-71a"
}
```

Do not extract `sub` from an unverified token and log it as a verified identity. If needed for attack analysis, store safely sanitized input in a separate field such as `untrusted_claim` per retention policy; never mix it with `actor.id` of an authenticated principal. Never log raw access tokens.

## 4. Designing structured actor log events

Application logs may be free text, but logs supporting authorization audits should have a **stable schema**. Example of a denial at Invoice Service:

```json
{
  "event_type": "authorization.decision",
  "timestamp": "2026-11-28T10:15:30Z",
  "request_id": "req-71a",
  "trace_id": "trace-8f2",
  "actor": {
    "kind": "user",
    "id": "usr-17",
    "issuer": "identity-provider"
  },
  "effective_subject": {
    "kind": "user",
    "id": "usr-17"
  },
  "caller_service": {
    "kind": "service",
    "id": "report-service"
  },
  "delegation_mode": "on_behalf_of",
  "action": "invoice:read",
  "resource": {
    "type": "invoice",
    "requested_id": "INV-42"
  },
  "tenant_id": "tenant-a",
  "decision": "DENY",
  "reason_code": "OBJECT_PERMISSION_DENIED",
  "policy_version": "authz-v12",
  "enforcement_point": "invoice-service"
}
```

| Field | Investigative value |
| --- | --- |
| `event_type`, `timestamp` | Event category and occurrence time; use consistent UTC timestamps |
| `actor.kind`, `actor.id` | Whether the actor is a user or service, with stable identifier |
| `actor.issuer` | Prevents colliding IDs issued by two different identity providers |
| `effective_subject`, `delegation_mode` | Whose permissions apply; whether impersonation/delegation occurred |
| `caller_service` | Service directly sending the request to the enforcement point |
| `action`, `resource.type`, `resource.requested_id` | Requested action and resource identifier |
| `tenant_id` | Verified organizational context used in the decision |
| `decision`, `reason_code` | Policy outcome and safe reason code for categorization |
| `policy_version`, `enforcement_point` | Policy and checkpoint that made/enforced the decision |
| `request_id`, `trace_id` | Connects logs belonging to the same request and trace |

`requested_id` is solely the **caller-requested ID** and does not confirm the resource exists. This matters when the server intentionally returns the same `404` for nonexistent resources and existing but concealed resources. Details such as true owner, resource state, and granular reason codes should only be logged when necessary and allowed by the log system's access policy.

Clearly separate:

- **Authorization decision events:** `authorization.decision` with `ALLOW`, `DENY`, or `INDETERMINATE`.
- **Operation outcome events:** `invoice.updated`, `invoice.update_failed`, etc. after execution.

`ALLOW` only means policy **permitted attempting execution**; it does not prove data was modified or the response was delivered. To confirm business results, reconcile with the corresponding operation or transaction events.

## 5. Logging the actor at server-side authorization checkpoints

Suppose Report Service receives Alice's request and calls Invoice Service. **Invoice Service** owns the data and acts as the Policy Enforcement Point (PEP). It must log the actor from `VerifiedAuthContext`, action, tenant, resource, and evaluation outcome.

```typescript
type PolicyDecision = {
  effect: "ALLOW" | "DENY" | "INDETERMINATE";
  reasonCode: string;
  policyVersion: string;
};

async function readInvoice(request: Request, response: Response) {
  // Middleware must verify token, caller, delegation, and tenant.
  // On auth failure, middleware logs authn.failure with actor = null.
  const auth: VerifiedAuthContext = await requireVerifiedContext(request);
  const invoiceId = request.params.invoiceId;
  const requestedTenantId = request.params.tenantId;

  let decision: PolicyDecision;
  try {
    // Engine must use trusted resource attributes (owner/tenant),
    // evaluating RBAC/ABAC and object-level permissions.
    decision = await policy.evaluate({
      actor: auth.actor,
      subject: auth.effectiveSubject,
      callerService: auth.callerService,
      action: "invoice:read",
      resourceType: "invoice",
      resourceId: invoiceId,
      tenantId: requestedTenantId,
      authenticatedTenantId: auth.tenantId
    });
  } catch {
    // Never turn policy service errors into ALLOW.
    decision = {
      effect: "INDETERMINATE",
      reasonCode: "POLICY_UNAVAILABLE",
      policyVersion: "unknown"
    };
  }

  await securityEvents.write({
    eventType: "authorization.decision",
    actor: auth.actor,
    effectiveSubject: auth.effectiveSubject,
    callerService: auth.callerService,
    delegationMode: auth.delegationMode,
    action: "invoice:read",
    resourceType: "invoice",
    requestedResourceId: invoiceId,
    tenantId: auth.tenantId,
    requestedTenantId,
    decision: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: decision.policyVersion,
    requestId: request.context.requestId
  });

  if (decision.effect === "INDETERMINATE") {
    throw new ServiceUnavailableError();
  }
  if (decision.effect !== "ALLOW") {
    // Private resource: return generic error to avoid leaking existence.
    throw new NotFoundError();
  }

  // Repository must still enforce tenant/permission predicates on queries.
  const invoice = await repository.findAllowedInvoice({
    id: invoiceId,
    tenantId: auth.tenantId,
    subject: auth.effectiveSubject
  });
  if (!invoice) throw new NotFoundError();
  return response.json({ id: invoice.id, amount: invoice.amount });
}
```

This is **illustrative code**: `requireVerifiedContext`, `policy.evaluate`, and `securityEvents.write` represent components to be implemented for your environment. When policy evaluation fails, the system **denies access** while recording operational details internally. For sensitive operations, specify audit write guarantees prior to execution; see section 9.

Key implementation decisions:

1. **Build the verified auth context once** and propagate it throughout request handling; do not let individual controllers read actors from raw headers.
2. **Log where permissions are actually enforced**, including data-owning services, message handlers, and background workers; API Gateway logs do not replace PEPs.
3. **Use the exact same identity and context** for both authorization decisions and log events. Never let logged client-supplied data diverge from what policy evaluated.
4. **Separate decisions from operation outcomes** so an `ALLOW` is never mistaken for a committed update.
5. **Keep public errors minimal**; never expose actor details, policy internals, or internal reason codes to unauthorized callers.

## 6. Actors across microservice chains and asynchronous jobs

### 6.1. On-behalf-of calls

```mermaid
sequenceDiagram
    autonumber
    actor U as Alice
    participant R as Report Service
    participant I as Invoice Service
    participant A as Authz / Policy
    participant L as Security Log
    U->>R: Request to view invoice
    Note over R: Authenticate Alice and tenant context
    R->>I: Call with trusted service identity and delegation
    I->>A: actor=Alice, caller=Report, action, resource, tenant
    A-->>I: ALLOW or DENY
    I->>L: Log actor, effective subject, caller, decision
    I-->>R: Response per disclosure policy
    R-->>U: Result or error
```

Each hop may observe a different **direct calling service**, yet correlated logs must preserve the **original actor** and verified delegation chain. Do not blindly trust an `X-Original-User` header forwarded across services. Propagate identities only through trustworthy mechanisms: audience-scoped tokens, token exchange, workload identities, signed contexts, or internal mechanisms within controlled trust boundaries.

`trace_id` and `correlation_id` connect related events, but **are not proof of identity**. Client-provided correlation values must be validated for format/length or replaced with system-generated values before logging.

### 6.2. Background jobs initiated earlier by a user

Alice clicks "Export report", and the system creates `job-77`. Ten minutes later, `export-worker` executes it.

- **Job creation event:** actor = Alice; action = `report:export:request`; result = job created.
- **Worker execution event:** actor = `service:export-worker`; action = `report:export:execute`; `initiated_by=user:alice`; `job_id=job-77`.
- **If policy authorizes execution on Alice's behalf:** also log the effective subject and delegation evidence/rule used; verify permission validity at execution time per business policy.

Do not log Alice as the execution-time actor merely because the payload says `requestedBy=alice`. Payloads must be protected or verified against an authoritative store and **do not by themselves grant permissions** to the worker. For fully automated scheduled jobs, the actor is the workload, and `initiated_by` may be absent.

### 6.3. Impersonation and delegated actions

Carol is a support agent authorized to act on Bob's behalf. Logging only `actor=bob` would mislead investigators into thinking Bob performed the action himself. The event must make this explicit:

```json
{
  "event_type": "authorization.decision",
  "actor": { "kind": "user", "id": "support-carol" },
  "effective_subject": { "kind": "user", "id": "customer-bob" },
  "delegation_mode": "impersonation",
  "delegation_session_id": "imp-204",
  "action": "account:profile:update",
  "resource": { "type": "user-profile", "requested_id": "customer-bob" },
  "decision": "ALLOW",
  "reason_code": "IMPERSONATION_APPROVED"
}
```

Complete actor logging supports **separation of duties** audits, impersonation oversight, and high-risk incident investigation. However, logs alone do not prove delegation is valid; the server must still enforce permissions, purpose, expiration, and scope under active policy.

## 7. Security and privacy of actor logs

Actor logs contain high-value security data and sometimes personal data. Even an accurate event becomes a risk if read or altered without authorization.

| Risk | Appropriate mitigation |
| --- | --- |
| Logging tokens, cookies, session secrets, or API keys | Log only authenticated subject IDs and credential type/result if needed; **never** log secrets |
| Using email, phone number, or real name as trace keys | Prefer stable IDs; use references/pseudonyms per data policy if needed |
| Users injecting newlines or fake JSON into logs | Use structured logging, encode values, bound lengths, and normalize allowed fields |
| Centralized logs allowing tenants to read each other's events | Enforce role/tenant-based log access control; restrict admin and query privileges |
| Logs being modified or deleted | Ship to an independent collector, restrict write/delete permissions; use immutable or tamper-evident storage where required |
| Over-retaining or over-collecting logs | Set retention policies, mask/encrypt appropriately, limit usage purpose |
| Non-unique actor IDs across identity providers | Record or bind issuer, namespace, and ID; avoid conflating two users sharing a `sub` string |

Do not dump entire JWT claims, user objects, request bodies, or customer records "just for context". **Minimal yet meaningful data** is far better than huge logs that are hard to protect.

### Preventing log injection

If a client sends a resource ID like `"INV-1\nactor=admin"`, string-concatenated logging can produce two forged lines:

```text
authorization denied invoice=INV-1
actor=admin
```

Use a JSON logger or standard-escaped format, fixed schemas, and length limits. When logging client-supplied values, label them explicitly as `requested_resource_id` or untrusted data. Never allow clients to overwrite trusted fields like `actor`, `decision`, or `policy_version`.

## 8. Log accuracy during failures

### 8.1. Logging both ALLOW and DENY per policy

Logging only `DENY` lacks context on what accesses were actually granted. Logging only `ALLOW` hides permission probing. A risk-based logging strategy typically captures:

- **DENY** decisions that are anomalous, repeated cross-tenant/object attempts, or on sensitive actions.
- **ALLOW** decisions for high-risk operations: privilege grants, exports, impersonation, deletions, policy changes.
- Business outcomes of permitted operations, including failures after authorization.
- **INDETERMINATE** events when policy or required decision data cannot be retrieved.

For high-volume read operations, log volume can be tuned to monitoring needs and risk levels. Never blindly sample away mandatory audit events.

### 8.2. What if the logging system fails?

No single behavior fits every risk tier:

- For **high-risk operations with mandatory audit requirements**, durable writes or outbox records in the same transaction before completion may be required; if unavailable, the system denies or defers the operation per policy.
- For **routine telemetry**, queues, retries, bounded buffers, and failure alerts help prevent total application outages; assess the acceptable log-loss risk.
- For **policy decision point failures**, **deny by default**. Whether logging succeeds must never turn an under-informed decision into ALLOW.

A request may be processed multiple times due to retries. Use `event_id` or a stable `request_id` combined with `attempt_id` where appropriate to deduplicate and distinguish attempts; never assume the same request ID means an action ran only once.

## 9. Actor log test matrix

Prepare two users **Alice/Bob**, two tenants **A/B**, workloads `report-service` and `export-worker`, and support account **Carol**. Verify both **authorization decisions** and **logged events**, not just HTTP responses.

| Scenario | Actor log expectation |
| --- | --- |
| Alice reads an authorized resource in tenant A | `actor=user:alice`, `effective_subject=user:alice`, accurate action and tenant, decision=ALLOW |
| Alice attempts to edit Bob's resource without permission | Actor remains Alice, decision=DENY; never swap actor to owner Bob |
| Alice requests a resource in tenant B | Logs actor Alice and request context; decision=DENY, no tenant B data leaked in response |
| Request carries a forged token and claims `X-Actor: admin` | Does not log admin as authenticated actor; authentication failure records actor=null |
| Report Service calls Invoice Service on Alice's behalf | Includes original actor Alice, caller service Report, and effective subject Alice; decision logged by Invoice Service |
| Carol impersonates Bob via approved workflow | Actor Carol, effective subject Bob, appropriate delegation mode/session |
| `export-worker` task previously initiated by Alice | Execution-time actor is worker, trustworthy `initiated_by=alice`; actions not conflated |
| Automated worker runs with no user | Actor=service identity; no fabricated user or default admin |
| Permission missing because membership was just revoked | Event reflects current policy decision, not infinitely cached old actor/roles |
| Policy service timeout | Decision=INDETERMINATE or equivalent internal error code, access not granted |
| Client sends resource ID containing CRLF/fake JSON | Single valid structured event; no injected actor/decision fields |
| Retry of the same request | Individual attempts traceable; multiple events not mistaken for multiple business executions |
| Logger or audit store fails during high-risk operation | Behaves per audit durability policy; does not report completion if mandatory condition unmet |

### Integration test example (pseudocode)

```typescript
// Alice attempts to read Bob's invoice.
await asUser("alice").get("/tenants/A/invoices/BOB-INV-1");

const event = await securityLog.findLatest({
  eventType: "authorization.decision",
  action: "invoice:read"
});

expect(event.actor).toEqual({ kind: "user", id: "alice" });
expect(event.effectiveSubject.id).toBe("alice");
expect(event.tenantId).toBe("A");
expect(event.decision).toBe("DENY");
expect(event.resource.requestedId).toBe("BOB-INV-1");
expect(event).not.toHaveProperty("accessToken");

// Retrying the same request with a spoofed X-Actor must not change actor.
// Impersonation, retry, and worker-only paths require separate tests.
```

This example assumes a security log query helper for testing. In production, only authorized test/investigation accounts may access these events.

## 10. Applied exercise

A company has a contract management application:

1. Employee **Minh** requests to view contract `C-120`.
2. `document-service` calls `contract-service` to download the file on Minh's behalf.
3. Support agent **Lan** is authorized to impersonate Minh during an incident session and attempts to download `C-121`.
4. An overnight job `indexer-worker` runs to index contracts authorized for processing.

Currently, logs only record:

```text
GET /contracts/C-120 status=200
GET /contracts/C-121 status=403
index C-120 ok
```

Extend the actor log schema to answer: who initiated each request, which service executed it, who the effective subject is, which tenant and target object are involved, how permissions were evaluated, and whether the business operation ultimately succeeded or failed.

Self-check hint: for the impersonation case, logs must retain **actor=Lan** and **effective_subject=Minh**, without attributing the action to Minh; for the overnight job, the actor must be **indexer-worker**, while `initiated_by` is only recorded when an authenticated source and actual initiator exist. Account for invalid credentials, cross-tenant data, logging service failures, and retry behavior.

**Key takeaway:** Actor logging is useful when it reflects **verified identities and their actual role in the call**, bound to **action, resource, tenant, policy decision, and operation outcome**. Never let client-supplied claims, impersonation, or multi-service hops obscure who performed the action, and protect the logs themselves as sensitive data.

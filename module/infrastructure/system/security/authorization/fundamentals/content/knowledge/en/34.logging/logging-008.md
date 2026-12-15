# Correlation ID: Linking authorization decisions across requests, services, and events

A user submits `POST /reports/R42/export`. The API Gateway authenticates the session and forwards the request to Report Service; the service asks the PDP whether the user has `report:export` in tenant `alpha`; the PIP retrieves ownership/ACL facts; Report Service creates a job; Export Worker reads each record, builds a file, and emits `ExportCompleted`. If the user asks "I clicked Export and got rejected" or "Why was an unauthorized export produced?", operators must connect **the initial request, authorization decisions, accessed data, and execution outcomes**—even across different services and points in time.

A **Correlation ID** is an identifier allowing components to link logs, audits, and events **belonging to the same business flow or processing chain**. It answers **"which records belong together?"**, not **"who is allowed to do what?"**. A valid correlation ID is not a token, permission, signature, grant, session, proof of ownership, or guarantee that a transaction committed.

This lesson belongs to the **Logging** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. The module covers authorization via **subject – action – resource – context**, separating authentication from authorization decisions, RBAC/ABAC, object-level and tenant isolation, server-side enforcement, policy management, auditing, and vulnerability testing. This lesson focuses on designing, propagating, using, and protecting Correlation IDs to **safely observe authorization behavior** without turning logging into an authorization bypass or data leak.

Examples primarily use TypeScript/Node.js, HTTP, a PDP service, and a message queue; identical principles apply to Java, Go, .NET, Python, gRPC, GraphQL, Kafka, RabbitMQ, and distributed logging systems. Header names and code snippets should be adapted to your real infrastructure; this lesson does not mandate a single internal ID format across all products.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain Correlation IDs, correlation scope, and **why an ID is never proof of authorization**.
2. Distinguish **correlation ID, request ID, trace ID, span ID, decision ID, command/job ID, business transaction ID, and idempotency key**.
3. Design ID generation, validation, and propagation across gateways, APIs, domain services, PDP/PIP, DBs, message brokers, workers, and external callbacks.
4. Bind **Permit/Deny/Indeterminate/StepUpRequired** decisions with actor, action, resource, tenant, policy version, timestamp, and outcome in audits—without mixing flows across users/tenants.
5. Apply structured logging, context propagation, OpenTelemetry/W3C Trace Context where appropriate, and async context handling in Node.js.
6. Prevent **spoofing, correlation collisions, log injection, cross-tenant log leakage, header abuse, and PII/secrets in IDs**, and understand trace sampling limits.
7. Write tests covering HTTP, gRPC, queues, retries, DLQs, fan-out/fan-in, workers, log stores, and customer support workflows.

## 2. What is a Correlation ID?

A correlation ID can be a system-generated opaque string, such as `corr-2f69437a-24eb-4cf8-a0a6-27b44be4f0cb`. Services attach that value to events/logs in the same processing chain so they can be filtered later:

```text
correlationId=corr-2f694...  API Gateway: token verified
correlationId=corr-2f694...  Report API: report:export requested
correlationId=corr-2f694...  PDP: Deny / object ACL mismatch
correlationId=corr-2f694...  Report API: export not enqueued
correlationId=corr-2f694...  HTTP: public 404 / no data returned
```

When permissions pass and a job is enqueued, the same correlation ID can continue into job status and worker audits. **A single ID need not live forever**: long workflows can use parent/child correlations or a dedicated business transaction ID; what matters is **an explicit contract defining relationships and sources of truth**.

### What a Correlation ID does *not* prove

- **Does not prove the caller is logged in.** A user can guess or supply a string matching someone else's correlation ID.
- **Does not prove permission on a resource.** `correlationId` never replaces `report:read@tenant`, ACLs, owners, or field policies.
- **Does not prove a task succeeded.** A request may be Accepted, PDP-Permitted, then hit a DB conflict or worker failure.
- **Does not prove absolute chronological ordering.** Delayed logs, clock skew, or out-of-order consumers happen.
- **Is not an idempotency key.** Reusing a correlation ID across attempts does not mean side effects can be retried safely without bounds.
- **Lacks inherent integrity.** Callers can forge headers unless verified or replaced at a trust boundary.

**Security invariant:** Logs sharing a correlation ID should be investigated together **only after verifying event sources and classifications**—never treat a shared ID as "authorized by the same principal".

## 3. Distinguishing related identifiers

| Identifier | Typical scope | Purpose | Never use instead of |
|---|---|---|---|
| **Correlation ID** | Multi-hop processing chain/business flow, possibly across queues | Link audits/logs/events | Credentials, permissions, idempotency |
| **Request ID** | One edge/service request or handling invocation | Look up response and logs for a specific request | Full saga correlation if regenerated per hop |
| **Trace ID** | One distributed trace per tracing SDK | Connect spans to inspect execution flow and latency | Authn proof or business transaction |
| **Span ID** | One execution segment inside a trace | Record a specific dependency and duration | Workflow-wide correlation |
| **Authorization decision ID** | One PDP evaluation over actor/action/resource/context | Distinguish separate Permit/Deny decisions | Job ID or request ID |
| **Command/Job ID** | One asynchronous task | Claim, retry, status, and outcome | Actor's permission on the job |
| **Business transaction ID** | One payment/export/workflow | Business identification and state tracking | Universal log correlation if it embeds secrets |
| **Idempotency key** | One logical operation/retry scope per contract | Detect duplicate requests and prevent double side effects | Correlation ID or authentication |
| **Message ID** | One specific message emitted by producer/broker | Deduplication and delivery investigation | Command ID or user authority |
| **Audit event ID** | One individual audit record | Uniqueness, integrity checks, investigation | Business decision or permission |

**These IDs can be linked, but their semantics must stay distinct.** One trace can contain multiple PDP decisions; one command can have multiple delivery attempts; one business transaction can span multiple requests/traces; a user might send multiple requests with the same idempotency key but altered payloads—always validate payload fingerprints and scope.

### Three common scenarios

**Scenario A — Simple HTTP:** Gateway generates `requestId=req-101`, `correlationId=corr-11`; Report Service logs with `corr-11`. The trace SDK emits `traceId=abcdef...` with DB/PDP spans. In simple flows, request ID and correlation ID may match **by explicit design**, yet must remain semantically distinct once async steps are added.

**Scenario B — Asynchronous export:** API handles `req-101` and creates job `J-77`; a worker runs `req-worker-923` 20 minutes later while keeping `correlationId=corr-11` and `jobId=J-77`. If tracing cannot span a single continuous trace, use SDK span links/parent references alongside the correlation ID in audits.

**Scenario C — Two-step confirmation:** Transfer `TX-87` is created, approved, and executed across three HTTP requests. Each request gets its own request ID, all linked via `transactionId=TX-87` and workflow correlation ID. **Each approval gets its own decision ID**; never assume every request is Permitted simply because it belongs to TX-87.

## 4. End-to-end model for authorization

```mermaid
sequenceDiagram
    autonumber
    participant U as User Alice
    participant G as API Gateway
    participant R as Report Service / PEP
    participant P as PDP + PIP
    participant D as Database
    participant Q as Outbox / Broker
    participant W as Export Worker / PEP
    U->>G: POST /reports/R42/export
    G->>G: Verify credential, create trusted correlationId
    G->>R: Verified subject + correlation context
    R->>P: Decide Alice, report:export, R42, alpha
    P-->>R: Permit (decisionId=D-1)
    R->>D: Create job J-77 within actor/tenant scope
    D-->>Q: Durable outbox command J-77, correlationId
    R-->>U: 202 Accepted + public requestId
    Q-->>W: Delivery attempt 1 / J-77
    W->>P: Recheck authz for exact export job
    P-->>W: Permit (decisionId=D-2)
    W->>D: Read authorized rows and fields
    W->>D: Commit job outcome / file reference
    Note over G,W: Separate audit for each decision/outcome, joined by correlationId + jobId
```

A log dashboard can filter by correlation ID to reconstruct the chain, yet **must not omit** `actorId`, `tenantId`, `resourceId`, `action`, and **each hop's outcome**. If `D-1=Permit` and `D-2=Deny` because a role was revoked, **no file** may be exported; logs must reflect that shift rather than claiming "job was authorized at enqueue".

### Source of truth at each hop

| Hop | IDs to log | Security checks still required |
|---|---|---|
| Gateway | Correlation/request/trace, authenticated subject | Verify token/session, audience/issuer, and route scope |
| Report Service | Correlation, actor, tenant, action, canonical resource | Service PEP checks object/tenant/field/permission |
| PDP/PIP | Correlation, decision ID, policy revision, sanitized reason | Evaluate trusted facts; deny/indeterminate |
| DB | Correlation/operation ID in safe telemetry, transaction outcome | RLS/conditional SQL, tenant/owner/version |
| Outbox/broker | Correlation, command/job ID, message ID | Producer identity, ACL, integrity, payload scope |
| Worker | Correlation, attempt ID, job ID, new decision ID | Recheck current/granted authority and side effects |
| Download service | New or linked correlation context, file/job ID | `export:download` plus owner/tenant/expiry |

Preserving a correlation ID across hops **never means forwarding raw access tokens, policy inputs, or report data** across those hops. Forward minimal metadata while verifying subjects and authorization facts per the trust model.

## 5. How does W3C Trace Context differ from Correlation ID?

The **W3C Trace Context** standard defines the `traceparent` (and `tracestate`) header to carry distributed tracing context. Basic `traceparent` layout:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
             │  │                                │                │
             │  └ trace-id 16 bytes (32 hex)    │                │
             version                             parent-id 8 bytes flags
```

A `traceId` can serve as an **observability lookup key** when privacy boundaries are enforced, but it is **not by default a business correlation ID**. Distributed traces usually follow one span tree; async workflows lasting hours, branching independently, or retrying via DLQs often need a more stable business correlation ID—or **span links** instead of fabricating a long-lived parent trace.

### Practical rules for trace context

- Use **OpenTelemetry or trusted tracing libraries** to parse, generate, and propagate context; avoid rolling your own `traceparent` parser unnecessarily.
- Incoming `traceparent` from external clients is **untrusted metadata**: validate against the spec, never treat it as authenticated identity, never use it as an authorization key, and bound `tracestate`/baggage.
- You may **continue** a validated external trace or **start a fresh trace** at the trust boundary per policy; always distinguish client-influenced trace IDs from trusted audit correlation IDs.
- **Sampling** may drop traces/spans, but must never drop **mandatory security audit events**.
- Never put actor emails, tokens, roles, tenant secrets, account numbers, or raw policy inputs into `baggage`/`tracestate`, since those headers may propagate to external services or vendors.
- `spanId` has a different size and scope from `traceId`; never use a single `spanId` to join an entire export job.

### "Same trace" does not mean "same principal"

A service may use a service principal to invoke a worker, or a second person may perform an approval inside the same business workflow. Spans may link in one trace, yet **the business actor/principal for each decision must be independently verified**. Never pull `actorId` from trace baggage as an authoritative claim: baggage has no built-in anti-spoofing guarantee.

## 6. Defining trust boundaries for Correlation IDs

Suppose a client sends:

```http
POST /api/reports/R42/export
X-Correlation-ID: corr-admin-approve-2026
X-User-ID: user:admin
X-Tenant-ID: beta
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

**None of those headers prove the actor is an admin or belongs to tenant beta.** `X-Correlation-ID` can also collide with another request's ID or contain malicious data.

### Three ingress policy options

1. **Generate a fresh internal correlation ID at the edge** for every public request. Store a validated `clientCorrelationHint` separately if support lookups need it; never use the hint as an audit primary key.
2. **Accept IDs from trusted upstreams** over an authenticated connection/mTLS/explicit proxy contract; strip/overwrite client-origin headers at the entry point and block direct bypasses.
3. **Continue validated external trace context** for observability if desired, while generating a separate **trusted audit correlation ID** or recording explicit provenance.

For multi-tenant systems and public APIs, option 1 is simpler and reduces client-driven **collisions, log injection, and cross-tenant correlation**. Trusting internal upstreams can work, provided **authenticated callers, header stripping, validation, and scope limits** are enforced.

### Invariants to verify

```text
trustedCorrelationId is generated or accepted only at a trusted boundary
trustedCorrelationId contains no actor/tenant/resource/secrets
trustedCorrelationId is never used as an access permission
user-provided correlation hint never overwrites trusted ID
actorId/tenantId/permissions come independently from authn/PIP
every log event has clear source/service and actor provenance
system/worker claims are never inferred from another log sharing the ID
```

## 7. Desirable properties of a Correlation ID

| Property | Why it matters | How to achieve |
|---|---|---|
| **High practical uniqueness** | Reduces collisions across requests/workflows | CSPRNG UUIDv4 or sufficiently high-entropy scheme |
| **Opaque** | Prevents leaking identities and resources | Never encode emails, usernames, invoices, or tenants |
| **Format and length bounded** | Prevents log injection, header abuse, index blowup | Validate, reject/regenerate at ingress |
| **Unpredictable, never grants access** | Knowing an ID is not a permission | Always check actor/action/resource/tenant |
| **Persistent across relevant hops** | Trace events end-to-end | Explicit/async context propagation |
| **Provenance-tracked** | Know whether created at trusted ingress or untrusted client | Separate internal ID vs. client hint |
| **Independent of sampling** | Security audits cannot vanish | Dedicated durable audit pipeline |
| **Privacy/retention compatible** | Avoid turning IDs into overly broad tracking keys | Scope/TTL/access limits; avoid cross-purpose reuse |
| **Queryable** | Supports authorized investigations | Index and correlate with job/decision/outcome IDs |

### Why not put `tenantId` inside the Correlation ID?

An ID like `alpha-userAlice-reportR99` is convenient to debug, yet leaks those fields into HTTP headers, CDN logs, traces, and support tickets. Use random opaque IDs and store subject/tenant/resource in **separate audit fields with appropriate read permissions**. IDs returned to users should never decode into tenants or policies.

### UUIDv4, ULID, and custom formats

CSPRNG UUIDv4 is straightforward to adopt. ULIDs/time-sortable identifiers aid sorting yet may leak timing information or require careful RNG, collision, and monotonicity checks. **Security does not mandate one specific format**; what matters is clear semantics, uniqueness, injection resistance, and never treating IDs as bearer secrets. Avoid `Date.now()`, sequential counters, or user IDs as system-wide unique audit identifiers.

## 8. Designing structured audit events for authorization

Correlation ID is only a **join key**, not a substitute for audit content. For an authorization decision, an event should describe:

| Field group | Example | Purpose |
|---|---|---|
| Event identity | `eventId=audit-...`, `eventType=authorization.decision` | Distinguish individual records |
| Correlation | `correlationId=corr-...`, `requestId=req-...`, `traceId=...` | Link related hops |
| Origin | `service=report-api`, `callerService=gateway` | Know who emitted the event |
| Actor/principal | `actorId=user:alice`, `principalId=user:alice` | Who requested, on whose behalf |
| Scope | `tenantId=alpha`, `action=report:export` | Boundary/permission under check |
| Resource | `resourceType=report`, `resourceId=R42` | Canonical object checked |
| Decision | `decisionId=dec-...`, `effect=Deny` | One specific evaluation |
| Policy metadata | `policyVersion=reports-v6`, `reasonCode=OBJECT_ACL_DENY` | Controlled internal explanation |
| Outcome | `outcome=not_enqueued` or `dbAffectedRows=0` | Distinguish decision from execution |
| Time | UTC timestamp, optional duration | Investigation and coarse ordering |

```json
{
  "schemaVersion": 1,
  "eventId": "audit-10b11a77",
  "eventType": "authorization.decision",
  "timestamp": "2026-11-28T12:00:00.000Z",
  "correlationId": "corr-2f69437a-24eb-4cf8-a0a6-27b44be4f0cb",
  "requestId": "req-76a8c3ab-7955-4a57-8c62-9db3449c43b8",
  "decisionId": "dec-4b036f7c",
  "service": "report-service",
  "callerService": "api-gateway",
  "actorId": "user:alice",
  "principalId": "user:alice",
  "tenantId": "alpha",
  "action": "report:export",
  "resourceType": "report",
  "resourceId": "R42",
  "policyVersion": "reports-v6",
  "effect": "Deny",
  "reasonCode": "OBJECT_ACL_DENY",
  "outcome": "not_enqueued"
}
```

This is an **illustrative schema**. Not every event needs every field. Resource IDs, actor IDs, and tenant IDs can still be sensitive: the audit sink needs RBAC/ABAC, tenant scoping, retention, and potentially pseudonymization. Never log raw JWTs, OTPs, passwords, signed URLs, bank accounts, PIP responses, or full entities merely to assist correlation joins.

### Decision ID vs. Correlation ID

```text
corr-11 / decision D1  API permission report:export    Permit
corr-11 / decision D2  Report R42 owner/tenant         Permit
corr-11 / decision D3  Worker recheck (role revoked)   Deny
corr-11 / outcome      Job rejected, no file generated
```

If a dashboard only keeps `correlationId=corr-11, effect=Permit`, viewers might wrongly assume the export was permitted to finish. **Every decision** needs its own action/resource/context/decision ID; sharing a correlation ID never implies identical permissions or validity.

### Decision vs. commit

`authorization.decision/Permit` does not prove SQL commit: resource version, owner, policy, or worker state can change prior to mutation. Where proof is required, record a separate **operation outcome**: `updated`, `conflict`, `not_enqueued`, `file_created`, `provider_pending`. Join them via correlation/request/command IDs while keeping their meanings separate.

## 9. Investigating Deny, Indeterminate, and Step-up via correlation

User Alice attempts to read report R99 outside her ACL:

```text
event1 corr-12 req-7 gateway.authn         success
event2 corr-12 req-7 report.authz.decide   Deny (object_acl)
event3 corr-12 req-7 report.http.outcome   404, no protected data
```

The client may receive only `404 Not Found` per existence-concealment policy. Authorized support staff can see the Deny decision in audits, yet **must not disclose owner, tenant, or policy expressions** by default to the caller. Correlation aids lookups without turning audits into a public API.

When the PIP/PDP fails:

```text
event1 corr-13 req-8 gateway.authn         success
event2 corr-13 req-8 report.pdp.request    timeout
event3 corr-13 req-8 report.authz.decide   Indeterminate
event4 corr-13 req-8 report.http.outcome   503, no side effect
```

**Indeterminate must fail closed** even when sharing a correlation with a request that passed the gateway. Never work around errors by serving an expired cached Permit. Internal events should distinguish `PIP_TIMEOUT` from `OBJECT_ACL_DENY` so operations can diagnose root causes.

### Step-up creates a new request

An MFA challenge may use a new `requestId` and a workflow-linked correlation ID. Never assume "same correlation ⇒ same MFA-verified session": the server must check **fresh assurance** from a trusted source for actor/action/resource/tenant at each decision.

### Two approvers in one transaction

```text
businessTransactionId=TX-87
  corr-maker-1   actor=An          create: Permit
  corr-checker-2 actor=Mai         approve: Permit
  corr-worker-3  actor=svc:worker  execute: Permit
```

A root correlation ID or `linkedCorrelationIds` can connect the steps, but must never overwrite actor Mai with An or treat the service identity as Mai's approval. **The actor/principal/authority of each action must be verified independently.**

## 10. TypeScript: Generating and validating IDs safely

Node.js example:

```ts
import { randomUUID } from "node:crypto";

function newCorrelationId(): string {
  return "corr-" + randomUUID();
}

function newRequestId(): string {
  return "req-" + randomUUID();
}

function newDecisionId(): string {
  return "dec-" + randomUUID();
}

// Specific to the corr-UUIDv4 format used in this lesson.
const CORRELATION_ID_PATTERN =
  /^corr-[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

function isValidCorrelationId(value: unknown): value is string {
  return typeof value === "string" &&
    value.length <= 64 &&
    CORRELATION_ID_PATTERN.test(value);
}
```

This regex **does not apply to W3C trace IDs** or ULIDs. `randomUUID()` uses Node.js's strong CSPRNG per contract. It minimizes collisions, yet **does not turn an ID into a bearer credential**.

### Wrong: Building IDs from user data

```ts
// WRONG: leaks email/IP, prone to collisions and unsafe formatting.
const correlationId =
  req.ip + "-" + req.user.email + "-" + Date.now();
```

IDs embedding identity/resources inside headers leak easily into CDNs, analytics, tickets, or under-restricted log viewers. Use random opaque IDs and place actor/tenant/resource in **separate, access-controlled audit fields**.

## 11. TypeScript: Middleware at public ingress

At public ingress, **do not echo raw client-supplied `X-Correlation-ID` headers**. The simplest safe approach generates fresh internal correlation and request IDs.

```ts
import type {
  Request, Response, NextFunction, RequestHandler,
} from "express";

interface CorrelationContext {
  correlationId: string;
  requestId: string;
  serviceName: string;
  actorId?: string; // attached only after authn
  tenantId?: string; // attached only after tenant validation
}

type RequestWithCorrelation = Request & {
  trustedCorrelation?: CorrelationContext;
};

const correlationAtPublicIngress: RequestHandler = (
  req: Request,
  res: Response,
  next: NextFunction,
) => {
  const ctx: CorrelationContext = {
    correlationId: newCorrelationId(),
    requestId: newRequestId(),
    serviceName: "report-api",
  };
  (req as RequestWithCorrelation).trustedCorrelation = ctx;

  // Return opaque requestId for support; no need to expose internal context.
  res.setHeader("X-Request-Id", ctx.requestId);
  next();
};

// app.use(correlationAtPublicIngress);
// app.use(trustedAuthenticationMiddleware);
```

`trustedAuthenticationMiddleware` must validate credentials and active tenant membership before setting actor/tenant. Never set `ctx.actorId = req.body.userId` or `ctx.tenantId = req.headers["x-tenant"]`.

### When receiving from an authenticated internal gateway

```ts
type TrustedPeer = Readonly<{
  serviceIdentity: string; // from verified mTLS/workload authn
  accepted: boolean;
}>;

const ALLOWED_PROPAGATORS = new Set([
  "api-gateway",
  "report-api",
  "export-worker",
]);

function deriveInternalCorrelationId(
  peer: TrustedPeer,
  candidate: unknown,
): { correlationId: string; provenance: string } {
  if (peer.accepted &&
      ALLOWED_PROPAGATORS.has(peer.serviceIdentity) &&
      isValidCorrelationId(candidate)) {
    return {
      correlationId: candidate,
      provenance: "authenticated_upstream",
    };
  }
  return {
    correlationId: newCorrelationId(),
    provenance: "generated_here",
  };
}
```

**Critical boundary:** `peer.accepted` must never come from an `X-Internal: true` header or payload; it must come from real workload authentication. The edge must strip/overwrite client-sent headers and prevent direct bypasses. When an ID is invalid, regenerate and log `invalid_correlation_context` or reject per **the internal endpoint's contract**; never use malformed strings as log keys.

## 12. TypeScript: AsyncLocalStorage within a single process

`AsyncLocalStorage` gives loggers access to context across a Node.js async execution chain without passing IDs into every function. It **does not automatically cross** processes, networks, gRPC, brokers, or separate workers.

```ts
import { AsyncLocalStorage } from "node:async_hooks";
import type { RequestHandler } from "express";

const correlationScope =
  new AsyncLocalStorage<CorrelationContext>();

const bindCorrelationScope: RequestHandler = (req, _res, next) => {
  const ctx = (req as RequestWithCorrelation).trustedCorrelation;
  if (!ctx) {
    return next(new Error("missing_trusted_correlation_context"));
  }
  correlationScope.run(ctx, () => next());
};

function currentCorrelation(): CorrelationContext | undefined {
  return correlationScope.getStore();
}

// app.use(correlationAtPublicIngress);
// app.use(bindCorrelationScope);
// app.use(trustedAuthenticationMiddleware);
// app.use(routes);
```

After authn finishes, create a **new immutable context** (now holding verified actor/tenant) and run the use case inside `correlationScope.run(updated, ...)`, or pass context explicitly into the use case. Never mutate shared globals, and never treat baggage or log labels as identity.

### Limitations of async context

External callbacks, independent timers, worker threads, separate processes, or queue consumers may not inherit context cleanly. Test your runtime/libraries and use explicit binding/`AsyncResource` when needed. For queues, read **trusted message metadata/job stores**, creating a fresh scope per delivery instead of borrowing context from a prior request. On missing context, loggers may record `correlationMissing=true`/generate a new ID, **never falling back to an old actor/tenant**.

## 13. Propagating IDs over HTTP, gRPC, and service-to-service calls

A **propagation contract** must define which headers/metadata are used, which services may mint IDs, how callers are authenticated, validation/sanitization, missing/invalid ID handling, and what data must not be forwarded. Without this contract, `X-Correlation-ID` is just an arbitrary header.

### Internal HTTP client

```ts
type TrustedDownstream = "document-service" | "policy-service";

const endpoints: Readonly<Record<TrustedDownstream, string>> = {
  "document-service": "https://document-service.internal.example.test",
  "policy-service": "https://policy-service.internal.example.test",
};

async function callDocumentMetadata(
  service: TrustedDownstream,
  reportId: string,
  ctx: CorrelationContext,
  workloadToken: string,
): Promise<Response> {
  if (service !== "document-service")
    throw new Error("unexpected_downstream");

  // Allowlisted fixed URL; never take arbitrary URLs from client.
  const url = endpoints[service] + "/internal/reports/" +
    encodeURIComponent(reportId) + "/metadata";

  return fetch(url, {
    method: "GET",
    headers: {
      "X-Correlation-ID": ctx.correlationId,
      "X-Request-Id": ctx.requestId,
      Authorization: "Bearer " + workloadToken,
    },
    redirect: "error",
  });
}
```

`workloadToken` must be issued by a trusted authority with the proper downstream audience/scope, protected, and short-lived. Document Service must still enforce **user/delegation grants and resource authorization** separately. Never forward end-user access tokens everywhere merely to carry correlation, and never treat a correlation header as proof the caller is trusted.

### gRPC metadata

```text
RPC: DocumentService.ReadReport
metadata:
  x-correlation-id: corr-2f69437a-24eb-4cf8-a0a6-27b44be4f0cb
  traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
workload identity: verified separately (mTLS/token)
business authority: user/grant + action + resource + tenant checked separately
```

gRPC interceptors can validate correlation metadata and establish a new context. **mTLS service authentication does not replace business authorization**, and raw trace baggage/headers do not prove actor/tenant. If an RPC comes from an unauthorized service, fail safely without letting IDs bypass guards.

### Public response: Request ID or Correlation ID?

Clients typically only need an opaque `X-Request-Id` for support tickets. Internal correlation IDs can stay private when workflows span multiple users/tenants. Even if a correlation ID is returned publicly, every log/job lookup API must still **authorize the viewer**. Never return audit records solely because the caller knows a long, unpredictable ID.

## 14. Structured logging via field allowlist

JSON logs with stable fields are easier to join than concatenated strings:

```ts
type SafeLogLevel = "info" | "warn" | "error";

type SafeLogEvent = Readonly<{
  eventType: string;
  correlationId: string;
  requestId?: string;
  service: string;
  action?: string;
  resourceType?: string;
  decisionId?: string;
  result?: "accepted" | "rejected" | "conflict" | "applied";
  reasonCode?: string; // server-side allowlist, internal only
  jobId?: string;
  attempt?: number;
}>;

interface StructuredLogger {
  emit(level: SafeLogLevel, event: SafeLogEvent): void;
}

function logOperation(
  logger: StructuredLogger,
  ctx: CorrelationContext,
  action: string,
  result: SafeLogEvent["result"],
): void {
  logger.emit("info", {
    eventType: "authorization.operation",
    correlationId: ctx.correlationId,
    requestId: ctx.requestId,
    service: ctx.serviceName,
    action, result,
  });
}
```

This is an illustrative contract: real implementations require runtime schemas, escaping, transport security, redaction, retention, log RBAC/ABAC, and integrity controls matching purpose. **Never serialize raw `req`/`err`/`headers`/`policyInput`** into shared logs.

```ts
// WRONG: client data may contain newlines, tokens, PII, policy internals.
logger.error({
  correlationId: req.headers["x-correlation-id"],
  request: req,
  authorizationDecision: rawPdpResponse,
  error,
});

// WRONG: string concatenation of user input into logs invites log injection.
console.log("corr=" + req.headers["x-correlation-id"] +
  " user=" + req.query.email);
```

A log showing `Permit` is not an entitlement store. PDP/PIP/service PEPs decide from current actor/action/resource/context. **Never treat a log line sharing a correlation ID as proof to execute a different action.**

## 15. Service PEP: Correlation accompanies decisions, never decides permissions

Example service reading a report. The code focuses on separating event identifiers and policy semantics:

```ts
type Decision =
  | { effect: "Permit"; policyVersion: string }
  | { effect: "Deny"; policyVersion: string; reasonCode: string }
  | { effect: "Indeterminate"; reasonCode: string };

type VerifiedSecurityContext = Readonly<{
  correlationId: string;
  requestId: string;
  actorId: string;
  tenantId: string;
  sessionValid: boolean;
}>;

type ReportRecord = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  readableByIds: readonly string[];
  title: string;
  classification: "internal" | "restricted";
}>;

type SubjectFacts = Readonly<{
  id: string;
  active: boolean;
  tenantMemberships: readonly string[];
  permissionsByTenant: Readonly<Record<string, readonly string[]>>;
  clearance: "internal" | "restricted";
}>;

function decideRead(
  subject: SubjectFacts,
  report: ReportRecord,
  ctx: VerifiedSecurityContext,
): Decision {
  if (!subject.id || !report.id || !ctx.actorId || !ctx.tenantId ||
      !report.tenantId || !report.ownerId ||
      !Array.isArray(subject.tenantMemberships) ||
      !Array.isArray(report.readableByIds) ||
      (report.classification !== "internal" &&
       report.classification !== "restricted"))
    return { effect: "Indeterminate", reasonCode: "MISSING_FACTS" };

  if (!ctx.sessionValid || !subject.active ||
      ctx.actorId !== subject.id ||
      report.tenantId !== ctx.tenantId ||
      !subject.tenantMemberships.includes(ctx.tenantId))
    return {
      effect: "Deny", policyVersion: "reports-v6",
      reasonCode: "IDENTITY_OR_TENANT_DENY",
    };

  const permissions = subject.permissionsByTenant[ctx.tenantId];
  if (!Array.isArray(permissions))
    return { effect: "Indeterminate", reasonCode: "PIP_MISSING_PERMS" };
  if (!permissions.includes("report:read"))
    return {
      effect: "Deny", policyVersion: "reports-v6",
      reasonCode: "MISSING_REPORT_READ",
    };

  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return {
      effect: "Deny", policyVersion: "reports-v6",
      reasonCode: "CLASSIFICATION_DENY",
    };

  const canRead = report.ownerId === subject.id ||
    report.readableByIds.includes(subject.id);
  return canRead
    ? { effect: "Permit", policyVersion: "reports-v6" }
    : {
        effect: "Deny", policyVersion: "reports-v6",
        reasonCode: "OBJECT_ACL_DENY",
      };
}

interface AuthorizationAudit {
  write(event: {
    eventId: string;
    correlationId: string;
    requestId: string;
    decisionId: string;
    actorId: string;
    tenantId: string;
    action: "report:read";
    resourceId: string;
    effect: Decision["effect"];
    policyVersion?: string;
    reasonCode?: string;
  }): Promise<void>;
}

type ReadOutcome =
  | { kind: "ok"; data: { id: string; title: string } }
  | { kind: "not_found_or_denied" }
  | { kind: "unavailable" };
```

### Use case keeping audits independent of responses

```ts
async function readReportAuthorized(
  ctx: VerifiedSecurityContext,
  reportId: string,
  deps: {
    pip: { loadCurrent(id: string): Promise<SubjectFacts | null> };
    store: {
      getWithinTenant(id: string, tenantId: string):
        Promise<ReportRecord | null>;
    };
    audit: AuthorizationAudit;
  },
): Promise<ReadOutcome> {
  if (!ctx.sessionValid || !/^R[0-9]{1,12}$/.test(reportId))
    return { kind: "not_found_or_denied" };

  let subject: SubjectFacts | null;
  let report: ReportRecord | null;
  try {
    [subject, report] = await Promise.all([
      deps.pip.loadCurrent(ctx.actorId),
      deps.store.getWithinTenant(reportId, ctx.tenantId),
    ]);
  } catch {
    return { kind: "unavailable" }; // Fail closed.
  }
  if (!subject || !report)
    return { kind: "not_found_or_denied" };

  const decision = decideRead(subject, report, ctx);
  try {
    await deps.audit.write({
      eventId: "audit-" + randomUUID(),
      correlationId: ctx.correlationId,
      requestId: ctx.requestId,
      decisionId: newDecisionId(),
      actorId: ctx.actorId,
      tenantId: ctx.tenantId,
      action: "report:read",
      resourceId: report.id,
      effect: decision.effect,
      policyVersion: "policyVersion" in decision
        ? decision.policyVersion : undefined,
      reasonCode: "reasonCode" in decision
        ? decision.reasonCode : undefined,
    });
  } catch {
    // Example where audit is mandatory before returning sensitive data.
    return { kind: "unavailable" };
  }

  if (decision.effect === "Indeterminate")
    return { kind: "unavailable" };
  if (decision.effect !== "Permit")
    return { kind: "not_found_or_denied" };

  return { kind: "ok", data: { id: report.id, title: report.title } };
}
```

**Example limitations:** `VerifiedSecurityContext` comes solely from trusted authn/tenant validation, never cast from request bodies. `ReportRecord` requires runtime validation and field obligations, and lookups need tenant-bound queries; the audit sink needs retention, integrity, and access controls. `Permit` is audited independently of the HTTP response outcome—the decision does not prove the client received bytes or that the database committed. Early-return paths for bad tokens/requests or unresolved objects **do not emit events in the sample code**; in production, ingress/lookup layers must record safely classified events with correlation IDs to avoid investigative blind spots, without logging unnormalized candidate IDs as verified canonical objects.

## 16. Correlation when DB operations and commits fail

During mutations, this can happen:

```text
PDP decision   = Permit
SQL UPDATE     = 0 rows (owner/status/version changed)
HTTP outcome   = 409 Conflict
Outbox event   = none
```

Outcome events must remain independent of decisions:

```json
{
  "eventType": "report.update_outcome",
  "correlationId": "corr-2f69437a-24eb-4cf8-a0a6-27b44be4f0cb",
  "requestId": "req-76a8c3ab-7955-4a57-8c62-9db3449c43b8",
  "operationId": "op-77",
  "decisionId": "dec-88",
  "tenantId": "alpha",
  "resourceType": "report",
  "resourceId": "R42",
  "outcome": "conflict",
  "affectedRows": 0
}
```

### PostgreSQL transaction-scoped metadata

```sql
BEGIN;
-- :trustedCorrelationId comes from server, bound via parameterized query.
SELECT set_config(
  'app.audit_correlation_id', :trustedCorrelationId, true
);
-- Query/mutation includes full tenant/owner/status/version predicates.
COMMIT;
```

`set_config(..., true)` scopes the setting to the transaction, preventing context leakage across DB connection pools. Still, **a SQL session can set custom GUCs**, so they are never proof of actor or authorization. Never use `app.audit_correlation_id` to bypass RLS; actor/tenant checks need trusted authz context and predicates. Test pool reuse between alpha/beta, rollbacks, and concurrency.

## 17. Correlation for async jobs, outboxes, and queues

An export job runs minutes after the HTTP request. The command carries **correlation metadata** and independent IDs:

```json
{
  "schemaVersion": 1,
  "eventType": "ExportRequested",
  "messageId": "msg-1001",
  "correlationId": "corr-2f69437a-24eb-4cf8-a0a6-27b44be4f0cb",
  "causationId": "cmd-77",
  "jobId": "J-77",
  "tenantId": "alpha",
  "resourceId": "R42",
  "issuedBy": "report-service"
}
```

This JSON **is not authorization proof**: an attacker can spoof `issuedBy`, `tenantId`, or `correlationId` if message publishing lacks verification. Broker ACLs/workload identity must block rogue producers; consumers should load the authoritative intent/job store, verify source/proof/actor/tenant, reauthorize per policy, and execute idempotently.

### Transactional outbox

```text
DB transaction:
  PEP allows job creation
  INSERT job J-77 (trusted actor/tenant/resource binding)
  INSERT outbox ExportRequested (correlationId, commandId, jobId)
  COMMIT

Outbox publisher:
  publishes committed message; duplicate delivery possible

Worker:
  verify producer + load authoritative job
  create attemptId and separate async context
  recheck authorization → process idempotently
  audit decision/outcome with correlationId + jobId + attemptId
```

Correlation IDs link attempts belonging to one workflow, **never preventing double execution**. Inbox/deduplication, idempotency, conditional state transitions, and proper outbox/event handling are still required.

### Illustrative worker scope

```ts
type TrustedJob = Readonly<{
  jobId: string;
  correlationId: string;
  tenantId: string;
  requestedById: string;
  reportId: string;
  status: "queued" | "running" | "done" | "rejected";
}>;

async function consumeExportJob(
  candidate: { jobId: unknown },
  deps: {
    producerVerified: boolean;
    loadAuthoritativeJob(id: string): Promise<TrustedJob | null>;
    authorizeAndRun(job: TrustedJob, attemptId: string): Promise<void>;
  },
): Promise<void> {
  if (!deps.producerVerified)
    throw new Error("untrusted_producer");
  if (typeof candidate.jobId !== "string")
    throw new Error("invalid_job_id");

  const job = await deps.loadAuthoritativeJob(candidate.jobId);
  if (!job || !isValidCorrelationId(job.correlationId))
    throw new Error("job_invalid_or_missing");

  const attemptId = "attempt-" + randomUUID();
  await correlationScope.run({
    correlationId: job.correlationId,
    requestId: "worker-" + randomUUID(),
    serviceName: "export-worker",
  }, () => deps.authorizeAndRun(job, attemptId));
}
```

`authorizeAndRun` is an interface requiring checks of current authority/grants, `report:export` permission, matching tenant/object, idempotency, and side-effect controls; the snippet above **does not perform authorization itself**. The worker must not read `requestedById` from the message and assume the actor still holds access; the job store is a source record, not an active session. Bound DLQ/log payloads because they may carry PII and secrets.

## 18. Retries, replays, fan-out, and fan-in: Correlation is not causation

A **workflow** can share one correlation ID, while branches have distinct **causal events**. Distinguish:

- **Correlation:** Which business flow does this record belong to?
- **Causation:** Which event/command **directly triggered** this event/operation?
- **Attempt:** Which execution try is this?
- **Outcome:** Did this execution try produce side effects/commit?

```text
Root request (corr-11, req-1)
  └── command cmd-77 (causation=req-1)
        ├── message msg-1
        │     ├── worker attempt A1 (timeout, no confirmed result)
        │     └── worker attempt A2 (reconcile, applied)
        ├── event FileCreated (causation=cmd-77)
        │     ├── EmailNotification (causation=FileCreated)
        │     └── AuditArchive (causation=FileCreated)
        └── status GET (req-2, maybe corr-12, linkedJob=J-77)
```

Do not reuse the exact same request ID across every delivery; doing so loses the ability to separate attempts. An audit event may record:

```json
{
  "eventType": "export.worker_attempt",
  "correlationId": "corr-2f69437a-24eb-4cf8-a0a6-27b44be4f0cb",
  "jobId": "J-77",
  "messageId": "msg-1001",
  "causationId": "cmd-77",
  "attemptId": "attempt-A2",
  "attemptNumber": 2,
  "effect": "Permit",
  "outcome": "file_created"
}
```

### Retries after a permission is revoked

```text
T1 Job J-77 enqueued; service PEP Permits at ingress.
T2 Admin revokes actor's report:export permission.
T3 Worker receives delivery 1: current-authority PDP Denies.
T4 Operator replays DLQ or broker redelivers.
T5 Worker receives delivery 2: must still re-evaluate permissions per contract.
```

When operators inspect events sharing that correlation ID, they see both Permit at T1 and Deny at T3/T5. **Never use the old Permit to override the new Deny.** Replays create no new permissions; an operator's `queue:replay` permission is not `report:export` on data.

### Fan-out across multiple services

One API may trigger three tasks: generate file, send email, update analytics. They may share a correlation ID, yet **each consumer's action has its own policy**. `FileCreated` does not automatically authorize Notification Service to email restricted contents to anyone, nor authorize analytics to read all personal data.

### Fan-in from multiple sources

An aggregation job combining multiple datasets may carry multiple `causationIds`/`linkedCorrelationIds`. When sources span **multiple tenants**, do not blindly bundle all logs under one ID and expose them to a tenant viewer. Designs must attach tenant/object scopes to **each event** and enforce aggregation policies; where needed, use a system-level correlation ID hidden from tenant log viewers, with linked IDs stored in a protected audit store.

## 19. Correlation ID does not replace idempotency, signatures, or authorization grants

A money transfer may have:

```text
correlationId    corr-11   used to find workflow logs
transactionId    TX-87     business transaction
idempotencyKey   idem-42   prevents same logical request from running twice
messageId        msg-77    one broker-delivered message
attemptId        att-2     second worker execution attempt
decisionId       dec-3     policy decision for execution
```

Using `correlationId=corr-11` as an idempotency key risks falsely treating distinct steps in one workflow as **duplicates**; generating a new correlation ID per retry and using it as an idempotency key risks executing a transfer **twice**.

### Idempotency requires its own scope and payload fingerprint

An idempotency store should bind the key to actor/principal or authority, tenant, action, resource/transaction, payload fingerprint, and expiry. If the same key arrives with a different target or amount, reject with conflict—**never treat matching correlation IDs as proof two requests are the same transaction**.

```text
POST transfer TX-87, idem=idem-42, target=BEN-42, amount=150M
  → accepted, stored fingerprint H1

POST transfer TX-87, idem=idem-42, target=BEN-99, amount=150M
  → conflict, not an authorized retry
```

### Signatures and authorization proofs must be independent

Even with an unguessable ID, `GET /audit?correlationId=...` must still require `audit:read`, tenant scope, and data classification checks. An opaque correlation ID **is not a signed proof**; it can be copied from responses, screenshots, tickets, logs, or URLs. Never use it as a "temporary password" for file downloads or report views.

## 20. Privacy and log access control when joining data

Joinability is both a benefit and a risk: correlation IDs reveal **an entire chain of actions**, potentially spanning multiple users, systems, or tenants.

| Audit/log data | Risk if viewer lacks permission | Mitigation |
|---|---|---|
| `correlationId` | Used as lookup key across entire out-of-scope workflow | Query API with RBAC/ABAC; keep non-public |
| `actorId`/`tenantId` | Tracking employees/customers | Tenant-scoped access control, retention |
| `resourceId` | Guessing projects, contracts, or reports | Scoped reading only; pseudonymize if needed |
| `reasonCode` | Inferring internal policies or flaws | Access-controlled internal audits, generic public responses |
| `traceparent/tracestate` | Tracking/metadata shared with partners | Limit propagation; carry no PII/secrets |
| `jobId`/`paymentId` | Accessing status/files/transaction states | Object authorization on all status endpoints |
| Full exceptions/bodies | Tokens, PII, SQL, report data | Schema allowlists, redaction before export |

### Places an ID can appear unexpectedly

- Browser DevTools, network logs, HAR files, customer-support tickets.
- Access logs of gateways, reverse proxies, CDNs, and load balancers.
- Tracing/APM providers and error-tracking SDKs.
- Message headers, DLQs, and event archives.
- SQL query comments, database logs, and log store backups.
- Email notifications or file metadata if developers pass whole contexts.

Therefore **never encode customer/tenant/resource names inside correlation IDs**. Any ID returned to users should be treated as public, while every lookup system still enforces authorization.

### Sampling and audit durability

OpenTelemetry spans/logs for performance monitoring often apply sampling, short retention, and best-effort delivery during collector outages. **Mandatory security audits must never rely solely on sampled tracing.** High-risk actions need dedicated durable audit pipelines/outboxes, independent event IDs, and decision/outcome reconciliation. Recording correlation IDs in both helps joining, yet **missing trace data due to sampling never proves an action did not happen**.

### Log integrity and provenance

Users can supply colliding correlation headers, workers can be compromised, and loggers can drop or retry events. When audits support investigations or compliance, verify **event origin**, clocks/sequences, event IDs, immutable or append-only write controls, retention, and access controls. Correlation IDs aid lookup, yet **do not prevent log tampering**. Strong audit systems add signing/hash chaining or storage controls matched to risk.

## 21. Error handling, HTTP codes, and avoiding ID oracles

When a service Denies an object, the client may receive:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
X-Request-Id: req-76a8c3ab-7955-4a57-8c62-9db3449c43b8
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/not-found",
  "title": "Not found",
  "status": 404,
  "detail": "Resource not found.",
  "requestId": "req-76a8c3ab-7955-4a57-8c62-9db3449c43b8"
}
```

In audits, the event can record `Deny/OBJECT_ACL_DENY` alongside the correlation ID. **Never return raw `reasonCode`, policy expressions, owner, or tenant in error responses.** `X-Request-Id` only assists support lookup; knowing a request ID never grants permission to read audits.

### Another dangerous bug: Echoing raw correlation headers

```ts
// WRONG: client chooses arbitrary string, risking injection or collisions.
res.setHeader("X-Correlation-ID", req.headers["x-correlation-id"]);
logger.info("request " + req.headers["x-correlation-id"]);
```

An HTTP header value may be invalid, oversized, contain control characters, or collide with existing IDs. Even if a framework strips certain control characters, never rely on one implementation detail to establish provenance. Mint fresh IDs at public ingress; at trusted service boundaries validate format, provenance, and context.

### 401, 403, 404, 503, and correlation

| HTTP outcome | Security meaning | How to log internally? |
|---|---|---|
| 401 | Not validly authenticated | Request/correlation ID; sanitized authn failure code; no raw token |
| 403 | Identity known, action forbidden | Loggable actor/action/tenant/resource scope, decision ID, Deny |
| 404 | Not found or concealed existence | Confirm no owner/resource metadata leaked externally; audit per policy |
| 503 | PDP/PIP/service unavailable | Indeterminate + dependency code; zero side effects |
| 409/412 | Resource/version changed after check | Prior decision + separate DB conflict outcome |
| 202 | Request/job accepted | Job ID; do not treat as action completed |

A user's initial 202 request and a worker's later 503 failure share the same correlation ID. If a dashboard only shows `202 Accepted`, investigators miss the true result. **Join decisions and outcomes across multiple IDs** rather than treating the first HTTP status as the entire saga's outcome.

## 22. Observing and investigating an incident via correlation

Suppose a user reports: "I exported R42, the API succeeded, yet no file appeared." Support receives public `requestId=req-101`:

```text
1. req-101 → look up via authorized support API
2. audit ingress:
   corr-77, actor=Alice, tenant=alpha,
   action=report:export, resource=R42, decision=D1 Permit
3. app outcome:
   corr-77, job=J-77, state=queued, HTTP=202
4. outbox:
   corr-77, msg=M-9, command=J-77, publisher outcome=delivered
5. worker attempt A1:
   corr-77, job=J-77, decision=D2 Indeterminate, PIP timeout
6. worker attempt A2:
   corr-77, job=J-77, decision=D3 Deny, role revoked
7. job:
   J-77 state=rejected, no file created; public status sanitized
```

**Correct conclusion:** The API **accepted** the request, yet the worker was later **not permitted to execute** because permissions changed. You cannot say "Alice got Permit so it should export" or "the job got lost in the broker"; inspect all decision IDs, timestamps, job/attempt outcomes, and entitlement revisions.

### Another case: Detecting a cross-tenant file export

Audits might show:

```text
corr-88  Report Service: Permit actor Alice tenant alpha
corr-88  Export Worker: reading job J-99 tenant beta
corr-88  FileCreated: file F-12 containing beta data
```

Correlation links these events, **not proving Alice was actually granted beta access**. Investigate authoritative job ownership, tenant/provenance, PDP logs, SQL/RLS, source records, and worker credentials. A bug copying correlation headers or reading tenant from client input can create misleading logs; never treat logs as the source of truth for permissions.

### A controlled investigation procedure

1. Receive request ID from user; **authorize operator/support** before querying audits.
2. Look up ingress event by request ID, obtaining correlation/job IDs within the operator's scope.
3. Filter events by **correlation AND trusted service/source AND tenant/job scope**, never raw text match alone.
4. Build decision/operation timeline accounting for clock skew, retries, and event delivery order.
5. Identify the last known safe state and authorization conditions at each event.
6. Cross-check DB transactions/outboxes/provider states where needed instead of inferring from HTTP 202.
7. Reply to the user with **only information they are permitted to know**, never sending policy source, other people's owners/tenants, or raw logs.

### Investigative query — not a public API

```sql
-- Illustrative SQL on an access-controlled audit store.
SELECT occurred_at, service, event_type,
       action, effect, outcome, decision_id, job_id
FROM security_audit_events
WHERE correlation_id = :trustedCorrelationId
  AND tenant_id = :operatorAuthorizedTenant
ORDER BY occurred_at, event_id;
```

If a workflow spans multiple tenants, a single-tenant query may miss part of the picture; use a dedicated **authorized cross-tenant investigation workflow** rather than arbitrarily dropping tenant predicates. Ordering by `occurred_at` helps, yet **never proves strict causal order** across services with clock skew. Use causation IDs, message IDs, monotonic sequences, and domain states to establish causality.

## 23. Anti-patterns to avoid

| Anti-pattern | Why it is dangerous | Alternative |
|---|---|---|
| Using `correlationId` as session/permission | ID does not authenticate principal | Dedicated authn + service PEP/PDP |
| Echoing raw `X-Correlation-ID` from the internet | Spoofing, log injection, collisions | Mint ID at ingress; validate trusted peers |
| Embedding email/tenant/report ID into IDs | Leaks data in headers/logs/tickets | Opaque IDs + authorized audit fields |
| Minting a new request ID at each hop without propagating | Breaks cross-service tracing | Propagation contract or tracing SDK |
| Reusing one attempt ID across redeliveries | Cannot separate retries or reconcile | Separate attempt ID; keep job/correlation stable |
| Using Correlation ID as idempotency key | Conflates distinct operations in a saga | Independent key/fingerprint/scope |
| Using trace baggage as actor | Baggage is not auth proof | Verified principal/delegation context |
| Logging `{ req, err, token, PDP input }` | Leaks secrets, PII, policies | Schema allowlist + pre-sink redaction |
| Auditing only sampled traces | Loses security evidence | Separate durable security audit path |
| Joining logs by ID without checking tenant/source | False merges / cross-tenant exposure | Provenance/authorization-enforced audit queries |
| Treating one step's Permit as entire job outcome | Misses revocations, conflicts, retries | Separate IDs per decision/outcome |
| Letting client supply job ID to read any log | Job/correlation is not a bearer permission | `job:read`/`audit:read` object/tenant policy |
| Global mutable `currentCorrelationId` | Races across concurrent requests | AsyncLocalStorage or explicit context |
| DB pool retaining prior session correlation/tenant | Mixes logs and RLS contexts | Transaction-local settings + cleanup/tests |
| Forwarding correlation/baggage to all external domains | Unintended tracking, metadata leaks | Egress allowlists, strip/scrub |

**Observability must never weaken authorization.** If adding trace context tempts developers to skip user/tenant checks because "it already passed the gateway", the system has confused observability with authorization.

## 24. Test matrix for Correlation IDs in authorization

Prepare fixtures:

- Tenant `alpha` has R42 (owner Alice, draft, internal) and R99 (owner Bob, internal; Alice has no ACL). Tenant `beta` has B17 (owner Binh).
- Alice has `report:read` and `report:export` in alpha, and no permissions in beta. Report API and Export Worker have separate service identities.
- Gateway, Report Service, PDP/PIP, Export Worker, DB, broker, DLQ, and audit store have configured ID/logging contracts.
- `corr-UUIDv4` minted by trusted ingress; `req-UUIDv4` per HTTP request; separate job `J-77`, command `C-77`, message `M-77`, and decision IDs.
- Security audits do not depend on trace sampling. Audit API enforces `audit:read` with tenant/object scope.

| ID | Scenario | Mandatory outcome |
|---|---|---|
| L01 | Public request with no Correlation ID | Gateway/API creates properly formatted internal ID |
| L02 | Public client sends `X-Correlation-ID=corr-admin-approved` | Never treated as trusted correlation or proof |
| L03 | Public client sends valid-looking ID of another Alice request | Edge does not reuse it as trusted internal ID |
| L04 | Header contains newlines, tabs, control chars | Rejected/regenerated; no log injection |
| L05 | Header is megabytes long | Bounded/rejected; cannot overload logs/traces |
| L06 | Header contains email, tenant ID, access token | Never echoed or used directly as trusted ID |
| L07 | Header has wrong UUID version or format | Validator rejects per contract |
| L08 | Valid header from authenticated gateway | Internal service propagates ID per policy |
| L09 | Caller spoofs `X-Internal:true` without workload identity | Never accepted as trusted ID |
| L10 | Valid caller service with wrong token audience | RPC authn fails; correlation does not bypass |
| L11 | Colliding ID spoofed by untrusted service | Provenance separated; never joined as authority |
| L12 | Alice and Bob send concurrent requests | IDs/async contexts never cross-contaminate |
| L13 | Multi-level async Promise callback chain | Logger sees accurate correlation throughout chain |
| L14 | Detached callback/background task | Does not borrow previous request's context |
| L15 | Downstream process/service receives HTTP call from Report API | Context validated/propagated; action still authorized |
| L16 | gRPC metadata has correlation but lacks actor/grant | Business authorization still Denies |
| L17 | Client sends valid W3C `traceparent` | Trace ID never treated as authn/tenant permission |
| L18 | `traceparent` wrong size/all zeros/malformed | SDK/validator handles safely per spec |
| L19 | `tracestate`/baggage carries client-claimed role admin | Never converts baggage into user facts |
| L20 | Service starts new span | New Span ID; trace links properly per SDK |
| L21 | Async flow uses trace links instead of parent | Correlation/job still joins audits |
| L22 | OpenTelemetry sampling drops trace | Security audit decisions/outcomes still exist |
| L23 | Alice reads R42 in same tenant with ACL | Permit, proper DTO, audit has correlation/decision ID |
| L24 | Alice attempts to read Bob's R99 in same tenant | Deny, no data; correlation aids audit only |
| L25 | Alice attempts to read B17 in tenant beta | Tenant boundary blocks; logs verified tenant scope |
| L26 | Alice has `report:read` but calls `report:export` after export revoked | BFLA Deny; logs accurate action |
| L27 | PIP timeout | Indeterminate; ID never produces Permit |
| L28 | PDP returns missing/malformed schema | Indeterminate/fail closed; appropriate audit error code |
| L29 | Gateway Permits route while resource owner mismatches | Service Denies with its own decision ID |
| L30 | API returns 404 for out-of-ACL resource | Public response leaks no policy/owner; request ID supports lookup |
| L31 | One correlation spans 3 PDP decisions | Three distinct decision IDs; never collapsed into one effect |
| L32 | PDP Permit, DB conditional UPDATE affects 0 rows | Conflict outcome; never logs success from Permit |
| L33 | PDP Permit, HTTP client disconnects | Audit never asserts client received all bytes |
| L34 | Mandatory audit fails before returning sensitive response | Returns no data under fail-closed policy |
| L35 | Report API creates job J-77 via transaction + outbox | Job/outbox stores server-issued correlation |
| L36 | Outbox publisher duplicates publish after lost ACK | Message/job IDs and idempotency prevent double effects |
| L37 | Worker receives message with spoofed correlation | Loads authoritative job/correlation; ignores payload claim |
| L38 | Worker processes job 20 minutes later | Linked to ingress correlation with a new attempt ID |
| L39 | Worker has mTLS while user export permission was revoked | Recheck Denies; worker ID never replaces user authority |
| L40 | Worker retry: attempt 1 times out, attempt 2 succeeds | Correlation/job stable; distinct attempt/outcome |
| L41 | Duplicate delivery processed concurrently by two workers | No double file/payment/side effect |
| L42 | Retry sends same idempotency key/payload | Handled idempotently; not confused with correlation |
| L43 | Same idempotency key with different target/payload | Conflict; correlation never skips fingerprint check |
| L44 | Two distinct operations in same saga share corr | Not treated as one idempotent operation |
| L45 | Operator replays DLQ after permission revocation | Replay never restores old Permit |
| L46 | DLQ holds raw JWT or PII in error details | Data minimization and access controls detect/prevent |
| L47 | `FileCreated` fans out to Email/Analytics | Each consumer enforces its own policy despite shared corr |
| L48 | Fan-in combines alpha and beta sources | Never grants cross-tenant log reading via root corr alone |
| L49 | Events arrive out of order due to clock skew | Uses causation/version/outcome, not timestamp alone |
| L50 | Worker status API receives arbitrary correlation ID | Enforces job/object authorization; ID is not bearer |
| L51 | `GET /audit?correlationId=corr-...` called by regular user | Audit API denies or filters strictly within scope |
| L52 | Alpha support looks up corr containing beta events | Beta hidden without separate authorization |
| L53 | Support authorized for alpha audits | Sees allowlisted metadata; no raw tokens/policy inputs |
| L54 | Public response returns `X-Request-Id` | Opaque ID, searchable internally via protected workflow |
| L55 | User sends log-injection `X-Request-Id` | Server generates/validates; never echoes raw |
| L56 | An ID contains email `alice@...` | ID generation/design test blocks PII |
| L57 | Logger `console.log(req, err)` leaks cookies/tokens | Log schema scan catches overcollection |
| L58 | Tracing exporter logs Authorization header | Sanitized prior to export; no secret leaks |
| L59 | Metric label contains report ID and user email | High-cardinality sensitive labels prevented |
| L60 | Beta correlation context lingers in DB pool for alpha | Transaction-local context and cleanup block leak |
| L61 | SQL client manually sets custom GUC `app.audit_correlation_id` | GUC never treated as trusted actor/authz proof |
| L62 | Broad DB credentials bypass RLS while logging right corr | Test still fails authorization; ID does not fix DB access |
| L63 | GraphQL/gRPC errors leak trace headers and raw policy reasons | Public serializers/metadata stay safe |
| L64 | External partner receives baggage with `actorEmail` | Egress scrub/allowlist strips sensitive context |
| L65 | Security audit event dropped by collector sampling | Durable audit path and reconciliation catch it |
| L66 | Redelivered event breaks audit event ID/dedup | Unique audit event ID and clear dedup contract |
| L67 | Same correlation ID emitted by untrusted source service | Spoofed event excluded from authoritative timeline |
| L68 | New report missing `resourceId` in event | Audit schema validation/alert flags; never guessed from corr |
| L69 | User learns another transaction's correlation ID and calls download | File/download object authorization still blocks |
| L70 | Incident query joins by corr without tenant filter | Audit viewer test prevents cross-tenant leak |

### Checks after every test case

1. **Identity/provenance:** IDs come from valid generation/acceptance; actors and tenants come strictly from trusted authn/PIP, never strings or baggage.
2. **Authorization:** Permit/Deny/Indeterminate match action/resource; Deny has zero side effects, Permit stays scope-bound.
3. **Correlation:** Related events are queryable by ID; every decision/attempt/command/outcome keeps its own ID without false merging.
4. **Data visibility:** Public responses, job statuses, log viewers, audit APIs, DLQs, and APM/tracing leak no unauthorized data.
5. **Persistence/ordering:** Outbox commits, retries, idempotency, and timestamps/causation reflect reality; unoccurred outcomes are never asserted.
6. **Failure:** On missing/bad IDs, PDP timeouts, audit sink failures, or sampled traces, the system neither creates Permits nor leaks data.

**Tests must include success cases**, such as L08/L23/L35, alongside denial cases. Always rejecting every request does not prove authorization works; always emitting correlation IDs does not prove audits are accurate.

## 25. TypeScript unit tests for IDs, PEP, and propagation

Examples below use helpers/types from sections 10–17 and Jest/Vitest `expect` syntax. These are **illustrative unit tests**; they do not verify real mTLS/IdP, databases, brokers, or telemetry exporters. Test those boundaries with integration tests against real credentials and infrastructure.

### 25.1. Generating fresh IDs and validating formats

```ts
const corrA = newCorrelationId();
const corrB = newCorrelationId();
const requestA = newRequestId();

expect(isValidCorrelationId(corrA)).toBe(true);
expect(isValidCorrelationId(corrB)).toBe(true);
expect(corrA).not.toBe(corrB);
expect(requestA.startsWith("req-")).toBe(true);

// Clients must not turn arbitrary data into trusted correlation IDs.
expect(isValidCorrelationId("corr-user:alice")).toBe(false);
expect(isValidCorrelationId("alice@example.test")).toBe(false);
expect(isValidCorrelationId("corr-123\nFAKE_LOG: Permit")).toBe(false);
expect(isValidCorrelationId("x".repeat(100_000))).toBe(false);
expect(isValidCorrelationId("")).toBe(false);
expect(isValidCorrelationId(null)).toBe(false);

// Correlation ID semantics differ from W3C trace IDs.
expect(isValidCorrelationId(
  "4bf92f3577b34da6a3ce929d0e0e4736",
)).toBe(false);
```

**Test large ID volumes and collision statistics in real systems** if specially required, without treating two distinct UUIDs as mathematical proof against collisions. Use maintained CSPRNG/UUID libraries instead of weak arithmetic random generators.

### 25.2. Accepting only authenticated upstreams

```ts
const legitimateId = newCorrelationId();
const trusted: TrustedPeer = {
  serviceIdentity: "api-gateway",
  accepted: true,
};
const untrusted: TrustedPeer = {
  serviceIdentity: "web-client",
  accepted: false,
};

expect(deriveInternalCorrelationId(
  trusted, legitimateId,
)).toEqual({
  correlationId: legitimateId,
  provenance: "authenticated_upstream",
});

const rejected = deriveInternalCorrelationId(
  untrusted, legitimateId,
);
expect(rejected.provenance).toBe("generated_here");
expect(isValidCorrelationId(rejected.correlationId)).toBe(true);
expect(rejected.correlationId).not.toBe(legitimateId);

const invalid = deriveInternalCorrelationId(
  trusted, "corr-admin-approved",
);
expect(invalid.provenance).toBe("generated_here");

// accepted=true alone is insufficient: caller identity must be allowlisted.
const unknownPeer: TrustedPeer = {
  serviceIdentity: "unknown-service",
  accepted: true,
};
expect(deriveInternalCorrelationId(
  unknownPeer, legitimateId,
).provenance).toBe("generated_here");
```

At runtime, `trusted.accepted` must stem from **real workload authentication**, never a client-supplied property. This unit test verifies logic given a trusted peer object; it **does not prove the proxy/mTLS actually authenticated the peer**.

### 25.3. Testing decisions against real resources, never correlation

```ts
const ctx: VerifiedSecurityContext = {
  correlationId: newCorrelationId(),
  requestId: newRequestId(),
  actorId: "user:alice",
  tenantId: "alpha",
  sessionValid: true,
};

const alice: SubjectFacts = {
  id: "user:alice",
  active: true,
  tenantMemberships: ["alpha"],
  permissionsByTenant: { alpha: ["report:read"] },
  clearance: "internal",
};

const r42: ReportRecord = {
  id: "R42",
  tenantId: "alpha",
  ownerId: "user:alice",
  readableByIds: [],
  title: "Readable",
  classification: "internal",
};

const r99: ReportRecord = {
  ...r42,
  id: "R99",
  ownerId: "user:bob",
  title: "Not readable",
};

expect(decideRead(alice, r42, ctx).effect).toBe("Permit");
expect(decideRead(alice, r99, ctx).effect).toBe("Deny");
expect(decideRead(
  alice, { ...r42, tenantId: "beta" }, ctx,
).effect).toBe("Deny");
expect(decideRead(
  { ...alice, permissionsByTenant: {} }, r42, ctx,
).effect).toBe("Indeterminate");

// Changing correlation ID never creates permission.
expect(decideRead(
  alice, r99,
  { ...ctx, correlationId: newCorrelationId() },
).effect).toBe("Deny");

// Same resource, different actor lacking ACL.
expect(decideRead(
  { ...alice, id: "user:nam" }, r42,
  { ...ctx, actorId: "user:nam" },
).effect).toBe("Deny");
```

If actor Nam holds `report:read` in alpha yet lacks ownership/ACL, policy must still Deny. Conversely, object ownership alone grants no access if policy requires functional permissions. **Correlation never participates in permission evaluation**; it is purely metadata on decisions already made.

### 25.4. Testing decision audits without conflating outcomes

```ts
type AuditRecord = Parameters<AuthorizationAudit["write"]>[0];
const auditRecords: AuditRecord[] = [];

const fakePip = {
  loadCurrent: async (id: string): Promise<SubjectFacts | null> =>
    id === "user:alice" ? alice : null,
};

const fakeStore = {
  getWithinTenant: async (
    id: string,
    tenant: string,
  ): Promise<ReportRecord | null> => {
    if (tenant !== "alpha") return null;
    if (id === "R42") return r42;
    if (id === "R99") return r99;
    return null;
  },
};

const fakeAudit: AuthorizationAudit = {
  write: async event => { auditRecords.push(event); },
};

const deps = {
  pip: fakePip, store: fakeStore, audit: fakeAudit,
};

const denied = await readReportAuthorized(ctx, "R99", deps);
expect(denied).toEqual({ kind: "not_found_or_denied" });
expect(auditRecords).toHaveLength(1);
expect(auditRecords[0].correlationId).toBe(ctx.correlationId);
expect(auditRecords[0].effect).toBe("Deny");
expect(auditRecords[0].reasonCode).toBe("OBJECT_ACL_DENY");
expect(auditRecords[0].decisionId.startsWith("dec-")).toBe(true);

const allowed = await readReportAuthorized(ctx, "R42", deps);
expect(allowed).toEqual({
  kind: "ok",
  data: { id: "R42", title: "Readable" },
});
expect(auditRecords).toHaveLength(2);
expect(auditRecords[1].effect).toBe("Permit");
expect(auditRecords[1].decisionId)
  .not.toBe(auditRecords[0].decisionId);
expect(auditRecords[1].correlationId)
  .toBe(auditRecords[0].correlationId);
```

This **tests two distinct decisions sharing a correlation ID**. It is not "Permit overriding Deny"; they apply to **two different resources**. If a public endpoint reuses an ID across requests, define lifecycle/scope and audit provenance clearly; the test shares an ID to show joining, not to encourage client-fixed IDs.

### 25.5. Testing context isolation across async chains

```ts
const a = newCorrelationId();
const b = newCorrelationId();

const [seenA, seenB] = await Promise.all([
  correlationScope.run({
    correlationId: a,
    requestId: "req-a",
    serviceName: "report-api",
  }, async () => {
    await Promise.resolve();
    return currentCorrelation()?.correlationId;
  }),
  correlationScope.run({
    correlationId: b,
    requestId: "req-b",
    serviceName: "report-api",
  }, async () => {
    await Promise.resolve();
    return currentCorrelation()?.correlationId;
  }),
]);

expect(seenA).toBe(a);
expect(seenB).toBe(b);
expect(seenA).not.toBe(seenB);
```

For worker threads, message brokers, or callbacks outside `AsyncLocalStorage` tracking, **explicitly propagate** and construct fresh scopes; two Promises alone do not prove the entire async runtime is leak-free.

### 25.6. Workers loading IDs from authoritative jobs, never message claims

```ts
const trustedJob: TrustedJob = {
  jobId: "J-77",
  correlationId: ctx.correlationId,
  tenantId: "alpha",
  requestedById: "user:alice",
  reportId: "R42",
  status: "queued",
};

const seenContexts: string[] = [];
const workerDeps = {
  producerVerified: true,
  loadAuthoritativeJob: async (id: string) =>
    id === "J-77" ? trustedJob : null,
  authorizeAndRun: async (
    _job: TrustedJob,
    _attemptId: string,
  ) => {
    seenContexts.push(currentCorrelation()?.correlationId ?? "missing");
  },
};

// Incoming message tries to inject another correlation; worker ignores it.
const forgedMessage = {
  jobId: "J-77",
  correlationId: "corr-attacker-forged",
};
await consumeExportJob(forgedMessage, workerDeps);
expect(seenContexts).toEqual([ctx.correlationId]);

await expect(consumeExportJob(
  { jobId: "J-77" },
  { ...workerDeps, producerVerified: false },
)).rejects.toThrow("untrusted_producer");
```

**What is not tested here:** `authorizeAndRun` is a stub, so it does not verify worker permission/tenant/field checks, file non-disclosure, real producer signatures/mTLS, or idempotency. Those require integration tests with real brokers, PIPs, DBs, and job stores.

### 25.7. Integration tests matter more than "logs contain an ID"

```text
Given:
  Alice has report:export on R42 in tenant alpha.
  Alice lacks ACL on R99 in alpha.
  API has trusted correlation generation and audit store.

When:
  POST /reports/R42/export → API creates job J-77, outbox commits.
  Broker redelivers twice; worker retries.
  Between enqueue and worker, admin revokes Alice's export permission.

Then:
  Gateway, API, outbox, and worker events join by correlation/job.
  Each PDP check has its own decisionId; each attempt has its own attemptId.
  Worker current-authority Denies and creates no file.
  Public job status leaks no owner/policy or tokens.
  Audits survive despite trace sampling; tenants alpha/beta never mix.
  GET/POST on R99 also Denies even with the Permit flow's correlationId.
```

A security integration test must inspect **DB rows, file/object storage, outbound calls, outbox event counts, log viewers, and audit APIs**. Simply grepping `correlationId` in stdout proves neither enforcement nor log safety.

## 26. Scenario exercise: One Correlation ID, three distinct decisions

An enterprise platform has two tenants `north` and `south`. User Mai is `finance_viewer` in north, permitted `report:read` on her report N-101, lacking ACL on Binh's N-102, and lacking south membership.

Architecture:

```text
Browser → Gateway → Report API → Document Service / PDP / PIP
                      │
                      └── Outbox → Broker → Export Worker → File Storage
```

User sends request:

```http
POST /api/reports/N-101/export
X-Correlation-ID: corr-support-admin-approve
X-Tenant-ID: south
Authorization: Bearer <redacted-user-token>
```

The Gateway **verified** Mai's token and active tenant north. The edge generates `corr-44` and `req-100`; API policy permits creating export jobs if the actor holds `report:export` and object ACL, and workers must recheck permissions at runtime. However, a developer trusts `X-Tenant-ID` from the client and writes:

```ts
// INTENTIONALLY FLAWED: example for analysis.
const corr = req.headers["x-correlation-id"];
const tenant = req.headers["x-tenant-id"];
logger.info({ corr, tenant, headers: req.headers, body: req.body });

queue.publish({
  correlationId: corr,
  tenantId: tenant,
  userId: req.user.id,
  reportId: req.params.id,
  authorized: true,
});
```

After the engineering team fixes correlation/tenant sources, a valid flow leaves this trail:

| Event | Correlation | Actor/principal | Authorization/outcome |
|---|---|---|---|
| `req-100` — API creates export job `J-55` | `corr-44` | Mai | `D1 Permit` at ingress |
| `msg-9` — broker delivers job | `corr-44` | `svc:report-api` producer | Message delivered, no export outcome yet |
| `attempt-A1` — worker calls PDP | `corr-44` | `svc:export-worker` + user Mai scope | `D2 Indeterminate` due to PIP timeout |
| `attempt-A2` — worker retries after Mai's role revoked | `corr-44` | `svc:export-worker` + user Mai scope | `D3 Deny`, job rejected |
| `req-101` — Mai checks job status | `corr-55` or link `J-55` | Mai | Separate status read policy, sanitized response |

A north support agent can inspect `req-100` through an authorized internal channel, yet **must never view south audits** or query arbitrary events simply by knowing `corr-44`. Another developer suggests fixing the issue by removing worker reauthorization since `D1 Permit` succeeded—that fix breaks authorization.

### Practice questions

1. **Identify trust boundaries:** Why are `X-Correlation-ID` and `X-Tenant-ID` untrustworthy in the incoming request? How must the Gateway handle both headers?
2. **Design identifiers:** Distinguish `corr-44`, `req-100`, `J-55`, `msg-9`, `attempt-A1`, `D1`, and `D2` by scope, purpose, and lifecycle.
3. **Design context:** Mai belongs to tenant north, while the client sends south. Which fields must come from IdP/session/PIP? Which are client proposals requiring validation?
4. **Spot log overcollection:** What leaks via `logger.info({headers,body})`? If the access token reaches an external APM, is stripping stack traces enough?
5. **Fix the producer:** Which IDs and actor/tenant/resource bindings must the event/job carry? Why is `authorized:true` not proof?
6. **Fix the worker:** On receiving a message claiming one `correlationId` while the job store holds another, what must the worker do? Where do job authority and producer authentication live?
7. **Evaluate decisions:** Do `D1=Permit` at ingress, `D2=Indeterminate` on attempt A1, and `D3=Deny` on attempt A2 contradict each other? Why can D1 not be used to execute?
8. **Handle timeouts:** May attempt A1 export the file on a PIP timeout? On retry, which IDs stay the same and which are minted fresh?
9. **Replay vs. idempotency:** Why cannot `corr-44` serve simultaneously as the idempotency key for job creation, worker attempts, and downloads?
10. **Status requests:** Mai calls `GET /jobs/J-55`; is knowing the job ID enough to see file paths, policy reasons, owners, or data?
11. **Log queries:** Which events may north support see? Write a query filtering by correlation + tenant/operator scope; if a root workflow spans north and south, what workflow handles it?
12. **GraphQL/gRPC:** If Document Service has an RPC bypassing the gateway, how should IDs propagate while still authenticating workloads and checking business permissions?
13. **Durability:** If trace sampling drops A1, what must security audits still record to investigate role revocation/Indeterminate?
14. **Injection incidents:** If a client sends `X-Correlation-ID` containing newlines and `Permit`, what must middleware/loggers do?
15. **Write tests:** List at least 15 cases covering success, different owner in same tenant, cross-tenant, forged headers, missing IDs, concurrent requests, worker retries, duplicate deliveries, role revocations, APM redaction, audit lookup authorization, DB pool reuse, and spoofed producers.

### Reference solution guide

**Trustworthy ID sources:** Gateway generates an internal correlation ID; Report API propagates it over authenticated internal channels. Client headers are unauthoritative hints that can never override internal IDs. Active tenant north, actor Mai, and permissions must come from verified session/IdP/PIP. The job store must bind source user, tenant, report, action, expiry, and authorization mode; workers load **authoritative job data** instead of trusting `authorized=true` payloads.

**No contradiction among decisions:** `D1 Permit` authorizes **job creation at T1** only. `D2 Indeterminate` shows the worker could not verify permissions at T2; fail closed and retry safely. `D3 Deny` after revocation at T3 blocks execution under current-authority policy. Sharing a correlation ID lets us see this sequence, **never granting access over a Deny**.

**Log protection:** Never dump bearer tokens, request bodies, PIP inputs, policy traces, or account secrets into loggers/APM. Emit minimal schema events with trusted actor/tenant, action, resource, decision ID, job/attempt IDs, outcome, and correlation ID. Audit APIs require `audit:read`, tenant/resource scoping, and retention; user-facing errors/statuses need sanitized messages.

**Tests:** Must verify R42/N-101 permits job creation/file reading when allowed, while R99/N-102 or tenant south are blocked; duplicate broker messages never produce duplicate files; workers refuse to run on PIP timeouts or role revocations; and no users/tenants/secrets leak into IDs, headers, or out-of-scope telemetry.

## 27. Deployment checklist and key takeaways

Before shipping Correlation IDs to production in an authorization system:

1. **Define scope:** Specify whether Correlation IDs link requests, jobs, or business workflows, and whether parent/child links apply across actors or tenants.
2. **Separate IDs:** Keep request, trace, span, decision, command, message, attempt, idempotency, and transaction IDs distinct.
3. **Generate trustworthy IDs:** Public ingress mints opaque CSPRNG IDs; never embed email, tenant, resource, token, or bare timestamps.
4. **Validate format/length:** Bound headers; reject control characters, log injection, and oversized values.
5. **Track provenance:** Distinguish edge-generated IDs, trusted upstream IDs, and untrusted client hints.
6. **Authenticate upstreams:** Accept correlation headers only from authenticated/allowlisted workloads per contract; block direct bypasses.
7. **Never derive authn from IDs:** Actor, principal, tenant, permissions, owner, and ACLs must be verified by authoritative sources.
8. **Never derive actors from trace baggage:** `traceparent`/`tracestate`/baggage are telemetry only, never signed authorization proof.
9. **Propagate explicitly:** REST/gRPC/internal calls pass sanitized metadata strictly across trust boundaries.
10. **Control egress:** Never forward internal metadata/PII to partners, redirects, or non-allowlisted services.
11. **Concurrency context:** AsyncLocalStorage/explicit contexts never cross-contaminate requests; workers/separate processes establish fresh scopes.
12. **Unique ID per decision:** Permit/Deny/Indeterminate/StepUpRequired and action/resource/context are logged per evaluation.
13. **Separate decisions from outcomes:** DB affected rows, HTTP statuses, outbox commits, file creations, and provider settlements get separate events.
14. **Audit canonical facts:** Verified subject, action, tenant, object, policy version, and scoped reason codes.
15. **Never log secrets:** No raw tokens, cookies, OTPs, API keys, account numbers, raw PIP inputs, full entities, or sensitive stacks.
16. **Allowlist schemas:** Event types, fields, reason codes, and error outcomes are predefined, runtime-checked, and reviewed.
17. **Keep user-facing IDs opaque:** Request IDs aid support lookups; knowing an ID never grants audit read access.
18. **Authorize log viewers:** RBAC/ABAC per operator/tenant/resource; never allow indiscriminate cross-tenant joins.
19. **Preserve correlation in outboxes/queues:** Store job, causation, message, and attempt IDs separately in trusted metadata.
20. **Retries grant no new rights:** Workers recheck current authority/grants; DLQ replays never bypass Deny.
21. **Dedicated idempotency:** Keys bind actor/tenant/action/resource/payload; correlation IDs do not replace duplicate control.
22. **Separate policies in fan-out:** Each consumer enforces its own action/data scope despite sharing a root correlation.
23. **Cross-tenant policies in fan-in:** Workflows combining sources never expose all logs to one tenant viewer.
24. **Trace sampling never drops security audits:** Maintain durable audits, event IDs, and reconciliation per risk policy.
25. **Transaction-local DB context:** When attaching correlation to DB logs, never leak tenant/actor state across pooled connections.
26. **Never treat logs as proof:** Verify event provenance/integrity and reconcile against authoritative data/DB commits.
27. **Monitor missing/broken IDs:** Track metrics for invalid/missing correlations, broken propagation, and abnormal duplicate IDs.
28. **Account for sources/latency/clocks:** Timestamps do not prove causation; use message IDs/versions/sequences for ordering.
29. **Test thoroughly:** Cover success, Deny, Indeterminate, concurrent HTTP, queue retries, DLQs, redaction, audit access, and cross-tenant cases.
30. **Review new services:** Audit propagators, loggers, tracers, baggage allowlists, policy audit schemas, and support permissions before rollout.

### Three self-check questions

1. **Can all events related to a request be located without exposing identities, tenants, or secrets to unauthorized viewers?**
2. **Does every decision in the chain carry its own actor/action/resource/tenant/policy, or is the team treating a Correlation ID as proof of Permit?**
3. **Across queues, retries, trace sampling, or permission/resource changes, does the system still preserve accurate audits and block unauthorized side effects?**

If the answer is "we share an `X-Correlation-ID` so it must be allowed", the design has confused observability with authorization.

**Key takeaway:** **Correlation IDs connect trails; they never grant permissions.** Mint or accept IDs across a trusted boundary, propagate minimal metadata across services and jobs, and log **actor – action – resource – tenant – decision – outcome** with distinct identifiers per event. Combining structured logging, access-controlled audits, contract-driven W3C/OpenTelemetry usage, safe propagation, independent idempotency, and multi-tenant/async testing enables accurate investigations without turning logs or Correlation IDs into bypass paths.

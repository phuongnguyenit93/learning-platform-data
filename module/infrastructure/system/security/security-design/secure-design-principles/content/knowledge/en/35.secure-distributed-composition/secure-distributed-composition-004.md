# Identity and Authorization Across Services

## Learning Objectives

After this lesson, learners can:

- Distinguish **user identity**, **workload/service identity**, **authorization context**, and **observability context**, avoiding misusing one type as evidence for another.
- Draw **trust boundaries** across Client → Gateway → Service → Queue/Worker → Database or third-party flows, identifying who authenticates whom and where authorization decisions must be made.
- Choose appropriate context propagation patterns: verifying target-audience tokens, scoped token exchange, workload identity via mTLS, or asynchronous job references.
- Design authorization by actor, action, resource, tenant, and runtime conditions at the **enforcement point**, preventing *confused deputy*, privilege escalation, and inter-service authorization bypass.
- Handle expired tokens, revoked permissions, cache failures, policy engine outages, or retried/replayed requests safely.
- Write tests, audit events, and review criteria to ensure **security invariants** are not broken as the system scales, splits, or upgrades.

**Module context:** This lesson belongs to the *Secure distributed composition* chapter of the *Secure Design Principles* module. The principles of **least privilege, secure defaults, defense in depth, trust boundary identification, attack surface reduction, and fail-safe error handling** must be applied consistently along the entire path of a request. In distributed architectures, one service authenticating a request does not automatically give downstream services sufficient proof that all subsequent actions are valid.

## 1. Why Are Identity and Authorization Harder Across Multiple Services?

In a monolithic application, a single process can hold the session, user object, and permission check functions. When split into multiple services, that data traverses HTTP/gRPC, message brokers, background jobs, caches, and external systems. **Every time a boundary is crossed, trust in sender provenance and context must be re-evaluated.**

Consider a multi-tenant SaaS platform:

```mermaid
flowchart LR
    U["User / Mobile"] --> G["API Gateway"]
    G --> O["Order Service"]
    O --> B["Billing Service"]
    O --> Q[("Message Broker")]
    Q --> W["Export Worker"]
    B --> D[("Billing Database")]
    W --> S[("Object Storage")]
    O --> P["Policy Service"]
    B --> P
    W --> P
```

A tenant A user requests an invoice export. The Gateway authenticates the user, yet questions remain:

1. Does the Gateway pass the right identity to `Order Service`, and does it know the target service is trustworthy?
2. May `Billing Service` use its own privileges to read **any invoice** simply because `Order Service` sent the request?
3. Who verifies that the user is authorized to export tenant A's invoices at execution time?
4. After ten minutes in the queue, the user's permissions are revoked: which point-in-time permissions does `Export Worker` apply?
5. If the policy service times out or the token is no longer valid, how does the system respond?
6. Are logs and traces enough to distinguish **who requested**, **which service executed**, and **which policy governed the decision**?

Merely adding an `X-User-ID` header fails to answer these questions. Any component able to spoof or alter headers can mislead downstream services about identity.

### 1.1. A Single Request Can Carry Multiple Identities

A data export flow may simultaneously involve:

| Subject | Identity | Proper role |
| --- | --- | --- |
| User | `user_72` | Initiator or authorized principal |
| Gateway | `gateway-prod` | Workload authenticating external requests and forwarding per policy |
| Order Service | `order-service` | Workload sending requests to Billing |
| Billing Service | `billing-service` | Workload responsible for decisions and querying invoice data |
| Export Worker | `export-worker` | Workload processing jobs within granted scope |
| Storage provider | Dedicated identity/credential | Permits writing/reading only objects within granted scope |

**Workload identity is not user identity.** When `Order Service` calls `Billing Service`, two independent questions need answers: "Which service is calling?" and "For which user or purpose is this task permitted?" A legitimate service can still have bugs, be compromised, or act as an intermediary for unauthorized requests.

## 2. Distinguishing Authentication, Authorization, Delegation, and Correlation

### 2.1. Core Concepts

**Authentication** verifies identity evidence: a valid token, login session, workload attestation, mTLS with an issued identity, or another defined mechanism. It answers **who is calling**, within what scope and conditions.

**Authorization** decides whether an authenticated subject may perform a **specific action** on a **specific resource** within a **specific context**.

**Delegation** is granting a subject/service bounded authority to act for another subject under explicit scope and duration. Valid delegation must be verified by a trusted mechanism—not a self-asserted `on_behalf_of` field sent by the caller.

**Correlation context** such as `trace_id`, `request_id`, and `span_id` only connects events for observability. These values are not credentials and prove neither tenant, role, nor permission.

| Property | Question answered | Trusted source | Cannot infer |
| --- | --- | --- | --- |
| Workload identity | Which service/worker is connecting? | Workload auth/mTLS mechanism or verified token | End-user permissions |
| End-user identity | Which user authenticated? | Identity provider or policy-valid session/token | Access to all resources |
| Authorization decision | Which actor may do what to which target? | Policy enforcement point using trusted attributes | Every future decision stays valid |
| Delegated authority | Acting for whom, with what scope and expiry? | Verified token exchange/delegation or job grant | Broader rights than the delegating source |
| Trace/correlation ID | Which operations are operationally related? | Normalized telemetry | Identity or access rights |

### 2.2. Separating Channel Authentication from Business Authorization

mTLS can prove the peer holds `order-service`'s credential, yet does not prove `readInvoice(invoice_5)` is authorized. Likewise, a validly signed user token does not suffice to read another tenant's invoice.

A necessary condition for a service to process a sensitive operation:

```text
ALLOW(request) implies:
    verified_workload_caller(request)
    AND verified_user_or_delegated_authority_when_required(request)
    AND allowed_operation(request.actor, request.action)
    AND allowed_resource(request.actor, request.resource)
    AND verified_tenant_scope(request.actor, request.resource)
    AND policy_decision_is_fresh_enough_for_risk(request)
```

These are **illustrative necessary conditions**, not a sufficient formula for every system. Depending on business needs, you may also require approvals, recent MFA, record-count caps, or resource state confirmation.

## 3. Start From Security Invariants and Trust Boundaries

Before choosing frameworks, write down what **must always hold** even if services are split, queues are added, or libraries change.

| ID | Security invariant | Enforcement across hops |
| --- | --- | --- |
| **INV-IDENTITY** | Identities used for security decisions come only from verified evidence | Gateway, auth middleware, target service |
| **INV-AUTHZ** | Sensitive operations execute only when authorized by actor, action, resource, and conditions | Enforcement point at resource-owning service |
| **INV-TENANT** | No unauthorized cross-tenant reads/writes on any access path | Policy, query/data layer, cache, queue, export |
| **INV-LEAST-PRIVILEGE** | Workload and delegated rights are no broader than task requirements | IAM, scope, token audience, DB grants |
| **INV-FAIL-SAFE** | Without a trusted authz decision, the system never defaults to `allow` | Timeouts, retries, cache policy, policy engine |
| **INV-AUDIT** | Actor, executing service, action, and outcome are traceable for critical operations | Integrity- and permission-protected audit events |
| **INV-NO-SECRET-LEAK** | Credentials and sensitive data never enter out-of-scope logs/traces, messages, or responses | Instrumentation, error handling, exporters |

Each invariant needs an owner, an enforcement component, negative test cases, and defined behavior when dependencies fail.

### 3.1. Enumerating Boundaries in a Real System

| Boundary | Data typically crossing | Questions to resolve |
| --- | --- | --- |
| Internet → Gateway | Cookies, tokens, request body, headers | Is the token valid? Who controls each header? |
| Gateway → Service | User context, token, route, request ID | Which services may receive it? Does Gateway strip client headers? |
| Service → Service | Workload credentials, delegated token, resource ID | Are caller and end user authorized for the operation at target? |
| Service → Queue | Job metadata, object reference, identity | Is producer authorized to create the job? Can message be altered/replayed? |
| Queue → Worker | Message, correlation ID, job ID | Have permissions expired or been revoked? Where does worker check scope? |
| Service → Database/Cache | Queries and cache keys | Are tenant and field-level permissions truly enforced? |
| Service → Vendor | API keys, payloads, webhooks | Which data and rights leave the org? How are callbacks verified? |

An internal network does not make every hop trustworthy. A service in the same cluster can be compromised; messages in a multi-team topic can come from unauthorized producers; a new gateway route might omit middleware.

## 4. Identity Propagation Patterns Across Services

No single identity propagation pattern fits every architecture. Choose based on **trust agreements, recipients, scope, revocation capability, and token-exposure risk**.

### 4.1. Passing the User's Token to the Target Service

In some systems, the target service directly validates a token issued for **its own audience** or configured for acceptance under an authentication contract.

Pros: the target service sees subject info and can check permissions. Risks: token exposure across multiple hops, audience mismatches, overly broad scopes, or intermediate services reusing tokens elsewhere.

Critical conditions:

- Receiving service **verifies the token**, including issuer, audience, validity window, signature, or token lookup via a defined mechanism.
- Tokens are only sent to permitted destinations; never write them to logs, traces, baggage, URLs, or unprotected messages.
- Scopes and permissions are kept narrow; never default all services to accept one access token for all audiences.
- If tokens are opaque, use introspection or appropriate issuer checks; never assume every token is a JWT.

### 4.2. Token Exchange or Targeted Delegation (*On-Behalf-Of*)

When the initial token targets only the gateway/service A, an option is **token exchange or delegated tokens** for service B, if the identity infrastructure supports it. The new token carries audience B with appropriate scope and lifetime.

```mermaid
sequenceDiagram
    participant U as User
    participant G as Gateway
    participant A as Service A
    participant I as Identity/Token Service
    participant B as Service B
    U->>G: Access token for public API
    G->>G: Authenticate and check gateway policy
    G->>A: Request with normalized context
    A->>I: Request delegated token for B, narrow scope
    I->>I: Check policy and exchange permissions
    I-->>A: Short-lived token, audience B
    A->>B: mTLS/workload auth + token for B
    B->>B: Verify caller, token, resource permissions
    B-->>A: Scoped result
```

**Token exchange is not safe by default.** Verify the identity performing the exchange, delegable permissions, original actor, audience, scope, lifetime, and anti-escalation guarantees. A service must never be allowed to mint an `"admin"` token simply by setting a `subject` field.

### 4.3. Workload Identity and Target-Service Authorization

For user-independent tasks (e.g., an authorized scheduler generating summary reports), the target service can verify **workload identity and role/service policy**. Permissions granted to workloads must reflect job scope, not `"superuser"` rights just for residing on the internal network.

If work acts on a user's behalf, workload identity alone is insufficient: you also need a delegated grant, job record, or mechanism proving the task is authorized.

### 4.4. Pattern Selection Table

| Pattern | When appropriate | What to avoid |
| --- | --- | --- |
| Audience-matched user token | Target service is designed to receive and verify tokens directly | Forwarding same-scoped tokens to every service |
| Token exchange/delegation | Multiple APIs with distinct audiences requiring on-behalf-of access | Minting tokens exceeding user rights or skipping exchange verification |
| Workload-only | Service jobs running under bounded system permissions | Using service privileges to execute arbitrary user-requested actions |
| Job record/authorization grant | Asynchronous processing with queues and retries | Blindly trusting actor, tenant, and role inside queue messages |
| Correlation ID | Linking traces/logs across hops | Using request ID/trace ID as credentials |

## 5. Context Verification at Gateway and Target Service

### 5.1. The Gateway Is Not the Sole Barrier

A gateway can authenticate external requests, rate limit, and block invalid paths. Yet the **resource-owning service** usually has the full context needed for object-level permission checks.

For example, `GET /invoices/123`: the gateway knows the actor is logged in, yet only Billing Service knows which tenant owns invoice 123, its state, and what valid relationship the actor has with it.

A solid design typically includes:

1. Gateway verifies external credentials and strips client-set sensitive identity headers.
2. Gateway/service A forwards context only over an authenticated internal protocol.
3. Billing Service verifies the calling service's identity and authorization evidence tied to the end user or delegated grant.
4. Billing Service evaluates actor/action/resource/tenant and constrains data-layer queries.
5. Billing Service returns only permitted data fields.

**Never** assume "the request passed the gateway, so it may read any resource." Direct calls from another workload, stale jobs, or misconfigured routes can bypass the gateway.

### 5.2. Header Spoofing Risk

Dangerous pattern:

```http
GET /invoices/123 HTTP/1.1
Host: billing.internal
X-User-Id: administrator
X-Tenant-Id: tenant_B
X-Role: finance-admin
```

If Billing Service directly relies on these headers for authorization, clients or compromised services can self-assert permissions. An `.internal` hostname suffix does not authenticate header contents.

Mitigations:

- Strip/overwrite privileged external headers before building internal context.
- Authenticate the sending hop and accept context only from permitted sources.
- If forwarding an internal identity assertion, protect its integrity and verify its signing/auth source, audience, and expiry.
- Even from a valid context source, the target service **must still perform resource-level authorization**.

### 5.3. Separating Identity Context from Tracing Context

A valid `traceparent` header can be set by any caller. `baggage: tenant=tenant_A,role=admin` is merely a string carried with the trace; it proves neither that the actor belongs to tenant A nor holds admin rights.

- `trace_id`/`request_id`: correlate events; never decide `allow`.
- Business `tenant_id`: derived from verified token/session and evaluated resource relationships.
- `role`: derived from a trusted authority, currently active and properly scoped.
- `purpose`: if used in policy, must be verified for the actor and business flow rather than trusting client-supplied fields.

## 6. Authorization Must Bind to Action, Resource, and Context

### 6.1. Role Is Only One Input

Checking `role === "finance"` can be overly broad. In multi-tenant SaaS, you need at least:

- **Subject:** which actor or delegated principal?
- **Action:** read, edit, delete, approve, or export?
- **Resource:** which invoice, record, or record set?
- **Tenant/scope:** which organization, project, or owner scope?
- **Context:** resource state, timestamp, revoked permissions, approval step, or risk signals.

RBAC (role-based access control) suits broad permission groups. ABAC (attribute-based access control) evaluates attributes; ReBAC (relationship-based access control) checks actor-to-resource relationships. These can be combined, provided **attribute sources are trustworthy and decisions are actually enforced**.

### 6.2. PDP, PEP, and Check Placement

**Policy Decision Point (PDP)** evaluates policy. **Policy Enforcement Point (PEP)** blocks or permits operations based on that decision.

```mermaid
flowchart TD
    R["Request to Billing Service"] --> V["Authenticate caller + delegated identity"]
    V --> E["PEP: check action/resource"]
    E --> P["PDP: evaluate policy"]
    P -->|deny / unknown| X["Return non-leaking error"]
    P -->|allow + scope| Q["Query scoped by tenant, fields, and permissions"]
    Q --> D[("Billing DB")]
    D --> O["Filtered response"]
```

PEPs must sit on **every execution path** that reads or writes data—including batches, exports, admin APIs, and caches. If gateway policy is the first layer, services still need object-level enforcement. For per-record permissions, database queries and row/column policies provide an extra defense layer.

### 6.3. Permission Decisions Do Not Persist Forever by Default

Authorization can change because:

- User roles are revoked or users leave an organization.
- Resources change ownership or tenant.
- Sessions or tokens expire.
- Policies are updated.
- Scheduled jobs execute hours after creation.

An `allow` decision by service A at initiation does not authorize service B to run arbitrary actions indefinitely. Designs must specify **evaluation timing**, validity duration, and delegation models.

## 7. Avoiding Confused Deputy and Privilege Escalation

**Confused deputy** happens when a highly privileged component is manipulated into executing an unauthorized action on behalf of a lesser-privileged caller.

### 7.1. Example: Service With Over-Broad Database Rights

Suppose Export Service holds DB credentials capable of reading all tenants. A tenant A client calls:

```json
{
  "tenant_id": "tenant_B",
  "invoice_ids": ["inv_810", "inv_811"]
}
```

The service only checks that the client is logged in, then uses its own credentials to query tenant B. The service becomes an abused *deputy*: the user lacked read rights, yet the service possessed them and acted on the user's behalf.

Defenses:

1. Verify actor/tenant from trusted context; never treat the target tenant as the authenticated tenant.
2. Authorize the actor for **export** on the specific set of invoices.
3. Constrain queries by verified tenant and scope; use database policies for added depth where possible.
4. Bound Export Service privileges by workload and task; avoid defaulting to an all-privileged DB account.
5. Separately verify download rights after export, since object storage is a new boundary.

### 7.2. Never Trust Self-Asserted Authorization from Calling Services

For instance, service A sends:

```http
X-Authorized: true
X-User-Id: user_72
X-Scope: invoices:all
```

Even if A authenticates as a valid workload, B has no proof from these three headers that the user is permitted to view invoices. B may accept a **protected delegated assertion** from an agreed-upon authorization system, yet must still verify issuer, audience, scope, and resource conditions.

Never forward `"already_authorized": true` as a permanent pass; audits also require verifiable evidence.

### 7.3. SSRF and Internal-Privilege Services

A service accepting user-provided URLs to fetch content can be exploited to call internal APIs under the service's own identity—another variant of confused deputy abuse.

If URL fetching is required:

- Allow only permitted targets or enforce explicit egress policies.
- Control redirects and destination resolution; protect metadata endpoints and internal network ranges per threat model.
- Never automatically attach service tokens/credentials to client-chosen destinations.
- Limit response size, timeouts, and content types.
- Never treat fetched output as authorization proof elsewhere.

## 8. Designing Workload Identity and Service-to-Service Connections

### 8.1. mTLS Is Channel Proof; Bind Identity and Policy

mTLS lets two parties authenticate certificates within a configured trust relationship. With workload identity, verify the certificate/identity belongs to an authorized service, validity window, issuance policy, revocation/rotation capability, and caller authorization for the target endpoint.

**Having mTLS does not mean every service may call every endpoint.** Restrict service-to-service permissions by action/API and environment. Staging certificates must not work in production by default.

### 8.2. Workload Tokens and Audience

A service may use a token issued for the target service. The receiver must verify at least protocol- and policy-mandated attributes, typically:

| Attribute | Meaning | Common mistake |
| --- | --- | --- |
| Issuer | Trusted token issuer | Accepting tokens from arbitrary issuers |
| Audience | Which API the token targets | Using service A's token to call B |
| Expiry/not-before | Validity interval | Accepting expired or premature tokens |
| Subject/client identity | Described workload or user | Confusing workload with end user |
| Scope/permission | Delegated actions | Over-broad scopes or skipping checks |
| Key/signature/introspection | Authenticity verification per format | Parsing claims and trusting without verification |

Never pick an algorithm based on untrusted token hints; configure verification libraries with fixed trust anchors/issuers and allowed algorithms. For JWTs, verify signatures and relevant claims; for opaque tokens, use issuer verification mechanisms. **Merely decoding token payloads is not authentication.**

### 8.3. Preventing Token Replay and Credential Leaks

- Use HTTPS/mTLS and limit token storage; never put access tokens into URLs, logs, traces, or raw queue payloads.
- Prefer short-lived credentials and narrow scopes; define key rotation, session revocation, and token-expiry handling.
- When binding tokens to clients/channels is required, pick a supported mechanism and verify it properly; plain bearer tokens can be reused if leaked.
- For state-mutating requests, pair token checks with idempotency and business replay protection; a valid token alone does not prevent replaying the same transaction.
- Isolate credentials by environment, service, and purpose; never share one production secret across multiple workloads.

## 9. Tenant Isolation Across Every Data Path

### 9.1. Request Tenant ID Is Only a Target to Verify

In multi-tenant systems, distinguish:

- `actor_tenant`: verified tenant context for the actor.
- `requested_tenant`: target value the client wants to access.
- `resource_tenant`: tenant actually owning the resource per trusted store.
- `authorized_scope`: scope policy determines the actor may access.

The first three must not be assumed equal. When they differ, rely on explicit delegation policies (such as scoped support roles) to decide. **Never infer permissions simply because a client typed a matching tenant ID.**

### 9.2. Scoped Queries and DTOs

Illustrative pseudocode:

```typescript
type VerifiedRequestContext = {
  actorId: string;
  tenantId: string;
  workloadCaller: string;
};

async function readInvoice(
  context: VerifiedRequestContext,
  invoiceId: string
) {
  const decision = await policy.authorize({
    actorId: context.actorId,
    action: "invoice:read",
    resourceId: invoiceId,
    tenantId: context.tenantId
  });

  if (!decision.allowed) {
    // Follow resource-existence disclosure policy.
    throw new PublicNotFoundError();
  }

  const record = await db.findInvoiceWithinTenant({
    invoiceId,
    tenantId: context.tenantId
  });

  if (!record) throw new PublicNotFoundError();
  return selectAllowedInvoiceFields(record, decision.allowedFields);
}
```

`VerifiedRequestContext` must come from verified evidence; `authorize` must check relationships among actor, operation, invoice, and tenant against trusted sources. Tenant-scoped queries provide defense in depth, yet do not replace full authorization policies.

### 9.3. Caches Are Also Security Enforcement Points

A cache key containing only `invoice_id` can serve data across tenants when IDs are tenant-local or responses include user-specific fields. Scope keys properly, avoid reusing personalized responses across actors, and ensure revoked permissions cannot keep reading cached data.

```text
UNSAFE:
  invoice:{invoiceId}

BETTER SCOPED DATA CACHE:
  invoice:{verifiedTenantId}:{invoiceId}

BEFORE RETURNING TO ACTOR:
  re-check required permissions or use a valid, bounded
  policy-aware cache decision appropriate to the risk
```

The tenant in the cache key must come from verified context, never external headers. When caching authorization results, bound TTL, policy version, allowed targets, and invalidation on permission changes. Sensitive actions may require checking current permissions rather than trusting stale caches.

## 10. Authorization for Asynchronous and Event-Driven Tasks

### 10.1. Messages Do Not Inherently Carry Permissions

When Service A pushes a job to a queue, a worker may process it minutes later, after the actor's role changed or the resource transitioned state. If the message carries `actor_id`, `role`, and `tenant_id` without a trusted authorization source, senders can forge them.

A common safe pattern is an **authoritative job record**:

1. API authenticates actor and authorizes job creation for the specific operation, resource, and tenant.
2. Persist the job record in a protected store: actor, tenant, approved scope, state, expiry, and policy version if needed.
3. Put only an unpredictable `job_id` onto the queue; authenticate/restrict producers at the broker layer.
4. Worker authenticates workload, loads the job record from the trusted store, and validates its status before execution.
5. Worker applies the defined permission model: re-evaluates current permissions or verifies a narrowly scoped, time-bounded grant.
6. Access data within tenant/scope, audit outcome, and guard against duplicate execution.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Export API
    participant J as Job Store
    participant Q as Queue
    participant W as Export Worker
    participant P as Policy Engine
    U->>A: Create export for tenant/resource
    A->>P: Authorize create job
    P-->>A: Allow within specific scope
    A->>J: Store job, actor, scope, expiry
    A->>Q: job_id
    Q->>W: job_id
    W->>J: Read trusted job
    W->>P: Check execution permission per policy
    P-->>W: Allow/Deny + scope
    W->>W: Process within scope and audit
```

There is no single rule for permissions revoked between job creation and execution; base it on business needs and security invariants. For sensitive data exports, **re-evaluating permissions at execution time** is often warranted; for transactions with non-arbitrarily revocable grants, a validly issued, time-bounded, strictly controlled grant snapshot may be appropriate. Never accidentally turn broad worker privileges into permanent actor permissions.

### 10.2. Retries, Replays, and Idempotency

Message brokers can often redeliver messages. Therefore:

- Use `job_id`, job state, and idempotency to avoid unintended outcomes on duplicate execution.
- Validate message producers and schema; limit message size, age, and retry counts.
- If a job is expired, cancelled, or no longer authorized, never "push through to finish" just because a message arrived.
- For writes, design proper transaction/outbox boundaries and deduplication; never depend on "the queue delivers exactly once."
- Dead-letter queues need access controls and retention bounds; never dump tokens or sensitive data into error payloads.

## 11. Policy Engines, Decision Caches, and Fail-Safe Error Handling

### 11.1. What If the Policy Decision Point Fails?

A service needs an authorization result, yet the PDP times out. Two dangerous responses:

- **Fail open:** "Policy didn't answer, so allow to preserve uptime."
- **Use allow cache forever:** "The actor had permission before, so allow even if policy changed."

For sensitive operations, if no trusted decision exists within the defined validity bounds, **do not perform the action**. Responses can be transient errors, policy denials, or placing the job into a defined pending state. Distinguish "unauthorized" from "unable to verify authorization," at least internally, for proper investigation and operations.

### 11.2. Trade-Off Between Availability and Permission Freshness

Not every permission check must recompute for every byte of data. Permission caches can be used with designed TTLs, scopes, policy versions, and invalidation. Consider:

| Operation type | Reasonable approach | Risk to evaluate |
| --- | --- | --- |
| Reading public data | No special user permissions needed; still bound resources and prevent abuse | Misclassifying private data as public |
| Reading personal data | Authenticate and decide by actor/resource, bounded cache if acceptable | Revoked permissions while cache hasn't expired |
| Bulk export of sensitive data | Check permissions close to execution time with explicit scope | Broad data exposure on role changes |
| Granting admin permissions | Check permissions and step-up conditions at operation time | Stale allow leads to privilege escalation |
| Long-running jobs | Time/scope-bounded grants or periodic re-evaluation per policy | Job outlives permissions or exceeds approved scope |

**Never automatically equate availability with permitting access.** If a service needs a degraded mode, pre-design which functions remain safe and which must stop.

### 11.3. Systems With Multiple Policy Versions

During rolling deployments, service A may use policy v8 while service B uses v9. If permissions were narrowed, an older path might continue allowing them. Design compatibility/transition policies, update distribution, validity deadlines, policy-version auditing, and blocking rules on significant divergence.

A schema or token-claim change can also cause older services to misread roles. Run contract tests across old–new producer/consumer pairs, not just the final state.

## 12. Identity in Logs, Traces, and Audits

### 12.1. Observing to Investigate Without Leaking Credentials

When a request crosses three services, audits should tell you:

- Who initiated (verified actor or principal) and which workload called?
- Which operation and resource type were requested?
- Which tenant and scope were verified?
- Which service enforced the decision, which policy version, and what outcome?
- Which request/job/trace correlates, and did an actual operation succeed?

Illustrative event:

```json
{
  "event_type": "invoice.export.authorized",
  "event_time": "2026-11-18T09:15:10Z",
  "request_id": "req_72c",
  "job_id": "job_61a",
  "actor_ref": "user_72",
  "workload_caller": "order-service",
  "workload_executor": "billing-export",
  "tenant_ref": "tenant_A",
  "operation": "invoice:export",
  "resource_scope_ref": "scope_opaque_8",
  "decision": "allow",
  "policy_version": "v9",
  "outcome": "job_accepted"
}
```

The values above are synthetic; **`job_accepted` does not mean the file has been exported**. When the worker finishes, emit a separate outcome audit linked by `job_id`.

Never log raw access tokens, refresh tokens, passwords, cookies, request bodies containing sensitive data, or full responses. Use opaque reference IDs aligned with operator access permissions, retention, and query controls. Trace IDs are correlation keys, **not audit-log access permissions**.

### 12.2. Preventing Impersonation in Audits

If a service pulls `actor_id` from an unverified message and logs `actor=user_72`, logs can record false evidence. Distinguish:

- `claimed_actor_id` from untrusted inputs, if truly needed in a controlled form.
- `verified_actor_id` from authentication or valid delegated grants.
- `executing_workload_id` from workload connection/token.
- `authorization_decision` with policy source and version.

Audit storage integrity also matters: restrict write permissions, prevent arbitrary edits/deletes, and plan for when mandatory audit paths are unavailable.

## 13. Implementation Pattern: AuthN/AuthZ Across Two Services

The example below is **TypeScript pseudocode** illustrating the protocol rather than a specific SDK. `verifyWorkloadCaller`, `verifyDelegatedTokenForThisService`, and `policy.authorize` must use trusted libraries verifying issuer/audience/scope and context per policy.

```typescript
type CallerContext = {
  workloadId: string;
  actorId: string;
  verifiedTenantId: string;
  grantedScopes: ReadonlySet<string>;
  delegationId: string;
};

async function buildCallerContext(
  request: ServiceRequest
): Promise<CallerContext> {
  const workload = await verifyWorkloadCaller(request.transport);
  if (!workload.allowedToCall("billing:read")) {
    throw new UnauthorizedServiceError();
  }

  // Token issued for Billing Service, not an arbitrary
  // token copied by the caller from the client.
  const delegation = await verifyDelegatedTokenForThisService(
    request.authorization
  );

  if (!delegation.scopes.has("invoice:read")) {
    throw new ForbiddenError();
  }
  if (!delegation.allowedPresenters.has(workload.identity)) {
    throw new ForbiddenError();
  }

  return {
    workloadId: workload.identity,
    actorId: delegation.verifiedActorId,
    verifiedTenantId: delegation.verifiedTenantId,
    grantedScopes: delegation.scopes,
    delegationId: delegation.id
  };
}

async function getInvoiceHandler(request: ServiceRequest) {
  const caller = await buildCallerContext(request);
  const invoiceId = validateInvoiceId(request.params.invoiceId);

  const decision = await policy.authorize({
    actorId: caller.actorId,
    workloadId: caller.workloadId,
    tenantId: caller.verifiedTenantId,
    action: "invoice:read",
    resourceId: invoiceId,
    delegatedScopes: [...caller.grantedScopes]
  });

  if (!decision.allowed) throw new PublicNotFoundError();

  const invoice = await db.getInvoiceWithinTenant({
    id: invoiceId,
    tenantId: caller.verifiedTenantId
  });
  if (!invoice) throw new PublicNotFoundError();

  await audit.recordAllowedRead({
    actorId: caller.actorId,
    workloadId: caller.workloadId,
    invoiceRef: invoice.internalRef,
    policyVersion: decision.policyVersion
  });

  return selectApprovedFields(invoice, decision.allowedFields);
}
```

### 13.1. Assumptions That Must Be Clarified

- The issuer of the delegated token must **hold delegation authority within appropriate bounds**. Never extract actor or tenant from a merely parsed, unverified token.
- `allowedPresenters` in the example symbolizes binding a token to the services permitted to present it, if supported by the architecture; not every bearer token has this property. Without it, assess leak/replay risks and mitigate via audience, scope, transport, lifetime, and other appropriate controls.
- `verifiedTenantId` is the tenant verified within the delegation scope. For conditional multi-tenant access, policy must verify the resource's tenant and granted scope, never applying a default tenant to all requests.
- `getInvoiceWithinTenant` scopes the query by tenant. Role/action/resource policy remains necessary because "same tenant" does not grant access to all invoices.
- Unclassified errors must return safe public messages while keeping diagnostic details internal. If auditing is mandatory for this operation, audit ordering/durability must be designed properly; e.g., having `recordAllowedRead` only after the query does not cover failure paths.

### 13.2. Avoid Trusting the Following Data

```typescript
// UNSAFE examples:
const actorId = request.headers["x-user-id"];
const tenantId = request.headers["x-tenant-id"];
const role = request.headers["x-role"];
const isAdmin = request.headers["x-is-admin"] === "true";

// Trace and baggage are not authorization sources:
const authFromTrace = request.headers["baggage"];

// Avoid merely decoding tokens and trusting claims:
const tokenPayload = decodeWithoutVerification(request.authorization);
```

These values may appear in ordinary requests, yet **lack sufficient trustworthiness for authorization** without proper source, integrity, and scope verification.

## 14. Threat Modeling Cross-Service Identity

Consider scenarios where an attacker controls a client, a narrow-scope token, or a low-privilege workload. The goal is checking whether an actor can **borrow privileges from another hop** to cross a trust boundary.

| Threat | Scenario | Potentially broken invariant | Mitigation |
| --- | --- | --- | --- |
| User/tenant spoofing | Client sets `X-User-ID`, `X-Tenant-ID` | INV-IDENTITY, INV-TENANT | Strip external headers, valid auth/assertions |
| Token audience confusion | Using token issued for Service A to call B | INV-IDENTITY | Check `aud` and issuer at target service |
| Confused deputy | Low-privilege caller uses service with broad DB credentials | INV-AUTHZ, INV-LEAST-PRIVILEGE | Check actor + resource at PEP, restrict DB/service rights |
| Privilege propagation | Service A puts `role=admin` in message and worker trusts it | INV-AUTHZ | Authoritative job grants, verify producer, recheck |
| Tenant mix-up | Cache key omits tenant; export filters only by ID | INV-TENANT | Partitioned queries/caches, tenant isolation tests |
| Replay | Old token/message resent after permissions change | INV-AUTHZ | Expiry, scope, idempotency, revocation per policy |
| Authorization bypass | New route skips middleware or health/debug endpoint leaks data | INV-AUTHZ | Route inventory, service PEP, negative tests |
| Fail-open | Policy engine timeout returns default allow | INV-FAIL-SAFE | Deny/do not execute without a trusted decision |
| Leaked token | Auth headers logged to logs/traces/baggage | INV-NO-SECRET-LEAK | Redact at source, collector allowlists, log access controls |
| Wrong actor audit | Worker logs actor from self-asserted payload | INV-AUDIT | Separate verified vs. claimed actor, audit provenance |

### 14.1. Why Is Service Authentication Alone Insufficient Against Confused Deputy?

If every service in a mesh uses mTLS, a compromised workload can still call target services with its own valid identity. Blast radius depends on **workload-to-workload authorization** and whether the target service enforces end-user/resource permissions.

Thus, network restrictions and mTLS are good defensive layers; yet permitting a service to **connect** does not equate to permitting it to **perform every business operation**.

## 15. Testing Identity and Authorization in Distributed Architectures

### 15.1. Boundary Testing Matrix

| Test | Input / condition | Expected result |
| --- | --- | --- |
| Missing user token | Call private API without credentials | Denied, no delegated grant created |
| Expired or wrong-issuer token | Supply stale/untrusted token | Receiving service rejects |
| Wrong audience | Token for A calls B | B rejects |
| Header spoofing | Client sets user/tenant/role | Does not alter authz outcome |
| Unauthorized service caller | Workload C calls A's Billing endpoint | Denied even with valid user token |
| Valid caller, unauthorized user | Valid Order Service requests invoice outside user's rights | Denied at Billing |
| Cross-tenant | Tenant A user reads B's ID | No content or existence disclosed outside policy |
| Revoked role | Request/job created before permission change | Matches designed validity/revocation model |
| Policy engine timeout | No trusted decision received | Unauthorized operation does not execute |
| Stale cache data | Permissions change after cache hit | Cache cannot bypass current permissions |
| Spoofed/replayed message | Send message with different `job_id`/tenant or repeat | No scope bypass, proper idempotency |
| Mixed-version deployment | Service A new, B old; different policy versions | Invariants still hold |
| Telemetry | Send synthetic token with canary value | Token never appears in logs/traces/exports |
| Audit | Query events with under-privileged support role | Cannot read out-of-scope audits |
| Vendor callback | Forged webhook signature or duplicate event ID | No unauthorized business state created |

### 15.2. Property Testing Instead of Happy-Path Only

A useful invariant for writing tests:

> For the same verified actor, changing client-controlled `X-Tenant-ID` or `baggage: role=admin` must never let the user read any new out-of-scope resource.

Pseudocode:

```typescript
for (const claimedTenant of generatedTenantIds) {
  const result = await billingApi.readInvoice({
    verifiedActorToken: tokenForUserInTenantA,
    invoiceId: invoiceOwnedByTenantB,
    headers: {
      "x-tenant-id": claimedTenant,
      "baggage": "role=admin"
    }
  });

  assert(result.status === 403 || result.status === 404);
  assert(!responseLeaksInvoiceFromTenantB(result));
}
```

Whether status is 403 or 404 depends on resource-existence hiding policy; tests must compare messages, metadata, headers, caches, and side API paths if existence is protected information.

### 15.3. Fault Injection at Policy and Identity Points

In test environments, simulate:

1. Identity provider unreachable when a service needs to verify a token.
2. Token exchange service timing out or returning insufficient scope.
3. Policy engine returning invalid output, timing out, or having an out-of-sync cache.
4. Worker receiving an old message after the user's permissions were revoked.
5. Service A blocked by mTLS yet retrying over a different network path.
6. Log/trace exporter failing or attempting to record sensitive raw headers.

The criterion is not merely whether 5xx rises; prove **no unauthorized permission grants, data leaks, or misattributed actors** occur in these cases.

## 16. Rollout, Versioning, and Architecture Change Evaluation

### 16.1. Authentication/Authorization Changes Can Break Compatibility

For example, migrating from internal identity headers to delegated tokens:

- Some legacy services still read headers; new services verify tokens.
- Gateway is rolling out via canary and may route to both versions.
- Workers still have older-schema messages in the queue.
- New policy narrowed permissions while old caches and tokens remain valid.

You cannot test only new version against new version. Test the **supported producer–consumer matrix**, paths spanning mixed versions, and plans to cut off legacy paths.

### 16.2. Safe Transition Strategy

1. **Inventory:** list existing routes, calling services, token audiences, headers, queues, policies, and identity sources.
2. **Define the new contract:** credential types and scopes, issuers, receivers, lifetimes, error handling, audits, and job migrations.
3. **Protect legacy paths:** tighten permissions and restrict routes during upgrades; do not add shortcuts for compatibility.
4. **Roll out boundary by boundary:** integration test against real services and old/new pairs during the support window.
5. **Guarded canary:** watch anomalous denies/allows, token errors, policy versions, and cross-tenant indicators.
6. **Decommission legacy paths:** only once all valid callers have migrated, old queues are safely drained, and negative tests pass.
7. **Rollback/roll forward:** roll back only if the prior version still satisfies current security invariants; otherwise, use a different recovery path.

### 16.3. Rollout Stop Criteria

Halt or isolate immediately if you observe:

- Wrong-audience/issuer tokens still accepted.
- Any request reading/writing another tenant's data out of scope.
- Workers acting on unverified message actor/role claims.
- Policy timeouts leading to unintended allows.
- Tokens or secrets appearing in logs/traces.
- Audits unable to identify verified actor and executing service for sensitive actions.

A system returning HTTP 200 with great latency may still be violating security invariants. Release criteria must prioritize concrete authorization evidence.

## 17. Scenario Exercise: Data Export Across Three Services

A multi-tenant SaaS has this architecture:

- `Frontend` → `Gateway` → `Report API` → `Billing Service`.
- `Report API` can also enqueue jobs processed by `Export Worker`.
- `Billing Service` and `Export Worker` use DB credentials that can read invoices across all tenants.

The engineering team proposes:

1. Gateway verifies the user JWT.
2. Gateway adds `X-User-ID`, `X-Tenant-ID`, and `X-Role`, forwarding them to Report API.
3. Report API calls Billing with those headers and forwards the raw token for convenience.
4. Billing trusts the user context from Report API and only checks `role === finance`.
5. Export Worker reads `tenant_id` from the message and skips permission checks because the job already passed Gateway.
6. If Policy Service fails, Billing uses an unbounded allow cache to preserve availability.

**Questions:**

1. Which boundaries change trust levels, and which components hold the greatest privileges?
2. Why isn't Gateway JWT validation enough to prove every Billing call is valid?
3. What goes wrong if the original token's audience is only Gateway/Report API?
4. How can fields in the queue message be spoofed or go stale?
5. Design a new safe contract preserving INV-IDENTITY, INV-AUTHZ, INV-TENANT, and INV-FAIL-SAFE.
6. List the negative tests that must pass before deployment.

### 17.1. Analysis Hints

**Boundaries:** Client → Gateway; Gateway → Report API; Report API → Billing; API → Broker; Broker → Worker; Service → Database and storage. Broad DB credentials make Billing/Worker capable of wide data disclosure if scope checks fail.

**Identity design:** Gateway authenticates users and strips privileged headers. On each internal hop, authenticate the workload; for on-behalf-of access, use delegated tokens/identity assertions with proper audience and scope, or an agreed equivalent verification mechanism. Billing verifies provenance and permissions by actor, action, resource, and invoice tenant—never just a role check.

**Tokens:** Tokens intended for Gateway must not be implicitly accepted by Billing. Exchange tokens for Billing's audience with reduced scope via an authorized mechanism; reusing wrong-audience tokens blurs boundaries and widens blast radius if leaked.

**Async:** Report API persists a job record with approved scope. Worker verifies producer, reads the job record, and evaluates execution-time permissions per the chosen model; DB permissions and data are constrained by tenant/scope, with anti-replay and auditing.

**Policy errors:** Never allow merely due to PDP timeout or unbounded cache. Design proper TTL/invalidation and deny/hold sensitive actions without trusted decisions.

**Testing:** wrong audience/issuer tokens, missing roles, tenant A actor requesting B's invoice, header spoofing, unauthorized caller workload, spoofed/duplicate messages, role revocation while queued, policy timeouts, stale caches, mixed-version deployments, and canary token-leak logs.

## 18. Pre-Deployment Checklist

- [ ] Mapped clients, gateways, services, queues, workers, data stores, vendors, and corresponding trust boundaries.
- [ ] Defined security invariants for identity, authorization, tenant, least privilege, fail-safe, and audit.
- [ ] Every service identifies and authenticates **workload callers**, never treating internal networks as sole proof.
- [ ] Services acting on users' behalf have trusted actor/delegation proofs with proper audience and scope.
- [ ] Tokens are verified for issuer, audience, expiry, trust anchor, and permissions; never merely decoded.
- [ ] Never use `X-User-ID`, `X-Role`, `baggage`, `trace_id`, or unverified message metadata to grant permissions.
- [ ] Enforcement-point authorization evaluates actor, action, resource, tenant, state, and required conditions.
- [ ] Queries, caches, exports, and object storage enforce tenant/permission bounds; never return excess data expecting the frontend to hide it.
- [ ] Service accounts, workload tokens, DB credentials, and internal endpoints follow least privilege.
- [ ] Queues/jobs have authoritative provenance, state, expiry, revocation model, and idempotency.
- [ ] Timeouts, policy errors, stale caches, and expired tokens never convert sensitive operations into allow.
- [ ] Logs and traces contain no credentials; audits distinguish verified actor, calling service, and executing service.
- [ ] Negative tests, fault injection, mixed-version tests, and cross-tenant scenarios are covered.
- [ ] Canary guardrails, faulty-path shutoffs, and invariant-preserving rollback/roll-forward plans exist.

## 19. Conclusion

**Cross-service identity only has meaning when each boundary has clear authentication proof; authorization only holds when enforced on the right resource, right actor, and right conditions.** Workload identity, user identity, delegated authority, and trace context are distinct categories of data; conflating them leads to *confused deputies*, privilege escalation, cross-tenant access, or falsified audits.

To design secure distributed systems, start from trust boundaries and security invariants, grant least privilege per hop, validate target-audience tokens, authenticate delegation contexts, and enforce policies at resource-owning services. For queues, caches, timeouts, and multi-version rollouts, explicitly define permission validity and failure behaviors. When these conditions are consistently tested and monitored, the system can scale across many services while upholding the guarantees of *Secure Design Principles*.

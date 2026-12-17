# Safe Timeouts and Retries

A customer clicks **Pay** once in an e-commerce app. The backend sends a transaction-creation request to the payment provider. After 3 seconds, the connection times out and the backend returns an error. The browser retries, the API Gateway also retries automatically, and the payment SDK runs its own retry logic. The outcome can be multiple transaction requests, multiple notification emails, or multiple charges, even though the user intended to pay once.

There is a subtler problem: **a timeout only says the waiting party did not observe a response within the allowed time; it does not prove the operation on the other side never happened**. The payment service may have already received the request, recorded state, or called the bank before the network dropped. If the service automatically retries with a new transaction identifier, the side effect can double.

Within the **Secure communication** chapter, **"Safe Timeouts and Retries"** focuses on designing cross-network communication to be **timely, fault-tolerant, duplicate-resistant, and non-escalating**. It aligns with *Secure Design Principles*: applying **least privilege, secure defaults, defense in depth, fail-secure error handling**, identifying trust boundaries, reducing attack surfaces, and evaluating architectural decisions before deployment.

> **Central principle:** retry an operation only when the system knows **the retry condition, permission scope, business identifier, and how to handle uncertain outcomes**. Timeouts, retries, and idempotency must be designed **together**, not merely by setting a retry count in an HTTP client.

## 1. Learning objectives

After this lesson, learners should be able to:

1. Distinguish **timeout, deadline, cancellation, retry, backoff, jitter, retry budget, idempotency**, and **reconciliation**.
2. Identify what **may have already occurred on the server** when a client hits a timeout.
3. Design per-phase connection timeouts and **end-to-end deadlines** across multiple services.
4. Decide which operations are retryable, which errors merit retries, and when to wait, reconcile, or reject.
5. Preserve authentication, authorization, tenant/resource scope, and TLS across every retry attempt.
6. Mitigate **retry storms**, connection exhaustion, and cascading denial of service.
7. Design APIs, queues, webhooks, and jobs with idempotency and accurate replay handling.
8. Test network failures, post-side-effect timeouts, race conditions, token revocations, and policy errors.

## 2. Why do timeouts and retries belong to security design?

Many development teams treat timeouts/retries solely as performance or reliability knobs. In reality, they directly impact security properties:

| Property | Timeout/retry flaws can cause |
| --- | --- |
| **Integrity** | Double refunds, duplicate grants, orders processed twice |
| **Availability** | Retry storms amplifying load, exhausting connection pools, cascading outages |
| **Confidentiality** | Retrying to alternate endpoints or unprotected fallbacks exposing tokens/data |
| **Authorization** | Jobs retrying after privilege revocation; falling back to admin credentials to "retry" |
| **Tenant isolation** | One tenant's retry load starving other tenants; mixed contexts |
| **Auditability** | Attempts lacking operation IDs, making it unclear which side effect ran |

A safe retry policy must solve at least three **independent** concerns:

- **Communication correctness:** does it reach the right target, transmit the message, and receive a contract-compliant response?
- **Business correctness:** if a request runs twice, does it cause two business effects?
- **Security correctness:** is the request still authorized at each point in time and across every execution path?

An HTTP-successful retry executing an **unauthorized** action is still a security flaw. An authorized request producing **two financial transactions** also fails requirements.

## 3. Core concepts

### 3.1. Timeout – waiting limit

A **timeout** is the time threshold an operation may wait before the caller treats that wait as unsuccessful. Depending on the library and protocol, there may be:

- **DNS resolution timeout:** waiting to resolve an address.
- **Connection timeout:** waiting to establish TCP or an equivalent transport channel.
- **TLS handshake timeout:** waiting to finish the TLS handshake, including certificate verification per config.
- **Write/send timeout:** waiting to write the request onto the transport.
- **Response/header timeout:** waiting for the server's response or first headers.
- **Read/idle timeout:** bounding periods with no new bytes received.
- **Overall/per-attempt timeout:** bounding total time for a single attempt.
- **Queue/worker execution timeout:** bounding a job or async processing stage.

Not every HTTP client exposes all timeout types or shares identical semantics. **Verify the behavior of your actual client, proxy, load balancer, and service** rather than assuming parameter names mean the same thing.

### 3.2. Deadline – when everything must finish

A **deadline** is an absolute timestamp or remaining time budget for the **entire operation**, including processing, network waits, multiple attempts, and backoffs.

Suppose a request has a 1,500 ms budget. If authenticating, reading data, and calling service A consumed 900 ms, only 600 ms remain for service B and response generation. A standalone 2-second timeout on B **makes no sense** against the original request's remaining deadline.

### 3.3. Retry – conditional repetition

A **retry** re-sends a request/message or retries part of an operation after a prior failure or uncertain outcome. Retrying is not "re-running every line from the top" when side effects exist.

A retry policy must answer:

1. **What is retried** – an HTTP call, a transaction, a job, or the whole use case?
2. **Why retry** – which transient failures?
3. **Who retries** – client, gateway, SDK, or worker?
4. **How long and how often** – overall deadline, attempt count, budget?
5. **After what delay** – backoff, jitter, `Retry-After`?
6. **Under what identity and scope** – must permissions be re-verified?
7. **How to avoid duplicate side effects** – idempotency keys, transactions, inbox/outbox?
8. **When to stop** – deny, non-retryable errors, deadline, circuit breaker?

### 3.4. Backoff and jitter

**Backoff** is a growing wait between attempts. **Exponential backoff** typically doubles delays up to a maximum cap.

**Jitter** adds controlled randomness to wait intervals so clients do not retry simultaneously in lockstep. This mitigates *thundering herds* and retry storms.

### 3.5. Idempotency and reconciliation

**Idempotency:** executing the same operation again per contract creates no unintended additional business effects. Implemented via resource state, unique constraints, idempotency keys, and persisted outcomes.

**Reconciliation:** when uncertain whether a side effect occurred, the system queries and reconciles state with the authoritative source before deciding the next step.

**Do not confuse:** an idempotency key **is not proof of authorization**; database transactions **do not roll back** side effects already executed at third parties; and a timeout **is not a rollback**.

## 4. Failure model: "no response seen" does not mean "server did nothing"

Consider six points where failure can occur:

```mermaid
sequenceDiagram
    participant C as Client / API
    participant N as Network
    participant P as Payment Provider
    participant D as Provider DB
    C->>N: Create payment intent, operationId=O
    N->>P: Forward request
    P->>D: Persist payment intent
    D-->>P: Commit
    P--xN: Response lost
    N--xC: Timeout
    Note over C,P: Client cannot observe the outcome
```

| Where failure happened | What may hold on the server | Safe behavior |
| --- | --- | --- |
| Before connection established | Server likely did not receive request | Retry only if operation/contract allows |
| After sending partial request | Server may reject or have received enough, per protocol | Never assume zero side effects with certainty |
| Server received, currently processing | May not have committed yet or may have called dependencies | Keep operation ID; do not blindly create a new operation |
| After DB/provider commit | Side effect may be complete | Query state or retry with a stable idempotency key |
| After response sent, lost on network | Server finished; client doesn't know | Idempotent retry / reconcile |
| After gateway timeout while worker continues | Side effect may occur after client got an error | Track operation state and deduplicate in worker |

When uncertain, the system needs states like `PENDING`, `UNKNOWN`, or `RECONCILE_REQUIRED` per domain. Never auto-translate timeout into `FAILED_NOT_EXECUTED` unless the protocol guarantees it.

### Separating connection errors from business outcomes

```text
Transport result:
  TIMEOUT / CONNECTION_RESET / TLS_ERROR / HTTP_RESPONSE_RECEIVED

Business result:
  CREATED / DECLINED / PENDING / SUCCEEDED / FAILED / UNKNOWN

Authorization:
  ALLOW / DENY / INDETERMINATE
```

These three axes **never substitute for one another**. HTTP `200` can carry a `PENDING` transaction; HTTP `504` can accompany a processed transaction; a valid token does not prove the user can create the transaction.

## 5. Running example: payments in a multi-tenant SaaS

Assume a system has:

- User A in `tenant_A`; user B in `tenant_B`.
- Order O1 belongs to tenant A, with `amountMinor` and `currency` in an authoritative database.
- `checkout-api` authenticates users and authorizes orders.
- `payment-service` communicates with the provider over TLS using scoped service credentials.
- The provider may or may not support idempotency; confirm against the actual contract.
- Payment-confirmation webhooks run asynchronously via a queue/worker.

### Invariants to protect

1. User A cannot pay/refund tenant B's order merely by swapping `orderId`.
2. A **single payment intent** must not trigger multiple charges outside the contract due to timeouts/retries.
3. Amount, currency, and provider account are determined by the backend from trusted sources.
4. No network/policy error may mark `PAID` or escalate privileges.
5. Duplicate or out-of-order webhooks/events must not cause multiple fulfillments.
6. No tokens or sensitive data are sent to unapproved hosts on retries/redirects.
7. Every attempt ties to one **operationId** and can be reconciled.

## 6. Separating operation, request, and attempt

This distinction is foundational to sound design:

- **Business operation:** "customer pays for order O1." Has durable identity, tenant scope, and invariants.
- **HTTP request:** a single message transmission to an endpoint; can fail over the network.
- **Network attempt:** one try to connect/execute a request; one logical request may take multiple attempts.
- **External side effect:** provider creates intent/capture/refund, potentially happening even if the sender receives no response.
- **Webhook event:** status notification that can arrive multiple times and out of order.

### Operation state model

```text
PaymentOperation
  id: op_842
  tenantId: tenant_A
  actorId: user_A
  orderId: order_O1
  amountMinor: 149900
  currency: VND
  idempotencyKey: op_842
  requestFingerprint: hash(action, order, amount, currency, account)
  providerAccountRef: configured_account_A
  providerIntentId: optional
  status: RESERVED | SENDING | UNKNOWN | PENDING | SUCCEEDED | FAILED
  createdAt / updatedAt / version
```

Records must be created and validated by authoritative logic—**never** copying caller-asserted `tenantId`, `amount`, or `isPaid`.

**If a request times out, retries must stay bound to `op_842`**, never minting a fresh operation just because the previous call returned no response.

## 7. End-to-end deadlines across services

A request typically traverses multiple hops:

```mermaid
flowchart LR
    C[Client] --> G[Gateway]
    G --> A[Checkout API]
    A --> P[Payment Service]
    P --> E[Provider API]
    E --> P
    P --> A
    A --> G
    G --> C
```

If every hop uses a 3-second timeout and retries multiple times independently, **actual total duration** can far exceed client expectations. After the client gives up, downstream services may keep working, consuming resources or creating side effects.

### Designing a time budget

Suppose the end-to-end target is **2,000 ms**:

| Stage | Illustrative budget |
| --- | --- |
| Gateway + input validation | 150 ms |
| Read order, authz, reserve operation | 250 ms |
| Provider call and permitted retry time | 1,200 ms |
| Write result, log, return response | 250 ms |
| Variance buffer | 150 ms |

Values are illustrative; **no single timeout fits all systems**. Base numbers on latency distributions, SLOs, retry costs, downstream limits, and business impact.

### Principles

- Propagate **deadlines or remaining budgets** over RPC via trusted mechanisms, never letting clients assert an "infinite deadline" to hold resources.
- Each hop sets timeouts **within remaining budget**, leaving time for cleanup/status responses.
- If remaining budget is too small to execute safely, **do not start a long side effect** just to time out.
- For long-running tasks, switch to **durable-state asynchronous operations** rather than holding HTTP requests open indefinitely.
- Client cancellation/timeout **does not guarantee** the server or provider stopped work. State machines and idempotency remain mandatory.

### Deadline differs from per-attempt timeout

```text
End-to-end deadline:     2.0 s
Attempt 1:               0.6 s
Backoff:                 0.15 s
Attempt 2:               0.6 s
Backoff:                 0.20 s
Attempt 3:               uses remaining budget only
Response/commit reserve: must leave sufficient time
```

Never configure "3 attempts, 2 seconds each" when the whole request only has 2 seconds.

## 8. Connection-phase timeouts

An HTTP client goes through: DNS → TCP/TLS → send request → await headers → read body. Separate timeouts guard against different stalls.

| Phase | Risk | Control direction |
| --- | --- | --- |
| DNS | Slow resolver, anomalous replies, DNS rebinding on dynamic URLs | Deadlines, destination policies, DNS/egress enforcement |
| TCP/connect | Unresponsive host, saturated listen queues | Connect timeout, connection pool limits |
| TLS handshake | Slow channel setup or invalid certs | Handshake timeout **plus complete certificate verification** |
| Write body | Large uploads or slow-reading peers | Body limits, write/overall timeouts |
| Response headers | Slow server processing; request may already have caused side effects | Response timeout; never assume unprocessed |
| Streaming body | Connection stalls mid-stream | Idle timeout, size/stream limits, contract-compliant resume |
| Total operation | Multiple phases/retries adding up | End-to-end deadline and retry budget |

**Warning:** a **read idle timeout** resets whenever bytes arrive, letting peers trickle one byte at a time indefinitely. To bound total duration, enforce an independent **overall deadline**.

### Never disable TLS checks over timeouts

Slow TLS handshakes or invalid certificates **are no reason** to set `rejectUnauthorized: false`, skip host/cert checks, or fall back to plaintext HTTP. Investigate proxy configs, cert chains, DNS, and system clocks. Retrying an invalid config merely adds load and masks errors.

## 9. Choosing retryable errors: semantic policy

No universal HTTP status table fits every API. First classify **whether the request is safe to repeat** and **whether the error may be transient**.

| Outcome | Auto-retry? | Notes |
| --- | --- | --- |
| Timeout after sending request | **Conditional** | Only when operation is idempotent or reconciliation/dedup exists |
| Connection error pre-send per clear contract | Possible | Avoid guessing unless the client proves send state |
| HTTP `408` | Often considered | Needs operation contract and budget |
| HTTP `429` | Often considered | Honor valid `Retry-After`, apply quotas |
| HTTP `502`/`503`/`504` | Often considered | Does not guarantee zero prior side effects |
| HTTP `500` | API-dependent | May be permanent or side effect may have committed |
| HTTP `400` bad schema | No | Fix request; identical retry is futile |
| HTTP `401` missing/bad token | No blind retry | May refresh via proper flow then retry if authorized |
| HTTP `403` forbidden | No | Never escalate privileges or fall back credentials |
| HTTP `404` missing resource | Usually no | Explicit eventual-consistency exceptions only |
| HTTP `409` conflict | Per business contract | Re-read state rather than blindly repeating raw writes |
| TLS cert/hostname error | No | Fix trust/config; never weaken checks |
| Authz policy `DENY`/`INDETERMINATE` | Never execute action | `INDETERMINATE` may wait to re-evaluate, never turns into ALLOW |
| Provider returns business `DECLINED` | Never retry as network error | Follow state machine; may need user action |

### HTTP methods are only part of the picture

- **GET/HEAD** are defined as safe; usually safe to retry if implementation avoids turning reads into unintended business side effects.
- **PUT/DELETE** carry HTTP idempotency semantics, yet still require authorization, version checks, and awareness of secondary effects like notifications.
- **POST** is not idempotent by default. It **can** be made retry-safe using idempotency keys and server-persisted outcomes.
- **PATCH** is not idempotent by default; "increment balance by 10" differs from "set balance to 10."

Using GET to capture money is a design bug; you cannot rely solely on method names to auto-retry blindly.

## 10. Retries with exponential backoff and jitter

If every client hitting `503` retries immediately, an overloaded system gets hammered with **even more requests**. Unbounded retries turn minor blips into major outages.

### Reference formula

For retry attempt index \(k\) starting at 0:

\[
B_k = \min(B_{\max}, B_0 \cdot 2^k)
\]

Using **full jitter**:

\[
D_k \sim \mathrm{Uniform}(0, B_k)
\]

Where:

- \(B_0\): base backoff interval.
- \(B_{\max}\): backoff ceiling.
- \(D_k\): actual wait duration before the next attempt.

This is one **illustrative strategy**, not the only one; many systems use equal or decorrelated jitter. Tune values to SLOs, deadlines, and expected load.

### Example backoff schedule

If \(B_0 = 100\) ms and \(B_{\max} = 800\) ms:

| Retry k | Backoff ceiling \(B_k\) | Full jitter |
| --- | --- | --- |
| 0 | 100 ms | Random 0–100 ms |
| 1 | 200 ms | Random 0–200 ms |
| 2 | 400 ms | Random 0–400 ms |
| 3 | 800 ms | Random 0–800 ms |
| 4 | 800 ms | Random 0–800 ms |

When a provider returns a valid `Retry-After`, weigh it **against the overall deadline and internal caps**. If the wait exceeds budget, **abort or move to an async operation** rather than holding connections indefinitely.

### Never use unbounded retries

A sound policy includes at least:

- **Max attempts** (including the initial attempt).
- **Overall deadline**.
- **Retry budget/quota** by service/tenant/action.
- **Max backoff** and jitter.
- **Retryable error classification**.
- **Safe cancellation support**.
- **Idempotency/reconciliation** for side effects.
- **Metrics** showing how much extra load retries create.

**Attempt counts are upper bounds, not quotas to exhaust.** Stop immediately on success, denial, permanent errors, or insufficient remaining deadline.

## 11. Multi-layer retry amplification

Suppose Gateway, BFF, Service A, and Service B each allow up to **3 attempts** downstream. When the final dependency fails consistently, total attempts at the deepest hop can multiply:

\[
3^4 = 81
\]

A single initial request can generate **81 attempts** at the deepest dependency. This illustrates *retry amplification*; exact behavior depends on layer retry policies, timing, and stop conditions.

```mermaid
flowchart TD
    C[1 client request] --> G[Gateway: 3 attempts]
    G --> A[BFF: 3 attempts per attempt]
    A --> B[Service: 3 attempts per attempt]
    B --> D[SDK: 3 attempts per attempt]
    D --> P[(Overloaded provider)]
```

### Curbing retry amplification

1. Assign **which single layer owns retries** for each operation type.
2. Disable or cap duplicate retries across gateways, services, and SDKs.
3. Enforce **end-to-end deadlines** across hops.
4. Enforce global **retry budgets** and per-tenant limits.
5. Use circuit breakers/overload signals to avoid sending futile load.
6. Monitor **attempts per business operation**, not just raw request rates.

**Decision rule:** never let a generic gateway blindly retry sensitive POSTs if backends lack an idempotency contract.

## 12. Retry budgets, circuit breakers, and bulkheads

### Retry budgets

A **retry budget** caps total extra traffic from retries—for example, allowing only a small percentage over successful traffic or a token bucket per window. Budget sizing must match system behavior and may be isolated **per tenant, operation, and dependency**.

A failing tenant can starve other tenants' capacity if budgets are pooled without isolation.

### Circuit breakers

A **circuit breaker** detects consecutive dependency failures and temporarily stops sending high-failure-probability requests, allowing controlled probes after a cooldown.

It bounds load and latency, yet:

- Does not turn failures into successes.
- Never grants permissions when policy/authn services are open.
- Does not replace idempotency.
- Must consider whether shared breaker state lets one tenant/op disrupt others.

### Bulkheads and backpressure

**Bulkheads** isolate connection pools, threads, queues, or concurrency so one dependency/tenant cannot exhaust the entire service. **Backpressure** signals or throttles producers when downstream cannot keep up.

Systems can fail fast with `429`/`503`, enqueue within bounds, or degrade safely. **Never queue unbounded requests and retries** until infrastructure collapses.

## 13. Idempotency keys bind to business intent, not network attempts

Suppose a client invokes "pay for order O1" and sends:

```http
POST /payments HTTP/1.1
Idempotency-Key: op_842
Content-Type: application/json

{"orderId":"O1"}
```

On the server:

1. Authenticate the actor and check `payment.create` on order O1.
2. Resolve tenant, amount, and currency from internal authoritative sources.
3. Bind the idempotency key to **principal/tenant, action, resource, and payload fingerprint**.
4. Reserve/persist the operation in a database with a unique constraint.
5. Subsequent requests with the same key and intent **reuse the operation**.
6. If the same key arrives with a differing payload or scope, return a suitable **conflict**; never return another operation's result.
7. If the operation is in-flight/unknown, return queryable status or wait synchronously per contract—never spawn a second instance.
8. Only when permissions hold may side effects proceed; an idempotency key never skips AuthZ.

### Illustrative record schema

```sql
-- PostgreSQL example: unique key per tenant and operation scope.
CREATE TABLE payment_operations (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  actor_id uuid NOT NULL,
  order_id uuid NOT NULL,
  operation_key text NOT NULL,
  request_fingerprint text NOT NULL,
  status text NOT NULL,
  provider_intent_id text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, operation_key)
);
```

A unique constraint prevents inserting two operation records for one key, yet **is not enough** to ensure the provider never receives two calls. You still need states, atomic claiming, provider-side idempotency, and crash reconciliation.

### Key scoping and lifecycle

- Keys stay stable across retries of **one operation** and are never reused for differing intents.
- Namespace by tenant/actor/action as needed so key collisions cannot leak cross-tenant info.
- Store fingerprints to reject payload mismatches.
- Retention of keys/results must cover valid retry/replay windows.
- When records expire past retention, account for stale-event retry risks and reconciliation rules.
- Never use idempotency keys as credentials or public secrets.
- When providers support idempotency, pass a **stable key** matching their contract; verify their retention and key semantics.

**A fresh random key per attempt defeats idempotency.**

## 14. State machine for uncertain outcomes

Services should avoid a binary `SUCCESS/ERROR` model for external transactions. Reference model:

```mermaid
stateDiagram-v2
    [*] --> RESERVED
    RESERVED --> SENDING: Operation reserved
    SENDING --> PENDING: Provider confirms processing
    SENDING --> UNKNOWN: Timeout / lost response
    SENDING --> FAILED: Verified permanent failure
    UNKNOWN --> RECONCILING: Query by operation/ref
    RECONCILING --> PENDING: Provider still processing
    RECONCILING --> SUCCEEDED: Outcome verified
    RECONCILING --> FAILED: Failure verified
    PENDING --> SUCCEEDED: Verified webhook/status
    PENDING --> FAILED: Provider confirms failure
```

This diagram is illustrative. Providers may use `AUTHORIZED`, `CAPTURED`, `REFUNDED`, `DISPUTED`, or multiple attempts per order. **Never force every payment flow into this exact diagram unchanged.**

### When to use `UNKNOWN`

Suppose the client sent a request to the provider and does not know whether the provider committed. In this state:

- Do not declare the transaction succeeded.
- Do not declare zero side effects occurred.
- Do not send a new command with a different key "just to be sure."
- Query status using provider reference/operation ID if supported.
- Retry **the same operation** with the stable key when the provider guarantees idempotency.
- Monitor and route unresolved cases to controlled manual review.

### Asynchronous operations instead of endless HTTP waits

For slow operations, APIs can return `202 Accepted` with an `operationId` for status polling:

```json
{
  "operationId": "op_842",
  "state": "PENDING",
  "statusUrl": "/payment-operations/op_842"
}
```

**`202` only confirms request acceptance per contract**, not payment success. Status endpoints must also verify actor/tenant/permissions on the operation to avoid leaking others' transaction states.

## 15. TypeScript pseudocode: HTTP client with timeouts and bounded retries

This example illustrates the **transport layer** when calling an operation whose receiver **guarantees idempotent handling by key**, not advice to retry every POST.

```ts
type RetryPolicy = {
  maxAttempts: number;            // Includes the initial attempt
  perAttemptTimeoutMs: number;
  overallDeadlineAtMs: number;    // Process-local monotonic timestamp
  baseBackoffMs: number;
  maxBackoffMs: number;
};

function isRetryableStatus(status: number): boolean {
  return [408, 429, 502, 503, 504].includes(status);
}

function fullJitter(baseMs: number, capMs: number, retryIndex: number) {
  const ceiling = Math.min(capMs, baseMs * (2 ** retryIndex));
  return Math.floor(Math.random() * ceiling);
}

// Pseudocode: monotonicNow, sleepWithCancellation, fetchWithTlsPolicy,
// parseProviderResponse, authorizeOutgoingDestination implemented separately.
async function callIdempotentProviderOperation(
  operation: VerifiedPaymentOperation,
  policy: RetryPolicy,
  signal: AbortSignal
) {
  for (let attempt = 1; attempt <= policy.maxAttempts; attempt++) {
    if (signal.aborted) throw new OperationCancelled();
    const remaining = policy.overallDeadlineAtMs - monotonicNow();
    if (remaining <= 0) throw new DeadlineExceeded();

    const timeout = Math.min(policy.perAttemptTimeoutMs, remaining);
    try {
      const response = await fetchWithTlsPolicy({
        method: "POST",
        url: configuredProviderUrl(),   // Never sourced from client
        headers: {
          "Idempotency-Key": operation.key,
          "Authorization": await scopedProviderAuthorization(operation)
        },
        body: buildAuthorizedPaymentPayload(operation),
        timeoutMs: timeout,
        signal
      });

      if (response.ok) return parseProviderResponse(response, operation);

      if (!isRetryableStatus(response.status)) {
        throw new NonRetryableProviderError(response.status);
      }
      // Valid Retry-After may be honored within remaining deadline.
    } catch (err) {
      if (isNonRetryable(err)) throw err;
      if (!isTransportTransient(err) && !isRetryableResponseError(err)) {
        throw err;
      }
      // Never infer the prior request went unexecuted at the provider.
    }

    if (attempt === policy.maxAttempts) break;
    const delay = fullJitter(
      policy.baseBackoffMs, policy.maxBackoffMs, attempt - 1
    );
    if (monotonicNow() + delay >= policy.overallDeadlineAtMs) {
      break;
    }
    await sleepWithCancellation(delay, signal);
  }

  // Outcome may be uncertain; never return "not executed".
  throw new ProviderOutcomeUnknown(operation.id);
}
```

### Example limitations

- `monotonicNow()` represents a **process-local** monotonic clock for deadline math, not an epoch timestamp sent across networks.
- `fetchWithTlsPolicy` must enforce certificates, hostnames, redirects, connection targets, and response bounds per real contract.
- `operation` must already have verified scope and permissions; never deserialize arbitrary JSON into `VerifiedPaymentOperation`.
- Client network timeouts/cancellations **do not revoke provider side effects**.
- Real HTTP clients may auto-retry/redirect; inspect configs to avoid multiplying attempts.
- `Retry-After`, token refresh, circuit breakers, and metrics are omitted from the snippet.
- `ProviderOutcomeUnknown` signals the use case to transition to reconciliation; an HTTP error alone never proves server inaction.
- Never deploy this illustrative snippet as a production library without checking actual SDK/provider behavior and running fault-injection tests.

## 16. Authorization must hold across every retry

A request authorized at `t0` is not automatically authorized indefinitely at `t1`:

- User's role was revoked.
- Resource changed owner/tenant.
- Token expired or was revoked.
- Approval expired.
- Limits/available balance changed.
- Policy or data classification updated.
- Provider credentials were revoked.

### Principles

- **Transport retries** of an in-flight operation may reuse its identity and contract-bound grant, yet never escalate privileges or broaden scope.
- **New operations** require fresh appropriate authorization.
- For delayed jobs, pick an explicit **recheck at execution** or **durable scoped grant** model with TTL/revocation and usage bounds.
- If the policy service fails, never turn `INDETERMINATE` into `ALLOW` so retries succeed.
- If an access token expires, refresh only with **credentials matching the right principal/audience/scope** while still authorized; never fall back to admin tokens.
- If the action or resource changed, re-evaluate conditions rather than trusting an unscoped cached `authorized=true`.

### A scenario to weigh

A user has export permission at 10:00, creates a job at 10:01, and loses permissions at 10:03. The worker retries at 10:10. Two policies can be valid depending on business rules:

1. **Recheck:** the worker exports only if current permissions remain valid.
2. **Durable grant:** job creation issues a scoped, expiring grant; the worker validates that grant instead of current role.

Document either choice in an ADR and test it. **Never implicitly choose "workers always run as admin."**

## 17. Timeouts/retries must not weaken secure communication

The goal is secure communication, not merely successful communication.

### Connection invariants

- **Right target:** hosts/ports and endpoints come from approved configuration, never arbitrary client choice.
- **Right identity:** verify certificates/hostnames, mTLS workloads, or OAuth tokens per contract.
- **Right audience/scope:** tokens match the target endpoint and action; never swap in broader credentials to bypass errors.
- **Right data:** validate requests/responses, bound sizes, send no excess PII.
- **Right permissions:** service/actor is authorized for the operation on the resource.
- **Right timing and count:** bounded retries, deadlines, idempotency, replay detection.
- **Right error states:** never convert timeouts into authorization or false success.

### Redirects and failovers are boundaries too

If an HTTP client receives `301`/`302`/`307`/`308` and auto-follows redirects:

- Never automatically send `Authorization` or API keys to unapproved origins.
- Check host, scheme, DNS target, and post-redirect URL.
- Never downgrade HTTPS to HTTP.
- Beware redirects preserving methods/bodies, as `POST` can resend payloads to another target.
- Disable auto-redirects unless contractually needed and verified to protect credentials.

**Retrying to another mirror/region** is valid only when the target is approved, credential/tenant routing matches, and idempotency covers that scope. Never reroute a payment operation to a different provider account simply because the first endpoint timed out.

## 18. Authentication errors differ from transient network errors

A common anti-pattern:

```ts
// INTENTIONALLY WRONG: retrying all failures with a high-privilege token.
try {
  return await provider.call(userScopedToken, request);
} catch {
  return provider.call(adminToken, request);
}
```

This turns connection errors, policy denials, or insufficient-scope tokens into **privilege escalation**.

### On `401`/`403`

- Check whether the token expired, has wrong audience/issuer, lacks scope, or hit a key misconfiguration.
- If refreshable, follow standard flows using credentials matching the right principal and scope.
- Never widen scope or switch to service admin merely for retries.
- On `DENY` authorization, halt the action.
- Distinguish **authentication** errors from **object-permission** errors.
- Audit and monitor permission-error spikes rather than looping retries.

### On TLS errors

Never disable certificate checks, accept wrong hosts, or fall back to plaintext. TLS misconfigurations need operational fixes; blindly retrying identical errors wastes resources and can mask MITM/certificate incidents.

## 19. Guarding against SSRF in retries and callbacks

A service holding HTTP clients and potent credentials can be abused via caller-controlled URLs. Timeouts/retries worsen the risk:

- URL points to metadata endpoints or private networks.
- DNS returns a public IP initially, then shifts to an internal IP on retry.
- Redirect steers requests to attacker-controlled hosts.
- Credentials attach to every attempt even when targets shift.
- Slow callbacks trigger retry floods causing DoS against other systems.

### Defenses

1. For fixed partners, **host/origin comes from server config**; never let clients pass raw URLs.
2. For dynamic webhook callbacks, use isolated low-privilege workers/HTTP clients holding zero payment secrets.
3. Validate schemes, domains, ports, redirects, and actual connection targets; block loopback/link-local/private/metadata per policy.
4. Enforce egress network policies/proxies as an independent layer beyond app validation.
5. Never attach credentials outside matching origins/audiences.
6. Bound attempts, concurrency, body/response sizes, and timeouts.
7. Monitor rate/timeout metrics per destination and tenant.

**A simple URL regex cannot stop SSRF** across DNS rebinding, IPv6, and redirects. Controls are needed at both application and network layers.

## 20. Queues, brokers, webhooks: delivery retries are not execution authority

In async systems, messages redeliver when workers crash or miss ACKs. Partner webhooks also resend after timeouts.

### Three retry sources to distinguish

| Type | Who retries | Risk |
| --- | --- | --- |
| HTTP client retry | Client/gateway/SDK | Repeated requests or side effects before seeing responses |
| Broker redelivery | Queue on un-ACKed message | Worker runs side effects twice |
| Partner webhook retry | Partner missing ACK | Duplicate or out-of-order state/fulfillment updates |

**A message arriving twice does not grant a new execution.** Workers and webhook handlers must check provenance, scope, state, and idempotency.

### Safe queue processing pattern

```mermaid
sequenceDiagram
    participant API as API
    participant DB as Job Store
    participant Q as Queue
    participant W as Worker
    participant EXT as External Provider
    API->>DB: Authorize + persist scoped job J
    API->>Q: Publish jobId J
    Q->>W: Deliver J
    W->>DB: Atomic claim + check scope/permissions
    DB-->>W: J valid
    W->>EXT: Operation with stable key
    EXT--xW: Timeout
    W->>DB: Mark UNKNOWN / needs reconcile
    Q->>W: Redeliver J
    W->>DB: Check state / idempotency
    Note over W: Does not duplicate prior operation
```

### Rules for workers

- Broker ACLs restrict who may publish/consume.
- Messages carry **`jobId`**; never trust self-asserted `runAsAdmin`, `tenantId`, or `isAuthorized`.
- Workers read the **trusted job record**, validating job type, state, scope/expiry, and execution rights per contract.
- Atomic claims, versions/leases, and fencing where needed to stop stale workers from writing.
- External side effects use scoped operation IDs/idempotency.
- After timeouts, neither ACK fake success nor retry blindly forever.
- DLQs/replays are **separate privileged paths**, never bypassing authorization or falling back to admin.
- Workers run with restricted IAM/DB roles.

## 21. Inbox/outbox and distributed transaction limits

A common bug:

```ts
await db.transaction(async tx => {
  await tx.orders.markPaid(orderId);
  await emailProvider.send(receipt);
});
```

If the email sends and the transaction rolls back, the email **cannot be "rolled back."** If the commit succeeds and the process crashes before sending, the email is lost.

### Transactional outbox

Persist **business mutation + outbound event** inside one DB transaction. A separate publisher moves outbox rows to the broker. Consumers process under controls.

```text
DB transaction:
  update business state if authorized
  append audit/event/outbox with operationId
  commit

Outbox publisher:
  publish event, may republish on crash

Consumer:
  verify provenance/job/scope
  dedup by eventId and resource/action
  execute side effect per contract
  persist state
```

**An outbox does not automatically guarantee exactly-once side effects** at email providers, payment providers, or object storage. Target idempotency, inbox/dedup, status lookups, and reconciliation remain necessary.

### Illustrative SQL inbox

```sql
CREATE TABLE consumed_events (
  consumer_name text NOT NULL,
  producer_scope text NOT NULL,
  event_id text NOT NULL,
  first_seen_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_name, producer_scope, event_id)
);
```

`consumed_events` helps only when marking processed aligns with the transaction or side-effect state. **Marking processed before the side effect then crashing** loses work; **marking after the side effect then crashing** causes duplicates. Design this ordering per side-effect type.

## 22. Webhooks: provenance verification, replay, and event ordering

When a provider sends `payment.succeeded`, the handler must:

1. Read payload as required by the signature scheme; bound size.
2. **Verify signature or authentication** per provider contract. If signed over raw body, never alter bytes pre-verification.
3. Check timestamps/nonces or freshness where supported.
4. Use event IDs or equivalent keys to prevent duplicate processing.
5. Map provider account + intent ID → trusted local attempt/order/tenant.
6. Validate amount/currency, event type, and state transition.
7. Persist state changes, audits, and outbox rows in suitable transactions/contracts.
8. ACK/retry per provider spec without creating unauthorized side effects.

### Anti-pattern

```ts
// INTENTIONALLY INSECURE.
app.post("/payment-webhook", async (req, res) => {
  if (req.body.status === "paid") {
    await orders.markPaid(req.body.orderId);
  }
  res.sendStatus(200);
});
```

A forged event can mark any order paid. Retries worsen the impact.

### Valid signature alone is not enough

Signatures verify source/integrity per contract, **never confirming the event belongs to the right order, tenant, merchant, or amount**. Even a validly signed event can:

- Arrive twice.
- Arrive after a newer event.
- Belong to a different provider account.
- Describe a payment intent absent from your system.
- Replay after permissions/job states changed.

Hence **replay resistance and domain state machines** must accompany cryptographic verification.

## 23. Retries can break ordering and state invariants

Consider a payment's events:

```text
t0: payment.created
t1: payment.authorized
t2: payment.captured
t3: payment.failed (stale event arriving late via retry)
```

If handlers use "last write wins," a `CAPTURED` payment can be overwritten with `FAILED`, violating semantics.

### Example transition table

| Current state | Event | Illustrative handling |
| --- | --- | --- |
| `PENDING` | `AUTHORIZED` for right attempt | Transition state if valid |
| `AUTHORIZED` | `CAPTURED` matching amount | Transition to `CAPTURED`, audit |
| `CAPTURED` | Duplicate `CAPTURED` | Keep intact; never fulfill twice |
| `CAPTURED` | Stale `AUTHORIZED` | Never regress state mechanically |
| `FAILED` | Late `CAPTURED` | Reconcile per contract, never overwrite blindly |
| Any | Wrong tenant/account/amount | Do not apply, alert anomaly |

This is conceptual; real state machines follow exact provider and business rules, especially for refunds, chargebacks, and disputes.

### Concurrency at commit time

If two identical webhooks execute concurrently, in-memory dedup checks fail. Use unique constraints, atomic transactions/conditional updates, or operation states so business side effects occur once.

## 24. Reconciliation after financial side-effect timeouts

Reconciliation should prioritize **authoritative state sources**:

1. Query the local payment operation and provider reference if stored.
2. Query the provider via merchant reference/idempotency key or supported lookup APIs.
3. Cross-check **provider account, tenant/order mapping, amount, currency, status, and timing**.
4. On verified success, apply durable duplicate-safe state transitions.
5. On verified failure, update status per policy.
6. If still unclear, remain pending under monitored retry budgets/schedules, escalating to controlled manual review when needed.
7. Audit who/which worker decided, evidence IDs, and observed side effects.

**Never automatically "compensate" an uncertain transaction with a refund** without verifying funds were captured and identifying the exact target. Compensation is itself a new side effect requiring permissions, idempotency, and its own state machine.

## 25. Cancellation: stopping the wait does not cancel side effects

A client closes the browser or cancels an HTTP request; the gateway may propagate cancellation down over RPC. Yet the server or provider may have:

- Already committed the DB.
- Enqueued a job.
- Sent emails or processed payments.
- Reached a non-cancellable phase.
- Lacked cancel support or offered best-effort only.

### Two cancellations to distinguish

| Action | Meaning | Evidence to inspect |
| --- | --- | --- |
| Cancel waiting for response | Client aborts wait / network call aborted | Proves nothing about server/provider stopping |
| Cancel business operation | Request transition to CANCELLED per contract | Server confirms status and whether side effects are reversible |

If an export job already started, setting `CANCELLED` in the DB does not erase generated files or issued links. Cleanup, capability TTLs, and side-effect controls are needed.

### Avoid broad-privilege "cleanups"

On timeouts, never delete all objects by unverified prefixes or reverse every transaction in a tenant. Cleanup must also enforce authorization, resource scope, and idempotency.

## 26. Timeouts/retries in streaming and large uploads

Streaming differs from short JSON requests. A client downloading a file can drop at 80%; full retries waste bandwidth, whereas careless resumes can splice bytes from different file versions.

### Design factors

- Set separate **idle timeouts** and **overall deadlines** where needed.
- Cap sizes, byte counts, rates, concurrency, and durations.
- When supporting resume/range requests, bind **resource version/ETag** so distinct versions never merge.
- Check authorization on every download/resume per chosen capability model.
- Prevent tenant A's upload/resume token from touching object B.
- Multipart uploads need operation IDs, ownership, cleanup, and expiration.
- Stop writing temp files if the principal loses privileges when policy demands re-checks.
- Never log or cache full sensitive streams out of allowed scope.

**A download retry must never accidentally mint new permissions**, long-lived signed URLs, or public objects just to "boost success rates."

## 27. Retries and authorization result caching

Systems may cache `ALLOW` to reduce latency. Yet a coarse `allowed[userId] = true` fails, especially across retries on **different resources** or after role revocation.

### Cache keys and lifetimes

Attributes affecting decisions can include:

- Principal/workload identity.
- Tenant and trusted roles/memberships.
- Action and resource ID.
- Resource owner, classification, version.
- Policy version, grant/approval ID.
- Token or capability expiration.
- Context attributes (environment, risk) per policy.

Not every system needs every field in one key; match your authorization model. Yet **never cache a blanket ALLOW across all objects just because one request succeeded**.

### When the policy service times out

- Never treat a **cache miss** as `ALLOW`.
- Never treat an expired permission as a fresh grant.
- Read-only paths may use explicitly designed cached policies with reviewed TTL/scope; never apply carelessly to privileged actions.
- For sensitive mutations, zero side effects without valid permission proof.
- Keep policy-service circuit breakers separate from authorization; circuit breakers are not permissions.

## 28. Per-tenant and per-resource retries: preventing cascading DoS

One tenant sends failing requests to a provider; automatic retries fill connection pools and queues. Other tenants suffer latency spikes despite having zero failures.

### Reducing blast radius

- Concurrency limits per tenant/action/dependency.
- Retry budgets per tenant or workload class.
- Bulkheads separating user APIs from admin/compliance jobs.
- Queue backlog limits, TTLs, deadlines, and dead-letter handling.
- Dedicated quotas for expensive actions like exports, OCR, or AI inference.
- Cut retries immediately on permanent errors, and throttle gently when providers overload.
- Metrics for **amplification factors** and deep-dependency impact.
- Safe graceful degradation—e.g., pause new payments while allowing authorized history views.

**Rate limits and retry budgets do not replace authorization.** A single request leaking tenant B's data is still a breach.

## 29. Timeouts, retries, and clocks

Incorrect deadlines and expirations cause subtle bugs.

### Monotonic clocks for elapsed time

For **elapsed durations inside one process**, use monotonic clocks where supported so system-clock adjustments do not skew remaining budgets for running operations.

### Wall clocks for cross-system expiry

Token `exp`, webhook timestamps, grant expiries, and absolute `Retry-After` values require accurate wall clocks and clock-skew handling. Reliable time sync is part of operations.

### Propagating deadlines across networks

A process cannot pass its monotonic clock reading across the wire assuming another host shares the same epoch. Typically:

- Pass remaining time budgets or a shared-representation deadline supported by the RPC framework.
- Cap budgets on the receiver so callers cannot request infinite execution.
- Recompute at each hop, reserving time for cleanup/responses.
- Account for clock skew and network latency.

**Never slap one large static timeout onto every operation** regardless of business goals and side-effect risks.

## 30. Do not let timeouts mask configuration and policy bugs

Errors that should generally **not be solved by retrying**:

- Certificate wrong hostname or untrusted TLS chain.
- Token wrong audience, insufficient scope, or revoked.
- Destination outside allowlist.
- Schema-invalid payload or out-of-tenant resource.
- Operation banned by policy/domain state.
- Revoked secret.
- Client calling wrong API version or missing required parameters.
- Provider returning permanent business errors.

Retrying these repeatedly can:

- Hide the real root cause.
- Flood logs and dashboards.
- Trigger account lockouts or rate limits.
- Spam partners.
- Tempt developers into **fail-open** hacks or admin tokens as a "quick fix."

A secure system **separates transient failures from permanent/security failures**, emitting enough errors/telemetry for ops without exposing secrets or unauthorized info to callers.

## 31. Observability: measure operations, not just requests

One payment might have 4 attempts yet only 1 side effect. Logging only the final attempt's status makes proving the truth hard.

| Field or metric | Purpose |
| --- | --- |
| `operationId` | Identifies business intent across attempts |
| `requestId`/`traceId` | Tracks requests and hops |
| `attemptNumber`/`attemptCount` | Detects amplification |
| `actorId`/`workloadIdentity` | Who requested and who executed |
| `tenantId`/`resourceId` | Impact scope, avoiding raw PII |
| `authzDecision`/policy version | Whether valid permission existed at the time |
| `deadlineRemainingMs` | Why retries stopped early |
| `timeoutPhase` | DNS/connect/TLS/write/headers/read/overall |
| `retryReason` | Why retry was triggered |
| `backoffMs`/`Retry-After` | Load pressure and contract compliance |
| `idempotencyOperationRef` | Links side effects to prevent duplicates |
| `providerIntentId`/`jobId` | Reconciles outcomes |
| `outcome` | SUCCEEDED/FAILED/UNKNOWN/PENDING |
| `reconciliationLag` | Delay resolving uncertain states |

### Protecting log data

Never log plaintext access tokens, API keys, raw webhook signing secrets, full payment bodies, unneeded PII, signed URLs, or file contents. Correlation IDs must suffice for debugging without turning logs into **data-leak channels**.

Audit business outcomes **separately from transport telemetry**: a trace showing a timeout does not prove a payment failed.

## 32. Threat model for timeouts/retries

STRIDE scenarios paired with failure injection:

| Threat | Attack/failure path | Mitigation |
| --- | --- | --- |
| **Spoofing** | Retries reuse wrong account/tenant token | Identity binding, scoped token caches, audience checks |
| **Tampering** | Payload changes between attempts under same key | Request fingerprints, immutable operation records |
| **Repudiation** | Cannot trace which command triggered transaction | Operation IDs, attempt/audit correlation |
| **Information disclosure** | Redirect on retry sends bearer token to foreign host | TLS/host/egress policies, never forward secrets |
| **DoS** | Retry storms, queue redeliveries, unjittered backoffs | Bounded retries, budgets, bulkheads, breakers |
| **Elevation of privilege** | Admin key fallback on 403/timeout | No privilege expansion, execution-point AuthZ checks |
| **Replay** | Old webhooks/jobs re-run post-revocation | Signatures/freshness/inbox/idempotency, scoped job grants |
| **Consistency failure** | Post-commit provider timeout causes double pay | Stable operation IDs, provider idempotency, reconciliation |

### A security review question

> If an attacker intentionally triggers **repeated timeouts or retries** using valid yet slow/expensive requests, can they expose data, exhaust resources, or push the system into unauthorized operations?

Do not test only `200` responses. Test **lost responses after commit**, shifting scopes, and redeliveries.

## 33. Acceptance test matrix

| Scenario | What must be proven |
| --- | --- |
| Valid GET hits transient network error | Retries within deadline; authorization intact |
| User A requests tenant B's order | DENY, zero provider calls even with retries |
| Provider times out after creating intent | Operation goes `UNKNOWN`/`PENDING`; zero duplicate intents |
| Client retries same idempotency key/payload | Reuses business operation, no extra side effects |
| Same key with different payload | Conflict, never reuses out-of-scope result |
| Client/gateway/SDK all have retries enabled | Attempts never multiply past budget |
| Provider returns `429` + valid `Retry-After` | Honors policy and deadline, avoids retry floods |
| Provider returns sustained `503` | Bounded backoff/jitter; breakers/backpressure engage |
| HTTP `403` | Never retries with admin credentials |
| Token expired | Refreshes matching audience/scope if permitted; never escalates |
| Invalid TLS certificate | Never connects plaintext or skips checks |
| HTTP redirect to foreign host | Sends no tokens/PII to unapproved hosts |
| Schema-invalid response payload | Never infers success or mass-assigns fields |
| Webhook missing/invalid signature | Zero payment state updates, zero fulfillment |
| Valid webhook delivered twice | Never fulfills twice |
| Validly signed webhook with wrong amount/account | Never updates another order |
| Events arrive out of order | State machine never regresses incorrectly |
| Worker crashes after provider side effect | Redelivery creates no new operation |
| Job grant expires prior to retry | Never executes outside permission model |
| User revoked mid-flight | Handled per policy, zero scope expansion |
| In-process mutex under multiple replicas | Test catches missing atomic DB/claims if present |
| Tenant A exhausts retry budget | Does not consume tenant B's quota |
| Policy service timeout | Never defaults to ALLOW |
| Download stream breaks mid-way | Never splices wrong file version or leaks objects |
| Client cancels post-send | Side effect tracked, never assumed rolled back |
| Signed URL passes TTL | Unusable past granted expiry per contract |
| Heavy retry logging | Exposes zero tokens or sensitive data |
| Valid flow with healthy dependencies | Completes accurately within latency/cost targets |

### Given–When–Then

```gherkin
Scenario: Timeout after side effect does not double-charge
  Given order O1 of tenant A has payment operation OP1
  And the provider created an intent for OP1 but the response was lost
  When the client retries payment using the same operation and idempotency key
  Then the service creates no independent out-of-contract operation
  And the provider outcome is safely queried or reconciled

Scenario: Retries never expand caller privileges
  Given user A lacks payment.refund on payment P
  When a refund request returns HTTP 403 or hits a policy timeout
  Then the service never retries with an admin token
  And zero refund commands reach the provider

Scenario: Redirects never leak credentials
  Given an outbound client holds a token scoped exclusively for provider X
  When provider X returns a redirect to an out-of-allowlist host
  Then the client sends no token to that host
  And the request is blocked by destination policy

Scenario: Duplicate webhooks do not double-fulfill
  Given valid event E already marked payment P succeeded
  And fulfillment for order O was created
  When the same event E arrives again
  Then state remains valid
  And no duplicate fulfillment occurs outside contract

Scenario: Deadlines prevent overly long retries
  Given an operation has only 100 ms before its deadline
  And the next attempt requires timeout/backoff exceeding 100 ms
  When the retry policy evaluates retrying
  Then no under-budgeted attempt is launched
  And an appropriate status is returned rather than hanging indefinitely

Scenario: One tenant cannot trigger a retry storm for all tenants
  Given tenant A experiences high transient failures
  And tenant B executes valid operations
  When tenant A's retry budget is exhausted
  Then retries stop exceeding A's budget
  And throttling protects B from unnecessary impact
```

**Inspect real state** across databases, queues, provider sandboxes, object storage, and audits. An API returning `504` after charging twice is a failure; an API returning `403` after sending a refund is also a failure.

## 34. Fault injection for hard-to-reproduce points

In test/sandbox environments, simulate:

```text
A. DNS timeout before establishing connection.
B. TCP connect timeout.
C. TLS handshake failure due to invalid certificate.
D. Request body sent, server hangs without response.
E. Provider commits side effect then drops response.
F. Gateway times out before downstream finishes.
G. SDK and gateway both retry causing amplification.
H. Provider returns 429 with Retry-After exceeding deadline.
I. Broker redelivers after worker called provider without ACKing.
J. Webhook events arrive duplicated and out of order.
K. User loses permission while operation sits in queue.
L. Token expires or is revoked before a new attempt.
M. Cache/connection pool mixes tenants between retries.
N. Circuit breaker opens while operation is UNKNOWN.
O. Stale worker continues processing after lease expiry.
P. Client cancels after provider already received request.
```

At each point, answer:

- Does the **Operation ID** stay intact?
- Are attempts/deadlines and backoffs bounded reasonably?
- Which side effects may have happened before failure?
- Is there cross-tenant, token-leak, or privilege-escalation risk?
- Can unknown states be reconciled and recovered safely?
- How are errors classified, audited, and observed?

**Never inject real faults against production payments or sensitive data just to test retries.** Use sandboxes, controlled fault injection, and test networks in appropriate environments.

## 35. Sample ADR: timeout and retry policy for payments

```text
Title:
  Bounded retry and reconciliation for payment operations.

Context:
  Checkout API calls an external payment provider.
  Client, gateway and SDK previously retried independently.
  A provider timeout may happen after payment intent creation.

Security invariants:
  - User cannot pay/refund outside authorized order/tenant.
  - One business payment operation cannot multiply side effects
    merely because of retry.
  - TLS, audience, destination and token scope remain enforced.
  - Unknown result must not be converted to success or failure.
  - Webhook duplicate/out-of-order must not double-fulfill.
  - Tenant A cannot consume all retry capacity of tenant B.

Decision:
  - Create durable payment operation before provider side effect.
  - Bind operationId/key to tenant, actor, action, order and payload.
  - Provider adapter owns bounded retry; disable conflicting
    gateway/SDK retries when possible.
  - Use overall deadline, per-attempt timeout, exponential
    backoff with jitter and retry budget.
  - Retry only transient failure and idempotent operations
    according to the provider's actual contract.
  - Record UNKNOWN when provider outcome is uncertain.
  - Reconcile via stable reference and verified provider state.
  - Verify webhook signature/freshness, mapping, state and dedup.
  - No authz bypass/admin fallback; strict TLS and fixed origin.
  - Audit operation and attempts without secrets or excessive PII.

Alternatives:
  A. Retry every failed HTTP request immediately.
  B. Never retry anything and return 500 to client.
  C. Durable operation + bounded retry + idempotency/reconcile.

Chosen:
  C. A causes duplication and overload; B cannot resolve
  ambiguous provider results and worsens user experience.

Tradeoffs:
  Extra operation state, reconciliation workers and monitoring.
  More complex tests and provider contract dependency.
  Better control of data, availability, blast radius and side effects.

Acceptance:
  Lost response after commit does not duplicate payment.
  403 never triggers privilege escalation.
  Retry amplification stays within configured budget.
  Webhook replay and wrong tenant do not cause fulfillment.
  Valid checkout still completes under normal conditions.
```

A complete ADR must also document **empirical timeout values**, retry ownership layer, real provider idempotency limits, key TTLs, manual-review procedures, and residual risks. Never pick second counts by guesswork.

## 36. Workflow for implementing safe retry policies

### Step 1 — Inventory operations and dependencies

List all HTTP/gRPC clients, gateways, SDKs, workers, webhooks, DB transactions, queues, and external side effects. Identify where retries are currently enabled on each path.

### Step 2 — Classify semantics and side effects

Mark:

- Read-only or mutation?
- Idempotent by contract or not?
- Is the side effect reversible?
- Who is the source of truth?
- Which user/tenant/resource is affected?
- If responses drop after commit, how do we reconcile?

### Step 3 — Write security invariants

For example, "Never charge an order twice due to retries" and "Never use tenant B's token for tenant A's attempt." Write negative tests before changing policies.

### Step 4 — Design deadlines and retry ownership

Pick end-to-end budgets from SLOs, agree on a single retry-owning layer, and prevent multiplying attempts. For slow work, use durable-state async operations/jobs.

### Step 5 — Design idempotency

Define operation IDs, fingerprints, unique constraints, states, and TTLs; specify handling for matching-key payload mismatches, in-flight requests, and expired records.

### Step 6 — Restrict permissions and communication targets

Use credentials scoped to the exact provider/account/action, TLS and cert validation, host allowlists/egress, and response validation; never forward secrets across redirects.

### Step 7 — Add backoff, jitter, budgets, and overload controls

Cap attempts, deadlines, concurrency, `Retry-After`, breakers/bulkheads; monitor retry amplification by tenant and endpoint.

### Step 8 — Handle UNKNOWN and reconciliation

Never treat timeouts as rollbacks. Build provider lookups, webhook verification, idempotent state transitions, audits, and authorized manual review where needed.

### Step 9 — Test faults and concurrency

Inject faults before/after side effects; test redeliveries, concurrent retries, revocations, token expiries, wrong tenants, redirects, TLS failures, and quotas.

### Step 10 — Deploy and monitor

Roll out gradually; measure attempts per operation, unknown-outcome rates, duplicate prevention, reconciliation lag, dependency load, and authz errors. Maintain rollbacks that **never restore infinite retries or admin fallbacks**.

## 37. Common misconceptions

**"A timeout proves the server never received the request."** False. The request may have executed with the response lost.

**"More retries always improve availability."** Not when dependencies are overloaded or every layer multiplies attempts; retry storms cause outages.

**"Exponential backoff alone is enough."** You still need jitter, bounded attempts, deadlines, retry budgets, and idempotency controls.

**"POST can never be retried."** It can be retried safely if the operation has a sound idempotency/reconciliation contract; never assume every POST is safe by default.

**"GET is always safe regardless of implementation."** A GET that captures payments is a design flaw; method names cannot rescue bad implementations.

**"Idempotent PUT/DELETE means duplicate side effects never happen."** Intended semantics are idempotent, yet notifications, audits, and external effects still require proper design.

**"HTTP 500 means the operation rolled back."** No; side effects before the crash may have persisted.

**"HTTP 200 means payment succeeded."** Not necessarily; the body may report `PENDING` or a non-final state.

**"An idempotency key is proof of authorization."** No; authentication and object-level authorization remain mandatory.

**"Just generate a new UUID every retry to avoid collisions."** That spawns multiple distinct operations; use a stable key for the same intent.

**"DB transactions cover email and partner APIs."** No; external side effects need outboxes, idempotency, or reconciliation.

**"Broker exactly-once means the provider is also exactly-once."** Internal delivery guarantees never imply external side-effect guarantees.

**"If permission fails, retry with admin credentials."** That is privilege escalation; permission errors are not transient faults to bypass.

**"On TLS errors, temporarily disable certificate validation."** Weakens endpoint verification and risks leaking secrets; fix the configuration properly.

**"Always retry 429/503 immediately."** `Retry-After`/backoff and budgets are required; stop once deadlines expire.

**"Client cancel cancels the server transaction."** Cancellation is usually best-effort; side effects may continue.

**"Request-local timeouts suffice across the system."** Multiple hops have differing timeouts and per-layer retries; enforce end-to-end budgets.

**"An expired signed URL on the client cuts active streams instantly."** Capability TTLs do not guarantee tearing down active connections; verify storage contracts and sensitivity.

**"One shared rate limit for all tenants is fair."** One failing tenant can exhaust retry budgets; isolate appropriately.

## 38. Scenario exercises

### Scenario A — Lost response after charging

A client submits a payment with `opId=O1`; the provider creates an intent, then the response drops. The backend retries with `opId=O2`.

*Task:* identify why duplication occurs; design an operation record, stable key, `UNKNOWN` state, and reconciliation. Distinguish the points where the provider may have already processed the request.

### Scenario B — Gateway and SDK both retrying

A request crosses three services, each allowing up to 3 attempts, all calling a provider returning `503`.

*Task:* compute maximum amplification under that layering, choose one retry-owning layer, and design retry budgets, jitter, and end-to-end deadlines.

### Scenario C — Retry after HTTP 403

A user-facing service gets `403` from a partner and retries automatically using an admin-privileged key to "reduce error rates."

*Task:* analyze privilege escalation, design policy separating authentication/authorization, and handle token expiry without widening scopes.

### Scenario D — Duplicate webhooks

A provider delivers `payment.succeeded` twice due to a missed ACK; two workers both create shipments.

*Task:* design inbox/idempotent fulfillment, unique constraints, order mapping, ACKs, and concurrent delivery tests.

### Scenario E — Provider returns 429

A provider returns `429 Retry-After: 30`, while the request deadline has 2 seconds left. The SDK sleeps 30 seconds inside the HTTP request.

*Task:* explain how to honor budgets, switch to async operations or return pending states, and bound memory/connections.

### Scenario F — Redirect leaks tokens

A partner API returns a redirect to an external host. The HTTP client forwards the `Authorization` header automatically and retries when the new target is slow.

*Task:* mark trust boundaries, design destination allowlists, TLS, credential scoping, redirects, and egress controls.

### Scenario G — Job replayed after revocation

An export job was created while the user held permissions; the user's access was revoked prior to DLQ replay. The worker uses credentials able to read any tenant.

*Task:* compare recheck-at-execution against durable scoped grants, propose timeouts/TTLs, and verify no data leaks.

### Scenario H — Resumable file download stream

A client downloads 80% of file D1 before dropping. Meanwhile D1's contents and the user's permissions both change.

*Task:* design per-download authorization, ETag/version binding, `Range`/`If-Range`, token/capability TTLs, and revocation behavior.

### Scenario I — Token cache mixes accounts

Two tenants call the same partner. Retry logic reads `lastProviderToken` from a singleton; tenant A can end up using tenant B's token.

*Task:* design credential caching keyed by tenant/provider/account/audience/scope; add an interleaved two-request test.

### Scenario J — Policy timeout yet transaction proceeds

The policy service stops responding. The payment service catches the error and permits transactions to "keep the business running."

*Task:* explain fail-open risks, specify return states, bounded policy verification retries, and zero side effects without ALLOW.

### Scenario K — Canceling request after job creation

A client closes the browser after the backend enqueues an email job. The worker sends it anyway while the user believes the action canceled.

*Task:* distinguish canceling a response from canceling an operation; design job states, expirations, cancel permissions, idempotency, and status reporting.

### Scenario L — Retry storm starves another tenant

Tenant A sends external API requests that time out repeatedly, triggering many attempts; tenant B sends normal requests sharing the same connection pool.

*Task:* propose per-tenant retry budgets, bulkheads, concurrency limits, backpressure, and impact metrics.

## 39. Pre-deployment timeout/retry review checklist

1. Are **business operation**, network request, attempt, and external side effect defined as distinct concepts?
2. For each API, are side effects, retryability, and authoritative state sources classified?
3. When timeouts occur post-send, does the system avoid assuming "the server did nothing"?
4. Are overall deadlines and cross-hop time budgets enforced?
5. Are DNS/connect/TLS/write/read/idle and total timeouts understood accurately for the live HTTP client/proxy?
6. Do streams have both idle timeouts **and** total duration/size limits?
7. Is retry ownership clear across client, gateway, BFF, service, SDK, and worker?
8. Is **retry amplification** prevented across multiple layers?
9. Are max attempts, deadlines, retry budgets, backoff caps, and jitter configured?
10. Are HTTP statuses and transport errors classified by **operation semantics**?
11. Are permanent/authz/TLS errors separated from transient errors to avoid blind retries?
12. Do `401`/`403` never trigger fallbacks to admin tokens?
13. Are tokens/certificates/destinations/audiences/scopes verified across every attempt and redirect?
14. Are retries/failovers free of SSRF, credential leaks, or HTTPS downgrades?
15. Do side-effecting operations carry a **stable idempotency key** across retries?
16. Are keys bound to principal, tenant, action, resource, payload fingerprint, and proper retention?
17. Are same-key retries with mismatched payloads rejected rather than reusing wrong results?
18. Where providers lack idempotency, are reconciliation methods and residual risks documented?
19. Does the database enforce unique/conditional updates or transactions against concurrent attempts?
20. Do off-DB side effects track `UNKNOWN`/`PENDING` states when outcomes are uncertain?
21. Do outboxes/inboxes/consumers handle duplicates, redeliveries, and crashes per contract?
22. Do webhooks verify provenance/signatures/freshness and map tenant/order/amount accurately?
23. Are out-of-order events handled by state machines and reconciliation?
24. Do post-revocation job retries obey recheck or scoped durable grant models?
25. Do workers enforce broker ACLs, trusted job records, least-privilege IAM/DB roles, and idempotency?
26. Do circuit breakers shed load without dropping policies or fabricating fake successes?
27. Do bulkheads/quotas/retry budgets stop one tenant from exhausting another tenant's resources?
28. Is client cancellation separated from server/provider operation cancellation?
29. Do file streaming/resumes enforce resource versions, permissions, and suitable capability TTLs?
30. Can metrics/audits trace attempts per operation without leaking tokens/PII?
31. Do tests simulate lost responses **after provider commit**, not only pre-send errors?
32. Do negative tests verify **no duplicate side effects, no privilege expansion, no cross-tenant mixing** across DB, queues, and partner sandboxes?
33. Does the ADR document deadlines, retry owners, idempotency contracts, reconciliation, trade-offs, and residual risks?

## Takeaways

- **Timeouts only cap waiting time; they never prove the receiver stayed idle or rolled back.**
- **Safe retries require business contracts:** idempotency, authorization, authoritative state, and reconciliation on uncertain results.
- **Bound every attempt:** end-to-end deadlines, per-attempt timeouts, max attempts, backoff, jitter, and retry budgets.
- **Avoid amplifying failures:** coordinate retries across gateways, services, SDKs, brokers, and workers; shield dependencies and other tenants with breakers, bulkheads, and backpressure.
- **Keep communication secure:** TLS/certificates, right endpoints, audiences, token scopes, and minimal data; never fall back to admin/plaintext or send credentials along unknown redirects.
- **Queues, webhooks, and external APIs can duplicate or reorder:** enforce state machines, trusted jobs, signatures, mappings, and side-effect idempotency.
- **Fail securely:** without an explicit ALLOW or verified business outcome, never grant privileges or mark success.
- **Failure testing is the strongest proof:** drop responses post-commit, force concurrent retries, replay events, revoke permissions, and inspect real effects.

When reviewing an architecture, ask: **"If the partner executed the operation yet the response dropped, and this request retries from three layers while user permissions change, does the system still prevent duplicate side effects, prevent privilege escalation, and reconcile the outcome?"** The right answer points to **operation IDs, authorization checks, deadlines/budgets, idempotency, UNKNOWN states, and negative tests**—never merely `retries: 3` in an HTTP client.

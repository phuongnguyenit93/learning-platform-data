# Failure Modes in Distributed Calls

## 1. Lesson Objectives and Context

A local function call typically returns a result or throws an exception within the same process. By contrast, a **distributed call** traverses networks, proxies, identity services, message brokers, or services spanning different administrative domains. The caller may not know whether the callee finished processing even after the connection drops. This uncertainty is the root of many security flaws, data discrepancies, and cascading outages.

This lesson belongs to the **Secure distributed composition** chapter within the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. The module scope applies the principles of **least privilege, secure defaults, defense in depth, and fail-safe error handling**, while identifying trust boundaries, reducing attack surface, and evaluating architectural decisions before implementation.

After this lesson, learners can:

- Distinguish failures of **non-execution**, **possible execution with lost response**, **partial execution**, and **semantic mismatch** in distributed calls.
- Design timeouts, deadlines, retries, circuit breakers, bulkheads, rate limits, and backpressure without turning network failures into security vulnerabilities.
- Select **idempotency**, state reconciliation, Sagas, or asynchronous processing mechanisms suitable for operations with side effects.
- Maintain **security invariants** when authentication, authorization, tenant routing, or dependent services fail.
- Test lost responses, duplicate execution, out-of-order arrivals, expired tokens, policy engine failures, and post-incident recovery with observable evidence.

**Opening scenario:** An ordering API sends a charge command to Payment Service. Payment Service completes recording the transaction, yet the response packet is lost. Gateway returns a timeout to the client; the client retries, and the system sends a second charge command. At the HTTP level, both calls might end in a "network error," yet in business terms **money may have been charged once or twice**. If the retry path skips authentication to "recover fast," the outage also turns into a security vulnerability.

The core principle is: **a failure observed at the caller does not mean the operation failed at the callee**, and **recovering a distributed call must never weaken authentication, authorization, or business integrity**.

## 2. Modeling a Distributed Call

Consider an order creation path:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Order Service
    participant P as Payment Service
    participant D as Payment DB
    C->>G: POST /orders (credential, idempotency key)
    G->>G: AuthN + ingress policy
    G->>O: Create order command (internal identity)
    O->>P: charge(paymentIntent, idempotency key)
    P->>D: Persist transaction
    D-->>P: COMMIT
    P--xO: Response lost
    Note over O,P: Caller sees timeout; remote state uncertain
    O-->>G: PENDING / needs reconciliation
    G-->>C: 202 + operation_id
```

At the **Order Service → Payment Service** boundary, multiple entities and states exist:

- **Caller** sends the request and sees only its local outcome.
- **Callee** may receive, process, write to a database, or call additional services.
- **Transport** (network, proxy, load balancer, TLS, HTTP/gRPC) may drop before or after the callee produces side effects.
- **Secondary dependencies** (database, fraud detection, bank) may succeed or fail independently.
- **Trust boundaries** arise when passing identities, permissions, data, tokens, or business decisions to another service.

A trace can show where a request traveled, yet does not replace commit proof at the authoritative state-holding system.

### 2.1. Do Not Equate Three Outcome Types

| Outcome seen by caller | What may have happened at callee | Safe behavior |
| --- | --- | --- |
| Rejected before sending | Request not sent; no side effects from this call | Return appropriate error; record block evidence per policy |
| Connection failed before transmission | Usually unprocessed, though proxies/retries can complicate reasoning | Retry only when known safe; keep same request intent |
| Timeout/disconnect after sending | **Unknown** whether executed/committed | Mark state uncertain; query/reconcile via operation ID |
| HTTP 5xx | May have partially processed or completed before error response | Never assume "not done"; apply idempotency and reconciliation |
| HTTP 4xx | Usually contract/auth/policy error, depending on API semantics | Do not blindly retry; fix cause, uphold permission policy |
| HTTP 2xx | Callee claims processed per contract | Verify contract and final state for sensitive actions |
| Returned 202 Accepted | Work accepted, **no final outcome yet** | Track operation ID via authenticated API/event |

HTTP status alone does not establish cross-system atomicity. If using gRPC, queues, or other protocols, define analogous rules for status, retry hints, and acknowledgement semantics.

## 3. Failure Mode Taxonomy and Security Impact

| Failure mode | Symptom | System and security risk | Risk-reducing design |
| --- | --- | --- | --- |
| **Crash-stop** | Target service halts mid-processing | Half-finished state, held locks, missing audits | Local transactions, durable state machines, recovery |
| **Network timeout/partition** | No response received | Caller retries cause duplicate side effects; true state unclear | Deadlines, idempotency, reconciliation by stable ID |
| **Partial failure** | Some steps succeed, others fail | Order created without charge, or vice versa | Sagas/compensation, explicit intermediate states |
| **Duplicate delivery** | Message/request arrives multiple times | Repeated writes/charges/permission grants | Dedup + idempotent transitions at enforcement point |
| **Out-of-order delivery** | Old event arrives after new event | State regresses; revoked permissions reactivate | Versions/sequences, expected-state transitions, freshness checks |
| **Stale read/cache** | Reading old decision after change | Revoked tokens or old tenant rights accepted | Decision age limits, revalidate sensitive operations |
| **Retry storm** | Load surges when dependency slows | Small glitch cascades into outage; quota exhaustion | Retry budgets, jitter, circuit breakers, backpressure |
| **Dependency unavailable** | IAM/KMS/policy DB down | Fallback code grants unauthorized access | Fail securely; use only vetted, bounded fallbacks |
| **Data/schema mismatch** | Message parses yet is misunderstood | Lost tenant, defaults flip to public/approved | Validate schema/semantics; reject unknown states |
| **Clock skew/expiry** | Clocks differ across nodes | Token/lease expiry misread, replay windows | Time sync, bounded expiry checks and leeway |
| **Lost acknowledgement** | Worker finishes, ack fails to reach broker | Message redelivered | Ack after commit, idempotency, checkpoints |
| **Compromised downstream** | Target returns spoofed data or directives | Misusing callee as false authority, SSRF/data leaks | Peer authentication, output validation, least-privilege services |

Evaluating each mode must name the **affected business action**: reading data, transferring funds, granting permissions, locking accounts, issuing artifacts, or sending emails. The same timeout may be relatively safe to retry for pure reads, yet highly dangerous for state-mutating operations.

## 4. Define Security Invariants Before Choosing Resilience Mechanisms

A **security invariant** is a condition that must always hold regardless of which service version runs, how many retries occur, or whether network errors happen.

Example for a multi-tenant payment platform:

1. **Input authentication:** every request causing business effects ties to an authenticated identity; IAM errors never turn anonymous requests into valid ones.
2. **Resource-level authorization:** actors may only touch resources of their permitted tenant/permissions. Client-supplied `X-Tenant-ID` headers are not proof of permission.
3. **Intent uniqueness:** an approved payment intent cannot produce two charge records merely due to HTTP retries or event redelivery.
4. **Amount and recipient bounds:** amounts/destination accounts bind to verified intents; callers cannot reuse an idempotency key with a different payload.
5. **Valid state transitions:** `PENDING → CONFIRMED` or `FAILED` based on evidence; timeouts never auto-become `FAILED` if the bank may have completed.
6. **Reliable auditing:** approval decisions and key state transitions are logged with identity, operation ID, and timestamp; never log secrets.
7. **No error leakage:** timeouts, not-founds, and diagnostics never reveal the existence of another tenant's resources.

### 4.1. Where Are Invariants Enforced?

```mermaid
flowchart LR
  C["Client"] --> G["Gateway: authn, rate limit"]
  G --> O["Order: ownership + intent"]
  O --> P["Payment: authz + idempotency"]
  P --> DB[("DB: unique constraint + transaction")]
  P --> X["Provider: stable idempotency key"]
  O --> E["Event processor: dedup + state checks"]
  POL["Policy source"] -.->|Verified decision| O
  POL -.->|Verified decision| P
```

Each layer upholds an invariant where **information and authority** reside to decide. The Gateway cannot be the sole authorization layer: Payment Service must verify the calling workload's permission and payment intent state; the database needs constraints preventing duplicate writes when two workers race.

## 5. Timeouts, Deadlines, and Cancellation

A **timeout** bounds waiting on one operation. A **deadline** is an absolute timestamp by which the entire request must finish or stop waiting. **Cancellation** tells subtasks to halt work when results are no longer needed. These three mechanisms protect resources yet **do not automatically undo already-executed side effects**.

### 5.1. End-to-End Time Budgets

Suppose a request targets a **2-second** maximum. Gateway must not wait 2 seconds on Order Service, Order Service wait 2 seconds on Payment, and Payment wait 2 seconds on the provider. Otherwise total latency can far exceed the target.

Designs should:

- Propagate **remaining deadline** across trusted hops, capping excessively large or unreasonable caller-supplied values.
- Reserve budget for auth, database, network, result checks, and responses.
- Stop issuing new calls if remaining time is insufficient; never extend deadlines just because an error occurred.
- Use separate timeouts for connect, TLS handshake, and response where libraries support them.
- Cap concurrency when many requests wait on a slow dependency.

Illustrative allocation example:

| Stage | Max budget | On budget overrun |
| --- | --- | --- |
| Gateway auth and routing | 150 ms | Reject or return classified error; never skip auth |
| Order pre-payment processing | 250 ms | Halt before sending costly/money-moving operations if budget insufficient |
| Payment + provider | 1,100 ms | Mark state uncertain if request was already sent |
| Status check/write and response | 300 ms | Return operation ID/202 if contract allows |
| Variance buffer | 200 ms | Avoid designing at 100% budget |

These figures are illustrative, not universal thresholds. Measure real latencies, SLOs, cross-region variance, and operation types. **Deadline expiration must never turn an uncertain transaction into "definitely not executed."**

### 5.2. Cancellation Does Not Equal Rollback

If the caller sends a cancel after Payment Service already persisted successfully, cancellation typically stops only unstarted or interruptible work; it cannot guarantee erasing a committed transaction. Thus, APIs need states like `IN_PROGRESS`, `SUCCEEDED`, `FAILED`, `UNKNOWN`, or suitable equivalents with clear reconciliation paths.

Never use timeouts as a "default allow" mechanism when an authz policy server is slow. For sensitive actions, permission-check failures must prevent execution unless a pre-approved, tightly scoped fallback decision mechanism exists.

## 6. Safe Retries and Limiting Load Amplification

Retries help with transient errors like dropped connections or certain overloads, yet misconfigured retries can turn minor blips into **retry storms** or duplicate side effects.

### 6.1. Retry Selection Rules

| Operation type | Retryable? | Conditions |
| --- | --- | --- |
| Pure reads, no side effects | Usually yes | Timeout/deadline and retry budget; ensure authorized reads |
| Writes with enforced idempotency | Within limits | Same key and payload; downstream guarantees dedup |
| Writes without idempotency | High risk | Needs reconciliation or redesign; never blindly retry on unknown outcome |
| Authn/authz failures | Generally do not auto-retry like network glitches | Distinguish expired tokens, config bugs, and policy denials; never bypass |
| Validation errors (4xx) | Usually no | Must fix inputs or conditions; never escalate privileges |
| Throttle/overload | Conditionally | Honor `Retry-After` when trusted; jitter, total budget |

`5xx` codes do not mean "always safe to retry"; a system can commit and then fail while writing the response. Establish per-endpoint retry contracts, especially for transaction-creating `POST`s or privilege-granting actions.

### 6.2. Exponential Backoff With Jitter

A common strategy increases wait times exponentially and adds randomness so clients do not retry in lockstep. Illustrative example:

```text
max_attempts = 3             # including initial call
base_delay = 100 ms
cap_delay = 800 ms
sleep = random_uniform(0, min(cap_delay, base_delay * 2**retry_index))
stop_when = deadline_expired OR retry_budget_exhausted
```

Not every request needs three attempts; retry counts should reflect deadlines, task nature, and dependency capacity. If Gateway, Order, and Payment each retry three times, a single request can trigger **up to 27 calls at the deepest tier** in the worst case. Place retries at **one deliberate layer**, or coordinate a shared budget across layers.

### 6.3. Retries Must Preserve Intent, Never Escalate Permissions

When retrying a transaction:

- Reuse the **operation ID and idempotency key** of the same intent; never mint a new key for the same operation when the outcome is unclear.
- Keep verified business fields unchanged. If amount/recipient changes, it is a **new intent** requiring fresh evaluation.
- Verify caller and permissions at the side-effect point per policy. Never use "the first attempt was valid" to run a brand-new task after permissions were revoked.
- Never extend token lifetimes or usage rights past policy merely because retries took longer.
- Enforce resource caps and attempt limits; offer status endpoints so clients poll instead of repeatedly creating new transactions.

## 7. Idempotency, Deduplication, and "Exactly Once"

An **idempotent operation** is one where repeating it with the **same intent** produces the same business effect as executing it once. For example, "set resource status to `DISABLED`" achieves idempotency more naturally than "add 100 to balance."

In real distributed networks, guaranteeing a message is **delivered exactly once across all layers** is very difficult. Even when a broker provides scoped exactly-once features, systems still face external side effects (banks, email). Reliable designs typically combine **at-least-once delivery + idempotent processing + reconciliation**.

### 7.1. Idempotency Keys Must Bind to Caller and Content

A safe key for payment creation must be:

1. Generated or determined with sufficient unpredictability/uniqueness in the appropriate scope.
2. Bound to **tenant, subject, operation type**, and **canonical payload hash** or server-created intent ID.
3. Stored alongside processing state and outcome consistently.
4. Checked under concurrency via unique constraints/transactions, never `SELECT` followed by `INSERT`.
5. Retained long enough for the retry/replay window, with defined post-expiry rules.

| Request with same key | Expected behavior |
| --- | --- |
| Same tenant, same intent, succeeded | Return saved outcome or current status; execute no extra side effects |
| Same tenant, same intent, in progress | Return `IN_PROGRESS`/202 and tracking reference; start no new transaction |
| Same key, different payload/amount | Reject conflict, e.g., 409; never alter old transaction |
| Different tenant, same key string | Isolate scope; never return another tenant's data |
| Invalid or expired key | Handle per explicit contract; never implicitly restore lost permissions |

**Never use idempotency keys as credentials.** Knowing a key does not grant access to query someone else's transaction status. Status endpoints still authenticate and authorize by tenant/resource.

### 7.2. Push Uniqueness Down to Where Side Effects Occur

If only Gateway stores the key while Payment Service receives two separate commands via a queue, duplicates can still happen. Enforce unique constraints or matching transactions **at the ledger-writing service**, alongside a **stable downstream idempotency key** when calling providers that support it.

State machine example:

```mermaid
stateDiagram-v2
  [*] --> PENDING: Intent verified
  PENDING --> PROCESSING: Worker claims task
  PROCESSING --> SUCCEEDED: Valid commit evidence
  PROCESSING --> FAILED: Terminal failure evidence
  PROCESSING --> UNKNOWN: Timeout / lost response
  UNKNOWN --> SUCCEEDED: Reconciliation confirms success
  UNKNOWN --> FAILED: Reconciliation confirms failure
  UNKNOWN --> PROCESSING: Permitted retry with same key
  SUCCEEDED --> [*]
  FAILED --> [*]
```

**Never allow a `UNKNOWN → FAILED` transition based solely on caller timeout.** State confirmation must come from the side-effect-owning system or authoritative reconciliation records.

## 8. Partial Failures and Multi-Service Transactions

An `Order → Inventory → Payment → Shipping` chain has no single database transaction. If Inventory reserved stock, Payment succeeded, and Shipping failed, the system sits in a **partially completed** state.

### 8.1. Why "Roll Back Everything" Is Not Simple

A compensating call is not necessarily an atomic rollback. Once payment is captured, a refund is a **new transaction** that can take time, fail, or incur fees. Once a confirmation email is sent, you cannot "un-send" the user reading it. Once an order goes to a carrier, cancellation requests may not guarantee halting shipment.

Therefore, Saga designs must:

- Identify **which side effects each step produces** and **the authoritative state source**.
- Define observable intermediate states; avoid reporting "Completed" prematurely.
- Provide **compensating actions** where applicable while recognizing **incompletely compensatable** operations.
- Ensure compensation steps also enforce idempotency and authorization checks.
- Support reconciliation/manual review when outcomes cannot be determined.

### 8.2. Ordering Saga Example

| Step | Action | On failure / lost response | Security policy |
| --- | --- | --- | --- |
| 1 | Create `PENDING` order | Keep safe state, return operation ID | Verify tenant/ownership |
| 2 | Reserve inventory | Retry by reservation ID or reconcile | Never reserve stock of another tenant |
| 3 | Charge payment | Use stable payment intent/key; query status on timeout | Never double-charge; validate amount |
| 4 | Create shipment request | On failure, place in bounded retry queue | Do not send out-of-scope addresses to carrier |
| 5 | Complete | Transition to `CONFIRMED` only once preconditions hold | Record audit and emit events post-commit |
| Compensate | Release stock, refund if needed | Track separate outcomes; may require manual review | Disallow unauthorized actors from issuing refunds |

**Protecting business integrity** is the main goal: individual steps can be asynchronous, yet users and accounting systems must never receive false states. If policy forbids shipping before payment confirmation, workers must never fall back to "assume paid" during a Payment Service timeout.

### 8.3. Transactional Outbox and Inbox

The **transactional outbox** pattern persists business state changes and outgoing events inside the same local database transaction. A worker later publishes outbox events, potentially repeating on lost acks. Consumers use an **inbox/deduplication** table or idempotent constraints to apply side effects only once.

```mermaid
flowchart LR
  CMD["Authenticated command"] --> TX["DB transaction: update state + write outbox"]
  TX --> OUT[("Outbox")]
  OUT --> PUB["Publisher with retry"]
  PUB --> BR["Message broker"]
  BR --> IN["Consumer: inbox/dedup"]
  IN --> ACT["Apply conditional state transition"]
  ACT --> ACK["Ack after commit"]
```

Outbox does not create "exactly once" across brokers and external services. It solves a class of **dual-write problems**, while consumers and external integrations must still be designed for redelivery.

## 9. Authn, Authz, and Trust Boundaries in Failed Calls

Distributed failures can tempt operations teams to add shortcuts "to keep the service running." This is where **fail securely** must be strictly enforced.

### 9.1. Do Not Treat Internal Calls as Automatically Trusted

Service A calling Service B over an internal network still needs workload authentication, permission bounds, and resource checks. If A acts on a user's behalf, B must obtain **actor, delegated permissions, audience, and scope** from a trusted mechanism (e.g., verified token or authoritative authorization decision), not merely a self-asserted `X-User-ID` header.

Common boundaries:

| Boundary | What must be checked |
| --- | --- |
| Client → Gateway | Session/token, rate limit, caller identity; never trust self-asserted `tenant_id` |
| Gateway → Order | Workload identity and protected user context; action-level policy |
| Order → Payment | Permission to call Payment, approved intent ID, amount, and tenant |
| Payment → Provider | Scoped mTLS/credentials, response/callback verification, egress allowlist |
| Broker → Consumer | Publisher/consumer ACLs, message validity, anti-replay, and tenant binding |
| Service → Policy engine | Decision integrity, policy version, expiry, and connection errors |

**Confused deputy** occurs when a broad-privilege service is exploited by a caller to perform actions the caller lacks permission for. For instance, Order Service holds credentials to call Payment for charges across all tenants; if it trusts client-supplied `tenant_id` during a retry, the service unwittingly uses its privileges for an unauthorized actor.

### 9.2. Expired Tokens, Refresh, and Retries

Tokens can expire between attempts. Proper design separates **validity when accepting intent** from **permission to execute each new step**:

- For immediate operations, verify tokens and policies at the side-effect point.
- For valid confirmed background work, store **business intent** and delegated authority under an approved model with expiry, scope, and revocation; never leave raw user access tokens indefinitely in queues.
- When tokens genuinely expire, use proper refresh/re-auth flows. Never skip authentication simply "because it's a retry."
- Revoked sensitive permissions must take effect per policy timing; a slow worker must not execute new changes outside permitted scope.

### 9.3. Policy When Auth/Policy Dependencies Fail

If authentication or authorization services go down:

1. **Never default to allow** permission-gated actions merely because the dependency timed out.
2. Return controlled errors or put requests into a pending state if business rules permit.
3. If the organization approves policy caching, strictly bound permission types, versions, TTLs, eligible subjects, revocation, and cache-expiry behavior; never let caches grant new privileges.
4. For audit-mandatory actions, pre-define policy when audit writes fail; routine operational traces cannot substitute for integrity-critical audits.

**Fail closed on permissions** does not require halting the entire system on one dependency outage. Reading public data or executing already-verified work within approved bounds can continue, without expanding sensitive privileges due to failures.

## 10. Fallbacks, Circuit Breakers, Bulkheads, and Backpressure

Resilience patterns are beneficial when paired with security semantics:

| Mechanism | Protects against | Mistake to avoid |
| --- | --- | --- |
| **Circuit breaker** | Repeatedly calling a failing dependency, exhausting resources | Opening the authz breaker and letting all requests pass through |
| **Bulkhead** | One dependency consuming all threads/connections | Sharing pools between public and sensitive tasks without caps |
| **Rate limit** | Caller abuse, retry storms, quota exhaustion | Limiting only by proxy IP without distinguishing verified caller/tenant |
| **Load shedding** | Overload when resources are scarce | Skipping security checks to boost throughput |
| **Cache fallback** | Temporary loss of non-sensitive data sources | Using expired permissions/prices/decisions for critical actions |
| **Queue + backpressure** | Traffic spikes, jobs unable to run immediately | Unbounded queues holding sensitive data with no TTL or quota |
| **Hedged requests** | Tail latency on reads | Firing parallel state-mutating requests without idempotency |

### 10.1. Fallbacks Must Preserve or Reduce Privileges

Good fallback: product pages serve verified cached public data when Search Service times out, with age limits and notices if needed. Dangerous fallback: when Authorization Service fails, display all reports because "it's only temporary."

With an **open circuit breaker**, the system should return appropriate errors for actions that cannot safely complete, emit metrics, and keep core protections intact. Circuit breakers are not "auth exemption" tools.

### 10.2. Avoiding Damage Amplification

Suppose a request crosses three services, each retrying three times: downstream load can multiply exponentially. Combined with many callers and synchronized reconnects, this easily causes self-inflicted denial of service. Enforce retry budgets, in-flight caps, timeouts, jitter, and load shedding before saturating connection pools.

## 11. Events, Queues, Retries, and Replay in Distributed Systems

Asynchronous calls are also distributed calls, yet responses typically arrive as separate messages/acks. Distinguish:

- **Accepted by broker:** message stored by broker per durability contract; does not mean business action completed.
- **Delivered to consumer:** consumer received message; does not prove commit.
- **Processed and committed:** evidence that final or intermediate business state was persisted.
- **Acknowledged:** broker knows the consumer reported completion, yet acks can drop and cause redelivery.

### 11.1. Consumers Must Resist Redelivery

A safe consumer should:

1. Authenticate message origin, namespace/tenant, and schema.
2. Verify event ID or operation ID within the appropriate scope.
3. Check **state version or expected transition** to prevent old events from overwriting newer state.
4. Use transactions/unique constraints to combine deduplication with side effects in consumer-controlled DBs.
5. Ack per contract only after durable state persistence.
6. Bound retries for transient errors; route poison messages to controlled dead-letter queues with alerts and owners.

For example, `AccountDisabled(version=8)` arrives before `AccountEnabled(version=7)`: the consumer must not process the stale event last and unlock a disabled account. Use optimistic concurrency or apply only higher versions **after verifying transition validity and issuing origin**.

### 11.2. Dead-Letter Queues Are Not Infinite Dumping Grounds

DLQs may contain personal data, accidental tokens, or sensitive commands. Apply ACLs, encryption, retention/TTL, auditing, size quotas, and safe replay procedures. When replaying, check **current permissions, schema version, idempotency, expiration, and resource state**.

Never replay an `"grant admin role"` message from last month while ignoring that permissions were revoked or the requester is no longer eligible.

## 12. Error Classification in APIs so Clients Act Safely

A solid API contract distinguishes **definite failures**, **uncertain states**, and **retryable states** rather than leaving clients guessing from status codes:

| Illustrative code / outcome | Meaning | Client guidance |
| --- | --- | --- |
| `400 invalid_request` | Syntactically or business-invalid | Fix request; do not retry unchanged |
| `401 unauthenticated` | Missing/invalid credentials | Run proper auth flow; never downgrade to anonymous mode |
| `403 forbidden` | Insufficient permissions for resource | Do not retry to bypass permissions; follow access-request process |
| `409 idempotency_conflict` | Key reused for different payload or conflicting state | Keep key/intent, query status, or create new intent per workflow |
| `429 rate_limited` | Exceeded quota | Back off and honor limits; never switch identities to evade |
| `503 dependency_unavailable` | Cannot safely complete right now | Budgeted retry if supported, or query status |
| `202 pending` + `operation_id` | Accepted, no final outcome yet | Poll/subscribe status events with auth and rate limits |

Exact codes depend on backend contracts and semantics; some systems use `409`, `422`, or internal codes for state conflicts. **Crucially, clients must never interpret timeouts/5xx as "definitely unprocessed."**

Never expose stack traces, tokens, SQL queries, internal IP addresses, or other tenants' data in error messages. Instead, provide non-sensitive `operation_id`s and official support channels; status endpoints must verify permissions before returning status.

## 13. Design Example: Charging When Responses Can Drop

The pattern below is **pseudocode illustrating control ordering**, not a specific SDK API. It assumes Payment Service has database transactions, a partner supporting idempotency keys, and a reconciliation mechanism.

```python
def submit_payment(request, verified_principal):
    # 1. Verify identity, tenant scope, permissions, and payment intent.
    intent = load_intent_for_tenant(
        request.intent_id, verified_principal.tenant_id
    )
    authorize(verified_principal, "payment.submit", intent)
    assert_valid_amount_and_recipient(intent)

    # 2. Key bound to tenant, intent, and payload; never treat key as credential.
    key = scoped_key(verified_principal.tenant_id, intent.id)
    payload_hash = canonical_hash(intent.amount, intent.currency, intent.recipient)

    # 3. Local transaction + unique constraint prevent two workers creating two intents.
    operation = reserve_operation_atomically(
        key=key,
        payload_hash=payload_hash,
        initial_state="PENDING",
    )
    if operation.payload_hash != payload_hash:
        return conflict("same_key_different_intent")
    if operation.state == "SUCCEEDED":
        return authorized_view_of_result(operation, verified_principal)
    if operation.state in ("PROCESSING", "UNKNOWN"):
        return accepted(operation.public_reference)

    # 4. One worker with a valid lease/claim calls provider using fixed downstream key.
    if not claim_operation_once(operation.id):
        return accepted(operation.public_reference)

    try:
        result = provider.charge(
            amount=intent.amount,
            currency=intent.currency,
            recipient=intent.recipient,
            idempotency_key=operation.downstream_key,
            timeout=remaining_deadline(),
        )
    except TransportTimeout:
        # Never assume the provider did not charge.
        transition_if_current(operation.id, "PROCESSING", "UNKNOWN")
        enqueue_reconciliation(operation.id)
        return accepted(operation.public_reference)

    # 5. Confirm only from trusted outcomes; transactions verify state.
    if verified_provider_success(result):
        finalize_once(operation.id, "SUCCEEDED", result.provider_reference)
    elif verified_final_failure(result):
        finalize_once(operation.id, "FAILED", result.provider_reference)
    else:
        transition_if_current(operation.id, "PROCESSING", "UNKNOWN")
        enqueue_reconciliation(operation.id)

    return authorized_view_of_operation(operation.id, verified_principal)
```

`reserve_operation_atomically` must enforce uniqueness on key and payload hash **within the transaction**; `claim_operation_once` prevents two workers from racing on the same side effect. If a worker crashes after the provider charges yet before persisting `SUCCEEDED`, reconciliation must query the authoritative source by the **constant downstream key**. If a provider lacks idempotency support, you need a dedicated correlation/lookup contract and risk-mitigation flow; never promise duplicate-charge protection solely via a gateway key.

**Be cautious with `FAILED`:** this should only be concluded from terminal failure evidence at the provider or guaranteed non-execution—never assigned merely on timeout. For privilege-granting operations rather than payments, the same workflow must revalidate actor, scope, and policy before each new side effect.

## 14. Observability to Detect Failure Modes Without Leaking Data

A distributed trace reveals where a request slowed down, how many retries happened, or whether a breaker opened, yet a trace ID proves neither transaction commit nor user authorization.

Useful telemetry fields:

| Attribute | Purpose | Data limits |
| --- | --- | --- |
| Internal `operation_id` | Links processing flows and reconciliation | Opaque; never use as access token |
| `trace_id` and `span_id` | Diagnoses request paths | Never trust client-supplied values for authorization |
| `dependency_name`, `route_template` | Pinpoints failure locations | Never include raw URLs with query secrets |
| `attempt_count`, `retry_reason` | Detects retry storms | Limit cardinality and values |
| `deadline_remaining_ms` | Checks time budgets | Never log user payloads |
| `idempotency_outcome` | Tracks `new`/`reused`/`conflict` | Avoid logging raw keys if sensitive |
| `business_state` | Monitors `PENDING/UNKNOWN/SUCCEEDED` | Only permitted classified states |
| `policy_outcome` | Tracks controlled denies/fallbacks | Never log tokens/PII or overly broad details |

Emit separate metrics for timeouts per dependency, retry attempt distributions, circuit breaker states, queue lag, DLQ sizes, overdue `UNKNOWN` operations, reconciliation success rates, duplicates suppressed, and inter-service auth failures.

### 14.1. Auditing and Tracing Serve Different Goals

**Audits** must prove who/what conditions authorized or affected a resource. **Traces** diagnose latency/call paths; they are typically sampled, short-lived, and droppable when collectors fail. Never rely solely on traces to prove financial status, authorization decisions, or task completion.

When downstream fails, protect exporters, collectors, dashboards, and log secrets per trust boundaries. Never switch to logging full HTTP headers/bodies "for quick debugging," because timeouts frequently happen on requests carrying tokens or PII.

## 15. Fault Injection and Negative Security Tests

The most valuable tests inject failures **at exact moments**, especially after side effects commit yet before the caller receives the result.

| Scenario | Simulation method | PASS evidence |
| --- | --- | --- |
| Response lost after commit | Mock provider persists then drops response | One payment intent yields one charge; state reconciled |
| Two concurrent requests, same key | Parallel calls for same intent | Unique constraint/claim creates only one side effect |
| Same key, different payload | Change amount/recipient on retry | Returns conflict; prior transaction untouched |
| Client switches tenant on retry | Same operation ID from different tenant account | Denied; no status or data leaked from other tenant |
| Token expires between retries | Expire token or revoke rights | Required checks not skipped; no out-of-policy grants |
| Policy service timeout | Sever authz dependency | Sensitive action never auto-allowed |
| 5xx after state write | Service commits then fails serialization/response | Side effect not re-applied |
| Message redelivery | Drop ack after consumer commits | Dedup works; state not duplicated |
| Out-of-order events | Deliver version 8 before version 7 | State does not regress or reopen permissions |
| Queue backlog / retry storm | Ramp load when downstream slows | Backpressure, budgets, breakers keep latency/CPU bounded |
| Duplicate callback | Provider sends authenticated callback twice | Signature/identity checked; finalized once |
| Spoofed callback | External caller posts status `"SUCCEEDED"` | Rejected; no false success recorded |
| Collector outage | Block telemetry exporter | Authz and business invariants hold; metrics reflect gap |
| Rollback during `UNKNOWN` | Roll back service version with pending transactions | Reconciliation continues; idempotency keys intact |

Tests should run in isolated environments using synthetic data and mock/sandbox providers—never triggering real transactions. Inspect **responses, database state, events, caches, audits, and downstream side effects**. A test asserting only HTTP 503 misses "charged money yet returned an error."

### 15.1. Property Tests for Invariants

Instead of testing a single sequence, generate many combinations:

- 0–N retries, timeouts at any hop, callbacks arriving before or after responses.
- Worker crashes before commit, after commit, before ack, or during reconciliation.
- Requests from two tenants using identical idempotency keys.
- Orderings of `PROCESSING/UNKNOWN/SUCCEEDED` and arbitrary event replays.

For every sequence, check properties: **no double payment per intent**, **no cross-tenant reads**, **no denied permission turning into allowed**, **no success reported without evidence**, and **no loss of reconciliation capability for uncertain transactions**.

## 16. Case Study: Is "Just Retry on Payment Timeout" Safe?

**Context:** A ticketing app calls `POST /payments` after user confirmation with a 1-second timeout. The backend currently retries immediately up to three times, generating a new `payment_reference` each attempt. After the final failure, it marks the order `PAYMENT_FAILED` and releases the tickets. Payment Service may still be processing an earlier request. When the user tries buying again, the system can charge multiple times for a ticket already released.

**Architecture questions:**

1. What does the caller know for sure on timeout? Why is `PAYMENT_FAILED` a dangerous conclusion?
2. How must correlation keys and retry logic be fixed?
3. Which service must guard side-effect uniqueness? Why isn't checking at the Gateway enough?
4. If the user cancels the order while payment is `UNKNOWN`, how should it be handled?
5. If Authorization Service disconnects during a retry, should the operation proceed because the first call passed auth?
6. What evidence must be gathered to prove the fix is safe?

**Reference analysis:**

1. Timeout only proves **the caller did not receive a result in time**; payment may not have started, may be running, or may have committed. Status must be `UNKNOWN`/`PENDING_RECONCILIATION` unless terminal failure evidence exists.
2. Create a **stable payment intent** bound to amount, currency, recipient, and tenant. Retry only when the provider supports proper semantics using the **same downstream idempotency key**; cap attempts and reconcile when uncertain.
3. Payment Service (writing the transaction) needs unique constraints/state transitions and dedup; the provider should also support keys where possible. Gateway does not control alternate call paths, other workers, or callbacks.
4. Record cancellation as a separate intent; if payment succeeded, handle via controlled cancel/refund; if uncertain, keep pending and reconcile. Never release inventory or confirm refunds as if the transaction atomically rolled back.
5. Do not skip permission checks by default. If a validly authorized business intent exists to continue asynchronously, that mechanism must be pre-designed and bounded; new actions or expanded rights still require appropriate checks.
6. Fault-injection post-commit/pre-response, concurrent duplicates, same-key-different-payload, spoofed callbacks, authz timeouts, event replays, rollbacks, and verifying the ledger holds exactly one charge per intent.

**Takeaway:** retries are a tool for availability, whereas **idempotency, execution-point authorization, and reconciliation** keep retries from turning into security or financial incidents.

## 17. Pre-Deployment Design Review Checklist

When reviewing a distributed call, require the implementation team to answer:

1. **What are the side effects?** Is the call read-only, or does it write data, charge money, grant permissions, send emails, or export data? Can it be fully compensated?
2. **What are the failure semantics?** How does the caller distinguish definite failure, uncertain outcome, accepted work, and verified completion?
3. **Where are the trust boundaries?** At which hops are identity, tenant, permissions, credentials, and data classification re-verified?
4. **Are timeouts and deadlines bounded?** Are end-to-end budgets propagated, with cancellation and plans for unhalted side effects?
5. **Are retries safe?** Which errors are retried, are there jitter/budgets, layer amplification checks, and intent preservation?
6. **Where is idempotency enforced?** Are keys scoped by tenant/operation/payload, backed by unique constraints, tested for concurrent duplicates, and given proper TTLs?
7. **How are partial failures modeled?** Are there state machines, Sagas/compensation, outbox/inbox, and reconciliation for `UNKNOWN` states?
8. **Do fallbacks preserve security invariants?** When authz/KMS/policy or providers disconnect, do services properly deny sensitive features without opening permissions?
9. **Are queues/replays controlled?** Do consumers have dedup, version checks, DLQ ACLs/retention, and replay revalidation?
10. **Is there observability and auditing?** Are pending states, lost responses, retries, breakers, duplicates, and policy denials measurable without leaking tokens/PII?
11. **Was fault injection run at the right points?** Specifically post-commit pre-response, post-process pre-ack, spoofed callbacks, expired tokens, and mixed versions.
12. **Who owns stuck states?** Who resolves overdue reconciliations, when do escalations trigger, how are final states confirmed, and how are users transparently informed?

A strong review produces **hop and trust-boundary diagrams**, invariant lists, error and state-transition tables, retry/idempotency contracts, fallback policies, incident plans, and test evidence on live call paths.

## 18. Core Takeaways

**Failure modes in distributed calls** go beyond connection drops. They encompass post-timeout uncertainty, partially executed side effects, duplicate/out-of-order messages, stale data and permission decisions, and cascading outages when multiple services retry simultaneously.

Combining secure design principles:

- **Least privilege:** every caller, worker, and dependency holds only necessary permissions; retries never escalate rights.
- **Secure defaults:** missing authorization outcomes or proofs never become success; treat uncertain states explicitly.
- **Defense in depth:** Gateway, domain services, databases, brokers, and providers jointly uphold invariants within their scope.
- **Attack surface reduction:** bound timeouts, retries, concurrency, queues, logs, credentials, callbacks, and external sources.
- **Fail securely:** when policy engines, networks, or downstreams fail, preserve identity, data, and business state integrity, providing controlled reconciliation and recovery paths.

When designing a distributed call, always ask: **"If the side effect already happened yet the response was lost, what prevents duplication, privilege bypass, and misreported state?"** Answering that with verifiable controls and real tests is the foundation of secure distributed composition.

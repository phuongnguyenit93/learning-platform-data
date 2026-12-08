# Integration Error Handling in DSLs

## Learning Objectives

After this lesson, learners can:

- Explain why errors commonly arise at boundaries between applications and external systems.
- Classify integration errors by origin, recoverability, and business impact.
- Design a unified error model shared across adapters, connectors, and workflows.
- Distinguish connection errors, timeouts, protocol errors, authentication errors, data errors, and business errors.
- Choose retry policies aligned with idempotency, backoff, jitter, and deadlines.
- Apply circuit breakers, bulkheads, rate limiting, and backpressure to protect systems.
- Handle partial failures, uncertain outcomes, and distributed operations via compensation or Sagas.
- Map external system errors into domain errors understandable and handleable within a DSL.
- Design logs, metrics, distributed traces, and audits for incident investigation.
- Test resilience using fault injection, simulated timeouts, and realistic failure scenarios.

## 1. What Are Integration Errors?

An integration error occurs when an application communicates with another component and the exchange or processing does not proceed as expected. The external component may be a REST API, SOAP service, message broker, database, payment system, identity service, storage platform, or another internal application.

For example, an order-processing workflow may call three systems:

1. An inventory service to reserve items.
2. A payment gateway to authorize the transaction.
3. A shipping service to create a delivery request.

A call may fail due to network disconnection, service overload, expired credentials, incompatible payloads, or business-rule rejection. These errors differ in root cause and handling.

In an application integration DSL, error handling must be modeled as part of the execution flow. Designers must specify which errors can be retried, which branch to alternative paths, when to fall back, when to halt the workflow, and when compensating actions are needed.

Illustrative syntax example:

~~~text
integration "reserve_inventory" {
    call inventory.reserve(order.items)

    timeout = 5 seconds

    retry {
        maxAttempts = 3
        on = [TIMEOUT, TEMPORARY_UNAVAILABLE]
        backoff = exponential
    }

    onError {
        PERMANENT_FAILURE -> route "manual_review"
        otherwise -> failWorkflow
    }
}
~~~

Actual syntax varies by DSL, but the contract must clearly express errors, policies, and post-error behavior.

## 2. Why Are Integration Boundaries Error-Prone?

Internal calls and cross-application calls have different characteristics. Calling an external system means the application lacks complete control over that system's state, speed, availability, and versions.

Common causes:

- **Network failure:** lost connectivity, DNS errors, TLS handshake failures, or connection resets.
- **Timeout:** the external system responds more slowly than the allowed wait duration.
- **Service unavailable:** the service is under maintenance, overloaded, or restarting.
- **Rate limit:** the client sends too many requests within a time window.
- **Authentication failure:** expired tokens, invalid signatures, or revoked credentials.
- **Authorization failure:** valid identity lacking permission for the operation.
- **Protocol error:** request or response violates the protocol or media type.
- **Schema mismatch:** renamed fields, wrong types, missing data, or incompatible contract versions.
- **Business rejection:** the system receives the request but rejects it per business rules.
- **Data conflict:** resource changed, version mismatch, or duplicate key.
- **Partial failure:** part of an operation succeeded while another part failed.
- **Unknown outcome:** the client cannot tell whether the server executed the operation because the response was lost.

### 2.1. External Systems Can Succeed Even When Clients See Errors

Suppose a client sends a payment creation request. The payment gateway processes it successfully, but the connection drops before the response returns. The client gets a timeout and cannot tell whether the transaction was created.

If the client sends a new request without an idempotency key, the customer could be charged twice.

This is why a timeout does not equal a failed operation. Systems must distinguish:
- Definitely never sent the request.
- Sent, but received no response.
- Received a success response.
- Received an explicit error response.
- Cannot determine outcome and requires reconciliation.

### 2.2. Failure Is Normal in Distributed Systems

You cannot assume networks are always stable, services are always available, or two systems update simultaneously. A solid integration framework plans for failures and defines behavior when they occur.

### 2.3. Errors Must Be Classified Before Handling

Never retry every error. Retrying authentication failures rarely helps; retrying non-idempotent writes can create duplicate records; ignoring business errors can corrupt decisions.

## 3. Classifying Integration Errors

Clear classification enables selecting the right policies and helps operators diagnose root causes.

### 3.1. Transient Errors

Errors that may resolve after waiting:
- Connection resets.
- Temporary DNS failures.
- Brief service unavailability.
- Time-bounded rate limits.
- Certain database deadlock errors.
- Timeouts from traffic spikes.

Can be retried if the operation is safe and deadline remains.

### 3.2. Permanent or Non-Retryable Errors

Errors that generally will not resolve with the exact same request:
- Missing required fields.
- Malformed data formats.
- Nonexistent resources.
- Unsupported operations.
- Business rule rejections.
- Revoked credentials.
- Unauthorized callers.

Inputs, configuration, or permissions must be fixed before trying again.

### 3.3. Infrastructure Errors

Errors involving networks, DNS, TLS, connection pools, brokers, databases, or runtime resources. Some infrastructure errors are transient; others stem from persistent misconfigurations.

### 3.4. Protocol Errors

Examples:
- HTTP status outside the contract.
- Response with wrong `Content-Type`.
- Unparseable JSON.
- SOAP Faults.
- Invalid message envelopes.
- Missing required headers.

Adapters must translate protocol errors into the unified error model.

### 3.5. Authentication and Authorization Errors

401 typically indicates missing or invalid credentials. 403 indicates an authenticated identity lacking permissions. Other protocols use different codes, yet semantics must be preserved during mapping.

### 3.6. Data and Schema Errors

An external system may return wrong types, missing fields, new enum values, or badly formatted timestamps. This may indicate contract errors, bad source data, or version changes.

### 3.7. Business Errors

Examples:
- Insufficient balance.
- Out of stock.
- Order already in a terminal state.
- Ineligible customer.
- Transaction exceeds limit.

Business errors should normally not be retried automatically unless state or inputs change.

### 3.8. Partial Failures

A batch may succeed on 8 out of 10 items. A parallel workflow may have two branches succeed and one fail. Never collapse these into a single failure that discards completed work.

## 4. Unified Error Model

Each connector may receive errors in its own format. An integration layer should normalize them into a common model so workflows do not depend on vendor-specific details.

Illustrative error type:

~~~text
IntegrationError {
    code: ErrorCode
    category: ErrorCategory
    message: String
    operation: String
    system: String
    retryable: Boolean
    retryAfter: Duration?
    correlationId: String?
    externalRequestId: String?
    occurredAt: Instant
    details: Map<String, Value>
    cause: Error?
}
~~~

### 4.1. Error Codes

Error codes are stable identifiers for program branching. Never branch on free-form message strings, as messages can change across locales or versions.

Examples:
- `INTEGRATION_TIMEOUT`.
- `CONNECTION_UNAVAILABLE`.
- `AUTHENTICATION_FAILED`.
- `RATE_LIMITED`.
- `INVALID_RESPONSE`.
- `SCHEMA_MISMATCH`.
- `RESOURCE_CONFLICT`.
- `BUSINESS_REJECTED`.
- `UNKNOWN_OUTCOME`.

### 4.2. Categories

Categories group errors with similar handling behavior:
- `TRANSIENT`.
- `PERMANENT`.
- `AUTHENTICATION`.
- `AUTHORIZATION`.
- `VALIDATION`.
- `BUSINESS`.
- `PROTOCOL`.
- `CAPACITY`.
- `UNKNOWN`.

An error code belongs to a category. Categories support general policies, while codes support specific handling.

### 4.3. Retryable

The `retryable` flag is a hint from the adapter or connector. Workflows still must evaluate idempotency, deadlines, and retry budgets before retrying.

Never interpret `retryable = true` as a mandatory instruction to retry. It only signals that the failure may be temporary.

### 4.4. Retry-After

Some services return a wait duration before retrying. Adapters should preserve this as a normalized duration or instant. Retry policies can combine `Retry-After` with local backoff.

### 4.5. Cause Chains

Cause chains preserve underlying errors for investigation, such as `IntegrationTimeout` caused by `SocketTimeout` caused by `ConnectionReset`. Limit chain depth and scrub sensitive data from messages.

### 4.6. User-Facing vs. Operational Messages

Never use the exact same internal error string for both API responses and logs. User messages should be clear without exposing infrastructure details. Technical logs can retain sanitized codes, services, operations, and root causes.

## 5. Adapter Layer and Error Boundaries

Adapters translate between the internal model and external system protocols.

~~~text
Workflow DSL
     |
     v
Integration Contract
     |
     v
Connector / Adapter
     |
     v
Protocol Client
     |
     v
External System
~~~

### 5.1. What Is the Adapter Responsible For?

Adapters typically:
- Serialize requests per external contract.
- Send requests via HTTP, message brokers, or other protocols.
- Authenticate and attach metadata.
- Parse responses.
- Check statuses and schemas.
- Convert external errors into `IntegrationError`.
- Preserve correlation IDs and external request IDs.
- Enforce transport-level timeouts where appropriate.

### 5.2. Keep Workflows Independent of Vendor-Specific Errors

If every workflow checks vendor-specific error codes directly, integration logic scatters and connectors become hard to replace.

Adapters should map vendor errors to stable internal codes. Vendor details can remain inside sanitized `cause` or `details`.

### 5.3. Anti-Corruption Layer

An anti-corruption layer prevents external data models and errors from distorting internal domain models. It translates terminology, statuses, data types, and semantics between systems.

For instance, a provider returns `PAYMENT_DECLINED`, while the internal domain model uses `PaymentRejected` with standardized reason codes.

### 5.4. Explicit Contracts

Integration contracts must define operations, request schemas, response schemas, error schemas, default timeouts, authentication, retry semantics, and versions. Adapters should not guess behavior when contracts omit details.

## 6. Mapping Protocol Errors to Domain Errors

External systems may use HTTP, SOAP, gRPC, or message brokers. Each protocol represents errors differently.

### 6.1. HTTP

HTTP status codes are important signals, yet insufficient to capture full semantics alone.

Examples:
- 400 may indicate a bad request.
- 401 is authentication.
- 403 is authorization.
- 404 is not found.
- 409 is conflict.
- 429 is rate limiting.
- 500 or 503 may indicate temporary or unknown server errors.
- 504 may indicate gateway timeout.

Adapters must also inspect the error body and provider contract to classify accurately.

### 6.2. SOAP Faults

SOAP can return Fault codes, reasons, and details. Adapters should parse these fields, map Fault codes to error categories, and retain correlation or provider request IDs if present.

### 6.3. gRPC

gRPC defines status codes such as `UNAVAILABLE`, `DEADLINE_EXCEEDED`, `INVALID_ARGUMENT`, `PERMISSION_DENIED`, and `NOT_FOUND`. Never map all non-`OK` statuses to a single generic error.

### 6.4. Message Brokers

Brokers may report:
- Publish failures.
- Negative acknowledgements.
- Consumer timeouts.
- Expired message locks.
- Poison messages.
- Dead-letter routing failures.

Publish errors differ from consumer message-processing errors. Keep clear which stage failed.

### 6.5. Databases

Database errors can include constraint violations, deadlocks, serialization failures, connection drops, or query timeouts. Some allow retrying transactions; others require fixing data or queries.

### 6.6. Illustrative Mapping Table

| External error | Internal error | Typical handling to consider |
|---|---|---|
| HTTP 429 | RATE_LIMITED | Wait per Retry-After |
| HTTP 503 | TEMPORARY_UNAVAILABLE | Bounded retry |
| HTTP 401 | AUTHENTICATION_FAILED | Refresh credentials if permitted |
| HTTP 403 | AUTHORIZATION_FAILED | Halt and report permission error |
| HTTP 409 | RESOURCE_CONFLICT | Reload or resolve conflict |
| gRPC DEADLINE_EXCEEDED | INTEGRATION_TIMEOUT | Check for unknown outcome |
| gRPC INVALID_ARGUMENT | INVALID_REQUEST | Fix payload |
| DB deadlock | TRANSIENT_DATABASE_CONFLICT | Safely retry transaction |
| Invalid JSON | INVALID_RESPONSE | Report contract error, do not retry blindly |

This table is only a starting rule. Final semantics must follow each operation's contract.

## 7. Timeouts and Deadlines

Timeouts cap how long an operation may wait. Without timeouts, a workflow can hang indefinitely when an external system stops responding.

### 7.1. Connect Timeout

Caps the time allowed to establish a connection. Separate from waiting for a response after connecting.

### 7.2. Read Timeout

Caps the time waiting for response data or between data packets, depending on the client library.

### 7.3. Total Request Timeout

Caps overall operation time across required steps per client semantics. This is usually the critical bound for workflows.

### 7.4. Deadline Propagation

If a workflow has a 30-second deadline and spent 12 seconds on earlier steps, the next operation only has roughly 18 seconds left. Propagating remaining deadlines down to connectors and sub-services prevents continuing work after results are no longer useful.

~~~text
workflow "submit_order" {
    deadline = 30 seconds

    call inventory.reserve(order)
        timeout = remainingDeadline()

    call payment.authorize(order)
        timeout = remainingDeadline()
}
~~~

### 7.5. Nested Timeouts

Timeouts across clients, gateways, services, and workflows must align cleanly. If a gateway times out after 10 seconds while a client waits 60 seconds, the client waits for a response that will never arrive from the gateway.

### 7.6. Timeout Does Not Prove Server Inaction

If a request reached the server, the server may continue processing after the client times out. For operations with side effects, use idempotency keys or status queries to resolve uncertain outcomes.

### 7.7. Choosing Timeouts

Timeouts should reflect real latency, SLAs, workflow deadlines, and target system capacity. Overly short timeouts cause false errors; overly long timeouts tie up resources and slow recovery.

## 8. Controlled Retries

Retries re-send an operation after an error considered recoverable.

~~~text
retry {
    maxAttempts = 4
    initialDelay = 200 milliseconds
    backoff = exponential
    maxDelay = 5 seconds
    retryOn = [TIMEOUT, TEMPORARY_UNAVAILABLE, RATE_LIMITED]
}
~~~

### 8.1. Retry Only Appropriate Errors

Candidates to retry:
- Connection resets.
- Temporary unavailability.
- Certain timeouts.
- Rate limits after waiting.
- Certain transient conflicts resolvable by retrying transactions.

Avoid blindly retrying:
- Invalid inputs.
- Revoked authentication.
- Authorization denials.
- Business rejections.
- Schema mismatches.
- Unsupported operations.

### 8.2. Exponential Backoff

Wait times grow with attempt count:

\[
delay_n = \min(maxDelay,\ initialDelay \times 2^{n-1})
\]

Example with `initialDelay` = 200 ms:
- Retry 1: 200 ms.
- Retry 2: 400 ms.
- Retry 3: 800 ms.
- Retry 4: 1.6 seconds.

Cap `maxDelay` so wait times do not grow unboundedly.

### 8.3. Jitter

If many clients retry on identical schedules, they can trigger synchronized load spikes. Jitter adds randomness to delays to spread requests out.

One form of full jitter:

\[
delay = random(0,\ cappedExponentialDelay)
\]

### 8.4. Retry-After

If the server sends `Retry-After`, clients should honor it within their deadline and policy limits. Never retry sooner just because local backoff is shorter.

### 8.5. Max Attempts

Clarify whether `maxAttempts` includes the initial call or only retry attempts. For example, `maxAttempts = 3` commonly means up to three total calls, though the DSL must document it explicitly.

### 8.6. Retry Budgets

Retry budgets cap total retries within a period or as a ratio of requests. When a service is overloaded, retry budgets prevent amplifying load.

### 8.7. Retries Must Respect Deadlines

Never start a retry if remaining time is insufficient to execute the operation and return a useful result.

### 8.8. Avoid Retrying at Multiple Layers

If client, gateway, adapter, and service all retry three times, one request can trigger a massive multiplication of calls. Designate a single layer primarily responsible for retries or budget retries globally.

## 9. Idempotency and Uncertain Outcomes

Idempotency is critical when retrying operations with side effects.

### 9.1. Idempotent Operations

An idempotent operation can be repeated while leaving final state identical to running it once, per defined semantics.

GET is typically idempotent. PUT can be idempotent when setting a resource to a fixed representation. POST creating a payment is typically not idempotent without explicit support.

### 9.2. Idempotency Keys

Clients send a unique key per logical operation:

~~~http
POST /payments
Idempotency-Key: payment-order-2048
Content-Type: application/json

{
  "orderId": "ORD-2048",
  "amount": "550000.00",
  "currency": "VND"
}
~~~

The server stores results by key. On receiving a repeated request with the same key and identical content, the server can return the previous result.

### 9.3. Key and Payload Mismatches

If the same key arrives with a different payload, the server should return a conflict or error. Never silently treat it as the same operation.

### 9.4. Deduplication Windows

Servers must define how long keys and results are retained. Once a key expires, an older request might be treated as new. Clients must understand this window.

### 9.5. Unknown Outcomes

If a client times out after sending a request:
1. Retry using the same idempotency key if the contract supports it.
2. Or query operation status using an external reference.
3. Only initiate a new operation once confirmed the previous one did not succeed or was safely resolved.

### 9.6. Exactly-Once

In distributed systems, never broadly promise exactly-once execution. In practice, at-least-once delivery is combined with idempotent processing, deduplication, and transaction boundaries to achieve a single business effect within a defined scope.

## 10. Circuit Breakers

Circuit breakers prevent applications from continuously calling a consistently failing service.

### 10.1. Three States

- **CLOSED:** requests pass through; failures are counted.
- **OPEN:** requests are blocked immediately or fail fast.
- **HALF_OPEN:** lets a limited number of test requests through to check whether the service has recovered.

State flow:

~~~text
CLOSED
  | failure threshold reached
  v
OPEN
  | reset timeout elapsed
  v
HALF_OPEN
  | probe succeeds
  +-----------------> CLOSED
  |
  | probe fails
  v
OPEN
~~~

### 10.2. Trip Thresholds

A circuit can open when error rates cross a threshold in a time window, consecutive errors exceed a limit, or latency spikes excessively. Exclude errors that do not reflect service health, such as client validation errors.

### 10.3. Reset Timeout

After a cooldown period, the circuit transitions to `HALF_OPEN` to test the service. If probes succeed, it closes; if they fail, it opens again.

### 10.4. Fallbacks When Open

Workflows can use cached data if fresh enough, return a pending status, route to manual processing, switch to a backup provider, or fail fast with a temporary error.

Fallbacks must fit business needs. Never serve stale data for operations requiring absolute accuracy.

### 10.5. Circuit Breakers Do Not Replace Timeouts

Individual requests can still hang without timeouts. Circuit breakers usually rely on timeouts to detect failures and metrics to assess health.

### 10.6. Per-Dependency Circuit Breakers

Use separate breakers per service, operation, or endpoint. Too broad a breaker blocks healthy operations; too granular creates excessive state and operational complexity.

## 11. Bulkheads and Concurrency Limits

Bulkheads isolate resources so failures in one dependency cannot bring down the entire application.

### 11.1. Separate Connection Pools

Payment and reporting services can use separate connection pools. When reporting slows down, it cannot exhaust payment connections.

### 11.2. Separate Worker Pools

Integrations with distinct latency profiles can use separate worker pools or separate quotas.

### 11.3. Limiting In-Flight Requests

~~~text
integration "payment" {
    maxConcurrent = 20
    queueLimit = 100
}
~~~

When limits are reached, new requests can wait, fail fast, or enter a durable queue per policy.

### 11.4. Queue Limits

Unbounded queues allow memory to grow without limit and force requests to wait past deadlines. Queue limits let systems reject early when capacity is exhausted.

### 11.5. Bulkheads and Fairness

Per-tenant or per-workflow quotas prevent a single customer from consuming an entire dependency's capacity.

## 12. Rate Limiting and Backpressure

Rate limiting caps request rates. Backpressure throttles producer speed to match consumer processing capacity.

### 12.1. Rate Limits

A provider may allow 100 requests per minute. Exceeding the limit may return 429 or a custom error code.

### 12.2. Token Bucket

Token buckets allow bursts up to bucket capacity while maintaining an average rate. Each request consumes a token; tokens refill over time.

### 12.3. Leaky Bucket

Leaky buckets process requests at a steady rate, smoothing bursts. Suits systems requiring uniform load.

### 12.4. Backpressure

If consumers fall behind, producers should slow down or pause generating new work. For streams or message queues, backpressure prevents unbounded buffer growth.

### 12.5. Coordinating with Retries

Retries increase request volume. Rate limiting and retry policies must be designed together. If a provider returns 429, immediate retries worsen the overload.

## 13. Fallbacks and Degraded Mode

A fallback is an alternative behavior when the primary dependency is unavailable.

Examples:
- Reading from cache when the catalog service briefly fails.
- Using a default shipping method when the rate calculator stops responding.
- Enqueueing requests for later processing.
- Routing decisions to manual review.
- Returning partial results while flagging missing data.

### 13.1. Business-Defined Fallbacks

Falling back to a shipping fee of 0 can cause financial loss. Falling back to an estimated fee may be acceptable if the response explicitly marks it as a provisional quote.

### 13.2. Cache Fallbacks

Define TTL, maximum acceptable staleness, cache miss behavior, stale-data flags, and whether cached data may ever inform write operations.

### 13.3. Degraded Mode

An application can continue serving certain features while a dependency fails. The DSL should clearly express which features degrade and which must halt.

### 13.4. Never Mask Errors

When a fallback activates, logs and responses should record the degraded status. Otherwise, operators may believe the system is healthy while serving stale or incomplete data.

## 14. Partial Failures and Batch Integration

An integration operation may involve multiple items. Not all items necessarily succeed or fail together.

Example batch request:

~~~json
{
  "items": [
    {"id": "A-1", "quantity": 2},
    {"id": "A-2", "quantity": 5},
    {"id": "A-3", "quantity": 1}
  ]
}
~~~

Partial response:

~~~json
{
  "results": [
    {"id": "A-1", "status": "SUCCEEDED"},
    {"id": "A-2", "status": "FAILED", "code": "OUT_OF_STOCK"},
    {"id": "A-3", "status": "SUCCEEDED"}
  ],
  "summary": {
    "succeeded": 2,
    "failed": 1
  }
}
~~~

### 14.1. Atomic Batches

Atomic batches guarantee all items succeed or none commit. This works only if the target system supports an appropriate transaction mechanism.

### 14.2. Non-Atomic Batches

Non-atomic batches permit per-item outcomes. Clients must inspect individual results and retry only failed items.

### 14.3. Do Not Blindly Retry Entire Batches

If two items succeeded and one failed, resending the whole batch can duplicate side effects. Use item IDs, per-item idempotency keys, or status-lookup endpoints.

### 14.4. Partial Results in Workflows

Workflows can persist successful results, send failed items to a retry queue, and continue once conditions are met. Define clear policies for items that never succeed.

## 15. Distributed Transactions and Failures

A single database transaction typically cannot span independent systems. When integrating multiple services, define consistency models and recovery paths.

### 15.1. Local Transactions

An adapter can use a transaction in one database to update internal state and write an outbox event together.

### 15.2. Distributed Transactions

Some systems support distributed transactions or two-phase commit. This preserves atomicity at the cost of coupling, latency, and universal participant support.

### 15.3. Sagas

Sagas divide processes into local transactions. Each step can define compensation to run when a later step fails.

For example:
1. Reserve stock.
2. Authorize payment.
3. Create shipment.
4. Commit order.

If shipment creation fails, the workflow can void payment and release inventory per policy.

### 15.4. Compensation Is Not Perfect Rollback

An email already sent cannot be unsent. Captured funds may require a refund rather than deleting a transaction. Compensation is a new business action and can itself fail.

### 15.5. Compensation Order

Compensations can run in reverse commit order or along a dependency graph. Never assume all compensations can safely run in parallel.

### 15.6. Manual Recovery

If compensation fails, persist an intervention-required state and provide audited operational controls. Never mark a Saga successful simply because a compensation request was sent.

## 16. Outbox, Inbox, and Message Delivery

Message brokers may deliver messages multiple times, or consumers may crash mid-processing.

### 16.1. Transactional Outbox

The application writes business state and events in the same database transaction. A separate publisher reads the outbox and sends events to the broker.

This avoids situations where the database commits but the event never publishes due to a mid-flight crash.

### 16.2. Inbox and Deduplication

Consumers persist processed message IDs. When receiving duplicates, consumers can skip processing or return prior results per semantics.

### 16.3. Acknowledgements

Acknowledge messages only after processing and committing per policy. Acking too early risks losing messages; acking too late causes redeliveries.

### 16.4. Poison Messages

Messages that always fail can retry endlessly. After a threshold, move them to a dead-letter queue along with error metadata for investigation and replay after mapping fixes.

### 16.5. Ordering

If events must be processed in order, use partition keys or sequence numbers. Retries and redeliveries can alter order without safeguards.

## 17. Mapping Errors to DSL Flows

DSLs should allow branching by error code, category, or retryable status.

~~~text
integration "get_customer" {
    call customerApi.get(customerId)
    timeout = 3 seconds

    onError {
        INTEGRATION_TIMEOUT -> retryOrRoute("customer_lookup_retry")

        AUTHENTICATION_FAILED -> refreshToken then retryOnce

        RESOURCE_NOT_FOUND -> return NotFound

        RATE_LIMITED -> wait retryAfter then retry

        otherwise -> fail with IntegrationFailure
    }
}
~~~

### 17.1. Match by Error Code

Match against stable, explicit codes. Never match against message text, as messages can change.

### 17.2. Match by Category

Categories help apply uniform policies across connectors, such as routing all `TRANSIENT` errors through a default retry policy.

### 17.3. Handler Precedence

If handlers can match both a category and a specific code, the DSL must define precedence. Typically specific handlers run before general handlers.

### 17.4. Catch and Rethrow

Handlers can resolve, transform, or rethrow errors. Preserve cause chains so original causes are not lost.

### 17.5. Error Scope

Errors can be handled per operation, integration block, workflow step, entire workflow, or global runtime policy. Local policies should override general ones under clear rules.

### 17.6. Error Handlers Must Not Suppress Unintended Errors

An `otherwise` handler may log and fall back, yet turning every error into a fake success makes data bugs invisible. Distinguish recovered errors from suppressed errors.

## 18. DSL Example for Retries and Circuit Breakers

An integration block can declare multiple policies:

~~~text
integration "shipping_quote" {
    connector = ShippingProvider

    request {
        orderId = order.id
        destination = order.shippingAddress
    }

    timeout {
        connect = 1 second
        total = 4 seconds
    }

    retry {
        maxAttempts = 3
        retryOn = [
            CONNECTION_UNAVAILABLE,
            INTEGRATION_TIMEOUT,
            TEMPORARY_UNAVAILABLE
        ]
        backoff = exponential
        initialDelay = 200 milliseconds
        maxDelay = 2 seconds
        jitter = full
    }

    circuitBreaker {
        failureRateThreshold = 50 percent
        minimumCalls = 20
        window = 30 seconds
        openDuration = 10 seconds
        halfOpenPermits = 2
    }

    onError {
        RATE_LIMITED -> wait retryAfter then retry
        BUSINESS_REJECTED -> route "manual_shipping_review"
        otherwise -> useCachedQuote(maxAge = 10 minutes)
    }
}
~~~

### 18.1. Policy Coordination

Timeouts bound the wait per attempt. Retries decide whether to try again. Circuit breakers decide whether requests are allowed through to a failing dependency. Fallbacks decide alternative behavior when primary results are unavailable.

### 18.2. Avoid Retrying When Circuit Is Open

If the circuit is `OPEN`, requests typically fail fast. Do not keep retrying inside the same operation while the breaker blocks the dependency.

### 18.3. Fallbacks Must Record Status

When using cache, results should include metadata like `source = CACHE` and `stale = true` so the workflow knows the data did not come directly from the provider.

## 19. Authentication Refresh and Credential Errors

Credentials can expire or be revoked while workflows run.

### 19.1. Token Refresh

If an access token expires and a valid refresh token exists, the connector can refresh and retry once. Prevent multiple workers from refreshing the same credential concurrently and overwriting newer tokens.

### 19.2. Do Not Retry Infinitely

If the refresh token is revoked, retrying achieves nothing. The workflow must halt, request reconfiguration, or route to an appropriate resolution flow.

### 19.3. Secret Rotation

When secrets rotate, connectors should support versions or key references. Logs must never print raw secrets.

### 19.4. Permission Changes

A token may be valid while permissions have changed. This is an authorization error; report missing permissions rather than retrying.

## 20. Schema Mismatches and Data Errors

Integration contracts can drift from actual responses.

Suppose the DSL expects:

~~~text
type PaymentResponse {
    paymentId: String required
    status: PaymentStatus required
    amount: Decimal required
}
~~~

Yet the provider returns:

~~~json
{
  "id": 9001,
  "state": "AUTHORIZED",
  "amount": "550000"
}
~~~

Adapter mapping may be needed:
- `id` to `paymentId`.
- `state` to `status`.
- `amount` string to `Decimal`.

### 20.1. Missing Required Fields

If `paymentId` is missing, the adapter must not invent an empty ID and continue as success. Report `INVALID_RESPONSE` or `SCHEMA_MISMATCH`.

### 20.2. Unknown Enums

Providers may add new statuses. Decide whether to:
- Accept unknown enums as `UNKNOWN`.
- Preserve the raw value for later handling.
- Reject the response if the status affects safety-critical decisions.

### 20.3. Type Coercion

Converting numeric strings to numbers can be valid if the contract allows it. Never coerce silently when data is ambiguous or loses precision.

### 20.4. Version Compatibility

Adapters can support multiple provider versions via separate mappings. Never let provider changes leak into internal domain models.

### 20.5. Quarantining Bad Data

Unparseable messages or records can be routed to quarantine or dead-letter storage for investigation and replay after mapping fixes.

## 21. Security and Error Information

Integration errors can contain sensitive data such as internal URLs, request bodies, access tokens, or customer information.

### 21.1. Never Log Secrets

Never log:
- Authorization headers.
- Passwords.
- API keys.
- Refresh tokens.
- Private keys.
- Session cookies.

For investigations, log credential identifiers or versions instead of secrets.

### 21.2. Redaction

Redaction removes or masks sensitive fields before logging or returning errors.

Example:

~~~json
{
  "customerId": "CUS-1042",
  "cardNumber": "************4242",
  "token": "[REDACTED]"
}
~~~

### 21.3. Public Error Responses

APIs should return stable error codes, safe messages, correlation IDs, and appropriate action guidance. Never return stack traces, internal hostnames, or queries containing secrets.

### 21.4. Tenant Isolation

Prevent one tenant's error details from appearing in responses or logs accessible to another tenant.

### 21.5. Replays and Sensitive Data

When storing requests for retry or replay, encrypt them, bound retention, and enforce access controls. Payloads may contain personal data or payment details.

## 22. Observability: Logs, Metrics, and Traces

When a workflow fails on an external system, you must be able to answer which operation failed, which request was involved, and how far business state progressed.

### 22.1. Structured Logging

A log event should carry fields such as:
- `timestamp`.
- `workflowId`.
- `operationId`.
- `integrationName`.
- `externalSystem`.
- `attempt`.
- `errorCode`.
- `category`.
- `duration`.
- `correlationId`.
- `traceId`.
- `outcome`.

### 22.2. Metrics

Useful metrics:
- Request count by dependency and operation.
- Error rate by category.
- Timeout rate.
- Retry count.
- Circuit state.
- Request latency p50, p95, p99.
- Queue depth.
- In-flight requests.
- Fallback rate.
- Unknown outcome count.
- Compensation failure count.

### 22.3. Distributed Tracing

A trace can cover workflow spans, integration operation spans, HTTP client spans, provider spans (when instrumented), retry attempt spans, and compensation spans.

Trace IDs and correlation IDs connect events across services.

### 22.4. External Request IDs

If the provider returns a request ID, store it alongside errors. When contacting the vendor, that ID helps them locate server-side logs.

### 22.5. Auditing

For financial or critical data-changing operations, audits must capture who or which service initiated it, the operation, resource, outcome, timestamp, and rule version. Audits do not necessarily store full payloads.

### 22.6. Alerting

Alerts should trigger on error rates, latency, queue backlogs, or stuck workflow counts. Avoid alerting on individual transient errors if the system recovers normally.

## 23. Dead-Letter Queues and Manual Error Handling

A message or operation may still fail after all retry attempts.

### 23.1. Dead-Letter Queues

A dead-letter queue stores messages unprocessable under normal policies. Metadata should include message ID, original destination, attempt count, error code, first/last failure times, correlation ID, and a safe payload reference.

### 23.2. Manual Review

Some business errors require human judgment, such as missing documents or data conflicts that cannot be resolved automatically.

### 23.3. Replay

Replay puts a message or operation back into processing. Verify schema versions, idempotency keys, already-committed results, compatibility after policy changes, and replay permissions.

### 23.4. Do Not Replay Blindly

If the failure stemmed from bad data or an operation that already succeeded before its response was lost, replaying can corrupt state or cause duplicate side effects. Check status before replaying.

## 24. Synchronous and Asynchronous Integration

Error handling depends on the communication model.

### 24.1. Synchronous Request-Response

The client waits for the response within the same call. Timeouts and retries are common policies. Unknown outcomes must be resolved via idempotency or status lookups.

### 24.2. Asynchronous Messaging

Producers publish messages and receive broker acknowledgements. Consumers process later. Errors lead to redeliveries, retry queues, or dead-letter queues.

### 24.3. Callbacks and Webhooks

External servers call back into application endpoints. The application must verify signatures, prevent replays, deduplicate events, and acknowledge quickly.

### 24.4. Polling

Clients periodically query job status. Use backoff to avoid overload and define termination conditions for polling.

### 24.5. Webhook Retries

Providers may resend webhooks if they do not receive a 2xx response. Consumers must be idempotent by event ID because identical events can arrive repeatedly.

## 25. Workflow Errors and Compensation

A workflow DSL can specify per-step error handling and recovery policies.

~~~text
workflow "fulfill_order" {
    step reserveInventory {
        call inventory.reserve(order.items)
        onError:
            retry transient maxAttempts 3
    }

    step authorizePayment {
        call payment.authorize(order.total)
        onError:
            compensate reserveInventory
            fail with PaymentAuthorizationFailed
    }

    step createShipment {
        call shipping.create(order)
        onError:
            compensate authorizePayment
            compensate reserveInventory
            route "manual_fulfillment"
    }

    step confirmOrder {
        update order.status = "CONFIRMED"
    }
}
~~~

### 25.1. Step States

Each step should carry states such as `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `RETRYING`, `COMPENSATING`, `COMPENSATED`, or `NEEDS_ATTENTION`.

### 25.2. Compensation Registry

The runtime must know which steps produced side effects and their corresponding compensations. Never invoke compensation for steps that did not commit or caused no side effects.

### 25.3. Failure Boundaries

Workflows can be partitioned into transaction boundaries. After each boundary, checkpoint state and determine recovery actions.

### 25.4. Manual Overrides

Operators may need to retry, skip, compensate, or mark resolved. These operations require permission checks and auditing.

### 25.5. Uncertain States

If a payment call times out, never automatically mark payment `FAILED`. Use an `UNKNOWN` state and query the provider before proceeding or compensating.

## 26. Testing Integration Error Handling

Testing must verify more than the happy path. Simulate realistic failures at system boundaries.

### 26.1. Unit Tests for Error Mapping

Feed sample provider responses or exceptions and confirm the adapter builds the right `IntegrationError`:
- HTTP 429 to `RATE_LIMITED`.
- HTTP 401 to `AUTHENTICATION_FAILED`.
- Timeout to `INTEGRATION_TIMEOUT`.
- Malformed JSON to `INVALID_RESPONSE`.

### 26.2. Retry Tests

Use fake clocks and fake clients to check attempt counts, backoff progression, jitter bounds, `Retry-After` honoring, skipping permanent errors, and stopping at deadlines.

### 26.3. Idempotency Tests

Submit the same operation multiple times with the same key and verify no duplicate side effects occur. Submit the same key with a different payload and verify conflict detection.

### 26.4. Circuit Breaker Tests

Test `CLOSED`, `OPEN`, and `HALF_OPEN`. Confirm requests are blocked when `OPEN`, probes are bounded, and the circuit closes after service recovery.

### 26.5. Bulkhead Tests

Slow down one dependency and confirm it does not exhaust workers or connections belonging to another dependency.

### 26.6. Partial Failure Tests

Make some batch items succeed and others fail. Verify responses preserve per-item results and retries target only failed items.

### 26.7. Contract Tests

Verify request/response schemas, error codes, status mappings, and version compatibility against simulated providers or contract environments.

### 26.8. Fault Injection

Intentionally inject network disconnects, increased latency, DNS failures, invalid JSON, HTTP 500/503/429, expired credentials, duplicate messages, unavailable brokers, and database deadlocks.

### 26.9. Crash Recovery Tests

Kill processes at key points:
- Before sending a request.
- After sending, before receiving a response.
- After the provider succeeds, before saving the result.
- After committing the outbox.
- Mid-compensation.

Verify resuming and deduplication prevent duplicate side effects.

### 26.10. Chaos Testing

In controlled environments, introduce random failures or dependency disruptions to evaluate workflow-level resilience. Limit blast radius and define stop criteria.

## 27. Common Design Mistakes

### 27.1. Retrying Every Error

Retrying validation, authentication, or business rejections merely adds load without fixing the cause. Classify errors before retrying.

### 27.2. Overly Long Timeouts or No Timeouts

Hung requests hold resources and stall workflows. Apply per-operation timeouts and overall deadlines.

### 27.3. Retrying Without Backoff

Immediate retries amplify incidents. Use exponential backoff, jitter, and retry budgets.

### 27.4. Retrying Non-Idempotent Operations

Data creation or payment operations can execute twice. Use idempotency keys, status lookups, or deduplication.

### 27.5. Failing to Separate Timeouts from Definite Failures

Timeouts can yield unknown outcomes. Check the status of the prior operation before issuing a new request.

### 27.6. Misconfiguring Circuit Breaker Thresholds

Counting client validation errors can trip the breaker even when the provider is healthy. Count only errors reflecting dependency health.

### 27.7. Fallbacks Hiding Stale Data

Serving cached values without marking them stale misleads downstream systems into thinking data is fresh. Attach metadata and age limits.

### 27.8. Swallowing Errors in Adapters

Adapters returning empty objects on parse failures trick workflows into thinking operations succeeded. Emit explicit `IntegrationError`s.

### 27.9. Logging Full Payloads

Payloads may carry secrets or personal data. Redact before logging and bound retention.

### 27.10. Uncontrolled Compensation

Compensation can fail or produce new side effects. Track state, retries, audits, and manual recovery.

## 28. Integration Error-Handling Design Process

A practical process:

1. List dependencies, operations, and protocols.
2. Define error taxonomies for each connector.
3. Define a unified `IntegrationError` model.
4. Map external errors to internal error codes and categories.
5. Choose timeouts, deadlines, and deadline propagation.
6. Identify retryable errors and idempotency requirements.
7. Design backoff, jitter, retry budgets, and `Retry-After`.
8. Configure circuit breakers, bulkheads, rate limits, and queue limits.
9. Establish fallbacks, partial success handling, and manual review.
10. Design transaction boundaries, outbox/inbox, and compensation.
11. Protect secrets, payloads, and tenant contexts.
12. Add structured logs, metrics, traces, and audits.
13. Write unit, contract, fault injection, and recovery tests.
14. Monitor production metrics and tune policies from real data.

## 29. Comprehensive Example: Payment and Inventory Integration

An order-confirmation workflow must reserve inventory and authorize payment.

~~~text
workflow "confirm_order" {
    let operationKey = "order:" + order.id + ":confirm"

    step reserveInventory {
        call inventory.reserve(order.items) {
            idempotencyKey = operationKey + ":inventory"
            timeout = 4 seconds
        }

        retry {
            maxAttempts = 3
            retryOn = [TIMEOUT, TEMPORARY_UNAVAILABLE]
            backoff = exponential
            jitter = full
        }

        onError {
            OUT_OF_STOCK -> fail OrderRejected
            otherwise -> route "inventory_attention"
        }
    }

    step authorizePayment {
        call payment.authorize(order.total) {
            idempotencyKey = operationKey + ":payment"
            timeout = 6 seconds
        }

        retry {
            maxAttempts = 2
            retryOn = [CONNECTION_UNAVAILABLE, TEMPORARY_UNAVAILABLE]
        }

        onError {
            PAYMENT_DECLINED -> compensate reserveInventory
                               then fail PaymentRejected

            INTEGRATION_TIMEOUT -> queryPaymentStatus(operationKey + ":payment")
                                   then resolveUnknownOutcome

            otherwise -> compensate reserveInventory
                         then route "payment_attention"
        }
    }

    step confirm {
        update order.status = "CONFIRMED"
    }
}
~~~

### 29.1. Inventory Errors

If the provider returns `OUT_OF_STOCK`, it is a business rejection. Do not retry automatically with the same inputs. The workflow rejects the order or prompts the user to adjust quantities.

### 29.2. Temporary Inventory Errors

If the connection resets before a result returns, retries can run using the same idempotency key. If the provider already reserved items, the key prevents duplicate reservations when supported.

### 29.3. Payment Declined

If the payment provider explicitly returns `PAYMENT_DECLINED`, the workflow runs compensation to release reserved stock.

### 29.4. Payment Timeout

If a timeout occurs, payment status may be `UNKNOWN`. The workflow queries status by idempotency key or external reference before retrying or compensating.

### 29.5. Prolonged Payment Service Outage

The circuit breaker can open, failing fast or routing to `payment_attention`. New requests stop adding load to the failing dependency.

### 29.6. Observability

Logs and traces link order ID, workflow ID, operation key, attempt, external request ID, and error code. Never log tokens or sensitive payment details.

## 30. Self-Check Exercises

### Exercise 1: Error Classification

An API returns 429, 401, 409, and 503. Classify each error and explain which ones can be retried and under what conditions.

### Exercise 2: Unknown Outcomes

A client calls a payment creation API and times out. Explain why you cannot conclude the transaction failed, and design a safe lookup or retry mechanism.

### Exercise 3: Error Model

Design an `IntegrationError` with error code, category, retryable, retryAfter, correlationId, externalRequestId, and cause. Explain which fields drive control logic and which aid operations.

### Exercise 4: Retry Policy

An unstable service returns 503. Choose max attempts, exponential backoff, jitter, max delay, and deadline. Explain how to avoid retry storms.

### Exercise 5: Circuit Breakers

Describe `CLOSED`, `OPEN`, and `HALF_OPEN` states. Give illustrative thresholds and explain why validation errors should not count toward failure rates.

### Exercise 6: Bulkheads

An application calls a payment service and a reporting service. Design worker pools, connection pools, and queue limits so reporting failures do not affect payments.

### Exercise 7: Partial Failures

A batch of 100 items has 95 successes and 5 failures. Design the response, retry strategy, and per-item idempotency keys.

### Exercise 8: Sagas and Compensation

A workflow reserves stock, authorizes payment, and creates a shipment. If shipment creation fails, determine what compensation runs and how to handle a compensation failure.

### Exercise 9: Message Delivery

A consumer processes a message and crashes before acknowledging. Explain redelivery, inbox deduplication, and how to avoid applying side effects twice.

### Exercise 10: Observability and Testing

Plan logging, metrics, tracing, and fault injection for a connector. Explain how to test timeouts, invalid responses, expired credentials, circuit breakers, and crash recovery.

## Conclusion

Integration error handling is essential for DSLs connecting independent applications and services. A reliable design begins with an error taxonomy and unified error model, then maps protocol errors into meaningful domain errors. Timeouts, retries, backoff, jitter, idempotency, circuit breakers, bulkheads, and backpressure coordinate to protect systems when dependencies slow down or become unavailable. For operations with side effects, timeouts must be distinguished from definite failures, using deduplication, outbox/inbox, or Sagas and compensation to recover. Structured logging, metrics, distributed tracing, auditing, and fault injection make incidents explainable and prove workflows preserve consistent state when part of an integration fails.

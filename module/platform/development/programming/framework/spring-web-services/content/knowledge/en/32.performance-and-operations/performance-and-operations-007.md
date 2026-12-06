# Per-Phase Timeouts and Controlled Retry Policies

## 1. Context: A SOAP Call Can Slow Down in Many Places

A Spring Web Services application calls a partner system through `WebServiceTemplate`. Users see order creation take 12 seconds and fail. Logs merely say "SOAP request timeout," while the cause could sit in DNS, connection pool wait, TCP connect, TLS handshake, request write, response read, or a retry that burned through the remaining time.

Timeouts are not a single number attached to an HTTP client. Each phase has distinct characteristics, evidence, and handling:

- Slow DNS can happen before a socket is even opened.
- Pool saturation forces requests to wait even when the partner is healthy.
- TCP connect timeouts usually point to routing, firewalls, or endpoint availability.
- TLS handshakes can fail due to certificates or protocol negotiation.
- Read timeouts can happen after the provider has already committed business state.
- Uncontrolled retries can amplify outages and create duplicate orders.

This is the **"Per-Phase Timeouts and Controlled Retry Policies"** topic in the **Performance and Operations** chapter of the **SPRING_WEB_SERVICES** module. The module teaches contract-first SOAP service development with Spring Web Services, XSD/WSDL design, JAXB, endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing.

After this lesson, you will be able to:

- Describe the lifecycle of a SOAP client call and distinguish timeouts per phase.
- Design an overall deadline, pool/connect/read timeouts, and a retry budget.
- Configure timeouts on the appropriate `WebServiceMessageSender`/HTTP client.
- Distinguish transport exceptions, HTTP errors, SOAP Faults, and XML errors.
- Decide which errors are safe to retry and which require stopping immediately.
- Design exponential backoff, jitter, `Retry-After`, retry budgets, and circuit breakers.
- Keep side-effecting operations safe when the client cannot tell whether the provider committed.
- Monitor timeouts/retries with metrics, tracing, and structured logs.
- Test delayed responses, pool saturation, and post-commit retries using controlled fixtures.

## 2. Lifecycle of a SOAP Call

### 2.1. Core Phases

```mermaid
flowchart TD
    A["Application receives command"] --> B["Create logical request ID / deadline"]
    B --> C["Marshal JAXB and build SOAP message"]
    C --> D["Acquire HTTP connection from pool"]
    D --> E["Resolve destination / proxy"]
    E --> F["TCP connect"]
    F --> G["TLS handshake if HTTPS"]
    G --> H["Write HTTP headers and SOAP bytes"]
    H --> I["Provider receives and processes SOAP"]
    I --> J["Read HTTP status and response bytes"]
    J --> K["Parse Envelope and SOAP Fault"]
    K --> L["Unmarshal JAXB response"]
    L --> M["Return application result"]
```

Actual ordering depends on the transport. DNS may resolve before or during connect; proxy tunnels introduce an extra phase; connection reuse skips DNS/TCP/TLS handshakes on subsequent requests. With HTTPS through a proxy, the client typically opens TCP to the proxy, sends `CONNECT`, and then runs the TLS handshake through the tunnel to the origin.

### 2.2. Which Timeout Measures What?

| Timeout/Deadline | Scope | Example Failure |
|---|---|---|
| DNS/resolution timeout | Resolving target address | Resolver slow/unresponsive |
| Connection-request timeout | Waiting to acquire a connection from pool | Pool has no free slots |
| Connect timeout | Establishing the TCP connection | Route never completes |
| TLS handshake timeout | Completing TLS negotiation | Peer stops responding during handshake |
| Write timeout | Writing request bytes to socket | Peer stops reading data |
| Read/socket timeout | Waiting for response data | Provider slow or network drop |
| Overall deadline | Entire logical operation | Total phases/retries breach SLA |

Not every HTTP client exposes an independent property for every row above. Some transports apply a shared socket timeout across multiple phases, some offer a separate connection-request timeout, and some APIs do not expose a dedicated write timeout. Verify your exact sender and library version before picking properties.

### 2.3. Outcomes of Each Phase Mean Different Things

- Errors before the request is sent usually indicate the provider never received the SOAP payload, though you must understand proxy/TLS and write boundaries to be sure.
- Errors during writes leave uncertainty over how many bytes the provider received.
- Read timeouts typically occur after the request was sent; the provider may still be processing it.
- Parse/unmarshal errors occur after response bytes arrive; retrying a parse error rarely makes malformed data valid.
- A SOAP Fault is a structured protocol/application response; never treat every Fault as a transient network error.

**A timeout does not prove the operation failed on the provider.** This is the single most critical point when combining timeouts with retries.

## 3. Distinguishing Timeouts, Deadlines, and SLAs

### 3.1. A Timeout Caps a Single Wait

For instance, a 1-second connect timeout bounds establishing the TCP connection. A 3-second read timeout bounds waiting for response data per transport behavior. Those two limits do not automatically form a 4-second deadline for the entire call.

If a call experiences:

```text
Pool acquisition      0.8 s
DNS + TCP connect     0.7 s
TLS handshake         0.4 s
Write request         0.1 s
Read response         3.0 s
---------------------------
Elapsed               5.0 s
```

then the application spent roughly 5 seconds, even though the read timeout was only 3 seconds.

### 3.2. A Deadline Is the Hard Cutoff for the Operation

A deadline is established once for the logical operation. Each phase and retry may only consume remaining time:

```text
deadline = operationStart + 8 seconds
remaining = deadline - now
```

When `remaining <= 0`, never start a new attempt. If 500 ms remain, do not start a request whose minimum connect/read budget exceeds 500 ms.

### 3.3. Layered SLAs

| Layer | Example Target | Scope |
|---|---|---|
| User/API | p99 under 5 seconds | From receipt to response return |
| Application operation | 4-second deadline | One logical business command |
| SOAP attempt | Connect/read within remaining budget | One send attempt |
| Provider | 2-second processing at p95 | Partner-side processing |
| Retry policy | Max 2 attempts | Total across the operation |

These numbers are examples only. Align them with SLAs, real latencies, network paths, and partner processing times.

### 3.4. Use a Monotonic Clock for Elapsed Time

When computing deadlines within a process, use a monotonic time source such as `System.nanoTime()` rather than wall-clock `Instant.now()` to measure elapsed intervals. Wall clocks can jump via NTP or OS adjustments; monotonic clocks are designed for durations.

`Instant` remains useful for log timestamps and deadlines passed across process boundaries, but convert remote deadlines into a local budget duration and count down using a monotonic clock internally.

### 3.5. Example: Passing a Deadline Inside the Application

An application service can compute a deadline and pass it into a client facade:

```java
long startedAt = System.nanoTime();
long budgetNanos = Duration.ofSeconds(6).toNanos();
long deadlineNanos = startedAt + budgetNanos;

OrderResult result = ordersSoapGateway.submit(
        command,
        deadlineNanos);
```

This illustrates passing a deadline within the same process. Production code should guard against overflow when adding very large durations and enforce sensible upper bounds on deadlines.

Helper to compute remaining time:

```java
static Duration remaining(long deadlineNanos) {
    long nanos = deadlineNanos - System.nanoTime();
    if (nanos <= 0) {
        return Duration.ZERO;
    }
    return Duration.ofNanos(nanos);
}
```

Do not compute `remaining` once and hold onto a stale value. Recompute it immediately before each phase/attempt.

### 3.6. Never Guess That Zero Means Safe

Different APIs interpret zero as infinite/no timeout, immediate timeout, or use default. Read the contract for your exact sender/client version. Never treat a zero config value as "safe" without verifying semantics.

### 3.7. Deadlines Must Cross the Retry Layer

If the retry library is unaware of the outer deadline, it may launch a new attempt after the caller has already timed out. As a result:

- The caller already returned a timeout while background requests keep running.
- An abandoned request continues consuming pool slots and connections.
- A retry triggers side effects after the business workflow has moved on.

Check the deadline before backoff, before starting a new attempt, and during cancellable waits.

## 4. Configuring Timeouts with Spring Web Services

`WebServiceTemplate` handles SOAP messages and delegates transport to `WebServiceMessageSender`. Timeouts normally belong to the sender or underlying HTTP client, not the JAXB marshaller.

### 4.1. Pick a Sender Matching Required Capabilities

Common choices:

- `HttpUrlConnectionMessageSender`: uses JDK `HttpURLConnection`, suited for simple needs within JDK transport capabilities.
- `HttpComponentsMessageSender`: integrates Apache HttpComponents; suited when you need connection manager/pool control and rich HTTP client configuration.
- Custom sender: needed for specialized routing, TLS, proxy, observability, or deadline behavior.

APIs differ across Spring-WS and Apache HttpComponents versions. Pin dependencies and verify the exact timeout setters/underlying request configs in use. Never mix HttpClient 4 examples with HttpClient 5.

### 4.2. Illustrative Configuration with HttpComponents Sender

For Spring-WS/Apache HttpComponents releases exposing these APIs:

```java
@Bean
HttpComponentsMessageSender ordersMessageSender() {
    HttpComponentsMessageSender sender =
            new HttpComponentsMessageSender();
    sender.setConnectionTimeout(800);
    sender.setReadTimeout(2_000);
    return sender;
}

@Bean
WebServiceTemplate ordersTemplate(
        Jaxb2Marshaller ordersMarshaller,
        HttpComponentsMessageSender ordersMessageSender) {
    WebServiceTemplate template = new WebServiceTemplate();
    template.setMarshaller(ordersMarshaller);
    template.setUnmarshaller(ordersMarshaller);
    template.setMessageSender(ordersMessageSender);
    template.setDefaultUri(
            "https://partner.example.test/soap/orders");
    return template;
}
```

This illustrates a sender with two timeout setters. When using a connection pool, also configure the pool acquisition timeout on the connection manager/request config as appropriate. The two setters shown do not automatically configure every phase timeout in the table above.

### 4.3. Do Not Assume Setters Behave Exactly Like Their Names

Some senders share one socket timeout for TLS and read; some versions have distinct defaults. Integration tests should verify:

1. Whether the server endpoint actually received the request.
2. Whether elapsed time falls within the expected tolerance.
3. Whether the exception/cause identifies which phase failed.
4. Whether connections are released after a timeout.
5. Whether subsequent attempts use only the remaining budget.

### 4.4. Connection Pools and Keep-Alive

Pooling reuses connections, cutting DNS/TCP/TLS overhead. Yet you must manage:

- Max total connections.
- Max connections per route/partner.
- Acquisition timeout.
- Idle connection eviction.
- Stale connection validation/handling.
- Connection TTL and keep-alive policies.
- Connection release after success or exceptions.

An undersized pool causes queue latency; an oversized pool can overwhelm partner connection limits and strain local resources. Measure pending, leased, and available connections.

### 4.5. Timeouts and Cancellation

When the application deadline expires, cancellation should stop waiting and release local resources. However, cancelling a client future does not guarantee the provider stopped processing the SOAP request. The provider may continue executing after the socket closes.

Thus, cancellation saves client resources—it is not a server-side business rollback. Ensuring business correctness still requires idempotency, status queries, or compensation.

## 5. Deciding Which Errors Are Retryable

Retries should never be based merely on "the call threw an exception." Evaluate error type, phase, likelihood the request reached the provider, operation semantics, and remaining deadline.

### 5.1. Retryability Matrix

| Failure | Default | Rationale / Conditions |
|---|---|---|
| Temporary DNS failure | Limited retry possible | Transient resolver/network issue; distinguish misspelled hostnames |
| Persistent unknown host | No | Retrying will not fix bad hostnames/DNS records |
| Connection refused | Limited retry possible | Service may be restarting; backoff required |
| Connect timeout | Limited retry possible | Only if route/destination may recover |
| Pool acquisition timeout | Caution | May reflect internal saturation; retries add pool load |
| TLS trust/hostname failure | No | Bad config/certificate; retries will not help |
| TLS handshake timeout | Limited retry possible | If peer/network hiccup is transient and policy permits |
| HTTP write timeout | Uncertain outcome | Provider may have received partial or full request |
| Read timeout | Uncertain outcome | Provider may already have committed |
| HTTP 429 | Conditional | Respect `Retry-After` and retry budget |
| HTTP 502/503/504 | Conditional | Transient gateway/provider issue; operation must be safe |
| HTTP 400/401/403/404 | Generally no | Input, credentials, permissions, or resource must be fixed |
| SOAP validation/business Fault | No | Repeating identical request will not change business state |
| Contracted transient SOAP Fault | Conditional | Only if the fault code is documented as retryable |
| Malformed XML/unmarshal failure | No | Broken response contract/serializer |

This is a starting policy, not a universal law. A provider contract may explicitly designate specific Fault codes or statuses as retryable; partner agreements and true semantics take precedence.

### 5.2. Distinguishing Known Failure from Unknown Outcome

There are three confidence levels:

1. **Known not sent:** request never left the client or reached origin; side-effect likelihood is low.
2. **Possibly sent:** write failed mid-stream, proxy closed tunnel, or connection reset; provider may have received part or all of the payload.
3. **Possibly committed:** provider processed the request but the response was lost or timed out; business state may have completed.

Transport exceptions do not always allow exact classification. Whenever you cannot prove the request was not sent, treat a side-effecting operation as having an unknown outcome.

### 5.3. Never Retry SOAP Faults by Message Text

Never write policies like:

```java
if (faultString.contains("temporary")) {
    retry();
}
```

Reason/fault strings can be localized, reworded, or contain unstable text. If a Fault must be retryable, the contract should define a machine-readable fault code/detail such as `TEMPORARY_PROVIDER_UNAVAILABLE`; the client parses the QName/code and retries only allowlisted codes.

### 5.4. HTTP Status Alone Is Insufficient

HTTP 503 usually suggests service unavailability, yet if an operation created a side effect and a gateway dropped the response, retrying can still duplicate business work. Conversely, an HTTP response may carry a SOAP Fault indicating an invalid business request. Retry decisions must combine:

- HTTP status and response headers.
- SOAP Fault code/detail if present.
- Transport phase and send certainty.
- Operation idempotency guarantees.
- Remaining deadline and retry budget.

## 6. Exponential Backoff, Jitter, and `Retry-After`

### 6.1. Why Immediate Retries Cause Harm

When a partner is overloaded, many clients retrying immediately spike request rate right when capacity is missing. Immediate retries create a feedback loop:

```text
Provider overload
   -> request latency rises
   -> clients time out
   -> clients retry immediately
   -> provider receives even more requests
   -> latency and timeouts climb further
```

Backoff spaces out attempts; jitter spreads retry timestamps across clients.

### 6.2. Exponential Backoff

A standard formula:

\[
delay_n = \min(cap,\ base \times 2^{n-1})
\]

Where:

- `base`: initial wait interval.
- `n`: retry number (starting at 1).
- `cap`: maximum delay ceiling.

Example with 200 ms base and 2-second cap:

| Retry # | Delay before jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 2,000 ms |

### 6.3. Full Jitter

Full jitter picks a random delay within:

\[
delay = random(0,\ exponentialBackoff)
\]

This prevents synchronized waves of clients retrying at identical timestamps. Alternatives like equal jitter or decorrelated jitter are also used; pick a strategy deliberately and test it.

### 6.4. `Retry-After`

HTTP can return `Retry-After` as either:

- Integer delay in seconds.
- An HTTP-date indicating when retries may resume.

The client must:

1. Parse the header per standard HTTP formats.
2. Cap the delay against the maximum policy threshold.
3. Compare against remaining overall deadline.
4. Skip retrying if waiting exceeds the deadline.
5. Never ignore the header merely because local backoff is shorter, unless the contract explicitly specifies otherwise.

If the header is malformed, fall back to local policy backoff; never treat invalid values as zero delay.

### 6.5. Combining Server Hints with Local Jitter

A policy can compute:

```text
localDelay = fullJitter(exponentialBackoff)
localDelay = min(localDelay, configuredMaxDelay)
serverDelay = parseRetryAfterOrZero()
if serverDelay > acceptedServerDelayLimit:
    stop or defer operation; do not retry earlier than server asked
chosenDelay = max(localDelay, serverDelay)
```

Then check `chosenDelay + minimumAttemptBudget <= remainingDeadline`. The cap bounds local backoff; never trim a valid `Retry-After` below what the server requested. If the server hint exceeds acceptable limits or insufficient deadline remains, stop and return an appropriate retryable/deferred status.

### 6.6. Retries Must Have Max Attempts

Capping attempts bounds offered load. Distinguish clearly:

- `maxAttempts`: total invocations, normally including the initial call.
- `maxRetries`: additional invocations after the initial call.

Framework/library properties may use either term. For example, `maxAttempts = 3` typically means at most 3 total calls, i.e., 2 retries.

Document semantics explicitly in config to avoid sending more requests than intended.

### 6.7. Do Not Sleep on Request Threads for Too Long

Blocking backoff holds servlet/request threads and ties up concurrency. With synchronous `WebServiceTemplate`, sleeping on the calling thread is common in naive implementations. Consider:

- Short deadlines and at most a few attempts.
- Bounded executors/bulkheads when running asynchronously.
- Scheduler/non-blocking retries if supported by the stack.
- Never holding transactions or database connections open while waiting.

Do not switch to async solely to evade timeouts without managing cancellation, context propagation, and transaction boundaries.

## 7. Designing a Deadline-Aware Retry Loop

The retry policy should be an explicit component wrapping the SOAP gateway, not scattered try/catch and `Thread.sleep` blocks across services.

### 7.1. Required Inputs

A practical policy needs:

- Operation name and partner/destination.
- Logical request ID / idempotency key.
- Deadline / remaining budget.
- Attempt count / max attempts.
- Exception / HTTP status / SOAP Fault classification.
- Backoff strategy and `Retry-After`.
- Retry budget / circuit breaker state.
- Whether the operation is idempotent.

### 7.2. Pseudocode

```text
deadline = monotonicNow() + totalBudget
attempt = 0

while attempt < maxAttempts:
    remaining = deadline - monotonicNow()
    if remaining <= minimumAttemptBudget:
        stop with deadline exceeded

    attempt += 1
    try:
        return invokeSoap(request, timeoutBudget = remaining)
    catch error:
        decision = classify(error, operation, sendState)
        if decision is not retryable:
            fail immediately
        if attempt == maxAttempts:
            fail with attempts exhausted

        delay = chooseBackoff(attempt, error.retryAfter)
        remaining = deadline - monotonicNow()
        if delay + minimumAttemptBudget > remaining:
            fail with deadline exceeded

        wait(delay) with cancellation support

fail
```

Every attempt reuses the same logical request identity and consumes only the remaining budget. Never launch a retry if the caller cancelled or the circuit breaker is open.

### 7.3. Illustrative Java Retry Policy

The snippet below illustrates retry/backoff calculations for a synchronous gateway. `invokeOnce` must configure transport timeouts from the passed-in budget rather than ignoring it and using fixed timeouts.

```java
public final class RetryPolicy {
    private final int maxAttempts;
    private final Duration minimumAttemptBudget;
    private final Duration baseDelay;
    private final Duration maxDelay;
    private final RandomGenerator random;

    public RetryPolicy(
            int maxAttempts,
            Duration minimumAttemptBudget,
            Duration baseDelay,
            Duration maxDelay,
            RandomGenerator random) {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be >= 1");
        }
        Objects.requireNonNull(minimumAttemptBudget);
        Objects.requireNonNull(baseDelay);
        Objects.requireNonNull(maxDelay);
        Objects.requireNonNull(random);
        if (minimumAttemptBudget.isNegative()
                || baseDelay.isNegative()
                || maxDelay.isNegative()) {
            throw new IllegalArgumentException("Durations must be non-negative");
        }
        // Validate that all configured durations fit into nanoseconds.
        minimumAttemptBudget.toNanos();
        baseDelay.toNanos();
        maxDelay.toNanos();
        this.maxAttempts = maxAttempts;
        this.minimumAttemptBudget = minimumAttemptBudget;
        this.baseDelay = baseDelay;
        this.maxDelay = maxDelay;
        this.random = random;
    }

    public Duration fullJitter(int retryNumber) {
        if (retryNumber < 1) {
            throw new IllegalArgumentException("retryNumber must be >= 1");
        }
        long multiplier = 1L << Math.min(retryNumber - 1, 30);
        long exponential;
        try {
            exponential = Math.multiplyExact(
                    baseDelay.toNanos(), multiplier);
        } catch (ArithmeticException overflow) {
            exponential = Long.MAX_VALUE;
        }
        long cap = Math.min(exponential, maxDelay.toNanos());
        if (cap <= 0) {
            return Duration.ZERO;
        }
        if (cap == Long.MAX_VALUE) {
            return Duration.ofNanos(random.nextLong(Long.MAX_VALUE));
        }
        return Duration.ofNanos(random.nextLong(cap + 1));
    }

    public int maxAttempts() {
        return maxAttempts;
    }

    public Duration minimumAttemptBudget() {
        return minimumAttemptBudget;
    }
}
```

This is an illustrative utility; `RandomGenerator` requires JDK 17+ (older JDKs can inject `Random` or a custom abstraction). Production code must validate positive durations, bound nanosecond conversions against overflow, and inject random sources for deterministic testing. Policies should keep retry counts low.

### 7.4. Orchestrator Must Classify Errors Before Retrying

```java
for (int attempt = 1; attempt <= policy.maxAttempts(); attempt++) {
    Duration remaining = deadline.remaining();
    if (remaining.compareTo(policy.minimumAttemptBudget()) <= 0) {
        throw new OperationDeadlineExceededException();
    }

    try {
        return gateway.invokeOnce(request, remaining);
    } catch (Exception error) {
        RetryDecision decision = classifier.classify(
                error, operationDescriptor, attempt);
        if (!decision.retryable() || attempt == policy.maxAttempts()) {
            throw translate(error);
        }

        int retryNumber = attempt;
        Duration delay = decision.retryAfter()
                .orElseGet(() -> policy.fullJitter(retryNumber));
        if (delay.plus(policy.minimumAttemptBudget())
                .compareTo(deadline.remaining()) > 0) {
            throw new OperationDeadlineExceededException(error);
        }
        sleeper.sleepInterruptibly(delay);
    }
}
throw new OperationAttemptsExhaustedException();
```

This is an illustrative structure, not a complete production class: `deadline`, `gateway`, `classifier`, exceptions, and `sleeper` are application abstractions. `OperationAttemptsExhaustedException` is the fallback exception after exhausting the loop. When interrupted, preserve the interrupt flag or propagate cancellation properly.

### 7.5. Do Not Catch Every Exception and Retry

The policy should catch classifiable transport exceptions or apply a classifier at the gateway boundary. Never retry:

- `NullPointerException` / programming bugs.
- `JAXBException` / unmarshal data errors unless the contract explicitly marks a response transient.
- Security/certificate configuration errors.
- Business faults.
- Validation errors.

Catching broad `Exception` can work for translating errors at the application boundary, provided retry decisions still pass through an allowlist classifier; never treat all exceptions as retryable.

## 8. Idempotency and Unknown Outcomes

This is the single most critical aspect of retrying SOAP operations with side effects.

### 8.1. Why Can a Timeout Create Duplicates?

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant P as SOAP provider
    C->>P: SubmitOrder (request K)
    P->>P: Validate and commit order
    P--xC: Response lost / connection reset
    C->>C: Read timeout
    C->>P: Retry SubmitOrder (request K)
    P->>P: Process again if no deduplication
    P-->>C: Second response
```

The client does not know whether the provider committed. If the retried request has "create a new order" semantics, the provider may create a duplicate.

### 8.2. Idempotent Operations

An operation is idempotent when repeating the same logical request produces no additional business state change beyond the first execution. This property must be defined in the contract/domain behavior, not assumed from HTTP POST.

Examples:

- `GetOrder`: typically read-only; safe to retry if consistency policy allows.
- `SetOrderStatus(ORDER-1, ACCEPTED)`: can be idempotent if setting the same status causes no extra side effects.
- `SubmitOrder`: not idempotent by default because each call may create an order.
- `ChargePayment`: must never be blindly retried without deduplication/transaction semantics.

### 8.3. Idempotency Keys

For side-effecting operations, the contract can carry a logical request ID in a field or SOAP Header:

```xml
<o:SubmitOrderRequest xmlns:o="urn:example:orders:v1">
  <o:clientRequestId>partner-a:REQ-2026-000123</o:clientRequestId>
  <o:order>
    <o:customerId>C-01</o:customerId>
    <o:amount currency="USD">125.50</o:amount>
  </o:order>
</o:SubmitOrderRequest>
```

The provider stores keys under an agreed scope, e.g., `partner + operation + clientRequestId`. Define clearly:

- Key uniqueness, format, and length.
- Deduplication record retention period.
- Payload fingerprint comparison when the same key is resent.
- Behavior when the same key arrives with a different payload.
- Exact result returned to retries.
- Reconciliation mechanism when operation status is pending/unknown.

### 8.4. Same Key + Same Payload vs. Same Key + Different Payload

| Repeated Request | Contracted Behavior |
|---|---|
| Same key, same payload, first committed | Return stored result without creating new side effects |
| Same key, same payload, first still processing | Return in-progress status or wait per policy |
| Same key, different payload | Reject with conflict/validation per fault contract |
| New key, identical payload | New operation if defined that way by the contract |
| Old key past retention window | Document semantics explicitly; avoid silent unexpected duplicates |

Never generate a new key per retry. Generate the key once per logical operation, persist it with the command, and reuse it identically across all attempts.

### 8.5. Provider Deduplication Must Be Atomic

A common implementation uses a unique constraint on `(partner_id, operation_name, idempotency_key)`. Within a transaction:

1. Insert the key/fingerprint or claim execution.
2. If the key already has a stored result, return the prior result.
3. If the key is currently in progress, apply pending policy.
4. If the key is new, execute the business command and persist the outcome.
5. Commit business side effects and deduplication state atomically.

If the deduplication record and business side effect are written in two separate transactions, a crash between them can still produce duplicates. Use proper transaction boundaries, locking/state machines, or durable workflows.

### 8.6. SOAP Fault for Idempotency Conflicts

If the same key arrives with a different payload fingerprint, return a stable fault detail, e.g.:

```xml
<o:IdempotencyFault xmlns:o="urn:example:orders:faults:v1">
  <o:code>IDEMPOTENCY_KEY_REUSED</o:code>
  <o:requestId>partner-a:REQ-2026-000123</o:requestId>
</o:IdempotencyFault>
```

The client must not retry this fault with the same payload. It signals a caller bug or key collision requiring investigation.

### 8.7. When the Provider Does Not Support Idempotency

Never assume retries are safe. Depending on the operation:

- Do not retry read timeouts; return an unknown status to the caller and provide reconciliation.
- Query status by business reference if the provider exposes a lookup operation.
- Require operator/consumer verification before resubmitting.
- Use an outbox/workflow to manage pending state rather than generating new requests casually.

Sometimes returning "unknown outcome, reconciliation required" is far more accurate than blindly retrying and creating duplicates.

## 9. Retry Budgets, Circuit Breakers, and Bulkheads

Backoff and max attempts bound a single logical call; under thousands of concurrent calls, system-wide protection is needed.

### 9.1. Retry Budgets

A retry budget limits the ratio of retry requests to normal traffic per partner or service. Example policy:

```text
For each 100 original requests:
    allow at most 20 retry requests
If retry budget exhausted:
    fail fast / return retryable outcome to caller
```

20% is not a universal constant. Choose budgets from capacity, retry patterns, and SLAs. Retry budgets prevent clients from generating more extra traffic than original load during upstream outages.

### 9.2. Circuit Breakers

A circuit breaker temporarily halts calls to a partner when failure/slow-call rates exceed a threshold:

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: failure/slow threshold reached
    Open --> HalfOpen: wait duration elapsed
    HalfOpen --> Closed: probe calls succeed
    HalfOpen --> Open: probe fails
```

- **Closed:** requests flow normally.
- **Open:** fail fast without opening sockets or sending requests to the partner.
- **Half-open:** allow a bounded number of probe calls to test recovery.

Do not count validation or business SOAP Faults toward connectivity failure rates if they do not reflect partner health. Exception classification is a key part of breaker setup.

### 9.3. Ordering Retries and Circuit Breakers

Decorator order changes behavior:

- Retry outside circuit breaker vs. retry inside circuit breaker:
  - Retry inside circuit breaker: a single logical call may make multiple attempts before the breaker records the final failure.
  - Circuit breaker inside retry: each attempt is recorded individually, tripping the breaker faster.

There is no single right order for every system. Choose based on the unit being measured (logical operation vs. attempt), document it, and test it. Metrics must separate logical calls from individual attempts.

### 9.4. Bulkheads and Concurrency Limits

Bulkheads cap concurrent calls per partner. When a partner slows down, its calls must not consume the application's entire thread or connection pool.

You can bound:

- Concurrent SOAP operations per partner.
- Thread/executor queues.
- Per-route HTTP pools.
- Request rate/tenant quotas.

When limits are reached, fail fast or use a bounded queue with a deadline. Unbounded queues merely shift timeouts into memory or thread exhaustion.

### 9.5. Retries and Circuit Breakers Do Not Replace Deadlines

Circuit breakers protect dependencies; retries recover transient failures; bulkheads cap concurrency; deadlines bound logical call duration. Coordinate all four:

```text
Caller deadline
  -> bulkhead admission
  -> circuit breaker permission
  -> bounded retry policy
  -> per-attempt transport timeouts
  -> SOAP provider
```

If the deadline expires at any layer, stop the operation and initiate no further attempts.

## 10. Metrics, Tracing, and Logging for Timeouts and Retries

If every failure is logged simply as "SOAP timeout," operations cannot tell whether the partner is slow, the pool is saturated, or retries are amplifying traffic.

### 10.1. Measure Logical Operations and Attempts Separately

One logical operation can generate multiple attempts. Metrics must distinguish:

- Logical call count: number of business operations requested.
- Attempt count: actual HTTP/SOAP sends.
- Retry count: attempts beyond the first.
- Retry success: calls succeeding after at least one retry.
- Exhausted count: attempts or deadlines exhausted.

If you only measure attempt latency, an 8-second logical call made of 3 attempts looks like three separate fast calls.

### 10.2. Suggested Metrics

| Metric | Suggested Type | Safe Dimensions |
|---|---|---|
| `soap_client_calls_total` | Counter | partner, operation, outcome |
| `soap_client_attempts_total` | Counter | partner, operation, attempt result |
| `soap_client_retries_total` | Counter | partner, retry reason |
| `soap_client_duration_seconds` | Histogram | partner, operation, outcome |
| `soap_client_attempt_duration_seconds` | Histogram | partner, operation, phase |
| `soap_client_timeout_total` | Counter | partner, timeout phase |
| `soap_client_pool_pending` | Gauge | partner/route |
| `soap_client_pool_leased` | Gauge | partner/route |
| `soap_client_circuit_state` | Gauge/state | partner |
| `soap_client_retry_budget_remaining` | Gauge | partner |
| `soap_client_unknown_outcome_total` | Counter | partner, operation |

Never put request IDs, customer IDs, certificate subjects, or variable URLs into high-cardinality metric labels. Those belong in controlled traces and logs.

### 10.3. Phase Timing

Observe measurable intervals separately:

- Pool acquire wait.
- DNS resolution (if exposed by transport).
- Connect/TLS handshake (if exposed by instrumentation).
- Request write / response wait.
- SOAP fault parsing/unmarshalling.
- Backoff wait.
- End-to-end logical call.

Not every library exposes all phase timings. When separate metrics are absent, infer from transport instrumentation or server/proxy logs; never label total elapsed time as "read timeout".

### 10.4. Distributed Tracing

A trace can nest child attempt spans under a parent logical operation span:

```text
orders.submit (logical operation, 5.8 s)
  ├─ soap.attempt 1 (read timeout, 2.1 s)
  ├─ retry.backoff (0.2 s)
  └─ soap.attempt 2 (success, 3.4 s)
```

Attributes can include partner alias, operation name, attempt number, timeout phase, retry decision, and HTTP status. Never record SOAP bodies, WS-Security tokens, certificate private data, or credentials in traces.

Propagate correlation/trace headers per policy. SOAP Headers can carry correlation IDs if required by the contract/interoperability design; never inject headers rejected by strict partner validation.

### 10.5. Structured Logging

A useful log event:

```json
{
  "event": "soap_client_attempt_failed",
  "partner": "orders-partner-a",
  "operation": "SubmitOrder",
  "attempt": 2,
  "maxAttempts": 3,
  "phase": "read",
  "exception": "SocketTimeoutException",
  "elapsedMs": 2000,
  "remainingDeadlineMs": 1200,
  "retryable": true,
  "correlationId": "masked-or-safe-reference"
}
```

This is a structural example; correlation values must follow organizational data classification. Never log endpoint URLs containing query credentials, HTTP `Authorization`/`Proxy-Authorization` headers, or full SOAP Envelopes.

### 10.6. Alerting on User Impact and Dependency Health

Alerts should focus on:

- Logical call error rate.
- p95/p99 duration and deadline exhaustion.
- Retry amplification ratio (attempts/logical calls).
- Sudden spikes in unknown outcomes.
- Pool pending/lease saturation.
- Circuit breaker open duration.
- Partner-specific HTTP 429/5xx/TLS failures.

Alerting solely on `SocketTimeoutException` counts can miss 503 storms or pool timeouts; use a unified outcome/phase taxonomy.

## 11. Runbook for Timeout Spikes

When SOAP latency or error rates climb, follow a disciplined order so retries do not worsen the outage.

### 11.1. Determine Scope

1. One partner or all partners?
2. One operation or all operations?
3. One AZ/region/instance or system-wide?
4. Did it start around a specific deploy, config, certificate, or proxy change?
5. Did logical call latency climb, or only attempt counts?

### 11.2. Classify the Phase

| Signal | Investigation Direction |
|---|---|
| DNS failures rising | Resolver, DNS records, split-horizon, cache |
| Pool pending rising, normal connect latency | Pool sizing, leaks, concurrency |
| Connect timeouts/refused | Network routes, firewalls, endpoint availability |
| TLS failures | Certificate expiry/rotation, truststore, SNI, protocol |
| Proxy 407/CONNECT failures | Credentials, policy, proxy health |
| Read timeouts and provider latency rising | Provider queues/processing/downstreams |
| HTTP 429/503 rising | Rate limits/capacity, `Retry-After` |
| Business SOAP Faults rising | Contract/input/business data—do not assume an outage |

### 11.3. Mitigation Actions

- Temporarily lower per-partner concurrency via bulkheads.
- Tighten retry budgets while the provider is overloaded.
- Honor `Retry-After` and backoff; eliminate immediate retries.
- Trip circuit breakers if thresholds were designed and validated.
- Increase pool size only with evidence that the pool is the bottleneck and the partner can absorb more connections.
- Never raise timeouts indefinitely to hide a slow provider.
- For side-effecting operations with unknown outcomes, run idempotency/status lookups before resubmitting.

### 11.4. Recovery and Verification

1. Confirm dependency recovery via canary/probe calls.
2. Transition circuit breakers half-open/closed per policy.
3. Restore concurrency gradually.
4. Monitor attempts-per-logical-call ratio and p99.
5. Reconcile unknown outcomes before running batch retries.
6. Document root cause and update timeout/retry policies if needed.

Do not close breakers simultaneously across the entire client fleet if doing so triggers a thundering herd. Use gradual recovery and jitter.

## 12. Controlled Testing of Timeouts and Retries

Policy tests and network tests complement each other. Fake clocks verify deadline/backoff arithmetic; local transport fixtures prove the sender honors real timeouts.

### 12.1. Unit Tests for Deadlines

Inject a clock abstraction so tests do not sleep in real time:

```java
interface MonotonicClock {
    long nanoTime();
}

final class FakeClock implements MonotonicClock {
    private long now;

    @Override
    public long nanoTime() {
        return now;
    }

    void advance(Duration duration) {
        now += duration.toNanos();
    }
}
```

Cases to verify:

- Deadline has enough budget for an attempt.
- Once deadline expires, provider is never called.
- Backoff counts against remaining budget.
- If server `Retry-After` exceeds remaining deadline, skip retry.
- Cancellation during backoff aborts the operation.
- `maxAttempts` counts accurately with respect to the initial attempt.

### 12.2. Unit Tests for the Retry Classifier

Build an input → expected decision table:

| Simulated Failure | Classifier Outcome |
|---|---|
| `UnknownHostException` | Non-retryable or per resolver policy |
| `ConnectException` | Retryable within budget |
| Read timeout + non-idempotent operation | Non-retryable / unknown outcome |
| Read timeout + enforced idempotency | Retryable within budget |
| `CertificateException` | Non-retryable |
| SOAP business Fault | Non-retryable |
| Contracted transient SOAP Fault code | Retryable |
| HTTP 429 + `Retry-After` | Retryable if deadline permits |
| HTTP 503 | Retryable if operation is safe |
| JAXB unmarshal failure | Non-retryable |

Classifiers must not inspect exception message text. Use exception types/causes, structured HTTP metadata, SOAP Fault QNames/details, and operation descriptors.

### 12.3. Transport Integration Test for Read Timeout

Local server accepts the request and delays the response:

```java
AtomicInteger requests = new AtomicInteger();
CountDownLatch received = new CountDownLatch(1);

HttpServer server = HttpServer.create(
        new InetSocketAddress("127.0.0.1", 0), 0);
server.createContext("/soap", exchange -> {
    requests.incrementAndGet();
    received.countDown();
    try {
        Thread.sleep(1_500);
        byte[] bytes = soapResponse.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "text/xml; charset=utf-8");
        exchange.sendResponseHeaders(200, bytes.length);
        exchange.getResponseBody().write(bytes);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    } finally {
        exchange.close();
    }
});
server.start();
```

Invoke a sender configured with a read timeout shorter than the delay and assert:

1. The client throws a transport timeout.
2. The `received` latch was triggered.
3. Request counter equals 1 when retries are disabled.
4. Elapsed time falls within the expected tolerance band.
5. The server is stopped in `finally`/`afterEach`.

If the latch never triggers, the test may have failed in DNS/connect/HTTP setup rather than proving read timeout behavior.

### 12.4. Testing Retries After Lost Responses

The provider fixture should:

- Persist the side effect to a test store on the first call.
- Intentionally close the connection or delay the response until the client times out.
- Receive the second attempt carrying the same idempotency key.
- Return the stored result.

Assertions:

- The client completes successfully or receives the reconciled status.
- The provider holds exactly one logical order/payment.
- Attempt count is > 1 while side-effect count equals 1.
- Both attempts carried the same key and request fingerprint.

This test verifies business safety, which matters far more than counting client retries.

### 12.5. Testing Pool Saturation

With a small pool:

1. Pin one connection using a slow endpoint.
2. Send additional calls to exhaust pool slots.
3. Assert the next call fails at the acquisition budget or queue policy.
4. Assert the partner never received the extra request if no pool slot was acquired.
5. Release the connection and verify the pool recovers cleanly.

Never share an uncleaned static pool across tests, as it creates flakiness in parallel suites.

### 12.6. Testing Circuit Breaker Transitions

Using a fake clock and stub transport:

- Closed: calls pass through.
- Enough failures/slow calls: transitions to Open.
- Open: fails fast without invoking the sender.
- After wait duration: Half-open admits limited probes.
- Probes succeed: returns to Closed.
- Probes fail: re-opens.

Beyond state assertions, verify sender invocation counts and metrics to confirm the breaker genuinely sheds traffic.

### 12.7. Testing `Retry-After`

Inputs to cover:

- Valid integer seconds header.
- Future HTTP-date header.
- Past/expired HTTP-date header.
- Malformed header.
- Delay exceeding remaining deadline.
- Delay exceeding configured cap.

Use a fake clock for HTTP-date parsing so tests stay deterministic. Never sleep until a real future date in a header.

### 12.8. Testing That TLS/Config Failures Do Not Retry

Spin up a local TLS endpoint with an untrusted CA or hostname mismatch. Assert:

- TLS handshake fails.
- Retry count is zero under default policy.
- No SOAP request reaches the application handler.
- No trust-all fallback or HTTP downgrade occurs.

### 12.9. Test Matrix by Layer

| Test Layer | Contents | When Run |
|---|---|---|
| Unit | Deadline arithmetic, classifier, backoff, `Retry-After` parser | Every PR |
| Component | Retry orchestration, circuit breaker, metrics | Every PR |
| Transport integration | Connect/read timeout, TLS, proxy, pool | Every PR with local fixtures |
| Resilience integration | Post-commit timeouts, idempotency, concurrent retries | Key PRs / nightly |
| Staging | Partner sandbox, corporate proxy, real CA/network path | Release / canary |

## 13. Load Testing and Capacity Planning

Timeout/retry policies cannot be validated on single requests alone. Under concurrency, pool waits, queueing, and retry amplification can dominate latency.

### 13.1. Measure Latency Distributions, Not Averages

Averages hide severe tail latency. Monitor:

- p50: typical latency.
- p90/p95: tail affecting most users.
- p99/p99.9: slow tail and timeout budgets.
- Max only as a signal; a single outlier does not define the distribution.

A partner with a 300 ms p50 and an 8-second p99 will regularly breach a 3-second deadline despite a low average.

### 13.2. Queueing and Little's Law

In a stable system, Little's Law states:

\[
L = \lambda W
\]

Where:

- \(L\): average number of requests in the system.
- \(\lambda\): throughput (requests/second).
- \(W\): average residence time in the system (seconds).

For example, 40 calls/second at 0.5 seconds average latency yields ~20 in-flight calls. If provider latency climbs to 2 seconds at 40 calls/second, in-flight calls climb toward ~80. Connection pools and bulkheads must match this concurrency and partner capacity.

Little's Law describes steady-state systems; when queues grow uncontrollably or arrival rate exceeds service capacity, it does not predict safe limits on its own.

### 13.3. Impact of Retries on Offered Load

Suppose each logical call averages 1.2 attempts:

```text
Original traffic: 100 calls/s
Average attempts per logical call: 1.2
Transport attempt rate: 120 attempts/s
```

When a provider degrades, attempts per call can spike sharply—this is retry amplification. Load tests must track logical call rate and attempt rate separately.

### 13.4. Required Load Profiles

- **Baseline:** steady traffic within expected capacity.
- **Ramp-up:** stepped concurrency increases to uncover pool/queue bottlenecks.
- **Spike:** sudden traffic bursts to evaluate burst handling.
- **Soak:** extended duration to expose leaks, stale connections, and certificate/credential refresh issues.
- **Degradation:** controlled increases in provider latency/5xx responses to observe timeouts and retries.
- **Recovery:** restoring normal provider health and observing breaker/concurrency recovery.

Never run unbounded load tests against partner sandboxes or production. Enforce rate caps, scheduled windows, and dependency owner approval.

### 13.5. Pool Sizing and Partner Limits

Never derive pool size solely from client CPU count. Balance:

- Actual concurrent operations per partner.
- Latency distribution and keep-alive behavior.
- Partner max connections and rate limits.
- Application instance count and aggregate pool size across all instances.
- Queueing and deadline budgets.

For instance, 10 instances with 50 max per-route connections each can open up to 500 concurrent connections to a partner. Evaluate the fleet-wide total, not a single JVM.

### 13.6. Retries During Load Tests

Inject provider 503/429 responses or slow responses and observe:

- Do retry attempts per call spike uncontrollably?
- Do backoff and jitter spread traffic out?
- Does the retry budget cap amplification?
- Do circuit breakers trip at the configured thresholds?
- Do deadlines stop calls on time?
- Does partner recovery trigger a secondary spike?

A system that passes steady-state load tests without surviving degradation and recovery has not been adequately tested for resilience.

## 14. Anti-Patterns in Timeouts and Retries

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Infinite timeouts | Threads/connections pinned indefinitely | Deadlines and per-phase timeouts |
| One large number for every timeout | Cannot tell which phase failed; long latency | Timeouts matching transport capabilities |
| Resetting full deadline per retry | Total latency breaches SLA | Propagate overall deadline |
| Retrying every exception | Repeats bugs/TLS/validation failures | Classifier allowlist |
| Immediate retries | Thundering herd | Exponential backoff + jitter |
| Excessively high max attempts | Amplification and queue buildup | Retry budget, low cap |
| Retrying side-effecting POST without key | Duplicate orders/payments | Idempotency or reconciliation |
| Generating a fresh key per retry | Provider treats retries as new requests | Keep key fixed per logical operation |
| Retrying SOAP Faults by reason text | Fragile to wording/locale changes | Machine-readable fault codes |
| Treating read timeout as overall deadline | Total call exceeds SLA | Outer deadline wrapper |
| Enlarging pool to fix timeouts | Heavier pressure on partner | Inspect pool wait and partner capacity |
| Breaker counts every Fault as outage | Trips breaker on business validation | Classify health-relevant failures |
| Unbounded queues | Memory/thread exhaustion | Bounded queues + deadlines |
| Sleeping inside transactions | Pins DB locks/connections | End transaction before backoff |
| Logging full SOAP/headers | Leaks tokens/PII/credentials | Structured metadata and masking |
| Counting exceptions without context | No phase/attempt visibility | Metrics, tracing, correlation |

### 14.1. Never Use Timeouts to Mask Abnormal Latency

Raising read timeout from 2 to 30 seconds may cut short-term errors, yet it:

- Holds more threads/connections open longer.
- Increases in-flight counts and queues.
- Makes callers wait beyond SLA.
- Delays detecting provider degradation.

Before changing timeouts, inspect latency histograms, provider SLAs, queue depths, timeout phases, and user deadlines. A timeout should reflect the maximum wait an operation is allowed to spend, not whatever time a degraded provider might demand.

### 14.2. Never Stack Multiple Retry Layers Unaccounted

If a gateway retries 3 attempts and the HTTP client also retries 3 attempts, one logical call can trigger far more than 3 network sends. Designate a single retry owner or multiply attempts across every layer.

Likewise, reverse proxies or service meshes may retry POSTs independently of the application. Inspect infrastructure retry policies so sends are not multiplied accidentally.

## 15. Production Checklist for SOAP Timeouts and Retries

### Deadlines and Timeouts

- [ ] Every logical operation enforces an SLA-backed overall deadline.
- [ ] Pool acquisition/connect/read timeouts are configured for the active transport.
- [ ] Timeout setters are verified via transport integration tests.
- [ ] Attempts consume only remaining budget without resetting deadlines.
- [ ] Cancellation halts further retries and frees resources.
- [ ] A minimum attempt budget prevents starting calls with negligible time left.

### Retry Policy

- [ ] Retry classifier uses structured exceptions, statuses, and Fault codes.
- [ ] TLS/configuration/validation/business failures are non-retryable by default.
- [ ] `maxAttempts` and `maxRetries` semantics are explicitly documented.
- [ ] Backoff includes a cap and jitter.
- [ ] `Retry-After` is parsed, capped, and checked against remaining deadline.
- [ ] Per-partner/service retry budgets prevent amplification.
- [ ] Circuit breakers count only appropriate failure/slow-call categories.
- [ ] Bulkheads, queues, and pools are bounded.
- [ ] Total attempts across application, HTTP client, and proxy/mesh layers are accounted for.

### Business Correctness

- [ ] Side-effecting operations have idempotency contracts/keys or avoid auto-retries on unknown outcomes.
- [ ] Idempotency keys remain identical across all attempts.
- [ ] Provider deduplication is atomic with business side effects.
- [ ] Same-key/same-payload and same-key/different-payload behaviors are documented.
- [ ] Unknown outcomes have a status lookup or reconciliation path.
- [ ] Machine-readable SOAP Fault codes are used for retryable faults.

### Observability and Operations

- [ ] Logical calls and attempt counts are measured separately.
- [ ] Latency histograms and phase timings appear on dashboards.
- [ ] Timeout reasons, retry decisions, and remaining deadlines are logged cleanly.
- [ ] Alerts exist for retry amplification, retry budgets, pool saturation, and breaker states.
- [ ] Correlation/trace IDs propagate per policy.
- [ ] SOAP bodies, `Authorization`, proxy credentials, and key material are never logged.
- [ ] Runbooks distinguish DNS, pool, connect, TLS, proxy, provider, HTTP, and Fault issues.

### Testing and Rollout

- [ ] Unit tests cover deadlines, backoff, classifier, and `Retry-After` using a fake clock.
- [ ] Transport integration tests verify connect/read/pool/TLS/proxy behavior.
- [ ] Retry-after-commit tests prove side effects occur at most once.
- [ ] Circuit breaker and bulkhead behavior are tested.
- [ ] Load/degradation/recovery tests run with rate caps and owner approval.
- [ ] Config changes canary per partner with rollback plans.
- [ ] Timeout/retry policies and dependency versions are documented.

## 16. Hands-On Exercises

### Exercise 1 — Drawing a Timing Budget

An operation has a 5-second deadline; max pool wait is 300 ms, connect/TLS/write is 700 ms, and read is 2 seconds. Sketch the timeline and compute remaining time for one retry plus a 200 ms backoff. Identify when a subsequent attempt must not start.

### Exercise 2 — Timeout Phase Diagnosis

Create four fixtures: saturated pool, TCP refused, server accept with delayed response, and TLS hostname mismatch. Record exception/cause, elapsed time, and request count. Explain each failure's phase.

### Exercise 3 — Retry Classifier

Implement an allowlist classifier for `ConnectException`, `SocketTimeoutException`, TLS errors, HTTP 429/503, and SOAP Fault codes. Run data-driven tests covering idempotent and non-idempotent operations.

### Exercise 4 — Exponential Backoff and Jitter

With a 100 ms base, 1.6-second cap, and max 4 retries, compute pre-jitter delay ranges for each retry. Use a seeded random source to test full jitter deterministically. Prove no delay exceeds the cap.

### Exercise 5 — `Retry-After` and Deadlines

Mock HTTP 429 returning `Retry-After: 3` seconds while remaining deadline is 2 seconds. Verify the client stops instead of retrying. Add HTTP-date, expired date, and malformed header cases.

### Exercise 6 — Idempotency After Response Loss

Build a provider fixture that commits an order and closes the connection. Have the client time out and retry with the same idempotency key. Assert one order, two attempts, and that the retry returns the stored result.

### Exercise 7 — Key Collision

Send the same key with a different payload. Verify the provider returns a typed conflict Fault without recording a second side effect, and the client classifier does not retry that fault.

### Exercise 8 — Retry Budgets

Simulate 100 logical calls against a failing provider. Compare unlimited retries against a 20% budget. Measure attempts/logical-call ratio and queue depth.

### Exercise 9 — Circuit Breakers

Configure failure thresholds, open durations, and half-open probes. Prove the sender is not called while open and recovery avoids traffic spikes.

### Exercise 10 — Bulkheads and Pools

Cap concurrent calls to a partner at 10. Drive 50 concurrent calls and measure queue wait, rejections, pool pending, and latency. Tune limits to match partner capacity.

### Exercise 11 — Tracing and Metrics

Run a logical call with two attempts where attempt 1 times out and attempt 2 succeeds. Verify the trace has a parent span, attempt spans, and a backoff span, while metrics record two attempts and one logical call.

### Exercise 12 — Failure Drill

In a rate-capped staging environment, inject DNS failure, proxy 407, server 503, read timeout, and business SOAP Fault sequentially. Follow the runbook to identify which errors retry, which fail fast, and what evidence is gathered.

## 17. Summary

**Timeouts must be designed per phase within an overall deadline; retries must be a classified, bounded, and business-aware policy.** Pool wait, DNS, connect, TLS, write, read, and SOAP processing consume distinct slices of time. Because a read timeout does not prove the provider never committed, retrying side-effecting operations requires idempotency keys or reconciliation.

In Spring Web Services, `WebServiceTemplate` delegates networking to `WebServiceMessageSender`/HTTP clients. Connect, read, and pool timeouts depend on the sender and library version. Tests must exercise real transports to verify behavior rather than merely checking bean setters.

A resilient retry policy combines an allowlist classifier, max attempts, exponential backoff with jitter, `Retry-After`, an overall deadline, and a retry budget. Circuit breakers shield dependencies, bulkheads bound concurrency, and idempotency keeps business state safe when responses are lost. Metrics must separate logical calls from attempts, phase timings, and unknown outcomes so operations are backed by evidence.

Finally, load tests should cover degradation and recovery, and runbooks must distinguish DNS, pool, connect, TLS, proxy, HTTP, and SOAP Faults. **Never inflate timeouts endlessly or retry every exception just to hide visible errors.** Keep requests within SLA budgets, cap extra load, and ensure each logical operation produces side effects strictly according to the contract.

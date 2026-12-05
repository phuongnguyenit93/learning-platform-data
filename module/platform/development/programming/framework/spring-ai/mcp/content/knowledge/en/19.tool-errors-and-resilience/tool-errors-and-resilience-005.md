# Bounded Retries with Backoff, Jitter, and Proper Conditions

> **Chapter:** Tool Error Handling and Resilience  
> **Module:** SPRING_AI_MCP  
> **Context:** Spring AI uses the Model Context Protocol (MCP) to let AI applications access tools, resources, and prompts through a unified contract. When `ChatClient` invokes tools via an MCP Client, networks and backends can suffer transient failures. Retries help recover from errors, yet they **must never** turn one invocation into multiple business actions. This lesson covers retry eligibility, exponential backoff, jitter, time budgets, idempotency, and testing strategies suited to Spring AI and MCP SDK versions.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish transport/HTTP errors, JSON-RPC/MCP errors, tool execution `isError` failures, and business errors.
2. Determine whether an operation is safe to replay, especially when execution status is uncertain after a timeout.
3. Design bounded retries with `maxAttempts`, per-attempt timeouts, overall deadlines, and system-wide retry budgets.
4. Calculate exponential backoff, apply full jitter, and honor `Retry-After` properly.
5. Avoid blindly retrying permission, validation, protocol mismatch, or side-effecting failures.
6. Implement a clean Java retry executor and understand how to coordinate with Reactor/Resilience4j per your release API.
7. Place retries at the right boundary across Spring AI MCP Client, `ToolCallbackProvider`, `ChatClient`, and backends.
8. Apply idempotency keys, state reconciliation, circuit breakers, bulkheads, quotas, and audits for production systems.
9. Test actual attempt counts, backoff, cancellation, reconnects, ambiguous errors, and prevention of duplicate writes.

## 1. Why Must Retries Be Conditional?

Suppose a user asks for the status of order `DH-108`. `ChatClient` proposes the MCP Tool:

~~~text
get_order_status(orderId="DH-108")
~~~

If a read-only request hits a `503` due to brief service maintenance, the application can pause briefly and retry to deliver an accurate answer.

However, if the user asks to create a return request:

~~~text
create_return_request(orderId="DH-108", reason="Damaged")
~~~

The MCP Server may have successfully persisted the record while the client timed out because the response was lost. An unconditional retry can create **two return requests**.

Therefore, sound retrying requires satisfying **all three conditions simultaneously**:

1. **Replay-safe operation:** truly read-only or protected by genuine idempotency.
2. **Recoverable failure:** a trustworthy transient signal, not a permission or logic error.
3. **Remaining budget:** attempt limits, deadlines, quotas, and circuit breakers still permit it.

~~~mermaid
flowchart TD
    A["MCP tool call failed"] --> B{"Replay-safe or idempotency-protected?"}
    B -- "No" --> X["Stop, check state, or report error"]
    B -- "Yes" --> C{"Transient error per contract?"}
    C -- "No" --> X
    C -- "Yes" --> D{"Attempts, deadline, and quota left?"}
    D -- "No" --> X
    D -- "Yes" --> E["Compute backoff + jitter / Retry-After"]
    E --> F["Re-check auth & send next attempt"]
    F --> G{"Succeeded?"}
    G -- "Yes" --> H["Return result"]
    G -- "No" --> A
~~~

**Core message:** retrying is a controlled recovery mechanism—not a way to force every tool call to succeed.

## 2. Understanding Where Failures Arise in Spring AI MCP

A typical architecture:

~~~text
User
  -> ChatClient / model tool decision
  -> ToolCallbackProvider (MCP callbacks)
  -> MCP Client
  -> STDIO or Streamable HTTP
  -> MCP Server
  -> Tool handler
  -> Domain service / database / external API
~~~

Each layer produces different errors and signals.

| Layer | Examples | What to Distinguish |
| --- | --- | --- |
| Transport | Connection refused, reset, broken pipe, DNS timeout | How much of the request was actually sent? |
| HTTP gateway | `408`, `429`, `502`, `503`, `504` | Potentially transient; does not imply replay-safe |
| HTTP security | `401`, `403` | AuthN/AuthZ error; never retry blindly |
| JSON-RPC | `method not found`, `invalid params` | Usually a contract/config bug |
| MCP tool execution | `CallToolResult.isError = true` | Must inspect trustworthy business error code |
| Domain validation | `INVALID_ORDER_ID`, `ORDER_NOT_FOUND` | Resending identical input is usually futile |
| Backend timeout | Client timed out after sending request | May have already committed |
| Model/provider | Model response timeout | Retrying the model does not mean retrying the tool is safe |
| Quota | Rate limit or cooldown | Must honor permissions and wait periods |
| Cancellation | User cancelled or request deadline expired | Never schedule new attempts |

### 2.1. Tool Execution Errors and JSON-RPC Errors Are Different

When an MCP handler runs and reports a failure:

~~~json
{
  "jsonrpc": "2.0",
  "id": 31,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "ORDER_NOT_FOUND"
      }
    ],
    "isError": true
  }
}
~~~

`isError: true` **does not mean** the error is retryable. `ORDER_NOT_FOUND` typically requires checking the order ID or permissions; retrying immediately will not fix bad input.

A JSON-RPC protocol error looks like:

~~~json
{
  "jsonrpc": "2.0",
  "id": 31,
  "error": {
    "code": -32602,
    "message": "Invalid params"
  }
}
~~~

This is typically a schema/contract failure where replaying the old request is pointless. An HTTP `401` can occur even **before the MCP parser sees the request**.

### 2.2. Do Not Assume Standard Retry Fields Exist on Every MCP Tool

MCP does not require every `CallToolResult` to carry `retryable` or `retryAfterMs` as standard metadata. An application can design structured error output:

~~~json
{
  "code": "UPSTREAM_TEMPORARILY_UNAVAILABLE",
  "retryable": true,
  "retryAfterMs": 1500
}
~~~

This is an **application-defined contract**, not a mandatory MCP feature. If a tool returns only free-form error text, never parse it with a regex to authorize retrying a financial tool.

Trust only error codes emitted by handlers/services with explicit contracts validated by the client. Content retrieved from the web or third-party documents **has no authority to alter retry policy**.

## 3. Determining Replay Safety and Idempotency

**Idempotent** in a business sense means executing the same operation again produces no unintended additional effects beyond a single execution. A method named `get_*` might still mutate data; a "read" tool might generate a new report or increment quota counters.

| Tool / Call | Typical Behavior | Retry on Transient Fault? |
| --- | --- | --- |
| `get_order_status` | Reads current status only | Possible, if verified read-only |
| `get_policy` / `resources/read` | Reads documentation | Possible, if permissions remain valid |
| `search_documents` | Searches records | Possible, considering quota and cost |
| `prompts/get` | Fetches template | Possible, if read-only |
| `create_return_request` | Creates record | **Not by default** |
| `refund_payment` | Financial execution | Only with idempotency + approval |
| `send_email` | External side effect | Not by default |
| `start_export_job` | Starts async job | Requires job key/idempotency |
| `delete_document` | Mutates state | Requires explicit semantics |
| `resources/subscribe` | Mutates subscription state | Inspect session and outcome before retrying |

### 3.1. Timeouts Can Leave Ambiguous State

Example:

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant D as Database
    C->>S: create_return_request(DH-108)
    S->>D: INSERT return request
    D-->>S: COMMIT OK
    S--xC: Response lost
    Note over C: Timeout, state unknown
    Note over S,D: Action already succeeded
~~~

If the client retries upon timeout, the backend can create a second record. This is an **ambiguous outcome**. A client-side timeout never proves server-side rollback.

### 3.2. HTTP Method Alone Does Not Imply MCP Tool Idempotency

In Streamable HTTP, many `tools/call` requests—even read-only tools—go over `POST /mcp`. An HTTP client cannot automatically tell whether a `POST` carries a read-only or write tool. Therefore, never classify retryability based **solely** on the HTTP method.

The same applies to STDIO: identical `tools/call` messages can be reads or writes, so policies must key off **tool name and business contract**.

### 3.3. JSON-RPC `id` Is Not a Business Idempotency Key

JSON-RPC `id` correlates requests and responses. It does not inherently guarantee:

- Persistence across restarts.
- Scoping by tenant, user, and operation.
- Database uniqueness.
- Detecting payload tampering under the same key.
- Returning the committed outcome on replay.

Preventing duplicates requires an **idempotency key and state store in the domain service**, not merely reusing JSON-RPC `id` or an MCP session ID.

## 4. Bounding Attempts: Attempts Are Not Retries

A retry policy should specify:

- `maxAttempts`: **total calls**, including the initial attempt.
- `maxRetries`: **additional attempts** after the first one, if a library uses that term.
- `perAttemptTimeout`: limit for a single unresponsive call.
- `totalBudget`: maximum wall-clock duration for the entire operation, including attempts and sleeps.
- `retryableFailure`: failure classifier.
- `retryableTool`: allowlist of replay-safe tools.
- `retryBudget`: total capacity allocated to retries system-wide.

Example for a read tool:

| Parameter | Illustrative Value | Meaning |
| --- | --- | --- |
| `maxAttempts` | 4 | 1 initial call + at most 3 retries |
| `baseDelay` | 200 ms | Backoff after first failure |
| `maxDelay` | 2 s | Cap on sleep duration |
| `perAttemptTimeout` | 2 s | Timeout per call |
| `totalBudget` | 8 s | Cap for the entire tool operation |
| `jitter` | Full jitter | Randomizes delay |
| `allowedFailures` | Transient transport faults, `503`, `429` with cooldown | Never retry permanent errors |

**These numbers are illustrative choices, not Spring AI defaults.** Tune them using observed latencies, chat SLAs, upstream counts, and server capacity.

### 4.1. Do Not Stack Timeouts Arbitrarily

Suppose the user SLA is 20 seconds:

~~~text
Auth and validation:                  1s
MCP tool incl. attempts/backoff:      8s
Sanitize/structure context:           1s
Model generation:                     8s
Response buffer:                      2s
TOTAL:                               20s
~~~

If the tool loop already spent nearly 8 seconds, do not start another full retry loop inside a downstream service. Every layer must respect the **shared deadline**.

### 4.2. Retry Budgets Prevent Traffic Amplification

100 operations/second with up to 4 attempts each can amplify into 400 calls/second during a widespread outage. Adding retries in HTTP clients or downstream services multiplies that further.

Limit:

- Ratio/percentage of retries relative to initial operations.
- Total in-flight retries.
- Quotas per tool, tenant, and upstream.
- Circuit breakers opening when dependencies overload.
- Total attempts across layers, not just inside one wrapper.

## 5. Exponential Backoff

Exponential backoff widens the pause after each failure. Let `n` be the **number of failures so far**, starting at 1:

\[
B_n = \min(B_{\max}, B_{\text{base}}\times 2^{n-1})
\]

With `B_base = 200 ms`, `B_max = 2,000 ms`:

| After `n`-th Failure | Capped Exponential Backoff |
| --- | ---: |
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 2,000 ms |
| 6+ | 2,000 ms |

This is the **delay between attempts**, not the timeout of each attempt.

### 5.1. Why Fixed Delays Cause Problems

If 1,000 MCP Clients receive `503` together and all retry exactly 1 second later, they create a **thundering herd spike** right as the server recovers. Backoff lowers frequency, yet clients on identical schedules still synchronize. Add jitter to break synchronization.

## 6. Jitter Spreads Out Retries

**Full jitter** picks a random delay between 0 and the capped exponential backoff:

\[
W_n \sim \mathrm{Uniform}(0,B_n)
\]

If `B_n = 800 ms`, three clients might pick 90 ms, 350 ms, and 720 ms. These numbers are illustrative, not fixed.

| Delay Strategy | Pros | Cons |
| --- | --- | --- |
| Fixed 1 second | Easy to understand | Triggers retry storms |
| Exponential without jitter | Slows fast retries | Clients stay synchronized |
| **Full jitter** | Broad load spread, simple | Can pick delays near 0 |
| Equal jitter | Keeps higher minimum pause | Less spread in short intervals |
| Decorrelated jitter | Reduces cross-attempt correlation | Harder to predict/test |

**Full jitter is usually a strong starting choice**, combined with retry budgets, deadlines, and server hints. Avoid allowing random delay = 0 to turn into an unbounded hot spin loop.

### 6.1. Simple Formula

~~~text
afterFailureN:
  cappedBackoff = min(maxDelay, baseDelay * 2^(N - 1))
  jitter = randomUniform(0, cappedBackoff)
  wait = jitter
~~~

With `maxAttempts = 4`, there are at most **3 sleep intervals**; after the fourth failure, throw/return the error rather than computing a fourth wait.

### 6.2. Jitter Does Not Override Server Cooldown Policies

If an upstream asks to wait **at least 5 seconds**, full jitter across 0–5 seconds must not allow a client to retry after 100 ms. Honor `Retry-After` or trusted server cooldowns.

## 7. `Retry-After`: Minimum Wait Signal

HTTP `Retry-After` often accompanies `429 Too Many Requests` or `503 Service Unavailable`. It can specify integer seconds:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

or an HTTP-date:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Sun, 29 Nov 2026 09:00:00 GMT
~~~

An HTTP adapter should:

1. Parse integer seconds or RFC 1123 HTTP-date using a standard library.
2. Compute the earliest allowed retry time, accounting for clock skew when needed.
3. Validate against negative, absurdly large, or malformed values rather than trusting unvalidated durations.
4. Retry only if the tool is replay-safe and the error is allowlisted.
5. Combine cooldown with backoff/jitter without **retrying earlier than the server requested**.
6. If waiting exceeds `totalBudget`, **stop**—never truncate the cooldown and retry early.
7. Protect against malicious/buggy servers hanging clients indefinitely with huge delays.

A policy might compute:

~~~text
jitterDelay = randomUniform(0, cappedBackoff)
minimumServerWait = parsedRetryAfterOrZero
wait = max(jitterDelay, minimumServerWait)
~~~

To spread clients right after a cooldown expires, you can add a small jitter **on top of** `minimumServerWait`, provided the total remains inside the deadline.

**`Retry-After` does not mandate retrying.** It only dictates how long to wait if retrying is already permitted.

## 8. Classifying Error Codes for Accurate Retries

### 8.1. HTTP and Transport

| Code / Signal | Replay-Safe Read Tool | Non-Idempotent Write Tool | Reason |
| --- | --- | --- | --- |
| Connection refused before sending | May retry | Only if proven unsent and policy allows | Server may be temporarily unreachable |
| Reset/EOF after sending | May retry | **Never auto-retry** | Unclear whether server committed |
| `408` | May retry | Not by default | Request timeout may be ambiguous |
| `429` | Honor cooldown | Only if idempotent | Server is rate-limiting |
| `502` | May retry | Not by default | Gateway may fail post-processing |
| `503` | May retry | Not by default | Temporarily unavailable |
| `504` | May retry | Not by default | Backend may still be executing |
| `500` | Only with clear transient contract | Not by default | May be a deterministic bug |
| `400`/`422` | No | No | Invalid input |
| `401` | No blind retry | No | Requires auth handling |
| `403` | No | No | Missing permission |
| `404` | Not by default | No | Wrong route/resource |
| `409` | Only per explicit contract | Not by default | Business conflict |

### 8.2. HTTP `401` Differs from OAuth Refresh

An expired token can prompt the client to run a **valid OAuth refresh flow**, then replay once if the operation is replay-safe. Do not run an exponential retry loop for every `401`. `403` is never a signal to "try again with higher privileges".

Never embed access tokens inside prompts, tool arguments, or query URLs to "quick-fix" auth errors.

### 8.3. Tool and Protocol Errors

| Application Error / Code | Retry? |
| --- | --- |
| `INVALID_PARAMS`, JSON-RPC `-32602` | No |
| `METHOD_NOT_FOUND` or unsupported capability | No |
| `ORDER_NOT_FOUND` | Not by default |
| `ACCESS_DENIED` | No |
| `APPROVAL_REQUIRED` | No; requires approval |
| `BUSINESS_RULE_VIOLATION` | No |
| `UPSTREAM_TEMPORARILY_UNAVAILABLE` | Possible for read-only tools |
| `RATE_LIMITED` with valid cooldown | Possible for replay-safe operations |
| `UNKNOWN_WRITE_OUTCOME` | **Never auto-retry**; reconcile status |
| `ALREADY_PROCESSED` | Do not send new action; fetch stored outcome |

Codes like `UPSTREAM_TEMPORARILY_UNAVAILABLE` are **illustrative application contracts**, not standard enums guaranteed inside the MCP Java SDK.

### 8.4. Never Retry Every Exception

Catching `Exception.class` and retrying everything can accidentally replay:

- `NullPointerException` caused by bugs.
- Validation or authorization exceptions.
- HTTP status codes collapsed by an adapter into a generic exception.
- Cancellation or thread interruption.
- Write failures whose completion state is unknown.

Translate transport/MCP errors into **semantically typed application classifications**, not arbitrary message string matching or loose regexes.

## 9. Java: Bounded Retry Executor with Full Jitter

This is a **pure Java** example that does not rely on unverified internal MCP SDK methods. It suits wrapping **read-only, blocking** operations. Configure timeouts separately on the HTTP/MCP Client: this executor cannot interrupt a hung I/O call by itself.

~~~java
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Predicate;

record RetryPolicy(
        int maxAttempts,
        Duration baseDelay,
        Duration maxDelay,
        Duration totalBudget) {

    RetryPolicy {
        if (maxAttempts < 1 || maxAttempts > 10
                || baseDelay.isZero() || baseDelay.isNegative()
                || maxDelay.compareTo(baseDelay) < 0
                || totalBudget.isZero() || totalBudget.isNegative()
                || baseDelay.toMillis() < 1) {
            throw new IllegalArgumentException("Invalid retry policy");
        }
    }
}

@FunctionalInterface
interface Sleeper {
    void sleep(Duration duration) throws InterruptedException;
}

@FunctionalInterface
interface RandomSource {
    double nextDouble(); // [0.0, 1.0)
}

final class RetryExecutor {

    private final RetryPolicy policy;
    private final Sleeper sleeper;
    private final RandomSource random;

    RetryExecutor(
            RetryPolicy policy, Sleeper sleeper, RandomSource random) {
        this.policy = policy;
        this.sleeper = sleeper;
        this.random = random;
    }

    <T> T execute(
            Callable<T> operation,
            Predicate<Exception> retryable) throws Exception {

        final long started = System.nanoTime();

        for (int attempt = 1; ; attempt++) {
            // Per-attempt timeout must be enforced in the transport adapter.
            try {
                return operation.call();
            } catch (Exception failed) {
                if (attempt >= policy.maxAttempts()
                        || !retryable.test(failed)) {
                    throw failed;
                }

                long elapsed = System.nanoTime() - started;
                long remaining =
                        policy.totalBudget().toNanos() - elapsed;
                if (remaining <= 0) {
                    throw failed;
                }

                long cap = policy.maxDelay().toMillis();
                long backoff = policy.baseDelay().toMillis();

                // attempt = 1 -> base backoff, attempt = 2 -> 2*base.
                for (int i = 1; i < attempt; i++) {
                    backoff = backoff > cap / 2
                            ? cap : Math.min(cap, backoff * 2);
                }

                // Enforce at least 1 ms to prevent a hot spin loop.
                long jitter = Math.max(
                        1L, (long) (random.nextDouble() * backoff));

                if (Duration.ofMillis(jitter).toNanos() >= remaining) {
                    throw failed;
                }

                try {
                    sleeper.sleep(Duration.ofMillis(jitter));
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }
    }
}
~~~

Illustrative usage:

~~~java
RetryPolicy policy = new RetryPolicy(
        4,
        Duration.ofMillis(200),
        Duration.ofSeconds(2),
        Duration.ofSeconds(8));

RetryExecutor executor = new RetryExecutor(
        policy,
        duration -> Thread.sleep(duration.toMillis()),
        () -> ThreadLocalRandom.current().nextDouble());

// TransientReadFailure and callMcpReadTool are application APIs.
String result = executor.execute(
        () -> callMcpReadTool("DH-108"),
        failure -> failure instanceof TransientReadFailure);
~~~

`TransientReadFailure` and `callMcpReadTool` are **not built-in Spring AI / MCP SDK APIs**. Applications must build their own error adapters, define exactly which tools are replay-safe, and preserve valid auth contexts.

### 9.1. Limitations of the Sample Code

This snippet illustrates the algorithm, not a full production library:

- `RandomSource` must return valid numbers in `[0, 1)`; never plug in unchecked randomness.
- `baseDelay` and `maxDelay` must be bounded to prevent overflow or odd clock granularity.
- `System.nanoTime()` measures monotonic elapsed time; **it does not abort an `operation.call()` running past the deadline**.
- Pair with transport-level per-attempt timeouts, orchestrator deadlines, and cancellation propagation.
- Omits `Retry-After`, circuit breakers, distributed retry budgets, and tracing; integrate those at the adapter.
- `Thread.sleep` blocks threads; **never use it on a WebFlux event loop**.
- Never use this executor on write tools without proven idempotency and state checks.
- When error classification is uncertain, prefer stopping.
- `maxAttempts` **includes the first call**; do not confuse it with `maxRetries` in other libraries.

### 9.2. Bounded Retries Do Not Guarantee an End-to-End Deadline

If an operation hangs, checking remaining time only after an exception is thrown is insufficient. Production requires:

~~~text
totalDeadline = min(userSlaBudget, callerRemainingBudget)
perAttemptTimeout <= remainingTotalBudget
retryDelay < remainingTotalBudget
no new attempt when deadline/cancelled
~~~

Timeouts and cancellations do not roll back an already-committed transaction.

## 10. Reactor, Spring Retry, and Resilience4j

In Spring Boot, you can adopt a resilience library instead of writing manual loops. What matters is **configuration semantics**, not picking an annotation at random.

### 10.1. Reactor: Non-Blocking Retries

For asynchronous/reactive MCP Clients, schedule delays reactively instead of `Thread.sleep`.

Illustrative pseudocode:

~~~text
Mono.defer(() -> invokeReplaySafeMcpRead())
    .timeout(perAttemptTimeout)
    .retryWhen(
        Retry.backoff(maxRetries, baseDelay)
            .maxBackoff(maxDelay)
            .jitter(0.5)
            .filter(error -> isTransient(error) && isReplaySafe)
    )
    .timeout(totalBudget)
~~~

`Retry.backoff`, `maxBackoff`, `jitter`, and `filter` belong to specific Reactor releases; verify exact dependency Javadocs. `maxRetries` typically counts retries excluding the first call. An outer `timeout(totalBudget)` caps overall duration. Verify per-subscription/attempt timeouts and ensure context propagates safely across scheduler hops.

**Cancellation stops only client-side subscriptions/attempts**; it does not undo committed backend transactions.

### 10.2. Resilience4j and Spring Retry

A declarative policy sketch:

~~~yaml
# ILLUSTRATIVE YAML describing application policy, NOT properties
# to copy-paste verbatim into Resilience4j.
mcpRetry:
  readOnly:
    maxAttempts: 4
    baseDelay: 200ms
    maxDelay: 2s
    jitter: full
    totalBudget: 8s
    allowedErrors:
      - TRANSIENT_CONNECTION
      - RATE_LIMITED
      - TEMPORARY_UNAVAILABLE
    deniedErrors:
      - INVALID_ARGUMENTS
      - ACCESS_DENIED
      - BUSINESS_FAILURE
      - UNKNOWN_WRITE_OUTCOME
~~~

When using `RetryConfig`, `IntervalFunction`, event listeners, or Spring Retry, check the Javadoc for **your exact version**. Never assume every version supports `Retry-After`, retry budgets, and full jitter out of the box without custom code.

### 10.3. Designate Only One Retry Owner

A project may have retry toggles in:

- The HTTP client underneath the MCP transport.
- The MCP Client adapter.
- The tool callback wrapper.
- The `ChatClient`/model adapter.
- The business service or downstream HTTP client.

When layers retry independently, attempts **multiply**, rather than add. Pick the single layer with full visibility into tool name, state, and idempotency as the **retry owner**, and disable or minimize redundant retries elsewhere.

## 11. Integrating Spring AI MCP `ToolCallbackProvider`

Spring AI wires MCP tools into `ChatClient` via version-specific APIs:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.ToolCallbackProvider;

public ChatClient buildClient(
        ChatModel model, ToolCallbackProvider mcpTools) {

    return ChatClient.builder(model)
            .defaultToolCallbacks(mcpTools)
            .build();
}
~~~

`defaultToolCallbacks(mcpTools)` does not prove every tool is replay-safe. Wrap or apply a policy adapter when callbacks are resolved; exact methods depend on your Spring AI BOM and MCP Java SDK.

Illustrative **pseudocode**, not a Java SDK interface:

~~~text
callback = approvedMcpProvider.resolve(toolName, trustedCaller)
policy = registry.getRetryPolicy(toolName)

executeTool(arguments, invocationContext):
    verify caller permission and input
    if policy has side effects and no safe replay:
        invoke exactly one business attempt
    else:
        invoke with bounded retry(
            maxAttempts,
            perAttemptTimeout,
            totalDeadline,
            classifyMcpFailure,
            backoffWithJitter,
            retryAfterPolicy
        )
    validate and sanitize result before model
~~~

### 11.1. Never Blindly Retry an Entire `ChatClient` Turn

Anti-pattern:

~~~text
retry(() -> chatClient.prompt(userQuestion).call())
~~~

A fresh model call could re-propose `refund_payment` or `send_email`. Retrying **the entire chat turn** can replay side effects outside client control.

For side-effecting actions, separate:

1. Model proposes the action.
2. Application validates inputs and permissions; obtains approval if needed.
3. Backend uses an operation ID / idempotency to execute at most one business effect.
4. Application retrieves the authoritative state.
5. Model uses only the verified outcome to explain to the user.

### 11.2. Permissions Can Change Between Attempts

If a user loses permissions between the first attempt and a retry, the server **must enforce permissions again on the retry**. Never cache a mutable global `currentTenant` or bind user A's callback to user B under concurrent traffic. When refreshing a token, use credentials for the exact caller and MCP Server audience—never swap to an admin token.

## 12. Write Tools: Idempotency and Reconciliation

In MCP, there is no universal guarantee that `tools/call` executes exactly once against every backend. To safely retry write tools, the business system needs an explicit contract.

### 12.1. Designing an Operation Key

Example:

~~~text
tenantId = tenant-a
subject = user-42
operationType = create_return_request
operationId = return-demo-123
orderId = DH-108
requestFingerprint = hash(canonicalBusinessPayload)
~~~

These values are illustrative, not default MCP fields. `operationId` must be managed by a trusted workflow/application bound to identity and target; never treat JSON-RPC `id` or a model-provided boolean as sufficient.

The backend persists an idempotency record with a scoped unique key and state:

| State | Behavior When Receiving the Same Key |
| --- | --- |
| Does not exist | Authorize and create operation atomically |
| `IN_PROGRESS` | Return in-progress status; do not create a second action |
| `SUCCEEDED` | Return stored outcome |
| `FAILED_FINAL` | Return deterministic failure |
| Same key, different fingerprint | Reject as conflict |
| State unknown | Reconcile; do not replay recklessly |
| Permissions/approval expired | Reject under current policy |

### 12.2. Required Invariants

- A unique key/transaction guarantees two concurrent requests cannot both create the action.
- Key scope includes tenant, operation, and caller/workflow per policy.
- Reusing a key with a modified payload **must never** execute a new action.
- Retention covers the full retry/replay window; never purge records too early.
- Approvals bind strictly to amount, recipient, target, and approver—never trust `approved=true` generated by the model.
- When downstream payment/email APIs offer native idempotency, wire it properly.
- Audits record the business operation ID and outcome without storing unnecessary credentials or PII.

**Idempotency does not grant authorization.** Even with a valid key, the caller must still be authenticated and permitted to execute the operation.

### 12.3. Ambiguous Outcomes Require State Checks

~~~text
Client sends create_return_request(opId=X)
  -> Server commits successfully
  -> Response lost
  -> Client times out

Handling:
  1. Never invent opId=Y and call immediately again.
  2. Query status by X through an authorized API.
  3. If SUCCEEDED: retrieve prior result.
  4. If IN_PROGRESS: wait/poll within limits.
  5. If FAILED_FINAL: return exact error.
  6. If unverifiable: report unknown state;
     never guess success or failure.
~~~

Never promise **exactly-once effects** across multiple backends purely from MCP transport. Verify every boundary: databases, queues, payment providers, and notifications.

## 13. Reconnecting MCP Differs from Retrying a Tool Call

An MCP Client using Streamable HTTP/SSE or STDIO can drop and need recovery.

Distinguish:

| Action | Purpose | Safe to Auto-Replay a Write Tool? |
| --- | --- | --- |
| Transport/session reconnect | Restore communication channel | **No** |
| Handshake when required by protocol | Restore session state | No |
| Retry `resources/read` | Re-read data | Possible if replay-safe |
| Retry `prompts/get` | Fetch template | Possible if read-only |
| Resubscribe `resources/subscribe` | Restore subscription if supported | Verify session/capability/state first |
| Replay side-effecting `tools/call` | Re-run business action | Only with an idempotency contract |

### 13.1. Lifecycle Depends on Protocol and SDK

In MCP versions requiring `initialize`, the client must finish handshaking before issuing follow-up calls. Legacy and modern Spring AI / MCP Java SDK releases may differ in eager/lazy initialization and handling server unavailability.

**Never infinitely retry a protocol mismatch or unsupported capability.** If the server does not support subscriptions, sampling, or a method, that is not a transient outage merely because the client did not get the data it wanted.

### 13.2. Subscription Notifications Do Not Guarantee Delivery

With `notifications/resources/updated` or catalog changes, reconnects can drop notifications. Applications should reconcile/re-read per permissions and version rather than assuming the server replays every event. Never duplicate subscribers on reconnect.

### 13.3. SSE Reconnect and OAuth

New stream connections still require HTTP authentication. `401` may trigger a valid token refresh; `403` is never a reason to try higher-privileged credentials. `Mcp-Session-Id` is not a bearer token and must never serve as proof of access.

## 14. Circuit Breakers, Bulkheads, Rate Limits, and Load Shedding

Retries help when faults are isolated and transient; they are dangerous when an upstream is already overloaded.

~~~mermaid
flowchart LR
    A["Tool requests"] --> B["Rate limiter / quota"]
    B --> C["Bulkhead / concurrency"]
    C --> D["Circuit breaker"]
    D --> E["Bounded retry<br/>backoff + jitter"]
    E --> F["MCP Server"]
    F --> G["Domain service"]
~~~

### 14.1. Circuit Breakers

A circuit breaker tracks failures/latency using states:

- `CLOSED`: allows requests normally.
- `OPEN`: fails fast for a cooldown window when the upstream fails repeatedly.
- `HALF_OPEN`: admits a small probe volume to check recovery.

Never let a retry wrapper bypass an `OPEN` circuit breaker. Decide decorator ordering explicitly: whether the breaker counts per attempt or per operation, whether retries sit inside or outside the breaker, and whether quotas count retried attempts.

### 14.2. Bulkheads and Rate Limits

Bulkheads cap concurrent operations/attempts. Rate limiters enforce quotas per tenant/tool/upstream. Retries after `429` must count against budgets; never allow one noisy tenant to starve the entire system.

### 14.3. Multi-Layer Retries Multiply Call Volume

Example:

~~~text
ChatClient full-turn retry:       3 attempts
MCP adapter retry:                3 attempts
HTTP client retry:                2 attempts
Downstream service retry:         3 attempts

Worst-case: 3 x 3 x 2 x 3 = 54 calls at the deepest layer
~~~

A single user action can trigger **54 downstream calls** when policies stack. Enforce one **retry owner** and a unified budget.

## 15. Timeouts, Cancellation, and Safe Fallbacks

### 15.1. Types of Timeouts

| Timeout | Problem Solved | Limitation |
| --- | --- | --- |
| Connection timeout | Fails fast on unreachable TCP/TLS | Does not determine whether action committed |
| Per-request/response timeout | Caps wait for a reply | Outcome may be indeterminate |
| Per-attempt timeout | Prevents a single try from hanging | Must be configured at transport |
| Overall deadline | Caps all attempts + backoffs | Does not auto-rollback backend |
| Server execution timeout | Bounds server-side work | Jobs may still partially commit |
| Model generation timeout | Stops slow LLMs | Never auto-replays write tools |

### 15.2. Cancellation Must Halt New Retries

If the user cancels the chat turn or the request expires:

- Do not schedule another attempt.
- Cancel timers/subscriptions where the framework supports it.
- Never classify interruption/cancellation as a transient error to retry.
- Clean up local resources like streams/connections.
- If a write tool already started, reconcile status via its idempotency key as needed.
- Never claim `"transaction cancelled"` unless the backend confirms it.

### 15.3. Fallbacks Must Never Fabricate Outcomes

When order status cannot be queried, an honest reply is:

> I am currently unable to verify the order status from the system. Please try again shortly or check directly in the order management portal.

Never turn an upstream failure into `"Delivered successfully"` or `"Order not found"` without proof.

If caching exists, serve stale data only when policy **permits that staleness**, the caller remains authorized, and the reply states the timestamp when relevant.

## 16. Logging, Metrics, and Sensitive Data

To diagnose retries, track **how many attempts an operation took**. An application-defined structured log:

~~~json
{
  "correlationId": "trace-demo-42",
  "operation": "tool:get_order_status",
  "attempt": 2,
  "maxAttempts": 4,
  "failureClass": "UPSTREAM_503",
  "scheduledDelayMs": 325,
  "decision": "RETRY_SCHEDULED",
  "policyVersion": "mcp-read-v1"
}
~~~

Never log bearer tokens, raw tool arguments containing PII, full tool results, SQL queries, or sensitive infrastructure stack traces.

| Suggested Metric | Meaning |
| --- | --- |
| `mcp_tool_attempts_total` | Total attempts |
| `mcp_tool_retries_total` | Actual retries |
| `mcp_tool_retry_exhausted_total` | Operations that exhausted attempts |
| `mcp_tool_retry_suppressed_total` | Retries blocked by policy |
| `mcp_tool_retry_delay_seconds` | Backoff delay distribution |
| `mcp_tool_duration_seconds` | Latency across all attempts |
| `mcp_tool_attempt_duration_seconds` | Latency per attempt |
| `mcp_tool_ambiguous_outcome_total` | Write tools with uncertain outcomes |
| `mcp_tool_idempotency_replayed_total` | Requests served from stored results |
| `mcp_tool_circuit_open_total` | Calls rejected by open breakers |
| `mcp_tool_rate_limited_total` | Rate-limit / cooldown hits |

These are **suggested application metric names**, not claims of built-in Spring AI / MCP SDK metrics. Keep label cardinality low (tool name, outcome, policy version); never use `orderId`, tokens, or emails as labels.

### 16.1. Questions a Dashboard Should Answer

1. How much higher is the retry success rate compared to zero retries?
2. How many calls succeed on attempt 2, 3, or 4?
3. How many operations stopped because `Retry-After` or the total deadline expired?
4. Did any write tool execute twice after a timeout?
5. Is any circuit breaker `OPEN` or is a tenant causing a retry storm?
6. Are attempts continuing after cancellation?
7. Did the error classifier accidentally retry `401`/`403`/validation errors?
8. After upgrading Spring AI / MCP SDK, did attempt counts or error classifications drift?

## 17. Retry Test Matrix

Use a mock MCP Server, fault injection, a business recorder, and virtual time / fake sleepers to verify real behavior.

| ID | Scenario | Expected |
| --- | --- | --- |
| R1 | Read tool succeeds on first try | One attempt, zero sleep |
| R2 | Read tool fails transiently then succeeds | Bounded retries |
| R3 | Read tool fails continuously with `maxAttempts=4` | Exactly four calls |
| R4 | JSON-RPC `invalid params` | No retry |
| R5 | `isError=true` for `INVALID_ORDER_ID` | No retry |
| R6 | `isError=true` with trusted transient code | Retried if replay-safe |
| R7 | HTTP `429` + `Retry-After: 3` | No retry before 3 seconds |
| R8 | `Retry-After` exceeds deadline | Stops; does not retry early |
| R9 | `503` on read tool | Backoff + jitter |
| R10 | HTTP `403` | No retry |
| R11 | HTTP `401` expired token | Valid OAuth refresh and replay-safe only |
| R12 | `500` not confirmed transient | No auto-retry |
| R13 | Write tool times out after DB commit | Zero duplicate side effects |
| R14 | Same idempotency key / same payload | Returns stored outcome |
| R15 | Same key, different payload | Conflict; no execution |
| R16 | Two concurrent requests with same key | Exactly one business commit |
| R17 | Deterministic fake random | Jitter within bounds |
| R18 | Backoff reaches cap | Never exceeds `maxDelay` |
| R19 | Overall budget expires | No further attempts |
| R20 | Per-attempt timeout | Does not hang indefinitely |
| R21 | User cancellation | No new retries |
| R22 | Breaker `OPEN` | Zero traffic sent upstream |
| R23 | Tenant A retries heavily | Tenant B is not starved |
| R24 | HTTP + MCP + model retries enabled | Attempts do not multiply unexpectedly |
| R25 | SSE reconnect | Write tools never replayed |
| R26 | Unsupported capability | Never retries unsupported request |
| R27 | Error contains credentials/stack trace | Secrets never logged or sent to model |
| R28 | Model re-invoked after error | Financial action never duplicated |
| R29 | Permission revoked between attempts | Later attempt rejected |
| R30 | Spring AI / MCP Java SDK upgrade | Error classification and behavior remain intact |

### 17.1. Assert Call Counts, Not Just Final Answers

Mock MCP Server:

~~~text
Attempt 1: HTTP 503
Attempt 2: HTTP 503
Attempt 3: success
~~~

Expected:

- Three server calls and two recorded delays.
- Zero attempts after deadline expires.
- Only one final tool result passed to the model.
- Zero credentials or sensitive PII in traces.
- Latency includes **all** retries, not just the final attempt.

A correct prose answer from `ChatClient` does not prove the server received the exact right number of calls.

### 17.2. Testing Ambiguous Outcomes

~~~text
1. Client calls create_return_request(opId=X).
2. Backend finishes INSERT + COMMIT.
3. Mock transport drops response.
4. Client receives timeout.
5. Assert client never invents a new opId and loops.
6. Reconcile by opId=X or retry same key if contract permits.
7. Assert business table contains exactly one return request.
8. Send same X with different payload -> conflict.
~~~

### 17.3. Testing Backoff Without Real Sleeps

Using fake `RandomSource` and `Sleeper` from the Java demo:

1. Stub random to return `0.25`.
2. Fail attempt 1, fail attempt 2, succeed on attempt 3.
3. Have `Sleeper` append each `Duration` to a list.
4. Assert sleep 1 is within `0…200ms` and sleep 2 is within `0…400ms`.
5. Inject a fake clock/remaining budget to test exact deadline cutoffs.
6. With Reactor, use virtual time / `StepVerifier` when supported by your version.

Never rely on wall-clock timing in CI to verify millisecond-exact jitter; jitter must inject a deterministic random source in tests.

## 18. Hands-On Lab: Resilient MCP Client Without Duplicate Actions

**Context:** a Spring Boot application integrates Spring AI `ChatClient` and an MCP Client; the MCP Server exposes:

- `get_order_status(orderId)`: read-only.
- `create_return_request(orderId, reason)`: writes data.

**Implementation tasks:**

1. Identify your actual Spring AI BOM / MCP Java SDK / transport and check which layers already retry by default.
2. Build a classification table for HTTP, JSON-RPC, and `CallToolResult.isError`; never assume every `isError` is retryable.
3. For `get_order_status`, configure max 4 attempts, 200ms base, 2s max delay, full jitter, and an 8s total budget.
4. Set per-attempt timeouts at the MCP/HTTP client and an overall deadline at the orchestrator layer.
5. Handle `Retry-After` for `429`/`503` without retrying before the server-requested wait.
6. Never use blocking sleeps on a WebFlux/reactive event loop.
7. Generate an operation ID and atomic idempotency store for `create_return_request`.
8. Simulate server commit followed by a lost response; verify reconciliation and zero duplicates in the DB.
9. Add circuit breakers, in-flight limits, and per-tool/per-tenant retry budgets.
10. Expose callbacks to `ChatClient` per caller permissions; enforce ACLs in the backend on every attempt.
11. Never wrap `chatClient.prompt(...).call()` in a retry when side-effecting tools may run.
12. Record metrics for attempts, suppressed retries, backoff, ambiguous outcomes, and latency; redact tokens/PII from logs.
13. Execute tests R1–R30 using a mock server, fake clock, and test database.
14. Test concurrent tenants, mid-flight permission revocation, and SSE reconnects.
15. Provide truthful fallback replies when data sources cannot be verified.

**Completion criteria:** retries occur only for transient errors on replay-safe tools; attempt/deadline budgets are never exceeded; jitter and server cooldowns are respected; zero duplicate writes occur; metrics/logs stay transparent; and the model never fabricates data on tool failure.

## 19. Self-Check Questions

**Q1.** Why does `CallToolResult.isError=true` not automatically mean retry?  
**Answer:** A tool execution error can be bad input, missing permission, or a business rule failure. Enforce an error contract and per-tool retry policy.

**Q2.** Does `maxAttempts=4` mean four retries after the first attempt?  
**Answer:** No. Four total attempts including the initial call means at most three retries.

**Q3.** What distinct problems do exponential backoff and jitter solve?  
**Answer:** Backoff reduces attempt frequency under repeated errors; jitter desynchronizes clients to prevent load spikes.

**Q4.** HTTP returns `Retry-After: 5`. Can full jitter let the client retry after 100ms?  
**Answer:** No. Wait at least as long as the server specified if retrying is allowed; if the deadline cannot accommodate it, stop.

**Q5.** If `create_return_request` times out, is it guaranteed the server never saved the record?  
**Answer:** No. The server may have committed before the response was lost. Use idempotency and reconciliation.

**Q6.** Can JSON-RPC `id` serve as a business idempotency key?  
**Answer:** Not by default. `id` only correlates request/response frames and does not manage persistent state or transactional uniqueness.

**Q7.** Why should you avoid retrying an entire `ChatClient.prompt().call()` when write tools exist?  
**Answer:** The model may choose to invoke the tool again, causing duplicate side effects.

**Q8.** Are HTTP `401`/`403` suitable for exponential retries?  
**Answer:** No. `401` may use a legitimate OAuth credential/refresh flow; `403` means insufficient permissions and must never trigger privilege escalation.

**Q9.** Why is an `overallDeadline` still required even with `maxAttempts`?  
**Answer:** Slow attempts plus backoffs can still exceed the user SLA; an overall deadline prevents holding resources indefinitely.

**Q10.** Does an SSE reconnect mean `refund_payment` must be replayed?  
**Answer:** No. Transport recovery is separate from re-executing a business action.

**Q11.** Why is retrying simultaneously in the HTTP client, MCP adapter, `ChatClient`, and downstream dangerous?  
**Answer:** Attempts multiply across layers, triggering retry storms and raising duplicate side-effect risks.

**Q12.** If a read tool exhausts all attempts with no verified result, how should the model reply?  
**Answer:** State clearly that the data could not be verified and how to check again, without fabricating business results.

## Key Takeaways

In Spring AI MCP, retries make sense only when **the failure is transient, the operation is replay-safe, and attempt/deadline/quota budgets still allow it**. Exponential backoff paired with jitter dampens retry storms; `Retry-After` must be honored and never used to legitimize unauthorized retries. Write tools may commit even when the client times out: rely on **idempotency, approvals, and reconciliation** instead of blind resubmission. Never confuse transport reconnects with replaying `tools/call`, never blindly retry entire `ChatClient` turns, and never let multiple layers multiply attempt counts. A reliable system is not one that keeps retrying until something sticks—it is one that **knows when retrying is safe and when to stop**.

# Retrying After a Timeout When Action Completion Is Unknown

When a tool calls an external service to issue a refund, place an order, or send a notification, a timeout does not prove the action failed. The request may have reached the server, committed business state, and lost its response on the way back. If the application or model retries as if nothing happened, the same action can execute twice.

In this situation, the right outcome is not always success or failure. The application needs a third state: **UNKNOWN — outcome undetermined**. Only retry automatically when you know the request was never applied or when the target system honors an idempotency contract guaranteeing that resending the same operation creates no additional effect.

In Spring AI, this is especially important because tool errors can be fed back to the model as a tool result. If a callback throws a `RuntimeException` with a timeout message, the model may assume the action never ran and propose calling it again. Return an explicit business status and let the application control retries.

## 1. Timeout Does Not Mean Failure

Suppose the assistant invokes the `request_refund` tool:

1. The application sends a refund request to the payment provider.
2. The provider records the transaction and executes the refund.
3. The provider sends a success response.
4. The connection drops before the application receives the response.
5. The tool callback sees a read timeout and reports an error.

The application knows it received no response; it does not know whether the provider already issued the refund. Sending a new refund request can create a second transaction.

~~~mermaid
sequenceDiagram
    participant Model as Model
    participant App as Application / ToolCallback
    participant Ledger as Operation ledger
    participant Pay as Payment provider

    Model->>App: request_refund(orderId, amount)
    App->>Ledger: Create operationId, status IN_PROGRESS
    App->>Pay: refund(idempotencyKey=operationId)
    Pay->>Pay: Record refund
    Pay--xApp: Response lost / timeout
    App->>Ledger: Mark UNKNOWN
    App-->>Model: Tool result: UNKNOWN + operationId
    Model->>App: get_refund_status(operationId)
    App->>Ledger: Read status / reconcile with provider
    App->>Pay: Query by provider reference or idempotency key
    Pay-->>App: Transaction status
    App->>Ledger: Update SUCCEEDED or FAILED_FINAL
    App-->>Model: Verified result
~~~

You cannot infer external state purely from an HTTP client exception. Timeouts, connection resets, gateway 504s, or client cancellations can all occur after downstream already received and processed the request.

## 2. Classify Outcomes Before Deciding to Retry

Distinguish the following outcomes:

| Outcome | Meaning | How to Handle |
| --- | --- | --- |
| `SUCCEEDED` | Evidence confirms the action completed | Return stored result; do not rerun |
| `FAILED_FINAL` | Evidence confirms business rejection or impossibility | Report final error; do not retry |
| `NOT_SENT` | Evidence confirms the request never reached the target system | May retry per retry policy |
| `REJECTED` | Target system confirmed it refused the request | Handle by error code; usually do not retry business errors |
| `UNKNOWN` | Request may have been processed, but the application has not verified | Query status or reconcile; do not send a new operation |
| `IN_PROGRESS` | System is processing or application started an attempt | Wait, poll, or return in-progress status |

Never turn `UNKNOWN` into `FAILED_FINAL` just to simplify the UI. If you do not know whether the action happened, the response must preserve that uncertainty.

### Examples of Different Scenarios

- Validation failed before calling the provider: guaranteed not sent; fix inputs before creating a new operation.
- Provider returned 400 due to invalid amount: request was rejected; fix data or report error, do not retry verbatim.
- Provider returned 429 and API documentation guarantees the request was not processed: may retry after waiting per provider guidance.
- Read timeout after sending the request: outcome may be `UNKNOWN`.
- Provider returned 200, yet the application crashed before persisting the result to the database: subsequent runs must look up or resend with the same idempotency key.

Classification must follow the contracts of your client and target system. Not every 5xx carries the same semantics; some gateways can return an error after downstream already committed.

## 3. Why Blind Retries Cause Business Impact

Suppose a user requests a refund of 500,000 VND. The provider already refunded the amount, but the response was lost. The model receives a "timeout" error and invokes the tool again:

| Call | What the Application Sees | What the Provider May Have Done |
| --- | --- | --- |
| Call 1 | Timeout | Already refunded 500,000 VND |
| Call 2 | Success | May have refunded an additional 500,000 VND |

Potential consequences include:

- Double refunds or duplicate orders.
- Duplicate emails/SMS messages.
- Deducting inventory multiple times.
- Creating two appointments or two support tickets.
- Recording duplicate entries in accounting systems.

The model may re-invoke the same tool with a different tool-call ID, differently formatted arguments, or in a new chat request. A tool-call ID identifies an invocation generated by the model/provider; it does not guarantee two invocations represent the same business intent.

## 4. Distinguish Different Types of IDs

Do not reuse one ID for HTTP requests, tool calls, and business operations:

| ID | Created By | Scope | Purpose |
| --- | --- | --- | --- |
| `requestId` | Application | One API/chat request | Log and trace correlation |
| `toolCallId` | Model/provider | One tool call in a response | Match tool call to tool result in conversation |
| `operationId` | Application | One specific business intent | Identify an action across attempts/retries |
| `attemptId` | Application | One physical send attempt | Track timeouts, latency, and attempt counts |
| `idempotencyKey` | Application | Target system supporting dedup | Tell downstream to recognize the same operation |

Often `operationId` can serve as `idempotencyKey`, yet the two concepts play distinct roles: one is a business identifier inside your system, while the other is a token defined by the provider's API contract.

`operationId` must be created when the application accepts a specific business action, persisted durably, and preserved across every retry or resume. Never generate a new ID inside each callback execution. Never use timestamps, model-supplied UUIDs, or `toolCallId` as the sole idempotency key.

If the user explicitly requests a new action, the application creates a new operation. If simply recovering the same action after a timeout, the application must retrieve the existing operation.

## 5. Idempotency Contract

An idempotency-aware API should behave as follows:

- First time receiving a new key and valid payload: process the operation and store the result bound to the key.
- Receiving the same key and same payload again: return the stored result or current status without repeating side effects.
- Receiving the same key with a different payload: reject due to conflict without overwriting the original request.
- Receiving a different key: treat as a distinct operation per the API contract.

Example:

~~~text
POST /refunds
Idempotency-Key: op-refund-7f31

{
  "orderId": "ORD-100",
  "amount": 500000,
  "currency": "VND"
}
~~~

If the response times out, the retry must use the exact same `op-refund-7f31` key and canonicalized payload. Do not generate `op-refund-8a92` just because the prior request returned no response.

Idempotency must be enforced on the receiving side. Storing a key only inside the application while downstream does not check keys fails to protect against downstream side effects.

### Validating Payload Alongside the Key

Store a fingerprint of the canonicalized payload with the key:

~~~java
String requestHash = requestHasher.sha256(
    tenantId,
    orderId,
    amount,
    currency
);

OperationRecord operation =
    operationStore.getOrCreate(operationId, requestHash);

if (!operation.requestHash().equals(requestHash)) {
    throw new IdempotencyConflictException(operationId);
}
~~~

This code illustrates the contract; `getOrCreate` must be protected by a unique constraint or transaction so two concurrent requests cannot create two operations for the same key. Never embed sensitive data inside the key itself; keys should be opaque identifiers, while fingerprints cover only verification fields.

## 6. Persisting a Durable Operation Ledger

For side-effecting operations, persist an operation record before calling the target system:

| Field | Purpose |
| --- | --- |
| `operation_id` | Unique key of the business intent |
| `tenant_id`, `actor_id` | Authenticated scope and initiator |
| `operation_type` | E.g., `REFUND` or `CREATE_BOOKING` |
| `request_hash` | Detect same key with different payload |
| `status` | `IN_PROGRESS`, `SUCCEEDED`, `FAILED_FINAL`, `UNKNOWN` |
| `provider_reference` | Target-system transaction ID if available |
| `result_payload` | Normalized result replayable on retry |
| `attempt_count` | Actual number of send attempts |
| `created_at`, `updated_at` | Timing and reconciliation tracking |

Basic state machine:

~~~mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: Create operation
    IN_PROGRESS --> SUCCEEDED: Success confirmed
    IN_PROGRESS --> FAILED_FINAL: Terminal failure confirmed
    IN_PROGRESS --> UNKNOWN: Lost response / ambiguous timeout
    UNKNOWN --> RECONCILING: Start reconciliation
    RECONCILING --> SUCCEEDED: Provider confirms processed
    RECONCILING --> FAILED_FINAL: Provider confirms not processed
    RECONCILING --> UNKNOWN: Insufficient data
~~~

Never blindly transition `UNKNOWN` back to `IN_PROGRESS` and send a new request with a different key. If the provider supports idempotency, you can resend the same operation/key per the provider's contract. If not supported, prefer querying by provider reference or merchant reference.

### Storage Constraints

- Place a unique constraint on `operation_id`.
- Persist `request_hash` and reject mismatched payloads for an existing key.
- Update states conditionally so two workers cannot claim the same operation simultaneously.
- Store the provider reference and enough result data to respond after restarts.
- Retain the ledger longer than clients, gateways, or workers may retry.
- Do not delete keys immediately upon success; purging too early lets late retries recreate side effects.

## 7. Executing Tools by `operationId`

Create the operation at the application layer and pass the ID via `ToolContext`. This context is not sent to the model; the model supplies only business arguments such as order ID and amount.

~~~java
Map<String, Object> toolContext = Map.of(
    "tenantId", authenticatedTenant.id(),
    "actorId", authenticatedPrincipal.id(),
    "operationId", operation.id()
);

String answer = chatClient.prompt()
    .user("Request a refund for order ORD-100.")
    .tools(refundTools)
    .toolContext(toolContext)
    .call()
    .content();
~~~

The application must create and persist `operation.id()` before running the tool. When recovering the same action after a timeout or confirmation pause, reload the saved operation ID. Never create a new operation merely because a new chat request arrived.

Tool callback:

~~~java
@Tool(description = "Request a refund for an order.")
public RefundOutcome requestRefund(
        @ToolParam(description = "Order ID") String orderId,
        @ToolParam(description = "Amount to refund") BigDecimal amount,
        ToolContext context) {

    String tenantId = (String) context.getContext().get("tenantId");
    String operationId = (String) context.getContext().get("operationId");

    return refundService.executeOnce(
        tenantId, orderId, amount, operationId);
}
~~~

The service checks the operation ledger before calling the provider:

~~~java
public RefundOutcome executeOnce(
        String tenantId,
        String orderId,
        BigDecimal amount,
        String operationId) {

    OperationClaim claim =
        operationStore.claimOrGet(operationId, tenantId, orderId, amount);
    OperationRecord operation = claim.operation();

    if (operation.isSucceeded()) {
        return operation.savedRefundOutcome();
    }
    if (operation.isInProgress() && !claim.claimedByThisAttempt()) {
        return RefundOutcome.pending(operationId, operation.status());
    }
    if (operation.isUnknown()) {
        return RefundOutcome.unknown(operationId);
    }
    if (operation.isFailedFinal()) {
        return RefundOutcome.failed(operationId);
    }

    try {
        // operationId is sent as the provider's idempotency key.
        ProviderRefund response = paymentProvider.refund(
            orderId, amount, operationId);
        operationStore.markSucceeded(operationId, response.reference(), response);
        return RefundOutcome.succeeded(operationId, response.reference());
    }
    catch (SocketTimeoutException ex) {
        // This is a read timeout after the request was sent; connect timeouts
        // are classified as NOT_SENT by the adapter when known unsent.
        operationStore.markUnknown(operationId);
        return RefundOutcome.unknown(operationId);
    }
}
~~~

This pseudocode focuses on state flow. `OperationClaim` indicates whether the current attempt won execution ownership or merely read an operation already running on another worker. `claimOrGet` atomically creates/claims the operation and saves `IN_PROGRESS` before returning; only the winning attempt calls the provider. In a real implementation, `claimOrGet` must resolve contention via transactions/unique constraints; network calls should stay outside long database transactions; and state updates require compare-and-set or versioning so newer outcomes are never overwritten. If the provider supports idempotency, pass the operation ID as the key per the provider's contract.

## 8. Returning `UNKNOWN` Status to the Model

Do not return a generic message like "Refund failed" when only a timeout occurred. Return a structured result:

~~~java
public record RefundOutcome(
    String operationId,
    String status,
    String message,
    String providerReference
) {
    static RefundOutcome unknown(String operationId) {
        return new RefundOutcome(
            operationId,
            "UNKNOWN",
            "Outcome not yet verified. Check the operation status before requesting a new action.",
            null
        );
    }
}
~~~

The model can explain that the outcome is being verified. However, prompt instructions alone cannot stop the model from calling the write tool again. The application must enforce operation state:

- When an operation is `UNKNOWN` or `IN_PROGRESS`, expose only status-reading tools.
- Write tools inspect the operation ledger and refuse to create another operation for the same open intent.
- If the model requests the action again, the callback returns the current status of the existing operation.
- Allow a new operation only when the user genuinely creates a new intent and the application issues a new operation ID.

Create a read-only status lookup tool:

~~~java
@Tool(description = "Look up the status of an already-created refund request.")
public RefundOutcome getRefundStatus(
        @ToolParam(description = "Application-issued operation ID") String operationId) {
    return refundService.getStatusForCurrentPrincipal(operationId);
}
~~~

The status tool must verify the operation belongs to the right tenant and an authorized principal. Never allow the model to query another user's operation ID.

## 9. When Is Retrying Allowed?

Retrying is a recovery mechanism for transient errors, not a default reaction to every exception.

| Scenario | Retry? | Condition |
| --- | --- | --- |
| DNS/connect failure before request is sent | Possible | Evidence confirms unsent; still obey overall deadline |
| HTTP 429 | Possible | Honor `Retry-After` or provider contract; reuse same operation key |
| HTTP 503 | Possible | Only when provider guarantees request was not applied or API is idempotent |
| Read timeout after sending request | Do not blindly retry | Query status or retry with same idempotency key |
| Connection reset after sending body | Do not blindly retry | Outcome may already be committed |
| Validation/authorization error | No | Fix input or permissions before creating a new operation |
| Provider confirms terminal rejection | No | Return rejection result |
| Operation `UNKNOWN` | Do not send a new operation | Reconcile first; retry with same key if downstream guarantees dedup |

### Bounded Retries

For idempotent operations and transient errors, configure:

- Maximum attempt count.
- Exponential backoff to widen intervals between attempts.
- Jitter so multiple clients do not retry at the exact same instant.
- Overall operation deadline.
- Per-service or per-tenant retry budgets.
- Circuit breakers to stop calling downstream services experiencing prolonged outages.

Illustrative formula:

~~~text
delay(attempt) = random(0, min(maxDelay, baseDelay * 2^attempt))
~~~

Never retry business errors, authentication errors, missing permissions, or invalid payloads. Honor `Retry-After` when sent by the provider. Only one layer should own retry policy for a single call; if gateway, service, tool callback, and agent each retry independently, total execution attempts multiply.

Resilience4j `Retry` supports `maxAttempts`, `waitDuration`, and interval functions. Retry configuration only governs when to try again; it does not make a side-effecting operation idempotent by itself.

## 10. How Does Spring AI Handle Tool Exceptions?

Spring AI wraps tool exceptions in `ToolExecutionException` and delegates to `ToolExecutionExceptionProcessor`.

`DefaultToolExecutionExceptionProcessor` by default:

- Sends the `RuntimeException` message back to the model as a tool result so the model can respond.
- Rethrows checked exceptions and `Error`.

`spring.ai.tools.throw-exception-on-error` defaults to `false`. Set it to `true` to throw tool errors to the caller:

~~~properties
spring.ai.tools.throw-exception-on-error=true
~~~

If a tool throws a `RuntimeException` containing only `"timeout"`, the model may treat it as a failure and call the tool again. For uncertain outcomes, prefer returning a business result with `UNKNOWN` status and the operation ID. If an exception must reach the application, configure an appropriate processor to log/handle it in the caller without leaking internal exception messages to the model.

If implementing `ToolCallback` directly, throw `ToolExecutionException` when the callback genuinely fails per Spring AI's contract. Never turn an ambiguous timeout into a terminal business failure.

## 11. When the Target System Does Not Support Idempotency

Not every API accepts an idempotency key. In that case, the application cannot create provider-side deduplication guarantees solely by storing an internal key.

Options:

1. Pass a unique merchant reference or external reference if the provider allows sending and querying it.
2. After a timeout, call a status/query API to search for the transaction by reference before resending.
3. Reconcile webhooks/events from the provider against the operation ledger.
4. If verification is impossible, keep `UNKNOWN`, halt automatic retries, and route to reconciliation workflows or human operators.

Do not assume the provider has no transaction simply because a status query does not show it immediately; data may be eventually consistent. Use backoff for status queries and a time threshold before escalating to manual review.

## 12. Multiple Business Steps and Compensation

A workflow may involve several side effects:

1. Create order.
2. Capture payment.
3. Schedule delivery.
4. Send confirmation email.

If step 3 times out, do not rerun the entire workflow from step 1. Each step needs its own operation ID, status, and idempotency. Workflow orchestration must know which steps completed, which are running, and which remain undetermined.

For long-running processes, you can use a Saga:

- Each step records its successful outcome.
- If a later step fails permanently, the workflow runs defined compensations.
- A compensation is a new business action that also requires idempotency and state checks.
- If any step is `UNKNOWN`, reconcile before deciding whether to advance or compensate.

Transactional outboxes let you persist database changes and events to publish within the same local transaction. Consumers must still deduplicate events by event ID because message brokers can redeliver. An outbox does not make an external API call atomic with the database; you still need an operation ledger and idempotency at service boundaries.

## 13. Testing Timeouts and Retries

Do not mock only timeout exceptions. Simulate cases where downstream committed yet the response was lost:

| Test Case | What to Verify |
| --- | --- |
| Timeout before sending request | Can retry according to policy |
| Provider commits then closes connection | Operation becomes `UNKNOWN`; no new operation created |
| Retry same key, same payload | Provider or service returns prior result without repeating side effects |
| Same key with different payload | Rejected with idempotency conflict |
| Two concurrent callbacks with same operation ID | Only one attempt claims execution; no duplicate execution |
| Process restarts after provider success | Reconciliation finds provider reference and updates to `SUCCEEDED` |
| Provider does not support idempotency | Timeout leads to status query or manual reconciliation |
| Model re-invokes tool after `UNKNOWN` | Tool only returns existing operation status or blocks |
| Operation already `SUCCEEDED` | Retry returns stored result without calling provider |
| Validation or authorization failure | No retries |
| Retry budget exhausted | Stops retrying and preserves investigable state |
| Multiple layers configured with retries | Verify total attempts do not exceed budget |

With Spring AI, mock `ChatModel` to emit tool calls, use a fake payment provider to control commit timing and timeouts, and assert how many times the provider actually performed side effects. Inspect both the tool result received by the model and the state in the operation ledger.

## 14. Common Design Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Double refund | Generating a new idempotency key after timeout | Reuse the operation ID of the same intent |
| Model repeatedly calls the tool | Returning timeout as a normal failure | Return `UNKNOWN`, provide a status tool, and block new actions |
| Cannot tell which transaction belongs to which request | Logging only `requestId` or `toolCallId` | Store `operationId` and provider reference |
| Same key with mutated payload | Missing request fingerprint | Reject idempotency conflicts |
| Infinite retries | Missing max attempts or deadline | Bounded retries, backoff, and retry budgets |
| Provider succeeded while DB stays `IN_PROGRESS` | Process crashed before saving result | Reconciliation job queries provider |
| Wrapping slow HTTP call in a DB transaction | Holds locks during network wait | Save operation state first, call provider outside transaction, update state afterward |
| Retrying the whole `ChatClient` turn | Repeats tools that already succeeded | Resume from operation state and run only missing steps |
| Running compensation while outcome is `UNKNOWN` | Unclear whether original side effect happened | Reconcile before compensating |

## Hands-On Exercise

An order-support assistant has a `request_refund` tool calling a payment provider. A user requests a 500,000 VND refund for order `ORD-100`. The provider executes the refund, but the response is lost, causing the callback to time out.

Design the following:

1. Server creates and persists `operationId` before the tool runs.
2. `ToolContext` passes `tenantId` and `operationId` to the callback.
3. Operation ledger includes a unique key, request hash, and `IN_PROGRESS`, `SUCCEEDED`, `FAILED_FINAL`, `UNKNOWN` states.
4. Payment provider receives the same idempotency key across every attempt for the same operation.
5. On timeout, the tool returns `UNKNOWN` instead of reporting that the refund failed.
6. Assistant uses `get_refund_status` to check status before requesting a new action.
7. When the provider lacks idempotency/status lookup, design a manual reconciliation workflow.
8. Write tests for provider commit followed by lost response, concurrent retries, key/payload mismatch, process restart, and exhausted retry budget.

Once done, explain why a timeout does not prove an operation failed, why `toolCallId` cannot replace `operationId`, and when retrying with the same idempotency key is safe.

## Key Takeaways

A timeout only indicates the application did not receive a response; it does not prove the side effect did not occur. Distinguish `FAILED_FINAL` from `UNKNOWN`, create operation IDs on the server, and preserve the idempotency key across every attempt of the same intent. Persist operation state durably, query or reconcile when outcomes are unclear, and retry automatically only when the request is guaranteed unsent or downstream honors an idempotency contract. With Spring AI, never let an ambiguous timeout `RuntimeException` act as a prompt cue for the model to call the action again; return a clear business status and keep the application in control of the next step.

## References

- [Spring AI 2.1.0 — Tool Calling / Exception Handling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)
- [AWS Well-Architected — Make mutating operations idempotent](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel04-bp04.html)
- [Amazon EC2 — Ensuring idempotency in API requests](https://docs.aws.amazon.com/ec2/latest/devguide/ec2-api-idempotency.html)
- [AWS Prescriptive Guidance — Retry with backoff](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/retry-backoff.html)
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry)

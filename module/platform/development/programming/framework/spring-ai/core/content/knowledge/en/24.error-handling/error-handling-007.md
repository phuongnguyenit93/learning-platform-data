# Risk of Duplicate Billing and Side Effects When Retrying Tasks

## Learning Objectives

After this lesson, you will be able to:

- Explain why retrying an AI call can incur extra charges even when the application receives no response.
- Distinguish retrying a model request from retrying an entire business workflow.
- Identify operations with side effects such as payments, order creation, sending emails, or writing data.
- Design stable idempotency keys for a single business intent.
- Persist step-by-step state, request IDs, and results to prevent unintended re-execution.
- Combine transactional outbox, inbox/deduplication, and atomic state transitions.
- Handle ambiguous timeouts, bounded retries, and compensation.
- Test scenarios involving lost responses, duplicate messages, and worker restarts.

## Why Can Retries Cause Duplicate Billing?

A model call may be billed by input tokens, output tokens, audio duration, image count, or other provider usage units. When the application sends a request and the connection times out before receiving a response, that does not prove the provider never processed the request.

Example:

1. The application sends a prompt to the provider.
2. The provider receives the request, runs the model, and meters usage.
3. The provider sends the response, but the network drops or the application times out.
4. The application sees only a timeout error.
5. A retry resends the prompt, and the provider performs another generation.

The result can be two billed executions while the application uses only one answer. Because model outputs are non-deterministic, the second call may also return different content from the first.

This is a critical point when using Spring AI: `ChatClient` and `ChatModel` provide the API to call models, but the application must define its own retry policies, idempotency, and business state handling. Never assume a single `.call()` invocation can only be billed once if the application or network layer performs retries.

## Retrying a Request Differs from Retrying a Workflow

An AI workflow can consist of multiple steps:

1. Call a model to classify the request.
2. Look up data or invoke a tool.
3. Call a model to generate a recommendation.
4. Persist results to a database.
5. Send an email or invoke a payment service.

Retrying a model request only repeats one content-generation step. Retrying the entire workflow can repeat every preceding step, including already-succeeded side effects.

| Retry Scope | Example | Risk |
|---|---|---|
| Single read request | Loading metadata or reading data. | May increase load, but usually creates no business side effects. |
| Single model request | Resending the same prompt after a timeout. | May incur extra usage/cost and yield a different answer. |
| Single write step | Creating a record or updating state. | May create duplicate records or overwrite data. |
| Single external side effect | Payment, sending email, creating order. | May execute the action twice. |
| Entire workflow | Re-running from the start after a worker crash. | May repeat both model costs and completed business actions. |

Before adding retries, define the boundary of the retried operation. A retry that is safe at the HTTP layer does not mean the entire business process is safe to re-run.

## Distinguishing Definite Failures from Ambiguous Outcomes

Not every error reveals whether the operation happened or not.

| Scenario | What Can Be Concluded? | Appropriate Action |
|---|---|---|
| Validation fails before sending request | Provider has not received the request if definitely no network call occurred. | Fix input; do not retry as-is. |
| Connection fails before sending request bytes | Likely not processed, depending on transport guarantees. | Classify by transport error; bounded retry if justified. |
| Timeout after sending request | Unknown whether provider processed it. | Mark outcome ambiguous; query by request ID/idempotency if provider supports it. |
| Provider returns an explicit error response | Known that provider responded; meaning depends on error code. | Classify error; do not blindly retry every error. |
| Response succeeded but app crashed before saving | Provider likely billed and generated output; app did not persist result. | Recover via request ID/logs if possible, or record a controlled new call. |
| Database commit succeeded but worker did not ack message | Internal side effect completed; message may be redelivered. | Worker must deduplicate and inspect state before re-executing. |

Timeouts are an ambiguous state. Never interpret "did not receive a response" as "the provider never processed the request." If the provider lacks a lookup or idempotency API for generation, the application may be unable to determine the outcome of a timed-out call.

## A Model Call Is Also a Billable Operation

In many systems, model calls do not update business databases yet still have financial and resource impact. Therefore, record each attempt as a distinct operation.

Information worth storing:

- Business ID of the task or job.
- Unique ID for each model call attempt.
- Selected provider and model.
- Start time, finish time, and outcome status.
- Provider-returned request ID if available.
- Attempt number and retry reason.
- Usage/token metadata and estimated cost if provided by the provider.
- Status: `STARTED`, `SUCCEEDED`, `FAILED`, `UNKNOWN`, or equivalent.

Do not store merely a single retry counter on the job. A separate attempt table distinguishes multiple calls, reconciles usage, and tracks which response was actually used.

Example data model:

```java
public enum AiCallStatus {
    STARTED,
    SUCCEEDED,
    FAILED,
    UNKNOWN
}

public record AiCallAttempt(
    UUID callId,
    UUID jobId,
    int attemptNumber,
    String provider,
    String model,
    AiCallStatus status,
    String providerRequestId,
    Long inputTokens,
    Long outputTokens,
    Instant startedAt,
    Instant finishedAt,
    String failureCode
) {}
```

This is an illustrative DTO. The application can persist it as an entity or dedicated audit table. Never store API keys, auth headers, or full sensitive prompts in the default attempt table.

## What Is Idempotency?

An idempotent operation can be executed multiple times with the same identifier while yielding a business outcome equivalent to executing it once. For example, "set order status to `CONFIRMED`" can be idempotent if implemented via a conditional state update. Conversely, "create a new order" is not idempotent if each call generates a fresh ID.

Idempotency is typically implemented with a stable key representing one business intent. The backend stores the key alongside operation state and result. When receiving the same key again, the system returns the recorded result or an in-progress status instead of re-executing the side effect.

An idempotency key should be:

- Stable across retries of the same intent.
- Distinct between two independent business intents.
- Generated or validated on the backend, scoped to tenant/owner and operation.
- Backed by a unique constraint or atomic mechanism to prevent race conditions.
- Bound to a payload hash to detect key reuse with different payloads.
- Retained for a duration matching the retry and reconciliation window.

Never generate a new key on every retry. If each attempt gets a fresh UUID, the system sees it as a new operation and cannot deduplicate.

## Idempotency for Business Operations

Consider a workflow creating an invoice from AI output. After the model extracts data, the application needs to create an invoice in the accounting system.

It is unsafe if every worker retry calls:

```java
invoiceService.createInvoice(extraction);
```

If the worker crashes after the invoice is created but before the job is marked complete, the next run may create a second invoice.

Instead, derive an operation key from the job and business step:

```java
String operationKey = jobId + ":create-invoice";
invoiceService.createInvoiceIfAbsent(operationKey, extraction);
```

`createInvoiceIfAbsent(...)` is an application-defined API. It must persist the operation key in the same transaction as the invoice record or enforce a unique constraint permitting only one matching outcome. Checking first with `SELECT` followed by `INSERT` without a unique constraint still suffers race conditions when two workers run concurrently.

Example operation table:

```sql
CREATE TABLE business_operation (
    operation_key VARCHAR(200) PRIMARY KEY,
    operation_type VARCHAR(80) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    status VARCHAR(30) NOT NULL,
    result_ref VARCHAR(300),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

When a request arrives with an existing key:

- Same payload hash and completed status: return the saved result.
- Same payload hash and in progress: return an in-progress status or await result.
- Different payload hash: return conflict; do not execute the operation with the same key.
- Previous attempt explicitly failed: permit retries only per defined state rules.

## Idempotency with External Providers

Payment, email, storage, or business APIs may support idempotency keys. When available, pass the exact same key across every retry of the same operation.

Illustrative example:

```java
PaymentResult chargeInvoice(
    Invoice invoice,
    String operationKey
) {
    return paymentClient.charge(
        invoice.amount(),
        invoice.currency(),
        operationKey
    );
}
```

`paymentClient.charge(...)` here represents the payment system's client; method names and how the key is passed depend on the SDK/provider. Check the provider's documentation to determine:

- Which header or field carries the idempotency key.
- How long the provider retains the key.
- How the same key with a different payload is handled.
- How an in-flight request is reported.
- Whether a lookup API exists by key or transaction ID.

Not all providers support idempotency. Never invent an arbitrary header assuming the receiver will deduplicate. If an external service lacks support, the application needs a reconciliation workflow or dedicated risk-mitigation design.

## Can a Model Generation Be Deduplicated?

Do not assume AI providers support idempotency on content-generation endpoints. Many generation endpoints are non-idempotent creation requests; resending the same prompt can trigger a new execution, incur extra charges, and return different output.

If a provider officially documents an idempotency key or request replay feature, follow its exact semantics, scope, and retention window. Otherwise, the application can only manage attempts on its own side and limit retries when outcomes are ambiguous.

Strategies include:

- Avoid automatic retries when a timeout happens after the request may have been sent.
- Use the request ID/provider operation ID for lookups if the API supports it.
- Persist the response immediately upon receipt before running subsequent business steps.
- If calling again is required, record it as a new attempt and accept the potential new cost.
- Consider caching results by business key only when inputs, model, options, prompt version, and data policy align; caching does not replace idempotency for side effects.

Caching helps reuse a saved result, but does not prevent the initial request from being billed once if the response was lost before the cache wrote it.

## Separating Model Generation from Side Effects

A core principle is that the model proposes content or tool calls; the application decides whether to execute side effects.

For instance, a model suggesting a refund does not mean money has been refunded. The backend must:

1. Validate the model result against source data.
2. Verify user authorization.
3. Check transaction state and business eligibility rules.
4. Create an operation record with an idempotency key.
5. Call the payment service using that key if supported by the provider.
6. Persist the result and final status.

Never execute a payment merely because the assistant returned JSON with `"action":"refund"`. Syntactically valid structured output does not replace authorization, validation, or business confirmation.

## Tool Calling and the Risk of Repeated Side Effects

In Spring AI, a model can return tool calls via `AssistantMessage`. A tool call is a request/proposal from the assistant; the application executes the tool. If a workflow retries after a tool has run, side effects may be duplicated.

Example:

```text
Model requests: createOrder(customerId, items)
Application calls OrderService: creates order ORD-1001
Worker crashes before saving the tool result to the job
Worker restarts and model requests createOrder(...) again
Application might create ORD-1002 if not deduplicated
```

Every tool with side effects needs its own operation key, such as `jobId:toolCallId` or a stable business operation ID. Do not rely solely on model-generated `toolCallId` values if a fresh generation can emit a new tool call. The backend must map the call to a stable business operation.

Example:

```java
public OrderResult createOrderTool(CreateOrderCommand command) {
    String operationKey = command.jobId() + ":create-order";

    return orderService.createIfAbsent(
        operationKey,
        command.customerId(),
        command.items()
    );
}
```

`CreateOrderCommand` and `createIfAbsent(...)` are application-defined types. Check permissions, product/quantity validity, and order state before writing. Never let the model choose arbitrary operation keys or grant itself tool permissions.

## Persisting Step-by-Step Workflow State

A long-running job should save checkpoints after every meaningful step. Example:

| Step | Saved State | How Can It Be Re-run? |
|---|---|---|
| Model classification | `classificationCallId`, output reference, status | May need a new model call if output wasn't saved; new call may incur cost. |
| Retrieval | Query version, document IDs, context hash | Usually safe to re-run if data remains consistent; results may shift with index updates. |
| Generation | `generationCallId`, provider request ID, output reference | Not idempotent by default; inspect prior attempts before calling again. |
| Validate | Validation result and rule version | Can re-run on the same output if the validator has no side effects. |
| Create order/payment | Operation key, transaction ID, status | Must deduplicate or query status before retrying. |
| Send notification | Notification key, provider message ID | Use idempotency or deduplication at the notification layer. |

Checkpoints should store enough state to know which steps completed, which remain ambiguous, and which can safely re-run. Never use a single `job.status` field to represent the entire history of side effects.

## Transactional Outbox and Inbox/Deduplication

When an application must write to a database and publish messages, the Transactional Outbox pattern saves business changes and events in the same database transaction. Relays may publish events multiple times; consumers must deduplicate.

A consumer inbox table model:

```sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(200) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
```

Within the message-processing transaction:

1. Attempt to insert `(consumer_name, message_id)`.
2. On unique conflict, the message was already processed; skip the side effect.
3. If insert succeeds, apply business updates and job state changes.
4. Commit the transaction.
5. Acknowledge the message only after the commit succeeds.

The deduplication record and internal side effect must live in the same transaction to avoid marking a message processed without committing business updates, or vice versa. For side effects outside the database transaction, rely on target-service idempotency or a reconciliation/compensation process.

## Timeouts and Ambiguous Payment Outcomes

Payments provide a critical example:

1. Backend sends a charge request to the payment gateway.
2. Payment gateway processes and charges the card.
3. Response is lost on the network.
4. Backend receives a timeout.

Never send a new charge with a different key simply because the first request timed out. First, query the transaction by idempotency key or merchant reference if supported by the provider. If no lookup API exists, transition state to `UNKNOWN`/`RECONCILIATION_REQUIRED` and await reconciliation or manual handling per procedure.

For financial operations, `UNKNOWN` means something fundamentally different from `FAILED`. Use `FAILED` only when the system has evidence the operation did not succeed. A timeout is insufficient evidence to assert a transaction failed.

A state machine for a payment operation might look like:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> SUCCEEDED
    PENDING --> FAILED
    PENDING --> UNKNOWN
    UNKNOWN --> SUCCEEDED: reconciliation confirms charged
    UNKNOWN --> FAILED: reconciliation confirms not charged
    UNKNOWN --> REFUND_PENDING: refund/reversal required
    REFUND_PENDING --> REFUNDED
```

Exact state names depend on your domain, but keep the distinction between confirmed outcomes and ambiguous outcomes.

## Compensation When Rollback Is Impossible

In distributed workflows, a step already completed on an external system typically cannot be rolled back via the application's database transaction. Instead, a compensating action may be needed.

Examples:

- Order created, but inventory reservation failed: cancel the order or flag it for handling.
- Booking reserved, but payment failed: release the reservation per policy.
- Email sent that cannot be recalled: send a follow-up correction if necessary.
- Charge succeeded, but downstream workflow failed: create a dedicated refund operation per approved procedures.

Compensation does not mean erasing traces of the original action. Persist both the original operation and the compensating operation, linking them by ID, status, and reason. Compensating actions can also fail or time out, so they too require idempotency and reconciliation.

## Controlled Retry Policy

Before retrying, answer:

1. Was the request already sent to the provider or target system?
2. If sent, is there a request ID or idempotency key to look it up?
3. Does the operation have side effects, or is it read/compute only?
4. If re-run, could it incur extra cost or create duplicate data?
5. Can current state be checked before re-executing?
6. Is there enough deadline and budget remaining to retry?
7. If the outcome remains unclear, can it transition to a pending-reconciliation state?

Reference decision table:

| Operation Type | Auto-Retry? | Conditions |
|---|---|---|
| Internal data read | Usually yes | Finite timeout; data and permissions remain valid. |
| Model generation | Conditionally | Classify error; accept new cost or use provider idempotency/lookup when available. |
| Internal database write | Conditionally | Unique key, transaction, and idempotent state checks. |
| Charge/refund | Only with safeguards | Same idempotency key or verified state before resending. |
| Send email/SMS | Conditionally | Provider supports deduplication or system maintains a notification operation record. |
| Side-effect tool call | Do not blind-retry | Check operation key and tool state first. |

Retries should enforce max attempts, exponential backoff, jitter, per-attempt timeouts, and an overall deadline. Never use infinite retries to mask configuration or business errors.

## Orchestration Service Example with Operation Records

Abbreviated example for a model generation step:

```java
public AiResult generateOnce(UUID jobId, String prompt) {
    AiCallAttempt attempt = aiCallRepository.createStartedAttempt(
        jobId,
        "primary-provider",
        "configured-model"
    );

    try {
        ChatResponse response = chatClient.prompt()
            .user(prompt)
            .call()
            .chatResponse();

        String text = response.getResult().getOutput().getText();
        String resultRef = resultStore.save(jobId, attempt.callId(), text);

        aiCallRepository.markSucceeded(
            attempt.callId(),
            response.getMetadata().getId(),
            response.getMetadata().getUsage(),
            resultRef
        );

        return new AiResult(resultRef, text);
    } catch (RuntimeException ex) {
        if (isAmbiguousProviderOutcome(ex)) {
            aiCallRepository.markUnknown(attempt.callId(), classify(ex));
            throw new AiCallOutcomeUnknownException(attempt.callId(), ex);
        }
        aiCallRepository.markFailed(attempt.callId(), classify(ex));
        throw ex;
    }
}
```

This is an illustrative skeleton. `createStartedAttempt`, `resultStore`, `markSucceeded`, `markUnknown`, `classify`, and `isAmbiguousProviderOutcome` are application abstractions. Real exceptions thrown by Spring AI/providers may be wrapped in outer exceptions; classify across the adapter's exception chain. If a timeout occurs after the provider already processed the call, the `UNKNOWN` state accurately reflects that uncertainty.

In particular, save the response and metadata as early as possible upon receipt. If saving the result to the database fails after the provider returned success, log the persistence failure and avoid automatically re-calling the model without inspecting the prior attempt.

## Save Results Before Executing Side Effects

A workflow should separate phases:

```mermaid
flowchart TD
    A[Job receives request] --> B[Create model attempt]
    B --> C[Call ChatClient]
    C --> D{Has response?}
    D -- Timeout / unclear --> E[Mark UNKNOWN and reconcile]
    D -- Yes --> F[Save response and usage]
    F --> G[Validate output]
    G --> H{Valid and permitted?}
    H -- No --> I[REVIEW / FAILED]
    H -- Yes --> J[Create business operation key]
    J --> K[Execute side effect idempotently]
    K --> L[Save operation result]
    L --> M[Complete job]
```

Never invoke a tool or side effect before saving enough state to recover. If a workflow calls the model multiple times, each call should have its own attempt ID linked to the job and processing step.

## Reconciling and Resolving UNKNOWN States

An unresolved state requires a resolution workflow:

- Query the provider via request ID, idempotency key, or merchant reference if available.
- Cross-check the operation against ledger or source-system data.
- Record the reconciliation outcome and evidence.
- Transition to `SUCCEEDED`, `FAILED`, or an appropriate compensation state.
- Permit resending only after confirming the prior attempt did not execute, or using the same idempotency key per provider semantics.

Reconciliation may run on an automated schedule or require human review. Never delete `UNKNOWN` attempts just to tidy up state; that data is essential to explain costs and side effects.

## Observing Costs and Side Effects

Track separately:

- Model calls per job and per step.
- Attempt timeouts, explicit failures, and unknown outcomes.
- Input/output tokens, audio duration, or image counts if supplied by the provider.
- Estimated cost per provider/model.
- Rate of model calls repeated due to retries.
- Count of deduplicated business operations.
- Count and age of transactions in `UNKNOWN` state.
- Compensation counts and success rates.
- Count of duplicate messages dropped by the inbox.

Attach `jobId`, `callId`, `operationKey`, provider request ID, and trace ID for traceability. Never log API keys, payment details, sensitive prompts, or full payloads by default.

Set alerts when:

- Model calls per job exceed expected thresholds.
- Cost per tenant spikes abnormally.
- Many operations linger in `UNKNOWN`.
- Deduplicated side effects spike suddenly.
- Retry rates or provider timeouts increase.
- Compensations fail or remain unhandled.

## Testing Retries and Idempotency

Unit tests should simulate more than simple errors:

1. Provider timeout before request is sent.
2. Provider finishes processing, but response is lost.
3. Provider returns an explicit error classified as retryable.
4. Provider returns an authentication or bad-input error and does not retry.
5. Same model call attempt reprocessed due to worker restart.
6. Same idempotency key and payload return saved result.
7. Same idempotency key with different payload is rejected.
8. Two workers concurrently execute the same operation key; only one side effect succeeds.
9. Message broker redelivers an already-processed message; inbox drops the duplicate.
10. Side effect succeeded, but job hadn't updated yet; re-run fetches existing result.
11. Payment timeout produces `UNKNOWN`, does not auto-charge with a fresh key.
12. Compensation is created and executed idempotently.
13. Model emits the same tool call across two generations; backend does not create two orders.
14. Retried model call records an extra attempt and expected usage/cost.

Integration tests should use a fake provider or HTTP stub to precisely control timeout timing, lost responses, and processed requests. Do not rely on random network faults to test idempotency.

Against real providers, run tests with capped quotas and non-sensitive data. Verify idempotency semantics from provider documentation; never infer them solely from identical request bodies.

## Common Pitfalls

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Duplicate invoices or orders created | Worker re-runs after side effect without an operation key. | Use unique keys and idempotent transactions. |
| AI costs exceed saved answers | Retrying after timeouts while the provider already processed calls. | Log attempts, classify `UNKNOWN`, look up when supported, and curb blind retries. |
| Two workers execute the same action | Non-atomic claim/deduplication. | Unique constraints, conditional updates, or inbox pattern. |
| Payment charged twice | Retrying with a new key after timeout. | Reuse the same idempotency key and reconcile transactions. |
| Email sent twice | Worker retries after provider accepted the email. | Use notification keys or check message IDs. |
| Full workflow retry repeats tools | Missing checkpoints and operation status tracking. | Separate steps, persist results, and check tool state. |
| Unclear whether request succeeded | Timeouts immediately marked as `FAILED`. | Use `UNKNOWN` state and reconciliation workflows. |
| Compensation duplicates or fails | Compensation lacks its own idempotency. | Create dedicated operation keys and audit trails for compensations. |

## Pre-Retry Checklist

- [ ] Clearly identified exactly which operation will be retried.
- [ ] Distinguished definite failures from ambiguous outcomes.
- [ ] Confirmed whether the model/provider supports idempotency or request lookup.
- [ ] Recorded attempt ID, provider request ID, model, and usage.
- [ ] Never generated a fresh idempotency key for a retry of the same intent.
- [ ] Side effects have operation keys and unique constraints/deduplication.
- [ ] Workers claim jobs atomically and tolerate duplicate messages.
- [ ] Saved checkpoints and results before proceeding to the next side effect.
- [ ] Implemented `UNKNOWN` state and reconciliation workflow.
- [ ] Retries have attempt caps, backoff, jitter, timeouts, and an overall deadline.
- [ ] Tool calls cannot self-authorize and cannot repeat side effects.
- [ ] Compensations have dedicated state, idempotency, and auditing.
- [ ] Tests cover lost responses, worker restarts, and concurrent workers.

## Key Takeaways

- Retrying a model call can incur additional costs; a timeout does not prove the provider never processed the request.
- Retrying a single request differs from retrying an entire workflow; retrying a workflow can repeat tools and side effects.
- `ChatClient`/`ChatModel` do not automatically guarantee end-to-end idempotency across all providers.
- Use stable idempotency keys per business intent, bound to tenant, operation, and payload hash.
- The receiving service must genuinely support idempotency; a custom header guarantees nothing if the receiver ignores it.
- Persist model call attempts, request IDs, usage, and statuses; use `UNKNOWN` when outcomes cannot be verified.
- Decouple model generation from authorization and side-effect execution; tool calls are merely model proposals.
- Use outbox/inbox, atomic claims, checkpoints, and unique constraints to tolerate duplicate messages.
- Payments and critical side effects require lookup/reconciliation before resending; compensations must also be idempotent.

# Managing Database Transaction Boundaries When Calling AI Services

When a business flow both updates a database and calls an AI chat model/provider, those two operations belong to independent systems. Spring's transaction manager coordinates the database resources configured in your application; it cannot roll back a request already received and processed by an AI provider. Therefore, never hold a database transaction open for the entire duration of an AI call. A safer design splits the workflow into short transactions: prepare and record the work, call the AI outside any transaction, and then open another transaction to persist the validated result.

This boundary is especially important because AI calls rely on the network, exhibit unpredictable latency, may time out after the provider already processed the request, may be retried, and typically incur cost. A long transaction holds database connections and locks while doing no database work, exhausting the connection pool and raising the risk of deadlocks or timeouts. Conversely, splitting steps without designing state, idempotency, and recovery can lead to missing results or unintended duplicate model calls.

## 1. Why Should You Not Hold a Transaction Across an AI Call?

Database transactions group related reads and writes into a single commit or rollback unit—for example, updating an order status and writing an order history entry together. A request to an AI provider, however, is a network call outside the database transaction manager.

A problematic flow:

    @Transactional
    public Summary summarizeAndSave(Long documentId) {
        Document document = repository.findById(documentId).orElseThrow();
        String summary = chatClient.prompt()
                .user(document.getText())
                .call()
                .content();
        document.setSummary(summary);
        return repository.save(document);
    }

In this example, the transaction opens before querying the document and ends only after the model replies. If the provider takes 20 seconds, a database connection may be held that entire time even though no database write is happening. Under concurrent traffic, the connection pool is quickly exhausted.

Key risks:

- Holding a database connection and transaction context while waiting on the network.
- Holding row locks or other locks longer than necessary.
- Increasing the likelihood of transaction timeouts, deadlocks, and contention.
- Degrading throughput for unrelated database requests.
- Creating a false impression that a database rollback undoes the AI request.
- Complicating retries because you cannot tell whether the provider processed the request before the client timed out.

Keep transactions open only for brief, genuinely atomic database operations. Invoke the provider outside those transactions.

## 2. Database Transactions Do Not Span Provider Requests

A JDBC/JPA transaction manager coordinates transactions only on its connected database. It does not enlist an external AI service in the transaction. If the database rolls back after the provider generated an answer, the provider does not automatically delete the result, refund tokens, or reverse charges.

Example sequence:

1. The application opens a transaction.
2. The application reads data and calls the provider.
3. The provider finishes generating content.
4. The application encounters an error while writing to the database.
5. The database rolls back.

The AI output was still generated on the provider side even though the database could not save it. This creates inconsistency between the two systems. No `@Transactional` annotation turns a database and an AI provider into a single atomic distributed transaction.

Therefore, design workflows with explicit state and recovery. Treat an AI call as an external side effect that can finish independently, time out, leave an uncertain outcome on disconnect, and incur cost.

## 3. Splitting Workflows into Short Transactions

A common pattern has three phases:

1. **Prepare/claim:** open a short transaction to validate data, record the AI request or claim the job, save an input snapshot/version, and transition status to `PENDING`/`RUNNING`. Commit the transaction.
2. **Call AI:** invoke `ChatClient` or `ChatModel` outside any database transaction. Do not hold database connections or locks while waiting on the provider.
3. **Finalize:** after receiving and validating output, open a new transaction to save the result and required metadata and transition status to `COMPLETED`. On failure, open a separate transaction to record `FAILED` or `RETRY_WAIT`.

    Transaction A:
      - check record and permissions
      - create AI job / attempt
      - save input reference and version
      - commit

    Outside any database transaction:
      - call AI provider
      - receive ChatResponse
      - parse and validate output

    Transaction B:
      - verify job/lease/version
      - save result
      - update status
      - commit

If the model call fails, do not hold Transaction A open just to roll it back after a long wait. Record the failure status or retry schedule in a separate short transaction. This keeps every phase explicit and recoverable across restarts.

## 4. Defining States for an AI Operation

For long-running or retryable tasks, maintain an operation/job record instead of relying on a single synchronous method call. Example states:

| Status | Meaning |
|---|---|
| `PENDING` | Request recorded and waiting for a worker |
| `RUNNING` | Claimed by a worker and actively executing |
| `SUCCEEDED` | Output validated and saved successfully |
| `RETRY_WAIT` | Encountered a transient error; waiting for retry time |
| `FAILED` | Terminal failure or retry attempts exhausted |
| `REVIEW_REQUIRED` | Output requires human confirmation before use |
| `CANCELLED` | Request cancelled before completion |

An operation record can store:

- `operationId` and task type.
- Entity ID, tenant ID, and requesting actor.
- Input reference, input version, or hash.
- Target model/provider and prompt version.
- Status, attempt count, `nextAttemptAt`.
- Lease owner/token and lease expiration when using workers.
- Provider request ID if returned.
- Output reference, sanitized metadata, and error code.
- `createdAt`, `startedAt`, `completedAt`, and `updatedAt`.

You do not need to store full prompts or sensitive data inside the operation table. You can store a reference to an access-controlled input record instead.

## 5. Service Example with Transactions on Both Sides of the AI Call

Separate database operations and AI calls into distinct beans/services so transaction boundaries are obvious. Illustrative example:

    @Service
    class AiSummaryOrchestrator {
        private final SummaryPreparationService preparation;
        private final SummaryAiClient aiClient;
        private final SummaryFinalizationService finalization;

        AiSummaryOrchestrator(
                SummaryPreparationService preparation,
                SummaryAiClient aiClient,
                SummaryFinalizationService finalization) {
            this.preparation = preparation;
            this.aiClient = aiClient;
            this.finalization = finalization;
        }

        SummaryResult execute(Long documentId) {
            PreparedSummary request = preparation.prepare(documentId);

            String output = aiClient.summarize(request.text());
            validateOutput(output);

            return finalization.complete(request.operationId(), output);
        }

        private void validateOutput(String output) {
            if (output == null || output.isBlank()) {
                throw new IllegalStateException("AI returned empty content");
            }
        }
    }

    @Service
    class SummaryPreparationService {
        private final DocumentRepository documents;
        private final AiOperationRepository operations;

        @Transactional
        PreparedSummary prepare(Long documentId) {
            Document document = documents.findById(documentId)
                    .orElseThrow();
            // Check document permissions, status, and version.
            AiOperation operation = operations.createPending(
                    document.getId(), document.getVersion());
            return new PreparedSummary(
                    operation.getId(), document.getText(), document.getVersion());
        }
    }

    @Service
    class SummaryAiClient {
        private final ChatClient chatClient;

        SummaryAiClient(ChatClient chatClient) {
            this.chatClient = chatClient;
        }

        String summarize(String text) {
            return chatClient.prompt()
                    .system("Summarize the document accurately without adding unstated facts.")
                    .user(text)
                    .call()
                    .content();
        }
    }

    @Service
    class SummaryFinalizationService {
        private final AiOperationRepository operations;
        private final DocumentSummaryRepository summaries;

        @Transactional
        SummaryResult complete(Long operationId, String output) {
            AiOperation operation = operations.findByIdForUpdate(operationId)
                    .orElseThrow();
            // Check status, version, and completion permissions.
            Summary summary = summaries.save(
                    new Summary(operation.getDocumentId(), output));
            operation.markSucceeded(summary.getId());
            return new SummaryResult(summary.getId(), output);
        }
    }

`PreparedSummary`, `SummaryResult`, `AiOperation`, and the repositories are application-defined types. The core point is that `prepare()` and `complete()` each run in their own transactions, while `summarize()` calls the provider without an enclosing database transaction. Add dedicated error handling and failure status updates in production code.

## 6. Watch Out for Spring `@Transactional` Proxies

Spring typically applies transactions through proxies. Calling a method from another bean routes through the proxy and activates the `@Transactional` boundary. If a method in the same class calls another `@Transactional` method on `this` (self-invocation), that internal call usually bypasses the proxy and the transaction annotation may not take effect as expected.

Misleading example:

    @Service
    class AiService {
        public void execute() {
            prepare(); // internal call within the same instance
            callModel();
            complete(); // internal call within the same instance
        }

        @Transactional
        public void prepare() { ... }

        @Transactional
        public void complete() { ... }
    }

Do not rely on this pattern to create two independent transactions. Place transactional phases in separate beans or use `TransactionTemplate` for explicit boundaries. Remember also that transaction propagation and rollback rules affect behavior; verify your application's transaction manager configuration.

## 7. Using `TransactionTemplate` for Explicit Boundaries

When you want direct control over transaction boundaries inside an orchestrator, `TransactionTemplate` makes them explicit. Example:

    @Service
    class AiOperationService {
        private final TransactionTemplate transactionTemplate;
        private final ChatClient chatClient;
        private final AiOperationRepository operations;

        String execute(Long operationId, String input) {
            transactionTemplate.execute(status -> {
                operations.markRunning(operationId);
                return null;
            });

            // The transaction above finished before calling the provider.
            String output = chatClient.prompt()
                    .user(input)
                    .call()
                    .content();

            transactionTemplate.execute(status -> {
                operations.storeOutputAndComplete(operationId, output);
                return null;
            });
            return output;
        }
    }

This is a simplified example: check state, validate output, handle exceptions, and ensure updates apply to the intended operation. `TransactionTemplate` uses the configured transaction manager; each `execute` call creates a transaction boundary per the template's default propagation. Never call the model inside an `execute()` callback.

## 8. Why Do Timeouts Create Unknown Outcomes?

A client-side timeout does not prove the provider never processed the request. Several scenarios are possible:

- The request never left the application.
- The request reached the provider, which had not started processing yet.
- The connection dropped while the provider was processing.
- The provider finished and generated output, but the response was lost in transit.
- The application received the response but crashed before persisting the output.

In the latter cases, retrying can call the model again, generate another output, and incur a second charge. With non-deterministic models, the second output may also differ from the first.

Distinguish among:

- **Known failure:** confirmed that the request was never sent or was rejected before processing.
- **Retryable failure:** transient failure eligible for retry per provider contract.
- **Unknown outcome:** uncertain whether the provider finished processing.

For unknown outcomes, do not retry blindly. Record an appropriate status, query by provider request ID if available, check endpoint idempotency support, and follow a recovery policy.

## 9. Idempotency and Preventing Duplicate Results

Idempotency lets you recognize repeated submissions of the same business request. You can use:

- Client-generated or backend-issued idempotency keys.
- Unique constraints on entity ID, task type, and input version.
- One operation record per logical request.
- Separate attempt records for each provider call.
- Persisting output before returning success to the client.
- Checking whether the operation already reached `SUCCEEDED` before re-running.

For example, a key can be derived from `documentId`, version, task type, and prompt version. Do not hash raw input text alone if two different users have different permissions and contexts.

Database-level idempotency does not guarantee the provider generates output only once. If the provider supports an idempotency key on generation APIs, pass it per contract. Otherwise, the application can minimize duplicates via operation state, storing request IDs, and controlling retries, but it cannot promise strict exactly-once external generation.

## 10. Recording Separate Attempts for Traceability

A single operation can have multiple attempts. Keeping a separate attempt table clarifies what happened:

| Attempt Field | Meaning |
|---|---|
| `attemptId` | Unique call identifier |
| `operationId` | Parent operation |
| `attemptNumber` | Sequential attempt number |
| `provider/model` | Backend invoked |
| `startedAt/finishedAt` | Processing timestamps |
| `providerRequestId` | ID returned by provider if available |
| `outcome` | `SUCCESS`, `ERROR`, or `UNKNOWN` |
| `errorCode` | Standardized error code |
| `usage/cost` | Metadata if returned by provider |

Do not store secrets, raw exceptions, or full sensitive content in attempt logs. Store large outputs in separate storage and reference them. Attempt history helps distinguish one retried operation from multiple distinct business operations.

## 11. Updating Failure Status with Short Transactions

When a provider call fails, update the operation in a short transaction:

    @Transactional
    public void markRetryWait(Long operationId, String errorCode,
                              Instant nextAttemptAt) {
        AiOperation operation = repository.findByIdForUpdate(operationId)
                .orElseThrow();
        operation.scheduleRetry(errorCode, nextAttemptAt);
    }

If the error is non-retryable or attempts are exhausted, transition to `FAILED`. If output may require human verification, transition to `REVIEW_REQUIRED`. Never leave an operation stuck in `RUNNING` forever when a worker dies; use leases/heartbeats and a recovery process to detect expired operations.

Never write raw exception messages into `errorCode`. Standardize codes into categories such as `PROVIDER_TIMEOUT`, `RATE_LIMITED`, `INVALID_REQUEST`, `OUTPUT_INVALID`, or `STORAGE_FAILURE`; record sanitized details in access-controlled logs.

## 12. Using Transactional Outbox When Enqueuing Jobs

A common bug is inserting a job into the database and publishing a message to a broker in two separate actions. If the database commits but publishing fails, no worker receives the job. If publishing succeeds but the database rolls back, a worker receives a message referencing a nonexistent job.

The Transactional Outbox pattern closes this gap by writing the business/job record and an outbox event in the same database transaction. A separate publisher reads committed outbox rows, sends messages to the broker, and marks events as sent. Consumers must remain idempotent because messages may be redelivered.

    Transaction:
      - insert ai_operation
      - insert outbox_event
      - commit

    Publisher:
      - read unsent outbox rows
      - publish message
      - mark as sent

An outbox guarantees the event is recorded atomically with internal data. It does not create a distributed transaction with the AI provider. Workers still call the provider outside any transaction and must manage timeouts, retries, and idempotency independently.

## 13. Using `@TransactionalEventListener(AFTER_COMMIT)`

For simpler tasks within the same application, you can publish an application event inside a transaction and listen after commit:

    @Component
    class AiRequestListener {
        private final AiJobService jobService;

        AiRequestListener(AiJobService jobService) {
            this.jobService = jobService;
        }

        @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
        public void onDocumentApproved(DocumentApproved event) {
            jobService.enqueue(event.documentId());
        }
    }

An `AFTER_COMMIT` listener runs only after the transaction commits, avoiding AI calls for uncommitted data. However, if the process crashes after commit but before the listener completes, the in-memory event can be lost. When durability is required, use an outbox or durable messaging rather than relying solely on application events.

## 14. Do Not Hold Transactions Open During Streaming Responses

With streaming, connections can last a long time and chunk counts are unknown upfront. Never open a database transaction before starting a stream and hold it until the `Flux` completes. That holds connections and locks open for the entire time the user receives content.

How to structure streaming safely:

- Create and commit the operation record before starting the stream.
- Receive chunks and forward them to the client without an open database transaction.
- If chunks must be persisted, write in batches or bounded buffers using short transactions.
- When the stream completes, open a transaction to save final status and metadata.
- If the stream fails or is cancelled, record `PARTIAL`/`FAILED`/`CANCELLED` per policy.

Do not assume client cancellation guarantees the provider stopped generating. Check adapter and provider cancellation support. If partial output is persisted, mark it clearly as incomplete so it is never treated as a successful result.

## 15. Transaction Propagation and `@Async`

Key points to remember:

- `REQUIRED` joins an existing transaction if present, or creates a new one otherwise.
- `REQUIRES_NEW` suspends the current transaction and starts an independent one. It does not solve an outer transaction holding a connection open during an AI call.
- Throwing a runtime exception triggers rollback by default; checked exceptions may require `rollbackFor` depending on configuration.
- `@Async` executes work on another thread. A transaction bound to the caller thread does not automatically propagate to the worker thread.
- Calling a `@Transactional` method via self-invocation typically bypasses the proxy.

Do not use `REQUIRES_NEW` as a band-aid for a method holding a transaction open across a provider call. Move the AI call outside any long transaction first. Use `@Async` or an executor to move work to the background, while persisting state and handling failures in the worker; never rely on a background thread as a durability mechanism.

## 16. Optimistic Locking and Avoiding Overwriting Newer Data

While the model processes a request, the source record may be modified by a user or another process. If AI output generated from an older version overwrites newer data, updates can be lost.

Protections:

- Store the source version on the operation when preparing the request.
- During finalization, compare the current version against the version used to build the prompt.
- Use `@Version`/optimistic locking where entities support it.
- If the version changed, mark `STALE_INPUT` or request a rerun per policy.
- Do not overwrite the source record if it is no longer valid; store the output as a separate artifact awaiting review if appropriate.

AI output reflects a point-in-time snapshot of its input. Maintain links between output, source version, prompt version, and model version for traceability.

## 17. Combining Transactions with Output Validation and Moderation

Do not immediately commit model output as confirmed business data upon receipt. Before finalizing:

1. Verify the response contains valid content/generation.
2. Parse structured output if required by the task.
3. Validate schema, required fields, and value ranges.
4. Moderate the output if required by policy.
5. Check business rules and authorization for side effects.
6. Route to `REVIEW_REQUIRED` if evidence is insufficient.
7. Commit only accepted results.

Validation steps can run outside database transactions if they do not require locks. Keep the final transaction short: verify required state/version checks, save the output, and update status.

If moderation or validation services are themselves external calls, do not stretch a database transaction to wait on them. Manage them as workflow steps and record states accordingly.

## 18. Security and Access Control Across Two Transaction Phases

Check permissions at every relevant point:

- Before creating the operation: is the requester allowed to start the task on this data?
- When the worker runs: does the data still belong to the permitted tenant/owner?
- During finalization: is the operation still valid and does the worker hold the right lease/version?
- When reading output: is the current user allowed to view the result?

Never use a broad service account to bypass tenant checks. If permissions are revoked after enqueueing, policy must specify whether the job continues, stops, or requires review. Never send data to a provider if data policy forbids it.

Do not store API keys, access tokens, or unnecessary personal data in operation/attempt tables. Logs should hold only IDs, statuses, provider/model, and sanitized error codes. Protect prompts and outputs at the same sensitivity level as the source data.

## 19. Testing Transaction Boundaries

Tests should verify not only final results, but also that transactions finish before the AI call begins:

1. **Prepare test:** the operation and input snapshot commit before the service calls the provider.
2. **No-long-transaction test:** while a fake `ChatClient` is waiting, no database transaction is active for the orchestration flow.
3. **Finalize test:** valid output is saved along with `SUCCEEDED` status in a single transaction.
4. **Provider failure test:** provider errors record `RETRY_WAIT`/`FAILED` without holding open the preparation transaction.
5. **DB failure after AI test:** simulate a database error saving output after the provider returned; verify the operation is recoverable without assuming provider rollback.
6. **Timeout/unknown outcome test:** verify the attempt is recorded as `UNKNOWN` when provider completion is uncertain.
7. **Idempotency test:** duplicate keys do not create duplicate operations or business results.
8. **Version conflict test:** if the source changes while the model runs, stale output does not overwrite newer data.
9. **Outbox test:** job and event commit together; publisher retries do not cause consumers to duplicate side effects.
10. **Streaming test:** completion/error/cancellation updates status without keeping a transaction open throughout the stream.

Use test transaction managers, spies, fake `ChatClient` implementations, or synchronization callbacks to assert ordering. Integration tests against a real database verify locks, isolation, optimistic locking, and outboxes. Unit tests do not need a real provider.

## 20. Observability and Operations

Track the following metrics:

- Duration of prepare and finalize transactions.
- Provider wait latency separately.
- Counts of `PENDING`, `RUNNING`, `RETRY_WAIT`, `FAILED`, and overdue operations.
- Lease age and reclaim counts.
- Connection pool usage, transaction timeouts, and lock wait times.
- Provider latency, timeouts, rate limits, and usage/cost if available.
- Unknown outcome rate and attempts per operation.
- Source version conflicts and outputs routed to review.

Separate database transaction metrics from provider call metrics. Measuring only total method duration hides whether bottlenecks sit in the database or the provider. Avoid logging sensitive prompts/outputs; use correlation/operation IDs with explicit retention policies.

## 21. Hands-On Exercise: Document Summarization with Short Transactions

Build a document summarization task:

1. Create `ai_operation` and `ai_attempt` tables with status, input version, attempt count, and error code.
2. Build `PreparationService` using `@Transactional` to verify permissions, snapshot the document, and insert a `PENDING` operation.
3. Build `AiSummaryClient` solely responsible for calling `ChatClient`, with no database transaction.
4. Build `FinalizationService` using `@Transactional` to check operation/version, save the summary, and mark `SUCCEEDED`.
5. On provider timeout, record the attempt as `UNKNOWN` or `RETRY_WAIT` per policy; never assume the request went unprocessed.
6. Add an idempotency key so resubmitted requests do not create duplicate operations.
7. Add worker leases/recovery so overdue `RUNNING` operations can be investigated or reclaimed.
8. Simulate a database failure after AI output arrives and design a recovery flow.
9. Modify the document while the model is running; verify optimistic locking prevents stale output from overwriting updates.
10. Write tests proving prepare/finalize transactions are short and never wrap the provider call.

The exercise is complete when AI calls run outside database transactions, operations are traceable across every state, retries avoid unintended duplicate side effects, and cross-system failures follow a clear recovery strategy.

## 22. Self-Assessment Checklist

- [ ] I understand that database transactions cannot span or roll back requests sent to an AI provider.
- [ ] I do not hold transactions, connections, or locks open while waiting for a model.
- [ ] I split flows into prepare, external AI call, and finalize phases.
- [ ] I persist operation/job state and attempt records for recovery.
- [ ] I understand that timeouts can produce unknown outcomes.
- [ ] I use idempotency keys without promising exactly-once execution unless supported by the provider.
- [ ] I update error states using short transactions.
- [ ] I understand `@Transactional` proxy/self-invocation behavior and the limits of `@Async`.
- [ ] I use an outbox or durable messaging when post-commit enqueueing must be guaranteed.
- [ ] I verify the source version before persisting outputs.
- [ ] I do not hold transactions open across streaming responses.
- [ ] I run authorization, validation, and moderation before finalizing.
- [ ] I have tests covering provider timeouts, DB failures after AI calls, retries, concurrency, and version conflicts.
- [ ] I monitor transaction duration, provider latency, connection pools, and operation backlogs separately.

After completing this checklist, you can integrate Spring AI into database-backed business workflows while keeping transactions short, respecting boundaries between internal systems and external providers, and building operable retry, idempotency, and recovery mechanisms.

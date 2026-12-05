# Permission Errors, Timeouts, and Executed Actions Whose Responses Were Lost

In Spring AI tool calling, a model can request a tool to look up an account, create an order, or issue a refund. `ToolCallingManager` executes `ToolCallback`, the application invokes the business service, and returns the result to the model. A failure at any hop can make the final response misrepresent what actually happened.

The three most easily confused cases are **insufficient permissions**, **timeouts**, and **actions that already ran whose responses were lost**. Insufficient permissions must be denied, even when the model generates valid arguments. A timeout means only that one party did not receive a result in time—it **does not prove the operation did not run**. If a transaction committed yet the response went missing, an uncontrolled retry can trigger a duplicate side effect against the user's intent.

In the **SPRING_AI_TOOL_CALLING** module, the model only **proposes** tools and parameters; the application decides whether the tool may run, verifies identity/permissions, executes, observes, handles errors, and tests. This lesson builds on Spring AI **2.1.0** features such as `@Tool`, `ToolCallback`, `ToolContext`, `ToolCallingAdvisor`, `ToolCallingManager`, `ToolExecutionExceptionProcessor`, and `ToolCallConfirmation` to establish a diagnostic workflow that avoids false answers or duplicate execution.

After this lesson, you will be able to:

- Classify failures across authentication, authorization, validation, model, tool, downstream, or lost response.
- Separate `DENIED`, `TIMED_OUT`, `FAILED`, `SUCCEEDED`, and `UNKNOWN` by **business outcome**.
- Carry trusted identity in `ToolContext` and enforce per-resource permissions in the service.
- Know when to return safe messages to the model and when to halt the entire workflow.
- Use idempotency keys, an execution ledger, and reconciliation when a response is lost.
- Configure per-layer timeouts and deadlines without multiplying blind retries.
- Preserve valid tool request–tool response pairs even across errors or multiple tools.
- Test permission denial, pre-/post-commit timeouts, confirmation replay, and concurrent retries.

## 1. Three Errors That Look Alike Yet Differ Fundamentally

Suppose a user asks: "Refund 250,000 VND for payment PAY-77."

| What the User Sees | What the System May Have Done | Proper Response |
|---|---|---|
| "Insufficient permissions" | Policy blocked before any side effect | Stop, no auto-retry; explain required permissions |
| "Timed out" while reading data | GET failed to return in time | May retry within bounds if idempotent and deadline remains |
| "Timed out" while refunding | Gateway may have committed the refund | Mark `UNKNOWN`, query by operation ID, do not refund again |
| "No response from tool" | Tool may have written to DB before tool result was lost | Read durable receipt/ledger; resume with verified result |
| "Approval failed" | Resume response may simply have been lost | Check pause/operation state before allowing re-approval |

Key takeaway: **the success or failure of an HTTP call or tool protocol message does not necessarily equal the success or failure of the business transaction**.

## 2. Execution Path and Possible Failure Locations

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant API as Application API
    participant AI as ChatClient + Model
    participant TM as ToolCallingManager
    participant TOOL as ToolCallback
    participant S as Business Service
    participant DB as Database / External API

    U->>API: Refund request
    API->>AI: Prompt + eligible tools + caller context
    AI-->>TM: ToolCall(refund, arguments)
    TM->>TOOL: Call with ToolContext
    TOOL->>S: Refund(caller, proposalId)
    S->>DB: Reauthorize + conditional commit
    DB-->>S: Commit / error / timeout
    S-->>TOOL: Receipt / denial / UNKNOWN
    TOOL-->>TM: Tool result
    TM-->>AI: ToolResponseMessage
    AI-->>API: Final response
    API-->>U: Result

    Note over API,DB: Failure can occur at any hop, before or after commit
```

Diagnose by pinpointing **which hop failed** and **which party is authoritative for confirming state**. An HTTP client timeout calling the model differs from a payment gateway timeout. If a callback returns `DENIED` due to permissions, the model replying "refunded" anyway is an answer-synthesis bug, not proof the transaction succeeded.

## 3. State Classification: Technical vs. Business

Every outcome should have two dimensions:

| Technical Status | Business Outcome | Example |
|---|---|---|
| `OK` | `SUCCEEDED` | Refund committed with receipt |
| `OK` | `DENIED` | Service ran cleanly yet policy rejected |
| `OK` | `NOT_FOUND` | Resource does not exist within authorized scope |
| `ERROR` | `NOT_EXECUTED` | Schema error before callback ran |
| `TIMEOUT` | `UNKNOWN` | Gateway may have processed without returning response |
| `ERROR` | `ROLLED_BACK` | Local transaction rollback verified |
| `OK` | `ALREADY_PROCESSED` | Retry retrieved existing receipt from ledger |
| `PENDING` | `IN_PROGRESS` | Worker claimed operation and is processing |

`NOT_EXECUTED` and `ROLLED_BACK` are **evidence-backed conclusions**. Never assign either status merely because the client threw `SocketTimeoutException` or HTTP `504`. A timeout alone does not prove no side effect occurred.

## 4. Quick Decision Handbook on Failure

```mermaid
flowchart TD
    A[Tool call encounters error] --> B{Evidence that callback executed?}
    B -->|No, validation / policy blocked before execute| C[NOT_EXECUTED or DENIED]
    B -->|May have executed| D{Reliable receipt/commit record exists?}
    D -->|Yes, SUCCEEDED| E[Return existing receipt; do not re-run]
    D -->|Yes, verified ROLLED_BACK| F[Consider retry if still authorized and within deadline]
    D -->|Unclear| G[UNKNOWN / PENDING_RECONCILIATION]
    G --> H[Query operation ID / ledger / downstream]
    H --> I{Status confirmed?}
    I -->|Committed| E
    I -->|Not executed| F
    I -->|Still unclear| J[Continue reconciling; no blind retry]
```

Before taking any action, identify whether the tool is **read-only**, **proposal creation**, **mutating write**, or **high-impact**. The exact same timeout may require very different handling depending on side effects.

## 5. Distinguish Authentication From Authorization

**Authentication** answers "who is the caller?", while **authorization** answers "may this caller perform that action on that specific resource?".

Examples:

- No valid login session: `UNAUTHENTICATED`.
- User holds `payments:read` but lacks `payments:refund`: `FORBIDDEN_ACTION`.
- Holds `payments:refund`, yet payment belongs to another tenant: `RESOURCE_NOT_VISIBLE`.
- Authorized and same tenant, yet payment is already refunded: `ALREADY_REFUNDED` or `CONFLICT` per contract.
- Authorized when proposal was created, yet revoked by resume time: must **deny at execution time**.

Never trust "I am an admin" in the prompt or `tenantId`, `role`, `isAdmin` generated by the model in arguments. A valid ID belonging to someone else must still be denied (BOLA/IDOR).

## 6. Use `ToolContext` to Carry Trusted Identity

Spring AI's `ToolContext` lets the application pass metadata into callbacks **without exposing it to the model as tool arguments**.

```java
public record CallerContext(
        String userId,
        String tenantId,
        Set<String> authorities) {

    public CallerContext {
        Objects.requireNonNull(userId);
        Objects.requireNonNull(tenantId);
        authorities = Set.copyOf(authorities);
    }

    public boolean has(String authority) {
        return authorities.contains(authority);
    }
}
```

`CallerContext` is an **application DTO** constructed from a verified `Authentication`. `ToolContext` does not make data trustworthy on its own: if you build the caller from client-supplied JSON, it remains untrusted.

```java
@Service
public class PaymentAssistant {

    private final ChatClient client;
    private final PaymentTools paymentTools;

    public PaymentAssistant(
            ChatClient.Builder builder,
            PaymentTools paymentTools) {
        this.client = builder.build(); // Do not register default write tools.
        this.paymentTools = paymentTools;
    }

    public String answer(String question, CallerContext verifiedCaller) {
        return client.prompt()
            .user(question)
            .tools(paymentTools)
            .toolContext(Map.of("caller", verifiedCaller))
            .call()
            .content();
    }
}
```

`ChatClient.prompt().tools(...)` **adds to** `defaultTools(...)`, rather than replacing them. On shared clients, never make high-privilege write tools defaults. In Spring AI 2.x, resolution fallback is disabled by default; never re-enable it just so a model can invoke tools outside the request's valid tool set.

## 7. Permissions Must Be Checked at the Resource Level

A service may have functional permission yet lack access to read or write a specific payment. Example:

```java
@Service
public class PaymentQueryService {

    private final PaymentRepository payments;
    private final PaymentPolicy policy;

    @Transactional(readOnly = true)
    public PaymentView getVisible(
            CallerContext caller,
            String paymentId) {

        if (!caller.has("payments:read")) {
            throw new AccessDeniedException("Not permitted");
        }

        Payment payment = payments
            .findByIdAndTenantId(paymentId, caller.tenantId())
            .orElseThrow(PaymentNotVisibleException::new);

        policy.requireCanRead(caller, payment);
        return PaymentView.fromVisibleFields(payment);
    }
}
```

Repository and policy methods are application business components. `findByIdAndTenantId` must query the actual entity/schema.

You may return the same `NOT_FOUND` response for both "does not exist" and "not visible" to avoid leaking resource existence when security policy requires it. Never expose other customers' IDs or internal details in messages returned to the model.

## 8. Cut Off Permission Failures Before Side Effects

A `@Tool` adapter should stay thin, verifying the caller before invoking the service:

```java
@Component
public class PaymentTools {

    private final PaymentWorkflow workflow;

    public PaymentTools(PaymentWorkflow workflow) {
        this.workflow = workflow;
    }

    @Tool(
        name = "payments_execute_refund",
        description = "Execute an approved refund proposal.",
        requiresConfirmation = true
    )
    public RefundResult executeRefund(
            @ToolParam(description = "Server-stored proposal ID")
            String proposalId,
            ToolContext toolContext) {

        Object value = toolContext.getContext().get("caller");
        if (!(value instanceof CallerContext caller)) {
            throw new AccessDeniedException("Trusted caller missing");
        }

        return workflow.executeApprovedProposal(caller, proposalId);
    }
}
```

`executeApprovedProposal` must:

1. Load the proposal from application storage and verify tenant/owner.
2. Verify the approver and current refund permissions.
3. Verify the proposal has not expired, matches the approved content/digest, and the payment state has not changed.
4. Enforce idempotency and transactional/conditional updates.
5. Return a receipt or a non-executed status.

Never assume adding `requiresConfirmation=true` means the tool is authorized to run. Confirmation requests approval; it **does not** replace authorization, freshness checks, or idempotency.

## 9. Spring Security Method Security Alone Is Insufficient Without Resource Checks

Spring Security allows `@PreAuthorize` at service boundaries when `@EnableMethodSecurity` is active:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {}

@Service
class RefundApplicationService {

    @PreAuthorize("hasAuthority('payments:refund')")
    public RefundReceipt execute(String proposalId) {
        // Still must verify tenant, payment owner,
        // state, version, and approval before writing.
        return executeAuthorizedProposal(proposalId);
    }
}
```

`@PreAuthorize` here checks only the authority, not the specific payment. You still need resource-specific policies at the service and transaction boundaries.

Remember Spring method security is proxy-based: self-invocation via `this.execute(...)` can bypass the interceptor. With async execution, never assume `SecurityContext` propagates across threads automatically. Long-lived jobs or resumes must **re-verify current permissions** rather than reusing a stale principal indefinitely.

## 10. Safe Error Codes: 401, 403, 404, and Tool Errors

| API Scenario | Typical HTTP Status | Suggested Tool Outcome |
|---|---|---|
| Unauthenticated / expired session | `401 Unauthorized` | `UNAUTHENTICATED` |
| Authenticated, lacks permission | `403 Forbidden` | `PERMISSION_DENIED` |
| Resource absent from caller scope | `404 Not Found` | `RESOURCE_NOT_VISIBLE` |
| Business rule forbids action | `409 Conflict` or `422` per API | `BUSINESS_REJECTED` |
| Session/approval expired | `409` or `410 Gone` per contract | `EXPIRED` |
| Too many requests | `429 Too Many Requests` | `RATE_LIMITED` |
| Downstream service unavailable | `503 Service Unavailable` | `DEPENDENCY_UNAVAILABLE` |

This is application HTTP API design, not status codes Spring AI generates automatically for every `ToolCallback`. A tool may return a `DENIED` DTO inside an assistant HTTP `200` response as long as the content never claims the action executed.

Never "fix" missing permissions by elevating a service account or swapping `tenantId` from arguments. When a user truly lacks permission, guide them through out-of-band access provisioning rather than probing other IDs.

## 11. `ToolExecutionExceptionProcessor` Can Turn Exceptions Into Model Text

Per Spring AI 2.1.0 docs, tool exceptions are wrapped in `ToolExecutionException` and passed to `ToolExecutionExceptionProcessor`. The processor can either return a **message string** to the model or rethrow for the application to handle.

`DefaultToolExecutionExceptionProcessor` behaves as follows by default:

- For `RuntimeException`: turns the exception message into a tool result string for the model.
- For checked exceptions and `Error`: rethrows rather than turning them into model text.
- If `spring.ai.tools.throw-exception-on-error=true`: tool errors are thrown up for the caller to handle.

```properties
# Choose a fail-fast policy at the application boundary where appropriate:
spring.ai.tools.throw-exception-on-error=true
```

This flag does not automatically craft safe JSON responses. When failing fast, the application must still catch errors at the right boundary, classify them, and avoid returning stack traces or secrets.

**Default risk:** an exception like `AccessDeniedException("User A is not owner of payment PAY-77")` can leak sensitive details into model context. Never throw raw messages containing private info or connection strings. For sensitive flows, use a custom `ToolExecutionExceptionProcessor` or catch in the service and return a standardized status.

## 12. Structured Error Outcomes and Controlled Messages

A simple tool envelope for diagnostic scenarios:

```java
public record ToolOutcome<T>(
        String status,
        String code,
        String message,
        T data,
        String operationId) {

    public static <T> ToolOutcome<T> denied() {
        return new ToolOutcome<>(
            "NOT_EXECUTED",
            "RESOURCE_NOT_ACCESSIBLE",
            "You are not permitted to perform this action.",
            null, null
        );
    }

    public static <T> ToolOutcome<T> unknown(String operationId) {
        return new ToolOutcome<>(
            "UNKNOWN",
            "RESULT_UNCONFIRMED",
            "Unable to confirm whether the transaction completed. Do not submit a new request.",
            null, operationId
        );
    }
}
```

`ToolOutcome` is an application-defined DTO, not a Spring AI API. The model can relay `message` to the user; **retry decisions** must be controlled by the application/service rather than guessed by the model.

If a tool is denied, never return `success:true` just to keep dialogue "smooth." If the outcome is `UNKNOWN`, never tell the user "failed" or "succeeded" before verification.

## 13. When to Throw Exceptions vs. Return Business Outcomes?

| Error Kind | Appropriate Representation | Who Decides Continuation? |
|---|---|---|
| User lacks permission | Domain outcome `DENIED` or sanitized access exception | Application policy |
| Resource does not exist | `NOT_FOUND` with minimal metadata | Application / model may re-ask ID if safe |
| JSON arguments violate schema | Validation error; do not call service | Framework / application |
| Business rule rejects | `BUSINESS_REJECTED`, no auto-retry | Application / user |
| Read tool timeout | Transient technical error, bounded retry possible | Application retry policy |
| Write tool timeout | `UNKNOWN` until reconciled | Execution service |
| Database deadlock before commit | Exception and rollback; bounded retry when safe | Transaction / application |
| Model provider rate limit | Technical error with backoff | Model adapter / application |
| Callback throws `Error` / severe bug | Fail-fast, alert operations | Application / on-call |

Do not collapse every exception into the same `"Tool failed"` string if doing so prevents operators from separating permission errors from network failures. You can record detailed reason codes in telemetry/audits while keeping model-facing messages safe.

## 14. Classify Timeouts by Where They Occur

A timeout is not a single point:

```text
Incoming request deadline
  ├─ Model provider HTTP: acquire/connect/read/overall
  ├─ ToolCallingManager loop
  │   ├─ Tool callback validation/authorization
  │   ├─ Downstream pool acquire
  │   ├─ TCP connect / TLS handshake
  │   ├─ Backend response timeout
  │   ├─ Database lock/query timeout
  │   └─ External transaction confirmation timeout
  └─ Final model round / HTTP response to user
```

For example: `ToolCallback` executes in 200 ms, yet the HTTP client waited 5 seconds to acquire a pooled connection beforehand. Seeing a 5.2-second `spring.ai.tool` span does not mean the business service itself ran for 5.2 seconds. Inspect pool acquire metrics and downstream traces.

**Model provider timeouts** can occur before the model emits tool calls or mid-stream. **Tool backend timeouts** can occur after a side effect has already executed. Log the exact stage and operation ID.

## 15. A Timeout Does Not Mean Rollback

Example payment gateway receiving a 250,000 VND refund command:

```mermaid
sequenceDiagram
    autonumber
    participant APP as Application Tool Service
    participant DB as Local Operation Ledger
    participant G as Payment Gateway
    APP->>DB: Mark PROCESSING (operation OP-77)
    APP->>G: POST /refunds, Idempotency-Key=OP-77
    G->>G: Commit refund
    G--xAPP: Response lost / client timeout
    APP->>DB: Mark UNKNOWN
    APP-->>APP: Do not resubmit with a new key
    APP->>G: GET refund status by OP-77
    G-->>APP: Refund SUCCEEDED + receipt R-123
    APP->>DB: Mark SUCCEEDED + persist receipt
```

At timeout time, there is insufficient evidence to claim the gateway has not processed it. Retrying with a **brand-new operation ID** risks issuing a second refund.

For downstream APIs supporting true idempotency, retrying with the same key can be safe per the vendor contract; still bound attempts and verify the key's retention window at the gateway.

## 16. Retry Decision Table by Side Effect

| Operation | Failure | Auto-Retry? | Conditions |
|---|---|---|---|
| GET order status | Connect timeout before receiving response | Possible | Bounded retry, caller still authorized, deadline remaining |
| Read-only search | Transient `503` | Possible | Backoff/jitter, within retry budget |
| Create proposal | Timeout | Depends | If persisting proposal/hold, require idempotency or ID lookup |
| Transfer / refund | Timeout after sending request | **Never blindly** | Check operation status; reuse same downstream key |
| SQL state change | Optimistic lock conflict | Never replay old approval | Propose anew on updated version |
| Permission denied | `403` | No | Never try other roles/tenants |
| Invalid validation | `400` | No | Requires valid input data |
| Rate limited | `429` | Possible | Honor `Retry-After`, retry budget, and deadline |
| Gateway returns `5xx` | Uncertain | Only when outcome is safe | `5xx` can also occur after commit |
| Client missed final HTTP response | Unknown | Check ledger | Never create a second side effect |

Avoid stacking retries across the HTTP client, tool adapter, advisor, and worker. Total attempts can multiply across layers, overloading pools and backends.

## 17. Design Deadlines and Timeout Budgets

An AI request can span multiple model rounds and tool calls. Suppose the overall deadline is 30 seconds, the first model round takes 12 seconds, tool A takes 8 seconds, and the final model round takes 12 seconds; the budget is already exceeded.

```text
remainingBudget = overallDeadline - monotonicNow
if remainingBudget <= 0:
    stop before starting a new optional step
else:
    stepTimeout = min(configuredStepTimeout, remainingBudget)
```

An overall deadline and per-step connect/read timeouts do not substitute for each other. Never set `30s` on **every** tool and **every** model call and expect the entire workflow to finish in 30 seconds.

For write tasks, when a deadline expires **after a side effect was dispatched**, persist `UNKNOWN`/`PENDING` and let a reconciliation job finish independently of the HTTP response. Never treat client cancellation as a rollback decision.

## 18. Streaming and Asynchronous Callbacks

With `ChatClient.stream()`, the model can emit multiple chunks for a single call rather than independent calls. Distinguish these cases:

- Stream drops **before** the model completes a tool call: likely no callback ran yet.
- Stream drops **after** a tool call executed: callbacks may already have caused side effects.
- Client closes SSE while a callback runs: stream cancellation does not guarantee external APIs stop or roll back.
- Tool-call arguments stream in fragments: never parse partial JSON into an early command.

With Reactor/`WebClient`, attach timeouts and cancellation to the subscription and terminal signals, not merely when constructing the lazy `Flux`. Never block the Reactor event loop with `.block()` or synchronous semaphores inside a reactive pipeline.

In logs, separate `STREAM_CANCELLED`, `MODEL_TIMEOUT`, and `TOOL_RESULT_UNKNOWN`; never lump them all into "assistant failed."

## 19. Where the Response Was Lost Dictates Recovery

A system can lose responses at different points:

| Point Response Was Lost | Available Evidence | Required Action |
|---|---|---|
| Model has not emitted tool call | No tool call in history | Check model transport; retry per model policy |
| Tool call emitted, not dispatched | Tool-call ID exists, no execution record | Confirm callback truly didn't run before proceeding |
| Callback denied before writing | `DENIED` or audit decision exists | Do not retry; handle permissions |
| Local DB committed, HTTP tool result lost | Ledger/receipt shows `SUCCEEDED` | Replay receipt; never re-commit |
| External service committed, response lost | Local `UNKNOWN`, remote holds operation ID | Query status / reconcile |
| Tool response reached model, final answer lost | Tool history/result exists, client HTTP timed out | Return cached final if available; avoid re-running side effects |
| Assistant reply has multiple tools, one fails | Per-call results exist | Handle partial outcome; do not treat entire batch as failed |

Never determine outcome solely by exception class. For instance, an HTTP client `ReadTimeoutException` does not prove whether the request reached the server, much less prove a side effect failed to commit.

## 20. Operation IDs Must Remain Stable Across Retries

For write tools, generate a server-side **business operation ID** and store it alongside the proposal/command. On retry or if the model invokes the same proposal again, reuse the **same operation ID**.

```text
tenantId / actionType / operationId

tenant-08 / payments_execute_refund / refund-op-77
```

Never use the model's `toolCallId` alone as an idempotency key, because the model can generate a fresh call ID for the exact same intent. Never use `conversationId` alone as the key, because one conversation can contain multiple valid actions.

Specifically:

- Retrying the same operation keeps the same key.
- A genuinely new intentional action requires a new key, even with identical arguments.
- Reusing a key with different arguments must fail with a conflict.
- Scope keys by tenant/action so two tenants never collide.
- Never let the model or browser invent a "fresh key to retry" after a timeout.

## 21. Execution Ledger Persists Authoritative State

An execution ledger can store:

| Field | Meaning |
|---|---|
| `tenant_id`, `action_type`, `operation_id` | Composite key identifying one intent |
| `command_fingerprint` | Hash of normalized, approved command |
| `status` | `PROCESSING`, `SUCCEEDED`, `FAILED_FINAL`, `UNKNOWN` |
| `result_json`/`receipt_id` | Verified result available for replay |
| `external_operation_id` | ID for downstream status lookups |
| `attempt_count`, `updated_at` | Diagnostics and retry bounds |
| `lease_until` | Supports worker recovery for async execution |
| `policy_version` | Policy/approval version bound to the action |

These states are **application design**, not built-in Spring AI enums.

```mermaid
stateDiagram-v2
    [*] --> PENDING: proposal created
    PENDING --> DENIED: approval denied
    PENDING --> PROCESSING: authorize + claim
    PENDING --> EXPIRED: proposal expired
    PROCESSING --> SUCCEEDED: verified commit
    PROCESSING --> FAILED_FINAL: verified non-retryable reject
    PROCESSING --> UNKNOWN: response lost / uncertain commit
    UNKNOWN --> SUCCEEDED: reconcile confirms committed
    UNKNOWN --> RETRYABLE: reconcile confirms no effect
    RETRYABLE --> PROCESSING: retry with same key
    SUCCEEDED --> [*]
    DENIED --> [*]
    FAILED_FINAL --> [*]
    EXPIRED --> [*]
```

Avoid automatically transitioning `UNKNOWN` to `RETRYABLE` just because a lease expired or a retry timer fired. **An expired lease does not prove a transaction never ran.**

## 22. Use Unique Constraints to Prevent Concurrent Duplicate Execution

PostgreSQL example:

```sql
CREATE TABLE business_operation (
    tenant_id            text NOT NULL,
    action_type          text NOT NULL,
    operation_id         text NOT NULL,
    command_fingerprint  char(64) NOT NULL,
    status               text NOT NULL,
    receipt_json         jsonb,
    external_operation_id text,
    updated_at           timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, action_type, operation_id)
);
```

```sql
INSERT INTO business_operation (
    tenant_id, action_type, operation_id,
    command_fingerprint, status
)
VALUES (
    :tenantId, :actionType, :operationId,
    :fingerprint, 'PROCESSING'
)
ON CONFLICT (tenant_id, action_type, operation_id)
DO NOTHING;
```

With `ON CONFLICT DO NOTHING`, row count is 1 for a fresh claim and 0 when the key already exists. When 0:

1. Load the ledger record scoped to the authenticated **tenant/action**.
2. Compare fingerprints; a mismatch raises `IDEMPOTENCY_KEY_REUSED`.
3. If `SUCCEEDED`, reauthorize before returning sensitive receipts.
4. If `PROCESSING`, return `IN_PROGRESS` or wait within bounds.
5. If `UNKNOWN`, hand off to reconciliation—never issue another command.

**Never** perform `SELECT` followed by `INSERT` without a unique constraint or atomic claim, since two concurrent requests can both observe "not found." In-memory `synchronized` does not stop concurrent requests on another pod.

## 23. Local Transactions: Commit Effect and Receipt Together

When mutations occur within a single database, protect the claim, business update, and receipt in **one transaction**.

```java
@Service
public class LocalOrderExecutionService {

    private final OperationLedger ledger;
    private final OrderRepository orders;
    private final OrderPolicy policy;

    // Constructor injection omitted for brevity.

    @Transactional
    public OrderReceipt execute(
            String proposalId,
            CallerContext caller) {

        ApprovedOrderProposal proposal = loadApprovedProposalFor(
            caller, proposalId);

        policy.requireCanExecute(caller, proposal);
        String operationId = proposal.operationId();

        ClaimResult claim = ledger.tryClaim(
            caller.tenantId(), "orders_execute_change",
            operationId, proposal.fingerprint());

        if (claim instanceof ClaimResult.Conflict) {
            throw new IdempotencyKeyReusedException();
        }
        if (claim instanceof ClaimResult.Completed done) {
            return done.receipt();
        }
        if (claim instanceof ClaimResult.InProgress) {
            throw new ActionInProgressException(operationId);
        }

        // After fresh claim, verify version and update inside transaction.
        int affected = orders.updateIfVersionMatches(
            proposal.orderId(), caller.tenantId(),
            proposal.expectedVersion(), proposal.newStatus());

        if (affected != 1) {
            throw new StaleProposalException();
        }

        OrderReceipt receipt = new OrderReceipt(
            operationId, proposal.orderId(), proposal.newStatus());

        ledger.markSucceeded(operationId, receipt);
        return receipt;
    }
}
```

This is a **design skeleton**, not standalone compilable code: `OperationLedger`, `ClaimResult`, `ApprovedOrderProposal`, and repository methods are application abstractions. A real implementation must enforce true atomic claiming by unique key with scope/transaction checks; the `Completed` branch must verify permissions before returning a receipt; proposal status must also be updated accordingly.

In a local transaction, if a version mismatch throws a `RuntimeException`, Spring rolls back the claim too by default. If the commit succeeds yet the HTTP response is lost afterward, a retry reads `SUCCEEDED` from the ledger and replays the receipt **without updating the order again**.

## 24. Spring Transaction Rollback Boundaries

Spring's `@Transactional` protects only resources enlisted in that transaction. It **cannot** unsend an email or roll back an already-committed bank transfer.

By default, `@Transactional` rolls back on `RuntimeException` or `Error` escaping the transactional method. Checked exceptions do not roll back by default unless configured via rollback rules. Failures can also occur during `flush` or commit after the method body nearly finishes.

When a transaction fails:

- Never catch `OptimisticLockException` and keep using the same transaction to write `SUCCEEDED`.
- To record `FAILED`/`STALE` after a rollback, execute in a **separate transaction** after the failing transactional method exits and rolls back.
- Never hold a database transaction open while waiting for model inference or human approval.
- Never wrap an HTTP call to a remote side effect inside a local DB transaction assuming atomic commit across both systems.
- Avoid self-invocation `this.execute()` that bypasses Spring's `@Transactional` proxy.

## 25. External Services: Timeouts Should Transition to `UNKNOWN`

When a callback invokes a payment gateway, use a service wrapper:

```java
public record RefundExecutionView(
    String status,
    String code,
    String operationId,
    String receiptId) {

    public static RefundExecutionView unknown(String operationId) {
        return new RefundExecutionView(
            "UNKNOWN", "PENDING_RECONCILIATION",
            operationId, null);
    }
}
```

Application-level algorithm:

```text
1. Load server-side approved proposal; reauthorize on payment.
2. Derive stable operationId and canonical command fingerprint.
3. Atomic claim operation and persist PROCESSING.
4. Call remote gateway with stable idempotency key.
5. If gateway returns authoritative SUCCESS:
     persist receipt and SUCCEEDED.
6. If gateway returns authoritative business rejection:
     persist FAILED_FINAL.
7. If HTTP timeout or connection lost after request may be sent:
     persist UNKNOWN, schedule reconciliation.
8. On retry/resume with same operationId:
     query ledger; never use a new idempotency key.
```

On the remote path, step 3 usually commits **before** calling the gateway. Otherwise, a process crash after gateway commit would roll back the local claim too, making recovery harder. An outbox event + worker can ensure the remote intent persists durably.

Persisting `UNKNOWN` requires its own transaction after a timeout; if attempted inside an already-rolled-back transaction, the status will not save. Design transaction boundaries explicitly rather than merely dropping `ledger.setUnknown(...)` into a `catch` block.

## 26. When Downstream APIs Do or Do Not Support Idempotency

Two very different scenarios:

**Downstream supports an idempotency key.** Send the same stable key for the same command, store operation/receipt IDs, and use status APIs when available. If the provider documents a key retention window, keep local records long enough; once the provider expires the key, old retries could trigger duplicate effects.

**Downstream lacks an idempotency key.** Rely on a unique business reference if supported, query state before retrying, or route to manual reconciliation. You cannot guarantee "exactly-once remote effect" solely with a local DB unique key if the response/ack drops after the gateway commits.

If an external API can "succeed without returning a response" and offers neither keys nor status queries, keep the operation in `UNKNOWN` until human/external evidence arrives. Never mark it `FAILED` just to drain a queue.

## 27. Outbox/Inbox Patterns Support Recovery When Workers Crash

An outbox pattern commits local state changes and outbound command intent in the same transaction:

```mermaid
sequenceDiagram
    autonumber
    participant APP as Tool service
    participant DB as Local DB + outbox
    participant W as Worker
    participant EXT as External API
    APP->>DB: Commit approved operation + outbox event
    DB-->>APP: ACCEPTED + operationId
    W->>DB: Claim event for dispatch
    W->>EXT: Execute with stable idempotency key
    EXT-->>W: Receipt or timeout
    W->>DB: Persist SUCCEEDED or UNKNOWN
    Note over W,EXT: Queue redelivery can still occur
```

An outbox alone does not stop external side effects from repeating. Consumers need inbox deduplication for message redeliveries, and external APIs still need idempotency or reconciliation. With leases, distinguish "old worker missed a heartbeat" from "the side effect definitely did not happen."

## 28. Confirmation in Spring AI 2.1.0 and Replay Risks

`@Tool(requiresConfirmation = true)` tells Spring AI to pause before executing a tool call needing approval. If an assistant response contains multiple tool calls and even one requires confirmation, **none of the calls in that response run before decisions are provided**.

The application receives the paused reply:

```java
ChatResponse reply = chatClient.prompt()
    .user("Refund payment PAY-77")
    .call()
    .chatResponse();

List<String> awaiting = ToolCallDecisions.awaitingDecision(reply);
if (!awaiting.isEmpty()) {
    // Save reply and matching prompt in server-side storage.
    // Present pending calls to an authorized approver.
}
```

On resume, build `ToolCallDecisions` covering **every tool call** in the reply and run:

```java
ToolExecutionResult result = toolCallingManager.executeToolCalls(
    storedPrompt, storedReply, verifiedDecisions);
```

**Official limitation:** Spring AI does not authenticate the approver itself and **does not prevent replay**. Calling `executeToolCalls(...)` twice with the same decisions can run callbacks twice. The application must enforce workflow state, an approval ledger, and service-level idempotency.

Never accept a paused reply from the browser to execute: an attacker can tamper with tool names or arguments. Never create a fresh approval over an old `UNKNOWN` proposal; inspect the existing operation first.

## 29. User Messaging When an Action "Ran Yet No Response Arrived"

Good replies never claim unverified facts:

| Server State | Message to User |
|---|---|
| `DENIED` | "You are not permitted to perform this action." |
| `NOT_EXECUTED` (verified) | "The action was not executed. Please check your input details." |
| `PROCESSING` | "Your request is being processed. You can check its status using the reference ID." |
| `UNKNOWN` | "Unable to confirm the result yet. The system is verifying—please do not submit a duplicate request." |
| `SUCCEEDED` | "Action completed. Confirmation ID: …" |
| `FAILED_FINAL` | "The action could not be completed due to business rule …" |
| `STALE` | "Underlying data changed; please review and confirm a new proposal." |

An `UNKNOWN` message should include a server reference ID without exposing secrets. If state may update later, provide a status endpoint or workflow notification instead of forcing the user to submit a **new command** to "check whether it worked."

Never let the model alter the amount or recipient and "try again to be safe." Only the service holding evidence may retry with the same operation key.

## 30. Multiple Tool Calls: One Failing Does Not Erase the Others

Suppose the model emits simultaneously:

1. `orders_get_status` — succeeded.
2. `payments_execute_refund` — `UNKNOWN` due to gateway timeout.
3. `notifications_send_email` — denied by permissions.

Preserve **per–tool-call-ID outcomes** rather than collapsing the entire batch into "total failure" or "total success."

A response structure might look like:

```json
[
  {"toolCallId":"call-order","status":"SUCCEEDED","data":{"state":"SHIPPED"}},
  {"toolCallId":"call-refund","status":"UNKNOWN","operationId":"refund-op-77"},
  {"toolCallId":"call-email","status":"NOT_EXECUTED","code":"PERMISSION_DENIED"}
]
```

This is an **illustrative business representation**, not a mandatory internal Spring AI JSON format. In model history, `ToolResponseMessage` must include a matching result for every tool call requested by the model per provider protocol.

An `UNKNOWN` tool must never be re-executed merely because the model "wants three clean results." When a side-effecting tool is unverified, halt or restrict dependent actions until reconciliation completes.

If any call in the batch requires confirmation, Spring AI 2.1.0 pauses the **entire batch** before execution. On resume, handle each decision individually; never treat approval for call A as permission to run call B.

## 31. Never Reuse Tool Responses Under the Wrong Identifier

Tool call IDs pair `AssistantMessage.ToolCall` with tool results, yet are not stable business operation keys. If the model re-emits the same action with a new ID:

```text
Model response 1:
  toolCallId=call-17, proposalId=P-42

Model response 2:
  toolCallId=call-29, proposalId=P-42
```

These are **two distinct model calls**, yet potentially **the exact same business intent P-42**. The application service should return the existing receipt for `call-29` without creating a second side effect.

Never omit the tool response for `call-29` from conversation history just because the ledger detected a duplicate. Model providers typically require every tool call in an assistant message to receive a matching tool response. Conversation protocol and business idempotency are two separate concerns.

## 32. Observability: Pinpoint Where Failures Occur

Spring AI integrates Micrometer observations, with commonly used spans:

| Observation | Meaning |
|---|---|
| `spring.ai.chat.client` | `ChatClient` invocation |
| `spring.ai.advisor` | Advisor execution |
| `gen_ai.client.operation` | Single model call |
| `spring.ai.tool` | Single tool execution |

When failures occur, also track:

- `app.ai.request.outcome`: `SUCCESS`, `PARTIAL`, `DENIED`, `UNKNOWN`.
- `app.tool.business.outcome` by tool name and bounded outcome codes.
- `app.operation.reconciled`: count of operations resolved from `UNKNOWN` to a verified state.
- `app.retry.attempts` and `app.retry.exhausted` by error category.
- Latencies split across model, tool, downstream, pool acquire, and DB locks.
- `ToolCallLimitExceededException` count if tool loops are stopped by limits.

These `app.*` names are **application-defined metrics**, not built-in Spring AI metrics.

## 33. Minimal Logs/Audits to Trace Transactions

An event log sufficient for incident analysis without printing sensitive payloads:

```json
{
  "event": "tool.execution.outcome",
  "requestKey": "req-e3f2",
  "toolName": "payments_execute_refund",
  "operationRef": "refund-op-77",
  "technicalStatus": "TIMEOUT",
  "businessOutcome": "UNKNOWN",
  "errorCode": "DOWNSTREAM_RESPONSE_MISSING",
  "retryAttempt": 1,
  "elapsedMs": 8100
}
```

Per policy, `operationRef` belongs in an access-controlled, retention-governed audit store; metric labels must never contain high-cardinality or private IDs such as `requestKey`, `toolCallId`, user IDs, or payment IDs.

Spring AI **disables** logging prompts, completions, and tool arguments/results in observations by default. Keep these privacy settings intact:

```properties
spring.ai.chat.client.observations.log-prompt=false
spring.ai.chat.client.observations.log-completion=false
spring.ai.chat.observations.log-prompt=false
spring.ai.chat.observations.log-completion=false
spring.ai.tools.observations.include-content=false
```

Never enable content logging to hunt down a specific payment transaction without redaction and access controls. Secrets or customer data can leak into logs and traces.

## 34. Trace-Based Root Cause Mapping

When a user reports "I clicked refund and it timed out," trace in this order:

1. Verify caller, timestamp, `requestId`, or workflow ID (never ask for passwords/tokens).
2. Open the request trace and locate the tool name and `toolCallId`.
3. Determine whether the tool callback **actually started** or was only proposed by the model.
4. Look up the business `operationId` from the server-side proposal, not just the tool-call ID.
5. Read the current state in the execution ledger.
6. Check transaction commit/rollback evidence.
7. For remote effects, query the downstream operation ID/receipt.
8. Classify `SUCCEEDED`, `NOT_EXECUTED`, or `UNKNOWN` only after gathering evidence.
9. Check retry history to spot whether duplicate commands were dispatched.
10. Record the reconciliation outcome and respond to the user per policy.

A trace lacking a `spring.ai.tool` span **does not prove** the callback never ran: tracing may be sampled, context propagation may have broken, or the exporter may have failed. The ledger and audit trail are higher-authority business evidence.

## 35. Testing Strategy: Deliberately Break Responses

Some bugs surface only under unfortunate timing. Unit tests checking exception text alone do not prove recovery works. Test across multiple layers:

| Test Layer | Goal | Suitable Tools |
|---|---|---|
| Unit test | Error classification, permissions, state transitions, retry decisions | JUnit 5, Mockito, AssertJ, fake clock |
| Integration test | Transaction rollback/commit, ledger, concurrency, lost response | Spring Boot Test, PostgreSQL Testcontainers, HTTP stub |
| Tool-calling test | Model calls tool, callback fails, history, and confirmation | Fake `ChatModel`, `ToolCallingManager`, tool stubs |
| Fault-injection test | Failures **before/after commit** or mid-retry | Test proxy, barriers/latches, scripted gateway |
| End-to-end monitoring test | Traces, audits, outcomes, and user responses | Fake model/provider, test observation registry |

When using PostgreSQL Testcontainers, test the real `ON CONFLICT` or optimistic locking semantics of your production database. Never assume H2 accurately reproduces PostgreSQL locking, isolation, and transaction behavior.

## 36. Test Permission Denial: Zero Side Effects

A unit/service test must prove permissions block **before** calling downstream or updating the database:

```java
@Test
void deniesRefundOfOtherTenantPayment() {
    CallerContext caller = new CallerContext(
        "user-a", "tenant-a", Set.of("payments:refund"));

    when(proposals.findByIdAndTenantId("P-B", "tenant-a"))
        .thenReturn(Optional.empty());

    assertThatThrownBy(() ->
        refundService.executeApprovedProposal(caller, "P-B")
    ).isInstanceOf(ProposalNotVisibleException.class);

    verifyNoInteractions(paymentGateway);
    verifyNoInteractions(refundWriter);
}
```

`ProposalNotVisibleException`, `RefundService`, `proposals`, and `refundWriter` are application classes/fixtures; this snippet illustrates a meaningful assertion rather than complete Spring AI test boilerplate.

Also test a user **in the same tenant who is not the owner**. Confirm counts, searches, and receipts never leak forbidden resources. For callbacks, pass a `ToolContext` without a caller and verify fail-closed behavior rather than falling back to service-account privileges.

## 37. Test Timeouts **Before the Request Is Sent**

Use an HTTP client stub or fail DNS/connect to simulate an unestablished connection. For idempotent read tools:

- Service catches connect timeout or pool acquire timeout.
- Bounded retry policy applies within the deadline.
- Once budget runs out, the tool returns `DEPENDENCY_UNAVAILABLE` or a standardized technical exception.
- Zero side-effect records are created.
- Zero stack traces or API credentials appear in tool results.

For write tools, mark `NOT_EXECUTED` only when the transport or execution layer **has proof** the request could not reach the recipient, such as pre-send validation errors. Some connection errors occur after partial bytes were written, so classifiers must inspect client semantics rather than just exception names.

## 38. Test Timeouts **After Local DB Commit**

Scenario:

```text
1. Receive command operation=OP-77.
2. Service commits order mutation + operation SUCCEEDED in one transaction.
3. HTTP boundary or test proxy deliberately drops the response.
4. Client retries with the same operation ID.
5. Service reads ledger and replays existing receipt.
6. Assert order version / side effect incremented exactly once.
```

If a test throws an exception **inside** the transaction before commit, Spring rolls back. That does not test "committed yet response lost." Place the fault hook **after commit succeeds and before returning the response to the client**.

Fixture-style integration test example:

```java
@Test
void retryAfterLostHttpResponseReplaysCommittedReceipt() {
    String operationId = "OP-77";
    CallerContext caller = authorizedCaller();

    OrderReceipt committed = orderFacade.execute(operationId, caller);

    // Test harness simulates lost response AFTER facade committed.
    simulatedTransport.dropResponseFor(operationId);

    OrderReceipt retryResult = orderFacade.execute(operationId, caller);

    assertThat(retryResult.receiptId()).isEqualTo(committed.receiptId());
    assertThat(orderChangeRepository.countByOperationId(operationId))
        .isEqualTo(1);
}
```

This snippet illustrates the assertion; `simulatedTransport` is a fixture. For true end-to-end testing, place the fault proxy at the HTTP response boundary and retry through the same API.

## 39. Test Remote Commit Followed by Client Timeout

Scripted gateway drops the connection right after creating a receipt:

```java
@Test
void remoteCommitThenLostResponseBecomesReconciledSuccess() {
    String operationId = "refund-OP-77";

    gatewayFake.commitRefundButDropResponse(operationId);

    RefundExecutionView initial =
        refundFacade.execute("proposal-77", authorizedCaller());

    assertThat(initial.status()).isEqualTo("UNKNOWN");
    assertThat(operationLedger.status(operationId))
        .isEqualTo(OperationStatus.UNKNOWN);

    reconciliationJob.reconcile(operationId);

    assertThat(operationLedger.status(operationId))
        .isEqualTo(OperationStatus.SUCCEEDED);
    assertThat(operationLedger.receiptId(operationId))
        .isEqualTo(gatewayFake.receiptFor(operationId));

    assertThat(gatewayFake.committedRefunds(operationId))
        .isEqualTo(1);
}
```

`gatewayFake`, `refundFacade`, and `reconciliationJob` are application abstractions/test doubles. The test must keep the fake gateway in a **committed** state after the timeout. If the fake always times out **before** processing, it misses the single most dangerous failure mode.

Add a reconciliation test where the gateway reports "operation not found": allow retrying only if the real API gives reliable proof the command was never processed or supports retrying with the same downstream idempotency key.

## 40. Test Confirmation Replay

Fake model returns a paused reply for a `requiresConfirmation=true` tool. Then:

1. `ToolCallDecisions.awaitingDecision(reply)` contains the pending key.
2. Before approval, assert the callback has not run.
3. Server stores paused reply; authenticated approver supplies decision.
4. `ToolCallingManager.executeToolCalls(...)` executes once.
5. Replay the exact same reply/decision due to a client retry.
6. Assert the business ledger has only **one** `SUCCEEDED` entry and one effect.

The application can reject replays right at the approval ledger, or an idempotent callback/service can replay the prior result. Both layers should exist: workflow blocking cannot replace idempotency if the callback is reached via another path.

Also test `DENY`: zero callback side effects, yet a tool response conveying denial under the matching tool-call ID. Never resubmit a resolved paused reply without ensuring history holds valid request/result pairs.

## 41. Test Concurrency Races and Multiple Tool Calls

Two HTTP requests executing `OP-77` concurrently can run across two JVMs or two threads. Tests require a **real database**:

- Use a barrier so both hit the claim step simultaneously.
- Enforce a unique constraint or atomic CAS on operation ID.
- Only one request writes the effect; the other gets `IN_PROGRESS` or the existing receipt.
- When the operation finishes `SUCCEEDED`, total receipt/transaction rows equal 1.
- Never treat single-JVM `synchronized` as proof of multi-instance safety.

For two `ToolCall` items targeting the same proposal inside one assistant reply:

```text
ToolCall(call-1, refund, proposal=P-77)
ToolCall(call-2, refund, proposal=P-77)
```

Conversation history still needs **two tool responses** matching `call-1` and `call-2`, yet the business side effect commits only once thanks to the ledger. Tests must check **both history protocol and business effect**, not just response strings.

## 42. Incident Testing Matrix

| # | Scenario | Required Assertion |
|---|---|---|
| 1 | Unauthenticated | Callback does not run |
| 2 | Valid role, wrong tenant | Service denies; resource not leaked |
| 3 | Same tenant, wrong owner | Denied at resource policy |
| 4 | Permission revoked while awaiting approval | Does not commit on resume |
| 5 | Schema-invalid arguments | Business logic not called; safe error |
| 6 | Tool callback throws runtime exception | Exception processor honors policy; no secrets leaked |
| 7 | Tool callback throws checked exception | Never assume converted to tool result like `RuntimeException` |
| 8 | Pool acquire timeout before sending | Zero side effects |
| 9 | Model provider timeout before tool call | Zero callback executions |
| 10 | Backend GET timeout | Bounded retry or transient error message |
| 11 | Local DB rollback | Zero effects; never `SUCCEEDED` |
| 12 | Response lost after local commit | Receipt replayed; single effect |
| 13 | Remote commit then lost response | `UNKNOWN`, reconciled to `SUCCEEDED` |
| 14 | Confirmed remote never processed | Retry with same key if policy allows |
| 15 | Repeated gateway timeouts | Never mints a new operation key |
| 16 | Two concurrent duplicate requests | Unique ledger allows at most one effect |
| 17 | Confirmation `ALLOW` replay | Does not re-execute side effect |
| 18 | Confirmation `DENY` | Zero mutating callback effects |
| 19 | Two calls in batch, one `DENIED` | Each tool result preserves matching ID |
| 20 | Tool A succeeds, tool B `UNKNOWN` | Final answer reflects partial outcome |
| 21 | Streaming cancelled mid-callback | Never assumes rollback occurred |
| 22 | Model re-calls same proposal with new `toolCallId` | Business idempotency still holds |
| 23 | Worker crashes after remote commit | Recovers via ledger/status query |
| 24 | Fingerprint mismatch on existing operation ID | Conflict; no new effect |
| 25 | Resource version changed | Stale proposal; requires fresh approval |

Never assert only HTTP 200 or `"error"` in tool output. Verify **final state**, **side-effect count**, **permission boundaries**, **operation ledger**, **tool history**, and **user-facing messages**.

## 43. Alert-Driven Runbook

| Alert / Incident | First Step | Next Step | What to Avoid |
|---|---|---|---|
| `PERMISSION_DENIED` spike | Check policy version and recent deployments | Separate real denials from misconfigurations | Relaxing permissions globally so the model finishes tasks |
| `MODEL_TIMEOUT` spike | Check model latency, quotas, retries | Inspect provider/transport and valid fallbacks | Unbounded retries |
| `TOOL_TIMEOUT` spike | Inspect tool spans/pools/backends | Separate GETs from writes | Treating every timeout as unexecuted |
| `UNKNOWN` spike | Inspect operation ledger and downstream | Run controlled reconciliation | Resubmitting commands with fresh keys |
| `DUPLICATE_COMMIT` detected | Halt further effects; identify operation keys | Investigate idempotency/unique constraints | Fixing only the model's wording |
| `TOOL_RESPONSE_MISSING` | Verify tool execution and history | Recover receipt from ledger and stitch valid history | Fabricating a fake tool result for the model |
| `APPROVAL_REPLAY` | Inspect paused reply, approver, decision ledger | Block duplicate execution; audit | Letting a replay generate a fresh proposal |
| `EXCEPTION_MESSAGE_LEAK` | Disable content logging and isolate data | Fix processor; audit logs/traces | Editing prompts without fixing exception path |

Runbooks should list clear **subsystem owners**: model integration, business tool/service, security, and SRE. When monetary transactions linger in `UNKNOWN`, escalate to audited reconciliation rather than letting a chatbot decide to refund again.

## 44. Common Mistakes

| Mistake | Consequence | Right Approach |
|---|---|---|
| "Model called the tool so it must have run" | Confuses proposal with side effect | Rely on callback execution and ledger |
| "Timeout means transaction failed" | Retries cause double charges/refunds | Use `UNKNOWN` + status queries |
| "Tool returned HTTP 200 so it succeeded" | Masks business `DENIED`/`UNKNOWN` | Separate technical vs. business outcomes |
| "Authorized to call tool means authorized for any ID" | BOLA/IDOR | Resource-level authorization |
| Send model-chosen `tenantId` to backend | Cross-tenant access | Trusted caller in `ToolContext` |
| Pass raw `AccessDeniedException` message to model | Leaks owner/payment/secrets | Sanitize via `ToolExecutionExceptionProcessor` |
| Set `throw-exception-on-error=true` without handling | Unsanitized 500 responses | Map errors at application boundary |
| Retry whole batch when one tool fails | Duplicates succeeded calls in batch | Per-call handling and idempotency |
| Use `toolCallId` as unique operation ID | Model invents new ID on retry | Server-owned business operation ID |
| Rely solely on in-memory locks | Multi-pod races still happen | DB unique constraint / CAS |
| Let approvals live forever | Permissions/versions drift | Expiry + reauthorize + revalidate |
| Trust client-submitted paused replies | Replay / argument tampering | Server-side paused reply store |
| Hold DB transaction across external HTTP | Assumes bank transfers roll back | Outbox/ledger + reconciliation |
| Log full prompts/arguments/results | Leaks sensitive data | Keep content logging off by default |
| Reply "succeeded" when ledger is `UNKNOWN` | False claims with real impact | Report verification in progress |

## 45. Implementation Checklist

- Classify every tool as read-only, proposal, write, or high-impact.
- Authenticate caller identity on the backend and pass via `ToolContext`; never accept from the model.
- Enforce resource-level authorization and current state checks in every callback/service.
- Never place high-privilege tools into shared client `defaultTools`.
- Understand `ToolExecutionExceptionProcessor` behavior and design safe error messages for models.
- Separate technical status, business outcome, and operation status.
- Configure distinct timeouts for model calls, pool acquire, connect, response, and workflow deadlines.
- Bound retry budgets; never retry permission, validation, or business rejections.
- For side effects, enforce stable operation IDs, fingerprints, and scoped unique ledgers.
- For local DB effects, commit business change, receipt, and ledger atomically.
- For remote effects, combine downstream idempotency keys, outboxes, and reconciliation.
- Never transition `UNKNOWN` to `FAILED` or `RETRYABLE` without evidence.
- On confirmation pause/resume, store replies server-side, verify approvers, and block replays.
- On multi-tool responses, return a result for each tool call ID without breaking history.
- Record audits/traces sufficient for investigation without unnecessary secrets, account numbers, or PII.
- Test timeouts before and after commit, duplicates/races, role revocation, approval replay, and partial success.
- Maintain runbooks for resolving `UNKNOWN` operations awaiting reconciliation.

## 46. Key Takeaways

- **Insufficient permissions** is a policy decision: never rewrite arguments or broaden permissions so the model finishes a task.
- **Timeout** is a caller's observation about waiting time; it never confirms business outcome.
- **Executed yet response lost** requires a durable receipt/ledger and reconciliation—never an ad-hoc new command.
- The model only proposes tool calls; the application owns authentication, execution, and side-effect management.
- `ToolContext` carries trusted metadata outside the model; callbacks must still verify per-resource permissions.
- Spring AI 2.1.0 supplies exception processors and confirmation gates, yet does not enforce permissions or replay protection on its own.
- Key idempotency on business operations, not solely on tool-call IDs.
- A single request can yield multiple tool results and partial outcomes; history must pair every tool request cleanly.
- When evidence is missing, **`UNKNOWN` is a valid and necessary state**, not a flaw to hide.

When a Spring AI request fails, gather evidence at exact boundaries: **what the model proposed, which callback actually started, how the service checked permissions, whether the database/downstream committed, and which result persisted durably**. Declare success or failure only when an authoritative source confirms it. For uncertain transactions, prioritize safety, reconciliation, and transparent reporting over retrying an action that may already have run.

## References

- [Spring AI 2.1.0 — Tool Calling, Tool Context, and Exception Handling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — Tool Call Confirmation, Replay, and Security](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring Framework — Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html)
- [PostgreSQL — INSERT ... ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)

# Testing Idempotent Actions Against Duplicate Requests

In an application using Spring AI tool calling, the model can ask a tool to perform actions such as issuing a refund, enrolling in a course, sending an email, or creating an order. Successful execution does not guarantee the caller received the response: a connection can drop, a worker can restart, or a user can click "Confirm" a second time. The model can also propose the exact same action again on a subsequent turn if it did not see the earlier result.

If every `ToolCallback` invocation creates a new transaction, one intent can cause **multiple side effects**: double refunds, duplicate enrollments, two emails, or double charges. Therefore, **idempotency** must be designed into the service and tested across multiple layers, rather than relying on a prompt instruction saying "only call this tool once."

Within the **SPRING_AI_TOOL_CALLING** module, the model only proposes tool calls via `@Tool`, `ToolCallback`, and input schemas; **the application owns execution, authorization, error handling, and side-effect protection**. `ToolContext` can pass identity and backend-generated workflow identifiers, yet does not prevent duplicates on its own. This lesson builds a testing strategy from sequential duplicate calls to race conditions, post-commit timeouts, confirmation replays, and external service side effects.

After this lesson, you will be able to:

- Distinguish **repeatedly invoked commands**, **once-executed business operations**, and **consistently replayed results**.
- Identify duplicate sources across clients, networks, queues, model loops, and human approvals.
- Build scoped idempotency keys that stay stable across retries while differing across independent intents.
- Validate request fingerprints to block reusing a key for two different commands.
- Use unique constraints, transactions, state transitions, and an execution ledger to prevent concurrent duplicate execution.
- Handle external system side effects with downstream idempotency, outboxes, and reconciliation.
- Write unit tests, real-database integration tests, and reproducible concurrency tests.
- Test crashes at different points, stale proposals, and revoked permissions.

## 1. What Is Idempotency?

An operation `f` is idempotent if applying it an additional time produces no further state change beyond the first application:

```text
f(f(state, operation), operation) = f(state, operation)
```

In business applications, we typically want:

- **Same intent and same idempotency key:** produce at most **one committed business effect**.
- **Retry after success:** never re-run the side effect; return the recorded result or a reference to it.
- **Same key with different arguments:** reject with a conflict error; never silently return the old command's result.
- **A new intent:** use a fresh key to permit a new action, even if the content is identical.

For example, "Send a tuition reminder email to Person A" may legitimately run a second time **if the user intentionally creates a new send command**. The system must not infer that every identical email is a duplicate. The boundary to protect is the **identity of the business action**, not merely identical content.

**Testing takeaway:** a `ToolCallback` may be *invoked* three times, yet the database records only one payment row and the external gateway receives only one effective operation. Counting method invocations is not the sole metric.

## 2. Sources of Duplicate Requests

| Source | What happens? | Risk |
|---|---|---|
| User clicks a button twice | Two HTTP requests submit the same proposal | Creates two actions without an atomic claim |
| Client retries on timeout | Server already committed, but response was lost | Re-executes an already succeeded action |
| Gateway/load balancer retry | Request is resent to another instance | An in-JVM lock cannot stop it |
| Message queue redelivery | Consumer sees the same event multiple times | Duplicate side effects after crash or visibility timeout |
| Model re-invokes the tool | Model misses or misunderstands the tool response | Callback runs again on a later round |
| Model emits multiple tool calls | Two calls target the same proposal in one assistant reply | Two executions inside the same batch |
| Human approval replay | Same paused reply and decision are resumed twice | Tool runs again |
| Worker restart/failover | A new job picks up old work | Resends command to an external service |
| Multi-layer retries | HTTP, service, and workflow each retry independently | Execution count multiplies |

Do not expect the model's `parallelToolCalls` setting to solve duplication. It governs whether the model emits multiple tool calls in a single response, not transaction synchronization or business-system idempotency.

## 3. Distinguishing Idempotent Operations from Idempotent Transport

A resent HTTP request is not always a **new business intent**. Each layer may have its own ID:

| ID | Purpose | Suitable as the sole idempotency key? |
|---|---|---|
| HTTP request ID | Correlates one transport attempt | No, if retries mint a fresh request ID |
| Conversation ID | Groups multiple dialog turns | No: too broad, many actions share one conversation |
| Model tool-call ID | Matches a tool request to its response | Insufficient: model may mint a new ID when re-proposing |
| Workflow ID | Groups a long-running process | Often too broad if the workflow has multiple side effects |
| Proposal ID | Identifies a specific server-stored action | Often suitable when one proposal executes at most once |
| Business operation ID | Identifies an immutable execution intent | Best choice when scope is explicit |

To deduplicate reliably, **the application generates the operation ID** when creating the intent and persists it durably. Retries reuse that ID. To perform a second action, mint a new operation ID—even if amount, recipient, and payload match.

`ToolCall.id()` generated by the model/provider is helpful for conversation history, yet a regenerated model response can emit a different ID for the same intent. Therefore, never treat a tool-call ID as the unique key for financial side effects.

## 4. A Safe Idempotent Flow

```mermaid
flowchart TD
    A[User request / model tool call] --> B[Load server-side proposal]
    B --> C[Authenticate caller + authorize resource]
    C --> D[Build scoped operation key + fingerprint]
    D --> E{Atomic claim in execution ledger}
    E -->|New| F[Validate current business state]
    F --> G[Commit business effect + outcome atomically]
    G --> H[Persist SUCCEEDED]
    H --> I[Return receipt]
    E -->|Existing same fingerprint, SUCCEEDED| J[Replay stored receipt]
    E -->|Existing same fingerprint, PROCESSING| K[Wait boundedly or return IN_PROGRESS]
    E -->|Existing different fingerprint| L[Reject KEY_REUSE_CONFLICT]
    F -->|Stale / unauthorized / invalid| M[Reject without side effect]
```

The diagram above illustrates **writes within a single local transaction**. If the side effect calls a bank or email provider, a local database transaction and an external API cannot share a standard ACID transaction. You need a state-driven variant with downstream idempotency keys and reconciliation (covered below).

Two critical boundaries:

1. **Intent verification:** the same key with a different payload must be rejected.
2. **Concurrency control:** two requests carrying the same key must never both pass the "not yet run" check and execute the side effect.

Issuing a `SELECT` to check for duplicates followed by an `INSERT` without a unique constraint or lock is **unsafe** against race conditions.

## 5. Scoping Keys by Business Context

An idempotency key should carry an explicit scope:

```text
tenantId + actionType + businessOperationId
```

For example:

```text
tenant-08 / payments_execute_refund / proposal-rf-173
```

In a multi-tenant system, never let tenant A's `proposal-rf-173` key collide with tenant B's records. When a single proposal triggers multiple distinct side effects, include `actionStepId` or `effectType` to separate each step.

```java
public record ActionIdentity(
        String tenantId,
        String actionType,
        String operationId
) {
    public ActionIdentity {
        if (tenantId == null || tenantId.isBlank()
                || actionType == null || actionType.isBlank()
                || operationId == null || operationId.isBlank()) {
            throw new IllegalArgumentException("Missing action identity");
        }
    }
}
```

The IDs in this example must come from a **server-stored proposal/operation and authenticated caller**, never from a model-fabricated instruction like "use key X."

**Wrong:** generating a new UUID **on every retry**. Each retry then carries a different key and the system misses the duplicate.

**Also wrong:** using `userId` or `conversationId` alone as the key. Such keys falsely block legitimate follow-up actions by the same user.

## 6. Binding the Key to a Payload Fingerprint

Reusing the same key while changing the payload represents a different action and must not be treated as a retry.

For example:

```json
{
  "operationId": "proposal-rf-173",
  "paymentId": "PAY-77",
  "amount": "250000.00",
  "currency": "VND",
  "reason": "DUPLICATE_CHARGE"
}
```

If a subsequent request keeps `operationId` but changes `amount` to `500000.00`, the system must return `IDEMPOTENCY_KEY_REUSED` or HTTP `409 Conflict` per the API contract.

You can store the fingerprint as a SHA-256 hash of the command's **canonical form**:

```text
fingerprint = SHA-256(
  canonicalJson({actionType, paymentId, amount, currency, reason})
)
```

Define canonicalization rules explicitly:

- Sort object keys when field order has no semantic meaning.
- Normalize currency formatting and `BigDecimal` scale per policy (e.g., two decimal places); do not treat `250000.0` and `250000.00` as different when the domain considers them equivalent.
- For ordered lists, **preserve order**; sort only genuinely unordered sets.
- Exclude per-attempt metadata such as receive timestamps or trace IDs from the hash.
- Include every field affecting the side effect in the fingerprint, including scope, resource, and expected version where relevant.

Fingerprints verify **request equivalence**, not authorization. Always check permissions separately, even when replaying a completed result from the ledger. Avoid logging raw payloads or fingerprints alongside sensitive details unnecessarily.

## 7. Using an Execution Ledger as the Source of Truth

An execution ledger records **action state** rather than a mere `alreadyProcessed` boolean.

| Column | Purpose |
|---|---|
| `tenant_id`, `action_type`, `idempotency_key` | Scoped unique key |
| `request_fingerprint` | Detects same key with altered arguments |
| `status` | `PROCESSING`, `SUCCEEDED`, `RETRYABLE`, `UNKNOWN`, or `FAILED_FINAL` |
| `result_json` or `receipt_id` | Replays the recorded execution result |
| `external_operation_id` | Reconciles with downstream services |
| `created_at`, `updated_at` | Tracks lifecycle |
| `lease_owner`, `lease_until` | Reclaims stalled tasks cleanly |
| `expires_at` | Retention and key cleanup policy |
| `last_error_code` | Diagnostics without storing stack traces or secrets |

These statuses are an **application-designed contract**, not a built-in Spring AI enum.

```mermaid
stateDiagram-v2
    [*] --> PROCESSING: atomic claim NEW
    PROCESSING --> SUCCEEDED: local commit succeeds
    PROCESSING --> RETRYABLE: confirmed no side effect
    PROCESSING --> UNKNOWN: side effect outcome uncertain
    PROCESSING --> FAILED_FINAL: non-retryable failure recorded
    RETRYABLE --> PROCESSING: safe retry claim
    UNKNOWN --> SUCCEEDED: reconciliation confirms completed
    UNKNOWN --> RETRYABLE: reconciliation confirms not executed
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
```

**Never** transition automatically from `UNKNOWN` to `RETRYABLE` merely because a request timed out. Downstream may have committed and lost the response.

## 8. Enforcing Uniqueness in the Database

With PostgreSQL, use a unique constraint or composite primary key:

```sql
CREATE TABLE tool_action_ledger (
    tenant_id            text NOT NULL,
    action_type          text NOT NULL,
    idempotency_key      text NOT NULL,
    request_fingerprint  char(64) NOT NULL,
    status               text NOT NULL,
    result_json          jsonb,
    external_operation_id text,
    lease_until          timestamptz,
    created_at           timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at           timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, action_type, idempotency_key)
);
```

An execution attempt tries to acquire the claim:

```sql
INSERT INTO tool_action_ledger (
    tenant_id, action_type, idempotency_key,
    request_fingerprint, status
) VALUES (
    :tenantId, :actionType, :operationId,
    :fingerprint, 'PROCESSING'
)
ON CONFLICT (tenant_id, action_type, idempotency_key)
DO NOTHING;
```

The application inspects the inserted row count:

- **1 row:** this is the first claim; proceed with the transaction's business branch.
- **0 rows:** a scoped key already exists; read the existing record, verify fingerprint and status, and choose replay, conflict, or in-progress.

Unique constraints synchronize across multiple instances. In-JVM `synchronized` blocks or `ConcurrentHashMap` cannot replace them across multiple pods, cross-worker retries, or application restarts.

## 9. Same Transaction for Claim, Local Side Effect, and Receipt

When the side effect only mutates data inside **the same database**, a strong design runs the claim, domain update, and receipt write in **one transaction**.

Illustrative service using `JdbcTemplate` and an application `ProposalRepository`:

```java
@Service
public class EnrollmentExecutionService {

    private final JdbcTemplate jdbc;
    private final ProposalRepository proposals;
    private final ActionLedgerReader ledger;
    private final ObjectMapper json;
    private final EnrollmentAuthorization authorization;

    // Constructor injects the dependencies above.

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public EnrollmentReceipt execute(
            String proposalId, CallerContext caller) {

        EnrollmentProposal proposal = proposals
            .findByIdAndTenantId(proposalId, caller.tenantId())
            .orElseThrow(ProposalNotVisibleException::new);

        authorization.requireCanExecute(caller, proposal);

        String action = "enrollments_execute_change";
        String key = proposal.operationId();
        String fingerprint = proposal.commandFingerprint();

        int claimed = jdbc.update("""
            INSERT INTO tool_action_ledger (
                tenant_id, action_type, idempotency_key,
                request_fingerprint, status
            ) VALUES (?, ?, ?, ?, 'PROCESSING')
            ON CONFLICT (tenant_id, action_type, idempotency_key)
            DO NOTHING
            """,
            caller.tenantId(), action, key, fingerprint);

        if (claimed == 0) {
            ActionRecord existing = ledger.require(
                caller.tenantId(), action, key);

            if (!fingerprint.equals(existing.requestFingerprint())) {
                throw new IdempotencyConflictException();
            }

            if (existing.status() == ActionStatus.SUCCEEDED) {
                return json.readValue(
                    existing.resultJson(), EnrollmentReceipt.class);
            }

            throw new ActionAlreadyProcessingException(key);
        }

        if (proposal.status() != ProposalStatus.APPROVED
                || proposal.isExpired()) {
            throw new StaleProposalException();
        }

        int updated = jdbc.update("""
            UPDATE enrollment
               SET class_id = ?, version = version + 1
             WHERE id = ?
               AND tenant_id = ?
               AND version = ?
               AND status = 'ACTIVE'
            """,
            proposal.targetClassId(),
            proposal.enrollmentId(),
            caller.tenantId(),
            proposal.expectedVersion());

        if (updated != 1) {
            throw new StaleProposalException();
        }

        EnrollmentReceipt receipt = new EnrollmentReceipt(
            key, proposal.enrollmentId(), proposal.targetClassId());

        jdbc.update("""
            UPDATE tool_action_ledger
               SET status = 'SUCCEEDED',
                   result_json = CAST(? AS jsonb),
                   updated_at = CURRENT_TIMESTAMP
              WHERE tenant_id = ?
                AND action_type = ?
                AND idempotency_key = ?
            """,
            json.writeValueAsString(receipt),
            caller.tenantId(), action, key);

        return receipt;
    }
}
```

**This is illustrative design code**, assuming application-built `ProposalRepository`, `ActionLedgerReader`, and domain exceptions. In real projects, handle Jackson checked exceptions or wrap serialization in a helper with an explicit contract. Also mark the proposal as `EXECUTED` inside the same transaction and verify affected row counts per policy.

Core insight: if the business update fails with a **runtime exception**, the transaction rolls back the claim too. If it succeeds, both the ledger and enrollment record commit together. In PostgreSQL, a concurrent request contending on the same unique key waits for the lock; under `READ COMMITTED`, once committed it reads the receipt and replays it instead of running the side effect twice.

Never catch exceptions inside the transaction and return `SUCCESS`. Spring rolls back by default on `RuntimeException`/`Error`; if domain exceptions are checked, configure rollback rules accordingly. Avoid self-invocation that bypasses the `@Transactional` Spring proxy.

## 10. What Should a Duplicate Return While `PROCESSING`?

Duplicates should not always block indefinitely. Valid policies include:

| Situation | Possible response | Requirement |
|---|---|---|
| First request already succeeded | Return stored receipt | Must match fingerprint and check permissions |
| First request still running | `IN_PROGRESS` / HTTP `202`, with operation reference | Status lookup API available |
| First request running, short duration | Wait boundedly then replay receipt | Explicit deadline; never block threads indefinitely |
| Same key, different payload | `409 Conflict` | Never execute a second side effect |
| Action rejected by business rules | Return stored terminal status | Clear `FAILED_FINAL`/`REJECTED` definition |
| Downstream outcome unclear | `UNKNOWN` / `PENDING_RECONCILIATION` | Never issue a new command blindly |

With the local transaction pattern above, a `PROCESSING` row may not be visible to another transaction until commit. For long workflows or network calls, **separate durable claim from execution** with explicit leases/outboxes; duplicates can then observe `PROCESSING` and receive `202`. Never mix these two models carelessly.

## 11. Separating the Execution Ledger from `ToolCallback`

Keep the callback thin: extract the proposal ID and caller, then delegate to the service responsible for idempotency.

```java
@Component
public class EnrollmentTools {

    private final EnrollmentExecutionService execution;

    public EnrollmentTools(EnrollmentExecutionService execution) {
        this.execution = execution;
    }

    @Tool(
        name = "enrollments_execute_change",
        description = "Apply an approved class change proposal; "
            + "each proposal takes effect at most once.",
        requiresConfirmation = true
    )
    public EnrollmentReceipt executeChange(
            @ToolParam(description = "Server-generated proposal ID")
            String proposalId,
            ToolContext toolContext) {

        CallerContext caller = (CallerContext)
            toolContext.getContext().get("caller");

        if (caller == null) {
            throw new AccessDeniedException("Missing trusted caller context");
        }

        return execution.execute(proposalId, caller);
    }
}
```

`requiresConfirmation` only demands approval prior to execution. **It does not provide idempotency on its own.** If an approval is submitted twice, the callback can run twice; the execution service is what blocks duplicate side effects.

When accepting `proposalId` from the model, still load the proposal from the server, verify owner/tenant/approver, status, and the exact payload the user confirmed. Never let a model-supplied `idempotencyKey` bypass policy or "rotate keys" after the first call.

## 12. Repeated Tool Calls Differ from a New Business Intent

Distinguish four scenarios:

| Scenario | Same key? | Should another effect occur? |
|---|---|---|
| Model resends the same proposal in a later round | Yes | No duplicate side effect |
| User clicks confirm again on one proposal | Yes | No duplicate side effect |
| User creates a **new** proposal for an identical action | No | Possibly yes, per business policy |
| Two distinct tool calls in one batch target the same proposal | Yes | Single effect; consistent response for each call |

Do not use `ToolCall.id()` as the sole operation key. Two model responses can carry different IDs while pointing to the same existing proposal. Conversely, never merge two independent new proposals merely because their input JSON looks identical.

One way to key multiple steps inside a workflow:

```text
tenant / workflowId / actionStepId
```

For example, `send_invoice_email` and `charge_payment` must have distinct keys; retries of each step keep that step's key.

## 13. Models Can Emit Duplicate Tool Calls in the Same Response

Suppose the model responds with:

```json
[
  {"id":"call-1","name":"enrollments_execute_change",
   "arguments":"{\"proposalId\":\"P-42\"}"},
  {"id":"call-2","name":"enrollments_execute_change",
   "arguments":"{\"proposalId\":\"P-42\"}"}
]
```

Two distinct IDs still ask to execute **the exact same proposal P-42**. Deduplicating by `toolCallId` misses this. If the service keys on `P-42` with a unique constraint, only one mutation commits.

Spring AI's `ToolCallingManager` still needs to generate **two tool responses** for `call-1` and `call-2` to keep the tool request/response history valid. Never drop or merge away a tool result; deduplication occurs at the **business effect** level, not by deleting a message from the conversation protocol.

## 14. Replays After `ToolCallConfirmation`

Spring AI **2.1.0** supports `@Tool(requiresConfirmation = true)` and `ToolCallingManager.executeToolCalls(prompt, reply, decisions)`. When a response needs approval, the manager pauses before running any call in that response.

**Limitation to test:** the framework does not automatically prevent replays of a paused reply. If an application calls `executeToolCalls` twice with the same reply and an `ALLOW` decision, the callback can genuinely execute **twice**.

Application-layer design should:

1. Persist the paused reply server-side alongside `workflowId`/`proposalId` and state `PENDING_APPROVAL`.
2. On approval, verify the approver and each tool call; never trust a paused reply sent from the browser.
3. Record an `APPROVED` decision with compare-and-set or a transaction tied to the reply/operation ID.
4. Keep the execution service idempotent even if the resume step runs repeatedly.
5. On retry, return the saved status or receipt without repeating the side effect.
6. When denied, persist the resolved state too so a finalized denial cannot flip into an allow on replay.

`ToolCallDecisions.toolCallKeys(...)` uses the tool call ID when present and unique; if a provider omits IDs or duplicates them, it falls back to positional keys `#0`, `#1`. Those keys **map decisions to calls inside the reply**, not durable side-effect identities across restarts.

## 15. Never Rely Solely on Conversation State

Memory or conversation history helps the model know a tool already ran, yet history is **not a transaction barrier**:

- The model might miss a tool result due to a dropped connection or turn compaction.
- The model might proactively retry if unsure of the outcome.
- A new request might hit an instance that has not read the latest history.
- History might be replayed or restored from an earlier snapshot.

Enforce idempotency inside the domain service/database regardless of whether the model "remembers" the prior command. When handling a duplicate, still return a valid `ToolResponseMessage` format for the current call.

For read-only actions, re-running is safe regarding side effects though still costs latency/quota. Cache by user/tenant/scope with an appropriate TTL; there is no need to write an execution ledger row for every read query.

## 16. Local Transactions vs. External System Side Effects

When changes live inside **a single database**, you can commit the ledger and business data in one transaction. When a callback calls an external API (bank, email provider, tuition billing system), local `@Transactional` cannot roll back effects already committed outside.

Example:

```text
1. Local DB claim: PROCESSING
2. Send refund command to payment gateway
3. Gateway commits refund
4. Connection times out; app receives no response
5. Worker restarts and tries sending the command again
```

At step 4, the true outcome is **UNKNOWN**, not definitively `FAILED`. Retrying with a fresh key risks refunding twice.

To protect against this, pass the **same downstream idempotency key** and query status by operation ID if the provider supports it. If the provider lacks idempotency support, run reconciliation by transaction reference or an operational workflow to resolve uncertain states before retrying.

## 17. Outbox and Inbox for Asynchronous Processing

For event-driven or background-worker architectures:

```mermaid
sequenceDiagram
    autonumber
    participant API as Tool Callback
    participant DB as Local DB
    participant W as Outbox Worker
    participant EXT as External Service
    API->>DB: Commit proposal state + outbox event atomically
    DB-->>API: Accepted + operation ID
    W->>DB: Claim undelivered outbox event
    W->>EXT: Execute with stable operation key
    EXT-->>W: Outcome or timeout
    W->>DB: Persist receipt or UNKNOWN
    Note over W,EXT: Redelivery may happen; downstream must deduplicate
```

An **outbox** ensures writing local state and recording a send intent happen in the same transaction. An **inbox** or consumer deduplication ledger uses a unique message/business operation key to prevent duplicate processing when a broker redelivers.

A worker may resend because it missed an ACK. Thus an outbox **does not by itself deliver exactly-once side effects** if downstream lacks idempotency. Tests must cover redelivery and timeouts after downstream execution.

## 18. Leases and Crash Recovery

For long-running actions, a worker may claim `PROCESSING` and crash. Without recovery, the operation hangs forever. If another worker immediately reruns it, the first side effect may already have happened.

Typical design elements:

- `lease_owner` and `lease_until` showing who owns processing during a window.
- Monotonically increasing `attempt` or **fencing token** on ownership handoff if the target system can reject stale workers.
- Querying external operation status before reclaiming an uncertain task.
- Distinguishing `RETRYABLE` (verified **no** effect yet) from `UNKNOWN` (needs reconciliation).

**An expired lease does not prove a side effect never occurred.** It only signals the old worker no longer holds exclusive lease rights. Enforce downstream idempotency or reconciliation before resending commands.

## 19. Transactions and Rollbacks Must Be Tested Properly

Distinguish two failure timings:

**Failure before local commit.** For example, an enrollment version mismatch causes `StaleProposalException` before any external side effect. The transaction rolls back, including the ledger claim. Report the proposal stale; never force-commit stale payloads.

**Failure after commit before returning response.** The transaction succeeded. A retry with the same key must read `SUCCEEDED` from the ledger and replay the receipt without re-writing data.

In Spring Framework, `@Transactional` rolls back by default on unchecked `RuntimeException` and `Error`; checked exceptions require explicit rollback rules. Never wrap model calls, human approval waits, and external HTTP requests inside a single `@Transactional`; keep transactions short around local atomic state changes.

## 20. Designing API Responses for Duplicates

An execution API might define:

| Outcome | Illustrative HTTP | Meaning |
|---|---|---|
| First-time success | `200` or `201` | Returns new receipt |
| Duplicate retry after success | `200` with saved receipt | No re-execution |
| Command still running | `202 Accepted` | Enables status polling by operation ID |
| Same key, different fingerprint | `409 Conflict` | Rejects key reuse for a different command |
| Unauthorized caller | `403` or `404` per policy | Never leaks another caller's result |
| Expired proposal or stale version | `409` / `412` per API | Must create a new proposal |
| Uncertain downstream outcome | `202` with `UNKNOWN` status | Await reconciliation, issue no new command |

These illustrate application HTTP API design, **not** status codes assigned by Spring AI to tool results. Inside tool calling conversations, the callback can return an equivalent DTO for the model to interpret:

```json
{
  "status": "SUCCEEDED",
  "operationId": "proposal-rf-173",
  "receiptId": "refund-r-282",
  "alreadyProcessed": true,
  "message": "Action was already executed previously; not executing again."
}
```

`alreadyProcessed` merely helps the caller see the retry returned an existing result; it is not the condition the service relies on to decide whether to run side effects. Never let the model supply this field in arguments.

## 21. Three-Layer Testing Approach

| Layer | Goal | Appropriate tools |
|---|---|---|
| **Unit tests** | Key/fingerprint/status branching, authorization, business rules | JUnit 5, AssertJ, Mockito, fake clock |
| **DB integration tests** | Unique constraints, transactions, rollbacks, races, idempotent receipts | Spring Boot Test, JDBC/JPA, Testcontainers PostgreSQL |
| **End-to-end tool calling** | Model emits calls, callbacks run, reply/confirmation replays, accurate tool responses | Fake `ChatModel`, `ToolCallingManager`, stub callbacks, test app context |

Testing solely with Mockito that `paymentGateway.charge()` ran once **does not prove** two transactions across two instances racing for the lock are safe. Concurrency and unique constraints require integration tests against a production-compatible database.

Conversely, a DB integration test does not prove Spring AI's history retains matching tool response IDs across two duplicate calls. Test conversation protocol behavior separately.

## 22. Test 1 — Same Key, Same Payload, Two Sequential Calls

The first call creates a receipt; the second returns the same receipt while the database records only one effect.

```java
@Test
void duplicateSequentialRequestReturnsSameReceipt() {
    CallerContext caller = testCaller("tenant-a", "user-1");
    EnrollmentProposal proposal = approvedProposal("P-104");

    EnrollmentReceipt first =
        executionService.execute(proposal.id(), caller);

    EnrollmentReceipt second =
        executionService.execute(proposal.id(), caller);

    assertThat(second.operationId()).isEqualTo(first.operationId());
    assertThat(second.enrollmentId()).isEqualTo(first.enrollmentId());

    assertThat(enrollmentRepository.countChangeByOperationId(
        proposal.operationId())).isEqualTo(1);

    assertThat(ledgerRepository.countByBusinessKey(
        "tenant-a", "enrollments_execute_change",
        proposal.operationId())).isEqualTo(1);
}
```

This is an integration test skeleton using application fixtures/repositories. If your domain has no separate `change` table, assert version increments, state transitions, or actual transaction rows. Never assert only that two responses have matching text; assert the committed side effect.

**Important addition:** if the user's permissions are revoked after the first execution, a retry must not automatically return a receipt containing sensitive data. Re-check permissions before replaying, or return a redacted status per policy.

## 23. Test 2 — Same Key with Different Payload

When a key is reused for a different command, never return the old receipt as if it applied to the new command:

```java
@Test
void rejectsSameKeyWithDifferentFingerprint() {
    ActionIdentity identity = new ActionIdentity(
        "tenant-a", "payments_execute_refund", "refund-op-9");

    actionExecutor.execute(identity,
        fingerprintOf("PAY-77", "250000.00"), commandFor(250000));

    assertThatThrownBy(() ->
        actionExecutor.execute(identity,
            fingerprintOf("PAY-77", "500000.00"), commandFor(500000))
    ).isInstanceOf(IdempotencyConflictException.class);

    assertThat(refundRepository.countByOperationId("refund-op-9"))
        .isEqualTo(1);
}
```

`actionExecutor`, `fingerprintOf`, and `commandFor` are application fixtures/abstractions, not Spring AI APIs. This test must enter the duplicate-handling branch **before** calling downstream a second time.

## 24. Test 3 — Concurrent Duplicate Requests

Use multiple threads and a **real database** to force requests to contend on the same unique key:

```java
@Test
void concurrentDuplicatesCommitOnlyOneBusinessEffect()
        throws Exception {

    int callers = 12;
    ExecutorService pool = Executors.newFixedThreadPool(callers);
    CountDownLatch start = new CountDownLatch(1);

    try {
        List<Future<EnrollmentReceipt>> attempts = new ArrayList<>();
        for (int i = 0; i < callers; i++) {
            attempts.add(pool.submit(() -> {
                start.await();
                return executionService.execute("P-104", testCaller());
            }));
        }

        start.countDown();

        Set<String> receiptIds = new HashSet<>();
        for (Future<EnrollmentReceipt> attempt : attempts) {
            EnrollmentReceipt receipt =
                attempt.get(10, TimeUnit.SECONDS);
            receiptIds.add(receipt.operationId());
        }

        assertThat(receiptIds).containsExactly("operation-P-104");
        assertThat(ledgerRepository.countSuccessful("operation-P-104"))
            .isEqualTo(1);
        assertThat(enrollmentRepository.countCommittedChanges("P-104"))
            .isEqualTo(1);
    }
    finally {
        pool.shutdownNow();
    }
}
```

This example assumes the local-transaction path waits on the conflicting commit and replays the receipt. If your implementation returns `IN_PROGRESS` instead of waiting, adjust the assertions: requests may return `IN_PROGRESS`, then poll until `SUCCEEDED` using the same key; the core invariant remains **exactly one effect**.

To make concurrency tests effective:

- Do not wrap the entire test method in a single outer transaction causing workers to see stale snapshots.
- Each thread must invoke the service through the Spring proxy so `@Transactional` actually applies.
- Place barriers/latches **after claim and before commit** to force overlap rather than relying purely on timing luck.
- Repeat tests multiple times or inject faults when hunting rare races.
- Never use `Thread.sleep(...)` as proof that two transactions actually overlapped.

## 25. Test 4 — Post-Commit Timeout Before Returning Response

This is the most critical test case because the client has no idea the first request succeeded.

Scenario:

```text
1. Client sends operation-P-104.
2. Server commits class change + ledger SUCCEEDED.
3. Test proxy drops connection or throws before response reaches client.
4. Client retries the same operation-P-104.
5. Server reads ledger and returns saved receipt.
6. Assert only one class change was committed.
```

In integration tests, place the fault hook **after commit and before response serialization** at the HTTP/application boundary. Never throw an exception inside the transaction calling it a "post-commit timeout": throwing inside a transaction triggers rollback and tests a completely different scenario.

If the domain involves a payment gateway, query downstream status by operation ID after a timeout. A stub that always times out **before** processing the transaction is insufficient to test the case where the gateway committed but the client lost the response.

## 26. Test 5 — Crashes, Restarts, and Queue Replays

A multi-instance system must survive restarts:

- Claims are durably persisted; worker A dies while `PROCESSING`.
- Worker B inspects the ledger and lease and never auto-reruns if external outcome is uncertain.
- Outbox events redeliver after a worker sent successfully without committing its ACK.
- Consumers deduplicate by business operation ID.
- If downstream already committed, reconciliation transitions the ledger to `SUCCEEDED` without resending an action under a fresh key.

Use Testcontainers to restart the application context or worker inside tests; the database/outbox must persist across worker lifetimes. On external mock servers, retain received keys/operations across application restarts.

The expected outcome is **one effect** or an `UNKNOWN` status undergoing reconciliation—never blindly assuming `FAILED` and issuing a fresh command.

## 27. Test 6 — Replaying Spring AI Confirmation Decisions

Tests must faithfully reproduce the flow:

1. Fake model returns a `ChatResponse` containing a `ToolCall` to a `requiresConfirmation=true` tool.
2. `ToolCallingManager` pauses and signals awaiting decision; assert the callback **has not run**.
3. Application persists the paused reply server-side.
4. Approver is authenticated and an `ALLOW` decision is saved.
5. Call `executeToolCalls(prompt, savedReply, decisions)`.
6. Simulate the client resending the same approval or a worker resuming a second time.
7. Assert the execution ledger holds one `SUCCEEDED` entry and the side effect committed once.

Business-layer test example:

```java
@Test
void reusingApprovedProposalDoesNotRepeatSideEffect() {
    PausedReply paused = pausedReplyStore.require("pause-104");

    ToolCallDecisions decisions = ToolCallDecisions.of(
        ToolCallDecision.allow("call-104")
    );

    resumeService.resume(paused, decisions, approver);
    resumeService.resume(paused, decisions, approver); // duplicate replay

    assertThat(operationLedger.countSucceeded("operation-P-104"))
        .isEqualTo(1);
    assertThat(enrollmentRepository.countCommittedChanges("P-104"))
        .isEqualTo(1);
}
```

`resumeService` and `PausedReply` are application-built components. An implementation may reject the second resume right at the workflow state machine; that is also a valid outcome. Even so, **still** keep the service idempotent in case another direct path bypasses the resume guard.

Never accept a browser-submitted `ChatResponse` or arguments as the source of truth. Users can tamper with tools or payloads; load the paused reply from server storage.

## 28. Test 7 — Two Duplicate Tool Calls in the Same Assistant Response

A fake model can emit two calls targeting the same proposal with different tool call IDs:

```text
ToolCall(id=call-1, name=enrollments_execute_change, proposal=P-104)
ToolCall(id=call-2, name=enrollments_execute_change, proposal=P-104)
```

Tests verify:

- Both `ToolResponse` entries are created with matching IDs `call-1` and `call-2`.
- Business operation `P-104` commits only once.
- The second response reflects the already-processed result or in-progress state without creating a new side effect.
- If both calls sit in a batch requiring confirmation, neither executes before decisions arrive.

Never "fix" a test by omitting the second call's result from history. That breaks the tool request/response protocol expected by model providers.

## 29. Test 8 — Permissions, Tenants, and State Changes

Idempotency does not grant permissions to new requests. Having an existing key does not mean any caller knowing that key may view the receipt or replay the action.

Test cases:

| Case | Outcome |
|---|---|
| Same operation ID across tenants A and B | Scoped separately; never cross-reads receipts |
| Another user in the same tenant guesses the key | Cannot view result without resource permissions |
| Caller loses permission after first execution | Retry never leaks an unauthorized receipt |
| Proposal modified after approval | Fingerprint/digest mismatch; rejected |
| Resource version changed before commit | Stale/conflict; no write and not treated as duplicate success |
| Same key and payload, different action type | Two independent namespaces per policy |
| Valid key not owned by caller | Cannot claim or replay without authorization |

When retrying a `SUCCEEDED` operation, an implementation may return the saved receipt; always verify which fields the current caller is authorized to see. Return a minimal status code instead of sensitive details if permissions changed.

## 30. Test 9 — TTL, Key Expiration, and Ledger Cleanup

If the execution ledger is purged too early, an old request arriving after key eviction looks like a brand-new action and causes duplicate side effects.

Determine retention based on business requirements:

- Maximum window during which clients/gateways can retry.
- Maximum message queue redelivery window.
- Pause/resume and workflow recovery windows.
- Reconciliation, chargeback, audit, and financial record-keeping rules.
- How long downstream still recognizes the idempotency key.

No universal TTL fits every action. Financial operations may need to retain operation/receipt identifiers longer than cached responses. When purging sensitive payloads, keep a tombstone or business operation reference long enough to reject duplicates within the published retention window.

Tests should simulate clock advances rather than waiting in real time. After "expiration," verify the system rejects stale keys, requires a new operation, or still detects prior execution per policy—never accidentally re-executing the side effect.

## 31. Test 10 — Error Classification and Retry Policy

Not every failure is retryable:

| Status | Retry? | Condition |
|---|---|---|
| Validation error | No | Fix payload; requires an appropriate operation |
| Insufficient permissions | No | Authorization must be re-evaluated |
| Stale proposal | Never auto-retry old command | Create a new proposal and re-confirm |
| DB transaction rollback before commit | Possibly | Same key, bounded, with state check |
| Deadlock/serialization failure | Possibly | Bounded retry of full transaction with same key |
| HTTP timeout from external service | Never blindly | Query status / reuse downstream idempotency key |
| Already `SUCCEEDED` | Never rerun | Replay result |
| `PROCESSING` by active worker | Never run concurrently | Wait boundedly or return `IN_PROGRESS` |
| `UNKNOWN` | Not until reconciled | Wait for reconciliation |

Never let the model decide retry counts or mint new keys for retries. Apply retries at **a single clearly responsible layer** to avoid nested retries across HTTP clients, callbacks, advisors, and job queues.

## 32. Observing and Testing Real Execution Counts

An idempotency dashboard may track:

| Metric/event | Meaning |
|---|---|
| `tool.invocations` | Number of times callbacks were invoked |
| `business.operation.committed` | Number of side effects actually committed |
| `idempotency.duplicate_detected` | Requests sharing a key identified as duplicates |
| `idempotency.key_conflict` | Same key, mismatched fingerprint |
| `idempotency.in_progress` | Calls hitting an active operation |
| `idempotency.reconciled` | `UNKNOWN` operations resolved by reconciliation |
| `business.operation.failed` | Classified business/technical failures |

You can log `operationId` or `requestId` in access-controlled audit logs/traces, yet **never** attach unique IDs as high-cardinality metric labels. Use bounded dimensions like action type, workflow, and outcome for metrics.

In tests, compare **invocation count** against **committed count**. A test showing `tool.invocations = 5` and `business.operation.committed = 1` confirms deduplication works. Ensure metric recording reflects actual commits; incrementing a counter **before** commit will miscount rolled-back transactions.

## 33. Minimum Testing Matrix

| # | Scenario | Key assertion |
|---|---|---|
| 1 | Single valid request | One receipt, one effect |
| 2 | Sequential retry, same key/payload | Same receipt, effect count stays 1 |
| 3 | Same key, different payload | Conflict, effect count stays 1 |
| 4 | 10–20 concurrent requests | Single winner; others replay or see pending |
| 5 | Timeout before commit | Zero effects; safe retry if policy allows |
| 6 | Timeout after commit | Retry replays result without re-running |
| 7 | Worker crash after claim | Lease/recovery creates no double effect |
| 8 | Broker redelivery | Consumer inbox deduplicates |
| 9 | Model repeats tool call with new ID | Existing business key still deduplicates |
| 10 | Two tool calls for same proposal in one reply | Two tool results, one effect |
| 11 | Replayed `ALLOW` confirmation | Never executes twice |
| 12 | Replayed `DENY` confirmation | Zero side effects |
| 13 | Another tenant's key | No cross-tenant read or write |
| 14 | Caller permissions revoked | No leaked receipt / no unauthorized execution |
| 15 | Expired proposal | Old approval cannot be reused |
| 16 | Ledger retention/TTL | Old operations are never accidentally re-run |
| 17 | External API timeout after processing | Reconciles or uses stable downstream key |
| 18 | Multi-layer nested retries | Bounded total attempts, still one effect |
| 19 | DB rollback/serialization failure | Controlled transaction retry, same key |
| 20 | App restart on same operation | Durable ledger and consistent result |

**Pass criteria:** not merely "no exception thrown," but proving final state, effect count, exact receipt, authorization, valid tool responses, and recovery behavior.

## 34. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `toolCallId` as business key | Model mints a new ID and command runs again | Use server-side proposal/business operation ID |
| Generating a new UUID on every retry | Every retry looks like a brand-new command | Preserve the key from the original intent |
| `SELECT` then `INSERT` without unique key | Both threads see "not yet present" | Unique constraint + atomic claim |
| In-JVM locking | Fails across multiple instances | Durable ledger in the database |
| Writing `SUCCEEDED` before side effect | May report success when nothing executed | Commit outcome atomically with the effect |
| Omitting payload fingerprint | Key reused with altered monetary amount | Compare canonical payload, reject conflicts |
| Accepting model-generated keys | Prompt injection easily invents fresh keys | Server owns operation identity |
| Treating timeouts as definite failures | Double charge/refund/email | Record `UNKNOWN` and reconcile |
| Wrapping external APIs in `@Transactional` | DB rollback does not undo remote effects | Downstream key / outbox / saga |
| Testing only Mockito `times(1)` | Misses races between concurrent transactions | Real DB integration tests + concurrent callers |
| Purging ledger too early | Old retries execute as new operations | Business-aligned retention/tombstones |
| Replaying cached receipts without authz | Leaks data after permission revocation | Re-authorize before replaying |
| Skipping tool response on duplicate calls | Corrupts conversation history | Emit one result per tool-call ID |

## 35. Spring AI Adoption Checklist

- Map **one business intent** to **one server-generated operation ID**.
- Pass `CallerContext` via `ToolContext`; never let the model pick identities or idempotency keys.
- Separate thin `@Tool` adapters from services managing transactions and ledgers.
- Define scoped keys: `tenant + action + operationId`.
- Canonicalize commands and store fingerprints; reject key reuse with mismatched payloads.
- Enforce unique constraints / atomic claims across instances.
- For local DB effects, commit the claim, domain update, and receipt in one transaction.
- For external effects, use downstream idempotency keys, outbox/inbox, and reconciliation.
- Implement an explicit state machine for `PROCESSING`, `SUCCEEDED`, `UNKNOWN`, `RETRYABLE`, and `FAILED_FINAL`.
- Check authorization both before execution **and** before replaying sensitive results.
- With `requiresConfirmation`, persist paused replies server-side and guard against replays in the application/service.
- Never use tool-call IDs or conversation IDs as the sole key across all actions.
- Retry with the same key under bounded policies; never let the model invent new commands when an outcome is uncertain.
- Test sequential calls, concurrency, post-commit timeouts, restarts, duplicate batches, and approval replays.
- Assert side effects in the database/downstream systems rather than counting method calls or final answers alone.
- Track duplicate detections and committed effects without putting operation IDs into metric labels.

## 36. Key Takeaways

- **Idempotency does not mean a callback is invoked only once**; it means the same intent can be retried without creating additional business effects.
- Spring AI creates and invokes tool calls, yet **does not automatically guarantee** idempotency for business tools.
- `ToolCall.id()` correlates requests and responses, not necessarily durable business operation identities.
- `@Tool(requiresConfirmation = true)` is an approval gate, not automatic protection against replaying `ALLOW` decisions.
- Use scoped keys, fingerprints, durable ledgers, and unique constraints to defeat sequential and concurrent duplicates.
- `@Transactional` protects local changes and does not roll back external HTTP side effects.
- Post-commit timeouts must be tested; outcomes may be **unknown**, not guaranteed failures.
- Duplicate requests may each require their own tool response even though only one business effect occurs.
- Tests must observe **actual effects**, receipts, authorization, and recovery—not just call counts.

When building tools capable of mutating data, treat duplicates as normal behavior in distributed systems. Design operation identity, execution states, and transactions first; then deliberately inject retries, races, crashes, and replays in tests. Only when every path preserves **at most one authorized effect per intent** can an assistant safely execute business actions even when models or infrastructure repeat calls.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — Tool Call Confirmation and replay prevention limits](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring Framework — Rollback Rules](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html)
- [PostgreSQL — INSERT and ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [OWASP API Security — Unrestricted Access to Sensitive Business Flows](https://owasp.org/API-Security/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/)

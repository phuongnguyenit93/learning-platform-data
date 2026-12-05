# Logging Executed Actions to Support Recovery

> **Module:** SPRING_AI_TOOL_CALLING · **Chapter:** Operations · **Reference version:** Spring AI **2.1.0**. This lesson guides designing **recoverable** audit trails for model-proposed actions via `@Tool`, `ToolCallback`, and `ToolContext`. The focus is determining **which action actually happened**, whether it was authorized, what business effect it produced, and how to resume after an incident.

## 1. A Successful Response Does Not Prove the Action Succeeded

Suppose an order-operations assistant has the `create_shipment(orderId)` tool. The model receives "Create a shipment for OD-1042" and proposes calling the tool. The application calls the shipping service; the service creates shipment `SHP-881`, but the network drops **after the service processed it and before the application received the response**. The user sees an error message and clicks retry. The model may generate a new tool call with a new ID. If the application runs it blindly again, the same order may end up with **two shipments**.

The recovery problem is answering accurately:

1. **Who** requested and who **approved** the operation?
2. Which tool and arguments did the model **propose**; did the application **accept** and **execute** them?
3. Did the external service **complete**, **definitely not complete**, or have an **unknown outcome**?
4. When a user/worker retries or the application restarts, can it **return the previous result**, **resume**, **reconcile**, or **require manual review**?
5. Can the questions above be answered **without trusting the model's claims** or reading expired debug logs?

Overarching principle: **a model-generated tool call is an intent; a business effect is only confirmed by the authoritative executing system**. `ChatClient.call().content()` may look like plausible text, yet is insufficient to prove a write action succeeded on an external service.

### Learning Objectives

After this lesson, you will be able to design logs for a tool call, distinguish traces / conversation history / business action ledgers, place idempotency keys properly, handle "failure windows" before and after external side effects, write a Spring AI tool passing trusted context, and build an evidence-backed recovery workflow.

## 2. Three Kinds of Trails Serving Three Different Questions

| Kind | Answers | Appropriate Mechanism | Limitation |
| --- | --- | --- | --- |
| **Observability: logs, metrics, traces** | How long did the tool call take, which span failed, which trace links `ChatClient` to the external service? | Spring AI Observability, Micrometer, tracing, logs with correlation IDs | Subject to sampling, TTL, possible loss; a finished span does not guarantee an external transaction committed |
| **Conversation / session history** | Which messages/tool results has the model seen and where should the conversation resume? | Spring AI 2.1 **Session Memory**, `SessionService`, `SessionRepository`, and advisors | Conversation events do not prove business state and do not replace duplicate-execution protection |
| **Durable action ledger** | Was the action authorized, which effect was recorded, may a retry re-execute? | Action table + append-only events, idempotency, outbox, state, and reconciliation | The application must design, maintain, and bind it at the domain boundary |

Spring AI 2.1 provides `spring.ai.tool` observations with `gen_ai.operation.name=execute_tool`, `spring.ai.tool.call.id` (model-supplied ID), and `spring.ai.tool.definition.name`. Attributes that may contain arguments/results are **disabled by default** via `spring.ai.tools.observations.include-content=false` to reduce data-exposure risks. Spans aid investigation, but **cannot replace recording a durable business event**. [1][2]

Spring AI 2.1 also introduces **Session Memory**: an append-only session event log supporting a JDBC repository and preserving conversation turns across multiple instances. Legacy `ChatMemory`/`MessageChatMemoryAdvisor` are deprecated in 2.1. Note: the legacy `JdbcChatMemoryRepository` could not store tool-call messages and `ToolResponseMessage`; if full tool history must be persisted, use Session Memory with the JDBC session repository. Even so, **even when Session Memory records "tool returned success", the domain system remains the ultimate source of truth**. [3][4][5]

## 3. Record **Intent, Authorization, Attempts, and Outcomes**

An action may move through the following states (these names are an **illustrative application design**, not a Spring AI enum):

```mermaid
stateDiagram-v2
    [*] --> REQUESTED: Model requests tool
    REQUESTED --> REJECTED: Invalid auth / schema / missing confirmation
    REQUESTED --> APPROVED: Validation and confirmation succeeded
    APPROVED --> QUEUED: Persist intent + outbox
    QUEUED --> RUNNING: Worker claims operation
    RUNNING --> SUCCEEDED: Service confirms commit
    RUNNING --> FAILED_FINAL: Service confirms no effect created
    RUNNING --> OUTCOME_UNKNOWN: Timeout / lost response
    OUTCOME_UNKNOWN --> SUCCEEDED: Reconciliation finds effect
    OUTCOME_UNKNOWN --> QUEUED: Verified no effect yet, retry allowed
    OUTCOME_UNKNOWN --> MANUAL_REVIEW: Cannot verify safely
    SUCCEEDED --> COMPENSATED: Separate compensating action confirmed
```

**Do not conflate:**

- `REQUESTED`: model returned a tool-call structure; not yet authorized to execute.
- `APPROVED`: application authenticated, authorized, and satisfied confirmation steps if required; no side effect created yet.
- `QUEUED`: intent is durably persisted so a worker can process it.
- `RUNNING`: an execution attempt started; does **not** prove completion.
- `SUCCEEDED`: result or proof obtained from the authoritative system (e.g., an existing provider reference).
- `FAILED_FINAL`: conclusive proof that no side effect occurred; distinct from network errors.
- `OUTCOME_UNKNOWN`: request may have arrived and executed, but the application lacks sufficient proof; **never transition automatically to FAILED_FINAL**.
- `COMPENSATED`: a compensating action completed; does not mean history was erased or the world reverted to the exact prior state.

Events should be **appended**, never updating or deleting old rows to "clean up" history. A current-state table can be updated as a **projection** for fast reads; the immutable-by-design event log preserves sequence and transition reasons.

## 4. Identifiers: Distinguishing Model-Generated from Application-Owned

| ID | Origin | Used For | Suitable as Duplicate-Execution Lock? |
| --- | --- | --- | --- |
| `session_id` / `conversation_id` | Application | Grouping conversation turns, restoring context | **No**; one session contains many actions |
| `turn_id` | Application | Identifying an accepted request turn | **Insufficient** if that turn triggers multiple actions |
| `tool_call_id` | Model/provider | Correlating a tool-call proposal with `ToolResponseMessage` and spans | **No**; retries may generate different IDs |
| `action_id` | **Application**, persisted durably | Identifying **one specific business intent**; preserved across retries | **Yes**, when bound to exact intent and a unique constraint |
| `attempt_id` | Application/worker | Distinguishing each outbound call attempt to the external service | **No**; each retry creates a new attempt |
| `trace_id` / `span_id` | Tracing infrastructure | Linking `ChatClient` → tool → service legs | **No**; traces usually change across retries |
| `provider_reference` | Domain service | Evidence/coordinates for reconciling outcomes (e.g., shipment ID) | Used for reconciliation lookups, per provider contract |

**Key design rule:** `action_id` must belong to **a single business action** and be generated/persisted **by the backend** before any side effect occurs. If the same action is retried, reuse `action_id`; if the user intentionally requests a genuine second action, generate a new `action_id`. One conversation turn can contain multiple actions, and each action can have multiple attempts. **Never use raw model JSON or `tool_call_id` as the sole source of an idempotency key.**

Also bind `tenant_id`, `operation`, `logical_key`, and a canonicalized parameter digest. An `action_id` previously used with `orderId=OD-1042` and retried with `orderId=OD-2048` must be rejected as an **intent conflict**, never returning a cached old result by mistake.

### Minimal Event Record Example

```json
{
  "eventId": "3e1778e3-ff03-4b31-a1eb-6d149e932476",
  "actionId": "8fd5b93f-8ec8-4fe2-b1a5-003da426eb1d",
  "sequence": 4,
  "eventType": "OUTCOME_UNKNOWN",
  "occurredAt": "2026-11-27T08:12:34Z",
  "tenantId": "tenant-42",
  "actorId": "operator-7",
  "sessionId": "session-991",
  "turnId": "turn-14",
  "toolCallId": "call_R2x",
  "toolName": "create_shipment",
  "attemptId": "attempt-02",
  "traceId": "7d1f0f6eac25b4d41b5801fa4c79a881",
  "argsDigest": "sha256-of-canonical-validated-args",
  "errorCode": "UPSTREAM_READ_TIMEOUT",
  "providerReference": null,
  "resultSummary": "Request sent; effect not yet verified"
}
```

The sample values merely illustrate an **application-defined audit schema**; `argsDigest` denotes hashing canonicalized arguments, not an automatic hash generated by Spring AI. For low-cardinality domains, plain hashes can be brute-forced; if matching without exposing values is required, consider a keyed HMAC.

## 5. Designing a Durable Action Store

At minimum, include an **action identity record**, an **append-only event log**, and if processed asynchronously, an **outbox**. Simplified PostgreSQL example:

```sql
CREATE TABLE action_registry (
    action_id          uuid PRIMARY KEY,
    tenant_id          text NOT NULL,
    logical_key        text NOT NULL,
    operation          text NOT NULL,
    args_digest        text NOT NULL,
    state              text NOT NULL,
    provider_reference text,
    updated_at         timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, logical_key)
);

CREATE TABLE action_event (
    event_id       uuid PRIMARY KEY,
    action_id      uuid NOT NULL REFERENCES action_registry(action_id),
    sequence_no    bigint NOT NULL,
    event_type     text NOT NULL,
    actor_id       text,
    session_id     text,
    turn_id        text,
    tool_call_id   text,
    attempt_id     text,
    trace_id       text,
    error_code     text,
    occurred_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (action_id, sequence_no)
);

CREATE TABLE action_outbox (
    message_id    uuid PRIMARY KEY,
    action_id     uuid NOT NULL REFERENCES action_registry(action_id),
    event_type    text NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    claimed_at    timestamptz,
    delivered_at  timestamptz
);
```

This is **illustrative DDL** for the lesson, omitting full operational indexes, retention policies, tenant foreign keys, and lock/lease mechanics. In a real application, `action_registry` may add `version` (optimistic locking), `next_retry_at`, `lease_owner`, `lease_until`, `last_error_code`, and reconciliation deadlines.

**Four data invariants to maintain:**

1. Within the same tenant and `logical_key`, only **one** logical action can be created. The DB unique constraint must be the final gate, never an in-memory "check-then-insert".
2. Every state transition must **append the corresponding event** and update the projection in **the same DB transaction**. Allocate `sequence_no` while holding a lock or via a collision-free mechanism.
3. Never record `SUCCEEDED` merely because of `HTTP 200` or the model claiming success; verify response semantics and provider-side commit status.
4. Logs must suffice for recovery and reconciliation, yet never casually store tokens, prompt bodies, passwords, PII, or raw sensitive payloads.

**Who may modify the ledger?** Only the server-side domain layer running under an authorized service identity; the model may only *propose* tools via schema. To protect audit trails, configure DB roles restricting updates/deletes on `action_event`, backups, and tamper-resistance policies, or stream events to a change-controlled append-only store.

## 6. Passing Trusted Context into `@Tool` in Spring AI 2.1

In Spring AI 2.1, `ChatClient` auto-registers `ToolCallingAdvisor` and uses `ToolCallingManager` to resolve `ToolCallback`s, execute tools, return results to the model, and loop as needed. Low-level `ChatModel.call()` **does not auto-execute** tools. Thus when using `ChatClient`, the most reliable point to record business audits is **directly inside the tool/service execution layer**, before and after side effects; advisor observation alone cannot confirm external commits. [1][6]

Below, `ShipmentActions` and `ShipmentReceipt` are **application-implemented domain classes**. Durable trail persistence and retry deduplication reside inside `ShipmentActions.createOnce(...)`, **not provided automatically by Spring AI**.

```java
import java.util.Map;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.chat.model.ToolContext;

record ShipmentReceipt(String shipmentId, String state) {}

final class ShipmentTools {
    private final ShipmentActions actions;

    ShipmentTools(ShipmentActions actions) {
        this.actions = actions;
    }

    @Tool(
        name = "create_shipment",
        description = "Create a shipment for an order approved by the user"
    )
    public ShipmentReceipt createShipment(
        @ToolParam(description = "Order ID requiring shipment creation")
        String orderId,
        ToolContext toolContext
    ) {
        Map<String, Object> trusted = toolContext.getContext();
        String tenantId = (String) trusted.get("tenantId");
        String actorId = (String) trusted.get("actorId");
        String actionId = (String) trusted.get("actionId");

        // createOnce must validate all 3 values, permissions, approval, and parameters.
        return actions.createOnce(actionId, tenantId, actorId, orderId);
    }
}
```

Once the **backend has issued an `actionId` and bound it to the confirmed action**, invoke:

```java
// Example: these variables come from the server-side auth session and action registry.
String finalAnswer = chatClient.prompt()
    .user("Create the confirmed shipment for order OD-1042.")
    .tools(new ShipmentTools(shipmentActions))
    .toolContext(Map.of(
        "tenantId", trustedTenantId,
        "actorId", authenticatedActorId,
        "actionId", persistedActionId
    ))
    .call()
    .content();
```

`.toolContext(...)` passes data to `@Tool` execution **without sending that context to the model**, making it suited for server-managed tenant, principal, and `actionId`. **Never take `actionId` from a model-generated argument** and treat it as authorized. When a single request can trigger **multiple distinct side-effecting operations**, never reuse one `actionId` across all tool calls: the server must bind each tool call to **its own approved action record** (for example via an execution-orchestrating layer or `ToolCallback` wrapper). [1]

`ShipmentActions.createOnce` must enforce authorization, action state, and provider reconciliation. The sample illustrates a **synchronous execution path** with idempotency returning `ShipmentReceipt` once the provider confirms. When using an **asynchronous outbox** as described later, the tool should immediately return **action ID + status `QUEUED`/`PENDING`**, letting the UI poll status or receive notifications when the worker completes; never return `SUCCEEDED` prematurely. The sample does not represent an out-of-the-box authorization framework; it shows the exact boundary between Spring AI and domain code. In a real deployment, missing any context key must **fail closed**; verify `tenantId` from the server-side security principal and ensure `orderId` belongs to that tenant.

### Why Not Put Auditing Only Inside an `Advisor`?

An advisor can observe model responses, measure turns, and log "the model requested `create_shipment`". However, an advisor cannot know by itself whether the provider request committed. Spring AI 2.1 allows custom advisors inside the loop (order greater than `ToolCallingAdvisor.DEFAULT_ORDER`) to observe each round. For data-mutating operations, you must still write the **action ledger at the transaction boundary / service adapter**. [6]

When using custom `ToolCallback`s or wrappers, placing auditing around `call(input, ToolContext)` works well for many tools; still, avoid recording `SUCCEEDED` just because a callback **returned the string** "OK" without verifying business postconditions.

## 7. Record Intent First, Execute with Duplicate Locks, Reconcile Later

The core technique is **durable intent + idempotent execution + reconciliation**.

```mermaid
sequenceDiagram
    participant A as Application
    participant DB as Action ledger + Outbox
    participant W as Worker/Tool service
    participant P as Shipping service
    A->>DB: TX: create APPROVED action + outbox
    DB-->>A: durable action_id
    W->>DB: Claim outbox; append ATTEMPT_STARTED
    W->>P: createShipment(orderId, idempotencyKey=action_id)
    P-->>W: shipmentId=SHP-881
    W->>DB: TX: append SUCCEEDED, update projection
    W-->>A: Read ShipmentReceipt from ledger
    Note over W,P: If response lost: transition to OUTCOME_UNKNOWN
    W->>P: Query by action_id / business key
    P-->>W: Authoritative status
    W->>DB: Append RECONCILED_* or MANUAL_REVIEW
```

### 7.1. Processing Logic for a Single Action (Pseudocode)

```text
createOnce(actionId, tenantId, actorId, validatedArgs):
  assert authenticated actor and approved business intent
  begin DB transaction
    action = SELECT ... FOR UPDATE WHERE action_id = actionId
    reject if tenant/operation/argsDigest differ
    if action.state == SUCCEEDED:
        return saved business receipt (do not call provider)
    if action.state == OUTCOME_UNKNOWN:
        return REQUIRES_RECONCILIATION (do not resend blindly)
    if state is REJECTED, FAILED_FINAL or MANUAL_REVIEW:
        return domain error / operator escalation
    atomically claim action for execution and record attempt
  commit

  try:
      result = provider.createShipment(
          validatedArgs, idempotencyKey = actionId
      )
      verify provider response means durable success
      begin DB transaction
        append SUCCEEDED with providerReference
        update action projection, persist safe result
      commit
      return safe result

  catch definite rejection (validated by provider contract):
      append FAILED_FINAL and reason code in DB transaction
      return domain failure

  catch timeout / lost connection / uncertain 5xx:
      append OUTCOME_UNKNOWN in DB transaction
      schedule reconciliation
      return "Verifying outcome" (do not automatically retry creating a new one)
```

This is **domain pseudocode**, not an API built into `ToolCallingManager`. A trickier case: the process may crash right after the provider commits yet **before appending `OUTCOME_UNKNOWN`**. Therefore, jobs scanning expired `RUNNING`/leases must treat them as **outcome unknown** and run reconciliation rather than assuming no request was sent.

**Single execution per action** must be protected against races via transactions, row locks/optimistic compare-and-set, and leases across multiple workers; never trust in-JVM locks. When using idempotency keys, verify whether the provider **actually guarantees** deduplication, key scope, key retention window, and how differing payloads with the same key are handled. Retries must use the **exact same key** and **exact same valid payload**.

### 7.2. Why Is the Outbox Important?

A local DB and an external system are two separate transactions. Writing `APPROVED` to the DB and only calling the provider directly lets the JVM crash before sending, with no worker knowing to resume. Calling the provider first and writing to the DB afterward can create an external effect with no durable trail.

A **transactional outbox** writes `action registry + action event + outbox message` in **a single DB transaction**, and workers poll the outbox to dispatch. This guarantees intent is never lost between DB commit and request dispatch, though it does **not** magically provide exactly-once delivery over the network. Workers may redeliver; the provider must support idempotency or the system must reconcile to prevent duplicate effects.

If the side effect lives **in the same database** as the ledger, you can update business data and append the audit event in **the same transaction**, committing or rolling back both together. Across multiple external systems, consider a **saga/compensating action**; undoing is a new controlled action with its own logs and approval rules.

## 8. Four "Failure Windows" and How to Recover

| Failure Point | Remaining State / Evidence | Recovery Action |
| --- | --- | --- |
| Before committing `APPROVED + outbox` | No durable action, nothing dispatched | Recreate intent only from a still-valid request after auth/approval; never assume a side effect happened |
| After outbox commit, before calling provider | `QUEUED`, zero attempts sent | Worker can dispatch using the stable `actionId` |
| After provider processed, before saving `SUCCEEDED` | Expired-lease `RUNNING` or `OUTCOME_UNKNOWN`; side effect may exist | **Query provider by idempotency/business key**; record reconciliation event, never blindly recreate if ambiguous |
| After saving `SUCCEEDED`, before returning to `ChatClient`/user | Durable `providerReference` and receipt exist | Return saved receipt; update conversation if needed; **never execute side effect again** |

**What if no reliable reconciliation exists?** If the provider supports neither idempotency nor querying an action by business key, a timeout might actually have succeeded. Mark `MANUAL_REVIEW` and require external verification; claiming "safe retry" is technically false.

**No automatic global rollback:** `@Transactional` only protects Spring-managed resource transactions; it cannot roll back an HTTP request already committed on an external system. Even with compensation, compensating actions can fail and must be audited as separate actions.

## 9. Recovery Workflow After Application Restart

An automated workflow can drive recovery from the **action ledger**, then decide what information belongs back in the conversation:

1. **Scan** actions in `QUEUED`, expired-lease `RUNNING`, `OUTCOME_UNKNOWN`, and incomplete outbox rows; filter by tenant and age policies.
2. **Reconcile** projections against append-only events; alert on sequence gaps, invalid states, duplicate logical keys, or ownerless actions.
3. For unsent `QUEUED`, **re-claim** atomically and dispatch. For expired-lease `RUNNING`, **never assume no side effect occurred**.
4. For `OUTCOME_UNKNOWN`, query the **source-of-truth system** using provider reference, idempotency key, or business key. Found → `SUCCEEDED`; confirmed nonexistent and policy permits → schedule retry; insufficient information → `MANUAL_REVIEW`.
5. For `SUCCEEDED`, read the durable receipt; when a user retries the same action, return **the same result** without triggering a new effect.
6. **Resume the conversation** only after real side effects are resolved. You can restore verified status messages from the ledger into the session as a verified tool result; avoid replaying a data-mutating `@Tool` again.
7. **Check postconditions** (e.g., at most one active shipment per order) and record reconciliation outcomes as new events. If duplicates are detected, trigger a separate authorized and audited remediation workflow.

A `SUCCEEDED` record must hold enough of a **safe receipt** to answer the user (such as shipment ID, status) or a reference key to reload it. A log line reading only "success" without knowing what object was created severely limits recovery.

### Operationally Meaningful Timeline Example

```text
08:12:30  action A1 REQUESTED, tool_call_id=call_101
08:12:30  A1 APPROVED, actor=operator-7, orderId digest=...
08:12:31  A1 QUEUED (transaction with outbox)
08:12:32  A1 ATTEMPT_STARTED, attempt=T1, trace_id=...
08:12:33  provider creates SHP-881
08:12:34  client timeout; A1 OUTCOME_UNKNOWN
08:14:00  reconciler queries provider using actionId A1
08:14:01  found SHP-881; A1 SUCCEEDED (reconciled=true)
08:15:00  user retries; model generates call_222
08:15:00  backend resolves existing A1 from logical business intent
08:15:00  returns SHP-881, external create count remains = 1
```

At `08:15:00`, the new `tool_call_id` does not create a new `actionId` because business logic determines the user is **retrying the same approved intent**. If the user intentionally wants a second shipment, that is a new intent requiring policy checks rather than letting deduplication silently misdecide.

## 10. Where to Record Trails in Spring AI 2.1?

### 10.1. Tool Loop and Audit Placement

`ToolCallingAdvisor` is auto-registered by `DefaultChatClient`, calls `ToolCallingManager` to execute `ToolCallback`s, and returns to the model. Hooks/inner advisors can observe each model tool-call response and each turn. Still, **the point of side-effect confirmation** must be determined in the **service adapter/callback** or via external reconciliation. [1][6]

If running `ChatModel.call()` directly, the application can use `ToolCallingManager` itself and manage the loop, but then **it must enforce logging and state transitions across all branches** (success, error, `returnDirect`, multiple tool calls, timeouts). Never replay tool results into a new `ChatClient` call without authorization checks.

For actions requiring approval, `@Tool(requiresConfirmation = true)` and Spring AI 2.1's confirmation mechanism can pause the tool loop pending a decision; the application must still **persist approval with actor, timestamp, scope, and binding to `actionId`** for recovery. [1][6]

### 10.2. Session Memory for Conversation Context Recovery

Spring AI 2.1 includes `Session Memory` with an append-only event log, `SessionAdvisors`, and a JDBC repository. Initialization example from docs:

```java
@Bean
ChatClient chatClient(ChatModel chatModel, SessionService sessionService) {
    return ChatClient.builder(chatModel)
        .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
        .build();
}

String answer = chatClient.prompt()
    .user("Status of the newly created shipment?")
    .advisors(SessionAdvisors.session("session-991"))
    .call()
    .content();
```

For the JDBC backend, the dependency is `org.springframework.ai:spring-ai-starter-model-session-jdbc`, alongside a configured `DataSource`; schema initialization outside embedded environments must be managed via appropriate migrations/properties. Note that `sessionId` must be allocated and bound to the user/tenant in the application—never share one global ID across everyone. [3][5]

**Do not confuse the two event types:** `SessionEvent` restores conversation progression and session state; `action_event` in this lesson is a domain record **designed by us**. A session event may indicate the model "received a tool result", while the order/shipping system is what confirms whether that result still exists or was reversed.

### 10.3. Correlation via Observations and Tracing

Recommended configuration to keep content private:

```yaml
spring:
  ai:
    tools:
      observations:
        include-content: false
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
```

Spring AI 2.1 observation keys include `spring.ai.tool.call.id`, `spring.ai.tool.definition.name`, and the `execute_tool <tool-name>` span. The application should attach `action_id`/`attempt_id`/`tenant_id` **in controlled form** to structured logs and **service** spans so traces link to the ledger. Do not use high-cardinality IDs as Prometheus metric labels; use them to query logs/traces and use aggregate metrics by `tool_name`/`outcome`. [2][7]

**Traces are an investigative tool; the ledger is the source for retry decisions.** If a span is missing due to sampling or exporter failure while `action_registry` shows `SUCCEEDED` and the provider reference is verified, never treat the action as unexecuted.

### 10.4. Tool Errors and Indeterminate Outcomes

Spring AI 2.1 wraps tool failures in `ToolExecutionException`; `ToolExecutionExceptionProcessor` can feed an error message back to the model or throw it to the caller. By default, a `RuntimeException` message may be sent to the model. Therefore, the domain layer must **persist the true state** (including `OUTCOME_UNKNOWN`) before sanitizing an error to return; never let the model see stack traces, SQL, credentials, or customer data. `spring.ai.tools.throw-exception-on-error=true` hands all tool errors to the caller to manage, without **turning** errors into automatic rollbacks. [1]

In particular, never classify every HTTP 5xx as "not succeeded": a 500 can occur **after** the provider already committed the effect, depending on the API contract.

## 11. Security, Integrity, and Storage Cost

Recovery logs often contain more sensitive information than ordinary operational logs. Practical designs should enforce:

- **Least useful data:** store tool code, action ID, business reference, digest/HMAC of canonicalized input, error code, state, timestamp, and authorized actor. Only store verbatim payloads in a dedicated encrypted vault when explicitly required for investigation.
- **Tenant and actor binding:** every recovery query, log export, and receipt replay must re-verify tenant/user. Guessing an `actionId` must never grant read or execution access.
- **Integrity:** append-only events, least-privilege DB roles, out-of-band tamper protection, backups, operator change controls, and optionally event hash chaining or WORM storage per compliance needs.
- **Recovery authorization:** operators may view redacted events; only the service identity may retry actions; compensating actions require separate permissions, approval, and auditing.
- **Retention:** retain the ledger long enough to cover client retry windows, provider idempotency retention, business disputes, and audit requirements; delete/anonymize personal data per policy rather than keeping it forever by default.
- **Error classification:** validation/403 errors must record `REJECTED`, definite no-effect errors record `FAILED_FINAL`, while lost results or network timeouts record `OUTCOME_UNKNOWN`.

If logs store `orderId` or email as a plain hash, attackers can still guess from small order-ID spaces. A well-managed keyed HMAC or field-level encryption is preferable when correlation and data protection are both needed.

## 12. Mandatory Tests to Trust Recovery Mechanics

Test with a fake service capable of injecting timeouts and "succeeded but dropped response"; verify **business postconditions** and event logs instead of only asserting the model's answer.

| Case | Fault Injection / Simulation | Pass Criteria |
| --- | --- | --- |
| A — Happy path | Provider returns `SHP-881` and confirms | `REQUESTED→APPROVED→...→SUCCEEDED`, receipt persisted, exactly one shipment created |
| B — Duplicate retry | Call same action 2–10 times, even with different tool call IDs | `provider_create_count = 1` (when provider/idempotency supports it); returns same receipt |
| C — Crash before dispatch | Commit outbox then kill worker | After restart, worker resumes processing and full events exist |
| D — Crash after provider commit | Provider creates shipment then drops response, kill app | Recovery verifies with provider, writes `SUCCEEDED`, no second creation |
| E — Ambiguous timeout | Provider supports neither lookup nor dedupe | `OUTCOME_UNKNOWN→MANUAL_REVIEW`, **never** retries blindly |
| F — Unauthorized | Actor does not own order | `REJECTED`, zero external side effects, logs leak no PII |
| G — Wrong payload with same actionId | First `OD-1042`, retry `OD-2048` | Rejects conflict, never returns wrong receipt |
| H — Contention | Two workers claim the same `actionId` | Only one worker owns execution; state/events never overwritten |
| I — Multiple tool calls | Model invokes 2 distinct actions in one turn | Two separate `actionId`s, results not swapped; same action dedupes properly |
| J — Failure after commit saved | `SUCCEEDED` committed but user response failed | Retry gets receipt from ledger; provider does not run again |
| K — Compensation | Creation succeeded then valid cancellation requested | Separate cancel action, `COMPENSATED` event, and cancellation proof |
| L — Model/runtime change | Same intent but model produces different tool name/ID | Backend maps intent and permissions properly; old action never repeats |

A high-value integration test has the fake adapter process a request successfully **yet deliberately throw a timeout before returning the response**. If the code marks `FAILED_FINAL` and resends automatically without checking idempotency, the test catches the duplicate side effect. Also test streaming requests: Spring AI 2.1 emits *partial* `ToolCallPart`s during streaming; never trigger side effects from partially streamed argument chunks. [1]

### Hands-On Exercise: Recording and Recovering a Shipment Creation

1. Define a `@Tool` calling a fake shipment service; pass `tenantId`, `actorId`, and `actionId` from the backend via `ToolContext`.
2. Create `action_registry` + `action_event` + `action_outbox`, persisting approval and intent in a single transaction.
3. Have the fake provider support `idempotencyKey=actionId`. Record attempt, call provider, persist provider reference once confirmed.
4. Inject "provider created shipment but client timed out"; restart the worker and run reconciliation.
5. Use a new `ChatClient` turn to ask for status; the result must be the saved `SHP-881` and **created shipment count remains 1**.
6. Trace by `actionId` from the audit record to attempt logs and `traceId`, confirming the answer does not require reading raw prompts or inferring from model prose.

**Self-check question:** If a trace shows "tool execute success" yet the ledger has no business reference and the HTTP response was lost, may the shipment creation tool be retried? **Not yet.** First reconcile against the source of truth and the provider's idempotency contract. A trace alone cannot confirm whether an effect committed or not.

## 13. Design Summary and References

The key to operating tool calling is recording **decisions**, **attempts**, and **effect evidence** as inspectable events. During incidents, the system must know when to **resume**, when it is **already done and should return the saved result**, and when to **reconcile**. `ToolContext` carries trusted identity/keys from the application, while `ToolCallingAdvisor` orchestrates the conversation; those components work alongside the action ledger and idempotency for safe recovery.

Official documentation (verified against **Spring AI 2.1.0**, Nov 27, 2026):

1. **[Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)**: application responsibilities, `@Tool`, `ToolCallback`, `ToolContext`, tool errors, confirmation, loops.
2. **[Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)**: `spring.ai.tool` span, `execute_tool`, `spring.ai.tool.call.id`, and sensitive content flags.
3. **[Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)**: append-only session event log, `SessionAdvisors`, `SessionService`, and JDBC starter.
4. **[Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)**: deprecation from 2.1, `JdbcChatMemoryRepository` limitations with tool messages.
5. **[Spring AI — Session JDBC Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html)**: `AI_SESSION`, `AI_SESSION_EVENT`, and event persistence mechanics.
6. **[Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)**: tool loop, hooks/advisors, confirmation, `returnDirect`.
7. **[Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)**: 1.x/2.x differences and changes in tool calling observation names/attributes.

> **Scope of responsibility:** The `action_registry`/`action_event`/`action_outbox` tables, states, `ShipmentActions`, and the entire reconciliation workflow here are an **application design proposal**. Spring AI does not provide an out-of-the-box "exactly-once execution + undo" system for arbitrary external services.

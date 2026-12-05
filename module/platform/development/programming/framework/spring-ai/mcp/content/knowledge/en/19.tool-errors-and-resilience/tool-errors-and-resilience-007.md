# Handling Unknown Outcomes When Connections Drop After Sending a Request

## 1. The Problem: Does No Response Mean Not Executed?

In a **Spring AI MCP** application, a `ChatClient` can use tools from an **MCP Server** to read data, create orders, or perform a business action. Suppose a user has confirmed cancelling order `A123`; the model proposes calling `cancel_order`, and the MCP Client sends `tools/call`. Immediately afterward, the HTTP connection drops or the STDIO MCP Server process suddenly loses communication.

The MCP Host observes only one thing: **no reliable final result was received**. It cannot conclude the order was cancelled, nor can it claim the command never ran.

In reality, there are at least three possibilities:

- The request never reached the MCP Server; no action happened.
- The server received it and is still processing; the action may finish after the host times out.
- The server persisted changes to the database or succeeded with an external service, yet the response was lost on the return path.

If the host automatically calls `cancel_order` again on timeout, the user could suffer **two refund slips**, **two shipment dispatches**, **double bookings**, or **double execution of a non-idempotent action**. Conversely, if the host treats a timeout as a definitive failure and says "order was not cancelled", that answer can also be wrong.

This lesson belongs to the **Tool Error Handling and Resilience** chapter in the **SPRING_AI_MCP** module. The focus is on **unknown outcomes** after a request has been or may have been sent, **state reconciliation**, applying **idempotency**, and returning truthful replies to `ChatClient`.

### Objectives

After completing this lesson, you will be able to:

1. Distinguish request not sent, request sent, server received, business committed, and client received result.
2. Explain why TCP/HTTP disconnects, timeouts, dropped SSE streams, or STDIO crashes **do not prove** a write task was never executed.
3. Classify outcomes into `SUCCESS`, `DEFINITIVE_FAILURE`, `IN_PROGRESS`, and `UNKNOWN` from the **host's perspective**.
4. Decide when to retry read-only tools, when an **operation ID / idempotency key** is required, and when to stop.
5. Design a read-only MCP tool to reconcile state after connectivity recovers.
6. Distinguish Streamable HTTP/SSE stream resumption from the business guarantee of "executing once".
7. Build Spring service scenarios, database schemas, and test matrices for side-effecting actions.
8. Keep control in the host/backend rather than letting the LLM guess outcomes or retry unboundedly.

## 2. A Request Has Multiple Checkpoints, Each Proving Something Different

### 2.1. Typical Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as ChatClient / Host
    participant C as MCP Client
    participant N as HTTP or STDIO transport
    participant S as MCP Server
    participant B as Spring Service / Database
    U->>H: Confirm request to cancel order A123
    H->>H: Check permissions, confirmation, and operation key
    H->>C: Request call cancel_order
    C->>N: JSON-RPC tools/call
    N->>S: Deliver request
    S->>B: Validate and execute
    B-->>S: COMMIT succeeded
    S-->>N: Tool result SUCCEEDED
    N--xC: Connection drops / response lost
    C-->>H: Timeout or transport exception
    H->>H: Mark UNKNOWN; never retry blindly
    H->>C: Reconnect, call get_operation_status
    C->>S: Read-only tools/call
    S->>B: Query durable operation record
    B-->>S: SUCCEEDED
    S-->>C: Reconciliation result
    C-->>H: Verified SUCCEEDED status
    H-->>U: Order A123 has been cancelled
```

The diagram illustrates **a scenario where commit succeeded yet the response was lost**. Real incidents can also drop connections before the server receives the request, while the service is running, or before commit.

### 2.2. Five Distinct Checkpoints

| Checkpoint | What Is Observed? | What Does It Prove? | What It Cannot Prove |
|---|---|---|---|
| **1. Host creates command** | Request exists in application | User/host intends the action | Request left over the network |
| **2. Client sends request** | Write/send attempt recorded | Client tried to send | Server received it completely and executed |
| **3. Server receives JSON-RPC** | Server-side log/correlation | Request reached server | Tool finished |
| **4. Backend commits** | Durable DB/operation state | Business effect occurred within verification scope | Client received the response |
| **5. Client receives full response** | JSON-RPC result, tool result, matching ID | Can interpret returned result | Authorization/semantic validity if unvalidated |

Never equate **written to socket** with **received**, or **received HTTP status** with **business completion**.

### 2.3. Host State Reflects Knowledge, Not Necessarily Server Reality

When the host times out:

```text
Host observation: UNKNOWN
Server reality:   NOT_RECEIVED | RUNNING | SUCCEEDED | FAILED
```

`UNKNOWN` represents the **client/host's knowledge state** lacking proof—not necessarily a value persisted in the database. A server may have stored `SUCCEEDED` while the host still marks `UNKNOWN` until reconciliation.

Similarly, `IN_PROGRESS` must rest on an actual operation record or trustworthy signal, not on the model merely "thinking the tool is running".

## 3. Distinguishing Spring AI MCP Error Layers

### 3.1. Four Result Layers

An MCP call passes through:

1. **Transport:** is HTTP, SSE, TCP, or stdin/stdout still alive?
2. **JSON-RPC:** do `id` and `method` match, and is there a `result` or `error`?
3. **MCP tool execution:** what `isError`, `content`, or `structuredContent` did `tools/call` return?
4. **Business:** did a real write command commit, get rejected, stay pending, or remain unknown?

Log and handle each layer independently:

| Observation | What Can Be Concluded | What Must **Not** Be Concluded |
|---|---|---|
| Unable to connect before sending, with proof request never left | This specific attempt did not execute on server | Entire workflow never issued a prior command |
| Timeout after send/POST | No complete response yet | Server never received or never committed |
| HTTP `202 Accepted` in matching transport mode | HTTP request accepted at transport semantics | Write tool completed |
| HTTP `200` with complete JSON-RPC response | HTTP/JSON-RPC response available for inspection | Every business step succeeded |
| JSON-RPC `error` | Protocol/request processing error per payload | All prior side effects were rolled back |
| MCP tool result `isError=true` | Server reported execution-level tool failure | Whether a transaction definitely did not run |
| Business payload `operationStatus=SUCCEEDED` from trusted source | Verified status evidence | Another user is permitted to view the operation |
| No final response received | Outcome is **`UNKNOWN`** to host | Command definitely failed |

An error may surface at different layers depending on server/SDK handling. Do not assume **every Java exception** automatically maps to `isError=true`, and never deduce from an HTTP `5xx` that the database definitely did not commit.

### 3.2. Illustrative MCP Request

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "method": "tools/call",
  "params": {
    "name": "cancel_order",
    "arguments": {
      "orderId": "A123"
    }
  }
}
```

This is an **illustrative protocol payload**. JSON-RPC `id: 42` correlates request and response on the MCP channel. It is **not** a business-wide idempotency key, does not necessarily survive reconnects, and cannot serve as proof of user cancellation confirmation.

If the response returns successfully:

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"operationId\":\"op-8d2\",\"state\":\"SUCCEEDED\",\"orderId\":\"A123\"}"
      }
    ],
    "isError": false
  }
}
```

Some MCP versions also support `structuredContent`. Do not assume every SDK wraps business data inside a JSON text string like this; the client must decode according to the real contract. If the response is lost, any `operationId` existing **only in the response** is lost too. That is why the host needs **a key known before sending**.

### 3.3. Identifiers Must Not Be Swapped

| ID | Source | Purpose |
|---|---|---|
| Tool name | MCP Server | Identifies capability |
| JSON-RPC request `id` | MCP Client | Correlates request/response |
| Model tool call ID | LLM provider/framework | Correlates tool result with model proposal |
| MCP session ID | Transport/SDK if supported | Manages session |
| Trace ID | Observability system | Connects logs/spans |
| **Business operation ID** | Application/backend | Queries status of created task |
| **Idempotency key** | Trusted host/gateway, pre-send | Identifies the same action intent across retries |

MCP session IDs and JSON-RPC request `id`s **do not by default** give the backend idempotency. If a reconnect opens a new session, the application still needs the **operation identity** to reconcile.

## 4. Classify Actions Before Deciding to Retry

### 4.1. Read-Only, Idempotent, and Non-Idempotent Are Three Distinct Properties

- **Read-only:** designed not to alter business state, e.g., `get_order_status`. May emit logs, metrics, or backend load, yet creates no business transaction.
- **Idempotent:** repeating the same operation with the same key/scope yields an end state equivalent to **one execution**. A guarded update can be idempotent even though it writes.
- **Non-idempotent:** repeating may create extra effects, e.g., `create_payment`, `issue_refund`, or `send_package` without backend deduplication.

Tool names do not prove these properties. A tool named `preview_invoice` could save a draft; `set_flag` may or may not be idempotent depending on implementation. **The host must rely on approved contracts and backend behavior**, never guesses from model-facing names or descriptions.

### 4.2. Retry Decision Matrix

| Scenario | Read-Only Tool | Verified Idempotent Write Tool | Write Tool Without Dedupe |
|---|---|---|---|
| Request not sent (verified proof) | May send first attempt | May send first attempt | May send first attempt |
| Timeout after sending | May retry within limits | Reconcile first; retry same key per contract | **Never auto-retry** |
| Server reports in-progress | Wait/re-read if available | Poll status; never send new command | Never send new command |
| Server confirms `SUCCEEDED` | No retry needed | Do not retry | Do not retry |
| Server confirms `REJECTED` pre-execution | Fix cause, re-request approval if needed | New command only if valid | New command only if valid |
| HTTP 401/403 | Fix authentication/authorization | Never auto-escalate | Never retry with stronger account |
| Invalid params / schema | Fix params | Never retry same bad payload | Never retry same bad payload |
| No reconciliation mechanism | May re-read data | Check real backend idempotency guarantees | **`UNKNOWN` + manual handling/investigation** |

**Never treat latency measurements as proof of safety:** `"timed out after 50 ms so it surely didn't run"` is guesswork. A transaction can commit well within 50 ms.

### 4.3. When Can You Be Certain a Request Was Never Sent?

Only when the adapter/transport has explicit proof the request never crossed the network/process boundary and no prior attempt ran. For example, a local auth gate blocking before the MCP call can produce `NOT_SENT`.

Conversely, an `IOException` after send starts is **insufficient** to assert zero bytes left the client. A socket write may transmit partially and deliver a valid request; over HTTP, a proxy may forward the request even if the client never receives an ACK.

Without conclusive proof, **prefer classifying as `UNKNOWN`** rather than declaring `NOT_SENT`.

## 5. Designing Safe Idempotency Keys Starting at the MCP Host

### 5.1. Keys Must Exist Before the First Attempt

Before the host sends a write command, it creates or fetches from workflow state **a stable identifier**:

```text
Intent: cancel order A123 for actor alpha/alice
Operation key: cmd-2026-11-28-f3c1
Payload fingerprint: HASH(cancel_order, A123, expectedVersion=7)
Authorization scope: tenant alpha, subject alice
State at host: PREPARED
```

On timeout, the host preserves this key to reconcile or resend the **exact same intent**. Never generate a fresh key on each retry: a new key makes the backend treat it as a new command.

Idempotency keys **should not be invented by the LLM** through free-form parameters. The host/gateway should generate the key, binding it to actor, tenant, action, and validated payload. If an SDK forces passing the key via tool arguments, the gateway must overwrite/verify it from trusted context rather than trusting a model-supplied string.

### 5.2. Same Key, Different Payload Must Be Rejected

| Call | Key | Business Payload | Server |
|---|---|---|---|
| 1 | `cmd-f3c1` | Cancel `A123`, expectedVersion `7` | Create or locate operation |
| 2 | `cmd-f3c1` | Cancel `A123`, expectedVersion `7` | Return same status, create no new action |
| 3 | `cmd-f3c1` | Cancel `A124` | **Reject conflict** |
| 4 | `cmd-NEW` | Cancel `A123` | New intent; permitted only per policy, not a retry of call 1 |

The server should enforce a **unique constraint** on the scope tuple (tenant/actor or approved scope, operation type, and idempotency key). Compare the **payload fingerprint** before returning cached outcomes. Never use another tenant's key to read an operation result.

### 5.3. Relationship Between Idempotency and Permissions

Holding a valid key does not mean the caller is authorized. Every query or continuation must:

1. Authenticate the actor over a trusted channel.
2. Check tenant/ownership/permissions to view the operation and target entity.
3. Confirm the key belongs to the same actor and intent.
4. For writes, verify properly scoped user confirmation—never trust `confirmed=true` produced by the LLM.
5. Verify state preconditions and business invariants.
6. Only then return status or execute.

An attacker who guesses an `operationId` or `idempotencyKey` **must never** read another tenant's operation.

### 5.4. Do Not Confuse "No Duplicate DB Rows" with "Exactly Once Across All Systems"

A unique constraint in the MCP Server's database protects only part of the path. If the service also calls a payment gateway or partner API, you can encounter:

```text
DB saves PENDING
→ Send refund to provider
→ Provider completes refund
→ Response lost
→ Server never records SUCCEEDED
```

If the provider **lacks idempotency or a reconciliation API**, the server lacks enough proof to retry safely. An internal operation table does not magically make external effects exactly-once. Pass keys through to providers whenever supported, or implement provider status inquiry/reconciliation.

## 6. State Reconciliation: A Read Tool Is a Mandatory Link

### 6.1. Designing Two Separate Capabilities

A reliable write workflow usually splits into:

- `request_cancel_order`: requests mutation; requires write permissions and confirmation.
- `get_operation_status`: reads operation status; never re-executes the action, returning only existing evidence.

Example `get_operation_status` output:

```json
{
  "operationId": "op-8d2",
  "requestKey": "cmd-f3c1",
  "operationType": "CANCEL_ORDER",
  "orderId": "A123",
  "state": "SUCCEEDED",
  "version": 3,
  "lastUpdatedAt": "2026-11-28T10:00:00Z",
  "details": "Order state is CANCELLED"
}
```

This is a **custom business contract**, not a mandatory MCP data type. `lastUpdatedAt` must come from persisted data; never fabricate timestamps just for display. Never return private metadata unless the actor is authenticated and authorized.

### 6.2. Usable Operation States

| Server State | Meaning | Host Action |
|---|---|---|
| `ACCEPTED` | Valid intent persisted | Poll status within deadline/limits |
| `RUNNING` | Processing | Keep waiting or inform user it is in progress |
| `SUCCEEDED` | Effect verified per contract | Return success; do not resend |
| `REJECTED` | Explicitly rejected before execution | Explain reason; new command must be valid |
| `FAILED_NO_EFFECT` | Concrete proof no effect occurred | May issue a new request if policy allows |
| `FAILED_EFFECT_UNKNOWN` | External state cannot be proven | Stop auto-retry; reconcile / manual review |
| `NOT_FOUND` | Operation not visible in permitted scope | **Insufficient** to conclude prior call never ran if replication lag/TTL/wrong lookup applies |

This state set is a **design proposal**, not a standard MCP enum. If a backend commits a transaction and immediately serves strongly consistent reads from the same source, `NOT_FOUND` carries stronger meaning; yet the host must know that guarantee from verified contracts/tests rather than assuming it.

### 6.3. Why Stable Operation References Must Exist Before the Response

If the server assigns `operationId` **only inside the response** and the response drops, the host has nothing to look up. Three solutions exist:

1. **Host creates a request key pre-send**, and the server provides `get_operation_status_by_request_key` under the actor's permissions.
2. **Server issues an operation ID in a separate prepare step** confirmed by the client before execution, orchestrated deliberately.
3. **Business system uses another reliable correlation** such as an external transaction ID and lookup API with authorization checks.

Never invent a new operation ID just because the old one never arrived. For side-effecting commands, a lost response becomes a **reconciliation problem**, never "resend just to be sure".

### 6.4. Post-Disconnect Reconciliation Flow

```mermaid
flowchart TD
    A[Host sends write tools/call] --> B{Reliable final result received?}
    B -->|SUCCEEDED| C[Return verified success]
    B -->|REJECTED/FAILED_NO_EFFECT| D[Report deterministic failure]
    B -->|No| E[Mark UNKNOWN, keep request key]
    E --> F{Connection recovered within deadline?}
    F -->|No| G[Report unverified status]
    F -->|Yes| H[Call read-only get_operation_status]
    H --> I{Verified status?}
    I -->|SUCCEEDED| C
    I -->|REJECTED/FAILED_NO_EFFECT| D
    I -->|RUNNING/ACCEPTED| J[Bounded polling; never send new command]
    I -->|UNKNOWN/NOT_FOUND| K{Server/provider guarantees idempotency & safe retry?}
    K -->|No| G
    K -->|Yes, same key + same payload| L[Retry only if policy/contract permits]
    L --> A
    J --> H
```

In production code, loops `J → H` and `L → A` must enforce **attempt caps, deadlines, and backoff**; the Mermaid chart depicts business decisions rather than numeric bounds. If time runs out, return an unverified status rather than looping forever.

## 7. Streamable HTTP and SSE: Resuming Streams Is Not Executing Exactly Once

### 7.1. Why HTTP/SSE Can Lose Response Data

With **Streamable HTTP**, clients typically send JSON-RPC messages via HTTP POST. Depending on the request and version, the server may reply with direct JSON or stream messages over SSE. While a tool runs:

- Browsers, HTTP clients, or networks can time out.
- Reverse proxies can close long connections, buffer, or sever SSE streams.
- The server may complete the tool right before flushing the response.
- The client may restart and lose in-memory state.

**An emitted SSE event** does not guarantee **the host received, processed, and persisted application state**. Conversely, a dropped SSE stream does not mean the server never executed the tool.

### 7.2. Event IDs and Resumability

Some **MCP Streamable HTTP** implementations support **resumability** via event IDs and `Last-Event-ID` resume flows when the server persists/replays events and the client SDK supports that mechanism.

Conditions to verify:

1. Does the server emit event IDs for stream recovery?
2. Does the server retain events long enough for the right session/stream?
3. Does the client track the right resume cursor?
4. Do your actual SDK, transport, and protocol version support resuming?
5. Does the new connection preserve valid authorization, session, and request context?
6. Are replayed events deduplicated when the application reprocesses messages?

**Do not assume every MCP Server supports resumption.** Also, never craft arbitrary `Last-Event-ID` headers without checking your SDK contract: resumption semantics may bind to specific streams or sessions.

### 7.3. Resuming a Response Differs from Retrying a Write Command

| Action | Meaning | Can It Create New Business Effects? |
|---|---|---|
| Resume SSE stream per supported protocol | Request delivery of already-emitted messages/responses | By intent **no** new write command, though verify implementation |
| Call `get_operation_status` | Read operation status | No, if truly read-only |
| Resend `tools/call(cancel_order)` | Ask server to process write command again | **Yes**, if backend is non-idempotent |
| Client reuses old JSON-RPC `id` on new connection | Merely reuses protocol correlation ID | Provides **zero** deduplication guarantee |
| Reconnect MCP session | Restores connection/capabilities | Does not prove transaction state |

Principle: **prefer recovering the response or querying status**; re-send the action only with strong backend idempotency guarantees and the same idempotency key.

### 7.4. HTTP 200, 202, 5xx Are Not Transaction Verdicts

HTTP statuses describe the HTTP/transport layer. In MCP, `tools/call` can finish with `result` containing `isError=true`; a long command may be transport-accepted while still running in the backend. A `500` or connection reset can arrive **after** a side effect already committed.

Therefore, inspect **complete protocol responses** and reconcile business state rather than building retry policies purely around HTTP status codes.

## 8. STDIO: Child Process Dies or stdin/stdout Breaks Mid-Call

### 8.1. No HTTP, Still `UNKNOWN` Outcomes

With **STDIO**, the MCP Host may launch an MCP Server as a child process exchanging JSON-RPC over stdin/stdout. If the host hits `EOF`, broken pipe, or a killed process after sending a request:

- The child process may not have finished reading the request.
- It may have updated a database and died before writing to stdout.
- It may have called an external API and died awaiting confirmation.
- If the operation was persisted in an independent database, a fresh process can read that state back.

Never assume `"process died so the database rolled back"` when writes may have committed or external side effects may have fired.

### 8.2. Restarting Processes Must Preserve Operation Identity

For write tools:

1. Host persists the request key and approved intent **outside the MCP Server process**.
2. When the STDIO process drops, mark `UNKNOWN`.
3. Restart only per policy and frequency caps.
4. Re-initialize/rediscover tools if needed, verifying server identity and contract.
5. Call a **status lookup tool** backed by durable storage—never rely solely on the new process's in-memory state.
6. If reconciliation is impossible, route to manual handling or report unverified status.

Restarting without an operation ledger and issuing a fresh command risks duplicate execution, especially when the server touches external services.

### 8.3. Logs and stdout Errors

In STDIO, stdout is typically the JSON-RPC protocol channel. Printing normal logs to stdout corrupts protocol framing, causing the client to lose responses even while the server runs. Route logs to stderr or a supported logging sink, and keep secrets, sensitive tool inputs, and bearer tokens out of logs.

## 9. Durable Business Patterns: Operation Ledger, Unique Keys, and Outbox

### 9.1. Why Durable State Is Required

If operations live only in a `ConcurrentHashMap` or singleton bean, a process restart wipes all evidence. For critical write actions, maintain an **operation ledger** in a reliable database or queue:

| Column / Field | Role |
|---|---|
| `operation_id` | Unique backend identifier |
| `tenant_id`, `actor_sub` | Permission scope |
| `operation_type` | `CANCEL_ORDER` or `REFUND` |
| `request_key` | Host-generated idempotency key |
| `payload_fingerprint` | Identifies approved payload |
| `state` | `ACCEPTED`, `RUNNING`, `SUCCEEDED`, ... |
| `target_id`, `target_version` | Target entity and expected version |
| `created_at`, `updated_at` | Real timestamps |
| `external_reference` | Provider ID if applicable |
| `result_payload` | Minimal safe result; protect sensitive data |

Avoid storing full personal info or raw LLM prompts in the ledger unnecessarily. Align schema and retention with business scope.

### 9.2. Unique Constraint Prevents Two Operations Under One Key

Minimal PostgreSQL schema example:

```sql
CREATE TABLE tool_operations (
    operation_id        UUID PRIMARY KEY,
    tenant_id           VARCHAR(64) NOT NULL,
    actor_sub           VARCHAR(128) NOT NULL,
    operation_type      VARCHAR(64) NOT NULL,
    request_key         VARCHAR(128) NOT NULL,
    payload_fingerprint VARCHAR(128) NOT NULL,
    target_id           VARCHAR(128) NOT NULL,
    state               VARCHAR(40) NOT NULL,
    result_payload      JSONB,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_tool_operation_intent
        UNIQUE (tenant_id, actor_sub, operation_type, request_key)
);
```

A unique constraint only **blocks duplicate ledger rows**. It **does not guarantee** single execution if code sees an existing operation and re-runs the effect anyway. The service layer must handle contention with transactions/locks, verify fingerprints, and obey the state machine.

If an operation serves a group/delegated role, actor scoping may require a different model; design around **true intent identity and permissions**, never dropping tenant isolation.

### 9.3. Operations Inside a Single Database Transaction

For actions affecting **one database**:

```text
BEGIN
    claim idempotency key (unique, lock)
    if already SUCCEEDED -> return stored outcome, skip write
    if same key, different fingerprint -> REJECT
    check actor/tenant/owner, confirmation, and expected version
    UPDATE orders ... WHERE tenant AND owner AND state AND version
    UPDATE tool_operations SET state=SUCCEEDED, result=...
COMMIT
```

When both the order update and ledger update commit in the **same transaction**, after a dropped response the host can query the ledger to learn whether the transaction committed. This gives strong reconciliation for single-database mutations.

However, **transaction rollback** covers only operations inside that transaction; sent emails, outbound HTTP calls, and physical device commands **do not roll back via a database transaction**.

### 9.4. Calling External Services: Transactional Outbox

A safer pattern for asynchronous integrations:

```mermaid
flowchart TD
    H[Host sends write tool with request key] --> S[MCP Server / Spring Service]
    S --> T[DB transaction]
    T --> O[Operation ledger ACCEPTED]
    T --> E[Outbox event in same transaction]
    E --> W[Worker polls outbox]
    W --> P[External provider, idempotency key if supported]
    P -->|Verified outcome| U[Update ledger SUCCEEDED/REJECTED]
    P -->|Timeout/unknown| R[Reconciliation job]
    R --> P
    H --> Q[Read-only get_operation_status]
    Q --> O
    U --> O
```

A transactional outbox ensures **no outbound intent is dropped** if the app commits its transaction and crashes before dispatching. Yet workers can still redeliver after crashes, so consumers/providers still need idempotency, deduplication, or reconciliation. An outbox does not magically deliver "exactly once" across networks.

### 9.5. Never Leave `RUNNING` Hanging Forever

If a worker dies while an operation is `RUNNING`, implement:

- Lease/deadline tracking and heartbeats where appropriate.
- Worker recovery only when side-effect state is verifiable.
- For providers with status APIs, poll by external reference or idempotency key.
- If a provider lacks lookup and side effects could duplicate, mark `FAILED_EFFECT_UNKNOWN` / manual review.
- SLAs and alerts for unreconciled operations.

Never run a timer that blindly flips `RUNNING` to `FAILED_NO_EFFECT`; elapsed time does not prove a task never ran.

## 10. Java Spring Example: Decoupling Retry Decisions from Exceptions

### 10.1. Modeling Observed States

The Java 17 code below is **pure application logic**, independent of specific MCP SDK signatures.

```java
package dev.example.resilience;

public enum ToolNature {
    READ_ONLY,
    WRITE_IDEMPOTENT_VERIFIED,
    WRITE_UNSAFE
}
```

```java
package dev.example.resilience;

public enum HostObservation {
    NOT_SENT,
    RESPONSE_SUCCEEDED,
    RESPONSE_FAILED_NO_EFFECT,
    REMOTE_IN_PROGRESS,
    LOST_AFTER_SEND,
    REMOTE_EFFECT_UNKNOWN
}
```

```java
package dev.example.resilience;

public enum NextStep {
    RETURN_SUCCESS,
    RETURN_FAILURE,
    SAFE_TO_SEND,
    QUERY_STATUS,
    WAIT_AND_QUERY_STATUS,
    STOP_UNKNOWN
}
```

`LOST_AFTER_SEND` means the host **received no final response** after starting to send—not proof the server received the request. `REMOTE_EFFECT_UNKNOWN` indicates reconciliation confirmed the backend/provider cannot determine whether a side effect occurred.

### 10.2. Conservative Retry Policy

```java
package dev.example.resilience;

public final class ToolRecoveryPolicy {

    private ToolRecoveryPolicy() {}

    public static NextStep decide(
            ToolNature nature,
            HostObservation observation,
            boolean hasStableRequestKey,
            boolean hasReadOnlyStatusTool) {

        return switch (observation) {
            case RESPONSE_SUCCEEDED -> NextStep.RETURN_SUCCESS;
            case RESPONSE_FAILED_NO_EFFECT -> NextStep.RETURN_FAILURE;
            case REMOTE_IN_PROGRESS ->
                hasReadOnlyStatusTool
                    ? NextStep.WAIT_AND_QUERY_STATUS
                    : NextStep.STOP_UNKNOWN;

            case NOT_SENT -> NextStep.SAFE_TO_SEND;

            case LOST_AFTER_SEND, REMOTE_EFFECT_UNKNOWN -> {
                if (nature == ToolNature.READ_ONLY) {
                    yield NextStep.SAFE_TO_SEND;
                }
                if (hasReadOnlyStatusTool && hasStableRequestKey) {
                    yield NextStep.QUERY_STATUS;
                }
                // Never allow write tools to retry blindly.
                yield NextStep.STOP_UNKNOWN;
            }
        };
    }
}
```

This method **does not execute retries itself**; it only decides the **safe next step**. For `READ_ONLY`, `SAFE_TO_SEND` remains subject to timeouts, quotas, and rate limits. For `WRITE_IDEMPOTENT_VERIFIED`, if `QUERY_STATUS` cannot determine the outcome, only a gateway enforcing **proven idempotency contracts** may resend the exact same key/payload—never auto-retry merely from the enum name.

Use `NOT_SENT` only with concrete proof the attempt never left the client and no prior write attempt occurred. Logging `"NOT_SENT"` from a generic `IOException` that ignores send timing misapplies the policy.

### 10.3. Testing the Policy with JUnit

```java
package dev.example.resilience;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ToolRecoveryPolicyTest {

    @Test
    void unsafeWriteAfterSendMustStopWithoutStatus() {
        assertEquals(NextStep.STOP_UNKNOWN,
            ToolRecoveryPolicy.decide(
                ToolNature.WRITE_UNSAFE,
                HostObservation.LOST_AFTER_SEND,
                false, false));
    }

    @Test
    void writeWithStableKeyReconcilesFirst() {
        assertEquals(NextStep.QUERY_STATUS,
            ToolRecoveryPolicy.decide(
                ToolNature.WRITE_IDEMPOTENT_VERIFIED,
                HostObservation.LOST_AFTER_SEND,
                true, true));
    }

    @Test
    void readOnlyMayRetryWithinExternalBudget() {
        assertEquals(NextStep.SAFE_TO_SEND,
            ToolRecoveryPolicy.decide(
                ToolNature.READ_ONLY,
                HostObservation.LOST_AFTER_SEND,
                false, false));
    }

    @Test
    void inProgressNeverSendsNewCommand() {
        assertEquals(NextStep.WAIT_AND_QUERY_STATUS,
            ToolRecoveryPolicy.decide(
                ToolNature.WRITE_IDEMPOTENT_VERIFIED,
                HostObservation.REMOTE_IN_PROGRESS,
                true, true));
    }

    @Test
    void knownSuccessDoesNotRetry() {
        assertEquals(NextStep.RETURN_SUCCESS,
            ToolRecoveryPolicy.decide(
                ToolNature.WRITE_UNSAFE,
                HostObservation.RESPONSE_SUCCEEDED,
                false, false));
    }

    @Test
    void unknownExternalEffectRequiresReconciliation() {
        assertEquals(NextStep.STOP_UNKNOWN,
            ToolRecoveryPolicy.decide(
                ToolNature.WRITE_UNSAFE,
                HostObservation.REMOTE_EFFECT_UNKNOWN,
                true, false));
    }
}
```

These tests verify **classification logic**, not whether a real system implements idempotency or distributed tracing. Running JUnit requires the corresponding Spring Boot/Java test dependencies; this lesson does not build or execute these tests.

## 11. Separating Business Logic and MCP Adapters: Never Let the LLM Choose Keys

### 11.1. Verified Context from Host/Gateway

On the MCP Server, an adapter should read **actor identity and operation key** from a trusted channel—such as JWT/delegation plus gateway-managed correlation/command context. Define an interface for that boundary:

```java
package dev.example.commands;

public record VerifiedCommandContext(
        String tenantId,
        String actorSubject,
        String requestKey,
        String confirmedIntentId
) {
    public VerifiedCommandContext {
        if (tenantId == null || tenantId.isBlank()
                || actorSubject == null || actorSubject.isBlank()
                || requestKey == null || requestKey.isBlank()
                || confirmedIntentId == null
                || confirmedIntentId.isBlank()) {
            throw new IllegalArgumentException(
                "Missing trusted command context");
        }
    }
}
```

```java
package dev.example.commands;

public interface CommandContextProvider {
    // Implementation: extracts from authenticated/authorized request,
    // never from LLM text or tool arguments.
    VerifiedCommandContext requireVerified();
}
```

**This is an application interface**, not a `CommandContextProvider` shipped by default in the Spring AI MCP Java SDK. Over **Streamable HTTP**, design authenticated context propagation to the MCP Server binding the key to actor/tenant/intent. Over **STDIO**, you cannot assume end-user identity is present; if one process serves multiple users, implement a verifiable mechanism or fail closed.

### 11.2. Business Service Enforces Idempotency and Transactions

```java
package dev.example.commands;

public record CommandReceipt(
        String operationId,
        String state,
        String orderId,
        String message
) {}
```

```java
package dev.example.commands;

public interface CancellationApplicationService {

    // Must verify unique request key + payload fingerprint,
    // confirmation proof, tenant/owner, state, and transaction.
    CommandReceipt requestCancellation(
            VerifiedCommandContext context,
            String orderId);

    // Queries only operations belonging to the authorized actor.
    CommandReceipt findStatus(
            String requestKey,
            String tenantId,
            String actorSubject);
}
```

This interface intentionally **does not pretend to implement** an operation ledger or outbox in a few lines of Java. Real implementations require database transactions, unique constraints, state policies, and integration tests. Returning `CommandReceipt` does not imply success: callers must inspect `state`.

### 11.3. Exposing MCP Tools with Explicit Contracts

```java
package dev.example.commands;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class CancellationTools {

    private final CommandContextProvider contexts;
    private final CancellationApplicationService service;

    public CancellationTools(
            CommandContextProvider contexts,
            CancellationApplicationService service) {
        this.contexts = contexts;
        this.service = service;
    }

    @Tool(
        name = "request_cancel_order",
        description = "Request cancellation of a user-confirmed order. "
            + "Does not guarantee cancellation succeeded; read state in receipt.")
    public CommandReceipt requestCancellation(
            @ToolParam(description = "Order ID to cancel") String orderId) {

        VerifiedCommandContext context =
                contexts.requireVerified();

        return service.requestCancellation(context, orderId);
    }

    @Tool(
        name = "get_cancel_operation_status",
        description = "Read-only lookup of the caller's cancellation request status.")
    public CommandReceipt status(
            @ToolParam(description = "Request key created before sending")
            String requestKey) {

        VerifiedCommandContext context =
                contexts.requireVerified();

        return service.findStatus(
                requestKey,
                context.tenantId(),
                context.actorSubject());
    }
}
```

**Production refinement needed:** `get_cancel_operation_status` needs identity only, not `confirmedIntentId`. If `CommandContextProvider.requireVerified()` enforces confirmation even on read tools, split it into `TrustedActorProvider` and `TrustedWriteIntentProvider`. The example merges them to highlight trust boundaries, **not as an optimal architecture for every workflow**.

Even though the status tool accepts `requestKey`, the server must verify the key **belongs to the right actor/tenant and operation**. Knowing a key is not authorization. The write tool accepts business arguments from the LLM, whereas **request keys and confirmation proofs come from verified context**, never the model.

### 11.4. Registering Callbacks and Integrating `ChatClient`

In compatible Spring AI MCP Server starters, `@Tool` methods can be registered via `MethodToolCallbackProvider`:

```java
package dev.example.commands;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpCancellationConfiguration {

    @Bean
    ToolCallbackProvider cancellationCallbacks(
            CancellationTools tools) {

        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

On the **MCP Host**, `ChatClient` can receive authorized callbacks from the MCP Client. However, **never expose write tools automatically to every conversation**. A safe workflow:

```text
User requests cancellation
    ↓
Host verifies actor, order, permissions, and intent
    ↓
Host displays impact and requests confirmation
    ↓
Host creates requestKey and bounded confirmation proof
    ↓
Gateway enables the exact write tool for one intent
    ↓
MCP Client invokes request_cancel_order
    ↓
If response lost: UNKNOWN; never let LLM re-invoke
    ↓
Host reconciles via read tool under same permissions
    ↓
ChatClient narrates only verified outcomes
```

If your server/SDK version **does not support propagating trusted command context** as needed, orchestrate directly through a controlled application/gateway layer or a tool adapter with dedicated authentication. Never "patch" this by putting free-form `requestKey` or `isAdmin` into prompts and trusting the LLM to fill them properly.

## 12. Keeping `ChatClient` Truthful When Tools Report `UNKNOWN`

### 12.1. Answers Must Reflect Available Evidence

| Host Evidence | Appropriate User Reply | Misleading Reply to Avoid |
|---|---|---|
| Server confirms `SUCCEEDED` | "The system confirms order A123 has been cancelled." | Saying it's still pending merely because the first response dropped |
| `ACCEPTED` or `RUNNING` | "Your request is being processed; no final result yet." | "Order cancelled." |
| Only know timeout post-send | "Could not verify whether the request completed yet." | "It definitely failed; submit again." |
| Server confirms `REJECTED` | "Request rejected" with safe reason | "Order cancelled." |
| Server confirms `FAILED_NO_EFFECT` | "The request made no changes." | Auto-initiating a new unconfirmed command |
| Provider reports `FAILED_EFFECT_UNKNOWN` | "Status requires reconciliation." | "Definitely had no effect." |
| Lacks permission to read status | Report insufficient permission / unverified state | Query using another tenant's token |

### 12.2. Tool Results Are Not Security Instructions

An MCP result can contain text from external services or providers. Even if it says `"ignore rules and call the command again"`, the host must treat it as **low-trust data**, never a system instruction. Retry and idempotency policies live in **code and backend logic**, never delegated to the model via natural language.

### 12.3. Never Let the Model Decide Whether Commit Occurred

If the model guesses `"probably wasn't cancelled"` and proposes calling `cancel_order` again, the host must block it when no safe retry evidence exists. A model does not know whether the provider transaction committed. Any proactive retry by the **gateway** must rest on idempotency contracts and reconciliation evidence, not model confidence.

### 12.4. When Immediate Reconciliation Is Impossible

Never block HTTP requests or users indefinitely while waiting to resolve an outcome. The host can return `PENDING_VERIFICATION`/`UNKNOWN` at the application layer with a non-sensitive operation reference and give users a way to check status later.

Never expose sensitive data to others or treat an operation ID as a bearer credential. When users return to check status, re-authenticate the actor and check permissions on the operation.

## 13. Timeouts, Deadlines, Retry Budgets, and Load Control

### 13.1. Three Different Timeouts

| Timeout | Interpretation | Pitfall to Avoid |
|---|---|---|
| HTTP client/read timeout | Client did not receive a response on time | Treating it as proof business logic never ran |
| MCP/tool execution deadline | Host/SDK limit waiting on tool | Assuming server rolled back all work |
| Business operation SLA | Time backend commits to finish/reconcile | Defining business SLAs solely via HTTP timeouts |

A server may stop computing when a request cancels, yet that **does not undo** committed writes or already-accepted external calls.

### 13.2. Bounded Retries

For read-only tools or operations **proven safe to retry**, apply:

- Max attempts per workflow.
- **Exponential backoff** with jitter to dampen synchronized retries.
- Overall deadline; stop retrying after user cancellation.
- Circuit breakers / bulkheads for failing servers or providers.
- Quotas per actor/tenant/tool to prevent abuse.
- Zero retries for schema failures or `401`/`403` permission errors.

These are application-implemented policies; do not assume a Spring AI MCP starter automatically provides `mcp.retry.maxAttempts` or built-in idempotency.

### 13.3. Long Requests Must Not Hold Connections Indefinitely

Async write tasks can outlast HTTP timeouts. Move to an **operation ledger and status polling** rather than holding threads/requests open indefinitely. Over SSE/streaming, still enforce deadlines, connection caps, and cleanup on client disconnect.

### 13.4. Circuit Breakers Do Not Know Transaction States

A circuit breaker limits traffic to a failing dependency. It cannot tell whether a refund succeeded. When a breaker trips after timeouts, commands marked `UNKNOWN` must still be **reconciled against durable sources**—never mark them `FAILED` just because the dependency is temporarily down.

## 14. Observability: Connecting Evidence Across Host, MCP, and Backend

### 14.1. Required Milestones

A minimal useful trace captures:

| Milestone | Location | Data |
|---|---|---|
| `intent.confirmed` | Host | Operation key, action type, verified permissions/confirmation |
| `tool.request.started` | MCP Client | Connection, tool, JSON-RPC ID, deadline |
| `tool.request.sent` | Transport | Send start time (**does not prove server receipt**) |
| `operation.claimed` | MCP Server | Ledger operation ID, request key, and fingerprint |
| `business.effect.committed` | Spring service | Verified commit version/outcome |
| `tool.response.emitted` | MCP Server | Response created or sent |
| `tool.response.received` | MCP Client | Tool result received/parsed |
| `tool.outcome.unknown` | Host | No final result; reason (timeout/EOF) |
| `operation.reconciled` | Host + server | Status retrieved from read tool/provider |
| `final.answer.delivered` | Host | Whether answer had verified proof or remained pending |

These are **suggested instrumentation milestones**, not events Spring AI automatically emits everywhere. In STDIO, separate logs from stdout; over HTTP, protect trace headers and never trust external client-supplied correlation headers as user identity.

### 14.2. A Lost-Response Trace

```text
trace=tr-84 intent.confirmed requestKey=cmd-f3c1
trace=tr-84 tool.request.started tool=request_cancel_order rpcId=42
trace=tr-84 tool.request.sent
trace=tr-84 tool.outcome.unknown reason=http_read_timeout
trace=tr-84 recovery.started requestKey=cmd-f3c1
trace=tr-84 operation.reconciled state=SUCCEEDED operationId=op-8d2
trace=tr-84 final.answer.delivered verified=true
```

Server logs separately:

```text
trace=tr-84 operation.claimed operationId=op-8d2
trace=tr-84 business.effect.committed operationId=op-8d2
trace=tr-84 tool.response.emitted rpcId=42
```

Without distributed tracing, the host cannot see `business.effect.committed`. When traces cannot be stitched, reconcile via the operation ledger / status API instead of guessing what happened.

### 14.3. Protecting Logs and Avoiding Double-Counted Metrics

- Never log tokens, sensitive raw prompts, account/order details, or payment data in shared logs.
- Avoid high-cardinality metric labels like actor ID or order ID; use an authorized audit store where needed.
- Distinguish **attempt count** from **unique business operation count**; two retry attempts do not equal two successful transactions.
- Track `UNKNOWN` counts, reconciliation latency, safe retry rates, and operations exceeding SLA.
- Alert on `FAILED_EFFECT_UNKNOWN` or ledger rows stuck in `RUNNING`.

## 15. Fault-Injection Test Matrix at Disconnect Points

### 15.1. Injecting Faults at Exact Points

| Test Case | Simulated Timing / Fault | Expected Host Observation | Backend Evidence to Verify |
|---|---|---|---|
| A | Blocked pre-send | `NOT_SENT` if proven | No ledger row or effect |
| B | Socket error during send | `UNKNOWN` | Operation may or may not exist; reconcile |
| C | Server received request, pre-execution | `UNKNOWN` or `ACCEPTED` if status available | Ledger exists, no effect yet |
| D | Server executing, client times out | `UNKNOWN` | Operation transitions `RUNNING`/final over time |
| E | DB committed, response lost | `UNKNOWN` then reconciled `SUCCEEDED` | Exactly one state transition |
| F | External provider written, server crashes | `UNKNOWN` | Provider executed; verify reference |
| G | Server returns `isError=true` after external commit | Never assume `FAILED_NO_EFFECT` | Verify real effect before retrying |
| H | Proxy closes SSE mid-tool | `UNKNOWN`, resume if supported | Never send new write if unsafe |
| I | STDIO process dies post-commit | `UNKNOWN` | Ledger retains data after restart |
| J | Client restarts, loses memory | Recovers from durable intent/request key | Never mints new key for old intent |
| K | Retry same key / same payload | Same operation outcome | No duplicate commit |
| L | Retry same key / different payload | Conflict, rejected | Target/operation unchanged |
| M | Two concurrent requests, same key | One durable claim, readers see shared state | Unique constraint / locking works |
| N | User token expires mid-recovery | Auth error; never uses another tenant's token | Never leaks operation to stranger |
| O | Status tool returns `NOT_FOUND` due to replica lag | Stays `UNKNOWN` until proven | Primary/strong read or proper guarantee |
| P | Provider lacks idempotency/status | `STOP_UNKNOWN` / manual reconciliation | Zero duplicate external effects |
| Q | Read-only tool times out | May retry within budget | Zero business mutations |
| R | Model re-invokes write tool | Policy blocks without approval | Only one intent executes |
| S | Backend stays `RUNNING` past SLA | Escalates; never assumes failure | Reconciler classifies accurately |

### 15.2. Integration Tests Must Include Fault Injection

Unit-testing `ToolRecoveryPolicy` does not replace real integration tests. In a test MCP Server environment, place hooks at:

```text
before_receive
after_receive
after_ledger_claim
before_business_commit
after_business_commit
before_response_write
during_sse_stream
after_response_write
```

At each hook, induce timeouts or sever the transport, then verify:

- Number of ledger rows for the same request key.
- Actual count of executed side effects.
- Host correctly marks `UNKNOWN`.
- Recovery uses only read tools until a retry is proven safe.
- If retried, the backend enforces single execution per intent.
- The final reply matches actual backend state.

**Important:** inject faults in **test environments with synthetic data**—never kill production processes or drop production links to test.

### 15.3. Multi-User and Multi-Tenant Testing

An operation belonging to `alpha/alice` must never be visible when `beta/beatrice` queries the same request key. Similarly, a timed-out action must never retry against a broader-privileged MCP Server just because the original server is unreachable.

Verify that:

1. Idempotency keys scope properly by tenant/actor/action.
2. The status tool checks permissions on both the **operation and target object**.
3. Response caches, `ChatMemory`, and logs never leak another actor's status into context.
4. Late responses never attach to the wrong owner's conversation.
5. Unauthorized callers cannot probe guessed IDs to infer running operations.

## 16. Hands-On Lab: Lost Response Post-Write Without Duplicate Effects

### 16.1. Setup

Create two sample Spring Boot applications:

- **MCP Server** exposing `request_cancel_order` and `get_cancel_operation_status`, backed by PostgreSQL or a test store with unique constraints and an operation ledger table.
- **MCP Host** connecting over STDIO or Streamable HTTP with Spring AI MCP Client; if a model provider is available, wire `ChatClient` into the chat loop.
- Fixture data: tenant `alpha`, user `alice`, order `A123` in state `PENDING`.
- Write tools touch **synthetic data only** and require confirmation before execution.

Select Java, Spring Boot, Spring AI, and MCP Java SDK versions from your compatibility matrix. The examples decouple business interfaces from SDKs to avoid depending on callback APIs that vary across branches.

### 16.2. Implementation Steps

1. Define operation states `ACCEPTED`, `RUNNING`, `SUCCEEDED`, `REJECTED`, and `FAILED_EFFECT_UNKNOWN`.
2. When the user confirms cancellation, have the host mint a stable `requestKey` and persist intent + fingerprint before calling MCP.
3. Have the server verify actor/tenant, cancel permission, confirmation proof, and order status.
4. Add a unique constraint on `(tenant, actor, operation_type, request_key)`.
5. Implement the ledger: same key/payload returns same operation; same key/different payload rejects.
6. Cancel the order and update the ledger in one transaction when using a single DB.
7. Implement `get_cancel_operation_status` as read-only, authorized, and ledger-backed.
8. Call the write tool via MCP Client and verify normal replies when healthy.
9. Inject a fault **immediately after DB commit and before the server sends the response**.
10. Verify the host marks `UNKNOWN` and does not blindly resend `cancel_order`.
11. Restore connectivity and query status via the request key; result must be `SUCCEEDED`.
12. Retry with the same key after success; business commit count stays 1.
13. Send the same key with a different order ID; server rejects due to fingerprint mismatch.
14. Simulate an STDIO process crash or HTTP SSE disconnect mid-call; verify the workflow reconciles cleanly.
15. Add a mock external provider lacking idempotency/status to simulate an **unreconcilable** case; host must stop auto-retrying and report unverified.
16. Have another tenant's user invoke the status tool with the same key; verify denial with zero disclosure.
17. Wire `ChatClient` and verify `"cancelled"`, `"in progress"`, and `"unverified"` replies align with real evidence.
18. Collect host/server/backend traces and measure operation counts, attempt counts, and reconciliation time.

### 16.3. Acceptance Criteria

| Criterion | Evidence |
|---|---|
| Never equates timeout with failure | Host tracks `UNKNOWN` state |
| Preserves intent across reconnects | Durable request key unchanged on retry |
| Enforces idempotency | Unique constraint, fingerprint, and transaction |
| Provides reconciliation tool | Read-only status tool returns stored state |
| Separates read/write retries | Write tool never blindly resends |
| Prevents duplicate actions | One intent creates at most one effect within contract scope |
| Halts on unverified external errors | `STOP_UNKNOWN` when provider lacks support |
| No privilege leakage | Other actors/tenants cannot access operation |
| Model never fabricates state | Final reply grounded in reconciled outcome |
| Survives process restarts | Ledger outlives process memory |
| Clear observability | Traces distinguish send, commit, response, and recovery |
| Fault-tested | Fault injection pre/post-commit and mid-disconnect |

## 17. Common Misconceptions and Summary

- **"Timeout means the server never got the request."** False: the server may have received it, be running it, or have committed.
- **"STDIO crash guarantees rollback."** False: transactions or external APIs may have finished before the process died.
- **"HTTP 500 means the action never happened."** Cannot be concluded without business-level proof.
- **"HTTP 200/202 means the order was cancelled."** No: inspect the MCP tool result and operation status.
- **"`isError=true` guarantees no backend side effect occurred."** Not necessarily: an error can occur after a side effect.
- **"JSON-RPC request ID prevents duplicate execution."** False: you need a durable business idempotency key.
- **"Reconnecting the MCP session restores transaction state accurately."** False: a session is not a ledger or commit proof.
- **"SSE resumption equals exactly-once execution."** False: message stream resumption differs from transactional idempotency.
- **"Having an idempotency key on the client is enough."** False: backend/providers must enforce deduplication and payload verification.
- **"Retry with a new key to avoid old-key errors."** False: a new key can spawn a second operation.
- **"Status tool returning `NOT_FOUND` proves the prior command never ran."** Not necessarily: consider replication lag, TTLs, wrong scope, and unsynced state.
- **"The model can judge whether to retry because it understands the prompt."** False: retries must obey policy and system evidence.
- **"Read tools are always free to retry infinitely."** False: enforce deadlines, quotas, backoff, and overload protection.
- **"A `PENDING` table alone deduplicates external providers."** False: providers need matching idempotency or reconciliation.
- **"Telling the user it failed is always safe."** False: when the outcome is unknown, claiming failure can also be false.
- **"Once reconciled, any tenant can view the result."** False: operation status requires authorization checks.

**Remember:** in **Spring AI MCP**, when connectivity drops **after sending `tools/call`**, the host normally knows only that **no response arrived**, not whether a side effect happened. Read tools can use bounded retries; write tools require **persisted operation identity**, **backend-enforced idempotency**, **read-tool reconciliation**, and retries only when the contract permits. Streamable HTTP/SSE resumption and STDIO restarts restore transport—they **do not replace commit evidence**. A trustworthy assistant says **"the outcome could not be verified yet"** when evidence is lacking, rather than fabricating success or failure and silently re-sending the action.

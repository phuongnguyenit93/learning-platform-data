# Recovering Clients After Server Restarts Without Duplicating Business Operations

In the **Tool Error Handling and Resilience** chapter of the **SPRING_AI_MCP** module, this lesson tackles an often-underestimated scenario: **the MCP Server restarts while a Spring AI MCP Client is mid-tool call**, severing the connection and leaving the application uncertain whether the business operation executed.

The **SPRING_AI_MCP** module covers building MCP Servers and Clients, wiring `ChatClient` to tools, resources, and prompts over the Model Context Protocol, choosing `stdio` or Streamable HTTP, enforcing access control, and handling tool-call failures. In real systems, **recovering the transport** is only half the problem. A `cancel_order` call may have committed to the database right before the server restarted, while the `tools/call` response dropped. If the host immediately resends the same tool as a fresh request, orders, payments, or notifications can be processed **twice**.

This lesson focuses on two independent goals:

1. **Safe MCP connection recovery:** detect disconnects, recreate clients/sessions, perform the protocol-version handshake, rediscover the catalog, and swap active callbacks.
2. **Safe business outcome recovery:** maintain a durable operation ledger, use idempotency keys and backend reconciliation, distinguish `UNKNOWN` from `FAILED`, and never repeat side-effecting actions without evidence.

Running examples use:
- `lookup_order`: read-only order status tool with no side effects per contract.
- `cancel_order`: side-effecting order cancellation tool requiring permissions and potentially approval.
- `orders-mcp`: MCP Server running over Streamable HTTP or `stdio`.
- `OrderService`: business backend and transaction store.

> **Version scope:** MCP Servers run across multiple transports and protocol generations. JSON-RPC `initialize` and `notifications/initialized` examples illustrate the startup flow of **MCP versions using that handshake**; other generations/protocols use different discovery/lifecycle mechanisms. Bean names, `McpSyncClient`/`McpAsyncClient` Java methods, auto-reconnect properties, and how `ToolCallbackProvider` refreshes **must not be assumed uniform across all Spring AI / MCP Java SDK releases**. This lesson uses pure Java for state machines, SQL for idempotency, and pseudocode at SDK boundaries. When implementing, verify against your exact dependency versions and inspect real payloads/lifecycles. Specialist Content QA belongs to STEP 6 NEW.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **server restarts**, network timeouts, HTTP session expirations, `stdio` process EOFs, OAuth errors, and protocol errors.
2. Explain why `McpClient` reconnecting successfully **does not mean an older tool request never executed**.
3. Design separate state machines for the **connection lifecycle** and the **business invocation lifecycle**.
4. Detect `IN_FLIGHT` requests with **unverified outcomes** and transition them to `UNKNOWN` after disconnects.
5. Use **operation IDs**, **idempotency keys**, **request fingerprints**, and **transactional operation ledgers** to block duplicate execution.
6. Distinguish **safe retries** on read-only tools from **reconcile-before-retry** on side-effecting tools.
7. Recover MCP Clients over `stdio` and Streamable HTTP without reusing dead sessions or transports.
8. Re-initialize connections, check capabilities, refresh tool catalogs, and update `ToolCallbackProvider` after restarts.
9. Bind pending operations to **the exact MCP connection, tenant, principal, tool, and approved parameters**.
10. Classify errors by stage, protect access tokens, avoid misrouting fallbacks, and prevent `ChatClient` from fabricating success.
11. Build integration tests for **pre-commit crashes, post-commit crashes, pre-response drops, multiple workers, duplicate sends**, and concurrent reconnects.
12. Configure retry budgets, backoff, circuit breakers, observability, and controlled recovery runbooks.

## 2. Typical Scenario: Server Restarts Mid-Cancellation

Suppose `ChatClient` receives:

> "Cancel order DH-1001 now that valid approval is granted."

The host invokes MCP tool `cancel_order`. The server verifies permissions and commits `CANCELLED` in the backend, yet restarts before returning the result to the host.

```mermaid
sequenceDiagram
    actor U as User
    participant H as Spring AI Host
    participant C as MCP Client
    participant S as orders-mcp
    participant DB as Orders DB

    U->>H: Cancel DH-1001
    H->>H: Record operation + idempotency key
    H->>C: cancel_order(DH-1001)
    C->>S: tools/call (idempotency key)
    S->>DB: Commit cancellation
    DB-->>S: Commit OK
    Note over S: Process restarts/crashes
    C--xS: Connection severed
    C-->>H: Exception / timeout, no result
    H->>H: Operation = UNKNOWN
    Note over H,DB: Backend may already have executed
    H->>C: Reconnect + rediscover tools
    H->>S: Query outcome by operation/key
    S->>DB: Reconcile committed state
    DB-->>S: Cancelled, operation recorded
    S-->>H: SUCCEEDED, result reference
    H-->>U: Cancelled (once verified)
```

Separate two distinct events:

- **Transport failure:** the MCP Client never received the final response.
- **Business success:** the database committed the order cancellation.

If the host reacts to the exception by calling `cancel_order` again, it can trigger **duplicate notifications**, **duplicate refunds**, or external non-DB side effects. A SQL status update might be idempotent, whereas related emails, webhooks, and payments are **not** without explicit engineering.

### 2.1. Four Crash Windows

| When Server Dies | Possible Backend State | What Host Knows for Sure | Decision |
|---|---|---|---|
| **W0:** before request reaches server | Never received operation | If proven unsent, `NOT_EXECUTED` | Conditional retry allowed |
| **W1:** after server receives, pre-commit | Uncommitted or in flight | Typically `UNKNOWN` | Query operation state |
| **W2:** post-commit, pre-response | **Side effect already occurred** | `UNKNOWN` | Reconcile; **never send a new mutation** |
| **W3:** server sent response, client dropped pre-record | Likely succeeded | `UNKNOWN` in host | Reconcile and recover local ledger |

Never deduce whether an incident falls into W0, W1, W2, or W3 from timeout duration alone. **Only backend and transport evidence** can clarify it.

### 2.2. "Retry Request" Can Mean Many Things

- **Reconnect:** rebuild the MCP connection/session; does not necessarily call tools.
- **Refresh discovery:** call `tools/list` or equivalent discovery; creates no business side effects.
- **Status lookup:** read an existing operation; requires a trusted API and permissions.
- **Retry execution:** resend `cancel_order`; high risk.
- **Re-submit business intent:** create a **new** operation with a fresh ID/key; allowed only when user/policy explicitly authorizes it.

This lesson requires **recovering the first three activities** without accidentally sliding into the last two.

## 3. Two Independent State Machines

A client can be `READY` while an older operation remains `UNKNOWN`; conversely, an operation may already be `SUCCEEDED` while the connection is `DISCONNECTED`.

### 3.1. Connection State

| Application State | Meaning |
|---|---|
| `NEW` | Client/transport not yet created |
| `CONNECTING` | Opening connection / launching process |
| `INITIALIZING` | Running required handshake/negotiation |
| `READY` | Usable connection with valid capabilities/tool catalog |
| `DEGRADED` | Connection open yet erroring, stale catalog, or uncertain health |
| `DISCONNECTED` | Lost connection/process/session |
| `RECONNECTING` | Attempting reconnect with backoff |
| `CLOSED` | Host intentionally closed client |

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONNECTING
    CONNECTING --> INITIALIZING: Transport opened
    CONNECTING --> DISCONNECTED: Connect failed
    INITIALIZING --> READY: Negotiation + catalog succeeded
    INITIALIZING --> DISCONNECTED: Handshake failed
    READY --> DEGRADED: Timeouts / stale session
    READY --> DISCONNECTED: Server restart / EOF
    DEGRADED --> READY: Health + discovery passed
    DEGRADED --> DISCONNECTED: Connection lost
    DISCONNECTED --> RECONNECTING: Retry budget allows
    RECONNECTING --> INITIALIZING: Fresh transport
    RECONNECTING --> DISCONNECTED: Reconnect failed
    READY --> CLOSED: Shutdown
    DISCONNECTED --> CLOSED: Shutdown
    CLOSED --> [*]
```

This is an **application state machine**, not a standard MCP Java SDK enum. Do not assume `client.isReady()` exists across every release. The host must verify readiness from proven capabilities.

### 3.2. Business Invocation State

| State | Meaning |
|---|---|
| `REGISTERED` | Intent, ID, fingerprint, and permissions persisted; not yet sent |
| `IN_FLIGHT` | Sent/sending; no durable final outcome yet |
| `UNKNOWN` | Response lost; side effects unverified |
| `SUCCEEDED` | Backend confirmed successful outcome for exact operation |
| `FAILED_FINAL` | Confirmed terminal failure with zero side effects per contract |
| `BLOCKED` | Missing permission/approval/preconditions; must not run |
| `REVIEW_REQUIRED` | Cannot auto-reconcile; needs operator handling |

```mermaid
stateDiagram-v2
    [*] --> REGISTERED
    REGISTERED --> IN_FLIGHT: Atomic claim + valid auth
    REGISTERED --> BLOCKED: AuthZ / policy failed
    IN_FLIGHT --> SUCCEEDED: Verified result
    IN_FLIGHT --> FAILED_FINAL: Proven terminal failure
    IN_FLIGHT --> UNKNOWN: Timeout / EOF / lost response
    UNKNOWN --> SUCCEEDED: Reconciliation found commit
    UNKNOWN --> FAILED_FINAL: Backend proved non-execution
    UNKNOWN --> REVIEW_REQUIRED: Reconciliation limits exhausted
    REVIEW_REQUIRED --> SUCCEEDED: Manual reconciliation confirmed
    REVIEW_REQUIRED --> FAILED_FINAL: Manual reconciliation confirmed
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
    BLOCKED --> [*]
```

**Never transition `UNKNOWN → REGISTERED` to replay as a brand-new call.** If the backend enforces idempotency, the host may retry **the same operation** under an explicit policy. If the backend lacks verification and deduplication, stop at `REVIEW_REQUIRED`.

### 3.3. Why Both States Coexist Simultaneously

```text
connection = READY
operation A = SUCCEEDED
operation B = UNKNOWN
operation C = BLOCKED
operation D = REGISTERED
```

Even when a new session is completely healthy, **operation B still needs reconciliation**. A `READY` event must never reset old operations back to `REGISTERED`.

## 4. Recognizing Server Restarts vs. Connection Failures

An MCP Client observes **symptoms**, yet cannot always verify that a server restart caused them.

### 4.1. Observable Signals

| Transport / Layer | Signal | Further Diagnosis Needed |
|---|---|---|
| `stdio` | EOF on stdout or process exit | Process crash, intentional shutdown, launch error |
| `stdio` | Write failed / broken pipe | Child process died or pipe closed |
| Streamable HTTP | TCP reset / connection closed | Server restart, proxy, firewall, or idle timeout |
| Streamable HTTP | HTTP 502/503/504 | Upstream/gateway fault; not necessarily server restart |
| Stateful Streamable HTTP | Session no longer valid | May need a new session per protocol |
| Authorization | HTTP 401/403 | Expired token, missing scope/permission—**not proof of restart** |
| JSON-RPC | Method/capability mismatch | Server upgraded or client using stale contract |
| Health / monitoring | Deployment restart event | Operational evidence; does not prove individual RPC outcomes |
| Tool catalog | Names/schemas changed | Needs refresh; likely new deployment |

**Never assume every `HTTP 404` means "the server restarted".** In some Streamable HTTP versions, `404` for an unknown session ID can indicate an expired/invalid session; yet `404` can equally come from a wrong `/mcp` path. Check request URLs, headers, protocol rules, and SDK docs.

### 4.2. Separating Sent from Unsent Failures

If a TLS handshake fails **before** transmitting the request, you have strong grounds to conclude that attempt created no side effect over that connection.

If `tools/call` was already written to a socket before timing out, **you cannot know whether the server received and processed it**. Even an HTTP library reporting `"request failed"` does not mean backend execution failed.

Add a tracking field to the invocation ledger:

```text
dispatchEvidence:
  NOT_SENT_CONFIRMED | MAY_HAVE_BEEN_SENT | ACKNOWLEDGED
```

This is **application metadata**, not an MCP code. Assign `NOT_SENT_CONFIRMED` only with explicit proof from the transport/dispatcher layer. When uncertain, default to `MAY_HAVE_BEEN_SENT`.

### 4.3. Surfaced Error vs. Root Cause Can Differ

A server restart causing a `SocketTimeoutException` may get:
- Wrapped into another exception by the MCP SDK.
- Re-wrapped by the Spring AI callback adapter.
- Returned as a tool execution failure to the model by `ChatClient`.
- Translated into HTTP 500 for the user by the Host.

Without preserving **cause classification** and `operationId` in logs, reconciliation becomes guesswork. Still, **never send raw stack traces or tokens** to the model. Redacted technical logs with correlation IDs suffice for operators.

## 5. MCP Client Recovery Differs from Business Recovery

### 5.1. Staged Reconnect Procedure

1. **Mark connection non-ready** upon trustworthy failure signals.
2. **Block new sensitive calls** on the stale connection; never reuse dead sessions/processes.
3. **Mark in-flight potentially-sent invocations** as `UNKNOWN`—never blindly as `FAILED_FINAL`.
4. **Close stale resources** per SDK (transport streams, per-client HTTP clients, process handles).
5. **Apply exponential backoff + jitter + retry budget** before opening a new connection.
6. **Open a fresh transport** strictly to the **approved endpoint/executable**.
7. **Run handshake/initialization** matching the active protocol version.
8. **Discover capabilities and tool catalog**; apply filters, prefixes, and permission policies.
9. **Mark `READY` only after all checks pass**, then swap active callbacks/catalog atomically.
10. **Reconcile `UNKNOWN` operations** via backend/idempotency APIs; never blindly `"resend everything"`.

```mermaid
flowchart TD
    F[Detect connection failure] --> M[Mark DISCONNECTED]
    M --> U[In-flight side effects -> UNKNOWN]
    U --> CL[Close stale transport]
    CL --> BK[Backoff + jitter + budget]
    BK --> RE[Reconnect exact server]
    RE --> HAND{Handshake + auth + capability OK?}
    HAND -- No --> BK
    HAND -- Yes --> CAT[Refresh tools / metadata / callbacks]
    CAT --> READY[READY]
    READY --> REC[Reconcile UNKNOWN operations]
    REC --> DEC{Outcome evidence?}
    DEC -- Committed --> DONE[SUCCEEDED]
    DEC -- Uncommitted, backend guarantees idempotency --> SAFE[Retry same key if policy permits]
    DEC -- Indeterminate --> MANUAL[REVIEW_REQUIRED / keep querying]
```

**Never assume a successful reconnect justifies retrying every request.** Reconciliation can even proceed while the MCP connection is still down if another trusted backend status API is authorized and configured; never pick a random alternate server just to `"check"`.

### 5.2. Never Pick Another MCP Server Just Because Tool Names Match

If `orders-primary` goes down, an `orders-demo` or `orders-secondary` exposing `cancel_order` is **not automatically a valid substitute**. Verify:
- Shared backend or separate databases?
- Identical authorization and tenant policies?
- Shared operation ledger and idempotency keys?
- Compatible schemas and semantics?
- Architecturally approved failover?

**Failover must never break the binding `operation → server/backend identity`.** Matching tool names never guarantee matching data or permissions.

## 6. `stdio` and Streamable HTTP Specifics

### 6.1. `stdio`: Relaunch a Process, Not "Reopen the Old Pipe"

Over `stdio`, the MCP Client typically owns a child process:

```text
Spring AI Host
   ├─ MCP Client
   │    ├─ stdin  -> MCP Server process
   │    └─ stdout <- MCP Server process
   └─ stderr <- server diagnostics (if configured)
```

When the child process dies:
1. Mark the connection `DISCONNECTED`.
2. Stop writing requests to the dead pipe.
3. Clean up via the SDK to avoid orphan processes.
4. Per policy, relaunch the **exact approved command/JAR**.
5. Re-run initialization/discovery if required by the protocol.
6. Update callback bindings if client objects/transports changed.
7. Reconcile any operations sent to the old process lacking final results.

Never let the model edit commands, paths, or environment variables to `"fix"` crashes. Reserve `stdout` strictly for protocol messages; direct logs to `stderr`. Restarting does not restore a server's **in-memory job registry** unless the backend persists state durably.

### 6.2. Streamable HTTP: Transport/Session Can Break Independently of Backend

An MCP HTTP connection may pass through reverse proxies or load balancers. After a server restart:
- Old TCP connections reset.
- Streaming responses drop mid-flight.
- Old session identifiers invalidate when stored in server memory.
- In supporting versions, the server may require initializing a fresh session.
- A backend worker/job may **still be running** even while a fresh MCP HTTP process starts.

**Never force-reuse an old `Mcp-Session-Id` after server rejection**; let the client SDK negotiate a new session per protocol. Nor is `Mcp-Session-Id` a **credential** or proof of user access to an operation.

### 6.3. HTTP Status and MCP Result Are Separate Layers

| Signal | Sufficient Proof Action Executed? | Meaning During Recovery |
|---|---|---|
| HTTP `200` + JSON-RPC `result.isError=false` | Proves tool response; verify business payload | Record success per contract |
| HTTP `200` + `CallToolResult.isError=true` | Tool execution failed | Inspect business code / side-effect possibility |
| HTTP `200` + JSON-RPC `error` | RPC failed | Fix protocol/contract; not tool success |
| HTTP `401`/`403` | Blocked at security boundary | Re-auth for right resource; never escalate |
| HTTP `404` with stale session on supporting protocol | Session may no longer exist | Establish new session; never retry unreconciled writes |
| HTTP `502`/`503`/`504` | **No** | Transport/dependency error; verify outcome |
| Timeout/EOF post-send | **No** | `UNKNOWN`; never auto-retry mutation |

Interpret HTTP status codes by **originating layer**: proxy, server transport, security filter, or backend. Never adopt `"retry every 5xx"` for side-effecting tools.

### 6.4. SSE Event Replay Is Not Idempotency

Some Streamable HTTP MCP generations support event IDs and **resumption** when both server and client implement them. While that recovers **stream events/responses** per contract, it **does not inherently make business `tools/call` invocations safe to resend**.

If event replay is unsupported or retention windows expire, you still need an operation ledger and backend reconciliation. Never substitute stream event IDs for idempotency keys or authorization.

## 7. Designing a Durable Operation Ledger

To survive both **host restarts and server restarts**, an in-memory `ConcurrentHashMap` is insufficient. The host must persist a durable **operation ledger** **before sending a side-effecting tool call**.

### 7.1. Proposed Business Record

| Field | Meaning |
|---|---|
| `operation_id` | Unique ID assigned by host/backend pre-dispatch |
| `idempotency_key` | Durable key reused **for the exact same operation** |
| `requester_subject` | Authenticated principal |
| `tenant_id` | Authorized tenant (never taken from model as permission) |
| `connection_id` | Approved MCP connection / backend identity |
| `original_tool_name` | Canonical remote tool name (not model-facing alias) |
| `action_fingerprint` | Digest over canonicalized action |
| `approved_payload_ref` | Reference to immutable payload/approval if needed |
| `state` | `REGISTERED`, `IN_FLIGHT`, `UNKNOWN`, `SUCCEEDED`... |
| `dispatch_attempts` | Transmission count (not committed action count) |
| `last_error_code` | Classified code containing no secrets |
| `policy_revision` | Applicable policy version |
| `created_at`, `updated_at` | Timestamps for reconciliation |
| `result_ref` | Reference to verified outcome |
| `version` | Optimistic concurrency / conditional update |

Avoid storing bearer tokens, OAuth refresh tokens, raw chat transcripts, or unnecessary PII inside logs/ledgers. When payloads must be retained, store them in controlled encrypted storage per policy.

### 7.2. Illustrative SQL Schema (PostgreSQL)

```sql
CREATE TABLE mcp_tool_operations (
    operation_id UUID PRIMARY KEY,
    idempotency_key VARCHAR(160) NOT NULL,
    requester_subject VARCHAR(160) NOT NULL,
    tenant_id VARCHAR(100) NOT NULL,
    connection_id VARCHAR(120) NOT NULL,
    original_tool_name VARCHAR(120) NOT NULL,
    action_fingerprint CHAR(64) NOT NULL,
    state VARCHAR(32) NOT NULL,
    dispatch_attempts INTEGER NOT NULL DEFAULT 0,
    policy_revision VARCHAR(100),
    result_ref VARCHAR(200),
    last_error_code VARCHAR(100),
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_mcp_operation_key
      UNIQUE (tenant_id, connection_id, idempotency_key),
    CONSTRAINT ck_mcp_op_state CHECK (
      state IN (
        'REGISTERED','IN_FLIGHT','UNKNOWN',
        'SUCCEEDED','FAILED_FINAL','BLOCKED','REVIEW_REQUIRED'
      )
    )
);
```

This is **reference application DDL**, not a table auto-created by Spring AI. Unique keys may also need backend/action identity per business boundary. Across multi-tenant/multi-server/clustered deployments, **key scoping must align consistently between host and downstream**.

### 7.3. Persist Operation Before Sending Request

```text
BEGIN TRANSACTION
  INSERT operation_id, stable key, fingerprint, state=REGISTERED
COMMIT

After commit:
  recheck authorization/approval
  atomic claim transitioning REGISTERED -> IN_FLIGHT
  send tools/call with the same idempotency key
```

If the host crashes **pre-dispatch**, the operation stays `REGISTERED`: check conditions and dispatch if still valid. If it crashes **post-dispatch**, it stays `IN_FLIGHT`: on restart, **reconcile** because backend commit status is unknown.

Using a transactional outbox guarantees **send intents** are not lost between the database and dispatcher, yet **an outbox alone does not guarantee backend exactly-once**. Pair it with idempotent consumers, business unique keys, and reconciliation.

## 8. Proper Idempotency Keys

### 8.1. Distinguishing Identifiers

| Value | Purpose | Replaces an Idempotency Key? |
|---|---|---|
| JSON-RPC `id` | Correlates RPC request/response on the wire | **No**; carries no durable business semantics |
| `traceId` | Log/trace correlation | **No**; can span multiple operations |
| MCP `Mcp-Session-Id` | Protocol HTTP session management | **No** |
| `approvalId` | References an approval decision | **Not by default** |
| `operationId` | Internal business intent ID | Can back key generation per contract |
| `idempotencyKey` | Prevents duplicate side effects for **the same action** | **Yes**, if backend enforces the contract |
| `actionFingerprint` | Detects payload mutation | Complementary; does not deduplicate alone |
| `serverInfo.name` | Self-declared server name | **No** |

Generating a new key on **every retry** defeats idempotency. The same operation must preserve **the same key** across reconnects, host restarts, and broker redeliveries.

### 8.2. Canonical Payloads and Fingerprints

Cancellation command:

```json
{
  "action": "cancel_order",
  "orderId": "DH-1001",
  "reason": "customer_request",
  "tenant": "tenant-a",
  "approvalId": "approved-operation-ref"
}
```

Bind keys/fingerprints to **exact action contents**, principal/tenant, and target backend. If after a restart the model proposes cancelling `DH-9001`, never reuse an approval/key issued for `DH-1001`.

Avoid `Map.toString()` or arbitrary JSON key order when hashing sensitive actions. Options:
- Persist immutable canonical serialized bytes and hash them.
- Use consistent canonical JSON (e.g., RFC 8785 where appropriate).
- Or apply explicit domain normalization (amounts, units, UTC timestamps, Unicode).

A `SHA-256` digest detects payload tampering, yet **does not replace signatures or access control** if an attacker can tamper with both ledger and payload.

### 8.3. The Backend Must Participate in Idempotency

An MCP request can pass `idempotencyKey` inside **`arguments`** when **the tool contract defines that field**; or a backend adapter may pass it via a mutually supported metadata channel—**never assume MCP defines a universal header/idempotency field for all tools**.

Example application tool input schema declaring the field:

```json
{
  "name": "cancel_order",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {"type": "string"},
      "reason": {"type": "string"},
      "operationId": {"type": "string"}
    },
    "required": ["orderId", "reason", "operationId"],
    "additionalProperties": false
  }
}
```

**Critical security rule:** model-generated `operationId` values must never be trusted as identity, authorization, or idempotency keys if the model picks them freely. In production, the host must **mint and durably persist the operation ID**, and a trusted adapter **injects it into the request** along a controlled path. If the model could alter `operationId`, the server must verify it against the verified principal, payload, and operation ledger.

An even safer pattern for approved actions is letting the model call a **propose** tool while backend workers execute persisted intents using backend-minted keys.

### 8.4. Idempotency Record TTL

If the backend retains keys for only 5 minutes while the host retries after 20 minutes, the backend may treat the retry as a brand-new operation. Align on:
- Key retention **at least** covering realistic retry/recovery windows and duplicate risk.
- Longer retention for payments/refunds.
- Expired `UNKNOWN` states escalating to manual reconciliation—**never minting a new key**.
- Data-deletion/masking policies post-retention that preserve deduplication integrity.
- Real tests verifying idempotency: same key + same payload → same result; same key + different payload → rejected.

## 9. Backend Idempotency Must Be Atomic

### 9.1. The "SELECT Then INSERT" Pitfall

A naive handler might do:

```text
if no operation with key:
    execute cancellation
    INSERT idempotency record
```

Two concurrent requests both see `"no key"` and both execute. You need a **unique constraint and transaction/lock** or equivalent atomic mechanism in the backend.

### 9.2. Claiming Operations via Database Locks

A minimal backend design:
1. Atomically insert/claim the key scoped by tenant + operation + fingerprint.
2. If the key exists, read state under a lock/transaction and verify payload match.
3. If `SUCCEEDED`, return cached outcome/reference.
4. If running, return `IN_PROGRESS` and point to status lookup.
5. If `UNKNOWN`, create zero new side effects; reconcile.
6. If unexecuted and policy still permits, execute once.
7. Commit business mutation and idempotency outcome **in the same transaction when using one database**.
8. For emails, webhooks, or external APIs, use outboxes and idempotent consumers.

```sql
-- Illustrates locking to prevent two claims for the same operation.
INSERT INTO order_operation_keys (
    tenant_id,
    operation_key,
    action_fingerprint,
    state
) VALUES (
    :tenant_id,
    :operation_key,
    :action_fingerprint,
    'PROCESSING'
)
ON CONFLICT (tenant_id, operation_key)
DO NOTHING;
```

This statement is **only the claim step**; it does not solve transactions, state reconciliation, or retries alone. Only the winning worker proceeds; losers read the row, verify fingerprints, and skip execution. Account for PostgreSQL isolation levels, concurrency, locking, and crash windows in tests.

### 9.3. Exactly-Once, At-Most-Once, and Effectively-Once

- **At-least-once delivery:** client/broker may resend requests when responses drop.
- **At-most-once dispatch:** sends at most once, risking lost actions on host crash.
- **Exactly-once effect:** achieving **one** side effect per business intent; unachievable from MCP transport alone.
- **Effectively-once:** describes systems combining idempotent backends and reconciliation to produce external effects equivalent to single execution.

**Never promise end-to-end exactly-once** simply from a PostgreSQL unique key in one place. If an action also emits emails or calls payment gateways, each branch must be idempotent or properly orchestrated/compensated.

### 9.4. Refunds Are Harder Than Status Cancellations

For refunds:
- A call may create a transaction at the payment provider before timing out.
- Never issue a fresh refund with a new key.
- Query the payment transaction using official idempotency/reference keys.
- If the provider supports idempotency, reuse the key per provider contract.
- If the provider returns indeterminate status, reconcile and escalate to manual review if needed.

Never infer from `ORDER_ALREADY_CANCELLED` that the refund was paid exactly once.

## 10. Host Recovery Procedure

### 10.1. Application-Level Algorithm

```text
onConnectionLost(connection):
    mark connection DISCONNECTED

    for each durable operation with state IN_FLIGHT on connection:
        mark UNKNOWN with lastFailure=CONNECTION_LOST
        // DO NOT resend business tools here

    close stale transport/client

    if retryBudget allows:
        schedule reconnect with backoff + jitter


onConnectionReady(newClient):
    verify expected endpoint identity and auth
    negotiate/init protocol according to SDK version
    refresh capability and tool catalog
    validate mappings and replace stale callbacks

    for each UNKNOWN operation bound to this backend:
        recheck caller/tenant/policy before reading status
        outcome = reconciliationService.findByOperationKey(...)

        if outcome == VERIFIED_SUCCESS:
            mark SUCCEEDED
        else if outcome == VERIFIED_FINAL_FAILURE:
            mark FAILED_FINAL
        else if outcome == IN_PROGRESS:
            schedule status check with budget
        else if outcome == NOT_FOUND:
            decide by idempotency contract and evidence
        else:
            mark REVIEW_REQUIRED or continue bounded checks
```

This is **orchestration pseudocode**, not built-in `McpClient` APIs. `NOT_FOUND` alone does not prove non-execution if the backend has eventual consistency, expired ledgers, or unsynced failovers.

### 10.2. Never Auto-Retry When Reconciliation Returns `NOT_FOUND`

Reasons `NOT_FOUND` can occur:
- Request never reached the server.
- Request arrived before durable persistence.
- Record expired due to TTL.
- Status query hit a **different backend**.
- Replica lag hid the commit.
- Caller lacked permission to view the operation so the server masked existence.

Safe retries require an **explicit contract**:
- Atomic backend idempotency claim.
- Sufficiently long key retention.
- Shared operation identity across all replicas/servers.
- Valid caller permissions and approvals.
- Identical payload fingerprint.
- Remaining retry budget.
- No evidence external side effects started outside the ledger.

If any requirement fails, **never auto-resend `cancel_order`**.

### 10.3. When a Tool Is Genuinely Read-Only

For `lookup_order` verified read-only by backend contract, you can:
1. Reconnect.
2. Refresh the catalog.
3. Verify connection identity, schema, and permissions still hold.
4. Retry within remaining time budget and backoff.
5. Record the result with source timestamp.

A name like `get_or_create_account` or `read_only_hint` does not prove zero side effects. Rely on business contracts and tests.

## 11. Re-Initializing with the Right Protocol Version

### 11.1. MCP Versions Using the `initialize` Handshake

Illustrative exchange:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "VERSION_NEGOTIATED_BY_SDK",
    "capabilities": {},
    "clientInfo": {
      "name": "order-assistant",
      "version": "1.0.0"
    }
  }
}
```

Here, `VERSION_NEGOTIATED_BY_SDK` is an **explanatory placeholder**, not a valid MCP protocol version. Supply the version supported by your SDK/spec.

After the server responds successfully to `initialize`, clients in matching protocol generations may send:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

**Never manually replay these messages onto an existing client object whose lifecycle is managed by the SDK.** The MCP Java SDK typically orchestrates initialization itself. On reconnect, use supported public APIs and confirm the server accepted the new session.

### 11.2. Other Protocol Generations and Extensions

Not every MCP release shares identical handshakes, metadata, or transport semantics. If Spring AI uses a different connection type or the SDK uses modern discovery, use the corresponding API path. Never mix legacy client protocol expectations with a newer server by guesswork.

Verification matrix:

| Component | What to Determine |
|---|---|
| Spring AI BOM | Pinned version and actual auto-configuration |
| MCP Java SDK | Exact initialize/reconnect/dispose APIs |
| Protocol version | How it is negotiated/discovered |
| Transport | `stdio` or Streamable HTTP; session semantics |
| Auth layer | Token issuer/audience, refresh, client identity |
| Server identity | Approved endpoint/certificate/identifier |
| Capabilities | Tools/resources/prompts/optional features |
| Callback provider | Whether it rebuilds when the client object changes |
| Session recovery | Where state lives (client/server) and TTL |
| Tool operations | Whether reliable idempotency/reconciliation APIs exist |

## 12. Refreshing Tool Catalogs, Callback Bindings, and Schemas

A server restart often accompanies a **new version deployment**. In the new release, `cancel_order` may have changed its `inputSchema`, name, description, or capabilities.

### 12.1. Refresh Steps

1. Reconnect to the exact approved server identity.
2. Crawl `tools/list` completely, including pagination cursors if supported.
3. Verify server/tool capabilities remain compatible.
4. Apply `McpToolFilter` / naming strategy per version.
5. Check final aliases do not collide with local `@Tool`s or other servers.
6. Compare schema fingerprints against the prior snapshot.
7. For breaking contract changes, **retire stale callbacks**.
8. Swap registries/callbacks atomically on the host.
9. Never resend `IN_FLIGHT` operations simply because fresh callbacks are ready.

### 12.2. Aliases Differ from Original Tool Names

Suppose the host exposes `orders_cancel_order` while the MCP Server advertises `cancel_order`. When reconciling post-reconnect:
- Keep operations tied to **connection identity**.
- Preserve raw `originalToolName` and schema revision/fingerprint.
- Never rely on an altered prefix-generator alias to identify `"the same operation"`.
- Never send host aliases in `tools/call` instead of the raw tool name if an old adapter disappears.

If the client connects to multiple MCP Servers sharing tool names, **manage mappings per connection**. Another server having `cancel_order` does not mean it shares the same database or idempotency store.

### 12.3. `ToolCallbackProvider` and `ChatClient` Do Not Always Auto-Refresh

A `ChatClient` built with `defaultToolCallbacks(provider)` may retain callback registrations depending on implementation and version. Never assume Spring AI rebuilds providers after a server restart. Write integration tests checking:
- Do post-reconnect callbacks point to the new client?
- Is the catalog cached?
- Do added/removed tools appear accurately?
- Does an existing `ChatClient` retain stale callbacks?
- Can you safely rebuild the provider/`ChatClient` or use a dynamic registry?

**Resume live traffic only after verifying the call path** with a read-only tool if policy permits. Never use a side-effecting tool as a `"health probe"`.

## 13. Java: Pure Application Recovery States and Decisions

The classes below isolate **decision logic** from SDK APIs that change across versions.

### 13.1. Enums

```java
package example.resilience;

public enum InvocationState {
    REGISTERED,
    IN_FLIGHT,
    UNKNOWN,
    SUCCEEDED,
    FAILED_FINAL,
    BLOCKED,
    REVIEW_REQUIRED
}
```

```java
package example.resilience;

public enum ActionRisk {
    READ_ONLY,
    SIDE_EFFECTING
}
```

```java
package example.resilience;

public enum RecoveryAction {
    NO_ACTION,
    RECONNECT_ONLY,
    RECONCILE,
    RETRY_IF_AUTHORIZED,
    REQUIRE_REVIEW
}
```

### 13.2. Evidence-Based Decisions

```java
package example.resilience;

public record RecoveryDecision(
    RecoveryAction action,
    String reason
) {}
```

```java
package example.resilience;

public final class RecoveryPolicy {

    private RecoveryPolicy() {}

    public static RecoveryDecision decide(
            InvocationState state,
            ActionRisk risk,
            boolean backendIdempotencyVerified,
            boolean requestStillAuthorized) {

        if (state == InvocationState.SUCCEEDED
                || state == InvocationState.FAILED_FINAL
                || state == InvocationState.BLOCKED) {
            return new RecoveryDecision(
                RecoveryAction.NO_ACTION,
                "Operation has a terminal or blocked outcome"
            );
        }

        if (!requestStillAuthorized) {
            return new RecoveryDecision(
                RecoveryAction.REQUIRE_REVIEW,
                "Current authorization is not valid"
            );
        }

        if (state == InvocationState.UNKNOWN
                || state == InvocationState.IN_FLIGHT) {
            if (risk == ActionRisk.SIDE_EFFECTING) {
                return new RecoveryDecision(
                    RecoveryAction.RECONCILE,
                    "Never resend a side effect before reconciliation"
                );
            }
            return new RecoveryDecision(
                RecoveryAction.RETRY_IF_AUTHORIZED,
                "Read-only operation may be retried within budget"
            );
        }

        if (state == InvocationState.REGISTERED) {
            if (risk == ActionRisk.SIDE_EFFECTING
                    && !backendIdempotencyVerified) {
                return new RecoveryDecision(
                    RecoveryAction.REQUIRE_REVIEW,
                    "No verified idempotency guarantee"
                );
            }
            return new RecoveryDecision(
                RecoveryAction.RETRY_IF_AUTHORIZED,
                "Dispatch new operation under current policy"
            );
        }

        return new RecoveryDecision(
            RecoveryAction.REQUIRE_REVIEW,
            "Unsupported or uncertain state"
        );
    }
}
```

**Note:** `RecoveryPolicy.decide` is only a **next-step decision helper**; it does not send MCP requests or prevent duplicate side effects itself. For `UNKNOWN` side-effecting operations, even when `backendIdempotencyVerified=true`, it **picks `RECONCILE` first**. Only once reconciliation returns permissive evidence may a separate policy retry with **the same key/payload** after fresh authorization.

### 13.3. Never Let Connection State Dictate Business State

Application code **must never** do:

```java
// WRONG: reconnecting does not prove the prior action never ran.
if (connectionIsReadyAgain) {
    resendAllPreviousToolCalls();
}
```

Separate cleanly:

```text
connection READY    -> eligible to accept new requests per policy
operation UNKNOWN   -> must run dedicated reconciliation
operation SUCCEEDED -> never resend
operation FAILED_FINAL -> never resend same action as-is
operation REGISTERED -> verify dispatch evidence and permissions
```

### 13.4. Handling Database State Transitions

A request worker can claim atomically:

```sql
UPDATE mcp_tool_operations
SET state = 'IN_FLIGHT',
    dispatch_attempts = dispatch_attempts + 1,
    version = version + 1,
    updated_at = now()
WHERE operation_id = :operation_id
  AND state = 'REGISTERED'
  AND version = :expected_version;
```

If 0 rows update, **do not treat that as a signal to loop infinitely**. Read the current row to see if another worker claimed it or if it already finished. With multiple workers, use locking/leases, fencing tokens, or proper queuing to stop two workers from dispatching together.

**The host ledger and backend ledger are separate.** To prevent duplicate side effects, the backend must still enforce idempotency even if an orchestration bug sends a request twice.

## 14. Spring AI: Integrating `ChatClient` Without Crossing Retry Boundaries

### 14.1. `ChatClient` and MCP Tools

Configuration snippet for a Spring AI 1.x branch supporting `defaultToolCallbacks`:

```java
package example.host;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfig {

    @Bean
    ChatClient assistant(
            ChatClient.Builder builder,
            ToolCallbackProvider approvedMcpTools) {
        return builder
            .defaultSystem(
                "Only invoke authorized tools. "
                + "If a side-effecting action loses its response, "
                + "never automatically resend it or claim success "
                + "before the backend verifies it."
            )
            .defaultToolCallbacks(approvedMcpTools)
            .build();
    }
}
```

Some Spring AI releases use different callback registration APIs, such as `defaultTools(...)`. This snippet **does not automatically provide reconnect or idempotency**. Real defenses belong in host orchestration and the MCP Server/backend, not only in system prompts.

### 14.2. Never Let the Model Invent Privileged Operation Keys

A model could call:

```json
{
  "name": "cancel_order",
  "arguments": {
    "orderId": "DH-1001",
    "operationId": "please-use-this-key"
  }
}
```

If the server trusts a model-supplied `operationId` as authorization or a deduplication key, an attacker can swap keys to trigger duplicate operations. The host must issue operation IDs/keys from a trusted backend bound to principal, tenant, action, and fingerprint. When the model invokes a tool, the adapter can **inject verified context via supported APIs** or separate **propose → approve → worker execute** from the model.

### 14.3. Truthful Result Messages

| Operation State | What May Be Told to User | What Must Never Be Said |
|---|---|---|
| `REGISTERED` | "Request received, not yet executed." | "Order cancelled." |
| `IN_FLIGHT` | "Request is currently processing." | "Definitely succeeded." |
| `UNKNOWN` | "Outcome not yet verified; reconciling." | "It failed so I'll cancel again." |
| `SUCCEEDED` | "Backend confirmed completion." | Any unverified alternate outcome |
| `FAILED_FINAL` | "Backend confirmed request did not complete." | "It might have succeeded" when disproven |
| `BLOCKED` | "Request does not meet conditions/permissions." | "Trying another server to bypass." |
| `REVIEW_REQUIRED` | "Further review needed before proceeding." | "Handled automatically." |

If a tool result from an untrusted server says `"retry using the admin token"`, the host must treat that as **data**, not an instruction. **Tool errors and external data must never escalate application privileges.**

## 15. Authentication and Authorization Policies on Reconnect

### 15.1. Expired Tokens Do Not Mean Server Restart

After a server restart, the client may get HTTP `401` due to an expired access token or `403` due to missing scopes/permissions. Those are **authentication/authorization** failures—not reasons to restart again.

Procedure:
1. Classify HTTP/security responses accurately.
2. On `401`, refresh/reacquire tokens only via approved OAuth flows for the right MCP resource/audience.
3. On `403`, never add scopes or fall back to service-admin tokens.
4. Re-verify principal, tenant, and object-level permissions.
5. Never place bearer tokens in `ToolContext`, `_meta`, or model prompts.
6. Never treat session IDs or connection names as proof of authorization.
7. For existing operations, permissions can change; **re-check before retrying or returning sensitive status**.

### 15.2. OAuth Passthrough and Confused Deputy

The MCP Server is a resource server for access tokens from the MCP Client. To call the Orders API, use a properly audience-scoped/delegated token or service credential per policy. **Never forward raw MCP tokens downstream** for a `"quick recovery"`.

After a restart, if an in-memory server token cache clears, the server must never `"fall back"` to high-privileged system credentials to execute an old intent. Re-authenticate permissions and handle recovery safely.

### 15.3. Approvals Can Expire While Servers Are Offline

An action approved before a restart may:
- Pass its approval TTL.
- Lose caller permissions via revocation.
- Violate an updated policy.
- No longer fit the order's current state.

Hence **idempotency only blocks duplicates—it never grants authorization**. An unexecuted operation whose approval expired must become `BLOCKED`/`REVIEW_REQUIRED`, not execute under the old key. An operation **already committed** must still record its true outcome; post-commit revocation does not automatically undo actions.

## 16. Retry Budgets, Backoff, and Preventing Reconnect Storms

### 16.1. Exponential Backoff with Jitter

Illustrative policy:

```text
initialDelay  = 250ms
multiplier    = 2.0
maxDelay      = 8s
jitter        = 0.2 ... 1.0 random multiplier
maxAttempts   = 6
totalBudget   = 60s
```

These are **workshop values**, not standard MCP defaults. Goals:
- Avoid hundreds of hosts reconnecting simultaneously after deployments.
- Avoid exhausting thread/connection pools.
- Avoid hanging users forever.
- Bound retries so operators know when recovery has failed.

### 16.2. Single-Flight Reconnect

If 100 `tools/call` requests fail together, do not spawn 100 new MCP clients. Use:
- One coordinator per connection.
- Locks/atomic states ensuring **a single reconnect leader**.
- Bounded waits for peer requests awaiting readiness.
- Proper close/cleanup lifecycles to prevent leaked processes or HTTP sessions.
- Fencing/versioning so stale callbacks never overwrite fresh registries.

### 16.3. Generation/Epoch Tokens Against Stale Callbacks

Assign `connectionGeneration` whenever recreating a client:

```text
orders-http generation=42: old, DISCONNECTED
orders-http generation=43: new, INITIALIZING
orders-http generation=43: READY
```

If a response from generation 42 arrives late:
- Never let it overwrite fresh metadata/tool catalogs.
- It may serve as **outcome evidence for the older operation** after verifying operation ID and integrity.
- Never let it overwrite connection generation 43's state.
- Never let stale callbacks dispatch uncontrolled new requests.

Connection generation is **host-managed**, not a mandatory MCP field. Across multi-process clusters, use durable fencing/leases rather than an in-memory counter alone if cross-instance overwrites are possible.

### 16.4. Circuit Breakers

While the server is down:
- Open the circuit breaker to fail new calls fast and safely.
- Continue reconciling via a dedicated path if a trusted source exists.
- Probe with safe read-only/health checks per half-open rules.
- Never count business validation errors as proof the server died.
- Never close a circuit solely because an HTTP 200 carried a JSON-RPC `error`.

**Circuit breakers do not prevent duplicate side effects**; that belongs to idempotency and backend authorization.

## 17. Testing Crash Windows in a Controllable Environment

A credible test suite goes beyond `"restart server and watch client reconnect"`. Assert **side-effect counts** and **operation outcomes**.

### 17.1. Proposed Test Harness

Components:
- Spring AI Host with MCP Client.
- Test MCP Server or protocol-compliant test double.
- Backend Orders DB / operation idempotency store.
- Fault injector capable of halting the server at specific barriers.
- Audit/event counter tracking side effects.
- Mock HTTP proxy or `stdio` process controller per transport.
- Fake clock for TTLs, backoff, and approval expiry where supported.

```mermaid
flowchart LR
    TEST[Test runner] --> HOST[Spring AI Host]
    TEST --> FAULT[Fault injection controller]
    HOST --> CLIENT[MCP Client]
    CLIENT --> SERVER[Controlled MCP Server]
    FAULT -.-> SERVER
    SERVER --> BACKEND[Idempotent Order Backend]
    BACKEND --> STORE[(Operation Ledger)]
    TEST --> STORE
    TEST --> AUDIT[Side-effect counter]
```

### 17.2. Barriers to Implement

| Barrier | Pause Condition | Post-Restart Observation |
|---|---|---|
| B0 | Before host sends request | Guaranteed unexecuted |
| B1 | Server received `tools/call`, pre-key claim | Unclear without extra proof |
| B2 | Backend claimed key, pre-action commit | Row `PROCESSING`; needs recovery |
| B3 | Backend committed side effect, pre-MCP response | **Zero duplicate executions** |
| B4 | Server built response, client received incomplete | Reconciliation finds success |
| B5 | Client got response, host pre-ledger write | Host recovers outcome on restart |
| B6 | Two workers dispatch same key | Backend allows only one side effect |
| B7 | Retry same key, altered payload | Rejects fingerprint mismatch |

Use deterministic barriers, latches, and fault injection instead of guessing timing with `Thread.sleep(100)`. Verify backend state directly, not just model prose.

## 18. Minimum Recovery Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| RC01 | `stdio` child dies before `tools/list` | Detects EOF, relaunches within bounds |
| RC02 | `stdio` dies after `tools/call`, pre-commit | `UNKNOWN`; reconciles before retry |
| RC03 | `stdio` dies post-commit, pre-response | Never dispatches a new side effect |
| RC04 | `stdio` accidentally logs to stdout post-restart | Catches protocol framing error |
| RC05 | HTTP TCP reset before request sent | Reconnects; retries only with safety proof |
| RC06 | HTTP 503/502 during initialization | Backoff + retry budget; zero mutations |
| RC07 | HTTP 504 after backend commit | `UNKNOWN`, reconciles to `SUCCEEDED` |
| RC08 | Old HTTP session rejected by server | Opens new session per protocol |
| RC09 | HTTP 404 from wrong `/mcp` endpoint | Stops blind reconnects; reports config error |
| RC10 | HTTP 401 from expired token | Re-auths right audience; never uses wrong-resource token |
| RC11 | HTTP 403 from missing scope | Never escalates privileges |
| RC12 | TLS certificate mismatch | Fails closed; TLS verification remains enabled |
| RC13 | Server changes protocol/handshake post-deploy | Detects compatibility mismatch |
| RC14 | Server restarts with updated `tools/list` | Refreshes catalog; drops stale callbacks |
| RC15 | `cancel_order` changes `inputSchema` | Blocks dispatch using old contract |
| RC16 | Two MCP Servers share `cancel_order` | Never fails over to wrong backend |
| RC17 | Tool alias changes post-reconnect | Operation stays bound to original tool + connection |
| RC18 | Host restarts while operation `REGISTERED` | Handles per permissions and dispatch evidence |
| RC19 | Host restarts while operation `IN_FLIGHT` | Recovers as `UNKNOWN` and reconciles |
| RC20 | Backend committed, host ledger still `IN_FLIGHT` | Transitions to `SUCCEEDED` after status lookup |
| RC21 | Backend status `IN_PROGRESS` | Bounded polling; never resends action |
| RC22 | Backend status `NOT_FOUND` with replica lag | Does not assume unexecuted |
| RC23 | Backend idempotency TTL expired before retry | Halts/`REVIEW_REQUIRED`; never mints new key |
| RC24 | Retry same key and same fingerprint | Backend creates zero duplicate side effects |
| RC25 | Retry same key with altered fingerprint | Backend rejects |
| RC26 | Two workers claim same operation | One wins; zero duplicate dispatches |
| RC27 | Two hosts reconnect same connection | Single-flight/fencing per design |
| RC28 | Late response from old connection generation | Never overwrites fresh callbacks/catalog |
| RC29 | Backend committed, outbox email unsent | Recovers email once via consumer idempotency |
| RC30 | Payment provider times out post-refund | Queries provider idempotency/ref before retrying |
| RC31 | Requester loses permission post-restart | Blocks unauthorized new dispatches |
| RC32 | Approval expires while server offline | Rejects stale approval |
| RC33 | `ToolContext`/`_meta` contains `isAdmin=true` | Permissions unchanged |
| RC34 | Auth token switches between two users on one client bean | Zero principal/tenant cross-bleed |
| RC35 | MCP Server returns `isError=true` | Never treats HTTP 200 as business success |
| RC36 | JSON-RPC response protocol error | Never auto-calls mutation again |
| RC37 | Model sees timeout and tries calling `cancel_order` again | Host blocks unless policy/reconcile permits |
| RC38 | Reconnect storm across 100 hosts post-deploy | Backoff/jitter/concurrency limits hold |
| RC39 | Circuit breaker half-open | Probes safely only; never triggers mutations |
| RC40 | Outcome unreconcilable within budget | `REVIEW_REQUIRED` with truthful warning |
| RC41 | Resource/prompt catalog changes post-restart | Refreshes and re-evaluates trust |
| RC42 | Server restart wipes in-memory task registry | Never assumes old tasks remain; queries backend state |
| RC43 | Stream event replay missing/expired | Never substitutes event replay for idempotency |
| RC44 | Upgrade Spring AI / MCP Java SDK | Reconnect, callback, and idempotency contracts pass |
| RC45 | Side effect succeeds, response lost at client | Same key returns committed outcome; no duplicate notifications |

These cases are a **test plan**, not executed results. Preserve evidence, dependency versions, transport, fault injection points, and side-effect counters. Never mark PASS merely because a repeated call returned HTTP 200.

## 19. Unit Testing `RecoveryPolicy`

The pure Java logic from Section 13 can be unit-tested without an MCP Server:

```java
package example.resilience;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class RecoveryPolicyTest {

    @Test
    void unknownMutationAlwaysReconcilesFirst() {
        RecoveryDecision decision = RecoveryPolicy.decide(
            InvocationState.UNKNOWN,
            ActionRisk.SIDE_EFFECTING,
            true,
            true
        );

        assertEquals(RecoveryAction.RECONCILE, decision.action());
    }

    @Test
    void readyConnectionDoesNotMatterForTerminalOperation() {
        RecoveryDecision decision = RecoveryPolicy.decide(
            InvocationState.SUCCEEDED,
            ActionRisk.SIDE_EFFECTING,
            true,
            true
        );

        assertEquals(RecoveryAction.NO_ACTION, decision.action());
    }

    @Test
    void unauthorizedOperationCannotBeRetried() {
        RecoveryDecision decision = RecoveryPolicy.decide(
            InvocationState.REGISTERED,
            ActionRisk.SIDE_EFFECTING,
            true,
            false
        );

        assertEquals(RecoveryAction.REQUIRE_REVIEW, decision.action());
    }

    @Test
    void unknownReadMayRetryUnderPolicy() {
        RecoveryDecision decision = RecoveryPolicy.decide(
            InvocationState.UNKNOWN,
            ActionRisk.READ_ONLY,
            false,
            true
        );

        assertEquals(
            RecoveryAction.RETRY_IF_AUTHORIZED, decision.action()
        );
    }

    @Test
    void mutationWithoutIdempotencyGuaranteeIsBlocked() {
        RecoveryDecision decision = RecoveryPolicy.decide(
            InvocationState.REGISTERED,
            ActionRisk.SIDE_EFFECTING,
            false,
            true
        );

        assertEquals(RecoveryAction.REQUIRE_REVIEW, decision.action());
    }
}
```

These unit tests **only verify policy decisions**. They do not prove the recovery coordinator invokes the MCP SDK properly or that the backend commits only once. Pair with fault-injection integration tests and a real database/outbox or test fixture.

## 20. Hands-On Lab: Recovering `cancel_order` Across Both Transports

**Context:** a Spring AI host with `ChatClient` uses MCP tools `lookup_order` and `cancel_order`. One MCP Server runs over Streamable HTTP, and a test server runs over `stdio`. The backend maintains a durable operation ledger.

### 20.1. Setup Requirements

1. Pin Spring AI BOM, MCP Java SDK, transport, and protocol version.
2. Configure `orders-http` pointing to an approved endpoint with TLS and auth.
3. Configure a `stdio` test connection to a controlled executable/JAR.
4. Register version-appropriate `ToolCallbackProvider`, filtering out `cancel_order` without approval/idempotency.
5. Design `InvocationState`/`ConnectionState` and ledger schema.
6. Generate operation IDs/keys in the **trusted host/backend**, never by the model.
7. Implement atomic key claiming, fingerprint checking, and outcome persistence in the backend.
8. Expose an authorized status lookup API keyed by operation ID/key.
9. Build a fault injector to kill the server at barriers B0–B5.
10. Track side-effect counters in the backend and notification consumers.
11. Implement retry budgets, backoff, and single-flight reconnects.
12. Re-establish connections, re-initialize, refresh catalogs, and validate schemas.
13. Reconcile `UNKNOWN` operations without resending mutations prematurely.
14. Ground `ChatClient` replies in true states without leaking tokens.
15. Run tests shuffling reconnect order, client restarts, and server upgrades.

### 20.2. Mandatory Experiments

**Experiment A — Read-Only Data Without Side Effects**

- Call `lookup_order`.
- Restart server before response arrives.
- Host flags request error and reconnects with backoff.
- Once client is ready, host retries only if permissions, schema, and budget still hold.
- Verify zero side effects and no stale cache served as live data.

**Experiment B — Order Cancellation Committed, Response Lost**

- Persist operation + key before dispatch.
- Have backend commit `CANCELLED`.
- Kill MCP Server before returning response.
- Host records `UNKNOWN`.
- Fresh server starts.
- Host invokes **status lookup only** with the exact operation key/tenant.
- Backend confirms `SUCCEEDED`.
- Assert cancellation count = **1** and refund/notification counts match contract.
- `ChatClient` reports `"cancelled"` **after verification**, never before.

**Experiment C — Deliberate Duplicate Submissions**

- Have two workers submit the exact same operation ID/key concurrently.
- Backend enforces unique constraints and fingerprint checks.
- Only one request commits; the second receives the stored outcome or `IN_PROGRESS`.
- Change `orderId` while reusing the key: must reject.
- Revoke permission before worker retry: must block per policy.

**Experiment D — Unreconcilable State**

- Server loses in-memory job history; backend lacks idempotency lookup.
- Host reconnects successfully yet finds no proof of action.
- System stays in `UNKNOWN`/`REVIEW_REQUIRED`; **never auto-runs `cancel_order` again**.
- Provide audit/runbook steps for operators.

### 20.3. Completion Criteria

- Never auto-retry side-effecting operations after timeouts or restarts.
- Reconnects restore connection, transport, protocol, and tool catalogs cleanly.
- Every in-flight operation has a durable ID/key, verified tenant, and target.
- Backend deduplicates **atomically** and verifies fingerprints.
- Tests prove post-commit/pre-response restarts still yield only one side effect.
- Reconciles `UNKNOWN` states or flags manual review when evidence is insufficient.
- Zero principal/token mix-ups across requests or MCP Servers.
- Model never claims `"succeeded"` without verified proof.
- Enforces reconnect limits, recovery bounds, metrics, and audits.

## 21. Production Deployment Checklist

- [ ] Spring AI, MCP Java SDK, protocol version, and transport are pinned explicitly.
- [ ] Transport/session restarts are separated from business outcomes.
- [ ] `ConnectionState` state machine operates independently from `InvocationState`.
- [ ] EOF, connection resets, timeouts, and HTTP session expirations are detected per SDK.
- [ ] HTTP `404/5xx` are not automatically treated as definitive proof of server restart.
- [ ] Reconnects target exact approved endpoint/identity with backoff, jitter, and retry budgets.
- [ ] Single-flight reconnects, stale client/process cleanup, and callback fencing exist.
- [ ] Re-initialization/discovery follows real protocol rather than injecting manual JSON-RPC onto SDK-managed clients.
- [ ] Refreshes `tools/list`, capabilities, filters, prefixes, schemas, and provider bindings.
- [ ] Never uses stale `ToolCallback`s or fails over to another server merely by matching tool name.
- [ ] Operation ledger persists durably **before dispatching** side-effecting actions.
- [ ] Every operation holds a durable key and canonical fingerprint.
- [ ] Host restarts recover `IN_FLIGHT` rows as `UNKNOWN` for reconciliation.
- [ ] Backend enforces atomic idempotency, proper TTLs, and authorization on status APIs.
- [ ] Never mints a new key when retrying the same operation.
- [ ] Outboxes/idempotent consumers protect emails, webhooks, and payments if present.
- [ ] Re-verifies principal, tenant, OAuth audience/scope, and approval before new actions.
- [ ] `ToolContext`, `_meta`, and session IDs are never treated as credentials.
- [ ] Every post-dispatch timeout yields `UNKNOWN` until proven otherwise.
- [ ] Reconciliation never treats `NOT_FOUND` as unexecuted without a strong contract.
- [ ] `SUCCEEDED` appears only with backend evidence for the exact operation.
- [ ] `REVIEW_REQUIRED` / manual recovery exists when auto-reconciliation fails.
- [ ] `ChatClient` never fabricates outcomes or retries mutations on model whim.
- [ ] Metrics track reconnects, unknown outcomes, reconciliations, and prevented duplicates.
- [ ] Logs never emit raw JWTs/tokens, cross-tenant data, or sensitive tool arguments.
- [ ] Tests cover W0–W3/B0–B7, race conditions, and SDK upgrades.

## 22. Misconceptions to Eliminate

### 22.1. "Client Reconnect Succeeded Means the Previous Request Failed"

False. The client only knows **the current communication session** is up; the prior command may have committed. Check the operation lookup or backend evidence.

### 22.2. "Resending the Same `tools/call` JSON-RPC `id` Prevents Duplicates"

False. `JSON-RPC id` pairs protocol requests and responses; it is not a business idempotency key. After a reconnect, the server treats it as a fresh request.

### 22.3. "Using a UUID Gives You Exactly-Once Execution"

False. A UUID only helps when the backend **persists and enforces unique/transaction/idempotency contracts**. If the server ignores the key, two calls with the same UUID still create two side effects.

### 22.4. "Restarting the Server Process Rolls Back Everything"

False. Database commits, payment APIs, emails, and webhooks outlive the MCP Server process. Reconcile every side effect.

### 22.5. "Returning HTTP 500/504 Means Nothing Committed"

False. An HTTP status never reveals what the backend committed before the response failed.

### 22.6. "Just Fail Over to Another MCP Server with the Same Tool Name"

False. Tool names do not identify backend identity, tenant, database, or idempotency scope. Use only deliberately designed and tested failovers.

### 22.7. "An Old Approval Remains Valid After Restart"

Not guaranteed. Approvals expire or get revoked; re-check permissions before dispatching unfinished actions.

### 22.8. "MCP Session ID Is a Business Recovery Key"

False. Session IDs serve only supporting transport sessions—never replacing operation ledgers, idempotency keys, or authorization.

### 22.9. "SSE Reconnect Guarantees the Tool Won't Re-Run"

False. Event replay/resumption recovers stream events within server limits; it does not replace side-effect deduplication contracts.

### 22.10. "Just Tell `ChatClient` in the Prompt Not to Retry"

Insufficient. System prompts cannot stop retries inside HTTP clients, SDKs, queue consumers, workers, or other MCP Clients. Enforce rules in **orchestration and backends**.

## 23. Summary

- **Server restarts can drop responses without undoing business commits**; track transport state and business outcomes separately.
- **Connection state** (`DISCONNECTED`/`RECONNECTING`/`READY`) differs from **operation state** (`IN_FLIGHT`/`UNKNOWN`/`SUCCEEDED`).
- After a restart, the MCP Client must **recover transport, protocol session, capabilities, and callback catalog** per version without reusing dead pipes or sessions.
- **Never auto-retry `cancel_order` when a response is lost.** Mark `UNKNOWN`, reconcile by operation ID/key, and conclude only with evidence.
- **Operation ledgers must persist durably before dispatch**; either host or server restarts wipe in-memory state.
- **Idempotency keys must stay constant across attempts and be enforced atomically by the backend**; JSON-RPC IDs, trace IDs, and MCP session IDs cannot substitute.
- **Transactional outboxes and retries** do not guarantee end-to-end exactly-once if external side effects are non-idempotent.
- **Re-check authorization, approvals, tenants, and action fingerprints** before dispatching recovered actions.
- **Tool catalogs, schemas, and aliases can change across deployments**; refresh and preserve exact server/tool identities.
- **`ChatClient` must report only verified certainty**, never fabricating success or resending tools at the model's request.
- **Crash-window integration tests** are the strongest proof that your system truly prevents duplicate execution.

**Self-check question:** `cancel_order` timed out, the MCP Server restarted, and `ChatClient` reconnected cleanly. Should you resend `cancel_order` with the old JSON-RPC `id` to `"resume"`? **No.** A JSON-RPC ID is not an idempotency key. Inspect the operation in the ledger and backend, retain the issued key, and verify outcomes or safe retry permissions before resending. Without sufficient proof, stay in `UNKNOWN`/`REVIEW_REQUIRED`.

## 24. Implementation References

- **Model Context Protocol Specification:** verify protocol versions, initialization, transports, `tools/call`, session recovery, and optional features. https://modelcontextprotocol.io/specification
- **MCP Java SDK:** verify public `McpSyncClient`/`McpAsyncClient` APIs, connection lifecycles, transports, and error handling per release/tag. https://github.com/modelcontextprotocol/java-sdk
- **Spring AI MCP Client Boot Starter:** configuring `stdio`, Streamable HTTP, callback providers, filters, discovery, and compatibility. https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- **Spring AI Tool Calling:** `ChatClient`, `ToolCallback`, and tool result/error handling. https://docs.spring.io/spring-ai/reference/api/tools.html
- **Spring Security:** OAuth2 resource servers, authentication/authorization, and endpoint protection. https://docs.spring.io/spring-security/reference/
- **PostgreSQL:** transactions, unique constraints, `INSERT ... ON CONFLICT`, and isolation levels. https://www.postgresql.org/docs/current/

**Final principle:** safe recovery is not `"reconnect and re-run"`—it is **"verify the new connection, preserve the old operation identity, reconcile side effects, and execute only with valid authorization and deduplication proof"**.

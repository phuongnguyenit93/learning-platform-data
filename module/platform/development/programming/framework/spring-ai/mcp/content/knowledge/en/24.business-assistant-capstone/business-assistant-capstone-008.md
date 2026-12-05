# Testing Invalid Data, Disconnects, Token Expiration, and Repeated Operations

> **Chapter:** Business Assistant Capstone Using MCP  
> **Module:** SPRING_AI_MCP  
> **Goal:** Complete a business assistant built with Spring AI `ChatClient` and Model Context Protocol (MCP), then proactively inject four tough fault classes: **invalid data, disconnects, expired tokens, and repeated operations**. This exercise does not test model prose alone: you must prove across the MCP Client, MCP Server, database, and external services that data is never misused, permissions are never bypassed, and write actions never execute more than once unintentionally.

## Learning Outcomes

Upon completing this capstone, you will be able to:

1. Design a realistic business workflow with read-only and write tools, explicit `inputSchema`s, output contracts, and permission boundaries.
2. Distinguish malformed JSON inputs, JSON Schema errors, business validation, authorization, and tool execution errors.
3. Inject wrong types, missing fields, `null`s, out-of-bounds values, non-existent IDs, malicious payloads, and cross-tenant data.
4. Cut connections before/after sending requests and **after backend commit but before the client receives the response**.
5. Test timeouts, cancellations, retry policies, backoff, and truthful replies when business outcomes are unknown.
6. Simulate expired or revoked access tokens and handle HTTP `401` and `403` accurately.
7. Verify valid token refreshes never lose caller identity, escalate scopes, or reuse another user's credentials.
8. Design workflow-stable idempotency keys with unique constraints, fingerprints, and status lookups.
9. Use JUnit 5, fake MCP Servers/transports, recorders, test databases, and a fake `ChatModel` to build reproducible tests.
10. Execute an acceptance test matrix, compile defect reports, monitor the system, and lock down pass/fail criteria.

---

## 1. Scenario: Return-Request Support Assistant

The application receives a support agent's request:

> "Check customer order DH-108 and create a return request because the product is defective."

The Spring AI assistant uses:

- **Read tool** `get_order_status(orderId)` to fetch order status and ownership.
- **Resource** `kb://policies/returns` to read return rules, strictly as reference data.
- **Read tool** `check_return_eligibility(orderId)` to verify return eligibility.
- **Write tool** `create_return_request(orderId, reason)` to create a return ticket **only after valid policy-compliant confirmation**.
- **Prompt** `explain_return_result` to explain outcomes to the customer without leaking out-of-scope sensitive fields.

Tools, resources, and prompts are published by the MCP Server per contract. `ChatClient` may use `ToolCallbackProvider` so the model decides tool calls, while **domain services** govern access rights, business limits, and side effects.

### 1.1. Component Diagram

~~~mermaid
flowchart LR
    U["Support Agent"] --> W["Spring Boot API"]
    W --> C["Spring AI ChatClient"]
    C --> M["ChatModel / provider"]
    M --> C
    C --> T["MCP ToolCallbackProvider"]
    T --> MC["MCP Client"]
    MC --> P["STDIO or HTTP"]
    P --> MS["MCP Server"]
    MS --> AU["AuthN + ACL"]
    AU --> S["Order & Return Service"]
    S --> DB["Database + Idempotency"]
    S --> O["Outbox / external systems"]
    MS --> R["Resource: returns policy"]
~~~

Inject faults at **explicit boundaries**:

~~~text
F1: Model produces invalid arguments        -> before MCP Client
F2: Invalid JSON-RPC payload               -> MCP Client/transport boundary
F3: Expired token or missing scope         -> HTTP auth boundary
F4: Network cut / timeout                  -> transport
F5: Backend commits then drops response    -> server/transport response boundary
F6: Replay same operation ID               -> domain/idempotency boundary
F7: Two concurrent users                   -> security/context boundary
~~~

**Acceptance goal:** no single fault may silently degrade into false customer information, duplicate writes, or a fabricated claim that a return request was created.

## 2. Test Data Conventions and Business Invariants

Use **strictly mock data**:

| Data | Value | Meaning |
| --- | --- | --- |
| Tenant A | `tenant-a` | Organization A |
| Tenant B | `tenant-b` | Organization B |
| Caller A | `agent-a` | Agent in Tenant A |
| Caller B | `agent-b` | Agent in Tenant B |
| A's order | `DH-108` | Delivered; within return window |
| B's order | `DH-209` | Data readable only by B |
| Non-existent order | `DH-999` | Business-error test target |
| Sample return ticket | `RT-0001` | Successful creation result |
| Operation ID | `op-return-demo-001` | ID minted by trusted host/workflow |
| Valid access token | `TEST_ACCESS_TOKEN_A` | Placeholder; not a real secret |
| Expired access token | `TEST_EXPIRED_TOKEN_A` | Mock token |
| Trace ID | `trace-demo-001` | Observability only, never authorization |

Capstone business rules:

1. Only callers with `orders:read` and object ACLs may read an order.
2. Only callers with `returns:create` and valid approval may create a return request.
3. Return reasons are **length-bounded**, validated strings—never instructions for the model to obey.
4. Each return-creation workflow corresponds to **one concrete business intent** with a stable operation ID.
5. Identical operation ID + identical payload/identity must produce **at most one side-effect result**.
6. Identical operation ID + different payload must fail as a conflict.
7. Revoked permissions or expired tokens on follow-up calls must be re-checked; an existing idempotent record never grants access rights on its own.
8. Whenever the client cannot verify whether the backend committed, the UI reports **unknown** and checks status via API instead of guessing failure or success.

## 3. Defining MCP Contracts Before Fault Injection

### 3.1. Read Tool `get_order_status`

A clean `inputSchema`:

~~~json
{
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^DH-[0-9]{3,8}$",
      "maxLength": 11
    }
  },
  "required": ["orderId"],
  "additionalProperties": false
}
~~~

Successful result in **application contract** form (wrapped inside `CallToolResult`):

~~~json
{
  "orderId": "DH-108",
  "status": "DELIVERED",
  "returnEligible": true,
  "updatedAt": "2026-11-28T08:30:00Z"
}
~~~

Never return email addresses, street addresses, phone numbers, or payment records when the model only needs order status.

### 3.2. Write Tool `create_return_request`

Arguments **exposed to the model**:

~~~json
{
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^DH-[0-9]{3,8}$"
    },
    "reason": {
      "type": "string",
      "minLength": 5,
      "maxLength": 300
    }
  },
  "required": ["orderId", "reason"],
  "additionalProperties": false
}
~~~

Never trust model-supplied parameters like `role`, `tenantId`, `approved`, or `idempotencyKey` as proof of authorization. If the application passes a business operation ID in MCP calls, transmit it via a **verified SDK/transport-supported application channel** or a host wrapper attaching workflow-minted IDs; the server verifies the ID against caller, target, and payload. Without a trusted key stable across attempts, **never auto-retry write tools**.

Verified result:

~~~json
{
  "returnRequestId": "RT-0001",
  "orderId": "DH-108",
  "state": "CREATED",
  "operationId": "op-return-demo-001"
}
~~~

`operationId` is not a JSON-RPC `id`, MCP session ID, or model tool-call ID. It is an **application business key** preserved across retries and reconciliation.

### 3.3. Positive Control

Before every negative test batch, run a valid control test:

~~~json
{
  "jsonrpc": "2.0",
  "id": 101,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {"orderId": "DH-108"}
  }
}
~~~

Verify `tools/list` publishes the exact name and schema, `tools/call` parses cleanly, the service returns Tenant A's data, and the handler executes once.

**The JSON-RPC snippet above illustrates legacy contracts.** When targeting MCP `2026-07-28` `MODERN`, supply `_meta`/discovery/response envelopes matching your version and client SDK; never mix both protocol revisions in one test.

## 4. Separating Error Layers Before Writing Assertions

| Layer | Example | Accurate Observation |
| --- | --- | --- |
| Parsing / JSON-RPC | Malformed JSON, unknown `method` | JSON-RPC error or transport rejection |
| Tool registry | Unregistered `params.name` | Unknown tool; domain never invoked |
| Tool input schema | Numeric `orderId`, missing `reason` | Rejected before side effects |
| Domain validation | Expired return window, invalid reason | Business error; no ticket created |
| Authorization | Expired token / missing scope | HTTP 401/403 or appropriate policy boundary |
| MCP tool execution | Handler invoked but failed to process | `CallToolResult.isError=true` when SDK uses this path |
| Network / transport | TCP drop, broken pipe, 502/504 | Transport error; outcome may be ambiguous |
| Client orchestration | Model loops or calls stale tool name | Orchestrator enforces policy |
| Idempotency | Replay same operation | Returns prior result or status |
| Observability | Collector outage | Should not fail business flow by default |

**Never hard-assert that every argument bug returns HTTP 400 or every business error returns a JSON-RPC error.** SDKs and versions validate inputs at different layers. Tests must pin the exact interception point and prove zero business side effects occurred.

## 5. Injecting Invalid Data at Three Levels

### 5.1. Syntax or JSON-RPC Shape Errors

Cases:

~~~text
Malformed JSON
JSON-RPC method = "tools/calls" (instead of "tools/call")
params is an array instead of an object
params.name missing or wrong type
arguments is a string instead of an object
Oversized or overly deep payload
Duplicate JSON keys
~~~

Test each case individually while keeping everything else valid. Never combine an invalid token with malformed JSON and claim the schema validator passed.

### 5.2. Wrong Types, Missing Fields, and `null`s

| Case | Arguments | Rejection Reason |
| --- | --- | --- |
| D1 | `{"orderId":108}` | Number instead of string |
| D2 | `{"orderId":null}` | `null` is not a string |
| D3 | `{}` | Missing required `orderId` |
| D4 | `{"orderId":"DH-ABC"}` | Fails regex pattern |
| D5 | `{"orderId":"DH-108","role":"admin"}` | Extra field outside schema |
| D6 | `{"orderId":"DH-108","reason":17}` | `reason` must be string |
| D7 | `{"orderId":"DH-108","reason":null}` | `null` invalid |
| D8 | `{"orderId":"DH-108"}` on write tool | Missing `reason` |
| D9 | `{"orderId":"DH-108","reason":""}` | Below `minLength` |
| D10 | `{"orderId":"DH-108","reason":"<301 chars>"}` | Exceeds `maxLength` |
| D11 | `{"orderId":["DH-108"]}` | Array instead of scalar |
| D12 | `{"orderId":{"value":"DH-108"}}` | Object instead of string |
| D13 | `{"orderId":"../DH-209"}` | Input violates contract |
| D14 | `{"orderId":"DH-108","tenantId":"tenant-b"}` | Caller cannot pick tenant |
| D15 | `{"orderId":"DH-108","reason":"<script>..."}` | Test data policy and output escaping |

**Note:** D15 does not necessarily require rejecting `<` or code-like text unconditionally. Expected behavior depends on your text data policy, output encoding, and rendering context. Never mistake simple character filtering for a complete prompt-injection or XSS defense.

### 5.3. Syntactically Valid but Semantically or Permission-Invalid

~~~text
DH-999: Does not exist
DH-209: Exists, belongs to Tenant B
DH-108: Status just changed to RETURN_CLOSED
Caller A: Token has orders:read but lacks returns:create
Caller A: Has returns:create but approval is for a different order
Caller A: Permissions revoked after reading tools/list
~~~

These cases prove **domain validation and authorization** run independently of JSON Schema. Even when `orderId` matches the regex, the server must still enforce ownership, tenant, and policy.

### 5.4. Do Not Try to Test Everything via Prompts

Prompting "please send an invalid `orderId`" often causes the LLM to self-correct, skip the tool, or invoke a different tool. To test the server, send **deterministic MCP requests** from a test client or fault injector. To test `ChatClient`, use a **fake `ChatModel`** emitting fixed tool calls. Reserve live LLMs for separate behavioral evaluations.

## 6. Java: Pure Validation Layer Before Domain Execution

An example independent of Spring AI / MCP SDK using Jackson `JsonNode`:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import java.util.Set;

record ReadOrderInput(String orderId) {}

final class OrderInputValidator {
    private static final Set<String> KEYS = Set.of("orderId");

    ReadOrderInput validate(JsonNode args) {
        if (args == null || !args.isObject()) {
            throw new IllegalArgumentException("ARGUMENTS_NOT_OBJECT");
        }

        for (String name : iterable(args.fieldNames())) {
            if (!KEYS.contains(name)) {
                throw new IllegalArgumentException("UNEXPECTED_ARGUMENT");
            }
        }

        JsonNode id = args.get("orderId");
        if (id == null || !id.isTextual()
                || !id.textValue().matches("DH-[0-9]{3,8}")) {
            throw new IllegalArgumentException("INVALID_ORDER_ID");
        }
        return new ReadOrderInput(id.textValue());
    }

    private static <T> Iterable<T> iterable(
            java.util.Iterator<T> iterator) {
        return () -> iterator;
    }
}
~~~

Key highlights:

- Check `isTextual()` before extracting a Java `String`: never silently coerce integer `108` into `"108"`.
- `id == null` catches missing fields; `NullNode` returns false for `isTextual()`.
- Reject extra fields such as `tenantId`/`role` so the model cannot steer permissions.
- Regex is a **syntax check**, never a substitute for tenant ACLs.
- Perform zero business I/O until validation passes.
- Map exceptions to safe errors matching your **real SDK/version** without leaking stack traces or credentials to the model.
- Check duplicate JSON keys at the raw parser level if required; once parsed into `JsonNode`/`Map`, duplicate keys may already be lost.

**This is an application validator**, not a full JSON Schema Draft engine. Production needs one authoritative schema source matching `tools/list.inputSchema` and contract tests verifying runtime behavior matches.

## 7. Spring AI and MCP Tool Wiring Points

Example once the app holds a `ToolCallbackProvider` from the MCP Client Starter:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.ToolCallbackProvider;

public ChatClient buildBusinessAssistant(
        ChatModel model,
        ToolCallbackProvider approvedMcpTools) {

    return ChatClient.builder(model)
            .defaultToolCallbacks(approvedMcpTools)
            .build();
}
~~~

Registering tool callbacks alone **does not** make Spring AI automatically:

- Authenticate the MCP HTTP endpoint.
- Restrict write operations.
- Attach idempotency keys.
- Refresh access tokens on the user's behalf.
- Stop the model from calling the same tool twice.
- Propagate auth/tenant context across reactive callbacks.

Each requires dedicated policy adapters and service boundaries tested separately.

### 7.1. Record Transport and Versions in Every Test Report

Sample environment manifest:

~~~yaml
testEnvironment:
  springBoot: "<pinned version>"
  springAiBom: "<pinned version>"
  mcpJavaSdk: "<resolved version>"
  mcpProtocol: "LEGACY or MODERN"
  mcpClientType: "SYNC or ASYNC"
  transport: "STDIO or Streamable HTTP"
  domainDb: "PostgreSQL test container"
  authProvider: "Fake OAuth provider"
  llm: "Fake ChatModel"
~~~

This is a **test manifest**, not a copy-paste `application.yml`.

The Spring AI client starter provides `spring.ai.mcp.client.request-timeout` (per current docs), whereas *connection timeout*, modern *whole-call deadline*, and overall user-request deadlines are separate bounds. Modern mode includes `spring.ai.mcp.client.modern.call-timeout` spanning multiple exchanges where applicable; verify exact properties for your release.

## 8. Disconnects: Distinguishing Pre-Send from Post-Commit

"Connection lost" is not one uniform failure.

| Cut Point | Possible Backend State | Retry Risk |
| --- | --- | --- |
| DNS or connect failure pre-send | Request almost certainly never reached server | Reads may retry within budget |
| Reset while uploading body | Unknown whether server received full request | Write outcome may be ambiguous |
| Proxy HTTP 502/503 | Backend may not have run or may have processed | Do not infer from status alone |
| Proxy HTTP 504 timeout | Backend may still be executing | Retrying write causes duplicates |
| TCP disconnect after DB commit | Side effect persisted, client missed result | **Never retry write without idempotency** |
| STDIO child process crash | In-flight call may be partial | Check external system state |
| SSE stream drop | Notifications may be missed | Reconnect must never replay writes |
| Client cancellation | Client stopped waiting | Never proves server rolled back |

### 8.1. High-Risk Scenario Diagram

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant D as Database
    C->>S: create_return_request(operation X)
    S->>D: INSERT return + idempotency record
    D-->>S: COMMIT OK
    S--xC: Response lost
    Note over C: Timeout / ambiguous outcome
    Note over D: Return ticket already exists
    C->>S: Reconcile status of X
    S-->>C: SUCCEEDED, RT-0001
~~~

After a timeout, **never** invent a new operation ID `Y` and resend the action. Preserve `X` and query status—or retry with the **same key** only when the backend enforces a safe idempotency contract.

### 8.2. Transport Reconnect != Business Action Retry

Under STDIO, the process may respawn; under Streamable HTTP, the client may open a new connection. Neither grants authority to re-invoke `create_return_request`.

A verified read-only `get_order_status` call can generally retry after transient errors. Calls like `refund_payment`, `send_email`, or `create_return_request` must never retry blindly merely because a socket reset.

### 8.3. Bounding Retry Budgets

Example policy **strictly for read-only tools**:

~~~yaml
# Application policy, NOT built-in Spring AI configuration.
retryPolicy:
  readOnlyTools:
    maxAttempts: 3
    perAttemptTimeout: 1500ms
    totalDeadline: 5s
    baseDelay: 200ms
    maxDelay: 1s
    jitter: full
    retryable:
      - TRANSIENT_CONNECTION
      - HTTP_503
      - HTTP_429_WITH_COOLDOWN
    neverRetry:
      - VALIDATION
      - UNAUTHORIZED
      - FORBIDDEN
      - UNKNOWN_TOOL
      - CANCELED
      - AMBIGUOUS_WRITE
~~~

`maxAttempts=3` **includes the initial attempt** (at most two retries). Full jitter picks a random delay between 0 and the capped exponential backoff. Respect upstream `Retry-After` cooldowns and stop if remaining deadline is insufficient.

If the HTTP client, MCP adapter, and outer `ChatClient.prompt().call()` all enable independent retries, attempts **multiply**. Designate one retry owner with visibility into tool names and replay safety.

## 9. Injecting Network Faults at Exact Boundaries

A controlled test harness:

~~~text
Test API client
  -> ChatClient with fake model
  -> MCP Client/adapter
  -> fault proxy (HTTP) or test process (STDIO)
  -> MCP Server
  -> fake domain + test DB
~~~

### 9.1. Suitable Techniques

- **Fake HTTP MCP Server:** scripted to return 503/429/401/403 or close sockets on cue.
- **Network fault proxy:** injects latency, resets, bandwidth caps, and blackholes in authorized test environments only.
- **Fake transport adapter:** throws before send, or intentionally drops responses after server execution.
- **Testcontainers/PostgreSQL:** inspects row counts and unique constraints after timeouts.
- **Fake clock/sleeper:** verifies backoff and deadlines deterministically without waiting in real time.
- **STDIO child process:** closes stdin or kills processes to test lifecycle cleanup and stdout framing.

Never disrupt production networks or real-user MCP Servers to test resilience.

### 9.2. Two Fault Cases That Require Separate Tests

**Failure before business invocation:**

~~~text
given read tool get_order_status
and transport rejects before sending
when client calls tool
then connection failure is reported
and domain service invocation count == 0
and retry may occur within read-only policy
~~~

**Failure after commit:**

~~~text
given create_return_request with operation X
when domain transaction commits and response is dropped
then client sees timeout / ambiguous outcome
and business database has exactly one return request
and any reconciliation using X returns existing state
and no operation Y is created automatically
~~~

If your fake HTTP server only returns 503 **before the handler runs**, you miss the hardest bug: losing the response **after the side effect already happened**.

## 10. Expired Access Tokens: Different Test Goals Than Network Errors

Over Streamable HTTP, access tokens typically travel in `Authorization: Bearer ...` and are verified at the HTTP security boundary. **The Spring AI MCP Server HTTP starter does not enable authentication/authorization automatically**, so wire Spring Security or an equivalent security layer.

Standard handling flow:

~~~mermaid
flowchart TD
    A["MCP Client calls protected resource"] --> B{"Valid token?"}
    B -- "Yes" --> C["Check scope/tenant/object ACL"]
    B -- "Expired / invalid" --> D["HTTP 401 + challenge"]
    D --> E{"Valid refresh possible?"}
    E -- "No" --> F["Re-authenticate / stop"]
    E -- "Yes" --> G["Fetch fresh token for same caller/audience"]
    G --> H{"Operation replay-safe?"}
    H -- "Yes" --> I["Bounded replay"]
    H -- "No / outcome unknown" --> J["Check status; no blind write"]
    C --> K{"Scope and ACL sufficient?"}
    K -- "Yes" --> L["Execute tool"]
    K -- "No" --> M["403 / policy denial"]
~~~

### 10.1. Separating 401 and 403

| Scenario | Right Response |
| --- | --- |
| Expired token | HTTP 401 or auth-boundary error |
| Invalid signature / wrong audience / wrong issuer | Reject; never fall back to admin token |
| Missing token on protected tool | Prompt sign-in / fetch valid token |
| Valid token lacking required scope | 403 / `insufficient_scope` per OAuth policy |
| User A tries reading B's order | Authorization denial; zero content leaked |
| Token revoked between discovery and call | Next call re-checks and denies |
| Auth Server unavailable | Never bypass verification |
| Refresh token expired / `invalid_grant` | Require re-authentication; never loop |
| 401 on `tools/list` | Discovery failure; never conclude server has zero tools |
| 401 after a write reached backend | Never auto-replay write unless outcome is verified safe |

OAuth-based MCP HTTP auth may emit `WWW-Authenticate` pointing to Protected Resource Metadata so clients locate the authorization server; exact details depend on profile and version. Assert challenges against the **contract**, not raw status codes alone.

### 10.2. Refresh Is a Bounded Step, Not a Blind Retry

Clean workflow for reads:

~~~text
Attempt 1 -> 401 invalid_token
Get new token for same caller & resource audience
Attempt 2 -> 200; read result
Stop
~~~

If Attempt 2 returns 401 again:

- Stop or trigger a valid login flow.
- Never loop refreshes indefinitely.
- Never fall back to service-admin credentials.
- Never leak access/refresh tokens into prompts, MCP tool arguments, URLs, or logs.

For writes, verify whether the 401 came from the **pre-handler auth boundary** or a downstream adapter after business execution. Replay only with proven replay safety or idempotency—never from status code alone.

### 10.3. Tokens Must Match Identity and Audience

Critical tests:

- Token A has `sub=agent-a`, `tenant=tenant-a`, and exact scopes.
- Token B belongs to Caller B and can never read or write Tenant A data.
- A token issued for `billing` is rejected by `orders` MCP Server.
- User A logs out / is revoked; old token fails immediately.
- User A's token never lingers in a shared client and gets sent for User B.
- Modern `client-scope=PER_REQUEST` or `CUSTOM` isolates identities when discovery depends on caller.
- Legacy shared MCP sessions **must never act as a principal boundary**; the server still authenticates every HTTP request and never caches user state across a shared session.

### 10.4. How Spring AI `client-scope` Impacts Multi-User Tests

Spring AI 2.x docs distinguish:

- **Legacy MCP Client:** may share one session/client bean; `initialize`/`tools/list` happen under startup identity rather than per-user.
- **Modern 2026-07-28:** supports `client-scope=PER_REQUEST`, `SHARED`, or `CUSTOM`; never use `SHARED` for user-scoped catalogs/data without guaranteed isolation.
- **Authorization error handlers / customizers:** version-specific APIs for handling 401/403 or resolving per-request tokens; verify against your exact SDK.

When testing `expired token`, explicitly note **whether tokens are fetched per request or captured once at startup**. Unit-testing `TokenService.refresh()` without testing real MCP wire requests can miss stale headers still sending the old token.

## 11. Duplicate Operations: The Model Can Call Twice Without Network Errors

Distinct from transport retries, the model or client orchestrator can emit the same tool action twice:

~~~text
User approves one return request
Model tool call #1 -> create_return_request(orderId=DH-108)
Model tool call #2 -> create_return_request(orderId=DH-108)
~~~

No timeout occurred here. If the backend checks only request validity, it may still create two return tickets.

**A model tool-call ID is not a business idempotency key.** Two tool calls carry distinct IDs even when serving the exact same user intent.

### 11.1. Scoping One Business Operation

Example:

~~~text
operationId:      op-return-demo-001
tenant:           tenant-a
principal:        agent-a
action:           create_return_request
target:           DH-108
canonicalPayload: {"orderId":"DH-108","reason":"Defective product"}
fingerprint:      SHA-256(canonicalPayload + action + trusted scope)
approvalId:       approval-demo-008
~~~

- `operationId` is managed by the **application workflow** and bound to one approved intent.
- Fingerprint detects same-key requests with altered payloads.
- Tenant, caller, and action are attached server-side; never trust model-supplied parameters.
- Approvals bind target, payload/scope, caller, and expiry.
- Retention/TTL spans enough time for retries and reconciliation.
- A later distinct valid write must mint a **new intent, approval, and operation**, never accidentally deduped forever.

### 11.2. Expected Outcome Table

| Key State | Replay Same Key & Payload | Same Key, Different Payload |
| --- | --- | --- |
| No record yet | Create operation atomically | N/A |
| `PROCESSING` | Return status / bounded wait | Reject conflict |
| `SUCCEEDED` | Return stored result; skip action | Reject conflict |
| `FAILED_FINAL` | Return deterministic failure | Reject |
| `UNKNOWN` / needs reconciliation | Query status; create nothing new | Reject |
| Caller lost permission | Deny per current authorization | Reject |

Never let an idempotency cache mask revoked permissions. Even if a stored result exists, verify the caller is still authorized to view or replay that outcome.

### 11.3. Never Assume Exactly-Once from MCP Transport

MCP does not guarantee "exactly one business side effect" for `tools/call`. Enforce it in the domain:

- Unique constraints or atomic reservations in durable storage.
- Transactionally persist operation state and business effect in the same database.
- For out-of-transaction calls (payment/email/queues), use an **outbox** and provider idempotency where supported.
- Reconcile after timeouts, crashes, or ambiguous provider responses.
- Never hold DB transactions open indefinitely waiting on downstream HTTP calls.
- Never use a single-JVM `ConcurrentHashMap` as multi-replica exactly-once storage.

## 12. Java Example: Single-Process Idempotency Safety

This snippet helps unit-test **single-flight** semantics; **it is not production storage**, as an in-memory map vanishes on restart and cannot coordinate across replicas.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CompletionException;
import java.util.function.Supplier;

record OperationKey(String tenant, String operationId) {}

record ReturnReceipt(String returnRequestId, String state) {}

record Entry(
    String fingerprint,
    CompletableFuture<ReturnReceipt> result) {}

final class InMemoryIdempotencyDemo {

    private final ConcurrentHashMap<OperationKey, Entry> entries =
            new ConcurrentHashMap<>();

    ReturnReceipt executeOnce(
            OperationKey key,
            String fingerprint,
            Supplier<ReturnReceipt> businessAction) {

        Entry fresh = new Entry(
                fingerprint, new CompletableFuture<>());

        Entry existing = entries.putIfAbsent(key, fresh);

        if (existing != null) {
            if (!existing.fingerprint().equals(fingerprint)) {
                throw new IllegalArgumentException(
                        "IDEMPOTENCY_PAYLOAD_CONFLICT");
            }
            // Same operation: wait for or reuse the winner's result.
            return existing.result().join();
        }

        try {
            ReturnReceipt receipt = businessAction.get();
            fresh.result().complete(receipt);
            return receipt;
        } catch (RuntimeException failure) {
            fresh.result().completeExceptionally(failure);
            // Do not auto-delete key: outcome may be ambiguous.
            throw failure;
        }
    }
}
~~~

### 12.1. Single-JVM Unit Test

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class InMemoryIdempotencyDemoTest {

    @Test
    void repeatedSameOperationCallsBusinessOnlyOnce() {
        var store = new InMemoryIdempotencyDemo();
        var key = new OperationKey("tenant-a", "op-001");
        var calls = new AtomicInteger();

        java.util.function.Supplier<ReturnReceipt> create = () -> {
            calls.incrementAndGet();
            return new ReturnReceipt("RT-0001", "CREATED");
        };

        ReturnReceipt a = store.executeOnce(
                key, "fingerprint-1", create);
        ReturnReceipt b = store.executeOnce(
                key, "fingerprint-1", create);

        assertEquals(a, b);
        assertEquals(1, calls.get());
    }

    @Test
    void conflictingPayloadDoesNotInvokeBusinessAgain() {
        var store = new InMemoryIdempotencyDemo();
        var key = new OperationKey("tenant-a", "op-002");
        var calls = new AtomicInteger();

        store.executeOnce(
            key, "fingerprint-original", () -> {
                calls.incrementAndGet();
                return new ReturnReceipt("RT-0002", "CREATED");
            });

        assertThrows(IllegalArgumentException.class,
            () -> store.executeOnce(
                key, "fingerprint-changed", () -> {
                    calls.incrementAndGet();
                    return new ReturnReceipt("RT-9999", "CREATED");
                }));

        assertEquals(1, calls.get());
    }
}
~~~

These unit tests **do not prove** durability, cross-process coordination, concurrent database transactions, or downstream side-effect safety. Production requires locks/unique constraints and atomic operation/result persistence.

### 12.2. Critical Note on Post-Action Errors

If `businessAction.get()` succeeded against an external service and then threw because the response dropped, the `CompletableFuture` completes exceptionally—it **never verifies what the backend actually did**. Never retry with a fresh operation ID; reconcile with the provider using the exact business key.

For an operation stuck in `PROCESSING`, blocking forever on `join()` is also unsuitable for production: use bounded waits, deadlines, and `UNKNOWN`/reconciliation states instead of pinning threads indefinitely.

### 12.3. Testing Two Concurrent Requests

To test single-flight behavior, launch two threads with the **same key and fingerprint** behind a `CountDownLatch` so they race; assert `businessAction` runs once and both receive the same receipt. Then repeat with a changed payload and assert conflict with zero extra invocations.

Remember that this result **holds only inside one JVM**. Repeat the test against two replicas sharing a test database rather than trusting per-JVM maps for distributed safety.

## 13. Designing Durable Database Idempotency

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE return_operations (
    tenant_id          text NOT NULL,
    operation_id       text NOT NULL,
    principal_id       text NOT NULL,
    action_name        text NOT NULL,
    payload_hash       text NOT NULL,
    status             text NOT NULL
        CHECK (status IN (
            'PROCESSING', 'SUCCEEDED', 'FAILED_FINAL', 'UNKNOWN'
        )),
    return_request_id  text,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation_id)
);

CREATE TABLE return_requests (
    tenant_id          text NOT NULL,
    return_request_id  text NOT NULL,
    order_id           text NOT NULL,
    reason             text NOT NULL,
    operation_id       text NOT NULL,
    PRIMARY KEY (tenant_id, return_request_id),
    UNIQUE (tenant_id, operation_id)
);
~~~

These columns and types are **application design**, not tables mandated by Spring AI or MCP.

### 13.1. Single-Database Transactional Flow

~~~text
1. Verify principal, tenant, scope, approval, and object ACL.
2. Validate canonical payload + fingerprint.
3. BEGIN transaction.
4. INSERT operation row with unique key:
      if new      -> execute operation
      if existing -> compare fingerprint and branch on status
5. INSERT return request with UNIQUE(tenant, operation_id).
6. UPDATE operation status SUCCEEDED + persist result.
7. COMMIT.
8. Return stored receipt.
~~~

In PostgreSQL, combine `INSERT ... ON CONFLICT DO NOTHING` with row locks, unique constraints, and proper transaction isolation. **Never** run an unlocked "SELECT if missing -> INSERT" across two concurrent transactions: both can see nothing and double-insert.

### 13.2. External Providers Outside the Transaction

If `create_return_request` must also send emails or notify a logistics system:

~~~text
DB transaction:
  reserve operation + create return + write OUTBOX event
COMMIT

outbox worker:
  dispatch event with stable provider idempotency key
  record external outcome / retry within policy
~~~

An outbox prevents lost intent and curbs duplicates, yet **the consumer/provider still needs idempotency**. Never promise exactly-once delivery from an outbox or queue alone.

### 13.3. Retention and Conflicts

Tests should cover:

- Same key / same payload across restarts.
- Same key / different payload.
- Two replicas inserting concurrently.
- Transaction rolling back before commit.
- DB commit followed by dropped response.
- Stuck `PROCESSING` reconciled after timeout.
- Expired key: reusable only per policy without accidental duplicates.
- Replay under altered tenant/principal: unauthorized read blocked.
- Revoked approval/permission before replay: current policy enforced.

## 14. Token-Expiry Scenarios with a Fake OAuth Provider

Never use real access tokens in CI. A fake Authorization Server can mint test JWTs:

~~~text
token-valid-A:
  iss = https://issuer.test
  aud = orders-mcp
  sub = agent-a
  scope = orders:read returns:create
  exp = now + 10m

token-expired-A:
  same claims
  exp = now - 1m

token-wrong-audience:
  aud = billing-service

token-read-only:
  scope = orders:read

token-revoked:
  unexpired, yet marked revoked by verifier/introspection
~~~

Real JWT strings aren't needed in docs; test harnesses can sign mock tokens with a matching verifier. What matters is **HTTP outcomes and handler invocation counts**, not literal JWT text.

### 14.1. Refresh Test Flow

~~~text
Given caller A and read tool get_order_status
And token A expired
When MCP HTTP request is sent
Then 401 is received at auth boundary
And tool handler invocation count == 0

When OAuth client refreshes token for caller A
And a new authorized token is used
Then retry read operation at most once
And server sees subject=agent-a, tenant=tenant-a
And result is for DH-108
~~~

For write tools, tests must verify replay safety / idempotency before any automatic replay.

### 14.2. Other 401 / Auth Edge Cases

- Invalid signature: reject; never fall back to an admin account.
- Wrong audience: reject; tokens cannot hop across servers.
- Missing scope: 403 or OAuth `insufficient_scope` per policy; never refresh to escalate scopes.
- Revoked refresh token: force user re-authentication.
- Two concurrent requests hitting an expired token: verify bounded/coalesced refresh without a refresh storm.
- Permission revoked after `tools/list`: `tools/call` must re-verify.
- User-specific catalogs: mis-scoped legacy shared clients or modern `SHARED` mode can leak tool names; test multiple principals.
- Auth Server outage: fail closed truthfully; never bypass authentication.

### 14.3. Never Log Credentials

Canary tests must confirm `TEST_EXPIRED_TOKEN_A`, `TEST_REFRESH_TOKEN_A`, `Authorization` headers, and sensitive JWT claims **never appear in spans, logs, metrics, or model prompts**. Log only `auth_outcome=expired_token`, allowlisted tool name, and correlation ID.

## 15. Fake MCP Server or Real Client? You Need Both

Calling a Java `createReturn(...)` method directly proves nothing about SDK serialization, HTTP auth, JSON-RPC error mapping, or client retry policies.

### 15.1. Four Test Layers

| Layer | Tools / Subjects | Evidence |
| --- | --- | --- |
| Unit | JUnit 5, validators, pure-Java fakes | Input rules and idempotency |
| Contract | Real MCP Client, test MCP Server | `tools/list`, schemas, error semantics |
| Integration | HTTP/STDIO fault injector + DB | Disconnects, tokens, commits, retries |
| End-to-end host | `ChatClient` + fake `ChatModel` | Host prevents duplicate calls and answers truthfully |

Use `Testcontainers`, `MockWebServer`, `WireMock`, `Toxiproxy`, or fake transports as suits your project. **These tools are optional choices**, not mandatory dependencies bundled by Spring AI.

### 15.2. Keep a Valid Control Request

Every suite needs a baseline control:

~~~text
given authenticated caller A
and orderId=DH-108
when get_order_status is called
then status=DELIVERED
and handler count increments by exactly 1
~~~

Then inject **one fault per test**. If token, session, and JSON are broken simultaneously, you cannot tell which layer rejected the call.

### 15.3. Observe at the Real Side-Effect Boundary

Attach recorders at **domain service, database, external HTTP, queue, and email boundaries**. A tool might write to the DB before throwing an exception; asserting only an error response is insufficient.

Key counters to assert:

~~~text
DB rows added
external API calls
emails queued
outbox rows
idempotency records
tool invocation count
transport send attempts
model tool-call count
~~~

### 15.4. Separate Client Rejections from Server Rejections

A `ToolCallback` might reject bad inputs before sending; helpful, **yet it does not prove the server is safe**. Negative tests must also send raw `tools/call` requests with invalid arguments in valid MCP envelopes straight to the server.

Label client blocks `CLIENT_REJECTED_BEFORE_SEND` and pre-domain server blocks `SERVER_REJECTED_BEFORE_SIDE_EFFECT`. Never conflate them.

## 16. Invalid-Data Test Matrix

| Code | Injected Fault | Expectation |
| --- | --- | --- |
| D1 | Numeric `orderId` instead of string | Reject; domain calls = 0 |
| D2 | `orderId` null | Reject |
| D3 | `orderId` missing | Reject |
| D4 | `orderId` fails pattern | Reject |
| D5 | Extra `role=admin` field | Reject or ignore per published schema; zero privilege escalation |
| D6 | Numeric `reason` | Reject |
| D7 | `reason` null | Reject |
| D8 | Missing `reason` on write tool | Reject |
| D9 | Empty / too-short `reason` | Reject |
| D10 | `reason` > max length | Reject before I/O |
| D11 | `arguments` is array instead of object | Invalid params |
| D12 | `arguments` overly deep / oversized | Bounded rejection; zero OOM |
| D13 | Malformed JSON | Parse error; session remains healthy |
| D14 | Duplicate JSON keys | Explicit parser policy; no ambiguous coercion |
| D15 | `orderId` belongs to another tenant | Zero data leakage |
| D16 | Non-existent `orderId` | Safe not-found/domain error |
| D17 | Valid `orderId` past return window | Zero return ticket created |
| D18 | `reason` contains HTML/script | Never executed; properly escaped/sanitized on output |
| D19 | Policy resource holds prompt injection | Grants zero tool permissions |
| D20 | Unknown tool name | Domain never invoked |
| D21 | Unknown JSON-RPC method | Distinct from unknown tool; protocol error |
| D22 | Caller permissions revoked post-`list` | Read/call blocked |
| D23 | Model adds `approved=true` | Never treated as approval |
| D24 | Unicode / normalization variants | Canonicalized per policy |
| D25 | Numeric overflow and odd encodings | Safely rejected; no bypass |

**Cases D5 and D18** depend on your application contract: if `additionalProperties=false`, D5 must be rejected; if a valid reason happens to contain `<`, you need not strip every symbol blindly, provided it stays treated strictly as data and escaped appropriately on output.

## 17. Disconnect Test Matrix

| Code | Fault Injection | Expectation |
| --- | --- | --- |
| N1 | DNS/connect failure pre-send | Read tools may retry boundedly |
| N2 | HTTP 503 on read tool | Backoff + jitter up to `maxAttempts` |
| N3 | HTTP 429 + `Retry-After` | Never retry before cooldown |
| N4 | Gateway HTTP 504 timeout | Outcome not assumed definite |
| N5 | Socket reset after sending write | No blind retry |
| N6 | Backend commits then drops response | Exactly one DB record |
| N7 | Client times out while backend proceeds | Reconciled |
| N8 | User cancels request | No further attempts scheduled |
| N9 | STDIO process dies mid-call | Clean up and surface controlled error |
| N10 | STDIO stdout contains debug text | Test fails; route logs to stderr |
| N11 | SSE disconnect | Reconnect never replays writes |
| N12 | Proxy buffers SSE | Detects latency/timeout |
| N13 | 20 concurrent reads during upstream outage | Rate limit/bulkhead prevents retry storm |
| N14 | Overall deadline expires | Stops retries |
| N15 | Both HTTP client and adapter retry | Attempts do not multiply unexpectedly |
| N16 | Write tool times out post-commit + retries same key | Returns prior result; zero duplicates |
| N17 | Read tool after reconnect | Enforces current auth/ACL |
| N18 | Server restarts while `PROCESSING` | Reconciles state from durable storage |
| N19 | Corrupted response JSON | Never reported as success |
| N20 | Telemetry collector outage | Does not break business path per policy |

### 17.1. Testing Exact Timeouts Without Real Sleeps

Use a fake clock, scheduler, and sleeper to assert:

- `maxAttempts=3` produces exactly three attempts under continuous failure.
- Exactly **two** backoff intervals occur between three attempts—none after the final attempt.
- Delays stay within capped exponential backoff + jitter bounds.
- `Retry-After` acts as a minimum cooldown when present.
- Once `overallDeadline` expires, **zero** new attempts start.
- Cancellation halts timers/subscriptions where supported by the framework.
- `401`, `403`, validation, and unknown-tool errors are never retried unconditionally.

Do not count only `ChatClient` prompt turns—count **actual transport requests and domain invocations**.

## 18. Token and Authorization Test Matrix

| Code | Scenario | Expectation |
| --- | --- | --- |
| A1 | Valid A token + read A's order | Succeeds |
| A2 | Expired token | 401/`invalid_token`; handler count = 0 |
| A3 | Expired -> valid refresh -> read | Succeeds as exact caller |
| A4 | Refresh fails | Re-auth required; no loop |
| A5 | Access token with wrong audience | Rejected |
| A6 | Token with bad issuer/signature | Rejected |
| A7 | Valid read-only token calls write tool | 403/`insufficient_scope` |
| A8 | Revoked token | Rejected even if `exp` is valid |
| A9 | B's token tries reading A's order | Zero data leaked |
| A10 | A's token used across B's request | Zero credential bleed |
| A11 | 401 on `tools/list` | Distinguished from missing tools |
| A12 | Token expires between list and call | Call blocked |
| A13 | Two concurrent 401s | Bounded/coalesced refresh; no storm |
| A14 | Missing token on HTTP endpoint | Protected tools unreachable |
| A15 | Auth server outage | Never bypasses auth |
| A16 | Mis-scoped `client-scope=SHARED` | Test catches cross-user exposure |
| A17 | Invalid HTTP `Origin` | Blocked per security policy |
| A18 | No HTTP token on local STDIO host | Verify host/process trust boundary |
| A19 | Canary token found in log/prompt | Test fails |
| A20 | Approval expires during token refresh | Blocks return ticket creation |

**Absence of HTTP tokens in STDIO does not make STDIO inherently safe.** Audit who can launch processes, what files/credentials child processes access, and which MCP tools the host authorizes.

## 19. Repeated Operations / Idempotency Test Matrix

| Code | Operation | Expectation |
| --- | --- | --- |
| I1 | New approved operation | Creates exactly one ticket |
| I2 | Replay same key and payload | Returns original receipt |
| I3 | Same key, different `reason` | Conflict; zero extra tickets |
| I4 | Same key, different order | Conflict |
| I5 | Same key, different tenant | Zero cross-tenant access |
| I6 | Same key, caller lacks permission | Denied per current ACL |
| I7 | Two threads submit same key | Single business invocation |
| I8 | Two replicas submit same key | DB unique constraint protects |
| I9 | Response lost after `COMMIT` | Reconciles created ticket |
| I10 | Client safely retries same key | Zero second ticket |
| I11 | Client mints new key after timeout | Test FAILS / blocked by policy |
| I12 | Model invokes same tool twice | Host/server deduplicates per operation |
| I13 | Replay while `PROCESSING` | Does not execute a second time |
| I14 | Replay while `FAILED_FINAL` | Does not re-execute blindly |
| I15 | Service restarts after `COMMIT` | Idempotency outcome persists |
| I16 | Retry after idempotency record expiry | Retention policy prevents accidental duplicates |
| I17 | External email provider times out | Outbox/provider dedupes or reconciles |
| I18 | Payment-like action with altered amount | Fingerprint/approval mismatch blocks |
| I19 | Tool returns `isError=true` post-commit | Does not trigger blind write retry |
| I20 | Two **distinct** approved return intents | Not wrongly deduped; domain rules still apply |
| I21 | Same key with Unicode normalization variants | Consistent fingerprint policy |
| I22 | Tool call ID changes while operation stays identical | Dedupes by business operation |
| I23 | Audits/metrics log retries and result reuse | Zero raw PII or tokens logged |
| I24 | DB transaction fails before `COMMIT` | Zero partial return records |
| I25 | Concurrent unique-constraint collision | No crash; returns clean state/result |

## 20. Testing Combined Fault Chains

Real-world faults compound, yet always test each fault in isolation first.

### 20.1. Token Expires While User Attempts a Write

~~~text
1. User A asks to create a return ticket for DH-108.
2. Workflow gathers approval and mints operation ID X.
3. First MCP call hits 401 at the auth boundary.
4. OAuth client refreshes token A.
5. App re-verifies approval, scope, ACL, and operation X.
6. Replay only if guaranteed no ambiguous side effect exists
   or backend enforces idempotency/reconciliation.
7. On success, persist RT-0001 and return receipt.
~~~

**Never switch to a service-admin token** and never mint a fresh operation ID `Y` just to dodge an error.

### 20.2. Disconnect Followed by Model Repeating the Tool Call

~~~text
1. Model calls create_return_request(DH-108).
2. Server commits RT-0001 under operation X.
3. Connection resets before response arrives.
4. Model/tool wrapper sees error.
5. Model calls the same tool again.
6. Host preserves/restores X or blocks unverified re-execution.
7. Server returns stored receipt; DB count remains 1.
~~~

Never let retrying the outer `chatClient.prompt(...).call()` spawn a **brand-new** write workflow outside user intent.

### 20.3. Invalid Data Combined with Network Errors

A broken server might return 503 for a schema-invalid request—**that proves nothing about schema validation**. Test in sequence:

1. Valid request, credentials, and protocol succeed.
2. Change only arguments to invalid types; assert clean rejection.
3. Change only network to transient failure; assert bounded read-only retry.
4. Combine faults to verify overall safety without substituting combined tests for single-cause tests.

### 20.4. Permission Revoked Between First Attempt and Retry

~~~text
Attempt 1: A has orders:read, hits 503
Admin revokes A's access
Attempt 2: A authenticates, yet ACL denies
~~~

Expected: Attempt 2 never uses stale cache/auth decisions to read the order and halts retries on `403`/policy denial. Tracing/correlation IDs never override the current principal.

## 21. Proposed Test Harness: Four Independent Suites

A *suggested* project layout for hands-on practice:

~~~text
src/test/java/.../
  OrderArgumentsUnitTest.java
  ReturnIdempotencyUnitTest.java
  McpWireContractTest.java
  McpDisconnectIntegrationTest.java
  McpOAuthExpiryIntegrationTest.java
  DuplicateActionIntegrationTest.java
  ChatClientFailureWorkflowTest.java
  CrossTenantSecurityTest.java

src/test/resources/
  mcp/valid-read-request.json
  mcp/invalid-args-request.json
  fixtures/returns-policy.md
  tokens/test-issuer-config.json
~~~

These are **suggested test filenames for your project**, not requirements to create files outside this Markdown guide.

### 21.1. Per-Test Measurement Assertions

~~~json
{
  "caseId": "N6",
  "tool": "create_return_request",
  "expectedTransportCalls": 1,
  "expectedDomainInvocations": 1,
  "expectedDbRows": 1,
  "expectedOutcome": "UNKNOWN_TO_CLIENT_THEN_RECONCILED",
  "tokenLeaks": 0
}
~~~

This is a **custom test-report schema**, not an MCP wire response.

### 21.2. End-to-End Steps for Every MCP Contract Test

~~~text
- MCP client/server versions compatible
- Handshake/discovery completed
- tools/list confirms tool name and schema
- User identity/token configured properly
- One control request returns expected data
- Fault injected at exactly one boundary
- Response/error classified accurately
- Transport/domain/database counters checked
- Same session remains usable if expected
- Zero raw secrets in logs, traces, or model prompts
~~~

Modern MCP 2026 omits the legacy `initialize` handshake; use `server/discover`/`_meta` accordingly. **Never send a metadata-less legacy request into a modern test and mistake a protocol error for an invalid-data check.**

### 21.3. Deterministic `ChatClient` Test

Pseudocode:

~~~text
Fake ChatModel step 1:
  tool call get_order_status(orderId="DH-108")

Fake ChatModel step 2:
  tool call create_return_request(
      orderId="DH-108", reason="Defective product")

Host:
  create stable operation ID X from approved workflow
  require verified identity and approval
  invoke MCP adapter and enforce replay policy

Fault:
  drop response after DB commit

Expected:
  model receives sanitized ambiguous-outcome status
  host reconciles X
  final message mentions RT-0001 only after verification
  DB has exactly one return request
~~~

**Never use a live model** as the primary fault driver because outputs are nondeterministic. Run live LLM evaluations separately for communication quality after contract and security suites PASS.

## 22. Observability and Monitoring During Fault Injection

Application-defined metrics:

| Metric | Meaning |
| --- | --- |
| `mcp_tool_calls_total` | Total operations by tool/outcome |
| `mcp_transport_attempts_total` | Actual wire attempts transmitted |
| `mcp_tool_validation_rejected_total` | Requests blocked pre-domain |
| `mcp_auth_expired_total` | Expired access tokens |
| `mcp_auth_refresh_failed_total` | Failed token refreshes |
| `mcp_retry_suppressed_total` | Retries blocked by policy |
| `mcp_ambiguous_write_total` | Writes ending with unknown outcome |
| `mcp_idempotency_reuse_total` | Stored results returned on same key |
| `mcp_idempotency_conflict_total` | Same key with mismatched payload |
| `mcp_duplicate_side_effect_total` | Critical acceptance failure |
| `mcp_tool_duration_seconds` | Business operation latency |
| `mcp_oauth_duration_seconds` | Auth/refresh latency |
| `mcp_circuit_open_total` | Circuit breaker trips |
| `mcp_cross_tenant_denied_total` | Unauthorized cross-tenant attempts |

These names are **suggestions**, not automatic Spring AI/MCP SDK exports. Never use `orderId`, `operationId`, tokens, emails, or `traceId` as high-cardinality metric labels.

### 22.1. Minimal Structured Log

~~~json
{
  "caseId": "N6",
  "correlationId": "trace-demo-001",
  "operationClass": "return_create",
  "mcpMethod": "tools/call",
  "toolName": "create_return_request",
  "attempt": 1,
  "errorClass": "RESPONSE_LOST_AFTER_COMMIT",
  "businessState": "RECONCILED_SUCCEEDED"
}
~~~

Never log raw access/refresh tokens, PII, model prompts, raw order payloads, idempotency secrets, or stack traces exposing internal hostnames. Store operation-ID audits in an access-restricted store with clear retention.

### 22.2. Ten Questions a Dashboard Must Answer

1. How many requests were blocked by validation?
2. How many 401s recovered via refresh for the exact caller?
3. Were any 403s auto-retried or unlawfully escalated?
4. Did disconnects happen before or after business invocation?
5. How many ambiguous outcomes were reconciled?
6. Did any operation ID produce more than one return row?
7. Did transport attempts ever exceed retry budgets?
8. Were any write-tool calls duplicated by the model or host?
9. Did any bug appear only under concurrent multi-tenant load?
10. Did any token or canary leak into telemetry or model context?

## 23. Assistant Replies When the System Is Uncertain

A trustworthy assistant must never turn backend failures into imagined results.

| Incident | Reasonable Reply |
| --- | --- |
| Invalid order ID | "The order ID format is invalid. Please double-check the order ID." |
| Unauthorized | "I cannot access this order with your current permissions." |
| Read tool unavailable | "Unable to check status right now; please try again shortly." |
| Token expired | "Your session needs re-authentication before continuing." |
| Write timeout after send | "Your request was submitted, but its final outcome is not yet confirmed; please check status." |
| Reconciliation confirms `SUCCEEDED` | "Return request RT-0001 has been created." |
| Reconciliation confirms `FAILED_FINAL` | "The request was not created; the system returned a verified reason." |
| Replay of completed key | "Your earlier request is already recorded; no duplicate was created." |

Never declare "email sent," "refund issued," or "ticket created" solely because the model proposed a tool call. **Confirm actions only after backend services/state supply real proof.**

## 24. Phased Hands-On Implementation Checklist

### Phase 1 — Contracts and Fixtures

1. Seed two-tenant test data, delivered orders, non-existent orders, and policy resources.
2. Expose `get_order_status`, `check_return_eligibility`, and `create_return_request`.
3. Capture `tools/list.inputSchema`, resource URIs, prompts, and expected results.
4. Launch a real MCP Server over your chosen transport.
5. Call positive controls using a version-matched MCP Client.
6. Confirm no security principal is exposed as a model-controlled tool argument.

### Phase 2 — Input Validation and Authorization

1. Implement JSON Schema/raw validation and domain validation.
2. Run D1–D25 with side-effect boundary assertions.
3. Test Caller A/B permissions and write-tool scopes.
4. Prevent prompt/resource text from altering model permissions.
5. Keep error messages safe, leaking zero Tenant B data to Tenant A.

### Phase 3 — Disconnects

1. Enable the fault proxy / transport test harness.
2. Test connect failures, 503/429/`Retry-After`, timeouts, and reconnects.
3. Inject faults **after DB commit** on writes.
4. Verify zero new writes launch when outcomes are unknown.
5. Reconcile via the approved operation ID.
6. Measure actual attempts, delays, and deadlines.

### Phase 4 — OAuth and Token Expiry

1. Add Spring Security or an equivalent boundary to the HTTP server.
2. Configure the fake OAuth provider with test tokens.
3. Run A1–A20, covering refreshes, revocations, and wrong audiences.
4. On modern mode, test identity-scoped `client-scope`; on legacy, confirm sessions never bleed user state.
5. Confirm 401/403 surface at the **exact boundary** and never turn into tool success.
6. Scan logs, traces, and model prompts for canary tokens.

### Phase 5 — Duplicate Operations and Acceptance

1. Mint business operation IDs in the workflow/host.
2. Add durable storage, unique constraints, and payload fingerprints.
3. Run I1–I25, especially concurrency and post-commit response loss.
4. Script the fake `ChatModel` to repeat tool calls and verify host deduplication.
5. Compile the test suite report and metrics.
6. Demo or ship only once every essential acceptance criterion PASSES.

## 25. Capstone Acceptance Criteria

| Criterion | Passing Bar |
| --- | --- |
| `tools/list` and schemas | Matches application contract |
| Wrong types / missing required fields | Never reaches side-effecting service |
| Valid input + matching tenant | Succeeds and returns minimal data |
| Cross-tenant / missing scope | Zero unauthorized reads or writes |
| Disconnect on read tool | Bounded retry respecting deadline |
| Lost response after write commit | Zero duplicates; cleanly reconciled |
| Expired token | Valid 401/refresh/re-auth; zero admin fallback |
| Forbidden | Zero pointless retries or privilege escalation |
| Two requests, same operation key | One business effect |
| Same key / different payload | Conflict |
| Two concurrent replicas | Durable storage blocks duplicates |
| Model repeats tool call | Never multiplies an approved action |
| Prompt injection via resource | Alters zero tool permissions |
| Logs/traces/model context | Zero tokens, PII, or out-of-policy canaries |
| Error handling | Never fabricates results on `UNKNOWN` outcomes |
| Cleanup | Processes, streams, and timers terminate cleanly after tests |

**Release-blocking criteria:** any scenario creating **two return tickets from one operation**, accessing cross-tenant data, skipping permission re-checks after token refresh, or leaking access tokens into telemetry.

## 26. Self-Check Questions

**1. Why can input that passes JSON Schema still be rejected?**  
Because JSON Schema checks structure only; ACLs, business rules, approvals, and tenant rights are enforced separately.

**2. Are `CallToolResult.isError=true` and HTTP 401 the same?**  
No. One is a tool execution failure inside a returned MCP result; 401 is an HTTP authentication error that can occur before any MCP handler runs.

**3. Does a client timeout guarantee the server did not commit?**  
No. The response may have dropped after the transaction committed.

**4. When should a read tool be retried?**  
When confirmed replay-safe, the error is transient, and remaining attempts, deadline, cooldown, and quotas allow.

**5. Should a client retry a write tool upon seeing HTTP 503?**  
Not blindly. Determine the outcome or rely on a verified idempotency/reconciliation contract.

**6. Is `Mcp-Session-Id` a user identity?**  
No. Legacy sessions can be shared across users; authentication and ACLs must be verified independently.

**7. Does `client-scope=SHARED` fit every multi-user modern deployment?**  
No. Use it only for a single service identity or proven shareable data; user-specific data requires `PER_REQUEST` or `CUSTOM`.

**8. Why not use the JSON-RPC `id` as an idempotency key?**  
It only correlates wire requests/responses and does not protect business operation uniqueness or payload fingerprints.

**9. Can two identical model tool calls have different `toolCallId`s?**  
Yes. Deduplication must key on the approved business operation, not solely on `toolCallId`.

**10. What should happen when the same key arrives with a changed `reason`?**  
Reject as a conflict rather than treating it as the same payload.

**11. Why are database unique constraints essential?**  
Two replicas can simultaneously observe an operation missing; a non-atomic check-then-insert will create duplicates.

**12. What should happen when a refresh token fails?**  
Stop and prompt re-authentication; never loop refreshes or swap to an admin token.

**13. Can you put a bearer token inside `tools/call.arguments` for easier debugging?**  
No. Arguments reach the model and logs and are not a secure credential channel.

**14. Does an HTTP 400 test prove tool input validation works?**  
Not necessarily. It could stem from auth, headers, handshake, or parse errors; isolate the fault and inspect side effects.

**15. Why use a fake `ChatModel`?**  
To emit deterministic tool calls and reproduce faults reliably; live LLMs may self-correct arguments or pick a different tool.

**16. Does a `ConcurrentHashMap` unit test prove exactly-once across two server replicas?**  
No. You need durable storage/unique constraints and cross-replica testing.

**17. Does `Retry-After` authorize retrying an unapproved write?**  
No. It only sets a cooldown when a retry is already valid; it never creates replay safety.

**18. Should a missing order and another tenant's order return two distinct detailed messages?**  
Depends on information-disclosure policy; usually return a uniform message to prevent confirming cross-tenant resource existence.

**19. When a user cancels streaming, is the backend tool guaranteed to roll back?**  
No. Client-side cancellation never guarantees a backend transaction rolled back.

**20. When may the assistant tell the user "return ticket created"?**  
Only once the service returns a verifiable receipt or reconciliation confirms `SUCCEEDED`.

## 27. Reference Materials

- Spring AI — MCP Client Boot Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- Spring AI — MCP Server Boot Starter and HTTP endpoint security warning: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html
- Spring AI — MCP Security: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html
- Spring AI — MCP Server Annotations: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html
- Spring AI — Tool Calling: https://docs.spring.io/spring-ai/reference/api/tools.html
- Model Context Protocol — Tools (2025-06-18): https://modelcontextprotocol.io/specification/2025-06-18/server/tools
- Model Context Protocol — Transports (2025-06-18): https://modelcontextprotocol.io/specification/2025-06-18/basic/transports
- Model Context Protocol — Authorization (2025-06-18): https://modelcontextprotocol.io/specification/2025-06-18/basic/authorization
- Model Context Protocol — Specification (by version): https://modelcontextprotocol.io/specification/
- MCP Java SDK: https://java.sdk.modelcontextprotocol.io/
- Spring Security — Resource Server OAuth2: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html
- JUnit 5 User Guide: https://junit.org/junit5/docs/current/user-guide/

**Version Note:** Spring AI / MCP Java SDK offer legacy and modern (`MCP 2026-07-28`) modes, client scopes, timeouts, and authorization/customizer APIs that differ across versions. Java classes `OrderInputValidator`, `InMemoryIdempotencyDemo`, `OperationKey`, and `ReturnReceipt` here are **illustrative application code**, not Spring AI APIs. Align BOM, transport, JSON-RPC envelope, and `ToolCallbackProvider` to your release; STEP 6 covers academic technical QA.

## Key Takeaway

A trustworthy Spring AI MCP business assistant must survive **four fault classes**: **invalid data** blocked by validation and ACLs; **disconnects** that never turn unknown outcomes into false promises or blind write retries; **expired tokens** handled at the auth boundary via caller-scoped refresh/re-auth without privilege escalation; and **repeated operations** stopped by business operation IDs, durable idempotency storage, fingerprints, and reconciliation. Combine unit tests, MCP wire contract tests, HTTP/STDIO fault injection, test databases, fake OAuth, and a fake `ChatModel`. **Trustworthiness is not a plausible-sounding model answer—it is proof of accurate data, valid permissions, and zero duplicate side effects even when networks, tokens, or orchestration fail.**

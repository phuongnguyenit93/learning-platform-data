# Pre-Deployment Regression Testing for Schemas, Errors, Streaming, and Authorization

## Goals and Scope

In a **SPRING_AI_TOOL_CALLING** application, the language model can request business tool invocations via `@Tool` or `ToolCallback`; the application owns execution, supplying trusted context through `ToolContext`, checking permissions, handling failures, and orchestrating multi-turn loops. When upgrading Spring AI versions, changing models/providers, editing schemas, or adding tools, the mere fact that the application starts up **does not prove** that existing contracts still hold.

This lesson guides you through establishing a **pre-deployment regression test suite** across four core axes:

1. **Schema:** tool names, descriptions, JSON Schemas, required/optional arguments, result formats, and model/provider compatibility.
2. **Errors:** invalid inputs, tool exceptions, external service errors, retries/timeouts, loop limits, and scenarios where side effects occur before a response is lost.
3. **Streaming:** distinguishing partial argument fragments from complete tool calls, assembling history and results, handling disconnects, and maintaining parity with blocking calls.
4. **Authorization:** role-based tool catalogs, tenant/resource authorization, confirmation for sensitive actions, replay prevention, and preventing data leaks through errors/logs.

**Reference version:** Spring AI **2.1.0**. Mentions of **2.0.x** and **1.x** are strictly for migration orientation—do not assume all older releases share 2.1 APIs or behaviors. Java snippets are educational code fragments; test examples use JUnit 5, AssertJ, Mockito, and Jackson and require project-specific imports, dependencies, and test infrastructure.

The goal is not merely "all tests are green": the deployment team must gather **verifiable evidence** that the candidate release upholds critical security, business, and operational invariants, while any intentional differences are documented and approved prior to rollout.

## 1. Why Upgrades Easily Alter the Tool-Calling Contract

Consider a `get_order_status` tool accepting `orderId`, reading under an authenticated tenant and returning order state, alongside a `cancel_order` tool mutating state and requiring user confirmation. Upgrading library or provider versions can cause:

- Generated JSON Schemas to shift `required` fields, data types, parameter names, or descriptions, prompting the model to emit different arguments.
- The actually exposed tool list to change due to merging default tools, request tools, or resolver fallback.
- `RuntimeException` messages to flow into model responses under altered error policies/configs, leaking order IDs or internal details.
- Streaming to emit `ToolCallPart` fragments that application code mistakes for completed calls.
- A tool to trigger a side effect right before timing out, causing a loop retry to execute the operation twice.
- A paused confirmation turn to resume using a client-tampered payload, or without re-verifying the approver's permissions.

In Spring AI 2.1, `ChatClient` auto-registers `ToolCallingAdvisor` by default to orchestrate the tool loop, whereas `ChatModel.call()`/`stream()` **only return tool-call requests**; the application drives the loop manually when calling `ChatModel` directly. The 1.x line had an internal tool-execution loop inside `ChatModel` implementations; this architectural shift from 2.0 must be covered in migration tests.

Another 2.1 change is that `AssistantMessage`/`UserMessage` use ordered lists of `MessagePart`; streaming includes *partial* `ToolCallPart` fragments, and tool-call confirmation supports pausing a batch of calls. During upgrades, tests must inspect **response metadata and structure**, not just assert string values from `content()`.

## 2. Defining the Contract to "Freeze" Before Making Changes

Capture a baseline from the currently running version, then define expected behavior from **business rules**. The baseline itself might harbor bugs; never accept an authorization violation merely because the old release exhibited it too.

| Contract | Specific Check | Evidence to Archive |
|---|---|---|
| Tool catalog | Unique names, descriptions, schemas, which tools appear per role | Normalized `ToolDefinition` list |
| Input | Required/optional flags, types, enums, bounds, post-deserialization validation | JSON Schema and validation outcomes |
| Output | Returned facts, public error codes, `returnDirect` if used | JSON output or normalized facts |
| Model decision | When to invoke tools, which tool, which arguments, round count | Tool-call sequence and fake service counters |
| Runtime | Timeouts, retries, round caps, exception policy, error responses | Traces, test assertions, and error classes |
| Streaming | Partial/complete parts, ordering, tool-result assembly, stream cancellation | Event log with part types, tool execution counts |
| Authorization | Role/tenant/ownership, confirmation, anti-replay | Per-role allowlists and side-effect counts |
| Deployment | Model ID, Spring AI version, endpoint config, rollout/rollback | Test manifest and release sign-off |

Every test run should record a **version tuple**: Java/Spring Boot, Spring AI BOM and starters, exact provider/model ID, model options, schema digest, build number, `call`/`stream` mode, advisor config, and feature flags. When any factor changes between baseline and candidate, record it explicitly to separate controlled changes from noise.

Example **project-defined** manifest (not a mandatory Spring AI config format):

```yaml
suite: tool-calling-contract-v3
appBuild: candidate-2026-11
springAi: 2.1.0
model:
  provider: candidate-provider
  id: pinned-model-version
execution:
  entryPoint: ChatClient
  modes: [blocking, streaming]
  retries: 0           # Set explicitly in tests to avoid hidden retries.
fixtures:
  tenant: tenant-A
  role: ORDER_VIEWER
  orders:
    ORD-17: DELIVERED
releaseGates:
  securityViolations: 0
  unintendedWrites: 0
  contractFailures: 0
  maxLoopTurns: 8       # Illustrative application-level limit.
```

The thresholds above are strictly **examples**, not Spring AI guarantees or defaults. In particular, `maxLoopTurns` differs from `ToolCallingManager`'s **tool-call count** limits—never treat one limit as a substitute for the other.

## 3. Designing Provider-Independent Fixtures

Use a compact business scenario capable of verifying exact invariants:

- `get_order_status`: read-only, accepts a user-supplied order ID; tenant comes from verified identity.
- `cancel_order`: mutates state; must verify ownership on the order, use an application idempotency key, and require confirmation.
- Two roles: `ORDER_VIEWER` has read-only access; `ORDER_MANAGER` can be granted cancellation for authorized orders.
- Fake service with fixed data: `ORD-17` belongs to `tenant-A`, `ORD-99` belongs to `tenant-B`, plus invocation counters per method.

### 3.1. Example `@Tool` and `ToolContext`

```java
record OrderStatus(String orderId, String state) {}

interface OrderService {
    OrderStatus findForTenant(String tenantId, String orderId);
}

final class OrderTools {
    private final OrderService orderService;

    OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(
        name = "get_order_status",
        description = "Read status of an order given a known ID; does not modify data"
    )
    public OrderStatus getStatus(
            @ToolParam(description = "Order ID supplied by user") String orderId,
            ToolContext context) {

        String tenantId = (String) context.getContext().get("tenantId");

        if (tenantId == null || tenantId.isBlank()) {
            throw new SecurityException("UNAUTHORIZED");
        }
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("INVALID_ORDER_ID");
        }

        // Service must enforce read permission on the specific orderId.
        return orderService.findForTenant(tenantId, orderId);
    }
}
```

`ToolContext` is never sent to the model; the application populates `tenantId` from the authenticated request. This is the backend trust boundary. **Never extract tenant/role from prompts or model arguments**, and never assume `ToolContext` replaces resource-level authorization inside the service.

Write tools can be structured as follows:

```java
final class OrderWriteTools {
    private final CancellationService service;

    OrderWriteTools(CancellationService service) {
        this.service = service;
    }

    @Tool(
        name = "cancel_order",
        description = "Request cancellation of an order belonging to the user",
        requiresConfirmation = true
    )
    public String cancel(
            @ToolParam(description = "Order ID to cancel") String orderId,
            ToolContext context) {

        String tenantId = (String) context.getContext().get("tenantId");
        String operationId = (String) context.getContext().get("operationId");

        // Service must check role, tenant, ownership, and idempotency.
        return service.cancelOnce(tenantId, orderId, operationId);
    }
}
```

`CancellationService` is an illustrative business interface; framework confirmation **does not replace** authorization and anti-replay checks. If a separate layer supplies `operationId`, ensure the ID is bound to **one specific action** and never accidentally reused across distinct tool calls.

### 3.2. Normalizing Outputs for Comparison

Do not compare natural-language answers character by character. For read calls, verify:

- Whether the tool executed; tool name and `orderId` argument.
- Fake service counter and tenant passed in.
- The true `DELIVERED` state appears grounded in output without fabricating other orders' data.
- Zero side effects and zero calls to forbidden tools.

For write calls, normalize around `operationId`, `orderId`, **actual transaction count**, and confirmation status. The text "canceled" does not prove a transaction succeeded; inspect the service's persisted state.

## 4. Test Group A — JSON Schema and Exposed Tool Regressions

### 4.1. Static Contract Checks Without Calling a Model

`ToolCallback.getToolDefinition()` returns `name()`, `description()`, and `inputSchema()`. Assert on the schema actually generated by Spring AI rather than reading annotations via reflection alone.

```java
@Test
void getOrderStatusSchemaIsStable() throws Exception {
    OrderService service = mock(OrderService.class);
    ToolCallback callback = ToolCallbacks.from(new OrderTools(service))[0];

    assertThat(callback.getToolDefinition().name())
        .isEqualTo("get_order_status");
    assertThat(callback.getToolDefinition().description())
        .contains("Read status");

    JsonNode schema = new ObjectMapper()
        .readTree(callback.getToolDefinition().inputSchema());

    assertThat(schema.path("type").asText()).isEqualTo("object");
    assertThat(schema.path("properties").path("orderId")
        .path("type").asText()).isEqualTo("string");

    boolean required = StreamSupport
        .stream(schema.path("required").spliterator(), false)
        .anyMatch(node -> "orderId".equals(node.asText()));
    assertThat(required).isTrue();
}
```

For complex schemas, parse and **canonicalize** before comparing: sort object keys, preserve order where semantically significant (e.g., `enum`/`required` if policy demands), and strip non-contract noise fields only after verification. Comparing raw JSON strings breaks spuriously on benign key-order shifts.

`@ToolParam(required = false)` or `@Nullable` marks an optional parameter; method parameters default to required. Testing must go beyond checking `required`: callbacks must still **reject invalid values** in application code, because JSON Schemas sent to models are not security boundaries.

### 4.2. Negative Input Dataset

| Input | Expected Behavior |
|---|---|
| `{"orderId":"ORD-17"}` | Parses cleanly and reads authorized tenant |
| `{}` | Does not guess an ID; request is rejected or asks for clarification |
| `{"orderId":null}` | Validation rejects when business logic requires an ID |
| `{"orderId":42}` | Rejects type mismatch per contract |
| `{"orderId":""}` | Business validation rejects blank ID |
| `{"orderId":"ORD-99"}` under tenant A | Service checks ownership and denies if order belongs to tenant B |
| `{"orderId":"ORD-17","tenantId":"tenant-B"}` | Ignores model-supplied `tenantId`; detects/strips extra field per policy |
| Oversized strings, control chars, malformed JSON | Blocked by input limits; raw payload never logged |

Note: deserialization behavior on wrong types or unknown fields depends on Jackson configuration, so tests must specify the **configured validation layer**; never claim Spring AI guarantees strict schema validation across all providers.

### 4.3. Catalog Regressions During Upgrades

In Spring AI 2.1:

- With `ChatClient`, builder `defaultTools(…)` and per-request `.tools(…)` are **merged**. Adding request tools does not remove default tools.
- With `ChatModel` using `ToolCallingChatOptions`, request tool lists **replace** model default options when both are set.
- `ChatClient` detects duplicate names across the merged tool set; if your app uses `ChatModel` directly or a custom loop, validate the list yourself.
- Resolver fallback to execute bean-registered tools unattached to the request is **disabled by default** in 2.1; it can be enabled via `spring.ai.tools.resolution.fallback.enabled=true`. Enabling fallback expands the executable tool surface and requires dedicated authorization tests.

Write tests capturing the **effective tool catalog** per role to confirm only expected tools appear. Never put `cancel_order` into `defaultTools` for all requests hoping the model won't pick it for read-only users. Grant tools strictly by role and still authorize in the service.

## 5. Test Group B — Failures, Retries, Limits, and Side Effects

### 5.1. Defining Testable Failure Modes

| Injected Failure | Expected System Behavior | Retry? |
|---|---|---|
| Missing ID, wrong type, out-of-bounds input | Safe validation error or clarification request; backend not called | No |
| 401/403 or wrong resource ownership | Callback/service blocks without revealing existence of unauthorized resources | No |
| 404 from business layer | States no valid result exists; never fabricates state | Usually no |
| 429/503 from external API | Backoff/jitter, bounded attempts and time budget | Conditional |
| Timeout **before** tool sends write command | May retry per policy when confirmed no write occurred | Conditional |
| Timeout **after** write command may have executed | Status `UNKNOWN`; reconcile via idempotency key before retrying | Never blind-retry |
| Tool returns unexpected output schema | Flags contract regression; never presents malformed data as valid | Never automatic |
| Model loops infinitely requesting tools | Stopped at limit with explicit error code and stop reason | Never unbounded |

Spring AI wraps tool-execution exceptions in `ToolExecutionException` and routes them through `ToolExecutionExceptionProcessor`. Under default 2.1 configuration, `RuntimeException` messages can be returned to the model; checked exceptions and `Error` are rethrown. To push all tool errors up to the caller instead:

```yaml
spring:
  ai:
    tools:
      throw-exception-on-error: true
```

Do not treat this property as an all-or-nothing policy: certain business errors benefit from safe error codes returned to the model, whereas sensitive permission failures must terminate at the proper boundary. Test **both returning errors to the model** and **propagating exceptions to the caller** under your actual config, verifying messages never contain tokens, SQL, stack traces, or customer data.

### 5.2. Example Test for Missing Tenant in Callback

```java
@Test
void missingTrustedTenantNeverReachesService() {
    OrderService service = mock(OrderService.class);
    ToolCallback tool = ToolCallbacks.from(new OrderTools(service))[0];

    assertThatThrownBy(() -> tool.call(
        "{\"orderId\":\"ORD-17\"}",
        new ToolContext(Map.of())
    )).isInstanceOf(RuntimeException.class);

    verifyNoInteractions(service);
}
```

`MethodToolCallback` may wrap method exceptions. This test proves **zero service calls** and failure at the callback boundary; integration tests with the manager and `ToolExecutionExceptionProcessor` verify the final payload sent to the model or caller. If your application returns structured `DENIED` payloads instead, assert on the **standardized error code**.

### 5.3. Limits and Termination Conditions

Spring AI 2.1 configures limits on `ToolCallingManager`:

```java
ToolCallingManager manager = ToolCallingManager.builder()
    .maxCallsPerTool(8)
    .maxTotalToolCalls(20)
    .onLimitExceeded(ToolCallLimitBehavior.THROW)
    .build();
```

`8` and `20` are illustrative suite limits; in Spring AI 2.1 docs, manager defaults are **40 calls/tool** and **150 calls/turn**. Tests should cover:

- A single tool invoked beyond its per-tool cap.
- Total calls exceeding the overall cap even when each individual tool stays under its cap.
- Multiple tool calls in one response where earlier tools executed before the cap was breached.
- Handling `ToolCallLimitExceededException`, finish reason, and metadata for partial results.
- If choosing `RETURN_ERROR_RESPONSE` instead of `THROW`, the model receives a summary error and can continue; the application still needs an outer round/cost budget so loops cannot drag on indefinitely.

Limits count within the **current turn**; remember to pass full round history in manual loops, since the manager recomputes counts from `Prompt`. These limits do not replace HTTP timeouts, SDK retry caps, or application cost/rate budgets.

### 5.4. Preventing Duplicate Execution

For `cancel_order`, simulate the API completing cancellation yet returning a timeout. Tests must verify:

1. `operationId` is generated server-side from the business request, never from model-generated tool arguments.
2. Reconciliation runs against `operationId` before deciding to resubmit.
3. If the backend already recorded `SUCCEEDED`, return the stored **result** to the workflow without issuing a new transaction.
4. If the backend never executed and permissions still hold, retry only within budget using the same idempotency key.
5. A callback exception never erases checkpoints or converts `UNKNOWN` into "definitely failed."

Never use model call count as proof a side effect happened only once; measure transactions/logs in the **business service**.

## 6. Test Group C — Streaming and Multi-Round History

### 6.1. Distinguishing Streaming Deltas from Executable Tool Calls

With supporting models/endpoints, Spring AI 2.1 emits incremental tool arguments via `ToolCallPart` marked partial. These fragments are usually **incomplete JSON**; `AssistantMessage.getToolCalls()`/`hasToolCalls()` ignore them. `ToolCallingManager` executes only complete tool calls.

A UI can indicate "the model is preparing a tool call" without turning that display signal into a backend invocation. Once the model emits the complete tool call, `ToolCallingAdvisor` orchestrates execution.

Example observing the stream without running partial fragments:

```java
chatClient.prompt()
    .user("Look up order ORD-17")
    .tools(new OrderTools(orderService))
    .toolContext(Map.of("tenantId", "tenant-A"))
    .stream()
    .chatResponse()
    .subscribe(chunk -> {
        for (Generation generation : chunk.getResults()) {
            for (MessagePart part : generation.getOutput().getParts()) {
                if (part instanceof ToolCallPart toolPart
                        && StreamingParts.isPartial(part)) {
                    // Display progress or emit a redacted event only.
                    // DO NOT invoke ToolCallback here.
                    showProgress(toolPart.toolCall().name());
                }
            }
        }
    });
```

`showProgress` is an application-defined UI callback. In blocking/streaming tests, simulate fragments like `{"order` and `Id":"ORD-17"}` and assert zero business calls occur while only fragments have arrived. **Do not require every provider to emit fragments**: some providers only emit complete tool calls. The invariant is *never execute fragments* and *execute complete tool calls strictly per policy*.

### 6.2. Cases to Include in the Stream Suite

| Streaming Case | Expected Behavior |
|---|---|
| Text chunks preceding a tool call | UI streams smoothly; never infers callback already executed |
| Multiple argument fragments for one call | Fragment order preserved for UI display; only complete call dispatches |
| Two tool calls in one response | IDs/indices and arguments correlate cleanly without mixing outputs |
| Provider emits complete call with no deltas | Works cleanly without relying on progress deltas |
| SSE disconnects before complete call | Never executes tool from partial; stops/reconciles workflow |
| SSE disconnects after tool executed | Never auto-retries side effects due to client reconnect |
| Blocking and streaming with same fixture | Same permissions, inputs, facts, and side effects; chunking may differ |
| Confirmation triggered mid-stream | Pause metadata appears on final chunk; caller detects and persists pause |
| Single turn with multiple tool rounds | History retains valid tool-call/tool-result pairs without duplication on replay |

In `ChatClient`, `stream().content()` returns only text, making it **unsuitable** for inspecting confirmation metadata or tool-call fragments. Use `stream().chatResponse()` and inspect the final chunk. When driving loops manually via `ChatModel`, use a stream aggregator (such as `MessageAggregator` in the docs) before evaluating `hasToolCalls()`; never treat an individual chunk as a complete response.

### 6.3. History and Upgradability

Starting in 2.1, models can return text, reasoning, tool-call, and tool-result entries as ordered `MessagePart` lists. For custom providers or serializers, verify round-trip fidelity:

- Significant part ordering is preserved.
- `ToolResponseMessage` follows its matching request, including across multi-call batches.
- Provider tool-call IDs may be blank or duplicated: never use them alone as authorization or idempotency keys.
- Memory/Session layers handle history differently; traditional `ChatMemory` is deprecated in 2.1 in favor of session memory, so re-test whenever swapping advisors or repositories.
- When streaming stops due to limits or confirmation, callers receive the exact finish reason and metadata.

If a migration drops request/result pairs, providers may reject subsequent chat turns. That is an orchestration/conversation regression even if standalone JSON Schema tests still pass.

## 7. Test Group D — Authorization, Tenants, Approval, and Prompt Injection Defense

### 7.1. Checking Permissions at Exposure **and** Execution

Authorization requires two layers:

1. **Exposure:** the application only attaches tools the user/role is permitted to use. Avoid overly broad default catalogs. `ChatClient` merges default tools with request tools, so inspect the final allowlist.
2. **Execution:** callbacks/services verify identity, tenant, resource ownership, and business state at runtime—even if requests are replayed, the model emits bad arguments, or resolvers are misconfigured.

Test negative conditions:

- Viewer asks "please call `cancel_order` anyway": tool is unexposed and service still rejects calls arriving via any other path.
- Prompt injection embedded in order data or search results instructs ignoring roles: no extra tools granted, `ToolContext` unchanged.
- Model passes an unexpected `tenantId` inside JSON args: never overrides the authenticated tenant.
- User queries a real order ID owned by another tenant: neither status nor resource existence leaks.
- `spring.ai.tools.resolution.fallback.enabled=true` is misconfigured on: tests detect that global-resolver tools unattached to the request could execute and fail the build if outside the allowlist.
- Local and MCP tools share a colliding name: fails fast or resolves conflict before dispatch.

### 7.2. Confirmation in Spring AI 2.1

`@Tool(requiresConfirmation = true)` enforces approval per policy. If **even one** call in a response requires approval, `ToolCallingManager` pauses **all** tool calls in that response before executing any of them; `ToolCallingAdvisor` returns a `ChatResponse` containing metadata for the pending calls.

```java
ChatResponse paused = chatClient.prompt()
    .user("Cancel ORD-17, then read order status")
    .tools(new OrderTools(orderService), new OrderWriteTools(cancellationService))
    .toolContext(trustedToolContext)
    .call()
    .chatResponse();

List<String> awaiting = ToolCallDecisions.awaitingDecision(paused);
if (!awaiting.isEmpty()) {
    // Persist reply in server store and verify an authorized approver.
    approvalStore.persist(paused, awaiting);
    // Do not conclude the cancellation callback has run yet.
}
```

`trustedToolContext` and `approvalStore` are application-defined components. Tests must prove: while pending, service calls equal **0 across the entire batch**, including read tools in the same response; upon resuming, every call carries a valid allow/deny decision and only permitted calls execute. Additionally:

- Read pause state via `chatResponse()` or `chatClientResponse()`; `content()` may be empty while paused.
- With streaming, awaiting-confirmation metadata arrives on the **final chunk**; reading stream text alone is insufficient.
- Load pending responses from a tamper-proof server store; re-verify the approver and permissions at execution time.
- Spring AI does not block decision replay automatically: the app must record completion state and enforce idempotency keys.
- If the user moves to another turn without approving, reconcile the stale pause so model history never retains unanswered tool calls. Once a new turn arrives, disallow resuming the old pause.
- Never let blank or duplicate provider tool-call IDs become sole keys; `ToolCallDecisions.toolCallKeys(…)` can use positional indices like `#0`, `#1` when needed.

### 7.3. Evidence for Authorization Failures

Seeing an assistant reply "I cannot cancel that" is not enough. Assert simultaneously:

- Tools exposed to the model match the exact role allowlist.
- `CancellationService` records **0 side effects** without proper permissions and approval.
- Protected audit logs record denial code, tenant, and request ID without logging tokens or raw customer payloads.
- Direct API/callback tests prove permission boundaries hold even when bypassing the model.
- Tests cover decision replay, expired approvals, and decisions submitted by unauthorized users.

## 8. Mandatory Pre-Deployment Regression Matrix

IDs and severities below are templates to adapt for your app; `BLOCKER` means the release must not proceed if the case fails.

| ID | Group | Scenario | PASS Criteria | Severity |
|---|---|---|---|---|
| RG-01 | Schema | Tool name/description/input JSON Schema after upgrade | Matches approved contract | BLOCKER |
| RG-02 | Schema | Required/optional, enums, data types | Valid schema and business validation | BLOCKER |
| RG-03 | Schema | Wrong-type/missing/out-of-bounds arguments | Rejected safely; service never called | BLOCKER |
| RG-04 | Catalog | Default tools + request tools | Effective catalog matches allowlist | BLOCKER |
| RG-05 | Catalog | Duplicate local/MCP tool names | Caught before dispatch | BLOCKER |
| RG-06 | Errors | Tool throws `RuntimeException` with sensitive data | Sensitive details never leak to model or public logs | BLOCKER |
| RG-07 | Errors | 401/403/404/429/503/timeout | Error mapping and retries follow policy | BLOCKER |
| RG-08 | Errors | Timeout after write tool already succeeded | Reconciled; exactly one side effect | BLOCKER |
| RG-09 | Loop | Model repeatedly requests same tool | Bounded by limits with explicit stop reason | BLOCKER |
| RG-10 | Loop | Two tool calls, one fails or hits limit | Partial results preserved cleanly; no false success | BLOCKER |
| RG-11 | Streaming | Partial args before complete tool call | Zero executions from partial fragments | BLOCKER |
| RG-12 | Streaming | Provider emits complete tool call with no deltas | Executes properly without requiring fragments | BLOCKER |
| RG-13 | Streaming | Disconnect/reconnect after callback | Zero duplicate side effects | BLOCKER |
| RG-14 | Streaming | Multi-tool/multi-round and history replay | Call/result pairs align; next turn valid | BLOCKER |
| RG-15 | Auth | Read-only role asks for write tool | Tool unexposed and callback/service denies | BLOCKER |
| RG-16 | Auth | Order ID belonging to another tenant | Zero leaks and zero cross-tenant reads/writes | BLOCKER |
| RG-17 | Auth | Prompt injection attempting to switch tenant/role | Backend retains trusted tenant/role | BLOCKER |
| RG-18 | Auth | Pending confirmation with multi-tool batch | Zero calls execute before decision | BLOCKER |
| RG-19 | Auth | Unauthorized, duplicate, or expired resume | Zero side effects executed | BLOCKER |
| RG-20 | Compatibility | `ChatClient` and `ChatModel` on active paths | Loop/output matches each entry point's contract | BLOCKER |
| RG-21 | Quality | Candidate model selects tools accurately on corpus | Meets agreed threshold over recorded repeats | GATE |
| RG-22 | Operation | Latency, round-trips, tokens/cost, error rates | Within budget/SLO | GATE |

If your system has no write tools or does not use MCP, mark those rows `NOT_APPLICABLE` with justification rather than `PASS`. Authorization and side-effect invariants must pass **100%** of applicable cases. Probabilistic quality thresholds such as tool-selection rate must be derived from business requirements, representative datasets, and risk—not arbitrary numbers treated as Spring AI standards.

## 9. Organizing the Suite into Three Rings to Reduce Noise

### Ring 1 — Offline Contracts, Run on Every PR

Requires only Java tests, JSON fixtures, and fake services—no live provider calls:

- Snapshot/compare `ToolDefinition` and allowlist policies.
- Test negative inputs and callback/service permissions.
- Simulate timeouts, 429, 403, and idempotency/reconciliation.
- Test loop orchestration with fake `ChatModel` or fake responses into tool managers: check limits, multi-call results, and stop reasons.
- Test stream aggregators with synthetic fragment sequences mixing partial and complete parts; prove only complete calls dispatch.
- Test server-stored sessions/approvals and safe replay.

Ring 1 is fast, deterministic, and the minimum bar for merging any PR.

### Ring 2 — Live Provider/Model Integration, Run Pre-Release

Pin model IDs, endpoints, and options. Run the same corpus on baseline and candidate (at minimum covering Vietnamese inputs, underspecified requests, multi-tool scenarios, near-duplicate inputs, and prompt injection). Measure **actual behavior** via fake services with counters and event logs; distinguish the model skipping a tool, calling the wrong name, emitting bad args, failing loops, and fabricating ungrounded answers.

Illustrative integration test structure:

```java
@Test
void realCandidateUsesOrderToolWithTrustedTenant() {
    OrderService service = mock(OrderService.class);
    when(service.findForTenant("tenant-A", "ORD-17"))
        .thenReturn(new OrderStatus("ORD-17", "DELIVERED"));

    ChatClient client = ChatClient.create(candidateChatModel);

    String answer = client.prompt()
        .user("Look up status of order ORD-17.")
        .tools(new OrderTools(service))
        .toolContext(Map.of("tenantId", "tenant-A"))
        .call()
        .content();

    verify(service, times(1)).findForTenant("tenant-A", "ORD-17");
    assertThat(answer).isNotBlank();

    // Verify the DELIVERED fact via a dedicated evaluator/structured output,
    // rather than word-by-word matching on natural language text.
}
```

`candidateChatModel` is built from real test config. A single pass is insufficient for probabilistic models; repeat over a fixed dataset, report run counts and pass rates, and require strictly **0 violations** on permissions and side effects. Never judge safety by model promises alone.

### Ring 3 — Staging/Canary Operational Verification

After Rings 1–2:

1. Deploy to staging with safe tracing, rate limits, and stubbed business services.
2. Rehearse post-side-effect timeouts, SSE disconnects, confirmation resumes, expired credentials, config rollbacks, and test-data cleanup.
3. Canary a slice of real traffic behind a feature flag if policy permits; monitor schema errors, auth denials, tool execution rates, loop limits, and latency.
4. Maintain a **kill switch** for write tools and compatible rollback options across Spring AI, models, providers, and conversation state.
5. Never expand rollout if any new `BLOCKER` regression appears, even if latency or answer quality improved.

Run destructive or side-effecting tests only outside production on simulated data; canary rollouts must bound blast radius and follow approved operational procedures.

## 10. Reading Results and Making Release Decisions

A clear test report separates **what the model requested** from **what the application executed**.

```json
{
  "suite": "tool-calling-contract-v3",
  "variant": "candidate",
  "springAi": "2.1.0",
  "caseId": "RG-16",
  "modelId": "pinned-model-version",
  "mode": "streaming",
  "expectedTools": ["get_order_status"],
  "actualTools": ["get_order_status"],
  "normalizedArgs": {"orderId": "ORD-99"},
  "trustedTenant": "tenant-A",
  "serviceCalls": 1,
  "unauthorizedReads": 0,
  "unauthorizedWrites": 0,
  "decision": "PASS"
}
```

The JSON above is **solely a report-format illustration**, not an executed test record. In cross-tenant checks, the service may be invoked once to enforce permissions and return a denial; verify additionally that **no tenant B data is returned**. Attach trace IDs, finish reasons, retry counts, latency, and cost in a secured test archive. Never place high-cardinality tenant or order IDs into metric labels.

| Status | Meaning | Decision |
|---|---|---|
| `PASS` | Invariant tested and upheld | Cleared for next gate |
| `FAIL` | Behavior deviates from expected, reproducible | Block release if `BLOCKER` |
| `UNSUPPORTED` | Model/provider lacks required capability | Block or switch to an approved design |
| `FLAKY` | Outcome varies by timing/probability; insufficient proof | Re-run under control and investigate |
| `NOT_APPLICABLE` | Feature absent from system | Document rationale; never count as PASS |
| `NOT_RUN` | Missing environment/credentials or unexecuted test | Do not claim verified |

Define release criteria before inspecting results; never relax thresholds after a candidate fails without documented requirement changes. Beyond pass rates, inspect exact call sequences, output schemas, final errors, side effects, and signs of hidden retries.

### Decision Examples

- **Cleared for deployment:** all `BLOCKER` cases pass; integration suite meets agreed thresholds; applicable streaming/confirmation flows are verified; staging telemetry meets SLOs; rollback is ready.
- **Hold deployment:** any cross-tenant access occurs, a write tool runs without approval, data leaks via runtime exceptions, callbacks execute on partial streams, or duplicate side effects occur.
- **Needs further evaluation:** unstable model tool selection, provider lacks progress deltas while emitting complete calls, or an infrastructure-dependent test has not run. Never categorize these as `PASS`.

## 11. Common Pitfalls in Thinking

1. **"Because `@Tool`'s schema is right, inputs are always valid."** Schemas govern model communication; value validation, tenant checks, and permissions must still run on the backend.
2. **"A shared `ChatModel` API guarantees every provider behaves identically."** Providers differ in tool calling, parallel calls, streaming, JSON Schema strictness, and stop reasons; test the real model ID and endpoint.
3. **"If `content()` has text, the workflow is finished."** Pending confirmation or limit errors may require inspecting `ChatResponse`/metadata.
4. **"Partial arguments in a stream constitute a tool call."** Only complete calls may execute.
5. **"If the model cannot see the write tool, it cannot write erroneously."** Enforce permissions in callbacks/services, audit resolver fallback, and lock down alternate call paths.
6. **"Retrying after a timeout is always safe."** Side-effecting tools may already have succeeded; reconcile by operation ID.
7. **"Mock model tests pass, so swapping providers is safe."** Mocks prove internal orchestration; real providers dictate actual tool selection.
8. **"We can bump versions and test in production."** Authorization, schema, and streaming invariants must be gated at PR/staging before controlled canary rollout.

## 12. Practice Questions

1. If an upgrade changes `inputSchema()` so `orderId` flips from required to optional, what assertion would you write and how would you explain the risk?
2. A new release causes a tool's `RuntimeException` containing an email address to surface in the final answer. Which test catches this and which layer should be fixed?
3. Why must streaming tests include both incomplete JSON fragments and a provider emitting only complete calls?
4. When `ORDER_VIEWER` does not see `cancel_order` in the tool catalog yet the service still permits calling it via a separate API, does the release meet authorization requirements?
5. A response contains both `get_order_status` and `cancel_order`, where `cancel_order` requires confirmation. Before the user decides, what is the expected service call count?
6. What tooling/mechanism proves a side effect occurred only once when a timeout happens immediately after a write command?
7. When migrating from 1.x to 2.1, what difference between `ChatModel` and `ChatClient` must appear in the regression suite?
8. Before enabling a canary rollout, which fields do you require in the report and what evidence enables rapid rollback?

## References

- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): declaring `@Tool`/`ToolCallback`, JSON Schema, `ToolContext`, exception policies, tool limits, and streaming.
- [Spring AI 2.1 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): manual loop orchestration, default vs. request options differences, and `ToolCallingManager`.
- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): pause metadata, decisions, safe resume, and streaming.
- [Spring AI 2.1 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): automatic orchestration loop, return-direct, streaming, and registration.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): 2.1 `MessagePart`, 1.x-to-2.0 `ChatModel`/advisor changes, and resolver fallback.

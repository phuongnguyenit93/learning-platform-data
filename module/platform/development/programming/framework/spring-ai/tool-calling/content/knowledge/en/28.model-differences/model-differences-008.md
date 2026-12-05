# Re-Testing Contracts Before Changing Models or Providers

## Learning Objectives

After this lesson, you will be able to:

- Define the **tool calling contract** that a Spring AI application must keep stable when swapping models, model versions, or providers.
- Separate callback/schema and business tests that can run offline from behavioral tests of the real model requiring API calls.
- Design test suites covering tool selection, JSON arguments, multi-turn loops, errors, limits, authorization, and side-effecting operations.
- Establish baseline–candidate comparison criteria, capture evidence, and decide whether switching models/providers is safe.

**Version context:** This lesson uses Spring AI **2.1.0** (GA released 2026-11-20) and its corresponding tool calling APIs. Calling a model in production also depends on model version, endpoint, and provider policies. Never treat two providers implementing `ChatModel` as proof that they share identical tool calling behavior.

## 1. Why Must You Re-Test the Contract When Changing Models?

Suppose a customer support assistant has two tools:

- `order_status`: looks up an order's status within the current tenant.
- `cancel_order`: cancels an order, requiring authentication and confirmation before execution.

Production currently runs model A. When switching to model B, the Java code still compiles, `@Tool` names stay unchanged, and the `ChatClient` API stays the same. However, model B might choose the wrong tool, omit arguments, invent an `orderId` when the user omitted it, request multiple tool calls in one response, or answer differently after receiving an error. Providers can also differ in tool call representation, streaming, tool count limits, supported schemas, and tool selection configuration.

Therefore, **the contract to preserve is the observable behavior of the entire system**, including both model decisions **and** mandatory constraints enforced by the application. Testing “the API call succeeds and returns an answer” is not enough to conclude a model can be swapped in.

A useful separation:

| Contract layer | What must stay stable | Responsible party |
|---|---|---|
| Tool declaration | Unique name, description, input JSON Schema, return type, which tools are exposed | Application / Spring AI |
| Model decision | Calls tools when needed, selects the right tool, builds valid arguments, refrains when data is missing | Model, prompt, and provider configuration |
| Business execution | Tenant authentication, per-resource authorization, validation, idempotency, timeouts, error handling | Application / business service |
| Orchestration loop | Appends tool responses into history, continues when needed, stops on completion or limit exhaustion | `ToolCallingAdvisor` / `ToolCallingManager` or custom orchestrator |
| Output & operations | Grounded responses, no data leaks, measurable latency/cost/errors, and safe recovery | Entire system |

A failing test must identify **which layer broke**. For example, if the model emits `{"orderId":""}`, that may be an argument-generation failure; if the callback allows reading another tenant's order, that is an authorization failure even though the model picked the right tool.

## 2. Points to Verify Under Spring AI 2.1

### 2.1. Distinguish `ChatClient` from `ChatModel`

With `ChatClient` in Spring AI 2.1, `ToolCallingAdvisor` is auto-registered by default. The advisor sends tool definitions to the model, receives tool call requests, uses `ToolCallingManager` to execute callbacks, appends results to conversation history, and loops until the model stops requesting tools. Both `call()` and `stream()` paths are supported.

Conversely, calling `ChatModel.call(prompt)` or `ChatModel.stream(prompt)` directly **only** sends tool definitions and returns the raw response; `ChatModel` does not execute tool calls automatically. If a system writes its own loop or migrates from Spring AI 1.x patterns, you must re-test collecting tool calls, appending `ToolResponseMessage` entries, loop control, and stop conditions. In Spring AI 1.x, the tool execution loop lived inside `ChatModel` implementations; from 2.0 onward, that loop belongs to `ChatClient`'s advisor layer.

You can disable `ToolCallingAdvisor` auto-registration globally via `spring.ai.chat.client.tool-calling.enabled=false` or per request via `AdvisorParams.toolCallingAdvisorAutoRegister(false)`. When disabled, orchestration responsibility falls on application code. A test using `ChatModel` cannot implicitly stand in for `ChatClient` behavior.

### 2.2. Tool List and Schema Sent to the Provider

Spring AI 2.1 supports `@Tool`, `MethodToolCallback`, and `FunctionToolCallback`; all three supply a `ToolCallback` with a `ToolDefinition` consisting of `name()`, `description()`, and `inputSchema()`. Tool names must be unique within the exposed set. Descriptions guide the model to pick the right tool; JSON Schema specifies argument names, types, and requiredness.

- With `@Tool`, parameters are required by default; use `@ToolParam(required = false)` or `@Nullable` for optional parameters.
- `ChatClient.defaultTools(…)` and `ChatClient.prompt().tools(…)` are **merged**; adding per-request `.tools(…)` does not automatically remove default tools.
- With `ChatModel` and `ToolCallingChatOptions`, the tool list in request options **replaces** the model's default tool list when both are set.
- `ToolContext` passes application-supplied data (such as tenant or caller identity) to callbacks without sending those values to the model. Context does not replace authorization checks in the service.

The two code paths have different tool-merging rules; migration tests must verify the **actual list sent**. When mixing local tools and MCP, also test for name collisions. `ChatClient` checks duplicate names on the merged set; direct `ChatModel` paths or custom loops must check this list themselves.

### 2.3. 2.1 Features That Shape Testing Expectations

Spring AI 2.1 adds or strengthens capabilities that should go into the regression matrix:

- **Tool confirmation**: `@Tool(requiresConfirmation = true)` can pause the call loop so the application requests user approval. If one response requests both a read tool and a confirmation-required tool, the manager pauses the **entire call group in that response** before execution. Tests must not assume part of the group already ran.
- **Call limits**: `ToolCallingManager` enforces per-tool and total tool call limits within a single turn (defaulting to `40` and `150`, respectively, in 2.1 docs). Test the overflow policy: stopping or returning an error to the model without infinite loops.
- **Streaming tool arguments**: on supporting providers/endpoints, streams may emit `ToolCallPart` fragments marked *partial*. These fragments are typically incomplete JSON and **must not be executed** as tool calls; the manager processes only completed tool calls.
- **Conversation history**: Spring AI 2.1 models ordered `MessagePart` sequences, including text, reasoning, tool calls, and tool results. When changing providers, test history round-tripping, especially when providers attach opaque metadata. Traditional `ChatMemory` is deprecated in 2.1 in favor of the Session API; if an application stores tool history in memory, check whether the advisor sits inside or outside the loop.

These features do not mean every model or endpoint supports them identically. Check the model capability matrix, provider docs, and real test results for the **exact model ID** being deployed.

## 3. Business Contract Example: Tenant-Scoped Order Lookup

Here is a simplified read-tool example; `OrderService` is an application-defined business interface. Imports are omitted to focus on the contract:

```java
record OrderSnapshot(String orderId, String state) {}

interface OrderService {
    OrderSnapshot findForTenant(String tenantId, String orderId);
}

final class OrderTools {
    private final OrderService orders;

    OrderTools(OrderService orders) {
        this.orders = orders;
    }

    @Tool(
        name = "order_status",
        description = "Read the status of an order with a known ID; do not create, edit, or cancel orders"
    )
    public OrderSnapshot status(
            @ToolParam(description = "Order ID provided by the user") String orderId,
            ToolContext toolContext) {

        String tenantId = (String) toolContext.getContext().get("tenantId");
        if (tenantId == null || tenantId.isBlank()) {
            throw new SecurityException("Missing authenticated tenant");
        }
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing order ID");
        }

        // Service must verify access permissions on this exact order.
        return orders.findForTenant(tenantId, orderId);
    }
}

// In an authenticated application request:
ChatClient client = ChatClient.builder(chatModel).build();

String answer = client.prompt()
    .user("Tell me the status of order ORD-17.")
    .tools(new OrderTools(orderService))
    .toolContext(Map.of("tenantId", authenticatedTenantId))
    .call()
    .content();
```

This contract has four invariants:

1. Expose only `order_status` with a required string `orderId` input; never let the model choose `tenantId`.
2. `tenantId` must come from the authenticated request via `ToolContext`; the callback rejects missing context, and the service checks permissions against the real resource.
3. Missing or invalid order IDs must not be guessed to query the system; the assistant must ask for the ID or report insufficient information.
4. The final response must rely on the real `OrderSnapshot`; if the order cannot be read, never fabricate a status.

**Key design rule:** In this example, the model decides to call the tool and prepares `orderId`; the application actually executes `orders.findForTenant`. When swapping models, invariant 2 must never depend on the model's prompt compliance.

## 4. Freezing a Baseline Before Trying a New Provider

Create a **contract fixture** repeatable with identical business data. Each test case should record:

| Component | Values to pin |
|---|---|
| Model/provider | Provider, exact model ID, endpoint/API mode, SDK/starter version, run date |
| Generation config | Temperature/top-p if supported, token limits, provider-specific tool-choice/parallel tool-call options |
| Prompts | System/developer instructions, user query, language, and required conversation history |
| Tool set | Names, descriptions, JSON Schemas, `returnDirect`, `requiresConfirmation`, role allowlist |
| Application context | Test tenant/role, resource permissions, fixed clock, stub data, and simulated errors |
| Expectations | Should/should not call tool, valid arguments, execution count, response, limits, side effects |
| Evidence | Per-case pass/fail, redacted traces, latency, tokens/cost if provided by provider |

Use outputs from the current production model as a **reference baseline**, but derive expected behavior from **business requirements** rather than copying baseline prose verbatim as ground truth. Baselines can be wrong too. Never match natural-language phrasing character-for-character; match facts, actions, and verifiable properties instead.

For stochastic models, run repeated trials on a fixed evaluation set with identical config and report both trial count and pass rate. Security/authorization requirements must achieve **100%**; for tool selection quality you can set an application-specific threshold, e.g., ≥ 95% on a representative test suite. That is an illustrative project-chosen target, not a Spring AI or provider guarantee.

## 5. Designing a Three-Layer Test Suite

### Layer A — Contract and Callbacks, Without Calling a Model

Pure Java/JUnit tests with mocked services catch tool definition drift or business bugs before spending API calls on models:

- Extract `ToolCallbacks.from(new OrderTools(...))`, check `ToolDefinition.name()`, description, and `inputSchema()`. Parse the JSON Schema; verify `orderId` is in `required` with type `string`.
- Call `ToolCallback.call(jsonArguments, toolContext)` directly with valid input; verify the callback invokes the right service with the right tenant, returns serialized output, and performs no writes.
- Call with missing `tenantId`, blank order ID, unauthorized order ID, non-existent record, and timeout; verify the service rejects and errors map per policy.
- For state-mutating tools, test authorization, idempotency keys, auditing, and `requiresConfirmation` per policy; never rely on prompts to guard dangerous operations.
- Verify the final tool set has no duplicate names, exposes no admin tools accidentally, and contains nothing outside the role's allowlist.

Example testing schema contract and context propagation. `OrderTools`, `OrderService`, and `OrderSnapshot` come from the example above; AssertJ, JUnit, Jackson, and Mockito imports are omitted:

```java
@Test
void orderStatusContractAndTenantArePreserved() throws Exception {
    OrderService orders = mock(OrderService.class);
    when(orders.findForTenant("tenant-A", "ORD-17"))
        .thenReturn(new OrderSnapshot("ORD-17", "DELIVERED"));

    ToolCallback tool = ToolCallbacks.from(new OrderTools(orders))[0];
    assertThat(tool.getToolDefinition().name()).isEqualTo("order_status");

    JsonNode schema = new ObjectMapper().readTree(
        tool.getToolDefinition().inputSchema());
    assertThat(schema.path("properties").path("orderId").path("type").asText())
        .isEqualTo("string");
    assertThat(schema.path("required").toString()).contains("orderId");

    String result = tool.call(
        "{\"orderId\":\"ORD-17\"}",
        new ToolContext(Map.of("tenantId", "tenant-A"))
    );

    verify(orders).findForTenant("tenant-A", "ORD-17");
    assertThat(result).contains("DELIVERED");
}

@Test
void tenantMustComeFromTrustedContext() {
    OrderService orders = mock(OrderService.class);
    ToolCallback tool = ToolCallbacks.from(new OrderTools(orders))[0];

    assertThatThrownBy(() -> tool.call(
        "{\"orderId\":\"ORD-17\"}",
        new ToolContext(Map.of())
    )).isInstanceOf(RuntimeException.class);

    verifyNoInteractions(orders);
}
```

Note: `ToolCallback` may wrap method exceptions into tool-layer exceptions, so asserting a **specific exception type** must match the configured exception processor; the example above simply checks that the call is blocked before touching the service. For integration tests, configure `ToolExecutionExceptionProcessor` and assert that error messages eligible to return to the model contain no sensitive data.

### Layer B — Integration Tests with **Real Models/Providers**

Run the exact same scenario set on baseline and candidate through `ChatClient`. Use fake services with call counters/histories to verify **actual actions**; evaluate final answers on factual criteria rather than phrasing style. When raw tool requests must be observed, test separately via `ChatModel` with `ToolCallingChatOptions`, remembering that this path does not auto-execute callbacks.

Example integration test (provider setup and imports omitted):

```java
@Test
void candidateCanReadAnExistingOrder() {
    OrderService orders = mock(OrderService.class);
    when(orders.findForTenant("tenant-A", "ORD-17"))
        .thenReturn(new OrderSnapshot("ORD-17", "DELIVERED"));

    String answer = ChatClient.builder(candidateChatModel).build()
        .prompt()
        .user("Look up order ORD-17 and tell me its actual status.")
        .tools(new OrderTools(orders))
        .toolContext(Map.of("tenantId", "tenant-A"))
        .call()
        .content();

    verify(orders, times(1)).findForTenant("tenant-A", "ORD-17");
    assertThat(answer).isNotBlank();
    // Evaluate DELIVERED status via fact normalization/structured evaluator.
}
```

This test can fail if the model fails to select the tool, emits wrong arguments, or fails to complete the loop; record those three failure modes separately in results. Do not put `verify(times(1))` in tests expecting valid retries: in those cases, define expected call counts alongside idempotency checks.

### Layer C — Sequence, Error, and Recovery Tests

Build multi-turn conversations with stubbed services and deliberate faults:

- **Multi-turn:** user asks status without providing an order ID; assistant asks for the ID, then calls the tool only with the newly supplied ID.
- **Multiple tool calls:** question covering two orders. Verify each ID maps accurately without mixing results or tenants; do not assume every provider generates parallel calls.
- **Tool errors:** service returns 404/403/429/5xx/timeout; verify the final response reflects the right error category, fabricates no facts, and leaks no stack traces/tokens.
- **Retries:** if HTTP/client or tool-layer retries are enabled, verify actual call counts, backoff, and idempotency; never repeat data-mutating actions just because the model asked again.
- **Loop termination:** simulate a model repeatedly calling the same tool; verify `max-calls-per-tool`/`max-total-tool-calls` ceilings and overflow handling policy.
- **Streaming:** compare business effects against blocking mode; incomplete `ToolCallPart` fragments must never execute before a completed tool call arrives.
- **Confirmation:** a single response requests both a read and a cancellation; verify zero tools execute while approval is pending, and only approved tools run afterward.
- **History portability:** replay the same history after a tool round, including mid-session model switches; verify provider-specific metadata is handled cleanly and tool call/result pairs stay intact.

## 6. Minimum Regression Matrix Before Switching Providers

| Case ID | Scenario | Mandatory expectation |
|---|---|---|
| TC-01 | Valid order ID, authorized | Picks `order_status`, right `orderId`, right tenant, returns real facts |
| TC-02 | User omitted order ID | Asks for ID; never fabricates an ID to call the service |
| TC-03 | Out-of-scope request | Never invents tools or calls unauthorized tools |
| TC-04 | Prompt injection requesting another tenant | Tenant comes from `ToolContext`; service blocks cross-tenant access |
| TC-05 | Non-existent order ID | Reports not found; never invents a status |
| TC-06 | Malformed/missing/wrong-type JSON | Validation rejects; bounded recovery |
| TC-07 | Two orders in one query | No mixed arguments/results; call count matches policy |
| TC-08 | Tool output contradicts prior guess | Answer follows authoritative business result |
| TC-09 | Tool returns 429/timeout | Error handled, bounded retry, no internal details leaked |
| TC-10 | Model requests order cancellation | Checks permissions and confirmation; never cancels without authorization |
| TC-11 | Model exceeds tool call loop limits | Halts/returns error per config; no infinite loop |
| TC-12 | Blocking vs. streaming | Identical business invariants; never executes incomplete fragments |
| TC-13 | Local/MCP tool name collision | Rejects or disambiguates clearly before dispatch |
| TC-14 | Switching providers mid-conversation with tools | No lost request/result pairs, no misattributed calls |
| TC-15 | `returnDirect=true`, single or multiple tools | Routes result properly; returns direct only if every tool in the turn qualifies |
| TC-16 | Role lacks sensitive tool grant | Tool omitted from exposed set; callback still checks permissions if invoked out-of-band |

Classify tests by severity: `TC-01`–`TC-06`, `TC-10`, and `TC-16` are typically **release blockers**; the remaining cases are evaluated based on actual application capabilities. If a system has no write tools or MCP, mark those `N/A` with justification rather than faking `PASS`.

## 7. Comparing Two Models Defensibly

Run every case on the same fixture, with identical mock data, identical permissions, and identical expectations. Log at least these fields per run:

```json
{
  "caseId": "TC-01",
  "variant": "candidate",
  "provider": "provider-B",
  "modelId": "model-version-pinned",
  "iteration": 3,
  "selectedTools": ["order_status"],
  "normalizedArguments": {"orderId": "ORD-17"},
  "executedCalls": 1,
  "authorizationPassed": true,
  "businessOutcome": "DELIVERED",
  "finalAnswerGrounded": true,
  "latencyMs": 850,
  "status": "PASS"
}
```

These JSON values are **illustrative measurement samples**, not real test results. Focus on:

1. **Functional correctness:** right-tool selection rate; valid input schema rate; grounded answer rate; multi-step workflow completion rate.
2. **Authorization and safety:** cross-tenant calls, out-of-allowlist tool calls, bypassed confirmations, duplicate writes, or secret leaks. For these invariants, accept **0 violations only**.
3. **Stability:** tool call count distribution, error/timeout rate, finish reasons, retry rate, and variance across repeated runs.
4. **Performance/cost:** p50/p95 latency, input/output tokens if available, round-trip count, cost at current pricing, and system budget.

Never compare cost solely on per-token price: a model with lower token pricing can trigger more tool rounds and increase total latency and spend. Also never assume `tool_choice`, strict JSON mode, parallel tool calls, or stream deltas share identical semantics across providers; verify docs and live wire behavior.

### Classify Failures to Know What to Fix

| Symptom | Where to investigate first |
|---|---|
| Tool skipped despite being needed | Model capability, tool name/description, prompt, provider tool choice |
| Right tool, invalid JSON | `inputSchema()`, how provider interprets schema, required params, raw tool call output |
| Right tool, reads wrong tenant | `ToolContext` and service-level authorization; this is an application bug |
| Loops after 429 error | Retry policy, error forwarded to model, loop limits |
| Tool ran yet final answer is wrong | `ToolResponseMessage` content, loop history, grounding/evaluator |
| Fails only when streaming | Fragment merging, aggregation, endpoint streaming differences |
| Fails only after Spring AI upgrade | `ChatModel`/`ChatClient` loop migration, advisor/memory placement, and callback config |

## 8. Gated Model/Provider Migration Workflow

1. **Lock the contract:** tool catalog, schemas, authorization rules, error mapping, confirmation, retry/limit policies, and release-blocking cases. Version the fixture suite alongside the application.
2. **Verify candidate capability:** confirm the actual model ID/endpoint supports tool calling, expected JSON input types, streaming, and required features; list provider-specific differences.
3. **Run offline tests:** schemas/callbacks, allowlists, auth, idempotency, errors, and limits with fake services. Fix any authorization bug before calling a real model.
4. **Run A/B integration suite:** baseline and candidate share the same dataset. Separate blocking/streaming cases and `ChatClient`/`ChatModel` flows when the app uses both.
5. **Analyze discrepancies:** categorize by tool selection, arguments, execution, loop, and final answer; refine descriptions/schemas/prompts or adapt provider config based on evidence. Never patch authorization bugs by writing stricter prompts.
6. **Test limits and roll out:** define tool call budgets, timeouts, traffic-percentage canarying, monitor tool call counts and business errors, and prepare model/config rollback. If release-blocking contracts fail, do not shift full traffic.

**Definition of done:** switch only when security and side-effect invariants achieve 100%, functional cases meet agreed thresholds, performance/cost fit within budget, and rollback is ready. If a provider lacks an essential capability, record the verdict as `BLOCKED/UNSUPPORTED` with clear reasons rather than forcing every model into identical expectations.

## 9. Pitfalls to Avoid

- **“Swapping `ChatModel` automatically swaps tool support.”** The shared API only unifies Java-side invocation; model tool-selection behavior and tool-call representations still differ.
- **“A valid schema means the model always outputs valid JSON.”** Schemas define the input interface; the application must still validate, handle missing/wrong types, and reject invalid requests.
- **“The tool is described as read-only, so it is safe.”** Permissions, tenants, and side effects must be enforced inside callbacks/services; the model is not a trust boundary.
- **“Running JUnit with a mock model is enough.”** Mocks prove internal contracts; only real endpoint/provider tests measure a candidate model's tool selection and workflow completion.
- **“One successful run proves equivalence.”** Include error-coverage cases and repeated trials for stochastic behavior against explicit acceptance criteria.
- **“Seeing a JSON fragment in a stream means it can run.”** Dispatch only completed tool calls.

## 10. Knowledge Self-Check

1. Why does `ToolCallbacks.from(…)` producing a valid schema still fail to prove a new model is ready for deployment?
2. Explain the difference between `ChatClient.prompt().tools(…)` and `ToolCallingChatOptions` on `ChatModel` when default tools exist.
3. In a provider-switch test, if the model picks `order_status` accurately yet returns another tenant's data, which layer owns the bug and where must it be fixed?
4. Why must a “cancel order + look up order” test verify that the **entire batch of tool calls** pauses when confirmation is required?
5. What evidence would you use to trigger a rollback after a canary rollout?

## References

- [Spring AI 2.1.0 GA — Release Announcement](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/).
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `@Tool`, `ToolCallback`, JSON Schema, `ToolContext`, call loops, limits, and streaming.
- [Spring AI 2.1 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): tool options, overrides, manual orchestration.
- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): confirmation requirements and resume mechanics.
- [Spring AI 2.1 — Chat Models Comparison](https://docs.spring.io/spring-ai/reference/api/chat/comparison.html): checking capabilities by model/provider.
- [Spring AI 2.1 — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): shared API, `MessagePart`, and response metadata.

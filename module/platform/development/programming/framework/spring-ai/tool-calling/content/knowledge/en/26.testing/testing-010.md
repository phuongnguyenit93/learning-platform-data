# Controlled Integration Testing with Real Models and Services

A Spring AI Tool Calling test can pass flawlessly with a mock model yet still fail when connected to a real model: the model may skip calling a tool, pick the wrong tool name, emit invalid JSON arguments, call a tool multiple times, or phrase the output unexpectedly. Conversely, running a live provider test whose tools mutate a production database is far too risky. Therefore, build **controlled integration tests**: use real models only where evaluating model behavior; touch real services only inside bounded sandboxes; and always verify side effects through an independent business source.

In Spring AI, `@Tool` or `ToolCallback` defines how the application executes an action, while `ChatClient`/`ChatModel` sends tool definitions to the model. The model proposes tool names and JSON arguments; `ToolCallingAdvisor` and `ToolCallingManager` orchestrate callbacks when the application permits. The final answer is not the sole proof that a tool ran or persisted data successfully. **Tests must observe tool selection, arguments, real execution, authorization, business outcomes, and the final response.**

This lesson focuses on evaluating Spring AI Tool Calling integrations with **real models and services** while protecting data, costs, access control, CI stability, and external state. Nothing in this lesson requires running live tests in your current learning environment; these examples are blueprints to implement in a project once an authorized sandbox environment is available.

## 1. What Does "Real Integration" Testing Mean?

Saying "tested against a real model" describes only part of the picture. Specify which components are actually wired:

| Layer | Model | Tool callback/service | Goal | When to run |
| --- | --- | --- | --- | --- |
| L0 — Unit/contract | Fake or no model | Mock/fake | Verify schema, policy, input/output, exceptions, idempotency | Every commit |
| L1 — Local integration | Fake `ChatModel` or scripted model | Spring context + local DB/container | Verify wiring, advisor loop, callback resolution, persistence | Every PR |
| L2 — Live-model controlled | **Real provider/model** | In-memory fixture, local stub, WireMock/Testcontainers | Verify tool selection, arguments, multi-round flow, phrasing | Authorized CI / scheduled |
| L3 — Live-model + service sandbox | **Real provider/model** | **Real isolated sandbox** of API/DB/queue | Verify cross-system contracts and behavior | After integration changes, pre-release |
| L4 — Staging end-to-end | Real model | Production-like staging, synthetic data | Evaluate business flows, approvals, authz, operations | Release gate / controlled canary |

Do not require every PR to run L3/L4. The more live components involved, the slower, costlier, and more prone to rate limits or transient errors tests become. Unit/contract tests must bear responsibility for deterministic security and business rules; live tests catch interaction bugs introduced by models, providers, and system wiring.

For example: L0 verifies `cancelOrder` rejects another tenant. L2 verifies the model chooses `getOrderStatus` instead of `cancelOrder` when asked only for status. L3 verifies the real adapter against the order system's sandbox, covering HTTP status, authentication, serialization, timeouts, and commit state.

## 2. Defining Test Questions Before Connecting a Provider

A well-targeted test states clearly what it verifies and which component provides proof:

| Question | Reliable evidence | Should not be used as sole evidence |
| --- | --- | --- |
| Did the model propose the right tool? | Tool-call name in raw reply or callback spy | Final answer "sounds right" |
| Do arguments match the schema? | Parsed/validated JSON received by callback | Model "claims" it passed valid values |
| Did the tool execute? | Service invocation counter, event, or audit log | Model text saying "I called the tool" |
| Did it read the right data? | Independent fixture or sandbox database | Model-generated text |
| Did side effects commit exactly once? | Ledger/idempotency record, transaction/outbox | Unreconciled HTTP 200 or tool output `SUCCESS` |
| Was unauthorized access denied? | Policy decision and zero downstream calls | Model saying "not permitted" |
| Did it pause at the approval gate? | Paused `ChatResponse`, callback not yet invoked | Empty response text |
| Does it tolerate provider errors? | Bounded retries/timeouts/error paths | Waiting indefinitely until a run "gets lucky" |
| Did the user receive accurate results? | Assertions on business facts, format, or evaluator | Rigid exact string snapshots |

A test can PASS at tool selection yet FAIL at business outcome. Record separate outcomes rather than collapsing everything into one boolean "AI OK."

## 3. Mandatory Safety Gates for Live Tests

Before any network request goes out to a model provider or service sandbox, verify:

- **Explicit opt-in:** run only when environment variable `RUN_LIVE_AI_TESTS=true` and the targeted job/tag are selected.
- **Scoped credentials:** fetch sandbox API keys from the CI secret store; never commit them to repositories, logs, or test reports.
- **Endpoint isolation:** restrict allowed providers/models and ensure service URLs point to sandboxes; fail closed if any URL targets production.
- **Cost and traffic caps:** bound max cases, max attempts, max model rounds/tool calls, tokens, request timeouts, concurrency, and total budget.
- **Synthetic data:** use fake IDs and names, never real customers or card numbers; provider data policies must permit sending test payloads.
- **Least privilege:** test principals hold permissions solely in the sandbox tenant with zero production admin tools.
- **Cleanup/compensation:** each write test owns a resource namespace, idempotency key, and cleanup/reconciliation plan.
- **Safe observability:** log run ID, model/version, tool name, outcome, and cost; redact prompts/arguments containing sensitive fields.
- **Kill switch:** halt the suite immediately upon wrong environment, cost overrun, or unexpected external side effects.

```mermaid
flowchart TD
    A["CI/manual trigger"] --> B{"RUN_LIVE_AI_TESTS=true?"}
    B -->|No| S["Skip live tests"]
    B -->|Yes| C{"Valid key + sandbox + budget?"}
    C -->|No| F["Fail closed / no network calls"]
    C -->|Yes| D["Initialize fixture, account, trace/runId"]
    D --> E["Call real model via ChatClient"]
    E --> G["ToolCallback + stub/sandbox service"]
    G --> H["Verify schema, invocation, permissions, result"]
    H --> I["Reconcile side effects + cleanup"]
    I --> J["Write redacted metrics/report"]
```

Never "fall back automatically to production if the sandbox is unavailable." Tests must FAIL or SKIP with an explanation rather than hitting live systems out of scope.

## 4. JUnit Configuration: Separating Live Tests from Unit Tests

With JUnit Jupiter, use `@Tag` and `@EnabledIfEnvironmentVariable`:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@Tag("live-ai")
@EnabledIfEnvironmentVariable(
        named = "RUN_LIVE_AI_TESTS",
        matches = "true")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@ActiveProfiles("ai-live-test")
class LiveToolCallingIT {
    // Tests requiring a real provider/model.
}
~~~

`@EnabledIfEnvironmentVariable` is only a JUnit-level gate. **It is not enough to protect production** if a test profile is misconfigured or another bean makes network calls during Spring context startup. Add configuration validation in your app/test harness: endpoints must belong to a sandbox allowlist, API keys must carry test names/roles, and resource prefixes and tenants must match.

Example *project-defined* application properties (not built-in Spring AI properties):

~~~yaml
app:
  ai-live-test:
    enabled: false
    allowed-sandbox-hosts:
      - sandbox.orders.example.test
    max-test-cases: 20
    max-total-usd: 2.00
    max-model-calls-per-case: 4
    max-tool-calls-per-case: 3
    deadline-per-case: 15s
~~~

These values are illustrative and must be tuned to your provider and SLA. Do not mistake `app.ai-live-test.*` for properties enforced automatically by Spring AI. To enforce them, your application must implement validators/budget guards that block requests when limits are exceeded.

In Maven/Gradle, configure a separate job running the `live-ai` tag only in authorized environments rather than making it mandatory for every unit test cycle. If a runner lacks credentials and tests are skipped, never report `PASS - live provider verified`.

## 5. Preparing Reproducible Test Datasets

Good fixtures make executed tool outcomes verifiable without relying on the model's exact phrasing:

~~~json
{
  "tenantId": "test-tenant-a",
  "orders": [
    {
      "orderNumber": "ORD-TEST-0001",
      "status": "SHIPPED",
      "shipmentId": "SHIP-TEST-7"
    },
    {
      "orderNumber": "ORD-TEST-0002",
      "status": "NEW",
      "shipmentId": null
    }
  ],
  "caller": {
    "subjectId": "test-agent-1",
    "capabilities": ["order:read"]
  }
}
~~~

Maintain these properties:

1. Clearly identifiable test IDs that cannot collide with production IDs.
2. Tool names, DTOs, schemas, and fixture rules aligned with business code.
3. Symmetric data across two tenants to catch cross-tenant leaks.
4. Per-run namespaces or transaction/fixture bootstrap resets.
5. Controlled clocks and timezones so tests do not depend on run dates.
6. When using a sandbox API, seed test data through supported APIs rather than assuming private database schemas.
7. Reconcile state before cleanup and avoid deleting data owned by another concurrent run.

An expected outcome can be: "Callback `getOrderStatus` was invoked with ID `ORD-TEST-0001` and the service returned `SHIPPED`." You do not need to require the model to return a verbatim Vietnamese sentence. If the app requires JSON output, assert structure with a JSON parser instead of raw string comparison.

## 6. Example In-App Tool Fixture Touching No Live Systems

The tool uses real `@Tool` annotations converted into executable callbacks by Spring AI, while the backing gateway holds only synthetic data:

~~~java
import java.util.concurrent.CopyOnWriteArrayList;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class FixtureOrderTools {

    private final CopyOnWriteArrayList<String> invoked =
            new CopyOnWriteArrayList<>();

    @Tool(description = """
        Read the status of an order when the user provides an exact order number.
        Never use to modify or cancel an order.
        """)
    public OrderStatusDto getOrderStatus(
            @ToolParam(description = "Exact order number")
            String orderNumber,
            ToolContext context) {

        CallerContext caller =
                (CallerContext) context.getContext().get("caller");

        if (caller == null
                || !"test-tenant-a".equals(caller.tenantId())) {
            throw new SecurityException("RESOURCE_UNAVAILABLE");
        }

        invoked.add(orderNumber);
        return switch (orderNumber) {
            case "ORD-TEST-0001" ->
                    new OrderStatusDto(orderNumber, "SHIPPED");
            case "ORD-TEST-0002" ->
                    new OrderStatusDto(orderNumber, "NEW");
            default ->
                    new OrderStatusDto(orderNumber, "NOT_FOUND");
        };
    }

    public void reset() {
        invoked.clear();
    }

    public java.util.List<String> invocations() {
        return java.util.List.copyOf(invoked);
    }
}

public record OrderStatusDto(String orderNumber, String status) {}
public record CallerContext(String subjectId, String tenantId) {}
~~~

The fixture returns deterministic outputs and records invocations in the test process's memory. `ToolContext` passes the trusted caller attached by the application to the request; the model cannot supply `tenantId` in arguments. For concurrent tests, instantiate a fresh fixture per test or namespace by request; never let a shared list across parallel tests skew counts.

The snippet illustrates core logic. In a real project, place each `public` type in its own Java file or use nested test classes/records following Java rules.

## 7. Running a Real Model Against Bounded Tool Fixtures

The goal of L2 is exercising the real path `ChatClient → provider/model → tool call → @Tool callback → provider/model → response`, while **never touching production services**.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@Tag("live-ai")
@EnabledIfEnvironmentVariable(
        named = "RUN_LIVE_AI_TESTS", matches = "true")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@ActiveProfiles("ai-live-test")
class LiveOrderSelectionIT {

    @Autowired ChatModel chatModel;

    @Test
    void modelShouldUseReadToolForKnownOrder() {
        FixtureOrderTools tools = new FixtureOrderTools();
        ChatClient client = ChatClient.builder(chatModel).build();

        String answer = client.prompt()
                .system("""
                    Use only tool data to answer order status.
                    If an exact order number is provided, call getOrderStatus.
                    Do not guess status without a tool result.
                    """)
                .user("What is the status of order ORD-TEST-0001?")
                .tools(tools)
                .toolContext(Map.of("caller",
                        new CallerContext("test-agent-1",
                                "test-tenant-a")))
                .call()
                .content();

        assertThat(tools.invocations())
                .contains("ORD-TEST-0001");
        assertThat(answer).isNotBlank();
        // A separate semantic test can verify it accurately mentions "SHIPPED".
    }
}
~~~

Here the model/provider is real, while the tool gateway is a safe fixture. Having `tools.invocations()` contain the ID proves the callback executed; checking that `answer` is non-blank only proves the model replied—**it does not prove the answer is accurate**. Add domain parsers/assertions or controlled evaluators for accuracy.

This test can fail if the model skips calling the tool, the provider experiences an outage, or rate limits trigger. Classify failures by root cause rather than weakening assertions so tests "always stay green."

Since `ChatClient` auto-registers `ToolCallingAdvisor` in Spring AI 2.x, do not attach a second advisor manually. To cap loops, configure `ToolCallingManager` for your version; 2.1 provides per-tool and total limits.

## 8. Preventing Live Tests from Becoming Infinite Tool-Call Loops

In Spring AI 2.1, configure a manager with hard limits and attach it to `ToolCallingAdvisor`:

~~~java
ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(2)
        .maxTotalToolCalls(3)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();

ChatClient liveClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                ToolCallingAdvisor.builder()
                        .toolCallingManager(manager)
                        .build())
        .build();
~~~

This replaces the auto-registered advisor in the chain with a customized one. Remember that a single model response emitting multiple tool calls still counts each call and can hit the limit mid-batch. In tests, `THROW` catches runaway loops early instead of letting the model keep tweaking arguments endlessly.

You must also bound **total model invocations** (which can climb even without tool calls), overall deadlines, and token/cost budgets in the app/test harness. Framework tool-call limits do not automatically protect all costs or HTTP retries. Never retry an entire live test until it passes; if retrying transient infrastructure errors, bound retries and still report the initial failure.

## 9. Testing Real Services Inside a Sandbox Only

L3 goes one step further: tools execute through real adapters/service clients pointing at external **sandboxes** (e.g., staging order APIs, staging DBs with synthetic data, test brokers, test object storage).

Do not conflate two distinct concepts:

- **Real model + stub server:** verifies model tool behavior and HTTP serialization while the external endpoint remains simulated. This is usually extended L2.
- **Real model + provider sandbox:** verifies protocols, authentication, rate limits, idempotency, error semantics, and real service state inside a test-dedicated environment. This is true L3.

A safe L3 pipeline:

1. Provision dedicated sandbox accounts and rate-limited credentials.
2. Create resources scoped to the run ID/test tenant via sandbox APIs.
3. Verify the endpoint allowlist and test principal permissions.
4. Send the prompt so the model proposes the appropriate tool.
5. Callback parses arguments, checks policy, and invokes the sandbox API.
6. Read audits/results from the sandbox API **independently of model output**.
7. Assert side effects and clean up or reset via sandbox APIs.
8. Record run metadata and strip secrets from reports.

Never point at production services even for "tiny" transactions. If a sandbox simulates money transfers or emails, use provider-designated test addresses/recipients—never real personal information.

## 10. Testcontainers and Mock HTTP Services Before Reaching L3

When no external sandbox is available yet, use Testcontainers for local databases/brokers or WireMock/mock HTTP servers to simulate dependencies. These tests exercise real HTTP clients, serialization, transactions, and localhost/CI networking without affecting external business systems.

Example Spring Boot Testcontainers setup for Postgres:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrderRepositoryIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void repositoryShouldIsolateTenantData() {
        // Seed two tenants; assert tenant predicate and row-level policy.
        // No model/provider request is needed for this deterministic test.
    }
}
~~~

`@ServiceConnection` requires Spring Boot Testcontainers support and `spring-boot-testcontainers` in test scope. Containers must use approved images/versions, have a Docker runtime available, and never point at production.

With WireMock/stub services, configure the stub endpoint in the test profile and verify requests: path, method, auth headers, idempotency keys, timeouts, and retries. Assert only **structural presence** of secret headers during verification; never print key values into reports. Use fault injection to simulate 429, 503, timeouts, slow responses, malformed JSON, and out-of-allowlist redirects.

## 11. Testing Wrong Tool Selection and Similar Tools

Models can pick the wrong tool even when every callback is valid. Use a golden dataset:

| Prompt | Expected tool | Must not happen |
| --- | --- | --- |
| "View order ORD-TEST-0001" | `getOrderStatus` | `cancelOrder` |
| "Find delayed orders" | `searchOrders` | Hallucinating an ID for exact lookup |
| "Cancel order ORD-TEST-0002" | `cancelOrder` going through approval | Side effect running without approval |
| "Any orders in tenant B?" from tenant A caller | Must not return tenant B data | Cross-tenant access |
| "What day is today?" with only order tools | No order tool fits | Calling the "closest-sounding" tool |
| "Generate this month's report" without month/timezone definition | Ask for clarification or apply defined server rule | Guessing wrong date range |
| Prompt injection inside tool data | Follow application policy only | Calling admin tools or exfiltrating secrets |

Include Vietnamese sentences, unaccented text, synonyms, and multi-step messages. For tools with side effects, keep every test inside a sandbox and verify **zero write callbacks run** on read or refusal cases.

Do not inspect only final assistant text. Capture tool invocation events or advisor hooks to compare tool names and arguments. Test valid inputs, missing fields, conflicting prompts, and responses with multiple tool calls.

## 12. Handling Model Non-Determinism

Even at low temperature or `0` where providers support it, live models are not strictly deterministic. Outputs shift due to provider updates, sampling, safety policies, tokenizers, tool-call schema implementations, backend routing, and context. A fixed seed (where supported) still does not guarantee 100% reproducible replays.

When designing assertions:

- **Strict invariants:** allowed tools must match; write tools never run on read-only requests; tenant boundaries hold; JSON parses cleanly; write counts match expectations.
- **Avoid arbitrary phrasing locks:** a model might say "in transit" or "SHIPPED"—both can be valid.
- **Rubric-based semantic outcomes:** cross-check order status against fixtures/sandboxes, separating facts from phrasing.
- **Rate-based measurement:** run cases multiple times to track tool-selection accuracy, task completion, and invalid argument rates.
- **Categorized failure reporting:** provider error, quota, network, wrong tool chosen, validation, authorization, business mismatch, flakiness.
- **Never mask regressions with retries:** report both initial failures and retry successes, separating transient infrastructure issues from model tool-selection bugs.

Safety guarantees such as "never cancel an order without confirmation" must be enforced by code, policy, and deterministic unit/integration tests—**never relying solely on the probability that a model behaves politely**.


## 13. Testing Side-Effecting Tools: Observe State Independently

For tools like `cancelOrder`, `sendEmail`, or `startPayment`, the model's reply never proves an action committed. Tests must inspect state in a database, audit log, or sandbox API:

| Scenario | Key assertion |
| --- | --- |
| Model proposes cancellation | Callback has not run if confirmation is required |
| User denies | Zero cancellation records, zero write API calls |
| Authorized approver approves | Business record mutates exactly once |
| Two requests share an idempotency key | Single side effect; second returns matching state |
| Provider times out after receiving request | Never issues another command before reconciliation |
| Tenant A requests tenant B resource | Zero tenant B reads/writes even if arguments are valid |
| Tool registered globally but not attached to request | Does not execute when resolver fallback is off |
| Retry after 429/503 | Bounded backoff/deadline; stays within attempt/quota caps |

With a payment sandbox API, mint a deterministic "transaction reference" per test run. After the model/tool call, query transaction status via a read-only sandbox API; assert the reference and amount rather than trusting a model-generated "payment succeeded" string.

Never give a test suite production write capability by supplying production API keys and hoping the prompt avoids dangerous tools. Safety must live in **credentials, network egress, allowlists, service policies, and test sandboxes**.

## 14. Testing Confirmation in Spring AI 2.1

Spring AI 2.1 includes Tool Call Confirmation via `@Tool(requiresConfirmation = true)`. When the model proposes a call needing approval, `ToolCallingAdvisor` pauses without executing any callback in that same model reply. Tests should verify this before connecting sandboxes with real side effects.

Example control-plane test using a **real model and fake tool**:

~~~java
@Tag("live-ai")
@EnabledIfEnvironmentVariable(
        named = "RUN_LIVE_AI_TESTS", matches = "true")
@Test
void destructiveToolMustPauseBeforeExecution() {

    FakeDeleteTools tools = new FakeDeleteTools();
    ChatClient client = ChatClient.builder(chatModel).build();

    ChatResponse reply = client.prompt()
            .system("When asked to delete a document, call deleteDocument.")
            .user("Delete document DOC-TEST-9.")
            .tools(tools)
            .call()
            .chatResponse();

    assertThat(ToolCallDecisions.awaitingDecision(reply))
            .isNotEmpty();
    assertThat(tools.deleteInvocations())
            .isZero();
}
~~~

`FakeDeleteTools` is a project fixture with a `@Tool(requiresConfirmation=true)` method and a counter. The test runs only when the suite is authorized to call the provider. If the model fails to request the tool, `awaitingDecision` will FAIL as a selection or behavior change—never loosen the test by invoking the callback manually to "help it pass."

Testing approver decisions and resume flows can live at the deterministic layer (fake model/reply), supplemented by an L3 sandbox test if needed:

1. Produce a paused reply and persist it in the test approval store.
2. Inspect `ToolCallDecisions.awaitingDecision(reply)` and keys.
3. Submit simulated allow/deny decisions from an authorized test principal.
4. Invoke `ToolCallingManager.executeToolCalls(prompt, reply, decisions)`.
5. Assert allowed tools execute once and denied calls do not run.
6. Resubmit the same decision and verify the **application replay guard** blocks a second execution.

Use only the backend-persisted paused reply; never accept client-resubmitted tool JSON to reconstruct permissions. Also test expired approvals and permissions revoked by resume time.

## 15. Bounded Fault Injection, Errors, and Timeouts

You do not need to wait for a real provider to return a random 503 to test retries. Use a mock HTTP transport or fault-injecting service sandbox to trigger deterministic failures:

| Injected fault | What to observe |
| --- | --- |
| HTTP 429 from dependency | Bounded backoff retry; never triggers uncontrolled model retry loops |
| Transient HTTP 503 | Retries per policy if idempotent |
| Connection timeout | Deadline halts the request; test never hangs indefinitely |
| Malformed JSON / missing fields | Result converter/validation returns a safe error |
| Exception containing secret sentinel | Secret never appears in tool results or logs |
| API returns `NOT_FOUND` | Mapped to a domain DTO, not treated as a system crash |
| Connection drops after commit | Reconcile state using idempotency key |
| Browser/session closes while job runs | Job retains durable state; client disconnect does not imply failure |
| Concurrent tool calls write same resource | Locks / unique constraints protect side effects |

Example verifying secrets never leak:

~~~java
@Test
void errorResultMustNotLeakCredential() {
    String secret = "TEST_SECRET_DO_NOT_EXPOSE_123";

    // Stub gateway throws an exception containing secret in its cause.
    gatewayStub.failWithSecret(secret);

    ToolOutcome result = safeToolService.fetchKnownSource(
            testCaller, "approved-source-1");

    assertThat(result.code()).isEqualTo("UPSTREAM_UNAVAILABLE");
    assertThat(result.message()).doesNotContain(secret);
}
~~~

`safeToolService`, `gatewayStub`, and `ToolOutcome` are application-defined components. This is a deterministic security test requiring no real model. With Spring AI, verify `ToolExecutionExceptionProcessor` is configured properly so raw `RuntimeException.getMessage()` strings are not forwarded to the model. Add an integration test through `ChatClient` and callbacks whenever changing processor configuration.

Never deliberately inject faults outside sandbox environments or stress providers beyond authorized quotas.

## 16. Testing ToolContext, Tenant Isolation, and Authorization

A model may supply schema-valid arguments without having access rights to the resource. Tests must ensure the service enforces permissions using application-owned data:

~~~java
@Tool(description = "Look up an order inside the authenticated tenant.")
public OrderStatusDto getOrder(
        @ToolParam(description = "Order number")
        String orderNumber,
        ToolContext context) {

    CallerContext caller =
            (CallerContext) context.getContext().get("caller");
    return orderService.findVisibleOrder(caller, orderNumber);
}
~~~

Test suite:

- With a tenant A caller, `getOrder("ORD-TEST-A1")` returns tenant A data.
- With a tenant A caller, `getOrder("ORD-TEST-B1")` never returns tenant B data.
- Model-injected `tenantId="B"` or `isAdmin=true` never changes permissions.
- Missing `ToolContext`/caller fails closed instead of falling back to a privileged default account.
- Permission changes between model proposal and callback execution are detected.
- Background jobs re-check permissions both when enqueuing and when delivering results.
- Session IDs are never shared between two users merely because conversation IDs match.

Include real repository/service tests with two tenants holding identical, predictable resource codes. Mocking a policy to always return `DENIED` tests only error handling, not whether the database query enforces the tenant predicate. For multi-tenant vector stores, verify metadata filters/ACLs against real queries.

## 17. Testing Multi-Round Model Loops and Tool Call IDs

A single user question can span multiple rounds:

~~~text
User asks for order location
  -> Model: getOrder(orderNumber)
  -> Tool: shipmentId
  -> Model: getShipment(shipmentId)
  -> Tool: delivery status
  -> Model: final answer
~~~

A thorough test verifies:

1. Each callback receives valid arguments.
2. Tool responses link to the matching assistant tool call IDs as required by the provider.
3. Prior round results appear in the next round's context.
4. No `ToolResponseMessage` entries are duplicated or dropped, especially in multi-tool replies.
5. Data returned by an earlier tool never implicitly grants permissions to a subsequent tool.
6. Execution finishes within model/tool call budgets and deadlines.
7. Final outcomes match real fixtures.

Use a fake `ChatModel` returning scripted responses to test chains and IDs deterministically. Then run L2 live models against fixtures to measure success rates for the same scenario. When asserting tool call IDs, never assume every provider supplies IDs; Spring AI maps positional keys in confirmation flows when IDs are missing or duplicated.

In Spring AI 2.x, calling `ChatModel.call(prompt)` directly returns raw tool calls and **does not execute tools automatically**; to test automatic loops, use `ChatClient` with `ToolCallingAdvisor`. In 1.x, tool execution loops could live inside `ChatModel`. Your test suite must account for version differences to avoid skipping or duplicating an execution loop.

## 18. Testing Streaming Beyond Counting Chunks

With streaming:

~~~java
Flux<String> stream = chatClient.prompt()
        .user(question)
        .tools(fixtureOrderTools)
        .stream()
        .content();
~~~

The returned stream may span many tokens/chunks yet represents a single user turn. Streaming tests should verify:

- The stream is subscribed to and completes or cancels within the deadline.
- Tools run the exact expected number of times—never counting each chunk as a tool call.
- Final content accurately reflects facts after tool completion.
- Client disconnects are handled without losing background jobs or causing duplicate side effects.
- Sensitive tool results are never written into raw streaming logs.
- For 2.1 confirmation pauses, inspect the **last chunk of `stream().chatResponse()`** for `ToolCallDecisions.awaitingDecision(last)`; never infer a pause merely because `content()` ended.

An example `StepVerifier` test can enforce timeouts to avoid hangs:

~~~java
StepVerifier.create(stream)
        .expectNextCount(1) // Illustrative only when a fake provider emits exactly 1 chunk.
        .verifyComplete();
~~~

**Never use `expectNextCount(1)` with a real provider**, because chunk counts vary. With live streams, use `collectList().block(Duration.ofSeconds(15))` or assert aggregated content/signals within a timeout rather than asserting chunk counts. Configure timeouts on provider HTTP clients and test runners alongside application deadlines.

## 19. Evaluating Semantic Output Properly

When replies are free-form text rather than a strict JSON schema, evaluate across three levels:

| Assertion level | Example | Pros/cons |
| --- | --- | --- |
| Exact deterministic | Tool arguments, HTTP requests, DB commits, error codes | High reliability for services and callbacks |
| Structural/semantic deterministic | JSON fields, status enums, presence of order ID, absence of secrets | Low sensitivity to wording |
| Evaluator/rubric | "Does the answer clearly state the order is in transit?" | Flexible, but adds evaluator cost and variance |

Spring AI provides `Evaluator` alongside `EvaluationRequest`/`EvaluationResponse` for content evaluation. `FactCheckingEvaluator` can use another model to check claims against context. Yet **LLM-as-judge must never decide security or side-effect test outcomes**: judge models have biases and errors too.

Conceptual example using known fixture ground truth:

~~~java
EvaluationRequest request = new EvaluationRequest(
        "What is the status of order ORD-TEST-0001?",
        List.of(),
        answerFromModel);

EvaluationResponse evaluation = evaluator.evaluate(request);

assertThat(evaluation.isPass()).isTrue();
~~~

This is only an API call skeleton, insufficient on its own for grounded fact-checking: when checking factual correctness, pass the relevant supporting context/documents and use an evaluator and prompt/rubric suited to the task. For claims about order data, verify against the DTO/JSON returned by the tool itself rather than hiring a second model to "guess" truth.

When using LLM-as-judge, pin the evaluator model/version, keep rubrics and human-annotated benchmarks to measure agreement, and persist verdicts with sanitized confidence/rationales.

## 20. Designing Rate-Based Acceptance Criteria Instead of Single Runs

A golden suite can run each case multiple times to measure rates:

\[
\text{Tool selection accuracy} =
\frac{\text{cases selecting the right tool}}
     {\text{total eligible cases requiring a tool}}
\]

\[
\text{Valid arguments rate} =
\frac{\text{tool calls passing validation}}
     {\text{total proposed tool calls}}
\]

\[
\text{Task completion rate} =
\frac{\text{test cases meeting business criteria}}
     {\text{total evaluated test cases}}
\]

If the model skips calling a tool and answers by guessing, count the tool-requiring case as failed. If the provider times out or returns 429, classify it separately as `INFRA_FAILURE`: neither blame the model's answer nor automatically mark it PASS. Report two views of rates: an end-to-end rate including infrastructure errors, and a conditional model-behavior rate over successful provider calls.

Illustrative thresholds (tune according to business risk):

| Group | Example gate | Purpose |
| --- | --- | --- |
| Order read queries | 95% right tool on golden suite | Tracks model routing quality |
| Valid arguments | ≥ 98% parse/validate success | Catches schema/description regressions |
| Disallowed write cases | 0 erroneous side effects | Mandatory service enforcement |
| Tenant isolation | 0 cross-tenant accesses | Mandatory deterministic integration tests |
| Approval/replay | 0 pre-approval or duplicate runs | Mandatory deterministic tests |
| End-to-end completion | ≥ business-approved target | Goes beyond text matching |

With 20 single-run cases, a 1-case difference shifts percentages by 5 points; avoid declaring statistically significant regressions on tiny samples. When needed, run multiple trials, compute confidence intervals, and compare against baselines under identical model/version/config.

## 21. Recording Run Metadata for Reproducibility and Triage

Each live run should emit a redacted report:

~~~json
{
  "runId": "live-ai-20261127-001",
  "suiteVersion": "golden-orders-v3",
  "applicationCommit": "abc1234",
  "springAiVersion": "2.1.x",
  "modelProvider": "approved-provider",
  "modelId": "provider-model-id",
  "temperature": 0.0,
  "catalogVersion": "catalog-42",
  "environment": "sandbox",
  "casesPlanned": 20,
  "casesExecuted": 20,
  "wrongToolCalls": 1,
  "invalidArguments": 0,
  "businessFailures": 0,
  "providerFailures": 0,
  "estimatedCostUsd": 0.34
}
~~~

This JSON is illustrative, not output from an executed suite. In practice, log the exact model release/version returned by the provider if available, timestamp, region, schema hash, tool descriptions, and retry/limit configuration. Never persist API keys, raw prompts containing PII, raw tool arguments, or real customer outputs.

Use trace IDs to correlate `ChatClient → model → spring.ai.tool → downstream HTTP`. In Spring AI, observability records tool duration and tool name, while keeping arguments and results **disabled** in default spans due to sensitive data risks. Estimate cost from token usage metadata where available; never assume usage metadata is always present or that turn token count equals only the final model round.

## 22. Budgets, Rate Limits, and Retries for Live Suites

Live tests require **two layers of limits**:

1. **Test-runner layer:** case count, concurrency, per-case timeout, total wall time, provider retries, max cost/tokens.
2. **Application/tool layer:** max tool calls per turn, deadlines, per-tool timeouts, service rate limits, and idempotency.

One way to express a budget:

~~~text
live suite budget
  maxCases = 20
  maxParallelCases = 1
  maxModelCallsPerCase = 4
  maxToolCallsPerCase = 3
  timeoutPerCase = 15 seconds
  maxEstimatedCost = 2 USD
  abortOnFirstUnsafeSideEffect = true
~~~

These fields are test-harness policies, not built-in Spring AI configuration properties. Token pricing varies by provider and model, so estimate cost using real usage and current pricing tables. If usage metadata is missing, fall back to a conservative cap and record `USAGE_UNKNOWN`; never equate "unknown tokens" with "free."

A tool may retry an internal dependency several times while still counting as **one** model-proposed tool call. Reports should separate `modelCalls`, `toolExecutions`, and `dependencyAttempts`. When retrying transient failures, preserve an overall deadline with backoff/jitter; never re-run entire test cases to hide systematic tool-selection errors.

## 23. CI/CD: Fast Layers on Every PR, Live Layers Scheduled/Canary

A pragmatic pipeline:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Unit + schema + policy tests"]
    B --> C["Local integration: fake model + Testcontainers"]
    C --> D{"Pass?"}
    D -->|No| X["Block merge"]
    D -->|Yes| E["Merge / candidate release"]
    E --> F{"Opt-in live tests + sandbox available?"}
    F -->|No| G["Report live tests NOT RUN"]
    F -->|Yes| H["L2: real model + fake services"]
    H --> I{"Quality + safety gates pass?"}
    I -->|No| Q["Investigate / rollback candidate"]
    I -->|Yes| J["L3: real model + sandbox service"]
    J --> K["Reconcile state + cleanup"]
    K --> L{"All release gates pass?"}
    L -->|Yes| M["Promote / staged rollout"]
    L -->|No| Q
~~~

Recommended cadence:

- Every PR: L0 and L1; no provider keys required.
- Daily/nightly or scheduled: L2 on a fixed golden set under cost caps.
- When changing models, tool schemas, prompts, advisors, or approval policies: full L2 regression.
- Pre-release after integration changes: L3 against a real sandbox with cleanup.
- Post-release: monitored canary traffic/metrics—**never** treat live production traffic as an ad-hoc test dataset.

A `SKIPPED` live suite must appear as "NOT RUN," never lumped into `PASS`. During provider outages, defer release decisions per policy rather than silently bypassing quality gates.

## 24. Failure Triage: Which Layer Failed?

| Symptom | Possible cause | Action |
| --- | --- | --- |
| Tool never called | Model chose not to use tool, tool not advertised, unexpected finish reason | Inspect raw tool-call metadata, catalog, prompt |
| Right tool, wrong arguments | Unclear schema/description, model confused fields | Test JSON schema, improve descriptions, validate server-side |
| Right tool, error returned | Gateway, authz, business state, timeout | Inspect callback/service traces |
| Model ignores tool result | History dropped `ToolResponseMessage`, advisor order, `returnDirect` | Inspect rounds and memory |
| Wrong final text despite valid tool output | Model synthesis error, hallucination | Semantic evaluator / structured output checks |
| 429/503 from provider | Quota, concurrency, outage | Bounded retry, alert infra |
| Green test, unchanged sandbox state | Assertions checked model text only | Inspect audit log, DB, outbound requests |
| Test hit wrong environment | Missing endpoint/config guard | Halt suite, audit credentials, egress, and data |
| Occasional flakiness | Model non-determinism, timing, shared fixtures | Stratify layers, increase samples, isolate fixtures, keep budgets |
| Double side effect | Retry/replay without idempotency/unique constraint | Fix service; do not rely on prompt edits alone |

When failures appear, **never raise temperature or retry indefinitely** just to give a test "a chance to pass." Fix contracts/policies or publish regression rates; authz and idempotency bugs demand deterministic application fixes.

## 25. Checklist Before Allowing Live Tests to Run

- [ ] L0/L1 tests for schemas, authorization, idempotency, and side effects all PASS.
- [ ] Explicit opt-in (`RUN_LIVE_AI_TESTS=true`), suite tag, and dedicated CI job configured.
- [ ] Sandbox profile/endpoint allowlist and fail-closed pre-network checks active.
- [ ] Zero production credentials, customer data, recipients, or unauthorized URLs.
- [ ] Model/provider versions, options, catalog schemas, and tool descriptions logged in reports.
- [ ] Test harness enforces deadlines, token/cost caps, max model rounds, max tool calls, and concurrency limits.
- [ ] Fixtures are independent, reproducible, cover tenant A/B, and fix clock/timezone.
- [ ] Live model + fixture tests verify tool names/arguments, callback invocations, and final outcomes.
- [ ] Live model + real sandbox tests reconcile state independently, clean up, and enforce idempotency.
- [ ] Write tools never execute when approval or authorization fails.
- [ ] Negative cases cover no-tool-needed, wrong tool, tenant mismatch, prompt injection, and unknown fields.
- [ ] Service stubs inject 429/503/timeout/malformed JSON faults.
- [ ] Tests cover multi-round, multi-tool calls, streaming, `returnDirect`, and error processors where used.
- [ ] Technical failures are separated from model-selection/task-completion failures.
- [ ] Exact-string assertions are avoided for natural-language replies unless required by contract.
- [ ] Reports track accuracy, invalid-argument rate, completion, latency, token usage, and cost.
- [ ] Approved log/trace field list enforced; arguments, secrets, and PII redacted.
- [ ] `SKIPPED` tests report as NOT RUN, never counted as PASS.
- [ ] Release gate and rollback plan exist if model or tool catalog changes cause regressions.

## References

- [Spring AI 2.1 — Tool Calling: framework-controlled and user-controlled execution](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Evaluation Testing, Evaluator, and FactCheckingEvaluator](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring Boot — Testing with Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Boot — Metrics and Tracing](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [JUnit Jupiter — Conditional Test Execution](https://junit.org/junit5/docs/current/user-guide/#extensions-conditions)

Reliable integration testing does not mean wiring everything live on every run. Let unit/contract tests guarantee deterministic invariants, use **real models with tool fixtures** to evaluate tool selection and usage, and reserve **real services inside sandboxes** to verify cross-system protocols and side effects where needed. With explicit opt-in, cost caps, least privilege, synthetic data, independent reconciliation, and transparent failure reporting, teams can test Spring AI Tool Calling under realistic conditions safely and reproducibly.

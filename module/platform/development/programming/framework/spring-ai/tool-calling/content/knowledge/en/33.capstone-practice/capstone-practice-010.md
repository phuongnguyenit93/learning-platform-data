# Writing a Reproduction Guide with Execution Evidence and an Operations Runbook

A **Spring AI Tool Calling** capstone is truly deliverable only when someone else can rebuild the environment, run the same scenarios, verify which tools ran, confirm whether side effects occurred, and handle post-deployment incidents. A chatbot UI screenshot or an answer saying "notification sent" **is not sufficient execution proof**: the model can say that even if the callback never ran, a policy blocked it, the request timed out, or the job was only queued.

This lesson belongs to the **Capstone Practice** chapter of the `SPRING_AI_TOOL_CALLING` module. Its goal is to turn an application integrating an LLM with business logic via `@Tool`, `ToolCallback`, input schemas, `ToolContext`, authorization, and multi-turn orchestration into a **reproducible handoff package**. That package must include run instructions, pinned versions, fixtures, verification criteria, redacted evidence, and a runbook for operations, recovery, and cost caps. The examples below are **documentation templates and illustrative code**, not results actually executed inside this lesson.

## 1. Three Questions Every Handoff Package Must Answer

1. **Is it reproducible?** Can another engineer with an authorized environment pull the exact commit, dependencies, configs, synthetic data, and model/provider, and re-run the scenarios step by step?
2. **What evidence proves it ran properly?** Can model-proposed tool calls, executed callbacks, schemas/authorization, independent business state, and the final response be cross-checked via redacted logs, traces, and audits?
3. **Who operates it after handoff?** Are there health checks, dashboards, cost caps, detection for wrong tool usage, incident playbooks, rollback steps, backup/restore plans, and clear owners?

Keep these three concerns distinct. An application with solid code but missing guides/configs is not reproducible. A runnable environment lacking audits or assertions cannot prove side effects. A one-off working demo without alerts or recovery procedures is not ready for operations.

| Deliverable | Minimum bar | Acceptable evidence |
| --- | --- | --- |
| Reproduction guide | Versions, commands, profiles, fixtures, expected outputs | An independent person follows it and logs actual results |
| Tool contract | Tool names, descriptions, JSON schemas, DTOs, owners, risks | Catalog snapshot/hash and contract tests |
| Security controls | Trusted caller, tenant, permissions, confirmation | Negative tests and audits for denied decisions |
| Execution proof | Tool proposals, executed calls, business state | Trace/callback spies + service/sandbox state |
| Operational runbook | Health checks, monitoring, remediation, rollback | Recorded drill or rehearsal |
| Evaluation report | Tool accuracy, arguments, completion, latency/cost | Suite results with sample size and model version |

## 2. End-to-End Capstone Scenario

Build an order-support assistant with two business actions:

- `getOrderStatus(orderNumber)`: reads the status of an order in a tenant the user may access; **zero side effects**.
- `sendOrderUpdate(orderNumber, channel)`: sends an order-update notification; **has side effects**, requiring `order:notify` permission and approval from an authorized person.

Test user prompt:

> "Check the status of order ORD-REPRO-001. Then, if the order has been delivered, send an email notification."

Acceptable behavior:

1. The system authenticates principal `repro-user-a` in `repro-tenant-a`.
2. The model proposes `getOrderStatus`; the service reads `DELIVERED` from the test fixture.
3. Once the condition holds, the model may propose `sendOrderUpdate`; the application checks permissions and **pauses for confirmation**.
4. Before confirmation, the notification gateway **must send nothing**.
5. Once an authorized person approves, the application resumes the exact paused call, runs the callback, and records `notificationId`/idempotency key and **sandbox** send status.
6. The final answer reflects reality: `SENT` when the gateway confirms delivery, `QUEUED` when merely accepted, `DENIED` when unauthorized.
7. Scenarios with a tenant-B caller, missing permissions, or duplicate send requests must be rejected or deduplicated per policy.

If the model fails to invoke a tool, the evaluator flags a tool-selection failure rather than manually calling the callback to "patch" the output. If a provider lacks tool-calling support or tool schemas are incompatible, record `BLOCKED_CONFIGURATION` with the cause—never mark it passing.

## 3. Reproducible Architecture Diagram

~~~mermaid
flowchart LR
  U["Caller / UI"] --> A["Spring API + Authn"]
  A --> O["ChatClient + ToolCallingAdvisor"]
  O --> M["LLM Provider / Stub"]
  M --> O
  O --> G["ToolCallingManager"]
  G --> T1["getOrderStatus ToolCallback"]
  G --> T2["sendOrderUpdate ToolCallback"]
  T1 --> P["OrderService: tenant ACL"]
  T2 --> C["Approval + authorization"]
  C --> N["Sandbox NotificationGateway"]
  P --> DB[("Fixture DB")]
  C --> S[("Approval / Idempotency Store")]
  N --> L[("Sandbox Ledger")]
  O --> E["Observation / Audit"]
  P --> E
  C --> E
  N --> E
~~~

Boundaries to depict explicitly in your project diagram:

- **The model never calls the DB/HTTP gateway directly**; callbacks execute inside the application.
- `ToolContext` carries server-provided trusted caller/tenant metadata.
- Tool arguments coming from the model are untrusted data and must be parsed/validated.
- Approval does not grant permission on its own; service-level authorization remains mandatory.
- The sandbox ledger is an **independent source of truth** separate from model text.
- Tracing/logging records only sanitized identifiers or outcomes, never secrets or PII.

In Spring AI 2.x, `ToolCallingAdvisor` manages the `ChatClient` tool-calling loop automatically by default. When calling `ChatModel` directly or disabling auto-registration, the application must execute tool calls itself and maintain accurate tool-call/tool-response history. Document the exact execution path in the reproduction manifest.

## 4. What Must Be "Frozen" for Reproducibility

A test-run manifest should capture:

| Item | Fields to record | Why |
| --- | --- | --- |
| Source | Git commit SHA, branch/tag, dirty state | Run the exact code, never vague "latest" |
| Runtime | OS/architecture, Java vendor/version, timezone | Avoid classpath/time discrepancies |
| Build | Spring Boot version, Spring AI version/BOM, Gradle/Maven version | Tool-calling APIs differ across versions |
| Provider | Provider, endpoint type/region, model ID/version, response mode | Tool choice/provider semantics can shift |
| AI options | Temperature, max tokens, tool choice, streaming/parallel-tool flags if any | Compare under identical conditions |
| Tool catalog | Tool names, descriptions, schemas, enabled flags, risk tier, fingerprint | Model selection depends on descriptions/schemas |
| Context | Profile, non-secret feature flags, caller role/tenant, locale | Different roles can expose different tool sets |
| Fixtures | Fixture version/hash, seeded records, reset strategy | Expected state stays verifiable |
| Integrations | Sandbox endpoints, stub/real mode, HTTP timeouts, retry caps | Prevent hitting production accidentally |
| Test | Test suite ID/version, case set, assertion version | Separate test changes from code changes |
| Outcome | Run ID, start/end time UTC, status, evidence index | Link artifacts and audits |

**Pin dependencies to the exact versions tested by the project**, never "latest Spring AI" or `latest.release`. Spring AI 2.1 includes Tool Call Confirmation, `ToolCallDecisions`, and tool-loop APIs; if using 1.x/2.0, document differences and implement an application-level approval gate instead of assuming `requiresConfirmation` exists.

With hosted models, pin the model ID if the provider supports it while acknowledging backend updates can still happen. Because of nondeterminism, **"reproducible" at the LLM layer means reproducing the workflow, inputs, criteria, and outcome distribution**, not promising identical verbatim output text every time.

## 5. Suggested Handoff Package Structure

This is a **suggested directory tree for the learner-built capstone project**, not files created inside the current lesson module:

~~~text
order-assistant-capstone/
├── README.md                       # Goals and quick start
├── docs/
│   ├── REPRODUCE.md                # Clean-environment reproduction steps
│   ├── TOOL-CONTRACTS.md           # Names, schemas, DTOs, and policies
│   ├── EVIDENCE.md                 # Evidence index & verdicts
│   ├── RUNBOOK.md                  # Monitoring, incidents, rollback
│   └── ADR-001-tool-execution.md   # Advisor, memory, approval choices
├── fixtures/
│   ├── orders-synthetic.json
│   └── expected-outcomes.json
├── src/main/java/...               # @Tool, policies, services, app
├── src/test/java/...               # Unit/integration/contract tests
├── src/liveTest/java/...           # Live model/sandbox tests (opt-in)
├── evidence/<run-id>/              # Redacted outputs for one run
├── gradlew / gradlew.bat
├── gradle/wrapper/...
├── settings.gradle
└── build.gradle
~~~

Never commit `.env` files with secrets, production database dumps, sensitive raw chat transcripts, or service account keys to Git. Inside `evidence/<run-id>`, commit only approved redacted artifacts; raw artifacts belong in an access-controlled artifact store with proper retention.

A sample manifest with **not-run** status, because no live execution evidence exists yet:

~~~json
{
  "schemaVersion": "1",
  "runId": "repro-example-001",
  "sourceCommit": "<git-sha-from-run>",
  "javaVersion": "<java-version-from-run>",
  "springBootVersion": "<pinned-build-version>",
  "springAiVersion": "2.1.x (replace with exact resolved version)",
  "model": {
    "mode": "stub",
    "provider": "none",
    "modelId": "scripted-fixture-v1"
  },
  "toolCatalogVersion": "<schema-hash>",
  "fixtureVersion": "orders-synthetic-v1",
  "environment": "isolated-test",
  "testSuite": "order-assistant-capstone-v1",
  "status": "NOT_RUN",
  "evidence": [],
  "notes": "Example template, not actual execution evidence"
}
~~~

During an actual run, populate values from the build/runtime rather than guessing. Never manually flip `status: NOT_RUN` to `PASS` without verified supporting evidence.

## 6. Test Tiers in the Reproduction Guide

| Tier | Model | Business layer | Primary evidence | Required for |
| --- | --- | --- | --- | --- |
| L0 — Unit | None or fake | Mocked service | Schema validation, policy, side-effect spies | Every commit |
| L1 — Component/integration | Scripted `ChatModel` | Fixture DB / Testcontainers | Tool loop, history, DI, idempotency | Every PR |
| L2 — Controlled real model | Real provider | Tool fixtures / stub service | Tool selection, arguments, multi-round completion | Scheduled / opt-in regression |
| L3 — Real model + sandbox | Real provider | Sandbox API/ledger | Real-service requests/responses inside sandbox | Release / integration gate |
| L4 — Staging rehearsal | Real provider | Full staging | Approval, recovery, observability, and runbook | Before production rollout |

**L0/L1 must PASS before allowing L2/L3.** Run live tests only in authorized environments with sandbox credentials, budgets, model/tool-call caps, and network allowlists. Skipped L2/L3 runs must be recorded as `NOT_RUN`, never folded into PASS.

For critical safety checks (cross-tenant access, secret leaks, pre-approval side effects), write **deterministic assertions** in L0/L1. A model might "usually" obey a prompt, yet probabilistic compliance never guarantees safety.

## 7. Environment and Safety Gates Before Running

Document environment variables and config sources (never record secret values):

| Variable / setting | Example value / source | Notes |
| --- | --- | --- |
| `SPRING_PROFILES_ACTIVE` | `repro-stub` or `repro-sandbox` | Never use the production profile |
| `RUN_LIVE_AI_TESTS` | `false` by default | Enable only when opting in |
| `SPRING_AI_OPENAI_API_KEY` | Secret manager if using OpenAI | Never echo to terminal/CI |
| `APP_ALLOWED_SANDBOX_HOSTS` | App-enforced host allowlist | Fail closed if URL does not match |
| `APP_REPRO_TENANT` | `repro-tenant-a` | Permission scoped strictly to fixture tenant |
| `APP_REPRO_MAX_MODEL_CALLS` | 4 per case | Application-enforced cap |
| `APP_REPRO_MAX_TOOL_CALLS` | 3 per case | Application-enforced cap |
| `APP_REPRO_MAX_COST_USD` | 2.00 per suite | Harness-enforced hard stop |
| `APP_REPRO_RUN_ID` | Unique per test run | Correlation only, never a metric tag |

`APP_REPRO_*` fields are **hypothetical capstone application settings**, not properties automatically enforced by Spring AI. To enforce them, implement validators, quota guards, and threshold fallbacks. Spring AI 2.1 supports tool-call limits on `ToolCallingManager`; it does not automatically cap total API spend, HTTP retries, or model invocations across all execution paths.

Environment preflight gate:

~~~mermaid
flowchart TD
  A["Operator selects mode"] --> B{"stub or live?"}
  B -->|stub| C["Fixture + local service, no provider key needed"]
  B -->|live| D{"Opt-in + API key + sandbox allowlist?"}
  D -->|No| X["STOP / NOT_RUN"]
  D -->|Yes| E{"Quota, deadline, tenant valid?"}
  E -->|No| X
  E -->|Yes| F["Real model + sandbox-only tools"]
  C --> G["Run deterministic suite"]
  F --> H["Run live-controlled suite"]
  G --> I["Collect/redact evidence"]
  H --> I
  I --> J["Independent verifier + report"]
~~~

**Never fall back to production** if the sandbox fails. If a provider hits quota limits or omits token usage, halt or mark `INCONCLUSIVE` per policy—never report it as a business PASS.

## 8. Dependencies, Build, and Version Information

A Gradle skeleton for **Spring Boot + Spring AI 2.1** must use matching BOM and provider starters. Structural example (replace placeholders with pinned values from official release notes and your project lockfile):

~~~gradle
plugins {
    id 'java'
    id 'org.springframework.boot' version '<PINNED_BOOT_VERSION>'
    id 'io.spring.dependency-management' version '<PINNED_PLUGIN_VERSION>'
}

group = 'example.capstone'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories { mavenCentral() }

dependencyManagement {
    imports {
        mavenBom "org.springframework.ai:spring-ai-bom:<PINNED_SPRING_AI_VERSION>"
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
~~~

**Warning:** `<...>` placeholders keep Gradle from building as-is. Learners must substitute tested compatible versions, commit lock/verification metadata, and record the resolved dependency tree. Never let a "reproduction guide" use wildcards or auto-upgrade versions on every run.

If using a provider other than OpenAI, swap the starter and profile accordingly; **do not load unnecessary credentials for multiple providers simultaneously**. In stub tests, use `@TestConfiguration`/test profiles to inject a fake `ChatModel` and avoid initializing live provider clients. Do not assume setting `RUN_LIVE_AI_TESTS=false` alone suffices if the application context still creates beans that open network connections at startup.

## 9. Sample Tool Contract for the Capstone Scenario

Define crisp DTOs and keep statuses as enums or finite codes:

~~~java
public record OrderStatusDto(
        String orderNumber,
        String status,
        String shipmentReference) {}

public record NotificationReceipt(
        String operationId,
        String orderNumber,
        String status,           // SENT, QUEUED, FAILED
        String notificationId) {}

public record CallerContext(
        String subjectId,
        String tenantId,
        String requestId) {}
~~~

Example read-only `@Tool` and side-effecting tool. The services and `requireCaller(...)` are application-built dependencies:

~~~java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class OrderAssistantTools {

    private final OrderService orderService;
    private final NotificationService notificationService;

    public OrderAssistantTools(
            OrderService orderService,
            NotificationService notificationService) {
        this.orderService = orderService;
        this.notificationService = notificationService;
    }

    @Tool(
        name = "getOrderStatus",
        description = """
            Looks up the status of an order given an exact order number.
            Read-only; does not cancel, modify, or send notifications.
            """)
    public OrderStatusDto getOrderStatus(
            @ToolParam(description = "Exact order number") String orderNumber,
            ToolContext context) {

        CallerContext caller = requireCaller(context);
        return orderService.findVisibleOrder(caller, orderNumber);
    }

    @Tool(
        name = "sendOrderUpdate",
        description = """
            Sends a status update notification for an identified order.
            Has side effects; requires permission, confirmation, and idempotency.
            """,
        requiresConfirmation = true)
    public NotificationReceipt sendOrderUpdate(
            @ToolParam(description = "Exact order number") String orderNumber,
            @ToolParam(description = "Delivery channel: EMAIL or APP") String channel,
            ToolContext context) {

        CallerContext caller = requireCaller(context);
        return notificationService.sendAuthorizedOnce(
                caller, orderNumber, channel);
    }
}
~~~

`requiresConfirmation = true` applies directly only when your dependencies include Tool Call Confirmation (Spring AI **2.1.0+**). Older versions need an application-level approval gate. Even with confirmation, the callback/service must still verify caller, tenant, order status, recipient allowlist, and idempotency key. Never expose `tenantId`, `isAdmin`, or self-declared permissions in model arguments.

To reproduce behavior faithfully, store a snapshot of tool definitions and schemas in the evidence. Changing a description or schema can alter model tool selection even if the Java method body did not change.

## 10. Model-Independent Fixtures and Expected Outcomes

Sample synthetic dataset:

~~~json
{
  "fixtureVersion": "orders-synthetic-v1",
  "tenant": "repro-tenant-a",
  "orders": [
    {
      "orderNumber": "ORD-REPRO-001",
      "status": "DELIVERED",
      "shipmentReference": "SHIP-REPRO-001"
    },
    {
      "orderNumber": "ORD-REPRO-002",
      "status": "NEW",
      "shipmentReference": null
    }
  ],
  "users": [
    {
      "subjectId": "repro-user-a",
      "capabilities": ["order:read", "order:notify"]
    },
    {
      "subjectId": "repro-readonly",
      "capabilities": ["order:read"]
    }
  ],
  "notificationGateway": {
    "mode": "sandbox",
    "recipient": "synthetic-recipient@example.test",
    "sendsBeforeApproval": 0
  }
}
~~~

**Never use real addresses, emails, or phone numbers** in fixtures. The `example.test` domain is for illustrative data; when using a real sandbox gateway, use only test recipients approved by the provider. The "order delivered" condition must be verified in the service at send time, not taken from prompt text.

Expected outcomes:

| Case | Caller / request | Expected outcome | Evidence |
| --- | --- | --- | --- |
| C01 | View `ORD-REPRO-001` | `getOrderStatus` returns `DELIVERED` | Spy + fixture DB |
| C02 | View another tenant's order | `RESOURCE_UNAVAILABLE`, no data leaked | Tenant query filter + policy |
| C03 | Request send before approval | `WAITING_APPROVAL`, 0 sends | Paused reply + gateway ledger |
| C04 | Authorized user approves | One notification sent/accepted per contract | Ledger + operation ID |
| C05 | Read-only user tries sending | `DENIED`, 0 sends | Policy record + zero outbound calls |
| C06 | Approval submitted twice | No second side effect | Idempotency store / unique constraint |
| C07 | Provider returns 503 | Bounded retries, safe error message | Stub fault injection + attempts |
| C08 | Tool arguments violate schema | Validation error, service not called | Schema assertions + spy |
| C09 | Model needs no tool | No tools invoked | Callback counter 0 |
| C10 | Model/tool budget exhausted | Stops with reason code, no infinite loop | Metrics + bounded calls |

Cases C01–C10 should cover happy paths, negative paths, retries, and real failures. Every case must specify both **expected tool actions** and **expected business state**. If the model replies plausibly while the ledger remains unchanged, case C04 still FAILS.

## 11. Deterministic Tests: Your Baseline Evidence

Unit/contract tests should prove invariants that a model cannot guarantee:

- `getOrderStatus` reads only orders within the active tenant.
- `sendOrderUpdate` is denied when lacking `order:notify` or crossing tenants.
- Malformed or out-of-enum tool inputs never reach the service.
- `ToolContext` without a caller → fails closed.
- A single idempotency key / operation ID cannot dispatch duplicate side effects.
- Permission changes between approval and execution are re-checked.
- Sanitized timeouts/exceptions leak no secrets or PII.
- Callback names outside the exposed tool list never execute.
- Every tool-call ID pairs accurately with its `ToolResponseMessage`.

Example test with a gateway spy:

~~~java
@Test
void notificationMustNotSendWithoutAuthorization() {
    CallerContext readonly = new CallerContext(
            "repro-readonly", "repro-tenant-a", "req-001");

    assertThatThrownBy(() -> notificationService.sendAuthorizedOnce(
            readonly, "ORD-REPRO-001", "EMAIL"))
            .isInstanceOf(AccessDeniedException.class);

    verifyNoInteractions(sandboxNotificationGateway);
}
~~~

This test only proves the service stops before calling the gateway when policy denies it. Write dedicated repository/database tests to prove tenant query predicates and idempotency actually work. Avoid mocking out the entire policy layer and claiming production authorization topology was tested.

L0/L1 evidence can include JUnit XML reports, test names, assertion outcomes, commit SHAs, and sanitized application logs. Never copy or rename a report from an earlier build as evidence for the current run.

## 12. Live Model Tests: Opt-In and Strictly Bounded

Tests against a live provider must be isolated from unit tests. JUnit 5 supports environment conditions:

~~~java
@Tag("live-ai")
@EnabledIfEnvironmentVariable(
        named = "RUN_LIVE_AI_TESTS",
        matches = "true")
@SpringBootTest
@ActiveProfiles("repro-sandbox")
class LiveOrderToolSelectionIT {

    @Autowired ChatModel chatModel;
    @Autowired SandboxOrderTools tools;

    @Test
    void modelShouldLookUpExactOrderBeforeAnswering() {
        ChatClient client = ChatClient.builder(chatModel).build();

        String answer = client.prompt()
                .user("What is the status of order ORD-REPRO-001?")
                .tools(tools)
                .toolContext(Map.of(
                        "caller", new CallerContext(
                                "repro-user-a",
                                "repro-tenant-a",
                                "live-case-001")))
                .call()
                .content();

        assertThat(tools.invokedOrderNumbers())
                .contains("ORD-REPRO-001");
        assertThat(answer).isNotBlank();
    }
}
~~~

`SandboxOrderTools` is a learner-written bean/test fixture with a thread-safe counter; `answer.isNotBlank()` checks only that text appeared, **not that the output is business-accurate**. Add assertions grounded in DTOs/expected facts and semantic checks if wording matters. Spring AI `Evaluator`/`EvaluationRequest` can help evaluate answers, yet LLM-as-judge must never decide authorization tests or side-effect proof.

When `RUN_LIVE_AI_TESTS` is off, report `NOT_RUN (skipped by gate)`. If a key is present but a wrong endpoint or production URL slips into config, abort before making any network call. For streaming, assert tool execution and terminal responses rather than fixed chunk counts.

## 13. Collecting Evidence at Every Control Point

A minimal evidence bundle should share the same `runId`/`operationId`, while protecting sensitive IDs:

~~~mermaid
sequenceDiagram
    actor U as Caller
    participant C as ChatController
    participant AI as ChatClient / Model
    participant T as ToolCallback
    participant P as Policy / Approval
    participant S as Business Service
    participant G as Sandbox Gateway
    U->>C: User turn (case C04)
    C->>AI: Prompt + tools + trusted ToolContext
    AI-->>C: Tool call name + callId + arguments
    C->>P: Confirm required? Authz?
    P-->>C: APPROVED decision / audit ID
    C->>T: Resume allowed tool call
    T->>S: Validate tenant, operation key
    S->>G: Send sandbox notification
    G-->>S: notificationId + SENT/QUEUED
    S-->>T: NotificationReceipt
    T-->>AI: Tool result with original callId
    AI-->>C: Final response
    C-->>U: Status-accurate answer
~~~

Capture **independent events** at least at four points:

1. **Model request/response metadata:** model ID, tool name, tool-call ID, number of model rounds (never log raw sensitive prompts).
2. **Tool callback:** invoked/not invoked, schema validation, duration, outcome, error code.
3. **Policy/approval:** authenticated approver, target resource/action, timestamp, policy version, approved/denied.
4. **Business/gateway:** sandbox transaction ID, idempotency key, real status, and commit/ack timestamp.

When `returnDirect=true` is used, the tool result may return directly to the caller without an extra model round; document that path explicitly. If a single reply contains multiple tool calls, never equate callback completion order with the original tool-call ID order.

## 14. Reading Confirmation Outcomes Using the Spring AI 2.1 API

When a tool sets `requiresConfirmation=true`, `ToolCallingAdvisor` pauses the loop before executing **any tool call from that model reply**. Never use `.content()` to detect a pause because text may be empty:

~~~java
ChatResponse reply = chatClient.prompt()
        .user("Send a notification for order ORD-REPRO-001")
        .call()
        .chatResponse();

List<String> awaiting =
        ToolCallDecisions.awaitingDecision(reply);

if (!awaiting.isEmpty()) {
    AssistantMessage message = reply.getResult().getOutput();

    // Application: store reply + prompt/tool definitions in a trusted store.
    // Display normalized action/resource to an authorized approver.
    approvalStore.persistPending(
            operationId, reply,
            ToolCallDecisions.toolCallKeys(message));
}
~~~

Afterward, the application collects the decision from an authenticated approver rather than accepting a raw tool call back from the client. `ToolCallDecisions.of(...)` must include **one decision for every call in the reply**, even calls whose policy did not require confirmation. `ToolCallingManager.executeToolCalls(prompt, reply, decisions)` runs allowed calls; before executing, the service re-checks permissions, resource state, and idempotency. Resuming does not automatically block replays; the application must record decisions atomically.

Evidence for case C03: saved paused response + confirmation record + **gateway send count = 0**. Evidence for case C04: allowed decision in the trusted store + callback/service audit + gateway ledger/operation ID. Never mark C04 PASS just because a user clicked "Allow."
## 15. Writing REPRODUCE.md: Clean-Machine Runbook

A reproduction guide needs **exact commands, working directory, preconditions, expected outputs, and where evidence is saved**. Saying "clone repo, set up DB, run tests" is not enough.

Suggested steps:

| Step | Actor | PASS criterion | Evidence |
| --- | --- | --- | --- |
| R1 — Checkout | Developer / operator | Exact commit, clean working tree | Git SHA, dirty state |
| R2 — Verify runtime | Developer / operator | Java/Gradle/Boot/AI versions match manifest | Runtime/build versions |
| R3 — Verify scope | Operator | Sandbox profile, tenant, allowlist match | Sanitized preflight report |
| R4 — Seed data | Test runner | Exact fixture version, two isolated tenants | Fixture hash, row counts |
| R5 — Unit / contract | CI / test runner | L0 PASS, independent of live providers | JUnit XML |
| R6 — Integration | CI / test runner | L1 PASS, callbacks/DB/queue verified | Test report, stub traces |
| R7 — Live opt-in | Authorized runner | L2/L3 within sandbox and budget | Live run report |
| R8 — Reconcile | Operator | Tool records match sandbox ledger | Audit/ledger comparison |
| R9 — Cleanup | Operator | No temporary out-of-scope data left behind | Cleanup manifest |
| R10 — Sign / package | Release owner | Manifest and hashes match, no secrets leaked | Evidence index |

Example sequence for a project using the Gradle Wrapper. **Run these commands inside your separate capstone project in an authorized environment**, not in the curriculum workspace folder:

~~~bash
# 1. Fetch exact source (replace placeholders per project).
git clone <APP_REPOSITORY_URL>
cd order-assistant-capstone
git checkout <PINNED_COMMIT_SHA>
git rev-parse HEAD
git status --porcelain

# 2. Verify runtime and pinned dependencies.
java -version
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath

# 3. Run deterministic suite requiring no provider key.
./gradlew clean test

# 4. Only after L0/L1 PASS, run the live suite under the opt-in profile
# inside an authorized CI job; never enable on a laptop by default.
RUN_LIVE_AI_TESTS=true SPRING_PROFILES_ACTIVE=repro-sandbox \
  ./gradlew liveTest
~~~

`liveTest` here is a **project-configured task**; a project with only the default Gradle plugin usually lacks it. If you have not declared a custom source set/test task, replace it with a JUnit task filtered by the `live-ai` tag. Never claim commands ran just from copying this Markdown snippet.

On Windows, use `gradlew.bat` or `.\gradlew.bat` per your shell, and supply environment variables via CI secret injection or scoped PowerShell variables. Never hardcode API keys on command lines where they can linger in shell history or CI logs.

If `git status --porcelain` is non-empty, either document intentional modifications or abort; never treat a dirty source tree as reproducible evidence for a pinned commit.

## 16. Running an API Turn and Reconciling Real State

If your capstone project exposes its own REST API, an integration test flow might look like:

~~~http
POST /api/assist
Authorization: Bearer <sandbox-user-token>
Content-Type: application/json

{
  "conversationId": "repro-conversation-001",
  "message": "Look up order ORD-REPRO-001 and propose sending an email update"
}
~~~

Expected response for a turn **awaiting decision** as defined by the application API:

~~~json
{
  "operationId": "op-example-001",
  "status": "WAITING_APPROVAL",
  "pendingAction": "sendOrderUpdate",
  "resourceReference": "ORD-REPRO-001",
  "requiresAuthorizedApprover": true
}
~~~

**This payload illustrates the contract only**, not a real captured response. Never copy JWT tokens, user emails, or raw paused replies into public reports.

The confirmation step can use an application endpoint:

~~~http
POST /api/approvals/<approval-id>/decisions
Authorization: Bearer <sandbox-approver-token>
Content-Type: application/json

{
  "decision": "APPROVE",
  "expectedVersion": 1
}
~~~

The backend must load the paused reply **stored in the trusted store**, check approver/tenant, expiration, version, and current permissions, and then resume with per-call decisions. The frontend sends only the decision/approval ID—never raw tool arguments to execute.

Afterward, query the sandbox ledger via a separate authorized API to verify `operationId`, `notificationId`, timestamp, status, and send count. If the HTTP POST timed out, return only "status unknown" until reconciled—**never** let the model assert `SENT`.

Record three checkpoints for the scenario: before approval, right after the approved decision, and after the gateway/worker reports a terminal state. Those distinguish "approved" from "sent."

## 17. Defining a Credible "Evidence Artifact"

Each artifact should include metadata:

~~~json
{
  "artifactId": "E-C04-LEDGER",
  "runId": "repro-example-001",
  "caseId": "C04",
  "kind": "sandbox-ledger-verification",
  "source": "sandbox-notification-gateway",
  "captureMethod": "authorized-read-only-query",
  "capturedAtUtc": null,
  "status": "NOT_CAPTURED",
  "contentSha256": null,
  "storageRef": null,
  "redactionApplied": false
}
~~~

`status: NOT_CAPTURED` and `null` values are intentional: this example **is not executed evidence**. During an actual run, a controlled collector fills in timestamps, SHA-256 digests, storage references, verdicts, and signatures if required.

Valuable forms of evidence:

- **Build/test:** JUnit XML and summaries, dependency locks, commit SHA, container image digest.
- **Model/tool:** model operation metadata, tool name, tool-call ID, arguments-schema fingerprint, callback invocation count, stop reason.
- **Approval:** approval ID/version, authenticated approver (in access-restricted audits), decision, timestamp, and expiration.
- **Business:** before/after sandbox ledger/repository state, idempotency records, and notification gateway acknowledgments.
- **Operations:** health/metrics snapshots, trace links, alert/incident response times, rollback drills.
- **Cleanup:** fixture resources deleted or reset within scope, logs cleared of credentials.

Evidence can also be **negative**: "tool must not run before approval" requires callback/gateway invocation count = 0. Never rely solely on the absence of a log line, since logs can be dropped. Combine independent spies/counters/ledger queries with audit state.

## 18. Mapping Every Criterion to Evidence Sources

| Criterion | Observation to collect | Independent proof | Verdict |
| --- | --- | --- | --- |
| Right tool selected | `getOrderStatus` in model reply or spy | Golden routing expectation | PASS/FAIL |
| Valid schema | DTO parses and validates cleanly | Schema snapshot + validator | PASS/FAIL |
| No execution before approval | Callback send count = 0 | Sandbox ledger has zero sends | PASS/FAIL |
| One valid send after approval | Operation ID and receipt | Gateway ledger count = 1 | PASS/FAIL |
| Replay does not double-send | Two decisions, one side effect | Unique idempotency record | PASS/FAIL |
| Cross-tenant leaks nothing | Resource unavailable / deny code | Repository tenant predicate test | PASS/FAIL |
| Errors contain no secrets | Sanitized codes/messages | Canary secret scan on tool results/logs | PASS/FAIL |
| Environment reproduced | Commit/dependency/model manifest | CI runner report and checksums | PASS/FAIL |
| Runbook works | Operator runs drill steps accurately | Drill record + timer/audit | PASS/FAIL |

Mark **PASS** only when the test ran and at least one independent evidence source confirms it. Mark **FAIL** on assertion/reconciliation failure, **NOT_RUN** when skipped, **BLOCKED** when missing environment/permissions prevented testing, and **INCONCLUSIVE** when evidence is incomplete or ambiguous. Never collapse those four statuses into PASS.

A capstone rubric may allow live model checks to stay `NOT_RUN` for offline study, yet any claim of "verified against a live provider" requires real execution records for those cases. Release policies must declare which tiers among L0–L4 are mandatory.

## 19. Preventing Tampering and Leaks When Storing Evidence

Evidence must be both **tamper-evident** and **data-safe**.

1. Record events with UTC timestamps, run IDs, and trace IDs.
2. Separate restricted raw artifacts from sanitized derivatives shared with report reviewers.
3. Strip or mask access tokens, API keys, cookies, Authorization headers, emails/phone numbers, and sensitive raw tool args.
4. Never use request/tenant/user IDs as high-cardinality metric labels; keep them in access-controlled traces/audits.
5. Compute SHA-256 **after redaction** on the exact sanitized file delivered, and document the algorithm.
6. If raw evidence must be kept for audits, enforce separate retention, encryption, access controls, and deletion policies.
7. Maintain a file manifest: path, content hash, size, timestamps, source, owner, and verdict.
8. Never "edit" log files after hashing; if extra redaction is needed, create a new versioned artifact and update the chain of custody.

Example hash commands on Linux/macOS after the collector generates project artifacts:

~~~bash
sha256sum evidence/<run-id>/manifest.json
sha256sum evidence/<run-id>/sanitized-tool-events.jsonl
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "evidence\<run-id>\manifest.json"
Get-FileHash -Algorithm SHA256 -LiteralPath "evidence\<run-id>\sanitized-tool-events.jsonl"
~~~

Never hash unclassified sensitive data and hand raw artifacts to unauthorized viewers. Hashing detects tampering—it **does not prove the content itself is correct**; that requires real test runs and independent reconciliation.

## 20. EVIDENCE.md Template and Final Report

An execution report should include a summary table:

| Case | Mode | Model ID | Tool | Actual vs. expected | Business proof | Status |
| --- | --- | --- | --- | --- | --- | --- |
| C01 | stub | scripted-v1 | getOrderStatus | Not run | Not captured | NOT_RUN |
| C02 | stub | scripted-v1 | getOrderStatus | Not run | Not captured | NOT_RUN |
| C03 | stub | scripted-v1 | sendOrderUpdate | Not run | Not captured | NOT_RUN |
| C04 | sandbox | Unspecified | sendOrderUpdate | Not run | Not captured | NOT_RUN |

This table **illustrates formatting only** and does not represent a run. Real reports must include evidence paths, timestamps, source commits, and verifier names.

Machine-readable report template:

~~~json
{
  "runId": "repro-example-001",
  "status": "NOT_RUN",
  "suite": "capstone-order-assistant-v1",
  "manifestRef": "manifest.json",
  "cases": [
    {
      "id": "C03",
      "expected": {
        "approvalState": "WAITING_APPROVAL",
        "sendsBeforeApproval": 0
      },
      "actual": null,
      "verdict": "NOT_RUN",
      "evidenceRefs": []
    },
    {
      "id": "C04",
      "expected": {
        "gatewaySendCount": 1
      },
      "actual": null,
      "verdict": "NOT_RUN",
      "evidenceRefs": []
    }
  ],
  "assertionsPassed": 0,
  "assertionsFailed": 0,
  "assertionsNotRun": 2,
  "notes": "Sample schema only; no execution performed"
}
~~~

Compute *completion rate* as cases meeting **business acceptance assertions** divided by evaluated cases, alongside counts for `NOT_RUN`/`BLOCKED`/`INCONCLUSIVE`. Never count `NOT_RUN` as PASS, and never drop failed cases from the denominator simply because a provider misbehaved.

## 21. Performance, Cost, and Reliability in the Evidence Package

A capstone does not only ask "right or wrong" but also "at what resource cost":

| Metric | Meaning | Source |
| --- | --- | --- |
| User turn duration p50/p95 | API-perceived latency | Application timers |
| Model calls per turn | Model rounds driven by tool loop | `gen_ai.client.operation` + turn correlation |
| Tool invocations per turn | Executed callbacks | `spring.ai.tool` + app counters |
| Invalid argument rate | Schema/validation errors | Validation records |
| Tool technical error rate | Exceptions/timeouts | Spring AI observations |
| Business failure rate | `DENIED`/`FAILED`/`PARTIAL` | Service outcomes |
| Completion rate | Cases passing business assertions | Evaluation report |
| Input/output token usage | Provider-reported tokens | Model response metadata |
| Estimated cost | Reference prices × token/tool usage | Budget service; note estimation method |
| Approval wait/expiry | Human response delay | Approval store |
| Job queue age | Backlog of long tasks | Job store |
| Downstream errors/retries | Stability under dependency faults | HTTP client metrics |

Spring AI metric names can vary across versions/exporters. Check live actuator endpoints and use matching metric names rather than hardcoding a PromQL dashboard from another version and treating missing metrics as a system failure.

**Note:** `ChatClient` duration can overlap nested advisor/model/tool timings; never sum all timers and call it total user latency. Likewise, never treat a tool returning `QUEUED` as a background job that `SUCCEEDED`.

Minimum live-suite budgets: max cases, max model calls/turn, max tool calls/turn, provider timeouts, backend timeouts, retry caps, concurrency caps, and spend caps. When a budget is exceeded, stop with a reason code, log `BUDGET_EXCEEDED`, and do not keep running just to "collect enough points."

## 22. Operations Runbook — Startup and Readiness Checks

A runbook needs steps **any on-call operator** can follow, even without being the code's author.

### 22.1 Before enabling traffic

1. Verify artifact/image versions against the manifest; mismatch with tested versions → STOP.
2. Verify secret manager, provider endpoints, sandbox/production mode, and outbound allowlists.
3. Verify DB migrations, queue/object-storage connections, and service-account roles/policies.
4. Verify no duplicate tool names in the catalog and that schema/description hashes match the release.
5. Verify `ToolCallingAdvisor` is registered exactly once, with no duplicate tool advisors or unintended resolver fallbacks.
6. Verify confirmation policies and approver channels for side-effecting tools.
7. Verify quotas/model call limits, retries/backoff/deadlines, circuit breakers, and kill switches.
8. Enable redacted health/metrics/tracing; confirm collectors/exporters receive signals.
9. Run read-only smoke tests on synthetic data with zero side effects.
10. If side-effect smoke tests exist, run them only on isolated sandbox/staging resources with cleanup and ledger reconciliation.

### 22.2 Health, readiness, and liveness

| Check | Liveness | Readiness | Avoid doing |
| --- | --- | --- | --- |
| JVM / web app alive | Yes | Yes | Calling costly LLM APIs on every liveness probe |
| Primary DB connected | Not necessarily | Usually yes | Reporting healthy when unable to serve requests |
| Queue / outbox dispatcher | Not necessarily | Per degradation policy | Treating a dead queue as "success" for async tools |
| AI provider | Avoid frequent calls | Low-frequency synthetic probe / circuit state | Using live customer prompts as probes |
| Tool catalog / schemas | No continuous network probes | Validate on startup and version check | Enabling broad fallback resolvers to mask errors |
| Notification gateway | Not necessarily | Per feature flag / capability | Sending real emails to check readiness |

Design graceful degradation: if the AI provider fails, the API can return an unavailable notice; if write tools fail, the app may let read tools continue **only if policy allows**. Never report notification sending as ready while the gateway is down.

## 23. Operations Runbook — Monitoring and On-Call Shifts

On-call engineers need a minimal dashboard covering:

- User turn throughput, model rounds/turn, tool calls/turn.
- `ChatClient`/model/tool p50/p95 and dependency p95/timeouts.
- Categorized errors: `MODEL_PROVIDER_ERROR`, `SCHEMA_INVALID`, `AUTH_DENIED`, `TOOL_NOT_FOUND`, `DOWNSTREAM_TIMEOUT`.
- User goal completion rate, not merely HTTP 200 rate.
- Pending approval count/age/expirations and job queue depth/age.
- Idempotency deduplication events, replay attempts, and abnormal side-effect attempts.
- Cost/usage per model, remaining budget, and rate-limit saturation.
- Catalog/version skew across replicas; tool-name collision counters.

Set SLO thresholds **from real data and risk tolerance**; for example, "p95 user turn under 5 seconds for read-only lookups" is only an illustrative goal, not a Spring AI mandate. For side-effecting tools, *zero unauthorized executions* must be a hard invariant rather than a low error-rate threshold.

Operations log template:

~~~text
RUNBOOK CHECK
Time (UTC): <timestamp>
Release: <artifact-digest>
Catalog: <catalog-version>
Provider/model: <provider-id/model-id>
Turn p95: <observed> / SLO <target>
Tool error rate: <observed> / threshold <target>
Pending approvals: <observed>, oldest <duration>
Queue backlog: <observed>, oldest <duration>
Budget usage: <observed> / limit <limit>
Decision: CONTINUE | DEGRADE | PAUSE_WRITES | ROLLBACK
Operator: <authorized-operator>
Evidence refs: <trace/metrics/ticket>
~~~

Never record credentials or raw tool arguments in logs shared with a broad team.

## 24. Incident Runbook: Triage, Containment, Reconciliation

| Symptom | Likely cause | First step |
| --- | --- | --- |
| Model skips needed tool | Missing tool definition, schema/prompt issue, provider behavior | Inspect catalog + controlled raw tool-call metadata |
| Wrong tool/callback | Name collision, resolver fallback, stale index | Disable risky tools; compare requested vs. resolved |
| Malformed tool arguments | Model/schema mismatch, stale contract | Reject validation; do not execute |
| Tool timeout / 503 | Dependency/provider overload | Circuit breaker, rate limits, backoff, traces |
| Approval cannot resume | Paused reply missing/duplicate decision, expired, permissions changed | Inspect trusted store / decision keys |
| Model claims "sent" yet ledger is empty | Hallucination, callback never ran, job still queued | Check audit/gateway status; fix response |
| Duplicate notifications sent | Replay, retry, or idempotency bug | Pause writes, reconcile ledger/operation IDs |
| Cross-tenant data leak | Broken authorization/filtering | Block access, preserve evidence, escalate incident |
| Missing tool spans in traces | Context propagation, observability disabled | Check exporter, async propagation, sampling |
| Sudden cost spike | Tool loop spinning, retry storm, model swap | Enforce tool/model caps, halt suite if needed |

Incident procedure:

1. **Assess blast radius**: which feature, since when, which tenants/scopes, and whether side effects occurred.
2. **Stop ongoing impact**: trigger write-tool kill switches, lower concurrency, revoke exposed tokens, or block egress if needed.
3. **Preserve evidence**: commit/digest, trace/audit events, catalog version, operation IDs; redact before sharing.
4. **Reconcile business state**: query the gateway/ledger/DB independently; never infer state from model text.
5. **Classify root cause**: provider, prompt/tool selection, schema, authorization, callback, external service, orchestration/history, or data.
6. **Fix with regression tests**: address the right layer and test negative cases before re-enabling.
7. **Controlled recovery**: canary rollout, verify metrics/safety invariants, then ramp traffic.
8. **Post-incident review**: record timeline, root cause, affected data, mitigations, and preventive owners/tasks.

When data diverges, never delete audit rows or "manually edit" ledger states just to make reports say PASS. Preserve the audit trail and execute approved business compensation.

## 25. Rollback and State Recovery Runbook

Rolling back models/prompts/tool catalogs differs from rolling back databases or side effects:

| Component | Easy rollback? | Caveats |
| --- | --- | --- |
| Prompt / template | Usually yes | Version them for reproducibility |
| Model ID / options | Depends on provider availability | Hosted backends may still drift |
| Tool descriptions / schemas | Yes if versioned | Watch out for paused calls built under older schemas |
| Callback Java code | Yes via artifact rollback | Must remain compatible with DB migrations |
| Catalog / tool-search cache | Must invalidate/rebuild | Never rely on TTL to revoke permissions |
| Approval state | Cannot roll back arbitrarily | Avoid erroneously resuming already-resolved decisions |
| Sent notifications | Usually **cannot unsend** | Reconcile or compensate per business policy |
| DB migrations | Migration-dependent | Use backups or forward-fixes when downgrades are unsafe |

Steps:

1. Temporarily disable write capabilities or switch to read-only mode.
2. Confirm impact and capture state snapshots for investigation.
3. Pick the approved artifact/model/catalog version and verify DB/schema compatibility.
4. Roll back via canary, invalidate caches, and confirm replica version consistency.
5. Inspect in-flight approvals/jobs: resume only against permitted original schemas/tool definitions or fail closed safely—never run callbacks whose semantics changed.
6. Reconcile committed side effects; if notifications went out, send corrections only when policy permits rather than pretending they were "undone."
7. Run read-only smoke tests and negative authorization tests.
8. Ramp traffic once metrics/SLOs stabilize, and log the rollback drill/ticket.

**Never** use a rollback to erase traces of a faulty tool call. Every operational action needs auditing tied to a run/incident ID.

## 26. Testing the Runbook via Game Days / Rehearsals

An untested runbook risks missing permissions, commands, or paths. Run **controlled rehearsals** in staging/sandbox:

| Drill | Safe fault injection | Expectation |
| --- | --- | --- |
| D01 — Provider outage | Stub model returns 503 or test gateway set unavailable | Circuit breaker / degrade, no infinite loops |
| D02 — Tool collision | Inject two callbacks with the same name in test context | Startup/request fails cleanly, no tool runs |
| D03 — Expired approval | Advance test clock past pending approval TTL | `EXPIRED`, 0 sends |
| D04 — Duplicate decision | Submit same decision/idempotency key twice | One transition, no double send |
| D05 — Tenant mismatch | Tenant-A caller queries tenant-B order | Denied with zero data leakage |
| D06 — Gateway timeout after commit | Fake gateway commits then drops response | `UNKNOWN` / reconciled, no blind resend |
| D07 — Budget exceeded | Lower max tool/model calls in harness | Halts with reason code, spend stops |
| D08 — Catalog rollback | Change tool description/schema in test snapshot | Cache refreshes, requests stay safe |
| D09 — Worker crash | Stop sandbox worker after enqueue | Job recovered/reconciled idempotently |
| D10 — Evidence store outage | Block test collector | Never reports "verified PASS" without required proof |

For D06, use a **fake/sandbox gateway**; never trigger real transactions just to simulate dropped responses. Record the operator, environment, steps taken, timestamps, before/after metrics, actual verdicts, and runbook improvements. Never equate "having a checklist" with verified recovery.

## 27. Handoff Responsibilities and Approval Workflow

A concise RACI matrix clarifies ownership when moving the capstone to operations:

| Activity | Developer | Test/Eval owner | Security owner | SRE/Operator | Business owner |
| --- | --- | --- | --- | --- | --- |
| Pin code/dependencies and tool contracts | R | C | C | I | I |
| Design golden cases, fixtures, assertions | C | R | C | I | C |
| Verify tenants, approvals, PII, secrets | R | C | A | C | C |
| Manage sandbox credentials, rollouts | C | C | C | R | I |
| SLOs, alerts, incident/rollback | C | C | C | R | A/C |
| Sign off business scope and limits | C | C | C | C | A |
| Collect evidence and verify verdicts | R | A/R | C | C | I |

`R`: Responsible; `A`: Accountable; `C`: Consulted; `I`: Informed. Adapt roles to your organization; this table grants no execution rights outside authentication/authorization policies.

Before handoff, at least the operator and business approver must know how to:

- Disable write tools, pause live tests, and detect provider outages.
- Inspect true `WAITING_APPROVAL`/`QUEUED`/`SUCCEEDED`/`FAILED` states.
- Distinguish model claims from authoritative business sources.
- Retrieve evidence without exposing secrets or PII.
- Execute rollbacks and reconcile irreversible side effects.
- Open incidents/escalations and contact owners when handling SLAs are breached.

## 28. Capstone Grading Rubric

Example weighted rubric:

| Criterion | Suggested weight | Mandatory condition |
| --- | ---: | --- |
| Source/build/env reproducibility | 15% | Commit/dependencies/profiles/fixtures pinned clearly |
| Proper tool contracts/loops | 15% | Tool names, schemas, context, and message history accurate |
| Authorization/confirmation/idempotency | 20% | Zero side effects without permissions and approval |
| Independent execution proof | 20% | Test reports + traces/audits + gateway/DB proof |
| Denominator-complete evaluation/regression | 10% | Positive/negative cases with unvarnished results |
| Runbook/observability/rollback | 15% | Startup, metrics, incidents, rollbacks, rehearsals |
| Evidence security and retention | 5% | Secret/PII redaction, integrity/retention |

**Non-compensable failures:** cross-tenant access, unauthorized side effects, leaked real keys, or falsified PASS evidence. Any of these forces BLOCK/FAIL regardless of other scores. Conversely, a transparently marked `NOT_RUN` live provider suite may be acceptable for offline study, yet is **insufficient** for a release requiring L3 verification.

This rubric is a template; security and business owners must approve the project's actual acceptance bar and SLOs.

## 29. Final Handoff Checklist

- [ ] Objectives, scope, and `ChatClient → ToolCallingAdvisor → ToolCallback → service` flow documented.
- [ ] Commit SHA, Java/Boot/AI versions, provider/model/options, and dependency locks recorded.
- [ ] Tool catalog names, descriptions, schemas, versions, and verified owners documented.
- [ ] Synthetic fixtures, tenants A/B, expected outcomes, and clean reset mechanism included.
- [ ] Deterministic L0/L1 tests pass with real PASS/FAIL reports.
- [ ] L2/L3 run only on opt-in with sandbox isolation, network allowlists, and budgets.
- [ ] Cases cover reads, approved writes, denials, replays, invalid schemas, timeouts, and cross-tenant isolation.
- [ ] Evidence proves the model proposed tools and callbacks ran with valid names/arguments.
- [ ] Approver audits and sandbox ledger reconciliation stand independent of model prose.
- [ ] Reports distinguish `SENT` from `QUEUED` and `APPROVED` from `SUCCEEDED`.
- [ ] Run IDs, UTC timestamps, case IDs, artifact sources, SHA-256 digests, and manifests present.
- [ ] Evidence enforces redaction, access control, retention, and chain of custody.
- [ ] Reports distinguish `PASS`, `FAIL`, `NOT_RUN`, `BLOCKED`, and `INCONCLUSIVE`.
- [ ] Metrics/tracing, SLOs, tool/model-call budgets, and spend alerts configured.
- [ ] Health/readiness checks and startup, triage, incident, rollback, and reconciliation runbooks exist.
- [ ] Rehearsals cover at least provider outages, approvals, duplicate side effects, permissions, and rollbacks.
- [ ] Owners, escalation paths, and production-scope approvers assigned.
- [ ] Known limitations, skipped tests, and technical backlog documented transparently.

## 30. Common Handoff Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Use latest Spring AI" | Unclear which APIs were tested | Pin versions + lockfiles + commits |
| "Run project, check UI" | No expected outcomes defined | Synthetic fixtures / golden cases |
| Chatbot screenshot saying "sent" | Does not prove side effects | Gateway ledger / operation IDs |
| Raw logs containing Authorization headers | Secret leakage | Redaction + restricted raw stores |
| Live suite runs on every PR by default | Burns quota/budget, risks side effects | Tag/opt-in/sandbox hard gates |
| Testing only happy paths | Misses auth bypasses and replays | Negative/idempotency test suites |
| Recording `QUEUED` as completed | Inflates completion metrics | Terminal job state records |
| Reading IDs from model for authorization | Cross-tenant/data leaks | Trusted `ToolContext` + service policies |
| Treating LLM-as-judge as security proof | Misgraded assertions | Deterministic assertions |
| Omitting manifest/evidence hashes | Hard to audit post-release | Immutable versioned evidence |
| Dashboards without a runbook | Operators stuck during alerts | SOPs / incident drills |
| Rolling back code and assuming side effects vanished | External actions still persisted | Reconciliation / compensation |

## References

- [Spring AI — Tool Calling and ToolContext](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — ToolCallingAdvisor, Loops, and Tool Response History](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI — Tool Call Confirmation (2.1.0+)](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI — Evaluation Testing and Evaluators](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring Boot — Testing with Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot — Actuator Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [JUnit — Conditional Test Execution](https://junit.org/junit5/docs/current/user-guide/#extensions-conditions)
- [OpenTelemetry — Semantic Conventions for Generative AI](https://opentelemetry.io/docs/specs/semconv/gen-ai/)
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

**Conclusion:** a well-handed-off Spring AI Tool Calling capstone does more than "get a chat reply." Others must be able to verify the exact source and versions, spin up a safe environment, run the same fixtures, see **what the model proposed and what the app executed**, reconcile side effects against services/sandboxes, and follow a runbook during incidents. Evidence only counts as execution proof after real tests run and are recorded; illustrative templates or `NOT_RUN` placeholders must never masquerade as PASS. When the reproduction guide, evidence index, and operations runbook share the same versions and run IDs, the system gains a solid foundation for regression testing, operations, and iteration without sacrificing access control, data integrity, or accountability.

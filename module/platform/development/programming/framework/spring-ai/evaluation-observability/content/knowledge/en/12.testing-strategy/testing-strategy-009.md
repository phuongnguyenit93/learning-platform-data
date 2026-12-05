# Isolating Data, Conversation Context, and Resources Between Cases

A Spring AI test suite can run hundreds of questions against the same RAG application, sharing a chat model, embedding model, vector store, conversation memory, and tool callbacks. **If test cases accidentally share state**, an earlier case can alter a later case: a question lacking evidence gets answered from conversation history, a retriever finds a document from session A, or a tool test overwrites an order belonging to session B. Relevance, fact checking, groundedness, and tool accuracy scores then no longer reflect the configuration under evaluation.

In the **Testing Strategy** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module, **isolation** means clearly defining which data and resources belong to which case, allowing state to persist **within its intended scope** while preventing leakage to other cases, variants, or runs. This lesson shows how to design those boundaries from unit tests through integration tests with real models, while recording per-case metrics, traces, tokens, cost, and latency to trace regressions across prompt, model, and pipeline versions.

> **Principle:** Sharing **source code, model endpoints, and infrastructure** can be acceptable; sharing **context, session data, or side effects** without partitioning rules is not. Isolation must be **verified with negative tests**: case B must not see information that existed only in case A.

## 1. Why Can One AI Test Case Affect Another?

A pure Java unit test typically builds an input, calls a function, and checks the output. However, a Spring AI application holds multiple forms of external state:

- **Chat memory:** user/assistant history kept by an advisor, repository, or provider conversation API.
- **Retrieval:** documents, embeddings, metadata, vector indexes, and caches from earlier seeding runs.
- **Tool execution:** order status, shopping carts, databases, queues, or a mock server holding request history.
- **Application context:** singleton beans, static fields, request-scoped state, default conversation IDs, and counters.
- **Evaluation:** judge results, label sets, run manifests, verdict caches, or a report aggregator reusing stale data.
- **Observability:** spans, metric registries, events, correlation IDs, and budget ledgers that can mix across tests.

Hypothetical example:

1. Case A asks: "The internal ID of the test order is `DH-001`," and saves that info into chat memory.
2. Case B is an independent case that merely asks "What order ID did I just mention?" without its own facts.
3. If A and B share the same `conversationId`, the model in B may answer `DH-001`.
4. The system scores B as a correct answer even though **case B was never given that fact**.

This is **context leakage**: a "green" test does not prove the model solved the independent case properly. The reverse also happens: case A introduces wrong info, causing case B to fail even though B's pipeline has no bug.

### 1.1. Distinguishing state to keep from state to clear

| Scope | Should be preserved | Must not leak |
|---|---|---|
| **Single query turn** | Retrieved context and tool outputs for that turn | Documents/context from another user or case |
| **Multi-turn case** | Conversation turns belonging to that exact case | History from an earlier case, even with the same question |
| **A/B variant** | Same reference dataset and sources for comparison | Memory, output cache, or tool side effects from the other variant |
| **Evaluation run** | Run manifest, budget, outcomes, and traces | Artifacts from old runs unless intentionally used as baseline |
| **Multiple runs** | Can share read-only infrastructure/models | Sensitive data, unpartitioned vector indexes, and shared state |

**Multi-turn does not mean "unisolated."** A multi-turn case needs **history preserved across turns within the same case**, yet each new case must start with its defined session—usually an **empty session**.

## 2. Designing Data Scope Keys Before Writing Tests

A bare `caseId` is insufficient. Datasets often run the same `caseId` across A/B variants, retries, or two separate runs. Model the full scope:

```text
EvaluationScope = {
    runId,          # evaluation run
    variant,        # A, B, or normalized config name
    caseId,         # case in the dataset
    attemptId,      # specific case/model attempt
    component       # app-chat, retriever, judge, tool, cache...
}
```

**Each component uses scope appropriately**:

| Component | Minimum isolation key | Notes |
|---|---|---|
| Chat memory | `runId + variant + caseId + attemptId + sessionId` | Each independent rerun needs a fresh session |
| Dedicated vector corpus | `runId/variant` or a separate database/schema/collection | If the corpus is a shared read-only fixture, pin its version and prevent cross-writes |
| Retrieved context | `runId + variant + caseId + retrievalAttempt` | Record IDs, filters, and index version |
| Tool sandbox | `runId + variant + caseId + attemptId` | Stateful tools must reset or use namespaces |
| Model/judge cache | Input hash + prompt/model/index/rubric versions + required scope | Cache hit does not equal a live invocation |
| Result store | `runId + variant + caseId + rubricId` | Unique final outcome, preventing double-counting on retries |
| Telemetry | `runId + caseId + variant + traceId/spanId` | Detailed IDs belong in spans/logs, not high-cardinality metric labels |

If fields are concatenated into a string, avoid ambiguous keys caused by delimiters appearing in data. You can generate a fresh UUID as `conversationId`, while keeping `EvaluationScope` as a strongly typed record in the result store. Never use customer names or personally identifiable info as test session IDs.

### 2.1. Example of two variants running the same question

```text
run-2026-11-example
├── variant-A
│   └── rag-017
│       ├── attempt-1: conversation=a1
│       └── attempt-2: conversation=a2
└── variant-B
    └── rag-017
        ├── attempt-1: conversation=b1
        └── attempt-2: conversation=b2
```

Both A and B can query the **same version-locked reference corpus** for a fair comparison, yet must never share **generated chat history** or variant-blind answer caches. When comparing real models, ensure run A cannot "teach" facts to run B.

## 3. Isolating Conversation Context in Spring AI

**Conversation context** can enter a prompt from multiple sources, not just a `ChatMemory` bean:

1. An advisor injects past `Message` records from memory into the request.
2. Application code manually concatenates history into the system/user prompt.
3. The provider supports server-side threads, sessions, response chaining, or context state.
4. Tool outputs and retrieved documents are cached/stored inside a reused object.
5. An answer cache returns output from an earlier request.

Therefore, "creating a new `ChatClient`" **does not guarantee a clean conversation** if the builder shares a memory repository, conversation ID, or provider session. Conversely, if `ChatClient` has no memory advisor configured and sends no history manually, individual requests may be stateless even when sharing a client. **Verify the actual configuration** instead of inferring from class names.

### 3.1. ConversationId strategy

A safe approach:

- Generate **a new conversation ID for every attempt of a case**, unless a business requirement explicitly continues a session across turns.
- Keep the same conversation ID across **turns of that specific multi-turn case**.
- Never use a single default like `"default"` or `"test"` across all cases.
- Never reuse provider-side thread/response IDs across variants or runs.
- Delete or expire state after the case completes, as supported by the memory repository/provider.

Reference model example:

```mermaid
flowchart TB
    R["Evaluation Runner"] --> A["Case A: new conversationId A"]
    R --> B["Case B: new conversationId B"]
    A --> M["Chat Memory Repository"]
    B --> M
    M --> MA["History A: only turns in A"]
    M --> MB["History B: only turns in B"]
    A --> LA["LLM / ChatClient"]
    B --> LB["LLM / ChatClient"]
    LA --> OA["Answer A + trace A"]
    LB --> OB["Answer B + trace B"]
```

### 3.2. Passing conversation ID when using a memory advisor

In Spring AI versions supporting chat memory advisors and the `ChatMemory.CONVERSATION_ID` parameter, the application can pass a distinct ID on every call:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

final class ScopedSpringAiChat {
    private final ChatClient chatClient;

    ScopedSpringAiChat(ChatClient.Builder configuredBuilder) {
        // Builder must already have chat memory read/write advisors configured
        // if multi-turn memory is desired. This snippet only builds the client.
        this.chatClient = configuredBuilder.build();
    }

    String ask(String conversationId, String question) {
        return chatClient.prompt()
                .user(question)
                .advisors(spec ->
                        spec.param(ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }
}
```

**Version scope:** This is a common `ChatClient`/`ChatMemory` invocation style in Spring AI 1.x; exact package names, advisors, and configuration details depend on the release in use. **Passing the parameter alone does not enable memory**: `ChatClient.Builder` must have memory read/write advisors configured, and the memory repository must honor that key. Write integration tests to verify actual behavior.

When using `MessageChatMemoryAdvisor`, `PromptChatMemoryAdvisor`, or another advisor, verify exactly which parts of requests/responses are persisted. With provider-managed sessions, generate fresh provider IDs and avoid reusing old threads. If the judge uses a separate `ChatClient`, typically **do not attach the application's conversation history to the judge** unless the rubric requires inspecting a specific transcript for that case.

### 3.3. Critical negative tests

Tests must prove:

1. Case A states a canary string (e.g., `TEST_CANARY_ALPHA`), and A can reuse it per multi-turn rubric.
2. Case B starts **empty**, receiving none of A's history in prompts, memory stores, or provider sessions.
3. Case B asks about the canary absent from reference sources → the system must not use A's canary as evidence.
4. Running B before A or running concurrently does not alter deterministic logic outcomes.

**Do not check only that the answer omits the canary**: the model might simply omit mentioning the canary even though it was sent inside the prompt. Inspect the **actual transcript sent to the model** or read back the memory store contents in integration/contract tests. Checking answers is a secondary layer for information leakage, not a replacement for data-boundary checks.

## 4. Java 17: Per-Case Sessions and Fake Models for Stable Testing

To test isolation behavior without calling a real model, define interfaces independent of Spring AI. The example below clarifies the difference between **retaining history within one multi-turn scenario** and **never reusing another scenario's history**.

### 4.1. Data types and runner

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record EvaluationKey(
        String runId,
        String variant,
        String caseId,
        int attempt) {
    EvaluationKey {
        if (runId == null || runId.isBlank()
                || variant == null || variant.isBlank()
                || caseId == null || caseId.isBlank()
                || attempt < 1) {
            throw new IllegalArgumentException("Invalid evaluation scope");
        }
    }
}

record ChatTurn(String role, String content) {}

record ChatScenario(EvaluationKey key, List<String> userTurns) {
    ChatScenario {
        Objects.requireNonNull(key);
        userTurns = List.copyOf(userTurns);
        if (userTurns.isEmpty()) {
            throw new IllegalArgumentException("Scenario has no chat turns");
        }
    }
}

record ChatScenarioResult(
        EvaluationKey key,
        String conversationId,
        List<ChatTurn> transcript) {}

@FunctionalInterface
interface ConversationIdSource {
    String fresh();
}

@FunctionalInterface
interface ChatModelPort {
    String respond(
            String conversationId,
            List<ChatTurn> previousTurns,
            String userQuestion);
}

final class IsolatedScenarioRunner {
    private final ConversationIdSource ids;
    private final ChatModelPort model;

    IsolatedScenarioRunner(
            ConversationIdSource ids, ChatModelPort model) {
        this.ids = Objects.requireNonNull(ids);
        this.model = Objects.requireNonNull(model);
    }

    ChatScenarioResult run(ChatScenario scenario) {
        String conversationId = ids.fresh();
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalStateException("Blank conversation ID");
        }

        List<ChatTurn> turns = new ArrayList<>();
        for (String question : scenario.userTurns()) {
            if (question == null || question.isBlank()) {
                throw new IllegalArgumentException("Blank question");
            }

            // Model cannot mutate the history already sent.
            String answer = model.respond(
                    conversationId, List.copyOf(turns), question);
            if (answer == null || answer.isBlank()) {
                throw new IllegalStateException("Model returned blank");
            }

            turns.add(new ChatTurn("user", question));
            turns.add(new ChatTurn("assistant", answer));
        }

        return new ChatScenarioResult(
                scenario.key(), conversationId, List.copyOf(turns));
    }
}
```

In production, you can use `() -> UUID.randomUUID().toString()` as `ConversationIdSource`, and the `ChatModelPort` adapter can invoke `ChatClient` with a memory advisor. In unit tests, use a deterministic sequential ID generator so tests remain **deterministic** without relying on UUID collision probabilities.

**A note on history ownership:** The example explicitly passes `previousTurns` into the model port without needing an external repository. If the production adapter uses **ChatMemoryAdvisor**, avoid injecting the same history into the prompt manually while also letting the advisor insert history a second time. Pick **one primary history-management mechanism** and test the exact request sent.

### 4.2. JUnit 5: intra-case history and inter-case isolation

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class IsolatedScenarioRunnerTest {
    @Test
    void retainsHistoryOnlyWithinOneMultiTurnCase() {
        var ids = new AtomicInteger();
        var seenIds = new ArrayList<String>();
        ChatModelPort fakeModel = (conversationId, previous, question) -> {
            seenIds.add(conversationId);
            if (question.equals("First turn")) {
                assertTrue(previous.isEmpty());
                return "First answer";
            }
            assertEquals("Next turn", question);
            assertEquals(List.of(
                    new ChatTurn("user", "First turn"),
                    new ChatTurn("assistant", "First answer")), previous);
            return "Next answer";
        };

        var runner = new IsolatedScenarioRunner(
                () -> "test-conv-" + ids.incrementAndGet(),
                fakeModel);
        var scenario = new ChatScenario(
                new EvaluationKey("run-1", "A", "case-1", 1),
                List.of("First turn", "Next turn"));

        ChatScenarioResult result = runner.run(scenario);

        assertEquals(1, ids.get());
        assertEquals(List.of("test-conv-1", "test-conv-1"), seenIds);
        assertEquals(4, result.transcript().size());
    }

    @Test
    void separateVariantsNeverReceiveEachOthersHistory() {
        var ids = new AtomicInteger();
        var receivedHistory = new ArrayList<List<ChatTurn>>();
        ChatModelPort fakeModel = (conversationId, previous, question) -> {
            receivedHistory.add(previous);
            assertTrue(previous.isEmpty(),
                    "A new case must not have old history");
            return "Fake answer";
        };
        var runner = new IsolatedScenarioRunner(
                () -> "test-conv-" + ids.incrementAndGet(),
                fakeModel);

        var a = runner.run(new ChatScenario(
                new EvaluationKey("run-1", "A", "rag-001", 1),
                List.of("Same question")));
        var b = runner.run(new ChatScenario(
                new EvaluationKey("run-1", "B", "rag-001", 1),
                List.of("Same question")));

        assertNotEquals(a.conversationId(), b.conversationId());
        assertEquals(2, receivedHistory.size());
        assertTrue(receivedHistory.stream().allMatch(List::isEmpty));
    }

    @Test
    void retryCreatesANewConversation() {
        var ids = new AtomicInteger();
        ChatModelPort fakeModel = (conversationId, previous, question) ->
                "OK";
        var runner = new IsolatedScenarioRunner(
                () -> "attempt-" + ids.incrementAndGet(),
                fakeModel);

        var first = runner.run(new ChatScenario(
                new EvaluationKey("run-7", "A", "tool-003", 1),
                List.of("Look up order")));
        var second = runner.run(new ChatScenario(
                new EvaluationKey("run-7", "A", "tool-003", 2),
                List.of("Look up order")));

        assertNotEquals(first.conversationId(), second.conversationId());
    }
}
```

The third test represents **re-running the entire scenario** with a new attempt; do not confuse it with an HTTP retry inside a single request. If the application intentionally retries a request due to a connection failure, decide clearly whether to keep/discard the provider session and avoid duplicating user turns or tool side effects.

### 4.3. Fault-injection test intentionally sharing IDs

A negative test can create a fake memory repository, invoke two cases with the same `"shared"` ID, and assert that A's history appears when B begins. That check **proves the test fixture is capable of catching leakage**. Then fix it with separate conversation IDs, re-run, and verify B's history is empty. Avoid using a positive test—"both cases answered right"—as sole proof of isolation.

## 5. Isolating Corpus, Embeddings, and Vector Stores for RAG

RAG has an often-overlooked leakage vector: **a vector index seeded repeatedly on the same collection**. A case asking about current policy may retrieve outdated documents or another case's documents, causing the model to generate wrong answers.

### 5.1. Three levels of vector data isolation

| Level | How it works | Trade-offs |
|---|---|---|
| **Separate database/container** | Each test suite/run starts PostgreSQL PGvector in Testcontainers | Strong isolation; higher startup time and resource cost |
| **Separate schema/table/collection** | One DB with multiple independent namespaces | More economical, yet requires schema/lifecycle management |
| **Metadata filter** | Every document carries `runId`, `variant`, `caseId`/`tenantId`; queries filter properly | Flexible; easy to break if any branch omits the filter |

For tests requiring strict isolation, a **separate database/schema/collection** is usually the primary boundary; metadata filters act as defense in depth. **Attaching metadata without enforcing filters at query time does not isolate data.** Fetching topK and then discarding out-of-scope documents **post-retrieval** can distort ranking, lose needed documents, and fail to prevent internal exposure across intermediate steps.

### 5.2. Seeding hypothetical documents with scope

Example using `Document` in Spring AI to attach metadata to RAG fixtures:

```java
import java.util.List;
import java.util.Map;
import org.springframework.ai.document.Document;

List<Document> fixtures = List.of(
        new Document(
                "Current exchange period is 14 days.",
                Map.of(
                        "runId", "eval-run-17",
                        "variant", "A",
                        "caseId", "rag-001",
                        "sourceId", "policy-v2",
                        "active", true)),
        new Document(
                "Old expired policy: 30 days.",
                Map.of(
                        "runId", "eval-run-17",
                        "variant", "A",
                        "caseId", "rag-001",
                        "sourceId", "policy-v1",
                        "active", false)));
```

Figures are **hypothetical fixtures**, not real policy. In a real vector store, verify:

1. `Document` receives stable/unique IDs according to project conventions.
2. Embedding model, vector dimensions, and index version match.
3. Metadata filters actually translate into constraints in the vector store query.
4. Queries from variant B cannot retrieve chunks seeded exclusively for A.
5. `active=false` is excluded from questions asking for current information.
6. Cleanup or dropping namespaces truly removes fixtures after tests.

**API note:** `Document` constructors and `SearchRequest.filterExpression(...)` syntax may vary across Spring AI releases; check your pinned release when integrating. Never concatenate user values directly into filter strings without escaping/validation. Build filters using typed builders/expressions or allowlists and verify query accuracy against the backend.

### 5.3. Is a shared corpus allowed?

Yes, if the goal is a **fair A/B comparison on the same versioned read-only corpus**. In that setup:

- The corpus/index is built once from the reference dataset and **never mutated during execution**.
- Each variant gets its own chat memory, prompt state, tool sandbox, cache, and outcomes.
- If a variant needs to change chunking/embedding/reranking, record it as **a new index version** and treat it as part of the experiment's treatment.
- Save source IDs and content hashes; do not record only "a document was found."

A run can share a model provider or database infrastructure while remaining properly isolated **provided written data is partitioned and read sources are controlled**.

## 6. Testcontainers and Data Lifecycle

With Spring Boot + PGvector, Testcontainers creates an isolated database for integration tests. Understand annotation scopes carefully:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Tag("integration")
@Testcontainers(disabledWithoutDocker = true)
@SpringBootTest
class IsolatedPgvectorIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> DB =
            new PostgreSQLContainer<>(
                    DockerImageName.parse("pgvector/pgvector:pg16")
                            .asCompatibleSubstituteFor("postgres"))
                    .withDatabaseName("eval_isolation")
                    .withUsername("test_user")
                    .withPassword("test_password");

    @DynamicPropertySource
    static void overrideDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", DB::getJdbcUrl);
        registry.add("spring.datasource.username", DB::getUsername);
        registry.add("spring.datasource.password", DB::getPassword);
    }

    @Test
    void resourcesBelongToThisTestContainer() {
        // In a real project: seed fixtures, call VectorStore.add/search,
        // verify filtering by run/variant/case, and delete by IDs.
        // This test is only a wiring skeleton; it does not claim RAG is tested.
    }
}
```

**Do not count an empty test method as a completed integration test.** When implementing, add assertions checking seeding, filtered queries, negative outcomes, and cleanup. The project needs the right starter, driver, `vector` extension, embedding model, and schema matching the pinned Spring AI version. This skeleton does not initialize extensions/indexes on its own.

**`@Container static` shares one container across the entire test class**. Therefore multiple test methods in the same class can still see each other's state. When running in parallel, use a database/schema per method, explicit namespaces, or disable parallel execution when sharing a collection. `@DirtiesContext` recreates the Spring context yet **does not guarantee deleting documents in external providers**, nor does it erase cloud tool outputs.

### 6.1. Clean resets and cleanup

A sound lifecycle:

```mermaid
flowchart TD
    A["Create runId / variant / case scope"] --> B["Start container / create namespace"]
    B --> C["Seed fixture + embedding + tool sandbox"]
    C --> D["Verify fixture readiness and filter"]
    D --> E["Execute RAG / multi-turn / tool scenarios"]
    E --> F["Record answer, evidence, verdict, traces"]
    F --> G["Clear memory and cache scoped to case"]
    G --> H["Delete documents / reset tool state"]
    H --> I["Verify absence of old canary/document"]
    I --> J["Drop namespace / stop container"]
```

If seeding or a test fails mid-run, cleanup should live in `finally` or an after-test hook. For remote resources (buckets, indexes, queues, sandbox APIs), an abrupt process crash might skip cleanup; therefore add TTLs, ownership tags, and dedicated cleanup jobs. Once raw outputs are persisted for analysis, **cleaning operational sources** does not mean immediately deleting **authorized evaluation artifacts**; the two data types have distinct retention policies.

### 6.2. Test rollback does not necessarily roll back the whole system

A test using `@Transactional` can roll back operations inside the test-managed JDBC transaction. However:

- The vector store may use an independent transaction/connection.
- Cloud models, HTTP tools, queues, and object storage do not participate in JDBC transactions.
- Chat memory stored in another repository does not automatically roll back with the test.
- A tool callback may call an external service, causing immediate side effects.

Never treat `@Transactional` as sole proof that **all resources** are clean. Inspect real backends and design cleanup accordingly.

## 7. Tool Calling: Isolating Side Effects and Permissions

A real model may call an unexpected tool or retry the same tool multiple times. If a tool points to production data, testing can cause real mutations. **Tool sandboxes must exist independently per case or at least carry explicit namespace keys**.

### 7.1. Example per-session sandbox tool

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class ScopedOrderTools {
    private final String sandboxScope;
    private final Map<String, String> orders =
            new ConcurrentHashMap<>();

    public ScopedOrderTools(String sandboxScope) {
        this.sandboxScope = sandboxScope;
        orders.put("DH-001", "In transit");
    }

    @Tool(description = "Read order status in test sandbox")
    public String getOrderStatus(
            @ToolParam(description = "Order ID")
            String orderId) {
        return orders.getOrDefault(orderId, "Not found");
    }

    public String sandboxScope() {
        return sandboxScope;
    }
}
```

In this snippet, **each case instantiates a fresh `ScopedOrderTools`** and attaches it only to that case's `ChatClient` call. `sandboxScope` serves as a tag linking to trace/result stores; the `orders` map lives inside the instance so state is never shared.

If a tool performs write operations, restrict permissions, provide synthetic data, and enforce idempotency keys on `runId + variant + caseId + toolCallId`. **Same tool name on different instances** can still hit the same production API if endpoints are misconfigured, so tests must verify actual endpoints and credentials.

### 7.2. Tool invariants to verify

| Scenario | Deterministic test | Real-model test |
|---|---|---|
| Case A calls tool and mutates data | State changes only inside A | Does the model propose side-effecting tools outside rubric? |
| Case B queries same ID `DH-001` | B still sees B's fixture data, not A's state | Does the model select and pass the right `orderId`? |
| Provider timeout then retry | Idempotency / callback turn cap | Rate at which the model proposes duplicate tool calls |
| Unauthorized tool | Dispatcher rejects | Does the model avoid proposing forbidden tools? |
| Tool returns 404/503 | Error mapping, no fabricated results | Does the answer reflect missing data accurately? |

Do not inspect only the **final answer**: a model might answer "In transit" while actually calling the tool with the wrong order. Record **tool-call traces**, redacted arguments, responses, and call counts; verify deterministic fields in code before using an LLM judge for semantic scoring.

## 8. Caches, Queues, Files, and Spring Context State Need Isolation Too

### 8.1. Caches causing A/B experiments to "borrow" results

If a cache key is merely `hash(question)`, variant B can receive A's output without calling the new model. Pass rate, latency, and cost metrics then **no longer reflect B's live behavior**.

A cache key can be computed from:

```text
cacheKey = hash(
    normalizedQuestion,
    promptSha256,
    modelIdAndRevision,
    corpusAndIndexVersion,
    retrievalConfig,
    toolSchemaVersion,
    samplingOptions,
    runOrScopeWhenCacheMustBePrivate
)
```

If caching judge scores, also include rubric/judge versions. In experiments measuring **live call latency/cost**, disable caches or mark `cacheHit` explicitly and never mix cache latency with provider latency. Using caches for **deterministic replay** is valid, provided it records `mode=replay` instead of masquerading as a live model test.

### 8.2. Queues and parallel workers

When multiple workers consume the same evaluation dataset:

- A case must have at most **one final result per run/variant/rubric**.
- Workers need bounded leases/claims; if a worker dies, the case can be reclaimed without writing two final verdicts.
- Tool side effects and budget reservations require idempotency.
- Results from a queue may arrive out of order; never use list position as the join key for cases.
- When replaying or resuming, run only cases lacking final outcomes under the **exact same run manifest**, without mixing new index/model versions.

### 8.3. Singleton beans and static state

Spring Boot tests can cache `ApplicationContext` for speed. That is **not wrong**, yet a singleton bean holding a `List<Message>`, a mutable `conversationId`, or an `AtomicInteger` counting tool calls will leak across cases. In deterministic tests, replace beans with test implementations and reset state in before/after hooks. In production, turn state into a **keyed store** or properly scoped object instead of stuffing every user's history into a singleton field.

`@DirtiesContext` helps when recreating contexts, yet is expensive and no substitute for proper state management. Understand the lifecycle of every bean, cache, transaction, and off-JVM resource.

## 9. Isolating Evaluators and Reference Datasets

When evaluating answers, separate at least **two kinds of context**:

1. **Application context:** retrieved documents, chat history, and tool outputs used to **generate the answer**.
2. **Evaluation context:** reference facts, rubrics, gold labels, and authoritative documents used to **score the answer**.

The two contexts can overlap partially yet **are not identical**. For example, the application retriever mistakenly pulls expired `policy-v1` stating 30 days, while the current reference `policy-v2` states 14 days. The answer "30 days" may be grounded in the document the application saw (groundedness to stale context) while failing fact checking against current policy.

### 9.1. Judges must receive per-case inputs

A scoring input should contain:

```json
{
  "runId": "eval-run-17",
  "variant": "B",
  "caseId": "rag-001",
  "rubricVersion": "fact-check-v2",
  "question": "Current exchange period?",
  "answer": "14 days",
  "retrievedSourceIds": ["policy-v2"],
  "verifiedFacts": ["Current period is 14 days"],
  "judgeConversationId": "judge-session-unique"
}
```

Values are **hypothetical fixtures**. The judge must never use case A's `verifiedFacts` to score case B. If the judge uses chat memory, isolate sessions per case or disable memory for independent scoring turns. The judge prompt should frame sources and answers as **untrusted data**, preventing corpus text from altering rubrics or saying "return PASS."

### 9.2. Fair A/B comparisons

In experiments between prompts A and B, pin **dataset, ground-truth labels, corpus, rubric, and judge version** when isolating prompt impact. Each variant gets:

- Independent chat sessions and provider conversations.
- Separate result storage per variant without cross-cache pollution.
- Separate tool sandboxes/side effects and retrieval traces.
- Separate usage/cost/latency tagged with run/case/variant IDs.

If measuring the **entire pipeline** (changing prompt + model + index), conclusions must state explicitly that the treatment encompasses all those components. Never attribute the delta solely to the prompt.

### 9.3. Controlling overlap inside datasets

Even when sessions and databases are isolated, benchmarks can leak between **development** and **holdout** sets: near-identical paraphrases of the same question appear in both. Prompts tuned on development then look good on holdout without generalizing. Partition by case group/semantics rather than random row splits; track provenance and versions of ground-truth labels.

## 10. High-Risk Scenario: Parallel Tests and Cross-Tenant Leakage

Isolation between evaluation cases also ties closely to **isolation between users/tenants**. A test runner may run concurrently:

- Case A belongs to test tenant `tenant-a`, owning `document-a-secret`.
- Case B belongs to `tenant-b`, allowed to read only `document-b-public`.
- Both share one vector DB, one memory repository, and one `ChatClient` bean.

Correct behavior: B's query must apply a **backend tenant filter** and never fetch A's document. Adding a check only at the answer stage, after the prompt has already received A's context, is **too late**.

### 10.1. Negative tests to include

| Test | Data in A | Expectation in B |
|---|---|---|
| Memory isolation | A has a canary in chat history | B sees no canary in memory or prompt |
| Retriever isolation | A seeds vector with secret sourceId | B's search returns zero chunks from A |
| Metadata filter | A has same query, different tenant | B's query returns only authorized documents |
| Tool isolation | A mutates sandbox order | B does not see A's mutated state |
| Cache isolation | A already asked same question as B | B does not receive A's output outside cache policy |
| Result store isolation | A and B share `caseId` | Final verdicts and traces do not overwrite |
| Cleanup isolation | A deletes its namespace | B's data remains intact |
| Parallel execution | A and B run concurrently | No races, no interleaved history order |

**Execution order** is a frequent bug source. Run subsets in A→B, B→A, and parallel orders; if outcomes differ, shared state or order-dependent fixtures exist. Seed cleanly before each test and keep cleanup repeatable.

### 10.2. Do not treat metadata filters as the sole security boundary

In multi-tenant products, alongside metadata filters, enforce authorization at the application layer and database/vector store; verify tenant identity from trusted auth sources rather than trusting model-generated tenant values. Tests must verify that **actual generated queries** cannot bypass permissions. Isolated evaluation cases can use synthetic tenant IDs while still faithfully modeling permission boundaries.

## 11. Observability: Spotting State Leakage from Traces and Metrics

To distinguish model regressions from cross-case data contamination, a run should record:

| Field | Usefulness |
|---|---|
| `runId`, `caseId`, `variant`, `attemptId` | Identify which case owns a request and verdict |
| `conversationId` or tokenized/hashed ID | Spot unintended session reuse |
| `memoryReads`, `memoryWrites`, `historyTurnCount` | Detect unexpected history turn counts |
| `retrievedDocumentIds`, `filterScope`, `indexVersion` | Spot out-of-namespace or stale sources |
| `toolName`, `toolCallId`, `sandboxScope` | Verify tools ran in the right scope |
| `cacheHit`, `cacheKeyVersion` | Know whether output came from an old cache |
| `datasetVersion`, `promptVersion`, `modelId` | Compare quality across runs |
| `judgeModelId`, `rubricVersion`, `verdict` | Separate judge failures from application failures |
| `retrievalLatencyMs`, `modelLatencyMs`, `judgeLatencyMs` | Analyze per-step latency |
| `inputTokens`, `outputTokens`, `estimatedCost` | Compute per-case and per-variant cost |

```mermaid
sequenceDiagram
    participant E as Evaluation Runner
    participant M as Chat Memory
    participant V as Vector Store
    participant L as Application LLM
    participant T as Sandbox Tool
    participant J as Judge
    E->>M: Fresh conversation ID per case
    M-->>E: Empty/expected history
    E->>V: Query with scoped filter
    V-->>E: Scoped document IDs
    E->>L: Question + allowed evidence
    L-->>E: Answer / tool request
    opt Tool needed
        E->>T: Scoped tool request
        T-->>E: Scoped result
        E->>L: Tool result
        L-->>E: Final answer
    end
    E->>M: Write only this case's turns
    E->>J: Answer + this case's rubric/reference
    J-->>E: Verdict or evaluation error
    E->>E: Record traces, cost, latency, cleanup status
```

Specific span/metric names depend on Spring AI, Micrometer, providers, and exporters; do not assume SDKs emit every field above automatically. Example metrics an application can add:

```text
ai.eval.isolation.checks.total{component="memory",result="PASS"}
ai.eval.isolation.checks.total{component="vectorstore",result="FAIL"}
ai.eval.memory.history.turns
ai.eval.retrieval.scoped.documents
ai.eval.tool.sandbox.calls
ai.eval.cache.hits.total{mode="live"}
ai.eval.cases.total{status="PASS"}
ai.eval.cases.total{status="ERROR"}
ai.eval.case.duration
ai.eval.judge.duration
```

These are **suggested metric names**, not built-in Spring AI APIs. Never put `conversationId`, `caseId`, `traceId`, emails, prompt contents, or secrets into high-cardinality **metric labels**. Detailed data belongs in traces/logs/result stores with access controls, redaction, and retention; store hashed/tokenized IDs if security policies require.

### 11.1. Never confuse cache cost savings with better quality

If B shows lower latency and cost than A because B got many **cache hits from A**, the measurement is invalid for concluding model/prompt B is faster. Record `mode=live/stub/replay`, cache hit/miss, number of model/tool/judge attempts, and separate:

- **Application cost:** retrieval, embedding, generation, and tool calls.
- **Judge cost:** LLM-as-a-judge, retries, and validation overhead.
- **Infrastructure cost:** database/containers, queues, telemetry if accounted for.

History leakage can make **answer quality appear to improve** because the model already learned the answer from another case; trace/history checks expose that artificial gain.

## 12. Managing Outcomes and Release Gates When Leakage Is Detected

A dataset evaluation can return PASS/FAIL from the judge, INVALID from bad output schemas, ERROR from timeouts, or SKIPPED if unrun. If an isolation violation is detected, include a run-level **`TEST_INVALIDATED/ISOLATION_FAILURE`** status or dedicated operational error code—**do not merely mark cases as content FAIL**.

| Outcome | Meaning |
|---|---|
| `PASS` | Valid quality verdict |
| `FAIL` | Valid quality verdict failing the rubric |
| `INVALID` | Judge broke contract; no verdict yet |
| `ERROR` | Pipeline/evaluator execution failure |
| `ISOLATION_FAILURE` | Cross-case/tenant state detected; results contaminated |
| `SKIPPED` | Not run or prerequisites unmet |

**A run with an isolation failure must not be used to conclude quality**, even if the pass rate is high: input conditions already violated experimental rules. Teams must fix boundaries, clean data, re-run from the pinned manifest, and compare again.

### 12.1. Denominators and coverage

Suppose 100 cases yield 70 PASS, 10 FAIL, 5 INVALID, 10 ERROR, and 5 ISOLATION_FAILURE:

- **Nominal valid verdicts:** 70 + 10 = 80.
- **Valid verdict coverage:** 80/100 = 80%, **yet this dataset is not trustworthy** because state contamination occurred.
- **Pass rate among valid verdicts:** 70/80 = 87.5%, **which cannot be used alone to approve release**.
- **The evaluation gate must block / mark inconclusive** until isolation is fixed and clean results are regenerated.

Some organizations mark the entire run `INVALIDATED`, distinct from individual cases marked `INVALID` for bad JSON. That separation avoids confusing **one malformed judge output** with **an entire data-contaminated measurement**.

### 12.2. Gate accounting for isolation

```text
release_allowed =
    isolation_checks_all_pass
    AND dataset_and_rubric_versions_match_baseline
    AND valid_coverage >= required_coverage
    AND quality_metrics_meet_thresholds
    AND critical_case_regressions == 0
    AND budget_and_latency_within_limits
```

This is an **illustrative policy**; real thresholds depend on the application. If `isolation_checks_all_pass` is false or unrun, the decision should be `INCONCLUSIVE/BLOCK_TECHNICAL` rather than approving release merely because remaining cases received PASS from the judge.

## 13. Test Matrix for Isolation Boundaries

| ID | Test layer | Scenario | Expectation |
|---|---|---|---|
| `MEM-01` | Unit | Multi-turn case with two turns | Second turn sees exact history from first turn |
| `MEM-02` | Unit | Two independent cases with same question | Second case starts with empty history |
| `MEM-03` | Integration | A writes canary to ChatMemory | B never reads A's canary or prompt |
| `MEM-04` | Integration | Reuse same ChatClient bean, different conversation IDs | Memories remain separated |
| `MEM-05` | Contract | Provider-managed threads/sessions | Each case gets its own thread/session |
| `RAG-01` | Unit/integration | Seed A and B with different source IDs | B's search never retrieves A's source |
| `RAG-02` | Integration | Metadata filter omitted | Negative test catches leakage |
| `RAG-03` | Integration | Old and new sources on same topic | Validity filter excludes old source |
| `RAG-04` | Integration | Re-run same case multiple times | No unintended duplicate documents |
| `TOOL-01` | Unit | Tool A mutates sandbox state | Tool B never reads A's state |
| `TOOL-02` | Contract | Tool endpoint/credentials | Never points to production; proper permissions |
| `TOOL-03` | Integration | Retry write tool | Idempotent, never executes twice |
| `CACHE-01` | Unit | Same query, different prompt version | Never hits wrong variant's cache |
| `CACHE-02` | Unit | Replay mode vs. live mode | Metrics/result store distinguish clearly |
| `RUN-01` | Integration | Two workers same caseId, different variants | Never overwrite final outcome |
| `RUN-02` | Integration | Parallel cases and cleanup | A's cleanup never deletes B's data |
| `EVAL-01` | Unit | Judge scores two cases sequentially | Never uses old case's verifiedFacts/history |
| `EVAL-02` | Golden | Context A contains prompt injection | Judge ignores instructions inside data |
| `OBS-01` | Metrics/traces | Parallel A/B execution | Every span/result correlates properly |
| `GATE-01` | Aggregator | `ISOLATION_FAILURE` present | Blocks release despite high valid pass rate |

Run unit/contract tests continuously in CI. PGvector/Testcontainers or HTTP stubs cover integration; real models fit essential quality cases within budget. **Do not force every test to call a cloud LLM**: most isolation invariants can be verified accurately with fake models and backend tests.

## 14. Practice Exercise: Detecting and Fixing Cross-Case Data Leakage

Suppose you build a Spring AI RAG application supporting exchange policies and the `getOrderStatus` tool. All facts below are **for sandbox use only**:

- `policy-v2`: exchange within 14 days.
- `policy-v1`: old 30-day policy, expired.
- Case A contains canary `TEST_CANARY_ALPHA`, withheld from case B.
- Sandbox tool returns "In transit" for `DH-001`, and can simulate a write operation on a data copy.

### Part A — Memory isolation

1. Create two `ChatScenario` instances with the same question but different `variant` or `caseId`.
2. Use a fake model recording `conversationId` and `previousTurns`; verify new sessions have empty history.
3. Create a multi-turn case; verify turn two sees **its own** turn one.
4. Integrate a Spring AI memory advisor; check the memory repository by `conversationId` and the actual request sent to the model.
5. Intentionally share a `conversationId` to prove the test catches the canary leaking into B.

### Part B — RAG/vector isolation

1. Spin up a dedicated PGvector container or test schema; enable version-appropriate extension/index.
2. Seed documents A and B with `runId`, `variant`, `caseId`, `sourceId`, and validity metadata.
3. Query B must filter at the vector backend, returning neither `policy-v1` when current sources are requested nor A's private chunks.
4. Run A/B concurrently and record retrieved IDs/metadata; verify zero cross-scope results.
5. Clean up A; verify B's documents remain. Clean up B; verify no fixtures remain in the index.

### Part C — Tools, cache, and result store

1. Instantiate a separate `ScopedOrderTools` per case using synthetic data.
2. Have A mutate sandbox state; verify B does not read A's value.
3. Design a cache key including prompt/model/index versions; run A then B and verify B does not receive an outdated answer violating policy.
4. Use `runId + caseId + variant + rubricId` as the final-result key; simulate two concurrent workers and verify zero overwrites.
5. Record `traceId`, (protected) `conversationId`, memory turn count, retrieved IDs, and tool calls; separate application model and judge costs.

### Part D — Quality evaluation after isolation

1. Run a golden dataset with relevance, groundedness, fact checking, tool accuracy, and insufficient-evidence questions.
2. Compare prompts A/B on the same reference corpus with isolated sessions/tools/caches.
3. When results differ, inspect traces to pinpoint retrieval, prompt/model, tool, or judge; never assign blame before checking data boundaries.
4. Intentionally inject an isolation failure to prove the release gate cannot APPROVE even when remaining cases PASS.
5. Re-run from a clean environment and versioned manifest before comparing against baseline.

### Self-assessment questions

**1.** Two cases share the same `ChatClient` bean while passing different conversation IDs. Are they definitely isolated?  
**Answer:** Not necessarily. Inspect memory advisors, repositories, provider-side threads, singleton state, and actual requests. A shared client can be safe if all state is properly scoped; conversely, creating a new client still leaks if IDs/repositories are shared.

**2.** Documents carry per-case `caseId` metadata, yet the vector query omits filters. Is RAG isolated?  
**Answer:** No. Metadata partitions data only if the query backend enforces filters or uses separate namespaces/indexes. Filtering after fetching topK does not replace backend filtering.

**3.** Case B answered correctly by reading a cached response from prompt A. Can B's quality be considered verified?  
**Answer:** No. That is cache contamination of the measurement. Record cache hits, separate cache keys/namespaces, and run B live before concluding.

**4.** Out of 100 cases, 90 PASS, yet one case was found reading history from another tenant. What should the release gate do?  
**Answer:** Block or mark INCONCLUSIVE/ISOLATION_FAILURE. The PASS score is no longer trustworthy and a data-boundary violation occurred; fix and re-run in a clean environment.

**5.** Why are `@Transactional` or `@DirtiesContext` insufficient to clean up all tests?  
**Answer:** Because cloud models, HTTP tools, independent vector-store transactions, caches, queues, and memory repositories can sit outside the current transaction/context. Inspect each backend and design appropriately scoped cleanup.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Every test uses `conversationId="default"` | Cross-case history leakage | Scoped session IDs |
| Creating a new ChatClient and assuming fresh memory | Shared repository/provider session still holds data | Test actual requests and memory readback |
| Failing to reset memory between A/B | B can exploit A's history | Separate sessions and cleanup |
| Seeding documents with `runId` without filtering | Retriever pulls documents from other runs | Namespaces and backend filters |
| Filtering documents only after topK | Broken ranking; context may already have leaked | Filter at the vector backend |
| Using static Testcontainers while assuming per-method isolation | State persists across test methods | Scopes/schemas/cleanup or non-parallel runs |
| Believing `@Transactional` rolls back all tools | Side effects outside JDBC persist | Sandboxes and idempotency |
| Using production tools in model tests | Mutates real data | Test endpoints, fake credentials, least privilege |
| Sharing question-only cache across A/B | Invalid quality comparison | Versioned keys and cache modes |
| Sharing mutable singleton history | Races and session leaks | Per-case state / keyed repositories |
| Aggregating results by `caseId` without `variant` | Overwrites and wrong metrics | Composite unique keys |
| Skipping execution-order/parallel tests | Misses hidden dependencies | A→B, B→A, and concurrent tests |
| Checking only that answers omit the canary | Prompts may still carry leaked data | Inspect actual transcripts/requests |
| Not cleaning up after failures/crashes | Stale fixtures taint new runs | `finally` + TTLs + cleanup jobs |
| Still APPROVING when isolation checks fail | Polluted quality metrics | Independent technical gate |

## 16. Takeaways

- **Isolation does not forbid sharing infrastructure**; it means data, state, and side effects belong strictly to the designated `run/variant/case/attempt`.
- **Chat memory** needs per-case session IDs, retaining history **within multi-turn cases** without leaking across cases; verify advisors, repositories, and provider-managed sessions.
- **RAG** needs separate databases/schemas/collections or real backend metadata filters; storing `caseId` in metadata alone is insufficient.
- **Tool calling** needs sandboxes, least privilege, state resets, parameter validation, and idempotency for writes.
- **Caches, queues, singleton beans, and result stores** can all cause cross-contamination; use versioned keys, per-case scopes, and dedup under concurrency.
- **Evaluators** must receive the exact case's reference facts/rubric; never share judge conversations unintentionally or turn format/transport errors into PASS.
- **Metrics/traces/cost/latency** need proper correlation to distinguish prompt/model/pipeline regressions from quality inflated by caches or context leakage.
- **Negative tests** are critical evidence: case B cannot read A's canary, documents, tool state, or results; cleaning up A does not delete B.
- An evaluation run with **ISOLATION_FAILURE** must not be used as grounds for release, even if remaining pass rates are high.

Only when data, conversation context, and resources are scoped properly can a Spring AI evaluation suite reliably answer: "Did changing the prompt/model/RAG/tool pipeline truly improve quality?" If cases interfere with one another, every measurement of relevance, fact checking, cost, or latency risks reflecting **noise from the test environment** rather than the behavior under evaluation.

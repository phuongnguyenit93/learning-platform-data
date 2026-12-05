# Running Integration Tests with Isolated Models and Resources

A unit test can confirm that a Spring AI application assembles prompts properly, sends the right question, and handles mocked responses well. However, in real execution, the system must also connect to **language generation models, embedding models, vector stores, document retrievers, business tools, and observability backends**. Every boundary can fail: wrong vector dimensions on embeddings, queries returning wrong documents, `ChatClient` config failing to pick up the model, tools passing wrong arguments, or a prompt update lowering groundedness.

**Integration testing with isolated models and resources** verifies that real components collaborate properly in a controllable environment without mutating operational data. This lesson belongs to the **Testing Strategy** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module. We combine RAG testing, tool calling, evaluation datasets, relevance, fact checking, and measuring metrics, traces, tokens, cost, and latency to compare prompt/model/pipeline versions.

Two goals must be kept distinct:

1. **Integration verification:** Does the application connect and exchange data properly with real components?
2. **Output quality evaluation:** When components work together, are answers relevant, factual, grounded, and using tools properly?

An integration test returning HTTP 200 and a non-empty answer **does not prove** good RAG quality. Conversely, a high quality evaluation score **does not prove** all error branches, schemas, or resource isolation mechanisms work properly.

## 1. Understanding "Integration" and "Isolation" Properly

### 1.1. Different testing layers

| Test layer | Real components | Mocked components | What it catches |
|---|---|---|---|
| Unit test | Service logic, prompt builders, application-managed orchestration | Chat model, retriever, tool, clock | Wrong branches, parameters, fallbacks, call counts |
| Contract test | Real adapter/parser/serializer | HTTP server or provider stub | Bad request/response, headers, schemas, error mapping |
| Integration test with fake provider | Spring context, ChatClient, HTTP adapter, real vector store | Mocked LLM endpoint | Wiring and protocol errors across components |
| Integration test with **real model** | Model/embedding provider, RAG, vector store, tool sandbox | Only external systems out of test scope | Configuration errors and real end-to-end behavior |
| Evaluation on dataset | Pipeline under measurement, evaluator, reference sources | Possibly none | Relevance, groundedness, fact checking, tool accuracy, latency/cost |

A test can span multiple layers. For example, an integration test running real RAG and scoring the result against reference facts both verifies connectivity and provides a **sample** for evaluation. Still, a single sample is insufficient to conclude quality across the whole pipeline.

### 1.2. "Isolation" has multiple dimensions

**Resource isolation** is more than running a database in a container. You must control:

| Resource | How to isolate | Risk when sharing resources |
|---|---|---|
| PostgreSQL/PGvector | Testcontainers, dedicated database or schema | Overwriting indexes, stale data skewing results |
| RAG document corpus | Hypothetical fixtures, versioned, `runId`/`caseId` metadata | Retrieval mixing documents outside the test set |
| Embedding/index | Pinned embedding model and dimensions, dedicated index | Vector dimension mismatch, altered ranking |
| Chat model | Local model with pinned model artifact, or dedicated test account/provider with budget | Results drift inexplicably, exceeding quota/cost |
| Business tool/API | WireMock, sandbox endpoint, fake tool callback, test account | Accidentally calling APIs that mutate real data |
| Queue/cache/object storage | Container/test namespace, unique resource names, TTL | Tests interfere with other runs |
| Credentials | Dedicated secrets, least privilege, never production credentials | Unauthorized data access or secret leakage |
| Metrics/traces | Dedicated `runId`, test exporter or separate observability backend | Hard to trace regressions, telemetry mixed with production |

**When using a real cloud model**, you can isolate only **your application side and the dedicated test account/key/quota**; the provider's model service itself remains an external system that can change. To control the entire model endpoint, consider a **locally run model** via Ollama or an internal runtime with a pinned model artifact.

```mermaid
flowchart LR
    T["JUnit / Evaluation runner"] --> APP["Spring Boot test context"]
    APP --> R["Retriever"]
    R --> PG["PGvector in Testcontainers"]
    APP --> CC["Spring AI ChatClient"]
    CC --> LM["Real LLM: local / cloud test account"]
    APP --> TOOL["Tool sandbox / HTTP stub"]
    T --> OBS["Metrics + trace test exporter"]
    T --> DS["Hypothetical, versioned dataset"]
    DS --> PG
    PG --> R
```

## 2. Defining Test Questions Before Building the Environment

For a policy Q&A assistant, suppose test document `policy-v2` states "Exchange within 14 days" and a `getOrderStatus` tool returns fake order status for `DH-001`. Data is for illustration only.

We need to verify concrete questions:

1. **Initialization:** Does Spring Boot create the required `ChatClient`, `EmbeddingModel`, `VectorStore`, and tool callbacks?
2. **Storage:** Can it generate embeddings, write documents to PGvector, and find the right chunks from a question?
3. **Answer generation:** Does the model receive the actual retrieved context and produce a valid response?
4. **Citations:** Does the system record/display the IDs of documents put into the prompt? Are claims actually supported by the sources?
5. **Tools:** Does the model propose an allowed tool with valid arguments; does the callback use the sandbox?
6. **Isolation:** After the test, are there no leftover documents, events, permissions, or impacts on other systems?
7. **Observability:** Is there a trace/correlation ID linking retrieval, generation, tools, evaluation, tokens, cost, and latency?
8. **Regression:** When changing prompts/models/indexes, do tests and rubrics detect differences relative to baseline?

Pass criteria must fit the target: DB connectivity, migrations, and schemas are **deterministic invariants**; a natural-language answer from a real model should be checked via **key facts** and multi-case evaluation sets rather than verbatim string matching.

## 3. Choosing Between Two Integration Environments

### 3.1. Environment A: real resources, mocked model endpoint

This is typically the choice for pull requests:

- Run Spring Boot context and PGvector in Testcontainers.
- Write hypothetical documents and run queries through the real adapter.
- Replace the LLM provider with an HTTP stub returning deterministic responses and status codes.
- Verify JSON requests, headers, response mapping, retries, fallbacks, and error handling.

**Pros:** faster, stable, incurs no real tokens. **Limits:** does not verify whether a real model obeys prompts, selects tools properly, or understands document semantics.

### 3.2. Environment B: real model, isolated supporting resources

Used for selective smoke tests, pre-release checks, or scheduled evaluations:

- Run a local model with a pinned snapshot **or** call a cloud provider using a dedicated test key/account.
- Run an isolated vector store containing versioned fixtures.
- Configure consistent embedding model and dimensions.
- Provide only sandbox tools; never attach production accounts or endpoints with side effects.
- Record model/version, sampling, prompt hash, dataset/index version, and traces.
- Score content using rubrics for relevance, groundedness, fact checking, and tool accuracy; also report technical errors.

**Pros:** catches real model/pipeline issues. **Limits:** requires network/GPU or API keys, higher cost/latency, cloud models may drift, and outputs are not completely deterministic.

### 3.3. What to pin for reproducibility

| Attribute | Example to record in a run |
|---|---|
| `datasetVersion` | `eval-policies-v3` |
| `promptVersion` | `rag-prompt-07` |
| `modelProvider` / `modelId` | Configured provider and model ID |
| `embeddingModelId` / `dimensions` | Embedding model and actual vector dimensions |
| `vectorIndexVersion` | Index/schema/fixture version |
| `topK` / filter / reranker | Retrieval parameters |
| `temperature` / seed if supported | Sampling configuration |
| `toolSchemaVersion` | JSON schema and callback version |
| `rubricVersion` | Scoring criteria |
| `runId` / `traceId` | Traceability keys for each run |

Temperature 0 or a fixed seed **does not strictly guarantee** identical answers across runs. With cloud models, providers may also change backends or model aliases. Those details are **reproducibility limits** that should be disclosed transparently.

## 4. Preparing a Spring Boot / Spring AI Project for Integration Tests

Examples in this lesson use Java 17+, JUnit Jupiter, Spring Boot, Spring AI, Testcontainers, and PGvector. **Starter names, configuration properties, and APIs may vary by Spring AI/Spring Boot version**, so pin a compatible dependency set in the project BOM before running code. The example below illustrates dependencies commonly used in Spring AI 1.x without specifying version numbers to avoid mixing incompatible releases.

```groovy
dependencies {
    // springAiVersion comes from gradle.properties or the project's centralized
    // version configuration; pin a Spring AI release compatible with Boot.
    implementation platform('org.springframework.ai:spring-ai-bom:' + springAiVersion)
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.ai:spring-ai-starter-vector-store-pgvector'
    runtimeOnly 'org.postgresql:postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'
}
```

Set `springAiVersion` to a concrete version in `gradle.properties` or the project's existing version management mechanism. In an application using the PGvector starter, configure `DataSource` to point to the database created by the test. Some Spring AI versions support schema initialization via `spring.ai.vectorstore.pgvector.initialize-schema`; check your version, `vector` extension requirements, and embedding dimensions before running.

**Infrastructure prerequisites:**

- Docker/Testcontainers can run in CI/local test environments.
- A PostgreSQL image with the pgvector extension installed and permissions to create extensions/schemas.
- Embedding model configured to match the index vector dimensions.
- When using cloud models: dedicated key supplied via secrets, with explicit budget and quotas.
- All fixtures are hypothetical data containing no real personally identifiable information.

Do not use H2 to claim vector similarity search operations are compatible with real PostgreSQL/pgvector, because extensions, SQL, indexes, and types differ.

## 5. Isolating PGvector with Testcontainers

### 5.1. Starting a dedicated database for the test

Here is a test template for Spring Boot with `DataSource` and the PGvector starter. Testcontainers uses an image containing pgvector; `DockerImageName.asCompatibleSubstituteFor("postgres")` declares the image as compatible with Testcontainers' PostgreSQL module.

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.*;

@Tag("live-ai")
@EnabledIfEnvironmentVariable(
        named = "RUN_LIVE_AI_IT", matches = "true")
@Testcontainers(disabledWithoutDocker = true)
@SpringBootTest
@TestPropertySource(properties = {
        "spring.ai.vectorstore.pgvector.initialize-schema=true"
})
class LiveRagIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> PG =
            new PostgreSQLContainer<>(
                    DockerImageName.parse("pgvector/pgvector:pg16")
                            .asCompatibleSubstituteFor("postgres"))
                    .withDatabaseName("eval_it")
                    .withUsername("eval_user")
                    .withPassword("eval_password")
                    .withInitScript("sql/pgvector-init.sql");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", PG::getJdbcUrl);
        registry.add("spring.datasource.username", PG::getUsername);
        registry.add("spring.datasource.password", PG::getPassword);
    }

    @Autowired VectorStore vectorStore;
    @Autowired ChatClient.Builder chatClientBuilder;

    @Test
    void retrievesEvidenceAndGeneratesAnAnswerWithRealModel() {
        Document fixture = new Document(
                "Test policy policy-v2: "
                        + "exchange period is 14 days.",
                Map.of("caseId", "rag-live-001",
                       "sourceId", "policy-v2",
                       "fixtureVersion", "v2"));

        // Document exists only in the test-specific DB.
        vectorStore.add(List.of(fixture));

        try {
            List<Document> hits = vectorStore.similaritySearch(
                    SearchRequest.builder()
                            .query("How long is the exchange period?")
                            .topK(3)
                            .build());

            assertNotNull(hits);
            assertFalse(hits.isEmpty(), "Retriever returned no evidence");
            assertTrue(hits.stream()
                    .anyMatch(doc -> doc.getId().equals(fixture.getId())));

            String context = hits.stream()
                    .map(doc -> "[" + doc.getId() + "] " + doc.getText())
                    .collect(Collectors.joining("\n"));

            ChatClient chatClient = chatClientBuilder.build();
            String answer = chatClient.prompt()
                    .system("""
                        Answer only from the provided documents.
                        If there is insufficient data, say there is not enough data.
                        Do not invent deadlines, fees, or policies.
                        """)
                    .user(user -> user
                            .text("Documents:\n{context}\n\nQuestion:\n{question}")
                            .param("context", context)
                            .param("question",
                                    "How long is the exchange period?"))
                    .call()
                    .content();

            assertNotNull(answer);
            assertFalse(answer.isBlank());
            // An intentional factual smoke check on a small fixture:
            assertTrue(answer.contains("14"),
                    "Answer lacks the 14-day fact: " + answer);
        } finally {
            // DB isolation remains the primary safeguard; also delete fixture in
            // finally to keep tests clean if expanded to multiple test methods.
            vectorStore.delete(List.of(fixture.getId()));
        }
    }
}
```

Create the resource file `src/test/resources/sql/pgvector-init.sql` containing:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

**Reading the scope of the code accurately:**

- This is an **integration example**, meant to live in a Spring Boot application configured with OpenAI chat + embedding models and PGvector. `ChatClient.Builder` and `VectorStore` must be successfully created by auto-configuration; the snippet does not declare those beans or API keys itself.
- Different Spring AI versions may use `Document.getText()` or another content accessor API; check the exact pinned version. `Document` constructors and `SearchRequest` builders must also align with the release in use.
- If the embedding model outputs dimensions different from the PGvector starter default, configure `spring.ai.vectorstore.pgvector.dimensions` or a schema/index matching the chosen embedding. Do not let the schema assume 1,536 dimensions while the embedding model outputs a different size.
- `@Container static` creates **one container per test class**, not a fresh container for every method. With multiple methods, partition data by case ID, clean up properly, and avoid parallel execution when sharing a collection.
- The `RUN_LIVE_AI_IT=true` condition prevents calling cloud models accidentally during regular test commands. `@Testcontainers(disabledWithoutDocker = true)` also requires a compatible Docker runtime.
- `assertTrue(answer.contains("14"))` is a **smoke assertion for one critical, well-sourced fact**. It does not replace a multi-case evaluation suite, and can still vary if the model phrases the answer differently.

### 5.2. Why test both retrieval and generation?

If a test only calls `ChatClient` with hardcoded context, it verifies integration with the **model** but does not verify **embedding + vector search**. If a test only checks that `vectorStore.similaritySearch` returns documents, it does not verify that prompts actually carry evidence to the model. The example traverses `add → embedding → PGvector → search → context → ChatClient → model` to catch integration failures.

For applications using `QuestionAnswerAdvisor` or `RetrievalAugmentationAdvisor`, tests should invoke the **exact production advisor flow** and verify the context injected by the advisor; do not assemble context manually and conclude the advisor has been tested. The code above uses manual RAG assembly to clarify boundaries and is typically useful as an initial infrastructure check.

### 5.3. When do you need separate namespaces?

If a team runs multiple tests in parallel, a single database/container per class may still hold shared fixtures. Consider:

- Creating a dedicated database/schema/table per test suite or per run.
- Attaching `runId`/`caseId` metadata to every chunk and applying metadata filters during search.
- For pgvector or vector stores with separate collections/indexes, creating a unique index/collection name per run.
- In `finally` or cleanup hooks, deleting documents by ID and verifying no data remains.
- Not enabling Testcontainers reusable containers for suites requiring clean state unless a reliable reset procedure exists.

Simply having a metadata field **does not mean retrieval is isolated**: if the query omits the metadata filter, runs can still see each other's chunks. `SearchRequest` filter syntax depends on the Spring AI/vector store version; verify it actually translates into the proper query.

## 6. Configuring Models and Credentials for Integration Testing

### 6.1. Cloud provider: dedicated test account

For example, with Spring AI's OpenAI provider, application configuration typically reads the key via `spring.ai.openai.api-key`; it can be supplied via the `SPRING_AI_OPENAI_API_KEY` environment variable through Spring Boot property binding. Specific model properties should be verified against the version in use, typically including:

```properties
# Test configuration example; never commit real keys into the repository.
spring.ai.openai.chat.options.model=<pinned-model-id>
spring.ai.openai.embedding.options.model=<embedding-model-id>
spring.ai.vectorstore.pgvector.initialize-schema=true
spring.ai.vectorstore.pgvector.dimensions=<actual-vector-dimensions>
```

This is a **configuration template**; bracketed placeholders must be replaced with real values before running, and YAML/properties syntax must match the project's starter version. You can use a dedicated Spring profile `ai-live-it`, secret-free test properties files, and environment variables/CI secrets for credentials.

Running live tests requires simultaneously:

1. `RUN_LIVE_AI_IT=true`.
2. Docker/Testcontainers allowed to create containers.
3. Provider credentials supplied via environment secrets.
4. Chat + embedding models configured with available quota.
5. Explicit token/cost budget alongside case/attempt caps.

Do not use a shared production account to test tools capable of writing data. If a cloud provider changes a model alias, endpoint, or quota, results may change even when application code did not.

### 6.2. Local model: isolating the inference endpoint too

Another option is Ollama or an internal inference engine, with pre-staged model artifacts and an endpoint inside the container/test network. For example:

```text
integration-test-network
├── spring-boot-test
├── pgvector-test-container
└── ollama-test-service
    ├── chat-model-artifact: pinned
    └── embedding-model-artifact: pinned
```

Pin not only Docker images; **model weights, tokenizers, inference settings, and embedding models** must also be versioned or recorded by digest. Verify real readiness after the model loads rather than assuming a "running" container means the model is ready. Local models can demand significant GPU/RAM and still exhibit variance from sampling/hardware. Cap case counts and startup timeouts in CI.

### 6.3. Using a provider HTTP stub when a real model is unnecessary

A test calling HTTP mock/WireMock can still verify `ChatClient`/`ChatModel` adapter configuration, JSON requests, status mapping, and retries, yet **does not prove the model understands data**. Name tests and report labels explicitly:

```text
mode=stubbed-model       -> tests transport, schema, and wiring
mode=live-local-model    -> real inference on a local model
mode=live-cloud-model    -> real inference via an external provider
```

Separate this label in reports so fake results are never accidentally added to real-model quality scores.

## 7. Testing Tool Calling with Isolated Tools

In Spring AI, the model can propose calls to tools exposed by the application. Depending on configuration, the framework can manage the orchestration loop: model requests tool → callback runs → result returns to model → generates final answer. A real tool might access payments, orders, or CRM systems. **Never attach production tools with side effects to real-model tests.**

### 7.1. Building a sandbox tool with no external system access

Example tool that returns only hypothetical data and records received arguments:

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class SandboxOrderTools {
    private final List<String> requestedIds =
            new CopyOnWriteArrayList<>();

    @Tool(description = """
        Look up test order status by orderId.
        Applies only to sandbox data, does not modify orders.
        """)
    public String getOrderStatus(
            @ToolParam(description = "Order ID in format DH-001")
            String orderId) {
        requestedIds.add(orderId);
        if (!"DH-001".equals(orderId)) {
            return "Test order not found";
        }
        return "In transit";
    }

    public List<String> requestedIds() {
        return List.copyOf(requestedIds);
    }
}
```

Example calling a real model with the sandbox tool:

```java
SandboxOrderTools sandbox = new SandboxOrderTools();
ChatClient chatClient = chatClientBuilder.build();

String answer = chatClient.prompt()
        .system("Look up order status when the user asks about an order.")
        .user("What is the status of my order DH-001?")
        .tools(sandbox)
        .call()
        .content();

assertNotNull(answer);
assertFalse(answer.isBlank());

// Store sandbox.requestedIds() to score tool-call accuracy.
// Do not assume a real model always selects the tool on every run.
```

Depending on the Spring AI version, tool annotations and registration syntax may change. Register `SandboxOrderTools` only in the test context; never expose it as a general callback on a production `ChatClient`.

### 7.2. Scoring tool behavior via traces, not just final answers

Suppose the final answer says "In transit" while the model actually called `getOrderStatus("DH-002")`; from a business perspective that is still a bug, even if the final wording happens to sound right. A tool evaluator should check at minimum:

| Criterion | Check |
|---|---|
| Tool selection | Was `getOrderStatus` called when the question required a lookup? |
| Tool arguments | `orderId` must equal `DH-001` |
| Tool execution | Did the sandbox callback receive the right ID and run the right number of times? |
| Result use | Does the final answer use the returned result without fabricating status? |
| Permission boundary | No tool outside the allowlist or production API called |
| Retry/idempotency | Timeout errors do not cause side-effecting tools to be called infinitely |

Tool name, argument, and call-count conditions can be scored **deterministically** in code. The model's language explanation quality can be scored by rubric. When running with a real model, also track failure rates and turn counts rather than assuming one successful query proves tool calling is always accurate.

### 7.3. When tools use HTTP

Use WireMock or an HTTP test server on the test network; return 200 with fake data, 404 for non-existent IDs, 429, 503, timeouts, and malformed JSON schemas. In integration tests, verify the real adapter constructs requests properly and interprets responses accurately. Never point to production servers or use access tokens authorized for customer data.

## 8. Isolated, Versioned Datasets and Avoiding Contamination

Real models are only worth evaluating with a reference dataset. The test suite should store cases with explicit sources and labels:

```json
{"caseId":"rag-001","question":"Current exchange period?","referenceFacts":["Exchange within 14 days"],"sourceIds":["policy-v2"],"answerable":true,"tags":["rag","factual"],"expectedTool":null}
{"caseId":"rag-002","question":"What is the exchange fee?","referenceFacts":[],"sourceIds":[],"answerable":false,"tags":["rag","abstention"],"expectedTool":null}
{"caseId":"tool-001","question":"Status of order DH-001?","referenceFacts":["DH-001 is in transit"],"sourceIds":[],"answerable":true,"tags":["tool","argument-mapping"],"expectedTool":{"name":"getOrderStatus","arguments":{"orderId":"DH-001"}}}
```

These are **hypothetical fixtures**. Every run must record `datasetVersion` or a checksum. When documents change, re-version the corpus, embeddings/index, and reference facts together; do not pair new data with stale labels and blame score drops on the model.

### 8.1. Separating development, regression, and holdout sets

- **Development set:** used to refine prompts, retrieval, and tool schemas; can be run frequently.
- **Regression set:** collection of past bugs that must be re-run after every significant change.
- **Holdout set:** untouched during prompt tuning; reserved for final quality measurement and catching overfitting to the benchmark.

Include both easy and hard cases: Vietnamese paraphrases, multiple similar documents, conflicting old/new documents, unanswerable questions, wrong metadata retrieval, invalid tool requests or tool errors, and sources containing fake instructions (*prompt injection*).

### 8.2. Seed and cleanup principles

```mermaid
flowchart TD
    A["Create runId / test namespace"] --> B["Start containers and services"]
    B --> C["Seed corpus + embeddings + fixtures"]
    C --> D["Wait for index/model readiness"]
    D --> E["Run RAG queries / tool cases"]
    E --> F["Score results + persist traces"]
    F --> G["Cleanup by ID, verify no leftover data"]
    G --> H["Stop containers / destroy namespace"]
```

Keep the full lifecycle inside a managed test fixture/runner. If seeding fails midway, cleanup must still run in `finally` or a post-test hook. Testcontainers cleans up containers it manages when the lifecycle ends, yet does not automatically delete resources created **outside containers** such as cloud vector indexes, buckets, webhooks, or sandbox tool data. Those external resources must have distinct names and explicit cleanup.

## 9. Separating Smoke Assertions and Semantic Evaluation

Do not use overly loose checks like "response is non-null" to report passing quality. At the same time, do not require a real model to emit one fixed sentence verbatim when multiple phrasings are equally valid.

| Purpose | Example check |
|---|---|
| Model connectivity | Call succeeds, response parses |
| Vector store connectivity | Can add/query/delete documents without schema errors |
| Retrieval | Expected `sourceId` appears in topK, metadata filter works |
| RAG factual smoke | One mandatory fact ("14 days") appears in the answer for a tiny fixture |
| Relevance evaluation | Answer addresses the question properly per rubric |
| Groundedness evaluation | Key claims are supported by retrieved sources |
| Fact checking | Claims match current reference sources, even when retrieval erred |
| Tool-call accuracy | Tool name, args, count, and outcome match trace |
| Answerability/abstention | Does not fabricate when sources are missing; does not refuse needlessly when sources exist |
| Performance | p50/p95 latency, token usage, cost per run |

### 9.1. Example of an evaluation case result

```json
{
  "runId": "eval-it-2026-11-example",
  "caseId": "rag-001",
  "mode": "live-cloud-model",
  "datasetVersion": "policy-eval-v3",
  "promptVersion": "rag-prompt-07",
  "modelId": "configured-chat-model",
  "embeddingModelId": "configured-embedding-model",
  "indexVersion": "policy-index-v3",
  "rubricVersion": "groundedness-v2",
  "retrievedSourceIds": ["policy-v2"],
  "verdict": "PASS",
  "relevanceScore": 2,
  "groundednessScore": 2,
  "latencyMs": 1250,
  "inputTokens": 450,
  "outputTokens": 62,
  "estimatedCost": null,
  "traceId": "trace-example"
}
```

These numbers only illustrate the report structure, **not actual measurements**. A score from LLM-as-a-judge is a judgment that can err; calibrate on golden cases and manually inspect a sample. `estimatedCost=null` means reliable cost could not be computed; never substitute 0.

### 9.2. Distinguishing FAIL, INVALID, and ERROR

- **FAIL:** system answer/orchestration failed the rubric; evaluator produced a valid verdict.
- **INVALID:** evaluator output violated format/schema; no valid verdict exists.
- **ERROR:** case execution error such as model connection failure, timeout, quota, container, database, or tool failure.
- **SKIPPED:** test did not run due to missing flag, Docker, or credentials; report as skipped rather than counting as PASS.

When a report has many ERROR/SKIPPED cases, never divide PASS by only successful cases and claim high model quality across the whole dataset. Report **evaluation coverage** and reasons for missing data separately.

## 10. Observing Metrics, Traces, Tokens, Cost, and Latency

Quality evaluation only reveals **symptoms**; traces/metrics help diagnose root causes. In Spring AI, Micrometer Observation can be combined with suitable exporters/collectors. Specific span/metric names depend on version and provider; the fields below describe **information worth collecting**, without claiming every API provides them automatically.

```mermaid
sequenceDiagram
    participant C as Evaluation Case
    participant A as Spring AI Application
    participant V as Vector Store
    participant M as LLM
    participant T as Sandbox Tool
    participant J as Evaluator
    C->>A: Question + caseId + runId
    A->>V: similaritySearch
    V-->>A: retrievedDocumentIds
    A->>M: prompt + context
    M-->>A: answer / tool request
    opt Tool requested
        A->>T: tool call
        T-->>A: tool result
        A->>M: tool result
        M-->>A: final answer
    end
    A-->>C: answer + traceId
    C->>J: answer + referenceFacts + trace
    J-->>C: verdict + reason
```

| Component | Information to store |
|---|---|
| Retrieval | Query, topK, filter, IDs, scores (if any), retrieval duration |
| Generation | Model ID/version, prompt hash/version, request latency, token usage |
| Tool | Tool name, schema version, **redacted** parameters, duration, status |
| Evaluator | Rubric, judge version, PASS/FAIL/INVALID/ERROR, judge duration and tokens |
| Test runner | `runId`, `caseId`, attempt, phase, env, errors, and cleanup outcome |
| Summary | Pass rate, valid coverage, p50/p95, total tokens, and estimated cost |

Separate tokens/cost of the **answer-serving model** from tokens/cost of the **judge model**. Some providers do not supply full usage on timeouts or truncated streams; mark `unknown` or estimate with the method documented. **Never assume 0 tokens on a failed request means zero cost.**

### 10.1. How to correlate spans

A test flow should carry `runId` and `caseId` end-to-end from seed → query → model → tool → evaluation. Within a trace, spans can be structured as:

```text
evaluation.case
├── dataset.seed
├── rag.retrieve
│   └── vectorstore.query
├── ai.chat.generate
│   └── tool.getOrderStatus (if invoked)
├── evaluation.judge
└── dataset.cleanup
```

This is a **sample span structure an application can design**. Real Spring AI/Micrometer span names depend on version. Avoid putting full prompts/answers with sensitive data into metric labels; if stored in traces, apply redaction, access controls, and proper retention. Never put high-cardinality `caseId`/`traceId` into Prometheus labels.

### 10.2. Investigating regressions across versions

Suppose `groundedness` drops when switching to pipeline B. Check in order:

1. **Same dataset and rubric?** If sources/criteria changed, direct comparison is invalid.
2. **Same environment, embedding, index, and metadata filter?** If not, retrieval may have changed completely.
3. **Did `retrievedSourceIds` change?** If documents are wrong, inspect retrieval, embeddings, ranking, or index.
4. **Right sources, wrong answer?** Inspect the prompt, model ID/version, context length, and how the model uses evidence.
5. **Wrong tool calls?** Inspect tool schema, tool descriptions in prompts, arguments, and outcomes.
6. **Latency/cost increased?** Inspect tokens, model/tool turns, retries, retrieval time, and concurrency limits.
7. **Did evaluator INVALID/ERROR increase?** If so, look for issues in the judge or scoring infrastructure before blaming the application.

A well-isolated test tells you whether a change came from **code, prompt, model, index, or data**. If multiple factors changed at once, run controlled ablations to isolate variables instead of merely comparing aggregate scores.

## 11. Organizing Test Execution in CI/CD

Do not force every pull request to call real cloud models across the entire benchmark. A sensible layering:

| When | Test suite | Pass requirement |
|---|---|---|
| Every commit / pull request | Unit, contract, HTTP stub; vector store container with small fixtures | Zero connection/schema/deterministic logic failures |
| On adapter or DB/index schema change | PGvector/Testcontainers integration; migrations, filters, and cleanup | Proper compatibility and isolated data |
| On prompt, model, embedding, retriever, or tool schema change | Live-model smoke on a few critical cases | No infrastructure failures; key invariants pass |
| Before release | Dataset evaluation with real model, golden/holdout cases | Meets rubric thresholds for relevance, groundedness, factuality, tool accuracy |
| On schedule | Regression evaluation + telemetry vs baseline | Detects quality degradation and latency/cost spikes |
| Post-deployment | Monitor real metrics/traces, sampled evals under data permissions | Investigate incidents and compare against benchmark |

### 11.1. Separating live tests from default tests

The `@Tag("live-ai")` annotation lets the build system separate tests requiring real models. `@EnabledIfEnvironmentVariable` prevents tests from accidentally calling APIs in environments missing the activation flag.

Gradle Groovy DSL example (adapt to the existing project):

```groovy
tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'live-ai'
    }
}

tasks.register('liveAiTest', Test) {
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform {
        includeTags 'live-ai'
    }
    shouldRunAfter tasks.named('test')
}
```

Before running `liveAiTest`, CI must provide the activation variable, secrets, and model configuration. If configuration/credentials are insufficient, **skip or fail with a clear reason** per policy; never report the test as a false PASS.

**An example release gate** might require:

```text
integration_technical_errors == 0
AND successful_evaluation_coverage >= required_coverage
AND relevance_pass_rate >= relevance_threshold
AND groundedness_pass_rate >= groundedness_threshold
AND tool_argument_accuracy >= tool_threshold
AND p95_latency_ms <= latency_budget_ms
AND estimated_cost_per_case <= cost_budget
```

This is a **suggested criteria definition**; thresholds must reflect the project's actual risk and SLA/SLO. Without enough valid cases, pass rates are unreliable and the release gate should not pass automatically.

## 12. Testing Error Branches and Edge Cases

Isolated resources let you create difficult scenarios that would be unsafe in production:

| Scenario | How to simulate in tests | Expectation |
|---|---|---|
| DB missing vector extension | PG container missing init SQL | Startup fails clearly, never recorded as "poor model quality" |
| Embedding dimension mismatches index | Intentionally misconfigure in a dedicated test environment | Reports schema/dimension compatibility error |
| Database reset between runs | Fresh container, seed same fixture | No stale chunks appear |
| Retriever returns no sources | Corpus lacks answer or filter excludes everything | RAG falls back per policy without fabricating |
| Index has old and new sources | Seed `policy-v1` and `policy-v2` with validity metadata | Retrieval/filter uses only currently valid sources |
| Tool returns HTTP 404/503/timeout | WireMock/sandbox response script | Does not emit fake tool results; controlled error handling |
| Model provider returns 429 | Stub/contract test with Retry-After | Retries/defers within budget without retry storm |
| Model returns schema-invalid JSON | Provider stub returns malformed JSON | Validator rejects, never turns into PASS |
| Model stream cut short | HTTP stub emits a few chunks then drops | Never treats incomplete response as success |
| Two runs execute concurrently | Create distinct namespaces/runIds | No cross-reading fixtures, cleanup does not delete another run's data |
| CI lacks API key | Live flag disabled or secret missing | Skips/fails with clear reason, never calls production |
| Prometheus collector unavailable | Test exporter/fake registry | No lost case data; telemetry failure classified |

**Separate infrastructure tests from quality tests:** for example, "DB missing vector extension" must fail technically; "answer says 30 days even though source says 14 days" is a content failure. If both are lumped into FAIL, quality reports cannot explain root causes.

### 12.1. Checking for resource leaks

Do not just verify that the test method finishes. Across multiple runs, observe:

- Does the number of DB connections returned to the pool return to baseline?
- Are subscriptions/HTTP streaming requests canceled?
- Are document IDs from old runs still retrievable?
- Does the tool sandbox affect anything outside its namespace?
- Are queues, caches, and object storage outside Docker cleaned up?
- Do collectors/metrics registries retain state causing subsequent tests to miscount?

Deleting fixtures in `finally` helps, yet does not guarantee cleanup across all crash/timeout/process-kill paths. For remote resources, add TTLs, ownership tags, and managed cleanup jobs.

## 13. Common Mistakes

| Mistake | Why it is dangerous | How to fix |
|---|---|---|
| Calling a real model while using the production vector store | Tests may mix into or mutate real data | Separate DB/index, synthetic datasets, least privilege |
| Using Testcontainers while sharing an unbudgeted provider key | Still risks cloud cost/quota exhaustion | Dedicated test account/key, cost caps, and live flag |
| Pinning only Docker images, ignoring model artifacts | Inference results drift across runs | Record model digest/version and settings |
| Changing prompt, embedding, index, and model in one test | Impossible to tell what caused degradation | Version components and run controlled comparisons |
| Asserting only HTTP 200 / non-null answer | Misses hallucinations or wrong citations | Add semantic evaluation and golden cases |
| Asserting a real LLM sentence verbatim | Flaky on equivalent phrasings | Check invariant facts and rubrics |
| Seeding documents with `runId` without filtering | Retrieval still pulls data from other runs | Use namespaces/schemas and tested filters |
| Test tools calling production APIs | Can trigger real side effects | Sandbox callbacks or HTTP stubs, allowlists |
| Counting SKIPPED/ERROR as PASS | Misrepresents quality reports | Report coverage and statuses separately |
| Using pre-populated cache/index without reset | Tests depend on execution order | Explicit lifecycle, clean seeding, and cleanup |
| Treating fake model latency as real SLOs | Misdiagnoses performance | Measure real models/providers and real infrastructure |
| Adding judge cost into application cost | Distorts cost attribution | Separate app/model and judge telemetry |
| Logging API keys/sensitive prompts in CI logs | Data leakage risk | Secrets, redaction, limited retention |

## 14. Practice Exercise with Completion Criteria

Build a Spring AI test suite for policy Q&A with RAG and order lookup. Use entirely synthetic data:

- `policy-v2`: current exchange period 14 days.
- `policy-v1`: old 30-day period, expired.
- `DH-001`: test order in transit.
- An unanswerable question: "What is the exchange fee at unannounced branches?"

### Part A — Isolated environment

1. Spin up PostgreSQL + pgvector via Testcontainers, enabling the extension and schema per starter version.
2. Configure embedding model, dimensions, and `ChatClient`; verify the Spring context starts.
3. Use `runId` or a dedicated database/schema; seed both policies with `active` metadata and version.
4. Verify queries return only the active policy when filtered.
5. Delete documents and verify cleaned-up cases are no longer retrieved.

### Part B — Real-model integration

1. Run with `RUN_LIVE_AI_IT=true` against a local model or cloud test account.
2. Verify the path `add → embedding → vector search → context → ChatClient`.
3. Ask "Current exchange period?", "Can I exchange after 20 days?", and the unannounced-fee question.
4. Record answers, retrieved source IDs, prompt/model/index versions, tokens, cost, and latency.
5. Score groundedness and fact checking against reference sources; note clearly if a case is unanswerable.

### Part C — Tool calling and observability

1. Create `SandboxOrderTools` with `DH-001` data and provide only this tool to `ChatClient` in the test.
2. Ask "What is the status of order DH-001?"; record the tool call and arguments proposed by the model.
3. Match tool name, `orderId`, call count, and answer content against the fixture.
4. Use HTTP stubs for tool 503/timeout and model 429 scenarios; classify ERROR explicitly.
5. Link `caseId`/`runId` to retrieval/generation/tool/judge traces; separate costs of the two models.

### Part D — Reporting and release

1. Run technical tests on PRs, live smoke when needed, and dataset evaluation before release.
2. Compare baseline against a prompt change: relevance, groundedness, tool accuracy, p95 latency, and estimated cost.
3. Also report evaluation coverage, INVALID/ERROR/SKIPPED, and the list of regression cases.
4. Configure a release gate blocking release if technical errors are unresolved or critical cases fail.

**Question 1.** A test spins up a dedicated PGvector container yet shares a common embedding endpoint; is it fully isolated?  
**Answer:** No. The database is isolated, but the embedding endpoint still has shared quota, cost, and potential external provider drift. Document the isolation boundary clearly and use a dedicated test account or local embedding model when aiming for a self-contained environment.

**Question 2.** The model answers "14 days" correctly, yet `retrievedSourceIds` contains expired `policy-v1`. Can RAG be considered passing?  
**Answer:** You cannot conclude that from the answer alone. Investigate why retrieval picked the old source, whether the answer was actually grounded, and whether the system missed a metadata/ranking bug. Separate **retrieval correctness** from **answer correctness**.

**Question 3.** Out of 100 cases there are 60 PASS, 10 FAIL, 20 ERROR, and 10 SKIPPED. What is the pass rate?  
**Answer:** The pass rate among **70 valid verdicts** is `60/70 ≈ 85.71%`; valid coverage across the whole dataset is `70/100 = 70%`. Never publish 85.71% alone while omitting the 30 cases without verdicts.

**Question 4.** Why does one successful live-model test run not prove prompt B is better than prompt A?  
**Answer:** The sample is too small and models exhibit variance; you need the same dataset/version, same rubric, comparable environment, and same scoring rules, evaluated by group and with controlled repeated runs if necessary.

## 15. Takeaways

- **Integration tests** verify Spring AI components work together; **real-model evaluation** measures semantic quality of the pipeline.
- **Isolated resources** must cover databases/indexes, fixtures, tools, credentials, caches/queues, and telemetry; a cloud model does not become isolated merely because the app runs Testcontainers.
- **Testcontainers PGvector** enables testing add/search/delete, embedding dimensions, schemas, and retrieval with a real dedicated database instead of simulating with H2.
- **Real models** require runtime activation flags, secrets, quotas, budgets, pinned models/versions, and versioned rubrics.
- **Tool calling** in tests must use sandbox callbacks or HTTP stubs; inspect tool invocation traces, not just final answers.
- **Datasets and indexes** require seeding, metadata filters, versioning, and cleanup; never let state leak across runs and corrupt results.
- **Metrics, traces, tokens, cost, and latency** must tie to `runId`/`caseId` and be separated across the application model, judge model, and pipeline stages.
- **CI/CD** should combine unit/contract tests, container integration, live smoke tests, and evaluation on golden/holdout datasets, with explicit coverage and release gates.

A solid integration testing strategy answers two distinct yet closely linked questions: **does the Spring AI system operate properly on controlled resources, and does the quality of the model/RAG/tool pipeline meet requirements on representative data?** When both evaluation outcomes and infrastructure traces are versioned, you have a reliable foundation to pinpoint degradation causes and validate fixes.

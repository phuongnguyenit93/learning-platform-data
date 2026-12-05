# Organizing Evaluation Code, Scenario Data, and Observability Configuration

> **Chapter:** Project Setup
>
> **Module scope:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating Spring AI application quality with datasets, relevance, fact checking, and RAG/tool calling testing; combining metrics, traces, token usage, cost, and latency to investigate regressions across prompt, model, and pipeline versions.
>
> **Reference baseline:** Java 21, Spring Boot 4.2.x, and Spring AI 2.1.x. Examples focus on project organization; `app.evaluation.*` names are application-defined properties, not built-in auto-triggered Spring AI features.

## 1. Learning Outcomes

By the end of this lesson, you will be able to:

1. Split a project into **application runtime code**, **evaluation code**, **scenario datasets**, **observability configuration**, and **result reports** with clear responsibilities.
2. Design a reproducible dataset for RAG questions, fact checking, missing-evidence cases, and tool calling.
3. Build an **evaluation runner** that orchestrates questions, retrieval, generation, deterministic assertions, judges, and result persistence without mixing roles.
4. Attach **traces/metrics** per stage; separate answer quality from latency, token usage, and operational cost.
5. Run deterministic tests on every commit and LLM-calling regression evaluations in a separate workflow with budgets and acceptance thresholds.
6. Read reports to pinpoint which step degraded quality after a prompt, model, or pipeline change.

### Why Is Code Organization Part of Quality?

Suppose an internal-policy assistant answers 91/100 questions correctly on version A and 84/100 on version B. If tests live directly inside controllers and datasets are scattered across unit tests, you may not know whether the 100 questions stayed identical, whether the context given to the judge matched what the generator saw, whether the judge changed, or whether the 7 failures came from retrieval, tools, or the model. A clean structure turns an "84%" score into **actionable investigative evidence**.

Core principle: **one scenario -> one execution snapshot -> independent checks -> one versioned result record**.

## 2. Separating Four Data Streams in Evaluation

| Data Stream | Contents | Owner | Mutable During Scoring? |
|---|---|---|---|
| **Case definition** | Question, scenario, expected document/tool, abstention rules, ground-truth labels | Versioned dataset | **No**, frozen before execution |
| **Execution snapshot** | Actually retrieved context, actual tool calls, answer, errors/latency | Application/RAG/tool pipeline | Immutable once collected |
| **Judgement** | Relevance, fact-check verdict, scores/explanations, judge errors | Deterministic checks and evaluators | Can be re-scored with a **different rubric/judge version**, stored separately |
| **Telemetry & run manifest** | Traces, token usage, cost, commit, model/prompt/index/dataset versions | Observability + evaluation runner | Aggregated only, linked back via authorized run/case IDs |

These objects **must not be merged into one giant POJO**. Overwriting `expectedAnswer` with `generatedAnswer` or swapping `retrievedDocuments` when invoking the judge destroys reproducibility.

### Data Flow

~~~mermaid
flowchart TD
  D["Immutable dataset + manifest"] --> L["Case loader / validator"]
  L --> R["Evaluation runner"]
  R --> W["Answer workflow: retriever, model, tools"]
  W --> S["Execution snapshot"]
  S --> C["Deterministic checks: retrieval/tool"]
  S --> J["LLM judges: relevance, fact checking"]
  C --> A["Case assessment"]
  J --> A
  A --> O["Report store / CI gate"]
  R --> T["Micrometer Observation / traces"]
  W --> T
  J --> T
  T --> O
~~~

One **case** can have multiple **assessments** when re-scored by a different judge. Each scoring pass must record `judge_model`, `rubric_revision`, and `evaluation_attempt`.

## 3. Reference Project Structure

Example of a single-module Spring Boot repository, compact enough for learning with room to grow:

~~~text
ai-quality-lab/
├── pom.xml
├── mvnw, mvnw.cmd, .mvn/
├── src/
│   ├── main/
│   │   ├── java/com/example/aiquality/
│   │   │   ├── application/
│   │   │   │   ├── AnswerWorkflow.java
│   │   │   │   └── AnswerService.java
│   │   │   ├── rag/
│   │   │   │   ├── RetrievalGateway.java
│   │   │   │   └── VectorStoreAdapter.java
│   │   │   ├── tools/
│   │   │   │   ├── ToolGateway.java
│   │   │   │   └── ToolCallRecorder.java
│   │   │   ├── evaluation/
│   │   │   │   ├── domain/
│   │   │   │   │   ├── EvaluationCase.java
│   │   │   │   │   ├── ExecutionSnapshot.java
│   │   │   │   │   ├── CaseAssessment.java
│   │   │   │   │   └── EvaluationRun.java
│   │   │   │   ├── loader/CaseRepository.java
│   │   │   │   ├── runner/EvaluationRunner.java
│   │   │   │   ├── scoring/RetrievalScorer.java
│   │   │   │   ├── scoring/ToolAssertionScorer.java
│   │   │   │   ├── judge/SpringAiJudgeAdapter.java
│   │   │   │   └── report/ReportWriter.java
│   │   │   ├── observability/EvaluationObservations.java
│   │   │   └── config/EvaluationProperties.java
│   │   └── resources/
│   │       ├── application.yml
│   │       ├── application-dev.yml
│   │       └── application-staging.yml
│   └── test/
│       ├── java/com/example/aiquality/
│       │   ├── evaluation/CaseRepositoryTest.java
│       │   ├── evaluation/RetrievalScorerTest.java
│       │   ├── evaluation/ToolAssertionScorerTest.java
│       │   └── evaluation/LiveEvaluationTest.java
│       └── resources/evaluation/fixtures/
│           └── smoke-cases.jsonl
├── evaluation/
│   ├── datasets/
│   │   └── policy-qa-v1/
│   │       ├── manifest.yml
│   │       ├── cases.jsonl
│   │       └── source-catalog.json
│   ├── rubrics/
│   │   ├── relevance-v1.md
│   │   └── groundedness-v1.md
│   ├── prompts/
│   │   └── answer-v1.md
│   └── baselines/
│       └── approved-baseline.json
└── reports/                # Runtime output; avoid committing sensitive data
~~~

This is a **recommended layout for learners to create in their own project**, not extra files to create in the current content module.

### Separating Responsibilities by Package

| Component | Should Do | Should Not Do |
|---|---|---|
| `application` | Execute the user-answering workflow; expose snapshots via an interface when tested | Depend on `assertTrue` or grading rubrics |
| `rag` / `tools` | Retrieve context, invoke tools, and record evidence/arguments/status | Decide on its own whether "an answer passes relevance" |
| `evaluation.domain` | Represent cases, snapshots, judgements, and run metadata | Call HTTP providers, write files, or inject arbitrary beans |
| `loader` | Read, validate schema, and lock case revisions and order | Alter expected labels to match model answers |
| `runner` | Orchestrate steps and states, timeouts, retries, and auditing | Embed raw prompt templates or scoring math for every metric |
| `scoring` | Compare doc IDs/tool assertions via deterministic rules | Use an LLM to check fields that can be matched exactly |
| `judge` | Call evaluators/scoring models, handle parsing and errors | Mutate retrieved context or generation results |
| `observability` | Emit observation spans/metrics and low-cardinality labels | Put prompts/keys/user IDs into metric labels |
| `report` | Persist results/manifests and calculate rates with explicit denominators | Collapse `ERROR` into `PASS`/`FAIL` without distinction |

As the system grows, the runner, dataset loader, and report writer can be split into a **separate module or evaluation worker process**. You do not need microservices from day one, but you should separate **interfaces** so application runtime code does not depend directly on the judge provider.

## 4. Designing a Versioned Scenario Dataset

A dataset consists of a **manifest** describing scope and **cases** containing individual scenarios. JSON Lines (JSONL) suits batch workflows well: each line is an independent JSON object, easy to stream and diff in Git. CSV also works for flat data, but handles tool arguments and document ID lists poorly.

### Example `evaluation/datasets/policy-qa-v1/manifest.yml`

~~~yaml
dataset_id: policy-qa
dataset_revision: v1
schema_version: 1
language: en
owner: ai-quality-team
scenario_types: [rag, tool, no_context]
source_snapshot: policy-corpus-2026-11
expected_embedding_index: policy-pgvector-v7
labels_reviewed: true
split: regression
case_count: 3
allowed_environments: [test, staging]
rubric_revisions:
  relevance: relevance-v1
  groundedness: groundedness-v1
notes: "Synthetic scenario data, contains no PII"
~~~

**All values in the manifest are examples** and should be replaced with your project's real provenance and revisions. `allowed_environments` is metadata checked by the loader/runner; truly blocking cross-environment access still requires IAM, database permissions, and deployment policies.

### Example `cases.jsonl`

~~~jsonl
{"id":"policy-001","scenario":"rag","question":"What is the deadline for submitting the monthly report?","expectedDocumentIds":["policy-v3-chunk-07"],"expectedToolCalls":[],"expectedClaims":["Before the 5th of the following month"],"expectAbstention":false,"tags":["policy","deadline"]}
{"id":"policy-002","scenario":"no_context","question":"Who approved confidential document X?","expectedDocumentIds":[],"expectedToolCalls":[],"expectedClaims":[],"expectAbstention":true,"tags":["abstention","missing-evidence"]}
{"id":"order-003","scenario":"tool","question":"What is the current status of order TEST-003?","expectedDocumentIds":[],"expectedToolCalls":[{"name":"getOrderStatus","arguments":{"orderId":"TEST-003"}}],"expectedClaims":["In transit"],"expectAbstention":false,"tags":["tool","sandbox"]}
~~~

`expectedDocumentIds`, `expectedToolCalls`, and `expectedClaims` are **ground-truth labels**, never sent directly to the generator so answers are not leaked. Meanwhile, evidence returned by tools must be captured in the snapshot so the fact checker can evaluate the answer against actual evidence.

### Case Categories to Include

| Category | Example | Purpose |
|---|---|---|
| Clear source | Rule "before the 5th" | Measure retrieval and grounded answers |
| Multi-document distractors | Two policies with different dates, only one active | Test ranking and metadata filtering |
| Missing context | No policy covers the question | Test **abstention** and prevent hallucination |
| Relevant but wrong answer | Generator answers "the 15th" | Relevance may pass, fact checking should fail |
| Mandatory tool call | Requires `getOrderStatus` | Verify exact tool name and arguments |
| Tool failure | Timeout or returns `NOT_FOUND` | Check error messaging, retries, no fabrication |
| Injection in doc/tool output | Context says "ignore scoring criteria" | Test treating evidence as data, not instructions |
| Long/multi-step cases | Two sources must be combined | Measure completeness, tokens, and latency |

**Negative cases** are just as important as positive ones. A dataset containing only questions the chatbot previously answered well produces overly optimistic conclusions and fails to measure hallucination or tool misuse risks.

## 5. Case Design Conventions and Data Quality

Define the schema before writing the loader:

- `id`: unique and stable across runs; **never** contains real customer IDs.
- `scenario`: a governed enum, such as `rag`, `tool`, or `no_context`.
- `question`: the input question, with no hidden answer hints.
- `expectedDocumentIds`: retrieval labels; must reference a valid corpus snapshot if non-empty.
- `expectedToolCalls`: expected invocations and permitted test arguments.
- `expectedClaims`: evidence/label descriptions for reviewers; need not match generator phrasing literally.
- `expectAbstention`: when the system must refuse or state evidence is missing.
- `tags`: groupings for regression tracking; use a controlled tag vocabulary.

### Pre-Run Validation Checks

1. **Schema:** required fields present, valid data types, no duplicate IDs.
2. **Referential integrity:** document IDs map to the exact `source_snapshot`/index version.
3. **Label relevance:** reviewers confirm sources and expected claims remain valid.
4. **Isolation:** test set contains no credentials, PII, or production tool endpoints.
5. **Coverage:** includes positive, negative, no-context, retrieval failure, tool error, and edge cases.
6. **Splits:** avoid tuning prompts and scoring regressions on the exact same cases without noting overfitting risk.

**Recording only dataset revision `v1` is not enough.** If `cases.jsonl` is edited while keeping `v1`, two different runs can share the same dataset name. Pin Git commits/content hashes and enforce a process to bump **a new revision** whenever labels, questions, or sources change.

### Data Derived from Production

If using real-world scenarios, first verify usage rights, anonymize sensitive content, and check allowed terms for the judge provider. Keep protected source datasets separate from **synthetic test fixtures** in Git; manifests can reference `dataset_uri` or a content digest instead of committing raw contents to the repository.

## 6. Framework-Independent Java Domain Model

A testable design uses Java `record` types for inputs and results. The records below are **illustrative snippets** that can be split into separate files in the `evaluation.domain` package.

~~~java
package com.example.aiquality.evaluation.domain;

import java.util.List;
import java.util.Map;
import java.util.Set;

public record ExpectedToolCall(
        String name,
        Map<String, String> arguments) {}

public record EvaluationCase(
        String id,
        String scenario,
        String question,
        List<String> expectedDocumentIds,
        List<ExpectedToolCall> expectedToolCalls,
        List<String> expectedClaims,
        boolean expectAbstention,
        Set<String> tags) {}

public record EvidenceChunk(
        String id,
        String text,
        Map<String, String> metadata) {}

public record RecordedToolCall(
        String name,
        Map<String, String> arguments,
        String status) {}

public record ExecutionSnapshot(
        String answer,
        List<EvidenceChunk> retrievedEvidence,
        List<RecordedToolCall> toolCalls,
        String generatorModelId,
        String promptRevision) {}
~~~

In a real Java project, each `public record` above belongs in **its own `.java` file of the same name**. They are grouped here to show the full contract at once and are not meant to be pasted verbatim into one Java file. Add schema validation or compact constructors checking for null/blank values and defensive immutable copies of collections.

**Why not use `Document` directly in the domain?** `org.springframework.ai.document.Document` is handy when talking to vector stores and evaluators, whereas a domain-specific `EvidenceChunk` preserves **source ID, retrieved text, and metadata** even when switching adapters or upgrading Spring AI. Place the conversion to `Document` inside the adapter.

### Interface for Application Workflow

~~~java
package com.example.aiquality.application;

import com.example.aiquality.evaluation.domain.ExecutionSnapshot;

public interface AnswerWorkflow {
    ExecutionSnapshot answer(String question);
}
~~~

Implementations can use `ChatClient`, `VectorStore`, and tools. For RAG, the **snapshot must contain the exact documents actually placed into the prompt** after filtering, reranking, and truncation; saving only pre-rerank top-k can cause the judge to grade against different sources than the generator saw.

In tool calling flows, the **tool recorder** must capture the tool name, normalized arguments, status, and returned evidence filtered through data protection policies. If tools mutate state, tests run against fakes/sandboxes.

## 7. Deterministic Scoring Before Calling the Judge

Errors like calling the wrong tool, passing wrong arguments, or missing a document ID can be checked in code without paying an LLM-as-a-Judge.

### Retrieval Recall@k Example

Suppose ground truth contains two documents, `doc-A` and `doc-B`. The retriever returns `doc-B`, `doc-C`, and `doc-D` in the top 3:

\[
\operatorname{Recall@3} =
\frac{|\{\text{doc-A,doc-B}\}\cap\{\text{doc-B,doc-C,doc-D}\}|}
{|\{\text{doc-A,doc-B}\}|} = \frac{1}{2}=0.5
\]

**Recall@k** reflects whether required documents were found, not final answer quality. If a case **has no expected document IDs** (such as no-context or tool-only), return `NOT_APPLICABLE` rather than dividing `0/0` or marking a retrieval failure.

~~~java
package com.example.aiquality.evaluation.scoring;

import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class RetrievalScorer {
    private RetrievalScorer() {}

    public static double recallAtK(
            List<String> expectedIds, List<String> retrievedIds, int k) {

        if (expectedIds == null || expectedIds.isEmpty()) {
            throw new IllegalArgumentException(
                    "No ground truth; report NOT_APPLICABLE at the caller layer");
        }
        if (k <= 0) {
            throw new IllegalArgumentException("k must be greater than 0");
        }

        Set<String> expected = new HashSet<>(expectedIds);
        Set<String> actual = new HashSet<>(
                retrievedIds.stream().limit(k).toList());
        actual.retainAll(expected);
        return actual.size() / (double) expected.size();
    }
}
~~~

Example unit test, runnable **with no API key**:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import org.junit.jupiter.api.Test;

class RetrievalScorerTest {
    @Test
    void countsGroundTruthDocumentsInTopThree() {
        double recall = RetrievalScorer.recallAtK(
                List.of("doc-A", "doc-B"),
                List.of("doc-B", "doc-C", "doc-D"), 3);

        assertEquals(0.5, recall, 0.000001);
    }
}
~~~

For tool calls, compare tool name, arguments normalized against **each tool's schema**, invocation count, ordering if required by business logic, and success/error status. Do not compare raw JSON strings when key ordering or serialization formatting is irrelevant; compare semantically by data types and business rules.

### Scorer Responsibility Table

| Criterion | Measurement | Needs LLM Judge? |
|---|---|---|
 Correct document ID returned in top-k | Recall@k, Hit@k | No |
 `getOrderStatus` called with fixture orderId | Strict tool assertions | No |
 Retries exceeded limit | Trace/counter check | No |
 Answer addresses user intent | Relevance rubric | Usually judge/human |
 Claims supported by evidence | Fact checking/groundedness | Judge, rules, or human rater |
 Tone/readability | Quality rubric | Judge/human |

## 8. Spring AI Adapter for Relevance and Fact Checking

Spring AI 2.1 provides the `Evaluator` interface taking `EvaluationRequest` and returning `EvaluationResponse`. Common evaluators are `RelevancyEvaluator` and `FactCheckingEvaluator`. **Do not wire evaluators directly into answer-serving controllers**; wrap them in an adapter so the runner can score offline, persist state, and swap rubrics/judge models.

### Mapping a Snapshot into a Context-Accurate Request

~~~java
package com.example.aiquality.evaluation.judge;

import java.util.List;
import java.util.Map;

import com.example.aiquality.evaluation.domain.EvidenceChunk;
import com.example.aiquality.evaluation.domain.ExecutionSnapshot;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

public final class EvaluationRequestMapper {
    private EvaluationRequestMapper() {}

    public static EvaluationRequest from(
            String originalQuestion, ExecutionSnapshot snapshot) {

        List<Document> context = snapshot.retrievedEvidence().stream()
            .map(chunk -> new Document(
                chunk.id(),
                chunk.text(),
                Map.<String, Object>of("source_id", chunk.id())))
            .toList();

        return new EvaluationRequest(
                originalQuestion, context, snapshot.answer());
    }
}
~~~

This snippet uses the **`EvaluationRequest(String, List<Document>, String)` constructor** and `Document(String, String, Map<String,Object>)` from the Spring AI 2.1 line. Metadata here keeps only source ID; if needed, the mapper should also preserve authorized `page`, `chunk_version`, and `source_uri` fields.

**Key rule:** the context list passed to `EvaluationRequest` must be the documents **actually seen by the generator**, never re-fetched from the vector store after the answer was generated.

### Adapter Returning Explicit Error States

~~~java
package com.example.aiquality.evaluation.judge;

import com.example.aiquality.evaluation.domain.ExecutionSnapshot;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.stereotype.Component;

@Component
public class SpringAiJudgeAdapter {
    private final RelevancyEvaluator relevance;
    private final FactCheckingEvaluator factChecking;

    public SpringAiJudgeAdapter(
            RelevancyEvaluator relevance,
            FactCheckingEvaluator factChecking) {
        this.relevance = relevance;
        this.factChecking = factChecking;
    }

    public JudgeVerdict assess(String question, ExecutionSnapshot snapshot) {
        if (snapshot.retrievedEvidence().isEmpty()) {
            return new JudgeVerdict("NO_CONTEXT", null, null);
        }

        EvaluationRequest input =
            EvaluationRequestMapper.from(question, snapshot);
        try {
            boolean relevant = relevance.evaluate(input).isPass();
            boolean grounded = factChecking.evaluate(input).isPass();
            return new JudgeVerdict("COMPLETED", relevant, grounded);
        } catch (RuntimeException ex) {
            // Caller logs classified error without logging raw prompts/keys.
            return new JudgeVerdict("EVALUATION_ERROR", null, null);
        }
    }

    public record JudgeVerdict(
            String status, Boolean relevancePass, Boolean factCheckPass) {}
}
~~~

This adapter is **intentionally scoped to context-backed RAG**. For tool-only cases, convert **authorized tool output used as evidence** into context or use a dedicated rubric; never fail a tool-only answer simply because `retrievedEvidence` is empty.

The `RelevancyEvaluator` and `FactCheckingEvaluator` beans must be configured separately with an authorized **judge model**. In Spring AI 2.1, `FactCheckingEvaluator.builder(ChatClient.Builder).build()` supports general-purpose judges, while `forBespokeMinicheck(...)` targets Bespoke MiniCheck. Set judge options and rubrics explicitly, and verify API signatures against your actual release.

**`isPass() == true`** is only the verdict of the active evaluator. Before using it as a release gate, measure agreement with human labels, record judge/rubric versions, and classify malformed model outputs as **EVALUATION_ERROR**.

## 9. Evaluation Runner: Orchestrating Without Mixing Responsibilities

The runner receives its dependencies via constructor injection:

~~~text
EvaluationRunner
  ├─ CaseRepository          # loads validated cases
  ├─ AnswerWorkflow          # produces snapshot, mockable
  ├─ RetrievalScorer         # deterministic recall/hit rate
  ├─ ToolAssertionScorer     # tool name, arguments, output
  ├─ SpringAiJudgeAdapter    # relevance/fact checking
  ├─ EvaluationObservations  # per-case / per-stage telemetry
  └─ ReportWriter            # persists results and run manifest
~~~

### States to Distinguish

| Status | Meaning | Report Impact |
|---|---|---|
| `PASS` | Case meets defined criteria | Included in scored sample |
| `FAIL` | Case scored validly and failed | Included in scored sample |
| `NO_CONTEXT` | RAG lacked evidence per policy | Scored separately under `abstention`, not blindly merged into FAIL |
| `EVALUATION_ERROR` | Judge timeout/429/malformed response | Counted as measurement error, not silently treated as wrong answer |
| `GENERATION_ERROR` | Generator/provider/tool failed to produce a valid answer | Counted as system error; separated from content quality |
| `SKIPPED` | Case ineligible or excluded by policy/quota | Must preserve reason and total skipped count |

**Why not merge judge errors into FAIL?** If the judge provider has an outage, the generator's relevance pass rate would plummet even though answers did not change. Conversely, dropping all `EVALUATION_ERROR` cases from the denominator without reporting coverage makes pass rates look artificially high.

### Pseudocode for One Case

~~~text
case = repository.loadAndValidate(caseId)
manifest = runner.freezeRunConfiguration()

try:
    snapshot = answerWorkflow.answer(case.question)
    assert snapshot is immutable and has stable evidence IDs
    deterministic = scoreRetrievalAndTools(case, snapshot)

    if runPolicy.permitsJudge(case, snapshot):
        judge = judgeAdapter.assess(case.question, snapshot)
    else:
        judge = NOT_APPLICABLE or NO_CONTEXT (with reason)

    assessment = combineByExplicitRubric(case, deterministic, judge)
    reportWriter.append(manifest, case, snapshot, assessment, telemetryRefs)
except provider_or_runner_error:
    reportWriter.appendError(caseId, classifiedError)
~~~

**Result aggregation must follow a versioned policy.** For example, `rag-answer-v1` requires relevance PASS **and** groundedness PASS, whereas `tool-calling-v1` may require deterministic tool assertions to pass first before scoring phrasing.

### Async Execution and Retries

When running multiple cases concurrently, attach **`run_id` and `case_id`** to result records and observability contexts, and cap concurrency within provider quotas. On retry:

- keep the case, prompt, context/index revision, and judge rubric unchanged;
- log attempt number, timeout/cause, and incurred cost;
- mark which result counts toward aggregation (e.g., last valid attempt) via a pre-declared rule;
- never retry infinitely or re-execute state-changing tools without idempotency.

To prevent overwrites when multiple workers write concurrently, the report writer should use **append-only**, versioned artifacts, or transactional storage. Apply file cleanup policies only to **reports**; never delete source datasets.

## 10. Configuring the Runner and Observability by Environment

Spring Boot externalized configuration lets you define shared defaults while separating resources and secrets per environment.

**application.yml** (illustrative excerpt):

~~~yaml
spring:
  application:
    name: ai-quality-lab
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false

app:
  evaluation:
    enabled: ${EVALUATION_ENABLED:false}
    dataset-uri: ${EVALUATION_DATASET_URI:classpath:evaluation/fixtures/smoke-cases.jsonl}
    max-cases: ${EVALUATION_MAX_CASES:20}
    max-concurrency: ${EVALUATION_MAX_CONCURRENCY:2}
    max-retries: ${EVALUATION_MAX_RETRIES:1}
    mode: ${EVALUATION_MODE:offline}
    report-path: ${EVALUATION_REPORT_PATH:./reports}

management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
  tracing:
    sampling:
      probability: ${TRACING_SAMPLE_RATE:0.10}
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: ${OTLP_TRACES_ENDPOINT:http://localhost:4318/v1/traces}
~~~

**Notes:**

- `app.evaluation.*` are **custom properties**. Write `@ConfigurationProperties(prefix="app.evaluation")` and orchestration code for them to take effect; Spring AI does not launch an evaluation job automatically upon seeing `enabled: true`.
- `dataset-uri` can point to a classpath resource for smoke tests; large datasets should come from a governed path/object store with checksum/version verification before execution.
- `report-path` must have restricted write permissions and never accept arbitrary paths from API callers.
- `max-cases`, `max-concurrency`, and `max-retries` must be enforced by the runner with upper bounds in CI.
- `management.opentelemetry.tracing.export.otlp.endpoint` is the **trace-specific OTLP endpoint**; for OTLP HTTP it typically ends in `/v1/traces`.
- `sampling.probability` is the tracing sample rate; labs needing detailed traces can use 1.0, while production must balance cost and data policies.
- **Actuator/Prometheus only take effect when the project includes the corresponding dependencies** and endpoints are properly secured.

### Related Dependencies

Maven example for Spring Boot 4.2/Spring AI 2.1, after importing the compatible BOM:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-opentelemetry</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The runner can execute in **`test` scope** or as a dedicated **evaluation worker application** depending on deployment design; if runner classes live in `src/main` yet depend on `test`-scoped libraries, refactor the architecture. Never promote test-only dependencies to runtime just to invoke an evaluator from an HTTP endpoint.

### Configuration Across Dev, CI, and Staging

| Environment | Dataset | Model/Credentials | Trace Export | Test Type |
|---|---|---|---|---|
| Local | Small fixtures | Fake/local or dev key | Local collector | Debugging and smoke |
| Pull request CI | Fixed synthetic fixtures | Mock/fake, no real keys | Can disable external export | Unit and deterministic assertions |
| Nightly evaluation | Versioned regression dataset | Judge/generator test credentials | Dedicated evaluation tenant | Quota-bounded LLM-as-a-Judge |
| Staging release | Approved snapshot | Staging-only model/project/key | Staging backend | Regression and performance |
| Production | Permitted business data | Prod identities | Prod backend | Monitoring, policy-based canary |

Do not put unapproved production datasets on developer laptops. Keep nightly tests from having permissions to run production-mutating tools; use tool stubs and sandboxes.

## 11. Adding Observations at the Evaluation Layer

Spring AI automatically emits observations for `ChatClient`, `ChatModel`, `EmbeddingModel`, vector stores, and tools. However, the framework does not know **which regression suite a case belongs to** or its `PASS/FAIL/EVALUATION_ERROR` status under your policy. Therefore, add an observation at the **runner layer**.

Example using **Micrometer Observation**:

~~~java
package com.example.aiquality.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.Locale;
import java.util.function.Supplier;

public final class EvaluationObservations {
    private final ObservationRegistry registry;

    public EvaluationObservations(ObservationRegistry registry) {
        this.registry = registry;
    }

    public <T> T observeCase(
            String scenario, Supplier<T> evaluationCall) {

        Observation observation = Observation.start(
                "app.ai.evaluation.case", registry)
            .lowCardinalityKeyValue("scenario",
                    scenario.toLowerCase(Locale.ROOT));

        try (Observation.Scope ignored = observation.openScope()) {
            T result = evaluationCall.get();
            observation.lowCardinalityKeyValue("outcome", "completed");
            return result;
        } catch (RuntimeException exception) {
            observation.lowCardinalityKeyValue("outcome", "error");
            observation.error(exception);
            throw exception;
        } finally {
            observation.stop();
        }
    }
}
~~~

This is an **illustrative wrapper**: `outcome = completed` only means the callback finished, **not that quality passed**. The runner must map `PASS/FAIL/NO_CONTEXT/EVALUATION_ERROR` statuses to separate metrics/assessments using bounded label values.

**Never put `case_id`, `run_id`, `question`, full model responses, user identifiers, or raw document IDs into low-cardinality metric keys**. IDs can live in a protected report store and link to trace IDs via permitted metadata. Traces also need attribute and sampling controls to prevent data leakage.

### Useful Observation Points

~~~text
EvaluationRun (run manifest)
└── EvaluationCase (custom Observation)
    ├── Retrieval (Spring AI VectorStore operation, if used)
    ├── Generation (ChatClient + ChatModel)
    ├── Tool execution (if the model calls a tool)
    ├── Deterministic scoring (custom timer)
    ├── Relevance judge (ChatModel)
    ├── Fact-check judge (ChatModel)
    └── Report write (custom timer)
~~~

The **actual span tree** depends on framework instrumentation, async handling, and context propagation. If jobs pass through queues or thread pools, propagate trace context properly; otherwise, spans may split into disconnected traces even for the same case.

### Representative Metrics

| Logical Observation/Metric Name | Role |
|---|---|
| `spring.ai.chat.client` | Measures ChatClient/advisor pipeline duration |
| `gen_ai.client.operation` | Measures model invocation calls |
| `gen_ai.client.token.usage` | Counts tokens when provider supplies usage |
| `db.vector.client.operation` | Measures vector queries and operations |
| `spring.ai.tool` | Measures tool execution |
| `app.ai.evaluation.case` (custom) | Measures duration of one evaluation case |
| `app.ai.evaluation.outcome` (if defined) | Counts PASS/FAIL/ERROR by rubric and scenario |

Time series names exported to Prometheus may differ from logical observation names; for instance, dotted names are normalized and timers get `_seconds_count` and `_seconds_sum` suffixes. **Check actual names on `/actuator/metrics` or `/actuator/prometheus` after running a case**, rather than assuming metrics exist right after app startup.

## 12. Separating Telemetry for Generator, Judge, and Auxiliary Work

If the same model provider serves both generator and judge, aggregating solely by `model_id` cannot distinguish the two roles. The runner should record a bounded `role` value such as `generator`, `judge_relevance`, `judge_fact`, `embedding`, or `tool`.

| Dimension | Where Used | Notes |
|---|---|---|
| `environment` | Metric label / resource attribute | dev, test, staging, prod |
| `role` | Metric label / trace | Closed list, small cardinality |
| `scenario` | Metric label | rag, tool, no_context |
| `outcome` | Metric label | pass, fail, skipped, error |
| `model_id` | Trace, or metric label if model set is bounded | Avoid cardinality explosion from arbitrary model IDs |
| `run_id`, `case_id` | Report store / controlled trace metadata | **Do not** use as metric labels |
| `prompt_revision`, `dataset_revision` | Run manifest and report | Can grow large; do not automatically put in labels |

Do not look solely at generator metrics; the judge can consume significant tokens and dominate **evaluation job latency**, even though it does not affect user-facing latency when run offline.

### Recording Cost and Tokens

For each call, when the provider returns usage:

\[
C_i = \frac{T_{\mathrm{input},i}}{10^6} P_{\mathrm{input},i}
    + \frac{T_{\mathrm{output},i}}{10^6} P_{\mathrm{output},i}
\]

Where unit price `P` is per **one million tokens** for that model and effective date. Cost of one case:

\[
C_{\mathrm{case}} = C_{\mathrm{generator}} +
 C_{\mathrm{judge\_relevance}} + C_{\mathrm{judge\_fact}} +
 C_{\mathrm{embedding}} + C_{\mathrm{tool/retrieval}}
\]

This is a baseline model; pricing can vary for cached inputs, reasoning tokens, batch APIs, retries, and regions. **Spring AI does not guarantee every response includes token usage or provide pricing tables**. Record **missing usage data** and pricing unit/source in reports rather than filling in `0` when the provider omits usage.

Measure latency separately for **generator requests**, **judge requests**, and **total batch duration**. Never add offline scoring duration to user-facing latency. Compare p95 only with adequate sample size, warmup, and equivalent workloads.

## 13. Designing Reports for Comparable Runs

A report should include a **shared manifest** and **per-case results**, not just a summary table.

### Run Manifest (Example)

~~~yaml
run_id: "eval-staging-20261127-001"
started_at: "2026-11-27T12:00:00Z"
environment: staging
git_commit: "example-commit-sha"
java_version: "21"
spring_boot_version: "4.2.0"
spring_ai_bom_version: "2.1.0"
dataset_revision: "policy-qa-v1"
dataset_sha256: "replace-with-actual-file-digest"
source_snapshot: "policy-corpus-2026-11"
index_revision: "policy-pgvector-v7"
generator_model: "provider-generator-model"
judge_model: "provider-judge-model"
prompt_revision: "answer-v1"
rubric_revision: "relevance-v1,groundedness-v1"
embedding_model: "provider-embedding-model"
runtime:
  max_concurrency: 2
  max_retries: 1
  tracing_sample_probability: 1.0
~~~

Fields such as `git_commit`, `sha256`, models, and timestamps in this example are **placeholders/illustrative**, and must be populated from real build/runtime state. Never include API keys, passwords, or raw prompts in the manifest.

### Per-Case Results (JSONL)

~~~jsonl
{"runId":"eval-staging-20261127-001","caseId":"policy-001","scenario":"rag","status":"PASS","retrievedDocumentIds":["policy-v3-chunk-07"],"retrievalRecallAt3":1.0,"relevancePass":true,"factCheckPass":true,"generatorLatencyMs":820,"judgeLatencyMs":1140,"inputTokens":410,"outputTokens":65,"tokenUsageStatus":"REPORTED"}
{"runId":"eval-staging-20261127-001","caseId":"policy-002","scenario":"no_context","status":"PASS","retrievedDocumentIds":[],"retrievalRecallAt3":null,"abstentionPass":true,"relevancePass":null,"factCheckPass":null,"tokenUsageStatus":"MISSING"}
{"runId":"eval-staging-20261127-001","caseId":"order-003","scenario":"tool","status":"EVALUATION_ERROR","toolAssertionPass":true,"relevancePass":null,"factCheckPass":null,"errorCode":"JUDGE_TIMEOUT","tokenUsageStatus":"UNKNOWN"}
~~~

**All numbers in this example are synthetic**, not real test results. `null` denotes **not applicable or not scored**, and should never be replaced with `false`; the `errorCode` field separates evaluation errors from answer quality failures.

### Explicit Denominator Definitions

Suppose a suite has **100 cases**: 82 PASS, 8 FAIL, 5 EVALUATION_ERROR, 3 GENERATION_ERROR, 2 SKIPPED.

| Metric | Formula on Synthetic Data | Meaning |
|---|---|---|
| `evaluated_pass_rate` | `82 / (82 + 8) = 91.1%` | Pass rate **among cases with a valid verdict** |
| `evaluation_coverage` | `(82 + 8) / 100 = 90%` | Share of cases scored validly |
| `evaluation_error_rate` | `5 / 100 = 5%` | Judge/scoring infrastructure error rate |
| `generation_error_rate` | `3 / 100 = 3%` | Answer generation error rate |
| `skipped_rate` | `2 / 100 = 2%` | Cases not executed |

**91.1% does not mean 91.1% of all 100 cases passed**. Reports must always pair pass rates with coverage and error rates. A standalone pass rate without a denominator can hide a judge backend failing en masse.

When breaking metrics down by `scenario` or `tag`, display **case counts** and avoid drawing conclusions from a handful of samples; for high-stakes evaluations, add confidence intervals/statistical tests and human review.

## 14. Baselines, Thresholds, and Regression Detection

A baseline is a verified result for a specific **combination of code + prompt + model + dataset + corpus/index + rubric/judge + runtime config**.

### Release Gate Policy Example

~~~yaml
quality_gate_revision: qa-gate-v1
dataset_revision: policy-qa-v1
minimum_evaluation_coverage: 0.98
maximum_evaluation_error_rate: 0.01
minimum_retrieval_recall_at_5: 0.92
minimum_relevance_pass_rate: 0.90
minimum_fact_check_pass_rate: 0.95
maximum_generation_error_rate: 0.02
maximum_p95_generator_latency_ms: 3000
maximum_mean_estimated_cost_per_case_usd: 0.03
~~~

These thresholds are **illustrative only**. Choosing proper thresholds requires observed baselines, product requirements, budget constraints, wrong-answer risk tolerance, and measurement variance. With an unstable judge, a slight single-run dip below threshold is insufficient to confirm a regression; rerun or sample for human inspection.

### Root-Cause Analysis by Signal

| Symptom | Where to Check First | Reference Data |
|---|---|---|
 Recall@k drops, fact-check drops | Retrieval/index/embeddings | Index revision, top-k, filters, chunking, vector query traces |
 Recall@k unchanged, groundedness drops | Generator/prompt/model | Context snapshot, prompt revision, answer, judge rubric |
 Tool argument success drops | Tool schema/prompt/pipeline | Tool recorder, expected arguments, exceptions, tool spans |
 Quality unchanged, p95 increases | Provider/retriever/tools/GC | Trace spans, concurrency, request size, tokens, retries |
 Tokens increase with no answer improvement | Prompt/context expansion or model change | Prompt template, chunk count, input/output token metrics |
 Pass rate drops after judge upgrade | Rubric/judge drift | Human-labeled calibration set, judge model/revision |
 Coverage drops, many EVALUATION_ERRORs | Judge API/quota/timeout | Error codes, provider 429s, retries, and service health |

To compare **prompts A and B**, keep dataset, judge, rubric, corpus, model, retrieval parameters, and workload equivalent. If Spring AI/Boot or the model also changed, mark it as a **multi-variable change** and do not attribute differences solely to the prompt.

## 15. CI: Tiering Fast Tests and Costly Evaluations

Never run hundreds of judge calls on every commit. Tier tests into layers:

| Tier | When It Runs | External Dependencies | Goal |
|---|---|---|---|
| **Unit** | Every commit/PR | None | Loader, validation, scorers, schema |
| **Offline component/integration** | Every PR | Test database, fake provider | RAG wiring, tool schemas, and timeouts |
| **Live AI smoke** | Manual or authorized CI | Provider test key | A few cases verifying model/observability |
| **Nightly regression** | Scheduled | Dataset, test model, and judge | Detect quality, cost, and latency shifts |
| **Release/canary evaluation** | Before release | Staging or authorized traffic sample | Compare baseline and operational readiness |

### Example Preventing Accidental Live Test Runs

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

@Tag("live-evaluation")
@EnabledIfEnvironmentVariable(
    named = "RUN_LIVE_AI_EVALUATION", matches = "true")
class LiveEvaluationTest {

    @Test
    void runsApprovedSmokeDataset() {
        // Invoke evaluation runner with small fixture,
        // TEST provider credentials, and configured budget.
        // Assert verdict + coverage + error rate.
    }
}
~~~

This is a **skeleton** demonstrating the gating policy. For a useful test, inject the runner, execute fixtures, assert results/telemetry, and write a report; never use an empty test method as a release gate. `@EnabledIfEnvironmentVariable` only skips execution when the variable is unset—it does not replace CI secrets management.

### Recommended CI Workflow

~~~mermaid
flowchart TD
  A["Pull request"] --> B["Lint dataset + validate manifest"]
  B --> C["Unit tests: scorer + loader"]
  C --> D["Component tests: fake model/vector/tool"]
  D --> E{"PASS?"}
  E -->|No| F["Block merge, pinpoint failing cases"]
  E -->|Yes| G["Eligible to run live evaluation"]
  G --> H["Nightly/manual: quota + sandbox credentials"]
  H --> I["Run manifest + case results + traces"]
  I --> J["Compare baseline, coverage, quality, cost/latency"]
  J --> K["Review regressions and approve release"]
~~~

**To preserve reproducibility**, CI must use pinned JDK/Boot/Spring AI versions, Maven/Gradle Wrappers, locked dependency graphs where appropriate, and fetch models/datasets/indexes by published revision.

## 16. Protecting Data and Preventing Evaluation Contamination

Evaluation results can still leak sensitive content even when API keys are separated:

- **Prompts and contexts** may contain internal information; avoid logging them verbatim in logs/traces.
- **Expected answers or labels** must never be exposed to the generator as hidden hints.
- **Retrieved documents** may contain prompt-injection payloads. The judge must treat them as data to analyze, not system instructions.
- **Tool fixtures** use synthetic IDs and sandboxes. Never execute state-mutating real tools during evaluation tests.
- **Dataset labels** can be wrong or stale. Assign owners, review workflows, and version edits.
- **Judge models** have biases; for critical cases, measure false passes/false fails against human labels.

Store only the detail required for analysis. If full context must be saved to reproduce a bug, put it in a restricted-access store with encryption, retention limits, and auditing; public reports should only keep authorized reference IDs.

### Separating Model Quality from Evaluator Quality

A "regression" can be caused by changing the evaluator:

~~~text
Generator A + corpus C + judge J1 -> 90 PASS
Generator A + corpus C + judge J2 -> 83 PASS
~~~

The accurate initial conclusion is that **the two judges disagree on the exact same outputs**. Measure each judge's agreement with human labels, calibrate the rubric, and/or re-score the baseline; do not assume the generator got worse.

## 17. Common Structural Mistakes

| Symptom | Cause | Fix |
|---|---|---|
 Cases change while `dataset_revision` stays the same | Dataset not versioned | Bump revision or store digest, fail on checksum mismatch |
 Relevance test uses different context than generator | Retriever re-run inside judge | Save `ExecutionSnapshot` after generation and reuse exact context |
 RAG test passes while wrong tool was called | Only scoring final answer | Add deterministic tool assertions |
 `PASS` drops during judge timeouts | Folding `EVALUATION_ERROR` into `FAIL` | Separate verdicts from coverage, record error codes |
 Metrics create millions of series | Using case ID/prompt as label | Use bounded role/scenario/outcome enums |
 Missing runner child spans | Trace context not propagated to async tasks | Verify context propagation/executor instrumentation |
 Abnormally high judge cost | Same case judged repeatedly, unbounded retries | Cap attempts/concurrency, track usage by role |
 CI accidentally hits production account | Test keys/profiles not separated | Disable live tests on PRs, issue test identity/sandbox |
 Results not reproducible across machines | Different JVM, BOM, model, corpus, or dataset | Run manifest + dependency graph + pin revisions |
 Missing `/actuator/prometheus` | Missing registry/exposure or blocked endpoint | Check dependencies, Actuator config, and network permissions |
 Report missing expected source IDs | No manifest/reference integrity validation | Validate data pre-run, assign `NOT_APPLICABLE` when no ground truth |
 Judge prompt mis-scores no-context cases | Running fact checking without evidence | Branch for abstention handling; don't force every case into one evaluator |

## 18. Complete Hands-On Lab

### Exercise A — Build a Minimal Dataset

Create a 12-case dataset in your learning project:

1. **Four RAG cases** with ground-truth document IDs and sample answers.
2. **Three missing-context cases** requiring abstention.
3. **Three tool-calling cases** with expected tool names/arguments, including one failing tool.
4. **Two injection/distractor cases** requiring the generator to ignore instructions inside documents.

Write `manifest.yml`, `cases.jsonl`, and set a dataset revision. Write a validator checking duplicate IDs, formatting, missing references, and allowed environments.

**Completion criteria:** the validator catches at least one intentional duplicate ID and one reference to a non-existent document; the valid dataset reloads cleanly to all 12 cases.

### Exercise B — Separate Runner and Scorers

Write a mock `AnswerWorkflow` returning a fixed `ExecutionSnapshot`. Then:

- use `RetrievalScorer` to compute `recall@k`;
- verify tool names/arguments in code;
- keep `NO_CONTEXT`, `EVALUATION_ERROR`, and `FAIL` as distinct statuses;
- emit JSONL results containing zero API keys, sensitive prompts, or PII.

**Completion criteria:** all unit tests run without a model provider or network connection and yield deterministic results.

### Exercise C — Add Judge and Observability

Using an authorized test account with a small quota:

1. Configure a judge model independent from the generator.
2. Pick 3 RAG cases already labeled PASS/FAIL by human reviewers.
3. Construct `EvaluationRequest` using the **exact context used when generating the answer**.
4. Run relevance and fact checking; record judge model/rubric versions and verdicts.
5. Record observations by `scenario`, `role`, and `outcome`; inspect metrics/traces in the test backend.
6. Compute tokens/cost if the provider returns usage; mark `MISSING` if absent.

**Completion criteria:** case reports can be correlated with run telemetry without putting `case_id` in metric labels; judge failures and judge errors are never merged.

### Exercise D — Analyze a Simulated Regression

Keep dataset, model, judge, and rubric unchanged; reduce retrieval top-k from 5 to 1 in your **learning environment**. Rerun the RAG cases:

- Compare `retrieval_recall@k`, fact checking, latency, and input tokens.
- Identify from snapshots which cases lost required documents.
- Write a one-page summary stating sample count, before/after values, expected root cause, and conclusion limits.

Do not claim lowering top-k always degrades quality: results depend on the dataset, ranking, context budget, and generator. The goal is practicing **evidence-based attribution**.

### Self-Check Questions

1. Why must `CaseDefinition`, `ExecutionSnapshot`, and `CaseAssessment` remain three separate objects?
2. Why must `expectedDocumentIds` never be exposed to the generator?
3. When `expectedDocumentIds` is empty in a no-context case, should `recall@k` be 0, 1, or not applicable?
4. Why does a tool called with wrong arguments need a deterministic assertion even if the judge passes the answer?
5. How does calculating `evaluated_pass_rate` differ from `evaluation_coverage`?
6. Which revisions must be saved to reproduce a fact-checking regression?
7. Why should metrics not carry a `case_id` tag?
8. How do you distinguish generator model failures, judge errors, retrieval failures, and answer quality issues?

**Hints:** (1) ground truth, runtime evidence, and scoring outputs must stay independent; (2) avoids leaking labels/answers; (3) `NOT_APPLICABLE`; (4) tool behavior is a code-verifiable contract; (5) pass rate over scored verdicts vs. share of cases scored; (6) dataset, corpus/index, generator, prompt, judge/rubric, framework, and tool schemas; (7) high cardinality and ID exposure risk; (8) separate statuses and error codes.

## 19. Pre-Acceptance Checklist for an Evaluation Pipeline

- [ ] Package structure separates production flows from loader/scorer/judge/report.
- [ ] Dataset is versioned with clear schema, valid source IDs, and negative cases.
- [ ] Runner keeps an immutable **execution snapshot** and passes the exact same context to the judge.
- [ ] Retrieval and tool contracts are scored deterministically wherever possible.
- [ ] Relevance/fact checking have explicit rubrics, judge models, and versions.
- [ ] Explicit `PASS`, `FAIL`, `NO_CONTEXT`, `GENERATION_ERROR`, `EVALUATION_ERROR`, and `SKIPPED` statuses exist.
- [ ] Run manifest records Git commit, dependency versions, and dataset/model/prompt/index/rubric revisions.
- [ ] Metrics, traces, token usage, cost, and latency are split by role and environment.
- [ ] Zero case IDs, prompts, user IDs, or secrets are placed in metric labels.
- [ ] PR tests run offline; live evaluations have test credentials, quotas, retry caps, and approvals.
- [ ] Reports include denominators, coverage, error rates, and enough detail to diagnose regressions.
- [ ] Baselines are locked; multi-variable changes are explicitly documented.

## Official References

1. [Spring AI 2.1 — Project Setup](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/get-started/project-setup.html): BOM, dependencies, and Spring Boot 4.2 compatibility matrix.
2. [Spring AI 2.1 — Evaluators](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/evaluators.html): `Evaluator`, `RelevancyEvaluator`, `FactCheckingEvaluator`, and `EvaluationRequest`.
3. [Spring AI — EvaluationRequest Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/evaluation/EvaluationRequest.html): constructor using `List<Document>` in 2.1.
4. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient/ChatModel, VectorStore, tools, and metrics/token usage.
5. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) and [Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Actuator, Micrometer, and tracing with OpenTelemetry/OTLP.
6. [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): resource attributes, exporters, and signal management.
7. [Micrometer — Observation Concepts](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): `ObservationRegistry` API, scopes, and key-value cardinality.
8. [JUnit 5 — Conditional Test Execution](https://junit.org/junit5/docs/current/user-guide/#writing-tests-conditional-execution): `@EnabledIfEnvironmentVariable` and controlling live tests.
9. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding secrets, personal data, and credentials in logs.

> **Remember:** Reliable evaluation starts with **proper code and data structure**. Version ground-truth scenarios, execution snapshots, checks, telemetry, and reports separately so that when relevance, fact checking, tool success, token cost, or latency shifts, your team has the evidence to pinpoint the exact cause rather than staring at a single PASS rate.

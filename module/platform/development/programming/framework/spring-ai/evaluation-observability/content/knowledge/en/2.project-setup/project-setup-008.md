# Recording Versions for Reproducible Experiments

> **Chapter:** Project Setup
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling tests; while measuring metrics, traces, cost, and latency to identify root causes of quality regressions across prompt, model, and pipeline versions.
>
> **Illustrative platform:** Java 21, Spring Boot 4.2.x, and Spring AI 2.1.x. Specific versions in examples are **sample values**; real experiments must record the exact deployed versions. This lesson focuses on reproducibility methodology and does not require calling model providers or modifying production infrastructure.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Distinguish **repeatability of a run**, **result reproducibility**, **traceability**, and **controlled comparison** in AI applications.
2. Identify which versions must be recorded when evaluating answers, RAG, tool calling, and judge models.
3. Produce a **run manifest** and **case results** with explicit schemas, tying data sources to checksums, Git commits, and storable configuration.
4. Verify before execution that the dataset, corpus/index, prompt, rubric, and environment match the baseline.
5. Design controlled A/B experiments with a single intentional change and report differences in relevance, fact checking, tokens, cost, and latency.
6. Recognize the limits of `temperature=0`, seeds, and model IDs when calling remote LLM services.

### Starting Scenario

On Monday, a RAG assistant answers 93/100 questions correctly. On Thursday, the exact same command scores only 86/100. Without version records, the team can hypothesize endlessly without proof: were documents added to the corpus, was the vector index rebuilt, did the model provider update its backend, did a sentence get added to the prompt, was the judge upgraded, or did several requests simply fail and get counted as `FAIL`?

The solution is not merely saving a model name. You must record **a complete specification of experimental conditions**, alongside **per-case outcome trails** and **integrity verification** for related artifacts.

## 2. Three Levels of "Reproducibility"

| Level | Expectation | When Is It Feasible? |
|---|---|---|
| **Exact input reproduction** | Identical question, rendered prompt, retrieved context/tool output list, and settings | Feasible if data, versions, and hashes are fully snapshotted |
| **Workflow re-execution** | Same code, dependencies, pipeline, endpoint, model ID, dataset/index, and rubric | Feasible operationally, though hosted LLM outputs may still vary |
| **Statistical quality reproduction** | Aggregate metrics remain near baseline within a known variance band | Requires sufficient samples, variable control, repeated runs, and defined error margins |

**Do not conflate these three levels.** Even at `temperature=0`, remote API LLM calls can return different outputs due to provider-side model updates, infrastructure shifts, numerical precision, safety policies, caching, or sampling behavior. A provider-supported seed can improve stability without guaranteeing **bit-for-bit determinism**.

In an offline test with a fake model, exact JSON output is expected. In live model experiments, aim for **verified run conditions and comparable results** rather than demanding every output token stay identical.

### Four Terms to Align On

- **Reproducibility:** another team can use the description, artifacts, and matching environment to rerun the workflow and verify conclusions.
- **Repeatability:** the same team reruns under nearly identical conditions to measure variance.
- **Traceability:** from any verdict, trace back to the exact question, context, generator, judge, versions, and related traces.
- **Auditability:** evidence showing who changed datasets/rubrics, when deployments happened, what data was used, and which decision criteria applied.

## 3. Define the "Unit of Experiment" Before Recording Versions

A **run** is one execution over a defined case set using pre-locked policies, code, and configuration. A **case attempt** is one execution of a single scenario; a retry creates a new attempt rather than silently overwriting the previous one.

~~~mermaid
flowchart TD
  A["Run manifest: locked configuration"] --> B["Dataset revision + case IDs"]
  B --> C["Case attempt: question, context, tool results"]
  C --> D["Generator output and technical status"]
  D --> E["Scoring: deterministic + LLM judge"]
  E --> F["Case result: PASS/FAIL/ERROR"]
  D --> G["Metrics + traces + tokens/cost"]
  E --> G
  F --> H["Run report + baseline comparison"]
  G --> H
~~~

There are two separate data recording paths:

1. **Experiment report:** stores versioned artifacts and verdicts for comparison.
2. **Observability:** records operational activity (durations, errors, token usage, traces) for root-cause diagnosis.

A trace ID helps locate a request in the observability backend, but **does not replace a run manifest**: traces are sampled, subject to retention limits, and may expire over time.

## 4. The Version Matrix to Freeze

| Group | What to Record | What Breaks If Changed Unrecorded? |
|---|---|---|
| **Source code** | Git commit, working tree status, build artifact ID/hash | Unknown which logic actually executed |
| **Runtime** | Java version/vendor, required OS/architecture, container image digest | Library/runtime or infrastructure differences go unnoticed |
| **Dependencies** | Spring Boot, Spring AI BOM, resolved dependencies, build plugins | A transitive dependency upgrades silently |
| **Generator** | Provider, model ID/deployment, request options, model revision if returned | Generation shifts get misattributed to the prompt |
| **Judge** | Provider/model, grading rubric/prompt, parsing schema, thresholds, calibration revision | PASS/FAIL scores shift even when answers stay identical |
| **Prompt** | Template revision + content hash, system/role messages, render parameters | Experiment assumes prompt stayed constant when it actually changed |
| **Dataset** | Dataset ID/revision/hash, split, case count, ground-truth label revision | Denominator and scoring labels no longer match |
| **RAG corpus** | Document snapshot, IDs, versions, chunking config, embedding model | Same question retrieves from different source data |
| **Retriever/index** | Vector store, collection/schema, index build ID, top-k, filters, reranking version | Cannot separate retrieval errors from generator errors |
| **Tool calling** | Tool schema/version, sandbox fixtures, API contract, permissions, output snapshot | Two test runs invoke different tool behaviors |
| **Evaluation pipeline** | Scorer logic, aggregation policy, pass thresholds, failure classifications | Pass rates become incomparable |
| **Telemetry** | Environment, observation schema, sampling, exporter config version | Metrics/traces change format or reflect only sampled requests |
| **Cost** | Token categories, unit prices and effective date, currency, cache/retry policy | Cost comparisons break when provider pricing changes |

**Never place secret values into version tables.** Record only secret aliases/versions and identity roles if needed for auditing—never passwords, API keys, bearer tokens, authorization headers, or DSNs containing credentials.

## 5. Source Code and Dependency Versions

### 5.1. A Commit Is Not Enough If the Working Tree Has Uncommitted Changes

Suppose commit `abc123` is the baseline, yet there is an uncommitted edit in `RetrievalAdvisor`. Recording only the commit ID means re-running pulls old code rather than the logic actually evaluated.

Fields to record:

~~~yaml
source:
  repository_alias: ai-quality-lab
  git_commit: "example-full-commit-sha"
  git_dirty: false
  build_artifact_digest: "sha256:replace-with-real-image-or-jar-digest"
~~~

`git_dirty=true` indicates uncommitted changes in the working tree. For regression/release baselines, require `git_dirty=false` or store a controlled artifact patch/digest; **never** auto-attach raw diffs if they could contain secrets.

In a hands-on project, illustrative commands:

~~~bash
git rev-parse HEAD
git status --porcelain
java -version
./mvnw -version
./mvnw dependency:tree
~~~

`git status --porcelain` does not print diff contents, yet can expose sensitive file paths; inspect output before placing it in public reports. These commands are **learner instructions**, not commands executed on this task's workspace.

### 5.2. BOM and Resolved Graph Are Two Separate Facts

The Spring AI BOM manages **Spring AI module versions**, while Spring Boot dependency management controls many framework dependencies. However, a version declared in a BOM does not always prove **which JAR actually resolved** when overrides or multiple BOMs exist.

Record:

~~~yaml
framework:
  java: "21"
  spring_boot: "4.2.0"
  spring_ai_bom: "2.1.0"
  maven_wrapper_version: "record-actual-version"
  resolved_dependency_graph_sha256: "sha256:real-digest-of-normalized-dependency-output"
~~~

**Limitation:** the checksum of `dependency:tree` depends on output normalization, ordering, and environment text. If saving raw output, archive it as a content-hashed artifact and reference it in the manifest; **formatting or normalization must be deterministic** before comparing checksums.

When using Gradle, record `dependencies`, `dependencyInsight`, and **dependency locking** if used in the workflow; never assume declaring `platform(...)` alone locks every transitive dependency.

### 5.3. Plugins and Containers Need Versions Too

For example, CI running the same source with a different build plugin or JDK can emit a different artifact. Record the **build tool/wrapper**, Java toolchain, active profile, container image **digest** (not just the `latest` tag), and deployment/chart revisions when they affect configuration.

Avoid recording OS hostnames, personal usernames, or unnecessary internal IPs/secret paths in broadly shared reports. The goal is recording **enough explanatory variables** for changes, not harvesting arbitrary machine details.

## 6. Model Versions: Requested ID vs. Resolved Version

An application may send `model="provider-model-alias"`. The provider can route that alias to a specific revision and update that revision over time.

Therefore, record separately:

| Field | Meaning |
|---|---|
| `provider` | Provider or gateway/serving stack |
| `requested_model_id` | Value configured in the request |
| `resolved_model_version` | Actual revision/deployment returned **if provided by the provider** |
| `api_version` | API version when required by the endpoint |
| `endpoint_region` | Region/serving deployment when comparing latency |
| `options` | Temperature, top-p, token limit, tool choice, seed if supported |
| `system_prompt_revision` | System instructions version for generator/judge |
| `response_metadata` | Usage, finish reason, and storable model metadata |

Example:

~~~yaml
models:
  generator:
    provider: provider-A
    requested_model_id: "generator-alias"
    resolved_model_version: null  # Provider did not return one => record null, DO NOT invent a revision
    temperature: 0.2
    top_p: 1.0
    max_output_tokens: 800
    seed: null                    # Only use if supported by provider/model
    account_alias: "staging-generator-project"
  judge:
    provider: provider-B
    requested_model_id: "judge-revision-id"
    resolved_model_version: null
    temperature: 0.0
    account_alias: "staging-judge-project"
~~~

The model options above are **illustrative experiment settings**—not every API/model supports all parameters. Some reasoning models have special restrictions on temperature, max tokens, or seeds; record **the options actually sent** and never send unsupported parameters.

### Not Every Hosted LLM Can Be Reproduced Exactly

Even when all fields above match, a provider may retire an older model revision or change internal policies. In that case:

1. State the **achievable reproducibility level**: identical request conditions vs. identical serving revision.
2. Save the **execution snapshot** of the original run so you can re-score without re-invoking the generator.
3. Use a **human-labeled dataset**, multiple runs, or confidence intervals to quantify variance.
4. Never claim "same model" when only an alias is known and the resolved version is unknown.

## 7. Prompts Must Record Both Template and Rendered Content

In a RAG application, a prompt is more than a template file. The final prompt typically comprises:

~~~text
system_template + system_variables
user_template + question
retrieved_context_after_filter/rerank/truncation
conversation_history (if any)
tool_descriptions_and_schema (if any)
model_options
~~~

A template file with an unchanged hash combined with different retrieved context produces a different request. Therefore separate:

- **Prompt template revision:** Git commit/path/content hash.
- **Prompt render policy:** context assembly format, separators, escaping, token truncation, history window.
- **Rendered prompt fingerprint:** hash of the final bytes **when authorized to process/store**, without putting raw text in public reports.
- **Evidence snapshot reference:** access-controlled ID/URI and checksum of the exact context fed to the model.

Example:

~~~yaml
prompts:
  generator:
    template_id: "answer-from-context"
    template_revision: "v7"
    template_sha256: "sha256:replace-with-real-template-digest"
    render_policy_revision: "render-v3"
    rendered_request_sha256: "sha256:restricted-runtime-fingerprint"
  judge:
    template_id: "factuality-judge"
    template_revision: "v2"
    template_sha256: "sha256:replace-with-real-rubric-prompt-digest"
~~~

**Checksums do not hide low-entropy text.** If content is predictable (such as a yes/no answer or short ID), a hash is not anonymization. For sensitive data, consider a keyed HMAC with a separately managed key or store only references to an access-controlled vault; never put HMAC keys into reports.

## 8. Dataset Versions: From Cases to Ground Truth

An evaluation dataset should be an **immutable artifact** once a run is locked, with stable IDs and explicit splits.

### Example Scenario Suite Manifest

~~~yaml
dataset:
  dataset_id: "en-rag-regression"
  revision: "v5"
  schema_version: 2
  content_sha256: "sha256:replace-with-actual-file-digest"
  case_count: 120
  split: "regression-held-out"
  labels_revision: "human-reviewed-v3"
  source_snapshot: "policy-corpus-2026-11"
  pii_policy: "synthetic-and-approved"
  tags:
    - rag
    - tool
    - no_context
~~~

If run A has 120 cases and run B has 117 while both are labeled "dataset v5," PASS rates are no longer fairly comparable. The runner must **count cases, validate unique IDs, and verify checksums and splits** before execution.

### JSONL Cases with Expected Outcomes

~~~jsonl
{"id":"rag-001","scenario":"rag","question":"Monthly report deadline?","expectedDocumentIds":["policy-v3-chunk-07"],"expectedClaims":["Before the 5th of the following month"],"expectAbstention":false}
{"id":"rag-002","scenario":"no_context","question":"Who approved unpublished document X?","expectedDocumentIds":[],"expectedClaims":[],"expectAbstention":true}
{"id":"tool-003","scenario":"tool","question":"Status of synthetic order TEST-003?","expectedToolCalls":[{"name":"getOrderStatus","arguments":{"orderId":"TEST-003"}}],"expectedClaims":["In transit"]}
~~~

The JSONL above is an **illustrative fixture**, not benchmarked data. `expectedClaims`, `expectedDocumentIds`, and expected tool arguments are strictly for the test runner, **never leaked to the generator** as prompt hints.

### Label Versions Must Be Tracked Separately Too

A case may keep the exact same question while experts update its ground truth after discovering a policy change. When that happens:

- **Question revision** may remain unchanged.
- **Label revision** changed and must be recorded.
- **Corpus snapshot** may need updating to reflect the active policy.
- Legacy baselines must be reclassified or flagged as "non-comparable," never silently pooled together.

Manage train/dev/regression/holdout splits explicitly to prevent **overfitting to the regression set** when the team repeatedly tunes prompts on the same cases used for quality reporting.

## 9. RAG Must Freeze Corpus, Embeddings, and Index

A RAG call typically traverses query embedding, vector search, filtering, reranking, chunk selection, and context assembly. If any step changes, answers can change even with the exact same generator model.

| RAG Variable | Version or Configuration to Save |
|---|---|
| Source corpus | Document IDs, source versions, snapshot/build timestamp, content hash |
| Parser/preprocessing | Parser/chunk-cleaning revision, encoding/normalization |
| Chunking | Chunk size, overlap, splitting algorithm, metadata |
| Embeddings | Model provider/ID, vector dimensions, config, revision |
| Vector storage | Engine, collection/index/table name, schema, and build ID |
| Retrieval | Similarity threshold, top-k, filters, hybrid weights |
| Reranker | Model/algorithm, parameters, selection policy |
| Context assembly | Chunk ordering, truncation, token budget, deduplication |
| Runtime evidence | Exact `retrieved_document_ids` and context inserted into the prompt |

### Configuration and Snapshot Example

~~~yaml
retrieval:
  corpus_revision: "policy-corpus-v8"
  chunker_revision: "recursive-split-v3"
  chunk_size: 800
  chunk_overlap: 100
  embedding:
    model_id: "embedding-model-id"
    dimension: 1536
  vector_store:
    engine: pgvector
    index_revision: "policy-pgvector-build-20261127"
  search:
    top_k: 5
    filter_revision: "active-policy-only-v2"
    reranker_revision: "none"
  context_assembly_revision: "context-layout-v4"
~~~

**Dimension 1536 and other values are examples.** Always read the actual vector dimension, embedding model, and index build. Never assume swapping an embedding model without rebuilding the index yields comparable results.

### Preserving the Exact Context Seen by the Generator

If run A used chunks `[A, B, C]` while re-scoring has the judge query the vector store and receive `[A, D, E]`, fact-checking results change because of **new evidence**.

Proper workflow:

1. Retrieval executes once per attempt.
2. Save the chunk list **after reranking and truncation** (or an access-controlled reference + hash).
3. Generator receives those exact chunks.
4. Judge's `EvaluationRequest` receives that **same evidence**.
5. To re-score later, read the execution snapshot instead of silently re-running retrieval.

To evaluate **retrieval recall@k** independently, you still need ground-truth source IDs in the dataset; never rely solely on judge verdicts to conclude the retriever found the right documents.

## 10. Tool Calling: Versioning Schemas, Outputs, and Side Effects

When an assistant calls tools, distinguish between the **tool contract** and the **point-in-time data returned by the tool**.

For instance, `getOrderStatus(orderId)` might change its schema from `status: "IN_TRANSIT"` to `deliveryState: "moving"`. Without recording the schema revision, a tool upgrade can be mistaken for the model passing wrong arguments.

~~~yaml
tools:
  registry_revision: "tools-v4"
  fixtures_revision: "sandbox-orders-v2"
  allowed_environment: "staging"
  contracts:
    - name: getOrderStatus
      schema_revision: "v2"
      mode: sandbox
  capture_policy:
    record_tool_name: true
    record_normalized_arguments: true
    record_redacted_output: true
    redact_personal_data: true
~~~

An attempt invoking a tool should record:

~~~json
{
  "tool": "getOrderStatus",
  "schemaRevision": "v2",
  "request": {"orderId": "TEST-003"},
  "result": {"status": "IN_TRANSIT"},
  "resultFixtureRevision": "sandbox-orders-v2",
  "status": "SUCCESS"
}
~~~

Values are synthetic fixtures. For side-effecting tools, **never replay a production write request directly** to reproduce a bug; use mocks/sandboxes, idempotency keys, and required approvals. If a tool returns real-time data (prices, inventory, order status), save a snapshot or at least the timestamp/authorized response version.

**Deterministic tool assertions** should verify tool name, normalized arguments, and call order/counts when required by business logic. An LLM judge evaluates phrasing, **never replacing** code assertions for verifiable contracts.

## 11. Judge and Rubric Are Part of the Experiment Version

An evaluator suite may include:

- **Relevance:** is the answer relevant to the question/context?
- **Fact checking/groundedness:** are claims supported by the exact evidence?
- **Abstention:** does it appropriately refuse when documents are missing?
- **Tool behavior:** did it call the right tool/arguments and describe results accurately?

In Spring AI, `RelevancyEvaluator` and `FactCheckingEvaluator` are common implementations; `EvaluationRequest` holds the question, document context, and answer. Changing the **judge model** or **rubric prompt** can shift pass rates even when generator answers are identical.

Therefore record:

~~~yaml
evaluation:
  policy_revision: "quality-policy-v3"
  criteria:
    - relevance
    - fact_check
    - abstention
    - tool_assertions
  judge:
    provider: "provider-B"
    model_id: "judge-model-id"
    rubric_revision: "judge-rubric-v4"
    rubric_sha256: "sha256:actual-rubric-digest"
    output_schema_revision: "judge-verdict-json-v2"
    temperature: 0.0
    calibration_set_revision: "human-labels-v3"
  aggregation:
    rule: "all-mandatory-checks-pass"
    threshold_revision: "gate-v2"
    error_policy: "never-coerce-error-to-fail"
~~~

### Re-Scoring the Same Snapshot to Detect Judge Drift

Experimental illustration:

~~~text
Recorded answer A, recorded evidence E
  -> Judge J1, rubric R1 -> PASS
  -> Judge J2, rubric R1 -> FAIL
~~~

The conclusion **is not** "the generator got worse." It is disagreement between two judges. You must:

1. Use the exact same answer/evidence snapshot to minimize confounding variables.
2. Compare against human-labeled ground truth to inspect false passes/false fails.
3. Save both assessments, each carrying its `judge_version` and `rubric_revision`.
4. If changing judges between baseline and candidate, either **re-score both with the new judge** or mark the two results **not directly comparable**.

For high-risk domains, maintain a human-review workflow; `isPass()==true` alone does not guarantee absolute correctness.

## 12. Run Manifest: Minimum Contract for One Execution

Each run should generate a versioned manifest file stored alongside the report. Example `reports/runs/eval-staging-20261127-001/manifest.yml`:

~~~yaml
schema_version: 1
run_id: "eval-staging-20261127-001"
created_at_utc: "2026-11-27T12:00:00Z"
environment: staging
purpose: "compare-prompt-v7-to-v8"

source:
  repository_alias: "ai-quality-lab"
  git_commit: "replace-with-full-git-sha"
  git_dirty: false
  artifact_digest: "sha256:replace-with-real-digest"

runtime:
  java_version: "21"
  spring_boot_version: "4.2.0"
  spring_ai_bom_version: "2.1.0"
  resolved_dependencies_digest: "sha256:replace-with-real-digest"
  deployment_image_digest: "sha256:replace-with-real-digest"

dataset:
  id: "en-rag-regression"
  revision: "v5"
  content_digest: "sha256:replace-with-real-digest"
  case_count: 120
  labels_revision: "human-reviewed-v3"
  split: "regression-held-out"

generator:
  provider: "provider-A"
  requested_model_id: "generator-model-id"
  resolved_model_version: null
  prompt_revision: "answer-v7"
  prompt_digest: "sha256:replace-with-real-digest"
  temperature: 0.2
  max_output_tokens: 800

rag:
  corpus_revision: "policy-corpus-v8"
  embedding_model: "embedding-model-id"
  index_revision: "pgvector-build-v12"
  retrieval_top_k: 5
  reranker_revision: "none"
  context_assembly_revision: "context-layout-v4"

tooling:
  registry_revision: "tools-v4"
  fixture_revision: "sandbox-tools-v2"
  side_effect_policy: "sandbox-only"

evaluation:
  judge_provider: "provider-B"
  judge_model_id: "judge-model-id"
  rubric_revision: "rubric-v4"
  rubric_digest: "sha256:replace-with-real-digest"
  scoring_policy_revision: "quality-policy-v3"
  calibration_revision: "human-labels-v3"

execution:
  concurrency: 2
  timeout_seconds: 30
  max_retries: 1
  ordering: "case-id-ascending"

telemetry:
  service_name: "ai-quality-lab-staging"
  observation_schema_revision: "obs-v2"
  trace_sampling_probability: 1.0
  trace_export_destination_alias: "staging-traces"

cost:
  currency: USD
  pricing_revision: "provider-rates-2026-11-27"
  input_token_price_per_million: null
  output_token_price_per_million: null
  estimation_policy: "only-when-usage-and-price-known"

security:
  credential_reference_alias: "staging-evaluation-worker"
  contains_secret_values: false
  dataset_access_policy: "approved-synthetic-only"
~~~

**This is a reference schema**, not a built-in Spring AI manifest. Keys like `source`, `generator`, `evaluation`, and `telemetry` only take effect if your project's runner, validator, and report writer read them. Placeholders like `replace-with-...` must be filled with verifiable values; never save a baseline with dummy hashes as valid.

In real environments, **do not stuff the entire manifest into every trace**. Attach a few low-cardinality attributes to telemetry (`environment`, `role`, `status`), and keep the full manifest in a versioned, access-controlled artifact store.

## 13. Per-Case and Per-Attempt Results

For each run, store one record per case/attempt. JSON Lines example:

~~~jsonl
{"runId":"eval-staging-20261127-001","caseId":"rag-001","attempt":1,"executionStatus":"COMPLETED","qualityStatus":"PASS","retrievedIds":["policy-v3-chunk-07"],"evidenceSnapshotRef":"restricted://run-001/case-rag-001","evidenceDigest":"sha256:example","generatorModel":"generator-model-id","judgeModel":"judge-model-id","relevancePass":true,"factCheckPass":true,"inputTokens":410,"outputTokens":65,"usageStatus":"REPORTED","traceRef":"restricted-trace-reference"}
{"runId":"eval-staging-20261127-001","caseId":"rag-002","attempt":1,"executionStatus":"COMPLETED","qualityStatus":"NOT_EVALUATED","retrievedIds":[],"abstentionExpected":true,"relevancePass":null,"factCheckPass":null,"usageStatus":"MISSING","reason":"NO_CONTEXT"}
{"runId":"eval-staging-20261127-001","caseId":"tool-003","attempt":1,"executionStatus":"COMPLETED","qualityStatus":"EVALUATION_ERROR","toolAssertionPass":true,"relevancePass":null,"factCheckPass":null,"errorCode":"JUDGE_TIMEOUT","usageStatus":"UNKNOWN"}
~~~

Fields like `restricted://...` and `sha256:example` are **illustrative notation**, not real artifacts. A deployed system must define authorized context storage and compute real digests. For stable comparisons, use `runId + caseId + attempt` as the unique key; if a case has multiple judge passes, also record `assessmentId/judgeAttempt`.

**Never drop scoring errors from summary reports without disclosure.** Distinguish clearly:

| Status | Condition | How Computed |
|---|---|---|
| `PASS` | Valid verdict meeting rubric | Numerator of pass rate |
| `FAIL` | Valid verdict not meeting rubric | Quality denominator |
| `GENERATION_ERROR` | Failed to produce valid answer | Operational error metric |
| `EVALUATION_ERROR` | Judge, parsing, or scoring failed | Evaluator error metric |
| `NO_CONTEXT` | Missing evidence | Scored under abstention policy; not automatically FAIL |
| `SKIPPED` | Not run due to quota/policy | Counted separately, count disclosed |

A run with 70 PASS, 20 FAIL, 8 `EVALUATION_ERROR`, and 2 `SKIPPED` out of 100 cases has an **evaluated pass rate** of `70/(70+20)=77.8%` and **coverage** of `90/100=90%`. Do not call `70/100=70%` the same metric; state names, denominators, and policies explicitly.

## 14. Preserving Integrity with Checksums: SHA-256 and Its Limits

A **content hash** confirms an artifact's bytes did not change. A hash does not prove the content is scientifically valid, nor can it restore a deleted source artifact.

### Java 21: Streaming a File and Computing SHA-256

~~~java
package com.example.qualitylab;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ArtifactDigest {
    private ArtifactDigest() {}

    public static String sha256(Path file) throws IOException {
        final MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 unavailable", exception);
        }

        try (InputStream in = Files.newInputStream(file)) {
            byte[] buffer = new byte[8192];
            int size;
            while ((size = in.read(buffer)) != -1) {
                digest.update(buffer, 0, size);
            }
        }

        return HexFormat.of().formatHex(digest.digest());
    }
}
~~~

### Unit Test Confirming Checksums Detect Changes

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ArtifactDigestTest {
    @TempDir Path temporary;

    @Test
    void changingContentChangesDigest() throws Exception {
        Path data = temporary.resolve("dataset.jsonl");
        Files.writeString(data, "{\"id\":\"a\"}\n");
        String first = ArtifactDigest.sha256(data);

        Files.writeString(data, "{\"id\":\"b\"}\n");
        String second = ArtifactDigest.sha256(data);

        assertNotEquals(first, second);
        assertEquals(first.length(), 64);
    }
}
~~~

This snippet uses only the Java Standard Library and JUnit for testing. It is **not** a complete buildable project without matching packages, dependencies, and files. Checksums change whenever byte-level encoding or newlines change; standardize on UTF-8 and line-ending policies or store raw artifact bytes in object storage.

### Two Types of Checksums to Distinguish

- **File checksum:** hashes exact bytes; ideal for verifying stored artifact integrity.
- **Canonicalized data checksum:** e.g., JSON canonicalized under an explicit convention, requiring a recorded *normalization version*. Without canonicalization rules, hashing equivalent JSON with reordered keys yields different digests.

Do not hash serialized YAML/JSON from two different libraries and assume identical digests. If using canonicalization, the normalization procedure is **part of the version contract**.

## 15. Storing Artifacts and Setting Access Controls by Sensitivity

Example layout:

~~~text
evaluation/
  datasets/
    en-rag-regression-v5/
      manifest.yml
      cases.jsonl
      labels.jsonl
  prompts/
    answer-v7.md
    judge-rubric-v4.md
  policies/
    quality-policy-v3.yml

reports/
  runs/
    eval-staging-20261127-001/
      manifest.yml
      cases-results.jsonl
      summary.json
      evidence-index.json
      dependency-graph.txt

restricted-evidence-storage/     # Not required to be in the same repository
  execution-snapshots/
  tool-outputs/
  rendered-prompts/
~~~

**You do not need to commit `reports/` to Git.** For data that may contain prompts, contexts, or user details, use permissioned artifact/object storage with TTL/retention and auditing. Small synthetic datasets can live in Git; datasets derived from production must go through approval, scrubbing of sensitive data, and access-controlled storage.

### Run IDs and Timestamps

Use unique `run_id` values, UTC ISO 8601 timestamps, and artifact identities. When running experiments concurrently, lock each attempt separately and use append-only/atomic writes in the writer. Never use plain filenames like `latest.json` where a later run overwrites prior evidence.

### Immutable Baselines

Once a baseline is approved, archive:

1. Manifest with digests of all critical artifacts.
2. Results with checksums and defined metrics.
3. Quality gate/scorer version.
4. Baseline approval and version.

If a baseline must be corrected, create a **new baseline revision** with rationale and change history; never silently edit `PASS`/`FAIL` in an old run.

## 16. Preflight: Verifying Versions Before Starting

A disciplined runner should **fail early** when runtime settings conflict with the manifest:

~~~text
1. Resolve code commit, build digest, and runtime versions.
2. Validate dataset schema, case_count, unique IDs, and dataset checksum.
3. Resolve corpus/index build ID, embedding config, and retrieval settings.
4. Resolve template/rubric revisions, content hashes, and model IDs/options.
5. Check environment, permissions, and tool sandbox, WITHOUT printing secret values.
6. Verify cost/telemetry policy and resource limits.
7. Freeze manifest -> issue run ID -> only then execute cases.
8. Write each result and telemetry refs; finalize summary + checksum.
~~~

### Baseline Check Pseudocode

~~~text
manifest = loadRequestedManifest()
assert manifest.schemaVersion in supportedVersions
assert dataset.sha256 == manifest.dataset.contentDigest
assert dataset.caseCount == manifest.dataset.caseCount
assert template.sha256 == manifest.generator.promptDigest
assert rubric.sha256 == manifest.evaluation.rubricDigest
assert corpus.revision == manifest.rag.corpusRevision
assert index.buildId == manifest.rag.indexRevision
assert environment.name in dataset.allowedEnvironments
assert secretsPresentButNeverLogged()

freeze(runManifest)
executeCases()
persistCaseResultsAndFinalize()
~~~

**The checks above are application-implemented logic**; Spring AI does not provide a built-in `runManifest` or `datasetAllowedEnvironments` just because YAML files contain those keys.

### What Should Be BLOCKED vs. Only WARN?

| Situation | Recommended Action |
|---|---|
 Dataset checksum mismatch | **BLOCKED** when comparing against baseline |
 Different rubric revision in a "generator-only change" test | **BLOCKED** or open a new experimental comparison |
 Model alias matches but resolved version cannot be verified | **WARN** and record limited reproducibility level |
 Case lacks expected source IDs in a tool-only scenario | Can mark retrieval as **NOT_APPLICABLE** |
 Optional token usage missing | **WARN**, mark `USAGE_MISSING`, never fill zero |
 Required judge secret missing | **BLOCKED** or `EVALUATION_ERROR`, depending on preflight vs. runtime |
 Trace exporter unavailable | Log observability error; policy decides whether to block or run with `TELEMETRY_DEGRADED` |

Never let a test fall back from a staging index to production just to "make it run"; data access boundaries are independent of reproducibility.

## 17. Choosing Replay Strategies by Question Type

Two replay strategies are common for RAG:

**A. End-to-end replay:** start from the original question and re-run retrieval and generation from scratch.

- Tests the full live pipeline after changes.
- Depends on the corpus/index/provider/model at replay time.
- Requires comparing retrieval snapshots and model versions to see which variable changed.

**B. Frozen-context replay:** supply the exact recorded context/tool outputs from a prior run to the generator or judge.

- Useful for isolating **prompt/generator impact** without retrieval variance.
- Useful for re-scoring **judges/rubrics** on the exact same answers.
- Does not re-test current retriever quality; only tests stages after context retrieval.

### Replay Purpose Matrix

| What Are You Isolating? | Keep Fixed | What Can Vary |
|---|---|---|
 Does a new prompt change answers? | Dataset, model, frozen context, judge/rubric | Prompt |
 Does a new retriever affect recall? | Dataset, ground-truth labels, corpus, embeddings if possible | Retrieval/reranking/index config |
 Is a new generator model better? | Dataset, prompt, context, judge/rubric | Generator model |
 Does a new judge give different verdicts? | Recorded answers, evidence, rubric | Judge model |
 Is a new rubric fair? | Recorded answers/evidence, judge if possible | Rubric |
 Does new tracing drop spans? | Workflow/test cases, telemetry environment | Instrumentation/exporter |

When a variable cannot be held constant (for instance, a provider retires an older model revision), report it explicitly as an **observational comparison** with confounders rather than claiming causal effect from a single change.

## 18. Controlled A/B Experiments

Suppose you need to evaluate upgrading the generator from `model-A` to `model-B`.

~~~yaml
experiment:
  id: "generator-comparison-001"
  hypothesis: "model-B improves groundedness without increasing cost over budget"
  shared:
    dataset_revision: "en-rag-regression-v5"
    corpus_revision: "policy-corpus-v8"
    index_revision: "policy-pgvector-v12"
    prompt_revision: "answer-v7"
    judge_model: "judge-model-v3"
    rubric_revision: "rubric-v4"
    scoring_policy_revision: "quality-policy-v3"
  variants:
    - id: A
      generator_model: "model-A"
    - id: B
      generator_model: "model-B"
  constraints:
    max_evaluation_attempts_per_case: 2
    error_policy: "exclude_from-quality-denominator-but-report-coverage"
~~~

Because LLM scoring can fluctuate:

1. Use the **exact same case IDs, labels, and context** for both variants.
2. Run under comparable conditions (quotas, concurrency, provider load when possible).
3. If the API/model supports seeds, record the seed without treating it as an absolute guarantee.
4. Record `PASS/FAIL/EVALUATION_ERROR`, **denominators**, and **retry counts**.
5. Perform per-case comparisons (paired comparison), not just aggregate rate comparisons.
6. Have humans review disputed cases and measure judge/human agreement.

### Paired-Case Comparison

| Case | Model A | Model B | Preliminary Finding |
|---|---|---|---|
| `rag-001` | PASS | PASS | Unchanged |
| `rag-002` | FAIL | PASS | B may have improved |
| `rag-003` | PASS | FAIL | B may have regressed |
| `rag-004` | PASS | EVALUATION_ERROR | **Not comparable yet**, fix scoring error |

Illustrative example—does not reflect real benchmarks. With noisy LLM judges, record attempt counts and inspect stability on borderline cases.

## 19. Quality Gates and Denominator Definitions

Release criteria can be versioned as:

~~~yaml
quality_gate:
  revision: "release-gate-v3"
  min_evaluation_coverage: 0.98
  min_relevance_pass_rate: 0.92
  min_fact_check_pass_rate: 0.95
  min_retrieval_recall_at_5: 0.90
  max_generation_error_rate: 0.02
  max_evaluation_error_rate: 0.01
  max_p95_generator_latency_ms: 3000
  max_mean_estimated_cost_usd_per_case: 0.03
~~~

These thresholds are **illustrative values**, not Spring AI defaults. Real products must set thresholds based on risk, baselines, judge capability, user expectations, and budget.

Explicit definitions:

\[
\text{evaluatedPassRate} =
\frac{N_{\mathrm{PASS}}}
{N_{\mathrm{PASS}} + N_{\mathrm{FAIL}}}
\]

\[
\text{evaluationCoverage} =
\frac{N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}}
{N_{\mathrm{totalCases}}}
\]

\[
\text{evaluationErrorRate} =
\frac{N_{\mathrm{EVALUATION\_ERROR}}}
{N_{\mathrm{totalCases}}}
\]

For a criterion applying only to **context-backed RAG**, the denominator should be **eligible RAG cases**; never include tool-only or no-context cases in `fact_check_pass_rate` if the rubric does not apply to them.

**Never coerce `EVALUATION_ERROR` into `FAIL`** just to simplify math. For release risk, a low-coverage run can be blocked by a dedicated coverage gate—which is a policy decision, not a claim that the answers were wrong.

## 20. Recording Metrics, Traces, Cost, and Latency Alongside Versions

Spring AI 2.1 and Spring Boot 4.2 provide observations/metrics for ChatClient, ChatModel, vector stores, and tool calling when those components execute. Logical signal examples:

| Signal | What It Measures | How It Helps Explain Changes |
|---|---|---|
| `spring.ai.chat.client` | ChatClient/advisor duration | Analyzes pipeline overhead |
| `gen_ai.client.operation` | Model call duration | Generator/judge/provider latency |
| `gen_ai.client.token.usage` | Input/output tokens when reported | Context/output size and cost |
| `db.vector.client.operation` | VectorStore operations | Retrieval/index bottlenecks |
| `spring.ai.tool` | Tool invocations | Tool latency and failures |
| `app.ai.evaluation.case` (custom) | Single evaluation case duration | End-to-end scoring and workflow time |

### Linking Reports to Telemetry Without High Cardinality

- Use **low-cardinality** metric dimensions: `environment`, `role` (`generator`, `judge_relevance`, `judge_fact`), `scenario`, `outcome`.
- **Never** use `run_id`, `case_id`, prompts, user IDs, or document IDs as Prometheus metric labels.
- In case reports, store **trace references** in authorized storage alongside run/case IDs and timestamps. Trace backends must enforce access controls.
- If using high-cardinality span attributes, still audit permissions and sensitive data; high-cardinality **does not make PII safe to log**.

A run manifest also saves the **observation schema version**; if metrics are renamed across two releases, dashboards must migrate or use a versioned mapping layer.

### Cost Needs a Price Revision

\[
C_{\mathrm{modelCall}}=
\frac{T_{\mathrm{input}}}{10^6}P_{\mathrm{input}}
+\frac{T_{\mathrm{output}}}{10^6}P_{\mathrm{output}}
\]

**`P` is the unit price per million tokens**, per model type and effective date/region/plan. With a generator and two evaluators:

\[
C_{\mathrm{case}}=
C_{\mathrm{generator}}+
C_{\mathrm{relevanceJudge}}+
C_{\mathrm{factJudge}}+
C_{\mathrm{retrieval/embedding/tool}}
\]

If the provider offers cached input, reasoning tokens, or batch pricing, include those line items. When usage is absent, record `usage_status=MISSING` rather than assuming zero cost.

### Latency Needs Clearly Defined Segments

- **User-facing latency:** request arrival until returning an answer/error, excluding offline judge time.
- **Evaluation end-to-end latency:** running the dataset, retrieval, generation, judging, and writing results.
- **Per-role p50/p95:** generator vs. judge vs. vector/tool under equivalent sampling conditions.

A `ChatClient` span can contain advisor and ChatModel child spans; **never add parent and child durations** as independent work. Traces are sampled and may omit cases; use case results and aggregated metrics to compute quality rates.

## 21. Separating Secrets, Sensitive Data, and Version References

A manifest is a configuration record, **not a backup location for API keys**:

| Information | Where Should It Live? |
|---|---|
| API keys, DB passwords, OTLP bearer tokens | Secrets manager/volume, never in Git/reports |
| Secret alias/version, identity role | Protected manifest if needed for audit |
| Model names, options, dataset/index revisions | Run manifest |
| Non-sensitive prompt templates/rubrics | Git + content hash |
| Rendered prompts/RAG contexts with sensitive data | Restricted snapshot store, never public reports |
| Aggregated token usage/cost/quality | Permissioned reports/metrics |
| Raw tool inputs/outputs with PII | Authorized store only, with redaction/retention |

Using a plain hash to "hide" emails, phone numbers, or short tokens remains vulnerable to dictionary attacks. When correlation is needed without exposing data, consider keyed HMAC with keys stored apart from artifacts under data governance policies.

### Do Not Treat Model IDs as Secrets

Model IDs are normally non-secret metadata, though they may reveal business choices—evaluate sharing scope appropriately. Provider API keys are **true secrets** and must never appear in `configprops`, traces, logs, or shared reports.

## 22. Regression Analysis via Manifest Diff

Suppose run A has a 95% fact-check pass rate and run B drops to 88%. Before blaming the generator, compare:

~~~text
dataset_sha           A == B ?
corpus_revision       A == B ?
index_revision        A == B ?
embedding_model       A == B ?
prompt_revision       A == B ?
generator_model       A != B ?  # Intentional variable
judge_model           A == B ?
judge_rubric          A == B ?
scoring_policy        A == B ?
error_coverage        A ~  B ?
provider_model_build  can it be verified?
~~~

If index and judge also changed alongside the generator, **you cannot conclude a causal effect for the generator alone**. You can:

1. Rerun baseline/candidate via **frozen-context replay**.
2. Score both answer sets with the **same judge and rubric**.
3. Compare retrieval recall independently if the index changed.
4. Cross-check traces, tokens, latency, tool failures, and runtime errors.
5. Request human review on cases where the judge disagrees with human labels.

### Quick Diagnostic Table

| Changed Signal | Primary Suspect | Evidence to Inspect |
|---|---|---|
| Recall@k drops, fact checking drops | Corpus/index/chunking/filters/reranking | Source/index revisions, retrieved IDs, vector traces |
| Recall@k unchanged, fact checking drops | Prompt/model/generation | Rendered prompt digest, answer, fixed judge |
| Pass rate drops only when judge changes | Judge/rubric drift | Frozen answer snapshot, human calibration |
| Tool assertions drop | Tool schema/prompt/tool gateway | Schema revision, recorded arguments, tool spans |
| Latency rises, input tokens rise | Longer top-k/context/prompt | Context size, input tokens, ChatModel duration |
| Missing traces while metrics stay intact | Sampling/exporter/context propagation | Trace config revision, collector logs, span links |
| Many EVALUATION_ERRORs | Judge backend, quotas, or parsing | Judge model/endpoint, retry/error codes, coverage |
| Cost rises while tokens stay flat | Pricing revision/model/tier changed | Rate card, currency, cache/reasoning categories |

## 23. Single Intentional Change Scenario

The team wants to measure **only** the prompt's impact:

| Factor | Run A | Run B |
|---|---|---|
| Git commit | `commit-v7` | `commit-v8` (prompt + metadata only) |
| Dataset and labels | `qa-v5` | Unchanged, digest verified |
| Corpus/index | `corpus-v8/index-v12` | Unchanged |
| Generator model | `model-X` | Unchanged, resolved version checked |
| Prompt template | `answer-v7` | `answer-v8` |
| Judge/rubric | `judge-Y/rubric-v4` | Unchanged |
| Schedule/quotas | Same policy | Same policy |
| Measurements | Relevance, factuality, coverage, tokens, p95, cost | Same definitions |

In the report:

~~~text
Hypothesis: prompt-v8 reduces hallucinations without increasing p95 by >20%.
Primary metric: fact_check_pass_rate (eligible RAG cases).
Guardrails: relevance, evaluation_coverage, p95 latency, cost/case.
Changed variable: answer prompt template.
Known caveats: hosted model serving revision is not published by the provider.
Decision: accept / keep baseline / needs further evaluation.
~~~

Never publish a bare "+4 points in factuality" without sample count, confidence/variance, evaluator error rate, and cost. If the delta is smaller than judge noise, repeat runs or add human evaluation.

## 24. Common Pitfalls and How to Fix Them

| Issue | Cause | Resolution |
|---|---|---|
| Two runs share dataset revision yet have different cases | Dataset file edited in place | Bump revision, save checksum and case_count |
| Same model name yields different answers | Alias/provider revision changed or sampling | Record requested/resolved versions, conditions, and reproducibility level |
| Relevance/fact-check drops after judge upgrade | Rubric/judge drift | Re-judge both baseline and candidate, calibrate against human raters |
| Different retrieval outputs during replay | Corpus/index/chunking/filters changed | Snapshot index, keep exact context for frozen replay |
| Cost/case differs despite similar tokens | Price revision, caching, reasoning, retries | Record pricing source and token categories/attempts |
| QA report looks "better" despite low coverage | Excluded many `EVALUATION_ERROR`s silently | Publish denominators and evaluation error rate |
| Saved only Git commit, missed local edits | Dirty working tree | Block baseline or save safe artifact patch/digest |
| Hashes differ across two machines | Different encoding/newlines/serialization | Hash raw bytes and keep artifacts intact; version normalization |
| Re-scoring uses different evidence | Judge re-ran retrieval | Use generator's recorded snapshot |
| Tool replay mutates real data | Re-invoked side-effecting API | Sandboxes/mocks/idempotency; never replay production writes |
| Cannot find old trace | Sampling/retention/exporter | Store reports independently; trace ref is only a supporting link |
| Metric cardinality explodes | Put run/case IDs into labels | Use role/scenario/outcome; keep IDs in reports |
| Secrets leaked in manifest | Stored raw API keys/prompts/context | Use secret refs, restricted artifact storage, redaction |
| One run hits two model versions | Provider/router shifted deployment mid-batch | Record model metadata **per attempt**, split/flag run on mismatch |

## 25. Hands-On Lab

### Exercise A — Create a Run Manifest for the Three-Outcome Demo

Using the sample app with **PASS**, **FAIL**, and **TECHNICAL_ERROR**:

1. Create a three-case synthetic dataset and lock `dataset_revision`.
2. Record commit and dependency versions of your learning app.
3. Record `generator.type=fixture`, `judge.type=deterministic`, and `rubric_revision=reference-v1`.
4. Run each case and record `executionStatus`, `qualityStatus`, error code, and duration.
5. Export the manifest, case results, and a summary with **explicit denominators**.

**Completion criteria:** someone else can take the exact fixture/versions, rerun it, and clearly distinguish 200+PASS, 200+FAIL, and 503+NOT_EVALUATED. Do not use these three cases to infer real LLM accuracy.

### Exercise B — Prove Checksums Catch Modified Data

1. Write a synthetic `cases.jsonl` and compute its SHA-256.
2. Edit one character in ground truth while keeping the filename unchanged.
3. Recompute SHA-256; use a unit test like `ArtifactDigestTest` to verify the checksum differs.
4. Have preflight validate `expected digest` and require **BLOCKED** on mismatch.
5. Create a new dataset revision instead of editing the old baseline.

**Completion criteria:** the runner never silently grades against a modified dataset.

### Exercise C — A/B Prompt Comparison on RAG

1. Lock 20–50 RAG cases with ground-truth document IDs and human labels.
2. Use **frozen context** to eliminate retrieval drift.
3. Run prompts A and B with a fixed generator model; record options, provider metadata, and errors.
4. Score with the same judge and rubric; measure `relevance`, `fact_check`, and `coverage`.
5. Compare tokens, estimated cost, and latency; note hosted-model variance caveats.
6. Produce a manifest diff proving **only the prompt** was intentionally changed.

**Completion criteria:** report lists improved/regressed cases, error counts, experimental conditions, and bounded conclusions.

### Exercise D — Re-Scoring with a New Judge

1. Save run A's answer/evidence snapshot.
2. Score with judge J1/rubric R1; save the assessment revision.
3. Score the exact same snapshot with judge J2/rubric R1 without re-calling the generator.
4. Compare per-case disagreements against human labels.
5. Separate **judge disagreement** from **generator regression**.

### Exercise E — Safe Tool Replay

Create a fixture for `getOrderStatus("TEST-003")` and record the tool schema revision, sandbox output, and expected arguments. Replay with a mock. Verify zero external writes and zero access to production resources.

### Self-Check Questions

1. Why are `git_commit` and `model_id` alone insufficient to reproduce a RAG result?
2. With a live LLM, does `temperature=0` guarantee token-for-token identical answers?
3. When comparing prompts A and B, why must **judge/rubric** and **retrieved context** be locked?
4. What is the difference between a file's content hash and a version string?
5. When a judge times out, should the report record `FAIL` or `EVALUATION_ERROR`?
6. Why must you record the embedding model and index build ID even when the corpus has not changed?
7. When testing a side-effecting tool, what must safe replay do?
8. Which metric reveals whether a high pass rate resulted from excluding many failed scoring attempts?
9. When must you state "bit-for-bit reproduction is not achievable" despite a complete manifest?
10. Why is `case_id` suitable for linking reports yet unsuitable as a Prometheus label?

**Hints:** (1) missing dataset, prompt, corpus/index, options, judge/rubric, and runtime; (2) no; (3) reduces confounders; (4) hashes verify bytes, version names are assigned by humans/systems; (5) `EVALUATION_ERROR`; (6) they determine retrieval results; (7) sandboxes/mocks/idempotency; (8) `evaluation_coverage` and error rates; (9) hosted models may change backends or behave stochastically; (10) high cardinality and data exposure risk.

## 26. Handoff Checklist

- [ ] Distinguished **input/workflow** reproducibility from **statistical output** stability.
- [ ] Run manifest has schema version, UTC timestamp, run ID, Git commit, and working tree status.
- [ ] Java/Boot/Spring AI/dependency and build artifact versions are verifiable.
- [ ] Models record requested ID, resolved revision if available, and request options actually sent.
- [ ] Prompt templates/rubrics have revisions and checksums; render/evidence policies are defined.
- [ ] Dataset has ID, revision, checksum, case_count, split, and labels revision.
- [ ] Corpus, chunking, embeddings, vector index, top-k, filters/reranking are versioned.
- [ ] Tool contracts/fixtures have revisions; side-effecting tools never replay against production.
- [ ] Judge model, rubric, scoring policy, calibration, and thresholds are locked.
- [ ] Execution snapshots keep the exact context passed to the generator, unmodified by the judge.
- [ ] Each case has distinct statuses: `PASS`, `FAIL`, `GENERATION_ERROR`, `EVALUATION_ERROR`, `NO_CONTEXT`, `SKIPPED`.
- [ ] Summary reports pass rate, coverage, error rates, and **denominators**.
- [ ] Metrics/traces and cost include role/environment, price revision, sampling, and observation schema.
- [ ] Zero secrets, sensitive raw prompts, PII, or unique IDs in metric labels.
- [ ] Baselines are immutable, checksummed, and follow a formal approval process for new versions.
- [ ] In A/B tests, held-constant variables are verified and conclusion limits are explicitly stated.

## References

1. [Spring AI — Project Setup](https://docs.spring.io/spring-ai/reference/getting-started.html): Spring AI BOM, compatibility, and project setup.
2. [Spring AI — Evaluation](https://docs.spring.io/spring-ai/reference/api/testing.html): `EvaluationRequest` structure and evaluator types.
3. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient/ChatModel/tool/VectorStore metrics and traces.
4. [Spring AI — RAG](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): retrieval, advisors, and context-backed answer generation flows.
5. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): profiles, environment variables, and configuration outside the repository.
6. [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, latency distributions, and operational measurements.
7. [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): context propagation, sampling, OpenTelemetry.
8. [Git — Recording Changes](https://git-scm.com/book/en/v2/Git-Basics-Recording-Changes-to-the-Repository): commits and working tree state.
9. [Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependency management/BOM and resolved graph.
10. [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): managing dependency versions for reproducible builds.
11. [NIST — Reproducibility and Replicability in Science](https://www.nationalacademies.org/publications/25303): conceptual foundations for experimental conditions and results.

> **Remember:** A Spring AI result is only comparable when you know **which code, dependencies, generator, judge, rubric, dataset, corpus/index, tools, and observability policies** produced it. Lock inputs, record per-attempt trails, publish denominators and achievable reproducibility levels, and every shift in relevance, fact checking, latency, tokens, or cost will have traceable evidence.

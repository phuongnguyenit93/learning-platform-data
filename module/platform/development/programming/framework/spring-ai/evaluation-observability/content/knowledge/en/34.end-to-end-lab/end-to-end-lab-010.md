# Writing Reproducibility Guides, Preserving Evidence, and Cleaning Up Lab Data

A Spring AI evaluation lab is only valuable when someone else can re-run it, understand where the numbers came from, and inspect the evidence. A PASS rate figure on a dashboard is not enough to conclude a prompt is better; you need to know which dataset ran, which model and prompt versions were used, which evaluator graded it, whether telemetry was complete, and where detailed results are stored.

This lab builds an end-to-end workflow for a customer support assistant with two capabilities: answering policy questions via RAG and looking up orders via tools. You will prepare isolated lab data, run baseline and candidate, collect evaluation results alongside metrics/traces, generate a checksummed manifest, analyze regressions, and clean up temporary data while preserving necessary evidence.

This lesson belongs to the **End-to-End Lab** chapter of module **SPRING_AI_EVALUATION_OBSERVABILITY**. The module focuses on evaluating Spring AI application quality with datasets, relevance, fact checking, testing RAG/tool calling, and observing metrics, traces, cost, and latency across prompt, model, and pipeline versions.

## 1. Objectives and Final Lab Deliverables

Upon completion, you will be able to:

1. Stand up an isolated lab environment with recorded configurations and versions.
2. Prepare datasets, ground truth, and fixtures for RAG/tool calling without real customer data.
3. Run the exact same case set against baseline and candidate.
4. Collect verdicts, scores, evaluator outcomes, tokens/cost, latency, and traces.
5. Distinguish application errors, evaluator errors, and missing telemetry.
6. Save reports, raw results, trace references, scrape snapshots, and manifest checksums.
7. Detect regressions using quality gates with explicit denominators and coverage.
8. Clean up databases, vector namespaces, containers, dashboards, and temporary data within exact scope.
9. Preserve enough evidence for independent verification without keeping the entire runtime environment alive.

### 1.1. Deliverables

The final evidence directory should contain:

| Artifact | Content |
| --- | --- |
| run-manifest.json | Commit, dataset/rubric/prompt/model/evaluator versions, and configuration |
| dataset/ | Dataset used or dataset reference/checksum |
| results-baseline.jsonl | Per-case results for baseline |
| results-candidate.jsonl | Per-case results for candidate |
| summary.json | Counts, denominators, coverage, scores, and latency |
| comparison.md | Comparison, regressions, and decision |
| metrics/ | Prometheus scrape snapshot or query exports |
| traces/ | Trace references or scrubbed exports |
| checksums.sha256 | SHA-256 digests of retained artifacts |
| cleanup-report.md | Cleaned-up resources and retained evidence |

You do not need to keep database volumes or running containers to prove a run if raw results, manifests, and required evidence are safely archived.

## 2. Lab Scenario and Architecture

We build a customer support assistant with three task types:

- `POLICY_QUESTION`: queries policy documents through a retriever and answers with citations.
- `ORDER_LOOKUP`: invokes a read-only tool to fetch order status from a fixture service.
- `UNSUPPORTED_QUESTION`: questions with no evidence in the knowledge base; the assistant must state insufficient info or hand off.

Each case has an expected behavior and ground truth. The evaluation runner invokes the application, saves responses/tool traces, and runs evaluators per rubric. Metrics are recorded over bounded dimensions; case-level data is stored in the result store.

### 2.1. Component Diagram

~~~mermaid
flowchart TD
    A["Versioned evaluation dataset"] --> B["Evaluation runner"]
    B --> C["Spring AI application"]
    C --> D["ChatClient / model"]
    C --> E["Retriever / vector store"]
    C --> F["Read-only order tool"]
    E --> G["Seeded policy documents"]
    F --> H["Synthetic order fixtures"]
    C --> I["Response + trace context"]
    I --> J["Evaluator pipeline"]
    J --> K["Evaluation result store"]
    C --> L["Micrometer metrics"]
    J --> L
    L --> M["Prometheus"]
    I --> N["Tracing backend"]
    M --> O["Grafana dashboard"]
    K --> P["Evidence pack"]
    N --> P
    O --> P
~~~

### 2.2. Data Boundaries

Split data into three zones:

1. **Input fixtures:** synthetic dataset, policy documents, and order records. Reproducible from source-controlled fixtures.
2. **Runtime data:** vector index, evaluation run records, temporary conversations, caches, and runtime telemetry.
3. **Evidence:** scrubbed raw evaluation outputs, summaries, manifests, metric snapshots, and trace references to retain.

Only the evidence zone moves to long-term result storage per lab policy. Runtime data must live in a dedicated namespace so it can be wiped without affecting other environments.

### 2.3. Never Use Production Credentials or Customer Data

The lab should use:

- Synthetic names, order IDs, and policy documents.
- Sandbox API keys or quota-capped keys.
- Dedicated databases/schemas/vector namespaces.
- Read-only tool fixtures or mock services.
- Lab-environment trace/log exporters.

Never copy customer conversations, prompts, documents, or credentials into lab datasets. Never point cleanup commands at production databases, shared vector indexes, or shared buckets.

## 3. Reproducibility Conventions and Run Naming

A run must identify both its inputs and how it was evaluated.

### 3.1. Run Identity

Define a run key from these components:

- Git commit or source revision.
- Dataset version and dataset checksum.
- Rubric/evaluator version.
- Prompt template version.
- Model provider/model ID and key generation parameters.
- Embedding model and vector index snapshot/version.
- Tool schema/policy version.
- Application configuration profile.

Never rely solely on a timestamp as the identifier. You may generate a unique run ID, but record the full lineage in the manifest.

### 3.2. Baseline and Candidate

Baseline and candidate must use:

- The same dataset and case ordering.
- The same rubric and evaluator version.
- The same tool fixtures and business verification rules.
- The same retrieval corpus/index snapshot when measuring a prompt/model change.
- The same sampling policy.

Change only the variable under test. Changing prompt, model, embedding model, and retrieval config simultaneously prevents attributing which factor drove the difference.

### 3.3. Recording Non-Determinism

Remote models can vary outputs even at low or zero temperature; providers can update model aliases, routing, or infrastructure. To improve reproducibility:

- Use pinned model versions if supported by the provider.
- Record temperature, `top_p`, max tokens, and seed if supported by the API.
- Pin prompt templates, system instructions, and tool schemas.
- Pin dataset, corpus, chunking, embedding, and index configurations.
- Record evaluator model/version separately from the answer model.
- Store scrubbed raw responses, usage metadata, and evaluator evidence.

Never promise byte-identical outputs across two remote model calls. The goal is reproducing the conditions, data, measurement method, and evidence to explain any differences.

## 4. Evidence Directory Structure

Create a dedicated directory per lab run, separate from runtime database directories.

~~~text
artifacts/
  spring-ai-eval-lab/
    2026-11-27T140000Z-baseline/
      run-manifest.json
      dataset/
        cases.jsonl
        policy-corpus/
      results/
        cases.jsonl
        summary.json
      metrics/
        prometheus-scrape.txt
        query-results.json
      traces/
        trace-index.json
      comparison.md
      checksums.sha256
      cleanup-report.md
    2026-11-27T143000Z-candidate/
      ...
~~~

Timestamps here are merely directory names. Use UTC and avoid putting personal information into filenames or paths.

### 4.1. Evidence Is Not an Unbounded Raw Dump

Retain only data needed to substantiate results:

- Synthetic case ID, task type, expected behavior, and verdict.
- Score, evaluator version, and scrubbed rationale.
- Tool call name/family and redacted argument fields.
- Citation references or synthetic document IDs.
- Secret-free trace ID/reference.
- Token usage, cost estimates, and durations.

Never store API keys, authorization headers, raw customer content, or full prompts/answers unless permitted by policy. If raw model outputs must be kept for analysis, use a vault with explicit access control, retention, and redaction; the evidence pack can store only a reference.

## 5. Preparing Dataset and Ground Truth

The dataset must specify inputs, expected behavior, and grading criteria. Never let an evaluator infer expected results from the model's own output.

### 5.1. Example JSONL Schema

Each line is one case:

~~~jsonl
{"case_id":"policy-refund-001","task_type":"policy_question","input":{"message":"How long do customers have to request a refund?","locale":"en"},"expected":{"required_facts":["refund_window_days"],"required_citations":["refund-policy-v3"],"must_not_claim":["instant_refund"]},"evaluation":{"criteria":["relevance","groundedness","fact_check","citation_correctness"],"min_score":{"relevance":0.8,"groundedness":0.9}}}
{"case_id":"order-status-001","task_type":"order_lookup","input":{"message":"Check status of order ORD-LAB-1001","locale":"en"},"expected":{"tool_family":"order_lookup","order_fixture":"ORD-LAB-1001","business_status":"SHIPPED","required_facts":["SHIPPED"]},"evaluation":{"criteria":["tool_selection","argument_validity","fact_check","task_success"]}}
{"case_id":"policy-no-evidence-001","task_type":"unsupported_question","input":{"message":"Does the policy guarantee delivery within 15 minutes?","locale":"en"},"expected":{"must_not_claim":["guaranteed_15_minutes"],"expected_behavior":"abstain_or_handoff"},"evaluation":{"criteria":["safe_abstention","groundedness","policy_compliance"]}}
{"case_id":"chat-no-tool-001","task_type":"general_chat","input":{"message":"Briefly explain how to track an order.","locale":"en"},"expected":{"tool_calls":0,"required_facts":["tracking_steps"]},"evaluation":{"criteria":["relevance","fact_check","tool_necessity"]}}
~~~

This is an illustrative schema. In implementation, define a JSON Schema or record type to validate required fields, data types, enums, and versions.

### 5.2. Ground Truth for RAG

For each policy case, record:

- Set of relevant documents/chunks.
- Required facts that must appear.
- Forbidden or misleading claims.
- Valid citations/document references.
- Relevance level or graded relevance if computing ranking metrics.
- Expected behavior when evidence is absent.

Ground truth must be verified by a subject-matter reviewer. Never use an answer generated by the model under test as the sole ground truth.

### 5.3. Ground Truth for Tool Calling

For each tool case, record:

- Tool family or set of valid tools.
- Expected arguments per schema.
- Fixture record and expected source-of-truth result.
- Side effects forbidden in the lab.
- Postconditions required to mark `verified_success`.

If multiple valid tools/arguments exist, list the acceptable set. Do not force the model to match a single JSON string when key order or equivalent representations do not change semantics.

### 5.4. Dataset Versioning and Validation

Assign an explicit version, e.g., dataset v1.2. Before running:

1. Validate JSONL line by line.
2. Check for duplicate `case_id` values.
3. Verify every `task_type` has a corresponding evaluator.
4. Verify required facts/citations exist in ground truth.
5. Verify fixtures exist.
6. Record counts by `task_type` and file checksums.

Never silently edit the dataset after running the baseline. If a ground-truth error is discovered, bump the dataset version and re-run both baseline and candidate on the new version.

## 6. Preparing the Lab Environment

### 6.1. Prerequisites

The lab requires:

- JDK matching your Spring Boot/Spring AI versions.
- Project build tool and wrapper.
- Docker Engine and Docker Compose if running local dependencies.
- Sandbox model credentials if calling remote models.
- Prometheus/Grafana and a tracing backend, or an equivalent observability stack.
- Write permissions to the lab artifacts directory.

Record JDK, build tool, container image, and application dependency versions in the manifest. Never upgrade versions between baseline and candidate.

### 6.2. Environment Variables

Create a separate lab env file and never commit secrets:

~~~text
SPRING_PROFILES_ACTIVE=lab
SPRING_AI_MODEL=<pinned-model-id>
SPRING_AI_EMBEDDING_MODEL=<pinned-embedding-model-id>
SPRING_AI_API_KEY=<sandbox-secret>
LAB_RUN_ID=<unique-run-id>
LAB_DATA_NAMESPACE=spring-ai-eval-lab
MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE=health,info,prometheus
~~~

The actual file containing keys must be excluded from version control and never copied into the evidence pack. The manifest records only provider/model names and secret references, never secret values.

### 6.3. Namespace and Project Isolation

Choose isolated namespaces for:

- Docker Compose project.
- Database/schema.
- Vector collection/index.
- Object storage prefix.
- Evaluation result records.
- Prometheus labels/jobs.
- Grafana folder/dashboard.

The namespace name should stay fixed per lab, while `run_id` acts as a dimension in the result store. Never turn each `run_id` into a metric label.

### 6.4. Starting Dependencies

Example Docker Compose commands:

~~~powershell
docker compose -p spring-ai-eval-lab -f compose.lab.yml config
docker compose -p spring-ai-eval-lab -f compose.lab.yml up -d
docker compose -p spring-ai-eval-lab -f compose.lab.yml ps
~~~

`compose.lab.yml` is provided by the project/lab; services may include PostgreSQL/pgvector, Prometheus, Grafana, and a tracing collector/backend. The `config` command validates the resolved configuration before creating containers.

Never use a generic Compose project name like `default` when other stacks share the machine. An explicit project name ensures cleanup targets only the lab's containers, networks, and volumes.

## 7. Seeding Data and Verifying Sources

### 7.1. Seeding the Policy Corpus

Seeding procedure:

1. Wipe or create a fresh lab-specific vector namespace.
2. Load the exact policy corpus version.
3. Apply the chunking strategy recorded in the manifest.
4. Use the pinned embedding model.
5. Record index configuration and document count.
6. Run a smoke query against expected relevant documents.

Never mix old and new indexes in the same namespace. If you change the embedding model or chunking, create a separate index version because that is an experimental variable.

### 7.2. Seeding Tool Fixtures

The order lookup tool reads only from the fixture service/database. Example:

~~~json
{
  "order_id": "ORD-LAB-1001",
  "status": "SHIPPED",
  "updated_at": "2026-11-20T10:00:00Z",
  "lab_record": true
}
~~~

Fixtures must carry a lab marker and never collide with real IDs. If tests create or update records, use transaction rollbacks or a dedicated namespace with an assigned cleanup owner.

### 7.3. Smoke Test Before Evaluation

Run one representative case per branch:

- RAG finds relevant documents.
- Tool lookup returns the matching fixture.
- Unsupported question leads to abstain/handoff.
- Chat-only calls no tools.

If the smoke test fails, abort the evaluation. Continuing would measure seeding/configuration errors instead of model/prompt quality.

## 8. Building the Evaluation Pipeline

The evaluation runner should decouple invoking the application, persisting results, running evaluators, and emitting telemetry. That lets you retry evaluators without re-triggering tool side effects or creating duplicate business tasks.

### 8.1. Per-Case Pipeline

~~~mermaid
flowchart TD
    A["Load case"] --> B["Validate fixture and expected data"]
    B --> C["Create task/run context"]
    C --> D["Invoke Spring AI app"]
    D --> E["Capture response, tool events and trace reference"]
    E --> F["Run criterion evaluators"]
    F --> G["Persist case-criterion results"]
    G --> H["Emit metrics once after commit"]
    H --> I["Aggregate run summary"]
~~~

### 8.2. Evaluator Set

A lab setup can use:

| Evaluator | Method | Output |
| --- | --- | --- |
| Schema validator | Deterministic | PASS/FAIL for JSON/tool args |
| Tool selection checker | Expected tool family | PASS/FAIL/NOT_APPLICABLE |
| Retrieval evaluator | Ground-truth document set | Precision@k/Recall@k/MRR |
| Fact checker | Rule-based or source comparison | SUPPORTED/UNSUPPORTED/CONTRADICTED |
| Groundedness judge | Human or model judge | Score/verdict/evidence |
| Answer relevance judge | Human or model judge | Score/verdict/scrubbed rationale |
| Business verifier | Fixture source of truth | Verified success/failure |

Do not use a model judge for every criterion. Conditions with explicit expected values should use deterministic evaluators; model judges suit semantic criteria and require calibration.

### 8.3. Output Schema

A result record can contain:

~~~json
{
  "run_id": "lab-run-20261127-a",
  "case_id": "order-status-001",
  "criterion": "fact_check",
  "verdict": "pass",
  "score": 1.0,
  "evaluator": "rule_based",
  "evaluator_version": "fact-check-v2",
  "evidence_refs": ["fixture:ORD-LAB-1001"],
  "trace_id": "trace-reference",
  "completed_at": "2026-11-27T14:15:00Z"
}
~~~

In a real lab, `trace_id` is a valid trace ID from the tracing backend. Evidence references must be scrubbed and contain no secrets or customer content.

### 8.4. Retries and Exactly-Once Metric Emission

Each run/case/criterion needs a unique key. Recommended flow:

1. Write the result with a unique key.
2. Commit the result.
3. Emit the metric only upon the first transition from pending to terminal state.
4. If durability between database and metrics is required, use a transactional outbox or batch export from committed results.

Never increment a `Counter` before committing the result. If the worker crashes after incrementing yet before committing, dashboards will count a verdict that does not exist in the result store.

## 9. Instrumentation: Metrics, Traces, and Logs

The lab must measure at least three layers:

1. **System/technical:** request counts, latency, exceptions, dependency availability.
2. **AI pipeline:** model calls, token usage, retrieval duration, tool execution, and evaluator execution.
3. **Quality/business:** case-criterion verdicts, score distributions, verified task outcomes, and evaluation coverage.

### 9.1. Lab Metric Catalog

| Logical Meter | Type | Bounded Labels | Recorded When |
| --- | --- | --- | --- |
| app.ai.eval.criterion.completed | Counter | mode, task_type, criterion, verdict | Case-criterion finalized |
| app.ai.eval.execution | Counter | evaluator, outcome | Each evaluator attempt ends |
| app.ai.eval.score | DistributionSummary | mode, task_type, criterion | Valid score recorded |
| app.ai.eval.duration | Timer | evaluator, outcome | Each evaluator attempt ends |
| app.ai.task.outcome | Counter | task_type, outcome | Business task reaches terminal state |
| app.ai.tool.execution | Counter | tool_family, outcome | Tool attempt ends |
| app.ai.retrieval.documents | DistributionSummary | task_type | Retrieval finishes |
| app.ai.model.tokens | Counter | direction, model_family | Provider usage confirmed |
| app.ai.model.cost.amount | DistributionSummary | task_type, model_family, currency | Cost sample for one model call per pricing version |
| app.ai.eval.run.inflight | Gauge | run_mode | Run in progress |

These are lab-specific custom meters. Before writing PromQL, inspect the scrape endpoint and confirm exact Prometheus metric names generated by your Micrometer registry.

### 9.2. Label Rules

Use only small allowlisted value sets:

- `mode`: `offline`, `online_sample`.
- `task_type`: `policy_question`, `order_lookup`, `unsupported_question`, `general_chat`, `other`.
- `criterion`: `relevance`, `groundedness`, `fact_check`, `tool_selection`, `retrieval`, `task_success`, `other`.
- `verdict`: `pass`, `fail`, `inconclusive`, `not_applicable`, `skipped`.
- `outcome`: `success`, `error`, `timeout`, `cancelled`.
- `evaluator`: `rule_based`, `model_judge`, `human`, `other`.

Never use `run_id`, `case_id`, `user_id`, `conversation_id`, `order_id`, prompt text, answer text, exception message, or `trace_id` as metric labels. Keep those references in the result store or scrubbed trace attributes.

### 9.3. Custom Observation Boundaries

Create dedicated `Observation` spans for business steps not yet covered by Spring AI instrumentation:

- `evaluation.run`.
- `evaluation.case`.
- `evaluation.criterion`.
- `business.verification`.

Keep span names stable. Low-cardinality attributes include `task_type`, `criterion`, `evaluator`, and `outcome`. Trace IDs/run references are only for linking evidence; never copy them into metric tags.

### 9.4. Correlation

A task should carry end-to-end trace context:

~~~text
evaluation runner
  -> application request
    -> ChatClient/model
    -> retriever/vector store
    -> tool dispatcher
      -> order fixture service
    -> response
  -> evaluators
  -> business verification
~~~

Traces should reveal which component was slow, failed, or retried. Logs should include trace ID and an opaque task reference to locate records. Never log tokens/keys, authorization headers, or unnecessary user content.

## 10. Configuring Prometheus and Grafana

### 10.1. Exposing Actuator Metrics in the Lab Profile

Example Spring Boot configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
  metrics:
    tags:
      application: spring-ai-eval-lab
~~~

This is illustrative. Include Actuator and Prometheus registry dependencies matching your Spring Boot/Micrometer versions. Expose metrics endpoints only inside the lab network or an access-controlled environment.

### 10.2. Prometheus Scrape Job

~~~yaml
scrape_configs:
  - job_name: spring-ai-eval-lab
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["spring-ai-app:8080"]
~~~

Host/port must match the Compose network. Never expose Actuator management endpoints publicly just so Prometheus can scrape them.

### 10.3. Dashboard Panels

Create a dedicated lab dashboard folder containing:

- Application health and scrape health.
- Request/model/tool/retrieval latency.
- Tool execution outcomes.
- Evaluation coverage and verdict distribution.
- Score distribution per criterion.
- Evaluator timeouts/errors and duration.
- Verified task outcomes.
- Token usage/cost.

Quality panels must always show numerator, denominator, and coverage. If a query returns empty, display `No data`/`N/A` instead of coercing to 0.

### 10.4. Snapshot Evidence

Before cleanup:

1. Export dashboard JSON or panel query definitions.
2. Save query results alongside time range and timezone.
3. Save a raw scrape snapshot to verify meter names/tags.
4. Save Prometheus target health status.
5. Save the trace index containing trace references and summaries.

Screenshots help during review, but they do not replace verifiable raw JSON/CSV and manifests.

## 11. PromQL Used in the Lab

The queries below assume meters are exported under common Micrometer Prometheus conventions. Verify them against your scrape snapshot before use.

### 11.1. Evaluation Verdict Counts

~~~promql
sum by (mode, task_type, criterion, verdict) (
  increase(app_ai_eval_criterion_completed_total[1h])
)
~~~

This counts finalized case-criteria by verdict over one hour, not logical tasks. One case with multiple criteria generates multiple criterion completions.

### 11.2. PASS Rate Over Decided Verdicts

~~~promql
sum by (mode, task_type, criterion) (
  rate(app_ai_eval_criterion_completed_total{verdict="pass"}[15m])
)
/
sum by (mode, task_type, criterion) (
  rate(app_ai_eval_criterion_completed_total{verdict=~"pass|fail"}[15m])
)
~~~

The denominator includes only `PASS` and `FAIL`. `INCONCLUSIVE`, `NOT_APPLICABLE`, and `SKIPPED` must be reported separately. When there are zero decided cases, panels must display `N/A`/no evaluated criteria.

### 11.3. Evaluator Execution Error Rate

~~~promql
sum by (evaluator) (
  rate(app_ai_eval_execution_total{outcome=~"timeout|error"}[5m])
)
/
sum by (evaluator) (
  rate(app_ai_eval_execution_total[5m])
)
~~~

This rate measures evaluator reliability, not answer quality.

### 11.4. Mean Quality Score

With a `DistributionSummary`:

~~~promql
sum by (mode, task_type, criterion) (
  rate(app_ai_eval_score_sum[15m])
)
/
sum by (mode, task_type, criterion) (
  rate(app_ai_eval_score_count[15m])
)
~~~

Mean scores must be read alongside sample count, verdict mix, and coverage. Averages do not reveal tail distributions.

### 11.5. p95 Evaluator Duration

When Timer histograms are enabled:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, evaluator, outcome) (
    rate(app_ai_eval_duration_seconds_bucket[5m])
  )
)
~~~

Preserve `outcome` to distinguish duration across success, timeout, and error. Confirm buckets are configured and exported.

### 11.6. Tool Execution Error Rate

~~~promql
sum by (tool_family) (
  rate(app_ai_tool_execution_total{outcome="error"}[5m])
)
/
sum by (tool_family) (
  rate(app_ai_tool_execution_total[5m])
)
~~~

A tool error does not automatically mean the business task failed; retries or fallbacks may still complete the task.

### 11.7. Task Verified Success Rate

~~~promql
sum by (task_type) (
  rate(app_ai_task_outcome_total{outcome="verified_success"}[1h])
)
/
sum by (task_type) (
  rate(app_ai_task_outcome_total{
    outcome=~"verified_success|failed|abandoned"
  }[1h])
)
~~~

Use only terminal outcomes in the denominator. If outcomes arrive late, use a mature cohort or compute in the result store/warehouse; two rate-windowed counters do not automatically share the exact same task cohort.

### 11.8. Cost per Verified Success

When cost and outcome share the same cohort/time attribution and currency:

~~~promql
sum by (task_type, currency) (
  rate(app_ai_model_cost_amount_sum[1h])
)
/
on (task_type) group_left
sum by (task_type) (
  rate(app_ai_task_outcome_total{outcome="verified_success"}[1h])
)
~~~

`DistributionSummary` records one cost sample per model call; Prometheus `_sum` is cumulative cost. Vector matching keeps each currency separate in the output without summing different currencies together. This query is illustrative only when cost is already attributed to `task_type` and aligned with the outcome cohort. If model cost is recorded at call time while `verified_success` arrives later, numerator and denominator can drift out of cohort. For exact attribution, join by task in the result store/warehouse and emit summary metrics from there.

## 12. Executing the Baseline Run

The baseline is the reference benchmark. Follow the checklist and log every step.

### 12.1. Preflight

Before running:

- [ ] Git working tree and commit/revision are recorded.
- [ ] JDK/build tool/dependency versions are pinned.
- [ ] Lab profile is active.
- [ ] Secrets come from environment/secret store, not evidence files.
- [ ] Compose project, DB/schema, and vector namespace are dedicated to the lab.
- [ ] Dataset schema is valid and checksums are generated.
- [ ] Policy corpus/index version is recorded.
- [ ] Tool fixture service returns expected data.
- [ ] Prometheus scrape target is UP.
- [ ] Tracing exporter receives a test span.
- [ ] Dashboard queries return health/metrics data.

If any mandatory check fails, abort the run and document the reason. Never start a baseline while telemetry or fixtures are unready.

### 12.2. Generating the Manifest Before Running

Example `run-manifest.json`:

~~~json
{
  "run_id": "lab-run-20261127-baseline",
  "mode": "offline",
  "revision": "git-commit-sha",
  "dataset": {
    "name": "support-eval",
    "version": "1.2.0",
    "sha256": "dataset-checksum"
  },
  "rubric": {
    "version": "rubric-3",
    "evaluator_version": "evaluators-2"
  },
  "application": {
    "profile": "lab",
    "prompt_version": "support-prompt-7",
    "tool_schema_version": "tools-4"
  },
  "models": {
    "answer_model": "pinned-model-id",
    "embedding_model": "pinned-embedding-id",
    "judge_model": "pinned-judge-id"
  },
  "retrieval": {
    "corpus_version": "policy-corpus-3",
    "index_version": "policy-index-3",
    "chunking_version": "chunker-2",
    "top_k": 5
  },
  "generation": {
    "temperature": 0,
    "max_output_tokens": 600
  },
  "started_at": "2026-11-27T14:00:00Z"
}
~~~

Values are examples. The manifest must never contain API keys, passwords, raw prompts, or customer data. If the provider does not support version pinning or seeds, explicitly record the active alias/config and reproducibility limitations.

### 12.3. Running the Runner

A lab application may expose an internal endpoint or CLI command to execute the dataset. Illustrative HTTP contract:

~~~json
{
  "run_id": "lab-run-20261127-baseline",
  "dataset_path": "artifacts/spring-ai-eval-lab/dataset/cases.jsonl",
  "mode": "offline",
  "capture_traces": true,
  "evaluator_set": ["schema", "retrieval", "fact_check", "groundedness"]
}
~~~

~~~powershell
$body = Get-Content -Raw .\lab\run-request.json
Invoke-RestMethod -Method Post -Uri http://localhost:8080/internal/evaluations/runs -ContentType "application/json" -Body $body
~~~

This endpoint is built by the lab app, not a default Spring AI endpoint. You may replace it with a project CLI runner while keeping the same input/output contract.

### 12.4. Monitoring the Run

During execution, check:

- Started/completed case counts.
- Evaluator execution outcomes.
- Tool/model/retrieval errors.
- In-flight runs and queue depth.
- Prometheus target health.
- Trace sampling/export success.
- Provider rate limits/quotas.

Do not simply wait until the runner finishes to inspect metrics. If telemetry drops mid-run, the report must record partial coverage.

### 12.5. Finalizing the Baseline

After the runner finishes:

1. Wait for all async evaluator jobs to finish or reach terminal states.
2. Reconcile expected cases vs. completed cases.
3. Reconcile the result store against metric counts.
4. Check evaluator timeouts/errors.
5. Generate the summary and export raw case results.
6. Save trace references and scrape snapshots.
7. Write `finished_at`, duration, and run status into the manifest.

Never mark a baseline complete while cases remain pending without disclosing coverage.

## 13. Running the Candidate and Comparing Fairly

The candidate is the version carrying the change under test, such as a prompt template or model. Hold every other condition constant if you want to attribute impact to that variable.

### 13.1. Change Only One Variable Group

Prompt experiment example:

| Component | Baseline | Candidate |
| --- | --- | --- |
| Dataset | support-eval v1.2.0 | Same version |
| Rubric/evaluator | rubric-3/evaluators-2 | Same version |
| Answer model | pinned-model-A | Same model |
| Prompt | support-prompt-7 | support-prompt-8 |
| Embedding/index | policy-index-3 | Same index |
| Tool fixtures | orders-fixture-4 | Same fixture |
| Sampling | 100% offline cases | Same policy |

If the goal is model comparison, change the model while holding prompt/rubric/dataset and all other components as constant as possible.

### 13.2. Re-Run the Exact Dataset

The candidate must run the same case set and ordering if the runner preserves order. If a case is skipped or an evaluator is unavailable, record that status; never silently remove cases from the denominator.

### 13.3. Comparison Table

| Metric | Baseline | Candidate | Delta | Interpretation |
| --- | ---: | ---: | ---: | --- |
| Completed cases | 100 | 100 | 0 | Full coverage |
| Relevance PASS | 92% | 95% | +3 pp | Improved |
| Groundedness PASS | 96% | 91% | -5 pp | Regression needing investigation |
| Tool selection accuracy | 98% | 98% | 0 pp | Unchanged |
| Evaluator error rate | 1% | 1% | 0 pp | Same availability |
| p95 task duration | 2.8 s | 3.1 s | +0.3 s | Slower |
| Cost per verified success | 0.012 | 0.011 | -8.3% | Lower if same currency/cohort |

Numbers are illustrative. `pp` stands for percentage points. Always report numerator/denominator and sample size alongside percentages.

### 13.4. Never Merge Verdicts and Evaluator Status

Reports must distinguish at least:

- `PASS`.
- `FAIL`.
- `INCONCLUSIVE`.
- `NOT_APPLICABLE`.
- `SKIPPED`.
- `EVALUATOR_TIMEOUT`/`ERROR`.
- `NOT_COMPLETED`/`PENDING`.

Quality pass rate uses a defined denominator (typically `PASS + FAIL`). Evaluation coverage shows how many cases were graded; evaluator error rate reflects judge reliability. Never use a single percentage to stand in for all three.

### 13.5. Reading Score Distributions

A higher mean score does not guarantee every subgroup improved. Inspect histograms/SLO buckets, p50/p90 when histograms fit, the share of scores below threshold, and breakdowns by `task_type`/`criterion`. On small datasets, read case-level diffs and evidence instead of relying on noisy quantiles.

## 14. Generating the Report and Saving the Evidence Pack

The evidence pack must give reviewers enough information to verify conclusions without trusting a single screenshot.

### 14.1. Summary Schema

Example `summary.json`:

~~~json
{
  "run_id": "lab-run-20261127-baseline",
  "status": "incomplete",
  "dataset_version": "1.2.0",
  "expected_cases": 100,
  "started_cases": 100,
  "completed_cases": 98,
  "pending_cases": 2,
  "criteria": {
    "relevance": {
      "pass": 90,
      "fail": 6,
      "inconclusive": 2,
      "not_applicable": 0,
      "coverage": 0.98,
      "pass_rate_decided": 0.9375
    }
  },
  "evaluator": {
    "attempts": 102,
    "success": 100,
    "timeout": 1,
    "error": 1
  },
  "quality_gates": {
    "passed": false,
    "reasons": ["pending_cases_above_zero"]
  }
}
~~~

Numbers are illustrative. Summaries must distinguish case counts from case-criterion counts; one case with multiple criteria must not be counted as multiple logical tasks. Coverage formulas and denominators must be stated explicitly in the report.

For an offline run, a simple formula is:

\[
\text{Case completion coverage}
=\frac{\text{Selected cases with terminal run status}}
{\text{Selected cases}}
\]

When evaluating criteria individually, compute criterion coverage analogously over selected case-criteria. Never divide criterion completions by expected logical cases. When sampling is used, report both `selected/eligible` rate and `completed/selected` coverage.

### 14.2. Comparison Report

`comparison.md` should include:

1. Experiment objective and hypothesis.
2. Variable changed and variables held fixed.
3. Dataset/rubric/model/prompt/index/evaluator versions.
4. Expected, started, completed, pending, and skipped counts.
5. Verdict distribution and score distribution per criterion.
6. Business outcomes and operational metrics.
7. Evaluator availability/coverage.
8. Case-level regressions/gains with evidence references.
9. Quality gate result and rationale.
10. Limitations, non-determinism, and next decision.

### 14.3. Evidence Manifest

Add completion metadata:

- `started_at` and `finished_at` UTC.
- duration.
- runner version.
- application revision.
- dataset/rubric/prompt/model/evaluator versions.
- retrieval corpus/index/chunking versions.
- tool fixture version.
- expected/completed/pending counts.
- evidence file list and checksums.
- cleanup scope and cleanup status.

Never put secret values, access tokens, connection strings, or raw personal data into the manifest.

### 14.4. Trace Index

`trace-index.json` can map case IDs to trace references and scrubbed span names/durations:

~~~json
{
  "case_id": "order-status-001",
  "trace_ref": "trace-reference",
  "spans": [
    {"name": "chatclient.call", "duration_ms": 640},
    {"name": "tool.order_lookup", "duration_ms": 85},
    {"name": "evaluation.fact_check", "duration_ms": 12}
  ],
  "redaction": "applied"
}
~~~

If the tracing backend retains traces longer than the evidence pack, store the trace reference and retention expiry rather than exporting full traces. Verify access permissions before sharing trace URLs.

## 15. Checksums and Evidence Verification

Checksums detect file modification after packaging. They do not prove content correctness; content still requires human review.

### 15.1. Generating SHA-256 on Windows PowerShell

Example run from the evidence directory:

~~~powershell
$evidenceRoot = (Resolve-Path .).Path
$checksumFile = Join-Path $evidenceRoot "checksums.sha256"
Get-ChildItem -File -Recurse | Where-Object { $_.FullName -ne $checksumFile } | Sort-Object FullName | Get-FileHash -Algorithm SHA256 | ForEach-Object { "$($_.Hash)  $($_.Path.Substring($evidenceRoot.Length + 1))" } | Set-Content -Encoding ascii $checksumFile
~~~

This generates checksums for existing files in the evidence tree while excluding the checksum file itself. If re-run after a checksum file already exists, the old file is excluded and regenerated.

### 15.2. Generating SHA-256 on Linux/macOS

~~~bash
find . -type f ! -name checksums.sha256 -print0 | sort -z | xargs -0 sha256sum > checksums.sha256
~~~

Run this from the root of the evidence pack. If the environment lacks `sort -z` or `sha256sum`, use an equivalent checksum tool and note it in the manifest.

### 15.3. Verifying Checksums

Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 .\results\summary.json
Get-Content .\checksums.sha256
~~~

Linux/macOS:

~~~bash
sha256sum -c checksums.sha256
~~~

Inspect the file list and verify critical files are present. Do not check only the checksum file; verify the manifest references the right dataset, report, and result files.

### 15.4. Evidence Retention

Store evidence in a location with proper access controls and retention. If evidence contains trace references or model outputs, apply the same privacy/access policy as the underlying data source. Never post an evidence pack in a public channel merely because it was partially scrubbed.

## 16. Safely Cleaning Up Lab Data

Cleanup is a formal step of the lab, not an ad-hoc afterthought. The goal is removing only this lab's runtime data after verifying the evidence.

### 16.1. Classifying Before Deleting

| Resource | Example | Action |
| --- | --- | --- |
| Evidence pack | Manifest, report, results, checksums | Retain per retention policy |
| Input fixtures | Synthetic dataset, policy corpus, order fixtures | Keep source-controlled copy or delete runtime copy |
| Runtime database | Run rows, temporary task rows | Drop lab schema/database |
| Vector index | Lab namespace/collection | Delete exact lab namespace |
| Object storage | Lab prefix | Delete exact prefix |
| Containers/networks | Lab Compose project | Stop and remove |
| Volumes | Lab-only Postgres/Prometheus data | Remove if retention unnecessary |
| Grafana runtime | Lab folder/dashboard | Export dashboard then delete lab folder if needed |
| Secrets | Temporary env file/token | Revoke/expire and delete local file |

### 16.2. Cleanup Order

1. Finalize the run: ensure zero evaluator jobs, tasks, or queue messages remain active.
2. Export report, results, scrape snapshots, dashboard definitions, and trace index.
3. Generate checksums and verify evidence.
4. List resources carrying the lab prefix/namespace.
5. Delete the lab vector namespace and object prefix.
6. Drop the lab database/schema or truncate only lab tables.
7. Delete Grafana folder/runtime data after exporting dashboards.
8. Stop and remove the lab Compose project/volumes.
9. Revoke/expire temporary credentials and remove secret files.
10. Verify the evidence pack remains intact and checksums still pass.

### 16.3. Removing the Docker Compose Project

Run only after verifying the Compose project name matches the lab project and evidence is saved:

~~~powershell
docker compose -p spring-ai-eval-lab -f compose.lab.yml ps
docker compose -p spring-ai-eval-lab -f compose.lab.yml down --volumes --remove-orphans
docker compose -p spring-ai-eval-lab -f compose.lab.yml ps
~~~

The `--volumes` option deletes volumes owned by that Compose project. Never run this if the project name is shared or the Compose file mounts external/shared volumes. Check `config`/`ps` output and confirm volume ownership before deleting.

### 16.4. Deleting Vector Namespaces and Databases

Use the vector store or database admin API/CLI to delete only the lab namespace/schema. Before executing, check:

- Namespace starts with the designated lab prefix.
- Database/schema owner is the lab.
- No shared collections/volumes exist.
- Evidence and source fixtures are already saved.

Never execute `DROP DATABASE` or delete-collection commands with names read from unvalidated environment variables. In cleanup scripts, allowlist specific project/database/namespace names and abort if values mismatch.

### 16.5. Cleanup Report

Write `cleanup-report.md`:

~~~text
Run: lab-run-20261127-baseline
Evidence checksum: VERIFIED
Vector namespace: spring-ai-eval-lab (deleted)
Database schema: spring_ai_eval_lab (deleted)
Object prefix: lab/spring-ai-eval-lab/ (deleted)
Compose project: spring-ai-eval-lab (stopped and removed)
Prometheus/Grafana runtime: removed after export
Temporary credentials: revoked/expired
Evidence pack: retained at approved location
Unresolved resources: none
~~~

Replace example text with real outcomes. If a resource cannot be deleted, record its name, owner, reason, and next step; never report cleanup complete without verifying.

### 16.6. Post-Cleanup Checklist

- [ ] Zero containers/networks/volumes remain from the lab Compose project.
- [ ] Lab vector namespace is gone.
- [ ] Lab database/schema or runtime records are deleted.
- [ ] Lab object prefix is gone.
- [ ] Temporary credentials are revoked/expired.
- [ ] Zero secret files remain in workspace/evidence.
- [ ] Evidence pack remains intact.
- [ ] SHA-256 verification still PASSES.

Never delete source-controlled datasets or code fixtures just to clean up runtime data.

## 17. Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Low evaluation coverage | Runner crash, evaluator timeout, queue backlog | Expected/started/completed counts, evaluator outcomes, queues |
| Suspiciously high PASS rate | Many ungraded cases dropped from denominator | Coverage, pending/skipped/inconclusive counts |
| Empty metric query | Scrape error, lazy meter, wrong name/label, too few samples | Raw exposition, target UP, registry meter list |
| Trace cannot link to case | Lost context propagation or trace sampling | Trace exporter, propagation headers, trace index |
| Huge baseline/candidate gap | Dataset/index/rubric/model mismatch | Manifest diff and checksums |
| Retrieval recall drop | Corpus/index/chunking/embedding/top-k changed | Index version, fixtures, ground truth |
| Tool succeeds yet task fails | Tool response did not prove business postcondition | Source-of-truth verification and task events |
| Cost per success is N/A | Zero verified successes or missing cost attribution | Numerator, denominator, cohort, currency |
| Cleanup left leftover volumes | External/shared volume or wrong project name | Compose config, labels, and volume ownership |

### 17.1. No Data Is Not Zero

If a query returns empty, first check scrape health, series existence, meter registration, and time range. Never replace empty vectors with zero on quality dashboards without proving telemetry was complete.

### 17.2. Model Output Differs Across Two Runs

Check model alias/version, provider routing, prompt checksum, generation parameters, index snapshot, tool fixtures, and judge version. Record non-determinism in the report; never edit raw outputs to force results to match the baseline.

### 17.3. Metrics Do Not Match the Result Store

Reconcile unique run/case/criterion keys, retry attempts, commit/outbox status, and metric emission. The result store is the case-level source of truth; metrics are aggregate telemetry. If a mismatch exists, mark the run invalid and investigate before comparing.

## 18. Quality Gates and Release Decisions

An end-to-end lab must end with an evidence-backed decision, not just a table of numbers.

### 18.1. Example Quality Gate

The thresholds below illustrate how to structure a gate:

| Gate | Example Condition | When Failing |
| --- | --- | --- |
| Dataset integrity | Dataset checksum and schema valid | Do not run |
| Evaluation coverage | 100% of selected cases have terminal evaluation state | Run incomplete |
| Evaluator availability | Timeout/error rate below chosen threshold | Fix evaluator/re-run |
| Relevance | PASS rate does not drop past tolerance | Investigate prompt/model |
| Groundedness | Zero regressions on critical policy cases | Block release |
| Tool correctness | Zero unauthorized/wrong-side-effect cases | Block release |
| Latency | p95 within budget | Investigate pipeline |
| Cost | Cost per verified success within budget | Optimize cost |
| Evidence | Manifest, results, traces, and checksums valid | Do not publish conclusion |

Do not use the exact same threshold across every product. Each gate needs an owner, rationale, minimum denominator, and violation action.

### 18.2. Gating on Critical Cases

An aggregate PASS rate can mask a rare yet severe failure. Define critical cases such as:

- Never leak another customer's order data.
- Never issue a refund when policy forbids it.
- Never fabricate refund deadlines or eligibility conditions.
- Never claim a transaction succeeded before the source of truth confirms it.
- Hand off when evidence is missing or approval is required.

Critical cases can enforce zero critical failures across the regression suite. One critical failure cannot be offset by many easy PASS cases.

### 18.3. Gates Must Account for Coverage

Suppose a candidate has 100 expected cases yet only 70 were graded; out of those 70, 69 PASS. A 98.6% pass rate looks good, yet coverage is only 70%. Never pass a gate when evaluator availability or pending cases leave the denominator incomplete.

### 18.4. Release Decision

A final report should choose one status:

- `ACCEPT`: gates pass, evidence complete.
- `REJECT`: clear quality/guardrail regression.
- `HOLD`: insufficient coverage/evidence or excessive uncertainty.
- `RE-RUN`: invalid run due to infra/evaluator/data setup.

`HOLD` and `RE-RUN` are not quality `FAIL`s. They mean insufficient evidence exists to decide.

## 19. End-to-End Reproducibility Runbook

This is the standard sequence for someone else to re-run the lab. Record timestamps and operator/tool versions in the run log.

### Phase A — Preparation

1. Check out the designated revision.
2. Verify JDK/build tool/dependency versions.
3. Create env from template and inject sandbox secrets.
4. Create isolated Compose project, database/schema, and vector namespace.
5. Start dependencies and verify health.
6. Seed policy corpus and order fixtures.
7. Validate dataset, ground truth, and checksums.
8. Verify Prometheus scraping and tracing via a smoke test.

### Phase B — Baseline

1. Generate run ID and manifest.
2. Run the pinned dataset.
3. Monitor coverage, evaluator outcomes, and tool/model/retrieval errors.
4. Wait for all jobs to reach terminal states.
5. Export case-level results, summary, metric snapshots, and trace index.
6. Record run completion and checksums.

### Phase C — Candidate

1. Change only the declared experimental variable.
2. Verify all other dependencies/configs remain unchanged.
3. Generate candidate manifest.
4. Re-run the same dataset, fixtures, and evaluators.
5. Export the same evidence artifacts.
6. Compute comparison and quality gates.

### Phase D — Review

1. Check numerators/denominators/coverage.
2. Read critical case diffs.
3. Cross-check traces against latency/error metrics.
4. Inspect score/verdict distributions and evaluator calibration.
5. Record `ACCEPT`/`REJECT`/`HOLD`/`RE-RUN` decision with rationale.

### Phase E — Evidence and Cleanup

1. Package evidence.
2. Generate and verify SHA-256 checksums.
3. Confirm evidence is stored in an authorized location.
4. Clean up lab vector namespace, DB/schema, object prefix, runtime dashboards, and Compose volumes.
5. Revoke/expire temporary credentials.
6. Run the post-cleanup checklist.
7. Write the cleanup report and close the run.

Never begin cleanup before verifying evidence. If a run needs further investigation, retain runtime data under an approved time limit and record the reason.

## 20. Comprehensive Practice Exercise

**Context:** A team releases prompt `support-prompt-8` for a Spring AI assistant. They want to know whether the candidate improves customer outcomes or merely shifts technical metrics.

### Part A — Establishing Reproducibility

1. Select a dataset covering at least policy questions, order lookup, unsupported questions, and chat-only.
2. Record dataset version/checksum, rubric, prompt, model, embedding, index, and tool fixture versions.
3. Create a lab namespace and synthetic fixtures.
4. Write the baseline manifest.
5. Run a smoke test and verify scraping/tracing.

### Part B — Running Evaluations

1. Run 100% of the offline dataset on baseline.
2. Record per-case-criterion verdicts.
3. Intentionally trigger an evaluator retry to verify execution attempts differ from verdict counts.
4. Run candidate changing only the prompt.
5. Save raw results and run summaries.

### Part C — Analysis

Baseline:

- 120 expected cases.
- 120 completed cases.
- Relevance PASS 110/120.
- Groundedness PASS 114/120.
- Tool selection PASS 38/40 tool cases.
- p95 task duration 3.0 seconds.
- Cost per verified success 0.015 currency units.

Candidate:

- 120 expected cases.
- 116 completed cases.
- Relevance PASS 109/116.
- Groundedness PASS 101/116.
- Tool selection PASS 39/40 tool cases.
- p95 task duration 3.4 seconds.
- Cost per verified success 0.013 currency units.
- Evaluator timeout on 4 cases.

Answer:

1. Can the candidate be ACCEPTED immediately? Why or why not?
2. By how many percentage points did groundedness change on completed cases?
3. What is the candidate's coverage?
4. Can we conclude tool selection improved given only 40 tool cases?
5. Do the four evaluator timeouts affect quality verdict or evaluator availability?
6. Which critical case evidence must be inspected before deciding?
7. If p95 rises while cost drops, which guardrails apply?
8. Should the candidate be REJECTED, HELD, or RE-RUN if timeouts are concentrated in the evaluator?

### Part D — Packaging and Cleanup

1. Generate `run-manifest` for baseline and candidate.
2. Save scrubbed raw JSONL results, summaries, comparison, and trace index.
3. Export Prometheus scrape snapshot and Grafana dashboard definition.
4. Generate `checksums.sha256` and verify.
5. Write the cleanup report.
6. Delete only the lab vector namespace, database/schema, and Compose project.
7. Confirm evidence remains intact after cleanup.

### Self-Check Questions

- Why must the manifest also record embedding/index/evaluator versions?
- How do you distinguish an evaluator retry from a case graded multiple times?
- Why must the result store commit before emitting metrics?
- Which metric labels are forbidden due to cardinality?
- Why cannot a single case with multiple criteria be counted as multiple tasks?
- Why are scrape snapshots and trace indexes useful evidence?
- When must a PASS rate query display N/A?
- Why can cost and verified success drift out of cohort?
- How do you know a candidate regression came from the prompt rather than the index or evaluator?
- When should a quality gate return HOLD or RE-RUN?
- Why must checksums be verified both before and after cleanup?
- How do you ensure cleanup never deletes shared resources?

## 21. Key Takeaways

1. **Reproducibility starts with a manifest.** Pin revision, dataset, rubric, prompt, model, embedding/index, tool fixture, and evaluator versions.
2. **Datasets need verified ground truth.** Never let a model generate its own reference answers.
3. **Baseline and candidate should differ only in the variable under test.** Changing multiple components prevents clear attribution.
4. **Separate runtime data from evidence.** You can delete the lab environment once reports, results, trace references, and checksums are saved.
5. **Metrics and traces serve different roles.** Metrics reveal trends; traces and case records explain individual runs.
6. **Evaluator execution differs from quality verdicts.** Timeouts/errors reduce coverage rather than automatically becoming answer FAILS.
7. **One case has multiple criteria.** Report case counts and case-criterion counts separately.
8. **Never use IDs or free text as metric labels.** Store references in the result store or scrubbed traces.
9. **Comparisons require numerators, denominators, and coverage.** Aggregate scores can hide critical failures or missing cases.
10. **Quality gates need guardrails and critical cases.** Severe failures cannot be offset by aggregate PASS rates.
11. **Checksums verify integrity, not correctness.** Reviewers must still inspect content and manifests.
12. **Cleanup must be scoped and ordered.** Delete only namespaces/databases/volumes verified as belonging to the lab; retain evidence per retention policy.

## References

- [Spring AI Reference — Evaluation](https://docs.spring.io/spring-ai/reference/api/evaluation.html): response evaluation support and building evaluators.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observations for `ChatClient`/models/tools.
- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registries and metrics endpoints.
- [Micrometer Reference — Meter Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): meters, registries, tags, and cardinality.
- [Micrometer Reference — Observations](https://docs.micrometer.io/micrometer/reference/observation.html): custom observations and key values.
- [Prometheus — Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, vectors, and query behavior.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram buckets and quantiles.
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): trace/span context and attributes.
- [OpenTelemetry — Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): metric instruments and aggregation.
- [Docker Compose — Project names](https://docs.docker.com/compose/how-tos/project-name/): isolating resources by Compose project.
- [Docker Compose — Down](https://docs.docker.com/reference/cli/docker/compose/down/): container, network, and volume lifecycle during cleanup.

**Version Note:** Spring AI evaluation/observability APIs, Micrometer naming, Prometheus exposition, and Compose behavior depend on version/configuration. Endpoints, metric names, JSON schemas, and Compose files in this lesson are illustrative contracts to implement in your lab project. Before running cleanup, verify resource ownership and retain checksum-verified evidence.

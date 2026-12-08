# Model Versioning and Error Observability for AI Applications

> **Chapter:** AI and Machine Learning  
> **Scope:** Operating AI applications on Alibaba Cloud, from models trained and deployed via Platform for AI (PAI), Object Storage Service (OSS), and Elastic Algorithm Service (EAS) to applications calling models through Alibaba Cloud Model Studio. Integrates observability with Simple Log Service (SLS), Application Real-Time Monitoring Service (ARMS), and appropriate resource/alerting tools. Illustrative names and thresholds must be calibrated to your infrastructure, region, product versions, and actual SLOs.

An AI application can return HTTP `200` yet still deliver a wrong answer, reason over stale data, or emit malformed output. Conversely, identical application code can behave differently when the model version, prompt, retrieved data, or inference configuration changes. Therefore, **version management** and **error observability** must cover the entire response-generation chain, not just source code versions or container health.

## 1. Objectives and Context

After this lesson, learners will be able to:

1. Distinguish *model artifact* versions, *inference service* versions, *prompt* versions, *data/embedding/index* versions, and *application release* versions.
2. Construct an immutable release manifest to trace why a specific request produced a specific answer.
3. Use PAI Model Management and EAS for registration, deployment, monitoring, traffic shifting, and rollback; recognize differences when invoking models via Model Studio.
4. Design metrics, logs, traces, and quality evaluations to catch both operational failures and semantic model errors.
5. Write an incident runbook, canary/rollback gates, data-safety policies, and observability cost controls.

**Real-world scenario:** An online retailer deploys a customer support assistant. The service receives a question, retrieves policy documents from a knowledge base, calls a model to generate an answer, and validates the schema before replying. The team tests a new model for better Vietnamese fluency. After deployment, the API still returns `200`, but answers missing citations increase, time to first token stretches, and cost per query rises. When complaints arrive, operations needs to answer: which **model/prompt/index/version** served that request, which stage failed, and how to roll back safely.

### 1.1. Request Path of a Single Inference Call

~~~mermaid
flowchart LR
    U["User"] --> A["API / BFF application"]
    A --> R["Data retrieval (RAG)"]
    R --> V["Document store / vector index"]
    A --> P["Prompt template + policy"]
    P --> G["Inference gateway"]
    R --> G
    G --> M["Model Studio API or PAI-EAS"]
    M --> O["Validator / post-processing"]
    O --> A
    A --> U
    A -. "Logs/metrics/trace" .-> T["SLS / ARMS / monitoring"]
    G -. "Request ID, latency, tokens" .-> T
    M -. "Service / provider metrics" .-> T
~~~

Conceptual diagram: in production deployments, retrieval, prompt assembly, and validation often run inside the same service; telemetry signals must correlate via a shared `trace_id`.

## 2. Versioning Concepts: Do Not Conflate Layers

| Component | Identifier example | Why track it? |
| --- | --- | --- |
| Application code | Git commit, ACR image digest | Pin code, libraries, routing logic, serialization, and timeouts |
| Model artifact | `support-model:7`, checksum of file in OSS | Identify trained weights, tokenizer, and model config |
| Model registry version | Registered entry in PAI Model Management | Link artifact to metadata, evaluation results, and deploy permissions |
| EAS service version | EAS service configuration revision | Identify image, artifact, compute, replicas, runtime, and routing at deploy time |
| Model Studio model ID | Model ID sent to provider | Identify invoked target; verify whether ID is a pinned snapshot or a mutable alias |
| Prompt version | `support-prompt-v12` | Identify system/developer instructions, template, and parameters |
| Retrieval/data version | `kb-corpus-2026-11-27`, `index-v9` | Identify source corpus, chunking, embedding model, and index |
| Decoding/runtime config | Temperature, top-p, max tokens, tools, safety policy | Explain behavioral differences when using the same model |
| Release/bundle version | `support-ai-r20261129-03` | Bind every layer together for canarying, tracing, and controlled rollback |

**Crucial distinction:** Registering `support-model:7` does not mean the inference service is actively serving it. An EAS service version may point to a different artifact or image; an application release may invoke multiple models. Similarly, a Model Studio API model name does not automatically guarantee immutable backend weights forever: if the provider uses aliases, understand the model ID's update policy and record effective snapshot/version metadata when exposed.

### 2.1. Release Manifest

Maintain a manifest in a change-controlled configuration repository; this artifact is **not an EAS configuration schema**, but your application's internal release contract.

~~~yaml
release_id: support-ai-r20261129-03
environment: production

application:
  git_commit: "a1b2c3d4"
  image: "registry.cn-hangzhou.aliyuncs.com/example/support-api@sha256:<digest>"

inference:
  route: "pai-eas"
  service: "support-infer"
  service_version: "v18"
  model:
    registry_name: "support-model"
    registry_version: "7"
    artifact_uri: "oss://example-ai-artifacts/models/support/v7/"
    artifact_sha256: "<verified-model-checksum>"
  decoding:
    temperature: 0.2
    max_output_tokens: 512

prompt:
  id: "support-prompt"
  version: "12"
  checksum: "<sha256-of-template>"

retrieval:
  corpus_snapshot: "kb-corpus-2026-11-27"
  index_version: "index-v9"
  embedding_model: "embedding-model-2026-11"
  chunking_config_version: "3"

evaluation:
  dataset: "support-golden-v6"
  report_id: "eval-20261129-03"
  approved_by: "release-review"
~~~

Placeholders in `<...>` must be populated with real values from your CI/CD pipeline, never shipped literally to production. For a **Model Studio API** flow, set `inference.route` to `model-studio` and record at least the sent `model_id`, region/workspace, call parameters, provider request ID, and actual version/snapshot if returned by the API. Do not invent internal version numbers for a provider model when the provider does not publish them.

Operational practices:

- **Immutable artifacts:** Store models, tokenizers, and preprocessing scripts at versioned paths; record checksums and restrict OSS overwrite permissions. Never rely on a mutable object as sole evidence for an older release.
- **Pin dependencies:** Prefer ACR image digests, lock runtime dependencies, and version config files. Retain old artifacts long enough to cover rollback and retention requirements.
- **Link evaluations:** Mark a model `approved` only when backed by an offline evaluation report on a held-out dataset plus relevant security and performance tests.
- **Do not confuse versions with status labels:** `candidate`, `staging`, and `production` are mutable deployment stages/routes; artifact versions must be immutable.
- **Realistic reproducibility:** For generative models, identical seeds and parameters do not guarantee bit-identical outputs across runtimes, GPUs, or providers. Aim for configuration traceability and output validation, not token-for-token determinism.

### 2.2. Artifact, Data, and Lineage Management

Example training pipeline:

~~~mermaid
flowchart LR
    D["Dataset snapshot + schema"] --> F["Feature/preprocess version"]
    F --> T["Training job + code + seed"]
    T --> O["Artifact in OSS + checksum"]
    O --> E["Evaluation report"]
    E --> R["PAI Model Management"]
    R --> S["EAS version / Model serving"]
    S --> M["Production telemetry"]
    M --> B["Drift / feedback report"]
    B --> D
~~~

To trace quality regressions, retain training dataset identifiers, preprocessing logic, hyperparameters, image/runtime, key libraries, validation/test evaluations, and inference data sources. In RAG systems, an unchanged language model will still produce different answers when documents or indexes change; indexes require independent versioning and rollback plans.

## 3. Registering and Deploying Models on Alibaba Cloud

### 3.1. PAI Model Management and EAS Flow

PAI **Model Management** supports registering trained models, adding versions to existing models, and deploying registered versions to **Elastic Algorithm Service (EAS)**. Following official documentation, once training completes and model files reside in OSS, operators open the PAI workspace, navigate to **AI Computing Asset Management → Models**, register the model or add a new version, and deploy to EAS as an online inference service.

Sound deployment sequence:

1. **Export artifacts** from the training pipeline; verify checksums and access OSS under least privilege.
2. **Register the model version** in Model Management; tag dataset, evaluation report, approver, and compatible runtime per internal policy.
3. **Create a candidate EAS deployment** with pinned image and artifact; avoid overwriting a live high-traffic deployment in place for risky changes.
4. **Verify quality and performance:** schema conformance, Vietnamese test cases, P95 latency, throughput, memory/GPU usage, cold start, and load behavior.
5. **Promote** the candidate via controlled traffic shifting; monitor per version and expand traffic only as quality gates pass.
6. **Retain EAS service history** and the full release manifest so both the model and coupled components can roll back together.

EAS tracks service versions and deployment history. In the EAS console, operators can inspect version history and roll back to an earlier service version; remember that rolling back a service version **does not restore** overwritten OSS objects or external databases. **In-place updates** can cause service disruption, so test and pick traffic-shifting strategies suited to your availability requirements.

### 3.2. Canary Rollouts via EAS Service Groups

EAS supports **service groups** to place multiple inference services behind a single endpoint and route traffic across them. Under *Custom Allocation*, you can assign traffic weights per service. Illustrative example:

| Service | Artifact | Weight | Expected traffic share |
| --- | --- | ---: | ---: |
| `support-stable` | `support-model:6` | 95 | 95% |
| `support-candidate` | `support-model:7` | 5 | 5% |

Weights represent target distribution ratios for the service group, not a mathematical guarantee of exactly 5% over very short windows or specific user segments. As sufficient telemetry accumulates, ramp the candidate through `5% → 20% → 50% → 100%`, evaluating errors, latency, cost, and quality per version at each step.

If the candidate fails, **set candidate weight to 0 or disable its routing** and ensure the stable service has adequate capacity. If stable shares a broken downstream dependency, shifting weights alone will not resolve the root outage. Always test actual routing paths, session stickiness, and persistence when user flows require consistency.

### 3.3. Calling the Model Studio API

Applications calling Model Studio typically **do not own model weights or EAS service revisions**. Implement versioning in your own layer:

- Track `model_id`, region/workspace, inference parameters, and model switch timestamps in the release manifest.
- Version prompts, tool/function schemas, guardrails, and RAG indexes independently.
- Place model routing behind an inference gateway to simplify canarying, fallback, and reverting to a verified model ID.
- Record `provider_request_id`, HTTP status/error code, token usage, and timing from API responses; never treat HTTP 200 as proof of quality.
- Verify monitoring/logging capabilities for your specific model in the console and region; do not assume every model or inference mode emits identical metrics.

**Example:** An application switches from `model-A` to `model-B` on Model Studio while simultaneously updating `prompt-v11` to `prompt-v12`. If quality degrades, reverting only to `model-A` may fail to restore behavior while `prompt-v12` remains active; the release manifest must support rolling back the coherent bundle.

## 4. Combining Observability Layers

Unlike traditional CRUD APIs, AI applications must monitor **operational reliability**, **performance/capacity**, **output quality**, and **safety/cost**.

| Layer | Key signals | Operational question |
| --- | --- | --- |
| API/gateway | QPS, HTTP status codes, 4xx/5xx rates, timeouts, retries, circuit breakers | Can users reach and call the API? |
| Model serving | Request latency, time to first token (TTFT), token throughput, queues, replicas, CPU/GPU/VRAM | Is the model fast enough and adequately provisioned? |
| Retrieval/RAG | Retrieval success, hit rate, chunk count, vector search latency, index version, empty-retrieval rate | Are answers grounded in the right retrieved knowledge? |
| Parser/agent/tools | JSON/schema validation rate, tool-call error rate, agent loops, step counts, deadlines | Are outputs usable by downstream business logic? |
| Quality | Golden-set correctness, groundedness, citation coverage, hallucination proxies, language slices | Are answers accurate and properly supported? |
| Safety | Policy violation rate, blocked prompt injections, data leaks, unauthorized actions | Is the system operating safely? |
| Cost | Input/output tokens, estimated cost/request, daily spend, cache hit rate, GPU-hours | Is the new release staying within budget? |

**Separate infrastructure errors from semantic errors.** An HTTP `200` can still fail JSON parsing or produce an ungrounded answer. A fluent answer can still be factually wrong. These failures are detectable only through output validation, evaluation suites, and user feedback—never from HTTP 5xx counts alone.

### 4.1. Defining Reliable SLIs

SLI definitions must state explicit **numerators/denominators** and exclusions:

- `availability = successful_user_requests / eligible_user_requests`. "Successful" covers requests answered per contract; separate client errors (e.g., invalid input) from service failures.
- `model_error_rate = failed_model_calls / attempted_model_calls`, broken down into timeouts, provider 5xx, throttling, exceptions, and intentional cancellations.
- `invalid_output_rate = schema_invalid_outputs / completed_model_outputs`. Essential whenever outputs feed automated parsers.
- `citation_missing_rate = answers_without_required_citations / answers_requiring_citations`. Apply when business rules mandate source citations.
- `cost_per_success = estimated_inference_cost / successful_business_requests`. Include retries, fallbacks, and oversized prompts to avoid undercounting cost.

**Small-denominator noise:** A 5% canary over 3 minutes may receive only a handful of requests. Do not trigger automated rollbacks solely on a sharp percentage spike without checking absolute sample counts, baseline rates, and severity. Conversely, for critical incidents like PII leaks or unauthorized tool writes, halt immediately without waiting for statistical significance.

### 4.2. Golden Sets, Online Evaluation, and Drift

Maintain a **golden dataset** covering representative queries (simple, complex, Vietnamese, policy exceptions, malformed inputs), expected outputs or criteria, and data versions. Run offline evaluation prior to release, tracking precision/recall or task-specific metrics. Post-release:

1. Run periodic synthetic probes to verify reachability and schema conformance.
2. Sample eligible requests under data governance rules and evaluate quality via rules, human review, or a calibrated evaluator.
3. Slice comparisons by `release_id`, model version, language, region, query category, and **aggregated** user cohorts.
4. Monitor input distribution shifts, empty-retrieval rates, concept drift, prompt/context lengths, and fallback rates.
5. When immediate ground-truth labels are unavailable, clearly label online quality metrics as proxies; rely on human review and delayed outcome data for final conclusions.

**Never treat a single model judge as infallible truth.** Calibrate automated evaluators against human-scored samples, version the evaluator itself, and report disagreement rates.

## 5. Logs and Traces: Knowing Which Version Served Each Request

### 5.1. Sanitized Event Log Contract

Illustrative application-layer event format (JSON Lines):

~~~json
{
  "timestamp": "2026-11-29T06:05:12Z",
  "event": "ai_inference_completed",
  "severity": "INFO",
  "trace_id": "6a37d15a7a0e49748c3a78211aa9a2d9",
  "request_id": "req-b9d2",
  "provider_request_id": "provider-req-example",
  "release_id": "support-ai-r20261129-03",
  "route": "pai-eas",
  "model_name": "support-model",
  "model_version": "7",
  "service_version": "v18",
  "prompt_version": "12",
  "retrieval_index_version": "index-v9",
  "outcome": "schema_invalid",
  "error_class": "INVALID_MODEL_OUTPUT",
  "http_status": 200,
  "latency_ms": 1430,
  "ttft_ms": 310,
  "input_tokens": 720,
  "output_tokens": 154,
  "retry_count": 0,
  "estimated_cost_usd": 0.0021
}
~~~

Values—especially timestamps, token counts, and costs—are synthetic. The event illustrates **HTTP 200 accompanied by a business-logic failure**. `trace_id` links the user request across retrieval, model call, parser, and response. When the provider returns a request ID, store it as well for log correlation or support escalations.

**Logging principles:**

- Log **identifiers and outcomes** using a consistent schema; never log prompts, responses, source documents, PII, API keys, or secret tokens by default.
- If storing inputs/outputs is required for evaluation, enforce access controls, sensitive-data scanning, encryption, retention limits, deletion workflows, and explicit opt-in toggles.
- Never place customer IDs or prompt text in metric labels (causes high cardinality and data leaks); keep `trace_id`/`request_id` in access-controlled logs/traces rather than metric tags.
- Synchronize clocks across services, emit UTC timestamps or explicit timezones, and preserve trace propagation across regions if your architecture spans them.

### 5.2. Tracing Spans Across the Inference Chain

Example trace tree with consistent span names:

~~~text
POST /v1/assistant/answer                 1,920 ms
├── validate_request                     12 ms
├── retrieve_documents                  145 ms
│   └── vector_search                   132 ms
├── build_prompt                         8 ms
├── invoke_model                      1,510 ms
│   └── provider_http_call            1,484 ms
└── validate_output                     41 ms  (schema_invalid)
~~~

Attach low-sensitivity attributes to spans such as `release_id`, `model_route`, `model_version`, `prompt_version`, `retrieval_index_version`, `provider_status_code`, and `error_class`. Separate spans for retrieval and provider invocation clarify whether p95 spikes stem from vector search, network, queueing, or model compute.

Java/Micrometer pseudocode for recording gateway latency:

~~~java
// Pseudocode: adapt gateway, context and exception mapping to the real project.
// Record metrics with bounded tag values; request IDs belong in logs/traces.
long started = System.nanoTime();
String outcome = "success";
try {
    ModelResponse response = gateway.generate(request);
    if (!response.schemaValid()) {
        outcome = "invalid_output";
    }
    return response;
} catch (RateLimitedException ex) {
    outcome = "rate_limited";
    throw ex;
} catch (Exception ex) {
    outcome = "provider_or_application_error";
    throw ex;
} finally {
    Timer.builder("ai.inference.duration")
        .tag("model_family", "support-model")
        .tag("outcome", outcome)
        .register(meterRegistry)
        .record(System.nanoTime() - started, TimeUnit.NANOSECONDS);

    // Structured logger context should contain trace_id, release_id,
    // model_version and provider_request_id, but no prompt text.
    log.info("ai inference completed, outcome={}", outcome);
}
~~~

This pseudocode illustrates instrumentation placement in Java/Spring Boot and is not a standalone compilable class. Real code should also emit counters for requests, tokens, and TTFT; record TTFT only when streaming APIs/engines provide it accurately. Keep `latency_ms` definitions consistent across pure model time, gateway time, and end-to-end HTTP time.

### 5.3. Error Taxonomy and Response Actions

| Condition | Typical signal | Recommended action |
| --- | --- | --- |
| Invalid input | HTTP 400 or API validation error | Return clear error; fix client/data contract; do not retry unchanged input |
| Invalid key or missing RAM permission | HTTP 401/403 or permission denied | Inspect secrets, key scope, workspace/role; do not keep retrying |
| Rate/quota limit | HTTP 429 or throttling error | Backoff with jitter, bound retries and concurrency; review quota/spend |
| Backend/provider error | HTTP 5xx or connection reset | Bounded retry if safe, circuit breaker/fallback; check for wider outage |
| Timeout | Network, queue, or model timeout | Enforce deadlines and inspect TTFT; never increase timeouts indefinitely |
| Out of memory / GPU overload | Replica restarts, high VRAM, model load errors | Reduce concurrency, scale, or adjust model settings |
| Schema mismatch in output | HTTP 200 but parser/validator fails | Inspect prompt, model version, schema, and post-processor; apply contract fallback |
| Ungrounded or wrong answer | Poor quality metrics, user feedback, golden test failure | Inspect corpus/index, prompt/model, and sample cases; halt rollout |
| Prompt injection / tool misuse | Policy violation events, denied actions | Isolate input, verify tool authorization; stop canary immediately if severe |

**Retry strategy:** Use exponential backoff with jitter for transient errors such as 429/5xx/connection resets, honoring `Retry-After` if provided; enforce max attempts and an overall deadline. Never retry indefinitely or requeue all errors blindly. For actions with side effects (placing orders, sending emails, writing records), retry only with an idempotency key or duplicate-execution safeguard.

## 6. Alibaba Cloud-Specific Observability Tools

### 6.1. EAS: Metrics, Logs, and Service Versions

In PAI-EAS, the inference service details page provides monitoring charts for QPS, response codes, response time, CPU/memory, GPU resources (when using GPUs), and instance counts by status. Certain LLM dashboards also expose **TTFT, token throughput, waiting/running requests, and end-to-end latency** when running supported engines such as vLLM/SGLang. Do not assume every service exposes token or TTFT metrics; check the dashboard for your active engine.

EAS provides per-instance logs for debugging and integrates with **SLS** for long-term retention, cross-service correlation, and alerting. **ARMS** can provide distributed tracing to diagnose bottlenecks depending on image/instrumentation config. For Java apps calling EAS over HTTP, instrument the application itself rather than relying solely on model-server logs.

EAS monitoring checklist:

- Select the exact region, workspace, service, version, and time range.
- Correlate QPS, 5xx rate, p95/p99 latency, memory/GPU, and replica count; inspect individual instances when one replica misbehaves.
- Check deploy/scale/restart events and container logs on model-load failures.
- Separate canary vs. stable metrics per service; if aggregate dashboards lack a version dimension, emit low-cardinality route/version tags from your application.
- Configure alerts on error rate, latency, resource saturation, and service health; verify notification channels and access permissions.

### 6.2. Model Studio: Model Monitoring, Audit Logs, and Inference Logs

According to Model Studio documentation updated in 2026:

- **Model monitoring** reports call counts, failures, duration, TTFT, and usage metrics scoped by model/workspace. Exact metrics and alert options can vary by model and inference mode.
- **Audit logs** are recorded by default on the platform: they capture call metadata such as request ID, timestamp, model, token usage, latency, status, and error code, **without storing prompts or responses**.
- **Inference logs** additionally capture prompt/response payloads and intermediate steps; they must be **explicitly enabled** and routed to a user-owned SLS Logstore, incurring storage charges. Per docs dated 27/10/2026, this feature is supported only in **China (Beijing)** and **Singapore**; re-verify regional and model support before relying on it.
- **Data delivery** can forward monitoring metrics to CloudMonitor Prometheus and logs to SLS per product policies. Never treat monitoring metrics as official billing data; verify charges on the Expenses and Costs/billing pages.

During an incident, start from application `trace_id` and `provider_request_id` (if available); query audit logs by timestamp, model ID, or request ID; and cross-check against the release manifest and SLS application logs. Do not enable full inference logging just to debug a single bug unless sensitive-data storage is approved and governed.

### 6.3. Division of Observability Responsibilities

| Origin layer | Responsibility | Suggested tools |
| --- | --- | --- |
| Java/web application | Business success rate, validation, retries, user-facing latency, release version, trace | Micrometer/OpenTelemetry, ARMS, structured logs to SLS |
| PAI-EAS | Model-serving resources, instance load, response times, status, deployment version | EAS Monitor/Logs, SLS, ARMS (as configured) |
| Model Studio | Model call metadata, request ID, tokens, TTFT/status, and supported monitoring | Model Monitoring/Audit Logs; inference logs if enabled and eligible |
| Data layer | Corpus/index versions, retrieval latency, source integrity | OSS/DB/vector store logs, team-maintained dataset registry |
| Cloud/FinOps | CPU/GPU, network, quotas, token consumption, spend | CloudMonitor, PAI/Model Studio billing, budgets and cost reports |

## 7. Alerting and Canarying: Advance, Pause, and Rollback Gates

Every deployment needs a **baseline**, **risk bounds**, **observation window**, and **rollback triggers**. Thresholds below are illustrative, not universal production SLOs.

| Decision gate | Signals to watch | Action |
| --- | --- | --- |
| PAI/EAS candidate launched | Health, readiness, model load logs, resource headroom | Do not route traffic until ready |
| Canary 5% traffic | 5xx/429, p95/TTFT, schema errors, cost per success | Hold or halt if error budget is breached |
| Canary ramped 20–50% | Compare stable vs. candidate on matched slices, golden probes, quality review | Advance only with sufficient samples and stable behavior |
| Quality regression | Missing citations, invalid formatting, severe user feedback | Freeze rollout; revert to a known-good bundle |
| Safety incident | PII leak, unauthorized tool action, severe policy breach | Disable offending route immediately and initiate incident response |
| Shared failure | Both stable and candidate return 5xx from shared network/quota issue | Fix shared root cause first; swapping models may not help |

An illustrative trigger for a customer-facing service: 5xx exceeding 2% over 5 minutes with at least 100 requests, p95 rising over 50% above baseline, or `invalid_output_rate` exceeding 1% over a sufficient sample. Calibrate these thresholds against historical variance and impact severity. For quality metrics dependent on delayed labels, do not rely solely on automated thresholds.

### 7.1. Step-by-Step Incident Runbook

**Scenario:** `support-model:7` is receiving 20% of traffic when uncited answers spike and request latency breaches SLO.

1. **Scope:** Record timestamp, release ID, model/service/prompt/index versions, region, impacted users, and exact symptoms. Correlate via request ID/trace ID; determine whether only the candidate or both candidate and stable are affected.
2. **Preserve evidence:** Capture dashboard snapshots for the incident window, save log/trace references, and export manifests plus synthetic/golden test outputs. Avoid pasting sensitive prompts/responses into public tickets.
3. **Stop traffic expansion:** Halt automated promotion and freeze prompt/index changes. In an EAS service group, set candidate weight to 0 and verify stable has enough capacity. For Model Studio, revert the gateway route to the approved model ID.
4. **Roll back the right layer:** If `prompt v12` caused the bug, revert to `prompt v11`; if a new index broke retrieval, restore the previous index alias/snapshot; if the model artifact or runtime failed, revert the EAS service version or redeploy the immutable artifact. If multiple layers changed together, roll back the entire tested release bundle.
5. **Verify:** Test along the actual user path; check HTTP status, schema validity, citations, p95/TTFT, token counts, 5xx rates, quotas, and business error rates. Observe long enough with adequate traffic before closing the incident.
6. **Post-mortem:** Inspect version mismatches, index data, prompts, inference limits, resource saturation, provider outages, and retry behavior. Record action items and add regression tests to prevent recurrence.

When EAS retains multiple versions, you can open **Version Information** and execute **Rollback to this version** targeting a verified revision. If using GitOps/pipelines, also revert the declarative config in source control so the next sync does not redeploy the broken version. **Never delete old artifacts before the rollback window has safely closed.**

### 7.2. When Rollback Alone Is Not Enough

- The model wrote bad state to a DB or a tool triggered real-world actions: inspect and compensate those mutations; rolling back the model does not undo executed side effects.
- The corpus was edited/deleted and the old index is gone: restore the snapshot and rebuild a properly versioned index.
- The provider updated an alias or retired a model: maintain a pre-tested fallback option; do not assume legacy model names remain callable forever.
- Quotas, revoked keys, or network faults affect every version: fix the underlying cause and activate resiliency fallbacks rather than looping rollbacks.
- Errors occur only for one user group or language: alerts and dashboards must slice by relevant cohorts while preserving privacy.

## 8. Security Design and Observability Cost Control

Collecting every prompt and response creates a new repository of sensitive data. Design observability alongside security:

- **Least privilege:** Use scoped RAM roles/credentials for OSS, EAS, SLS, and Model Studio; store API keys in a secret manager rather than configs or logs.
- **Data minimization:** Prefer logging metadata, token usage, timings, error codes, and versions. Enable full inference logs only with an explicit purpose, authorization, access controls, retention, and deletion workflow.
- **Masking and redaction:** Scrub PII, authorization headers, API keys, and confidential documents before writing logs/traces. Check exception messages, tool arguments, stack traces, and fallback payloads too.
- **Cost:** Budget for EAS GPU/replicas, API tokens, dual canary traffic, SLS ingestion/retention, metric cardinality, and trace sampling. Track cost per successful answer rather than merely cost per call.
- **Lifecycle management:** Align log and artifact retention with investigation/rollback windows, along with bucket/object versioning; restrict delete permissions so rollbacks never fail due to premature cleanup.
- **Reliability:** Keep telemetry non-blocking so slow SLS/collectors cannot stall application paths; apply bounded batching/sampling, bounded queues, and drop metrics.

A common temptation is logging all outputs to hunt for hallucinations, which inflates data exposure and storage bills. A safer pattern is logging **aggregated evaluation metrics**, debugging openly against synthetic/golden sets, and retaining only authorized, anonymized production samples with short retention.

## 9. Hands-On Lab: Monitoring Two AI Variants and Practicing Rollback

**Exercise:** Build a demo FAQ service with two model versions or two model API configs, two prompt versions, and a Vietnamese test suite. Implement one of two paths:

- **PAI-EAS:** Register a new model version, deploy the candidate EAS service, configure a service group with traffic weights, and shift back to stable on failure.
- **Model Studio:** Use an application/gateway owning `model_id` and `prompt_version`; configure a 5% candidate route flag, emit application telemetry, and revert to stable via route config.

Whichever path you choose, isolate lab artifacts and logs within an approved workspace/region and shut down billable resources afterward.

### 9.1. Execution Steps

1. Author a release manifest for the stable release covering application, model, prompt, data/index versions, and golden evaluation scores.
2. Prepare 30–50 golden questions plus negative cases: empty input, out-of-scope queries, missing documents, Vietnamese inputs, and malformed JSON triggers.
3. Configure synthetic probes checking status code, schema, citation rules, and end-to-end latency.
4. Deploy the candidate; route 5% canary traffic, then ramp once enough samples arrive. Record `release_id`, `trace_id`, provider request ID, token usage, latency, and error class.
5. Intentionally inject a fault via a prompt version that breaks schema output or simulate a provider timeout. Verify dashboards catch the failure even when HTTP stays 200.
6. Trigger traffic drain/rollback; confirm requests stop reaching the candidate and golden-set pass rates return to acceptable levels.
7. Write a concise incident report with timeline, impacted versions, before/after metrics, and sanitized trace/log evidence.

### 9.2. Acceptance Criteria

| Criterion | Expected evidence |
| --- | --- |
| Version traceability | From a single request ID, trace the exact release, model, prompt, index, and service versions |
| Semantic error detection | Metrics or synthetic probes flag invalid/uncited outputs despite HTTP 200 |
| Performance visibility | p95 latency, error states, and tokens/cost sliced by route/version; TTFT if runtime supports it |
| Safe release | Stable/candidate setup, at least one observed traffic increase, and verified rollback path |
| Successful rollback | Post-rollback requests route to stable, with quality tests and SLOs restored |
| Data safety | Default logs contain no keys, sensitive prompts/responses, or PII; access and retention defined |
| Incident record | Timeline, supporting metrics, root-cause hypothesis, and preventive actions documented |

## 10. Common Design Mistakes to Avoid

1. **Tracking only the model name:** Omitting prompt and index versions makes it impossible to reproduce a broken release.
2. **Tagging artifacts as `latest`:** Artifacts can be silently overwritten, leaving rollbacks without checksum verification.
3. **Treating uptime as quality:** Healthy EAS instances returning broken JSON schemas, uncited RAG answers, or unsafe tool calls are still application failures.
4. **Logging full sensitive payloads:** Turns observability pipelines into data-leak vectors while inflating storage bills.
5. **Combining two models into one metric chart:** Candidate regressions get hidden by stable traffic; slice by route/version using low-cardinality tags.
6. **Thundering-herd retries on 429:** Adds load and cost, prolonging outages; use quota-aware rate limiting, jitter, and deadlines.
7. **Rolling back only one component:** Reverting the model while leaving an incompatible prompt/index/config active.
8. **Never testing rollback:** Assuming a "Rollback" button works when old artifacts or spare capacity no longer exist; run regular drills.
9. **Confusing audit logs with inference logs:** Default audit logs typically exclude full prompts/responses; enabling inference logs requires regional, cost, and access-control review.
10. **Promising deterministic outputs:** Non-deterministic generation or provider backend updates alter phrasing; evaluate against outcome criteria and report confidence bounds.

## 11. Official Reference Documentation

- [Alibaba Cloud PAI – Register and manage models](https://www.alibabacloud.com/help/en/pai/register-and-manage-models): registering models and managing versions in Model Management.
- [Alibaba Cloud PAI – Deploy a model as an online service](https://www.alibabacloud.com/help/en/pai/model-deployment): EAS concepts, model deployment, and resource monitoring.
- [Alibaba Cloud PAI – Manage service groups](https://www.alibabacloud.com/help/en/pai/manage-service-groups): replica/weighted traffic routing for canary rollouts.
- [Alibaba Cloud PAI – Configure scheduled model deployment](https://www.alibabacloud.com/help/en/pai/configure-scheduled-model-deployment): viewing service version history and rolling back to a specific revision.
- [Alibaba Cloud PAI – Service monitoring overview](https://www.alibabacloud.com/help/en/pai/service-monitoring): QPS, response time, resources, LLM metrics, and dashboard limits.
- [Alibaba Cloud PAI – Logging, monitoring, and alerting](https://www.alibabacloud.com/help/en/pai/service-monitoring-and-alerting/): EAS logs, SLS, ARMS, and alerting.
- [Alibaba Cloud Model Studio – Model monitoring](https://www.alibabacloud.com/help/en/model-studio/model-telemetry/): audit/inference logs, monitoring/alerts, data delivery, and regional scope.
- [Alibaba Cloud Model Studio – Error codes](https://www.alibabacloud.com/help/en/model-studio/error-code-start): error identification and request ID investigation.

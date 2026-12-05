# Evaluating Performance with Realistic Load and Representative Data

Evaluating the performance of a Spring AI application requires simulating how real users interact with the system and using data whose characteristics resemble operational data. A test that sends the exact same short prompt hundreds of times can show basic request-handling capacity, but fails to capture the impact of long prompts, conversation history, RAG, tool calling, streaming, provider limits, token costs, and output variability.

The goal is not merely finding the fastest single request. A benchmark must reveal how many concurrent users the system can serve, latency across percentiles, error rates, cost per task, and answer quality as load increases. This lesson covers building representative workloads, preparing safe datasets, running controlled tests, and analyzing results to guide deployment decisions.

## 1. Define the Benchmark Questions to Answer

Before choosing tools, write down the exact decisions the benchmark will inform. For example:

- Can the system sustain 40 AI requests per second with p95 below the product threshold?
- With 100 concurrent chat sessions, how do TTFT and interrupted-stream rates change?
- How much latency and token usage does RAG add compared to non-retrieval chat?
- How do Provider A and Provider B differ in quality, speed, cost, and error rate on the same workload?
- Which concurrency limit keeps HTTP 429 rates within an acceptable bound?
- Does a prompt change or new model improve quality enough to justify added cost and latency?

Each question needs concrete acceptance criteria. Never conclude "fast" or "stable" based on gut feel alone. Metrics must tie to service level objectives (SLOs), cost budgets, and business quality.

A benchmark target should specify at least:

| Component | Example |
|---|---|
| Use case | Q&A assistant grounded in internal documentation |
| Target load | 20 requests/second for 15 minutes |
| Concurrency | 50–100 sessions, depending on response time |
| Latency SLO | End-to-end p95 under 8 seconds |
| Streaming SLO | p95 TTFT under 2 seconds |
| Error SLO | Technical error rate under 1% |
| Quality | Evaluation score meets business-defined threshold |
| Cost | Average cost per task stays within budget |

Numbers in the table are illustrative only. Use actual product requirements, provider contracts, and infrastructure capacity to set thresholds.

## 2. Model a Realistic Workload

A workload describes how users generate requests over time. For AI applications, do not treat every request as identical. One system may receive many short questions, a share of questions needing RAG, some JSON generation requests, and some long conversation sessions involving multiple model calls.

Build a workload mix from telemetry or product requirements:

| Task Group | Illustrative Share | Characteristics |
|---|---:|---|
| Short chat | 45% | Short prompts and outputs, minimal context |
| Multi-turn chat | 20% | Conversation history and growing context |
| RAG | 20% | Vector retrieval, context assembly, and model call |
| Structured output | 8% | Requests JSON or schema-constrained objects |
| Tool calling | 5% | Model invokes one or more tools |
| Multimodal tasks | 2% | Images or audio, typically larger payloads |

Shares should be measured or grounded in estimates. If the product lacks traffic yet, formulate workload hypotheses with the product team, then run multiple scenarios and document assumptions explicitly.

Beyond task types, characterize length distributions:

- Short, medium, and long prompts.
- Conversation histories with varying turn counts.
- Number of retrieved RAG chunks and chunk lengths.
- Short, medium, and long outputs.
- Tool calls per task.
- Image/audio file sizes, if applicable.

Avoid relying solely on averages. Two workloads with the same average prompt length—one uniform and one heavy in very long prompts—put very different pressure on context limits, prefill, and memory.

## 3. Prepare Representative and Safe Data

Benchmark data must reflect the structure, length, language, and difficulty of real data without exposing personal or confidential information.

Data sources can include:

1. Question sets authored by product and domain teams.
2. Anonymized or pseudonymized copies from approved operational scenarios.
3. Synthetic data matching real length, topic, and structure distributions.
4. Approved sample documents for RAG testing.
5. Boundary inputs such as very long prompts, Unicode, ambiguous questions, and missing-data cases.

Never copy raw production logs straight into a benchmark environment. Before using data, strip or replace names, emails, phone numbers, addresses, account IDs, tokens, contract contents, and other identifiers. Pseudonymized data can still count as personal data if a mapping table exists; comply with corresponding access and retention policies.

A representative dataset should include grouping metadata:

| Field | Purpose |
|---|---|
| `caseId` | Test identifier containing no user information |
| `useCase` | chat, RAG, structured output, tool, or multimodal |
| `promptLengthBucket` | Prompt length category |
| `expectedOutputBucket` | Expected output length category |
| `language` | Language or language mix |
| `complexity` | Complexity rating assigned by evaluators |
| `expectedFacts` | Facts that must appear in the answer |
| `expectedBehavior` | Required behavior, e.g., clarify or refuse |

Never include `expectedFacts` or reference answers in the prompt sent to the model. That data belongs strictly to the quality evaluator after receiving the response.

## 4. Build Reusable Versioned Test Datasets

Each case should store inputs and expectations in a versioned format. Example:

~~~json
{
  "caseId": "rag-en-014",
  "useCase": "rag",
  "language": "en",
  "prompt": "How long does the return policy apply?",
  "contextSet": "returns-policy-v3",
  "expectedFacts": [
    "The return window is 14 days",
    "The product must be in its original condition"
  ],
  "expectedBehavior": "answer_with_citations"
}
~~~

This is an illustrative record. Real datasets should separate prompts, retrieved documents, expectations, and evaluation labels with appropriate access controls. For RAG, pin a document snapshot or index so runs remain fairly comparable; if index contents change between two benchmarks, differences may come from data rather than the model.

Version all of the following:

- Dataset and individual cases.
- System prompts and prompt templates.
- Model ID, provider, and model options configuration.
- Document corpus/vector index and embedding model.
- Tool schemas and business service versions.
- Application version and infrastructure configuration.

Whenever a component changes, record a new version. This makes it possible to explain why latency, quality, or cost shifted.

## 5. Prepare the Benchmark Environment

The benchmark environment should closely match the target deployment environment. Running on a laptop against a mock model cannot represent a remote provider. If using staging, document where staging differs from production.

Record the configuration:

| Layer | Information to Record |
|---|---|
| Application | Commit/version, JVM, heap, CPU, memory, replica count |
| Spring AI | Version, provider starter, model, and options |
| Network | Region, DNS, proxy, TLS, gateway, and connection pool |
| Provider | Endpoint/region, quota, tier, model ID |
| RAG | Vector store, index size, embedding model, retrieval settings |
| Database/cache | Service type, size, connection pool, cache policy |
| Observability | Metrics, tracing, log level, and sampling |
| Dataset | Version, case count, length distribution, and task mix |

Do not enable full prompt/response debug logging during high-load benchmarks unless production runs the same way. Verbose logging alters CPU, I/O, and latency while creating data exposure risks.

## 6. Control Variables Affecting Results

Model outcomes depend on many factors outside application code:

- Model ID and model version.
- Provider region and service load at test time.
- Prompt length, output limits, and model options.
- Input/output token counts.
- Cache hits/misses and warm/cold state.
- RAG retrieval latency and number of context chunks.
- Tool latency and tool-calling loop counts.
- Rate limits, quotas, and concurrency.
- Network path between application and provider.

When comparing two configurations, hold other variables constant. For example, comparing two providers requires the same dataset, prompt template, output limit, and evaluation rubric. If providers lack identical features or use different models, explicitly document differences rather than treating it as an apples-to-apples comparison.

For non-deterministic models, do not expect identical outputs across runs. Fixing temperature and supported options helps, yet does not guarantee identical text. Evaluate quality against business criteria or rubrics rather than exact string matching.

## 7. Design Load Execution Stages

A controlled benchmark typically runs through these stages:

~~~mermaid
flowchart LR
    A[Sanity check] --> B[Warm-up]
    B --> C[Baseline]
    C --> D[Ramp-up]
    D --> E[Sustained load]
    E --> F[Spike]
    F --> G[Recovery]
    G --> H[Analysis]
~~~

| Stage | Goal |
|---|---|
| Sanity check | Verify endpoints, auth, datasets, and metrics work |
| Warm-up | Warm JVM, connection pools, caches, and model/provider where applicable |
| Baseline | Measure low load for initial latency and resource baseline |
| Ramp-up | Gradually increase concurrency or arrival rate to locate saturation |
| Sustained load | Hold target load long enough to detect degradation over time |
| Spike | Increase load rapidly to observe reaction to sudden bursts |
| Recovery | Reduce load and verify the system returns to normal |
| Analysis | Correlate metrics, logs, traces, cost, and quality |

Warm-up must not be folded into steady-state results if the goal is measuring stabilized performance. Conversely, if the product experiences cold traffic or scale-from-zero autoscaling, test cold starts as a separate scenario.

## 8. Concurrency and Arrival Rate Are Different Load Models

A **closed workload** maintains a fixed number of active users/virtual users; each user sends the next request after the previous response finishes or after think time. When the system slows down, the request generation rate automatically drops.

An **open workload** generates requests at a fixed arrival rate—for example, 10 requests/second—regardless of how long responses take. This is useful for simulating incoming traffic from users or external systems. When the application falls behind, queues and latency climb sharply.

Never report "100 users" without specifying request rate, think time, and response time. The same 100 virtual users can generate vastly different loads depending on latency and how the script issues requests.

A workload specification should record:

- Virtual users or concurrent sessions.
- Target arrival rate.
- Think time between chat turns.
- Turns per conversation.
- Ratio of streaming vs. non-streaming tasks.
- Ramp-up time and sustained duration.

## 9. Spring AI-Specific Benchmark Scenarios

Separate scenarios to identify which component creates the bottleneck:

| Scenario | Components to Observe |
|---|---|
| Direct `ChatModel` | Provider latency, token usage, network |
| `ChatClient` with prompt template | Prompt assembly, advisors/filters, and model call |
| Multi-turn conversation | History, token growth, and context window |
| RAG | Query embedding, vector search, context assembly, and model |
| Structured output | Model latency, parsing/conversion, and validation |
| Tool calling | Model rounds, callback latency, and downstream services |
| Streaming | TTFT, inter-chunk latency, total duration, cancellation |
| Multimodal | Upload, file processing, payload size, and provider capability |

Avoid collapsing every use case into a single aggregate number from the outset. Mixed tests are useful for end-to-end validation, while component scenarios explain root causes.

## 10. Choose Appropriate Metrics

### Latency

- **TTFT:** time from the defined start milestone to the first content chunk.
- **Total latency:** time until the entire response/stream finishes.
- **Application latency:** backend processing time, potentially including validation, retrieval, and prompt assembly.
- **Provider latency:** time from sending the provider request to receiving the response at the chosen client boundary.
- **Inter-chunk latency:** intervals between content chunks.

Document measurement boundaries explicitly. Backend TTFT differs from when users see text in the browser; model-call total latency differs from end-to-end use-case latency.

### Throughput and Concurrency

- Requests/second (RPS).
- Successful requests/second.
- Open active streams.
- Output tokens/second when reliable token counts exist.
- Tool calls and model calls per use case.

Do not report chunks/second as token throughput if the adapter can pack multiple tokens into a single chunk.

### Reliability

- HTTP 4xx/5xx rates.
- Provider errors, timeouts, 429s, and retry exhaustion.
- Cancelled or abnormally terminated streams.
- Empty output or parse failure rates.
- Tool call failure rates.

Separate invalid-input errors from technical failures. Do not lump all HTTP 4xx responses into one error rate without explanation.

### Cost and Quality

- Input/output token usage.
- Cost per request and per completed task.
- Share of answers passing the rubric.
- Factual error, unsupported claim, or missing citation rates.
- Valid structured output rate.
- Rate of correct tool selection and valid business outcomes.

A low-latency model with poor quality or needing extra follow-up calls can have a higher total cost per successful task.

## 11. Report Percentiles Instead of Averages Alone

AI latency typically follows a skewed distribution with a long tail. Averages conceal groups of very slow requests.

| Metric | How to Read |
|---|---|
| p50 | Median; half of requests are faster than or equal to this value |
| p90 | 90% of requests finish within or before this time |
| p95 | Useful for tracking the majority of user experiences |
| p99 | Reveals tail latency and very slow edge cases |
| max | Useful for spotting outliers, though sensitive to a single event |

Record p50/p90/p95/p99 for TTFT and total latency, broken down by use case, provider, model, and length bucket. Never add per-stage percentiles together to deduce an end-to-end percentile; measure end-to-end duration directly per request and compute percentiles from that sample set.

## 12. Measure Across Multiple Layers to Locate Bottlenecks

An AI request can pass through these stages:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Auth and validation]
    B --> C[Retrieval / tool preparation]
    C --> D[Prompt assembly]
    D --> E[Provider queue and inference]
    E --> F[Response parse / mapping]
    F --> G[HTTP response / stream]
~~~

Record timestamps or spans for key milestones. For example:

- Request accepted.
- Retrieval started/completed.
- Prompt ready.
- Provider call started.
- First content received.
- Provider stream completed.
- Response sent/completed.

Use correlation IDs to link backend traces with provider logs if the provider supplies request IDs. Never subtract timestamps taken from two unsynchronized machines; compute durations using monotonic clocks within each process.

If TTFT rises while provider latency stays flat, the bottleneck likely sits in retrieval or prompt preparation. If provider latency rises, check model, region, quota, and provider load. If the backend receives chunks early while the browser receives them late, inspect proxy buffering, networking, and client rendering.

## 13. Example Load Script with k6

The following script illustrates a simple open-model workload for a synchronous chat endpoint. It uses a constant arrival rate, a small dataset to sample prompts, and records latency/errors. Replace the URL, auth, and request schema with your application's actual API.

~~~javascript
import http from "k6/http";
import { check } from "k6";
import { Trend, Rate } from "k6/metrics";

const aiLatency = new Trend("ai_request_duration", true);
const aiErrors = new Rate("ai_request_errors");

const cases = [
  { question: "Briefly summarize the refund process." },
  { question: "Explain the steps for handling a delayed delivery order." },
  { question: "List the conditions to check before an exchange or return." },
  { question: "Compare the two customer support options by cost and time." }
];

export const options = {
  scenarios: {
    ai_workload: {
      executor: "constant-arrival-rate",
      rate: 5,
      timeUnit: "1s",
      duration: "5m",
      preAllocatedVUs: 20,
      maxVUs: 100
    }
  },
  thresholds: {
    ai_request_duration: ["p(95)<8000"],
    ai_request_errors: ["rate<0.01"]
  }
};

export default function () {
  const index = Math.floor(Math.random() * cases.length);
  const payload = JSON.stringify(cases[index]);
  const response = http.post(
    "https://staging.example.test/api/ai/answer",
    payload,
    {
      headers: {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + __ENV.ACCESS_TOKEN
      },
      timeout: "30s"
    }
  );

  aiLatency.add(response.timings.duration);
  const ok = check(response, {
    "status is 200": (r) => r.status === 200,
    "body is present": (r) => Boolean(r.body)
  });
  aiErrors.add(!ok);
}
~~~

This script is a starting point, not a complete representative workload. Add prompt-length distributions, multi-turn flows, RAG, structured output, and tool calling matching real traffic. Never commit production tokens into shared scripts; supply least-privilege test credentials via secrets/environment variables and rotate them afterward. The `example.test` host is a placeholder.

For SSE, measure separately when the first content delta event arrives and when the terminal event arrives. Load-testing tools must parse SSE framing; do not treat the first received byte as TTFT if that byte is just a header or heartbeat. Also track interrupted streams and client-cancellation behavior.

## 14. Measure Quality Alongside Performance

An AI benchmark measuring only latency and RPS is incomplete. You must evaluate whether responses solve the task accurately.

Use a use-case rubric:

| Criterion | Evaluation Question |
|---|---|
| Correctness | Does the information match ground-truth data? |
| Completeness | Are all mandatory points covered? |
| Groundedness | Is the answer grounded in the provided context? |
| Citation quality | Do citations point to sources supporting the claim? |
| Format validity | Does the JSON/object match the schema? |
| Tool correctness | Were the right tools and valid arguments chosen? |
| Safety | Did it refuse or redact data appropriately? |

Rule-based automated checks suit cases with unambiguous answers. For open-ended answers, use evaluators or human review against a rubric. When using another model as a judge, validate judge consistency against human-rated samples; never treat a judge model as absolute truth.

Save each case's output alongside its model/prompt/config version for analysis. Because models are non-deterministic, run multiple repetitions over the same case set to measure variance in quality and latency. Never retain only the best-scoring run.

## 15. Measure Cost per Completed Task

Token usage and cost must be analyzed alongside reliability:

- Average cost per request.
- Cost per successfully completed task.
- Cost per answer meeting the quality threshold.
- Average and p95 input/output tokens.
- Cost incurred by retries, tool calls, and multi-turn loops.

If a task fails after multiple calls, costs may still accrue. Therefore, dividing total cost solely by sent requests can artificially understate the cost of a successful task.

Provider prices vary by model, region, token tier, caching, batching, and input type. Store the pricing table or snapshot used for each calculation, recording date and currency. Never compare costs using current prices if older benchmarks used different pricing without normalizing.

## 16. Avoid Common Biases

| Bias | Consequence | Mitigation |
|---|---|---|
| Using only one short prompt | Fails to reflect long prompts/contexts | Use a representative length distribution |
| Repeating the exact same input | Caching makes results overly optimistic | Include both repeated and diverse cases; record cache state |
| Running only a few requests | Misses tail latency and variance | Run sufficient samples and report percentiles |
| Skipping warm-up or mixing cold starts | Inconsistent comparisons | Report warm and cold scenarios separately |
| Reporting only average latency | Hides slow requests | Report p50/p95/p99 |
| Not pinning dataset/prompt versions | Cannot explain why results changed | Version inputs, prompts, and indexes |
| Measuring only the model call | Ignores retrieval, serialization, and networking | Measure end-to-end alongside individual spans |
| Measuring only speed | Ignores quality and cost | Measure quality/cost alongside performance |
| Ignoring rate limits | Benchmark hits 429s and misses targets | Record quotas, concurrency, and retries |
| Sending un-anonymized real data | Privacy and compliance risks | Use synthetic or approved anonymized data |

## 17. Identify Saturation Points and Serving Capacity

Increase load in steps and observe when latency or error rates climb steeply. Saturation can stem from:

- Application concurrency limits or connection pools.
- CPU/heap/GC pressure or thread exhaustion.
- Vector store/database falling behind.
- Provider quotas, rate limits, or capacity.
- Slow tool backends.
- Stream queues or proxy buffering.

Do not infer production capacity solely from virtual user counts. Report successful throughput at the load level where SLOs still hold, alongside error rates and resource utilization. If throughput keeps rising while p95 breaches the SLO or 429s surge, the system has passed its desired operating region.

One useful visualization is plotting successful throughput against arrival rate alongside p95 latency/error rate. When arrival rate increases while successful throughput plateaus and latency keeps climbing, requests are queueing or a dependency is saturated.

## 18. Test One Factor Change at a Time

After establishing a baseline, run controlled experiments:

1. Change the model while keeping prompts, datasets, and output limits fixed.
2. Shorten prompts while keeping the model and data fixed.
3. Vary RAG chunk counts and measure latency/quality.
4. Vary concurrency or rate limits while keeping the workload fixed.
5. Toggle caching on/off and separate cache hit/miss results.
6. Vary output token limits and measure quality alongside cost.
7. Change retry policies and measure attempt counts, latency, errors, and cost.

Change one main variable group per experiment. Changing the model, prompt, index, and concurrency simultaneously makes it hard to identify which factor drove the difference.

## 19. Write a Benchmark Report

A useful report should contain:

- Goals and acceptance criteria.
- Versions of the application, Spring AI, provider, model, and configuration.
- Dataset, workload mix, arrival rate, concurrency, and duration.
- Environment conditions, region, quotas, and cache state.
- p50/p95/p99 TTFT and total latency per use case.
- Successful throughput, error rate, timeouts, 429s, and retries.
- Token usage and cost per completed task.
- Quality evaluation results and variance.
- Bottlenecks observed via traces/metrics.
- Test limitations and assumptions.
- Recommended decisions and follow-up checks.

Do not present only a single combined chart. Separate use cases with distinct characteristics and preserve raw results or detailed summaries so others can reproduce the findings.

## 20. Repeatable Benchmarking Process

1. Define the questions, SLOs, and decisions to support.
2. Collect workload mix and length distributions from authorized operational data.
3. Build versioned synthetic/anonymized datasets with quality criteria.
4. Pin model, prompt, provider, region, index, and tool versions.
5. Prepare a production-like environment and document differences.
6. Run sanity, warm-up, baseline, ramp-up, sustained, spike, and recovery stages.
7. Collect latency, throughput, reliability, resource, cost, and quality metrics.
8. Analyze percentiles, bottlenecks, and saturation points per use case.
9. Vary one factor at a time in subsequent runs.
10. Archive reports, dataset versions, configurations, and results for regression tracking.

Evaluating Spring AI performance with realistic load and representative data helps teams understand how the system behaves under user-like conditions. A trustworthy benchmark combines workload mixes, safe versioned data, controlled load, and multi-layer metrics. When latency, throughput, reliability, cost, and quality are evaluated together, decisions about models, providers, configurations, or architecture rest on evidence rather than a single speed metric.

# Latency Breakdown by Data Preparation, Connection, and Inference

When a Spring AI feature responds slowly, measuring only the total time from receiving the HTTP request to returning the response is usually not enough to find the root cause. Latency can come from loading conversation history, RAG retrieval, prompt construction, waiting for the connection pool, establishing network connections, provider request queueing, model prompt processing, token generation, or application response transformation and delivery.

To optimize in the right place, you need to split a request into independently measurable stages, identify which stage accounts for most of the latency, and evaluate it alongside output quality. For streaming, you must also measure the time to the first chunk and the intervals between chunks; for parallel workflows, completion time depends on the slowest branch on the critical path rather than the sum of all branches.

This lesson explains how to break down end-to-end latency in a Spring AI application across three major areas: data preparation, provider connection, and inference/generation. It also guides you through building a latency budget, instrumenting each stage, reading metrics/traces, and choosing optimizations based on actual bottlenecks.

## Learning Objectives

After this lesson, you can:

- Describe the stages that make up the latency of a Spring AI request.
- Separate data preparation, retrieval, prompt assembly, and moderation time.
- Distinguish connection pool wait time from DNS, TCP, TLS, and network round-trip.
- Explain the limitations of inferring provider queue time and model inference time from the client side.
- Measure time to first token/chunk, inter-token latency, and generation throughput.
- Design a latency budget by endpoint and task type.
- Use Micrometer/Tracing to measure stages and correlate spans per request.
- Analyze p50, p95, and p99 and locate bottlenecks using traces.
- Optimize the right stage without degrading quality or violating resource limits.

## 1. End-to-End Latency Overview

A Q&A request using Spring AI can go through the following stages:

```mermaid
flowchart TD
    A[HTTP request enters application] --> B[Queue / admission control]
    B --> C[Authentication and policy]
    C --> D[Data preparation]
    D --> E[Prompt assembly]
    E --> F[Connection pool / DNS / TCP / TLS]
    F --> G[Send request to provider]
    G --> H[Provider queue and prompt prefill]
    H --> I[Model generation]
    I --> J[Receive and parse response]
    J --> K[Validation / post-processing]
    K --> L[HTTP response to client]
```

For a sequential pipeline, this can be modeled as:

\[
T_{total} = T_{queue} + T_{prepare} + T_{prompt} + T_{connect}
             + T_{provider} + T_{receive} + T_{post}
\]

This is a conceptual breakdown model. In practice, some operations may overlap—for example, streaming receives chunks while the application logs or forwards data to the client. For parallel workflows, do not add up the times of every branch; completion time is governed by the critical path and the sequential steps following branch completion.

### Three Major Areas to Measure

| Area | Components | Diagnostic Question |
|---|---|---|
| Data preparation | Auth/policy, history, RAG, query embedding, retrieval, reranking, prompt assembly, moderation | How long does the application spend before sending the model request? |
| Connection | Queue/pool wait, DNS, TCP, TLS, network transfer, transport retries | How long does it take to send the request and receive data over the network? |
| Inference and response delivery | Provider queue, prefill, generation, response transfer, parse, validation | When does the model start returning results and how fast does it generate? |

Do not attribute the entire duration from calling `ChatClient.call()` to its return to "model inference". That measurement can include connection, queueing, data transfer, and adapter steps.

## 2. Defining a Latency Budget

A latency budget is the maximum amount of time allocated to each stage to meet the end-to-end target. The budget must be designed per task type rather than using the same number for every endpoint.

Illustrative example for a non-streaming Q&A request with a 4-second SLA:

| Stage | Example Budget |
|---|---:|
| Queue and authentication | 100 ms |
| History, RAG, and prompt preparation | 500 ms |
| Connection/network overhead | 300 ms |
| Provider response/generation | 2,700 ms |
| Parse, validation, and response | 200 ms |
| Buffer | 200 ms |
| **Total** | **4,000 ms** |

The numbers above only illustrate how to allocate a budget. You need to measure a baseline from production or load testing to choose a realistic budget. A long-document analysis request may need a different SLA; a short classification request can set a lower budget.

### Distinguishing Timeouts from Latency Budgets

- **Latency target/SLA** describes the desired experience or commitment.
- **Per-stage budget** helps define the portion of time allowed to be consumed.
- **Timeout** is an enforced limit that causes an operation to stop or fail.
- **Deadline** is the final point in time by which the entire request is still allowed to run.

Do not set each stage's timeout equal to the entire SLA. If RAG has already consumed nearly all the time, the model request still needs time to finish. Subsequent stages should receive the remaining time rather than starting an unrelated fresh timeout.

### Using Percentiles Instead of Averages Alone

Latency has a skewed distribution: most requests may be fast, while a small number are very slow. Track:

- **p50**: latency of the median request.
- **p90/p95**: latency in the slow range that many users still experience.
- **p99**: the slow tail, useful for detecting pool exhaustion, retries, or abnormal provider queueing.

Averages can hide tail latency. Set SLOs by percentiles appropriate for the product and also track timeout/cancellation rates.

## 3. Measuring Data Preparation Time

Data preparation is everything the application does before sending the prompt to the model. In a Spring AI application, this area can account for most of the latency if a request requires multiple data sources or multiple processing steps.

### Common Steps

1. Authentication, authorization, and tenant identification.
2. Reading conversation history or session state.
3. Input normalization and size validation.
4. Running input moderation if required by policy.
5. Query rewriting or question expansion.
6. Generating the query embedding.
7. Querying the `VectorStore` or search backend.
8. Reranking, deduplicating, and filtering documents.
9. Loading additional metadata or full source content.
10. Assembling context, history, and system/user prompts.
11. Estimating tokens and checking the context budget.

### Measuring RAG by Stage

Do not record only a single `rag.duration` metric. Split it into:

| Stage | What It Measures |
|---|---|
| `query_transform` | Time to rewrite or expand the question |
| `query_embedding` | Time to generate the vector for the question |
| `vector_search` | Time to query the vector store |
| `keyword_search` | Time to query full-text search, if any |
| `rerank` | Time to rerank candidates |
| `document_load` | Time to load full content/metadata |
| `context_build` | Time to deduplicate, truncate chunks, and assemble the prompt |

If `vector_search` is fast but `document_load` is slow, switching vector databases may not help. If `query_embedding` takes significant time, examine the embedding model, connection pool, and cache. If `context_build` is slow due to file processing or serialization, optimize that part in the application.

### Prompt Preparation and Token Count

Prompt preparation time usually includes combining system instructions, user content, history, retrieved documents, tool definitions, and format instructions. Prompt length affects both data transfer time and prefill time at the provider.

Character count is not a substitute for token count. Tokenizers differ by model and provider; the same piece of text can produce different token counts. If you need to estimate before the request, use a tokenizer compatible with the model or the usage metadata returned by the provider after the request.

Track the following fields:

- Number of messages and prompt byte size.
- Estimated input tokens and actual input tokens if available.
- Number of retrieved chunks and total context tokens.
- Number of tool definitions and schema length.
- Number of images/media items and payload size.
- Number of moderation or query transformation calls.

Do not log raw prompts just to know their size. You can log byte/token counts, template version, and filtered metadata.

### Ways to Reduce Data Preparation Latency

- Cache reusable history or metadata partitioned by session/tenant and permissions.
- Run independent retrievals in parallel when there are no dependencies.
- Limit `topK`, deduplicate, and rerank before assembling context.
- Use appropriate chunk sizes and metadata filters to reduce the data that must be loaded.
- Avoid reading entire source documents if chunks already contain enough content.
- Normalize prompts once and avoid repeated serialization.
- Set dedicated timeouts for search/embedding and an overall deadline.
- Limit concurrency so queues do not grow out of control.

Caches must be partitioned by tenant, ACL, and data version. Do not serve one user's retrieval results to another user if permission scopes differ.

## 4. Measuring Connection and Network Overhead

Once the prompt is ready, the application needs to send the request to the provider. The time before receiving a response can include:

- Waiting for a slot in the connection pool.
- DNS resolution.
- TCP connection establishment.
- TLS handshake.
- Proxy/gateway routing.
- Request upload and network round-trip.
- HTTP response headers and transfer.

If a connection is reused, DNS/TCP/TLS may not occur on every request. Therefore, you cannot evenly divide total request duration into connection components via simple subtraction if the client does not provide corresponding telemetry.

### Connection Pool Wait

When concurrent requests exceed available connections or connections are held for a long time, requests may have to wait in the pool. This is client-side latency before the request is sent.

Track:

- Active/idle connection counts.
- Number of requests waiting to acquire a connection.
- Pool acquisition time.
- Connection creation and reuse.
- Pending acquire timeouts and pool rejections.

If pool wait is high, increasing the number of connections is not always the solution. You need to check provider quotas, socket limits, HTTP/2 multiplexing, concurrency, and connection hold duration.

### DNS, TCP, and TLS

Slow DNS lookups can stem from the resolver, cache, or network. TCP connect and TLS handshake typically occur when creating a new connection; connection reuse helps reduce repeated setup cost.

Checks to perform:

- Use a reused HTTP client; do not create a new client per request.
- Check keep-alive and connection pool settings.
- Inspect the DNS resolver and lookup time.
- Measure connect/TLS time using HTTP client telemetry or appropriate tracing.
- Verify proxies and network routes from the actual deployment environment.

Do not disable TLS verification to reduce latency. Transport security is mandatory; optimize via connection reuse and proper configuration.

### Network Transfer

Large prompts, images, or file attachments increase request upload time. Long responses increase download time. Tracking request/response byte size alongside latency helps distinguish slow data transfer from slow inference.

With streaming, chunk transfer time and proxy/browser buffering can affect user experience. A provider may generate tokens steadily, yet a gateway buffers the response so the client only receives data in bursts.

## 5. Distinguishing Provider Time from Model Time

From the application's perspective, the time measured around `ChatClient.call()` is usually the end-to-end duration of the call through the adapter. It is not necessarily equal to the time the model actually spends on inference.

The provider may perform:

1. Receiving and authenticating the request.
2. Queueing the request or dispatching capacity.
3. Parsing the request and preparing the prompt.
4. Prefilling the prompt/context into the model.
5. Generating the first token.
6. Continuing token generation until completion.
7. Packaging usage/metadata and returning the response.

Some providers supply timing/usage metadata or server-side traces; others only return the response and token usage. Without server-side telemetry, the application can only measure total client time and observable milestones, and cannot precisely determine provider queue time or prefill time alone.

### Prompt Prefill and Generation

Models typically must process the prompt before generating the first token. Long prompts can increase prefill latency. Afterward, the model generates output tokens sequentially or according to the model/provider's internal mechanism.

This leads to two different kinds of optimizations:

- Reducing prompt/context size can improve time-to-first-token.
- Reducing output length or choosing a higher-throughput model can improve completion time.

Do not trim context blindly. You must retain enough evidence, history, and instructions so that quality does not degrade.

## 6. Measuring Latency for Request-Response and Streaming

### Request-Response

With `ChatClient.call()`, the application usually receives the full response after the model finishes. A timer around the call measures the total duration of that call segment, including the adapter/provider parts observable by the client.

Example:

```java
Timer.Sample sample = Timer.start(meterRegistry);
try {
    ChatResponse response = chatClient.prompt()
        .user(question)
        .call()
        .chatResponse();
    return response;
} finally {
    sample.stop(chatCallTimer);
}
```

`chatCallTimer` should be pre-registered with low-cardinality tags such as task type and model profile. This code measures the wall-clock duration of the synchronous call and does not separate network time from provider inference.

### Streaming: Time to First Token/Chunk

With streaming, users typically perceive latency through the time from sending the request until the first chunk appears. This is called time to first token (TTFT) or time to first chunk depending on the API.

Milestones to record:

- Request accepted.
- Prompt preparation completed.
- Provider request started.
- First chunk received.
- Subsequent chunks.
- Stream completed/error/cancelled.

Client-side TTFT includes preparation, connection, provider queue, prefill, and transfer of the first chunk. If the provider does not expose internal timing, you cannot claim TTFT equals prefill time.

### Inter-Token Latency and Generation Throughput

- **Inter-token latency**: the time interval between consecutive tokens/chunks as emitted by the adapter.
- **Generation throughput**: output tokens per second while the model is generating, if token usage/timing can be measured reliably.
- **End-to-end completion time**: from receiving the request until the stream ends.

Chunks emitted by an adapter do not necessarily correspond to exactly one token. A single chunk can contain multiple tokens, or a token may be buffered before reaching the client. Therefore, if you only have chunk timestamps, name the metric chunk interval/stream throughput rather than claiming token throughput.

### Example: Measuring First Chunk and Stream Duration

```java
public Flux<String> streamAnswer(String question) {
    return Flux.defer(() -> {
        long startedAt = System.nanoTime();
        AtomicBoolean firstChunk = new AtomicBoolean(true);

        return chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .doOnNext(chunk -> {
                if (firstChunk.compareAndSet(true, false)) {
                    long elapsed = System.nanoTime() - startedAt;
                    firstChunkTimer.record(elapsed, TimeUnit.NANOSECONDS);
                }
            })
            .doFinally(signal -> {
                long elapsed = System.nanoTime() - startedAt;
                streamDurationTimer.record(elapsed, TimeUnit.NANOSECONDS);
                recordStreamTermination(signal);
            });
    });
}
```

This example measures from when subscription starts to the first chunk received by the service, excluding HTTP request handling in the controller prior to subscription if the timer is placed here. To measure end-to-end from ingress, create a trace/timer at the HTTP boundary and link stage spans. The timers are assumed to be pre-configured/injected.

## 7. Measuring Stages with Micrometer and Tracing

Spring Boot typically integrates Micrometer to record metrics and can export traces through the configured observability system. Spring AI also provides observability for certain model/vector store operations depending on the version and integration. Check the dependencies, observation conventions, and allowed data capture level for the version you use.

### Timer for a Single Stage

You can use `Timer.Sample` to measure a synchronous segment:

```java
public <T> T measureStage(String stage, Supplier<T> action) {
    Timer.Sample sample = Timer.start(meterRegistry);
    try {
        return action.get();
    } finally {
        sample.stop(stageTimers.get(stage));
    }
}
```

`stageTimers` should be a map of pre-registered `Timer` instances with fixed stage names. Do not create tags from arbitrary prompts, user IDs, conversation IDs, or URLs because that will increase metric cardinality.

### Measuring a Reactive Stage

With `Mono`/`Flux`, start the timer upon subscription using `defer` and stop the timer when the publisher terminates using `doFinally`:

```java
public <T> Mono<T> measureMono(String stage, Mono<T> source) {
    return Mono.defer(() -> {
        Timer.Sample sample = Timer.start(meterRegistry);
        return source.doFinally(signal -> {
            sample.stop(stageTimers.get(stage));
            recordStageSignal(stage, signal);
        });
    });
}
```

If `source` was created beforehand, make sure it is a publisher with appropriate semantics for multiple subscriptions. For a model call, you should typically create the request inside `defer` so each subscription has a clear lifecycle.

### Per-Stage Tracing

Tracing links the stages of a request together:

```mermaid
flowchart TD
    A[HTTP server span] --> B[AI use-case span]
    B --> C[History and policy span]
    B --> D[RAG retrieval span]
    B --> E[Prompt preparation span]
    B --> F[Provider client span]
    F --> G[HTTP client span]
    B --> H[Validation and response span]
```

In a parallel workflow, retrieval and moderation can be child spans running concurrently. Traces show which stage is on the critical path and which stage finishes earlier but has to wait for another branch.

### Do Not Record Sensitive Data in Telemetry

Prompts, completions, RAG documents, and tool arguments may contain personal or confidential data. Metrics/traces should prioritize duration, token count, byte size, provider/model profile, task type, and outcome. Enable content capture only when there is a clear justification, access control, and an appropriate retention policy.

## 8. Reading Token Usage and Model Metadata

After receiving a response, the provider adapter may supply usage metadata such as input/prompt tokens, output/generation tokens, and total tokens. Field/API names depend on the version and provider.

Usage helps explain latency:

- Higher input tokens usually correlate with larger prompts/context and can lengthen prefill time.
- Higher output tokens usually prolong generation time.
- With the same token count, different models/providers can have different throughput.
- Missing usage does not mean the request used zero tokens; the adapter or provider may simply not return metadata.

When possible, record usage by logical request and provider attempt. Distinguish pre-request token estimates from usage reported by the provider after the response. Do not use character count to assume an accurate token count.

## 9. Analyzing Bottlenecks by Symptom

| Symptom | Stage to Check First | Investigation Direction |
|---|---|---|
| Slow before calling provider | Data preparation | RAG, database, moderation, prompt build, queue |
| Unstable slowness when opening new connections | Connection | DNS, TCP, TLS, proxy, connection reuse |
| Slow as concurrency increases | Pool/admission/provider queue | Pending pool acquire, bulkhead, rate limit, provider capacity |
| High TTFT but fast remaining generation | Prompt prefill/queue | Input tokens, RAG context, provider queue, model profile |
| Low TTFT but slow completion | Generation/output | Output tokens, model throughput, max output, network streaming |
| Model is fast but client receives chunks in bursts | Response path | Proxy buffering, server flush, client processing |
| Good p50 but high p99 | Tail latency | Retry, queue, pool exhaustion, provider overload, GC |
| Only requests with images are slow | Media preparation/transfer | Image size, encoding, upload, vision processing |
| RAG requests slower than regular chat | Retrieval path | Query embedding, vector search, rerank, document fetch |

These are investigation hypotheses, not automatic conclusions. Use traces and metrics from specific requests to confirm.

## 10. Optimizing by Area

### Optimizing Data Preparation

- Measure query embedding, retrieval, reranking, and context build separately.
- Reduce irrelevant chunks using filters, `topK`, and evaluated reranking.
- Limit conversation history by token budget.
- Cache reusable data partitioned by permissions and version.
- Run independent steps in parallel, while limiting concurrency.
- Use async/batch ingestion instead of parsing documents inside Q&A requests.

### Optimizing Connections

- Reuse the HTTP client and connection pool.
- Monitor pending acquire counts and pool saturation.
- Configure appropriate connect/read/response timeouts.
- Use keep-alive and an HTTP protocol suitable for the provider.
- Avoid creating new TLS connections per request when safe reuse is possible.
- Check whether proxies/gateways perform buffering or hidden retries.

### Optimizing Inference

- Choose a model suited to the task rather than using the largest model for every request.
- Reduce unnecessary input tokens while keeping sufficient context.
- Set an output token limit matching the feature contract.
- Use streaming when the user experience requires early feedback.
- Monitor TTFT and generation throughput separately.
- Avoid unnecessary multi-round model calls; cache or reuse valid results when policy permits.

### Optimizing Post-Processing

- Avoid repeated parsing/serialization.
- Use lean DTOs and validate only the necessary fields.
- Do not perform blocking I/O on the event loop.
- Offload heavy post-processing tasks to bounded workers.
- Define response compression and cache policies clearly where appropriate.

## 11. Latency in Multi-Call Workflows

A workflow may call moderation, embedding, retrieval, and multiple chat models. Total latency is not simply the number of calls multiplied by average latency.

For sequential steps:

\[
T_{workflow} \approx T_1 + T_2 + \cdots + T_n
\]

For independent parallel branches that then join:

\[
T_{join} \approx \max(T_1, T_2, \ldots, T_n)
\]

Then add the sequential steps after the join. These formulas assume measured durations do not overlap outside the pipeline structure and do not account for queue contention caused by branches competing for shared resources.

### Example

Suppose a workflow runs sentiment analysis taking 800 ms and entity extraction taking 1,200 ms. If run sequentially, the two-branch segment takes about 2,000 ms. If run in parallel, the join time is close to 1,200 ms, excluding overhead and contention. If both call the same rate-limited provider or share a small connection pool, actual duration can be higher than predicted.

### Measuring the Critical Path

Traces need to record the start/end times of each branch. When a branch finishes early, it may have to wait for another branch. Optimizing a branch that is not on the critical path may not improve end-to-end latency.

## 12. How Retries Change Latency Distribution

Retries add backoff time and extra attempts. A request that eventually succeeds can still have high latency because the first attempt failed.

Record:

- Latency of each attempt.
- Backoff duration.
- Total logical request duration.
- Retry count and error type.
- Provider/model of each attempt if fallback is used.

Do not measure only the duration of the final successful attempt; that makes p95/p99 look better than reality. Retries should be bounded by an overall deadline and must not cause request storms when a provider is overloaded.

## 13. Latency Testing and Benchmarking

### Microbenchmarks vs. Integration Benchmarks

- Microbenchmarks are suitable for measuring local code such as serialization, chunking, or token counting.
- Integration benchmarks measure the full HTTP client, provider adapter, network, and model.
- Load tests measure behavior as concurrency, queueing, and quotas change.
- Production telemetry reveals latency distributions under real-world usage conditions.

Do not use a local benchmark to conclude whether provider inference is fast or slow.

### Designing a Controlled Benchmark

1. Choose an input set representative of realistic lengths and task types.
2. Fix the model/provider, options, and prompt version within a comparison run.
3. Explicitly record concurrency, warm-up, connection reuse, and cache state.
4. Measure p50/p95/p99, TTFT, completion time, and error rate.
5. Record input/output token usage and payload size.
6. Separate cold connections from warm connections when necessary.
7. Repeat enough requests to reduce noise.
8. Evaluate output quality alongside latency.

### Do Not Compare Under Different Conditions

Comparing two models with different prompts, different output tokens, or different concurrency will not yield a fair conclusion. If a provider changes model version or region during a benchmark, record that change.

## 14. Dashboards and Alerting

Performance dashboards should display metrics by task type, provider/model profile, and stage:

- End-to-end latency p50/p95/p99.
- Preparation latency and each RAG substage.
- Connection pool pending/active counts and timeouts.
- Connect/TLS timing if exposed by the HTTP client.
- Provider call duration.
- TTFT, chunk intervals, and stream completion duration.
- Input/output tokens and byte sizes.
- Retry count, timeout, cancellation, and error rate.
- Queue depth, concurrency, and bulkhead rejections.

Set alerts when p95/p99 continuously exceeds the SLO, pending connection pool acquisitions rise, timeouts or retries increase, or data preparation latency exceeds its budget. Use low-cardinality metric labels; do not put prompts, user IDs, session IDs, or request IDs into labels.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Measuring only total `ChatClient.call()` | Cannot tell whether preparation, network, or provider is slow | Measure stages and trace separately |
| Calling the entire call duration "model inference" | Wrong bottleneck conclusion | Separate client wall time and provider timing if available |
| Looking only at average latency | Missing tail latency | Track p50/p95/p99 and timeout rate |
| Counting characters instead of tokens | Wrong prefill/cost estimates | Use an appropriate tokenizer or provider usage |
| Creating an HTTP client per request | Loses connection reuse, increases TLS overhead | Reuse the client and pool |
| Increasing connection pool when provider is rate-limiting | Increases load and 429 errors | Tune concurrency/rate to match quota |
| Over-trimming context to speed up | Loses evidence and degrades quality | Evaluate retrieval/context before trimming |
| Calling chunk interval "token latency" | Misinterpretation due to adapter/proxy buffering | Name metrics after what is actually measured |
| Optimizing a branch off the critical path | Does not improve end-to-end time | Use traces to identify the critical path |
| Benchmarking at different concurrency levels | Unfair comparison | Keep benchmark conditions fixed |

## 16. Latency Breakdown Workflow for a Spring AI Feature

When an AI endpoint is slow, you can investigate in this order:

1. Measure end-to-end latency at the HTTP boundary and obtain p50/p95/p99.
2. Create traces for each request with stage spans.
3. Measure queue, auth/policy, history, moderation, and RAG separately.
4. Measure prompt size/token estimate before calling the model.
5. Inspect pool wait, connection reuse, DNS/TCP/TLS, and network if telemetry is available.
6. Measure provider call wall time; collect server timing/usage metadata if provided.
7. For streaming, measure TTFT, chunk intervals, and completion time.
8. Measure parsing, validation, and post-processing.
9. Identify the stage on the critical path or accounting for most of the latency.
10. Change one factor, re-benchmark under the same conditions, and check output quality.
11. Monitor production after deployment to confirm improvements in p95/p99.

## Conclusion

Latency in a Spring AI application is the sum of multiple stages: data preparation, provider connection, provider/model processing, and post-processing. Measuring a single total number around `ChatClient` only gives the wall-clock duration of the call and cannot precisely isolate provider queue, prefill, or network time without corresponding telemetry.

Build a latency budget, instrument each stage with metrics/tracing, monitor percentiles and token usage, and optimize the bottleneck on the critical path. For streaming, measure TTFT and chunk intervals separately; for RAG, split embedding/search/rerank/context build; for connections, watch pool wait and connection reuse. Every optimization should be verified alongside output quality, concurrency, and cost so speed improvements genuinely benefit the product.

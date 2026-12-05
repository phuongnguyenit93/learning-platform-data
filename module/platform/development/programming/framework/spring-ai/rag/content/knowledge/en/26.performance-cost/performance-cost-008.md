# Trade-Offs Between Local Models and Remote Services

When building Retrieval-Augmented Generation (RAG) with Spring AI, development teams must decide which models run on organization-controlled infrastructure and which are called through external provider services. A local model may run on GPU servers, workstations, or a private Kubernetes cluster. A remote model service is accessed over an API and is typically billed by token, request, or usage tier.

Each option brings different trade-offs across cost, latency, throughput, quality, data control, and operational effort. No single option fits every pipeline. An application might run local embeddings with a remote chat model, or route routine tasks to a local model while escalating complex requests to a remote service when data policies allow.

In the **SPRING_AI_RAG** module, this decision must be evaluated across the entire lifecycle: document ingestion, embedding, retrieval, reranking, answer generation, observability, and maintenance. The price of a single model call is only one fraction of the total cost of delivering an accurate, evidence-backed answer within target response times.

## Two Deployment Approaches

### Local Models

A local model is deployed within infrastructure that the organization manages directly or leases privately. The application calls an internal endpoint—such as an inference server running on a GPU host or a model-serving cluster. Depending on the setup, the endpoint may expose an OpenAI-compatible API or a custom protocol.

The development team controls model versions, hardware, upgrade schedules, serving settings, networking, and data retention policies. In exchange, the team takes on GPU provisioning, VRAM monitoring, runtime upgrades, capacity scaling, high availability, and incident response.

### Remote Model Services

A remote service exposes models through a managed API. The provider handles most inference infrastructure, runtime updates, and capacity scaling. The application generally only configures credentials, model IDs, endpoints, timeouts, and quotas.

Development teams gain access to large or specialized models without purchasing GPUs. In exchange, requests depend on external networks and services; costs generally scale with usage; and teams must evaluate data terms, processing regions, retention, rate limits, and model version changes.

### High-Level Comparison

| Criterion | Local model | Remote service |
|---|---|---|
| Cost | Hardware, GPU/cloud instances, power, storage, operations, and depreciation | Tokens, requests, model tier, embeddings, storage, or service fees |
| Latency | Can be low on the same network with spare capacity; spikes sharply when GPUs queue | Adds network latency; inference speed and capacity managed by provider |
| Throughput | Bounded by GPUs, VRAM, batching, and replica count | Scales elastically within quotas, rate limits, and provider capacity |
| Quality | Depends on downloaded model, quantization, and serving setup | Access to larger or specialized models |
| Data | Content can stay inside internal infrastructure if the whole path is controlled | Content is sent to the provider per contract and service configuration |
| Control | Full control over versions and upgrade cadence | Subject to provider model versions, deprecations, and policies |
| Operations | Requires a team managing GPUs, runtimes, scaling, and availability | Minimal inference ops; still manage APIs, quotas, credentials, and fallbacks |
| Predictability | Fixed costs are easy to budget, though capacity and utilization vary | Usage-based cost; unit rates are clear, yet bills depend on traffic |

These characteristics describe general tendencies, not guarantees. An overloaded local cluster can be slower than a remote API; a remote service can hit quota limits or regional outages. Measure against your real workload.

## Comparing Total Cost

### Remote Service Cost

If a provider bills per million tokens, chat cost over a period can be estimated as:

\[
C_{\text{remote-chat}} =
\frac{N \times
(T_{\text{in}}P_{\text{in}} + T_{\text{out}}P_{\text{out}})}
{10^6}
\]

Where:

- \(N\): number of requests in the period.
- \(T_{\text{in}}\): average input tokens per request.
- \(T_{\text{out}}\): average output tokens per request.
- \(P_{\text{in}}\), \(P_{\text{out}}\): price per million input and output tokens.

Total remote cost can also include embeddings, reranking, tool APIs, storage fees, network egress, minimum request charges, batch fees, or higher model tiers. Separately account for retries, billable failed requests, and extra calls triggered by query rewriting or agent loops.

### Local Model Cost

Local costs do not drop to zero after purchasing a GPU. A general model is:

\[
C_{\text{local}} =
C_{\text{hardware-amortized}} +
C_{\text{compute}} +
C_{\text{power}} +
C_{\text{storage-network}} +
C_{\text{operations}} +
C_{\text{software}}
\]

Where:

- **Hardware amortized:** server/GPU depreciation over its expected useful life.
- **Compute:** GPU instances, CPUs, RAM, and cloud fees if leasing infrastructure.
- **Power:** electricity, cooling, and proportional facility overhead.
- **Storage/network:** model weights, vector indexes, snapshots, backups, and data transfer.
- **Operations:** engineering time, on-call rotation, upgrades, security, and troubleshooting.
- **Software:** licenses, support contracts, or commercial serving software.

If renting GPUs hourly, include idle time and standby capacity. If buying GPUs, factor in depreciation periods, actual utilization, and the risk of hardware becoming underpowered as models or workloads grow.

### Break-Even Point

You can estimate the break-even request count when remote cost scales linearly and local hosting carries fixed costs:

\[
N_{\text{break-even}} =
\frac{C_{\text{local-fixed}}}
{C_{\text{remote-per-request}} -
C_{\text{local-variable-per-request}}}
\]

This formula only makes sense when the denominator is positive. If local variable cost per request already exceeds remote cost, higher traffic will not make local cheaper. In practice, remote unit rates may drop with volume tiers or batch discounts; local costs also shift with GPU count, batching, and utilization. Use the formula for directional guidance, then validate with measured workloads.

### Hypothetical Calculation Example

Suppose an application handles 2 million requests per month. Each request averages 2,000 input tokens and 500 output tokens. Given hypothetical pricing of 2 USD per million input tokens and 8 USD per million output tokens:

\[
C_{\text{remote-chat}} =
2{,}000{,}000 \times
\frac{2{,}000 \times 2 + 500 \times 8}{1{,}000{,}000}
= 16{,}000\text{ USD}
\]

This is purely an illustrative calculation with hypothetical pricing, excluding embeddings, reranking, caching, batch discounts, retries, and other fees. A local cluster may have high fixed costs and lower marginal costs; conversely, running at only a few percent utilization makes cost per request very high.

Never compare options by raw token price alone. Calculate **cost per successful answer**:

\[
\text{Cost per successful answer} =
\frac{\text{Total inference and operations cost}}
{\text{Number of answers meeting quality criteria}}
\]

A cheap model that needs frequent retries, longer context, or produces wrong answers can cost more than a higher-priced model that gets the task right on the first try.

## Latency, Throughput, and Hardware Capacity

### Latency Breakdown

End-to-end latency of a RAG request can include:

\[
L_{\text{total}} =
L_{\text{network}} +
L_{\text{queue}} +
L_{\text{embedding}} +
L_{\text{retrieval}} +
L_{\text{rerank}} +
L_{\text{generation}} +
L_{\text{postprocess}}
\]

Local models shrink or eliminate external network hops to providers, yet still incur queuing and inference time. When GPUs are busy handling concurrent requests, wait time can exceed inference time. Remote models add network latency, while providers leverage large-scale hardware and batching.

Measure at least:

- Time to first token (TTFT).
- Full response completion time.
- Output generation rate in tokens per second.
- p50, p95, and p99 latency.
- Queue time and concurrent request count.
- Timeouts, rate limits, retries, and error rates.

Average latency masks the experience of slow requests. For interactive applications, p95 and TTFT usually matter far more than a single mean figure.

### Factors Affecting Local Inference

| Factor | Impact |
|---|---|
| Model size and precision | Larger models need more VRAM; quantization reduces memory at potential quality cost |
| Context length | KV cache grows with context length and concurrent sequences |
| Batch size | Batching raises throughput but can add accumulation wait time and per-request latency |
| Concurrency | Simultaneous requests compete for VRAM and scheduler capacity |
| GPU memory bandwidth | Governs weight streaming and token generation speed |
| Replica count | Adds capacity and redundancy while increasing cost |
| CPU/RAM and storage | Affects model loading, preprocessing, routing, and offloading scenarios |

Do not size GPUs solely by model parameter count. Calculate actual VRAM needed for weights, KV caches, runtime overhead, and target concurrency. Benchmark with context lengths and output lengths close to production traffic.

### Throughput and Queuing

When local serving receives more traffic than it can process, queues build and p95 latency spikes rapidly. You can cap concurrency, enforce bounded queues, fail fast, or route eligible requests to an alternate endpoint.

Batching can increase tokens processed per second, yet must be balanced against batch accumulation delay. An interactive streaming chat app prioritizing TTFT will use smaller batches than an offline document processing pipeline. Never reuse the same configuration across batch embeddings and interactive generation when their workloads differ.

## Model Quality and Impact on RAG

### Chat Model Quality

Smaller local models may struggle more with multi-step reasoning, strict formatting, specialized Vietnamese terminology, or ambiguous questions. Larger remote models can improve quality on complex tasks, yet will still produce ungrounded answers if retrieval fails.

Evaluate models using the same query set and context:

- Answer correctness and completeness.
- Faithfulness/groundedness relative to retrieved documents.
- Rate of accurate source and passage citations.
- Ability to abstain when evidence is missing.
- JSON/schema adherence or tool-calling reliability if required.
- Vietnamese language quality, domain terminology, and identifier preservation.

Separate retrieval errors from generation errors. When comparing chat models, hold corpus, embeddings, chunking, queries, `topK`, and context constant. When comparing embedding models, hold query set, gold labels, and retrieval methods constant. Changing multiple layers at once makes it impossible to attribute differences.

### Embedding Model Quality

Local and remote embeddings can differ in dimensions, vector distributions, and semantic quality. Never mix vectors produced by two different embedding models inside the same index unless the backend supports a verified compatibility mechanism.

When switching embedding models:

1. Create a new index or collection.
2. Re-embed the entire corpus with the same model and preprocessing.
3. Run retrieval evaluation on a labeled query set.
4. Compare Recall@K, MRR, nDCG, latency, and cost.
5. Shift traffic only after verifying quality and rollback readiness.

You can pair local embeddings with a remote chat model, or vice versa. Note that if a remote embedding provider receives raw text, running a local chat model does not make the pipeline local-only. Map every model call before making data residency claims.

## Security and Data Control

### Local Does Not Automatically Mean Secure

Models hosted on a private network can still leak data through logs, traces, caches, backups, shell access, model-serving dashboards, or unauthenticated endpoints. Local infrastructure requires:

- Authentication and authorization between the application and inference endpoints.
- Network policies, TLS, and secret management.
- Access controls over prompts, outputs, model weights, and logs.
- Retention policies for requests/responses and crash dumps.
- Host/GPU access controls, container image integrity, and supply-chain security.
- Patching runtimes, model artifacts, and dependencies.
- Anomaly monitoring and auditing.

When using cloud GPUs or managed private endpoints, inspect trust boundaries and whether third-party operators can access the underlying infrastructure.

### Remote Does Not Automatically Mean Unsuitable

Remote providers may offer contractual commitments, encryption, regional processing, retention controls, and opt-outs from training on customer data. Inspect the actual terms for the exact service, model endpoint, and account tier you use—never assume based on vendor name alone.

Before sending data externally, establish:

- Which data classifications are permitted outbound.
- Which providers, models, and regions are approved.
- How long requests and responses are retained.
- Whether data is used to improve models.
- Who can access payloads and metadata.
- Deletion mechanisms, audits, incident response, and subprocessor handling.

Outbound data controls, redaction, and ACLs still apply to remote services. If a document is readable internally but barred from external providers, retrieval must filter or sanitize it before inserting it into model context.

## Operations and Reliability

### Responsibilities When Self-Hosting Local Models

Teams must manage the full model lifecycle:

- Downloading, verifying checksums, and storing model artifacts.
- Managing versions, tokenizers, quantization, and serving configs.
- Monitoring GPU utilization, VRAM, queues, throughput, and runtime errors.
- Scaling replicas, health checks, rolling updates, and rollbacks.
- Capacity planning for peak load and hardware failure redundancy.
- Verifying compatibility across drivers, CUDA/runtimes, containers, and frameworks.
- Re-evaluating models after every upgrade.

If inference is business-critical, factor in on-call staffing and recovery times. A single GPU without redundancy creates a single point of failure.

### Responsibilities When Using Remote Services

Applications still remain responsible for:

- API credentials, rotation, and least-privilege access.
- Timeouts, backed-off retries, and retry caps.
- Rate limits, quotas, and billing alerts.
- Provider outages, regional outages, and model deprecations.
- Version pinning or re-evaluation when providers update models.
- Circuit breakers and data-policy-compliant fallbacks.

Retries require idempotency and explicit limits. If an answer generation request times out client-side while the provider finishes processing it, retrying adds extra billing. For streaming, handle mid-stream disconnects after partial output has already been sent.

## Hybrid Strategy: Choosing Models by Task and Data

A hybrid architecture combines local and remote models by purpose. For example:

| Task | Potentially suitable choice | Conditions |
|---|---|---|
| Embedding sensitive internal documents | Local embedding | Model meets Recall and capacity targets |
| High-volume public document embedding | Local or remote embedding | Compare re-indexing cost, throughput, and quality |
| Intent classification or simple rewriting | Small local model | Meets quality and latency thresholds |
| Routine questions with clear context | Local chat model | Meets groundedness and answer quality criteria |
| Complex questions needing stronger reasoning | Stronger remote model | Policy allows sending sanitized context |
| Data barred from leaving internal boundaries | Approved local endpoint or non-LLM handling | ACLs and local infra match data classification |

Never route solely on keywords inside the prompt. The router must evaluate identity, tenant, data classification, purpose, complexity, quotas, and model capabilities. An LLM must never decide on its own to bypass policies or pick an unapproved provider.

### Routing Flow

~~~mermaid
flowchart TD
    A["RAG request"] --> B["Authenticate and classify data"]
    B --> C{"Provider policy"}
    C -->|"Data must not go outbound"| L["Approved local model"]
    C -->|"Outbound permitted"| D{"Complexity and SLA"}
    D -->|"Routine task"| L
    D -->|"Stronger model needed"| R["Remote model"]
    L --> E["Check quality and status"]
    R --> E
    E --> F["Record metrics, omit raw prompt"]
    F --> G["Return answer and citations"]
~~~

### Safe Fallbacks

Fallback from local to remote is permitted only when policy allows the remote provider to receive the full sanitized payload. Never forward raw prompts, history, or retrieved documents automatically when a local endpoint fails. Conversely, fallback from remote to local must confirm the local model supports the task's context size, output format, and SLA.

Distinguish:

- **Availability fallback:** primary endpoint errors or times out.
- **Quality escalation:** local output fails criteria and needs a stronger model.
- **Policy routing:** data may only be processed by a designated provider group.

Quality escalation can add an extra model call, raising latency and cost. Cap escalation counts to avoid uncontrolled loops of models calling other models.

## Organizing Multiple Models in Spring AI

Spring AI provides abstractions for chat and embeddings so business logic depends on framework interfaces rather than a single vendor. When running multiple models, place each configuration behind a clearly named adapter and centralize model selection in an application service or router.

### Separating ChatClient per Model

Conceptual configuration with two `ChatModel` beans configured via their respective provider starters:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatClientConfiguration {

    @Bean
    ChatClient localChatClient(
            @Qualifier("localChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }

    @Bean
    ChatClient remoteChatClient(
            @Qualifier("remoteChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }
}
~~~

`localChatModel` and `remoteChatModel` are application-defined bean names. How provider beans are created and configured depends on the starter and Spring AI version; avoid having two beans of the same type without disambiguation. Use `@Qualifier`, profiles, or environment-specific configurations.

Endpoint selection gateway example:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;

public enum ModelRoute {
    LOCAL,
    REMOTE
}

public record ModelTask(
        String prompt,
        String purpose,
        String dataClassification
) {}

public interface ModelRouter {
    ModelRoute route(ModelTask task);
}

public class RoutedChatService {

    private final ChatClient localChatClient;
    private final ChatClient remoteChatClient;
    private final ModelRouter router;

    public RoutedChatService(
            @Qualifier("localChatClient") ChatClient localChatClient,
            @Qualifier("remoteChatClient") ChatClient remoteChatClient,
            ModelRouter router) {
        this.localChatClient = localChatClient;
        this.remoteChatClient = remoteChatClient;
        this.router = router;
    }

    public String answer(ModelTask task) {
        ChatClient selected = switch (router.route(task)) {
            case LOCAL -> localChatClient;
            case REMOTE -> remoteChatClient;
        };

        return selected.prompt()
                .user(task.prompt())
                .call()
                .content();
    }
}
~~~

This minimal example illustrates the routing seam. In production, the router must receive policy decisions from a trusted component, verify approved providers for the data classification, apply outbound sanitization before remote calls, and log the routing reason. Never let `ModelRouter` infer outbound permissions solely from question text.

### Separating Embedding Models from Chat Models

Chat and embeddings have distinct workloads, quality criteria, and costs. Configure their endpoints independently:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;

@Bean
EmbeddingModel selectedEmbeddingModel(
        @Qualifier("localEmbeddingModel") EmbeddingModel localModel) {
    return localModel;
}
~~~

This example picks local embeddings for a sensitive corpus. When supporting multiple embedding models, inject by `@Qualifier` at the service layer or create explicit adapters per index. Each index must track its embedding model, dimensions, and preprocessing version to prevent querying with incompatible vectors.

Never swap the embedding model backing a live index simply by changing an endpoint property. Create a new index, re-embed, and evaluate before shifting traffic.

### Environment-Specific Configuration

Keep provider configuration in config files or a secret manager and separate profiles:

~~~yaml
app:
  models:
    local:
      base-url: LOCAL_MODEL_BASE_URL
      chat-model: LOCAL_CHAT_MODEL
      embedding-model: LOCAL_EMBEDDING_MODEL
    remote:
      base-url: REMOTE_MODEL_BASE_URL
      chat-model: REMOTE_CHAT_MODEL
      embedding-model: REMOTE_EMBEDDING_MODEL
~~~

This is an application-defined configuration namespace, not a standard Spring AI property schema. Inject illustrative placeholders from environment variables or a secret manager; never commit API keys to YAML or source control, and avoid printing credentials in logs.

## Benchmarking to Inform the Decision

Comparing local and remote models requires identical workloads and metrics. Never base architectural choices on a single demo prompt or one tokens/second figure.

### Preparing the Workload

Build a representative test suite:

- Question breakdown by language and query category.
- Mix of short/long questions, small/large contexts, and short/long outputs.
- Mix of synthetic PII or restricted-data queries.
- Realistic concurrency levels and burst traffic.
- Mix of queries requiring tools, multi-hop reasoning, or citations.
- Mix of unanswerable queries lacking sufficient evidence.

Hold query set, corpus snapshot, chunking, `topK`, prompts, retrieval, and generation settings constant when comparing chat models. Run retrieval evaluations separately for embedding models.

### Metrics to Collect

| Group | Metrics |
|---|---|
| Quality | Correctness, groundedness, citation accuracy, refusal accuracy, format compliance |
| Latency | TTFT, end-to-end p50/p95/p99, queue time |
| Capacity | Tokens/s, requests/s, concurrency, batch size |
| Reliability | Error rate, timeouts, retries, rate limits, availability |
| Cost | Cost/request, cost/successful answer, GPU-hours, token cost, operations cost |
| Local resources | GPU utilization, VRAM, CPU, RAM, power, disk |
| Data | Outbound call count, data classification, sanitize/block counts, provider route |

### Benchmarking Procedure

1. Pin model versions, runtimes, tokenizers, quantization, and provider configs.
2. Warm up models and measure cold starts separately.
3. Sweep concurrency levels from low load up to expected peak.
4. Record latency distributions, throughput, resource usage, and error rates.
5. Run quality evaluations on the exact same test set.
6. Compute cost per successful answer.
7. Inject provider failures, network drops, quota hits, and fallbacks.
8. Inspect payloads and logs to confirm data policy compliance.
9. Run soak tests long enough to catch memory leaks, queue buildup, and performance drift.
10. Archive results alongside model/config revisions for repeatability.

Do not benchmark an idle local GPU against a quota-throttled remote endpoint, or vice versa. Use reproducible load conditions; when remote provider load cannot be controlled, document measurement limitations explicitly.

## Situational Selection Matrix

| Scenario | Approach to test first | Conditions to verify |
|---|---|---|
| Low traffic, no GPU ops team | Remote service | Projected cost, data terms, and quotas |
| High, steady traffic with GPU capacity | Local model | Utilization, break-even, availability, and quality |
| Data cannot leave internal perimeter | Local or approved private endpoint | Entire path including embeddings, logs, backups, and monitoring |
| Many complex queries, quality is top priority | Strong remote model or hybrid escalation | Incremental quality gain vs. cost and latency |
| Highly bursty or variable workload | Remote or hybrid | Quotas, burst limits, queuing, and fallbacks |
| Large corpus with periodic re-embedding | Local or batch remote | Total re-embedding cost and completion time |
| Team lacks GPU operations experience | Remote service | Readiness to manage credentials, quotas, and vendor risk |

Use this matrix to choose candidate setups for testing. Base the final decision on benchmarks, data classification, SLAs, and real budgets.

## Migration Roadmap and Risk Controls

You do not need to migrate the entire system at once. Roll out incrementally:

1. **Inventory:** list chat, embedding, rerank, rewrite, judge models, and active providers.
2. **Abstract:** introduce model gateways and configs decoupled from business logic.
3. **Baseline:** capture current quality, latency, throughput, cost, and error rates.
4. **Local trials:** test on representative queries and non-sensitive data first.
5. **Shadow traffic:** run local in parallel on authorized copies without affecting user responses.
6. **Canary:** shift a policy-compliant traffic slice while watching quality and SLAs.
7. **Scale up:** expand traffic only when quality, latency, and error thresholds hold.
8. **Rollback:** keep old configurations and indexes long enough to revert safely.

When migrating embedding models, maintain a separate index version and re-embedding plan. When migrating chat models, check prompts, output schemas, tool calling, citations, and refusal behavior. Moving remote to local requires checking peak capacity; moving local to remote requires checking data policies, credentials, quotas, and billing.

## Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Comparing token prices alone | Ignores GPUs, ops, retries, and quality | Calculate TCO and cost per successful answer |
| Treating local inference as free after buying GPUs | Low utilization yields high unit cost | Account for depreciation, power, redundancy, and ops labor |
| Relying on average latency | Hides tail latency and queuing | Track p95/p99, TTFT, and queue time |
| Benchmarking at a single concurrency | Unknown peak capacity | Sweep load levels and run soak tests |
| Swapping embedding models on an old index | Incompatible vectors, degraded retrieval | Re-embed into a new index version and evaluate |
| Using local chat with unvetted remote embeddings | Data still leaves internal boundaries | Inventory every model call |
| Falling back to remote on local error without policy checks | May leak restricted data externally | Check policy and sanitize before fallback |
| Routing models solely from prompt text | Bypasses permissions, tenant, and data classification | Route via server-side policy |
| Failing to pin model versions | Unexplained quality drift | Record revisions, runtimes, tokenizers, and configs |
| Skipping quality checks after quantization | Saves VRAM while degrading answers | Rerun retrieval and generation evaluations |

## Decision Checklist

- Quantified workload, request volume, token distributions, and concurrency.
- Calculated remote costs covering chat, embeddings, reranking, retries, and auxiliary calls.
- Calculated local TCO covering GPUs, power, storage, network, depreciation, and ops labor.
- Evaluated break-even by utilization and cost per successful answer.
- Benchmarked TTFT, p95/p99, throughput, queuing, and error rates.
- Evaluated correctness, groundedness, citations, refusals, and Vietnamese quality.
- Classified data and mapped approved providers/regions per classification.
- Audited all outbound paths, not only chat completions.
- Pinned model versions, embedding dimensions, quantization, and runtimes.
- Separated embedding evaluations from chat generation evaluations.
- Designed hybrid routing and fallbacks governed by server-side policies.
- Prepared quotas, capacity, health checks, rollback plans, and billing alerts.
- Executed canary/soak tests and monitored metrics after traffic shifts.

Choosing between local models and remote services is a system-wide decision spanning total cost, quality, latency, data governance, and operational maturity across the entire RAG pipeline. When teams measure real workloads, compute cost per successful answer, evaluate chat and embeddings independently, govern every outbound path, and route through policy-aware gateways, Spring AI makes it practical to combine local and remote models per task while preserving control and scalability.

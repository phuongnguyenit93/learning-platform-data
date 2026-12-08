# Selecting Inference Endpoints and Scaling Strategies

## 1. Context and Learning Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud across VPC, ECS, OSS, databases, containers, monitoring, security, and cost control. The **AI and Machine Learning** chapter adds the inference layer: Java/Spring Boot applications send inputs to deployed models and receive classifications, predictions, embeddings, computer vision outputs, or generated content.

A customer support team on ACK wants to integrate a large language model (LLM); another team needs to run a trained fraud-detection model; the sales platform also wants to generate bulk embeddings overnight. If all three teams pick the same endpoint type and autoscaling policy, they risk high `429` rates, expensive idle GPUs, cold-start timeouts, or violating data security requirements.

This lesson answers three questions:

1. **Where is the model served?** Managed model APIs from Alibaba Cloud, custom models on PAI-EAS, or self-operated serving on ACK/ECS?
2. **How do clients reach the endpoint?** Geographic region, public vs. VPC access, shared vs. dedicated gateways, security, protocols, and endpoint lifecycle.
3. **How does capacity adapt to load?** Managed service quotas, fixed replicas, horizontal autoscaling, scheduled scaling, async processing, or scale-to-zero.

After this lesson, learners can design endpoints and scaling policies backed by **empirical load evidence**, estimate initial replica counts, write safe Java clients, measure `p95/p99`, `TTFT`, throughput, error rates, and costs, and articulate the trade-offs.

Services, billing options, and endpoints vary by **region, edition, time, and account quota**. Every URL, threshold, and model name in these examples must be verified in the console of your target deployment region.

## 2. What Is an Inference Endpoint?

An **inference endpoint** is the network address and API contract through which a client sends inputs to a model-serving service. An endpoint typically comprises:

- **Access URL:** domain or IP, HTTP/gRPC protocol, port, and path; a base URL may require appending an operation path.
- **Model/deployment:** model ID, version, input/output capabilities, context size, or service-defined schema.
- **Authentication/authorization:** API keys, service tokens, RAM/workspace permissions, private network policies, and TLS.
- **Routing:** gateways, load balancers, multiple replicas, resource groups/zones, canary, or traffic splitting.
- **SLOs and quotas:** latency, throughput, concurrent requests, RPM/TPM, GPU/CPU, queues, and timeout/error rates.
- **Lifecycle:** deployment, warming/model loading, readiness, updates, autoscaling, failover, and decommissioning.

Never conflate **endpoint**, **model**, and **replica**. One base URL can serve multiple models; one model can have multiple deployments; one deployment can span many replicas. If scaling up Java client replicas still hits API rate limits on a managed service, adding more Java Pods is not the bottleneck.

### 2.1. Synchronous, Streaming, and Asynchronous Invocation

| Call pattern | What the client waits for | Best fit | Risks to manage |
| --- | --- | --- | --- |
| **Synchronous HTTP** | Full response before completing request | Short classification, price prediction, small embeddings | Request timeouts; queueing delays under bursts. |
| **Streaming HTTP/SSE or gRPC streaming** | Incremental output chunks as generated | Chat, interactive LLMs, real-time audio/video | Long-lived connections; proxy timeouts, cancellation, backpressure. |
| **Asynchronous queue/job** | Job ID returned; poll or push results later | Bulk OCR, batch embeddings, image generation, ETL | Queueing, retries, duplicates, TTLs, sensitive results/metadata. |
| **Batch inference** | Scheduled completion of a dataset | High volume, low latency sensitivity | Completion deadline, storage, and operational cost. |

For streaming LLMs, **time to first token (TTFT)** and **time per output token (TPOT)** matter more than a single raw HTTP duration. Users perceive responsiveness when the first token arrives quickly, even if full generation takes several seconds.

## 3. Choosing Where to Deploy Models

Alibaba Cloud offers multiple serving models; pick based on **control needs**, **data policies**, and **operational capacity**.

| Option | Who operates the model server? | When to choose | Scaling and billing |
| --- | --- | --- | --- |
| **Alibaba Cloud Model Studio** (managed model APIs) | Provider manages infra/models; app calls API by model ID | Chat/Qwen, embeddings, or catalog models; fast integration without managing GPUs | Service-managed RPM/TPM quotas; typically billed per token/task per model policy. You do not scale provider backend replicas directly. |
| **Platform for AI (PAI) – Elastic Algorithm Service (EAS)** | Team picks model/image, CPU/GPU specs, and settings; EAS manages deployment/scheduling | Custom-trained or specialized models, custom online SLOs, tuning vLLM/SGLang/serving stacks | Fixed or autoscaled replicas; pay-as-you-go/subscription/dedicated resources; gateway and storage may incur extra fees. |
| **ACK + KServe/Knative/HPA/KEDA** | Team manages most of the model-serving stack and K8s workloads | Strong platform engineering, deep service mesh/autoscaler/enterprise policy integration | HPA/KEDA/Knative/KServe as configured; billed for cluster/nodes/GPUs/storage/network. Scale-to-zero depends on installed mode/components. |
| **Self-managed ECS** | Team installs model servers, reverse proxies, and monitoring directly | PoCs, specialized environments, simple static workloads | Manual or custom scaling; team owns failover, security, patching, and utilization efficiency. |

**Model Studio is not the same resource type as PAI-EAS.** Model Studio exposes APIs to provider-hosted models; PAI-EAS runs and scales services for your own models. Never use Model Studio token rates to estimate the bill for an always-on 24/7 EAS GPU instance.

**ACK/KServe is not automatically cheaper than EAS.** Engineering effort, monitoring, runtime upgrades, GPU scheduling, load balancing, and incident recovery must be factored alongside cloud bills.

### Initial Decision Rules

1. If standard catalog models work and time-to-market matters, **try Model Studio first**, verifying quality, latency, quotas, and data processing regions.
2. If you must own weights, runtimes, or GPU optimizations without running Kubernetes serving yourself, **evaluate PAI-EAS**.
3. If you already have strong platform/Kubernetes operations and need deep custom inference policies, **evaluate ACK/KServe**.
4. If workloads do not require instant responses, **favor batch/async** before provisioning always-on GPUs.

## 4. Reference Architecture on Alibaba Cloud

```mermaid
flowchart TB
    U["Web/mobile/enterprise apps"] --> A["ALB/API Gateway<br/>Java/Spring Boot on ECS or ACK"]
    A --> D{"Select serving path"}
    D -->|"Catalog models"| M["Model Studio<br/>workspace-dedicated API"]
    D -->|"Self-deployed models"| G["PAI-EAS gateway<br/>public/VPC/dedicated"]
    D -->|"Self-managed"| K["ACK Service / KServe<br/>private ingress"]
    G --> E["EAS CPU/GPU replicas<br/>load balancer + autoscaling"]
    K --> N["Model server replicas<br/>GPU nodes + autoscaling"]
    A -->|"Long tasks"| Q["Queue/job store"]
    Q --> W["Async workers"]
    W --> G
    W --> K
    E -. "Model artifacts" .-> O["OSS/NAS"]
    N -. "Model artifacts" .-> O
    A -. "Metrics/traces/logs" .-> R["ARMS / Prometheus / SLS"]
    E -. "Metrics" .-> R
    N -. "Metrics" .-> R
```

In this architecture, the Java API **scales independently** of the inference backend. Adding Java Pods will not accelerate a single-GPU EAS service, and adding GPUs will not resolve Model Studio `429` errors once account TPM quota is exhausted.

Because calls may traverse the Internet or VPCs, confirm **where inference actually executes** and comply with regional data residency/processing rules, while keeping API keys off the frontend. An endpoint URL in a nearby region does not automatically guarantee execution stays strictly within that country; review Model Studio's service deployment scope terms.

## 5. Selecting Endpoints with Model Studio

### 5.1. Region, Workspace, Model, and API Key Must Align

Per Model Studio 2026 docs, **pay-as-you-go** uses distinct base URL types:

- **Workspace-dedicated domain:** recommended for production, offering better per-workspace traffic/quota isolation; URL includes region and workspace ID.
- **DashScope domain:** legacy shared domains may still serve compatible APIs; new designs should plan toward workspace-dedicated endpoints.
- **Trial domain:** quick testing/prototyping with distinct limits and service guarantees unsuitable for production.

Example **OpenAI-compatible** workspace base URL in Singapore:

```text
https://<workspace-id>.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1
```

Chat calls append `/chat/completions` to the base URL. For other regions, obtain exact URLs from the [Base URL overview](https://www.alibabacloud.com/help/en/model-studio/base-url) and verify model availability there. **API keys must match the region, workspace, and billing plan of the base URL**; mismatches can return `401`/`403`. Never use **Coding Plan/Token Plan** endpoints meant for interactive coding tools to power backend services; use pay-as-you-go or authorized production plans.

Choose regions based on more than ping times: check data residency, deployment scopes, model catalogs, quotas, Pod latency, and network routing. Calling Singapore Model Studio from ACK in Singapore avoids intercontinental hops, though end-to-end latency still depends on model size, input/output tokens, load, and platform queueing.

### 5.2. Rate Limits Are Not Replica Counts

Model Studio enforces limits by **requests per minute (RPM)**, **tokens per minute (TPM)**, and per-second bounds (`RPS/TPS`); many models apply soft/dynamic rate limiting while others use static quotas. Quotas can aggregate across an Alibaba Cloud **primary account + model** even across multiple workspaces/API keys; creating extra keys does not automatically multiply throughput. Workspace-level quotas may be configurable where supported.

When receiving `429`, inspect quotas and token volume instead of adding Pods. Mitigation steps:

1. Trim input context or max output where quality permits.
2. Apply admission control and request smoothing; bound concurrency against both RPM and projected TPM.
3. Use bounded retries with exponential backoff and jitter on retryable errors; honor `Retry-After` if returned.
4. Use batch APIs for non-real-time jobs when supported by the model/region.
5. Pick faster/lower-cost models or request official quota increases instead of firing unbounded bursts.

**Do not confuse `429` (rate limiting) with `403` (missing permissions/exhausted plan quota) or `401` (invalid API key).** Uncontrolled retries under sustained `429`s worsen congestion.

### 5.3. Calling the Endpoint from Java 17

Example using built-in Java HttpClient and Jackson (available via Spring Boot `spring-boot-starter-web`). Run strictly server-side, supplying URL, model, and key via runtime secrets/config. The sample **never** logs prompts, responses, or tokens:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;

public final class ModelStudioClient {
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();
    private final ObjectMapper json = new ObjectMapper();

    public String ask(String prompt) throws Exception {
        String baseUrl = requiredEnv("MODEL_STUDIO_BASE_URL");
        String apiKey = requiredEnv("MODEL_STUDIO_API_KEY");
        String model = requiredEnv("MODEL_STUDIO_MODEL");
        // Base URL must use HTTPS and belong to an operations-approved endpoint.
        if (!baseUrl.startsWith("https://")) {
            throw new IllegalArgumentException("HTTPS endpoint required");
        }

        String body = json.writeValueAsString(Map.of(
                "model", model,
                "messages", List.of(Map.of("role", "user", "content", prompt)),
                "max_tokens", 128,
                "stream", false
        ));
        URI uri = URI.create(baseUrl.replaceAll("/+$", "")
                + "/chat/completions");
        HttpRequest request = HttpRequest.newBuilder(uri)
                .header("Authorization", "Bearer " + apiKey)
                .header("Content-Type", "application/json")
                .timeout(Duration.ofSeconds(60))
                .POST(HttpRequest.BodyPublishers.ofString(
                        body, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = http.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );
        // Never log the response body on errors: it may contain sensitive data.
        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Model Studio call failed, HTTP " + response.statusCode());
        }
        JsonNode root = json.readTree(response.body());
        JsonNode content = root.path("choices")
                .path(0).path("message").path("content");
        if (!content.isTextual()) {
            throw new IllegalStateException("Unexpected response schema");
        }
        return content.asText();
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing configuration: " + name);
        }
        return value;
    }
}
```

This is a **non-streaming** example. For SSE, implement a streaming client/parser with cancellation/backpressure/timeouts, measure TTFT, and process incremental chunks. In production, validate target hostnames against a **configured allowlist** (not just an `https://` prefix check), cap request/response sizes, classify errors, implement adapter retries/circuit breakers, and reuse `HttpClient`. Never expose API keys to browsers or log raw prompts/responses.

## 6. Selecting Endpoints with PAI-EAS

### 6.1. Service Invocation and Gateways

EAS provides managed serving for deployed models: once a service reaches `Running`, open PAI console → **Elastic Algorithm Service (EAS)** → service → **View Endpoint Information / Invocation Method** to obtain the exact endpoint and token. Never guess URLs from service names, as paths depend on gateway and access mode.

| EAS access mode | Network path | Benefits | Costs and conditions |
| --- | --- | --- | --- |
| **Shared gateway – Internet endpoint** | Internet clients to shared gateway | PoC, testing from laptop, quick integration | Do not default for sensitive production traffic; restrict permissions/sources and protect tokens. |
| **Shared gateway – VPC endpoint** | Private access from same-region VPC systems | Typically better latency and network cost than public | Shared gateway suits tests and low traffic; verify region/VPC compatibility. |
| **Dedicated gateway – Internet/VPC** | Dedicated gateway per service/group | Higher stability, tighter control, gateway-level allowlists | Must provision and pay for gateway; verify network/region compatibility. |
| **VPC direct connection** | In-VPC client calls backend instances directly | Bypasses gateway, lowers high-load overhead | Client handles discovery/load balancing; use **EAS SDK** instead of tracking raw instance IPs. |
| **NLB or Nacos** | In-VPC distribution via load balancer or service discovery | Fits existing infra and high traffic | Extra components to operate; configure security groups/routes carefully. |

**Common security group pitfall:** per EAS documentation, when calling through a **shared/dedicated gateway**, the network security group attached to the EAS service **does not** directly filter traffic arriving via the gateway; for **VPC direct, NLB, and Nacos**, security groups govern that traffic. Never assume attaching a security group locks down a shared public gateway. Enforce gateway policies, tokens, allowlists, and TLS per access mode.

**Mandatory authentication:** callers must supply an **EAS service token** in `Authorization` for shared gateways per service format; never substitute a Model Studio API key. For standard gateways, headers look like:

```http
Authorization: <EAS_SERVICE_TOKEN>
Content-Type: application/json
```

Fetch real tokens from the console or a secret store; never commit them. If an internal endpoint uses plaintext HTTP, tokens and payloads are unencrypted at the application layer: restrict strictly to trusted networks and verify **TLS/HTTPS** or dedicated gateway options matching security standards; never send tokens over public plaintext HTTP. Full paths and JSON schemas depend on the deployed model server (TensorFlow Serving, vLLM, SGLang, custom server, etc.). An `/api/predict/<service-name>` endpoint does not automatically accept OpenAI-compatible `messages` payloads.

### 6.2. Calling EAS from Java

For **shared/dedicated gateways**, `java.net.http.HttpClient` works similarly to Model Studio: replace `MODEL_STUDIO_BASE_URL` with the EAS **full invocation URL**, swap in the EAS token, and match the model server's JSON schema. Safe adapter skeleton:

```java
// Illustrative skeleton; payload schema depends on the deployed model's API.
String url = System.getenv("EAS_INVOKE_URL");       // Full URL from console
String token = System.getenv("EAS_SERVICE_TOKEN");  // Secret
String payload = json.writeValueAsString(inputDto);  // Model-required schema

HttpRequest request = HttpRequest.newBuilder(URI.create(url))
        .header("Authorization", token)
        .header("Content-Type", "application/json")
        .timeout(Duration.ofSeconds(30))
        .POST(HttpRequest.BodyPublishers.ofString(payload))
        .build();
HttpResponse<String> response = http.send(
        request, HttpResponse.BodyHandlers.ofString());
// Classify status, validate response schema, keep token/payload out of logs.
```

This snippet shows an **adapter method body** assuming existing `json`/`inputDto`/`http` fields; it is neither a standalone program nor a universal schema for all EAS deployments. For **VPC direct connections**, prefer the EAS Java SDK (e.g., `PredictClient` per SDK docs) for service discovery, load balancing, and retries rather than hardcoding instance IPs. Validate config-supplied URLs against host allowlists and deployment network rules.

### 6.3. Public vs. Private Endpoints

Choose based on caller location:

- **ECS/ACK in the same region:** prefer private/VPC access; check DNS, routes, vSwitches, security groups (for direct/NLB), and gateway mode.
- **External apps outside Alibaba Cloud:** controlled Internet endpoints or private VPN/CEN links; measure real latency, TLS, egress, and data residency.
- **Cross-region:** do not assume shared-gateway VPC endpoints traverse cross-region links; verify gateway documentation. Dedicated gateways support cross-VPC/region topologies at added config and cost.
- **Mobile/browser clients:** call your **Java backend** or controlled API gateway; never distribute EAS tokens or model keys to clients.

A private endpoint does not replace authentication; TLS does not replace IAM or authorization.

## 7. Choosing a Scaling Strategy for the Inference Backend

| Strategy | How it works | When to use | Weaknesses |
| --- | --- | --- | --- |
| **Fixed replicas (always-on)** | Keep `N` instances running | Steady QPS, tight p99 SLO, slow model loading | Pay even at zero traffic; idle waste off-peak. |
| **Horizontal autoscaling** | Adjust `N` by QPS/CPU/GPU/queue/custom metrics | Variable traffic, horizontally replicable models | Scaling is not instant; GPU/model warm-up and quota/capacity caps. |
| **Scheduled scaling** | Pre-scale replicas on known schedules | Predictable peaks, recurring campaigns | Handles unexpected traffic spikes poorly. |
| **Scale-to-zero** | Drop to 0 when idle, spin up on demand | Dev environments, latency-tolerant batch/async | **Cold starts** can miss initial requests; unsupported on some gateway modes. |
| **Async queue scaling** | Scale workers by backlog and queue age | Long inference jobs tolerable to delay | Needs queue/result store/retries/idempotency; queue wait latency. |
| **Vertical scaling / model optimization** | Bigger GPU/CPU, more memory, lower precision/quantization | Single replica lacks VRAM, heavy single requests, low throughput | Hardware/card limits, rollback friction, model quality checks. |

**Model Studio:** backend scaling is provider-managed; your application governs **send rate**, concurrency, queues, and quotas. Adding Java instances only sends more requests faster—it never raises model TPM. **PAI-EAS:** supports service autoscaling by QPS, CPU, GPU utilization, and **asynchronous queue backlog**. **ACK/KServe:** supports HPA/KEDA/Knative/KServe depending on installed add-ons and versions; do not assume every ACK cluster has scale-to-zero enabled or GPU nodes ready.

### 7.1. Horizontal vs. Vertical Scaling

- **Horizontal scaling:** adds replicas holding identical weights. Works cleanly for stateless classifiers; for GPU LLMs, account for model weights, KV cache, VRAM, and request routing.
- **Vertical scaling:** upgrades CPU/RAM/GPU per replica to fit larger models or higher batching/concurrency, often requiring instance replacement and service restarts.
- **Model parallelism:** models exceeding one GPU's VRAM require tensor/pipeline parallelism across multiple GPUs inside a single replica. This is **not** horizontal replica scaling—adding replicas afterward multiplies the full multi-GPU group cost.
- **Dynamic batching:** groups small requests over a short window to raise GPU efficiency, at the expense of higher queue wait and worse TTFT/p99 at low load.
- **Quantization/optimization:** shrinks VRAM and boosts throughput to use fewer replicas, requiring validation against accuracy/quality regressions.

### 7.2. Conditional Scale-to-Zero on EAS

EAS horizontal scaling allows `Minimum Replicas = 0` on **certain** service types. However, synchronous production services with tight SLOs should keep at least **1 replica**, because cold starts can range from tens of seconds to minutes depending on model/image/GPU loading; **services using a dedicated gateway do not support `min=0`** per current guidance.

**Do not confuse scaling to zero with pure per-request billing.** Standard EAS pay-as-you-go public resources still bill for allocated resource duration while replicas are up, even with zero requests. EAS Serverless billing by active processing time carries specific product/edition constraints; never assume every custom PAI-EAS model bills solely per API call.

### 7.3. Which Metrics Should Trigger Autoscaling?

| Model / workload | Initial scaling metric | SLO validation metrics |
| --- | --- | --- |
| CPU-bound classification | QPS/replica and CPU usage | `p95/p99`, error rate, saturation |
| GPU vision/embedding inference | GPU utilization, memory, QPS | p95/p99, VRAM OOM, GPU busy time |
| Token-generating LLM | GPU utilization, running/queued requests, token throughput | TTFT, TPOT, output tokens/s, p99 |
| Async OCR/batch inference | Queue backlog, oldest job age, processing time | Job completion time, DLQ, retries |
| Time-of-day workloads | Scheduled scaling + QPS/GPU for bursts | Pre-peak readiness and idle cost |

**High GPU utilization is not always bad**—it can reflect efficient GPU batching—unless **queue wait and TTFT** climb past targets. Conversely, low GPU utilization can still exhibit high p99 due to CPU preprocessing, serialization, storage I/O, or single-threaded bottlenecks.

## 8. Estimating Initial Replica Counts from SLOs and Load Tests

### 8.1. From Safe QPS Per Replica

Never size capacity using the peak failure-edge QPS. First **load test a single replica** with representative payloads, realistic input/output length distributions, full warm-up, and target CPU/GPU hardware.

Suppose testing shows:

- One replica sustains **18 QPS** within acceptable p95 latency over a steady window.
- To preserve headroom for jitter and variance, design for **70% target utilization**.
- Expected peak traffic is **120 QPS**.

Then:

```text
Target QPS per replica = 18 × 70% = 12.6 QPS
Minimum replicas ≈ ceil(120 / 12.6) = 10
```

You might set `min=3` or `4` for steady baseline load and `max=12` or higher for peak bursts. **This is an initial planning estimate**, not an exact guarantee: autoscaling takes time to provision GPUs, traffic imbalances occur across replicas, unhealthy replicas shrink capacity, clients retry, and payload lengths fluctuate. Empirical burst tests must confirm `max` and warm-up speed handle spikes.

### 8.2. Checking Queueing and Concurrency

In a relatively steady system, **Little's Law** relates averages:

```text
Average concurrency ≈ completed QPS × average response time (seconds)
```

For example, 50 QPS at 0.4 s average response time gives ~20 concurrent requests. For LLMs, examine **prefill**, **decode**, KV cache, input/output token counts, and GPU sharing separately; Little's Law alone is insufficient to pick concurrency for vLLM/SGLang.

Never plug `p99` into Little's Law as average latency, and never sum per-stage `p95`s to claim an end-to-end `p95`.

### 8.3. Sizing for Large Language Models

Measure at minimum:

- `input_tokens`, `output_tokens`, and `p50/p95` length distributions—not request counts alone.
- **TTFT** from request send to first token; **TPOT** during token generation.
- **Prefill throughput** and **decode throughput** (tokens/s), queue wait, and running/queued sequences.
- GPU compute utilization, GPU memory/VRAM (weights + KV cache + runtime buffers), host RAM, CPU tokenization, and storage I/O.
- Max context length, max concurrent requests/batch size, OOM/timeout rates, and quantized model quality.

A GPU at `80%` compute utilization whose KV cache has nearly filled VRAM will still reject long-context requests. Therefore **scaling solely on GPU utilization is insufficient**; monitor queues, TTFT, and VRAM allocation errors.

## 9. Example Autoscaling Policy for PAI-EAS

Per [Horizontal auto scaling feature](https://www.alibabacloud.com/help/en/pai/enable-or-disable-the-horizontal-auto-scaling-feature), configure scaling via **PAI console → EAS service → Auto Scaling → Enable/Update** or `eascmd`. Sample policy for **online CPU inference**:

```json
{
  "min": 2,
  "max": 8,
  "behavior": {
    "scaleUp": {
      "stabilizationWindowSeconds": 0
    },
    "scaleDown": {
      "stabilizationWindowSeconds": 300
    }
  },
  "scaleStrategies": [
    {
      "metricName": "qps",
      "threshold": 8
    },
    {
      "metricName": "cpu",
      "threshold": 70
    }
  ]
}
```

Values `min=2`, `max=8`, QPS 8/replica, and CPU 70% are **lab assumptions**. With multiple metrics, the EAS autoscaler computes target replicas per strategy and takes the maximum. Directional sizing rule:

```text
desiredReplicas ≈ ceil(currentReplicas × currentMetric / targetMetric)
desiredReplicas is clamped to [min, max] and governed by stabilization/tolerance rules.
```

For example, 2 active replicas averaging 20 QPS/replica against a target of 8 QPS/replica suggests `ceil(2 × 20 / 8) = 5` replicas (before tolerance, cooldown, and capacity availability). This computes **target replicas**—it does not guarantee 3 new GPU replicas become ready instantaneously.

The policy above fits synchronous CPU services; for **GPU LLMs**, include `gpu[util]` and supported custom/queue metrics; `queue[backlog]` applies to **asynchronous inference**, not synchronous services lacking a queue. For average QPS below 1, docs use `qps1k` to express fractional targets in client configs.

### 9.1. Using `eascmd` (Only with Proper Permissions)

Syntax example from documentation:

```bash
# Obtain actual region and service name from the PAI console.
eascmd autoscale cn-shanghai/my-inference \
  -Dmin=2 -Dmax=8 -Dstrategies.qps=8

# Or save the sample policy as scaler.json and apply it:
eascmd autoscale cn-shanghai/my-inference -s scaler.json
```

**Never run copied commands directly in production.** Follow change management, verify `eascmd` syntax/version, permissions, quotas, and budgets, and test on an isolated service first. Writing a policy does not prove replicas scaled; observe `Scaling` status, ready replica count, live QPS, p99, and errors afterward.

### 9.2. Buying Compute Does Not Mean Instant Capacity

Autoscaling has two lag phases:

1. **Decision latency:** metric collection, threshold breach, stabilization window, and trigger.
2. **Provisioning/warm-up latency:** allocating instances/GPUs, pulling images/models from OSS/NAS, starting runtime, loading weights, and passing readiness checks.

If traffic spikes in 10 seconds while a model takes 120 seconds to warm up, even an aggressive QPS autoscaler leaves the backend under-provisioned during the gap. Mitigations include keeping a larger baseline replica floor, scheduled pre-warming before campaigns, reserved capacity, queues/circuit breakers, and capping max input/output tokens.

## 10. Scale-to-Zero, Batch, and Async: When to Use Each?

An inference service with slow model loading is ill-suited to serve live first requests from 0 replicas. Match pattern to workload:

| Scenario | Goal | Recommendation |
| --- | --- | --- |
| Real-time chat, tight TTFT SLO | Fast response even at low traffic | Keep `min >= 1`, often >1 replica for availability. |
| Background document OCR / image jobs | Multi-minute wait acceptable | Queue/async inference, worker scaling by backlog, optional scale-to-zero if edition supports it. |
| Nightly embeddings for millions of rows | Finish before cutoff window | Batch or scheduled scaling; budget total tokens/batches and cost. |
| Business-hours dev/test | Save money when idle | Stop/delete service or supported scale-to-zero; expect cold starts. |
| Forecasted flash-sale event | Protect p99 during burst | Scheduled pre-scale + metric autoscaling + load shedding. |

Async jobs require explicit states (`QUEUED/RUNNING/SUCCEEDED/FAILED/EXPIRED`), clear result-store ownership, timeouts, retry caps, deduplication keys, and result access controls. Unbounded retries on generative jobs inflate cost and create duplicates. Enforce per-job time/cost caps and input/output retention policies.

## 11. Reliability Policies in the Java Client

### 11.1. Timeouts, Retries, and Errors

An inference client should enforce:

- **Connect timeout** (e.g., 3–5 s same-region) to fail fast on DNS/TCP hangs.
- **Request deadline** aligned with SLO and task shape: short classification differs from long LLM report generation.
- **Concurrency limits** in the Java adapter, especially across multiple Pods; budget total system-wide concurrency.
- **Bounded retries** on recoverable errors (`429`, `502/503`, transient network timeouts) with exponential backoff + jitter, honoring `Retry-After` if present. Never retry `400` bad schemas, `401` bad keys, or `403` permission errors.
- **Circuit breakers** and fail-fast behavior when downstream saturates, preventing queued requests from piling up past deadlines.
- **Graceful cancellation** for streaming; close connections and halt upstream work when the client disconnects.
- **Idempotency/job IDs** for requests with side effects or DB writes so retries do not duplicate records or double-bill.

Timeout budgeting example:

```text
User API SLO: 3,000 ms
   ↳ routing/security/serialization budget: 300 ms
   ↳ model call + queue + network budget: 2,400 ms
   ↳ headroom: 300 ms

Model needs >2,400 ms for long outputs?
   → Cap output / use streaming or async jobs;
     do not just raise the HTTP timeout indefinitely.
```

**Retries cannot cure overload** if clients keep sending faster than model capacity. Under sustained bursts, throttle callers, adjust quotas/capacity, queue, or return clear degradation messages.

### 11.2. Versioning, Canarying, and Readiness

Version input/output schemas or APIs; pin model snapshots when reproducibility matters, since mutable model aliases can shift behavior/quality. When upgrading models:

1. Evaluate quality on offline test sets, checking regressions and subgroup behavior against business criteria.
2. Deploy the new version in parallel; warm weights and verify health/readiness.
3. Shift a small slice of traffic via canary or routing rules, comparing `p99`, TTFT, token cost, errors, and quality.
4. Expand traffic only when gates pass; maintain a rollback endpoint/version on regression.

Never route traffic simply because a process opened its TCP port: weights may still be loading. Readiness probes should confirm the inference runtime is initialized without running heavy inference on every probe tick.

## 12. Security and Data Residency

- **Credentials:** Model Studio API keys differ from EAS tokens. Use controlled secret stores/Kubernetes Secrets, least-privilege RAM/permissions, rotation, and audits; keep keys/tokens out of Git, logs, traces, URLs, and frontends.
- **Transport:** prefer HTTPS/TLS with certificate/hostname verification. When an EAS shared gateway provides internal HTTP only, assess risks, isolate networks, and pick gateways/paths meeting security policy; never send sensitive data over public plaintext.
- **Network:** combine VPC, security groups, NLB/dedicated gateway allowlists, and API Gateway/WAF as needed. Remember EAS security group rules **differ between gateway and direct paths**.
- **Data residency:** choose regions and deployment scopes matching data classification. Audit whether logs, training retention, or auxiliary services touch inputs/outputs.
- **Data minimization:** strip PII and secrets from prompts, files, and outputs; apply prompt-injection defenses per threat model. Avoid logging prompts/embeddings/vectors containing personal data unnecessarily.
- **Access boundaries:** use service-to-service auth and workload identities where supported, private networking, PAI/ACK RBAC, dev/staging/prod separation, and quota/cost accounting.
- **Output validation:** model outputs are **untrusted data** for high-impact actions; validate schemas, constrain tool/action scopes, and enforce business checks before writing data or calling external systems.

## 13. Inference Observability and Operations

Emit metrics sliced by **service, model, version, region, and route** with bounded cardinality. Never put `requestId`, `userId`, prompt hashes, or raw model outputs in metric labels.

| Group | Metrics | Diagnostic questions |
| --- | --- | --- |
| API experience | p50/p95/p99 latency, success/error rate, timeouts, 429s | Are we meeting client SLOs? |
| LLM experience | TTFT, TPOT, tokens/sec, input/output tokens | Slow due to prefill/long context or decode/queueing? |
| Capacity | QPS per replica, in-flight requests, queue length/age | Enough replicas for bursts and queue age limits? |
| Compute | GPU util, GPU memory/VRAM, CPU, RAM, disk I/O | GPU OOM, CPU preprocessing, or model-load bottleneck? |
| Autoscaling | desired/ready replicas, scale events, provisioning duration | Triggering on time; ready before SLO breaks? |
| Model lifecycle | cold start, readiness, deployment failures, rollout version | Weight load speed, init, failover, rollback readiness? |
| Cost | token usage/model, GPU instance-minutes, gateway, OSS/NAS, network | Cost per 1,000 successful inferences or per 1M tokens? |
| Data quality | invalid output/schema rate, benchmark hallucination rate, drift | Still accurate for the business despite low latency? |

**Never average per-replica p99s** to compute service-wide p99. Aggregate raw histograms or properly weighted percentile sketches across equal distributions and load windows.

In PAI-EAS, use service dashboards, monitoring/alerts, and [stress testing](https://www.alibabacloud.com/help/en/pai/automatic-service-stress-testing). For LLMs, stress tests report TTFT, TPOT, and tokens/sec; general inference reports QPS/RT. On ACK/KServe, integrate Managed Service for Prometheus, ARMS, and SLS; on Model Studio, combine platform usage/rate-limit monitoring with Java client metrics.

### Quick Troubleshooting Guide

| Symptom | Likely cause | Evidence to inspect |
| --- | --- | --- |
| `401/403` from Model Studio | Region/base URL–API key/plan mismatch, model scope, or permissions | Base URL, region, key type, workspace, model ID; never log key. |
| `429` from Model Studio | RPM/TPM/RPS/TPS, burst, or platform capacity protection | Per-model/account rate limits, token usage, queued calls, exact subcode. |
| `401` from EAS | Bad/missing EAS token | Headers, gateway mode, endpoint/token in console. |
| `404` from EAS | Missing operation path or wrong service/model API | Full console URL and model server API contract. |
| `502/503`/timeout at EAS | Unready replicas, model loading, gateway/backend issue, overload | Service state, ready replicas, logs, CPU/GPU/queue, scale events. |
| High TTFT with normal TPOT | Queue wait, large prefill/context, cold start | Queue wait, input tokens, replica readiness, GPU prefill metrics. |
| High TPOT and saturated GPU/VRAM | Decode competition, KV cache pressure, batch size | GPU memory, running requests, output tokens/s, OOM errors. |
| Low GPU util yet high p99 | CPU preprocessing, network/OSS load, batching wait, serialization | CPU/IO profile, network RTT, model load, client traces. |
| Autoscaler raises desired but ready lags | Exhausted quota/GPU inventory, slow image/model pull, readiness failure | Scheduling events, errors, scale/provisioning time, account quotas. |
| High cost at low QPS | Always-on replicas, unstopped EAS public resources, fixed gateway fees | EAS billing, provisioned resource duration, min replicas, idle ratio. |

## 14. Comparing Cost and Capacity

### 14.1. Model Studio: Usage/Model-Based Cost

Rough calculation from calls and tokens:

```text
Model API cost (conceptual)
  = input_tokens × model_input_rate
  + output_tokens × model_output_rate
  + any modality/batch/caching charges applied by the service
```

Do not apply a single blended rate across models: rates vary by model, region, input/output length, cached tokens, and features. An account can also hit RPM/TPM quotas while budget remains. Set spend/quota alerts and cap per-request tokens.

### 14.2. PAI-EAS: Resource and Infrastructure Cost

For resource-billed EAS:

```text
Estimated EAS cost
  ≈ Σ(replica_count_over_time × instance_rate × duration)
  + dedicated_gateway_cost
  + disk/OSS/NAS and network (if incurred)
  + dedicated/subscription resource commitments per contract
```

**Illustrative example (not Alibaba Cloud pricing):**

| Strategy | Assumption | Estimated instance-hours/day |
| --- | --- | ---: |
| Fixed 4 replicas | 4 replicas running 24 hours | 96 instance-hours |
| Min 2 + peak 8 | 2 replicas for 20 h, 8 replicas for 4 h | 72 instance-hours |
| Scale-to-zero (if supported) | 0 replicas for 18 h, 4 replicas for 6 h | 24 instance-hours |

This counts instance-hours only—**excluding** gateway fees, disks, provisioning, warm-up, capacity shortages, overhead/efficiency, `min=0` restrictions, and SLO readiness constraints. Pull real figures from [EAS billing](https://www.alibabacloud.com/help/en/pai/product-overview/billing-of-eas) and invoices, as public/dedicated resources and serverless variants follow distinct rules.

For large steady baselines, EAS dedicated/subscription plans can lower unit cost; for bursty traffic, an [elastic resource pool](https://www.alibabacloud.com/help/en/pai/elastic-resource-pool) can prioritize dedicated capacity first and overflow to pay-as-you-go public resources. Verify quotas, inventory, and resource types—never assume bursts always receive unlimited GPUs.

### 14.3. ACK/KServe: Total Cost of Ownership

Include node/GPU reservations, idle headroom, cluster management, OSS/NAS/PVC storage, ingress/NLB, monitoring, and operational labor. Sustained low GPU utilization often signals small batches or oversized instances; test dynamic batching, multi-model co-location (with verified isolation), quantization, or smaller instances before scaling out.

## 15. Project Selection Workflow

### Step 1 — Specify Workload and Constraints

Create an **inference contract** listing model type, size, input/output schemas, tokens/request or image specs, peak QPS/concurrency, p95/p99/TTFT, error budget, data residency, retention, monthly budget, RTO/RPO, and owning operations team.

### Step 2 — Compare Options on the Same Dataset

Test Model Studio if catalog models meet quality targets. Test PAI-EAS with equivalent artifacts and serving engines. For ACK/KServe, include operational overhead alongside SLO scaling tests. Load test with identical datasets and warm-up periods; never compare a 1B model against a 70B model and declare one platform "faster" purely from QPS.

### Step 3 — Verify Actual Endpoint and Network Path

Validate DNS, TLS, region, gateway/path, auth, IAM, and payload caps. Test connectivity from ECS/ACK **inside the target deployment network**; never assume a `curl` from an external laptop proves a private endpoint works.

### Step 4 — Author the Scaling Policy

Pick min/max replicas, QPS/GPU/CPU/queue thresholds, scale-in/out delays, warm-up, and reserved headroom. For Model Studio, design traffic shaping, request/token budgets, and quotas instead of EAS autoscalers. For KServe, verify which add-ons/serverless modes are actually installed.

### Step 5 — Test and Prepare Rollback

Exercise steady load, bursts, cold starts, failures, long contexts/large payloads, provider 429s, invalid tokens, timeouts, and new model rollouts. Set alerts on SLO degradation and cost spikes; keep model/endpoint rollback ready if a canary fails.

## 16. Hands-On Labs

### Lab A — Choosing an Endpoint for a Java App

**Scenario:** a customer support portal needs AI chat. P95 TTFT must stay under your team's target threshold, and API keys must never reach the frontend.

1. Pick a compliant region, create a Model Studio workspace/key per granted permissions, and confirm regional model support.
2. Run `ModelStudioClient` using runtime-injected secrets; never commit keys to Git.
3. Send short, medium, and long sample prompts through the Java backend; record status, total latency, streaming TTFT, and token usage (omit sensitive payloads).
4. Ramp traffic gently with an approved test tool; observe `429`, RPM/TPM, p95, and estimated spend.
5. Explain why adding Java Pods does not relieve Model Studio quota limits.

### Lab B — Testing a PAI-EAS Endpoint

**Scenario:** deploy a custom classifier for an ACK application using a small model/CPU instance in a test account to control costs.

1. Create an EAS service with an approved model or image; wait for `Running`, recording model version and resource spec.
2. Retrieve **public/shared** and **VPC/shared** endpoints from the console (where available); verify full invocation path and service token.
3. From an ACK Pod in the same region, send schema-valid sample requests; observe status, p95 latency, and success rate.
4. Test a bad token and bad path to distinguish `401` vs. `404` (in test only; never log credentials).
5. On a test service, enable `min=2`, `max=4`, and an intentionally low QPS threshold; run load to observe desired/ready replicas and scale-down stabilization.
6. Stop or delete the test service afterward to avoid idle instance charges; check EAS and auxiliary resource billing.

### Lab C — Comparing Scaling Policies

From a single-replica load test achieving 15 QPS at target p95, design three policies: **fixed**, **autoscale min>0**, and **async scale-to-zero** (only if supported). For a 75 QPS peak and 0.7 target utilization:

```text
Design QPS per replica = 15 × 0.7 = 10.5 QPS
Minimum replicas at peak = ceil(75 / 10.5) = 8
```

Tabulate min/max, model startup time, instance-hour cost, burst p99, and survivability if one replica fails. Explain why `max=8` covers theoretical load yet lacks headroom during rollouts or GPU restarts.

### Lab D — Diagnosing a Bottleneck

1. Send longer-than-usual non-sensitive inputs; measure TTFT, TPOT, and token throughput.
2. Increase concurrency within test account limits; observe queue wait, GPU memory, `429`/`503`, and timeouts.
3. Identify one root cause of rising p99—model API quota, CPU preprocessing, model queue, or VRAM shortage—backed by **at least two telemetry sources**.
4. Apply one change (cap output tokens, add replicas, tune batching or queueing) and re-measure on the identical workload.

### Acceptance Criteria

- [ ] Selected Model Studio/PAI-EAS/ACK with rationale covering model, data, SLO, cost, and operations.
- [ ] Endpoint uses proper region, path, protocol, networking, credentials, and TLS; zero secrets in frontend/logs.
- [ ] Distinguished Model Studio RPM/TPM quotas from EAS/ACK replica autoscaling.
- [ ] Computed initial replica count from measured QPS and headroom, accounting for bursts and cold starts.
- [ ] Read and interpreted p95/p99, TTFT/TPOT, queues, ready replicas, GPU memory, and error rates from real load tests.
- [ ] Explained why scale-to-zero fails many real-time SLOs and differs from serverless per-call billing.
- [ ] Configured task-appropriate retries/backpressure/idempotency, canary/rollback, and cost alerts.
- [ ] Cleaned up lab resources and verified any lingering billable items.

## 17. Self-Check Questions

1. Two Java apps call the same Model Studio model with different API keys: why can both still hit `429` together?
2. To run a custom model with private weights and tune vLLM on GPUs, should you evaluate PAI-EAS or Model Studio first, and what should you measure?
3. How do EAS shared gateways and VPC direct connections differ in routing, setup cost, and security group behavior?
4. Why can a GPU at 55% compute utilization still fail long-context requests due to VRAM?
5. A replica hits 20 QPS in a stress test, but p99 degrades at 20 QPS. Should you set the scale threshold to 20 QPS?
6. At 100 QPS peak and 12.5 safe QPS per replica, what is the minimum replica count before spare headroom?
7. Why can scale-to-zero breach a time-to-first-token SLO despite lower idle cost?
8. Why can a pay-as-you-go EAS service with 2 running replicas still incur charges with zero requests?
9. What do `TTFT` and `TPOT` distinguish, and which signals separate slow queue/prefill from slow decode?
10. If adding Spring Boot Pods does not reduce `429` errors, what should you investigate next?
11. When calling EAS via a public/shared gateway, why is attaching a security group to the instance insufficient to restrict all traffic?
12. During a new model rollout, how do you verify output quality and latency do not regress before shifting 100% traffic?

## 18. References

Official documentation reviewed through **November 2026**. Verify pages by region/edition as pricing, quotas, model lists, and features change:

1. Alibaba Cloud Model Studio, [Base URL overview](https://www.alibabacloud.com/help/en/model-studio/base-url) — workspace-dedicated/legacy/trial endpoints, regional differences, and billing plans.
2. Alibaba Cloud Model Studio, [Regions and service deployment scopes](https://www.alibabacloud.com/help/en/model-studio/regions) — where inference runs/stores data, model/region availability.
3. Alibaba Cloud Model Studio, [OpenAI compatible — Chat](https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope) — REST/OpenAI-compatible schemas and model IDs.
4. Alibaba Cloud Model Studio, [Rate limiting](https://www.alibabacloud.com/help/en/model-studio/rate-limit) — RPM, TPM, per-second limits, dynamic/static throttling, and `429`.
5. Alibaba Cloud PAI, [EAS overview](https://www.alibabacloud.com/help/en/pai/overview-2) — managed inference, GPU/CPU, monitoring, scaling, and deployment.
6. Alibaba Cloud PAI, [Deploy and call a model service on EAS](https://www.alibabacloud.com/help/en/pai/product-overview/eas-quick-start) — test deployment and retrieving endpoints/tokens.
7. Alibaba Cloud PAI, [Overview of invocation methods](https://www.alibabacloud.com/help/en/pai/methods-for-calling-services/) — shared/dedicated gateways, VPC direct, NLB/Nacos, and gRPC.
8. Alibaba Cloud PAI, [Invoke through shared gateway](https://www.alibabacloud.com/help/en/pai/call-via-shared-gateway-public-network-intranet) — public/VPC addresses, tokens, and full request paths.
9. Alibaba Cloud PAI, [EAS client SDK](https://www.alibabacloud.com/help/en/pai/sdks/) — Java SDK for direct connection and discovery.
10. Alibaba Cloud PAI, [Horizontal auto scaling](https://www.alibabacloud.com/help/en/pai/enable-or-disable-the-horizontal-auto-scaling-feature) — min/max, QPS/CPU/GPU/queue, delays, and scale-to-zero.
11. Alibaba Cloud PAI, [Asynchronous inference](https://www.alibabacloud.com/help/en/pai/queue-service-and-asynchronous-inference) — queue service and backlog-driven scaling.
12. Alibaba Cloud PAI, [Service stress testing](https://www.alibabacloud.com/help/en/pai/automatic-service-stress-testing) — QPS/RT and TTFT/TPOT/tokens per second.
13. Alibaba Cloud PAI, [EAS billing](https://www.alibabacloud.com/help/en/pai/product-overview/billing-of-eas) — resource duration, subscriptions, and serverless billing limits.
14. Alibaba Cloud PAI, [Elastic resource pool](https://www.alibabacloud.com/help/en/pai/elastic-resource-pool) — dedicated baseline overflowing to public resources.
15. Alibaba Cloud ACK, [Deploy KServe model inference in serverless mode](https://www.alibabacloud.com/help/en/ack/cloud-native-ai-suite/user-guide/deploy-kserve-model-inference-service) — KServe, Knative/ASM prerequisites, and scale-to-zero.

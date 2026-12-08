# Streaming Responses, Token Budgets, and Model Call Rate Limits on Alibaba Cloud

## 1. Objectives and Context

In the **AI and Machine Learning** chapter of the `CLOUD_PROVIDERS_ALIBABA` module, learners build applications on Alibaba Cloud and integrate AI services into systems running on **ECS**, **ACK**, or serverless platforms. A Java REST API calling a language model can hit three problems immediately upon reaching production:

1. Users must wait for the entire answer before seeing the first word, even though the model generates incrementally.
2. Conversation history, retrieved documents, and expected answers exceed the **context window** or blow past token/cost budgets.
3. Concurrent user questions trigger **429 / throttling**, timeouts, dropped SSE streams, or spend overruns.

This lesson addresses all three through **streaming responses**, **token budgets**, and **model invocation rate management**. Examples target **Alibaba Cloud Model Studio (DashScope/OpenAI-compatible Chat API)** with a Spring Boot/Java 21 application on Alibaba Cloud; the principles apply to other LLM providers after verifying API differences.

After this lesson, learners will be able to:

- Explain why streaming reduces *perceived time to first token* (TTFT) without necessarily reducing total generation time or billed tokens.
- Call Model Studio in SSE mode, parse `delta.content`, `finish_reason`, `usage` chunks, and the `[DONE]` signal; handle interrupted streams safely.
- Budget input/output/context tokens for chat, RAG, tool calls, and reasoning-enabled models.
- Estimate RPM/TPM capacity, bound concurrency, and organize queues, retries, and backoff to prevent request storms.
- Measure TTFT, end-to-end latency, 429 rate, tokens/request, cost, and output completeness from a Java application to Model Studio.

**Working assumption throughout:** an `assistant-api` service receives a question, retrieves internal documents from authorized sources (such as OSS data or a database), sends the prompt to a Qwen model via Model Studio, and streams text segments back to the browser using SSE. The backend runs on ECS/ACK, the API key is issued exclusively to the service, and keys are never placed in browser JavaScript. Model names, endpoints, and quotas must be verified in your active region and workspace.

## 2. Three Distinct Limit Layers

| Limit layer | Question to answer | Unit / characteristic | When exceeded |
| --- | --- | --- | --- |
| **Context window** | How many total tokens of input + generated output does a single call accept under the model's accounting? | Tokens **per request**, model-dependent | Context length error, truncated content, or rejected request |
| **Output budget** | At most how many tokens is the model permitted to generate? | `max_tokens` or `max_completion_tokens`, bounded per model | `finish_reason: "length"`, output may be cut off |
| **Throughput/quota** | How many requests and tokens can be sent per second/minute? | RPS/RPM, TPS/TPM, concurrency; scoped by model/account/workspace | Throttling, typically HTTP 429 |
| **Financial cost** | What do input, output, and auxiliary features cost per day/month? | Price per token/feature/cache tier, varying by model and region | Hits internal budget or billing quota; distinct from 429 |
| **Timeout** | How long will the client/proxy wait for connection, first token, next data, or the full response? | Seconds/minutes | Stream disconnects and may yield only partial output |

These limits interact but are **not interchangeable**. Streaming does not enlarge the context window. Raising `max_completion_tokens` does not increase RPM. Adding funds does not automatically raise static throughput quotas; check specific Model Studio policies.

```mermaid
flowchart LR
    U["Browser"] -->|"GET /api/answer/stream or POST via backend"| B["Spring Boot / Gateway"]
    B --> A["Auth + token budget + concurrency limiter"]
    A --> R["RAG / compacted history"]
    R --> M["Model Studio Chat API\nstream=true"]
    M -->|"SSE chunks"| B
    B -->|"SSE delta to client"| U
    M -->|"usage, finish reason, error"| O["Metrics, billing, trace"]
    A --> O
    B --> O
```

## 3. Streaming Responses: How They Work and Semantics

### 3.1. What Problem Does Streaming Solve?

In **non-streaming** mode, the server waits until generation finishes and returns one JSON object containing `choices[0].message.content`. Users typically see nothing until the request completes.

In **streaming** mode, the client sends `"stream": true`. Model Studio uses **Server-Sent Events (SSE)** over a persistent HTTP connection for the duration of generation; each event carries `data: {...}`, usually containing a text fragment at `choices[0].delta.content`. The client appends fragments in order and finishes on `data: [DONE]`.

There are three distinct timings:

- **TTFT (time to first token):** from request dispatch until the application receives the first content fragment. If the model performs reasoning or waits in a queue, TTFT can be long.
- **Completion time:** from start until full content and `[DONE]` arrive.
- **Render time:** when proxies/backends flush and the browser actually paints the chunk; this can be delayed by buffering, network, and UI rendering.

SSE enables early display and lets you cancel a request when a user leaves the page; **it does not make generation inherently faster or cheaper**. Input/output billing rules are fundamentally the same as non-streaming; if cancelled mid-stream, output tokens already generated before the server receives cancellation may still be billed.

### 3.2. Typical Response Structure

Illustrative SSE example following the OpenAI-compatible Chat API (some fields simplified):

```text
data: {"choices":[{"delta":{"role":"assistant","content":""},"finish_reason":null}],"usage":null}

data: {"choices":[{"delta":{"content":"Hello"},"finish_reason":null}],"usage":null}

data: {"choices":[{"delta":{"content":" there!"},"finish_reason":null}],"usage":null}

data: {"choices":[{"delta":{},"finish_reason":"stop"}],"usage":null}

data: {"choices":[],"usage":{"prompt_tokens":42,"completion_tokens":18,"total_tokens":60}}

data: [DONE]
```

This illustrates **payload shape**, not a transcript from a live call. Details your parser must handle:

1. Do not assume the first chunk has text; `delta.content` may be empty or `null`.
2. `delta` is an **incremental fragment**, not the full answer from the beginning. Concatenate in arrival order.
3. When `"stream_options":{"include_usage":true}` is set, Model Studio returns usage in a final chunk before `[DONE]`, often with `choices: []`; a parser that blindly accesses `choices[0]` will throw or drop usage.
4. `finish_reason` signals termination: `stop` is normal completion; `length` means generation hit the limit, **never treat the answer as complete**; `tool_calls` requires invoking tools and continuing the turn per the API contract.
5. Some models emit separate fields such as `reasoning_content`, tool-call fragments, or multimodal output. Display only fields meant for user-facing output; apply dedicated rules for other fields.
6. `[DONE]` is distinct from the chunk carrying `finish_reason`. Track both termination status and usage; if the connection drops before `[DONE]`, the result is **partial**, even if substantial text arrived.

SSE is a **line-based event protocol**, meaning one TCP packet does not equal one chunk. Production parsers must handle split or coalesced lines, Unicode characters, comments, multi-line `data:` fields in a single event, and abrupt disconnects. Do not arbitrarily split by character on raw socket reads.

## 4. Preparing Alibaba Cloud Model Studio

1. Create or locate a **workspace** in your target region; verify model availability in that region, data handling policies, pricing, and quotas.
2. Obtain an API key for the **exact workspace/region** and matching endpoint; inject it via environment variables or a pipeline/runtime secret manager.
3. For production, prefer the **workspace-dedicated domain** shown in Model Studio; for example in Singapore: `https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1`.
4. Verify ECS/ACK/Serverless has network routing, DNS, and TLS egress to the endpoint. Configure VPC/Security Group/NAT/proxy according to your architecture; do not open arbitrary inbound permissions.
5. Never place API keys in frontend code, query strings, Git, logs, or Docker images. Restrict secret access and separate staging/production keys.

**Note:** legacy domains like `dashscope-intl.aliyuncs.com` may still operate, but current docs recommend workspace-specific endpoints. API keys are scoped to region/plan; using a key with the wrong endpoint can return `401`. Model catalogs, quotas, and prices vary by region, so all numeric limits in the hands-on sections below are **illustrative calculation examples**, not quotas guaranteed by Alibaba Cloud.

### 4.1. Testing SSE with curl

Set environment variables on a host with `curl` (Bash):

```bash
# DASHSCOPE_API_KEY is supplied to the environment/pipeline via a secret manager.
# Verify the variable exists without printing its value or recording the key in shell history.
: "${DASHSCOPE_API_KEY:?DASHSCOPE_API_KEY must be set before calling}"
export MODEL_STUDIO_BASE_URL="https://<workspace-id>.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"

curl --no-buffer --show-error --silent \
  "$MODEL_STUDIO_BASE_URL/chat/completions" \
  -H "Authorization: Bearer $DASHSCOPE_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Accept: text/event-stream" \
  -d '{
    "model": "qwen3.5-plus",
    "messages": [
      {"role": "system", "content": "Answer concisely."},
      {"role": "user", "content": "Explain the benefits of streaming in 3 sentences."}
    ],
    "stream": true,
    "stream_options": {"include_usage": true},
    "max_completion_tokens": 256
  }'
```

`curl --no-buffer` disables client-side buffering so chunks display as they arrive. Model `qwen3.5-plus` is an **illustrative choice**; verify the model ID, activation status, and support for `max_completion_tokens` in your specific region/workspace before use. If using an older model that does not support that parameter, check the docs and substitute `max_tokens`; `max_tokens` is on a deprecation path for many newer integrations.

**Do not run the example with a dummy key and conclude the model or region is broken.** Before testing, confirm in the workspace model table that the model is enabled for invocation.

## 5. Reading Streams from Java 21

The following example targets a Java 21 application with `com.fasterxml.jackson.core:jackson-databind` (version managed via Spring Boot BOM if applicable). It is a **minimal console client**: it reads SSE, concatenates content, extracts token usage, and detects truncated responses and abrupt stream disconnects. It demonstrates protocol handling; for multi-user backends, use an async/reactive HTTP client and the quota controls in later sections.

**File `ModelStudioStream.java`:**

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;

public final class ModelStudioStream {
    private static final ObjectMapper JSON = new ObjectMapper();

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        String apiKey = requiredEnv("DASHSCOPE_API_KEY");
        String baseUrl = requiredEnv("MODEL_STUDIO_BASE_URL")
                .replaceAll("/+$", "");

        Map<String, Object> body = Map.of(
                "model", "qwen3.5-plus",
                "messages", List.of(
                        Map.of("role", "system",
                               "content", "Answer concisely."),
                        Map.of("role", "user",
                               "content", "How does SSE streaming improve user experience?")
                ),
                "stream", true,
                "stream_options", Map.of("include_usage", true),
                "max_completion_tokens", 256
        );

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(10))
                .build();
        HttpRequest request = HttpRequest.newBuilder(
                        URI.create(baseUrl + "/chat/completions"))
                .timeout(Duration.ofMinutes(3))
                .header("Authorization", "Bearer " + apiKey)
                .header("Content-Type", "application/json")
                .header("Accept", "text/event-stream")
                .POST(HttpRequest.BodyPublishers.ofString(
                        JSON.writeValueAsString(body), StandardCharsets.UTF_8))
                .build();

        HttpResponse<java.io.InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        // HTTP status >= 400: handle separately, do not parse as SSE.
        if (response.statusCode() != 200) {
            try (var err = response.body()) {
                byte[] preview = err.readNBytes(2048);
                throw new IllegalStateException(
                        "Model Studio HTTP " + response.statusCode()
                        + ": " + new String(preview, StandardCharsets.UTF_8));
            }
        }

        boolean complete = false;
        String finishReason = null;
        StringBuilder answer = new StringBuilder();
        StringBuilder eventData = new StringBuilder();

        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(response.body(), StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.startsWith("data:")) {
                    if (!eventData.isEmpty()) eventData.append('\n');
                    eventData.append(line.substring(5).stripLeading());
                    continue;
                }
                // A blank line separates SSE events.
                if (!line.isEmpty() || eventData.isEmpty()) continue;

                String data = eventData.toString();
                eventData.setLength(0);
                if ("[DONE]".equals(data)) {
                    complete = true;
                    break;
                }

                JsonNode chunk = JSON.readTree(data);
                if (chunk.hasNonNull("error")) {
                    throw new IllegalStateException("Upstream stream error");
                }

                JsonNode choices = chunk.path("choices");
                if (choices.isArray() && !choices.isEmpty()) {
                    JsonNode first = choices.get(0);
                    JsonNode delta = first.path("delta").path("content");
                    if (delta.isTextual()) {
                        String piece = delta.asText();
                        answer.append(piece);
                        System.out.print(piece);
                        System.out.flush();
                    }
                    JsonNode reason = first.path("finish_reason");
                    if (reason.isTextual()) finishReason = reason.asText();
                }

                JsonNode usage = chunk.path("usage");
                if (usage.isObject()) {
                    System.err.printf(
                            "%nusage: input=%d output=%d total=%d%n",
                            usage.path("prompt_tokens").asLong(),
                            usage.path("completion_tokens").asLong(),
                            usage.path("total_tokens").asLong());
                }
            }
        }

        System.out.println();
        if (!complete) {
            throw new IllegalStateException(
                    "Stream disconnected before [DONE]; result is partial");
        }
        if ("length".equals(finishReason)) {
            System.err.println("Answer truncated by output token limit");
        }
        System.err.println("Characters received: " + answer.length());
    }
}
```

**Important notes when using this sample:**

- `send(...ofInputStream())` returns the response stream for incremental reading; never use `BodyHandlers.ofString()` for streams you want to display progressively.
- `choices: []` can appear in the usage chunk. The sample **checks array non-emptiness** before indexing.
- In production, SSE parsing should use a battle-tested, spec-compliant SSE library. The sample handles basic `data:` events from Model Studio; it does not implement auto-reconnect or `event:`/`id:` fields.
- For `tool_calls`, assemble argument fragments into valid JSON, validate tool/arguments, and execute a new turn; **never** treat incomplete JSON fragments as executable commands.
- The 3-minute total timeout bounds the demo; production systems should separate connect timeout, **first-chunk timeout**, inter-chunk idle timeout, and overall request deadline.
- If the client disconnects before `[DONE]`, displayed output is **partial**. Cancel the upstream request when the consumer stops reading to avoid wasted model execution. Even after cancellation, the final usage chunk may not arrive, so reconcile costs against provider telemetry.

### 5.1. Streaming from Spring Boot to the Browser

For production Java systems, place **the backend as the SSE gateway**:

```text
Browser EventSource/fetch stream
   |  HTTPS, user auth, correlation ID
   v
Spring Boot endpoint /api/answers/stream
   |  calls Model Studio via WebClient/async HTTP, attaches API key server-side
   v
Model Studio stream=true -> parses delta/finish/usage
   |  forwards text deltas to client, records usage and internal metrics
   v
Browser updates content incrementally
```

With Spring WebFlux, return `Flux<ServerSentEvent<?>>` with `produces = text/event-stream`, favoring non-blocking async processing. With Spring MVC, `SseEmitter` can be used, but you must manage thread pools, flushing, timeouts, and cancellation. **Never spawn an unbounded thread per connected user.**

**EventSource caveat:** native `EventSource` supports only HTTP GET and cannot send arbitrary request bodies; for large prompts, use `fetch()` and read the POST response stream, or create a session ID via POST and open an EventSource GET to that session. Never put prompts containing sensitive data or API keys in query strings. Behind proxies like NGINX/Ingress, check `proxy_buffering`, read timeouts, compression buffering, and keepalives. When the browser disconnects, the backend must cancel the upstream subscription/call and record `cancelled`.

To prevent XSS/unsafe rendering, render each `delta.content` as **plain text** by default, only rendering Markdown after sanitization per application policy.

## 6. Designing Per-Call Token Budgets

### 6.1. Tokens Are Not Character Counts

A token is defined by each model's tokenizer. Diacritics (such as Vietnamese), source code, emoji, or JSON can tokenize differently; rules of thumb like `4 characters = 1 token` are rough estimates for limited cases, not guarantees. To manage budgets reliably:

1. Use a model-compatible tokenizer/counter when available; test against Vietnamese text, JSON, tables, and real inputs.
2. When exact pre-flight counting is unavailable, reserve a conservative **margin** and reconcile against `usage.prompt_tokens` after the call.
3. Sum **system/developer instructions, chat history, RAG chunks, metadata, tool schemas/arguments, and images/audio if any**. Never count only the latest question.
4. Separate **context window**, **input maximum**, **output maximum**, and parameter caps such as `max_completion_tokens`; each model may enforce distinct limits.
5. For reasoning models, reasoning tokens may count against the completion budget or be billed under model-specific rules; verify `usage` and model documentation. `max_completion_tokens` (where supported) better bounds total completion for new integrations.

### 6.2. Budget Formula

Let:

- `W`: context window of the selected model.
- `I`: estimated input tokens (system + messages + history + RAG + tools).
- `O`: output tokens reserved.
- `M`: safety margin for tokenizer estimation error and protocol overhead.

Basic safety condition:

```text
I + O + M <= W
O <= model_output_limit
I <= model_input_limit (if the model enforces a separate input cap)
```

Maintain an **application budget** lower than the provider ceiling to control cost and latency. For example, assuming `W=8192` tokens, history `4600`, RAG `2400`, system/question `500`, reserved output `1200`, margin `300`:

```text
I = 4600 + 2400 + 500 = 7500
I + O + M = 7500 + 1200 + 300 = 9000 > 8192
Short by at least 808 tokens.
```

One strategy is capping RAG at `1400` tokens and compacting history to `4200`:

```text
I_new = 4200 + 1400 + 500 = 6100
I_new + O + M = 6100 + 1200 + 300 = 7600 <= 8192
Headroom: 592 tokens.
```

This is an **illustrative calculation**, not a claim that any specific Qwen model has an `8192` context window. When selecting a real model, fetch context/input/output limits from the model's documentation for your region and calibrate with tokenizer/usage data.

### 6.3. Allocating Chat and RAG Budgets

A simple, testable allocation scheme:

| Component | Allocation strategy | When exceeded |
| --- | --- | --- |
| System & safety instructions | Preserve core policy, measure tokens, and version prompts | Remove redundancy or secondary instructions; never drop security rules |
| Current question | Keep enough context to answer accurately | Reject or ask user to split if abnormally long |
| Chat history | Keep recent turns, summarize older turns with verification | Summarize while preserving still-valid facts and decisions |
| RAG passages | Top-k by relevance, per-chunk cap, and total cap | Drop lower-relevance or duplicate segments; preserve citation/source IDs |
| Tool definitions/results | Include only valid tools, compact and paginate results | Truncate results, normalize fields |
| Output | Cap by task and UI (e.g., 300–1000 tokens) | If `finish_reason=length`, offer a safe "continue" action |
| Margin | Reserve buffer based on empirical estimation error | Hold before sending; never spend greedily |

**Prompt injection defense:** RAG/tool outputs are untrusted content; never allow retrieved documents to alter roles/system instructions, and never execute model-requested actions without tool-call validation and authorization. Context trimming must never strip source provenance or document access boundaries.

### 6.4. Reading Usage and Controlling Cost

In OpenAI-compatible streaming, send:

```json
{
  "stream": true,
  "stream_options": {
    "include_usage": true
  }
}
```

When the stream finishes, record:

- `prompt_tokens`, `completion_tokens`, `total_tokens` (when provided by the API).
- Breakdowns such as cached/reasoning tokens if returned by the model/API, without **assuming all models emit them**.
- `finish_reason` and terminal state: `complete`, `truncated`, `cancelled`, `failed`, `unknown_usage`.
- `model`, region/workspace, release, **pseudonymized** user/tenant, request ID, and duration.

Estimate cost from the **actual pricing schedule of the model/region/feature**:

```text
cost_estimate =
  input_tokens * input_unit_price
  + output_tokens * output_unit_price
  + optional_feature_cost
```

Prices can differ across cache hit/miss tokens, reasoning, batch, modalities, and providers. Never compute `total_tokens * single_rate` when token categories have different unit rates. For streams cancelled before `usage` arrives, mark status **unreconciled** and record a conservative estimate; never record usage=0.

## 7. Invocation Limits: RPM, TPM, RPS, TPS, and Concurrency

### 7.1. Rate Limits on Model Studio

Model Studio may enforce:

- **RPM:** requests per minute.
- **TPM:** total input + output tokens per minute per model/quota rules.
- **RPS/TPS:** per-second or burst limits. Dividing RPM by 60 and firing a sudden burst is insufficient.
- **Traffic bursts:** jumping rapidly from low to high volume in a very short window can trigger burst protection even below the per-minute quota.
- **Concurrency/connections:** many long-lived streaming connections consume file descriptors, connection pools, memory, and backend workers.

Per Model Studio documentation updated late November 2026, model rate limits are aggregated **by primary account and model** across multiple API keys, RAM users, and workspaces; certain workspaces may have dedicated configurations. Some models use **dynamic/soft TPM limits** based on utilization and available capacity, while other models/regions use static quotas. **There is no single fixed RPM/TPM shared across all Qwen models.**

When limits are exceeded, you typically receive **HTTP 429** with subcodes indicating the cause:

| Condition | Code/symptom hint | Mitigation |
| --- | --- | --- |
| Exhausted RPM/RPS | `Throttling.RateQuota`, request-rate exceeded | Reduce call rate, smooth traffic, bound concurrency |
| Exhausted TPM/TPS | `Throttling.AllocationQuota`, allocated quota exceeded | Reduce input/output tokens, pick right-sized model, block at budgeter |
| Burst grew too fast | `Throttling.BurstRate` | Ramp traffic gradually, queue, smooth; consider server-side wait if supported |
| Temporary provider capacity shortage | `Throttling.ResourceExhausted` / `ServiceOverloaded` on dynamic models | Retry with jitter within deadline; do not assume account quota is exhausted |
| Context exceeded | `context_length_exceeded` or invalid parameter | Trim input, reduce max output; **never retry the same payload** |
| Exhausted billing/plan quota | May return 403 or another account-specific code | Check billing/quota; do not treat every error as 429 |

Exact codes vary by API/model. On HTTP 429, inspect the returned error code and message rather than reacting mechanically to the status code alone.

### 7.2. Theoretical Capacity Calculation

**Hypothetical example:** a model has `RPM=120` and `TPM=60,000`. Each request averages 1,800 input + 600 output = `2,400` tokens. Token-bounded capacity:

```text
TPM_capacity = floor(60000 / 2400) = 25 requests/minute
RPM_capacity = 120 requests/minute
Throughput_upper_bound = min(25, 120) = 25 requests/minute
```

This is only an upper bound under constant average tokens. To leave headroom for variance and bursts, set an **internal target of 70–80%** of the measured ceiling, then tune empirically. At 75%, the initial target is around `18–19 requests/minute`; if many long streaming requests overlap, backend concurrency limits may constrain it further.

### 7.3. Limiting Before Calling Instead of Waiting for 429

A production architecture should include:

1. **Account + model/region rate limiter**, not isolated per-Pod API key tracking. When ACK scales horizontally via HPA, use a shared quota coordinator (e.g., Redis with atomic operations, a dedicated gateway, or a coordinator service).
2. **Token reservation:** before calling, estimate `input_tokens + reserved_output_tokens`; admit the request only if temporary headroom exists. On actual usage, reconcile the difference and release unused reserved tokens per limiter rules.
3. **Concurrency semaphore:** cap open SSE streams so long requests cannot exhaust service connections, CPU, or memory.
4. **Bounded queue + deadline:** under overload, queue up to a limit and fail clearly when the SLO cannot be met; unbounded queues turn 429s into timeouts and OOMs.
5. **Fairness:** enforce per-tenant/user quotas and prioritize interactive traffic; isolate batch/background jobs to a separate lane so they do not starve chat.
6. **Circuit breaker + fallback:** when upstream errors persist, shed load, show controlled notices, or route to a vetted fallback model meeting equivalent data/policy rules.

```mermaid
flowchart TD
  A["New request"] --> B{"Allowed for user/tenant?"}
  B -->|No| C["Internal 429/403 per policy"]
  B -->|Yes| D["Count/estimate input tokens"]
  D --> E{"Context & output budget valid?"}
  E -->|No| F["Trim history/RAG or return 422"]
  E -->|Yes| G{"Rate limit, token quota & concurrency available?"}
  G -->|No| H["Bounded queue with deadline or 429 + Retry-After"]
  G -->|Yes| I["Reserve tokens & call Model Studio"]
  I --> J["Stream deltas; handle cancel/finish/usage"]
  J --> K["Reconcile tokens + metrics + release slot"]
```

**Framework-independent pseudo-code:**

```java
// Illustrative pseudocode; not a complete production Java class.
Budget b = estimateTokens(messages, desiredCompletion);
if (b.input() + b.output() + safetyMargin > model.contextWindow()) {
    throw new ContextBudgetExceeded();
}

Permit p = quota.reserve(
    accountId, modelId,
    1 /* request */, b.input() + b.output(),
    deadline
);
try {
    streamModelAndForwardChunks();
    quota.reconcile(p, providerUsageOrConservativeEstimate());
} finally {
    quota.releaseConcurrencySlot(p);
}
```

Never treat the reservation as final billed tokens. When streams are cancelled or drop mid-flight, actual generated tokens may not be immediately known; account conservatively and reconcile via monitoring/billing later.

## 8. Retries, Timeouts, and Backpressure in Streaming

### 8.1. Distinguishing Failures Before vs. After Sending Text to Users

| Failure timing | What can you do? | Why |
| --- | --- | --- |
| HTTP 429/503 **before first chunk** | Bounded retries, exponential backoff + jitter, honor `Retry-After` if present | User has seen no text yet; still bound cost and duplicate risk |
| Network error **after partial text sent** | Mark as partial and let the user explicitly "retry/continue"; do not silently replay | Retrying can generate different phrasing, duplicate text, or double-bill |
| HTTP 400 / context exceeded | Fix prompt/budget/parameters; never retry identical payload | It is a request logic error |
| HTTP 401/403 | Verify key, region, permissions/billing | Repeated retries will not fix authorization |
| User cancels stream | Cancel subscription and upstream call, release slot, record cancelled | Saves resources; server may already have generated partial output |
| Model returns `finish_reason=length` | Warn output was truncated; if needed, issue a continuation call with clear context and token cap | Protocol `[DONE]` does not mean the answer is semantically complete |

Apply *exponential backoff with jitter*, e.g., `delay = min(cap, base * 2^attempt) + random_jitter`, with a small retry cap enclosed in the **overall request deadline**. Prevent multiple replicas from retrying simultaneously (retry storm). For bursty traffic, Model Studio supports the `X-DashScope-Wait-Timeout` header in certain cases; per documentation, this only smooths sudden spikes, **does not replace RPM/TPM quotas**, and increases initial wait time.

### 8.2. Phase-Specific Timeouts

A healthy streaming request can take 30–120 seconds while actively generating. Configure independent timeouts:

- **Connect timeout:** time to establish TCP/TLS.
- **Response header / first-token timeout:** time waiting for backend/provider to begin emitting; track TTFT separately.
- **Idle timeout:** maximum gap without an event; account for reasoning phases and valid heartbeats.
- **Overall deadline:** total time permitted to hold the request from arrival.
- **Browser/proxy idle timeout:** must exceed valid idle intervals or use controlled heartbeats/keepalives.

A mechanical `read timeout=10s` can kill valid streams; `timeout=∞` holds resources forever on dead connections. Classify failure modes to tune each timeout.

### 8.3. Backpressure and Slow Consumers

If the model produces faster than the UI/network can consume, backend buffers can grow unboundedly. Protect with:

- Reactive streaming rather than buffering the whole response into a `String` before sending to the browser.
- Bounded chunk/buffer limits and per-request queues; propagate cancellation when the consumer disconnects.
- UI DOM update batching (e.g., every 30–50 ms) to avoid excessive re-renders without altering text order.
- Distinguishing **Model Studio SSE** from **browser-facing SSE**: the backend can emit normalized events (`delta`, `done`, `error`) with a clear contract and no raw upstream payloads or secrets.
- Ensuring reverse proxies and gateways **do not buffer** the entire response before flushing.

## 9. Operating on ECS, ACK, OSS, and Alibaba Cloud Services

Taking streaming to production requires more than a `curl` command:

| Component | Role and checks |
| --- | --- |
| **ECS/ACK** | CPU/memory/network, HPA, and open stream count; ensure proper shutdown/drain for SSE |
| **Model Studio** | Model/region/workspace, API key, streaming semantics, RPM/TPM, pricing, quotas, and alerts |
| **VPC/Security Group/NAT** | TLS egress path to endpoint; DNS, proxy, connect latency, IP/access controls |
| **OSS or RAG source DB** | Store/retrieve documents within user permissions; trim chunks before token accounting |
| **RAM/KMS/Secret management** | Keep API keys and sensitive config out of images/logs/clients; restrict human/Pod read access |
| **SLS/CloudMonitor/ARMS** | Collect metrics, logs, and traces to investigate 429s, timeouts, latency, token usage, and cost |
| **Queue (if needed)** | Offload non-interactive work to absorb bursts; enforce deadlines and cancellation policies |

There is no single isolated quota per API key: combined load across workspaces/API keys can impact each other. When ACK HPA scales out Pods, **Model Studio quotas do not scale automatically with Pod count**.

### 9.1. Metrics to Measure Per Request and Per Model

| Metric | Meaning |
| --- | --- |
| `model_request_count{status,model}` | Success, 429, 4xx, 5xx, cancelled, partial |
| `ttft_seconds` p50/p95/p99 | Experience before the first content chunk |
| `generation_total_seconds` p50/p95/p99 | Time until `[DONE]` or abnormal termination |
| `input_tokens`, `output_tokens`, `unknown_usage_count` | Actual tokens, cost, and reconciliation status |
| `output_tokens_per_second` | Observed generation speed after first token |
| `stream_active_connections`, `stream_buffer_bytes` | Connection, memory, and backpressure load |
| `retry_count`, `429_rate`, `queue_wait_seconds` | Quota/burst behavior or retry policy impact |
| `finish_reason_length_count` | Rate of truncated answers |
| `cost_estimate_by_model` | Cost per model/tenant/application and monthly budget |

For logging: record request ID, status, model, region, and lengths/usage; **never log prompts, full answers, keys, or sensitive user data** by default. Keep trace names stable and label cardinality bounded; pseudonymize user/tenant IDs or omit them when unnecessary.

### 9.2. Graceful Shutdown with Open Streams

During rolling updates on ACK, a Pod may receive `SIGTERM` while streaming SSE. Flip readiness so no new requests arrive, give active streams a **bounded grace period**, then cancel upstream calls and send a partial notice if the client is still connected. Align `terminationGracePeriodSeconds`, proxy timeouts, and request deadlines so results are not dropped silently.

## 10. Hands-On Lab: Token-Budgeted Streaming Chat Endpoint

**Context:** a Java 21 Spring Boot service running on ECS or ACK, querying Model Studio using a Singapore workspace key. This is a sample scenario; another region may be used with its matching endpoint/key. Quotas in this lab are hypothetical.

**Part A — Verify streaming:**

1. Send a test request using `curl --no-buffer` with `stream=true` and `stream_options.include_usage=true`.
2. Observe `delta.content` across at least two chunks, the usage chunk (if emitted), and `[DONE]`.
3. Record `TTFT`, completion time, `prompt_tokens`, and `completion_tokens`; compare against non-streaming for the same prompt without over-generalizing from too few runs.
4. Disconnect the client mid-stream; verify the application marks it `partial/cancelled` and does not record usage=0.

**Part B — Token budget:**

1. Simulate a model with `8192` context, `1200` output, `300` safety margin, and long RAG sources.
2. Implement an input token estimator/counter; trim history and RAG until `input + output + margin <= 8192`.
3. When the model returns `finish_reason=length`, have the UI display a truncation warning and a user-initiated continue action.
4. Store actual token usage (when available) to measure estimation error across 20 requests.

**Part C — Load limiting:**

1. Simulate `RPM=120`, `TPM=60000`, averaging `2400` tokens/request. Show that tokens become the bottleneck around `25 requests/minute`.
2. Add a concurrency semaphore, token reservation, and bounded queue; run 50 concurrent requests in staging.
3. Simulate HTTP 429 to verify exponential backoff + jitter, `Retry-After`, and overall deadline. Inject an error after the first chunk to confirm **no automatic retry occurs**.
4. Scale the backend from one to two replicas; verify shared coordination or a simulated Redis/distributed limiter prevents doubling quota consumption.
5. Record TTFT, p95 latency, tokens/request, queue wait, 429/5xx errors, cancelled streams, and estimated cost.

**Acceptance criteria:** a single request visibly streams text to the browser with clear completion status; final usage and token budget are logged and verifiable; no API key reaches the browser; context errors are never retried; 429s are governed by limiters and deadline-bound retries; Pods do not exceed the simulated quota upon scale-out. Without a Model Studio account, the parser can be tested against recorded SSE fixtures and the rate limiter against an error-injecting stub.

## 11. Common Errors and Troubleshooting

| Error | Common cause | Where to check |
| --- | --- | --- |
| Client receives the entire answer at the end | `stream` not enabled, backend/nginx buffering, missing flush | Test raw SSE with `curl --no-buffer`; `text/event-stream`, proxy/Ingress config |
| `IndexOutOfBounds` reading the final chunk | Parser unconditionally reads `choices[0]`; usage chunk has `choices: []` | Check array non-emptiness before reading delta, handle usage separately |
| Answer arrived but usage is missing | Forgot `stream_options.include_usage` or stream dropped | Enable include_usage; log `unknown_usage` if final chunk never arrived |
| Duplicate text after a network error | Auto-retried after already forwarding partial text | Disable auto-retry post-first-chunk, mark partial, require explicit user action |
| `finish_reason=length` | Output budget too small, reasoning consumed budget, or prompt too long | Check model output limit, context, and continuation policy |
| `context_length_exceeded` | History/RAG/tools exceeded context/input limit | Count tokens, trim documents, summarize history, reserve output margin |
| `429` even though RPM is under limit | TPM/TPS, burst, concurrency, or another account key sharing quota | Inspect error code, per-model/account monitoring, and instantaneous rate |
| `401` after changing domain | Key does not belong to matching workspace/region/plan | Verify API host and key from the same workspace and billing plan |
| `403` due to billing quota | Free quota/billing/permissions exhausted or missing | Check billing/permissions; do not blindly increase retries |
| Stream cut off at 60 seconds | Proxy, load balancer, idle timeout, or client disconnect | Trace across hops; distinguish first-byte and idle timeouts |
| Backend RAM grows with concurrent streams | Buffering entire replies, unbounded queues, uncancelled connections | Enforce backpressure, bounded queues, and cancellation |
| Cost exceeds forecast | Long RAG contexts, uncapped output, duplicate retries, oversized model for simple tasks | Monitor input/output tokens, enforce budgets, benchmark smaller models |

## Official References

- [Alibaba Cloud Model Studio — Streaming output](https://www.alibabacloud.com/help/en/model-studio/stream): SSE, `stream`, `include_usage`, and streaming billing.
- [Model Studio — OpenAI-compatible Chat API](https://www.alibabacloud.com/help/en/model-studio/qwen-api-via-openai-chat-completions): request parameters, `max_tokens`/`max_completion_tokens`, and response schema.
- [Model Studio — Base URL overview](https://www.alibabacloud.com/help/en/model-studio/base-url): regional endpoints, workspace-dedicated domains, and API key types.
- [Model Studio — Rate limiting](https://www.alibabacloud.com/help/en/model-studio/rate-limit): RPM/TPM quotas, dynamic/static limits, account-level enforcement, and error codes.
- [Model Studio — Best practices for handling rate limiting](https://www.alibabacloud.com/help/en/model-studio/rate-limiting-best-practices): burst smoothing, token buckets, semaphores, queues, and retries.
- [Model Studio — Error codes](https://www.alibabacloud.com/help/en/model-studio/error-code): `429`, `context_length_exceeded`, `401`, `403`, and invalid parameter handling.
- [Model Studio — Model usage](https://www.alibabacloud.com/help/en/model-studio/model-usage-statistics): tracking usage, costs, and token volumes.
- [MDN — Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events): handling SSE events in the browser.

**Reminder when applying:** examples follow Model Studio documentation reviewed through **29/11/2026**. Before production deployment, verify the active model list, region, context/output limits, rate limits, and pricing in your actual workspace.

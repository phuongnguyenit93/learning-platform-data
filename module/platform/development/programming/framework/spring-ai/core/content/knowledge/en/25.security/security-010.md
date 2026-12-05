# Security

## Limiting Requests, Tokens, and Costs to Prevent Abuse

An endpoint that calls an AI model can incur charges per request, input token, output token, image, audio clip, or tool operation. A single account sending very long prompts, asking the model to generate tens of thousands of tokens, opening many concurrent streams, or triggering repeated tool-call loops can cause costs and system load to spike rapidly. Therefore, a Spring AI application must simultaneously control request rate, token volume, cost budget, and concurrent executions.

No single limit solves every form of abuse. Request rate limits stop a client from calling too frequently, but do not stop a single request from consuming excessive tokens. Token limits cap the size of one call, but do not stop thousands of small requests. Budgets control periodic spend, but do not guarantee capacity during traffic bursts. You must combine defense layers across the gateway, application service, provider client, and billing account.

```mermaid
flowchart TD
    A[HTTP request] --> B[Authenticate + identify tenant]
    B --> C[Edge rate limit]
    C --> D[Validate payload and operation]
    D --> E[Estimate input tokens and maximum cost]
    E --> F[Check request/token rate limits]
    F --> G[Reserve user, tenant and global budget]
    G --> H[Acquire concurrency slot]
    H --> I[ChatClient / ChatModel]
    I --> J[Read Usage and provider metadata]
    J --> K[Reconcile reservation with actual usage]
    K --> L[Release concurrency slot]
    L --> M[Return response]
    C -->|Rejected| N[HTTP 429]
    F -->|Rejected| N
    G -->|Budget exhausted| O[Quota response]
    H -->|At capacity| P[Queue or 429/503]
```

### 1. Distinguishing Request Rate, Token Rate, Quota, and Concurrency

These limits protect different resources:

| Limit | Unit | Purpose | Example |
| --- | --- | --- | --- |
| Request rate limit | Requests/second or requests/minute | Prevent overly frequent API calls | Max 10 requests/minute/user |
| Token rate limit | Input/output tokens/minute | Bound token consumption speed | Max 40,000 tokens/minute/tenant |
| Per-request token cap | Tokens/request | Block oversized prompts or outputs | Max 8,000 input tokens, max 1,000 output tokens |
| Usage quota | Tokens/day or month | Cap total usage within a billing period | 2 million tokens/month/tenant |
| Spend budget | Currency/period | Prevent spending beyond budget | \$50/day/tenant |
| Concurrency limit | Concurrent tasks | Protect threads, connections, GPU/provider quotas, and memory | Max 5 concurrent model requests/user |
| Payload limit | Bytes, images, pages, duration | Block requests carrying oversized data | Max 5 images or 20 MB/request |

A request may satisfy the rate limit yet exceed the token cap or budget. Conversely, a user with remaining budget may be temporarily rejected due to too many concurrent requests. Return clear reasons so clients know whether to shrink payloads, wait, or contact an administrator.

### 2. Identifying Keys Used for Rate Limiting

Rate limits must bind to server-authenticated identities, such as:

- Internal user ID.
- Tenant or organization ID.
- Authenticated API key ID.
- Subscription/plan ID.
- Provider/model or endpoint group.
- Source IP at the edge as an additional layer.

Never use `userId`, `tenantId`, `plan`, or `apiKey` from query parameters or request bodies as primary keys. Clients could spoof those values to consume another user's bucket or create unlimited new buckets. Extract the principal from Spring Security, map it to internal IDs, and verify tenant membership on the server.

IP limits are useful pre-authentication to curb bots and traffic spikes, but should not be the sole limit: many legitimate users may share NAT, while attackers can rotate IPs. When running behind a proxy, trust `Forwarded`/`X-Forwarded-For` only from allowlisted proxies; never trust headers sent directly by clients.

### 3. Placing Limits Across Multiple Layers

| Layer | Controls to Enforce | Why This Layer Is Needed |
| --- | --- | --- |
| CDN / WAF / API Gateway | Request rate, IP reputation, payload byte limits, burst limits | Drop abusive traffic before it reaches the application |
| Spring Security / Controller | Authentication, authorization, request validation, per-user limits | Bind limits to real identities and endpoints |
| Application service | Token estimation, model allowlists, cost reservation, quotas, and concurrency | Knows how many resources this specific request will consume |
| Spring AI / Provider adapter | Output token caps, timeouts, retries, provider rate limits | Cut costs and manage upstream provider constraints |
| Billing / Operations | Spending caps, alerts, kill switches, usage reconciliation | Detect budget overruns and respond to incidents |

A gateway does not know the exact prompt token count after the application adds system messages, chat history, RAG context, and tool schemas. The application service must enforce token/cost controls after assembling the request plan. Upstream provider limits also do not replace per-user or per-tenant product quotas.

### 4. Rate Limiting with Token Bucket

Token Bucket is a common rate-limiting algorithm. A bucket holds at most `capacity` tokens and refills at `refillRate` tokens per second. Each request consumes a number of tokens. If the bucket lacks sufficient tokens, the request is rejected or delayed.

Suppose:

- `capacity = 20`: allows bursts up to 20 requests.
- `refillRate = 5`: the bucket refills 5 tokens per second.
- `requestedTokens = 1`: each request consumes 1 token.

When full, a user can send 20 requests rapidly; afterward, the sustained rate settles at roughly 5 requests/second. To weight expensive operations higher, set a larger `requestedTokens`, while still enforcing token/cost quotas at the application layer.

"Token" in Token Bucket refers to the rate-limiting algorithm's tokens, not LLM text tokens. The two concepts are independent.

### 5. Rate Limiting in Spring Cloud Gateway

Spring Cloud Gateway provides the `RequestRateLimiter` filter and a Redis RateLimiter based on Token Bucket. Example AI route configuration with burst 10 and replenish rate 5 requests/second:

```yaml
spring:
  cloud:
    gateway:
      server:
        webflux:
          routes:
            - id: ai-chat
              uri: http://ai-service:8080
              predicates:
                - Path=/api/ai/**
              filters:
                - name: RequestRateLimiter
                  args:
                    key-resolver: "#{@authenticatedUserKeyResolver}"
                    redis-rate-limiter.replenishRate: 5
                    redis-rate-limiter.burstCapacity: 10
                    redis-rate-limiter.requestedTokens: 1
```

Gateway's Redis RateLimiter requires the Redis reactive starter. When the bucket has insufficient tokens, the filter returns HTTP `429 Too Many Requests` by default. Route property names above belong to Spring Cloud Gateway Server WebFlux 5.x; if using another release train, verify the corresponding property structure.

`KeyResolver` should read the authenticated principal rather than reading a user ID from request parameters:

```java
import java.security.Principal;

import org.springframework.cloud.gateway.filter.ratelimit.KeyResolver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class GatewayRateLimitConfiguration {

    @Bean
    KeyResolver authenticatedUserKeyResolver() {
        return exchange -> exchange.getPrincipal()
            .map(Principal::getName)
            .filter(name -> !name.isBlank());
    }
}
```

In production, map the principal to a stable internal user/tenant ID. If no principal exists, reject by default or apply a strict anonymous bucket; never let all unauthenticated requests share a single key that is easy to exhaust.

The gateway rate limiter protects request frequency. It does not inspect prompt tokens, output tokens, or model costs. Add controls in the application service.

### 6. Limits by Endpoint and Task Type

Never apply identical limits across every AI endpoint:

| Endpoint / Task | Recommended Policy |
| --- | --- |
| Short chat | Moderate request rate, low input/output token caps |
| Document analysis | Lower request rate, page/byte limits, and context token caps |
| Multi-candidate generation | Cap candidate count and allocate separate budget |
| Image/audio/video generation | Cap task counts, dimensions, and per-modality cost |
| Tool calling / agent loops | Cap iteration count, tool call count, and total task duration |
| Streaming | Cap concurrent streams, maximum duration, and total output tokens |
| Embeddings / batch | Cap batch item count and total input tokens |

A batch containing 100 questions must not be billed or rate-limited like a single cheap request. Calculate total operations and tokens before processing; cap both batch size and endpoint call frequency.

### 7. Limiting Input Size Before Building Prompts

Input tokens comprise more than the user's raw text:

- System and developer instructions.
- User messages and conversation history injected into context.
- RAG documents, text extracted from PDFs, or web content.
- Tool definitions, JSON Schemas, and related metadata.
- Images, audio, video, or other modalities according to provider usage rules.

The application must bound each component as well as total context. For instance: cap question character length, history message count, RAG chunk count, PDF page count, image count, total media bytes, and tool description length. Never cap only the `question` string while ignoring server-added context.

Pre-request token counts are typically estimates. Use a model-appropriate tokenizer when available; otherwise use conservative estimates with safety headroom. After receiving the response, reconcile against actual provider usage metadata.

### 8. Capping Output Tokens on Requests

Output is usually the easiest component to bound via model options. Set `maxTokens` or the provider equivalent according to the use case:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model("gpt-4.1-mini")
    .maxTokens(800)
    .temperature(0.2)
    .build();

String answer = chatClient.prompt()
    .options(options)
    .user(question)
    .call()
    .content();
```

This is an OpenAI-specific example; option names and caps depend on the model/API. Some models/providers use different field names or impose separate output token limits. Never accept `maxTokens` from the client and forward it verbatim to the provider. The server must clamp values per policy and reject attempts to exceed the application's hard cap.

Output caps control generation length, but do not replace input caps, request rate limits, or budgets. A request with 50,000 input tokens and 800 output tokens can still be expensive.

### 9. Limiting Model Calls Within a Single Task

A single `ChatClient` call can trigger multiple model invocations due to tool calling, structured output correction, retries, or agent workflows. Therefore, bound:

- Maximum tool-calling iterations.
- Tool calls per iteration and total tool calls.
- Candidate count generated per prompt.
- Structured output repair attempts.
- Provider retry attempts.
- Number of models invoked in a workflow.
- Maximum duration and step count for agents.

Without bounds, a tool can return instructions causing the model to keep calling tools indefinitely, or a workflow can repeat the same step. Iteration limits must be enforced in the orchestration layer rather than relying solely on prompt instructions like "do not call too many times".

### 10. Limiting Concurrent Requests

Rate limits control frequency over time; concurrency limits control simultaneous in-flight executions. A tenant sending 5 requests/minute can still accumulate heavy load if each request holds connections and memory for 3 minutes.

Apply concurrency limits across:

- System-wide and per-instance.
- Tenant/user.
- Provider/model.
- Task type, especially media or long-running tasks.
- Open active streams.

Within a single instance, a semaphore or bulkhead can cap concurrent calls. Across multiple pods, use a distributed limiter or shared quota queue; an in-JVM semaphore protects only one process. When slots are full, return `429`/`503` or enqueue into a bounded queue and return a job ID.

Never create unbounded queues. Queues need length limits, maximum wait times, and stale-task eviction policies. Always release slots when requests complete, fail, or are canceled by clients.

### 11. Estimating Cost Before Calling the Model

For models priced by input/output tokens, estimate cost as:

\[
\text{cost} = \frac{I \times P_i + O \times P_o}{1{,}000{,}000}
\]

Where:

- `I`: estimated input tokens.
- `O`: maximum permitted output tokens.
- `P_i`: input price per million tokens.
- `P_o`: output price per million tokens.

This is an estimate for token-priced models as illustrated; it is not a universal formula for every modality. Images, audio, video, prompt caching, reasoning tokens, or external tools/services may be billed using different units. Maintain versioned pricing tables with explicit units per provider/model and update them when providers change pricing.

When input/output prices are stored in USD per million tokens, use decimal/fixed-point arithmetic during billing calculations to avoid floating-point rounding errors. Never use frontend-estimated costs as the basis for deducting quotas.

### 12. Reserve Budget First, Reconcile Afterward

Deducting budgets only after receiving a response introduces a race condition: multiple concurrent requests can all see sufficient remaining budget and call the model simultaneously. A safer pattern:

1. Estimate the request's maximum cost from input size and output cap.
2. Atomically reserve that amount against user, tenant, and global budgets.
3. If budget is insufficient, reject before calling the provider.
4. Once the response arrives, read actual usage and calculate actual cost from the applicable pricing table.
5. Reconcile: record actual cost and refund any unused reservation amount.
6. If the request fails or is canceled, resolve the reservation per billing policy; never assume every error incurs zero cost.

Reservations need an ID/idempotency key and states such as `RESERVED`, `SETTLED`, `RELEASED`, and `EXPIRED`. Reserve/reconcile operations must be atomic in the database or via Redis scripts/transactions so two requests cannot collectively overspend the budget. If the provider may have processed the request prior to a timeout, reconcile against usage or billing before releasing the full reservation.

An application interface can make this lifecycle explicit:

```java
import java.math.BigDecimal;

public interface AiBudgetLedger {

    BudgetReservation reserve(
        String tenantId,
        String userId,
        BigDecimal maximumCost,
        String idempotencyKey
    );

    void settle(BudgetReservation reservation, BigDecimal actualCost);

    void markPendingReconciliation(
        BudgetReservation reservation,
        String reason
    );

    void release(BudgetReservation reservation);
}

public record BudgetReservation(String id, BigDecimal reservedCost) {}
```

This is an application-defined interface, not a Spring AI API. `reserve(...)` must check and deduct spending capacity in a single atomic operation; if budget is insufficient, throw a domain exception and never call the model. `idempotencyKey` prevents the same request from reserving budget multiple times on client retries.

Example orchestrating a single call:

```java
BudgetReservation reservation = budgetLedger.reserve(
    tenantId,
    userId,
    estimatedMaximumCost,
    requestId
);

try {
    ChatResponse response = chatClient.prompt()
        .user(question)
        .call()
        .chatResponse();

    Usage usage = response.getMetadata().getUsage();
    if (usage == null
            || usage.getPromptTokens() == null
            || usage.getCompletionTokens() == null) {
        budgetLedger.markPendingReconciliation(
            reservation, "Provider did not return complete usage metadata");
    }
    else {
        BigDecimal actualCost = pricingService.calculate(
            modelId,
            usage.getPromptTokens(),
            usage.getCompletionTokens()
        );
        budgetLedger.settle(reservation, actualCost);
    }

    return response;
}
catch (ProviderOutcomeUnknownException exception) {
    // When uncertain whether the provider processed the request, hold the
    // reservation for reconciliation rather than refunding immediately.
    budgetLedger.markPendingReconciliation(reservation, "Provider outcome unknown");
    throw exception;
}
```

`pricingService`, `budgetLedger`, and `ProviderOutcomeUnknownException` are application components. In production code, classify errors so `release(...)` is called only when you are certain the request was never sent or billed. For post-send timeouts, outcome may be uncertain; hold the reservation temporarily and reconcile with provider billing to avoid quota overruns. Errors guaranteed to incur zero provider usage can release the reservation per policy.

### 13. Quotas by User, Tenant, and System-Wide

Products typically need multiple budget tiers:

| Scope | Purpose | Example |
| --- | --- | --- |
| User | Prevent one account from exhausting group quota | 100,000 tokens/day/user |
| Tenant / organization | Cap customer consumption | 5 million tokens/month/tenant |
| Plan / subscription | Enforce tier entitlements | 2,000 requests/month on Basic plan |
| Provider/model | Control spend per upstream | \$100/day for premium models |
| Global | Protect overall cost and system stability | \$1,000/day across the product |

A request proceeds only if all relevant quota tiers have remaining capacity. When a user hits a personal quota, do not deduct from the tenant quota if the request was not sent. When accepted, reserve across scopes atomically or use compensating actions if one reservation step fails.

### 14. Reading Token Usage from ChatResponse

Spring AI exposes `ChatResponseMetadata` with `Usage` and `RateLimit`. When using `ChatClient`, retrieve `ChatResponse` to read metadata:

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

ChatResponse response = chatClient.prompt()
    .user(question)
    .call()
    .chatResponse();

Usage usage = response.getMetadata().getUsage();
if (usage != null) {
    Integer promptTokens = usage.getPromptTokens();
    Integer completionTokens = usage.getCompletionTokens();
    Integer totalTokens = usage.getTotalTokens();
}
```

`promptTokens` represents input tokens, `completionTokens` represents output tokens, and `totalTokens` is the reported total. Names and granularity are standardized, though a provider/model may omit some fields. Check that `response`, metadata, and usage are non-null before recording; if absent, record `UNKNOWN` or mark for reconciliation instead of defaulting to 0.

With tool-calling loops, Spring AI 2.1.0 notes that usage in the final response may represent cumulative usage across all model calls in the same exchange. Avoid adding per-iteration usage again if the final response already reports the cumulative total, or reporting will double-count tokens.

### 15. Reading Provider Rate Limit Metadata

`ChatResponseMetadata.getRateLimit()` can expose limits and remaining capacity reported by the provider:

```java
import java.time.Duration;

var rateLimit = response.getMetadata().getRateLimit();

Long requestsRemaining = rateLimit.getRequestsRemaining();
Long tokensRemaining = rateLimit.getTokensRemaining();
Duration requestsReset = rateLimit.getRequestsReset();
Duration tokensReset = rateLimit.getTokensReset();
```

This reflects the provider account's quota/rate limit, not your product's user quota. Spring AI exposes only headers/metadata supported by the provider implementation. If unavailable, `getRateLimit()` may return `EmptyRateLimit` whose accessors return 0; check `instanceof EmptyRateLimit` to distinguish "provider did not supply data" from "remaining quota is actually 0".

Provider metadata helps update dashboards, alerts, or routing decisions. Never rely solely on post-response metadata for admission control on incoming requests; the application still needs its own rate limits and budgets before calling the provider.

### 16. Returning Errors When Limits Are Exceeded

Choose HTTP statuses and messages matching the cause:

| Scenario | Recommended HTTP Status | Client Behavior |
| --- | --- | --- |
| Request rate exceeded | `429 Too Many Requests` | Wait per `Retry-After`, back off |
| Token/input exceeds hard cap | `413 Payload Too Large` or `400 Bad Request` | Shrink input or split data |
| User/tenant quota exhausted | `429` or custom business code per API contract | Wait for next quota period or upgrade plan |
| Global budget tripped | `503 Service Unavailable` or product status code | Retry after service reopens |
| Concurrency full | `429` or `503` | Retry later with backoff |
| Provider rate limit | Map to `429`/`503` per upstream error | Honor `Retry-After` if present |

When the retry window is known, return a `Retry-After` header. Never expose details about other tenants' quotas or global system budgets to unauthorized users.

### 17. Preventing Rate Limit and Quota Bypasses

Common implementation mistakes:

- Limiting solely by IP while ignoring authenticated users/tenants.
- Using client-supplied user IDs or tenant IDs as rate-limit keys.
- Limiting the chat endpoint while leaving batch, regenerate, upload, or streaming endpoints unprotected.
- Keeping per-pod in-memory counters, allowing users to bypass limits by distributing requests across pods.
- Layering retries at multiple tiers, causing exponential amplification of provider calls.
- Omitting tool loops, multi-candidate generation, or RAG retrieval from budgets.
- Checking budgets only after responses arrive without pre-reserving.
- Allowing clients to pick premium models or raise `maxTokens` arbitrarily.
- Automatic SSE reconnects re-issuing new AI requests and incurring duplicate charges.

Limits must be enforced across every cost-bearing entry point. Use shared stores across instances, idempotency keys for retryable tasks, and audit logs to detect anomalous patterns.

### 18. Preventing Abuse with Streaming and Agent Workflows

Streaming and agents exhibit distinct consumption patterns:

- Cap active open streams per user, tenant, and system-wide.
- Enforce maximum duration and maximum output tokens per stream.
- Cancel upstream requests on client disconnect when transport supports it.
- Never automatically re-invoke the model on browser reconnect without tracking a request/job ID.
- Cap agent steps, tool calls, and loop iterations.
- Cap parallel requests issued by tools.
- Set dedicated timeouts and budgets for billable tools.
- Track cumulative usage across the entire workflow, not just the final model call.

A slow stream still holds connections and resources. Therefore, concurrency and maximum duration limits matter even when token rates are low.

### 19. Protecting Multimodal Costs

For images, audio, video, and PDFs, byte size does not equal model cost. A small image may be tiled into many patches; a multi-MB PDF may contain hundreds of pages; long audio may be billed by duration or audio tokens. Bound:

- Image count, total pixels, and resolution.
- PDF page count and number of pages rendered/sent to the model.
- Audio duration, codec, and sample rate.
- Video duration, frame rate, and extracted frame count.
- Total request size and total modalities per turn.
- Media conversion count and internal processing cost.

Estimate costs using pricing tables specific to the model/provider and modality. When exact estimation is impossible, use conservative reserves or reject request types lacking explicit cost policies.

### 20. Configuring Provider Budgets and Billing Alerts

Application quotas cannot cap charges incurred by the provider if an API key leaks or an unguarded path bypasses quotas. Add controls at the provider account level:

- Use separate projects, organizations, or API keys per environment.
- Issue least-privilege keys and rotate them when exposure is suspected.
- Configure hard spending limits when supported by the provider.
- Set billing alerts at 50%, 75%, 90%, and 100% budget thresholds.
- Isolate expensive models onto keys separate from routine tasks when possible.
- Monitor usage by key/project/model to spot sudden spikes.
- Maintain a kill switch to pause expensive tasks or premium models.

Billing alerts are usually not hard caps and can lag behind real-time usage. Never treat alerts as the sole mechanism to prevent cost overruns.

### 21. Observability and Anomaly Detection

Track the following metrics by user/tenant/model/endpoint over time windows:

| Metric | Signal to Watch |
| --- | --- |
| Request count | Sudden spikes or sustained polling by one user |
| Input/output tokens | Unusually long prompts or outputs consistently hitting caps |
| Estimated/actual cost | Large variance or approaching forecasted budget |
| `429` / `413` / quota rejections | Clients repeatedly probing limits |
| Concurrent requests/streams | Single tenant consuming most capacity |
| Tool calls / agent steps | Abnormal loops or fan-out |
| Retry count | Prolonged upstream errors or retry storms |
| Provider rate limit remaining | Approaching upstream account RPM/TPM ceilings |

Logs should retain only IDs, models, token counts, estimated amounts, and sanitized error codes. Never record API keys, full prompts, or personal data in metrics logs. On dashboards, distinguish estimated figures, provider-reported figures, and reconciled billing data.

### 22. Testing Rate Limits, Token Caps, and Budgets

Tests must verify both happy paths and bypass attempts:

| Scenario | Expected Outcome |
| --- | --- |
| Request within limits | Accepted and reserves budget |
| Burst exceeding bucket | Excess requests rejected with `429` |
| Spoofed user ID in body | Does not switch buckets because key comes from server principal |
| Prompt exceeding input cap | Rejected before calling provider |
| Client requests excessive output tokens | Server clamps or rejects per policy |
| Insufficient budget | Provider is not called; no new usage recorded |
| Two concurrent requests reserve together | Cannot collectively overspend quota due to atomic operation |
| Provider returns usage | Reservation reconciles with actual usage |
| Provider omits usage | Marked as missing data and queued for reconciliation |
| Tool loop exceeds limit | Workflow halts before issuing extra model calls |
| Multi-instance deployment | Rate limits stay consistent across pods |
| Client reconnects stream | Does not unintentionally spawn a new billable request |

Unit tests should mock clocks, quota stores, and provider responses to verify token buckets, budget reservations, and reconciliation. Integration tests should run concurrent requests across multiple instances or shared Redis to verify distributed limits. Never generate heavy load against real billable APIs.

### 23. Implementation Checklist

- [ ] Rate limits keyed by authenticated user/tenant/API key.
- [ ] Edge IP/WAF limits configured with trusted proxy header handling.
- [ ] Separate limits for chat, batch, upload, streaming, and tool workflows.
- [ ] Caps enforced on bytes, item counts, media, input tokens, and output tokens.
- [ ] Token estimates account for system prompts, history, RAG context, and tool schemas.
- [ ] Concurrency limits and bounded queues in place.
- [ ] Models and `maxTokens` allowlisted/clamped on the server.
- [ ] Cost estimation implemented per model/provider/modality.
- [ ] Budget reserved atomically before calling the model.
- [ ] Post-response reconciliation against usage metadata, including missing-usage handling.
- [ ] Provider `RateLimit` metadata monitored where supported.
- [ ] Retries, tool calls, candidates, and agent loops all bounded.
- [ ] Provider spending limits, billing alerts, and kill switch configured.
- [ ] `429`/`413`/`503` returned with appropriate `Retry-After`.
- [ ] Bypasses, concurrency, multi-instance behavior, and budget race conditions tested.

### References

- [Spring AI 2.1.0 — Chat Response Metadata, Usage, and RateLimit](https://docs.spring.io/spring-ai/reference/api/usage-handling.html)
- [Spring Cloud Gateway 5.0 — RequestRateLimiter and Redis Token Bucket](https://docs.spring.io/spring-cloud-gateway/reference/spring-cloud-gateway-server-webflux/gatewayfilter-factories/requestratelimiter-factory.html)
- [OWASP API Security Top 10 — API4:2023 Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/)
- [OWASP Web Security Testing Guide — API Rate Limiting and Resource Consumption](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/16-API_Testing/06-API_Rate_Limiting_and_Resource_Consumption/)

### Summary

Preventing AI abuse requires combining request rate limits, token caps, periodic quotas, spend budgets, and concurrency limits. A gateway Token Bucket stops request bursts; the application service estimates input/output costs, reserves budget prior to calling the model, and reconciles against actual usage from `ChatResponseMetadata`. The server must resolve user/tenant from authenticated principals, bound batching, streaming, tool loops, and modalities, and configure provider spending alerts. Combining bypass, race-condition, and multi-instance testing reduces the risk of DoS, quota exhaustion, and unexpected billing spikes.

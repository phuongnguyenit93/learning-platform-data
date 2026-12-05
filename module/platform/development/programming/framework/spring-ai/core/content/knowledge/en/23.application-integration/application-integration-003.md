# Synchronous HTTP Integration When It Fits Application Needs

In the **SPRING_AI_CORE** module, a Spring Boot application can expose an HTTP endpoint that receives a request from a client, calls a model through `ChatClient`, and returns the result in the same HTTP response. This is synchronous integration: the client waits until the application obtains the final result or an error. For a short question, a brief summary, or a classification task with predictable execution time, this model is straightforward and integrates cleanly with existing REST APIs.

A `ChatClient.call()` invocation is a synchronous operation and can hold the request thread for the entire duration of the provider call. Therefore, choose a synchronous endpoint based on latency, duration, concurrency limits, and load capacity. Long-running tasks, tasks needing progress updates or streaming, or tasks that may exceed HTTP timeouts usually fit better with another pattern such as streaming or background processing.

After this lesson, you will be able to:

- Describe the synchronous HTTP request/response flow through Spring MVC and `ChatClient`.
- Design request/response DTOs and endpoints suited for short AI tasks.
- Structure controllers, services, and `ChatClient` configuration using dependency injection.
- Set consistent timeouts and deadlines across provider, application, gateway, and client.
- Control concurrency, rate limits, retries, and costs for synchronous requests.
- Map provider errors to safe, actionable HTTP statuses.
- Distinguish synchronous Spring MVC from reactive WebFlux when model calls are blocking.
- Test and observe endpoints without depending on a fixed model answer.

## 1. When Should You Use Synchronous HTTP?

In the synchronous model, the client sends a request and holds the connection open waiting for the result. The application invokes the model, receives the full response, performs required checks, and returns a single HTTP response.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant W as Spring MVC controller
    participant S as Application service
    participant M as ChatClient / provider
    C->>W: POST /api/assistant/answers
    W->>W: Validate request and authorize
    W->>S: answer(question)
    S->>M: prompt().call()
    M-->>S: ChatResponse
    S->>S: Validate and map result
    S-->>W: Answer DTO
    W-->>C: 200 OK + JSON
```

Synchronous HTTP is usually a good fit when:

- The task has small input and relatively short output.
- Processing time reliably stays within client and infrastructure timeout limits.
- The user needs a final answer immediately within the current interaction.
- There is no need to stream progress or incremental chunks while the model generates content.
- The backend can bound concurrent requests and token budgets.

Suitable examples include explaining a concept, classifying a question, summarizing a short paragraph, or generating an FAQ answer. A request that reads hundreds of documents, processes large files, performs multiple tool calls, or waits for human approval can take an unpredictable amount of time; consider moving it to a background job or a streaming protocol.

## 2. Comparing Three HTTP Integration Styles

| Style | How the Client Receives Results | When to Consider |
|---|---|---|
| Synchronous request/response | Waits for a single final response, e.g., `200 OK` with JSON. | Short tasks with clear time bounds. |
| Streaming | Receives chunks or events continuously over SSE/streaming response. | Long content, early display, or real-time progress. |
| Background processing | Receives `202 Accepted` with a job ID, then polls status/results. | Long tasks with multiple steps, retries, or durable processing needs. |

Do not turn a synchronous endpoint into an implicit queue by keeping HTTP connections open for long periods. If users may wait minutes or if tasks need retries independent of the client connection, design an explicit job lifecycle.

## 3. Designing the HTTP Contract

A synchronous endpoint should have clear request and response DTOs. Do not accept raw internal objects or let clients directly control the provider/model, system prompt, or cost-related options.

Example request:

```json
{
  "question": "Explain dependency injection in Spring with a short example."
}
```

Example response:

```json
{
  "requestId": "req-7f91a2",
  "answer": "Dependency injection is how Spring provides dependencies to an object..."
}
```

The request DTO can use Jakarta Bean Validation to constrain inputs before calling the model:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record AskRequest(
    @NotBlank
    @Size(max = 4000)
    String question
) {}
```

For these annotations to be enforced in Spring Boot, the project needs a Bean Validation implementation, typically added via `spring-boot-starter-validation`. `@Size(max = 4000)` limits string character length during validation; it does not equal 4,000 tokens. To control context windows or cost, enforce an additional token budget matching the tokenizer/model in use.

The response DTO should contain only information the client needs. You may include `requestId`, `status`, or selected public metadata. Never return API keys, raw provider responses, stack traces, system prompts, or unnecessary internal metadata.

## 4. Configuring ChatClient and Organizing Application Layers

Create `ChatClient` from `ChatModel` in Spring configuration, then inject it into the service. Example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient assistantChatClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
            .defaultSystem("""
                You are a technical assistant.
                Answer in English, concisely and accurately.
                If information is insufficient, state the limitations clearly.
                """)
            .build();
    }
}
```

Default system instructions are managed by the backend. If the application uses multiple models or policies, define separate beans and inject them with `@Qualifier`. Do not let an HTTP request arbitrarily pick any model or alter the application's system instructions.

Separate responsibilities by layer:

- **Controller:** receives HTTP requests, triggers validation, calls the service, and returns the response DTO.
- **Application service:** constructs prompts, calls `ChatClient`, validates results, and coordinates business logic.
- **Provider configuration:** configures models, credentials, timeouts, and options.
- **Exception handler:** translates internal errors into safe HTTP responses.

The controller should not assemble complex prompts, read secrets, or understand provider-specific schemas. The service should also avoid depending on `HttpServletRequest` when business logic does not need HTTP protocol details.

## 5. Writing a Service for Synchronous Model Calls

`ChatClient.call()` performs a synchronous invocation, and the response spec lets you read the content. A minimal service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class AssistantService {

    private final ChatClient chatClient;

    public AssistantService(
            @Qualifier("assistantChatClient") ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(String question) {
        return chatClient.prompt()
            .user(user -> user.text("""
                Answer the following question in English.
                If the question lacks context, state your assumptions clearly.

                Question: {question}
                """)
                .param("question", question))
            .call()
            .content();
    }
}
```

The method returns only once the model call completes or throws an error. If you need metadata such as model, usage, or finish reason, use `.chatResponse()` instead of `.content()` alone, then map the needed fields to an internal DTO. Do not pass the entire raw response through every layer if the controller only needs the final text.

In the example, the question is passed as a user message parameter. Never concatenate user data into system instructions. User-submitted content remains untrusted; enforce length limits, apply content policies, and never grant system access based solely on instructions inside a prompt.

## 6. Creating a Spring MVC REST Controller

The controller can return a `ResponseEntity` wrapping the response DTO:

```java
import java.util.UUID;

import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/assistant")
public class AssistantController {

    private final AssistantService assistantService;

    public AssistantController(AssistantService assistantService) {
        this.assistantService = assistantService;
    }

    @PostMapping("/answers")
    public ResponseEntity<AnswerResponse> answer(
            @Valid @RequestBody AskRequest request) {

        String answer = assistantService.answer(request.question());
        AnswerResponse response = new AnswerResponse(
            UUID.randomUUID().toString(), answer
        );
        return ResponseEntity.ok(response);
    }
}

public record AnswerResponse(String requestId, String answer) {}
```

This example uses Spring MVC and synchronous `ChatClient.call()`. In a real application, generate the request/correlation ID in a filter or interceptor before invoking the service so the same ID appears in logs, traces, and responses. The UUID in the example only illustrates the response contract.

For HTTP APIs, `POST` is appropriate because the question is in the request body, may be long, and should not appear in URLs or access logs. The endpoint must authenticate users and enforce permissions before calling the model.

## 7. Processing Flow from HTTP to Provider

A synchronous request typically passes through these steps:

1. **Receive request:** check body size, content type, authentication, and rate limits.
2. **Validate input:** verify required fields, lengths, data types, and user quotas.
3. **Authorize:** confirm the user has permission to use the feature and access data placed in the context.
4. **Build prompt:** combine backend-managed system instructions, user message, and filtered context.
5. **Call model:** `ChatClient.call()` waits for the provider to return a result.
6. **Validate output:** handle empty content, finish reasons, moderation, or structured output validation when required by the task.
7. **Map response:** return only API-allowed fields.
8. **Record telemetry:** duration, model/provider, usage, and status under the correlation ID.

Do not skip output validation just because the provider returned HTTP 200. HTTP 200 from the provider only indicates the API request succeeded at the protocol level; the content may still be truncated, fail schema validation, or violate business rules.

## 8. Timeouts and Deadlines Across Layers

A synchronous request can be time-bounded at several layers:

| Layer | Limit | What to Check |
|---|---|---|
| Application HTTP client calling provider | Connect, response/read, or client-specific timeout. | Exact property/API name depends on provider starter and HTTP client. |
| Application service | Overall deadline for the entire task, including validation and tool-call loops. | Keep total time within the endpoint's SLA. |
| Reverse proxy/API gateway | Upstream response wait timeout. | Gateway should not cut off requests before the application deadline. |
| Caller HTTP client | Wait timeout for final response. | Must exceed application limits plus response transfer time. |

Timing configuration can follow this general principle:

```text
Provider operation deadline
        <= Application request deadline
        < Gateway upstream timeout
        < Caller timeout
```

This is a reference relationship, not a rigid formula for every infrastructure setup. Leave headroom for validation, response mapping, and network transfer. If the application performs multiple tool calls or retries, the overall deadline must cover the entire loop rather than a single model call.

Provider-specific timeouts do not have one universal property across all starters. Check the documentation for your exact Spring AI version, provider integration, and HTTP client. Do not copy an unverified `spring.ai.*.timeout` property not confirmed in your project version.

If the application sets a timeout shorter than the provider's actual processing time, the client may receive an error while the provider continues processing. With blocking calls, whether a request is cancelled on the provider side depends on the HTTP client and implementation; a controller timeout does not automatically guarantee generation stopped or no cost was incurred.

## 9. Thread Resources and Concurrency

In Spring MVC, a synchronous request typically occupies a servlet thread while the service waits on `ChatClient.call()`. If each model call takes several seconds, high concurrency can exhaust the thread pool and slow down unrelated endpoints.

Control the following:

- Concurrent AI requests system-wide and per user.
- Servlet thread pool size and connection limits to the provider.
- Rate limits, token budgets, and prompt size limits.
- Bulkheads or semaphores to isolate AI load from other business flows.
- Queueing/rejection policies once the system reaches its concurrency limit.
- Circuit breakers or temporary shedding when the provider suffers prolonged failures.

Do not grow the thread pool indefinitely to compensate for a slow provider. Every request still consumes sockets, memory, context, and potentially cost. Under overload, returning `429 Too Many Requests` or `503 Service Unavailable` with appropriate retry guidance is much easier to control than letting thousands of requests queue up.

## 10. Spring MVC vs. WebFlux: Blocking Considerations

`ChatClient.call()` is a synchronous API. Using it in Spring MVC is a natural choice when both endpoint and service are designed as blocking, provided timeouts and concurrency are bounded.

If the application uses Spring WebFlux, do not invoke `.call()` directly on an event-loop thread. Blocking waits can stall the event loop and affect many other requests. Instead, you can:

- Use a reactive/streaming API supported by the integration when it fits the task.
- Offload blocking calls to a dedicated bounded scheduler/thread pool, such as `Schedulers.boundedElastic()` in a Reactor pipeline.
- Move long-running tasks to a background job.

Example offloading a blocking call:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> answer = Mono.fromCallable(
        () -> assistantService.answer(question))
    .subscribeOn(Schedulers.boundedElastic());
```

This example only moves the blocking operation off the event loop; it does not make the provider call non-blocking and does not replace concurrency limits, timeouts, or deadlines. Under high load, consider a dedicated bounded and monitored scheduler rather than sharing pools without limits.

## 11. Mapping Provider Errors to HTTP Responses

Do not return raw provider exceptions to clients. Classify errors and translate them into API statuses and error codes:

| Scenario | Usually Appropriate HTTP Status | Meaning for Client |
|---|---|---|
| Missing or invalid request | `400 Bad Request` | Fix input data. |
| Unauthenticated/unauthorized | `401` / `403` | Log in or check permissions. |
| Application quota/rate limit exceeded | `429 Too Many Requests` | Retry later as instructed. |
| Provider temporarily unavailable | `502 Bad Gateway` or `503 Service Unavailable` | Downstream dependency is failing. |
| Provider/app exceeded deadline | `504 Gateway Timeout` | Request did not finish within allowed time. |
| Output failed schema/business rules | `502 Bad Gateway` or appropriate domain error | Application could not deliver a valid result. |

Exact statuses depend on your application's API contract. For instance, moderation failures may return a custom business error code; `400` is not always appropriate because the user may have sent a well-formed request whose content was rejected by policy.

You can use `@RestControllerAdvice` to standardize errors:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(AiProviderTimeoutException.class)
    ProblemDetail handleProviderTimeout(AiProviderTimeoutException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.GATEWAY_TIMEOUT,
            "The AI model did not respond within the allowed time."
        );
        problem.setTitle("AI request timed out");
        problem.setProperty("code", "AI_PROVIDER_TIMEOUT");
        return problem;
    }
}
```

`AiProviderTimeoutException` is an internal application-defined exception or wrapper around a provider error. The handler returns only a safe message; technical details, provider response bodies, and stack traces are recorded in sanitized internal logs.

## 12. Retries and Idempotency

Retries can recover from transient network errors or rate limits, but in synchronous HTTP they must be bounded by deadlines and cost. Retrying a model call can generate different content and incur additional cost.

| Error | Usually Appropriate Handling |
|---|---|
| `400` from invalid request | Do not retry the same request. |
| `401`/`403` | Do not retry with the same credentials/permissions. |
| `429` | May retry after `Retry-After` if deadline and retry budget remain. |
| `5xx` or transient network errors | May retry within limits using backoff and jitter. |
| Timeout | Retry only if deadline remains and cost controls allow. |
| Policy failure or model refusal | Do not retry automatically just to hunt for a different answer. |

If a client resends the same HTTP request after a dropped connection, the application might inadvertently call the model again. For costly operations or operations that persist results, consider an `Idempotency-Key` or client-supplied request ID to detect duplicate requests. Scope stored states and results by user/tenant, never sharing keys across users or allowing cross-tenant access.

If the service invokes tools with side effects, idempotency becomes even more critical. Never retry a payment, notification, or data mutation without duplicate-execution protection in the business layer.

## 13. Security and Access Control

Before calling the model, the backend must authenticate the user and check feature permissions. If the prompt includes data from databases, documents, or internal systems, filter by tenant and current user permissions before putting data into the context.

Key principles:

- Keep API keys/provider credentials strictly in server-side secrets/configuration.
- Do not allow clients to pick arbitrary providers, models, or system prompts without an explicit allowlist.
- Limit question length, context size, token counts, and call counts.
- Treat user input, retrieved documents, and tool arguments as untrusted data.
- Do not place secrets or unnecessary data into prompts.
- Validate structured outputs and tool arguments before using them.
- Re-verify authorization at the moment side effects are executed.
- Mask PII and sensitive content in logs/traces.

System instructions are not a sole security boundary. Prompt injection can appear inside questions or documents; access controls must be enforced in backend code rather than relying on telling the model "do not disclose."

## 14. Observing a Synchronous Request

Attach a correlation ID when the HTTP request arrives and record operational fields:

- Request ID, tenant key, or feature type in accordance with logging policy.
- Provider/model and configuration version.
- Total request duration and provider call duration.
- Outcome: success, timeout, provider error, validation failure, or rejected.
- Retry count and error category triggering retries.
- Prompt tokens, generation tokens, and total tokens when supplied by the provider.
- Response ID, finish reason, and usage metadata when available.
- Output check outcomes, such as schema validation or moderation decisions.

Do not log full questions, system prompts, answers, `Authorization` headers, or API keys by default. Keep metric tags low-cardinality; never use emails, user IDs, request IDs, or prompt text as metric tags. Detailed identifiers can reside in protected logs/traces with appropriate retention limits.

For synchronous endpoints, track both provider wait time and total request time. If provider time rises while controller time does not, or vice versa, time may be spent in validation, queueing, databases, or mapping. Separate spans help pinpoint the real bottleneck.

## 15. Testing Synchronous Endpoints

Split testing across multiple layers:

| Test Type | Scope |
|---|---|
| Service unit test | Mock `ChatClient` or model wrapper; verify prompt/response mapping and error handling. |
| MVC slice test | Verify routes, JSON request/response payloads, Bean Validation, and HTTP statuses. |
| Integration test | Verify provider configuration, test credentials, timeouts, and real metadata. |
| Load/concurrency test | Measure latency percentiles, concurrent requests, thread pool behavior, and timeout rates. |
| Security test | Verify authentication, tenant isolation, rate limits, and non-leaking logs. |

Do not test a model by requiring a character-for-character match on its answer. Outputs are non-deterministic and can change across models/versions. Instead, verify structure, required constraints, classification labels, cited sources, validators, and behavior when data is missing.

Example MVC test mocking the service:

```java
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(AssistantController.class)
class AssistantControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    AssistantService assistantService;

    @Test
    void returnsAnswerForValidQuestion() throws Exception {
        when(assistantService.answer("What is a Spring bean?"))
            .thenReturn("A bean is an object managed by Spring.");

        mockMvc.perform(post("/api/assistant/answers")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"question":"What is a Spring bean?"}
                    """))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.answer")
                .value("A bean is an object managed by Spring."));
    }
}
```

This example uses `@MockBean` for Spring Boot versions providing that annotation; in newer versions, use the corresponding bean-override mechanism. Add tests for empty questions, oversized inputs, provider errors, timeouts, and unauthorized users. You do not need to call a real model to verify controller mapping.

## 16. Common Pitfalls

| Symptom | Possible Cause | Remedy |
|---|---|---|
| HTTP requests wait too long | Slow model/provider processing or missing deadlines. | Set per-layer timeouts and consider streaming/background jobs. |
| Servlet threads exhausted under load | Many blocking requests waiting on the model. | Enforce concurrency limits, bulkheads, rate limits, and capacity planning. |
| WebFlux stalls | Calling `ChatClient.call()` on the event loop. | Offload to a bounded scheduler or use a suitable reactive API. |
| Client times out while provider keeps working | Cancellation not propagated to provider or mismatched layer timeouts. | Verify cancellation, HTTP client settings, and deadlines. |
| Retries inflate costs | Repeatedly calling the model after timeouts/5xx errors. | Bound retries, backoff, deadlines, and enforce idempotency. |
| Clients receive stack traces/provider payloads | Exceptions bubble straight through the controller. | Map exceptions to safe, sanitized error responses. |
| Prompt injection leaks context | Backend relies on the prompt for access control. | Filter data by permissions and enforce tool checks in backend code. |
| `200` response has unusable content | Missing checks on finish reason, schema, or moderation. | Validate results before returning responses. |

## 17. Pre-Production Checklist for Synchronous Endpoints

- [ ] The task is short enough and has predictable processing duration.
- [ ] Request/response DTOs enforce size limits and validation.
- [ ] The controller only orchestrates; model invocation logic lives in the service.
- [ ] `ChatClient` is configured server-side and injected via Spring.
- [ ] Authentication, authorization, and tenant filtering run before model invocation.
- [ ] Provider timeouts and application deadlines are defined.
- [ ] Gateway/client timeouts are ordered with appropriate headroom.
- [ ] Concurrency, rate limits, token budgets, and queue limits are enforced.
- [ ] `ChatClient.call()` never runs on a WebFlux event-loop thread.
- [ ] Retries apply only to eligible errors and are bounded by the deadline.
- [ ] Idempotency is implemented where clients may retry requests or tasks have side effects.
- [ ] Exceptions map to safe HTTP statuses and error codes.
- [ ] Outputs are validated before returning or performing business actions.
- [ ] Logs/traces carry correlation IDs without secrets or sensitive content.
- [ ] Unit tests, MVC tests, integration tests, and load/concurrency tests are in place.
- [ ] A streaming or background job plan exists for long-running tasks.

Synchronous HTTP is a straightforward way to integrate AI when tasks are short, time-bounded, and users need the final result within a single request. With Spring MVC, `ChatClient.call()` fits naturally inside a service; for reliable operation, the application must manage timeouts, threads, concurrency, retries, error handling, and security end-to-end from client to provider. When tasks run long or require incremental delivery, switch to streaming or background processing with a dedicated API contract.

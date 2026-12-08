# Calling Models via DashScope from Java Applications

> **Chapter:** AI and Machine Learning  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Building a Java/Spring Boot application that calls models on Alibaba Cloud Model Studio (DashScope), then deploying it securely on ECS or Container Service for Kubernetes (ACK).

## 1. Why Does a Java Application Need DashScope?

In enterprise applications, AI requirements typically appear in steps where data already exists: summarizing customer support tickets, classifying requests, extracting information from documents, assisting with knowledge search, generating product descriptions, or explaining system alerts. A Java application receives an HTTP request, validates permissions and input data, calls the model through an API, and then verifies and returns the result to the user.

**DashScope** is the model invocation interface of Alibaba Cloud Model Studio. Learners in the **CLOUD_PROVIDERS_ALIBABA** module have already covered the Alibaba Cloud platform from accounts, RAM, VPC, ECS, OSS, and databases to containers and monitoring; here we connect those components with model inference capabilities. For example: a Spring Boot backend running on ACK reads support ticket content from a database, calls Qwen over HTTPS, saves a draft reply, and records token consumption.

This lesson focuses on **calling managed models via API**; it is not a guide to training your own models or provisioning GPU clusters. After completing this lesson, you will be able to:

1. Distinguish between the DashScope native protocol and the OpenAI-compatible protocol of Model Studio.
2. Create an API Key for the right workspace/region, configure the endpoint, and test calls over HTTP.
3. Integrate Java 17 and Spring Boot with Qwen models, reading response content and token usage.
4. Understand streaming, multi-turn conversations, structured outputs, and API limits.
5. Design timeouts, retries, key security, observability, cost control, and deployment on Alibaba Cloud.

~~~mermaid
flowchart LR
    U["User / client"] --> API["Spring Boot REST API"]
    API --> VAL["Authentication, input validation, quota"]
    VAL --> GW["DashScope gateway (Java)"]
    GW -->|"HTTPS + API Key"| MS["Alibaba Cloud Model Studio / Qwen"]
    MS -->|"answer + usage + request id"| GW
    GW --> OBS["Metrics / logs / tracing"]
    GW --> API
    API --> U
~~~

**Key takeaway:** models return AI-generated content, which can be wrong or vary between calls. The application must validate inputs, bound costs, verify outputs, and decide whether that content is allowed to affect business state.

## 2. Two Protocols for Calling Models from Java

Model Studio provides two common integration approaches. Both make requests over HTTPS, but **the API paths and payload structures differ**.

| Criterion | OpenAI-compatible Chat Completions | DashScope native |
|---|---|---|
| Base path | /compatible-mode/v1/chat/completions | /api/v1/services/aigc/text-generation/generation (for the corresponding text API) |
| Conversation input | messages with role/content at the top level | model, input.messages, parameters depending on operation |
| Java library | java.net.http, Spring RestClient, or compatible SDK | DashScope Java SDK or HTTP client |
| Output | choices[].message.content, usage | output.choices, usage in native structure |
| Streaming | stream=true, receiving SSE events | Java SDK streamCall or native streaming header/parameter |
| When to choose | Applications wanting a standard chat interface and easy client portability | Need DashScope-specific features or native examples from Model Studio docs |

In this lesson, the **main Spring Boot example** uses the OpenAI-compatible protocol because its structure is simple, easy to inspect, and requires no specialized AI SDK. A later section includes a **native DashScope Java SDK** example so you know how to switch when you need protocol-specific capabilities.

**Do not mix URLs:** if using the compatible API, the URL must end with /compatible-mode/v1 before appending /chat/completions. If using the native SDK, the base URL ends with /api/v1. Sending one protocol's payload to the other protocol's endpoint usually results in a 400 or 404.

### 2.1. Endpoints by Region and Workspace

For Model Studio workspace-specific endpoints, reference URLs include:

| Region | Base URL for OpenAI-compatible |
|---|---|
| Singapore | https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1 |
| China (Beijing) | https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/compatible-mode/v1 |
| US (Virginia) | https://{WorkspaceId}.us-east-1.maas.aliyuncs.com/compatible-mode/v1 |
| Hong Kong (China) | https://{WorkspaceId}.cn-hongkong.maas.aliyuncs.com/compatible-mode/v1 |
| Japan (Tokyo) | https://{WorkspaceId}.ap-northeast-1.maas.aliyuncs.com/compatible-mode/v1 |

Replace **{WorkspaceId}** with your actual workspace ID in Model Studio. Depending on the time and region, supported models and endpoints may vary; check the documentation applicable to your workspace. Some legacy DashScope domains may still work, but Model Studio documentation recommends using workspace-specific endpoints. For Frankfurt (Germany), the API docs also list an endpoint in the form eu-central-1.maas.aliyuncs.com; verify model availability before selecting it.

**API Keys are bound to a region.** A key created in Singapore cannot be used arbitrarily with the Beijing endpoint. If the workspace is a sub-workspace, the model must also be granted invocation permissions in that workspace. Region address, model permissions, and model catalog must be verified together.

### 2.2. Choosing a Model

Examples use **qwen-plus** as an illustrative model name commonly used for text tasks. Confirm that the model is currently supported in your chosen region, workspace, and protocol, because model names, releases, context windows, streaming support, and special features can change.

Workload categories:

- Answering, classifying, summarizing text: a language model supporting text/chat, such as Qwen.
- Multimodal images and documents: a model with vision capability and the corresponding content structure.
- Strict data extraction: a model supporting structured output, paired with JSON Schema validation on the Java side.
- Applications needing low latency or low cost: benchmark candidate models on your actual workload; do not draw conclusions from the model name alone.

Do not assume every model on Model Studio supports both protocols or identical parameters.

## 3. Preparing Accounts, Keys, and Environment

### 3.1. Prerequisites

You need an Alibaba Cloud account with Model Studio access, an activated workspace, billing/quota enabled, and an API Key created in the **right region**. This is a **Model Studio API Key** in the form of a single secret string, distinct from the RAM AccessKeyId/AccessKeySecret pair used to call Alibaba Cloud OpenAPI.

Setup steps:

1. Choose the Model Studio region matching your deployment requirements, data residency rules, model availability, and network latency.
2. In Model Studio, open the API Key management page; select the workspace and create a key with the required permissions.
3. Store the key in a secret manager. Do not place keys in source code, Dockerfiles, URLs, repositories, screenshots, or logs.
4. Retrieve the Workspace ID and configure the workspace-specific base URL for the same region.
5. Select a supported model and verify quotas, pricing policies, and network access requirements.

Environment variables used in this lesson:

| Variable | Sample value | Role |
|---|---|---|
| DASHSCOPE_API_KEY | Secret value obtained from Model Studio | Authorization Bearer |
| DASHSCOPE_BASE_URL | https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1 | Base URL for compatible API |
| DASHSCOPE_MODEL | qwen-plus | Model to invoke |
| DASHSCOPE_NATIVE_BASE_URL | https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/api/v1 | Only for native Java SDK examples |

For development environments, put variables into your IDE run configuration or terminal secrets; for ECS/ACK environments, configure them via a secret manager or Kubernetes Secret. Never store real key values in application.yml or commit a .env file to Git.

### 3.2. Testing the API with curl

The following example assumes you have exported **DASHSCOPE_API_KEY** and **DASHSCOPE_BASE_URL** in your shell. It uses Bash/Linux/macOS syntax; PowerShell requires different variable syntax.

~~~bash
curl --request POST \
  --url "$DASHSCOPE_BASE_URL/chat/completions" \
  --header "Authorization: Bearer $DASHSCOPE_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "model": "qwen-plus",
    "messages": [
      {"role": "system", "content": "You are a technical assistant. Reply concisely in English."},
      {"role": "user", "content": "Explain the role of VPC on Alibaba Cloud in two sentences."}
    ],
    "stream": false
  }'
~~~

This is a **request that may incur charges** under Model Studio billing policies, even during testing. If using Windows PowerShell, you can use Invoke-RestMethod with a JSON Body and an Authorization header read from environment variables; PowerShell 5.1 also aliases curl to Invoke-WebRequest, so distinguish it from curl.exe.

An HTTP 200 response typically has the following abbreviated structure (content and token counts are illustrative only):

~~~json
{
  "id": "chatcmpl-example",
  "model": "qwen-plus",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "A VPC creates an isolated virtual private network to segment and manage resources ..."
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 48,
    "completion_tokens": 29,
    "total_tokens": 77
  }
}
~~~

Read the result from **choices[0].message.content** rather than treating the entire body as the answer. Use **usage** to track token consumption and **finish_reason** to detect stops caused by length limits or tool calling. Not all models are guaranteed to return the exact same set of fields; always handle missing/null fields.

## 4. Integrating with Spring Boot Using RestClient

Here is a business example: an application REST API receives a prompt from a client, calls qwen-plus, and returns text and token usage. Choose **Java 17 or later and Spring Boot 3.2+** for RestClient, using Spring Boot's Maven dependency management. You do not need to configure AWS/Aliyun RAM AccessKeys for this request because Model Studio authenticates via its own API Key.

### 4.1. Dependencies

A typical Spring Boot project needs these starters:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
~~~

This example assumes the project already uses the Spring Boot parent/BOM for version management. The web starter provides Jackson to deserialize JSON into JsonNode.

### 4.2. Writing the Model Gateway

Create **QwenService.java** in your application package:

~~~java
package com.example.ai;

import com.fasterxml.jackson.databind.JsonNode;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class QwenService {

    private final RestClient restClient;
    private final URI chatCompletions;
    private final String model;

    public QwenService(RestClient.Builder builder) {
        String baseUrl = requiredEnv("DASHSCOPE_BASE_URL");
        if (!baseUrl.startsWith("https://")
                || !baseUrl.endsWith("/compatible-mode/v1")) {
            throw new IllegalArgumentException("Invalid DASHSCOPE_BASE_URL");
        }

        this.chatCompletions = URI.create(baseUrl + "/chat/completions");
        this.model = System.getenv()
                .getOrDefault("DASHSCOPE_MODEL", "qwen-plus");

        HttpClient httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build();

        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(httpClient);
        factory.setReadTimeout(Duration.ofSeconds(45));

        this.restClient = builder
                .requestFactory(factory)
                .defaultHeader(
                        HttpHeaders.AUTHORIZATION,
                        "Bearer " + requiredEnv("DASHSCOPE_API_KEY"))
                .build();
    }

    public Answer ask(String prompt) {
        if (prompt == null || prompt.isBlank()) {
            throw new IllegalArgumentException("Prompt must not be blank");
        }

        Map<String, Object> body = Map.of(
                "model", model,
                "messages", List.of(
                        Map.of(
                                "role", "system",
                                "content", "You are a technical assistant. "
                                        + "Answer accurately and concisely."),
                        Map.of("role", "user", "content", prompt)),
                "stream", false
        );

        JsonNode root = restClient.post()
                .uri(chatCompletions)
                .contentType(MediaType.APPLICATION_JSON)
                .body(body)
                .retrieve()
                .body(JsonNode.class);

        if (root == null) {
            throw new IllegalStateException("Empty model response");
        }

        String answer = root.path("choices")
                .path(0)
                .path("message")
                .path("content")
                .asText(null);

        if (answer == null || answer.isBlank()) {
            throw new IllegalStateException(
                    "Missing answer content in choices[0]");
        }

        JsonNode usage = root.path("usage");
        return new Answer(
                answer,
                root.path("model").asText(model),
                usage.path("prompt_tokens").asInt(-1),
                usage.path("completion_tokens").asInt(-1)
        );
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable " + name);
        }
        return value;
    }

    public record Answer(
            String text,
            String model,
            int promptTokens,
            int completionTokens) {
    }
}
~~~

Design notes:

- RestClient issues a **POST**, serializes the Map to JSON, and reads the JSON response via Jackson.
- The URL, model name, and key are read from the environment so they can change per workspace without rebuilding the application.
- The 5-second connect timeout and 45-second read timeout are **illustrative values**: measure actual P95/P99 latency and select appropriate SLOs/timeouts.
- The class fails explicitly when response content is missing rather than assuming a valid choice is always present.
- Token counts of -1 indicate usage was absent from the response; do not interpret -1 as consumed tokens.
- This sample handles **text and non-streaming only**. Models with tool calls, reasoning outputs, or multimodal content need dedicated handling.

For production resilience, classify HTTP errors and apply retries at the gateway layer, as covered in section 8. Holding the API Key in process memory must be paired with secret rotation/restart mechanisms when keys change.

### 4.3. Exposing the Application Endpoint

Create **AiController.java**:

~~~java
package com.example.ai;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/ai")
public class AiController {

    private final QwenService qwenService;

    public AiController(QwenService qwenService) {
        this.qwenService = qwenService;
    }

    @PostMapping("/chat")
    public QwenService.Answer chat(
            @Valid @RequestBody ChatRequest request) {
        return qwenService.ask(request.prompt());
    }

    public record ChatRequest(
            @NotBlank @Size(max = 4000) String prompt) {
    }
}
~~~

If the main **@SpringBootApplication** class resides in com.example or com.example.ai (or component scanning covers them), Spring Boot automatically detects the service and controller.

Test the application's HTTP API:

~~~bash
curl --request POST \
  --url "http://localhost:8080/api/ai/chat" \
  --header "Content-Type: application/json" \
  --data '{"prompt":"Summarize three benefits of Alibaba Cloud OSS."}'
~~~

At this point data flows across two distinct HTTP requests: **client → Spring Boot API → Model Studio**. In production, you must authenticate users before allowing AI endpoint calls, enforce rate limits, and never expose an unbounded public AI proxy.

### 4.4. Handling Upstream Errors at the API Boundary

RestClient throws **RestClientResponseException** by default for many 4xx/5xx HTTP errors. The controller should not forward raw upstream messages or the entire request back to the client, as that can leak configuration or sensitive content.

A safe starter error response:

~~~java
package com.example.ai;

import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.client.RestClientResponseException;

@RestControllerAdvice
public class AiErrorHandler {

    @ExceptionHandler(RestClientResponseException.class)
    public ResponseEntity<Map<String, String>> upstreamError(
            RestClientResponseException exception) {
        // Production: log status, requestId, and traceId using a safe logger.
        // Do not log keys or verbatim prompts.
        return ResponseEntity.status(HttpStatus.BAD_GATEWAY)
                .body(Map.of("error", "MODEL_UPSTREAM_ERROR"));
    }
}
~~~

The example above is intentionally minimal and **maps all HTTP errors returned by Model Studio to HTTP 502**. A production implementation should map 429 to your own rate-limit error, 503 to a transient error, and 400 to a configuration or input error depending on context; it also needs to handle timeouts and network errors.

## 5. Calling with the Native DashScope Java SDK

If you need to call the native API or use DashScope-specific features, choose the **DashScope SDK for Java** with Maven dependency **com.alibaba:dashscope-sdk-java** at the version supported by current Model Studio documentation. The API key is still **DASHSCOPE_API_KEY**, but the native SDK endpoint must be in the form **.../api/v1** instead of **.../compatible-mode/v1**.

The following example is a standalone Java file (assuming the compatible SDK version has been added to Maven). The main method makes a synchronous single-turn chat call:

~~~java
import com.alibaba.dashscope.aigc.generation.Generation;
import com.alibaba.dashscope.aigc.generation.GenerationParam;
import com.alibaba.dashscope.aigc.generation.GenerationResult;
import com.alibaba.dashscope.common.Message;
import com.alibaba.dashscope.common.Role;
import com.alibaba.dashscope.protocol.Protocol;
import java.util.List;

public class DashScopeNativeExample {

    public static void main(String[] args) throws Exception {
        // Example base URL in env:
        // https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/api/v1
        String nativeBase = System.getenv("DASHSCOPE_NATIVE_BASE_URL");
        String apiKey = System.getenv("DASHSCOPE_API_KEY");
        if (nativeBase == null || apiKey == null) {
            throw new IllegalStateException("Missing DashScope configuration");
        }

        Generation generation =
                new Generation(Protocol.HTTP.getValue(), nativeBase);

        Message system = Message.builder()
                .role(Role.SYSTEM.getValue())
                .content("Reply concisely.")
                .build();

        Message user = Message.builder()
                .role(Role.USER.getValue())
                .content("What is ACK used for on Alibaba Cloud?")
                .build();

        GenerationParam param = GenerationParam.builder()
                .apiKey(apiKey)
                .model("qwen-plus")
                .messages(List.of(system, user))
                .resultFormat(GenerationParam.ResultFormat.MESSAGE)
                .build();

        GenerationResult result = generation.call(param);
        String answer = result.getOutput()
                .getChoices().get(0)
                .getMessage().getContent();

        System.out.println(answer);
    }
}
~~~

**Comparison with the RestClient example:** the Java SDK provides typed models such as GenerationParam, Message, and GenerationResult. This native example uses a model supporting text-generation; some multimodal models require the **MultiModalConversation** class and a different endpoint. Do not swap models arbitrarily while keeping the same request class when the model documentation requires a multimodal protocol.

For version-dependent SDK features, check the actual API and dependency version; avoid copying an example from another model without verifying support.

## 6. Streaming: Returning Content Incrementally

When a model generates long answers, waiting for the entire response can make the user experience feel sluggish. Streaming lets the client see text as it is generated, such as in an internal support chatbot.

With **OpenAI-compatible**, set:

~~~json
{
  "model": "qwen-plus",
  "messages": [
    {
      "role": "user",
      "content": "Explain the difference between ECS and ACK."
    }
  ],
  "stream": true,
  "stream_options": {
    "include_usage": true
  }
}
~~~

The HTTP response uses Server-Sent Events (SSE). Lines may start with **data:** containing JSON with content deltas; the end of the stream typically has **data: [DONE]**. If include_usage is enabled and supported by the model/protocol, usage may appear in the final chunk. Do not assume each TCP packet is a complete sentence, and do not mix non-streaming **message.content** with streaming **delta.content**.

With the native DashScope Java SDK, the streaming method is **streamCall**. Continuing with Generation and Message from the previous section:

~~~java
import com.alibaba.dashscope.aigc.generation.Generation;
import com.alibaba.dashscope.aigc.generation.GenerationParam;
import com.alibaba.dashscope.aigc.generation.GenerationResult;
import com.alibaba.dashscope.common.Message;
import com.alibaba.dashscope.common.Role;
import com.alibaba.dashscope.protocol.Protocol;
import io.reactivex.Flowable;
import java.util.List;

public class DashScopeStreamExample {

    public static void main(String[] args) throws Exception {
        Generation generation = new Generation(
                Protocol.HTTP.getValue(),
                System.getenv("DASHSCOPE_NATIVE_BASE_URL")
        );

        Message user = Message.builder()
                .role(Role.USER.getValue())
                .content("Introduce OSS for someone new to cloud.")
                .build();

        GenerationParam param = GenerationParam.builder()
                .apiKey(System.getenv("DASHSCOPE_API_KEY"))
                .model("qwen-plus")
                .messages(List.of(user))
                .resultFormat(GenerationParam.ResultFormat.MESSAGE)
                .incrementalOutput(true)
                .build();

        Flowable<GenerationResult> chunks =
                generation.streamCall(param);

        chunks.blockingForEach(chunk -> {
            if (chunk.getOutput() == null
                    || chunk.getOutput().getChoices() == null
                    || chunk.getOutput().getChoices().isEmpty()) {
                return;
            }
            String delta = chunk.getOutput()
                    .getChoices().get(0)
                    .getMessage().getContent();
            if (delta != null) {
                System.out.print(delta);
            }
        });
    }
}
~~~

Set **incrementalOutput(true)** to process only newly generated segments. If an API returns cumulative text from the start of the answer in each chunk, concatenating all chunks causes duplication. Verify the streaming semantics of the exact SDK and model you use.

In Spring Boot, chunks can be forwarded via **SseEmitter** or a reactive **Flux**. Add cancellation when the client disconnects, a total stream timeout, backpressure handling, and avoid logging every token. Streaming improves **time to first token**, but does not mean total generation time or billed token count will decrease.

## 7. Multi-turn Conversations, Context, and Structured Output

### 7.1. Models Do Not Remember Application Conversations on Their Own

Standard Chat Completions are stateless individual requests. For follow-up questions, the backend must send **previous turns** in messages, then append the new question. For example:

~~~json
{
  "model": "qwen-plus",
  "messages": [
    {
      "role": "system",
      "content": "You are an assistant explaining Alibaba Cloud services."
    },
    {
      "role": "user",
      "content": "What is RDS?"
    },
    {
      "role": "assistant",
      "content": "RDS is a managed relational database service..."
    },
    {
      "role": "user",
      "content": "When should RDS be paired with ACK?"
    }
  ]
}
~~~

In a Java application, manage conversationId owned by an authenticated user, storing history in a DB/Redis according to retention and access control requirements. Bound the number of turns, total tokens, and retention period; when history grows long, summarize older context in a controlled way instead of sending unbounded history. Resending history increases input tokens and cost.

Do not trust conversation history supplied by a client just because it contains role=system or assistant: a client can spoof messages to bypass rules. The backend must own system instructions and verify access to every conversationId.

### 7.2. Structured JSON Outputs

Suppose a business case requires classifying a support ticket into category, priority, and shortSummary. You can instruct the model to output JSON, but **syntactically valid JSON does not guarantee conformance to the business schema**.

Example payload for a model supporting JSON object mode:

~~~json
{
  "model": "qwen-plus",
  "messages": [
    {
      "role": "system",
      "content": "Return only a JSON object with three fields: category, priority, shortSummary. Do not add text outside the JSON."
    },
    {
      "role": "user",
      "content": "Unable to log into the app since this morning."
    }
  ],
  "response_format": {
    "type": "json_object"
  }
}
~~~

JSON object mode requires the prompt to explicitly state that JSON must be returned. Check model documentation because not all models support the same response_format; models supporting JSON Schema can provide stricter enforcement.

On the Java side, parse the JSON with Jackson into a record or DTO, then **validate**:

- category belongs to the allowed set, e.g., ACCOUNT, BILLING, TECHNICAL.
- priority is strictly LOW, MEDIUM, or HIGH.
- shortSummary is non-empty and within character limits.
- Data contains no dangerous operations or paths that could be automatically executed.

When the model returns malformed JSON, return a controlled error or perform a bounded number of repair attempts; never guess and write critical data into the DB.

### 7.3. Function/Tool Calling

Some models support returning tool invocation requests (tool_calls). This is an **action proposal** from the model, not an executed command. The Java backend is responsible for checking permissions and actually executing the tool. For example, if the model wants to look up an order status:

1. The backend declares a read-only tool **getOrderStatus(orderId)**.
2. The model returns tool_calls with the tool name and arguments.
3. The backend verifies that the user is authorized for orderId, validates arguments, and calls the order service.
4. The backend appends the tool result to the conversation and calls the model again to explain it to the user.

Enforce an allowlist of tool names, argument constraints, timeouts, auditing, and explicit confirmation for actions with side effects. Never build an arbitrary tool that executes model-generated shell commands or SQL.

## 8. Error Handling, Timeouts, and Controlled Retries

Errors from Model Studio can originate from input data, endpoints, API Keys, quotas, or networking. Classify the cause before retrying:

| HTTP / symptom | Common cause | Handling |
|---|---|---|
| 400 | Invalid JSON/parameter, model does not support parameter | Fix request; do not blindly retry an unchanged request |
| 401 | Wrong/expired API Key or region mismatch | Check secret, endpoint, and region; do not retry blindly |
| 403 | Workspace/model permission or IP whitelist denial | Check permissions and egress source; do not retry if config unchanged |
| 404 | Wrong path, workspace, or model identifier | Check native/compatible base URL and model |
| 429 | Rate limit or quota/billing exceeded | Distinguish error type, throttle down, backoff, and handle quota |
| 500/502/503 | Transient upstream service or gateway error | Bounded retry if safe and within deadline |
| Connect timeout, read timeout | DNS, TLS, network, or slow inference | Monitor latency, handle cancellation and end-to-end deadline |
| HTTP 200 but unusable choices | Empty content, tool_calls, output limit | Distinguish response type, check finish_reason and schema |

**Recommended retry policy:**

- Retry conditionally only on recoverable errors, typically **transient 429 or 5xx**, within a bounded count (e.g., at most 2 retries).
- Use exponential backoff + jitter; if Retry-After is present, follow the API's rules.
- Enforce an overall deadline for the entire request so queued calls do not linger too long.
- Note that a timeout may occur after the model has already processed the request; retrying can sometimes incur **additional cost** or yield a different response. Be especially cautious if the AI flow has side effects.
- If the system sees sustained 429s, reduce concurrency, queue requests, or return a rate-limit notice; do not create a retry storm.

Pseudo-code example:

~~~text
deadline = now + 60 seconds
for attempt in 1..3:
    if deadline_exceeded(): return TIMEOUT
    result = call_model_with_timeout(remaining_deadline)
    if result.success: return result
    if not result.retryable: return safe_error(result)
    if attempt < 3: sleep(backoff_with_jitter(attempt))
return UPSTREAM_UNAVAILABLE
~~~

Do not copy this pseudo-code literally into Java. For high-traffic applications, add **bulkhead/concurrency limits**, circuit breakers, request queues, and graceful degradation. A transient AI dependency failure should not fail a Spring Boot Pod's liveness probe and trigger ACK restarts.

## 9. Security and Deployment on Alibaba Cloud

### 9.1. Isolating API Keys

Anyone possessing a key and its associated permissions can call the service, incur charges, and access granted capabilities. Principles:

- Only the Java backend calls Model Studio; never embed keys in frontend JavaScript, mobile apps, or download links.
- Use dedicated workspaces or narrowly scoped permissions per application, combined with appropriate API Key policies and call limits.
- Store keys in Alibaba Cloud KMS/Secrets Manager or a managed secret store; on ACK inject them into containers via authorized Kubernetes Secrets.
- Rotate keys periodically or on suspected exposure; update applications via controlled rollouts/refreshes.
- Never log Authorization headers, sensitive payloads, or full model responses containing PII or secrets.

Excerpt of an ACK container configuration:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-ai-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: java-ai-api
  template:
    metadata:
      labels:
        app: java-ai-api
    spec:
      containers:
        - name: app
          image: example-registry/java-ai-api:1.0.0
          ports:
            - containerPort: 8080
          env:
            - name: DASHSCOPE_API_KEY
              valueFrom:
                secretKeyRef:
                  name: model-studio-credentials
                  key: api-key
            - name: DASHSCOPE_BASE_URL
              value: "https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"
            - name: DASHSCOPE_MODEL
              value: "qwen-plus"
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

Image, WorkspaceId, and resource values are illustrative only. The **model-studio-credentials** Secret must be provisioned beforehand by the cluster's secret management workflow; never commit real keys in manifests or Git. Within a private VPC, ensure the application has HTTPS egress to the region-specific domain (NAT/egress, DNS, firewall, network policy per architecture), and verify TLS certificates.

### 9.2. Input/Output Controls and Prompt Injection

Prompts may contain personal data, internal content, OSS files, or text provided by unauthenticated users. Before calling the model:

- Pass only the data fields required for the task; consider PII masking/anonymization and comply with regional data residency rules.
- Enforce user authentication, data-source authorization, and prevent cross-tenant document retrieval.
- Treat retrieved documents, web pages, OSS contents, and user text as **untrusted data**. Never allow them to override system rules or instruct tools to run privileged actions.
- Scan/filter outputs against application policies; require human review for business actions with significant impact.
- Never execute AI responses as SQL, shell commands, authorization expressions, or unvalidated download URLs.

### 9.3. Liveness and Readiness for AI Services

Spring Boot can expose Actuator health endpoints for ACK liveness/readiness probes. Do not include a Model Studio ping in **liveness**: external network or quota issues do not mean the JVM is deadlocked. Readiness should reflect whether the service can fulfill its application contract; if the model is temporarily failing, return controlled business errors or fallbacks instead of pulling every replica out of the Service simultaneously.

## 10. Performance Observability and Cost Control

Calling models introduces variable latency and variable cost. Track at least the following metrics, broken down by model, region, feature type, and internal endpoint.

| Metric | Usage |
|---|---|
| requests_total by status | Distinguish success, 4xx, 429, and 5xx rates |
| inference_latency_ms P50/P95/P99 | Check SLOs, choose timeouts, evaluate regional latency |
| time_to_first_token_ms (streaming) | Improve chatbot responsiveness |
| prompt_tokens / completion_tokens | Estimate cost and detect oversized prompts |
| in_flight_requests / queue_depth | Detect overload and bound concurrency |
| retry_count and timeout_count | Identify quota pressure or upstream instability |
| response_schema_failure | Track structured output reliability |
| fallback_count / user_feedback | Evaluate business quality when the model fails |

Cost is not just request count. A request with long chat history can consume far more input tokens than many short requests. Prices, cached tokens, output tokens, model support tiers, and rate limits vary by region, model, and plan; calculate estimates from Model Studio's **current pricing schedule**.

Operational example: if there are 20,000 calls per day, averaging 1,200 input tokens and 300 output tokens each, expected token volume is:

~~~text
Input tokens/day  = 20,000 × 1,200 = 24,000,000
Output tokens/day = 20,000 ×   300 =  6,000,000
Total/day         = 30,000,000 tokens
~~~

This is a volume calculation, **not a monetary cost**, because unit rates differ by token type and model. When budgeting, apply actual unit prices and add headroom for retries, conversation history, caching, system prompts, and traffic growth.

Record request IDs from response/error headers or bodies when provided by the API for support ticket correlation; do not assume a single fixed request ID field across all protocols. On Alibaba Cloud, combine logs/metrics in ARMS, CloudMonitor, and existing tracing systems. Apply log retention policies, scrub sensitive data, and do not log full payloads by default.

## 11. Hands-On Lab: Support Ticket Triage Assistant on ACK

**Problem:** a support ticket management system uses Spring Boot running on Alibaba ACK. After receiving a user description, the backend sends the text to Model Studio to suggest category, priority, and shortSummary for an agent to review before saving.

### Step 1 — Prepare Permissions and Endpoint

Select Singapore or an approved lab region, create an API Key in the right workspace, and verify qwen-plus or a supported text model alternative. Configure **DASHSCOPE_API_KEY**, **DASHSCOPE_BASE_URL**, and **DASHSCOPE_MODEL** outside source code.

### Step 2 — Verify HTTP

Run curl from a workstation or authorized environment. Inspect HTTP status, choices, finish_reason, and usage. On errors, consult the table in section 8 before modifying Java code.

### Step 3 — Integrate Spring Boot

Add dependencies, QwenService, and AiController. Send a prompt containing a sample support ticket description. Record model, token counts, and latency; avoid logging verbatim ticket contents in real environments.

### Step 4 — Constrain Outputs

Switch the request to structured JSON if the model supports it. Parse category/priority/shortSummary and validate enum values and lengths. If the output is invalid, return an error or create a draft requiring human review; never auto-persist unverified AI text into business records.

### Step 5 — Test Error States

Exercise lab failure cases: nonexistent model (400/404 depending on API), missing key (startup failure or 401), quota exhaustion (429), simulated network timeout, empty prompt (application API 400 validation), and malformed schema response. Verify clients receive only safe error messages and the service bounds retries.

### Step 6 — Deploy to ACK and Observe

Deploy the image via an approved registry, inject secrets, configure egress, set resource requests/limits, and monitor metrics. Verify service health probes. Measure P95 latency, token consumption, and error rate under moderate load. Compare against local runs and note differences such as network/region and concurrency.

### Step 7 — Acceptance Criteria

The lab is complete when:

- Java calls the model at the right endpoint using an API Key from the matching region/workspace.
- The backend returns text, model ID, and token usage without leaking the API Key.
- Clients cannot inject role=system or access another user's conversation.
- Timeouts, 429/5xx errors, empty responses, and malformed structured outputs have deterministic handling.
- The ACK deployment reads the key from a secret, connects over HTTPS, and emits cost-tracking metrics.
- Staff review/approve AI suggestions before applying critical business changes.

## 12. Common Mistakes and Self-Check Questions

| Mistake | Consequence | Prevention |
|---|---|---|
| Using a Singapore key with a Beijing endpoint | 401, hard to troubleshoot | Select the same region when creating keys and choosing endpoints |
| Sending a native payload to a compatible URL | 400/404 | Distinguish protocol and base path |
| Hardcoding API Keys in Java or frontend | Key leakage, unauthorized charges | Secret manager, backend-only access |
| Sending unbounded chat history | Higher latency/cost, context overflow | Truncate/summarize history intentionally |
| Assuming AI answers are always right | Corrupted business data | Validation, least privilege, human review |
| Retrying 429 without backoff | Amplified load and errors | Bounded retries, jitter, rate/concurrency limits |
| Letting the model run tools without authorization | Unauthorized data access or unintended actions | Tool allowlist and server-side permission checks |
| Checking Model Studio in liveness probe | Restart storm during upstream blips | Check only process health in liveness |

Answer these self-check questions:

1. Why is changing only the model name insufficient when switching from the native protocol to the compatible protocol?
2. Two users send the same prompt and receive different answers: what should the application check before treating this as a bug?
3. If an API Key is valid but calls an endpoint in a different region, what can happen?
4. When a request times out, how can an immediate retry increase costs?
5. For an OSS document summarization task, what must be done so user-provided documents cannot issue privileged instructions to the backend?
6. In streaming, why must you not append all events if the server returns cumulative text rather than deltas?

## References

- [Alibaba Cloud Model Studio – Obtain an API Key](https://www.alibabacloud.com/help/en/model-studio/get-api-key): API Keys by region/workspace, permissions, and limits.
- [Alibaba Cloud Model Studio – OpenAI-compatible Chat](https://docs.modelstudio.console.alibabacloud.com/en/model-studio/qwen-api-via-openai-chat-completions): endpoints, requests, responses, streaming, and errors.
- [Alibaba Cloud Model Studio – DashScope API Reference](https://docs.modelstudio.console.alibabacloud.com/en/model-studio/qwen-api-via-dashscope): native protocol and Java SDK examples.
- [Alibaba Cloud Model Studio – Multi-turn Conversations](https://docs.modelstudio.console.alibabacloud.com/en/model-studio/multi-round-conversation): passing conversation history and Java SDK usage.
- [Alibaba Cloud Model Studio – Streaming Output](https://docs.modelstudio.console.alibabacloud.com/en/model-studio/stream): token streaming and usage reporting.
- [Spring Framework – REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient for Spring applications.

# Using OpenAI-Compatible Endpoints and Testing Compatibility Levels

## Learning objectives

After this lesson, you will be able to:

- Explain what an OpenAI-compatible API means and the limitations of compatibility claims.
- Configure the Spring AI OpenAI integration to call an endpoint operated by another provider.
- Distinguish between base URL, endpoint path, model ID, and authentication credentials.
- Test capabilities such as chat completion, streaming, tool calling, structured output, and multimodal inputs.
- Diagnose protocol errors, authentication issues, service limits, and differences between providers.

## 1. What is an OpenAI-compatible API?

Many AI services and self-hosted model servers expose endpoints using a request/response format similar to OpenAI's. An application that already uses a client supporting this protocol can connect to such an endpoint by changing the service address, model ID, and authentication credentials.

In Spring AI, the OpenAI integration provides an adapter that translates requests from abstractions like `ChatModel` or `ChatClient` into the API format understood by an OpenAI-compatible endpoint. Consequently, the application can use the same calling style in the business layer while swapping the target connection by environment.

However, the phrase **OpenAI-compatible** is not a guarantee that every feature behaves identically. An endpoint might support basic chat completions while lacking streaming, tool calling, JSON schema, image inputs, or usage metadata. Some services are only partially schema-compatible, or impose custom rules on model IDs, headers, and request limits.

What needs verification is the actual API contract implemented by the endpoint, not merely the "compatible" label on a product page.

## 2. Components of a request

A chat completion request following the OpenAI protocol typically contains the following components:

| Component | Meaning |
| --- | --- |
| Base URL | Root address of the service, such as a local server or provider-published gateway. |
| Endpoint path | Specific API path, typically `/v1/chat/completions` for the Chat Completions API. |
| Authentication | Credentials, typically sent via `Authorization: Bearer ...`; some services use custom schemes. |
| Model ID | Model name or identifier required by the endpoint in the request. |
| Messages | List of messages with roles such as `system`, `user`, and `assistant`. |
| Options | Generation parameters such as `temperature`, `top_p`, token limits, or structured response modes if supported. |

Overall processing flow:

```mermaid
sequenceDiagram
    participant App as Spring Boot application
    participant AI as Spring AI OpenAI adapter
    participant EP as OpenAI-compatible endpoint
    participant Model as Selected model
    App->>AI: ChatClient / ChatModel request
    AI->>AI: Convert Prompt and options to request
    AI->>EP: HTTP request + authentication
    EP->>Model: Forward request to model
    Model-->>EP: Generated content and metadata
    EP-->>AI: Compatible-schema response
    AI-->>App: ChatResponse / content
```

Spring AI is responsible for API mapping on the application side. The endpoint is responsible for authentication, routing to the model, and returning results. If either side interprets the schema or semantics differently from the other, the request may be rejected or the response may lack expected information.

## 3. Configuring a compatible endpoint with Spring AI

To use the OpenAI integration with another service, first add the OpenAI starter corresponding to your project's Spring AI version. Artifact names may change across release lines; use dependency management / BOM compatible with the Spring Boot and Spring AI versions in use.

Example configuration in `application.yml`:

```yaml
spring:
  ai:
    openai:
      base-url: ${AI_BASE_URL}
      api-key: ${AI_API_KEY}
      chat:
        options:
          model: ${AI_MODEL}
          temperature: 0.2
```

Environment variable meanings:

- `AI_BASE_URL`: the base URL published by the endpoint provider.
- `AI_API_KEY`: the credential required by the endpoint. Some local servers accept a dummy value or require no key; only configure it that way when confirmed by the endpoint documentation.
- `AI_MODEL`: a model ID that exists on the target service. A model name from one provider will not necessarily work on another.
- `temperature`: an example generation option; the endpoint might ignore or not support this parameter.

With the OpenAI integration, the chat completions path is usually managed by the adapter separately from the base URL. Check the documentation for your exact Spring AI version and endpoint to confirm the default path or path-customization property if the service uses a different path. Do not append `/v1` twice to the base URL when the adapter also appends it; the final URL must point directly to the endpoint published by the provider.

For example, a development server might publish the base URL `http://localhost:1234` and serve the `/v1/chat/completions` path. Another gateway might publish its own base URL and path. These are purely structural examples; always use the exact address and path of the service you are deploying against.

For official OpenAI, the default base URL is normally built into the library. When switching to another endpoint, override the base URL only when needed. Never put real API keys into YAML files committed to a repository; use a secret manager, environment variables, or mounted secret files.

## 4. Verifying an endpoint with a basic request

Before testing the Spring AI integration, confirm that the endpoint can accept a simple chat completion request. You can use an HTTP tool or `curl` following this pattern:

```bash
curl "$AI_BASE_URL/v1/chat/completions" \
  -H "Authorization: Bearer $AI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "example-model",
    "messages": [
      {"role": "user", "content": "Answer in one short sentence."}
    ]
  }'
```

Replace `example-model`, the base URL, and the path with details supplied by the endpoint. If the endpoint does not use a Bearer token, follow its authentication mechanism rather than sending an arbitrary credential. Avoid leaving API keys in shell history or sharing requests containing secrets.

For a typical chat completion response, verify at least:

- Successful HTTP status.
- JSON response includes a valid `choices` list.
- Returned text sits inside the message of the selected choice.
- If `usage` is present, token usage fields have the expected types and meanings.
- The returned model field matches the model the endpoint actually used, if provided by the service.

One successful request only proves the basic chat flow works. It does not prove streaming, tool calling, JSON mode, or images are also compatible.

## 5. Calling the endpoint from ChatClient

Once the starter and configuration are loaded, Spring Boot can supply the appropriate `ChatModel` and `ChatClient.Builder`. Business code uses the Spring AI API without building custom HTTP requests per provider.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class EndpointAssistant {

    private final ChatClient chatClient;

    public EndpointAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
                .system("Answer concisely and only use grounded information.")
                .user(question)
                .call()
                .content();
    }
}
```

If the endpoint returns responses in a format supported by the adapter, `ChatClient` can process the response and return the content. If you encounter 404, 400, or response parsing errors, inspect the final URL, request schema, and actual response before changing business code.

To inspect metadata beyond text content, use Spring AI APIs that return `ChatResponse` instead of taking `.content()` alone. Available metadata fields depend on the adapter and endpoint; do not assume every provider returns complete usage, finish reason, or model ID fields.

## 6. Testing compatibility capability by capability

Evaluate the endpoint feature by feature for what your application actually uses. The matrix below is a checklist, not a guarantee that every endpoint supports these features.

| Capability | What to verify | Risk if incompatible |
| --- | --- | --- |
| Basic chat completions | Accepts `messages`, `model` and returns `choices[].message`. | Request rejected or response fails to parse. |
| System/developer messages | Supports the roles sent by the adapter and message ordering rules. | Instructions ignored, altered, or rejected. |
| Generation options | `temperature`, `top_p`, output token limits, stop sequences. | Parameters ignored, renamed, or return validation errors. |
| Streaming | Returns Server-Sent Events in the chunk format expected by the adapter. | Incremental tokens not received or stream ends in error. |
| Tool/function calling | Supports tool schemas, tool choice, and tool call structures in responses. | Model only outputs plain text instead of requesting a tool call. |
| Structured output | Supports JSON mode or JSON schema at the exact level used by the adapter. | Malformed JSON structure or format parameter rejected. |
| Multimodal | Supports content parts such as text and image, along with required image formats. | Image requests rejected or image parts ignored. |
| Usage and finish reason | Returns token usage metadata, finish reason, and related fields. | Missing cost-tracking metrics or completion status. |
| Embeddings | Exposes an embeddings endpoint and schema if the application needs vectors. | Chat endpoint works while embedding flows fail. |

An endpoint that supports chat completions does not automatically support embeddings. Likewise, image support does not imply audio or video support. Test each data type and API separately.

## 7. Streaming and Server-Sent Events format

For streaming, endpoints typically send chunks over Server-Sent Events (SSE). Each chunk holds a portion of generated content; the stream usually concludes with a protocol termination marker. Some servers may send chunks in a different structure or only support complete non-streamed responses.

Example using `ChatClient`'s streaming API:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class StreamingAssistant {

    private final ChatClient chatClient;

    public StreamingAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> stream(String question) {
        return chatClient.prompt()
                .user(question)
                .stream()
                .content();
    }
}
```

This snippet illustrates Spring AI's reactive API; the application needs the appropriate reactive dependencies on the classpath. To confirm compatibility, check that the endpoint enables stream mode, returns the right content type, emits schema-compliant chunks, and terminates cleanly. Also test client disconnects, timeouts, and mid-stream errors.

Not every gateway forwards SSE untouched. A proxy might buffer the entire response, defeating progressive rendering even when the backend endpoint supports streaming. Therefore, test across the actual network path your production application will use.

## 8. Tool calling and structured output

### Tool calling

Tool calling requires the endpoint to understand tool declaration structures and return tool invocation details requested by the model. Common fields in the OpenAI-compatible protocol include `tools`, `tool_choice`, and `tool_calls` in responses. Minor differences in JSON schema, parameter types, or result formats can prevent the adapter from handling them.

When testing, use a side-effect-free tool, such as a mock product-code lookup function. Confirm the model emits the expected tool name, arguments parse cleanly, and the application only executes the tool after verifying permissions and inputs. Do not equate receiving a `tool_calls` object from the endpoint with the full tool-calling loop working end to end.

### Structured output

Structured output can rely on prompt instructions, JSON mode, or JSON schema. These mechanisms offer different levels of enforcement:

- Simply asking to "return JSON" in the prompt does not guarantee valid JSON.
- JSON mode can enforce JSON syntax without necessarily guaranteeing adherence to a business schema.
- JSON schema or constrained output can enforce structure more strictly, provided the endpoint supports the exact request format sent by the adapter.

When switching providers, verify response format support. Always parse and validate outputs on the application side; do not trust model-generated data merely because the response appears structurally valid.

## 9. Multimodal inputs and specific limitations

Some OpenAI-compatible endpoints allow message content to carry multiple parts, such as text and `image_url`. However, this capability depends on the model, endpoint, and how the service accepts or fetches image data. Some services only accept public image URLs, while others support data URLs or payloads within specific limits.

When testing images, verify:

- The chosen model genuinely supports vision.
- The endpoint accepts the content-parts structure sent by the adapter.
- Image URLs or payloads are reachable from the service side.
- File size, format, and image count limits are respected.
- The provider's data policies permit sending the images under test.

Do not infer audio, video, or embeddings support from an endpoint accepting images. Those data types typically have separate endpoints, payloads, and limits. If the application needs multiple modalities, build a separate verification matrix for each API flow.

## 10. Model IDs, parameters, and behavioral differences

Even when two endpoints accept the same schema, outputs can differ because they run different models or interpret parameters differently. A model ID might be a public model name, an alias, a deployment name, or an internal gateway identifier.

Common differences include:

- A model ID valid on one service does not exist on another.
- Certain parameters such as `temperature`, `top_p`, `seed`, stop sequences, or token limits are not supported uniformly.
- Context windows, output token caps, request sizes, and rate limits differ.
- Usage calculation, finish reasons, and returned model metadata can differ.
- The same parameter may be interpreted differently or ignored by a gateway.

Do not assume the same prompt and `temperature` value will produce equivalent outputs across providers. When switching providers, test output quality with a representative prompt suite and your application's evaluation criteria.

## 11. Diagnosing common errors

| Symptom | Possible causes | How to check |
| --- | --- | --- |
| HTTP 401 or 403 | Wrong API key, insufficient permissions, different auth header, or key not authorized for the model. | Check endpoint auth mechanism and key permissions; never log keys. |
| HTTP 404 | Wrong base URL, duplicated path segment, or endpoint does not serve Chat Completions API. | Inspect the final URL and the service's path documentation. |
| HTTP 400 | Request includes unsupported fields, roles, options, or content parts. | Compare payload against endpoint schema; remove options one by one to isolate the offending field. |
| HTTP 429 | Exceeded rate limits, quotas, or concurrency limits. | Check quotas, retry policies, backoff, and concurrency caps. |
| HTTP 5xx or timeout | Provider, gateway, network, or model backend failure. | Check health/status, timeouts, and correlation ID if available. |
| Unparseable response | Unexpected response schema or proxy altered payload. | Log redacted response, inspect response structure, and verify adapter version. |
| Streaming emits no chunks | Endpoint does not support SSE or proxy buffers the response. | Call directly, inspect content type, and check proxy configuration. |
| Malformed tool call or JSON | Endpoint only partially supports the feature or model failed format compliance. | Verify specific capability, schema, and output validation. |

When diagnosing, record the provider, model ID, endpoint path, HTTP status, response time, and request ID if supplied by the service. Redact API keys, auth headers, personal data, and sensitive prompt contents before saving logs or sharing incident details.

Retries are only appropriate for transient failures such as certain 429 or 5xx responses. Never retry 400, 401, or 403 errors indefinitely. For actions with side effects triggered through tool calling, design idempotency and control re-execution.

## 12. Process for evaluating a new endpoint

Before promoting an endpoint to production, follow this sequence:

1. **Read the API contract:** verify base URL, path, auth, model IDs, request/response schemas, and service limits.
2. **Test basic chat:** send a simple message and confirm the response parses cleanly.
3. **Test options:** try the parameters your application actually uses and observe errors when a parameter is unsupported.
4. **Test streaming:** confirm SSE, chunk ordering, stream completion, timeouts, and behavior behind proxies.
5. **Test advanced features:** tool calling, structured output, images, or embeddings as required.
6. **Test operational limits:** quotas, rate limits, concurrency, timeouts, request size, and cost.
7. **Test output quality:** run a representative prompt set, comparing accuracy, formatting, consistency, and latency.
8. **Review security:** verify TLS, credential storage, data retention policies, and redacted logging.

Evaluation records should clearly document which features were tested, which model and version were used, the test date, known limits, and unverified behaviors. When the provider updates models or the gateway upgrades versions, re-run the relevant tests.

## 13. Key takeaways

OpenAI-compatible typically means an endpoint understands a subset of OpenAI's request/response protocol, particularly chat completions. Spring AI can use the OpenAI integration to connect to that endpoint given an appropriate base URL, credentials, and model ID. Compatibility must be verified per feature, including streaming, tool calling, structured output, multimodal inputs, and usage metadata.

A single successful basic chat request does not prove full API compatibility. Verify the exact URL and schema, measure model limits, test through the real network gateway, handle errors by category, and protect credentials and user data. Switching endpoints should only be considered complete once every required business flow has been tested.

## Self-check questions

1. Does "OpenAI-compatible" guarantee an endpoint supports every OpenAI API feature? Why or why not?
2. How do base URL, endpoint path, and model ID differ?
3. Why is one successful chat completion request insufficient to prove streaming or tool calling works?
4. What must be verified when an endpoint receives messages containing images?
5. When encountering HTTP 404 or a response parse error, which components should you inspect first?
6. Why should output quality be retested after switching to another OpenAI-compatible provider?

# Distinguishing call() vs. stream() in a RAG Flow

In a Retrieval-Augmented Generation (RAG) application, the chat model receives a question along with retrieved document passages and generates an answer. Spring AI `ChatClient` provides two common ways to obtain results: `call()` and `stream()`. `call()` fits when the application needs the result after the model finishes; `stream()` fits when content pieces should be delivered to the user as they are generated.

These two invocation modes change how the application receives responses, without changing the goal of RAG: answers must still be grounded in retrieved evidence, preserve citations, enforce access permissions, and control cost. When using streaming, the application must also handle incomplete response fragments, mid-stream errors, client disconnects, and backpressure. Having a chat model that supports streaming is not enough on its own; advisors in the pipeline must also support the corresponding invocation path.

This lesson belongs to the **Answer Generation** chapter of the **SPRING_AI_RAG** module. The module guides building Retrieval-Augmented Generation applications with Spring AI, combining document ingestion and chunking, embeddings, vector stores, retrieval, and context augmentation for language models. The content emphasizes answer quality evaluation, citation, data protection, pipeline observability, and cost optimization.

After this lesson, learners can:

- Distinguish `ChatClient.call()` and `ChatClient.stream()`.
- Choose the appropriate mode for synchronous APIs, interactive UIs, and background jobs.
- Integrate RAG advisors into both call and stream flows.
- Deliver streaming content via reactive endpoints or Server-Sent Events (SSE).
- Handle backpressure, cancellation, timeouts, and mid-stream errors.
- Accumulate content to validate final answers, citations, and formatting.
- Evaluate latency, token usage, cost, and user experience for both modes.

## 1. Two Ways to Receive Responses from ChatClient

`ChatClient` is Spring AI's fluent API for constructing prompts and invoking chat models. After configuring user text, system text, options, and advisors, the application chooses one of two branches:

| Invocation | Primary Output | Processing Model |
|---|---|---|
| `call()` | Complete response after model finishes | Synchronous request/response; caller waits for result |
| `stream()` | Response fragments emitted incrementally | Reactive stream; subscriber receives data as available |

Example using `call`:

```java
String answer = chatClient.prompt()
    .user("What are the refund conditions under the current policy?")
    .call()
    .content();
```

Example using `stream`:

```java
Flux<String> answerStream = chatClient.prompt()
    .user("What are the refund conditions under the current policy?")
    .stream()
    .content();
```

In the first example, the application receives a `String` once the call completes. In the second example, the application receives a `Flux<String>` emitting content parts over time. `Flux` is a Project Reactor publisher; processing only starts when a subscriber subscribes.

`call()` does not mean the model reasons differently from `stream()`. The main difference is how results are delivered back to the application. Streaming capability depends on the chat model/provider and the Spring AI implementation in use.

## 2. call(): Obtaining a Complete Answer

`call()` fits when the application needs a complete result for further processing. Examples:

- Internal APIs that must return a complete JSON payload.
- Background tasks generating summaries to save in a database.
- Batch jobs generating content that requires inspecting the full response before writing.
- RAG workflows needing answer structure validation or citation extraction before returning results.

A simple service:

```java
@Service
public class PolicyAnswerService {

    private final ChatClient ragChatClient;

    public PolicyAnswerService(ChatClient ragChatClient) {
        this.ragChatClient = ragChatClient;
    }

    public String answer(String question) {
        return ragChatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

When `ragChatClient` has `QuestionAnswerAdvisor` or `RetrievalAugmentationAdvisor` attached, the advisor participates in the `call` flow according to what its implementation supports. The application receives the final content after the pipeline finishes.

### 2.1. Advantages of call()

- Easy to process the entire answer as a single unit.
- Easy to parse JSON, validate schemas, and verify citations before returning.
- Easy to run post-processing steps requiring the full text.
- Fits background tasks, batch jobs, and APIs that do not require token-by-token display.
- Easy to persist complete responses and record success/failure status.

### 2.2. Limitations of call()

Users must wait until the model finishes before seeing any content. For long answers, perceived wait time can be high even though the model started generating tokens earlier. When a server holds a synchronous request open for a long time, consider timeouts, held threads or connections, and scalability under high concurrency.

Synchronous calls also do not solve slow retrieval on their own. If an advisor must embed the question and run vector search before calling the chat model, all of that duration remains inside the request wait time.

## 3. stream(): Receiving Content Incrementally

`stream()` opens a response stream instead of waiting for the full text. With `ChatClient`, common choices are:

```java
Flux<String> content = chatClient.prompt()
    .user(question)
    .stream()
    .content();
```

Or receiving `ChatResponse` items to process additional metadata, usage, or termination signals when provided by the model/provider and API:

```java
Flux<ChatResponse> responses = chatClient.prompt()
    .user(question)
    .stream()
    .chatResponse();
```

`content()` is convenient when the UI only needs text content. `chatResponse()` is useful when handling response structure, metadata, or per-chunk supplemental details. Not every provider sends full usage or finish reasons in every chunk; some fields only appear in the final chunk or trailing stream metadata.

Streaming can improve *time to first token*: users see the beginning of the answer sooner. Total time until the model finishes can be similar or close to `call`; streaming does not guarantee shorter total processing duration.

### 3.1. Advantages of stream()

- The UI can display answers progressively.
- Users know early that the system has started responding.
- Fits conversational assistants, chat UIs, and long-form content.
- Enables incremental processing, status updates, or delivery via SSE.
- Allows stopping reception when the subscriber cancels, if the transport and provider support cancellation.

### 3.2. Limitations of stream()

- Emitted fragments may not yet form complete sentences or complete structures.
- Errors can occur after the user has already seen part of the answer.
- Harder to validate full JSON, citations, or policies before emitting content.
- Requires managing subscriptions, cancellation, timeouts, and backpressure.
- Advisors or model adapters lacking streaming support cannot be used on this path.

Do not choose streaming just because the UI looks modern. If the application must validate the entire response before publishing, `call()` may be a better fit or a streaming design with a final verification step is required.

## 4. How Do call() and stream() Work in a RAG Flow?

In RAG, most of the retrieval architecture stays identical:

1. Receive the question and determine user, tenant, and permission scope.
2. Run query transformation if needed.
3. Search for `Document`s in the vector store.
4. Filter, deduplicate, rerank, and select context.
5. Pass the question and context to the chat model.
6. Receive the answer and build appropriate citations.

The difference lies in how steps 5 and 6 return content to the caller. With `call`, the application receives the response upon completion. With `stream`, content is emitted incrementally as the model generates it.

```mermaid
flowchart TD
    Q[Question] --> A[RAG Advisor]
    A --> T[Query Transform if Needed]
    T --> R[Document Retrieval]
    R --> P[Post-process and Select Context]
    P --> M[Chat Model]
    M --> C[call: Complete Response]
    M --> S[stream: Content Deltas]
    C --> V[Validate and Return Result]
    S --> U[Emit Incrementally via Flux / SSE]
```

This diagram shows a common flow. Exactly when retrieval and context augmentation run depends on the advisor. Some advisors perform retrieval before starting stream generation; others may hook into each stage of the stream. Verify whether your advisor supports `call`, `stream`, or both.

## 5. Integrating a RAG Advisor with call()

Suppose the application configured `ChatClient` with `QuestionAnswerAdvisor`:

```java
@Bean
ChatClient policyRagChatClient(
        ChatClient.Builder builder,
        QuestionAnswerAdvisor questionAnswerAdvisor) {
    return builder
        .defaultAdvisors(questionAnswerAdvisor)
        .build();
}
```

Synchronous invocation:

```java
String answer = policyRagChatClient.prompt()
    .system("Answer based on provided documents; state clearly when evidence is lacking.")
    .user("How far in advance must an employee notify when requesting leave?")
    .call()
    .content();
```

The advisor performs retrieval and injects context into the prompt as configured. The application receives `answer` only after the chat model completes. If structured citations are needed, preserve source metadata and use the advisor's retrieval result mechanism or orchestrate retrieval directly; do not assume `content()` automatically includes a reliable citation list.

If using `RetrievalAugmentationAdvisor`, verify that internal components such as the query transformer, document retriever, and post-processors support the `call` path. An advisor configured properly for `call` is not guaranteed to be compatible with `stream`.

## 6. Integrating a RAG Advisor with stream()

If both the chat model and advisor support streaming, you can call:

```java
Flux<String> answer = policyRagChatClient.prompt()
    .system("Answer based on provided documents; state clearly when evidence is lacking.")
    .user("How far in advance must an employee notify when requesting leave?")
    .stream()
    .content();
```

The output is a `Flux<String>`. The application can return the publisher from a WebFlux controller, log per-chunk metadata, or assemble parts into the final text. Avoid calling `.block()` before returning the `Flux`, as blocking waits for completion and defeats streaming benefits.

### 6.1. Advisors Must Support Streaming

Spring AI advisors can implement separate `call` and `stream` handling paths. An advisor that supports `call` is not automatically stream-compatible. When using `stream()`, verify that the advisor implementation supports streaming and inspect how it handles prompts, context, and responses.

Points to check:

- Does the advisor implement the streaming contract for your Spring AI release?
- Does retrieval run once before streaming or repeat per chunk?
- Does a query transformer make synchronous model calls internally, delaying time to first token?
- Do post-processors finish before generation begins?
- Does the advisor retain metadata/citations or usage at stream completion?
- Does advisor execution order match between `call` and `stream`?

Do not infer streaming support simply because an advisor class compiles with `ChatClient`. Check documentation and code for your exact Spring AI release, and write integration tests against your deployed model adapter.

## 7. Returning Streams via Spring WebFlux

In reactive applications, a controller can return `Flux<String>` directly:

```java
@RestController
@RequestMapping("/api/rag")
public class RagController {

    private final ChatClient ragChatClient;

    public RagController(ChatClient ragChatClient) {
        this.ragChatClient = ragChatClient;
    }

    @GetMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream(@RequestParam String question) {
        return ragChatClient.prompt()
            .user(question)
            .stream()
            .content();
    }
}
```

`TEXT_EVENT_STREAM_VALUE` lets Spring WebFlux deliver content as Server-Sent Events. This minimal example illustrates a plain-text stream; production requires user authentication, permission checks, question length limits, error handling, and explicit event formatting. For SSE APIs carrying metadata, return `Flux<ServerSentEvent<...>>` to separate tokens, status, citations, and errors.

Avoid GET endpoints for sensitive or long questions if query strings could be recorded in access logs, browser history, or proxies. Use POST and configure streaming responses according to client needs.

### 7.1. Typed SSE Events

An SSE protocol can define events such as:

| Event | Content |
|---|---|
| `start` | Request ID, start status |
| `token` | A chunk of text content |
| `citation` | Backend-verified citations |
| `complete` | Stream completed successfully |
| `error` | Error code and client-safe message |

Illustrative example:

```java
public Flux<ServerSentEvent<String>> streamAnswer(String question) {
    Flux<ServerSentEvent<String>> tokens = ragChatClient.prompt()
        .user(question)
        .stream()
        .content()
        .map(part -> ServerSentEvent.builder(part)
            .event("token")
            .build());

    return Flux.concat(
        Flux.just(ServerSentEvent.<String>builder("started")
            .event("start").build()),
        tokens,
        Flux.just(ServerSentEvent.<String>builder("done")
            .event("complete").build())
    );
}
```

This is an illustrative structure; in production applications, `complete` must only be emitted when the stream terminates normally. If the stream errors, do not emit `complete`. Use `onErrorResume` to emit an `error` event with a sanitized error code and terminate the stream. Never send stack traces, internal prompts, or sensitive document contents to clients.

## 8. Assembling Stream Chunks into a Complete Answer

Elements emitted by `Flux<String>` do not necessarily correspond to complete words, sentences, or paragraphs. A chunk may contain just a few characters, punctuation, or partial Markdown. Never treat each chunk as a complete sentence.

If the final answer must be persisted, accumulate the chunks:

```java
String completeAnswer = ragChatClient.prompt()
    .user(question)
    .stream()
    .content()
    .collectList()
    .map(parts -> String.join("", parts))
    .block();
```

The snippet above waits until the stream completes and is only appropriate at synchronous boundaries such as CLI tools, test code, or background jobs designed to block. Never call `.block()` on a WebFlux event-loop thread or inside a reactive main path. If you need to both stream content and persist the completed text, use a stateful subscriber/service or `doOnNext` to accumulate while ensuring thread safety and memory limits.

Example using `StringBuilder` within a single subscription:

```java
StringBuilder accumulated = new StringBuilder();

Flux<String> stream = ragChatClient.prompt()
    .user(question)
    .stream()
    .content()
    .doOnNext(accumulated::append);
```

`doOnNext` runs only when subscribed. Do not read `accumulated` before the stream completes; if multiple subscriptions or requests share a builder, data will corrupt. Each request must have its own isolated accumulator.

## 9. Citations During Streaming

Citations are part of RAG trustworthiness. During streaming, the model may emit conclusions first and citations later, or split a citation across chunks. If the UI renders token by token, users may temporarily see a claim before its citation arrives.

Three common patterns exist:

1. **Inline citations in the streamed text:** the model emits source markers within the answer. The application parses markers once enough content arrives and verifies them against retrieved sources.
2. **Dedicated citation events:** the backend emits citation events directly from verified retrieval metadata. The UI renders sources independently of text tokens.
3. **Stream draft then final confirmation:** stream the draft answer, then emit a completion status along with backend-verified citations.

Do not let the model invent URLs or page numbers absent from metadata. Citations must be mapped from the `Document`'s `sourceDocumentId`, `version`, `title`, `page`, or `section`. When a user opens a source, the backend re-verifies permissions.

If product policy forbids showing unverified content, buffer the full response, validate it, and then return it call-style. If responsiveness is prioritized, show a "generating" indicator and mark the answer complete only after citation and final checks pass.

## 10. Streaming and Structured Output

Streaming free text is straightforward; streaming JSON or structured output is harder. A chunk may contain half a field name, a brace, or an incomplete value. Clients should not parse individual chunks as standalone JSON documents.

When valid JSON is required:

- Use an output schema or structured output supported by the model API.
- Buffer content until completion, then parse the whole payload.
- Validate schema and business constraints before saving or executing.
- If parsing fails or the stream truncates, mark the response incomplete.
- Never trigger side effects from unverified partial JSON.

For sensitive data or tasks with side effects, use `call()` to receive and validate the entire response before acting. If streaming is needed for progress display, separate progress events from the final command payload.

## 11. Backpressure and Buffer Limits

Reactive Streams provide backpressure so subscribers regulate data consumption speed. When downstream processing is slow, the system must not buffer unbounded data in memory.

In a RAG application, pay attention to:

- Token emission rate from the model vs. client receive/render speed.
- Buffers across provider, Spring AI, Reactor, and HTTP server.
- Size limits on accumulated responses if full text is stored.
- Concurrent stream counts and connection limits.
- Behavior when browser or mobile clients read slowly.
- Timeouts and cancellation when subscribers stop consuming.

Never use `collectList()` on potentially very long streams without bounds. If accumulation is needed, enforce maximum output tokens, maximum characters, or maximum duration, and handle limit breaches cleanly.

Never call `subscribe()` manually inside a controller and return a separate response. Return the publisher so the framework manages subscription and cancellation. Manual subscription breaks the link between HTTP request lifecycle and model stream, allowing work to continue after the client disconnects.

## 12. Cancellation When the User Disconnects

Users may close tabs, navigate away, or cancel requests mid-generation. When a subscriber cancels, Reactor can propagate the cancellation signal up the pipeline; whether the upstream provider request stops depends on the adapter and HTTP client.

The application should:

- Avoid creating detached subscriptions outside the request lifecycle unnecessarily.
- Track cancellation and release buffers, timers, and tracing scopes.
- Verify whether the model adapter propagates cancellation to the provider.
- Cancel retrieval or tool steps that have not started yet when possible.
- Record canceled requests for cost and UX analysis.
- Never mark a canceled response as successfully completed.

Cancellation does not guarantee the provider refunds or stops processing immediately. Some token cost may already have been incurred before the cancel signal arrives. Check provider semantics and record usage if a final response event is still received.

## 13. Mid-Stream Errors

With `call`, errors are typically returned before the application sees any final content. With `stream`, errors can occur after several chunks have already been emitted—for instance, the model streams three paragraphs and the provider connection drops on the fourth.

One handling approach:

```java
Flux<String> safeStream = ragChatClient.prompt()
    .user(question)
    .stream()
    .content()
    .onErrorResume(error -> {
        log.warn("RAG stream failed", error);
        return Flux.just("\n[Unable to complete the answer. Please try again.]");
    });
```

This is a simple example. In production, do not turn every error into plain text that clients cannot distinguish from model content. For SSE, emit a dedicated `error` event with a safe error code; for APIs returning `Flux<String>`, establish a documented error protocol or terminate the stream with an error signal.

Once partial content has been emitted, it cannot be recalled from the user's UI. Therefore, clearly indicate that the response is incomplete. Never append another fallback answer onto half-finished text as if it were a continuous, verified answer.

## 14. Timeouts and Deadlines

A streaming request can drag on due to slow retrieval, slow model generation, or slow client reads. Separate timeouts by stage:

- Authentication and request preparation timeout.
- Retrieval, embedding, and reranking timeout.
- Maximum wait for first token (time to first token).
- Maximum idle interval between two chunks if the provider stalls.
- Overall stream deadline.

Reactor offers timeout operators, but distinguish silent idle timeout between signals from an overall deadline. Example:

```java
Flux<String> answer = ragChatClient.prompt()
    .user(question)
    .stream()
    .content()
    .timeout(Duration.ofSeconds(30));
```

This illustrates an inter-signal timeout per the `timeout` operator semantics; it is not necessarily the total maximum duration of the entire stream if each chunk keeps arriving within the window. When an overall deadline is needed, set a separate request-wide timeout or deadline using the appropriate Reactor API. Also configure timeouts at the HTTP/provider layer rather than only stopping waiting at the application layer.

On timeout, emit an appropriate error state and record which stage failed. Do not automatically retry full generation after partial content has already been emitted if doing so would send two different answers inside the same stream.

## 15. call() or stream() by Scenario

| Scenario | Typically Suitable Choice | Reason |
|---|---|---|
| Short-answer API where caller needs full text | `call()` | Simple and easy to validate |
| Chat UI displaying incremental output | `stream()` | Reduces perceived wait time |
| Generating JSON that must be valid before saving | `call()` | Can parse and validate entire response |
| Background job generating reports | `call()` or bounded buffered stream | No need to emit tokens to a user |
| Long answers needing progress feedback | `stream()` | Users see content progressively |
| Model/provider lacks streaming support | `call()` | Uses supported invocation path |
| Required advisor only supports `call` | `call()` or replace advisor/architecture | Do not force streaming through an incompatible advisor |
| Citations must be verified before publishing | `call()` or buffer then validate | Avoids publishing unverified content |
| Agent performing side effects | Usually `call()` for final decisions | Do not execute from incomplete output |

The choice also depends on the client. Web UIs benefit from SSE; mobile clients may use another streaming transport. An internal service does not need streaming merely because the model supports it.

## 16. Observing Performance for call() and stream()

Do not measure total duration alone. For streams, measure time to first chunk and intervals between chunks.

| Metric | Meaning |
|---|---|
| End-to-end latency | Total time from request to completed response |
| Time to first token (TTFT) | Time from receiving request to first content chunk |
| Inter-token / chunk latency | Interval between emitted chunks |
| Retrieval latency | Time for query transformation, search, and post-processing |
| Generation duration | Time the model spends generating content |
| Input/output tokens | Input and output tokens per provider usage |
| Cancellation rate | Fraction of streams canceled by clients |
| Error-after-first-token rate | Fraction of errors occurring after partial content was emitted |
| Completion rate | Fraction of streams completing normally |

High TTFT can stem from retrieval, query transformation, or model startup latency. If retrieval dominates, switching from `call` to `stream` will not fix the root cause. Measure each stage independently.

Never log prompt contents or sensitive documents solely to measure latency. Attach request ID, trace ID, model ID, document count, token counts, and per-stage timings.

## 17. Cost Impact

`stream()` is not inherently cheaper than `call()`. Given the same model, prompt, context, and output, total generated tokens are comparable. Cost depends primarily on token counts, pricing, and additional pipeline calls.

Operational differences:

- Early client cancellation may reduce generated tokens if the provider halts generation promptly; verify per provider.
- If the application accumulates the full stream, memory and storage costs still grow with output length.
- Query transformation or reranking can trigger extra model calls prior to generation in both modes.
- Retrying an entire stream after a mid-stream failure can incur duplicate costs.
- Long-lived streams hold connections and server resources longer.

To optimize, cap output tokens, set deadlines, avoid unnecessary generation retries, and enable only necessary RAG steps. Track actual usage rather than assuming streaming carries different pricing.

## 18. Security When Streaming RAG Answers

Streaming delivers content to clients earlier, meaning emitted text cannot be recalled if a final check uncovers an issue.

Principles:

- Authenticate and apply ACL/tenant filters before retrieval.
- Never place unauthorized documents into prompts.
- Never stream internal metadata, system prompts, or debug info.
- Treat retrieved documents as untrusted data; prompt injection must be mitigated before generation.
- If output content filtering is required, decide clearly whether incremental checks suffice or full buffering is necessary.
- Emit citations only from backend-verified source metadata.
- When the client cancels, release resources and stop sending data.

If product policy requires moderating the entire answer before display, direct token streaming may be inappropriate. Use `call`, or buffer the stream in a staging area, validate it, and release afterward. Base this decision on application security and UX requirements.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `stream()` makes the model answer more accurately | It changes response delivery, not retrieval or generation quality |
| Streaming always reduces total time | It usually lowers perceived TTFT; total completion time can be similar |
| Every advisor works with `stream` | The advisor must implement the corresponding stream path; verify implementation |
| Every chunk is a complete word or sentence | Chunks are transport pieces and may split mid-word, mid-sentence, or mid-JSON |
| Receiving the first token means the request succeeded | The stream can still error or cancel before completing |
| `collectList()` is always safe | Long streams can consume excessive memory; enforce output and time limits |
| `cancel()` guarantees the provider stops and refunds | Cancellation propagation depends on adapter, HTTP client, and provider; costs may already accrue |
| Citations naturally appear correctly in text streams | Citations require backend-verified source metadata |
| JSON can be parsed chunk by chunk | Accumulate until JSON is complete or use an appropriate streaming parser |
| `.block()` inside a controller is a simple way to consume a stream | Blocking defeats reactive execution and can stall the event loop |

## 20. Implementation Checklist

- [ ] Determined whether the endpoint needs a complete response or incremental content.
- [ ] Verified chat model/provider supports streaming.
- [ ] Verified every advisor in the RAG pipeline supports `call`, `stream`, or both.
- [ ] Confirmed retrieval does not repeat unintentionally on the stream path.
- [ ] Chosen `content()` or `chatResponse()` based on data requirements.
- [ ] Reactive endpoints return publishers without blocking via `.block()`.
- [ ] Defined an SSE protocol distinguishing `token`, `citation`, `complete`, and `error` where needed.
- [ ] Enforced limits on output tokens, buffers, duration, and concurrent streams.
- [ ] Handled cancellation, timeouts, backpressure, and mid-stream errors.
- [ ] Treated stream chunks as transport fragments rather than sentence or JSON boundaries.
- [ ] Built citations from backend source metadata with permission checks.
- [ ] Marked responses clearly as incomplete when errors occur after the first token.
- [ ] Measured TTFT, end-to-end latency, tokens, cancellation, and error rates.
- [ ] Evaluated moderation requirements prior to publishing streamed content.

`call()` fits when an application needs a complete response for validation, persistence, or downstream actions; `stream()` fits when delivering incremental content to interactive UIs. In RAG, retrieval and context augmentation must still execute in proper order, advisors must support the stream path, and the application must manage partial outputs, citations, backpressure, cancellation, and mid-stream failures. Choose the invocation mode based on business requirements and measure both answer quality and response experience.

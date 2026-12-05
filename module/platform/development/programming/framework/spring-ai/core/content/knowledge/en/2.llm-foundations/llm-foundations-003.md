# Context Window and Input/Output Budgets

In an application using Spring AI, every model call must package enough information for the model to understand the request and generate an answer. The outbound payload may include system instructions, the current question, conversation history, retrieved documents, tool definitions, and multimodal data. All of these consume the model's resources together. Without managing this data volume, the application can hit context-limit errors, truncated answers, higher costs, or less stable outputs.

This lesson explains how to read context limits, build a token budget for inputs and outputs, and apply those principles when building applications with Spring AI Core. The examples use foundational APIs such as `ChatClient`, `ChatModel`, `Prompt`, `PromptTemplate`, and `ChatResponse`; specific limits still depend on the configured provider and model.

## Learning Objectives

After this lesson, you can:

- Distinguish between tokens, the context window, input limits, and output limits.
- Estimate budgets for the system prompt, question, history, retrieved data, and tools.
- Design truncation or summarization strategies when the budget is exceeded.
- Set output limits appropriate for the task and recognize the risk of truncated answers.
- Monitor token usage via `ChatResponse` metadata and test budget policies.

## 1. Tokens and the Context Window

### What Is a Token?

A token is the unit a model uses to represent input and output text. A token can be a short word, part of a word, punctuation, or a character sequence. Therefore, character counts and word counts do not convert accurately into token counts. Vietnamese text, source code, JSON, proper nouns, and symbol-heavy content can be tokenized differently from ordinary English prose.

For example, two passages with the same number of characters can still consume different numbers of tokens. A passage containing Java code, file paths, UUIDs, or JSON typically tokenizes differently from narrative prose. Thus, rules of thumb like "every four characters is one token" are only good for rough estimates and are unsuitable for deciding whether a request is guaranteed to fit within limits.

### Context Window

The *context window* is the maximum number of tokens a model can process in a single invocation as defined by the model and API. In many APIs, this budget covers both input tokens and the tokens allocated for generated content. Some providers also enforce separate limits for input or output, so you need to read all applicable limits together rather than looking only at a single advertised context-window number.

The input is not just the user's question. It can include:

| Component | Example | Why it consumes tokens |
|---|---|---|
| System prompt | Role, rules, response format | Sent on every request unless the application reuses it via a provider-specific mechanism |
| Application prompt | Business instructions, evaluation criteria | Content the model must read before answering |
| Current question | Content the user just entered | Varies with each turn |
| Conversation history | Previous user and assistant turns | Maintains conversational flow but grows over time |
| Retrieved data | Document chunks fetched via RAG or search | Can consume most of the budget if too many chunks are retrieved |
| Tool definitions | Tool names, descriptions, parameter schemas | The model must read them to decide whether to call a tool and which arguments to pass |
| Tool results | JSON, records, query results | Fed back into the context on the subsequent call round |
| Multimodal data | Images, audio, or other content | May be converted into tokens or billed units specific to the model/provider |

The output also consumes capacity. Allocating too few tokens for the output can cause the model to stop mid-sentence, mid-JSON object, or before completing a list. Allocating too many tokens can leave less room for input and increase costs even when the task only needs a brief answer.

### Three Limits to Distinguish

When configuring a model, identify at least three parameters:

1. **Context window (`C`)**: the total context budget allowed by the model/API in a single call.
2. **Input limit (`Imax`)**: the maximum number of input tokens accepted by the endpoint or model, if the provider publishes a separate limit.
3. **Output limit (`Omax`)**: the maximum number of tokens that can be generated in a single call.

Not all providers name or publish these limits in the same way. Some models have separate input and output limits; some APIs enforce an additional combined limit. Option names in Spring AI configuration can also vary by provider or version. Check the documentation for the specific model and adapter you are using before choosing values.

## 2. Budgeting Tokens for a Request

A request should have an explicit budget before it is sent to the model. You can model the input as follows:

\[
T_{in} = T_{system} + T_{prompt} + T_{user} + T_{history} + T_{retrieval} + T_{tools} + T_{media} + T_{overhead}
\]

Here, `T_overhead` represents message structure, formatting, metadata, or request-framing overhead that the application's estimator must account for. For multimodal data, accounting can differ significantly from plain text.

Let `Rout` be the expected tokens reserved for output and `S` be a safety margin. The input budget should satisfy:

\[
T_{in} \leq \min(I_{max}, C - R_{out} - S)
\]

At the same time:

\[
R_{out} \leq O_{max}
\]

If the provider does not publish a separate input limit, the application must still ensure that total input plus the reserved output allowance does not exceed the supported context limit. A safety margin helps prevent cases where the application's estimator undercounts compared to the provider's actual token calculation.

### Budget Allocation Example

Suppose the model in use has the following illustrative limits:

| Parameter | Hypothetical value |
|---|---:|
| Context window `C` | 16,384 tokens |
| Input limit `Imax` | 12,000 tokens |
| Output limit `Omax` | 2,000 tokens |
| Safety margin `S` | 500 tokens |
| Expected output `Rout` | 1,500 tokens |

The input budget is `min(12,000, 16,384 - 1,500 - 500) = 12,000` tokens. The application can allocate this input token budget as follows:

| Component | Budget |
|---|---:|
| System prompt and rules | 500 |
| Current question | 800 |
| Conversation history | 2,800 |
| Retrieved documents | 6,500 |
| Tool schemas | 1,200 |
| Structure and estimated overhead | 200 |
| **Total input** | **12,000** |

The numbers above only illustrate planning; they are not default limits of Spring AI or any specific model. Whenever the model, provider, tools, or content change, the application needs to recalculate the budget.

### Which Components Should Be Prioritized?

Do not divide tokens equally across every part. Prioritize by the role of the data:

- Preserve critical system instructions and security constraints intact.
- Reserve enough space for the current request and mandatory data needed to answer.
- Keep only past conversation turns that remain relevant to the current goal.
- Select highly relevant retrieved chunks and avoid sending duplicate segments.
- Include only the tool schemas and tool results needed for the current reasoning step.
- Choose the output budget based on the response length and format the application actually requires.

If a request exceeds the limit, trim lower-value content first. Do not arbitrarily truncate the entire prompt, as doing so can strip away critical conditions or cut off the beginning of an instruction.

## 3. Applying Budgets in Spring AI Core

Spring AI provides abstractions for applications to work with multiple providers. `ChatModel` is the lower-level entry point for calling a model; `ChatClient` provides a fluent API for building requests; `Prompt` holds messages and call options; `PromptTemplate` helps populate data into templates; `ChatResponse` holds the returned result and metadata.

These classes standardize how requests are constructed, but they do not make token limits identical across providers. The application must still know which model is selected and configure limits accordingly.

### Using Templates to Control Input Content

Templates separate stable instructions from per-request data. Limit the length of data inserted into a template and avoid passing an entire business object into a prompt when only a few fields are needed.

Example using `ChatClient` with a template parameter:

```java
ChatResponse response = chatClient.prompt()
    .system("Answer concisely, using only the provided facts.")
    .user(user -> user.text("""
        Summarize the following content in at most three bullet points.

        Content:
        {document}
        """)
        .param("document", selectedDocument))
    .call()
    .chatResponse();
```

In this example, `selectedDocument` must be selected and trimmed before being placed into the request. A template does not enforce token limits on its own. If `selectedDocument` spans hundreds of pages, the prompt can still blow past the budget even though the template structure looks compact.

With `PromptTemplate`, you can construct a prompt from a template and a parameter map and send it through `ChatModel`. Whether using `PromptTemplate` or `ChatClient`, the rule is the same: check the data size after parameter substitution, including the system message and any other messages sent in the same request.

### Setting Output Limits per Task

Output limits are typically passed through `ChatOptions` or provider-specific configuration used by Spring AI. Choose values based on the desired result:

- Classification or extracting a few fields: small budget.
- Customer support replies: moderate budget sufficient for a clear answer.
- Multi-section reports or analyses: larger budget, though splitting into multiple steps should be considered.
- Generating JSON or structured output: account for field names, brackets, values, schemas, and any explanations if included.

Do not assume a property name like `maxTokens` applies uniformly to every provider. An adapter may use a different name or interpretation, especially when a provider's API distinguishes completion tokens from generated tokens. Configure the options for the adapter you are using and verify real requests in an integration environment.

An output limit is a generation ceiling, not a guarantee that the model will consume all of those tokens. Setting the ceiling too low can break JSON or cut off conclusions. For structured output, request a clear schema, cap list sizes or field lengths, and validate the result upon receipt.

### Reading Usage from `ChatResponse`

When a provider returns token usage metadata, Spring AI can expose it via `ChatResponse` metadata. You can log input, output, and total tokens to compare against the application's estimates:

```java
ChatResponse response = chatModel.call(prompt);

var usage = response.getMetadata().getUsage();
if (usage != null) {
    log.info(
        "AI token usage: prompt={}, completion={}, total={}",
        usage.getPromptTokens(),
        usage.getCompletionTokens(),
        usage.getTotalTokens()
    );
}
```

Usage metadata may be absent depending on the provider, model, or request type. Therefore, handle the `usage == null` case and keep the application's input estimator as a reference baseline. Provider-reported token counts after a request are useful for calibrating estimates, but they cannot prevent an oversized request before it is sent.

When using `ChatClient`, you can retrieve `ChatResponse` from the `call()` result to read metadata instead of fetching only the content string. If the application only calls `.content()`, usage information may no longer be available in the value passed to the business layer.

## 4. Managing History, RAG, and Tools

### Keeping Conversation History Bounded

If the entire history is sent on every turn, token usage grows over time. A long conversation can exceed limits even when the new question is only a few words long.

Common strategies:

1. **Sliding window**: keep the most recent turns and drop older ones.
2. **History summarization**: condense older turns into a short summary, then retain the summary alongside recent turns.
3. **Structured state storage**: persist essential facts such as user choices, entity IDs, or workflow progress in application state; inject only relevant fields into the prompt.
4. **Hybrid approach**: keep the system prompt, required state, a summary, and a small window of recent turns.

Spring AI provides chat memory abstractions for managing conversation messages. When choosing a storage mechanism or capping message counts, define clearly what is kept, what is summarized, and what is reloaded from business data. Chat memory does not replace a token budget policy: a cap by message count does not guarantee a token limit, because individual messages can vary widely in length.

### Bounding RAG Data

In a retrieval-augmented generation (RAG) flow, the application fetches relevant document chunks and adds them to the prompt. Increasing the number of retrieved chunks does not always improve answers. Many chunks may be duplicated, outdated, or only partially relevant, while consuming budget needed for the question and answer.

A practical pipeline includes:

- Splitting documents into chunks sized to match content structure.
- Retrieving a candidate set, then ranking or filtering by relevance.
- Deduplicating chunks and stripping metadata not needed to answer.
- Setting a maximum token budget for all context injected into the prompt.
- If still too long, selecting the highest-priority chunks or generating a source-attributed summary.

Do not simply chop text by character count at the end of a string. That can cut off conclusions, headings, or source attributions of a chunk. Trim along chunk, sentence, or field boundaries while preserving source metadata so answers remain traceable.

### Accounting for Tool Schemas and Tool Results

When the model can invoke tools, the request may carry tool names, descriptions, parameter schemas, and results from previous calls. Overly long schemas or vague tool descriptions raise costs and make it harder for the model to choose the right tool.

Keep tool descriptions concise, expose only tools relevant to the current task, and cap the size of returned results. For example, if a database query tool returns thousands of rows, the application layer should filter, paginate, or aggregate before passing results back to the model. Each subsequent tool-call round must recalculate the budget because the new request may carry both history and tool outputs.

## 5. Streaming, Structured Output, and Multimodal

### Streaming Does Not Remove Output Limits

With streaming, Spring AI can emit content incrementally so the UI renders early. Streaming changes how results are received, not the model's token limits. Total generated tokens are still governed by the output limit and the request's context budget.

Example:

```java
Flux<String> answerStream = chatClient.prompt()
    .user("Briefly explain how the context window works.")
    .stream()
    .content();
```

Emitted chunks do not necessarily align with token boundaries or complete sentences. The UI should handle early stream termination, mid-stream errors, or user cancellation. If the answer needs to be persisted, concatenate received chunks and verify completion status before treating it as a complete result.

### Structured Output Needs Budget for Structure

When asking the model to return JSON or map to a Java class, the output budget must cover field names, delimiters, values, arrays, and nested structures. An object with many fields or a long list can consume more tokens than a short prose answer.

To keep results within limits:

- Request only fields that are truly needed.
- Cap list lengths and string lengths.
- Avoid repeating verbatim input content inside every field.
- Validate the result after parsing; do not treat successful parsing as proof of business-logic correctness.
- If the result is large, split it into keyed sections or paginate instead of requesting one giant object.

### Multimodal Inputs Have Separate Accounting

A message can contain text alongside images, audio, or other multimodal data. Media payloads may be converted into patches, crops, frames, or internal representations depending on the model. Thus, you cannot predict the cost of an image solely from file size or character count of a caption.

When working with multimodal inputs:

- Confirm that the model and provider support the exact media type, resolution, and format being sent.
- Limit the number of images, frames, audio clips, or duration according to task requirements.
- Downscale resolution or sample frames selectively when input quality permits.
- Budget for both the accompanying text and the media payload.
- Monitor actual usage from the provider to calibrate estimates.

## 6. Handling Budget Overruns

Context-limit errors usually appear when a provider rejects a request because the input is too large or there is no room left for combined input and output. Another situation is when the request is accepted, but the model stops because it hits the output generation limit. These two cases require different handling.

| Symptom | Possible cause | Mitigation |
|---|---|---|
| Provider rejects request due to context length | Input is too long or no room remains for output | Re-estimate the request, trim history or retrieved context, check model limits |
| Answer stops mid-response | Hit output limit or stream was interrupted | Inspect finish reason and stream state; raise limit if appropriate or split the task |
| Incomplete JSON | Output budget too small for schema and data | Reduce fields/items, increase budget, or split output into multiple parts |
| Cost grows over the conversation | History, tool output, or RAG context accumulating | Use a sliding window, summarization, and tool-output filtering |
| Estimate is lower than actual usage | Different model tokenizer, missing overhead, or media | Calibrate against provider usage and increase the safety margin |

A controlled recovery flow should proceed in order:

1. Record the provider, model, error type, and estimated size of each component.
2. Identify parts that can be reduced without losing the core request.
3. Rebuild the prompt after trimming old history, filtering RAG chunks, or compacting tool outputs.
4. Re-estimate the budget before resending the request.
5. Limit the number of retries; if still insufficient, split the task or return an error the application layer can handle.

Do not blindly retry the exact same request multiple times when the error indicates a size overrun. Nor should you automatically shrink the system prompt or drop security constraints just to make a request fit the context window. If failing over to a fallback model, reapply the new model's limits and tokenizer because context window, quality, and pricing may differ.

## 7. Security and Reliability When Trimming Prompts

A token budget is a resource management control, not a security control. Do not place API keys, passwords, access tokens, or unnecessary personal data into prompts merely because a model has a large context window.

When a prompt contains user-supplied documents or retrieved data, treat that content as untrusted data. Keep system instructions separate, mark clear boundaries between instructions and data, and do not allow text inside documents to override application policies. When trimming, preserve critical boundaries and instructions; cutting mid-paragraph can make the context ambiguous.

Model outputs must also be verified before use. For structured output, validate types and business rules. For tool calls, enforce permissions and validate arguments on the application side. For streaming, do not execute side effects based solely on a partial, incomplete response.

## 8. Testing Budget Policies

Do not test against only a single sample response. LLM outputs are non-deterministic: the same prompt can yield answers that vary in phrasing and length. Testing should focus on bounds, recovery behavior, and business invariants.

Useful test categories:

- **Budget planner unit tests**: verify component totals, input limits, safety margins, and output limits are computed accurately.
- **Boundary tests**: test requests just below, exactly at, and above the allowed budget.
- **Truncation tests**: ensure old history and less relevant RAG chunks are dropped first, while system instructions and the current question are preserved.
- **Large-payload tests**: use long documents, large tool outputs, multi-turn conversations, and prompts with JSON.
- **Provider integration tests**: verify the real model accepts configured limits and returns usage metadata when supported.
- **Streaming tests**: simulate normal completion, mid-stream failure, and client-side cancellation.
- **Structured output tests**: verify parsing, schema compliance, and business rules rather than comparing fixed JSON strings.

For unit tests, you can use a fake or mock `ChatModel` to test how the application constructs `Prompt` objects and handles responses. Call real models only in controlled integration tests to verify provider behavior. Do not assert that token counts stay constant across model versions or tokenizers; assert bounds and appropriate tolerance ranges instead.

## 9. Observing Usage in Production

To calibrate budgets, log the following metrics per request or per request group:

- Selected provider and model.
- Input tokens, output tokens, and total tokens reported by the provider, when available.
- Pre-send estimated token count and variance against actual usage.
- Latency, completion status, finish reason, or error category.
- Number of RAG chunks, history messages, included tools, and budget-overrun recoveries.
- Task type and budget policy version.

Do not log full prompts or sensitive data just to track tokens. Instead, log sizes, component counts, obfuscated request IDs, and required metadata. Avoid using user IDs or continuously changing values as high-cardinality metric labels.

When comparing models, evaluate output quality, input tokens, output tokens, latency, and error rates together. A model with a larger context window is not automatically the better choice: long requests can increase cost, dilute critical information, and make responses harder to control.

## 10. Workflow for Applying This to a Spring AI Feature

When adding a new LLM feature, you can follow this workflow:

1. Define the required output: short text, JSON, a list, or multimodal content.
2. Choose the provider/model and look up context, input, and output limits along with media/tool capabilities.
3. List prompt components: system, template, user input, history, retrieval, tool schemas, and media.
4. Set the output budget and safety margin; derive the remaining input budget from them.
5. Implement an estimator aligned with the model or provider; clearly label it as an estimate if an exact tokenizer is not used.
6. Trim by priority: stale data, duplicate data, less relevant chunks, and only then consider reducing other optional content.
7. Invoke the model via `ChatClient` or `ChatModel`, read `ChatResponse`, and record usage metadata if available.
8. Check completion status, validate outputs, and handle limit errors with a bounded retry count.
9. Monitor actual usage to tune budgets by task and model.

## Conclusion

The context window is the per-call resource boundary of a model. For a Spring AI application to operate reliably, you must account for the system prompt, question, history, RAG data, tool schemas and results, media, and expected output together. `ChatClient`, `PromptTemplate`, `ChatModel`, and `ChatResponse` provide the integration points to build, send, and observe requests; the budgeting policy itself still has to be designed at the application layer for the actual model and provider.

A well-budgeted request keeps essential data, leaves enough room for the answer, inspects usage after the call, and has a clear recovery path when limits are exceeded. That helps control cost, reduce errors, and make LLM feature behavior more predictable.

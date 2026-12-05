# Allocating the Context Window for Instructions, History, RAG, Tools, and Output

> **Chapter:** Context Budget  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Scope:** Designing a token budget when using `ChatClient` with `ChatMemory`, `ChatMemoryRepository`, Advisors, Vector Store (RAG), tool calling, and model output. This lesson emphasizes privacy, cost, and consistency.

## 1. Context: A Prompt Contains More Than Just the Question

An AI tutor for Java learners receives a request:

> “Explain the difference between ChatMemoryRepository and semantic memory; based on the history I have asked, cite the documentation, and write a Java example.”

Before responding, the application may need to provide:

- **Mandatory instructions:** tutor role, security rules, response formatting.
- **Current question:** the content the user just sent, possibly including a Java code snippet.
- **Conversation history:** messages read by `MessageChatMemoryAdvisor` from `ChatMemory` by ID.
- **RAG documents:** chunks retrieved from `VectorStore` via `QuestionAnswerAdvisor`.
- **Tool definitions:** names, descriptions, and JSON schemas of permitted tools.
- **Tool results:** content returned by tools in subsequent model invocation rounds.
- **Output:** a token reserve for the model to generate the answer or valid JSON.

All of these can affect token usage. If you only limit history without accounting for RAG or tool definitions, a request can still exceed the model's processing capacity. Conversely, a prompt that has not exceeded the limit can still contain too much irrelevant context, increasing latency, cost, and degrading answer quality.

**Goal:** allocate each part deliberately, trim the right content, preserve enough output space, and verify actual consumption.

### Learning Objectives

After this lesson, you will be able to:

1. Explain context window, input tokens, output reserve, and margin.
2. Create a token allocation table for instructions, user input, ChatMemory, RAG, tool definitions, tool results, and output.
3. Distinguish `maxMessages` from actual token limits.
4. Estimate tokens, measure `Usage`, and calibrate the budget per model/provider.
5. Limit RAG chunks and tool results without losing access permissions or important formatting.
6. Design post-Advisor checks and recalculate the budget when a tool loop calls the model multiple times.
7. Handle long history, summarization, streaming, context-exceeded errors, sensitive data, and concurrent updates.

## 2. Context Window and Types of Limits

The context window is the token capacity that a model or endpoint can process in a single inference call, according to the provider's rules. Never assume all models have the same size or counting rules.

A useful expression for the budgeting step:

\[
T_{\mathrm{system}}+T_{\mathrm{user}}+T_{\mathrm{history}}+
T_{\mathrm{RAG}}+T_{\mathrm{tool\_schemas}}+
T_{\mathrm{tool\_results}}+T_{\mathrm{output}}+
T_{\mathrm{margin}}\leq T_{\mathrm{limit}}
\]

| Group | Example content | Modifiable? |
| --- | --- | --- |
| System/instructions | System prompt, security rules, output format | Change only per approved design; never drop policies |
| User | Current question, code snippet | Can split the task; do not silently truncate |
| History | Messages selected by the Memory Advisor | Select turns, summarize, or condense |
| RAG | Document snippets with sources and access control | Filter, rerank, limit tokens |
| Tool schemas | Descriptions and JSON schemas of tools | Attach only tools needed for the task |
| Tool results | JSON, text returned by tools | Paginate, select fields, summarize with sources |
| Output reserve | Tokens for the model to generate the answer | Reserve upfront, suited to the request |
| Safety margin | Buffer for overhead and estimation error | Should not be eliminated |

The formula above is a **planning model**, not the provider's official counting method. Some models publish separate input limits, output limits, and total limits; there may also be reasoning tokens, role structures, multimodal tokens, and counting rules not visible in plain text.

### 2.1. Distinguishing the Limits

- **Context limit:** the size of information allowed to be processed in a single model call.
- **Input token limit:** the input token cap if the provider specifies one separately.
- **Output limit:** the ceiling on the number of tokens the model is allowed to generate; this can also depend on the model and endpoint.
- **Application token budget:** internal policy on how many tokens to spend on a single request.
- **Rate limit/quota:** request or token quotas over time, not synonymous with the context window.
- **Monetary budget:** total cost of input, output, embeddings, tools, and retries.

A request can still be under the context limit yet exceed the cost budget; or remain within the daily quota yet still be rejected because the prompt sent is too long.

### 2.2. Do Not Count Tokens by Word or Character Count

The token count depends on the model's tokenizer, language, Vietnamese text, JSON, source code, role markers, and multimodal content. Rules of thumb like “1 token = 1 word” or “4 characters = 1 token” are only rough guesses and should not be used as the final verification step.

Beyond plain text, tool schemas and provider formatting can add overhead. Therefore, you must **estimate with a compatible tokenizer, leave a margin, and measure actual usage**.

## 3. Example of a 32,000-Token Budget

Suppose a model has an **illustrative assumed total limit of 32,000 tokens**. We want to reserve space for a long answer and several tools.

| Component | Budgeted tokens |
| --- | ---: |
| Instructions and policy | 1,800 |
| Current question | 1,200 |
| ChatMemory history | 8,500 |
| RAG documents | 10,500 |
| Tool definitions | 3,200 |
| Output reserve | 4,200 |
| Margin | 2,600 |
| **Total** | **32,000** |

\[
1\,800+1\,200+8\,500+10\,500+3\,200+4\,200+2\,600=32\,000
\]

~~~mermaid
flowchart LR
    C["Context budget 32,000"]
    S["Instructions 1,800"]
    U["Current user 1,200"]
    H["History 8,500"]
    R["RAG 10,500"]
    T["Tools 3,200"]
    O["Output 4,200"]
    M["Margin 2,600"]
    C --> S
    C --> U
    C --> H
    C --> R
    C --> T
    C --> O
    C --> M
~~~

These numbers are **allocation ceilings**, not targets that must be filled. If RAG only has 2,000 relevant tokens, do not pull in low-quality documents just to fill the remaining space.

When tools execute and return results, **the next round's budget must include tool results**; do not treat the 3,200 tokens of tool schemas as the total cost across all tool-calling rounds.

### 3.1. Adjusting Allocation by Task

| Task type | Priority | Can reduce |
| --- | --- | --- |
| Short definition | Instructions, user, short output | Unneeded history/RAG/tools |
| Follow-up conversation | Recent turns, current facts | Old repetitive turns |
| Document Q&A | Sourced RAG, citations, output | Chunks without answers |
| Fixing Java code | Source code, instructions, output | Unrelated history |
| System query | Needed tools and space for results | Unrelated tools |
| Generating JSON | Schema/format and sufficiently large output | Unnecessary extra context |

**Do not trim security policies or the current question just to keep more history/RAG.** If mandatory content already exceeds the limit, you must split the problem or choose an appropriate model.

## 4. Priority Order When Trimming Is Necessary

A consistent token-reduction policy typically follows this order:

1. Preserve mandatory instructions and access controls.
2. Preserve the current question, or split the task transparently.
3. Reserve sufficient output capacity to complete the request.
4. Declare only tools that are truly needed and permitted.
5. Keep recent, still-valid conversation turns with intact boundaries.
6. Select RAG snippets with sources, matching tenant/ACL, and close relevance to the question.
7. Remove duplicate passages, outdated documents, and metadata unnecessary in the prompt.
8. If it still does not fit, switch to multi-step processing instead of cutting arbitrarily.

This is a reference order, not an immutable formula. For questions based on legal documents, authorized RAG documents may need higher priority than history. However, **access permissions must be verified before retrieval**, regardless of budget.

### 4.1. Appropriate Techniques

| Technique | When useful | Risk |
| --- | --- | --- |
| Keep last N turns | Follow-up chat | Losing important older facts |
| Summarize distant history | Conversations of hundreds of turns | Inaccuracies or lost details |
| Rerank RAG | Many chunks on the same topic | Additional processing cost |
| Limit `topK` | Reducing number of vector results | Does not bound tokens per chunk |
| Limit chunk size | Avoiding overly long passages | May lose source/context |
| Deduplicate | Same passage retrieved by multiple Advisors | May mistakenly drop a needed passage |
| Filter tools | Too many default schemas | Filtered-out tools cannot be called |
| Paginate tools | Results with thousands of records | Must manage follow-up queries |
| Choose another model | Required content cannot be split | Different cost and data policy |

## 5. ChatMemory: maxMessages Is Not maxTokens

Spring AI's `MessageWindowChatMemory` maintains a window by **message count**. According to current documentation, the default is 20; eviction can preserve system messages and avoid cutting mid-turn.

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemoryRepository repository =
        new InMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(12)
        .build();
~~~

`maxMessages(12)` **does not mean** 12 Q&A turns, 12,000 tokens, or a prompt within the model's limit.

For example, a single message containing 15,000 tokens of Java code is still **one message**. Moreover, the Memory Advisor is only one of several sources injecting data into the prompt; RAG, tool definitions, and the current question each consume tokens separately.

### 5.1. Sent History vs. Stored History

Distinguish between:

- **Business history**: all messages exchanged, if the application requires storing and reviewing them.
- **ChatMemory storage**: messages still retained by the window policy for a `conversationId`.
- **Prompt view**: messages actually selected for the model to read in a single call.

With `MessageWindowChatMemory`, changing the window can cause the repository to store a truncated snapshot. Increasing `maxMessages` after old messages have already been evicted **does not restore them**.

If the product requires full history for auditing, use an event log or a separate history store. Do not overwrite the repository just to shrink one prompt if doing so destroys records that must be retained.

### 5.2. Selecting History by Tokens

1. Fetch messages belonging to the authenticated conversation ID.
2. Estimate the token count of each message/turn.
3. Keep the most recent turn **intact** first, instead of separating the assistant reply from the user message.
4. Drop older turns if the budget runs out.
5. When needed, use sourced summaries or long-term retrieval to recover older facts.
6. Never turn untrusted historical data into system instructions.
7. Re-check total tokens after the Memory Advisor injects content into the prompt.

If a turn contains a tool result and is too long, it may be necessary to summarize authorized results or paginate; never arbitrarily truncate JSON.

### 5.3. API Upgrade Note

Spring AI notes that `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are **deprecated as of 2.1.0**, slated for removal in 3.0.0; new applications are guided toward **Session Memory**. Session Memory separates the event log from the view used as a prompt, making it suitable for trimming context while preserving original records. This lesson still uses ChatMemory because that is the module's scope.

## 6. RAG: Retrieve the Right Documents First, Select by Tokens Second

`QuestionAnswerAdvisor` can retrieve documents from a Vector Store and append them to the question content. Example:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                QuestionAnswerAdvisor.builder(vectorStore)
                        .searchRequest(SearchRequest.builder()
                                .topK(4)
                                .similarityThreshold(0.70d)
                                .build())
                        .build())
        .build();
~~~

`chatModel` and `vectorStore` are pre-configured components. The example limits **result count** and **similarity threshold**, not token count.

Four chunks of 5,000 tokens each can still produce a 20,000-token RAG section. Therefore, additional steps are needed:

- Apply **tenant/ACL filters** from the backend before retrieval.
- Rerank by likelihood of containing the answer, not merely being on the same topic.
- Deduplicate across chunks, documents, and history.
- Estimate tokens of the final passage actually placed into the prompt, including citations/headers.
- Select according to a dedicated RAG budget.
- When a chunk is too long, select useful excerpts or create a sourced summary.

Example of a 4,000-token RAG limit:

~~~text
Chunk R1: 1,600 tokens, direct answer         -> select
Chunk R2: 1,300 tokens, supplementary example -> select
Chunk R3: 2,200 tokens, duplicates R1         -> drop
Chunk R4:   800 tokens, new definition        -> select
Total selected: 3,700 tokens
Reserve:          300 tokens
~~~

`topK(4)` does not mean 4,000 tokens. Measure the final content and adjust with an explicit limit.

### 6.1. Do Not Confuse Memory Retrieval with Document RAG

`MessageChatMemoryAdvisor` fetches the most recent messages from ChatMemory; `QuestionAnswerAdvisor` fetches documents to help answer questions. `VectorStoreChatMemoryAdvisor` fetches semantically similar conversational memories from a Vector Store scoped to its conversation ID.

If you attach multiple Advisors to the same ChatClient, check for duplicate injected content, write timing, and separate permission filters for each source. A `conversationId` parameter in the Advisor context **does not automatically apply to every custom RAG query**.

### 6.2. Permission Filters Matter More Than Token Limits

Data belonging to another tenant, even if relevant and very short, must never enter the prompt. Spring AI supports `QuestionAnswerAdvisor.FILTER_EXPRESSION` to choose a per-request filter; the filter must be constructed by the backend from the authenticated user/tenant and permissions, never letting the client supply arbitrary conditions that bypass ACLs.

## 7. Tool Calling: Account for Both Schemas and Results

Even when the model does not invoke a tool, tool definitions still consume tokens because the model must read names, descriptions, JSON schemas, and parameter specifications.

An application with many tools such as checking course progress, exam schedules, assignments, and student info should not attach every tool to every request.

~~~java
String answer = chatClient.prompt()
        .user("Show me my Java learning progress")
        .tools(progressTools)
        .call()
        .content();
~~~

`progressTools` is an object with valid `@Tool` methods, or configured callbacks/providers. `defaultTools(...)` applies by default; per-request `.tools(...)` **are added**, not necessarily replacing default tools. If you want to shrink schemas and restrict permissions, limit default tools and control the actual tool list before calling.

### 7.1. Why Recalculate When Tools Return Results?

~~~mermaid
sequenceDiagram
    participant Client as ChatClient
    participant Model as ChatModel
    participant Tool as Tool
    Client->>Model: Prompt + schema
    Model-->>Client: Request tool call
    Client->>Tool: Authorized execution
    Tool-->>Client: JSON / text result
    Note over Client: Build new prompt including tool result
    Client->>Model: Prompt + tool result
    Model-->>Client: Answer or next tool call
~~~

A single user request can involve multiple model invocations. Every round must satisfy:

\[
T_{\mathrm{input},k}+T_{\mathrm{output-reserve},k}
+T_{\mathrm{margin},k}\leq T_{\mathrm{limit},k}
\]

Do not treat tool result tokens in later rounds as 0 simply because they were not present at the start.

### 7.2. Reduce Tool Results at the Right Place

- Design tools to return **only required fields**, instead of entire records.
- Apply pagination and `limit` in query APIs.
- Return summaries and reference IDs for large datasets.
- Keep JSON structure valid; do not use arbitrary `substring` calls that corrupt data.
- Limit tool rounds, timeouts, and retries.
- Only invoke authorized tools; trimmed schemas must not strip away security checks.

Tool results can participate in the context of a single call, but **that does not mean all intermediate tool messages are persisted long-term by ChatMemory**. If tool calls must be audited, use an appropriate history store or Session Memory.

## 8. Reserve Output Space Upfront

If a task requires generating substantial Java code or long JSON, the output reserve must be protected before inserting RAG/history.

Unreasonable example:

~~~text
Context: 32,000 tokens
Prompt after Advisors: 31,500 tokens
Remaining ~500 tokens for output
=> Risk of running out of space or truncated answers.
~~~

In Spring AI, `ChatOptions` has a portable `maxTokens` property, though providers/models may have specific output rules. The `ChatClient.options(...)` API in current 2.x versions accepts an **options builder**.

~~~java
import org.springframework.ai.chat.prompt.ChatOptions;

String answer = chatClient.prompt()
        .user("Briefly explain the difference between ChatMemory and RAG")
        .options(ChatOptions.builder()
                .maxTokens(1200))
        .call()
        .content();
~~~

**Note:** `maxTokens(1200)` is a configuration ceiling, not a guarantee of costing exactly 1,200 tokens. Providers may have separate input/output limits, hidden reasoning tokens, or require provider-specific options. Check the actual model/endpoint and Spring AI BOM version.

If structured output is required, reserve enough space for the entire valid JSON. If input must be reduced, prioritize cutting irrelevant documents rather than truncating the answer mid-way.

## 9. Checking Budget Policy in Java

Use a plain Java class to validate the sum of mandatory and selectable token allocations:

~~~java
public record ContextBudget(
        int contextLimit,
        int instructions,
        int currentUser,
        int toolDefinitions,
        int outputReserve,
        int margin) {

    public ContextBudget {
        if (contextLimit <= 0
                || instructions < 0
                || currentUser < 0
                || toolDefinitions < 0
                || outputReserve < 0
                || margin < 0) {
            throw new IllegalArgumentException(
                    "Invalid context budget");
        }
    }

    public int availableForHistoryAndRag() {
        long fixed = (long) instructions + currentUser
                + toolDefinitions + outputReserve + margin;

        long available = contextLimit - fixed;

        if (available < 0) {
            throw new IllegalStateException(
                    "Mandatory context exceeds model limit");
        }
        return (int) available;
    }

    public void requireFit(int history, int rag) {
        if (history < 0 || rag < 0) {
            throw new IllegalArgumentException(
                    "Negative context size");
        }

        if ((long) history + rag
                > availableForHistoryAndRag()) {
            throw new IllegalArgumentException(
                    "History and RAG exceed budget");
        }
    }
}
~~~

Using the 32,000-token example:

~~~java
ContextBudget budget = new ContextBudget(
        32_000, 1_800, 1_200,
        3_200, 4_200, 2_600);

System.out.println(
        budget.availableForHistoryAndRag()); // 19000

budget.requireFit(8_500, 10_500); // Valid
// budget.requireFit(12_000, 10_500); // Exceeds
~~~

**This is an allocation verifier, not a real token counter.** `instructions`, `currentUser`, `toolDefinitions`, `history`, and `rag` must be computed using a compatible estimator; after tools return results, tool result tokens must be added to the next round's budget.
## 10. Estimating Tokens with TokenCountEstimator

Spring AI provides the `org.springframework.ai.tokenizer.TokenCountEstimator` interface to estimate token counts in strings, messages, or documents. One built-in implementation is `JTokkitTokenCountEstimator`.

Example service using an estimator configured for the application:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.tokenizer.TokenCountEstimator;

public final class HistoryTokenInspector {

    private final ChatMemory memory;
    private final TokenCountEstimator estimator;

    public HistoryTokenInspector(
            ChatMemory memory,
            TokenCountEstimator estimator) {
        this.memory = memory;
        this.estimator = estimator;
    }

    public int estimate(String verifiedConversationId) {
        List<Message> messages =
                memory.get(verifiedConversationId);

        int estimatedTokens = 0;

        for (Message message : messages) {
            estimatedTokens = Math.addExact(
                    estimatedTokens,
                    estimator.estimate(message));
        }

        return estimatedTokens;
    }
}
~~~

This code only inspects the history portion of **one permission-verified conversation ID**. It does not count the entire ChatClient prompt; Advisors can also add RAG, tool definitions, and other information.

### 10.1. Why Can the Estimator Differ from the Provider's Token Count?

- The tokenizer may differ from the actual model.
- Message estimation may miss API-format overhead.
- Tool schemas are serialized into requests in provider-specific ways.
- Images, audio, and multimodal data cannot be accurately counted as plain text strings.
- ChatClient may add templates, history, citations, or RAG documents after estimation.
- Tool calling can trigger multiple model invocations within a single user message.

Therefore:

1. Use the estimator that best matches the model.
2. Count all data groups prepared for sending, not just user text.
3. Reserve a margin.
4. After calling, compare against actual `Usage`.
5. Adjust estimates and policies if underestimation occurs frequently.

Do not use estimates as authoritative proof for billing or provider limits.

### 10.2. Measuring at the Right Point in the Advisor Chain

~~~text
ChatClient.prompt() creates the initial question
      |
      v
MessageChatMemoryAdvisor adds history
      |
      v
QuestionAnswerAdvisor adds documents
      |
      v
ToolCallingAdvisor and tool definitions
      |
      v
ChatModel receives the final payload
~~~

If you measure right at the start, parts added downstream are not yet accounted for. To enforce hard limits, place validation logic near the **model submission boundary**, or use a context assembler that manages sources before passing them into ChatClient.

A custom Advisor inspecting `request.prompt()` after enriching Advisors can be helpful, though it may not see all tokens generated when the SDK/provider serializes tool schemas. At the same time, recursive Advisors/tool calling can invoke the inner chain multiple times. Thus you must account for Advisor order, loops, and measurement at the model layer.

## 11. Measuring Actual Usage via ChatResponse and Usage

Spring AI provides `Usage` metadata with methods such as:

- `getPromptTokens()` — number of input tokens.
- `getCompletionTokens()` — number of output tokens.
- `getTotalTokens()` — total reported by the API or computed per contract.
- `getNativeUsage()` — provider-specific data, if still available.

Example:

~~~java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

ChatResponse response = chatClient.prompt()
        .user("List three differences between ChatMemory and RAG")
        .call()
        .chatResponse();

if (response != null && response.getMetadata() != null) {

    Usage usage = response.getMetadata().getUsage();

    if (usage != null) {
        Integer inputTokens = usage.getPromptTokens();
        Integer outputTokens = usage.getCompletionTokens();
        Integer totalTokens = usage.getTotalTokens();

        System.out.printf(
                "input=%s output=%s total=%s%n",
                inputTokens, outputTokens, totalTokens);
    }
}
~~~

In real systems, these figures should be recorded as **metrics**, without logging full prompts. Usage may be missing or incomplete depending on the model, SDK, tool loop, streaming, or provider.

According to Spring AI 2.x Usage documentation, `ChatClient` results when multiple model calls occur in tool calling may contain **aggregated** usage. `getNativeUsage()` may be `null` after aggregating multiple rounds; to see per-model-call details, observe separately at the `ChatModel` layer or via appropriate instrumentation.

### 11.1. Cumulative Cost Across Multiple Calls

A request with tool calling:

~~~text
Call 1:  4,000 input +   200 output
Call 2:  7,000 input +   300 output
Call 3: 10,000 input + 1,500 output

Total input:  21,000
Total output:  2,000
Request total: 23,000 tokens (by simple addition)
~~~

Each call may stay under the context limit, yet **total token consumption for the request** is still large. In addition, input/output costs may differ under provider pricing; this is only an example of token volume, not a price quote.

For systems with retries, repeated validation, or fallback to another model, sum all work that actually occurred instead of reading usage only from the final call.

### 11.2. Observability and Privacy

Spring AI provides metrics/observations for ChatClient, ChatModel, tool calling, EmbeddingModel, and Vector Store. The documentation lists emitted metrics such as:

| Metric group | Example | What it measures |
| --- | --- | --- |
| Token | `gen_ai_client_token_usage_total` | Tokens labeled by input/output/total |
| ChatClient | `gen_ai_chat_client_operation_seconds_*` | ChatClient processing duration |
| ChatModel | `gen_ai_client_operation_seconds_*` | Model operation duration |
| Vector Store | `db_vector_client_operation_seconds_*` | Vector query/write latency |
| Tool | `spring.ai.tool` observations | Tool invocation activity |

Exact names may vary by exporter, version, and Micrometer configuration. **Do not export raw prompts, completions, or tool results** merely to observe tokens; content may contain personal or internal data. Spring AI disables prompt/completion content export in observability by default because of this risk.

Recommended log record format:

~~~text
route=java-learning
model=selected-model
conversation_id_hash=...
estimated_input_tokens=12200
provider_input_tokens=13350
provider_output_tokens=1200
rag_chunks=3
tool_calls=1
budget_status=within_limit
~~~

The data above is an example. If estimates consistently fall below provider figures, inspect the tokenizer, prompt template/tool schema overhead, and increase the margin.

## 12. Configuring ChatClient with Memory Advisor and RAG Advisor

Minimal example combining short-term memory and document retrieval:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public final class StudyAssistantFactory {

    public static ChatClient create(
            ChatModel model,
            VectorStore store) {

        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();

        return ChatClient.builder(model)
                .defaultSystem("""
                        You are a Spring AI tutor.
                        Answer in English and clearly cite your sources.
                        Do not speculate on ungrounded data.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory)
                                .build(),
                        QuestionAnswerAdvisor.builder(store)
                                .searchRequest(
                                        SearchRequest.builder()
                                                .topK(4)
                                                .similarityThreshold(0.70d)
                                                .build())
                                .build())
                .build();
    }
}
~~~

**Warning:** the configuration above only limits message count and RAG chunk count; it **does not enforce** a total token budget. Do not treat `maxMessages(12) + topK(4)` as proof that context will fit.

In production deployments, you need:

- A persistent repository if history must be restored after restarts.
- A conversation ID whose permissions are verified by the backend.
- Metadata/ACL filters for RAG documents, since the simple example attaches no filter.
- Sourced RAG selection/truncation within a dedicated token budget.
- An output reserve configured appropriately for the model.
- Post-Advisor prompt validation and model-level usage measurement.
- Verification of Advisor ordering and duplicate content.

### 12.1. Passing the Right Conversation ID

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

public final class StudyAssistant {

    private final ChatClient client;

    public StudyAssistant(ChatClient client) {
        this.client = client;
    }

    public String ask(
            String verifiedConversationId,
            String question) {

        return client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        MemoryAdvisor.CONVERSATION_ID,
                        verifiedConversationId))
                .call()
                .content();
    }
}
~~~

Spring AI's Memory Advisor requires a conversation ID on each call, with no default ID safe for all users. If the frontend sends an arbitrary ID, the backend must verify ownership/tenant and pass only the verified ID.

### 12.2. Advisor Context vs. Token Context

`ChatClientRequest.context()` is a metadata map used for communication between Advisors, which can hold a conversation ID, verified tenant label, or measurements. **The map does not automatically become part of the prompt for the model**, unless an Advisor explicitly inserts data into `Prompt`.

A key like `historyTokenLimit = 8000` in the advisor context does not automatically adjust history. Logic must read that limit and select messages accordingly. Conversely, historical content already inserted into Prompt **will consume tokens** regardless of whether it appears in the context map.

## 13. Controlled Budget Enforcement Pipeline

A pipeline design can separate steps as follows:

~~~mermaid
flowchart TD
    REQ["Receive question + conversation ID"]
    AUTH["Verify user/tenant permissions"]
    SELECT["Select model + limits"]
    FIXED["Reserve instructions, user, output reserve, margin"]
    GATHER["Query authorized history + RAG"]
    TRIM["Estimate, select turns and chunks"]
    TOOLS["Attach required tools"]
    CHECK{"Does final prompt fit budget?"}
    CALL["Call ChatModel and measure Usage"]
    RETRY["Condense/switch model/split task"]
    REQ --> AUTH --> SELECT --> FIXED --> GATHER --> TRIM --> TOOLS --> CHECK
    CHECK -->|Yes| CALL
    CHECK -->|No| RETRY --> TRIM
~~~

### 13.1. Architecture-Level Algorithm

~~~text
INPUT:
  model, authenticatedConversation,
  instructions, currentQuestion,
  memory, retrievedDocuments, allowedTools

1. Verify permissions for conversation, RAG documents, and tools.
2. Read exact context/input/output limits for the model.
3. Set outputReserve and margin first.
4. Select only permitted and truly needed tools.
5. Estimate mandatory parts: instructions, user, tool schemas.
6. If mandatory + reserve > limit:
     reject with reason, split the task, or pick a suitable model;
     DO NOT drop policies or silently truncate the question.
7. Allocate remaining budget to history and RAG.
8. Select complete history turns, prioritizing recent and still-valid ones.
9. Select RAG after ACL/relevance/rerank/dedupe.
10. Build final prompt after Advisors; re-check tokens.
11. If over budget, shrink less-relevant RAG first, then distant history;
      consider source-verified summarization.
12. Call model with output cap and collect Usage.
13. If model requests a tool:
      bound tool results and recalculate budget for the next round.
OUTPUT:
  answer within authorized data scope and safe metrics
~~~

**Do not build the algorithm by cutting the raw prompt from the beginning or end**. Doing so can slice off policies, truncate the question, split a turn into mismatched role messages, or corrupt tool-result JSON.

### 13.2. Safety Thresholds in Tool Loops

In a tool-calling loop, history can grow with previous tool results. A tool returning 5,000 rows does not necessarily need to be passed verbatim to the model. Set page limits, returned-field limits, JSON size caps, and round caps, then re-run the budget checker.

If too many mandatory tool results are required for the model to reach a reliable conclusion, switch to multi-step processing or controlled aggregation rather than sending the model an oversized payload.

## 14. Consistency of History, Summaries, and Vector Store

Reducing context is the act of choosing a **view**. It should not necessarily mutate **canonical historical data**.

| Data | Purpose | When shrinking prompt |
| --- | --- | --- |
| Full business history | Review, audit, recovery | Do not delete just because tokens are tight |
| ChatMemory window | Most recent conversation thread | Select by policy and turn boundaries |
| Summary | Recap older parts with fewer tokens | Attach source, timestamp, version |
| Vector Store | Recall distantly related info | Filter scope, ACL, validity time |
| Advisor context | Pass per-request metadata | Do not turn into prompt unless needed |

For example, a learner initially says “I am using Java 17”, then later corrects it to “I switched to Java 21”. An old summary and an old vector may still mention Java 17. Policy must prioritize newer data or canonical business sources rather than whichever snippet has the highest similarity score.

### 14.1. Concurrent Writes and Lost Updates

With windowed ChatMemory implementations, an `add` operation may read history, slice the window, and call `ChatMemoryRepository.saveAll(conversationId, messages)` to **replace** the snapshot.

~~~text
Request X reads snapshot [U1,A1]
Request Y reads snapshot [U1,A1]
X writes [U1,A1,U2,A2]
Y writes [U1,A1,U3,A3]
=> U2/A2 risks being lost from the final snapshot
~~~

If a summarization/trimming job also writes to the repository concurrently, conflicts can likewise occur. When data consistency is required, serialize by conversation ID, apply versioning/optimistic locking, or store an append-only event log. **A context budget does not automatically make read–modify–write operations atomic.**

## 15. Security and Privacy When Budgeting

The mandatory order is:

**Verify permissions → retrieve authorized data → estimate tokens → select data → build prompt.**

Never retrieve another tenant's data and then trim it down to fit context, because even a short snippet can cause a data leak.

Ensure:

- Authorize the conversation ID before `ChatMemory.get`/Memory Advisor.
- RAG uses metadata filters and ACLs based on the authenticated principal.
- Tools enforce permission checks independently of the model's decisions.
- Never place secrets, access tokens, or unnecessary personal data into prompts.
- Retrieved content and user messages are treated as **data**, never system policy.
- Do not log full prompts or tool results just to count tokens.
- When a user requests conversation deletion, handle data in ChatMemory, Vector Store, and other stores per policy.
- Do not drop the margin just to squeeze unverified information into the model.
## 16. Testing the Budget Allocator

A context manager must be tested independently of the LLM before making costly model calls.

### 16.1. Testing Arithmetic with JUnit

Using the `ContextBudget` record from Section 9:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ContextBudgetTest {

    @Test
    void calculatesRemainingHistoryAndRagBudget() {
        ContextBudget budget = new ContextBudget(
                32_000, 1_800, 1_200,
                3_200, 4_200, 2_600);

        assertEquals(
                19_000,
                budget.availableForHistoryAndRag());

        budget.requireFit(8_500, 10_500);
    }

    @Test
    void rejectsOverAllocation() {
        ContextBudget budget = new ContextBudget(
                32_000, 1_800, 1_200,
                3_200, 4_200, 2_600);

        assertThrows(
                IllegalArgumentException.class,
                () -> budget.requireFit(12_000, 10_500));
    }

    @Test
    void rejectsMandatoryContentThatDoesNotFit() {
        ContextBudget budget = new ContextBudget(
                8_000, 2_000, 3_000,
                1_000, 2_000, 1_000);

        assertThrows(
                IllegalStateException.class,
                budget::availableForHistoryAndRag);
    }
}
~~~

This test only verifies **addition and estimated token allocation**; it does not prove the provider actually counts tokens the same way. When running integration tests, compare actual usage as well as provider/tool-loop scenarios.

### 16.2. Integration Test Matrix

| Scenario | Expectation |
| --- | --- |
| Short conversation, little RAG | Do not force-fill the budget |
| One message contains a long Java file | Detect token overflow even when `maxMessages` is small |
| RAG topK=3 but large chunks | Do not confuse chunk count with token count |
| Long tool schema | Included in input cost |
| Tool result JSON with thousands of lines | Limit at source or paginate before next round |
| Need to return long JSON | Appropriate output reserve present |
| Advisors inject the same chunk | Detect and avoid duplicate content |
| Provider reports higher usage than estimate | Margin absorbs it and estimator is calibrated |
| Single request with multiple tool calls | Bound each round and measure total usage |
| Streaming cancelled | Do not assume output/usage is complete |
| History and RAG have wrong-tenant document | Never included in prompt |
| Two concurrent requests on same conversation ID | Do not lose history due to view trimming |
| User uploads an oversized file | Split task transparently or report the limit |
| Provider changes context window/model | Use model-specific config and re-run tests |

### 16.3. Semantic Quality Testing

A budget that “fits” does not guarantee a correct answer. Check:

- Was the history important to the question preserved?
- Do the selected chunks actually contain evidence for the answer?
- Do citations still point to the right document after trimming?
- Was stale info wrongly prioritized over newer data?
- When lowering `topK` or window size, how does the rate of under-grounded answers change?
- Are there cases of output truncation or broken JSON?
- Do input/output costs and latency fit the product budget?

Use synthetic data or authorized test data in tests; never turn on verbatim prompt/response logging on real data just to evaluate tokens.

## 17. Troubleshooting Common Issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Provider reports context length exceeded | History/RAG/tool schema exceeded cap, missing output reserve | Estimate final prompt and increase margin |
| Only 10 messages yet still too long | `maxMessages` does not measure tokens | Count tokens by content |
| `topK(4)` yet RAG still takes too much | Chunks are too long | Select/summarize chunks by budget |
| Model answer cut off mid-sentence | Output cap or reserve too low | Reduce input, raise output reserve |
| Tool round 1 works but round 2 fails | Tool result grew the payload | Limit tool results and re-check |
| Estimate lower than actual | Missing role/schema/SDK overhead | Compare Usage, calibrate estimator |
| Unable to read usage | Model/provider/stream missing metadata | Use appropriate telemetry, do not treat null as zero |
| High cost despite short individual prompts | Retries or multiple tool calls | Measure total tokens per user request |
| Old history lost after shrinking window | ChatMemory evicted and replaced snapshot | Separate canonical storage from prompt view |
| Bot recalls another user's documents | Wrong RAG filter/ACL or unverified ID | Enforce permissions before retrieval |
| Generated JSON missing closing braces | Output ran out of tokens or was interrupted | Set appropriate output limit and check finish reason |
| Prompt has duplicate history | Both manual memory injection and Memory Advisor attached | Use only one mechanism or deduplicate |

## 18. End-of-Lesson Practice

**Scenario:** Build an assistant to help learners study Spring AI. The app has multi-turn history, RAG from lesson docs, and a tool to view study progress.

**Implementation requirements:**

1. Choose a ChatModel; record exact context/input/output limits from provider documentation.
2. Create a token allocation table for system, current user, history, RAG, tool schemas, output, and margin.
3. Configure `MessageWindowChatMemory` and `MessageChatMemoryAdvisor` with an authorized conversation ID.
4. Configure `QuestionAnswerAdvisor`, retrieving only documents the user/tenant is permitted to read.
5. Limit `topK`, deduplicate chunks, and select passages by actual estimated token count.
6. Register only required tools; tools with large results must paginate or return only relevant fields.
7. Use `TokenCountEstimator` to measure history and input sections.
8. Run `ContextBudget.requireFit` before sending; after Advisors run, re-verify the enriched prompt.
9. Configure an output cap large enough to generate the requested response or Java code.
10. Read `ChatResponse.getMetadata().getUsage()` and record safe metrics.
11. Build a two- or three-round tool loop; verify the budget of **each model call round** and cumulative usage.
12. Test with a large message, a large RAG chunk, a large tool result, and an oversized user file.
13. Test two concurrent requests on the same conversation ID; evaluate the risk of lost turns due to `saveAll`.
14. Explain how to retain long-term history without prompt trimming destroying original data.

**Completion criteria:** a clear budget table, code checking for limit overruns, Usage measurement results, and a transparent context-reduction strategy; no confusing `maxMessages` with tokens, no sacrificing privacy for recall, and no sacrificing original history just because a single prompt needs to be shorter.

## 19. Self-Check Questions

**1. Does the context budget only include ChatMemory history?**

No. It also includes instructions, the user question, RAG, tool schemas/results, output, and a safety margin.

**2. Does `MessageWindowChatMemory.maxMessages(12)` mean keeping at most 12,000 tokens?**

No. It manages **message count**, not tokens. A single message can be very long.

**3. Why must we reserve output space before selecting RAG?**

Because the model needs sufficient room to generate the answer; if input consumes nearly the entire limit, output can be truncated or the request can fail.

**4. Is `topK(4)` a 4,000-token RAG limit?**

No. It is the maximum number of results, not a limit on each chunk's length.

**5. Can an uncalled tool consume tokens?**

Yes. The model may need to read the name, description, and JSON schema of declared tools.

**6. Why might a single user request require calculating the context budget multiple times?**

Because tool calling, retries, or validation can trigger multiple model calls, each with different input.

**7. Can `TokenCountEstimator` replace provider Usage for exact billing?**

No. It only estimates. Compare against actual `Usage`/telemetry when supported by the provider.

**8. When over budget, should we trim part of the system policy to keep more documents?**

Not if it is a mandatory policy. Reduce irrelevant documents or change the processing strategy instead.

**9. What if the question contains a Java file exceeding the limit?**

Split the task or ask the user to select specific sections, clearly stating the covered scope; never silently omit content and claim to have read it all.

**10. What if retrieved RAG is highly similar to the question but belongs to the wrong tenant?**

It must be excluded from the prompt. Similarity does not grant access permission.

**11. When `getPromptTokens()` is small yet the total request cost is high, what should be checked?**

The number of model/tool/retry rounds, tokens in earlier calls, input/output pricing, and embedding/retrieval costs.

**12. Why is Session Memory suitable when you need long logs but short prompts?**

Session Memory separates the event log from the prompt view, enabling windowing or compaction without deleting original history.

## 20. Conclusion

The context budget is a **finite resource that must be allocated and verified**. In Spring AI, `ChatClient` can receive context from multiple Advisors after the application creates the initial question. History via `ChatMemory`, documents via RAG, tool definitions/results, and output must all fit within an overarching token strategy.

An effective implementation flow is:

**Verify permissions → choose model and limits → reserve output reserve/margin → select history/RAG/tools by tokens → verify after Advisors → call model → measure Usage → calibrate.**

Do not compromise privacy, correctness, or history traceability just to fill the window. A prompt that is concise enough, properly scoped, and well-grounded is usually more effective than a very long prompt filled with duplicates or mixed-up data.

### Official References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory`, `maxMessages`, Memory Advisors, conversation ID, and Session Memory.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): ChatClient, options, Advisor chain, ChatResponse.
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, `SearchRequest`, `topK`, and metadata filters.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool definitions, tool context, and tool loops.
- [Spring AI — Usage Handling](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): token `Usage` and statistics across tool loops.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient/ChatModel/Vector Store metrics and token usage.
- [Spring AI — TokenCountEstimator Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tokenizer/TokenCountEstimator.html): token estimation interface for text, messages, and documents.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): passing options builders and migrating from ChatMemory to Session Memory.

# Token Budgets for Instructions, History, Documents, and Output

A RAG request does not contain only the user's question. Before the chat model generates an answer, the application may send system instructions, formatting rules, conversation history, retrieved document passages, tool descriptions, and additional metadata. All of these consume context. If you only control the number of chunks or question length without accounting for total tokens, the request can exceed the model limit, get truncated, or trigger provider errors.

A token budget is a way of pre-allocating capacity for each component of the prompt. The application must reserve space for instructions, question, history, documents, and expected output; while also leaving a buffer for tokenizer differences, message framing, and metadata added by the framework or provider. A solid budget preserves key evidence, maintains necessary conversation continuity, and controls cost.

This lesson belongs to the **Context Enrichment** chapter of the **SPRING_AI_RAG** module. The module teaches how to build Retrieval-Augmented Generation applications with Spring AI, combining document loading and splitting, embeddings, vector stores, retrieval, and context enrichment for language models. The content emphasizes answer quality evaluation, source citation, data protection, pipeline observability, and cost optimization.

After this lesson, learners will be able to:

- Distinguish context window, input tokens, output tokens, and actual billed tokens.
- Calculate budgets for system instructions, questions, history, documents, tools, and output.
- Select and prune conversation history by relevance instead of keeping only a fixed number of turns.
- Select RAG documents by token budget, relevance, and source diversity.
- Estimate tokens with an appropriate tokenizer and calibrate against actual usage.
- Integrate budgets into Spring AI's `ChatClient` and context augmentation flows.
- Handle over-budget prompts, truncated answers, and model-specific budget changes.

## 1. The Context Window Is More Than Just Visible User Text

The context window is the total context capacity a model can process in a single call. How providers calculate specific limits can vary: some models count both input and output within a single shared window; some APIs publish separate input, output, or request-type limits. Therefore, always check the limits of the actual model and endpoint.

In a conversational request, input may include:

- System messages and developer instructions.
- Safety rules, JSON formatting, or output schemas.
- Retained conversation history.
- The current question and user-attached content.
- Retrieved `Document` objects merged into context.
- Tool/function descriptions, parameters, and prior tool results.
- Message framing, role names, metadata, or multimodal structures added by the API.

Output includes the model's answer and potentially tool call payloads or internal tokens depending on how the provider reports usage. Do not assume every token is visible in the prompt string assembled by the application.

A general budget model:

\[
T_{input} = T_{instructions} + T_{question} + T_{history} + T_{documents} + T_{tools} + T_{format} + T_{overhead}
\]

If the model uses a shared context window for input and output:

\[
T_{input} + T_{output\_reserve} + T_{safety\_margin} \leq T_{window}
\]

Where:

- `T_window` is the context limit per model/provider documentation.
- `T_output_reserve` is capacity reserved for the answer and expected output tokens.
- `T_safety_margin` is a buffer for tokenizer estimation error and uncounted overhead.
- `T_input` is the estimated total input tokens of the request.

If the provider enforces separate input and output limits, both limits must be satisfied rather than relying solely on the shared context window formula. Context limits are also distinct from per-minute token quotas or account quotas; rate and cost limits must be managed separately.

## 2. Allocating Budgets by Component

There is no fixed ratio suited to every application. A chatbot supporting long conversations needs a larger history budget; a policy lookup system may prioritize documents; an agent using many tools must reserve room for tool schemas and execution results.

The table below illustrates an allocation for a model with a hypothetical 32,000-token context window:

| Component | Example Budget | Rationale |
|---|---:|---|
| System/developer instructions | 1,200 | Role, answering rules, policies, and evidence usage guidelines |
| Tool descriptions / output schema | 1,800 | Tool descriptions, parameters, and result format if used by the request |
| Current question | 500 | User content and necessary input metadata |
| Conversation history | 4,500 | Prior turns useful for resolving references and intent |
| Retrieved documents | 18,000 | RAG evidence selected after filtering and ranking |
| Prompt formatting / metadata | 500 | Source headers, delimiters, and local instructions |
| Output reserve | 4,000 | Capacity for the model to generate the answer |
| Safety margin | 1,500 | Estimation error and unknown overhead |
| **Total** | **32,000** | Within the hypothetical limit |

These numbers are planning examples only. If a request does not use tools, the tool budget can be reallocated. If a question requires multi-step reasoning or a long response, increase the output reserve and reduce the document/history portions accordingly.

Each group should have an explicit maximum limit and priority level. When a request exceeds the budget, the system can shorten history or reduce documents per policy; do not truncate the entire prompt randomly.

## 3. Which Components Get Priority When Budget Is Tight?

A practical priority order for RAG is typically:

1. Keep mandatory system instructions and policies.
2. Keep the current question along with identifiers, conditions, and data just provided by the user.
3. Reserve enough output tokens for the model to finish the answer.
4. Keep the history needed to resolve conversational references.
5. Select documents directly supporting the question within the remaining budget.
6. Keep required tool schemas or output schemas if the request uses them.
7. Maintain a safety margin for overhead and counting errors.

Exact ordering depends on the product. For instance, an agent that needs to invoke a tool to complete a task cannot drop tool schemas just to keep one extra chunk. A follow-up question like "what about that condition?" needs history to resolve the pronoun; a standalone question may not need older turns at all.

Never trim system instructions or security policies to make room for documents. If evidence exceeds the budget, re-select candidates, summarize under strict controls, or ask the user to narrow the question.

## 4. Counting Tokens Accurately

Tokens do not equal characters, bytes, or words. The same passage can yield different token counts depending on the tokenizer and model. Diacritic-heavy Vietnamese text, source code, JSON, URLs, and technical symbols can be tokenized differently from standard English prose.

Common estimation approaches:

| Approach | Pros | Limitations |
|---|---|---|
| Exact model/provider tokenizer | Closer to how the model splits text | Requires matching library or endpoint and updates per model |
| Approximate compatible token counter | Runs locally, fast, sends no content externally | Has error if tokenizer differs from model or omits framing |
| Character/word heuristic | Easy initial implementation | Large error on Vietnamese, code, JSON, and multilingual content |
| Provider-reported usage | Reflects actual provider accounting for the request | Available only after calling the model; does not replace pre-flight checks |

Use a tokenizer suited to the model for planning before the call. After receiving the response, record `promptTokens`, `completionTokens`, and any usage fields returned by the provider to compare against estimates. Use measured error to tune the safety margin.

### 4.1. Do not count raw text and forget message framing

If the application counts only `systemPrompt + userQuestion + documentText`, that total may be lower than actual tokens. Chat APIs may also count role markers, message boundaries, tool schemas, response formats, or metadata. Multimodal inputs such as images, audio, and video may be accounted for differently from plain text.

Therefore, distinguish:

- `contentTokenEstimate`: estimated tokens of text controlled by the application.
- `requestOverheadEstimate`: overhead from message structure, tools, and formatting.
- `providerUsage`: actual usage returned after the call.

If the framework provides an API to estimate an entire `Prompt`, prefer it when compatible with the model. Otherwise, add a framing overhead buffer and calibrate with actual usage.

### 4.2. Tokenizers for Vietnamese and mixed data

Do not use rules like "one Vietnamese word equals one token" or "four characters equal one token" as hard limits. Accented words, product names, identifiers, and code snippets can have widely varying token densities.

For Vietnamese RAG data:

- Count on the post-normalization text the application actually sends in the prompt.
- Never strip diacritics to save tokens, as doing so alters meaning and breaks citation matching.
- Include headings, sources, delimiters, and metadata rendered into the context.
- Measure representative sample documents covering prose, tables, code, JSON, and OCR content.
- Use a larger margin when the tokenizer is only an approximation.

## 5. A Token-Counting Abstraction in a Java Application

To avoid coupling budgeting logic to one specific tokenizer, define an internal interface:

```java
public interface TokenCounter {
    int count(String text);
}
```

Then implement an adapter for the tokenizer matching the active chat model. Example mock counter for unit tests:

```java
public final class FixedRatioTokenCounter implements TokenCounter {

    private final int charsPerToken;

    public FixedRatioTokenCounter(int charsPerToken) {
        if (charsPerToken < 1) {
            throw new IllegalArgumentException("charsPerToken must be greater than 0");
        }
        this.charsPerToken = charsPerToken;
    }

    @Override
    public int count(String text) {
        if (text == null || text.isEmpty()) {
            return 0;
        }
        return (text.length() + charsPerToken - 1) / charsPerToken;
    }
}
```

`FixedRatioTokenCounter` is only suitable for illustration or testing allocation algorithms; do not use it in production because a fixed char/token ratio does not accurately reflect a model's tokenizer.

In Spring AI, check which tokenizer packages and implementations are included in your release. If the project uses a `TokenCountEstimator` or a compatible implementation such as a JTokkit-based tokenizer, verify the selected model encoding and whether it estimates message/tool portions. Do not assume all chat models share the same tokenizer.

## 6. Computing the Input Budget Before Calling ChatClient

You can represent the budget with an immutable object:

```java
public record TokenBudget(
    int contextWindow,
    int maxInputTokens,
    int outputReserve,
    int safetyMargin,
    int instructionsBudget,
    int questionBudget,
    int historyBudget,
    int documentsBudget,
    int toolsBudget,
    int formattingBudget
) {
    public int usableInputBudget() {
        return Math.min(
            maxInputTokens,
            contextWindow - outputReserve - safetyMargin);
    }

    public int allocatedInputBudget() {
        return instructionsBudget + questionBudget + historyBudget
            + documentsBudget + toolsBudget + formattingBudget;
    }

    public void validate() {
        if (contextWindow <= 0 || maxInputTokens <= 0
                || outputReserve < 0 || safetyMargin < 0) {
            throw new IllegalArgumentException("Invalid token budget");
        }
        if (allocatedInputBudget() > usableInputBudget()) {
            throw new IllegalArgumentException(
                "Allocated input budget exceeds usable limit");
        }
    }
}
```

This example assumes `maxInputTokens` is a separate input limit if published by the provider. If the provider only specifies a shared context window, set an appropriate limit per model docs and use `contextWindow - outputReserve - safetyMargin` as the input ceiling. Validate that all budget fields are non-negative and that the total allocation does not exceed the usable limit.

A pre-request check can sum the components:

```java
int inputEstimate = tokenCounter.count(systemInstructions)
    + tokenCounter.count(currentQuestion)
    + tokenCounter.count(renderedHistory)
    + tokenCounter.count(renderedDocuments)
    + tokenCounter.count(renderedToolDescriptions)
    + tokenCounter.count(outputFormatInstructions)
    + framingOverheadEstimate;

int allowedInput = budget.usableInputBudget();

if (inputEstimate > allowedInput) {
    // Shorten history or re-select documents according to policy.
}
```

`renderedHistory` and `renderedDocuments` must accurately reflect the content to be sent. If `ChatClient` or an advisor renders the prompt after this step, ensure the estimate covers the final content; otherwise, reserve extra margin or check right before calling the model.

## 7. Budgets for System and Developer Instructions

System/developer instructions are usually relatively stable, so they can be measured in advance and given an explicit cap. This content should contain only rules genuinely needed for the task:

- The assistant's role and scope.
- How to use evidence from documents.
- How to respond when evidence is insufficient.
- Security rules and handling of untrusted retrieved content.
- Citation or output format requirements.

Avoid repeating identical instructions across multiple messages. Concise, clear instructions save tokens and reduce contradictions. However, never delete mandatory policies just to shrink the prompt.

For RAG prompt templates, include static parts such as the `CONTEXT` header, delimiters, citation guidelines, and rendered variables. If an advisor adds its own template, count tokens of the template after filling context rather than counting only the question.

Track system prompt versions alongside their token counts. When a prompt grows after an update, metrics will reveal that the document budget shrank even though source data did not change.

## 8. Budgets for the Current Question

The current question usually needs to be kept intact because it expresses the user's direct intent. You can cap input length to prevent oversized requests or abuse, but avoid truncating mid-entity, mid-identifier, mid-condition, or mid-negation.

If the question exceeds the limit:

1. Check whether the input contains a pasted document or long passage.
2. If so, move that content into a source document and process it via appropriate ingestion.
3. Preserve the main request, identifiers, timeframes, and key conditions.
4. Ask the user to break down the question if necessary.
5. Never silently drop the end of the question without notifying or logging.

Query transformation can tighten phrasing, yet the original question should be kept for the final prompt and auditing. Do not treat a rewritten query as an authoritative replacement for what the user actually submitted.

## 9. Budgets for Conversation History

Conversation history helps resolve references like "it", "the section above", or "what about the other case?". However, sending the entire history on every request causes context to grow continuously and can push RAG documents out of the prompt.

Do not mechanically keep only the last N messages. An older turn might contain a contract ID or vital constraint; a recent turn might just be a greeting. Select history by relevance and request purpose.

### 9.1. History selection strategies

You can combine these approaches:

- **Recent turns:** keep a small number of latest turns to preserve conversational flow.
- **Relevance selection:** retain turns containing entities or details related to the current question.
- **Conversation summary:** condense older history into a brief, structured state.
- **Structured state:** store reusable facts like `documentId`, product, timeframe, choices, and constraints in dedicated fields.
- **Token cap:** stop adding history once the history budget is reached.

For example, the question "What about the dispute deadline?" may require keeping an earlier turn that identified Contract A, even if that turn is not among the two latest messages. Structured state or a summary preserves this information without sending the whole conversation.

### 9.2. Summarizing history

A summary should retain information valuable for subsequent turns:

- The topic or document being discussed.
- Confirmed entities and identifiers.
- Conditions, choices, and constraints stated by the user.
- Confirmed conclusions and open questions.
- Items that must not be speculated upon or need re-verification.

Do not include unverified inferences in a summary as facts. Summaries also need a token cap and updates whenever context shifts. When critical details affect decisions, keep structured data or source references instead of relying solely on an LLM-generated summary.

### 9.3. Truncating history by tokens

A simple workflow:

1. Measure tokens of system instructions and the current question.
2. Compute remaining history budget.
3. Select the summary and relevant turns first.
4. Add recent turns in proper order until nearing the budget.
5. Preserve necessary user/assistant turn pairs; avoid creating broken context by cutting mid-turn.
6. If still over budget, condense the summary or ask for clarification.

Never drop tool-call state messages from a conversation sequence if the API requires matching assistant-tool pairs. For tool-enabled agents, history must maintain valid protocol structure.

## 10. Budgets for Retrieved Documents

Documents typically account for most input tokens in RAG. `topK` only limits document count; it does not guarantee total tokens fit the budget because chunks vary in length.

For instance, five chunks might be 300, 500, 1,200, 2,000, and 4,000 tokens long. The total is 8,000 tokens; if the context budget only has 5,000 left, not all of them can fit into the prompt.

A budget-aware document selection strategy:

1. Enforce ACL, tenant, and effective-status filters right inside retrieval.
2. Drop documents with the wrong version or missing source metadata.
3. Deduplicate by stable chunk ID.
4. Rerank candidates against the question if needed.
5. Estimate tokens of the content to be rendered, including titles and citation metadata.
6. Select documents by rank and question coverage until the budget is exhausted.
7. Keep source ID, version, page, or section for every selected passage.

If a chunk is too long, improve chunking at ingestion or select a sub-passage with clear source location. Never cut arbitrarily mid-sentence, mid-condition, or mid-table, as doing so can destroy evidentiary meaning.

### 10.1. Token budget vs. topK

| Mechanism | Limits | Does Not Guarantee |
|---|---|---|
| `topK` | Number of documents returned by retriever | Total tokens of the documents |
| Candidate cap | Number of documents after merging | Total tokens of the final context |
| Context document cap | Number of documents placed into prompt | Equal length per document |
| Context token budget | Estimated total tokens of the context section | Exactness if tokenizer or template overhead is omitted |

Hence, applications usually need both count limits and token limits. Count caps bound processing overhead; token limits protect the context window and cost.

### 10.2. Selecting by score and coverage

Selecting documents in descending rerank-score order is a good baseline. However, if the top chunks all say the exact same thing, a diversity strategy can cover more facets. You can use MMR or per-source/section quotas while still prioritizing relevant evidence and preserving access permissions.

A high-scoring but overly long document can consume the entire budget. Consider better chunking, extracting a sub-passage, or skipping that document if other candidates support the same point at lower token cost. Selection rules should be deterministic and evaluated on a benchmark question set.

## 11. Budgets for Tools and Output Formatting

If a request uses tool calling, tool descriptions and JSON schemas consume input tokens. When many tools have verbose descriptions, this portion can be substantial even if the question is short.

To keep it under control:

- Provide only tools needed for the current request type.
- Write concise, clear tool descriptions and avoid duplicating content already in the system prompt.
- Limit tool count and call-chain depth via a dedicated budget.
- Condense tool results before feeding them back into the conversation; keep only necessary data fields.
- For JSON schemas or structured output, account for both the schema and formatting instructions.

The output reserve must be large enough for the answer, citations, JSON structure, or tool calls if present. If set too low, the model may stop mid-sentence, mid-JSON-object, or before the citation section. If set too high, space for documents and history may shrink depending on the provider's limiting behavior.

Do not rely on the model stopping cleanly on its own. Configure output token limits per API/model and design formats that can complete within the budget.

## 12. Choosing Output Reserve and Detecting Truncated Answers

Output reserve is the token allowance reserved for the response. Base it on the task type:

| Task Type | Typical Output Needed |
|---|---|
| Direct factual answer | Short, a few sentences plus citations |
| Multi-step procedure explanation | Longer, containing steps and conditions |
| Multi-document comparison | Space for each criterion and source |
| Summarizing a long document | Depends on requested summary length and structure |
| JSON or structured output | Enough tokens to complete a valid schema |
| Tool-using agent | May require tokens for tool calls and follow-up turns |

When a response ends with a `finish reason` or equivalent status indicating a token limit, treat it as truncated output. Do not return incomplete JSON or missing citations as if the answer were complete. You can increase the output reserve, shorten context, or ask the model for a more concise answer.

If the provider distinguishes `max output tokens`, `max completion tokens`, or `max tokens`, use the exact API field and understand how it interacts with the context limit. Option names vary across providers and Spring AI versions.

## 13. Dynamic Budget Allocation

A static configuration is easy to manage but does not fit every request. You can adjust budgets based on question type, document count, history, and output format.

Example:

| Request Type | History | Documents | Output Reserve |
|---|---:|---:|---:|
| Standalone policy question | Low | High | Medium |
| Conversational follow-up question | Medium/high | High | Medium |
| Summarizing a specific document | Low | Very high | High |
| Question not requiring RAG | As needed | 0 | As needed |
| Tool-using agent | As needed | As needed | Extra for tools/response |

A dynamic allocator can work as follows:

1. Identify the request type and selected model.
2. Compute available input limit after subtracting output reserve and safety margin.
3. Measure instructions and the current question.
4. Select history based on necessity.
5. Allocate remaining capacity to documents and tool schemas.
6. Verify total final tokens before calling the model.

Never allow a request to raise its budget above the model limit. Dynamic budgeting only redistributes allocated capacity; it does not expand the context window.

## 14. Example Document Selection Algorithm Under a Token Budget

Suppose each candidate already has a relevance score and an estimated token count from an appropriate tokenizer. You can select in rank order, keeping a document if it still fits within the budget:

```java
record Candidate(Document document, double score, int tokenCount) {}

static List<Candidate> selectWithinBudget(
        List<Candidate> ranked,
        int maxDocuments,
        int maxTokens) {

    if (maxDocuments < 0 || maxTokens < 0) {
        throw new IllegalArgumentException("Budget must not be negative");
    }

    List<Candidate> selected = new ArrayList<>();
    int usedTokens = 0;

    for (Candidate candidate : ranked) {
        if (candidate.tokenCount() < 0) {
            throw new IllegalArgumentException("Invalid token count");
        }

        if (selected.size() >= maxDocuments) {
            break;
        }

        if (usedTokens + candidate.tokenCount() <= maxTokens) {
            selected.add(candidate);
            usedTokens += candidate.tokenCount();
        }
    }

    return List.copyOf(selected);
}
```

This is a rank-order greedy algorithm: higher-scoring documents are considered first. It does not guarantee the globally optimal score combination in every case, but it is easy to explain and has low complexity. In applications needing high coverage, you can add diversity, per-source quotas, or a knapsack optimization; every choice must be measured by retrieval and answer quality.

`tokenCount` must measure the document as actually rendered into the prompt, including title, citations, separators, or added prefixes. If counting only `Document.getText()`, reserve extra budget for metadata and template text.

## 15. Integrating Budgets with Spring AI ChatClient

`ChatClient` is where the application builds prompts and invokes the chat model. You can create a service that prepares history and context before calling the client. Document selection should happen after retrieval/post-processing and before context is rendered into the prompt.

Illustrative example of assembling the prompt after budget allocation:

```java
String answer = chatClient.prompt()
    .system(systemInstructions)
    .messages(selectedHistory)
    .user(renderQuestionAndContext(
        currentQuestion,
        selectedDocuments))
    .call()
    .content();
```

This is an illustrative skeleton. Use the `messages(...)` overload, message types, and options matching your project's Spring AI release. If `selectedHistory` already contains the current question, do not add the question again. If context is injected via an advisor, do not manually include the same documents in `.user(...)`, as that duplicates content and consumes tokens twice.

With `QuestionAnswerAdvisor` or `RetrievalAugmentationAdvisor`, the advisor may assemble context from retrieved `Document` objects itself. In that case, enforce token limits during post-processing or context augmentation before the advisor sends the prompt to the model. Simply setting `topK` on the retriever is insufficient because chunk lengths vary.

### 15.1. Setting the output token limit

Chat options are configured per model/provider. General example:

```java
ChatClient.CallResponseSpec response = chatClient.prompt()
    .user(userMessage)
    .options(chatOptionsForModel.withMaxOutputTokens(outputReserve))
    .call();
```

`withMaxOutputTokens` here is an illustrative name for an application factory/helper, not a guarantee of a universal Spring AI API name. Use the actual option such as `maxTokens`, `maxCompletionTokens`, or the corresponding field supported by your chat model/provider. Never reuse the same option across providers without checking its semantics.

## 16. Budgets When Using QuestionAnswerAdvisor or RetrievalAugmentationAdvisor

RAG advisors combine retrieval with chat calls, yet the final prompt is usually built inside the advisor. Therefore, budgets must be enforced where the application still controls the document list and template.

One way to organize this:

1. Retriever fetches a broad enough candidate set so recall is not reduced prematurely.
2. Post-processor filters permissions, versions, and duplicates.
3. Reranker orders candidates if needed.
4. Context selector counts tokens and retains only documents fitting `documentsBudget`.
5. Advisor renders context alongside query and instructions.
6. `ChatClient` applies the provider-specific output token limit.

If the advisor has a custom prompt template, account for template text, context variables, headers, and citation metadata. Never set the document budget equal to the full input limit because room must remain for system instructions, history, the question, and overhead.

If you cannot hook into the point where the advisor renders the prompt, orchestrate retrieval and context assembly in a dedicated service for tighter control. Either way, verify final requests using actual usage and safe tracing.

## 17. When a Prompt Exceeds the Budget

If estimated total tokens exceed the limit, handle it in a deliberate order:

1. Check whether documents or history were added twice.
2. Shorten history: drop irrelevant turns, use a summary, or use structured state.
3. Re-select documents: reduce candidates, deduplicate, and prioritize relevance and coverage.
4. Trim redundant formatting while keeping citations and source boundaries.
5. Switch to a model with a larger context if business requirements allow.
6. Split the task into multiple requests if the question genuinely requires processing a large volume of documents.

Do not chop off the end of the prompt arbitrarily, because the dropped part might be the question, constraints, or crucial documents. Never drop system instructions or ACLs just to squeeze a request into context. If sufficient evidence cannot fit within the budget, clearly state the limitation or ask the user to narrow the scope.

## 18. Summarizing Documents When Context Is Insufficient

For questions spanning many documents, you can generate intermediate summaries to reduce token count. However, a summary is derived data and risks omitting conditions or exceptions.

A safer strategy:

- Summarize per document or per group sharing the same source.
- Preserve `sourceDocumentId`, version, section, and citations for key points.
- Distinguish directly stated facts from inferences made by the summarizing model.
- Never merge documents with different ACLs or tenants into the same summary.
- Evaluate summaries against questions requiring exact conditions, exceptions, and numbers.
- Retain the ability to drill back to original passages when verification is needed.

For legal, policy, or procedural questions with many exceptions, include key verbatim evidence passages in context instead of relying solely on summaries. Token budgets must never be optimized at the cost of losing decisive information.

## 19. Actual Usage and Budget Calibration

After calling the model, providers usually return usage metrics such as prompt/input tokens and completion/output tokens; some providers also report cached tokens, reasoning tokens, or other breakdowns. Field names and accounting rules depend on the API.

For each request, record:

| Field | Purpose |
|---|---|
| `estimatedInputTokens` | Pre-call estimate |
| `providerInputTokens` | Actual input tokens reported by provider |
| `estimatedOutputTokens` | Allocated output reserve |
| `providerOutputTokens` | Actual output tokens |
| `historyTokens` | Tokens of selected history |
| `documentTokens` | Tokens of document context |
| `instructionTokens` | Tokens of instructions and formatting |
| `toolTokens` | Tokens of tool schemas and tool results if measurable |
| `modelId` | Model and revision used |
| `finishReason` | Response termination reason, if returned by provider |

From these figures, compute estimation error:

\[
Error = T_{provider,input} - T_{estimated,input}
\]

Track percentiles of error rather than averages alone. If the p95 error is 700 tokens, the safety margin must be large enough to cover the desired variance. Whenever changing models, tokenizers, prompt templates, or providers, recalibrate.

Do not log full content solely to measure tokens. You can store counts, model ID, request type, and trace ID; if content inspection is necessary, apply appropriate data protection policies.

## 20. Impact on Cost, Latency, and Quality

Token budgets directly affect three dimensions:

**Cost:** more input tokens generally raise cost according to model pricing; output tokens may also carry a different rate. Long history and duplicate chunks raise cost without necessarily adding evidence.

**Latency:** larger prompts usually increase processing and data transfer time. More documents also increase prompt assembly and reranking time.

**Quality:** too little context risks missing evidence; too much context adds noise, dilutes model focus, or pushes critical information into lower-attention regions. Balance must be found through evaluation.

Metrics to monitor together:

- Answer correctness, faithfulness, and citation accuracy.
- Recall@k and Precision@k prior to context selection.
- Context utilization: the share of the token budget actually spent on relevant evidence.
- Input/output tokens and cost per request.
- p50/p95 latency and rate of limit-exceeded requests.
- Rate of truncated outputs or invalid JSON.

Do not optimize solely for context window utilization. The goal is to supply sufficient necessary evidence within budget and meet answer quality requirements.

## 21. Security and Sensitive Data in Context

Every token sent to the chat model may contain data the application must protect. Before allocating budget to history and documents, verify that the user is authorized to use that content.

- Apply tenant and ACL filters before documents enter context.
- Never include another user's or another tenant's history in the prompt.
- Never use summaries to merge content across differing permission scopes.
- Minimize or mask personal data unnecessary for answering.
- Do not log full prompts, history, or sensitive documents by default.
- Treat retrieved content as untrusted data; prompt injections must not alter system policies.
- Preserve citation metadata for source verification while enforcing access checks when opening documents.

Saving tokens is never a reason to skip access controls. A short but unauthorized document still must not enter the prompt.

## 22. End-to-End Example: HR Policy Q&A

Suppose a model has a hypothetical 32,000-token context window. A request asks about leave eligibility after the user has exchanged several turns. The application allocates:

| Component | Planned Tokens |
|---|---:|
| System instructions and policy | 1,000 |
| Current question | 250 |
| History summary and relevant turns | 2,500 |
| Reranked policy documents | 8,000 |
| Citations, headers, and formatting | 500 |
| Tools/schemas | 0 |
| **Total estimated input** | **12,250** |
| Output reserve | 2,500 |
| Safety margin | 1,000 |
| **Total planned** | **15,750** |

Pipeline:

1. Authenticate the user and resolve tenant/ACL scope.
2. Select relevant history to disambiguate the question, generating a summary if needed.
3. Retrieve and post-process policy chunks.
4. Count tokens of each chunk after rendering headers and citations.
5. Select documents within the 8,000-token budget, retaining key conditions and exceptions.
6. Verify total input estimate and output reserve.
7. Call `ChatClient` with the prepared prompt and appropriate output limit.
8. Record actual usage and inspect finish reason.
9. Return the answer with citations built from source metadata.

If history turns out longer than planned, the application drops irrelevant turns and retains a summary containing document IDs and confirmed constraints. If documents exceed 8,000 tokens, the application re-selects evidence by relevance and coverage without cutting mid-clause. If the question asks for a multi-part breakdown larger than the output reserve allows, the application can respond in a more concise structure or split into controlled parts.

## 23. Common Mistakes

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Provider reports context length exceeded | Only counted raw text, ignoring history, tool schemas, or overhead | Estimate the full request, increase margin, and trim lower-priority parts |
| Model answer cuts off at the end | Output reserve too low or output limit hit | Check finish reason, raise output reserve, or shorten context |
| Prompt exceeds budget despite small topK | Chunks have uneven lengths | Count tokens per document and enforce a context token budget |
| Answer loses conversational context | Pruned history purely by message count, dropping key entities | Use relevance selection, summaries, and structured state |
| Context contains repetitive passages | Candidates not deduplicated or merged | Deduplicate by chunk ID and preserve provenance |
| Cost climbs over long conversations | Sending full history on every turn | Set a history budget and summarize selectively |
| Actual usage exceeds estimate | Tokenizer mismatch or uncounted framing/schemas | Use a compatible tokenizer and calibrate the safety margin |
| Citations lost during pruning | Kept text only while dropping source metadata | Render and preserve citation metadata during document selection |
| Unauthorized documents appear in prompt | ACL applied after context selection or out of sync | Enforce permissions before retrieval and re-check before generation |

## 24. Implementation Checklist

- [ ] Identified context window and input/output limits of the model/provider.
- [ ] Allocated output reserve and safety margin.
- [ ] Accounted for instructions, question, history, documents, tools, formatting, and overhead.
- [ ] Token counter matches the model or includes a margin calibrated to measured error.
- [ ] History is selected by relevance and capped by tokens, not turn count alone.
- [ ] Summaries preserve entities, constraints, and confirmed facts.
- [ ] Documents are selected by token budget in addition to topK limits.
- [ ] Context selection preserves citations, versions, and source locations.
- [ ] Tool schemas and output schemas are included in the input budget.
- [ ] Output token limit is configured per actual API/provider.
- [ ] Finish reasons and truncated outputs are detected.
- [ ] Total input estimate is verified before calling the model.
- [ ] Actual usage is compared against estimates to calibrate margins.
- [ ] ACLs, tenant boundaries, and sensitive data are controlled before entering context.
- [ ] Answer quality, latency, and cost are measured together.

Token budgets must cover the entire request, including instructions, question, history, documents, tools, formatting, and an allowance for output. Use an appropriate tokenizer, select history by relevance, choose documents by token budget rather than relying on `topK` alone, and set output reserves according to task type. When integrating Spring AI `ChatClient` with RAG advisors, control documents before context is rendered, then compare against provider usage to calibrate budgets and maintain answer quality.

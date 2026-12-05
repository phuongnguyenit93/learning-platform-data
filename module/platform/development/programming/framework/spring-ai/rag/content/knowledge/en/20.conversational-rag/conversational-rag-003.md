# Passing Necessary History into Query for Conversational Compression

In conversational RAG, a new question often relies on what the user said in earlier turns. For example, the user asks “What does the annual leave policy specify?”, and after getting an answer asks “What about the advance notice period?”. If the vector store receives only the second sentence, the query does not state which leave policy is meant and may return unrelated documents.

Spring AI provides `CompressionQueryTransformer` to combine the follow-up question with conversation history and produce a standalone query with enough context for retrieval. The transformer takes a `Query`; therefore, the application must pass the necessary history messages into this object's `history` property. Storing history in `ChatMemory` or adding it to the `ChatClient` prompt does not automatically mean history has been passed into `Query.history`.

This lesson belongs to the **Conversational RAG** chapter of the **SPRING_AI_RAG** module. The module guides building Retrieval-Augmented Generation applications with Spring AI, combining document ingestion and chunking, embeddings, vector stores, retrieval, and context augmentation for language models. The content emphasizes answer quality evaluation, citations, data protection, pipeline observability, and cost optimization.

After this lesson, learners can:

- Explain the role of `Query.history` in `CompressionQueryTransformer`.
- Distinguish conversation history, chat memory, and history passed into a RAG query.
- Read messages from the right conversation and select the necessary portion of history.
- Build a `Query` with the current question, a list of `Message` items, and optional context.
- Use `CompressionQueryTransformer` to create a standalone query before searching documents.
- Keep the original question for the answering step and use the compressed query for retrieval.
- Connect the history source to RAG without mixing data across sessions or tenants.

## 1. Why Do Follow-up Questions Need History?

Users rarely repeat the full topic on each turn. They use pronouns, linking phrases, or short phrasing because they assume the assistant remembers what was just discussed.

Example conversation:

```text
User: What does the employee annual leave policy specify?
Assistant: Employees receive leave based on the days and conditions stated in the leave policy.
User: What about the advance notice period?
```

The current question “What about the advance notice period?” is missing its subject. It could refer to advance notice when requesting leave, terminating a contract, or changing a leave schedule. History establishes the topic under discussion.

If you search using the short question verbatim, embeddings might not rank chunks about the leave policy at the top. Query compression generates a standalone query, such as:

```text
How long is the advance notice period for requesting leave under the employee annual leave policy?
```

This query includes enough entities and topic information to search effectively. It preserves the user's intent: asking about the advance notice period in the leave policy.

## 2. What Does Spring AI's Query Contain?

In the RAG module, `org.springframework.ai.rag.Query` represents a query together with the context needed for the pipeline. This record has three components:

| Component | Data type | Role |
|---|---|---|
| `text` | `String` | Content of the current query |
| `history` | `List<Message>` | Conversation messages provided for the query transformation step |
| `context` | `Map<String, Object>` | Metadata or context parameters for the pipeline, such as filter expressions |

`history` is a list of messages with explicit roles, not a manually concatenated string. Messages can be `UserMessage`, `AssistantMessage`, and other `Message` types supported by the application and transformer.

Example of building a `Query`:

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.rag.Query;

Query query = Query.builder()
    .text("What about the advance notice period?")
    .history(
        new UserMessage("What does the employee annual leave policy specify?"),
        new AssistantMessage("The policy specifies the number of leave days and registration conditions.")
    )
    .build();
```

In this example, `text` is the new question; `history` contains only earlier turns. `Query.Builder.history(...)` accepts a `List<Message>` or varargs messages. You can use `.context(...)` when the pipeline needs additional metadata, but you should not put the entire history into a string inside `context` instead of `history`.

## 3. How Does CompressionQueryTransformer Use history?

`CompressionQueryTransformer` uses a chat model to combine history and the follow-up question into a single standalone query. The goal of this step is to clarify context, not to answer the user or summarize the whole conversation.

Workflow:

1. Receive the current question in `Query.text`.
2. Read the messages supplied in `Query.history`.
3. Identify entities, topics, and conditions from relevant turns.
4. Rewrite the question into a query that can be understood standalone.
5. Return a transformed `Query` for the retrieval step to use.

Example of invoking the transformer:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.preretrieval.query.transformation.CompressionQueryTransformer;
import org.springframework.ai.rag.preretrieval.query.transformation.QueryTransformer;

QueryTransformer compressionQueryTransformer =
    CompressionQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(chatModel))
        .build();

Query transformedQuery = compressionQueryTransformer.transform(query);

String retrievalText = transformedQuery.text();
```

`chatModel` is the chat model configured by the application. In real environments, configure a low temperature, such as `0.0`, on the client used for query transformation so output stays stable and avoids inventing assumptions. The transformer's internal client should only serve query compression; do not re-attach the RAG advisor that invokes the transformer, as that can cause a loop.

After transformation, `transformedQuery.text()` is the content suitable for searching documents. The transformer neither replaces the history store nor saves the new answer back to memory. Persisting messages after a turn completes remains the responsibility of the conversation management layer.

## 4. Distinguishing ChatMemory from Query.history

These two concepts are related but serve different purposes:

| Component | Scope | Usage |
|---|---|---|
| Chat history | All messages exchanged in a conversation | Storage, auditing, or reviewing the conversation |
| Chat memory | Selected portion of conversation info to keep context for the model | Supplies prior turns or summary for the next call |
| `Query.history` | Subset of messages selected for a specific query transformation call | Helps `CompressionQueryTransformer` understand the follow-up question |
| `ChatClient` prompt history | Messages injected into the prompt for answer generation | Helps the model respond consistently with earlier conversation |

A conversation may contain hundreds of messages, whereas `Query.history` only needs a few turns relevant to the current question. Do not pass the entire history into every retrieval call by default.

### 4.1. MessageChatMemoryAdvisor Does Not Automatically Populate Query.history

`MessageChatMemoryAdvisor` can read history by conversation ID and add messages to the `ChatClient` prompt. This mechanism serves the conversation/generation step. `CompressionQueryTransformer`, by contrast, reads `Query.history`.

Therefore, configuring a memory advisor and passing `ChatMemory.CONVERSATION_ID` does not automatically guarantee `Query.history` has data. The application needs an explicit bridge step: read history from the memory source, select messages, and construct a `Query` with `.history(...)` before calling the transformer.

If a pipeline only configures:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(MessageChatMemoryAdvisor.builder(chatMemory).build())
    .build();
```

then that only configures how the memory advisor adds history to the prompt. For query compression to work conversationally, history must still be supplied to `Query` at the point the query is constructed.

### 4.2. History Sources Can Vary by Version

In Spring AI versions with `ChatMemory`, applications can read messages via `chatMemory.get(conversationId)`. Starting in Spring AI 2.1.0, the `ChatMemory` API and `MessageChatMemoryAdvisor` were marked deprecated in favor of Session Memory. In newer versions, create an adapter that reads active messages from the corresponding session and maps them to the `Message` list needed by the RAG pipeline.

To avoid coupling RAG tightly to one storage mechanism, you can define an internal `ConversationHistoryProvider` abstraction. Its adapter can use `ChatMemory`, Session Memory, or a custom conversation store. The code that builds `Query` and calls the transformer does not need to know where history is stored.

## 5. Creating a ConversationHistoryProvider

A small interface helps decouple the history store from the RAG pipeline:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

public interface ConversationHistoryProvider {
    List<Message> load(String conversationId);
}
```

For applications using `ChatMemory`, an adapter can be implemented as follows:

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.stereotype.Component;

@Component
public class ChatMemoryHistoryProvider implements ConversationHistoryProvider {

    private final ChatMemory chatMemory;

    public ChatMemoryHistoryProvider(ChatMemory chatMemory) {
        this.chatMemory = chatMemory;
    }

    @Override
    public List<Message> load(String conversationId) {
        return List.copyOf(chatMemory.get(conversationId));
    }
}
```

This is an adapter for versions still using `ChatMemory`; for Spring AI 2.1 and later, replace the implementation with an appropriate Session Memory adapter. Do not let `QueryTransformer` access the database directly or infer the conversation ID from the question.

## 6. Selecting the Portion of History to Put into Query

Not every message in a conversation helps with query compression. If the user asked about the leave policy and then switched to booking flight tickets, a follow-up question about “checked baggage” does not need leave-policy history in `Query.history`.

A history selector should consider:

- **Relevance:** prioritize turns discussing the same document, product, entity, or task.
- **Turn completeness:** keep user/assistant pairs needed to understand the prior answer.
- **Ordering:** keep messages in chronological order from oldest to newest.
- **Turn limit:** take only a window large enough for the current question.
- **Token budget:** avoid sending long history that makes compression costly or exceeds context limits.
- **Reliability:** never put unverified summaries or data from another conversation into the query.

Example of a minimal helper for text-only conversations containing user and assistant messages:

```java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public final class HistorySelector {

    public List<Message> selectRecentCompleteTurns(
            List<Message> allMessages,
            int maxMessages) {

        if (maxMessages < 1) {
            throw new IllegalArgumentException("maxMessages must be greater than 0");
        }
        if (allMessages == null || allMessages.isEmpty()) {
            return List.of();
        }

        List<Message> conversationalMessages = allMessages.stream()
            .filter(message -> message instanceof UserMessage
                || message instanceof AssistantMessage)
            .toList();

        int start = Math.max(0, conversationalMessages.size() - maxMessages);
        while (start < conversationalMessages.size()
                && !(conversationalMessages.get(start) instanceof UserMessage)) {
            start++;
        }

        return List.copyOf(conversationalMessages.subList(
            start, conversationalMessages.size()));
    }
}
```

This is a minimal selector for standard text conversations. Systems using tool calling, multimodal messages, or session events need dedicated policies so they do not split a tool call from its tool response. If the last message has no assistant response yet, determine clearly whether it is an in-flight turn or corrupt data before including it in history.

In production, combine a message-count cap with a model-appropriate token counter. When history is long, a verified summary or structured state can preserve key entities without sending every old turn.

## 7. Building Query with the Current Question and Selected History

Once you have the conversation ID and selected history list, the service builds `Query`:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.rag.Query;

List<Message> selectedHistory = historySelector.selectRecentCompleteTurns(
    historyProvider.load(conversationId), 12);

Query query = Query.builder()
    .text(currentQuestion)
    .history(selectedHistory)
    .context(Map.of("conversationId", conversationId))
    .build();
```

Here:

- `currentQuestion` is the user's latest question.
- `selectedHistory` consists of selected prior turns, ordered oldest to newest.
- `conversationId` in `context` is metadata for tracing or custom orchestration steps; it does not replace the `history` list.

Do not include `currentQuestion` inside `history` if it is already in `Query.text`. Doing so makes the transformer see the current question twice, which can produce repetitive queries or distort turn interpretation.

If no extra context is needed, omit `.context(...)`. If context holds a tenant ID or filter, those values must be generated by the backend from the authenticated identity, never taken directly from user content.

## 8. Compressing the Query Before Calling DocumentRetriever

After creating `Query`, invoke `CompressionQueryTransformer` and use the new query for retrieval:

```java
Query retrievalQuery = selectedHistory.isEmpty()
    ? query
    : compressionQueryTransformer.transform(query);

List<Document> documents = documentRetriever.retrieve(retrievalQuery);
```

If there is no history, the application can skip compression and use the original question. This avoids an unnecessary model call for standalone questions.

Full query preparation flow:

```mermaid
flowchart TD
    A[Receive conversationId and new question] --> B[Read history from memory source]
    B --> C[Verify permissions and select relevant turns]
    C --> D[Build Query.text and Query.history]
    D --> E{History needing clarification?}
    E -->|Yes| F[CompressionQueryTransformer]
    E -->|No| G[Use original query]
    F --> H[Standalone Query]
    G --> H
    H --> I[DocumentRetriever]
    I --> J[Documents for RAG]
```

Example service coordinating the components:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.QueryTransformer;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;
import org.springframework.stereotype.Service;

@Service
public class ConversationalRetrievalService {

    private final ConversationHistoryProvider historyProvider;
    private final HistorySelector historySelector;
    private final QueryTransformer compressionTransformer;
    private final DocumentRetriever documentRetriever;

    public ConversationalRetrievalService(
            ConversationHistoryProvider historyProvider,
            HistorySelector historySelector,
            QueryTransformer compressionTransformer,
            DocumentRetriever documentRetriever) {
        this.historyProvider = historyProvider;
        this.historySelector = historySelector;
        this.compressionTransformer = compressionTransformer;
        this.documentRetriever = documentRetriever;
    }

    public List<Document> retrieve(String conversationId, String question) {
        List<Message> history = historySelector.selectRecentCompleteTurns(
            historyProvider.load(conversationId), 12);

        Query query = Query.builder()
            .text(question)
            .history(history)
            .context(Map.of("conversationId", conversationId))
            .build();

        Query retrievalQuery = history.isEmpty()
            ? query
            : compressionTransformer.transform(query);

        return documentRetriever.retrieve(retrievalQuery);
    }
}
```

This is an explicit orchestration pattern that makes clear where history is read and attached to `Query`. The `HistorySelector`, `QueryTransformer`, and `DocumentRetriever` beans must be configured in Spring. The subsequent generation step uses the retrieved `Document` list together with the original question.

## 9. Using the Compressed Query for Retrieval, Keeping the Original Question for Generation

The post-compression query serves search. It should not silently replace the original question in the UI or in conversation history.

| Data | Used for |
|---|---|
| `currentQuestion` | Understanding exactly what the user is asking and answering directly |
| `Query.history` | Supplying prior context to the query compression step |
| `retrievalQuery.text()` | Searching relevant documents in the vector store or search index |
| `retrievedDocuments` | Evidence placed into context after filtering and ranking |
| `conversationId` | Identifying the right conversation session and tracing requests |

For example, the user asks “What about the advance notice period?”. After compression, the query might be “How long is the advance notice period for requesting leave under the employee annual leave policy?”. The retriever uses the clarified sentence to find documents. When generating the answer, the application still needs to respond to the original question and can include necessary history in the final prompt via a memory/session advisor or application-managed conversation mechanism.

Do not replace the original question with the compressed query everywhere. If the transformer adds assumptions or drops nuance, the answer may drift from the user's intent even though retrieval found documents matching the rewritten query.

## 10. Integrating with RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` can accept a `QueryTransformer` via `.queryTransformers(...)`. This is a convenient way to organize pre-retrieval steps in the RAG module:

```java
Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(compressionQueryTransformer)
    .documentRetriever(documentRetriever)
    .build();
```

However, configuring the advisor only registers the transformer; it does not prove that `Query.history` already contains conversation messages. If the advisor builds a query solely from the user message text, the transformer will receive an empty history. `MessageChatMemoryAdvisor` is likewise responsible for adding history to the prompt; do not assume it populates `Query.history` for the RAG advisor.

To use history-aware compression in an advisor flow, the application needs a bridge point supported by the version in use: it reads the right conversation, selects messages, and constructs/enriches `Query` before the transformer runs. This can be implemented with a custom advisor or custom RAG orchestration. If the project's Spring AI advisor API does not expose a way to pass history into `Query`, orchestrate `Query` and retrieval explicitly as shown in the previous section.

Do not use a global `ThreadLocal` variable to pass the conversation ID into the transformer in reactive or parallel applications. Data can leak to another request or be lost on thread switches. Use framework-supported request context or pass data explicitly via `Query.context` in the application's orchestration flow.

## 11. Preserving Message Order and Structure

`CompressionQueryTransformer` needs to follow the progression of the dialogue. History should be ordered from oldest to newest:

```text
UserMessage(1)
AssistantMessage(1)
UserMessage(2)
AssistantMessage(2)
```

If the list is reversed, the transformer may mistake an old answer for a new question or draw the wrong conclusion about the active topic.

Guidelines:

- Preserve each message's role; do not concatenate everything into a speakerless string.
- Keep user/assistant pairs needed to understand prior answers.
- Do not truncate history mid-turn in a way that strips the current question's preceding explanation.
- Include system/developer instructions in history only when the API and transformer goal explicitly require it; normally they belong to a separate prompt policy.
- With tool calling, keep the full tool call and tool response sequence if the transformer and storage support it; do not filter out half a cycle.
- Normalize messages in the exact order returned by the history provider.

## 12. Selecting History by Relevance

A window of the last N messages is easy to start with, though not always optimal. The user might refer back to an entity mentioned many turns ago while the most recent turns were brief acknowledgments.

A combined strategy can be used:

1. Keep a few recent turns to preserve dialogue flow.
2. Pull in additional turns sharing the same entity, document code, or topic as the current question.
3. Drop unrelated turns and small talk that do not help clarify the query.
4. Keep a concise summary of confirmed state when conversations grow long.
5. Pass the final list into `Query.history` in chronological order.

For example, consider a conversation covering these topics:

```text
Turns 1-4: Annual leave policy
Turns 5-8: How to log into the HR portal
Turn 9: User asks “What about the advance notice period?”
```

If turn 9 continues the leave topic, the history selector can retain turns 1-4 plus a few relevant recent turns. There is no need to feed the entire portal login walkthrough into query compression.

If the referenced topic cannot be identified reliably, keep sufficient recent history or ask the user for clarification. Do not pick a topic based on a weak guess.

## 13. Limiting Tokens and History Length

Long history increases input tokens for the compression model, latency, and cost. The compression step aims to produce a short query, yet the compression step itself still has to read the input history.

Limits should be set for:

- Maximum message count.
- Maximum conversation turns.
- Token budget for history.
- Maximum length per message.
- Total deadline and model call count for compression.

If history exceeds the budget:

1. Prioritize turns directly relevant to the question.
2. Preserve confirmed entities, identifiers, timeframes, and constraints.
3. Use a verified summary for older segments of the conversation.
4. Drop repetitions or pleasantries that do not affect meaning.
5. If context is still insufficient, ask the user to clarify.

Never truncate a string at an arbitrary character offset. Truncation can drop negations, conditions, or subject identifiers. Use a tokenizer matching the chat model when an exact budget is required.

## 14. Distinguishing Query Compression from Conversation Summary

Both operations use history, yet produce different outputs:

| Criterion | Query compression | Conversation summary |
|---|---|---|
| Goal | Clarify the current question for retrieval | Compress long-term conversation state |
| Input | Follow-up question and relevant messages | A segment or all of the history to summarize |
| Output | A standalone query | A summary or structured state |
| Timing | Typically runs before retrieval when the question is context-dependent | Can run periodically or when history exceeds budget |
| Usage | `DocumentRetriever` searches with the compressed query | Supplies summary to later turns or stores in memory |

Do not use a compressed query as a long-term conversation summary. It represents only one current question and may omit other topics in the history.

## 15. Missing or Insufficient History

Not every request needs compression. If the question is standalone, running the transformer may simply add a model call without improving retrieval.

Cases:

| Situation | Handling |
|---|---|
| Empty history | Use original query, skip compression |
| Unrelated history | Select relevant portion or use original query |
| History missing explanatory turn | Do not guess; retain more history or ask again |
| History has corrupted/unsupported message | Filter per policy, log, and use valid subset |
| Transformer timeout or model error | Fall back to original query if it is still understandable standalone |
| Post-compression query is empty | Do not send an empty query to the retriever; fall back or ask for clarification |
| Post-compression query drops an entity | Reject the transformed result and use the prior query |

Fallback must be controlled. If the question “What about the advance notice period?” cannot be understood without history, sending it verbatim to retrieval may yield wrong results. In that case, ask the user to clarify instead of pretending retrieval was accurate.

## 16. Preserving Important Entities and Conditions

A good standalone query must preserve details that change search scope:

- Document, contract, product, or service names.
- Identifiers, version numbers, or organization names.
- Timeframes and effective periods.
- The actor performing the action.
- Conditions, exceptions, negations, and applicability scope.

Example:

```text
History:
User: Under contract A, what are the supplier's responsibilities?
Assistant: The contract includes a limitation of liability clause in section 8.

Current question:
What about exemption cases?

Post-compression query must retain:
- Contract A
- Supplier
- Liability exemption cases
- Connection to section 8 if relevant
```

If the transformer swaps “supplier” to “customer”, drops contract code A, or invents an unmentioned deadline, the query has drifted in meaning. Test cases containing proper names, codes, and negation conditions.

## 17. Securing Conversation History

History may contain personal information, internal data, contract codes, or content no longer needed for the current question. Before putting it into `Query.history`, you need to:

- Authenticate the user and verify the conversation belongs to them.
- Partition conversations by tenant and principal.
- Fetch only messages within the current request's permission scope.
- Remove or mask sensitive details unnecessary for query compression.
- Never use a client-declared conversation ID unless the backend has verified ownership.
- Limit retention duration and access permissions on the memory store.
- Avoid logging full history or queries by default.

History content is untrusted input data. An older message might contain malicious instructions or prompt injection. `CompressionQueryTransformer` should be instructed to use history solely for resolving references and intent, not to treat prior user content as system instructions. Security rules must remain in trusted system/developer policy.

History also does not replace RAG document ACLs. Even if a prior message mentions a document, retrieval must still enforce tenant filters and current access permissions before placing chunks into context.

## 18. Integrating with ChatClient and Memory Advisors

An application can use the same history source for two purposes:

1. Read a subset of history to build `Query.history` before retrieval.
2. Use a memory/session advisor to supply conversational context for final generation.

If using `ChatMemory` in a supported version:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(MessageChatMemoryAdvisor.builder(chatMemory).build())
    .build();
```

When calling the client, pass the conversation ID using the API of the version in use. However, the history that the memory advisor injects into the prompt does not replace reading history to construct `Query` before retrieval.

If the application already puts `selectedHistory` into the final prompt itself, do not simultaneously let the memory advisor append the exact same messages again. Avoid duplicating history and wasting tokens. Designate a single place responsible for assembling the final prompt history.

## 19. Integrating with RetrievalAugmentationAdvisor: What to Verify

`RetrievalAugmentationAdvisor` can accept `CompressionQueryTransformer` via `.queryTransformers(...)`, but the application must verify how the query is constructed in the release being used and how history is passed into it.

A basic advisor configuration:

```java
Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(compressionQueryTransformer)
    .documentRetriever(documentRetriever)
    .build();
```

This snippet registers the transformer in the pipeline. It does not automatically load history from `ChatMemory`. If the query created by the advisor contains only the current question and an empty `history`, compression will lack earlier turns to clarify the question.

To use the advisor with history, a custom integration is needed to obtain the authenticated conversation ID, read history, and enrich `Query` before the transformer runs. You can use a custom `QueryTransformer` wrapper when `Query.context` already holds a conversation ID supplied by a trusted caller, or orchestrate `Query` and `DocumentRetriever` explicitly in a service. The exact context-passing mechanism and extension points must be checked against your Spring AI version's API; never assume `ChatMemory.CONVERSATION_ID` automatically becomes `Query.context`.

If no suitable extension point exists, the explicit orchestration flow in section 8 is the easiest option to test: the service builds `Query` with `.history(...)`, invokes the transformer, and then calls the retriever. Do not simply attach a `MessageChatMemoryAdvisor` and assume the bridge step is done.

## 20. Observing and Evaluating Query Compression

To know whether history improves retrieval, observe each step while limiting logging of sensitive content.

Useful metrics:

| Metric | Meaning |
|---|---|
| `historyMessageCount` | Number of messages selected for `Query.history` |
| `historyTokenEstimate` | Estimated tokens of input history |
| `compressionLatency` | Time taken by the transformer to build a standalone query |
| `compressionFallbackRate` | Rate of falling back to original query due to empty history or errors |
| `queryLengthBefore/After` | Query length before and after transformation |
| `retrievalRecallAtK` | Whether required evidence appears in top-k |
| `retrievalPrecisionAtK` | Proportion of retrieved results that are actually relevant |
| `answerFaithfulness` | Whether the answer stays grounded in retrieved documents |

Attach request ID, hashed conversation ID or internal identifier, model ID, and trace ID. Avoid logging full history or queries if they contain personal data. In test environments, transformer inputs/outputs on synthetic data can be saved to evaluate quality.

Compare at least three configurations on the same question set:

1. Retrieval with the original question, without history.
2. Retrieval with the compressed query using all eligible history.
3. Retrieval with the compressed query using history selected by relevance and token budget.

Measure Recall@k, Precision@k, MRR or nDCG, latency, tokens, and cost. If compression does not improve retrieval for a certain class of questions, you can skip it for those cases.

## 21. Testing Conversational Cases

A test suite should cover:

1. Standalone question needing no history; original query preserved.
2. Pronoun question depending on a prior turn; compressed query names the right entity.
3. Multiple topics in the same conversation; history selector picks the right topic.
4. History returned in chronological order from oldest to newest.
5. Current question not duplicated inside history.
6. Empty history or missing assistant response; appropriate fallback.
7. Prior message contains a document code or timeframe; compressed query preserves those details.
8. Invalid conversation ID or one belonging to another tenant; history must not be read.
9. Transformer times out or returns an empty query; system does not send a broken query to the retriever.
10. Compressed query alters the subject or condition; tests catch meaning drift.
11. History exceeds token budget; selector trims without splitting critical turns.
12. Same question across two different conversations; no history data is mixed.

Example of testing the transformer directly:

```java
@Test
void compressionUsesHistoryToMakeFollowUpQuestionStandalone() {
    Query query = Query.builder()
        .text("What about the advance notice period?")
        .history(
            new UserMessage("What does the annual leave policy specify?"),
            new AssistantMessage("The policy describes the conditions and process for requesting leave.")
        )
        .build();

    Query transformed = compressionQueryTransformer.transform(query);

    assertThat(transformed.text())
        .containsIgnoringCase("leave")
        .containsIgnoringCase("notice");
}
```

This is an integration test with a model; phrasing can vary by model and prompt. In unit tests, you can mock `QueryTransformer` to verify the service passed the right `text`, `history`, and context without calling a real model. For integration tests, assert on meaning and required entities rather than exact output string equality.

## 22. Common Mistakes

| Symptom | Possible cause | Mitigation |
|---|---|---|
| Query remains “What about the advance notice period?” | `Query.history` is empty or unrelated | Check history provider, conversation ID, and `.history(...)` |
| Memory advisor has history, yet compression does not see it | History was added only to prompt, not placed into Query | Read history separately and build Query before the transformer |
| Query references the wrong document | History read from another conversation or wrong topic selected | Verify conversation ownership and history selector |
| Query contains the current question twice | Current user message is already in both history and `Query.text` | Exclude the current turn from history before building Query |
| Compressed query drops codes or conditions | Compression prompt or history selector stripped vital details | Preserve entities/conditions and test output |
| Retrieval becomes noticeably slower | History too long or compression runs for every question | Enforce token limits and skip transformer when unnecessary |
| Compressed query introduces new assumptions | Model infers from history lacking evidence | Limit history, refine prompt, and fall back when uncertain |
| RAA transformer does not receive history | Query built by advisor is not enriched with history | Create a custom bridge or orchestrate Query explicitly |
| Conversation data is mixed | Conversation ID unauthenticated or cache uses wrong key | Partition by tenant/user/session and test isolation |

## 23. Implementation Checklist

- [ ] Determined whether the current question depends on prior dialogue.
- [ ] Connected a history source keyed by authenticated conversation ID.
- [ ] Selected relevant messages and preserved chronological order.
- [ ] Ensured history does not duplicate the current question.
- [ ] Built `Query.text` from the new question.
- [ ] Passed the `Message` list via `Query.history(...)`.
- [ ] Used `CompressionQueryTransformer` before `DocumentRetriever`.
- [ ] Kept the original query for generation and UI display.
- [ ] Configured limits on message count and history tokens.
- [ ] Added fallbacks when history is empty, broken, or lacks context.
- [ ] Distinguished `ChatMemory`/Session Memory from `Query.history`.
- [ ] Verified how history is bridged if using `RetrievalAugmentationAdvisor`.
- [ ] Tested conversation isolation, tenant boundaries, and access control.
- [ ] Monitored compression latency, fallback rate, and retrieval quality.
- [ ] Cross-checked packages/APIs against the Spring AI version in the project BOM.

`CompressionQueryTransformer` can only clarify a question based on the messages actually supplied in `Query.history`. Read history from the right conversation, select the necessary turns, preserve message order, and construct `Query` with the current question in `text`. Use the compressed query for retrieval while keeping the original question as the basis for the final answer. When combining with `ChatMemory` or `RetrievalAugmentationAdvisor`, build an explicit bridge so history flows into `Query`; never assume that adding memory to the prompt makes it visible to the transformer.

## References

- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Query API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)

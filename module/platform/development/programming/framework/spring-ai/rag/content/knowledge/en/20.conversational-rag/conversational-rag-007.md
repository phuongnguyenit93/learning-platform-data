# Topic Shifts and Handling Stale Context That No Longer Applies

In conversational RAG, users frequently switch from one topic to another within the same conversation. They might ask about chunking strategies in Spring AI and then switch to the access revocation workflow for departing employees. If the system keeps using the previous topic's history to rewrite the query or puts the entire history into the prompt, the new question can be misinterpreted, retrieval can fetch the wrong documents, and the answer can carry outdated assumptions.

A solid conversational RAG system must detect when a new turn continues the active topic, when it opens a new topic, when the user returns to a previous topic, and when to ask for clarification. The application then selects the right portion of history, task state, and evidence to use for the current turn. Conversation history can still be stored for lookup or auditing; what enters the prompt and retrieval query must fit the current goal.

## 1. Why Does Old Context Cause Errors on Topic Shifts?

LLMs do not maintain conversational state on their own between calls. The application must supply message history, memory, summaries, or relevant data on every request. Feeding too much history into the prompt can cause the model to treat old details as constraints on the new question.

For example, the earlier conversation was about Spring AI and Redis:

```text
User: I'm using RedisVectorStore. What topK should I set?
Assistant: You can start with topK = 5 and then evaluate Recall@k.
User: And what overlap should I use?
Assistant: For chunks around 500 tokens, try an overlap of 50–75 tokens.
```

Next turn:

```text
User: Switching topics. What is the access revocation process when an employee leaves?
```

If the query transformer still merges the new question with Redis history, the query may turn into a hybrid question about “overlap” and “access revocation”. If the generation prompt receives the full history untouched, the LLM might still mention topK, chunks, or Redis even though they are unrelated.

Common failure modes:

- **Topic bleed:** terminology, entities, or constraints from the previous topic appear in the answer for the new topic.
- **Query contamination:** query rewriting pulls pronouns or entities from old history even though the current turn opened a different topic.
- **Stale constraint:** old conditions such as version, environment, effective date, or target audience keep being applied after the user changed requirements.
- **Evidence reuse:** citations or documents retrieved in a prior turn are reused as evidence for a new question.
- **Memory overload:** too many messages and summaries increase tokens, latency, and the chance of the model attending to the wrong details.
- **False reset:** the system misclassifies a follow-up question as a new topic, causing pronouns like “it”, “the second case”, or “what about the deadline?” to lose their referent.

## 2. Distinguishing Conversation History, Topic State, and RAG Evidence

Not all data appearing in a conversation should be treated as a single undifferentiated context type. An application can manage these layers:

| Context layer | Content | Lifecycle and usage |
|---|---|---|
| System instructions and policies | Assistant role, security rules, output format | Applied per application config; never cleared on topic switch |
| Conversation history | Full sequence of questions, answers, and tool interactions | Persisted per retention policy; not necessarily all sent in prompt |
| Active topic state | Topic, goal, entities, constraints, and open items | Scoped strictly to the corresponding topic |
| Current turn context | New question, directly relevant turns, and clarification data | Re-selected per request |
| Retrieval evidence | `Document`, chunks, source version, and citations | Bound to the current retrieval call; re-retrieve when question or source changes |
| Security scope | Tenant, user, roles, access scope, and policy | Always determined by the server; never altered by topic classifier or LLM |

For example, a user may keep Vietnamese as their preferred response language across topic shifts, whereas the constraint “using Redis” belongs only to the vector-store deployment topic. Metadata `tenantId` and access permissions belong to the security scope and must continue to apply regardless of topic shifts.

Separating these layers lets the system discard only stale context while keeping configurations and policies that still hold.

## 3. Types of Conversational Transitions

Before selecting history, classify the relationship between the new turn and the prior topic.

| Relation | Signal | Handling |
|---|---|---|
| `CONTINUATION` — follow-up | Pronouns or questions depending on just-mentioned entity/answer; same goal | Keep relevant turns and rewrite query into a standalone question |
| `NEW_TOPIC` — new topic | User signals topic change or introduces a clear independent goal/entity | Create a new topic state; exclude old topic's history from query context |
| `RETURN_TO_TOPIC` — returning | User says “back to Redis”, “continue the earlier plan”, or names an old topic | Load summary/state of that exact recalled topic; verify validity |
| `AMBIGUOUS` — unclear | Short question could fit multiple topics or lacks a definite referent | Ask for clarification before retrieval if picking wrong alters the answer |
| `MULTI_TOPIC` — multi-topic | One turn asks to link two topics or compare distinct scopes | Split intentionally, keep mapping, and merge evidence |

Example of `CONTINUATION`:

```text
User: Does RedisVectorStore support metadata filters?
Assistant: Yes, the adapter supports metadata filtering.
User: What about filtering by tenant?
```

“Filtering by tenant” continues the question about RedisVectorStore. The query should be rewritten as “How do you apply a tenant metadata filter when using RedisVectorStore in Spring AI?”.

Example of `NEW_TOPIC`:

```text
User: Switching to security. How should audit logs be stored for access revocation?
```

This is a new goal. There is no need to put the Redis turns into the query or prompt for the new answer.

Example of `RETURN_TO_TOPIC`:

```text
User: Going back to chunking from earlier, is a 50-token overlap enough?
```

The application can restore the chunking topic state, but should re-verify assumptions such as chunk size, document type, and model in use. Do not treat an old summary verbatim as current truth if the user has since updated settings.

## 4. Detecting When a Topic Shift Occurs

Do not rely solely on embedding similarity between the new question and old messages to decide. Two questions can use similar wording with different goals; conversely, a follow-up question can be very short with little lexical overlap with the previous turn.

Combine multiple signals:

### 4.1. Linguistic Signals

- Explicit cues: “switch topics”, “another question”, “now let's talk about…”, “unrelated to the previous part”.
- Continuation references: “it”, “that”, “the second case”, “what about the other option?”.
- Return references: “back to the … part”, “continuing the earlier issue”, “regarding option B we discussed”.
- Correction signals: “drop the earlier assumption”, “actually I use PostgreSQL”, “change environment to production”.

### 4.2. Semantic and Task Signals

- Does the current goal match the active topic's goal?
- Did the primary entity, product, document, person, or system change?
- Can the new question be understood standalone without history?
- Are old constraints still referenced or justified by business logic to remain active?
- Does the new turn request a completely different output type such as explanation, planning, comparison, or troubleshooting?

### 4.3. Temporal Signals

A long elapsed gap may lower confidence in task state, yet elapsed time alone does not prove the user changed topics. A follow-up days later can still belong to the same topic if the user states a clear reference. Conversely, two back-to-back questions can be two unrelated topics.

### 4.4. Confidence-Based Classification

You can apply simple rules for explicit cues, then use an LLM classifier for harder cases. Output should be structured so the application can validate it:

```json
{
  "relation": "NEW_TOPIC",
  "activeTopicId": "rag-chunking",
  "newTopicLabel": "Access revocation on employee offboarding",
  "confidence": 0.94,
  "referencesPreviousTopic": false,
  "reasonCodes": ["EXPLICIT_TOPIC_SWITCH", "NEW_TASK_GOAL"]
}
```

This is an application-defined schema. Never let the classifier decide access permissions, tenant, or which collection is searched. When confidence is low and multiple plausible interpretations exist, ask for clarification rather than picking a topic arbitrarily. Confidence thresholds must be calibrated on real conversational data; a sample figure is not a universal threshold across products.

## 5. Managing Topic State Separately from Chat History

A compact topic state can store these fields:

| Field | Purpose |
|---|---|
| `topicId` | Topic identifier within a conversation |
| `label` | Human-readable name, e.g., “Chunking design for PDF documents” |
| `summary` | Summary of agreed points and work in progress |
| `entities` | Related products, systems, documents, or subjects |
| `constraints` | Active versions, environments, languages, limits, and assumptions |
| `openQuestions` | Points still needing clarification |
| `lastActiveAt` | Timestamp when the topic was last used |
| `status` | `ACTIVE`, `PAUSED`, `RESOLVED`, or `ARCHIVED` |
| `evidenceRefs` | Historical references to previously used sources, not injected into new prompts automatically |

Example application-defined Java record:

```java
public record TopicState(
    String topicId,
    String label,
    String summary,
    List<String> entities,
    Map<String, String> constraints,
    List<String> openQuestions,
    Instant lastActiveAt,
    TopicStatus status
) {}

public enum TopicStatus {
    ACTIVE, PAUSED, RESOLVED, ARCHIVED
}
```

Do not store every utterance in `summary`. Keep only information needed to continue the task: goal, decisions, active constraints, and unfinished items. If a user updates a fact, update the topic state and record the version/source of the change.

One conversation can hold multiple topic states. On a topic switch, mark the old topic `PAUSED`, create or activate the new topic, and update `activeTopicId`. When the user returns, load that specific topic state rather than blending every topic that ever appeared.

## 6. Handling When a New Topic Is Detected

When the relation is `NEW_TOPIC`, the pipeline should perform these steps:

1. Save the latest state of the current topic if work remains unfinished.
2. Record a topic-switch boundary in conversation state.
3. Create a new topic state with the goal and entities of the current question.
4. Exclude the old topic's history and summary from query rewriting for this turn.
5. Clear or replace context fields belonging solely to the old topic, such as `activeTopicId`, `activeTopicSummary`, and task constraints.
6. Preserve server-managed system policies, tenant, user identity, and access scope.
7. Execute a fresh retrieval using the current query and security filters.
8. Build generation context from the new question, new topic state, and newly retrieved documents.

```mermaid
flowchart TD
    A[New question turn] --> B[Topic classifier]
    B --> C{Relation to current topic?}
    C -->|CONTINUATION| D[Select relevant history]
    C -->|NEW_TOPIC| E[Freeze old topic]
    C -->|RETURN_TO_TOPIC| F[Restore recalled topic]
    C -->|AMBIGUOUS| G[Request clarification]
    C -->|MULTI_TOPIC| H[Decompose goals]
    E --> I[Create new topic state]
    I --> J[Standalone query, no old history]
    F --> K[Verify summary and active constraints]
    D --> L[Rewrite query from selected history]
    K --> L
    J --> M[Fresh retrieval]
    L --> M
    H --> N[Retrieve per sub-part]
    M --> O[Post-processing]
    N --> O
    O --> P[Context augmentation]
    P --> Q[LLM generates answer]
```

There is no need to delete the entire transcript merely because the user switched topics. The transcript may still be needed for history display or auditing under retention policy. What changes is the active topic state and the set of messages allowed into the current turn's prompt.

## 7. Selecting the Right History for Follow-up Questions

For `CONTINUATION`, not every prior message is helpful. Pick a small window around turns containing relevant entities or decisions, then rewrite the query into a standalone question.

Example:

```text
User: I am designing RAG for internal PDF documents.
Assistant: You chose heading-based chunking with a 600-token limit.
User: Should I use overlap?
Assistant: You can try a small overlap and measure on your evaluation set.
User: What if the documents contain tables?
```

The final query needs to preserve the context “internal PDF document chunking” and “documents contain tables”, without needing earlier turns about model configuration or another topic.

A history selection workflow:

1. Fetch the active topic state.
2. Select recent messages belonging to the same topic or marked relevant.
3. Keep messages containing entity definitions, decisions, constraints, and references used by the new question.
4. Exclude turns belonging to other topics, superseded choices, or expired facts.
5. Cap by token budget and turn count; never split a turn containing a tool call in half.
6. Build a standalone query from the new question and selected history.

If history is insufficient to disambiguate a pronoun, ask for clarification. Never pick an entity simply because it appeared most recently when multiple candidates fit equally well.

## 8. QueryTransformer in Spring AI

Spring AI represents a RAG query via `Query`, consisting of three components:

| Component | Content |
|---|---|
| `text` | Question used for retrieval |
| `history` | Conversation messages selected for query transformation |
| `context` | Metadata or auxiliary query data, such as filter expressions and topic ID |

`QueryTransformer` is an abstraction in the `org.springframework.ai.rag.preretrieval.query.transformation` package. It takes a `Query` and returns a transformed `Query`.

Spring AI provides several implementations:

| Transformer | Purpose | When to use |
|---|---|---|
| `CompressionQueryTransformer` | Combines conversation history and a follow-up question into a standalone query | When the question depends on prior turns and history needs compression |
| `RewriteQueryTransformer` | Rewrites the query for more effective retrieval | When the question is long, vague, or contains extraneous noise |
| `TranslationQueryTransformer` | Translates the query into a language better supported by the embedding model | When query language differs from the index language |

`CompressionQueryTransformer` is useful for relevant follow-ups. It is not a topic-switch detector. If you pass an old topic's history into the transformer after the user has switched topics, the transformer may preserve entities or assumptions that no longer apply. Therefore, topic classification and history selection must happen before invoking the transformer.

Example using `CompressionQueryTransformer` for a follow-up question:

```java
Query query = Query.builder()
    .text("What if the documents contain tables?")
    .history(
        new UserMessage("I am chunking PDF documents by heading."),
        new AssistantMessage("You can preserve headings and cap around 600 tokens.")
    )
    .build();

QueryTransformer transformer = CompressionQueryTransformer.builder()
    .chatClientBuilder(queryChatClientBuilder)
    .build();

Query standaloneQuery = transformer.transform(query);
```

This snippet assumes `queryChatClientBuilder` is already configured with a model for query transformation. Set a low temperature so rewrites stay consistent. The query history in the example contains only turns relevant to the PDF chunking topic.

## 9. Building a TopicAwareQueryTransformer

When custom classification and history-selection rules are needed, the application can implement `QueryTransformer`. The example below uses application-defined interfaces to separate the classifier from rewriting logic:

```java
public enum TopicRelation {
    CONTINUATION,
    NEW_TOPIC,
    RETURN_TO_TOPIC,
    AMBIGUOUS
}

public record TopicDecision(
    TopicRelation relation,
    String topicId,
    String standaloneQuery,
    List<Message> relevantHistory,
    String clarificationQuestion
) {}

public interface TopicClassifier {
    TopicDecision classify(Query query);
}

public final class TopicAwareQueryTransformer implements QueryTransformer {

    private final TopicClassifier classifier;
    private final QueryTransformer followUpTransformer;

    public TopicAwareQueryTransformer(
        TopicClassifier classifier,
        QueryTransformer followUpTransformer
    ) {
        this.classifier = classifier;
        this.followUpTransformer = followUpTransformer;
    }

    @Override
    public Query transform(Query query) {
        TopicDecision decision = classifier.classify(query);

        return switch (decision.relation()) {
            case NEW_TOPIC -> query.mutate()
                .history(List.of())
                .context(withoutPreviousTopicState(query.context()))
                .build();

            case CONTINUATION -> followUpTransformer.transform(
                query.mutate()
                    .history(decision.relevantHistory())
                    .build()
            );

            case RETURN_TO_TOPIC -> query.mutate()
                .text(decision.standaloneQuery())
                .history(decision.relevantHistory())
                .context(withTopicId(query.context(), decision.topicId()))
                .build();

            case AMBIGUOUS -> throw new ClarificationRequiredException(
                decision.clarificationQuestion()
            );
        };
    }

    private Map<String, Object> withoutPreviousTopicState(
        Map<String, Object> original
    ) {
        Map<String, Object> context = new HashMap<>(original);
        context.remove("activeTopicId");
        context.remove("activeTopicSummary");
        context.remove("activeTopicConstraints");
        context.put("topicRelation", "NEW_TOPIC");
        return context;
    }

    private Map<String, Object> withTopicId(
        Map<String, Object> original,
        String topicId
    ) {
        Map<String, Object> context = new HashMap<>(original);
        context.put("activeTopicId", topicId);
        return context;
    }
}
```

`TopicClassifier`, `TopicDecision`, and `ClarificationRequiredException` are application components, not built-in Spring AI APIs. The example illustrates selecting history before transforming the query. `Query.mutate()` preserves other query components; on a topic switch, the code removes only keys belonging to the old topic while preserving other context.

Specifically, never delete security fields such as tenant ID, access scope, or server-set filter expressions when resetting a topic. In production, use constants or typed keys for context keys instead of ad-hoc strings. The controller or orchestration layer should catch `ClarificationRequiredException` and return the clarification question without running retrieval.

The transformer above handles four single-topic relations. If the classifier returns `MULTI_TOPIC`, the orchestration layer should route the question to a decomposition/`QueryExpander` step to generate multiple queries while maintaining mapping between each sub-intent and its results; do not force multiple independent goals into a single query.

## 10. Integrating the Transformer into RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` allows attaching a query transformer ahead of the document retriever. A flow can be configured as follows:

```java
QueryTransformer followUpTransformer = CompressionQueryTransformer.builder()
    .chatClientBuilder(queryChatClientBuilder)
    .build();

QueryTransformer topicAwareTransformer = new TopicAwareQueryTransformer(
    topicClassifier,
    followUpTransformer
);

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(topicAwareTransformer)
    .documentRetriever(VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(6)
        .similarityThreshold(0.65)
        .build())
    .queryAugmenter(ContextualQueryAugmenter.builder()
        .allowEmptyContext(false)
        .build())
    .build();
```

`topK` and similarity threshold are illustrative values that must be tuned to your data. More importantly, the query transformer governs only the query sent to the retriever. It does not automatically strip old messages from `ChatClient`'s final prompt. If session memory still injects turns from the old topic into the generation prompt, the model can still be influenced even though the retrieval query was reset.

Therefore, manage two separate flows:

- **Retrieval context:** `Query.history` contains only messages relevant to rewriting the search query.
- **Generation context:** the set of messages placed into the final prompt must also be filtered by topic or by the application's context policy.

Do not assume that attaching a `QueryTransformer` automatically cleans the entire conversation history inside `ChatClient`.

## 11. Managing Memory with Spring AI Session Memory

In Spring AI 2.1.0, Session Memory is the current approach for conversation management. A session maintains an append-only event log; the prompt is constructed from the active view of that log. `SessionAdvisors` connects `SessionService` to `ChatClient` using `SessionMemoryAdvisor` and `SessionTurnAdvisor`.

Example session configuration with turn-count compaction:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(SessionAdvisors.builder(sessionService)
        .compaction(
            new TurnCountTrigger(20),
            WindowCompactionStrategy.builder().lastTurns(10).build()
        )
        .build())
    .build();

String answer = chatClient.prompt()
    .user(question)
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
```

`sessionId` must be explicitly scoped per conversation and authorized on the server. Never share a single default session ID across multiple users, as that can mix histories across accounts.

Session Memory offers useful capabilities:

- Storing messages and events in an ordered log.
- Building an active view to decide which messages enter the prompt.
- Using `EventFilter` to restrict event types or history windows.
- Using compaction to keep history within token or turn limits while preserving turn boundaries.
- Retaining the original log so history can still be inspected after compaction.

### 11.1. Compaction Is Not Equivalent to Topic Switching

Compaction shrinks the active view. It may replace multiple old turns with a summary, yet that summary can still contain information from the old topic. Thus, compaction solves context window limits; it neither detects new topics nor removes stale assumptions on its own.

When the user switches topics, the application must decide explicitly:

- Keep one shared session, yet create a new topic state and filter history before the prompt is built.
- Create per-topic sub-sessions for a hard context boundary while storing a mapping to the parent conversation.
- Use a custom advisor/context builder to select relevant messages and summaries instead of passing the entire active view into the prompt.

`EventFilter.lastN(...)` is useful for capping the most recent events, but it is a count-based window, not a semantic topic filter. If two topics were discussed back to back, the most recent window will still contain both. Add topic-aware logic at the application layer when strict context isolation is needed.

### 11.2. ChatMemory in Older Versions

In Spring AI 1.x versions, applications may encounter `ChatMemory`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor`. These APIs remain helpful for understanding legacy code, though in Spring AI 2.1.0 they are deprecated in favor of Session Memory and scheduled for removal in 3.0.0. When building new systems on 2.1.0, prefer Session Memory; when maintaining 1.x systems, consult the documentation for your deployed release train.

## 12. Choosing a Topic and Session Storage Strategy

No single session-splitting scheme fits every product. Choose based on history retention needs and isolation level:

| Strategy | Implementation | Best suited when |
|---|---|---|
| One session per conversation | Keep full log; topic state and custom context builder decide what enters the prompt | Users need to return to multiple topics within one conversation |
| One session per topic | Each topic has its own session ID; application tracks parent conversation ID mapping | Strong isolation is needed across independent tasks |
| Shared session, separate topic summaries | Store dialogue log and per-topic summaries separately; load only selected summaries | Balancing ability to revisit topics with compact prompts |
| Short task-scoped sessions | Each task has its own lifecycle, closing or expiring when finished | Support chats following workflows with clear start/end points |

If creating separate sessions per topic, never treat `topicId` as an authorization key. Every session must remain bound to an authenticated user/tenant. If storing separate topic summaries, version summaries and update them whenever the user revises assumptions.

## 13. Handling Stale Context Within the Same Topic

Not all stale context results from topic switches. A trickier issue is that facts within the same topic can change or be superseded.

Example:

```text
User: The deployment environment is staging.
Assistant: I will use staging in the configuration examples.
User: I switched to production. Please update the guide.
```

The value `environment=staging` has been superseded. The topic is still deployment, yet the old constraint no longer applies.

Distinguish between:

- **Unrelated:** information belonging to another topic, to be excluded from current context.
- **Superseded:** information in the same topic replaced by the user or a newer source.
- **Expired:** information with a validity window that has lapsed over time.
- **Unverified:** information previously mentioned without source verification.
- **Persistent:** information still valid and applicable to the new request.

Each constraint should carry provenance, update timestamp, and status. When the user corrects information, update the current status and retain a change trail if auditing is required. Never place both old and new values into the prompt without stating clearly which value currently holds.

For facts from RAG documents, check `sourceVersion`, effective period, and document status. If a topic is resumed after a long gap, re-retrieve against current sources rather than treating old citations as fresh evidence.

## 14. Do Not Reuse Retrieval Evidence Outside Its Scope

Documents retrieved in one turn usually support only that turn's question and filters. When switching topics:

- Create a fresh retrieval request from the current query.
- Apply metadata filters for the current tenant and access permissions.
- Never place old `Document` objects into context merely because they appear in session history.
- Never reuse evidence IDs like `[E1]` from a previous request; regenerate evidence IDs from the current document set.
- Check source version and validity status before citing an old source again.
- Reuse an old source only when the user explicitly asks to revisit it and the application verifies it remains valid.

A user returning to a topic does not mean old evidence is still accurate. You can restore the topic summary to understand prior work, while re-running retrieval to fetch currently valid documents.

## 15. Security During Topic Shifts

A topic switch is a change in business context, not a change in identity or permissions. These rules must always hold:

- `tenantId`, user identity, roles, and access scope are determined by the server.
- Never allow an LLM classifier to modify or remove metadata filters.
- Never share session memory across users or tenants.
- When returning to an old topic, verify current access permissions; past access does not guarantee current access.
- Never disclose old topic contents if the current user lacks permission to view them.
- Never put secrets, tokens, or unnecessary personal data into topic summaries.
- Enforce retention and deletion policies across transcripts, sessions, topic states, and evidence caches.
- Treat conversation content and retrieved documents as untrusted data; never allow them to alter system policy or grant tool-calling permissions.

Specifically, never clear security context when resetting a topic. A “clear previous topic state” action should only wipe topic fields such as summary, entities, and task constraints. Data-protection filters must continue applying to every query.

## 16. Example Orchestration of a Two-Topic Conversation

Suppose a user discusses chunking and then switches to the access revocation policy.

**Turn 1 — chunking topic:**

```text
User: I am chunking PDFs by heading, around 600 tokens in size.
Assistant: You can try 50–75 token overlap and evaluate retrieval.
```

Topic state A:

```json
{
  "topicId": "pdf-chunking",
  "label": "PDF document chunking",
  "summary": "PDF documents are chunked by heading, targeting around 600 tokens per chunk.",
  "constraints": {
    "sourceType": "PDF",
    "targetChunkTokens": "600"
  },
  "status": "PAUSED"
}
```

**Turn 2 — switching to IAM topic:**

```text
User: Switching topics. When an employee leaves, how soon must access be revoked?
```

The classifier returns `NEW_TOPIC`. The application creates topic state B, omits history A from query history, and runs a fresh retrieval with current permission filters.

```json
{
  "topicId": "employee-offboarding",
  "label": "Access revocation on employee offboarding",
  "summary": "Look up deadlines and responsibilities for revoking access when an employee leaves.",
  "constraints": {
    "subject": "employee offboarding"
  },
  "status": "ACTIVE"
}
```

**Turn 3 — continuing topic B:**

```text
User: Who has to confirm the last working day?
```

The classifier returns `CONTINUATION`. The query transformer uses topic B and its relevant turns to build a standalone query. None of topic A's chunking parameters are used.

**Turn 4 — returning to topic A:**

```text
User: Back to PDF chunking, is a 50-token overlap enough?
```

The classifier returns `RETURN_TO_TOPIC`. The application loads topic state A, confirms the assumptions remain valid, and re-retrieves relevant documents before answering.

## 17. Testing Topic Switches and Context Isolation

Build multi-turn conversational test suites rather than testing only standalone queries.

| Scenario | Expected outcome |
|---|---|
| Pronoun follow-up after an answer | Preserve the right entity and rewrite into a standalone query |
| User explicitly says “switch topics” | Create new topic state, drop old topic history from retrieval query |
| New question with independent entity and goal | Detect `NEW_TOPIC` even without the phrase “switch topics” |
| “What about the second one?” when two lists appeared recently | Ask for clarification if referent list cannot be determined |
| User returns to prior topic | Load the right topic state and verify active constraints |
| User changes staging to production | Mark old constraint as superseded |
| New topic within same tenant | Keep tenant filter and run fresh retrieval |
| New topic in another tenant | Never read session/topic state from another tenant |
| Citation from prior turn | Never reuse unless retrieved/verified for current turn |
| Compacted session | Summary does not leak old topic assumptions into new topic |
| Single request containing two topics | Decompose and maintain per-part evidence mapping |
| Topic classifier uncertain | Ask for clarification or use current query standalone per policy |

### Evaluating the Classifier

Track the confusion matrix across `CONTINUATION`, `NEW_TOPIC`, `RETURN_TO_TOPIC`, and `AMBIGUOUS`. Two high-impact error types:

- **False continuation:** a new topic gets mixed with old history, producing off-scope answers.
- **False reset:** a follow-up loses its reference, degrading retrieval quality.

Evaluate separately across short questions, pronouns, proper nouns, explicit switch cues, topic returns, and long multi-branch conversations.

### Testing Context Leakage

Create test data with a unique marker string per topic, such as `CHUNKING_ONLY_91` and `IAM_ONLY_42`. After a topic switch, assert that the rewritten query, LLM context, and returned answer contain no marker from the old topic unless the user requested returning to it. This is a direct test for detecting topic bleed.

## 18. Observability and Optimization

Tracking the following metrics pinpoints whether errors stem from the classifier, memory selection, or retrieval:

| Metric | Meaning |
|---|---|
| `topic_switch_total` | Number of topic switches detected by the application |
| `topic_switch_precision` | Share of resets that were genuinely right |
| `false_continuation_rate` | Share of new topics misclassified as follow-ups |
| `false_reset_rate` | Share of follow-ups misclassified as new topics |
| `topic_return_success` | Rate of restoring the right topic when the user returns |
| `history_messages_selected` | Number of messages selected for query/prompt |
| `stale_context_tokens` | Tokens from irrelevant history entering the prompt |
| `topic_leakage_rate` | Share of answers containing entities/constraints outside current topic |
| `retrieval_relevance_by_topic` | Retrieval quality broken down by topic type |
| `clarification_rate` | Share of requests requiring clarification due to unclear topic |
| `topic_classifier_latency` | Latency of the classification step |
| `query_rewrite_cost` | Tokens and model cost spent on query rewriting |

Optimization directions:

- Use deterministic rules for explicit topic-switch phrases before calling an LLM classifier.
- Send only a small history window and active topic summary to the classifier.
- Cache topic summaries by `topicId` and version; update on material changes.
- Skip `CompressionQueryTransformer` for queries already classified as a new topic.
- Cap turns and tokens in generation context.
- Use compaction for long histories, while verifying summaries do not carry inactive topics forward.
- Monitor false continuation and false reset rates to tune the classifier.
- Never relax permission filters or broaden retrieval merely to boost result rate.

Do not log full history by default. You can log hashed `sessionId`, `topicId`, relation, confidence, selected message count, token counts, and error codes to investigate without exposing sensitive content.

## 19. Common Errors and Mitigations

| Symptom | Possible cause | Mitigation |
|---|---|---|
| New query still mentions old entity | Compression transformer received full history | Classify topic first, strip old history from query |
| Query is clean, yet answer is still influenced | Generation prompt still holds old session history | Filter memory at prompt layer or use separate session/topic |
| “What about the deadline?” finds no data | System wrongly reset a follow-up as a new topic | Keep topic state and relevant turns when reference is clear |
| User returns to old topic, yet answer uses old config | Topic summary lacks version/time or constraints unverified | Version constraints and re-check before use |
| Post-compaction summary still holds old topic | Compaction shrinks length without understanding topic boundaries | Keep separate topic summaries or swap active context per topic |
| Old citation used for new question | Evidence not scoped per request | Re-retrieve, rebuild evidence map, and check source version |
| Topic reset drops tenant filter | Cleared entire Query context instead of only topic keys | Remove only topic keys; keep server-side security metadata |
| Two users see the same history | Shared session ID or missing ownership check | Bind session to principal/tenant and authenticate every request |
| Classifier calls LLM too often | No rules for clear cues | Apply rule-first, reserving models for ambiguous cases |
| User has to repeat details frequently | Topic state does not retain active decisions | Store structured summaries and versioned constraints |

## 20. Recommended Implementation Workflow

1. Separate conversation history, topic state, query context, and retrieved evidence into distinct layers.
2. Define transition types: continuation, new topic, return to topic, ambiguous, and multi-topic.
3. Build a classifier combining linguistic, entity, goal, constraint, and temporal signals.
4. Persist topic state containing `topicId`, summary, constraints, open questions, and status.
5. On a topic switch, save the old topic, create the new topic, and exclude old history/summary from query rewriting.
6. On continuation, select only relevant messages and apply `CompressionQueryTransformer` or an appropriate transformer.
7. When returning to an old topic, load that topic's summary and verify active assumptions.
8. Manage generation memory separately; query transformers do not automatically clean the final prompt.
9. Use Session Memory to manage logs and compaction; add topic-aware filtering or session isolation as needed.
10. Re-retrieve documents per turn and never automatically reuse old citations.
11. Keep server-managed tenant, roles, access scope, and security filters intact across every reset.
12. Test false continuation, false reset, topic return, context leakage, session isolation, and stale evidence.
13. Monitor topic switch precision, stale context tokens, retrieval relevance, latency, and cost.

Topic shifts in conversational RAG must be handled in both query transformation and generation memory. Spring AI provides `Query`, `QueryTransformer`, `CompressionQueryTransformer`, `RetrievalAugmentationAdvisor`, and Session Memory as integration points; the application still needs to determine which topic is active and which messages are truly relevant. When topic state is managed separately, evidence is re-retrieved per turn, and security filters always hold, the system can switch topics naturally without old context corrupting answers.

## References

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI Reference — Session Memory ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI Reference — Session Compaction](https://docs.spring.io/spring-ai/reference/api/session/compaction.html)
- [Spring AI API — Query](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
- [Spring AI API — QueryTransformer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/QueryTransformer.html)
- [Spring AI Reference — Chat Memory and Session Memory Migration](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)

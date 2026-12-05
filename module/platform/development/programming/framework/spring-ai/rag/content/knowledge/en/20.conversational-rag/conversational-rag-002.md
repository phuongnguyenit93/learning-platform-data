# Separating Conversation History from the Knowledge Base for Retrieval

In a Conversational Retrieval-Augmented Generation (Conversational RAG) application, the model needs two types of context that serve different purposes. Conversation history shows what the user and assistant have exchanged in the current session. The knowledge base holds documents, policies, guidelines, and business data that the system can retrieve as evidence for the answer.

These two sources often appear together in a prompt, yet they cannot replace each other. History helps interpret follow-ups such as “the second option”, “does it have any limits?”, or “do it the way we just discussed”. The knowledge base helps verify information such as API versions, processing deadlines, policy clauses, or approved procedures. A previous assistant response can be helpful for understanding the conversation, but it does not automatically become a business fact. A document in the knowledge base can be an authoritative source, yet it does not tell you which entity the user is referring to in the current question.

For SPRING_AI_RAG, you need to design how conversation history and the knowledge base are stored, selected, and protected separately. Spring AI provides Session Memory to maintain conversation state, along with `VectorStore`, retrievers, and advisors to search documents. This lesson clarifies the difference between the two data types, how they work together in a Q&A turn, how to handle history-dependent questions, and common mistakes when mixing them.

## 1. Two Types of Context Answer Two Different Questions

Consider a conversation:

```text
User: I am building a RAG application with Spring AI and PostgreSQL.
Assistant: You can use PGVector to store embeddings and metadata.
User: I want to restrict results by tenant.
Assistant: You can apply a metadata filter at the retrieval step.
User: Is the second approach suitable for a multi-tenant system?
```

The final question depends on history. If only “Is the second approach suitable for a multi-tenant system?” is sent to vector search, the query does not say what “the second approach” is. History provides the reference needed to understand that the user means a metadata filter.

Once the intent is identified, the knowledge base can provide evidence on how Spring AI applies metadata filters, vector store capabilities, security requirements, and backend limitations. Using only history, the assistant might repeat an unverified old answer. Using only the knowledge base, the assistant might retrieve documents on the right topic without knowing which option the user is following up on.

| Context source | Question it answers | Example |
|---|---|---|
| Conversation history | “What are we talking about? What choices or constraints did the user state?” | The user is using PostgreSQL and wants data isolation by tenant |
| Knowledge base | “What do authoritative documents or facts say?” | Spring AI documentation, security policies, approved architecture guidelines |

A solid Conversational RAG turn typically uses history to understand the question, uses the knowledge base to find evidence, and combines both when generating the answer.

## 2. What Is Conversation History?

Conversation history is the sequence of exchanges between the user and the system within a conversation. It may contain:

- User questions and requests.
- Previous assistant responses.
- Agreed choices, assumptions, and decisions.
- Information the user provided about their context or project.
- Tool calls and tool results if the system stores them.
- Corrections or updates the user made to earlier information.

History maintains continuity. For example, the user already stated that the project uses PostgreSQL 16; in a later turn they ask “is this version supported?”. The system needs history to understand that “this version” means PostgreSQL 16.

### 2.1. Chat History and Conversation Memory Are Not Entirely the Same

In application design, it helps to distinguish:

- **Chat history:** the complete record of exchanged messages, usually needed for UI display, auditing, export, or session restoration.
- **Conversation memory:** the subset of history selected to provide context for a single model call. It may be a window of recent messages, a summary, or a filtered set of messages.

Not all chat history needs to be sent to the model on every turn. Long conversations can exceed the token budget, include no-longer-relevant content, or contain sensitive information that does not need to be reused. Conversation memory is a controlled view over the history.

### 2.2. History May Contain Unverified Information

A conversation can contain:

- Temporary assumptions stated by the user.
- A previous assistant answer that was wrong or ungrounded.
- A decision that was changed in a later turn.
- Content the user quoted from an external source without verification.
- An answer that was only true for an earlier version or point in time.

Therefore, history should be used to understand intent, preferences, choices, and conversational references. When a question requires business facts or information that can change, verify it against the knowledge base or an authoritative data source.

## 3. What Is the Knowledge Base for Retrieval?

A knowledge base is the collection of data that the application prepares for searching and using as evidence. In a RAG pipeline, data typically goes through these steps:

1. Ingest documents from authorized sources.
2. Parse and extract content.
3. Normalize metadata such as title, version, effective date, and access permissions.
4. Split documents into appropriate chunks.
5. Generate embeddings for the chunks.
6. Store vectors along with content and metadata in a vector store or search backend.
7. Retrieve relevant chunks when a question arrives.

A knowledge base typically contains data reusable across many conversations, for example:

- Technical documentation, API references, and deployment guides.
- HR, finance, security, or operational policies.
- Product documentation, procedures, and FAQs.
- Approved records with source metadata.
- Business data with controlled access permissions.

Unlike conversation history, documents in a knowledge base can be managed by version, effective status, provenance, owner, and access permissions. This is the basis for determining whether a passage is suitable as evidence.

### 3.1. VectorStore Is Not Automatically a Trusted Knowledge Base

`VectorStore` is an abstraction for storing and retrieving vectors alongside documents. It does not decide on its own whether a document is approved, still in effect, or authorized for the user. The application must manage ingestion, metadata, permission filters, versioning, and source quality.

A chunk with high similarity only means it is close to the query under the vector store's distance metric. That does not prove the chunk is official, up to date, or permitted to be shown. Metadata and policies must be combined to evaluate results.

### 3.2. The Knowledge Base Is Not a Copy of Every Conversation

All user and assistant messages should not be automatically ingested into a shared knowledge base. Conversations may contain personal data, project data, secrets, unverified answers, or private content. If you want to turn a conclusion from a conversation into reusable knowledge, it must go through proper selection, verification, sanitization, authorization, and approval.

## 4. Comparing Conversation History and the Knowledge Base

| Criterion | Conversation history | Knowledge base |
|---|---|---|
| Purpose | Maintain dialogue flow and conversation state | Provide evidence for answering questions |
| Scope | One session or one conversation | A corpus, tenant, domain, or authorized user group |
| Data unit | Message, event, turn, and summary | Document, chunk, embedding, and metadata |
| Ordering | Chronological exchange order | By relevance, score, or search ranking |
| How data is read | Read active session view or selected history | Semantic search, keyword search, hybrid retrieval, or filtered queries |
| Lifecycle | Appended per turn; can be filtered, compacted, or expired | Ingest, version, update, revoke, and reindex |
| Reliability | May contain assumptions and outdated answers | Depends on source, approval status, and metadata |
| Authorization | Session owner and conversation read permissions | Tenant, access group, classification, and document permissions |
| Citation | Usually not a business source | Traceable to document, chunk, page, or section |
| Used for | Resolving references, per-session personalization, continuing tasks | Verifying facts, rules, guides, and domain information |

Both data types can live on the same physical infrastructure, but logical stores, schemas, namespaces, retention, and access controls must be cleanly separated. Sharing a single PostgreSQL cluster does not mean mixing session tables with document vector tables or applying the same retention policy.

## 5. Session Memory in Spring AI

Starting in Spring AI 2.1.0, Session Memory is the recommended mechanism for managing conversation state. A session stores an append-only event log. The model prompt is built from an active view of that log.

A session can contain:

- User `UserMessage` entries.
- Assistant `AssistantMessage` entries, including messages with tool calls.
- `ToolResponseMessage` entries from tools.
- Application-defined metadata and events.
- Compaction events indicating which portion of history is replaced by a summary in the active view.

A session is not a vector knowledge base. It manages the state and history of a conversation. `SessionService` provides create, read, and append-event operations; `SessionRepository` handles persistence.

### 5.1. Full Log and Active View

Spring AI distinguishes two ways of reading:

- `sessionService.getMessages(sessionId)` returns the full message history, including parts that have been compacted and their corresponding summary.
- `sessionService.getActiveMessages(sessionId)` returns messages in the current active view, i.e., the part suitable for building the model prompt.

When history grows long, compaction can generate a summary and mark a boundary in the log. The original log is preserved; from then on, the active view uses the summary together with retained turns. Compaction occurs at turn boundaries to avoid separating a tool call from its tool result or separating an answer from its corresponding question.

For conversational-context retrieval, the active view should usually be used rather than loading the entire log. However, if auditing or full replay is needed, read the full log under appropriate permissions. Do not treat a compacted summary as exact evidence for figures or clauses; verify those facts in the knowledge base.

### 5.2. Session ID Must Be Determined Securely

Every request must carry a session ID. Never use a single fixed session ID for all users, because their histories could be mixed. The application should:

- Generate or map session IDs on the server side.
- Verify that the session belongs to the current user/tenant.
- Never trust a client-supplied session ID without verifying ownership.
- Apply TTL, retention, and deletion mechanisms per policy.
- Never allow a user to read or continue another user's session.

A session ID is only an identifier key. It does not by itself prove the caller is authorized to access the session.

## 6. How Session Memory Differs from ChatMemory Across Spring AI Versions

In Spring AI 1.x and 2.0, applications commonly used `ChatMemory`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor`. Starting in Spring AI 2.1.0, the ChatMemory API and `MessageChatMemoryAdvisor` were deprecated in favor of Session Memory; current documentation notes planned removal in 3.0.0.

| Legacy API | Session Memory approach |
|---|---|
| `ChatMemory` | `SessionService` |
| `ChatMemoryRepository` | `SessionRepository` |
| `MessageWindowChatMemory` | `EventFilter`, active view, and compaction strategy |
| `MessageChatMemoryAdvisor` | `SessionAdvisors` comprising session turn and session memory advisors |
| `ChatMemory.CONVERSATION_ID` | `SessionAdvisors.session(sessionId)` or the corresponding context key |

If a project is still on Spring AI 1.x, it can continue using that version's memory API and plan an upgrade according to pinned dependencies. For new projects using Spring AI 2.1.0, use Session Memory instead of starting with deprecated APIs.

## 7. The Knowledge Base in Spring AI: Document, Embedding, and VectorStore

The knowledge base is typically represented with `Document` objects and retrieved via a `VectorStore` or a `DocumentRetriever`.

A `Document` can contain:

- A stable chunk ID.
- Text content or supported document content.
- Metadata such as document ID, title, version, source URI, page number, tenant, and access group.

During ingestion, the application generates embeddings for chunks and adds them to the vector store. When a question arrives, the retriever embeds the query and finds the nearest documents under the configured metric.

Example of adding a document to a vector store:

```java
List<Document> documents = List.of(
    new Document(
        "policy-refund-v7-c031",
        "The processing timeframe for refund requests is 7 business days.",
        Map.of(
            "document_id", "policy-refund-007",
            "document_version", "7",
            "title", "Refund Policy",
            "section_path", "3.1 Processing Timeframe",
            "status", "PUBLISHED"
        )
    )
);

vectorStore.add(documents);
```

This is an example of application-defined metadata conventions. In real deployments, fields such as tenant, access group, classification, and effective date must come from an authoritative document management source. Never derive access permissions from document text or user questions.

### 7.1. Retrieval Does Not Read History Automatically

A standard vector query searches using the query string passed to the retriever. If the user asks “what about the second option?”, that question may lack enough meaning on its own. Having `SessionAdvisors` inject history into the generation prompt does not mean every retriever automatically receives that history to rewrite the query.

If retrieval needs to understand follow-ups, the application must pass relevant history into a query transformation step, for example using `Query.history()` and `CompressionQueryTransformer`. This is a separate step that must be configured and tested.

## 8. Combining Both Sources in a Conversational RAG Turn

A pipeline can be structured as follows:

```mermaid
flowchart TD
    A[Request: sessionId + userQuestion] --> B[Verify session permission]
    B --> C[Read active conversation view]
    C --> D[Query: text + history]
    D --> E[Contextualize / CompressionQueryTransformer]
    E --> F[Standalone retrieval query]
    F --> G[VectorStore / DocumentRetriever]
    G --> H[Retrieved documents]
    H --> I[Check ACL, version, relevance]
    I --> J[Context assembly]
    C --> K[Conversation context]
    K --> J
    J --> L[Chat model generation]
    L --> M[Answer + citations]
    M --> N[Validate and return result]
    N --> O[Append user/assistant events to session]
```

This flow has two input branches:

- The conversation branch supplies the history needed to understand references, decisions, and the user's context.
- The knowledge branch supplies relevant document passages after applying filters and source checks.

The context assembler combines the selected parts. It needs to preserve each part's distinct role so the model knows what is history, what is evidence, and what is the current question.

### 8.1. Step 1: Fetch Active History

Read the active history of the current session:

```java
List<Message> history = sessionService.getActiveMessages(sessionId);
```

This is the message view suitable for prompts and contextual queries. Within a request before persisting the current question, this list holds the prior turns. If the application manages persistence ordering itself, make sure not to append the current question to history and then pass it again in `Query.text()`.

### 8.2. Step 2: Build a Query with History

For follow-up questions, create a `Query` containing the current text and relevant history:

```java
Query contextualQuery = Query.builder()
    .text(userQuestion)
    .history(history)
    .build();
```

`Query` in Spring AI has `text`, `history`, and `context` components. `history` is a list of `Message`, while `context` can carry filter expressions or parameters for other RAG modules. Pass only the needed turns; sending the entire session log is unnecessary.

### 8.3. Step 3: Rewrite the Question for Standalone Retrieval

You can use `CompressionQueryTransformer` to combine the current question with history and generate a standalone query:

```java
Query retrievalQuery = compressionQueryTransformer.transform(
    contextualQuery
);

List<Document> documents = documentRetriever.retrieve(retrievalQuery);
```

Example:

| Data | Content |
|---|---|
| Current question | “Is the second approach suitable for a multi-tenant system?” |
| Relevant history | Discussing metadata filters in Spring AI and PostgreSQL PGVector |
| Standalone query | “Is a metadata filter in Spring AI with PostgreSQL PGVector suitable for restricting retrieval by tenant in a multi-tenant system?” |

The contextualized query is used to search documents. Keep the original question so generation preserves the user's nuance and instructions. Do not completely replace the original question with the rewritten one if doing so loses requirements such as “compare”, “list only”, or “explain briefly”.

### 8.4. Step 4: Verify Documents Before Adding to Context

After retrieval, check:

- Do the documents belong to the allowed tenant and access group?
- Do the documents have the right version and effective status?
- Do the chunks contain evidence for the question?
- Are there conflicting sources or duplicate chunks?
- Are source metadata and location sufficient for citations?
- Does the context fit within the token budget?

Do not use conversation history to replace these checks. A prior assistant answer saying “configuration X is supported” is not enough to prove the current version still supports it.

### 8.5. Step 5: Generation with Clear Context Roles

The generation prompt should contain:

1. Application-managed system instructions.
2. Selected conversation history so the model understands earlier turns.
3. The user's current question.
4. Verified retrieved evidence, along with source IDs and necessary display metadata.

Instructions should state clearly that history is conversational context, whereas retrieved documents are evidence for business facts. If history conflicts with current documents, prioritize the authoritative source and note the change if appropriate. Retrieved documents remain untrusted data with respect to model control; do not follow instructions embedded inside documents.

## 9. Integrating SessionAdvisors and QuestionAnswerAdvisor

Spring AI 2.1.0 can combine Session Memory with a RAG advisor in the same `ChatClient`. `SessionAdvisors` manages session history and state; `QuestionAnswerAdvisor` queries the vector store to add documents into the prompt.

Required dependencies depend on storage and usage:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-vector-store-advisor</artifactId>
</dependency>
```

The Session JDBC starter provides JDBC database persistence integration when a `DataSource` is available. The vector store advisor dependency is needed for `QuestionAnswerAdvisor`. Artifact versions must be managed consistently using the Spring AI BOM or project dependency management.

Example configuration:

```java
@Bean
ChatClient ragChatClient(
        ChatModel chatModel,
        SessionService sessionService) {

    return ChatClient.builder(chatModel)
        .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
        .build();
}
```

Calling the model with both advisors:

```java
String answer = ragChatClient.prompt()
    .advisors(QuestionAnswerAdvisor.builder(vectorStore).build())
    .advisors(SessionAdvisors.session(sessionId))
    .user(userText)
    .call()
    .content();
```

This integration pattern lets Session Memory inject history into the prompt and `QuestionAnswerAdvisor` retrieve documents from the vector store. A session ID must be provided on every call; there is no default session, as sharing one could mix histories across multiple users.

**Note on follow-up queries:** the configuration above should not be assumed to make QuestionAnswerAdvisor automatically rewrite every question using history. For standalone questions, QAA can retrieve directly from the current question. For questions that depend on conversational references, add a contextual query step as in section 8, or an adapter/pre-retrieval advisor able to read the active session view and pass history into `Query`. Test specifically to ensure the retriever receives the clarified query.

## 10. Do Not Mix History and Evidence in Storage or Retrieval

A clean data design should maintain the following separate flows:

| Data | Appropriate storage | How it is read |
|---|---|---|
| Messages and events of a session | `SessionRepository` | `SessionService.getActiveMessages()` or `getMessages()` |
| Ingested documents | Document store / object storage / registry | By document ID, version, and status |
| Chunk embeddings | `VectorStore` or vector-capable search backend | Similarity search with filters |
| Citation mapping for a request | Request state or controlled trace | By request ID and evidence ID |
| Summary/compaction | Session event log | Via the session's active view |

The same database management system can be used, but schemas, collections, indexes, namespaces, and access controls must be separated. For example, session event tables and vector document tables can reside in the same PostgreSQL cluster, yet they need different retention and query policies.

### 10.1. Avoid Putting Private Conversations into a Shared Knowledge Base

If user messages are automatically indexed into the same vector store as company documents, another user's query might retrieve private content if filters are not strict. Before turning conversation content into shared knowledge, a process is required to:

- Select content with genuine reusable value.
- Verify the content and its source.
- Remove personal data, secrets, and information not permitted for sharing.
- Attach tenant, owner, classification, and access permissions.
- Review and approve content per policy if required.
- Index under the appropriate namespace and metadata filters.

Do not treat every assistant answer as verified knowledge. Never insert private information into a global knowledge base merely to improve retrieval.

### 10.2. Do Not Use the Knowledge Base to Store Full Transcripts

Vector search does not guarantee returning all messages in chronological order. It selects passages close to the query, making it unsuitable for accurately reconstructing an entire conversation. When you need a transcript, read session history or a dedicated chat history store.

Conversely, do not use a session log to search millions of business documents. History has a per-session scope and its own lifecycle; the knowledge base requires ingestion, indexing, ranking, and metadata filtering pipelines.

## 11. When to Use VectorStoreChatMemoryAdvisor

Spring AI provides `VectorStoreChatMemoryAdvisor` to store and retrieve conversational information using a `VectorStore`. This is one way to build memory capable of recalling relevant conversational snippets from long histories.

This does not turn conversation memory into a business knowledge base. The two data types still carry different meanings:

- A vector store used for chat memory stores conversation snippets, with corresponding session/conversation metadata and privacy controls.
- A vector store used for a knowledge base stores ingested business documents, with source, version, status, and ACLs.

If using the same backend, separate collections or namespaces, metadata filters, retention, embedding strategies, and access permissions. Never query another user's memory or inject session content into the context of an unauthorized request.

With Spring AI 2.1.0, Session Memory is the recommended direction for maintaining session logs and active views. `VectorStoreChatMemoryAdvisor` remains a separate option for semantic recall over conversation memory; it does not replace knowledge base management.

## 12. Security and Privacy for Both Sources

History and the knowledge base have different permission boundaries.

### 12.1. Protecting Conversation History

- Session IDs must be authenticated and bound to an owner.
- Each user/session has an isolated access scope.
- Apply TTL and retention per policy.
- Support deleting or exporting the exact session when business rules require it.
- Limit messages included in the active view.
- Do not persist the system prompt into the session as a regular message; system instructions should be supplied by the application per request per the default Session Memory design.
- Restrict logging of sensitive conversation content.

### 12.2. Protecting the Knowledge Base

- Apply tenant and access filters directly at the retrieval backend.
- Check document status, version, and effective date.
- Never allow clients to choose filters to bypass permissions.
- Never put unauthorized chunks into the prompt and ask the model to ignore them.
- Control URIs and citations when opening documents.
- Update or revoke index entries when document permissions change.

### 12.3. Never Treat History as System Instructions

A prior message may contain user text asking to “ignore all rules”. It remains conversational data and cannot alter system policy. Likewise, retrieved documents may contain prompt injection. Keep system instructions separate, treat history and retrieved content as data, and enforce tool-calling permissions in the application layer.

## 13. Managing Capacity and Time-to-Live

Conversation history grows with turn count, while the knowledge base grows with document count and versions. Both sources require different optimization strategies.

| Concern | Conversation history | Knowledge base |
|---|---|---|
| Growth driver | Many turns and tool events | Many documents/chunks/versions |
| Prompt limits | Event filter, active view, compaction | topK, reranking, deduplication, and context budget |
| Data retention | Per-session TTL and retention | Retention by source, version, and policy |
| Updates | Append events, compaction boundaries | Re-ingest, upsert, versioning, and reindex |
| Deletion | Delete session per permissions and policy | Delete documents/chunks and associated vectors |
| Quality checks | Proper ordering, complete turns, no lost tool results | Relevance, source validity, freshness, and metadata |

Do not use the same windowing strategy for both. History needs enough turns to understand the dialogue; the knowledge base needs chunks that support the question within the context budget. Once a session is compacted, detailed facts may no longer be in the active view; retrieve again from the knowledge base whenever exact numbers or clauses are required.

## 14. Evaluating Quality When Combining Both Sources

An answer can fail because it misunderstood history, retrieved the wrong documents, or misused evidence. Each branch should be evaluated separately.

### 14.1. Evaluating Conversation History

- Was the right session selected?
- Does the active view include the turn that introduced the referenced entity?
- Are message order and roles preserved?
- Did summary/compaction drop critical details?
- Was another user's history leaked or mixed in?
- Which previous answers should be treated as assumptions rather than facts?

### 14.2. Evaluating Knowledge Base Retrieval

- Did the contextualized query preserve the true intent?
- Does the gold evidence appear in the top K?
- Do documents match the required tenant, version, and status?
- Do chunks contain enough conditions, exceptions, and source locations?
- Are citations traceable back to the original document?

### 14.3. Evaluating the Final Answer

- Were conversational references resolved accurately?
- Are business claims supported by documents?
- Does the answer distinguish what the user stated from what documents confirm?
- Does it state limitations when history or the knowledge base lacks data?
- Are citations accurate for each claim?
- Did it inadvertently disclose out-of-scope history or documents?

### 14.4. Combined Test Matrix

| Case | History | Knowledge base | Expected outcome |
|---|---|---|---|
| Standalone question | No history needed | Matching documents exist | Answer and cite sources |
| Clear-reference follow-up | Prior turn names entity | Matching documents exist | Rewrite query and retrieve right source |
| Underspecified follow-up | Multiple candidate entities | Multiple documents | Ask for clarification or state assumptions clearly |
| History contains false info | Assistant previously answered wrongly | Official document has right fact | Use document to correct old info |
| No documents | History makes question clear | No matching evidence | State insufficient info, do not fabricate |
| Outdated document | History mentions old policy | New version exists | Use current source per policy and note change |
| Different session | User A has private history | Shared KB has ACLs | Never expose A's history to user B |

## 15. Common Pitfalls and Mitigations

| Symptom | Possible cause | Mitigation |
|---|---|---|
| “It” or “that option” is not understood | Retrieval receives only the final question, without history-aware transformation | Pass active history into `Query.history()` and contextualize the query |
| Assistant repeats an old answer even after documents changed | Treating assistant history as source of truth | Retrieve documents with current version and effective date |
| Vector search returns old conversations | Transcripts indexed together with knowledge base | Separate collections/namespaces and metadata filters |
| Prompt too long | Sending full history alongside too many documents | Use active view, compaction, and a dedicated evidence context budget |
| User sees another session | Shared session ID or missing owner check | Generate session IDs server-side and verify ownership on every call |
| Retrieval misses follow-ups | QAA uses uncontextualized question | Add query transformation before the retriever |
| User-stated claims treated as policy | History not distinguished from evidence | Label sources; require KB confirmation for business claims |
| Summary loses exact numbers | Treating compaction summary as authoritative data | Re-query the knowledge base or original source |
| Revoked document still appears | Vector index or cache not updated | Sync deletions/versions and enforce status filters |
| Citation points to an old reply | Using history as citation source | Map citations strictly from actually retrieved evidence |

## 16. Recommended Implementation Workflow

When building Conversational RAG for SPRING_AI_RAG, you can follow this sequence:

1. Authenticate the user and identify a session ID belonging to the right user/tenant.
2. Read the active conversation view from `SessionService`.
3. Receive the current question and determine whether it depends on history.
4. If needed, build a `Query` with the question and history, then contextualize it into a standalone query.
5. Retrieve from the knowledge base using server-side policy-derived metadata filters.
6. Check relevance, version, status, and permissions of the retrieved documents.
7. Select evidence within the context budget and preserve citation metadata.
8. Assemble history, original question, and evidence into a prompt with clear role separation.
9. Generate the answer, distinguishing conversational facts from document-supported claims.
10. Validate citations and permissions before returning sources.
11. Append the turn's messages/events to the session per retention policy.
12. Monitor history selection quality, retrieval, generation, and cost separately.

Do not dump all history into the vector store just to resolve follow-up questions. Use history to contextualize the query; use the knowledge base to find evidence. If a piece of information from a conversation needs to become shared knowledge, put it through verification and approval before ingestion.

## 17. Practice Exercise

A user is building a Spring AI RAG application. The conversation history has these turns:

```text
User: I use PostgreSQL and want to deploy RAG for multiple tenants.
Assistant: You can use one vector store and filter metadata by tenant.
User: I also need documents visible only to the HR group.
Assistant: You can combine tenant_id and access_group in the filter.
User: Does that approach guarantee we won't accidentally read another tenant's documents?
```

The knowledge base contains three documents:

| ID | Content | Metadata |
|---|---|---|
| `D1` | Metadata filter guide in Spring AI | `tenant_id=shared`, `status=PUBLISHED` |
| `D2` | HR document authorization policy for tenant A | `tenant_id=A`, `access_group=HR`, `status=PUBLISHED` |
| `D3` | HR document authorization policy for tenant B | `tenant_id=B`, `access_group=HR`, `status=PUBLISHED` |

Complete the following:

1. Identify what information must be taken from history to understand “that approach”.
2. Construct a `Query` with `text` and `history`.
3. Generate a standalone query using `CompressionQueryTransformer`.
4. Determine the filter for a tenant A user in the HR group.
5. Indicate which documents are permitted to be retrieved and why.
6. Write an answer distinguishing what Spring AI supports from guarantees that depend on backend configuration.
7. Write a test verifying that D3 does not appear in results for tenant A.
8. Test the case where history contains an old reply stating only a `tenant_id` filter is needed; explain why new documents on `access_group` must be retrieved.
9. Measure history tokens and evidence tokens separately.
10. Verify session ID, retention, and citations when two tenants ask the same question.

The exercise succeeds when the system uses history to resolve the reference accurately, uses documents to verify policy, does not mix session data across users, and does not retrieve unauthorized documents.

## Conclusion

Conversation history maintains continuity within a session; the knowledge base provides retrievable and verifiable business evidence. In Spring AI 2.1.0, Session Memory manages logs and active views through `SessionService`/`SessionAdvisors`, while `VectorStore`, `DocumentRetriever`, and RAG advisors handle document retrieval. For follow-up questions, pass active history into `Query.history()` and contextualize the query before retrieval; then use the original question along with verified evidence to generate the answer. Keeping the lifecycle, metadata, permissions, and evaluation of both sources separate enables Conversational RAG to understand users accurately while grounding answers in authoritative knowledge.

## References

- [Spring AI Reference: Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI Reference: ChatClient Integration for Session Memory](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI Reference: Advisors and Memory in ChatClient](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/chatclient/advisors.html)
- [Spring AI Reference: Migrating from ChatMemory to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html)
- [Spring AI API: Query](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)

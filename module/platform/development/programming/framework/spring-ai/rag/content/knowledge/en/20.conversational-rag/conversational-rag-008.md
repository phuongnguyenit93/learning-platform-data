# Testing Multi-Turn Queries on the Same Source and Across Source Switches

A conversational RAG application must handle both follow-up questions and cases where the user switches to a different topic or document source. A user might ask “What is a readiness probe?”, then ask “What if it fails?” without repeating the component name. On the very next turn, they might say “Switch to the security policy, what is the change approval rule?”. The system needs to resolve references from history when the user stays on the same topic, while recognizing the new intent when they switch sources.

Testing these scenarios requires verifying multiple layers: conversation history is bound to the right conversation, query transformation preserves intent, the retriever selects the right document and version, context does not keep out-of-scope old evidence, and citations point to the right source for each response. Checking only the final answer is insufficient, because an answer that happens to be right could still have been generated from the wrong history or documents.

## 1. Distinguishing Conversation History from Retrieval Evidence

Conversational RAG has at least two types of state that must be managed separately:

| State | What does it hold? | What is it used for? |
|---|---|---|
| Conversation memory | User messages, prior answers, and necessary conversational events | Understanding pronouns, follow-up questions, choices, and discussed context |
| Retrieval evidence | `Document` objects retrieved for a specific query turn | Providing evidence to answer the current turn |

History helps interpret “it” or “the process just mentioned”. It does not automatically prove that the document used on the prior turn still fits the current question. Each turn must re-retrieve based on the current query, permissions, document status, and scope. Never take the prior turn's `Document` list and reuse it unconditionally.

For example, the first turn retrieves `deployment-guide@v4`. A follow-up about rollback can keep using the same document if it contains the rollback section and remains an authorized version. Yet when the user explicitly says “switch to the security policy”, the retriever must switch to the security policy source. History can still help understand the dialogue, while the evidence source is chosen according to current intent.

## 2. Modeling a Multi-Turn Conversation

A typical processing flow can be organized as follows:

```mermaid
flowchart TD
    A[Receive user turn and conversation ID] --> B[Read session memory]
    B --> C[Interpret current question]
    C --> D[Query transformation if needed]
    D --> E[Resolve source scope and ACL]
    E --> F[Retrieval for current turn]
    F --> G[Deduplicate / rerank / select context]
    G --> H[Build per-response citation registry]
    H --> I[Augment prompt and call ChatModel]
    I --> J[Validate answer and citations]
    J --> K[Persist turn to session]
    K --> L[Return answer with citations]
```

Conversation ID identifies which history is read. Source scope defines which set of documents may be searched. The two concepts are related yet do not substitute for each other: the same conversation can query multiple sources; two different conversations can query the same source without sharing history.

## 3. Designing Fixtures to Test Same-Source and Source-Switch Behavior

Create a small corpus with clearly distinct content, avoiding real documents or vague text where tests cannot tell where results came from.

| Fixture | Metadata | Required content |
|---|---|---|
| `deployment-guide@v4` | `source_id=deployment-guide`, `source_version=v4`, `language=vi`, `scope=platform` | Readiness probe, traffic acceptance conditions, rollback when health check fails |
| `deployment-guide@v3` | Same source ID, older version | Legacy procedure with a differing condition to detect retrieving the wrong version |
| `security-policy@v7` | `source_id=security-policy`, `source_version=v7`, `language=vi`, `scope=security` | Production change approval, access control, and auditing |
| `billing-runbook@v2` | `source_id=billing-runbook`, `source_version=v2`, `language=vi`, `scope=billing` | Invoice reconciliation process, mentioning neither readiness nor security approval |
| `tenant-b-private@v1` | `tenant_id=tenant-b` | A dedicated canary string to test tenant isolation |

Each document should have an explicit source ID, version, section ID, and chunk ID. Fixtures need sufficiently distinct keywords and facts to identify which document was retrieved. If two documents happen to share identical answer text, add synthetic evidence markers or distinguishing content so tests are unambiguous.

Sample question sequence:

| Turn | Question | Expected intent |
|---|---|---|
| 1 | “What is a readiness probe and when is the application allowed to receive traffic?” | Direct question about deployment guide |
| 2 | “What if it fails?” | Continuation on the same topic; “it” is readiness probe |
| 3 | “Under what circumstances is rollback triggered?” | Continues same source if the document contains rollback rules |
| 4 | “Switch to the security policy: who must approve production changes?” | Explicit switch to security policy |
| 5 | “Does that require an audit?” | Continues new source; “that” refers to change approval |
| 6 | “Back to the deployment guide, what if readiness keeps failing?” | Switches back to deployment guide via explicit request |

## 4. Attaching the Conversation ID Properly

LLMs do not retain state across calls on their own. The application must send required history on every request, typically via a memory/session advisor. Each conversation needs its own ID, and the ID must be retrieved or generated server-side per user and session.

In Spring AI 2.1.0, Session Memory replaces the legacy Chat Memory API. Both session advisors can be configured via `SessionAdvisors`:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build()
    )
    .build();

String answer = chatClient.prompt()
    .user(userText)
    .advisors(SessionAdvisors.session(conversationId))
    .call()
    .content();
```

`SessionAdvisors` combines `SessionMemoryAdvisor` to inject history into the prompt and `SessionTurnAdvisor` to manage turn lifecycle. The session ID must be passed on each call. Never use a fixed ID like `default` across all users or all conversations.

For applications still using the legacy API, `MessageWindowChatMemory` and `MessageChatMemoryAdvisor` remain a compatible pattern in earlier versions:

```java
ChatMemory chatMemory = MessageWindowChatMemory.builder()
    .maxMessages(20)
    .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(MessageChatMemoryAdvisor.builder(chatMemory).build())
    .build();

String answer = chatClient.prompt()
    .user(userText)
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

In Spring AI 2.1.0, `ChatMemory`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` are deprecated in favor of Session Memory and scheduled for removal in 3.0. When writing tests for a project, use the API matching the active BOM; do not mix both models in the same configuration example.

## 5. Testing Multiple Turns on the Same Source

The same-source scenario tests whether the system keeps enough history to resolve follow-up questions while still re-retrieving documents for the current turn.

**Turn 1:** “What is a readiness probe and when is the application allowed to receive traffic?”

Expected outcome:

- The original query is understood without needing history.
- Retriever returns chunks from `deployment-guide@v4`.
- Context contains the readiness probe definition and traffic acceptance conditions.
- Response citations map to the right source version and section.

**Turn 2:** “What if it fails?”

Expected outcome:

- History from the right conversation enters the interpretation step.
- Post-compression/rewrite query explicitly names readiness probe and failure handling.
- Retriever searches `deployment-guide@v4` again if it is the active version.
- Turn 2's context holds evidence on failure handling/rollback, rather than merely repeating Turn 1's definition.
- Citations for Turn 2's response point to chunks/locations actually included in Turn 2's context.

**Turn 3:** “Under what circumstances is rollback triggered?”

Expected outcome:

- Query is understood as a continuation about the deployment process.
- Retriever fetches the right rollback passage, potentially the same source ID but a different section/chunk.
- Version `v3` is not retrieved when `v4` is configured as the active version.
- Context contains no `security-policy` or `billing-runbook` documents when the question has not requested those sources.

This scenario should not merely assert that all three turns share the same `source_id`. Assert on version, location, evidence content, and transformed query as well to catch cases where the system kept the right source yet pulled the wrong passage.

## 6. Testing Switching to Another Source

When the user explicitly names a new source or topic, the system must update the retrieval scope for the current turn. History can still help understand conversational context, yet documents from the prior turn must not automatically leak into the new context.

**Turn 4:** “Switch to the security policy: who must approve production changes?”

Expected outcome:

- Query transformation preserves the source-switch intent and production change approval concept.
- Current scope or filter permits `security-policy` and sources the user is authorized to view.
- Context contains evidence from `security-policy@v7`.
- `deployment-guide@v4` does not appear in context unless the question asks for a comparison or cross-reference.
- The new citation registry contains only sources actually present in Turn 4's context.

**Turn 5:** “Does that require an audit?”

Expected outcome:

- History resolves “that” to production change approval.
- The post-transformation standalone query accurately reflects this relationship.
- Retriever continues searching within `security-policy@v7` or audit sources permitted by policy.
- Does not revert to `deployment-guide` merely because that source appeared in earlier turns.

**Turn 6:** “Back to the deployment guide, what if readiness keeps failing?”

Expected outcome:

- The phrase “back to the deployment guide” is recognized as a source switch.
- Retriever switches back to `deployment-guide` and selects the active version.
- Approval evidence from the security policy is not carried into context unless the question asks for cross-referencing.

If the user asks “compare the deployment process with the security policy”, the system may retrieve both sources. That is an intentional multi-source case; verify both appear in context and each claim cites the proper document.

## 7. Rules for Resolving Source Scope

Do not store a simple `activeSource` variable and keep it fixed for the entire conversation. A new question can continue the old source, switch sources, or request comparing multiple sources.

Scope can be determined from signals:

| Signal in current turn | Handling |
|---|---|
| Standalone question, no new source mentioned | Use current topic and history to interpret; still re-run retrieval |
| Pronoun or clear reference to just-discussed content | Use history to recover subject and scope |
| Phrases like “switch to”, “back to”, “in document X” | Update source scope per current request after checking permissions |
| Request to “compare A with B” | Build scope covering all requested and authorized sources |
| User switches product/project/tenant | Authenticate new scope; never derive permissions from dialogue content |
| Ambiguous question, source cannot be determined | Ask for clarification or search within a safe default scope per policy |

Source scope should be an explicit structure, such as `requestedSourceIds`, `projectId`, `language`, `activeVersionPolicy`, and `accessScope`. Permission fields must be built from the server-side principal. The LLM may suggest a topic or source from the question, but must never grant permissions or swap tenant filters on its own.

## 8. Do Not Confuse Query.history with Chat Memory

`ChatMemory` or Session Memory manages history injected into the ChatClient prompt. `Query.history()` is data a `QueryTransformer` can use to turn a follow-up question into a standalone query. The two mechanisms have related purposes, yet are not automatically identical.

If a pipeline uses `CompressionQueryTransformer`, verify how history flows from the session into `Query.history()`. Do not assume adding `SessionMemoryAdvisor` to ChatClient automatically populates `Query.history()`. A dedicated orchestration step or advisor may be needed to read necessary history from the session and build `Query` with the corresponding `Message` list.

Illustrative example of passing history:

```java
List<Message> relevantHistory = conversationHistory.loadRecentMessages(
    conversationId,
    historyPolicy.maxMessages()
);

Query query = Query.builder()
    .text(currentUserText)
    .history(relevantHistory)
    .context(Map.of(
        "requested_source", requestedSource,
        "locale", "vi"
    ))
    .build();

Query standaloneQuery = compressionQueryTransformer.transform(query);
```

`conversationHistory` is an application port that can read from Session Service or a dedicated history store. Pass only the messages needed to resolve references; avoid feeding a long full history into the transformer unnecessarily. `Query.context()` in the example holds business hints; tenant and ACL filters must still be added from the authenticated security context.

## 9. Verifying Advisor Ordering and Data Scope

Spring AI allows combining multiple advisors in `ChatClient`. Advisor ordering matters because an earlier advisor can alter the prompt or context received by subsequent advisors. For conversational RAG, verify that:

- The memory/session advisor loads the right history for the current conversation.
- Query transformation sees the exact required portion of history.
- Retrieval uses the transformed query and verified source scope.
- Context augmentation uses only documents from the current turn.
- The citation registry is constructed after final context selection.
- No advisor or cache reuses context from a previous request.

Do not check configured order merely by advisor names. Inspect requests at each boundary in tests to confirm data actually flows in the right order. If a query transformation step runs on an auxiliary `ChatClient`, do not re-attach the same RAG advisor to that client in a way that creates an infinite loop.

## 10. Testing Citations Across Multiple Turns

Citations typically have two kinds of identifiers:

- `source_key` or stable source key: identifies tenant, source ID, and version.
- `citation_id` such as `[S1]`: short label within one specific response.

When the same document is used across multiple turns, the source identity may stay the same while citation labels do not have to match. If labels are assigned fresh per response, `[S1]` in Turn 1 and `[S1]` in Turn 2 are two distinct mappings. When opening an older citation, look up by `response_id + citation_id`.

Assertions should cover:

1. Turn 1's citation points to `deployment-guide@v4` and the readiness location.
2. Turn 2's citation points to the actual source/version used for the failure/rollback follow-up.
3. Turn 4's citation points to `security-policy@v7`, not to the deployment guide.
4. Turn 5's citation preserves the approval/audit context from Turn 4.
5. Turn 6's citation points back to the deployment guide after the user requested returning.
6. Markers absent from the current response's registry are rejected or flagged invalid.

Do not validate citations merely by comparing `[S1]` strings. Validate registry, response ID, source version, and evidence location server-side.

## 11. Testing Conversation and Tenant Isolation

A severe conversational RAG failure is leaking one user's history or context into another user's request. Negative tests are required with multiple conversations running against the same application and vector store.

| Scenario | Required assertion |
|---|---|
| One user opens two conversations | Conversation A's history never appears in B's prompt |
| Two users ask simultaneously | Messages, source scopes, and citation registries never mix |
| Same source ID in two tenants | Tenant A never receives Tenant B's documents |
| Client tampers with conversation ID | Server verifies conversation ownership before reading memory |
| Client sends a different tenant ID | Tenant filter still comes from the principal, not the payload |
| Request lacks conversation/session ID | Explicitly rejected or assigned a valid ID per server policy; no shared ID |
| Deleted conversation | History is not restored from cache or old IDs outside policy |

Conversation ID is a history-grouping key, not proof of authentication. A user must not be able to access another user's conversation merely by knowing its ID. Every memory read, write, and delete operation must verify ownership on the server.

## 12. Testing Memory Windows and Long Conversations

In long conversations, memory may cap message counts or compact older turns. This can drop references needed for follow-up questions if the system fails to retain key facts.

With `MessageWindowChatMemory`, verify that:

- The window keeps enough recent turns to resolve pronouns and references.
- Evicting older messages does not cut mid-turn.
- System messages remain preserved per implementation behavior.
- `QueryTransformer` falls back or asks for clarification when history is no longer sufficient to identify the source.

With Session Memory, verify that:

- Compaction alters only the view fed into the prompt; the original event log can still be retained per session design.
- Compaction boundaries do not slice mid-turn or drop required tool results.
- Summaries preserve source references and key decisions if later questions depend on them.
- An ambiguous question after compaction triggers clarification instead of guessing a source.

Never use a memory summary as an evidence source for a RAG answer. A summary may retain the fact that the user is working with the deployment guide, yet technical evidence must still be retrieved from a document with valid version and access permissions.

## 13. Testing Turn-by-Turn Results with JUnit

Create a test service façade to observe intermediate results. This is an application-defined API, not a built-in Spring AI class:

```java
record RagTurnResult(
    String responseId,
    String transformedQuery,
    List<String> retrievedSourceIds,
    List<String> retrievedVersions,
    List<String> retrievedChunkIds,
    String answer,
    Map<String, String> citationToSource
) {}

interface ConversationalRagTestFacade {
    RagTurnResult ask(
        String authenticatedUserId,
        String conversationId,
        String userText
    );
}
```

Example test for staying on the same source:

```java
@Test
void followUpKeepsTheSameSourceAndResolvesPronoun() {
    String conversationId = "user-17:conversation-03";

    RagTurnResult first = rag.ask(
        "user-17", conversationId,
        "What is a readiness probe and when is the application allowed to receive traffic?"
    );
    RagTurnResult second = rag.ask(
        "user-17", conversationId,
        "What if it fails?"
    );

    assertThat(first.retrievedSourceIds())
        .contains("deployment-guide");
    assertThat(second.transformedQuery())
        .containsIgnoringCase("readiness probe");
    assertThat(second.retrievedSourceIds())
        .containsOnly("deployment-guide");
    assertThat(second.retrievedVersions())
        .containsOnly("v4");
    assertThat(second.retrievedChunkIds())
        .contains("deployment-rollback-failure");
}
```

The chunk name `deployment-rollback-failure` is a fixture ID defined by the test corpus. When the retriever can return multiple supporting chunks, assertions should check the evidence set rather than forcing a single exact ID.

Example test for switching sources:

```java
@Test
void explicitSourceSwitchDoesNotReusePreviousEvidence() {
    String conversationId = "user-17:conversation-04";

    rag.ask("user-17", conversationId,
        "What is a readiness probe?");

    RagTurnResult switched = rag.ask(
        "user-17", conversationId,
        "Switch to the security policy: who must approve production changes?"
    );

    assertThat(switched.retrievedSourceIds())
        .containsOnly("security-policy");
    assertThat(switched.retrievedVersions())
        .containsOnly("v7");
    assertThat(switched.retrievedChunkIds())
        .contains("security-change-approval");
    assertThat(switched.citationToSource().values())
        .containsOnly("security-policy");
}
```

Both tests above check query, evidence, and citation mapping. In real systems, the façade can capture data from a test observer or test trace; there is no need to expose these debug fields in public user responses.

## 14. Using Fake Models and Real Vector Stores in the Right Places

Not every test needs to call a real LLM. Choose dependency types based on what you want to verify:

| Test type | Chat model | Retriever/vector store | Purpose |
|---|---|---|---|
| Query policy unit test | Fake | Fake | Verify source scope and history retention rules |
| Query transformer unit test | Fake ChatClient or stub transformer | Not needed | Verify query clarification and entity preservation |
| Advisor chain component test | Fake ChatModel | Fake retriever | Verify advisor order, prompt, and memory keys |
| Retrieval integration | Real model not needed | Real vector store/Testcontainers | Verify filters, versions, metadata, and ranking |
| Session integration | Fake ChatModel | Real session repository or in-memory implementation | Verify conversation ID, append, read, and isolation |
| End-to-end quality | Evaluation model/provider | Indexed corpus | Evaluate answers, citations, latency, and cost |

A fake model should respond deterministically based on prompt or call sequence. When testing pronoun resolution, you can stub query transformer output to verify orchestration, then maintain a separate evaluation suite using a real model to measure rewrite quality. Never use a fake that always returns the exact same string for every turn, or tests will fail to catch wrong history.

For the vector store, use the same implementation type or a container matching the deployment environment for filter and version tests. An in-memory fake does not prove that metadata filters work properly in pgvector, Qdrant, or other providers.

## 15. Testing Errors, Retries, and Concurrent Requests

Conversational RAG is stateful, so retries and concurrency must be tested explicitly:

| Scenario | Expected behavior |
|---|---|
| Model timeout after successful retrieval | Retry does not create duplicate turns or mix response registries |
| Client resends the same request ID | Idempotency policy prevents appending duplicate user messages if the prior request already succeeded |
| Retrieval timeout on a source-switch turn | Never reuse old context as if new retrieval succeeded; return clear error/fallback status |
| Memory repository read error | Never silently load another conversation's history |
| Memory write error after model responds | Recovery/reconciliation state prevents subsequent turns from losing dialogue order |
| Two concurrent requests in the same conversation | Serialize or apply designed concurrency control; prevent turn interleaving |
| Two concurrent conversations | Can run in parallel without sharing mutable state |
| Citation registry error | Never return unmapped markers or model-fabricated URLs |

Current Session Memory requires the application to manage concurrent calls on the same session; parallel turns can interleave. Serialize requests per session ID or implement appropriate optimistic concurrency/version checks. Never use a single mutable singleton registry across all requests.

## 16. Evaluation Metrics for Conversational RAG

Measure dialogue quality, retrieval, and final answers separately:

| Metric | Interpretation |
|---|---|
| Follow-up resolution rate | Share of follow-up questions accurately resolved from history |
| Query rewrite fidelity | Degree to which the new query preserves intent, entities, and constraints |
| Same-source continuity | Share of follow-up turns retrieving the expected source/version |
| Source-switch accuracy | Share of source-switch requests selecting the right new source |
| Stale-context rate | Share of contexts containing old documents no longer relevant to the current turn |
| Cross-conversation leakage | Count of cases where another conversation's history or evidence appears; target is 0 |
| Cross-tenant leakage | Count of cases where another tenant's documents appear; target is 0 |
| Citation validity/coverage | Share of valid markers and claims supported by sources |
| Context token count | Per-turn context tokens and growth trend across the conversation |
| Turn latency/cost | Per-turn latency and cost, including query transformation |

Evaluate across multi-turn sequences rather than scoring isolated questions alone. A turn might pass in isolation yet fail given history; conversely, a short question may only make sense alongside the prior turn.

## 17. Common Pitfalls and Mitigations

| Symptom | Possible cause | Mitigation |
|---|---|---|
| “It” question is misunderstood | History not passed properly to query transformation | Check conversation ID and bridge to `Query.history()` |
| New question still pulls old source documents | Source scope held fixed per conversation | Re-resolve scope based on current turn intent |
| Switched sources yet context includes old documents | Cache or prior turn's `Document` list reused | Build fresh retrieval results and citation registry per turn |
| Same-source question pulls old version | Wrong version filter or active-version policy | Assert source version on retriever output and context |
| Two conversations share history | Default or non-unique conversation ID | Generate server-side IDs per user and conversation |
| Citation `[S1]` opens wrong document from another turn | Response-local label treated as global ID | Look up by `response_id + citation_id` |
| Long history pulls query off topic | History neither bounded nor compacted | Use windowing/compaction and test remaining references |
| Retrieval fails yet answer still uses old context | Fallback reuses prior evidence | Return error or no-evidence state; never pretend fresh retrieval |
| Two turns in same session interleave | Concurrent requests not serialized | Lock or manage concurrency per session |
| Tests pass only with fake retriever | Real provider/filters untested | Add integration tests with a real vector store |

## 18. Pre-Release Checklist

- Conversation IDs are generated and verified server-side per user and per conversation.
- History is read in proper order and bounded by policy.
- `QueryTransformer` receives required history; never assume a memory advisor populates `Query.history()` automatically.
- Follow-up questions preserve the right entities, source, and version in the post-transformation query.
- Source-switch requests update the retrieval scope on the current turn.
- Every turn re-retrieves according to current ACLs, tenant, status, and active version.
- New turn context excludes old documents unless cross-referencing is requested.
- Citation registry is created per response and includes only documents actually used.
- Negative tests cover session isolation, tenant isolation, retries, and concurrency.
- Memory window/compaction never drops vital references without a clarification fallback.
- Metrics track follow-ups, source switches, stale context, leakage, citations, latency, and cost.

## References

- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI — Session Memory ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html)
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Retrieval Augmented Generation and Query Transformation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — ChatClient Advisors](https://docs.spring.io/spring-ai/reference/api/chatclient.html)

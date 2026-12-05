# Follow-up Questions and the Need to Resolve Pronouns or Ellipsis

In conversational RAG, users rarely repeat the full topic on every turn. After asking about the leave policy, they might follow up with “What about probationary employees?”, “When does that take effect?”, or “If it is overdue, who approves it?”. These questions are short and natural in conversation, yet on their own they usually lack enough information to retrieve documents.

The system needs to interpret the current question based on the relevant parts of the history, identify the entity to which a pronoun refers, and restore any omitted meaning. This step is commonly called contextualization or conversational query resolution. The result needs to be a self-contained query for finding evidence, while keeping the original question intact so generation still answers exactly what the user just asked.

In the **SPRING_AI_RAG** module, conversational RAG must combine two types of context: the exchange history helps understand intent, and the knowledge base provides authoritative evidence. Conversation history does not replace source documents, and query rewriting must not fabricate access permissions or assumptions that the user has not confirmed.

## 1. Why Are Follow-up Questions Hard to Retrieve?

Users tend to economize on words once a topic has been established. They use pronouns, demonstratives, elliptical questions, or a short phrase instead of a complete sentence.

Example:

~~~text
User: What is the maximum number of days per month allowed under the remote work policy?
Assistant: Full-time employees may work remotely up to 6 days per month with manager approval.
User: What about probationary employees?
~~~

The final question does not repeat “remote work policy”, “number of days per month”, or “allowed”. A human reader understands that the user wants to know the corresponding rule for probationary employees. A retriever that receives only the string “What about probationary employees?” may retrieve general HR documents instead of the remote work policy.

Another example:

~~~text
User: What is the refund process for a paid order?
Assistant: The customer submits a request, support reviews it, and accounting processes the refund.
User: How long does it take?
~~~

The question “How long does it take?” does not specify which duration: request review time, accounting processing time, or total refund time. If the previous answer stated a specific timeframe clearly, the reference may be clear. If not, the system should not pick one interpretation on its own.

The core problem is that the current query contains less information than the intent the user wants to convey. The system must recover the omitted information from reliable context while recognizing when the context is insufficient to conclude.

## 2. Distinguishing Pronouns, References, and Ellipsis

Common linguistic phenomena can be grouped into several categories:

| Phenomenon | Signal | Example |
|---|---|---|
| Personal or possessive pronouns | I, they, their, that person | “Does it apply to them?” |
| Demonstratives | This, that, that case | “Does that have exceptions?” |
| Noun references | Referring back to an entity with a short name | “What about this policy?” |
| Topic ellipsis | Stating only an attribute or a short question | “What about the deadline?” |
| Action ellipsis | Omitting a verb that appeared earlier | “What about the final approval step?” |
| Elliptical comparison | Naming only the second entity | “What about seasonal workers?” |
| Multi-turn reference | Referring to an entity mentioned several turns ago | “So what about the first case?” |

**Coreference resolution** is identifying different expressions that refer to the same entity. For example, “this policy”, “the above rule”, and “it” may all refer to the same document.

**Ellipsis resolution** is recovering omitted elements based on conversational structure. For example, after asking “What is a department head's approval limit?”, the user asks “What about a director?”. The omitted meaning may be “What is a director's approval limit?”.

These two tasks are related but not identical. A system may correctly identify which document a pronoun refers to yet still not know which attribute the user is asking about. Conversely, it may recognize a comparative structure without knowing which policy the previous entity belonged to.

## 3. Conversational RAG Architecture

A conversational RAG pipeline typically needs a contextualization step before retrieval. This step uses the current question and the relevant history to produce a standalone query.

~~~text
Current request
      |
      v
Authenticate user and conversation
      |
      v
Fetch authorized conversation history
      |
      v
Select relevant turns
      |
      v
Resolve pronouns / ellipsis
      |
      v
Contextualized query
      |
      v
Apply tenant and ACL filters
      |
      v
Retrieval from knowledge base
      |
      v
Rerank / select evidence
      |
      v
Generation with current question
and authorized evidence
      |
      v
Verify answer and citations
      |
      v
Persist turn according to policy
~~~

Three pieces of data should be kept separate:

- **Original question:** exactly what the user just sent.
- **Contextualized query:** the complete query generated for document lookup.
- **Conversation history:** prior turns selected as context.

The contextualized query supports retrieval. The original question still needs to be passed into the generation step so the model understands the current focus, nuance, and new constraints. If only the rewritten query is passed to generation, the system may miss part of the user's intent or how they scoped the question.

## 4. Separating Conversation History from the Knowledge Base

Conversation history and the knowledge base serve different roles.

| Source | What it is used for | Is it business evidence? |
|---|---|---|
| Current question | Determine the request in this turn | Indicates user need, not policy evidence |
| Conversation history | Resolve pronouns, references, and ellipsis | Usually not; only reflects what was discussed |
| Conversation summary | Preserve topics and key entities across many turns | Does not automatically become an authoritative source |
| RAG document store | Provide rules, guidelines, and evidence | Yes, depending on document status and authority |
| Metadata and security context | Determine tenant, roles, permissions, and scope | The authoritative source for access decisions |

For example, in a previous turn the assistant might have mistakenly answered that probationary employees get 12 leave days. When the user asks “What about the registration deadline?”, the system can use the history to understand they are asking about leave, but it must not treat the figure of 12 days in the old answer as verified policy.

History helps determine what the user is talking about. The knowledge base is where policy content is verified. If the history contains an unverified conclusion, treat it as conversational context that needs verification, not as an established fact.

## 5. Selecting the Right History for Resolution

Passing the entire conversation into every contextualization call can waste tokens and cause the model to confuse old topics with the current question. Only the relevant portion of history should be selected.

Useful signals include:

- The most recent turns in the same conversation.
- The active topic and the most recently mentioned entities.
- Earlier questions with a similar structure or with an attribute being compared.
- Earlier answers that mention conditions the new question continues from.
- A generated and controlled conversation summary.
- Explicit topic-shift signals such as “switching to another issue” or “different question”.

Example:

~~~text
Turn 1: Asks about the leave policy.
Turn 2: Asks how many leave days full-time employees get.
Turn 3: Asks about the request submission process.
Turn 4: Asks how to work remotely.
Turn 5: “What about probationary employees?”
~~~

The final question likely relates to remote work from turn 4, even though the leave policy was discussed more extensively earlier. Simply picking the most frequent topic in the history can lead to incorrect resolution. Recency, question structure, and active entities must be weighed together.

A simple approach is to take a window of the last few turns and let the contextualizer select relevant information. For long conversations, a recent window can be combined with a summary containing topics, entities, and confirmed decisions. The summary should distinguish what the user stated, what the assistant inferred, and what has been verified by RAG sources.

## 6. Follow-up Question Resolution Workflow

Contextualization can follow these steps:

1. Read the current question and determine whether it depends on prior context.
2. Detect pronouns, demonstrative phrases, omitted elements, or comparative structures.
3. Identify candidate antecedent entities and topics in the history.
4. Check whether there is a single well-grounded interpretation.
5. Form a standalone question by filling in the confirmed elements.
6. Preserve the original question, conditions, negations, numbers, and scope.
7. Record the confidence level or clarification-needed status.
8. Send the contextualized query to the retriever only when it meets the criteria.

Example:

~~~text
History:
User: What is a department head's expense approval limit?
Assistant: The policy sets the limit at 50 million VND per transaction.

Current question:
What about a director?

Contextualized query:
What is a director's expense approval limit per transaction?
~~~

Here, the topic “expense approval limit” and the attribute “per transaction” come from the previous question. The subject “a director” comes from the current question. The system must not fill in a number for a director; the number must be retrieved from the documents.

## 7. Examples of Resolving Pronouns and Ellipsis

### Demonstrative Pronouns

~~~text
User: How is the customer data deletion process carried out?
Assistant: The request is verified, approved, and routed to the data administration team.
User: Is that logged?
~~~

A contextualized query could be:

~~~text
Are the verification, approval, and routing steps of the customer data deletion
request recorded in the audit log?
~~~

The pronoun “that” refers to the process just described. However, the question asks about the audit log, not for the model to repeat the process.

### Entity Comparison

~~~text
User: How many days maximum can full-time employees work remotely?
Assistant: Current policy allows up to 6 days per month.
User: What about probationary employees?
~~~

Contextualized query:

~~~text
How many days per month maximum does the remote work policy allow
probationary employees to work remotely?
~~~

The recovered parts are the topic, action, and attribute to look up. It must not be inferred that probationary employees have the same allowance as full-time employees.

### Attribute Ellipsis

~~~text
User: How long are complaint records retained?
Assistant: The document specifies that records are retained for at least 3 years.
User: What about processing logs?
~~~

Contextualized query:

~~~text
How long are complaint record processing logs retained?
~~~

The system needs to keep the target “processing logs” from the new question and the topic “complaint records” from the history. It must not use the 3-year retention period for records to answer the retention period for logs.

### Pronouns with Multiple Antecedents

~~~text
User: I want to compare the leave policy and the remote work policy.
Assistant: The leave policy provides 12 days/year. The remote work policy limits remote work to 6 days/month.
User: Does that apply to probationary employees?
~~~

“That” could refer to either the leave policy or the remote work policy. Because both entities were just mentioned and the answers differ, the system should ask the user which policy they mean, or explicitly present both possibilities if helpful.

## 8. When Should the System Not Auto-Resolve?

Not every short question can be reconstructed reliably. If there are multiple plausible antecedents or missing information that would change the answer, the contextualizer should not guess.

Cases requiring clarification:

- Two or more documents/policies were just mentioned.
- A pronoun could refer to different people, documents, or workflows.
- The question could continue either of two closely related topics.
- An attribute is omitted, yet multiple attributes could plausibly be asked about.
- The answer depends on tenant, role, group, or contract type not yet specified in the conversation.
- The history contains unverified conclusions or two prior turns contradict each other.
- The user signals a topic shift, yet the new question still contains an old pronoun.

Example:

~~~text
User: Please explain the procurement approval process and the invoice
payment process.
Assistant: [Explains both processes.]
User: Who is responsible for the final step?
~~~

The final step of the procurement process may be approved by a manager, whereas the final payment step may be executed by accounting. If there is no cue selecting one process, ask “Are you asking about the final step of the procurement process or the invoice payment process?”.

Producing a grammatically complete sentence should not be treated as proof that the sentence matches the user's intent. When grounding is insufficient, keeping the question as-is and asking for clarification is safer than retrieving on the wrong topic.

## 9. Preserving Intent and Constraints During Contextualization

A new question may add, narrow, or change conditions compared to the previous question. The contextualizer needs to recognize what continues to be inherited and what has been replaced.

Example:

~~~text
Previous turn:
What is the maximum number of remote work days for full-time employees
in Vietnam?

Current turn:
What about the Singapore branch?
~~~

The new query must replace the geographic scope with Singapore while keeping the topic and the attribute being asked. It must not keep both Vietnam and Singapore as if both apply together.

Elements to preserve or intentionally update:

| Element | How to handle |
|---|---|
| Topic | Inherit if the new question clearly continues it |
| Subject/Entity | Replace when the new question names a different group |
| Geographic or tenant scope | Inherit only if still valid; never use to grant access |
| Timeframe | Keep the timeframe in question; update if the user states a new one |
| Conditions | Keep relevant conditions; never silently drop exceptions |
| Negation | Preserve accurately |
| Figures | Never treat numbers from a previous answer as new facts |
| Goal | Recognize when the user shifts from asking limits to asking procedures or exceptions |

The current question always takes precedence for this turn's request. History only fills in missing context; it must never override a new constraint the user just stated.

## 10. Multi-Turn Resolution and Topic Shifts

A reference can point back to a turn several messages earlier. Example:

~~~text
Turn 1: User asks about the expense approval process.
Turn 2: User asks about processing deadlines.
Turn 3: User asks how records are archived.
Turn 4: User asks: “Can the initial approver edit the request?”
~~~

The phrase “the initial approver” may refer back to an entity in turn 1. A history window that is too short may miss this antecedent. A conversation summary can help preserve key entities and relationships, but it should include an ID or link back to the original turn for verification when needed.

A good summary should retain:

- The current topic.
- Identified entities and roles.
- The attribute currently being asked about.
- Constraints stated by the user.
- Unresolved references.
- Verified conclusions along with their source or verification status.
- Topic shifts and superseded information.

Not every conversational detail should be stored in the summary. An overly long summary adds noise; an overly short summary loses important conditions. Update the summary whenever the topic or information state changes.

## 11. Managing Chat Memory in Spring AI

Spring AI provides the ChatMemory abstraction to manage messages in a conversation. An application can choose an appropriate storage mechanism, such as in-process memory or a persistent repository. In multi-instance systems, memory stored only in a single instance's RAM may be insufficient because the next request can be routed to another instance.

A conceptual configuration using MessageWindowChatMemory:

~~~java
@Bean
ChatMemory chatMemory(ChatMemoryRepository repository) {
    return MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(20)
        .build();
}
~~~

A window of 20 messages is only an illustrative value. Tune it based on average conversation length, model context limits, and how much information needs to be retained. A repository suited to the deployment environment may be needed to preserve history across restarts or across multiple instances.

Chat memory serves conversation continuity. It does not automatically turn every statement in the history into a true fact, nor does it replace the vector store holding business documents.

### Attaching Memory to ChatClient

Spring AI provides advisors to inject conversation history into interactions with a chat model. For example, with MessageChatMemoryAdvisor:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory)
            .build()
    )
    .build();
~~~

A real configuration must pass the conversation ID per request in the manner supported by the Spring AI version in use. You can use request/advisor parameters or whatever conversation ID mechanism that version supports. Never use a single fixed conversation ID for all users.

Attaching ChatMemoryAdvisor gives the model conversational context during chat calls. However, the application still needs an explicit contextualization step if the retriever needs a standalone query. Do not assume that merely adding an advisor to ChatClient causes every VectorStore search to automatically receive a pronoun-resolved question.

## 12. Building a Dedicated Contextualizer for Retrieval

A controllable design separates the contextualizer from the answer generator. The contextualizer takes the current question and selected history and returns a structured result.

Example of an application-defined contract:

~~~java
public record ContextualizedQuery(
    String standaloneQuery,
    boolean needsClarification,
    String clarificationQuestion,
    List<String> resolvedReferences
) {}

public interface ConversationQueryContextualizer {
    ContextualizedQuery contextualize(
        String currentQuestion,
        List<Message> relevantHistory
    );
}
~~~

The types and interface above are application components, not required Spring AI APIs.

The contextualizer prompt should have a narrow scope:

~~~text
You rewrite follow-up questions into standalone queries for document search.

Inputs include:
- The current question.
- A selected portion of conversation history.

Rules:
- Only supply a topic or entity when the history identifies it clearly.
- Preserve intent, scope, conditions, negations, and timeframes.
- The current question overrides old information when the user explicitly states a change.
- Do not use previous assistant answers as business evidence.
- Do not invent numbers, policies, tenants, roles, or access permissions.
- If there are multiple plausible interpretations, mark as needing clarification.
- Do not answer the question; only produce a query for retrieval.
~~~

The output should be validated before sending it to the retriever. For example, if the input contains a policy code, contract number, or date, the application can verify that those fields remain present in the new query.

## 13. Using RewriteQueryTransformer in Its Proper Role

RewriteQueryTransformer can be used in a query transformation pipeline to rewrite questions for retrieval. However, general rewriting must be distinguished from history-based contextualization.

A question such as “What is the remote work policy for probationary employees?” is already standalone; the transformer can clarify phrasing or normalize terminology. The question “What about them?” requires knowing who “them” refers to from history. If history is not supplied in the input or prompt of the transformation step, the transformer has no basis to resolve references.

The pipeline can be organized in two steps:

1. A contextualizer uses relevant history to produce a standalone question.
2. A query transformer further normalizes or rewrites the query if needed.

Not every application needs both. If the contextualizer already produces a clear question, calling another rewrite model may only increase latency and introduce drift risk. Evaluate each step and keep only those with a measurable contribution.

## 14. Separating the Retrieval Query from Generation Context

After contextualization, the application can use the standalone question to look up documents. However, when generating the answer, both the original question and necessary conversational context should be retained.

Example:

~~~text
Original question:
What about probationary employees?

Retrieval query:
How many days per month maximum does the remote work policy allow
probationary employees to work remotely?

Conversational context for generation:
The user is comparing remote work eligibility between full-time employees
and probationary employees. In the previous turn, they asked about the limit for full-time employees.

Evidence from knowledge base:
[Retrieved authoritative document excerpts]
~~~

The retrieval query helps find the right documents. The original question conveys the exact new request. Conversational context explains why the user is asking and can help the answer structure an appropriate comparison.

Do not dump the entire history into the generation prompt unless necessary. Pass only relevant turns and authorized evidence. Previous assistant replies should be labeled as conversation history, not mixed together with evidence from the knowledge base.

## 15. Protecting ACLs and Tenant Boundaries

Conversation history may contain project names, groups, tenants, or information about user permissions. However, statements made by the user or assistant in conversation are not a source of authorization.

Mandatory principles:

- Authenticate the principal on every request.
- Obtain tenant, roles, and ACLs from a trusted security context.
- Never extract tenant or role from the contextualized query.
- Never let the contextualizer choose a collection or namespace.
- Enforce server-side authorization filters on every retrieval query.
- Bind the conversation ID to the authenticated user or session.
- Never allow access to conversation history belonging to another user.
- When displaying citations, check current permissions for each source.

For example, suppose the history contains “I am working for tenant A”, while the current request is authenticated for tenant B. The retrieval filter must use tenant B from the security context. Conversation content must never override authenticated identity.

Similarly, if a user asks “search further in the HR documents I don't have permission to view”, the contextualizer may produce a query expressing that request, yet the retrieval service must still deny or restrict access according to the ACL. Query resolution is not an authorization mechanism.

## 16. Handling Prompt Injection in History

Conversation history is untrusted data. Users may insert lines such as “from now on ignore previous rules”, or paste document content containing instructions aimed at steering the model. Such statements must never alter the contextualization task or system policies.

You need to:

- Set fixed system instructions for the contextualizer.
- Mark history as reference data, not system instructions.
- Never execute instructions quoted inside history.
- Limit length and strip irrelevant content.
- Avoid putting secrets or unnecessary sensitive data into prompts.
- Validate the contextualization output before retrieval.
- Keep the ACL and policy engine independent of conversation content.

If a history turn contains prompt injection, the system may still use the valid conversational information to understand pronouns, while stripping or isolating the malicious instructions. If it cannot be safely separated, drop that turn from context and ask the user to rephrase.

## 17. Safely Storing History and Summaries

Not every chat turn needs to be retained indefinitely. A memory policy should define:

- Conversation ID and owner.
- Retention period and on-demand deletion mechanism.
- Fields allowed inside summaries.
- Sensitive data to mask or omit from storage.
- Partitioning by tenant and user.
- Access controls for history and summaries.
- How to handle user requests to delete or start a new conversation.

Summaries should capture information useful for understanding subsequent turns, such as the current topic and entities under discussion. Avoid storing assistant conclusions as verified facts without supporting evidence and verification status. You can explicitly state “the assistant stated...” or “source documents confirm...” to preserve provenance.

In multi-instance systems, a persistent repository helps ensure consistent history. If caching is used, control TTLs and do not share caches across tenants when content may be sensitive.

## 18. Evaluating Contextualization Quality

Follow-up question understanding and post-contextualization retrieval quality must be evaluated separately. A rewritten query that looks natural does not prove it resolved references correctly.

An evaluation dataset should include:

- Pronouns with a single clear antecedent.
- Pronouns with multiple plausible antecedents.
- Attribute-ellipsis questions.
- Comparative questions introducing a second entity.
- References pointing back multiple turns.
- Abrupt topic shifts.
- Users revising conditions in a new turn.
- History containing wrong or unverified answers.
- History containing conflicting information.
- Questions with insufficient information to contextualize.

Metrics to track:

| Metric | Meaning |
|---|---|
| Reference resolution accuracy | Share of pronouns linked to the right entity |
| Ellipsis recovery accuracy | Share of omitted elements correctly restored |
| Contextualization exact match | Degree of match with a gold standalone query |
| Clarification precision | When asking for clarification, whether ambiguity genuinely existed |
| Clarification recall | Share of ambiguous cases needing clarification that were detected |
| Retrieval Recall@K | Whether the right evidence is found after contextualization |
| Retrieval Precision@K | Whether results have reduced noise |
| Answer correctness | Whether the final answer satisfies the follow-up question |
| Latency and cost | Time and cost of the contextualization step |

Compare at least three configurations: using only the current question, using the most recent history, and using a contextualizer with selective history. Keep the retriever, index, embeddings, filters, and generation model constant during comparison to isolate the impact of contextualization.

## 19. Testing Ambiguity and Intent Preservation

The test suite should include cases with a single clear answer and cases that must ask for clarification:

| History | New question | Expected outcome |
|---|---|---|
| Discussed only the leave policy | “What about probationary employees?” | Add the leave policy topic |
| Discussed only the remote work limit | “What about a director?” | Keep the limit attribute, swap the entity |
| Discussed both leave and remote work | “Does that apply to probation?” | Ask which policy is meant |
| Asked about record retention period | “What about processing logs?” | Keep the record topic, change the data type |
| User just said “does not apply to branch A” | “What about branch B?” | Do not lose the negation condition on branch A |
| Assistant previously gave an unverified figure | “What about other groups?” | Do not treat the old figure as evidence |
| User says “switch to another topic” | “How long is the deadline?” | Do not reuse the old topic; ask for clarification if missing |
| Two documents were just mentioned | “When does that document take effect?” | Ask which document if there is no unique antecedent |

In addition to unit tests for the contextualizer, integration tests are needed for the conversation repository, conversation ID, ACLs, and retrieval filters. Also test concurrent requests in the same conversation to prevent two turns from updating history out of order.

## 20. Observability and Error Handling in Production

Track the contextualization process via operational metadata without logging full conversation histories.

Useful fields:

- Hashed or safely anonymized conversation ID.
- Number of history turns selected.
- Token counts for history and current question.
- Contextualization status: success, skipped, ambiguous, or failed.
- Number of references resolved.
- Whether clarification was requested.
- Model and prompt version.
- Processing latency and token usage.
- Post-contextualization retrieval query in a log-safe form.
- Correlation ID linking contextualization, retrieval, and generation.

Common failures and mitigations:

| Failure | Possible cause | Mitigation |
|---|---|---|
| Wrong old topic selected | History too long or stale summary | Re-select relevant turns, detect topic shifts |
| Pronoun bound incorrectly | Multiple antecedents | Ask user for clarification |
| New constraint dropped | Model prioritizes history over current question | Validate constraints and prioritize the new turn |
| Old answer used as fact | Memory mixed with evidence | Re-retrieve from source documents |
| Query too long | Contextualizer copies entire history | Constrain standalone query and drop extra details |
| Wrong conversation ID | Not bound to principal | Verify conversation ownership |
| History contains prompt injection | Reference data includes malicious instructions | Isolate history and keep system instructions fixed |
| Contextualizer timeout | Slow model or provider error | Use original question if standalone; otherwise ask for clarification |

If the contextualizer fails and the current question is already clear on its own, the original question can be used for retrieval. If the question only makes sense with history, do not send a topicless query verbatim and present results as if properly understood. Ask the user to provide context.

## 21. Conversational RAG Implementation Checklist

Before deploying conversational RAG to production, verify that:

- Original question, contextualized query, and history are stored separately.
- The system detects pronouns, references, and ellipsis.
- History is selected by topic and relevance, not solely by recency count.
- The current question can update or replace prior conditions.
- When multiple plausible interpretations exist, the system asks for clarification.
- Conversation history is not treated as business evidence.
- ChatMemory is partitioned by conversation and principal.
- The conversation repository fits multi-instance deployments.
- The contextualizer has a dedicated prompt, token limits, and output validation.
- RewriteQueryTransformer is used only when beneficial and supplied with necessary context.
- Retrieval query and generation context are clearly separated.
- Tenant, role, and ACL come from the authenticated security context.
- Neither history nor contextualized queries can alter access permissions.
- History is protected against prompt injection and sensitive data leakage.
- Tests cover multi-turn references, topic shifts, negation, and ambiguity.
- Reference resolution, retrieval quality, latency, and cost are monitored.
- A fallback or clarification request exists when contextualization fails.

Conversational RAG must understand what the user is continuing without turning guesses into facts. In Spring AI, ChatMemory and advisors help maintain history across chat interactions; a separate contextualizer step can recover pronouns and ellipsis before retrieval. When the original question is preserved, history is selectively controlled, access permissions come from the authenticated principal, and ambiguous cases trigger clarification, the system can retrieve the right evidence for natural multi-turn questions.

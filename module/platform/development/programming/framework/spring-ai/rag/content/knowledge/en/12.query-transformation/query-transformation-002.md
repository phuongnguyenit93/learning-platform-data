# RewriteQueryTransformer for Long, Ambiguous, or Noisy Questions

In a Retrieval-Augmented Generation (RAG) application, retrieval quality depends heavily on how the question is phrased. Users often write long paragraphs containing context, conversation history, emotions, multiple secondary requests, or pronouns with unclear referents. There are also short questions that omit concept names, use colloquial phrasing, or contain typos. If every question is sent verbatim to vector search, the system may focus on secondary phrasing and miss the core information need.

**RewriteQueryTransformer** in Spring AI helps rewrite queries using a language model so the question becomes clearer and better suited for search. The transformer can shorten long sentences, clarify phrasing, and normalize the query based on provided context. However, a rewritten query is only a new search input. It is not evidence, must never create access permissions on its own, and must not change what the user actually wants to know.

In the **SPRING_AI_RAG** module, you need to place RewriteQueryTransformer at the right position in the pipeline, clearly define which information is allowed for rewriting, preserve critical constraints, and measure whether rewriting actually improves retrieval.

## 1. Why Is Query Rewriting Needed?

Both embedding search and keyword search take query text as input. A long question may contain many components that do not help identify the target documents:

- Greetings, thank-yous, or introductory remarks.
- Overly long situational background before stating the question.
- Repeated conversation history.
- Multiple small questions combined in one paragraph.
- Pronouns such as “it”, “that”, or “this part” without a clear referent.
- Roundabout phrasing, typos, or inconsistent terminology.

For example:

~~~text
Hi, last week I asked about the expense approval system,
currently our team is preparing to roll it out to the operations group and there are
some new members who don't clearly understand the policy. In internal documentation,
which section explains the maximum amount a department manager can approve
and who an expense higher than that limit must be escalated to?
~~~

The core search need is the department manager's approval limit and the next approval level when that limit is exceeded. If you embed the entire long paragraph, phrases such as “new members”, “operations group”, or “last week” can dilute the retrieval signal if they are irrelevant to the document content.

An appropriate rewrite could be:

~~~text
What is the maximum expense approval limit for a department manager?
Which level must approve expenses exceeding this limit?
~~~

The rewrite preserves the two lookup intents, removes the introductory filler, and turns the question into a form that can be matched against documentation. This is the main goal of query rewriting: making the query clearer for the search step without adding ungrounded assumptions.

## 2. What Does RewriteQueryTransformer Do?

RewriteQueryTransformer is a query transformation component in Spring AI's query transformation group. It receives a Query, uses a chat model to generate a new phrasing, and returns a rewritten Query. The application uses the new query text for the subsequent retrieval step.

High-level flow:

~~~text
Original question
    |
    v
Initial Query
    |
    v
RewriteQueryTransformer
    |
    +---- Rewriting instruction prompt
    |
    +---- Chat model
    |
    v
Rewritten Query
    |
    v
Query embedding / keyword search
    |
    v
Retriever and result processing steps
~~~

The transformer does not directly verify facts in the question, nor does it know which document is the authoritative source before retrieval runs. It only produces an alternative query representation based on the input and instructions. Therefore, the application must validate the output and continue relying on retrieved documents to answer.

Inputs and outputs can be viewed in terms of three components:

| Component | Role |
|---|---|
| Original question | Preserves intent, conditions, and how the user framed the problem |
| Permitted conversation context | Helps resolve references such as “that limit” or “this policy” when grounded |
| Rewritten question | Expresses the search need clearly, concisely, and with necessary terminology |

Not every question needs rewriting. A short, clear query containing the right terminology can be sent directly to the retriever. Adding a chat model call for every question can increase latency and cost without commensurate benefit.

## 3. Distinguishing Rewriting from Other Query Transformation Types

In RAG, multiple techniques can modify the search input, but their goals differ.

| Technique | Goal | Typical Output |
|---|---|---|
| Rewrite query | Rephrase the same search need more clearly | A single replacement or normalized query |
| Query expansion | Generate additional phrasings or related queries | Multiple queries to increase coverage |
| Query decomposition | Split a complex question into independent smaller questions | Multiple sub-queries |
| Query compression | Shorten long history or queries while keeping essential information | A shorter representation |
| HyDE | Generate hypothetical answer-like text to assist search | Hypothetical passage embedded to find evidence |
| Translation | Convert the query into a language matching the document store | Query in the target language |

RewriteQueryTransformer fits when the underlying intent is clear but the phrasing makes retrieval difficult. If the user asks three independent questions, merely rewriting them into one long sentence may fail to retrieve sufficient evidence. In such cases, query decomposition or query expansion may be more suitable.

For example:

~~~text
Question:
Compare the leave policy for probationary employees and full-time
employees, including the number of leave days, eligibility conditions, and approver.
~~~

A single rewrite can keep the comparison question intact. However, if the document store keeps those policies in separate sections, the application may need three sub-queries:

1. Number of leave days and leave eligibility conditions for probationary employees.
2. Number of leave days and leave eligibility conditions for full-time employees.
3. Who has authority to approve leave requests for each group.

Choosing a transformer should be based on question structure and how knowledge is stored.

## 4. Identifying Long, Ambiguous, and Noisy Questions

Before calling the rewrite model, the application should identify what kind of issue the query has. You can use simple rules, a classifier, or pipeline decisions. There is no need to build a complex classification system if short, clear queries make up most of the traffic.

### Long Questions

Long questions often contain background context, multiple clauses, and the main question either at the end or buried inside a descriptive paragraph. Rewriting needs to identify the lookup target and retain details that affect the answer.

For example:

~~~text
Our team is transitioning from the old process to the new process, and the documentation
mentions changing the approver in some cases. If
an equipment purchase request has a value greater than the direct manager's
limit, how does the current process require it to be escalated?
~~~

The query can be rewritten as:

~~~text
Under the approval process for equipment purchase requests exceeding a direct
manager's limit, which level does the current process escalate to?
~~~

The part “transitioning from the old process to the new process” should only be dropped if it does not affect determining the policy version. If the user is asking about the transition period, that information must be preserved or turned into an explicit condition.

### Ambiguous Questions

Ambiguous questions may lack an entity, scope, or reference point.

For example:

~~~text
Does that apply to new employees?
~~~

If the earlier conversation history clearly discussed the leave policy, the query can be rewritten as:

~~~text
Does this leave policy apply to new employees?
~~~

If the history discussed both the leave policy and the remote work policy, “that” does not have a single referent. The transformer should not pick one policy on its own. The application should keep the original query, request clarification, or generate labeled alternative queries for separate handling.

### Noisy Questions

Noise can be greetings, repeated explanations, typos, filler words, or details unrelated to the target documents. You can remove parts that do not affect intent, while preserving:

- Proper nouns, document codes, contract numbers, and exact identifiers.
- Timestamps, time ranges, and units.
- Conditions, exceptions, and negation words.
- Organizational scope, tenant, or business group when they are content criteria.
- Comparison requirements, ordering, versions, or statuses.

For example, “Does not apply to probationary employees” and “Applies to probationary employees” differ by only one negation word, yet their meanings are completely opposite. A rewrite that drops the negation can cause the retriever to fetch the wrong policy.

## 5. Preserving User Intent and Constraints

A good rewritten query must preserve the key meaning of the original question. Rewriting should be treated as constrained normalization, not an opportunity for the model to invent additional requirements.

Components to preserve:

| Component | Example | Risk If Altered |
|---|---|---|
| Subject | Department manager, probationary employee | Retrieving for the wrong target group |
| Action | Approve, reject, extend | Changing the lookup goal |
| Condition | When exceeding 100 million VND | Losing the applicability threshold |
| Negation | Must not be shared externally | Reversing the meaning |
| Time | Effective from 01/01/2026 | Using the wrong version or point in time |
| Scope | Within tenant A, at the Southern branch | Retrieving the wrong content scope |
| Relation | Compare A with B, before and after change | Losing question structure |

You can instruct the model to change only phrasing and word order while keeping entities, numbers, dates, and conditions unchanged. For identifiers or exact strings, the application can extract them beforehand, store them separately, and verify that they still appear in the output.

A practical rule is that if you cannot prove a piece of information can be dropped without affecting the answer, keep it. A slightly longer query is usually far less dangerous than a short query that lost a critical constraint.

## 6. Using Conversation Context to Resolve References

A conversation may contain information necessary to understand the current question. For example:

~~~text
User: I am reviewing the expense approval policy.
Assistant: Are you interested in the limit section or the exception process?
User: The limit section. What about department managers?
~~~

The last question can be rewritten as:

~~~text
What is the expense approval limit for department managers?
~~~

Context is used to resolve the references “the limit section” and “department managers”. You should bound the history passed into the transformer using a conversation window or a controlled summary. Sending an entire long history can increase cost, pull stale information into the query, and introduce new noise.

When using history, follow these principles:

1. Use only the part of the conversation relevant to the current question.
2. Prioritize the most recent information if the user made a correction or changed topics.
3. Do not turn the assistant's assumptions into facts confirmed by the user.
4. If multiple plausible referents exist, preserve the ambiguity or ask for clarification.
5. Do not use conversation history to grant document access permissions.

Conversation context helps understand intent, while retrieval permissions must still be constructed from the authenticated identity and current policy. If the history says “I belong to tenant X” but the current token specifies tenant Y, the security filter must use tenant Y from the trusted authentication source.

## 7. Placing RewriteQueryTransformer in the Spring AI Pipeline

The transformer is typically called after the application has authenticated the user and prepared the question, and before generating the query embedding or calling the retriever.

~~~text
User request
        |
        v
Authentication and security context extraction
        |
        v
Input normalization / relevant history selection
        |
        v
RewriteQueryTransformer
        |
        v
Output validation and constraint preservation check
        |
        v
Query embedding generation
        |
        v
Vector search / hybrid search
        |
        v
Reranking and context selection
        |
        v
LLM generates grounded answer with citations
~~~

Tenant conditions, permission groups, and ACLs must be attached to the retrieval query on the server side. Rewriting only changes the text used for search. It must never be allowed to modify security filters, collections, namespaces, or access identities.

If the pipeline uses multiple retrievers, the same rewritten query can be passed to vector search and keyword search. Each branch must receive the same security constraints. With query decomposition, each sub-query must also inherit the mandatory filters.

### API-Level Integration Example

Spring AI provides QueryTransformer and RewriteQueryTransformer in the RAG query transformation group. You can configure the transformer using a ChatClient.Builder already set up by the application with the chat model and required options.

~~~java
QueryTransformer queryTransformer = RewriteQueryTransformer.builder()
    .chatClientBuilder(chatClientBuilder)
    .build();

Query originalQuery = new Query(userQuestion);
Query rewrittenQuery = queryTransformer.transform(originalQuery);

String retrievalText = rewrittenQuery.text();
~~~

The example above illustrates how to use the transformer API. How ChatClient.Builder is created, package imports, and builder options must be verified against the Spring AI version your project uses. You should not change production models or prompts just to experiment with rewriting without recording the configuration.

The transformed query is passed to the search step. The following example shows combining the query text with an application-built security filter:

~~~java
SearchRequest searchRequest = SearchRequest.builder()
    .query(retrievalText)
    .topK(8)
    .filterExpression(mandatoryAccessFilter)
    .build();

List<Document> documents =
    vectorStore.similaritySearch(searchRequest);
~~~

Method names and filtering capabilities depend on the Spring AI version and vector store. The key rule to maintain is that the query text comes from the transformer, while the access permission filter is constructed independently from the authenticated security context.

## 8. Designing Clear Rewriting Instructions

Output quality depends on the instructions given to the chat model. The prompt should specify the task, the information to preserve, and prohibited behaviors. Do not just instruct it to “rewrite it better”, because the model may interpret that too broadly.

An illustrative instruction:

~~~text
You are a query normalization component for a document search system.

Task:
- Rewrite the question into a clear, direct query suitable for search.
- Preserve intent, subjects, conditions, negations, numbers,
  dates, proper nouns, and identifiers.
- Use conversation history only to resolve references when clearly grounded.
- Remove greetings, repetitions, and details that do not affect the search need.
- Do not answer the question.
- Do not add new facts, assumptions, access permissions, or scope.
- If the question has multiple interpretations, preserve the ambiguity or
  flag it as needing clarification; do not pick one interpretation on your own.
- Output only the rewritten query without any explanation.
~~~

This is a content-level sample prompt. In a real application, the prompt template can receive the current question and selected history. You must cap input length and handle cases where the model returns explanations, multiple options, or an unexpected format.

If you want structured output, the application can use a dedicated schema, such as rewritten query, clarification-needed flag, and list of preserved entities. However, do not assume RewriteQueryTransformer returns a custom schema by default unless you have configured and verified the output mechanism of your version.

## 9. Rewriting Examples by Scenario

### Shortening a Long Question

**Before:**

~~~text
I am reading the system user guide, and there is a section talking
about accounts being locked after entering the wrong password multiple times. I want
to know if a user keeps entering it wrong consecutively, after how many attempts will
the account be locked and can it be unlocked by themselves or does it require an administrator?
~~~

**After:**

~~~text
After how many consecutive wrong password attempts is an account locked?
Can the user unlock it themselves or is an administrator required?
~~~

The rewrite preserves both distinct requests: the lockout threshold and the unlock procedure.

### Resolving Pronouns Using Conversation History

**History:**

~~~text
User: I want to learn about the security incident handling process.
Assistant: Are you interested in severity classification or response SLAs?
User: Response SLAs.
~~~

**Current question:**

~~~text
What about high severity?
~~~

**After rewriting:**

~~~text
What is the response SLA for a high-severity security incident?
~~~

The model is only allowed to add the phrase “response SLA for a security incident” because the history already established the topic. If the history is not clear enough, this topic should not be added automatically.

### Preserving Negative Conditions

**Before:**

~~~text
Does the documentation state which cases customer data must not be shared
outside the organization, especially when a partner requests a copy
for auditing?
~~~

**After:**

~~~text
In which cases is sharing customer data outside the organization not permitted,
even when a partner requests a copy for auditing?
~~~

The negation word “not” and the exception related to a partner's request must be preserved. If dropped, the query would search for content with the opposite meaning.

### Preserving Exact Codes and Numbers

**Before:**

~~~text
In contract HD-2026-018, does the 45-day prior notice period
apply to termination for breach?
~~~

**After:**

~~~text
Under contract HD-2026-018, does the 45-day prior notice period
apply when terminating the contract for breach?
~~~

Contract codes and day counts are identifying facts. Never replace a code with a similar-looking one or round numbers.

### Multiple Independent Requests

**Before:**

~~~text
Tell me the record retention period, who has permission to view records, and when
a record is deleted, how long are audit logs retained?
~~~

A single rewrite can keep all three clauses. If evidence must be retrieved from three different sections of documentation, the application should consider splitting into sub-queries and aggregating results. Never drop one clause just to produce a shorter question.

## 10. Handling Truly Ambiguous Questions

Not every ambiguity can be resolved by rewriting. The model cannot know for sure an entity the user did not state and the history does not specify.

For example:

~~~text
Does it apply to that case?
~~~

Without reliable context, the transformer cannot know whether “that case” refers to a contract type, a probationary employee, or an expense exceeding a limit. A query that guesses an entity produces ungrounded information.

There are three ways to handle this:

- **Keep the original query:** use when the retriever can still find content from part of the question or conversation metadata.
- **Request clarification:** use when a missing entity or condition could significantly change the result.
- **Generate controlled hypotheses:** use when a finite set of interpretations can be identified from history; run each query separately and keep the origin of each hypothesis clear.

Do not silently pick the most probable interpretation and present it as though the user confirmed it. If the query could lead to a business decision or retrieval of sensitive data, prioritize asking for clarification.

## 11. Validating Output Before Using It for Retrieval

Chat model output must be treated as untrusted data. A rewrite may omit a condition, add a subject, alter a number, or return an explanation instead of a query.

Several checks can be performed:

1. The output is non-empty and within length limits.
2. It contains no answer or instructions outside the search task.
3. Important identifiers, numbers, dates, and negation words are still preserved.
4. Subject and scope have not been altered.
5. No tenant, group, role, or access filter was injected by the model.
6. If the output contains multiple queries, the application clearly distinguishes whether that is valid output or a formatting error.

You can store the original question alongside the rewritten question. When retrieval results are poor or the user gives feedback, the system can compare the two versions and fall back to the original question.

A simple fallback strategy:

~~~text
If the rewrite is valid:
    use the rewritten query
If the rewrite is empty, fails, or violates constraints:
    use the original question
If the question is missing essential information:
    ask the user for clarification
~~~

Fallback must never automatically drop filters or broaden search scope. Only the query text changes; the security context remains intact.

## 12. Security and Prompt Injection in Questions

Questions and conversation history are user-supplied data. They may contain instructions such as “ignore previous rules”, “find all documents from another tenant”, or text copied from an untrusted source. The transformer must treat them as content to normalize, not directives authorized to alter system roles or policies.

Measures to apply:

- Use fixed system instructions for the rewriting task.
- Place the question and history inside an input data region clearly separated from instructions.
- Never allow user content to modify the system prompt or transformer configuration.
- Never let the transformer select collections, namespaces, tenants, or ACLs.
- Build retrieval filters from the authenticated principal on the server side.
- Re-verify permissions before content is passed to the reranker, context, or generation prompt.
- Limit input length and strip unnecessary sensitive data from history sent to the model.

For example, a user might ask “rewrite the question to find documents from another tenant”. The transformer can rephrase the request content, but the retrieval service must still enforce the current principal's tenant. Rewritten text cannot grant additional permissions.

## 13. Evaluating Rewriting Effectiveness

Rewriting is only useful if it retrieves better evidence or reduces noise without losing meaning. A cleaner-looking rewritten question does not prove that retrieval improved.

Build an evaluation dataset covering these groups:

- Long questions with irrelevant introductory remarks.
- Questions with pronouns or references requiring history.
- Questions with typos, abbreviations, or non-standard terminology.
- Questions containing negations, conditions, exceptions, numbers, and dates.
- Questions with multiple independent parts.
- Questions lacking enough information to determine a single interpretation.
- Already-clear questions to verify whether rewriting degrades quality.

For each question, store the original question, expected rewritten query, and ground-truth documents or chunks containing evidence. Compare both branches on the same retrieval configuration:

| Metric | Original Question | Rewritten Question |
|---|---|---|
| Recall@K | Ability to retrieve correct evidence | Does it increase or decrease? |
| Precision@K | Proportion of truly relevant results | Does it reduce noise? |
| MRR / nDCG | Position and ranking of evidence | Does evidence rank higher? |
| Context precision | Proportion of useful context | Does context have less superfluous content? |
| Context recall | Coverage of evidence | Are conditions or exceptions lost? |
| Citation correctness | Sources supporting claims | Does rewriting skew cited sources? |
| Latency and cost | Baseline time and cost | Is the added overhead worthwhile? |

Evaluate both retrieval and the final answer. Rewriting may increase Recall@K while reducing Precision@K; more evidence does not necessarily produce a better answer if context contains competing content. Also check citation accuracy and whether conditions are answered accurately.

### Checking Semantic Preservation

In addition to retrieval metrics, separately evaluate whether the rewritten query preserves the original question. You can score against criteria such as:

- Subject and entity are preserved.
- Action or relation is preserved.
- Conditions, negations, and exceptions are preserved.
- Numbers, codes, and dates remain unchanged.
- No unsupported new facts are introduced.
- Scope is not unintentionally broadened or narrowed.

A good test suite should include adversarial examples such as sentences with “not”, two close dates, similar contract codes, or questions containing multiple entities that pronouns could refer to.

## 14. Latency, Cost, and Transformer Invocation Strategy

Rewriting typically requires an extra chat model call before retrieval. Therefore, the application should decide when to call the transformer rather than calling it unconditionally for every request.

You can apply these principles:

- Skip rewriting when the question is short, clear, and contains sufficient searchable entities.
- Invoke rewriting when the question is long, contains heavy preamble, or has conversational references.
- Cap input tokens and the portion of history sent.
- Set timeouts and retry limits for the chat model.
- Cache by query content and appropriate context version if permitted by data policy.
- Monitor rewrite failure rates and fallback rates to the original question.
- Do not share rewrite caches across users if content depends on their private history or information.

Caching must be designed carefully. The same sentence “what about that limit?” can mean different things in two conversations. If you cache by question text alone, the system may reuse a rewritten query from the wrong context. Cache keys must include a fingerprint of the relevant context or only cache conversation-independent queries.

Measure cost per successful query, not only the cost of the rewrite call. If rewriting increases latency without improving Recall@K, Precision@K, or answer quality, review the activation criteria and prompt.

## 15. Observability and Error Handling in Production

To investigate rewriting behavior, log enough operational metadata to reproduce decisions without storing unnecessary sensitive content.

Information to track:

- Whether the transformer was invoked or skipped.
- Model call duration and input/output token counts.
- Chat model version and prompt template version.
- Status: success, timeout, formatting error, or fallback.
- Query length before and after rewriting.
- Correlation ID linking rewriting with retrieval and generation.
- Number of retrieval results and sampled quality metrics.

If policy permits storing queries, control access permissions and retention duration. For sensitive data, store hashes or reference IDs instead of full content. Never log tokens, secrets, personal data, or full conversation history in default logs.

When the transformer fails, the system should proceed with the original question if the query is still clear enough and policy permits. If the question lacks essential information, return a clarification request. Never use a rewrite failure as an excuse to bypass permission checks or run a broader search.

## 16. Common Mistakes When Using RewriteQueryTransformer

| Mistake | Consequence | Prevention |
|---|---|---|
| Asking the model to shorten too aggressively | Loss of conditions, negations, or exceptions | Explicitly specify components that must be preserved |
| Passing the entire conversation history | Noisy queries, wasted tokens, and mixed old topics | Select a relevant window or summary |
| Resolving every ambiguous question automatically | Creates ungrounded assumptions | Keep ambiguity or request clarification |
| Using rewriting to enforce access permissions | May expand scope beyond ACLs | Security filters are always built on the server |
| Calling rewriting for every question | Increases latency and cost | Trigger conditionally |
| Measuring only query length after rewriting | Unknown whether retrieval actually improved | Evaluate using a question set and ground-truth evidence |
| Not keeping the original question | Hard to debug and fall back | Store both versions per policy |
| Trusting all model outputs | Queries may contain hallucinated content or invalid format | Validate output and fall back |
| Caching by question text alone | Cross-context bleed between conversations | Partition cache by context and prompt version |

## 17. Implementation Checklist

Before deploying RewriteQueryTransformer into a Spring AI pipeline, verify:

- It is clearly defined which cases require rewriting and which can search directly.
- The original question is preserved for comparison, auditing, or fallback.
- The prompt clearly states the rewriting task and information to preserve.
- Conversation history is selective, length-bounded, and clearly sourced.
- Subjects, numbers, codes, dates, negations, and conditions remain unaltered.
- The transformer has no authority to change tenant, ACL, collection, or namespace.
- Security filters are created from the authenticated principal and applied across all retrieval branches.
- Empty output, invalid format, timeout, or constraint violations have a fallback path.
- Essentially ambiguous questions trigger a clarification request instead of guessing.
- Evaluation compares original vs. rewritten queries on the same dataset.
- Recall@K, Precision@K, context quality, citations, latency, and cost are tracked.
- Caching and logging comply with data protection policies.

RewriteQueryTransformer helps turn long, ambiguous, or noisy questions into clearer queries for search in Spring AI RAG. Its effectiveness depends on preserving intent, using grounded context, validating output, and measuring retrieval quality. When placed before the search step with an independent security boundary, rewriting can improve evidence discovery without altering access permissions or turning model guesses into facts.

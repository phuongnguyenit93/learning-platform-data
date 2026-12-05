# Preserving Question Intent During Input Normalization

In a **SPRING_AI_RAG** application, a user's question is often normalized or rewritten before generating embeddings and retrieving documents. This step helps handle typos, abbreviations, conversation-dependent questions, and inconsistent terminology. However, a more readable query is not necessarily a more accurate query. If the transformation process drops negations, alters numbers, removes conditions, or guesses targets on its own, the system may retrieve the right documents for a different question than what the user actually wanted to ask.

The core principle is to **improve phrasing while preserving the question's intent, scope, and meaningful constraints**. When information is ambiguous, preserve the ambiguity or ask the user for clarification. Do not add facts on your own just to produce a query that looks complete.

This lesson explains how to identify intent, normalize safely, rewrite queries in a controlled manner, and evaluate whether the transformed question remains equivalent to the original question.

## 1. Why Must Question Intent Be Preserved?

RAG uses the query to find document passages as evidence for the answer. Even a small change in the question can change the set of documents that needs to be retrieved.

For example:

| Original Question | Incorrect Transformation | Meaning Change |
|---|---|---|
| “Does this not apply to individual customers?” | “Does this apply to individual customers?” | Lost negation |
| “Is the maximum duration 30 days?” | “Is the duration 30 days?” | Lost upper-limit meaning |
| “Is backup data encryption mandatory?” | “How should backup data be encrypted?” | Changed an obligation question into a how-to question |
| “Does the policy take effect before July 1?” | “Does the policy take effect starting July 1?” | Changed temporal relation |
| “Compare v3 and v4” | “Summarize v4” | Lost comparison requirement |
| “Only retrieve production documents” | “Retrieve production documents” | May lose the exclusion of other environments |

If the transformed query differs in intent, retrieval may return documents relevant to the new wording that do not answer the actual question. The chat model may then generate a fluent answer with format-valid citations that is wrong relative to the original request.

Intent preservation should be treated as a pre-retrieval quality requirement. The normalization step should not be evaluated solely by fluency or general semantic similarity between two sentences.

## 2. Identifying Meaning Components That Must Be Preserved

Before normalizing, you need to recognize the elements that change the answer. Not every question contains all of the elements below, but any elements that appear must be preserved.

| Component | Content to Preserve | Example |
|---|---|---|
| Intent | What the user wants to find, explain, list, compare, or verify | “Compare two options” is not “describe option A” |
| Entity | Product, system, user, data type, or component being asked about | “Customer records” differs from “application logs” |
| Negation and quantifiers | Not, not yet, only, all, any, at least, at most | “Must not be shared” differs from “may be shared” |
| Condition | Applicability conditions, exceptions, and subordinate clauses | “If the user is an administrator” |
| Scope | Tenant, environment, user group, product, or document type | Production differs from staging |
| Time | Dates, time ranges, effective times, and before/after order | “Before July 1” differs from “starting July 1” |
| Numbers and units | Numbers, percentages, limits, units of measurement | 30 days differs from 30 hours |
| Version | Software, document, or policy version | v3 differs from v4 |
| Comparison relation | Greater than, less than, equal to, before, after, faster than | “At most 5” differs from “at least 5” |
| Desired format | Table, list, examples, brief explanation, or comparison | “List all” is not “give an example” |
| Certainty level | Hypothetical question, confirmation request, or asserting a premise | “Is X true?” does not assert that X is true |

### 2.1. Preserving Negation and Quantifiers

Short words can determine the entire meaning. Pay special attention to:

- “not”, “not yet”, “no longer”, “must not”.
- “only”, “exclusively”, “except”.
- “all”, “each”, “any”.
- “at least”, “at most”, “maximum”, “minimum”.

For example, “Can unverified accounts access the API?” cannot be shortened to “Do verified accounts access the API?”. Similarly, “Only administrators may delete documents” must keep the word “only”, because it defines the permission boundary.

If a model rewrites the question, it should be instructed to preserve words expressing negation, limits, and conditions. After receiving the result, the application still needs to verify these elements rather than trusting that the prompt is always followed.

### 2.2. Preserving Numbers, Units, and Timestamps

Do not convert numerical values unless there is an explicit rule and the user requested it. Comparison relations must also be preserved:

- “No more than 30 days” is an upper bound.
- “At least 30 days” is a lower bound.
- “Within 30 days of receipt” has a starting point.
- “Before June 30” is not equivalent to “through the end of June 30”.
- “Version 2.1” is not “version 2”.

If date or number formats are normalized, the time zone, calendar, units, and interpretation must be preserved. When “03/04/2026” could mean April 3 or March 4, do not pick one interpretation automatically if the context does not confirm it.

### 2.3. Preserving the Request Type

Several questions may mention the same topic while making different requests:

- “What does the policy state?” asks to find the rule's content.
- “Why does the policy state that?” asks for an explanation of the rationale.
- “Is the policy being followed?” asks to evaluate compliance evidence.
- “How do we comply?” asks for actionable instructions.
- “Are there any exceptions?” focuses on exclusion cases.

Query rewriting must not silently convert one request type into another. In particular, a verification question should not be rewritten into an affirmative premise.

## 3. Distinguishing Normalization, Rewriting, Expansion, and Query Compression

Query transformation techniques have different goals. You must choose the right technique and evaluate it against its corresponding goal.

| Technique | Goal | Allowed Level of Change |
|---|---|---|
| Normalization | Fix differences in formatting, encoding, or spelling | Low; preserve words and semantic structure |
| Rewriting | Phrase more clearly or resolve references from conversation | Wording may change; must preserve intent and constraints |
| Expansion | Generate additional variants or sub-queries to improve searchability | May add queries, must not add unconfirmed premises |
| Compression | Shorten long questions or conversation history | Only remove parts unnecessary for retrieval intent |
| Translation | Convert the query into a language matching the document store | Must preserve terminology, proper nouns, negation, numbers, and nuance |

### 3.1. Normalization Does Not Change Meaning

Normalization typically handles:

- Extra whitespace, line breaks, and Unicode equivalence.
- Common typos when they can be determined with certainty.
- Non-distinctive letter casing differences.
- Abbreviations that have an explicit mapping in the domain glossary.
- Confirmed standardized naming conventions.

For example:

- “cau hinh vector  store” → “cấu hình vector store”.
- “SpringAI” → “Spring AI” if this is the application's standard rule.
- Decomposed Unicode combining marks → equivalent NFC Unicode form.

Do not automatically alter domain terms, class names, error codes, configuration strings, or product names just because they look like spelling mistakes. If uncertain, keep the original term and optionally add a separate search variant.

### 3.2. Rewriting Queries to Resolve References

Conversation-dependent questions may need rewriting so retrieval understands them fully.

For example:

- Context: “I am implementing RAG for the payment system's document store.”
- Follow-up question: “What about when running in production?”
- Rewritten query: “When deploying a RAG application for the payment system's document store in a production environment, what should be noted?”

The rewritten query is only valid if “production” is understood to be the deployment environment of the payment system in the current context. If the earlier conversation could refer to multiple systems or topics, ask for clarification rather than picking one entity on your own.

### 3.3. Expansion Must Not Turn Hypotheses Into Facts

Suppose the user asks “How do I configure embeddings for Vietnamese?”. It can be expanded into queries such as:

- “Embedding models supporting Vietnamese.”
- “Evaluating vector retrieval quality with Vietnamese documents.”
- “Preprocessing Vietnamese text before generating embeddings.”

These are supplementary search directions serving the same original goal. You should not automatically expand this into “Using model X with 1024 dimensions” if the user has not chosen that model.

When generating multiple sub-queries, store the relationship between them and the original question. Generation must synthesize the results to answer the original request, rather than treating each sub-query as an unrelated standalone question.

### 3.4. Query Compression Must Preserve Important Conditions

A long question may contain a lot of information unnecessary for retrieval, but conditions that affect the result must not be removed.

For example:

- Question: “In the payment system running in production, for logs that contain transaction IDs but do not contain card information, what is the maximum retention period specified by the current retention policy?”
- Valid compressed query: “What is the maximum retention period under the current policy for production logs containing transaction IDs but not containing card information?”

The compressed version still preserves the environment, data type, exclusion condition, and upper-limit requirement. Removing “not containing card information” could cause the system to retrieve a policy meant for different sensitive data.

## 4. Using Conversation Context Without Guessing

Conversation history can help resolve references such as “it”, “that version”, or “what about the other case”. However, not every past detail remains relevant to the current question.

Before using history to rewrite, verify:

1. Does the reference have a single, unambiguous target?
2. Does the target still belong to the current topic?
3. Do conditions from the previous turn still apply, or has the user changed the scope?
4. Is there any contradiction between the new question and old information?
5. Does adding context change the intent or broaden the scope?

For example:

- User: “I am comparing PostgreSQL and Redis for the vector store.”
- User: “Which one is easier to back up?”
- Can be rewritten as: “Compare the backup capabilities of PostgreSQL and Redis when used as a vector store.”

However, if another topic about chat models appeared between the two questions, “which one” might no longer be clear. In that case, asking for clarification is the right choice.

Do not dump the entire conversation history into the query. Take only the context needed to resolve references and active conditions. History compression must also preserve decisions and constraints already confirmed by the user.

## 5. Representing Intent Before Generating a New Query

One way to reduce incorrect transformations is to separate intent identification from query generation. The application can represent the question in an intermediate structure to check critical fields before and after transformation.

For example, the question:

“Does the current policy mandate encryption for production backups before July 1, 2026?”

Can be represented as follows:

```json
{
  "intent": "verify_requirement",
  "subject": "backup data",
  "action": "encryption",
  "environment": "production",
  "document_status": "current",
  "condition": {
    "type": "effective_before",
    "date": "2026-07-01"
  },
  "polarity": "positive_question",
  "expected_answer": "yes_no_with_evidence"
}
```

This is an illustrative structure defined by the application, not a mandatory Spring AI schema. Required fields depend on the business domain. After rewriting, the application can compare the intent structure before and after:

- Intent is still verifying an obligation.
- Subject is still backup data.
- Action is still encryption.
- Environment is still production.
- Document status is still current.
- Time constraint is still before July 1, 2026.
- Question still requires a yes/no answer with supporting evidence.

If a field is lost or changed without a valid reason, the query should be kept as-is or clarification should be requested.

## 6. Designing a Controlled Query Transformation Workflow

A workflow can consist of the following steps:

```mermaid
flowchart TD
    A["Original question"] --> B["Analyze intent and constraints"]
    B --> C["Normalize surface form"]
    C --> D{"References or ambiguity?"}
    D -- "No" --> G["Generate search query"]
    D -- "Yes, clearly resolved" --> E["Rewrite from confirmed context"]
    D -- "Yes, unclear" --> F["Request clarification"]
    E --> H["Check intent and critical fields"]
    H --> I{"Meaning preserved?"}
    I -- "Yes" --> G
    I -- "No" --> F
    G --> J["Retrieval"]
```

Details of each step:

1. **Keep the original question:** store the verbatim question for comparison, auditing, and display when needed.
2. **Analyze intent:** identify the request type, entity, conditions, negation, time, and format.
3. **Normalize surface form:** fix certain errors and standardize spelling without changing meaning.
4. **Resolve references:** use conversation context when there is clear grounding.
5. **Generate query:** rewrite or create sub-queries if beneficial for retrieval.
6. **Verify equivalence:** compare critical semantic fields between the original and transformed questions.
7. **Decide:** accept the query, keep the original question, or ask the user for clarification.
8. **Record:** store the transformer version and transformation reason for reproducibility.

You do not need to call a chat model for every step. Deterministic surface-form normalization rules should be implemented in code to reduce latency and avoid unexpected transformations. Only use a model for tasks that require understanding context or rephrasing, and verify the output afterward.

## 7. Applying This in a Spring AI Application

Spring AI provides abstractions for query transformation steps in the RAG flow, such as `QueryTransformer` in the retrieval augmentation module in supported versions. Transformers can take a query and produce a new query for the retrieval step. Exact class names, builders, conversation history configuration, and packages depend on the Spring AI version in use.

For applications requiring strict intent guarantees, you can build a business-layer wrapper around the transformer to retain the original question, inspect the intent structure, and decide whether to accept the result.

### 7.1. Data Model for Queries

The example below uses application-defined data types:

```java
public record QueryIntent(
        String action,
        String subject,
        String environment,
        String version,
        String timeConstraint,
        String polarity,
        String expectedFormat) {
}

public record PreparedQuery(
        String originalText,
        String retrievalText,
        QueryIntent originalIntent,
        QueryIntent transformedIntent,
        boolean clarificationRequired,
        String transformationReason) {
}
```

Not every field will have a value in every question. Specialized types or collections can be used to represent multiple entities, conditions, and sub-queries. What matters is preserving the fields that determine the answer's scope.

### 7.2. Normalizing and Checking Before Retrieval

```java
public PreparedQuery prepare(String originalQuestion,
                             ConversationContext context) {

    QueryIntent originalIntent =
            intentExtractor.extract(originalQuestion, context);

    String normalized =
            textNormalizer.normalizeSurfaceForm(originalQuestion);

    String rewritten =
            queryRewriter.rewrite(normalized, context);

    QueryIntent transformedIntent =
            intentExtractor.extract(rewritten, context);

    boolean equivalent =
            intentComparator.preservesRequiredFields(
                    originalIntent, transformedIntent);

    if (!equivalent) {
        return new PreparedQuery(
                originalQuestion,
                originalQuestion,
                originalIntent,
                transformedIntent,
                true,
                "Intent or constraint changed during rewriting");
    }

    return new PreparedQuery(
            originalQuestion,
            rewritten,
            originalIntent,
            transformedIntent,
            false,
            "Normalization and rewrite accepted");
}
```

The `IntentExtractor`, `TextNormalizer`, `QueryRewriter`, and `IntentComparator` interfaces are illustrative application-defined components. The code focuses on workflow logic and does not represent a Spring AI API that compiles as-is.

If `clarificationRequired` is `true`, the application should ask the user for clarification before retrieving, or fall back to the original question if policy permits. You should not silently use a transformed query when the checker detects that the meaning changed.

### 7.3. Integrating with QueryTransformer

When using Spring AI's `QueryTransformer` abstraction, you can organize a dedicated transformation component:

```java
public class IntentPreservingTransformer {

    private final QueryTransformer delegate;
    private final IntentExtractor intentExtractor;
    private final IntentComparator intentComparator;

    public IntentPreservingTransformer(
            QueryTransformer delegate,
            IntentExtractor intentExtractor,
            IntentComparator intentComparator) {
        this.delegate = delegate;
        this.intentExtractor = intentExtractor;
        this.intentComparator = intentComparator;
    }

    public Query transform(Query original) {
        Query transformed = delegate.transform(original);

        QueryIntent before =
                intentExtractor.extract(original);
        QueryIntent after =
                intentExtractor.extract(transformed);

        if (!intentComparator.preservesRequiredFields(before, after)) {
            return original;
        }

        return transformed;
    }
}
```

This code illustrates the idea of wrapping a transformer. Constructors, the `Query` type, history extraction methods, and how transformers are composed should be checked against your Spring AI version. In some versions, a transformer can be wired into `RetrievalAugmentationAdvisor`; in other versions, configuration or abstraction names may change.

If using a chat-model-based rewriting transformer, the prompt should instruct it to:

- Rewrite only to clarify phrasing and resolved references.
- Preserve negations, conditions, numbers, units, dates, and versions.
- Avoid adding entities or premises not present in the question or context.
- Preserve the request type: inquiry, verification, comparison, listing, or explanation.
- Return a clarification-needed state if multiple reasonable interpretations exist.
- Avoid answering the question during the rewriting step.

## 8. Distinguishing User Intent from Security Constraints

A question might ask to “find all documents for tenant B”, while the logged-in user only has permission to access tenant A. The user's intent and the permitted data access scope are two different pieces of information.

- **Intent:** what the user wants to clarify or search for.
- **Authorization scope:** the data scope the server permits the user to access.

Do not rewrite the question to pretend the user asked about tenant A. Keep the original intent to respond honestly, while building the retrieval filter according to actual permissions. If the request exceeds permissions, the application must deny it or explain the permitted scope according to policy.

Similarly, do not let query rewriting inject tenants, roles, permissions, or filters into the question text and treat that as security control. Filters must be constructed on the server from the authenticated identity and applied before document content enters the prompt.

## 9. Handling Cases Where Intent Cannot Be Preserved With Certainty

Not every question has a single unambiguous rewrite. Some situations require halting transformation:

| Situation | Example | Action |
|---|---|---|
| Pronoun with multiple candidate referents | “Does it support that?” after mentioning two models | Ask which model the user is referring to |
| Missing scope | “What is the retention period?” when multiple data types exist | Ask for the data type or point out the unclear scope |
| Ambiguous date | “03/04” with unclear format | Keep as-is and ask for confirmation |
| Unknown terminology | Internal acronym missing from the glossary | Keep the term as-is; optionally create a supplementary query |
| Question containing an unconfirmed assumption | “Why does the new policy allow data sharing?” | Search for evidence confirming the premise before explaining |
| Conflicting conditions | “Production only, but exclude production” | Ask for clarification of the conflict |
| Comparison question | “How is A better than B?” | Keep both A, B, and the comparison criteria if present |

When clarification is needed, the follow-up question should focus on the missing field. Do not ask the user to repeat everything that is already clear.

## 10. Evaluating Intent Preservation

Embedding similarity between the original question and the rewritten question is not sufficient to prove they share the same intent. Two sentences can be semantically close while differing by a single negation word or a critical timestamp.

You should build an evaluation dataset containing original questions, transformed queries, and labels for semantic fields that must be preserved.

### 10.1. Evaluation Criteria

| Criterion | Check Question | Error Example |
|---|---|---|
| Intent preservation | Is the request type preserved? | Comparison changed into summary |
| Entity preservation | Is the entity preserved? | Logs changed into customer records |
| Polarity preservation | Are negation and affirmation preserved? | “Must not” turned into “may” |
| Constraint preservation | Are conditions and exceptions still present? | Dropped “only when verified” |
| Temporal preservation | Are dates, points in time, and temporal relations preserved? | “Before date” turned into “from date” |
| Numeric preservation | Are numbers, units, and limits preserved? | 30 days turned into 30 hours |
| Scope preservation | Are tenant, product, environment, and version accurate? | Production turned into staging |
| Format preservation | Is the requested output preserved? | Comparison table turned into a paragraph |
| Clarification behavior | Does the system detect ambiguity? | Picking one of two entities automatically |

You can measure the preservation rate per field, the detection rate for queries requiring clarification, and the rate of critical mistransformations. Do not collapse all fields into a single average score because dropping a negation or using the wrong tenant has a far greater impact than punctuation errors.

### 10.2. Evaluating Impact on Retrieval

After checking the transformation, measure its impact on retrieval:

- Recall@k and Precision@k on the same question set.
- MRR or nDCG to check the ranking position of key evidence.
- Rate of retrieving the wrong entity, wrong version, or wrong scope.
- Rate of questions with available evidence that were missed after rewriting.
- Number of sub-queries and overhead introduced by expansion.

Compare at least three configurations: the original question, surface-form normalization only, and query rewriting. Keep the embedding model, index, top-k, filters, and metrics fixed so you know the impact comes from query transformation.

### 10.3. Inspecting the Final Answer

A correctly rewritten query still does not guarantee a correct answer. You also need to evaluate:

- Correctness: is the answer accurate according to the authoritative source?
- Groundedness: are claims supported by the retrieved passages?
- Completeness: are conditions and exceptions preserved?
- Citation accuracy: do the citations properly support the claims?
- Abstention quality: does the system stop when information is insufficient?

For each failure case, record the original question, transformed query, extracted intent, retrieval results, and answer to pinpoint which step introduced the error.

## 11. Observing and Versioning Transformers

In production, store enough information to reproduce transformation decisions:

- Original question or a secure reference to the protected record.
- Query after normalization and after rewriting.
- Version of the terminology glossary and normalization profile.
- Name and version of the chat model used for rewriting, if any.
- Prompt version and transformer configuration.
- Intent fields before and after transformation.
- Status: accepted, unchanged, or clarification-required.
- Number of sub-queries, latency, and cost of the transformation step.

Do not log sensitive content if unnecessary. You can store IDs, hashes, or masked records depending on audit requirements. Log access permissions and retention periods must follow the application's data policy.

When changing a prompt, model, or terminology glossary, re-run the evaluation suite. A new model might produce more natural phrasing while changing how negations, terminology, or ambiguous questions are handled. Do not reuse old calibration or benchmark results without re-verification.

## 12. Checklist Before Sending a Query to Retrieval

- [ ] The original question is retained for auditing and comparison.
- [ ] Request type and entity are clearly identified.
- [ ] Negations, quantifiers, conditions, and exceptions are preserved.
- [ ] Numbers, units, dates, and versions are not altered.
- [ ] Tenant, environment, and business scope are not guessed.
- [ ] Conversational references are resolved only when there is a single clear referent.
- [ ] Query expansion does not introduce unconfirmed premises.
- [ ] The transformed query is compared against the original intent.
- [ ] Ambiguous or conflicting cases trigger a request for clarification.
- [ ] Security filters are built separately from the server-side authenticated identity.
- [ ] An evaluation dataset exists to check intent preservation and retrieval quality.
- [ ] Transformer version, prompt, and configuration are logged.

Effective query normalization helps retrieval understand the question more clearly while still finding documents for what the user actually wants to know. By retaining the original question, preserving critical constraints, checking transformation results, and proactively asking when ambiguous, a Spring AI pipeline reduces the risk of finding the right documents for the wrong question and produces better-grounded answers.

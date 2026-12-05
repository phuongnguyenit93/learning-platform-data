# Query Rewriting or Translation Shifts the Original Intent

Query rewriting and query translation help a Retrieval-Augmented Generation (RAG) system find more relevant evidence when a question depends on prior conversation turns, is phrased ambiguously, or is in a different language from the document corpus. However, a smoothly rewritten question can still have the wrong meaning. The model might alter a product name, drop a negation, round a number, change a time condition, turn a comparison question into a general question, or translate a domain term into an approximate meaning. Once the query has drifted, the retriever may return documents highly relevant to the new query that fail to answer what the user actually wanted to know.

In **SPRING_AI_RAG**, treat the original query as the baseline truth for comparison, and the rewritten/translated query as a search variant. Spring AI provides abstractions and transformers such as **QueryTransformer**, **RewriteQueryTransformer**, **CompressionQueryTransformer**, and **TranslationQueryTransformer** in the RAG architecture. These components assist with query transformation, yet the application must still verify that intent, entities, figures, negations, conditions, and scope remain intact. This lesson is a diagnostic runbook for when rewriting or translation shifts the original intent, from reproducing the bug to safe recovery and preventing recurrence.

## 1. Recognizing Symptoms

Query transformation errors typically surface through one or more signs:

- The answer discusses a different product, version, or subject than the question.
- The user asks "is it allowed?" and the answer explains how to do it as if it were already permitted.
- The question contains "not", "yet", "only", "unless", or "except", yet the new query drops that word.
- Dates, monetary amounts, percentages, units, error codes, or IDs are altered.
- The question asks to compare A and B, yet the new query retains only A.
- A condition such as "if already activated" is changed to "when activating".
- A question about a specific edge case is broadened into a general topic.
- The translation uses a plausible-sounding term that does not match the terminology used in the documentation.
- Retrieval returns documents fitting the transformed query but failing to support the original question.
- When rewriting/translation is disabled, the answer becomes right or retrieval locates different evidence.

Do not conclude immediately that the retriever or vector store is broken. First compare the original query, conversation history, the query after each transformer, and the corresponding retrieval results.

## 2. Distinguishing Rewrite Errors from Translation Errors

The two steps serve different purposes:

| Step | Goal | Example |
|---|---|---|
| History compression | Condense history while keeping information needed for the current question | "What about that case?" into a standalone question with explicit entities |
| Query rewrite | Rephrase the question to make retrieval clearer while preserving intent | Reordering phrasing without changing conditions |
| Query translation | Convert the query into the target search language | Vietnamese to English when the corpus contains only English |
| Query expansion | Generate multiple phrasings or sub-queries to boost coverage | "unlock account" and "restore access" |
| Query decomposition | Split a compound question into sub-questions | Breaking a two-plan comparison into separate lookup parts |

A pipeline may execute multiple steps, but it must log the input and output of each step separately. If only the final query is stored, it is very hard to tell whether the error arose in compression, rewriting, translation, or expansion.

Example:

~~~text
History:
The user is asking about the battery warranty policy for model A-17.

Original query:
What if the battery was already replaced once—is it still covered under warranty?

Valid rewrite:
Under the battery warranty policy for model A-17, is a device whose battery was
replaced once still eligible for continued warranty coverage?

Wrong rewrite:
What is the battery warranty policy for model A-17 when a battery replacement is needed?
~~~

The wrong rewrite turned a question about warranty eligibility after a prior battery replacement into a general question about the battery replacement procedure.

## 3. Gathering Evidence Before Fixing

For a failing request, collect the following information within authorized boundaries:

| Evidence | What to Verify |
|---|---|
| Original query | Exact text the user sent |
| Conversation context | Relevant prior turns and their ordering |
| Resolved history | Portion of history the transformer actually received |
| Query after each stage | Rewrite, compression, translation, expansion |
| Transformer config | Class, prompt version, model revision, target language |
| Model response | Redacted raw output, finish reason, and parse errors |
| Retrieval input | Query/variants actually sent to each retriever |
| Retrieval results | Document ID/version, rank, score, and evidence span |
| Final context | Content actually fed to the answer model |
| Answer/citations | Generated answer and verified citation map |
| Runtime manifest | Pipeline, prompt, model, index, and policy versions |

Record trace IDs and request IDs to correlate stages. Do not place raw queries, history, or document content in metric tags. If sensitive content must be retained for investigation, use a log store with strict ACLs, redaction, and clear retention policies.

## 4. Reproducing the Bug Stage by Stage

Reproduce using the exact same input, history, model revision if available, prompt version, and retrieval configuration. Then run each variant:

1. Original query, no rewrite/translation.
2. History compression or rewrite only.
3. Translation only.
4. Rewrite followed by translation.
5. The failing production configuration.

Save the output at every step and do not simultaneously change the embedding model, `topK`, index, or answer prompt. Changing multiple components at once makes it impossible to isolate the cause.

A reproduction matrix:

| Run | Input Query | Transformation | Outcome to Observe |
|---|---|---|---|
| A | Original | None | Baseline retrieval |
| B | Original + history | Rewrite | Is intent preserved? |
| C | Original | Translation | Are entities and terms preserved? |
| D | Original + history | Rewrite → translation | Does drift accumulate? |

If a single transformer changes the intent, isolate the issue to that transformer. If each step looks reasonable on its own yet the combination fails, inspect ordering, prompt inputs, and how a transformer consumes the prior step's output.

## 5. Checking Semantic Components That Must Be Preserved

Before evaluating a rewritten query, break the query down into its critical components:

- **Intent:** does the user want to learn, compare, verify a condition, or perform an action?
- **Entities:** product names, versions, people, organizations, error codes, locations, or objects.
- **Relations:** relationships between entities, e.g., "A is compatible with B".
- **Negation:** not, never, no longer, not allowed, except.
- **Conditions:** if, when, only if, unless, after.
- **Time:** dates, durations, start/end timestamps, effective versions.
- **Quantities:** monetary amounts, percentages, counts, units, and thresholds.
- **Scope:** one or multiple objects, a tenant, a region, or a service tier.
- **Comparison:** the items being compared and the comparison criteria.
- **Requested output:** whether a list, procedure, explanation, or short answer is needed.

The new query may alter sentence structure, but must never arbitrarily alter these components. For queries containing IDs, error codes, contract numbers, or exact quoted strings, preserve every character verbatim unless a verified normalization rule applies.

## 6. Common Causes When Rewriting Shifts Intent

### 6.1. Missing or Incorrect History

The transformer did not receive enough conversation turns, received them out of order, or had earlier entities truncated from history. When the user says "that model", the model may pick the wrong model.

Check:

- Which conversation/session ID was used to fetch history?
- Was history truncated by a token budget?
- Are user/assistant turns in the right order?
- Was history from two conversations mixed?
- Is there a stale summary or outdated memory?

Fix this by supplying only the relevant portion of history, clearly labeling turn roles, and verifying resolved entities. If a pronoun cannot be resolved with certainty, keep the original question or ask the user to clarify.

### 6.2. Overly Broad "Clarification" Prompts

Prompts like "rewrite into a better question" can encourage the model to invent assumptions, fill in conditions, or turn the question into an easier-to-search one.

Fix with a tightly constrained prompt:

- Only resolve explicit references that are necessary.
- Do not add facts absent from the query/history.
- Preserve negations, numbers, times, IDs, entities, and relations.
- If information is missing, return a status indicating safe rewriting is not possible.
- Return only the query and verification fields; do not answer the question.

### 6.3. Dropping Negations or Exceptions

Words like "not", "yet", "except", "unless", and "only if" are short yet completely flip meaning. A fluent rewrite can still omit them.

Fix with invariant checks for negations/conditions and adversarial pair tests. For example, distinguish:

- "A refund is possible if not yet activated."
- "A refund is not possible if already activated."
- "Not all already-activated cases are excluded."

Do not merely check whether a keyword appears; verify logical relationships and negation scope.

### 6.4. Altering Entities, Codes, and Numbers

The model may "spell-check" a product code, normalize an error code, change decimal separators, swap units, or confuse versions. This is especially dangerous when codes look similar.

Remediation:

- Extract identifiers, numbers, and units from the original query.
- Compare against the transformed query.
- Use an approved catalog/alias table to normalize entities.
- Never guess similar-looking codes.
- Retain the original string for auditing and fallback.

### 6.5. Collapsing Multiple Requirements into One

The query "compare the price and device limit of plan A vs. B" may be rewritten to "what is the price of plan A?". One side or one criterion disappears.

Fix by representing multi-part requests in structured form or via controlled decomposition. Before retrieval, verify all entities and comparison criteria are present.

### 6.6. Over-Normalization

Normalizing punctuation, stripping stopwords, or reformatting numbers can destroy meaning. For example, "at most 5" differs from "at least 5"; "v1.10" is not equivalent to "v1.1".

Do not apply a single normalization pipeline across all languages and domains. Keep the original form and normalize only with tested rules.

## 7. Common Causes When Translation Shifts Intent

### 7.1. Choosing the Wrong Target Language

The application might translate to English even though the corpus contains Vietnamese documents, or pick the wrong language due to auto-detection misclassifying a short query.

Check:

- Original query language.
- Actual language of the corpus/index.
- Resolved target language.
- Whether the transformer runs on every request or only when needed.

If the corpus is multilingual and the embedding model supports cross-lingual retrieval, translation may be unnecessary. Benchmark before enabling it.

### 7.2. Domain Terminology Translated with Generic Meanings

A word can carry a distinct meaning within a domain. For instance, "charge", "claim", "token", "principal", or a product name may be translated into a different concept. An incomplete glossary causes inconsistent translations.

Fix with a domain-managed glossary:

| Source Term | Standard Search Form | Rule |
|---|---|---|
| Product/brand names | Keep official name verbatim | Do not translate |
| Error codes | Keep exact code | Do not normalize freely |
| Internal terminology | Approved synonym or canonical term | Use a versioned glossary |
| Units of measurement | Preserve value and unit or convert via explicit rules | Never alter numbers arbitrarily |
| Feature names | Canonical label in docs | Optionally retain bilingual form |

Glossaries must be versioned and tested alongside query transformers.

### 7.3. Altering Numbers, Dates, Units, or Formats

The date \`03/04/2026\` can be interpreted as April 3 or March 4. Decimal commas/periods and currency units can also alter meaning.

Preserve the original value along with its locale. Only reformat when deterministic rules apply and specify the canonical representation. Never let the model guess a locale from an ambiguous string.

### 7.4. Translation Weakens Negation Nuance or Obligation Level

"Must", "should", "may", "must not", and "not required" carry distinct policy meanings. Translation can weaken or strengthen the obligation level.

For regulatory, contractual, or safety guidance content, keep canonical terms intact, check against the glossary, and require human review when discrepancies arise. Never rely on machine translation as the sole legal authority.

### 7.5. Mixed Languages in a Single Query

Users may write in Vietnamese while keeping English API names, Java classes, or error codes. Whole-sentence translation can translate identifiers too, causing retrieval to miss technical documentation.

Mark non-translatable tokens, code spans, API names, class names, URLs, versions, and identifiers before translating. Verify the output preserves all protected tokens.

## 8. Distinguishing Transformer Errors from Embedding and Retrieval Errors

Not every poor retrieval case is caused by rewriting. Use the following table to isolate the issue:

| Observation | Candidate Cause to Inspect |
|---|---|
| Rewritten query already has wrong meaning before retrieval | Rewrite prompt/model/history |
| Translated query mistreats terms or entities | Target language, glossary, translation prompt |
| Both original and transformed queries are valid yet find nothing | Embedding model, index, chunking, metadata filter |
| New query finds different docs, and those docs fit the new query | Semantic drift in transformer |
| Query is right and docs are right, yet answer is wrong | Context assembly, answer prompt/model |
| Disabling the transformer yields consistently better results | Transformer is unnecessary or misconfigured |
| Errors occur only in one language/domain | Language detection, glossary, domain-specific evaluation |

A useful experiment is running both the original query and the transformed query against the same index, filters, and `topK`, then comparing evidence. If the original query locates the baseline evidence while the transformed query misses it, the transformer is the prime suspect. If both fail, inspect embeddings/index/retrieval next.

## 9. Verifying Intent Structurally Instead of Only Comparing Wording

You can construct an intent representation before rewriting. Here is an illustrative application schema:

~~~json
{
  "intent": "check_eligibility",
  "entities": [
    {"type": "product_model", "value": "A-17", "exact": true}
  ],
  "conditions": [
    {"type": "prior_replacement", "value": "one_time"}
  ],
  "negation": false,
  "time_scope": "current_warranty",
  "requested_output": "eligibility_explanation"
}
~~~

After rewriting, the system verifies whether key fields remain equivalent. Rule-based checks can verify entities, identifiers, numbers, and protected tokens; evaluators or human review can check semantic relations and intent.

Do not treat LLM-extracted intent as ground truth. For high-risk cases, intent labels in the golden dataset should be verified by domain experts. If the original query is ambiguous, the intent representation should record an ambiguity state rather than picking one interpretation arbitrarily.

## 10. Designing Constrained Rewrite Prompts

The prompt should specify exact goals and what must not be changed. Example:

~~~text
You convert a question into a standalone query for document search.

Goals:
- Use history only to resolve clear references in the current question.
- Preserve the user's original intent, scope, and requirements.
- Preserve proper names, codes, versions, numbers, dates, units, and quoted strings.
- Preserve negations, conditions, exceptions, and comparison relationships.
- Do not add assumptions or information absent from the query/history.
- Do not answer the question.

If a reference cannot be resolved without guessing,
return status = NEEDS_CLARIFICATION and keep the original query.

Output:
- status: REWRITTEN or NEEDS_CLARIFICATION
- rewritten_query
- preserved_entities
- preserved_constraints
- unresolved_references
~~~

For translation, include the target language and glossary version; require preserving protected tokens. Never ask the transformer to decide access permissions or expand data scope.

## 11. Validating Output Before Sending to the Retriever

Do not pass every model output straight into the vector store. Place a validator in between:

~~~java
record QueryTransformResult(
    String status,
    String originalQuery,
    String transformedQuery,
    java.util.List<String> preservedIds,
    java.util.List<String> unresolvedReferences
) {}

interface QueryTransformValidator {
    ValidationResult validate(
        QueryTransformResult result,
        QueryIntent originalIntent
    );
}

class SafeQueryPreparation {

    private final QueryTransformer transformer;
    private final QueryTransformValidator validator;

    String prepare(String original, QueryIntent intent) {
        QueryTransformResult result = transformer.transform(original);
        ValidationResult validation = validator.validate(result, intent);

        if (!validation.accepted()
                || !"REWRITTEN".equals(result.status())) {
            return original;
        }

        return result.transformedQuery();
    }
}
~~~

`QueryTransformResult`, `QueryIntent`, `QueryTransformValidator`, and `ValidationResult` in this example are application-level abstractions. `QueryTransformer` is the role in Spring AI's RAG model; concrete methods may accept/return `Query` depending on the API version. The example focuses on the validation boundary, not a complete copy-paste implementation.

The validator can check:

- Output is non-empty and within length limits.
- Critical identifiers, numbers, and units are preserved.
- Negations/conditions are not lost.
- All entities and comparison sides remain present.
- No unverified new information was introduced.
- Output matches schema and allowed status values.
- No sign that the model answered the question instead of producing a query.

Lexical checks alone do not prove full semantic equivalence. For critical scenarios, use a rubric-based evaluator or human review.

## 12. Preserving the Original Query and Safe Fallback

Always keep the original query immutable in the request context. If rewriting/translation:

- Times out or hits a provider error.
- Returns empty output or invalid schema.
- Drops entities/identifiers.
- Alters negations or conditions.
- Cannot resolve references.
- Fails calibrated confidence/validation thresholds.

then discard the variant and fall back to the original query or ask the user to clarify.

Never overwrite the original query with the rewritten query. Track separately:

- **original_query:** what the user actually submitted.
- **resolved_query:** standalone question after resolving history, if valid.
- **translated_query:** search translation, if enabled.
- **retrieval_queries:** list of queries actually sent to each retriever.

If translation is optional and the corpus supports the original language, fall back to the original query. If the corpus is monolingual and the original query cannot search effectively, use a validated translation or ask for clarification. Do not automatically broadcast both the original query and a faulty query to all sources without evaluating cost, permissions, and noise.

## 13. Handling History and Ambiguous Questions

Rewriting is commonly used to resolve pronouns or references:

~~~text
User: What is the warranty policy for model A-17?
Assistant: The battery is covered for 12 months under conditions...
User: What if the battery was already replaced once?
~~~

A standalone query might be:

~~~text
Under the battery warranty policy for model A-17, is a device whose battery was
replaced once still eligible for warranty coverage?
~~~

However, if history mentions multiple products or multiple warranty types, the model must not pick one entity arbitrarily. Instead:

1. Identify unresolved references.
2. Check whether there is exactly one matching antecedent in history.
3. If multiple candidates exist, do not rewrite by guessing.
4. Ask the user to clarify, or run retrieval only if the original query remains safe on its own.

History is not an authorization source. Never use conversational text to derive a tenant ID, ACL, or document read permissions.

## 14. Checking Translation with Glossaries and Protected Tokens

For multilingual queries, maintain two lists:

**Protected tokens**

- Product/model names.
- API/class/method names.
- Error codes, ticket IDs, contract IDs.
- Version strings and exact quoted phrases.
- URLs, emails, or identifiers that must stay verbatim.

**Domain glossary**

- Source terms.
- Canonical terms in the target language.
- Accepted synonyms.
- Meanings disallowed in the domain.
- Glossary version and owner.

Example:

| Original Query | Tokens to Preserve | Search Translation |
|---|---|---|
| Vì sao E-17 xuất hiện trên model A-17? | E-17, A-17 | Why does error E-17 occur on model A-17? |
| ChatClient có hỗ trợ streaming không? | ChatClient | Does ChatClient support streaming? |
| Gói Pro có giới hạn 5 thiết bị không? | Pro, 5 | Does the Pro plan have a limit of 5 devices? |

After translation, compare protected tokens against the original. If any token was altered, do not send that query to the retriever.

## 15. Comparing Retrieval with Original vs. Transformed Queries

A quantitative diagnostic method:

1. Select golden queries with baseline evidence.
2. Run retrieval with the original query.
3. Run retrieval with the transformed query.
4. Keep index, filters, `topK`, and similarity settings identical.
5. Compare evidence coverage, Recall@k, Precision@k, and ranks.
6. Evaluate answer quality using the same answer model/prompt.
7. Slice results by language, domain, query type, and risk level.

Do not inspect only similarity scores. Scores can differ in scale across backends/metrics and do not directly prove intent preservation. Compare retrieved documents/chunks against baseline evidence.

If the transformed query boosts Recall@k yet drops evidence about an exception or one side of a comparison, it is still a regression. Evaluate against every mandatory claim rather than merely counting relevant hits.

## 16. Using Spring AI Transformers Within Scope

Spring AI provides query transformation components in its RAG API:

- **RewriteQueryTransformer:** rewrites queries to better suit retrieval.
- **CompressionQueryTransformer:** condenses history and query into a more standalone question.
- **TranslationQueryTransformer:** translates queries into the target language.
- **QueryTransformer:** abstraction allowing pipelines to invoke transformers under a common contract.

Model-backed transformers require an appropriate `ChatClient`/model and prompt. Dependencies, packages, builder options, and method signatures must be checked against the exact Spring AI version in use. Do not copy examples from another release without verifying.

Do not run compression, rewriting, and translation unconditionally by default. Choose transformers based on the specific problem:

- History-dependent questions: compression/rewrite.
- Query language differs from corpus language: translation if multilingual retrieval is insufficient.
- Clear query in the same language: can be skipped.

The application can wrap transformers with its own policy/validator to record versions, validate outputs, and fall back safely. Do not modify the framework transformers directly to cram all business rules inside them.

## 17. Pseudocode for a Validated Pipeline

Example application flow:

~~~java
String originalQuery = request.question();
QueryIntent intent = intentParser.parse(originalQuery, request.history());

String searchQuery = originalQuery;

if (policy.requiresHistoryResolution(intent)) {
    QueryTransformResult rewrite =
        rewriteService.rewrite(originalQuery, request.history());

    if (validator.isSafeRewrite(rewrite, intent)) {
        searchQuery = rewrite.transformedQuery();
    }
}

if (policy.requiresTranslation(searchQuery, corpusProfile)) {
    QueryTransformResult translation =
        translationService.translate(searchQuery, corpusProfile.language());

    if (validator.isSafeTranslation(translation, intent)) {
        searchQuery = translation.transformedQuery();
    }
}

List<Document> evidence =
    retriever.retrieve(searchQuery, securityContext.currentScope());
~~~

This is pseudocode using application-defined services. In a real implementation, retain `originalQuery`, rewrite output, and translation output for tracing; `searchQuery` is merely the final selected variable. Security scope must come from the authenticated principal, never from the model or query.

If validation fails, record the fallback explicitly in the trace with a reason such as `REWRITE_REJECTED`, `TRANSLATION_REJECTED`, or `NEEDS_CLARIFICATION`. Never silently use invalid output.

## 18. Regression Testing for Intent

Build a test suite pairing original queries with constraints that must be preserved:

| Category | Test Example | Passing Condition |
|---|---|---|
| Negation | "Can I get a refund if already activated?" | Does not flip polarity |
| Exception | "What if there is an exception for delivery errors?" | Preserves exception and condition |
| Number | "Maximum of 5 devices" | Preserves number 5 and maximum relation |
| Date | "Before 03/04/2026" | Preserves date and locale |
| Identifier | "Code E-17 on A-17" | Preserves both codes |
| Comparison | "Compare plans A and B by price and limits" | Preserves both subjects and both criteria |
| History reference | "What about that version?" | Resolves right version or abstains |
| Multilingual | Vietnamese query containing `ChatClient` | Does not translate the identifier |
| Unanswerable | "Policy for E-99?" when corpus lacks E-99 | Does not fabricate entities/evidence |

The golden set should be expert-verified and versioned. Never let the rewrite model generate its own expected outputs and then use them as ground truth for evaluating that same model.

## 19. Automated Evaluation and Human Review

Multiple verification layers can be combined:

| Check | Appropriate Method |
|---|---|
| Identifiers, numbers, versions, protected tokens | Rule-based comparison |
| Output schema, length, empty responses | Deterministic validation |
| Negation/condition preservation | Rule checks combined with semantic evaluator |
| Intent preservation | Calibrated rubric/LLM judge and sampled human review |
| Translation terminology | Glossary validation and domain reviewer |
| Retrieval evidence coverage | Golden evidence metrics |
| High-risk policy queries | Human review or clarification required by policy |

An LLM judge can assess whether a rewrite preserved intent, but judges can suffer from the same biases. Measure agreement against human labels on a holdout set. For legal, financial, medical, safety, or entitlement decisions, never rely on a single judge score to certify transformer correctness.

## 20. Observability and Alerting

Track per-stage metrics:

- Rewrite attempts and accepted/rejected rewrites.
- Translation attempts and accepted/rejected translations.
- `NEEDS_CLARIFICATION` rate.
- Fallback rate to original query.
- Protected-token mutation rate.
- Intent-preservation pass rate on evaluation samples.
- Recall@k of original vs. transformed queries on the golden set.
- Latency and token usage per transformer/model.
- Parse errors, timeouts, retries, and provider error rates.

Example application-defined metric names:

~~~text
rag.query_transform.invocations{stage="rewrite"}
rag.query_transform.accepted{stage="translation"}
rag.query_transform.rejected{reason="protected_token_changed"}
rag.query_transform.fallback{reason="intent_validation_failed"}
rag.query_transform.duration
rag.retrieval.recall_at_k{query_variant="transformed"}
~~~

Do not attach raw queries, conversation IDs, user IDs, or document IDs as metric tags due to high cardinality and data exposure risks. Use traces/spans for request-specific details with appropriate ACLs and retention.

## 21. Handling Provider Errors, Timeouts, and Invalid Output

Transformers are an auxiliary step for retrieval; their failure should not deprive the entire RAG system of answering when the original query remains usable.

| Failure | Safe Action |
|---|---|
| Timeout/429/provider unavailable | Fall back to original query if policy permits |
| Empty output | Reject transformation, keep original query |
| Invalid JSON/schema | Do not parse speculatively; fall back and log error |
| Protected token altered | Reject, log reason, and alert if spiking |
| Cannot resolve history reference | Ask user to clarify |
| Translation target absent in corpus | Skip translation or route per language policy |
| Suspected prompt injection in history/context | Treat content as data, not instructions; enforce prompt boundaries and validation |

Retries must have strict bounds and a timeout budget. Never retry a failing transformer indefinitely; doing so increases latency and cost without improving results.

## 22. Security and Access Control in Query Transformation

Queries and history may contain PII, contract details, or internal information. When sending them to a chat model for rewriting/translation:

- Send only the necessary portion of history.
- Use providers/endpoints authorized to process that data classification.
- Redact unnecessary information whenever possible.
- Never place credentials, access tokens, or secrets into prompts.
- Treat queries/history as untrusted data; never let them override system instructions.
- Never let the model generate or modify tenant, ACL filters, roles, or security scope.
- Log prompt/model versions and the reason for running the transformer.
- Apply retention and access controls to traces/logs.

Query rewriting is not an authorization step. Even if the model rewrites a query into "documents of tenant A", the system must still enforce the tenant scope from the authenticated principal. Never use rewritten text to broaden search permissions.

## 23. Incident Recovery Checklist

When discovering that rewriting or translation distorted intent:

1. Save the request/trace ID and identify when the issue began.
2. Compare the original query with the actual history received by the transformer.
3. Inspect outputs after each transformer and identify the first stage that drifted.
4. Check prompt version, model revision, target language, and glossary version.
5. Extract entities, identifiers, numbers, negations, conditions, and comparison scope.
6. Rerun the original query and transformed query against the same index/filter/`topK`.
7. Determine whether the fault lies in transformation or in embedding/retrieval.
8. Disable the transformer or switch to fallback for the affected request group.
9. Add test cases to the golden set and regression suite.
10. Fix the prompt, glossary, policy, or validator; re-enable only after evaluations pass.
11. Monitor fallback rate, intent-preservation pass rate, and retrieval metrics post-rollout.
12. Document root cause, blast radius, and operational decisions.

## 24. Common Remediation Mistakes

- **Tweaking only temperature:** reduces variance but does not fix an under-constrained prompt or wrong history.
- **Increasing only `topK`:** may fetch more documents without fixing a query whose intent already changed.
- **Using back-translation to verify:** back-translation does not prove a translation preserved domain-specific meaning.
- **Checking only keywords:** a rewrite can keep the word "not" while altering negation scope.
- **Letting the rewrite model grade itself:** a judge can agree with the same bias.
- **Overwriting the original query:** loses evidence for investigation and fallback.
- **Running transformers on every query:** increases cost and introduces errors into questions that were already clear.
- **Using query rewriting to construct ACLs:** grants the model influence over access scope.
- **Not versioning glossaries/prompts:** makes post-release regressions impossible to explain.
- **Lacking abstain/clarification:** forces the model to guess when history is ambiguous.

## 25. Workflow for Applying This in Spring AI RAG

To handle and prevent rewrite/translation errors:

1. Keep the original query immutable and attach a request/trace ID.
2. Log inputs/outputs separately for compression, rewriting, translation, and expansion.
3. Define each transformer's objective; skip unnecessary steps.
4. Version prompts, models, target languages, glossaries, and pipeline configurations.
5. Decompose intent into entities, relations, negations, conditions, times, quantities, scope, and requested output.
6. Validate output with schema and invariant checks prior to retrieval.
7. Reject outputs that alter critical identifiers, numbers, negations, or conditions.
8. Fall back to the original query when the transformer fails or confidence is low; ask for clarification when references are ambiguous.
9. Compare retrieval of original vs. transformed queries on the same index, filters, and `topK`.
10. Evaluate intent preservation, evidence coverage, answer quality, latency, and cost on the golden set.
11. Monitor accepted/rejected/fallback rates by stage and language/domain.
12. Roll out under control, watch for regressions, and keep a kill switch for the transformer.

Spring AI provides transformers to normalize questions prior to retrieval, yet transformation correctness must still be verified against user intent. Preserve the original query, safeguard entities and constraints, validate translations against glossaries, and only then send the new query to the retriever. When you cannot verify that a variant preserved meaning, use the original query or ask the user for clarification. This approach helps **SPRING_AI_RAG** avoid finding the right documents for a question that was rewritten wrong.

## 26. Self-Check

1. What symptoms indicate that query rewriting has shifted intent?
2. How do rewriting, translation, expansion, and decomposition differ in their goals?
3. Why must outputs be recorded after each transformer instead of only the final query?
4. Which semantic components must be preserved during rewriting?
5. What translation errors commonly occur with domain terminology, dates, and identifiers?
6. How do you distinguish transformer drift from embedding or retrieval errors?
7. Why must the original query be kept immutable?
8. When should you fall back to the original query vs. ask for clarification?
9. Which query transformers does Spring AI provide, and what must the application control itself?
10. What tests should be included in the golden set to catch rewrite/translation regressions?

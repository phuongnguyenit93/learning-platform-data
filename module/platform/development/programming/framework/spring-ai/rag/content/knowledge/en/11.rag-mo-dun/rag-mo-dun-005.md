# Combining Multiple QueryTransformers in Sequence

In a Retrieval-Augmented Generation (RAG) application, a user's question is not always suitable to send straight into vector search. The question may depend on previous conversation turns, contain filler words, fail to name the subject being discussed, or be written in a different language from the document repository. If you retrieve using the verbatim question, the system may fail to find evidence even when the needed document is already in the index.

Spring AI provides the `QueryTransformer` abstraction to transform a question before the retrieval step. Each transformer performs a specific task such as clarifying the question from conversation history, rewriting the query, or translating it into the language of the knowledge base. When combining multiple transformers, execution order determines the data each step receives and the quality of the final query.

This lesson belongs to the **Modular RAG** chapter of the **SPRING_AI_RAG** module. The module teaches how to build Retrieval-Augmented Generation applications with Spring AI, combining document loading and splitting, embeddings, vector stores, retrieval, and context augmentation for language models. It emphasizes evaluating answer quality, citation, data protection, pipeline observability, and cost optimization.

After this lesson, you will be able to:

- Explain the role of `QueryTransformer` in Spring AI's retrieval pipeline.
- Distinguish between compression, rewrite, and translation query steps.
- Design the execution order of multiple transformers based on search goals.
- Create a sequential orchestrating transformer and integrate it into the RAG flow.
- Preserve the original question, conversation history, and required metadata.
- Evaluate retrieval quality, latency, cost, and error handling of a transformer chain.

## 1. Why Multiple QueryTransformers?

A natural question may not yet be a good query for a vector store. For example, a user asking about Contract A continues with "What about the exclusion conditions?". The second question lacks a subject and depends on prior context. If sent verbatim to the vector store, the results may not mention Contract A at all.

Common issues include:

- **Missing context:** pronouns like "it", "that", or "this case" need resolution from conversation history.
- **Long questions or unnecessary parts:** pleasantries, off-topic remarks, or multi-turn chatter can dilute retrieval content.
- **Suboptimal phrasing:** conversational questions may need rewriting into clear queries focused on key concepts and entities.
- **Language mismatch:** users ask in Vietnamese while the document repository is indexed in English, or vice versa.
- **Inconsistent terminology:** users use informal names while documents use domain-specific terms.

Each issue may require a different transformation. A multi-transformer pipeline breaks the work into small steps that can be tested and changed independently.

## 2. QueryTransformer in Spring AI

`QueryTransformer` is an abstraction that takes a `Query` and returns a transformed `Query`. `Query` can carry the query text along with contextual information needed by subsequent steps, depending on the Spring AI version.

Conceptually:

```text
Initial Query
    -> First QueryTransformer
    -> Second QueryTransformer
    -> Third QueryTransformer
    -> Transformed Query
    -> DocumentRetriever / VectorStore
```

Each transformer reads the output of the previous step and produces the input for the next step. Therefore, a transformer chain is an ordered pipeline, not a set of independent transformations running simultaneously on the initial question.

Spring AI provides built-in transformers commonly used in RAG:

| Transformer | Goal | Transformation example |
|---|---|---|
| `CompressionQueryTransformer` | Combines the current question with relevant history to create a concise, standalone query | "What about the exclusion conditions?" → "What are the liability exclusion conditions in Contract A?" |
| `RewriteQueryTransformer` | Rewrites the question to improve retrieval effectiveness | "When does it apply?" → "Applicable cases for liability exclusion clauses of Contract A" |
| `TranslationQueryTransformer` | Converts the query to a target language | Vietnamese question → English query to search an English document repository |

Class names, builders, and configuration options may change across Spring AI releases. Use the exact version managed by your project's BOM and verify against its corresponding API.

## 3. Understanding Each Step Before Chaining

### 3.1. CompressionQueryTransformer

The query compression transformer focuses on creating a standalone question from the current question and relevant conversation history. The goal is to retain the necessary intent and entities while dropping conversational parts not needed for retrieval.

Example:

```text
Previous turn:
User: What does Contract A specify regarding supplier liability?
Assistant: Clause 8 describes liability and exceptions.

Current turn:
User: What about exclusion cases?

Query after compression:
What are the supplier liability exclusion cases in Contract A?
```

Compression is helpful when the question depends on history. If the question is already clear and standalone, the transformer may add little benefit while still incurring an extra chat model call.

### 3.2. RewriteQueryTransformer

The rewrite transformer rewrites the query to better match search goals. It can clarify terminology, remove unnecessary words, and rephrase the question to focus on the target content.

Example:

```text
Before rewrite:
I want to know if the supplier has to bear liability in every case.

After rewrite:
Limitations of liability and liability exclusion cases for the supplier.
```

Rewriting must preserve intent, entities, scope, and critical constraints. A shorter query is not necessarily better if it drops timeframes, product names, contract types, or exception conditions.

### 3.3. TranslationQueryTransformer

The translation transformer translates the query into a target language to match the language of the corpus or embedding model. For example, a user asks in Vietnamese while technical documentation is indexed in English.

```text
Before translation:
Các trường hợp miễn trừ trách nhiệm của nhà cung cấp trong hợp đồng A là gì?

Target language: English

After translation:
What are the supplier's liability exclusions under Contract A?
```

Only translate when there is a clear reason. If the embedding model has strong multilingual support and the repository contains multiple languages, keeping the original question may yield better results. Translating legal, medical, or technical terms can also alter meaning without a glossary or domain rules.

## 4. Choosing Transformer Order

The order must reflect data dependencies between steps. For a conversational assistant querying a monolingual document repository, a reasonable sequence is usually:

1. **Compression:** resolve pronouns, entities, and context from conversation history.
2. **Rewrite:** optimize the phrasing of the standalone question for retrieval.
3. **Translation:** convert the clarified query into the repository's language if needed.

```mermaid
flowchart TD
    A[Current question and history] --> B[CompressionQueryTransformer]
    B --> C[RewriteQueryTransformer]
    C --> D{Repository in another language?}
    D -->|Yes| E[TranslationQueryTransformer]
    D -->|No| F[Keep current language]
    E --> G[Final Query]
    F --> G
    G --> H[DocumentRetriever / VectorStore]
```

This example places translation last so earlier transformers work with the clarified question in the user's language before converting to the index language. However, this is not a mandatory order for every system.

| Scenario | Suitable order | Reason |
|---|---|---|
| Conversational follow-up, English corpus | Compression → Rewrite → Translation | Clarify intent first, optimize query, then translate |
| Standalone question, same-language corpus | Rewrite | Avoid cost of compression or translation |
| Rewrite model performs better in corpus language | Compression → Translation → Rewrite | Translate first so rewriting happens in target language |
| Multilingual corpus and strong multilingual embeddings | Compression → Rewrite | Translation may not be needed |
| Short, clear question with standard terminology | Skip transformers | Avoid unnecessary transformation |

Do not apply all transformers by default. Picking only the needed steps typically reduces latency, cost, and the risk of semantic drift.

## 5. Why Order Cannot Be Swapped Arbitrarily

Transformers are non-commutative. That is:

\[
T_2(T_1(q)) \neq T_1(T_2(q))
\]

Where `q` is the initial query, and `T1` and `T2` are two transformers. Results can differ because each transformer receives different input.

For example, if you translate "What about the exclusion conditions?" before compression, the translation transformer still does not know whether "exclusion conditions" refers to Contract A or another topic. Compressing first supplies the missing entity; translating afterward has enough information to translate accurately.

Conversely, if the rewrite model only handles terminology well in the corpus language, translating before rewriting may produce better results. Therefore, decide based on model characteristics, data language, and an evaluation question set.

## 6. Creating a Sequential Orchestrating Transformer

To guarantee transformers are invoked in the exact intended order, you can write an orchestrating class implementing `QueryTransformer`. This class accepts a list of steps and passes the output of each step to the next.

```java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.QueryTransformer;

public final class SequentialQueryTransformer implements QueryTransformer {

    private final List<QueryTransformer> steps;

    public SequentialQueryTransformer(List<QueryTransformer> steps) {
        if (steps == null || steps.isEmpty()) {
            throw new IllegalArgumentException(
                "At least one QueryTransformer is required");
        }

        this.steps = List.copyOf(steps);
        this.steps.forEach(Objects::requireNonNull);
    }

    @Override
    public Query transform(Query query) {
        Query current = Objects.requireNonNull(query, "query");

        for (QueryTransformer step : steps) {
            current = Objects.requireNonNull(
                step.transform(current),
                "QueryTransformer must not return null");
        }

        return current;
    }
}
```

Characteristics of the orchestrator class:

- Preserves transformer order according to the provided list.
- Passes the entire `Query` to the next step, rather than just a standalone text string.
- Rejects an empty list or a transformer returning `null` so configuration errors surface early.
- Does not decide the order itself; application configuration is responsible for choosing the right order.

The example assumes the `QueryTransformer` API of the release in use has a `transform(Query)` method returning `Query`. Check the package and method signature for the Spring AI version in your project.

## 7. Initializing Built-in Transformers

Transformers backed by a chat model typically require a `ChatClient.Builder` to make model calls. They can be created in Spring configuration:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.QueryTransformer;
import org.springframework.ai.rag.transformer.CompressionQueryTransformer;
import org.springframework.ai.rag.transformer.RewriteQueryTransformer;
import org.springframework.ai.rag.transformer.TranslationQueryTransformer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class QueryTransformerConfiguration {

    @Bean
    QueryTransformer sequentialQueryTransformer(
            ChatClient.Builder chatClientBuilder) {

        QueryTransformer compression = CompressionQueryTransformer.builder()
            .chatClientBuilder(chatClientBuilder)
            .build();

        QueryTransformer rewrite = RewriteQueryTransformer.builder()
            .chatClientBuilder(chatClientBuilder)
            .build();

        QueryTransformer translation = TranslationQueryTransformer.builder()
            .chatClientBuilder(chatClientBuilder)
            .targetLanguage("English")
            .build();

        return new SequentialQueryTransformer(
            List.of(compression, rewrite, translation));
    }
}
```

This example illustrates chaining three transformers in the order Compression → Rewrite → Translation. Keep `translation` only when the corpus or embedding setup requires English as the target language. Builder options may vary by release; some versions may require configuring a prompt template or additional parameters.

Avoid sharing the same `ChatClient.Builder` in a way that leaks default advisors across flows. If the builder already has advisors, memory, or default options, check how they affect internal transformer calls. You can create a dedicated builder or explicitly configure which components transformers are permitted to use.

## 8. Attaching the Chain to RetrievalAugmentationAdvisor

In Spring AI's modular RAG architecture, `RetrievalAugmentationAdvisor` can orchestrate query transformation and document retrieval. You can supply the sequential chain as a single `QueryTransformer` to the advisor so internal ordering is managed inside `SequentialQueryTransformer`.

Conceptual configuration example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.QueryTransformer;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;

@Bean
RetrievalAugmentationAdvisor retrievalAugmentationAdvisor(
        VectorStore vectorStore,
        QueryTransformer sequentialQueryTransformer) {

    var documentRetriever = VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .build();

    return RetrievalAugmentationAdvisor.builder()
        .documentRetriever(documentRetriever)
        .queryTransformers(sequentialQueryTransformer)
        .build();
}

@Bean
ChatClient ragChatClient(
        ChatClient.Builder chatClientBuilder,
        RetrievalAugmentationAdvisor retrievalAugmentationAdvisor) {
    return chatClientBuilder
        .defaultAdvisors(retrievalAugmentationAdvisor)
        .build();
}
```

This is an illustrative configuration following the Spring AI RAG module API; package names, builders, and `queryTransformers(...)` overloads must be checked against the actual release. The key point is that the advisor receives a `QueryTransformer` with an explicit order and passes its result to `DocumentRetriever`.

If the release in use accepts a list of transformers instead of a single transformer, you can pass the list in the chosen order. When doing so, verify the advisor's semantics: whether elements are invoked sequentially or processed differently. Never rely on declaration order if the API does not guarantee execution order.

## 9. Keeping the Original Question Separate from the Retrieval Query

The transformed query is created to find evidence. It is not necessarily the question to display to the user or the question to use as the final conversation content.

Example:

| Data | Content |
|---|---|
| Original question | "What about exclusion conditions?" |
| Query after compression | "What are the supplier liability exclusion conditions in Contract A?" |
| Query after rewrite | "Supplier liability exclusion cases and conditions under Contract A" |
| Query after translation | "Supplier liability exclusions and applicable conditions under Contract A" |

The application should keep separate:

- `originalQuestion`: the exact question the user sent.
- `retrievalQuery`: the final query after the transformer chain.
- `conversationHistory`: history permitted for the compression step or conversation prompt.
- `retrievedDocuments`: the documents actually retrieved.

When generating the answer, the model needs the original question along with the relevant evidence. Replacing the original question with the translated or rewritten query can make the answer lose nuance or fail to address how the user asked the question. In the modular RAG flow, inspect how the advisor preserves and uses the original query when constructing the final prompt.

## 10. Preserving History and Metadata in Query

A sequential transformer should not merely extract `query.text()` and construct a fresh `Query` if doing so drops history or context. Some transformers need history to disambiguate the question; later steps may need metadata such as tenant, locale, or request ID.

When writing a custom transformer:

- Only modify the text portion that needs transformation.
- Keep history or context if the `Query` API supports it and later steps still need them.
- Never infer tenant, role, or access permissions from question text.
- Never include credentials, sensitive data, or unrelated information in the rewrite prompt.
- When creating a new `Query`, copy the fields that must be retained per the API of your release.

In particular, access permission metadata is not content for a transformer to infer. The backend must construct filters from authenticated identity; QueryTransformer only transforms the search query.

## 11. Selecting Transformers Conditionally Instead of Running All

A pipeline can select transformers based on request characteristics. For example:

| Condition | Step to consider |
|---|---|
| Question contains pronouns or depends on previous turns | Compression |
| Question is long, repetitive, or has unclear search intent | Rewrite |
| Question language differs from monolingual corpus language | Translation |
| Question is clear, corpus is multilingual, and embeddings handle it well | Skip all three |
| Question requires searching multiple independent aspects | Consider query expansion or multiple queries, not just rewriting a single sentence |

Selection conditions should rely on request metadata, locale, corpus traits, or a testable classifier. If using an LLM to decide, constrain the choices and have a clear fallback. Never let a classification step bypass authentication, ACLs, or security controls.

## 12. QueryTransformer vs. QueryExpander and DocumentPostProcessor

Components in the retrieval pipeline serve distinct purposes:

| Component | Input | Output | Role |
|---|---|---|---|
| `QueryTransformer` | One query | One transformed query | Clarifies or optimizes the query |
| Query expander / multi-query | One query | Multiple equivalent or complementary queries | Increases coverage by searching with multiple phrasings |
| `DocumentRetriever` | Query | List of `Document` | Searches documents from a vector store or other source |
| `DocumentPostProcessor` | List of `Document` | Filtered or ranked list of documents | Processes results after retrieval, such as reranking |

Do not confuse running multiple `QueryTransformer` instances sequentially with expanding one question into multiple queries. A transformer chain still typically produces a single final query. If you need higher recall via multiple phrasings, use query expansion or multi-query retrieval by design, then merge and deduplicate results.

## 13. Error Handling and Fallbacks

LLM-backed transformers can encounter timeouts, rate limits, provider errors, or return invalid output. A pipeline must define how to handle each step.

| Scenario | Suggested handling |
|---|---|
| Compression fails | Use the original question if standalone; if history-dependent, flag insufficient context or ask for clarification |
| Rewrite fails | Fall back to the post-compression query or initial query per policy |
| Translation fails | Use the pre-translation query if the embedding model is multilingual; otherwise return an error or route to a backup translation flow |
| Transformer returns empty string | Never send an empty query to the vector store; fall back or return a controlled error |
| Transformer drops critical entities | Detect via rule checks or evaluation; discard transformed output and use a safer query |
| Provider returns 429 or 5xx | Bounded retries with backoff and jitter; avoid infinite retries per step |

Fallbacks should not silently alter meaning. If the final query no longer contains critical entities, timeframes, identifiers, or constraints from the original question, stop or revert to the prior query.

Never use transformers to enforce permissions. Even if every rewrite or translation step succeeds, retrieval must still apply backend tenant filters and ACLs.

## 14. Evaluating Quality per Step and for the Whole Chain

To know whether a transformer chain improves RAG, compare against a baseline without query transformation. Do not evaluate only the final answer, because a good answer can mask unstable retrieval or excessive cost.

### 14.1. Verifying Semantic Fidelity of the Query

- Does the final query preserve the intent of the original question?
- Are entities, proper names, contract IDs, dates, and constraints intact?
- Were pronouns resolved using the right history?
- Does the translation preserve domain terminology?
- Did the query introduce assumptions the user never stated?

### 14.2. Evaluating Retrieval

- `Recall@k`: is the required evidence within the top-k?
- `Precision@k`: are returned results relevant?
- `MRR` or `nDCG`: are relevant documents ranked highly?
- Empty-result query rate and rate of queries returning wrong-version documents.

### 14.3. Evaluating System Metrics

- Individual latency of each transformer and total retrieval time.
- Number of chat model calls incurred by compression, rewrite, and translation.
- Input/output tokens and cost per request.
- Error, retry, and fallback rates per step.
- Answer quality, faithfulness, and citation accuracy.

A transformer should only remain in the pipeline if retrieval or answer improvements justify the latency, cost, and risk of query distortion.

## 15. Observing the Pipeline Without Exposing Sensitive Data

To investigate retrieval outcomes, attach a trace ID and record status across each step:

```text
requestId
  originalQueryHash
  compression: success, duration, outputLength
  rewrite: success, duration, outputLength
  translation: success, duration, targetLanguage
  retrieval: resultCount, topK, duration
  generation: duration, inputTokens, outputTokens
```

In development environments, you can store query text before and after each step on non-sensitive test datasets. In production, prefer logging IDs, hashes, lengths, languages, durations, and error codes. If storing content is needed for debugging, ensure justification, access controls, retention limits, and proper masking mechanisms.

Do not log full conversation history or prompts with personal info by default. A compressed query may contain information from several earlier turns; apply the same data protection policies as for raw conversation data.

## 16. End-to-End Example: Contract Lookup Assistant

Suppose a user is asking about Contract A while the knowledge base contains contract documents in English.

**Conversation:**

```text
User: What does Contract A say about supplier liability?
Assistant: The contract includes clauses on liability limits and exception cases.
User: What about exclusion conditions?
```

The pipeline can execute:

1. `CompressionQueryTransformer` uses the current question and relevant history to form a standalone question: "What are the supplier liability exclusion conditions in Contract A?".
2. `RewriteQueryTransformer` focuses the query on concepts likely to appear in the documents: "Supplier liability exclusions and conditions under Contract A" if rewrite is configured for the target language, or produces a clearer Vietnamese query prior to translation.
3. `TranslationQueryTransformer` translates the final query into English if the rewrite step has not already done so and the corpus requires English.
4. `DocumentRetriever` searches for matching passages of Contract A in the vector store.
5. The chat model receives the original question alongside the retrieved evidence passages to answer.

In production, verify that the final query still retains Contract A's identifier and the "exclusion conditions" scope. If a transformer drops the contract ID or switches the subject from supplier to customer, retrieval results may be wrong even though the query sounds natural.

## 17. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Every transformer runs on the original question | Later transformers receive the output of earlier transformers in a sequential chain |
| Changing order does not affect results | Transformations are generally non-commutative; different inputs produce different outputs |
| More transformers is always better | Each step can add latency, cost, and risk of semantic drift |
| Compression and rewrite are the same | Compression mainly resolves conversational context; rewrite optimizes phrasing for retrieval |
| Translating the query always improves search | Multilingual embeddings or multilingual corpora may not need translation |
| The transformed query replaces the user's question | The transformed query serves retrieval; keep the original question for conversation and answering |
| QueryTransformer handles authorization | ACLs and tenant filters must be enforced by the backend before documents enter context |
| A transformer chain equals multi-query | A chain typically yields one final query; multi-query generates multiple queries to boost coverage |

## 18. Implementation Checklist

- [ ] Identified the exact issue to solve: conversational context, phrasing, or language mismatch.
- [ ] Selected appropriate transformers rather than enabling all by default.
- [ ] Designed order based on each step's input data dependencies.
- [ ] Verified each transformer receives the output from the previous step.
- [ ] Preserved the original question and necessary history.
- [ ] Retained critical entities, identifiers, dates, and constraints.
- [ ] Configured target language matching the corpus and embedding model.
- [ ] Integrated the chain into the retrieval advisor or orchestration flow matching your Spring AI version.
- [ ] Configured timeouts, bounded retries, and fallbacks for each step.
- [ ] Enforced ACLs and tenant filters from the backend, independent of query transformation.
- [ ] Measured Recall@k, Precision@k, MRR/nDCG, latency, tokens, and cost.
- [ ] Ensured logs and traces do not leak conversation history or sensitive content.

Combining multiple `QueryTransformer` instances helps prepare a better search query before retrieval, but effectiveness depends on the order and quality of each transformation. A chain typically starts with compression to resolve context, followed by rewrite to optimize the query, and finally translation if the corpus requires a target language. Keep the original question, inspect the query after each step, integrate the chain into Spring AI retrieval, and evaluate using actual retrieval quality and cost.

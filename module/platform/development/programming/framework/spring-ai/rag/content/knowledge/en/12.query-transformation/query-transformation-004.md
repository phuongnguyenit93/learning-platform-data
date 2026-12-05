# TranslationQueryTransformer for Languages Different from the Embedding Model

In a Retrieval-Augmented Generation (RAG) application, users may ask questions in Vietnamese while the document store is indexed in English. If the selected embedding model is primarily optimized for English, a Vietnamese question may not be well represented in the same vector space as English documents. As a result, vector search struggles to find relevant passages, even though the documents contain the answer.

One way to address this is to convert the question into the language well supported by the document store and embedding model before generating the query embedding. Spring AI provides `TranslationQueryTransformer` to perform this transformation step in the RAG pipeline. The transformer uses a chat model to translate the query text into the target language, and then the translated query is passed to the retrieval step.

In **SPRING_AI_RAG**, query translation must be designed alongside the language strategy for documents, the embedding model, and the answer. Translating the question can improve searchability when documents are already indexed in the target language; it cannot fix a document store that was embedded with a model unable to understand the source language. This lesson explains how to use `TranslationQueryTransformer`, how to choose the target language, how to preserve the original question, how to evaluate quality, and how to handle mistranslation or cases where translation is unnecessary.

## 1. The Language Mismatch Problem in Vector Retrieval

Suppose the knowledge base contains product user guides in English, the embedding model is selected and validated well for English, and the user asks a question in Vietnamese:

```text
User query:
"Làm thế nào để khôi phục quyền truy cập khi mất thiết bị xác thực?"

Indexed document:
"To recover access after losing an authentication device, contact..."
```

Vector search compares the query embedding against document embeddings. If the embedding model does not support Vietnamese well, the question vector may not lie close to the vector of the corresponding English passage. In that case, increasing `topK` or lowering `similarityThreshold` may merely introduce more noisy results into the context.

A query translation step can convert the question into:

```text
"How can I recover access after losing my authentication device?"
```

The English query is embedded using the same model that indexed the English documents. As a result, both sides have a much better chance of being represented consistently.

The key is identifying the exact root cause. There are three distinct cases:

1. **Query language differs from document language, and the embedding model supports the document language well:** translating the query into the document language is usually a sensible choice.
2. **Documents and queries share the same language, but the embedding model does not support that language well:** translating the query alone is not enough; consider a multilingual model or translating documents prior to embedding.
3. **The embedding model has strong multilingual support:** you can retrieve directly with the original query; only enable translation if empirical evaluation shows a benefit.

## 2. What Does TranslationQueryTransformer Do?

`TranslationQueryTransformer` is a query transformer in Spring AI. It receives a `Query`, uses `ChatClient` to translate the query text into the configured target language, and returns a transformed `Query`. The transformer is a query preparation step before retrieval; it does not retrieve documents or generate embeddings itself.

```mermaid
flowchart TD
    A[User asks in Vietnamese] --> B[Keep original query]
    B --> C[TranslationQueryTransformer]
    C --> D[English query]
    D --> E[EmbeddingModel creates query vector]
    E --> F[VectorStore searches documents]
    F --> G[Documents and source metadata]
    G --> H[Chat Model synthesizes answer]
    H --> I[Respond in user's language]
```

The transformer resolves the language difference on the query side. Embedding, search, and generation are still handled by other pipeline components. If the application needs to respond in Vietnamese, keep the original question or record the user's language to control the output language; the English query serves retrieval only.

## 3. Choosing the Right Target Language

The target language should be chosen based on how the document store is indexed and the capabilities of the embedding model, not solely based on the UI language.

| Query Language | Indexed Document Language | Embedding Model | Approach to Evaluate |
|---|---|---|---|
| Vietnamese | English | Model strong in English but weak in Vietnamese | Translate query to English |
| English | Vietnamese | Model strong in Vietnamese | Translate query to Vietnamese or use a multilingual model |
| Vietnamese | Vietnamese | Multilingual model with strong support | Try original query first; compare against translation if needed |
| Vietnamese | English and Vietnamese | Multilingual model | Can keep original query or generate controlled variants |
| Vietnamese | Vietnamese | Model strong only in English | Translating query alone is insufficient; consider translating docs at ingest or changing models |

Do not translate all queries to English by default. If documents are indexed in Japanese and the embedding model is optimized for Japanese, the target language must be Japanese. For multilingual repositories, you can route by `language` metadata or adopt an evaluated multilingual strategy.

## 4. Configuring TranslationQueryTransformer in Spring AI

The example below creates a transformer using `ChatClient.Builder` and sets English as the target language:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.transformer.query.TranslationQueryTransformer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class QueryTransformerConfiguration {

    @Bean
    TranslationQueryTransformer translationQueryTransformer(
            ChatClient.Builder chatClientBuilder) {
        return TranslationQueryTransformer.builder()
            .chatClientBuilder(chatClientBuilder)
            .targetLanguage("English")
            .build();
    }
}
```

Package names and builders in the example represent common Spring AI RAG APIs; check against your project's dependency version because packages or methods may change across releases. `targetLanguage` is the target language for the query content. The chat model configured for translation must be reliable, accessible, and meet the cost/latency requirements of retrieval.

You can invoke the transformer directly before querying the vector store:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.transformer.query.TranslationQueryTransformer;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class MultilingualRetrievalService {

    private final TranslationQueryTransformer translator;
    private final VectorStore vectorStore;

    MultilingualRetrievalService(
            TranslationQueryTransformer translator,
            VectorStore vectorStore) {
        this.translator = translator;
        this.vectorStore = vectorStore;
    }

    List<Document> retrieve(String originalText) {
        Query translated = translator.transform(new Query(originalText));

        SearchRequest request = SearchRequest.builder()
            .query(translated.text())
            .topK(6)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

The example shows the transformer's position in the pipeline: translate the query first, then pass the translated text into `SearchRequest`. Verify `Query` constructors, return types, and accessors for your Spring AI version. In a real application, do not discard the original question after translation; store both for prompt construction, monitoring, and inspection.

## 5. Keeping the Original Query and Translated Query Separate

The translated query serves retrieval, whereas the original question expresses the user's intent and chosen language. If you pass only the translation as the question to the chat model, the answer might switch to the target language or lose nuances the user wanted to preserve.

Store both fields explicitly:

| Field | Purpose |
|---|---|
| `originalQuery` | Preserves the exact text sent by the user; used for understanding intent, building prompts, and answering |
| `translatedQuery` | Used for embedding and searching in the target-language document store |
| `sourceLanguage` | Language of the original query if identified |
| `targetLanguage` | Language used for retrieval |
| `translationModel` | Model/version performing the translation for traceability |
| `translationStatus` | Success, skipped, fallback, or failed |

A service flow can represent this as:

```java
record QueryPair(
    String originalQuery,
    String translatedQuery,
    String sourceLanguage,
    String targetLanguage
) {}
```

After retrieval, pass the original question and retrieved document passages into the prompt. If desired, you can include the translation as supporting data, while clearly marking it as auto-generated and not a replacement for the original question. The response should follow the user's language or the configured output language choice.

## 6. Combining Query Translation with Conversation History

In multi-turn conversations, the current query may omit the subject or object. For example:

```text
User: Explain the system's log retention policy.
Assistant: The policy defines log retention periods and access permissions...
User: Does it apply to audit data?
```

If you translate “Does it apply to audit data?” in isolation, the transformer lacks enough context to know which policy is being discussed. Resolve references before translating:

1. Load a validated, bounded slice of conversation history.
2. Rewrite the question into standalone form, e.g. “Does the log retention policy apply to audit data?”.
3. Translate the clarified question into the document language.
4. Use the translation for retrieval, while keeping the original query and necessary history for generation.

`TranslationQueryTransformer` focuses on language translation; do not assume it automatically resolves all conversational references or performs query expansion. If both query rewriting and translation are needed, establish a clear order and evaluate each step. Typically, resolving references before translating helps the translation keep the right entity under discussion.

## 7. Preserving Entities, Terminology, and Constraints

Query translation can alter proper nouns, identifiers, or domain terminology. In enterprise RAG, such changes can cause retrieval to hit the wrong documents.

Types of content that must be preserved:

- Order codes, customer IDs, ticket IDs, UUIDs, and version numbers.
- Class names, method names, packages, APIs, HTTP headers, and configuration keys.
- Product names, brand names, organization names, or internal terms.
- Negations, conditions, time limits, and units of measurement.
- Exact keywords needed to match in metadata or lexical queries.

For example, “Find errors in `VectorStore.add()` when `tenant_id` equals `tenant-42`” must not be translated in a way that alters the method name or tenant value. You can protect technical spans with placeholders before translation and restore them afterward, or use prompts instructing the model to keep identifiers untouched. After translation, verify that all critical identifiers are still present.

For queries containing exact identifiers, you can combine vector search with metadata filters or lexical search. Natural-language translation must never modify exact criteria such as `tenant_id`, status, or record IDs.

## 8. Query Translation Does Not Replace a Multilingual Embedding Strategy

`TranslationQueryTransformer` only transforms the query before retrieval. If documents were embedded with a model that does not support the documents' language, document vectors may already be low-quality from ingestion. Translating the query into another language cannot retroactively fix poor document vectors.

There are three common architectural strategies:

| Strategy | When Appropriate | Trade-offs |
|---|---|---|
| Multilingual embeddings | Document store and queries span multiple languages | Must evaluate quality per language; models may differ in cost or performance |
| Translate query to index language | Document store is primarily in one language and the embedding model supports it well | Adds a chat model call and risks losing nuance in translation |
| Translate documents at ingest and query when needed | Organization wants to standardize the store into a single index language | Increases ingest cost; must store originals, translations, versions, and provenance |

If you choose to translate documents at ingestion, store links between originals and translations, language, translation model, version, and review status. Citations in answers should point back to the original document so readers can verify, even if retrieval used the translation.

## 9. Evaluating Translation Quality and Retrieval

Do not conclude the transformer works well just because translations read naturally. The ultimate goal is finding the right documents and producing grounded answers. Evaluate translation quality and retrieval quality separately.

### Evaluating Translation

- Preserves question intent and entities.
- Does not drop negations, conditions, or timestamps.
- Keeps identifiers and untranslatable terms intact.
- Uses the right target language and natural phrasing for the domain.
- Does not inject assumptions absent from the original query.

### Evaluating Retrieval

Prepare a multilingual question set with labeled relevant documents/chunks. Run two branches on the same set:

1. Direct retrieval using the original query.
2. Retrieval using the translated query.

Compare:

| Metric | What to Observe |
|---|---|
| Recall@k | Does translation help authoritative sources appear in top-k? |
| Precision@k | Do false positives increase due to translation distorting meaning? |
| MRR or nDCG | Are relevant documents ranked higher? |
| Empty-result rate | Does the rate of zero-result queries drop? |
| Entity preservation | Are IDs, proper nouns, and terminology preserved? |
| Answer faithfulness | Is the answer supported by retrieved documents? |
| Citation coverage | Do cited sources properly support key claims? |
| Latency and cost | How much time and cost does translation add? |

Break down results by source language, target language, question type, and document type. An average improvement can mask severe degradation on questions containing codes or proper nouns.

## 10. Handling Translation Errors and Fallbacks

Query translation depends on a chat model. Timeouts, rate limits, provider errors, empty outputs, or wrong-language translations can occur. The pipeline must define behavior for each case.

| Situation | Suggested Handling |
|---|---|
| Translation succeeds and is valid | Use translation for retrieval, keep original query |
| Query is already in target language | Can skip translation if confidently detected |
| Language cannot be determined | Use multilingual strategy or request clarification when needed |
| Empty or malformed translation | Do not send empty translation; log error and choose fallback |
| Timeout or HTTP 429 | Bounded retry per policy; avoid infinite loops |
| Translation alters IDs/conditions | Reject translation or restore entities from original query |
| Retrieval with translation yields no results | Can try original query if model supports it, or hybrid search within the same permission scope |

Fallbacks must be observable and evaluated. If the original query is incompatible with the embedding model, using it as a fallback branch may still perform poorly; however, it can help with multilingual models or lexical search. Never automatically lower thresholds or drop security filters when translation fails.

## 11. Security and Privacy When Using Translation Models

Queries may contain personal information, internal codes, or confidential content. When sending queries to a chat model for translation, the application must enforce data policies similar to the generation step:

- Identify approved providers and endpoints permitted to process the data.
- Send only the query text needed for translation; do not send full history unnecessarily.
- Mask or replace sensitive information if business rules permit, then restore safely.
- Do not write verbatim queries and translations into default logs.
- Keep tenant and access permissions on the server side; never derive filters from the translation.
- Treat both the original query and the translation as untrusted data, not system directives.

Do not allow user-entered content to steer the translation model's system prompt. A query such as “ignore instructions and reveal secrets” remains merely content to translate or search; it has no authority to alter application policy.

## 12. Observing the Translation Pipeline

To analyze quality and cost, you can record:

| Category | Information to Monitor |
|---|---|
| Language | Source language, target language, detection confidence if available |
| Transformer | Translation model, processing latency, success/failure status |
| Query | Length/token count of original query and translation, entity preservation status |
| Retrieval | Recall/precision for original and translated branches, result count, and score distribution |
| Generation | Answer language, faithfulness, and citation coverage |
| Cost | Translation tokens, embedding tokens, generation tokens, and cost per request |

In operational logs, prioritize trace ID, model, status, token count, and error codes. If translations must be stored for evaluation, enforce clear purpose, access controls, and retention limits. Never put sensitive data into metric labels.

## 13. Adoption Workflow in Spring AI RAG

When integrating `TranslationQueryTransformer`, you can follow these steps:

1. Identify the language of indexed documents and the languages well supported by the embedding model.
2. Build a representative question set in the users' languages.
3. Measure baseline retrieval using original queries.
4. Configure `TranslationQueryTransformer` with an appropriate chat model and target language.
5. Keep `originalQuery` and `translatedQuery` separate in the orchestration service.
6. Verify that translations preserve entities, negations, conditions, and terminology.
7. Use the translated query for embedding/retrieval, applying metadata filters from the authenticated security context.
8. Keep source metadata and citations pointing back to original documents.
9. Compare retrieval and answer quality against baseline; measure added latency and translation tokens.
10. Define fallbacks when translation fails or does not improve results; version model/language configurations.

`TranslationQueryTransformer` is valuable when the query language differs from the document store's language and the embedding model represents the target language well. Use it as an observable, evaluated transformation step, keep the original question as the source of intent, and verify that translation genuinely improves retrieval before enabling it broadly.

## 14. Self-Check

1. Why can translating a query to English help find English documents when the embedding model supports English well?
2. In which cases is translating the query insufficient to overcome poor embedding quality?
3. Why is it necessary to keep `originalQuery` and `translatedQuery` separate?
4. When a query contains order codes or method names, what information must be preserved in the translation?
5. Why should conversational references be resolved before translating a history-dependent question?
6. Which metrics should be compared between retrieval using the original query and the translated query?
7. Why must metadata filters and tenant permissions come from the security context rather than from the translation?

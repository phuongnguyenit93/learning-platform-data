# Evaluating Vietnamese Queries, Multilingual Queries, and Out-of-Scope Questions

A vector search can return results quickly yet still fail users if it misses how they phrase questions. In a **SPRING_AI_EMBEDDINGS_VECTOR_STORE** system, users may ask in accented Vietnamese, use abbreviations, mix English terms into Vietnamese sentences, submit English queries to find Vietnamese documents, or ask about topics absent from the knowledge base. Retrieval evaluation must therefore reflect real-world languages, phrasing patterns, and knowledge boundaries.

Evaluation needs to answer three distinct questions:

1. For Vietnamese queries, does the system retrieve the right documents when users phrase questions naturally, abbreviate, or omit diacritics?
2. For multilingual queries, does the system find relevant documents even when the query language differs from the document language?
3. When a question is out of scope or the corpus lacks supporting evidence, does the system recognize the boundary and abstain or request clarification appropriately?

`EmbeddingModel` governs how questions and documents map into vector space. `VectorStore` stores embeddings, applies metadata filters, and returns the nearest `Document`s. Final quality also depends on chunking, metadata, reranking, and policies for handling unsupported questions. Consequently, evaluate per query group and across the entire retrieval flow rather than checking only one overall average similarity score.

## 1. Defining evaluation scope

Before creating a test set, identify which languages and question styles the system must support. For example, a technical knowledge base might support:

- Diacritic Vietnamese with natural phrasing.
- Unaccented Vietnamese typed quickly by users.
- Vietnamese with abbreviations, regional vocabulary, or informal phrasing.
- Vietnamese mixed with English technical terms.
- Questions written entirely in English.
- English queries searching Vietnamese documents and vice versa.
- Queries containing exact class names, APIs, error codes, versions, or identifiers.
- Questions outside the business domain or about content missing from the corpus.

Never assume an embedding model handles multiple languages well simply because it is labeled multilingual. Measure on your application's actual dataset with phrasing, terminology, and language proportions matching production.

### 1.1. Separating query language from document language

These two attributes must be recorded independently:

- **query_language:** the language used by the requester.
- **document_language:** the language of the retrieved document.

Example:

| Query language | Document language | Evaluation group |
|---|---|---|
| vi | vi | Same-language retrieval |
| en | en | Same-language retrieval |
| en | vi | Cross-lingual retrieval |
| vi | en | Cross-lingual retrieval |
| vi-en mixed | vi/en | Code-switching queries |

Measuring only Vietnamese queries against Vietnamese documents can yield high scores while failing completely when users ask in English about Vietnamese documents. Report a query-language/document-language matrix instead of collapsing everything into one metric.

### 1.2. Classifying out-of-scope questions

“Out-of-scope” has multiple causes and should be labeled distinctly:

| Type | Definition | Example |
|---|---|---|
| Domain OOS | Topic falls outside the domain the application serves | Asking for weather forecasts in a Spring AI documentation system |
| Corpus OOS | Topic belongs to the supported domain, but the corpus lacks evidence | Asking about a feature from a version not yet ingested into docs |
| Unsupported language | Language outside the supported scope | Query in an untested/unsupported language |
| Ambiguous | Question lacks details needed to determine document or intent | “Where is that config?” without conversation context |
| Unanswerable from evidence | Documents share the topic but lack sufficient basis to answer | Asking for a specific value when docs only describe concepts |

Corpus OOS differs from Domain OOS. A question can fit the right domain yet remain unanswerable from currently ingested documents. Merging the two hides whether the team needs to expand the corpus or improve the scope classifier.

## 2. Designing the evaluation dataset

A useful test set contains realistic queries, relevant documents, and agreed evaluation labels. Each test case should retain at least:

- Query ID and original text.
- Query language and phrasing style.
- Scope: in-scope or OOS.
- OOS reason, if applicable.
- Whether it is answerable from the current corpus.
- Relevant document IDs and relevance grades.
- Language of relevant documents.
- Applicable filter/tenant group.
- Versions of the corpus, embedding model, and data pipeline.

### 2.1. Building Vietnamese query groups

Do not use only formal questions written in the style of the documentation. Create variants reflecting actual user behavior:

| Query style | Example | What to evaluate |
|---|---|---|
| Full diacritics | "Làm thế nào để tiếp tục một đợt nhập liệu bị gián đoạn?" | Understanding standard intent |
| Unaccented | "lam sao tiep tuc dot nhap lieu bi gian doan" | Handling queries missing diacritics |
| Informal phrasing | "Job đang chạy mà app restart thì làm tiếp sao?" | Understanding conversational phrasing |
| Abbreviations | "Cách resume ingestion job?" | Abbreviated terms and code-switching |
| Synonyms | "Khôi phục tiến độ nạp dữ liệu sau lỗi" | Semantic matching despite different keywords |
| With identifiers | "Cấu hình VectorStore.add() ở đâu?" | Preserving exact APIs and symbols |
| Typos | "ingestion bi gian đoan thi phuc hoi sao" | Tolerance for typing errors |
| Short questions | "Checkpoint hoạt động thế nào?" | Low-context queries |

Do not generate every variant purely by stripping accents or substituting words automatically. Include sentences authored by real users or domain experts to reflect natural phrasing. Keep both original queries and variants without overwriting the original text.

### 2.2. Multilingual and code-switching queries

For each intent, author queries in the supported languages. Example:

| Intent | Query |
|---|---|
| vi | "Làm sao tiếp tục nhập liệu sau khi tiến trình bị dừng?" |
| en | "How can I resume ingestion after the process stops?" |
| vi-en | "Khi ingestion job fail thì resume từ checkpoint thế nào?" |
| en searching vi docs | "How do I configure the retry checkpoint?" with a Vietnamese guide |
| vi searching en docs | "Cách cấu hình retry khi vector database timeout?" with English documentation |

Machine-translated queries can supplement coverage but cannot replace queries written by native speakers. Translations often preserve source-language sentence structure and miss real-world terminology usage.

For technical terms, preserve tokens such as class names, methods, exceptions, error codes, product names, and versions. For example, **EmbeddingModel**, **VectorStore**, **HNSW**, **IVF_FLAT**, **HTTP 429**, or **v2.1** should not be normalized into ordinary words.

### 2.3. Creating an OOS question set

The OOS set must include both clearly out-of-domain questions and in-domain questions lacking corpus evidence:

~~~text
Domain OOS:
  "What is the weather in Da Nang this weekend?"
  "Guide to cooking beef pho."

Corpus OOS:
  "Which providers does future Spring AI version X support?"
  "What is the retention policy for a collection not yet loaded into the knowledge base?"

Ambiguous:
  "Is that supported?"
  "What is the parameter value above?"

Unsupported language:
  A question in a language outside the scope the system commits to support.
~~~

Never label a question as OOS simply because the current system failed to retrieve anything. Labels must reflect business scope and evidence in the corpus snapshot. If a relevant document exists yet retrieval misses it, that is a retrieval failure rather than an OOS question.

### 2.4. Example test case format

Store the test set in JSONL so each line represents an independent query:

~~~json
{"query_id":"vi-001","query":"Làm sao tiếp tục nhập liệu khi job bị gián đoạn?","query_language":"vi","query_style":"natural","scope":"in_scope","answerable":true,"relevant":[{"doc_id":"ingestion-resume-01","grade":3},{"doc_id":"checkpoint-state-02","grade":2}]}
{"query_id":"en-vi-001","query":"How can I resume an interrupted ingestion job?","query_language":"en","document_language_expected":"vi","query_style":"cross_lingual","scope":"in_scope","answerable":true,"relevant":[{"doc_id":"ingestion-resume-01","grade":3}]}
{"query_id":"mix-001","query":"Khi ingestion job fail thì resume từ checkpoint thế nào?","query_language":"vi-en-mixed","query_style":"code_switching","scope":"in_scope","answerable":true,"relevant":[{"doc_id":"ingestion-resume-01","grade":3}]}
{"query_id":"oos-domain-001","query":"What is tomorrow's weather forecast for Hanoi?","query_language":"en","scope":"out_of_scope","oos_reason":"domain"}
{"query_id":"oos-corpus-001","query":"What are the options for a version not yet documented?","query_language":"en","scope":"out_of_scope","oos_reason":"not_in_corpus"}
~~~

This format illustrates a schema for the evaluation suite. **grade** can use a 0–3 scale: 0 not relevant, 1 weakly relevant, 2 substantially relevant, 3 directly answers the intent. Agree on the rubric before labeling.

## 3. Labeling relevance and scope

### 3.1. Labeling relevant documents

For each in-scope query, evaluators should determine:

- Which documents directly answer the question?
- Which documents provide helpful background context?
- Which documents merely share the topic without helping answer?
- Are there conflicting documents or outdated versions?
- Are any content-relevant documents excluded by tenant/filters?

Use graded relevance rather than purely binary yes/no labels. A document containing the exact answer can receive grade 3; a document explaining background concepts receives grade 2; a document merely mentioning the term receives grade 1.

### 3.2. Controlling labeling quality

A reliable labeling process:

1. Write guidelines and examples for each grade.
2. Have at least two independent annotators label a subset of the dataset.
3. Compare disagreement cases.
4. Adjudicate with a domain-knowledgeable reviewer.
5. Save labeling rationales and the rubric version.
6. Periodically re-audit queries with high disagreement.

If a single person labels the entire dataset, run cross-checks on a sample to detect bias. Never use the outputs of the system under evaluation as the sole ground truth.

### 3.3. Splitting train, validation, and test

Avoid placing near-identical variants of the same question in both validation and test. Otherwise, the system may memorize phrasing patterns instead of generalizing.

Split by intent, source document, author group, or collection timeframe. When documents update, record the corpus snapshot so older measurements remain reproducible.

## 4. Evaluating retrieval for Vietnamese queries

### 4.1. Checking diacritics and Unicode normalization

Vietnamese uses Unicode combining diacritics. Two visually identical strings can have different underlying Unicode representations. Normalize to NFC before storing or creating test fixtures so superficial encoding differences do not break comparisons.

Core principles:

- Normalize Unicode consistently between ingestion and query paths.
- Normalize whitespace and control characters.
- Apply case folding only to appropriate fields.
- Do not strip Vietnamese diacritics by default.
- Do not strip punctuation or characters inside API identifiers arbitrarily.
- Preserve class names, methods, versions, IDs, and error strings verbatim.

Test unaccented queries as a dedicated slice. Never convert the entire document corpus to unaccented text, as that discards word-distinguishing information and degrades accented queries.

### 4.2. Testing synonyms and phrasing variants

Create query pairs with identical intent using different wording:

- "nạp dữ liệu", "nhập liệu", "ingestion".
- "tiếp tục", "khôi phục", "resume".
- "bị dừng", "bị gián đoạn", "process crash".
- "lưu tiến độ", "checkpoint", "trạng thái xử lý".

Measure whether variants retrieve the same group of relevant documents. Compare Recall@K and nDCG@K across each phrasing style.

### 4.3. Testing queries with technical identifiers

Semantic embeddings do not always preserve exact identifier fidelity. For questions like “`DataIntegrityViolationException` error during upsert”, verify:

- Does the document with the exact exception name appear in the top K?
- Were version tokens or method names altered?
- Does lexical/hybrid querying outperform vector-only retrieval?
- Did metadata filters accidentally exclude the right document containing the identifier?

For API names, error codes, and versions, combine vector retrieval with lexical search or exact filters. Evaluate this slice separately because dataset-wide averages can mask identifier lookup failures.

## 5. Evaluating multilingual queries

### 5.1. Same-language and cross-lingual retrieval

Measure at least two scenarios separately:

- **Monolingual retrieval:** query and document share the same language.
- **Cross-lingual retrieval:** query and document use different languages with the same meaning.

A strong multilingual embedding model places equivalent content across languages close enough in vector space. However, quality can vary widely across language pairs, domains, and sentence lengths.

### 5.2. Query/document language matrix

Example Recall@10 summary table:

| Query language | Document vi | Document en | Document vi/en |
|---|---:|---:|---:|
| vi | 0.92 | 0.71 | 0.88 |
| en | 0.78 | 0.94 | 0.89 |
| vi-en mixed | 0.86 | 0.82 | 0.87 |

Numbers above illustrate presentation format only. In actual reports, every cell must include query count, confidence intervals, and corpus/model versions.

This matrix reveals failures hidden by aggregate scores. For instance, a model may achieve high Recall@10 on English yet score poorly when English queries search Vietnamese documents. That points toward improving the model, query translation, hybrid retrieval, or document distribution.

### 5.3. Query translation and query expansion

You can test strategies such as:

1. Passing the original query directly to a multilingual `EmbeddingModel`.
2. Translating the query into the corpus's primary language before searching.
3. Searching with both the original query and translated query, then merging results.
4. Expanding the query with synonyms or domain terminology.

Do not assume machine translation always helps. Translation can corrupt product names, class names, error codes, version numbers, or acronyms. Keep the original query, evaluate translation as a separate strategy, and compare on the exact same query set.

When merging results across multiple languages, deduplicate by Document ID and apply a consistent ranking strategy such as reciprocal rank fusion. Never compare raw similarity scores directly across different models or metrics without calibration.

### 5.4. Code-switching

Technical users frequently write Vietnamese sentences while retaining English terminology:

~~~text
"Làm sao retry batch khi Milvus timeout?"
"Cấu hình HNSW ef_search trong vector store ở đâu?"
"Tại sao embedding query tiếng Anh không retrieve được tài liệu tiếng Việt?"
~~~

Preserve technical tokens in queries. When using query rewriting, archive both the original and rewritten queries to check whether rewriting dropped API names, keywords, or intent.

## 6. Evaluating out-of-scope questions

### 6.1. Separating retrieval failures from OOS

An in-scope question may fail to retrieve documents due to weak embeddings, poor chunking, broken filters, or missing index data. That is a retrieval failure.

An OOS question is one the application is not expected to answer from the current corpus/scope. The system should recognize this and abstain (refuse with justification) or ask for clarification.

Examples:

| Case | Label | Expected behavior |
|---|---|---|
| Asking how to configure `VectorStore`; doc exists | In-scope, answerable | Return relevant evidence |
| Asking how to configure `VectorStore`; doc exists but retrieval missed it | In-scope, retrieval failure | Do not count as OOS; fix retrieval |
| Asking about a policy not yet in the corpus | Corpus OOS | State lack of evidence and abstain |
| Asking about weather in a technical docs system | Domain OOS | Refuse or guide user back to supported scope |
| Asking about “that config” without context | Ambiguous | Ask for clarification |

### 6.2. Abstention decision mechanisms

A retrieval gate can weigh multiple signals:

- Similarity score of the top result.
- Score gap between the first result and subsequent results.
- Number of documents exceeding a relevance threshold.
- Evidence coverage across the top K.
- Cross-encoder/reranker scores, if present.
- Domain/scope labels from a classifier.
- Query language and model support level.
- Metadata filters and tenant scope.

Do not treat raw similarity scores as probabilities of answer correctness. Scores depend on model, metric, backend, normalization, and data distribution. Calibrate thresholds on a validation set, then evaluate on a test set never used for tuning.

You can use distinct thresholds by language or query type if score distributions clearly differ. However, avoid slicing into so many groups that individual groups lack enough samples for reliable calibration.

### 6.3. Metrics for OOS and abstention

Definitions:

- **OOS false acceptance rate:** proportion of OOS questions the system accepts as answerable.
- **In-scope false rejection rate:** proportion of answerable questions where the system needlessly abstains or asks for clarification.
- **Abstention precision:** proportion of truly OOS queries among all queries where the system abstained.
- **Coverage:** proportion of queries the system decides to proceed with answering.
- **Selective risk:** proportion of wrong answers among the queries the system accepted to answer.

Examples:

\[
OOS\ FAR = \frac{\text{Accepted OOS}}{\text{Total OOS queries}}
\]

\[
InScope\ FRR = \frac{\text{Abstained in-scope}}{\text{Total in-scope queries}}
\]

\[
Coverage = \frac{\text{Accepted queries}}{\text{Total queries}}
\]

\[
Selective\ Risk = \frac{\text{Wrong answers among accepted}}{\text{Total accepted queries}}
\]

Safer systems typically reduce OOS false acceptance at the cost of higher false rejection. Therefore, report coverage and selective risk side by side instead of optimizing a single metric.

## 7. Retrieval evaluation metrics

For a query q, let R(q) be the set of labeled relevant documents and A_K(q) be the set of documents returned in the top K.

### 7.1. Precision@K

\[
Precision@K(q)=\frac{|A_K(q)\cap R(q)|}{|A_K(q)|}
\]

Precision@K measures the proportion of returned results that are relevant. When the backend returns fewer than K results, the denominator is the actual returned count. Report zero-result cases separately.

### 7.2. Recall@K

\[
Recall@K(q)=\frac{|A_K(q)\cap R(q)|}{|R(q)|}
\]

Recall@K measures the proportion of relevant documents recovered within the top K. Compute only for queries with a defined non-empty relevant document set.

### 7.3. Mean Reciprocal Rank

MRR measures the position of the first relevant document:

\[
MRR=\frac{1}{Q}\sum_{q=1}^{Q}\frac{1}{rank_q}
\]

If no relevant result appears in the top K, that query's reciprocal rank is 0. MRR is useful when users typically inspect only the first result.

### 7.4. nDCG@K

With multi-level relevance labels, nDCG evaluates both relevance grade and rank position:

\[
DCG@K=\sum_{i=1}^{K}\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@K=\frac{DCG@K}{IDCG@K}
\]

IDCG is the ideal DCG obtained when sorting documents by descending relevance grade. nDCG fits when directly answering documents and background-only documents carry different levels of usefulness.

### 7.5. Macro average across languages

Do not report only an overall average if English queries far outnumber Vietnamese queries. Compute metrics per language group first:

\[
MacroRecall@K=\frac{1}{L}\sum_{l=1}^{L}Recall@K_l
\]

Where L is the number of language groups and Recall@K_l is the average within group l. Report both macro averages and micro/weighted averages to reflect two perspectives: balanced quality across languages and quality weighted by real traffic distribution.

## 8. Building an evaluator in a Spring AI application

Spring AI provides `VectorStore` and `SearchRequest` to execute retrieval through the active adapter. Keep the evaluator backend-agnostic so the same query set runs across PGvector, Milvus, Redis, or any other vector store.

### 8.1. Test case model

~~~java
import java.util.Map;
import java.util.Set;

public record RetrievalCase(
        String queryId,
        String query,
        String queryLanguage,
        String queryStyle,
        boolean inScope,
        boolean answerable,
        String oosReason,
        Map<String, Integer> relevanceByDocumentId,
        String filterExpression
) {
    public Set<String> relevantDocumentIds() {
        return relevanceByDocumentId.entrySet().stream()
                .filter(entry -> entry.getValue() > 0)
                .map(Map.Entry::getKey)
                .collect(java.util.stream.Collectors.toSet());
    }
}
~~~

The test case records query language and query style so results can be sliced by group. `relevanceByDocumentId` stores grades 0–3, while `filterExpression` specifies the metadata scope applied to the query.

### 8.2. Executing queries via VectorStore

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class VectorStoreRetrievalRunner {

    private final VectorStore vectorStore;

    public VectorStoreRetrievalRunner(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> retrieve(RetrievalCase testCase, int topK) {
        SearchRequest.Builder builder = SearchRequest.builder()
                .query(testCase.query())
                .topK(topK);

        if (testCase.filterExpression() != null
                && !testCase.filterExpression().isBlank()) {
            builder.filterExpression(testCase.filterExpression());
        }

        return vectorStore.similaritySearch(builder.build());
    }
}
~~~

The runner uses the application's actual `VectorStore` bean and configuration. When comparing models or backends, lock the corpus snapshot, filters, `topK`, and query preprocessing steps. To evaluate embedding models separately, re-embed the corpus with each model and record which index each model uses.

### 8.3. Computing Recall@K from results

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.springframework.ai.document.Document;

public final class RetrievalMetrics {

    private RetrievalMetrics() {
    }

    public static double recallAtK(
            Set<String> relevantIds,
            List<Document> retrieved
    ) {
        if (relevantIds.isEmpty()) {
            return Double.NaN;
        }

        Set<String> retrievedIds = new HashSet<>();
        for (Document document : retrieved) {
            retrievedIds.add(document.getId());
        }

        retrievedIds.retainAll(relevantIds);
        return (double) retrievedIds.size() / relevantIds.size();
    }

    public static double precisionAtK(
            Set<String> relevantIds,
            List<Document> retrieved
    ) {
        if (retrieved.isEmpty()) {
            return 0.0;
        }

        long relevantCount = retrieved.stream()
                .map(Document::getId)
                .filter(relevantIds::contains)
                .distinct()
                .count();

        return (double) relevantCount / retrieved.size();
    }
}
~~~

This is the ID-based scoring core. A complete evaluator should handle duplicates, queries with zero relevant documents, errors/timeouts, and rank order. For OOS queries, never call `recallAtK` when the relevant set is empty; evaluate abstention decisions using dedicated OOS metrics.

## 9. End-to-end evaluation and failure analysis

Retrieval metrics alone do not reflect the entire user experience. If the application includes a reranker, prompt, or LLM answer generation, evaluate each layer separately:

1. Do query normalization and language detection preserve the user's intent?
2. Does the embedding place the query close to relevant documents?
3. Does `VectorStore` return the right candidates in the top K?
4. Do metadata filters accidentally exclude valid documents?
5. Does the reranker improve ranking?
6. Does the OOS gate detect insufficient evidence?
7. When an answer is generated, is its content supported by the retrieved documents?

Log evaluation metadata by `query_id`, query language, corpus version, model version, filter profile, candidate IDs, reranked IDs, and abstention decisions. For production data, avoid logging raw query text or sensitive document contents; use IDs, hashes, and sampling under your security policy.

### 9.1. Grouped failure analysis

When metrics drop, categorize failures:

| Failure group | Signal | Remediation path |
|---|---|---|
| Language mismatch | English query fails to find Vietnamese docs | Evaluate multilingual models, query translation, and hybrid search |
| Missing diacritics | Unaccented queries suffer low Recall@K | Test controlled normalization/augmentation |
| Code-switching | Mixed Vietnamese-English sentences drift in meaning | Preserve technical tokens and add realistic queries |
| Exact identifier | API names or error codes miss top K | Add lexical retrieval or exact filters |
| Chunking | Right document exists in corpus but chunk lacks context | Adjust chunk boundaries, overlap, and metadata |
| Filter | Valid query yet document excluded | Check tenant, language, version, and filter expressions |
| OOS false acceptance | Out-of-corpus queries still accepted | Calibrate gate, inspect evidence coverage and scope classifier |
| In-scope false rejection | Answerable query triggers abstention | Tune thresholds and analyze scores per group |
| Ambiguous query | Results fluctuate due to missing context | Request clarification or use valid conversation context |

Do not immediately swap models when one query group fails. First isolate whether the error stems from data, chunking, filters, embeddings, ranking, or scope detection.

## 10. Designing comparison experiments

When changing embedding models, query rewriting, or retrieval strategies, reuse the exact same test set and corpus snapshot. Example experiment matrix:

| Experiment | Embedding | Query strategy | Retrieval | Goal |
|---|---|---|---|---|
| A | Current multilingual model | Original query | Vector `topK` | Baseline |
| B | New multilingual model | Original query | Vector `topK` | Compare embeddings |
| C | Current multilingual model | Original + translated query | Merge both branches | Evaluate translation |
| D | Current multilingual model | Original query | Hybrid lexical + vector | Evaluate exact terms |
| E | Best configuration | Original query | Vector + reranker + OOS gate | End-to-end evaluation |

Change only one primary factor per experiment. Changing the model, chunker, index, and threshold together makes it impossible to identify which component drove the improvement.

### 10.1. Reporting by group

Reports should include:

- Query counts and answerable/OOS ratios.
- Recall@K, Precision@K, MRR, and nDCG@K by query language.
- Query-language/document-language matrix.
- Metrics by query style: accented, unaccented, code-switching, identifiers.
- OOS false acceptance, in-scope false rejection, coverage, and selective risk.
- p50/p95 latency when comparing operational performance.
- Confidence intervals or metric distributions when sample sizes suffice.

For small groups, publish sample counts and avoid strong conclusions from differences across only a few queries. Use query-level bootstrapping to estimate confidence intervals for average metrics.

### 10.2. Acceptance thresholds

No single Recall@K or OOS FAR threshold fits every product. Define acceptance criteria based on:

- Business importance of each language.
- Expected traffic share per language.
- Severity of answering when evidence is missing.
- Cost of mistakenly abstaining on a valid question.
- Latency SLAs and resource budgets.

Set minimum floors per language group alongside a maximum cap on OOS false acceptance. Never let high English scores mask poor Vietnamese quality if Vietnamese is a core product language.

## 11. Evaluation implementation checklist

- Define clearly which languages and domains the product commits to support.
- Separate query language and document language.
- Build a Vietnamese test set with accented, unaccented, abbreviated, and code-switched queries.
- Build a cross-lingual test set for each language pair.
- Add queries containing API names, error codes, versions, and exact identifiers.
- Build dedicated OOS sets for domain, corpus, unsupported language, and ambiguous cases.
- Label relevance using a multi-grade rubric.
- Cross-check labels and adjudicate disagreements.
- Split test sets by intent/source/time to limit leakage.
- Hold corpus snapshot, model, filters, and `topK` fixed within each experiment.
- Report Recall@K, Precision@K, MRR, and nDCG@K.
- Report per-language macro metrics and a cross-lingual matrix.
- Measure OOS false acceptance, in-scope false rejection, coverage, and selective risk.
- Calibrate thresholds on validation sets and perform final evaluation on test sets.
- Archive configurations, dataset versions, and results for reproducibility.

## 12. Conclusion

Evaluating Vietnamese queries, multilingual queries, and out-of-scope questions requires a dataset reflecting how users actually ask questions. The test suite must separate query language from document language and include accented/unaccented Vietnamese variants, code-switching, cross-lingual queries, and clearly labeled OOS categories.

Recall@K, Precision@K, MRR, and nDCG measure how well relevant documents are ranked. Macro averages and query-language/document-language matrices expose disparities across languages. For OOS questions, measure false acceptance, false rejection, coverage, and selective risk to balance helpful answers against abstaining when evidence is missing.

In Spring AI, you can run your application's actual `EmbeddingModel` and `VectorStore` inside an independent evaluator while holding the corpus snapshot and query parameters constant to compare strategies. Analyzing failures by category and archiving results with dataset/model versions allows the team to fix the exact failing layer instead of optimizing a single aggregate similarity score.

## References

- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – Embedding Models](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [BEIR: A Heterogeneous Benchmark for Information Retrieval](https://arxiv.org/abs/2104.08663)
- [MIRACL: A Multilingual Retrieval Dataset](https://arxiv.org/abs/2210.09984)
- [MTEB: Massive Text Embedding Benchmark](https://arxiv.org/abs/2210.07316)

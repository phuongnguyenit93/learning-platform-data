# Defining What Constitutes a Relevant Document for Each Business Query Type

A document whose vector is close to the query vector is not necessarily a document that helps answer the question. Similarity search measures proximity in embedding space; relevance measures how useful a document is for the specific intent and requirements of the query. The two concepts are related, not identical.

For example, the question “How do we revoke access for a departing employee?” might retrieve a document that talks extensively about “identity management,” yet that document only explains IAM concepts and contains no revocation procedure. Vector similarity can be high because the vocabulary and context are close; from a business standpoint, the document is not relevant enough to serve as answering evidence.

Therefore, an embeddings and `VectorStore` system must define relevance for each query type. A document is considered relevant when it satisfies the search goal, scope, conditions, level of detail, and temporal requirements of the query. This definition must be written as labelable, measurable criteria rather than relying on an impression that results “look similar to the question.”

After this lesson, you will be able to:

- Distinguish semantic similarity from business relevance.
- Classify queries by intent and define corresponding relevance criteria.
- Build a multi-level relevance labeling rubric.
- Distinguish relevance at the chunk, document, and source levels.
- Create a query set containing answerable questions, multi-part questions, and questions without supporting evidence.
- Evaluate retrieval using Recall@K, Precision@K, MRR, nDCG, and coverage metrics.
- Use evaluation results to improve chunking, embeddings, filters, and retrieval pipelines in Spring AI.

## 1. Similarity is not synonymous with relevance

`EmbeddingModel` maps text into vectors. `VectorStore` compares the query vector against stored `Document` vectors using a metric such as cosine, dot product, or Euclidean distance. The result is a list of candidates ranked by vector proximity.

Relevance answers a different question: “Does this document help satisfy the business requirement in the query?” A document can be topically close yet lack the necessary evidence. Conversely, a document can use different phrasing while containing the exact procedure, condition, or fact being sought.

| Concept | Question | Example |
|---|---|---|
| Semantic similarity | Are the texts close in meaning? | A query on revoking access has a vector close to an IAM overview |
| Relevance | Does the document help answer the exact requirement? | An access-revocation runbook has the right steps and roles |
| Authority | Does the source have sufficient authority for this purpose? | An approved policy carries more weight than a draft |
| Freshness | Is the document still effective at query time? | The current procedure is preferred over a superseded one |
| Authorization | Is the user permitted to view the document? | Another tenant's document is excluded even if content fits |

Authority, freshness, and authorization dimensions should be evaluated alongside relevance, not collapsed into a single similarity score. For instance, an on-topic document that has expired may be unsuitable for a query asking for the current procedure. A correct, up-to-date document that the user is not authorized to access must still be excluded from results.

### An example of close but irrelevant results

Query: “When an employee leaves, how quickly must the operations team lock the account and revoke tokens?”

| Candidate document | Topical proximity | Business relevance |
|---|---|---|
| IAM Architecture Overview | High | Low: only explains concepts |
| Offboarding policy specifying access-revocation SLA | High | Very high: includes deadline and responsibilities |
| Onboarding guide for provisioning new employee accounts | High | Low: same account lifecycle topic, opposite business action |
| Token and session revocation runbook | Fairly high | High: contains technical actions, can supplement the policy |

With pure vector similarity, the system may rank the account-provisioning guide high because it shares many terms. A relevance rubric must recognize opposite action directions.

## 2. Start with query intent

You should not use a single definition of “relevant document” for every query. Each query type requires a different success criterion.

| Query type | What does the user want? | What a relevant document needs |
|---|---|---|
| Fact or attribute lookup | Find a specific value | Exact entity, attribute, version, and scope |
| Factual Q&A | Receive a direct answer | Evidence explicitly stating the asked fact |
| Procedural guidance | Know what steps to take | Ordered steps, roles, conditions, and exceptions |
| Troubleshooting | Diagnose and resolve an error | Matching symptoms, environment, root cause, or diagnostic checks |
| Comparison | Contrast multiple options | Evidence for each subject along the same criteria |
| Multi-part synthesis | Answer a multi-part question | An evidence set covering all parts to be answered |
| Topic exploration | Learn about a broad domain | Representative documents with diverse perspectives and sources |
| Point-in-time lookup | Find state at a specific time | Data matching the timestamp, still effective or historically accurate |
| Unanswerable query | Determine if corpus has evidence | Avoid creating the illusion of an answer when corpus lacks support |

Before evaluating results, identify which category the query belongs to. A single query can contain multiple intents; in that case, split it into subqueries or state the simultaneous relevance criteria explicitly.

## 3. Relevance criteria by query type

### 3.1. Exact entity or attribute lookup

Examples:

- “What is the remote access policy code?”
- “Which service owns the `/api/v2/token` endpoint?”
- “What is the minimum supported PostgreSQL version?”

A relevant document must match the exact entity, attribute, and scope. A document describing the same topic but referring to a different service is not relevant evidence. If the query specifies a version, environment, or tenant, those conditions must match.

Verification criteria:

- Correct name, ID, code, or target object asked about.
- Correct attribute being looked up.
- Correct version or environment.
- Explicitly stated value with a verifiable source.

### 3.2. Factual Q&A

Example: “Who approves production access requests?”

A good document must state the responsible role or group. A document that only explains the approval workflow in general may be useful as background, but it does not directly answer “who.”

A document can be scored high if it contains the answer or direct evidence. A document that only provides context can be scored lower.

### 3.3. Procedural guidance

Example: “What are the steps to revoke access when an employee leaves?”

Procedural relevance depends on:

- Correct action: revoking access, not granting access.
- Correct subject and executing roles.
- Step order or execution conditions.
- Involved systems, accounts, or credentials.
- SLAs, checkpoints, and exceptions if requested by the query.
- Whether the document is currently valid for the target environment.

An IAM concept page may serve as background material, while the offboarding runbook and SLA policy are typically more direct evidence.

### 3.4. Troubleshooting

Example: “The application gets a connection timeout error after upgrading the JDBC driver; what should we check?”

A relevant document should match one or more of the following factors:

- Symptoms or error codes.
- Driver, framework, database, or environment versions.
- Confirmed root cause or diagnostic hypotheses.
- Diagnostic checks that distinguish between causes.
- Remediation steps and applicability conditions.

An article that contains the word “timeout” but discusses HTTP timeouts at another layer may be lexically close yet diagnostically irrelevant. Score it low if the stack, version, or symptom differs.

### 3.5. Comparison

Example: “Compare Qdrant and Milvus on metadata filtering and data partitioning.”

A document discussing only Qdrant is insufficient to answer the whole question. The result set needs evidence for both systems and for each comparison criterion.

You can evaluate:

- Is each subject mentioned?
- Are the subjects compared along the same dimensions?
- Is the information from comparable versions or timeframes?
- Is there a synthesis document or multiple complementary sources?

### 3.6. Multi-part or multi-step queries

Example: “If policy requires revoking access within 4 hours, what must the operations team do and what audit evidence must be retained?”

The query consists of at least two information needs:

1. The access-revocation procedure and SLA.
2. The audit evidence to retain.

A document that answers only one part can have high relevance for that subquery while being insufficient for the full query. Evaluate both partial support and overall result-set coverage.

### 3.7. Topic exploration

Example: “I want to understand how to organize a continuous security assurance program.”

Exploratory queries usually require breadth and diversity, not just one document with the highest similarity score. Relevant documents may represent objectives, roles, risk assessment, controls, testing, auditing, and remediation.

When evaluating, check:

- Does it cover the core themes?
- Are multiple necessary sources or perspectives represented?
- Are duplicate chunks from the same document repeated excessively?
- Does the material match the requester's level of expertise?

### 3.8. Temporal or state-based queries

Examples:

- “Which policy is currently in effect?”
- “Before the June upgrade, what was the previous configuration?”
- “What was the incident status at 10:00 yesterday?”

Queries must be evaluated against the target timestamp. The newest document is not always the right one: if a user asks about historical state, the older version valid at that time is the appropriate evidence. Metadata such as `effective_from`, `effective_to`, `version`, `updated_at`, or `valid_at` must be normalized and filtered accurately.

### 3.9. Queries with no answer in the corpus

Example: “What compensation amount does internal policy specify for this incident?” when the knowledge base contains no compensation policy.

This is a mandatory query group in evaluation. If you only evaluate answerable questions, the system can end up tuned to always return some `Document`s even when there is no evidence.

For unanswerable queries:

- No document is sufficient to support an answer.
- On-topic documents that do not contain the requested information must not be labeled directly relevant.
- The system should recognize missing evidence and allow abstention or follow-up clarification.
- Evaluate the ability to avoid false answers, not just the number of returned results.

## 4. Relevance labeling rubric

To keep multiple annotators consistent, you need a clear rating scale. You can start with a four-point scale from 0 to 3:

| Score | Label | Definition | Example |
|---:|---|---|---|
| 0 | Not relevant | Wrong topic, wrong entity, opposite business action, or unhelpful | Access-granting guide when query asks about revoking access |
| 1 | Background relevant | Same topic or provides context, but lacks direct answering evidence | IAM overview document for an offboarding question |
| 2 | Partially supporting | Contains part of the needed evidence, conditions, steps, or sub-answer | Token revocation runbook that omits the SLA |
| 3 | Directly relevant | Clear evidence, right scope, and specific enough for the requirement | Offboarding policy naming owner and revocation deadline |

This scale is a starter rubric, not a universal standard for every business domain. The team should write domain examples and refine definitions against real data.

### 4.1. Distinguishing “on-topic” from “answer-bearing”

When deciding between 1 and 2, ask: “Using only this document, could a reader accurately answer at least one concrete part of the query?” If the document only helps explain terminology or background context, it is usually level 1. If it supplies a step, a value, or evidence for one part of the question, it can be level 2.

When deciding between 2 and 3, check whether the document directly satisfies all relevance criteria of the query. If it is missing an SLA, role, version, or condition required by the query, do not score it 3.

### 4.2. Separating relevance from mandatory constraints

Some conditions should not be handled by subtracting a few relevance points:

- Authorization: documents outside access permissions must be excluded.
- Tenant scope: data from another tenant must never be displayed.
- Legal/compliance restriction: access policies must be enforced.
- Version constraint: if the query requires a specific version, a document for the wrong version cannot substitute.

In the evaluation suite, specify these hard constraints explicitly and test them separately. A restricted result does not become acceptable simply because its content has high relevance.

## 5. Choosing the unit of relevance: chunk, document, or source

`VectorStore` typically searches chunks, whereas users ask about documents, policies, or information sources. You must therefore define the unit being labeled.

| Unit | Evaluation question | When appropriate |
|---|---|---|
| Chunk | Does the passage contain the required evidence? | Direct retrieval evaluation in RAG |
| Document | Does the overall document answer the query? | Document search, knowledge portals |
| Source | Is the source authoritative and the right version? | Policies, runbooks, legal documents |
| Evidence set | Do the combined passages suffice to answer all parts? | Multi-hop, comparison, synthesis |

An individual chunk may lack context even though its source document is complete. Conversely, a document may be relevant overall while the retrieved chunk does not contain the needed passage. Labeling only at the document level can overestimate a retrieval system that returns the wrong chunk.

You should preserve the relationship between `chunk_id`, `document_id`, and `source_id`. When evaluating RAG, you can score chunk-level relevance for retrieval and source-level authority/freshness for evidence selection decisions.

### Example

Query: “What is the token revocation deadline?”

- Document A is a 30-page offboarding policy.
- Chunk A-01 introduces the policy objectives.
- Chunk A-17 states the 4-hour token revocation SLA.

At the document level, Document A may be relevant. At the chunk level, A-17 is direct evidence; A-01 is merely context. A system returning A-01 without returning A-17 has not actually retrieved the right evidence.

## 6. Building a query set for evaluation

A query set is a collection of queries representing how real users interact with the system. If you only pick easy questions or rewrite document headings into questions, the benchmark can produce overly optimistic scores.

### 6.1. Sourcing queries from multiple channels

You can build a query set from:

- Search logs sanitized to remove unnecessary personal or confidential data.
- Frequently asked questions from support or operations teams.
- Closed tickets, incidents, and business requests.
- Scenarios authored by subject-matter experts.
- Hard queries intentionally crafted by the evaluation team.
- Unanswerable questions to test refusal/abstention behavior.

Do not include verbatim sensitive information or personal data in test suites without proper justification and governance. You can anonymize, generalize, or substitute entities.

### 6.2. Stratifying queries

Group queries by intent, difficulty, and risk:

| Group | Example | Purpose |
|---|---|---|
| Exact lookup | Finding codes, names, versions | Test entity/keyword matching |
| Natural language | Naturally phrased questions | Test semantic retrieval |
| Procedural | Processing steps | Test sequential evidence retrieval |
| Troubleshooting | Errors, symptoms, environments | Test technical context matching |
| Multi-part | Multiple criteria in one query | Test coverage |
| Exploratory | Learning a broad topic | Test breadth and diversity |
| Temporal | Point-in-time or versioned queries | Test freshness and validity |
| No-answer | Corpus lacks supporting evidence | Test abstention |
| Adversarial/ambiguous | Missing version, similar names | Test clarification or bounded conclusions |

The query set should reflect production query proportions while increasing weight for high-risk scenarios such as access permissions, operational procedures, or active policies.

### 6.3. Storing queries with expected answers and constraints

Each query should carry evaluation metadata:

- Query ID and query text.
- Intent/query type.
- Answerability: whether an answer exists in the corpus snapshot.
- Expected answer or sub-questions.
- Hard constraints such as tenant, version, point in time, and source type.
- Gold evidence: supporting chunks/documents/sources.
- Relevance rationale and score grade.

Example record:

~~~json
{
  "query_id": "rq-001",
  "query": "When an employee leaves, how quickly must tokens be revoked?",
  "intent": "procedural_fact",
  "answerable": true,
  "constraints": {
    "document_type": "policy",
    "status": "published"
  },
  "gold_evidence": [
    {
      "chunk_id": "policy-offboarding-v3-017",
      "document_id": "policy-offboarding-v3",
      "relevance": 3,
      "reason": "Directly states the 4-hour token revocation SLA"
    },
    {
      "chunk_id": "iam-overview-004",
      "document_id": "iam-overview",
      "relevance": 1,
      "reason": "Only provides context on identity management"
    }
  ]
}
~~~

This is an illustrative data structure. In a real test suite, keep corpus versions and evidence IDs stable so evaluation runs remain reproducible.

## 7. Relevance labeling workflow

An annotation workflow can be implemented as follows:

1. Freeze a corpus snapshot: record document versions, metadata, and chunking.
2. Author queries along with intent, expected answer, point in time, and hard constraints.
3. Build a candidate pool from multiple retrieval methods, such as lexical search, vector search, hybrid search, and expanded queries.
4. Independently label chunks/documents using the rubric.
5. Record rationales for scores 2 and 3, especially for multi-part queries.
6. Have an expert adjudicate disagreements.
7. Store the gold set and rubric version.
8. Split development and test sets; keep the test set fixed during tuning.

### 7.1. Why is a diverse candidate pool needed?

If you only take the top 10 results from the system under evaluation and ask annotators to label them, correct documents may never appear to be labeled. When that happens, Recall@K can be mismeasured or impossible to compute accurately because the full set of relevant documents is missing.

The candidate pool should merge results from:

- Vector search across multiple configurations.
- BM25 or full-text search.
- Hybrid search.
- Controlled query rewrites or synonym expansions.
- Manual search by subject-matter experts.

After merging and deduplicating, annotators can discover far more relevant documents. For large corpora, use multi-system pooling and sample beyond top ranks to reduce bias.

### 7.2. Multiple annotators and adjudication

For critical queries, involve at least two independent annotators. Measure inter-annotator agreement, review disagreements, and refine guidelines. You can use Cohen's kappa or Krippendorff's alpha depending on annotator count and label type.

Do not force every disagreement into an average score. An expert should determine the root cause: ambiguous query, missing corpus information, unclear rubric, or differing business interpretations among annotators.

## 8. Retrieval evaluation metrics

No single metric reflects overall quality. Choose metrics based on query type and business goals.

### 8.1. Recall@K

Recall@K measures the proportion of known relevant documents found within the top K results:

    Recall@K = number of relevant documents found in topK
               --------------------------------------------
               total number of relevant documents in gold set

Recall is appropriate when missing evidence is the primary risk, such as questions requiring synthesis across multiple policies or sources.

### 8.2. Precision@K

Precision@K measures the proportion of results in topK labeled relevant:

    Precision@K = number of relevant documents in topK
                  ------------------------------------
                  K

With this fixed denominator, if the system returns fewer than K results, the missing slots count as non-relevant. Also report `returned_count` to distinguish a short list caused by filters/thresholds from a full K-item list containing noise.

Precision matters when the context budget is small or results are shown directly to users. A long list filled with irrelevant documents can degrade answer quality.

### 8.3. HitRate@K

HitRate@K reports the fraction of queries with at least one relevant document in topK. This metric is useful for questions needing one key piece of evidence, but it does not measure completeness when a query requires multiple documents.

### 8.4. Mean Reciprocal Rank (MRR)

MRR evaluates the position of the first relevant result:

    RR(query) = 1 / rank of the first relevant result
    MRR = mean RR across all queries

If the first relevant result is at rank 1, RR = 1. If it is at rank 4, RR = 0.25. MRR fits scenarios where users usually only need one good result early in the list.

### 8.5. nDCG@K

nDCG is suited for graded relevance such as 0, 1, 2, 3. It rewards placing directly relevant results higher and accounts for the ranking of the entire list.

A common gain definition is:

    gain(rel) = 2^rel - 1
    DCG@K = sum [gain(rel_i) / log2(i + 1)] for i from 1 to K
    nDCG@K = DCG@K / IDCG@K

IDCG is the DCG of the ideal ordering. nDCG ranges from 0 to 1; closer to 1 means closer to the ideal ranking. Standardize the gain formula and the rule for handling queries with no relevant documents across the entire benchmark.

### 8.6. Coverage and completeness

For multi-part queries, a list containing many relevant documents can still miss a sub-question. Coverage can be defined as the fraction of required aspects or sub-questions supported by topK.

For example, a query has three requirements: SLA, responsible role, and audit evidence. If topK only contains evidence for SLA and role, aspect coverage is 2/3.

Coverage must be labeled per query; it cannot be fully inferred from Recall@K if the gold set does not explicitly model each aspect.

### 8.7. No-answer and abstention capability

For unanswerable queries, track:

- False answer rate: rate at which the system still outputs an answer as though evidence existed.
- Abstention rate on unanswerable queries.
- False abstention rate on queries that actually have supporting evidence.
- Proportion of results with relevance grade 2 or 3 in topK.

Do not compute standard Recall@K for queries with zero relevant items because the denominator is 0. Report the no-answer group separately.

## 9. Selecting metrics by query type

| Query type | Primary metrics | Supplementary metrics |
|---|---|---|
| Exact lookup | MRR, HitRate@K | Precision@K, exact match |
| Single-evidence Q&A | MRR, nDCG@K | Precision@K |
| Multi-step procedure | Recall@K, coverage | nDCG@K, source coverage |
| Troubleshooting | Recall@K, nDCG@K | Version match, diagnostic coverage |
| Multi-subject comparison | Coverage by subject/criterion | Recall@K, nDCG@K |
| Topic exploration | Recall@K, diversity/coverage | Precision@K |
| Point-in-time query | Temporal correctness | Recall@K, version match |
| No-answer | False answer rate, abstention quality | False abstention rate |

Report metrics broken down by query type rather than relying on a single system-wide average. An optimization might improve MRR for exact lookup while lowering coverage on multi-part queries.

## 10. Evaluating with Spring AI VectorStore

Spring AI provides `VectorStore` and `SearchRequest` for running retrieval. An evaluation harness can invoke the same API across multiple backends, capture result IDs, and compare them against prepared gold judgments.

Example:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class RetrievalEvaluationRunner {

    private final VectorStore vectorStore;

    public RetrievalEvaluationRunner(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<String> retrieve(String query, int topK) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .build();

        return vectorStore.similaritySearch(request)
            .stream()
            .map(Document::getId)
            .toList();
    }
}
~~~

This runner extracts only IDs to illustrate how retrieval outputs connect to gold judgments. In a production-grade evaluation suite, also record query ID, backend/index configuration, filters, thresholds, returned count, latency, and corpus snapshot.

If queries involve tenant or access-control filters, evaluation must enforce the same security conditions as production. Use an isolated test dataset to avoid accidentally evaluating over data a user is not authorized to view.

### 10.1. Example: computing Recall@K and MRR

~~~java
import java.util.List;
import java.util.Set;

public final class RetrievalMetrics {

    private RetrievalMetrics() {
    }

    public static double recallAtK(
            List<String> retrieved,
            Set<String> relevant,
            int k) {

        if (relevant.isEmpty() || k <= 0) {
            return Double.NaN;
        }

        long hits = retrieved.stream()
            .limit(k)
            .filter(relevant::contains)
            .distinct()
            .count();

        return (double) hits / relevant.size();
    }

    public static double reciprocalRank(
            List<String> retrieved,
            Set<String> relevant,
            int k) {

        for (int i = 0; i < Math.min(k, retrieved.size()); i++) {
            if (relevant.contains(retrieved.get(i))) {
                return 1.0 / (i + 1);
            }
        }
        return 0.0;
    }
}
~~~

This is a minimal example using binary relevance labels. When using a 0–3 rubric, preserve the grade for each chunk and compute nDCG instead of collapsing all levels into relevant/not relevant. When computing Recall, the gold set must cover known relevant documents adequately; if the gold set is incomplete, Recall figures can be skewed.

### 10.2. Do not use similarity scores as relevance labels

Avoid rules like “score above 0.8 is relevant” and then treating that score itself as the gold label. Scores depend on metric, model, backend, normalization, and how an implementation converts distance into similarity. They cannot replace business evaluation.

A similarity threshold can be part of a retrieval pipeline, but it must be calibrated on a labeled development set and then verified on an independent test set.

## 11. Failure analysis by query type

After computing metrics, inspect failure examples to locate which layer caused the issue.

| Symptom | Possible cause | Investigation path |
|---|---|---|
| On-topic document returned but does not answer query | Relevance rubric failed to separate topical from answer-bearing | Review intent and labels |
| Query has exact ID/code but wrong results | Semantic retrieval does not preserve exact tokens well | Add lexical/hybrid retrieval |
| Correct document is in corpus but missing from topK | Embedding, chunking, metric, or ANN index | Check exact baseline and chunk boundaries |
| Right chunk ranks too low | Chunk too long, mixes topics, or weak ranking | Test chunking, reranker, and metadata |
| Multi-part query returns only one part | Query not decomposed or candidate pool lacks sources | Subquery decomposition and coverage labels |
| Outdated document ranks above newer version | Missing version/effective-date filter or wrong metadata | Inspect freshness and source metadata |
| Unanswerable query still returns plausible-looking docs | Missing no-answer examples or uncalibrated threshold | Check abstention and false answer rate |
| Good retrieval results but wrong final answer | Context lacks evidence, truncated, or LLM extrapolated | Evaluate answer grounding separately |
| Cross-tenant results leaked | Broken filter or authentication | Test authorization independently; treat as critical defect |

Do not immediately increase `topK` when Recall is low. If the right document never appears in the candidate set, raising K will not help. Compare exact search, ANN search, filters, and embeddings to pinpoint which layer drops the result.

## 12. From relevance labels to retrieval improvements

Each error category suggests a set of changes:

| Root cause | Candidate improvements |
|---|---|
| Chunk lacks sufficient context | Adjust chunk size, overlap, or heading-based structure |
| Single chunk covers multiple topics | Split chunks along meaningful paragraphs/sections |
| Exact terms are missed | Hybrid search or lexical retrieval |
| Query phrasing differs from documents | Controlled query rewriting or expansion |
| Missing or incorrect filters | Normalize metadata and filter expressions |
| ANN drops valid candidates | Tune index/search breadth or candidate count |
| Many duplicate chunks from one source | Deduplication, source caps, or diversity reranking |
| Topical results lack answering evidence | Reranker trained/evaluated on relevance labels |
| Expired documents retrieved | Versioning, effective-date filters, and source lifecycle |
| Multi-part query misses aspects | Decompose query and merge evidence |

Change one component at a time or use controlled experiments. Changing the embedding model, chunking, `topK`, filters, and reranker simultaneously makes it hard to tell what drove the improvement.

## 13. Evaluating at the RAG level, not just retrieval

Retrieval quality is necessary but not sufficient for good answers. RAG can retrieve the right evidence while the LLM still:

- Ignores a critical passage.
- Merges two conflicting sources.
- Uses an outdated version.
- Cites the wrong source.
- Extrapolates beyond the provided content.

Therefore, separate evaluation into two layers:

**Retrieval evaluation**

- Were relevant documents/chunks found?
- At what ranks did they appear?
- Does the result set have adequate coverage?
- Were any filters or access controls violated?

**Answer evaluation**

- Is the answer faithful to the evidence?
- Does it address all parts of the query?
- Does it cite the correct sources and passages?
- Does it abstain when the corpus has no evidence?

Answer metrics such as groundedness, faithfulness, answer correctness, and citation accuracy should be reported separately from Recall@K or nDCG@K. Do not collapse them into one combined retrieval score.

## 14. Sustaining quality over time

Relevance is not static when corpora, policies, embedding models, or user questioning patterns evolve.

A maintenance workflow:

1. Version-control query sets and gold judgments.
2. Run regression evaluations whenever changing models, chunking, filters, indexes, or rerankers.
3. Monitor query types, returned counts, latency, and no-result rates in production.
4. Sample new queries for expert labeling.
5. Add hard queries, unanswerable queries, and old/new document edge cases.
6. Track metrics by business unit, tenant, and time.
7. Release changes only when test-set quality and high-risk segments meet targets.

Do not use unverified production feedback automatically as gold labels. Clicks or selections can reflect rank position, UI layout, or user habits rather than proving a document is actually correct.

### 14.1. Preventing data leakage between development and test

If test queries are repeatedly used to tune thresholds or prompts, the test set loses independence. Keep a fixed test set with restricted access and periodically curate a fresh challenge set. For near-duplicate queries, group by topic or source so the same underlying question does not appear across train/dev/test splits.

When the corpus updates, record snapshots or document versions. If gold evidence is deleted or superseded, update judgments in a controlled manner rather than silently shifting expected results.

## 15. Example evaluation plan for a knowledge base

Suppose a system stores policies, runbooks, and technical documentation. You can start with 100–300 stratified queries:

| Group | Starting count | Primary criterion |
|---|---:|---|
| Exact lookup | 20 | Exact ID, value, and version |
| Factual Q&A | 30 | Direct evidence |
| Procedural | 30 | Correct steps, roles, and conditions |
| Troubleshooting | 25 | Matching error, stack, and environment |
| Multi-part/comparison | 20 | Coverage across parts |
| Exploratory | 15 | Breadth and diversity |
| Temporal | 15 | Correct timestamp and validity |
| No-answer/ambiguous | 25 | Abstention and clarification |

These counts are only a starting suggestion. Final sizing should reflect query frequency, business risk, corpus diversity, and expert annotation capacity.

Each query should have gold evidence, relevance grades, and rationales. Run at least two retrieval configurations:

- Baseline: current embeddings, current chunking, fixed `topK`.
- Candidate: change a single factor such as hybrid retrieval, chunk size, or reranker.

Report Recall@5/10, Precision@5/10, MRR, nDCG@10, coverage, no-answer false answer rate, p95 latency, and cost/query per group. Then inspect high-risk failures before adopting the new configuration.

## 16. Common pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Equating similarity with relevance | Top results are topically close but fail to answer | Use an intent-based rubric |
| Benchmarking only one query type | Over-optimizes one question style, degrades others | Stratify the query set |
| Labeling only current topK | Misses relevant documents omitted by current system | Pool candidates from multiple systems |
| Omitting unanswerable queries | System always tries to answer despite missing evidence | Add no-answer queries and measure abstention |
| Labeling only at document level | Cannot tell whether retrieved chunk holds evidence | Label at chunk and source level as needed |
| Using score thresholds as gold labels | Evaluates the system using its own signal | Have experts label independently |
| Using only Precision or only Recall | Ignores ranking order or completeness | Combine MRR, nDCG, and coverage |
| Averaging all queries into one number | Masks poor quality in critical business segments | Report metrics broken down by intent |
| Not versioning corpus and rubric | Benchmarks cannot be reproduced | Store snapshots, query sets, and judgment versions |
| Not separating retrieval and answer evaluation | Cannot tell whether search or LLM caused the error | Measure evidence retrieval and answer grounding separately |
| Including unauthorized docs in gold set | Benchmarks overlook security boundaries | Test authorization independently |

## Key takeaways

- Similarity measures vector proximity; relevance measures whether a document satisfies a specific business requirement.
- Relevance must be defined per intent: lookup, Q&A, procedural, troubleshooting, comparison, exploration, temporal, or no-answer.
- A 0–3 rubric distinguishes irrelevant, background context, partial support, and direct evidence.
- Chunk-level, document-level, source-level, and evidence-set evaluations answer different questions.
- Query sets should represent real workloads, including hard constraints, gold evidence, multi-part questions, and unanswerable questions.
- Recall@K measures completeness of retrieved evidence; Precision@K measures topK accuracy; MRR measures first-evidence rank; nDCG measures graded ranking quality.
- Multi-part queries require coverage metrics; unanswerable queries require separate false-answer and abstention tracking.
- Spring AI `VectorStore` drives retrieval execution; gold judgments and evaluation harnesses must be managed independently of similarity scores.
- Retrieval quality and answer quality are two distinct evaluation layers.
- Any change to embeddings, chunking, filters, indexes, or rerankers should be regression-tested against a versioned query set.

## References

- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `Document`, `SearchRequest`, and similarity search.
- [BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models](https://arxiv.org/abs/2104.08663): retrieval evaluation across diverse tasks and domains.
- [NIST](https://www.nist.gov/): foundational resources on information retrieval research and evaluation.
- [TREC – Text REtrieval Conference](https://trec.nist.gov/): retrieval benchmarks, relevance judgments, and pooling.
- [Ragas – Metrics](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/): metrics for evaluating retrieval and RAG.
- [Sentence Transformers – Information Retrieval Evaluation](https://www.sbert.net/docs/sentence_transformer/evaluation/overview.html): evaluating retrieval using ranking metrics.

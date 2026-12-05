# Keeping a Separate Verification Set and Avoiding Tuning to Match Sample Queries

A Spring AI RAG system can be continuously improved by changing the embedding model, chunking strategy, query transformation, metadata filters, `topK`, similarity threshold, hybrid weights, or reranker. Every change may improve retrieval ranking on a known set of questions. However, if the team keeps tuning against the exact same question set and relevance labels, the system can gradually memorize peculiarities of that sample set without improving its ability to handle new questions.

To measure generalization, you must keep a separate verification set that has never been used for tuning. The development set (*development/validation set*) may be used repeatedly for analysis and configuration selection. The final verification set (*holdout test set*) is kept locked or only reported as aggregate results at scheduled checkpoints. Once a change is selected based on test results, the test set has become part of the development loop and is no longer an independent measurement for subsequent decisions.

## 1. Why Keep a Separate Verification Set?

A benchmark is not merely a list of questions. It consists of queries, a corpus snapshot, relevance judgments, evaluation rules, and metric computation decisions. When a team inspects per-query results and then tweaks prompts, filters, or weights to fix those exact cases, information from the benchmark has leaked into the system.

For example, a retriever scores low nDCG@10 on error-code queries. The team reads the test queries, adds special keywords to the query rewrite prompt, adjusts thresholds for error codes, and reruns. The test score rises, yet that score no longer measures generalization on unseen error-code questions. The team has turned test into validation.

Keeping a separate holdout helps answer the critical question: does the chosen configuration still perform well on queries that played no part in decision-making? This is especially essential when RAG has many interacting parameters and the number of evaluation questions is limited.

## 2. Distinguishing Train, Development/Validation, and Holdout Test

Not every retrieval system trains its own models, yet data still needs to be partitioned by evaluation role.

| Set | Purpose | Allowed to Inspect Detailed Results for Tuning? |
|---|---|---|
| Train | Train rerankers, classifiers, query rewrite models, or learnable parameters if any | Yes, within training scope |
| Development/validation | Compare configs, select prompts, thresholds, `topK`, weights, and retrieval strategies | Yes; this set drives development decisions |
| Holdout test | Final measurement on data uninvolved in configuration selection | Restricted; run only per defined protocol and prioritize aggregate reports |
| Challenge set | Probe rare, hard, or high-risk scenarios | Used to expose weaknesses; if fixed based on results, a new verification cycle is needed |

In many RAG projects, there is no direct training step on the query set. In that case, you may only have development/validation and holdout test sets. If you train a reranker or query transformation model, maintain a separate train set and prevent test data from entering training.

The label “validation” is sometimes used loosely for any evaluation set. In this lesson, `validation` is the set permitted for choosing configurations; `test` is the set held back for final performance estimation. The team must state each set's role explicitly in a manifest rather than relying solely on folder names.

## 3. Splitting Data Appropriately for Retrieval

In RAG, splitting data is not as simple as shuffling chunks and splitting randomly. Queries, document versions, chunks, and conversations are interconnected. If near-duplicates appear in both validation and test, scores can look artificially high.

Before splitting, define your generalization target:

| Evaluation Goal | Unit to Group When Splitting | Example |
|---|---|---|
| New questions on the same knowledge base | Group by intent/root query, conversation, or user | Different phrasings of the same question stay in the same split |
| New users | User/account or tenant group | Do not let queries from the same user appear in both dev and test |
| New documents/sources | `source_id`, source family, or related document group | Versions and chunks of the same document stay in the same group |
| New content over time | Timestamp cutoff and corpus snapshot | Queries after the cutoff are evaluated on documents available at that point |
| New tenants | Tenant or tenant group | Prevent data from the same tenant leaking across splits when evaluating tenant generalization |

No single split strategy fits every question. In real products, users typically query the same active knowledge base; time-based or conversation-based query holdouts may reflect that goal better than stripping whole documents from the corpus. If the goal is testing handling of new document sources, run a separate source-group evaluation.

## 4. Do Not Randomly Split Variants of the Same Query

A single question can be phrased in multiple ways:

- “What conditions must be met before deployment?”
- “Before releasing, which conditions need to be checked?”
- “When is the service allowed to receive traffic?”

If one variant lands in validation and another lands in test, the two sets are not intent-independent. The team might tune the query rewrite prompt on one phrasing and inadvertently optimize for the other.

Create an `intent_group_id` or equivalent grouping key. All paraphrases, follow-ups sharing a context, template-generated questions, and equivalent translations should be assigned to the same split.

Example query dataset record:

```json
{
  "query_id": "q-1042-v2",
  "intent_group_id": "intent-readiness-before-release-17",
  "conversation_group_id": "conv-group-81",
  "split": "validation",
  "query": "When is the service allowed to receive traffic?",
  "language": "en"
}
```

`intent_group_id` is a grouping key managed by the dataset, not something the retriever infers at runtime. When splitting, keep group IDs intact so all variants of the same intent travel together.

## 5. Preventing Leakage Across Chunks and Document Versions

Chunking produces multiple segments from a single document. If the first chunk lands in train/dev and the second chunk from the same section lands in test, overlapping content or neighboring context can produce overly optimistic evaluation scores.

Rules to follow:

- When evaluating generalization to new documents, split by `source_id` or source family before chunking.
- Chunks from the same section, duplicate copies, and near-duplicate versions should stay in the same group when testing source generalization.
- When evaluating new queries on a shared corpus, keep the corpus snapshot identical across splits; split only the query set instead of arbitrarily removing retrievable documents from test.
- When evaluating across time, use corpus snapshots matching query timestamps; never allow documents published after the cutoff to appear as if users could have accessed them earlier.
- If the same document has `v3` and `v4`, state the version policy explicitly. Never let qrels reference one version while the run indexes another.

**Two evaluations must be distinguished:**

1. *Query holdout on the same corpus*: test queries have not been used for tuning, while the retriever searches a production-like corpus matching the live environment.
2. *Source holdout*: a group of sources or source family excluded from development; used to test handling of new documents or unfamiliar source structures.

Never call an evaluation a source holdout if chunks or copies of the same source still appear in development data.

## 6. Building Validation and Test Sets from Labeled Queries

An evaluation query typically includes query text, split, corpus snapshot, and qrels. Qrels record the relevance grade of documents or evidence for the query.

Example query record:

```json
{
  "query_id": "q-test-001",
  "split": "test",
  "query": "Which conditions must be met before the application receives traffic?",
  "corpus_snapshot": "kb-2026-10-15",
  "qrels": {
    "deployment-guide@v4#readiness": 3,
    "platform-runbook@v2#health-check": 2,
    "security-policy@v7#approval": 0
  }
}
```

Grade `0` means the document was evaluated and found irrelevant. Unreviewed documents must be represented as `unjudged` or missing a judgment per the defined schema; never automatically treat missing labels as `0`.

If test-set qrels leak, developers can unintentionally optimize toward ground-truth documents. Therefore, separate access permissions: the evaluation owner holds full qrels; developers receive only aggregate scores and anonymized or grouped error summaries.

## 7. Building Independent Qrels and Reducing Pooling Bias

Qrels should not be built solely from the output of the retriever under optimization. If you take top-k from a single system and label them, documents missed by that system never get a chance to be evaluated.

A better process:

1. Build a candidate pool from multiple systems: vector search, keyword search, hybrid retrieval, rerankers, and reference queries.
2. Add sources found manually by experts or known to contain evidence.
3. Deduplicate by evaluation unit before sending for annotation.
4. Hide retriever names, scores, and ranks from annotators whenever possible.
5. Use a fixed rubric for relevance grades and record evidence spans supporting high grades.
6. Use a second annotator or adjudication for ambiguous cases and high-risk groups.
7. Mark unreviewed documents as `unjudged`, rather than assigning 0 simply because they fell outside the initial pool.
8. Version qrels and record which candidate sources contributed to the pool.

When adding a new retriever, you may need to expand the pool and label newly surfaced results. Expanding qrels must be recorded as a new version; never silently alter qrels while still reporting the same benchmark version.

## 8. Using Validation Only for Retrieval Configuration Selection

Technical decisions should be selected on the development/validation set. For example:

| Component | Tunable Parameters | Must Record |
|---|---|---|
| Embedding | Model ID, dimensions, preprocessing | Model version and embedding configuration |
| Chunking | Chunk size, overlap, parser, semantic boundary | Chunker version and corpus/index snapshot |
| Query transformation | Prompt version, rewrite/compression/translation policy | Template ID/version and trigger conditions |
| Vector retrieval | `topK`, similarity threshold, metric | Search request and provider configuration |
| Keyword retrieval | Analyzer, fields, BM25 parameters | Index schema and analyzer version |
| Hybrid fusion | Candidate depth, RRF `k`, source weights | Fusion algorithm and parameters |
| Reranker | Model ID, candidate count, cutoff | Model version and inference settings |
| Context selection | Token budget, deduplication, source diversity | Final document selection rules |

When testing multiple configurations, log every experiment rather than keeping only the winner. This exposes cases where a team ran hundreds of variants and reported only the highest-scoring one. Select parameters using defined primary metrics while checking slices and guardrails such as latency, cost, ACL correctness, and citation coverage.

## 9. Do Not Turn Validation into a Second Test Set

Validation may be used repeatedly, yet it can still overfit if the team continually inspects individual queries and patches the system for specific failures. To reduce risk:

- Keep validation queries sufficiently diverse rather than limited to easy cases or known bugs.
- Do not dump every encountered bug into validation and optimize directly against it without root-cause categorization.
- Separate main validation from a challenge set for rare edge cases.
- Use cross-validation or multiple folds when data is small and decisions involve many parameters.
- Cap trial counts or explicitly report the total number of experiments executed.
- Reserve a final holdout test whose per-query results are not inspected during tuning.
- When validation becomes overused, construct a fresh development set from new data while keeping the old test set locked if unexposed.

Cross-validation helps leverage small datasets by rotating dev/eval folds. However, it does not replace an independent test set if results across all folds were used to select the final configuration.

## 10. Locking the Holdout Test and Enforcing Access Control

A holdout test requires governance processes, not just a folder named `test`.

One organizational layout:

| Role | Recommended Access |
|---|---|
| Developer | Read development data and validation qrels; no access to test qrels |
| Evaluation owner | Manage test queries, qrels, corpus snapshots, and run the harness |
| Reviewer | View manifests, aggregate reports, and release decisions |
| CI/evaluation service | Run declared configurations on the test set under scoped permissions |

You can keep test qrels in a separate encrypted store readable only by the evaluation service. If the team needs fast feedback, the service can return aggregate metrics, confidence intervals, and per-group alerts without exposing full queries, qrels, or individual failure pairs to developers.

Prevent test data from leaking into:

- Developer prompt-engineering notebooks or example docs.
- Few-shot examples used in query rewriters or rerankers.
- Fine-tuning datasets, synthetic query generators, or prompt optimizers.
- Caches shared across splits.
- Dashboards displaying detailed test contents to people actively tuning the system.

## 11. Running Tests Under a Fixed Protocol

Before running the holdout, lock the protocol so comparisons remain reproducible.

The protocol should define:

1. Dataset version and split name.
2. Query IDs included in the evaluation run.
3. Corpus/index snapshot, document version policy, and metadata filters.
4. Versions of embeddings, retriever, query transformer, fusion, and reranker.
5. `topK`, threshold, candidate depth, context budget, and deduplication rules.
6. Metrics, cutoffs, gain function, and handling of unjudged/unanswerable queries.
7. Random seeds or sampling configuration if stochastic components exist.
8. Number of runs and aggregation method.
9. Access permissions and report export rules.

Never compare two retrievers if one uses a newer corpus snapshot, a different qrels version, or a different cutoff without explicit disclosure. Those differences can yield higher scores unrelated to a better algorithm.

## 12. Manifest for an Evaluation Run

Each experiment should have a machine-readable manifest. Example:

```yaml
experiment_id: rag-retrieval-2026-11-28-017
dataset:
  query_set: rag-ranking-v3
  split: validation
  qrels: rag-qrels-v3
  corpus_snapshot: kb-2026-10-15
retrieval:
  embedding_model: embedding-model-a@2026-10
  chunker_version: chunker-v5
  query_transformer: rewrite-prompt-v4
  retriever: hybrid-v2
  vector_top_k: 30
  keyword_top_k: 30
  fusion: rrf
  fusion_k: 60
  final_top_k: 10
evaluation:
  metrics:
    - mrr@5
    - ndcg@10
    - recall@10
  unit: source_version
  unjudged_policy: exclude_and_report
  random_seed: 1729
```

The manifest above is an example. Prior to the final run, `split` must be `test` and the experiment must use the exact configuration selected on validation. Never tweak retrieval parameters after seeing test results and still call that run an independent confirmation.

Save the manifest alongside ranked outputs, aggregate reports, run timestamps, and commit/configuration hashes. If test data must remain confidential, public reports should contain only permitted summaries; raw runs and qrels reside in an access-controlled evaluation repository.

## 13. Example Workflow for Configuration Selection and Holdout Testing

Suppose a team is choosing `topK`, threshold, and RRF parameters for an internal RAG system.

**Development phase:**

- Use a validation set covering definitions, troubleshooting, error codes, multi-source questions, and follow-ups.
- Run varying `topK` configurations such as 5, 10, and 20.
- Compare vector-only, keyword-only, and hybrid retrieval.
- Select parameters based on nDCG@10, Recall@10, latency, and cost.
- Record all attempted experiments, including poorly performing configurations.

**Configuration freeze phase:**

- Lock the embedding model, chunker, query transformer, filters, fusion, and reranker.
- Record the manifest and commit/config version.
- Stop modifying prompts or thresholds based on individual validation queries once the test run begins.

**Final verification phase:**

- The evaluation owner runs the exact manifest on the holdout test.
- Report MRR/nDCG/Recall at defined cutoffs alongside confidence intervals and slices.
- Check guardrails such as tenant leakage, version correctness, latency, cost, and citation coverage.
- The reviewer approves release or sends it back to development.

If test results fall short, the team can analyze causes at an aggregate level or convert failure themes into a new development set. After modifying the system based on test findings, a fresh holdout or new data slice is required for independent confirmation.

## 14. Controlling Overfitting Across Many Trials

When trying many configurations, the probability of finding one with a high score by chance increases. If you report only the best configuration out of hundreds of trials, validation scores can appear more optimistic than true performance.

Risk-reduction measures:

- Define primary metrics and guardrails before running experiments.
- Formulate a hypothesis for each change, e.g., “hybrid retrieval improves exact error-code matches without hurting semantic queries”.
- Vary one parameter group at a time when isolating root causes; if changing multiple components at once, mark it clearly as a full-pipeline comparison.
- Use paired comparisons on the exact same query IDs to reduce noise between two configurations.
- Estimate confidence intervals via query-level or independent-group bootstrapping.
- Inspect slice-level results and never choose a configuration from a single aggregate score.
- Record trial counts and avoid continually optimizing on tiny fluctuations smaller than metric uncertainty.

With many parameters and small datasets, you can use nested cross-validation: an inner loop selects parameters while an outer loop estimates performance of the selection procedure. For deployed RAG systems, time-based holdouts or locked test sets remain valuable for confirming on fresh data.

## 15. Preventing Leakage from LLMs and Evaluation Tools

Queries and qrels are not the only things that can leak. Auxiliary models or tools can also compromise benchmark independence.

- Never place test queries or qrels into few-shot prompts of a query transformer.
- Never use test examples to generate synthetic training data or fine-tune a reranker.
- When using LLM-as-a-judge, exclude reference answers or relevance grades from scoring prompts unless explicitly required by the evaluation protocol.
- Keep the judge model version and rubric constant across comparisons.
- Never use judge outputs to tune prompts and then report on the same test set as an independent result.
- If a public benchmark may already reside in a model's training data, treat it as a supplementary reference and verify with an internal holdout.
- Never let cached responses or embeddings from test queries be reused in train/dev in ways that expose labels or outputs.

An LLM judge helps scale groundedness or relevance evaluation, yet it cannot fully replace human-verified qrels. For critical decisions, audit manual samples and measure agreement between the judge and human evaluators.

## 16. Choosing Split Strategies by Product Goal

| Goal | Appropriate Split | Extra Checks Needed |
|---|---|---|
| Optimizing retrieval for new questions on the same knowledge base | Intent/conversation-grouped query holdout; same corpus snapshot | Paraphrase leakage and qrels completeness |
| Evaluating on new documents | Source-group holdout | Chunk/version overlap and metadata schema drift |
| Evaluating the system over time | Temporal holdout with point-in-time corpus snapshots | Future documents, version rollouts, and policy changes |
| Multi-tenant evaluation | Tenant-group holdout or tenant-isolation tests | ACLs and cross-tenant leakage |
| Conversational query evaluation | Conversation-group split | All turns of the same conversation stay in the same split |
| Multilingual query evaluation | Group translations/paraphrases of the same intent | Prevent equivalent translations from landing in separate splits |

A product may need multiple parallel benchmarks. Query holdouts reflect performance on new questions; source holdouts reflect generalization to new documents; temporal holdouts reflect evolving data environments. Never collapse every goal into a single score and lose interpretability.

## 17. Monitoring Quality After Deployment

A holdout test is an offline measurement. After deployment, real queries can shift with product changes, users, documents, and time. Combine offline evaluation with production monitoring.

Useful practices:

- Monitor distributions of queries, languages, lengths, and intent types relative to validation/test.
- Perform controlled sampling of production requests for expert supplemental labeling.
- Track drift in the corpus, embeddings, document versions, and query distributions.
- Run shadow or canary deployments before routing full traffic to a new retriever.
- Compare latency, token usage, cost, empty-result rates, and citation validity.
- Create a new benchmark version from freshly sanitized and labeled data.
- Keep old test sets for regression tracking on stable scenarios, but never rely on them solely for continuous tuning.

Once an old test set has been used repeatedly to make decisions, reclassify it as a regression/development set. Build a fresh holdout from a later data period to measure performance independently.

## 18. Checklist Before Publishing Retrieval Results

- Roles of train, validation, test, and challenge sets are clearly documented.
- Query paraphrases, follow-ups, and shared-intent queries reside in the same split.
- Splitting by source, tenant, or time aligns with the generalization goal.
- Chunks and document versions do not leak across splits when evaluating source generalization.
- Each run's corpus snapshot is fixed and versioned.
- Qrels are created independently, follow a rubric, and distinguish grade 0 from unjudged.
- Candidate pools combine multiple sources and control for pooling bias.
- All prompt, embedding, chunking, `topK`, threshold, fusion, and reranker choices rely solely on development/validation.
- Holdout qrels and granular outputs are access-restricted.
- Protocol, metrics, cutoffs, seeds, and manifests are saved alongside experiments.
- Reports include aggregate scores, slices, confidence intervals, and valid query counts.
- LLM judges, few-shot examples, and synthetic data do not use test labels.
- Whenever test results have influenced tuning, the benchmark is reclassified and a new holdout is created for independent confirmation.
- Production monitoring and processes for creating new benchmark versions are established.

## References

- [Introduction to Information Retrieval — Evaluation in Information Retrieval](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-in-information-retrieval-1.html)
- [NIST — Text REtrieval Conference (TREC)](https://trec.nist.gov/)
- [BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models](https://arxiv.org/abs/2104.08663)
- [Google Machine Learning — Data Leakage](https://developers.google.com/machine-learning/crash-course/overfitting/data-leakage)
- [scikit-learn — Cross-validation: evaluating estimator performance](https://scikit-learn.org/stable/modules/cross_validation.html)

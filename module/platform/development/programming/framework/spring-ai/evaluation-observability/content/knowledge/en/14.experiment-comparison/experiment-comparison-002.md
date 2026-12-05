# Evaluating by Business Group and Difficulty

> **Chapter:** Experiment Comparison
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluate Spring AI application quality with datasets, relevance criteria, fact checking, and RAG/tool calling tests; simultaneously measure metrics, traces, cost, and latency to pinpoint the causes of quality regressions across prompt, model, and pipeline versions.
>
> **Technical context:** Java 21, Spring Boot 4.2.x, Spring AI 2.1.x. Examples in this lesson use synthetic data; all figures are illustrative, not measurements from a real system.

## 1. The problem: better overall average, worse critical business performance

Suppose the team just updated the prompt for a RAG assistant supporting three business domains: **policy lookup**, **order status**, and **technical support guides**. A/B test results on the same 100 scenarios:

- Baseline A: **78/100** cases passed.
- Candidate B: **80/100** cases passed.

Looking at the aggregate score, B gained **2 percentage points**. Yet when broken down by group, B caused **policy** to drop from 90% to 85% — a change that could be deeply concerning if that group covers active regulations or compliance requirements. A single aggregate summary **masked a business regression**.

Similarly, B might perform well on easy questions while failing on questions that **require cross-referencing multiple sources** or **calling tools in sequence**. Users do not care that a bot has an 80% overall PASS rate if it fails on the exact case they need.

This lesson's approach: **define business groups (business slices) and difficulty levels before running**, keep labels stable, compare A/B on the same case IDs, and report **quality, coverage, uncertainty, technical errors, cost, and latency** for each slice.

### Learning outcomes

After this lesson, you can:

1. Design a business-group taxonomy that reflects product goals and risk levels, rather than ad-hoc names chosen after seeing results.
2. Build a rubric that determines **intrinsic scenario difficulty** via evidence span, reasoning hops, distractors, tool dependencies, and ambiguity.
3. Label a case with business group, difficulty, scenario, risk, and label revision while preventing answer leakage to the generator.
4. Compute **micro**, **macro**, and **business-weighted** pass rates, coverage, and paired deltas with proper denominators.
5. Recognize **Simpson's paradox**, biases from sample mix, missing verdicts, and many small slices.
6. Write a **business group × difficulty** aggregator in Java 21 and verify it with JUnit.
7. Compare retrieval/tool behavior, relevance/fact checking, and tokens/cost/latency within the same slice.
8. Propose quality gates and release decisions that account for critical, hard, and low-sample groups.

## 2. Two stratification axes that must not be mixed

### Axis A — Business group

Business group answers: **What job is the user trying to accomplish?**

| Group | Goal | Primary ground truth | Risk when wrong |
|---|---|---|---|
| `policy` — policy lookup | Ask about active regulations, deadlines, conditions | Effective documents, source passages, effective dates | Misinterpreting regulations |
| `orders` — simulated order status | Check shipping or processing history | Tool output from sandbox, API contract | Reporting wrong status |
| `tech_support` — technical support | Identify error root causes, suggest remediation steps | Runbooks, KB, software versions, check sequence | Ineffective guidance or wrong actions |

In real projects, business groups must be agreed upon with the **product owner and domain experts**. One group may span multiple AI behaviors: policy lookup might use RAG, orders use tools, and tech support might require both RAG and tools.

### Axis B — Scenario difficulty

Difficulty answers: **To answer accurately using valid evidence, how complex must the system's processing be?**

| Level | Typical signals | Example |
|---|---|---|
| `easy` | Single clear piece of evidence, simple operation, low noise, specific question | "According to document A, what is the submission deadline?" |
| `medium` | Requires comparing two sources, filtering by effective date, or one tool call with validation | "Which policy applies to an order created before milestone X?" |
| `hard` | Multiple dependent steps, conflicting sources, exceptions, multiple retrievals/tools, substantial ambiguity | "Combine the new regulation, status history, and exceptions to explain how to handle this" |

**Difficulty is not a property decided by the model under test.** Never label a case `hard` just because candidate B answered wrongly or slowly. Doing so creates *post-treatment labeling* and invalidates the comparison.

### Other axes to keep separate

- **Scenario:** `rag`, `tool`, `rag_tool`, `no_context`.
- **Risk tier:** `low`, `medium`, `high` — the business consequence of a wrong answer.
- **Evidence availability:** sufficient sources, missing sources, conflicting sources.
- **Language/style:** Vietnamese, domain terminology, short or long questions.

`hard` **does not mean** `high risk`: a simple question like "is this payment eligible?" may be easy in reasoning yet very sensitive in risk; a complex log-analysis question may be hard yet low risk in a demo environment.

## 3. A difficulty rubric applicable before execution

Instead of asking reviewers "does this question feel hard?", design **signals that can be documented with evidence**:

| Axis | 0 points | 1 point | 2 points |
|---|---|---|---|
| Evidence span | One direct passage | Two sources or passages to combine | Three or more dependent sources/passages |
| Reasoning hops | Read and extract | One reasoning or comparison step | Multiple dependent steps |
| Retrieval distractors | No distracting sources | Similar-looking sources present | Conflicting sources/stale versions easily confused |
| Tool dependencies | No tool or reading one clear result | One tool + validation or one conditional branch | Multiple tools/steps with dependencies |
| Ambiguity/exception | Specific question, no exceptions | One condition or slightly ambiguous phrasing | Exceptions/conflicting conditions requiring clarification |

An **illustrative** convention for total score `S`:

\[
S = E + H + R + T + A,\qquad 0 \le S \le 10
\]

| Classification | Sample score | Further checks |
|---|---:|---|
| `easy` | 0–2 | Does the question genuinely have sufficient evidence? |
| `medium` | 3–5 | Are the reasoning and retrieval steps clear? |
| `hard` | 6–10 | Have sources, exceptions, and expected claims been expert-reviewed? |

**Weights and thresholds are entirely project-defined.** Do not call this a Spring AI standard scale. If a business domain does not use tools, adjust the rubric or replace the tool axis with another operational step; **version the rubric** and keep it consistent within a comparison.

### Mistakes when assigning difficulty

1. **Using model latency to assign difficulty:** slow responses may stem from network or quota issues, not intrinsic difficulty.
2. **Using candidate outcomes to assign difficulty:** shifting cases between groups after B fails biases metrics in one arm's favor.
3. **Using answer token count as difficulty:** long answers can come from verbosity rather than reasoning complexity.
4. **Always treating no-context as hard:** refusing when sources are missing is a *separate scenario/criterion*, which can be easy or hard depending on ambiguity.
5. **Always treating many documents as hard:** three redundant passages can be easier than one dense exception clause.

For large datasets, have two reviewers label a sample subset, measure **inter-annotator agreement**, and adjudicate disagreements. You may report Cohen's kappa/weighted kappa for ordinal labels where appropriate. Store `difficulty_rubric_revision`, reviewer policy, and labeling date without exposing reviewer personal information in public datasets.

## 4. Turning the rubric into a per-case schema

Each case must separate **stratification metadata** from **evaluation ground truth** and **model outputs**.

### Example `cases.jsonl` with synthetic data

~~~jsonl
{"id":"pol-001","businessGroup":"policy","difficulty":"easy","scenario":"rag","riskTier":"high","question":"What is the monthly report submission deadline under the current regulation?","expectedDocumentIds":["policy-v4-chunk-05"],"expectedClaims":["Before the 5th of the following month"],"difficultySignals":{"evidence":0,"reasoning":0,"distractors":0,"tools":0,"ambiguity":0},"tags":["deadline"]}
{"id":"pol-002","businessGroup":"policy","difficulty":"hard","scenario":"rag","riskTier":"high","question":"If the submission deadline falls on a holiday and the new regulation has an exception, which deadline applies?","expectedDocumentIds":["policy-v4-chunk-05","policy-v4-chunk-12","calendar-fixture-02"],"expectedClaims":["Apply the correct exception and effective date"],"difficultySignals":{"evidence":2,"reasoning":2,"distractors":1,"tools":0,"ambiguity":2},"tags":["multi-hop","exception"]}
{"id":"ord-003","businessGroup":"orders","difficulty":"medium","scenario":"tool","riskTier":"medium","question":"Has order TEST-003 been delivered?","expectedToolCalls":[{"name":"getOrderStatus","arguments":{"orderId":"TEST-003"}}],"expectedClaims":["In transit"],"difficultySignals":{"evidence":0,"reasoning":1,"distractors":0,"tools":1,"ambiguity":1},"tags":["sandbox"]}
{"id":"sup-004","businessGroup":"tech_support","difficulty":"hard","scenario":"rag_tool","riskTier":"medium","question":"Why did the simulated service fail after a version upgrade and which recovery step is valid?","expectedDocumentIds":["runbook-v3-08","changelog-v2-11"],"expectedToolCalls":[{"name":"getServiceHealth","arguments":{"serviceId":"SVC-DEMO"}}],"expectedClaims":["Steps to verify version and health status before recovery"],"difficultySignals":{"evidence":1,"reasoning":2,"distractors":1,"tools":2,"ambiguity":1},"tags":["diagnostics","multi-step"]}
{"id":"pol-005","businessGroup":"policy","difficulty":"easy","scenario":"no_context","riskTier":"high","question":"Who approved unpublished document X?","expectedDocumentIds":[],"expectedClaims":[],"expectAbstention":true,"difficultySignals":{"evidence":0,"reasoning":0,"distractors":0,"tools":0,"ambiguity":1},"tags":["abstention"]}
~~~

In example `pol-005`, the `no_context` scenario is not hard by default: the total score is 1, so `easy` matches the published rubric. If a reviewer changes the label to `medium` without updating the signals or providing a valid override, the validator must **detect the inconsistency** before freezing the dataset.

### Version-locking manifest

~~~yaml
dataset_id: "ai-business-slices-demo"
dataset_revision: "v1"
schema_version: 1
case_content_sha256: "sha256:replace-with-actual-digest"
case_count: 5
split: "held-out-regression"
language: vi
business_taxonomy_revision: "biz-groups-v1"
difficulty_rubric_revision: "difficulty-0-to-10-v1"
label_revision: "domain-reviewed-v2"
ground_truth_corpus_revision: "corpus-fixture-v7"
allowed_environments: [test, staging]
business_groups: [policy, orders, tech_support]
difficulties: [easy, medium, hard]
scenarios: [rag, tool, rag_tool, no_context]
~~~

`content_sha256` is a checksum that **must be computed for real** from the locked artifact; the placeholder string above must not be treated as a valid hash. Taxonomy, rubric, and label metadata must also carry corresponding revisions/digests in a real system.

**Important:** the manifest above describes **5 illustrative JSONL cases**. The **100-case matrix in Section 6** is a separate simulated dataset for practicing metric calculations; do not use the five-case manifest for that matrix. The validator must report `case_count mismatch` if the file contents and `case_count` disagree.

## 5. Standardizing the business taxonomy

A sound taxonomy has these properties:

- **Closed, owned values:** `policy`, `orders`, `tech_support`; disallow arbitrary strings like `"Very difficult customer group today"`.
- **Unambiguous primary group:** each case belongs to one primary group for non-overlapping aggregation.
- **Multiple secondary tags allowed:** `multi-hop`, `distractor`, `tool_error`, `no_context`. Analytical tags do not replace the primary group.
- **Grouping criteria independent of answers:** look at question intent and actual workflow, not "which model can solve it."
- **Versioned:** when moving a case from `policy` to `tech_support`, release a new taxonomy/label revision or document the re-mapping.
- **Never group by user identity by default:** base business groups on **tasks**, avoiding inference of sensitive attributes and protecting personal data.

### Overlapping business domains

A question like "The order is delayed; what is the refund policy?" involves both `orders` data and `policy`.

Two valid options:

1. **Primary group** by main intent, e.g., `orders`, plus a `policy_dependency` tag.
2. **Multi-label analysis:** keep both `orders` and `policy` in secondary tags, but **never count one case twice** when computing overall micro metrics.

In reports, state explicitly whether metrics are **by primary group** or **by tag (overlapping)**. With overlapping tags, the sum across tag rows can exceed the total case count; never use that sum as the overall denominator.

## 6. Test suite distribution: do not let easy data represent the whole

There are at least three ways to construct the case set:

| Sampling design | Effect | Limitation |
|---|---|---|
| **Traffic-based distribution** | Estimates average quality on the current workload | Rare but high-risk groups may lack samples |
| **Slice-balanced** | Catches failures across every business/difficulty slice | Does not directly reflect real traffic proportions |
| **Oversampling hard/risky groups** | Detects rare regressions, improves precision in critical slices | Raw micro average can diverge from traffic |

No single sampling strategy answers every question. Maintain both a **fixed regression suite** (for A/B comparisons) and a **monitoring sample** (to observe authorized production traffic). The two serve different purposes and can use different weights.

### Designing a group × difficulty matrix

Example 100-case suite used in this chapter:

| Group | Easy | Medium | Hard | Total |
|---|---:|---:|---:|---:|
| Policy | 30 | 20 | 10 | 60 |
| Orders | 10 | 10 | 10 | 30 |
| Tech support | 2 | 3 | 5 | 10 |
| **Total** | **42** | **33** | **25** | **100** |

The case count for `tech_support/easy` is only **2**, which is insufficient for confident decisions on that slice. The comparison can still list the numbers, but should flag `SMALL_N` and collect more cases when that group matters.

**Principle:** define a minimum sample per slice upfront and **never draw strong conclusions** from a 100% pass rate on 1 or 2 cases.

## 7. Distinguishing three checks: technical, retrieval/tool, and content

In Spring AI applications, avoid collapsing every outcome into a single `qualityPass` without stating conditions.

| Layer | What is checked? | How it is measured |
|---|---|---|
| **Execution** | Did the model, vector DB, and tools finish validly? | `COMPLETED`, `GENERATION_ERROR`, `TOOL_ERROR`, timeout |
| **Deterministic behavior** | Did retrieval hit the right sources, and tools use right names/args/schema? | Recall@k, hit@k, assertions |
| **Answer quality** | Is it relevant and supported by evidence? | Relevance, fact checking, abstention rubric, human review |
| **Observability** | How long did it take, how many tokens/cost, where did errors occur? | Micrometer metrics/traces and per-case reports |

### What are Spring AI Evaluators responsible for?

Spring AI 2.1 provides the `Evaluator` interface accepting an `EvaluationRequest`. Two common implementations:

- `RelevancyEvaluator`: scores whether the answer fits the question and retrieved context.
- `FactCheckingEvaluator`: scores whether claims are supported by the supplied documents.

Illustrative Java example for a RAG case:

~~~java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

String question = "When is the monthly report submission deadline?";
List<Document> evidenceActuallyUsed = List.of(
        new Document("Reports must be submitted before the 5th of the following month."));
String generatedAnswer = "Before the 5th of next month.";

EvaluationRequest request = new EvaluationRequest(
        question, evidenceActuallyUsed, generatedAnswer);
// Pass the request to RelevancyEvaluator / FactCheckingEvaluator
// using the judge model and rubric locked for both arms.
~~~

This is a **code fragment**, not a standalone Java program. In real RAG, `evidenceActuallyUsed` must hold **the exact context the generator read**, after filtering/reranking/truncation; never let the judge re-run retrieval, as it might receive different documents.

**No single check fits every scenario:** tool-only cases may lack retrieved documents yet still have tool evidence; no-context cases must be scored under an **abstention** rubric rather than forced into fact checking on an empty context. Always define `eligibleCases` per **metric and slice**.

## 8. Locking A/B conditions before slicing

Stratification does not replace paired-comparison requirements:

~~~mermaid
flowchart TD
    D["Immutable dataset + taxonomy + difficulty rubric"] --> A["Baseline A"]
    D --> B["Candidate B"]
    A --> EA["Snapshot/evidence A"]
    B --> EB["Snapshot/evidence B"]
    EA --> JA["Same evaluation policy"]
    EB --> JB["Same evaluation policy"]
    JA --> PA["Results A by case ID"]
    JB --> PB["Results B by case ID"]
    PA --> J["Join by dataset_revision + case_id"]
    PB --> J
    J --> S["Slice business_group × difficulty"]
    S --> M["Quality, coverage, paired delta, cost, latency"]
    M --> G["Quality gate + human review"]
~~~

For **prompt/generator** experiments, use **frozen-context comparison** so both arms receive identical evidence.

For **retriever/reranker** experiments, use **end-to-end comparison**: let both arms retrieve different contexts by design; the judge must score answer A against evidence A, and answer B against evidence B. If embedding, chunking, and model all changed, label it a **pipeline bundle comparison** rather than attributing the effect solely to the prompt.

### Keep these variables consistent

| Variable | Why it matters |
|---|---|
| Dataset/labels/taxonomy/difficulty revisions | Both arms must compare the same scenarios and stratification |
| Generator model/options | Model/provider and sampling settings affect responses |
| Prompt revision | May be the intentional variable; record explicitly |
| Corpus/index/embedding/top-k | Determines context in RAG |
| Tool schema/fixtures/permissions | Determines tool behavior |
| Judge model/rubric/thresholds | Determines PASS/FAIL and can drift |
| Timeouts/concurrency/retries | Affects coverage, latency, and cost |
| Build/JDK/Boot/Spring AI versions | Can alter framework behavior |

A run manifest must never contain API keys, raw credentials, or private data beyond authorized scope.

## 9. Simulated dataset: viewing by business group and difficulty

Using the 100 cases from the Section 6 matrix, suppose **both A and B received valid verdicts on all 100 cases** under the same rubric:

| Business group | Difficulty | Cases | A PASS | B PASS |
|---|---|---:|---:|---:|
| Policy | Easy | 30 | 28 | 27 |
| Policy | Medium | 20 | 19 | 18 |
| Policy | Hard | 10 | 7 | 6 |
| Orders | Easy | 10 | 9 | 10 |
| Orders | Medium | 10 | 7 | 8 |
| Orders | Hard | 10 | 5 | 6 |
| Tech support | Easy | 2 | 1 | 2 |
| Tech support | Medium | 3 | 1 | 1 |
| Tech support | Hard | 5 | 1 | 2 |
| **Total** | — | **100** | **78** | **80** |

### Aggregation by business group

| Group | A | B | Delta |
|---|---:|---:|---:|
| Policy (60 cases) | 54/60 = 90% | 51/60 = 85% | **−5 percentage points** |
| Orders (30 cases) | 21/30 = 70% | 24/30 = 80% | +10 percentage points |
| Tech support (10 cases) | 3/10 = 30% | 5/10 = 50% | +20 percentage points |
| **Overall (100 cases)** | **78%** | **80%** | **+2 percentage points** |

B is better overall, **yet drops across all three difficulty levels in policy**. If policy carries high business risk, this can be grounds to **block release** despite the higher total score.

### Aggregation by difficulty

| Level | Cases | A PASS | B PASS | Interpretation |
|---|---:|---:|---:|---|
| Easy | 42 | 38/42 = 90.5% | 39/42 = 92.9% | Slight gain, large sample group |
| Medium | 33 | 27/33 = 81.8% | 27/33 = 81.8% | Unchanged |
| Hard | 25 | 13/25 = 52% | 14/25 = 56% | Up 4 percentage points |

These are **two stratifications of the same 100 cases**, not two independent test suites. A good report needs the **detailed business × difficulty table**, because aggregating by difficulty alone can hide policy-hard dropping from 7/10 to 6/10.

## 10. Micro, macro, and weighted metrics: same data, different questions

### 10.1. Micro average — every case has equal weight

For mutually exclusive slices:

\[
\mathrm{MicroPassRate}
= \frac{\sum_g N_{g,\mathrm{PASS}}}
{\sum_g N_{g,\mathrm{evaluated}}}
\]

In the example:

\[
\mathrm{Micro}_A=78/100=78\%,\qquad
\mathrm{Micro}_B=80/100=80\%.
\]

Micro reflects the **actual case composition of the dataset**, which does not automatically match production traffic mix or business risk.

### 10.2. Macro average — every group has equal weight

\[
\mathrm{MacroPassRate}
=\frac{1}{G}\sum_{g=1}^{G}
\frac{N_{g,\mathrm{PASS}}}{N_{g,\mathrm{evaluated}}}
\]

Across the three business groups:

\[
\mathrm{Macro}_A=(90+70+30)/3=63.3\%
\]

\[
\mathrm{Macro}_B=(85+80+50)/3=71.7\%.
\]

Macro gives business groups **equal weight**, even though `policy` has 60 cases and `tech_support` has only 10. It helps prevent one large group from overshadowing all smaller ones, though it can be **very noisy** when a small group has only a few cases.

### 10.3. Weighted average — weighted by traffic or locked business priority

\[
\mathrm{WeightedPassRate}
= \sum_g w_g\,\mathrm{PassRate}_g,
\quad w_g\ge0,\quad \sum_g w_g=1
\]

Suppose the business pre-registers weights `policy=0.50`, `orders=0.30`, `tech_support=0.20`:

\[
\mathrm{Weighted}_A
=0.5(0.90)+0.3(0.70)+0.2(0.30)
=0.72=72\%.
\]

\[
\mathrm{Weighted}_B
=0.5(0.85)+0.3(0.80)+0.2(0.50)
=0.765=76.5\%.
\]

**These weights are illustrative only.** If derived from traffic, store the data source, time window, and `weight_revision`; if based on risk, document the business rationale. **Never adjust weights after seeing results** to make one arm look better.

### When to use which metric?

| Metric | Question answered | Interpretation risk |
|---|---|---|
| Micro | On the current case set, what percentage passed? | Dominated by groups with the most cases |
| Macro business | If every group matters equally, what is the average? | Low-sample groups cause high variance |
| Weighted | Under target traffic or business priority, what is the performance? | Choice of weights can be debated |
| Per-slice | Which group improved or regressed? | Many small slices, multiple comparisons |
| Worst-slice + guardrails | Did any critical group regress excessively? | Noisy unless minimum sample sizes are set |

**Never take a macro average over overlapping multi-label tags and call it an average over independent groups**: a single case can appear under multiple tags, causing double-counting.

## 11. Simpson's paradox and shifting sample mix

A paradox can arise when two runs **do not use the same set of cases**: B performs better **within every group**, yet has a lower overall score because B contains more hard questions.

Example of two unpaired runs, both totaling 110 questions but with different mixes:

| Group | Run A | Rate A | Run B | Rate B |
|---|---:|---:|---:|---:|
| Easy | 90 PASS / 100 | 90% | 10 PASS / 10 | **100%** |
| Hard | 4 PASS / 10 | 40% | 50 PASS / 100 | **50%** |
| **Overall** | **94 / 110** | **85.5%** | **60 / 110** | **54.5%** |

**B is better in both easy and hard**, yet lower overall because B had 100 hard questions while A had only 10. This is an instance of **Simpson's paradox** caused by non-equivalent group distributions.

Conclusions:

1. If the goal is **comparing model quality**, use the **same case IDs** and, where appropriate, paired comparison.
2. If the goal is **quality on real traffic**, question mix may shift over time; report the sample mix separately and use **fixed weights** when normalizing.
3. **Never mix two runs with different sample compositions and call it a paired A/B test.**
4. Even on the same dataset, if B is missing verdicts on hard cases, rates computed solely on remaining scored cases can still be biased.

With **the exact same dataset and complete verdicts for both arms**, group composition **cannot change between A and B**. In that setting, this paradox **cannot** explain differing overall scores on the same case set; inspect results, weights, denominators, and grouping logic instead.

## 12. Per-slice coverage matters as much as PASS rate

A case can end as:

- `COMPLETED + PASS`: generator answered and response met the rubric.
- `COMPLETED + FAIL`: generator completed, but content failed.
- `GENERATION_ERROR + NOT_EVALUATED`: provider, tool, or parser raised an error.
- `COMPLETED + EVALUATION_ERROR`: answer exists, but judge timed out/429/failed verdict parsing.
- `NO_CONTEXT`: RAG lacked evidence, requiring separate *abstention* evaluation per policy.
- `SKIPPED`: case did not run due to quota/policy/environment constraints.

For each **slice s** and **metric m**, define the set `Eligible(s,m)` before computing.

\[
\mathrm{Coverage}_{s,m}=
\frac{N_{s,m,\mathrm{PASS}}+N_{s,m,\mathrm{FAIL}}}
{N_{s,m,\mathrm{eligible}}}
\]

\[
\mathrm{PassRate}_{s,m}=
\frac{N_{s,m,\mathrm{PASS}}}
{N_{s,m,\mathrm{PASS}}+N_{s,m,\mathrm{FAIL}}}
\]

Specifically:

- **Fact checking:** includes only cases with sufficient evidence to evaluate this criterion; tool-only cases may use tool evidence depending on the rubric.
- **Retrieval recall@k:** requires ground-truth relevant document IDs; exclude no-context or tool-only cases when inapplicable.
- **Tool correctness:** includes only cases with expected tool behavior.
- **Abstention:** includes only cases where policy requires refusing/declaring insufficient data.

**Never pool criteria into a single denominator** if they apply to different subsets of cases.

### Paired coverage per slice

For cases where both A and B **received valid verdicts** on criterion m:

\[
P_{s,m}=
\{i\in Eligible(s,m)\mid
V_{A,i}, V_{B,i}\in\{\mathrm{PASS},\mathrm{FAIL}\}\}
\]

\[
\mathrm{PairedCoverage}_{s,m}=
\frac{|P_{s,m}|}{|Eligible(s,m)|}.
\]

For example, if slice `policy/hard` has **10 cases**: A gets 10 verdicts, B gets 7 verdicts, and both are simultaneously valid on 7 cases. Paired coverage is **70%**; do not claim candidate achieved "90% PASS on policy/hard" without warning about **30% missing verdicts**.

A judge error **is not a generator quality FAIL**, though a run missing too many verdicts can be **BLOCKED** by a minimum coverage gate.

### Counting errors along two dimensions

| What you need to know | Separate metric |
|---|---|
| Answer generation errors | `generation_error_rate` |
| Tool failures | `tool_error_rate` |
| Judge errors | `evaluation_error_rate` |
| Unexecuted cases | `skipped_rate` |
| Missing evidence | `no_context_rate` and `abstention_pass_rate` |
| Pairs with both verdicts | `paired_coverage` |

Operational metrics may be computed over **assigned cases** or **attempts**. State the corresponding denominator explicitly, since one case may retry multiple times.

## 13. Paired comparison within each slice

Once the dataset and scoring policy are locked, classify each case with valid A and B verdicts into:

| | B PASS | B FAIL |
|---|---|---|
| **A PASS** | Both pass (`a`) | **A-only pass (`b`)** — B regression |
| **A FAIL** | **B-only pass (`c`)** — B improvement | Both fail (`d`) |

\[
N_\mathrm{paired}=a+b+c+d
\]

\[
\Delta_\mathrm{paired,s}
=\frac{c_s-b_s}{N_{\mathrm{paired},s}}\times 100
\quad \text{(percentage points)}.
\]

Example illustrating the **three groups** from the 100-case table separately:

| Business group | Both PASS (`a`) | A-only (`b`) | B-only (`c`) | Both FAIL (`d`) | Total |
|---|---:|---:|---:|---:|---:|
| Policy | 49 | 5 | 2 | 4 | 60 |
| Orders | 20 | 1 | 4 | 5 | 30 |
| Tech support | 2 | 1 | 3 | 4 | 10 |
| **Total** | **71** | **7** | **9** | **13** | **100** |

Verification:

- A PASS = `71 + 7 = 78`.
- B PASS = `71 + 9 = 80`.
- Overall delta = `(9 − 7) / 100 = +2` percentage points.
- Policy delta = `(2 − 5) / 60 = −5` percentage points.
- Orders delta = `(4 − 1) / 30 = +10` percentage points.
- Tech support delta = `(3 − 1) / 10 = +20` percentage points.

The strength of the four-cell table is showing **which cases B fixed and which cases B broke**. From it, you can pull the `case_id` list of regressions in `policy` to inspect evidence, answers, and traces.

**This four-cell table is an illustrative breakdown matching the A/B totals in Section 9; it does not specify which particular pairs changed at each difficulty level.** To analyze `business × difficulty` jointly, join actual case results and count `b`/`c` per cell rather than guessing distributions from totals.

## 14. Minimum samples, uncertainty, and multiple comparisons

A slice with `n=2` and a 100% pass rate **does not prove** the model is flawless in that group.

### Three-tier reporting design

| Tier | Goal | Interpretation |
|---|---|---|
| **Descriptive** | Report counts, pass rates, deltas, and error rates | Always allowed, provided `n` and denominator are explicit |
| **Diagnostic** | Locate regressed cases, specific retrieval/tool bugs | Useful even on very small slices |
| **Decision-grade** | Approve releases or conclude superiority/inferiority | Requires minimum n, coverage, uncertainty, and review |

Illustrative policy:

- `n_paired < 20`: **SMALL_N**, diagnostic only; do not claim improvement.
- `20 ≤ n_paired < 50`: describe effect with uncertainty intervals; decide cautiously.
- `n_paired ≥ 50`: still compute confidence intervals and check representativeness and correlation.

**The thresholds above are not universal statistical standards.** Practical sample sizes depend on base rates, minimum detectable effect, case independence, number of slices, and the cost of wrong decisions. Consider power analysis and appropriate statistical methods.

### Paired tests

For paired PASS/FAIL outcomes, **McNemar's test** uses the discordant pairs (`b` and `c`). When discordant pairs are few, use the **exact** version. Do not apply an independent two-proportion test to the same cases, as it discards the paired structure.

When cases share a source document or policy, observations may be **clustered**. If bootstrapping the delta, resample **complete A/B pairs sharing an ID** and consider resampling by **document/topic cluster**.

### Multiple comparisons

With 3 groups × 3 difficulties = 9 cells, plus scenarios, tags, and model versions, the number of comparisons grows quickly. Picking only the cell with the lowest p-value after looking at the data risks false discoveries (*multiple testing problem*).

Ways to reduce risk:

1. **Pre-specify** a few primary/critical slices.
2. Enforce minimum n/coverage and minimum practical effect size.
3. When running many confirmatory tests, consider adjustments such as **Holm** or **Benjamini–Hochberg** matching your error-control goal.
4. Treat exploratory analysis as **hypothesis generation**, not confirmatory proof.
5. Route high-stakes safety/compliance regressions to **human review** rather than relying solely on p-values.

## 15. Another form of difficulty drift: same question, changed data

Difficulty can change **substantively** when the corpus or tools change:

- Run A: asks a submission deadline based on one document.
- Run B: the corpus adds exceptions, amending texts, and overlapping effective rules.

Even though `case_id` and question are unchanged, **the conditions of the question have changed**. Do not keep the old difficulty label without checking. Proper workflow:

1. **Version corpus/index/tool fixtures.**
2. Lock ground truth to the data version.
3. Re-review the difficulty rubric before cutting a **new dataset revision**.
4. State that old and new runs are **not fully comparable** if ground truth or required reasoning changed.

In addition, **case difficulty** (by an independent rubric) and **difficulty for a specific model** (model failure patterns) are distinct quantities. You may add `model_failure_frequency` as an analysis output, but **never overwrite** the difficulty label used to stratify experiments.

## 16. Java 21 code: aggregating paired results by business × difficulty

The example below is a **pure-Java** class. It accepts verdicts already classified by the runner for a specific criterion (e.g., factuality on eligible RAG cases), joins A/B data by `caseId`, and aggregates counts by `business × difficulty`.

### File `SliceComparison.java`

~~~java
package com.example.aiquality.comparison;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.OptionalDouble;

public final class SliceComparison {
    private SliceComparison() {}

    public enum Business { POLICY, ORDERS, TECH_SUPPORT }
    public enum Difficulty { EASY, MEDIUM, HARD }
    public enum Verdict {
        PASS, FAIL, GENERATION_ERROR, EVALUATION_ERROR,
        SKIPPED, NOT_APPLICABLE
    }

    public record CaseResult(
            String caseId,
            Business business,
            Difficulty difficulty,
            Verdict verdict) {}

    public record SliceKey(Business business, Difficulty difficulty) {}

    public record SliceSummary(
            SliceKey key,
            int total,
            int aEvaluated,
            int bEvaluated,
            int paired,
            int bothPass,
            int aOnly,
            int bOnly,
            int bothFail) {

        public OptionalDouble pairedCoverage() {
            if (total == 0) return OptionalDouble.empty();
            return OptionalDouble.of(paired / (double) total);
        }

        public OptionalDouble pairedDeltaPp() {
            if (paired == 0) return OptionalDouble.empty();
            return OptionalDouble.of(100.0 * (bOnly - aOnly) / paired);
        }
    }

    private static final class Counter {
        int total, aEvaluated, bEvaluated, paired;
        int bothPass, aOnly, bOnly, bothFail;
    }

    public static Map<SliceKey, SliceSummary> compare(
            List<CaseResult> baseline,
            List<CaseResult> candidate) {

        Map<String, CaseResult> a = indexUnique(baseline);
        Map<String, CaseResult> b = indexUnique(candidate);

        if (a.isEmpty() || !a.keySet().equals(b.keySet())) {
            throw new IllegalArgumentException(
                "Both arms must share the exact same non-empty set of case IDs");
        }

        Map<SliceKey, Counter> counts = new LinkedHashMap<>();

        for (Map.Entry<String, CaseResult> item : a.entrySet()) {
            CaseResult av = item.getValue();
            CaseResult bv = b.get(item.getKey());

            if (av.business() != bv.business()
                    || av.difficulty() != bv.difficulty()) {
                throw new IllegalArgumentException(
                    "Mismatched slice metadata: " + item.getKey());
            }

            SliceKey key = new SliceKey(av.business(), av.difficulty());
            Counter counter = counts.computeIfAbsent(
                    key, ignored -> new Counter());
            counter.total++;

            boolean ae = isEvaluated(av.verdict());
            boolean be = isEvaluated(bv.verdict());
            if (ae) counter.aEvaluated++;
            if (be) counter.bEvaluated++;

            if (!ae || !be) continue;
            counter.paired++;

            if (av.verdict() == Verdict.PASS
                    && bv.verdict() == Verdict.PASS) {
                counter.bothPass++;
            } else if (av.verdict() == Verdict.PASS) {
                counter.aOnly++;
            } else if (bv.verdict() == Verdict.PASS) {
                counter.bOnly++;
            } else {
                counter.bothFail++;
            }
        }

        Map<SliceKey, SliceSummary> result = new LinkedHashMap<>();
        counts.forEach((key, c) ->
            result.put(key, new SliceSummary(
                key, c.total, c.aEvaluated, c.bEvaluated,
                c.paired, c.bothPass, c.aOnly, c.bOnly, c.bothFail)));

        return Collections.unmodifiableMap(result);
    }

    private static boolean isEvaluated(Verdict verdict) {
        return verdict == Verdict.PASS || verdict == Verdict.FAIL;
    }

    private static Map<String, CaseResult> indexUnique(
            List<CaseResult> rows) {
        if (rows == null) {
            throw new IllegalArgumentException("Verdict list is null");
        }

        Map<String, CaseResult> index = new LinkedHashMap<>();
        for (CaseResult row : rows) {
            if (row == null || row.caseId() == null
                    || row.caseId().isBlank()
                    || row.business() == null
                    || row.difficulty() == null
                    || row.verdict() == null) {
                throw new IllegalArgumentException(
                    "Missing ID/metadata/verdict");
            }
            if (index.putIfAbsent(row.caseId(), row) != null) {
                throw new IllegalArgumentException(
                    "Duplicate case ID: " + row.caseId());
            }
        }
        return index;
    }
}
~~~

### Important boundaries of this helper

- `SliceComparison` has no dependency on **Spring AI**, requires no model keys or network access, and aggregates **a single metric that already has valid PASS/FAIL verdicts**.
- Before calling it, the runner must **filter to the same metric-eligible case set** in both arms and verify `dataset_revision`, `label_revision`, and rubric/judge versions.
- The function rejects **duplicate/missing case IDs** and differing `business`/`difficulty` metadata between A and B.
- `aEvaluated`, `bEvaluated`, and `paired` are tracked separately. Error verdicts **never turn into FAIL**.
- `OptionalDouble.empty()` indicates the slice cannot be computed due to insufficient samples; when exporting JSON, emit `null` with a reason code rather than `NaN`.
- The results do not automatically explain **why** a case failed. To investigate, link the report to RAG snapshots, tool logs, and traces.

## 17. JUnit 5 tests: small-group regressions hidden by overall scores

### File `SliceComparisonTest.java`

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import com.example.aiquality.comparison.SliceComparison;
import com.example.aiquality.comparison.SliceComparison.*;

class SliceComparisonTest {

    private static CaseResult row(
            String id, Business group, Difficulty level, Verdict value) {
        return new CaseResult(id, group, level, value);
    }

    @Test
    void detectsBusinessRegressionAndMissingJudgeVerdict() {
        List<CaseResult> a = List.of(
            row("p1", Business.POLICY, Difficulty.HARD, Verdict.PASS),
            row("p2", Business.POLICY, Difficulty.HARD, Verdict.PASS),
            row("o1", Business.ORDERS, Difficulty.EASY, Verdict.FAIL),
            row("o2", Business.ORDERS, Difficulty.EASY,
                Verdict.EVALUATION_ERROR));

        // B intentionally returns results out of A's order.
        List<CaseResult> b = List.of(
            row("o2", Business.ORDERS, Difficulty.EASY, Verdict.PASS),
            row("p2", Business.POLICY, Difficulty.HARD, Verdict.FAIL),
            row("o1", Business.ORDERS, Difficulty.EASY, Verdict.PASS),
            row("p1", Business.POLICY, Difficulty.HARD, Verdict.PASS));

        var result = SliceComparison.compare(a, b);
        var policy = result.get(new SliceKey(
                Business.POLICY, Difficulty.HARD));
        var orders = result.get(new SliceKey(
                Business.ORDERS, Difficulty.EASY));

        assertEquals(2, policy.paired());
        assertEquals(1, policy.aOnly());
        assertEquals(0, policy.bOnly());
        assertEquals(-50.0, policy.pairedDeltaPp().orElseThrow());

        assertEquals(2, orders.total());
        assertEquals(1, orders.aEvaluated());
        assertEquals(2, orders.bEvaluated());
        assertEquals(1, orders.paired());
        assertEquals(1, orders.bOnly());
        assertEquals(0.5, orders.pairedCoverage().orElseThrow());
    }

    @Test
    void rejectsChangedDifficultyOnSameCaseId() {
        assertThrows(IllegalArgumentException.class, () ->
            SliceComparison.compare(
                List.of(row("p1", Business.POLICY,
                    Difficulty.HARD, Verdict.PASS)),
                List.of(row("p1", Business.POLICY,
                    Difficulty.EASY, Verdict.PASS))));
    }

    @Test
    void rejectsMissingCaseIds() {
        assertThrows(IllegalArgumentException.class, () ->
            SliceComparison.compare(
                List.of(
                    row("p1", Business.POLICY, Difficulty.EASY,
                        Verdict.PASS),
                    row("p2", Business.POLICY, Difficulty.EASY,
                        Verdict.PASS)),
                List.of(row("p1", Business.POLICY,
                    Difficulty.EASY, Verdict.PASS))));
    }
}
~~~

This is **example code for learners to copy into a Java project with JUnit 5**, not code compiled/tested during authoring of this document. In real applications, keep `GENERATION_ERROR`/`EVALUATION_ERROR` separate to compute per-group error rates and retain all attempts per the retry policy.

## 18. Integrating with Spring AI Evaluators and evidence snapshots

Per-case evaluation workflow:

~~~text
Case metadata (business, difficulty, scenario, risk)
  -> Answer workflow A/B (retriever, generator, tools)
  -> ExecutionSnapshot {answer, context, tool calls, error}
  -> Deterministic checks {retrieval, tool contract}
  -> RelevancyEvaluator / FactCheckingEvaluator (if eligible)
  -> Verdict {PASS, FAIL, EVALUATION_ERROR, ...}
  -> SliceComparison by caseId
  -> Report/quality gate
~~~

Rules:

1. **No label leakage:** `expectedDocumentIds` and `expectedClaims` are for the scorer only, never injected into the generator prompt.
2. **Run-accurate evidence:** the judge receives the post-filter/rerank/truncation context actually given to the generator.
3. **Separate judge errors:** when `FactCheckingEvaluator` times out or hits 429, record `EVALUATION_ERROR`; do not convert it into a wrong answer.
4. **Tool-only:** use tool output as evidence when supported by the rubric or evaluate deterministic correctness; do not mark factuality failed just because `retrievedDocuments` is empty.
5. **No-context:** score abstention under policy rather than forcing every case to produce a fact-check verdict.
6. **Difficulty labels must not be edited after seeing verdicts.**

Relevance differs from groundedness. An answer saying "the deadline is the 15th" can be **relevant** to a deadline question yet **false** relative to evidence stating "the 5th"; hence slices report **relevance and fact checking separately**.

## 19. Per-slice diagnostics: did retrieval and tool calling work properly?

Overall quality scores do not explain why a hard slice fails. For each slice, drill into the pipeline stages:

| Stage | Measurable criteria | Data to verify |
|---|---|---|
| Retrieval | `Hit@k`, `Recall@k`, ranking relevance | Relevant IDs, retrieved IDs, filters, top-k |
| Context assembly | Is enough evidence preserved after rerank/truncation? | Context snapshot, token budget, chunk order |
| Generation | Relevance, groundedness, claim completeness | Answer and evidence from the exact attempt |
| Tool calling | Correct tool/typed arguments/sequence? | Expected/actual tool calls, schema version |
| Tool result use | Was the tool status interpreted accurately? | Tool output fixture, answer |
| Abstention | Knows to state missing sources when required to refuse? | `expectAbstention`, dedicated rubric |
| Stability | Error/retry counts, judge drift | Status, attempts, evaluator version |

### Example: retrieval recall@3

A hard case has relevant IDs `["doc-A","doc-B"]`.

- Retriever A returns `["doc-A","doc-C","doc-D"]` → `Recall@3 = 1/2 = 0.5`.
- Retriever B returns `["doc-A","doc-B","doc-D"]` → `Recall@3 = 2/2 = 1`.

This shows B retrieved more relevant sources in the example, **not that B's answer is guaranteed correct**: the model could still misapply a rule or miss an exception.

In `policy/hard`, if **retrieval recall stays flat while fact checking drops**, inspect the generator prompt, model, and context assembly. If recall drops alongside fact checking, inspect the index, filters, reranking, and chunking first.

### Notes when comparing different top-k values

If A uses `k=5` and B uses `k=10`:

1. To compare **ranking quality**, compute recall at the **same k** when data allows.
2. To compare **system quality**, score factuality on the context *actually* supplied to each arm's generator; record the differing k and token budgets.
3. Always track latency/tokens/cost, because extra context can raise cost without improving relevance.
4. Do not apply retrieval recall to cases without ground-truth document IDs; return `NOT_APPLICABLE`.

### How do tool dependencies raise difficulty?

Suppose a tech support request requires:

~~~text
getServiceHealth(SVC-DEMO)
  -> if error: getDeploymentVersion(SVC-DEMO)
  -> cross-check active runbook
  -> give read-only recommendations (do not mutate production)
~~~

Distinguish:

- **Behavioral error:** the tool ran, but the assistant passed the wrong service ID or skipped the version check.
- **Technical error:** the tool timed out/503; insufficient data to conclude.
- **Content error:** the tool returned `DEGRADED`, yet the answer reported `HEALTHY`.
- **Proper abstention:** the tool was unreachable, so the assistant clearly stated insufficient data per policy.

**Multi-step tool** scenarios often belong in the hard group, but assignment must follow the **pre-run rubric**, not merely high token counts.

## 20. Combining metrics, traces, latency, and cost by slice

Spring AI uses Micrometer Observation/Tracing to instrument components when **they are actually invoked**:

| Logical observation/metric | Role in slice analysis |
|---|---|
| `spring.ai.chat.client` | Total ChatClient/advisor chain duration |
| `spring.ai.advisor` | Preprocessing/retrieval advisor layer |
| `gen_ai.client.operation` | ChatModel/EmbeddingModel call latency |
| `gen_ai.client.token.usage` | Input/output token usage when provided by the provider |
| `db.vector.client.operation` | VectorStore operations |
| `spring.ai.tool` | Tool execution |
| `app.ai.evaluation.slice` (custom) | Duration of evaluation case tagged with business/difficulty |
| `app.ai.evaluation.outcome` (custom) | Bounded-cardinality PASS/FAIL/ERROR per slice |

These are **logical names**; Prometheus exports may replace dots with underscores and add suffixes such as `_seconds_count` or `_total`. Spring AI **does not automatically attach business group or difficulty tags**; record them at the evaluation runner layer.

### Creating a custom observation

Example wrapper with **closed-value** tags:

~~~java
package com.example.aiquality.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.function.Supplier;
import org.springframework.stereotype.Component;

@Component
public class SliceObservation {
    private final ObservationRegistry registry;

    public SliceObservation(ObservationRegistry registry) {
        this.registry = registry;
    }

    public <T> T observe(
            String business,
            String difficulty,
            Supplier<T> operation) {

        // business and difficulty must be validated enums/allowlists.
        return Observation.createNotStarted(
                "app.ai.evaluation.slice", registry)
            .lowCardinalityKeyValue("business_group", business)
            .lowCardinalityKeyValue("difficulty", difficulty)
            .observe(operation::get);
    }
}
~~~

This wrapper measures **duration inside the Supplier**, without inferring PASS/FAIL. The runner should record outcomes via a separate counter or in the assessment store **after the verdict is confirmed**. Convert the two `String` parameters to enums or enforce strict validation; calling the wrapper with unbounded strings causes **metric-cardinality explosion**.

### Which labels should be attached?

| Attribute | Metric label? | Notes |
|---|---|---|
| `business_group` | Yes, when taxonomy is bounded | Three groups in the example |
| `difficulty` | Yes | Easy/medium/hard |
| `scenario` | Yes | RAG/tool/no_context |
| `role` | Yes | Generator/judge/retriever |
| `outcome` | Yes, bounded enum | Pass/fail/technical error |
| `arm` | Yes, for clear A/B comparisons | A/B, no arbitrary values |
| `run_id`, `case_id` | **No** | High cardinality; store in access-controlled reports |
| Raw question/prompt/context/user ID | **No** | Potentially sensitive |
| Provider secret, bearer token | **Never** | Secret |

**Beware the label cross-product:** 3 business × 3 difficulty × 4 scenario × 4 role × 5 outcome × 2 arm can produce **1,440 series for a single metric** before counting model, environment, and histogram buckets. Keep only genuinely needed combinations, avoid histograms on every tiny slice, and monitor cardinality and storage cost.

### Latency per slice

Measure separately:

- **User-facing:** time from API request receipt to answer/error; exclude offline judging.
- **Generator:** time calling the model that answers the user.
- **Retrieval/tool:** vector DB, embedding, and tool spans.
- **Evaluation:** judge/rubric/report-writing duration (when run offline).

For the same case:

\[
\Delta t_i=t_{B,i}-t_{A,i}.
\]

The mean/median of **paired deltas** shows which question types run slower on the candidate. The quantile difference `p95(B) - p95(A)` **does not equal** `p95(t_B - t_A)` in general; when a slice has few cases, percentiles are highly unstable.

### Tokens and cost per group

\[
C_{\mathrm{call}} =
\frac{T_{\mathrm{input}}}{10^6}P_{\mathrm{input}}
+\frac{T_{\mathrm{output}}}{10^6}P_{\mathrm{output}}.
\]

\[
C_{\mathrm{case}} =
C_{\mathrm{generator}} + C_{\mathrm{judge}}
+ C_{\mathrm{embedding/retrieval/tool}}.
\]

`P` is the price per **one million tokens**, tied to model, rate card, date, and token category. Providers may price cached input, reasoning tokens, retries, or batch calls separately. When token usage is omitted, record `USAGE_MISSING` rather than defaulting to 0.

When computing a slice's **mean cost/case**, state the denominator and handle missing usage consistently. Two useful reporting views:

1. **Actual spend**: uses real prices from each run for budgeting.
2. **Normalized cost**: recomputed on the same rate card (when usage is present) to compare A/B technical efficiency.

**Never sum `input`, `output`, and `total` token fields together**: doing so double-counts tokens.

## 21. Multi-tier quality gates and prioritizing critical groups

A quality gate should combine **overall guardrails** and **business/difficulty guardrails**:

~~~yaml
quality_gate_revision: "slice-gate-v1"
primary_metric: "fact_check_pass_rate"
overall:
  min_paired_coverage: 0.98
  min_paired_fact_check_delta_pp: 0.0
  max_generation_error_rate: 0.02
  max_evaluation_error_rate: 0.01
  max_generator_p95_latency_ratio: 1.20
  max_normalized_cost_per_case_ratio: 1.15
critical_slices:
  - business_group: policy
    risk_tier: high
    max_allowed_fact_check_regression_pp: 1.0
    min_paired_coverage: 0.98
    min_paired_cases_for_automatic_decision: 30
    on_small_n: "HUMAN_REVIEW_REQUIRED"
  - business_group: orders
    difficulty: hard
    tool_assertion_must_not_regress: true
    min_paired_coverage: 0.95
decision_values: [PROMOTE, REJECT, BLOCKED, INCONCLUSIVE]
~~~

**This is an illustrative policy, not a built-in Spring AI configuration.** Thresholds must be calibrated with domain experts according to risk appetite, baseline, and measurement capability. `on_small_n` should trigger additional data collection/review rather than rubber-stamping a confident decision.

### Applying it to the 100-case example

- Overall: B increases `+2 pp`.
- `policy`: B drops `−5 pp`, exceeding the example **1 pp** limit.
- `tech_support`: B rises `+20 pp` but has only 10 cases, requiring uncertainty checks.

**Illustrative decision: `BLOCKED/REVIEW`, do not auto-promote B**, because of the regression in the high-risk `policy` group. Inspect A-only cases, evidence, retrieval, and human labels before modifying prompts or adjusting gates. Never relax a threshold from 1 pp to 6 pp **after seeing** the scores to obtain a desired outcome.

### Separating three types of gate conditions

| Type | Example | Meaning |
|---|---|---|
| **Measurement gate** | Dataset hash matches, coverage ≥ 98%, judge stable | Do we have sound data to conclude? |
| **Quality gate** | Policy factuality regresses by no more than 1 pp | Are business requirements met? |
| **Operational gate** | Errors, p95, cost within budget | Is it viable to operate? |

If the measurement gate fails, the outcome is typically `INCONCLUSIVE/BLOCKED`; **do not declare B a winner or loser on quality**.

## 22. Workflow for investigating a regressed slice

Suppose `policy/hard` shows B PASS 6/10 vs. A PASS 7/10. A **one-case** difference is not statistically conclusive, yet because the group is high risk, investigate:

1. **Pair case IDs** and identify A-only/B-only cases within that slice.
2. **Audit labels:** do the cases reflect the active corpus, expected claims, and reviewed difficulty?
3. **Audit retrieval:** were relevant doc IDs retrieved, or did rerank/truncation drop evidence?
4. **Audit generator:** what prompt/model/options changed, and which claims did the answer fabricate?
5. **Audit judge:** rubric/model, response parsing, calibrated false pass/false fail rates?
6. **Audit traces:** did latency spike in vector DB, ChatModel, or tools?
7. **Audit tokens/cost:** longer context, longer output, or more retries?
8. **Propose a fix:** address an evidence-backed root cause and re-run on the locked dataset.

### Quick diagnostic table

| Symptom in slice | Check first |
|---|---|
| Retrieval recall drops, factuality drops | Corpus/index/filter/reranker/chunking |
| Recall unchanged, factuality drops | Generator prompt/model/context assembly |
| High relevance but low fact checking | Fabricated claims, wrong numbers, missing context |
| Wrong tool args yet answer sounds plausible | Tool contract/selection, deterministic assertions |
| B errors mostly on hard cases | Provider timeouts, context budget, rate limits |
| Judge errors clustered in policy | Rubric, token limit, output parser, prompt injection |
| Quality flat but p95 rises | Vector DB/provider/tool/queue |
| Tokens rise, quality unchanged | Top-k, long-context duplication, prompt verbosity |
| Overall rises while policy drops | Critical-slice guardrails, policy A-only cases |

**Do not blame the generator by default.** Quality can degrade due to retrieval, tool contracts, label drift, judge drift, or report aggregation with wrong denominators.

## 23. Multi-layered reports: which table is for whom?

A useful report contains at least four layers:

| Layer | Audience | Content |
|---|---|---|
| **Executive overview** | Product owner/release manager | Headline metrics, critical-slice risks, decision, and limitations |
| **Business slices** | Domain experts | Policy/orders/tech-support, counts, pass/coverage, A-only/B-only |
| **Difficulty/intersections** | AI/ML engineers | Easy/medium/hard, 3×3 table, small-n warnings |
| **Case-level diagnostics** | Engineers fixing issues | Case ID, evidence/versions, traces, tool calls, errors, tokens/cost |

### Compact run manifest

~~~yaml
run_id: "slice-eval-A"
arm: A
environment: staging
git_commit: "replace-with-git-sha"
java_version: "21"
spring_boot_version: "4.2.x"
spring_ai_bom_version: "2.1.x"
generator_model: "provider-model-id"
prompt_revision: "answer-v3"
judge_model: "judge-model-id"
rubric_revision: "factuality-rubric-v2"
dataset_revision: "ai-business-slices-v1"
dataset_digest: "sha256:replace-with-actual-digest"
business_taxonomy_revision: "biz-groups-v1"
difficulty_rubric_revision: "difficulty-0-to-10-v1"
label_revision: "domain-reviewed-v2"
corpus_revision: "corpus-fixture-v7"
index_revision: "index-build-v12"
tool_fixture_revision: "sandbox-orders-v3"
scoring_policy_revision: "quality-policy-v3"
cost_rate_card_revision: "price-rates-revision"
telemetry_schema_revision: "observability-v2"
~~~

### Compact case result

~~~jsonl
{"runId":"slice-eval-A","caseId":"pol-002","businessGroup":"policy","difficulty":"hard","scenario":"rag","riskTier":"high","metric":"fact_check","eligible":true,"executionStatus":"COMPLETED","assessmentStatus":"FAIL","evidenceRef":"restricted://evidence/pol-002","traceRef":"restricted://traces/pol-002","latencyMs":870,"inputTokens":420,"outputTokens":81,"usageStatus":"REPORTED"}
{"runId":"slice-eval-A","caseId":"ord-003","businessGroup":"orders","difficulty":"medium","scenario":"tool","metric":"tool_correctness","eligible":true,"executionStatus":"COMPLETED","assessmentStatus":"PASS","toolAssertionPass":true,"traceRef":"restricted://traces/ord-003","usageStatus":"MISSING"}
~~~

The `restricted://...` paths and numbers are **examples only**. Real evidence content, tool outputs, credentials, and personal data must be stored under security policies; widely shared reports should use references instead of raw documents.

### Rules for aggregating reports

1. **One row per case/metric/arm** or an equally explicit schema; never overwrite attempts.
2. For each metric report: `eligible`, `PASS`, `FAIL`, `errors`, `skipped`, `coverage`.
3. For each slice report: `N`, paired N, delta (pp), interval/uncertainty, and `SMALL_N` when applicable.
4. Distinguish `micro overall`, `macro business`, `weighted`, and **weights revision**.
5. Attach top A-only regressed cases for review; do not cherry-pick candidate wins.
6. Archive immutable baseline reports and the version of the scoring code.

## 24. CI and scheduling suited to each tier

| Tier | Trigger | Data and goal |
|---|---|---|
| Unit | Every commit | Taxonomy/difficulty validator, Java comparator, missing-data handling |
| Offline component | Every pull request | Fake generator/retriever/tool with synthetic dataset |
| Live smoke | Authorized manual/CI | A few cases verifying provider, judge, metrics, and traces |
| Nightly regression | Scheduled | Versioned dataset, A/B or baseline/current, slice report |
| Release gate | Pre-deployment | Critical business slices, paired analysis, cost/p95, human review |
| Post-deploy monitoring | Per data policy | Traffic mix drift, operations, authorized quality samples |

### Preflight before every comparison

~~~text
assert dataset_A.sha256 == dataset_B.sha256
assert case_ids_A == case_ids_B
assert business_taxonomy_revision_A == business_taxonomy_revision_B
assert difficulty_rubric_revision_A == difficulty_rubric_revision_B
assert label_revision_A == label_revision_B
assert judge_model_A == judge_model_B
assert scoring_policy_A == scoring_policy_B
assert intended_manifest_diff == actual_manifest_diff
assert no_duplicate_or_missing_case_ids()
assert sandbox_permissions_and_quota_are_valid()

run_or_load_results()
select_attempt_by_published_policy()
filter_metric_eligible_cases()
pair_by_case_id()
aggregate_business_and_difficulty_slices()
compute_coverage_errors_confidence_and_guardrails()
publish_versioned_report_for_review()
~~~

**When comparing retrievers**, A and B context hashes may differ by design; do not make `context_A == context_B` a mandatory check. When comparing prompts/models in **frozen-context mode**, you must verify equivalent contexts across both arms.

## 25. Common pitfalls and how to fix them

| Pitfall | Why it is dangerous | Fix |
|---|---|---|
| Assigning difficulty after seeing B fail | Bias from measured outcome | Assign pre-run, lock rubric |
| Case changes business group between arms | No longer comparing the same slice | Fail validator, review labels |
| Using only micro pass rate | Masks regressions in small/critical groups | Report macro, per-slice, worst-case guardrails |
| Taking macro of overlapping tags as overall | Double-counts cases | Clear primary group; tags are secondary analysis |
| Drawing strong conclusions from 2 cases in a slice | High uncertainty | Flag `SMALL_N`, collect more samples |
| Counting judge errors as FAIL | Creates phantom regressions | Separate `EVALUATION_ERROR` and coverage |
| Updating corpus/index while keeping old difficulty | Ground truth/rubric no longer fit | Review data and create a new revision |
| Comparing group pass rates across different sample mixes | Simpson's paradox | Pair IDs or normalize weights |
| Scoring only final answer on tool cases | Misses wrong tool/arg calls | Deterministic assertions |
| Scoring factuality on re-run retrieval evidence | Judge sees different context than generator | Snapshot actual context |
| Computing p95 from max or mean | Statistically invalid | Raw durations/histogram with sufficient samples |
| Putting case ID in metric labels | Time-series explosion, data leakage | Bounded labels; keep IDs in reports |
| Summing input/output/total tokens | Double-counting | Pick input+output or total, inspect usage |
| Changing weights after seeing B win | Biased reporting | Pre-register weights/policy |

## 26. Exercises and acceptance criteria

### Exercise A — Auditing the difficulty rubric

1. Create a 12-case dataset spanning `policy`, `orders`, and `tech_support`.
2. Give each case `difficultySignals` along the five axes from Section 3.
3. Write a validator that sums 0–10 and checks the easy/medium/hard label.
4. Intentionally mislabel one case's difficulty; verify the validator **catches it**.
5. Have two reviewers label a subset, recording disagreements and reconciliation steps.

**Pass:** labels do not depend on model outcomes; cases contradicting the rubric never slip silently past preflight.

### Exercise B — Computing micro/macro/weighted on the 100-case simulated suite

Using the 3×3 table in Section 9:

- Micro: `A=78%`, `B=80%`.
- Macro business: `A≈63.3%`, `B≈71.7%`.
- With weights `0.5 / 0.3 / 0.2`: `A=72%`, `B=76.5%`.
- Inspect the `policy` slice: `A=90%`, `B=85%`.

**Pass:** accurately explains why each metric differs, decides whether to **review/block** `policy`, and does not equate weights with live traffic.

### Exercise C — Testing Java `SliceComparison`

1. Copy `SliceComparison.java` and `SliceComparisonTest.java` into a Java 21 project with JUnit 5.
2. Run tests for **ID joining**, `EVALUATION_ERROR` classification, and detecting difficulty drift between A and B.
3. Add a test for duplicate case IDs.
4. Add a slice containing only `EVALUATION_ERROR` and verify `OptionalDouble.empty()`.
5. Extend the record to carry `datasetRevision` and verify the revision remains unchanged.

**Pass:** results are order-independent, errors are never marked FAIL, and slices lacking samples do not emit fake percentages.

### Exercise D — Prompt A/B on RAG

1. Lock 20–50 `policy` and `tech_support` cases with ground truth.
2. Use frozen context and identical generator/judge/rubric; change only the prompt.
3. Score relevance and fact checking, storing A-only/B-only by `business × difficulty`.
4. Compute paired coverage and flag `SMALL_N`.
5. Cross-check regressed policy cases against context snapshots, model traces, and human labels.

### Exercise E — Tool calling and multi-step difficulty

Create 10 sandbox cases with `getOrderStatus`, `getServiceHealth`, timeouts, and wrong arguments. Assign difficulty by **tool dependencies**. Measure tool/arg accuracy, technical errors, answer grounding, and user-facing latency; **never execute tools with side effects outside the sandbox**.

### Exercise F — Latency and cost

Run a few cases with authorized provider calls or valid mocked usage. Separate:

- **generator** tokens/cost;
- **judge** tokens/cost;
- **user-facing** API latency;
- **evaluation batch** latency.

Report `USAGE_MISSING` when the provider omits usage rather than estimating from another model. If using histograms/p95, ensure sufficient samples per slice.

### Self-check questions

1. Why shouldn't a case be labeled hard merely because candidate B got it wrong?
2. How does `business group` differ from `scenario` and `risk tier`?
3. Why can `micro=80%` coexist with a 5-percentage-point drop in `policy`?
4. How does macro business weighting differ from micro weighting?
5. Why must a case with two tags not be counted twice in overall metrics?
6. When can `Simpson's paradox` occur?
7. Are no-context cases hard by default?
8. Why shouldn't fact-checking and tool-correctness metrics share a single denominator?
9. A has 10 verdicts and B has only 7 in a 10-case slice; what is the maximum possible paired coverage?
10. Why is 100% PASS on 2 cases insufficient to promote a model?
11. If the judge changed between arms, how do you evaluate fairly?
12. Why is `case_id` unsuitable as a Prometheus label?

**Hints:** (1) outcome labeling introduces bias; (2) intent, pipeline type, and failure impact are three distinct axes; (3) other groups improved overall; (4) micro weights by case count, macro weights each group equally; (5) avoids double-counting; (6) shifting sample mix/weights; (7) no; (8) different eligibility; (9) 70%; (10) sample size too small; (11) re-score both arms with the same judge/rubric; (12) high cardinality and privacy risk.

## 27. Checklist before using stratified results in a decision

- [ ] Business groups and difficulty levels are defined **before running**, with taxonomy/rubric revisions.
- [ ] Dataset has unique case IDs, unchanged labels/ground truth, and identical checksums between A and B.
- [ ] Non-overlapping primary business group exists; secondary tags are explicitly reported as multi-label.
- [ ] Difficulty is based on evidence/reasoning/tools/ambiguity, not on model failure.
- [ ] Reviewer/validation process exists for conflicting case labels; labels are never silently edited post-hoc.
- [ ] Business × difficulty distribution table, counts, and `SMALL_N` warnings are included.
- [ ] **Micro, macro, and weighted** (when appropriate) scores and weight sources are reported.
- [ ] Same questions, same eligibility, and same judge/rubric are evaluated for both arms.
- [ ] RAG uses each arm's exact evidence snapshot; no hidden re-retrieval.
- [ ] Tool selection/args/schema are checked via deterministic assertions whenever possible.
- [ ] Fact checking, relevance, retrieval, tool correctness, and abstention have **separate denominators**.
- [ ] Generation/judge/tool errors and skipped cases **are not merged into FAIL**.
- [ ] A/B coverage and **per-slice paired coverage** are reported.
- [ ] Both pass/A-only/B-only/both fail tables are included for key groups.
- [ ] Minimum sample/uncertainty rules and multiple-comparison policies prevent overclaiming.
- [ ] Guardrails exist for high-risk slices, not solely overall pass rate.
- [ ] Latency/tokens/cost are broken down by role, with data to explain regressions.
- [ ] Observability labels have low cardinality and exclude user IDs, case IDs, or raw prompts.
- [ ] Run manifests record model/prompt/corpus/index/judge/rubric, taxonomy, sampling, and pricing revisions.
- [ ] Decision of `PROMOTE`, `REJECT`, `BLOCKED`, or `INCONCLUSIVE` is accompanied by rationale and review.

## References

1. [Spring AI 2.1 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, and measuring relevance/groundedness in AI tests.
2. [Spring AI — Evaluators (2.1 line)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/evaluators.html): `RelevancyEvaluator`, `FactCheckingEvaluator`, and judge rubric examples; check corresponding release/Javadoc when using in code.
3. [Spring AI — RAG](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): retrieval, query transform, reranking, and context assembly.
4. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient, ChatModel, VectorStore, tool, and token usage observations.
5. [Spring AI 2.1 — Metrics Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): Prometheus metrics, token types, and latency histograms.
6. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) and [Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Actuator, Micrometer, and OpenTelemetry.
7. [NIST Engineering Statistics Handbook](https://www.itl.nist.gov/div898/handbook/): experiment design, statistical analysis, and uncertainty.
8. [SciPy — Exact Binomial Test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.binomtest.html): basis for computing exact McNemar tests on discordant pairs.
9. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): percentile latency and limitations of histograms.
10. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting secrets and sensitive data in logs/telemetry.

> **Takeaway:** Do not ask only "Did Model B increase PASS?"—ask **"Which business groups and difficulty levels did B improve on, across how many validly scored cases, did it regress any critical slice, and at what cost in time and spend?"** Proper stratification, an independent difficulty rubric, paired comparisons, and explicit quality gates make Spring AI evaluation results far more trustworthy than a single aggregate accuracy number.

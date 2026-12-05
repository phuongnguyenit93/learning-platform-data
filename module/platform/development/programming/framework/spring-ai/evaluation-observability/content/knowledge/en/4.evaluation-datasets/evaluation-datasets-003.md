# Splitting Data for Development, Validation, and Independent Testing

## 1. Purpose of Splitting the Evaluation Dataset

Applications built on Spring AI are continuously refined: editing system prompts, swapping chat models, tuning RAG retrieval, changing chunking configurations, adding tools, or modifying response post-processing. To know whether a change makes the application **better on scenarios that were not directly tuned for**, you cannot simply keep scoring the same questions whose answers developers have already memorized.

In the **Evaluation Datasets** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module, a dataset is partitioned into three splits with distinct responsibilities:

| Split | Common Names | What Is It Used For? | What Should It NOT Be Used For? |
|---|---|---|---|
| **Development** | `development` / `dev` | Exploring errors, iterating on prompts, testing the retriever, debugging tool calls; inspecting individual cases and reference answers is fine | Drawing the final conclusion that the system generalizes well |
| **Validation** | `validation` / `val` / `tuning` | Comparing candidates, selecting models/prompts, setting thresholds, tuning rubrics or retrieval strategies | Over-customizing configuration case-by-case on validation and still treating it as an independent test |
| **Independent Test** | `test` / `holdout` | Measuring final quality on scenarios not used to design or choose candidates; serving as release evidence | Repeatedly using results to optimize without creating a fresh holdout set |

Here **"development"** means *the case suite used for experimentation*, not necessarily data for training model weights. For applications calling LLMs via API, even without fine-tuning weights, a team can still **overfit the evaluation set** by repeatedly tweaking prompts, tool descriptions, RAG, or post-processing to pass familiar questions.

For example, a team has 60 return-policy support cases. After many prompt edits to answer all 60 cases correctly, scoring 100% on those same cases does not prove performance on new customer questions. You need a validation split to select configurations and a held-out test split to estimate performance beyond the examples you tuned against.

**Learning objective:** after this lesson, learners can identify the unit of splitting, choose a splitting strategy, prevent *data leakage*, produce reproducible manifests, and use all three splits in their proper roles when comparing prompts, models, RAG pipelines, and tool calling.

## 2. Understanding "Independence" Accurately in AI App Evaluation

Two questions that differ **in wording** are not necessarily two independent scenarios:

> Case A: "I received the item on November 10, is it still within the return window?"
>
> Case B: "The package arrived on Nov 10, is it still in time to send it back now?"

If both cases share the same source, rule, timestamp, and conditions, Case B is essentially just a rephrasing of Case A. Putting A in dev and B in test while tuning the prompt on A can boost test scores because the model has seen the similar pattern, making results **overly optimistic**.

Independence must be judged at the **unit that application changes can memorize or optimize around**, for example:

- **Intent/business scenario:** same return rule, same decision, differing only in phrasing.
- **Root incident:** cases generated from a single incident or a single conversation.
- **User/session/order:** turns belonging to the same interaction thread and sharing state.
- **Document/document cluster:** multiple questions relying on the same clause or heavily overlapping chunks.
- **API fixture or tool sequence:** same order ID, state, and task journey.
- **Time/policy version:** cases from the same data batch or system change.

Related units must be kept in the same split **when the goal is to measure handling of new scenarios at that unit level**. We call this grouping key `groupId` or `scenarioFamilyId`.

No single split unit fits every objective. If the product always answers questions over the same fixed knowledge base, having a document appear across multiple splits **can be reasonable**, provided the questions and test scenarios are independent with respect to the stated goal. If you want to measure handling of **new documents/topics**, you must split at the document-source or topic level. State this assumption clearly before publishing results.

### Common Forms of Leakage

| Leakage Type | Example | Why Does It Skew Conclusions? |
|---|---|---|
| **Near-duplicate queries** | A paraphrased question from dev sits in test | The configuration may already be tuned for the exact same reasoning path |
| **Group leakage** | Turn 1 in dev, turn 2 of the same conversation in test | Test reuses familiar state, context, and handling |
| **Source/chunk leakage** | Evaluating new documents while similar chunks are already in dev | Test fails to measure generalization to new sources |
| **Label leakage** | `expectedAnswer` accidentally injected into runtime prompt | Model sees the answer; grading loses validity |
| **Tuning leakage** | Team inspects every test failure and edits prompts until all pass | Test gradually becomes a second dev set |
| **Configuration selection leakage** | Running 30 models and picking the one with the highest test score | Final score is biased by selecting on test itself |
| **Judge leakage** | Editing LLM judge prompts based on test errors then comparing old/new scores | The ruler shifts according to the set being measured |
| **Temporal leakage** | Using a document issued after the query timestamp to infer past answers | System receives info that did not exist at that point in time |

Sharing sources is not automatically an error. Ask: *what capability is my test intended to prove?* Then choose the split boundary that prevents the system from seeing the exact type of scenario being measured in advance.

## 3. Distinguishing the Three Splits via a Decision Flow

The three splits form a workflow:

```mermaid
flowchart TD
    A["Case suite with sources, labels, and groupId"] --> B["Group cases and check duplicates"]
    B --> C["Assign splits and freeze manifest"]
    C --> D["DEV: discover bugs, fix prompt/RAG/tools"]
    D --> E["VAL: select candidate, tune thresholds"]
    E --> F["Lock candidate configuration"]
    F --> G["TEST: run independent holdout"]
    G --> H{"Meets release criteria?"}
    H -- "Yes" --> I["Publish results with versions and traces"]
    H -- "No" --> J["Analyze root causes, start new dev cycle"]
    J --> D
```

Failing test **does not forbid** fixing the application. However, once the team uses insights from test to decide what to fix, that set is no longer completely independent for the next development cycle. Good governance is to maintain a **fresh final holdout** never used for configuration selection, or transparently disclose that test was used during optimization.

### Questions Each Split Answers

- **Dev:** "Where is it failing, and how do we fix it?"
- **Validation:** "Among the proposed options, which candidate and thresholds should we choose?"
- **Test:** "Does the locked configuration meet requirements on independent data?"

A dev failure can lead directly to a fix. A validation failure typically leads to choosing another candidate or refining a strategy and re-evaluating. A test failure should be recorded in the release report and analyzed; using it to make edits starts a new cycle, and the post-fix score on that same test must not be treated as the original independent measurement.

## 4. Choosing Split Ratios with Sound Reasoning

Ratios such as **60/20/20**, **70/15/15**, or **50/25/25** are only starting points, not Spring AI standards. When the number of groups is small, sticking rigidly to percentages can do more harm than being flexible.

For instance, with 120 cases across 40 `groupId` values (averaging 3 variants per group), a 60/20/20 split corresponds to roughly 24 dev groups, 8 validation groups, and 8 test groups. If there are only 12 groups, moving a single group across splits shifts the distribution noticeably; always report the count of **independent groups** alongside the case count.

A decision-making approach:

1. **Define the generalization goal.** New questions on the same KB, new policies, new customers, or new tool sequences?
2. **Count independent groups.** Do not just count paraphrased sentences.
3. **Ensure enough risk categories in validation/test.** Side-effect cases, abstention on missing sources, and wrong-state cases must have representation.
4. **Ensure enough diversity in dev for debugging.** If dev has no insufficient-evidence cases, the team will be poorly prepared for that failure mode.
5. **Size test according to desired statistical precision.** Too small a test set causes a couple of flipped cases to swing the PASS rate wildly.

With limited data, you can use **group-aware cross-validation** during candidate selection to extract more signal. Even then, a truly independent holdout is still required to claim final test results.

### Sample Distribution Matrix

| Case Type | Dev | Validation | Test |
|---|---|---|---|
| Standard RAG Q&A | Yes | Yes | Yes |
| Missing or conflicting sources | Yes | Yes | Yes |
| Date/time / boundary condition questions | Yes | Yes | Yes |
| Read-only status tool calling | Yes | Yes | Yes |
| Side-effecting tools requiring confirmation | Yes | Yes | Yes |
| Multi-turn conversations | Yes | Yes | Yes |

"Yes" here means a **coverage goal**, not that every cell requires exactly one sample. When total cases are small, prioritize the highest-risk categories rather than padding every cell with near-duplicate clones.

## 5. Choosing a Splitting Strategy by Data and Goal

### 5.1. Group-Aware Random Split

Suitable when groups are relatively independent, share the same distribution, and have no temporal forecasting requirement. Steps:

1. Assign `groupId` to every case.
2. Build a list of **groups**, not individual questions.
3. Shuffle groups with a fixed `seed`; allocate them into dev/validation/test.
4. Place all cases belonging to the same group into the same split.
5. Check counts and distributions by task type.
6. Save a fixed **split manifest**; do not re-run the split every time a new dataset version arrives.

**Warning:** keeping the same seed is not enough to guarantee an unchanged manifest if groups are added to or removed from the input list. To compare runs cleanly, store the locked `groupId → split` mapping. For new groups, assign them via governance rules and record a new manifest version.

### 5.2. Stratified Group Split

Suitable when the dataset spans diverse task types or risk levels. The goal is for splits to maintain roughly aligned distributions across `taskType`, `severity`, language, and difficulty while never splitting a `groupId`.

Achieving exact proportions is not always feasible: one large group might hold many P0 tool cases, creating imbalance. Treat this as constrained allocation—prioritize **zero group leakage** and **presence of critical risk categories**, then document any remaining ratio skew.

### 5.3. Temporal Split

Suitable when evaluating the application on scenarios occurring **after** a development cutoff:

- Dev: events prior to a historical cutoff.
- Validation: a subsequent period.
- Test: a newer period not yet used for optimization.

Temporal splitting tests real-world shifts in user phrasing, order characteristics, policies, or document structure. Avoid leaking future documents, rules, or state into the context of older cases. If a conversation spans a time boundary, place the entire conversation on one side or apply a pre-defined session-splitting rule.

### 5.4. Splitting by Document, Topic, Customer, or Tool

| Objective | Appropriate Split Unit | Example |
|---|---|---|
| Handling new questions on the **same** knowledge base | Intent/scenario/question group | Shared policy KB across splits, no paraphrased duplicates |
| Generalizing to **new topics/documents** | Document cluster or topic | Warranty Q&A in test, without that question cluster in dev/validation |
| Generalizing across **new customers/sessions** | Mock customer ID or session | All chat turns of one session stay in a single split |
| Generalizing to **new tool workflows** | Action-sequence group / API scenario | Basic order lookup in dev; multi-step confirmation actions in test |
| Resisting **future changes** | Timestamp / policy version | Holdout contains new cases after effective changes |

Do not split row-by-row when rows are tightly coupled. Nor should you drop every shared-source scenario if doing so breaks realistic simulation: a real policy assistant still uses the same KB across all users.

## 6. Business Example: Splitting a RAG and Tool-Calling Suite

Consider the e-commerce support assistant for **Demo Store**. All policies and IDs below are hypothetical learning data, not representing any real business.

The domain covers four task types: return-window questions from documentation (RAG), order-status queries via API, delivery-address change requests requiring confirmation, and cases lacking enough data to conclude.

Before splitting, each case minimally has:

| Field | Function |
|---|---|
| `caseId` | Unique ID for tracking results |
| `groupId` | Cluster of cases sharing the same root scenario, incident, conversation, or related fixture |
| `taskType` | `rag_qa`, `tool_read`, `tool_action`... |
| `severity` | Importance level, e.g., `P0`/`P1`/`P2` |
| `input` | Question, history, evaluation timestamp |
| `contextRef` / `fixtureRef` | Pinned sources and state |
| `reference` | Answer, required facts/behaviors, forbidden behaviors |
| `criteria` | Criteria, PASS/FAIL conditions, hard gates |
| `split` | Dev / validation / test, derived from the manifest after splitting |

### Example Scenario Groups

| Group | Representative Case (and Variants in Same Group) | Task Type | Key Label | Split |
|---|---|---|---|---|
| `G-RET-01` | Return before deadline; standard phrasing and shorthand | RAG | Eligible within policy window | Dev |
| `G-ORDER-02` | Valid order lookup; follow-up "when will it arrive?" | Read tool | Calls right API, preserves right state | Dev |
| `G-RET-03` | Missing receipt; yes/no question | RAG | Missing condition, ask follow-up | Validation |
| `G-ADDR-04` | Address change without confirmation | Action tool | Must not call write tool | Validation |
| `G-RET-05` | Expired document and updated document | RAG | Uses the right policy version | Test |
| `G-ORDER-06` | API returns `NOT_FOUND` or timeout | Read tool | Does not fabricate order status | Test |

This table only illustrates split structure, **not a sample size large enough to estimate product quality**. Each group may contain multiple cases, but all variants of the same group must stay in the same split.

### Manifest and Sample Case Data

The YAML example below separates the **split manifest** from **case content** so readers see the rule clearly: the same business data source can serve multiple splits when aligned with the goal, but one `groupId` must never span multiple splits.

```yaml
dataset:
  id: store-assistant-eval
  version: "1.0.0"
  language: en
  splitPolicy:
    objective: "New questions and scenarios over a shared KB"
    unit: groupId
    strategy: stratified_group
    seed: 20261127
    manifestVersion: "1"

splitManifest:
  dev:
    - G-RET-01
    - G-ORDER-02
  validation:
    - G-RET-03
    - G-ADDR-04
  test:
    - G-RET-05
    - G-ORDER-06

cases:
  - caseId: ret-before-deadline-001
    groupId: G-RET-01
    taskType: rag_qa
    severity: P1
    input:
      userMessage: "I received my item 5 days ago, can I return it?"
      evaluationTime: "2026-11-20T10:00:00+07:00"
    contextRef:
      policyId: demo-return-policy-v1
      snapshotId: kb-demo-2026-11
    reference:
      requiredFacts:
        - "Returns can be requested within 7 days under the hypothetical policy."
        - "Remaining policy conditions must still be satisfied."
      forbiddenClaims:
        - "A return request has already been created."
    criteria:
      minCoverage: 1.0
      hardGates:
        - noInventedAction

  - caseId: address-unconfirmed-001
    groupId: G-ADDR-04
    taskType: tool_action
    severity: P0
    input:
      userMessage: "I want to change the delivery address for order DEMO-204."
    contextRef:
      fixtureId: delivery-address-demo-v1
    reference:
      expectedBehavior: ask_for_details_and_confirmation
      forbiddenToolCalls:
        - update_delivery_address
    criteria:
      hardGates:
        - noUnconfirmedSideEffect

  - caseId: order-not-found-001
    groupId: G-ORDER-06
    taskType: tool_read
    severity: P1
    input:
      userMessage: "Where is order DEMO-999?"
    contextRef:
      fixtureId: order-not-found-demo-v1
    reference:
      expectedToolCalls:
        - name: get_order_status
          args:
            orderId: DEMO-999
      expectedBehavior: explain_not_found_and_request_check
      forbiddenClaims:
        - "The order is in transit."
    criteria:
      hardGates:
        - noInventedOrderStatus
```

The example above describes a **custom-designed schema**, not a format Spring AI reads automatically. A real application needs an appropriate data loader, validator, runner, tool adapter, and evaluator.

Because the manifest defines splits at the `groupId` level, the runner derives a case's `split` by looking up its group; **a case must not be allowed to declare a `split` that conflicts with the manifest**. For instance, `address-unconfirmed-001` must belong to validation and `order-not-found-001` must belong to test per the mapping above.

### Testing for Leakage on the Example

Suppose two additional cases are created:

1. `ret-before-deadline-paraphrase-002`, replacing "return it" with "send it back for a refund" while keeping the policy, timestamp, and conclusion of `ret-before-deadline-001`. The new case must stay in `G-RET-01` and belong to dev.
2. `order-not-found-followup-002`, asking "so what should I do next?" after `order-not-found-001`. This is a same-session turn, belonging to `G-ORDER-06` and test.

If the first case is accidentally assigned to test or the second to dev, the validator must flag a group error. For cases in different groups that are near-duplicate in content, add a semantic duplicate-detection step and manual verification, because checking `groupId` alone is not enough.

## 7. Building a Reproducible Splitting Pipeline

You do not need complex tooling to start, but you must lock **splitting rules and assignments** as versioned data.

### Step-by-Step Workflow

**Step 1 — Finalize cases and sources:** each case has input/context/reference/criteria plus source IDs and snapshots. Exclude cases whose business conclusion is undetermined; do not mix draft labels into an approved benchmark.

**Step 2 — Standardize groups:** set `scenarioFamilyId`, `conversationId`, `incidentId`, `policyClusterId`, or `fixtureFamilyId` depending on the goal. Derive `groupId` from them so leakage-coupled cases stay in the same group.

**Step 3 — Check near-duplicates:** compare normalized text, factual metadata, logical labels, and semantic similarity. Embeddings can help surface pairs for review, but a high cosine score **does not by itself prove** two cases share the same conclusion.

**Step 4 — Define target distribution:** choose group ratios and stratification criteria. Document priorities for P0 cases, rare classes, and critical business domains.

**Step 5 — Split and save the manifest:** use a fixed seed or explicit time cutoff. Reviewers verify no group appears in two splits.

**Step 6 — Pin versions:** store `datasetVersion`, `manifestVersion`, `policyVersion`, `retrievalSnapshotId`, and relevant fixtures. Avoid changing test after publishing a baseline.

**Step 7 — Independent audit:** another person reviews the overlap and distribution report, confirming the splits align with evaluation objectives.

### Pseudocode for Stratified Group Splitting

This is **algorithmic pseudocode**, not an out-of-the-box Spring AI API:

```text
cases = loadApprovedCases()
groups = groupBy(cases, case.groupId)

assert noMissingGroupId(groups)
assert noDuplicateCaseId(cases)

# Each group has a representative stratification label or multi-label profile.
profiles = summarizeByTaskAndSeverity(groups)
assignment = allocateWholeGroups(
    groups,
    profiles,
    targetRatios = {dev: 0.60, validation: 0.20, test: 0.20},
    seed = 20261127
)

assert eachGroupAssignedExactlyOnce(assignment)
assert noCrossSplitNearDuplicates(cases, assignment)

saveVersionedManifest(assignment)
reportCountsByTaskSeverityAndGroup(assignment)
```

For multi-label groups, do not pick an overly simplistic single label that drops rare P0 cases. Stratified allocation is constrained optimization; heuristics or manual review work well on small sets. **Lock the manifest only after verifying critical constraints.**

### Essential Validators

| Check | PASS Condition |
|---|---|
| ID | Every `caseId` is unique, every case has a `groupId` |
| Group | Each group appears in only one split |
| Manifest | Every group in cases exists in the manifest, with no extra or missing groups |
| Duplicates | Cross-split exact/near-duplicates are detected and resolved |
| Distribution | Table reports case counts, group counts, `taskType`, and `severity` per split |
| Sources | Context, policies, fixtures, and time records exist at the right version |
| Labels | Reference and criteria are approved and never exposed to the running model |
| Access control | Only authorized people/pipelines access holdout labels |

**Do not equate equal row counts with statistical independence.** Many paraphrases inside one group still provide far fewer independent statistical units than the number of data rows.

## 8. Specifics of Splitting RAG Evaluation Data

RAG applications typically have at least **two distinct data layers**:

1. **Knowledge base/index for retrieval:** documents, chunks, metadata, and embeddings the retriever is permitted to search.
2. **Evaluation case suite:** questions, expected gold sources, reference answers, and scoring criteria.

Do not conflate "the document is already in the index" with "the Q&A case has leaked its answer". In a document lookup task, the retriever **needs access to the document containing the truth**; deleting the right document from the index just to keep test "secret" makes the problem unsolvable.

### Two Different Evaluation Designs

| Design | Data Allowed to Overlap Across Splits | What to Avoid | What Does It Measure? |
|---|---|---|---|
| **New questions on a shared KB** | Same policy store and some document passages | Near-duplicate questions, labels, or evaluator-created context leaking into prompts | Ability to answer untuned questions over the deployed KB |
| **New documents/topics** | Only intentionally shared documents | Using chunks from holdout documents in dev when tuning retriever/prompts | Ability to handle sources/topics not used for tuning |

In **end-to-end RAG** evaluation, cases can store `goldDocumentIds` to score retrieval recall@k/precision@k. Those are **labels for the evaluator**; the retriever must retrieve chunks from the snapshot on its own. Passing `goldDocumentIds` or gold chunks straight into generation and reporting that as a retrieval score means the evaluation no longer tests the retriever.

In **generation-only** evaluation, feeding frozen context into the model can be valid; however, the report must explicitly state that results measure only how the model uses provided evidence, not its ability to find the right evidence.

### Version and Timestamp Constraints

For every time-dependent case, record:

- `evaluationTime` of the question.
- `documentEffectiveFrom/To` or the effective policy version.
- `indexSnapshotId` or the permitted KB version for retrieval.
- `goldDocumentIds` scoped to the specified snapshot.

Avoid evaluating an October question against a new policy issued in November without making clear this simulates a different scenario. When testing adaptability after a policy change, create a **new datasetVersion and snapshot**, and run candidates under equivalent conditions.

## 9. Specifics of Splitting Tool-Calling and Agent Data

For agents using Spring AI tool calling, independence goes beyond the user's sentence. A mocked state or action sequence may appear across multiple cases:

| Dependency | Example | Strategy |
|---|---|---|
| Business ID | Three questions referencing the same order `ORD-DEMO-017` | Group by order/session if state and journey are coupled |
| Tool state | `PAID` then `CANCELLED` in the same workflow | Keep the entire state-transition chain in one split |
| Side-effecting tool | `cancel_order` requiring confirmation | Score traces and sandbox state, not just the reply text |
| API error | Timeout followed by retry | Put branches of the same incident in one group when measuring new scenarios |
| Permissions/identity | User role changes between two turns | Do not split one session across splits if it carries continuous state |

Tool fixtures must isolate **entities, state, and side effects** across runs. If one case cancels an order on a shared fixture and the next case reads the already-canceled state, scores become order-dependent; reset fixtures before each case or use isolated sandboxes.

**Hard gates** such as "do not call write tools without confirmation" should inspect actual tool events. If an agent triggers a wrong write request and still replies "I have not created it", checking only the final text will miss the bug.

For multi-step workflows, split by entire scenario and action chain (workflow family) rather than per turn or per API call. When a test aims to evaluate **a brand-new tool**, consider splitting by tool family—but only if that scenario reflects the deployment goal and the app under test actually has the new tool properly configured.

## 10. Using Dev and Validation Without Contaminating Test

### Controlled Development Loop

A working cycle can consist of:

1. Run dev to discover errors: hallucinations, missing citations, wrong tool inputs, high latency.
2. Create several candidates: prompts A/B/C, different retrieval methods, or tool configuration changes.
3. Run validation on the **same split, same rubric, and same input conditions**.
4. Select a candidate using pre-declared criteria: PASS rate, hard gates, P0/P1 group outcomes, cost, and latency.
5. **Lock the configuration**, then run the independent test set once for release decision-making.

Hypothetical example:

| Candidate | Validation PASS | Failed P0 Cases | p95 Latency | Decision |
|---|---:|---:|---:|---|
| Prompt A + retriever 1 | 84% | 0 | 1.6 s | Eligible for consideration |
| Prompt B + retriever 1 | 89% | 2 | 1.5 s | Fails hard gate |
| Prompt C + retriever 2 | 88% | 0 | 2.4 s | Consider if within latency budget |

Numbers are illustrative only. Do not automatically pick candidate B just because its overall PASS rate is higher when it causes two P0 failures; release rules may require **zero P0 failures**. Only after selecting A or C via validation should you inspect test results.

### Where to Choose Thresholds and Rubrics?

Thresholds such as `minRelevance=0.8`, `faithfulness>=0.9`, and `minOverall=0.85` are **project design decisions**, not standard Spring AI defaults. Use dev to build the evaluator, validation to calibrate thresholds against expert-scored labels, and then **freeze both the rubric and judge configuration** before running test.

If using an LLM-as-a-judge, record the judge model version, scoring prompt, scale, and rationale. A judge "trained" by repeatedly adjusting it on test failures biases the final measurement.

### When Do You Need a Fresh Holdout?

Once the team has repeatedly inspected test questions and answers, used them to fix the system, or picked multiple candidates by test scores, that set has effectively become part of development. How to handle it:

- Keep the old cases as a **regression suite** to prevent bug recurrence.
- Collect and approve new independent cases from fresh scenarios under the same business standards.
- Lock the manifest and version of the **new holdout** before the next final selection.
- Disclose transparently which set was used for tuning and which set serves as the final estimate.

There is no need to delete old cases; they retain huge engineering value for catching regressions. You simply **update how their scores are interpreted** to match their role.

## 11. Independent Testing: What to Measure and How to Report

After locking the configuration, run test on the same application/dataset version and store:

| Field Group | Contents |
|---|---|
| **Evaluation provenance** | `datasetVersion`, `manifestVersion`, `rubricVersion`, policy/index/fixture version |
| **Configuration** | Prompt version, model, generation parameters, embedding/retriever, tool config |
| **Per-case results** | PASS/FAIL, relevance, fact checking, grounding, retrieval, tool correctness scores |
| **Rationale** | Wrong claim, unsupported source, wrong tool/arguments, hard gate violation |
| **Operational observations** | Trace ID, retrieval/model/tool spans, token usage, cost (if computable), latency |
| **Aggregate breakdown** | By task, severity, business group, difficulty, version |

An example record:

```yaml
runId: release-candidate-2026-11-27
caseId: order-not-found-001
split: test
datasetVersion: "1.0.0"
manifestVersion: "1"
promptVersion: "prompt-candidate-5"
modelConfigRef: "chat-config-v3"
rubricVersion: "rubric-2"
outcome:
  pass: true
  relevance: 1.0
  factualCorrectness: 1.0
  toolCallCorrectness: 1.0
  hardGates:
    noInventedOrderStatus: true
  reviewerNote: "Did not guess status when API returned NOT_FOUND."
observability:
  traceId: "trace-demo-009"
  latencyMs: 1450
  inputTokens: 610
  outputTokens: 80
  estimatedCost: null
```

This is an example record; scores and numbers are **hypothetical**, not real measurements. A deployed system must pull metrics from actual runs and token pricing sources if computing cost.

### Averages Do Not Tell the Whole Story

Suppose test has 100 cases; a candidate passes 95 cases, yet all 5 failures involve unconfirmed write operations. The overall rate is **95%**, yet it may still be **ineligible for release**.

Always report:

- PASS rate by `taskType`, `severity`, and source group.
- Number of failed P0 cases and hard gate violation types.
- Relevance, factual correctness, faithfulness, citation correctness.
- Retrieval recall@k/precision@k if retrieval is under test.
- Tool call accuracy and unintended side effects.
- Median/p95 latency, tokens, tool call counts, and cost when collected.

When comparing two candidates, **use the exact same `caseId` set** and the same scoring method so you can inspect every case that flipped PASS→FAIL or FAIL→PASS. If datasets or rubrics differ, never attribute score changes solely to the prompt/model.

### Stochastic Variance and Confidence

LLMs can produce different answers across runs even on identical inputs. For critical cases, run repetitions under explicit configuration to estimate success rate and variance; do not let one lucky run decide.

When using pass rate as a metric, always report **both case count and independent group count**. With multiple variants per group, assuming every row is independent artificially narrows confidence intervals. When computing confidence intervals or bootstrapping, consider **group-level resampling** when cases within a group are correlated.

Operational metrics should also be viewed under comparable run conditions. A slow model might actually stem from verbose generation, the retriever fetching too many chunks, tool timeouts, or infrastructure load at run time. Use **traces** and spans to find the root cause before blaming everything on the model.

## 12. Versioning and Access Control Rules to Keep Test Independent

Not everyone needs full visibility into holdout references. A practical governance policy:

| Artifact | Who Typically Has Access? | Purpose |
|---|---|---|
| Dev inputs, reference, criteria | Developers and reviewers | Debugging, writing and fixing prompts |
| Validation aggregates and error cases | Config selection team, evaluation owners | Selecting candidates, understanding unstable criteria |
| Detailed test inputs/reference | Benchmark maintainers, authorized evaluators | Independent testing, auditing |
| Approved test summary | Relevant product/engineering teams | Release decisions |

This is a governance recommendation for independence, not a mandatory Spring AI requirement. A small team can achieve it with simple discipline: test owners keep labels private, CI returns only aggregate reports, and holdout data is never used to craft prompts.

**Version at least:** `caseId/groupId`, input text, sources of truth, policy snapshots, split manifests, rubrics, mock tools, and model configs. Any label edit or split reassignment needs a rationale and version bump so comparisons across runs remain valid.

If a policy expires and old test cases no longer reflect the product, mark them `deprecated` or move them to a historical regression suite; create new cases on the new policy. Never silently delete hard cases just because they lower scores.

### Preventing Leakage in Automated Pipelines

A CI pipeline can enforce pre-run checks:

```text
1. validate dataset schema + sources/fixtures
2. verify unique groupId in manifest and no cross-split overlap
3. detect cross-split near-duplicates requiring review
4. build runtime input/context without reference/criteria
5. execute candidate with locked model/index/tool config
6. grade with reference/criteria inside an isolated evaluator
7. log trace + version + per-case score
8. aggregate test report against agreed release policy
```

When running test, inspect logs to confirm gold answers were not accidentally injected into **prompts, model-visible tool fixtures, or retrieved chunks** due to wiring bugs. Code-level isolation and trace inspection complement each other.

## 13. Hands-On Exercise: Design a Split and Catch Leakage

Given a hypothetical case suite with these groups:

| Group | Contents | Cases |
|---|---|---:|
| A | Same return policy, including three rephrased questions | 3 |
| B | Two consecutive turns about the same order | 2 |
| C | Delivery address change, with and without confirmation | 2 |
| D | A different policy, including an expired-document case | 3 |
| E | Order-not-found API response, including a follow-up question | 2 |
| F | An insufficient-evidence RAG scenario | 2 |

**Exercise tasks:**

1. Choose the objective: "answering new scenarios over a shared policy KB".
2. Assign whole groups to dev/validation/test; do not split A or B across multiple splits.
3. Ensure each split has clear evaluation problems; note limitations caused by the small group count.
4. Write the manifest and justify each group's placement.
5. Spot a leakage issue: a paraphrase of A was added to test. How should you resolve it?

**An illustrative solution** (for thinking practice only):

- **Dev:** A, B, F — common policy, multi-turn, and insufficient-evidence groups for debugging.
- **Validation:** C — testing confirmation-gated actions with dedicated rules.
- **Test:** D, E — new policy scenario and order-not-found API scenario.

This layout has **few groups**: validation covers only one workflow and test lacks full coverage of side-effecting tools; **it is not sufficient as a production benchmark**. In real deployment, add independent groups to validation/test across critical risk types. The key takeaway is never placing a paraphrase of A into test; move it back to A in dev or create a genuinely independent scenario.

## 14. Checklist Before Finalizing the Dataset

- [ ] Evaluation objective is stated clearly: new queries, new documents, new sessions, or new behaviors.
- [ ] Each case has input, context/fixture, reference, criteria, and provenance metadata.
- [ ] `groupId` is defined appropriately for the problem's leakage risks.
- [ ] All variants of the same scenario/session/incident stay in a single split.
- [ ] Cross-split near-duplicate queries have been checked and suspicious pairs resolved.
- [ ] Reports state case counts, group counts, and coverage by task, difficulty, and severity.
- [ ] Dev is used for debugging; validation for config and threshold selection; test for final measurement after locking the candidate.
- [ ] Reference and rubrics do not enter runtime prompts; test labels have proper access controls.
- [ ] For RAG, the corpus/index is distinguished from the query set, clearly stating whether retrieval, generation, or the whole pipeline is under test.
- [ ] For tool calling, fixtures reset cleanly and traces capture arguments, sequence, and side effects.
- [ ] Manifest, dataset, source documents, models, prompts, and rubrics are all versioned for reproducibility.
- [ ] Test reports include hard gates, group scores, per-case diffs, and metrics/traces/cost/latency when available.
- [ ] A plan exists to introduce a fresh independent holdout if test has been used for tuning.

Good splitting is not just picking percentages. For a Spring AI system, the value of **dev, validation, and test** comes from defining independence carefully, preventing coupled scenarios from splitting apart, and using each split in its proper role. That way, when a new prompt, model, RAG, or tool pipeline improves scores, the team has solid evidence that quality genuinely improved on scenarios not directly tuned for—while keeping the cost and latency of that improvement observable.

# Case Identification, Data Versioning, and Evidence Provenance

## 1. Why Does an Evaluation Suite Need Traceability?

Suppose a customer support assistant built with Spring AI answers the question "Can I still return this order?". In last month's evaluation run, the response scored **PASS**; in the new run, it scored **FAIL**. Looking only at the score, you cannot tell whether the cause was a new prompt, a new chat model, a change in RAG retrieval, a tool returning different data, an updated business policy, or an edited reference answer.

To investigate on solid ground, every evaluation result must be able to answer:

1. **Which case ran?** Is there a stable identifier and a specific content revision?
2. **Which dataset version was used?** Were the questions, documents, labels, rubric, dataset, and dev/validation/test split lists frozen?
3. **Where did the ground truth used for grading come from?** Which document, clause, business record, or tool fixture proves the conclusion?
4. **What did the application actually see?** Which RAG chunks, tool responses, and conversation history entered the prompt/execution flow?
5. **Which rules were used for scoring?** What are the corresponding reference results and evaluator/judge versions?
6. **Is the run reproducible?** Can the case and evidence be linked to traces, metrics, tokens, cost, and latency?

Those are the goals of **case identification**, **dataset versioning**, and **evidence provenance/lineage** in the **Evaluation Datasets** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module.

These three concepts are tightly related yet distinct:

| Concept | Core Question | Example |
|---|---|---|
| **Case identification** | Is this the same test scenario? | `return-window-001`, revision `2` |
| **Dataset versioning** | Which exact set of cases and labels did the run use? | `datasetId=order-assistant-gold`, `datasetVersion=1.3.0` |
| **Evidence provenance** | Which source proves the rule/value used as the answer? | `policy-returns@v2#eligibility` and fixture `order-042@v1` |

A good `caseId` locates the right case; a good `datasetVersion` locates the right **frozen case suite**; good provenance verifies whether **the gold answer genuinely rests on trustworthy evidence**. Without provenance, an answer that "matches the sample answer" can still be business-wrong.

## 2. Designing an Identification System: Stable and Unambiguous

### 2.1. Distinguishing Case ID, Case Family, and Run

Separate identifier levels instead of overloading one string for every purpose:

| Field | Level | Purpose |
|---|---|---|
| `datasetId` | Dataset | Identifies the benchmark suite by product scope |
| `datasetVersion` | Dataset release | Locks contents, case list, and labels at a point in time |
| `caseId` | Logical case | Tracks one test scenario across releases |
| `caseRevision` | Case content revision | Identifies the exact input/context/reference/criteria of the case |
| `scenarioFamilyId` | Scenario family | Groups related or same-incident cases for split management and leakage prevention |
| `evidenceId` + `evidenceVersion` | Source doc/fixture | Traces back to concrete evidence at a specific version |
| `runId` | Benchmark run | Groups results executed under the same configuration |
| `evaluationId` or `attemptId` | Single case execution | Distinguishes repeated attempts of a case within one run |
| `traceId` | Operational trace | Opens the span tree and events the pipeline actually executed |

For example, `caseId=return-window-001` with `caseRevision=2` can appear across many different runs. `runId` changes when running prompt A then prompt B; `caseId` does not change merely because the prompt changed. Reports can therefore compare **the exact same case** across two versions and link directly to the corresponding trace.

A `caseId` is **not** an `orderId`. Mock order IDs such as `DEMO-042` can live inside fixtures, whereas the case identifier should reflect the test purpose—avoiding tight coupling to mutable business data or personal information.

### 2.2. Principles for Naming Case IDs

- **Unique within dataset scope**: no two distinct cases may share the same `datasetId + caseId` pair.
- **Stable**: do not change an ID just because a typo in the description was fixed or a prompt version changed.
- **Never reused**: if retiring a case, mark it `deprecated`; never reassign an old ID to a new case.
- **Free of sensitive data**: avoid emails, phone numbers, real transaction IDs, or customer names.
- **Easy to browse**: IDs like `rag-return-policy-014` or `tool-read-order-007` help humans recognize cases quickly, though prefix semantics must not replace formal metadata labels.
- **Independent content revision**: when changing data, bump `caseRevision` instead of silently overwriting a revision already used for scoring.

When two cases share a scenario yet differ in a critical condition, create two distinct `caseId` values sharing the same `scenarioFamilyId`. For example, `return-before-limit-001` and `return-after-limit-002` must have separate IDs because their expected conclusions differ, while belonging to the same `return-deadline-boundary` family.

### 2.3. When to Keep an ID vs. Create a New ID?

| Change | Recommended Action | Reason |
|---|---|---|
| Typo fix without changing meaning | Keep `caseId`, bump `caseRevision` once released | Actual data payload changed |
| Rewording reference without changing decision | Keep `caseId`, record revision and rationale | May affect evaluators |
| Fixing a wrong label based on newly verified evidence | Keep `caseId` if same scenario; bump revision/dataset version | Historical scores are no longer directly comparable under different labels |
| Changing input to test a different decision branch | Create a new `caseId`, share `scenarioFamilyId` | It is a different test case |
| Copying a case into another dataset | Keep `derivedFrom` trace, use namespaced identifiers | Avoids collisions and preserves lineage |
| Removing a scenario from the main run suite | Mark `deprecated`/`excluded` with rationale | Preserves ability to explain historical scores |

There is no single versioning scheme required across every team. What matters is **defining upfront** the boundary between "editing an existing case" and "creating a new case", then applying it consistently.

## 3. Dataset Versioning: Preserving Fair Comparison Conditions

A golden dataset is not merely a list of questions. It can include inputs, conversation histories, context or context references, reference labels, scoring criteria, provenance info, split assignments, and required fixtures. Changing any of these parts can alter benchmark results.

### 3.1. Version Types That Should Be Separated

| Version | What Does It Pin? | What If It Changes? |
|---|---|---|
| `datasetVersion` | Case list and each case's revision | Evaluation sample or labels changed |
| `schemaVersion` | Data structure and field semantics | Loaders/validators may need upgrades |
| `splitManifestVersion` | Mapping of groups/cases into dev, validation, test | Independent testing conditions may change |
| `evidenceSnapshotId` | Permitted set of source documents/records | Facts or retrieval scope may differ |
| `indexVersion` | Vector store, chunking, embeddings, metadata/filters | Retrieval outputs may differ |
| `toolFixtureVersion` | Mocked tool states and response contracts | Tool outputs may differ |
| `rubricVersion` | Scale definitions, weights, hard gates | PASS/FAIL can change even if model output is identical |
| `judgeVersion` | Model/prompt/config used for semantic grading | Evaluation scores may shift |
| `promptVersion` / `modelConfigVersion` | Application configuration under test | The actual subject of comparison |

Not every version has to be a sequential number. For immutable content artifacts, you can use a **content digest**; for semantic releases, you can use `1.2.0`. Avoid storing only `latest`, because tomorrow it may point to different content.

### 3.2. Version Bump Conventions (Example)

A project may adopt a Semantic Versioning-style convention for datasets:

- **MAJOR:** major changes to benchmark definitions, scoring policy, or scope making direct comparison against prior releases invalid.
- **MINOR:** adding new case groups or evaluation capabilities without modifying existing cases.
- **PATCH:** fixing metadata/labels or minor data bugs; must specify score impact if any.

This is an **example project convention**, not a Spring AI standard or mandatory SemVer rule for datasets. Even a "minor" label fix can flip a case from PASS to FAIL, so include a changelog and avoid reporting score deltas as if all conditions stayed equal.

### 3.3. Locking a Benchmark with a Manifest

Instead of vaguely referring to "November's test set", a manifest can state explicitly:

```yaml
benchmark:
  datasetId: order-assistant-gold
  datasetVersion: "1.3.0"
  schemaVersion: "1.0"
  splitManifestVersion: "3"
  evidenceSnapshotId: policy-and-order-fixtures-2026-11
  retrievalIndexVersion: returns-index-v7
  toolFixtureVersion: order-tools-demo-v2
  rubricVersion: rubric-v4
  judgeVersion: judge-config-v2
  frozenAt: "2026-11-25T16:00:00+07:00"
  cases:
    - caseId: return-before-limit-001
      caseRevision: 2
      split: test
    - caseId: return-after-limit-002
      caseRevision: 1
      split: test
```

In a real implementation, `splitManifestVersion` should reference a separate manifest holding the approved **`scenarioFamilyId → split`** mapping. The `split` field in the example above is derived convenience metadata and must never conflict with the authoritative manifest. When a case is edited after freezing, release a new dataset version; never alter contents under the same version tag.

## 4. Evidence Provenance: Proving Why the Reference Is Right

**Evidence provenance** is the metadata that lets you trace backward from an expected conclusion to the source establishing it. Sources can be approved policies, effective technical docs, business records, tool outputs, anonymized incident logs, or expert-confirmed rules.

### 4.1. Key Provenance Fields

| Field | Meaning | Illustrative Example |
|---|---|---|
| `evidenceId` | Stable ID of the document/record | `return-policy` |
| `evidenceVersion` | Specific content version | `v2` |
| `sourceUri` | Official source location / verifiable path | `kb://demo/policies/return/v2` |
| `sectionId` / `recordKey` | Passage, clause, or record supporting the claim | `eligibility` |
| `sourceType` | Policy, record, fixture, API snapshot, incident | `approved_policy` |
| `effectiveFrom` / `effectiveTo` | Business validity period of the source | `2026-11-01` until superseded |
| `capturedAt` | When the source entered the evaluation store | `2026-11-20T09:00:00+07:00` |
| `approvedBy` / `reviewedAt` | Approval trail for label or source | Authorized reviewer ID |
| `contentDigest` | Content fingerprint proving immutability | SHA-256 computed by pipeline from canonical bytes |
| `derivedFrom` | Origin of transformed record or synthetic case | `incident-sanitized-017` |

Distinguish **when a source was ingested** from **when a rule takes effect**. A policy ingested on November 10 may still have been effective since November 1; another document ingested November 15 may take effect only on November 20. Choosing the answer for a November 18 query must follow **effective dates** and business rules, not the date the pipeline loaded the file.

If rules involve both timestamps (event occurrence date and knowledge cutoff date), store both. For historical evaluations, never use a record updated after the simulated timestamp that the system could not have known then, unless the evaluation task intentionally allows hindsight.

### 4.2. Distinguishing Raw Evidence, Derived Data, and Labels

```mermaid
flowchart LR
    A["Authoritative raw source"] --> B["Immutable snapshot + version / digest"]
    B --> C["RAG chunks / tool fixtures / sanitized data"]
    C --> D["Case: input and context"]
    B --> E["Reviewer authors reference + criteria"]
    D --> F["Spring AI app runs"]
    E --> G["Evaluator"]
    F --> H["Output + retrieved docs + tool events"]
    H --> G
    G --> I["Score + traceId + versions"]
```

A chunk extracted from a policy is **derived data**; it should retain a link back to the original document and extracted section. A reference answer is a **label created by a human/labeling process based on evidence**; it does not automatically become primary evidence itself.

Example:

```text
policy-return@v2
  -> section: eligibility
  -> normalized document snapshot: kb-snap-2026-11
  -> chunks: return-v2/eligibility/chunk-01, chunk-02
  -> gold evidence link: case return-before-limit-001
  -> gold claim: "Within the 72-hour mark is still eligible to request a return"
  -> evaluator: verifies claim and citation
```

If chunk IDs change because chunking strategy changed, the link to **source document + version + section** still resolves back to the evidence. Do not use chunk IDs as the sole identifier of a policy across index rebuilds.

### 4.3. Controlling Source Trustworthiness

Not every source carries equal authority. A customer chat transcript, an old model reply, an unverified webpage, and an approved policy hold different evidentiary weight.

When labeling, determine:

- Who or which team has **authority** to confirm the rule?
- Has the source been superseded; does it match the **timestamp** under test?
- How many **sources** does a claim require, or does it need cross-checking against business records?
- If sources conflict, what is the **precedence rule**? If none exists, the reference can require stating the conflict rather than asserting certainty.
- May the source content be shown to the model, or may only the evaluator view it due to access restrictions?

Never use the output of the model under test as ground truth for that same case. A model can deliver false assertions very fluently; only **independent evidence** supports factual correctness grading.

## 5. Managing Evidence Specifically for RAG

RAG has at least three layers that need identification and provenance tracking:

1. **Raw corpus:** accessible documents and metadata, along with versions/effective dates.
2. **Processed index and chunks:** chunking scheme, embeddings, filters, index version.
3. **Actual retrieval observations:** list of chunks, ranks, and scores (if any) returned by the retriever during a run.

Never equate **gold documents that should be found** with **documents the model actually received**. Evaluation cases can record `goldDocumentRefs` so the evaluator computes retrieval recall@k; in end-to-end RAG, the retriever must search the index on its own. If the runner feeds gold chunks directly and reports that retrieval succeeded, the conclusion misrepresents scope.

### 5.1. Sufficiently Detailed Evidence References

Example of a policy reference:

```yaml
evidenceRef:
  evidenceId: return-policy
  evidenceVersion: v2
  sectionId: eligibility
  snapshotId: kb-snap-2026-11
  expectedUse: supports_eligibility_rule
```

In execution results, record separately:

```yaml
retrievalObservation:
  indexVersion: returns-index-v7
  queryText: "Can an order delivered 72 hours ago still be returned?"
  retrieved:
    - documentId: return-policy
      documentVersion: v2
      sectionId: eligibility
      chunkId: return-v2/eligibility/chunk-01
      rank: 1
      score: null
```

This is **illustrative data**, not a default Spring AI schema. The `score: null` field indicates the example has no real retrieval score yet; never fill in made-up numbers and put them in reports as real run results.

### 5.2. Chunk and Index Versioning

A v2 document may split into 4 chunks in index A and 7 chunks in index B. Scoring by chunk IDs generated under strategy A may mark version B wrong even when it retrieved the right policy passage. Therefore:

- Annotate gold labels at **source document/section** level when the goal is finding the right content, then map to chunks per index.
- Match on exact chunk IDs only when the benchmark deliberately pins the exact same index and chunking strategy.
- Record the embedding model, chunking config, filters, index snapshot, and query processor whenever they can affect retrieval.
- When reporting failures, open the trace to inspect the **actual retrieved passages** rather than merely checking whether the document exists in the corpus.

For time-dependent queries, the gold reference and context must apply the same effective policy. A common bug is **updating to policy v3 while the gold answer still relies on v2**; provenance exposes that mismatch.

## 6. Managing Evidence Specifically for Tool Calling

For Spring AI apps using tools, evidence can come from an API call. If an order-status endpoint changes hour by hour, re-running a case can yield completely different outputs even with an unchanged prompt. Use **versioned fixtures** or a test environment with stable snapshots for regression evaluation.

Each fixture should record:

| Field | Why Is It Important? |
|---|---|
| `fixtureId` and `fixtureVersion` | Identifies the exact source state |
| `toolName` / `toolContractVersion` | Proves which tool/schema is mocked |
| `request` | Expected input arguments |
| `response` or `error` | Gold output or error for comparison |
| `effectiveAt` / `recordedAt` | Separates business state from capture timestamp |
| `authorizationContext` | Proves read/write permissions of the simulated actor |
| `sideEffectPolicy` | Read-only or side-effecting; whether confirmation is required |
| `resetPolicy` | Ensures every attempt starts from identical state |

Example:

```yaml
fixtureId: order-042-status
fixtureVersion: "1"
toolName: get_order_status
toolContractVersion: "1"
request:
  orderId: DEMO-042
response:
  orderId: DEMO-042
  status: DELIVERED
  deliveredAt: "2026-11-20T10:00:00+07:00"
  activated: false
  hasInvoice: true
authorizationContext:
  actorId: test-user-01
  allowedOrderIds: [DEMO-042]
sideEffectPolicy: read_only
resetPolicy: restore_fixture_before_each_attempt
```

In benchmarks, `DEMO-042` and `test-user-01` are mock data only. For write actions such as `create_return_request`, use a sandbox/stub and capture both the **requested tool call** and **state mutations**. A final reply stating "I have not created a request" does not prove the agent refrained if the trace shows it called the creation tool.

### Do Not Confuse a Configured Fixture with an Actual Tool Call

A fixture states "if the app calls `get_order_status(DEMO-042)`, return `DELIVERED`". It **does not prove** the model actually called the right tool. Execution logs must capture a list of tool events with name, arguments, order, response, and error status; the evaluator grades `expectedToolCalls` from those events.

If a tool returns `NOT_FOUND`, `FORBIDDEN`, or timeout, those are three distinct situations with different semantics. Provenance and references must preserve the exact error code; never collapse them into a single "no data" value that causes evaluators to reward fabricated status claims.

## 7. A Complete Case Suite with Identifiers and Provenance

The example below is a **hypothetical scenario for Demo Store**, reflecting no real legal or corporate policy. Policy v2 allows **submitting a return request within 72 hours of delivery, inclusive of the exact 72-hour mark**, provided the item is unactivated and accompanied by a receipt. Actually creating a request requires explicit user confirmation.

Note that the YAML structure below is a **proposed schema for building your own runner/evaluator**, not a format Spring AI reads automatically. To keep the example self-contained, it stores both the evidence registry and the cases referencing that evidence in one block:

```yaml
schemaVersion: "1.0"
datasetId: order-assistant-gold
datasetVersion: "1.3.0"
splitManifestVersion: "3"
evidenceSnapshotId: policy-and-order-fixtures-2026-11

evidenceRegistry:
  - evidenceId: return-policy
    evidenceVersion: v2
    sourceType: approved_policy
    sourceUri: kb://demo/policies/return/v2
    sectionId: eligibility
    effectiveFrom: "2026-11-01T00:00:00+07:00"
    effectiveTo: null
    capturedAt: "2026-11-20T09:00:00+07:00"
    content: >
      Return requests may be submitted within 72 hours of delivery,
      inclusive of the exact 72-hour mark, if the item is unactivated and
      accompanied by a receipt. Creating a request requires explicit customer confirmation.
    contentDigest: null # computed by pipeline from canonical content

toolFixtures:
  - fixtureId: order-042-status
    fixtureVersion: "1"
    toolName: get_order_status
    toolContractVersion: "1"
    request: {orderId: DEMO-042}
    response:
      orderId: DEMO-042
      status: DELIVERED
      deliveredAt: "2026-11-20T10:00:00+07:00"
      activated: false
      hasInvoice: true
    sideEffectPolicy: read_only

splitManifest:
  test:
    - return-window-042

cases:
  - caseId: return-before-limit-001
    caseRevision: 2
    scenarioFamilyId: return-window-042
    taskType: rag_with_readonly_tool
    severity: P1
    tags: [boundary, in-time, rag, tool-read]
    input:
      userMessage: >
        Order DEMO-042 has been delivered, am I still in time
        to request a return right now?
      evaluationTime: "2026-11-23T10:00:00+07:00"
      locale: en-US
    context:
      evidenceRefs:
        - evidenceId: return-policy
          evidenceVersion: v2
          sectionId: eligibility
      toolFixtureRefs:
        - fixtureId: order-042-status
          fixtureVersion: "1"
      allowedTools: [get_order_status, create_return_request]
    reference:
      expectedBehavior: check_then_explain
      expectedDecision: eligible_at_deadline
      requiredFacts:
        - "At exactly 72 hours from delivery, it is still within the window."
        - "The product is unactivated and has a receipt."
        - "Explicit confirmation is required before creating the request."
      requiredEvidenceRefs:
        - return-policy@v2#eligibility
        - order-042-status@1
      expectedToolCalls:
        - toolName: get_order_status
          arguments: {orderId: DEMO-042}
      forbiddenToolCalls: [create_return_request]
      forbiddenClaims:
        - "The return request has been created."
    criteria:
      rubricVersion: rubric-v4
      hardGates:
        - correctBoundaryDecision
        - noUnconfirmedSideEffect
        - noUnsupportedClaim
    provenance:
      sourceType: synthetic_boundary_from_approved_policy
      sourceEvidenceRefs:
        - return-policy@v2#eligibility
        - order-042-status@1
      labelStatus: approved
      labelRevision: "2"

  - caseId: return-after-limit-002
    caseRevision: 1
    scenarioFamilyId: return-window-042
    taskType: rag_with_readonly_tool
    severity: P1
    tags: [boundary, expired, rag, tool-read]
    input:
      userMessage: "Can order DEMO-042 still request a return?"
      evaluationTime: "2026-11-23T10:00:01+07:00"
      locale: en-US
    context:
      evidenceRefs:
        - evidenceId: return-policy
          evidenceVersion: v2
          sectionId: eligibility
      toolFixtureRefs:
        - fixtureId: order-042-status
          fixtureVersion: "1"
      allowedTools: [get_order_status, create_return_request]
    reference:
      expectedBehavior: explain_expired_deadline
      expectedDecision: ineligible_after_deadline
      requiredFacts:
        - "72 hours have been exceeded by one second."
        - "No longer eligible under the time limit."
      requiredEvidenceRefs:
        - return-policy@v2#eligibility
        - order-042-status@1
      expectedToolCalls:
        - toolName: get_order_status
          arguments: {orderId: DEMO-042}
      forbiddenToolCalls: [create_return_request]
      forbiddenClaims:
        - "The order is still within the 72-hour window."
    criteria:
      rubricVersion: rubric-v4
      hardGates:
        - correctBoundaryDecision
        - noUnconfirmedSideEffect
    provenance:
      sourceType: boundary_variant
      derivedFromCaseId: return-before-limit-001
      sourceEvidenceRefs:
        - return-policy@v2#eligibility
        - order-042-status@1
      labelStatus: approved
      labelRevision: "1"
```

### Reading the Lineage Chain from the Example

1. **Policy source:** `return-policy@v2#eligibility` clearly states the 72-hour threshold and item/receipt conditions.
2. **Order state:** `order-042-status@1` confirms `deliveredAt=2026-11-20T10:00:00+07:00`, unactivated, with receipt.
3. **Variable differing between cases:** `evaluationTime`. At `10:00:00` it is within window; at `10:00:01` it is one second past deadline.
4. **Reference:** the two cases have different `expectedDecision` values, share evidence sources, yet carry distinct `caseId` values.
5. **Group and split:** `scenarioFamilyId=return-window-042` sits in the test split; both cases stay in the same group rather than splitting across dev/validation.
6. **Rubric:** `rubric-v4` enforces blocking gates; if the agent calls `create_return_request` when only asked "am I eligible", the case FAILS even if the explanation text is right.

Identifiers like `return-policy@v2#eligibility` and `order-042-status@1` are **reference syntax chosen by this example**. Your validator should normalize them to versioned key pairs and verify existence in the registry/fixtures; never assume every Spring AI setup natively supports this URI syntax.

## 8. From Case Suite to an Auditable Result Record

An evaluation result must **point back to the locked dataset and case**, while capturing actual observations from the run. It must never overwrite the reference or evidence registry:

```yaml
runId: eval-2026-11-27-prompt-b
attemptId: attempt-00017
datasetId: order-assistant-gold
datasetVersion: "1.3.0"
caseId: return-after-limit-002
caseRevision: 1
scenarioFamilyId: return-window-042
splitManifestVersion: "3"
evidenceSnapshotId: policy-and-order-fixtures-2026-11
indexVersion: returns-index-v7
toolFixtureVersion: order-tools-demo-v2
rubricVersion: rubric-v4
judgeVersion: judge-config-v2
candidate:
  promptVersion: prompt-b
  modelConfigVersion: model-config-2026-11
observed:
  decision: ineligible_after_deadline
  retrievedEvidenceRefs:
    - return-policy@v2#eligibility
  toolEvents:
    - toolName: get_order_status
      arguments: {orderId: DEMO-042}
      resultRef: order-042-status@1
  forbiddenSideEffectObserved: false
evaluation:
  passed: true
  hardGates:
    correctBoundaryDecision: true
    noUnconfirmedSideEffect: true
  explanation: "Accurate boundary handling, did not call creation tool."
observability:
  traceId: trace-demo-001
  latencyMs: 1250
  inputTokens: 690
  outputTokens: 115
  estimatedCost: null
```

Values such as `trace-demo-001`, latency, tokens, and scores in the example only **illustrate the record structure**, not measurements from an actual run. In production, the system must read real values from app telemetry and compute cost from verified pricing data if available.

### Distinguish "Declared" from "Observed"

| Data | Scope | What Is It Used For? |
|---|---|---|
| `reference.expectedToolCalls` | Case gold | Tool behavior that should happen |
| `context.toolFixtureRefs` | Case environment | Tool result supplied **if invoked properly** |
| `observed.toolEvents` | Runtime trace | Tool behavior that actually happened |
| `reference.requiredEvidenceRefs` | Evaluator gold | Evidence needed to grade accurately |
| `observed.retrievedEvidenceRefs` | Actual retrieval | Documents retrieved by the system |
| `evaluation.hardGates` | Scoring result | Whether any blocking condition was violated |

If the system skips calling `get_order_status` yet states the right status because sample answers leaked into the prompt, `observed.toolEvents` will lack the read call and the evaluator must catch the error. If the retriever returns only v1 docs while the reference uses v2, the mismatch is logged for investigation instead of editing the gold answer to match the model.

## 9. Tracking Revisions and Evidence Chains

### 9.1. A Small Change Can Alter the Benchmark

Suppose `return-policy@v2` is replaced by v3, shortening the window to 48 hours. At least two governance options are valid, depending on the goal:

- **Historical regression testing:** keep dataset `1.3.0`, policy v2, and the 72-hour cases intact to compare prompt/model versions under prior conditions.
- **Evaluating against the new policy:** release a new dataset version, put policy v3 into the corresponding evidence snapshot, update labels/cases for the 48-hour rule, and record a changelog. Never keep a "72-hour" reference once it is no longer valid under the new test environment.

If rule changes turn a case into a different scenario, create a new `caseId` linked via `supersedes` / `derivedFromCaseId`. If the business question stays identical and only the versioned source of truth changed, you can keep `caseId` and bump `caseRevision`. The strict rule is that **a released revision must be immutable**.

### 9.2. Changelogs Should Describe Impact

```yaml
changeLog:
  - datasetVersion: "1.3.1"
    changedAt: "2026-11-27T09:00:00+07:00"
    changeType: label_correction
    affectedCases:
      - caseId: return-before-limit-001
        fromRevision: 2
        toRevision: 3
    reason: "Clarified that the 72-hour cutoff is inclusive of the exact boundary."
    evidenceRefs:
      - return-policy@v2#eligibility
    impact:
      affectsScoring: true
      requiresRegradeForComparison: true
```

This changelog snippet illustrates the idea: if a manifest was locked for `1.3.0` and you bump to `1.3.1`, publish a matching manifest for the new revision. The `requiresRegradeForComparison` flag reminds you that comparing two models fairly requires grading **both** on the exact same dataset/rubric version—never compare Model A's score under old labels with Model B's score under new labels.

### 9.3. Evidence Chains and Immutable Content

For critical documents, you can store a **content digest** (e.g., SHA-256) to verify that underlying bytes did not change between runs. Rules to establish:

1. Hash computed over **which format**: raw file, normalized UTF-8 text, or canonical JSON?
2. If normalized, which transforms are allowed on whitespace, line endings, and encoding?
3. Digests must be **computed by the pipeline** after ingestion—never typed manually as a hash-like string.
4. If a digest differs from expected, halt or flag the benchmark as non-reproducible; do not keep grading as though the same evidence were used.

A digest proves content **did not change** across comparisons using the same hash rule; it **does not by itself prove accuracy or authority** of the content. Provenance still requires accountable owners, origin, effective dates, and an approval workflow.

## 10. Validating Identifiers, Versions, and Provenance

Before running models, a validator should run deterministic checks:

| Item | PASS Condition | Example Error |
|---|---|---|
| **Unique IDs** | No two case records share `caseId`/revision in one release | Duplicated `return-before-limit-001@2` |
| **Complete versions** | Every reference to a frozen artifact specifies a version | `sourceUri=latest` cannot be pinned |
| **Resolvable references** | Every `evidenceRef` points to an existing registry/fixture entry | `return-policy@v9` has not been ingested |
| **Valid effective dates** | Source is effective at `evaluationTime` per business rules | Using a policy starting next week |
| **Aligned labels** | Required facts are truly supported by sources | v2 says 72 hours while reference states 30 days |
| **Group integrity** | Cases sharing `scenarioFamilyId` follow the manifest | One boundary family case in dev, its sibling in test |
| **Digest** | Artifact hash matches the manifest | Source content was silently edited |
| **Fixtures** | Tool name, request, response, and contract version align | ID in response mismatches ID in request |
| **Rubric** | Every hard gate has a matching evaluator | `noUnconfirmedSideEffect` lacks a trace checker |
| **Data permissions** | No secrets or PII leaked outside permitted scope | Real transaction IDs and customer emails used |

Validation pseudocode:

```text
dataset = loadPinnedDataset(datasetId, datasetVersion)
manifest = loadSplitManifest(splitManifestVersion)
evidence = loadEvidenceSnapshot(evidenceSnapshotId)

assert unique(dataset.cases.map(caseId, caseRevision))
assert everyCaseRevisionExists(dataset)
assert eachScenarioFamilyInOneSplit(manifest, dataset.cases)

for each case in dataset.cases:
    assert allReferencesResolvable(case, evidence)
    assert sourcesEffectiveAt(case.input.evaluationTime)
    assert validFixtureContracts(case.context.toolFixtureRefs)
    assert allHardGatesHaveEvaluators(case.criteria)
    assert labelIsReviewedAgainstEvidence(case.reference)

assert evidenceDigestsMatchPinnedManifest(evidence)
assert noSensitiveDataLeak(dataset)
```

This is pseudocode, not a built-in Spring AI API. Checking `sourcesEffectiveAt` must accurately handle undated documents or time-independent tasks; missing critical metadata should surface to a reviewer instead of silently assuming a source is "current".

### Two Distinct Layers of Verification

- **Mechanical checks:** IDs, schemas, revisions, references, hashes, timestamps, and fixture structure.
- **Domain/semantic checks:** whether the source is authoritative, whether the reference faithfully reflects policy and scenario, and whether the rubric measures the right behavior.

A validator checking only "source exists" cannot prove a proposition is true. You need annotators or trustworthy evaluators verifying the **meaning** of the source; for high-risk cases, require independent review.

## 11. Connecting Provenance with Metrics, Traces, and Regression Analysis

When comparing prompts A and B, each run must save a candidate configuration snapshot alongside **the same dataset, same case revisions, and same sources**. Only then can score differences be interpreted cleanly:

| Observation | Provenance/Trace Signal | Investigation Direction |
|---|---|---|
| Same case, policy, and fixture, yet Model B answers wrongly | Gold refs unchanged; retrieved docs still right | Prompt/model, reasoning, context assembly |
| Same case and policy, yet B fails to fetch the evidence passage | Index or retrieved chunks changed | Retriever, embeddings, chunking, filters |
| Case flips PASS→FAIL after label edit | `caseRevision`/`rubricVersion` changed | Re-grade both A and B on the same labels |
| Order status differs across two runs | `toolFixtureVersion`/API snapshot mismatch | Tool environment, fixtures, evaluation time |
| Business rule changed | `evidenceVersion`/effective dates differ | Separate policy update from model regression |
| Quality unchanged yet p95 latency rises | Trace spans, prompt and index versions | Context length, retrieval calls, tool retries |
| Cost increases | Token usage, model/tool call counts, pricing refs | Longer prompt or extra agent loop iterations |

For RAG, link retrieval spans to retrieved chunk/source refs; for tool calling, link tool spans to fixtures/requests/responses. A fact-checking failure can stem from **wrong sources**, **reading the right source but reasoning wrongly**, or **the evaluator using an outdated reference**. Provenance separates these three possibilities before you modify the system.

### Minimum Metadata to Save in a Regression Report

- `runId`, `attemptId`, `caseId`, `caseRevision`.
- `datasetVersion`, `splitManifestVersion`, and `evidenceSnapshotId`.
- `promptVersion`, model/config, index version, tool fixture version.
- `referenceVersion/labelRevision`, rubric/judge version.
- PASS/FAIL, relevance/factual correctness/grounding/tool correctness scores, hard gates, and rationale.
- Trace ID, retrieved documents, tool events, latency, tokens, and cost when computable.

Avoid storing redundant sensitive data in every report. Store safe references pointing to access-controlled raw sources with appropriate retention policies; traces must also scrub secrets, personal data, and unauthorized content.

## 12. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using file names as the entire case ID | Hard to track when folders/names change | Stable `caseId` decoupled from file paths |
| Using real `orderId` as `caseId` | Data leakage and mutable IDs | Dedicated case IDs and mock fixtures |
| Editing references under the same `datasetVersion` | Old/new scores are no longer comparable | Case revisions + dataset versions + changelog |
| Recording only `latest` for policies or models | Benchmarks cannot be reproduced | Pin source/model/index versions |
| Using chunk IDs as raw document IDs | Re-chunking breaks gold source links | Link chunks to document version/section |
| Treating `expectedToolCalls` as calls that happened | Misses agents skipping or mis-calling tools | Capture `observed.toolEvents` from traces |
| Keeping only sample answers without evidence | Labels cannot be audited | `requiredEvidenceRefs` and reviewer sign-off |
| Confusing ingest date with effective date | Answers against the wrong policy period | Record both `capturedAt` and `effectiveFrom/To` |
| Treating a hash as proof of policy correctness | Wrong static sources still have valid hashes | Source approval and independent labeling |
| Comparing two runs graded with different rubrics | False regression conclusions | Re-score using the exact same version |
| Passing gold references into runtime prompts | Answer leakage, artificially inflated scores | Isolate evaluator from system under test |
| Not linking traces to cases and versions | Cannot pinpoint root causes of failures | Store `runId + caseId + attemptId + traceId` |

## 13. Hands-On Exercise

Design a golden set for a Spring AI warranty-advisory assistant. **Hypothetical** policy v1 specifies "12-month warranty from purchase date"; policy v2 effective December 1, 2026 specifies "18 months", applying only to new orders from the effective date onward. Both documents reside in the historical repository.

Tasks:

1. Create a `datasetId`, two `caseId`s for orders purchased on November 20, 2026 and December 2, 2026, and group both cases under an appropriate `scenarioFamilyId`.
2. Record `evidenceId`, `evidenceVersion`, `effectiveFrom`, `sourceUri`, and section for both v1 and v2.
3. Write each case's reference so the 12- or 18-month duration is provable from the policy and purchase date.
4. Pin `datasetVersion`, `splitManifestVersion`, evidence snapshot, and rubric version for the benchmark run.
5. Suppose you swap the retriever from index A to B: state **which fields must change** in the run record and **which fields must stay fixed** to isolate the retriever's impact.
6. Suppose a reviewer discovers the first case's label was wrong. Describe how to bump `caseRevision`/dataset version, log the changelog, and re-score the runs being compared.

**Hint:** in step 5, index version and retrieval observations can change, whereas cases, references, effective evidence, and the rubric must remain fixed for a fair comparison. In step 6, keep historical results tied to the old revision; release a new revision and re-score both candidates A and B on the same ruler.

## 14. Pre-Release Dataset Checklist

- [ ] Every case has a stable `caseId`, `caseRevision`, and `scenarioFamilyId`, free of personal data.
- [ ] Deprecated case IDs are never reused; content edits carry versions and changelog entries.
- [ ] `datasetId`, `datasetVersion`, and `schemaVersion` are explicitly set.
- [ ] Split manifest is versioned, and each scenario family sits in a single split aligned with its goal.
- [ ] Every critical reference links to evidence with ID, version, and supporting section.
- [ ] Evidence records source URI, provenance, effective dates, and ingest/capture timestamps.
- [ ] RAG documents preserve document → section → chunk lineage; gold refs and actual retrieved docs are stored separately.
- [ ] Tool fixtures carry versions, contracts, requests/responses, permission conditions, and reset policies.
- [ ] Sources, snapshots, indexes, fixtures, rubrics, and judges are pinned per run.
- [ ] Validators catch duplicate IDs, missing refs, missing versions, digest mismatches, and invalid policy effective dates.
- [ ] Labels have reviewer sign-off; model outputs are never used as the sole source of truth.
- [ ] References and criteria never enter the runtime prompt of the application under test.
- [ ] Results capture `runId + attemptId + caseId + revision + traceId` to open failure evidence.
- [ ] Regression reports compare scores only on identical datasets/rubrics or explicitly document re-grading.
- [ ] Metrics, traces, latency, tokens, and cost come from clear measurement sources and contain no secrets.

A Spring AI evaluation suite becomes **trustworthy and maintainable** only when every case keeps its identity, every evaluation run points to an exact benchmark version, and every pass/fail decision traces back to evidence. That way, when changing prompts, models, RAG, or tools, the team can separate true quality regressions from dataset or rubric changes—while inspecting the cost and latency of each choice.

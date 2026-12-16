# Distinguishing Expected Relations from Unverified Assumptions

In software testing, testers sometimes do not know the exact right output for a complex input. An algorithm may process large datasets, a service may aggregate multiple sources, or a business workflow may span many states. When no direct oracle exists for individual inputs, **metamorphic testing** helps verify relationships across multiple executions.

However, a metamorphic relation has value only when it reflects a verified rule. A claim like "changing input order leaves output unchanged" sounds plausible, yet can be false if order carries business semantics. "Adding a filter only shrinks results" can fail when pagination, ranking, or mutating data interferes between queries. Turning an unclear assumption into an oracle leads tests to report false defects or accept broken behavior.

This lesson focuses on distinguishing **grounded expected relations** from **unverified assumptions**. Designers must explicitly state the applicability domain, transformation, preconditions, output relations, and evidence sources. Without solid backing, a relation must be logged as an open question for confirmation—never used as a PASS/FAIL criterion.

## Learning Objectives

After this lesson, learners can:

- Explain metamorphic testing and the role of metamorphic relations when direct oracles are absent.
- Describe a relation using source input, transformation, preconditions, and output relation.
- Distinguish verified rules from assumptions based on intuition or limited observation.
- Identify evidence sources supporting approval of an expected relation.
- Spot common faulty assumptions regarding order, monotonicity, invariance, time, and data.
- Design tests for invariant, equivalence, monotonic, inverse, and repeated relations.
- Verify relations on data domains and states matching the contract.
- Analyze failures to separate product bugs, relation bugs, and test setup issues.
- Combine metamorphic relations with reference examples, invariants, and regression tests.
- Track unverified relations and trace decisions back to their sources.

## 1. What Is a Metamorphic Relation?

Metamorphic testing evaluates one or more related executions. Testers pick a source input, apply a defined transformation to produce a follow-up input, execute the program on both inputs, and verify the relation across outputs.

Notation:

- \(x\): source input.
- \(T(x)\): input after applying transformation T.
- \(F(x)\): system output for input x.
- \(F(T(x))\): output when executed with transformed input.
- \(P(x,T(x))\): preconditions making the transformation meaningful.
- \(R(F(x),F(T(x)))\): expected relation between the two outputs.

A metamorphic relation can be written as:

\[
P(x,T(x)) \Rightarrow R(F(x),F(T(x)))
\]

This relation does not necessarily demand equal outputs. Outputs may differ by a concrete rule, such as gaining one element, preserving a sum, scaling proportionally, or preserving business semantics.

### 1.1. Simple Examples

For a string normalization function, if the contract specifies normalization maps strings to a unique canonical form, the relation may be:

\[
N(N(x)) = N(x)
\]

This is idempotence: normalizing once or multiple times yields the same result. This holds only if the contract genuinely defines N that way and no call-dependent factors intervene.

For an ascending sort function, considering only the value sequence:

\[
sort(permutation(x)) = sort(x)
\]

Permuting input does not alter the sorted value sequence. This condition must be refined if the contract requires stable sorting of equal-key items or outputs expose original-position metadata.

### 1.2. Metamorphic Relations Differ from Direct Expected Outputs

A direct oracle states: "For this input, the result must be 42." A metamorphic oracle states: "When increasing input via this transformation, the new output must exceed the old output per this verified rule."

Metamorphic relations verify consistency across executions without needing complete ground-truth outputs per run. Even so, they do not prove the initial output is correct by themselves. A program returning a constant value every time can satisfy many weak invariance relations.

Therefore, metamorphic relations typically combine with:

- Selected reference examples with verified outputs.
- Direct domain invariants.
- Output structure or range validations.
- An independent reference model if feasible to build.

## 2. Expected Relations vs. Unverified Assumptions

The core differentiator is **evidence basis**. Expected relations originate from contracts, business rules, standards, mathematical laws, or verified invariants. Unverified assumptions arise from intuition, limited experience, observing a handful of samples, or how the current system happens to behave.

| Criterion | Grounded Expected Relation | Unverified Assumption |
|---|---|---|
| Source | Specs, policies, contracts, verified rules | Intuition, habit, or guesswork |
| Applicability domain | Clear conditions and exceptions | Often stated broadly for all inputs |
| Outcome when violated | Investigated as product bug or spec error | Insufficient grounds to declare product defective |
| Status | Verified and traced | Needs confirmation or further testing |
| Role in tests | Valid as an oracle | Exploratory hypothesis only |

### 2.1. Evidence Sources That Verify a Relation

A relation can be accepted when backed by one or more valid sources:

- Approved functional requirements or acceptance criteria.
- Business rules confirmed by business owners.
- API contracts, schemas, or protocol specs.
- Technical standards adopted by the project.
- Mathematical laws true within the stated domain.
- Designed and confirmed data or state invariants.
- Library or platform documentation the product commits to follow.
- Reference examples independently confirmed by business or domain experts.

Observing a behavior repeatedly does not automatically turn it into a rule. It might merely reflect test data, current configuration, or coincidental behavior of the active build.

### 2.2. Tracking Relation Status Explicitly

Manage every relation across three statuses:

| Status | Meaning | Usage |
|---|---|---|
| Verified | Backed by clear source and applicability domain | Use as test oracle |
| Tentative assumption | Plausible rationale yet unconfirmed | Use for exploration; do not assert PASS/FAIL |
| Refuted | Evidence or spec proves the relation false | Do not use as oracle; document lessons and update model |

If a relation holds only under certain conditions, split it into separate domain-scoped relations instead of marking it generally "true".

### 2.3. Never Use Current Behavior as Sole Proof

Suppose the current product returns identical results when swapping two records. That does not prove order carries no meaning. Test data might simply lack ties, pagination, or multi-source merges.

Verify rules against contracts and inspect conditions that could alter the relation. When unclear, log a confirmation question for the product owner.

## 3. Structure of a Verifiable Metamorphic Relation

A relation must be detailed enough for others to understand and reproduce.

| Component | Question to Answer |
|---|---|
| Objective | Which feature or rule is being verified? |
| Source input | What is the initial data and its domain? |
| Transformation | How is the input modified? |
| Preconditions | What conditions must hold beforehand? |
| Observed output | Which fields, states, or data must be captured from the system? |
| Expected relation | Must outputs match, increase/decrease, contain one another, or relate how? |
| Grounding source | Which requirement or rule confirms the relation? |
| Exceptions | When does the relation cease to apply? |
| Evidence | Which logs, API traces, data, snapshots, or correlation IDs are stored? |

Sample template:

~~~text
MR-ID: MR-SORT-01
Objective: Verify ascending sort
Source input: Integer list x
Transformation: Permute element order to form T(x)
Preconditions: Evaluate element values only; do not check stable order for tied keys
Outputs: F(x), F(T(x))
Relation: Both outputs share the identical sorted sequence of values
Source: Ascending sort and element-preservation contract
Status: Verified
~~~

Statements like "change data and output stays right" are insufficient. Specify which data changes, which outputs are compared, and what "right" means per rule.

## 4. Common Metamorphic Relation Forms

Not every relation is invariance. Pick the relation form matching verified feature semantics.

### 4.1. Invariance Relation

An input transformation leaves part or all of the output unchanged.

Examples:

- Permuting an input list preserves value-sorted output.
- Changing element order in a set preserves union results.
- Expressing the same timestamp in another timezone preserves stored instant, if the API tracks absolute instants.

Conditions must specify which output portion is expected to stay invariant. Do not extrapolate "one part stays unchanged" to "entire output stays identical".

### 4.2. Equivalence Relation

Two inputs with differing representations that are equivalent per contract must produce equivalent outputs under a defined criterion.

Examples:

- Two date-time strings denoting the same UTC instant must resolve to the same instant in an instant-storing API.
- Two identifier spellings differing only in letter case are equivalent if contract mandates case-insensitive matching.
- Two Unicode strings in different normal forms are equivalent if the product commits to Unicode normalization before comparison.

Never assume inputs that "look alike" are equivalent. Contracts must specify normalization rules, precision, and locale handling.

### 4.3. Monotonicity Relation

When input shifts in one direction, output must shift in the defined direction or not move against it.

For instance, with fixed base price and policy, increasing discount rate must not raise the payable amount. This relation requires clear conditions:

- Non-negative base price.
- Discount rate within supported bounds.
- Flat fees, taxes, and stacking rules held constant.
- Rounding rules defined.
- No threshold promotions shifting simultaneously.

If a free-shipping threshold exists, increasing quantity might suddenly drop shipping fees. Monotonicity can still hold, yet the exact compared metric must be specified.

### 4.4. Inverse or Round-Trip Relation

An encoding and decoding pair can obey:

\[
decode(encode(x)) = x
\]

This holds only when encoding is lossless, inputs lie in the supported domain, and no intentional normalization alters initial representation.

With lossy compression or rounding format conversions, exact restoration cannot be required. Specify allowable error or preserved subset.

### 4.5. Idempotence Relation

An operation is idempotent when repeated execution leaves results unchanged after the first run:

\[
F(F(x)) = F(x)
\]

Examples:

- Normalizing an object to canonical form.
- Setting account status to "locked" if contract permits retries without new side effects.
- Resending a payment request with the same idempotency key if contract guarantees deduplicated replay.

Do not assume every PUT, POST, save, or retry is idempotent. Verify contracts, identifier keys, expiration windows, and side effects.

### 4.6. Inclusion or Subset Relation

A transformation can narrow or expand a result set according to rules.

For example, in queries with set semantics, adding an AND filter condition turns matching records into a subset of prior results.

This relation requires identical data snapshots, permissions, and filter semantics. With pagination, ranking, or caps, compare full result sets or clearly scoped quantities.

### 4.7. Additivity or Decomposition Relation

An operation on combined data can relate to operations on individual parts.

For instance, total quantity across two disjoint groups equals the sum of both groups when aggregation is additive over the same snapshot.

This does not hold automatically for:

- Averages without weighting by element counts.
- Distinct counts when groups overlap.
- Percentiles or medians.
- Monetary totals rounded per line vs. rounded after summing.

Verify operators and rounding rules before using decomposition relations.

## 5. Examples of Verified Relations vs. Unverified Assumptions

The examples below illustrate how to assess relations. Actual project status must rest on real contracts.

| Claim | Initial Assessment | What Needs Verification |
|---|---|---|
| Permuting input leaves value-based sort unchanged | Potentially valid relation | Sort contract, tie handling, stability |
| Adding an AND filter always returns fewer results | Overly strong assumption | Can be equal or fewer; pin snapshot and compare full sets |
| Raising discount % always lowers payable price | Missing conditions | Taxes, fees, thresholds, rounding, stacking |
| Same instant in two timezones stores same instant | Potentially valid | Whether API takes instant vs. local date-time; DST rules |
| Resending same request never creates extra side effects | Unverified | Idempotency key, retention TTL, endpoint scope |
| Normalizing twice matches normalizing once | Valid only if contracted | Normalization algorithm and input domain |
| Adding unrelated record leaves search unchanged | Often an assumption | Ranking, pagination, total counts, caching, relevance |

### 5.1. "Equal" Must Specify Where Equality Applies

Two outputs may be:

- Identical across entire structure.
- Equal as element sets while differing in order.
- Equal in business values while differing in metadata.
- Equal after normalization.
- Sharing final state while differing in event history.

If tests only need to compare counts or value sets, encode that exact criterion. Comparing full JSON may be too strict; checking only HTTP status may be too weak.

### 5.2. A Relation May Hold Only in One Domain

A relation can hold for integers yet break on floats due to precision error. It can hold for UTC instants yet break on local calendar dates. It can hold on unique lists yet break when duplicates appear.

Document applicability domain and exceptions instead of asserting absolute rules.

## 6. Detailed Example: Sorting and Permutation

Suppose a contract requires sorting integer lists ascending while preserving element multiplicities.

### 6.1. Expected Relation

For list x and permutation T(x):

\[
sort(T(x)) = sort(x)
\]

Here, outputs are compared as value sequences. Grounding source is the contract: result is an ascending list containing exact input elements.

### 6.2. Preconditions and Exceptions

- Elements fall within supported integer bounds.
- Transformation reorders inputs only, neither adding nor dropping items.
- Outputs compare by value and multiplicity.
- Do not assert relative ordering of equal-key objects unless stable sorting is contracted.

If inputs are objects with keys and metadata, clarify whether the relation preserves entire objects or sort keys only.

### 6.3. Test Case

| Step | Action | Expectation |
|---|---|---|
| 1 | Generate integer list x | x within supported bounds |
| 2 | Generate permutation T(x) | T(x) holds exact elements of x |
| 3 | Run sort(x) | Receive output y |
| 4 | Run sort(T(x)) | Receive output y2 |
| 5 | Compare y and y2 | Identical ascending value sequence |
| 6 | Check each output | Non-decreasing and preserves input multiset |

Independently checking each output catches cases where both runs emit the same wrong result.

### 6.4. Common Mistaken Assumption

"Both outputs must be byte-for-byte identical" can be overly strict if outputs include timestamps, uncontracted unstable tie ordering, or freshly generated IDs. Compare only contract-covered data.

## 7. Detailed Example: Monotonicity in Pricing

Suppose pricing applies discount rate d to base price p. Business owner confirms:

- p is non-negative.
- d lies between 0 and 1.
- No other fees or promotions change between runs.
- Tax follows identical rules and application order.
- Results round under identical policy.

Within this domain, raising d must not increase total payable amount.

### 7.1. Relation

For \(d_1 \le d_2\):

\[
payable(p,d_2) \le payable(p,d_1)
\]

This is an inequality, not demanding strict decrease. Two distinct rates can yield identical rounded prices.

### 7.2. Factors Held Constant

- Base price and currency.
- Customer and eligibility.
- Flat fees, taxes, shipping, and configuration.
- Policy effective timestamp.
- Rounding rules.

Changing any of these between executions invalidates isolating discount rate impact.

### 7.3. Unverified Assumption

"Higher discount rate always reduces total payable" can fail when:

- Higher discount disqualifies free shipping.
- Tax base changes.
- Maximum discount caps or category limits trigger.
- Promo codes do not stack.
- Threshold pricing brackets apply.

Confirm policies and domains before asserting monotonicity.

## 8. Detailed Example: Time and Timezones

Two date-time strings can denote the same instant across different timezones. If an API accepts absolute instants and stores them as instants, changing timezone notation should not alter the stored instant.

Example:

- 12:00 UTC.
- 19:00 UTC+7 on the same date.

Both designate the exact same point in time when offset and date are accurate.

### 8.1. Checkable Relation

If the contract states the API takes offset timestamps:

- Send both representations of the same instant.
- Read stored instant back.
- Compare instants normalized to UTC.
- Expect both values to designate the identical instant.

### 8.2. Do Not Extrapolate to Local Dates

A "due within calendar day" rule may depend on the local timezone of a course or learner. Two timestamps sharing an instant can map to different local calendar dates.

Factors to confirm:

- Is due date an absolute instant or local date-time?
- Does timezone come from course, user, or system config?
- How are DST transitions handled?
- What is timestamp precision?
- What happens when offset is omitted?

Until clarified, time relations remain hypotheses for confirmation rather than oracles.

## 9. Example Assumption to Refute: Adding Irrelevant Records in Search

A tester might assume adding an unrelated record leaves search results unchanged. That does not always hold.

Outputs can shift due to:

- Ranking algorithms with corpus-relative scoring (e.g., IDF).
- Results truncated by pagination.
- Total counts or facet counts changing.
- New records impacting caching or indexing.
- "Irrelevant" in one field yet matching another indexed field.
- Data mutating concurrently between queries.

### 9.1. Turning the Assumption into a Verifiable Relation

1. Define "irrelevant" rigorously.
2. Specify which output portion stays invariant: ID set, ordering, total count, or current page.
3. Freeze data snapshot and ranking config.
4. Add a record meeting contract irrelevance criteria.
5. Re-run the query.
6. Check only the output portion guaranteed invariant.
7. Confirm the relation with the feature owner if the contract is ambiguous.

If the contract commits only that irrelevant records never appear in filtered matches, do not demand unchanged ranking order or page boundaries.

## 10. Distinguishing Verified Relations from Assumptions in Practice

A relation-review workflow can follow these steps:

1. State the initial claim in one concrete sentence.
2. Specify inputs and transformation.
3. Specify the exact output portion to compare.
4. Record preconditions and exceptions.
5. Locate an independent confirmation source.
6. Search for counterexamples capable of breaking the relation.
7. Ask business owners or experts where ambiguity remains.
8. Assign status: verified, tentative assumption, or refuted.
9. Use only verified relations as PASS/FAIL oracles.
10. Record evidence and source versions.

### 10.1. Questions to Uncover Hidden Assumptions

- Did anything else change between the two runs?
- Does the transformation preserve all preconditions?
- Does the relation hold at boundary values?
- Does any state alter the relation?
- Is output stochastic or time-dependent?
- Are caching, pagination, ranking, or async processing involved?
- Does the relation hold for the full output or just a subset?
- Could a buggy implementation still satisfy the relation?
- Which source confirms the exceptions?

### 10.2. Using Counterexamples

Before approving a relation, try breaking it:

| Proposed Relation | Counterexamples to Probe |
|---|---|
| Reordering input keeps output unchanged | Duplicates, tie-breakers, priority rules |
| Increasing input keeps output non-decreasing | Thresholds, caps, rounding, overflow |
| Repeating operation keeps state unchanged | Side effects, timestamps, audits, transaction fees |
| Adding filter narrows results | OR logic, pagination, ranking, differing snapshots |
| Changing timezone keeps output unchanged | Local dates, DST, missing offsets |
| Encoding then decoding restores input | Normalization, lossy compression, precision |

If a valid counterexample emerges, narrow or refute the relation. Never dismiss a counterexample simply because it differs from common test data.

## 11. Designing Generators and Transformations

Generators produce source inputs; transformations produce related follow-up inputs. Both must obey the relation's applicability domain.

### 11.1. Generators for Source Inputs

Generators should include:

- Typical values.
- Boundary values.
- Empty or minimal data when permitted by contract.
- Duplicate data.
- Large or nested data.
- Varied business states.
- Historical defect-exposing cases.

If generators produce only trivial data, relations can pass purely because error-exposing conditions never arise.

### 11.2. Transformations Must Be Controlled

Transformations must:

- Perform the exact specified change.
- Not accidentally mutate factors that must stay fixed.
- Keep inputs inside the valid domain when required by the relation.
- Be reproducible and loggable.
- Not rely on implicit environment state.

For example, when testing permutation invariance, verify the transformation alters only order without dropping elements or creating duplicates.

### 11.3. Shrinking Coupled Input Pairs

When a relation fails, shrink both source input and transformation together so they remain properly coupled.

For example, if a permutation exposes a sort bug:

- Shrink the source list.
- Maintain a valid permutation of the shrunk list.
- Preserve exact element multiplicities.
- Verify the relation still fails after shrinking.

Shrinking both inputs independently can break the transformation link, rendering the counterexample invalid for proving an MR violation.

## 12. Nondeterminism and Stateful Systems

Not every system returns identical output for identical input. Outputs may depend on time, randomness, mutating data, event ordering, or external state.

### 12.1. Nondeterministic Systems

For randomized algorithms, two runs on identical inputs may not match. Instead, relations can check distributions, bounds, or statistical properties.

Examples:

- Failure rate over N samples stays below a defined threshold.
- Random outputs stay inside the valid domain.
- Input transformations shift distributions per specified rules.

Statistical tests require defined sample sizes, confidence levels, acceptance thresholds, and seed controls. Never declare probabilistic relations broken from a handful of runs.

### 12.2. Stateful Systems

When running two inputs sequentially on the same system, the second run can be influenced by the first. For meaningful comparisons:

- Use two equivalent environments or snapshots.
- Reset state between runs if the relation requires identical initial state.
- Record timestamps, configuration, and dependent data.
- Use separate correlation IDs while holding relevant conditions equal.
- Verify side effects from the first run do not skew comparison.

If post-run state itself participates in the relation, model the operation sequence rather than resetting.

### 12.3. Eventual Consistency

With async processing, two calls may observe different intermediate states even though final states obey the same rule. Clarify whether the relation applies to:

- Immediate synchronous response.
- State after background processing finishes.
- Emitted events.
- Read state from eventually consistent replicas.

Do not compare results captured at different synchronization stages and claim a relation violation if the contract does not promise synchronous consistency.

## 13. Analyzing Metamorphic Test Failures

A failed relation does not automatically mean the product has a bug. At least four root-cause categories exist:

1. Product violated a verified relation.
2. Relation was wrongly written or unverified.
3. Transformation violated preconditions.
4. Environments or states between runs were not equivalent.

### 13.1. Investigation Process

1. Save source input, transformed input, and seeds.
2. Verify the transformation executed as defined.
3. Verify both inputs satisfy preconditions.
4. Verify data, configuration, and snapshot parity across runs.
5. Compare only the output projection covered by the relation.
6. Cross-check the confirmation source for the relation.
7. Reproduce using a minimal example or deterministic test.
8. Conclude product bug, relation bug, data issue, or environment issue.
9. Update relation status and regression suite.

### 13.2. Never Tweak the Oracle Just to Turn Tests Green

When a test fails, do not immediately relax the relation to ignore discrepancies. First determine:

- Is the relation grounded?
- Was an exception missed?
- Did inputs belong to the applicability domain?
- Does the discrepancy carry business impact?

If the specification confirms the relation and the product breaks it, log a defect. If the relation was wrong, fix or retire it with rationale. If specs are ambiguous, escalate as a decision question.

## 14. End-to-End Example: Metamorphic Relations for Learning Submissions

Suppose an online learning platform stores learner assignment submissions, supports replacing submissions before deadlines, and displays submission history.

Proposed relations might include:

| ID | Proposed Relation | Initial Status | Required Evidence |
|---|---|---|---|
| MR-SUB-01 | Reading back a submission after saving returns exact saved content | Confirmed saved record | Durable storage contract |
| MR-SUB-02 | Changing display filename does not alter file content | Display name plays no part in content processing | Metadata and storage rules |
| MR-SUB-03 | Resubmitting with same idempotency key creates no extra submission | Same learner, assignment, active key | Idempotency contract |
| MR-SUB-04 | Switching display timezone does not change submission instant | API stores absolute instants | Time contract |
| MR-SUB-05 | Replacing a submission always deletes the previous version | Unverified | History and versioning policy |

MR-SUB-05 is an assumption—do not use it as an oracle until confirmed. The product might retain version history instead of deleting prior submissions.

### 14.1. Detailed Test for MR-SUB-01

**Verified Preconditions**

- API returns saved success only after content is durably persisted.
- Submission ID uniquely identifies the record.
- Re-downloading content returns persisted bytes per contract.

**Execution**

1. Create test file content with a known hash.
2. Submit file and wait for save success status.
3. Fetch submission record via returned ID.
4. Download stored file content.
5. Compute hash of downloaded content.

**Expected Relation**

- Downloaded content hash equals submitted content hash.
- Metadata matches contract fields.
- No duplicate submission records exist outside policy.

**Evidence**

- Submission API response.
- Submission ID.
- Save status.
- Input and output hashes.
- History record or event log if present.

### 14.2. Handling Assumptions About Submission Replacement

Before writing MR-SUB-05, ask:

- Does replacement overwrite old content or create a new version?
- Can instructors inspect prior history?
- Does submission timestamp keep initial time or update to replacement time?
- Does policy differ after the due date?
- Do notification side effects re-fire?

Once answered, create separate relations for history, versioning, timestamps, and notifications. Never bundle them into an unverified claim that "old submissions vanish".

## 15. Managing Relations and Traceability

A metamorphic relation registry shows the team which rule each test protects and why that relation is trusted.

| Field | Content |
|---|---|
| MR-ID | Unique relation identifier |
| Name | Short description |
| Feature | Product scope |
| Transformation | How related inputs are generated |
| Preconditions | Applicability domain and conditions |
| Output relation | Condition that must hold across runs |
| Source | Requirement, standard, invariant, or decision |
| Verification status | Verified, tentative assumption, or refuted |
| Test cases | Tests exercising the relation |
| Evidence | Results, seeds, logs, and snapshots |
| Owner | Person or team confirming the rule |
| Version | Source version and review timestamp |

When requirements change, review dependent relations. A previously valid relation can break when policies, domains, or formulas change.

## 16. Common Pitfalls

| Pitfall | Consequence | Improvement |
|---|---|---|
| Treating intuition as a rule | False failures or accepting bugs | Find verification sources and track status |
| Assuming all transformations preserve output | Ignores valid effects of order, time, or state | Specify exact output projection to relate |
| Omitting preconditions | Applies MR outside valid domain | Document conditions and exclusions |
| Comparing full output when only part stays invariant | Overly brittle tests and false failures | Compare contract-relevant fields or semantics |
| Comparing too little | Data corruption or side effects slip past | Add direct invariants |
| Relying on unpinned snapshots | Two runs query differing underlying data | Isolate or pin snapshots |
| Ignoring pagination and ranking | Subset relations misapplied | Define set and ordering semantics |
| Assuming retries are always idempotent | Creates duplicate side effects | Verify contract and idempotency key scope |
| Shrinking two inputs independently | Counterexample stops being a coupled pair | Shrink source and transformation together |
| Tweaking relation after red test without investigating | Masks product bugs | Re-verify preconditions, sources, and outputs first |
| Not tracking verification status | Assumptions quietly become permanent oracles | Maintain registry and owners |

## 17. Metamorphic Relation Review Checklist

- [ ] Relation has a clear ID and objective.
- [ ] Source input and transformation are specified precisely.
- [ ] Preconditions and applicability domain are documented.
- [ ] Compared output projection is clearly defined.
- [ ] Expected relation has an independent grounding source.
- [ ] Exceptions and invalidating conditions are examined.
- [ ] Unverified assumptions are excluded from PASS/FAIL oracles.
- [ ] Counterexamples capable of breaking the relation were probed.
- [ ] Data, snapshots, time, and configs are controlled across runs.
- [ ] Generators emit boundaries and high-risk cases.
- [ ] Shrinkers preserve coupling between source and transformed inputs.
- [ ] Oracle checks the relation plus standalone invariants where needed.
- [ ] Failures are reproducible via seeds, data, and versions.
- [ ] Relation traces to requirements, policies, or invariants.
- [ ] Relations are re-reviewed when sources or data domains change.

## Conclusion

Metamorphic testing verifies relationships across executions when direct single-input outputs are difficult to determine. Yet a relation serves as a valid oracle only when verified within a concrete applicability domain. Document inputs, transformations, preconditions, compared output projections, and grounding sources; probe for counterexamples before accepting. Unclear claims must stay tagged as exploratory assumptions—never used to condemn a product. When relations are grounded, data is controlled, and evidence is preserved, metamorphic testing scales test coverage while keeping expectations sound.

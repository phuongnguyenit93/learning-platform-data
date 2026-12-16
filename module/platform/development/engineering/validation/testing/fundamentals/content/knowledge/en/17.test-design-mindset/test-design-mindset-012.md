# Identifying Untested Combinations

A class registration feature can be tested individually with a learner account, individually on a desktop browser, individually on a stable network, and individually when the class has open seats. Each test passes. Yet what happens when a learner on a mobile phone over an unstable network tries to register right when only one seat remains? What happens when an instructor opens the roster while their assignment permission was just revoked? A defect can surface only when multiple factors act together, even when every factor passed individually.

That is the challenge of **factor interactions**. A test suite can cover many single values yet miss crucial combinations across roles, data states, devices, configurations, timing, networks, and dependencies. Test designers must spot untested combinations, determine which combinations matter, and select a strong test set balanced by risk and cost.

This lesson belongs to the **Test Design Mindset** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds foundations from distinguishing error, defect, and failure through verification, validation, test levels, and test types; learners design test cases, prepare data and environments, choose manual or automated testing, log defects, and assess risk-based coverage. This lesson focuses on modeling factors, spotting combinatorial gaps, applying pairwise and t-way testing, handling constraints, adding high-risk combinations, and substantiating tested scope.

## Learning Objectives

After this lesson, you can:

1. Explain why testing each factor in isolation is insufficient to uncover interaction defects.
2. Identify factors, values/levels, states, conditions, and valid constraints for a feature.
3. Estimate combinatorial explosion when multiple factors take multiple values.
4. Distinguish exhaustive testing, one-factor-at-a-time, pairwise, and t-way combinatorial testing.
5. Read test matrices to spot missing pairs, triples, or high-risk combinations.
6. Build constraint-aware pairwise sets and apply mixed-strength testing for high-risk areas.
7. Combine static combinations with state, action ordering, concurrency, and timing.
8. Evaluate combination coverage by count and risk weight while documenting limitations.
9. Prepare fixtures, environments, seeds, and evidence to reproduce failing combinations.

## 1. Why Must We Test Combinations?

### 1.1. Testing One Factor at a Time Misses Interaction Defects

Suppose the test team already verified:

- Learner registers on desktop: PASS.
- Learner registers on mobile: PASS.
- Stable network: PASS.
- Unstable network: PASS.
- Class with many seats: PASS.
- Class with one seat left: PASS.

Those isolated passes do not prove every combination works. When mobile retries a request after a timeout just as another learner grabs the last seat, defects can surface in idempotency or capacity synchronization. Interaction across device, network, concurrency, and class state creates an unexecuted execution path.

Defects often appear only when:

- A specific role invokes a feature in a specific data state.
- A browser pairs with a specific locale or accessibility configuration.
- A feature flag is enabled while a dependency runs an older version.
- A retry happens right after transaction commit when the response drops.
- A permission is revoked while an old session remains active.
- Multiple requests update a resource at a capacity boundary.
- Unicode data, timezones, or number formats combine with a specific locale.

### 1.2. Example: Individual Dimensions PASS Yet the Combination FAILS

A system supports two client types and two network states:

| Client | Network | Known outcome |
| --- | --- | --- |
| Desktop | Stable | PASS |
| Desktop | Unstable | PASS |
| Mobile | Stable | PASS |
| Mobile | Unstable | Untested |

If the suite tests only the first three rows, every individual value appeared: Desktop, Mobile, stable, and unstable. Yet the Mobile + unstable pair is missing. Defects may occur only when the mobile app retries uploads differently from desktop.

This example is tiny, yet with more factors combinations explode rapidly. Testers need a systematic way to spot gaps rather than relying on memory.

### 1.3. Interactions Can Cause Defects

Interaction defects can live in:

- **Conditions:** a branch triggers only when two conditions both hold true.
- **States:** an action valid in state A fails in state B.
- **Data:** two individually valid fields violate a rule when paired.
- **Configuration:** a feature flag or dependency version alters processing.
- **Timing:** two events arrive in a particular order or interval.
- **Authorization:** valid role lacking rights on a specific object/tenant.
- **Environment:** browser, network, timezone, or locale shifts behavior.

A strong test suite needs a structured way to uncover and manage meaningful interactions.

## 2. Modeling Factors and Values

Before building combinations, identify which dimensions can influence behavior.

### 2.1. What Is a Factor?

A **factor** is an input element or condition capable of changing test outcomes. Each factor has a set of values or levels.

Example for an assignment submission flow:

| Factor | Values / levels |
| --- | --- |
| Role | Learner, instructor |
| Device | Desktop, mobile |
| Network | Stable, high latency |
| Class state | OPEN, CLOSED |
| File size | Small, near limit, over limit |
| File format | PDF, DOCX |
| Session | Active, expired |
| Feature flag | On, off |

Factors can be user attributes, data, configurations, environments, states, versions, or dependency behaviors. Look beyond form inputs alone.

### 2.2. Choosing Meaningful Factors

Include a factor in the model when there is sound reason it affects behavior or risk:

- Stated in requirements or contracts.
- Has dedicated branching in code.
- Has defect or incident history.
- Alters permissions, data, or environment behavior.
- Likely interacts with other factors.
- Changes frequently or sits inside release scope.

Do not dump every attribute into one matrix. Irrelevant factors bloat combination counts and yield low-value tests. Documenting why factors were included or excluded helps reviewers evaluate scope.

### 2.3. Distinguishing Factor, Value, and Test Data

- **Factor:** category of condition, e.g., session state.
- **Value/level:** state of the factor, e.g., ACTIVE or EXPIRED.
- **Test data:** concrete data to execute it, e.g., session fixture S-TEST-07 configured as expired.

One value may be represented by multiple datasets. For instance, level "file near limit" might use a file at exact limit, one byte below, and one byte above. When boundaries matter, represent those points as separate levels or supplemental tests.

### 2.4. Partitioning Values Before Combining

Do not grab random values and cross-multiply them. Apply black-box techniques first to reduce and select representative levels:

- Equivalence partitioning: group values handled similarly.
- Boundary value analysis: keep values just below, at, and just above borders.
- State transitions: select meaningful states and transitions.
- Decision tables: identify conditions governing actions.
- Risk analysis: retain special high-impact values.

For instance, factor "file size" does not need millions of values. Three levels suffice: valid small, exact limit, over limit. If 0-byte files behave differently from small files, add an empty level.

### 2.5. Identifying Constraints Between Factors

Not every combination is possible or meaningful:

- Learner role can submit assignments; instructor role can grade them.
- An EXPIRED session cannot simultaneously be an ACTIVE session at the same instant.
- A browser version exists only on certain operating systems.
- A feature flag is enabled only for pilot tenants.
- Oversized files may be rejected before reaching storage steps.

Such conditions are **constraints**. Document forbidden, non-applicable, and unknown combinations clearly. Otherwise, test generators create nonsensical cases or teams accidentally drop valid combinations.

## 3. Combinatorial Explosion

### 3.1. Exhaustive Testing

Given $n$ factors with level counts $v_1, v_2, \ldots, v_n$, full combinations equal:

\[
N = \prod_{i=1}^{n} v_i
\]

Example:

| Factor | Levels |
| --- | ---: |
| Role | 3 |
| Browser | 4 |
| Network | 2 |
| Locale | 3 |
| Session state | 2 |
| Feature flag | 2 |
| **Total combinations** | **288** |

Just six factors yield 288 combinations. Adding versions, timezones, file types, concurrency, and data states multiplies counts into thousands or millions.

Exhaustive testing is useful when the space is small, conditions enumerate cleanly, and risk warrants checking everything. On larger systems, running every combination on every build is usually infeasible.

### 3.2. One-Factor-at-a-Time (OFAT)

OFAT varies one factor while holding others constant. It helps isolate single-factor effects, yet misses multi-factor interactions.

For instance, baseline is learner + desktop + stable network. Subsequent cases flip role, device, or network one by one. Without trying mobile + unstable network together, their interaction defect remains untested.

OFAT is not useless; it isolates variables and reveals main effects. Never treat it as sufficient proof against interaction risks.

### 3.3. Pairwise Testing

**Pairwise testing** picks a test set so that for every pair of factors, every valid pair of their values appears at least once in the test set.

Example with three binary factors:

- Role: Learner, Instructor.
- Device: Desktop, Mobile.
- Network: Stable, Unstable.

Exhaustive testing requires $2 \times 2 \times 2 = 8$ combinations. A pairwise set uses four cases:

| Test | Role | Device | Network |
| --- | --- | --- | --- |
| C1 | Learner | Desktop | Stable |
| C2 | Learner | Mobile | Unstable |
| C3 | Instructor | Desktop | Unstable |
| C4 | Instructor | Mobile | Stable |

Coverage check:

- Role × Device: all four pairs appear.
- Role × Network: all four pairs appear.
- Device × Network: all four pairs appear.

Four cases cover every value pair across three binary factors, whereas exhaustive needs eight. However, pairwise does not cover every three-factor combination. If a defect occurs only when Instructor + Mobile + Unstable happen together, this set may miss it.

### 3.4. T-Way Combinatorial Testing

Pairwise is the $t = 2$ case. **t-way testing** requires every valid value combination of every group of $t$ factors to appear at least once.

- 2-way: all value pairs across every pair of factors.
- 3-way: all valid value triples across every triple of factors.
- 4-way: all valid value quadruples across every group of four factors.

Raising $t$ increases test counts. Choosing $t$ depends on risk, defect history, system structure, and cost. No single $t$ fits every feature.

### 3.5. Covering Arrays and Combinatorial Generators

A **covering array** represents a test set guaranteeing $t$-way interaction coverage for given level counts and constraints. Combinatorial generators produce compact sets far smaller than exhaustive suites.

Tools reduce manual work, yet outputs still need review:

- Do factors and levels match the test basis?
- Are constraints complete and accurate?
- Are high-risk combinations added explicitly?
- Is test data executable in real environments?
- Did wrong tool config drop valid combinations?

Never treat a tool-generated table as a finished test suite without verifying the model and expected outcomes.

## 4. Spotting Gaps in Existing Matrices

### 4.1. Build a Factor Inventory

First, list factors, levels, sources, and owners:

| Factor | Levels | Source | Why it could matter |
| --- | --- | --- | --- |
| Role | Learner, Instructor, Admin | Access policy | Different permissions and actions |
| Browser | Browser A, Browser B | Product support | Different API/file handling |
| Network | Stable, unstable | NFR | Retries and timeouts |
| Class state | OPEN, FULL, CLOSED | Business rule | Different registration results |
| Session | ACTIVE, EXPIRED | Auth policy | Authorization to execute requests |

### 4.2. Record Existing Coverage

You cannot spot gaps without knowing what your current suite actually tried. For each test run, log real factor values—not just test names.

| Test ID | Role | Browser | Network | Class state | Session |
| --- | --- | --- | --- | --- | --- |
| T01 | Learner | Browser A | Stable | OPEN | ACTIVE |
| T02 | Learner | Browser B | Stable | OPEN | ACTIVE |
| T03 | Instructor | Browser A | Unstable | OPEN | ACTIVE |
| T04 | Learner | Browser A | Stable | FULL | ACTIVE |
| T05 | Admin | Browser B | Stable | CLOSED | ACTIVE |

This matrix shows what each case ran, yet does not immediately reveal which pairs are missing. Build a pair-coverage table or run a tool over test run data to check against valid pairs.

### 4.3. Create a Factor-Pair Table

For each factor pair, list valid level pairs and mark:

- Covered: executed by a test run hitting that combination.
- Missing: not yet seen.
- Invalid: impossible per constraints.
- Unknown: validity unclear, needs confirmation.
- Planned: test case written, not yet run.

Do not mark Covered merely because a test case exists on paper. Execution coverage must rest on successful runs reaching the relevant checkpoints with sound evidence.

### 4.4. Example Gaps

From T01–T05 above, gaps appear:

- Learner + Browser B ran only on stable networks.
- Learner + Browser A + FULL ran without testing expired sessions.
- Instructor + Browser A + unstable network ran only for OPEN classes.
- Admin + Browser B + CLOSED ran without confirming which actions fit that role.
- No tests pair Browser B + unstable network.
- No tests pair Session EXPIRED with FULL or CLOSED classes.

These are gap signals, not proof every missing combination must run. Check constraints, risks, and action goals before adding cases.

## 5. Risk-Based Combinatorial Design Process

A practical process:

### Step 1 — Define Objectives and Test Basis

Choose the journey, requirement, API, component, or risk to test. Record document versions and relevant builds.

### Step 2 — Identify Factors and Levels

List elements that can change outcomes: role, state, data class, browser, device, network, locale, timezone, feature flag, dependency version, concurrency, and timing.

### Step 3 — Justifiably Reduce Levels

Use equivalence partitioning, boundary values, and state models to choose representative levels. Keep risky boundaries or states separate; never merge levels processed differently.

### Step 4 — Define Constraints

List invalid, non-applicable, and dependent combinations. Verify constraints with product, architecture, or policy owners.

### Step 5 — Assess Interaction Risk

Weigh impact, likelihood, exposure, defect history, complexity, and detectability. Identify which pairs or triples deserve priority.

### Step 6 — Choose Coverage Strength

- Exhaustive for small or mandatory domains.
- Pairwise for general interactions across many factors.
- 3-way or t-way for high-risk interacting factor groups.
- Mixed-strength when only certain factors need higher $t$.
- Directed tests for incidents, boundaries, concurrency, and special scenarios.

### Step 7 — Generate and Review the Test Set

Use tools or build matrices deliberately. Review validity, executability, expected outcomes, and test data. Add tests outside covering arrays where risk analysis calls for them.

### Step 8 — Execute and Update Coverage

Tie each test run to actual factor values. Mark covered only after execution and evidence collection. Refresh gaps whenever factors, constraints, or requirements change.

~~~mermaid
flowchart TD
    A["Choose journey and risks"] --> B["List factors and levels"]
    B --> C["Identify boundaries and constraints"]
    C --> D["Assess interactions by risk"]
    D --> E["Pick exhaustive / pairwise / t-way / directed"]
    E --> F["Generate test set and review"]
    F --> G["Execute, collect evidence"]
    G --> H["Update combination coverage"]
    H --> I["Supplement missing or high-risk combos"]
~~~

## 6. Handling Constraints and Invalid Combinations

### 6.1. Classifying Combinations

When building a matrix, classify each combination:

- **Valid:** can occur and makes sense in scope.
- **Invalid:** forbidden by rules or technically impossible.
- **Not applicable:** irrelevant to the specific goal, e.g., instructor role has no learner-submission action.
- **Unknown:** insufficient info to judge; clarify before excluding from scope.

Never mark Unknown as Invalid just to shrink test counts. Every excluded combination needs a rationale and confirmed source.

### 6.2. Constraint Example

Suppose factors are Role, Action, and Resource state:

| Role | Action | Resource state | Classification |
| --- | --- | --- | --- |
| Learner | Submit | Assignment OPEN | Valid |
| Learner | Grade | Assignment SUBMITTED | Invalid per policy |
| Assigned instructor | Grade | Assignment SUBMITTED | Valid |
| Unassigned instructor | Grade | Assignment SUBMITTED | Valid negative test to verify rejection |
| Unauthenticated user | View private work | Assignment SUBMITTED | Valid negative test to verify rejection |

Notice a combination may be forbidden as an allowed action yet crucial as a negative test. For example, a learner grading an assignment is prohibited, yet that test case must still run to verify the system blocks it. Therefore distinguish "impossible to occur" from "action sendable to the system that must be rejected."

### 6.3. Multi-Factor Constraints

Some constraints appear only across three or more factors:

- Browser B on OS C lacks a required codec.
- New feature flag activates only when dependency meets a minimum version.
- A role holds rights only inside its assigned tenant.
- A file type uploads only in a specific assignment state.

If a generator supports only simple constraints, audit inputs carefully and add targeted tests. Never let tools silently drop combinations the team has not examined.

### 6.4. Time-Varying Constraints

Permissions, class states, configs, and feature flags can shift mid-test. Record snapshots or effective timestamps for factors. A combination valid at test start can turn invalid before the server commits.

For such cases, explicitly test re-checking permissions/state at execution time rather than relying solely on static combinations.

## 7. When Pairwise Is Not Enough

### 7.1. Defects Can Depend on Three or More Factors

Pairwise covers pairs without guaranteeing triples or quadruples. Example:

- Role = Instructor.
- Browser = Mobile.
- Network = Unstable.

Each pair may appear in separate tests while all three never occur together. If a defect strikes only when an instructor's mobile browser retries over an unstable network, pairwise can miss it.

### 7.2. Choosing t by Risk

Raise interaction strength for high-consequence areas:

| Risk | Interaction level potentially needed | Rationale |
| --- | --- | --- |
| Misrendered UI label on one browser | Pairwise may suffice for initial screening | Impact usually contained and easy to spot |
| Role- and tenant-based authorization | Pairwise plus directed tests | Some bugs depend on role, tenant, ownership, and state together |
| Duplicate transaction processing | 3-way or directed timing/retry/state tests | Interaction of request, commit state, and retry carries financial impact |
| Capacity oversold under concurrent registration | Dedicated concurrency tests and invariants | Depends on execution interleaving, not just static config |
| Critical feature with feature flag and dependency version | Mixed-strength or full combos in release scope | Config combinations can alter execution paths |

Do not pick higher $t$ solely because a big number sounds safer. Choose based on failure mechanisms, consequences, history, and observability.

### 7.3. Mixed-Strength Testing

**Mixed-strength testing** applies varying interaction strengths to different factor groups:

- Pairwise across routine factors.
- 3-way for role × tenant × resource state.
- 4-way or exhaustive over a small, high-risk config cluster.
- Directed tests for specific incidents or execution schedules.

This focuses cost where it counts. Document which factor groups carry which strength so readers do not assume uniform strength across the whole model.

### 7.4. Directed Combinations and Regression

When an incident reveals a failing combination, preserve it as a stable regression test. Never discard it just because a newly generated covering array omits that exact row.

Example incident:

- Role = Learner.
- Session = just expired.
- Network = slow response.
- Action = retry assignment submission.

If the defect caused the second request to process under the stale session and create a duplicate record, keep this exact combination in the suite alongside reasoned variants.

## 8. Static Combinations Do Not Replace Sequence and Timing Tests

Pairwise/t-way models factor values within a single row. They do not capture action order, inter-event gaps, thread interleaving, or state-transition sequences.

### 8.1. Distinguishing Combination from Sequence

| Type | Question | Example |
| --- | --- | --- |
| Combination | Which factors coexist? | Mobile + unstable network + 1 seat left |
| Sequence | In what order do actions occur? | Send request → server commits → response drops → retry |
| Timing | At what instant do events happen? | Retry before vs. after session expiration |
| Concurrency | How do concurrent activities interleave? | Two learners compete for the last seat |
| State transition | Along which path does state evolve? | OPEN → FULL → CLOSED |

A pairwise matrix picks test configurations, yet dedicated sequence/state/concurrency tests are still needed to verify time-dependent behavior.

### 8.2. Combining Factors with State Models

When state applies, record:

- Initial state.
- Factor values at start.
- Actions and events.
- Observable intermediate states.
- Final state and invariants.
- Wait windows or timeouts.

For example, an ACTIVE session can turn EXPIRED mid-upload. Tests must clarify whether the server checks session at start, at commit, or both per policy. Putting ACTIVE/EXPIRED into a static matrix fails to model this mid-flight transition.

### 8.3. Concurrency and Interleaving

Race conditions depend on interleaving:

1. Request A reads remaining seats.
2. Request B reads the same remaining count.
3. A writes registration.
4. B writes registration.

Tests need synchronized triggers or controlled concurrent load, followed by checking final invariants. A static pairwise row with `Network = Stable` and `Class state = One seat left` never produces concurrency by itself.

### 8.4. Time-Based Combinations

Some factors depend on time:

- Before, at, and after deadlines.
- Valid, nearly expired, and expired tokens.
- Month/year rollovers or daylight saving time.
- Scheduled jobs running while users update records.
- Caches hitting TTL expiration or invalidation.

Use controllable clocks in tests where appropriate, or set explicit timestamp fixtures. Avoid relying on uncontrolled wall-clock timing when exact reproduction matters.

## 9. Prioritizing Combinations by Risk

Not every missing combination needs testing right away. Prioritize by impact and likelihood.

### 9.1. Assessment Questions

- If this combination fails, which assets or tasks suffer?
- Do consequences touch sensitive data, money, permissions, safety, or integrity?
- Which users or systems encounter this combination?
- Does this combination occur frequently in production?
- Are there similar historical defects or incidents?
- Do recent code/config changes elevate risk?
- Do other controls mitigate impact?
- If failure happens, how detectable is it before impact hits?

### 9.2. Priority Classification

| Priority | Signals | Action |
| --- | --- | --- |
| P0/critical per project policy | Risks severe data leaks, wrong transactions, or broken critical invariants | Build directed tests and explicit pre-release gates |
| High | Many users hit it; defect history or major changes | Add pairwise/t-way and regression to release scope |
| Medium | Limited impact, workarounds exist, or low exposure | Include in periodic suites or browser/config matrices |
| Low | Minor impact and low likelihood | Sample representatively, monitor, revisit upon change |

This classification is illustrative. Projects must follow their agreed severity/priority definitions rather than inventing labels outside risk governance.

### 9.3. Prioritizing Combinations with Defect History

A combination that previously triggered an incident outweighs a random combo. Record:

- Failure-inducing conditions.
- Involved factor values.
- Defect mechanism.
- Detection method and evidence.
- Created regression test.
- Variants that could recur.

Do not save only the exact old inputs; identify which factors caused the bug vs. which happened to be present coincidentally.

### 9.4. Changes That Elevate Interaction Risk

After modifying a factor or component, inspect related interactions:

- Adding a new browser/version.
- Changing authentication/sessions.
- Enabling a feature flag.
- Upgrading a dependency or database engine.
- Updating retry policies.
- Changing schemas/event contracts.
- Deploying services to a new region.

Regression selection should expand around changed factors and their dependencies rather than rerunning tests only for the edited file.

## 10. Measuring Combination Coverage

Combination coverage indicates which factor pairs or tuples executed within the defined scope.

### 10.1. Pair Coverage

For a pair of factors A and B, list all valid level pairs. Pair coverage is:

\[
Pair\ coverage =
\frac{\text{valid level pairs tested}}
{\text{total valid level pairs in scope}}
\times 100\%
\]

The numerator must reflect evidence-backed test runs, not merely written test cases. The denominator excludes constraint-forbidden pairs, provided constraints are documented and reviewed.

### 10.2. T-Way Coverage

Similarly, t-way coverage measures the proportion of valid $t$-factor level combinations executed. For large models, reports should state:

- Value of $t$.
- Which factor groups sit in scope.
- Applied constraints.
- Build and environment.
- Covered and missing tuples.

A figure like "100% pairwise" never implies every 3-way combination or action sequence was tested.

### 10.3. Risk-Weighted Combination Coverage

Not every pair carries equal importance. Agreed risk weights can be assigned per pair or tuple:

\[
Weighted\ coverage =
\frac{\sum \text{weights of tested combinations}}
{\sum \text{weights of all valid combinations in scope}}
\times 100\%
\]

Weights require justification and ownership. Never use weighted percentages to obscure an untested mandatory combination: critical risk gates must still be verified individually.

### 10.4. Planned, Executed, and Verified

Distinguish:

- **Planned:** test case exists.
- **Executed:** test ran.
- **Observed:** actual outcome recorded.
- **Verified:** evidence suffices to evaluate the condition.
- **Passed:** actual meets expected.
- **Failed:** actual violates expected.
- **Blocked/Not run:** no conclusion yet.

A combination whose run failed during setup does not count as verified coverage. A combination that ran and FAILED counts as verified for defect discovery, yet fails product quality gates.

### 10.5. Coverage Is Not Absolute Safety Proof

Combination coverage reflects coverage within the chosen factor model. It does not prove:

- The factor inventory is complete.
- Levels represent every real-world value.
- Constraints did not accidentally exclude vital combinations.
- Expected results and oracles are correct.
- All bugs depend on at most $t$ factors.
- Sequences, timing, and concurrency are covered.

Report coverage alongside assumptions, limitations, and residual risks.

## 11. Preparing Data and Environments for Combinations

A combination has value only if it executes accurately and reproduces reliably.

### 11.1. Dedicated Fixtures per Test

- Create accounts with explicit roles and permissions.
- Set data to exact initial states.
- Namespace or tag IDs per test run.
- Avoid sharing mutable data across parallel tests unless intentionally testing concurrency.
- Verify setup before execution.
- Clean up per procedure and confirm completion.

### 11.2. Controlled Environment Configuration

Specify:

- Browser, OS, device, and versions.
- Network profile and proxies if any.
- Locale, timezone, and clock.
- Feature flags and config snapshot.
- Dependency/service versions.
- Database schema/migrations.
- Concurrency, load, and resource limits.

Never treat two environments as equivalent when they differ in factors capable of altering results.

### 11.3. Save Seeds and Factor Values

For randomized data or generated combinations, save:

- Seed or generator inputs.
- Factor values for each row.
- Constraint version.
- Generator tool version.
- Test data IDs.
- Build and environment.

When a defect surfaces, you must reproduce the exact failing combination. Recording only a test case name without actual factor values often blocks investigation.

### 11.4. Protect Sensitive Data

When factors involve roles, tenants, or permissions, use synthetic accounts and data inside authorized environments. Never probe real user resources or use real credentials to fill missing combinations. Redact tokens, cookies, passwords, and private content from evidence.

## 12. Automating Combination Generation and Checking

### 12.1. When to Use Tools

Combinatorial testing tools help when:

- Many factors and levels exist.
- Constraints are clear enough to model.
- Pairwise/t-way sets must regenerate repeatedly.
- Coverage must be compared across model versions.
- Missing pairs/tuples must be detected across test runs.

For a handful of factors, a manual matrix suffices. For large or evolving models, tools prevent counting mistakes.

### 12.2. Tool Workflow

1. Declare factors and levels.
2. Declare constraints.
3. Choose strength and scope.
4. Generate test rows.
5. Review rows for validity and executability.
6. Map rows to test data/procedures.
7. Execute tests and capture actuals.
8. Feed execution results back to update coverage.
9. Diff against updated models when factors or constraints change.

### 12.3. Pseudocode to Spot Missing Pairs

~~~python
factors = {
    "role": ["student", "instructor"],
    "device": ["desktop", "mobile"],
    "network": ["stable", "unstable"],
}

executed_rows = [
    {"role": "student", "device": "desktop", "network": "stable"},
    {"role": "student", "device": "mobile", "network": "unstable"},
    {"role": "instructor", "device": "desktop", "network": "unstable"},
]

for each pair_of_factors in all_factor_pairs(factors):
    valid_pairs = enumerate_valid_value_pairs(pair_of_factors)
    covered_pairs = values_seen_in(executed_rows, pair_of_factors)
    missing_pairs = valid_pairs - covered_pairs
    report(pair_of_factors, missing_pairs)
~~~

This pseudocode illustrates the idea rather than a full program. Real implementations must handle constraints, missing fields, blocked rows, non-applicable factors, and runs failing before checkpoints. Above, Instructor + Mobile is missing; network-related pairs must likewise be audited to pinpoint exact gaps.

### 12.4. Do Not Trust Every Generated Row Blindly

Generators can emit rows valid in the model yet infeasible in real environments—for instance, Browser B unavailable on OS C, or a role lacking a corresponding endpoint. Review rows with domain and technical experts.

If a row cannot run:

- Determine whether a constraint was missing or environment support is lacking.
- Update the model with review.
- Never silently drop rows.
- Document reasons and coverage impact.

## 13. End-to-End Example: Testing Assignment Submission

### 13.1. Factor Inventory

A learning platform supports web assignment submission:

| Factor | Representative levels |
| --- | --- |
| Role | Learner, Instructor |
| Device | Desktop, Mobile |
| Network | Stable, Unstable |
| Assignment state | OPEN, CLOSED |
| File size | Small, Near limit, Over limit |
| Session | ACTIVE, EXPIRED |

### 13.2. Constraints and Negative Tests

- Learners submit assignments; instructors do not use this flow to submit on learners' behalf if policy forbids it.
- CLOSED must reject submissions, yet remains a level requiring testing.
- EXPIRED session is a valid condition to test rejection or re-authentication prompts.
- Over-limit file is submittable to the server and must be rejected; do not prune it as impossible.
- Pairing file size with network matters because large uploads over unstable networks trigger retries and timeouts.

### 13.3. Selecting Coverage Levels

The team selects:

- Pairwise across role, device, and network to screen common interactions.
- Directed tests for learner + near-limit file + unstable network.
- Directed negative tests for expired session + OPEN assignment and ACTIVE session + CLOSED assignment.
- 3-way coverage across role + session + assignment state due to authorization and deadline risk.
- Dedicated concurrency test for two requests submitting the same attempt.

This selection is justified by risk rather than assuming pairwise catches everything.

### 13.4. Illustrative Pairwise Matrix

For Role, Device, and Network, use:

| Test | Role | Device | Network |
| --- | --- | --- | --- |
| P1 | Learner | Desktop | Stable |
| P2 | Learner | Mobile | Unstable |
| P3 | Instructor | Desktop | Unstable |
| P4 | Instructor | Mobile | Stable |

Every pair across the three factors appears at least once. This covers only the pairwise portion of the model; assignment state, file size, session, and concurrency require the supplemental tests listed above.

### 13.5. Remaining Gaps

After running P1–P4, the team still cannot conclude:

- Near-limit files work on mobile.
- Session expiration mid-upload is handled properly.
- Learners are blocked when an assignment just closes.
- Retries create no duplicate submissions.
- Two concurrent requests neither overwrite nor duplicate records.
- Other users cannot download files by swapping submission IDs.

Each point needs its own conditions, expected outcomes, and evidence. High-risk items belong in regression or release gates.

## 14. Logging Interaction Defects

When a defect occurs only in a specific combination, bug reports must capture exact factor values.

### 14.1. Fields to Record

- Test ID and scenario.
- Actual factor/level values.
- Constraint/model version.
- Build, environment, and config snapshot.
- Fixture IDs, seed, and related data.
- Steps and action ordering.
- Expected vs. actual.
- Request/correlation IDs, traces, and timestamps.
- Reproduction frequency.
- Nearest passing combination if helpful.
- Impact, severity, priority, and scope.

### 14.2. Defect Example

~~~text
Title: Retry upload on mobile over unstable network creates two submissions
Factors:
  Role = Student
  Device = Mobile
  Network = Intermittent
  Session = Active
  Assignment = Open
Precondition: Fixture has an OPEN assignment and zero submissions from the learner
Steps:
  1. Start uploading test file.
  2. Simulate lost response after server receives data.
  3. Client retries same submission intent.
Expected: One submission, consistent state
Actual: Two submission IDs created
Evidence: Request IDs, trace, object metadata, database records
Impact: Risks duplicate submissions and grading confusion
~~~

Do not write merely "broken on mobile." Without factor values and response-loss timing, others struggle to reproduce and cannot tell which interaction needs regression.

## 15. Practice Exercise: Finding Untested Combinations

A class registration feature has three factors:

- Role: Learner, Instructor.
- Device: Desktop, Mobile.
- Network: Stable, Unstable.

Current test suite:

| Test | Role | Device | Network |
| --- | --- | --- | --- |
| T1 | Learner | Desktop | Stable |
| T2 | Learner | Mobile | Unstable |
| T3 | Instructor | Desktop | Unstable |

### Questions

1. Which Role × Device pair is untested?
2. Which Role × Network pair is untested?
3. Which Device × Network pair is untested?
4. Which single test completes pairwise coverage for these three binary factors?
5. Does pairwise coverage prove concurrency and retries were tested?
6. If a past incident occurred only when Instructor + Mobile + Unstable combined, what should be done?

### Guided Solution

**1. Role × Device:** Instructor + Mobile is missing. Learner + Desktop, Learner + Mobile, and Instructor + Desktop are present.

**2. Role × Network:** Instructor + Stable is missing. Learner + Stable, Learner + Unstable, and Instructor + Unstable are present.

**3. Device × Network:** Mobile + Stable is missing. Desktop + Stable, Mobile + Unstable, and Desktop + Unstable are present.

**4. Add T4:**

| Test | Role | Device | Network |
| --- | --- | --- | --- |
| T4 | Instructor | Mobile | Stable |

T4 fills all three missing pairs simultaneously; for three binary factors, these four cases reach pairwise coverage.

**5. No.** Pairwise proves only that all level pairs appeared across test runs of the model. It does not test concurrency, retries, event ordering, or all 3-way combinations.

**6. Preserve Instructor + Mobile + Unstable as a directed regression test or add 3-way coverage for this group.** Reproduce the incident with controlled data and network conditions, verify expected outcomes, and store evidence. Never remove the test merely because its pairs are covered across other cases.

## 16. Checklist for Identifying Untested Combinations

### Factor Model

- [ ] Relevant roles, data states, configs, devices, networks, versions, timing, and dependencies listed?
- [ ] Levels chosen from equivalence partitions, boundaries, state models, and risks?
- [ ] Every factor has a source and inclusion rationale?
- [ ] Constraints distinguish invalid, not applicable, valid negative tests, and unknown?

### Coverage and Gaps

- [ ] Actual factor values collected from executed runs?
- [ ] Valid pair/tuple tables created and missing tuples identified?
- [ ] Planned, executed, observed, and verified distinguished?
- [ ] Pairwise/t-way strength and factor scope explicitly stated?
- [ ] Combinations with incident history or high consequences have directed tests?

### Design and Execution

- [ ] Strength $t$ chosen according to risk and defect mechanism?
- [ ] Separate tests exist for sequence, timing, state transitions, and concurrency?
- [ ] Test data, seeds, environments, and configs are reproducible?
- [ ] Tool-generated rows reviewed for validity and executability?
- [ ] Evidence tied to exact factor values and test runs?

### Reporting and Improvement

- [ ] Coverage computed over valid, executed combinations?
- [ ] Untested mandatory high-risk combinations highlighted clearly?
- [ ] Limitations of pairwise/t-way and factor models disclosed?
- [ ] Defects capture full factor values, ordering, timing, and evidence?
- [ ] Requirement/config/dependency changes trigger re-review of affected combinations?

**Takeaway:** testing individual values in isolation does not prove factors work together. Model factors and levels, document constraints, locate missing pairs or tuples, and select pairwise, t-way, mixed-strength, and directed tests by risk. Pairwise lowers case counts yet never replaces sequence, timing, concurrency, or known critical 3-way combinations. Trustworthy coverage conclusions rest on actual runs and evidence while disclosing the model, assumptions, and remaining gaps.

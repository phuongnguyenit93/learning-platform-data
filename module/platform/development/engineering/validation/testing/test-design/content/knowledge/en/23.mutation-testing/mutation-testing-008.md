# Prioritizing Mutations by Risk and Execution Cost

## Objective

Mutation testing evaluates a test suite's fault-detection capability by generating small, intentional program variants, called *mutants*, and observing whether the test suite detects those changes. A mutant caught by tests is typically called *killed*; one that still lets tests pass is called *survived*. Results help uncover code regions where tests lack sensitivity, yet mutant counts can be huge and running mutation testing usually costs far more than normal test execution.

Accordingly, not every mutant needs to run first, run against the full test suite, or run on every pull request. Designers must prioritize mutations likely representing high-consequence defects, residing in critical or newly changed code, while balancing costs of mutant generation, compilation, test execution, and result triage. Risk-based prioritization keeps focus on what can break the product; cost-based prioritization uses the testing budget effectively.

Within `VALIDATION_TESTING_TEST_DESIGN`, this lesson covers identifying code and requirement risks, selecting mutation operators, choosing tests per mutant, estimating cost, scheduling within budget, handling equivalent mutants and unclear results, plus practical examples and reporting. The goal is not running the most mutants, but generating trustworthy evidence of fault detection across critical behaviors.

## 1. Why Prioritize Mutations?

A project can generate thousands or tens of thousands of mutants. If each mutant requires recompiling and running hundreds of tests, execution time can grow from minutes to hours or days. Running the entire mutation suite after every tiny edit slows developer feedback and consumes CI resources.

Conversely, picking only the cheapest mutants fails to cover real risk. A mutant in a UI label formatter may run very fast yet carry little impact; a mutant in billing or authorization logic may cost more time yet represent severe consequences.

Mutation prioritization must answer two questions:

1. **Testing value:** If this change existed in real code, would its consequence and likelihood matter? Does the mutant relate to critical requirements or code areas?
2. **Verification cost:** How much time and resources are needed to generate, compile, run, and analyze the mutant? Can a smaller test subset detect it?

### 1.1. Mutation Score Is Not a Priority Order

Mutation score measures the proportion of valid, non-equivalent mutants caught by tests. It is a post-run summary metric. It does not by itself tell you which mutant is riskier, which test to run first, or what cost is reasonable.

Two modules with the same mutation score can offer very different assurance levels. Module A might have survivors in minor display code; Module B might have survivors allowing unauthorized users to execute transactions. Looking only at percentages obscures risk differences.

### 1.2. Prioritization Is Context-Dependent

Execution order shifts based on objective:

- In pull requests, prioritize mutants in recently edited lines and directly related behaviors.
- Before release, expand to core business logic and defect-prone areas.
- On a schedule, run broader sets to assess overall test suite quality.
- During incident investigation, prioritize mutations tied to the root cause and similar code paths.

Never apply a single fixed order across every change type and environment.

## 2. Reviewing Evaluation Units in Mutation Testing

Mutation testing introduces a small program change to simulate a plausible fault type—for instance, replacing `>` with `>=`, changing `&&` to `||`, deleting a function call, or altering a return value.

### 2.1. Mutant and Mutation Operator

- **Mutation operator:** rule producing variants, such as changing comparison operators, arithmetic operators, logical conditions, or constants.
- **Mutant:** program version after applying an operator at a specific location.
- **Mutation point:** code location modified.
- **Test execution:** running one or more tests against a mutant.
- **Kill:** tests detect a meaningful difference per the mutation framework's criteria.
- **Survive:** test suite completes without detecting a difference.

One operator can generate many mutants across locations. One specific mutant may be detectable by only a handful of related tests.

### 2.2. Results Requiring Classification

Do not lump every inconclusive or unkilled mutant into survived.

| Status | Meaning | How to handle |
|---|---|---|
| Killed | Tests detected a defined difference | Record killing test and evidence |
| Survived | Tests finished without detecting a difference | Check for missing tests or weak assertions |
| Equivalent | Edit does not alter observable behavior in the relevant domain | Verify and exclude from denominator per convention |
| No coverage | Tests did not execute the mutation point | Add tests reaching the code or review scope |
| Compile error / invalid mutant | Mutant failed to produce a runnable program | Classify separately; do not treat as test kill |
| Timeout / infrastructure error | Outcome undetermined due to limits or environment | Re-run and analyze root cause |
| Stillborn | Mutant discarded at generation or compile stage per tool behavior | Report separately per framework definition |

`No coverage` usually explains *why* a mutant survived rather than automatically indicating an equivalent mutant. If code did not execute, the test suite provided no evidence about behavior at that mutation point.

### 2.3. Mutation Score

A common calculation is:

`Mutation score = Killed / (Generated valid mutants - Confirmed equivalent mutants) × 100%`

Exact conventions depend on tools and project policies. Compile-error mutants, invalid mutants, and infrastructure-error runs must be reported separately, not arbitrarily counted as killed. If the tool defines a different denominator, the report must state it clearly.

A high mutation score does not prove every requirement is verified. A suite can kill many easy mutants while missing a critical mutant or lacking strong assertions for business effects.

## 3. Identifying Risk Before Selecting Mutants

Mutation prioritization starts from functionality and consequences, not from a tool-generated mutant list. Understand which rules the code serves, who is impacted, and what can go wrong.

### 3.1. Impact If Behavior Is Wrong

Assess consequences across categories:

- **Financial:** miscalculated prices, duplicate charges, wrong refunds, bypassed fees or limits.
- **Security and permissions:** unauthorized access, skipped role checks, or data leakage.
- **Data integrity:** corrupted writes, data loss, duplication, or broken relational links.
- **Operations:** disrupted workflows, failed queues, or blocked recovery.
- **User experience:** users unable to complete tasks or receiving wrong statuses.
- **Compliance:** policy, contract, or retention obligation violations.

Severe consequences generally take higher priority even when occurrence probability is low.

### 3.2. Likelihood and Exposure

Consider:

- How frequently the code path is called.
- How many users, transactions, or dependent systems rely on it.
- Whether triggering conditions are common.
- Whether logic contains many branches, boundary conditions, or complex conversions.
- Whether this area has defect history.
- Whether major edits, refactors, or new dependencies landed recently.
- Whether data arrives externally or can be controlled by users.

Rarely called code paths handling admin privileges, data deletion, or recovery can still carry high risk.

### 3.3. Detectability and Recoverability

A defect carries greater consequences if hard to detect or impossible to recover automatically. Consider logs, audit trails, reconciliation, idempotency, rollback, alerts, and data recovery capability.

Do not lower an area's priority merely because logging exists. Logs aid investigation—they do not prevent wrong behavior from occurring.

### 3.4. Linking Code to Requirements and Risks

For each critical code area, identify:

- Requirement ID or business rule ID.
- Component, method, or mutation point.
- Affected actors and data.
- Consequence if an operator alters behavior.
- Existing test scenarios.
- Evidence and gaps needing verification.

If you do not yet know which rule a mutation point serves, that is a traceability gap to investigate before scoring priority.

## 4. Ranking Risk of Mutation Points

Qualitative scales such as Critical, High, Medium, and Low work well. If using numeric scores, define criteria clearly and avoid treating numbers as exact probabilities.

### 4.1. Impact and Likelihood Matrix

| Impact | High likelihood | Medium likelihood | Low likelihood |
|---|---|---|---|
| Very high | Critical | Critical / High | High |
| High | High | High | Medium / High |
| Medium | Medium / High | Medium | Low / Medium |
| Low | Medium | Low | Low |

This matrix is illustrative only. Organizations should define thresholds and escalation rules—for example, placing access control or financial transactions in high tiers regardless of frequency.

### 4.2. Priority Escalation Signals

- Mutation point sits in authorization, authentication, or tenant checks.
- Mutation point determines amounts, quantities, quotas, or limits.
- Mutation point governs irreversible state transitions.
- Code was recently changed or refactored.
- Recurring defects or related incidents exist.
- Multiple components depend on the output.
- Faults are hard to detect or recover from.

### 4.3. Relative De-Prioritization Signals

- Purely presentational code affecting neither data nor business decisions.
- Mutation point guarded by a strong higher-layer invariant.
- Minor, localized, easily recoverable impact.
- Mutation does not represent a realistic fault in code context.

De-prioritizing does not mean ignoring forever. Document reasons and conditions for re-evaluation, especially when features change.

### 4.4. Do Not Judge Risk by Operator Type Alone

Changing `>` to `>=` can be crucial at a payment threshold yet minor in a comparison picking decorative UI colors. Changing `&&` to `||` might open unauthorized access or merely tweak an inconsequential filter. Location and semantics determine risk, not the standalone operator name.

## 5. Classifying Mutation Operators by Fault-Detection Value

Mutation operators simulate common mistake patterns. Some operators yield higher value in particular business domains.

### 5.1. Conditional and Relational Operators

- `>` ↔ `>=`, `<` ↔ `<=`.
- `==` ↔ `!=`.
- Boundary shifts or dropping a condition.
- Replacing `AND` with `OR` or vice versa.
- Inverting Boolean conditions.

These operators frequently matter in permission checks, price thresholds, quantities, deadlines, quotas, and state transitions.

### 5.2. Arithmetic Operators

- `+` ↔ `-`.
- `*` ↔ `/` where type- and domain-valid.
- Incrementing or decrementing constants.
- Altering rounding order or omitting rounding.
- Swapping integer division with floating-point division or vice versa.

Prioritize calculations affecting money, taxes, fees, balances, allocations, and limits. Not every arithmetic mutation is meaningful if results are unobservable or data domains never reach a difference.

### 5.3. Return Value and Constant Mutations

- Replacing `true` with `false`.
- Replacing `0` with `1` or another constant.
- Replacing an enum with an adjacent state.
- Changing error code strings or defaults.
- Returning `null` instead of an object or collection.

These edits warrant priority in fallback logic, errors, defaults, permissions, and states.

### 5.4. Call and Side-Effect Mutations

- Deleting update or persistence calls.
- Deleting event publishing or audit logging.
- Deleting permission checks.
- Changing call order.
- Deleting validation steps or exception handlers.

These operators can simulate high-impact defects yet can be harder to analyze if mutants prevent the program from running. Assess them against contracts and side-effect observability.

### 5.5. Domain-Specific Mutations

Domain-specific operators simulate real bugs better than generic operators:

- Removing free-shipping eligibility check.
- Applying an expired promo code.
- Skipping order ownership validation.
- Allowing state transitions that skip approval.
- Omitting inventory deduction upon order confirmation.
- Using default timezone instead of business timezone.
- Issuing a partial refund while marking the order fully refunded.

These operators usually require crafting from business rules and defect history. Never invent domain mutants arbitrarily without clear expected behavior.

## 6. Estimating Mutation Execution Cost

Cost is not merely the runtime of a single test. One mutant may require generation, compilation, environment startup, running a test subset, collecting coverage, saving logs, and triaging results.

### 6.1. Cost Components

| Component | Questions to evaluate |
|---|---|
| Mutant generation | How many mutation points and operators exist? |
| Build/compile | Must the entire module or repository be recompiled? |
| Test startup | Does each run require booting services, containers, or databases? |
| Test execution | How long does the relevant test subset take? |
| Setup/reset | Must fresh fixtures, data, or states be created? |
| External dependency | Are sandboxes, simulators, or dependent services required? |
| Flakiness/retry | Must tests be re-run to confirm? |
| Triage | How easily can equivalent, invalid, and survived mutants be separated? |
| Resources | Are dedicated workers, licenses, or environments needed? |

### 6.2. Historical Estimation

If past run data exists, use the median or percentiles of actual timings rather than a single best run. Separate compile, startup, and test execution times to pinpoint bottlenecks.

Without history, run a pilot on a representative mutant sample: several operators, several modules, fast tests, and integration tests. Record runtimes and the proportion needing manual triage.

### 6.3. Fixed vs. Marginal Cost

Starting an environment once can take longer than running an extra test. Grouping multiple mutants into one session or reusing workers can cut overhead. Conversely, if each mutant needs clean database state, reset cost may dominate.

Understanding cost structure guides batching, parallelization, and test selection.

### 6.4. Never Sacrifice Reliability to Cut Time

Never lower timeouts until valid tests get falsely killed, drop key assertions, or use non-reproducible environments solely to run more mutants. Fast yet skewed results create false assurance.

## 7. Estimating the Testing Value of a Mutant

Mutation point risk indicates potential consequence. A mutant's value also depends on how faithfully it represents a fault, how observably it differs, and how much information it provides.

### 7.1. Requirement Relevance

Prioritize mutants capable of altering:

- Acceptance criteria.
- Core business rules.
- Permissions or data boundaries.
- Final states and side effects.
- Calculations or limits.
- Integration contracts.

Mutants in code without requirement links warrant investigation, though not necessarily ahead of a mutant tied to a high-consequence rule.

### 7.2. Likelihood of Test Detection

A mutant may sit in high-risk code with no test currently reaching its mutation point. Adding reachability tests there remains a high priority. Another mutant may have plenty of test coverage yet weak assertions; running related tests quickly shows whether the suite catches the edit.

Examine:

- Do tests reach the mutation point?
- Which tests verify the output of the altered condition or call?
- Do assertions observe the consequence?
- Are there side effects to verify?
- Could the mutant be masked by data or fixtures?

### 7.3. Information Value

A survived mutant in critical logic can pinpoint a specific test gap. A verified equivalent mutant can indicate an operator ill-suited to the context. A cluster of surviving mutants can point to missing assertions or missing boundary data.

Prioritize analyzing outcomes likely to change test-design decisions.

## 8. Ordering by Risk and Cost

A pragmatic approach evaluates risk and cost separately, then assigns priority tiers. Do not pretend scores are exact statistical measures.

### 8.1. Risk-and-Cost Matrix

| Risk | Low cost | Medium cost | High cost |
|---|---|---|---|
| Critical | Run immediately | Run early, optimize test selection | Schedule dedicated run, phase if needed |
| High | Run early | Run in main pipeline or nightly | Select representative mutants/tests and log remainder |
| Medium | Run when budget allows | Run on schedule | Sample or run only when code changes |
| Low | Run when convenient | Sample periodically | Can defer with documented rationale |

### 8.2. Value-to-Cost Heuristic

An internal priority score can be used:

`Priority ≈ (Risk weight × Expected information gain) / Estimated execution cost`

Where:

- `Risk weight` reflects impact, likelihood, and exposure.
- `Expected information gain` estimates how likely the mutant is to reveal test suite gaps or confirm a critical area.
- `Estimated execution cost` includes build, test, setup, and triage.

This is an ordering heuristic, not a statistical standard. Never compare scores across teams without standardized scales. When lacking data to estimate information gain, use qualitative labels like High/Medium/Low with rationale.

### 8.3. Do Not Let Cost Override Risk

If a mutation could permit unauthorized access or corrupt balances, high cost alone is no reason to skip it. Split the test set, run nightly, or use an isolated environment. The aim is verifying within a reasonable budget while reporting anything left unrun.

### 8.4. Ranking Example

| Mutant | Risk | Estimated cost | Reference rank | Reason |
|---|---|---|---|---|
| Remove order ownership check | Critical | Medium | 1 | Can expose data and permit unauthorized actions |
| Change `>=` to `>` on free-shipping threshold | High | Low | 2 | Boundary bug affects totals; fast tests |
| Remove audit event after approval | High | High | 3 | Affects traceability; requires dependency integration |
| Change secondary screen label | Low | Low | 4 | Limited impact, easy to test |
| Change placeholder color | Low | Medium | 5 | Low value relative to UI setup cost |

Rankings are illustrative. If the audit event is a strict compliance requirement, the audit mutant can move up. Specific risks and requirements always govern the order.

## 9. Selecting Test Cases per Mutant

Not every mutant needs the whole test suite. With a mapping between tests and mutation points, run related tests first.

### 9.1. Test Reachability and Test Detection

Distinguish:

- **Reachability:** does the test execute the mutant location?
- **Infection:** does the change alter internal state?
- **Propagation:** does the internal difference propagate to observable output or state?
- **Detection:** does an assertion catch that difference?

A test can pass through a mutation point without triggering a differing condition. Or an internal difference occurs without propagating to output. Weak assertions can let the mutant survive.

### 9.2. Building a Kill Matrix

A kill matrix maps which tests kill which mutants. Example:

| Test | M-01: remove owner check | M-02: shift threshold | M-03: remove audit event |
|---|---:|---:|---:|
| T-01: owner accesses order |  |  |  |
| T-02: another user accesses order | X |  |  |
| T-03: exact-threshold value |  | X |  |
| T-04: value just below threshold |  | X |  |
| T-05: approve and check audit |  |  | X |

The matrix must reflect actual execution results. Never mark X merely because a test looks related.

### 9.3. Run Small Tests First

For each mutant:

1. Identify tests reaching the mutation point.
2. Prioritize tests whose data flips the relevant branch.
3. Run assertions verifying outputs and side effects.
4. Stop early once a mutant is killed if the goal is solely mutant classification.
5. Run broader tests when needing regression evidence, interaction checks, or flakiness analysis.

Stopping after a kill cuts mutation analysis cost, yet does not mean the full test suite ran for that mutant. Reports should note which tests ran and the stopping rule.

### 9.4. Test Prioritization Does Not Replace Completeness

Related tests can run first for fast feedback. For survived mutants, check whether remaining tests in the suite could detect them before concluding a gap exists. Never equate "not killed in the fast subset" with "unkillable".

## 10. Change-Based Mutation Prioritization

When code changes, newly edited regions carry higher defect probability and fast feedback brings high value. Focus mutation testing on the diff and dependent areas.

### 10.1. Direct Scope

Pick mutation points in:

- Newly added or edited lines.
- Functions containing edits.
- Refactored conditions and expressions.
- New error-handling branches.
- Modified side-effect logic.

### 10.2. Dependent Scope

An edit can impact callers, callees, mappers, validators, serializers, or downstream consumers. Mutating only inside the diff can miss effects in connected regions.

Use call graphs, dependency graphs, module ownership, or test traces to bound dependent scope sensibly. Document how dependent areas are chosen.

### 10.3. Limits of Diff-Based Selection

- Bugs can arise in unchanged code hit by altered inputs.
- Refactors can shift semantics across many sites.
- Mutation points in generated code or dependencies may sit outside the diff.
- An integration test may catch defects spanning multiple modules.

Diff-based mutation therefore suits rapid feedback, while broader campaigns still need scheduled or pre-release execution.

## 11. Prioritizing by Test Suite and Mutation Point

A mutant needs only one strong test to be killed, yet finding that test can take time. Metadata and historical results help select tests.

### 11.1. Using Coverage Maps

A coverage map reveals which tests pass through files, methods, branches, or mutation points. Use maps to filter out tests guaranteed never to reach the location, while noting that line coverage does not guarantee a test triggers a behavioral difference.

### 11.2. Using Kill History

If a test frequently kills mutants for a given operator or code region, prioritize it. Still, avoid overgeneralizing: a test killing a `>` mutant in Module A does not guarantee killing a similar mutant in Module B.

### 11.3. Set Cover and Minimal Test Sets

Test selection can be framed as set selection: choosing the fewest tests covering target mutants or meeting the desired detection budget. This is a set-cover problem, often hard to solve optimally at scale.

A simple heuristic selects the test killing the most unkilled high-risk mutants, then updates the remaining set. Avoid optimizing solely for mutant count at the expense of risk severity.

### 11.4. Representative Test Sets

For each critical code area, maintain a representative test group proven to kill relevant mutation operators. That group keeps CI fast while the full suite runs periodically.

## 12. Reducing Cost While Preserving Value

Cost can be trimmed in several ways. Measure each optimization's impact to ensure important fault detection is not lost.

### 12.1. Risk-Based Operator Selection

Not every operator adds equal value per module. For pricing logic, prioritize arithmetic, comparison, rounding, and applicability operators. For authorization, prioritize condition inversion, guard removal, and role-check return replacement. For parsers, prioritize length, type, and error-handling edits.

Document excluded operators and rationale. Never apply one stripped-down operator list system-wide if modules carry differing risks.

### 12.2. Mutant Sampling

When mutant counts explode, sample by operator, module, complexity, or risk tier. Samples must remain diverse with a clear selection method.

Pure random sampling can skip a small yet critical area. Stratify by component/risk class and sample within strata while retaining mandatory critical mutants.

### 12.3. Test Selection and Early Termination

Run related tests first. Once one test kills a mutant, stop remaining tests if the goal is determining kill status. Ensure tests run stably with zero order dependence or leftover side effects.

### 12.4. Incremental Mutation Testing

Regenerate or re-run mutants only in areas touched by changes and connected dependencies. Keep prior results for unchanged code when build, tool, tests, and environment have not changed in ways invalidating the cache.

When compilers, mutation engines, test fixtures, or test suites change, cached results may no longer compare directly. Record tool versions and cache keys.

### 12.5. Parallel Execution

Run independent mutants in parallel if the environment allows. Assess:

- Worker count and CPU/memory.
- Database and file isolation.
- Licenses or resource quotas.
- Per-worker startup overhead.
- Resource contention causing flakiness.
- Log aggregation and reproducibility.

Adding workers does not always scale linearly. When shared databases or services saturate, parallel runs degrade stability.

### 12.6. Compile Optimization and Mutant Schemata

Some tools lower cost via batched compilation or embedding conditional mutation switches into a single build. Implementation depends on language and tool. Verify equivalence against isolated mutant runs, especially under compiler optimizations or side effects.

### 12.7. Rule-Based Filtering of Meaningless Mutants

Contextually unsuitable operators—such as mutating arithmetic in unreachable code or creating always-uncompilable edits—can be filtered. Still, distinguish invalid mutants from equivalent mutants and document all filters.

## 13. Handling Equivalent and Hard-to-Classify Mutants

Equivalent mutants skew mutation scores if unmanaged. Proving equivalence generally requires deeper analysis than checking a few tests.

### 13.1. Equivalent Mutants

A mutant is equivalent if no input in the valid domain makes observable behavior differ from the original program under the scope and model considered.

For example, editing an unreachable branch guaranteed dead by invariants across every call path can yield an equivalent mutant in that domain. Yet you must prove the invariant actually holds, not merely note that existing tests never produced the data.

### 13.2. Do Not Confuse Equivalent with Survived

- **Survived:** distinguishing inputs may exist, yet tests did not catch the edit.
- **Equivalent:** no input in the considered domain alters observable behavior.
- **No coverage:** tests never reached the mutation point.
- **Unclear:** insufficient evidence to conclude.

Never label equivalent just to improve mutation score.

### 13.3. Evaluating Equivalence

1. Identify the mutation point and altered expression.
2. Identify the input domain and calling conditions.
3. Find the condition making original and mutant differ.
4. Check whether that condition can occur under schemas and business rules.
5. Check whether any difference is observable in outputs, state, or side effects.
6. Document evidence or why equivalence cannot yet be proven.

If unproven, retain unresolved or survived status per convention rather than excluding it from the denominator.

### 13.4. Timeouts and Flakiness

Timeouts can stem from mutant-induced loops or slowdowns, or from overloaded runners. Re-run with identical inputs, config, and baseline to distinguish. Flaky tests should never serve as trustworthy kill evidence.

## 14. Practical Example: Prioritizing Mutations for Fee Rules

Suppose a commerce system enforces these rules:

- Carts of 500,000 VND or higher qualify for free shipping in eligible zones.
- Customers must be eligible for the promotion.
- Shipping fee cannot be negative.
- Payment total equals subtotal plus fee minus discount per rounding rules.

This is an illustrative example; real projects must use approved business rules.

### 14.1. Potential Mutants

| ID | Mutation | Risk if survived |
|---|---|---|
| M-01 | `subtotal >= 500000` to `subtotal > 500000` | Wrong fee right at threshold |
| M-02 | Remove eligible-zone check | Free shipping in wrong zone or miscalculated fee |
| M-03 | Invert promotion-eligibility condition | Ineligible user receives promotion |
| M-04 | `subtotal + shipping - discount` to `subtotal + shipping + discount` | Wrong payment total |
| M-05 | Remove non-negative fee bound | Bad fee data may reduce total |
| M-06 | Remove currency rounding step | Monetary discrepancy |

### 14.2. Priority Assessment

M-03 can be Critical if it lets ineligible users claim promotions or entitlements. M-04 and M-06 carry high financial risk. M-01 is easily verified with one exact-threshold test, yielding high detection value at low cost. M-02 requires testing subtotal and zone together. M-05 requires checking how negative fees could enter the system.

### 14.3. Selecting Tests First

| Test | Data | Expected killable mutants |
|---|---|---|
| T-01 | Eligible permission, valid zone, subtotal exactly 500,000 | M-01 |
| T-02 | Eligible permission, valid zone, subtotal 499,999 | M-01, possibly M-02 depending on rule |
| T-03 | Eligible permission, ineligible zone | M-02 |
| T-04 | Ineligible permission, all other conditions met | M-03 |
| T-05 | Positive discount, verify final total | M-04 |
| T-06 | Boundary fee and invalid data source | M-05 |
| T-07 | Fractional monetary values or multi-line items | M-06 |

This is a prospective mapping for test design. Mark a mutant killed only after execution and observing actual results.

### 14.4. Required Assertions

Do not merely assert a "success" response. For T-01, assert shipping fee equals 0 and total is right. For T-04, assert promotion rejection, no promotion transaction recorded, and unchanged amounts. For T-05, assert total formula and separate line components.

### 14.5. Choosing Execution Schedule

In pull requests altering fee formulas, run M-01, M-04, M-06, and related tests first. Before release, expand to M-02, M-03, M-05, and integration areas. If promotion eligibility changed, promote M-03 to top priority regardless of default schedule.

## 15. Practical Example: Prioritizing Mutations for Authorization

Suppose an API permits viewing order details if the caller is authenticated and is either the owner or holds a granted support role within the organization.

```text
allowed = authenticated AND (isOwner OR supportRoleInSameTenant)
```

High-interest mutations:

- Removing `authenticated`.
- Changing `AND` to `OR`.
- Removing `isOwner`.
- Removing same-tenant check.
- Inverting `supportRoleInSameTenant`.
- Returning `true` when permission lookup errors.

These mutants can cause data breaches. Prioritize highly even if code is rarely called or integration tests are costly.

Tests should involve at least two tenants, two users, one owner, one non-owner, and a support role in the same vs. different tenant. Assertions must verify responses leak no data, create no side effects, and emit audit events per policy. Checking only HTTP 403 or 200 can fall short if responses or logs still leak information.

## 16. Planning Within a Time Budget

A mutation campaign can be split into tiers, each with distinct goals and stopping thresholds.

### 16.1. Fast Feedback Tier in Pull Requests

Goal is early bug detection in recently edited code:

- Select mutation points in diff and nearby dependencies.
- Select operators tied directly to rules.
- Run fast tests with proper reachability and assertions.
- Stop mutants once reliably killed.
- Report unrun or inconclusive mutants.

Do not claim a module-wide mutation score when running only a subset.

### 16.2. Main Integration Tier

Run high-risk module mutants and related tests. May include API, repository, or integration tests needed to observe side effects. Suits the main pipeline when runtime stays controlled.

### 16.3. Scheduled Extended Tier

Run broader sets, more operators, and more tests. Used to uncover long-term gaps, track mutation score trends, and refresh test suites.

### 16.4. Pre-Release Tier

Focus on core rules, recent changes, fixed defects, and remaining risk areas. Can run costlier integration tests in stable environments.

### 16.5. Budget Example

Suppose a team has a 30-minute budget for a pull-request mutation job. A plan might allocate:

- 5 minutes for mutant generation and compiling changed areas.
- 15 minutes for Critical/High mutants and fast related tests.
- 5 minutes for extra mutants based on defect history.
- 5 minutes buffer for retries or initial triage.

Numbers are planning illustrations only. Measure actuals and adjust. If compilation dominates runtime, optimizing builds can yield bigger gains than trimming tests.

## 17. Tracking and Reporting Prioritized Results

A useful report communicates both mutation outcomes and how scope was selected.

### 17.1. Minimum Information

- Build/commit and mutation tool version.
- Selected modules or code areas.
- Related Requirement/Risk IDs.
- Operators and mutation points.
- Prioritization or exclusion rationale.
- Estimated vs. actual runtime.
- Tests executed.
- Mutant outcomes.
- Unresolved or equivalent rationale.
- Residual risks and next steps.

### 17.2. Reporting by Risk Tier

| Tier | Total valid mutants | Killed | Survived | Confirmed equivalent | Not run |
|---|---:|---:|---:|---:|---:|
| Critical |  |  |  |  |  |
| High |  |  |  |  |  |
| Medium |  |  |  |  |  |
| Low |  |  |  |  |  |

The blank table serves as a report template. When filling it out, state classification rules and denominators clearly. Never let overall mutation score hide surviving Critical mutants.

### 17.3. Reporting by Cost

Track:

- Mutant generation time.
- Compile/build time.
- Test execution time.
- Average tests per mutant.
- Early-kill rate.
- Timeout, flaky, and infrastructure error rates.
- Equivalent-mutant triage time.
- Compute or worker cost.

These metrics reveal whether prioritization truly saves time while protecting high-risk areas.

### 17.4. Never Report Only One Percentage

Place mutation score beside a risk-weighted view, Critical/High survived counts, unrun scope, and assertion quality. Where possible, report release-over-release trends to see whether suite quality is strengthening or eroding.

## 18. Wrong Optimization Habits to Avoid

| Wrong practice | Consequence | Right approach |
|---|---|---|
| Running only the cheapest mutants | Skips high-consequence regions | Balance risk and cost |
| Maximizing mutation score alone | Optimizes count over value | Report by risk class and requirement |
| Labeling every hard mutant equivalent | Artificially inflates score | Exclude only with equivalence evidence |
| Using diff-only for every goal | Misses bugs in unchanged dependencies | Include dependent scope and broader campaigns |
| Running tests without strong assertions | Mutants survive or get killed accidentally | Verify outputs, state, and side effects |
| Running full suite for every mutant | High cost and slow feedback | Test selection, early termination, and tiered runs |
| Excessive parallelism | Flakiness from resource contention | Benchmark environment capacity and isolate state |
| Uncontrolled caching | Stale results become invalid | Key cache on build, test, and tool versions |
| Ignoring timed-out mutants | Can miss performance defects | Distinguish target timeouts from infrastructure timeouts |
| Reporting 100% on a subset | Readers misread scope | Disclose denominator and unrun mutants |
| Applying one score bar to all modules | Misjudges risk | Tailor to consequence and domain rules |

## 19. Risk-and-Cost Mutation Prioritization Workflow

1. **Define scope:** modules, commits, components, and requirements under evaluation.
2. **Map risk:** impact, likelihood, exposure, detectability, and recoverability.
3. **Link mutation points:** operators and code locations to rules or Risk IDs.
4. **Select meaningful operators:** combine generic and domain-specific operators.
5. **Estimate cost:** generation, compile, setup, test execution, retry, and triage.
6. **Assign tiers:** Critical/High/Medium/Low risk and Low/Medium/High cost.
7. **Select tests:** use coverage maps, kill history, and per-mutant selection.
8. **Schedule runs:** fast PR, integration, scheduled, and pre-release.
9. **Execute:** store executed tests, stop early when conditions allow, and record unrun portions.
10. **Classify outcomes:** killed, survived, equivalent, no coverage, invalid, timeout, or unresolved.
11. **Improve suite:** add tests, boundary data, assertions, and regression checks.
12. **Review strategy:** compare detection value against cost and tune budgets.

## 20. Checklist Before Finalizing a Mutation Plan

- [ ] Module, commit, and requirement scopes are clear.
- [ ] Mutation points link to Requirement or Risk IDs.
- [ ] Impact, likelihood, exposure, and recoverability were evaluated.
- [ ] Operators match code semantics and domain risk.
- [ ] Critical/High mutants have clear prioritization rationale.
- [ ] Costs of generation, compile, tests, setup, and triage are estimated.
- [ ] Test selection has reachability evidence and suitable assertions.
- [ ] Kill matrix is updated from actual run results.
- [ ] Early termination is not confused with full test-suite execution.
- [ ] Diff-based scope accounts for dependencies and limitations.
- [ ] Sampling is stratified and retains critical mutants.
- [ ] Parallel execution preserves isolation and stability.
- [ ] Equivalent mutants are excluded only with justification.
- [ ] No coverage, invalid, timeout, and infrastructure errors are classified separately.
- [ ] Mutation score specifies denominator and conventions.
- [ ] Critical/High survived mutants are addressed or carry documented risk acceptance.
- [ ] Unrun scope and residual risks are reported.
- [ ] Regression tests are added for confirmed defects.

Prioritizing mutations by risk and cost focuses mutation testing on edits carrying significant consequences while keeping feedback loops timely. Use risk to decide *what* needs checking, use cost to decide *how and when* to run it, and use execution evidence to judge whether the test suite is sensitive enough. A small campaign targeting core rules yields far better insight than a massive run optimizing only mutant counts or an aggregate mutation score.

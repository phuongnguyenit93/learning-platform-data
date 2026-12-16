# Limits of Inference When Replacing Exhaustive Combinations with Pairwise

A feature with multiple parameters often creates a huge number of combinations. For example, if a form has six parameters and each takes three values, exhaustive testing requires \(3^6 = 729\) combinations. **Pairwise testing (all-pairs coverage testing)** reduces case counts by selecting a test set such that every possible value pair between any two parameters appears at least once.

Pairwise can drastically reduce test preparation and execution costs while detecting many defects triggered by two-parameter interactions. However, having every pair appear does not prove every three-, four-, or multi-parameter combination is correct. A defect occurring only when three conditions hold simultaneously can go undetected even when pairwise coverage reports 100%.

Within **VALIDATION_TESTING_TEST_DESIGN**, understanding this limit is essential to adopting pairwise as a controlled combination-reduction technique. Designers must define parameters, value domains, valid constraints, required interaction strength, and risks of multi-dimensional combinations. Pairwise should be combined with equivalence partitioning, boundary value analysis, decision tables, state testing, and risk-targeted tests to achieve meaningful coverage.

## 1. What Is Pairwise Testing?

Pairwise testing is a combinatorial testing technique. For each pair of parameters, the suite is chosen so every feasible value pair between those two parameters appears at least once.

For example, a search feature has three parameters:

- Account type: PERSONAL or BUSINESS.
- Access channel: WEB or MOBILE.
- Language: VI or EN.

With exhaustive testing, the combination count is:

\[
2 \times 2 \times 2 = 8
\]

A pairwise set may need only four tests:

| Test | Account type | Access channel | Language |
|---|---|---|---|
| TC-01 | PERSONAL | WEB | VI |
| TC-02 | PERSONAL | MOBILE | EN |
| TC-03 | BUSINESS | WEB | EN |
| TC-04 | BUSINESS | MOBILE | VI |

In this set, each value pair between any two parameters appears:

- PERSONAL and BUSINESS both combine with WEB and MOBILE.
- PERSONAL and BUSINESS both combine with VI and EN.
- WEB and MOBILE both combine with VI and EN.

This four-test suite covers all value pairs of the three binary parameters. It does not cover all eight complete combinations.

### 1.1. What Does Pairwise Guarantee?

If the parameter model and value domains are defined properly, pairwise guarantees:

- Each value of a parameter is combined with feasible values of other parameters under the pair-coverage criterion.
- Every feasible value pair between two parameters appears in at least one test.
- The suite is usually substantially smaller than exhaustive testing.
- Pair coverage can be measured and reported against the chosen model.

Pairwise does not automatically guarantee:

- Every full combination of all parameters has been run.
- Every interaction among three or more parameters has been tested.
- Selected values properly represent every business class or boundary region.
- Every action sequence, prior state, or concurrency scenario has been covered.
- Test expected results are accurate.
- Unmodeled business constraints have been discovered.

### 1.2. Pairwise Is Not Random Testing

A pairwise suite is built to a defined coverage criterion. Tests are not arbitrary combinations. Selection must rely on value domains, constraints, and interaction criteria.

Generating a few random tests and noticing pairs seem to appear is not enough to claim pairwise coverage. The suite must be checked against the parameter model and feasible value pairs.

## 2. Why Does Pairwise Reduce Test Counts?

With \(n\) parameters, each having \(v\) values, exhaustive testing has:

\[
N_{\text{all}} = v^n
\]

With six parameters of three values each:

\[
N_{\text{all}} = 3^6 = 729
\]

Pairwise only needs to ensure value pairs between each pair of parameters appear. Actual test counts depend on parameter count, value counts, constraints, and the covering array algorithm. There is no single fixed formula for every configuration, yet test counts typically grow much more slowly than the full product of value domains.

| Parameters | Values per parameter | Exhaustive testing |
|---:|---:|---:|
| 3 | 2 | 8 |
| 4 | 2 | 16 |
| 5 | 2 | 32 |
| 6 | 3 | 729 |
| 8 | 3 | 6,561 |
| 10 | 3 | 59,049 |

The table illustrates how fast exhaustive testing grows. Pairwise test counts must be computed or generated directly from the model; never estimate using a fixed ratio.

### 2.1. Low-Order Interactions and Defect Detection

Many software defects arise when two parameters interact, such as:

- Browser combined with operating system.
- Payment method combined with account type.
- User role combined with resource type.
- Locale combined with date format.
- Feature flag combined with API version.

Pairwise checks these pairs at reasonable cost. Still, this is a practical assumption about common defect distributions, not a law stating every bug depends on at most two parameters.

### 2.2. Reduced Cost Does Not Mean Risk Disappears

Reducing test count leaves some combinations unrun. This improves efficiency while creating coverage gaps. Designers must decide whether those gaps are acceptable based on:

- Severity if a defect occurs.
- Likelihood of multi-parameter interactions.
- Feature defect history.
- Complexity of combined logic.
- Ability to catch defects via monitoring or other test layers.
- Remediation cost if defects reach production.

Never use fewer tests as the sole criterion for judging a suite good.

## 3. Critical Limitation: Bugs Appearing Only in Three-Way Interactions

A pairwise suite can cover every pair yet miss a three-parameter combination.

Consider three Boolean parameters:

- A: BUSINESS account?
- B: paid via BANK_TRANSFER?
- C: currency other than VND?

A hypothetical defect surfaces only when all three conditions hold simultaneously: a business account paying by bank transfer in foreign currency causes the system to apply the wrong fee rule.

The following four tests cover all value pairs:

| Test | A | B | C |
|---|---|---|---|
| TC-01 | 0 | 0 | 0 |
| TC-02 | 0 | 1 | 1 |
| TC-03 | 1 | 0 | 1 |
| TC-04 | 1 | 1 | 0 |

Checking each pair:

| Parameter pair | Value pairs present |
|---|---|
| A, B | 00, 01, 10, 11 |
| A, C | 00, 01, 10, 11 |
| B, C | 00, 01, 10, 11 |

**Omitted three-way combination:** A=1, B=1, C=1.

The pairwise suite above lacks this combination. If the defect triggers only when all three conditions hold, four tests can report 100% pairwise coverage yet miss the bug. Exhaustive testing has eight combinations and necessarily includes 111.

This example proves that pairwise coverage does not imply coverage of all three-way combinations.

### 3.1. Where Can Higher-Order Interaction Defects Appear?

Real-world scenarios may involve three or more parameters simultaneously:

- Customer type + payment method + currency.
- Role + tenant + resource state.
- API version + feature flag + payload type.
- OS + browser + authentication method.
- Membership tier + voucher + delivery region.
- Order status + payment callback + expiration timestamp.
- Warehouse + product + inventory allocation strategy.

When business rules explicitly involve such combinations, do not expect pairwise alone to expose defects reliably. Add tests for those combinations or raise coverage to three-way or higher.

## 4. Pairwise Coverage Is Not Value Coverage Across All Contexts

Pairwise checks value pairs across parameters, but cannot tell whether value domains are well chosen. If a designer omits a data class or merges two states with differing behaviors, an algorithm can still produce a complete pairwise suite over a flawed model.

For example, `accountStatus` may accept:

- ACTIVE
- SUSPENDED
- LOCKED
- CLOSED

If the model simplifies this to ACTIVE and INACTIVE, differences among SUSPENDED, LOCKED, and CLOSED go untested. Pairwise coverage can reach 100% on the two declared values while leaving business scope deficient.

### 4.1. Equivalence Partitioning Must Come First

Before generating a pairwise suite, define equivalence classes:

- Values within the same class share expected behavior.
- Classes differ when they can lead to different behavior.
- Exceptions must be kept separate.
- Invalid classes and malformed data.

Then pick appropriate representatives for each class. Pairwise combines representative values; it does not replace defining classes.

### 4.2. Pairwise Does Not Replace Boundary Value Testing

Suppose parameter `amount` is valid from 100,000 to 5,000,000 VND. Picking only one representative such as 500,000 VND means pairwise will not automatically test:

- 99,999 VND.
- 100,000 VND.
- 100,001 VND.
- 4,999,999 VND.
- 5,000,000 VND.
- 5,000,001 VND.

Use BVA to check just below, at, and just above thresholds. Then place selected classes or boundary values into the pairwise model if interactions between `amount` and other parameters need testing.

### 4.3. Choose Representative Value Domains Purposefully

Do not feed thousands of raw values into pairwise. Partition by behavior, risk, and boundaries first.

Example file-size parameter:

- Empty file.
- Small valid file.
- Near-limit file.
- Exact-limit file.
- Over-limit file.
- Extremely large file if the system handles it specially.

Once partitioned, pairwise can combine these groups with file type, user permissions, and upload channel. Keep critical boundary cases as dedicated tests if folding them into pairwise bloats the suite or complicates diagnosis.

## 5. Constraints Between Parameters Alter the Pairwise Space

Not every combination is valid. Some values are permitted only when another parameter holds a specific value.

Examples:

- `paymentMethod = BANK_TRANSFER` requires `bankReference`.
- `deliveryMethod = PICKUP` does not require `shippingAddress`.
- `customerType = BUSINESS` requires `taxCode`.
- `currency = VND` may not require `exchangeRate`.
- `accountStatus = CLOSED` disallows profile updates.

Generating pairwise without modeling constraints causes tools to produce unrunnable tests or ambiguous expected results.

### 5.1. Distinguish Impossible Combinations from Untested Combinations

- **Impossible combination:** excluded by confirmed business rules or data models.
- **Valid combination:** can occur and must be considered in the coverage criterion.
- **Unknown combination:** requirements do not specify or lack information.
- **Out-of-scope combination:** excluded from test scope for a documented reason.

Never mark a combination impossible merely because the pairwise generator did not pick it. Never use "don't care" placeholders to mask an unclarified constraint.

### 5.2. Conditional Parameter Example

Suppose there are three parameters:

- Payment method: CARD, BANK_TRANSFER, CASH.
- Bank reference: PRESENT, ABSENT.
- Customer type: PERSONAL, BUSINESS.

Constraints:

- BANK_TRANSFER requires bank reference.
- CARD and CASH do not require bank reference.
- BUSINESS requires tax information in another field outside this table.

Small-space valid combination table:

| Payment method | Bank reference | Customer type | Valid? |
|---|---|---|---|
| BANK_TRANSFER | PRESENT | PERSONAL | Yes |
| BANK_TRANSFER | PRESENT | BUSINESS | Yes |
| BANK_TRANSFER | ABSENT | PERSONAL | No |
| BANK_TRANSFER | ABSENT | BUSINESS | No |
| CARD | PRESENT | PERSONAL | Depends on policy for inapplicable field |
| CARD | ABSENT | BUSINESS | Yes |
| CASH | PRESENT | BUSINESS | Depends on policy for inapplicable field |
| CASH | ABSENT | PERSONAL | Yes |

Rows marked "Depends on policy for inapplicable field" must be resolved: does the system ignore, reject superfluous fields, or store them? Never leave this status unresolved in the final model without a business decision.

### 5.3. Constrained Pair Coverage

When constraints exist, aim to cover all **feasible** value pairs between parameters in scope. Exclude explicitly prohibited pairs from the denominator, but record exclusion reasons.

Additionally examine:

- Are any value pairs impossible because of a dependent parameter?
- Can one value have zero feasible pairs with another parameter?
- Do conditions alter value domains by configuration?
- Are constraints checked on both client and server?
- Do negative tests for prohibited combinations need to run separately?

A pairwise suite solely over valid combinations does not prove the system rejects invalid combinations. If validation is in scope, create corresponding negative tests.

## 6. When Pairwise Is Insufficient for Multi-Condition Business Rules

Pairwise suits reducing combinations in features where two-parameter interactions are the primary coverage goal. It falls short when business rules depend simultaneously on many conditions.

### 6.1. Multi-Dimensional AND Rules

Example:

> Allow automatic refund only when the order is delivered, paid by card, requested within 7 days, and amount does not exceed the cap.

This rule depends on at least four conditions. A pairwise suite may cover all value pairs yet lack a test where all four conditions hold simultaneously. Then the automatic refund branch remains unexecuted.

How to handle:

- Create a dedicated test for all four conditions holding true together.
- Create tests violating each condition to verify rejection branches.
- Use a decision table to describe condition combinations and actions.
- Use BVA for the 7-day window and amount cap.
- Use pairwise for lower-risk auxiliary parameters.

### 6.2. Priority or Exclusion Rules

For example, a system may apply one of several discount policies, with some taking higher precedence. The outcome depends on combining voucher, membership tier, product type, and timing.

If conditions have precedence relationships, pairwise cannot deduce which policy wins. Use a decision table and test critical conflicting combinations.

### 6.3. Cross-Entity Constraints

An operation may depend on:

- Record owner.
- Current tenant.
- Actor's role.
- Object state.
- Relationship between two records.
- State of a dependent service.

Field-by-field pairwise can miss permission-bypass combinations appearing only when three or more conditions align. For sensitive data, authorization, and tenant boundaries, test specific risk combinations rather than relying on pairwise alone.

## 7. Pairwise Does Not Verify Order, Timing, or State Sequences

Pairwise typically models parameters of a single invocation. It does not automatically model action ordering or object history.

For example, an order has:

- Current status.
- User action.
- Payment result.
- Callback arrival time.
- Count of callbacks received.

A pairwise suite over values of these parameters does not guarantee verifying:

- Payment arrives before order expires.
- Callback arrives after order expires.
- Order cancellation occurs concurrently with callback.
- Duplicate callback arrives after order is already confirmed.
- An older event arrives after a newer event.

These are timing, ordering, and state scenarios. Combine state transition testing, sequence testing, concurrency testing, and asynchronous tests.

### 7.1. Parameter Pairwise Does Not Equal Transition-Pair Coverage

Transition-pair coverage requires testing valid consecutive transition pairs in a state model. Pairwise only guarantees value pairs of parameters in a test suite.

The two criteria measure different objects. Never use a pairwise report to conclude state sequences are covered.

### 7.2. Timing and Boundary Values Need Dedicated Tests

A time parameter can be split into BEFORE, AT, and AFTER a milestone. Pairwise can combine those three classes with other parameters, yet tests must still ensure proper clocks, time zones, and precision.

If a defect occurs only when a callback arrives at the exact expiration timestamp alongside a specific order state, a three-way test or dedicated timing scenario may be needed.

## 8. Choosing Interaction Coverage Strength Higher Than Pairwise

Pairwise is strength-2 coverage. When risk demands, increase combinatorial testing strength.

| Coverage level | Requirement | Example |
|---|---|---|
| 1-way | Each value of every parameter appears | Every browser and OS has a test |
| 2-way (pairwise) | Every value pair between two parameters appears | Every browser–OS pair |
| 3-way | Every value triple across three parameters appears | Browser–OS–authentication mode |
| 4-way | Every value quadruple across four parameters appears | Browser–OS–role–feature flag |
| t-way | Every feasible combination of t parameters appears | Strength chosen by risk |

Higher \(t\) typically raises test count. You do not need to elevate the entire suite to 4-way or 5-way. Apply different strengths across parameter groups and add risk-driven mandatory combinations.

### 8.1. When to Use 3-Way or Higher?

Consider raising coverage strength when:

- Business rules contain three or more AND conditions.
- A past defect occurred only when multiple configurations combined.
- Multiple feature flags interact.
- Access permissions depend simultaneously on role, tenant, and state.
- Multiple API versions or schemas must remain compatible concurrently.
- Defect consequences are severe.
- The system has a history of multi-dimensional integration bugs.

### 8.2. Applying Strength by Parameter Group

For example, a product has eight parameters:

- Browser, OS, locale, viewport.
- Role, tenant type, feature flag.
- Payment method.

Use pairwise for UI compatibility, but 3-way for role–tenant type–feature flag if access depends on all three. Payment tests can be designed via a separate decision table.

A single strength across the entire system is unnecessary. Document the criterion per group and the rationale.

## 9. Combining Pairwise with Other Testing Techniques

Pairwise excels when embedded in a broader test design strategy.

| Technique | Question answered | Role when combined |
|---|---|---|
| Equivalence partitioning | Which values behave equivalently? | Define representative domains before pairing |
| BVA | Do defects appear near limits? | Verify thresholds and transition points |
| Decision table | Which condition combinations trigger which actions? | Capture multi-condition rules |
| State transition | How do states and events transition? | Cover states, transitions, and sequences |
| Risk-based testing | Which combinations have major impact? | Prioritize dedicated tests |
| Pairwise / t-way | How do parameters interact? | Reduce combinations to selected strength |
| Property-based testing | Which properties must always hold? | Broaden data and check invariants |

### 9.1. Combined Strategy Example

For a payment feature:

1. Partition payment methods into CARD, BANK_TRANSFER, and CASH.
2. Define PERSONAL and BUSINESS account classes.
3. Apply BVA for minimum and maximum amounts.
4. Use a decision table for payment method and required-field rules.
5. Use pairwise for locale, device, payment method, and account type across valid combinations.
6. Create a dedicated test for BUSINESS + BANK_TRANSFER + foreign currency if rules depend on all three.
7. Use state transitions to verify PENDING, SUCCEEDED, FAILED, and REFUNDED.
8. Use concurrency and idempotency tests for duplicate or concurrent callbacks.

This combination ensures pairwise is not burdened with proving rules it was never built to prove.

## 10. Selecting Parameters and Value Domains Before Generating Pairwise

Pairwise suite quality depends directly on the input model. If parameters are missing, domains are inaccurate, or constraints go undeclared, coverage results become misleading.

### 10.1. Identify Parameters Affecting Behavior

Include only parameters capable of affecting outcomes within test scope:

- Input data.
- Account or object state.
- Roles and permissions.
- Application configuration.
- Client version or type.
- Dependencies or integration modes.
- Feature flags.
- Locale, time zone, or formatting.
- Data types and processing modes.

Do not cram every environment variable into one table if unrelated to the objective. Split into groups by feature or system boundary.

### 10.2. Select Representative Values

For each parameter, record:

- Name and meaning.
- Value domain.
- Default value.
- Valid and invalid classes.
- Boundary values needing dedicated tests.
- Constraints with other parameters.
- Configuration or data source.

Example:

| Parameter | Representative value domain | Notes |
|---|---|---|
| Customer type | PERSONAL, BUSINESS | May alter required fields |
| Payment method | CARD, BANK_TRANSFER, CASH | Distinct rules per method |
| Currency | VND, USD, EUR | May affect exchange-rate rules |
| Client channel | WEB, MOBILE | May differ in UI and permissions |
| Locale | vi-VN, en-US | Affects formatting and messages |
| Account status | ACTIVE, LOCKED, CLOSED | Preserve state distinctions |
| Feature flag | ON, OFF | May enable distinct processing branches |

If a parameter has too many values, partition first. Never merge states purely to shrink test counts if behaviors differ.

### 10.3. Separate Dependent Parameters

A parameter may make sense only when another holds a certain value. For example, `bankReference` applies only to BANK_TRANSFER. Model constraints or build sub-models.

Putting `bankReference = ABSENT` across all methods without stating when it is required produces meaningless combinations and skews coverage reports.

## 11. Reading and Evaluating Pairwise Coverage Reports

Coverage reports are meaningful only when model, strength, constraints, and actual tests are known.

### 11.1. Information to Record

- Parameter list.
- Value domain of each parameter.
- Exclusion or dependency constraints.
- Selected strength (2-way, 3-way, or other).
- Feasible pairs or tuples requiring coverage.
- Covered pairs or tuples.
- Impossible pairs and reasons.
- Test cases corresponding to each pair or tuple.
- Risk-added combinations outside automated generation.

Never write just "Pairwise coverage = 100%." Save the model used to compute the ratio for reproducibility and review.

### 11.2. Calculating Coverage with Constraints

For each parameter pair, determine the feasible value pairs. Coverage can be calculated as:

\[
\text{Pair coverage} =
\frac{\text{Feasible value pairs present}}
{\text{Total feasible value pairs}}
\times 100\%
\]

Exact calculations can vary across tools. If one tool reports 100% on an unconstrained model while another excludes infeasible pairs, the two percentages cannot be compared directly without knowing how each calculates.

### 11.3. Distinguish Generated Coverage from Execution Coverage

A generated suite may achieve theoretical pairwise coverage, yet some tests are skipped or blocked at runtime. When reporting execution quality, calculate from tests actually run and verified.

Distinguish:

- **Generated coverage:** coverage of the created suite.
- **Executed coverage:** coverage of tests executed.
- **Passed coverage:** coverage of tests executed and matching expected results.

Do not count blocked or unrun tests as having verified behavior. If a test runs yet an assertion fails, that pair was executed with a failing outcome.

## 12. Selecting Supplemental Combinations by Risk

Pairwise usually creates a baseline. Add tests afterward for high-risk combinations pairwise might omit.

### 12.1. Prioritization Criteria

Prioritize combinations having one or more factors:

- Combination explicitly named in a business rule.
- Major financial, security, or data consequences.
- Caused production incidents or severe defects previously.
- Multiple interdependent conditions.
- Complex priority or exclusion logic.
- Differences across tenants or roles.
- Asynchronous handling, retries, or race conditions.
- Major shifts across versions or feature flags.

### 12.2. Risk and Coverage Matrix

| Risk | Example | Recommended strategy |
|---|---|---|
| Low | Locale and viewport affecting layout only | Pairwise |
| Medium | Browser, OS, and login method | Pairwise or 3-way per defect history |
| High | Role + tenant + resource state | 3-way combination tests or decision table |
| High | Payment method + currency + customer type | Multi-dimensional tests and decision table |
| Very high | Payment callback + order status + expiration time | Sequence, state, concurrency, and dedicated combinations |
| Very high | Sensitive data access by role, tenant, and ownership | Dedicated tests for every critical permission rule |

This table is a selection guide, not a rigid rule. Ground choices in real severity and architecture.

### 12.3. Document Reasons for Additions

Each added test should state why pairwise alone is insufficient:

- Protects a three-way AND rule.
- Checks a combination impacted by defect history.
- Covers sensitive financial or permission branches.
- Verifies state and event ordering.
- Checks a combination required in acceptance criteria.

This shows reviewers the suite was expanded deliberately rather than padded arbitrarily.

## 13. Controlled Pairwise Suite Design Process

Follow this process to build a suite and assess its boundaries.

### Step 1: Define Objective and Scope

State the feature, behavior, or business flow to verify. Select parameters influencing the goal and define system boundaries.

### Step 2: Partition Each Parameter

Identify value domains, equivalence classes, states, boundaries, and invalid values. Avoid feeding raw unclassified data into the model.

### Step 3: Identify Constraints Between Parameters

Record dependencies, exclusions, requirements, and impossible combinations. Clarify undefined rules with business owners.

### Step 4: Select Strength

Pick 2-way as baseline if two-parameter interactions fit. Choose 3-way or higher for groups with multi-dimensional interactions or major risks. Split models into groups with differing strengths if helpful.

### Step 5: Generate the Combination Set

Use a constraint-aware covering array generator or pairwise algorithm. Save input config, tool version, and seed if randomized.

### Step 6: Review Generated Combinations

Check whether combinations are valid, cover all feasible pairs, and use proper representative values. Remove or adjust invalid combinations per confirmed constraints.

### Step 7: Supplement Risk-Based Tests

Add three-way or multi-way combinations, boundary tests, state tests, fault tests, and concurrency tests as needed.

### Step 8: Write Expected Results and Traceability

Each test needs preconditions, parameters, concrete values, actions, expected results, verification sources, and Requirement IDs or Rule IDs.

### Step 9: Execute and Update Coverage

Recompute coverage from executed tests. Record blocked, failed, skipped tests, and unexecuted pairs. When value domains or constraints change, regenerate the model and evaluate impact.

## 14. End-to-End Example: Parameter Combinations in Payments

Suppose a payment feature has parameters:

- Customer type: PERSONAL, BUSINESS.
- Payment method: CARD, BANK_TRANSFER, CASH.
- Currency: VND, USD.
- Channel: WEB, MOBILE.
- Account status: ACTIVE, LOCKED.

With exhaustive testing, combinations equal:

\[
2 \times 3 \times 2 \times 2 \times 2 = 48
\]

Pairwise can cut test count, but constraints must be defined first:

- LOCKED accounts cannot initiate payment.
- BANK_TRANSFER requires reference details.
- CASH is supported only on certain channels or regions per policy.
- BUSINESS may require invoice or tax information.
- USD requires a defined exchange rate and rounding rule.

### 14.1. Parameters and Value Domains

| Parameter ID | Parameter | Values |
|---|---|---|
| P1 | Customer type | PERSONAL, BUSINESS |
| P2 | Payment method | CARD, BANK_TRANSFER, CASH |
| P3 | Currency | VND, USD |
| P4 | Channel | WEB, MOBILE |
| P5 | Account status | ACTIVE, LOCKED |

### 14.2. Constraints to Model

| Constraint ID | Condition | Meaning |
|---|---|---|
| C1 | Account status = LOCKED | Disallow initiating payment |
| C2 | Payment method = BANK_TRANSFER | Bank reference required |
| C3 | Payment method = CASH | Allowed only per supported channel and region |
| C4 | Currency = USD | Valid exchange rate required |
| C5 | Customer type = BUSINESS | Business data required per rules |

If CASH supports WEB only, the CASH–MOBILE pair is policy-impossible. If requirements have not confirmed this, do not silently exclude that pair from the model.

### 14.3. Pairwise as Baseline

The pairwise set selects combinations so all feasible value pairs across P1–P5 appear. Generated tests must be checked against constraints C1–C5. Tests with LOCKED can verify rejection before creating a payment intent, while ACTIVE tests verify valid payment flows.

Never assume a given pairwise suite covers all rules in C1–C5. Verify each Rule ID and actual value pair.

### 14.4. Adding Multi-Dimensional Combinations

Suppose business rules require BUSINESS + BANK_TRANSFER + USD to verify tax data and exchange rate prior to creating a transaction. This is a critical three-way interaction. Create dedicated tests for:

| Test | Customer type | Payment method | Currency | Expected result |
|---|---|---|---|---|
| TC-PAY-3W-01 | BUSINESS | BANK_TRANSFER | USD | Accept when tax data, bank reference, and exchange rate are all valid |
| TC-PAY-3W-02 | BUSINESS | BANK_TRANSFER | USD | Reject if tax data is missing |
| TC-PAY-3W-03 | BUSINESS | BANK_TRANSFER | USD | Reject if bank reference is missing |
| TC-PAY-3W-04 | BUSINESS | BANK_TRANSFER | USD | Reject if exchange rate is invalid |

These four tests check relevant dependent conditions. Document clearly which data stays fixed in each test.

### 14.5. Adding Boundaries and States

Beyond pairwise and three-way tests:

- Check amounts just below, at, and above transaction limits.
- Check zero, missing, expired, or wrong-source exchange rates.
- Check an account transitioning from ACTIVE to LOCKED while a payment session is open, if specified by business rules.
- Check duplicate or delayed callbacks.
- Check concurrent requests with the same idempotency key.

These belong to boundary values, states, timing, and concurrency. Pairwise does not replace them.

## 15. Common Mistakes When Inferring from Pairwise

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming 100% pairwise means all combinations tested | Misses three-way or higher interactions | Record strength and limitations explicitly |
| Failing to partition value domains first | Model covers wrong representative values | Define equivalence classes and boundaries |
| Omitting constraints between parameters | Generates impossible tests or ambiguous expected results | Declare constraints and verify feasibility |
| Using pairwise for multi-condition AND rules | May never run the combination triggering the branch | Add decision-table tests or raise strength |
| Ignoring invalid data | Tests valid combinations only | Build dedicated negative tests |
| Using pairwise to replace state transitions | Misses ordering and state history | Use state and sequence testing |
| Not testing risk-based combinations | Misses severe yet rare defects | Prioritize multi-dimensional tests for high risk |
| Looking only at generated coverage reports | Skipped tests still count as if executed | Track generated and executed coverage |
| Changing value domains without regenerating | Old coverage is no longer valid | Version models and regenerate tests |
| Not saving tool configuration | Suite cannot be reproduced | Save model, constraints, strength, tool version, and seed |

## 16. Pairwise Strategy Documentation Template

In a test plan, use the following structure:

| Field | Content |
|---|---|
| Test Model ID | Parameter model identifier |
| Feature / Scope | Feature under test |
| Parameter IDs | List of parameters |
| Value Domains | Value domains and representative classes |
| Constraints | Dependencies and impossible combinations |
| Coverage Strength | 2-way, 3-way, or t-way |
| Coverage Criterion | Feasible pairs or tuples required |
| Generated Test Set | List of generated tests |
| Risk Additions | Combinations added outside generator |
| Boundary Tests | Boundary values verified separately |
| State / Sequence Tests | State and ordering scenarios |
| Execution Status | Passed, failed, blocked, skipped |
| Coverage Result | Generated, executed, and passed coverage |
| Requirement / Rule Links | Links to requirements and business rules |
| Tool / Model Version | Generator tool and model version |

A report might read:

~~~text
Model: PAY-COMB-01
Parameters: 5
Strength: 2-way
Constraints: C1-C5
Generated tests: 14
Executed tests: 13
Blocked tests: 1
Executed pair coverage: 96.4%
Risk additions: 4 tests for BUSINESS + BANK_TRANSFER + USD
Separate checks: amount boundaries, callback idempotency, account state transitions
~~~

Numbers in the example illustrate report formatting only. Actual coverage must be calculated from the model and executed tests; never copy illustrative percentages into project reports.

## 17. Pairwise Suite Review Checklist

**Parameter model**
- Have all parameters influencing behavior been identified?
- Do value domains accurately reflect equivalence classes and states?
- Were boundary values and invalid data considered separately?
- Are dependent parameters modeled clearly?

**Strength and constraints**
- Is 2-way appropriate for the feature's risk?
- Do any business rules need 3-way or higher?
- Are impossible combinations justified and documented?
- Are feasible value pairs properly covered?
- Do prohibited combinations have separate negative tests when needed?

**Coverage gaps**
- Are there bugs or rules surfacing only when three or more parameters hold simultaneously?
- Are there ordering, timing, or state requirements?
- Are there interactions involving permissions, tenants, or data ownership?
- Do configurations, versions, or dependencies alter behavior?
- Have high-risk combinations been added beyond pairwise?

**Execution and traceability**
- Are expected results clear for every combination?
- Are blocked, skipped, and failed tests accounted for accurately?
- Are generated coverage and executed coverage distinguished?
- Are model, constraints, strength, and tool version saved?
- Can Requirement ID, Rule ID, and Test Case ID be linked?

## 18. Conclusion

Pairwise is a technique for reducing test count by ensuring every feasible value pair between two parameters appears. It is valuable when multiple parameters interact and exhaustive testing is too costly. However, pairwise proves only second-order coverage under the declared model. It does not prove three-way or higher combinations, state paths, event ordering, boundary values, or all business branches have been verified.

To use pairwise responsibly, partition parameters first, model constraints, choose strength per risk, and review critical multi-dimensional combinations. Combine pairwise with BVA, decision tables, state transitions, concurrency testing, and dedicated tests for high-consequence rules. Reports must state the model, strength, constraints, generated coverage, and executed coverage. That keeps test reduction justified and inference limits transparent.

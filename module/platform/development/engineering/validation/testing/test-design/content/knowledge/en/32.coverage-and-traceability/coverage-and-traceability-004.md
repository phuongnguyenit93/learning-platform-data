# Mapping Partition, Boundary, Rule, State, and Code Structure Coverage

A test suite can run thousands of times and still miss a critical business rule. Conversely, a smaller suite can provide solid evidence if every test is chosen to cover the right data partitions, boundary values, condition combinations, state transitions, and risky execution branches. Therefore, evaluating coverage should not rely solely on test counts or a single percentage.

Test design must answer five questions:

1. Are valid and invalid input groups represented?
2. Have values at the boundaries of rules been tested?
3. Does every business rule and important condition combination have tests?
4. Have allowed and disallowed states and state transitions been checked?
5. Have important branches, conditions, and data paths in code been executed?

Next, each coverage objective must be linked to requirements, test cases, data, execution results, and evidence. This mapping helps detect gaps, evaluate change impact, and clearly explain what has been verified.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson presents how to map coverage across equivalence partitioning, boundary values, decision tables, state transitions, and code structure. An end-to-end example of coupon redemption in orders illustrates how a single test case contributes to multiple coverage objectives while preserving clear traceability.

## 1. Distinguishing coverage types

"Coverage" can refer to many different kinds of evidence. Before computing percentages, define clearly what is being measured and where the denominator comes from.

| Coverage type | Question answered | Units counted |
|---|---|---|
| Requirement coverage | Which requirements have tests? | Requirements or acceptance criteria |
| Equivalence partition coverage | Does each input group have representation? | Valid/invalid partitions |
| Boundary value coverage | Have edges and near-edge regions been tested? | Boundary and adjacent points |
| Rule coverage | Does each rule and decision outcome have tests? | Rules, conditions, and actions |
| State coverage | Were states and transitions checked? | States, transitions, transition pairs |
| Code structure coverage | To what extent was code executed? | Statements, branches, conditions, paths, data flow |
| Risk coverage | Do major risks have strong enough evidence? | Risk items and controls |

Coverage types complement one another. For instance, a test checking an expired coupon can cover an equivalence partition, a rejection rule, and an expired branch in code. Yet that test does not prove the redeemed-coupon partition or the `AVAILABLE` to `REDEEMED` transition works properly.

Do not sum percentages of different types into an aggregate percentage unless a meaningful weighting model is defined. 100% statement coverage does not mean 100% requirement coverage; 100% requirement coverage does not mean every code branch has executed either.

## 2. Starting from a traceable requirement model

Every coverage objective needs a stable identifier. Prefix conventions can include:

- **REQ-**: requirement or acceptance criterion.
- **PART-**: equivalence partition.
- **BVA-**: boundary value.
- **RULE-**: rule or decision table row.
- **STATE-**: state.
- **TRANS-**: state transition.
- **CODE-**: branch, condition, or code region needing verification.
- **TC-**: test case.
- **RISK-**: risk.

IDs should be short, project-unique, and independent of code line numbers. Avoid using filenames or line numbers as primary IDs because refactoring breaks links.

### Example requirements

Suppose an e-commerce system supports coupon redemption:

| Requirement ID | Requirement |
|---|---|
| REQ-CPN-01 | Only active accounts may redeem coupons |
| REQ-CPN-02 | The coupon must belong to the logged-in account |
| REQ-CPN-03 | The coupon must be in AVAILABLE status and unexpired |
| REQ-CPN-04 | Order total must meet the coupon's minimum spend |
| REQ-CPN-05 | A coupon can be redeemed successfully only once |
| REQ-CPN-06 | On successful redemption, the coupon transitions to REDEEMED and discount applies accurately |
| REQ-CPN-07 | When conditions fail, coupon status stays unchanged and the order receives no discount |

Requirements must be clarified before creating tests. For example, which timezone defines "expired"? Does a coupon expire at `expiresAt` or only after that timestamp? Does minimum spend include the threshold value itself? These questions determine which partitions and boundary points need testing.

### Recording confirmed assumptions

In this example, business assumptions are confirmed as follows:

- `orderTotal` is the coupon-eligible total in smallest currency units and is non-negative.
- `minSpend` is an inclusive threshold: `orderTotal >= minSpend`.
- `expiresAt` is the expiration instant; the coupon is valid only when `now < expiresAt`.
- Coupon belongs to the right account.
- Valid initial status is `AVAILABLE`.
- Upon successful redemption, coupon transitions to `REDEEMED`.
- Failed operations do not modify coupon status or order amount.

If actual policy differs, update expected results and data accordingly. Never use illustrative examples to decide product rules unilaterally.

## 3. Mapping equivalence partitions

Equivalence partitioning splits an input domain into groups expected to be handled identically by the system. Rather than testing every value, select one or more justified representatives from each partition.

### Order total partitions

Suppose the coupon requires an order total of at least 300,000 VND.

| Partition ID | Partition | Condition | Outcome |
|---|---|---|---|
| PART-AMT-01 | Below threshold | `orderTotal < 300000` | Reject coupon |
| PART-AMT-02 | Meets threshold | `orderTotal >= 300000` | Continue checking other conditions |
| PART-AMT-03 | Negative value | `orderTotal < 0` | Reject input data |
| PART-AMT-04 | Missing value | `orderTotal` null or omitted | Validation error |
| PART-AMT-05 | Malformed/overflow | Unrepresentable monetary value or exceeds limit | Validation error |

Note: PART-AMT-02 may split further if separate rules apply at higher spend tiers, such as maximum discount caps or order caps. An equivalence partition is valid only when every value within it yields the same outcome under the considered rules.

### Coupon status partitions

| Partition ID | Partition | Value | Outcome |
|---|---|---|---|
| PART-STS-01 | Redeemable | AVAILABLE | Continue checks |
| PART-STS-02 | Already redeemed | REDEEMED | Reject |
| PART-STS-03 | Expired | EXPIRED | Reject |
| PART-STS-04 | Revoked | REVOKED | Reject |
| PART-STS-05 | Unknown | Out-of-enum value / null | Validation or data error per contract |

### Account and ownership partitions

| Partition ID | Attribute | Partition | Outcome |
|---|---|---|---|
| PART-ACC-01 | Account status | ACTIVE | Continue |
| PART-ACC-02 | Account status | LOCKED/SUSPENDED | Reject |
| PART-ACC-03 | Account status | CLOSED | Reject |
| PART-OWN-01 | Coupon owner | Matches current account | Continue |
| PART-OWN-02 | Coupon owner | Belongs to another account | Reject |
| PART-OWN-03 | Coupon owner | Missing or undefined | Reject per contract |

### Choosing representatives per partition

A representative test should:

- Lie clearly inside the partition, unless the primary objective is boundary testing.
- Not accidentally hit an undefined boundary simultaneously.
- Have expected results tied to requirements.
- Have independent data or reset state so tests do not interfere with each other.

For example, `orderTotal = 250000` represents below-threshold; `orderTotal = 350000` represents meeting threshold. `300000` is reserved for boundary testing, even though it also belongs to the threshold-met partition.

## 4. Mapping boundary values

Defects cluster where conditions flip from true to false. With a 300,000 VND threshold and `orderTotal >= 300000`, check:

| Boundary ID | Value | Region | Expected result |
|---|---:|---|---|
| BVA-AMT-01 | 299,999 | Just below threshold | Reject |
| BVA-AMT-02 | 300,000 | Exactly at threshold | Passes spend threshold check |
| BVA-AMT-03 | 300,001 | Just above threshold | Passes spend threshold check |

If the data domain has a minimum of 0, also check:

| Boundary ID | Value | Expected result |
|---|---:|---|
| BVA-AMT-04 | -1 | Reject |
| BVA-AMT-05 | 0 | Valid type/domain but fails `minSpend` |
| BVA-AMT-06 | 1 | Valid type/domain but fails `minSpend` |

If an upper bound `MAX_ORDER_TOTAL` exists, test `MAX - 1`, `MAX`, `MAX + 1`, and verify numeric types do not overflow.

### Time boundaries

Under the condition that the coupon is valid when `now < expiresAt`:

| Boundary ID | `now` | Expected result |
|---|---|---|
| BVA-TIME-01 | `expiresAt - 1 ms` | Not expired |
| BVA-TIME-02 | `expiresAt` | Expired per strict rule |
| BVA-TIME-03 | `expiresAt + 1 ms` | Expired |

If the system stores timestamps at second or microsecond precision, match offsets to actual precision. Do not design a `-1 ms` test if timestamps truncate to seconds without understanding comparison behavior.

### Boundaries are not always numeric

Boundaries can include:

- Validity start/end instants.
- Minimum/maximum string length.
- Remaining retry counts.
- Last page item counts.
- Maximum cart item quantities.
- State before/after an event.
- File size or payload limits.

For each boundary, record comparison operators (`<`, `<=`, `>`, `>=`) and units. This keeps expected results unambiguous.

## 5. Mapping rules with decision tables

When outcomes depend on multiple combined conditions, decision tables enumerate rules rather than testing each input in isolation.

For coupon redemption, core conditions are:

- C1: Is account `ACTIVE`?
- C2: Does coupon belong to current account?
- C3: Is coupon `AVAILABLE`?
- C4: Is current time before `expiresAt`?
- C5: Does order total meet `minSpend`?

Actions:

- A1: Allow redemption, apply discount, and transition coupon to `REDEEMED`.
- A2: Reject, keep coupon state and order amount unchanged.

### Collapsed decision table

| Rule | C1 ACTIVE | C2 Owner match | C3 AVAILABLE | C4 Unexpired | C5 Meets minSpend | Action |
|---|---|---|---|---|---|---|
| RULE-CPN-01 | Y | Y | Y | Y | Y | A1 |
| RULE-CPN-02 | N | - | - | - | - | A2 |
| RULE-CPN-03 | Y | N | - | - | - | A2 |
| RULE-CPN-04 | Y | Y | N | - | - | A2 |
| RULE-CPN-05 | Y | Y | Y | N | - | A2 |
| RULE-CPN-06 | Y | Y | Y | Y | N | A2 |

A dash `-` means the condition does not affect that rule's outcome because a prior condition already rejects it. When check ordering in code matters, structural tests may also verify later conditions are not evaluated in certain cases—for example, not reading coupon data when an account is locked.

### Distinguishing rule coverage and condition coverage

Rule coverage checks each rule/row in the decision table. Condition coverage checks that each condition evaluates to both true and false across executions.

A test suite can cover true/false for every condition while missing an important rule combination. Conversely, some rules may be infeasible or redundant due to precedence conditions. Document merged, excluded, or infeasible rules and their rationale.

### Representative test cases per rule

| Test ID | Rule | Key data | Expected result |
|---|---|---|---|
| TC-CPN-01 | RULE-CPN-01 | ACTIVE, matching owner, AVAILABLE, unexpired, order meets threshold | Redeemed successfully, discount applied, status REDEEMED |
| TC-CPN-02 | RULE-CPN-02 | LOCKED account, all other conditions valid | Rejected, coupon unchanged |
| TC-CPN-03 | RULE-CPN-03 | Different owner, all other conditions valid | Rejected, does not leak other account's coupon info |
| TC-CPN-04 | RULE-CPN-04 | Coupon already REDEEMED | Rejected, no second discount applied |
| TC-CPN-05 | RULE-CPN-05 | `now` equals `expiresAt` | Rejected as expired |
| TC-CPN-06 | RULE-CPN-06 | Order below `minSpend` | Rejected, status unchanged |

One test can check multiple conditions at once, but isolating each rejection condition helps pinpoint failures. Combined tests can be added to verify precedence and security behavior.

## 6. Mapping states and state transitions

Equivalence partitioning treats state as an input value. State modeling adds the questions: via which event and from which prior state did the system reach this state, and are subsequent actions permitted?

### Coupon state model

States:

- `CREATED`: coupon created but not yet ready for use.
- `AVAILABLE`: coupon redeemable if other conditions pass.
- `REDEEMED`: coupon redeemed successfully.
- `EXPIRED`: coupon expired.
- `REVOKED`: coupon revoked.

| State ID | State | Meaning |
|---|---|---|
| STATE-CPN-01 | CREATED | Created, not issued |
| STATE-CPN-02 | AVAILABLE | Eligible for redemption check |
| STATE-CPN-03 | REDEEMED | Redeemed successfully |
| STATE-CPN-04 | EXPIRED | Expired |
| STATE-CPN-05 | REVOKED | Revoked |

Key transitions:

| Transition ID | From state | Event/condition | To state |
|---|---|---|---|
| TRANS-CPN-01 | CREATED | Issue coupon | AVAILABLE |
| TRANS-CPN-02 | AVAILABLE | Successful redeem before expiry | REDEEMED |
| TRANS-CPN-03 | AVAILABLE | Expiration timestamp reached | EXPIRED |
| TRANS-CPN-04 | CREATED or AVAILABLE | Revoke | REVOKED |

Invalid transitions:

- `REDEEMED` to `AVAILABLE` if no reversal workflow is defined.
- `EXPIRED` to `REDEEMED`.
- `REVOKED` to `REDEEMED`.
- `REDEEMED` to `REDEEMED` on duplicate requests if the contract requires rejecting the second attempt.

Not every state pair requires a separate test if it is impossible or meaningless. Classify transitions as allowed, forbidden, unreachable, and role-dependent.

### State model coverage

| Coverage level | Requirement to meet |
|---|---|
| State coverage | Each state visited at least once |
| Transition coverage | Each allowed transition executed at least once |
| Invalid transition coverage | Critical forbidden transitions attempted and rejected |
| Transition-pair coverage | Important consecutive transition pairs tested |
| Path coverage | Transition sequences selected by risk or bounded length |

State coverage does not equal transition coverage. Tests may touch all states while missing a specific transition. Transition coverage also does not guarantee all long event sequences behave properly.

### State test cases

| Test ID | Sequence | Expected result |
|---|---|---|
| TC-STATE-01 | `CREATED -> AVAILABLE` | Coupon issued and eligible for redemption |
| TC-STATE-02 | `AVAILABLE -> REDEEMED` | Redeemed successfully, recorded once only |
| TC-STATE-03 | `AVAILABLE -> EXPIRED` | Cannot redeem after expiry |
| TC-STATE-04 | `AVAILABLE -> REVOKED` | Redemption rejected |
| TC-STATE-05 | `REDEEMED -> retry request` | No second discount or redemption transaction created |
| TC-STATE-06 | `EXPIRED -> REDEEMED` | Transition rejected |

## 7. Mapping code structure

Code structure coverage provides evidence that parts of the code executed. It helps uncover unexecuted code, though it does not prove tests verified business outcomes accurately.

### Statement coverage

Statement coverage measures executable statements run at least once.

\[
\text{Statement Coverage} =
\frac{\text{Statements executed}}{\text{Executable statements}} \times 100\%
\]

One line may contain multiple statements; tools may measure at bytecode or source-mapping level. When reporting, use the exact definition of the active tool.

### Branch/decision coverage

Branch coverage checks decision branches, typically both true and false outcomes. For an `if`, this means running both the path entering the `if` body and the path bypassing it.

\[
\text{Branch Coverage} =
\frac{\text{Branches executed}}{\text{Branches identified}} \times 100\%
\]

100% branch coverage does not mean all condition combinations were tested.

### Condition coverage

Condition coverage requires each constituent boolean condition to evaluate to both true and false at least once.

Example:

~~~java
if (accountActive && ownerMatches && couponAvailable) {
    redeem();
}
~~~

Conditions are `accountActive`, `ownerMatches`, and `couponAvailable`. One test making all three true and one making all three false may still fail to prove each condition independently received both values, depending on short-circuiting and tool instrumentation.

### Multiple Condition Coverage (MCC)

MCC requires testing all true/false combinations of conditions within a decision. With $n$ independent boolean conditions, there are up to $2^n$ combinations. Counts grow rapidly, making MCC expensive or yielding combinations infeasible under business constraints.

### Modified Condition/Decision Coverage (MC/DC)

MC/DC requires proving each constituent condition can independently alter the decision outcome while other conditions are held appropriately. MC/DC is common in high-assurance domains. Apply the exact definition and workflow of the project standard; never label a simple test suite MC/DC without proving independence.

### Path coverage

Path coverage examines paths through code. With loops, recursion, and multiple branches, path counts can be infinite or exponential. In practice, teams select critical paths, bound loop iterations, or use weaker coverage criteria with clear objectives.

### Function/method coverage

Function coverage shows which methods or functions were called. It helps detect completely untested functions, though one call does not prove all internal branches ran.

## 8. Code structure example for coupon redemption

Illustrative function:

~~~java
RedeemResult redeem(
    Account account,
    Coupon coupon,
    Money orderTotal,
    Instant now
) {
    if (!account.isActive()) {
        return RedeemResult.accountInactive();
    }
    if (!coupon.belongsTo(account.id())) {
        return RedeemResult.notEligible();
    }
    if (coupon.status() != CouponStatus.AVAILABLE) {
        return RedeemResult.notAvailable();
    }
    if (!now.isBefore(coupon.expiresAt())) {
        return RedeemResult.expired();
    }
    if (orderTotal.compareTo(coupon.minSpend()) < 0) {
        return RedeemResult.minimumSpendNotMet();
    }

    coupon.markRedeemed(now);
    return RedeemResult.success(coupon.discountFor(orderTotal));
}
~~~

This function illustrates sequential logic only. In real systems, checking status and updating the coupon must be atomically protected to prevent two concurrent requests from redeeming the same coupon. Unit tests for this function do not replace transaction/locking integration tests.

### Code branch map

| Code ID | Condition/branch | Test triggering rejection branch | Test triggering continue branch |
|---|---|---|---|
| CODE-CPN-01 | account not active | TC-CPN-02 | TC-CPN-01 |
| CODE-CPN-02 | coupon does not belong to account | TC-CPN-03 | TC-CPN-01 |
| CODE-CPN-03 | status not AVAILABLE | TC-CPN-04 | TC-CPN-01 |
| CODE-CPN-04 | `now` not before `expiresAt` | TC-CPN-05 | TC-CPN-01 |
| CODE-CPN-05 | `orderTotal` below `minSpend` | TC-CPN-06 | TC-CPN-01 |
| CODE-CPN-06 | Success branch | — | TC-CPN-01 |

TC-CPN-01 traverses all true conditions and the success branch. Each rejection test triggers one specific false branch. This suite can achieve branch coverage for the branches in the function, provided tools recognize those branches and tests execute the exact code path.

### Branch coverage is insufficient for condition coverage

If written as a compound condition:

~~~java
if (account.isActive()
        && coupon.belongsTo(account.id())
        && coupon.status() == CouponStatus.AVAILABLE) {
    redeem();
}
~~~

Short-circuiting prevents later conditions from evaluating when an earlier condition is false. A test making `account.isActive()` false does not test `ownerMatches` or `couponAvailable` as false. Design data so each condition can independently affect the result, or structure code with separate branches for easier traceability.

### MC/DC pattern for three conditions

For the decision `A AND B AND C`, a minimal set proving each condition independently flips the outcome can be:

| Test | A | B | C | Result |
|---|---|---|---|---|
| MCDC-01 | T | T | T | T |
| MCDC-02 | F | T | T | F |
| MCDC-03 | T | F | T | F |
| MCDC-04 | T | T | F | F |

Pairs 01/02, 01/03, and 01/04 respectively show A, B, and C changing the result while the other two stay true. This illustrates independence pairs; projects must account for short-circuit semantics, data feasibility, and applicable MC/DC rules.

## 9. Data-flow coverage: definition-use

A defect can occur when a value is assigned in one place and misused elsewhere. Data-flow coverage tracks variable definitions and uses.

Concepts:

- **Definition:** where a variable receives a value, e.g., `discount` initialized to 0.
- **Use:** where a value is read, e.g., computing `finalTotal`.
- **Def-use pair:** a definition–use pair requiring a path between them.
- **Kill/redefinition:** a new assignment overwriting the previous value.

For coupons, verify:

- `minSpend` is read from the right account's coupon.
- `expiresAt` is compared against the same controlled time source.
- `discount` is calculated from the right `orderTotal` and policy.
- `finalTotal` uses the validated discount.
- When conditions fail, no stale discount value leaks from a previous calculation.

Regression test example:

1. Eligible order A receives a 50,000 discount.
2. Create ineligible order B in the same session or on the same service instance.
3. Verify order B does not inherit order A's discount.

This test catches mutable state retained across requests. Testing each request on a fresh instance would miss that defect.

## 10. Combinatorial coverage across dimensions

Each technique views one dimension of the problem. Many defects emerge only when dimensions interact.

Examples:

- Coupon unexpired yet already `REDEEMED`.
- Coupon `AVAILABLE` yet account `LOCKED`.
- Order total at exact threshold yet coupon belongs to someone else.
- Coupon owned by right user and unexpired, yet request arrives at exact expiration instant.
- Coupon redeemed successfully followed by a retry request.

### Interaction matrix

| Test ID | Account | Owner | Coupon state | Time | Order total | Primary objective |
|---|---|---|---|---|---:|---|
| TC-X-01 | ACTIVE | Match | AVAILABLE | Before expiry | At threshold | Happy path |
| TC-X-02 | LOCKED | Match | AVAILABLE | Before expiry | Meets threshold | Account rejection precedence |
| TC-X-03 | ACTIVE | Mismatch | AVAILABLE | Before expiry | Meets threshold | Ownership check |
| TC-X-04 | ACTIVE | Match | REDEEMED | Before expiry | Meets threshold | Used state |
| TC-X-05 | ACTIVE | Match | AVAILABLE | At expiry | Meets threshold | Time boundary |
| TC-X-06 | ACTIVE | Match | AVAILABLE | Before expiry | Just below threshold | Amount boundary |
| TC-X-07 | ACTIVE | Match | AVAILABLE | Before expiry | Just above threshold | Amount boundary |

Testing the full Cartesian product of every variable is rarely necessary. With many conditions, combinations explode. Use decision tables to pick meaningful combinations, pairwise to reduce cases for lower-risk parameter interactions, and exhaustive testing for high-safety rules or small domains.

### Pairwise does not replace rule coverage

Pairwise guarantees every pair of parameter values appears at least once in the suite. It helps when multiple parameters interact, yet does not guarantee all combinations of three or more conditions are checked. When a business rule depends simultaneously on three conditions, test that rule directly.

## 11. Building a consolidated coverage matrix

A consolidated matrix places coverage targets in rows and test cases in columns. An `X` shows the test contributes to that target. Use this matrix to spot gaps and redundant tests.

### Matrix example

| Coverage target | TC-01 | TC-02 | TC-03 | TC-04 | TC-05 | TC-06 |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| PART-AMT-01: below threshold | | | | | | X |
| PART-AMT-02: meets threshold | X | X | X | X | X | |
| BVA-AMT-01: threshold - 1 | | | | | | X |
| BVA-AMT-02: at threshold | X | | | | | |
| BVA-AMT-03: threshold + 1 | | | | | | |
| RULE-CPN-01: eligible | X | | | | | |
| RULE-CPN-02: inactive account | | X | | | | |
| RULE-CPN-03: wrong owner | | | X | | | |
| RULE-CPN-04: coupon already used | | | | X | | |
| RULE-CPN-05: expired | | | | | X | |
| CODE-CPN-06: success branch | X | | | | | |

This condensed matrix is illustrative only. Before releasing the test suite, add tests for `threshold + 1`, state transitions, invalid transitions, and relevant data paths. Never mark `X` if a test merely passes through code incidentally without asserting that target.

### Extending columns in the matrix

A practical matrix may include columns:

- Coverage ID.
- Coverage type.
- Requirement ID.
- Target description.
- Risk level.
- Test case ID.
- Test run/build.
- Latest result.
- Evidence.
- Gap or waiver status.

Matrices for large projects should be generated from test management data or version-controlled repositories. Avoid manually maintaining duplicate spreadsheets without synchronization.

## 12. Defining and calculating coverage percentages

Percentages are meaningful only when denominators are defined and counted items belong to the same category.

### Requirement coverage

\[
\text{Requirement Coverage} =
\frac{\text{Requirements with at least one suitable test}}
{\text{Requirements in scope}} \times 100\%
\]

If a requirement has multiple independent acceptance criteria, measure at the criterion level rather than marking the whole requirement covered by one test.

### Equivalence partition coverage

\[
\text{Partition Coverage} =
\frac{\text{Partitions with representative tests}}
{\text{Partitions in scope}} \times 100\%
\]

Non-applicable or unreachable partitions must record explicit rationale, never be silently dropped from the denominator.

### Boundary value coverage

\[
\text{Boundary Coverage} =
\frac{\text{Required boundary points tested}}
{\text{Required boundary points}} \times 100\%
\]

Define boundary points per chosen strategy: two-value adjacent to edge, three-value below/at/above, or multiple points for discrete domains. Never mix definitions within one report.

### Rule and transition coverage

\[
\text{Rule Coverage} =
\frac{\text{Rules tested}}
{\text{Feasible rules in scope}} \times 100\%
\]

\[
\text{Transition Coverage} =
\frac{\text{Transitions executed}}
{\text{Modeled transitions}} \times 100\%
\]

Valid transition and invalid transition coverage can be reported separately, as they serve distinct goals.

### Code structure coverage

Compute per the corresponding tool's report, e.g., statement, branch, or condition coverage. Record:

- Tool and version.
- Commit/build measured.
- Included source scope.
- Generated or excluded code.
- Executed test suites.
- Reported coverage criterion.

Do not directly compare percentages across two tools if counting methods and scopes differ.

## 13. Reading coverage reports to uncover gaps

Coverage reports can reveal:

- Unexecuted files or packages.
- Unexecuted lines or statements.
- Missing true/false branches.
- Conditions missing one boolean value.
- Uncalled methods.

When encountering uncovered areas, do not immediately add tests solely to raise percentages. First ask:

1. Which requirement does this code serve?
2. Is it reachable under product configurations?
3. Is there an unmodeled input or state?
4. Is it an error handler, fallback, or unused code?
5. Can stable tests be created at unit/component/integration level?
6. If untestable, where are rationale and risk recorded?

### Unreachable and dead code

A branch may be unreachable due to prior conditions, configuration, or data domain constraints. Distinguish:

- **Unreachable by design:** proof exists that it cannot happen under supported configurations.
- **Dead code:** code no longer used or meaningful.
- **Test gap:** reachable yet lacks tests establishing conditions.
- **Environment gap:** requires a dependency or setting absent in the test environment.

Never exclude code from coverage just to boost percentages. Every exclusion needs rationale, scope, and process approval.

## 14. One test contributing to multiple coverage targets

A single test case can contribute across multiple dimensions simultaneously. This does not mean it replaces other tests.

For example, TC-CPN-01 with:

- Account `ACTIVE`.
- Coupon owned by the right account.
- Status `AVAILABLE`.
- `now = expiresAt - 1 ms`.
- `orderTotal = minSpend`.

This test can cover:

- PART-ACC-01: `ACTIVE` account.
- PART-OWN-01: matching owner.
- PART-STS-01: `AVAILABLE`.
- BVA-TIME-01: just before expiry.
- BVA-AMT-02: exact threshold.
- RULE-CPN-01: all conditions satisfied.
- TRANS-CPN-02: `AVAILABLE` to `REDEEMED`.
- CODE-CPN-06: success branch.

Yet TC-CPN-01 does not check `LOCKED` accounts, `REDEEMED` coupons, below-threshold orders, or rejection branches. A multi-target test needs explicit data and assertions for each marked target.

## 15. Checking assertion adequacy

A test can execute a branch without verifying behavior. For instance, calling `redeem()` and asserting only non-null response fails to prove the coupon changed state properly.

For a successful redemption test, you may need to verify:

- Response reports success.
- Discount matches policy.
- Post-discount total is accurate.
- Coupon transitions from `AVAILABLE` to `REDEEMED`.
- Exactly one redemption record exists.
- Event emits once per contract.
- No intermediate state or partial transaction remains.

For failure tests:

- Error code or rejection outcome is accurate.
- Coupon remains in its original state.
- Order receives no discount.
- No redemption record exists.
- No success event emits.

Code coverage without assertions creates a false sense of security. Evaluate execution coverage alongside assertion adequacy.

## 16. Testing transition pairs and state sequences

Transition coverage checks individual edges in a state model. Some defects appear only across consecutive transitions.

Examples:

- `AVAILABLE` to `REDEEMED`, followed by a retry request.
- `AVAILABLE` to `REVOKED`, followed by a redeem request.
- `AVAILABLE` to `EXPIRED`, followed by a background worker reprocessing.
- `CREATED` to `AVAILABLE`, followed by revocation.

### Transition-pair coverage

Transition-pair coverage requires executing valid consecutive transition pairs. For coupons:

| Pair ID | Sequence | Expected result |
|---|---|---|
| PAIR-CPN-01 | `CREATED -> AVAILABLE -> REDEEMED` | Redeemed successfully after issuance |
| PAIR-CPN-02 | `CREATED -> AVAILABLE -> EXPIRED` | Coupon expires before redemption |
| PAIR-CPN-03 | `CREATED -> AVAILABLE -> REVOKED` | Coupon revoked and unredeemable |
| PAIR-CPN-04 | `AVAILABLE -> REDEEMED -> retry` | Retry creates no second redemption |

When systems have many states and events, sequence counts grow large. Select transition pairs by risk and key workflows; record infeasible pairs.

## 17. Combining structural coverage with data models

A code branch may execute with data that does not represent important partitions. For example, the `orderTotal < minSpend` branch runs only with `orderTotal = 0`, lacking near-boundary checks. Branch coverage can still read 100% while boundary coverage is missing.

Cross-reference across dimensions:

| Code branch | Data partition | Boundary | Rule | Assertion |
|---|---|---|---|---|
| `minSpend` rejection branch | Below threshold | `minSpend - 1` | RULE-CPN-06 | Reject, status unchanged |
| `minSpend` acceptance branch | Meets threshold | `minSpend` | RULE-CPN-01 | Continue and redeem if other conditions pass |
| Expired branch | Coupon expired | `now = expiresAt` | RULE-CPN-05 | Reject |
| Invalid status branch | REDEEMED/REVOKED | Arithmetic N/A | RULE-CPN-04 | Reject |

This lets the team spot tests exercising branches without proving the right partitions or boundaries.

## 18. Designing tests to avoid gaps and duplication

Two tests may share identical inputs and expected results under different names. If both cover only the same target, the suite has duplication.

### Detecting gaps

- Coverage target lacks a test ID.
- New requirement has no linked test.
- An equivalence partition lacks a representative.
- A boundary lacks a check point.
- A rule lacks tests and has no infeasible explanation.
- A modeled transition has never executed.
- An important branch remains uncovered.
- An error state lacks assertions.

### Detecting duplication

- Two tests have identical data, actions, and assertions.
- Differently named tests trigger the exact same rule and branch.
- Multiple tests vary only fixture IDs without changing objectives.
- One test already covers the target fully while another adds no new evidence.

Duplication does not always warrant deletion. Tests may run at different test levels or verify distinct integration boundaries. Document the reason for keeping them.

## 19. Risk coverage and deciding needed test depth

Not every rule needs exhaustive combinations or tests at every level. Base test depth on:

- Impact when wrong.
- Likelihood of occurrence.
- Detectability before reaching users.
- Logic complexity.
- Number of systems or boundaries involved.
- Cost of reproduction and remediation.

### Prioritization example

| Risk ID | Risk | Impact | Recommended evidence |
|---|---|---|---|
| RISK-CPN-01 | Double coupon redemption | Revenue loss, abuse | Transition test, concurrency integration, unique constraint |
| RISK-CPN-02 | Wrong expiration timestamp | Off-policy promotion applied | Boundary test with fixed Clock |
| RISK-CPN-03 | Using another account's coupon | Data leak, abuse | Rule test, authorization integration |
| RISK-CPN-04 | Miscalculated discount amount | Wrong order total | Boundary and rule tests, arithmetic assertions |
| RISK-CPN-05 | Coupon status unchanged after success | Repeatable redemption | State transition and persistence tests |

High risks generally require multiple layers of evidence: unit tests for logic, integration tests for transactions/constraints, and regression tests for business workflows.

## 20. Using mutation testing to evaluate test quality

Mutation testing intentionally injects small source code changes, such as:

- Changing `>=` to `>`.
- Changing `&&` to `||`.
- Removing a condition.
- Altering a return branch.
- Skipping a state update.

Tests then run to check whether they catch the changes.

If mutating `orderTotal >= minSpend` to `orderTotal > minSpend` still passes the suite, exact-threshold tests may be missing or assertions too weak.

### Mutation score

\[
\text{Mutation Score} =
\frac{\text{Mutants killed}}
{\text{Evaluable mutants}} \times 100\%
\]

A mutant is killed when at least one test fails due to that change. Surviving mutants can indicate test gaps, though they may also be equivalent mutants (changes producing no observable difference) or unreachable code.

Mutation testing does not replace requirement traceability. Killing a mutant does not automatically prove every requirement is covered.

## 21. Maintaining traceability when requirements and code change

Traceability works in two directions:

- **Forward traceability:** from requirements to tests, data, results, and code.
- **Backward traceability:** from tests or code segments back to the requirements/risks explaining why they exist.

### When requirements change

1. Identify modified requirement IDs.
2. Locate related partitions, boundaries, rules, and states.
3. Find linked test cases.
4. Identify affected test data and fixtures.
5. Check assertions and expected results.
6. Identify related code branches or APIs.
7. Update tests and coverage matrices.
8. Run regressions by risk level.
9. Archive new versions and evidence.

### When code changes

- Behavior-preserving refactor: verify tests still link accurately to requirements and coverage.
- New branch added: identify new rule or error path.
- Condition changed: revisit partitions and boundaries.
- State model changed: update transition matrix.
- Persistence changed: add integration tests.
- Code removed: identify obsolete tests or requirements.

Do not use code line numbers as primary links. Use module, class, method, symbol names, or commit-level coverage reports for easier maintenance.

## 22. End-to-end traceability matrix template

A traceability table can be represented as:

| Requirement | Coverage target | Test case | Code target | Risk | Result |
|---|---|---|---|---|---|
| REQ-CPN-01 | PART-ACC-01 | TC-CPN-01 | CODE-CPN-01 true | RISK-CPN-03 | Not run |
| REQ-CPN-01 | PART-ACC-02 | TC-CPN-02 | CODE-CPN-01 false | RISK-CPN-03 | Not run |
| REQ-CPN-02 | PART-OWN-01 | TC-CPN-01 | CODE-CPN-02 true | RISK-CPN-03 | Not run |
| REQ-CPN-02 | PART-OWN-02 | TC-CPN-03 | CODE-CPN-02 false | RISK-CPN-03 | Not run |
| REQ-CPN-03 | PART-STS-01 | TC-CPN-01 | CODE-CPN-03 true | RISK-CPN-01 | Not run |
| REQ-CPN-03 | PART-STS-02 | TC-CPN-04 | CODE-CPN-03 false | RISK-CPN-01 | Not run |
| REQ-CPN-04 | BVA-AMT-02 | TC-CPN-01 | CODE-CPN-05 false | RISK-CPN-04 | Not run |
| REQ-CPN-04 | BVA-AMT-01 | TC-CPN-06 | CODE-CPN-05 true | RISK-CPN-04 | Not run |
| REQ-CPN-05 | TRANS-CPN-02 | TC-STATE-02 | CODE-CPN-06 | RISK-CPN-01 | Not run |
| REQ-CPN-07 | RULE-CPN-02 to RULE-CPN-06 | TC-CPN-02 to TC-CPN-06 | CODE-CPN-01 to CODE-CPN-05 | RISK-CPN-01 to RISK-CPN-04 | Not run |

The "Not run" status in this example underscores that designed tests are not executed tests. When run, record results per build/commit and link to logs or reports.

### Rules for updating the matrix

- One coverage target can link to multiple tests.
- One test can link to multiple coverage targets.
- Never mark a target Passed if the test has not run.
- Never mark a target Covered solely from a test name; check data and assertions.
- Record rationale for infeasible or waived targets.
- Periodically scan for orphan tests unlinked to requirements/risks.

## 23. Evaluating orphan tests and orphan requirements

An **orphan requirement** is a requirement with no linked test. It may represent a genuine gap or a requirement untestable due to environment dependencies.

An **orphan test** is a test unlinked to any requirement, risk, or technical goal. It may be obsolete, or it may guard against an operational bug never formally recorded as a requirement.

### How to handle

- For orphan requirements: identify tests to add, non-applicability conditions, or justified waivers.
- For orphan tests: trace origin, link to risks/defects, or remove once proven valueless.
- For orphan code: determine whether it is dead code or an untested region.
- For orphan coverage targets: determine whether the target is obsolete or test mappings are missing.

Do not delete a test simply because it lacks a requirement ID. First check defect history, security concerns, and operational behaviors the test may protect.

## 24. Coverage completion criteria

"100% coverage" is not always the right release criterion. Teams must define exit criteria by risk and coverage type.

Examples:

- Every critical requirement has at least one executed test.
- All important valid/invalid equivalence partitions have representatives.
- Mandatory boundaries have been tested.
- Every critical rule has a dedicated test or approved rationale.
- Every critical valid transition has been executed.
- High-risk forbidden transitions have been attempted.
- Branch coverage meets project thresholds on defined code scope.
- No unexplained high-risk branches remain.
- Failed tests have defects or risk acceptance decisions.
- Waived targets have rationale, owners, and review deadlines.

Percentage thresholds must fit the system type rather than being copied mechanically from another project. Code calculating money, access control, or transactions may need stronger evidence than a low-risk display page.

## 25. Coverage mapping process

1. **Lock scope.** Define requirements, business flows, modules, and build.
2. **Decompose requirements.** Split into testable acceptance criteria.
3. **Define partitions.** List valid, invalid, and missing/malformed data classes.
4. **Define boundaries.** Record operators, units, and just-below/at/just-above points.
5. **Build decision tables.** List conditions, rules, and actions.
6. **Build state models.** List states, events, and allowed/forbidden transitions.
7. **Define code targets.** Select statement, branch, condition, path, or data-flow metrics to track.
8. **Select test cases.** Assign data and assertions to each target.
9. **Build traceability matrix.** Connect requirements, coverage targets, tests, code, and risks.
10. **Run tests and gather evidence.** Record builds, outcomes, logs, and coverage reports.
11. **Analyze gaps.** Spot missing targets, weak tests, duplicate tests, and uncovered code.
12. **Assess risks.** Add tests or record justified waivers.
13. **Update after changes.** Run impact analysis when requirements or code change.
14. **Verify exit criteria.** Report clearly what is covered, untested, and waived.

## 26. Common mistakes

- **Using one single coverage percentage.** Fails to distinguish requirements, data, or code.
- **Counting tests instead of targets.** Many tests do not guarantee many partitions/rules are covered.
- **Testing only one value per partition.** Can miss boundaries or wrong partitioning.
- **Omitting boundary operators.** Leaves unclear whether exact thresholds pass or fail.
- **Confusing condition coverage with rule coverage.** True/false of conditions does not prove all business combinations.
- **Confusing state coverage with transition coverage.** Touching states does not prove transitions between them work.
- **Treating 100% branch coverage as sufficient.** Does not prove assertions, boundaries, or requirements.
- **Marking a test covered just because code ran.** Fails to verify expected results.
- **Ignoring uncovered branches without explanation.** Can hide bugs or dead code.
- **Using pairwise instead of critical rules.** Three-way interactions can be missed.
- **Lacking bidirectional traceability.** Unclear which tests protect requirements and which requirements lack tests.
- **Failing to update matrices after changes.** Coverage reports go stale.
- **Deleting orphan tests immediately.** May remove protections for known defects or risks.
- **Treating designed tests as executed tests.** Separate `Planned`, `Executed`, `Passed`, and `Waived`.
- **Optimizing percentages instead of reducing risk.** Leads to weak tests written merely to hit targets.

## 27. Coverage and traceability assessment checklist

- Are requirement scope and build defined?
- Are requirements split into testable acceptance criteria?
- Are valid and invalid equivalence partitions listed?
- Does each critical partition have representative data?
- Do boundaries specify operators, units, and clear expected results?
- Do decision tables list rules and actions?
- Are true/false condition values tested at an appropriate level?
- Does the state model define states, events, and valid/forbidden transitions?
- Is transition coverage distinguished from state coverage?
- Is the code coverage criterion stated: statement, branch, condition, path, or data flow?
- Does the coverage report include tool, version, commit, and source scope?
- Do assertions verify critical behaviors and side effects?
- Does each coverage target link to test cases?
- Does each test case link to requirements or risks?
- Are designed tests distinguished from executed and passing tests?
- Do gaps, exclusions, and waivers have rationale and owners?
- Are orphan tests and orphan requirements reviewed?
- Is impact analysis performed when requirements or code change?
- Are exit criteria grounded in risk and coverage type?

## 28. Conclusion

Coverage mapping is the process of connecting test models with execution evidence. Equivalence partitioning shows which input groups are represented; boundary values check where rules flip outcomes; decision tables cover condition combinations; state models test behavior across event sequences; and structural coverage shows which code was executed. Traceability ties those targets to concrete requirements, test cases, risks, and outcomes.

A good matrix reveals more than a percentage achieved. It identifies exactly which test guards which rule, which data represents which partition, which branches remain unexecuted, and which risks persist. When requirements or code change, the team can use these links to select focused regression tests and explain release confidence.

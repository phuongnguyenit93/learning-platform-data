# Dependency Relationships Making Some Logical Combinations Infeasible

When designing tests for multiple Boolean conditions, not every combination of `true` and `false` can occur in a valid system state. One condition may imply another; two conditions may be mutually exclusive; one flag may be derived from several others; or an action may be valid only after a prior event has occurred. These relationships narrow the feasible combination space.

If you assume all conditions are independent, the team can create test setups that contradict business rules, miscalculate pairwise/condition coverage denominators, or mistakenly conclude tests are missing for an unreachable combination. Conversely, if you exclude every rule-prohibited combination without checking reachability, the team can miss important negative tests at the API or other input paths.

In **VALIDATION_TESTING_TEST_DESIGN**, logical relationships must be translated into clear input conditions, expected results, and traceability links. This article explains common dependency types, how to determine the feasible combination space, and how to use them when designing tests, evaluating coverage, and checking inconsistent data.

## 1. Why Are Conditions Not Always Independent?

With `n` independent Boolean conditions, there are up to `2^n` combinations. In real systems, however, conditions often relate to one another. Examples:

- A refunded transaction must previously have had a successful payment.
- A user with effective admin privileges must be authenticated.
- A transaction cannot simultaneously have a final outcome of succeeded and a final outcome of failed.
- An `Eligible` status is computed from identity and income verification conditions.
- Approval timestamp cannot be earlier than submission timestamp.

These relationships constrain valid value sets. Generating tests by combining all values without applying constraints can produce cases that have no meaning in the business model.

### 1.1. Distinguishing Logical Combinations, Data State, and Submittable Inputs

A value set can be examined across three different scopes:

| Scope | Question | Example |
|---|---|---|
| Logical model | Which values can simultaneously be true in a valid state? | `isRefunded = true` implies `wasPaid = true` |
| Input contract | Which fields and values can clients submit? | API accepts only `paymentStatus`, not separate `isPaid` and `isFailed` flags |
| Stored / historical data | Can the system hold legacy data, inconsistent records, or out-of-order events? | Legacy record has `isRefunded = true` while missing payment history |

A combination that cannot exist in a valid logical state may still be submittable through an unvalidated API, import file, or migrated data. Therefore, determine the scope under test before deciding to exclude combinations from testing.

## 2. Types of Logical Dependency Relationships

### 2.1. Implication

The notation `A => B` means if A is true then B must be true. This is equivalent to saying the combination `A = true, B = false` is invalid in the model.

Example: `isRefunded => wasPaid` — if an order is refunded, history must contain a prior successful payment.

| A: isRefunded | B: wasPaid | Valid under A => B? |
|---|---|---|
| false | false | Yes |
| false | true | Yes |
| true | false | No |
| true | true | Yes |

Do not infer the converse `B => A`. A paid order does not mean it has been refunded. This is a common mistake when turning a one-way rule into a bidirectional relationship.

### 2.2. Mutual Exclusion

Two conditions are mutually exclusive when they cannot both be true in the same context. Common notation is `NOT (A AND B)` or `A => NOT B`.

For example, for the final outcome of a transaction, `paymentSucceeded` and `paymentFailed` cannot both be true. If the system stores state using an enum `paymentStatus`, these two flags may be derived from the same enum value.

| paymentSucceeded | paymentFailed | Valid? |
|---|---|---|
| false | false | Yes, if transaction is pending or has no final outcome yet |
| true | false | Yes |
| false | true | Yes |
| true | true | No |

Specify the exact time scope. A transaction may have failed on a previous attempt and then succeeded on a retry. Event history can contain both `PaymentFailed` and `PaymentSucceeded`; what is excluded here is both final-outcome flags being true simultaneously for the same processing attempt or current state.

### 2.3. Equivalence

Two conditions are equivalent when they always hold the same value within the model scope: `A <=> B`. Only two valid combinations exist then: both false or both true.

For example, if `isEligible` is defined precisely as `isIdentityVerified AND isIncomeVerified`, then `isEligible` is not equivalent to each input flag individually; it is a derived condition from both. Conversely, two flags `isAccountLocked` and `cannotLogin` are equivalent only if the specification confirms they always share the same value; do not assume this equivalence because a user might also fail to log in due to a wrong password or service outage.

### 2.4. Derived Condition

A derived condition is calculated from other conditions rather than entered independently. Example:

`isEligible = identityVerified AND incomeVerified`

If `isEligible` is computed by the backend, do not model it as an independent parameter in a generator. Given two inputs `identityVerified` and `incomeVerified`, `isEligible` is uniquely determined.

| identityVerified | incomeVerified | Derived isEligible | Combination Status |
|---|---|---|---|
| false | false | false | Feasible |
| false | true | false | Feasible |
| true | false | false | Feasible |
| true | true | true | Feasible |

If `isEligible` were added as an independent Boolean variable, the raw space would have `2^3 = 8` combinations. Only 4 combinations align with the derivation formula; the other four contradict the calculation rule.

### 2.5. At Least One / Exactly One (Inclusive OR / Exactly One)

A group of conditions may require at least one condition true (`A OR B`) or exactly one condition true (`A XOR B`). The two rules create different feasible spaces.

| A | B | At Least One True (A OR B) | Exactly One True (A XOR B) |
|---|---|---|---|
| false | false | No | No |
| false | true | Yes | Yes |
| true | false | Yes | Yes |
| true | true | Yes | No |

For example, users must choose at least one contact channel: email or phone. If policy requires choosing exactly one channel, selecting both is also invalid. Tests must follow the confirmed rule rather than defaulting OR to XOR.

### 2.6. Ordering and Temporal Conditions

Some dependencies are not solely Boolean relationships but also ordering between events or time values:

- `approvedAt >= submittedAt`.
- `startDate <= endDate`.
- Refunds are allowed only after successful payment.
- Case closure is allowed only after processing or rejection.
- A retry is allowed only within a specified time window from the latest failure.

When translating into tests, verify valid values, boundary values, and out-of-order values. If time zones or asynchronous clocks are involved, identify the time source and comparison logic before locking down expected results.

## 3. Modeling Constraints and Feasible Space

Before generating combinations, express dependency relationships clearly. Truth tables, Boolean expressions, constraint solvers, or rules in modeling documents can be used.

### 3.1. Example Combining Multiple Relationships

Suppose a system manages payment and refund outcomes with conditions:

- `P`: transaction paid successfully.
- `F`: transaction has a final outcome of failed.
- `R`: transaction has been refunded.
- `W`: transaction has been verified.

Illustrative rules:

1. `P AND F` cannot simultaneously be true.
2. `R => P`.
3. `P => W`.

The constraint expression can be written as:

```text
NOT (P AND F)
AND (R IMPLIES P)
AND (P IMPLIES W)
```

With four Boolean variables there are 16 raw combinations. After applying constraints, the six valid combinations are:

| P | F | R | W | Explanation |
|---|---|---|---|---|
| false | false | false | false | No outcome yet and unverified |
| false | false | false | true | Verified but no final outcome yet |
| false | true | false | false | Failed before reaching verified state |
| false | true | false | true | Verified, final outcome failed |
| true | false | false | true | Payment succeeded, not refunded |
| true | false | true | true | Payment succeeded and refunded |

Remaining combinations violate at least one constraint. Use only those six combinations for positive tests of this hypothetical model. If an input path can produce an excluded combination, test validation or data integrity separately.

### 3.2. Relationship Diagram

```mermaid
flowchart TD
    W[W: Verified] -->|required| P[P: Payment Succeeded]
    P -->|required prior| R[R: Refunded]
    P -. excludes .- F[F: Final Outcome Failed]
```

The diagram shows the main dependencies, while the constraint expression serves as the exact basis for calculating the combination space. Clarify arrow directions: `R => P` does not mean `P => R`.

### 3.3. Using Constrained Truth Tables

With few variables, enumerating a truth table enables direct review. With more variables, use combinatorial generators supporting constraints. Whichever tool is used, manually verify several cases:

- One clearly valid combination.
- One combination violating each constraint individually.
- One combination violating multiple constraints simultaneously.
- One combination at the boundary of temporal or numeric conditions.
- One combination excluded by the tool to confirm it is genuinely infeasible per contract.

An incorrect constraint model can mistakenly exclude valid tests or keep contradictory combinations. Thus, constraints must trace back to requirements and be reviewed like product logic.

## 4. Distinguishing Infeasible Combinations from Invalid-but-Submittable Combinations

This is an essential distinction during test planning.

| Group | Characteristics | How to Handle |
|---|---|---|
| Infeasible per model | Cannot be represented in a valid state or cannot be constructed via the input contract under test | Exclude from positive combination coverage denominator; record constraint and rationale |
| Invalid but submittable | Clients, APIs, imports, or external systems can send violating combinations | Create negative tests; verify rejection and zero side effects |
| Inconsistent stored data | May arise from legacy bugs, migrations, syncing, or write errors | Test integrity, detection, quarantine, or recovery per policy |
| Historical / transitional scenarios | Prior and subsequent events can make multiple flags true at different times | Model by time and history; do not apply current-state constraints to the entire event history |

For example, if an API only accepts `paymentStatus` as a single enum, it cannot simultaneously receive `isPaid=true` and `isFailed=true` because those two flags are not in the schema. Yet if the API accepts both Boolean flags, a request can send both as true. In that case, the combination is a reachable negative test and must not be dropped from the plan simply because it contradicts business logic.

### 4.1. Testing at the Exact Boundary

A UI may prevent selecting prohibited combinations, while the backend must still validate if the API receives data directly. Similarly, imported data and integrations must not be trusted implicitly just because the sender applies its own checks.

At each input boundary, ask:

- Which fields is the client actually allowed to pass?
- Which values are server-computed or read-only?
- Which constraints are enforced on the backend?
- Upon violation, what error does the system return and is data preserved intact?
- Are there other input paths that could create inconsistent data?

## 5. Designing Tests for Implication and Mutual Exclusion

For each constraint, include tests proving key valid cases plus negative tests if violating combinations are reachable.

### 5.1. Testing Implication

For `A => B`, design tests for:

- `A=false, B=false`: valid combination if no other constraints forbid it.
- `A=false, B=true`: valid combination; verify no converse inference is made.
- `A=true, B=true`: valid combination.
- `A=true, B=false`: contradictory combination; test if submittable or creatable via an input path.

Example `isRefunded => wasPaid`:

| Test ID | isRefunded | wasPaid | Scenario | Expected Result |
|---|---|---|---|---|
| IMP-01 | false | false | Unpaid | No refund details |
| IMP-02 | false | true | Paid, not refunded | Valid; refund status remains false |
| IMP-03 | true | true | Paid then refunded | Valid; refund transaction links to original payment |
| IMP-04 | true | false | Contradictory data | If submittable/importable, reject or quarantine; do not record refund as valid data |

IMP-02 is a crucial test to prevent converse inference defects: paid does not mean refunded.

### 5.2. Testing Mutual Exclusion

For `NOT (A AND B)`, test both individual states and the case where both are true if submittable. For payment outcomes:

- Succeeded true, failed false: accept success outcome.
- Failed true, succeeded false: accept failure outcome.
- Both false: accept pending state if the model allows it.
- Both true: reject contradictory payload or preserve existing data per contract.

Do not construct tests by updating two flags directly in the database if the system uses a single enum and has no path writing two flags. If the objective is testing migration or detecting corrupted data, label it explicitly as an integrity test with an intentional fixture.

## 6. Designing Tests for Derived Conditions

For `eligible = identityVerified AND incomeVerified`, tests should vary the two independent inputs and verify the derived value. Do not create three independent parameters if the API only accepts the two verification fields.

| Test ID | identityVerified | incomeVerified | Expected eligible | Objective |
|---|---|---|---|---|
| DER-01 | false | false | false | Neither condition met |
| DER-02 | false | true | false | Only income verified |
| DER-03 | true | false | false | Only identity verified |
| DER-04 | true | true | true | Both conditions met |

If the client also sends `eligible`, clarify the contract: is that field rejected as disallowed, ignored because the server always recomputes it, or accepted from an authenticated trusted source? Tests must not assume the backend trusts client-sent values.

Some systems persist derived values to optimize queries. In that case, tests must verify the stored value stays synchronized when a source condition changes. For instance, when `incomeVerified` changes from true back to false, `eligible` must be recalculated to false under current rules.

## 7. Dependencies and Combinatorial Testing

Pairwise or t-way testing reduces combination counts when many parameters exist. However, generators must understand constraints so coverage is calculated only over valid combinations that can occur.

### 7.1. Creating a Covering Set over the Feasible Space

Process:

1. List parameters and value domains.
2. Identify independent parameters, derived parameters, and constraints among parameters.
3. Classify structural constraints, business constraints, and state-based constraints.
4. Confirm constraints with requirements and business owners.
5. Generate valid combinations after applying constraints.
6. Measure pairwise/t-way coverage on remaining feasible pairs or tuples.
7. Build a separate negative suite for violated constraints that are submittable.
8. Explicitly record which combinations were excluded from the denominator and why.

Do not require a generator to cover a value pair that can never coexist in any valid state. However, maintain evidence that the constraint genuinely applies to the scope under test.

### 7.2. When a Value Pair Cannot Co-Occur

Suppose `paymentSucceeded` and `paymentFailed` are mutually exclusive. The pairwise generator does not need to generate `(true, true)` in the positive suite. Coverage is measured over pairs feasible under constraints. Reports should explicitly list excluded pairs and corresponding constraints rather than silently dropping them.

If the system accepts both flags in a request, create a negative test for `(true, true)`. Thus, the same value tuple may sit outside positive coverage while still being a required validation test case.

## 8. How Dependencies Affect Condition Coverage and MC/DC

Condition coverage requires each sub-condition to receive both true and false. MC/DC requires proving each sub-condition can independently alter the decision outcome under the applied criterion. When constraints exist between conditions, certain independence pairs may be infeasible.

For example, the decision `canUsePremiumFeature = isMember AND hasPremiumEntitlement` has two sub-conditions. Suppose the model stipulates `hasPremiumEntitlement => isMember`. When `hasPremiumEntitlement = true`, `isMember` must be true; the pair needed to prove `isMember`'s isolated effect (holding entitlement true and toggling membership from true to false) is infeasible in valid states. Conversely, you can hold `isMember = true` and vary `hasPremiumEntitlement` to test the entitlement condition's independent effect.

In this situation, do not fabricate a state with membership false yet entitlement true merely to satisfy unique-cause MC/DC. Document the constraint, verify it belongs to real requirements, and apply MC/DC evaluation consistent with project standards. If the API directly accepts both flags, keep the contradictory combination as a negative test verifying backend rejection.

When unique-cause MC/DC cannot be reached due to logical constraints:

- Document the constraint making the independence pair infeasible.
- Confirm the constraint is a real requirement, not a test-setup assumption.
- Handle infeasible conditions per project standard. Apply masking MC/DC only when the chosen standard permits it and test pairs genuinely meet that method's definition.
- Report which conditions cannot prove independence and why.
- Retain black-box tests for business behavior and negative tests for contradictory inputs if submittable.

Never claim MC/DC achieved without applying the exact definition and rules of the selected standard. Coverage reports must state calculation methods and conditions excluded due to infeasible combinations.

## 9. State and Historical Dependencies

Some relationships hold only at a specific point in time or state. For example, `paymentSucceeded` and `paymentFailed` are mutually exclusive as the final outcome of one payment attempt, yet history can record a first attempt failing and a subsequent retry succeeding.

When designing sequential tests, distinguish:

- **Current state:** conditions currently true at observation time.
- **Historical events:** what happened previously, which may no longer be the current state.
- **History-derived conditions:** such as `wasPaidBeforeRefund`, `retryCount`, or `hasPriorFailure`.
- **Temporal constraints:** ordering and intervals between events.

Example:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Failed: PaymentFailed
    Pending --> Paid: PaymentSucceeded
    Failed --> Pending: RetryAllowed
    Paid --> Refunded: RefundApproved
```

An order in the `Refunded` state must have a prior `Paid` history, though not necessarily `isPaidNow = true`. Using a single flag for both "was ever paid" and "is currently paid" easily creates contradictions in the model. Name and define variables clearly by time semantics.

## 10. Analysis and Test Design Process

1. **List conditions:** identify Boolean variables, enums, parameters, and states participating in the decision.
2. **Define semantics:** specify whether each condition refers to current state, history, permissions, input data, or a derived value.
3. **Find dependency relationships:** identify implication, mutual exclusion, equivalence, derived conditions, cardinality, and precedence.
4. **Write constraints:** turn relationships into checkable expressions; state scope and effective timing.
5. **Generate the feasible space:** build truth tables or use constraint solvers; verify boundary combinations with manual examples.
6. **Assess reachability:** determine whether contradictory combinations can be submitted via UI, API, imports, integrations, or legacy data.
7. **Design positive tests:** select representatives within the feasible space covering key conditions and interactions.
8. **Design negative/integrity tests:** test reachable contradictory combinations and inconsistent data from other input paths.
9. **Evaluate coverage:** calculate pairwise/t-way over the valid space; assess condition/MC/DC per constraints and standards.
10. **Trace and maintain:** link each constraint, excluded combination, and test to requirement IDs; update when rules change.

### 10.1. Review Checklist

- Does each condition have a clear definition and temporal scope?
- Have implication relationships been mistaken for bidirectional relationships?
- Do mutual exclusions apply to current state or also to history?
- Have derived values been mistakenly modeled as independent parameters?
- Do constraints have requirement sources and confirmed owners?
- Are excluded combinations genuinely infeasible under the contract?
- Do business-prohibited yet submittable combinations have negative tests?
- Does pairwise/t-way coverage use the proper feasible space as its denominator?
- Are condition coverage and MC/DC reported strictly per definition?
- Can legacy data, imports, and integrations create contradictory states?
- Do tests verify data, state, history, and side effects?

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming all conditions are independent | Generates contradictory combinations and unrealistic test setups | Model constraints before generating combinations |
| Reversing implication direction | Wrongly excludes valid combinations | Write `A => B` explicitly and check truth table |
| Confusing OR with XOR | Misses cases where multiple options are true or wrongly accepts invalid ones | Confirm "at least one" vs. "exactly one" policy |
| Treating derived values as independent inputs | Combination space bloats and enters inconsistent states | Compute derived values from sources or test consistency |
| Dropping all prohibited combinations from tests | Misses validation at API or import paths | Separate positive coverage from negative suites |
| Using history as current state | Wrong conclusions during retries or refunds | Separate current state, event history, and derived history |
| Forcing coverage by breaking invariants | Tests fail to reflect valid business flows | Build fixtures through valid flows or mark integrity tests separately |
| Failing to document exclusion rationale | Others cannot audit coverage denominators | Trace constraints and application scope |
| Claiming MC/DC when independence pairs are infeasible | Inaccurate coverage reporting | Choose an appropriate method and disclose constraints |

## 12. Conclusion

Dependency relationships among conditions make some Boolean combinations impossible to coexist in a valid state. Common relationships include implication, mutual exclusion, equivalence, derived conditions, cardinality, and temporal ordering. Modeling these relationships accurately defines the feasible space and avoids generating contradictory tests.

During planning, distinguish contractually infeasible combinations from business-prohibited combinations that can still be submitted. Exclude the first group from the positive coverage denominator with clear rationale; retain the second group in the negative suite to verify safe rejection. For condition coverage or MC/DC measurements, account for constraints before assessing each condition's independence. Every exclusion decision and every supplemental test must trace back to specific business rules.

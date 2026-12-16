# Testing Invariants When Enumerating Every Specific Output Is Difficult

For many features, a tester can pick a concrete input and write the corresponding expected output. For example, entering a valid student ID returns that student's profile. Yet in some problems, the space of inputs or outputs is huge, data has many combinations, or computing exact outputs upfront for every case is difficult. In those situations, writing only a fixed list of examples can miss many bugs.

A useful approach is defining **properties that must always hold** across a set of inputs or throughout state transitions, and testing those properties over many automatically generated inputs. For example, across thousands of different money transfers, the sum of two account balances must still be conserved when there are no fees; regardless of input list size or ordering, a sorted output must be ordered and preserve all elements. Teams can verify general rules without precomputing exact outputs for every dataset.

This lesson belongs to module **VALIDATION_TESTING_FUNDAMENTALS**. The module builds a foundation in software testing from distinguishing error, defect, and failure through verification, validation, test levels, and test types. Learners practice test case design, data and environment setup, choosing manual or automated testing, defect logging, and risk-based coverage evaluation. This lesson focuses on using invariants as an evaluation basis when enumerating all concrete outputs is hard, alongside property-based testing and metamorphic testing to expand defect detection.

After this lesson, learners can:

- Explain invariants and distinguish them from expected outputs for individual examples.
- Identify invariants involving data, states, relations, quantities, permissions, and transactions.
- Design property-based tests to verify properties across many automatically generated inputs.
- Build constrained generators covering valid, invalid, boundary, and rare combinations.
- Use seeds and shrinking to reproduce, minimize, and diagnose failures.
- Distinguish invariant-based testing, property-based testing, and metamorphic testing.
- Write metamorphic relations when no direct oracle exists for individual outputs.
- Combine property-based testing with example test cases, stateful testing, and risk-based testing.
- Evaluate limits of test results and report evidence accurately.

## 1. When Are Specific Outputs Hard to Determine?

Example-based testing selects specific inputs, defines expected outputs, and compares them with actual outputs. This approach is essential because business examples validate critical scenarios. However, certain situations make exhaustively listing inputs or precomputing every output impractical.

### 1.1. The Input Space Is Too Large

An API taking a list of integers can receive lists of varying lengths, positive/negative values, duplicates, and orderings. If each element has millions of possible values, combinations explode rapidly. Writing a separate test case for every combination is unrealistic.

### 1.2. Outputs Depend on Complex Computations

An optimization, scheduling, resource allocation, or distributed calculation algorithm may have multiple valid outputs. A tester can hardly specify one fixed output for every input, yet can verify conditions that every valid output must satisfy.

For example, a scheduling algorithm may pick among equally optimal schedules. Instead of requiring one rigid schedule, you can verify that no two schedules book the same room during overlapping times, all mandatory requests are scheduled, and time constraints are honored.

### 1.3. State Evolves Across Sequences of Operations

An account, inventory, or course registration system changes state after every operation. An operation's output depends on prior state and earlier operations. Writing separate cases for every operation sequence creates a massive test space.

Instead, teams can verify invariants that must hold after every operation or at the final state—such as conserved total funds, non-negative stock, or confirmed enrollments not exceeding capacity.

### 1.4. No Easy-to-Compute Oracle Exists per Output

Some features lack an easy independent reference result. For instance, large data transformation algorithms, complex parsers, or image-processing models produce outputs hard to predict exactly. Teams can still verify known properties, relations, or bounds on the output.

Here, the question shifts from "what exact value must the output equal?" to "what conditions must this output always satisfy?" or "if the input transforms in a known way, how must the output relate?"

## 2. What Is an Invariant?

An **invariant** is a condition or rule that must always hold within a defined scope and set of conditions. An invariant can apply to a single result, a state, or an entire sequence of state transitions. It usually expresses a truth the system must maintain even as specific inputs, operation order, or data change.

Examples:

- Account balance cannot be negative if the product prohibits overdrafts.
- Confirmed enrollments never exceed course capacity.
- Each `(studentId, courseId)` pair has at most one active enrollment.
- Total funds before and after transfer are conserved when no fees apply and the transaction completes.
- Sorted output is always non-decreasing and contains the exact input elements.
- Users cannot read data outside their permission scope.

An invariant requires clear scope and applicability conditions. For example, "total funds are conserved" holds only without fees, taxes, currency conversion, or concurrent unrelated transactions. Without stating conditions, tests may report false errors or miss discrepancies.

### 2.1. Invariants Differ from Example Outputs

Suppose `sort(items)` takes a list and returns a sorted list.

- Example-based test: for input `[3, 1, 2]`, expect `[1, 2, 3]`.
- Invariant-based test: for any input list, output must be non-decreasing and contain the exact input elements.

Concrete examples remain valuable because they are easy to read and check key cases. Invariants add a general rule verifiable across diverse inputs.

### 2.2. Common Categories of Invariants

| Category | Description | Example |
| --- | --- | --- |
| Data invariants | Data values and relations always satisfy constraints. | Unique identifiers; foreign keys point to existing records. |
| Quantity invariants | Totals, counts, or limits are maintained. | Confirmed registrations never exceed capacity. |
| State invariants | Only valid state transitions are allowed. | Cancelled registration never reverts to confirmed without a valid action. |
| Transaction invariants | Related updates stay consistent. | Completed transfer decreases source balance and increases target balance by equal amount. |
| Permission invariants | Actors only perform permitted actions. | Learners only read records within their own authorization scope. |
| Structural invariants | Output preserves required structure or relations. | Binary search tree satisfies ordering property at every node. |
| Temporal invariants | Time relationships must be preserved. | End timestamp is never earlier than start timestamp. |
| Resource invariants | Resources are allocated and released cleanly. | No orphaned reservations remain after transaction rollback. |

### 2.3. Precondition Invariants and Post-Operation Invariants

An invariant can describe a condition that must hold before an operation, or a condition that must continue to hold once an operation completes.

Example with money transfer:

- Preconditions: transfer amount > 0; source account exists with sufficient balance.
- Postconditions on success: source balance drops by transfer amount; target balance rises by transfer amount; sum of both balances stays unchanged if fee-free.
- Postconditions on failure: no partial update loses or creates money.

When testing, identify what qualifies as a valid state and at which moment the invariant must hold. Inside an in-flight transaction, intermediate states may not be externally observable; invariants typically must hold after commit or rollback per contract.

## 3. Property-Based Testing

**Property-based testing (PBT)** is a testing approach in which testers describe one or more general properties of a program, and a tool generates many inputs to verify those properties. Instead of writing only fixed examples, the team defines the data domain, generators, properties, and evaluation logic.

A typical PBT cycle includes:

1. Identify a behavior or rule that must hold.
2. Define the input domain and validity constraints.
3. Build generators to produce diverse cases.
4. Execute the program on each generated input.
5. Check properties on outputs or states.
6. When a failure occurs, shrink the input to find a simpler counterexample.
7. Save the seed and failing example for reproduction.

PBT does not mean feeding arbitrary random garbage and watching what happens. Generators must reflect the business domain purposefully; properties must come from confirmed requirements or principles of correctness.

### 3.1. Structure of a Property

A property typically takes the form:

> For every input `x` in domain `D` satisfying preconditions `P`, result `f(x)` must satisfy property `Q`.

Expressed formally:

\[
\forall x \in D,\quad P(x) \Rightarrow Q(x, f(x))
\]

Example with a sorting function:

- Domain `D`: all integer lists.
- Precondition `P`: list is processable input per contract.
- Property `Q1`: output is sorted in non-decreasing order.
- Property `Q2`: output contains the exact elements and multiplicities of input.
- Property `Q3`: sorting the output again leaves it unchanged.

A property must be stated clearly enough to translate into assertions. Avoid vague statements like "output looks reasonable" or "system remains stable."

### 3.2. Example: Testing a Sorting Function

Rather than listing dozens of fixed arrays, generate lists of varying lengths and values, then check properties:

```python
def check_sort_properties(sort_fn, values):
    result = sort_fn(values)

    # Property 1: output is in non-decreasing order.
    assert all(
        result[i] <= result[i + 1]
        for i in range(len(result) - 1)
    )

    # Property 2: no elements lost or duplicated.
    assert sorted(result) == sorted(values)

    # Property 3: idempotency.
    assert sort_fn(result) == result
```

This code is an illustrative example. In real tests, ensure property checks do not reuse the very algorithm under test in a way that lets the same defect appear in both implementation and oracle. For complex data types, element comparison semantics must also be defined clearly.

### 3.3. Properties Are Not Overly Broad Claims

A property may hold in one domain yet fail in another. For example, "sorting preserves relative order of equal elements" applies only if stable sort is required. "Total balance stays constant" holds only without fees, interest, taxes, rounding, or concurrent transactions. "Resending the same request causes no side effects" requires idempotency keys and contractual time windows.

Document clearly:

- Applicable data domain.
- Preconditions.
- Evaluation state or timing.
- Permitted exceptions.
- Expected outcomes and measurement method.

## 4. Designing Quality Generators

Generators determine which scenarios get tested. If a generator only produces trivial data, PBT can run thousands of iterations while missing high-risk areas.

### 4.1. Start from the Domain Model

Describe data types, limits, relationships, and constraints before building generators. For course enrollment, the domain model may include:

- Learners with account status, permissions, and prerequisite history.
- Courses with capacity, open/close windows, and status.
- Enrollments with statuses `PENDING`, `CONFIRMED`, `CANCELLED`, or `REJECTED`.
- Operation sequences such as register, cancel, retry, and resize capacity.

Do not generate purely random objects if they violate every business rule. Nonsense data gets rejected immediately at input validation, never reaching core business logic.

### 4.2. Generate Both Valid and Invalid Data

A good generator can produce both categories:

- **Valid data:** satisfies preconditions to test business flows.
- **Invalid data:** intentionally violates one or more constraints to test rejection handling.

Examples:

| Data | Generation Strategy | Goal |
| --- | --- | --- |
| Valid capacity | Integers from 1 to configured limit. | Test normal registration. |
| Full course | Capacity equals 0. | Confirm rejection and no reservation. |
| Invalid capacity | Negative values or above allowed limit. | Check input validation. |
| Learner status | Pick from valid enum values. | Check status-dependent rules. |
| Course code | Generate both existing and non-existing codes. | Check lookups and reference errors. |
| Prerequisite state | Combinations of completed, incomplete, in-progress. | Check eligibility rules. |

### 4.3. Focus on Boundary Values and Distributions

Generators should boost the likelihood of bug-prone values:

- Minimum, maximum, 0, -1, and values adjacent to limits.
- Empty lists, single-element lists, large lists, and duplicates.
- Empty strings, very long strings, Unicode, and special characters.
- Boundary dates/times, different time zones, and midnight transitions.
- Rare states or uncommon condition combinations.
- Concurrent request counts and varying completion orders.

Not every generator should use a uniform distribution. If real data clusters in one range, combine typical data with boundary and rare patterns. Record the distribution strategy to interpret results properly rather than equating high run counts with good coverage.

### 4.4. Generator Constraints and Validity

Generators should enforce or guarantee required constraints on produced data. Relying heavily on filtering discards most generated values, slowing tests or reducing diversity.

For example, instead of generating random dates and filtering out end dates before start dates, generate the start date first and then add a non-negative duration for a valid end date. To test invalid dates, build a separate generator dedicated to invalid cases.

### 4.5. Combining Generators with Example Data

Fixed test cases remain necessary for key, readable, representative scenarios. PBT complements them by expanding coverage and finding unexpected combinations. A strong strategy combines:

- Fixed examples for core rules and past defects.
- Generators covering wide data domains.
- Generators focused on boundaries and rare states.
- Stateful scenarios for operation sequences.
- Regression tests preserving every minimized failing example found.

## 5. Shrinking: Minimizing Failing Inputs

When a generator produces a large input that fails a property, it may contain much irrelevant noise. **Shrinking** is the process of finding a smaller input that still triggers the property failure. The goal is creating a simple counterexample to understand root cause and write regression tests.

For instance, a list-processing bug appears on an 80-element list with many duplicates and negative numbers. A shrinker can reduce it to three elements `[0, -1, -1]` while reproducing the failure. The smaller example quickly points the team toward duplicate or negative-number handling.

### 5.1. What Can Shrinking Reduce?

- List lengths or record counts.
- Operation counts in a state sequence.
- Numeric magnitudes or string lengths.
- Optional fields or unnecessary attributes.
- Concurrent actor counts.
- Simplifying values toward 0, 1, boundaries, or basic enum members.

### 5.2. Shrinking Does Not Always Reveal Root Cause

A smaller counterexample isolates conditions but does not automatically explain why the defect exists. Multiple minimal inputs may exist, or the shrinker may stop at a local minimum. Testers still need to analyze code, contracts, traces, and business models.

### 5.3. Preserving Shrunk Examples

When a failing input is found, save:

- Minimized input data.
- Seed and generator version.
- Violated property.
- Build, environment, and configuration.
- Reproduction steps or operation sequence.
- Expected and actual outcomes.

After fixing, turn that example into a fixed regression test or add it to a regression corpus. That ensures known bugs are not forgotten if generators or algorithms evolve.

## 6. Seeds and Reproducibility

Many PBT tools use pseudo-random number generators. A **seed** determines the generated sequence, allowing a run to be reproduced when other conditions match.

When a property fails, record the seed along with:

- Library and generator versions.
- Version of the program under test.
- Run count and data size configuration.
- Environment and relevant dependencies.
- Shrunk counterexample if provided by the tool.

Saving only the seed is sometimes insufficient. If generators, libraries, algorithms, or call orders change, the same seed can yield different data. For time-, network-, or concurrency-sensitive failures, also record environmental conditions and synchronization details.

### 6.1. Fixed Seeds vs. Varying Seeds

- **Fixed seeds:** provide repeatability in stable environments, useful for regression and investigation.
- **Varying seeds per run:** broaden data exploration, provided failing seeds are logged for reproduction.

One practice is running fixed seeds in fast CI checks while running periodic or scheduled PBT campaigns with varying seeds. On failure, capture the seed and shrunk input as a permanent regression test.

### 6.2. Do Not Mask Failures by Re-Running with Another Seed

If one seed triggers a failure, never ignore it by re-running with a new seed and reporting Pass. Save the failing run, verify reproducibility, and classify the cause. New seeds help explore further, not replace investigating known failing inputs.

## 7. Metamorphic Testing When No Direct Oracle Exists

In some problems, even given an input, knowing the exact output is hard. **Metamorphic testing** solves the oracle problem by specifying relationships across multiple executions. Transforming an input by a known rule must transform the output according to a known relation.

That relationship is called a **metamorphic relation**. It need not give exact outputs, yet defines how outputs relate to one another.

### 7.1. Search Example

Suppose `search(items, key)` returns matching items. You can define:

- Adding an item guaranteed not to match the key leaves the result set unchanged.
- Adding an item matching the key ensures the result includes that item.
- Changing input ordering alone when output order is unspecified preserves an equivalent result set.

The team does not need to prewrite full results for every list—only compare original and transformed run outputs against the right relation.

### 7.2. Sorting Example

For a list `x`:

- Sorting `x` and sorting a permutation of `x` must yield equivalent outputs if sorting depends solely on values.
- Sorting an already sorted output leaves it unchanged.
- Appending an element larger than all existing elements places it at the end in ascending order.

Adjust these relations if the contract mandates stable sorting or special tie-breaking rules.

### 7.3. Pagination Example

Suppose an API returns stably ordered, paginated lists. Under the same data snapshot, filters, and sort criteria:

- Concatenating pages in order equals the full unpaginated list.
- No record is duplicated or omitted across pages.
- Changing page size does not alter the overall set of records.

The "same snapshot" condition is crucial. If data mutates between requests, outputs may legitimately shift per system pagination semantics. Tests must control or specify this condition.

### 7.4. Data Transformation Example

An encode/decode pair may satisfy:

\[
decode(encode(x)) = x
\]

This holds only across the codec's supported data domain and when the design is lossless. If transformations normalize or round values, the right relation may be equivalence up to a defined standard rather than strict equality.

### 7.5. Data Aggregation Example

Suppose a sum function accepts a list of numbers. You can check:

\[
sum(A \mathbin{+!!+} B) = sum(A) + sum(B)
\]

where `++` denotes list concatenation. This relation requires checking numeric types, overflow, floating-point precision, and rounding rules. For floating-point numbers, comparisons may require an allowed tolerance.

### 7.6. Distinguishing Metamorphic Relations from Invariants

An invariant typically checks a condition on a single output or state, or maintained across operation sequences. A metamorphic relation compares outputs across runs with related inputs.

Both complement one another. For example, for sorting:

- Invariant: output is always non-decreasing and preserves the input multiset.
- Metamorphic relation: permuting input does not alter sorted output by value.

## 8. Testing Invariants in Stateful Systems

For stateful systems, checking a single operation's output may fall short. Verify that invariants hold across sequences of valid operations as well as failed operations.

### 8.1. State Model and Operations

For course enrollment, state includes:

- Course: max capacity, remaining seats, and open/closed status.
- Learner: account status and prerequisites.
- Enrollment: `PENDING`, `CONFIRMED`, `CANCELLED`, `REJECTED`.

Operations may include `register`, `cancel`, `reopen`, `close`, and `retryRequest`. Generators produce sequences of valid or intentionally invalid operations. After each operation, tests check invariants.

### 8.2. Enrollment Invariant Examples

Assuming processing has completed and data is read from a consistent source:

- `CONFIRMED` enrollments never exceed capacity.
- Each learner has at most one active enrollment per course.
- Learners lacking prerequisites hold no confirmed enrollment.
- A cancelled enrollment occupies no seat if policy releases seats on cancel.
- Retrying the same logical request causes no duplicate side effects if contract guarantees idempotency.

Do not apply an invariant outside its conditions. Inside an uncommitted transaction or an eventually consistent system, transient states may differ from steady state. Specify observation timing and promised consistency guarantees.

### 8.3. Stateful Property-Based Testing

Some tools generate command sequences rather than single inputs. An approach may include:

1. Build a simple model representing expected state.
2. Generate command sequences such as register, cancel, retry, close course.
3. Execute commands against the real system or component under test.
4. Update the model per confirmed rules.
5. Compare system state against the model and verify invariants.
6. On failure, shrink the command sequence to find the minimal failing sequence.

For example, a 40-step sequence might shrink to `register(A)`, `cancel(A)`, `retryCancel(A)` and still cause the system to free two seats instead of one. The minimal sequence pinpoints a duplicate-cancellation bug.

### 8.4. Separating Model and Implementation

Reference models should be independent enough not to share implementation bugs. If the model copies production logic verbatim, both can fail together while tests pass. Build models from confirmed business rules, simplify intentionally, and review assumptions.

## 9. Writing Meaningful Properties and Avoiding Weak Assertions

PBT is only as good as its properties. Even a diverse generator accomplishes little if assertions fail to catch wrong behavior.

### 9.1. Start from Verifiable Rules

A property should have:

- A clear, unambiguous statement.
- A defined input domain.
- Preconditions and exceptions.
- Evaluation timing.
- Independent measurement or assertion logic.
- Business or technical rationale explaining why it must hold.

### 9.2. Avoid Trivial or Logic-Duplicating Properties

For example, checking `result == function(input)` where `result` comes from the same function is meaningless. Validating implementation outputs with a helper sharing the same defect also lacks an independent oracle.

For complex calculations, look for independent properties such as sum conservation, bounds, monotonicity, or relationships to simpler base cases. Review properties with domain experts.

### 9.3. Avoid False Assumptions of Commutativity or Associativity

Not every operation can be reordered. Subtraction is not commutative; string concatenation can depend on order; state updates may not commute; floating-point math can vary due to rounding errors.

Before using a metamorphic relation like "input permutation preserves output," confirm the contract truly guarantees order independence.

### 9.4. Specify Numeric Precision

For floating-point values, exact equality may fail due to representation error. Use tolerances grounded in requirements, units, and value ranges. For currency, prefer decimal types or integers in minor units when architecture and business rules allow.

## 10. Running and Evaluating PBT Results

PBT can run in unit tests, component tests, integration tests, or dedicated campaigns. Teams must balance exploration depth against runtime and reproducibility.

### 10.1. Run Count Does Not Equal Full Coverage

Running 10,000 inputs does not guarantee every branch or critical combination was hit. Effectiveness depends on:

- Whether generators cover the right domain and diversity.
- Whether boundaries and rare scenarios are prioritized.
- Whether properties are strong enough to catch defects.
- Whether key states and operation sequences are covered.
- Whether iteration counts and sampling strategies fit.

Track generated data types, input partitions, states, branches, or key characteristics covered. Generators can incorporate coverage feedback, though code coverage never substitutes for property correctness.

### 10.2. Tiered Execution

A practical strategy may include:

- **Per commit:** fast core properties, fixed seeds, moderate size bounds.
- **In pull requests or extended pipelines:** broader cases, boundary values, and key stateful tests.
- **Scheduled or pre-release:** longer campaigns with varied seeds, configurations, and platforms.
- **After defects:** add shrunk counterexamples to permanent regression suites.

Report execution tiers clearly so readers know what a quick CI run verified versus extended campaigns.

### 10.3. Status and Evidence

When a property fails, record:

- Property name and version.
- Seed, iteration count, and generator configuration.
- Initial input and shrunk input.
- Build, environment, and dependencies.
- Actual outcome, expected condition, and violated assertion.
- Relevant traces or logs.
- Reproduction rate and reproduction steps.

If a failure does not reproduce on re-run, never delete the original failure record. It may depend on seed, timing, environment, or shared state.

## 11. Combining Invariants with Other Testing Techniques

Invariant-based testing and PBT do not replace foundational techniques. They complement example test cases, requirement-based testing, structural testing, and exploratory testing.

### 11.1. With Equivalence Partitioning and Boundary Value Analysis

Equivalence partitioning divides domains into similarly behaving groups; boundary analysis focuses on edges. Generators can weight partitions and boundaries rather than sampling purely uniformly.

For example, for course capacity, generators should emphasize negative values, 0, 1, maximum capacity, and just above maximum alongside typical values.

### 11.2. With Decision Tables and State Transitions

Decision tables clarify condition combinations and actions. State models help generate operation sequences and check invariants after every transition. Both techniques inform structured generators and sound properties.

### 11.3. With Regression Testing

Every failure uncovered by PBT should be analyzed, minimized, and saved as a regression test where feasible. General properties keep exploring new territory; regression examples lock down known past defects.

### 11.4. With Exploratory Testing

Testers can use insights from PBT failures to pose new questions, test hypotheses, and expand input domains. Conversely, findings from exploratory testing often inspire broader general properties.

## 12. Practical Example: Invariants in Money Transfer

Suppose a money-transfer service operates between two accounts in the same currency. When a transaction succeeds without fees, the sum of the two account balances must be conserved.

### 12.1. Defining Rules

With initial balances `A` and `B`, and transfer amount `t`:

- `t > 0`.
- `A >= t` if overdrafts are disallowed.
- After successful transaction: `A' = A - t` and `B' = B + t`.
- Sum conserved: `A' + B' = A + B`.
- After failed transaction: no partial balance changes.

Rules must adjust if fees, limits, rounding, account locks, or multi-currency handling exist.

### 12.2. Generating Data

Generators can produce:

- Non-negative balances within allowed bounds.
- Amounts equal to 1 minor unit, equal to full balance, and exceeding balance.
- Distinct accounts as well as identical source/target accounts.
- Locked or non-existent accounts.
- Sequential and concurrent transactions.

### 12.3. Properties to Check

- Valid transactions succeed and total balance is conserved.
- Source balance remains non-negative if overdrafts are disallowed.
- Failed transactions cause no partial balance mutations.
- Transaction IDs are unique and retries cause no duplicates per idempotency contract.
- Debit and credit ledger entries match.

### 12.4. Shrinking and Regression

If a property finds total balance is not conserved after 25 transactions, the shrinker can reduce transaction counts and amounts to find a minimal sequence. A minimal case might show the bug happens only when transferring the entire balance and retrying after timeout. After fixing, save that minimal sequence as a regression test while keeping the general property active.

## 13. Practical Example: Invariants in Course Registration

A platform offers courses with limited capacity and concurrent learner requests.

### 13.1. Defining Invariants

Suppose business policy states:

- Only learners meeting prerequisites with active accounts may enroll.
- A learner holds at most one active enrollment per course.
- Confirmed enrollments never exceed course capacity.
- Successful cancellation frees exactly one seat.
- Re-sending the same logical request creates no duplicate side effects.

### 13.2. Generating Operation Sequences

Generators can emit commands:

- Create learner and course.
- Enroll a learner.
- Resend request.
- Cancel enrollment.
- Close or open enrollment.
- Adjust capacity per permissions.
- Send two concurrent requests.

A simple model tracks seats, learner statuses, and enrollments. After each command, compare the model against the system and verify invariants.

### 13.3. Priority Scenarios

- Capacity of 0, 1, and maximum limit.
- Single learner sending multiple requests.
- Multiple learners competing for the last seat.
- Cancelling a confirmed enrollment and re-enrolling.
- Retrying a cancellation operation.
- Closing a course while requests are in flight.
- Timeout after server commit before client receives response.

### 13.4. Evaluating Results

Do not check only individual request responses. Once operations finish, query consistent state and verify confirmed count, seat counts, uniqueness, and event history. If the system is eventually consistent, specify waiting windows and stability criteria before evaluating invariants.

## 14. Common Mistakes

- **Writing overly vague invariants:** omitting domain, preconditions, or evaluation timing.
- **Confusing an invariant with a single example:** checking a few fixed inputs and assuming the general rule is proven.
- **Domain-blind generators:** creating mostly invalid noise that never reaches core logic.
- **Generating only happy-path data:** skipping boundaries, rare states, and high-risk combinations.
- **Weak or non-independent properties:** implementation and oracle share the exact same bug.
- **Not saving seeds:** making random failures impossible to reproduce.
- **Not shrinking:** leaving oversized inputs that hinder investigation.
- **Treating shrinking as root cause:** minimal counterexamples only isolate; analysis is still required.
- **Wrong metamorphic relations:** assuming commutativity, monotonicity, or conservation unsupported by contract.
- **Ignoring numeric precision:** comparing floats for exact equality or picking ungrounded tolerances.
- **Running many iterations without tracking distributions:** large counts create false confidence in coverage.
- **Saving only final outcomes:** losing first attempts or retried failures.
- **Failing to turn failures into regression tests:** discovered bugs can resurface.
- **Ignoring consistency boundaries:** checking invariants too early in async systems and misdiagnosing failures.

## 15. Checklist for Invariant-Based Test Design

### Defining Properties

- [ ] Invariant is clearly stated with business or technical grounding.
- [ ] Input domain, preconditions, and exceptions are defined.
- [ ] Evaluation timing and system state are explicitly stated.
- [ ] Assertions can detect wrong behavior without duplicating implementation logic.
- [ ] Metamorphic relations (if used) are verified against the contract.

### Generators and Execution

- [ ] Generators intentionally produce both valid and invalid inputs.
- [ ] Boundary values, empty inputs, duplicates, and rare states are covered.
- [ ] Generator constraints do not accidentally discard most inputs.
- [ ] Seeds, iteration counts, configuration, and versions are recorded.
- [ ] Shrinking produces small, understandable counterexamples on failure.
- [ ] Tests are repeatable and isolated from leftover state.

### Results and Maintenance

- [ ] First failures are preserved, not hidden by retries.
- [ ] Shrunk examples are saved as regression tests where appropriate.
- [ ] Data and risk coverage are assessed beyond raw iteration counts.
- [ ] Limitations of oracles, generators, and environments are documented.
- [ ] Properties are updated when requirements or business rules change.

## Conclusion

When enumerating or precomputing every concrete output is infeasible, teams can verify properties that must always hold instead of relying purely on individual examples. Invariants state conditions preserved over outputs or states; property-based testing generates diverse inputs to check them; shrinking isolates minimal failures; seeds enable reproduction; and metamorphic testing verifies cross-run relations when direct oracles are unavailable. These techniques succeed when properties rest on real rules, generators mirror the domain, execution conditions are controlled, and evidence is thoroughly preserved. They complement concrete test cases and risk-based testing to uncover subtle defects across large data spaces and stateful sequences.

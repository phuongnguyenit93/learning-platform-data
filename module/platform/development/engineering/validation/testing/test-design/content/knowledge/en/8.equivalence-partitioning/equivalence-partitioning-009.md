# Limitations of Partitioning When Behavior Differs Inside a Partition

In **VALIDATION_TESTING_TEST_DESIGN**, equivalence partitioning reduces the number of tests by dividing the input domain into groups in which values within the same group are expected to be processed according to the same rule. Teams can pick one or several representative values instead of testing every value. This approach works well when partitions are accurately defined around the behavior under test.

Limitations arise when a partition is constructed solely from the form or value of a single input, while actual outcomes also depend on state, permissions, related data, timing, configuration, or another condition. In such cases, values within the same partition appear equivalent yet lead to different behaviors. A representative test may PASS while other cases inside the partition still contain defects.

The core point is that **equivalence must be evaluated by behavior and within a defined context**. If changing context alters the expected outcome, the team needs to refine the partition or model the additional relevant condition dimensions.

## 1. What Assumption Does Equivalence Partitioning Rely On?

Equivalence partitioning divides the input domain into partitions so that values within a partition are expected to be processed equivalently with respect to the test objective. Partitions typically consist of:

- **Valid partition:** values satisfying input conditions that can be processed along the corresponding business flow.
- **Invalid partition:** values violating one or more validation rules or input conditions.

For example, if a quantity field only accepts positive integers from 1 to 10, three basic partitions can be created:

| Partition | Value domain | Expected behavior |
|---|---|---|
| Invalid low | Less than 1 | Reject per validation rule |
| Valid | From 1 to 10 | Accept quantity data |
| Invalid high | Greater than 10 | Reject per validation rule |

Within each partition, the team picks representative values to test the rule. However, this assumption holds only if values inside the partition are truly equivalent for the objective under consideration. If values 1 and 10 trigger different business rules, or outcomes also depend on inventory, the initial valid partition must be reconsidered.

### Behavioral Equivalence Does Not Mean Identical Output

Two values can produce different output data yet still be equivalent in processing rule. For example, two different product codes are both accepted, each creating a corresponding line item. The code values and response payloads differ, yet both traverse the same valid-product acceptance rule.

Conversely, two values sharing the same format or falling inside the same numeric range may not be equivalent if one is accepted while the other is rejected due to state or business conditions. Compare behaviors meaningful to the test: accept/reject decision, error code, state, persisted data, and side effects.

## 2. Why Can a Partition Contain Multiple Behaviors?

A partition is often created by looking at a single input field in isolation. However, systems typically decide based on multiple factors. A value can be syntactically valid yet business-invalid in context.

Context dimensions commonly overlooked:

- **Object state:** account active, locked, or closed; order pending or completed.
- **Permissions and roles:** the same request submitted by users with different roles may yield different results.
- **Related data:** whether an email already exists, whether an item is in stock, whether balance is sufficient.
- **Time:** whether a code is still valid or expired; whether a transaction arrives before or after cut-off time.
- **Configuration:** whether a feature flag is enabled or disabled, policies applied by environment or customer tier.
- **Input interactions:** an individually valid value combined with another value violates a rule.
- **History and usage counts:** daily limits, attempt counts, promo code usage counts.
- **Event source and order:** the same payload arriving in a different state or submitted repeatedly.

Therefore, a partition cannot be concluded to be homogeneous merely because values share the same data type, format, numeric range, or syntactic validation outcome.

## 3. Example: Valid Email Yet Different Registration Outcomes

Suppose a registration requirement states:

- Email must be well-formed.
- If the email is unused, the system creates an account in pending-verification status.
- If the email is already in use, the system rejects duplicate account creation per published policy.

If partitioning only by format, the team might create:

| Input partition | Example |
|---|---|
| Malformed email | `user@` |
| Well-formed email | `user@example.test` |

The well-formed email partition actually contains two behaviors:

| Well-formed email | Initial data state | Expected behavior |
|---|---|---|
| Not yet existing | No account uses this email | Create account pending verification |
| Already existing | An account already uses this email | Reject duplicate account creation per contract |

A test using only a new email does not represent the already-existing email case. Partitioning must consider both input and data context:

| Refined behavioral partition | Email condition | Initial state | Behavior |
|---|---|---|---|
| EP-EMAIL-01 | Malformed | Any | Reject validation |
| EP-EMAIL-02 | Well-formed | Unused | Create account pending verification |
| EP-EMAIL-03 | Well-formed | Already in use | Reject per duplicate account policy |

The initial partition is not necessarily "wrong" when used to test email syntax. It is simply insufficient to represent the full behavior of the registration workflow. Clarify the objective: testing format validation or testing business outcomes of the registration flow.

## 4. Example: Valid Amount Dependent on Account Context

Suppose a withdrawal feature accepts positive amounts. The team partitions all amounts from 1 to the transaction limit as one valid partition. However, the transaction also depends on:

- Whether the account is active.
- Whether available balance is sufficient.
- Whether remaining daily limit is sufficient.
- Whether the transaction is blocked by risk-control rules.

The exact same amount of 500,000 VND may be accepted on account A yet rejected on account B because available balance or remaining limit differs. The monetary input is identical, yet the initial state is not.

| Amount | Account | Available balance | Remaining limit | Result |
|---:|---|---:|---:|---|
| 500,000 | Active | 1,000,000 | 700,000 | Accept if other conditions are met |
| 500,000 | Active | 300,000 | 700,000 | Reject due to insufficient balance |
| 500,000 | Active | 1,000,000 | 200,000 | Reject for exceeding remaining limit |
| 500,000 | Locked | 1,000,000 | 700,000 | Reject due to account status |

If a test merely states "amount belongs to valid partition", readers do not know what balance, limit, and account status to prepare. Test cases must state these conditions in preconditions and initial state, or partition them into independent dimensions.

## 5. Identifying Non-Homogeneous Partitions

A partition may contain multiple behaviors if any of these signs appear:

1. Within the same partition, some values are accepted while others are rejected in the same context.
2. Within the same partition and same acceptance decision, error codes, states, or side effects differ significantly per the contract.
3. Outcomes change when state, permissions, background data, or timing changes.
4. A representative test PASSES, yet defect history shows other cases in the partition have failed.
5. Business rules contain secondary conditions, yet the partitioning table considers only one field.
6. Tests cover only typical values without trying contexts capable of flipping decisions.
7. Test authors cannot explain why all values in the partition are expected to be handled identically.

### Questions to Check Homogeneity

For each partition, ask:

- If one representative value is replaced with another in the same partition, is the business outcome still equivalent?
- Does the answer change if the input stays fixed while state or related data changes?
- Is there any condition in requirements that sends part of the partition down a different branch?
- Is there any side effect occurring only for a subgroup?
- Could the current test PASS even if a subgroup is mishandled?

If answers indicate significant differences, split the partition or explicitly specify the context conditions to hold fixed when choosing representatives.

## 6. Refining Partitions by Rules and Context

When a non-homogeneous partition is detected, do not split arbitrarily by individual values. Find the condition in requirements that creates behavioral differences.

Refinement process:

1. **Identify test objective.** Clarify whether testing syntax, business rules, state, or end-to-end flow.
2. **Record initial partition.** State value domain and why values were considered equivalent.
3. **List relevant context.** Identify states, permissions, background data, timing, and configuration that can change outcomes.
4. **Cross-check with rules.** Find conditions or decision branches separating cases.
5. **Split by behavior.** Create sub-partitions so each has one clear expected behavior in a defined context.
6. **Select representatives.** Pick representative values for each sub-partition and add boundary values when needed.
7. **Check interactions.** Determine whether condition dimensions interact or can be tested independently.
8. **Assess risk.** Add cases with high impact, defect history, or high probability.
9. **Traceability.** Link sub-partitions and test cases back to the requirement or rule creating the difference.

Diagram:

~~~mermaid
flowchart TD
    A[Select input and test objective] --> B[Create initial equivalence partitions]
    B --> C[Verify behavior within partition]
    C --> D{All cases share same behavior?}
    D -- Yes --> E[Select representative values]
    D -- No --> F[Find condition changing behavior]
    F --> G[Split partition by rule or context]
    G --> C
    E --> H[Add boundaries and risk cases]
    H --> I[Write tests and trace requirements]
~~~

## 7. Using Decision Tables When Multiple Conditions Interact

When behavior depends on multiple conditions, a decision table clarifies combinations and outcomes instead of creating a single partition for each isolated field.

Withdrawal example:

| Account active | Sufficient balance | Sufficient daily limit | Result |
|---|---|---|---|
| Yes | Yes | Yes | Accept |
| Yes | No | Yes | Reject due to balance |
| Yes | Yes | No | Reject due to limit |
| No | Not applicable | Not applicable | Reject due to inactive account |

A full table may contain more combinations. Use business rules to eliminate impossible or meaningless combinations. Do not merge rows if they yield different outcomes, error codes, states, or side effects per the contract.

If a condition can affect the decision independently, tests must demonstrate it. For instance, when testing daily limit, keep account active and balance sufficient to isolate the limit condition. When testing balance, hold other conditions valid.

## 8. Combining Partitioning with Boundary Values

Equivalence partitioning selects representative groups; boundary value analysis focuses on regions near where behavior changes. The two techniques complement each other.

Suppose line-item quantity allows 1 to 10, yet must also be less than or equal to available stock. Partitions by input domain can be:

- Less than 1.
- From 1 to 10.
- Greater than 10.

However, within the valid partition 1 to 10, outcomes also depend on inventory. If stock is 4, quantities 3 and 4 may be accepted, while 5 is rejected. Therefore, boundaries relative to stock must also be examined:

| Condition | Representative value |
|---|---|
| Quantity below lower bound | 0 |
| Valid lower bound | 1 |
| Mid-domain value | 5 |
| Valid upper bound | 10 |
| Above upper bound | 11 |
| Relative to available stock of 4 | 3, 4, 5 |

Running every combination across all boundaries is not always necessary. Identify which boundaries attach to distinct rules and select tests based on risk. If stock can change concurrently, add concurrency scenarios rather than testing only a static snapshot.

## 9. When to Split Partitions, When to Keep Partitions?

Split partitions when there is evidence that a subgroup follows a different rule or behavior. Keep partitions when differences do not affect the objective, required outcomes, or risks under test.

| Situation | Suggested decision | Rationale |
|---|---|---|
| Two valid emails with different domains handled by the same rule | Can keep in same partition | Domain name does not alter behavior per requirement |
| Existing valid email vs. non-existent valid email | Split partitions | One creates an account, the other is rejected |
| Two different product codes both active for sale with same pricing rule | Can keep in same partition | Identifiers differ yet behavior is equivalent |
| Active product vs. discontinued product | Split partitions | Acceptance rules differ |
| Two different amounts both within valid domain, same account conditions, no secondary rules | Can keep in same partition | Same business decision in fixed context |
| Same amount yet different limits or balances | Split by context | Outcome depends on account state |
| Two error types both rejected yet contract specifies different error codes | Split if error code is in test scope | Observable expected results differ |

Do not split partitions merely because values differ. Likewise, do not merge partitions merely because every case shares a generic "unsuccessful" result; error codes, states, modified data, and side effects can differ significantly.

## 10. Avoiding Combinatorial Explosion

Adding multiple context dimensions can cause combinations to grow quickly. With 4 conditions of 2 values each, full combinations reach 16. With more fields, testing all combinations becomes infeasible.

To control test count:

- **Separate objectives:** test one rule or condition at a time when isolating root causes.
- **Use collapsed decision tables:** eliminate impossible combinations or those producing identical behavior per confirmed rules.
- **Hold other conditions fixed:** when verifying one dimension, set remaining dimensions to controlled states.
- **Use pairwise or combinatorial testing:** when risk lies primarily in pairwise interactions without needing full combinations.
- **Test full critical combinations:** for access control, financial transactions, data safety, or high-impact conditions.
- **Prioritize by risk:** choose combinations with high probability, impact, or defect history.

Pairwise does not guarantee detecting defects that arise only when three or more conditions combine. If a requirement has a multi-component AND condition or high risk, add required combinations instead of relying purely on pairwise.

## 11. From Refined Partitions to Test Cases

Each partition needs an ID, domain description, context conditions, expected behavior, and representative test cases. A traceability structure can use:

| Field | Content |
|---|---|
| Class ID | Equivalence partition ID |
| Input domain | Values or conditions belonging to the partition |
| Fixed context | States, permissions, configuration, and related data |
| Source rule | Requirement or business rule |
| Expected behavior | Decision, response, state, and side effects |
| Representative value | Concrete data chosen |
| Test ID | Test case ID testing the partition |
| Selection rationale | Representative, boundary, risk, or defect history |

Account registration example:

~~~text
Class ID: EP-EMAIL-02
Input domain:
  Well-formed email.
Context:
  Email not yet used; registration system enabled.
Rule:
  REQ-REG-01
Expected behavior:
  Create account in PENDING_VERIFICATION status.
Representative value:
  user.new@example.test
Test ID:
  TC-REG-004
~~~

Counterpart partition:

~~~text
Class ID: EP-EMAIL-03
Input domain:
  Well-formed email.
Context:
  Email already belongs to an existing account.
Rule:
  REQ-REG-02
Expected behavior:
  Reject duplicate account creation per contract.
  Existing account remains unchanged.
Test ID:
  TC-REG-005
~~~

Requirement IDs and test IDs in examples are illustrative only. In real projects, use agreed-upon IDs and sources.

## 12. Common Mistakes

1. **Partitioning solely by data type.** Two strings with the same format can have different states or ownership.
2. **Treating syntactic validity as business validity.** A well-formed email may already exist; a positive amount may still exceed balance.
3. **Ignoring context.** Failing to record object state, permissions, timing, or background data renders tests non-reproducible.
4. **Picking one representative and over-generalizing.** One PASS value does not prove every value in the partition is handled properly.
5. **Lumping different errors into one rejection partition.** Error codes, states, and side effects may need separate verification.
6. **Splitting partitions arbitrarily.** Dividing by every individual value without behavioral difference increases tests without meaningful coverage.
7. **Ignoring interactions between conditions.** Individual dimensions may be valid yet combine into a different branch.
8. **Testing only mid-domain values.** Bugs may lurk at boundaries or secondary conditions like limits, timing, and stock.
9. **Using pairwise for every risk.** Some rules require multi-dimensional combinations or full decision-branch testing.
10. **Failing to update partitions when requirements change.** Old partitions may no longer be homogeneous under new rules.

## 13. Checklist for Evaluating an Equivalence Partition

- [ ] Test objective and behaviors to compare are defined.
- [ ] Partition value domain is grounded in requirements or rules.
- [ ] Context conditions capable of changing behavior are identified.
- [ ] Values in the partition have equivalent expected behavior when context is held fixed.
- [ ] Differences in error codes, states, and side effects are examined.
- [ ] Appropriate representative values and boundary values exist.
- [ ] High-risk interactions are tested via suitable combinations.
- [ ] Partition count is not inflated merely because values differ in form.
- [ ] Each partition links to requirements and test cases.
- [ ] Rationale for merging or splitting partitions can be explained and reviewed.

## 14. Practice Exercise

A system allows file uploads with size limits from 1 KB to 10 MB. The file must also be of a supported type, the user must have upload permission, and the target folder must not be locked.

Perform the following:

1. Create initial partitions based solely on file size.
2. Explain why the valid-size partition can contain multiple behaviors when file type or user permissions change.
3. Create additional partitions or context dimensions for file type, permissions, and folder status.
4. Use a decision table to select key acceptance and rejection combinations.
5. Select boundary values 0 KB, 1 KB, 10 MB, and greater than 10 MB according to the specified size representation.
6. Write test cases for a file with valid size yet unsupported type, and a valid file in a locked folder.
7. Choose high-risk combinations requiring full testing; explain when pairwise can be used.

**Self-assessment criteria:** Each partition has clear expected behavior within a defined context; cases are not merged merely due to identical size; excessive arbitrary partitions are avoided; representative values, boundaries, and risk combinations trace back to requirements.

Equivalence partitioning is a test selection technique grounded in the assumption that values in a group are processed similarly. When teams examine both context and conditions that alter behavior, partitions reflect rules more accurately. Justified refinement, combined with decision tables, boundary values, and risk-based prioritization, increases defect detection without generating unnecessary tests.

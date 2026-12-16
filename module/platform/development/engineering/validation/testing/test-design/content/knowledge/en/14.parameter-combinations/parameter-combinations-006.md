# Distinguishing Invalid Combinations from Error Scenarios to Test

When designing tests for multiple parameters, not every combination of values represents a valid input case. Some combinations cannot occur under the data model; some combinations can be submitted by users yet are prohibited by business rules; and some inputs are completely valid yet the system can still fail while processing them. Lumping all three categories into a single combination set makes teams likely to mis-exclude scenarios needing verification or compute coverage inaccurately.

For example, a delivery service supports express delivery only in urban areas. The combination `region = remote` and `method = express` may be hidden by the UI, yet a user can still send it directly via API. This is a reachable input that must be tested for proper system rejection. Meanwhile, if `hasCoupon` is always derived by the system from `couponCode`, creating two independent parameters with `hasCoupon = false` and `couponCode = "SAVE10"` may merely be a combination that does not exist in the input contract. Another case is when a user submits a valid combination yet the payment gateway times out; this is a processing error scenario, not an invalid parameter combination.

Within **VALIDATION_TESTING_TEST_DESIGN**, the objective is to turn requirements and business rules into test cases with clear inputs, expected outcomes, and traceability. This lesson helps classify combinations, determine which belong in the valid combination coverage set, which must be retained as negative tests, and which should be verified as runtime error scenarios.

## 1. Distinguishing the Concepts

| Concept | Meaning | Example |
|---|---|---|
| Parameter | Input factor or configuration that can take different values | Delivery region, customer type, payment method |
| Parameter value | A specific value of a parameter | `REMOTE`, `MEMBER`, `BANK_TRANSFER` |
| Parameter combination | A tuple of values chosen across multiple parameters | `REMOTE + MEMBER + CARD` |
| Constraint | Rule specifying which combinations are allowed, prohibited, or impossible | Express delivery supported only in urban areas |
| Model-impossible combination | Value set unconstructible via the input contract or model under consideration | A server-derived field modeled as an independent parameter |
| Business-invalid yet submittable combination | Value set a user or external system can supply, but business rules require rejecting | Guest user selects bank transfer when policy restricts it to members |
| Error scenario | Failure or error outcome occurring during processing, potentially with valid inputs | Payment gateway times out after receiving a valid request |

The key point is **reachability**. A prohibited combination does not mean it cannot appear. If a user, API client, import file, or integrated system can send that combination to the system boundary, test how the system detects and rejects it. Only combinations truly unrepresentable or unreachable within the contract scope should be excluded from normal input test suites.

## 2. Three Categories Requiring Separate Classification

### 2.1. Combinations Impossible Under the Model or Contract

These are combinations that do not exist in the valid input space because data structures or modeling make them unconstructible. Examples:

- `customerType` is a single-valued enum field in the analyzed model, so it holds only one value at a time. If raw syntax allows a client to send duplicate JSON keys, that is a separate syntax/parsing case to test, not a valid combination of two values for the same parameter.
- `hasCoupon` is a read-only value computed by the server from `couponCode`; the client cannot pass both as two independent parameters.
- An option appears only after a prior step completes and cannot be submitted beforehand through any UI/API within test scope.

Do not include these value sets in the denominator of pairwise or t-way coverage for the valid input space, because they are not combinations producible under the model. However, if another ingestion path—such as import, sync, or migration—can create contradictory states, that path must be evaluated separately. A combination impossible at a public API may still be corrupt data appearing through another input path.

### 2.2. Combinations Prohibited by Business Rules Yet Submittable

These are value sets violating business rules that can reach the system via one or more entry points. Examples:

- Address is in a remote area yet the user submits `shippingMethod = EXPRESS`.
- A guest account submits `paymentMethod = BANK_TRANSFER`, whereas policy restricts that method to members.
- An order uses a currency unsupported for the chosen payment method.
- A record is closed yet the client sends an update request.

These cases must be tested as negative tests. Expected results must clearly state where the system rejects, which contractual error it returns, whether data remains unchanged, and which side effects must not happen. Never drop them from the entire test plan merely because they lie outside the valid combination set.

### 2.3. Valid Inputs Encountering Processing Errors

In this category, parameters satisfy schema, value domains, and business rules, yet execution hits a failure:

- Payment service times out or returns a transient error.
- Database drops connection after the request is validated.
- Inventory changes due to a concurrent transaction.
- Notification service is unavailable after the order is paid.
- System receives duplicate or delayed callbacks from a provider.

These are error scenarios or fault scenarios. Keep valid business inputs, then deliberately induce error conditions in the environment or dependencies to verify timeouts, retries, rollback/compensation, idempotency, and recovery. Do not mark a parameter combination as invalid simply because that run encountered a runtime error.

## 3. Decision Tree for Classifying a Combination

When encountering a seemingly invalid value set, answer sequentially:

1. Can the value set be represented under the input schema and contract?
2. Can any actor or input path send this value set to the system boundary?
3. If the system receives it, do business rules require accepting or rejecting it?
4. If the input is valid, can environment or dependency errors occur during processing?

```mermaid
flowchart TD
    A[Evaluate a parameter combination] --> B{Representable under the contract?}
    B -- No --> C[Model-impossible combination]
    C --> D[Exclude from positive combination coverage denominator]
    D --> E{Can another input path produce this data?}
    E -- Yes --> F[Test data integrity / corrupt data separately]
    E -- No --> G[Record constraint and exclusion reason]
    B -- Yes --> H{Permitted by business rules?}
    H -- No --> I[Negative test: send combination and verify rejection]
    H -- Yes --> J[Positive combination test]
    J --> K{Runtime error needs simulation?}
    K -- Yes --> L[Error / fault scenario with valid input]
    K -- No --> M[Complete valid combination verification]
```

This decision tree helps avoid two common mistakes: dropping a submittable input merely because business rules forbid it, and mixing external service failures into invalid parameter combination lists.

## 4. Building Parameter Models and Constraints

Before generating combinations, list parameters, value domains, and dependency rules. A constraint must be written clearly enough for others to see why a combination is kept or excluded.

Example delivery service parameters:

| Parameter | Values |
|---|---|
| `region` | `URBAN`, `REMOTE` |
| `customerType` | `GUEST`, `MEMBER` |
| `shippingMethod` | `STANDARD`, `EXPRESS` |
| `paymentMethod` | `CARD`, `BANK_TRANSFER` |
| `currency` | `VND`, `USD` |

Suppose illustrative policy specifies:

- `EXPRESS` is available only in `URBAN`.
- `BANK_TRANSFER` is available only to `MEMBER`.
- `BANK_TRANSFER` supports only `VND`.
- `CARD` supports both `VND` and `USD` in this example.
- Remaining methods and regions are permitted if other order rules are met.

Conditions can be expressed as:

```text
shippingMethod = EXPRESS  => region = URBAN
paymentMethod = BANK_TRANSFER => customerType = MEMBER
paymentMethod = BANK_TRANSFER => currency = VND
```

These expressions are testable business constraints. They do not imply violating combinations cannot appear. If the API directly accepts all five parameters, clients can submit `REMOTE + EXPRESS` or `GUEST + BANK_TRANSFER`; the system must enforce constraints at the trust boundary.

### 4.1. Structural Constraints and Business Constraints

| Constraint type | Characteristics | Handling in test design |
|---|---|---|
| Structural constraint | Determined by schema or data types | Exclude unrepresentable combinations from the model; test schema errors separately if clients can send malformed payloads |
| Dependency/derived constraint | One value is computed from another or not client-controlled | Do not model as two independent factors; verify consistency on input paths capable of writing both |
| Business constraint | Value set is submittable yet policy prohibits it | Include in negative tests and verify rejection |
| State/permission constraint | Combination depends on current state or actor | Test forbidden actions at the relevant state/role, including via API |
| Environmental constraint | Valid values dependent on services or runtime conditions | Keep valid combinations and create separate fault scenarios |

### 4.2. Hard Constraints and Conditions Needing Confirmation

A constraint should exclude combinations from positive test generation only when confirmed as contractually impossible or modeled as a mandatory condition of the valid set. If it is unclear whether a combination can enter via API, import, or integration, do not silently exclude it. Record an assumption and confirm with business or API owners.

When multiple constraints exist, check whether they conflict. For instance, if `EXPRESS` requires `URBAN` while another rule forbids `URBAN` for a customer segment, the valid set may be smaller than expected. A flawed constraint model can make test generators omit both valid combinations and key prohibited cases.

## 5. Separating Positive Test Space and Negative Test Space

A combinatorial plan should have at least two distinct sets:

- **Positive set:** combinations valid under schema and business rules. Used to verify normal processing and measure pairwise/t-way/full combination coverage over the valid space.
- **Negative set:** submittable combinations violating one or more rules. Used to verify validation, rejection responses, data integrity, and absence of side effects.

Additionally, if operational risks exist, create an **error/fault scenarios set** taking positive combinations as inputs and simulating failures during processing. All three sets have different goals and must be reported separately.

| Test set | Input | Primary goal | How measured |
|---|---|---|---|
| Positive combinations | Permitted combinations | Verify normal behavior and parameter interactions | 1-way, pairwise, t-way, or full combination on the valid set |
| Negative combinations | Submittable yet prohibited combinations | Verify system detects and rejects properly | Constraint coverage, validation branches, and error responses |
| Error/fault scenarios | Valid combinations with induced runtime faults | Verify retry, timeout, recovery, and consistency | Fault types, fault points, recovery outcomes, and side effects |

Do not merge these percentages into a single figure. "100% pairwise" on the positive set does not prove every violated constraint was tested; "100% negative rules" does not prove every valid pair was covered.

## 6. Example: Creating Test Sets for the Delivery Service

With the five parameters and constraints in Section 4, the raw combination space has `2 × 2 × 2 × 2 × 2 = 32` value tuples. After applying constraints, only valid combinations enter the positive space. Violating combinations are selectively retained in the negative suite if submittable to the system.

### 6.1. Illustrative Positive Tests

| Test ID | Region | Customer | Shipping | Payment | Currency | Expected outcome |
|---|---|---|---|---|---|---|
| POS-01 | URBAN | GUEST | STANDARD | CARD | VND | Accept if order data is valid |
| POS-02 | URBAN | MEMBER | EXPRESS | CARD | USD | Accept if gateway supports this currency |
| POS-03 | REMOTE | MEMBER | STANDARD | BANK_TRANSFER | VND | Accept per illustrative constraints |
| POS-04 | REMOTE | GUEST | STANDARD | CARD | USD | Accept if remaining conditions hold |

These four rows illustrate some valid combinations. They do not automatically prove pairwise coverage; all valid value pairs of every parameter pair must be checked in the generated or selected suite.

### 6.2. Negative Tests for Prohibited Business Combinations

| Test ID | Submitted combination | Violated rule | Expected outcome |
|---|---|---|---|
| NEG-01 | `REMOTE + EXPRESS` | Express delivery supported only in urban areas | Reject with error indicating method unavailable for region; create no shipment |
| NEG-02 | `GUEST + BANK_TRANSFER` | Bank transfer reserved for members | Reject; create no payment request |
| NEG-03 | `BANK_TRANSFER + USD` | Bank transfer supports VND only | Reject; create no transaction or implicit conversion |
| NEG-04 | `REMOTE + EXPRESS + GUEST + BANK_TRANSFER + USD` | Violates multiple constraints simultaneously | Reject per contract; verify priority rule or error list if API supports it |

NEG-01 through NEG-03 can be sent directly if the API accepts these fields. Even if the UI hides invalid choices, verify the backend does not trust UI controls exclusively. NEG-04 tests multiple violations at once; the expected result must rely on the contract regarding first error versus aggregated errors, rather than guessing ordering.

### 6.3. Error Scenarios with Valid Combinations

| Test ID | Input combination | Induced fault | Expected outcome |
|---|---|---|---|
| ERR-01 | `URBAN + MEMBER + EXPRESS + CARD + VND` | Routing service times out before confirmation | Request enters retryable or contractual error state; do not create two shipments |
| ERR-02 | `REMOTE + MEMBER + STANDARD + BANK_TRANSFER + VND` | Payment service unavailable | Do not mark payment successful; preserve retry/reconciliation capability per rules |
| ERR-03 | `URBAN + GUEST + STANDARD + CARD + VND` | Duplicate success callback arrives | Only one transaction and one order confirmation |

Here, parameters remain valid. The failure is induced in the processing environment or dependency, so tests verify fault tolerance and recovery rather than parameter combination validation.

## 7. Checking UI, API, and Other Entry Points

A combination unselectable in the UI may still be submittable via API. Therefore, define the control scope of each layer:

- **UI:** hide, disable, or explain unavailable choices to assist users.
- **API/backend:** re-validate constraints at the trust boundary; do not rely on UI prevention.
- **Import/batch:** check row-by-row or whole batch, specifying whether one invalid row aborts the entire batch.
- **Integration:** validate data from partner systems as external data, even when partners are trusted.
- **Migration/repair:** detect legacy or inconsistent data before bringing it into the current model.

For each entry point, specify which combinations are reachable and their expected results. A combination may be infeasible in the UI yet a mandatory negative test at the API. Do not use test results from one layer to conclude all other layers are protected.

## 8. Constraints and Combination Generators

Combinatorial testing tools typically support declaring parameters, value domains, and constraints to generate covering arrays. When using them, distinguish:

1. Constraints used to restrict the positive combinations set.
2. Negative data sets intentionally created to violate each constraint.
3. Fault configurations applied after choosing a valid combination.

Never feed business rejection constraints into a generator, generate only the remaining combinations, and forget to test those constraints. Doing so ensures the negative suite never reaches the validation branches needing verification.

### 8.1. Verifying the Constraint Model Itself

Before trusting generated test output, verify:

- Every parameter has the right value domain and omits no critical values.
- Every constraint has a requirement source and confirming owner.
- Constraints express conditions accurately, including implications and exceptions.
- The valid set is not unexpectedly empty.
- Known valid and violating combinations are manually spot-checked against the model.
- Negative tests still exist even though the generator excluded those combinations from the positive suite.
- Coverage ratios are calculated over the exact valid value set after applying constraints.

If a constraint is modified, re-evaluate positive combinations, negative tests, and the coverage denominator. A minor change—such as enabling a payment method for guests—can alter many valid pairs or tuples.

## 9. Selecting Negative Tests by Risk

You do not need to test every combination violating multiple constraints in every conceivable way. Prioritize combinations likely to be submitted and carrying serious consequences if mishandled.

Prioritization criteria:

- **Reachability:** can UI, API, import, or integration produce this combination?
- **Impact:** if mistakenly accepted, could it cause financial loss, data leaks, wrong deliveries, or privilege escalation?
- **Frequency:** do users frequently encounter or easily create this combination?
- **Complexity:** does the constraint have multiple conditions, time dependencies, or state dependencies?
- **Change/defect history:** was the rule recently modified or historically buggy?
- **Recoverability:** if an error occurs, can data be rolled back or reconciled?

Prioritize testing each constraint independently first to verify each rule is enforced. Then add select multi-violation combinations when error aggregation, priority ordering, or side effects pose risks. If the API supports returning multiple errors, verify the error list and field paths per contract.

## 10. Expected Results for Each Category

Expected results must reflect the scenario type accurately:

| Category | Outcomes to verify |
|---|---|
| Model-impossible combination | Exclude from normal generated test suite; record constraint and exclusion rationale. If another input path exists, create separate data-integrity tests |
| Business-prohibited yet submittable combination | Reject per contract; indicate violated rule; leave data unchanged; trigger no side effects |
| Valid combination processed normally | Correct business result; data and state stored consistently; side effects occur in exact count |
| Valid combination hitting runtime error | Contractual status/error returned; proper retry or recovery; no duplicate transactions or data loss |

Check more than HTTP status codes or messages. For mutating operations, verify post-error state, record counts, transactions, events, and side effects. An API might return a timeout error while an external service already accepted the request; tests must verify reconciliation before retrying to prevent duplicate execution.

## 11. Traceability and Coverage Reporting

Every parameter and constraint should link to a requirement or business rule. Every test should record test type, entry point, input combination, and expected outcome.

| Traceability field | Content |
|---|---|
| Test ID | Unique identifier |
| Requirement / constraint ID | Requirement or rule verified |
| Parameter set | List of parameters and specific values |
| Classification | Positive, negative, impossible-model, or error/fault scenario |
| Entry point | UI, API, import, integration, or migration |
| Preconditions | Actor, state, data, and environment configuration |
| Action / fault | Request sent or fault induced |
| Expected result | Accept, reject, error, retry, recovery, and side effects |
| Evidence | Response, stored data, events, transaction ID, or correlation logs |

When reporting coverage, state separately:

- Positive 1-way, pairwise, t-way, or full combination coverage on the valid set.
- Number of business constraints with negative tests and any missing ones.
- Excluded impossible combinations with reasons and considered entry points.
- Tested error/fault scenarios, fault types, and recovery outcomes.

For example, reporting "Pairwise positive coverage reached 100% across 18 valid combinations; 3/3 business constraints have negative tests; 2/3 fault scenarios executed" is far clearer than "combinatorial coverage 100%." Numbers should only be reported after tools or test matrices confirm them.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Removing all business-prohibited combinations from the plan | Fails to test whether system actually rejects bad input | Keep them in the negative suite if submittable |
| Assuming UI restriction secures the backend | API or import can still receive prohibited combinations | Verify constraints at every input boundary |
| Making derived fields independent parameters | Generates contradictory combinations absent from the contract | Model value sources and dependencies |
| Putting timeout errors into invalid combination lists | Confuses runtime errors with input validation errors | Keep inputs valid and simulate faults separately |
| Computing pairwise over raw combinations | Denominator includes invalid or impossible tuples | Compute coverage over the valid positive set after constraints |
| Generating only positive tests | Leaves constraint-rejection branches untested | Build targeted negative tests for each rule |
| Checking only the error response | Data or side effects may still have mutated | Verify state, records, and side effects |
| Not confirming constraints with business | Generator wrongly excludes valid combinations or keeps prohibited ones | Trace every constraint to approved requirements |
| Merging all coverage ratios | Obscures what has actually been verified | Report positive, negative, and fault coverage separately |

## 13. Test Design Process

1. **List parameters:** identify each factor, value domain, source, and entry point.
2. **Model relationships:** record structural constraints, derived values, business constraints, and state/permission conditions.
3. **Assess reachability:** determine which combinations are unrepresentable, which can be submitted, and via which paths.
4. **Separate test sets:** build positive combinations, negative combinations, and error/fault scenarios.
5. **Verify the constraint model:** check each rule, exception, and control combinations before generating data.
6. **Choose positive coverage level:** apply pairwise/t-way or full combination on the valid set based on risk and budget.
7. **Create negative tests:** test individual constraint violations, multi-constraint violations, and reachable entry points.
8. **Create fault scenarios:** use valid combinations then simulate timeouts, dependency failures, duplicate callbacks, or concurrency conflicts.
9. **Verify outcomes and side effects:** check responses, state, data, execution counts, and recovery.
10. **Trace and report:** link tests to requirements, constraints, parameters, entry points, and coverage criteria.

Before concluding design, self-check:

- Are excluded combinations genuinely impossible under the contract?
- Are there business-prohibited combinations still submittable via UI/API/import?
- Does every key constraint have at least one negative test?
- Were any derived values mistakenly modeled as independent parameters?
- Are runtime errors separated from input validation errors?
- Does positive coverage use the exact valid combination set as its denominator?
- Do rejection tests verify unchanged data and zero side effects?
- Do fault scenarios verify retry, idempotency, and recovery?
- Are all constraints and tests traceable to requirements?

## 14. Conclusion

Model-impossible combinations, business-prohibited yet submittable combinations, and runtime error scenarios are three distinct categories. Combinations unrepresentable under the contract are excluded from positive coverage space with documented reasons. Business-prohibited combinations that can reach the system must be verified as negative tests. Runtime errors must be induced with valid inputs to verify error handling, retry, and recovery.

By separating test sets, modeling constraints accurately, and reporting coverage separately, teams both eliminate meaningless combinations and retain valuable rejection and fault scenarios. Each test should clearly indicate which combination is sent, through which entry point, which rule is verified, and how the system must preserve data and side effects.

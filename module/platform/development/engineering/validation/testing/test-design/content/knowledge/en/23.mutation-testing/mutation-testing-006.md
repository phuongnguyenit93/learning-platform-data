# Identifying Tests That Execute Code Without Verifying Outcomes

## Learning Objectives

After this lesson, you can distinguish between a test merely executing code and a test genuinely verifying behavior; recognize signs of tests with missing or overly weak assertions; use mutation testing to assess whether a test suite detects small yet meaningful changes in a program; read and classify killed, survived, equivalent, or unexecuted mutants; improve expected-result quality; and convert discovered gaps into test cases with clear data, expected outcomes, and traceability.

## 1. Executing Code Does Not Mean Verifying Correctness

A test can invoke the right function, traverse many statements, and even raise line coverage or branch coverage, while still failing to catch wrong program outputs. Usually the cause is that the test has no assertion, asserts something unrelated to the requirement, or checks only an overly generic signal.

Example:

~~~python
def test_calculate_total():
    calculate_total(price=100, quantity=2, discount=0.10)
~~~

This test calls the function without checking the return value. If the function returns 180, 200, 0, or any other wrong number without throwing an exception, the test can still pass.

Another example with an assertion that remains weak:

~~~python
def test_calculate_total():
    result = calculate_total(price=100, quantity=2, discount=0.10)
    assert result is not None
~~~

The assertion proves only that the function returned a non-None value. It does not prove the discount calculation is right.

If the contract specifies the total must equal 180, a more meaningful check is:

~~~python
def test_calculate_total_applies_discount():
    result = calculate_total(price=100, quantity=2, discount=0.10)
    assert result == 180
~~~

The difference lies in what the test proves. The first proves only that the call path ran. The second verifies an observable outcome against the business rule.

In test design, separate two questions:

- **Execution:** did the test run the code under check?
- **Verification:** would the test catch wrong behavior in that code?

Line coverage and branch coverage mainly answer the first question. Assertions, oracles, and techniques like Mutation Testing help evaluate the second.

## 2. Signs of Tests That Run Without Checking Outcomes

A weak test does not necessarily lack assertions altogether. Many tests contain assertions yet still miss critical bugs because they check the wrong property or only part of the result.

### 2.1. Call Function and Exit

~~~python
def test_create_invoice():
    create_invoice(customer_id="C-100", items=[{"sku": "A1", "qty": 2}])
~~~

The test may execute the entire invoice creation flow without verifying whether the invoice was created, the total was right, or data was saved accurately.

How to improve:
- Verify the return value.
- Query saved state if that is behavior needing verification.
- Check required side effects.
- Verify post-operation invariants.

Not every test must check everything. Yet each test needs at least one meaningful outcome matching its stated objective.

### 2.2. Checking Only for No Exception

~~~python
def test_transfer_money():
    transfer(source="A", target="B", amount=50)
~~~

If the function does not throw an exception, the test passes. Yet money could be deducted from account A without being credited to B; or credited twice to B.

No exception proves only that the operation did not end with an unhandled exception propagating outward. It does not prove the transaction succeeded properly.

For a money transfer, outcomes to verify may include:
- Source account balance decreases by exactly 50.
- Target account balance increases by exactly 50.
- Total balance is conserved if no fees apply.
- Only one transaction is recorded.
- Transaction ID and response status match expectations.

### 2.3. Overly Broad Assertions

~~~python
assert result >= 0
~~~

If the expected result is 180, the assertion above still passes for 200 or 500. The test checks only a very loose bound rather than the specific calculation rule.

A broad assertion can be useful when protecting an actual invariant, but should not replace detailed expected results when requirements specify exact values.

### 2.4. Checking Only HTTP Status or Generic Message

~~~python
response = client.post("/checkout", json=payload)
assert response.status_code == 200
~~~

Status 200 does not guarantee the response body has the right total, order ID, quantity, or status. The backend could return HTTP 200 with a wrong total or create two orders.

Verify meaningful parts of the contract:
- Status code.
- Schema and required fields.
- Key business values.
- Data state after the request.
- Side effects like inventory reservation or event publishing.

### 2.5. Checking One Value While Ignoring Side Effects

A test might verify a successful response without checking saved data or published events. For example, an API returns the right total while failing to reserve inventory; or sends an email twice.

Identify which side effects belong to the operation's contract and verify them at appropriate boundaries. You need not check internal non-contractual details, yet must verify consequences observable to users or other systems.

### 2.6. Assertion Unrelated to Requirement

The test name says "reject zero quantity", yet the assertion checks only that the response is non-empty. The test can pass even if the API accepts quantity 0.

Test name, data, and assertion must align:
- Test name states the behavior.
- Data triggers that behavior.
- Expected result describes what must happen.
- Assertion checks that exact expected result.

### 2.7. Catching Exceptions Too Broadly

~~~python
def test_parse_invalid_input():
    try:
        parse_payload("bad")
    except Exception:
        pass
~~~

This test passes when any exception occurs, including programming errors like AttributeError or unrelated connection errors. It can mask bugs the test should catch.

If the contract requires invalid input to be rejected with a specific error type, assert that exact error type or error code. Unexpected exceptions must fail the test.

### 2.8. Assertion Only Verifies a Mock Was Called

~~~python
def test_send_notification():
    service.send_notification(user_id="U-1", message="Paid")
    notifier.send.assert_called()
~~~

A mock being called does not prove the notification had the right content, recipient, or call count. Verify arguments and call counts if contractual, and check observable business outcomes where possible.

Do not use mocks to replace all assertions on actual state. Mocks suit testing interactions with dependencies; final outcomes still need verification at the right level.

## 3. Coverage and Assertion Quality Answer Different Questions

Coverage measures which code or control structures executed in a run. It helps locate code untouched by tests, yet cannot evaluate whether assertions are strong enough.

| Signal | What it tells you | What it does not prove |
|---|---|---|
| Line coverage | Code lines executed | Return values or states are correct |
| Branch coverage | Branch directions executed | Individual component conditions were verified independently |
| Test pass | Current checks detected no defects | Suite can catch every meaningful deviation |
| Assertion count | A number of assertions ran | Assertions verify the right requirements |
| Mutation result | Suite detects or misses generated edits | No real defects remain in the program |

For example, a test suite calls a pricing function and traverses both directions of every branch. Line and branch coverage may reach 100%. Yet if assertions check only that the result is not None, changing discount subtraction to addition may still leave tests passing.

High coverage can therefore coexist with a weak test suite. Check both where tests reach and how tests react when behavior changes.

## 4. What Is Mutation Testing?

**Mutation testing** is a technique for evaluating a test suite's fault-detection power by creating small, intentionally modified versions of a program. Each modified version is called a **mutant**.

A mutant typically simulates a simple yet meaningful programming mistake, such as:
- Replacing addition with subtraction.
- Replacing greater-than with greater-than-or-equal.
- Inverting a true/false condition.
- Changing a constant.
- Removing a statement.
- Changing a return value.
- Replacing logical AND with OR.

After generating mutants, the tool runs the test suite. If a test detects the change and fails, the mutant is considered **killed**. If all tests still pass, the mutant is considered **survived** for that run.

A survived mutant is a signal to investigate. Tests may fail to check the altered behavior, test data may not reach that code, assertions may be too weak, or the mutant may be equivalent to the original program in the considered behavior domain.

Mutation testing asks a practical question:

**If a small bug is introduced into this piece of code, will the current test suite catch it?**

This technique is especially helpful when tests already have high coverage yet the team is unsure whether assertions check the right outcomes.

## 5. How Does Mutation Testing Work?

A mutation testing workflow usually follows these steps:

1. Run the test suite on original code to confirm the baseline passes.
2. Select the code scope to evaluate.
3. Have the tool generate mutants via mutation operators.
4. Run the test suite against each mutant.
5. Record killed, survived, uncompilable, or unevaluable mutants.
6. Analyze survived mutants and identify test gaps.
7. Add assertions or test cases with suitable expected results.
8. Re-run original tests and mutation testing to confirm improvement.

### 5.1. Baseline Must Pass First

If the test suite already fails on the original code, mutant results cannot be trusted. A fixture issue, config error, or flaky test can produce false kills.

Before running mutation testing:
- Run all related tests on original code.
- Confirm environment and seed data are stable.
- Record code version, config, and test scope.
- Fix unstable tests.
- Ensure baseline results are reproducible.

### 5.2. Generating Mutants

The tool applies small edits at suitable locations. For example, original code:

~~~python
if quantity <= 0:
    raise ValueError("quantity must be positive")
~~~

A mutant may alter the condition:

~~~python
if quantity < 0:
    raise ValueError("quantity must be positive")
~~~

This edit allows quantity equal to 0 instead of rejecting it. If the contract requires quantity to be strictly positive, a test checking 0 must detect the mutant.

### 5.3. Running Tests and Classifying

| Result | Meaning | Action needed |
|---|---|---|
| Killed | At least one test detected the change | Check which test killed it and which assertion proved the behavior |
| Survived | Test suite still passes | Look for missing assertions, untriggering data, or equivalent mutant |
| No coverage / not reached | Tests did not execute the mutant location | Add test triggering that path if behavior is in scope |
| Compile error / invalid mutant | Modified version cannot run | Classify separately per tool; do not treat as proof of good tests |
| Timeout / inconclusive | Reliable result could not be determined | Investigate infrastructure, limits, or flaky tests |

Some tools merge cases into survived or discard invalid mutants. When reporting, preserve the specific classifications provided by the tool to avoid misinterpretation.

## 6. End-to-End Example: Total-Price Test Missing Discount Faults

Suppose a final-price calculation feature has this contract:

- Unit price must be non-negative.
- Quantity must be greater than 0.
- Discount rate lies between 0 and 1.
- Subtotal equals unit price times quantity.
- Total after discount equals subtotal times the remaining fraction after discount.
- Result is rounded to two decimal places.

Illustrative code:

~~~python
def calculate_total(price, quantity, discount_rate):
    if price < 0:
        raise ValueError("price must be non-negative")

    if quantity <= 0:
        raise ValueError("quantity must be positive")

    if not 0 <= discount_rate <= 1:
        raise ValueError("invalid discount rate")

    subtotal = price * quantity
    total = subtotal * (1 - discount_rate)
    return round(total, 2)
~~~

With price = 100, quantity = 2, and discount_rate = 0.10, expected result is 180.00.

This is illustrative code for explaining mutation. For currency in real production systems, use exact decimal types like Decimal or store amounts in minor units (e.g., VND or cents), with clearly defined rounding rules.

### 6.1. Weak Test Still Passes

~~~python
def test_calculate_total():
    result = calculate_total(100, 2, 0.10)
    assert result >= 0
~~~

This test executes:
- Price validation.
- Quantity validation.
- Discount rate validation.
- Subtotal calculation.
- Total calculation.
- Return statement.

Yet the assertion only checks that the result is non-negative. If the discount calculation line is deleted:

~~~python
total = subtotal
~~~

The mutant returns 200.00. The weak test still passes because 200 is greater than or equal to 0.

If the tool generates a mutant replacing multiplication with addition:

~~~python
total = subtotal + (1 - discount_rate)
~~~

The weak test also passes because the output remains non-negative. Thus, the test runs through the discount logic without checking the discount outcome.

### 6.2. Assertion Verifying the Exact Rule

~~~python
def test_calculate_total_applies_discount():
    result = calculate_total(100, 2, 0.10)
    assert result == 180.00
~~~

The discount-omitting mutant returns 200.00 and fails the test. The arithmetic-replacement mutant also yields a result different from 180.00. The test detects meaningful changes.

Independent cases can be added:

~~~python
def test_calculate_total_without_discount():
    assert calculate_total(100, 2, 0) == 200.00

def test_calculate_total_keeps_two_decimal_places():
    assert calculate_total(10.25, 1, 0) == 10.25

def test_calculate_total_rejects_zero_quantity():
    with pytest.raises(ValueError):
        calculate_total(100, 0, 0.10)

def test_calculate_total_rejects_discount_above_one():
    with pytest.raises(ValueError):
        calculate_total(100, 2, 1.10)
~~~

These tests verify:
- No-discount case.
- Quantity boundary at 0.
- Over-limit discount_rate boundary.
- Specific arithmetic output.

### 6.3. From Mutants to Test Gaps

| Mutant | Original vs. mutant effect | Weak test | Improved test |
|---|---:|---|---|
| Omit discount calculation | 200.00 instead of 180.00 | Survived | Killed by equality assertion of 180.00 |
| Change quantity <= 0 to quantity < 0 | quantity = 0 accepted | Survived if only valid data used | Killed by quantity = 0 test |
| Accept discount_rate > 1 | Violates contract | Survived without over-limit data | Killed by discount_rate = 1.10 test |
| Change round(..., 2) to round(..., 0) | Loses two-decimal precision | Can survive with data yielding integer outputs | Killed by test with decimal output |

This table shows mutants do not merely report "missing test". They suggest what data and expected results to add.

## 7. Common Mutation Operators

A mutation operator is a rule generating small source edits. Exact operators depend on language and tool.

### 7.1. Arithmetic Operators

- Addition to subtraction.
- Multiplication to division.
- Division to multiplication.
- Modulo replacement.
- Deleting operation or replacing with one operand.

Example:

~~~python
total = price * quantity
~~~

Mutant:

~~~python
total = price + quantity
~~~

Tests need data where the two expressions differ and assert the expected total.

### 7.2. Comparison Operators

- Greater-than to greater-than-or-equal.
- Less-than to less-than-or-equal.
- Equal to not-equal.
- Shifting one side of a boundary condition.

Example:

~~~python
if age >= 18:
    allow_access()
~~~

Mutant:

~~~python
if age > 18:
    allow_access()
~~~

A test using only age = 25 misses the difference. A test with age = 18 is needed to verify the boundary.

### 7.3. Logical Operators

- AND to OR.
- OR to AND.
- Inverting a condition.
- Dropping a component condition.

Example:

~~~python
if is_active and has_permission:
    grant_access()
~~~

Mutant:

~~~python
if is_active or has_permission:
    grant_access()
~~~

Design data to distinguish condition combinations, especially cases where only one condition holds true.

### 7.4. Constants and Boundary Values

- Replacing 0 with 1.
- Replacing limit 100 with 99 or 101.
- Changing discount coefficients.
- Changing rounding decimal digits.
- Changing timeout durations.

Example:

~~~python
if retry_count < 3:
    retry()
~~~

Mutant:

~~~python
if retry_count < 4:
    retry()
~~~

Tests need to verify retry counts right at the boundary to distinguish them.

### 7.5. Return Values and Statements

- Replacing true with false.
- Replacing return value with null or default.
- Deleting a statement.
- Omitting a state update.
- Omitting an event-publishing call.
- Reordering operations if supported by the tool.

Example:

~~~python
account.balance -= amount
~~~

Mutant deletes that statement. A test checking only a SUCCESS response may still pass. Tests must verify the post-transaction balance.

### 7.6. Control-Structure Mutations

Tools can alter loop conditions, delete branches, alter break statements, or reorder expressions. These mutants uncover tests missing zero-iteration, one-iteration, multi-iteration cases, or final-state checks.

Not every tool supports the same operators. When reading reports, inspect the actual operator list and mutation locations.

## 8. Killed, Survived, and Equivalent Mutants

### 8.1. Killed Mutant

A mutant is killed when the test suite produces a failure due to that change. For instance, the test expects 180 while the mutant returns 200.

Inspect:
- Which test killed the mutant.
- Which assertion failed.
- Whether the failure relates to the behavior altered by the mutant.
- Whether the test failed due to environment error or random timeout.

A killed mutant proves tests detect that specific edit. It does not automatically prove tests cover all related variants.

### 8.2. Survived Mutant

A mutant survives when the test suite completes without detecting the edit. This warrants careful investigation.

Common causes:
- No test traverses the mutant location.
- Tests traverse it without checking the altered result.
- Assertions are too broad.
- Data does not trigger the differing condition.
- Tests check only generic responses, ignoring state or side effects.
- Mutant does not alter observable behavior within the considered domain.

Do not automatically add one test per survived mutant. First determine whether the edit is contractually meaningful and observable.

### 8.3. Equivalent Mutant

An **equivalent mutant** modifies source code without altering observable behavior within the considered input domain and contract.

For example, if a variable is always validated positive prior to an expression, altering a sign check later on may change no reachable behavior. That mutant may be equivalent in the real program domain.

Equivalent mutants cannot be killed by valid tests if they genuinely produce no observable difference. Document the classification rationale and do not treat them as proof of weak tests.

Determining equivalence can be hard. If unproven, record as unclassified rather than ignoring arbitrarily.

### 8.4. Unexecuted Mutants

A mutant can reside in code the test suite never reaches. Some tools mark it survived; others provide dedicated statuses such as no coverage or not reached.

This is a reachability issue:
- Tests lack triggering data.
- Preconditions or fixtures are wrong.
- Path is unreachable per requirements.
- Selected test scope omits that feature.

If the code lies within verification scope, add tests triggering the behavior before assessing assertions.

## 9. Mutation Score and How to Read It Correctly

Mutation score summarizes the proportion of meaningful mutants detected by the test suite.

A common formula:

\[
Mutation\ Score = \frac{Killed\ Mutants}{Non\text{-}Equivalent\ Mutants} \times 100\%
\]

Where the denominator usually consists of killed and survived mutants after excluding confirmed equivalent or invalid mutants per tool conventions.

Example:
- Total generated mutants: 100.
- Confirmed equivalent mutants: 10.
- Invalid or unevaluable mutants: 5.
- Killed mutants: 68.
- Survived mutants: 17.

Evaluated non-equivalent mutants count is 85. Mutation score is:

\[
\frac{68}{85} \times 100\% = 80\%
\]

### 9.1. Do Not Interpret Score as Real-Defect Detection Rate

An 80% mutation score does not mean 20% of real bugs remain or software is 80% correct. It measures the test suite's ability to catch a set of tool-generated edits.

Score depends on:
- Mutation operator set.
- Selected code locations.
- Executed test scope.
- Mutant quality and representativeness.
- Equivalent mutant classification approach.
- Tool configuration and language.

Two projects with the same score can carry very different risk and test quality.

### 9.2. Compare Under Matching Conditions

When tracking trends, keep consistent:
- Code scope.
- Mutation operator set.
- Tool version.
- Configuration.
- Test suite.
- Mutant classification criteria.
- Invalid-mutant exclusion rules.

If config or scope changes, note it clearly to avoid invalid comparisons.

### 9.3. Use Scores to Spot Areas Needing Improvement

Mutation score is most useful alongside the list of survived mutants. Prioritize mutants that:
- Affect critical business rules.
- Reside in billing, authorization, or state-update logic.
- Can cause major side effects.
- Match past defects.
- Reveal tests checking only responses without checking data.

A mutant in low-risk display utility code need not take priority over a financial-logic mutant merely because both survived.

## 10. Turning Survived Mutants into Tests with Stronger Assertions

To strengthen the test suite, turn survived mutants into concrete testing questions.

### Step 1: Read the Mutant Edit

Identify the exact expression, statement, or constant modified. Do not look only at operator names.

### Step 2: Identify Potentially Altered Behavior

Ask:
- Can output differ?
- Can stored state differ?
- Could a side effect be omitted or duplicated?
- Does a branch shift at boundary values?
- Do errors or response codes change?

### Step 3: Find Tests That Executed That Location

Check coverage or traces to see which tests passed through that code. If none did, design data reaching it.

### Step 4: Inspect Current Assertions

If a test traversed it yet the mutant survived, check whether assertions verify the mutation's consequence. Tests may check only:
- No exception thrown.
- Non-empty response.
- Generic status code.
- Non-negative value.
- Mock was called.

### Step 5: Pick Data Distinguishing Original and Mutant

Data must force the two versions to yield different outputs. Examples:
- To distinguish > from >=, use the exact boundary value.
- To distinguish AND from OR, use a case where only one condition is true.
- To detect omitted discount, use a non-zero discount rate.
- To detect omitted balance update, check post-transaction state.
- To detect wrong retry limit, check execution count at the limit.

### Step 6: Write Clear Expected Results

Expected results must come from requirements or contracts. Never invent expected values just to kill a mutant when the behavior is not required.

### Step 7: Run Tests on Original Code and Mutant

The new test must:
- Pass on original code.
- Fail on the target mutant.
- Remain free of order or leftover-state dependencies.
- Have a name and goal accurately describing the behavior.

### Step 8: Keep the Test in the Regression Suite

After confirmation, store the test with requirement, data, expected result, and evidence. Re-run related tests to ensure no unintended side effects.

## 11. Designing Assertions by Output and Impact Layer

Good assertions check behavior observable to users or dependent components. Depending on feature type, expected results can reside in multiple places.

| Behavior type | Assertions to consider |
|---|---|
| Calculation function | Value, precision, rounding rule, and units |
| API | Status, schema, data fields, and error codes |
| Data update | Before/after values, record count, consistency |
| Transaction | Balances, status, uniqueness, atomicity |
| Event/notification | Payload, recipients, emit count, correlation |
| Authorization | Allow/deny and zero data leakage |
| Retry/idempotency | Actual effect count after repeated submissions |
| Parser/validator | Parse result, error location, contractual rejection |

### 11.1. Verifying Before and After State

Money transfer example:

~~~python
def test_transfer_moves_exact_amount():
    source = account(balance=200)
    target = account(balance=50)

    transfer(source, target, 40)

    assert source.balance == 160
    assert target.balance == 90
~~~

Checking only a success response is not enough. Two assertions verify both sides of the transaction.

If the contract mandates total balance conservation without fees, also check:

~~~python
assert source.balance + target.balance == 250
~~~

A sum assertion helps but does not replace checking each account's balance. For instance, source could be 170 and target 80—the sum remains 250 yet allocation is wrong.

### 11.2. Verifying Counts and Side Effects

Order creation with idempotency key example:

~~~python
def test_retry_with_same_key_creates_one_order():
    first = submit_order(payload, key="K-1")
    second = submit_order(payload, key="K-1")

    assert first.order_id == second.order_id
    assert repository.count_orders(key="K-1") == 1
    assert inventory.reservation_count(key="K-1") == 1
~~~

Assertions check order identity and inventory effect count. Checking only that both responses succeeded could miss duplicate creation.

### 11.3. Verifying the Exact Error Type

~~~python
def test_rejects_zero_quantity():
    with pytest.raises(InvalidQuantityError):
        create_order(quantity=0)
~~~

If the contract specifies an API error code, assert that response code or error code. Never check merely for any arbitrary exception.

### 11.4. Avoid Over-Coupling Assertions to Internals

Strong assertions do not mean checking every internal variable or private method call order. Tests should focus on required behavior. If an implementation is refactored while preserving behavior, tests should not break over changed internals.

Mock call order, internal function names, or private object layouts make tests brittle if non-contractual. Prefer observable outputs, state, and effects.

## 12. Mutation Testing and Other Techniques

Mutation Testing complements coverage, boundary value analysis, decision tables, and risk-based testing.

| Technique | Role | How to combine |
|---|---|---|
| Line/branch coverage | Find unexecuted code or branches | Identify unexecuted mutants |
| Equivalence partitioning | Choose representatives for input groups | Pick data triggering mutants in each partition |
| Boundary values | Test right around limits | Kill mutants altering comparison operators or constants |
| Decision table | Cover condition and action combinations | Kill mutants altering AND/OR or conditions |
| State transition testing | Verify states and event sequences | Catch mutants omitting updates or state transitions |
| Risk-based testing | Prioritize behavior by consequence | Focus mutation testing on high-impact logic |
| Property-Based Testing | Verify invariants across many inputs | Use properties as oracles and evaluate mutants |
| Regression testing | Guard against known bugs | Retain new tests after mutants are caught |

Running mutation testing across the entire codebase on every change is unnecessary. Start with critical modules or recently edited files, then scale with pipeline capacity and risk.

## 13. Limitations and Cost of Mutation Testing

Mutation testing is a diagnostic technique, not absolute proof of a perfect test suite.

### 13.1. Mutants Do Not Represent All Real Defects

Mutation operators simulate a set of small edits. Real defects can span multiple lines, distributed state, concurrency, configuration, or integration not simulated by simple mutants.

A high score does not prove all defect classes were tested.

### 13.2. Equivalent Mutants Are Hard to Handle

Equivalent mutants take analysis time. Tools cannot always recognize them automatically. If a team treats every survived mutant as a test gap, it may create meaningless tests or assert non-contractual internals.

Document equivalence rationale clearly and apply a consistent review process.

### 13.3. High Execution Cost

Each mutant may require re-running part or all of the test suite. With thousands of mutants and slow tests, runtime grows substantially.

Optimize by:
- Running tests related to the mutant location first.
- Using coverage to pick tests likely to execute the mutant.
- Limiting scope to changes.
- Running in parallel when supported.
- Prioritizing high-risk files or modules.
- Caching results and skipping unchanged mutants where supported by tools.

Never trade baseline correctness or reproducibility solely for speed.

### 13.4. Flaky Tests Skew Results

An intermittently failing test may kill a mutant even when mutation is not the cause. A test may pass coincidentally on a mutant with altered behavior if the oracle depends on timing or shared data.

Check the baseline, re-run suspected failures, and isolate the environment.

### 13.5. Mutation Score Can Be Gamed Superficially

If teams target score alone, they may assert non-contractual details or exclude hard mutants without evidence. That makes tests brittle and reports meaningless.

The objective is improving detection of important deviations, not hitting a number at any cost.

## 14. Organizing Mutation Testing Reports

A report can capture:

| Field | Content to store |
|---|---|
| Run ID | Execution identifier |
| Commit/build | Evaluated code version |
| Scope | Module, file, or function |
| Tool/config | Tool, version, and operators |
| Test baseline | Run result on original code |
| Total mutants | Number of generated mutants |
| Killed | Mutants detected by tests |
| Survived | Mutants still passing |
| Equivalent | Mutants confirmed equivalent |
| Invalid/inconclusive | Uncompilable or unevaluable mutants |
| Mutation score | Formula and denominator used |
| Surviving mutant details | Location, change, related tests, and conclusion |
| Follow-up | Test gap, owner, defect, or acceptance rationale |

### 14.1. Compact Report Example

| ID | Change | Related test | Result | Action |
|---|---|---|---|---|
| M-01 | Omitted discount subtraction | TC-PRICE-01 | Survived | Add total-amount assertion |
| M-02 | Changed quantity <= 0 to quantity < 0 | TC-PRICE-02 | Killed | Keep boundary test quantity = 0 |
| M-03 | Omitted balance update | TC-TRANSFER-01 | Survived | Verify balance after transaction |
| M-04 | Inverted permission condition | TC-AUTH-03 | Killed | Keep permission denial test |
| M-05 | Edit not affecting output in valid domain | None | Equivalent, reviewed | Document rationale for denominator exclusion |

Reports should tie each survived mutant to a decision: add test, strengthen assertion, expand data, verify equivalence, note unreachability, or investigate test infrastructure.

## 15. Practical Workflow for Spotting Weak Tests

Apply this workflow to a feature with many tests whose assertion quality is unclear.

### Step 1: Read Requirements and Identify Observable Behavior

Specify inputs, conditions, outputs, post-processing state, side effects, and rejection cases. Never infer expected results from how current code behaves without cross-checking requirements.

### Step 2: Inspect Existing Tests

For each test, determine:
- Which component it calls.
- Which data it uses.
- Which path or equivalence class it triggers.
- What assertions verify.
- Whether assertions directly align with the objective.

### Step 3: Find Tests Without Useful Assertions

Flag:
- Tests that only call functions.
- Tests checking only for no exception.
- Tests checking only a generic status.
- Tests checking only non-None or non-empty values.
- Tests verifying only that a mock was called.
- Tests catching all exceptions.
- Tests ignoring critical state or side effects.

### Step 4: Run Coverage to Spot Unreached Areas

Use line/branch coverage to locate unexecuted code or branches. Add data if behavior is in scope yet unactivated.

### Step 5: Run Mutation Testing on Appropriate Scope

Generate mutants for critical logic. Observe which mutants survive and which tests traversed the modified locations.

### Step 6: Classify Root Causes

For each survived mutant, determine:
- No test reached the location.
- Reached, yet missing assertion.
- Overly broad assertion.
- Data failed to distinguish original and mutant.
- Equivalent mutant.
- Invalid mutant or unclear outcome.

### Step 7: Design Tests and Assertions

Write tests with preconditions, data, actions, expected results, and assertions. Choose values making original and mutant behavior differ.

### Step 8: Verify

New tests must pass on original code and kill target mutants. Re-run related suites, verify stability, and update traceability.

## 16. Example: Designing Test Cases from Mutants

Suppose the requirement is:

**An account can access a resource only when active and holding read permission.**

Code:

~~~python
def can_read(is_active, has_read_permission):
    return is_active and has_read_permission
~~~

A weak test:

~~~python
def test_can_read():
    assert can_read(True, True) is True
~~~

This test verifies the allowed case. If a mutant changes AND to OR, input True/True still returns True. The mutant survives.

Add distinguishing cases:

~~~python
def test_inactive_account_cannot_read():
    assert can_read(False, True) is False

def test_account_without_permission_cannot_read():
    assert can_read(True, False) is False
~~~

The OR mutant returns True in both new cases and is killed.

Decision table:

| Account active | Has read permission | Expected result |
|---|---|---|
| True | True | Allow |
| True | False | Deny |
| False | True | Deny |
| False | False | Deny |

A suite containing only True/True cannot adequately verify an AND condition. Mutation testing exposes the gap and a decision table helps select the missing combinations.

## 17. Common Mistakes When Improving Tests with Mutation

- **Assuming survived mutants always mean test bugs:** mutants may be equivalent or invalid. Classify before adding tests.
- **Adding assertions just to kill mutants:** expected results must come from requirements. Never assert non-contractual behavior.
- **Checking output while forgetting state:** an API can return the right response while saving wrong data. Verify required postconditions.
- **Checking only mocks:** a mock call does not prove the final effect is right. Verify arguments and observable results.
- **Using only typical data:** boundary-shifting mutants survive. Add values just below, right at, and just above thresholds.
- **Ignoring unexecuted mutants:** untested branches may exist. Distinguish unreached code from reached code with weak assertions.
- **Counting compile errors as killed:** non-running mutants do not prove tests detect faults. Follow tool conventions and report separately.
- **Running mutation before baseline passes:** results become untrustworthy. Verify original tests first.
- **Running mutation across the whole repository only:** cost can be excessive and gaps harder to isolate. Scope by risk and changes.
- **Using mutation score to rank absolute quality:** score depends on operators and scope. Read survived mutants and business risks too.
- **Writing tests tied to internal details:** tests may kill mutants yet break on refactoring. Verify observable behavior.
- **Failing to store results and versions:** makes comparison and reproduction impossible. Save commit, config, mutants, and related tests.

## 18. Pre-Handover Test Suite Checklist

- Each test has an objective tied to a requirement or business rule.
- Preconditions and input data are defined.
- Expected results carry specific values or states where appropriate.
- Assertions check meaningful behavior.
- Tests do not simply invoke functions and exit.
- Tests do not check merely for no exception when contracts specify concrete outcomes.
- Tests do not catch exceptions overly broadly.
- Key outputs, state, and side effects are verified.
- Boundary values and condition combinations are represented.
- Coverage is used to spot unexecuted code.
- Baseline tests pass prior to the mutation run.
- Survived mutants are classified and investigated.
- Equivalent mutants have documented rationale.
- New tests pass on original code and kill target mutants.
- Mutation score follows stated conventions.
- Seeds, configs, versions, and reports are saved.
- Regression tests link to confirmed mutants or defects.

## 19. Practical Principle

A valuable test does more than execute code. It uses suitable data, expected results rooted in requirements, and assertions strong enough to catch important deviations. Coverage shows code was touched; Mutation Testing plants intentional code changes to see whether the test suite notices them.

When a mutant survives, examine the edit location, actual path, data, and assertions. If tests never reached the code, add triggering data. If tests reached it yet passed, identify which outcome or side effect needs verification. If the mutant is equivalent, record evidence and handle per convention. Combining mutation testing with equivalence partitioning, boundary value analysis, decision tables, state testing, and risk assessment helps tests check the right behavior and produce more trustworthy evidence.

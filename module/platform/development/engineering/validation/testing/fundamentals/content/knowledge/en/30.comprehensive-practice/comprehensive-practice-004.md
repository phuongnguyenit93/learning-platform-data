# Designing Representative Cases for Normal, Boundary, and Invalid Data

> **Chapter: Comprehensive Practice** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> A valuable test suite does not need to try every possible value. It needs representative cases good enough to uncover ways the system might mishandle data. Equivalence partitioning divides the input domain into classes expected to be handled similarly; boundary value analysis focuses on points near limits where comparison and validation bugs commonly arise; combination techniques test interactions among multiple conditions without generating the entire Cartesian product. This lesson guides designing tests for normal, boundary, and invalid data, defining oracles and expected results, verifying error handling, and explaining why each case was chosen.

## 1. Learning objectives

After completing this lesson, learners will be able to:

1. Distinguish normal data, boundary data, and invalid data.
2. Identify input domains and divide them into justified equivalence partitions.
3. Apply boundary value analysis to numeric, string, date/time, and quantity domains.
4. Build invalid classes for syntax, data type, value range, state, and permission errors.
5. Use decision tables and pairwise testing to select risky condition combinations.
6. Define oracles, expected results, and observation points prior to execution.
7. Verify error handling, error codes, messages, and absence of unintended side effects.
8. Design reproducible, isolated, and traceable test data.
9. Explain coverage rationale: which class, boundary, or interaction each test represents.
10. Evaluate test suite limits and add cases by risk rather than merely increasing count.

## 2. Three data categories needed in a test suite

### 2.1. Normal data

Valid data within the supported domain representing common usage.

Examples:

- Monetary amount between minimum and maximum limits.
- Email with valid syntax and accepted domain.
- Date within the supported scheduling window.
- Active account with sufficient permissions.
- Item quantity as a positive integer not exceeding stock.

Normal data verifies common paths and catches basic functional bugs. However, testing only normal data often misses boundary defects and error-handling paths.

### 2.2. Boundary data

Data sitting right at or adjacent to the boundary between processing domains. For example, with an integer domain from 1 to 8:

- Just below lower boundary: 0.
- At lower boundary: 1.
- Just above lower boundary: 2.
- A mid-domain value: 4.
- Just below upper boundary: 7.
- At upper boundary: 8.
- Just above upper boundary: 9.

Defects often appear at these points due to wrong greater-than/less-than operators, wrong rounding types, unit mismatches, off-by-one errors, or inconsistent inclusive/exclusive handling.

### 2.3. Invalid data

Data violating syntax, type, value range, state, or business rules.

Examples:

- Negative or zero amount when rules require a positive number.
- String containing characters that cannot parse as a number.
- Missing required field or sending null.
- Locked account.
- Non-existent recipient.
- Unauthorized request or wrong tenant.

Invalid data is not merely malformed data. A syntactically valid value can still be invalid under business rules, such as an amount exceeding the remaining limit.

### 2.4. One test can belong to multiple categories

A value equal to the upper limit can be valid boundary data; a value one unit higher is an invalid boundary. Classification depends on the rule:

- If the domain is 1 to 8, 8 is a valid boundary.
- 9 is an invalid boundary.
- String `"8"` may be valid if the contract accepts numeric strings, yet invalid if the JSON schema requires an integer.

Do not classify solely by appearance. Base classification on the active contract and rules.

## 3. Starting from test basis and oracle

Before selecting data, define what makes an outcome right or wrong.

### 3.1. Test basis

Test basis can be:

- Approved requirements and acceptance criteria.
- API/schema contracts.
- Business decision tables.
- State machines or transition models.
- Policies, standards, or operational limits.
- Owner-confirmed rules with version and scope.

If requirements conflict or leave boundary handling undefined, clarify before locking expected results. Do not use the implementation's current behavior as the sole oracle.

### 3.2. Oracle and expected result

An oracle is the source or method used to determine the right result. Expected results must be concrete per case:

- Return value.
- Error code or HTTP status.
- Data state after the operation.
- Allowed or prohibited side effects.
- User message if part of the contract.
- Completion time if an SLA exists.

For instance, with invalid inputs, the expected result is not just “an error.” You may need to verify:

1. Request is rejected with the specified error code.
2. Error code is stable for client handling.
3. Message leaks no internal details.
4. No transaction is created or balance deducted.
5. Logs/audits are recorded per policy.

### 3.3. Independence between expected and actual

Do not use the same production function to compute expected values and compare against its own output. That can repeat the same defect on both sides. Expected values should come from requirements, approved lookup tables, independent calculations, or reviewed manual examples.

## 4. Equivalence partitioning

Equivalence partitioning (EP) divides an input domain into classes whose values are expected to be processed by the same rule. Instead of trying every value, choose one or a few justified representatives per class.

### 4.1. Valid and invalid partitions

Suppose a `quantity` field accepts integers from 1 to 8:

| Class | Value range | Type | Expected behavior |
| --- | --- | --- | --- |
| EP-V1 | Integer from 1 to 8 | Valid | Accepted if stock is sufficient |
| EP-I1 | Integer less than 1 | Invalid | Rejected with range error |
| EP-I2 | Integer greater than 8 | Invalid | Rejected with range error |
| EP-I3 | Decimal | Invalid if contract requires integer | Rejected for type/format |
| EP-I4 | Non-numeric string | Invalid | Rejected for parse/type |
| EP-I5 | Null or missing field | Per contract; invalid if required | Rejected by validation |

Representatives could be:

- EP-V1: 4.
- EP-I1: 0.
- EP-I2: 9.
- EP-I3: 2.5.
- EP-I4: `"abc"`.
- EP-I5: `null` or field omitted.

One representative suffices only if all values in that class truly share the same rule and outcome. If a valid class contains multiple business branches, partition further.

### 4.2. Partitioning across multiple dimensions

For email:

- Valid syntax, permitted domain.
- Valid syntax, blocked domain.
- Missing `@` separator or local/domain part.
- Contains spaces or unsupported characters.
- Exceeds maximum length.
- Empty/null/omitted field.

Do not lump all bad emails into one class if the system can return different errors or handle them differently.

### 4.3. When to split a class into multiple classes?

Split a class if:

- Expected results differ.
- One class spans multiple rules or branches.
- Values carry different risk levels.
- One class depends on a different state or permission.
- One representative cannot expose defects in the remaining parts.

For example, negative amounts and over-limit amounts are both invalid, yet may belong to different rules requiring different error codes. They should be separate classes.

### 4.4. Limitations of equivalence partitioning

EP does not prove every value in a class is correct. It assumes values in the same class are processed similarly. If there are hidden thresholds, regional rules, or special data types, add more classes and tests.

## 5. Boundary value analysis

Boundary value analysis (BVA) focuses on values at and immediately adjacent to a domain's boundaries. For off-by-one defects, BVA is usually far more effective than randomly picking many mid-domain values.

### 5.1. Closed integer domains

If the valid domain is \(min \le x \le max\), the baseline points are:

- \(min-1\): just below lower boundary, invalid.
- \(min\): exactly at lower boundary, valid.
- \(min+1\): just above lower boundary, valid.
- Mid-domain value: normal representative.
- \(max-1\): just below upper boundary, valid.
- \(max\): exactly at upper boundary, valid.
- \(max+1\): just above upper boundary, invalid.

This is the commonly used robust boundary value selection. You can reduce cases for low risk or expand when multiple conditions interact.

### 5.2. Open and closed boundaries

Distinguish:

- \(x \ge min\): `min` is accepted.
- \(x > min\): `min` is rejected.
- \(x \le max\): `max` is accepted.
- \(x < max\): `max` is rejected.

Do not infer inclusivity solely from natural wording like “minimum” or “maximum” if the requirement has not explicitly defined it.

### 5.3. Boundaries for decimals

For monetary amounts or rates with precision:

- Identify the smallest allowed unit.
- Identify scale/decimal places.
- Test exactly at the boundary and one smallest unit on each side.
- Identify rounding mode and when rounding occurs.

For example, a monetary domain with two decimal places: if `min` is `10.00`, values `9.99`, `10.00`, and `10.01` are meaningful. Do not arbitrarily use floating-point to compare money; use decimal types or integer minor units per contract.

### 5.4. Boundaries for dates and times

Test:

- Immediately before, exactly at, and immediately after the start time.
- Immediately before, exactly at, and immediately after the end time.
- Day rollover in the business timezone.
- Month-end, year-end, and leap years when calendar rules exist.
- DST if the system operates in timezones with clock shifts.

Expected results must specify instant, timezone, and inclusive/exclusive rules.

### 5.5. Boundaries for string length and file size

If a string has max length 100 characters:

- 99, 100, 101 characters.
- Empty/null string if special rules exist.
- Unicode with combining characters or emojis if counted by bytes/code points/graphemes.

For a 10 MB file limit, confirm whether MB means \(10^6\) or MiB means \(2^{20}\) bytes, compressed or uncompressed, and test the exact unit specified in the contract.

### 5.6. Do not test single-field boundaries in isolation only

A boundary on one field may interact with another field. For instance, an amount equal to the maximum allowed while remaining daily limit is lower. Test the amount boundary and remaining-limit boundary separately, then pick important combinations.

## 6. Invalid classes and error handling

Invalid data should be categorized by cause and handling rule.

### 6.1. Common invalid categories

| Category | Example | Verification focus |
| --- | --- | --- |
| Missing | Required field omitted | Validation and error contract |
| Null/empty | `null`, empty string | Distinguish null, empty, and omitted |
| Type | Sending string instead of integer | Schema/type validation |
| Syntax/format | Malformed date, unexpected characters | Parser and format rules |
| Range | Negative, zero, outside min/max | Range validation |
| Precision | Too many decimal places | Precision/rounding rules |
| Semantic | Unsupported currency | Business validation |
| State | Account locked, order already paid | State transition rules |
| Authorization | User lacks permission | Access control |
| Cross-field | Start date after end date | Multi-field relationships |
| Resource | Non-existent ID, exhausted quota | Lookup/quota rules |
| Concurrency/idempotency | Repeated or conflicting requests | Duplicate handling and invariants |

### 6.2. Error handling must be verified across multiple aspects

An invalid-data test should verify:

1. The system rejects the input per contract.
2. Error code/type is accurate and stable.
3. Message is clear for the audience without exposing stack traces or secrets.
4. Error field or path is indicated if supported by the contract.
5. No unintended side effects occur.
6. Logs/audits/metrics are recorded per requirements.
7. The system continues serving valid requests after the error.

### 6.3. Avoid overly brittle assertions on message text

If messages can be localized or reworded, prioritize asserting error codes, field paths, and stable contract fields. Assert exact text only when that wording is an approved requirement.

### 6.4. Avoid leaking sensitive information

For login or permission errors:

- Do not return details enabling account enumeration if prohibited by policy.
- Do not include tokens, passwords, or secrets in responses/logs.
- Verify sensitive data is masked per policy.
- Verify rejected requests do not create sessions or alter protected state.

### 6.5. Verify absence of side effects

If a request is rejected, expected results may include:

- No transaction created.
- No balance deducted.
- No inventory reserved.
- No success business event emitted.
- No success notification sent.

Checking only HTTP 400 or 422 is insufficient if the operation might have created side effects before returning the error.

## 7. Combining conditions: decision tables and pairwise

When multiple conditions exist, combinations grow rapidly. With 5 factors of 3 values each, full combinations total \(3^5=243\) cases. You do not always need to run all of them, but you need a rationale for your selection.

### 7.1. Decision tables

A decision table lists conditions and corresponding actions/outcomes. It fits when rules depend on multiple conditions and precedence.

Example transfer rules:

- Account must be ACTIVE.
- KYC must be VERIFIED.
- Recipient must be ACTIVE.
- Amount must not exceed remaining daily limit.

| Rule | Account active | KYC verified | Recipient active | Limit sufficient | Expected |
| --- | --- | --- | --- | --- | --- |
| R1 | Yes | Yes | Yes | Yes | Accepted |
| R2 | No | Yes | Yes | Yes | Reject account |
| R3 | Yes | No | Yes | Yes | Reject KYC |
| R4 | Yes | Yes | No | Yes | Reject recipient |
| R5 | Yes | Yes | Yes | No | Reject limit |

These are single-fault rules failing one condition at a time to pinpoint the cause. If multiple conditions fail together, expected error precedence must be defined; do not guess the order.

### 7.2. Pairwise testing

Pairwise testing selects a test set such that every pair of values between any two factors appears at least once. It can reduce test count compared to exhaustive combinations when interactions are primarily pairwise.

Pairwise does not guarantee detecting bugs depending on three or more factors simultaneously. For high risk, complex rules, or defect history showing multi-way interactions, add targeted combinations or exhaustive testing within a small scope.

### 7.3. When to use exhaustive combinations?

Prefer exhaustive when:

- Combination count is small.
- Every combination carries high consequence.
- Rules have many interactions and pairwise cannot be assumed sufficient.
- The state space is finite and fully testable.

If exhaustive is infeasible:

- Analyze risk.
- Use a decision table for rules.
- Use pairwise for relatively independent factors.
- Add boundary and critical interaction cases.
- Document untested combinations explicitly.

### 7.4. Avoid impossible combinations

Some combinations are invalid in the business model. For example, an uncreated account cannot have a verified KYC status. Mark constraints and omit nonsensical tests, unless the goal is testing corrupted-data handling at a boundary.

## 8. Workflow for designing representative test data

1. Read requirements/contracts and identify fields, states, and rules.
2. Record valid ranges, units, precision, and boundaries.
3. Divide valid/invalid equivalence partitions.
4. Pick representative values for each class.
5. Add BVA for all risky boundaries.
6. List interacting conditions and constraints.
7. Apply decision tables, pairwise, or exhaustive testing per risk.
8. Define oracles and expected results for each case.
9. Identify observation points and side effects to verify.
10. Prepare reproducible, isolated data/setup and cleanup.
11. Trace each case to requirements/risks.
12. Review gaps: which classes, boundaries, or combinations lack evidence?

### 8.1. Test cases should explain why they were chosen

Beyond inputs and expected results, record:

- Represented partition ID or boundary.
- Requirement/risk ID.
- Preconditions.
- Observed outputs.
- Required or prohibited side effects.
- Priority rationale.

That way, when a rule changes, the team knows which tests are affected without inferring intent solely from test names.

## 9. Worked example: designing tests for transfer amount

Hypothetical example to demonstrate the method. In a real system, limits and error codes must come from approved requirements.

### 9.1. Example test basis

An internal transfer API has rules:

1. `amount` is an integer in VND.
2. Valid amounts are from 10,000 to 50,000,000 VND, inclusive at both ends.
3. Sender account must be ACTIVE and KYC VERIFIED.
4. Recipient must be ACTIVE.
5. `amount` must not exceed the remaining daily transfer limit.
6. On success, the system creates exactly one transfer and debits once.
7. On validation failure, no transfer is created and no debit occurs.

For clarity, assume the contract returns distinct error codes per group: `AMOUNT_REQUIRED`, `AMOUNT_TYPE_INVALID`, `AMOUNT_OUT_OF_RANGE`, `ACCOUNT_NOT_ACTIVE`, `KYC_REQUIRED`, `RECIPIENT_NOT_ACTIVE`, and `DAILY_LIMIT_EXCEEDED`. Precedence when multiple conditions fail simultaneously must be defined separately; the tests below intentionally break one condition at a time.

### 9.2. Defining equivalence partitions

| ID | Condition | Partition | Representative | Expected |
| --- | --- | --- | --- | --- |
| A-V1 | Integer in [10,000, 50,000,000] | Valid amount | 1,000,000 | Passes amount check |
| A-I1 | Missing/null | No amount | null/omitted | AMOUNT_REQUIRED |
| A-I2 | Not an integer | Wrong type | `"100000"`, `10000.5`, `true` | AMOUNT_TYPE_INVALID per JSON contract |
| A-I3 | Integer < 10,000 | Below min | 9,999 | AMOUNT_OUT_OF_RANGE |
| A-I4 | Integer > 50,000,000 | Above max | 50,000,001 | AMOUNT_OUT_OF_RANGE |
| A-I5 | Unparseable/overflow | Outside supported representation | Huge numeric string | Rejected per schema/validation contract |

Note: If the API contract permits numeric strings or decimals with rounding rules, adjust partitions and expected results to match that contract. Do not assume every API rejects the same data types.

### 9.3. Boundary value analysis

For closed domain [10,000, 50,000,000] VND:

| Test ID | Amount (VND) | Position | Expected |
| --- | ---: | --- | --- |
| B1 | 9,999 | min - 1 | Rejected |
| B2 | 10,000 | min | Accepted if other conditions valid |
| B3 | 10,001 | min + 1 | Accepted if other conditions valid |
| B4 | 30,000,000 | Interior | Accepted if other conditions valid |
| B5 | 49,999,999 | max - 1 | Accepted if other conditions valid |
| B6 | 50,000,000 | max | Accepted if other conditions valid |
| B7 | 50,000,001 | max + 1 | Rejected |

Cases B2, B3, B5, and B6 require valid account, recipient, and sufficient daily limit so another rule does not block them first. If remaining daily limit is lower than `amount`, the test fails to isolate the amount boundary.

### 9.4. Boundary of remaining daily limit

Assume remaining daily limit is 1,000,000 VND and `amount` is within the valid domain:

| Test ID | Amount | Remaining limit | Expected |
| --- | ---: | ---: | --- |
| L1 | 999,999 | 1,000,000 | Accepted |
| L2 | 1,000,000 | 1,000,000 | Accepted if rule is `amount <= remaining` |
| L3 | 1,000,001 | 1,000,000 | DAILY_LIMIT_EXCEEDED |

This test isolates the daily limit boundary from the min/max amount boundary. If amount 50,000,001 exceeds both max and daily limit, you cannot tell which rule was evaluated first unless the contract defines precedence.

### 9.5. Invalid class tests for account and recipient

| Test ID | Account | KYC | Recipient | Amount/limit | Expected |
| --- | --- | --- | --- | --- | --- |
| S1 | LOCKED | VERIFIED | ACTIVE | Valid/sufficient | ACCOUNT_NOT_ACTIVE |
| S2 | ACTIVE | PENDING | ACTIVE | Valid/sufficient | KYC_REQUIRED |
| S3 | ACTIVE | VERIFIED | INACTIVE | Valid/sufficient | RECIPIENT_NOT_ACTIVE |
| S4 | ACTIVE | VERIFIED | ACTIVE | Amount > remaining | DAILY_LIMIT_EXCEEDED |

Each test keeps all other conditions valid to pinpoint the violated rule.

### 9.6. Verifying error handling and side effects

For each invalid case, do not assert only the error code. Check:

- HTTP/status or result type per contract.
- Error code and field path.
- No transfer record created.
- Account balance unchanged.
- No `TransferCompleted` event emitted.
- No gateway/ledger side effect called if validation must occur first.
- Logs contain no passwords, tokens, or sensitive data.

If the system writes an audit record for rejections, that is a permitted side effect and needs its own expected result. Do not apply “no side effects whatsoever” rigidly when policy requires auditing.

### 9.7. Decision table for business conditions

| Rule | Account ACTIVE | KYC VERIFIED | Recipient ACTIVE | Daily limit sufficient | Expected |
| --- | --- | --- | --- | --- | --- |
| D1 | Yes | Yes | Yes | Yes | Success |
| D2 | No | Yes | Yes | Yes | ACCOUNT_NOT_ACTIVE |
| D3 | Yes | No | Yes | Yes | KYC_REQUIRED |
| D4 | Yes | Yes | No | Yes | RECIPIENT_NOT_ACTIVE |
| D5 | Yes | Yes | Yes | No | DAILY_LIMIT_EXCEEDED |

This table establishes a baseline for independent rules. You can add multi-fault cases if error precedence or security of error responses is an important requirement.

### 9.8. Coverage rationale

| Test group | Risk checked | Why needed |
| --- | --- | --- |
| A-V1 | Valid path | Verifies valid requests are not rejected |
| A-I1, A-I2 | Missing/wrong data type | Prevents parser or validation mishandling |
| A-I3, A-I4 | Out of range | Catches missing range validation |
| B1-B7 | Off-by-one at min/max | Catches wrong `<`, `<=`, `>`, `>=` |
| L1-L3 | Remaining limit | Prevents exceeding daily limit |
| S1-S4/D2-D5 | State and eligibility | Verifies independent business rules |
| Invalid side-effect checks | Transaction integrity | Prevents debiting or creating transfer on rejection |
| Success invariant | Recorded exactly once | Prevents duplicate transfer/debit |

Not every test needs to run through the UI. Unit tests can cover range checks; component/integration tests verify account status, daily limits, and ledger; system/acceptance tests select representative transfer flows.

## 10. Code examples for representative test data

The Python/pytest example below illustrates expressing boundary cases. Calls target a hypothetical service; real tests must use project APIs or components and an independent oracle.

```python
import pytest


@pytest.mark.parametrize(
    ("amount", "expected_error"),
    [
        (9_999, "AMOUNT_OUT_OF_RANGE"),
        (10_000, None),
        (10_001, None),
        (30_000_000, None),
        (49_999_999, None),
        (50_000_000, None),
        (50_000_001, "AMOUNT_OUT_OF_RANGE"),
    ],
)
def test_transfer_amount_boundaries(
    transfer_service,
    valid_account,
    active_recipient,
    amount,
    expected_error,
):
    result = transfer_service.validate(
        account=valid_account,
        recipient=active_recipient,
        amount=amount,
        remaining_daily_limit=50_000_000,
    )

    if expected_error is None:
        assert result.accepted is True
    else:
        assert result.error_code == expected_error
```

The snippet above only illustrates range assertions. Real success tests must check transfer records, ledger debits, and idempotency per contract; rejected tests must verify no unintended side effects.

### 10.1. Checking invalid types and absence of side effects

```python
@pytest.mark.parametrize(
    "amount",
    [None, "100000", 10000.5, True, "abc"],
)
def test_invalid_amount_is_rejected_without_debit(
    transfer_service,
    valid_account,
    active_recipient,
    ledger_spy,
    transfer_repository,
    amount,
):
    result = transfer_service.transfer(
        account=valid_account,
        recipient=active_recipient,
        amount=amount,
    )

    assert result.accepted is False
    assert result.error_code in {
        "AMOUNT_REQUIRED",
        "AMOUNT_TYPE_INVALID",
    }
    ledger_spy.debit.assert_not_called()
    assert transfer_repository.created_count == 0
```

This example assumes the service rejects before calling the ledger and repository. If the contract requires writing an audit record, verify the audit separately rather than treating every write as wrong.

## 11. Purposeful combination design

In the transfer example, factors include:

- Amount class: valid, below min, above max, invalid type.
- Account: active, locked.
- KYC: verified, pending.
- Recipient: active, inactive.
- Daily limit: sufficient, insufficient.

Running all combinations scales up rapidly. Choose a strategy:

1. Use EP/BVA for `amount`.
2. Use a decision table for account/KYC/recipient/limit rules.
3. Test each invalid rule individually to verify errors.
4. Add high-risk combinations like locked account combined with over-limit amount if error precedence/security matters.
5. Use pairwise for lower-risk auxiliary configs interacting mostly in pairs.
6. Use exhaustive testing for a small space where every combination matters.

### 11.1. Do not use pairwise as a substitute for business analysis

Pairwise can miss defects triggered only when three conditions hold together, e.g.:

- Account in `PENDING_CLOSURE` state.
- KYC near expiration.
- Recipient in a restricted tier.

If business logic has a rule combining three conditions, create a targeted test for that combination even if pairwise already ran.

### 11.2. Separate single-fault and multi-fault tests

When testing multiple failing conditions simultaneously, outcomes may depend on validation order. Maintain:

- Single-fault tests: only one condition fails to verify each rule.
- Multi-fault tests: multiple conditions fail to verify error precedence or non-disclosure of sensitive info.

Do not infer precedence from code execution order if the contract has not defined it.

## 12. Designing expected results for errors and exceptions

An invalid test's expected result should define:

| Component | Question |
| --- | --- |
| Error category | Input, business, permission, or dependency error? |
| Error code | Which stable code can clients handle? |
| Status | Which HTTP/status/result type per contract? |
| Field path | Does it pinpoint the faulty field? |
| Message | Is it clear without leaking internals? |
| State | What state does the entity retain after rejection? |
| Side effects | Which writes, debits, events, notifications occur or do not occur? |
| Retry | Is retry allowed; is retry safe/idempotent? |
| Observability | What logs/metrics/audits must be recorded? |

### 12.1. Distinguishing validation errors and operational errors

- Validation error: input or business condition not accepted.
- Authorization error: caller lacks permission.
- Not-found/resource error: resource does not exist or is inaccessible per policy.
- Conflict/state error: current state forbids the action.
- Operational error: dependency, network, or system resource failure.

Do not convert an operational failure into a validation error just to simplify testing. Error categories must reflect the contract and support proper client/ops handling.

### 12.2. Testing retries and idempotency

For financial transactions, duplicate-request tests need to verify:

- Does the same idempotency key create a single logical transaction?
- Does retrying after a timeout return the same result or appropriate state?
- No double debiting.
- Events are not emitted redundantly per contract.

This is a distinct test group from invalid inputs; it is not merely a boundary value.

## 13. Preparing and managing test data

### 13.1. Data must be reproducible

Record:

- Test ID and data set ID.
- Input values and units.
- Initial states of account/recipient.
- Remaining limit.
- Timezone/clock if rules have time limits.
- Seed if randomized.
- Build/environment.

### 13.2. Data must be isolated

- Create dedicated test accounts and recipients.
- Use unique IDs per test/run.
- Do not share mutable accounts across parallel tests.
- Clean up by ownership.
- Do not reset other teams' data.

### 13.3. Sensitive data

Do not use real account numbers, names, or personal information in examples/documentation. Use synthetic or approved data; mask secrets and identifiers when saving evidence.

### 13.4. Avoid meaningless invalid data

Invalid data should represent a plausible rule violation at a boundary. A million-character string belongs in load/DoS testing, not basic validation suites without safety goals and limits. For huge values, test boundaries per schema/implementation limits in a controlled environment.

## 14. Evaluating coverage and test selection rationale

Coverage is not just test count. Check whether each class, boundary, and rule has evidence.

### 14.1. Coverage matrix

| Requirement/risk | EP | BVA | Combination | Error handling | Evidence |
| --- | --- | --- | --- | --- | --- |
| Valid amount | A-V1 | B2-B6 | Combined with sufficient limit | Success result | Transfer/ledger state |
| Amount below/above range | A-I3/A-I4 | B1/B7 | Single-fault | Error code, no debit | Response and state |
| Wrong type/missing | A-I1/A-I2 | Not primary focus | Single-fault | Field/type error | Request/response |
| Daily limit | Limit partitions | L1-L3 | Amount × remaining limit | DAILY_LIMIT_EXCEEDED | Balance/transfer state |
| Account/KYC/recipient | State partitions | State transitions if any | Decision table | Error precedence | State and audit |
| Repeated requests | Idempotency class | Retry/time boundary | Concurrent duplicate | Conflict/replay handling | One logical transfer |

### 14.2. Coverage rationale

For each test, answer:

- Which equivalence class does it represent?
- Which boundary does it verify?
- Which rule or interaction does it confirm?
- Which risk/requirement ID does it carry?
- Which evidence proves the expected result?
- Which cases remain untested?

### 14.3. Do not confuse test count with coverage

A suite of 100 tests using only normal data can be weaker than 12 tests targeting the right classes, boundaries, and rules. Conversely, 12 tests are insufficient if multiple independent states or risks go unrepresented. Evaluate by risk traceability and defect-detection power, not raw test count.

## 15. Test design review workflow

Before adding tests to a suite:

1. Do requirements/contracts have a version and owner?
2. Are data domains and units clear?
3. Does EP cover key valid and invalid classes?
4. Does BVA test both inside and outside boundaries?
5. Do combinations involve rule interactions needing decision tables/exhaustive checks?
6. Does pairwise have gaps needing targeted tests?
7. Are expected results independent and concrete?
8. Does error handling verify state/side effects?
9. Is test data reproducible and isolated?
10. Does every test have coverage rationale and traceability?

## 16. Common mistakes

| Anti-pattern | Consequence | Improvement |
|---|---|---|
| Testing only one normal value | Misses off-by-one and invalid classes | Add EP and BVA |
| Testing only min/max | Misses values right outside boundaries | Add min-1, min+1, max-1, max+1 for discrete domains |
| Merging all bad inputs into one class | Misses distinct error codes/behaviors | Separate classes by rule and expected result |
| Using actual as expected | Risks accepting existing defects | Use an independent oracle |
| Asserting only HTTP 400 | Unknown which error or side effect occurred | Assert error code, field, state, and side effects |
| Running all combinations blindly | Suite bloats with useless cases | Use decision tables, pairwise, and risk-based selection |
| Assuming pairwise catches all interactions | Misses 3-way bugs or special rules | Add targeted combinations |
| Using shared test data | Collisions and order dependencies | Dedicated IDs/namespaces, cleanup by ownership |
| Not checking invalid side effects | Rejected requests still mutate data | Read back state and verify no unintended write |
| Omitting case rationale | Hard to maintain when requirements change | Trace partition/boundary/risk |
| Guessing rules on ambiguous specs | Unauthorized expected results | Get owner confirmation before locking |

## 17. Practice exercises

### Exercise 1 — Equivalence partitioning

A quantity field allows integers from 1 to 20. Values must not exceed available stock.

**Tasks:**

1. Divide into valid and invalid partitions.
2. Pick at least one representative per class.
3. State expected results.

**Suggested answer:**

- Valid: integer 1..20 and <= stock.
- Invalid: missing/null, wrong type, <1, >20, greater than stock.
- Separate cases for `stock == 0`, `stock == quantity`, and `stock < quantity`.
- Expected results include accepted/rejected, contract error codes, and post-operation stock state.

### Exercise 2 — Boundary value analysis

A booking date field accepts from the current day up to 90 days ahead, in the business timezone.

**Tasks:** Pick values immediately before, at, and after both boundaries; note what needs clarification.

**Suggested answer:**

- Yesterday, today, tomorrow.
- Day 89, 90, and 91 from the defined reference point.
- Clarify whether “90 days” means calendar days or 90 × 24 hours; timezone, cutoff time, and inclusive/exclusive boundaries.

### Exercise 3 — Invalid classes and error handling

An API requires `amount` to be a positive integer, yet receives `null`, string `"1000"`, decimal `1000.5`, and negative numbers.

**Tasks:** Classify each input and propose expected results.

**Suggested answer:**

- `null`: required/null rule.
- string: type rule if schema requires integer.
- decimal: type/precision rule.
- negative: range/business rule.
- For each, verify error code, field path, and no debit/transfer created.

### Exercise 4 — Decision table

An operation requires an ACTIVE user, verified identity, appropriate role, and resource belonging to the right tenant.

**Tasks:** Write a decision table for success and each single violated condition. Pick one multi-fault case if a security rule applies.

**Suggested answer:** One success rule when all four conditions hold; four rejection rules corresponding to inactive, unverified, missing role, and wrong tenant. A multi-fault case verifies resource existence is not leaked if required by policy.

### Exercise 5 — Evaluating coverage rationale

A suite has 6 tests: three normal values, one min, one max, and one invalid type. Requirements also include daily limits and account states.

**Tasks:** Point out gaps and propose additional tests.

**Suggested answer:** Missing outside-boundary, remaining-limit boundary, account states, KYC/recipient rules, invalid missing/null, and no-side-effect checks. Add by risk; do not just add more normal values.

### Exercise 6 — Transfer worked example

Given `amount` domain [10,000, 50,000,000] VND and remaining daily limit 1,000,000 VND:

**Tasks:**

1. Determine expected results for amounts 9,999, 10,000, 10,001, 1,000,000, and 1,000,001.
2. Identify preconditions to hold constant.
3. List evidence to collect for rejected cases.

**Suggested answer:**

- 9,999: below min, rejected.
- 10,000 and 10,001: valid amount, sufficient limit, accepted if account/KYC/recipient valid.
- 1,000,000: equals remaining limit, accepted under `<=` rule.
- 1,000,001: exceeds remaining limit, rejected.
- Keep account ACTIVE, KYC VERIFIED, recipient ACTIVE, and data isolated.
- Evidence: request, error code, correlation ID, transfer read-back, before/after balances, and events/outbox per claim.

## 18. Checklist for completing a representative test suite

### Test basis and oracle

- [ ] Requirements/contracts have version and owner.
- [ ] Data domains, units, precision, and inclusive/exclusive rules are clear.
- [ ] Expected results are determined independently of the implementation.

### Equivalence partitions

- [ ] Valid partitions exist.
- [ ] Invalid partitions exist across type, syntax, range, state, and rules.
- [ ] Classes with differing expected results are separated.
- [ ] Each important class has a representative value.

### Boundary values

- [ ] Tested at boundaries.
- [ ] Tested immediately inside and outside boundaries.
- [ ] Date/time, length, precision, and unit boundaries considered where relevant.

### Combinations and error handling

- [ ] Decision table exists for interacting rules.
- [ ] Pairwise used only where fitting; multi-way risks have targeted tests.
- [ ] Single-fault and multi-fault cases are distinguished.
- [ ] Error codes, states, and side effects are verified.

### Data and coverage

- [ ] Test data is reproducible and isolated.
- [ ] Coverage rationale and traceability exist.
- [ ] Untested gaps and limits are explicitly documented.
- [ ] Cleanup and sensitive data are managed per policy.

---

## Key Takeaways

Designing representative tests starts from requirements and oracles, then partitions data into equivalence classes, selects boundary values, and adds combinations by risk. Normal data verifies common paths; boundary data catches limit bugs; invalid classes verify validation, error handling, and state integrity. With multiple conditions, use decision tables to clarify rules, pairwise to trim combinations where appropriate, and targeted/exhaustive tests for critical interactions. Expected results must be specific, independent of the implementation, and cover allowed or prohibited side effects. **A good test suite is judged by the risks and data classes it represents and the evidence it produces, not merely by its test case count.**

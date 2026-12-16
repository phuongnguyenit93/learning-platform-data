# Designing a Test Suite for Forms Using Equivalence Partitioning and Boundary Value Analysis

Test design for forms often starts by trying a few valid and invalid values in each input box. That approach easily misses data classes, boundary points, and interactions across multiple fields. A form may validate each field individually yet still behave incorrectly when the user submits multiple errors at once, enters whitespace, uses Unicode characters, or sends requests that bypass browser-side checks.

This hands-on exercise walks from a form specification to an executable test suite. We will decompose requirements, identify equivalence partitions for each field, select boundary values, design form-level tests, document expected results, and trace tests back to the rules they protect.

In **VALIDATION_TESTING_TEST_DESIGN**, the goal is to turn requirements and business rules into test cases with clear inputs, expectations, and traceability. Equivalence partitioning helps select representatives from input groups that share the same behavior; boundary value analysis focuses on points at the allowed limits where defects frequently occur. Combining both techniques allows a test suite to achieve meaningful coverage without trying every possible input value.

## 1. Practice Problem: Workshop Registration Form

Suppose the product has a registration form for attending a workshop. Users fill in their information, accept the terms, and submit the form. The system validates data in the browser and on the server, then creates a registration record.

The agreed business specification is as follows. These are rules for the exercise; in a real project, testers must confirm each rule with the product owner before creating tests.

| Field | Rule |
|---|---|
| Full name | Required; after trimming leading/trailing whitespace and normalizing to Unicode NFC, length is 2 to 80 code points; contains only letters, combining marks, spaces, hyphens, and apostrophes |
| Email | Required; trim leading/trailing whitespace; valid email syntax per application rules; maximum 254 characters; emails are compared case-insensitively when checking for duplicate registrations |
| Number of attendees | Required; integer from 1 to 5; after trimming, only ASCII digits are accepted; decimals, negative numbers, or symbols are not accepted |
| Notes | Optional; maximum 500 code points after NFC normalization; allows letters, numbers, punctuation, and line breaks |
| Accept terms | Must be checked |
| Workshop status | Accepts registrations only when status is OPEN |
| Submit form | If data is valid and no duplicate registration exists, create exactly one record and display confirmation |

Form-wide rules:
- Validation errors must be attached to the right field or the right form level.
- When there is an error, do not create a registration record.
- Valid user-entered data is retained when the form displays errors.
- The server must enforce the same critical rules as the browser; never trust data simply because the client checked it.
- An email already registered for the same workshop must not create a second record. Email comparison is case-insensitive and ignores leading/trailing whitespace.
- If the workshop is CLOSED, the request is rejected and no record is created.

### 1.1. Clarifying What Is Underspecified

Before writing tests, ambiguities must be uncovered. For example:
- Are "80 characters" counted by bytes, code points, or user-perceived characters?
- Is a plus sign accepted in the local part of an email?
- Are consecutive spaces allowed inside a name?
- Do notes count line-break characters toward the length limit?
- If the workshop transitions to CLOSED right during submission, which state is the source of decision?
- When multiple requests registering the same email arrive concurrently, where does the system prevent duplicates?

In this exercise, name and note lengths are counted in Unicode code points after NFC; email length is counted in ASCII characters of the trimmed email string; consecutive spaces inside a name are accepted; the server is the final authority for workshop status and email uniqueness. These assumptions make expected results testable.

If the product has not decided on a point, do not turn a guess into an expected result. Record the clarification question and mark the test as blocked until the rule is established.

## 2. Decomposing Requirements into Test Conditions

First, convert the specification into rules with stable IDs. IDs link requirements, test cases, automation, and execution results.

| Rule ID | Condition to Check | Expected Behavior |
|---|---|---|
| FRM-NAME-01 | Full name is required | Empty value after trim is rejected |
| FRM-NAME-02 | Name length from 2 to 80 | 2 and 80 are accepted; outside range is rejected |
| FRM-NAME-03 | Valid name character set | Letters, combining marks, spaces, hyphens, apostrophes are accepted |
| FRM-EMAIL-01 | Email is required and follows application syntax | Valid email is accepted; invalid syntax is rejected |
| FRM-EMAIL-02 | Email maximum 254 characters | 254 is accepted; 255 is rejected |
| FRM-EMAIL-03 | Email is trimmed and compared case-insensitively | No duplicate created due to casing differences or outer whitespace |
| FRM-COUNT-01 | Number of attendees is an integer from 1 to 5 | 1 and 5 are accepted; outside range is rejected |
| FRM-COUNT-02 | Only ASCII digits accepted after trim | Decimals, negative signs, letters, and symbols are rejected |
| FRM-NOTE-01 | Notes are optional | Empty is accepted |
| FRM-NOTE-02 | Notes maximum 500 code points | 500 is accepted; 501 is rejected |
| FRM-TERMS-01 | Terms must be accepted | False or missing checkbox is rejected |
| FRM-EVENT-01 | Workshop must be OPEN | CLOSED does not accept registration |
| FRM-SUBMIT-01 | Only valid data creates a registration | No record when validation fails |
| FRM-SUBMIT-02 | One email can register only once for the same workshop | Duplicate is rejected, no second record created |

From here, we can see the form has two types of conditions:
- **Per-field conditions:** name, email, attendee count, notes, and checkbox.
- **Combined conditions:** workshop status, duplicate email, multiple simultaneous errors, and submit outcome.

Do not write tests only for individual fields and assume the entire form has been tested.

## 3. Equivalence Partitioning for Each Field

Equivalence Partitioning (EP) divides the input domain into groups that the system is expected to handle in the same way. Select one or a few representatives from each partition rather than testing all values.

A partition should include:
- The condition defining the partition.
- One or more representative values.
- The expected result.
- The rationale for why values in the partition share the same behavior.
- The Rule ID being protected.

If two values have different expected results, they should not belong to the same equivalence partition for the rule under consideration.

### 3.1. Full Name

Rule: after trim and NFC, the name has 2–80 code points and contains only allowed characters.

| Partition | Representative Data | Valid? | Expected |
|---|---|---:|---|
| NAME-V1 | Nguyễn An | Yes | Accepted |
| NAME-I1 | A | No | Error: length below minimum |
| NAME-I2 | 81-code-point string | No | Error: length exceeds maximum |
| NAME-I3 | Empty string | No | Required field error |
| NAME-I4 | Whitespace only | No | Becomes empty after trim |
| NAME-I5 | Nguyễn An 2 | No | Contains digit outside character set |
| NAME-I6 | An + control character | No | Disallowed character |
| NAME-V2 | Jean-Luc O'Neil | Yes | Hyphen and apostrophe allowed |
| NAME-V3 | Nguyễn  An | Yes | Consecutive spaces accepted per specification |

Vietnamese accented names are an important case: do not test only ASCII and conclude Unicode support works properly. Two visually identical strings can have different Unicode representations; after NFC, the system must normalize and compute length consistently.

### 3.2. Email

Rule: email is required, valid syntax per application rules, maximum 254 characters. The system trims both ends and checks duplicates case-insensitively.

| Partition | Representative Data | Valid? | Expected |
|---|---|---:|---|
| EMAIL-E1 | linh@example.com | Yes | Accepted |
| EMAIL-E2 | LINH@example.com | Yes | Syntax accepted; normalized for duplicate comparison |
| EMAIL-E3 | Outer whitespace around valid email | Yes | Trimmed then accepted |
| EMAIL-I1 | Empty | No | Required field error |
| EMAIL-I1A | Whitespace only | No | Becomes empty after trim |
| EMAIL-I2 | linh.example.com | No | Missing @ sign |
| EMAIL-I3 | @example.com | No | Missing local part |
| EMAIL-I4 | linh@ | No | Missing domain |
| EMAIL-I5 | linh@@example.com | No | Multiple @ signs |
| EMAIL-I6 | linh@domain | No | Domain has no dot per application rule |
| EMAIL-I7 | linh with internal whitespace | No | Contains internal whitespace |
| EMAIL-I8 | 255-character string with valid syntax | No | Length limit exceeded error |
| EMAIL-S1 | Existing email with different casing | No | Duplicate error |

Syntax errors must be separated from duplicate errors. A duplicate email has valid syntax but cannot be registered again within that workshop context.

For the maximum-length partition, construct syntactically valid data at both 254 and 255 characters. Do not use an arbitrary long string containing syntactically invalid characters and conclude you have tested the length boundary; that test may fail on syntax before reaching the limit.

### 3.3. Number of Attendees

Rule: integer 1–5. After trim, only ASCII digits are accepted.

| Partition | Representative Data | Valid? | Expected |
|---|---|---:|---|
| COUNT-E1 | 1 | Yes | Accepted |
| COUNT-E2 | 3 | Yes | Accepted |
| COUNT-E3 | 5 | Yes | Accepted |
| COUNT-I1 | 0 | No | Below minimum |
| COUNT-I2 | 6 | No | Exceeds maximum |
| COUNT-I3 | -1 | No | Negative sign invalid |
| COUNT-I4 | 1.5 | No | Not an integer |
| COUNT-I5 | abc | No | Not digits |
| COUNT-I6 | Empty or missing | No | Required field error |
| COUNT-E4 | Outer whitespace around number 2 | Yes | Trimmed then accepted |

Because forms sent over HTTP typically represent field values as strings, tests must clearly define parsing behavior. For example, the string "2" is valid form-field input; the string "2.0" is rejected even though it could parse as a floating-point number mathematically equal to 2.

### 3.4. Notes

Rule: optional notes, maximum 500 code points after NFC.

| Partition | Representative Data | Valid? | Expected |
|---|---|---:|---|
| NOTE-E1 | Empty | Yes | Accepted |
| NOTE-E2 | Single character | Yes | Accepted |
| NOTE-E3 | 500 code points | Yes | Accepted |
| NOTE-I1 | 501 code points | No | Length exceeded error |
| NOTE-E4 | Text with Vietnamese accents and line breaks | Yes | Accepted and stored with exact content |

If the specification allows all characters in notes, do not invent restrictions such as "emoji not allowed" or "line breaks not allowed." If the product needs character-set restrictions, document them as a separate rule and partition that rule.

### 3.5. Accept Terms

This is a boolean field with two partitions:
- TERMS-E1: true/checked — valid.
- TERMS-I1: false/unchecked — invalid.

Also test the case where the checkbox is absent from the payload. With standard HTML forms, an unchecked checkbox may omit the key; the backend must interpret the missing state as false and reject it.

### 3.6. Workshop Status

Status is domain state, not user input freely edited by the user.

- EVENT-E1: OPEN — allows registration if fields are valid.
- EVENT-I1: CLOSED — rejects registration.
- EVENT-I2: unknown or nonexistent status — handle safely per contract, do not create a record.

If the system has DRAFT, CANCELLED, or FULL statuses, define expected behavior for each status. Do not lump them into CLOSED if business rules differ.

## 4. Boundary Value Analysis

Equivalence partitioning tells us which groups need representatives. Boundary Value Analysis (BVA) focuses on values just below, at, and just above the limits. Defects commonly appear due to wrong operators, wrong counting units, type casting, or inconsistent pre-/post-normalization checks.

For a closed domain from min to max, the basic set includes:
- min - 1.
- min.
- min + 1.
- max - 1.
- max.
- max + 1.

For length, use exact code-point counts. For attendee count, use neighboring integer values and add invalid-type partitions such as decimals.

### 4.1. Boundaries for Full Name

Limit 2–80 code points:

| Test | Length | Value | Expected |
|---|---:|---|---|
| BVA-NAME-01 | 1 | Below min | Reject |
| BVA-NAME-02 | 2 | At min | Accept |
| BVA-NAME-03 | 3 | Above min | Accept |
| BVA-NAME-04 | 79 | Below max | Accept |
| BVA-NAME-05 | 80 | At max | Accept |
| BVA-NAME-06 | 81 | Above max | Reject |

Strings used for length tests must contain valid characters. If an 81-character test also contains digits, a failure does not prove the length limit.

### 4.2. Boundaries for Email

Limit 254 characters:

| Test | Length | Syntax | Expected |
|---|---:|---|---|
| BVA-EMAIL-01 | 253 | Valid | Accept |
| BVA-EMAIL-02 | 254 | Valid | Accept |
| BVA-EMAIL-03 | 255 | Syntactically valid | Reject due to length |

Data of 254/255 characters should be constructed by a dedicated helper and verified upfront to satisfy syntax rules. If a 255-character email is also syntactically invalid, the test fails to isolate the boundary under test.

### 4.3. Boundaries for Number of Attendees

Limit 1–5:

| Test | Value | Expected |
|---|---:|---|
| BVA-COUNT-01 | 0 | Reject |
| BVA-COUNT-02 | 1 | Accept |
| BVA-COUNT-03 | 2 | Accept |
| BVA-COUNT-04 | 4 | Accept |
| BVA-COUNT-05 | 5 | Accept |
| BVA-COUNT-06 | 6 | Reject |

Invalid-type partitions such as -1, 1.5, abc, and empty string need separate tests because they test parsing/type validation, not merely integer range boundaries.

### 4.4. Boundaries for Notes

Limit 0–500 code points:

| Test | Length | Expected |
|---|---:|---|
| BVA-NOTE-01 | 0 | Accept |
| BVA-NOTE-02 | 1 | Accept |
| BVA-NOTE-03 | 499 | Accept |
| BVA-NOTE-04 | 500 | Accept |
| BVA-NOTE-05 | 501 | Reject |

Empty notes are valid because the field is optional. Do not apply required-field rules like name and email to this field.

## 5. Combining EP and BVA to Create Test Cases

EP and BVA complement each other:
- EP helps select representatives of valid and invalid partitions.
- BVA selects points close to the limits of numeric or length partitions.
- Interaction tests verify interdependent rules or form-wide outcomes.

There is no need to generate every combination across all fields. With 5 fields having multiple partitions, a Cartesian product can generate thousands of combinations that provide little additional information. Instead:
1. Test each partition and boundary independently.
2. Include one nominal case with all valid data.
3. Create combined tests for cross-field rules or state.
4. Create multi-error simultaneous tests to verify how the form responds.
5. Use pairwise or risk-based combinations if fields have complex interactions.

### 5.1. Field-Level Test Cases

| Test ID | Rule | Input / Precondition | Expected Result |
|---|---|---|---|
| FORM-NAME-01 | FRM-NAME-01 | Empty name | Show required error; do not submit |
| FORM-NAME-02 | FRM-NAME-02 | Name length 1 code point | Below-min error |
| FORM-NAME-03 | FRM-NAME-02 | Name length 2 code points | Valid |
| FORM-NAME-04 | FRM-NAME-02 | Name length 80 code points | Valid |
| FORM-NAME-05 | FRM-NAME-02 | Name length 81 code points | Exceeds-max error |
| FORM-NAME-06 | FRM-NAME-03 | Name contains digits | Character error |
| FORM-NAME-07 | FRM-NAME-03 | Name with valid Unicode Vietnamese accents | Accepted after NFC |
| FORM-EMAIL-01 | FRM-EMAIL-01 | Valid email | Accepted |
| FORM-EMAIL-02 | FRM-EMAIL-01 | Email missing @ | Syntax error |
| FORM-EMAIL-03 | FRM-EMAIL-02 | Valid 254-character email | Accepted |
| FORM-EMAIL-04 | FRM-EMAIL-02 | Syntactically valid 255-character email | Length error |
| FORM-EMAIL-05 | FRM-EMAIL-03 | Already-registered email with different casing | Duplicate error |
| FORM-COUNT-01 | FRM-COUNT-01 | Attendee count = 0 | Below-min error |
| FORM-COUNT-02 | FRM-COUNT-01 | Attendee count = 1 | Accepted |
| FORM-COUNT-03 | FRM-COUNT-01 | Attendee count = 5 | Accepted |
| FORM-COUNT-04 | FRM-COUNT-01 | Attendee count = 6 | Exceeds-max error |
| FORM-COUNT-05 | FRM-COUNT-02 | Attendee count = 1.5 | Data-type error |
| FORM-COUNT-06 | FRM-COUNT-02 | Attendee count = abc | Data-type error |
| FORM-NOTE-01 | FRM-NOTE-01 | Empty notes | Accepted |
| FORM-NOTE-02 | FRM-NOTE-02 | Notes 500 code points | Accepted |
| FORM-NOTE-03 | FRM-NOTE-02 | Notes 501 code points | Exceeds-max error |
| FORM-TERMS-01 | FRM-TERMS-01 | Checkbox unchecked | Terms error |
| FORM-TERMS-02 | FRM-TERMS-01 | Checkbox checked | Field condition accepted |

This table is a representative set, not an upper bound. Values 3, 79, 253, 499, and other email syntax partitions can be added to a parameterized test suite to thoroughly verify all identified boundaries and partitions.

### 5.2. Form-Wide Test Cases

| Test ID | Precondition and Input | Action | Expected Result |
|---|---|---|---|
| FORM-ALL-01 | All fields valid; event OPEN; email does not exist | Submit | Create exactly 1 record; show confirmation |
| FORM-ALL-02 | Invalid name, other fields valid | Submit | Error attached to name field; no record created |
| FORM-ALL-03 | Invalid email syntax, invalid attendee count | Submit | Display both errors; no record created |
| FORM-ALL-04 | Checkbox missing in payload | Send request to server | Reject; no record created |
| FORM-ALL-05 | Event CLOSED, all fields valid | Submit | Reject due to status; no record created |
| FORM-ALL-06 | Existing email with different uppercase/lowercase | Submit | Duplicate rejected; record count does not increase |
| FORM-ALL-07 | Form has multiple errors and some valid fields | Submit | Show errors; retain valid data per rules |
| FORM-ALL-08 | Client validation bypassed, invalid data sent directly to API | Submit API | Server rejects; no record created |
| FORM-ALL-09 | Double-click or resend same request after success | Repeat submit | Do not create duplicate registration per idempotency or uniqueness contract |
| FORM-ALL-10 | Two concurrent requests using the same email and event | Concurrent submit | Only one registration created; the other request receives appropriate duplicate result |

FORM-ALL-09 applies only if the product contract requires safe repeat-submit handling. If the system does not yet promise idempotency, confirm the expected behavior and distinguish it from the unique-email rule. FORM-ALL-10 is an integration/concurrency test; it cannot be replaced by two sequential submissions.

## 6. Writing Test Cases Clearly Enough to Execute

A good test case does not merely state "enter invalid email." It must specify concrete data, state, actions, and results.

Template:

| Field | Content |
|---|---|
| Test ID | FORM-EMAIL-04 |
| Requirement / Rule | FRM-EMAIL-02 |
| Objective | Reject email exceeding maximum limit |
| Preconditions | Workshop OPEN; email does not exist |
| Test data | Syntactically valid email, exactly 255 characters long |
| Steps | Fill valid fields; enter email; submit |
| Expected result | Error EMAIL_TOO_LONG attached to email field; no record created |
| Test level | API integration or UI validation |
| Priority | High |
| Evidence | Response/error code and query verifying no new record |

Expected results should include:
- **Functional outcome:** accept/reject, status, or record created.
- **Validation outcome:** field error code or form-level error.
- **Side effect:** whether or not data is persisted.
- **Integrity:** data is not truncated or altered outside rules.

Do not assert only UI text messages if the goal also includes data persistence. You can check stable error codes at the API and check localized message rendering in a separate UI test.

## 7. Separating Client-Side and Server-Side Validation Tests

The browser helps users fix data early, but it is not a trust boundary. Requests can be sent using curl, scripts, an outdated mobile app, or a modified client.

### 7.1. Client-Side Validation

Verify:
- Required fields are flagged before submission.
- Boundaries are handled properly in the UI.
- Errors are attached to the right input.
- Focus or accessibility behavior is appropriate if required.
- Entered data is not cleared when errors occur.
- No request is sent if the form is blocked client-side by design.

### 7.2. Server-Side Validation

Verify:
- Requests with missing fields or wrong types are rejected.
- Boundaries are re-verified on the server.
- A client sending out-of-range values cannot bypass validation.
- Duplicate email is checked within the workshop context.
- A CLOSED event does not accept registrations.
- No record is created when validation fails.
- Two concurrent requests cannot both bypass the uniqueness constraint.

A test suite running only in the browser does not prove server-side validation is safe. API/integration tests sending payloads directly are required.

## 8. Checking Data Normalization Before and After Validation

Trimming and Unicode normalization can alter the data used to check length or duplicates. The processing order must match the specification.

For example:
- Name with leading/trailing whitespace: trim first, then compute length.
- Unicode name in decomposed form: normalize to NFC first, then count code points.
- Email with outer whitespace: trim first, then validate syntax.
- Email with different casing: normalize according to the published duplicate rule.
- Notes with newlines: preserve valid content and count newlines according to the specified counting rule.

A boundary test is accurate only when you know whether the system counts before or after normalization. If client and server execute in different orders, the same input can be accepted by the client and rejected by the server, or vice versa.

### 8.1. Avoiding Ambiguous Unicode Test Data

For Unicode strings, UTF-8 byte count, code-point count, and grapheme-cluster count can differ. If a requirement says "characters," the product owner must choose the counting method. In this exercise, the rule explicitly specifies code points after NFC. Therefore, test-data helpers must count code points accurately rather than using byte length.

## 9. Selecting Combined Tests Without Creating a Combinatorial Explosion

If you test every partition of every field together, the number of combinations grows rapidly. For example, just 4 partitions per field across 5 fields produces 1,024 combinations. Most combinations provide no extra evidence when fields are independent.

Approach:
1. Cover each equivalence class and boundary independently.
2. Create one nominal test with all valid fields.
3. Test cross-field rules such as duplicate email and event state.
4. Test a few error combinations to verify the form displays multiple errors.
5. Use pairwise for fields that have significant interactions without requiring all combinations.
6. Reserve concurrency tests for uniqueness or capacity when race-condition risk exists.

### 9.1. When Is Pairwise Needed?

Pairwise is useful when multiple parameters can interact, for example:
- Browser and input type.
- Locale and number formatting.
- Workshop status and user permissions.
- Client version and API validation behavior.

Pairwise ensures every pair of values appears in at least one test according to the chosen model; it does not guarantee catching defects that occur only when three or more conditions happen together. For high risk, design specific combinations based on business rules.

### 9.2. Do Not Replace Boundary Tests with Pairwise

Pairwise is a parameter-combination technique. It does not automatically generate values just below, at, and above boundaries. First identify partitions and boundaries; then decide how to combine cases together.

## 10. Traceability from Rules to Tests and Evidence

Every test should link to the rule it protects. One rule can have multiple tests; one form-level test can verify multiple rules if its inputs and oracle prove each of those rules.

Example mapping:

| Rule ID | Test IDs | Evidence |
|---|---|---|
| FRM-NAME-02 | BVA-NAME-01 to BVA-NAME-06 | Validation result and error code |
| FRM-EMAIL-02 | BVA-EMAIL-01 to BVA-EMAIL-03 | Email boundary accepted/rejected |
| FRM-COUNT-01 | BVA-COUNT-01 to BVA-COUNT-06 | Integer validation result |
| FRM-NOTE-02 | BVA-NOTE-01 to BVA-NOTE-05 | Length after NFC |
| FRM-TERMS-01 | FORM-TERMS-01, FORM-TERMS-02 | Checkbox state and response |
| FRM-EVENT-01 | FORM-ALL-05 | No record created when CLOSED |
| FRM-EMAIL-03 | FORM-ALL-06, FORM-ALL-10 | Duplicate and concurrency evidence |
| FRM-SUBMIT-01 | FORM-ALL-01 to FORM-ALL-08 | Record count and form response |

When a test fails, readers can locate the related rule. When a rule changes, the team can identify which tests need review.

## 11. Prioritizing Tests by Risk

Not all fields carry equal consequences. Wrong attendee counts can affect capacity; duplicate registrations can miscount available seats; wrong notes may only affect secondary content.

You can prioritize by:
- Impact if invalid data is accepted.
- Likelihood of the defect.
- Exposure: frequency and number of affected users.
- Detectability before consequences occur.
- Cost or difficulty of recovery.

For example:
- **High:** exceeding allowed attendee count, duplicate email, submitting when event is CLOSED, server-side validation bypass.
- **Medium:** name/email at length boundaries, normalization, multiple simultaneous errors.
- **Low:** presentation of minor secondary messages if they do not affect form completion.

Priority levels are examples. Teams should adjust them according to the product, seat capacity, personal data, and actual operational impact.

## 12. Recommended Compact Test Suite

After EP and BVA analysis, the suite can be organized into groups:

| Group | Content | Purpose |
|---|---|---|
| Field partitions | Valid/invalid partition representatives per field | Verify validation rules |
| Boundary suite | min-1, min, min+1, max-1, max, max+1 | Catch operator and limit bugs |
| Form integration | All valid, multiple errors, data retention, no record created | Verify form-wide outcomes |
| State/business rules | Event OPEN/CLOSED, duplicate email | Verify state- and data-dependent rules |
| Security/bypass | Send invalid payload directly to server | Verify server does not trust client |
| Concurrency | Two requests with same email concurrently | Verify uniqueness at persistence level |

This is a goal-based structure, not necessarily six separate files or six separate test suites. Frameworks can use parameterized tests for values in the same partition, provided each row has its own name and result in the report.

## 13. Common Test Design Mistakes

| Mistake | Why It Is Insufficient | How to Fix |
|---|---|---|
| Testing only one valid and one invalid value | Misses distinct partitions | List equivalence classes first |
| Testing only min and max | Misses just below and just above boundaries | Use min-1/min/min+1 and max-1/max/max+1 |
| Using data violating multiple rules at once | Unclear which validation caused failure | Isolate each rule before testing combined errors |
| 255-character email with invalid syntax | Test fails to isolate length boundary | Construct syntactically valid emails on both sides |
| Counting Unicode length by bytes | Expected result mismatches rule | Use the exact counting unit specified |
| Testing only client validation | Can be bypassed | Send payloads directly to the server |
| Asserting only error message text | Unknown whether data was saved | Check both response and persistence |
| Not testing multiple simultaneous errors | Form may show only one error or clear data | Check field errors and input retention |
| Not testing concurrent duplicates | Race condition can create two records | Integration test with concurrent requests |
| Generating all parameter combinations | Large suite, many low-value tests | Select combinations by interaction and risk |

## 14. Practical Workflow from Specification to Test Suite

1. **Read requirements:** identify each field, data type, rule, and submit outcome.
2. **Clarify ambiguities:** counting units, normalization, syntax, state, and duplicates.
3. **Assign Rule IDs:** split requirements into testable conditions.
4. **Build equivalence partitions:** valid, invalid, and special-state groups.
5. **Select boundaries:** determine min/max and near-boundary values.
6. **Create test data:** ensure data violates only the specific rule under test.
7. **Write test cases:** include ID, preconditions, input, steps, expected result, and oracle.
8. **Add form-level tests:** check multiple errors, data retention, submit, and side effects.
9. **Test server-side:** client bypass, duplicates, and concurrency where needed.
10. **Link traceability:** connect Rule IDs with Test IDs and evidence.
11. **Prioritize by risk:** run high-impact tests early.
12. **Review coverage:** verify partitions, boundaries, combinations, and remaining gaps.

### 14.1. Pre-Completion Design Checklist

- Does each field have clear valid and invalid partitions?
- Are partitions with different expected results separated?
- Does every numeric or length limit have tests below, at, and above the boundary?
- Do boundary tests use valid data for other attributes?
- Are trim and Unicode normalization rules clear?
- Are required fields, optional fields, and missing-payload checkboxes tested?
- Are multiple simultaneous errors and data retention tested?
- Are workshop status and duplicate email tested?
- Is the server tested independently of the client?
- Do tests verify no record is created when validation fails?
- Does each test have a Rule ID and concrete expected result?
- Are combinations selected based on interactions and risk?
- Have remaining ambiguities been recorded as questions for confirmation?

## 15. Conclusion

Designing form tests using equivalence partitioning and boundary value analysis must begin with a clear specification. Equivalence partitioning identifies input groups that share the same expected behavior; boundary value analysis selects points near limits where defects typically occur. Then, form-wide tests verify interactions, state, multiple simultaneous errors, and submission side effects.

A test suite is valuable when each case has controlled inputs, concrete expected results, an appropriate oracle, and links to the rules it protects. Keep per-field tests focused enough to diagnose issues, add integration tests for cross-field and server-side rules, and prioritize by risk. This approach produces a test suite with explainable coverage that remains maintainable as the form evolves.

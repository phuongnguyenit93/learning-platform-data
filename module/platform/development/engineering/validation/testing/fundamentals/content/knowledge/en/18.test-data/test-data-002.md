# Valid, Invalid, Missing, and Redundant Data

> **Chapter:** Test Data  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — builds software testing fundamentals from distinguishing error, defect, and failure to verification, validation, test levels, and test types; designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage.

## 1. Why Must Test Data Be Designed Purposefully?

A customer books a movie ticket. The API receives customer information, showtime, seats, a discount code, and a payment method. One test sends only favorable data: every field is present, types match, the discount code is valid, and the seat is available. The test passes, yet that does not show how the system behaves when:
- The email has an invalid format or the phone number contains unsupported characters.
- A required field is omitted from the request.
- A field is present but carries `null`, an empty string, or whitespace only.
- The discount code does not exist or has expired.
- The seat is already held by another customer.
- The request contains an unknown field not defined by the API.
- The same transaction is sent multiple times.
- Related data is inconsistent, such as an order referencing a non-existent showtime.

These situations can expose validation bugs, business logic flaws, security vulnerabilities, data corruption, or integration failures. Testing only valid data usually proves only the happy path.

**Test data** is input data, initial data state, and related data used to trigger the behavior under test, verify results, and reproduce scenarios. Data can reside in requests, databases, files, message queues, caches, configurations, or external services.

The four categories in this lesson are:
- **Valid data:** satisfies the type, structure, constraints, and business rules in the context under test.
- **Invalid data:** violates one or more specified conditions.
- **Missing data:** lacks a field, value, or relationship required by the scenario; omitted fields must be distinguished from `null` and empty values.
- **Redundant/extra data:** includes additional fields, records, elements, duplicate values, or unnecessary information relative to the contract/scope. The system must handle it according to clear rules rather than arbitrarily ignoring or accepting it.

### Learning Objectives

After this lesson, learners can:
- Distinguish valid, invalid, missing, and redundant data according to the test basis.
- Design data based on types, formats, value ranges, constraints, and business rules.
- Distinguish omitted fields, `null`, empty strings, whitespace, and default values.
- Create boundary data, relational data, and risk-based combinations.
- Test redundant data, unsupported fields, and duplicate records.
- Prepare safe, isolated, repeatable, and cleanable data.
- Verify results using oracles across APIs, UI, databases, and side effects.
- Evaluate data coverage by risk and clearly document limitations.

## 2. Data Must Stem from Rules and Test Objectives

Do not create data simply because "an account happens to exist." Before choosing values, determine:
1. The behavior or requirement to verify.
2. Input conditions and initial state.
3. Validation rules and business rules.
4. Expected outcome when data is accepted or rejected.
5. Where to observe outcomes and side effects.
6. The risk if the system handles it incorrectly.

Example requirement: "Only `AVAILABLE` seats may be held; a seat cannot have two active holds simultaneously."

Important data includes:
- An existing showtime that is open for sale.
- Seat `A12` with state `AVAILABLE`, `HELD`, or `SOLD`.
- Customers `H1`/`H2` authorized to book tickets.
- Server timestamp and hold expiration duration.
- Existing hold records and their relationship to customers.
- Two concurrent requests for the same seat when testing concurrency.

A syntactically valid string is not necessarily valid from a business standpoint. For example, `seatId = A12` may match the format yet refer to a seat that does not exist or is already sold.

### 2.1. Data Verification Layers

| Layer | Question | Example |
|---|---|---|
| Structure/schema | Does the field appear in the right place with the right type? | `quantity` is an integer. |
| Format | Does the value follow the right format? | Email has valid structure. |
| Value range | Is the value within the allowed range/enum? | `quantity` from 1 to 6. |
| Constraints | Do fields satisfy cross-field relationships? | `endAt` is after `startAt`. |
| Business | Does the state permit the action? | Seat is not already held or sold. |
| Context | Is the value valid for the user, time, and environment? | Discount code applies to current region and date. |
| Integrity | Are stored data and related systems consistent? | Payment amount matches order total. |

## 3. Valid Data

Valid data satisfies all applicable conditions in a specific scenario. It must not only have the correct type, but also comply with all relevant rules.

### 3.1. Valid Data Example

A request to create a seat hold might look like:

~~~json
{
  "customerId": "H1",
  "showId": "S-101",
  "seatId": "A12",
  "quantity": 1
}
~~~

For this data to be valid in the test:
- `H1` exists and is authorized to book tickets.
- `S-101` exists and is open for sale.
- `A12` belongs to `S-101` and is `AVAILABLE`.
- `quantity` is a positive integer per the rules.
- The request is sent within the allowed time window.
- Required dependencies are ready.

If any of these conditions is missing, the payload may still match the schema, yet the test no longer verifies the intended happy path.

### 3.2. Testing Valid Data Is Not Only Checking "Accepted"

When the system accepts data, verify:
- Response or message matches the contract.
- Values are stored accurately.
- Data relationships are created properly.
- No unintended records or side effects are created.
- Data is passed accurately to dependent services.
- Final state satisfies business invariants.

For example, if an API returns HTTP 201 when holding a seat, yet the database creates two hold records, the test fails. Correct data handling cannot be concluded solely from a status code.

### 3.3. Use Multiple Valid Representatives

A valid dataset should not rely on a single hardcoded value when the domain is broad. Select representatives:
- Typical values.
- Values near lower and upper boundaries.
- Relevant user types or roles.
- Supported languages, locales, and timezones.
- Different states that are all valid.
- Business-meaningful combinations of multiple conditions.

The objective is to cover risk-relevant equivalence classes, not to generate large numbers of identical records.

## 4. Invalid Data

Invalid data violates structure, type, format, range, constraints, or business rules. Tests must verify whether the system rejects, normalizes, or handles it per contract.

### 4.1. Types of Invalid Data

| Type | Example | Issue to Detect |
|---|---|---|
| Wrong type | `quantity` is the string `"two"` instead of integer | Parse/type validation. |
| Wrong format | Email `h1-at-example` | Format validation. |
| Out of range | `quantity` = -1 or 999 | Range/business constraint. |
| Unsupported enum | `seatStatus = FLYING` | Invalid state value. |
| Invalid relationship | `endAt` before `startAt` | Cross-field validation. |
| Non-existent | `showId` does not exist in system | Referential/business validation. |
| Disallowed state | Seat is `SOLD` yet hold requested | State/business rule. |
| Unauthorized | Customer `H2` sends request to modify `H1`'s order | Authorization. |
| Invalid signature/origin | Payment callback has invalid signature | Authenticity/security validation. |

### 4.2. Isolate a Cause in a Test When Needed

If a single request has a malformed email, a negative quantity, and a non-existent `showId` at the same time, the system may return only the first error. It then becomes hard to know whether each individual rule works properly.

To test each validation independently:
- Keep all other fields valid.
- Change only the single condition under test.
- Verify the corresponding error.
- Only afterward create tests combining multiple errors if the product specifies error ordering or aggregation.

This prevents one error from masking another.

### 4.3. Invalid Does Not Mean It Should Crash

For invalid data, a good outcome usually includes:
- Rejection per contract.
- Returning an appropriate message or error code.
- Not persisting invalid data.
- Not creating unauthorized transactions/side effects.
- Not exposing stack traces, secrets, or internal details.
- Continuing to serve other valid requests normally.

Do not expect the system to accept everything or crash as proof that it noticed invalid input.

## 5. Missing Data

Missing data occurs when a required field, element, value, or relationship is absent. "Missing" must be understood precisely according to the contract.

### 5.1. Common Forms of Missing Data

- **Omitted:** the field does not appear in the request.
- **Null:** the field is present, with value `null`.
- **Empty string:** the field is present with `""`.
- **Whitespace-only:** the field contains spaces or whitespace characters.
- **Empty collection:** the list is present but has zero elements.
- **Missing related record:** the reference key is present, but the referenced record does not exist.
- **Missing dependency data:** data from a service or event never arrives.
- **Missing state:** a prerequisite state has not been created or synchronized.

These forms are not automatically equivalent. An API may:
- Apply a default value when a field is omitted.
- Reject `null` for a required field.
- Allow an empty string for an optional field while rejecting whitespace-only.
- Accept an empty list while rejecting an omitted property.

Expected results must come from the schema, contract, and requirements.

### 5.2. Example Distinguishing Omitted, Null, and Empty

~~~json
{
  "customerName": "Lan",
  "email": null,
  "phone": "",
  "notes": "   ",
  "seatIds": []
}
~~~

In this example:
- `email` is present but has no value (`null`).
- `phone` is an empty string.
- `notes` contains only whitespace.
- `seatIds` is an empty list.
- If `customerName` is left out completely, it is omitted.

A test case should state explicitly which form is sent. Do not write "leave email blank" if the executor will not know whether to omit the field, send `null`, or send an empty string.

### 5.3. Testing Default Values

If an optional field is omitted:
- Does the system apply the right default?
- Is the default persisted or applied only on read?
- Does it distinguish omitted from `null`?
- Does the default vary by tenant/locale/environment?
- Does it unintentionally overwrite existing data?

For example, omitting `notificationPreference` may apply the default `EMAIL`, whereas `notificationPreference = null` might mean "clear selection." Verify against the contract rather than guessing.

## 6. Redundant / Extra Data

"Redundancy" can occur at multiple levels. Identify the exact type to determine how to test it.

### 6.1. Undeclared or Out-of-Contract Fields

For example, an API supports only `customerId`, `showId`, and `seatId`, yet the request adds `isAdmin = true`:

~~~json
{
  "customerId": "H1",
  "showId": "S-101",
  "seatId": "A12",
  "isAdmin": true
}
~~~

Expected behavior depends on the contract:
- Reject the request because it contains an unsupported field.
- Ignore the unknown field without changing privileges.
- Store/forward the field if the API is designed for extensibility with clear rules.

Regardless of policy, the system must never trust a client-supplied field to elevate privileges or alter sensitive data. Tests must verify both the response and security side effects.

### 6.2. Duplicate Records

Examples:
- Two active holds for the same seat.
- Two payment records for the same logical transaction.
- Two accounts created for the same identifier that must be unique.
- The same event processed multiple times producing multiple tickets.

Duplicate records can stem from retries, concurrency, data imports, or idempotency defects. Distinguish:
- Duplicate request.
- Duplicate event.
- Duplicate business record.
- Duplicate test data.

Expected results may be rejecting the second record, returning the prior result via idempotency, or allowing duplicates if the business genuinely permits them. Do not apply a blanket rule that "every duplicate must be rejected."

### 6.3. Unnecessary Elements or Data

Examples:
- A cart containing more items than the supported limit.
- An import file containing unknown columns.
- A list containing empty or irrelevant elements.
- A payload containing metadata not belonging to the schema version.
- A database containing orphan records with no valid relationship.

Tests need to verify whether extra data is:
- Explicitly rejected.
- Safely ignored.
- Stored as an extension per contract.
- Flagged with a warning or quarantined.
- Unexpectedly altering valid results.

### 6.4. Extra Data Is Not the Same as Harmless Duplicate Data

An unused field might be safely ignored in an API, whereas a duplicate payment record can result in a double charge. Evaluate by semantics, side effects, and consequences—not merely by field or record count.

## 7. Boundary Values and Out-of-Limit Data

Data often triggers defects at domain boundaries. Combining equivalence partitioning with boundary value analysis yields effective tests.

For example, the number of tickets per order must be from 1 to 6:
- Below domain: 0.
- Lower boundary: 1.
- Typical value: 3.
- Upper boundary: 6.
- Above domain: 7.

| Group | Value | Expected result |
|---|---:|---|
| Below boundary | 0 | Reject per validation. |
| Lower boundary | 1 | Accept if other conditions pass. |
| Inside domain | 3 | Accept. |
| Upper boundary | 6 | Accept. |
| Above boundary | 7 | Reject per limit. |

Clarify:
- Whether boundaries are inclusive (greater-than-or-equal vs. greater-than).
- Units of measurement and rounding rules.
- Integer vs. decimal types.
- Whether extreme values can cause overflow or DoS.
- Whether negative values, zero, and `null` carry distinct meanings.

### 7.1. Boundary Testing for Time

For a hold expiring at `expiresAt`, you can test:
- Before expiration time.
- Exactly at expiration time.
- After expiration time.
- Callback arriving just before/after the cutoff.
- Delayed scheduler processing.
- Clock skew between client and server.

Identify the authoritative time source, timezone, and exact boundary rule. Avoid relying on the tester's local machine clock.

## 8. Data Types, Formats, and Normalization

Data may be valid in business terms yet differ in representation. The system needs consistent normalization rules.

### 8.1. Strings and Unicode

Test:
- ASCII and Unicode strings.
- Vietnamese diacritics and composed/decomposed Unicode forms.
- Emoji characters or characters outside the BMP if supported.
- Control characters and newline characters.
- Leading/trailing whitespace and consecutive spaces.
- Length measured in characters vs. bytes.

Do not arbitrarily truncate or transform data if the requirement does not permit it. For customer names, emails, notes, and addresses, determine trimming, normalization, and length-limit policies.

### 8.2. Numbers and Currency

Test:
- Integers, decimals, negative signs.
- Thousands/decimal separators per locale.
- Precision and rounding.
- Currency codes.
- Zero and very large values.
- Overflow and type conversion.

Do not use binary floating-point numbers to assert exact monetary calculations if the implementation requires decimal or minor units. Expected results must follow approved currency rules.

### 8.3. Dates and Times

Test:
- ISO dates/times and supported formats.
- Timezones and offsets.
- Leap days, end-of-month, end-of-year.
- Expiration boundaries.
- Timestamps missing timezone.
- Non-existent dates like Feb 30.
- Past/future dates per rules.

### 8.4. Files and Payloads

If the system accepts files:
- Formats and MIME types.
- File extension vs. actual content.
- Zero-byte, boundary, and oversized files.
- Corrupted or truncated files.
- Encoding.
- Filenames with special characters.
- Files with sensitive or malicious content within authorized test scope.

Do not use genuinely dangerous files outside approved test environments and procedures. Safe representative fixtures can be used to verify validation.

## 9. Relational Data and Integrity

An individual record may be valid on its own yet invalid in relation to other data.

Examples:
- An order references a non-existent customer.
- A hold references a seat belonging to a different showtime.
- Payment amount differs from order total.
- A ticket belongs to a cancelled order.
- Two active holds exist for the same seat.
- Coupon usage exceeds its limit.
- `paidAt` timestamp is earlier than `createdAt` when the state model forbids it.

### 9.1. Types of Constraints

| Constraint | Question | Example |
|---|---|---|
| Referential integrity | Does the related record exist with the right relationship? | Order references an actual customer. |
| Uniqueness | Must the value be unique? | One payment reference cannot create two logical transactions. |
| Consistency | Are values consistent with one another? | Payment amount equals order amount due. |
| State invariant | Does state transition validly? | Ticket is not issued until payment meets conditions. |
| Temporal constraint | Is chronological order logical? | A hold cannot expire before it was created. |
| Authorization relation | Does the user have permission on the record? | `H2` cannot view `H1`'s order. |

### 9.2. Creating Relational Data Purposefully

During setup, specify:
- IDs and relationships among records.
- Initial states.
- Record ownership.
- Timestamps and time source.
- Constraints that must hold.
- Records that must not exist.

Do not write merely "there is an order and a payment." Specify which order links to which payment, the amount/currency, and each record's state.

## 10. Combining Data Categories in One Request

A single request can simultaneously contain valid, invalid, missing, and extra data. How to combine them depends on the objective.

### 10.1. Isolate One Condition to Test Validation

For example, to test a negative `quantity`:
- All other fields are valid.
- Account and showtime exist.
- Seat is in an eligible state.
- Only `quantity = -1` violates a rule.

This confirms whether a failure relates specifically to the validation under test.

### 10.2. Testing Multiple Errors Simultaneously

Some products define rules such as:
- Stop at the first error.
- Return a list of all errors.
- Prioritize security or structural errors first.
- Do not leak sensitive info even when multiple fields are wrong.

In such cases, write dedicated tests for error aggregation/prioritization. Expected results must state:
- Which errors are returned.
- Their order, if required by contract.
- Field paths and error codes.
- No side effects.
- No internal data leakage.

### 10.3. Illustrative Data Matrix

| Test | Case | Primary Variation | Outcome to Verify |
|---|---|---|---|
| DATA-01 | Valid | All fields and relations valid | Accepted and persisted accurately. |
| DATA-02 | Invalid | `quantity = -1` | Rejected, no hold created. |
| DATA-03 | Missing | Omit required `seatId` | Validation error per contract. |
| DATA-04 | Null | `seatId = null` | Behavior matches schema, not silently treated as omitted. |
| DATA-05 | Empty | `seatId = ""` | Rejected if empty string is invalid. |
| DATA-06 | Extra | Add `isAdmin = true` | Rejected or ignored per contract; no privilege escalation. |
| DATA-07 | Duplicate | Resend same idempotency key | No duplicate side effects created. |
| DATA-08 | Invalid relation | `showId` does not contain `seatId` | Rejected per relational rule. |

Each test should have its own data fixture or reset mechanism so results do not depend on prior tests.

## 11. Objective-Driven and Risk-Based Data

You do not need to generate every conceivable value. Choose data targeting the failures that need to be detected.

### 11.1. Prioritization Questions

- If bad data is wrongly accepted, what is the consequence?
- If good data is wrongly rejected, how are users blocked?
- Could the data cause financial loss, duplicate transactions, or information disclosure?
- Is data arriving from untrusted sources?
- Are there multiple consumers or dependent systems?
- Are there risks during retries, imports, syncs, or concurrency?
- Could historical data differ from the current schema?

### 11.2. Risk-Based Prioritization Examples

| Area | Data to Prioritize | Rationale |
|---|---|---|
| Payments | Negative amount, zero, wrong currency, duplicate callback, missing reference | Risk of wrong or duplicate charges. |
| Authorization | Non-owner user, wrong role, forged fields, cross-tenant record | Risk of unauthorized access. |
| Seat booking | Non-existent seat, sold seat, expired hold, concurrent requests | Risk of double-selling or losing seats. |
| Imports | Missing fields, unknown fields, duplicate records, bad encoding | Risk of bulk data loss or corruption. |
| Reporting | Nulls, orphan records, duplicates, inconsistent historical values and relations | Risk of flawed decision metrics. |

## 12. Preparing Test Data

There are multiple ways to produce data. Choose based on objective, permissions, and repeatability.

### 12.1. Strategies

- **Synthetic data:** create artificial data matching real structure without representing real individuals.
- **Masked/de-identified data:** use data processed per policy to reduce identifiability.
- **Factory/fixture:** generate data via versioned code or configuration.
- **API setup:** establish state through official APIs to exercise the same product code paths.
- **Database seed/migration:** load controlled background data when fast setup is needed.
- **Mock/stub:** simulate dependencies when the target is not testing the external system.
- **Sandbox provider:** use partner test environments for integrations.
- **Approved snapshot/copy:** use protected representative data snapshots with restricted access.

### 12.2. Choosing a Method by Objective

| Objective | Typically Suitable Method |
|---|---|
| Test API validation | Send direct requests with controlled payloads. |
| Test end-to-end business flow | Setup via API/UI and representative dependencies. |
| Test migrations | Snapshot/fixture data with representative schema and distribution. |
| Test concurrency | Isolated fixtures and request synchronization mechanisms. |
| Test payment integration | Sandbox/test provider with dedicated references. |
| Test file processing | Valid, corrupted, empty, and near/over-limit file fixtures. |

Do not use internal setup mechanisms to bypass the exact path under test. For example, if the goal is to verify the hold-creation API, inserting a hold directly into the database does not substitute for calling the API.

### 12.3. Versioning Fixtures

A fixture should specify:
- ID/name.
- Version.
- Purpose and consuming test cases.
- Data structure.
- Environmental prerequisites.
- Creation and reset method.
- Owner.
- Change history.

When schemas change, old fixtures may become invalid. Update them in a controlled manner and track which tests are impacted.

## 13. Data Protection and Privacy

Test data may contain personal information, financial data, credentials, or trade secrets. Never assume production data is permitted to be copied into test environments.

### 13.1. Practical Principles

- Prefer synthetic data.
- Use only data approved and processed according to policy.
- Minimize required data fields.
- Mask or replace identifying information where appropriate.
- Never write real passwords, tokens, secrets, card numbers, or sensitive data into test cases/logs.
- Restrict access to fixtures and artifacts.
- Maintain retention limits and deletion workflows.
- Verify that masked data cannot easily be re-linked outside permitted scope.

Masking does not automatically guarantee anonymity. If records can still be re-identified by combining attributes, evaluate against applicable policies and regulations. For payments, use provider-designated tokens or sandbox test values; never use real card details.

### 13.2. Artificial Data Must Still Be Rule-Realistic

Synthetic data should not consist solely of arbitrary strings. It must reflect:
- Meaningful distributions and relationships.
- Boundary values.
- Rare yet important states.
- Locales/timezones.
- Business rules and integrity constraints.
- Invalid cases to verify.

Overly simplistic synthetic data can allow tests to pass while missing defects that occur with real-world data.

## 14. Isolation, Uniqueness, and Repeatability

Test data must avoid conflicts across tests and across runs.

### 14.1. Data Isolation

- Use separate namespaces/tenants/test runs where available.
- Generate unique IDs for each execution.
- Prevent parallel tests from sharing seats, coupons, or payment references.
- Reset state after tests.
- Verify cleanup succeeded.
- Declare dependencies if tests must execute sequentially.

### 14.2. Idempotency and Duplicate Data

When tests resend requests:
- Use the same idempotency key when testing retries of the same operation.
- Use different keys when intending two independent operations.
- Record event/request IDs explicitly.
- Verify both responses and side effects.
- Do not confuse duplicates caused by test setup with duplicates caused by the product.

### 14.3. Temporal and Random Data

- Use a test clock or fixed timestamp when testing expiration.
- Record timezone/offset.
- Use fixed seeds if generated random data must be reproducible.
- Do not rely on uncontrolled wall-clock time.
- For load tests, document data distribution and generation method so results can be interpreted.

## 15. Oracles and Post-Processing Data Verification

Input data is only half the story. You must identify the output data and final state to inspect.

### 15.1. Observation Points

| Observation Point | What to Verify |
|---|---|
| UI | Messages, states, and data visible to the user. |
| API response | Status, schema, error codes, and field values. |
| Database | Records, relationships, constraints, and states. |
| Event/message | Emitted events, payloads, and processing count. |
| External provider | References, sandbox state, and reconciliation. |
| Audit/log | Required recorded events, traceability, and no leaked secrets. |
| Report | Aggregations match source data. |

### 15.2. Do Not Inspect Too Deeply Into Implementation Unnecessarily

If the requirement states that the API must reject invalid data, the response contract and observable state may suffice. There is no need to query every internal table if doing so couples the test to implementation details.

However, for risks such as duplicate transactions or incorrect money calculations, strong oracles are needed to verify side effects and integrity. Authorized admin APIs, event logs, or test databases may be used.

### 15.3. Expected Results for Rejected Data

An invalid-data test should verify:
- The request is rejected per the rules.
- Field paths/error codes match if required by contract.
- No invalid records are created.
- No unauthorized payments/notifications/events are emitted.
- Existing valid data remains unchanged.
- The response does not leak sensitive information.

## 16. Data for Imports, Batches, and File Processing

For imports/batches, a single file may contain multiple records belonging to different categories. Determine whether the system processes atomically in one transaction or accepts rows individually.

Example customer import file:
- Valid rows.
- Malformed email.
- Missing required customer ID.
- Rows with duplicate emails.
- Unsupported columns.
- Rows with invalid encoding.
- Empty or oversized files.

Questions:
- Does one invalid row roll back the entire file?
- Does the system continue processing other rows?
- Does the error report pinpoint row/column?
- Are duplicate rows rejected, merged, or updated?
- Is partial data persisted when a batch fails?
- Can the file be re-run without creating duplicate records?
- How long are the original file and error data retained/protected?

Do not guess expected results for partial success if business rules have not defined it. That behavior must be specified explicitly.

## 17. Data Coverage and Risk-Based Evaluation

Coverage is not merely the count of records or payloads sent. Define which type of coverage is being measured.

### 17.1. Coverage Perspectives

- **Partition coverage:** whether valid/invalid equivalence classes have representatives.
- **Boundary coverage:** whether values below, at, and above boundaries have been exercised.
- **Presence coverage:** whether omitted, `null`, empty, whitespace, and present are considered where meaningful.
- **Rule coverage:** whether critical validation/business rules have been tested.
- **Combination coverage:** whether condition combinations are tested per chosen criteria.
- **Relationship coverage:** whether relationships, uniqueness, and data invariants are tested.
- **Data lifecycle coverage:** creation, update, deletion, expiration, retry, and cleanup.
- **Source coverage:** whether critical data sources and dependencies are represented.

### 17.2. Example Reporting with Denominators

Suppose 12 data partitions are identified in scope:
- 9 partitions have been tested.
- 2 partitions have tests designed but not yet executed.
- 1 partition has no tests yet.

You can report:
- Partitions with test designs: 11/12 = 91.7%.
- Partitions executed: 9/12 = 75%.
- Partitions passed: must be counted separately by execution outcome, not using the designed count as the pass denominator.

State blocked/not-run and pass/fail clearly. Never count a partition as covered just because a payload exists in documentation without an executed test and proper evidence.

### 17.3. Prioritizing by Consequence

| Risk | Data to Prioritize |
|---|---|
| Wrong/duplicate charge | Negative amount, zero, wrong currency, duplicate callback, missing reference. |
| Data leakage | Non-owner user, wrong role, forged fields, cross-tenant record. |
| Wrong inventory/seats | Duplicate records, concurrent states, orphan relations, expiration boundaries. |
| Import data loss | Missing fields, unknown fields, error rows, encoding, duplicate records and retries. |
| Wrong reports | Nulls, orphan records, duplicates, inconsistent historical values and relations. |

Not all data categories need equal priority. Select enough data to supply valuable evidence for high-consequence failures.

## 18. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Using only valid data | Misses validation and error handling. | Cover valid, invalid, missing, and extra data by risk. |
| Lumping omitted, `null`, and empty together | Fails to test the true contract. | Write separate tests when semantics differ. |
| Calling every unknown field an error | May contradict API extension policy. | Check contract: reject, ignore, or support. |
| Checking only the response | Misses side effects or corrupted data. | Verify state, relations, and dependent systems. |
| Using shared mutable data | Test contention, unstable reproduction. | Isolate fixtures and generate unique IDs. |
| Using uncontrolled production data | Privacy and security risks. | Prefer synthetic or approved/protected data. |
| Skipping duplicate-record checks | Retries/concurrency may create duplicate transactions or tickets. | Test idempotency and uniqueness. |
| Using overly simplistic data | Fails to represent real boundaries and relations. | Build fixtures with realistic states and constraints. |
| Not resetting after tests | Outcomes depend on execution order. | Clean up, reset, and check background state. |
| Counting payloads as coverage | Inflates perceived testing coverage. | Define partitions/rules/combinations and denominators. |

## 19. Practice Exercise

### Scenario

A ticket-booking order API accepts:
- `customerId`: required.
- `showId`: required.
- `seatIds`: list of 1 to 6 seats.
- `couponCode`: optional.
- `notes`: optional, maximum 200 characters.

The system must ensure:
- The customer is authorized to book.
- The showtime is open for sale.
- Seats belong to the showtime and are available.
- The coupon, if provided, is valid per policy.
- No duplicate orders are created when the client retries with the same idempotency key.

**Tasks:**
1. Propose valid data for an order.
2. Create at least one wrong-type, out-of-range, invalid-relationship, and invalid-state case.
3. Distinguish `couponCode` omitted, `null`, empty, and whitespace.
4. Design tests for `seatIds` missing, empty, having 7 elements, and containing duplicate seats.
5. Design a payload test containing the extra field `isAdmin`.
6. State expected results and side effects to verify.
7. Propose fixtures, isolation strategy, and cleanup.

### Suggested Solution

| Test | Data | Expected Result |
|---|---|---|
| VALID-01 | Authorized customer; open show; 2 `AVAILABLE` seats; `couponCode` omitted | Creates order per defined default; does not auto-apply a coupon. |
| INVALID-01 | `seatIds` has 7 elements | Rejected per limit; no order created. |
| INVALID-02 | `seatIds` includes a seat from another show | Rejected per relationship rule. |
| INVALID-03 | Seat is already `SOLD` | Rejects hold/booking; no ticket issued. |
| MISSING-01 | Omit `customerId` | Required-field error per contract. |
| MISSING-02 | `seatIds` is an empty list | Rejected because seat count is less than 1. |
| EXTRA-01 | Add `isAdmin = true` | Rejected or ignored per contract; no privilege escalation. |
| DUP-01 | Two seats with the same `seatId` | Rejected or normalized per approved rule; no duplicate tickets created. |
| RETRY-01 | Resend same request and idempotency key | Does not create a second order/payment/ticket. |

For `couponCode`:
- Omitted: verify default behavior.
- Null: verify `null` semantics per schema.
- Empty: verify empty string handling.
- Whitespace: verify trimming/normalization if applicable.
Do not assume these four cases behave identically.

## 20. Test Data Record Template and Checklist

### 20.1. Data Record Template

~~~yaml
dataSetId: BOOKING-HOLD-VALID-01
version: 1
purpose: Create valid data for seat hold test
scope:
  environment: staging-test
  testCases:
    - TC-HOLD-001
entities:
  customer:
    id: H1
    role: CUSTOMER
    status: ACTIVE
  show:
    id: S-101
    status: ON_SALE
  seat:
    id: A12
    showId: S-101
    status: AVAILABLE
relationships:
  - customer H1 is permitted to book tickets
  - seat A12 belongs to show S-101
setup:
  method: approved_test_fixture
cleanup:
  method: reset_fixture
  verify: no leftover holds or orders from previous runs
sensitivity: synthetic
~~~

This template illustrates how to describe a fixture. Do not store secrets or real personal data in YAML/Markdown; actual values must follow project schemas and tooling.

### 20.2. Checklist

**Classification and Design**
- [ ] Identified test basis and applicable rules?
- [ ] Included valid data representing main flows?
- [ ] Included wrong type, format, range, relationship, or state data where needed?
- [ ] Distinguished omitted, `null`, empty, whitespace, and empty collections?
- [ ] Identified unknown fields, extra elements, duplicate records, and unrelated data?
- [ ] Selected boundary values and combinations by risk?

**Preparation and Protection**
- [ ] Fixtures have IDs/versions, owners, and reset methods?
- [ ] Data is isolated across tests and executions?
- [ ] Relationships and initial states are verified?
- [ ] Sensitive data is removed, synthesized, or protected per policy?
- [ ] Dependencies/sandboxes and time are controlled?

**Execution and Conclusion**
- [ ] Expected results have oracles at appropriate layers?
- [ ] Verified responses, stored state, and required side effects?
- [ ] Invalid tests verify no bad data is created?
- [ ] Duplicate tests verify idempotency/uniqueness per contract?
- [ ] Coverage has clear type, denominator, and status?
- [ ] Blocked/not-run cases and residual risks are documented?

## 21. Key Takeaways

Test data must be chosen based on rules and risks. **Valid data** proves the system handles permitted flows accurately; **invalid data** verifies safe rejection; **missing data** checks semantics of absent fields and relations; **redundant data** checks unknown fields, duplicate elements or records, and out-of-contract side effects.

Clearly distinguish omitted, `null`, empty, and whitespace; combine boundary data, relational data, state, and concurrency. Prepare versioned fixtures, isolate data across tests, protect sensitive information, and verify outcomes at appropriate observation points. Sending a payload does not automatically equal coverage; you must have expected results, an oracle, and evidence.

Before executing a test, ask: **"Which rule or risk does this data represent, is the initial state right, what must the system accept/reject, and how will I prove the result?"**

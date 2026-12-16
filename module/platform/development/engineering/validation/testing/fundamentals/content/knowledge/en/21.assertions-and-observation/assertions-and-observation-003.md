# Comparing Values, Collections, and Data Structures Semantically

An API returns a user's permission list: `["read", "write"]`. A test expects `["write", "read"]` and reports FAIL. Is the product wrong? Not necessarily. If the contract defines this as an unordered set of permissions, the two results are equivalent. Conversely, if the API returns transaction history in chronological order, swapping two elements can be a critical defect. Similarly, two JSON objects may differ in key order while carrying identical data; a missing field is not equivalent to a field with value `null`; and two decimal numbers that look close may still violate currency rules.

To evaluate accurately, assertions must compare **data semantics according to the contract**, not just raw representational form. Testers must know when to use exact equality, when to ignore ordering, when to check subsets, when to compare deep structures, when to apply tolerances, and when to clearly distinguish missing, `null`, empty, or default values.

This lesson explains how to observe actual results and write assertions for scalar values, collections, and data structures. Topics include choosing comparison semantics, controlled normalization, handling data types and dynamic fields, crafting helpful failure messages, validating schemas/snapshots, and avoiding overly strict or overly permissive assertions.

This lesson belongs to the **Assertions and Observation** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds testing foundations from distinguishing error, defect, and failure through verification, validation, test levels, and test types; learners design test cases, prepare data and environments, choose between manual and automated testing, log defects, and evaluate risk-based coverage. Good assertions turn observations into grounded, reproducible, and diagnosable verdicts.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why assertions must reflect contract semantics rather than raw representation comparisons.
2. Choose appropriate comparisons for scalars, collections, objects, and schemas.
3. Distinguish equality, identity, membership, subset, superset, multiset, and sequence equality.
4. Handle missing, `null`, empty, default, and optional fields according to a schema.
5. Deeply compare JSON/object structures, including nested objects, arrays, maps, and enums.
6. Use normalization and tolerances with justification without masking defects.
7. Design assertions for invariants, schemas, snapshots, and data with dynamic fields.
8. Write failure messages and diffs that pinpoint discrepancies.
9. Avoid over-assertion, under-assertion, and implementation-dependent assertions.
10. Organize assertions by condition and risk for clear PASS/FAIL conclusions.

## 1. What Is an Assertion and What Does It Prove?

An **assertion** is a check condition evaluated on an observation/actual result. If the condition holds, the assertion PASSES; if false, the assertion FAILS. In a test case, an assertion is the executable or checkable expression of part of an expected result.

Examples:

- `status` equals `CONFIRMED`: status must match exactly.
- `items` contains `product_id`: list must contain the element.
- `total` is non-negative: total must not be less than 0.
- Response matches schema: response structure must conform to the schema.
- `actual_time` does not exceed `allowed_limit`: time stays within threshold.

Assertions do not generate expectations on their own. The test author must establish the basis: requirement, contract, business rule, invariant, or independent oracle. An assertion simply applies the check to the actual value against that basis.

### 1.1. Observation, Assertion, and Verdict

| Component | Role | Example |
| --- | --- | --- |
| Observation | What is actually collected | API returns status `CONFIRMED` and total `245000` |
| Expected | What must happen per requirements | Confirmed order, total 245,000 VND |
| Assertion | The check | `status` is right and `total` equals `245000` |
| Evidence | Data supporting the conclusion | Response, order record, request ID |
| Verdict | Evaluation outcome | PASS or FAIL for the corresponding condition |

A response may contain many fields; each assertion should verify a meaningful property. Checking only the status code can miss a wrong total, a missing ID, or an incorrect side effect.

### 1.2. Assertions Must Follow the Test Objective

You do not need to compare every byte in every response. Identify the conditions:

- If testing status, assert status.
- If testing authorization, assert the response leaks no data and state remains unchanged.
- If testing ordering, assert order according to the specified key.
- If testing schema, assert required fields, types, and constraints.
- If testing calculations, assert values against an independent oracle.

A good assertion is strict enough to catch meaningful discrepancies while not forcing the implementation to use a representation outside the contract.

## 2. Choose Comparison Semantics Before Writing Assertions

Before picking a comparison function, answer:

1. Is the value a scalar, sequence, set, multiset, map, or object?
2. Does order matter?
3. Are there dynamically generated fields?
4. Which types and precision are guaranteed by the contract?
5. Do missing, `null`, empty, and default differ?
6. Is any normalization permitted by the contract?
7. Do you need to compare the whole payload or only specific properties/invariants?
8. Is the source of expected values independent of the implementation?

If these cannot be answered, clarify the contract or test basis before writing assertions. Do not let a framework decide comparison semantics on behalf of the test designer.

## 3. Comparing Scalar Values

### 3.1. Equality and Identity

**Equality** checks whether two values are equivalent according to data-type rules. **Identity** checks whether two references point to the exact same object in memory. For business testing, equality usually matters more than identity.

Example:

~~~python
expected_status = "CONFIRMED"
actual_status = response["status"]
assert actual_status == expected_status
~~~

Do not use identity checks for strings or numbers when the goal is comparing values. Some languages intern or pool equal values so two references occasionally point to the same memory; that is not API semantics.

### 3.2. Booleans and Enums

For booleans, compare strictly to true/false; avoid truthiness checks if other values such as `1`, `"yes"`, or non-empty objects could evaluate as true in the language.

For enums, check membership in the permitted set of values:

~~~python
assert response["status"] in {
    "PENDING",
    "CONFIRMED",
    "REJECTED",
}
~~~

If a test case requires a specific status, check that exact value. Membership checks only confirm the value is enum-valid; they do not prove the business state transition is correct.

### 3.3. String Equality and Text Rules

Strings can differ in:

- Case sensitivity.
- Leading/trailing whitespace or consecutive spaces.
- Unicode normalization.
- Punctuation and line-ending characters.
- Locale and formatting.
- Encoding or control characters.

Do not automatically trim, lowercase, or normalize every string. Apply these only if the contract specifies them. Examples:

- OTP codes, signatures, or tokens: usually require exact comparison.
- Display names: may have agreed trim/normalization rules.
- Email bodies: may require checking structure or key sections rather than raw full HTML.

If the product must preserve user-entered strings, normalizing inside an assertion can mask defects that strip diacritics or alter data.

### 3.4. Numeric Equality

Integers can be compared exactly when units and types are clear. For floating-point numbers, consider representational precision and business semantics.

For example, `0.1 + 0.2` in floating point may not equal exactly `0.3`. When comparing floats approximately, you can use:

\[
|actual - expected| \leq \epsilon
\]

Or relative tolerance:

\[
\frac{|actual - expected|}{\max(|expected|,\delta)} \leq r
\]

Here, `epsilon`, `r`, and `delta` must be justified by committed precision. Never increase tolerances simply to make tests pass.

### 3.5. Currency and Rounding Rules

For money, use integers in the appropriate smallest currency unit or exact decimals. Expected values should specify:

- Currency.
- Storage unit.
- Rounding rules.
- Line-level versus total-level rounding.
- Order of applying taxes, fees, and discounts.

Example:

~~~python
assert order.currency == "VND"
assert order.total_minor_units == 245000
~~~

`minor_units` in the example is an illustrative schema convention. Do not use an epsilon for monetary amounts when business rules require exact unit accuracy.

### 3.6. Date, Time, and Duration

Date and time comparisons require defining:

- Timezone.
- Precision (seconds, milliseconds, microseconds).
- Clock source (client vs. server).
- Inclusive vs. exclusive bounds.
- DST and locale.
- Storage in UTC vs. local time.

If the expected condition is "created after the request started and before it finished," you can check a range:

~~~python
assert request_started_at <= created_at
assert created_at <= response_received_at
~~~

Do not compare timestamps to the microsecond if the contract guarantees only second-level precision. Likewise, do not round timestamps away if higher precision is part of the requirement.

## 4. Comparing Collections: Sequence, Set, and Multiset

Collections carry different semantics. A list may represent an ordered sequence, an unordered set, or a multiset allowing duplicate items. Picking the wrong comparison creates false positives or false negatives.

### 4.1. Sequence Equality: Order Matters

Use sequence equality when order is part of the contract:

- Chronological event history.
- Workflow steps.
- Results sorted by score or date.
- Priority lists.
- Positional tokens or ordered data.

Example:

~~~python
expected = ["CREATED", "PAID", "SHIPPED"]
actual = order.history
assert actual == expected
~~~

If actual is `CREATED`, `SHIPPED`, `PAID`, the test must FAIL when the contract requires ordered history.

### 4.2. Set Equality: Order Does Not Matter, Duplicates Disallowed

Use set equality when data represents a collection of unique members:

~~~python
expected_permissions = {"read", "write"}
actual_permissions = set(user.permissions)
assert actual_permissions == expected_permissions
~~~

Note: converting a list to a set strips duplicates. If duplication is a defect that must be caught, do not convert to a set before comparing.

### 4.3. Membership, Subset, and Superset

Checks include:

- `contains(x)`: the collection must include element `x`.
- `subset(A, B)`: every element of `A` belongs to `B`.
- `superset(A, B)`: `B` is a subset of `A`.
- `disjoint(A, B)`: the two sets share no common elements.

For example, actual permissions must contain required permissions while potentially allowing non-sensitive extras:

~~~python
required = {"view_course", "submit_assignment"}
actual = set(user.permissions)
assert required.issubset(actual)
~~~

If the goal is least privilege, also verify forbidden items are absent:

~~~python
forbidden = {"manage_users", "view_all_grades"}
assert actual.isdisjoint(forbidden)
~~~

Checking only a subset can miss excess permissions. Checking only the absence of forbidden permissions can miss missing required permissions. Choose assertions according to policy.

### 4.4. Multiset: Occurrence Counts Matter

A multiset (bag) cares how many times each element appears without caring about order. This fits when a list can be unordered yet must neither drop nor duplicate elements.

Example: three line items with SKUs `A`, `B`, `A`. A set comparison collapses this to `{A, B}` and loses the fact that there are two `A` lines. Multiset equality checks that `A` appears twice and `B` once.

~~~python
from collections import Counter
assert Counter(actual_skus) == Counter(expected_skus)
~~~

### 4.5. Do Not Arbitrarily Sort Just to Make Tests Pass

Sorting actual and expected before comparison is valid only when order is outside the contract and the sorting key reflects element identity.

If an API requires sorting by `created_at`, sorting both lists by `id` before comparing can hide ordering defects. If a collection is a set of permissions, set comparison makes sense.

## 5. Comparing Objects and Deep Data Structures

### 5.1. Field-Level Object Equality

An object can contain many fields. Not every field necessarily belongs to the test objective:

~~~json
{
  "id": "ORD-104",
  "status": "CONFIRMED",
  "total": 245000,
  "currency": "VND",
  "createdAt": "2026-12-14T09:30:00Z"
}
~~~

A test may check:

- `id` exists and matches format.
- `status` matches exactly.
- `total` and `currency` are right.
- `createdAt` lies within a valid range.

Do not ignore an entire object just because `createdAt` is dynamic. Identify each field's semantics and apply corresponding assertions.

### 5.2. Deep Equality

Deep equality recursively compares nested fields and collections. It fits when the entire structure is contracted and there are no dynamic fields needing special handling.

However, deep equality can be overly strict when:

- JSON objects do not guarantee key ordering.
- Responses include dynamic metadata.
- New fields are added in a backward-compatible manner.
- Optional fields may be omitted.
- Arrays carry no ordering semantics.

If the contract mandates exact schema and complete data, deep comparison can be useful. Otherwise, combine field-level assertions with schema validation.

### 5.3. JSON Objects and Key Order

Semantically, a JSON object is a collection of name/value members; key order should not be a condition unless specified by the contract. Therefore, parsing JSON and comparing objects is usually preferable to comparing raw JSON strings.

For example, these two representations can be equivalent:

~~~json
{"status":"CONFIRMED","total":245000}
~~~

~~~json
{"total":245000,"status":"CONFIRMED"}
~~~

However, JSON arrays remain ordered. Do not apply order-ignoring rules to every collection nested inside an object.

### 5.4. Schema Validation

Schema assertions verify structure and constraints:

- Required fields.
- Data types.
- Enums.
- Formats.
- Min/max bounds.
- Patterns.
- Nested objects.
- Array item schemas.
- Additional properties per policy.

Schema validation is useful for API contracts and event payloads. Still, a valid schema does not prove business values are right. For instance, `total` may be a non-negative integer yet still be wrong due to a discount miscalculation.

### 5.5. Object Identity and Business Keys

When comparing collections of objects, choose an identifying key:

- Unique ID.
- Composite key, e.g., `student_id` and `assignment_id`.
- Business key per contract.

Do not compare two objects across every field when irrelevant dynamic fields exist; equally, do not compare only IDs if content must be verified. You can map objects by ID and assert business fields.

### 5.6. Nested Structures

For nested structures, failure messages should indicate the field path:

~~~text
expected: order.items[1].quantity = 2
actual:   order.items[1].quantity = 1
~~~

Specific paths pinpoint discrepancies without forcing readers to inspect the entire payload.

## 6. Missing, Null, Empty, and Default

This is a common source of bugs when testing APIs, configurations, and data.

### 6.1. Distinguishing the States

| State | Common Meaning | Are They Equivalent? |
| --- | --- | --- |
| Missing | Field does not appear | Not equivalent to `null` by default |
| `null` | Field is present with no value | May differ from missing depending on schema |
| Empty string | String of length 0 | Differs from `null` if typed as string |
| Empty array | Collection present with zero elements | Differs from missing |
| Empty object | Object present with zero members | Differs from `null`/missing |
| Default | Value applied when none is supplied | Must check the contract |

For example, an API has a `middleName` field:

- Missing may mean the client did not request a change.
- `null` may mean clearing the current value.
- Empty string may mean a blank middle name.

In PATCH APIs, this distinction is especially important. If tests normalize all of them to `None`, they can hide data-update defects.

### 6.2. Optional and Nullable Are Not the Same

- **Optional:** the field may be omitted.
- **Nullable:** the field may appear with a `null` value.

A field may be both optional and nullable, or only one of the two. Assertions must match the schema:

~~~python
assert "middleName" in response
assert response["middleName"] is None
~~~

These two assertions verify that the field is present and `null`. If the contract allows omitting the field, do not require it to always be present.

### 6.3. Default Values

If an API does not receive `locale`, the product might default to `vi-VN`. Tests should verify:

- When the field is missing, is the default applied?
- When the field is `null`, does it use the default or get rejected?
- Is an empty field treated as missing or as a valid value?
- Does the default vary by tenant or user?

Do not infer defaults from the current environment. Expected values must come from contracts or policies.

## 7. Normalization: When Should Data Be Normalized Before Comparing?

Normalization transforms representations considered equivalent by the contract into a canonical form prior to comparison. It is helpful, but it can discard information.

### 7.1. Forms of Normalization

- Normalizing timezones to UTC.
- Normalizing Unicode per an approved form.
- Normalizing numeric or decimal formatting.
- Normalizing object key ordering during serialization.
- Normalizing file paths or platform separators.
- Normalizing casing for case-insensitive identifiers.

### 7.2. Safety Principles

1. Normalize only when permitted by the contract.
2. Document the transformation clearly.
3. Preserve raw actual data for investigation.
4. Do not normalize the very field under test.
5. Do not ignore differences that carry business meaning.

For example, if a test verifies an HMAC signature, do not alter byte ordering or normalize content before verifying. If a test checks display names under Unicode normalization, specify the canonical form committed by the product.

### 7.3. Comparing Paths and URLs

File paths may differ in separators between Windows and Linux; URLs may differ in encoding or trailing slashes. Before normalizing, check the contract:

- Is the path a logical identifier or a filesystem path?
- Is URL query-parameter order significant?
- Which percent-encodings are accepted?
- Does a trailing slash change the resource?

Do not strip query parameters or fragments if they affect behavior.

## 8. Tolerance and Approximate Comparisons

### 8.1. Absolute Tolerance

Fits when allowable error is roughly constant:

\[
|actual - expected| \leq \epsilon
\]

For example, a sensor measurement has a maximum error of 0.2 units.

### 8.2. Relative Tolerance

Fits when allowable error scales with magnitude:

\[
|actual - expected| \leq r \times |expected|
\]

For expected values near zero, add an absolute floor:

\[
|actual - expected| \leq \max(\epsilon, r \times |expected|)
\]

Parameters must originate from precision specifications, requirements, or measurement methodology.

### 8.3. Range Assertions

When the expectation is an interval:

~~~python
assert lower_bound <= actual <= upper_bound
~~~

Define whether bounds are inclusive or exclusive. For instance, "does not exceed 2 seconds" differs from "less than 2 seconds."

### 8.4. Tolerance Does Not Replace Semantic Checks

Do not use tolerances to:

- Accept an incorrect monetary amount.
- Ignore a missing item unit.
- Ignore a timestamp past a deadline.
- Mask access-control discrepancies.
- Relax identifier exactness requirements.

Tolerances are strictly for quantities with legitimate, defined errors.

## 9. Invariants and Relational Assertions

You do not always know all concrete expected values in advance. You can verify relationships that must hold across multiple fields or records.

Examples:

- `subtotal` minus `discount` plus `shipping` equals `total`.
- Total refunds do not exceed total paid.
- Every item in an order belongs to the same order ID.
- A student/assignment pair has at most one `CONFIRMED` submission.
- Unauthorized users cannot modify resources.
- Every event carries a correlation ID linked to the corresponding operation.

### 9.1. Invariants Across Multiple Objects

~~~python
assert order.total == (
    order.subtotal - order.discount + order.shipping
)
assert sum(refund.amount for refund in refunds) <= payment.amount
~~~

Calculations in examples must use exact currency types and agreed rounding rules.

### 9.2. Referential Integrity

When an API returns an order with items, check:

- Each item references the right order.
- Product IDs exist in the fixture.
- Quantities are valid.
- No duplicate items violate rules.
- Totals match line items and fees.

A schema-valid response can still contain broken links across objects.

### 9.3. Metamorphic Relations

When exact expected outputs for individual inputs are hard to determine, verify relationships across multiple runs:

- Increasing quantity from 1 to 2 increases subtotal by unit price, unless other rules apply.
- Reordering items does not change the total if order has no meaning.
- Reusing the same idempotency key produces no second business outcome.
- Adding an unrelated permission does not remove existing permissions.

Metamorphic testing requires relations derived from independent rules. Do not invent relationships that might not align with business logic.

## 10. Snapshot and Golden-File Assertions

Snapshot testing stores a reference representation and compares new results against that snapshot. It is useful for:

- Complex JSON structures.
- UI rendering.
- Document or report outputs.
- Serialization.
- Data transformation results.

### 10.1. How Snapshots Can Help

- Detect unexpected changes across many fields.
- Make diffs easy to review.
- Reduce writing assertions for every minor property.
- Preserve approved output examples.

### 10.2. Snapshot Risks

- An old snapshot might already be wrong.
- Dynamic fields make tests flaky.
- Reviewers may accept updates without understanding changes.
- Oversized snapshots produce hard-to-read diffs.
- Tests may couple to implementation details outside the contract.

### 10.3. Snapshot Update Workflow

1. Run tests and inspect the diff.
2. Confirm whether changes match requirements.
3. Inspect dynamic fields and sensitive data.
4. Have someone who understands the test basis review it.
5. Update the snapshot intentionally.
6. Record the rationale in the review/commit.

Never use an "update all snapshots" mode just to make a suite green without reviewing diffs.

## 11. Schema Assertions and Contract Validation

Schema assertions check data shape; contract validation verifies communication according to an agreement between consumer and provider.

### 11.1. Checking Structure

Illustrative JSON schema:

~~~json
{
  "type": "object",
  "required": ["id", "status", "total", "currency"],
  "properties": {
    "id": {"type": "string"},
    "status": {
      "type": "string",
      "enum": ["PENDING", "CONFIRMED", "REJECTED"]
    },
    "total": {"type": "integer", "minimum": 0},
    "currency": {"type": "string", "minLength": 3, "maxLength": 3}
  }
}
~~~

This schema is illustrative. Real schemas must follow the approved contract, including rules for `additionalProperties`, `format`, `nullable`, and versioning.

### 11.2. Schema PASS Does Not Mean Business PASS

The following payload can pass schema validation yet be wrong in business terms:

~~~json
{
  "id": "ORD-104",
  "status": "CONFIRMED",
  "total": 250000,
  "currency": "VND"
}
~~~

If the expected total is 245,000 VND, the schema assertion PASSES while the business assertion FAILS. Both types of assertions are needed.

### 11.3. Backward Compatibility

When a provider adds an optional field, older consumers may still need to keep working. Tests should not fail simply because a new field appears if the contract permits it. Conversely, if a provider removes a required field or alters an enum, contract tests must catch it.

## 12. Failure Diagnostics: Making Failed Assertions Understandable

A failed assertion is useful only when readers can tell where the discrepancy lies.

### 12.1. Good Failure Messages

Include:

- Condition or assertion name.
- Expected and actual values.
- Field/index path.
- Units and tolerances if applicable.
- Entity ID, test run ID, or correlation ID.
- Observation source and build/environment.

Example:

~~~text
Assertion failed: order.items[1].quantity
Expected: 2
Actual:   1
Order ID: ORD-104
Test run: RUN-2026-014
Requirement: REQ-ORDER-12
~~~

### 12.2. Diffs for Collections

For large collections, report:

- Missing elements.
- Extra elements.
- Duplicate elements.
- Ordering mismatches.
- Differing fields within objects.

Avoid dumping two lists of hundreds of elements when a focused diff can be generated.

### 12.3. Protecting Sensitive Data in Diagnostics

Failure messages and artifacts may be stored long-term or shared widely. Redact:

- Passwords, tokens, cookies, private keys.
- Unnecessary personal data.
- Real submission contents or real payment information.
- Sensitive headers and secrets in URLs.

Keep synthetic identifiers or correlation IDs for investigation without leaking sensitive data.

## 13. Over-Assertion and Under-Assertion

### 13.1. Over-Assertion: Checking Too Many Non-Contract Details

For example, an API test only needs to verify an order is `CONFIRMED`, yet asserts:

- JSON key ordering.
- Exact timestamps down to the microsecond.
- Non-public internal fields.
- Unspecified collection ordering.
- Internal log wording.

Consequence: tests fail readily during refactors or changes that do not affect user behavior. The fix is keeping assertions tied to requirements, contracts, and risks.

### 13.2. Under-Assertion: Checking Too Little

For example, checking only HTTP 200 without verifying:

- Order status.
- Total.
- Owner.
- Side effects.
- Absence of leaked data.

Consequence: severe defects slip through. The fix is listing meaningful conditions and invariants, especially for data, money, permissions, and state.

### 13.3. Implementation-Dependent Assertions

Do not use the function under test to generate expected values. Do not assert calls to private methods simply because the code currently has them, unless the goal is a managed internal contract. Prefer observing behavior across public boundaries and use white-box assertions with clear justification.

## 14. Running Example: Assertions for a Submissions List API

### 14.1. Hypothetical Contract

An API returns submissions for an assignment:

- Only authorized users may view it.
- Each submission has `id`, `studentId`, `status`, `submittedAt`.
- Results are sorted descending by `submittedAt`.
- Each student has at most one `CONFIRMED` submission for the assignment.
- The `feedback` field is optional; when no feedback exists yet, the provider may omit the field or return `null` depending on the chosen schema version.

### 14.2. Expected Fixture

~~~json
[
  {
    "id": "SUB-103",
    "studentId": "STU-03",
    "status": "CONFIRMED",
    "submittedAt": "2026-12-14T09:30:00Z"
  },
  {
    "id": "SUB-102",
    "studentId": "STU-02",
    "status": "CONFIRMED",
    "submittedAt": "2026-12-14T09:20:00Z",
    "feedback": null
  },
  {
    "id": "SUB-101",
    "studentId": "STU-01",
    "status": "PENDING",
    "submittedAt": "2026-12-14T09:10:00Z"
  }
]
~~~

### 14.3. Semantic Assertions

**Ordering:**

~~~python
times = [parse_time(x["submittedAt"]) for x in actual]
assert times == sorted(times, reverse=True)
~~~

**Unique IDs:**

~~~python
ids = [x["id"] for x in actual]
assert len(ids) == len(set(ids))
~~~

**Valid statuses:**

~~~python
allowed = {"PENDING", "CONFIRMED", "REJECTED"}
assert all(x["status"] in allowed for x in actual)
~~~

**No duplicate `CONFIRMED` submissions per student:**

~~~python
confirmed_students = [
    x["studentId"] for x in actual
    if x["status"] == "CONFIRMED"
]
assert len(confirmed_students) == len(set(confirmed_students))
~~~

**`feedback` field:**

If the schema version permits missing or `null`, assertions must accept both states; if the version requires the field to always be present, assert presence. Do not arbitrarily convert missing to `null` during normalization.

### 14.4. Access-Control Assertions

When an unauthorized user calls the API:

- Assert status per contract (e.g., 403 or 404).
- Assert the response contains no submission IDs or private data.
- Assert no success audit or improper side effect was created.
- Assert data was not modified.

Checking only the status code can miss a 403 response that still leaks data in the body.

## 15. Practice Exercise: Choosing the Right Comparison

An API returns an order result:

~~~json
{
  "id": "ORD-200",
  "status": "CONFIRMED",
  "permissions": ["write", "read"],
  "items": [
    {"sku": "A-1", "quantity": 2},
    {"sku": "B-2", "quantity": 1}
  ],
  "total": 245000,
  "createdAt": "2026-12-14T09:30:00Z",
  "note": null
}
~~~

Expected per contract:

- `status` must be `CONFIRMED`.
- `permissions` is an unordered set that must include `read` and `write`, and must not include `admin`.
- `items` is an ordered list matching cart line items.
- `total` is exactly 245,000 VND.
- `createdAt` must fall between request dispatch and response receipt.
- `note` may be missing or `null`.

### Questions

1. Which comparison should be used for `permissions`?
2. Can `items` be sorted before comparing?
3. Is using a tolerance for `total` appropriate?
4. Should `createdAt` be checked with exact equality or a range?
5. Are missing and `null` for `note` considered equivalent?
6. List two additional assertions that detect defects `status == CONFIRMED` alone cannot prove.

### Suggested Answers

**1. Permissions:** use set equality if expectations require those exact two permissions; if it only requires those two mandatory permissions while allowing others, use subset while checking forbidden permissions separately. Since the contract says `admin` must not appear, assertions must check disjointness with `{"admin"}`.

**2. Items:** do not sort if cart-line ordering is part of the contract. Compare as a sequence by order or by index.

**3. Total:** do not use tolerance because monetary amounts must be exact per currency units and rules. Compare exactly using an appropriate numeric/decimal type.

**4. CreatedAt:** use a range assertion because the timestamp is generated during the request and its exact value is unknown beforehand. Align timezone and precision.

**5. Note:** per the contract, both missing and `null` are allowed; both can be accepted for this condition. If testing PATCH semantics separately or distinguishing deletion from no-update, check exact presence.

**6. Additional assertions:** verify `total` equals line totals plus fees/discounts via an independent oracle; verify unique ID and exact SKU/quantity per item; verify caller permissions; verify data is persisted in an authoritative source.

## 16. Checklist for Writing Meaningful Assertions

### Semantics

- [ ] Are data types and collection semantics identified?
- [ ] Is ordering part of the contract?
- [ ] Are duplicate elements permitted?
- [ ] Is equality, membership, subset, multiset, or range appropriate?
- [ ] Are missing, `null`, empty, and default distinguished?

### Values and Structures

- [ ] Are numeric type, units, precision, and rounding clear?
- [ ] Are timezone, timestamp precision, and boundaries clear?
- [ ] Are JSON/objects parsed and compared semantically?
- [ ] Are schema assertions combined with business assertions?
- [ ] Are dynamic fields checked by pattern/range rather than ignored wholesale?

### Oracles and Normalization

- [ ] Do expected values have an independent source and clear version?
- [ ] Is normalization permitted by the contract?
- [ ] Are raw actual results preserved for investigation?
- [ ] Are tolerances justified and free of masking defects?
- [ ] Are snapshots reviewed before updating?

### Diagnostics and Coverage

- [ ] Does each assertion tie to a meaningful condition?
- [ ] Do failure messages indicate field/path, expected, and actual?
- [ ] Do collection diffs indicate missing/extra/duplicate/order?
- [ ] Is evidence linked to build, fixture, and run ID?
- [ ] Is sensitive data redacted in logs and reports?
- [ ] Are over-assertion and under-assertion avoided?

**Key takeaway:** trustworthy assertions must compare according to the semantics promised by the requirements or contract. Scalars may require exact equality or tolerances; collections may be sequences, sets, or multisets; objects require field and structural checks; missing, `null`, empty, and default must be distinguished. Normalize only when permitted, retain raw evidence, write readable diffs, and check key invariants. The goal is not making every test green, but making every PASS/FAIL accurately reflect what has been verified.

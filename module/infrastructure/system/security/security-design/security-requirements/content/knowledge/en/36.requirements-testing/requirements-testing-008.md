# Input validation testing: verifying security requirements for input data

## 1. What must input testing prove?

Input validation testing verifies that the system accepts only data meeting the defined input contract and business rules, while handling invalid data in a controlled manner.

In security specifications, the goal does not stop at "show an error on bad input." You must determine:

- Which data is permitted across each trust boundary.
- Which types, structures, formats, value domains, and relationships are mandatory.
- How data is decoded or normalized before evaluation.
- Which resource limits must be enforced.
- Which responses, states, and side effects are permitted when input is rejected.

For example, an API that rejects negative quantities yet still creates a background processing job before returning the error fails the requirement "create jobs only from valid inputs."

A good test suite must prove both sides: valid data is accepted properly, invalid data is handled properly. Testing only unusual strings can miss the system wrongly rejecting accented names or silently coercing a string into a number.

This lesson focuses on turning input requirements into data partitions, boundary values, assertions, and verifiable evidence.

## 2. Distinguishing validation layers

Data can pass through multiple layers, each with different responsibilities:

| Layer | Question | Example |
| --- | --- | --- |
| Decoding and parsing | Can the data be read in the chosen format? | UTF-8 body parses into a JSON object |
| Structure and types | Do fields, types, and nesting depth match the contract? | `maxRows` is an integer, not a string |
| Field syntax | Does a field's representation have the right form? | Report code contains only allowed ASCII characters |
| Semantics and relationships | Is the value valid in business terms? | Start date is not after end date |
| Authentication and authorization | Who sent it and are they allowed to perform the action in this scope? | Caller has permission to create reports for the target workspace |
| Safe use at the sink | Is data placed into queries, UIs, or files properly? | Parameterized queries, context-appropriate output encoding |

A properly formatted workspace ID does not prove the user has permission for that workspace. A title passing validation also does not prove it is rendered safely in HTML.

Input validation must not be treated as a substitute for authorization, parameterized queries, or output encoding. Those layers require corresponding requirements and verification.

### 2.1. Client-side vs server-side checks

Client-side checks give users early feedback. They do not guarantee every request sent to the server obeys the rules.

The test suite must call server-side entry points directly within the tested scope using invalid data that the UI might disallow entering. If the product has APIs, imports, background jobs, or other integration channels, define the validation boundaries of each path.

Do not assume a UI check suite already protects these paths.

### 2.2. Checking before creating prohibited side effects

Cheap checks and resource limits usually need to run early. However, exact ordering must fit the architecture and contract.

Crucially, data failing conditions must not cause prohibited business effects, such as:

- Writing a valid report record.
- Enqueuing a data export job.
- Creating files or calling external services.
- Assigning sensitive fields supplied by the caller.
- Leaking data via responses or logs.

Denial audits, telemetry, and protective counters may legitimately change. Therefore, assertions must target business side effects rather than assuming every system state stays frozen.

## 3. Contract example: report creation API

### 3.1. Context

A multi-workspace application receives report creation requests:

```text
POST /workspaces/{workspaceId}/reports
Content-Type: application/json
```

The caller must have a valid session and permission to create reports in the workspace. Validation tests in this example use a caller satisfying those conditions, unless a test specifically targets cross-layer interactions.

Illustrative valid body:

```json
{
  "reportCode": "RPT_2026_06",
  "title": "Báo cáo dự án tháng 6",
  "format": "csv",
  "period": {
    "fromDate": "2026-06-01",
    "toDate": "2026-06-30"
  },
  "maxRows": 1000,
  "includeArchived": false,
  "labels": ["noi-bo", "du-an-a"]
}
```

The values and limits below are illustrative choices for this product. Not every API needs the same rules.

### 3.2. Request- and parser-level rules

| Requirement ID | Rule |
| --- | --- |
| IV-REQ-01 | Accept only the specified JSON content type; do not sniff other formats from the body |
| IV-REQ-02 | Body max 16 KiB, i.e. 16,384 bytes, measured pre-JSON-parse after transport handling; this example does not support compressed bodies |
| IV-PARSE-01 | Body must be valid UTF-8, parseable, and have an object at root |
| IV-PARSE-02 | Reject duplicate keys in the same object after decoding key names |
| IV-PARSE-03 | Reject structures exceeding depth 4; root object or array counts as level 1, each inner container adds one level |
| IV-SCHEMA-01 | Accept only declared fields, on both the root object and the `period` object |

Pre-parse limits help control inputs before they reach schema checks. A final schema with only a few nesting levels does not mean the parser is automatically protected against a deeply nested body.

### 3.3. Per-field rules

| Field | Required and type | Value rules |
| --- | --- | --- |
| `reportCode` | Required, string | Matches full pattern `[A-Z][A-Z0-9_-]{0,31}`; no auto-trim or case folding |
| `title` | Required, valid Unicode string | NFC normalized, then 1–120 Unicode code points; U+0000–U+001F and U+007F prohibited |
| `format` | Required, string | Accepts only exact `csv` or `json` |
| `period` | Required, object | Contains only `fromDate` and `toDate`, both required |
| `period.fromDate` | Required, string | Valid calendar date, exact ASCII format `YYYY-MM-DD` |
| `period.toDate` | Required, string | Same date representation rule |
| `maxRows` | Required, integer | From 1 to 10,000; example contract accepts only integer decimal tokens, no fractional part or exponent |
| `includeArchived` | Required, boolean | Accepts only boolean `true` or `false`, no type coercion |
| `labels` | Optional, array | Defaults to empty array when absent; max 10 elements, unique; each element matches full pattern `[a-z0-9][a-z0-9-]{0,23}` |

Additional rules:

- Required fields must not accept `null`.
- `labels: null` is not equivalent to omitting `labels`.
- Do not auto-convert strings to numbers, numbers to booleans, or single elements to arrays.
- `fromDate` is not after `toDate`.
- Report span is at most 31 calendar days, inclusive of both endpoints.
- Unicode strings with lone surrogates are not considered valid Unicode strings in this contract.
- NFC applies only to `title`; do not apply it automatically to tokens, signatures, or all other fields.
- Do not auto-trim `title`. This contract has not set a separate rule forbidding whitespace-only titles; if business needs to forbid them, add the rule before writing corresponding tests.
- Callers must not add fields such as `ownerId`, `status`, or `workspaceId` to the body to control server-managed values.

Because the `maxRows` contract distinguishes numeric token forms, the parser or checking step must retain enough info to distinguish `1000`, `1000.0`, and `1e3`. If the parser silently coerces them all into the same integer, downstream validation cannot verify that requirement on its own.

Another API might accept representations sharing the same numeric value. What must be tested is the chosen contract, not the test author's assumptions.

### 3.4. Responses and side effects

The illustrative contract chooses:

| Scenario | Result |
| --- | --- |
| Valid data, authorized caller | 202 and creates the exact corresponding job |
| Unparseable or violates parser rules | 400 with structured error |
| Parseable yet wrong schema or field/business rules | 422 with structured error |
| Body exceeds limit | 413 per contract |
| Unsupported content type or compression mechanism | 415 per contract |

Error codes are the example's choice, not universal rules for every product. Requests simultaneously violating multiple conditions must be evaluated per actual processing order and contract; do not write tests assuming an unspecified order.

Any rejected request must not create reports, jobs, files, or external processing calls from that data. Responses must not contain internal stack traces or echo secrets from input.

For valid requests, check that stored and job-dispatched data match normalization rules, default values, and server-determined identities.

## 4. Designing data partitions and boundary values

### 4.1. Equivalence partitioning

Divide inputs into groups with distinct expected handling. For `maxRows`:

- Integer within allowed domain.
- Integer below lower limit.
- Integer above upper limit.
- Numeric token with fractional part or exponent.
- String looking like a number.
- Boolean, `null`, array, or object.
- Missing field.
- Number too large in representation for ordinary storage types.

Each group needs representative tests; values near boundaries usually need additional separate tests.

For example, `"1000"` and `1000` do not belong to the same type group. If the system accepts both due to auto-coercion when the contract forbids it, the test must fail.

### 4.2. Boundary values

| Rule | Values to test |
| --- | --- |
| `maxRows` from 1 to 10,000 | 0, 1, 2, 9,999, 10,000, 10,001 |
| `title` 1–120 code points after NFC | 0, 1, 119, 120, 121 code points |
| `reportCode` max 32 ASCII characters | 1, 31, 32, 33 characters and wrong leading character |
| `labels` max 10 elements | 0, 1, 9, 10, 11 elements |
| Each label max 24 characters | 1, 23, 24, 25 characters |
| Body max 16,384 bytes | Below, at, and above threshold, with remaining parser/schema conditions valid |
| Report span max 31 days, inclusive | 1, 30, 31, 32 days and reversed range |

For bodies, valid JSON whitespace can bring size near the threshold without altering data fields. The test suite must count bytes actually sent, including that whitespace.

If a body exceeds the threshold while also having bad syntax, the test does not isolate the size condition. Create a case violating only the limit under test first.

### 4.3. Missing, empty, and null are distinct cases

The following inputs can carry different meanings:

```json
{}
```

```json
{"labels": null}
```

```json
{"labels": []}
```

These are only illustrative fragments; a complete request must still contain the other required fields.

Under the example contract, omitting `labels` and an empty array are accepted, while `null` is rejected. For `title`, missing field, `null`, and empty string are all rejected, yet for their respective conditions.

Do not let the framework choose default semantics without tests confirming them.

## 5. Unicode, length, and processing order

### 5.1. One visible character can have multiple representations

Distinguish:

- **Byte:** representation size when transmitted or stored.
- **Code unit:** unit of an encoding, such as UTF-16.
- **Code point:** Unicode code point.
- **Grapheme cluster:** group a user typically perceives as one displayed character.

These quantities are not identical. A simple emoji can be one code point yet occupy two UTF-16 code units and multiple UTF-8 bytes. A composite emoji can consist of multiple code points even when appearing as one glyph.

If a requirement limits `title` in code points, do not use UTF-16 length or byte count as a substitute assertion.

### 5.2. Normalization must have clear scope

An accented character can be represented as a precomposed code point or a base letter plus combining mark. NFC can bring appropriately equivalent representations to the same form.

Under the example contract:

**Decode valid Unicode string → NFC for title → check length and forbidden characters → use the exact checked value.**

The test suite should verify:

- Valid Vietnamese names are accepted and preserve content accurately.
- Two NFC-equivalent representations yield the expected stored result.
- The 120-code-point limit is evaluated after NFC.
- Forbidden control characters do not pass through.
- The value passed into the job does not differ from the validated value.

Do not normalize or trim passwords, tokens, signatures, and identifiers arbitrarily just because `title` has an NFC step. Those fields need separate contracts.

NFC also does not solve all homoglyph or user-deception cases. If the product needs anti-confusable protection for identifiers, corresponding rules and tests are needed.

### 5.3. Do not validate one form then use another

A common risk is data getting decoded, normalized, or transformed further after validation. Then the value reaching the sink differs from the evaluated value.

Tests should track representations across relevant boundaries, not only input and error responses. Especially for paths, identifiers, or values forwarded to other services, components must agree on interpretation.

Do not apply repeated decoding just to "sanitize more." The count and locations of decoding must match the protocol and defined design.

## 6. Testing parsers and inconsistent interpretations

### 6.1. Duplicate keys must be checked before info is lost

A parser may retain only one value when encountering multiple keys with the same name. If an upstream checker and the application pick different values, processing outcomes can diverge.

Illustrative body fragment:

```json
{
  "maxRows": 1,
  "maxRows": 10000
}
```

Per IV-PARSE-02, requests containing duplicate keys must be rejected. Picking "first value" or "last value" must not be treated as meeting this requirement.

Also test key names written with escapes that decode to the same name:

```json
{
  "maxRows": 1,
  "\u006daxRows": 10000
}
```

Both fragments must be placed into requests complete with remaining fields when testing the API, so missing-field errors do not mask duplicate-key checks. Also test duplicate keys inside the `period` object.

The test suite must be able to send the exact body containing duplicate keys. Building a map and serializing it may drop duplicate keys before the request even reaches the system.

### 6.2. Unknown fields and out-of-contract property assignment

Try adding fields such as:

```json
{
  "ownerId": "OTHER-USER",
  "status": "COMPLETED",
  "workspaceId": "OTHER-WORKSPACE"
}
```

This is an addition to a test body, not a complete request.

Under the example contract, the server must reject undeclared fields. Then verify no object, job, or sensitive property was assigned from these values.

Simultaneously, for valid requests, verify owner and workspace actually come from server-confirmed identity, authorization, and parameter sources.

A product might choose to ignore unknown fields instead of rejecting them. If so, specify clearly and prove those fields do not impact state. Do not let object-mapping mechanisms decide policy implicitly.

### 6.3. Structural errors to test

Within the chosen parser and protocol scope, the suite may include:

- Incomplete JSON, invalid delimiters, or trailing data after the root value.
- Array, string, or `null` at root when the contract requires an object.
- Invalid UTF-8 byte sequences.
- Invalid escapes or strings containing lone surrogates.
- Numbers in representations not accepted by the contract.
- Overly deeply nested objects or arrays.
- Oversized bodies or unsupported content types.

For invalid UTF-8 data, build requests from raw bytes appropriately. Passing data through a string encoder may replace bad bytes with replacement characters and stop the test from testing the original condition.

Similarly, tests for `1000.0` or `1e3` must preserve tokens on the wire. A serializer automatically turning them into `1000` loses the scenario under test.

### 6.4. Do not mix value sources in unspecified ways

If an endpoint accepts values from path, query, header, and body, define which source is authoritative and how conflicts are handled.

In the example, workspace is selected via path and authorized; the body has no `workspaceId` field. A body field must not override the already-checked workspace.

For endpoints accepting repeated parameters in queries or forms, separate requirements are needed on rejecting, accepting a list, or picking one value. Do not apply JSON's duplicate-key policy implicitly to every protocol.

## 7. Testing semantics and cross-field relationships

### 7.1. Well-formatted dates are not necessarily valid dates

Cases to distinguish:

| Value | Expectation under example contract |
| --- | --- |
| `2026-06-01` | Valid date |
| `2026-13-01` | Reject because month is invalid |
| `2026-02-29` | Reject because calendar date is invalid |
| `2028-02-29` | Valid date if other relationships hold |
| `2026-6-1` | Reject because not matching chosen representation |
| `2026-06-01T00:00:00Z` | Reject because contract accepts dates, not timestamps |

Do not validate calendar dates solely with a digit-matching regex. Strict date parsing and evaluation are needed, without rolling non-existent dates into the next month.

### 7.2. Individually valid fields yet invalid whole request

Examples:

- `fromDate = 2026-06-30`, `toDate = 2026-06-01`: two valid dates yet wrong order.
- `fromDate = 2026-06-01`, `toDate = 2026-07-01`: exactly 31 days inclusive, accepted.
- `fromDate = 2026-06-01`, `toDate = 2026-07-02`: 32 days, rejected.

These tests detect missing cross-field checks and off-by-one bugs.

For `labels`, individual strings may match the pattern yet the array remains invalid if exceeding element count or containing duplicates. The example contract uses pattern-valid ASCII labels without auto case-folding; test that exact rule.

### 7.3. Do not confuse valid data with access rights

A request with completely valid schema where the caller lacks report-creation permission must still be handled per authorization requirements.

To test validation in isolation, use an authorized caller. To test interactions, write separate tests specifying:

- Which conditions the request violates.
- Which layer is expected to handle first.
- Which info must not be disclosed to unauthorized callers.
- Which side effects are prohibited.

Do not use one request simultaneously wrong in permissions, type, and size and then conclude all three control layers are verified.

## 8. Input validation and related security requirements

### 8.1. Strings with quotes need not always be rejected

A title such as:

```text
O'Reilly & <b>nội bộ</b>
```

does not violate the stated `title` rules if length and Unicode conditions are met. In the example contract, it is text data.

Tests must verify the system stores the exact value without silently stripping characters to "sanitize." When the value is used in queries or display, verify the corresponding safety mechanisms.

Merely banning quotes or a list of suspicious strings does not prove injection is prevented. Conversely, accepting a valid character does not mean concatenating it directly into statements or HTML is allowed.

### 8.2. Do not use validation as evidence replacing sink protection

| Where data is used | Requirements to consider beyond validation |
| --- | --- |
| Data queries | Separate data from command structure via appropriate mechanisms |
| HTML pages or UI | Context-appropriate output encoding |
| Export files | Safe handling per format and consuming application |
| Paths or filenames | Constrain target resources and allowed scope |
| External service addresses | Allowed-destination policy, not merely valid URL syntax |
| Logs and audit | Field limits, event structure, and secret protection |

A value valid at the form layer can still be misused at the sink. Traceability must preserve links across these requirements rather than marking all passed because one validation test rejected a few strings.

### 8.3. Resource limits are also input conditions

Body size, depth, element count, and string length must be checked at appropriate points.

Tests can craft near-limit data to evaluate:

- Requests are blocked at the right level without side effects.
- The parser produces no unhandled errors or hangs the process.
- Responses contain no internal details.
- Other valid requests continue being served under defined load conditions.

If conclusions about timing or resources are needed, thresholds, load conditions, and measurement methods are required. One call "feeling slow" is not enough to conclude a violation.

Testing regular expressions must also watch input length and adverse inputs. Do not use a single trial to claim all patterns and all lengths are safe.

If the product supports compressed bodies or files, specify post-decompression limits and handling of related resources. Do not infer processed-content limits solely from wire size. The running example does not support compression, so test proper rejection per contract.

## 9. Organizing an executable test case

### 9.1. Specification template

```yaml
testId: IV-MAXROWS-UPPER-BOUND
requirementIds:
  - IV-SCHEMA-01
field: maxRows
preconditions:
  - "Caller has permission to create reports in test workspace"
  - "Body is valid in all other conditions"
mutation:
  rawValue: "10001"
  tokenType: "JSON integer"
expected:
  status: 422
  errorField: maxRows
  forbiddenBusinessEffects:
    - "Do not create report"
    - "Do not create job"
    - "Do not create file or external processing call"
observations:
  - "Response"
  - "Business data tied to the attempt"
  - "Queues and mocked dependencies"
```

In the example, `rawValue` describes the token sent on the wire. This is a test specification, not an API body containing a `rawValue` field.

Requirement identifiers should be specific enough for each rule. When building a real catalog, assign separate IDs for `maxRows` domain, `title` length, and date relationships so every finding does not get lumped into one generic schema ID.

### 9.2. Pseudocode for input variants

```text
fixture = createAuthorizedWorkspaceFixture(runId)
validRequest = buildValidReportRequest()

positive = sendReportRequest(validRequest, fixture.session)
assert positive.status == 202
assert exactlyOneExpectedJobCreated(positive.traceId)

for case in validationCases:
    request = buildExactRequestBytes(validRequest, case.mutation)
    before = snapshotRelevantBusinessState(fixture.workspace)

    response = sendRawRequest(request, fixture.session)

    assert response.status == case.expectedStatus
    assert matchesStableErrorContract(response)
    assert doesNotExposeForbiddenData(response)

    boundary = waitForRelevantProcessingToSettle(response.traceId)
    if not boundary.reached:
        recordInconclusive(case, "Insufficient observation of side effects")
        continue

    assert businessStateUnchangedForRejectedInvocation(
        before, fixture.workspace, response.traceId
    )
    assert noReportJobFor(response.traceId)
    assert noExportArtifactFor(response.traceId)
    assert noExternalProcessingCallFor(response.traceId)

    recordAssertionsAndEvidence(case)
```

This is pseudocode, not a specific library's API. Assertions must be executed by the runner and fail the test when conditions are false.

Fixtures and snapshots must isolate each attempt's activity. The positive control already created one valid job, so subsequent tests cannot assert system-wide total jobs equal zero.

Settling milestones must be grounded in architecture and test-harness control. Not seeing a job right after the response is insufficient if related tasks are still running.

### 9.3. Checking accepted data too

For valid requests, do not assert only 202:

- Title stored in the finalized NFC form.
- Missing `labels` normalized to an empty array.
- Numeric values not truncated, rounded, or altered out of contract.
- Date ranges accurate, not shifted by unrequested conversions.
- Owner and workspace sourced from server-side authorities.
- Jobs receive the exact validated data.
- Each request creates exact effects per endpoint rules.

Accepting a request yet storing wrong values also fails requirements.

## 10. Choosing test layers and measuring coverage

### 10.1. Complementary layers

| Layer | Should check | Limitations |
| --- | --- | --- |
| Validation logic | Partitions, boundaries, dates, and field relationships | Does not prove parsers, middleware, and data binding are right |
| Parser and binding | Invalid bytes, duplicate keys, numbers, types, and structural limits | Does not prove absence of business side effects |
| API integration | Response contracts, fixture permissions, state, and jobs | Must keep sufficient data and reproducible observations |
| Background processing | Data passed and used properly after validation | Needs synchronization points and related traces |
| Other ingestion paths | Imports, integrations, or messages across trust boundaries | Not automatically covered by primary API tests |

An internal component may receive data from multiple sources. Decide what it may trust and what it must check itself. Do not assume all internal network messages went through the same validator.

### 10.2. Property-based testing

Beyond fixed example tests, data can be generated by properties:

- Every out-of-domain `maxRows` value is rejected when other fields are valid.
- Field order in an object does not alter outcomes.
- NFC-equivalent forms of `title` produce expected normalized values.
- Adding an unknown field causes rejection per contract.
- Post-parse valid data is not transformed into an unchecked value.

Generators must preserve baseline conditions. If every request misses a required field, thousands of rejections still fail to verify the targeted value domain.

With randomized tests or fuzzing, save seeds, necessary input bytes, and test-suite versions for reproduction. Do not save real secrets into output files.

### 10.3. Coverage matrix by rule

Each rule can be tracked across groups:

- Ordinary valid.
- Valid at boundary.
- Invalid just outside boundary.
- Wrong type, missing, and null.
- Alternate representations or normalization.
- Relationships with other fields.
- Side effects and stored data.
- Parser limits and failure behavior when relevant.

High test counts do not by themselves prove quality. Know which rules still lack assertions or have not run on the right entry paths.

## 11. Evidence and evaluating results

A useful result needs:

| Content | Purpose |
| --- | --- |
| Requirement ID and test ID | Know which rule is verified |
| Build, config, and related parser/validator versions | Reproduce actual interpretation |
| Environment and fixtures | Separate permission errors, baseline data, and validation |
| Byte-exact requests or reproducible descriptions | Preserve numeric tokens, duplicate keys, and tested encodings |
| Expectations and actual assertions | Explain why pass or fail |
| Traces, jobs, and baseline data | Check side effects |
| Observation sources and window | Bound conclusions |
| Redacted data and redaction rules | Protect info in evidence |

Do not automatically save full requests if they contain sensitive data. Use synthetic fixtures and keep only parts needed to reproduce.

Distinguish results:

- **PASS:** mandatory assertions were observed and passed.
- **FAIL:** outcome contradicts contract, e.g. accepting strings for numbers or still creating jobs after denial.
- **ERROR:** test suite or infrastructure could not execute the test as intended.
- **INCONCLUSIVE:** lacks observations to conclude, e.g. unclear if background processing settled.
- **SKIPPED:** test not executed with a recorded reason.

If expecting 422 yet receiving 500, do not treat it as "input blocked." Determine whether the bug is in product or environment and check state, exposed data, or related effects.

When fixing bugs, keep links to prior findings and rerun impacted tests. If changing parsers, coercion modes, or normalization rules, re-evaluate parts of the contract whose meaning may shift.

## 12. Common pitfalls

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Testing only UI | APIs or import paths may not apply the same rules | Test each entry point and trust boundary |
| Having only invalid-input tests | May wrongly reject valid data | Add positive controls, Unicode, and boundary values |
| Using character count with unclear units | Client and server interpret limits differently | Pin down bytes, code points, or appropriate units |
| Letting parsers coerce implicitly | Out-of-contract requests get accepted | Test raw tokens and actual binding config |
| Creating duplicate keys with ordinary maps | Test loses duplicates before sending | Use byte or string representations preserving structure |
| Using date-pattern regex as sole check | Non-existent dates slip through | Parse dates strictly and check relationships |
| Transforming further after validation | Used value differs from checked value | Align order and test across boundaries |
| Stripping suspicious chars from every string | Corrupts data yet still does not prove injection prevention | Pin down field contracts and protect sinks |
| Asserting only error codes | Misses jobs, files, or altered state | Verify business side effects |
| Using one request failing multiple conditions | Unclear which layer was actually tested | Isolate conditions first, then add interaction tests |
| Assuming shallow schema bounds the parser | Deeply nested bodies can impact pre-validation | Set and test limits at the parser |
| Inventing rules absent from requirements | Tests and product argue over outcomes | Clarify requirements and update versions first |

## 13. Checklist to finalize an input validation test suite

- [ ] Every field has clear type, requiredness, value domain, and null semantics.
- [ ] Lengths have defined measurement units and normalization order.
- [ ] Valid, boundary, and just-outside-boundary tests exist.
- [ ] Missing-field, wrong-type, unknown-field, and malformed-structure tests exist.
- [ ] Numeric tokens, duplicate keys, and byte encodings are preserved in test requests.
- [ ] Dates and cross-field relationships are checked semantically.
- [ ] Body size, depth, and element-count limits are verified at the right layer.
- [ ] Validation does not substitute for authorization or sink protection.
- [ ] Error responses are structured and do not leak forbidden data.
- [ ] Rejected requests create no out-of-contract business side effects.
- [ ] Valid requests store and forward the exact validated values.
- [ ] Environments, versions, fixtures, and evidence suffice for reproduction.
- [ ] Unrun or observation-lacking cases are not counted as PASS.

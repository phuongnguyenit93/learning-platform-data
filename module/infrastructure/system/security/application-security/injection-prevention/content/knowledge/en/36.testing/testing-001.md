# Unit validation test: unit testing for data boundaries against injection

## 1. What is a unit validation test?

**Unit validation tests** are small-scope, independent, and repeatable tests used to verify that a **validator, schema parser, value object, or policy function** accepts valid data according to a contract and rejects data outside the contract. Unlike end-to-end HTTP testing, a unit test can invoke a validation function directly, without starting a server, needing a real database, or depending on network services.

For example, an API for creating a report export job must only accept:

~~~json
{
  "report_id": "rpt_84ae",
  "format": "pdf",
  "include_archived": false,
  "max_rows": 100
}
~~~

Unit validation tests must answer concrete questions:

- Is `report_id` required, of type string, matching the expected pattern, and within length bounds?
- Does `format` only accept the enum `"pdf"` or `"csv"`?
- Must `include_archived` **be a Boolean**, without treating `"false"` as `false`?
- Is `max_rows` an integer within the allowed range, rejecting `NaN`/`Infinity`?
- Is an object from an untrusted source rejected if it contains `tenant_id`, `is_admin`, `raw_sql`, or unknown nested fields?
- Does a rejected request **avoid calling the business service** and avoid creating side effects?
- Is the validated data forwarded as a **validated DTO**, without reusing the raw payload?

Unit tests are only **one layer of defense**. A `report_id` valid in format does not guarantee the actor has permission to read another tenant's report; a string that passes a schema must still be bound as a SQL parameter or contextually output-encoded.

The lesson **"Unit validation test"** belongs to the chapter **"Testing"** of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module examines injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax—including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—while introducing parameterization, contextual output encoding, testing, and context-specific defenses. Within this lesson, the focus is on **verifying input contracts at the unit level** and connecting to subsequent processing boundaries; it is not yet a specialized QA pass for the entire module.

### Learning objectives

After this lesson, you will be able to:

1. Isolate validators into easily testable units without requiring an HTTP server or a real database.
2. Design a test matrix covering **happy paths, invalid types, missing/null, unknown keys, boundary values, and nested objects**.
3. Write table-driven tests with Python/Pydantic, TypeScript/Zod, Go, and Java Bean Validation.
4. Test normalization/canonicalization, Unicode, duplicate JSON keys, and parser disagreements according to each function's responsibility.
5. Verify that validators **fail closed** and do not implicitly convert invalid input into a broader-privilege operation.
6. Use spies/fakes to verify that validation fails **before any side effects occur**.
7. Design property-based/fuzz tests and invariant-based regression tests.
8. Understand clearly that unit validation tests do not replace SQL parameterization, authorization, RLS, output encoding, or integration tests.
9. Avoid false-green tests caused by mocks that always return true, asserting only status codes, or duplicating production logic in tests.
10. Connect the test suite to CI, mutation testing, coverage, and sink-specific injection risks.

## 2. Where does validation sit in injection prevention?

~~~mermaid
flowchart TD
    A["HTTP / GraphQL / CLI / Queue / Webhook"] --> B["Untrusted bytes / object"]
    B --> C["Resource & transport limits"]
    C --> D["Parser / typed schema"]
    D --> E["Pure field validator"]
    E --> F["Cross-field constraints"]
    F --> G["Validated DTO"]
    G --> H["Trusted actor + authorization"]
    H --> I["Business logic / state invariants"]
    I --> J["Safe sink APIs"]
    J --> K["DB / OS / Template / URL"]
    K --> L["Output DTO + contextual encoding"]
    M["Unit validation tests"] -. "Check accepted/rejected inputs" .-> D
    M -. "Check constraints" .-> E
    M -. "Check resulting DTO" .-> G
    N["Integration/security tests"] -. "Check auth & sinks" .-> H
    N -. "Check side effects" .-> J
~~~

Separating responsibilities is a prerequisite for accurate testing:

| Responsibility | Example | Primary testing level |
| --- | --- | --- |
| Parser | Bytes → JSON object | Parser tests/contract tests |
| Structural validation | Required fields, exact types | Unit validation |
| Domain validation | Enum, range, cross-field | Unit or domain unit tests |
| Canonicalization | Normalize URI/identifier per contract | Unit property tests |
| Authorization | Does the actor have permission on the resource? | Policy unit + DB/integration |
| Sink safety | SQL bind, OS argv, template autoescape | Integration/API/component tests |
| Output encoding | Context-appropriate HTML/CSS/URL/CSV | Encoder unit + browser/consumer tests |
| Error handling | Public codes, no raw input leakage | Mapper unit + HTTP integration |
| Side effects | No DB rows created when invalid | Service unit spies + integration |

**There is no single validator that "prevents all injections."** It ensures data belongs to a contracted domain; subsequent execution components must still keep data separate from syntax.

### 2.1. Unit tests and integration tests complement each other

Unit test:

~~~text
parseExportRequest({format: "exe", ...}) -> InvalidFormat
~~~

Integration test:

~~~text
POST /exports with format="exe"
  -> 422 per API contract
  -> no new export_jobs
  -> no outbox events
  -> no CLI process
~~~

If you only write the first test, the controller might **forget to call the validator** or use the raw body after validation. If you only write the second test, a failure makes it harder to pinpoint whether the bug is in the parser, schema, or service.

### 2.2. Test behavior, not meaningless implementation details

Unit tests should verify **public results and invariants** of the validator: success/failure, field errors, normalized output, and no unexpected exceptions thrown. There is no need to assert that the validator calls exactly 17 helpers or uses an exact internal regex string unless that is part of a published contract.

## 3. Design the input contract before writing tests

Without a contract, a test suite often reflects what the implementation **happens** to accept rather than security requirements.

An illustrative contract:

| Field | Wire type | Required | Policy |
| --- | --- | --- | --- |
| `report_id` | String | Yes | `rpt_` + 1–48 alphanumeric/underscore/hyphen characters |
| `format` | String | Yes | Exactly `pdf` or `csv` |
| `include_archived` | Boolean | No | Defaults to `false` if missing; `null` is invalid |
| `max_rows` | Integer | Yes | 1–10,000, no float/NaN/infinite |
| Other fields | — | No | Reject unknown fields |
| `tenant_id` | — | Not accepted | Derived from authenticated context |
| `requested_by` | — | Not accepted | Derived from server identity |
| `command`/`sql` | — | Not accepted | No raw executable syntax allowed |

A well-structured test suite is derived from this contract rather than merely copying three examples at the controller.

### 3.1. When do you need per-field validators vs. whole-object validators?

- `validateReportId(x)`: type, length, pattern.
- `validateFormat(x)`: enum.
- `validateMaxRows(x)`: exact positive integer within range.
- `parseExportRequest(raw)`: object shape, required/optional fields, unknown keys, and defaults.
- `validateExportPolicy(dto, actor, resource)`: role/ownership/state (domain policy, not just a simple pure schema).

### 3.2. Decisions that must be documented explicitly

- Is `"PDF"` allowed and automatically lowercased?
- Is `"  pdf  "` allowed and automatically trimmed?
- Is `max_rows=0` interpreted as "fetch all" or invalid?
- Is `include_archived=null` equivalent to missing?
- Are duplicate JSON fields rejected before the schema runs?
- Do ID fields allow Unicode or only ASCII?
- Are unknown fields rejected, ignored, or preserved per a versioning contract?

**Fail closed is the sensible default for command APIs.** If a feature requires backward compatibility, exceptions should be explicitly described in the contract and covered by dedicated tests.

## 4. Anatomy of a validation unit test

A good unit test should have:

1. **Arrange**: construct explicit input and the validator under test.
2. **Act**: invoke the validator or parser.
3. **Assert**: verify success/failure, output data, or exact error code.
4. **Invariant**: if invalid, no implicit type coercion/side effect; if valid, output matches the contract.
5. **Isolation**: no real DB reads, no network needed, no unexpected clock or locale dependencies.
6. **Determinism**: the same input and config produce the same result; avoid unseeded/non-replayable randomness.

~~~text
Given format="pdf", max_rows=100
When parseExportRequest(...)
Then accept and return DTO {format:"pdf", max_rows:100}

Given format="shell"
When parseExportRequest(...)
Then reject INVALID_FORMAT
And do not invoke business service
~~~

### 4.1. Unit tests should not rely on HTTP status codes

A pure validator does not need to know `400` or `422`. It can return a typed `ValidationError` or `Result<DTO, Issues>`; the HTTP mapper layer decides the status per the API contract. Write separate HTTP tests for that mapping.

### 4.2. Do not just assert "throws"

~~~python
# Too weak if the validator could crash due to an arbitrary error.
with pytest.raises(Exception):
    validate_input(value)
~~~

Better yet, assert the **controlled error type or reason code**:

~~~python
with pytest.raises(ValueError, match="INVALID_FORMAT"):
    validate_format("exe")
~~~

If a schema library returns a structured errors object, assert the field path and public-safe reason rather than relying on a raw stack trace.

## 5. Test matrix for a single field

Example `format∈{"pdf","csv"}`:

| Category | Input | Expectation |
| --- | --- | --- |
| Happy path | `"pdf"` | Accept |
| Happy path | `"csv"` | Accept |
| Unknown enum | `"exe"` | Reject |
| Empty | `""` | Reject |
| Wrong case | `"PDF"` | Reject if contract is exact |
| Surrounding whitespace | `" pdf "` | Reject if not normalized |
| Null | `null` | Reject |
| Missing | Key absent | Reject |
| Number | `1` | Reject |
| Boolean | `true` | Reject |
| Array | `["pdf"]` | Reject |
| Object | `{"$ne":null}` | Reject |
| Long string | Thousands of characters | Reject within resource bounds |
| Unicode lookalike | Characters resembling Latin | Reject if exact ASCII enum |
| SQL-like string | Contains quotes/semicolon | Reject because not in enum, not via denylist |
| OS flag-looking string | `"--version"` | Reject because not in enum |

A safe test suite **does not need to enumerate every attack payload**. Type/range/grammar partitions are the primary source of coverage. Special strings only help verify the boundary between data and syntax.

### 5.1. Why is testing `"exe"` more important than only testing `"; DROP..."`?

Validation must reject **every value not in the enum**, not just a list of dangerous keywords. If tests only use famous payloads, developers might patch with a denylist and still let other unexpected inputs pass through.

### 5.2. A valid input does not prove the operation is authorized

`format="pdf"` is valid per schema; the actor might still not be permitted to export that report. Validator unit tests must never claim to be authorization tests.

## 6. Equivalence partitioning and boundary value analysis

For `max_rows` as an integer in [1, 10,000]:

| Partition | Input | Expectation |
| --- | --- | --- |
| Minimum valid | `1` | Accept |
| Typical valid | `100` | Accept |
| Maximum valid | `10000` | Accept |
| Below minimum | `0` | Reject |
| Negative | `-1` | Reject |
| Above maximum | `10001` | Reject |
| Fraction | `1.5` | Reject |
| String | `"100"` | Reject if strict |
| Boolean | `true` | Reject even though Python bool is a subclass of int |
| Null | `null` | Reject |
| NaN | `NaN` | Reject if validator receives numeric input directly |
| Infinity | `Infinity` | Reject |
| Big integer | Number exceeding parser-safe range | Reject or follow decimal/bigint contract |

**Note:** Standard JSON does not allow `NaN` or `Infinity` tokens; those two values may come from internal code, extended parsers, JavaScript, or non-JSON APIs. Tests should distinguish **raw JSON parser rejection** from **a validator receiving a runtime object**.

### 6.1. Boundaries should be derived from the contract

Instead of trying 500 random numbers, use `min-1, min, min+1, max-1, max, max+1` to catch `<`/`<=` and off-by-one bugs. Property-based tests can then find any remaining edge cases.

### 6.2. "0 means unlimited" is often dangerous

Some APIs treat `limit=0` as unlimited; if the business contract forbids this, unit tests must reject `0` to prevent query/resource exhaustion.

## 7. Missing, null, empty, false, and zero

For an object schema:

~~~json
{
  "format": "pdf",
  "include_archived": false
}
~~~

An optional field has multiple states:

- **Missing**: key absent; an explicit default may be applied.
- **Present null**: null value; not equivalent to missing by default.
- **Present false**: valid Boolean.
- **Present empty string**: string `""`, distinct from `false`.
- **Present numeric zero**: number `0`, should not be treated as missing.
- **Present empty object/array**: different type, usually invalid.

### 7.1. Tests must not turn `"false"` into `true`

~~~javascript
Boolean("false") === true;
~~~

Therefore, testing `include_archived:"false"` is an important negative case. If coerced incorrectly, the system could export archived records even when the user thought they requested not to include them.

### 7.2. Do not use truthiness as validation

~~~javascript
// ANTI-PATTERN: 0, false, and "" are conflated.
const maxRows = req.body.max_rows || 10000;
~~~

Unit tests must distinguish missing from invalid zero and valid false on a per-field basis. If a default only applies when missing, use explicit schema default/undefined semantics and test them clearly.

## 8. Object shape and unknown fields

A client might send:

~~~json
{
  "report_id": "rpt_84ae",
  "format": "pdf",
  "max_rows": 100,
  "include_archived": false,
  "tenant_id": "another_tenant",
  "is_admin": true
}
~~~

A strict schema should **reject the entire request** or at least prevent unknown fields from affecting the model; for command APIs, rejecting helps catch client drift and mass assignment early.

### 8.1. Cases to test

- Unknown top-level key.
- Unknown nested key.
- Input object is an array.
- Input object is null.
- Object with inherited properties when the validator receives a live JavaScript object directly.
- Object with prototype-sensitive keys like `__proto__` if passing through a library that performs deep merges.
- Object with getters or Proxies with side effects (only when the validator actually receives live JS objects; JSON parsing usually produces plain data).
- Extra fields named similarly to server-owned `tenantId`/`tenant_id`.
- Unknown operation discriminator `kind`.

### 8.2. Do not assume schema stripping unknown fields is enough if raw body is used

If `safeParse` strips unknown fields, yet the business service still uses `req.body`, unknown fields can still reach the ORM. Controller/service unit tests must assert that the **exact parsed DTO** is forwarded.

### 8.3. The trust zone after validation is not an "object clean for every sink"

An object with the right shape can still contain values that are special to HTML, SQL, or CSV. That may be **allowed** in free-form fields like a title. Sink-level parameterization/encoding remains mandatory.

## 9. Nested schemas and cross-field validation

A complex request:

~~~json
{
  "report_id": "rpt_84ae",
  "format": "csv",
  "max_rows": 100,
  "include_archived": false,
  "filters": {
    "date_from": "2026-11-01",
    "date_to": "2026-11-30",
    "tags": ["security", "testing"]
  }
}
~~~

Tests need to verify:

- Is `filters` strictly an object, not an array?
- Do `date_from` and `date_to` parse according to ISO date/calendar semantics?
- Is `date_from <= date_to`?
- Is `tags` an array of strings, without nested objects/operators?
- Individual tag length and maximum number of tags?
- Are out-of-schema keys like `filters.$where` rejected?
- Is the timezone/UTC policy consistent?
- If `format="pdf"`, are certain filters supported?
- Are duplicate tags deduplicated, rejected, or preserved?

### 9.1. Domain rules still must be tested separately

A schema-valid date range may exceed a retention window or resource permission. Rules that depend on the current report/tenant/actor generally belong in **domain-policy unit tests** or integration tests, rather than forcing a pure parser to know database state.

### 9.2. Avoid conflating normalization and validation

If you want to normalize tags with Unicode NFC/lowercase, test the **canonical output form** and verify that the same form is used in lookups. Do not automatically normalize titles, opaque IDs, or case-sensitive tokens unless permitted by the contract.

## 10. Testing policies should be invariant-based

For a validator, define at least three groups of invariants:

**Acceptance:** every value permitted by the contract must be accepted and preserve its semantics.

**Rejection:** every value outside the allowed domain is rejected with a controlled error, without crashing or causing side effects.

**Output integrity:** when accepted, the result is a schema-compliant DTO; server-managed fields cannot appear merely because the input had extra keys, and normalized values follow the exact policy.

For example:

~~~text
For all accepted ExportRequest:
  format ∈ {"pdf", "csv"}
  1 <= max_rows <= 10000
  include_archived ∈ {true, false}
  report_id matches required ID grammar
  keys are exactly declared keys

For all rejected inputs:
  no domain service invocation
  no raw exception/secret in public error
  no widening of privileges or default to "all reports"
~~~

### 10.1. Invariants make tests resilient against implementation drift

If the implementation changes from regex to a parser/typed library while preserving the contract, unit tests should continue to pass. If behavior drifts outside the contract, tests must fail and trigger a review rather than modifying expected values to "make them green."

### 10.2. Do not infer validation is "safe" because it catches special keywords

A string with quotes may be valid for a title and **must be accepted**, not stripped. The right invariant for a title is its type/length/content policy, not "contains no SQL characters."

## 11. Layered test suite diagram

~~~mermaid
flowchart TD
    A["Contract / threat model"] --> B["Partitions & boundaries"]
    B --> C["Pure validator unit tests"]
    B --> D["Domain policy unit tests"]
    C --> E["Property / fuzz tests"]
    D --> F["Service spies: no side effects"]
    E --> G["Integration: parser & HTTP"]
    F --> G
    G --> H["DB/OS/HTML sink safety tests"]
    H --> I["Regression + CI"]
    J["Mutation testing"] -. "Measure test sensitivity" .-> C
    J -. "Measure test sensitivity" .-> F
~~~

The unit validation suite is the **first layer**: fast, deterministic, and run frequently. You should not make a validator test touch a real DB and still claim it is a pure unit test; depending on architecture, that may be a component test or an integration test.

## 12. Python: writing testable pure validators

Let us build a simple helper to establish an **explicit contract** before reaching for a schema library. This is illustrative code for unit tests, requiring no database/HTTP:

~~~python
import re
from dataclasses import dataclass

REPORT_ID_PATTERN = re.compile(r"^rpt_[A-Za-z0-9_-]{1,48}$")
FORMATS = frozenset({"pdf", "csv"})

@dataclass(frozen=True)
class ExportRequest:
    report_id: str
    format: str
    include_archived: bool
    max_rows: int

class InvalidInput(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code

def parse_export_request(raw: object) -> ExportRequest:
    if type(raw) is not dict:
        raise InvalidInput("INVALID_OBJECT")

    required = {"report_id", "format", "max_rows"}
    allowed = required | {"include_archived"}

    if not required.issubset(raw):
        raise InvalidInput("MISSING_FIELD")
    if set(raw) - allowed:
        raise InvalidInput("UNKNOWN_FIELD")

    report_id = raw["report_id"]
    if type(report_id) is not str or not REPORT_ID_PATTERN.fullmatch(
        report_id
    ):
        raise InvalidInput("INVALID_REPORT_ID")

    output_format = raw["format"]
    if type(output_format) is not str or output_format not in FORMATS:
        raise InvalidInput("INVALID_FORMAT")

    max_rows = raw["max_rows"]
    # type(...) is int excludes bool in Python.
    if type(max_rows) is not int or not (1 <= max_rows <= 10000):
        raise InvalidInput("INVALID_MAX_ROWS")

    include_archived = raw.get("include_archived", False)
    if type(include_archived) is not bool:
        raise InvalidInput("INVALID_INCLUDE_ARCHIVED")

    return ExportRequest(
        report_id=report_id,
        format=output_format,
        include_archived=include_archived,
        max_rows=max_rows,
    )
~~~

### 12.1. Rationale behind this design

- Input type is `object`, without assuming the caller already supplied a dict.
- `type(...) is bool` distinguishes a strict Boolean from a string or integer.
- `type(max_rows) is int` prevents Python `True` from being treated as `1`.
- `fullmatch` checks the **entire** `report_id`, not just a prefix.
- Unknown keys are not carried into the DTO.
- `dataclass(frozen=True)` prevents normal attribute mutation after parsing; the fields are all immutable primitives in the example.
- Error codes belong to a **code-generated set**; raw input is never used to construct messages.

### 12.2. Limitations of a pure validator

This function validates **Python objects**; it does not govern raw JSON duplicate-key behavior, encoding, max bytes, or HTTP content type. It does not check actor permissions, tenant isolation, SQL safety, or report existence. Those concerns belong to other boundaries and require separate tests.

### 12.3. Why not catch every exception and return a valid default?

If `raw` is malformed, you must not fall back to an `ExportRequest` with `report_id="all"` or `max_rows=10000`. In a privileged command, **invalid input must fail closed** instead of mutating into a different business request.


## 13. Pytest: table-driven tests for the validator

Table-driven tests clarify **equivalence classes** and make it easy to add regressions when bugs are discovered.

~~~python
import pytest

VALID_REQUEST = {
    "report_id": "rpt_84ae",
    "format": "pdf",
    "include_archived": False,
    "max_rows": 100,
}

@pytest.mark.parametrize(
    "overrides",
    [
        {"format": "pdf"},
        {"format": "csv"},
        {"max_rows": 1},
        {"max_rows": 10000},
        {"include_archived": True},
        {"include_archived": False},
    ],
)
def test_valid_variants_are_accepted(overrides):
    raw = {**VALID_REQUEST, **overrides}
    parsed = parse_export_request(raw)

    assert parsed.report_id == raw["report_id"]
    assert parsed.format == raw["format"]
    assert parsed.max_rows == raw["max_rows"]
    assert parsed.include_archived is raw["include_archived"]


@pytest.mark.parametrize(
    ("overrides", "expected_code"),
    [
        ({"format": "exe"}, "INVALID_FORMAT"),
        ({"format": ""}, "INVALID_FORMAT"),
        ({"format": "PDF"}, "INVALID_FORMAT"),
        ({"format": " pdf "}, "INVALID_FORMAT"),
        ({"format": None}, "INVALID_FORMAT"),
        ({"format": ["pdf"]}, "INVALID_FORMAT"),
        ({"format": {"$ne": None}}, "INVALID_FORMAT"),
        ({"max_rows": 0}, "INVALID_MAX_ROWS"),
        ({"max_rows": -1}, "INVALID_MAX_ROWS"),
        ({"max_rows": 10001}, "INVALID_MAX_ROWS"),
        ({"max_rows": 1.5}, "INVALID_MAX_ROWS"),
        ({"max_rows": "100"}, "INVALID_MAX_ROWS"),
        ({"max_rows": True}, "INVALID_MAX_ROWS"),
        ({"include_archived": "false"}, "INVALID_INCLUDE_ARCHIVED"),
        ({"include_archived": 0}, "INVALID_INCLUDE_ARCHIVED"),
        ({"include_archived": None}, "INVALID_INCLUDE_ARCHIVED"),
        ({"report_id": ""}, "INVALID_REPORT_ID"),
        ({"report_id": "other_123"}, "INVALID_REPORT_ID"),
        ({"report_id": "rpt_" + "x" * 49}, "INVALID_REPORT_ID"),
    ],
)
def test_invalid_variants_are_rejected(overrides, expected_code):
    raw = {**VALID_REQUEST, **overrides}

    with pytest.raises(InvalidInput) as exc:
        parse_export_request(raw)

    assert exc.value.code == expected_code


@pytest.mark.parametrize(
    "bad_raw",
    [None, [], {}, "not-an-object", 123, True],
)
def test_invalid_top_level_types_are_rejected(bad_raw):
    with pytest.raises(InvalidInput):
        parse_export_request(bad_raw)
~~~

### 13.1. Differences from copy/paste tests

- `VALID_REQUEST` is the baseline fixture.
- Each test changes only **one condition**, reducing ambiguity about the cause of failure.
- The expected error code is part of the **contract**, rather than merely checking that the validator "throws anything."
- Min/max/off-by-one cases are explicitly represented.
- Includes a `True` check for `max_rows` to catch `isinstance(True, int)` bugs.

### 13.2. Testing missing vs. null independently

~~~python
def test_missing_optional_boolean_defaults_to_false():
    raw = {
        "report_id": "rpt_84ae",
        "format": "pdf",
        "max_rows": 100,
    }

    parsed = parse_export_request(raw)
    assert parsed.include_archived is False


def test_present_null_boolean_is_rejected():
    raw = {
        "report_id": "rpt_84ae",
        "format": "pdf",
        "max_rows": 100,
        "include_archived": None,
    }

    with pytest.raises(InvalidInput) as exc:
        parse_export_request(raw)

    assert exc.value.code == "INVALID_INCLUDE_ARCHIVED"


def test_missing_required_field_is_rejected():
    raw = {
        "format": "pdf",
        "max_rows": 100,
    }

    with pytest.raises(InvalidInput) as exc:
        parse_export_request(raw)

    assert exc.value.code == "MISSING_FIELD"
~~~

### 13.3. Testing unknown keys and mass assignment

~~~python
@pytest.mark.parametrize(
    "extra",
    [
        {"tenant_id": "tenant_other"},
        {"is_admin": True},
        {"raw_sql": "SELECT 1"},
        {"requested_by": "another_user"},
        {"kind": "delete_all"},
    ],
)
def test_unknown_fields_are_rejected(extra):
    raw = {**VALID_REQUEST, **extra}

    with pytest.raises(InvalidInput) as exc:
        parse_export_request(raw)

    assert exc.value.code == "UNKNOWN_FIELD"
~~~

Do not assume unknown-field tests are just for "cleaning the DTO." They verify **clients cannot write server-controlled fields** if a developer later accidentally spreads a raw object into an ORM.

## 14. Property-based testing with Hypothesis

Table-driven tests rely on cases enumerated by humans. **Property-based testing** exercises many inputs using generators, uncovering boundary values or combinations the author had not thought of. It is especially useful for:

- Unicode, control characters, and escape sequences.
- Very large integers, negative numbers, and wrong types.
- Nested arrays/objects.
- Strings resembling SQL/NoSQL/JSON/CSS syntax.
- Data with multiple equivalent representations.
- Custom validators that must preserve invariants after normalization.

### 14.1. Invariant: accepted DTO always conforms to the contract

~~~python
from hypothesis import given, strategies as st

@given(
    report_id=st.text(
        alphabet="abcdefghijklmnopqrstuvwxyz"
                 "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                 "0123456789_-",
        min_size=1,
        max_size=48,
    ),
    fmt=st.sampled_from(["pdf", "csv"]),
    archived=st.booleans(),
    rows=st.integers(min_value=1, max_value=10000),
)
def test_valid_generated_inputs_preserve_semantics(
    report_id, fmt, archived, rows
):
    raw = {
        "report_id": "rpt_" + report_id,
        "format": fmt,
        "include_archived": archived,
        "max_rows": rows,
    }

    parsed = parse_export_request(raw)

    assert parsed.report_id == raw["report_id"]
    assert parsed.format == fmt
    assert parsed.include_archived is archived
    assert parsed.max_rows == rows
~~~

In this example, the generator **only produces data within the contract**. The test checks that there is no unexpected normalization or loss of information.

### 14.2. Invariant: arbitrary runtime values do not cause uncontrolled crashes

~~~python
@given(
    st.one_of(
        st.none(),
        st.booleans(),
        st.integers(),
        st.floats(allow_nan=True, allow_infinity=True),
        st.text(max_size=300),
        st.lists(st.integers(), max_size=8),
        st.dictionaries(
            keys=st.text(max_size=10),
            values=st.one_of(
                st.none(), st.integers(), st.text(max_size=20)
            ),
            max_size=8,
        ),
    )
)
def test_validator_returns_dto_or_controlled_rejection(value):
    try:
        result = parse_export_request(value)
    except InvalidInput:
        return

    assert isinstance(result, ExportRequest)
    assert result.format in {"pdf", "csv"}
    assert 1 <= result.max_rows <= 10000
~~~

**Note:** This test alone does not guarantee every invalid value is rejected; an implementation that accepts an unexpected object yet returns a DTO satisfying the assertions could still slip through. Combine it with **negative partitions, exact schema assertions, and mutation testing**.

### 14.3. Hypothesis shrinking aids debugging

When an input fails a test, the property-based framework can shrink the case to a minimal, understandable form. Save the discovered example as a **named regression unit test** rather than relying on an ephemeral random seed for ongoing protection.

### 14.4. Bounded generation

Do not generate gigabyte-sized strings or infinite objects when unit testing a validator. Enforce max sizes/depths and test resource limits in a separate suite; uncontrolled fuzzing can DoS the CI runner itself.

## 15. TypeScript with Zod: declaring a strict runtime schema

TypeScript interfaces are erased at runtime; input validation cannot be replaced with `as ExportRequest`.

~~~typescript
import { z } from "zod";

export const ExportRequestSchema = z.object({
  report_id: z.string().regex(/^rpt_[A-Za-z0-9_-]{1,48}$/),
  format: z.enum(["pdf", "csv"]),
  include_archived: z.boolean().default(false),
  max_rows: z.number().int().min(1).max(10000),
}).strict();

export type ExportRequest = z.infer<
  typeof ExportRequestSchema
>;

export function parseExportRequest(raw: unknown): ExportRequest {
  return ExportRequestSchema.parse(raw);
}
~~~

### 15.1. Specific policies of the schema

- `.strict()` rejects unknown object keys at the top level.
- `format` is an exact enum; no implicit lowercase/trim.
- `include_archived` defaults to Boolean `false` when absent; present `null` is invalid.
- `max_rows` is an integer number within range; does not accept strings.
- `report_id` must full-match the pattern.
- JSON body bytes/depth limits must be enforced at transport; the schema does not replace resource budgets.
- If nested objects exist, define nested `.strict()` accordingly.
- For integers larger than JavaScript's safe range, choose different wire semantics; do not force them into `number` and lose precision.

### 15.2. API names may depend on library version

The example illustrates the desired behavior in Zod; in production, verify API/strictness against the **pinned version** and actual runtime configuration. This lesson does not directly run tests/benchmarks against a specific dependency version.

## 16. Vitest: positive/negative table-driven tests

An example assuming `ExportRequestSchema` is imported from the module in section 15:

~~~typescript
import { describe, expect, it } from "vitest";
import { ExportRequestSchema } from "./export-schema";

const valid = {
  report_id: "rpt_84ae",
  format: "pdf",
  include_archived: false,
  max_rows: 100,
};

describe("ExportRequestSchema", () => {
  it.each([
    ["pdf", "pdf"],
    ["csv", "csv"],
  ])("accepts format %s", (_label, format) => {
    const result = ExportRequestSchema.safeParse({
      ...valid,
      format,
    });

    expect(result.success).toBe(true);
    if (result.success) {
      expect(result.data.format).toBe(format);
    }
  });

  it.each([
    ["unknown enum", { format: "exe" }],
    ["wrong case", { format: "PDF" }],
    ["array", { format: ["pdf"] }],
    ["NoSQL-style object", { format: { $ne: null } }],
    ["boolean string", { include_archived: "false" }],
    ["negative max_rows", { max_rows: -1 }],
    ["zero max_rows", { max_rows: 0 }],
    ["fractional max_rows", { max_rows: 2.5 }],
    ["numeric string", { max_rows: "100" }],
    ["admin field", { is_admin: true }],
    ["tenant field", { tenant_id: "other" }],
    ["null Boolean", { include_archived: null }],
  ])("rejects %s", (_description, badFields) => {
    const result = ExportRequestSchema.safeParse({
      ...valid,
      ...badFields,
    });

    expect(result.success).toBe(false);
  });

  it("fills only documented optional default", () => {
    const { include_archived: _ignored, ...withoutOptional } = valid;

    const result = ExportRequestSchema.safeParse(
      withoutOptional
    );

    expect(result.success).toBe(true);
    if (result.success) {
      expect(result.data.include_archived).toBe(false);
    }
  });

  it("does not silently normalize format", () => {
    expect(
      ExportRequestSchema.safeParse({
        ...valid,
        format: " pdf ",
      }).success
    ).toBe(false);
  });
});
~~~

### 16.1. What these tests do **not** prove

- Whether the controller actually calls the validator when receiving HTTP requests.
- Whether `tenant_id` is pulled into a DB query from the raw body in another layer.
- Whether the ORM uses parameter binding/transactions and authorization scoping.
- Whether input in a title causes XSS when rendered.
- Whether webhook/queue consumers use the right schema.
- Unit tests do not replace the corresponding **integration/security tests**.

### 16.2. Avoid testing the implementation with casts

A TypeScript test can use `unknown` to pass invalid values into the schema; do not bypass types with `as ExportRequest` and pass a raw object straight into a service to claim the service is safe.

## 17. Go: table-driven unit tests for parsers/validators

Go typically declares a struct for input. Note that `encoding/json` parses into Go types; `DisallowUnknownFields` helps reject out-of-contract keys, but **does not automatically reject duplicate keys** and has key-matching behavior depending on version/configuration.

Example of a pure validator without HTTP:

~~~go
package export

import (
    "errors"
    "regexp"
)

type Request struct {
    ReportID       string
    Format         string
    IncludeArchived bool
    MaxRows        int
}

var reportID = regexp.MustCompile(
    "^rpt_[A-Za-z0-9_-]{1,48}$",
)

func Validate(req Request) error {
    if !reportID.MatchString(req.ReportID) {
        return errors.New("INVALID_REPORT_ID")
    }

    if req.Format != "pdf" && req.Format != "csv" {
        return errors.New("INVALID_FORMAT")
    }

    if req.MaxRows < 1 || req.MaxRows > 10000 {
        return errors.New("INVALID_MAX_ROWS")
    }

    return nil
}
~~~

Test:

~~~go
package export

import "testing"

func TestValidate(t *testing.T) {
    tests := []struct {
        name    string
        format  string
        maxRows int
        wantErr bool
    }{
        {"valid minimum", "pdf", 1, false},
        {"valid maximum", "csv", 10000, false},
        {"invalid format", "exe", 100, true},
        {"uppercase rejected", "PDF", 100, true},
        {"zero rejected", "pdf", 0, true},
        {"too large", "pdf", 10001, true},
    }

    for _, tt := range tests {
        t.Run(tt.name, func(t *testing.T) {
            err := Validate(Request{
                ReportID: "rpt_84ae",
                Format: tt.format,
                MaxRows: tt.maxRows,
            })
            if (err != nil) != tt.wantErr {
                t.Fatalf(
                    "Validate() err=%v, wantErr=%v",
                    err, tt.wantErr,
                )
            }
        })
    }
}
~~~

### 17.1. Testing a Go struct does not prove wire types

A Go `int` field cannot hold a floating-point value **once it is already a struct**, yet the JSON deserializer might handle missing/null/unknown fields differently. Write separate tests for **Decode + Validate**: invalid numeric JSON, unknown fields, multiple JSON values, duplicate keys, and data limits.

### 17.2. Missing Boolean requires an explicit policy

A `bool` field in Go defaults to `false` when absent. If the contract distinguishes missing from explicit false, use a pointer or a custom decoder/presence tracking; a pure struct validator cannot recover lost presence information.

### 17.3. Avoid copying production regexes in tests

If the test uses the same regexp constant from production to compute expected outcomes, a bug in the regex could make both code and test "agree incorrectly." Use **contract-driven expected values** that have been reviewed, rather than computing expectations using the logic under test.

## 18. Java/Jakarta Bean Validation: test both annotations and invocation

A DTO with validation annotations:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

public record ExportInput(
    @NotBlank
    @Pattern(regexp = "^rpt_[A-Za-z0-9_-]{1,48}$")
    String reportId,

    @NotNull
    @Pattern(regexp = "^(pdf|csv)$")
    String format,

    @NotNull
    Boolean includeArchived,

    @NotNull
    @Min(1)
    @Max(10000)
    Integer maxRows
) {}
~~~

JUnit 5 example with a `Validator` configured from a Jakarta Validation provider:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import jakarta.validation.Validation;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;

class ExportInputValidationTest {
    private final Validator validator =
        Validation.buildDefaultValidatorFactory()
            .getValidator();

    @Test
    void acceptsValidInput() {
        var input = new ExportInput(
            "rpt_84ae", "pdf", false, 100
        );
        assertTrue(validator.validate(input).isEmpty());
    }

    @Test
    void rejectsUnsupportedFormat() {
        var input = new ExportInput(
            "rpt_84ae", "exe", false, 100
        );
        assertFalse(validator.validate(input).isEmpty());
    }

    @Test
    void rejectsBoundaryOutsideRange() {
        var input = new ExportInput(
            "rpt_84ae", "pdf", false, 10001
        );
        assertFalse(validator.validate(input).isEmpty());
    }

    @Test
    void rejectsMissingBoolean() {
        var input = new ExportInput(
            "rpt_84ae", "pdf", null, 100
        );
        assertFalse(validator.validate(input).isEmpty());
    }
}
~~~

### 18.1. Annotations have no effect if the validator is not invoked

A record instantiated via a constructor or Jackson does not automatically invoke Bean Validation unless the framework/handler calls `Validator.validate` or has appropriate integration configured. Write tests at the adapter/controller layer to prove validation actually runs.

### 18.2. Deserialization is a separate boundary

Decisions to reject unknown JSON keys, duplicate properties, polymorphic type metadata, and null/missing defaults must be tested in Jackson/`ObjectMapper` configuration. Bean Validation runs **after deserialization** and cannot fix all parser risks.

### 18.3. Closed-resource cleanup in tests

The example creates `ValidatorFactory` directly for brevity. In a real suite, manage the factory's lifecycle/closing via the test framework or DI container to avoid creating a new factory per test and wasting resources.


## 19. Parser tests differ from pure validation tests

A pure validator might only accept a Python `dict` or TypeScript `object`. Real-world data arrives as **bytes**:

~~~text
HTTP bytes
  -> HTTP body reader
  -> Content-Type / charset
  -> JSON parser
  -> runtime object
  -> schema validator
  -> typed DTO
~~~

If bytes are decoded incorrectly or two parsers interpret them differently, unit tests calling only `parse_export_request({ ... })` will miss the issue.

### 19.1. Test each layer separately

| Layer | Input | Tests |
| --- | --- | --- |
| Pure validator | Runtime object | Types, range, enum, unknown keys |
| JSON decoder wrapper | Raw JSON bytes | Malformed JSON, duplicate keys, encoding |
| HTTP adapter | Headers + body stream | Content-Type, byte limits, authentication order |
| End-to-end | Real HTTP request | Handler actually uses DTO, not raw body |

### 19.2. Duplicate JSON keys

~~~json
{
  "format": "pdf",
  "format": "csv"
}
~~~

Many parsers typically keep the last value, but that is **not a consistent contract across all environments**. If an API requires a single unambiguous interpretation, consider rejecting duplicate object members at the parser/adapter layer.

Pure schema unit tests **cannot detect duplicate keys** once the JSON parser has discarded the information. Test with **raw bytes**, not just object fixtures.

### 19.3. JSON null and parser options

A parser might:

- Map JSON `null` to `None`/`null`/`nil`.
- Allow case-insensitive key matching.
- Apply defaults/coercion for missing fields.
- Accept non-standard values like `NaN` in certain configurations.
- Use polymorphic deserialization with type metadata.

Unit tests must be placed where **that behavior originates**. Do not attribute a false sense of security to a pure validator.

### 19.4. Content-Type and body size are adapter obligations

Schema unit tests do not need to simulate an infinite HTTP stream. HTTP integration tests must prove requests exceeding the byte budget are rejected before parsing/allocating excessive memory, with a response matching the API contract.

## 20. Canonicalization: test both raw input and canonical output

**Canonicalization** is transforming a representation according to policy so that semantically identical values share a single canonical form. Some fields require Unicode NFC, lowercase product codes, or URL normalization; other fields **must not be altered**.

### 20.1. Choose field semantics before normalizing

| Field | Illustrative policy | Unit tests |
| --- | --- | --- |
| Report ID | ASCII opaque, exact | Reject Unicode lookalikes, do not lowercase |
| Display title | Preserve Unicode text | Preserve text, validate length |
| Currency code | Uppercase enum `VND`/`USD` | Reject lowercase or aliases if disallowed by contract |
| Email | Explicit policy with rationale | Test domain/local-part case & Unicode |
| URL | Parse then check scheme/host/path | Test canonical origin, percent encoding |
| Filename | Not used as storage path | Test normalization/traversal at adapter |
| Date/time | ISO-8601 + timezone policy | Test DST/offset and cross-field |

### 20.2. Idempotence of canonicalization

If `canonicalize(x)` is properly defined, one usually expects:

~~~text
canonicalize(canonicalize(x)) == canonicalize(x)
~~~

Unit tests can use property-based inputs to verify **idempotence** for normalized fields. However, do not assume every normalization API is idempotent if the actual contract differs; define this upfront.

### 20.3. Test for "validating one version, using another"

Anti-pattern:

~~~python
normalized = normalize_identifier(raw_id)
validate_identifier(normalized)
service.use(raw_id)  # Still using the old value.
~~~

Controller/service tests need to assert that the **exact normalized validated value** is forwarded. If a field is a security identity, lookup and authorization must share the same canonical representation to avoid checking one ID and operating on another.

### 20.4. Test double decoding

Suppose a URL path contains percent escapes. A proxy decodes once, and the app decodes a second time, changing separators/traversal semantics after validation. Test raw protocol/adapter boundaries with the necessary representations, and verify **a single decoding step with clear ownership**, rather than "decoding until no escapes remain."

## 21. Unicode and control characters

Input validation should not assume "ASCII-only = safest" for every field. A valid Vietnamese title can contain diacritics, emoji, or quotes. Conversely, an opaque token may specify an **ASCII grammar** to prevent ambiguity.

### 21.1. Categories to test

- Vietnamese diacritics and Unicode NFC/NFD.
- Emoji/multi-codepoint grapheme clusters.
- Zero-width joiners and combining marks.
- Unicode bidirectional controls if the application is concerned about spoofing.
- NUL, CR, LF, tab, and form feed.
- Unicode code points resembling ASCII.
- Invalid UTF-8/UTF-16 surrogate behavior in parsers.
- Very long strings measured by **bytes**, code points, and grapheme count.

### 21.2. What is "length"?

A framework's `length` might count UTF-16 code units (JavaScript), code points (Python strings), or bytes. If business rules cap at "200 visible user characters," define grapheme counting explicitly and test the specific library/runtime. For resource protection, still enforce **byte-size limits** at transport.

### 21.3. Do not turn Unicode tests into a SQL injection denylist

A title containing `O'Brien` or `</div>` can be valid business data. The validator may allow them; unit tests ensure the data is preserved intact, while **SQL/HTML sinks** must use context-appropriate binding/encoding. If a team strips those characters just to pass tests, that may violate the business contract.

## 22. Cross-field validation and conditional rules

Some inputs are only valid when fields combine properly.

For example:

~~~json
{
  "format": "csv",
  "include_archived": false,
  "max_rows": 100,
  "date_from": "2026-11-01",
  "date_to": "2026-11-30"
}
~~~

Rules might include:

- `date_from` and `date_to` must appear together.
- `date_from <= date_to` per calendar/timezone policy.
- `format="pdf"` may enforce `max_rows<=500` (if specified by business rules).
- `include_archived=true` requires authorization, not just a valid Boolean type.
- `max_rows` must not exceed the service plan quota.
- If `cursor` is present, `offset` must not appear simultaneously.

### 22.1. Test each boundary pair

If A requires B:

| A | B | Expectation |
| --- | --- | --- |
| Absent | Absent | Accept if optional |
| Present | Absent | Reject |
| Absent | Present | Reject |
| Present valid | Present valid | Accept |
| Present invalid | Present valid | Reject |
| Present valid | Present invalid | Reject |

Do not test only the happy path where "both fields are present," as bugs frequently hide in **missing/null combinations**.

### 22.2. Test rules by policy, not by `if` order

If a validator has multiple simultaneous errors, the API may return the first error or a list of errors per contract. Tests should not depend on internal traversal order unless that order is published; assert only the allowed set of field/reason codes.

### 22.3. Domain state checks require fakes or DB tests

If `report.status="archived"` affects permissions, extract a policy function taking typed `Actor` and `Report` and unit test the role/state matrix; additionally, integration test query scoping and race conditions. A schema unaware of DB state cannot enforce this rule.

## 23. Validation and authorization must be tested independently

**Right type** does not mean **authorized to execute**.

For example, `report_id="rpt_84ae"` matches the pattern, but may belong to tenant B. Input validation tests pass, yet the security goal fails if the service loads the report with an unscoped query.

### 23.1. Clear test assignment

- Schema unit: ID is simply a string matching the grammar.
- Authorization policy unit: whether actor role/tenant/action/resource is permitted.
- Repository integration: query includes appropriate `tenant_id`/owner predicates.
- HTTP integration: user in tenant A requesting tenant B's ID does not leak B's data.
- Side-effect integration: denied mutations do not write to DB/outbox.

### 23.2. Actor/tenant should not be in client DTOs

If the input contains `tenant_id` when disallowed by contract, schema unit tests must reject it. The business service derives the tenant from the **trusted identity context**, not the body. An actor with a valid `tenant_id` must still have verified membership/role per the authentication architecture.

### 23.3. Validation does not replace rate limiting

A schema-valid request can still be sent thousands of times. Rate/quota/abuse controls are tested at the API/job layer, not solely in field validators.

## 24. SQL injection: unit tests at the right boundary

A search text field may be valid even when containing quotes or semicolons. Validation **should not become a SQL keyword denylist** unless the business grammar genuinely requires restriction.

~~~python
# Example valid business value.
title = "O'Brien's monthly report"
~~~

To prevent SQL injection:

~~~python
cursor.execute(
    """
    UPDATE reports
    SET title = %s
    WHERE id = %s AND tenant_id = %s
    """,
    (title, report_id, actor.tenant_id),
)
~~~

### 24.1. What should validator unit tests check?

If `title` permits Unicode and quotes, test that the validator **preserves the title** and applies min/max length properly. Do not reject `'` solely because of SQL syntax.

If `sort_key` is a SQL structural enum, test that only keys like `created_desc` and `name_asc` are accepted; business code will map them to **trusted literal columns/directions**.

### 24.2. Parameterization tests at the repository layer

You can use a fake cursor to capture queries and parameters:

~~~python
class RecordingCursor:
    def __init__(self):
        self.calls = []

    def execute(self, statement, params):
        self.calls.append((statement, params))


def update_report_title(cursor, *, actor, report_id, title):
    cursor.execute(
        """
        UPDATE reports SET title = %s
        WHERE id = %s AND tenant_id = %s
        """,
        (title, report_id, actor.tenant_id),
    )
~~~

Test:

~~~python
from types import SimpleNamespace

def test_sql_uses_parameters_not_value_interpolation():
    cursor = RecordingCursor()
    actor = SimpleNamespace(tenant_id="tenant_a")
    title = "O'Brien; still just a title"

    update_report_title(
        cursor,
        actor=actor,
        report_id="rpt_84ae",
        title=title,
    )

    sql, params = cursor.calls[0]
    assert title not in sql
    assert params == (title, "rpt_84ae", "tenant_a")
    assert "tenant_id = %s" in sql
~~~

**Warning:** Fake-cursor tests check structure at the code level; they **do not guarantee the driver/DB executes safely** or enforces authZ/RLS. Database-backed integration tests on the real engine/version/role are still required.

### 24.3. Pitfall: testing validators "against injection" solely via SQL errors

If attacker input causes a query to return unauthorized data without throwing a SQL error, an error-response test still passes. Assert actual selected/affected rows and tenant isolation at the integration level.

## 25. NoSQL operator injection: test exact scalar types

A MongoDB-like query accepts:

~~~javascript
db.collection("users").findOne({
  username: request.username
});
~~~

If `request.username` is not type-checked, an object containing query operator structure can alter query semantics from what was intended.

### 25.1. Unit validation negative cases

~~~javascript
const candidates = [
  { $ne: null },
  { $gt: "" },
  ["alice"],
  null,
  123,
];

for (const candidate of candidates) {
  const result = UsernameSchema.safeParse(candidate);
  if (result.success) {
    throw new Error("Validator accepted non-string username");
  }
}
~~~

`UsernameSchema` is a hypothetical schema checking string/length/grammar, not defined in this snippet. The example illustrates **expected rejection**, not a complete test harness.

### 25.2. Repository queries must still be constructed by code

~~~javascript
const username = UsernameSchema.parse(rawUsername);

const user = await db.collection("users").findOne({
  username: { $eq: username },
  tenantId: trustedActor.tenantId,
});
~~~

`$eq` is a literal operator chosen by code; `username` is a scalar. However, the filter still needs tenant/role scoping and appropriate DB privileges.

### 25.3. Do not use a generic NoSQL object validator for arbitrary filters

If the product only searches by username, reject raw `filter` objects. If dynamic filtering is genuinely supported, build a typed DSL with allowlisted fields/operators and depth/cost caps; unit test the expression grammar as well, not just field types.

## 26. OS command and argument injection: enum tests must guard the interface

An API allowing export format selection must never pass a client-supplied string into shell syntax:

~~~python
# ANTI-PATTERN:
os.system("export-tool --format " + raw_format)
~~~

Alongside `format∈{"pdf","csv"}`, the execution adapter must **not use a shell** and must fix executable/argv:

~~~python
import subprocess

FLAGS = {
    "pdf": "--format=pdf",
    "csv": "--format=csv",
}

def run_export_tool(fmt: str, source_path: str):
    flag = FLAGS[fmt]  # fmt already validated at boundary.
    subprocess.run(
        ["/usr/local/bin/export-tool", flag, "--", source_path],
        shell=False,
        check=True,
        timeout=30,
    )
~~~

The executable and flags above are **illustrative**; the actual tool must support `--` and its option syntax must be verified against documentation.

### 26.1. Validator unit tests

- Accept `pdf` and `csv`.
- Reject `--help`, empty string, whitespace, unknown format.
- Reject object/array/number instead of string.
- If code takes a `source_path` input, do not accept arbitrary raw paths when business logic only needs an asset ID.
- Do not try to coerce `"--help"` into a valid format.

### 26.2. Adapter unit tests with mock subprocess

Test that the helper receives the exact **argv array**, `shell=False`, fixed executable, and timeout. A fake tool does not run a real process; separate integration tests can run in a sandbox with the real binary.

### 26.3. Validation does not prevent all argument injection

Even with `shell=False`, a program may interpret an argument starting with `-` as an option. Use fixed flag mappings, position-independent options, or `--` when supported by the tool; verify the binary's contract.

## 27. LDAP, XPath, and template contexts

### 27.1. LDAP filter

A username may contain `*`, `(`, `)`, or backslashes. If the username contract only permits ASCII letters/digits/underscore, validator unit tests reject characters outside the grammar. If business rules allow Unicode/special names, the application must still escape **LDAP filter values** according to the exact grammar, which differs from LDAP DN escaping.

### 27.2. XPath

If a field enters an XPath literal, variable binding or an appropriate literal serializer is needed; unit test that the literal serializer protects quotes. A unit validator should not strip all quotes from a user's name solely because the XPath parser uses quotes in its syntax.

### 27.3. Template injection

If an API accepts a `template_key` from a registry:

~~~text
template_key ∈ {"invoice_standard", "invoice_compact"}
~~~

Unit tests reject arbitrary template sources, paths, or class names. Domain code selects a **deployed fixed template**, passing user text as variables. Test the template/output layer separately to verify context-appropriate HTML autoescaping.

### 27.4. Valid input can still break a template sink

A display name containing `{{ ... }}` or `<...>` may be valid plain text. If code passes it as template **source** instead of a variable, template injection/XSS risks arise. Unit validation tests do not prove the template compiler is safe.

## 28. HTML, JavaScript, CSS, URL, and CSV: do not "fix" injection with a denylist

Example of a valid description:

~~~text
A < B, O'Brien, a:b, "quoted text"
~~~

It is not necessary to reject all `<`, `>`, `'`, colons, or quotes. The right approach is:

| Output sink | Defense at sink |
| --- | --- |
| HTML text | Template context encoding or DOM `textContent` |
| HTML attribute | Quoted attribute + context-appropriate encoding |
| JavaScript source | Do not generate dynamic source; use JSON/data binding |
| CSS identifier | `CSS.escape` for selector identifiers |
| CSS property | Typed allowlist, CSSOM property APIs |
| URL component | URLSearchParams/proper component percent encoding |
| Redirect URL | Scheme/origin/route allowlist |
| CSV/spreadsheet | Formula injection mitigation per consumer |
| Log | Structured serialization + length/redaction |
| PDF/HTML renderer | Content sanitization, resource/network policy |

### 28.1. Unit tests for output encoders differ from validation tests

A `validateTitle` unit test proves text stays within limits; an `escapeHtmlText` unit test proves proper escaping when used in HTML text. A browser integration test verifies the actual DOM, CSP, or sanitizer behavior. Do not lump everything into a generic "safeString."

### 28.2. CSV formula injection is not SQL injection

Input starting with `=`, `+`, `-`, or `@` may be interpreted by spreadsheet software as a formula, depending on the product/consumer. If the system exports CSV for spreadsheets, add dedicated tests for **cell serialization/formula mitigation**, not just a schema on text fields.

### 28.3. URL allowlisting is not just escaping

A properly encoded URL can still point to an unauthorized origin. Test URL policies for scheme, origin, credentials, redirects, and resource ownership per feature. For backend fetches, add SSRF/network egress tests at the adapter/integration level.


## 29. Prompt injection: testing tool action schemas

An LLM may propose an action after reading text from an email, document, or webpage:

~~~json
{
  "kind": "export_report",
  "arguments": {
    "report_id": "rpt_84ae",
    "format": "pdf",
    "max_rows": 100
  }
}
~~~

**Model output is not authorization to execute.** Unit validation tests must verify:

- `kind` belongs to a server-implemented registry.
- `arguments` has a dedicated schema for each `kind`.
- Unknown kind, fields, nested operator objects, and raw shell/SQL commands are rejected.
- ID/enum/range match the contract; empty objects or missing fields must fail.
- Passing validation **does not verify valid intent or actor permission**.
- Authorization, approval, and quotas belong to the downstream tool executor/policy layer.

An illustrative schema with Zod:

~~~typescript
import { z } from "zod";

const ToolActionSchema = z.discriminatedUnion("kind", [
  z.object({
    kind: z.literal("export_report"),
    arguments: z.object({
      report_id: z.string().regex(
        /^rpt_[A-Za-z0-9_-]{1,48}$/
      ),
      format: z.enum(["pdf", "csv"]),
      max_rows: z.number().int().min(1).max(10000),
    }).strict(),
  }).strict(),
]);

const invalidActions = [
  { kind: "delete_everything", arguments: {} },
  {
    kind: "export_report",
    arguments: {
      report_id: "rpt_84ae",
      format: "pdf",
      max_rows: 100,
      tenant_id: "other",
    },
  },
  {
    kind: "export_report",
    arguments: {
      report_id: { $ne: null },
      format: "pdf",
      max_rows: 100,
    },
  },
];

for (const action of invalidActions) {
  if (ToolActionSchema.safeParse(action).success) {
    throw new Error("Malformed action accepted");
  }
}
~~~

This snippet only validates data; it **does not invoke any tool**. The tool executor must verify actor/tenant/resource, never dynamically import an arbitrary class from `kind`, and never trust instructions injected from external prompt sources.

## 30. Validation before side effects: fakes and spies

A correct pure validator is useless if the controller creates a job/writes to the DB **before calling the validator**. Test the service layer with a fake side-effecting collaborator.

~~~python
class RecordingExportService:
    def __init__(self):
        self.calls = []

    def submit(self, request, actor):
        self.calls.append((request, actor))
        return {"job_id": "job_test_123"}


def handle_export(raw_body, actor, service):
    dto = parse_export_request(raw_body)
    return service.submit(dto, actor)
~~~

Unit tests:

~~~python
def test_invalid_request_does_not_call_service():
    service = RecordingExportService()
    actor = object()
    bad = {
        "report_id": "rpt_84ae",
        "format": "unknown",
        "max_rows": 100,
    }

    with pytest.raises(InvalidInput):
        handle_export(bad, actor, service)

    assert service.calls == []


def test_success_passes_validated_dto_not_raw_body():
    service = RecordingExportService()
    actor = object()
    raw = {
        "report_id": "rpt_84ae",
        "format": "pdf",
        "max_rows": 100,
    }

    result = handle_export(raw, actor, service)

    assert result == {"job_id": "job_test_123"}
    assert len(service.calls) == 1

    dto, actual_actor = service.calls[0]
    assert isinstance(dto, ExportRequest)
    assert dto.include_archived is False
    assert actual_actor is actor
    assert dto is not raw
~~~

### 30.1. Must test fail-closed fallbacks

If the validator throws, do not catch it and select `report_id="all"` or `include_archived=true` to proceed. Unit tests should assert both **zero calls** and **error classification**, not just that an exception occurred.

### 30.2. Spies do not replace database integration

A fake proves one code path does not call one dependency, yet another middleware/hook might still create side effects. Integration tests check DB rows, outbox, file artifacts, external HTTP, queue deliveries, and rollbacks.

### 30.3. Validation staging differs from business effects

Uploads may require a temporary/quarantine file to parse. The contract should distinguish **bounded staging with cleanup** from business publishing or importing. Test cleanup on error paths as well.

## 31. Unit testing public-safe validation errors

Raw validation exceptions may contain caller-sent input, PII, URL secrets, or text that causes XSS on the frontend. Create allowlisted **error codes** and field identifiers:

~~~python
class ValidationIssue(Exception):
    def __init__(self, field: str, reason: str):
        super().__init__("INVALID_REQUEST")
        self.field = field
        self.reason = reason

PUBLIC_FIELDS = frozenset({
    "report_id", "format", "include_archived", "max_rows",
})
PUBLIC_REASONS = frozenset({
    "REQUIRED", "WRONG_TYPE", "OUT_OF_RANGE",
    "UNSUPPORTED_VALUE", "INVALID_FORMAT",
})

def public_issue(issue: ValidationIssue):
    if issue.field not in PUBLIC_FIELDS:
        return {"code": "INVALID_REQUEST"}
    if issue.reason not in PUBLIC_REASONS:
        return {"code": "INVALID_REQUEST"}
    return {
        "code": "INVALID_REQUEST",
        "field": issue.field,
        "reason": issue.reason,
    }


def test_unknown_field_error_does_not_leak():
    issue = ValidationIssue(
        "TEST_INTERNAL_SECRET_FIELD",
        "TEST_INTERNAL_EXCEPTION",
    )
    result = public_issue(issue)
    assert result == {"code": "INVALID_REQUEST"}
    assert "TEST_INTERNAL_SECRET_FIELD" not in str(result)
~~~

- Tests should only use **synthetic sentinels**, never real secrets/PII in fixtures.
- Public `message` should come from a fixed mapping by error code, not raw `str(exc)`.
- API/GraphQL error response tests must also check HTTP status/content type/headers, `extensions`, encoding, and proxy/middleware errors—outside a pure validator's scope.
- Structured logging and correlation IDs must be tested separately, even when the public body is safe.

## 32. Mutation testing measures suite sensitivity

Mutation testing creates **deliberately faulty** variants of the validator to see whether the tests catch them:

1. Change `max_rows <= 10000` to `< 10000`.
2. Change `max_rows >= 1` to `>= 0`.
3. Remove exact type checks, letting `true` act as `1` in Python.
4. Accept any `format` outside the enum.
5. Replace `fullmatch` with `match`.
6. Remove unknown-field rejection.
7. Lowercase/trim `format` outside the contract.
8. Change optional default from false to true.
9. Remove nested field constraints.
10. Pass raw body instead of validated DTO.
11. Catch validation failure and apply a broad-privilege default.
12. Allow unknown LLM tool `kind` to run an arbitrary handler.

A surviving mutant indicates the test suite may be **missing a meaningful assertion**, not necessarily that the whole system is vulnerable. Prioritize security-relevant mutations and test against the contract, without coupling tests to every implementation line.

### 32.1. Weak tests can be "green" meaninglessly

~~~python
# Does not prove validation is correct.
def test_validator_exists():
    assert callable(parse_export_request)
~~~

It is far better to test min/max, types, DTO output, error codes, and no side effects—tests that fail when logic is relaxed.

### 32.2. Mutation testing does not replace code review

Vulnerabilities in query construction, storage roles, or race conditions may not be modeled by mutation tools. Threat modeling, sink-level tests, and integration testing remain necessary.

## 33. Test smells and false confidence

| Smell | Why it is dangerous | How to improve |
| --- | --- | --- |
| Testing only happy paths | Misses type/unknown/boundary errors | Table-driven negative matrix |
| Test reuses production regex to compute expected | Code and test can both be wrong | Contract-driven expected values |
| Asserting only `throws Exception` | Might fail due to a different missing field | Keep the rest valid, assert reason |
| Mocking the validator itself | Does not test target code | Use actual validator, fake side effects |
| Using real HTTP/database in every unit test | Slow, flaky suite | Separate unit/integration |
| Order/global-state dependent tests | Non-deterministic | Per-test fixtures/cleanup |
| Using real production secrets | Leaks into CI artifacts | Synthetic tokens |
| Rejecting only famous payloads | Encourages denylists | Equivalence partitions/allowlists |
| Asserting only 422 response | DB may already be written | Verify side effects |
| Validating then still using raw body | Unknown fields still pass through | Test exact passed DTO |
| Auto-accepting snapshots | May legitimize leaks | Review schema/field diffs |
| Unbounded input fuzzing | Hangs CI | Bounded generation/budgets |

### 33.1. Keep unit tests deterministic

A unit validator should not depend on local clock, timezone, host filesystem, or environment secrets unless the dependency is explicitly injected. For time-based rules, inject a clock and write boundary tests for exact cut-offs.

### 33.2. Do not substitute tests for a threat model

A field written to SQL, shell, template, CSV, or prompt requires security tests **at that sink**. A pure validator cannot guarantee every downstream parser will interpret the data as intended.

## 34. Unit fuzzing, resource bounds, and ReDoS

Validators are also code running on untrusted input. Complex regex backtracking, deep recursion, or CPU-heavy Unicode normalization can cause **denial-of-service**.

### 34.1. Risky regexes

~~~javascript
// Anti-pattern example of a regex structure with nested repetition.
const matches = /^(a+)+$/.test(rawValue);
~~~

With certain engines and strings, patterns like this can cause catastrophic backtracking. Prefer **length bounds before regex**, simple patterns, or an appropriate parser/engine. Test `max-1`, `max`, `max+1`; do not throw huge inputs into shared CI "to see if it hangs."

### 34.2. Nested data and parser budgets

An array with many type-valid items can still exhaust CPU/memory quotas. Test max collection size, nesting depth, total string bytes, file expansion limits, and deadlines at the parser/adapter. Pure schema unit tests do not replace pre-parse resource protections.

### 34.3. Performance tests require a sandbox

If you need to benchmark a regex, set hard timeouts, memory caps, a dedicated runner, and controlled fixtures. A single `Date.now()` measurement on noisy CI does not prove a validator is ReDoS-resistant.

## 35. Case study: multi-tenant report generation

A learning platform has a report export endpoint. Initial design:

~~~javascript
// ANTI-PATTERN: raw body is written and queued immediately.
async function requestExport(req, res) {
  const job = await db.exportJobs.create({
    data: {
      ...req.body,
      tenantId: req.body.tenant_id,
    },
  });
  await queue.publish({
    kind: req.body.kind,
    payload: req.body,
  });
  res.json(job);
}
~~~

### 35.1. Risks

- Unknown fields can alter `tenantId`, `requestedBy`, or the handler.
- `include_archived="false"` can suffer truthy coercion.
- `max_rows=0` can be treated as unlimited.
- Nested filter objects can become NoSQL operators.
- Tenant A can discover tenant B's report ID.
- Queue event carries raw `kind`, allowing the consumer to dispatch the wrong handler.
- Validation failing after DB write does not roll back side effects.
- Error pages may echo raw query/stack/input.

### 35.2. Design and test layers

~~~mermaid
flowchart TD
    A["Bounded HTTP/JSON"] --> B["Strict ExportRequest"]
    B --> C["Validated DTO"]
    C --> D["Actor, tenant, role"]
    D --> E["Domain policy + quota"]
    E --> F["Transaction: job + outbox"]
    F --> G["Worker validates kind/version"]
    G --> H["Fixed handler + artifact ID"]
    I["Unit tests"] -. "Types, enum, unknown fields, boundaries" .-> B
    J["Spy tests"] -. "No calls on invalid" .-> E
    K["Integration tests"] -. "Tenant isolation, writes, retries" .-> F
~~~

| Scenario | Unit schema expected | Other test expected |
| --- | --- | --- |
| `format="pdf"` | Accept | Submitted if authorized |
| `format="exe"` | Reject | No job created |
| `include_archived="false"` | Reject | No service calls |
| `include_archived=true` | Accept shape | Authorization decides |
| `max_rows=1`/`10000` | Accept | Quota/domain policy follows |
| `max_rows=0`/`10001` | Reject | No side effects |
| `max_rows=true` | Reject | No side effects |
| `report_id` missing/too long | Reject | No side effects |
| Unknown `tenant_id`/`kind` | Reject | No raw payload forwarding |
| Valid ID of another tenant | Accept schema | AuthZ denies and does not leak |
| Worker unknown event version | Consumer rejects | DLQ/quarantine, no handler |

### 35.3. Acceptance criteria

A mutation that drops range checks or lets an unknown `tenant_id` pass must cause unit tests to fail. A controller using raw `req.body` after parsing must cause spy tests to fail. A repository dropping the tenant predicate must cause **database integration tests** to fail. Each layer is responsible for catching defects at its exact boundary.


## 36. Consolidated test matrix by boundary

To avoid mistaking a unit test for full-system verification, divide assertions by where they are executed.

| Scenario | Unit validation | Follow-up test |
| --- | --- | --- |
| `format="pdf"` | Accept valid DTO | Service permission, export result |
| `format="exe"` | Reject | No process/job created |
| `include_archived="false"` | Reject wrong type | Does not open archived scope |
| Optional Boolean absent | Default false | DTO used consistently |
| `max_rows=0`/`10001` | Reject | No unlimited DB query |
| `max_rows=true` | Reject strict int | No type confusion |
| Unknown `tenant_id`/`is_admin` | Reject | Does not copy client field to DB |
| Nested NoSQL operator | Reject when scalar-only | Query builder keeps operator fixed |
| Duplicate JSON keys | Outside pure object scope | Raw parser policy |
| Malformed JSON | Outside pure validator | HTTP adapter rejects |
| Title `O'Brien` | Accept if contract allows | SQL parameter binding |
| Title with markup | Accept if contract allows | HTML text encoding |
| Valid ID from tenant B | Accept schema | Authorization denies |
| Viewer role user | Accept schema | No export job |
| Unknown queue/LLM action | Reject enum/discriminator | No handler dispatch |
| Unauthorized path/URL | Validate typed input | File/SSRF policy |
| Concurrent state change | Accept schema | DB guarded write/version |
| Internal exception | Controlled failure | Safe public error and cleanup |

### 36.1. Unit vs. integration

Pure schema tests verify structure, types, ranges, and DTOs. Service unit tests with spies verify validation runs before calls. Repository integration tests verify SQL parameters and tenant scoping. HTTP tests prove controllers actually use the validated DTO. Browser/output tests verify data is not interpreted as HTML/CSS/URL syntax.

### 36.2. Both positive and negative assertions are needed

A negative test should use a fixture that is **completely valid except for the field under test**, then assert the exact error. At the adapter/service level, also assert **no side effects**. Merely "an exception occurred" does not prove the validator rejected for the right reason.

## 37. Suite organization and CI/CD

Suggested layout:

~~~text
tests/
  unit/
    test_export_validation.py
    test_export_policy.py
    test_export_service_no_calls.py
  property/
    test_input_invariants.py
  integration/
    test_http_validation.py
    test_database_tenant_scope.py
    test_queue_contract.py
  security/
    test_output_encoding.py
    test_resource_limits.py
~~~

The **pull request suite** runs fast unit/table-driven and bounded property tests. The **pre-release suite** runs DB/HTTP/queue/browser integration under production-like config. The **scheduled suite** runs fuzz, mutation, and performance tests with timeouts inside a sandbox.

### 37.1. Coverage does not equal quality

100% line coverage could be testing only the happy path. Security reviews require boundary partitions, unknown fields, parser mismatches, no-side-effects, surviving mutants, and downstream integration. Do not blindly update snapshots/expected values just to turn tests green when a new schema widens permissions.

### 37.2. Regression after dependency updates

Upgrading a schema validator, JSON parser, web framework, ORM, or TypeScript compiler can change defaults or coercion behavior. Pin versions, update contract tests, and verify middleware/consumers actually invoke the intended validator.

### 37.3. Safety of test data

Do not put production tokens, PII, or raw customer payloads into CI. Use fake identities, test tenant IDs, and synthetic sentinel strings; restrict access to CI artifacts, logs, snapshots, and retention periods.

## 38. Common misconceptions

**"Rejecting one SQL injection payload means it's safe."** No. You need allowlists/contracts, not a denylist of a few keywords.

**"All special characters in a title must be stripped."** No. Valid text still needs SQL binding and contextual output encoding.

**"An ID matching the regex means the actor is authorized to access it."** False. Validation differs from authorization.

**"TypeScript interfaces validate JSON at runtime."** False. Only runtime schemas/parsers do that.

**"The Boolean string 'false' equals false."** False under strict contracts; coercion may yield true.

**"Unknown fields cannot cause bugs."** False when raw objects are spread into ORMs/commands.

**"Every JSON parser handles duplicate keys identically."** Never assume; test at the raw parser layer.

**"Testing that the validator throws is enough."** No. It might throw due to another missing field; use a valid baseline fixture and exact error codes.

**"Property-based testing replaces boundary tests."** No. They complement each other, and counterexamples should be saved as deterministic regressions.

**"Mocking everything makes a good unit test."** Not when the validator under test itself is mocked.

**"100% coverage proves there is no injection."** No. Sink behavior still requires repository/browser/integration tests.

**"Passing a fake-cursor test proves the database is safe."** No. DB drivers, roles, RLS, and concurrency still require real testing.

**"422 proves there were no side effects."** No. The handler might have written before rejecting.

**"Schema validators solve prompt injection."** No. Model outputs still require authorization, intent policies, approvals, and bounded tool execution.

**"A signed webhook guarantees the payload is business-valid."** No. You still need schemas, internal mappings, state checks, and idempotency.

**"The bigger the fuzzing, the more secure."** No. Unit fuzzing needs bounds, resource budgets, and a sandbox.

**"Updating test expectations after a refactor is enough."** No. Changing expectations must be reviewed like an API/security contract change.

## 39. Code review checklist — Unit validation test

1. Does each operation have an explicit input contract and dedicated test cases?
2. Is the actual validator invoked rather than mocked?
3. Are there happy path, min/max, and off-by-one tests?
4. Are there wrong-type tests for string/number/Boolean/object/array?
5. Are `True` vs. int and NaN/Infinity tested where applicable to the runtime?
6. Are missing/null/empty/false/zero semantics covered?
7. Are exact enum casing and whitespace tested?
8. Are ID/pattern fullmatch and length bounds tested?
9. Are unknown top-level and nested fields rejected?
10. Are client-provided `tenant_id`/`is_admin` fields rejected?
11. Are array size/nesting/depth budgets tested?
12. Are canonicalization and Unicode tested per contract?
13. Are double decoding and parser disagreements checked?
14. Are duplicate JSON keys tested in the raw decoder?
15. Are malformed JSON, Content-Type, and body bounds tested at the adapter?
16. Are cross-field required-if/mutual-exclusion rules tested?
17. Are tests checking that the exact normalized DTO is passed to the service?
18. Are there no-side-effect spy tests for invalid input?
19. Is fail-closed behavior tested when the validator throws an unknown exception?
20. Are validation error codes stable and public-safe?
21. Are there separate actor/tenant authorization tests?
22. Are there repository SQL parameterization tests?
23. Are NoSQL operator objects rejected and query operators fixed?
24. Are OS argv/flag/path validation tests present?
25. Are template source/LDAP/XPath boundary tests present?
26. Are HTML/CSS/URL/CSV sink tests written separately?
27. Are GraphQL, queue, webhook, and LLM tool argument schemas tested?
28. Are race/version/transaction integration tests present?
29. Are regression tests run after schema/framework upgrades?
30. Are there property-based invariants with bounded generators?
31. Is mutation testing applied to min/max/default/unknown fields?
32. Are fixtures deterministic and tests isolated from one another?
33. Are DB/outbox/file/queue states verified after rejection?
34. Are resource limits/ReDoS tested in a controlled environment?
35. Are unit vs. integration responsibilities clearly separated?
36. Are contract changes reviewed instead of auto-updating expectations?
37. Are fixtures synthetic, free of real tokens/PII?
38. Does CI gate on security-sensitive negative tests?
39. Do tests verify valid input preserves data semantics?
40. Are authorization and output encoding tested even when validation passes?

## 40. Practice exercises

### Exercise 1 — Boundary values

An API accepts `limit` as an integer 1–500. Write a table of 12 cases covering min/max/off-by-one, float, string, Boolean, and null/missing; explain the expected outcomes.

### Exercise 2 — Exact enum

`format` only allows `pdf` and `csv`. Write table-driven tests rejecting `"PDF"`, `" pdf "`, objects, arrays, and unknown formats; do not use a denylist.

### Exercise 3 — Type confusion

Python code uses `isinstance(value, int)`. Demonstrate that `True` slips through, fix with a strict type check, and write a regression test.

### Exercise 4 — Missing vs. null

`include_archived` is optional with default false. Test missing/false/true/null/string `"false"`, and specify when assigning the default is valid.

### Exercise 5 — Mass assignment

A client sends extra `tenant_id` and `is_admin`. Build a strict schema and a spy asserting the service only receives the validated DTO and trusted actor.

### Exercise 6 — Parser disagreement

Raw JSON contains two different `format` keys. Write a parser-level test; explain why pure dict/object unit tests are insufficient.

### Exercise 7 — Canonicalization

A gateway lowercases resource IDs while DB lookups are case-sensitive. Design a canonical identity contract, unit tests, and authorization integration.

### Exercise 8 — SQL and free text

A title contains `O'Brien` or markup. Test that the validator preserves valid text, the SQL query uses parameter binding, and HTML uses text binding.

### Exercise 9 — NoSQL operators

Username is only a scalar string, yet the caller sends `{"$ne":null}`. Write a negative test and a query builder using code-selected operators.

### Exercise 10 — OS commands

Test the export format enum, a fake subprocess asserting `shell=False`/argv/timeouts, and path authorization.

### Exercise 11 — Prompt tool calls

An LLM returns a schema-valid JSON action targeting another tenant's report. Distinguish schema unit pass from domain authorization fail.

### Exercise 12 — No side effects

A controller creates a job before validation and then returns 422. Use a spy to catch the bug and an integration test to check DB/outbox state before/after.

### Exercise 13 — Property-based

Use Hypothesis or fast-check to generate Unicode, wrong types, and boundary values, define accepted/rejected invariants, and save counterexamples.

### Exercise 14 — Mutation testing

Create mutations: remove max guard, change optional false to true, remove unknown-field rejection, pass raw body. Which tests must fail?

### Exercise 15 — Test pyramid

An export command is invoked from HTTP, queue, and GraphQL. Assign validator unit, domain policy, repository integration, transport contract, and browser output tests.

## 41. Summary

**Unit validation tests** are the fast verification layer for **data contracts at trust boundaries**. A quality suite does not merely test a few injection payloads; it relies on **equivalence partitions, boundary value analysis, table-driven tests, property-based tests, and mutation testing**. It verifies strict types, enums/ranges, required/optional fields, null/missing, nested schemas, unknown fields, canonicalization, and resource bounds.

**When input is invalid, it must fail closed and never invoke privileged business operations.** When input is valid, the result must be a **validated DTO** forwarded properly, not the raw payload. However, a valid shape **is not authorization**; SQL binding, OS argv, template isolation, output encoding, tenant scoping, transactions, and prompt/tool policies must still be verified at their respective sinks.

Within the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, unit validation tests are the **foundation** of multi-layered injection defense, not a replacement for integration/DB/browser/queue tests. Use synthetic fixtures, run regressions in CI, and review contract changes. Core principle: **untrusted data must be verified before business logic, and must never become executable syntax or expand privileges at any downstream sink**.

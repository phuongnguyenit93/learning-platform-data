# Input, Output, and Data Validation at Program Boundaries

A program can execute every calculation flawlessly and still produce wrong results, corrupt data, or introduce security vulnerabilities if it **misunderstands its inputs**. For instance, an online learning service receives JSON containing a lesson ID and an answer. If the sender provides an empty lesson ID, an overly long string, malformed JSON, or sneaks in an extra `learner_id` field, what should the system do? Similarly, when returning results, how do you ensure external callers understand the status, do not receive sensitive fields, and suffer no encoding bugs?

The focus of this lesson is the **program boundary**: where data crosses from the external environment into trusted system logic, or leaves the system toward files, screens, networks, databases, or other programs. At those boundaries, you must **define contracts, validate data, perform controlled conversions, and emit properly formatted outputs**.

This lesson belongs to the **Programming Foundations** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module. Its techniques connect information representation, conditional logic, algorithms, data types, and complexity to practical operating-system, networking, and database scenarios.

## Learning Objectives

After studying this lesson, you will be able to:

1. Identify **inputs, outputs**, and **trust boundaries** of functions, CLI programs, files, APIs, and services.
2. Distinguish reading bytes, decoding characters, parsing syntax, checking types, enforcing business rules, and authorizing access.
3. Design explicit **input/output contracts**: required fields, types, value ranges, size limits, and error states.
4. Explain why **syntactically valid JSON does not mean valid data**, and why valid data does not mean the user has permission to act.
5. Handle missing fields, `null`, empty strings, invalid numbers, Unicode characters, timestamps, and oversized payloads.
6. Write Python code using the standard library to receive and validate a submission request before passing it to application logic.
7. Return structured responses, avoid data leaks, and distinguish client errors from server errors.
8. Test edge cases and connect data validation to SQL safety, HTML safety, file safety, networking, and performance.

## 1. Input and Output: More Than `input()` and `print()`

**Input** is the information a program uses to guide computation or state changes. **Output** is the information or effect a program produces for external observers.

| Boundary | Input examples | Output examples |
| --- | --- | --- |
| Function | Parameters `calculate_total(items)` | Return value or exception |
| Command-line interface (CLI) | Flags `--limit 50`, stdin | stdout, stderr, exit code |
| File | CSV rows, JSON bytes, images | Report files, log records |
| HTTP API | Path, headers, query, JSON body | Status code, headers, response body |
| Database | Result rows, query error messages | INSERT/UPDATE, transactions, new rows |
| Event queue | Message with metadata | Emitted events, processing ack |
| Operating system | Environment variables, clock, permissions | Created files, child processes, error codes |

Do not equate output with **text printed to the screen**. An API can emit JSON data and status codes; a function can return objects; a process can mutate persisted storage without printing anything.

### 1.1. A Function Also Has Input and Output Contracts

~~~python
def percentage(correct: int, total: int) -> float:
    if type(correct) is not int or type(total) is not int:
        raise TypeError("correct and total must be integers")
    if total <= 0:
        raise ValueError("total must be greater than 0")
    if not 0 <= correct <= total:
        raise ValueError("correct must lie in [0, total]")
    return 100.0 * correct / total


assert percentage(8, 10) == 80.0
~~~

The function's contract states **preconditions** (`total > 0`, `0 <= correct <= total`) and **postconditions** (returns a percentage from 0 to 100). Type checking uses `type(x) is int` so it does not accidentally accept `True` or `False` as integers, since `bool` is a subclass of `int` in Python.

If a function is called only internally and types are already guaranteed by outer layers, **contracts and tests** can replace repeating every parsing step inside every function. At external boundaries, however, never rely on Python type annotations to validate incoming values automatically.

## 2. Program Boundaries and Trust Boundaries

A **trust boundary** is where data crosses from a domain with different assurance assumptions into a domain that uses the data to make decisions.

Example:

~~~mermaid
flowchart LR
    A["Browser / mobile app"] --> B["HTTP: bytes, headers"]
    B --> C["Decode, parse, validate"]
    C --> D["Authenticate and authorize"]
    D --> E["Submission logic"]
    E --> F["Data store"]
    E --> G["Encode JSON response"]
    G --> A
~~~

At a network boundary, clients can send:

- Syntactically malformed or mistyped JSON.
- Strings exceeding limits or containing control characters.
- Someone **else's** identifier.
- Records re-submitted multiple times.
- Values crafted to exploit parser bugs or query-injection flaws.

**Principle:** never assume external data is valid merely because it is "normally sent by the official app." APIs can be called by modified browsers, outdated clients, buggy services, or custom scripts.

### 2.1. Is Database Data Always Trustworthy?

Not completely. A DB row might come from an older software version, an import script, admin edits, or sync bugs. Reading that row into a newer program also crosses a **representation and data-contract boundary**.

You can rely on strong constraints enforced by the DB (such as primary keys, `NOT NULL`, `CHECK`), yet still verify business conditions the DB cannot enforce or does not currently check.

## 3. A Running Example: Answer-Submission API

A learning platform exposes an API accepting text answers. The client sends:

~~~json
{
  "lesson_id": "logic-and-reasoning-007",
  "answer": "I will check the assumptions before concluding.",
  "attempt_key": "client-req-001"
}
~~~

In this example, the contract specifies:

| Field | Required? | Type | Constraints |
| --- | :---: | --- | --- |
| `lesson_id` | Yes | String | Lowercase a–z, digits, hyphens; non-empty |
| `answer` | Yes | Unicode string | Non-whitespace content, max 2,000 Unicode code points; no NUL |
| `attempt_key` | No | String | If present: 8–64 ASCII alphanumeric, `_`, `-` |

In addition:

- The body must be **a JSON object**, not an array or bare string.
- HTTP Content-Type is `application/json` with **UTF-8** encoding per contract.
- Maximum payload is **8 KiB = 8,192 bytes** in this example.
- Undeclared fields are **rejected**; this is a strict choice in the illustrative API.
- `learner_id` comes from **the server's authenticated context**, not from client payload, preventing identity spoofing.
- `created_at` and `submission_id` are generated server-side.
- `attempt_key` is only a client-supplied key supporting duplicate-submission protection; **syntactic validation alone does not create an idempotency guarantee**.

A success response **after persisting the record** might look like:

~~~json
{
  "status": "accepted",
  "submission_id": "sub-001",
  "received_at": "2026-11-29T08:30:00Z"
}
~~~

The response does not need to echo back the full answer or learner identity. If the system failed to save the record, **never return `accepted` as if saving succeeded**.

### 3.1. Why Specify Before Writing a Parser?

Without a clear contract, questions like these cause bugs:

- Is `answer: null` valid?
- Does `"   "` count as an answer?
- Is `lesson_id` case-sensitive?
- Is the 2,000 limit measured in **UTF-8 bytes** or **characters/code points**?
- Should unknown fields be accepted for forward compatibility?
- When the client resends the same `attempt_key`, should a new record be created?

Each question is a **design decision**, with no universal answer. In this lesson, we state the rules first and then enforce checks consistently.

## 4. Processing Pipeline from Bytes to Validated Objects

Receiving JSON over a network is more than calling `json.loads`. A complete pipeline typically includes:

~~~mermaid
flowchart TD
    A["External bytes + metadata"] --> B{"Byte limit, content type"}
    B -- "Invalid" --> X["Error with explicit code"]
    B -- "Valid" --> C["Decode UTF-8"]
    C --> D["Parse JSON syntax"]
    D --> E["Validate types and schema"]
    E --> F["Validate value domains"]
    F --> G["Authenticate identity & authorize"]
    G --> H["Construct valid internal object"]
    H --> I["Business logic / persist data"]
    I --> J["Build response per contract"]
    J --> K["Serialize + encode bytes"]
~~~

Exact order may vary: for example, a server may check authentication **before** reading the entire body to save resources. The diagram illustrates **categories of responsibility**; these steps are not interchangeable.

### 4.1. Bytes, Characters, and Data Values Differ

~~~python
text = "Học"
encoded = text.encode("utf-8")
decoded = encoded.decode("utf-8")

assert decoded == text
assert isinstance(encoded, bytes)
assert len(encoded) != len(text)
~~~

In Python, `len(text)` counts **Unicode code points**, whereas `len(encoded)` counts **UTF-8 bytes**. Many accented characters require multiple bytes.

If limiting payload for bandwidth or RAM, limit **bytes**. If limiting answer length by content rules, use **code points** or **grapheme clusters**, and document which limit applies.

### 4.2. Successful Parsing Is Not Enough

Both JSON payloads below are **syntactically valid**:

~~~json
{"lesson_id": "logic-and-reasoning-007", "answer": "A valid answer"}
~~~

~~~json
{"lesson_id": 27, "answer": null}
~~~

The first matches the required structure; the second **fails type constraints**. A syntax parser does not inherently know lesson-ID rules or whether answers may be null.

## 5. Layers of Data Checking to Distinguish

A request passes through multiple checking layers:

| Layer | Question | Rejection examples |
| --- | --- | --- |
| **Transport** | Are content type, byte limit, and encoding valid? | Body over 8 KiB, invalid UTF-8 |
| **Syntax** | Can the format be parsed? | JSON missing brace |
| **Structure/schema** | Are required fields, types, and shape right? | `answer` is an array |
| **Domain/range** | Are values in the accepted domain? | `lesson_id` contains spaces |
| **Cross-field semantics** | Are fields mutually consistent? | End date before start date |
| **Authentication** | Who is calling? | No valid login session |
| **Authorization** | Is that caller allowed to do this? | Valid login, but no access to this lesson |
| **Business state** | Does current state allow this? | Lesson closed for submissions |

**Validation** does not replace **authentication** and **authorization**. A lesson ID can match format rules yet not exist; it may exist yet the learner lacks access.

### 5.1. "Valid Data" Means Different Things at Different Layers

Take `lesson_id = "logic-and-reasoning-007"`:

1. Correct **string** type.
2. Matches identifier pattern.
3. Exists in the lesson catalog.
4. Accessible to the authenticated learner.
5. Lesson is open for submissions.

A regex only verifies **step 2**. The remaining steps require business data and system decisions.

### 5.2. Where Checks Belong

- **Ingress boundary**: decode, validate structure, sizes, and basic value ranges.
- **Business layer**: permissions, state, multi-entity rules.
- **Storage layer**: non-null constraints, unique keys, foreign keys, transactions.
- **Egress boundary**: emit only permitted fields, in the right types and formats.

Layers may enforce some **overlapping invariants** for different reasons. For instance, an API validates username format while the DB enforces a unique constraint against concurrent races.

## 6. Missing Fields, `null`, Empty, and Wrong Type

Consider four requests:

~~~json
{"lesson_id": "logic-and-reasoning-007"}
~~~

~~~json
{"lesson_id": "logic-and-reasoning-007", "answer": null}
~~~

~~~json
{"lesson_id": "logic-and-reasoning-007", "answer": ""}
~~~

~~~json
{"lesson_id": "logic-and-reasoning-007", "answer": "  "}
~~~

They are **not the same**:

- **Missing field**: producer omitted `answer`.
- **`null`**: field is present with JSON null value.
- **Empty string**: string type with zero code points.
- **Whitespace only**: has characters, yet no real content if answers require text.

Under the example contract, **all four are rejected**, though error codes can differ by API policy. Distinguishing them helps clients fix the exact problem.

### 6.1. Why Should You Avoid Writing Only `if not value`?

~~~python
value = 0
assert not value  # True, yet 0 can be a valid value.

value = False
assert not value  # True, yet False can be a valid Boolean.
~~~

For a score field in 0..100, `0` is valid. Checking `if not score` conflates **score 0** with **missing data**.

When 0 or False are valid values, explicitly check **presence** and **type**:

~~~python
payload = {"score": 0}

if "score" not in payload:
    raise ValueError("Missing score")

score = payload["score"]
if type(score) is not int or not 0 <= score <= 100:
    raise ValueError("score must be an integer in [0, 100]")
~~~

## 7. String Validation: Length, Characters, Unicode, and Normalization

Strings are common inputs yet trickier than they look.

### 7.1. Identifiers and Free-Form Content Need Different Rules

**Identifiers** like `lesson_id` can use strict patterns:

~~~python
import re

LESSON_ID_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

assert LESSON_ID_RE.fullmatch("logic-and-reasoning-007")
assert not LESSON_ID_RE.fullmatch("../secret")
assert not LESSON_ID_RE.fullmatch("A B")
~~~

For **answer text**, do not restrict to "letters and digits only": learners may need punctuation, diacritics, newlines, formulas, or source code. Instead check:

- String type.
- Not whitespace-only if content is required.
- Length limits per published policy.
- No dangerous control characters for storage/transport, such as NUL.
- Valid Unicode encoding at byte output.

### 7.2. Using `strip()` to Check Does Not Mean Mutating Data

~~~python
answer = "   def f():\n       return 1\n"
if not answer.strip():
    raise ValueError("Answer must not be whitespace-only")

# Preserve answer as-is; do not strip code indentation automatically.
~~~

`strip()` is handy to **test** whether a string is non-empty after trimming whitespace. Yet automatically replacing `answer` with `answer.strip()` can alter source code, formatting, or signatures. Normalization rules must match the data kind.

### 7.3. Unicode Normalization Can Matter

Two visually identical strings with diacritics can use different code-point sequences (precomposed vs. combining characters). If strings serve as **keys**, establish a consistent Unicode normalization policy such as NFC.

However, **do not normalize every text automatically**. For data requiring exact byte preservation or digital signatures, changing encoding/normalization corrupts the original payload.

**Practical rule:** normalize **intentionally**, apply it before checks that depend on it, document effects on uniqueness, and avoid conflicting normalizations across layers.

## 8. Numeric Validation: Booleans, Big Integers, Floats, and Units

### 8.1. The `bool` Pitfall in Python

~~~python
isinstance(True, int)  # True
type(True) is int      # False
~~~

When a JSON field must be an **integer**, check `type(x) is int` if you do not want to accept `True` or `False`. JSON `true` decodes via `json.loads` into `True`.

### 8.2. `NaN`, Infinity, and JSON

Standard JSON **does not allow** `NaN`, `Infinity`, or `-Infinity`. Some parsers have extensions allowing them; Python's `json.loads` accepts those constants by default. For strict protocols, configure the parser to **reject** them.

Even syntactically valid JSON with huge exponents like `1e999` can decode into floating-point infinity in some implementations; when accepting floats, check `math.isfinite`, value range, and precision.

### 8.3. Money Should Not Arbitrarily Use Floats

~~~python
from decimal import Decimal

unit_price = Decimal("19.90")
quantity = 3
total = unit_price * quantity
assert total == Decimal("59.70")
~~~

For currency, typically use **integers in the smallest currency unit** or `Decimal` with explicit rounding rules. Do not rely on `float` for exact monetary calculations. Contracts must also state units: is `amount_minor = 100` 100 VND, 100 cents, or another unit?

### 8.4. Overflow and Runtime Limits

Python allows arbitrary-precision integers limited by memory, yet many languages and DBMSs use fixed 32/64-bit integers. When data crosses service boundaries, specify the **shared valid domain** and reject/convert safely before overflow or precision loss occurs.

## 9. Dates, Times, Timezones, and Validity

A string like `2026-11-29T08:30:00Z` specifies UTC clearly. By contrast, `2026-11-29T08:30:00` lacks a timezone; two systems may interpret it as two different instants.

When receiving timestamps, specify:

1. Format: e.g., RFC 3339 with offset.
2. Unit if using epoch timestamps: **seconds** or **milliseconds**?
3. Which instant: created time, received time, start time, or completion time?
4. Are future or far-past timestamps allowed?
5. Must client timestamp spoofing be prevented?

In the submission API, `received_at` should be generated by the **server**. Never treat client-supplied timestamps as authoritative proof of submission deadlines.

~~~python
from datetime import datetime, timezone

received_at = datetime.now(timezone.utc)
as_text = received_at.isoformat().replace("+00:00", "Z")
~~~

This generates a UTC timestamp for the response. In real systems, server clocks can also drift; workflows demanding strict consistency need appropriate time policies and authoritative sources.

## 10. Input Errors Must Produce Actionable Responses

An API should not return "Something went wrong" for everything, nor leak internal details such as stack traces, passwords, SQL queries, or system file paths to clients.

### 10.1. Example JSON Error Contract

~~~json
{
  "error": {
    "code": "INVALID_ANSWER",
    "message": "answer must be a non-empty string of at most 2000 code points"
  }
}
~~~

**`code`** is a stable machine-readable code; **`message`** is a human-readable explanation for users or integrators. Keep messages specific enough to fix the error without exposing sensitive internals.

### 10.2. Common HTTP Status Codes

| HTTP | Example scenario | Interpretation |
| ---: | --- | --- |
| **201 Created** | Submission record created | Resource created successfully |
| **400 Bad Request** | Malformed JSON or invalid bytes | Request could not be parsed |
| **401 Unauthorized** | Missing or invalid authentication | Proper authentication required |
| **403 Forbidden** | Authenticated but lacks permission | Action not permitted |
| **404 Not Found** | Lesson does not exist, or hidden to avoid leaking existence | Resource not found per policy |
| **409 Conflict** | Identifier already used or state conflict | Conflicts with current state |
| **413 Content Too Large** | Payload exceeds limit | Oversized payload rejected |
| **415 Unsupported Media Type** | Body uses disallowed content type | Must send valid Content-Type |
| **422 Unprocessable Content** | Well-formed syntax but invalid type/domain | Data contract not satisfied |
| **429 Too Many Requests** | Rate limit exceeded | Reduce request frequency per policy |
| **503 Service Unavailable** | Storage or critical dependency temporarily failing | Cannot complete right now |

This is **one sensible mapping**; a system may choose different codes for some cases per its public contract. What matters is **consistency** and distinguishing client errors from server errors.

### 10.3. Do Not Confirm Success Before Effects Complete

If an API must persist to a database, return `201 Created` only once the required write succeeds per contract. If writing fails, do not return `accepted` and mislead the client into believing the submission was saved.

For **asynchronous processing**, you may return `202 Accepted`, provided the contract states clearly that the request was queued—not yet completed—and how to track status.

## 11. Python: Modeling Validated Input Data

Use an **immutable** object to represent data that passed basic structural checks:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class SubmitCommand:
    lesson_id: str
    answer: str
    attempt_key: str | None
~~~

`SubmitCommand` is an **internal** type; writing `str` in the type hint **does not validate** network JSON automatically. The boundary function must construct this object **after** validating.

### 11.1. Separating Untrusted Data from Validated Data

~~~text
untrusted raw bytes
    ↓ size limit / decode / parse
untrusted JSON dict
    ↓ check types / fields / domains
structurally valid SubmitCommand
    ↓ authenticate, authorize, look up lesson, check state
business-valid request
    ↓ transaction / persist data
structured success or error response
~~~

This avoids passing `dict[str, Any]` everywhere and guessing which fields exist. Inner layers work with **explicit types** and established invariants.

**However:** a correctly typed object does not yet prove **the resource exists** or **the learner has access**. Those rules belong in the business layer.

## 12. Complete Python Example: Receiving JSON, Validating, and Producing Output

The example below uses **the Python 3.10+ standard library**, with no web framework. It models the HTTP boundary via a function taking body bytes, Content-Type, authenticated learner ID, and a save callback. It can be wired into a real framework once the contract is set.

**Example assumptions:**

- External authentication middleware already verified identity; `authenticated_learner_id` is its trusted output, **never** read from client JSON.
- `save_record` returns normally **only when** required persistence finishes, and raises `StorageUnavailable` if unable to save.
- `make_submission_id` generates a server-side identifier.
- The example checks **structure**; permission to submit to a specific lesson and lesson-state checks must be added in a real application layer.
- `attempt_key` is stored as metadata but **does not yet** implement deduplication via transactions/unique constraints.

### 12.1. Boundary Parser and Validator

~~~python
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re


MAX_BODY_BYTES = 8 * 1024
MAX_ANSWER_POINTS = 2000
LESSON_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
ATTEMPT_RE = re.compile(r"[A-Za-z0-9_-]{8,64}")
REQUIRED = {"lesson_id", "answer"}
ALLOWED = REQUIRED | {"attempt_key"}


@dataclass(frozen=True)
class SubmitCommand:
    lesson_id: str
    answer: str
    attempt_key: str | None


class BoundaryError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


class StorageUnavailable(Exception):
    pass


def object_without_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def reject_nonstandard_constant(value):
    # Reject NaN, Infinity, -Infinity from non-standard JSON.
    raise ValueError("Non-standard JSON constant")


def parse_submit_body(raw: bytes) -> SubmitCommand:
    if type(raw) is not bytes:
        raise BoundaryError(
            400, "INVALID_BODY", "Body must be bytes"
        )
    if len(raw) > MAX_BODY_BYTES:
        raise BoundaryError(
            413, "BODY_TOO_LARGE", "Body exceeds 8 KiB limit"
        )

    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise BoundaryError(
            400, "INVALID_UTF8", "Body is not valid UTF-8"
        ) from exc

    try:
        payload = json.loads(
            text,
            object_pairs_hook=object_without_duplicate_keys,
            parse_constant=reject_nonstandard_constant,
        )
    except (ValueError, RecursionError) as exc:
        raise BoundaryError(
            400, "INVALID_JSON", "Body must be valid JSON"
        ) from exc

    if type(payload) is not dict:
        raise BoundaryError(
            422, "INVALID_SHAPE", "Body must be a JSON object"
        )

    if not REQUIRED.issubset(payload):
        raise BoundaryError(
            422, "MISSING_FIELD", "Missing lesson_id or answer"
        )

    if set(payload) - ALLOWED:
        raise BoundaryError(
            422, "UNKNOWN_FIELD", "Contains undeclared fields"
        )

    lesson_id = payload["lesson_id"]
    if (
        type(lesson_id) is not str
        or LESSON_RE.fullmatch(lesson_id) is None
    ):
        raise BoundaryError(
            422, "INVALID_LESSON_ID",
            "lesson_id has invalid format",
        )

    answer = payload["answer"]
    if (
        type(answer) is not str
        or not answer.strip()
        or len(answer) > MAX_ANSWER_POINTS
        or "\x00" in answer
    ):
        raise BoundaryError(
            422, "INVALID_ANSWER",
            "answer must have content and at most 2000 code points",
        )

    # JSON can contain escapes for lone surrogate code points.
    # Prevent strings that cannot encode to UTF-8 from entering storage.
    try:
        answer.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise BoundaryError(
            422, "INVALID_UNICODE", "answer contains invalid Unicode"
        ) from exc

    # If attempt_key is present, null is NOT accepted.
    attempt_key = None
    if "attempt_key" in payload:
        attempt_key = payload["attempt_key"]
        if (
            type(attempt_key) is not str
            or ATTEMPT_RE.fullmatch(attempt_key) is None
        ):
            raise BoundaryError(
                422, "INVALID_ATTEMPT_KEY",
                "attempt_key must be 8-64 valid characters",
            )

    return SubmitCommand(
        lesson_id=lesson_id,
        answer=answer,  # keep original content; do not strip() when storing
        attempt_key=attempt_key,
    )
~~~

**Key highlights of the code:**

- Checks **byte size before parsing** to avoid wasting resources on huge bodies.
- Strictly decodes UTF-8 instead of silently replacing bad bytes.
- Rejects **duplicate JSON keys**, preventing different software layers from interpreting the same payload differently.
- Rejects non-standard JSON constants `NaN`/`Infinity`.
- Checks root object type, required fields, unknown fields, and **exact types**.
- Prevents clients from supplying `learner_id` via payload.
- Preserves the answer after using `strip()` solely to verify it is not blank.
- Rejects strings containing lone surrogates even if escaped in JSON and accepted by the parser.

**Remaining limitations:** the example does not use a general schema validator, does not bound item counts for arbitrary nested structures, and does not check all control characters or DB existence of `lesson_id`. Production systems add checks suited to their context and stack.

### 12.2. Building Responses and Handling Storage Results

~~~python
def json_response(status: int, value: dict) -> tuple[int, bytes]:
    body = json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return status, body


def error_response(
    status: int, code: str, message: str
) -> tuple[int, bytes]:
    return json_response(
        status,
        {"error": {"code": code, "message": message}},
    )


def handle_submit(
    raw_body: bytes,
    content_type: str,
    authenticated_learner_id: str | None,
    save_record,
    make_submission_id,
    now: datetime,
) -> tuple[int, bytes]:
    # Identity was verified by middleware outside this function.
    if authenticated_learner_id is None:
        return error_response(
            401, "UNAUTHENTICATED", "Authentication required"
        )

    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        return error_response(
            415, "UNSUPPORTED_MEDIA_TYPE",
            "Content-Type must be application/json",
        )

    try:
        command = parse_submit_body(raw_body)
    except BoundaryError as exc:
        return error_response(exc.status, exc.code, exc.message)

    # In a real application: verify lesson exists, is open,
    # learner has access, and handle attempt_key transactionally.
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Server timestamp must be timezone-aware")

    created_at = (
        now.astimezone(timezone.utc)
        .isoformat()
        .replace("+00:00", "Z")
    )
    submission_id = make_submission_id()

    record = {
        "submission_id": submission_id,
        "learner_id": authenticated_learner_id,
        "lesson_id": command.lesson_id,
        "answer": command.answer,
        "attempt_key": command.attempt_key,
        "created_at": created_at,
    }

    try:
        save_record(record)
    except StorageUnavailable:
        return error_response(
            503, "STORAGE_UNAVAILABLE",
            "Temporarily unable to save submission",
        )

    # Only confirm success after save_record returns.
    return json_response(
        201,
        {
            "status": "accepted",
            "submission_id": submission_id,
            "received_at": created_at,
        },
    )
~~~

The function returns `(HTTP status, response bytes)` instead of starting an HTTP server directly. In a real framework, the transport layer adds `Content-Type: application/json; charset=utf-8`, appropriate cache headers, and writes bytes to the socket.

In this illustration, **storage failures are modeled via `StorageUnavailable`**. With a real DB, callbacks must classify errors properly, commit or roll back transactions. Other unexpected errors should be caught at a global error handler, logged safely, and returned as generic 5xx responses without showing stack traces to clients.

### 12.3. Self-Testing the Contract

~~~python
from datetime import datetime, timezone
import json


saved = []
body = json.dumps(
    {
        "lesson_id": "logic-and-reasoning-007",
        "answer": "Arguments need clear premises.",
        "attempt_key": "client-req-001",
    },
    ensure_ascii=False,
).encode("utf-8")

status, response_body = handle_submit(
    raw_body=body,
    content_type="application/json; charset=utf-8",
    authenticated_learner_id="learner-001",
    save_record=saved.append,  # in-memory demo, not durable
    make_submission_id=lambda: "sub-001",
    now=datetime(2026, 11, 29, 8, 30, tzinfo=timezone.utc),
)

response = json.loads(response_body.decode("utf-8"))
assert status == 201
assert response["status"] == "accepted"
assert response["submission_id"] == "sub-001"
assert saved[0]["learner_id"] == "learner-001"
assert "answer" not in response

# Reject identity field sent by client.
bad_identity = (
    b'{"lesson_id":"logic-and-reasoning-007",'
    b'"answer":"ok","learner_id":"other-person"}'
)
status, _ = handle_submit(
    bad_identity, "application/json", "learner-001",
    saved.append, lambda: "sub-002",
    datetime(2026, 11, 29, tzinfo=timezone.utc),
)
assert status == 422
assert len(saved) == 1

# Malformed JSON.
status, _ = handle_submit(
    b'{"answer":', "application/json", "learner-001",
    saved.append, lambda: "sub-003",
    datetime(2026, 11, 29, tzinfo=timezone.utc),
)
assert status == 400
assert len(saved) == 1

# Unauthenticated case.
status, _ = handle_submit(
    body, "application/json", None,
    saved.append, lambda: "sub-004",
    datetime(2026, 11, 29, tzinfo=timezone.utc),
)
assert status == 401
assert len(saved) == 1
~~~

These `assert` statements are **practice code for learners to run**, not a claim that a project test suite was executed. `saved.append` only stores in a demo list. Real applications need durable storage, transactions, authorization, and proper idempotency.

## 13. Validating Output Contracts Is Just as Important as Input

Many developers focus on input validation and forget that **output is also a contract**. Consumers need to know:

- Did it succeed or fail?
- Are returned field names and types stable?
- Which fields may be missing or `null`?
- Is any restricted information included?
- How are large numbers, timestamps, and strings encoded?
- How long may the data be cached?
- On errors, which status and code should the consumer inspect?

### 13.1. Do Not Return Entire Internal Objects

Suppose a DB object contains:

~~~text
submission_id
learner_id
answer
created_at
internal_review_status
reviewer_notes
access_token_hash
~~~

Serializing all fields automatically can accidentally leak **internal or sensitive data**. Build an explicit **response DTO** containing only allowed fields, such as `submission_id`, `status`, and `received_at`.

### 13.2. Serialization Is Another Boundary

`json.dumps` converts Python structures into JSON; it does not decide which fields a user is authorized to see. For HTML, SQL, or shell outputs, apply escaping tailored to **the output context** (see security section).

Do not use one "escape everything" helper for every output. JSON, HTML, URLs, SQL, and shell commands follow different rules.

### 13.3. Stability of Response Contracts

If an app renames `submission_id` to `id`, older clients may break. Output schema changes must be managed like input changes: versioning when needed, compatibility policies, contract tests, and coordinated rollouts.

## 14. CLI: Parsing Arguments and Separating stdout from stderr

Command-line inputs do not arrive typed automatically. `--limit 50` from the shell arrives as a string and must be validated.

~~~python
import argparse
import sys


def parse_args(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--limit",
        type=int,
        required=True,
        help="Maximum results: 1..1000",
    )
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 1000:
        parser.error("--limit must lie in [1, 1000]")
    return args


def main(argv=None) -> int:
    args = parse_args(argv)
    print(f"Will output at most {args.limit} results")
    return 0


if __name__ == "__main__":
    sys.exit(main())
~~~

`argparse` handles syntax and integer conversion; enforcing **the valid range** remains the program's responsibility.

### 14.1. Three Distinct Output Channels

- **stdout**: primary data output of the program; may be piped downstream.
- **stderr**: error/diagnostic messages; should not mix into structured data on stdout.
- **Exit code**: typically 0 for success, non-zero for errors; exact codes should be specified in the CLI contract.

If a CLI runs in a pipeline:

~~~text
program-a | program-b
~~~

printing banners, logs, or progress bars to stdout can break `program-b`'s parser. A well-behaved CLI documents **output formats**, machine-readable modes, and error rules.

## 15. Files and CSV: Do Not Split Strings Manually on Commas

When reading files, input boundaries include **path**, **encoding**, **format**, **schema**, and **size**.

CSV example:

~~~csv
learner_id,score,comment
L01,90,"Good work, clear presentation"
L02,0,"Needs expansion"
~~~

Writing `line.split(",")` wrongly splits commas inside quotes. CSVs can also contain **newlines inside quoted fields**, Unicode characters, escapes, and missing values.

~~~python
import csv


def parse_score_row(row: dict[str, str]) -> tuple[str, int]:
    if set(row) != {"learner_id", "score", "comment"}:
        raise ValueError("Column structure violates contract")

    learner_id = row["learner_id"]
    if not learner_id:
        raise ValueError("Missing learner_id")

    try:
        score = int(row["score"])
    except (TypeError, ValueError) as exc:
        raise ValueError("score must be an integer") from exc

    if not 0 <= score <= 100:
        raise ValueError("score must lie in [0, 100]")

    return learner_id, score


def read_scores(file_path):
    with open(file_path, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        expected = ["learner_id", "score", "comment"]
        if reader.fieldnames != expected:
            raise ValueError("Header does not match expected structure")
        for row in reader:
            yield parse_score_row(row)
~~~

**Limitations of the example:** `int(" 90 ")` is still accepted by Python; if the contract forbids surrounding whitespace on numbers, check before converting. Also enforce **field-length, row-count, and total-byte limits** on untrusted files.

### 15.1. Do Not Confuse Score 0 with Missing Score

In CSV, `"0"` is valid for score 0. Empty string `""` is invalid for a required field in this example. Converting with `int` plus range validation separates them, rather than treating all falsy values as "absent."

### 15.2. Handling Multiple Invalid Rows

For large files, two common policies exist:

1. **Fail fast**: stop at the first invalid record. Suits cases requiring the entire file to be valid.
2. **Bounded error collection**: continue reading up to a limit, report line numbers and error codes, without importing invalid records.

If continuing on errors, specify **whether earlier valid rows are saved** or whether the whole file runs in one transaction. Never leave the system "half-succeeded" without the caller knowing.

## 16. Paths, Environment Variables, and Config Are Inputs Too

### 16.1. Environment Variables Are Read as Strings

~~~python
import os


def read_worker_count() -> int:
    raw = os.environ.get("WORKER_COUNT", "4")
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError("WORKER_COUNT must be an integer") from exc
    if not 1 <= value <= 64:
        raise ValueError("WORKER_COUNT must lie in [1, 64]")
    return value
~~~

Do not treat `"false"` as Boolean just because the variable looks like a flag; **parse per an explicit contract**. Never log raw environment variables that may contain passwords, tokens, or keys.

### 16.2. User-Supplied File Paths

If an app serves files from a fixed directory, never concatenate strings blindly and open directly:

~~~text
root = "/app/uploads"
user_path = "../../private/secret.txt"
~~~

Paths can **escape the permitted directory** (*path traversal*). A basic check:

~~~python
from pathlib import Path


def under_allowed_root(root_dir: str, user_name: str) -> Path:
    root = Path(root_dir).resolve(strict=True)
    candidate = (root / user_name).resolve(strict=False)
    if not candidate.is_relative_to(root):
        raise ValueError("Path escapes allowed directory")
    return candidate
~~~

`Path.is_relative_to` requires Python 3.9+. **Security limitation:** checking then opening a file are two separate steps, creating a **race condition** if another process swaps a symlink between them. When strong guarantees are needed, use OS-safe file-opening APIs, least privilege, and symlink policies.

## 17. Input Validation Does Not Replace Injection Defenses

Validation rejects out-of-contract data yet **is not** a standalone defense against command injection.

### 17.1. SQL: Parameterize Instead of Concatenating Queries

**Avoid:**

~~~python
# Wrong: concatenating external input directly into SQL syntax.
query = "SELECT * FROM lessons WHERE lesson_id = '" + lesson_id + "'"
~~~

**Use parameterized queries:**

~~~python
# Example '?' placeholder syntax for sqlite3.
cursor.execute(
    "SELECT lesson_id FROM lessons WHERE lesson_id = ?",
    (lesson_id,),
)
~~~

The DBMS treats parameterized inputs as **values**, not SQL syntax. Placeholder syntax differs across DB-API drivers and engines; do not copy `?` blindly across drivers.

An ID-checking regex does not replace parameterization. Once queries are properly parameterized, even strings with quotes or special characters cannot alter SQL structure.

### 17.2. HTML: Escape According to Output Context

If a response places learner content inside HTML, apply **HTML escaping** in the right place:

~~~python
from html import escape

user_text = '<script>alert("x")</script>'
safe_text_node = escape(user_text, quote=True)
~~~

This suits **text nodes or properly quoted attributes**, yet **is not a universal encoder** for JavaScript, CSS, or URLs. Prefer template engines with autoescaping or context-aware DOM APIs.

### 17.3. Shell: Do Not Build Command Strings

Do not pass user-concatenated shell command strings with `shell=True` without clear justification and safety mechanisms.

~~~python
import subprocess

subprocess.run(
    ["my-tool", "--input", trusted_file_path],
    check=True,
    shell=False,
)
~~~

Passing an argument list avoids **shell metacharacter injection** in many scenarios. However, the target program might still interpret a value starting with `-` as **an option**; inspect the CLI protocol (e.g., `--` end-of-options support) and validate paths/arguments as needed.

### 17.4. Authorization Is Always a Separate Check

Even if client-sent `learner_id` looks valid, **never** treat it as the logged-in identity. Identity must come from authentication, and permission on `lesson_id` must be evaluated by server policy.

**Takeaway:** validation, parameterization, output encoding, authentication, and authorization are **distinct defense layers**.

## 18. Databases: App-Level Checks vs. Storage-Level Constraints

An API can check data before calling the DB, yet under concurrent requests, checking "this key does not exist yet" **does not guarantee** it still does not exist at INSERT time.

For instance, two concurrent requests both check "does `attempt_key` exist?" and both see none. Both then try to insert a record.

### 18.1. Unique Constraints Against Races

You can place a unique constraint on the learner and retry key pair, **when business rules permit**:

~~~sql
CREATE TABLE submissions (
    submission_id VARCHAR(64) PRIMARY KEY,
    learner_id VARCHAR(64) NOT NULL,
    lesson_id VARCHAR(128) NOT NULL,
    attempt_key VARCHAR(64),
    answer_text TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    UNIQUE (learner_id, attempt_key)
);
~~~

This SQL illustrates one design. `NULL` handling in `UNIQUE`, timestamp types, and index syntax **vary across DBMSs**. Check specifically if `attempt_key` is optional; sometimes a conditional unique index is needed.

For **idempotency**, adding `UNIQUE` alone is insufficient: you must specify how to handle a matching key with identical vs. different payloads, returning the prior result, in-flight state, and key retention duration.

### 18.2. Transactions and Postconditions

The contract might be: "Return 201 when the record is persisted per storage guarantees." If the transaction fails, roll back before reporting an error. If the system must publish an event after writing, handle the case where **DB write succeeds yet event publishing fails**, e.g. using a **transactional outbox** as appropriate.

This is the boundary between **programming fundamentals** and **systems design**: not only must data types be right, the effects of operations must be right too.

## 19. APIs and Networks: Contracts Include Transport Too

From the client's perspective, an HTTP request is not just a JSON body. It also has:

- **Method**: POST, GET, PUT, PATCH, DELETE.
- **Path** and **query parameters**.
- **Headers**: Content-Type, Accept, Authorization, idempotency key.
- **Size limits** and timeouts.
- **Status codes** and response headers.

### 19.1. Do Not Blindly Trust Content-Type

The `Content-Type: application/json` header is a **sender declaration**, not a guarantee the body is valid JSON. Check content type **and** actually decode/parse.

Conversely, if the body is valid JSON yet the client sends `Content-Type: text/plain`, the API can reject with 415 per its contract.

### 19.2. Place Resource Limits at Multiple Layers

Beyond the 8 KiB limit in our example:

- Reverse proxies or gateways cap body size before forwarding to the app.
- The app validates byte size and structural depth.
- Rate limiters cap requests per identity/IP per policy.
- Readers enforce reasonable timeouts.
- DBs and message brokers enforce backpressure, queue caps, and execution timeouts.

A syntactically valid parser can still exhaust CPU/RAM if fed deeply nested structures or huge arrays. **Limit checks should happen early**, ideally before loading massive payloads into RAM.

### 19.3. Retrying Does Not Mean a New Request

Clients may retry on network timeout even though the server received and processed the request. If an API creates a new record on every retry, data gets duplicated. `attempt_key` or an idempotency-key header supports retry handling, provided **atomic storage and checking** back it up.

## 20. Data Over Queues: Schemas, Ordering, and Replay

An event message is also input at a service boundary. Consumers must verify:

- Event type and schema version.
- Required fields and valid values.
- Event ID and duplicate-processing defenses.
- Policy when encountering unprocessable messages.
- How state updates happen inside transactions.

**A valid message does not mean messages arrive in order.** Networks, retries, and multiple workers can delay or redeliver messages.

If a system evolves formats from v1 to v2, new consumers may still need to read **old records**. Schema evolution, compatibility contracts, and versioned sample data need dedicated tests.

### 20.1. Handling Invalid Messages

In a consumer, three common options:

1. **Retry** for transient failures like temporary DB unavailability.
2. **Dead-letter queue / quarantine** if a message cannot be processed under schema rules, for investigation.
3. **Controlled skip** when explicitly allowed by contract, with appropriate logs/metrics.

Never retry syntactically invalid JSON forever, because reading it again will not make it valid.

## 21. Data Validation and Complexity

Validation consumes resources too. Let:

- \(B\): input bytes.
- \(n\): number of items or fields to scan.
- \(L\): length of string to check.

Typical bounds:

| Operation | Cost in model |
| --- | --- |
| Reading `len(raw_bytes)` already in memory | O(1) |
| Decoding UTF-8 of B bytes | O(B) |
| Parsing ordinary JSON | Usually O(B) with linear parser and suitable assumptions |
| Validating a string of L characters | Usually O(L) |
| Scanning and validating n records | Usually O(n) if each record has bounded size |
| Checking key existence in DB | Depends on indexes, I/O, and key distribution |
| Checking uniqueness of n IDs with a set | Expected O(n), O(u) memory for u distinct keys |

**Do not assume every regex is O(L):** backtracking regexes can run very slowly on specially crafted inputs. For external data, prefer simple patterns, safe engines/algorithms, length caps, and adversarial tests.

### 21.1. Validate Before or After Building Objects?

Instantiating millions of objects from a large body **before** checking limits wastes CPU/RAM or rejects too late. Therefore:

1. Check byte size before parsing when possible.
2. Cap nesting depth/item count according to risk.
3. Parse with a suitable library.
4. Validate schema and types before constructing domain objects.
5. Process as streams/batches if datasets are very large.

For multi-gigabyte files, read line/record by line and stream output instead of loading everything into RAM.

## 22. Invariants and Design by Contract

Boundary validation adds value by turning uncertain input into **state with explicit invariants**.

For `SubmitCommand`, once `parse_submit_body` returns:

1. `lesson_id` is a properly formatted string.
2. `answer` is a non-blank string of at most 2,000 code points with no NUL.
3. `attempt_key` is `None` or a properly formatted string.
4. No undeclared client fields enter the object.

Those are **the postconditions of the parse/validate function**.

Yet creating a valid submission also requires application-layer preconditions:

- The learner is authenticated and authorized to submit.
- The lesson exists and is open.
- Submission count limits or idempotency rules are respected.

And after saving, the postcondition is: **the record exists per storage contract**, or an error is clearly reported without confirming success.

### 22.1. Fail Fast vs. Collect Errors?

- **Fail fast**: stop at the first error; simple, avoids wasted work, fits parsers and security checks.
- **Collect errors**: check multiple fields and return a list of errors; helps users fix forms in one pass.

Error collection must bound **error count**, avoid leaking sensitive data, and ensure errors do not depend confusingly on check order. Never proceed with **business side effects** after detecting invalid input.

## 23. Testing Strategy for Program Boundaries

Do not test only valid inputs. A test suite must cover **syntax, types, boundaries, security, state, and effects**.

### 23.1. Test Matrix for the Submission API

| Test case | Input / situation | Expected |
| --- | --- | --- |
| Valid | Valid JSON, valid lesson ID, non-empty answer | 201 after saving |
| Unauthenticated | No authenticated identity | 401, no save |
| Wrong Content-Type | `text/plain` | 415 |
| Body over 8 KiB | 8,193 bytes | 413 |
| Invalid UTF-8 | Undecodable bytes | 400 |
| Malformed JSON | Missing brace or quote | 400 |
| Duplicate JSON keys | Two `answer` fields with same name | 400 |
| Root JSON is array | `[]` | 422 |
| Missing answer | Only `lesson_id` | 422 |
| `answer: null` | Wrong type | 422 |
| `answer: "   "` | Whitespace only | 422 |
| Code points over limit | Answer has 2,001 code points | 422 |
| Unknown field | Client sends `learner_id` | 422 |
| `attempt_key: null` | Field present but null | 422 |
| Save failure | Callback raises `StorageUnavailable` | 503, no `accepted` returned |
| Unauthorized | Valid identity but lesson locked | 403 or status per contract |
| Resent with same key | Same `attempt_key` and payload | Result per idempotency contract, no duplicate |

The final rows require **the business layer and real DB**, and are not fully implemented by the parser in Section 12.

### 23.2. Property Testing

Beyond fixed cases, state properties that must always hold:

- If `parse_submit_body` returns `SubmitCommand`, `lesson_id` must match the contract regex.
- When payload is invalid, the save callback is **never called**.
- Without an authenticated identity, no success response is returned.
- Whenever 201 is returned, the save callback succeeded earlier in the synchronous example.
- Success responses never contain `answer` or forbidden internal fields.
- No JSON with duplicate keys is accepted when policy requires unique keys.

Property-based testing can generate random inputs, fuzz payloads, or build counterexamples to uncover cases the author overlooked.

### 23.3. The 8 KiB Boundary

Practical checks:

~~~python
valid = (
    b'{"lesson_id":"logic-and-reasoning-007",'
    b'"answer":"Hop le"}'
)
assert parse_submit_body(valid).answer == "Hop le"

try:
    parse_submit_body(b"x" * 8193)
except BoundaryError as exc:
    assert exc.status == 413
else:
    raise AssertionError("Must reject oversized body")

try:
    parse_submit_body(b"[]")
except BoundaryError as exc:
    assert exc.status == 422
else:
    raise AssertionError("Must reject root JSON array")

try:
    parse_submit_body(
        b'{"lesson_id":"logic-and-reasoning-007",'
        b'"answer":"OK","answer":"Khac"}'
    )
except BoundaryError as exc:
    assert exc.code == "INVALID_JSON"
else:
    raise AssertionError("Must reject duplicate JSON keys")
~~~

These `assert` snippets are provided for learners to run and extend; they **have not been executed in the text**.

## 24. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "If JSON parses, it can be trusted" | Wrong types, invalid domains | Validate schema and business rules |
| Trusting client-sent `learner_id` | Identity spoofing possible | Derive identity from server auth |
| Using `if not value` on all fields | Conflates 0/False with missing | Check presence and type explicitly |
| Coercing every string to numbers automatically | Hides out-of-contract data | Convert by rule, report errors clearly |
| Using `float` casually for money | Rounding error, unit confusion | Use exact numeric types and clear units |
| Forgetting byte limits | Memory/CPU exhaustion | Enforce caps at gateway and app |
| Treating `len(text)` as UTF-8 bytes | Wrong payload limits for Unicode text | Separate byte limits and code-point limits |
| Storing `strip()`-modified data blindly | Alters source code/answers | Normalize only when contract permits |
| Running arbitrary regexes on huge input | Slowdown via backtracking | Use safe patterns and length limits |
| Concatenating external strings into SQL | SQL injection | Parameterized queries |
| Escaping HTML once for every context | XSS vulnerabilities remain | Context-aware output encoding |
| Joining paths freely | Path traversal | Restrict to root, use safe file APIs |
| Logging raw tokens/bodies on error | Data leaks | Minimal logging, redact sensitive info |
| Returning 201 before saving finishes | Client thinks data was persisted | Enforce postconditions and transactions |
| Checking uniqueness only in app code | Race conditions under concurrency | Unique constraints and transactions |
| Confusing 401 and 403 | Client cannot tell unauthenticated vs. forbidden | Publish consistent status rules |
| Testing only a few valid inputs | Misses edge cases, mistypes, malicious inputs | Matrix testing and controlled fuzzing |
| Validating input only, not output | Internal fields leaked, compatibility breaks | Dedicated response DTOs, contract tests |

## 25. Practice Exercises

### Exercise 1 — Identifying Boundaries

A program reads a CSV file, validates each row, saves records to a DB, and exports a JSON report. List **at least four boundaries** and the error types to check at each boundary.

### Exercise 2 — Designing a Contract

Design a contract for an API receiving `student_id`, `quiz_id`, and `score` from an **authenticated grading service**. Specify required fields, types, score range, submission permissions, handling of missing IDs, and error responses.

### Exercise 3 — Missing vs. Falsy Data

Given `{"score": 0}`, `{"score": null}`, and `{}`. Why does `if not payload.get("score")` fail to distinguish all three? Write accurate presence and type checks.

### Exercise 4 — Bytes and Characters

Why does `"Học"` have a different UTF-8 byte count than Unicode code-point count? Where should an API enforce an 8,192-byte body limit, and where should it enforce a 2,000-code-point answer limit?

### Exercise 5 — Tightening a Regex

Modify `LESSON_RE` to accept only IDs of **lowercase letters and digits**, with no hyphens. Write at least five valid and invalid test cases.

### Exercise 6 — Authorization Is Not Validation

A learner submits a well-formed `lesson_id` and valid `answer`, yet lacks permission for that lesson. Why can't the parser decide the full outcome? Which layer must handle it?

### Exercise 7 — Rejecting Non-Standard JSON

Explain why `{"score": NaN}` is not standard JSON and why default parsers may need configuration to reject it. If floats are accepted, what else should be checked?

### Exercise 8 — Designing API Errors

Choose appropriate HTTP status and error codes for: wrong Content-Type, invalid UTF-8, missing field, unauthenticated, forbidden, oversized payload, and temporarily down DB.

### Exercise 9 — File Validation

A CSV has `score` values `"0"`, `""`, `"101"`, `"90"`, `"abc"`. For valid score range 0–100, classify valid vs. invalid values. Should `" 90 "` be accepted? State your choice explicitly.

### Exercise 10 — SQL Injection

Why is concatenating `lesson_id` into a SQL string risky? Rewrite using parameterization in a DB driver you know. Can an ID-checking regex replace parameterized queries?

### Exercise 11 — Delivery Order and Idempotency

A client resends the same `attempt_key` because the first request timed out. Explain why `UNIQUE` alone is not enough for complete idempotency, especially if the second payload differs from the first.

### Exercise 12 — Testing the Parser

Extend `parse_submit_body` tests for: overly long answer, null, duplicate JSON keys, 8,193-byte body, client-sent `learner_id`, and invalid characters in `attempt_key`.

### Exercise 13 — Output Boundaries

An internal object contains `answer`, `learner_id`, grader notes, and tracing metadata. Design a response DTO for a submission confirmation screen returning only **necessary fields**. Explain how to test that sensitive fields never leak.

### Exercise 14 — Resource Limits

An API must accept a JSON table of up to 10,000 rows. Propose limits for: bytes, JSON depth, row count, field length, timeout, and memory. Should streaming processing be supported? Why?

### Exercise 15 — Contracts and Invariants

Write **preconditions** and **postconditions** for creating a submission: from authenticated learner and validated payload, to saved record or error. If the DB write succeeds yet event publishing fails, which system condition can be violated?

### Exercise 16 — Finding Counterexamples

A developer says: "I already used `json.loads`, `try/except`, and `strip()`, so inputs have no risks left." Provide at least **five counterexamples** covering wrong types, oversized payloads, permissions, Unicode, timestamps, SQL, duplicate messages, or leaked internal data.

## 26. Checklist Before Putting a Boundary into Production

1. **Where does input come from?** Function, user, file, network, DB, environment variable, or message broker?
2. **What form is the data in?** Bytes, strings, JSON objects, CSV rows, or internal objects?
3. **Is there an explicit contract?** Field names, types, limits, required/optional fields, `null` semantics?
4. **Which encodings and formats?** UTF-8, timezone-aware timestamps, numeric/currency units?
5. **Are resources bounded early?** Byte size, field length, element count, depth, timeouts?
6. **Are syntax/type/value errors rejected clearly?** No silent coercion outside contract?
7. **Is validation separated from authentication and authorization?**
8. **What invariants do internal objects enforce?** Only constructed after checks pass?
9. **Are target-specific safe mechanisms used?** Parameterized SQL, HTML escaping, shell argument lists, safe path handling?
10. **Are client errors distinguished from server errors?** Stable status/error codes, no info leaks?
11. **Does output use a dedicated DTO?** Never serialize raw internal objects or secrets?
12. **Are storage constraints and transactions in place?** Race prevention, duplicate IDs, rollback, retry handling?
13. **Are boundary and adversarial inputs tested?** Empty, null, 0, False, bad UTF-8, malformed JSON, duplicate keys?
14. **Are responses and effects tested?** Never confirm success on save failure; never persist rejected data?
15. **Have operations been reviewed?** Safe logs, metrics, I/O, network, CPU/RAM limits, and schema evolution?

## Key Takeaways

- **Program boundaries** are where data enters or leaves scopes with differing contracts and trust assumptions. Input is not just `input()`; output is not just `print()`.
- **Byte decoding, format parsing, schema checks, range checks, authentication, and authorization** are distinct responsibilities.
- **Valid JSON does not guarantee valid data**; valid data does not guarantee the sender is authorized to act.
- **Missing fields, `null`, empty strings, 0, and False** can carry different meanings; avoid ambiguous `if not value` checks when falsy values are valid.
- **Bounding bytes, lengths, nesting depth, and processing time** protects resources. Unicode, money, and timestamps need explicit representation conventions.
- **Input validation does not replace SQL parameterization, output encoding, authorization, or transactions.** Each layer mitigates a distinct risk.
- **Output contracts** require stable field names, types, error formats, and only authorized fields. Never confirm success before postconditions hold.
- **Boundary testing** must cover normal cases, invalid cases, boundaries, duplicate deliveries, and storage effects—providing the basis for reliable applications.

**Self-check question:** If an API receives syntactically valid JSON, a well-formed lesson ID, and a non-empty answer, yet the sender lacks permission to submit, the payload exceeds size limits, and storage is failing, how would you separate the boundary responsibilities, in what order would you run checks, and what conditions must hold before returning a "submission accepted" response?

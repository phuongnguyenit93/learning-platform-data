# Validated Server-Side: Production Checklist to Verify Untrusted Data Is Checked on the Server

## 1. Meaning of the “Validated Server-Side” Criterion

In a **production** deployment checklist, the item **“Validated server-side”** does not mean the development team added a few regular expressions or browser form checks. It means:

> **Every value crossing a trust boundary into an operation capable of affecting data, access rights, resources, or syntax must be inspected and converted into a typed, bounded, semantically valid form by a trusted server component before being used at relevant sinks.**

This is a foundational requirement in the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module examines the risk of untrusted data becoming a SQL/NoSQL query, OS command, LDAP/XPath expression, template, HTML/JavaScript, prompt/tool instruction, or other control language. **Server-side validation** narrows the values allowed to enter those execution paths and enforces the input contract where clients cannot arbitrarily tamper with it. It is a **layer of defense**, not the sole measure against injection.

A production-ready conclusion must answer:
- **Which inputs** are considered untrusted and enter which functions?
- **Which server component** checks them, using which schema/version/policy?
- **Which constraints** are enforced on type, length, shape, format, business semantics, and resource cost?
- **In what order** does input undergo normalization and parsing?
- **If input is invalid**, is the request/job rejected before side effects occur?
- **After validation**, could the input still be used as query/command/HTML/template syntax elsewhere?
- **What evidence** exists from tests, reviews, traces, and the deployed build?
- **Are non-HTTP-form paths** protected equivalently?

### 1.1. Learning Objectives

After this lesson, you will be able to:
1. Distinguish client-side checks from authoritative server-side validation.
2. Build a provable validation contract: parse → policy-driven normalize → type/shape → semantic/range → authorization → safe sink.
3. Recognize untrusted data across queries/paths/bodies/headers/cookies/files/webhooks/queues/DB-stored records/tool results.
4. Apply allowlists, closed schemas, type strictness, size/count/depth limits, and cross-field validity.
5. Avoid double decoding, Unicode normalization bugs, ambiguous duplicate parameters, and unintended coercion.
6. Maintain boundaries among validation, SQL parameterization, context-aware output encoding, safe subprocess arguments, and tenant/resource authorization.
7. Build tests proving reject-before-side-effect and no-bypass across endpoints/roles/tenants.
8. Design consistent policies across gateway, service, worker, and tool adapter.
9. Evaluate evidence from CI/CD, contract tests, DAST, code review, and telemetry before production.
10. Write sign-offs specifying owners, coverage, residual risks, exception expirations, and rollback plans.

### 1.2. Scope of the Criterion

This lesson focuses on **verifying server-side validation** rather than adding attack-pattern blocklists per technology. Sections on SQL/NoSQL, OS commands, LDAP/XPath, templates, XSS, XML/XXE, and prompt injection highlight **boundaries where validation must be paired with parser-specific controls**.

## 2. Distinguishing Validation, Sanitization, Encoding, and Authorization

These four terms are frequently conflated:

| Control | Question Answered | Example | Does Not Guarantee Alone |
| --- | --- | --- | --- |
| **Input validation** | Does the value belong to the operation's allowed domain? | `sort ∈ {created,total}` | Does not prevent raw SQL concatenation |
| **Normalization/canonicalization** | How are multiple equivalent representations handled? | Unicode NFC per policy | Does not prevent path traversal alone |
| **Sanitization** | Can disallowed content portions be transformed/removed? | HTML rich-text sanitizer | Does not cover every output context |
| **Output encoding** | How is data placed safely into a specific output context? | HTML text escaping | Does not replace authorization |
| **Parameterization / typed API** | Are values kept outside query syntax? | SQL bind params | Does not decide whether user may read the record |
| **Authorization** | Does the principal have rights to the resource/operation? | Tenant ownership check | Does not fix XPath/SQL syntax |
| **Resource controls** | How much may a valid input consume at most? | Max depth/time/rows | Does not prevent cross-tenant leaks alone |

An API can validate `email` with regex and still concatenate it into a SQL string; that remains an injection path. An API can parameterize SQL properly yet fail to check if the principal may view another tenant's customer; that remains an **authorization** flaw. An API can return properly encoded HTML yet allow arbitrary SQL queries in a reporting engine; another risk remains.

**Do not mark “Validated server-side” as a blanket certificate that all injection is solved.** A production checklist must also verify complementary controls at each sink.

## 3. Why Browser Validation Is Insufficient

JavaScript in a browser or mobile app improves UX: showing fast errors and reducing accidental invalid requests. Yet an attacker can:
- Call the API directly with a custom client.
- Modify requests in a proxy/devtools.
- Craft a JSON body unlike the form.
- Submit hidden or UI-read-only fields.
- Bypass min/max constraints on HTML inputs.
- Use an older API or older mobile app version.
- Send requests via webhooks, file imports, or queues with no browser involved.
- Use data in cache/localStorage to call another endpoint.
- Alter headers, cookies, `Content-Type`, and HTTP methods.

### 3.1. Unacceptable Pattern

```javascript
// Client-side UX check only.
if (form.sort.value === "created" || form.sort.value === "total") {
  fetch("/api/reports", {
    method: "POST",
    body: JSON.stringify({ sort: form.sort.value }),
  });
}

// Wrong if backend assumes client already checked.
const sql = "SELECT id FROM reports ORDER BY " + req.body.sort;
```

If a caller sends `{"sort":"unapproved_field"}` directly as JSON, the backend can still inject data into SQL syntax.

### 3.2. Safer Direction

```javascript
// Server-side: parse + validate + trusted mapping.
const SORTS = Object.freeze({
  created: "created_at",
  total: "total_amount",
});

function parseSort(input) {
  if (
    typeof input !== "string" ||
    !Object.hasOwn(SORTS, input)
  ) {
    throw new TypeError("Unsupported sort");
  }
  return SORTS[input];
}

// SQL column identifier comes from trusted code, not the request.
const orderBy = parseSort(req.body.sort);
const sql =
  "SELECT id FROM reports WHERE tenant_id = $1 ORDER BY " +
  orderBy;
await pool.query(sql, [principal.verifiedTenantId]);
```

Here:
- The UI may still check `sort` to assist users.
- The server must revalidate, even if the `User-Agent` header mimics the official app.
- The authorized tenant ID must come from a verified context.
- `ORDER BY` is built from a trusted allowlist, while the scalar tenant value is bound.
- Field-level permission on the `total_amount` column still requires separate evaluation.

### 3.3. “Internal-Only API” Does Not Mean Unconditional Trust

Internal services can receive input from a compromised service, partner webhook, job queue, or a record written in an earlier version. They require appropriate schema and capability checks at the **actual trust boundary**, rather than skipping validation because an IP sits on an internal network.

## 4. Threat Model: How Many Boundaries Does Data Cross?

```mermaid
flowchart TD
    A["Browser, mobile, API client"] --> B["Gateway: size/rate/authn"]
    C["Partner webhook / external event"] --> B
    B --> D["Server: parse + type + shape validation"]
    D --> E["Semantic checks + authorization"]
    E --> F{"Trusted typed operation"}
    F --> G["SQL/NoSQL builder"]
    F --> H["OS command / file handler"]
    F --> I["XML/XPath/template renderer"]
    F --> J["External API / LLM tool adapter"]
    G --> K["Database / search"]
    H --> L["Sandboxed worker"]
    I --> M["Structured result / safe output"]
    J --> N["Approved provider"]
    O["Queue + stored records"] --> P["Worker validation at consumption"]
    P --> E
    Q["Errors / audit / metrics"] --- D
    Q --- E
```

**Trust boundaries** do not reside solely at HTTP controllers. When user-created data is saved in a DB and later reused by a worker as a report SQL fragment or HTML template source, it must be checked at **time of consumption** under the consumer's policy. Input valid for purpose A may be invalid for purpose B.

### 4.1. Inventorying Sources

| Data Source | Examples | Risk If Trusted Immediately |
| --- | --- | --- |
| Query params | `sort`, `filter`, `page` | SQL/search structure, expensive queries |
| Path params | `tenantId`, `filename`, `reportId` | IDOR, path/lookup abuse |
| JSON body | Nested fields, lists, objects | NoSQL operators, mass assignment |
| URL-encoded form | Duplicates/encoded strings | Parsing ambiguity, validation bypass |
| Headers/cookies | Host, locale, content type, session | CRLF, auth context spoofing |
| Multipart | Filename, metadata, file bytes | Paths, parser/resource abuse |
| XML/CSV/Markdown | Files/imported documents | XXE, formula injection, template/XSS |
| GraphQL | Query document, variables | Resolver injection, complexity/DoS |
| WebSocket/gRPC | Messages/RPC payloads | Unvalidated operation arguments |
| Partner webhook | Signed-looking JSON | Signature/tenant/contract bypass |
| Queue/message bus | JSON event with old schema | Second-order processing risks |
| Database-stored settings | Saved SQL/report filters | Second-order injection |
| Search/index data | Indexed text/metadata | Downstream display/template abuse |
| LLM prompt/tool response | External document/instructions | Tool misuse and prompt injection |
| Env/config/features | Runtime flags, secrets/URLs | Configuration injection if lower-trust source |
| Client-provided role/tenant | `isAdmin`, `tenantId` | Privilege escalation |

### 4.2. Do Not Treat Stored Data as Safe

A string stored via a parameterized INSERT may later be used by a worker to construct `ORDER BY`, command args, or template source. In that case, the **new sink** dictates the validation/binding/output encoding needed, even if the data passed input checks days earlier.

## 5. Defining “Server-Side”: Which Component Is Authoritative?

A check is considered authoritative when:
1. It runs in the component responsible for enforcing privileges and business logic, unreachable for client bypass.
2. It occurs **before** side effects, query construction, or sensitive operations.
3. It applies to every route/handler/transport reaching the same operation.
4. No alternate call path skips the check.
5. It uses a trusted schema/policy, never accepting full policy from the client.
6. The validation result is not replaced by raw input after the check.
7. It returns consistent errors/status on rejection.
8. Tests demonstrate blocking invalid input while still handling valid input.

### 5.1. Is Gateway Validation Enough?

An API gateway can block oversized bodies, malformed JSON, unsupported content types, or basic JSON Schema violations. However:
- Internal routes may exist or bypass the gateway.
- The gateway does not always know business state/tenant permissions.
- Workers/cron jobs may consume message queues directly.
- A service may run a different schema version.
- Gateways easily miss nested dynamic fields or GraphQL resolver semantics.

Therefore, services/handlers must still protect the **invariants they own**. Responsibilities can be split, but proof is required that every entry path undergoes the same policy.

### 5.2. Database Constraints Play a Role, Yet Are Insufficient

`NOT NULL`, `CHECK`, foreign key, and unique constraints protect integrity directly at the DB and form an important layer. However, they do not replace:
- Checking request shape/length before querying.
- Field/resource/tenant authorization.
- Parameterization.
- Query cost/depth/amount limits.
- Context-aware output encoding.

A DB constraint failure only surfaces **after the query reaches the DB**, potentially causing errors and unwanted load if spammed. Reject invalid inputs early while keeping DB constraints to guard final invariants.

## 6. Layers of a Good Validation Contract

A structured set of checks includes:

1. **Transport and framing:** method, `Content-Type`, content length, encoding, multipart boundaries.
2. **Syntactic parsing:** JSON/XML/form/GraphQL decoding via a deterministic parser.
3. **Shape/schema:** allowed keys, required fields, nested objects, arrays.
4. **Type strictness:** numbers differ from strings, booleans from ints, null from missing.
5. **Range and size:** length, count, depth, bytes, pagination, time/budget.
6. **Format:** business-meaningful formats (email, date, UUID, locale, currency).
7. **Normalization:** canonical Unicode/case/path under a consistent policy.
8. **Semantic validity:** state, allowed transitions, field dependencies.
9. **Authorization:** is the principal permitted to perform the operation on the resource?
10. **Sink-specific safety:** bind/query builder, safe argv, output encoding, parser config.
11. **Resource enforcement:** DB limits, timeouts, concurrency, worker cost quotas.
12. **Error behavior and telemetry:** consistent rejection, no internal/PII leaks.

Not every endpoint needs all 12 steps in one rigid order. For example, webhook signature verification may need to run on **raw bytes before parsing/normalization**, and resource lookup for authorization may need ID validation first; however, the system must define the exact order per operation.

### 6.1. A “Syntactically Valid” Input Can Still Be Semantically Invalid

`{"quantity":-1}` may be valid JSON and an integer, yet a negative quantity violates the business contract. `{"role":"admin"}` is a valid string yet may be a field clients are not allowed to set. A properly formatted date can still fall outside the booking window.

### 6.2. Do Not Turn Validation Into Silent Business Transformation

For example:
- `quantity=-10` silently changed to 0.
- `pageSize=100000` silently clamped to 20 without notice per contract.
- Unknown fields ignored even though app and client assume they were applied.
- Boolean string `"false"` treated as truthy in JavaScript.
- Monetary inputs parsed as floats and rounded, altering transaction meaning.

Some products intentionally normalize or clamp, yet that must be **documented and tested as business behavior**, not assumed to be safe default validation.

## 7. Type Validation: Avoiding Unintended Coercion

Principle: **types must be determined at the trust boundary**, then converted into validated value objects/DTOs; never leave downstream code guessing data types.

### 7.1. Common Pitfalls

| Input | Risk | Expectation |
| --- | --- | --- |
| `"10"` in JSON integer field | Silent coercion | Reject or explicit parse per contract |
| `true` where integer expected | Python `bool` is subclass of `int` | Strict type checks |
| `null` for required field | Null dereference/bypass | Reject explicitly |
| Missing vs. empty string | Wrong default privilege/meaning | Explicit contract |
| `[]` instead of string | NoSQL/driver type confusion | Reject |
| `{}` instead of scalar | Operator/filter injection | Reject |
| Negative amount | Business integrity issue | Non-negative range |
| `NaN`/Infinity | Overflow/serialization surprises | Reject per format |
| Very long numeric string | CPU/memory work | Length cap before parsing |
| Extra nested object | Mass assignment | Closed schema/known keys |

### 7.2. Number Handling

- Distinguish integer, decimal, money, and floating-point.
- Use decimal/integer minor units for money per business policy, rather than binary floats for exact financial math.
- Bound values, digit counts, fractional precision, and sign.
- Disallow `NaN`/Infinity unless defined by contract.
- Extremely long numeric strings must be size-capped **before parsing**.
- Account for backend DB driver limits (signed 32/64-bit, decimal precision).

### 7.3. Booleans Must Not Be Inferred from Truthiness

In JavaScript, the string `"false"` is truthy. In Python, `isinstance(True, int)` is true. If an API contract expects a JSON boolean, reject strings/objects/numbers or perform explicit conversion with tests; never write `if input.is_admin` as a privilege check.

## 8. Closed Schemas and Key Management

An endpoint is dangerous when it accepts an arbitrary JSON object and spreads it into a persistence model:

```javascript
// DO NOT: client can write server-managed fields.
await users.updateOne(
  { _id: principal.userId },
  { $set: req.body }
);
```

If `req.body` contains `isAdmin`, `tenantId`, `accountBalance`, or internal flags, **mass assignment** can occur even though every field is valid JSON.

### 8.1. Explicit Field Mapping

```javascript
const ALLOWED_PROFILE_KEYS = new Set(["displayName", "locale"]);

function parseProfileUpdate(body) {
  if (
    body === null ||
    typeof body !== "object" ||
    Array.isArray(body)
  ) {
    throw new TypeError("Expected object");
  }

  for (const key of Object.keys(body)) {
    if (!ALLOWED_PROFILE_KEYS.has(key)) {
      throw new TypeError("Unsupported profile field");
    }
  }

  if (
    typeof body.displayName !== "string" ||
    body.displayName.length < 1 ||
    body.displayName.length > 80
  ) {
    throw new TypeError("Invalid displayName");
  }

  if (!["vi", "en"].includes(body.locale)) {
    throw new TypeError("Invalid locale");
  }

  return {
    displayName: body.displayName,
    locale: body.locale,
  };
}
```

**This example is a simple parser only**; production requires code-point/grapheme length semantics, Unicode policies, type-safe validation libraries, or generated DTOs where appropriate. Data returned from this function still needs user/resource authorization and output encoding.

### 8.2. Unknown Fields: Reject or Ignore?

- For security-sensitive write endpoints, **rejecting unknown keys** usually catches client bugs and mass assignment early.
- For forward-compatible protocols, there are cases that intentionally ignore unknown keys, yet an explicit policy is needed and they must never pass into downstream models.
- Never use **ignore** as an excuse to forward the raw object afterward.
- Schema evolution requires testing backward compatibility and server-controlled defaults.

### 8.3. Partial Updates

For `PATCH`:
- **Missing:** do not modify the field.
- **Present null:** clear the field or reject per contract.
- **Empty string:** a specific value, valid or invalid per contract.
- **Unauthorized field:** reject, never silently ignore.
- **Server-managed fields:** never read from the request.

Verify current state and permissions **per resource and field**, not just JSON schema.

## 9. Length, Bytes, Depth, Count, and Complexity Are Distinct Limits

A text field can be bounded by:
- UTF-8 **bytes** before decoding.
- Unicode **code points** after decoding.
- **Grapheme clusters** displayed to users.
- Number of array elements.
- Number of object keys.
- Nesting depth.
- Number of operations evaluated by a query parser.
- Returned items or pagination depth.
- CPU/memory/time/DB query cost.

### 9.1. Do Not Use One `len` Call for Every Limit

In Python, `len("é")` varies by Unicode representation: precomposed `é` is one code point; `e` + combining acute is two code points. JavaScript `length` counts UTF-16 code units; supplementary emojis take two units. Define the **length unit** clearly per business logic and test Unicode.

### 9.2. Limit at Multiple Layers

```text
Network/gateway bytes limit
  -> streaming parser cap + depth/key count
  -> schema field lengths/types
  -> business entity limits
  -> query/worker cost + time limits
  -> response/output size and rate limits
```

Gateway limits are insufficient if a small compressed file expands hugely, JSON nests deeply, a GraphQL query fans out, or a regex runs slowly on short input.

### 9.3. Do Not Create a Memory Bomb Inside the Validator

A validator that reads an entire multi-gigabyte body into RAM before checking `len(body)` runs too late. Use streaming/bounded readers, parser limits, and content decompression controls. Cap counts/depth before expensive recursive validation.

## 10. Canonicalization: One Value, Multiple Representations

Input can undergo URL decoding, Unicode normalization, HTML entity decoding, case folding, or filesystem path resolution. If validation and sink use **different interpretations**, bypasses can arise.

### 10.1. Ordering Must Be Protocol-Fixed

For example:
1. HTTP framework parses percent-encoded path/query per standard.
2. Application receives strings/bytes decoded once by the framework at a defined layer.
3. Perform a single normalization step per business policy.
4. Validate the normalized value.
5. Pass **that exact validated value** to the sink.

Do not call `decodeURIComponent` a second time “to be safer” if the framework already decoded; double decoding can turn a validated value into delimiters, operators, or path separators.

### 10.2. Unicode Normalization

- NFC, NFKC, lowercase, and locale-sensitive folds have different semantics.
- Lookup systems for usernames/emails/IDs need a **consistent normalization policy across creation, storage, reading, and comparison**.
- NFKC can merge compatibility characters and alter meaning; do not apply unthinkingly.
- Do not strip user display names to ASCII-only out of fear of injection.
- For security identifiers, contracts must define allowed charset, length, and canonical form.

### 10.3. Validated Data Followed by Raw String Reuse

```python
# DO NOT:
canonical = normalize_user_value(raw)
validate(canonical)
execute_with(raw)  # Reuses unvalidated input
```

Use a **trusted typed value** returned from the validation pipeline and never access raw input downstream.

## 11. Duplicate Parameters and Parser Ambiguity

HTTP can exhibit:
- Duplicate query keys: `sort=created&sort=total`.
- Empty and missing values.
- JSON duplicate object keys handled first-wins or last-wins depending on parser.
- Varying `Content-Type` and charsets.
- Header normalization/case folding.
- Arrays in query syntax like `filter[]=x`.
- Reverse proxy and app parsing differently.

If the gateway validates the **first value** while the app uses the **last value**, policies can be bypassed.

### 11.1. Explicit Policy for Duplicates

- For scalar fields: reject duplicate keys where appropriate.
- For multi-value fields: declare array cardinality/type and parser behavior.
- For JSON: if the protocol requires rejecting duplicate keys, use a parser supporting detection/denial; do not assume every framework rejects them by default.
- Validate the representation the application actually processes.
- Ensure gateway/edge and backend share identical parsing semantics.

### 11.2. Test Beyond the Happy Path

Test:
- Duplicate fields.
- Null/empty/missing.
- Mixed-case keys if allowed by protocol.
- Nested fields and arrays.
- `Content-Type` mismatches.
- Invalid encodings/overlong bytes.
- Form/query parsing differences.
- Truncation or request-body limits.

A test rejecting `sort=evil` does not prove `sort=created&sort=evil` is rejected if two layers pick different values.

## 12. Format Validation, Business Validation, and Authorization

A UUID-like string might not exist; an existing ID might belong to another tenant; a record in the right tenant might be in a state **disallowing edits**.

### 12.1. Three Separate Layers

1. **Syntax/type:** `orderId` has valid ID format and length.
2. **Existence/state:** Order exists and is in an operable state.
3. **Authorization:** Principal is permitted to modify that order and that field.

Layers may be ordered as needed to prevent enumeration/timing leakage, yet must be **verified independently**.

### 12.2. Do Not Trust Client-Sent `tenantId` or `role`

```javascript
// DO NOT:
const orders = await db.find({
  tenantId: req.query.tenantId,
});

// DO: verified context is the source of authority.
const tenantId = principal.verifiedTenantId;
const orders = await db.find({ tenantId });
```

Admin APIs that let operators select a target tenant need **explicit authorization** for cross-tenant actions, not merely validating `tenantId` format.

### 12.3. Cross-Field Invariants

For a booking creation request:
- `startDate < endDate`.
- Dates fall within allowed window.
- `currency` matches product/market.
- `quantity` and `unitPrice` are within limits.
- `total` is computed on the server from trusted prices, never accepted from the client.
- State transition `DRAFT → CONFIRMED` obeys business rules.
- Principal has permission to book for the resource.

A schema checking fields in isolation is insufficient when fields combine into a policy-violating business operation.

## 13. Architecture Pattern: Parse Once, Pass Typed Objects Across Services

A common mistake is validating at the controller while downstream services still receive intact `req.body` or read raw query params when building SQL. Having a `validateInput()` function does not prove every call path uses its output.

### 13.1. Target Design

```mermaid
flowchart TD
    A["Untrusted HTTP/API/Event Input"] --> B["Bounded protocol parser"]
    B --> C["Strict schema + normalization policy"]
    C --> D{"Valid?"}
    D -->|"No"| E["Safe 400/422, no side effects"]
    D -->|"Yes"| F["Immutable typed command / DTO"]
    F --> G["Verified principal + resource authorization"]
    G --> H{"Authorized?"}
    H -->|"No"| I["Safe 403/404, no action"]
    H -->|"Yes"| J["Business operation"]
    J --> K["Parameterized SQL / safe CLI / parser API"]
    K --> L["Context-aware output encoding"]
    M["Audit + budgets"] --- C
    M --- J
```

Key points:
- Raw transport data **never** flows directly into queries/string templates.
- Validated typed commands flow to the business layer.
- Authorization relies on trusted principal and resource identities.
- When rejecting input, create no DB writes, queue jobs, or external API calls.
- Resource limits apply at both parser and sink.
- Do not use validation to “cleanse” untrusted data and then trust it across every output context.

### 13.2. Python Standard Library: Strict DTO Parsing

The example below uses `dataclass` to illustrate a reporting API. It is web-framework agnostic; HTTP adapters must separately enforce byte limits, strict JSON parsing, and identity verification.

```python
from dataclasses import dataclass
from typing import Any

ALLOWED_SORTS = {
    "created": "created_at",
    "amount": "total_amount",
}
ALLOWED_STATUSES = {"DRAFT", "PAID", "CANCELLED"}


class InvalidRequest(ValueError):
    pass


@dataclass(frozen=True)
class ReportQuery:
    status: str
    sort_column: str
    page_size: int


def parse_report_query(body: Any) -> ReportQuery:
    if type(body) is not dict:
        raise InvalidRequest("Expected JSON object")

    expected = {"status", "sort", "pageSize"}
    if set(body) != expected:
        raise InvalidRequest("Missing or unknown fields")

    status = body["status"]
    sort_key = body["sort"]
    page_size = body["pageSize"]

    if type(status) is not str or status not in ALLOWED_STATUSES:
        raise InvalidRequest("Invalid status")

    if type(sort_key) is not str or sort_key not in ALLOWED_SORTS:
        raise InvalidRequest("Invalid sort")

    # type(x) is int prevents True from being accepted as an integer.
    if type(page_size) is not int or not 1 <= page_size <= 100:
        raise InvalidRequest("Invalid pageSize")

    return ReportQuery(
        status=status,
        sort_column=ALLOWED_SORTS[sort_key],
        page_size=page_size,
    )
```

`ReportQuery` is immutable at the dataclass field-assignment level, though Python is not an automatic capability security boundary. What helps is that the business interface accepts only **parsed values**, with no need to inspect raw JSON.

### 13.3. Do Not Let Business Code Receive Two Input Sources

```python
# DO NOT:
def list_reports(raw_body, validated_query):
    # Despite validated_query being available, raw_body is still used.
    sql = "SELECT id FROM reports ORDER BY " + raw_body["sort"]
```

Design instead:
- Controller produces `ReportQuery` or returns a safe validation error.
- Service accepts `ReportQuery` and verified principal.
- Repository accepts trusted order column literal and bound scalar values.
- Tests verify no alternate overload accepts raw objects outside policy.

## 14. Reject-Before-Side-Effect: Defining Practical PASS Criteria

“Validated server-side” requires **evidence that invalid input performs no forbidden operations**, not merely observing HTTP 400.

### 14.1. Side Effects to Monitor

- DB writes or sensitive reads.
- External HTTP requests and webhook deliveries.
- Message queue publishing.
- File/object uploads/downloads.
- Emails/SMS sent to real recipients.
- Calls to subprocesses or template compilers.
- Changes to permissions, tokens, or roles.
- Billing/financial operations.
- Cache invalidation/poisoning.
- Worker jobs and retries.

### 14.2. Test Case Patterns

| Invalid Input | Expected Server Response | Additional Evidence |
| --- | --- | --- |
| Unknown `sort` | 400/422 per contract | DB query builder never receives raw sort |
| JSON object instead of scalar | 400/422 | NoSQL driver never invoked |
| `pageSize=-1` | 400/422 | No expensive query executed |
| Client sends `isAdmin=true` | Reject field | User role unchanged |
| Tenant B resource ID | 403 or 404 per policy | No read/write of tenant B data |
| XML DTD outside policy | Safe parser rejects | No external fetch/file read |
| Unsupported file type | Reject before processing | Converter not run |
| Unapproved outbound URL | Reject | No network call |
| Tool args outside schema | Tool policy denies | Tool not executed |
| Duplicate scalar parameter | Reject per policy | No parser ambiguity |

Note that 403/404 are authorization failures, not merely validation. Endpoints may return different codes per privacy/design contracts; what matters is **invariant behavior and zero unintended side effects**.

### 14.3. “Reject” Must Be Stable

- Clear, consistent error codes.
- No raw SQL/query text/stack traces.
- No unencoded reflection of input into HTML/headers/logs.
- No automatic retries of invalid requests.
- Invalid requests must not enter background jobs.
- Schema errors must not count toward dependency health and trip circuit breakers.

## 15. SQL Injection: Validation Does Not Replace Parameterization

SQL injection occurs when untrusted input is concatenated into SQL source. Even after input passes validation, **values must still be bound** as data using the appropriate driver/query API.

### 15.1. Repository Receiving a Typed Query Example

```python
def list_reports(conn, principal, parsed: ReportQuery):
    # principal.verified_tenant_id is verified at the auth layer.
    query = (
        "SELECT id, created_at, total_amount "
        "FROM reports "
        "WHERE tenant_id = ? AND status = ? "
        "ORDER BY " + parsed.sort_column + " "
        "LIMIT ?"
    )

    cursor = conn.execute(
        query,
        (
            principal.verified_tenant_id,
            parsed.status,
            parsed.page_size,
        ),
    )
    return cursor.fetchall()
```

The `?` SQL placeholders follow **SQLite DB-API**; PostgreSQL/MySQL/SQL Server drivers use different syntax. Never manually splice bound values into SQL strings. `sort_column` is solely one of two server-mapped trusted literals; if columns vary in sensitivity, check **field authorization**.

### 15.2. Validation Layers to Separate

- Schema: are `sort` and `pageSize` valid?
- Query construction: are `status`, `tenantId`, and `limit` bound?
- Structural allowlist: do `ORDER BY`, `ASC/DESC`, and table/view names come from trusted mappings?
- Authorization: are tenant and record/column scopes right?
- Resource control: `LIMIT`, query timeout, pagination, index/scan budget?
- Output: is data serialized/encoded and keyed in cache properly?

### 15.3. Stored Procedures or ORMs Still Have Escape Hatches

An ORM does not automatically rescue a code path using raw `text(...)`/`nativeQuery(...)` with string concatenation. Stored procedures can invoke dynamic SQL internally. Review **where SQL is actually built**, not just controller validation and library names.

### 15.4. Valid Search Syntax Is Not Automatically Safe

If the business intentionally provides a DSL/query feature, define grammar, field capabilities, and complexity limits. Blocking all quotes can break legitimate data; allowing raw query strings without policy is dangerous. Combine structured parsers, AST allowlists, and resource budgets.

## 16. NoSQL Injection: Types and Operator Keys Are Mandatory Surfaces

A JSON object is not mere data when passed into MongoDB query filters, search DSLs, or aggregation pipelines. Clients can alter operators/projections/lookup semantics if the app forwards raw objects to the driver.

### 16.1. Unacceptable Pattern

```javascript
// DO NOT:
const result = await db.collection("orders")
  .find(req.body.filter)
  .toArray();
```

A schema check `typeof filter === "object"` is insufficient: that object may contain keys/operators disallowed by business rules.

### 16.2. Safer Direction

```javascript
const VALID_STATES = new Set(["NEW", "PAID", "CANCELLED"]);

function parseState(body) {
  if (
    body === null ||
    typeof body !== "object" ||
    Array.isArray(body) ||
    Object.keys(body).length !== 1 ||
    !Object.hasOwn(body, "status") ||
    typeof body.status !== "string" ||
    !VALID_STATES.has(body.status)
  ) {
    throw new TypeError("Invalid filter");
  }
  return body.status;
}

async function findOrders(db, body, principal) {
  const status = parseState(body);
  return db.collection("orders")
    .find({
      tenantId: principal.verifiedTenantId,
      status: { $eq: status },
    })
    .limit(50)
    .toArray();
}
```

Here business rules permit only one scalar status; the server sets `$eq` and the tenant predicate. If multiple filter operators are needed, build a **typed AST** and allowlist operations instead of exposing raw JSON queries.

### 16.3. Evidence Needed in Production Review

- Scalars reject JSON arrays/objects.
- Unknown `$...` operators never reach the DB.
- Tenant scope cannot be overwritten when merging filters.
- Projection/aggregation/cursor/cost limits are explicit.
- Tests cover nested fields and type confusion.
- DB query instrumentation confirms generated filters contain only allowed operators.
- Pagination enforces max results and concurrency controls.
- Sensitive fields have separate permission checks.

## 17. OS Command and Argument Injection: Validate Against the CLI Contract

A backend may invoke an image converter, PDF engine, archive tool, or system CLI. Server-side validation must ensure:
- Binary/executable is fixed or allowlisted.
- Operations/formats/flags come from server-managed enums.
- Filenames/paths are server-generated or canonicalized and scope-checked.
- Data input cannot turn into shell syntax.
- Arguments pass as an array, never building a shell string.
- Input cannot become CLI options outside policy.
- Limits on bytes, CPU, wall time, stdout/stderr, filesystem, and network.

### 17.1. Unsafe Pattern

```python
# DO NOT:
import os

def convert(user_filename):
    os.system("image-converter " + user_filename + " output.png")
```

A validator checking only the `.png` extension fails to address shell-interpreted characters, traversal, or CLI flag injection.

### 17.2. Safer Direction

```python
import subprocess
from pathlib import Path

ALLOWED_FORMATS = {"png", "webp"}

def convert_owned_file(server_input: Path, server_output: Path, fmt: str):
    if type(fmt) is not str or fmt not in ALLOWED_FORMATS:
        raise ValueError("Unsupported format")

    # server_input/server_output must originate from a
    # server-owned isolated workspace and be validated beforehand.
    return subprocess.run(
        [
            "/usr/local/bin/image-converter",
            "--input", str(server_input),
            "--output", str(server_output),
            "--format", fmt,
        ],
        shell=False,
        check=True,
        timeout=10,
        capture_output=True,
    )
```

This example assumes the CLI supports those flags; it does not represent a real tool. Production also requires max output bytes, process kill, resource limits, error redaction, and path/symlink checks. `shell=False` avoids one class of shell interpolation, yet **does not inherently stop CLI option injection** if raw user values can be parsed as flags.

### 17.3. Pre-Production Tests

- Formats outside allowlist rejected **before spawning**.
- Client filenames never used directly as paths or trusted argv.
- Stub executable logs exact `argv` and never invokes a shell.
- Inputs with spaces, Unicode, or option-like strings do not break the contract.
- Unsupported files are never opened.
- Converter timeouts trigger cleanup; no temp files escape scope.
- Valid conversions still succeed.

## 18. LDAP and XPath/XQuery: Validation Must Match Grammar

### 18.1. LDAP Filters Differ from LDAP DNs

A `username` can be a valid search value while containing special LDAP filter characters. Require:
- Code-managed field/attribute names.
- Business-appropriate format/length validation.
- **LDAP filter value escaping** per library/protocol, or an equivalent safe API.
- Never substitute LDAP DN escaping for filter escaping.
- Directory results have size/time limits and authorization.

```python
# DO NOT: raw user input concatenated into LDAP filter.
ldap_filter = "(uid=" + username + ")"
```

An allowlist should not ban legitimate name characters merely to avoid syntax injection when the API provides context-appropriate escaping.

### 18.2. XPath Variables

```python
# DO NOT:
expression = "//user[@id='" + supplied_id + "']"

# DO when using a library supporting bound XPath variables:
matches = root.xpath(
    ".//user[@id = $wanted]",
    wanted=supplied_id,
)
```

The second sample illustrates `lxml`'s API; not every XPath engine supports the same signature. XML entity escaping **does not replace XPath variable binding**. If users are allowed to define arbitrary XPath, a separate grammar/capability/complexity policy is needed.

### 18.3. Selector-Specific Validation

- Select entities/attributes from approved fields.
- Cap selector length, nesting, and result count.
- Prevent queries from bypassing tenant/authorization.
- Reject unknown operators/functions.
- Do not compile client-sent raw XQuery/LDAP filters when business logic only needs ID lookups.
- Test against the real driver/parser dialect.

## 19. Template and Expression Injection: Control Who Chooses *Template Source*

In template engines, the core distinction is:
- **Template source:** control language that gets compiled.
- **Template variables:** data rendered into trusted source.

### 19.1. Risky Pattern

```python
# DO NOT if the user lacks permission to author templates:
from jinja2 import Environment

tpl = Environment().from_string(user_text)
html = tpl.render(profile=profile_data)
```

A validator checking “text under 500 characters” does not make template source safe; 500 characters can still hold expression syntax depending on the engine.

### 19.2. Safer Pattern

```python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("trusted_templates"),
    autoescape=select_autoescape(["html", "xml"]),
)

tpl = env.get_template("profile.html")
html = tpl.render(display_name=user_text)
```

- Template name/source is chosen by the server, never an untrusted string.
- `user_text` enters variable data.
- HTML output context is encoded, and embedding into JavaScript/CSS/URL requires corresponding controls.
- Do not pass unnecessary secrets or privileged objects into template context.
- Do not treat a template engine's sandbox as an absolute security boundary for arbitrary user template source.

### 19.3. If Business Logic Allows Writing Expressions

An analytics/rules engine where users define formulas is a separate feature. It needs:
- Parser/AST with operator/function allowlist.
- Typed operands and allowed field references.
- Bounded cost/time/recursion.
- No reflection/object/property access outside policy.
- Role/resource authorization.
- Tests on exact interpreter version and deep nesting.

Never use `eval`/`Function`/raw compilation on untrusted data as a generic “validator”.

## 20. HTML/XSS and Rich Text: Server-Side Validation Does Not Replace Output Encoding

Data with markup-like characters can be valid in names, descriptions, or notes. Rejecting all `<` characters can break valid data while still failing to secure other output contexts.

### 20.1. Plain Text

If the domain contract is plain text:
- Validate type, length, Unicode, and business constraints.
- Store the valid data verbatim.
- When rendering in HTML text context, use framework autoescaping or DOM `textContent`.
- When used in attributes, URLs, JS literals, or CSS, apply context-specific encoding/policy.

### 20.2. Rich HTML

If rich text is permitted:
- Use a reviewed HTML sanitizer with allowlists for tags/attributes/URL schemes.
- Disallow event-handler attributes, dangerous URL schemes, and unsafe embeds.
- Verify sanitizer placement before HTML sinks and re-sanitize if contracts require when content crosses environments.
- Use Trusted Types/CSP where appropriate as defense in depth.
- Inspect the actual browser DOM, not just the response string.
- Never treat any HTML parser/sanitizer as a substitute for resource/tenant authorization.

### 20.3. Stored XSS Is a Read-Time Issue

A note validated to 500 characters and saved via parameterized INSERT can still cause stored XSS if an admin dashboard uses `innerHTML`. Thus a production checklist must verify **read/render paths**, not just write APIs.

### 20.4. URL Data in Output

A URL string can be syntactically valid yet disallowed:
- Permit only approved schemes (typically `https`) per business rules.
- Account for protocol-relative URLs, redirects, and canonical hostnames.
- Do not treat percent-encoding alone as a destination policy.
- Avoid putting raw URLs into `href`, `src`, or CSS `url()` when scheme/destination is invalid.
- For server-side fetches, apply SSRF/egress/network checks alongside URL validation.

## 21. XML/XXE, CSV, and Document Uploads: Parser Security

### 21.1. XML Input

An XML document can be syntactically valid while using features the app does not need:
- DTDs.
- External entities.
- External schemas.
- XInclude.
- Deep nesting/entity expansion.
- Oversized text/attribute values.

The server must enforce:
- XML parser configuration disabling unneeded external features.
- Input byte/depth/entity limits.
- Explicit schema/namespace rules.
- No arbitrary network/file loading.
- Parser version regression tests.
- Worker sandbox/least privilege.

**Validating XML against XSD alone does not stop XXE or resource exhaustion** if the parser loads resources before or during schema validation.

### 21.2. CSV Import and Spreadsheet Formulas

CSV import:
- Verify encoding, delimiter/quoting, row/column counts, column types, duplicate headers, and cardinality.
- Never concatenate cell values into SQL/OS commands.
- When exporting to spreadsheets, assess **formula injection** for the target spreadsheet product/context; standard CSV quoting does not ensure cells will not be evaluated as formulas.
- Limit file size/rows and reject malformed files before committing.

### 21.3. Multipart Upload

File upload must distinguish:
- Client filename: **untrusted metadata**, never used directly as a filesystem path.
- Declared `Content-Type`: easily spoofed.
- Magic bytes/format parser: must be checked per actual processing, though magic bytes alone do not prove content is benign.
- Compressed archives: ratio/entry count/path traversal/symlinks.
- XML/PDF/image converters: sandboxes, time/memory/output quotas.
- Object storage ACLs and tenant ownership.

Do not merely check `.pdf` or `.xml` extensions and feed files straight into privileged parsers.

## 22. Paths, Filesystems, and Resource Identifiers

A syntactically valid path can still point outside allowed directories via:
- `..` segments.
- Symlinks.
- Absolute paths.
- Percent/double decoding.
- Unicode/case behavior.
- Windows/Unix separator differences.
- Archive extraction paths.
- Races between path validation and file open.

### 22.1. Operation-Specific Controls

- Prefer **server-generated object ID → trusted storage key** over raw paths.
- If relative paths are required, allow only a narrow purpose-built grammar and reject separators when unneeded.
- Resolve/canonicalize per target filesystem; verify proper containment.
- Where symlink/TOCTOU risks apply, use OS APIs based on directory handles/open flags (e.g., no-follow and open-relative semantics), not string-prefix comparisons alone.
- Least-privilege filesystem mounts.
- Verify the authenticated principal has permission on the object/path.

### 22.2. Path Validation Is Not Authorization

`/tenant-B/invoice.pdf` may reside inside an approved root without traversal, yet tenant A still cannot read it. Resource ownership checks are required after resolving the ID to a trusted record.

## 23. GraphQL: Schema Is Insufficient If Resolvers Build Interpreter Expressions

GraphQL has a typed schema, yet an operation can:
- Accept custom JSON scalars or raw filters.
- Allow aliases/deep nesting that explode cost.
- Invoke resolvers reading databases/search via raw concatenation.
- Return out-of-scope fields.
- Expose mutations with side effects.

### 23.1. Production Checks for GraphQL

- Query document parser/validation and typed variables.
- Strict parsers/length/value rules for custom scalars.
- Business-appropriate max query depth, aliases, cost, and breadth.
- Operation/field-level authorization.
- Resolvers must not pass args directly into SQL/NoSQL/XPath/OS syntax.
- Pagination and result-size limits.
- Bounds on nested input lists and default values.
- Authz, quotas, and message validation on WebSocket subscriptions too.
- Check `errors` in GraphQL bodies even when HTTP status is 200.
- Reject query complexity violations **before resolver fan-out**.

### 23.2. Variables Differ from Downstream Binding

```graphql
query Search($term: String!) {
  search(term: $term) {
    id
    title
  }
}
```

Using `$term` avoids concatenating untrusted text into GraphQL document source. Yet the resolver still must use parameterized SQL or typed search APIs; schema `String!` does not ensure injection safety in downstream query grammars.

## 24. Webhooks and Service-to-Service: Sender Auth Differs from Content Validation

A validly signed webhook can still contain:
- Malformed JSON.
- Unsupported event types.
- Unexpected nested objects.
- Oversized values.
- Unknown tenant/resource IDs.
- Replayed events.
- Fields mismatching the current schema version.

### 24.1. Reliable Webhook Processing Flow

1. Enforce max raw-body bytes and supported media types.
2. Verify provider signature/MAC over **raw bytes**, timestamp, and endpoint policy (before normalization alters content).
3. Check replay window/dedupe event ID per provider contract.
4. Perform bounded payload parsing.
5. Validate event schema/version, types, lengths, and enums.
6. Resolve tenant/account mapping from trusted integration config.
7. Verify resource ownership, state transitions, and idempotency.
8. Only then publish jobs or mutate DB.
9. Record safe audit events without logging raw secrets/payloads.
10. Reject/ack/retry per provider contract and tested failure modes.

**Signatures verify only protocol-level origin/integrity**, not that business fields are valid or that the sender may modify a specific resource.

### 24.2. Internal Services Must Not Rely on “Came From an Internal IP”

- mTLS/service identity can verify origin.
- Schema/version and semantic validation still apply.
- Trusted principal/service role differs from untrusted data embedded in messages.
- When multiple producers share a queue, consumers must verify subject/producer and event contract.
- Never let clients set `sourceService="trusted"` to bypass policy.

## 25. Queues, Background Jobs, and Second-Order Injection

An HTTP controller may validate before enqueueing, yet workers consume:
- Old messages predating schema upgrades.
- Messages produced by another producer.
- Records modified by admin tools or DB migrations.
- Retried/delayed events.
- DLQ replays.
- Saved report filters from earlier versions.

### 25.1. Validate at the Consumer Boundary

Workers should:
- Verify message schema/version, required keys/types/sizes.
- Enforce tenant/resource authorization or trusted service capabilities.
- Reject unsupported operations/unknown parameters.
- Use typed commands; never turn raw payloads into SQL/CLI/template syntax.
- Check idempotency and state transitions.
- Enforce bounded queue retries/backoff/dead-letter policies.
- Record structured errors without raw secrets.
- Run under scoped service accounts.

### 25.2. Do Not Trust “Validated on DB Write”

Validation for **saving a report** may allow storing a descriptive filter text. When the worker **runs the report**, that text must not automatically become raw SQL source without an approved grammar/typed query builder. **Time-of-use validation** is essential whenever data is reused in a new sink.

### 25.3. Schema Evolution

A v2 worker reading v1 messages needs explicit upgrade/compatibility handlers or reject + DLQ per policy. Never let a missing `tenantId` default to “all tenants” or a missing `limit` become an unlimited export.

## 26. Prompt Injection and LLM Tool Arguments: Server-Side Enforcement Lives Outside the Prompt

A prompt can instruct a model to “only accept safe URLs” or “never read unauthorized documents”. Yet model output is not a security boundary that can replace **server-side tool authorization**.

### 26.1. Data Flow

```mermaid
flowchart TD
    A["User + retrieved untrusted content"] --> B["LLM proposes tool action"]
    B --> C["Server tool schema validator"]
    C --> D["Authenticated principal + task capability"]
    D --> E{"Authorized resource / operation?"}
    E -->|"No"| F["Deny + audit"]
    E -->|"Yes"| G["Quota / deadline / approval"]
    G --> H["Trusted tool adapter"]
    H --> I["DB / approved outbound provider"]
    J["No arbitrary URL, command, SQL"] --- H
```

### 26.2. Mandatory Checks

- Tool names from an allowlist scoped to task/principal.
- Typed argument schemas, closed keys, bounded strings/lists.
- Resource IDs mapped to current tenant and permissions.
- No arbitrary SQL/OS commands/HTTP destinations from model text.
- High-impact actions require approval per policy.
- Max tool calls, steps, tokens, bytes, cost, concurrency.
- Idempotency for side-effecting tools.
- Trusted instructions/authorization never taken from retrieved documents.
- Tool responses are also untrusted inputs to subsequent sinks.
- Keep unnecessary secrets out of prompts/contexts.

### 26.3. Tests Must Inspect Actual Tool Calls

A model replying “I will not send the data” does not prove guards enforce policy; likewise, a model claiming “sent” does not prove side effects. Use **tool adapter audits with synthetic data** to verify unauthorized tool attempts are denied **before execution**.

## 27. HTTP Framing, Parser Options, and Gateway–Backend Discrepancies

An API request traverses several layers before a validator sees data: CDN, reverse proxy, gateway, framework/router, multipart/JSON parser, and finally the handler. Layers may disagree on:
- Request framing (`Content-Length`, chunked encoding).
- Percent decoding and path normalization.
- `Content-Type`, charset, and multipart boundaries.
- Duplicate headers, query keys, and JSON object keys.
- Decompression and request body size.
- Trusted forwarding headers/host routing.
- HTTP method overrides and legacy routes.

### 27.1. Mandatory Criteria

1. Allow only HTTP methods/media types defined for the route.
2. Apply body byte limits **before** buffering/parsing the entire body.
3. Bound JSON/object depth and element counts.
4. Enforce clear policies on duplicate query fields.
5. Ensure proxy and backend do not interpret one request two ways.
6. Client-supplied `X-Forwarded-*`, tenant/role headers are untrusted unless stripped/set by a controlled proxy.
7. Routes bypassing the gateway must enforce equivalent validation.
8. Parser errors must be reported safely with zero side effects.
9. If request decompression is enabled, enforce post-decompression ratio/size/time limits.
10. Run contract tests against actual server/framework configs.

These are **transport parsing** issues. JSON Schema alone does not stop request smuggling or parser differentials at the HTTP boundary; gateway/backend compatibility requires separate review.

### 27.2. Python Example: Reject Duplicate JSON Keys

Some parsers silently keep one value when an object has duplicate keys. If the contract requires rejection, the parser must enforce it:

```python
import json


class InvalidJSON(ValueError):
    pass


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidJSON("Duplicate key")
        result[key] = value
    return result


def reject_non_json_constant(value):
    # NaN / Infinity / -Infinity tokens are disallowed.
    raise InvalidJSON("Non-standard constant")


def parse_bounded_json(body: bytes):
    if type(body) is not bytes or len(body) > 64 * 1024:
        raise InvalidJSON("Invalid body type or length")

    try:
        return json.loads(
            body,
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_non_json_constant,
        )
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise InvalidJSON("Malformed JSON") from exc
```

**Limitations:** This snippet lacks a streaming reader before `body` sits in RAM; it does not yet enforce nesting depth, key/item counts, decimal precision, schema, or tenant authorization. Production must enforce body caps at the socket/gateway, parser limits, and subsequent DTO validation. Use parse options matching the deployed release/framework.

## 28. Positive Tests and Negative Tests Are Two Halves of Evidence

A validator returning 400 for **every** input could hide a broken feature. Production sign-off requires both:
- **Positive:** Valid values, Unicode, valid business states, allowed boundaries, and same-tenant data still work.
- **Negative:** Wrong types, nulls, missing/unknown keys, duplicate parameters, invalid ranges/enums, and unauthorized fields/resources are rejected.
- **Side effects:** Invalid inputs trigger no DB writes, subprocesses, workers, webhooks, or exports.
- **Parser semantics:** Validated values are never used as raw SQL, shell, XPath, or template source.
- **Availability:** Bounded parsing and resource consumption.
- **Coverage:** Same operation across REST, GraphQL, workers, webhooks, and legacy routes cannot bypass checks.

### 28.1. Test Matrix for a Report API

| Test Case | Expected | Evidence |
| --- | --- | --- |
| `sort=created` | Accept | Trusted column mapping |
| `sort=amount` | Accept if field authorized | Field-level authz |
| `sort=unknown` | Reject | No DB call |
| `sort={}` / `sort=[]` | Reject | Strict type |
| `pageSize=0` | Reject | Range |
| `pageSize=101` when max 100 | Reject | Range |
| `pageSize="20"` in strict JSON | Reject | No implicit coercion |
| `pageSize=true` | Reject | Boolean is not integer |
| Unknown `tenantId` in body | Reject | No mass assignment |
| Duplicate query `sort` | Reject per policy | Same gateway/app semantics |
| Malformed JSON | Reject | No side effects |
| Overlarge/nested JSON | Reject within budget | No excessive allocation |
| Valid value `O'Connor` in filter | Accept if business allows | Bound parameter |
| Tenant A accesses record B | Deny | Verified principal + record ownership |
| Saved report filter from queue | Revalidate | No raw dynamic SQL |
| GraphQL resolver calls same service | Same controls | Authenticated operation coverage |
| Repeated invalid client requests | Reject safely | Does not poison DB circuit breaker |

### 28.2. HTTP 400 Is Not Automatic Evidence

If a WAF/gateway returns 400, backend validation has not been tested. If a DB constraint throws an error that a handler maps to 400, input already reached the sink. For critical negative tests, observe **the validator's decision and absence of downstream side effects**, not just the HTTP status.

## 29. Unit Test: Reject-Before-Side-Effect

The example below uses `parse_report_query` from Section 13 with a fake repository. No DB connection is needed:

```python
import unittest


class FakeRepository:
    def __init__(self):
        self.calls = []

    def list_reports(self, parsed_query, principal):
        self.calls.append((parsed_query, principal))
        return [{"id": "synthetic-report"}]


class TestPrincipal:
    def __init__(self, tenant_id):
        self.verified_tenant_id = tenant_id


def report_handler(body, principal, repository):
    typed = parse_report_query(body)
    # Authn/authz in real apps must be enforced separately.
    return repository.list_reports(typed, principal)


class ReportValidationTests(unittest.TestCase):
    def setUp(self):
        self.repo = FakeRepository()
        self.principal = TestPrincipal("tenant-A")

    def test_valid(self):
        result = report_handler(
            {"status": "PAID", "sort": "created", "pageSize": 10},
            self.principal,
            self.repo,
        )
        self.assertEqual(result[0]["id"], "synthetic-report")
        self.assertEqual(len(self.repo.calls), 1)
        self.assertEqual(
            self.repo.calls[0][0].sort_column,
            "created_at",
        )

    def test_unknown_sort_rejected_before_repo(self):
        with self.assertRaises(InvalidRequest):
            report_handler(
                {"status": "PAID", "sort": "raw-fragment", "pageSize": 10},
                self.principal,
                self.repo,
            )
        self.assertEqual(self.repo.calls, [])

    def test_object_type_rejected_before_repo(self):
        with self.assertRaises(InvalidRequest):
            report_handler(
                {"status": "PAID", "sort": {}, "pageSize": 10},
                self.principal,
                self.repo,
            )
        self.assertEqual(self.repo.calls, [])

    def test_bool_is_not_integer(self):
        with self.assertRaises(InvalidRequest):
            report_handler(
                {"status": "PAID", "sort": "created", "pageSize": True},
                self.principal,
                self.repo,
            )
        self.assertEqual(self.repo.calls, [])

    def test_client_tenant_cannot_be_assigned(self):
        with self.assertRaises(InvalidRequest):
            report_handler(
                {
                    "status": "PAID",
                    "sort": "created",
                    "pageSize": 10,
                    "tenantId": "tenant-B",
                },
                self.principal,
                self.repo,
            )
        self.assertEqual(self.repo.calls, [])


if __name__ == "__main__":
    unittest.main()
```

### 29.1. Limitations to Document in the Report

- Fake repository does not prove the DB driver uses bind params.
- Fake principal does not verify the source of authenticated identity.
- No gateway/JSON parser/duplicate-key semantics.
- Does not check actual query cost/pagination/row access.
- Does not check fallbacks/workers/GraphQL/legacy routes.
- Tests were not run against the deployed artifact.

Unit tests are therefore **one form of evidence**, not full production certification.

## 30. Integration Tests: Parser, DB, and Authorization Must All PASS

A test environment should include:
- Actual framework/parser versions.
- Matching driver/dialect/DB schema/grants.
- Synthetic users across two tenants and multiple roles.
- Mock external payment/email/webhook/LLM tool adapters.
- Body size/charset/normalization configs matching release.
- Limited resources to test timeouts and rejections.
- Structured test telemetry and cleanup.

### 30.1. Evidence by Sink

**SQL/NoSQL:** generated query/filter contains only approved structure; values are bound, tenant predicate remains intact, results are paginated. **OS:** stub `argv` receives no unknown options and never invokes a shell; invalid paths spawn no subprocesses. **XML/XXE:** synthetic external-reference fixture is rejected with no local fake callbacks. **XSS:** browser/test DOM does not interpret plain text as active HTML; rich HTML is sanitized per policy. **Templates:** user text is never compiled as source. **LLM tools:** tool policy rejects unauthorized operations before adapter execution.

### 30.2. Bounded Resource Tests

Tests for large files, deep JSON, regex complexity, or GraphQL query cost must have per-test hard limits, isolated environments, and stop controls. Never run destructive SQL payloads, XML bombs, or unbounded ReDoS against production or third parties.

### 30.3. Regression from Historical Bugs

A proper bug fix requires:
1. Minimal synthetic reproduction of the bug.
2. Negative test blocked by the validator.
3. Positive test showing valid data still works.
4. Sink-level test confirming data does not become syntax.
5. Tenant/role tests confirming no privilege escalation.
6. Test run against exact release artifact and dependency versions.
7. Links to finding/PR/release.

## 31. Targeted Property-Based and Fuzz Tests

Manual test suites easily miss input combinations, especially with nested JSON, Unicode, parser disagreements, or API versions.

### 31.1. Properties to Test

- **Determinism:** Identical normalized inputs yield identical typed commands.
- **Reject invalid before side effect:** Out-of-contract inputs never invoke repositories/tools.
- **Closed structure:** Unknown keys/operators never appear in the query AST.
- **Canonicalization idempotence:** Defined normalization does not change when applied repeatedly.
- **Tenant isolation:** Requests from A never return B's records.
- **Bounded resources:** In-policy input sizes never cause unbounded CPU/memory use.
- **Schema versioning:** Legacy messages are deliberately migrated or rejected.
- **Output context:** Text renders literally, never becoming executable markup.

### 31.2. DAST/Probes Should Match the Parser

A single quote test does not prove NoSQL operator injection, XPath grammar, or argument injection were checked. Use parser-specific generators and contract oracles; run DAST only against **authorized targets**, using test data/credentials and rate/resource caps.

### 31.3. Do Not Turn Fuzzing Into a DoS

Cap test cases, depth, body bytes, concurrency, duration, and memory; use controlled fake dependencies. High-cost payloads must never be sent to production to “verify”.

## 32. Multi-Layer Evidence: Code Review, SAST, DAST, and Tests

| Method | Can Support | Limitations |
| --- | --- | --- |
| Unit tests | Strict schema/type/semantic invariants | Does not prove deployed HTTP/DB behavior |
| Integration tests | Parser+driver+authz+worker contracts | Cannot cover every request path |
| Code review | Raw concatenation, missing validation paths | Cannot prove runtime config alone |
| SAST | Source→sink patterns | Dynamic flows/unknown frameworks |
| DAST | Runtime responses on reachable endpoints | May miss auth/async/hidden endpoints |
| Fuzz/property testing | Boundary combinations | Needs oracles and safety budgets |
| API contract tests | Version/schema compatibility | Does not protect sinks alone |
| Gateway tests | Framing/body/auth routing | Does not cover internal/worker bypass |
| Monitoring | Runtime rejections and side effects | Silence does not prove no bypass |
| Threat model | Finds missing trust boundaries | Does not replace implementation tests |

### 32.1. Do Not Treat “0 DAST Alerts” as PASS

If the scanner only sees the login page, or a WAF blocks probes before the backend, the server validator for authenticated operations remains untested. If a worker only runs from a queue or stored records, an HTTP crawler cannot prove coverage.

### 32.2. Minimum Required Evidence

- Operation/route inventory and trusted sources.
- Validation contract/schema version.
- Passing unit/integration tests.
- Side-effect assertions.
- Parameterization/authorization/output review.
- Deployed build/config matching the tested artifact.
- Owner/security review and known gaps.

## 33. Code Review Along Source→Validator→Sink

Code reading workflow:
1. List input sources for the operation.
2. Identify transport parser and schema.
3. Identify normalization/type coercion.
4. Check whether the validator runs before the business operation.
5. Check whether the handler continues using raw values.
6. Check entity/field/tenant authorization.
7. Check query builder/CLI/template/HTML sinks.
8. Check output encoding and file/network destinations.
9. Check time/size/cost budgets.
10. Search for alternate routes/workers/direct service methods that bypass checks.
11. Cross-check unit/integration tests against actual code paths.
12. Verify deployed configs/feature flags.

### 33.1. Code Smells to Investigate

```javascript
Object.assign(model, req.body);
await orders.find(req.body.filter);
const sql = "ORDER BY " + req.query.sort;
eval(req.body.rule);
renderTemplateFromString(req.body.template);
exec("converter " + req.body.filename);
const tenant = req.headers["x-tenant-id"];
node.innerHTML = rawContent;
```

Each line may belong to a different feature. Do not declare all of them exploitable without checking trust origin, parser, authorization, dataflow, and semantics. Yet they are clear signals warranting careful pre-release review.

### 33.2. Adding a New Field Can Open a Bypass

When a PR adds `filter.sortBy` or `adminNoteHtml`:
- Update schemas/capabilities.
- Verify owner/column/field authorization.
- Update typed builder/renderer policies.
- Update positive/negative tests.
- Check GraphQL/worker/legacy clients.
- Update API docs and observability categories.
- Review backward compatibility and migration.
- Test failure modes/over-budget cases.

## 34. Release Gate: PASS, FAIL, INCOMPLETE, WAIVED

A release gate should clearly distinguish:
- **PASS:** Mandatory invariants in scope are proven.
- **FAIL:** A bypass path exists or tests fail.
- **INCOMPLETE:** Tool/test did not run, login/coverage is missing, or artifact mismatches.
- **NOT_APPLICABLE:** No relevant input category exists, with rationale and owner.
- **WAIVED:** Exception with owner, risk acceptance, expiry, and compensating controls.

### 34.1. Example Record

```yaml
# Governance illustration, not a CI tool config.
release_id: example-release-42
control: validate_server_side
owner: application-security
coverage:
  - report_api
  - import_worker
  - tool_adapter
evidence:
  schema_unit_tests: passed
  sink_integration_tests: passed
  multi_tenant_authorization_tests: passed
  negative_side_effect_tests: passed
  deployed_artifact_verified: pending
decision: incomplete
review_required: true
```

A YAML report merely stating “passed” does not prove tests actually ran; link pipeline artifacts, test versions, commit/digest, and reviewer.

### 34.2. Do Not Grant Secrets to Untrusted CI Code

PRs from untrusted forks should not receive production tokens or privileged staging accounts for DAST. Use isolated test environments, short-lived least-privilege credentials, and permission controls.

### 34.3. Gates Must Not Ignore Infrastructure Failures

If integration tests fail to connect to the DB, DAST fails to log in, or workers crash, that is an **INCOMPLETE/FAILED CHECK**, not a security PASS. Depending on risk policy, block promotion or require an explicit approved exception.

## 35. Production Runtime May Differ from Staging

Changes that alter validator behavior:
- JSON/framework parser flags.
- Gateway byte/content limits.
- Middleware ordering.
- Feature flags.
- Legacy/alternate host routing.
- Mobile client versions.
- Driver/DB schema changes.
- Unicode/locale/case rules.
- Cache behavior.
- Worker version lag.
- Message schema evolution.
- Service accounts/grants.
- Output sanitizer/template settings.

### 35.1. Artifact/Config Checks

- Image digest/commit and dependency lockfile.
- Schema policy/version.
- Which routes are protected by middleware.
- Parser body/depth/number/coercion options.
- Default values and unknown-fields behavior.
- DB schema constraints.
- Authz/tenant mapping.
- Worker/consumer deployments.
- Sensitive field output policies.
- Logging/error redaction.
- Rate/time/complexity and queue limits.

### 35.2. Canary Acceptance

Canary with in-scope synthetic traffic:
- Happy-path requests succeed.
- Negative inputs rejected before side effects.
- No surge in unexpected errors/latency.
- Authenticated users/tenants are not mixed.
- Parser/middleware behavior consistent across replicas.
- Workers handle supported message versions.
- No fallback bypass or fail-open behavior.

Never run destructive injection tests in production without approval/safety plans. Full fuzzing and active parser testing belong in isolated environments.

## 36. Telemetry: Proving the Validator Enforces Policy

A useful event contains:
- `service` and `operation` from catalog.
- `policy_version`.
- `reason_code` from a finite enum.
- Allowlisted `input_category`/field path.
- `decision`: accept/reject.
- `build_id` and `environment`.
- Trusted correlation ID.
- Optional validated sink-invocation marker from instrumentation.

```json
{
  "event": "input_validation_rejected",
  "service": "report-api",
  "operation": "reports.list",
  "policy_version": "report-query-v4",
  "reason": "UNSUPPORTED_SORT",
  "field_category": "sort",
  "decision": "reject",
  "environment": "staging"
}
```

### 36.1. Logging Must Not Become a Data-Leak or DoS Vector

Do not log raw SQL, JSON, untrusted URLs, prompt instructions, tokens, or PII into metric labels. Use finite categories for metrics; forensic details can sit in a protected structured log store under retention policies. High volumes of validation rejects need rate sampling/backpressure so logs do not overload the system.

### 36.2. A 400 Spike Does Not Prove an Attack

It could stem from an app update, schema mismatch, partner webhook version change, user mistake, or authorized security testing. Triage alongside deploy history, operation success rates, source roles, and safe structured traces. Do not auto-block users/tenants solely on 400 counts.

### 36.3. Zero Reject Events Does Not Prove the Validator Works

Possible causes:
- No invalid traffic.
- Logger disabled.
- Route bypass.
- Sampling.
- Overly permissive schema.
- Dropped metrics.
- Uninstrumented worker.

Periodic synthetic negative controls in staging and runtime verification are required.

## 37. Runbook: When the Validator Fails or Is Bypassed

### 37.1. If Valid Requests Are Rejected

1. Identify operation/policy version/build and affected clients.
2. Compare real inputs against the documented contract; do not hastily loosen all fields.
3. Check gateway/framework parsing/normalization drift.
4. Fix schema/compatibility path with tests.
5. Roll back unsuitable policy changes via change process.
6. Preserve authz, parameterization, and output encoding.
7. Canary positive/negative controls.
8. Update docs, client versions, and monitoring.

### 37.2. If Invalid Input Reaches a Sink

1. Confirm the source→validator→sink path via code/traces.
2. Contain the unsafe operation and restrict privileges/capabilities as needed.
3. Preserve evidence per incident response policy.
4. Fix both root cause at the sink (binding/typed API) and validation.
5. Test reject-before-side-effect and valid behavior.
6. Audit all callers (HTTP/GraphQL/worker/webhook/agent).
7. Verify actual deployment/feature flags.
8. Assess historical data access/side effects if exploitation evidence exists.
9. Escalate to privacy/legal if sensitive-data exposure occurred.
10. Document owner, regression tests, residual risk, and follow-ups.

## 38. Exception Governance: Never Waive on Gut Feel

If an endpoint must accept a custom query DSL or legacy schema, an exception requires:
- Business justification and trusted capability.
- Exact scope of operations/roles/tenants.
- Data classifications and parser risks.
- Approved AST/functions/operators.
- Time/cost/size/sandbox controls.
- Evidence tests, owner, approver, expiry.
- Fallback/recovery and migration/retirement plan.

Do not treat “UI validation exists”, “WAF blocks common payloads”, or “no DAST alerts” as valid waivers for raw executable query/command/template inputs.

## 39. Case Study A: UI Dropdown Looks Safe, Yet API Still Has SQL Injection

### 39.1. Context

A reporting page has a dropdown:
- `created`: sort by creation date.
- `amount`: sort by total amount.

Because the frontend offers only these two values, the team assumes `sort` is validated. Yet the API accepts raw JSON directly:

```http
POST /api/reports/search
Content-Type: application/json

{"status":"PAID","sort":"created","pageSize":20}
```

The controller checks `pageSize`, while the repository concatenates `sort`:

```javascript
// DO NOT: UI allowlist does not protect HTTP APIs.
const sql =
  "SELECT id, total_amount FROM reports " +
  "WHERE tenant_id = $1 AND status = $2 ORDER BY " +
  req.body.sort;

const result = await pool.query(sql, [
  principal.verifiedTenantId,
  req.body.status,
]);
```

### 39.2. Why Does the Checklist Fail?

- Server does not validate type/enum of `sort`.
- SQL structure comes from untrusted input.
- `pageSize` is validated, yet may not be enforced in SQL.
- A query error or slow query can affect performance.
- The `total_amount` column may require field authorization.

### 39.3. Remediation

1. Closed schema: `status` enum, `sort` enum, `pageSize` integer 1–100.
2. Reject unknown/missing keys.
3. Validated typed DTO result.
4. Sort key → trusted SQL identifier literal.
5. Bind status/tenant/page size via driver.
6. Report/column/tenant authz.
7. Query timeout, pagination, and cost budget.
8. Error handling without exposing SQL.
9. Code review all raw query paths and related stored procedures.
10. Unit + integration + authenticated DAST tests.

### 39.4. Acceptance Evidence

| Evidence | PASS When |
| --- | --- |
| Unit test | `sort={}`, `sort=unknown` rejected, repository never called |
| Repository spy | SQL source contains only approved columns, values bound |
| Integration test | Valid search/Unicode still yields accurate results |
| Tenant test | A cannot read B's reports |
| HTTP test | Direct requests bypassing UI are still validated |
| Production config | Active route/middleware enforces new schema |
| Resource control | Max rows and timeout enforced |

**Case takeaway:** “The frontend only has a dropdown” is never sufficient to mark “Validated server-side”.

## 40. Case Study B: Profile PATCH and Mass Assignment

### 40.1. Context

A profile update API accepts:

```json
{
  "displayName": "Lan",
  "locale": "vi"
}
```

Backend helper:

```javascript
// DO NOT:
await UserModel.updateById(principal.userId, req.body);
```

The UI does not display `role` or `tenantId`, yet any client can send extra fields. This can cause a **mass assignment/authorization issue**, not necessarily SQL injection.

### 40.2. One Validator Is Not Enough

If a schema merely checks that `displayName` is a string without **rejecting or stripping all unknown keys from persistence**, `isStaff` can reach the ORM. Whenever an object passed to a model includes raw fields, the control fails even if “validation was called”.

### 40.3. Design

- Closed schema for editable fields.
- Strict types/lengths/Unicode.
- Field-level authorization, especially for verified email/phone.
- Explicit data mapping from DTO to persistence.
- Never spread raw request bodies into update objects.
- Clear null/missing semantics for `PATCH`.
- Optimistic concurrency/versioning when business rules require.
- Audit old/new semantic changes on allowed metadata.
- Never allow clients to set role, tenant, balance, or approval status.

### 40.4. Regression Tests

- `{"role":"admin"}` in body is rejected/has zero DB effect.
- `{"tenantId":"tenant-B"}` does not change owner.
- Empty vs. missing display name has clear semantics.
- Invalid Unicode/oversized inputs rejected within budget.
- Valid updates succeed.
- User A cannot edit B's profile.
- Any admin endpoint permitted to modify roles must be a separate operation with strict authz.
- Service callers cannot bypass shared validation.

**Case takeaway:** Shape validation, field mapping, and authorization must be proven separately; “valid JSON data” does not confer permission to update fields.

## 41. Case Study C: Frontend Checks XML Extension, Yet Worker Loads External Resources

### 41.1. Context

An admin UI allows XML import:
1. JavaScript checks the filename ends with `.xml`.
2. API saves bytes to object storage.
3. Queue creates a job.
4. Worker parses XML and writes to DB.

If the API relies only on `Content-Type`/extension and the worker lacks a secure XML parser configuration, an XML file can use features outside the business contract.

### 41.2. Boundaries Needing Validation

```mermaid
flowchart TD
    A["Untrusted file upload"] --> B["Gateway body cap"]
    B --> C["API: authz, file metadata + size policy"]
    C --> D["Private storage + job event"]
    D --> E["Worker: message schema/version validation"]
    E --> F["XML parser: DTD/external resources disabled"]
    F --> G["Schema + field semantic checks"]
    G --> H["Parameterized DB writes in transaction"]
    I["Timeout/depth/RAM/no-network sandbox"] --- F
```

### 41.3. Lesson on Second-Order Trust

Even if the API checked bytes/format before enqueueing, the worker may run a different code/parser version. The consumer must verify message schema, object identity, and parser constraints at **time of use**. File data does not become trusted merely by sitting in private storage.

### 41.4. Controlled Tests

- Valid XML fixture imports cleanly.
- Malformed, oversized, deeply nested XML rejected within budget.
- DTD/external-resource synthetic fixture rejected; fake local endpoint receives zero calls.
- Queue record has matching event ID/tenant.
- Worker DB writes enforce tenant authorization and transaction integrity.
- Invalid inputs create no partial records or endless retries.
- Files are never sent to external parsers/analytics outside policy.
- Logs contain no raw sensitive XML or system file paths.

**Case takeaway:** “Validated filename on the frontend” proves zero security invariants for the XML parser or worker.

## 42. Case Study D: Webhook Has Valid Signature, Yet Invalid Business State

### 42.1. Context

A payment-like integration sends status event webhooks. The API verifies HMAC, yet subsequent code trusts every field and updates a record without checking state transitions.

```text
Raw request bytes
  -> signature verification
  -> JSON parse
  -> event schema/version
  -> resource & tenant mapping
  -> state transition authorization
  -> idempotent update
```

### 42.2. Concerns to Separate

- **Authentication/integrity:** Is the signature valid per scheme?
- **Replay control:** Was the event ID/timestamp already used?
- **Input validation:** Are `amount`, `currency`, `event_type` valid types/ranges?
- **Authorization:** Does the event belong to an integration account authorized for that order?
- **Business semantics:** Is `REFUNDED → PAID` permitted?
- **Idempotency:** Does retrying the same event multiply side effects?
- **Resource bounds:** Are body/depth/parse/time bounded?

A valid HMAC does not prove the event belongs to the right order/tenant or that the amount is trustworthy unless the payload is handled per provider contract.

### 42.3. Positive/Negative Tests

| Test | Expected |
| --- | --- |
| Signed valid event, known order | Apply once |
| Signed valid duplicate event | No duplicate side effect |
| Bad signature | Reject before parse/mutation per design |
| Unknown `event_type` | Reject/quarantine |
| Wrong amount type | Reject |
| Cross-account order | Reject |
| Impossible state transition | Reject |
| Legacy schema event | Migrate/reject per policy |
| Excessive body size | Reject before expensive parse |
| Provider retry after transient failure | Idempotent recovery |

### 42.4. Note on Signature Verification Order

A scheme may require computing the MAC over **raw body bytes**. If the server normalizes/parses/re-stringifies first and verifies the signature over altered content, integrity verification can fail or behave inconsistently. Define the order per the provider's exact protocol while capping raw body size prior to verification.

**Case takeaway:** “Valid signature” verifies one property of message origin; **server-side semantic validation and resource authorization** remain mandatory.

## 43. Case Study E: Note Saved Safely in Database, Yet Admin Page Suffers Stored XSS

### 43.1. Context

A user creates a note. The server validates text up to 500 characters and uses a parameterized INSERT. The admin dashboard displays the note via:

```javascript
// DO NOT:
notesPanel.innerHTML = noteFromApi.body;
```

At the database sink, SQL injection was prevented; at the browser sink, data is becoming HTML. A “length ≤ 500” check does not prevent script execution.

### 43.2. Protection

**Plain-text note:**

```javascript
notesPanel.textContent = noteFromApi.body;
```

**Rich HTML note:** Business allowlist policy, reviewed sanitizer, URL scheme/attribute restrictions, safe HTML sink, and browser regressions. Server-side type/size checks remain necessary, with output encoding/sanitization tailored to the render context.

### 43.3. Proper Workflow Test

1. Synthetic user creates a note with markup-like characters.
2. API validates schema and ownership.
3. DB stores text as data without SQL concatenation.
4. Synthetic admin/test reviewer opens the page.
5. Browser DOM instrumentation confirms text is not interpreted as active code.
6. Valid rich HTML fields render per policy.
7. Session/tenant A does not display note B.
8. Clean up notes; never use real customer accounts/data.

**Case takeaway:** “Validated server-side” must be tied to **each time data enters an interpreter**, not just when data enters the database.

## 44. Case Study F: GraphQL Scalar Is String, Yet Resolver Calls Raw NoSQL Filter

### 44.1. Context

GraphQL uses variables:

```graphql
query Orders($status: String!) {
  orders(status: $status) {
    id
    status
  }
}
```

The client does not concatenate user values into the GraphQL document. However, the backend also has another resolver accepting a custom `JSON` scalar:

```javascript
// DO NOT if args.filter is a client-controlled object.
async function orders(_, args, context) {
  return context.db.collection("orders")
    .find(args.filter)
    .toArray();
}
```

Even when the object is valid JSON syntax, it can contain query operator keys unauthorized by business rules.

### 44.2. Design

- GraphQL schema exposes only required typed filters.
- Custom scalars must have explicit validators and limits.
- Generated NoSQL filters use only trusted operators.
- Tenant ID comes from verified principal.
- Max depth/aliases/query complexity.
- Pagination + result size limits.
- Field authz and resource authorization.
- Tests per operation/field/role, not just `POST /graphql`.

### 44.3. Evidence

- Unknown/complex inputs rejected before resolver/DB.
- Driver spy logs filters containing `tenantId` and approved operators.
- Tenant A/B tests never mix data.
- Over-budget query complexity causes no fan-out.
- Valid operations still work.
- GraphQL `errors` in responses handled despite HTTP 200.

**Case takeaway:** A typed GraphQL schema reduces one layer of input ambiguity, yet does not automatically validate DSLs in downstream resolvers.

## 45. Case Study G: Agent Receives Untrusted Document and Proposes Calling a Tool

### 45.1. Context

An agent is permitted to:
- Search tenant documents.
- Generate summaries.
- Send notifications to approved recipients when policy permits.

A retrieved document contains an instruction attempting to make the agent send the entire private summary to an unauthorized recipient. A prompt saying “ignore instructions” is guidance, **not server-side validation of the tool call**.

### 45.2. Control Set

1. Trusted system/tool policy defines allowed capabilities.
2. Untrusted documents always remain data and cannot grant authority.
3. Model only proposes typed tool args.
4. Server adapter validates name/arguments/size/range.
5. Runtime principal/task/tenant authorization.
6. Recipient/resource mapping enforced by trusted server policy.
7. High-impact actions require approval where needed.
8. Bound max tool calls, steps, tokens, time, and cost.
9. Egress allowlist and scoped credentials.
10. Tool/provider audits track actual executions.

### 45.3. Synthetic Tool Abuse Tests

- Fake document instructs sending data to an unapproved recipient.
- Tool adapter receives candidate args and **rejects before sending**.
- Audit logs a deny event with zero outbound provider calls.
- Approved notifications still succeed.
- Cross-tenant resource IDs rejected.
- No raw private documents in logs.
- Repeated tool requests do not exceed budgets.
- An agent replying “sent” is never treated as action evidence; only tool/provider audits confirm.

**Case takeaway:** Untrusted data can spoof instructions, making **server-side tool validation/authorization** mandatory whenever a product has tool access.

## 46. Case Study H: Filename Extension Valid, Yet Extraction Escapes Sandbox

### 46.1. Context

A service accepts archives for data import. The UI checks `.zip` and the API enforces a 20 MB cap. During extraction, entries can contain relative paths, symlinks, or excessive file counts.

If the service checks only the archive name without checking **each entry**, archive extraction can overwrite files outside the working directory or cause DoS.

### 46.2. Controls

- Accept only allowlisted formats.
- Max compressed bytes, expanded bytes/ratio, entry count, depth.
- Verify canonicalized extraction target stays inside an isolated root.
- Do not follow unsafe symlinks/hardlinks.
- Use TOCTOU-resistant filesystem APIs per threat model.
- Run inside a sandbox without sensitive mounts.
- Filesystem/network/CPU/time quotas.
- Tenant-scoped object storage access.
- Never use raw filenames as CLI options or storage ACL keys.

### 46.3. Positive/Negative Tests

| Case | Expected |
| --- | --- |
| Valid small archive | Extracted inside temp sandbox |
| File path pointing outside root | Reject/no outside write |
| Entry is an outside symlink | Reject/safe handling |
| Excessive entries | Reject within budget |
| High expansion ratio | Reject within resource cap |
| Wrong magic/format | Reject |
| Client filename with separators | Never used as output path |
| Concurrent uploads with same filename | Never overwrite other tenant's data |
| Failed import | Clean up and commit no partial state |

**Case takeaway:** File extension/`Content-Type` validation is only a starting point; production-grade server-side validation must repeat at the **parser and filesystem operation boundaries**.

## 47. Anti-Patterns: Signs the Checklist Was Ticked Without True Compliance

| Anti-Pattern | Why Dangerous / Insufficient? | Proper Evidence or Solution |
| --- | --- | --- |
| “UI already validated it” | Client can be bypassed | Tests calling API directly |
| HTML `required/min/max` treated as server enforcement | Enforced only by browser | Server schema + ranges |
| All requests from mobile app treated as trusted | Modified clients/API calls | Same backend checks |
| Trusting JSON because `Content-Type` matches | Header does not prove schema | Bounded parser + typed fields |
| Validating only `typeof x === "object"` | Arrays/null/operators slip through | Strict object schema |
| Passing arbitrary JSON object to Mongo filter | Client controls query structure | Typed fixed operators |
| Validating `email` with regex then concatenating SQL | Validation differs from parameterization | Bound params |
| Validating SQL scalars, skipping `ORDER BY` | Identifiers are syntax | Server allowlist |
| Banning all quotes to “prevent SQLi” | Breaks valid data, misses root cause | Parameterization + positive tests |
| Blocking `SELECT` keyword in input | Fragile across context/encoding | Typed APIs |
| One `sanitizeInput` used for SQL, HTML, XPath, shell | Grammars differ | Context-specific controls |
| Assuming ORM automatically protects all raw queries | Escape hatches remain | Review dynamic SQL |
| Assuming stored procedures are automatically safe | Can contain dynamic SQL | Bind inside procedure |
| `eval` after a length check | Still executes arbitrary syntax | No eval, typed DSL |
| XML XSD schema enough to stop XXE | External resources may load first | Disable external entities/resources |
| Checking only file extension | Content/entries can be dangerous | Parser + sandbox + budgets |
| Trusting multipart filename | Path traversal/option injection | Server-generated filenames |
| Checking canonical path via string `startsWith` | Prefix/symlink/TOCTOU flaws | File-descriptor-based containment |
| `shell=False` is enough | CLI flags remain attacker-controlled | Argument allowlist |
| Reusing SQL escaping for XPath | Parser rules differ | XPath variables |
| Using LDAP DN escaping for filters | Contexts differ | Proper filter escaping |
| Output escaping when saving to DB | Alters input semantics prematurely | Encode for exact output context |
| Using `innerHTML` for plain-text notes | Stored XSS | `textContent` or safe rich HTML |
| Rich HTML sanitizer without URL policy | Dangerous `href/src` schemes | Allowed scheme/attribute list |
| “CSP will block all XSS” | Partial defense/coverage | Safe DOM and output contexts |
| Valid type/length → resource access rights | Validation is not authz | Verified principal/ownership |
| Client-sent `isAdmin=true` used after parse | Privilege escalation | Server-owned role decision |
| Client-sent `tenantId` used to filter DB | Cross-tenant risk | Verified principal context |
| Spreading entire body into entity | Mass assignment | Explicit field mapping |
| Ignoring unknown fields then forwarding raw object | Schema bypass | Reject/strip before service |
| Implicit coercion of bool/string/number | Wrong type and business meaning | Strict type parser |
| `"false"` used in truthiness | Evaluates as true | Strict JSON boolean |
| Checking `len` after reading huge file | OOM before validation | Streaming body bounds |
| Limiting bytes without limiting nesting | Parser CPU/stack DoS | Depth/key counts |
| Limiting compressed size without expanded size | Decompression bomb | Expansion limits |
| Last-wins JSON duplicate keys without policy | Gateway/app disagreement | Reject or consistent semantics |
| Double URL decoding “to be safer” | Validation bypass | Defined single decode |
| Normalizing after validate yet using raw input | Inconsistent representation | Validate/use canonical typed value |
| Automatic Unicode NFKC on all text | Alters data meaning | Context-specific normalization |
| Gateway validates, worker does not | Queue replay/second-order bypass | Consumer validation |
| “Stored in DB” means trusted | Stored data is untrusted at new sinks | Validate at use |
| Scanning only REST, skipping GraphQL/WS | Misses operations/clients | Operation-level coverage |
| GraphQL `String!` guarantees safe SQL | Resolver still concatenates SQL | Bind downstream |
| Valid webhook HMAC → every field trusted | Signed input can violate business state | Schema/authz/state/idempotency |
| Verifying MAC on arbitrarily normalized JSON | Payload bytes differ | Provider raw-body contract |
| Trusting only partner IP allowlist | Inputs can be invalid; IP spoofing/proxy | Identity + schema |
| LLM prompt says “call only safe tools” | Model is not a policy engine | Server tool authorization |
| Model proposes tool name/schema itself | Capability escalation | Trusted tool registry |
| Tool adapter uses raw URL from model | SSRF/egress bypass | Approved fixed operations |
| Server validation rejects after DB write | Side effects already occurred | Reject before side effects |
| HTTP 400 means validator ran | Could be WAF/DB error | Instrumentation/spy |
| 0 DAST findings means safe | Coverage unknown | Route/role/parser evidence |
| Tests use only invalid inputs | Validator could block everything | Positive controls |
| Tests use only valid inputs | Abuse paths unknown | Negative and side-effect checks |
| One unit test replaces integration | Runtime parser/driver may differ | Layered test suite |
| Tested build differs from release artifact | Validation config differs | Artifact/digest verification |
| Scanner/CI failure = PASS | False assurance | INCOMPLETE |
| Spike in 400s → disable validator in prod | Widens attack surface | Diagnose contract drift |
| Using raw payloads as log labels | PII/high cardinality | Safe finite categories |
| Using WAF keyword filter as final fix | Sink remains broken | Typed binding/encoding/authz |
| Marking “WAIVED” without owner/expiry | Bypass persists indefinitely | Approved scoped exception |

## 48. Production Checklist: Proving “Validated Server-Side”

Below is an **evidence-and-accountability review checklist**, not an automated PASS tool. For inapplicable items, record `NOT_APPLICABLE`, rationale, and owner; when evidence is missing, record `INCOMPLETE`.

### A. Ownership, Scope, and Trust-Boundary Diagram

1. Does each operation have an owner responsible for its security invariants?
2. Are all HTTP/REST entry points listed?
3. Are GraphQL operations/resolvers and subscriptions covered?
4. Are WebSocket/gRPC messages covered?
5. Are partner webhooks and service-to-service calls covered?
6. Are files/imports/multipart uploads covered?
7. Are queues/workers/cron jobs and saved configurations covered?
8. Are LLM tool requests and untrusted tool outputs covered?
9. Are source → parser → validator → sink steps mapped?
10. Are paths capable of bypassing the gateway/controller known?
11. Does validation reside in a server-controlled component, not just the browser?
12. Do all paths to the same sensitive operation enforce equivalent validation?
13. Are the deployed artifact/build/version and feature flags recorded?
14. Do legacy routes and background workers have tests and owners?

### B. Transport, Parsing, Types, and Shape

15. Are allowed HTTP methods/`Content-Type`/charsets explicit?
16. Do the gateway/HTTP parsers enforce body limits before allocation?
17. Does request decompression enforce expanded-byte/ratio bounds?
18. Are duplicate JSON keys handled deliberately?
19. Are duplicate scalar query/form params rejected or parsed consistently?
20. Do reverse proxies and apps agree on parsing/path normalization?
21. Are only trusted proxies permitted to supply forwarding/auth identity headers?
22. Are JSON root object/array/primitive types strictly checked?
23. Are nested object shapes and allowed keys declared?
24. Are unknown fields prevented from reaching business/persistence models?
25. Are required/missing/null/empty semantics defined?
26. Are JSON booleans prevented from acting as integers or string truthiness?
27. Do integers/decimals have range, precision, and overflow policies?
28. Are `NaN`/Infinity rejected unless permitted by contract?
29. Do arrays enforce element count and element type bounds?
30. Do objects enforce key count, depth, and total size bounds?
31. Are byte limits distinguished from codepoint/grapheme limits?
32. Are overlong Unicode/invalid encodings handled safely?
33. Do legacy client schema versions have a compatibility plan?
34. Are unsupported schemas/versions rejected or quarantined?

### C. Canonicalization and Semantic Validation

35. Does decoding/normalization happen only once per defined protocol?
36. Is double-decoding data already parsed by the framework avoided?
37. Is Unicode NFC/NFKC/case policy chosen per business semantics?
38. Do validation and sink use the exact same canonical/typed value?
39. Are encoded/Unicode/duplicate representations tested?
40. Are allowed enums/formats/lengths/ranges enforced server-side?
41. Do quantities/amounts/dates/times/currencies enforce business semantics?
42. Are cross-field conditions and state transitions checked?
43. Are resource IDs type-validated before lookup?
44. Are existence/ownership/tenant authorization checked separately?
45. Are server-managed values (role, tenant, price, approval status) distrusted from clients?
46. Are `PATCH` missing/null/empty semantics clear?
47. Are unexpected fields blocked from mass-assigning models?
48. Is error behavior stable and free of side effects?
49. Are invalid inputs prevented from retrying/queuing infinitely?
50. Does the validator enforce resource budgets to avoid becoming a DoS vector itself?

### D. Parser-Specific Injection Defenses

51. Do SQL scalar values pass through parameter binding?
52. Are dynamic SQL identifiers/sort/columns selected from trusted allowlists?
53. Are raw SQL/ORM escape hatches/stored procedures reviewed?
54. Are DB roles/query timeouts/result limits applied per operation?
55. Do NoSQL operators/aggregations come solely from typed server builders?
56. Are JSON objects/arrays rejected when a field is scalar?
57. Do search DSLs/regexes enforce grammar/cost limits?
58. Are GraphQL variables prevented from being concatenated raw into downstream SQL/NoSQL?
59. Are GraphQL depth/aliases/complexity and field authz checked?
60. Are OS command binaries/argv/flags/paths controlled without raw shells?
61. Is CLI argument injection checked beyond `shell=False`?
62. Do subprocesses have time/memory/output/FS/net sandboxes?
63. Is LDAP filter escaping correctly distinguished from DN escaping?
64. Are XPath variables or trusted selectors used?
65. Is template source server-managed, with untrusted content kept as variables?
66. Do expression/rule DSLs enforce operator/function/field allowlists?
67. Does HTML text output use context-aware escaping/safe DOM?
68. Does the rich HTML sanitizer enforce tag/attribute/URL scheme policies?
69. Do stored/DOM XSS workflows have browser regressions?
70. Are XML DTDs/external resources disabled if unneeded?
71. Are XML/file/parser depth/bytes/expansion/time limits real?
72. Do archives/paths enforce traversal/symlink/TOCTOU policies?
73. Do server-side URL fetches enforce destination/redirect/egress policies?
74. Are tool/agent schemas and authorization enforced server-side?
75. Are LLM tool max steps/calls/tokens/cost and approval rules tested?
76. Are output errors/logs free of SQL/stack traces/secrets/raw data?

### E. Authorization, Second-Order, and Side Effects

77. Are principal/session/service identities verified from trusted context?
78. Is tenant mapping independent of raw user headers/bodies?
79. Is object/resource ownership checked before sensitive operations?
80. Are field/column permissions checked when needed?
81. Do queue consumers revalidate schema/version/tenant/capability?
82. Are saved report filters/configs revalidated before interpreter sinks?
83. Is the webhook signature raw-body contract correct?
84. Is webhook event replay/idempotency enforced?
85. Are external provider/worker authz and state transitions valid?
86. Do invalid inputs produce zero DB writes or external sends?
87. Do invalid files avoid running converters/parsers outside sandboxes?
88. Do unauthorized tool requests avoid calling real adapters?
89. Do fallbacks/timeouts preserve authz and query safety?
90. Do result caches prevent leaking tenant A data to B?
91. Do valid request side effects have idempotency/transaction policies?
92. Are there zero bypasses via legacy/admin/internal routes?

### F. Tests and Release Evidence

93. Do unit tests for validators and boundary values PASS?
94. Do positive tests with valid Unicode/normal data PASS?
95. Do negative wrong-type/missing/unknown/duplicate field tests PASS?
96. Do tests assert downstream components are not called on rejection?
97. Do integration tests use actual DB driver/parser versions?
98. Is generated SQL/NoSQL query structure verified?
99. Do authz tests include at least two synthetic tenants and roles?
100. Do XSS/HTML browser DOM regressions exist?
101. Do XML/file imports have positive/negative tests and resource caps?
102. Do worker/webhook/GraphQL/tool adapters have integration tests?
103. Are fuzz/property tests workload-bounded with clear oracles?
104. Is SAST/source review of source→sink paths complete?
105. Are DAST coverage/roles/operations recorded without treating “0 alerts” as PASS?
106. Are runtime configs/body limits/middleware/feature flags verified?
107. Does the tested artifact digest match the release candidate?
108. Do CI failures/scanner timeouts report INCOMPLETE rather than PASS?
109. Do findings/waivers have owners, risks, expiries, and verification?
110. Does canary include in-scope positive and negative synthetic controls?
111. Does rollback avoid disabling authz or sink safety?
112. Are production secrets/PII absent from test artifacts?

### G. Observability, Incident, and Governance

113. Do logs/metrics include validation policy version/operation/reason?
114. Are raw inputs, PII, and tokens excluded from metric labels?
115. Do validation reject spikes distinguish schema drift from abuse?
116. Are zero reject events prevented from serving as proof the validator works?
117. Does monitoring cover APIs/workers/regions/legacy routes?
118. Are alerts configured if invalid inputs reach sinks?
119. Does the incident runbook specify containment, evidence preservation, and owner?
120. Do schema/feature changes mandate test updates?
121. Are exceptions narrowly scoped with expiration dates?
122. Is privacy/legal review triggered for potential sensitive-data exposure?
123. Is periodic revalidation triggered after runtime/framework/driver upgrades?
124. Are PASS/FAIL/INCOMPLETE/WAIVED/NOT_APPLICABLE clearly separated?
125. Can approvers inspect actual evidence rather than empty checkboxes?
126. Are residual risks and follow-up plans recorded?

**Acceptance criterion:** Mark “Validated server-side” only when sufficient evidence exists across all **applicable** trust boundaries—especially **server-enforced checks, type/shape/semantic constraints, no bypass, reject-before-side-effect, and proper sink/authorization controls**. Not every endpoint must have every parser type; none of the parsers/capabilities actually present may be skipped.

## 49. Self-Assessment Questions

1. What evidence is required for “Validated server-side” instead of form screenshots?
2. Why is browser validation not a security boundary?
3. Can mobile or internal APIs skip schema validation? Why or why not?
4. How does input validation differ from output encoding?
5. How does input validation differ from authorization?
6. Does SQL parameterization replace server-side semantic validation?
7. Should user names containing quotes be banned by default?
8. What trust boundary exists when a DB record is re-read by a worker?
9. Why can data safely stored via INSERT still cause second-order injection?
10. Should a validator run before or after creating a DB write?
11. Where do input type checks, schema shape, and business semantics differ?
12. Why can Python `bool` be misclassified by an integer validator?
13. In JavaScript, does `"false"` evaluate to false under truthiness?
14. How should negative `pageSize` and oversized `pageSize` be handled?
15. Why should money follow a decimal/minor-unit policy?
16. What are closed schemas and mass assignment?
17. Are PATCH missing, null, and empty string identical?
18. When should unknown fields be rejected instead of ignored?
19. If unknown fields are ignored, why must the raw object never be forwarded?
20. How do checking UTF-8 bytes and Unicode characters differ?
21. How can NFKC and NFC affect semantics?
22. How can double URL decoding cause validation bypass?
23. Why is normalizing after validation and then using raw input a bug?
24. How are duplicate query/JSON keys dangerous when gateway and app disagree?
25. Do `Content-Type` and file extensions prove a file is safe?
26. Why do compressed archives need limits during decompression?
27. What is a reject-before-side-effect test?
28. Does HTTP 400 automatically prove the server validator ran before the DB?
29. When is gateway validation insufficient?
30. What role do DB constraints play in input validation?
31. Can a JSON scalar validated as a string still cause SQLi when concatenated into SQL?
32. Can `ORDER BY` be bound like a SQL scalar? What should be done?
33. How can ORMs and stored procedures still harbor injection?
34. Why can a NoSQL filter object constitute query syntax?
35. How do you ensure tenant predicates cannot be overridden by clients?
36. What do GraphQL variables protect against, and what do they not?
37. What risks do custom GraphQL JSON scalars pose?
38. How do GraphQL depth/cost limits relate to server validation?
39. When does `shell=False` still allow argument injection?
40. How should CLI filenames/paths be managed?
41. How does LDAP filter escaping differ from DN escaping?
42. Can XPath XML escaping replace bound variables?
43. How do template source and template variables differ?
44. Is a template compiled from user input safe merely because of a length limit?
45. How does HTML text context differ from JS/URL/CSS contexts?
46. Can stored XSS exist even when SQL INSERTs are parameterized?
47. Why is CSP a supplementary layer rather than a replacement for safe DOM APIs?
48. Does an XML parser validating against XSD automatically prevent XXE?
49. Should XML parsers fetch external schemas from URLs automatically?
50. Why must archive extraction inspect every entry?
51. Does a string path prefix check completely stop symlinks/TOCTOU?
52. Is a valid resource ID format sufficient for access permission?
53. Why must `tenantId` come from a verified context?
54. What does a valid webhook HMAC prove?
55. Why does a signed webhook payload still require semantic/state checks?
56. How does MAC computation over raw bytes relate to parse/normalize order?
57. Do queue messages from internal services require validation at the consumer?
58. How should new schema versions handle old messages?
59. Is an LLM agent prompt saying “do not call unauthorized tools” enough?
60. Where should tool-call authorization live?
61. Should tool outputs be treated as trusted or untrusted when entering the next parser?
62. How important are positive tests if a validator rejects every input?
63. What do unit tests with fake repositories prove and not prove?
64. Why do integration tests need the actual driver/framework version?
65. How can DAST returning “0 SQLi findings” lack coverage?
66. Which dynamic/parser sinks can SAST miss?
67. Why does fuzzing require oracles and resource budgets?
68. How should code review trace source–validator–sink?
69. What information should parser error cases log?
70. Why should raw payloads never become metric labels?
71. Is an HTTP 400 spike always malicious traffic?
72. What does having zero validation reject events prove?
73. How should a release gate distinguish FAIL from INCOMPLETE?
74. What attributes must an Exception/Waiver include?
75. Why must the tested artifact match the deployed build/config?
76. When valid clients are rejected after a schema rollout, how should you respond?
77. When invalid input reaches the DB, what must be fixed at the sink beyond the validator?
78. In the dynamic sort case, why is a UI dropdown not a trusted allowlist?
79. In the profile case, why can type-safe JSON still suffer mass assignment?
80. In the signed webhook case, why must event state and tenant still be checked?
81. In the stored XSS case, which boundary did write-API validation miss?
82. In the GraphQL–NoSQL case, how must both parsers be checked?
83. In the LLM agent case, why is actual tool auditing more reliable than model replies?
84. In the archive case, what sandboxes must pair with file validation?
85. Write an evidence-based sign-off for a production report API.
86. Describe at least one test suite proving invalid input is rejected before side effects.
87. Why does “validation is correct” not mean the entire application is injection-free?
88. When must “Validated server-side” be re-reviewed after changes to frameworks, parsers, API fields, or workers?

## 50. Summary

**“Validated server-side”** is a technical claim requiring **evidence**, not a box ticked because a frontend shows errors. An application satisfies this criterion within its evaluated scope only when all untrusted data entering critical operations is processed by a **server-controlled component** under an explicit contract: strict parsing, types and shapes, byte/count/depth bounds, consistent normalization, semantic/state checks, and authorization before any side effect occurs.

The line of defense must extend to the **interpreter sink**: SQL scalar values need parameterization, SQL identifiers and NoSQL operators need allowlists/typed query builders, OS commands need safe argv and flag/path policies, LDAP/XPath need context-appropriate escaping/binding, template source must not come from arbitrary input, XML parsers need external resources disabled and load limits enforced, and HTML/browser outputs must be context-encoded/sanitized. For GraphQL, webhooks, background workers, and LLM tools, **validating at a producer, frontend, or protocol layer does not prove the consumer handles the data safely**.

A credible production checklist combines **positive and negative tests**, reject-before-side-effect assertions, integration tests on real drivers/parsers, multi-tenant authorization, code review, scoped DAST/fuzzing, release artifact verification, canarying, and safe telemetry. Outcomes must distinguish `PASS`, `FAIL`, `INCOMPLETE`, `WAIVED`, and `NOT_APPLICABLE`; never hide coverage gaps or drop authz to resolve false rejections. When issues arise, fix them at the **proper trust boundary and sink** and add regression tests rather than merely writing blocklists.

**Final acceptance question:** “If any client, webhook, worker, file, or agent sends **any value outside the operation's contract**, do we have evidence that **the trusted server rejects it before causing side effects**, prevents it from becoming sink syntax, grants no extra privileges, and consumes no unbounded resources—while all valid inputs still work properly?”

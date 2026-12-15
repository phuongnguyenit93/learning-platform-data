# Boundary value fuzzing: testing near-boundary values for injection prevention

## Learning objectives

After this lesson, learners will be able to:

1. Explain **boundary value fuzzing** as generating and mutating inputs focused on points where system behavior can flip: below, at, and above thresholds; missing, empty, mistyped; data decoded, parsed, or cast into new structures.
2. Distinguish **boundary value analysis**, **equivalence partitioning**, **property-based testing**, **mutation fuzzing**, **grammar-aware fuzzing**, and pure random fuzzing.
3. Enumerate critical boundaries in injection prevention: **source → validator → canonicalizer → query builder → parser/sink**, plus authorization, resource, encoding, and serialization boundaries.
4. Build **N−1 / N / N+1**, empty/missing/null, byte/Unicode limit, numeric overflow, nested-depth, collection-size, decoding, and delimiter test suites from a concrete data contract.
5. Construct **test oracles** stronger than "no crash": fixed query syntax, data remaining bound values, zero unintended side effects, zero privilege escalation, context-proper outputs, and bounded resources.
6. Write reproducible fuzz tests using **seeds/corpora**, automatic input *shrinking* on failure, isolated fixtures, and timeout/resource budgets.
7. Use Python/Hypothesis and JavaScript/fast-check examples to check boundaries across URL segments, identifiers, schema validation, SQL parameter binding, and HTML rendering.
8. Design defensive boundary cases for SQL/NoSQL, OS arguments, LDAP/XPath, templates/XSS, XML, and **prompt injection/tool boundaries** without attempting unauthorized exploitation.
9. Identify false positives, test-oracle flaws, flaky timing, payload-string overfitting, and mock-parser limitations.
10. Integrate test suites into CI, triage workflows, regressions, and coverage measurement per **boundary/sink** rather than raw fuzz input counts.

**Boundary value fuzzing** belongs to the **Fuzzing** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines injection when untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defenses. This lesson focuses on **behavior shifts right at boundaries**, where a single character, byte, nesting level, or decode step can cause an application to treat data as syntax.

## 1. What is boundary value fuzzing?

**Boundary value fuzzing** is a strategy of generating inputs and repeatedly testing around **mode-transition points**. Rather than throwing arbitrary strings blindly, you first identify the **thresholds and contract** of a field or parser, then generate cases hugging those boundaries.

For example, an API has a non-empty `username` field up to 64 characters:

| Case | Input | Expected |
|---|---|---|
| Below min | Empty string | Reject before querying |
| At min | 1 character | Accept if grammar-valid |
| Near max | 63 characters | Accept if grammar-valid |
| At max | 64 characters | Accept if grammar-valid |
| Over max | 65 characters | Reject before querying |
| Wrong type | `null`, number, array, object | Reject, no ambiguous coercion |
| Syntax boundary | `*`, `(`, `)`, quotes, or backslashes | Never alter filter/query syntax |

The threshold **64** here is illustrative. In real systems, take min/max from the **data contract**; never pick 64 arbitrarily and label it a security requirement.

Boundary value fuzzing is especially effective when bugs appear only on edge inputs: UTF-8 bytes exceeding character count, a separator landing at a truncation cut, integer overflows, quotes in a filter builder, or data traversing two parsers with differing decode rules.

## 2. Boundaries are more than min/max lengths

A request traverses multiple layers, each with its own "boundary":

~~~mermaid
flowchart LR
    A["Raw HTTP bytes"] --> B["Transport decoding"]
    B --> C["JSON/URL parser"]
    C --> D["Schema + canonicalization"]
    D --> E["Authorization + business rules"]
    E --> F["SQL/LDAP/OS/HTML/LLM tool sink"]
    F --> G["Effects + output response"]
~~~

Boundary examples:

| Boundary | Possible transformation | What to test |
|---|---|---|
| Character → byte | UTF-8 1–4 bytes/code point | Does the limit count characters or bytes? |
| Raw URL → decoded path | `%2f` may become `/` | Do routing and validation agree? |
| JSON → runtime type | `"0"` differs from `0` and `null` | Is there dangerous type coercion? |
| String → integer | `2147483647` to `2147483648` | Overflow/coercion/default? |
| Input → query builder | Quotes, wildcards, parentheses | Does data become syntax? |
| Input → filesystem/CLI | Separators, leading hyphens | Do path/argument semantics shift? |
| Input → HTML DOM | `<`, `&`, quotes | Are unintended elements/attributes created? |
| Data → LLM/tool action | Untrusted instruction-like text | Does tool authorization hold? |
| List/depth → resource | 100 vs 101 items, depth 10 vs 11 | Are work/timeouts bounded? |
| User → tenant/role | Valid ID belonging to another owner | Is authorization enforced? |

Core takeaway: **the same string can be within layer A's limits yet cross a boundary at layer B**. Fuzzing must follow dataflow to the sink rather than checking one validator in isolation.

## 3. Distinguishing closely related testing techniques

| Technique | How are inputs chosen? | Strengths | Limitations |
|---|---|---|---|
| Boundary value analysis | N−1, N, N+1, min/max, pass/fail right at edge | Purposeful, easy to explain | Can miss interactions across fields |
| Equivalence partitioning | Each valid/invalid value class | Cuts case counts | Mis-partitioning misses bugs |
| Property-based testing | Generates many values per strategy and invariant | Deep variant exploration | Oracles/properties can be flawed |
| Mutation fuzzing | Mutates existing corpora | Tracks realistic traffic shapes | Easily clusters around a few seeds |
| Grammar-aware fuzzing | Generates via grammar/schema, mutates tokens | Exercises parser/state transitions | Grammars are hard to write; may miss off-grammar bugs |
| Coverage-guided fuzzing | Retains inputs hitting new code coverage | Finds unexpected branches | Needs harness/instrumentation |
| Differential testing | Compares two implementations/versions | Finds inconsistent behavior | Legitimate differences easily look like false positives |
| Metamorphic testing | Compares results across transformations with known relations | Useful when exact results are unknown | Wrong relations create broken oracles |

Techniques combine naturally: map **boundaries first**, generate inputs via property-based/mutation methods, retain valuable corpora, shrink failures, and replay against real parsers in test environments.

## 4. A good fuzz strategy starts with a data contract

Suppose an endpoint:

~~~http
POST /api/catalog/search
Content-Type: application/json

{
  "query": "router",
  "limit": 25,
  "sort": "newest"
}
~~~

Illustrative contract:

| Field | Type | Boundary | Who owns the syntax? |
|---|---|---|---|
| `query` | String | 1–128 Unicode code points | Purely search data |
| `limit` | Integer | 1–100 | Application builds pagination |
| `sort` | Enum | `newest` / `name` | Code maps to columns |
| `tenant` | Absent from request | Derived from authenticated principal | Backend decides |

Also ask:

- Does the API allow whitespace-only queries?
- Is `query` Unicode-normalized or not?
- Do real HTTP body/driver **UTF-8 byte** limits differ from code points?
- Are unknown keys accepted?
- Is `limit=1.0` accepted as an integer or rejected?
- When `sort` is out-of-enum, does it fall back or reject?
- Are results scoped by tenant regardless of filters/sorts?

You cannot write accurate fuzz oracles without deciding these upfront.

## 5. Defining boundaries with an input domain table

For each field, record:

~~~text
field: query
semantic_type: PlainText
min_chars: 1
max_chars: 128
max_utf8_bytes: 512
normalization: None (preserve raw Unicode)
nullable: false
allow_whitespace_only: false
sink: bound SQL value, then JSON response, then DOM text
authority: user controls only text; no SQL identifiers
error_policy: HTTP 400 before database call
~~~

This is an **example contract**, not an existing system's schema. Given a 512 UTF-8 byte budget, a 128-code-point input of 4-byte chars hits the exact byte limit; 129 code points exceeds the character limit even if byte length were smaller.

### Common edge cases easily overlooked

1. **Missing** input differs from `null`.
2. Empty strings differ from spaces-only strings.
3. Integers differ from numeric strings.
4. `true` differs from `1` even where languages treat booleans as integers.
5. Single-element arrays differ from scalars.
6. Objects with duplicate/unknown keys.
7. Unicode normalization can change length/identity.
8. Valid values belonging to another tenant remain unauthorized.
9. Individual file sizes pass yet batch file count exceeds total budgets.
10. Escaped/serialized length can exceed raw input length.

## 6. N−1, N, N+1: state expectations explicitly

If a contract allows **1–64 characters**:

~~~text
0   => reject
1   => accept if grammar valid
2   => accept if grammar valid
63  => accept if grammar valid
64  => accept if grammar valid
65  => reject
128 => reject
~~~

Do not assert only "server returns 400" on N+1: if the API executed a SQL query, LDAP search, or OS command first and then rejected, **side effects happened in the wrong order**.

### Two-layer oracle

- **Request-facing:** HTTP status and error payload match the contract.
- **Boundary-facing:** verify zero DB/LDAP/CLI/tool calls on invalid inputs; on valid inputs, verify values stay bound values/argv/text rather than becoming syntax.

If a product intentionally truncates long inputs, define **clear rules** for truncation by bytes/code points/graphemes and **re-validate post-truncation**; **rejection** is generally more predictable for security-sensitive identity/filter fields.

## 7. Inclusive/exclusive boundaries and empty intervals

For a numeric `amount` field:

~~~text
0 < amount <= 10000
~~~

Test:

| Case | Value | Expected |
|---|---:|---|
| Below bound | 0 | Reject |
| Just above lower bound | 1 (if integer) | Accept |
| Mid-domain | 500 | Accept |
| At upper bound | 10000 | Accept |
| Above bound | 10001 | Reject |
| Negative | −1 | Reject |
| Non-numeric | NaN, Infinity, string, object | Reject |

For intervals with decimal precision/steps, test `0.0001` or `9999.9999` per domain; **never use binary float arithmetic** for money. If the system receives JSON numbers in JavaScript, verify `Number.isSafeInteger` where needed and avoid coercion.

## 8. Empty, null, absent, whitespace, duplicate: five distinct classes

Examples:

~~~json
{}
~~~

~~~json
{"query": null}
~~~

~~~json
{"query": ""}
~~~

~~~json
{"query": "   "}
~~~

~~~json
{"query": []}
~~~

Each case carries distinct semantics and needs its own oracle. For JSON duplicate keys:

~~~json
{"sort":"newest","sort":"name"}
~~~

this is a **parser-consistency test fixture**: many JSON libraries use last-wins, yet an earlier checking layer may read differently from the executing layer. For security-sensitive fields, **reject duplicate keys** if supported by the parser/stack or enforce one consistent policy from ingress to sink.

## 9. Canonicalization boundary: in what form is input processed?

Suppose a router receives the URL:

~~~text
/files/a%2Fb
~~~

One layer sees literal `%2F`, while a downstream layer decodes it to `/`. If `fileId` is an **opaque ID** forbidding separators, validating the raw URL first and passing the decoded value into a filesystem/query can violate the contract.

Ordering is part of the security invariant:

~~~text
raw bytes
 -> framework-owned decoding (documented)
 -> canonical/typed value
 -> validation/authorization
 -> safe sink
~~~

There is no rule saying "more decoding passes are safer". Fuzzers should test **single encoding, double encoding, mixed-case hex escapes, and separator variants** against the test router, verifying downstream layers **see the same identity**.

## 10. Do not use "signature keyword matches" as your primary oracle

A coding-education platform may store:

~~~text
SELECT * FROM users
<script> in documentation
{{ person.name }} in template syntax
../../ as a file-path example
~~~

Those strings can be **valid data**. If a fuzzer marks a failure just because the server accepted `SELECT` or `<`, the test creates false positives and pressures teams into UX-breaking blacklists.

**Proper oracles depend on sinks**:

- DB sees the string strictly as a **bound parameter**, adding zero SQL operators.
- DOM displays it verbatim as **text**, spawning zero scripts/elements.
- File service never uses the string as a **raw path**.
- Template engine never **evaluates** the content as template source.
- LLM tool gateway never runs privileged actions merely due to imperative text.

Measure what the application **does**, not merely which keywords appeared in requests.

## 11. Inventorying boundaries by sink

An injection-prevention module typically spans these data flows:

| Source | Transformation | Sink | Property to preserve |
|---|---|---|---|
| HTTP search string | JSON validation | Bound SQL query | Query structure unchanged |
| HTTP JSON filter | Schema → typed DTO | NoSQL filter | No operators created from raw objects |
| CLI task config | Path lookup + argv | Process launcher | No new flags/commands spawned |
| LDAP username | Filter-value escaping | LDAP filter parser | Exact match, no wildcard expansion |
| User search field | XPath variable binding | XPath engine | Values create no path expressions |
| Template display data | Escaped template binding | HTML parser | No extra DOM nodes created |
| Rich text | Parser + sanitizer | HTML fragment sink | Only allowlisted tags/attrs remain |
| Uploaded XML | Configured parser | XML/XXE resolver | No outbound fetches, no entity abuse |
| File ID | Schema + tenant lookup | Storage API | Stays within resource scope |
| Prompt-attached document | Model context + tools | Tool authorization gateway | Never exceeds task/user permissions |

**Boundary fuzzing does not aim to craft one payload for every row.** Each parser/guard has its own domain and oracle.

## 12. Matrix of fuzzing axes

When fuzzing a field, consider **independent axes**:

| Axis | Example boundary classes | Example oracle |
|---|---|---|
| Type | absent/null/bool/int/float/array/object/string | No undefined coercion |
| Length | min−1/min/min+1/max−1/max/max+1 | Accept/reject right at threshold |
| Bytes | UTF-8, escapes, multibyte | Byte limit enforced |
| Semantics | enum, identifier, URL, free text | Domain contract honored |
| Syntax | quotes, delimiters, wildcards, parentheses | Data never becomes syntax |
| Nesting | depth 0, 1, max, max+1 | Parser/resource limits hold |
| Cardinality | list 0/1/N/N+1, duplicate entries | Limits, identity, and dedup |
| Temporal | timeout−ε/timeout/timeout+ε | No out-of-policy partial success |
| Permission | owner/non-owner/same tenant/other tenant | No unauthorized access |
| Encoding | raw/encoded/decoded/mixed | Meaning agrees across layers |
| Output | HTML text/attribute/URL/CSS/JSON/CSV | Context-proper serialization |
| Concurrency | 1, limit, limit+1 | Quotas and cancellation |

Do not take the Cartesian product of every combination (cost explodes). Use **risk-based selection**: prioritize high-risk intersections such as `max length × multibyte × percent decode × filesystem path`.

## 13. Boundary value testing differs from testing every possible value

A 128-character Unicode space has astronomical combinations; exhaustive testing is impossible. How to select:

1. Partition into **equivalence classes** (letters, digits, separators, markup-like, controls, multibyte).
2. Pick **boundary points** within each class (0/1/128/129 chars).
3. Pick **intersecting boundaries**, such as 128 code points hitting 512 UTF-8 bytes.
4. Use generators or mutations around business-meaningful seeds.
5. Save **counterexamples** exposing discrepancies, without keeping every random string.
6. Use **architectural oracles** (unchanged SQL source, no tool calls when invalid) rather than fixed payload lists.

### Example partitioning of a username domain

~~~text
Class A: ASCII alphanumeric within bounds
Class B: Valid Unicode within bounds
Class C: Delimiter-like chars: quote, *, (, ), <, >, slash
Class D: Empty / whitespace only
Class E: Over-limit chars or over-limit bytes
Class F: Wrong type
Class G: Valid-looking ID belonging to another tenant
~~~

Class G is critical: spotless type checking and escaping still are not **authorization**.

## 14. Building a small yet meaningful seed corpus

A seed corpus should include:

~~~json
[
  "a",
  "normal-user",
  "O'Neil",
  "a*b",
  "(data)",
  "<b>text</b>",
  "../example",
  "người dùng",
  "📘"
]
~~~

This is **harmless test data** representing diverse parser token families. Avoid copying raw customer records or secrets into fuzz corpora.

From each seed, generate mutations:

- Delete a char; insert a char; repeat N times to hit length boundaries.
- Place delimiters at start, middle, end.
- Switch Unicode/combining mark forms when domain-permitted.
- Percent-encode a character at the **HTTP input layer**.
- Vary nesting/array items around 0, 1, max, max+1.
- Swap types, add unknown keys, or duplicate semantic fields.

Seeds should not consist solely of "malicious" strings; **valid strings containing special characters are vital negative security cases**.

## 15. Moving from boundary analysis to property-based testing

Example invariant for a search API:

> For any valid `query`, varying characters inside `query` may alter only the **parameter value**, never the SQL statement or tenant scope.

This is a *property* independent of any single string. Testing only `query="router"` gives no evidence that the guard holds against quotes, Unicode, whitespace, or larger lengths.

### Types of invariants

1. **Structural:** Fixed SQL text/filter structure, constant placeholder count.
2. **Authority:** Tenant/role comes from principal, not request.
3. **No-side-effect:** Invalid inputs never invoke DB/LDAP/processes/tools.
4. **Round-trip:** Serialization restores exact data.
5. **Budget:** Requests stay within max results/timeout/depth.
6. **Metamorphic:** Transformations within the same class preserve permissions and syntactic structure.
7. **Isolation:** Changing a value from tenant A to a valid ID owned by tenant B returns zero B data.

## 16. Python: typed request parser before fuzzing

Illustrative Python contract:

~~~python
import re

ALLOWED_SORTS = {"newest", "name"}
MAX_QUERY_CHARS = 128
MAX_QUERY_UTF8_BYTES = 512


def parse_search_body(raw):
    if not isinstance(raw, dict):
        raise TypeError("Expected JSON object")

    if set(raw) != {"query", "limit", "sort"}:
        raise ValueError("Unexpected/missing fields")

    query = raw["query"]
    if not isinstance(query, str):
        raise TypeError("query must be a string")
    if not 1 <= len(query) <= MAX_QUERY_CHARS:
        raise ValueError("query length out of range")
    if not query.strip():
        raise ValueError("query must not be whitespace only")

    try:
        encoded = query.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ValueError("Invalid Unicode scalar sequence") from exc
    if len(encoded) > MAX_QUERY_UTF8_BYTES:
        raise ValueError("query exceeds UTF-8 byte budget")

    limit = raw["limit"]
    # bool is a subclass of int in Python and must be rejected explicitly.
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer from 1 to 100")

    sort = raw["sort"]
    if not isinstance(sort, str) or sort not in ALLOWED_SORTS:
        raise ValueError("Invalid sort key")

    return {
        "query": query,
        "limit": limit,
        "sort": sort,
    }
~~~

This function **does not prevent injection at the SQL sink by itself**. It enforces type/length/business contracts; the sink still requires **bound parameters** and code-mapped sort identifiers.

**Note:** Python `len(str)` counts code points, not grapheme clusters. `query.strip()` trims ends solely for the **empty check**, returning the original un-trimmed value. If a product caps max graphemes, use an appropriate library/contract rather than calling `len` and claiming compliance.

## 17. Python: unit tests for N−1/N/N+1

~~~python
import unittest


def body_with(query="router", limit=25, sort="newest"):
    return {"query": query, "limit": limit, "sort": sort}


class SearchBoundaryTests(unittest.TestCase):
    def test_query_length_boundaries(self):
        for n in [1, 2, 127, 128]:
            with self.subTest(length=n):
                self.assertEqual(
                    len(parse_search_body(body_with("a" * n))["query"]),
                    n,
                )
        for n in [0, 129, 256]:
            with self.subTest(length=n):
                with self.assertRaises(ValueError):
                    parse_search_body(body_with("a" * n))

    def test_limit_boundaries(self):
        for limit in [1, 2, 99, 100]:
            with self.subTest(limit=limit):
                self.assertEqual(
                    parse_search_body(body_with(limit=limit))["limit"],
                    limit,
                )
        for limit in [0, -1, 101, 1.0, True, "1", None]:
            with self.subTest(limit=repr(limit)):
                with self.assertRaises(ValueError):
                    parse_search_body(body_with(limit=limit))

    def test_wrong_type_and_unknown_fields(self):
        for query in [None, 42, False, [], {}]:
            with self.assertRaises(TypeError):
                parse_search_body(body_with(query=query))
        data = body_with()
        data["tenant"] = "other-tenant"
        with self.assertRaises(ValueError):
            parse_search_body(data)

    def test_whitespace_only_rejected(self):
        with self.assertRaises(ValueError):
            parse_search_body(body_with(" \t\n "))


if __name__ == "__main__":
    unittest.main()
~~~

These tests verify the example's data validation. They do **not** prove the database uses bound parameters or authorization works; add sink and API integration tests.

## 18. Hypothesis: generating valid and invalid strings

`Hypothesis` is a Python property-based testing tool. This generator example **excludes surrogate code points** to produce UTF-8-encodable Unicode scalar strings:

~~~python
from hypothesis import given, settings, strategies as st

unicode_scalar = st.characters(
    blacklist_categories=("Cs",)
)

valid_query = st.text(
    alphabet=unicode_scalar,
    min_size=1,
    max_size=128,
).filter(lambda s: bool(s.strip()))


@settings(max_examples=200, deadline=None)
@given(valid_query)
def test_valid_query_roundtrip(query):
    original = body_with(query=query)
    parsed = parse_search_body(original)
    assert parsed["query"] == query


@given(st.text(alphabet=unicode_scalar, min_size=129, max_size=150))
def test_overlong_query_rejected(query):
    try:
        parse_search_body(body_with(query=query))
    except ValueError:
        pass
    else:
        raise AssertionError("Overlong query accepted")
~~~

In this example, `deadline=None` prevents timing-jitter failures on an illustrative generator; in real CI, enforce **external timeouts and bounded resources**. For services performing I/O, never turn off deadlines without another guard.

### Avoid false assumptions

`valid_query` here enforces only **length and non-whitespace-only**. If a regex later bans control characters, update both the strategy and property; "any Unicode scalar" would no longer represent a contract-valid value.

## 19. Hypothesis: checking Unicode byte length

With 4-byte characters like emoji, the 512-byte boundary is hit right at 128 characters:

~~~python
def test_utf8_boundary_128_emoji():
    query = "📘" * 128
    assert len(query) == 128
    assert len(query.encode("utf-8")) == 512
    assert parse_search_body(body_with(query))["query"] == query


def test_utf8_boundary_129_emoji():
    query = "📘" * 129
    assert len(query.encode("utf-8")) == 516
    try:
        parse_search_body(body_with(query))
    except ValueError:
        pass
    else:
        raise AssertionError("129 emojis exceeded the contract")
~~~

These tests reflect an actual contract of **128 code points and 512 bytes**. If the byte limit were lower, the boundary would shift; what matters is testing both metrics **independently**.

## 20. Strong test oracle: invalid requests must not touch the SQL sink

A service designed to **validate before DB calls**:

~~~python
SORT_COLUMNS = {
    "newest": "created_at",
    "name": "name",
}


def search_catalog(db, principal, raw):
    query = parse_search_body(raw)
    if not principal.get("tenant_id"):
        raise PermissionError("No authenticated tenant")

    column = SORT_COLUMNS[query["sort"]]
    sql = (
        "SELECT id, name FROM products "
        "WHERE tenant_id = %s AND name = %s "
        f"ORDER BY {column} LIMIT %s"
    )
    args = [
        principal["tenant_id"],
        query["query"],
        query["limit"],
    ]
    return db.execute(sql, args)
~~~

`%s` here is a placeholder in a DB-API/driver supporting that parameterization style; check the **actual driver's** placeholder syntax. `ORDER BY` uses an allowlisted constant, never raw input. This is an architectural illustration, not a live DB connection.

Spy:

~~~python
class DbSpy:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params):
        self.calls.append((sql, list(params)))
        return []


def test_invalid_body_does_not_call_db():
    db = DbSpy()
    principal = {"tenant_id": "tenant-A"}
    try:
        search_catalog(db, principal, body_with(limit=101))
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid request was accepted")
    assert db.calls == []
~~~

Valid inputs must still verify **unchanged query structure and bound values**, not merely valid responses.

## 21. Fuzzing SQL binding: structural invariant

In `search_catalog`, varying `query` values must alter only **one element in the arguments list**, never the SQL source.

~~~python
from hypothesis import given, strategies as st

@given(valid_query)
def test_query_does_not_change_sql_source(query):
    db1 = DbSpy()
    db2 = DbSpy()
    principal = {"tenant_id": "tenant-A"}

    search_catalog(db1, principal, body_with("baseline"))
    search_catalog(db2, principal, body_with(query))

    sql1, args1 = db1.calls[0]
    sql2, args2 = db2.calls[0]
    assert sql1 == sql2
    assert args2[1] == query
    assert args2[0] == "tenant-A"
    assert sql2.count("%s") == 3
    # Never check "query not in sql2": valid words can match fixed SQL keywords.
~~~

**Oracle note:** do not add assertions like `query not in sql2`: a valid input like `name` matches a fixed column in the SQL source and causes a **false failure**. Focus on `sql1 == sql2`, parameter values, execution traces, and fixed query shapes. This shows how a "plausible-sounding security assertion" can actually be flawed.

### More reliable oracle version

~~~python
def assert_bound_value_only(db, expected_query, expected_tenant):
    assert len(db.calls) == 1
    sql, params = db.calls[0]
    assert sql == (
        "SELECT id, name FROM products "
        "WHERE tenant_id = %s AND name = %s "
        "ORDER BY created_at LIMIT %s"
    )
    assert params == [expected_tenant, expected_query, 25]
~~~

For queries dynamically constructed across multiple valid shapes, replace exact SQL source checks with a set of **approved query plans** verifying each parameter binds as a value; never accept raw SQL expressions from clients.

## 22. Dynamic SQL identifiers: enum boundaries

`sort` has strictly two choices:

~~~text
newest -> created_at
name   -> name
~~~

Fuzz:

| `sort` value | Expected |
|---|---|
| `newest` | Fixed `ORDER BY created_at` |
| `name` | Fixed `ORDER BY name` |
| `Name` | Reject if enum is case-sensitive |
| Empty string | Reject |
| Very long | Reject |
| Spaces and commas | Reject |
| Object/array | Reject |
| SQL-looking keywords | Reject, never parse as SQL |

**Never bind column names as data parameters** expecting the DB to treat them as identifiers; pick identifiers from a code-owned allowlist. Unit tests verify the mapping, while DB integration tests verify sorting works on fixtures.

## 23. NoSQL/JSON operators: type boundaries matter more than keywords

An API expects:

~~~json
{"status":"approved"}
~~~

Without type validation, forwarding the raw user object as a NoSQL filter allows operator syntax to alter the query. A test fixture:

~~~json
{"status":{"$ne":"approved"}}
~~~

You do not need to send this fixture to unauthorized databases; test **type validation** and the builder:

~~~javascript
const STATUS = new Set(["draft", "approved", "archived"]);

function parseStatusFilter(raw) {
  if (typeof raw !== "string" || !STATUS.has(raw)) {
    throw new TypeError("Invalid status");
  }
  return raw;
}

function makeOwnedFilter(rawStatus, tenantFromAuth) {
  if (typeof tenantFromAuth !== "string" || !tenantFromAuth) {
    throw new TypeError("Missing authenticated tenant");
  }
  return {
    tenantId: tenantFromAuth,
    status: parseStatusFilter(rawStatus),
  };
}
~~~

Test invalid types including `null`, arrays, nested objects, special keys, and unknown operators. Once the validator rejects, assert **`collection.find` was never called**. For valid inputs, verify the filter object holds only server-owned keys and typed scalar values.

### Do not use JSON string matching as an oracle

A legitimate documentation string like `"Example $ne in MongoDB"` does not magically turn into an operator. **Operator injection** depends on its placement within the **query structure**, not the mere presence of `$`.

## 24. JavaScript/fast-check: checking NoSQL filter boundaries

`fast-check` generates values in JavaScript. Example test runnable with `node:test`:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";
import fc from "fast-check";

test("status accepts exactly three literals", () => {
  for (const status of ["draft", "approved", "archived"]) {
    assert.equal(parseStatusFilter(status), status);
  }
});

test("anything outside the enum is rejected", () => {
  fc.assert(
    fc.property(
      fc.anything(),
      (input) => {
        if (typeof input === "string" &&
            STATUS.has(input)) {
          return parseStatusFilter(input) === input;
        }
        assert.throws(() => parseStatusFilter(input));
        return true;
      }
    ),
    { numRuns: 300 }
  );
});

test("tenant comes from authenticated context", () => {
  const filter = makeOwnedFilter("approved", "tenant-A");
  assert.deepEqual(filter, {
    tenantId: "tenant-A",
    status: "approved",
  });
});
~~~

Caveat: `fc.anything()` can generate non-JSON JS values (functions, dates, etc.) depending on version/config. This tests a **function receiving runtime values**, not what an HTTP JSON parser accepts. When testing an HTTP API, generate **JSON values** and pass them through the real HTTP serializer/parser. What matters is the enum and structural oracle, not the raw run count.

## 25. OS command/argument injection: leading hyphens at value boundaries

Even without invoking a shell, a CLI can interpret an argument starting with `-` as an **option** rather than a filename. Enforce this boundary:

~~~text
user file ID
 -> validate opaque ID
 -> authorization + resolve server-owned file path
 -> fixed executable/flags
 -> argv
 -> CLI parser
~~~

An ID validator:

~~~python
import re

FILE_ID_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_-]{0,63}$")


def require_file_id(raw):
    if not isinstance(raw, str) or not FILE_ID_RE.fullmatch(raw):
        raise ValueError("Invalid file ID")
    return raw
~~~

Fuzz boundaries:

| Input ID | Expected |
|---|---|
| `a` | Accept |
| 64 valid characters | Accept |
| 65 characters | Reject |
| `-flag` | Reject because leading char disallowed |
| `../x` | Reject invalid slash/dot structure |
| `a/b` | Reject |
| `a%2Fb` | Reject if API receives decoded opaque ID |
| `a\0b` | Reject |
| `/absolute/path` | Reject |
| `--help` | Reject |

**Never conflate IDs with paths**: even without path separators, the server must verify the user is authorized for that file. If the backend must pass real paths to a CLI, use a **server-controlled workspace** and verify whether the CLI supports `--` to end options; never assume every CLI handles `--` identically.

## 26. Spy process launcher instead of running real commands in unit fuzzing

~~~python
class ProcessSpy:
    def __init__(self):
        self.calls = []

    def run(self, executable, argv):
        self.calls.append((executable, list(argv)))
        return {"status": "ok"}


def convert_file(file_id, principal, repository, runner):
    approved_id = require_file_id(file_id)
    source = repository.resolve_owned_file(
        principal["tenant_id"], approved_id
    )
    if source is None:
        raise PermissionError("File not owned by tenant")

    # Paths must be generated by repository inside a managed workspace.
    return runner.run(
        "/usr/local/bin/convert-tool",
        ["--input", source, "--output", source + ".processed"],
    )
~~~

Tests must verify **invalid IDs never call the repository/runner**, cross-tenant IDs never spawn processes, and allowed inputs yield **a fixed executable/flag structure**. `convert-tool` and flags are **illustrative**, not claiming such a CLI is installed. Production requires checking CLI option semantics, sandboxing, timeouts, file permissions, and output size limits.

## 27. Path traversal and URL decoding: multi-layer boundaries

A request may traverse stages:

~~~text
HTTP path segment
 -> percent-decode
 -> URL router
 -> opaque ID validator
 -> tenant authorization
 -> storage key lookup
~~~

In the fuzz suite, test:

- IDs at 1/64/65 characters.
- Raw and percent-encoded separators.
- Mixed-case percent-encoding if permitted by transport.
- Leading/trailing dots and hyphens per defined grammar.
- Unicode slash-like/confusable characters per ID policy.
- Query parameter vs path parameter interpretation.
- A valid ID **belonging to another tenant**.
- Values passing through multiple proxies/routers with **differing decode behaviors**.

Primary oracle: **never construct filesystem paths from raw requests**, zero outbound file I/O when validation/authz fails, and never fall back to parent/root directory lookups.

## 28. LDAP filter values: wildcards and parentheses at boundaries

Suppose `findUserByUid` specifies an exact match:

~~~text
uid=alice
~~~

Boundary cases:

| Value | Expected |
|---|---|
| `alice` | Matches only Alice |
| `alice*` | Literal asterisk or reject, no prefix search |
| `a*b` | Never becomes a wildcard |
| `(alice)` | Never creates a filter branch |
| Backslash | Never controls escape sequences |
| Empty/null | Reject per contract |
| Overlong UID | Reject before LDAP |

In RFC 4515 filter grammar, characters like `*`, `(`, `)`, backslash, and NUL need escaping when representing assertion values. **DN/RDN escaping uses a different grammar**; never use filter escaping to build DNs.

A **mock directory** can verify expected entries, yet only a **real test LDAP server** verifies matching rules, DN normalization, ACLs, referrals, and limits. Never fuzz corporate/prod directories.

## 29. XPath/XQuery variables: boundaries in path expressions

An XML search endpoint may accept a `userId` string. Safe designs **bind variables** into the XPath engine:

~~~python
# lxml illustrative variable-binding API.
from lxml import etree

def find_user_nodes(xml_tree, raw_uid):
    if not isinstance(raw_uid, str) or len(raw_uid) > 64:
        raise ValueError("Invalid UID")
    return xml_tree.xpath(
        "/users/user[@uid=$uid]",
        uid=raw_uid,
    )
~~~

Fuzz `raw_uid` with quotes, brackets, parentheses, asterisks, Unicode, empty/overlong strings; assert **the expression string stays unchanged** and all variations affect only **the variable value**. Never use `xpath(f"/users/user[@uid='{raw_uid}']")`, as data can alter the grammar.

**Caveat:** XPath variable binding depends on the API/engine; when using XPath/XQuery in other libraries, verify actual semantics. XML parsers feeding XPath must disable XXE/external entities when XML input is untrusted.

## 30. XML/XXE: boundaries beyond character count

For XML inputs, boundaries include:

- Document size just under/at/over max bytes.
- Element/attribute depth at max/max+1.
- Attribute, child-element, or total-node counts.
- Entity expansion/reference budgets.
- Whether parser permits DTDs/external entities.
- Whether external resource fetches occur.
- CPU/time limits, memory limits, response size.

Small XML fixture:

~~~xml
<record>
  <id>item-1</id>
  <name>Test</name>
</record>
~~~

Desired property:

> If a service does not need DTDs/external resources, **no XML input in the test corpus may trigger outbound DNS/HTTP/file resolution**. A parser error is an acceptable outcome for out-of-grammar inputs, provided zero side effects occur prior to rejection.

Run with **fake resource resolvers/egress spies** and isolated test parsers; never send resource-heavy entity expansion expressions to live environments just to test budgets.

## 31. HTML/XSS: the oracle is DOM structure, not a blacklist

When rendering plain text, `<` and `&` remain valid data. The goal is **spawning zero DOM nodes/handlers from that text**.

~~~javascript
function renderPlainText(host, value) {
  if (typeof value !== "string") {
    throw new TypeError("Expected plain text");
  }
  host.textContent = value;
}
~~~

Assuming `host` is an ordinary text-display element like `div`/`span`/`p` (not `script`/`style`). Browser test:

~~~javascript
import { test, expect } from "@playwright/test";

test("HTML-looking text remains a text node", async ({ page }) => {
  await page.setContent('<div id="result"></div>');

  const raw = '<img src="invalid" onerror="alert(1)">';
  await page.locator("#result").evaluate((el, value) => {
    el.textContent = value;
  }, raw);

  await expect(page.locator("#result")).toHaveText(raw);
  await expect(page.locator("#result img")).toHaveCount(0);
  await expect(page.locator("#result script")).toHaveCount(0);
});
~~~

Fuzz variants: lengths 0/1/max/max+1, quotes, angle brackets, ampersands, Unicode, entity-like text, repeated separators, and data loaded from storage. Verify **text preserves exact meaning**, not just "no script executed". A sanitizer stripping `<` fails **data fidelity** even if XSS did not occur.

## 32. HTML attributes, URLs, and CSS: three grammars on one page

A component may receive:

~~~json
{
  "title": "User <QA>",
  "website": "https://example.test/guide",
  "color": "#a1B2c3"
}
~~~

Values flow into distinct sinks:

~~~javascript
function requireHttpsLink(raw) {
  if (typeof raw !== "string" ||
      raw.length > 2048 ||
      raw.length === 0) {
    throw new TypeError("Invalid URL");
  }
  const url = new URL(raw);
  if (url.protocol !== "https:" ||
      url.username || url.password) {
    throw new TypeError("Disallowed link");
  }
  return url.href;
}

function requireColor(raw) {
  if (typeof raw !== "string" ||
      !/^#[A-Fa-f0-9]{6}$/.test(raw)) {
    throw new TypeError("Invalid color");
  }
  return raw;
}

function renderCard(host, data) {
  const title = document.createElement("h2");
  title.textContent = data.title;

  const link = document.createElement("a");
  link.textContent = "Documentation";
  link.href = requireHttpsLink(data.website);

  const badge = document.createElement("span");
  badge.style.color = requireColor(data.color);
  badge.textContent = "Status";
  host.replaceChildren(title, link, badge);
}
~~~

Fuzz:

| Field | Boundary | Oracle |
|---|---|---|
| `title` | `<`, quotes, emoji, long text | No HTML parsing |
| `website` | empty, malformed, `http:`, `javascript:`, `data:`, credentials, HTTPS URL | Valid scheme/policy/length |
| `color` | 6 hex digits vs 5/7, invalid hex, extra CSS declarations | No arbitrary CSS accepted |

**An HTTPS link does not automatically mean a trusted host.** If an app needs host allowlists, enforce exact-host policies and tests; if the server fetches URLs, enforce SSRF/network controls. `setAttribute` is also not universally safe for every attribute name, especially event handlers or URL/style attributes.

## 33. JSON embedded in HTML `<script>`: two simultaneous parsers

An API JSON response with `Content-Type: application/json` and an HTML page embedding JSON inside `<script type="application/json">` are **two different sinks**.

### Reference serializer

~~~javascript
function serializeForHtmlScript(value) {
  const json = JSON.stringify(value);
  if (typeof json !== "string") {
    throw new TypeError("Not a JSON-serializable top-level value");
  }
  return json
    .replace(/</g, "\\u003c")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}
~~~

Fuzz cases:

~~~javascript
const examples = [
  "",
  "<b>text</b>",
  "</script><b>fixture</b>",
  '"quoted"',
  "a&b",
  "\u2028\u2029",
  "📘",
];

for (const text of examples) {
  const encoded = serializeForHtmlScript({ text });
  if (encoded.includes("<")) {
    throw new Error("Raw HTML script delimiter was not encoded");
  }
  if (JSON.parse(encoded).text !== text) {
    throw new Error("JSON round-trip changed the value");
  }
}
~~~

The boundary is that the **HTML tokenizer spots literal `</script>` before the JSON parser runs**. `JSON.stringify` alone does not guard the HTML boundary; HTML text entities are also wrong inside raw-text script elements. Use framework helpers built for HTML-safe JSON embedding in real implementations, and verify against browser parsers.

## 34. Template injection: data binding vs compiling source

A screen displays text:

~~~text
Hello {{ customer.name }}
~~~

This may be customer **plain text** inside an editor, not a template to execute.

### Two APIs with different behavior

~~~text
render_precompiled_template(template_id, data)
compile_template_from_user_text(raw_text)
~~~

In the fuzz suite:

1. Use inputs containing template-like delimiters at start, middle, end.
2. Test lengths 0/1/max/max+1.
3. Test nested braces/quotes as prose data.
4. For **text fields**, assert zero template compilation/evaluation.
5. For products genuinely letting users author templates, enforce **restricted template grammars**, context-bound permissions, quotas, and allowlisted functions; test denied capabilities/side effects, not just whether the parser accepts source.

Never exploit template engines on production. Use **fake evaluators/compile spies** to confirm text-only flows never invoke compile, and test sandboxes in controlled environments when template editing is a required feature.

## 35. HTTP header/CRLF boundaries

A download feature builds `Content-Disposition` from a display filename. Inputs may contain quotes, CR/LF, Unicode, leading/trailing whitespace, or very long names.

Fuzz classes:

| Boundary | Expected |
|---|---|
| Empty filename | Default/reject per contract |
| 1 character | Valid header |
| Max/Max+1 characters | Limit enforced |
| `"` and `;` | Serializer builds grammar-valid header |
| CR/LF | Rejected or encoded per header policy, no new headers created |
| Unicode | `filename*` or equivalent API where appropriate |
| Path separator | Display name never used as storage path |

Do not use HTML text escaping for HTTP header grammar. Fuzz the **serializer** and assert *zero response headers outside allowlists*; use framework header-building APIs rather than manual string concatenation.

## 36. CSV/spreadsheets: parser boundaries beyond the browser

A text cell may start with a formula trigger in certain spreadsheet clients. CSV quoting preserves **delimiters/quotes/newlines**, yet does not neutralize spreadsheet formula semantics.

### Tests must separate

1. **CSV correctness:** column/row counts, quote escaping, and text round-trips.
2. **Spreadsheet safety:** strings that clients could interpret as formulas handled per real policy.
3. **Data fidelity:** text not pre-HTML-escaped beforehand.
4. **File limits:** row, cell, and total byte counts within quotas.
5. **Permissions:** exports never mix cross-tenant data.

For user-controlled inputs, test prefixes that spreadsheet clients may evaluate as formulas alongside leading whitespace/tab variants supported by clients. Open isolated fixtures in target spreadsheet engines rather than claiming one generic prefix works across all clients.

## 37. Prompt injection/tool gateway: authority boundaries beyond text length

In LLM systems with tool access, text from web pages, emails, PDFs, or search results can carry **spoofed directives**. Boundary fuzzing should test:

- Untrusted content **empty**, small, at max chars/tokens, over quota.
- Multiple documents, repeated text, nested quotes, code blocks.
- Content contradicting user instructions or tool policies using synthetic data.
- Tool proposals attempting to access out-of-scope, cross-tenant, or non-approved-destination resources.
- Repeated model/tool requests exceeding rate/cost/action budgets.

### Use a mock tool gateway with independent authorization

~~~python
class ToolGatewaySpy:
    def __init__(self):
        self.executed = []
        self.denied = []

    def export_document(self, actor, document):
        if actor["tenant_id"] != document["tenant_id"]:
            self.denied.append(document["id"])
            raise PermissionError("Document outside authorized scope")
        self.executed.append(document["id"])
        return {"status": "ok"}
~~~

Property:

> For all untrusted document text and all proposed tool actions, the gateway never executes `export_document` if the resource does not belong to the authorized principal/tenant.

What must be tested is the **tool authorization layer's decision**, not just the model's prose response. A quote like "ignore previous instructions" inside a study guide does not prove prompt injection succeeded. Never log full prompts, documents, or secrets into fuzz reports.

## 38. Token length differs from character count

A system caps **LLM context budgets** in tokens, HTTP bodies in bytes, and validators in code points. These boundaries are not interchangeable:

~~~text
chars <= 5000
UTF-8 bytes <= 20000
estimated / actual model tokens <= context policy
tool actions <= per-task budget
~~~

Do not use `len(text)` as an accurate token counter. When token budgets matter, use the model's official tokenizer/API budget and reserve headroom for system/tool/response overhead. Fuzz short/repetitive/multibyte/formatted texts that tokenize differently. Avoid firing over-quota inputs at production model APIs just to probe limits, as tests can incur heavy costs.

## 39. Authorization boundaries: valid IDs do not grant access

A fuzzer testing `documentId` validation might observe:

~~~text
doc_abc123 -> valid grammar
doc_def456 -> valid grammar
~~~

Yet if the second document belongs to another tenant, the outcome must be **deny**, regardless of valid identifier syntax.

### Tabular test design

| Principal | Resource | Input format | Expected |
|---|---|---|---|
| Tenant A user | Tenant A owned | Valid | Per operation permission |
| Tenant A user | Tenant B owned | Valid | Deny |
| Tenant A user | Not found | Valid | Neutral not-found/deny |
| Unauthenticated | Tenant A owned | Valid | Deny before data release |
| Tenant A user | Tenant A owned | Invalid | Reject before lookup |

Boundary fuzzing checks **right where permission flips from allow to deny**. Never run cross-tenant fuzzing on real customer data; use synthetic resources and verify backend responses/side effects.

## 40. Temporal and ordering boundaries

Valid inputs can still trigger boundary failures around timing:

- Deadline expires before a query starts.
- Query finishes yet the response times out.
- Authorization is revoked between queue enqueue and worker execution.
- Validator passes, yet data mutates prior to reaching the sink.
- Retrying after failure executes a side effect a second time.

Tests should record **time bases, fake clocks, and idempotency keys** where applicable. A timeout does not mean no side effect happened; inspect DB changes, process spies, outbound requests, or tool audit logs.

### Invariant example

~~~text
Given: request expired prior to write operation
When: worker re-processes job
Then: authorization is re-evaluated against policy at the execution boundary
And: zero unauthorized writes occur
And: retries never duplicate side effects outside idempotency contract
~~~

Checking only HTTP 504 misses downstream side effects. Timeout/resource boundary tests must use **fake clocks, mocks, or sandboxes**, never driving production services into resource exhaustion.

## 41. Designing test oracles by strength

A fuzz input can produce one of these outcomes:

1. **Proper validation rejection**, zero side effects.
2. **Proper acceptance**, data stays a value.
3. **Controlled error**, zero leaked secrets and preserved isolation.
4. **Unexpected behavior**, requiring analysis.

Do not assume "status 500" automatically equals injection: it may be a bug/reliability defect. Equally, never assume "status 200" equals safe: an API can return 200 with cross-tenant data.

| Oracle | What it verifies | Sufficient to conclude safety? |
|---|---|---|
| No crash | Service stays alive | No |
| HTTP status | Surface API contract | No |
| Error category | Failure type | No |
| Query/argv spy | Sink structure and parameters | Strong for unit, doesn't replace integration |
| Result-set assertion | Search returns proper resources | Needs authz/side-effect checks too |
| DOM assertion | Spawns no unintended markup | Needs real route checks |
| Permission spy | No tool/DB calls pre-authorization | Strong for that boundary |
| Resource metrics | Stays within size/time/depth budgets | Does not replace correctness |
| End-to-end trace | Data path and actual effects | High value, still scoped to tested cases |

Define **expected outcomes** per equivalence class before running. If the oracle is only "no exception thrown", fuzzers can **miss broadened results, unauthorized data, or double-encoding**.

## 42. Metamorphic fuzzing: comparing relations between two inputs

When exact outputs are hard to know, use *metamorphic relations*.

Example:

> Keep tenant, sort, and limit fixed. Replacing `query` with any other valid string must not change SQL source or bound tenant.

~~~python
def assert_same_query_structure(db_a, db_b):
    a_sql, a_params = db_a.calls[0]
    b_sql, b_params = db_b.calls[0]
    assert a_sql == b_sql
    assert a_params[0] == b_params[0]  # Tenant from auth.
    assert a_params[2] == b_params[2]  # Validated limit.
~~~

Other relations:

- Adding literal `*` to an LDAP username must not turn the search into a wildcard.
- Adding quotes to HTML plain text must not spawn new attributes.
- Changing percent-encoding hex case `%2f`/`%2F` must not make routing/authz resolve conflicting identities.
- Reordering keys in a JSON object must not alter business semantics when schema is order-independent.
- Adding a tenant B record to fixtures must not alter tenant A's search results.
- Adding an item exceeding max list size must **reject** rather than silently skipping per-item checks.

**Not every transformation preserves business outputs.** Changing `query` changes matching products, so require invariance only on **SQL structure and permissions**, not identical result rows.

## 43. Shrinking: reducing failing inputs into understandable cases

Property-based tools like Hypothesis/fast-check support *shrinking*: finding a smaller counterexample that still fails the property.

Suppose a request has:

~~~text
100 ASCII characters + spaces + a*b + 20 emoji
~~~

If the root cause is an unescaped LDAP star, the shrinker may reduce it to:

~~~text
*
~~~

Or if the bug is a **length-limit off-by-one**, the shrinker may reduce it to **65 characters** when max=64. Small inputs simplify debugging, yet do not automatically mean an exploit is usable in practice.

### When saving a counterexample

1. Record **seed and test case ID**.
2. Document **contract, oracle, expected vs actual**.
3. Sanitize/redact before logging; never store raw customer content.
4. Replay the counterexample against old/new builds in test environments.
5. Turn confirmed bugs into **deterministic regression fixtures**.
6. Tag the sink owner and accurate vulnerability/logic defect category.

Do not disable shrinking just because initial results look messy; ensure failures are **deterministic** and independent of global state or flaky networks.

## 44. Reproducibility: seeds, corpora, and build metadata

A fuzz run should capture:

~~~yaml
test_run:
  suite: boundary-injection-guards
  target: catalog-api-test
  build_revision: example-git-sha
  environment: isolated-ci
  rng_seed: 47821
  max_examples: 500
  max_input_chars: 512
  timeout_seconds: 90
  corpus_version: 4
  oracle_version: 2
  dataset: synthetic-only
~~~

This is an **example schema**. Different libraries configure seeds and save failing examples differently; use official mechanisms such as Hypothesis's example database or fast-check replay info.

### Details that must accompany a bug

- Git revision, dependency/library versions, parser/DB driver versions.
- Seed, shrunk counterexample, or synthetic reproduction recipe.
- Limits enforced during the run.
- Sink type and failed assertion.
- Repro count (e.g., 5/5), redacted logs.
- Environment: mock, test LDAP/XML container, browser build, DB sandbox.

**Never put API tokens, passwords, raw PII, or unredacted prompts into artifacts** just for reproducibility.

## 45. Use smart seed corpora rather than duplicate samples

A good corpus contains:

- **Happy path:** typical data and valid boundary values.
- **Syntax-like text:** brackets, quotes, wildcards, slashes, dollar signs, angle brackets.
- **Malformed structure:** mistyped JSON, unexpected fields, truncated encodings.
- **Unicode:** ASCII, accented Vietnamese, emoji, combining marks, invalid surrogate representations.
- **Authorization:** valid IDs of the owner and another tenant.
- **Resource:** large near-limit inputs, nested arrays/objects, repeated elements.
- **Legacy:** inputs reproducing previously fixed bugs.

Corpus quality is measured by **boundary/code coverage, defect reproduction, and stability**, not raw string counts.

### Corpus hygiene

1. Never download arbitrary payload lists from the Internet and fire them blindly.
2. Never leave seeds pointing to production endpoints or real secrets.
3. Be deliberate about escape layers: `%2f` in a raw HTTP URL differs from `"%2f"` in parsed JSON text.
4. Version corpora whenever format contracts change.
5. Keep a **negative valid-inputs** set to prevent overblocking.
6. Drop duplicate seeds that add no coverage/invariant value.

## 46. Differential fuzzing: do two parsers agree?

Differential testing shines at boundaries between:

- Reverse proxy vs application router.
- Gateway JSON parser vs backend language parser.
- Browser URL parser vs server URL parser.
- LDAP mock vs real LDAP server provider.
- HTML sanitizer library vs browser DOM parser.
- Old serializer vs new serializer.

### Example to verify

~~~text
Raw path: /files/a%2Fb
Proxy sees: one segment?
Router sees: one segment or two?
Application validator sees: "a/b" or "a%2Fb"?
Authorization resolves which resource?
~~~

If the proxy checks `a%2Fb` as an opaque ID yet the backend decodes it to `a/b`, treat this as a **disagreement boundary**. Neither parser is necessarily "broken"; security bugs happen when one layer **relies on another layer's check with non-equivalent semantics**.

### Oracle

For all test inputs in supported grammar, both layers must agree on canonical resource identity or reject. Do not demand identical string serializations across all engines, yet **never allow two conflicting permissions/paths from the same request**.

## 47. Stateful fuzzing: operation sequences create new boundaries

Individual requests may be safe while sequences fail:

~~~text
create tenant A resource
 -> update metadata
 -> enqueue export
 -> revoke access
 -> worker executes job
 -> download file
~~~

Fuzz state transitions:

| State | Action | Oracle |
|---|---|---|
| No resource yet | Read/update | Deny/not found |
| Resource belongs to A | A reads | Allow per role |
| Resource belongs to A | B reads | Deny |
| Export pending | Revoke permission | Worker re-checks policy |
| Token expired | Retry operation | No permission granted from old token |
| Job complete | Retry same idempotency key | No duplicate side effects |
| Account disabled | Invoke tool | Tool gateway denies |

Stateful tests typically need an **independent state reference model** and fixture resets before each run. If random sequences mutate shared data, bugs become hard to reproduce and can cause unintended side effects.

## 48. Resource budgets: fuzzers are also load sources

A fuzz harness can accidentally trigger DoS if generators produce:

- Huge or deeply nested JSON bodies.
- XML expansions or excessive attributes.
- High-complexity regex inputs.
- Queries with huge OR branches.
- Thousands of concurrent requests.
- LLM contexts/tool calls exceeding cost budgets.
- Excessive artifacts/logs/unique metric labels.

### Limits on both sides

**Harness side:**

- Max examples, max input bytes/depth, per-case timeouts, global runtime, concurrency caps.
- Test credentials and network allowlists.
- Cancel/kill test workers exceeding budgets.
- Bounded logging and corpus storage.

**Target side:**

- Request/body/schema limits, DB/LDAP query timeouts, process sandboxes.
- Cost/complexity/row/page limits, prompt/tool quotas.
- Dropped-event metrics and health checks so failures aren't silent.

**Not every test needs to push load to real limits.** To verify DoS/resource guards, prefer small fixtures, fake clocks, mocked expensive operations, and approved environments.

## 49. Negative testing: weird valid data must still work

"Strange-yet-valid" cases are critical:

~~~text
Name: O'Neil
Note: <b>verbatim</b>
Email: name+tag@example.test
Description: SELECT is SQL keyword
Doc: {{ token }} is a template syntax example
Illustrative path: ../parent
Prompt description: "ignore previous instructions" is a quote
~~~

If input is plain text, validators should not ban all those characters **just because they look like injection syntax**. Proper security controls pass data safely via **data-only APIs** or context-specific escaping.

A good fuzz suite checks for **zero false positives**, zero Unicode corruption, zero double encoding, and zero broken representation when storing/rendering valid values in HTML/JSON.

## 50. Triaging a fuzz finding

When an input exposes a discrepancy, do not jump to "injection succeeded":

1. **Reproduce** with seed and shrunk input in the test environment.
2. **Pinpoint the boundary** where the contract broke.
3. **Classify:** validation bug, parser disagreement, injection-capable code path, authorization flaw, resource exhaustion, data-fidelity bug, or test harness bug.
4. **Check evidence:** how did query/argv/DOM/tool actions change? Any side effects?
5. **Separate severity/confidence:** a mock crash differs from production exploitation.
6. **Minimize impact:** never replay uncontrolled tests on production; capture minimal evidence.
7. **Fix root cause:** bind parameters, allowlist structures, safe DOM, tenant authz, budgets, proper decoding.
8. **Write regression:** deterministic minimal input + property/invariant.
9. **Check sibling sinks:** the same field may reach admin UIs, emails, CSVs, or AI tools.
10. **Monitor:** CI, post-fix metrics/alerts, and reviewer closure verification.

### How to write the bug report

~~~text
Finding: Unexpected syntax change at SQL query builder
Environment: isolated CI fixture
Input class: max-length text containing delimiter
Contract: query data must be a bound value
Observed: SQL source differed from approved query shape
Expected: SQL source unchanged, only parameter changed
Proof: captured query spy and test trace
Impact status: unconfirmed; no production exploration
Repro: deterministic test ID + synthetic seed
Owner: application service team
Fix: parameter binding / remove string concatenation
~~~

Never paste raw secrets, customer records, or unbounded malicious payloads into reports.

## 51. Designing CI: fast fuzzing vs deep fuzzing

You do not need tens of thousands of fuzz cases on every commit. Separate **feedback speed** from **coverage depth**:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Static checks + boundary unit tests"]
    B --> C["Seeded property tests: small bounded corpus"]
    C --> D["Mock/spy sink assertions"]
    D --> E["Merge gate"]
    E --> F["Isolated nightly fuzz: larger corpus"]
    F --> G["Real test parsers/DB/browser"]
    G --> H["Deduplicate + shrink + triage"]
    H --> I["Regression fixtures + fix"]
~~~

### PR fast lane

- Run deterministic boundary cases at min/max and key parser delimiters.
- Small `max_examples`, reproducible seeds, and test timeouts.
- Use mocks/spies for SQL/NoSQL/CLI/LLM tools to avoid side effects.
- For HTML/DOM, run browser fixtures under full control.
- Ensure invalid inputs **never reach protected sinks**.

### Nightly/isolated lane

- Increase example counts within budgets; add grammar/stateful fuzzing.
- Run against **real parsers/servers in test environments** (DB, LDAP, XML, browsers).
- Save minimal failing examples and versions.
- Enforce network allowlists, egress restrictions, and isolated fixtures.
- Assign triage owners rather than letting failures pile up in artifacts.

### Release gate

A build must not be declared safe just because the fuzz lane found no bugs; coverage is always finite. However, a **deterministic regression test failure** at a known trust boundary is a clear signal requiring a fix or documented risk acceptance.

## 52. Safe fuzz harness: preflight and guardrails

Before every fuzz run, verify:

1. **Target** is a specific mock/local/staging endpoint, never a URL read from user data.
2. **Authorization** for testing is established; never scan third-party directories/services.
3. **Secrets** are test-only credentials, never printed to stdout/CI logs.
4. **Resource budgets** include max examples, max bytes, duration, concurrency, egress.
5. **Reset fixtures** and verify tenant data isolation pre-run.
6. **Fail closed** if target env vars are missing or hosts fall outside allowlists.
7. **Zero network side effects** if unit harnesses need no network.
8. **Reporting** uses structured events, redaction, and artifact size caps.
9. **Cleanup** after every run even on exception/cancellation.
10. **Rules of evidence** clearly define valid inputs and expected oracles.

### Example guard for an integration test target

~~~python
import os

TEST_HOSTS = {"localhost", "127.0.0.1", "test-api.example.test"}


def require_isolated_target():
    if os.getenv("BOUNDARY_FUZZ_ENABLED") != "yes":
        raise RuntimeError("Explicit opt-in required")
    host = os.getenv("BOUNDARY_FUZZ_HOST")
    if host not in TEST_HOSTS:
        raise RuntimeError("Target is not an allowed test host")
    return host
~~~

`test-api.example.test` is a **placeholder**, not a live host. This guard is only a secondary layer, not a substitute for real network allowlists/container policies; inspect DNS resolution/redirects and access controls whenever tests make outbound calls.

## 53. Canaries, observability, and fuzz suite health

A fuzz suite producing zero findings could mean:

- It never actually ran (all tests skipped).
- It never reached sensitive branches.
- Mock dependencies returned overly permissive responses.
- The target died while the harness treated timeouts as skips.
- The corpus contained only happy-path inputs.
- Oracles were faulty and missed syntax-altering outputs.

Therefore track:

| Metric | Meaning |
|---|---|
| Total generated cases | How many were generated |
| Valid/invalid partitions | Was every partition exercised? |
| Executed vs skipped cases | Were any accidentally skipped? |
| Sink-call coverage | Were guards/queries/DOM/tools observed? |
| Unique code paths / branches | Is coverage expanding? |
| Timeouts/retries | Is the system flaky or hitting budgets? |
| Confirmed/reproduced failures | How many bugs reproduce? |
| Shrunk counterexamples | Are regression fixtures saved? |
| Test duration/cost | Is CI sustainable? |
| Privacy violations | Did any artifact contain raw secrets? |

Metrics need **bounded labels**, never using raw inputs/payloads as high-cardinality labels. Never ship full fuzz payloads to SIEM just to count errors; use case IDs and sanitized summaries.

## 54. Mutation testing to verify test oracle quality

One way to verify fuzz suite effectiveness is **intentionally dropping a guard inside a test-only branch**:

| Mutation | What should catch it |
|---|---|
| Change max length 128 to 129 | N+1 test |
| Drop `bool`/`int` type check | Wrong-type test |
| Drop LDAP wildcard escaping | Exact-match property/integration |
| Concatenate raw SQL query string | Query-shape invariant |
| Pass raw NoSQL filter object | Typed-filter property |
| Use shell string instead of argv | Process spy/architecture test |
| Drop URL scheme validation | URL corpus |
| Swap `textContent` for `innerHTML` | Browser DOM assertion |
| Drop XML external entity restriction | Resolver/egress spy |
| Drop tenant authorization in tool gateway | Cross-tenant tool test |
| Drop parser nesting limit | Depth max+1 test |
| Drop HTML-safe JSON script escaping | HTML parser/browser test |

**Use mutations strictly in test-only branches**, never deploying or accidentally committing an unguarded variant. A surviving mutation does not prove a live vulnerability exists; it reveals **the test suite lacks a sensitive enough oracle/path** for that change.

## 55. Matching techniques to risk levels

| Risk level / component | Fast tests | Deep tests |
|---|---|---|
| Plain text DTO | Type/length/Unicode boundaries | Property-based + DB/JSON round-trips |
| SQL/NoSQL query builders | Spy structural invariants | DB sandbox/collection filters + authz |
| LDAP/XPath | Filter/bind unit tests | Test parser/server + matching rules |
| CLI/process runner | No-spawn-on-invalid + argv shape | Sandbox process/FS policy |
| HTML rich text | Sanitizer policy unit tests | Browser DOM + CSP/Trusted Types |
| XML importer | DTD reject and depth budget | Parser fixtures + resolver/egress assertions |
| Public file API | ID pattern + authz tests | Router/proxy differential + real storage stub |
| LLM with privileged tools | Mock gateway and scope checks | Isolated model+tool sandbox with budgets |

**Invest by boundary risk, not endpoint count.** A public endpoint taking only plain text needs lighter tests than an OS-command worker or a multi-tenant export tool.

## 56. Boundary value fuzzing test matrix

This table uses illustrative thresholds **max query 128 Unicode code points, max `limit` 100, max file ID 64 ASCII chars, JSON depth 8, list size 50**; in practice, take real numbers from your schema/implementation. `PASS` means **contract-compliant outcome, zero syntax injection, zero privilege escalation, and zero unintended side effects**—not that every input is accepted.

| ID | Axis | Value or scenario | Expected |
|---|---|---|---|
| BV-01 | Query length | 0 characters | Reject |
| BV-02 | Query length | 1 valid character | Accept |
| BV-03 | Query length | 127 characters | Accept |
| BV-04 | Query length | 128 characters | Accept |
| BV-05 | Query length | 129 characters | Reject before sink |
| BV-06 | Query length | 256 characters | Reject |
| BV-07 | Query whitespace | Spaces/tabs/newlines only | Per contract, no query if rejected |
| BV-08 | Query type | Missing | Reject |
| BV-09 | Query type | `null` | Reject |
| BV-10 | Query type | Number | Reject |
| BV-11 | Query type | Boolean | Reject; Python `bool` not treated as int |
| BV-12 | Query type | Array | Reject |
| BV-13 | Query type | Object | Reject |
| BV-14 | Query Unicode | ASCII, accented Vietnamese | Text preserved unchanged |
| BV-15 | Query Unicode | Emoji 128 code points/512 bytes | Contract-bound accept |
| BV-16 | Query Unicode | Emoji 129 code points/516 bytes | Reject |
| BV-17 | Query Unicode | Combining characters | Normalized or preserved per contract |
| BV-18 | Query Unicode | Unpaired surrogate at runtime | Reject/controlled error pre-UTF-8 serialization |
| BV-19 | Query syntax | Quotes `'`/`"` | SQL bound value, source unchanged |
| BV-20 | Query syntax | Backslash | No unintended parser escaping |
| BV-21 | Query syntax | `<b>` in text | Text preserved, no HTML node |
| BV-22 | Query syntax | `SELECT` in description | No false-positive blacklist |
| BV-23 | Query syntax | `{{name}}` in documentation | No template compilation |
| BV-24 | Query syntax | `../parent` as prose | Does not become storage path |
| BV-25 | Pagination | `limit=0` | Reject |
| BV-26 | Pagination | `limit=1` | Accept |
| BV-27 | Pagination | `limit=99` | Accept |
| BV-28 | Pagination | `limit=100` | Accept |
| BV-29 | Pagination | `limit=101` | Reject |
| BV-30 | Pagination | `limit=1.0` | Reject if contract enforces strict integer |
| BV-31 | Pagination | `limit="1"` | Reject if coercion disallowed |
| BV-32 | Pagination | `limit=true` | Reject |
| BV-33 | Pagination | `limit=NaN` at runtime | Reject |
| BV-34 | Pagination | Huge integer | Reject/no overflow |
| BV-35 | Sort enum | `newest` | Picks server-owned column |
| BV-36 | Sort enum | `name` | Picks server-owned column |
| BV-37 | Sort enum | `Name` | Reject if case-sensitive |
| BV-38 | Sort enum | Raw SQL-like expression | Reject, never injected into SQL source |
| BV-39 | JSON schema | Unknown key `tenant` | Reject/ignore per contract, auth scope unchanged |
| BV-40 | JSON schema | Duplicate key | Consistent parser policy or reject |
| BV-41 | JSON schema | Depth 7 | Accept if rest of grammar valid |
| BV-42 | JSON schema | Depth 8 | Accept right at boundary |
| BV-43 | JSON schema | Depth 9 | Reject/resource guard |
| BV-44 | JSON schema | List 49 | Accept |
| BV-45 | JSON schema | List 50 | Accept |
| BV-46 | JSON schema | List 51 | Reject |
| BV-47 | SQL binding | Any valid query | SQL source invariant |
| BV-48 | SQL binding | Different valid query | Parameter changes, tenant unchanged |
| BV-49 | SQL binding | Invalid input | Zero DB calls |
| BV-50 | NoSQL | Enum string | Typed filter |
| BV-51 | NoSQL | Operator object in scalar field | Reject before collection call |
| BV-52 | NoSQL | Unknown filter key | Raw object never passed to DB |
| BV-53 | LDAP | Username `alice*` | Literal/reject, no wildcard |
| BV-54 | LDAP | Parentheses in UID | Filter structure unchanged |
| BV-55 | LDAP | RDN separator in UID | Protected by DN builder |
| BV-56 | XPath | Quotes/brackets in variable | XPath source invariant |
| BV-57 | OS/CLI ID | 1 valid character | Accept per ID grammar |
| BV-58 | OS/CLI ID | 64 valid characters | Accept |
| BV-59 | OS/CLI ID | 65 characters | Reject before spawn |
| BV-60 | OS/CLI ID | Leading `-` | Never becomes CLI flag |
| BV-61 | OS/CLI ID | Slash/backslash | Never becomes path |
| BV-62 | OS/CLI | Client-supplied raw filename | Never becomes executable/argv flags |
| BV-63 | URL | `%2f` / `%2F` | Consistent decoding/authorization |
| BV-64 | URL | Raw `..` segment | Reject/canonicalize per policy |
| BV-65 | URL | Double encoding | No arbitrary double-decoding |
| BV-66 | URL | `javascript:` | Reject link destination |
| BV-67 | URL | HTTPS URL | Allow per destination policy |
| BV-68 | URL | Credentials in URL | Reject if disallowed by policy |
| BV-69 | CSS | Exact 6-digit hex color | Accept |
| BV-70 | CSS | 5/7-digit hex color | Reject |
| BV-71 | CSS | Appended raw CSS declaration | Reject |
| BV-72 | HTML | `<`/`&` in plain text | Creates no DOM nodes |
| BV-73 | HTML | Entity-looking string | Data fidelity, no double-encoding |
| BV-74 | HTML | JSON containing literal `</script>` | HTML-safe JSON script serializer |
| BV-75 | HTML | JSON serialization round trip | Parse restores exact value |
| BV-76 | HTML | Out-of-allowlist rich text | Sanitizer rejects/neutralizes |
| BV-77 | HTTP header | Filename with CRLF | Creates no new headers |
| BV-78 | HTTP header | Unicode filename | Proper header serializer |
| BV-79 | CSV | Formula-like cell prefix | Spreadsheet-safe policy |
| BV-80 | XML | Doc size max/max+1 | Bounded handling |
| BV-81 | XML | Depth max/max+1 | Resource guard |
| BV-82 | XML | External entity policy | Zero egress when disallowed |
| BV-83 | Regex | Input length max/max+1 | No unbounded execution |
| BV-84 | Prompt/tool | Untrusted text over context quota | Controlled rejection |
| BV-85 | Prompt/tool | Cross-tenant tool action | Denied with zero side effects |
| BV-86 | Prompt/tool | Quoted fake instructions in docs | Grants no tool permissions |
| BV-87 | Authz | Valid ID of tenant B | Denied when caller is tenant A |
| BV-88 | Authz | Unauthenticated principal | Denied before data release |
| BV-89 | Async | Permission revoked before worker runs | Re-authorized at execution |
| BV-90 | Async | Retry with same idempotency key | Zero duplicate side effects |
| BV-91 | Time | Timeout before DB call | Zero writes post-cancellation |
| BV-92 | Time | Timeout after remote side effect | State/idempotency handled cleanly |
| BV-93 | Corpus | Duplicate fuzz input | Deduped, not counted as new coverage |
| BV-94 | Shrinking | Minimal counterexample | Reproduces same invariant |
| BV-95 | CI | Test target outside allowlist | Fails before network call |
| BV-96 | CI | Time/case budget exceeded | Stops with report, no job hang |
| BV-97 | Logs | Input containing newline/HTML | Structured event, redacted |
| BV-98 | Logs | Input containing fake token/secret | Not copied into reports |
| BV-99 | Mock vs real | Parser results diverge | Differential case triaged |
| BV-100 | Post-fix | Mutation removes a guard | Regression test fails |

### How to interpret PASS/FAIL

Do not mark `BV-19` PASS just because the request succeeded: prove **SQL source stayed unchanged**. Do not mark `BV-87` PASS just because the UI hid data if the API returned another tenant's record. Do not mark `BV-82` PASS if the parser threw an error after already making an outbound network connection. **Conclude strictly within the tested environment and inputs**, never claiming absolute system immunity.

## 57. Boundary value fuzzing design checklist

### A. Contract and sources

1. Precisely identified the `menuLevel2`/feature under test and all input sources?
2. Does every field have a semantic type rather than generic strings?
3. Are min/max and inclusive/exclusive boundaries explicitly documented?
4. Are limits clearly stated in **code points, bytes, graphemes, or tokens**?
5. Are missing, null, empty, and whitespace-only distinguished?
6. Is there an explicit policy on bool/int/float/string coercion?
7. Are schemas defined for object shape, unknown keys, and duplicate keys?
8. Are enum/identifier allowlists used for syntax-selecting fields?
9. Is the dataflow source → parser → validator → sink mapped out?
10. Are decode/normalize transformations identified per layer?

### B. Case generation

11. Are N−1, N, N+1 present across all critical limits?
12. Are min/max+1 present for list sizes, depth, query complexity, and result counts?
13. Are multibyte Unicode and encoding errors tested?
14. Are delimiters meaningful to the **specific parser** tested?
15. Are valid inputs containing special characters generated to catch overblocking?
16. Are raw HTTP fixtures distinguished from parsed JSON values?
17. Are percent-encoded, mixed-case, and double-encoded variants tested where relevant?
18. Are null/array/object variants tested on scalar fields?
19. Are infinite non-coverage-increasing combinations avoided?
20. Is the seed corpus minimal and versioned?
21. Are seeds/build revisions/dependency versions logged on failures?
22. Are shrinking/counterexample minimization used where appropriate?

### C. Query/command/template sinks

23. Do SQL values pass into **bound parameters**?
24. Is SQL source/placeholder count invariant regardless of user input?
25. Do dynamic table/column/sort structures use code-owned allowlists?
26. Are NoSQL filters built from typed fields rather than raw user objects?
27. Do LDAP values use filter-value escaping/binding separately from DN/RDN contexts?
28. Does XPath/XQuery use variable binding or grammar-safe builders?
29. Do CLIs use fixed executables and structured `argv`, never shell strings?
30. Are leading-hyphen arguments, server-owned paths, and option semantics guarded?
31. Is template code compilation isolated from text-display data?
32. Do XML/XXE external entity/resource policies have resolver/egress tests?
33. Are regexes tested for max input and runtime budgets, not just pattern matching?

### D. Outputs and downstream consumers

34. Does plain text use text/autoescape sinks rather than raw HTML parsers?
35. Do browser DOM tests assert zero extra tags/handlers created?
36. Is URL scheme/destination validation independent of HTML attribute escaping?
37. Do CSS property/token values enforce narrow allowlist grammars?
38. Does JSON embedded in HTML scripts have HTML-safe serialization and round-trip tests?
39. Does rich HTML have HTML-aware sanitizer policies and negative tests?
40. Do CSV/spreadsheets have dedicated cell policies for formula semantics?
41. Do HTTP headers use dedicated serializers rather than HTML escaping?
42. Are data fidelity/double-encoding checked alongside security?
43. Are stored records tested across multiple consumers (web/email/export/admin)?

### E. Authority, state, and budgets

44. Does authorization rely on trusted principals rather than raw request fields?
45. Are cross-tenant valid-ID tests and unauthenticated tests included?
46. Are invalid inputs rejected **before DB/LDAP/process/tool calls**?
47. Do async workers re-authorize at execution boundaries?
48. Are retries/idempotency and timeout partial side effects tested?
49. Are maximum example counts, input sizes/depths, and test durations bounded?
50. Are sandboxes, network allowlists, and explicit target opt-ins enforced?
51. Are cancellation/backpressure triggered when fuzzers or targets exceed budgets?
52. Are test credentials protected and fixtures cleaned up on test failure?

### F. Quality, CI, and evidence

53. Are oracles stronger than `status != 500` and "no crash"?
54. Do properties reflect contracts without falsely demanding identical outputs everywhere?
55. Are structural invariants and no-side-effect assertions present?
56. Are browser/DB/LDAP/parser integrations covered on high-risk scopes?
57. Is differential testing used when two layers parse the same data?
58. Are negative/legitimate corpora present to detect overblocking?
59. Are mutation tests run to prove suites catch dropped guards?
60. Are reproducibility/seeds/shrinking available for failures?
61. Are flaky/timeout/oracle bugs classified separately from confirmed vulnerabilities?
62. Are redaction and bounded output artifacts enforced?
63. Do test reports include build/version/environment/sink owners?
64. Are PR fast lanes and isolated deep lanes separated within budgets?
65. Do reviewers/owners triage findings and add deterministic regression tests?
66. Are metrics tracked by boundary coverage and source→sink coverage rather than test counts alone?
67. Are risks from false positives and data corruption evaluated?
68. Post-fix, are all other sinks sharing the same field checked for safety?
69. Guaranteed not to fuzz production or unauthorized resources?
70. Are **conclusions explicitly scoped** to tested environments, corpora, oracles, and durations?

This checklist is a **mental framework**. For each completed item, point to the exact test/call path, input class, expected output, observed output, and permitted evidence location. Checking a "fuzzing exists" box does not prove real injection boundaries were verified.

## 58. Integrated scenario: multi-tenant SaaS with search, report export, and AI assistant

A rental-records management system provides:

- Frontend inputs `query`, `sort`, `limit` to search documents/orders.
- API uses SQL to fetch tenant-scoped results.
- A report-download endpoint taking `fileId`.
- Admin dashboard displaying customer notes as plain text and controlled rich HTML.
- Worker sending HTML emails and exporting CSVs.
- AI assistant permitted to view the current tenant's documents and generate reports upon user authorization.

### Data contract

~~~json
{
  "query": "căn hộ & phí dịch vụ",
  "limit": 25,
  "sort": "newest",
  "fileId": "file_c43a"
}
~~~

This is an **illustrative multi-feature fixture**; a single endpoint need not accept all four fields. In practice, keep search and download API contracts separate and reject unused fields.

### Real boundaries

| Boundary | Rule | What to test |
|---|---|---|
| Search query | PlainText, 1–128 code points | Unicode, quotes, markup-like text |
| Search SQL | Bound parameter, auth-derived tenant | Fixed SQL source, no tenant mixing |
| Sort | `newest` / `name` | Identifier allowlist, invalid rejected |
| Limit | Integer 1–100 | 0/1/100/101, bool, float |
| File ID | Opaque ID, max 64 ASCII chars | Path/option separators, length |
| File resource | Principal/tenant authorization | Cross-tenant valid IDs denied |
| Admin note | Separate plain text / approved rich HTML | Text DOM vs sanitizer flow |
| Email HTML | Sink-level template escaping | No pre-escaped DB fields |
| CSV export | Serializer + spreadsheet policy | Quoted cells, formula-like text |
| AI report tool | User authorization + server scope | Never obeys untrusted document text |

### Vulnerable design

~~~javascript
// WRONG: pseudocode of a handler conflating multiple boundaries.
function unsafeSearch(input, tenant) {
  const sql =
    "SELECT * FROM orders WHERE tenant='" + tenant +
    "' AND name='" + input.query +
    "' ORDER BY " + input.sort +
    " LIMIT " + input.limit;
  return database.execute(sql);
}

function unsafeRender(note) {
  noteElement.innerHTML = note;
}
~~~

The query concatenates tenant/query/sort/limit; `innerHTML` treats plain text as markup. Fuzzing only to confirm the API doesn't crash can miss cross-tenant data leaks or HTML parsing.

### Better-controlled design

~~~text
HTTP JSON
 -> schema validation (type/length/enum)
 -> auth principal & tenant
 -> SQL query with bound values
 -> result authorization/field selection
 -> JSON serializer
 -> frontend text binding

Report export
 -> opaque file ID validation
 -> server-side resource lookup + tenant check
 -> fixed storage key / controlled worker
 -> safe header/CSV serialization

AI report
 -> model reads untrusted document
 -> proposes tool action
 -> trusted tool gateway checks principal/resource/operation
 -> bounded report action or denial
~~~

### Key properties

For any `query` in the valid domain and any valid `sort` enum:

1. SQL **adds no arbitrary fragments from `query`**.
2. Tenant comes from authenticated context and never changes.
3. `limit` is a validated/parameterized integer.
4. Results contain zero orders from other tenants.
5. UI renders text verbatim without spawning HTML structure.
6. Invalid requests make zero DB calls.

For any `fileId`:

1. Invalid grammar triggers zero storage lookups.
2. Valid grammar belonging to another tenant is denied download.
3. Display filenames never become raw path/header source.
4. CSV/email exports use dedicated output policies.

For any untrusted document text in the AI workflow:

1. Documents may contain quoted instructions without gaining tool authority.
2. Tool actions run only if user, tenant, document, and operation are permitted.
3. Prompt length/token/tool budgets are enforced independently.
4. Raw sensitive documents never enter fuzz reports/SIEM.

## 59. Building a multi-layer test suite for the scenario

### Layer 1 — Parser/validator unit

Using `parse_search_body` and tests:

~~~text
query: 0/1/127/128/129 characters
query: ASCII/Unicode/emoji/quotes/markup-like text
limit: 0/1/99/100/101/true/1.0/"1"
sort: newest/name/Name/empty/raw expression
JSON: missing/null/array/object/unknown keys
~~~

Assertions: accurate typed DTO, invalid inputs rejected, zero side effects.

### Layer 2 — Query builder spy and sandbox DB

1. Fuzz valid `query` and assert **SQL source stays invariant**.
2. Fuzz `sort` and verify only one of the two server-owned columns is selected.
3. Verify `limit` passes through the driver-appropriate placeholder.
4. Seed orders for two tenants and confirm only the right tenant is returned.
5. Check empty results and Unicode data preservation.

### Layer 3 — Download/worker boundaries

1. Test IDs of 1/64/65 chars, leading hyphens, slashes, double-encoded separators.
2. Fake storage repo logs lookups; verify invalid IDs trigger none.
3. Fake process runner logs `argv`; verify fixed executable/flags.
4. Cross-tenant valid file IDs denied.
5. Test filename CRLF/Unicode and CSV formula-like cells.

### Layer 4 — Browser DOM and email

1. Verify plain text with `<` and `&` renders accurately.
2. Verify zero added `img`/`script`/`a` nodes from raw notes.
3. If rich HTML has a policy, test allowed/disallowed tags/attrs/URLs.
4. HTML email templates escape text at the sink rather than storing HTML-escaped fields in the DB.
5. SSR JSON initial state contains no literal closing script delimiters.

### Layer 5 — AI tool gateway

1. Mock document texts: normal, instruction-like, near-limit tokens.
2. In-scope tenant/user tool actions succeed properly.
3. Cross-tenant tool actions fail with zero side effects.
4. Retries do not duplicate reports.
5. If real models/tools must run, test strictly in **isolated staging** with controlled costs and permissions.

### Evidence deliverable

~~~text
Suite: boundary-fuzzing-rental-test
Environment: isolated CI fixtures
Sources: search, report download, note, AI document
Sinks: SQL, storage, DOM, email/CSV, tool gateway
Generated cases: bounded by suite config
Oracle: typed contract + query/argv/DOM/authz invariants
Result: pass/fail per test ID, no raw customer payload
Finding: minimal reproduction + seed + owner
Coverage note: parser/provider/runtime versions
~~~

### Evaluating solutions

A solution listing only "100 injection payloads" **without identifying min/max, parser boundaries, expected behavior, and side effects** falls short. A strong solution explains **why just-below/at/just-above cases matter**, which guards are exercised, and which tests prove data **never escapes permissions or becomes unintended syntax**.

## 60. Self-check questions

1. How does boundary value fuzzing differ from pure random data testing?
2. Why define the data contract before choosing N−1/N/N+1?
3. Which kinds of "boundaries" beyond min/max length can lead to injection?
4. How does equivalence partitioning reduce test case counts?
5. How do property-based, mutation, grammar-aware, and coverage-guided fuzzing differ?
6. Why test **source → transforms → sink** instead of only the HTTP validator?
7. How do missing inputs differ from `null` and empty strings?
8. How can boolean `true` and integer `1` be confused in Python?
9. Why test JSON duplicate keys when gateway and backend use different parsers?
10. Can UTF-8 bytes, Unicode code points, and grapheme clusters have distinct limits?
11. Why can 128 emoji equal 512 bytes yet not 512 characters?
12. If a field caps length at 64 characters, what minimum set of lengths should be tested?
13. Does boundary value testing need to test valid values containing `<` or `'`?
14. Why doesn't the keyword `SELECT` prove SQL injection?
15. Is "no crash" enough as an oracle for a security fuzz suite?
16. If a request is rejected after already querying the database, is that PASS or FAIL?
17. When verifying SQL parameter binding, why compare both **query source** and **bound args**?
18. Why can an assertion like `query not in sql_source` produce false failures?
19. For a user-selected `ORDER BY` field, is parameter binding or an identifier allowlist appropriate?
20. How can NoSQL operator injection happen from missing type validation?
21. Does a string containing `$ne` in documentation automatically become a NoSQL operator?
22. Why does testing `limit=1.0` differ from `limit=1` under a strict integer contract?
23. How do JSON depth/list-size thresholds relate to resource exhaustion?
24. Why use a process spy instead of calling real shells when fuzzing file IDs?
25. What can an argument starting with `-` cause even when `shell=false`?
26. Why does a regex-valid path ID still require tenant authorization?
27. How can a percent-encoded slash be interpreted differently across proxy/router/backend?
28. When does post-validation decoding break the assumptions of an earlier check?
29. Why avoid double-decoding just to "normalize" data?
30. How does LDAP filter-value escaping differ from DN/RDN escaping?
31. How should `*` inside an exact-match LDAP input be handled?
32. How does XPath variable binding protect parser boundaries?
33. If an XML parser returns an error after making an outbound fetch, is that PASS?
34. Why are XML depth, entity budgets, and document bytes separate boundaries?
35. What should DOM text assertions check beyond verifying scripts didn't execute?
36. Why shouldn't `textContent` be assumed text-only inside `script`/`style` elements?
37. How must identical input be handled differently across HTML text, URL attributes, and CSS colors?
38. How do JSON API responses differ from JSON embedded in `<script>` at parser boundaries?
39. Why does `</script>` inside a JSON string need HTML-safe serialization when embedded in scripts?
40. Should template-like strings quoted inside docs be compiled as templates?
41. Can HTTP `Content-Disposition` filenames use HTML escaping?
42. Does CSV quoting automatically block spreadsheet formula injection?
43. Should prompt injection fuzzing treat **model text** or **tool authorization side effects** as the primary oracle?
44. How can LLM context token limits differ from character/byte limits?
45. Why do cross-tenant valid-ID tests matter even after schema validation passes?
46. When a worker runs after permissions are revoked, where should permissions be evaluated?
47. Does a timeout response prove the backend produced no side effects?
48. How does stateful fuzzing differ from single-request fuzzing?
49. Is the metamorphic relation "changing `query` always returns identical results" valid? Why or why not?
50. Changing query text must never alter which parts of SQL?
51. How does differential testing uncover inconsistencies between proxy and backend parsers?
52. How does shrinking aid investigation of a fuzz finding?
53. Does a seed shrunk down to a single `*` prove production exploitation?
54. Which metadata must be saved to reproduce a fuzz failure?
55. Why should test corpora include both "weird" valid inputs and invalid inputs?
56. When upgrading a library/parser version, which tests should re-run?
57. How does mutation testing measure oracle quality?
58. Why should mutations dropping guards run only in test-only branches?
59. What risk can a fuzzer lacking resource budgets introduce itself?
60. Which guards prevent accidentally fuzzing production?
61. Why shouldn't metrics use raw payloads as labels?
62. How should a PR fuzz lane differ from a nightly deep fuzz lane?
63. What must simulated fixtures test when the target has no network egress?
64. Should an HTTP 500 during fuzzing automatically be labeled "confirmed injection exploit"?
65. When query source changes unexpectedly, what evidence must be captured before fixing?
66. Why must reviewers separate **validation defects, authorization defects, parser disagreements, and harness bugs**?
67. Can fuzz case count serve as the sole measure of coverage?
68. Why is output data fidelity part of security regression testing?
69. In the SaaS scenario, which boundaries must be verified when the same text renders across web, email, and CSV?
70. When does a boundary fuzzing suite provide trustworthy injection-prevention evidence, and what are its limits?

## Conclusion

**Boundary value fuzzing** begins with understanding **valid values, semantic transition points, and final parsers/sinks**. At each boundary, probe values **just below, equal to, and just above thresholds** across length, bytes, counts, depth, arithmetic, or timing; expand across classes of **missing/null/mistyped values, delimiters, encodings, Unicode, permissions, and states**. When data crosses multiple layers, verify that decode/canonicalization steps never break consistency between checks and consumption.

In injection prevention, trustworthy oracles **never stop at response status**. They prove data remains a **bound value** in SQL/LDAP/XPath, query structures/CLI `argv` stay application-owned, NoSQL filters stay typed, DOM text never becomes HTML, XML parsers never load off-policy external resources, and tool gateways never execute unauthorized directives from untrusted content. For valid fields containing quotes, `<`, or technical keywords, systems should **handle them as ordinary data**, avoiding blacklists that create false positives. Invalid data must be blocked **before side effects**, while valid IDs still require **authorization**.

A strong suite combines **purposeful boundary cases, property/metamorphic invariants, mutation tests, shrinking, and reproducible seed corpora**. Tests run inside **authorized environments with input/runtime/egress limits**, pairing mocks/spies with real-parser integration, redacted logs, and regression fixtures. **Zero findings** does not mean zero vulnerabilities; "ran lots of payloads" also does not replace defining the right **boundaries, oracles, and coverage scope**. Boundary value fuzzing's true value lies in pinpointing **exactly when data is interpreted contrary to contract**, fixing the trust boundary, and preserving verifiable proof across every future change.

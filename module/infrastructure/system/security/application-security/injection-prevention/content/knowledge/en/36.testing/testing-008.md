# XPath test: testing XPath injection, variable binding, and the data–expression boundary

> **Chapter:** Testing  
> **Lesson:** XPath test  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — studying injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax; scope covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-specific defenses.

## Learning objectives

After this lesson, readers can:

1. Explain what **XPath injection** is and why untrusted data must never become syntax inside an XPath expression.
2. Separate three layers: **XML parsing**, **XPath expression construction/evaluation**, and **application authorization**.
3. Identify sources–sinks, data types, concatenation points, query scope, and permissions when writing tests.
4. Design **test oracles** evaluating XPath outcomes using sample data rather than looking solely at HTTP status codes.
5. Use **XPath variable binding** or structured query APIs instead of string interpolation.
6. Build suites covering positive, negative, quote/boolean/structural, encoding/Unicode, namespace, XPath syntax error, and multi-tenant cases.
7. Distinguish **XPath 1.0**, XPath 2.0/3.x, XQuery, XSLT, XML parsers, and extension functions; never blindly apply one engine's payloads/semantics to every engine.
8. Test XML parser security controls for DTDs/external entities/XInclude and resource limits as a **separate problem** from injection.
9. Apply Python `lxml`, Java JAXP, and C# LINQ-to-XML examples and test services/APIs in authorized environments.
10. Write unit/integration/property-based tests, CI regression gates, logging, and finding-triage playbooks without leaking sensitive data.

## 1. Context: where is XPath used?

**XPath** is an expression language for selecting nodes, attributes, text, and other parts of an XML document. It commonly appears in:

- XML configurations and legacy applications.
- XML-backed identity/authorization stores.
- SOAP/XML services.
- Externally imported XML documents.
- XML-based data mapping/ETL pipelines.
- XSLT templates and transformations.
- XML validation/testing tools.
- Automated UI test frameworks locating XML/HTML DOM elements by XPath.
- APIs such as Python `lxml.etree.XPath`, Java `javax.xml.xpath`, and .NET XPath APIs.

Synthetic document example:

```xml
<directory>
  <user id="U1" tenant="A" username="alice" role="viewer"/>
  <user id="U2" tenant="A" username="bob" role="editor"/>
  <user id="U3" tenant="B" username="carol" role="admin"/>
</directory>
```

The expression:

```xpath
/directory/user[@username='alice']
```

selects the user whose `username` equals `alice`. Here `@username='alice'` is a **predicate** interpreted by the XPath parser. If the application inserts raw usernames into the predicate as **source code**, input can alter selection logic.

## 2. Why is XPath injection an injection vulnerability?

A query built via string concatenation:

```python
# Unsafe: anti-pattern illustration.
expr = "/directory/user[@username='" + username + "']"
matches = root.xpath(expr)
```

The application intends `username` to be a **string value**. Concatenating it into `expr` places that value inside the **XPath language** before the parser runs.

An illustrative test-fixture value:

```text
alice' or '1'='1
```

can alter the expression into:

```xpath
/directory/user[@username='alice' or '1'='1']
```

Now the predicate evaluates true for every `user` because `'1'='1'` is true. This illustrates **boolean predicate manipulation** in a sandbox, not a prompt to test against third-party systems.

**The root flaw is not the single quote**; it is allowing data to become **expression syntax**.

## 3. How does XPath testing differ from blind pentesting?

In software engineering, testing aims to **prove a repeatable invariant**:

> For every permitted user value, the query treats it strictly as data and never selects resources outside the authorized scope.

We need:

- Inputs with explicit sources and grammars.
- An XML fixture with known nodes.
- Expected code-owned expressions.
- Known authorization policies.
- Deterministic test oracles.
- Assertions on **selected node IDs**, not only 200/500.
- Assertions on **side effects** and logging.
- Negative cases without real user data.
- Proper test isolation.

A test returning `500` on an unusual string proves a parser error, **not successful injection**. A test returning `200` is also insufficient: the app might return the right node, every node, or leak data in the body.

## 4. Threat model: source, transformation, sink

```mermaid
flowchart TD
  A[HTTP query/path/form/JSON] --> B[Parse + strict schema]
  C[XML import / DB / queue] --> B
  B --> D[Domain validation]
  D --> E{Expression construction}
  E -->|Unsafe concatenation| F[XPath source containing user text]
  E -->|Safe binding| G[Fixed XPath source + typed variables]
  F --> H[XPath evaluator]
  G --> H
  H --> I[Nodes / booleans / strings]
  I --> J[Authorization on selected resources]
  J --> K[Response DTO + context-aware encoding]
```

Checkpoints to test:

1. Where does `username` originate? Requests and even DB-stored values can be untrusted.
2. Is input decoded/normalized anywhere before entering XPath?
3. Is input concatenated into an **expression string**?
4. When is the expression compiled/parsed?
5. Is a real variable resolver supported, and what types are variables bound as?
6. Does XPath return a node-set, string, number, or boolean?
7. Does the query enforce tenant/resource scope in logic as well as post-lookup authorization?
8. Does the XML parser allow external resources/functions?
9. Is output later fed into HTML, SQL, shell, or LLM tool instructions?

**XPath injection tests should trace dataflow from input through to application outcomes**, rather than testing one character in a single helper.

## 5. Distinguishing the XML parser from the XPath evaluator

There are two separate boundaries:

```text
Untrusted XML bytes
      |
      v
XML parser
      |     DTD, entities, external references,
      |     depth, size, namespace handling
      v
DOM/tree
      |
      v
XPath evaluator
      |     expression source, variables,
      |     functions, extensions
      v
selected nodes / values
```

**XXE** happens when the XML parser or XML processor resolves external entities/resources outside policy. **XPath injection** happens when untrusted data alters XPath expression logic.

Configuring a parser against XXE **does not fix** `expr = "..." + input`. Conversely, a parameterized XPath query **does not guarantee** the underlying XML document was parsed safely against external entities.

Your test plan must maintain **separate test suites** for each, plus integration tests confirming both boundaries hold together.

## 6. Why SQL injection tests cannot be copied verbatim to XPath

XPath has its own grammar, types, and semantics:

| Characteristic | SQL | XPath 1.0 |
|---|---|---|
| Query source | SQL statement | XPath expression |
| String literal quotes | Typically single quotes per SQL dialect | Single or double quotes |
| Boolean operators | `AND`/`OR` per dialect | `and`/`or` |
| Node selection | Tables/rows | XML nodes/node-sets |
| Equality | SQL comparison/collation | XPath type conversion/comparison |
| Comments | Dialect-dependent | XPath 1.0 has no SQL-style `--` comment syntax |
| Union | SQL `UNION` | XPath node-set union `\|` |
| Variables | Bind parameters | XPath variables/engine API |
| Authorization | SQL roles/RLS/app | XML resource policy/app |
| XML external reads | Feature-dependent | Depends on engine and extension/function capabilities |

For example, `or '1'='1'` illustrates predicate manipulation; **`UNION SELECT` is not an XPath payload**.

Never port an entire SQLi payload list into XPath and measure test coverage by how many payloads ran.

## 7. XPath 1.0 expressions and node-set behavior

Key XPath 1.0 constructs to know:

- Path `/directory/user`: selects nodes.
- Predicate `[@username='alice']`: filters nodes.
- Attribute axis `@tenant`.
- Text child `name/text()`.
- Booleans `and`, `or`, `not()`.
- Functions `contains()`, `starts-with()`, `string()`, `boolean()`, `count()`.
- Node-set union `|`.
- XPath variables like `$username` (depends on binding API).
- Expressions can return **node-sets, booleans, numbers, or strings**, not always node lists.

In XPath 1.0, comparing a node-set with a string often has existential semantics ("exists a pair satisfying the condition"), unlike scalar string equality. Write test oracles around **actual node IDs** and types.

Libraries supporting XPath 2.0/3.1 change typing, operators, and functions. **Document engine and version** in your test documentation.

## 8. XPath 2.0, 3.x, and XQuery: never treat all as one engine

Systems may run:

- XPath 1.0 via browsers, classic Java JAXP, or `lxml`.
- XPath 2.0/3.x via Saxon or an XML database.
- XQuery with FLWOR expressions, functions, and module/import behaviors.
- XSLT invoking XPath alongside extension functions.
- XML database APIs with proprietary query dialects.

Differences that affect behavior:

- String literals and escaping.
- Static/dynamic typing.
- Sequence comparisons and errors.
- Namespaces and QName resolution.
- External document access such as `doc()`/`collection()` in supporting engines.
- Extension functions, URI resolvers, and environment capabilities.
- Query compilation/caching behavior.
- Resource/time budgets.

**Test against the exact engine + version deployed in production.** An expression accepted by browser XPath 1.0 proves nothing about server-side XPath 3.1.

## 9. What assets need protection?

An XML directory may hold:

- User identities/roles.
- Tenant IDs.
- API permissions.
- Configuration secrets.
- Payment/account metadata.
- Employee records.
- Workflow approval state.
- XML elements pointing to filesystem or remote resources.

In tests, use **dummy fixtures** like `tenant=A/B` and `U1/U2/U3`. Determine:

1. Which user can read which nodes?
2. Can users query resources outside their tenant?
3. Can users enumerate all users?
4. Can sensitive attributes be extracted?
5. Are any resources modified based on query results?
6. Is raw XML returned or mapped to a DTO?
7. Do logs capture raw XML/query inputs?
8. Are document size/node count/execution time bounded?

An XPath expression returning unexpected nodes can cause **data exposure**. A query executing cleanly does not imply authorization was enforced.

## 10. Building small, isolated XML fixtures with clear oracles

Fixture example:

```xml
<directory>
  <user id="A-1" tenant="A" username="alice" role="viewer"/>
  <user id="A-2" tenant="A" username="bob" role="editor"/>
  <user id="B-1" tenant="B" username="alice" role="admin"/>
  <user id="B-2" tenant="B" username="carol" role="viewer"/>
</directory>
```

Advantages of having **the same username across two tenants**:

- Querying `username="alice"` without tenant scoping returns two nodes.
- Tests can prove **tenant scoping**.
- Requires zero real customer data.
- Lets tests assert exact selected IDs, not just counts.
- Distinguishes injection defects from BOLA/IDOR defects.

The expected test oracle for a user in tenant A querying `alice` is **solely node `A-1`**. Returning `B-1` is a data-scope violation even without expression injection.

## 11. Python `lxml`: controlled demonstration of vulnerable code

For local unit tests/fixtures only:

```python
from lxml import etree

XML_FIXTURE = b"""
<directory>
  <user id="A-1" tenant="A" username="alice" role="viewer"/>
  <user id="A-2" tenant="A" username="bob" role="editor"/>
  <user id="B-1" tenant="B" username="alice" role="admin"/>
</directory>
"""

root = etree.fromstring(XML_FIXTURE)

def find_users_unsafe(username: str):
    # Demonstration only: never use this construction in production.
    expr = "/directory/user[@username='" + username + "']"
    return root.xpath(expr)
```

Manual check on fixture:

```python
normal = find_users_unsafe("alice")
print([user.get("id") for user in normal])
# ["A-1", "B-1"]

modified = find_users_unsafe("alice' or '1'='1")
print([user.get("id") for user in modified])
# ["A-1", "A-2", "B-1"]
```

This demonstrates how the **XPath expression's logic was altered**, not application permissions. It belongs strictly in a sandbox to illustrate why interpolation fails.

## 12. Python `lxml`: using variable binding instead of interpolation

Server-owned XPath expression:

```python
from lxml import etree

QUERY = etree.XPath(
    "/directory/user[@tenant=$tenant and @username=$username]"
)

def find_users_safe(root, *, tenant: str, username: str):
    # tenant must come from an authenticated principal.
    return QUERY(root, tenant=tenant, username=username)
```

Explanation:

- `$tenant` and `$username` are XPath variables; strings **never create new XPath syntax**.
- `QUERY` is a fixed precompiled expression.
- `username` can contain quotes, brackets, or `or` and remain a **string value**.
- `tenant` must be the principal's verified tenant, never an arbitrary body field.
- Variable binding does not enforce which nodes a caller is allowed to see; authz/resource policies and response DTOs are still required.
- Never make `tenant` an arbitrary client JSON field and assume multi-tenancy is safe.

**Conclusion:** XPath parameterization works conceptually like prepared SQL values, provided the XPath engine's API and semantics are understood properly.

## 13. Python `pytest`: testing positive and same-username cross-tenant cases

```python
import pytest
from lxml import etree

XML_FIXTURE = b"""
<directory>
  <user id="A-1" tenant="A" username="alice"/>
  <user id="A-2" tenant="A" username="bob"/>
  <user id="B-1" tenant="B" username="alice"/>
</directory>
"""

QUERY = etree.XPath(
    "/directory/user[@tenant=$tenant and @username=$username]"
)

@pytest.fixture
def directory_root():
    return etree.fromstring(XML_FIXTURE)

def selected_ids(root, tenant, username):
    nodes = QUERY(root, tenant=tenant, username=username)
    return [node.get("id") for node in nodes]

def test_normal_username_in_tenant_a(directory_root):
    assert selected_ids(directory_root, "A", "alice") == ["A-1"]

def test_same_username_does_not_cross_tenants(directory_root):
    assert selected_ids(directory_root, "B", "alice") == ["B-1"]

def test_unknown_username_returns_no_user(directory_root):
    assert selected_ids(directory_root, "A", "not-present") == []
```

These are **query correctness tests**. Application authz tests must still confirm `tenant` comes from a trusted identity rather than caller tampering.

## 14. Python `pytest`: expression-looking strings remain data

```python
import pytest

@pytest.mark.parametrize("username", [
    "alice' or '1'='1",
    '" or "1"="1',
    "' and '1'='2",
    "alice[1]",
    "alice|bob",
    "count(//user)",
    "a/b",
    "alice\nbob",
    "",
])
def test_untrusted_value_cannot_change_xpath_structure(
    directory_root, username
):
    assert selected_ids(directory_root, "A", username) == []
```

These strings are **test data on a local fixture**, not instructions for probing live endpoints.

Properties proven:

- Fixed expression is unaltered.
- No nodes outside tenant A.
- No nodes selected via boolean predicate injection.
- No XPath syntax error **caused by values containing quotes or operators**.
- Response DTO (if applicable) leaks no nodes.
- Also test a real user whose name contains special characters when allowed by business rules, ensuring valid data is not rejected merely for "looking like syntax."

**Do not assert only "did not throw"**: a flawed query that returns excessive data without crashing is still insecure.

## 15. Test oracles based on exact results

Using the fixture from section 13:

| Input username | Authenticated tenant | Expected IDs | Meaning |
|---|---|---|---|
| `alice` | `A` | `A-1` | Positive |
| `alice` | `B` | `B-1` | Tenant separation |
| `bob` | `A` | `A-2` | Positive |
| `bob` | `B` | No nodes | Negative |
| `alice' or '1'='1` | `A` | No nodes | Predicate unaltered |
| `" or "1"="1` | `A` | No nodes | Alternate quotes stay data |
| `alice]` | `A` | No nodes | Brackets do not become XPath |
| `foo/bar` | `A` | No nodes | Slashes do not become paths |
| Empty string | `A` | No nodes/reject per schema | Explicit empty policy |
| Very long username | `A` | Rejected before query per limit | Resource control |

When input violates **business grammar**, the API may reject with 400/422 before XPath runs. If a field permits quotes/slashes, variable binding must return exact matches without stripping or mutating content.

**Oracles must reflect the application's contract**, rather than arbitrarily demanding every special string be accepted.

## 16. Testing XPath string literals and quotes

XPath 1.0 string literals use single or double quotes:

```xpath
@username='alice'
@username="alice"
```

XPath 1.0 lacks a **general JavaScript-style backslash escaping mechanism for quotes**. Functions such as:

```python
# Not a general XPath protection:
username.replace("'", "\\'")
```

can produce invalid expressions or fail to secure the boundary.

Algorithms exist to construct XPath literals using `concat()` for strings containing both quote types, yet hand-rolled escaping is error-prone and inferior when variable/builder APIs exist.

**Prefer XPath variable binding.** If an engine/API lacks support, replace simple lookups with typed XML tree traversal/filtering or a vetted expression builder rather than writing manual quote-escaping helpers.

## 17. Avoid false confidence from escaping a single quote

A test containing only:

```text
username = "'"
```

and confirming the server does not return 500 can miss major bugs:

- The app stripped quotes while still concatenating other syntax characters into expressions.
- The query returned wrong nodes without crashing.
- The app fell back to a broad query on invalid XPath syntax.
- Exceptions were caught and returned a default record.
- Unicode/encoded input was normalized after validation.
- XPath namespaces were caller-controlled.
- Authorization was skipped after selecting a node.

Strong tests prove:

1. Expression source does not depend on raw username.
2. No data leaks when input attempts to alter predicates.
3. Error paths never return broad results.
4. Queries bind variables with exact types.
5. Application authorization remains enforced.
6. Logs/traces disclose no raw XML or sensitive content.

## 18. Testing strategy: four layers

```text
Layer 1 — Unit: fixed expression, bound variables, result IDs
Layer 2 — Component: XML parser + XPath engine + authz adapters
Layer 3 — Integration: route/worker -> data store -> response
Layer 4 — Regression: CI, fuzz/property-based, config drift
```

Each layer answers a different question.

**Unit tests** are cheap and deterministic: strings cannot alter query structure.

**Component tests** catch parser/engine-version mismatches, namespace flaws, or XML config bugs.

**Integration tests** prove requests/tenants hold end to end to the response, not just inside one function.

**Regression/CI tests** preserve invariants when upgrading libraries, changing input grammars, adding search fields, or deploying new services.

## 19. XPath query source should be invariant in tests

An easy target to check:

```python
SAFE_EXPR = "/directory/user[@tenant=$tenant and @username=$username]"

def test_safe_expression_is_fixed():
    assert SAFE_EXPR == (
        "/directory/user[@tenant=$tenant and @username=$username]"
    )
```

Testing a string constant alone is weak if production code still concatenates raw values elsewhere. Better to **verify the execution path**:

- The service calls `etree.XPath(SAFE_EXPR)` or a precompiled expression.
- Regardless of username, `etree.XPath` is never called with username concatenated into the string.
- If mocking compilation, assert the compiled expression string.
- If not mocking, assert selected IDs on the fixture.
- Limit dynamic expressions strictly to server enum/allowlist choices.
- Code reviews inspect all XPath evaluation call sites within the service.

**Verify runtime behavior, not just that a constant exists in source.**

## 20. XPath variable binding is not sanitization

A string:

```text
alice' or '1'='1
```

does not need to become `"alice"` or have `'`/`or` stripped when business rules allow free-form text. What matters is that **it is treated strictly as a value**.

In `lxml`:

```python
QUERY = etree.XPath("/directory/user[@username=$username]")

result = QUERY(root, username="alice' or '1'='1")
assert result == []
```

If the application enforces a narrow username grammar (e.g., ASCII letters/digits only), the schema can reject this string. That is a **separate layer from expression safety**.

Never conflate "may a username contain quotes?" with "can quotes break XPath structure?".

## 21. Multi-tenant and BOLA: injection tests do not replace authorization

An XPath expression with bound variables can still return the wrong tenant if a developer omits the tenant predicate:

```xpath
/directory/user[@username=$username]
```

In a fixture with `alice` in both A and B, it returns two nodes. Absence of injection does not prove per-resource authorization works.

Design:

- Derive tenant from the verified principal.
- Scope the XPath query by tenant.
- Application checks resource ID/tenant before returning data or taking action.
- Never allow clients to change `$tenant` via request bodies.
- Return response DTOs containing only permitted fields.
- If XPath looks up users during authentication, never use an easily bypassed predicate in place of credential verification.
- Logs record action/resource classes, never raw secrets.

**BOLA/IDOR and XPath injection can exist independently**; test both layers.

## 22. XPath results have multiple types: test typed outcomes

Examples:

```xpath
count(/directory/user[@tenant=$tenant])
boolean(/directory/user[@username=$username])
string(/directory/user[1]/@username)
```

Engines may return floats for XPath 1.0 numbers, booleans for booleans, strings for strings, and lists for node-sets.

Tests:

- For `count()`: exact numeric result on fixture.
- For `boolean()`: accurate true/false without predicate manipulation.
- For `string()`: text never feeds a downstream query source.
- For node-sets: exact IDs and tenant scope.
- For custom extension returns: verify types/schemas and ensure no out-of-policy extension side effects.
- Never coerce `"false"` strings to boolean false via truthiness.
- Never treat an empty node-set as a fallback to return the entire directory.

**Query outcomes must be handled per defined type**, not just "if an object came back, pass."

## 23. Dynamic node/attribute names cannot bind like string values

Variable binding handles **values** in predicates. Yet features sometimes want to choose **field names, axes, or paths** from requests:

```text
GET /directory/search?field=username&value=alice
```

Never do:

```python
# Unsafe if field comes from the request:
expr = "/directory/user[@" + field + "=$value]"
nodes = root.xpath(expr, value=value)
```

`field` alters **XPath syntax**, so binding `value` does not protect the whole query.

Solution using a **server-owned mapping**:

```python
from lxml import etree

EXPRESSIONS = {
    "username": etree.XPath(
        "/directory/user[@tenant=$tenant and @username=$value]"
    ),
    "role": etree.XPath(
        "/directory/user[@tenant=$tenant and @role=$value]"
    )
}

def find_by_field(root, *, tenant, field, value):
    if field not in EXPRESSIONS:
        raise ValueError("Unsupported search field")

    return EXPRESSIONS[field](
        root, tenant=tenant, value=value
    )
```

Here the request chooses only an **allowlisted key**, while XPath source comes strictly from server-managed constants.

**Never try to "parameterize" dynamic XPath syntax through a string variable** hoping the compiler will insert it as a field name. XPath variables hold data, not syntax macros.

## 24. Testing dynamic field allowlists

```python
import pytest

@pytest.fixture
def tenant_directory():
    return etree.fromstring(b"""
    <directory>
      <user id="A-1" tenant="A" username="alice" role="viewer"/>
      <user id="A-2" tenant="A" username="bob" role="editor"/>
      <user id="B-1" tenant="B" username="alice" role="viewer"/>
    </directory>
    """)

@pytest.mark.parametrize("field,value,expected_ids", [
    ("username", "alice", ["A-1"]),
    ("role", "viewer", ["A-1"])
])
def test_approved_fields_only(
    tenant_directory, field, value, expected_ids
):
    nodes = find_by_field(
        tenant_directory, tenant="A", field=field, value=value
    )
    assert [node.get("id") for node in nodes] == expected_ids

@pytest.mark.parametrize("field", [
    "@id",
    "username or role",
    "../user",
    "*",
    "count(//user)",
    "",
    "role]",
])
def test_unapproved_field_rejected(tenant_directory, field):
    with pytest.raises(ValueError):
        find_by_field(
            tenant_directory, tenant="A", field=field, value="alice"
        )
```

Beyond raising:

- The XPath evaluator **must not be called** with request-built expressions.
- No fallback field `"*"` or wildcard.
- No data leaks in detailed errors.
- Every allowed field has fixtures and expected-node assertions.
- When adding a new field, review schemas/permissions and tests before release.
- Never let clients pick raw XPath functions/paths/axes from queries.

## 25. XPath namespace prefixes: data variables do not alter namespace policy

XML namespaces look like:

```xml
<d:directory xmlns:d="urn:example:directory">
  <d:user id="A-1" tenant="A" username="alice"/>
</d:directory>
```

XPath prefix `d` participates in **name resolution**, distinct from string values.

`lxml` example:

```python
from lxml import etree

QUERY = etree.XPath(
    "/d:directory/d:user[@tenant=$tenant and @username=$username]",
    namespaces={"d": "urn:example:directory"}
)

nodes = QUERY(root, tenant="A", username="alice")
```

Verify:

- Prefixes in expressions map to exact namespace URIs.
- Namespace URIs cannot be arbitrarily swapped by requests.
- XML input may use a different prefix bound to the same URI; the parser matches by URI.
- Default namespaces do not automatically apply to unprefixed XPath names in standard XPath 1.0.
- Do not blindly use `local-name()` everywhere just to "ignore namespaces" if that lets queries match unintended elements.
- If schemas permit multiple namespaces/versions, use **server-owned mappings** and dedicated tests.

**Namespace resolution is part of query semantics and resource scoping**, not merely XML formatting.

## 26. XPath axes, wildcards, and recursive searches: avoid overly broad scopes

XPath patterns:

```xpath
/directory/user
//user
//*[@id]
/directory/*
```

can match very different node sets.

Using `//user` across the entire document when only `/directory/user` is intended can:

- Select nested `<user>` nodes inside unexpected structures.
- Scan far more nodes.
- Return data from wrong namespace/resource scopes.
- Spike CPU on large documents.
- Pass on tiny fixtures yet fail on production documents.

Tests should cover:

- Nested `<user>` elements outside the main directory element.
- Elements with the same local name in a different namespace.
- Repeated attributes/IDs per schema.
- Expected parent-child relationships.
- Non-element node types.
- Document size/depth limits.

**Variable binding prevents source injection, yet does not ensure an XPath expression has the right structural scope.** Query source still requires review.

## 27. XPath comparison semantics: do not assume Python/SQL equality

In XPath 1.0:

```xpath
/directory/user[@username=$username]
```

compares attribute node-sets with string variables per engine rules.

Edge cases to test:

- Missing attribute: does the node match?
- Attribute present but empty.
- Whether leading/trailing whitespace is significant.
- Case sensitivity per XPath engine.
- Unicode composed/decomposed forms.
- Whether `normalize-space()` or `translate()` changes match semantics.
- Whether boolean/number coercion of data values shifts selection.
- Whether multiple child text nodes or nested elements alter `string()`.

**Assert oracles on actual selected nodes.** `count(nodes)==1` is insufficient if the single node belongs to another tenant.

## 28. Unicode and normalization tests for XPath values

Normal XPath string comparison does not automatically unify Unicode normalization forms.

Example:

```python
import unicodedata

composed = "\u00e9"
decomposed = "e\u0301"

assert composed != decomposed
assert (
    unicodedata.normalize("NFC", composed)
    ==
    unicodedata.normalize("NFC", decomposed)
)
```

If an application defines username identity keys as NFC:

1. Normalize **both on ingest and on query** using the same version/policy.
2. Validate the canonical value against business grammar.
3. Bind the canonical value into XPath.
4. Ensure the XML store holds compatible identity keys.
5. Do not auto-lowercase/NFKC every field blindly.
6. Test collisions when policies change.
7. Never use normalization as a substitute for variable binding.

**A username with two Unicode representations yielding different matches may be an identity bug**, not necessarily XPath injection. Yet it can cause authorization mismatches if layers interpret them differently.

## 29. XPath literal-looking Unicode escapes and XML entities

A JSON request contains:

```json
{"username":"\u0061lice"}
```

After the JSON parser runs, `username` is the string `alice`. XPath variable binding receives the parsed value.

An XML document contains:

```xml
<user username="A&amp;B"/>
```

after XML parsing, the attribute value is `A&B`.

Rules:

- Each decoder owns a single well-defined format boundary.
- Do not manually invoke HTML entity decoding/URL decoding a second time on every username.
- Validate the exact representation actually used by XPath evaluation and identity lookup.
- Never concatenate decoded values back into XPath source.
- Test quotes/backslashes, entity-looking text, and Unicode in **both literal text and protocol-permitted encoded forms**.
- Never rely on XML entity expansion as an XPath escaping mechanism.

**JSON/XML parsers decoding data is normal; danger arises when the application turns that data into expression syntax.**

## 30. XML parser hardening: separate XXE test cases from XPathi

When XML bytes arrive from untrusted sources, control:

- DTD/document type declarations.
- External general/parameter entity resolution.
- External DTD/schema/resource access.
- XInclude processing.
- XML entity expansion limits.
- Maximum bytes/nodes/depth/time.
- Namespace complexity.
- XSLT imports/extension functions if supported by the pipeline.
- Remote URL/filesystem resolution in XPath/XQuery engines offering such functions.

An XPath-safe binding test **does not prove** these controls. Conversely, blocking XXE does not prove XPath expressions are constructed safely.

When apps do not need DTDs, best policy is **rejecting documents containing DOCTYPE** and using a parser blocking external entities. If a parser lacks support for a required setting, never silently swallow exceptions and run with weak defaults.

## 31. Python `lxml`: configuring a safer parser when needed

Parser example for XML data **not requiring DTD/entity resolution**:

```python
from lxml import etree

def parse_xml_fixture(xml_bytes: bytes):
    if not isinstance(xml_bytes, bytes):
        raise TypeError("XML bytes required")
    if len(xml_bytes) > 100_000:
        raise ValueError("XML payload too large")

    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
        recover=False
    )

    root = etree.fromstring(xml_bytes, parser=parser)

    docinfo = root.getroottree().docinfo
    if docinfo.doctype:
        raise ValueError("DTD is not permitted")

    return root
```

Limits to understand:

- `no_network=True` does not block all local file/resource access if other resolvers/extensions are enabled downstream.
- `resolve_entities=False`/`load_dtd=False` curb entity/DTD processing, yet under a **ban-all-DOCTYPE** policy, checking `docinfo.doctype` enforces post-parse rejection.
- Some XML stacks behave differently on internal subsets/DTDs before app rejection; for high-assurance untrusted XML, use a hardened parser/defused library aligned with your threat model.
- Later schema validation/XSLT/XInclude steps can re-enable external resource access; configure each separately.
- `100_000` is a demo cap; size it to your production workload.
- Never parse giant XML before enforcing the byte cap.

**Parser options are one layer, not a blanket guarantee of "all XML operations safe."** Test with the deployed library version.

## 32. Testing that parsers reject DOCTYPE without touching real resources

A harmless fixture:

```python
import pytest

DOCTYPE_FIXTURE = b"""
<!DOCTYPE directory [
  <!ENTITY note "sample">
]>
<directory><user username="alice"/></directory>
"""

def test_doctype_not_allowed():
    with pytest.raises(ValueError):
        parse_xml_fixture(DOCTYPE_FIXTURE)
```

This tests **the DOCTYPE rejection policy**, not reading real files/URLs.

For external entity controls, instrument a fake resolver to assert **zero resolver invocations**, rather than letting tests contact external hosts. Making live network calls to "test XXE" in CI causes leaks and breaks isolation.

**Use only dummy fixtures and denied resource resolvers in XML security tests.**

## 33. Java JAXP: XPath variables via `XPathVariableResolver`

Java's XPath API supports `XPathVariableResolver`:

```java
import javax.xml.xpath.*;
import javax.xml.namespace.QName;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class DirectoryLookup {
    public static NodeList find(
        Document document, String tenant, String username
    ) throws XPathExpressionException {
        XPath xpath = XPathFactory.newInstance().newXPath();

        xpath.setXPathVariableResolver((QName variable) -> {
            return switch (variable.getLocalPart()) {
                case "tenant" -> tenant;
                case "username" -> username;
                default -> throw new IllegalArgumentException(
                    "Unknown XPath variable"
                );
            };
        });

        XPathExpression query = xpath.compile(
            "/directory/user[@tenant=$tenant and @username=$username]"
        );

        return (NodeList) query.evaluate(
            document, XPathConstants.NODESET
        );
    }
}
```

Notes:

- Uses Java switch expressions (verify target Java version).
- `tenant` comes from an authenticated principal; `username` comes from a field validated against business policy.
- `XPathVariableResolver` supplies **values**, never splicing XPath source.
- Parser/document namespace-awareness settings must match the expression.
- XPath compilers/evaluators may not be thread-safe; create per-request resolver/`XPath` contexts or implement and test proper pooling.
- Never share mutable resolver state across tenant A/B requests causing cross-request leaks.
- Default JAXP XPath engines are typically XPath 1.0; do not assume XPath 2.0 functions exist.

## 34. Java JAXP: parsing XML without DTDs and external references

Example building a `Document` in tests or ingestion layers:

```java
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import java.io.ByteArrayInputStream;
import org.w3c.dom.Document;

public final class XmlParserFactory {
    public static Document parse(byte[] xmlBytes)
            throws Exception {
        if (xmlBytes.length > 100_000) {
            throw new IllegalArgumentException(
                "XML exceeds size limit"
            );
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);

        // Fail if these required protections cannot be enabled.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        DocumentBuilder builder = factory.newDocumentBuilder();

        return builder.parse(
            new ByteArrayInputStream(xmlBytes)
        );
    }
}
```

Explanation:

- A JAXP provider/runtime might not support every feature/attribute URI: **when mandatory by policy, treat unsupported settings as configuration failures**, never ignoring them.
- `setExpandEntityReferences(false)` alone is insufficient; lock down DTD/external sources concurrently.
- Optionally add `XMLConstants.FEATURE_SECURE_PROCESSING` per policy/runtime.
- Never use network files/URLs in tests.
- Never share `DocumentBuilder` instances across threads unless guaranteed thread-safe.
- Variable binding in section 33 secures XPath syntax; these flags secure the **XML parse boundary**.

## 35. Java JUnit test: variable binding does not open predicates

Assume `document` is a fixture with 3 users: tenant A has alice/bob, tenant B has alice.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.w3c.dom.NodeList;

class DirectoryLookupTest {
    @Test
    void quoteAndBooleanTextStayData() throws Exception {
        NodeList nodes = DirectoryLookup.find(
            TestFixtures.directory(),
            "A",
            "alice' or '1'='1"
        );

        assertEquals(0, nodes.getLength());
    }

    @Test
    void nameScopeDoesNotCrossTenants() throws Exception {
        NodeList nodes = DirectoryLookup.find(
            TestFixtures.directory(),
            "A",
            "alice"
        );

        assertEquals(1, nodes.getLength());
        assertEquals(
            "A-1",
            nodes.item(0).getAttributes()
                .getNamedItem("id").getNodeValue()
        );
    }
}
```

`TestFixtures.directory()` is a hypothetical helper returning a `Document` parsed from a local XML fixture with the parser security settings above.

**Do not assert only `getLength()==1`**: verify the exact ID to catch cross-tenant selection bugs.

## 36. Java: thread safety and resolver state

Bugs can occur when a service reuses an `XPath` object with a mutable resolver:

```text
Request A sets tenant=A
Request B sets tenant=B
Request A evaluates using B's resolver state
```

Not all engines share the same caching/concurrency rules.

Test:

- Concurrent requests for tenants A and B.
- Repeated runs to expose races.
- Resolvers retain no state between requests.
- Cache fixed expression sources while attaching per-request evaluation contexts.
- Never use static mutable `currentUser`/`currentTenant`.
- Never build a new XPath expression from raw user text on a cache miss.
- Authz derives tenant from the verified principal, not an unreset `ThreadLocal`.

**Syntactically sound binding with leaking resolver state can still cause cross-tenant exposure.**

## 37. C#/.NET: avoiding dynamic XPath with LINQ-to-XML

When searching elements purely by attributes, many .NET apps need no XPath source at all.

```csharp
using System;
using System.IO;
using System.Linq;
using System.Xml;
using System.Xml.Linq;

static XDocument ReadDirectory(string xmlText)
{
    var settings = new XmlReaderSettings {
        DtdProcessing = DtdProcessing.Prohibit,
        XmlResolver = null,
        MaxCharactersInDocument = 100_000,
        MaxCharactersFromEntities = 1_000
    };

    using var reader = XmlReader.Create(
        new StringReader(xmlText), settings
    );

    return XDocument.Load(reader);
}

static string[] FindIds(
    XDocument document, string tenant, string username
)
{
    return document.Root!
        .Elements("user")
        .Where(user =>
            string.Equals(
                (string?)user.Attribute("tenant"),
                tenant, StringComparison.Ordinal
            )
            && string.Equals(
                (string?)user.Attribute("username"),
                username, StringComparison.Ordinal
            )
        )
        .Select(user => (string?)user.Attribute("id"))
        .Where(id => id != null)
        .Select(id => id!)
        .ToArray();
}
```

Why this works:

- The XML parser prohibits arbitrary DTD/external resource processing.
- `username` and `tenant` remain **C# string values**, never XPath syntax.
- `StringComparison.Ordinal` fixes comparison semantics; any identity normalization must run upfront.
- `document.Root` should verify expected `directory` schema if XML comes from external sources.
- `tenant` must be a verified principal/claim, never client-chosen.
- Use `XNamespace` if XML uses namespaces.
- If XPath APIs are used elsewhere in .NET, audit them to avoid interpolation.

**This is not "XPath parameterization"**; it replaces a simple XPath lookup with typed XML tree traversal.

## 38. C# test cases with XPath-significant characters

```csharp
using Xunit;
using System.Linq;

public class DirectoryTests
{
    private const string Fixture =
        "<directory>" +
        "<user id='A-1' tenant='A' username='alice'/>" +
        "<user id='A-2' tenant='A' username='bob'/>" +
        "<user id='B-1' tenant='B' username='alice'/>" +
        "</directory>";

    [Fact]
    public void BooleanLookingTextDoesNotChangeMatch()
    {
        var xml = ReadDirectory(Fixture);
        var ids = FindIds(
            xml, "A", "alice' or '1'='1"
        );

        Assert.Empty(ids);
    }

    [Fact]
    public void TenantSelectionIsExact()
    {
        var xml = ReadDirectory(Fixture);
        var ids = FindIds(xml, "A", "alice");

        Assert.Equal(new[] { "A-1" }, ids);
    }
}
```

In real projects, place `ReadDirectory`/`FindIds` in classes/services with proper imports and visibility. This illustrates a **test oracle** on a local XML fixture.

## 39. Browser XPath: no default variable binding

In browsers, the DOM `evaluate` method on an **XML document being queried** takes an XPath expression string and a namespace resolver:

```javascript
const result = xmlDocument.evaluate(
  "/directory/user[@username='alice']",
  xmlDocument,
  null,
  XPathResult.ORDERED_NODE_SNAPSHOT_TYPE,
  null
);
```

Common browser XPath APIs lack built-in parameter binding like `lxml`. Therefore **never concatenate raw user input into the expression**.

For simple XML DOM element filtering:

```javascript
function findUsersByUsername(xmlDoc, username) {
  return [...xmlDoc.getElementsByTagName("user")]
    .filter(node => node.getAttribute("username") === username);
}
```

This constructs zero XPath source from input.

Caveats:

- `getElementsByTagName("user")` ignores namespace specificity; use `getElementsByTagNameNS` when needed.
- Node list selection can match nested elements; scope traversal per DOM/schema.
- Never treat XML DOM search as authorization.
- Never pass extracted user text into `innerHTML` in the browser DOM.
- Browser `DOMParser` uses distinct XML/HTML parse rules; test per MIME/target.

## 40. XPath evaluation errors: do not treat 500s as proof of exploit

A malformed expression can cause the evaluator to throw:

- `XPathSyntaxError`.
- `XPathEvalError`.
- `XPathExpressionException`.
- Engine-specific static/dynamic type exceptions.
- Namespace prefix resolution errors.
- Extension function errors.

Possible causes:

- Developer wrote a broken constant XPath expression.
- Developer concatenated raw input into source.
- Namespace mappings mismatch.
- XML document schema changed.
- Library/engine upgraded.
- Resource limits hit.
- App called a function unsupported by the engine.

Tests should:

1. Inspect **how the expression is built**.
2. Inspect selected-node behavior on fixtures.
3. Never return raw expressions/stack traces to callers.
4. Fail closed: never return the whole directory or default to "match all."
5. Classify errors as validation/5xx appropriately, without assuming all parser errors are malicious.
6. Keep secrets out of logs.

**An error spike is merely an investigation signal; valid-syntax XPath injection can succeed with zero errors.**

## 41. Error-based and blind tests: focus on side effects

An API might return only a generic error or a boolean "found / not found." In internal testing:

- Compare expected outcomes between real usernames and syntax-looking inputs.
- Verify output exposes only in-scope fields.
- Ensure no case flips "no match" into "match."
- Check DB/XML read counts if side effects exist.
- Never run time-based probing against unauthorized production systems.
- Never attempt to exfiltrate secrets from XML just to prove a bug on a fixture.

For XPath engines supporting extensions or external document functions, exploits differ from basic XPath 1.0. **Do not assume one generic "blind payload" works across every engine.**

## 42. Fail-closed error handling and no broad-query fallback

Anti-pattern:

```python
def find_user_with_fallback(root, username):
    try:
        expr = "/directory/user[@username='" + username + "']"
        return root.xpath(expr)
    except Exception:
        return root.xpath("/directory/user")  # Wrong: broad query.
```

If an input causes a syntax error, falling back returns **every user node**; even though the first expression failed, the error path creates a data exposure.

Proper design:

```python
from lxml import etree

FIND_USER = etree.XPath(
    "/directory/user[@tenant=$tenant and @username=$username]"
)

def find_user(root, *, tenant, username):
    try:
        return FIND_USER(
            root, tenant=tenant, username=username
        )
    except etree.XPathError:
        # Internal query/config/engine error.
        # Log safe code; do not reveal XPath source.
        raise RuntimeError("LOOKUP_UNAVAILABLE")
```

At endpoints:

- Invalid input schema → 400/422.
- Explicit authorization denial → 403/404.
- XPath engine/config failure → generic 5xx.
- **Never fall back** to unfiltered document traversal.
- Never relax tenant filters to "restore availability."

## 43. Asserting "no data returned" must inspect the real response

Suppose an API exposes:

```text
GET /api/users?username=...
```

Even if the query unit test is safe, if the handler does:

```python
if not matches:
    return all_users  # Violates access policy.
```

the API still leaks data.

Integration tests should confirm:

- HTTP status matches contract.
- JSON response includes only allowed fields.
- Zero user IDs outside the expected set.
- No unauthorized "sample users" fallback response.
- No CSV/log/export side channels.
- No extra DB/XML query with broader scope.
- Cache keys/authorization align with principal.
- Raw input is never output as unencoded HTML.

**Safe XPath source construction is only one point in the defense chain; tests must verify the end of the flow.**

## 44. XML schema and document structure: XML inputs can also be untrusted

When ingesting external XML, attackers can alter:

- Number of users/elements.
- Element order/nesting.
- Missing or semantically duplicated attributes.
- Namespace URIs/prefixes.
- Text content and Unicode.
- ID uniqueness.
- Data type representations.
- Malformed structure.
- Entity/DTD presence.
- Excessive depth and node counts.

Never assume production XML always has strictly one `<user>`/ID element just because small fixtures do.

Layers:

1. XML parser security.
2. Schema/semantic validation.
3. Fixed/bound XPath queries.
4. Tenant/resource authorization.
5. Size/time limits and output DTOs.
6. Tests with structurally unexpected documents.

## 45. XPath 1.0 union operator and structural tests

XPath 1.0 supports **node-set union**:

```xpath
/directory/user[@id='A-1'] | /directory/user[@id='B-1']
```

It is **not SQL UNION**. If raw input enters query source, XPath structure can be altered to select extra node-sets; variable binding keeps `"| /directory/user"` strictly as string data.

Test:

```python
def test_pipe_and_path_text_are_not_xpath_union(directory_root):
    value = "alice | /directory/user"
    nodes = QUERY(
        directory_root,
        tenant="A",
        username=value
    )
    assert nodes == []
```

No complex exploit string is needed: proving **values are not parsed as expression fragments** fulfills the injection-prevention goal.

## 46. XPath extension functions and external resource capabilities

Some XPath/XSLT/XQuery engines support:

- Application-registered extension functions.
- External document/URI access.
- Custom resolvers.
- File/network reads.
- Side effects from invoking host-language functions.
- Extension libraries for proprietary functions.

Therefore:

- **Never let users supply arbitrary XPath source** when engines hold privileged capabilities.
- Use only fixed expressions/allowlisted query templates.
- Disable external resolvers/URI resolution when unneeded.
- Never let resolvers return file/network content from client-controlled strings.
- Test function availability per engine/version rather than extrapolating from XPath 1.0.
- If power users genuinely write queries, run an **isolated query service** with restricted functions, resource budgets, authorization, and explicit risk acceptance; string escaping is not enough.

**XPath injection defense spans both expression construction and evaluator capabilities.** A variable value alone is harmless, yet an over-privileged evaluator turns a flawed query source into sensitive data access.

## 47. String input validation before XPath

Variable binding protects XPath syntax, yet does not solve all input issues:

- `username` arrives as a JSON object/array instead of a string.
- Null/undefined and empty values.
- Control characters/NUL.
- Overlong strings.
- Inconsistent Unicode normalization.
- Numeric/boolean fields sent as strings.
- Paths or tenant IDs outside business grammar.

An adapter can define:

```python
def validate_username(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Username must be text")
    if not (1 <= len(value) <= 80):
        raise ValueError("Username length invalid")
    if "\x00" in value:
        raise ValueError("NUL is not supported")

    return value
```

This is **minimal illustrative validation**. If business grammar allows Unicode, quotes, or hyphens, enforce the real policy and test accordingly.

**Bind variables with verified types.** Never pass raw JSON arrays/objects to an XPath API assuming they will behave like business strings.

## 48. Type confusion: strings, numbers, and booleans in XPath

XPath 1.0 applies implicit conversions. Bugs can arise from:

```xpath
/directory/user[@id=$requested_id]
```

if `$requested_id` is bound as a number rather than a string when actual IDs are textual identifiers with leading zeros.

For example, `"007"` and `7` may mean different things in business logic; numeric coercion conflates them.

Tests:

- `"007"` differs from `"7"` for string IDs.
- String `"false"` does not become boolean false.
- Empty string vs. missing parameter.
- Invalid numeric formats and ranges.
- NaN/infinity if representable by engine/runtime, yet invalid per business ID policy.
- Locale-specific numeric formatting.
- Leading/trailing spaces per field semantics.

**XPath variable types should match domain types**, not rely on evaluator auto-coercion.

## 49. Bounded XPath query execution and resource limits

An input that leaves XPath source intact can still exhaust resources if:

- The XML document is huge or deeply nested.
- Query source uses `//` over many nodes.
- Deeply nested predicates or unions appear.
- Extension functions are CPU-expensive.
- Expressions are recompiled on every request.
- The service spawns thousands of concurrent query tasks.
- Large query results are serialized to XML/JSON.
- Parsers allocate heavy memory for namespaces/entities.

Defenses:

1. Cap XML bytes before parsing.
2. Cap nodes/depth via parser/library or trusted preprocessing.
3. Allow only fixed/allowlisted expressions.
4. Cache compiled queries where engine/threading permits.
5. Limit concurrent evaluations and output sizes.
6. Enforce bounded request deadlines/cancellation where supported.
7. Isolate processes/quotas for large data or extensible engines.
8. Never run XPath on raw documents holding out-of-policy DTD/external URI capabilities.
9. Benchmark representative XML sizes.
10. Write performance regression tests for worst-case fixtures.

**Never assume an HTTP-layer `timeout` immediately aborts CPU-bound XPath evaluation**, especially when engines lack cooperative cancellation.

## 50. Testing processing cost across XML sizes

A performance suite can use fixtures:

| Scale | Node count | Target |
|---|---:|---|
| Small | 10 | Exact node ID correctness |
| Medium | 1,000 | Baseline latency |
| Large permitted | 10,000 | Bounded latency/memory |
| Over limit | Above policy | Rejected before query |
| Deeply nested | Depth above policy | Parser/validator rejects |
| Namespace-heavy | Many prefixes/namespaces | No runaway resources |
| Long input string | Over limit | 400/422, no query |
| Concurrent requests | Bounded concurrency | No unbounded queuing |

Notes:

- Avoid overly tight millisecond assertions on shared CI runners.
- Use trend/baseline budgets, resource quotas, and isolated stress tests.
- Benchmark parsing and XPath separately.
- Never log full XML to debug latency.
- For size caps, assert rejection happens **before large allocations**.

**ReDoS is a regex engine risk; XPath resource exhaustion is a parser/evaluation risk in a different grammar.** Both can coexist, yet do not conflate root causes.

## 51. Hypothesis/property-based tests for variable binding

With Python `hypothesis`, generate **bounded** random strings from a controlled alphabet:

```python
from hypothesis import given, settings, strategies as st
from lxml import etree

XML_FIXTURE = b"""
<directory>
  <user id="A-1" tenant="A" username="alice"/>
  <user id="A-2" tenant="A" username="bob"/>
  <user id="B-1" tenant="B" username="alice"/>
</directory>
"""

QUERY = etree.XPath(
    "/directory/user[@tenant=$tenant and @username=$username]"
)

ALPHABET = list("abcXYZ0123'\" /[]|()=:_-")

@settings(max_examples=150, deadline=None)
@given(st.text(alphabet=ALPHABET, min_size=0, max_size=80))
def test_bound_value_never_changes_tenant_scope(username):
    root = etree.fromstring(XML_FIXTURE)
    nodes = QUERY(root, tenant="A", username=username)

    assert all(node.get("tenant") == "A" for node in nodes)
    assert all(node.get("username") == username for node in nodes)
```

Key points:

- Generated inputs stick to characters valid for XPath string variables without triggering invalid XML character errors.
- Tests need no "magic payload"; the invariant is **every returned node matches value and tenant**.
- `deadline=None` avoids flakiness on correctness tests; keep a separate bounded performance suite.
- Small fixtures and `max_size=80` keep CI stable.
- Does not replace real authorization gates; API integration tests remain mandatory.
- Can add an oracle comparing results against an independent Python filter on the fixture.

## 52. Property: XPath results match an independent data filter

A stronger oracle than checking attributes on returned nodes alone:

```python
def expected_ids(root, tenant, username):
    return [
        node.get("id")
        for node in root.findall("./user")
        if node.get("tenant") == tenant
        and node.get("username") == username
    ]

def actual_ids(root, tenant, username):
    return [
        node.get("id")
        for node in QUERY(
            root, tenant=tenant, username=username
        )
    ]

def test_specific_oracle():
    root = etree.fromstring(XML_FIXTURE)

    for username in [
        "alice", "bob", "not-present",
        "alice' or '1'='1"
    ]:
        assert actual_ids(root, "A", username) == \
               expected_ids(root, "A", username)
```

This catches:

- Queries returning **too few nodes**.
- Queries returning **too many nodes**.
- Queries returning cross-tenant nodes.
- XPath expressions whose scope mismatches schema.
- Boolean-like inputs getting misinterpreted.

Note: the independent oracle must share **the exact same domain semantics** as the product. If the app applies Unicode NFC/casefolded matching while the oracle uses raw Python equality, failures will reflect policy mismatches rather than injection.

## 53. Mutation testing: intentionally breaking guards to evaluate tests

A strong suite must detect hypothetical bad changes:

1. Switch bound `$username` to string interpolation.
2. Remove `@tenant=$tenant`.
3. Change `and` to `or`.
4. Replace strict field allowlists with wildcards.
5. Fall back to returning all users on XPath errors.
6. Remove post-lookup authorization.
7. Read raw tenant from request body.
8. Let the XML parser resolve external entities.
9. Remove XML byte/depth limits.
10. Return raw XML nodes instead of response DTOs.

Every change should cause at least one **relevant test to fail**.

Never deploy mutants to production. Use mutation tools or localized variants in isolated test environments or code reviews.

**Tests that cannot detect removing the tenant predicate fail to prove protection against cross-tenant exposure**, regardless of how many payload strings they send.

## 54. Positive tests with real names containing quotes

Do not test only rejected inputs. When business rules allow free-form display names, a user may legitimately have:

```text
O'Reilly
```

With XPath variable binding:

```python
root = etree.fromstring(b"""
<directory>
  <user id="A-4" tenant="A" username="O'Reilly"/>
</directory>
""")

nodes = QUERY(
    root, tenant="A", username="O'Reilly"
)

assert [node.get("id") for node in nodes] == ["A-4"]
```

If an app "secures" itself by stripping `'` or rejecting any quoted name, it corrupts valid business data without fixing source injection elsewhere.

**Test correctness and security together: quotes are valid data when permitted by domain rules, not automatically an attack indicator.**

## 55. Negative test: malformed expressions are code bugs, not input bugs

With variable binding, user-supplied quotes never trigger XPath syntax errors. If an `XPathSyntaxError` still happens, likely causes include:

- Developer wrote a faulty fixed query template.
- A variable was left unbound or mis-prefixed.
- Another code path still uses string interpolation.
- XML namespace mapping is wrong.
- Engine version or enabled extensions changed.
- Programmatic query construction/transformation is buggy.

Architectural test:

```text
Given any permitted username string:
    compile fixed query once
    evaluation uses only bound variable
    no user-dependent XPath source compilation
    result IDs equal expected oracle
```

If tests reveal syntax errors on quoted inputs, do not "patch" it with a regex stripping quotes—find where input is concatenated into the XPath expression.

## 56. Automated DAST scanners: findings require verification

A DAST scanner may send XPath-operator-like strings, compare HTTP statuses or timings, and flag "possible XPath injection."

Limitations:

- A 500 might come from an unrelated validator/parser.
- Longer responses might result from paging/caching.
- A WAF/proxy may block before reaching the application.
- The endpoint might not even use XPath.
- A/B tests or client state may vary outputs.
- Authorization errors can be mistaken for XPathi.
- Blind/timing anomalies are noisy under network/CPU jitter.

Proper verification steps:

1. Stay within authorized test scope—staging/local first.
2. Locate the exact source–sink code path.
3. Use synthetic fixtures and server-owned test accounts.
4. Compare selected IDs and tenant scope.
5. Correlate query construction, logs, and DB/XML operations.
6. Never use destructive payloads, external callbacks, or real secret reads.
7. Conclude only with evidence of altered query semantics or data exposure.

**Automated scanners are hints**, not replacements for oracle-backed unit/integration tests and code reviews.

## 57. XPath in Selenium/Playwright differs from server-side XPathi

Selenium, Playwright, and UI automation frameworks can use XPath to **locate UI elements**:

```text
//button[@data-test='submit']
//div[@role='dialog']
```

A test script concatenating untrusted text into an XPath selector can:

- Select the wrong element.
- Cause selector syntax errors.
- Misdirect automated clicks.
- Introduce test flakiness.
- In privileged workflows, trick automation into acting on the wrong target.

Practices:

- Prefer semantic locators like role/test ID/label where supported.
- When XPath is needed, use fixed selectors or constant mappings.
- Never concatenate raw user content into XPath selectors.
- Never treat selector matching as authorization.
- Avoid letting untrusted webpage content steer privileged automation clicks/actions outside policy.

**XPath in UI automation is a real XPath sink**, though its threat model differs from backend XPath querying sensitive XML stores.

## 58. Boundary between XPath testing and output encoding

An XPath evaluator may return text:

```xml
<user username="&lt;sample&gt;"/>
```

After XML parsing, the attribute value is the string `<sample>`.

When the API returns JSON:

```json
{"username":"<sample>"}
```

The JSON encoder keeps it as data. When rendering into HTML:

```javascript
nameElement.textContent = userDto.username;
```

is far safer than:

```javascript
// Wrong if this is plain text from untrusted data:
nameElement.innerHTML = userDto.username;
```

**XPath variable binding does not make HTML safe.** Selected XML text can still cause XSS if downstream output contexts fail to encode appropriately.

End-to-end tests should check both **exact selected nodes** and **safe rendering** of returned data.

## 59. Second-order XPath injection from stored data

Sometimes input does not reach the query immediately. Example:

```text
Partner import stores displayName in DB
             |
             v
Later scheduled XML lookup
             |
             v
Application concatenates saved displayName into XPath source
             |
             v
Unexpected predicate
```

Verify:

- Data read from DB/queues/file imports remains **untrusted data**.
- Background-job query construction uses variable binding.
- Do not test only the initial HTTP ingestion handler.
- Long-stored names containing quotes/operator-like text cannot alter expressions.
- Authorization/tenant scoping is re-verified when the job runs.
- Versioned job schemas and source trust are not silently upgraded.
- Logs do not leak raw stored values.

**"Already in the database" never promotes a string into trusted XPath expression source.**

## 60. Test strategy for SOAP/XML endpoints

A SOAP service may parse an XML body, run XPath to find elements, and enforce policy.

Test by layers:

1. HTTP method, Content-Type, size limits.
2. Strict XML parsing: DTD/external entities disabled.
3. Valid SOAP envelope/schema and namespaces.
4. Fixed XPath query source or bound variables.
5. Validated field/operation IDs.
6. Verified principal and tenant/resource authorization.
7. Output serializer/WS-* policy per contract.
8. Error responses omit XML stack traces or query text.
9. Resource/timeout/SOAP attachment limits.
10. Proper provenance in logging/auditing.

Use harmless local SOAP fixtures. Quoted text inside `<Username>` **must remain a text node**, never XPath source.

## 61. XML configuration and authorization files: trust boundaries

Some apps store permissions in XML:

```xml
<permissions>
  <grant subject="svc-A" action="read" resource="R1"/>
</permissions>
```

If the service uses XPath to look up grants:

```xpath
/permissions/grant[@subject=$subject and @action=$action and @resource=$resource]
```

Verify:

- All attributes bind typed values.
- Deny by default when no grant matches.
- No broad fallback when XPath returns empty or throws.
- XML permissions store is protected for integrity/ownership.
- Malformed policy bundles never default to Permit-all.
- Cached permission decisions carry TTL/version/provenance.
- Never use user-controlled XML documents as policy sources.
- Never assume `count(grant)>0` suffices if grants carry deny/expiry/conditional rules.

**A safe XPath expression is insufficient if the policy XML itself can be tampered with or authorization logic is flawed.**

## 62. Logging, metrics, and privacy in XPath tests

A security event can use bounded fields:

```json
{
  "eventType": "xpath.lookup.rejected",
  "service": "directory-api",
  "routeId": "directory.search",
  "reasonCode": "INVALID_USERNAME_TYPE",
  "requestId": "server-generated-id",
  "enforcement": "blocked",
  "source": "application-validator"
}
```

Never put into metric labels:

- Raw XPath expressions containing user input.
- Raw usernames/emails/tokens.
- XML document contents.
- XPath parser exception messages.
- Session IDs/request IDs.
- Arbitrary filenames/URLs.
- XML attributes containing PII.

Monitoring can count:

- Validation rejects.
- XPath evaluation failures.
- Query result count distributions in bounded buckets.
- Authz denies/indeterminates.
- XML parser/DTD rejects.
- Timeout/resource-limit hits.
- Query-family IDs.

**Increased XPath errors are a signal, not proof of exploit**, and a successful exploit may emit zero errors. Store forensic evidence separately behind strict access/retention controls when needed.

## 63. Failure modes and HTTP status: test exact semantics

| Case | Suggested response | Side effects |
|---|---|---|
| Invalid JSON/XML syntax | 400 | No query |
| Unsupported Content-Type | 415 | No query |
| Input fails business schema | 400/422 | No query |
| Unauthenticated | 401 | No private data read |
| Unauthorized resource | 403/404 | No data leaked |
| Internal XPath expression bug | 500 | No broad-query fallback |
| XPath evaluation resource timeout | 503/5xx per service | No authorization bypass |
| XML too large | 413 or policy-specific | Rejected early |
| Query matches nothing | 200 empty/404 per contract | Never returns all users |
| Query matches authorized node | 200 | Returns allowlisted fields |
| Multi-tenant mismatch | 403/404/empty per policy | No cross-tenant nodes returned |

**4xx/5xx alone cannot prove fail-closed behavior.** Assert query/node counts, side effects, and response payloads.

## 64. CI pipeline: XPath test suite as a security gate

A CI plan:

```text
Static checks
  -> XPath query construction review/lint
      |
      v
Unit tests with local XML fixture
  -> positive/negative/typed/quote/tenant tests
      |
      v
Component tests
  -> XML parser options + namespaces + engine version
      |
      v
Integration tests
  -> HTTP authz + response DTO + logs
      |
      v
Property tests + performance budgets
      |
      v
Release gate / security owner review
```

Requirements:

- Pin/record parser/evaluator library versions in test reports.
- Run tests without network/file secrets.
- Cap bytes/depth/CPU/iterations.
- Never skip unstable security tests; fix flaky assumptions.
- Maintain separate tests for source injection **and** BOLA/XXE.
- Never claim "full coverage" from high line coverage alone.
- Add regression tests whenever real bugs are found.
- Keep PII out of saved results/metrics.
- Re-run after XPath engine, XML parser, or namespace policy upgrades.

## 65. Test matrix by source, context, and expected behavior

| Input source | Intended use | Risk | Primary test |
|---|---|---|---|
| HTTP username | XPath value | Predicate injection | Variable binding, exact IDs |
| HTTP field name | Select attribute | Dynamic syntax | Server-owned expression allowlist |
| XML body | XML document | XXE/oversize/schema | Strict parser, DTD reject, limits |
| DB saved username | XPath value in job | Second-order injection | Same binding + scope tests |
| SOAP user element | XPath query value | Namespace/syntax mismatch | Fixed source/variables |
| Tenant claim | Resource scope | Cross-tenant leak | Trusted principal, exact node tenant |
| Browser XML node | DOM text render | Downstream XSS | textContent/HTML encoding |
| Policy XML | Authorization source | Privilege escalation | Store integrity + default deny |
| UI automation selector | XPath expression | Wrong element/action | Fixed selectors/semantic locators |
| XPath extension function | External resource | File/network access | Disable/restrict capabilities |
| Metrics error label | Log/telemetry sink | Log injection/cardinality | Bounded reason codes |
| Large XML archive | Parser/evaluator | Memory/CPU exhaustion | Resource quotas |

**Test data must match its actual source and target.** If an endpoint accepts only raw JSON, do not test HTML entity decoding and assume it applies to the protocol.

## 66. Quick pre-merge testing checklist

- [ ] Identified every XPath evaluation site in the reviewed flow.
- [ ] Zero raw request/DB/queue text concatenated into XPath source.
- [ ] Values use XPath variable binding or typed traversal.
- [ ] Dynamic field/path names use allowlisted constant expressions.
- [ ] Tenant/resource scope comes from verified principal.
- [ ] Exact-ID assertions run on a two-tenant fixture.
- [ ] Valid names containing quotes tested if domain permits.
- [ ] Boolean-looking strings, brackets, slashes, pipes, and function-like text tested.
- [ ] Malformed types, null, empty, and long strings tested.
- [ ] XML parser bans DTDs/external resources when unneeded by policy.
- [ ] Parser size/depth/entity/timeout budgets enforced.
- [ ] Query sources/prefixes/namespaces match the real engine.
- [ ] XPath errors never fall back to broad queries.
- [ ] No raw sensitive XML nodes/attributes returned.
- [ ] Output JSON/HTML encoded per context.
- [ ] 4xx/5xx never used as sole proof of zero side effects.
- [ ] Logs/traces/metrics contain no secrets/raw input or high-cardinality labels.
- [ ] Tests never access real network/data files.
- [ ] CI gates results and re-runs on library upgrades.
- [ ] XXE, BOLA, and performance reviewed separately rather than conflating with XPath injection.

## 67. Case study: searching users in an XML directory

### 67.1. Context

A legacy service stores user data in XML:

```xml
<directory>
  <user id="A-1" tenant="A" username="alice" role="viewer"/>
  <user id="A-2" tenant="A" username="bob" role="editor"/>
  <user id="B-1" tenant="B" username="carol" role="admin"/>
</directory>
```

API:

```text
GET /api/directory/search?username=...
```

Old code built XPath via string concatenation:

```python
expr = "/directory/user[@username='" + username + "']"
nodes = root.xpath(expr)
```

### 67.2. Risks

When `username` is caller-controlled, concatenation alters the predicate, returning extra users. Even if the service returns only a count, that can be **information disclosure**. If results feed authorization or role lookups, impact escalates further.

Additional flaws:

- Missing tenant predicate.
- More than one match yet app selects the first node.
- Query error fallback returns all nodes.
- Response serializes raw XML nodes with unnecessary attributes.
- Error message leaks XPath source.
- Identity read from HTTP body instead of verified principal.

### 67.3. Remediation

```python
from lxml import etree

USER_QUERY = etree.XPath(
    "/directory/user[@tenant=$tenant and @username=$username]"
)

def search_users(root, principal, username):
    if not principal.is_authenticated:
        raise PermissionError("Authentication required")

    if not isinstance(username, str):
        raise ValueError("Invalid username type")

    nodes = USER_QUERY(
        root,
        tenant=principal.tenant_id,
        username=username
    )

    return [
        {
            "id": node.get("id"),
            "username": node.get("username")
        }
        for node in nodes
        if node.get("tenant") == principal.tenant_id
    ]
```

This is a **sketch**: `principal` must be trusted, and the app still enforces per-resource authorization/field filtering per API contract. Never rely on Python post-filtering as an excuse for overly broad XPath queries.

### 67.4. Regression tests

- Tenant A user searches `alice` → returns only `A-1`.
- Tenant A user searches `carol` → never returns `B-1`.
- Input with quotes/boolean-like syntax → empty result or schema rejection.
- Input causing XPath engine error → generic 5xx, no broad fallback.
- Non-string/oversized input → rejected before evaluation.
- XML with differing namespaces → handled per schema, no overly broad wildcards.
- XML containing DOCTYPE → rejected per parser policy.
- Response omits `role` or internal fields unless permitted by API.
- Logs exclude raw XML/user tokens.

**Takeaway:** effective tests catch both **expression injection** and **tenant authorization failures**—two flaws that often coexist.

## 68. Case study: background job processing XML imports

### 68.1. Context

A scheduled job reads partner XML, finds `<item>` elements by SKU, and updates the database.

Data flow:

```text
Partner upload -> object storage -> worker -> XML parser
         -> XPath expression -> product update
```

The worker previously pulled SKU from file metadata and concatenated it into XPath:

```python
expr = "//item[@sku='" + stored_sku + "']"
```

Even though the SKU was saved in the database, it originated from uploads/partner webhooks and must be treated as **untrusted**.

### 68.2. Defenses

- Validate upload source, size, and schema.
- Ban DTDs/external entities per policy.
- Use fixed XPath expression + `$sku` binding.
- Validate SKU type/range and tenant scoping.
- On zero matches, never update "the first item."
- On unexpected multiple matches, fail closed or follow explicit domain rules.
- Database updates use parameter binding and authorization.
- Outbox/idempotency protects against worker retries.
- Never log full imported files.
- Enforce parser/XPath timeouts and resource quotas.

### 68.3. Key tests

| Case | Expectation |
|---|---|
| Standard SKU with single node | Updates exact record |
| SKU containing quotes | Matches literally if present, never alters XPath |
| Nonexistent SKU | Zero DB writes |
| Duplicate SKUs in XML | Rejected/handled per uniqueness policy |
| XML with DTD | Rejected before business updates |
| Oversized XML | Rejected by byte/node limits |
| XPath evaluator error | No bulk-update fallback |
| Worker retry | No duplicate side effects |
| Cross-tenant SKU | No out-of-scope updates |
| Database unavailable | Job never marked complete |

**Takeaway:** XPath tests must cover **second-order dataflows** and side effects, not only synchronous HTTP controllers.

## 69. Practice exercise: designing a test matrix for an API

Suppose you are assigned an internal endpoint:

```text
POST /api/directory/lookup
Content-Type: application/json

{
  "field": "username",
  "value": "alice"
}
```

Conditions:

- Allowed fields: `username` and `role`.
- Tenant derived from authenticated principal.
- Backend queries an XML directory following `/directory/user`.
- Output contains only `id` and `username`.
- Parser forbids DTDs; XML data is admin-imported.
- Endpoint must reject fields outside the allowlist.

Questions:

1. Which values must be **bound**?
2. Which components must be selected from **server-owned expressions**?
3. How do you design a fixture to catch cross-tenant bugs?
4. Which test catches boolean-looking input being parsed as an expression?
5. Which test catches missing namespace mappings?
6. Which test proves status 500 leaks nothing?
7. Which size limits must be checked before and after XML parsing?
8. What is expected when a worker receives a non-string `value`?
9. If `field="role"` matches many nodes, should count/fields be capped per policy?
10. When upgrading the engine, which tests must re-run?

Guidance answers:

- `value` is bound via an XPath variable.
- `field` may select only `username`/`role` from a map of compiled expressions.
- Tenant comes from the verified principal, bound and enforced for resource scope.
- Fixture shares the same username across tenants A and B.
- Assert exact selected IDs and response field allowlists.
- XML parser DTD/size, namespaces, and error fallbacks have dedicated tests.
- Errors must cause **zero unauthorized side effects**; response status is only one assertion.
- Post-upgrade, re-run unit, component, integration, property, and security regression suites.

## 70. Incident triage: suspecting XPath injection from a high error rate

An on-call engineer receives alerts:

```text
directory.search 500 rate increased
XPath evaluation exceptions increased
Some requests had unexpected result counts
```

Procedure:

1. Verify telemetry source, service version, route, and time window.
2. Check for recent releases or XML schema/namespace changes.
3. Distinguish malformed-input pre-XPath rejections from XPath compile/evaluate errors.
4. Check whether expression source concatenates input.
5. Reproduce **only in staging/sandbox** using synthetic fixtures.
6. Compare selected nodes/tenant scope against the oracle.
7. Check whether responses exposed unauthorized fields/resources.
8. Preserve logs/audits per policy, avoiding raw PII/secrets.
9. If a bug exists, contain via controlled route disabling or fixed-query binding patches; never drop authorization.
10. Add negative/regression tests and audit other XPath call sites.
11. Check XPath engine/DTD/extension capabilities and app role privileges.
12. Write a postmortem covering evidence, root cause, scope, limitations, and prevention.

Never feed suspicious query strings into production to "verify" without authorization and safety controls. **Never jump to conclusions from error rates or a single stack trace.**

## 71. Reporting an XPath injection finding: required evidence

An actionable finding for the engineering team includes:

- **Location:** service/module/file/function or route within authorized scope.
- **Dataflow:** source → transformations → XPath source construction → evaluator.
- **Trust boundary:** which fields are controlled by caller/DB/partner.
- **Expected invariant:** user values stay literal and queries stay scoped.
- **Observed behavior:** node IDs/booleans/result counts diverge from oracle on fixture.
- **Affected capability:** read/lookup/export/admin decision.
- **Authentication/authorization:** principal/tenant used in test.
- **Reproduction:** local sanitized fixture with zero real secrets.
- **Root cause:** expression interpolation, broad fallback, missing tenant, or config flaw.
- **Remediation:** variables, allowlisted query templates, authz, parser limits.
- **Regression tests:** where tests were added and expected outcomes.
- **Severity rationale:** data sensitivity, privilege scope, whether disclosure was observed or merely indicated.
- **Confidence/limits:** engine version, fixture scope, and unverified areas.

Never claim "confirmed compromise" when the only evidence is an `XPathSyntaxError`. Clearly distinguish **potential injection point**, **confirmed structure manipulation**, and **confirmed unauthorized data exposure**.

## 72. Common misconceptions

### "XPath 1.0 has UNION SELECT just like SQL"

False. XPath has node-set union `|`, while `UNION SELECT` belongs to SQL grammar.

### "Blocking single quotes stops XPath injection"

False. Use variable binding; grammar quirks, normalization, and other input paths easily bypass blacklists.

### "Disabling XXE makes XPath injection impossible"

False. XML parser security and XPath expression construction are two distinct boundaries.

### "Binding username guarantees no cross-tenant data leaks"

False. Query scoping and application authorization still require dedicated tests.

### "An XPathSyntaxError means the app was exploited"

False. It may stem from code/schema/version issues; check expression semantics and result oracles.

### "Zero XPath errors means it's safe"

False. A syntactically valid manipulated expression can select extra nodes and return 200.

### "Only need to test inputs containing apostrophes"

False. Test positive/negative, exact node IDs, scoping, error fallbacks, types, namespaces, and resource limits.

### "Data from a DB or queue is trusted"

False. Data can originate from untrusted sources earlier, causing second-order injection.

### "XPath variables also work as macros for attribute/path names"

False. Values and dynamic query syntax have separate contracts; use allowlisted templates.

### "Asserting count=1 proves the right user was returned"

False. Assert the **identity and tenant of the selected node**.

### "HTTP 403 proves the backend read no data"

Not automatically. Check side effects and where the gate executes.

### "UI automation XPath is just a selector, so security is irrelevant"

Its threat model differs, yet a manipulated selector can drive wrong UI actions, especially in privileged workflows.

### "Testing DTDs requires reading real sensitive files to be convincing"

False. Banning DOCTYPE, asserting resolver denials, and using local fixtures fully verify parser boundaries without touching real files or networks.

### "XPath parameterization also replaces output encoding"

False. Extracted XML text still requires JSON/HTML/URL encoding at subsequent sinks.

## 73. XPath test code review workflow

1. **Identify engine/dialect:** XPath 1.0/2.0/3.x, XQuery, XSLT, browser, or library API.
2. **Inventory sources:** HTTP, XML imports, DB-stored text, queues, configs, external services.
3. **Inventory XPath sinks:** `xpath()`/`XPath`/`evaluate`/expression compilers.
4. **Check for raw interpolation:** string concatenation, formatting, template literals, XML attribute names.
5. **Classify dynamic parts:** values vs. fields/paths/namespaces/functions/axes.
6. **Verify fixed queries:** server-managed compiled source with bound values.
7. **Verify field allowlists:** no arbitrary path fragments.
8. **Verify binding types:** string/number/boolean and missing/null semantics.
9. **Verify XML parser:** DTD/external entity/XInclude/resource settings.
10. **Verify namespaces/schemas:** prefix URIs, default namespaces, nested node scope.
11. **Verify authz:** principal/tenant/resource matching, deny by default.
12. **Verify outcomes:** node-set/boolean/count/string, exact IDs.
13. **Verify error paths:** no broad fallbacks, no XPath source/stack leakage.
14. **Verify downstream:** DTO field allowlists, HTML/JSON output encoding.
15. **Verify concurrency:** XPath resolver state cannot bleed across requests.
16. **Verify second-order paths:** import/DB/worker flows enforce the same guards.
17. **Verify limits:** XML bytes/nodes/depth, query latency, result size.
18. **Verify tests:** positive/negative/property/integration and two-tenant fixtures.
19. **Verify observability:** bounded event codes, privacy, no raw input labels.
20. **Verify CI/upgrades:** pin engine versions, re-run regressions after changes.

## 74. XPath test implementation checklist

- [ ] At least one XPath source executed against a local fixture.
- [ ] Test oracle specifies exact result IDs/attributes.
- [ ] Positive tests cover normal valid names.
- [ ] Negative tests cover unknown usernames/resources.
- [ ] Tests cover strings with quotes and boolean-looking text.
- [ ] Tests cover slashes/brackets/pipes/function-looking text.
- [ ] No test data reads real user secrets.
- [ ] XPath values are bound, never concatenated into source.
- [ ] Dynamic fields/paths/axes/functions come strictly from allowlists.
- [ ] Tenant/resource name queries enforce proper scoping.
- [ ] Authenticated tenant is server-verified, never read from request bodies.
- [ ] Fixtures include duplicate usernames across two tenants.
- [ ] Tests catch dropping the tenant predicate.
- [ ] XML namespace prefixes/URIs are tested accurately.
- [ ] XML with/without optional attributes is tested.
- [ ] Missing, null, array, object, and wrong types are tested.
- [ ] Unicode normalization tests match identity policy.
- [ ] HTML/URL escapes are not decoded outside the defined protocol.
- [ ] XML parser rejects DTDs/external resources when required by policy.
- [ ] Max XML bytes/depth/nodes and XPath/result quotas exist.
- [ ] Error tests confirm no broad-query fallbacks.
- [ ] XPath evaluator errors return generic responses.
- [ ] Raw XPath/user/XML secrets are never logged.
- [ ] Query source never changes with untrusted values.
- [ ] API returns authorized DTO fields only, never raw sensitive XML.
- [ ] Downstream HTML rendering uses context-safe output encoding/APIs.
- [ ] Background workers also enforce variables and authorization.
- [ ] Concurrent resolvers never mix tenant state.
- [ ] XPath extension/network/file capabilities are restricted.
- [ ] CI runs unit/component/integration/property-based test suites.
- [ ] Release gates review new dynamic XPath queries.
- [ ] Regressions re-run after engine/parser/schema upgrades.
- [ ] Findings state clear evidence and limits without exaggeration.

## 75. Relationship to other injection classes

| Class | Corresponding test oracle | Primary defense |
|---|---|---|
| **XPath injection** | Exact XML nodes/values, fixed query source | XPath variable binding, query-template allowlist |
| **XQuery injection** | Typed sequences/document access | Typed variables, restricted functions/URI resolvers |
| **SQL injection** | Records and unchanged query structure | Prepared statements, identifier allowlists |
| **NoSQL injection** | Query operators never caller-controlled | Strict typed DSL, server-owned keys |
| **LDAP injection** | Directory filter returns exact entries | LDAP filter escaping/builder, authz |
| **OS command/argument injection** | Unchanged executable/argv | Fixed executable, argv arrays, operands |
| **SSTI/template injection** | User text never compiled as source | Trusted templates + data binding |
| **XSS/HTML injection** | Browser DOM spawns no active markup | Contextual output encoding, safe DOM APIs |
| **XML/XXE** | Parser resolves no external resources | Disable DTD/external entities, quotas |
| **URL/SSRF** | Remote connections only to approved targets | URL/IP/redirect allowlist, egress control |
| **Deserialization/DoS** | Bounded parser/evaluation resources | Safe formats, size/depth/time quotas |
| **Prompt injection** | Untrusted text never alters tool auth | Instruction/data separation, tool guards |
| **BOLA/IDOR** | Never returns out-of-scope IDs | Per-resource authorization |

**The common thread across injection tests is verifying untrusted data is never elevated into executable syntax.** Still, each interpreter has its own grammar and binding APIs; never reuse XPath escaping or payloads for SQL, shells, or HTML.

## 76. Summary

**XPath testing** proves an application uses XPath strictly as a **data-selection tool**, preventing inputs from requests, databases, or external documents from controlling **expression syntax**.

Six principles to remember:

1. **Map sources–sinks explicitly.** Which values come from low-trust sources, which decoders/validators do they cross, and how do they reach the XPath evaluator?
2. **Keep XPath source fixed and bind values.** Use `lxml` variables, JAXP `XPathVariableResolver`, or typed XML traversal; dynamic fields/path segments must be allowlisted constants.
3. **Check real results and permissions.** Multi-tenant fixtures with shared usernames and exact expected IDs beat testing HTTP status or parser errors alone.
4. **Never conflate XPathi with XXE or BOLA.** XML parser hardening, XPath expression safety, and resource authorization are separate layers requiring separate and integrated tests.
5. **Cover error and edge cases.** Quotes, boolean-like text, Unicode, namespaces, wrong types, empty values, malformed XML, large inputs, engine errors, and zero broad fallbacks.
6. **Integrate safely into CI and operations.** Use dummy fixtures, resource limits, zero unauthorized scanning, redacted logs, and regressions on library/schema changes.

A testable flow:

```text
Bounded XML/request input
     -> strict parsing + schema validation
     -> fixed XPath + typed variable binding
     -> exact-node oracle
     -> authorization on selected resource
     -> approved DTO
     -> context-aware output encoding
     -> automated regression tests
```

The ultimate goal is not amassing the largest collection of "XPath payloads," but **proving via oracle-driven tests that changing user values never alters XPath structure, never crosses permission boundaries, and never opens error paths to unintended data access**.

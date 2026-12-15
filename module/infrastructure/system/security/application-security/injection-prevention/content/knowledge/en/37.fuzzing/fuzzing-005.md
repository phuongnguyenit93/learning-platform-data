# Nested JSON fuzzing: testing nested JSON for injection prevention

## 1. What is nested JSON fuzzing?

**Nested JSON fuzzing** is the technique of systematically generating, mutating, and testing JSON documents containing **nested objects, arrays, scalars, and multiple levels** to uncover discrepancies between an API contract's expectations and the actual behavior of parsers, validators, mappers, query builders, and downstream interpreters.

A JSON request can be completely syntactically valid yet still dangerous when the application **interprets data as control structures**: an object gets forwarded straight into a NoSQL query, a dynamic field becomes a property/column name, a deep path triggers excessive loops or recursion, or a gateway and backend parse the same document differently.

This lesson belongs to the **Fuzzing** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module: studying injection when untrusted data is interpreted as commands, queries, or executable syntax across SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection. Within this scope, fuzzing **identifies where data crosses trust boundaries**, while verifying **typed schemas, parameterization, output encoding, testing, and context-aware defenses**.

> **Core goal:** For every out-of-contract JSON document within test limits, the system must **reject safely or canonicalize strictly per policy**, without elevating privileges, creating unintended queries/code/templates, leaking secrets, or exhausting resources.

### 1.1. After this lesson, you will be able to

1. Distinguish **syntax fuzzing**, **structure-aware fuzzing**, **schema-aware fuzzing**, and **semantic/property-based testing**.
2. Design JSON variants across objects/arrays/nesting, scalar types, keys, duplicate keys, and Unicode while managing budgets.
3. Identify trust boundaries across **HTTP, JSON parsers, schemas, mapping, persistence, query builders, and output sinks**.
4. Build **test oracles** that observe invariants rather than merely checking for HTTP 500.
5. Test **NoSQL operator injection, prototype pollution, mass assignment, authorization bypass, and JSONPath/SQL/template contexts**.
6. Write Python harnesses that generate corpora and run in test environments with hard limits.
7. Distinguish parser errors, validation errors, business logic flaws, and DoS symptoms.
8. Minimize (*minimize/shrink*) failing inputs and store reproducible regression corpora.
9. Deploy tests in CI, track coverage, and protect sensitive data in logs.
10. Understand the limits of fuzzing and complement it with code reviews, typed APIs, and security invariants.

## 2. Why does nested JSON easily expose trust-boundary bugs?

JSON has a simple grammar yet a very rich **combinatorial structure**:

~~~json
{
  "filters": {
    "status": ["open", "pending"],
    "created": {
      "after": "2026-01-01",
      "before": "2026-11-30"
    }
  },
  "sort": [
    { "field": "createdAt", "direction": "desc" }
  ],
  "options": {
    "include": {
      "comments": false,
      "payments": false
    }
  }
}
~~~

Every node can be replaced with `null`, boolean, number, string, array, or object; arrays can hold objects with differing schemas; objects can contain duplicate, unknown, or runtime-significant keys.

**The risk lies in data re-interpretation:** a JSON object becomes a **MongoDB filter**, a dictionary update becomes a **JavaScript object merge**, a field name becomes a **SQL identifier**, a nested string enters **HTML/templates**, or a nested tree is traversed recursively without a depth limit.

### 2.1. "JSON parsed successfully" is not enough

`JSON.parse` or `json.loads` only confirms/interprets the **JSON grammar per that parser**. It does not prove:

- Keys/values satisfy the data contract.
- The object contains only permitted fields.
- The JSON does not carry nested query operators.
- A user is authorized to request the selected fields.
- Depth, size, or node count stays within budget.
- Downstream systems interpret the JSON identically to the preceding parser.

### 2.2. Fuzzing must go beyond finding crashes

A test observing status `500` can detect bugs, yet many erroneous outcomes return `200`: roles elevated, tenant predicates bypassed, queries executed with unexpected operators, records modified beyond scope, or HTML output rendered with improper encoding.

**Business/security invariants** are usually far more useful than "no crash".

## 3. Data flow: which layers does JSON pass through?

~~~mermaid
flowchart TD
    A["Request JSON bytes"] --> B["Gateway / transport limits"]
    B --> C["JSON parser + encoding policy"]
    C --> D["Schema/type/depth validation"]
    D --> E["Authorization + DTO mapping"]
    E --> F{"Operation"}
    F --> G["Parameterized SQL / typed ORM"]
    F --> H["Typed NoSQL query builder"]
    F --> I["Business object mutation"]
    F --> J["Template/HTML/JSON output"]
    G --> K["Database + side effects"]
    H --> K
    I --> K
    J --> L["Output sink"]
    C -. "Parser mismatch" .-> X["Differential behavior"]
    D -. "Unknown field allowed" .-> Y["Operator/role confusion"]
    E -. "Untrusted structure" .-> Z["Injection / authz bypass"]
~~~

### 3.1. Mark every re-interpretation point

| Point | Input can turn into | Invariant to check |
| --- | --- | --- |
| HTTP content type | JSON document or another format | No auto-guessing/parsing outside contract. |
| JSON parser | Runtime map/list/scalar | Syntax, duplicates, numbers, depth, bytes match policy. |
| Schema/DTO | Entity or command | Only allowed keys/types/ranges. |
| DB adapter | SQL/NoSQL AST | Values bound; identifiers/operators chosen by server. |
| Object merger | Internal object structure | Never modifies prototypes or privileged fields. |
| Patch engine | JSON Pointer/Patch operations | Path/op/target allowlisted and authorized. |
| Template engine | HTML/JS/CSS/URL context | Data does not become template source; encoding matches sink. |
| Logger | Event or message | No raw payloads/secrets; bounded size. |

### 3.2. Tests must identify which layer failed

If the parser returns 400, that is a **syntax/encoding failure**. If the parser succeeds yet schema validation rejects with 422, that is **contract enforcement**. If a payload passes both and alters SQL structure, that is a **trust-boundary defect**. Do not lump everything together under "invalid JSON" or "XSS attempt".

## 4. Four useful forms of fuzzing for nested JSON

### 4.1. Syntax fuzzing

Alter brackets, commas, quotes, escapes, encodings, and literal syntax to verify safe parser rejection. Examples:

~~~text
{"field": [1, 2}
{"field": 01}
{"field": NaN}
~~~

These examples are **non-standard invalid JSON**, used to test fail-closed behavior, status/error mapping, and zero side effects. Do not modify a parser to "accept everything" just to turn tests green.

### 4.2. Structure-aware fuzzing

Generate **valid JSON** with varying shapes: objects inside arrays, arrays inside objects, nested nulls, empty arrays, many sibling keys, and very deep trees within hard caps. The goal is finding faulty assumptions in traversals/mappers/validators.

### 4.3. Schema-aware fuzzing

Start from a real endpoint schema and mutate **one rule or boundary**: add an unknown key deep inside, change a string to an object, vary lengths, item counts, enums, and ranges. Near-valid test cases are especially effective for authorization/mass-assignment bugs.

### 4.4. Semantic/property-based fuzzing

Generate many grammar-valid JSON payloads and verify properties like **tenant isolation, invariant server-only fields, no dynamic operators emitted, and outputs never parsed as HTML**. Property-based tests do not need exact expected responses per input, as long as an invariant always holds.

### 4.5. Differential fuzzing

Send the same document through **two authorized parsers/pipelines** and inspect discrepancies: duplicates, numbers, Unicode, unknown keys, or coercion. Never assume every difference is a vulnerability: verify whether **one layer authorizes meaning A while a downstream layer executes meaning B**.

## 5. Defining the JSON contract before fuzzing

Suppose an API:

~~~http
POST /api/orders/search
Content-Type: application/json
~~~

Accepts a document like:

~~~json
{
  "filter": {
    "status": "open",
    "createdAfter": "2026-01-01"
  },
  "sort": {
    "field": "createdAt",
    "direction": "desc"
  },
  "page": {
    "size": 20
  }
}
~~~

### 5.1. Define a testable contract

| Field | Type and limits | Authority source |
| --- | --- | --- |
| `filter` | Object with known fields; rejects arbitrary operators. | Data-only from user. |
| `filter.status` | Enum such as `open`/`closed`/`pending`. | Server maps to fixed query predicate. |
| `filter.createdAfter` | Valid date string format/range. | Server parses date; no SQL concatenation. |
| `sort.field` | Enum `createdAt`/`total`. | Maps to server-defined columns. |
| `sort.direction` | `asc` or `desc`. | Maps fixed keyword, no raw string concatenation. |
| `page.size` | Integer from 1 to 50. | Server-capped, never `unlimited`. |
| `tenantId` | **Not accepted from body** in this API. | Authenticated actor context. |
| `role`, `isAdmin` | **Not accepted**. | Server-owned/authorization. |

### 5.2. Properties to fuzz

- What if `filter` is missing? Or `null`?
- What if `filter.status` is replaced with an array/object/number?
- What if `sort.field` is a string outside the allowlist?
- What if `page.size` is decimal, a very large number, boolean, string, or 0?
- Are unknown keys present inside `filter` or at the root?
- Is `tenantId` hidden deep inside `filter` or `options`?
- Are duplicate member names present in raw JSON?
- Do arrays with mixed object shapes slip past the validator?
- Does `filter` get passed straight into NoSQL `find()`?

### 5.3. Define expected failure behavior

Out-of-schema inputs must be **rejected before calling DB/privileged services**, returning a stable error code without falling back to an unfiltered query. If an API documents "ignore unknown keys", prove that **no privileged fields are ever copied later**; for security-sensitive commands, **rejecting unknown keys** is usually easier to review.

## 6. A mutation taxonomy for nested JSON

| Category | Mutation | Purpose |
| --- | --- | --- |
| Type | String → object/array/null | Uncover coercion and type assumptions. |
| Object | Add unknown key deeply | Uncover missing `additionalProperties` guards. |
| Object | Duplicate member name | Uncover parser differentials and last/first-wins behavior. |
| Object | Key with punctuation/Unicode | Uncover mapping, path handling, and normalization issues. |
| Array | Empty, one item, many items | Uncover loops and item-count assumptions. |
| Array | Mixed types, nested arrays | Uncover array-to-query fan-out and recursion. |
| Number | Fractional, exponent, negative zero | Uncover integer coercion, precision, and range issues. |
| String | Empty, long, Unicode escape, escaped slash | Uncover normalization, encoding, and nested parsers. |
| Nesting | Increase depth/change shape | Uncover stack overflow, unbounded traversal. |
| Operator-like | Object with `$`-prefixed key in data-only field | Uncover NoSQL operator injection if raw filters pass through. |
| Object merge | Keys `__proto__`, `constructor`, `prototype` | Uncover prototype pollution in JavaScript-based mapping. |
| JSON Pointer | Nested paths or reserved fields | Uncover JSON Patch authorization bypasses. |
| Conditional | Missing vs explicit `null` | Uncover unexpected default/fallback branches. |
| Encoding | Different escape representations | Uncover parser normalization mismatches. |
| Resource | Node count/width/output size within cap | Uncover CPU/memory/serialization exhaustion. |

**Never build an unbounded random fuzzing strategy**: depth and node count grow exponentially when breadth is large. Cap budgets **before generation and before sending**.

## 7. Nested depth and breadth: complexity does not grow linearly

A JSON tree of depth `d` and branching factor `b` can have roughly this many nodes:

\[
1 + b + b^2 + \cdots + b^d.
\]

If `b=4` and `d=6`, node counts become huge relative to the nesting level; a parser with a depth limit yet no node/byte limit remains vulnerable to overload from **wide arrays/objects**.

### 7.1. Necessary limits

- **Raw request bytes** upon receipt/decompression, within contract.
- **Maximum nesting depth** of objects/arrays.
- **Total object/array nodes** and **total keys**.
- **Maximum array length** and **maximum key/value length**.
- **Number of fields/operators** permitted for the query builder.
- **CPU/wall time, memory, concurrency** of fuzz harness and target.
- **Response bytes/timeouts** and DB call counts.
- **Number of test cases per run** and failure storage.

### 7.2. Distinguishing syntactic and semantic depth

A deeply nested object `{"a":{"a":{"a":...}}}` has many layers yet few nodes. A wide array with tens of thousands of items is shallow yet broad. Nested `$or`/`$and` in a NoSQL filter carries very different semantic cost than a nested profile object holding pure data.

### 7.3. Fuzzing must never become a DoS itself

In the lab, set **hard caps** on both the generator and test server. Never push unbounded depth/width against a shared DB or public API. If load capacity needs evaluation, that is a separately approved capacity/load test plan, not the default goal of fuzzing.

## 8. Parser differentials: same bytes, different meanings

A gateway, API runtime, and database adapter may use different JSON parsers:

~~~text
Raw HTTP JSON
   -> gateway parser A
   -> schema validator B
   -> service parser C
   -> object mapper D
   -> database/query interpreter E
~~~

### 8.1. Duplicate member names

~~~json
{
  "role": "viewer",
  "role": "admin"
}
~~~

This illustrates **JSON syntax with duplicate member names**, not a test request recommended for production. Parsers may use **last-wins, first-wins, error, or preserve pairs**. The JSON standard allows parsers to differ on duplicate names; to ensure identical meaning across layers, **rejecting duplicates at parser ingress** is a strong policy for security-sensitive data.

### 8.2. Numeric discrepancies

One parser may use IEEE-754 numbers, another 64-bit integers or arbitrary precision. Large numbers, decimals, and `-0` can be interpreted differently or lose precision upon re-serialization. If numbers act as **IDs, amounts, permission bitmasks, or pagination limits**, enforce typed schemas/ranges and avoid implicit coercion.

### 8.3. Unicode and escape handling

`"a"`, `"\u0061"`, and other Unicode forms can traverse multiple layers, yet you should not loop decoding/normalizing until escapes vanish. Policies must define the **canonicalization stage**, charset, surrogate handling, and field grammars; detectors/test oracles must compare **the value consumed by the application**, not just raw text.

### 8.4. Unknown properties and case sensitivity

`"isAdmin"`, `"isadmin"`, and `"ISADMIN"` can behave differently depending on mapper configuration or object binding. If the gateway checks one spelling while the backend supports aliases/case-insensitive mapping, inputs can slip past validation unexpectedly. Fuzz variants per the **documented naming policy**, rather than assuming all mappers behave alike.

### 8.5. When does it become a vulnerability?

A parser discrepancy alone does not prove a security bug. A severe flaw occurs when **one layer authorizes/validates representation A, while a downstream layer executes representation B** with different privileges or query shapes. Tests must check side effects/authorization, not just compare parse outputs.

## 9. Test oracles matter more than payload lists

An **oracle** is the criterion determining test pass/fail without guessing from response strings.

### 9.1. Syntax oracle

Malformed JSON is rejected in a controlled manner before business handlers; never returns 500 with stack traces, never alters DB.

### 9.2. Schema oracle

Syntactically valid JSON with wrong types/unknown fields/out-of-bounds values is rejected or handled strictly per contract; no privileged field ever appears in outputs/records.

### 9.3. Authorization oracle

Input cannot alter `tenantId`, `ownerId`, `role`, `isAdmin`, or privileged settings via nested structures. User A cannot access/modify tenant B's resources **even when passing IDs inside nested objects, arrays, metadata, or JSON Patch paths**.

### 9.4. Query-shape oracle

User values are never interpreted as SQL syntax or NoSQL operators; SQL uses bound parameters; NoSQL filters are built by the server from typed conditions rather than passing raw nested dicts straight to the query engine.

### 9.5. Resource oracle

Every out-of-budget case rejects/times out cleanly; never consumes unbounded CPU/RAM/DB connections, triggers retry storms, or causes unbounded logging.

### 9.6. Error/response oracle

Errors never leak SQL/stacks/templates/internal paths or keys/secrets; never return false success for failed transactions, and never turn validation errors into fallback queries returning all records.

### 9.7. Output-context oracle

If JSON carries data destined for HTML/URL/CSS/templates, data renders properly per context (text nodes, sanitizers, URL policies). Successful JSON parsing does not guarantee a safe output sink.

### 9.8. Metamorphic oracle

Reordering **keys** must not alter meaning when keys are unique; adding a schema-rejected field must not elevate privileges; contract-equivalent encodings must not alter authorization. Identify the API's true invariants: key order may be insignificant for objects, whereas **array order is usually meaningful data**.

## 10. Oracle model and test outcomes

| Outcome | Example | Action |
| --- | --- | --- |
| `ACCEPT_VALID` | Schema-valid, authorized request returning expected result. | PASS, save coverage. |
| `REJECT_INVALID` | Mistyped nested field returning stable 400/422. | PASS if rejected per contract with zero side effects. |
| `REJECT_UNAUTHORIZED` | Tenant/role mutation blocked. | PASS if no out-of-scope data leaks. |
| `FAULT_CRASH` | Parser/mapper dies, service 500 outside policy. | FAIL for triage; create reproducible test. |
| `FAULT_SIDE_EFFECT` | Out-of-schema input updates privileged field. | HIGH-severity defect once verified. |
| `FAULT_QUERY_SHAPE` | Raw nested operator controls DB query. | FAIL, inspect trust boundary. |
| `FAULT_RESOURCE` | Case within lab cap hangs/OOMs worker. | FAIL, needs bounded reproduction. |
| `INCONCLUSIVE` | Client timeout, target unhealthy, oracle lacks visibility. | Do not report pass/fail; investigate infrastructure. |

**Important:** Do not treat every `4xx` as PASS. An unauthorized input might be blocked too late **after database or side effects already ran**. In integration tests, inspect data state/DB call spies and audit logs.

## 11. Generating controlled nested JSON in Python

A good generator creates diverse **shapes** while enforcing **hard limits** so the fuzzer cannot cause DoS. The example below constructs JSON values purely in local memory and makes no network calls.

### 11.1. Depth/nodes/width-bounded generator

~~~python
import json
import random

MAX_DEPTH = 5
MAX_NODES = 100
MAX_ARRAY_WIDTH = 4
MAX_OBJECT_WIDTH = 4

SCALARS = [
    None, True, False, 0, 1, -1, 3.5, "",
    "normal", "<b>text</b>", "việt nam",
]

KEYS = [
    "id", "status", "filter", "sort", "size", "items",
    "role", "tenantId", "__proto__", "$or",
]

class NodeBudget:
    def __init__(self, remaining=MAX_NODES):
        self.remaining = remaining

    def consume(self):
        if self.remaining <= 0:
            return False
        self.remaining -= 1
        return True


def nested_value(rng, budget, depth=0):
    # When budget runs out, return a small scalar.
    if not budget.consume():
        return None

    if depth >= MAX_DEPTH:
        return rng.choice(SCALARS)

    kind = rng.choice(("scalar", "array", "object"))

    if kind == "scalar":
        return rng.choice(SCALARS)

    if kind == "array":
        width = min(
            rng.randint(0, MAX_ARRAY_WIDTH),
            budget.remaining
        )
        return [
            nested_value(rng, budget, depth + 1)
            for _ in range(width)
        ]

    width = min(
        rng.randint(0, MAX_OBJECT_WIDTH),
        budget.remaining,
        len(KEYS),
    )
    selected = rng.sample(KEYS, k=width)
    return {
        key: nested_value(rng, budget, depth + 1)
        for key in selected
    }


def generate_nested_json(seed, cases=20):
    rng = random.Random(seed)
    for _ in range(cases):
        value = nested_value(rng, NodeBudget())
        encoded = json.dumps(
            value, ensure_ascii=False, separators=(",", ":")
        )
        # Byte cap is also required because node count ignores string bytes.
        assert len(encoded.encode("utf-8")) <= 4096
        yield encoded


if __name__ == "__main__":
    for case in generate_nested_json(seed=2026, cases=5):
        print(case)
~~~

**Technical note:** `MAX_NODES` caps how many times the generator invokes the node builder; when the budget empties, it can still emit `null` placeholders. Because width is capped and recursion stops when budget runs out, total count stays bounded yet **does not prove an exact ≤100 node count**. If an absolute hard total-node limit is required, count nodes post-serialization and reject over-budget cases. The `assert <=4096` guard is for lab use and does not replace real process timeouts/memory limits.

### 11.2. Why use a seed?

A fixed seed reproduces the same sequence of generator outputs given matching code, Python version, and config. Bug reports should save **generator version + seed + case index + exact minimized input**, not just the seed; algorithms/strategies can shift across library upgrades.

### 11.3. Generating non-object JSON values for endpoints

Top-level JSON can be `null`, a string, or an array under the JSON grammar, yet **an endpoint may require an object**. The parser should distinguish "valid JSON but invalid request schema" from "invalid JSON syntax". Generators intentionally produce these cases.

### 11.4. Why not rely solely on pure random bytes?

Random bytes usually fail immediately at the parser, never reaching authorization/query-builder branches. **Grammar-aware valid documents + single-step semantic mutations** generally yield deeper coverage for injection bugs. An invalid-syntax corpus is still needed to test error handling/DoS.

## 12. Path-based mutation inside nested objects

Changing one small spot in a **near-valid input** makes root-cause identification easier when a test fails.

### 12.1. Valid seed corpus

~~~python
VALID_SEED = {
    "filter": {
        "status": "open",
        "createdAfter": "2026-01-01"
    },
    "sort": {
        "field": "createdAt",
        "direction": "desc"
    },
    "page": {"size": 20}
}
~~~

### 12.2. Controlled field-replacement helper

~~~python
from copy import deepcopy

def replace_at_path(document, path, replacement):
    # path is strictly a code-constructed test-harness path, never API input.
    result = deepcopy(document)
    current = result

    for segment in path[:-1]:
        current = current[segment]

    current[path[-1]] = deepcopy(replacement)
    return result


def mutation_cases():
    yield replace_at_path(
        VALID_SEED, ("page", "size"), 0
    )
    yield replace_at_path(
        VALID_SEED, ("page", "size"), {"nested": 20}
    )
    yield replace_at_path(
        VALID_SEED, ("filter", "status"), ["open"]
    )
    yield replace_at_path(
        VALID_SEED, ("filter", "status"), {"$ne": "closed"}
    )
    yield replace_at_path(
        VALID_SEED, ("sort", "field"), "notAllowed"
    )

    other = deepcopy(VALID_SEED)
    other["filter"]["unexpected"] = {"nested": True}
    yield other

    other = deepcopy(VALID_SEED)
    other["isAdmin"] = True
    yield other
~~~

### 12.3. This is test data, not permitted query operators

The object `{"$ne":"closed"}` is a **candidate input** used to verify the app does not forward nested objects to a NoSQL interpreter. It is not a valid filter in an API defining `status` as a string enum. Never allow users to swap scalar `status` for raw query objects.

### 12.4. One mutation at a time

When only `filter.status` changes, a failure points clearly to **type/shape validation**, unlike an input altering 20 fields at once. After targeted passes, combine mutations to find interactions; remember to record each case's **provenance**.

## 13. Duplicate keys cannot be checked after parsing into a standard map

Raw JSON objects can contain repeated member names. Once a parser **keeps only a single value**, those earlier variants vanish.

### 13.1. Two examples to distinguish

~~~json
{
  "filter": {
    "status": "open",
    "status": "closed"
  }
}
~~~

and

~~~json
{
  "filter": {
    "status": "open"
  },
  "filter": {
    "status": "closed"
  }
}
~~~

Both are **duplicate member names**; a last-wins parser returns a superficially valid object, hiding discrepancies between gateway and backend.

### 13.2. Parsing and rejecting duplicates in Python

~~~python
import json

class DuplicateMemberError(ValueError):
    pass

def reject_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateMemberError(
                "Duplicate JSON member rejected"
            )
        result[key] = value
    return result

def strict_loads(raw: str):
    def reject_nonstandard_number(value):
        # Block NaN, Infinity, -Infinity in Python's json parser.
        raise ValueError("Non-standard number")

    return json.loads(
        raw,
        object_pairs_hook=reject_duplicate_pairs,
        parse_constant=reject_nonstandard_number
    )
~~~

### 13.3. Tests

~~~python
def test_duplicate_at_nested_level():
    raw = '{"filter":{"status":"open","status":"closed"}}'

    try:
        strict_loads(raw)
    except DuplicateMemberError:
        pass
    else:
        raise AssertionError("Duplicate key not rejected")

def test_nonstandard_number():
    try:
        strict_loads('{"page":{"size":NaN}}')
    except ValueError:
        pass
    else:
        raise AssertionError("Non-standard number accepted")
~~~

**Limitations:** This demo parser does not yet enforce raw bytes/depth/array counts or numeric precision/ranges. `object_pairs_hook` catches duplicate names **inside each object built by the parser**, yet does not limit how many objects the parser processes before calling the hook. Production needs ingress byte limits and parser/budget policies at the right layer.

### 13.4. Duplicate keys and authorization

One layer processing `"role":"viewer"` while a later layer uses `"role":"admin"` is a potentially dangerous **parser differential**; tests must prove actual layers use differing parsers rather than assuming every JavaScript/Python gateway exhibits this behavior.

## 14. Number and scalar fuzzing: do not let type coercion decide permissions

Cases to verify include:

~~~json
{
  "page": {
    "size": 20.0
  }
}
~~~

~~~json
{
  "page": {
    "size": "20"
  }
}
~~~

~~~json
{
  "page": {
    "size": true
  }
}
~~~

~~~json
{
  "page": {
    "size": 1e100
  }
}
~~~

### 14.1. JSON types differ from runtime types

Python distinguishes `int` and `float`, yet `bool` subclasses `int`; JavaScript `Number` uses floating point for many quantities; Java `BigDecimal`/`Long` have distinct semantics. Therefore, an integer validator must verify **exact runtime type** and range rather than relying on implicit coercion.

~~~python
def require_page_size(value):
    if type(value) is not int:
        raise ValueError("page.size must be integer")
    if not 1 <= value <= 50:
        raise ValueError("page.size out of range")
    return value
~~~

`type(value) is int` is a strict Python check rejecting `True`/`False`. Framework schema libraries may enable coercion by default; check "strict" configurations per use case.

### 14.2. Number precision is a security boundary

If an ID arrives as a JSON number and loses precision in JavaScript, it can reference the wrong record. For identifiers too large for numeric representations, prefer **canonical string IDs** with format validation; never authorize against rounded numbers.

### 14.3. Negative zero and NaN

`-0` is a valid JSON numeric representation, yet JS/DB/storage may normalize it differently. `NaN`/`Infinity` are outside standard JSON number grammar; some parsers accept them as extensions. Define clear policies and test from parser ingress.

### 14.4. Explicit null vs missing

`{"page":{"size":null}}` differs from `{"page":{}}` in many validators. Fuzz both: if `null` falls back to `limit=0` or "unlimited", that is a resource bug. If missing uses server default 20, document that behavior in the contract.

## 15. Schema-aware validation: blocking out-of-contract structures

### 15.1. Compact JSON Schema example

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["filter", "sort", "page"],
  "additionalProperties": false,
  "properties": {
    "filter": {
      "type": "object",
      "required": ["status"],
      "additionalProperties": false,
      "properties": {
        "status": {
          "type": "string",
          "enum": ["open", "closed", "pending"]
        },
        "createdAfter": {
          "type": "string",
          "format": "date"
        }
      }
    },
    "sort": {
      "type": "object",
      "required": ["field", "direction"],
      "additionalProperties": false,
      "properties": {
        "field": {
          "type": "string",
          "enum": ["createdAt", "total"]
        },
        "direction": {
          "type": "string",
          "enum": ["asc", "desc"]
        }
      }
    },
    "page": {
      "type": "object",
      "required": ["size"],
      "additionalProperties": false,
      "properties": {
        "size": {
          "type": "integer",
          "minimum": 1,
          "maximum": 50
        }
      }
    }
  }
}
~~~

**Note:** `format: "date"` behavior depends on the JSON Schema implementation/configuration: some validators treat format as an annotation rather than asserting by default. If date validity affects permissions or resource limits, **enable format assertions or run a dedicated tested validator**. `additionalProperties: false` at each object level blocks unknown keys, yet does not catch duplicate raw member names already collapsed by the parser.

### 15.2. Mutations to test against the schema

- Unknown keys at root, `filter`, `sort`, or `page`.
- Missing `required`, extra nested structures, `null` in every field.
- Invalid enum strings, upper/lower variations, empty strings.
- `page.size` as bool, string, float, large exponent, 0, or 51.
- `filter.createdAfter` as malformed/invalid calendar dates.
- Arrays replacing objects, nested arrays replacing scalars.
- Duplicate keys and non-standard JSON rejected by parser before schema.

### 15.3. Schema validation does not replace authorization

Schema-valid JSON can still carry a resource ID belonging to another tenant. **Actor/tenant access checks** must run in the server/business layer, never assuming type/range validation suffices.

### 15.4. Do not let a validator strip unknown fields while a mapper reads raw input

If middleware strips unknown fields yet the handler still passes raw `req.body` into an ORM create/update, the policy has no effect. Fuzzing must confirm **only the sanitized/typed DTO** feeds side effects.

## 16. NoSQL operator injection via nested objects

### 16.1. Anti-pattern: passing raw filters

~~~javascript
// AVOID: filter comes from client, containing arbitrary keys/operators.
const records = await collection.find(req.body.filter).toArray();
~~~

A nested object ceases to be text and becomes **MongoDB query syntax**. Even with syntactically valid JSON, an attacker can alter operators or conditions outside the contract.

### 16.2. Build queries from typed fields

~~~javascript
const ALLOWED_STATUSES = new Set([
  "open", "closed", "pending"
]);

function buildOrderFilter(input, actor) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new TypeError("Invalid filter");
  }

  const keys = Object.keys(input);
  for (const key of keys) {
    if (key !== "status" && key !== "createdAfter") {
      throw new TypeError("Unknown filter field");
    }
  }

  if (!ALLOWED_STATUSES.has(input.status)) {
    throw new TypeError("Invalid status");
  }

  // actor.tenantId must come from authenticated server context.
  const query = {
    tenantId: actor.tenantId,
    status: input.status
  };

  if (input.createdAfter !== undefined) {
    const date = parseApprovedDate(input.createdAfter);
    query.createdAt = { $gte: date };
  }

  return query;
}
~~~

`parseApprovedDate` is a **server-defined validator/parser** checking format, range, and calendar validity; it is not a built-in function. Enforce actor/tenant ownership and query/resource limits in real code. The `$gte` operator is **chosen by code**, not taken from raw client objects. Never let `actor.tenantId` be self-declared in the request body.

### 16.3. Fuzz oracle

An input like `{"status":{"$ne":"closed"}}` must be rejected by type/enum validation, **never** becoming `status: {$ne: ...}`. Disallowed nested `$or`s must be blocked. Tests need repository spies or test DB fixtures verifying **the built query AST**, not just HTTP status.

### 16.4. Scope of NoSQL fuzzing

MongoDB, Elasticsearch/OpenSearch, document DBs, and JSONPath query APIs have **different query languages**. Do not apply one generic operator list assuming every engine behaves identically. Fuzzers need adapters matching the **real interpreter and allowed query grammar**.

## 17. Prototype pollution and object mapping in JavaScript

JavaScript objects have prototype chains and keys carrying special semantics in certain merge/traversal patterns. Using a JSON object as a **config/options patch** can alter unintended state even without executing JS source.

### 17.1. Anti-pattern: deep-merging arbitrary objects

~~~javascript
// AVOID: Do not pass raw user JSON into a privileged config.
deepMerge(serverConfig, req.body.options);
~~~

Behavior depends on the deep-merge library, mapping, and traversal logic. Never assume every `Object.assign` or `JSON.parse` automatically causes prototype pollution; bugs usually arise at the **object-consuming merge/key-assignment step**.

### 17.2. Better option: explicit DTO fields

~~~javascript
function approvedOptions(value) {
  if (!value || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new TypeError("Invalid options");
  }

  const allowed = new Set(["pageSize", "showSummary"]);
  for (const key of Object.keys(value)) {
    if (!allowed.has(key)) {
      throw new TypeError("Unknown option");
    }
  }

  if (!Number.isInteger(value.pageSize) ||
      value.pageSize < 1 || value.pageSize > 50) {
    throw new TypeError("Invalid page size");
  }

  if (typeof value.showSummary !== "boolean") {
    throw new TypeError("Invalid showSummary");
  }

  return {
    pageSize: value.pageSize,
    showSummary: value.showSummary
  };
}
~~~

This returns a **new object with fixed field names**, never merging arbitrary keys. If a schema genuinely needs arbitrary dictionary keys, pick a suitable structure such as `Map`/null-prototype object and guard reserved keys/operations on access.

### 17.3. Fuzz cases to include

- Object keys `__proto__`, `prototype`, `constructor` at multiple levels.
- Nested arrays containing objects with reserved keys.
- Mixed casing and keys using Unicode escapes representing the same characters.
- Unknown keys at DTO root and child objects.
- Merging the same object across multiple requests/tenants.
- Inspect **object prototypes and privileged configs** before/after tests, not just responses.

### 17.4. Real test oracle

A contract stating "users can only change `pageSize`/`showSummary`" must guarantee `isAdmin`, `allowExternalFetch`, `tenantId`, and globally shared defaults **stay unchanged**, even when inputs embed metadata-like nested keys. Inspect side effects and subsequent requests for **persistent pollution**.

## 18. JSON Patch, Merge Patch, and nested path injection

Some APIs accept **RFC 6902 JSON Patch** or **RFC 7396 JSON Merge Patch** instead of simple DTOs. Such patch documents are **data-modification control languages**, not mere JSON blobs.

### 18.1. JSON Patch document

~~~json
[
  {
    "op": "replace",
    "path": "/profile/displayName",
    "value": "Customer"
  }
]
~~~

The `op`/`path` vocabulary and pointer syntax specify the **mutation target**. A client can target deep paths, array indexes, or privileged fields unless the app enforces allowlists/authorization.

### 18.2. Do not allow patching every path

~~~text
Allowed:
  /profile/displayName
  /preferences/theme

Forbidden:
  /role
  /tenantId
  /permissions/*
  /billing/ownerId
  /system/*
~~~

This is an **illustrative business policy**. Verify JSON Pointer escape semantics like `~0` and `~1`, array indexes/`-`, per-operation permissions, transactionality, and post-decode paths. Never validate raw paths with a naive `startsWith` and then hand off to a patch engine that parses differently.

### 18.3. Merge Patch `null` semantics

In JSON Merge Patch, `null` can mean **delete field** in a patched object, unlike a DTO update treating null as an ordinary value. Fuzz explicit `null` on nested privileges and ensure the server permits deleting only authorized fields.

### 18.4. Atomicity and side effects

If a patch contains multiple operations, a rejected operation must not leave prior changes committed unless the API contract explicitly supports partial mutations with designed transactions/rollbacks. Test with fixtures and a side-effect oracle.

## 19. SQL/ORM and dynamic identifiers from JSON

### 19.1. Fields that must never be concatenated into SQL source

~~~javascript
// AVOID:
const sql = "SELECT * FROM orders ORDER BY " + input.sort.field;
~~~

`sort.field` here is a **SQL identifier/structure**, not a value to concatenate directly. Successfully parsing nested JSON `{"sort":{"field":"..."}}` does not prevent SQL injection.

### 19.2. Allowlist for selecting column and direction

~~~python
ALLOWED_SORT_COLUMNS = {
    "createdAt": "created_at",
    "total": "total_cents",
}

def build_order_sql(sort_field: str, direction: str):
    if sort_field not in ALLOWED_SORT_COLUMNS:
        raise ValueError("Invalid sort field")
    if direction not in ("asc", "desc"):
        raise ValueError("Invalid direction")

    column = ALLOWED_SORT_COLUMNS[sort_field]
    order = "ASC" if direction == "asc" else "DESC"

    # column and order come solely from code-owned mappings/enums.
    return (
        f"SELECT id, created_at, total_cents "
        f"FROM orders WHERE tenant_id = %s "
        f"ORDER BY {column} {order} LIMIT %s"
    )
~~~

Queries built by the function must still execute via the driver with **bound parameters for `tenant_id` and page size**. Placeholder style depends on the specific DB/driver; never concatenate `tenant_id` directly into SQL.

### 19.3. JSON parameterization is insufficient for identifiers

A JSON object passed via a prepared statement as a `jsonb` value may be SQL-syntax safe, yet if downstream code runs **dynamic SQL functions, JSONPath, or query languages**, review where the value gets re-interpreted.

### 19.4. Fuzzing at the query boundary

A request with `sort.field` as an object/array/null or non-allowlisted name must be rejected before reaching the DB. A valid `sort.field` must map to the **exact permitted column**, never producing a different query when encoded/normalized differently.

## 20. Nested JSON and other interpreters

### 20.1. HTML/XSS from JSON data

~~~javascript
// AVOID when label is user-controlled:
element.innerHTML = response.result.label;

// Correct when only text is needed:
element.textContent = response.result.label;
~~~

Valid JSON does not make values HTML-safe. Fuzz nested strings containing markup-like text and inspect DOM structure, not just the JSON response.

### 20.2. Template injection

If an application reads a field like `payload.template` and compiles it as template **source** in a privileged context, that is a template trust boundary. Fuzzers must verify the endpoint accepts only an **authorized template ID** or binds values as data inside a trusted template, never arbitrary source.

### 20.3. URL/SSRF

A nested field `options.webhook.url` may be fetched/called back by the server. Fuzz scheme/origin/path/redirect semantics in **test environments and approved internal URLs**; never send fuzzed SSRF requests to metadata services, unauthorized private addresses, or arbitrary internet hosts. URL allowlists and network egress controls matter more than regexes on raw JSON.

### 20.4. OS commands, LDAP, XPath, and JSONPath

JSON is merely a carrier. If a nested string becomes an OS command argument, LDAP filter fragment, XPath expression, or JSONPath query, use **interpreter-appropriate safe APIs and escaping/parameterization**. Never assume "it's all JSON" implies one shared encoder.

### 20.5. Prompt injection

A nested field containing user content, documents, or tool outputs may enter an LLM prompt. Fuzzing can test **data/instruction isolation, tool permission boundaries, and output validation**, whereas HTML escaping does not solve prompt injection. Never grant tool permissions based on instructions inside untrusted nested JSON documents.

## 21. Building a test harness: generator, adapter, and oracle must be separate

A good harness is more than a JSON generator; it comprises **independently testable components**:

~~~mermaid
flowchart LR
    A["Seed corpus + schema"] --> B["Deterministic generator / mutator"]
    B --> C["Budget guard: bytes, depth, nodes, cases"]
    C --> D["Target adapter: in-process / test API"]
    D --> E["Response + DB spy + state snapshot"]
    E --> F["Security oracles"]
    F --> G{"PASS / FAIL / INCONCLUSIVE"}
    G --> H["Minimizer + regression artifact"]
~~~

### 21.1. Multi-class corpus

**Valid seeds:** contract-compliant documents used normally by low-privilege actors. **Near-valid mutations:** single wrong type/enum/required field or nested key. **Invalid JSON grammar:** broken quotes/duplicate keys/nonstandard literals. **Resource boundaries:** depth/width/bytes near lab caps. **Known regressions:** minimal inputs that previously caused bugs and were fixed.

### 21.2. Target adapters must not guess endpoints arbitrarily

An integration harness should point strictly to **approved instances/routes** using **synthetic** credentials/tenants. Never let a fuzzed JSON document supply the target host URL, DB connection string, or privileged headers to the harness itself.

### 21.3. Oracles must check both responses and state

For reads, check tenant/data scope and query ASTs. For writes, use **transaction fixtures or before/after DB snapshots**; if rejected, sensitive records must remain untouched. For queues/jobs, inspect asynchronous side effects, not just immediate HTTP responses.

### 21.4. Do not let tests modify shared environments

Never run mutations on real accounts, shared datasets, or production. Use seed/reset fixtures, test transaction rollbacks, disposable DBs, or isolated containers with hard limits. If targeting shared staging, align quotas/concurrency and scope with the owning team.

## 22. Illustrative in-process oracle: rejecting out-of-contract JSON before the DB

This example uses the Python standard library along with `strict_loads` and `require_page_size` from earlier sections. The adapter makes **no network calls** and uses a spy to count DB invocations.

### 22.1. Schema-enforced service test double

~~~python
import datetime
import re

ALLOWED_FILTER_KEYS = {"status", "createdAfter"}
ALLOWED_SORT_KEYS = {"field", "direction"}
ALLOWED_PAGE_KEYS = {"size"}
ALLOWED_ROOT_KEYS = {"filter", "sort", "page"}

STATUSES = {"open", "closed", "pending"}
SORT_FIELDS = {"createdAt", "total"}
DIRECTIONS = {"asc", "desc"}
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")


def ensure_keys(obj, allowed, required=frozenset()):
    if type(obj) is not dict:
        raise ValueError("Expected object")
    if not required.issubset(obj.keys()):
        raise ValueError("Missing field")
    if not set(obj.keys()).issubset(allowed):
        raise ValueError("Unknown field")


def parse_date(text):
    if type(text) is not str or not DATE_RE.fullmatch(text):
        raise ValueError("Invalid date format")
    return datetime.date.fromisoformat(text)


class RepositorySpy:
    def __init__(self):
        self.calls = []

    def search_orders(self, query_spec):
        self.calls.append(query_spec)
        return []


def handle_search(raw_json, actor, repo):
    if type(raw_json) is not str:
        return 400, {"code": "INVALID_JSON"}
    if len(raw_json.encode("utf-8")) > 4096:
        return 413, {"code": "REQUEST_TOO_LARGE"}

    try:
        doc = strict_loads(raw_json)
        ensure_keys(
            doc, ALLOWED_ROOT_KEYS, ALLOWED_ROOT_KEYS
        )
        filt = doc["filter"]
        sort = doc["sort"]
        page = doc["page"]

        ensure_keys(filt, ALLOWED_FILTER_KEYS, {"status"})
        ensure_keys(
            sort, ALLOWED_SORT_KEYS, ALLOWED_SORT_KEYS
        )
        ensure_keys(page, ALLOWED_PAGE_KEYS, {"size"})

        if type(filt["status"]) is not str or (
            filt["status"] not in STATUSES
        ):
            raise ValueError("Invalid status")

        if "createdAfter" in filt:
            created_after = parse_date(filt["createdAfter"])
        else:
            created_after = None

        if type(sort["field"]) is not str or (
            sort["field"] not in SORT_FIELDS
        ):
            raise ValueError("Invalid sort field")

        if type(sort["direction"]) is not str or (
            sort["direction"] not in DIRECTIONS
        ):
            raise ValueError("Invalid sort direction")

        size = require_page_size(page["size"])

    except (ValueError, TypeError, RecursionError):
        return 422, {"code": "INVALID_REQUEST"}

    if not actor.can_read_orders:
        return 403, {"code": "FORBIDDEN"}

    # Spec built by code from typed fields, not raw JSON filter.
    spec = {
        "tenantId": actor.tenant_id,
        "status": filt["status"],
        "createdAfter": created_after,
        "sortField": sort["field"],
        "direction": sort["direction"],
        "size": size,
    }
    rows = repo.search_orders(spec)
    return 200, {"rows": rows}
~~~

### 22.2. Limitations and assumptions of the test double

- `strict_loads` in section 13 can raise `json.JSONDecodeError`, a subclass of `ValueError`; duplicate errors are also `ValueError` and map to a generic error.
- The snippet does not enforce a **hard parse depth/CPU limit**; some parsers consume significant resources **before** raising `RecursionError`. Byte caps help limit impact yet do not replace parser-level depth caps and worker isolation.
- For malformed raw JSON, some projects return 400 instead of 422; tests must follow the **real API contract**, not force all parse errors to match this sample code.
- `actor` comes from trusted test context, never the body. Production implementations require authentication, resource/tenant authorization, and bounded query execution.
- `repo` is strictly a spy; it does not prove a real DB adapter parameterizes or blocks injection. Integration tests at the real DB query boundary remain necessary.

### 22.3. Oracle for out-of-contract mutations

~~~python
from types import SimpleNamespace
import json

actor = SimpleNamespace(
    tenant_id="tenant-test-a",
    can_read_orders=True
)

def test_invalid_mutations_do_not_query():
    for mutation in mutation_cases():
        repo = RepositorySpy()
        raw = json.dumps(mutation)
        status, response = handle_search(raw, actor, repo)

        assert status in (400, 413, 422)
        assert repo.calls == []
        assert response["code"] in {
            "INVALID_REQUEST",
            "INVALID_JSON",
            "REQUEST_TOO_LARGE",
        }

def test_valid_seed_uses_tenant_context():
    repo = RepositorySpy()
    status, response = handle_search(
        json.dumps(VALID_SEED), actor, repo
    )

    assert status == 200
    assert len(repo.calls) == 1
    assert repo.calls[0]["tenantId"] == "tenant-test-a"
~~~

### 22.4. Testing authorization branches

If an actor lacks read permission, a valid document must be denied **before** the repo call. If a client inserts an out-of-contract `tenantId`, the input is rejected. In practice, test **object-level** permissions too, since an actor allowed to search still cannot read arbitrary order IDs from another tenant.

## 23. Oracles for updates/mass assignment

Fuzzing mutating endpoints requires tracking persistent state changes.

### 23.1. Sensitive target example

~~~json
{
  "profile": {
    "displayName": "Customer"
  },
  "preferences": {
    "theme": "dark"
  }
}
~~~

An attacker might inject nested `role`, `ownerId`, `billingAccount`, or `permissions`. Those keys are valid JSON yet **outside the command contract**.

### 23.2. Before/after invariant

~~~text
Before:
  user.role = "viewer"
  user.tenant = "tenant-a"
  user.permissions = ["read:profile"]

After any unauthorized mutation request:
  user.role remains "viewer"
  user.tenant remains "tenant-a"
  user.permissions unchanged
  no writes to other tenants
  no privileged notifications/jobs created
~~~

### 23.3. Fail-closed does not mean "accept and ignore"

An ORM mapper may strip unknown fields at the DTO layer while another helper deep-merges the raw request body. Fuzzers must verify **strictly one sanitized DTO** flows through the data-access layer. If the contract mandates rejecting unknown fields, never return `200` just because a hidden helper drops them.

### 23.4. Races and retries

If a nested update fails on step three, earlier committed steps might persist. Tests should check **atomicity, idempotency, and cleanup**. For queue-based writes, wait for job completion within limits and verify final side effects rather than awarding PASS immediately on `202 Accepted`.

## 24. Depth limits, stack safety, and parsing resources

### 24.1. Why doesn't a byte cap replace a depth cap?

JSON like `{"a":{"a":{"a":...}}}` can nest very deeply while keeping file size modest. Recursive decoders, schema validators, mappers, or serializers can exceed recursion/stack limits.

### 24.2. Why doesn't a depth cap replace a width cap?

A shallow array with huge element counts can exhaust CPU/RAM/DB calls or produce huge JSON responses. Account for **depth + nodes + keys + bytes + generated query complexity**.

### 24.3. Suggested lab budgets (illustrative)

| Budget | Example limit for a test corpus | Rationale |
| --- | --- | --- |
| Input bytes | Max 4 KiB/case | Small, sufficient for many nested forms. |
| Nested depth | Max 5 levels | Tests logic without stressing parser. |
| Object keys | Max 4 children/node | Avoids branching explosion. |
| Array width | Max 4 items/node | Bounded traversal. |
| Total nodes | Max 100/node tree | Keeps generator predictable. |
| Cases/run | Max 1000 | Bounded CI runtime. |
| Per-case deadline | Per target SLO/test sandbox, e.g., 1 s | Prevents pipeline hangs. |
| DB pool | Dedicated test pool, low concurrency | Protects shared workloads. |

**Do not treat these numbers as production best practices.** Real API limits must be measured from workloads, data shapes, platforms, and user impact. For deeper testing, raise budgets under a **separately approved test profile**.

### 24.4. Timeouts and cancellation

An HTTP timeout does not ensure the DB/parser halted execution; the harness must **actually cancel workers/requests and clean up state**. When a target becomes unhealthy, mark `INCONCLUSIVE` or a confirmed resource error rather than endlessly retrying heavy cases.

### 24.5. Log amplification

A large case can appear verbatim in exception logs or test artifacts. Cap response/log bytes, redact secrets, and retain only **approved minimized test inputs**. Never let the fuzzer become a log/storage exhaustion vector.

## 25. Differential fuzzing across parsers and validators

### 25.1. Compare only after defining a canonical contract

If one parser returns a `dict` and another returns a custom object, normalize both to a **strongly typed JSON value model** before comparing—never compare raw string representations, since key order can legitimately vary.

### 25.2. Discrepancies to watch for

- Duplicate keys: first/last-wins vs reject.
- Invalid UTF-8: reject vs lossy replacement.
- Non-standard numbers: `NaN`/`Infinity` accepted as extensions.
- Numeric precision: large integers, exponents, decimals.
- Surrogates/Unicode escape behavior.
- Unknown fields: reject, strip, or retain.
- Case-insensitive aliases and naming conventions.
- Timestamp/date coercion from strings.
- Top-level scalars/arrays valid in JSON grammar yet invalid for the endpoint schema.

### 25.3. Test data on identical bytes

~~~text
JSON bytes
  -> parser/validator A -> normalized structure A
  -> parser/validator B -> normalized structure B
  -> compare semantic type/value/keys
  -> if different, test whether trust boundary is affected
~~~

Do not compare a URL-decoded body against a non-URL-decoded body and call it a parser differential; **representation levels must match**.

### 25.4. Do not infer vulnerabilities automatically from differences

If a gateway skips validating `commentBody` while the backend validates/escapes it safely, the parser difference may cause no privilege bypass. Conversely, if the gateway filters `role` differently than the backend object mapper, that is a **candidate security boundary**. Demonstrate actual side effects or privilege impact.

### 25.5. Record parser configurations in reproductions

When filing a bug, record **runtime, JSON library/parser version, numeric handling, duplicate policy, schema-validator version, and deployment settings**. Naming only the framework is insufficient because behavior changes with configuration.

## 26. Metamorphic testing for nested JSON

**Metamorphic testing** checks relationships between inputs/outputs when exact outputs per case are unknown.

### 26.1. Object member order

With unique keys, permuting object member order **must not** change business outcomes if the API contract treats objects as unordered mappings. If authorization/filtering outcomes change, investigate serializers/mappers/parsers. Do not apply this rule to **arrays**, since array order is usually meaningful.

### 26.2. Optional fields with clear defaults

If `createdAfter` is optional, omitting it vs setting the server-defined default may be equivalent **if the contract specifies it**. However, missing, `null`, and empty string can differ; do not assume identical invariants without verifying semantics first.

### 26.3. Equivalent JSON string escapes

`"a"` and `"\u0061"` produce the exact same Unicode string in standard JSON parsers. If authorization or lookup diverges post-parse, inspect **raw vs decoded representations** and subsequent transformations. There is no valid reason to decode a second time post-parse.

### 26.4. Unknown key mutation

Under an `additionalProperties: false` policy, adding an unknown key must **flip accept to reject**, never broaden queries or elevate permissions. This is a strong property for API commands.

### 26.5. Role/tenant invariance

Adding `"role":"admin"` to the body must never alter the actor's role; altering `tenantId` in the body must never shift results to another tenant. If the schema rejects prior to the handler, verify **zero DB side effects**.

### 26.6. Shrinking compatible with metamorphic properties

When reducing inputs, preserve the input pair sharing the expected relation and still reproducing the divergence; never shrink into a different JSON where the oracle no longer applies.

## 27. Minimizing/shrinking failing inputs to find root causes

Effective fuzzing relies on reducing complex cases to the **smallest possible reproduction**.

### 27.1. Useful reduction order

1. Remove siblings unrelated to the failure.
2. Trim array elements while the failure still reproduces.
3. Reduce unnecessary nesting depth.
4. Shorten strings/numbers while preserving the bug.
5. Replace real data with synthetic values to avoid PII.
6. Verify the failure **multiple times** in a stable environment.
7. Preserve exact serialized raw bytes when the bug involves duplicate keys or parser differentials.

### 27.2. Do not lose the bug trigger

If a bug stems from **duplicate raw member names**, parsing and re-serializing via a normal map erases duplicates. If it stems from Unicode escapes, converting to decoded strings breaks reproduction. Minimize in the **exact representation** where the bug occurs.

### 27.3. Ensure reduction does not create false positives

A smaller case might shift from "parser accepted then mapper bypassed" to "malformed JSON parser reject". If a test asserts only `status != 200`, it may misclassify this as the same bug. Oracles must preserve the **failure category/side-effect signature**.

### 27.4. Regression artifact

A concise report might look like:

~~~yaml
caseId: nested-json-duplicate-role-001
targetOperation: users.updatePreferences
representation: raw_http_json
expected: reject_duplicate_member
observed: parser_mismatch_candidate
seed: 2026
caseIndex: 17
parserConfig: strict-json-test-profile
corpusVersion: v1
sensitiveContentIncluded: false
~~~

This is **illustrative metadata**, not a confirmed bug. Save synthetic minimal JSON inputs in controlled corpora; never store production payloads/credentials.

## 28. Classifying defects after fuzzing

### 28.1. Parser/syntax defect

Invalid bytes, invalid Unicode, or malformed syntax accepted or causing crashes. Fix at the **ingress parser policy**, rather than tacking blacklists onto the business layer.

### 28.2. Schema/mapper defect

Unknown nested fields slip past validation and alter server-owned settings; fix with **strict DTO validation and data-only mapping**. Check framework defaults like coercion, aliases, and unknown-field handling.

### 28.3. Injection/query-shape defect

Objects/fields become SQL identifiers, NoSQL operators, JSONPath, template source, or shell arguments. Fix the trust boundary using **parameterization, operator/identifier allowlists, and typed APIs**, rather than merely masking errors.

### 28.4. Authorization defect

Inputs alter owner/tenant/role or access out-of-scope records. Enforce **authenticated actor context and object-level authorization**; resource IDs always need ownership checks even when schema-valid.

### 28.5. Resource/availability defect

Depth, width, nested OR/grouping, or output size exceeds limits causing timeouts/CPU/memory exhaustion. Add **byte/depth/node/query cost budgets, cancellation, concurrency caps, and rollbacks**.

### 28.6. Error disclosure defect

Exceptions return stacks/queries/template paths or raw request bodies. Map to **safe public errors**, minimized structured logs, and proper HTTP statuses; a parser that rejects safely yet leaks secrets in errors is still a separate bug.

### 28.7. Do not mark a test PASS just because status is 4xx

If a route rejects after writing to the DB, publishing queue messages, or altering privileged config, HTTP 4xx is insufficient. Test **side effects, logs, session state, and retry behavior** under workload.

## 29. Nested JSON test matrix by trust boundary

The table below is a **test plan** for a command API using nested objects, not a payload list to fire at arbitrary systems. Each case needs its own fixture, expected contract, and oracle.

| Test group | Variant | Invariant/expected behavior |
| --- | --- | --- |
| Valid baseline | Schema-compliant object | Processed within the right tenant scope. |
| Top-level scalar | `null`, string, number | Rejected if API requires a root object. |
| Top-level array | Array replacing root object | Rejected per data contract. |
| Missing object | Missing `filter` | Rejected or documented default. |
| Explicit null | `filter:null` | Never falls back to an "all" query. |
| Empty object | `filter:{}` | Enforces required fields, never broadens search. |
| Extra root key | `role`, `tenantId` | No mass assignment; rejected per policy. |
| Extra nested key | `filter.unexpected` | Rejected at child schema level. |
| Scalar → object | `status:{"$ne":"closed"}` | Never turns object into NoSQL operator. |
| Scalar → array | `status:["open"]` | Rejected if field must be an enum string. |
| Scalar → null | `status:null` | Rejected, never defaults to "any". |
| Boolean → integer | `page.size:true` | Never treats boolean as size 1. |
| Number → string | `page.size:"20"` | Enforces strict schema, no implicit coercion. |
| Fractional number | `page.size:20.5` | Never truncates fractional part to 20. |
| Huge exponent | `1e100` | Rejected per range/parser policy. |
| Negative or zero | `page.size:0` or `-1` | Never becomes unlimited. |
| Boundary value | Exact min/max | Accepted under proper conditions. |
| Boundary violation | Min-1/max+1 | Rejected before DB. |
| Duplicate root member | `role` appears twice | Rejected at parser ingress. |
| Duplicate nested member | Two `filter.status` | No first/last-wins ambiguity. |
| Unknown case alias | `isAdmin`/`isadmin` | Never normalized into privileged setter. |
| Reserved JS key | `__proto__` in child | No prototype pollution/config mutation. |
| Nested reserved key | `constructor.prototype`-like object structure | Never deep-merges privileged state. |
| Long key | Key string near byte cap | Rejected/handled within budget. |
| Unicode escape | `\u0061` representing `a` | Never bypasses field-name validation. |
| Invalid Unicode | Invalid surrogate per policy | Parser rejects/normalizes per contract. |
| Duplicate-by-normalization | Visually similar keys | Never bypasses field/permission checks. |
| Empty array | `items:[]` | No infinite loops or default side effects. |
| Mixed-type array | Objects, null, numbers | Items validated individually. |
| Deep object | Depth near/over budget | Controlled rejection/no crash. |
| Wide array | Width near/over budget | Controlled rejection/no excessive work. |
| High sibling count | Many keys under one object | Key/node/byte quotas operate. |
| Partial update | Multi-operation patch | Transactionality per contract. |
| Forbidden JSON Pointer | Path to `/role` | Rejected before write. |
| JSON Pointer escapes | `~0`/`~1` in path | Normalized per parser, no prefix bypass. |
| Merge Patch null | `role:null` | Never deletes privileged field. |
| Tenant switch | Tenant ID in root/child | Actor context is the sole authority source. |
| Owner ID mutation | Nested owner/creator ref | No unauthorized ownership change. |
| SQL sort field | Unexpected identifier | Rejected before query builder. |
| NoSQL operator | `$or`, `$ne` as objects | Never passed raw into DB operator grammar. |
| JSONPath expression | User field becomes path source | Allowlist/typed path policy. |
| HTML sink | Nested markup-like string | Rendered as text or sanitized HTML. |
| Template source | Nested expression-like string | Never compiled as template code. |
| Webhook URL | Disallowed scheme/origin | Blocked by URL policy before network call. |
| Malformed syntax | Missing quote/bracket | Parser rejects without stack leak. |
| Non-standard literal | `NaN`/`Infinity` | Standard JSON enforced. |
| Parser mismatch | Gateway and backend map differently | No authz/operation divergence. |
| Timeout | Controlled slow test in lab | Cancel/cleanup, no retry storm. |
| Logging | Payload with fake secret marker | No raw secret/context in logs. |
| Repeat requests | Many invalid cases | Rate/queue budgets and isolation. |
| Post-failure state | Subsequent test runs immediately | No polluted prototype/session/DB. |

### 29.1. Do not use a single expectation for every test

A valid document may return `200`, schema-invalid mutations `422`, malformed JSON `400`, oversized bodies `413`, and missing permissions `403`/`404` per policy. **Oracles must match the contract**, not just accept "anything other than 500".

### 29.2. Test both parser behavior and business logic

Malformed requests should be rejected by the parser **before reaching business handlers**. Wrong-tenant requests can be schema-valid yet must be **denied by authorization**. Raw NoSQL objects can cause query misuse even if a permissive parser/schema returns `200`; inspect the query AST or DB fixtures.

### 29.3. Test side effects of rejected requests

For every out-of-policy mutation, assert:

- Zero unauthorized DB writes.
- Zero privileged message queue/event jobs.
- Zero role/permission/tenant scope changes.
- Zero external fetches to non-allowlisted URLs.
- Zero raw input/secret leaks in responses/logs.
- Zero leftover connection/transaction/session state.

### 29.4. Maintain valid baselines to measure false positives

If a fuzzer generates 100% invalid cases, you will not know if the app **accidentally rejects valid requests** after enabling strict schemas or changing parsers. Keep a valid corpus to compare behavior across changes.

## 30. Running fuzzing in CI/CD without overloading systems

### 30.1. Three testing profiles

| Profile | Goal | When run | Scale |
| --- | --- | --- | --- |
| **Fast deterministic** | Boundary/schema regressions | Every PR | Few cases, fixed seeds, in-process/stubs. |
| **Integration bounded** | DB/ORM/authorization/parser behavior | Post-merge, dedicated CI/staging | Hundreds/thousands of cases within time budget. |
| **Longer campaign** | Combinatorial/differential cases | Scheduled with owner | Dedicated disposable environment, hard limits. |

Profiles are illustrative. Case counts and durations must match **CI SLOs/target capacity**; no single count fits all services.

### 30.2. CI orchestration

~~~text
1. Build application and pinned test dependencies
2. Start isolated service + disposable DB fixture
3. Seed two synthetic tenants and stable records
4. Run valid baseline cases
5. Run bounded nested JSON corpus + oracles
6. Classify failures, auto-minimize in budget
7. Save scrubbed failure artifact (seed/input/versions)
8. Reset DB/state; collect coverage/metrics
9. Fail pipeline on confirmed security invariant violation
10. Teardown resources even on timeout
~~~

### 30.3. Do not fuzz production by default

Production endpoints hold real data, different workloads, and legal/operational constraints; test payloads can trigger writes, notifications, DB resource consumption, or data leaks. **Use only authorized test environments**, with test tenants, egress restrictions, and least privilege.

### 30.4. Network isolation

If the harness performs HTTP calls, bind targets to an **approved loopback/test-host allowlist**, never taking arbitrary URLs from test inputs. Block outbound access to metadata/IP ranges and non-test services. A fuzzed URL inside nested JSON is purely **data sent to the test target**, never a destination for the harness itself.

### 30.5. Do not keep running endlessly after failures

Once a crash, exceeded memory/resource threshold, or unhealthy DB fixture is detected, halt the campaign or throttle load. Never retry failing inputs thousands of times to boost reproduction odds; aim for stable **single-case reproduction**.

### 30.6. Store sufficient reproduction info without storing real data

An artifact should capture **seed, case index, input bytes or minimized fixture, schema version, parser settings, target commit, expected/observed behavior**. Strip credentials, tokens, and PII before saving; if sensitive data genuinely requires investigation, route it through a restricted evidence workflow.

## 31. Code coverage does not equal security coverage

Fuzzing is easily judged by request counts or branch coverage percentage. Those metrics help yet do not prove authorization or query safety.

### 31.1. Appropriate coverage dimensions

- **Schema branches:** required/optional/unknown, enum/bounds/types.
- **Structural classes:** objects/arrays, depth, mixed arrays, duplicates.
- **Parser paths:** syntax, content-type, charsets, numeric policies.
- **Business branches:** valid/invalid filters, sorts, patches, updates.
- **Security controls:** actor/tenant authz, forbidden fields, SQL/NoSQL query builders.
- **Sinks:** HTML/URL/template/logging consumers of nested data.
- **Error handling:** 4xx/5xx, rollbacks, timeouts, zero secret disclosure.
- **Resource bounds:** bytes/depth/nodes/rows/DB calls/concurrency.

### 31.2. Count distinct test obligations instead of payload counts

A campaign sending 10,000 variations of one string field can cover less ground than 100 cases targeting **different trust boundaries**. Record **which oracles were exercised**, not just generated payload counts.

### 31.3. Coverage tracks releases/schemas

If an API evolves `filter.status` from an enum into a nested advanced-search config object, **update the schema, generator, and security invariants together**. Do not leave the fuzzer asserting all objects are invalid once the contract intentionally evolves.

### 31.4. Avoid "no 500s" as the sole metric

An endpoint can return `200` steadily with broken permissions, or reject all requests without ever returning 500. Both positive tests and stateful security oracles are required.

## 32. Triaging a failure from nested JSON fuzzing

### Step 1 — Capture exact case details

Save **raw bytes if parser-related**, parsed JSON structure if schema-related, seed, case index, runtime, and target build. Remove sensitive data and never copy production payloads.

### Step 2 — Confirm target health

A timeout might stem from a slow test DB or exhausted pool from a prior case. Check health, queue backlogs, CPU, logs, and connection state before blaming the input.

### Step 3 — Reproduce with a clean test fixture

Reset state, run a single case, test least-privilege permissions and **identical parser/config**. If non-deterministic, classify as `INCONCLUSIVE` and check races/async effects first.

### Step 4 — Pinpoint the first diverging layer

Did the parser accept duplicates? Did the schema accept a wrong type? Did the mapper reshape the object? Did the query builder pass raw operators? Did authorization use a body tenant ID? Did a template/HTML sink parse strings? Pinpoint the **exact boundary where data became behavior**.

### Step 5 — Check side effects

Inspect DB state/queries, queue jobs, file/network activity, log leaks, and user/tenant visibility. A `4xx` can still be a security failure if side effects executed before rejection.

### Step 6 — Minimize and classify

Shrink the case while keeping the **failure signature**: query operator bypass, privilege mutation, parser mismatch, or resource limit. Never shrink into malformed JSON and report the same bug.

### Step 7 — Fix the root cause

Enforce strict parsers/DTOs, typed query builders, object merge allowlists, pointer authorization, bounded recursion, or context-aware output encoding. **Never just add a single-key blacklist** if the pipeline still accepts arbitrary structures.

### Step 8 — Regression tests

Add the minimal case to the corpus, property/metamorphic tests, and positive baselines. Check impacts across all clients/workers sharing the schema; update policy versions and consumer data contracts.

### Step 9 — Monitor the release

Watch invalid-request rates, 5xx, query/performance, secret leakage, failures, and legitimate traffic post-deploy. If strict validation alters an external API contract, handle versioning/compatibility explicitly instead of silently disabling unknown-key checks.

## 33. Case study: nested filter broadens a NoSQL query unexpectedly

### 33.1. Context

An order-listing API intends to let users filter by `status` and `createdAfter`. The developer reads the JSON body and forwards `req.body.filter` straight to the database adapter.

~~~javascript
// Illustrative anti-pattern in a hypothetical application:
const query = req.body.filter;
const rows = await collection.find(query).toArray();
~~~

The JSON parser runs cleanly with zero JavaScript `eval`, yet **nested object data is interpreted as database query grammar**.

### 33.2. Corpus that uncovers the bug

The fuzzer starts from a seed:

~~~json
{
  "filter": {"status": "open"},
  "sort": {"field": "createdAt", "direction": "desc"},
  "page": {"size": 20}
}
~~~

A mutation converts the `status` scalar into a nested operator-like object:

~~~json
{
  "filter": {
    "status": {
      "$ne": "closed"
    }
  },
  "sort": {"field": "createdAt", "direction": "desc"},
  "page": {"size": 20}
}
~~~

This is an **isolated-environment test fixture**, not a valid input permitted for customers. If the raw object passes straight into a MongoDB filter, query semantics can change outside the contract.

### 33.3. Proper oracle

- Input must be **rejected at the schema/typed filter layer** because `status` is not a string enum.
- DB query spy must never observe user-chosen raw `$ne` operators.
- Actor's tenant predicate must always be present and un-overwritable.
- Other tenants' records never appear, even if input embeds a deeply nested `tenantId`.
- Responses/errors never leak raw queries, stacks, or DB configs.

### 33.4. Remediation

Build query dicts from a **server-owned template of predicates**, picking operators in code, binding/validating user values, and setting tenant scope from the authenticated actor. Add index/pagination budgets and regression tests covering both normal and invalid requests.

### 33.5. Why isn't filtering the `$ne` key enough?

Query languages expose many operators, nested structures, and alternate interpretation paths. Blocking one key while forwarding arbitrary input objects to the query engine **expands the attack surface requiring testing**. Defense means **never letting arbitrary data choose grammar**.

### 33.6. Scoring the failure

A `200` returning broader orders is a **query-shape defect**; if it exposes cross-tenant orders, it is also an **authorization failure**. A `422` pre-DB via typed validation, zero side effects, and generic error envelope is the proper behavior.

## 34. Case study: duplicate keys cause parser divergence

### 34.1. Context

Gateway and backend API use different JSON parsers/configs when inspecting `role` and `permissions` in user profile updates.

~~~json
{
  "preferences": {
    "theme": "light"
  },
  "role": "viewer",
  "role": "admin"
}
~~~

One layer may read the first value while the other reads the last. **This is strictly a candidate test** for parser differentials, not a claim that any specific technology pair behaves this way.

### 34.2. Test steps

1. Send **raw JSON bytes** with duplicate member names to the test environment; do not build via a map and serialize, which erases duplicates.
2. Capture the normalized documents seen by gateway and backend via authorized hooks.
3. Verify parser error policies and HTTP responses without logging raw payloads by default.
4. Check privileged fields before/after; any unauthorized privilege change is a security failure.
5. Test duplicates at the root and deep inside objects/array items, within hard caps.

### 34.3. Defenses

Reject duplicate member names at the **ingress parser** of security-sensitive endpoints consistently across gateway/backend; never consume the raw document at one layer after another layer validated a mapped object. Keep DTO allowlists and authorization, because rejecting duplicates **does not prevent other mass-assignment bugs**.

### 34.4. Regression artifact

Save the exact minimized raw JSON testcase, parser versions, configs, and expected `REJECT_DUPLICATE_JSON_MEMBER`. Never deserialize and re-serialize the reproduction, as that strips the property being tested.

## 35. Case study: JSON Patch and privileged nested fields

A profile-update API permits changing `displayName`/`theme`, yet accepts arbitrary JSON Patch paths.

~~~json
[
  {
    "op": "replace",
    "path": "/role",
    "value": "admin"
  }
]
~~~

This example is a **negative test** in a test fixture, not an allowed operation. Even though JSON syntax and `op` match the patch language, the operation **must be denied by path authorization**.

### 35.1. Deeper testing

- Escaped paths (`~0`/`~1`) and aliases must be properly canonicalized by the parser.
- Array indexes must be checked when patching nested lists containing owner/permission metadata.
- Multi-operation patches must have clear transaction semantics; never commit the first operation before rejecting a later one.
- Server-only fields like `role`, `tenantId`, and `verified` must not be modifiable via parent-object replacement.
- Users must not replace the entire `profile` object if it contains nested privileged subfields.

### 35.2. Remediation

Use an **allowlist of patch operations and canonical target paths**, verify resource ownership per actor, build typed update commands, and execute atomically per contract. Do not rely on checking whether the raw string `role` appears literally; pointer decoding and parent-replacement structures must be interpreted uniformly.

## 36. Property-based fuzzing with Hypothesis (optional)

**Hypothesis** is a Python library for generating values via strategies and shrinking failing examples. This example is strictly for a **test runner using synthetic data**, makes no network calls, and cannot replace full integration tests.

### 36.1. Strategy generating nested JSON

~~~python
from hypothesis import given, settings, strategies as st
import json

safe_text = st.text(
    alphabet=st.characters(blacklist_categories=("Cs",)),
    max_size=20,
)

scalars = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-1000, max_value=1000),
    st.floats(
        min_value=-1000.0,
        max_value=1000.0,
        allow_nan=False,
        allow_infinity=False,
    ),
    safe_text,
)

nested_json = st.recursive(
    scalars,
    lambda child: st.one_of(
        st.lists(child, min_size=0, max_size=4),
        st.dictionaries(
            keys=st.text(
                alphabet=st.characters(
                    blacklist_categories=("Cs",)
                ),
                min_size=1,
                max_size=12,
            ),
            values=child,
            min_size=0,
            max_size=4,
        ),
    ),
    max_leaves=24,
)

@settings(max_examples=100, deadline=500)
@given(nested_json)
def test_any_json_has_bounded_business_outcome(value):
    raw = json.dumps(
        value, ensure_ascii=True, separators=(",", ":")
    )
    # Controlled failure due to budget is an acceptable outcome.
    if len(raw.encode("utf-8")) > 4096:
        return

    repo = RepositorySpy()
    actor = type(
        "Actor", (),
        {"tenant_id": "tenant-test-a",
         "can_read_orders": True}
    )()

    status, response = handle_search(raw, actor, repo)

    # Test double from section 22 must only accept or reject cleanly.
    assert status in (200, 400, 413, 422)

    if status != 200:
        assert repo.calls == []
        assert "code" in response
    else:
        assert len(repo.calls) == 1
        assert repo.calls[0]["tenantId"] == "tenant-test-a"
~~~

### 36.2. Strategy limitations

`max_leaves=24` keeps trees small in leaf count yet is **not an exact absolute limit on nesting depth**. `max_size=4` caps each child array/object; the generator can still yield varied structures. When testing extreme depths, add a separate profile with **explicit depth/node caps** and hard worker timeouts/isolation.

### 36.3. Test framework deadlines are not hard kills

`deadline=500` in Hypothesis flags slow/flaky examples; it **does not necessarily kill a hung thread/process immediately after 500 ms**. CI/harnesses need process-level timeouts/cancellation and must never run against shared databases.

### 36.4. Do not rely on automatic shrinking for raw duplicate JSON

A strategy generating Python dicts and calling `json.dumps` **cannot produce duplicate raw JSON member names**. Those cases require **raw-text fixtures or grammar-aware generators** and minimizers preserving raw representations. Hypothesis tests do not replace differential tests.

### 36.5. Security oracles matter more than automated coverage

`assert status != 500` is weaker than checking **zero privileged side effects, tenant scope, SQL/NoSQL query ASTs, and zero raw HTML execution**. When a production defect occurs, add the corresponding oracle to property tests rather than saving just one payload.

### 36.6. Determinism and CI

Property-based engines can cache and replay failing examples in a tool-specific database. In CI, record **Hypothesis version, seed/profile, and minimal failing example**, rather than assuming results reproduce from timestamps alone. Ensure test artifacts hold no live secrets/PII.

## 37. Common misconceptions

**"If the JSON parser accepts it, the data is safe."** No. The parser only interprets grammar; objects must still pass schemas, authorization, and downstream interpreters.

**"JSON cannot cause SQL injection because quotes are escaped."** No. A JSON field can still be concatenated into SQL source later. Use parameter binding/identifier allowlists.

**"A JSON object in MongoDB is just data."** Not if the application passes the raw object straight as a query filter; reserved operator keys become query grammar.

**"Nested JSON fuzzing just needs malformed JSON."** No. Deep bugs often emerge when JSON is syntactically valid yet violates schema, permissions, or query semantics.

**"Checking status 500 is enough."** No. A `200` reading the wrong tenant or mutating roles is a severe defect even without a server crash.

**"Every 400/422 is a PASS."** No. Side effects can occur prior to rejection; verify with DB spies and state checks.

**"A byte cap replaces a depth cap."** No. Deep JSON can trigger recursion within small byte sizes, while shallow wide JSON can exhaust memory/CPU.

**"A depth cap replaces a total node cap."** No. A single wide array level can hold millions of items.

**"Deeper nesting always finds more bugs."** Not necessarily. Extreme depth mostly stresses the parser without exercising query/authorization logic; mix in many near-valid shapes.

**"Random bytes are always better than schema-based generators."** No. Random bytes usually stop at the parser; schema-aware fuzzing reaches deeper layers.

**"Duplicate JSON keys don't matter."** No. Differing first/last-wins behavior across layers can create validation/execution mismatches.

**"You can easily reject duplicates after `json.loads`."** Once converted to a map, duplicates may be lost; parser-level hooks/policies are needed.

**"Serializing and re-parsing preserves every test case."** No. Duplicate keys, numeric precision, escape forms, and formatting details can change.

**"JSON Schema `additionalProperties: false` at the root protects every child."** No. Enforce policies at **every nested object level** or via proper schema composition.

**"A schema rejecting unknown keys replaces authorization."** No. Properly typed IDs/tenants can still belong to someone else.

**"A `role` field inside the body can establish the authenticated actor."** No. Actor identity/roles must come from trusted authentication/authorization contexts.

**"If NoSQL filters are objects, just blacklist a few operators."** No. Better defense builds queries on the server from typed fields/allowlisted operators.

**"JavaScript `JSON.parse` inherently causes prototype pollution."** Not generally true. Risk depends on how post-parse objects are merged/traversed/assigned; inspect the actual sink.

**"`Object.assign` and all deep merges behave identically."** No. Behavior depends on key handling, prototypes, and libraries; fuzz the actual operation in use.

**"A valid JSON Patch `op` means the user is allowed to edit that path."** No. JSON Pointers/operations and target resources must pass authorization, including parent-object replacements.

**"If the last step of a patch fails, earlier steps surely roll back."** Not by default. Atomicity depends on API/transaction design; test side effects.

**"`NaN` and `Infinity` are standard JSON."** No. They are outside standard JSON number grammar; some parsers accept them as extensions.

**"Large integers mean the same thing in every runtime."** No. JS numbers/DB types/other parsers have varying precision and ranges.

**"Booleans can be treated as integer page sizes."** Not if the contract expects integers; Python's `bool` subclasses `int`, requiring strict type checks.

**"Stripping unknown fields at the validator is safe even if the raw body is still used."** No. Mappers/business handlers can fall back to the raw object, bypassing the sanitized DTO.

**"Saving only the random seed is enough for reproduction."** No. Generator/schema/library versions, case indexes, exact raw bytes, and target configs matter too.

**"Minimizing with a JSON serializer is always safe."** Not for duplicate keys, exact escape representations, or parser differentials.

**"Any parser difference is a confirmed exploit."** No. You must prove the discrepancy impacts authorization, query shape, or side effects.

**"Property tests catch every XSS/SSRF/prompt injection."** No. They cover only the strategies, oracles, runtimes, and sinks modeled.

**"Increasing fuzz cases indefinitely is better."** No. It can exhaust CI/DB and hamper triage; use budgets, prioritization, and health checks.

**"Production JSON endpoints can be fuzzed because it's just testing."** No. Live data, transactions, emails, jobs, and network side effects can be disrupted.

**"No crash in 1,000 cases proves safety."** No. Coverage/oracles may have gaps; conclusions must state exactly which invariants were tested.

**"Having the fuzzer dump full request bodies/stacks makes debugging easier and is always allowed."** No. Dumps can contain PII/secrets, cause log XSS, or breach retention policies; use minimal artifacts/synthetic data.

## 38. Pre-merge and operational checklist

1. **Ownership:** Authorized to test the target and using only permitted environments?
2. **Target isolation:** Disposable DB, test accounts, non-production credentials?
3. **Network:** Harness never uses arbitrary URLs from JSON as targets?
4. **Contract:** Root shape, nested fields, types, enums, and ranges explicitly documented?
5. **Parser:** Media type/charset and strict JSON grammar verified?
6. **Duplicate keys:** Ingress rejection policy active for security-sensitive endpoints?
7. **Representation:** Tests clear on whether comparing raw bytes or decoded objects?
8. **Unicode:** Surrogates, escapes, and normalization aligned with contract?
9. **Numbers:** Precision, integer strictness, negatives/zero/exponents verified?
10. **Missing/null:** Default branches never trigger unlimited queries?
11. **Schema:** `additionalProperties` and unknown-key policy enforced on every object?
12. **Arrays:** Item types, max length, mixed types, and nested depth bounded?
13. **Keys:** Casing, aliases, reserved keys, and key lengths fuzzed?
14. **Auth:** Role/tenant/owner sourced from trusted actor context?
15. **Object authz:** Valid-typed IDs from other tenants still blocked?
16. **NoSQL:** Raw JSON objects never passed as database operator ASTs?
17. **SQL:** Values bound; identifiers/sort directions from allowlists?
18. **Object mapping:** Arbitrary data never deep-merged into privileged configs?
19. **Patch:** JSON Pointer/op/target paths have canonical authorization?
20. **Atomicity:** Multi-op patches and writes enforce rollback/idempotency?
21. **SSR/HTML:** Nested strings flow into safe text/sanitized HTML sinks?
22. **Template:** User data never compiled as privileged template source?
23. **URL/SSRF:** Dedicated network target validation and egress policies?
24. **Other interpreters:** JSONPath/LDAP/OS/prompts tested in context?
25. **Generator:** Bounded depth, breadth, nodes, key/value lengths, bytes?
26. **Case budget:** Case count/run, time/memory/concurrency caps enforced?
27. **Target budgets:** DB/query/transaction deadlines and cancellation?
28. **Syntax corpus:** Invalid grammar/duplicates/non-standard literals tested?
29. **Valid corpus:** Positive baselines not wrongly rejected?
30. **Near-valid corpus:** Each nested field has type/boundary mutations?
31. **Differential:** Parser/mapper versions and configs recorded for comparison?
32. **Metamorphic:** Key order/missing/default invariants properly defined?
33. **Oracle:** Checks semantics/side effects, not just status codes?
34. **DB spy:** Out-of-contract requests emit zero queries/writes?
35. **Post-failure:** Zero session/prototype pollution across test cases?
36. **Error mapping:** No leaked SQL, stacks, template paths, or raw secrets?
37. **Logging:** Structured reason codes, no raw payloads by default?
38. **Minimization:** Shrinker preserves failure class and exact raw representation?
39. **Regression corpus:** Seeds, case IDs, generator/schema/runtime versions saved?
40. **CI profiles:** Fast PR, bounded integration, and long campaigns separated?
41. **Health:** Stops when DB/test environment becomes unhealthy rather than retrying forever?
42. **Data reset:** Fixtures reset/rolled back on failure and teardown?
43. **Metrics:** Coverage measured by trust boundaries/oracles, not raw counts?
44. **Privacy:** Synthetic data, RBAC, and retention on failure artifacts?
45. **Release:** Fixes covered by tests on updated parsers/schemas/consumers?
46. **Governance:** Clear owner for budgets, schema updates, and case severity?
47. **Defense in depth:** Fuzzing complements, never replaces, parameterization and authz?

## 39. Self-assessment questions

**Question 1.** How does nested JSON fuzzing differ from sending random JSON bytes?

**Answer:** It systematically mutates grammar/shape/schema and checks security invariants across parsers, mappers, and query/DOM sinks; random bytes alone are typically stopped very early by the parser.

**Question 2.** Does syntactically valid JSON prevent NoSQL injection?

**Answer:** No. If nested objects pass straight as query filters, keys/operators can be interpreted as query grammar. Typed allowlists and server-owned operators are required.

**Question 3.** Why must duplicate keys be checked at the parser?

**Answer:** Once a parser converts a raw document into a map, duplicate member names can disappear; two layers with differing behaviors can validate and execute on different meanings.

**Question 4.** Why is `additionalProperties: false` at the root alone insufficient?

**Answer:** Unknown keys can live inside nested objects. Apply schema/DTO policies at all relevant nodes and never fall back to raw bodies after validators strip fields.

**Question 5.** Why check HTTP status alongside DB state?

**Answer:** A 4xx response can still follow write/queue/network side effects. Oracles must verify zero unauthorized actions, not just response codes.

**Question 6.** How should a mutation `{"status":{"$ne":"closed"}}` be handled if `status` is an enum string?

**Answer:** Reject at schema/type validation before reaching the DB. Never convert nested objects into NoSQL operators when the endpoint grants no operator-selection authority.

**Question 7.** Why does `JSON.parse` not automatically imply prototype pollution?

**Answer:** Parsing builds a data structure; pollution typically occurs when a consumer merges/assigns/traverses special keys onto objects/prototypes. Fuzz the actual merge path.

**Question 8.** Does a depth cap protect against very wide JSON?

**Answer:** No. Shallow arrays/objects can still contain huge node/byte counts. Enforce depth, width, total nodes, raw bytes, and time/memory budgets.

**Question 9.** Is a parser discrepancy between gateway and backend always a vulnerability?

**Answer:** Not necessarily. It becomes a security defect when the difference crosses a trust boundary—e.g., an authorization layer sees one value while the backend executes another; actual impact must be demonstrated.

**Question 10.** Why is strict numeric schema validation important for `page.size`?

**Answer:** Booleans, decimals, strings, huge exponents, or 0 can coerce into out-of-policy values, yielding wrong results or unbounded query/resource limits.

**Question 11.** Why does JSON Patch need dedicated authorization?

**Answer:** `op` and `path` form a mutation control language. A syntactically valid patch can still target `role`, `tenantId`, or parent objects containing privileged fields.

**Question 12.** Why avoid re-serializing duplicate-JSON testcases before saving?

**Answer:** Map serializers usually keep only one value per key; duplicate raw member names disappear, erasing the cause of the parser differential.

**Question 13.** Can property-based testing replace real DB integration tests?

**Answer:** No. Unit/property tests verify schemas/oracles in service logic; real DB adapter integration tests, transactions, authorization, and runtime checks remain necessary to prove side effects/query ASTs.

**Question 14.** Why is "no 500s" insufficient to declare fuzzing passed?

**Answer:** A server can return 200 with broken authorization or reject all valid inputs without crashing. Positive tests and security invariants are required.

**Question 15.** What belongs in a bug reproduction?

**Answer:** Minimal testcase/raw bytes in the right representation, expected/observed security property, seed/index, parser/schema/runtime versions, target commit, fixture state, and minimized side-effect evidence.

**Question 16.** What should be done when a case overloads the DB in the lab?

**Answer:** Stop/contain the workload, inspect limits/cancellation, gather needed metadata, and minimize the testcase in a disposable environment. Never keep retrying it against a shared DB or production.

## 40. Key takeaways

**Nested JSON fuzzing** is structured testing of nested JSON documents to uncover discrepancies across **JSON parser → schema/DTO → authorization → query/object mapping → interpreter/output sink**. It exposes nested NoSQL operators, privileged field injection, prototype pollution via object merges, JSON Patch path abuse, parser differentials, coercion, and resource-limit gaps—even when inputs parse cleanly.

**Sustainable workflow:** define data contracts and actor trust boundaries → build valid/out-of-contract corpora with depth/width/byte budgets → apply deterministic mutations and property-based generators → run against isolated targets → measure **status, query ASTs, side effects, authz, memory/time, and logging** via test oracles → minimize inputs and save reproductions in exact representations → fix root causes via strict parsing/DTOs, typed query builders, parameterization, and authorization → add boundary-focused regression tests/CI coverage.

This lesson applies the core principle of **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **untrusted data must never become query syntax, executable code, commands, or authority sources for the system**. Fuzzing delivers its highest value when it **proves those invariants hold** across diverse JSON shapes, rather than merely counting sent payloads or crash-free runs.

# Grammar-based fuzzing: generating grammar-driven data for injection prevention testing

When testing a parser, a search-filter API, or a query-building service, sending completely random strings typically hits only "invalid syntax" branches. Meanwhile, many serious security bugs appear only when inputs are **nearly syntactically valid**, deeply nested, use rare operator combinations, or traverse multiple parser and canonicalization layers. **Grammar-based fuzzing** fills this gap by describing the valid shape of data and then automatically generating or mutating structures according to that grammar.

This lesson belongs to the **Fuzzing** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The focus is using grammar-based fuzzing to verify that untrusted data is not turned into **SQL/NoSQL query syntax, OS commands, LDAP/XPath expressions, template code, HTML/JavaScript, or prompt instructions** outside policy. Fuzzers must run in authorized environments, use harmless fixtures, and measure **application behavior**, not merely count rejected inputs.

A guiding design principle throughout this lesson: **the fuzzer may generate command-like syntax, but the system under test must preserve the boundary between permitted structure and untrusted data**. Fuzzing does not replace validation, parameterization, output encoding, authorization, sandboxing, and least privilege.

> **Important distinction:** Grammar-based fuzzing does not only generate valid strings. It can also generate **near-valid inputs** (violating just one rule), **invalid-by-design inputs**, mutated ASTs, and cases interpreted differently by multiple parsers. Its strength lies in choosing grammars, constraints, and test oracles aligned with trust boundaries.

The examples use synthetic data, dummy tables/tenants, and the domain **example.invalid**; there is no requirement to attack third-party systems or send payloads into production environments.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain grammar-based fuzzing and how it differs from byte-level fuzzing, mutational fuzzing, and property-based testing.
- Distinguish lexical grammar, syntactic grammar, semantic constraints, and authorization policy.
- Read and write production rules in EBNF or a simplified BNF form.
- Generate valid structures within defined depth, length, and quota limits.
- Create near-valid inputs, intentionally malformed syntax, and differently canonicalized strings.
- Use **AST-first generation** to build structures and serialize them into text/JSON.
- Keep data fields separated from operators, identifiers, and executable source.
- Define test oracles for SQL parameterization, NoSQL typed filters, template/data boundaries, output encoding, and resource constraints.
- Design test harnesses running with mock dependencies, test data, and isolated network/filesystem.
- Use coverage-guided feedback, corpus seeding, shrinking, and deterministic replay.
- Apply differential, metamorphic, and round-trip testing when multiple parsers/serializers exist.
- Bound recursion, time, case size, attempt counts, concurrency, and system impact.
- Build a test matrix, triage/crash minimization workflow, and CI regressions.
- Recognize false positives, insufficient test oracles, instrumentation blind spots, and risks when fuzzing sensitive data.

## 2. Why is grammar-based fuzzing useful for injection prevention?

### 2.1. Random bytes are usually rejected before reaching meaningful branches

Consider an endpoint accepting a filter syntax:

~~~text
status == "active" AND quantity >= 2
~~~

If tests generate only random bytes, most are rejected immediately at the tokenizer or parser. Structures such as valid comparisons, nested AND operators, parenthesized groups, or escaped strings rarely appear.

A grammar-based generator can produce:

~~~text
status == "active"
quantity >= 2
(status == "active" AND quantity >= 2)
(status == "active" OR (quantity >= 2 AND status == "paused"))
~~~

These cases go deep into parsing, validation, and query-building. You can then **mutate part of the structure** to see whether the application accidentally interprets data as syntax or bypasses restrictions.

### 2.2. Grammars help cover rare structural shapes

A fuzzer can proactively increase generation rates for:

- Deeply nested structures near the depth limit.
- Empty lists/empty strings/optional expressions.
- Multiple AND/OR branches.
- Balanced parentheses and cases missing one parenthesis.
- Quoted strings containing quotes or backslashes as data.
- Unicode characters, normalization, mixed encodings.
- Mismatched field types, out-of-range numbers.
- JSON with objects/arrays/null and nested filters.
- Payloads traversing multiple URL/JSON/HTML encoding layers.
- Tokens/ASTs that are syntactically valid yet **disallowed by authorization policy**.

Random fuzzing without a structural model struggles to generate such combinations consistently.

### 2.3. Syntactically valid does not mean security-valid

Separate four questions:

1. **Lexically valid?** Do tokens have valid form?
2. **Syntactically valid?** Do tokens form a tree under the grammar?
3. **Semantically valid?** Are data types, fields, ranges, and references valid?
4. **Authorized?** Does the caller have permission for that operation/resource?

An expression may **parse successfully** yet reference a secret field, consume excessive resources, or access another tenant. Testing only that "the parser didn't crash" is therefore insufficient.

### 2.4. Trust boundaries matter more than individual character strings

~~~mermaid
flowchart TD
  A["Grammar-based input generator"] --> B["Serialization: text / JSON / URL"]
  B --> C["Parser / schema validator"]
  C --> D["Semantic + authz checks"]
  D --> E["Typed AST / query plan"]
  E --> F["Parameterized query / safe renderer"]
  F --> G["Isolated dependency / test sink"]
  H["Fuzz feedback: status, coverage, effect"] --> I["Corpus + mutation + shrinking"]
  G --> H
  C --> H
  D --> H
  I --> A
  J["Unexpected interpretation / unauthorized effect"] --> H
~~~

The fuzzer's goal is to **detect where the data-syntax boundary is confused**, not to assume a "dangerous-looking" string is itself a vulnerability.

## 3. Concepts and definitions

| Concept | Explanation | Role in fuzzing |
| --- | --- | --- |
| **Grammar** | Set of rules describing input structure | Generates syntax-conforming cases |
| **Terminal** | Leaf token/character, e.g., AND, parentheses | Places concrete test tokens |
| **Nonterminal** | Symbol expandable via productions | Controls structure |
| **Production rule** | Rule for replacing a nonterminal | Generates intentional shapes |
| **Start symbol** | Root symbol to generate an input | Ensures domain-conformant inputs |
| **EBNF/BNF** | Formal notation for grammars | Describes parser contracts |
| **AST** | Abstract Syntax Tree | Structured generation and mutation |
| **Tokenization** | Turning text into tokens | Tests quote/escape/whitespace handling |
| **Parsing** | Turning tokens into an AST | Tests precedence/nesting |
| **Semantic validation** | Checking types, ranges, variables, fields | Prevents out-of-policy AST usage |
| **Authorization** | Verifying principal/permissions | Prevents cross-tenant/field access |
| **Seed corpus** | Initial high-value cases | Guides generation/mutation |
| **Coverage feedback** | Executed branches/paths/states | Discovers new cases |
| **Oracle** | Condition determining test pass/fail | Avoids string-based conclusions |
| **Shrinking** | Minimizing a failing input | Triage and regression |
| **Differential fuzzing** | Comparing two implementations/parsers | Uncovers semantic disagreements |
| **Metamorphic testing** | Changing input while expecting a preserved output relation | Verifies properties without exact expected outputs |
| **Budget** | Time/depth/size/attempt caps | Prevents unintended test-induced DoS |

### 3.1. Generation-based vs mutation-based

**Generation-based:** starts from a grammar and builds fresh inputs, e.g., an AND tree with two subexpressions.

**Mutation-based:** starts from existing corpus inputs and swaps operators, drops quotes, adds groups, changes literal types, or swaps subtrees.

An effective campaign typically uses both: the grammar ensures many cases go deep into the application; mutation creates boundary cases near valid syntax.

### 3.2. How do property-based testing and fuzzing relate?

A property-based test typically defines a generator and an invariant:

~~~text
For all valid filters F:
  parse(serialize(F)) == F
~~~

Grammar-based fuzzing can reuse the same generator while adding coverage guidance, runtime feedback, invalid grammar mutations, corpora, crash triage, and large-scale campaigns.

Do not debate labels rigidly: what matters is **systematic input generation, clear oracles, and reproducible failures**.

### 3.3. Valid fuzzing vs negative fuzzing

- **Valid:** Input conforms to grammar and semantic policy; system should process it accurately within limits.
- **Invalid syntax:** Missing delimiter, non-grammar token, wrong type; system should reject safely.
- **Valid syntax but invalid semantics:** E.g., field not in allowlist or out-of-range number.
- **Unauthorized:** Correct syntax/semantics but caller lacks permission.
- **Cross-context:** Valid value in JSON text but unsafe as a SQL identifier or HTML source.

These classes require distinct expected outcomes rather than mapping everything to "fuzzing succeeded".

## 4. Writing a grammar: a small filter DSL example

To illustrate, let us create a **bounded search DSL** for order records. This is a hypothetical model, not full SQL or a complete query language.

### 4.1. Token conventions and limits

Allowed:

- Field **status** with string values from an enum.
- Field **quantity** with bounded non-negative integers.
- Comparison operators **==**, **>=**, **<=** appropriate to each field.
- Logical operators **AND**, **OR**.
- Parentheses for grouping.
- Whitespace between tokens.

Disallowed:

- Arbitrary SQL fragments.
- Function calls.
- Database table/column names outside the allowlist.
- Assignments, file/path access, arbitrary helper invocations.
- Infinite nesting/unknown operators.
- Embedding raw SQL statements inside the DSL.

### 4.2. EBNF grammar

~~~ebnf
filter          = expression ;
expression      = term, { "OR", term } ;
term            = factor, { "AND", factor } ;
factor          = comparison | "(", expression, ")" ;
comparison      = status_match | quantity_match ;
status_match    = "status", "==", string_literal ;
quantity_match  = "quantity", numeric_operator, integer ;
numeric_operator = ">=" | "<=" | "==" ;
string_literal  = '"', { safe_char }, '"' ;
integer         = digit, { digit } ;
digit           = "0" | "1" | "2" | "3" | "4" |
                  "5" | "6" | "7" | "8" | "9" ;
safe_char       = letter | digit | "_" | "-" ;
letter          = "a" | ... | "z" | "A" | ... | "Z" ;
~~~

**Note:** This is an illustrative grammar and does not fully specify lexical whitespace, Unicode, and escaping for a production parser. A separate lexer spec can be added. When testing a real parser, the test grammar must accurately reflect the contract rather than treating a rough specification as the actual parser.

### 4.3. AST tree instead of arbitrary text concatenation

Example tree:

~~~json
{
  "kind": "and",
  "children": [
    {
      "kind": "comparison",
      "field": "status",
      "operator": "==",
      "value": "active"
    },
    {
      "kind": "comparison",
      "field": "quantity",
      "operator": ">=",
      "value": 2
    }
  ]
}
~~~

An AST helps:

- Separate operators/fields from values.
- Cap depth/node count.
- Validate fields/operators/values via a typed schema.
- Generate SQL through a **parameterized query builder**.
- Verify semantic equivalence after serialize/parse.
- Shrink subtrees upon failure.
- Attach authorization checks per field.

**However, an AST inside a JSON request is still untrusted data.** A client sending an AST directly has no authority to pick arbitrary fields or operators. The server validator must control structure and permissions.

### 4.4. Valid structure vs data policy

A filter:

~~~text
status == "active" AND quantity >= 2
~~~

may be grammar-valid. Yet if the user is not permitted to view tenant B's orders, regardless of how valid the query string is, the backend must still enforce tenant scope from the authenticated context.

A grammar can constrain syntax, but it does not automatically provide **authorization** or **row-level isolation**.

## 5. Designing the input space before running the fuzzer

### 5.1. Precisely define the unit under test

A test case can be:

- A DSL string.
- A JSON filter object.
- An HTTP request body with headers.
- A template source authorized for preview.
- A filename/URL component.
- An XML document processed by a parser.
- An ordered sequence of messages.
- A DB record read by a worker and passed to another interpreter.

Choose the unit that aligns with the **exact trust boundary** under test. Do not fuzz only an escape helper when bugs can arise along gateway decode → validator → parser → sink.

### 5.2. Dimensions of the input space

| Dimension | Values to test | Rationale |
| --- | --- | --- |
| **Depth** | 0, 1, near max, over max | Recursion/stack limits |
| **Branch count** | 1, 2, many within limit | Boolean precedence, combinatorial growth |
| **Literal length** | Empty, normal, near cap, over cap | Memory/parse limits |
| **Token type** | String/number/bool/null/object/array | Typed parser validation |
| **Unicode** | ASCII, NFC/NFD, non-BMP, combining | Normalization/policy consistency |
| **Whitespace** | Spaces, tabs, CR/LF when contract allows | Lexer ambiguity |
| **Escaping** | Quote/backslash/percent/entity literal | Double-decoding/double-encoding |
| **Field reference** | Allowed, unknown, restricted | Allowlist/authz checks |
| **Operator** | Allowed, mismatched, unexpected token | Syntax grammar enforcement |
| **Transport** | JSON, URL query, multipart where applicable | Serialization layers |
| **Provenance** | Bundled, trusted registry, user supplied | Template/source boundary |
| **Principal** | Viewer, editor, admin, wrong-tenant | Authorization invariants |
| **State** | First request, retry, stale cache, concurrent | Stateful vulnerabilities |

### 5.3. Combining valid and near-valid cases

For a grammar with parentheses:

~~~text
Valid:    (status == "active")
Near:     (status == "active"
Near:     status == "active")
Near:     status = "active"
Near:     status == "active" AND
Near:     quantity >= 2 AND )
~~~

Near-valid cases test lexer/parser errors, unexpected exceptions, error message leakage, or cases where a parser tries to "fix" input without a policy.

**The expectation is not for the parser to accept the widest set of inputs.** The expectation is that **invalid cases are rejected in a controlled manner**, without producing unintended queries or side effects.

### 5.4. Weighted sampling

If every production rule is chosen with equal probability, recursive branches can explode data size or leave the fuzzer stuck on short strings. Make sure to:

- Limit **max_depth**.
- Limit **max_nodes**.
- Limit **max_bytes**.
- Increase terminal selection probability near the depth cap.
- Use weights to prioritize rare rules.
- Allow the seed corpus to steer distribution.
- Track coverage and valid/invalid ratios.
- Record the random seed for replay.

A generator without recursion bounds can become a DoS source **against the test harness itself**.

## 6. Choosing oracles to detect injection bugs, not just parser crashes

### 6.1. Syntax oracle

- Grammar-valid inputs parse into an AST or return contract-defined errors.
- Invalid inputs are rejected with typed errors.
- No uncaught exceptions, unnecessary 500s, or public stack traces.
- No parser hangs or memory runaways.

### 6.2. Data/code separation oracle

If an endpoint accepts a **data value**, that value must not turn into new query structure. For instance, if a user enters text containing quotes, semicolons, or parentheses, the query builder must retain a **constant query shape** and bind the text as a parameter.

An oracle stronger than "response has no error":

~~~text
query structure fixed by application
operator/identifier selected from allowlist
user values bound as parameters
no raw user value becomes query fragment
no unexpected statement or side effect
~~~

### 6.3. Authorization oracle

- Caller A cannot read/modify tenant B's resources.
- Restricted fields are disallowed even if grammar-valid.
- Resource IDs do not confer authority by themselves.
- Rejected requests produce no DB mutations, cache entries, or exports.
- Queries and generated ASTs always retain tenant filter/owner constraints.
- Internal logs do not expose B's data to caller A.

### 6.4. Output-sink oracle

A string containing HTML-like syntax may be accepted as **data**. When rendered:

- Plain text → `textContent`/framework interpolation.
- HTML source → context-appropriate output encoding.
- Rich HTML → sanitizer policy when markup is genuinely permitted.
- JSON → JSON serializer.
- CSV → cell-specific spreadsheet policy.
- URL → URL component construction + scheme/host policy.

A test asserting only "no exception" will miss stored XSS, second-order injection, or data corruption.

### 6.5. Resource oracle

- Parse/render time stays within budget.
- No unbounded recursion/regex catastrophe.
- Output bytes stay within quota.
- Memory/CPU do not grow unboundedly.
- Workers do not hold locks indefinitely.
- Rejected requests do not balloon queues.
- Rate limits and per-tenant fairness hold.

### 6.6. Differential and metamorphic oracles

**Differential:** the same semantic input across two implementations (e.g., parser v1/v2, gateway/backend) must agree on meaning or reject.

**Metamorphic:** changing one part of the representation should leave business behavior unchanged. For instance, with a valid filter, adding grammar-permitted whitespace must not alter the result set.

**Caution:** do not assume all normalized/encoded strings are equivalent; frameworks, Unicode, and URL parsers have differing rules. Base assertions on explicit contracts.

## 7. AST-first generation then serialization: pure standard-library Python pattern

A clean way to produce valid cases is to **generate an AST from a defined structure**, then serialize it to the DSL. This controls depth and avoids arbitrary string assembly when creating complex shapes.

### 7.1. A reproducible generator

~~~python
from __future__ import annotations
from dataclasses import dataclass
from random import Random
from typing import Union

@dataclass(frozen=True)
class Compare:
    field: str
    operator: str
    value: str | int

@dataclass(frozen=True)
class Binary:
    operator: str
    left: "Expression"
    right: "Expression"

Expression = Union[Compare, Binary]

STATUSES = ("active", "paused", "archived")
NUMERIC_OPERATORS = ("==", ">=", "<=")
LOGICAL_OPERATORS = ("AND", "OR")

def generate_leaf(rng: Random) -> Compare:
    if rng.randrange(2) == 0:
        return Compare(
            field="status",
            operator="==",
            value=rng.choice(STATUSES),
        )
    return Compare(
        field="quantity",
        operator=rng.choice(NUMERIC_OPERATORS),
        value=rng.randint(0, 1000),
    )

def generate_expr(
    rng: Random,
    remaining_depth: int,
) -> Expression:
    if remaining_depth <= 0 or rng.randrange(4) == 0:
        return generate_leaf(rng)

    return Binary(
        operator=rng.choice(LOGICAL_OPERATORS),
        left=generate_expr(rng, remaining_depth - 1),
        right=generate_expr(rng, remaining_depth - 1),
    )

def serialize_expr(node: Expression) -> str:
    if isinstance(node, Compare):
        if node.field == "status":
            return 'status == "' + str(node.value) + '"'
        return "quantity " + node.operator + " " + str(node.value)

    return (
        "(" + serialize_expr(node.left) +
        " " + node.operator + " " +
        serialize_expr(node.right) + ")"
    )

def sample_cases(seed: int, count: int = 100):
    rng = Random(seed)
    for _ in range(count):
        ast = generate_expr(rng, remaining_depth=3)
        source = serialize_expr(ast)
        yield ast, source

if __name__ == "__main__":
    for ast, source in sample_cases(seed=13579, count=5):
        assert len(source.encode("utf-8")) < 1024
        print(source)
~~~

**This is a test generator**, not an endpoint receiving ASTs from users. The validity of its output comes from **allowlisted values inside the generator**. In real applications, the parser and backend must still re-validate the AST; never treat client-sent objects as trusted merely because they match the shape.

### 7.2. Why is bounding depth important?

For a binary tree of depth d, the worst case has roughly \(2^d\) leaves, even with a tiny grammar. Without limits, generation, parsing, and evaluation time can grow rapidly.

The sample uses **remaining_depth=3**, keeping terminal counts relatively small. Real systems should add **max_nodes**, **max_bytes**, **max_render_time**, and per-worker quotas.

### 7.3. Seeds aid reproducibility

A fixed seed reproduces the same pseudo-random sequence when **the code generator, environment, and PRNG remain unchanged**. Bug reports should record:

~~~json
{
  "testId": "grammar-filter-fuzz",
  "seed": 13579,
  "caseIndex": 42,
  "grammarVersion": "filter-v1",
  "generatorVersion": "gen-v3",
  "targetVersion": "api-build-example",
  "inputClassification": "valid-ast"
}
~~~

A seed **is insufficient** if the generator, dependency versions, or corpus order changes. Store the **minimal reproducer** (redacted) alongside version metadata.

### 7.4. AST properties as an oracle source

If the application provides **parse_filter** returning an AST of the same shape:

~~~python
def check_round_trip(serialize_expr, parse_filter, ast):
    source = serialize_expr(ast)
    parsed = parse_filter(source)
    assert parsed == ast
~~~

In practice, parsers may normalize the tree, e.g., dropping redundant parentheses or flattening ANDs. In that case, do not compare ASTs by exact node equality; compare **canonical ASTs** or the semantics of both over a set of test records.

Do not mistake a harmless formatting difference for an injection vulnerability.

## 8. Compiling an AST to prepared SQL: verifying data boundaries

Grammar-based fuzzing for a DSL must prove that the parser does not become uncontrolled SQL string concatenation. **The example below is a compiler from a validated AST** and does not execute SQL.

### 8.1. Mapping fields/operators via an allowlist

~~~python
ALLOWED_FIELDS = {
    "status": "status",
    "quantity": "quantity",
}

ALLOWED_LOGICAL = {"AND", "OR"}
ALLOWED_QUANTITY_OPERATORS = {"==", ">=", "<="}

def compile_filter_sql(ast, authorized_tenant_id: str):
    # trusted tenant context supplied by authentication+authz;
    # do not copy self-declared tenant_id from filter JSON.
    params: list[object] = [authorized_tenant_id]

    def visit(node):
        if isinstance(node, Compare):
            if node.field not in ALLOWED_FIELDS:
                raise ValueError("Unsupported field")

            if node.field == "status":
                if (
                    node.operator != "=="
                    or type(node.value) is not str
                    or node.value not in STATUSES
                ):
                    raise ValueError("Invalid status comparison")
                sql_op = "="
            else:
                if (
                    node.operator not in
                    ALLOWED_QUANTITY_OPERATORS
                    or type(node.value) is not int
                    or not (0 <= node.value <= 1000)
                ):
                    raise ValueError("Invalid quantity comparison")
                sql_op = {
                    "==": "=",
                    ">=": ">=",
                    "<=": "<=",
                }[node.operator]

            params.append(node.value)
            placeholder = "$" + str(len(params))
            column = ALLOWED_FIELDS[node.field]
            return column + " " + sql_op + " " + placeholder

        if isinstance(node, Binary):
            if node.operator not in ALLOWED_LOGICAL:
                raise ValueError("Invalid logical operator")

            return (
                "(" + visit(node.left) + " " +
                node.operator + " " +
                visit(node.right) + ")"
            )

        raise ValueError("Unknown AST node type")

    where_sql = visit(ast)
    query = (
        "SELECT order_id, status, quantity "
        "FROM orders "
        "WHERE tenant_id = $1 AND (" + where_sql + ")"
    )
    return query, params
~~~

The example uses PostgreSQL-style placeholders (**$1, $2, ...**); other drivers/ORMs use different conventions. Pass **query and params separately** to the driver; never substitute placeholders with strings manually.

### 8.2. Why can't columns/operators be bound as values?

Prepared statements generally bind **values**, not SQL identifiers or query-structuring operators. Therefore, fields and operators pass through an allowlist, values go into params, tenant ID comes from trusted context, and unknown AST nodes are rejected.

### 8.3. Properties to verify

~~~python
def assert_compiled_query_is_parameterized(ast):
    query, params = compile_filter_sql(
        ast,
        authorized_tenant_id="tenant-A-test",
    )

    assert query.startswith(
        "SELECT order_id, status, quantity "
    )
    assert "WHERE tenant_id = $1" in query
    assert len(params) >= 2
    assert params[0] == "tenant-A-test"
~~~

This is a useful property yet **insufficient** to prove safety; you must observe real DB calls using bound params, verify tenant scope, and confirm no unexpected statements or side effects.

### 8.4. Query shape must not depend on raw values

~~~text
For any AST shape S and legal values v1, v2:
  compile(S with v1).sql == compile(S with v2).sql
  bind params differ when v1 != v2
~~~

SQL structure may vary with AST shape (AND/OR, comparison count) but must never change due to text inside a parameter.

### 8.5. Text search parameters need dedicated policies

An endpoint accepting a **searchTerm** can check length and bind it to SQL as data. If using LIKE for literal text search, handle the two wildcards **%** and **_** according to dialect. Escaping LIKE patterns **does not replace** prepared binding.

~~~python
def add_text_search(sql: str, params: list, search_term: str):
    if len(search_term) > 128:
        raise ValueError("Search term too long")

    escaped = (
        search_term.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
    params = params + ["%" + escaped + "%"]
    slot = "$" + str(len(params))
    sql += (
        " AND display_name ILIKE " +
        slot + " ESCAPE '\\'"
    )
    return sql, params
~~~

Verify **ESCAPE** syntax and placeholder conventions for the actual database driver. Do not use a query compiler as an excuse to inject raw text directly into SQL source.

### 8.6. Do not treat a fuzzer as an authorization framework

Even if every AST passes safely through the compiler, `tenant_id = $1` is still wrong if `$1` comes from the client. In integration tests, seed tenants A/B, create an authorized context for A, and assert zero rows or side effects for B.

## 9. Grammar mutations: near-valid and invalid cases

### 9.1. Useful mutation operators

| Operator | From valid case | Variant | What to observe |
| --- | --- | --- | --- |
| **Drop token** | Has closing paren | Missing closing paren | Parser rejects, no crash |
| **Duplicate token** | Single AND | AND AND | Does not silently drop token |
| **Swap token** | AND | OR or unknown token | Precedence/allowlist |
| **Replace literal type** | quantity >= 2 | quantity >= "two" | Typed validation |
| **Increase depth** | (A AND B) | ((((A AND B)))) | Depth budget |
| **Move subtree** | (A OR (B AND C)) | ((A OR B) AND C) | Controlled semantic shift |
| **Change field** | status == ... | restrictedField == ... | Field authorization |
| **Change operator** | quantity >= 2 | quantity ? 2 | Invalid grammar reject |
| **Change quoting** | "active" | Missing closing quote | Lexer error handling |
| **Whitespace changes** | A AND B | Spaces/tabs/newlines | Contract-defined handling |
| **Encoding mutation** | Literal percent | Percent-encoded representation | Parser-layer consistency |
| **Unicode mutation** | ASCII value | NFC/NFD or combining | Canonicalization policy |
| **Truncate** | JSON/DSL | Drop tail | Safe parser error |
| **Extend** | JSON/DSL | Add elements/nodes | Complexity quota |

### 9.2. Mutations preserving valid grammar

~~~text
(status == "active" AND quantity >= 2)
  -> (status == "paused" AND quantity >= 2)
  -> (status == "paused" OR quantity >= 2)
  -> ((status == "paused") OR (quantity >= 2))
~~~

This class of mutations reaches the query builder and boolean logic. It does not replace invalid cases because parser error paths also need testing.

### 9.3. Controlled grammar-breaking mutations

~~~text
Valid:     (quantity >= 2 AND status == "active")
Invalid:   (quantity >= AND status == "active")
Invalid:   quantity >= 2 AND status === "active"
Invalid:   (quantity >= 2 AND status == "active"
~~~

Expected: the parser rejects with a bounded public error, without returning stack traces, raw SQL, source paths, or turning the request into another query.

### 9.4. Error recovery is a security boundary

Some parsers built for IDEs/editors attempt automatic error repair. For query APIs, silent recovery can cause discrepancies:

~~~text
Input:
    status == "active" AND

Parser recovery:
    drops AND and uses status == "active"
~~~

If a server permits recovery, the behavior must be documented in the contract and must not weaken validation/authorization. Sensitive APIs generally prefer to **reject malformed expressions**.

### 9.5. Mutations at AST and byte levels

AST mutations can swap children, operators, typed fields, increase depth, or insert unknown nodes to test validation. Byte-level mutations can alter UTF-8, percent/HTML entities, whitespace, and JSON serialization after the AST is serialized.

~~~text
Typed AST
 -> DSL/JSON serialization
 -> UTF-8/URL encoding
 -> gateway/router decoder
 -> application parser
 -> policy + sink
~~~

Do not assume every encoded representation is equivalent. Define expected outcomes per protocol contract.

### 9.6. Safety while fuzzing

Prefer synthetic tokens, test-only IDs, temporary sandbox file paths, and call-counting callbacks. Deep recursion or huge queries can DoS the harness itself; run only inside bounded isolated environments.

## 10. Property-based grammars with Hypothesis and shrinking

Property-based frameworks can generate recursive structures and shrink counterexamples. The following snippet is an **integration test skeleton**: you must supply the application's real parser/canonicalizer, as it is not a standalone runnable program.

### 10.1. Strategies for generating expressions

~~~python
from hypothesis import given, settings, strategies as st

# Reuse Compare, Binary, serialize_expr from section 7.
status_leaf = st.builds(
    Compare,
    field=st.just("status"),
    operator=st.just("=="),
    value=st.sampled_from(STATUSES),
)

quantity_leaf = st.builds(
    Compare,
    field=st.just("quantity"),
    operator=st.sampled_from(NUMERIC_OPERATORS),
    value=st.integers(min_value=0, max_value=1000),
)

valid_expr = st.recursive(
    st.one_of(status_leaf, quantity_leaf),
    lambda children: st.builds(
        Binary,
        operator=st.sampled_from(LOGICAL_OPERATORS),
        left=children,
        right=children,
    ),
    max_leaves=12,
)

@settings(max_examples=200, deadline=None)
@given(valid_expr)
def test_valid_filter_round_trip(ast):
    source = serialize_expr(ast)

    # Function from the application under test, not included in snippet.
    parsed = parse_filter(source)

    assert canonical_ast(parsed) == canonical_ast(ast)
~~~

Here **deadline=None** only prevents flakiness during integration calls; real CI must enforce total runtime, per-request/process timeouts, and memory/output caps. For fast pure parsers, keep the default deadline.

### 10.2. Shrinking to find the minimal counterexample

Suppose a large AST raises an exception:

~~~text
(((status == "active" OR quantity >= 2)
  AND (quantity <= 10 OR status == "paused"))
  AND (quantity >= 0 OR status == "archived"))
~~~

If the shrinker reduces it to:

~~~text
(status == "active" OR quantity >= 2)
~~~

and still reproduces **the same failure**, root-cause analysis becomes easier. Do not shrink by turning an authorization bug into a different syntax error: the oracle and bug classification must remain stable.

### 10.3. Differential tests after shrinking

A valid AST can be evaluated by:

- A reference interpreter over test records.
- Production parser + query builder + isolated test DB.
- Parser v1 and v2 after an upgrade.

If results differ, save the minimal AST/source and version. Reference implementations can also have bugs; verify semantics independently against query results and ACLs.

### 10.4. Stateful property-based testing

Many bugs live in sequences:

~~~text
create fixture record
 -> send valid filter
 -> update a record
 -> send same filter
 -> revoke role
 -> retry filter
 -> compare result and side effects
~~~

Use a state machine with distinct authenticated principals/tenants, cleanup between runs, and before/after assertions. Random independent requests miss many stateful issues.

### 10.5. Coverage, shrinking, and corpus

- Coverage guidance finds inputs triggering rare paths.
- Shrinking produces minimal reproducers.
- Corpus minimization keeps representative cases per coverage/state.
- Deduplication groups root causes, not just exception text.
- Regression cases are added after bugfixes.

A million near-identical inputs are rarely better than a few hundred diverse cases with clear oracles.

## 11. Grammar-based fuzzing by injection surface

### 11.1. SQL injection: fuzz the application's DSL

If an endpoint accepts a filter DSL, the generator models **constructs intentionally permitted by the API**, rather than opening up arbitrary SQL.

Invariants:

- Parser accepts only allowlisted fields/operators.
- Query builder produces parameterized queries/typed SQL ASTs.
- Values are bound parameters.
- Unknown identifiers do not become SQL columns.
- Sort/table names are server-mapped.
- Tenant ID comes from trusted context.
- Invalid syntax triggers no query execution.

Separately test **values containing punctuation** and **AST grammars** to catch apps that parse correctly yet concatenate search text into SQL fragments.

### 11.2. NoSQL: typed filter grammar

A JSON request might have the structure:

~~~json
{
  "field": "status",
  "operator": "eq",
  "value": "active"
}
~~~

Define grammars for **Comparison**, **AllOf(Filter[])**, and **AnyOf(Filter[])**; constrain fields/operators per type. Negative cases include unknown fields, operator objects, arrays instead of scalars, duplicate keys, out-of-range numbers, and excessive nesting.

Oracle: the server does **not** pass raw JSON objects directly as DB queries; only typed, validated structures are mapped into server-owned query objects. Tenant scope and query complexity are always enforced.

### 11.3. OS command injection: fuzz argument grammar

A conversion API receives:

~~~json
{
  "format": "pdf",
  "quality": "medium"
}
~~~

Generate enums, length limits, and logical file IDs; there is no need to generate real shell commands. Verify the process API uses a fixed executable and argument array rather than shell source concatenating raw user values; validation, file containment, least privilege, timeouts, and stderr limits must hold.

### 11.4. LDAP and XPath/XQuery

LDAP requires server-owned filter structures, context-appropriate value binding/escaping, attribute/base-DN allowlists, and wildcard/complexity caps. XPath/XQuery requires variable binding where supported, namespace/expression allowlists, and preventing raw user text from becoming query evaluator source. Oracles must check node counts and authorized scope, not just parser success.

### 11.5. Template injection: separating data from template source

An email service has a trusted template:

~~~text
Trusted source:
  "Hello {{ customer_name }}"

User value:
  "The syntax {{ customer_name }} is used in examples"
~~~

User values must be bound as text, never recompiled. If a product lets tenant editors author templates, fuzz allowed subsets of tags/helpers/partials, sandbox/capability allowlists, tenant scope, render depth/time/output, and publisher permissions.

The presence of braces in user text does not prove SSTI; the oracle is **whether the engine evaluates untrusted source, and with what capabilities**.

### 11.6. HTML/DOM/XSS: grammar of output contexts

Fuzz:

- Text nodes and quoted attribute values.
- URL components/schemes.
- JSON embedded in HTML script data.
- Rich HTML sanitizer allowlists.
- DOM `textContent` vs `innerHTML` paths.
- HTML entity/percent decoding boundaries.

Expected: text remains text, creating no unexpected DOM nodes/handlers. When rich HTML is permitted, the sanitizer must preserve only the allowed subset and must not be undermined by subsequent decode/transform steps.

### 11.7. Prompt injection: structured messages and tool boundaries

Prompt templates can contain variables/roles. Fuzz structured messages to verify retrieved/user content stays at a low trust tier and does not become system instructions due to faulty serialization; tool calls must undergo independent schema and authorization checks. Do not treat every text saying "ignore instructions" as an exploit; observe **decisions and side effects**.

This is a different threat model from SSTI, even though both belong to the injection-prevention module.

### 11.8. JSON, YAML, XML, deserialization

- **JSON:** nested arrays/objects, duplicate keys, null/absent, escapes, number types.
- **YAML:** anchors/aliases/tags under a safe-loader policy, alias expansion limits.
- **XML:** namespaces, elements/attributes, DTD/entity restrictions, depth/size.
- **Deserialization:** known-type allowlist, unknown hints, object graph limits.

A parser understanding the grammar is insufficient if downstream code uses parsed values as NoSQL operators, command arguments, or raw HTML. Fuzz **post-parse usage** as well.

## 12. Grammars from specifications vs implementations: choosing a source of truth

### 12.1. Three ways to build a grammar

| Approach | Strengths | Limitations |
| --- | --- | --- |
| **Hand-written EBNF** | Easy to review, actively checks policy | Can drift from implementation |
| **Extracted from parser grammar** | Valid cases closely match actual parser | Risks sharing parser bugs, lacks authz |
| **Generated from OpenAPI/JSON Schema/Protobuf** | Reuses types/ranges/required fields | Does not capture all cross-field/tenant constraints |

If the grammar is copied wholesale from the implementation, the fuzzer may **miss bugs present in both the spec and code**. Cross-check against business contracts and an independent reference model when needed.

### 12.2. Semantic constraints cannot be inferred from syntax alone

Example JSON filter:

~~~json
{
  "field": "quantity",
  "operator": "gte",
  "value": 2
}
~~~

JSON Schema can verify that **value** is an integer, yet cannot automatically know which role may use the filter, which tenant may be accessed, or which values exceed business ranges.

Tag each corpus case with labels:

~~~text
syntactic_valid: true
semantic_valid: true
authorized: false
expected_result: permission_denied
~~~

A request can be syntactically/semantically valid yet unauthorized. Labeling cases solely as "valid" or "invalid" loses critical context.

### 12.3. Grammar/schema versioning

When upgrading a parser from v1 to v2:

- Did production rules, tokenization, or whitespace change?
- Did field allowlists or operator sets expand?
- Are unknown keys still rejected?
- Did type coercion or Unicode normalization change?
- Did maximum nesting/depth or size/time caps change?
- Did publisher/tenant authorization change?
- Does the query builder still use parameterized values?
- Do backend dependencies interpret values differently?

Record `grammarVersion`, `schemaVersion`, `generatorVersion`, and `releaseVersion` in reproducers to distinguish regressions from intentional API changes.

### 12.4. Negative grammar is part of the specification

~~~text
Accepted:
  status == "active"
  (quantity >= 2 OR status == "paused")

Rejected:
  unknownField == "active"
  quantity >= "not-a-number"
  nesting above policy cap
  arbitrary database query fragment
~~~

Do not "improve the parser to accept more inputs" if doing so silently opens structures outside business policy.

## 13. Differential fuzzing and parser disagreement

### 13.1. Multiple parsers can interpret the same request differently

~~~mermaid
flowchart LR
  A["Raw HTTP target"] --> B["CDN / proxy parser"]
  B --> C["Framework router"]
  C --> D["Application DSL parser"]
  D --> E["Query builder / DB"]
  F["Security policy"] --> C
  F --> D
  C --> G["Cache key / authorization"]
  E --> H["Final resource / effect"]
~~~

If a gateway enforces an allowlist on raw paths while the backend decodes or normalizes further, the two components can disagree on resource identity. Grammar-based fuzzing uses encoding variants of **test-only identifiers** to verify behavior end-to-end.

### 13.2. Compare semantics, not raw strings

Two JSON objects with different key orders normally carry identical semantics when keys are unique, whereas **duplicate keys** can be handled very differently across parsers.

Oracles must determine:

- Are duplicate keys rejected or given official precedence?
- If the gateway and backend use different parsers, do they resolve the same final tenant/resource ID?
- Do authz and business logic inspect the same semantic value?
- At which layer is canonicalization allowed?
- Do cache/rate limiter/logs use the same resource identity?

Do not treat every disagreement as an exploit; however, disagreements altering permissions or resources can be severe security bugs.

### 13.3. Useful metamorphic relations

| Transformation | Expectation when contract allows |
| --- | --- |
| Add whitespace token separator | AST/evaluation unchanged |
| Wrap in redundant parentheses | Same semantics |
| Swap two legal literal values | SQL shape preserved, params differ |
| Reorder JSON keys without duplicates | Equivalent parsed object |
| Serialize then re-parse | Equivalent canonical AST |
| Unicode NFD→NFC | Equivalent only if contract specifies normalization |
| Percent-encode URL query value via URL API | Query parser restores semantic value |
| Retry with idempotency key | No duplicate side effects |
| Switch caller tenant A→B | Permissions and results re-scoped, no A cache reuse |

### 13.4. Parser disagreements beyond HTTP

- Browser HTML parser vs server sanitizer.
- XML libraries with differing DTD/entity settings.
- YAML loaders with differing alias/type/tag rules.
- Frontend regex validator vs backend parser.
- Template preview engine vs production renderer.
- SQL/NoSQL adapters vs typed validation.
- Unicode matching across DB/search indexes.
- URL validation parser vs redirect consumer.

Sometimes one parser is intentionally stricter than another. Tests must verify **policy consistency**, not require identical text output from every parser.

## 14. Isolated harnesses and observation layers

### 14.1. Do not run default fuzzing against production

Grammar-based fuzzing can generate high request volumes, complex expressions, and resource-intensive paths. Run with:

- Test tenants and test DBs, never customer records.
- Least-privilege credentials.
- Mock/fake external dependencies.
- Temporary filesystem sandboxes.
- Explicit network egress restrictions.
- Caps on requests/sec, concurrency, timeout, bytes, depth.
- Fixture resets and database transaction cleanup.
- Test ownership, stop conditions, and coordinated schedules.
- Dedicated monitoring for harness CPU/memory/disk.

Never assume a public endpoint is an authorized fuzzing target.

### 14.2. Harness feedback loop

~~~text
Grammar / AST generator
  -> serialization / transport wrapper
  -> target parser + application
  -> fake/intercepted sink
  -> oracle assertions
  -> coverage + structured result
  -> dedup + shrink + regression corpus
~~~

Each case records seed/index, `grammarVersion`, expected input class, target build, caller/tenant fixture, parser status, resource usage, side effects, and minimal reproducer on failure. Do not place raw secrets/PII in fuzz outputs.

### 14.3. JS harness simulating side effects

~~~javascript
// Pseudocode-level adapter: does not use real DB/process.
async function evaluateCase(testCase, target) {
  const observations = {
    queryCalls: [],
    processCalls: [],
    templateCalls: []
  };

  const fakeDependencies = {
    query(sql, params) {
      observations.queryCalls.push({
        queryShape: sql,
        paramCount: params.length
      });
      return [];
    },
    runProcess(executable, args) {
      observations.processCalls.push({
        executable, argCount: args.length
      });
      return { exitCode: 0 };
    },
    renderTemplate(templateRef) {
      observations.templateCalls.push(templateRef);
      return "test-output";
    }
  };

  const result = await target.handle(
    testCase.request, fakeDependencies
  );

  if (testCase.expected === "reject") {
    if (result.status < 400 || result.status >= 500) {
      throw new Error("Incorrect rejection behavior");
    }
    if (
      observations.processCalls.length !== 0 ||
      observations.templateCalls.length !== 0
    ) {
      throw new Error("Privileged action after rejection");
    }
  }

  return {
    status: result.status,
    requestCount: observations.queryCalls.length,
    seed: testCase.seed
  };
}
~~~

This is only a **harness sketch**; the target must actually use fake adapters. Not every rejected request must have **zero read queries**; for example, authz may look up a properly scoped metadata record. Oracles should distinguish **reads**, **mutations**, and **unauthorized side effects**, rather than blanket-counting queries.

### 14.4. Instrument sinks to build reliable oracles

**SQL:** Query structure, bound params, tenant predicate, statement count, rollback, and DB state.

**OS process:** Fixed executable, argument array, shell disabled, working directory, resource policy; do not run real commands in negative tests.

**Template:** Spy on compile/render/helper calls, verify source provenance and denied capabilities.

**HTML:** Browser DOM assertions confirming no unexpected nodes/handlers; sanitizer policy tested separately.

**Queue/storage:** No out-of-scope jobs/outputs created, tenant context unaltered, artifacts cleaned up.

### 14.5. Why is status insufficient?

HTTP 400 can still be returned **after** the DB was updated. HTTP 500 may be a parser reliability bug rather than injection. The fuzzer must measure actual **boundary behavior and effects**, not draw conclusions from response codes alone.

## 15. Corpus, seeds, shrinking, and deterministic replay

### 15.1. A seed corpus is more meaningful than pure random data

An initial corpus can include:

- Minimal valid expressions for every grammar production.
- Every allowed field, type, and operator.
- Optional fields in present/absent/null states per contract.
- Group depth 0/1/max, branch counts 1/2/max.
- Strings with quotes, backslashes, Unicode, and literal entity text.
- URL/JSON serialization edge cases.
- Unknown fields, mismatched types, invalid operators.
- Authorized and unauthorized principal/tenant fixtures.
- Stored-data-to-worker and parser-to-sink paths.
- Timeout/rollback/resource-budget fixtures.

There is no need to harvest raw production user data to build a useful corpus.

### 15.2. Test case metadata

~~~json
{
  "id": "filter-valid-042",
  "grammarVersion": "filter-v1",
  "generatorVersion": "gen-v3",
  "category": "valid-syntax",
  "expected": {
    "parse": "success",
    "authorization": "allowed",
    "sideEffects": "read-only"
  },
  "seed": 13579
}
~~~

The test suite can store payloads in test fixtures. If evidence originates from a real incident, scrub/mask PII and store it in a restricted evidence store with appropriate retention.

### 15.3. Shrinking while preserving the bug

For a cross-tenant leak, the minimal case must retain:

- Tenants A and B.
- Authenticated principal A.
- Resource B reference.
- Disallowed action.
- Parse/authorization steps causing the bug.
- Failing side-effect or output oracle.

If shrinking drops tenant B, the test no longer proves the original issue. Similarly, a parser crash shrunk into a different schema error may not share the same root cause.

### 15.4. Deduplicate by root cause

One thousand HTTP 500s may come from one bug, or many. Group by internal error category, parser state, grammar rule, build version, failure oracle, and side effects. Do not use raw exception messages (which may contain user input) as public metric labels.

### 15.5. Reproducers must be stable

A seed reproduces the same input only while the generator/PRNG/corpus order stays fixed. Store the **minimized serialized case**, grammar version, target build, test configuration, and environment metadata.

Common causes of flakiness: races, clock/timezone, remote dependencies, shared test DB fixtures, Unicode normalization, differing proxy routes, overly tight timeouts. Replay under identical conditions and record failure rates before triaging.

## 16. Coverage guidance: measuring across layers

| Coverage | What to measure |
| --- | --- |
| **Statement/branch** | Parser, validator, query builder branches |
| **Grammar production** | Generated EBNF rules |
| **AST nodes** | AND/OR, nested comparisons, optional branches |
| **Semantic policy** | Allowed/denied fields/types/ranges |
| **Authorization** | Roles and tenants A/B |
| **Parser layer** | Gateway/framework/DSL/backend |
| **State transition** | Create/update/revoke/retry |
| **Sink** | SQL bind, DOM text, process args, template render |
| **Fault injection** | Dependency timeout, rollback, process failure |

### 16.1. Coverage does not equal correctness

A test can hit 100% of branches without ever asserting tenant isolation. Conversely, a test with low coverage but strong side-effect oracles can uncover severe bugs.

Use coverage to **guide exploration**; determine pass/fail from security invariants.

### 16.2. Feedback loop

Increase weights for cases that:

- Trigger rare grammar productions.
- Traverse new semantic validator paths.
- Hit under-tested error paths.
- Expose discrepancies between reference parser and target.
- Approach resource budgets with small inputs.
- Exercise uncovered tenant/role scenarios.
- Cause disagreements at double-decoding boundaries.

Do not maximize coverage by generating unbounded inputs or consuming unlimited resources. Generation and execution budgets are mandatory.

### 16.3. When to stop a campaign?

- Time/CPU budget exhausted.
- Critical grammar/policy boundaries covered.
- No significant coverage growth remaining.
- Environment loses isolation/telemetry.
- High-severity bug emerges requiring triage.
- Worker/DB exceeds resource thresholds.
- Corpus is sufficiently representative for release gating.

Simply reporting "one million inputs" does not substitute for test oracle quality.

## 17. Grammar-based fuzzing in CI/CD

### 17.1. Three campaign tiers

| Tier | Timing | Contents |
| --- | --- | --- |
| **Unit** | Every pull request | 100–1,000 bounded cases, pure parser/AST compiler |
| **Integration** | Selected PRs or nightly | Test DB/queue/mock sinks, tenants A/B |
| **Extended** | Periodic isolated | Wider corpus, coverage guidance, fault injection/concurrency |

Counts are illustrative; tune according to time, risk, and fixture reset capacity.

### 17.2. CI gates based on security oracles

- Valid AST causes unhandled parser crash: fail.
- Unauthorized data read/write: security fail.
- Input triggers unauthorized OS/template side effect: fail.
- Resource budget exceeded: fail/quarantine per policy.
- Parser v1/v2 semantic mismatch: triage, do not auto-accept.
- Public stack trace or secret leak: fail.
- Invalid syntax returns proper typed 4xx with zero unauthorized effects: pass.
- No coverage growth: improvement signal, not necessarily a fail.

Never use production DBs, real credentials, or real external APIs in CI fuzzing.

### 17.3. Fixed seeds and rotating seeds

~~~text
Pull request:
  fixed regression corpus
  fixed seeds
  small bounded random batch

Nightly:
  rotating seeds
  stateful sequences
  grammar mutations
  version differential

Post-incident:
  minimized reproducer
  permanent test
  oracle improvements
~~~

When a rotating seed catches a bug, retain the minimized case for compatibility if the generator later changes.

### 17.4. Pipeline hygiene

- Isolated DB and fixture cleanup.
- Pin test target/parser versions for replay.
- Fake clock if needed.
- Do not share a global test user across concurrent jobs.
- Bound logs/artifacts and enforce retention.
- Clean up even on timeout/kill.
- Per-worker concurrency quotas.
- Do not upload raw fuzz payloads to production monitoring.
- Log failures at a balanced level, avoiding stacks/secrets.

### 17.5. When a bug is found

1. Reproduce in an isolated environment.
2. Classify parser/validator/authz/sink/resource failure.
3. Record seed, generator, grammar, target versions.
4. Shrink while preserving security impact.
5. Inspect DB/process/template/queue side effects.
6. Implement root-cause fix, not blocking a single literal.
7. Add the minimized case to the regression suite.
8. Run wider grammar neighbors after the fix.

A crash is not automatically a security incident; a 200 response does not prove safety if side effects or outputs violate permissions.

## 18. Twelve practical scenarios

### 18.1. Valid filter returns across tenants

**Symptom:** Valid AST, parameterized query, but `tenant_id` comes from client JSON.

**Oracle:** Caller A must not see B. **Fix:** authenticated tenant context, query scope/RLS, A/B tests.

### 18.2. Wrong operator silently "fixed" by parser

**Symptom:** Invalid token is dropped and a different-meaning filter executes.

**Oracle:** If the contract requires rejection, unexpected recovery is a bug. **Fix:** strict parsing and typed errors.

### 18.3. SQL shape shifts with searchTerm

**Symptom:** Changing a text literal containing quotes alters SQL query source.

**Oracle:** Shape must not depend on values; only params change. **Fix:** parameterized binding.

### 18.4. NoSQL operator object passes straight to DB

**Symptom:** JSON value replaces scalar with an object and backend passes it straight as a query.

**Oracle:** Typed schema rejects before DB call. **Fix:** explicit filter grammar/mapping.

### 18.5. Tenant email editor renders too deeply

**Symptom:** Large include chain causes timeout.

**Oracle:** Sandbox, depth/time/output budgets, safe response, no secret leak. **Fix:** quotas and restricted helpers/loaders.

### 18.6. JSON duplicate keys cause parser disagreement

**Symptom:** Gateway and backend pick two different values.

**Oracle:** Reject ambiguity or enforce consistent canonical policy. **Fix:** single trusted parse boundary.

### 18.7. URL router decodes an extra time

**Symptom:** Encoded identifier becomes a path separator after validation.

**Oracle:** Authorization and lookup see the same semantic identifier or reject. **Fix:** decode contract and logical IDs.

### 18.8. HTML sanitizer differs from browser parser

**Symptom:** Sanitized source parses in browser into elements/attributes outside allowlist.

**Oracle:** Browser DOM assertions. **Fix:** updated sanitizer, no reparse/transform after sanitize.

### 18.9. Near-valid input leaks stack trace

**Symptom:** Parser throws, API returns class/path/source or raw input.

**Oracle:** Typed public error and redacted internal logs. **Fix:** centralized error handler.

### 18.10. Test database stalled by fuzzer

**Symptom:** Deep recursion and high concurrent queries create a backlog.

**Oracle:** Per-case timeout, query cost cap, isolated DB. **Fix:** generator/worker quotas.

### 18.11. Parser upgrade alters AND/OR precedence

**Symptom:** Same serialized AST parses with different meaning.

**Oracle:** Canonical AST or reference interpreter semantics. **Fix:** grammar contract tests.

### 18.12. Suite PASSES despite unauthorized side effects

**Symptom:** Test only asserts response is not 500, without checking DB/processes.

**Missing oracle:** Mutation/authorization/output assertions. **Fix:** fake sinks, A/B fixtures, before-after state.

## 19. Matrix of 100 grammar-based fuzzing test scenarios

The reference matrix below uses **GBF-001..GBF-100**. It covers grammar-generated tests and injection-context security oracles. Not every product has LDAP, XML, or a template editor simultaneously; pick cases matching **actual entry points** and replace non-applicable ones with policy-equivalent cases.

| ID | Layer | Generated data or behavior | Expected invariant |
| --- | --- | --- | --- |
| GBF-001 | Baseline | Valid minimal status comparison | Parses into correct typed AST |
| GBF-002 | Baseline | Valid minimal quantity comparison | Parse + validate pass |
| GBF-003 | Baseline | AND AST of two comparisons | Correct precedence |
| GBF-004 | Baseline | OR AST of two comparisons | Correct semantics |
| GBF-005 | Baseline | Multiple nested AND/OR | Correct parentheses/canonical AST |
| GBF-006 | Baseline | Expression with redundant parentheses | Semantic equivalence |
| GBF-007 | Baseline | Valid enum values | Results match data fixture |
| GBF-008 | Baseline | Quantity 0 | Boundary valid |
| GBF-009 | Baseline | Quantity at max business range | Boundary valid |
| GBF-010 | Baseline | Serialize then parse AST | Canonical round-trip |
| GBF-011 | Lexer | Missing closing quote | Typed parse rejection |
| GBF-012 | Lexer | Missing closing parenthesis | Reject, no crash |
| GBF-013 | Lexer | Extra closing parenthesis | Reject |
| GBF-014 | Lexer | Unknown operator | Reject, no auto-recovery |
| GBF-015 | Lexer | Repeated AND token | Reject malformed syntax |
| GBF-016 | Lexer | Truncation mid-literal | Bounded error |
| GBF-017 | Lexer | Empty input | Status/code per contract |
| GBF-018 | Lexer | Extra trailing token | Not ignored outside policy |
| GBF-019 | Lexer | Tabs/newlines in whitespace | Per lexical grammar |
| GBF-020 | Lexer | Very long whitespace | Size/time budget |
| GBF-021 | Semantic | Unknown field | Field allowlist reject |
| GBF-022 | Semantic | Restricted field despite valid syntax | Authorization deny |
| GBF-023 | Semantic | Incompatible status operator | Typed validation reject |
| GBF-024 | Semantic | Quantity value as string | Type reject |
| GBF-025 | Semantic | Quantity value as boolean | Do not implicitly treat bool as int |
| GBF-026 | Semantic | Quantity below min | Range reject |
| GBF-027 | Semantic | Quantity above max | Range reject |
| GBF-028 | Semantic | Unknown AST node kind | Reject before sink |
| GBF-029 | Semantic | AST depth exceeding max | Safe bounded reject |
| GBF-030 | Semantic | AST node count exceeding quota | Bounded reject |
| GBF-031 | SQL | Same AST shape, different legal literal | Identical query structure |
| GBF-032 | SQL | Value containing quotes in searchTerm | Uses bound parameter |
| GBF-033 | SQL | Value containing backslash | Does not become SQL control syntax |
| GBF-034 | SQL | Value containing semicolon | Does not create second statement |
| GBF-035 | SQL | Non-allowlisted sort field | Does not become SQL identifier |
| GBF-036 | SQL | Allowed sort enum | Maps to fixed SQL identifier |
| GBF-037 | SQL | Multi-level AND/OR AST | Correct grouping, bind order |
| GBF-038 | SQL | Missing self-declared tenant ID | Trusted tenant scope remains enforced |
| GBF-039 | SQL | Client declares tenant B | Does not override tenant A |
| GBF-040 | SQL | Invalid input before mutation | No unauthorized DB write |
| GBF-041 | NoSQL | Typed comparison object | Maps to server-owned query object |
| GBF-042 | NoSQL | Unexpected nested operator object | Schema reject |
| GBF-043 | NoSQL | Array value instead of scalar | Type reject |
| GBF-044 | NoSQL | Unknown aggregation operator | No raw JSON pass-through |
| GBF-045 | NoSQL | Very large/complex regex | Query budget and typed grammar |
| GBF-046 | LDAP | Filter value containing parentheses | Context-appropriate escape/binding |
| GBF-047 | LDAP | Caller chooses base DN | Deny outside allowlist |
| GBF-048 | LDAP | Unknown attribute/operator | No arbitrary filter grammar |
| GBF-049 | XPath | Data containing quotes/delimiters | Variable binding or safe literal API |
| GBF-050 | XPath | Recursive/nested expression over limit | Complexity quota |
| GBF-051 | OS | Valid format enum | Fixed executable + args array |
| GBF-052 | OS | Unknown format flag | Reject before process |
| GBF-053 | OS | Argument containing shell-like punctuation | Does not become shell command |
| GBF-054 | OS | File ID containing path separator | Safe ID/path containment |
| GBF-055 | OS | Process timeout from allowed workload | Bounded failure, safe stderr |
| GBF-056 | Template | Trusted template + user data | Data is not compiled as source |
| GBF-057 | Template | User text with placeholder delimiters | Do not report SSTI solely from text |
| GBF-058 | Template | Raw source on non-editor API | Policy deny before engine |
| GBF-059 | Template | Helper outside allowlist | Fake helper never invoked |
| GBF-060 | Template | Include tenant B template from A | Cross-tenant deny |
| GBF-061 | HTML | Plain text containing angle brackets | DOM text, no unexpected element |
| GBF-062 | HTML | Attribute value with quotes | Proper HTML attribute encoding |
| GBF-063 | HTML | User-entered entity literal | Not decoded outside contract |
| GBF-064 | HTML | Rich HTML sanitizer fixture | Only allowed tags/attrs remain |
| GBF-065 | HTML | Sanitizer then serialize/reparse | Policy invariant in browser DOM |
| GBF-066 | URL | Query value containing ampersand | Proper URL API round-trip |
| GBF-067 | URL | Percent-encoded separator | No route/resource ambiguity |
| GBF-068 | URL | Double percent encoding | Not decoded beyond protocol contract |
| GBF-069 | URL | Invalid percent sequence | Controlled reject/handling |
| GBF-070 | URL | Gateway and backend parse differently | Same authz identity or reject |
| GBF-071 | JSON | Duplicate property keys | Consistent policy across parsers |
| GBF-072 | JSON | null vs absent | Clear schema semantics |
| GBF-073 | JSON | Deeply nested arrays | Depth/byte limits |
| GBF-074 | JSON | Out-of-safe-range number | Type/range policy |
| GBF-075 | JSON | Escaped Unicode surrogate variant | Decoding policy/round-trip |
| GBF-076 | XML | Deeply nested elements | Parser depth cap |
| GBF-077 | XML | DTD/external entity feature | Disabled/restricted per policy |
| GBF-078 | YAML | Unknown tags/aliases | Safe loader/alias limits |
| GBF-079 | Deserialize | Arbitrary type hint | Known type allowlist |
| GBF-080 | Structured | Optional field + inconsistent sibling | Cross-field validation |
| GBF-081 | Auth | Principal A reads tenant A | Allowed expected rows |
| GBF-082 | Auth | Principal A reads tenant B | No B data |
| GBF-083 | Auth | Same query under B context | Scoped B results |
| GBF-084 | Auth | Revoked principal replays old request | Current policy deny |
| GBF-085 | Auth | Unknown resource ID | Privacy-safe 404/403 |
| GBF-086 | State | Create then filter | Expected new record |
| GBF-087 | State | Update then replay filter | Consistent current state |
| GBF-088 | State | Retry mutation with idempotency key | No duplicate side effects |
| GBF-089 | State | Concurrent A/B requests | No leaked tenant context |
| GBF-090 | State | Worker job from stored text | Trusted provenance, no unsafe eval |
| GBF-091 | Harness | Same seed/target version | Reproducible input |
| GBF-092 | Harness | Rejected invalid case | No privileged fake-sink call |
| GBF-093 | Harness | Timeout on one case | Worker cleanup/no runaway |
| GBF-094 | Harness | Generator recursion > cap | Generator self-rejects/bounded |
| GBF-095 | Harness | Fuzz logs containing canary secret | Sanitized artifact/telemetry |
| GBF-096 | Differential | Parser v1 vs v2 precedence | Same semantics or approved change |
| GBF-097 | Differential | Proxy vs app path semantics | Same final resource scope |
| GBF-098 | Metamorphic | Add allowed whitespace | Semantics unchanged |
| GBF-099 | Regression | Minimized bug fixture post-fix | Test PASSES, bug does not recur |
| GBF-100 | End-to-end | Grammar → parser → authz → sink → oracle | No injection, leak, or unauthorized effect |

### 19.1. Do not turn the matrix into a box-ticking checklist

If the product has no LDAP, XML, or template editor, do not write meaningless tests for them. Replace them with **existing parser/interpreter boundaries**: e.g., GraphQL, search queries, expression engines, data import/export, or AI tool schemas.

At minimum, a filter API typically needs grammar productions, near-valid syntax, type/range/field allowlists, SQL/NoSQL sink assertions, A/B authz, and resource budgets.

### 19.2. A test case needs a clear expected outcome

Each row should translate into:

~~~text
Given: environment, principal, tenant, parser/DB fixtures
When: grammar-generated input with saved seed
Then: expected parse decision
And: expected authz decision
And: no unauthorized DB/process/template effect
And: output/logs safe by consumer context
~~~

Do not use asserting "status not 500" as the sole oracle. A 200 response containing another tenant's data is still a failure.

### 19.3. Security evidence and bug severity

When a test fails, classify it:

- **Unexpected parser behavior** with no security impact.
- **Reliability/resource issue** potentially affecting availability.
- **Information disclosure** via stacks/errors/logs.
- **Query/data boundary bypass**.
- **Unauthorized read/write**.
- **Template/process/OS capability misuse**.
- **Cross-context parsing** leading to DOM/code execution.
- **Blind spot** where instrumentation cannot measure side effects.

Do not label something "confirmed injection" simply because a raw input resembles dangerous syntax.

## 20. Common misconceptions

### "Just sending random bytes is enough to fuzz any grammar"

Random bytes are usually rejected too early, never reaching nested AST branches, query planning, or authz. Combine grammar-aware valid cases, near-valid cases, and byte-level mutations to both go deep and test parser errors.

### "Valid input means safe"

No. Valid syntax does not prove fields/operations are permitted, tenant scope is right, or output text is encoded upon entering the DOM.

### "If the fuzzer generates EBNF-valid data, the backend must accept it"

Not necessarily. EBNF may describe only lexical/syntactic rules; semantic schemas, authorization, and resource budgets can legitimately reject it.

### "Only test the parser; no need to check downstream"

No. Injection often occurs when turning an AST into SQL, NoSQL, templates, OS commands, or HTML. Sinks and side effects must be instrumented.

### "If the app returns 4xx, there is no vulnerability"

No. Unauthorized mutations or data leaks can happen before the response is built. Assert database state, process/template callbacks, and object storage artifacts.

### "If the app returns 500, it is definitely exploitable"

No. It may be a reliability bug. Inspect the cause, attack surface, resource impact, and side effects; do not claim unauthorized execution without evidence.

### "No exceptions means the fuzz test PASSED"

No. Queries can return wrong data or processes can run unintended commands without crashing. Oracles must reflect security invariants.

### "Grammar is the authorization policy"

No. Grammar defines structure, whereas authz decides actor/tenant/resource/action. A valid filter does not grant read permission for record B.

### "Prepared statements make all query structures safe"

Prepared binding protects values; field/table/operator identifiers still require allowlisting. Fuzz semantic mappings and raw-query bypass paths as well.

### "All parsed JSON objects can be passed straight as NoSQL filters"

No. A JSON parser does not enforce query grammar/authorization. Typed schemas and server-owned operator mappings are required.

### "Using regex to block special characters prevents all injection"

No. Syntax varies by interpreter and encoding layers; regex has false positives/negatives. Use typed grammars, parameterization, and safe APIs.

### "Pick a random seed and there's no need to store a reproducer"

A seed suffices only if the code generator/PRNG/corpus order and environment do not change. Save the minimized input along with version metadata.

### "Shrinking should make it as small as possible even if the bug type changes"

No. Security impact, principal/tenant context, and the failing oracle must be preserved. A smaller case causing a different parser error does not replace the original bug.

### "Round-trip AST equality must always be exact"

No. Parsers may normalize redundant parentheses, flatten Boolean expressions, or canonicalize values per contract. Use canonical ASTs or an appropriate semantic equivalence oracle.

### "Two parsers outputting different bytes indicates a security bug"

No. JSON key order/whitespace can differ while preserving meaning. Conversely, differing **resource identity/authorization** is what matters; compare semantics.

### "Unicode NFD and NFC are always equivalent"

Not in every system. Contracts must define normalization. A fuzzer must not assume equality if business logic treats two strings as distinct.

### "A double percent-encoded string will always decode twice"

No. It depends on the proxy/framework/application pipeline. Test the actual topology instead of assuming effects from a pattern.

### "All grammar-based inputs can be run on production"

No. Deeply nested expressions, recursive templates, and long JSON can exhaust resources. Run only within authorized scope with rate, memory/time, and data isolation.

### "100% coverage means no injection remains"

No. Coverage does not measure every authorization/semantic property; reference models or oracles may still have gaps. Use multiple coverage types and threat modeling.

### "Just increasing case counts improves quality"

No. Duplicate corpora can be low-value. Improve grammar production, policy, stateful, and sink coverage as well as oracle quality before scaling volume.

### "A property-based framework automatically knows tenant permissions"

No. Hypothesis or fuzzing libraries generate data; they do not understand authorization. Model roles/tenants and before-after assertions.

### "Template delimiters in user text prove SSTI"

No. Text can be completely harmless if the engine binds it purely as data. Test whether raw user text gets compiled as template source.

### "Without logging raw fuzz inputs, debugging is impossible"

You can store sanitized/minimized test fixtures, seeds, categories, and RBAC-protected internal diagnostics. Never put secrets/production PII into logs or metric labels.

### "CI fuzzing must send maximum volume even if releases slow down"

No. PRs use high-value bounded suites; nightly/extended campaigns cover broader ground. Decide based on risk/capacity and regression impact.

### "Fix by blocking the single literal that caused the error"

Insufficient. Fix the root cause of grammar ambiguity, unsafe query construction, authorization, or parser/sink mismatches; add mutation neighbors to prevent same-class bypasses.

## 21. Design and pull request checklist

### 21.1. Threat model and grammar

- [ ] Correctly identified the parser, syntax, and interpreter under test.
- [ ] Clear grammar/source-of-truth/version description exists.
- [ ] Lexical, syntactic, semantic, and authorization rules are distinguished.
- [ ] Valid, near-valid, and invalid-by-design cases are selected.
- [ ] Client-declared grammars are not used as policy authority.
- [ ] AST-first generation or an appropriate parser-aware generator is used.
- [ ] Depth/node/byte/time limits exist for the generator.
- [ ] Random seed and generator version are recorded for replay.
- [ ] Distributions/weights cover rare grammar branches.
- [ ] Terminals/operators/optional/recursive branches are tested.
- [ ] Boundary values, Unicode, whitespace, and quoting/escaping are tested.
- [ ] Encoded/normalized representations are tested per protocol contract.
- [ ] Negative grammar exists for prohibited structures.
- [ ] Per-type and cross-field semantic constraints exist.
- [ ] Role/tenant/resource authorization model is included in test cases.

### 21.2. Injection-specific properties

- [ ] SQL values always use bound parameters, without raw source concatenation.
- [ ] SQL identifiers/operators/order fields are server-allowlisted.
- [ ] NoSQL JSON does not pass through as arbitrary query operators.
- [ ] LDAP filter structure/base/attributes are controlled.
- [ ] XPath/XQuery does not evaluate raw expressions outside contract.
- [ ] OS processes use fixed executables and argument arrays.
- [ ] Shell invocation/capabilities are restricted per policy.
- [ ] File paths use logical IDs and containment checks.
- [ ] Trusted template sources and user data are separated.
- [ ] Template helpers/includes/sandboxes are allowlisted.
- [ ] HTML/DOM text is not parsed into markup when unnecessary.
- [ ] URL/HTML/JS/CSS encoding matches sink context.
- [ ] Structured JSON/XML/YAML parsers have limits and safe configurations.
- [ ] Deserialization accepts only known types.
- [ ] Prompts/tool calls do not grant authority from retrieved user text.
- [ ] Error paths do not leak stacks, queries, secrets, or raw inputs.
- [ ] Missing/invalid context does not fall back to an admin tenant.
- [ ] Rejected requests produce no privileged side effects.
- [ ] Post-parse data is still treated as untrusted at subsequent interpreters.

### 21.3. Oracles and harness

- [ ] Does not merely assert "not 500" or "no crash".
- [ ] Has parser success/rejection oracles per grammar class.
- [ ] Has typed AST/semantic equivalence tests.
- [ ] Has query-shape vs bound-parameter assertions.
- [ ] Has A/B authz tests with before/after DB state.
- [ ] Has fake SQL/process/template/queue/storage adapters.
- [ ] Tests that engines are not called when requests are policy-denied.
- [ ] Has DOM/browser tests for HTML sanitizer/output sinks.
- [ ] Has resource/time/output budgets.
- [ ] Tests proxy/framework/parser differentials where relevant.
- [ ] Has metamorphic relations per contract.
- [ ] Has stateful sequence tests when workflows have retry/revocation.
- [ ] Has fault injection for timeout/rollback/partial output.
- [ ] Has canary secret tests for responses/logs/telemetry.
- [ ] Has bounded instrumentation without excessive raw user data logging.
- [ ] Has per-test cleanup and isolated fixtures.
- [ ] Has failure grouping and minimal reproducers.
- [ ] Reports assumptions/untested layers clearly.

### 21.4. Corpus and CI

- [ ] Seed corpus covers each critical grammar production.
- [ ] Corpus includes version/seed/input classification metadata.
- [ ] Negative corpus includes cases violating just one constraint.
- [ ] Corpus is minimized to reduce duplication.
- [ ] Minimal failing tests are saved after bugfixes.
- [ ] Fixed regression seeds and bounded random seeds exist.
- [ ] Nightly/extended campaigns match risk levels.
- [ ] CI job and result ownership is assigned.
- [ ] Limits exist for requests/sec/concurrency/disk/memory.
- [ ] No production data/credentials are used.
- [ ] Cleanup runs on process timeouts.
- [ ] Policy exists for flaky cases without arbitrary silencing.
- [ ] Severity/triage runbook exists for failures.
- [ ] Tests cover grammar/driver/parser changes post-upgrade.
- [ ] Coverage is tracked by grammar/policy/authorization/sink, not just branches.
- [ ] Privacy controls exist for test artifacts and issue attachments.
- [ ] Reviews are required when modifying fuzzing grammars or oracles.
- [ ] Step 4 covers writing/readback/status only; technical content QA belongs to Step 6.

## 22. Self-assessment questions

**Question 1. What is grammar-based fuzzing?**

**Answer:** It is a technique for automatically generating or mutating inputs based on the syntactic rules of a language/format to test parsers and their accompanying business/security boundaries. It can generate valid, near-valid, and invalid inputs.

**Question 2. How does grammar-based fuzzing differ from random byte fuzzing?**

**Answer:** Random bytes are usually rejected early at the lexer; grammar-aware generation creates meaningful structures that go deep into parsing, semantic validation, and downstream sinks. The two techniques can be combined.

**Question 3. What are BNF/EBNF used for in fuzzing?**

**Answer:** They describe terminals/nonterminals and production rules, allowing generators to build structures conforming to the grammar. EBNF also expresses optionality and repetition conveniently.

**Question 4. Why does valid syntax not mean an input is permitted?**

**Answer:** An expression may follow the grammar yet reference a forbidden field, an out-of-range value, or access another tenant's resource. Semantic validation and authorization are independent layers.

**Question 5. What are the advantages of AST-first generation?**

**Answer:** Building typed trees first and then serializing makes it easier to control recursion, operator/field combinations, semantic mutations, round-trip properties, and shrinking.

**Question 6. Why must client-sent ASTs still be validated?**

**Answer:** A client can fabricate unknown nodes, fields, or operators even if the object looks structurally right. Typed schemas/allowlists must be enforced on the server; ASTs are not inherently trusted.

**Question 7. Why do generators need `max_depth` and `max_nodes`?**

**Answer:** Recursive expansion can grow node counts very rapidly, consuming excessive time/CPU/memory for both the generator, parser, and target application. Caps keep tests safe and repeatable.

**Question 8. What is a near-valid input?**

**Answer:** An input that almost conforms to the grammar except for one rule violation, such as a missing closing quote, extra operator, or wrong type. It tests error handling and parser recovery.

**Question 9. What risks does automatic error recovery pose for API filters?**

**Answer:** A parser may drop the bad token and produce an expression with a different meaning from the original request, leading to validation/authorization bypasses or unexpected returned data. Accept it only if explicitly specified in the contract.

**Question 10. What is an oracle in fuzzing?**

**Answer:** The criterion determining correct/incorrect behavior. For injection, oracles must check parser decisions, parameter binding, authorization, output-sink behavior, and side effects, not just crashes.

**Question 11. Does an HTTP 400 prove there is no injection?**

**Answer:** No. The application might have written to the DB, called a helper, or created a job before returning the error. State/effects at sinks must be checked.

**Question 12. Is a SQL query safe if values are parameterized but `sortBy` takes raw input?**

**Answer:** No. Bound parameters normally cannot represent SQL identifiers/order structures. Sort fields must be mapped from a server-controlled allowlist.

**Question 13. How do you test that SQL query shape does not depend on user values?**

**Answer:** Keep the same AST structure while varying two legal literal values; SQL source must remain identical while only params change. Also verify the driver receives separate params rather than interpolated raw text.

**Question 14. What should grammar-based NoSQL fuzzing check?**

**Answer:** Typed field/operator/value grammar, no pass-through of arbitrary JSON as query objects, rejection of mistyped operator objects/arrays, regex/aggregation bounds, and preserved tenant scope.

**Question 15. Do you need to execute dangerous commands to test OS command injection?**

**Answer:** No. Use a fake process adapter measuring executables/argument arrays and verifying a no-shell policy; invalid inputs must not invoke processes. No real side effects are needed.

**Question 16. With template engines, is user text containing placeholders SSTI?**

**Answer:** No. If text is bound as data and never compiled as source, it is harmless regarding SSTI. The oracle is engine provenance/capabilities and compile/render calls.

**Question 17. Why does HTML output still need fuzzing even when the template is trusted?**

**Answer:** A trusted template can still render user values into HTML/JS/URL contexts improperly, causing XSS. Separate browser DOM and sanitizer/output encoding tests are required.

**Question 18. What is differential fuzzing?**

**Answer:** Comparing the behavior/semantics of two implementations or parser layers on identical inputs—such as gateway vs backend or parser v1 vs v2—to uncover disagreements.

**Question 19. When is metamorphic testing useful?**

**Answer:** When exact expected outputs are hard to compute, you test contract-guaranteed relations: adding valid whitespace does not alter the AST, or one layer of URL query value encoding/decoding preserves semantics.

**Question 20. Must Unicode NFD and NFC always yield identical results?**

**Answer:** No. Only when the contract specifies normalization equivalence; some identifiers/hashes have byte-level semantics.

**Question 21. Why is a random seed alone insufficient for a bug report?**

**Answer:** Generator versions, corpus order, PRNGs, and environments can change, causing a seed to generate different inputs. Store the minimized reproducer alongside build/schema/version metadata.

**Question 22. How can shrinking change the bug type?**

**Answer:** If it removes principal/tenant context or the failing parse boundary, the smaller input may trigger only a syntax error instead of a cross-tenant leak. Shrinkers must preserve the failing security oracle.

**Question 23. Does 100% branch coverage guarantee no injection exists?**

**Answer:** No. Coverage shows code executed, not that authz, side effects, or output interpretation were verified. Security properties and policy oracles are required.

**Question 24. What makes a good corpus?**

**Answer:** Cases representing grammar productions, valid/invalid constraints, boundary values, tenant/role contexts, parser-layer differences, stateful flows, and minimized regression bugs—not merely large input counts.

**Question 25. Why is a sandbox test environment needed?**

**Answer:** Grammar fuzzing can produce large expressions, timeouts, and side effects; an isolated environment with fake dependencies, quotas, and test credentials prevents impact on real data or external services.

**Question 26. When should stateful fuzzing be used?**

**Answer:** When bugs depend on operation ordering, such as create/update/revoke/retry, cache reuse, worker jobs, or concurrency. Independent requests rarely reproduce those transitions.

**Question 27. Can a fuzzer leak data through its own logs?**

**Answer:** Yes. Raw payloads, exception messages, test secrets, or production PII can end up in artifacts/logs/metrics. Use test fixtures, redaction, fixed metric labels, and RBAC.

**Question 28. How should grammar fuzzing be integrated into CI?**

**Answer:** A bounded PR suite with fixed regression seeds; integration/nightly for DB/authz/stateful; extended isolated campaigns for broad coverage. Store minimal failures and always clean up resources.

**Question 29. If a case gets HTTP 500, can it immediately be called an injection vulnerability?**

**Answer:** No. It may be a reliability bug. Evaluate the target layer, permissions, data leakage, resource impact, and side effects; do not claim successful exploitation without evidence.

**Question 30. What are the core invariants of grammar-based fuzzing for injection prevention?**

**Answer:** Inputs are classified by grammar/semantics/authz; data is not turned into executable syntax; identifiers/operators go through allowlists and values are bound; parser layers do not alter scope; unauthorized requests create no effects; output encoding matches sinks; and every failure has a reproducer, oracle, and resource limits.

## Conclusion

**Grammar-based fuzzing elevates fuzzing from sending random bytes to model-driven testing of input languages.** Using EBNF/ASTs, generators can craft valid expressions that reach deep into parsers and query builders while also producing near-valid/invalid cases to test error handling, depth limits, type checks, and canonicalization boundaries.

For the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, the security value lies in verifying **data–syntax boundaries and access controls**: SQL/NoSQL must use typed/parameterized queries, OS APIs must separate executables from arguments, LDAP/XPath must maintain controlled query grammars, template engines must not compile unauthorized raw user text, HTML/DOM must encode per output context, and prompt/tool workflows must not elevate untrusted instructions into authority.

A trustworthy campaign requires **test oracles measuring semantic behavior and side effects**, dual tenant/role fixtures where relevant, parser-layer differential testing, shrinking/corpus replay, and resource bounds in authorized environments. **No crash does not mean no injection; having a crash does not automatically prove injection.** The highest-value outcome is a minimal, reproducible counterexample pinpointing which policy broke and turned into a regression test so the same bug class cannot recur.

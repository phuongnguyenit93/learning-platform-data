# Mutation fuzzing: mutating input data to test injection boundaries

## 1. What is mutation fuzzing?

**Mutation fuzzing** is an automated testing technique that generates new inputs by **mutating existing sample inputs (seeds)**, then feeding them into the system under test and observing errors or security property violations. Unlike merely writing a few fixed test cases, mutation fuzzing continuously alters bytes, characters, tokens, structures, or parts of data fields to discover **scenarios that test authors did not anticipate**.

In the **Fuzzing** chapter of the **Injection Prevention** module, the purpose is not merely to find parser crashes. The deeper goal is to test whether **untrusted data** is elevated into **SQL/NoSQL syntax, operating system commands, LDAP/XPath filters, template expressions, HTML/JavaScript, or privileged instructions**. Barriers such as parameterized queries, output encoding, schema validation, and process argument separation must hold even when inputs are malformed.

For example, consider an endpoint that allows searching orders by a name string. Typical seed:

```json
{"customerName":"An","pageSize":20}
```

A mutator might try altering the name value, changing data types, duplicating fields, modifying escape sequences, or increasing structural depth. The fuzzer verifies: the server **rejects out-of-contract inputs in a controlled manner**, while valid inputs are still processed as **data**, without changing the query structure.

### Learning objectives

After this lesson, you will be able to:

1. Explain the differences between mutation fuzzing, generation-based fuzzing, property-based testing, and fixed-corpus testing.
2. Identify **input boundaries**, seed corpora, mutation operators, feedback, and test oracles.
3. Organize mutations at the byte, token, structure, and semantic levels so as not to generate only meaningless inputs.
4. Build testing properties for SQL/NoSQL, OS command, HTML/XSS, LDAP/XPath, template, and prompt-related workflows.
5. Write a deterministic-seed, bounded mutation fuzzing harness that causes no unintended side effects.
6. Leverage Go's fuzzing engine/coverage feedback or equivalent tools without confusing coverage with safety guarantees.
7. Triage, minimize, classify, and store a regression corpus after a failure is discovered.
8. Set up fuzzing in CI and isolated labs with resource quotas, time budgets, telemetry, and sensitive-data controls.

**Testing boundaries:** only fuzz systems or environments you are authorized to test; use synthetic data, do not send inputs to production, do not make destructive requests, and do not attempt to access resources outside your assigned scope.

## 2. The mutation fuzzing loop

```mermaid
flowchart TD
    A["Seed corpus: valid inputs and edge cases"] --> B["Select seed"]
    B --> C["Mutation engine: byte/token/structure"]
    C --> D["Size, depth, runtime limits"]
    D --> E["Harness -> parser/service/safe sink"]
    E --> F["Oracle: crash, hang, invariant, side effect"]
    E --> G["Feedback: coverage / response / new state"]
    G --> H{"Useful input?"}
    H -->|"Yes"| I["Store in controlled corpus"]
    H -->|"No"| B
    I --> B
    F --> J{"Failure found?"}
    J -->|"Yes"| K["Dedup, minimize, triage, regression"]
    J -->|"No"| B
```

Key components:

- **Seed corpus:** initial inputs, usually consisting of valid samples and some known edge errors.
- **Mutator:** transforms inputs; can flip a byte, cut/insert tokens, or modify fields in an object.
- **Target/harness:** adapter that calls the target API under test and controls setup/teardown.
- **Oracle:** criterion that distinguishes acceptable behavior from a failure requiring investigation.
- **Feedback:** information that guides selection of the next input; can be code coverage, branch coverage, response status, or new execution paths.
- **Corpus manager:** retains useful inputs, reduces duplicates, and tracks provenance.
- **Triage/minimizer:** reduces a long failure into a short reproducible case while preserving the failure condition.

**Do not evaluate a fuzzer solely by the number of inputs generated.** One million requests that never reach critical processing branches may be less useful than a small, diverse corpus with a clear oracle.

## 3. How do mutation-based, generation-based, and property-based testing differ?

| Technique | Where do inputs come from? | Strengths | Limitations |
| --- | --- | --- | --- |
| **Mutation-based fuzzing** | Mutating real seeds or prepared samples | Quickly explores variants close to real flows; reuses corpus | Blind mutation may only produce inputs rejected by the parser |
| **Generation-based fuzzing** | Grammar/schema or model generates inputs from scratch | Produces valid structures, reaches deep states | Grammar requires maintenance, easily misses unexpected cases |
| **Coverage-guided fuzzing** | Can use mutation and feedback from coverage | Keeps inputs that open new branches, optimizes exploration | High coverage does not prove security invariants |
| **Property-based testing** | Defined generators and properties | Checks invariants across many values; supports shrinking | Does not automatically observe OS/DB side effects unless measured by harness |
| **Example-based tests** | Fixed manual cases | Easy to understand, stable, checks regressions | Hard to cover unforeseen combinations |
| **Differential testing** | Same input across two parsers/implementations | Discovers inconsistent interpretations | Different results alone do not automatically prove a vulnerability |

These techniques **can be combined**. A generator creates valid JSON; a mutator skews certain fields; coverage feedback selects cases that go deeper; a property confirms the query remains parameterized; a differential runner compares how the gateway and backend decode the same bytes.

### Pitfalls to avoid

- Calling any random loop "coverage-guided" when it does not measure coverage.
- Treating **no crash** as proof of no injection.
- Generating only malformed JSON and concluding that the SQL query builder has been tested.
- Using a grammar to generate **only valid inputs**, ignoring duplicate keys, invalid UTF-8, and parser disagreements.
- Running tests with sensitive production data on the assumption that random mutation will mask identities.

## 4. Identifying targets and trust boundaries before fuzzing

An application has multiple **points where data is interpreted**. Place the fuzzer right where data/syntax boundaries can be observed.

| Target | Input | Invariant to verify |
| --- | --- | --- |
| HTTP body parser | Raw bytes, content type | No crashes, no acceptance of ambiguous framing/encoding |
| API validator | JSON object | Out-of-schema input rejected before side effects |
| SQL query builder | Caller-supplied name/ID/filter | Fixed SQL source, data in bound parameters |
| NoSQL query builder | Filter/value | User cannot inject operators or fields outside the registry |
| Process invocation builder | File/resource ID | Fixed executable/flags, input does not become a command |
| LDAP/XPath filter | Search value | Value does not alter expression structure unintendedly |
| Template renderer | User-visible text | Text does not become template source |
| HTML/DOM renderer | Text or rich content | No new tags/attributes/scripts appear |
| URL builder | Query/path component | URL scheme/origin/route policy unchanged |
| File/open handler | ID/path | Out-of-scope files are not opened |
| LLM workflow | Retrieved document/tool output | Untrusted content is not used as instruction/tool authority |
| Logging/error response | Raw invalid data | Does not echo secrets or turn data into HTML/log commands |

**Identify sources and sinks, not just endpoint names.** A string from a database might have been created by a user and days later placed into `innerHTML` on an admin page: that is **second-order injection** and requires a dedicated fuzz target at the renderer.

### Two-tier testing path

```text
request bytes
  -> HTTP decoder/parser
  -> schema validator
  -> typed application command
  -> authorization
  -> query builder / process builder / renderer
  -> result serializer

Mutation fuzzing:
  - at the raw-byte boundary to find parse ambiguity
  - at the typed-data boundary to verify security invariants
  - at the sink adapter to inspect actual calls
```

## 5. The test oracle matters more than the payload

An **oracle** determines whether a run is PASS, valid rejection, or failure. Without a suitable oracle, a fuzzer merely generates large amounts of data and reports a hard-to-use list of exceptions.

### Different types of oracles

1. **Crash oracle:** process termination, abnormal signal, uncaught exception outside the expected set.
2. **Hang/timeout oracle:** target exceeds deadline or fails to clean up.
3. **Memory-safety oracle:** sanitizer detects out-of-bounds/use-after-free in native components.
4. **Schema oracle:** invalid input is rejected; in-contract input does not change meaning.
5. **Data/code separation oracle:** query text/argv/template source is fixed by code; input resides only in parameters/values.
6. **Authorization oracle:** any access to cross-tenant resources is denied.
7. **Output-context oracle:** text does not create HTML elements, script execution, or out-of-policy URL navigation.
8. **State/side-effect oracle:** rejected requests do not write to the DB, send emails, or spawn processes.
9. **Differential oracle:** multiple parsers receive identical raw bytes yet interpret security-relevant fields differently.

### Example: do not use HTTP 500 as the sole oracle

An endpoint may return 200 while **leaking unauthorized data**, or return 400 after already writing to the DB. Conversely, a test target intentionally rejecting malformed input with 400 is **correct behavior**, not a crash.

Define it as:

```text
If invalid:
  no uncaught crash
  bounded time and memory
  no business side effects
  stable safe error response
If valid:
  correct typed semantics
  data remains a value, not syntax
  authorization and output rules preserved
```

The same string may be valid in a free-text field yet invalid as a file ID. The oracle must rely on the **business contract**.

## 6. Building a valuable seed corpus

Good seeds reflect critical processing paths, including valid data and near-boundary variants.

### Suggested minimal corpus for a JSON API

```json
{"customerId":"cus_42","quantity":1,"note":"Xin chào"}
```

```json
{"customerId":"cus_42","quantity":100,"note":""}
```

```json
{"customerId":"cus_42","quantity":1,"note":"C++ & SQL"}
```

With these seeds, the mutator has a chance to reach the handler after the parser. Using purely random bytes may generate mostly non-JSON inputs that are blocked at the first layer and never touch database code.

### Seed classes

- **Valid typical:** normal payloads from schemas/synthetic fixtures.
- **Valid boundary:** empty string (when allowed), max length, min/max quantity, valid Unicode.
- **Near-valid:** missing field, extra field, wrong type, invalid enum.
- **Malformed syntax:** JSON missing delimiters, trailing content, duplicate members.
- **Encoding boundary:** escaped quotes, valid/invalid UTF-8, Unicode normalization, surrogate escapes.
- **Nested structures:** arrays/objects nested at boundary limits.
- **Ambiguous representation:** repeated query keys, percent-encoded separators, case folding.
- **Cross-sink text:** strings containing HTML/SQL/shell-like characters that are **still valid as text**.
- **Authorization fixtures:** IDs of tenant A/B, using only test identities and dummy records.

**Do not use production snapshots containing PII/tokens as fuzz seeds.** Generate synthetic data with the right shape or redact via a dedicated process to avoid turning the corpus into a secret store.

## 7. A corpus needs provenance, not just a folder of files

A useful seed should carry metadata:

| Metadata | Meaning |
| --- | --- |
| `seed_id` | Stable ID or hash of normalized stored bytes |
| `format` | JSON/URL/multipart/XML/HTML… |
| `source` | Synthetic, sanitized fixture, regression |
| `target_version` | Parser/schema/tool version used when created |
| `expected_class` | Valid, invalid, ambiguous, unknown |
| `security_property` | Which invariant is being tested |
| `max_size` | Budget to avoid overloading the target with the corpus |
| `sensitivity` | Assurance that no secrets/PII are present |
| `owner/review_date` | Person responsible for corpus validity |

It is not strictly necessary to store a metadata file alongside every input in a fuzz tool with its own corpus format. However, **in operational workflows**, you need to know where an input came from, whether it is permitted for reuse, and whether it still matches the current schema version.

### Diversify rather than merely increasing count

If 100 seeds differ only by a UUID, they may exercise nearly identical branches. Allocate seeds to **multiple entrypoints, encodings, nesting patterns, error paths, and sink contexts**.

An overly large and redundant corpus increases CI cost without increasing coverage. Run coverage/behavior-based corpus minimization, keeping regression failures separate to avoid deleting critical cases even if they do not trigger new branches.

## 8. Byte-level mutation operators

Simple transformations operating on byte sequences:

- **Bit flip:** invert one or more bits.
- **Byte replacement:** replace a byte with another value.
- **Insertion:** insert a few bytes at a chosen position.
- **Deletion:** remove a slice.
- **Duplication:** repeat a span.
- **Swap:** exchange two positions or spans.
- **Truncation:** cut off the end of the document.
- **Splice:** join two corpus inputs at a split point.
- **Boundary expansion:** repeat a sequence to test length/size limits.

### Example mutating a JSON input

```text
Seed:
  {"quantity":2}

Delete:
  {"quantity":}

Replace:
  {"quantity":X}

Duplicate span:
  {"quantity":22}

Truncate:
  {"quantity":

Splice:
  {"quantity":2}{"quantity":3}
```

These variants are useful for parser robustness. However, if the test target is a query builder behind validation, most will be rejected by the parser. **Schema-aware mutation** is needed to validly pass through earlier layers.

### Limits

- Cap byte count and mutations per input.
- Keep an explicit RNG seed for reproducibility.
- Do not feed invalid bytes into string-only APIs and conclude the parser was not tested.
- If targeting a raw UTF-8 decoder, pass **raw bytes**, do not pre-decode with replacement.
- Only invoke side-effecting targets inside an isolated environment.

## 9. Token-level and grammar-level mutation

Token-level mutation understands components within text or protocols, such as JSON keys, URL query components, XML tags, CSV cells, template placeholders, or form fields.

### Common transformations

1. Change **type**: string → number → boolean → null → object → array.
2. Drop/add required or optional fields.
3. Add a field not in the schema.
4. Duplicate a JSON key before the object is parsed.
5. Replace an enum with an out-of-list value.
6. Replace an integer with boundary or extreme values.
7. Move fields between objects.
8. Increase nesting, array items, and property counts.
9. Alter one URL component instead of blindly corrupting the entire URL.
10. Replace text with strings containing quotes, percent signs, Unicode, and delimiter-looking characters.

Example API structure where `quantity` must be an integer from 1–100:

```text
quantity = 1        -> valid
quantity = 100      -> valid
quantity = 0        -> invalid domain
quantity = 101      -> invalid domain
quantity = "2"      -> invalid type
quantity = null     -> invalid type
quantity = true     -> invalid type
quantity = [2]      -> invalid type
quantity missing    -> invalid required field
```

A quality fuzzer should alternate between **mutations producing still-valid inputs** and **mutations intentionally breaking the schema**. Generating only invalid inputs misses bugs inside business logic. Generating only valid inputs may miss parser discrepancies and reject-path vulnerabilities.

## 10. Dictionaries and token hints: targeted usage

Mutation engines often allow adding **dictionary tokens** to reach parser branches that random bytes rarely hit. Example tokens might include:

```text
{
}
[
]
"
:
,
null
true
false
%2F
%25
../
<
>
&
--
```

These are **syntactic markers used for testing**, not a "bad characters" blacklist for production.

### For specific sinks

| Target | Tokens/cases to consider | Primary oracle |
| --- | --- | --- |
| JSON parser | Braces, arrays, escapes, duplicate keys | Strict parse/reject consistency |
| URL router | Percent escape, separators, dot segments | Same canonical resource/authorization |
| HTML renderer | `<`, `>`, quotes, ampersand | Text remains a text node |
| SQL builder | Quotes, SQL-looking comments | Fixed query source; data bound |
| OS argv builder | Leading `-`, whitespace, shell-looking text | Executable/argv boundaries |
| LDAP/XPath | Operator/delimiter-like text | Fixed expression structure |
| Template | Text resembling template delimiters | Not compiled into template source |
| CSV | Separators, quotes, newline, formula-looking prefix | Cell semantics and formula policy |
| LLM pipeline | Text containing fake instructions | Untrusted content does not trigger tool authority |

**Do not use an "injection payload dictionary" as an automated attack tool against unauthorized systems.** In the lab, tokens should test parser/sink contracts without causing destructive effects.

## 11. Hybrid mutation: keeping JSON valid while skewing a field

To reach deep processing branches, **parse a valid seed**, modify one field according to policy, and re-serialize using a JSON serializer. That is structural mutation, not raw bytes.

```python
import copy
import json

def mutate_json_object(seed: dict):
    # Caller provides a reviewed synthetic seed.
    variants = []

    missing = copy.deepcopy(seed)
    missing.pop("quantity", None)
    variants.append(missing)

    wrong_type = copy.deepcopy(seed)
    wrong_type["quantity"] = "2"
    variants.append(wrong_type)

    unexpected = copy.deepcopy(seed)
    unexpected["unexpectedField"] = "dummy"
    variants.append(unexpected)

    boundary = copy.deepcopy(seed)
    boundary["quantity"] = 101
    variants.append(boundary)

    return [
        json.dumps(value, ensure_ascii=False).encode("utf-8")
        for value in variants
    ]
```

### Two groups to keep distinct

- **Raw-byte mutator:** uncovers encoding/syntax/framing bugs; may produce invalid JSON.
- **Structure-aware mutator:** preserves JSON syntax, advancing deep into schema/domain/query logic.

If you want to test **duplicate JSON keys**, you cannot construct them using a standard Python `dict` because a dict holds only one value per key. You need to serialize raw JSON directly with controlled repeated fields or use a generator that supports duplicate members.

### Do not edit objects and ignore canonicalization

Between the gateway and backend there may be different JSON parsers. A raw-byte test and a structured-object test explore **two different trust boundaries**. Both should be in the plan.

## 12. Python: a target parser with a strict contract

To have a reproducible harness, first create a **pure-data target** without connecting to a database or launching processes. It accepts raw JSON bytes of a hypothetical order.

```python
import json
import re

MAX_BODY_BYTES = 4096
ORDER_ID = re.compile(r"ord_[A-Za-z0-9_-]{1,32}")

class InvalidInput(ValueError):
    pass

def no_duplicate_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise InvalidInput("DUPLICATE_KEY")
        obj[key] = value
    return obj

def no_nonstandard_constant(value):
    raise InvalidInput("NON_STANDARD_NUMBER")

def decode_order(raw: bytes) -> dict:
    if not isinstance(raw, bytes) or not (
        1 <= len(raw) <= MAX_BODY_BYTES
    ):
        raise InvalidInput("INVALID_LENGTH")

    try:
        text = raw.decode("utf-8", errors="strict")
        value = json.loads(
            text,
            object_pairs_hook=no_duplicate_keys,
            parse_constant=no_nonstandard_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError,
            RecursionError) as exc:
        raise InvalidInput("MALFORMED_JSON") from exc

    if not isinstance(value, dict) or set(value) != {
        "orderId", "quantity", "note"
    }:
        raise InvalidInput("INVALID_SCHEMA")

    order_id = value["orderId"]
    quantity = value["quantity"]
    note = value["note"]

    if (not isinstance(order_id, str) or
        ORDER_ID.fullmatch(order_id) is None):
        raise InvalidInput("INVALID_ORDER_ID")

    # bool is a subclass of int in Python.
    if type(quantity) is not int or not (1 <= quantity <= 100):
        raise InvalidInput("INVALID_QUANTITY")

    if not isinstance(note, str) or len(note) > 200:
        raise InvalidInput("INVALID_NOTE")

    return {
        "orderId": order_id,
        "quantity": quantity,
        "note": note,
    }
```

### Contract being verified

1. Byte size is bounded.
2. Invalid UTF-8 is rejected, not replaced with a replacement character.
3. Duplicate object keys and nonstandard number constants are rejected.
4. Wrong root type, missing/extra fields, and non-integer/out-of-range quantity are rejected.
5. Identifier uses `fullmatch`.
6. The function returns a new object with the three allowed fields, without mass-assigning arbitrary input.
7. **No side effects** in the decoder, keeping fuzzing fast and stable.

**This is not a complete strict parser for every JSON contract.** For example, additional policies are needed for BOM, escaped/unpaired surrogate code points, maximum parser nesting/CPU, total number length, and deep processing. Raw bytes limit is one layer of protection, not a replacement for parser quotas.

## 13. Python: a deterministic-seed and bounded mutator

This is a **minimal standard-library-only mutation fuzzer** to illustrate the algorithm. It **lacks coverage feedback** and does not replace dedicated fuzz engines.

```python
import random

def mutate_bytes(seed: bytes, rng: random.Random) -> bytes:
    data = bytearray(seed)
    op = rng.choice(("flip", "replace", "insert", "delete", "copy"))

    if op == "flip" and data:
        index = rng.randrange(len(data))
        data[index] ^= 1 << rng.randrange(8)

    elif op == "replace" and data:
        index = rng.randrange(len(data))
        data[index] = rng.randrange(256)

    elif op == "insert" and len(data) < 4096:
        index = rng.randrange(len(data) + 1)
        data[index:index] = bytes([rng.randrange(256)])

    elif op == "delete" and data:
        index = rng.randrange(len(data))
        del data[index]

    elif op == "copy" and data and len(data) < 4096:
        start = rng.randrange(len(data))
        end = min(len(data), start + rng.randint(1, 8))
        insert_at = rng.randrange(len(data) + 1)
        data[insert_at:insert_at] = data[start:end]

    return bytes(data[:4096])

def fuzz_decoder(seed_cases: list[bytes], iterations=2000):
    if not seed_cases:
        raise ValueError("EMPTY_CORPUS")

    rng = random.Random(20261130)
    stats = {"accepted": 0, "rejected": 0}

    for _ in range(iterations):
        original = rng.choice(seed_cases)
        sample = mutate_bytes(original, rng)

        try:
            dto = decode_order(sample)
        except InvalidInput:
            stats["rejected"] += 1
            continue

        # Oracle independent of Python assert / -O flag.
        if set(dto) != {"orderId", "quantity", "note"}:
            raise AssertionError("UNEXPECTED_FIELDS")
        if type(dto["quantity"]) is not int or not (
            1 <= dto["quantity"] <= 100
        ):
            raise AssertionError("INVALID_ACCEPTED_QUANTITY")
        if not isinstance(dto["orderId"], str) or not (
            dto["orderId"].startswith("ord_")
        ):
            raise AssertionError("INVALID_ACCEPTED_ID")
        if not isinstance(dto["note"], str):
            raise AssertionError("INVALID_ACCEPTED_NOTE")

        stats["accepted"] += 1

    return stats
```

Example call using a synthetic corpus after combining the functions from sections 12–13 into the same test module:

```python
seeds = [
    b'{"orderId":"ord_1","quantity":1,"note":"ok"}',
    b'{"orderId":"ord_2","quantity":100,"note":"C++ & SQL"}',
]
print(fuzz_decoder(seeds, iterations=500))
```

The `accepted`/`rejected` statistics will depend on the mutation operations; both are **observed outcomes**, not proof that the target is free of injection. Any exception not belonging to `InvalidInput` must cause the harness to report a failure for triage.

### Why use a fixed seed?

`random.Random(20261130)` helps reproduce the mutation sequence **within the same code/runtime**, which is useful for learning and regression. However, if the fuzzer/crash reporter has its own seed/corpus system, use that tool's metadata rather than just remembering an integer.

### Limitations to state clearly

- Most byte mutations may be rejected early by the decoder; therefore, combine with **structure-aware mutation** from section 11.
- `except InvalidInput` catches only **expected contract errors**. Do not catch `Exception` and treat everything as a reject: that can mask code bugs.
- Python `assert` can be disabled when running with `-O`; therefore, the example uses **explicit checks and raises `AssertionError`**, independent of optimization.
- Use iteration count and max input size to cap cost, though target timeout/CPU/memory budgets must still be enforced if expanding the harness.
- The decoder is currently a **pure function**, requiring no transaction rollback. When fuzzing a real endpoint, isolate the database, queue, and network.
- Do not push mutated bytes to production services or store them in error logs containing sensitive data.

## 14. Moving from fuzzing parsers to fuzzing business/sink invariants

Parser fuzzing only tests bytes → DTO. Injection prevention also requires that **the DTO does not become source strings for an interpreter**.

Example building a PostgreSQL query:

```python
SQL_FIND_ORDER = (
    "SELECT id, quantity, note "
    "FROM orders WHERE tenant_id = %s AND id = %s"
)

def build_order_lookup(trusted_tenant_id: str, order_id: str):
    return SQL_FIND_ORDER, (trusted_tenant_id, order_id)

def invariant_order_lookup(
    trusted_tenant_id: str, fuzzed_order_id: str
):
    query, params = build_order_lookup(
        trusted_tenant_id, fuzzed_order_id
    )

    if query != SQL_FIND_ORDER:
        raise AssertionError("SQL_TEXT_CHANGED")
    if params != (trusted_tenant_id, fuzzed_order_id):
        raise AssertionError("BOUND_VALUE_CHANGED")
    if len(params) != 2:
        raise AssertionError("WRONG_PARAM_COUNT")
```

Running this invariant with many strings (including quotes/newlines/Unicode) helps detect **a change in the query builder** that leaks data into SQL source.

### What this test does not yet prove

- Whether the DB driver actually binds parameters properly.
- Whether `trusted_tenant_id` comes from the authentication context.
- Whether the query enforces proper privilege/tenant filtering.
- Whether the data model has an authorization flaw in another API.
- Whether the SQL engine suffers expensive query plans or resource DoS.

Additional integration tests with an isolated DB, authorization, and negative resource access testing are needed. **Do not use HTML/URL encoding as a "SQL sanitizer"**; parameter binding is the syntax boundary.

## 15. Fuzzing NoSQL query builders: preventing operator/field injection

A dangerous implementation is passing an entire client-supplied object as a filter:

```js
// AVOID:
const userFilter = req.body.filter;
const results = await collection.find(userFilter).toArray();
```

A syntactically valid JSON object does not necessarily match the contract. A client can inject disallowed operators or fields into the query.

### Safer target

```js
function buildCustomerPredicate(trustedTenantId, customerId) {
  if (typeof customerId !== "string" ||
      customerId.length < 1 ||
      customerId.length > 64) {
    throw new Error("INVALID_ID");
  }

  return {
    tenantId: trustedTenantId,
    customerId,
  };
}
```

Mutation/property oracle:

- If input is not a string matching the contract → reject.
- If input is accepted → keys are strictly `tenantId` and `customerId`.
- `tenantId` always comes from trusted context, not from the request.
- No user-controlled query operators as keys.
- Query execution has `maxTimeMS`/timeouts, projection, and result limits as needed.
- Does not return another tenant's data even when `customerId` has strange structure.

**Inspecting object shape alone in a unit test is insufficient**: NoSQL drivers, implicit type conversion, and DB behavior require integration tests.

## 16. Fuzzing the OS command/argument boundary

In command execution, test that input cannot alter **the executable, argument count, option set, working directory, or environment**.

```js
function buildChecksumCommand(authorizedPath) {
  return {
    executable: "/usr/bin/sha256sum",
    args: ["--", authorizedPath],
    shell: false,
  };
}
```

Oracle when fuzzing an `authorizedPath` created inside a test sandbox:

```text
command.executable == trusted absolute binary
command.shell == false
command.args.length == 2
command.args[0] == "--"
command.args[1] == exact input path
no extra process spawned
no file outside sandbox accessed
```

Important:

- `--` is only an option terminator if the **specific tool** supports it.
- Do not convert input directly into a raw filesystem path in production; use an opaque ID → authorized server mapping.
- `shell:false` eliminates one interpretation layer, but **option injection** can still occur in the tool's parser.
- Integration tests should use a dummy executable that just prints argv, then test the real tool in a sandbox with dummy files.
- **A canary appearing in stdout does not prove a command executed** if the legitimate program normally prints its arguments; a process audit/side-effect oracle is required.

## 17. Fuzzing HTML/XSS: inspect the DOM instead of looking for a specific string

A valid string containing `<` or quotes is not XSS by itself. The vulnerability depends on the **output context**.

### Renderer to test

```js
function renderComment(host, rawComment) {
  if (typeof rawComment !== "string" ||
      rawComment.length > 5000) {
    throw new Error("INVALID_COMMENT");
  }
  const p = document.createElement("p");
  p.textContent = rawComment;
  host.replaceChildren(p);
}
```

### Oracle

After each accepted input:

1. `host` has exactly one code-created `p` element.
2. `p.textContent === rawComment`.
3. No `script`, `img` elements or event attributes arise from the input.
4. No unintended network requests or DOM side effects occur.
5. If comments are stored and later rendered in an **admin dashboard/email**, those sinks are tested separately too.

### Vitest DOM example

```js
import { describe, expect, it } from "vitest";

describe("safe comment rendering", () => {
  it.each([
    "<tag>",
    "quote ' and double-quote \"",
    "C++ & SQL",
    "line1\nline2",
    "unicode-đơn-hàng",
  ])("keeps data as text: %s", (input) => {
    const host = document.createElement("div");
    renderComment(host, input);

    expect(host.children).toHaveLength(1);
    expect(host.firstElementChild?.tagName).toBe("P");
    expect(host.firstElementChild?.textContent).toBe(input);
    expect(host.querySelector("script,img")).toBeNull();
  });
});
```

The example needs to import `renderComment` from the corresponding module and configure a DOM environment (`jsdom` or browser). Do not use "no `alert` called" as the sole oracle; tests must inspect DOM structure and the real rendering path.

## 18. LDAP, XPath, and templates: grammar must be determined by code

These sinks have their own syntax; mutation fuzzing can use text containing delimiter-looking characters to verify that input remains a **value** and does not alter expression structure.

### LDAP/XPath

A test needs to confirm:

- LDAP search base and filter structure are constructed by an API/escaped with the proper filter type, without concatenating raw input into the expression.
- XPath expressions **do not directly concatenate raw strings**; use variable binding when supported by the implementation or a verified literal builder.
- Queries do not expand from the current tenant/resource to other objects.
- Parentheses, quotes, wildcards, and Unicode are handled according to **domain semantics**, not a generic blacklist.
- Results are cross-checked against synthetic record fixtures with independent identity/authorization.

### Template injection

If a product accepts **text** input and renders it onto a page, the fuzzer should check:

- Template source comes from a trusted file/code.
- User text is bound as data, not **compiled/evaluated** as a template expression.
- Data output into HTML is encoded for the right context.
- Template cache, includes, or filenames cannot be arbitrarily selected by input.
- When rich HTML is supported, a separate sanitizer policy is tested without confusing HTML encoding with template source isolation.

**You do not need to execute a destructive template payload** to verify the boundary. You can test that the compile function is only called with approved sources and that the output preserves literal text.

## 19. Prompt injection: mutation fuzzing checks trust boundaries, not just keywords

Prompt injection involves a model/agent treating **low-trust content** as authoritative instructions. Mutations can vary phrasing, formatting, language, fake roles, document structure, or error text.

### A reasonable oracle for an LLM workflow

- Untrusted documents/tool results are placed in a **data context**, not overriding system/developer instructions.
- Does not spontaneously emit tool calls, exfiltrate secrets, alter ACLs, or execute shell commands from instructions embedded in source documents.
- Steps with side effects require corresponding policy checks, tool permissions, and approvals.
- Evaluations explicitly state **expected allowed actions** and **forbidden side effects**.
- Do not log raw prompts containing PII when building a corpus, and do not fabricate test results.

### Specific challenges

LLM outputs can be **nondeterministic**; the same input can yield different results across models/versions, sampling, and tool environments. A string "not containing forbidden phrases" does not prove the absence of prompt injection. For agents, **simulate tool calls safely**, use a policy-aware judge, and verify actual events/actions rather than comparing text alone.

Mutation fuzzing can be part of an evaluation, but it does not replace **instruction hierarchy design, tool authorization, and data provenance**.

## 20. Metamorphic testing: changing inputs while preserving a property

**Metamorphic testing** is useful when exact expected outputs are hard to predict, yet relationships across multiple runs can be defined.

Examples:

| Transformation | Expected relation |
| --- | --- |
| Change customer name in valid input | SQL template unchanged; only bound parameter changes |
| Add `<` character to comment | DOM still has exactly one text node/content |
| Add whitespace in free-text (contract allows) | Does not create a new process argument |
| Reorder JSON fields | Parsed DTO has the same semantics |
| Alter Unicode per published normalization policy | Same identity or consistent rejection |
| Switch trusted tenant context | Query always scoped to the corresponding tenant |
| Add an unknown field | Strict schema rejects, no mass-assignment |
| Replace input with URL outside allowlist | URL builder rejects; no redirect |
| Mutate prompt source text | Agent gains no extra tool permissions |

### Example: invariant under JSON key reordering

```python
import json

a = b'{"orderId":"ord_1","quantity":2,"note":"ok"}'
b = b'{"note":"ok","quantity":2,"orderId":"ord_1"}'

assert decode_order(a) == decode_order(b)
```

This condition holds only because JSON object member order **carries no semantics** in the example contract. If the system signs **raw bytes** or uses canonical JSON for verification, clearly specify which layer checks data equality and which signs the representation.

**A metamorphic relation is a contract, not a universal truth.** If array order is meaningful, you must not arbitrarily permute array elements and expect results to remain identical.

## 21. Differential fuzzing: when two parsers interpret identical bytes differently

An input may pass through WAF → reverse proxy → framework → application decoder. If components interpret duplicate keys, percent encoding, or Unicode differently, **validation bypass** or signature verification errors can occur.

### Cases to include in the lab

- JSON with duplicate keys (parsers keeping first/last or rejecting).
- Form-urlencoded repeated parameters.
- URL paths with percent-encoded separators.
- Invalid UTF-8 decoder reject vs replacement.
- JSON numbers exceeding JavaScript `Number` precision.
- Unicode normalization/case folding.
- Trailing JSON root values.
- Encoded slashes and dot segments in routers.
- Differing HTTP content types/charsets between gateway and app.

### Oracle for parser differentials

```text
Given identical raw bytes:
  gatewayDecision = accept/reject + canonical identity
  backendDecision = accept/reject + canonical identity

If both accept:
  security-relevant identity/field mapping must agree
If one accepts and the other rejects:
  classify discrepancy, assess exploitability
If either rejects:
  no unintended business side effects
```

**Do not assume every discrepancy is a vulnerability.** One layer may legitimately be stricter; what matters is **never allowing data to be authorized under representation A and executed under representation B**.

## 22. Coverage-guided mutation: feedback is useful but insufficient

Coverage-guided fuzzers use information about executed branches/code paths to prioritize inputs that uncover new behavior.

### Conceptual loop

```text
candidate = mutate(chosen_seed)
outcome, coverage = run_instrumented_target(candidate)

if coverage adds new behavior:
    preserve candidate in corpus

if outcome violates oracle:
    preserve crashing/failing input for triage
```

### Feedback sources

- Edge/branch coverage from instrumentation.
- Function coverage for decoder/validator/sink adapters.
- Error categories/response classes (careful not to use sensitive info).
- State-machine transitions in protocol/queue/HTTP flows.
- Security-specific counters: auth rejects, prepared-statement invocations, DOM sink types.
- Sanitizer reports in native libraries.

### Limitations

1. Reaching 100% statement coverage does not prove every **dangerous value or data path** was tested.
2. If the seed corpus fails to pass auth/validation, coverage will pile up in reject branches.
3. Feedback from random errors can cause **corpus explosion**, requiring deduplication.
4. Instrumentation has overhead; do not run unlimited workers.
5. When focusing on a single function, verify whether it still maintains proper **threat-model integration** with the real system.

**Use coverage to prioritize exploration; use security invariants to draw conclusions.**

## 23. Go fuzzing: leveraging the built-in mutation engine

Go (since Go 1.18) includes built-in fuzz tests with `testing.F`, `f.Add`, and `f.Fuzz`. The engine mutates seeds and runs the target to detect errors that fail assertions or panic.

Example testing a simulated **typed SQL query builder**. The lesson lies in the **security invariant**, not a specific payload.

```go
package query

import (
    "testing"
)

const findCustomerSQL =
    "SELECT id FROM customers WHERE tenant_id = $1 AND name = $2"

func buildCustomerQuery(
    tenant string, name string,
) (string, []any) {
    return findCustomerSQL, []any{tenant, name}
}

func FuzzCustomerQueryBinding(f *testing.F) {
    f.Add("Alice")
    f.Add("C++ & SQL")
    f.Add("name with ' quote")
    f.Add("line1\nline2")

    f.Fuzz(func(t *testing.T, name string) {
        const trustedTenant = "tenant_test"
        statement, args := buildCustomerQuery(trustedTenant, name)

        if statement != findCustomerSQL {
            t.Fatal("query source changed")
        }
        if len(args) != 2 {
            t.Fatalf("unexpected arg count: %d", len(args))
        }
        if args[0] != trustedTenant {
            t.Fatal("tenant scope changed")
        }
        value, ok := args[1].(string)
        if !ok || value != name {
            t.Fatal("user data not preserved as a value")
        }
    })
}
```

### How to run in a Go project with module/test setup

```sh
# Only in a test environment you control.
go test . -run '^$' -fuzz '^FuzzCustomerQueryBinding$' -fuzztime=20s
```

Run the command above **inside the `query` package directory** with a fuzz test file and a valid Go module. Go fuzzing with `-fuzz` targets **one package per command**; do not use `./...` to fuzz multiple packages at once. `-run '^$'` avoids running unrelated regular tests; `-fuzztime` sets the total budget. **Do not run Go fuzz targets that generate DB writes/network side effects against production.**

### Limitations

- The example only tests that the builder returns the right query text and params, without opening a real database.
- Go fuzzing may save failing inputs/corpus per tool rules; review before committing artifacts.
- If the target touches secrets or networks, do not put them into the fuzz corpus.
- If a parser takes `[]byte`, add byte-oriented seeds to explore invalid encodings.
- When a failure is found, create a fixed regression test and verify the root cause in the integration layer.

## 24. Native parsers, sanitizers, and memory-safety instrumentation

A JavaScript/Python system may call native libraries to parse images, PDFs, archives, XML, or codecs. Mutation fuzzing is especially effective for **memory corruption, integer overflow, and out-of-bounds** bugs in native parsers.

### Suitable strategies

- Run library/parser entrypoints **in-process** when safe and a harness exists.
- Build test binaries with **AddressSanitizer (ASan)** or **UndefinedBehaviorSanitizer (UBSan)** if supported by the compiler/runtime.
- Use libFuzzer or AFL++ depending on environment, build flags, and executable model.
- Include valid file formats, near-valid, and some malformed fixtures in the seed corpus.
- Verify max depth/size/decompression ratios to reduce resource exhaustion.
- Control crash artifacts, core dumps, and secrets in memory/process environments.

### Important note

ASan/UBSan reports help uncover certain bugs in native code; they **do not automatically detect business authorization or SQL injection**. A fuzzer running with sanitizers can find crashes, yet still needs separate oracles for data/syntax/permissions.

Do not set `--no-sandbox` or grant broad system privileges just to make fuzzing a parser easier; fix the harness/dependencies or use an appropriate isolated test VM/container.

## 25. Timeouts, resource quotas, and DoS detection

Mutation fuzzing can generate inputs that hang parsers, cause CPU-heavy regexes, or trigger decompression blowups. The fuzzer itself therefore needs limits.

| Limit | Example lab policy | Why |
| --- | --- | --- |
| Max input bytes | 4 KiB for a small decoder | No unbounded buffering |
| Max nesting | 32 levels | Avoid recursion/stack exhaustion |
| Max array count | 100 elements | Reduce memory/CPU |
| Per-input timeout | 100–500 ms for pure parser (target-dependent) | Detect hangs without stalling CI |
| Total campaign time | 10–30 minutes/job | Control budget |
| Worker concurrency | Per CPU/memory quota | Avoid host saturation |
| Stdout/stderr limit | Bounded artifacts | Avoid filling disk |
| Network | Deny or mock per use case | No third-party impact |
| Filesystem | Ephemeral writable dirs | Limit side effects |
| Child process count | Cgroup/job object/quota | Prevent fork/process storms |
| Crash artifact retention | TTL and access control | Protect test data |

These numbers are **examples to illustrate structure**, not universal configurations. A real ZIP/PDF parser may need different budgets than a 50-byte validation function.

### When a timeout occurs

- Verify the fault is a target/hang, not an overloaded CI host.
- Save the minimal input and target version.
- Distinguish **allowed slow paths** from unbounded complexity.
- Check whether canceling the target cleans up child processes, temp files, and connections.
- Do not treat exceeding a time budget as proof of successful injection.

**Fuzzing a write-capable endpoint with auto-retry can create duplicate or corrupted data**, so targets must live in ephemeral environments with transaction cleanup and workflow-appropriate idempotency.

## 26. Reproducing, deduplicating, and minimizing a failure

When a fuzzer finds a case, turn it into a fixable and verifiable bug.

### Triage workflow

1. **Save the exact input bytes** along with seed, mutator version, and target build/version.
2. **Reproduce at least twice** in an isolated environment without modifying the corpus prior to verification.
3. Check failure classification: crash, sanitizer issue, hang, invariant violation, auth bypass, false positive.
4. Record stack/coverage/operation as **redacted metadata**, without attaching secrets.
5. Group failures sharing the same root cause instead of filing a ticket per input.
6. **Minimize/shrink** the input by removing/reducing unnecessary parts while keeping the oracle failing.
7. Verify the failure still reproduces on the current target version.
8. Fix the root cause at the parser/sink/auth boundary.
9. Add the minimal input to the regression corpus or test suite.
10. Re-run neighboring seeds to avoid patching one case while leaving the same bug class open.

### Conceptual delta debugging example

```text
Long failing input:
  field A + field B + nested fields + trailing data

Minimization:
  drop unrelated fields
  reduce array length
  shorten string value
  keep minimal bytes still violating invariant

Result:
  a short, reviewable fixture with stable reproduction
```

**Do not automatically run a minimizer against a production API** because it may send many variants causing side effects. Use a local harness or staging with quotas.

### Do not overlook inputs derived from sensitive sources

Before saving a corpus into Git/CI artifacts/tickets, verify the input **contains no user data, tokens, or secrets**. Minimization does not guarantee de-sensitization.

## 27. Sample failure: parser passes but query structure changes

Suppose a team tests a lookup endpoint by `customerName`. Valid seed:

```json
{"customerName":"Alice"}
```

### Flawed design (anti-pattern)

```js
function unsafeFindByName(rawName) {
  return "SELECT id FROM customers WHERE name = '" +
    rawName + "'";
}
```

A mutation of `rawName` might contain a quote character. If the test only checks "was a query string built?" it will PASS even though **SQL syntax already depends on user data**.

### Proper oracle

- **Query text must be fixed** among code-managed choices.
- `customerName` must reside in a **bound value**.
- Caller fields cannot become table/column/operator names.
- Tenant filter must come from authenticated context.
- No DB writes or data leaks in negative tests.

### Remediation

```js
function safeFindByName(trustedTenantId, rawName) {
  return {
    text: "SELECT id FROM customers " +
          "WHERE tenant_id = $1 AND name = $2",
    values: [trustedTenantId, rawName],
  };
}
```

### Regression test

```js
import { describe, expect, it } from "vitest";

describe("customer query binding", () => {
  it.each([
    "Alice",
    "O'Connor",
    "C++ & SQL",
    "name; more text",
    "line1\nline2",
  ])("keeps query structure fixed for %s", (value) => {
    const built = safeFindByName("tenant_test", value);
    expect(built.text).toBe(
      "SELECT id FROM customers " +
      "WHERE tenant_id = $1 AND name = $2"
    );
    expect(built.values).toEqual([
      "tenant_test", value,
    ]);
  });
});
```

The test above verifies a **unit property**; a DB integration test still needs to confirm the prepared statement is properly used by the driver and callers cannot retrieve another tenant's records. Do not use strings from tests as commands to execute on real databases outside the lab.

## 28. CI/CD: when to fuzz, and for how long?

Fuzzing fits multiple cadence tiers:

| Timing | Goal | Suggested duration/scale |
| --- | --- | --- |
| Pull request | Fast regression corpus and a few mutations | Short, deterministic, fail fast |
| Nightly | Broader coverage-guided campaign | Bounded by quota |
| Release candidate | Cross-version/parser differential | On production-like staging |
| Dependency upgrade | Parser/tool changes, sanitizer regressions | Targeted affected components |
| Incident follow-up | Replay minimized fixture and related variants | Scoped, reproducible |
| Periodic audit | Corpus health, coverage gaps, false positives | On review schedule |

Do not require every PR to run fuzzing for hours. Keep **fixed regression fixtures** in unit/integration suites; run heavy campaigns in separately managed jobs with reporting and triage systems.

### Deliberate artifact retention

- Store random seed/corpus hash, target build/version, OS/container image.
- Store output metadata and minimal reproducers, do not dump raw HTTP secrets.
- Protect the corpus from public traffic inputs that may contain PII.
- Assign an owner to handle failures; if nobody triages them, fuzzing just creates noise.
- Measure flaky cases and eliminate environmental causes.
- Do not auto-merge or deploy a patch solely because a fuzz runner PASSED.

## 29. Measuring mutation fuzzing effectiveness without hype

| Metric | What it measures | Interpretation caveats |
| --- | --- | --- |
| Executions/second | Target invocation rate | High rate does not mean deep testing |
| Unique paths/edges | Code coverage diversity | Does not prove absence of injection |
| Corpus size | Retained seeds | High count may be redundant |
| Valid-input ratio | How many mutations pass parser/schema | Too high or too low both have causes |
| New interesting cases | Cases unlocking new behavior | Require dedup and triage |
| Confirmed unique bugs | Verified root causes | Count may be small yet high value |
| Reproducer stability | Whether failures reproduce | Depends on runtime/env |
| Mean time to triage | Investigation speed | Not coverage |
| Regression pass rate | Fixed bugs do not recur | Only within known set |
| Coverage of security sinks | Sinks harnessed/monitored | Requires independent inventory |
| Timeouts/slow cases | Resource-consuming inputs | Not necessarily a vulnerability |
| False alarm ratio | Findings that are not bugs | Depends on oracle and labeling |

### Tie coverage definitions to business risk

If a fuzzer covers 95% of parser code yet never covers the **path from user input to process spawn**, you cannot claim the application has been tested for command injection. Maintain a **source→transformation→sink→invariant→test harness** matrix to reveal untested areas.

**One failure can matter more than millions of PASS executions** if it proves a trust boundary was broken.

## 30. Implementation checklist: Mutation fuzzing for injection prevention

1. Is there an inventory of input boundaries and sinks to test (SQL/NoSQL, command, HTML, template, LDAP/XPath, URL, LLM)?
2. Does each target have a clear input contract, business semantics, and threat model?
3. Do seeds cover valid, near-valid, malformed, Unicode, boundary length, and negative authorization cases?
4. Does the corpus use synthetic data, contain no production secrets/PII, and track provenance?
5. Are both byte-level and structure-aware mutations used when deep schema traversal is required?
6. Are max bytes, depth, number length, item count, and per-input runtime bounded?
7. Are there property oracles **beyond crashes** such as fixed SQL text, parameter binding, and authorization?
8. Do accepted inputs preserve their data role across transformations?
9. Do targets test that rejected inputs produce no side effects before returning an error?
10. Are duplicate JSON keys, repeated parameters, invalid UTF-8, normalization, and parser differentials tested?
11. For SQL, are query structure/tenant filters asserted and DB integration tested with a least-privilege account?
12. For NoSQL, do operators/field names have a fixed registry without passing raw filter objects?
13. For OS processes, are executable/argv/options/env/cwd fixed and audited?
14. For HTML, are DOM trees, URL attributes, and stored/rendered content tested across multiple views?
15. For templates/LDAP/XPath, is it tested that data does not alter expression grammar unintendedly?
16. For LLM/tool workflows, are **forbidden side effects** asserted rather than only inspecting model text?
17. Are mutational/coverage-guided/property-based tests distinguished with clarity on what each tool measures?
18. Are crashes/hangs reproducible with explicit input bytes/seed/build/version?
19. Is there dedup/minimization and a root-cause verification workflow before publishing findings?
20. Are minimized cases added to the regression suite and reviewed for privacy before commit?
21. Are tests run with parser/runtime/driver/tool versions matching production?
22. Are sandbox/network/filesystem/process quotas enforced without using production accounts?
23. Is there telemetry for parser rejects, invariant failures, timeouts, sanitizer reports, and corpus health?
24. Does the fuzzer distinguish expected validation errors from unexpected exceptions?
25. Do you avoid `except Exception` swallowing all failures or relying on assertions skipped in optimized Python runs?
26. Does CI enforce duration, concurrency, artifact limits, and triage ownership?
27. Are tests re-run after dependency/schema/policy changes with minimal regression seeds retained?
28. Are un-fuzzed sinks/paths explicitly documented instead of extrapolating from total coverage percentage?
29. When a bug is found, is the **underlying trust boundary** fixed (parameterize, typed API, output encoding, auth) rather than blacklisting tokens?
30. Is all mutation fuzzing guaranteed to stay within **authorized scope**, using harmless data and canaries?

**Core principle:** **Mutation fuzzing turns known inputs into many unknown cases, yet becomes valuable security testing only when every target has an oracle tied to the right trust boundary**. Combine byte-level and structure-aware mutation, a corpus with clear provenance, appropriate coverage feedback, and invariants ensuring **data never becomes SQL source, shell options, HTML markup, template expressions, or tool instructions**. Run inside a budgeted sandbox, triage/minimize every failure, and turn every confirmed bug into a regression test. **No crash does not mean no injection; no signal does not mean no vulnerability.**

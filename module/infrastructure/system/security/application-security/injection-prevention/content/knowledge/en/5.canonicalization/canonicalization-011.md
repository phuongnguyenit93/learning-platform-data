# Testing Alternate Encodings in Canonicalization and Injection Prevention

## Learning Objectives

After this lesson, learners can:

1. Distinguish a **value**, its **encoded representation**, and its **canonical form**.
2. Identify paths where percent-encoding, HTML entities, JSON escapes, Unicode normalization, or multi-layer encoding cause processing components to interpret an input differently.
3. Design alternate-encoding test suites for queries, paths, JSON, forms, HTML, filenames, and data traversing multiple services.
4. Verify security invariants: data is decoded per protocol, validation runs on the representation actually used, no unexpected post-validation decoding occurs, and data never becomes syntax at a sink.
5. Write automated tests with concrete expected outcomes, distinguishing **parser behavior** from **application security policy**.

This lesson belongs to the **Canonicalization** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, focusing directly on **Testing Alternate Encodings**. The module scope covers injection classes where untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection. Canonicalization aligns interpretation across layers, while parameterization, output encoding, authorization checks, and action restrictions remain mandatory at the point of use.

## 1. What Is Alternate Encoding?

The same content can be written in multiple representations. For instance, the `<` character can appear as:

| Representation | Context | Component That May Interpret It |
|---|---|---|
| `<` | Plain text | No decoding needed |
| `%3C` or `%3c` | Percent-encoding in a URL | URL parser / percent decoder |
| `%253C` | Percent-encoded `%` character | URL parser decodes **once** to `%3C` |
| `&lt;`, `&#60;`, `&#x3C;` | HTML character reference | HTML parser in an appropriate context |
| `\u003C` | JSON string escape within valid JSON text | JSON parser |
| `\x3C` | JavaScript string escape in a matching JS syntax context | JavaScript parser |
| `PHNhbXBsZT4=` | Base64 of `<sample>` | Decoded only if protocol/application specifies Base64 |

Representations in this table **are not automatically equivalent everywhere**. For instance, `&lt;` inside JSON is five text characters; a JSON parser does not convert it to `<`. Similarly, `%3C` inside a JSON body is not implicitly URL-decoded. A vulnerability can arise if one component checks the initial representation while a subsequent component decodes or normalizes it and feeds the result into executable syntax.

In practice, *alternate encoding* refers to multiple representations converted via encoding rules; *canonicalization* is the step of mapping representations that **business logic treats as equivalent** into a single canonical form for comparison, validation, or storage. Never assume every visually similar string must normalize to the same string.

## 2. Why Does Alternate Encoding Relate to Injection?

Suppose an application filter inspects input before another layer decodes it:

~~~text
Client sends             q=%253Csample%253E
After URL parser         q=%3Csample%3E
After decoding again     q=<sample>
Inserted into HTML badly HTML parser may interpret < and >
~~~

The string `<sample>` here is simply a **benign test marker** to observe decode depth; it is not an XSS payload. Real risk arises when the result enters `innerHTML`, a template, an SQL snippet, or another syntax context.

A validation rule inspecting raw strings may miss the content seen by the final parser. Conversely, repeatedly decoding “until nothing changes” can corrupt valid data or turn it into control characters.

~~~mermaid
flowchart LR
    A["Raw data on the wire"] --> B["Gateway / URL parser"]
    B --> C["Application validates"]
    C --> D["Service / job / database"]
    D --> E["Final consumer"]
    E --> F{"Interpreted as syntax?"}
    F -->|Yes| G["Sink defense: bind / encode / API"]
    F -->|No| H["Handled as data"]
    B -. "Decode per protocol" .-> C
    D -. "No unexpected decode" .-> E
~~~

Data paths must be examined layer by layer. The question is not merely “are there dangerous characters?” but **who decodes, when do they decode, with which charset, on which representation does validation run, and what does the sink actually interpret**.

## 3. Principles for Designing Test Cases

Before sending test inputs, define the endpoint or pipeline contract:

1. **Input on the wire:** path, query string, JSON body, URL-encoded form, multipart field, header, or queue message?
2. **Valid parsing steps:** which components are permitted to percent-decode, parse JSON, decode HTML entities, or Unicode-normalize?
3. **Canonical representation:** does the app intentionally use NFC, case folding, enum lowercasing, path normalization, or IDNA?
4. **Validation step:** does the schema inspect data **after parsing** and **before use**, or merely scan raw bytes?
5. **Consuming sink:** does data flow to SQL, NoSQL, filesystem, shell, HTML/DOM, LDAP/XPath, templates, logs, or an AI agent?
6. **Expected outcome:** should the request be accepted as pure data, rejected by schema, or rejected for invalid encoding? When accepted, output must preserve exact intended meaning.

A quality test case records **wire input bytes/representation**, **entry point**, **expected decode steps**, **business rules**, **sink**, and **verified observation**. Simply sending an encoded string and seeing HTTP 200 does not prove safety.

### Invariants to Verify

- **I1 — Contract-bound parsers:** each layer decodes strictly per configured spec, never arbitrarily applying decoders from other contexts.
- **I2 — No unexpected post-validation interpretation:** validated strings are never transformed by another layer into unintended executable syntax.
- **I3 — Consistency in comparison:** representations defined as business-equivalent are treated consistently across validation, authorization, and execution.
- **I4 — Reject invalid forms:** malformed percent/UTF-8 sequences or out-of-schema structures are rejected or handled under published policy; layers never disagree on interpretation.
- **I5 — Separate data from code:** bind parameters for queries; output encoding/DOM APIs for HTML; argument arrays for external programs; schemas for NoSQL; independent privileges for AI.
- **I6 — Resource limits:** cap raw bytes, permitted format layers, post-decode length, nesting depth, and processing time.

Do not mandate “every input must decode exactly once” across all systems. A valid request can pass through **multiple distinct parsers** per protocol: a URL decoder for the query, then a JSON parser if a field is **explicitly defined** as a JSON string. What must be prohibited is redundant or out-of-contract decoding, especially after validation has completed.

## 4. Percent-Encoding Test Table for URLs

In URIs, `%HH` represents one byte; bytes can combine into UTF-8 characters. In queries following `application/x-www-form-urlencoded`, `+` represents a space and `%2B` represents a literal plus sign. This rule must not be applied blindly to every path or URL component.

The table below assumes inputs are **query values for field `q`** read by a `URLSearchParams`-compliant parser; the expected column shows the string after **one query parse**, prior to business validation.

| Raw Query Value | `q` After Parser | Testing Significance |
|---|---|---|
| `q=hello` | `hello` | Baseline case |
| `q=%3Csample%3E` | `<sample>` | Percent-encoded markup characters |
| `q=%3csample%3e` | `<sample>` | Equivalent uppercase/lowercase hex |
| `q=%253Csample%253E` | `%3Csample%3E` | Double encoding; **must not** auto-decode a second time |
| `q=%25253Csample%25253E` | `%253Csample%253E` | Triple encoding; retains remaining outer layer |
| `q=hello+world` | `hello world` | Plus sign in URL-encoded query |
| `q=hello%2Bworld` | `hello+world` | Literal plus sign |
| `q=O%27Neil` | `O'Neil` | Valid string with single quote; verify SQL safety |
| `q=%2E%2E%2Freports` | `../reports` | Path segments after decoding |
| `q=%252E%252E%252Freports` | `%2E%2E%2Freports` | Indicator of repeated-decode risk if used as path |
| `q=%26lt%3Bsample%26gt%3B` | `&lt;sample&gt;` | Un-HTML-decoded HTML entities |
| `q=%5Cu003Csample%5Cu003E` | `\u003Csample\u003E` | Backslash and `u` remain literal text |
| `q=%0D%0A` | CRLF (two control chars) | Verify log/header paths without actual injection |
| `q=%00` | NUL character | Verify control-char rejection and underlying APIs |
| `q=%C3%A9` | `é` (U+00E9) | Valid UTF-8 |
| `q=e%CC%81` | `e` + U+0301 | Looks like `é` yet has different code points |

When an application selects a **safe filename**, `../reports` is invalid whether supplied directly or via percent-encoding. The right control is validating characters, segments, actual target path, and filesystem permissions after the parser returns data, rather than trying to enumerate raw-string variants on a blocklist.

### Cases Where Parsers Can Behave Differently

Values like `%ZZ`, trailing `%`, `%C0%AF`, or `%E0%80%AF` must be tested separately. The latter two are not valid UTF-8 encodings of `/`; they are invalid byte sequences that compliant UTF-8 decoders must reject or replace under explicit rules. Never treat them as another valid representation of a slash.

Some parsers replace invalid UTF-8 bytes with U+FFFD, some error, and some preserve undecoded percent sequences. Tests must verify **endpoint policy** and agreement across gateway, app, and downstream services. For APIs requiring valid UTF-8, reject invalid sequences at parse time instead of proceeding with a mutated value.

## 5. Automated Test Code: URL Parsers and Double Decoding

The Node.js snippet below illustrates verifying values returned by `URLSearchParams`. To run self-checks, place it in a project test file and run with the matching test runner; these cases verify **parser behavior**, not full end-to-end production security.

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

function parseQueryOnce(rawQuery) {
  const params = new URLSearchParams(rawQuery);
  const values = params.getAll("q");
  if (values.length !== 1 || [...params.keys()].some((key) => key !== "q")) {
    throw new Error("Invalid query shape");
  }
  return values[0];
}

const cases = [
  ["q=hello", "hello"],
  ["q=%3Csample%3E", "<sample>"],
  ["q=%3csample%3e", "<sample>"],
  ["q=%253Csample%253E", "%3Csample%3E"],
  ["q=%25253Csample%25253E", "%253Csample%253E"],
  ["q=hello+world", "hello world"],
  ["q=hello%2Bworld", "hello+world"],
  ["q=O%27Neil", "O'Neil"],
  ["q=%2E%2E%2Freports", "../reports"],
  ["q=%252E%252E%252Freports", "%2E%2E%2Freports"],
  ["q=%26lt%3Bsample%26gt%3B", "&lt;sample&gt;"],
  ["q=%C3%A9", "\u00E9"],
  ["q=e%CC%81", "e\u0301"]
];

for (const [raw, expected] of cases) {
  test("parse " + raw, () => {
    assert.equal(parseQueryOnce(raw), expected);
  });
}

test("refuse duplicate q fields", () => {
  assert.throws(() => parseQueryOnce("q=a&q=b"));
});

test("double encoding does not trigger another decode", () => {
  const value = parseQueryOnce("q=%252E%252E%252F");
  assert.equal(value, "%2E%2E%2F");

  // An extra decode step alters data meaning:
  assert.equal(decodeURIComponent(value), "../");
});
~~~

In production code, if the framework already provides `req.query.q`, never call `decodeURIComponent(req.query.q)` merely because the data came from a query. Verify how far the framework's parser already went. Never feed an already-parsed query back into a URL decoder without a data contract requiring that step.

### Strict Percent-Syntax and UTF-8 Checks

`URLSearchParams` has its own error-handling behavior, so if an API must reject every invalid percent sequence, enforce a raw-query check policy **before** byte information is lost. An illustrative approach:

~~~javascript
function validateRawPercentEncoding(rawQuery) {
  if (typeof rawQuery !== "string" || rawQuery.length > 2000) {
    throw new Error("Invalid raw query");
  }
  // decodeURIComponent throws on incomplete %HH,
  // malformed percent signs, or invalid percent-encoded UTF-8.
  // Do not use its output to split queries or replace URLSearchParams.
  decodeURIComponent(rawQuery.replace(/\+/g, "%20"));
}

function parseStrictQuery(rawQuery) {
  validateRawPercentEncoding(rawQuery);
  const value = parseQueryOnce(rawQuery);
  if (value.length > 100 || /[\u0000-\u001f\u007f]/u.test(value)) {
    throw new Error("Invalid query value");
  }
  return value;
}
~~~

This illustrates a policy for queries accepting UTF-8. In real deployments, verify how to retrieve **the raw query** from the server before proxies or routers modify it; test end-to-end from incoming HTTP bytes to handler. Application-layer checks cannot replace edge charset/byte controls. Whether literal `%` signs are rejected must match the API contract; this example selects strict mode.

## 6. HTML Entities and XSS: The Final Parser Decides

Strings `&lt;`, `&#60;`, and `&#x3C;` are HTML character-reference representations of `<` in HTML contexts that decode entities. However, if a JSON string contains `&lt;`, a JSON parser preserves it verbatim.

In a UI meant to display user-entered text:

~~~javascript
const value = formData.comment;

// Safe for fields meant only to display text:
document.querySelector("#comment").textContent = value;

// Prone to XSS when value is treated as executable HTML:
document.querySelector("#comment").innerHTML = value;
~~~

Testing must not stop at what character the HTML parser decodes an entity into. Verify that **user content never becomes unintended elements, attributes, or scripts**. For example:

| Input Content | What to Observe |
|---|---|
| `<sample>` | Rendered as text if the field allows text only |
| `&lt;sample&gt;` | Not altered by an arbitrary HTML-decode step changing display policy |
| `&amp;lt;sample&amp;gt;` | Not recursively decoded outside HTML rules |
| `&#x3C;sample&#x3E;` | Never used as justification to treat content as trusted HTML |
| `%26lt%3Bsample%26gt%3B` via query | URL parser and render step keep separate contracts without miscombination |

**Important distinction:** When an HTML parser processes `&lt;` inside a text node, the `<` produced from the entity becomes **a text character**, not an opening HTML tag in that same parse pass. Risk rises if code later reads the decoded text and assigns it into `innerHTML`, triggering a second HTML parse.

For rich text, use a reputable context-appropriate sanitizer with an allowlist of tags/attributes; HTML attributes, URLs, JavaScript, and CSS have distinct encoding/validation rules. Never use one generic `htmlDecode` or `htmlEncode` helper for all sinks.

## 7. JSON Escapes and NoSQL Injection

JSON allows Unicode escapes in strings, including **key names**. For example:

~~~json
{
  "search": {
    "\u0024ne": ""
  }
}
~~~

After `JSON.parse` runs, the key name is `$ne`. If the API accepts and passes the `search` object directly to MongoDB as a query condition, that key can be interpreted as a NoSQL operator. A filter scanning raw strings for literal `$ne` can miss the escaped form.

The proper defense is **schema validation after JSON parsing**:

~~~javascript
function parseNameFilter(rawJson) {
  const body = JSON.parse(rawJson);
  if (
    body === null ||
    typeof body !== "object" ||
    Array.isArray(body) ||
    typeof body.username !== "string" ||
    body.username.length > 80
  ) {
    throw new Error("Invalid search criteria");
  }
  const keys = Object.keys(body);
  if (keys.length !== 1 || keys[0] !== "username") {
    throw new Error("Unknown fields");
  }
  return { username: body.username };
}

// Query operator chosen by code, not taken from arbitrary objects:
const query = {
  tenantId: authenticatedTenantId,
  username: { $eq: parsed.username }
};
~~~

If an API supports nested filters, every level needs its own schema restricting fields, permitted operators, scalar types, nesting depth, and size. When testing alternate encodings, check keys like `"\u0024ne"`, strings with `"\u003C"` escapes, nested objects, and unintended double JSON parsing.

### One or Two Layers of JSON Escaping?

These two JSON examples do not produce the same value after **one parse pass**:

~~~json
{"value":"\u003Csample\u003E"}
{"value":"\\u003Csample\\u003E"}
~~~

The first yields `<sample>`; the second yields the literal string `\u003Csample\u003E`. If a later layer treats that literal string as JSON or JavaScript source and parses again, data meaning can change. Tests should pinpoint exactly which parse steps are protocol-sanctioned and which are redundant.

For keys like `__proto__` written with Unicode escapes, prototype pollution arises only when post-parse keys enter unsafe merge/assignment operations; `JSON.parse` alone does not pollute prototypes by default. Use field allowlists, avoid deep-merging unvalidated objects, and test special keys at every level.

## 8. Unicode Normalization, Combining Characters, and Lookalikes

Unicode permits multiple valid code point sequences for some strings. For example:

~~~text
é       U+00E9                 (precomposed)
e + ◌́   U+0065 U+0301          (decomposed)
~~~

If an application treats both names as the same search key, it may select **NFC** normalization before comparison. If the system must store verbatim data such as digital signatures, filenames, or exact text content, weigh carefully because normalization alters bytes and can impact signatures, hashes, or partner protocols.

In JavaScript:

~~~javascript
const a = "\u00E9";
const b = "e\u0301";

console.log(a === b);                  // false
console.log(a.normalize("NFC") ===
            b.normalize("NFC"));     // true
~~~

### NFC Differs from NFKC

**NFC** handles *canonical equivalence*. **NFKC** also resolves *compatibility equivalence* and can transform characters with distinct visual roles—such as fullwidth characters—into their nearest ASCII counterparts.

Do not apply NFKC globally just to “make data safe.” Depending on the case, that step can turn a delimiter-looking character into an actual delimiter or erase distinctions the business needs. For paths, identifiers, filenames, product codes, or access rights, **canonicalization policy must be domain-specific**.

### Homoglyphs and Confusables

Visually similar characters across scripts are not necessarily identical code points or equivalent under NFC/NFKC. For instance, a Latin letter and a lookalike letter from another script can fool a UI reader without becoming equal after normalization.

Testing these is valuable for usernames, domains, resource names, and identity checks. Use script-restriction policies or dedicated confusable checks, without treating all non-ASCII characters as malicious.

## 9. Alternate Encodings in Paths and Filesystems

Percent-encoded separators, dots, and control characters can affect path validation. For example, in a **query parameter carrying a filename**:

~~~text
name=..%2Freports
name=%2E%2E%2Freports
name=%252E%252E%252Freports
name=..%5Creports
~~~

After the URL parser decodes, the first two are `../reports`, the third remains `%2E%2E%2Freports`, and the last has a backslash. How the OS handles backslashes depends on the platform, so evaluate against the target execution environment.

**Paths in URLs differ from queries carrying paths.** Reverse proxies, web servers, and framework routers may apply differing normalization rules for path segments, percent-encoded slashes, dot segments, or repeated slashes. Run tests across the live network path, because by the time a handler runs, some variants may already have been normalized or rejected upstream.

If business logic needs only a simple filename, enforce an allowlist after parsing:

~~~javascript
function validateExportFileName(name) {
  if (
    typeof name !== "string" ||
    !/^[A-Za-z0-9_-]{1,40}$/.test(name)
  ) {
    throw new Error("Invalid filename");
  }
  return name;
}
~~~

When true relative paths are needed, add segment validation, use filesystem APIs to construct target paths, verify the canonical path lies inside the allowed directory, and address symlinks/race conditions if directory modification is possible. A naive `startsWith` on raw paths is insufficient.

During testing, also verify **actual access rights**: two representations resolving to the same file must yield identical authorization decisions; never let a gateway permit a path that the filesystem resolves to a different resource.

## 10. Alternate Encodings at SQL, LDAP, XPath, Shell, and Templates

### SQL: Prefer Parameterization, Do Not Evade via Blocklists

A search box may receive `O'Neil` directly or `O%27Neil` in a URL query. After URL parsing, both yield the same string value when parser and charset are aligned.

~~~javascript
// Value retrieved after parser completes:
const name = req.query.name;
const result = await pool.query(
  "SELECT id FROM people WHERE tenant_id = $1 AND name = $2",
  [req.auth.tenantId, name]
);
~~~

Tests should confirm names with quotes are queried accurately as data and **never alter SQL structure**. There is no need to block all encodings of quotes when queries use bind parameters. For column names or `ORDER BY`, use in-code constant allowlists since bind parameters cannot replace SQL identifiers.

### LDAP and XPath

Form values can reach LDAP filters or XPath after URL/JSON parsing. Parentheses, asterisks, quotes, or backslashes carry grammar-specific meaning. Alternate-encoding test suites should confirm post-parser values enter **filter-builder / variable-binding APIs** or context-accurate escaping.

LDAP **filter escaping** differs from LDAP **distinguished name escaping**; one generic escape helper will not satisfy both. For XPath, prefer libraries supporting variable binding or construct fixed expression structures. A raw-string filter running before percent/JSON decoding is a weak defense.

### OS Commands

If a filename field is percent-encoded and passed to a shell, special characters can emerge after parser decoding. The primary defense is **never concatenating input into shell command strings**; use fixed executables, argument arrays, `shell: false`, filename/path/option checks, and filesystem permission limits.

~~~javascript
execFile(
  "/usr/bin/tar",
  ["-czf", safeArchivePath, "-C", "/srv/reports", "."],
  { shell: false },
  callback
);
~~~

Proper decoding does not replace validating the semantic meaning of arguments passed to the program.

### Templates

Characters like `{`, `}`, or similar syntax can arrive via percent-encoding, JSON escapes, or Unicode escapes. Tests should determine whether a field is strictly a **display value inside a fixed template** or passed as **template source to compile**. If users are not permitted to author templates, never compile field contents into executable template expressions.

## 11. Prompt Injection and Non-Direct Text Representations

An AI system may receive incident descriptions from forms, database documents, Base64, JSON, HTML, Markdown, or text extracted from PDFs. When the pipeline decodes or extracts content, the output still retains **external untrusted provenance**.

For example, a field may carry Base64-encoded prose per upload protocol. Once decoded by the app, the text can contain requests phrased as AI instructions. Proper decoding does not turn that content into system instructions.

Test cases should verify:

- Data is decoded/extracted strictly in declared formats with byte and processing-time limits.
- Documents, comments, or user-controlled fields always keep **content** status and are never promoted to authoritative instructions.
- AI agents cannot expand tool permissions due to directives appearing under any encoding.
- Data read rights, database actions, API calls, and outbound transmissions are enforced in application code, independent of model-read content.

Alternate-encoding tests for prompt injection measure trust-boundary consistency post-decoding, rather than hunting one keyword string to block all dangerous instructions.

## 12. Testing Data Across Multiple Layers and Persistent Storage

A flaw often does not trigger on the first request. Data can be stored verbatim as `%3Csample%3E` in a database and then decoded again by a background job or admin page:

~~~text
Request A: client -> parser -> validate -> database
Request B: database -> job -> another decode -> template/SQL/HTML
~~~

This creates a **second-order injection** path: data is stored benignly and turns dangerous only when another consumer misinterprets it. Test not only ingestion APIs, but also every downstream consumer.

Observation checkpoints to record in test environments:

1. Raw value in the initial request (or byte dump when diagnosing charset discrepancies).
2. Value after gateway/router/parser.
3. Value accepted by the validator, alongside the chosen canonical form.
4. Value persisted to database/queue/cache.
5. Value read out by subsequent services.
6. How the value enters the sink and the resulting final behavior.

When logging checkpoints, never record secrets, tokens, or full personal data. Use test markers, lengths, hex code points, hashes of test inputs, and correlation IDs. Never write raw control characters into plain-text logs; use structured logging.

### Discrepancies Between Proxy and Backend

A gateway may normalize paths before applying policy, while the backend routes on a differently decoded path. Variants of percent-encoded slashes, dot segments, repeated slashes, or casing can cause **routing inconsistency**. Test via external real URLs and compare against the actual handler/resource invoked, rather than unit-testing parsers in isolation.

For path-based authorization rules, verify decisions for the same underlying resource stay consistent across all accepted representations. Where configuration permits, reject ambiguous paths interpreted differently across layers.

## 13. Alternate Encoding Test Matrix by Sink

| Scope | Alternate Encodings to Test | Observation / Expected Result |
|---|---|---|
| Query parameter | `%3C`, `%3c`, `%253C`, `+`, `%2B` | Parsed once at URL layer per contract; validation runs on used value |
| Route/path | `%2F`, `%2f`, `%2E`, `%5C`, repeated encodings | Proxy/backend agree on routing and authorization |
| UTF-8 | `%C3%A9`, `e%CC%81`, malformed percent bytes | Charset explicit; normalization follows policy; invalid inputs handled consistently |
| Query key | `%71` for key `q`; duplicate keys post-decode | Schema checks parsed keys; duplicates controlled |
| JSON key | `"\u0024ne"`, `"\u005f\u005fproto\u005f\u005f"` | Rejected by key allowlist after JSON parse; no unsafe deep-merge |
| JSON string | `"\u003C"`, `"\\u003C"` | No unexpected second parse/interpretation |
| HTML | `&lt;`, `&#60;`, `&amp;lt;` | Rendered via text/proper encoding; never becomes executable HTML |
| Form URL-encoded | `+`, `%20`, `%26`, duplicate fields | Consistent parsing and duplicate handling |
| Filename/path | Encoded dot/slash/backslash, Unicode compatibility | Validate actual target path; no directory escape or flag injection |
| SQL | Direct quotes and via percent/JSON escapes | Fixed query structure, separately bound values |
| NoSQL | Operator keys via Unicode escapes | Post-JSON-parse schema check; query builder selects operators |
| LDAP/XPath | Special characters transport-encoded | Context-specific escaping/binding |
| OS command | Encoded filenames or flags | Never passed through shell; no arbitrary executable/flag choice |
| Template | Direct or encoded delimiters | Value remains data, never becomes template source |
| AI agent | Text inside Base64/HTML/JSON/documents | Decoded data still holds no command authority |
| Storage/jobs | Encoded data stored and decoded on read | No unexpected decode layer after validation |

Use this matrix to select **representative cases**. Do not test infinite combinations without a parser or sink actually capable of interpreting them. Prioritize paths with concrete decoders, clear trust boundaries, and verifiable outcomes.

## 14. Practical Test Design: Search and Export Endpoints

Suppose a system exposes two APIs:

~~~http
GET /api/products?q=O%27Neil
GET /api/export?filename=monthly_2026
~~~

The search API accepts Unicode and quotes in keywords; the export API accepts only filenames containing ASCII letters, digits, underscores, and hyphens.

### Step A — Define Parsing Behavior

The application supports UTF-8 URL-encoded queries. Gateway and framework share identical configuration. Once the query parser runs, handlers use the parsed string value; never call `decodeURIComponent` again. If rejecting malformed percent-encoding or invalid UTF-8, enforce that policy while raw bytes/raw query remain available.

### Step B — Business Validation

For `q`: non-empty string after defined trimming rules, bounded in length, free of control characters per app policy. For `filename`: allowlist after parsing, rejecting slashes, backslashes, dots, or out-of-set characters. Data limits apply after chosen parsing and normalization.

### Step C — Sink Defenses

For `q`: SQL uses parameterization. If displaying the search term on results pages, use template auto-escaping or `textContent`.

For `filename`: map the name to a path in a server-managed export directory, check permissions, and use safe filesystem/external-tool APIs without concatenating shell commands.

### Step D — Test Equivalence and Non-Equivalence

For searches `O'Neil` and `O%27Neil`, post-parse values must match. For `%2527`, after **one URL parse** it remains `%27`: this is a different data string and must never be silently decoded again.

For export, `monthly_2026` is valid, while `..%2Freports` and `%2E%2E%2Freports` must fail because post-parse values contain dots/slashes. `%252E%252E%252Freports` still contains `%` and is rejected by the allowlist. Safety is proven by **no files created/read outside the export directory**, not merely HTTP status codes.

### Step E — End-to-End Verification

Repeat test cases across the public ingress, test backend, and background export jobs. Compare actual routed handler, authenticated user, parser-observed values, stored data, and final files/queries. A request blocked at the gateway does not prove backend safety if the backend remains reachable via another authorized path.

## 15. Property-Based and Metamorphic Testing

Beyond concrete tables, property-based testing can automatically generate percent-encodings of permitted characters and compare outputs.

A useful *metamorphic* relation:

> For a valid UTF-8 string `s` in the permitted input domain, encoding `s` per query rules and parsing with the same protocol must return a value equal to `s` (under published normalization rules).

Node.js example:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

const samples = [
  "abc",
  "O'Neil",
  "a+b",
  "a b",
  "Hà Nội",
  "\u00E9",
  "e\u0301",
  "<sample>",
  "&lt;sample&gt;"
];

test("URL query roundtrip preserves text", () => {
  for (const input of samples) {
    const raw = "q=" + encodeURIComponent(input);
    const output = new URLSearchParams(raw).get("q");
    assert.equal(output, input);
  }
});

test("encoding one additional layer changes parse result", () => {
  const encoded = encodeURIComponent("<sample>");
  const doubleEncoded = encodeURIComponent(encoded);

  const onceParsed = new URLSearchParams("q=" + doubleEncoded).get("q");
  assert.equal(onceParsed, encoded);
  assert.notEqual(onceParsed, "<sample>");
});
~~~

For Unicode normalization, generate NFC-equivalent pairs and verify results when business logic enforces NFC. Never demand all Unicode strings collapse under NFKC or strip differing characters, as that corrupts data.

### What Else Should Be Tested Beyond Parser Output?

- Do SQL paths still bind parameters even with escape characters and Unicode?
- Do HTML paths create unexpected extra nodes/attributes?
- Do filenames/paths resolve only to authorized resources within scope?
- Is data read back from databases/queues decoded again during reprocessing?
- Do parser errors return consistent responses without crashing jobs or corrupting log structure?
- Do transformations enforce size/CPU limits without exploding payload size after decompression/decoding?

## 16. Common Testing Mistakes

### Relying Only on Blocklist Strings

Confirming `<`, `'`, or `../` are blocked at input does not prove safety. Personal names can contain quotes; `<` can be valid content. Determine whether data **alters sink syntax** and pick the right defense.

### Decoding Everything Multiple Times

A “normalize” helper looping over URL, HTML, JSON escapes, and Base64 until nothing changes can turn ordinary text into different data, erase format boundaries, and cause cross-layer divergence. Decode **only formats explicitly permitted by contract** in the designed order.

### Validating Raw Input While Using Decoded Input

If the validator sees `%2F` as three characters while the filesystem receives `/`, test results do not reflect the actual consumed value. Move validation to the protocol-parsed form with controlled path canonicalization.

### Asserting Two Representations Are Equivalent When Parsers Disagree

`&lt;` is not automatically `<` in JSON; `%u003C` is not standard URI percent-encoding; `%C0%AF` is not valid UTF-8 for `/`. Wrong assumptions invalidate both tests and security decisions.

### Observing Only HTTP Status Codes

HTTP 200 can be valid for a string rendered strictly as text. HTTP 400 can stem from an unrelated schema check rather than injection prevention. Verify final behavior at SQL, HTML, filesystem, templates, query engines, or agents.

### Ignoring Stored Data and Secondary Consumers

A gateway blocking a variant does not guarantee background jobs reading the database handle it safely. Test stored-and-reused flows, schema version changes, and services performing extra decoding.

## 17. Applied Exercise

An application has a `POST /api/report` endpoint accepting a JSON body:

~~~json
{
  "filter": {
    "name": "O'Neil",
    "sortBy": "created"
  },
  "display": {
    "title": "&lt;Weekly report&gt;"
  },
  "export": {
    "filename": "week_01"
  }
}
~~~

The system saves the config to a database, periodically uses `filter` for SQL queries, uses `display.title` on a web page, and uses `export.filename` to name files.

Design at least six test cases:

1. Send `filter.name` with a literal quote and with JSON escape `"\u0027"`. After JSON parsing, both yield the same value and still pass through bind parameters.
2. Send `filter.sortBy` with an out-of-allowlist value. Schema must reject; never concatenate arbitrary column names into SQL.
3. Send `display.title` as `&lt;Weekly report&gt;`, plus a variant containing literal `<Weekly report>`. Verify display policy: both are **data**, never automatically trusted as HTML.
4. Send `export.filename` containing `..%2Freports` in JSON. Because JSON parsers do **not** percent-decode, that value is initially a literal string; the endpoint must enforce an explicit filename schema rejecting `%` or ensure no secondary decoder runs downstream.
5. Send `filter` with key `"\u0024ne"`. After JSON parsing, validation must reject invalid fields; never forward raw objects to MongoDB or other query engines.
6. Save the report and run the scheduled job. Verify no unexpected secondary decode runs; every sink applies its own protection.

When answering, explicitly state **wire representation**, **post-parser value**, **validation rule**, **sink**, and **expected final outcome**. That builds verifiable test cases rather than just listing payloads.

## 18. Self-Check Questions

1. Why do `%3C` and `%253C` yield different results after one URL decoding pass?
2. In URL-encoded queries, how do `+` and `%2B` differ?
3. Why does `&lt;` inside JSON not automatically become `<`?
4. If a gateway validates paths before decoding while the backend routes on decoded paths, what discrepancy can occur?
5. When should NFC be used, and why should NFKC not be applied arbitrarily?
6. What does JSON key `"\u0024ne"` become after parsing, and why is post-parse schema validation critical?
7. Why do malformed UTF-8 or percent sequences need a consistent policy at the parser layer?
8. Which checks confirm that data is not decoded further after validation?
9. Why is parameterized SQL still necessary even when input is canonicalized?
10. How do you verify an alternate-encoding case is genuinely safe at the sink rather than relying on HTTP status alone?

## Conclusion

**Testing alternate encodings** verifies that every processing layer agrees on data meaning—especially as strings cross URL parsers, JSON parsers, Unicode normalization, HTML renderers, databases, or background jobs. Test direct forms, single-encoded, multi-encoded, mixed-case, Unicode-equivalent, and malformed-encoding strings; specify **allowed outputs at each layer** and verify behavior at the final sink. Canonicalization requires explicit contracts, while injection prevention continues to rely on parameterization, output encoding, proper APIs, least privilege, and context-aware action controls.

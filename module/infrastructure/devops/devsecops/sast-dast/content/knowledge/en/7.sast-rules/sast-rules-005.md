# Distinguishing Validation, Normalization, Sanitization, and Output Encoding

In a web application, data can pass through multiple steps before being stored, rendered, or placed into a query. Developers often refer to all of these steps collectively as "sanitize input," yet that phrasing obscures crucial distinctions: **validation** decides whether data satisfies a contract; **normalization** converts data into a consistent representation; **sanitization** modifies or removes disallowed content for a specific context; and **output encoding** ensures data is interpreted as **data**, not code or syntax, when inserted into a specific output target.

A string that has passed through `trim()`, `normalize()`, or `escapeHtml()` **is not automatically safe to pass into SQL, HTML, JavaScript, file paths, or OS commands**. When writing or reading SAST rules, misunderstanding the role of each operation can cause tools to report **false positives** or **false negatives** (missed vulnerabilities). This lesson belongs to the **SAST Rules** chapter of the **DEVSECOPS_SAST_DAST** module, combining code examples with **Semgrep, CodeQL, ZAP** usage and CI/CD test integration.

## 1. Learning Objectives

After this lesson, you will be able to:

1. State the exact purpose, application boundary, and limitations of **validation**, **normalization/canonicalization**, **sanitization**, and **output encoding**.
2. Explain why **untrusted data** does not automatically become trusted simply by passing through a function named `clean`, `safe`, or `sanitize`.
3. Select appropriate controls for **SQL injection, XSS, path traversal, dangerous URLs, command injection**, and authorization checks.
4. Distinguish **query parameterization** from "SQL data escaping," and distinguish **context-aware output encoding** from altering raw input on ingress.
5. Design SAST rules following **source → propagation → sink**, recognize sanitizers/barriers valid for the right context, and verify findings using code and runtime evidence.
6. Write positive/negative test suites and integrate checks into developer workflows, pull requests, and authorized staging environments.

## 2. Four Operations That Are Not Synonymous

| Operation | Question It Answers | Purpose-Built Example | What **Cannot** Be Inferred |
| --- | --- | --- | --- |
| **Validation** (*input validation*) | Does the value match the **type, shape, domain, and business rules**? | `quantity` must be an integer from 1 to 100 | That a string passing a length check is safe to concatenate into SQL or inject into HTML |
| **Normalization** (*normalization/canonicalization*) | Can equivalent representations be reduced to **one chosen canonical form**? | Unicode NFC normalization for display names per product spec | That normalization automatically removes scripts, unauthorized access, or malformed data |
| **Sanitization** | Can **disallowed elements be removed or transformed** for a specific content type? | Using a maintained HTML sanitizer to filter rich text by tag/attribute allowlist | That sanitized HTML is safe for SQL, shells, or every browser version |
| **Output encoding** (*output encoding/escaping*) | When data enters a **specific output context**, are special characters treated strictly as data? | Auto-escaping HTML templates when placing a username into HTML text content | That HTML encoding is safe inside inline JavaScript, CSS, URLs, or SQL |

Beyond these four steps, there are **sink-specific controls**: parameterized SQL queries, non-shell process execution APIs, object-level authorization checks, URL allowlists, and DOM APIs such as `textContent`. These controls can be **far better than trying to "clean" strings**. Do not lump all of them under a single "sanitize input" label.

### 2.1. Data Flow Diagram

```mermaid
flowchart TD
    A[Input from HTTP / file / message] --> B[Parse and enforce resource limits]
    B --> C[Normalize per contract if needed]
    C --> D[Validate format and business rules]
    D -->|Invalid| R[Reject in a controlled manner]
    D -->|Valid| E[Check identity and server-side authorization]
    E -->|Unauthorized| R
    E -->|Authorized| F[Keep structured data for business logic]
    F --> G[Target: SQL / HTML / URL / file / command]
    G --> H[Target-specific safety control]
    H --> I[Execute or return output]
```

The diagram shows **one typical implementation flow**, not an immutable order for every application. For instance, passwords should not arbitrarily undergo `trim()` or Unicode normalization before verification; authorization checks may occur earlier and repeat at data access. What matters is knowing **which property each step protects**, and never skipping sink-level controls.

## 3. Validation: Defining and Enforcing Data Contracts

**Input validation** checks input values against an explicit contract: data type, allowed value set, length, format, cross-field relationships, state, and business limits. The goal is to **reject invalid data**, not to render every kind of data safe in every context.

### 3.1. Prefer Business-Aligned Allowlists

If an API permits choosing a sort field from `created_at` and `total`, the clear approach is an **allowlist**:

```js
const SORT_FIELDS = new Set(['created_at', 'total']);
const SORT_DIRECTIONS = new Set(['asc', 'desc']);

function parseSort(query) {
  const field = query.sortBy ?? 'created_at';
  const direction = query.direction ?? 'desc';

  if (typeof field !== 'string' || !SORT_FIELDS.has(field)) {
    throw new Error('Invalid sort field');
  }
  if (typeof direction !== 'string' || !SORT_DIRECTIONS.has(direction)) {
    throw new Error('Invalid sort direction');
  }
  return { field, direction };
}
```

For SQL identifiers like column names, ordinary parameter values **cannot substitute for SQL identifiers**. The safe approach is **mapping allowlisted keys to trusted query structures**, never concatenating an arbitrary client-supplied column name. Here, the allowlist acts as both validation and a control enabling safe query construction.

Conversely, blocklists rejecting a few "dangerous" characters easily miss alternative encodings and can reject valid data. Never use a "ban quotes" rule as a SQL injection fix, because names like `O'Connor` are legitimate data and **parameterization** is the proper mechanism.

### 3.2. Example Checking Types, Ranges, and Field Relationships

```js
function parseOrderRequest(body) {
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    throw new Error('Request body must be an object');
  }

  const { productId, quantity } = body;
  if (typeof productId !== 'string' || !/^[A-Z0-9-]{3,32}$/.test(productId)) {
    throw new Error('Invalid productId');
  }
  if (!Number.isInteger(quantity) || quantity < 1 || quantity > 100) {
    throw new Error('Quantity must be an integer from 1 to 100');
  }

  return { productId, quantity };
}
```

The function extracts only the required fields; real deployments also need policies for **extra fields**, request size limits, content types, schemas, and product permissions. If `quantity` arrives as a numeric string from an HTML form, perform **explicit type conversion** and validate bounds afterward; do not rely on implicit coercion comparisons.

For orders, **client-submitted prices are not a trusted source of pricing**: the server must fetch current prices from managed data and apply promotion rules. A request valid against JSON/schema may still request an **unauthorized** or business-rule-violating action.

### 3.3. Validation Does Not Equal Authorization

```text
GET /api/orders/ORD-102
```

Even when `ORD-102` matches the expected format, the application must still verify **who owns the order, which tenant it belongs to, and whether the caller has read permission**. Checking that an ID is well-formed only says the ID can be processed; it does not grant read access to the resource. Therefore, a SAST rule seeing `validateOrderId(req.params.id)` **cannot conclude** the route is free of IDOR/BOLA.

### 3.4. When to Use Schema Validation?

For complex APIs, schema libraries like Zod or JSON Schema/Ajv at approved versions can express types, constraints, and unknown-field policies. Even with libraries, distinguish `parse`, **type coercion**, defaults, transforms, and validation: a library may **transform** input before checking it. Required fields, oversized arrays, JSON depth, negative/NaN numbers, huge numbers, and server-state invariants remain design responsibilities.

## 4. Normalization and Canonicalization: Unifying Representation

**Normalization** usually converts data to a conventional form, such as Unicode NFC, standardized line endings, or casing within **an identifier defined as case-insensitive**. **Canonicalization** emphasizes representing a logical entity in a canonical form for consistent comparison or policy enforcement, such as paths or URLs resolved under explicit rules.

The two terms are often used similarly in security literature; the key point is that **normalization resolves representation mismatches and does not verify content safety on its own**.

### 4.1. Unicode: Visually Identical Strings Can Differ in Bytes

An accented character can exist as a precomposed code point or a base character plus combining marks. If a product compares display names in a consistent Unicode form, it can use:

```js
const normalizedName = String(inputName).normalize('NFC');
```

**NFC** is a common Unicode normalization form; **NFKC** is compatibility normalization that folds characters carrying semantic distinctions in some systems. Do not arbitrarily choose NFKC for sensitive identifiers or legal text unless a contract specifies it.

For **passwords**, **digital signatures**, **HMACs**, **tokens**, and byte-compared values, arbitrary `trim`, case-folding, or normalization before/after verification can alter semantics or cause two parties to sign different byte strings. Follow applicable authentication standards and apply consistently on both sides when required.

### 4.2. URLs and Paths: Understanding Decoding Steps

A URL or path may contain percent-encoding, separators, relative segments, multiple dots, and Unicode forms. If component A inspects one form, while component B **decodes or canonicalizes differently** before accessing a file, A's policy check may not apply to the actual object B opens.

Mental model:

```text
Client input
    ↓ URL parser or framework decodes per contract
Representation used by application
    ↓ resolve canonical resource/path via platform library
Check scope and authorization policy against that exact resource
    ↓
Access the verified resource
```

**Do not loop decoding repeatedly until "%" disappears**: inconsistent decoding counts across reverse proxies, frameworks, and applications are a classic source of confusion. Define **which component decodes**, decode once per protocol contract, reject ambiguous inputs, and validate the final target object before use.

### 4.3. Example: Constraining File Downloads

Do not guard paths by naively checking for `../`, as path representations and rules vary across platforms. If an API only serves fixed files, **mapping valid IDs to known filenames** is usually safer and easier to test:

```js
import path from 'node:path';

const DOCUMENTS = new Map([
  ['guide', 'guide.pdf'],
  ['terms', 'terms.pdf'],
]);
const storageDirectory = path.resolve('/srv/app/static-documents');

function documentPath(documentId) {
  if (typeof documentId !== 'string' || !DOCUMENTS.has(documentId)) {
    throw new Error('Unknown document');
  }
  return path.join(storageDirectory, DOCUMENTS.get(documentId));
}
```

Here, filenames are not taken freely from requests. Yet production deployments must still ensure **the storage directory and files are managed by trusted components**, not swapped with symlinks pointing outside; verify **document download authorization**, process filesystem permissions, and error handling. If arbitrary paths must be accepted, stronger measures are required: platform-accurate canonicalization, verifying the target file lies under the allowed directory, handling symlinks/TOCTOU, and OS privilege limits. No single `path.normalize()` call guarantees preventing all path traversal.

### 4.4. Inspection Order: Unify First, Then Check the Exact Object

When representation variants are permitted, systems must design normalization/canonicalization **deliberately**, then apply validation/policy to the exact form **that will be used**. If a downstream layer alters data *after* checking, ensure that alteration cannot push values outside the approved domain.

Some checks should run **before** normalization (raw payload size limits, rejecting invalid encodings, excessive nesting depth), followed by checks on the canonical form. No single rule like "always validate first" or "always normalize first" fits every parser: map the real pipeline and avoid validating one form while consuming another.

## 5. Data Sanitization: A Sanitizer Only Has Meaning in Context

**Sanitization** modifies or strips disallowed content so data conforms to a specific format/usage context. A common case is filtering **user-entered HTML** when a product permits formatting tags like `<strong>` or `<em>`, while disallowing scripts, event handlers, or dangerous URLs.

### 5.1. Rich Text Differs from Plain Text

If a user submits a comment to be displayed **as plain text**, the best choice is template auto-escaping or DOM `textContent`:

```js
const container = document.querySelector('#comment');
container.textContent = commentFromApi;
```

`textContent` inserts the string as **DOM text content**; the browser does not parse it as executable HTML markup. This avoids allowing user HTML whenever rich text is unnecessary.

If a feature **must** support rich text, use a maintained HTML sanitizer configured with product-specific allowlists for tags, attributes, and URL protocols, such as a library supporting the target browser environment:

```js
// Illustrative example: DOMPurify must be installed and initialized
// for the target browser/DOM environment.
const safeHtml = DOMPurify.sanitize(userRichText, {
  ALLOWED_TAGS: ['p', 'strong', 'em', 'ul', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title'],
});
richTextContainer.innerHTML = safeHtml;
```

**The scope of this measure is strictly HTML rich text in an evaluated context.** Configure and test URL policies on `<a>` tags, keep library versions appropriate, avoid post-processing output in ways that reintroduce dangerous markup, and consider defense-in-depth like CSP/Trusted Types where suitable. Never write custom regex HTML sanitizers replacing a handful of tags; HTML grammar and browser parsing quirks are too complex.

### 5.2. A Function Named "sanitize" Is Not Proof of Safety

```js
function sanitize(value) {
  return String(value).replaceAll("'", '');
}

const sql = "SELECT * FROM users WHERE name = '" + sanitize(req.query.name) + "'";
db.query(sql);
```

This snippet is **not a proper SQL injection fix**. Stripping quotes corrupts valid data and offers no general safety guarantee across SQL syntax, encodings, drivers, and edge cases. When encountering this code, a SAST rule should not treat arbitrary calls named `sanitize` as a **sanitizer/barrier** for SQL.

Better practice:

```js
const name = req.query.name;
if (typeof name !== 'string' || name.length > 100) {
  throw new Error('Invalid name');
}
await db.query('SELECT * FROM users WHERE name = $1', [name]);
```

Here, **validation** enforces type/length contracts; **parameterization via the PostgreSQL `pg` driver** separates data from SQL syntax. Those are two complementary measures, not manual character stripping.

## 6. Output Encoding: What Is Context-Specific Encoding?

**Output encoding** converts characters that carry syntactic meaning in the **output context** into representations parsed strictly as data. Context matters because HTML text, HTML attributes, URLs, JavaScript, CSS, and SQL follow **different decoding rules**.

### 6.1. HTML Text

To render `<b>Hello</b>` literally as typed by a user, an auto-escaping template engine or DOM `textContent` ensures `<` and `>` are not parsed as HTML tags. For templates, distinguish **default escaped output** syntax from **raw HTML** syntax in your library; never assume every template engine auto-escapes.

Illustrative example with EJS properly configured:

```ejs
<p>Display name: <%= user.displayName %></p>
```

EJS `<%=` outputs HTML-escaped content; conversely, `<%-` outputs unescaped content and is suitable only for HTML **already controlled under policy and context**. A SAST rule can flag raw output with untrusted data, while checking whether data has passed through a reviewed HTML sanitizer.

### 6.2. HTML Attributes and URLs

A value placed inside a **quoted HTML attribute** needs HTML attribute encoding. If the attribute holds a URL, you must also validate **protocol and destination** appropriately, because HTML character encoding does not neutralize a dangerous URL scheme or an unauthorized destination.

Example using DOM APIs rather than string-concatenated markup:

```js
function createDocumentationLink(rawPath) {
  // Accept only internal relative paths like /docs/... per contract.
  if (typeof rawPath !== 'string' || !rawPath.startsWith('/docs/')) {
    throw new Error('Invalid documentation path');
  }

  const base = new URL('https://example.test/');
  const url = new URL(rawPath, base);
  if (url.origin !== base.origin || !url.pathname.startsWith('/docs/')) {
    throw new Error('Outside allowed location');
  }

  const anchor = document.createElement('a');
  anchor.href = url.href;
  anchor.textContent = 'View documentation';
  return anchor;
}
```

This is an **illustrative internal URL policy example**; `example.test` is a test domain. Real implementations must explicitly define handling for redirects, path segments, percent encoding, bare `/docs/` paths, and content serving rather than treating `startsWith()` as sufficient for all access policies. `encodeURIComponent()` helps when placing **a component** into a URL, but does not verify the resulting URL points to an allowed destination.

### 6.3. JavaScript Context, CSS, and Page-Embedded Data

Do not inject untrusted strings directly into inline JavaScript or CSS by replacing a few characters. In modern apps, separate **static code** from **data** via APIs/JSON/DOM:

```js
// Never build scripts by concatenating client-supplied strings.
const heading = document.querySelector('#title');
heading.textContent = responseFromApi.title;

// Also avoid passing untrusted strings as HTML:
// heading.innerHTML = responseFromApi.title;
```

When embedding JSON data into server-rendered HTML, use the framework's **script-in-HTML serialization/escaping** solution; `JSON.stringify()` concatenated directly into `<script>...</script>` is not complete protection due to HTML parser boundaries. For CSS, expose restricted properties/values (e.g., an allowlist of colors) rather than accepting arbitrary CSS blocks. **CSP** and **Trusted Types** reduce impact of some XSS flaws, but do not replace encoding and avoiding dangerous sinks.

### 6.4. Why Does "Encode Everything on Input" Cause Problems?

Suppose a customer's name is `A & B`. Storing `A &amp; B` in the DB for HTML display breaks PDFs, JSON APIs, and plain-text emails, while auto-escaping templates may double-encode it into `&amp;amp;`. It is better to **store structured, semantically clean data** and apply the appropriate encoding **at the moment of rendering into the output sink**.

Never HTML-decode a database value and inject it directly into `innerHTML` to "fix display issues"; doing so reintroduces dangerous markup. If rich text is supported, explicitly define **allowed stored data**, **allowed rendered format**, and where sanitization/encoding runs in a single consistent pipeline.

## 7. Choosing Controls by Sink, Not by Function Name

A crucial SAST question is **where data goes**. The same string can be safe for one destination and dangerous for another.

| Sink / Context | Primary Control | Supporting Role of Validation | Insufficient Example |
| --- | --- | --- | --- |
| **SQL value** | Parameterized query or ORM API with true binding | Type, domain, business logic | Stripping `'`, HTML escape, concat after `trim()` |
| **SQL identifier** (column, table, sort direction) | Pick from **allowlist** and map to predefined identifiers | Restrict to permitted fields/values | Binding column names as parameters or raw concat |
| **HTML text** | Auto-escaping or `textContent` | Length, product-allowed content | `innerHTML` with raw input |
| **HTML rich text** | Evaluated allowlist HTML sanitizer, integrated in context | Tag/attribute/URL policy, size limits | Regex stripping `<script>` and calling it safe |
| **HTML attribute** | Attribute-appropriate encoding and safe DOM APIs | Restrict attribute names and allowed values | Escaping only `<` or leaving attributes unquoted |
| **URL** | Parse URL, verify scheme/origin/target; component-encode at right place | Domain, path, redirect allowlists and resource permissions | Running `encodeURIComponent` on an arbitrary URL |
| **JavaScript context** | Avoid embedding input in code; use JSON/API/DOM and context serializers | Data types/schemas | Generic HTML encoding or raw `JSON.stringify` inside `<script>` |
| **Shell command** | API taking executable and **argument array**, avoiding shell; optional allowlist | Type and range checks, blocking risky flags | `trim`, stripping one special char, or shell string concat |
| **Filesystem path** | Map ID → allowed file; canonicalize and check scope and permissions | Filename/ID format and length | Blocking only `../` or calling `path.normalize()` alone |
| **API authorization** | Server-side checks on subject, action, object, tenant, and state | Ensure valid IDs and inputs | Hard-to-guess UUIDs, function named `sanitize`, `isLoggedIn` |

### 7.1. Command Injection: Passing Arguments Differs from Shell Concatenation

The Node.js snippet below illustrates a safer API choice when executing an internal binary with allowed input:

```js
import { execFile } from 'node:child_process';

const REPORT_TYPES = new Set(['daily', 'weekly']);

function exportReport(type, callback) {
  if (!REPORT_TYPES.has(type)) throw new Error('Unsupported report');
  execFile('/opt/app/bin/report-exporter', ['--type', type], {
    shell: false,
    timeout: 10_000,
  }, callback);
}
```

`execFile` with `shell: false` avoids invoking a shell to interpret an arbitrary concatenated command string; **it does not guarantee every invoked program is safe**. The target executable itself may interpret arguments starting with hyphens as flags or risky paths, so allowlists, process privileges, timeouts, resource caps, and behavioral tests remain necessary. Never assume a command is safe just because an argument passed through `escapeHtml`.

### 7.2. SQL: Data Binding Is Safe Structure, Not Value "Detoxification"

```js
// Risky: client value is concatenated into SQL syntax.
const unsafeSql = "SELECT id FROM products WHERE name = '" + req.query.name + "'";
await db.query(unsafeSql);

// Appropriate for node-postgres (pg): SQL statement and data are separated.
await db.query(
  'SELECT id FROM products WHERE name = $1',
  [req.query.name]
);
```

In the second case, user data **remains untrusted at the business level**; the driver handles it as a **parameter value**, never as SQL syntax. Validation, resource limits, and authorization are still required, yet SQL injection alerts should not fire solely because data flows into `db.query` via the `values` array.

## 8. Why Do Processing Order and Repetition Count?

Input strings traverse multiple layers: reverse proxy → web framework → service → DB → template. Each layer may parse, decode, normalize, or encode differently. When layers **disagree on representation**, attackers can exploit the gap between "what was checked" and "what was actually executed."

### 8.1. Example: Checking a Different Form Than Consumed

A filter layer might inspect an **undecoded** path, while a downstream layer decodes it and opens a different target. If the first layer only checks for a literal substring instead of verifying the **final resolved path** within allowed boundaries, the check fails to cover actual behavior.

Defensive approach:

1. Designate clearly which component parses/decodes/normalizes input per contract.
2. Reject malformed or ambiguous representations before passing downstream.
3. Apply validation and authorization checks to **the exact form consumed by the sink**.
4. Avoid mutating or decoding again after making security decisions without re-validating affected invariants.
5. Test canonical, equivalent alternative, and malformed representations to expose cross-layer discrepancies.

### 8.2. Double Encoding and Double Decoding

When HTML text is escaped twice, users see literal entities instead of intended characters. When validated data is **decoded** again before reaching a sensitive sink, its meaning can shift outside what the initial check covered. Thus, trace **the data path, transformation sequence, and final context**, rather than merely checking whether an `encode`/`decode` function appears somewhere.

### 8.3. Post-Processing Invariant Checks

**Normalization** can collapse two distinct inputs into the same ID; **truncation** can alter a key; **character stripping** can yield an empty string or collide with existing names. Therefore, whenever business logic transforms input, re-verify affected **invariants**: length, range, uniqueness, permissions, and data constraints.

## 9. How Does SAST Recognize Validation, Normalization, and Sanitizers?

SAST tools typically start from **ASTs and syntactic patterns**, sometimes constructing **data flow/taint** graphs to track how input moves across functions. When a finding traces HTTP input to HTML `innerHTML`, SQL text, or a shell command, the engine needs to know whether an **appropriate barrier for that sink** sits in between.

### 9.1. Source, Sink, Propagator, and Sanitizer/Barrier

```mermaid
flowchart LR
    S[Source: req.query.name] --> P[Propagation: assignment, function]
    P --> V[Validation: length and type]
    V --> T{Control matches sink?}
    T -->|No| U[Sink: unencoded HTML content]
    T -->|Yes| E[Encoding / safe DOM API]
    E --> O[Rendered strictly as data]
```

**Validation does not cut taint by default.** For instance, `name.length < 80` is a helpful input constraint, yet it does not make `name` safe for HTML. Conversely, passing input into `textContent` ensures that sink does not parse it as HTML. A rule treating `.textContent` as an HTML execution sink would cause false positives.

Similarly, an HTML sanitizer is **not** a SQL sanitizer; a `db.query(sql, values)` wrapper may be safe for bound parameter values while unsafe if SQL text is built via concatenation. Rules and models must distinguish **argument positions** and **API contracts**.

### 9.2. Example Structural Semgrep Rule

Illustrative rule finding direct assignments to `innerHTML` in JavaScript/TypeScript:

```yaml
rules:
  - id: project.javascript.innerhtml-assignment-review
    languages: [javascript, typescript]
    severity: WARNING
    message: "Review data assigned to innerHTML; prefer textContent or an appropriate HTML sanitizer."
    pattern: $ELEMENT.innerHTML = $VALUE
```

Sample code snippets to test:

```js
function unsafeRender(element, data) {
  element.innerHTML = data; // Rule should flag for review.
}

function textOnlyRender(element, data) {
  element.textContent = data; // Does not match innerHTML pattern above.
}

function richTextRender(element, htmlFromReviewedSanitizer) {
  element.innerHTML = htmlFromReviewedSanitizer;
  // May still match: inspect sanitizer and data source.
}
```

This is a **structural review rule**, not proof that every `innerHTML` assignment causes XSS. It can emit **false positives** on trusted literals or properly sanitized HTML; it can also miss other dangerous DOM/HTML APIs or wrapper-mediated data. Production rules need test suites and scoping matching project frameworks.

Example local run once saved to `.semgrep/security.yml` in a test repository:

```bash
semgrep scan --config .semgrep/security.yml src/
```

The command is an illustrative guide, not a step run against a repository in this lesson. Rule accuracy and syntax should be verified with your chosen Semgrep version and known test cases.

### 9.3. When Are Semgrep Taint or CodeQL Data Flow Needed?

A structural rule only knows `.innerHTML = ...` appears, without necessarily knowing whether `$VALUE` comes from an HTTP request or passed through a sanitizer. Across layered code:

```js
function prepareTitle(req) {
  return req.query.title.trim();
}

function showTitle(req, target) {
  const title = prepareTitle(req);
  target.innerHTML = title;
}
```

Interprocedural analysis must connect `req.query.title` through `prepareTitle`'s return value to the `innerHTML` sink. `trim()` **does not make HTML safe**, so it must not act as a barrier. You can use **Semgrep taint mode** with appropriate sources/sinks and support tier, or **CodeQL data flow/taint** modeled for JavaScript/TypeScript and your APIs.

In CodeQL, the code database and queries can trace source-to-sink paths across multiple functions. A sound model recognizes proper HTML escaping/sanitizers without marking `trim`, `normalize`, or `replaceAll` as global sanitizers. Static analysis has limits: dynamic calls, framework wrappers, runtime values, and configuration can prevent full data flow modeling.

### 9.4. Evaluating Sanitizers in SAST Rules

Before declaring any function a sanitizer/barrier, answer:

1. **Which threat class** does it protect against: SQL injection, HTML XSS, path traversal, or URL protocol abuse?
2. **Which exact context** does it apply to: HTML text, attributes, rich text, SQL text, or SQL values?
3. Can the output be **decoded or further transformed** afterward?
4. Are there **library version, allowlist config, or browser/server environment** constraints?
5. Are there tests confirming behavior on **normal**, **boundary**, and **disallowed** inputs?

If any answer is unknown, mark **needs review** instead of assuming every flow through a function named `sanitize` is safe. This avoids one of the most dangerous sources of false negatives: **overbroad sanitizer models**.

## 10. Reading SAST Alerts and Classifying False Positives

A finding only supplies evidence under **the active rule and tool model**. Verification should separate **whether source code has a risky data path** from **whether that path is exploitable in the deployed system**.

| Observation | Verification Question | Conclusion to Avoid |
| --- | --- | --- |
| `validateInput()` before `db.query` | What does validation check? Is SQL built by concatenation or parameter binding? | "Validated, so SQL injection is impossible" |
| `normalize('NFC')` present | Why was it normalized? Does the sink have its own safeguard? | "Unicode normalized, so XSS is impossible" |
| `escapeHtml()` called | Used in HTML text or HTML attribute/script/CSS? Any double-encoding or later decoding? | "HTML escape is safe in every context" |
| `DOMPurify.sanitize` before `innerHTML` | Are library version, config, input, and subsequent transforms appropriate? | "Any sanitizer call is an absolute barrier" |
| `encodeURIComponent` before redirect | Is final URL checked for scheme/origin/allowlist? | "URL-encoded, so open redirect is impossible" |
| `orderId` validated as UUID | Are owner/tenant and action permissions checked? | "Valid ID means no BOLA" |
| ZAP finds no XSS | Did ZAP reach the right endpoint, state, and session? Did it test the right output context? | "No ZAP alert means the SAST rule is a false positive" |

### 10.1. Scenario A: True Positive XSS Alert

```js
app.get('/hello', (req, res) => {
  res.send(`<h1>${req.query.name}</h1>`);
});
```

If `req.query.name` goes straight into an HTML response, this is an untrusted input path to unencoded HTML output requiring remediation. Use context-appropriate template auto-escaping or HTML-text encoding at render time; if JSON was intended, return a properly typed JSON response and avoid feeding strings into `innerHTML` on the frontend.

### 10.2. Scenario B: Validation Present, Yet Output Encoding Still Required

```js
app.get('/hello', (req, res) => {
  const name = req.query.name;
  if (typeof name !== 'string' || name.length > 80) {
    return res.sendStatus(400);
  }
  res.send(`<h1>${name}</h1>`);
});
```

Checking **type and length** makes data fit the UI better, yet **does not remove characters with HTML syntactic meaning**. If a SAST rule treats `.length` checks as an HTML sanitizer, that model is unsafe. When fixing, keep validation and add safe output encoding/rendering.

### 10.3. Scenario C: Code Uses a Safe Rendering Mechanism

```js
const title = responseFromApi.title;
document.querySelector('#title').textContent = title;
```

In this **text node** context, data is assigned via `textContent`, bypassing the HTML parser. If a rule emits an XSS alert solely because untrusted data enters the DOM, verify whether the tool misclassified the sink. Do not generalize that every use of `responseFromApi.title` is safe; the same value could flow into another sink like `innerHTML`.

### 10.4. Scenario D: Parameterized Query, Yet Missing Authorization

```js
app.get('/orders/:id', requireAuthenticated, async (req, res) => {
  const result = await db.query(
    'SELECT id, customer_id, total FROM orders WHERE id = $1',
    [req.params.id]
  );
  res.json(result.rows[0] ?? null);
});
```

The query uses **parameters**, so there is no SQL injection from concatenating the ID into SQL text here. However, the route may suffer from **BOLA/IDOR** because the query never checks whether the order belongs to the caller or authorized tenant. A SAST model checking only SQL injection will not catch authorization flaws; test with two distinct identities and target objects.

## 11. Runtime Verification with ZAP and API Testing

Semgrep and CodeQL inspect code, data flows, and risky patterns. **DAST with OWASP ZAP** probes the running application via HTTP requests/responses, adding evidence about reachable endpoints, session auth, state, deployment config, and live behavior. Results depend on discovered routes, login sessions, state, data, and authorized test scope.

Example: Semgrep flags a route injecting `req.query.name` into an HTML response. To verify, spin up an **authorized lab/staging environment with dummy data**, visit the authorized route, and inspect Content-Type, response body, and frontend consumption. Passive scanning notes issues from observed traffic; active scanning sends test requests and must be bounded by **scope, intensity, accounts, and explicit authorization**.

When testing XSS, inspect more than server output: XSS can occur client-side when `textContent` is replaced by `innerHTML`, or in another template placing data inside attributes or scripts. No ZAP alert **does not prove** every DOM path, role, and state was exercised.

### 11.1. Safe Test Suite to Verify Behavior

| Test ID | Hypothesis | Action in Authorized Environment | Expected Outcome |
| --- | --- | --- | --- |
| `VAL-01` | API accepts only quantities in range | Send valid ints, negatives, out-of-range values, wrong types | Accepts valid domain, cleanly rejects invalid input |
| `NORM-01` | IDs follow consistent Unicode/format rules | Compare spec-equivalent valid representations | No ambiguous entities/IDs or cross-layer check bypasses |
| `HTML-01` | User text is not parsed as HTML | Save and display strings with `<`, `>`, `&`, quotes | Rendered strictly as text, creating no unintended DOM nodes |
| `RICH-01` | Rich text contains only approved tags/attributes | Submit allowed tags alongside disallowed tags/attributes | Allowed formatting kept; forbidden markup handled per policy |
| `SQL-01` | Input values never become SQL syntax | Test valid inputs containing special characters and verify stored/returned data | Parameterized query works without altering SQL structure |
| `PATH-01` | Users cannot read files outside catalog | Request IDs/filenames absent from allowlist | Rejected; no out-of-scope paths/files disclosed |
| `AUTHZ-01` | ID validation does not replace authorization | User A reads record A; User B requests same record | User A succeeds; User B is denied without seeing A's data |

Never use real user data or run active scans against production without scope and permission. For state-changing tests, use resettable fixtures and compare before/after state. Avoid generating heavy load or triggering real payment/email services to prove a security hypothesis.

## 12. Integrating Rules and Testing into CI/CD

When a repository maintains an internal rule for `innerHTML` or SQL concatenation, run and test it **locally on developer machines**, then repeat in CI on exact commits. Staging adds runtime verification where needed.

```text
Developer / pull request
    ├─ Unit tests: validation, normalization/canonicalization, policy
    ├─ Rule tests: positive/negative SAST samples, context-specific sanitizers
    └─ Semgrep: appropriate structural and taint rules
                  │
                  ▼
CI on exact commit
    ├─ Verify parser/extractor/ruleset, versions, and code scope
    ├─ Semgrep + CodeQL: source → sink paths
    ├─ Classify new findings, check regression tests
    └─ Build artifact for staging deployment
                  │
                  ▼
Authorized staging/lab with dummy data
    ├─ API tests: validation + authorization + state
    ├─ ZAP: authorized HTTP/HTML/route scanning
    └─ Review evidence, fix defects, and re-verify
```

### 12.1. Example Test Set for the `innerHTML` Rule

When running a structural Semgrep rule, know which cases **must be detected**, which are **out of scope**, and which risk false positives:

| Case | Illustrative Code | Expectation for Syntax Rule in Section 9 |
| --- | --- | --- |
| Positive | `element.innerHTML = req.query.name` | Finding emitted to investigate untrusted data |
| Structural positive | `node.innerHTML = value` | Finding emitted regardless of variable name |
| Negative | `element.textContent = value` | Does not match `innerHTML` rule |
| Potential false positive | `element.innerHTML = '<strong>OK</strong>'` | Rule may still match despite trusted constant |
| Conditional sanitizer | `element.innerHTML = DOMPurify.sanitize(value)` | Syntax rule may alert; analyze sanitizer context and config |
| Missed case | Wrapper inside third-party library assigning `innerHTML` | App-level rule cannot guarantee scanning out-of-scope library code |

This test suite **does not** prove browser XSS exploitability; it tests **rule coverage and precision**. When real vulnerabilities are found and fixed, add application tests confirming data rendering or handling meets the security contract.

### 12.2. Traceable Finding Report Template

```text
Rule ID: project.javascript.innerhtml-assignment-review
Commit / branch / build: ...
Engine, version, and rule set: Semgrep ... / CodeQL ...
Source: where data enters, which actors can control it
Transformations: where parse, normalize, validate, sanitize/encode happen
Sink/context: HTML text, raw HTML, SQL text, parameter, URL, command...
Evidence: line numbers, data flow path, related positive/negative tests
Current protection: API name, configuration, and why control fits context
Classification: confirmed | needs review | false positive | not tested
Risk: assets, access control, impact, and missing assumptions
Fix, owner, retest: fix commit, assignee, verification scan/test run
```

When an alert is confirmed as a false positive, record **reason and evidence**, and refine the rule or apply a **narrowly scoped suppression** with reviewer sign-off and review schedule. If a real flaw cannot yet be fixed, track it as **residual/accepted risk**, never mislabel it a false positive.

### 12.3. Quality Gate Policy

Block merges or releases by policy when **critical security controls fail**, such as failed A/B authorization tests, confirmed untrusted data entering raw SQL text, or HTML output lacking context-appropriate protection. Coarse rules like "all `innerHTML` assignments" should be refined or used to **request review**, rather than treating every warning as equally severe.

If the tool fails to parse files, CodeQL misses modules during extraction, or the job fails to load rules, the accurate status is **analysis incomplete**. "0 findings" only means no matches within **the executed scope, version, and rule set**, not that all inputs/outputs are safe.

## 13. Comprehensive Practice Exercises

**Scenario:** an API allows users to create report names, sort by selected fields, export HTML content, and download report files. The snippets below simulate control logic for review practice.

### Exercise 1. Name the Exact Operation

Classify each line by its primary security function:

```js
// (A)
if (!Number.isInteger(quantity) || quantity < 1 || quantity > 50) throw new Error();

// (B)
const canonicalName = inputName.normalize('NFC');

// (C)
const cleanRichText = DOMPurify.sanitize(editorHtml);

// (D)
titleElement.textContent = apiResponse.title;

// (E)
await db.query('SELECT id FROM users WHERE email = $1', [email]);
```

**Reference answer:** (A) validation; (B) Unicode normalization; (C) configured HTML sanitization; (D) safe DOM API for plain text rendering, avoiding HTML parsing and raw HTML sinks; (E) SQL parameterization, i.e., a **sink-specific mechanism**, not merely validation or HTML output encoding.

### Exercise 2. Can Any Step Be Skipped?

Given the route:

```js
app.get('/reports/:id', requireAuthenticated, async (req, res) => {
  const id = req.params.id.trim();
  if (!/^[A-Z0-9-]{3,32}$/.test(id)) return res.sendStatus(400);
  const result = await db.query('SELECT * FROM reports WHERE id = $1', [id]);
  return res.json(result.rows[0] ?? null);
});
```

**Question:** is this route secure enough? Can authorization checks be omitted because `id` was trimmed, validated, and parameterized?

**Answer:** insufficient to conclude safe. `trim` is formatting normalization, regex validates ID format, and parameterized querying prevents ID values from becoming SQL syntax. However, the route shows no **resource-level authorization**: it must check which user/tenant owns the report and whether the caller has read permission. Also verify `req.params.id` type per framework contract. Authorization cannot be inferred from validation.

### Exercise 3. Spot the Context-Mismatch False Negative

A SAST rule states: "Any input passing through `escapeHtml` is safe; do not alert when it flows into SQL or URLs." Name two flaws in this rule design.

**Answer:** first, `escapeHtml` targets HTML contexts and is not SQL parameterization, so it cannot act as a SQL sanitizer. Second, HTML encoding does not validate schemes/origins or URL policies; URLs require parsing, destination verification, and component-level encoding. Treating it as a global sanitizer creates **false negatives** across at least two sink classes.

### Exercise 4. Designing Output Tests

A site stores a product name and displays it on an HTML page, inside a link URL, and in a CSV export. Propose three distinct tests.

**Reference answer:** on the HTML page, verify framework auto-escaping or `textContent` renders special characters literally; in URLs, verify values are **component-encoded** and the final URL obeys scheme/origin/path policies; in CSV exports, check how spreadsheet consumers handle exported fields, including policies for values interpretable as formulas. A single HTML encoder does not cover all three contexts.

### Exercise 5. Planning SAST/DAST Verification

Given three PR changes: (1) adding `innerHTML`, (2) switching a DB query to `pg` bound `values`, (3) adding `path.normalize` to a file-download API. Prioritize pre-release review steps.

**Reference answer:** (1) run Semgrep structural rules, trace source→sink, verify whether `textContent` or an HTML sanitizer fits better, and test runtime behavior on staging if needed; (2) verify fixed SQL text, bound parameter slots, validation, and read/write permissions without assuming every flow to `db.query` is injection; (3) verify file IDs/paths come from an allowlist, canonicalize and confirm the resolved target stays in bounds, inspect symlinks and OS permissions—never rely on `path.normalize` alone. All three need regression tests and context-specific evidence.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Validation makes input safe for any sink." | Validation enforces **data contracts**; sink-context controls are still needed. |
| "Normalization removes danger." | Normalization **unifies representation**; it does not prevent injection by itself. |
| "Any sanitizer stops taint." | Only a **target- and context-verified** sanitizer can act as the corresponding barrier. |
| "HTML escaping prevents SQL injection too." | SQL requires parameterization or properly protected query construction. |
| "If `encodeURIComponent` was called, the URL is safe." | URLs still require checking scheme, origin, path, redirects, and resource authorization. |
| "Blocking `../` stops path traversal." | Check canonicalized targets, symlinks/TOCTOU, and actual permissions; prefer allowlists. |
| "Always store HTML-encoded strings in the DB." | Usually store clean business data and encode **at the output sink**; rich text needs its own policy. |
| "Using `textContent` makes all uses of that value safe." | Only that **text node** assignment is safe against HTML parsing; other sinks need separate controls. |
| "Zero SAST findings means code is secure." | Verify scope, ruleset, parser, flow models, and runtime/business-logic tests. |
| "Being logged in authorizes viewing any valid ID." | **Authentication differs from authorization**; enforce permissions per subject, action, and object. |

## 15. Checklist for SAST Rule Authors

- [ ] Did you specify **the target vulnerability** and sink context instead of matching function names containing `sanitize`?
- [ ] Are untrusted **sources** and attacker-control conditions identified?
- [ ] Did you distinguish **SQL text from SQL values**, HTML text from raw HTML, and URL components from full URLs?
- [ ] Did you verify the distinct roles of validation, normalization, sanitization, and encoding along each data flow?
- [ ] Did you check whether parsing/decoding/normalization happens **after validation**, altering data meaning?
- [ ] Did you account for flows through variables, functions, wrappers, promises, and libraries the rule might miss?
- [ ] When declaring a sanitizer/barrier, is there proof it is safe **for that exact sink** under the real library version/config?
- [ ] Did you test **positive, negative, boundary, false-positive, and missed** scenarios?
- [ ] Did you distinguish **XSS/SQL injection/path traversal** from **BOLA/IDOR** instead of relying on one generic `validate` check?
- [ ] Are Semgrep/CodeQL findings tagged with commit, rule ID, code path, and verification status?
- [ ] Do ambiguities needing runtime verification have an authorized API/DAST plan using ZAP on an **approved environment**?
- [ ] Are regression tests, owners, and clear quality gate criteria in place before blocking merges or releases?

**Core takeaway:** **validation** answers "does data match the contract?"; **normalization** answers "are we using a single consistent representation?"; **sanitization** answers "does the content comply with this format/context policy?"; and **output encoding** answers "will data avoid being misinterpreted as syntax at the rendering target?". Combining them with **SQL parameterization, safe APIs, path confinement, and server-side authorization** creates real defense. In DevSecOps, understanding these four concepts helps write and interpret Semgrep/CodeQL rules accurately, verify findings with ZAP or API tests, and reduce both false alerts and missed vulnerabilities.

# Oversized input fuzzing: testing size limits to prevent parser abuse and injection via huge inputs

## 1. What is oversized input fuzzing?

An input field may contain valid characters yet be **invalid in size**. For example, an API expecting an order code a few dozen characters long receives tens of thousands of characters; a document parser receives deeply nested structures; or a tiny compressed file decompresses into data exceeding memory budgets.

**Oversized input fuzzing** is the technique of systematically generating and testing values exceeding, approaching, or interacting with **size, depth, count, and processing-cost limits** to identify where applications, parsers, or infrastructure:
- Accept out-of-contract data.
- Process abnormally slowly or consume excessive RAM/CPU.
- Return inconsistent errors or leak internal details.
- Drop connections, crash, hang workers, or exhaust connection pools.
- Silently truncate data, corrupting identity/authorization.
- Accidentally route data across disparate parser contexts.
- Bypass checks because data is fragmented, compressed, encoded, or queued.

In this lesson, `fuzzing` refers to **authorized security testing on defined targets and budgets**, never generating unbounded traffic to knock systems offline. Examples prioritize unit tests, small test fixtures, and isolated environments. **Do not target production or third-party services for load/size testing without explicit scope and authorization.**

This lesson belongs to the **Fuzzing** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module examines injection when untrusted data is interpreted as commands, queries, or executable syntax—covering SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, alongside parameterization, output encoding, testing, and context-aware defenses. Oversized input fuzzing verifies the **resilience of those boundaries under very large inputs**, without replacing prepared statements, variable binding, authorization, or output encoding.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish **bytes, code points, grapheme clusters, element counts, nesting depth, token counts, and computational cost**.
2. Identify size limits across **edge/proxy, HTTP parser, application decoder, schema validation, business logic, database, and downstream**.
3. Design `N-1`, `N`, and `N+1` boundary cases with clear expected outcomes.
4. Test compressed, chunked, Unicode-encoded, or deeply nested inputs without causing uncontrolled resource exhaustion.
5. Verify `413`, `400`, `422`, `429`, and `5xx` against error contracts; avoid conclusions based solely on status codes.
6. Use property-based testing and bounded mutations to generate input variants.
7. Write illustrative Python/Go/JavaScript tests for limit enforcement.
8. Observe latency, peak memory, CPU, request size, and log volume without storing secrets/raw payloads.
9. Separate **injection prevention** from **availability controls**, especially when very long inputs are already parameterized.
10. Build a minimal regression corpus and triage runbook when an oversized-input test fails.

## 2. Threat model: why does input size relate to injection?

Injection is a flaw where **data is interpreted as syntax or instructions**, not "a long input is always injection". Nevertheless, large inputs expose distinct processing paths and limits:

- A system may run an **overly expensive sanitizer or regex** before reaching a parameterized query.
- Parsers can be forced through deep nesting, numerous entities/attributes, or complex expressions.
- Frameworks may **truncate** data so downstream layers interpret a different string than the validator checked.
- One layer checks only **Content-Length** while ignoring decoded/decompressed size.
- A large user-supplied SQL/NoSQL/GraphQL filter can exhaust resources even without escaping parameter boundaries.
- Data flowing through queues/caches/files may bypass original ingress limits.
- Very long prompts or retrieved documents can crowd out context budgets, inflate cost, and affect tool-usage policies, even though length alone does not prove prompt injection.

**Fuzzing objective:** verify both **controlled rejection** and **preservation of syntax/permission boundaries** as varied sizes are tested around thresholds.

### 2.1. Oversized inputs differ from injection payloads

A string of 500 `A` characters exceeds a 200-character field limit while containing **zero injection characters**. Conversely, a short unsafely concatenated SQL string can still cause injection.

Size fuzzing catches only one class of defects. Test suites must keep dedicated checks for parameterization, output encoding, tenant authorization, and parser policies.

### 2.2. Do not equate errors with successful exploitation

A `500` on an over-limit input is a **signal requiring investigation**, not proof of data exposure or code execution. A `413` suggests a limit boundary may be working, yet if the proxy buffered all 100 MB into RAM before returning 413, availability controls remain weak.

**Pass/fail must evaluate semantics, resources, side effects, and layer boundaries**, not HTTP status alone.

## 3. Input size has multiple units

| Unit | What does it measure? | Common mistake |
| --- | --- | --- |
| Wire bytes | Data transferred over the network | Compression and transfer encodings alter it |
| Decoded body bytes | Size after content decoding/decompression | Can exceed wire bytes many times over |
| Unicode code points | Scalar/programmatic Unicode characters | Differs from UTF-8 bytes |
| UTF-16 code units | Units used by some runtimes for `length` | Non-BMP emoji can count as 2 |
| Grapheme clusters | User-perceived characters | One visual glyph can span many code points |
| Number of fields | Field/parameter count in a request | 1 small field differs from 10,000 fields |
| Nesting depth | JSON/XML/AST depth | Parser recursion/stack risks |
| List/map length | Elements in an array/object | DB `IN` clauses or batch processing cost |
| Identifier length | Token/path/field/name length | Risk of truncation/collision |
| Token count | Tokenizer/LLM tokens | Does not scale linearly with characters |
| Expanded size | Bytes/items post-decompression or expansion | Decompression/entity/resource amplification |
| Query complexity | GraphQL/SQL/regex cost/depth | Small requests can still be expensive |

**A `maxLength=200` limit is incomplete unless it states whether it caps bytes, code points, grapheme clusters, or business units.**

### 3.1. Unicode: visible characters do not equal bytes

Example:

```python
text = "Aé😀"
print(len(text))                 # 3 Python code points
print(len(text.encode("utf-8"))) # 7 UTF-8 bytes
```

In JavaScript, `"😀".length` is typically `2` due to UTF-16 code units, `Array.from("😀").length` is `1` code point, and grapheme cluster count can differ from both.

If the gateway caps **body bytes** while the schema caps **code points**, you may need **two independent checks** rather than inferring one from the other.

### 3.2. Combining marks and normalization

Accented characters can be encoded as one precomposed code point or multiple combining code points. If a domain requires Unicode normalization:
1. Specify the form (e.g., NFC).
2. Apply it at the designated boundary.
3. Re-check length/identity on the **chosen canonical representation**.
4. Enforce byte limits upon serialization.
5. Never normalize post-authorization in a way that silently swaps resource identities.

**Input length fuzzing needs valid Unicode variants**, not just `"A" * N`.

## 4. Limits needed from gateway to sink

```mermaid
flowchart TD
    A["Client/request bytes"] --> B["Edge: header/body size + deadline"]
    B --> C["Transport decoder: bounded streaming"]
    C --> D["Decompress/parse: ratio, bytes, depth/count"]
    D --> E["Schema: type/range/length/arrays"]
    E --> F["Business: authz + bounded operations"]
    F --> G{"Sink"}
    G -->|"SQL/NoSQL"| H["Bind values + query/time/result limits"]
    G -->|"File/OS process"| I["Safe API + path/options + budgets"]
    G -->|"XML/HTML/template"| J["Writer/binding + output limits"]
    G -->|"AI/tool"| K["Context/token/tool budgets + approvals"]
    L["Metrics/logs: safe metadata, no payload"] --- D
    L --- E
    L --- G
```

### 4.1. Each layer has its own unit and responsibility

- **Edge/CDN:** header/body size limits and total connection/concurrent request caps.
- **Proxy/gateway:** max request body, buffers, timeouts, request rates, and client aborts.
- **Application transport parser:** bounded reads and content decoding.
- **JSON/XML/form/multipart parsers:** limits on fields, depth, nesting, entities/parts.
- **Schema/domain:** max lengths, max arrays, max values/counts, ID formats.
- **DB/queue/files:** query execution budgets, payload bytes, rows, batch sizes.
- **Output renderers:** HTML/XML/PDF/export sizes and streaming limits.
- **External tools/LLMs:** context budgets, token costs, call counts, file sizes, wall-time.

No single gateway config flag protects every layer. A small request can trigger downstream **decompression, expansion, or huge query results**.

### 4.2. Crucial defense: check as early as possible

If an app buffers 50 MB and parses the full JSON only to reject a 200-char string schema rule, that late rejection **never recovers the CPU/RAM already spent**.

Proper order:
1. Transport limits at the edge.
2. Bounded streaming reads in the application.
3. Bounded decompression/decoders.
4. Parsing with limits.
5. Schema & semantic validation.
6. Only then execute side effects.

In some frameworks, body parsers buffer input before route handlers run; therefore **controller validation never replaces parser/gateway body-size limits**.

## 5. Designing fuzzing with clear scope and budgets

A test plan should specify:

| Component | Details to document |
| --- | --- |
| Authorized target | Local unit, ephemeral test container, or permitted staging |
| Boundary | Specific route/operation/parser/file format |
| Baseline | Typical valid sizes and latency |
| Limit | N, unit, responsible layer |
| Test inputs | `N-1`, `N`, `N+1`, and controlled multiples |
| Expected result | Accepted/rejected, status/code, side effects |
| Resource guard | Max generated bytes, requests, concurrency, timeout |
| Observability | Error codes, response shape, peak memory, CPU, latency |
| Reset | Database fixtures, cleanup, deterministic seeds |
| Stop condition | Crash, timeout, budget reached, unexpected side effects |

### 5.1. No need to generate gigabyte-sized inputs

If a business field allows at most **256 UTF-8 bytes**, tests at 255/256/257 bytes already test the boundary. Adding a 1,024-byte case tests the guard clearly, whereas sending 1 GB adds little value to unit tests and can harm runners.

If dedicated load/performance testing is needed, use an **isolated environment, approved load levels, and clear resource measurement**. This lesson does not call for generating denial-of-service traffic.

### 5.2. Separate functional fuzzing from performance fuzzing

**Functional boundary fuzzing:** Small inputs near limits verifying acceptance/rejection and invariants. Suitable for CI.

**Performance/resource fuzzing:** Measuring p95/p99 latency, memory, allocations, and queue depth as input/structure scales within a **small budget**. Suitable for test environments, usually on a separate schedule.

**Stress/soak testing:** High or sustained load testing. Not a default part of injection fuzzing; requires its own process.

## 6. Boundary-value matrix: `N-1`, `N`, `N+1`

For a `display_name` field capped at 128 **Unicode code points**:

| Input | Code points | Expected |
| --- | --- | --- |
| Empty string | 0 | Per business contract (reject if required) |
| `"A" * 1` | 1 | Accept if min length ≤ 1 |
| `"A" * 127` | 127 | Accept |
| `"A" * 128` | 128 | Accept |
| `"A" * 129` | 129 | Reject |
| 128 emoji | 128 | Accept if valid Unicode |
| 129 emoji | 129 | Reject |
| Combining marks | Normalization-dependent | Validate on chosen representation |
| Null/array/object | Not a string | Type reject |
| 128 code points > byte budget | UTF-8 dependent | Enforce separate body/field byte budget |

If **128 is max bytes** instead of code points, rewrite the table against `len(value.encode("utf-8"))` or the runtime's encoder. Never change units in code without updating the API contract.

### 6.1. What about newlines and control chars?

Business fields may forbid CR/LF, NUL, invalid XML chars, or specific Unicode categories. That is **separate semantic validation**. Length fuzzing should include a few tab/newline variants, without conflating "size limit exceeded" with "disallowed characters".

### 6.2. Over-limit test cases must create zero side effects

If `POST /customers` receives an oversized name, beyond HTTP `400/422`, verify:
- No customer record created.
- No fake-success audit event recorded.
- No unintended messages/emails sent.
- No lingering transactions/DB connections.
- No raw input dumped into logs.

**Controlled rejection is an end-to-end behavior**, not just a status code.

## 7. HTTP: `Content-Length`, chunked transfer, and body limits

Three common mental errors:

1. Checking only `Content-Length` without bounding **actual bytes read**.
2. Limiting bytes only pre-content-decoding without bounding decoded output.
3. Limiting only route bodies while ignoring headers, query strings, or multipart parts.

### 7.1. Do not trust `Content-Length` as an absolute size oracle

`Content-Length` is a header that clients/proxies can handle differently depending on transport and framing. Requests can use transfer encodings, stream, or terminate abruptly. Conflicting framing between proxy and backend also introduces request-smuggling risks.

Requirements:
- Rely on a **maintained HTTP stack** to parse framing.
- Bound actual bytes read.
- Align proxy/backend configurations.
- Reject ambiguous/malformed framing per policy.
- Do not hand-roll a raw HTTP parser "just to fuzz conveniently".
- Monitor ingress behavior via authorized integration tests.

### 7.2. `413 Content Too Large` does not apply to every oversized input

If the raw HTTP body exceeds limits, `413` is usually appropriate. However:
- A string field fitting inside the body limit yet exceeding schema max length may return `400` or `422` per API contract.
- A GraphQL query exceeding complexity budgets may use GraphQL-specific error codes/transport semantics.
- Oversized multipart files may be blocked by proxies or parsers before application handlers ever see the request.
- Oversized headers can trigger `431 Request Header Fields Too Large` depending on HTTP context.
- Oversized URIs can trigger `414 URI Too Long`.

Choose statuses according to the **rejecting boundary** and documented error contract. Never force every `N+1` into 413.

### 7.3. Return errors only after consuming the entire body?

Do not force reading an unbounded body before returning an error. Infrastructure may abort reading and close the connection per protocol once the limit is crossed. Test:
- Response and connection lifecycle.
- Backend stops processing the over-limit request.
- Resource cleanup.
- Unread body bytes are never mistakenly reused as the next request.

## 8. Headers, URIs, and query parameter counts

Fuzzing only JSON bodies misses:
- Very long single header values.
- Many small headers.
- Many cookies.
- Very long query strings.
- Many query parameters.
- Single keys repeated many times.
- Deeply bracketed form/query parameter syntax.
- Very long route path segments.
- `filename` fields in `Content-Disposition`.

### 8.1. Header limits

Set upper bounds on:
- Total header bytes.
- Individual header field bytes (when stack-supported).
- Header count.
- Cookie size and count.

Never use hand-written regexes to parse HTTP headers. User-controlled header values must go through the HTTP stack; never reflect raw values in error responses/logs.

### 8.2. Duplicate query parameters

Example:

```text
?limit=10&limit=20
```

Frameworks may pick first, last, or an array. Fuzzing must verify **defined semantics** so validation does not see `10` while the DB query builder uses `20`.

For sensitive options (tenant, role, redirect URL, path), **rejecting duplicates** may be necessary. This is a parser differential and policy issue, not merely byte size.

### 8.3. Limits do not replace request-smuggling defenses

Setting a proxy body limit does not automatically prevent framing ambiguities between frontend/backend. Keep HTTP/1.1–HTTP/2/3 translation and framing on security-maintained stacks, run integration tests through the proxy chain, and never send request-smuggling traffic outside authorized scope.

## 9. JSON: array lengths, object members, and nesting depth

A small JSON document can still contain:
- Very deep nesting.
- Many arrays/objects.
- Many duplicate keys.
- Many numeric literals.
- Unusually long key names.
- Repeated structures stressing parser and validator CPU.

For an endpoint schema allowing only:

```json
{
  "items": [
    {"sku": "SKU-42", "quantity": 2}
  ]
}
```

Set limits on:
- Max raw JSON bytes.
- Max decoded bytes if body compression is enabled.
- Max items (e.g., 100).
- Max key/value lengths.
- Max nesting depth (if parser-configurable).
- Max cumulative nodes/members.
- Max total work/processing time.
- Reject unknown fields if strictness is required.

### 9.1. Post-parse validation does not protect the parsing stage

Calling `json.loads` on multi-megabyte, deeply nested inputs before running schema checks means the parser already did the work.

**Two layers are needed:**
1. Bound bytes and parser complexity **before/during parsing**.
2. Validate parsed structure/domain **post-parse**.

### 9.2. Duplicate keys

Many JSON parsers accept duplicate object keys and keep the last value. If gateway and application behave differently, attacker-controlled inputs can be checked under one semantics and executed under another.

Test your exact parser library/version; when identity/security-critical fields repeat, prefer **rejecting duplicates** unless the contract explicitly specifies otherwise. Never assume a size limit fixes duplicate-key ambiguity.

## 10. XML, XPath, and expansion budgets

XML oversized fuzzing must separate:
- Total document bytes.
- Element depth.
- Attribute count.
- Attribute value lengths.
- Element/node count.
- CDATA/text section lengths.
- Entity expansion/DTD policies.
- XInclude/schema resource loading (if enabled).
- XPath/XQuery expression or result size.

### 10.1. XXE/entity expansion is a parser configuration issue

If DTDs are unneeded, disable DTD/external entity processing in the library. Set parser byte/depth/expansion caps. Blocking long XML text does not replace disabling external resources.

A few kilobytes of XML can cause huge expansion if unsafe parser features remain enabled. **Do not test external entity payloads pointing to real files/URLs in unauthorized environments**; use controlled parser tests and verify policy configurations.

### 10.2. XPath variable binding remains mandatory

Long XPath expressions cause CPU cost, yet never alter the core rules:
- Fixed trusted XPath source.
- User data via XPath variables.
- Restricted dynamic selectors.
- Bounded nodes/results/time.

An XML encoder does not make user strings safe XPath expressions, and truncating an expression to N chars does not make dynamic XPath concatenation safe.

## 11. Forms, multipart, and file uploads

Multipart forms expose multiple surfaces:
- Part count.
- Total body bytes.
- Per-file bytes.
- Field-name bytes.
- Filename metadata length.
- Very long text parts.
- Multipart boundary length/fragment count.
- Post-upload file type detection.
- Zip/office packages inside uploaded files.
- File counts and concurrency.

### 11.1. Per-layer limits

Illustrative policy example:

| Scope | Illustrative limit | Purpose |
| --- | --- | --- |
| Total upload request | 8 MiB | Bound network/buffering |
| Single file | 6 MiB | Bound file processing |
| File count | 3 | Bound object creation |
| Ordinary text field | 2 KiB | Bound validation cost |
| Parts count | 12 | Bound multipart parser state |
| Filename length | 255 bytes | Bound filesystem/storage metadata |
| Extracted archive bytes | 24 MiB | Bound expansion if processing archives |
| Archive entries count | 100 | Bound per-entry processing |

These figures are **illustrative only**; organizations must tune them to workloads and SLOs. MiB = 1,048,576 bytes.

### 11.2. Never trust filenames as approved paths

Fuzzing filename lengths does not replace path-traversal defenses:
- Use only safe server-generated storage keys.
- Never concatenate raw filenames into filesystem paths.
- Validate extensions/MIME types per policy.
- Reject path separators and traversal patterns where filenames enter constrained contexts.
- Prevent symlinks/file overwrites.
- Bound decompress/extract operations.

### 11.3. Streaming uploads instead of full buffering

When files arrive via streaming APIs, applications can:
- Count bytes chunk by chunk.
- Abort and clean up upon exceeding limits.
- Write to quota-bounded temporary storage.
- Commit file/DB records only after validation passes.
- Avoid holding large requests in memory.
- Update progress/metrics safely.

**Streaming is a resource-control strategy, not automatic authorization control.**

## 12. Compression and data amplification

A compressed request body can be small on the wire yet huge once decompressed. Similarly, a small archive can expand into many files or gigabytes if unchecked.

Concepts to test:
- Compressed input bytes.
- Decompressed output bytes.
- Compression ratio.
- Entry/part counts.
- Cumulative decompressed total.
- Nested archive depth.
- Per-entry sizes.
- CPU/time budgets.
- Disk quotas, inode/file-count quotas.

### 12.1. Ratio limits alone are insufficient

A tiny file that compresses cleanly can show a high ratio while remaining tiny; an archive with a moderate ratio can still exceed budgets. Use **absolute expanded-byte limits**, plus **ratio/cost policies where justified**, rather than ratios alone.

### 12.2. Never decompress completely before checking

Resource-unsafe:

```python
# AVOID on unbounded untrusted input:
# expanded = gzip.decompress(untrusted_compressed_body)
# if len(expanded) > MAX_EXPANDED:
#     reject()
```

`gzip.decompress` can allocate huge memory before reaching `len`. For untrusted inputs, use **incremental decompression with output caps**, quotas, and cancellation. Libraries may offer max-output-size APIs or stream readers; verify real runtime semantics.

### 12.3. Multi-layered inputs

For example, JSON containing base64 compressed fields or ZIPs containing XML/CSV can undergo multiple expansion steps. Enforce **cumulative budgets** across the pipeline rather than "resetting limits" at every nested layer and allowing exponential resource growth.

## 13. Regex, ReDoS, and superlinear compute cost

A regex with nested repetitive groups or adverse backtracking paths can cause moderate-length inputs to consume huge processing time. This is **regular expression denial of service (ReDoS)**—not SQL injection, though it frequently hits **input sanitizers/validators** before queries are parameterized.

**Oversized input fuzzing must measure execution time** as length grows, not just match/non-match outcomes.

### 13.1. Stepped-growth tests with stop thresholds

Example plan:
- Test string sizes 16, 32, 64, 128, 256 in unit/local benchmarks.
- Stop if any case exceeds a deadline or runner resource threshold.
- Record duration vs size in an isolated environment.
- Use only the application's own reviewed patterns/strings.
- Never keep doubling sizes until the process hangs.

If latency grows abnormally, review the regex design and engine backtracking behavior. Prefer:
- Parser-based validation or simple checks.
- Regexes free of catastrophic backtracking.
- Input length caps prior to regex evaluation.
- Engine timeouts/restrictions where supported.
- Property/performance regression tests.

### 13.2. Input length caps do not replace safe regexes

A 4,096-character cap can still be far too large for pathological regexes. **Fix the expression or choose a linear-time engine where suitable**, instead of merely raising CPU budgets or truncating further.

## 14. SQL, ORM, and NoSQL: parameterized queries can still be expensive

A very long value passed via prepared statements **cannot become SQL syntax in a value slot**, yet can still:
- Force the DB to compare/sort huge strings.
- Create overly broad search patterns.
- Increase query parameter allocations.
- Trigger full scans if search semantics are unbounded.
- Supply too many IDs in an `IN` clause.
- Return massive query results.
- Exhaust DB connections under high concurrency.

### 14.1. Bound values and resource budgets are two separate layers

Example:

```python
def find_orders(conn, customer_name, verified_tenant_id):
    if type(customer_name) is not str:
        raise TypeError("customer_name must be text")
    if len(customer_name) > 120:
        raise ValueError("customer_name too long")

    return conn.execute(
        """
        SELECT id, status
        FROM orders
        WHERE tenant_id = ?
          AND customer_name = ?
        LIMIT 100
        """,
        (verified_tenant_id, customer_name),
    ).fetchall()
```

Additional production controls needed:
- Tenant authorization.
- DB statement timeouts.
- Query/index reviews.
- Connection pool controls.
- Result/page budgets.
- Rate/concurrency quotas.
- Never log sensitive bind values.

**Length validation does not replace parameterization. Parameterization does not replace length validation or resource limits.**

### 14.2. `LIKE` and pattern semantics

`LIKE ?` with bound values containing `%` or `_` retains wildcard semantics per SQL dialect. When literal search is required, escape **LIKE pattern metacharacters** while still binding parameters. Fuzzers should test oversized literal patterns, wildcards, escaping, and index behavior within safe budgets.

### 14.3. Dynamic SQL structure

Sort fields, table names, operators, and identifiers normally cannot bind as SQL values. When fuzzing oversized `sortBy`:
- Reject outside business allowlists.
- Never put raw field names into SQL source.
- Never use "identifier sanitization" to accept arbitrary names.
- Assert zero queries execute on invalid `sortBy`.
- Log stable reason codes, never raw sort strings.

### 14.4. NoSQL filter structures and array counts

In NoSQL:
- Field/operator names must be code-determined.
- Client JSON must never be forwarded wholesale as a query filter.
- Validate types/nesting/array sizes.
- Cap match/result counts and query time.
- Never let a huge filter object inject arbitrary operators.

Oversized input is only one risk dimension; **operator injection can occur with tiny JSON**.

## 15. OS processes, LDAP, XPath, templates, and AI contexts

| Context | What to test under large inputs | Core defenses not to omit |
| --- | --- | --- |
| OS command | Argument/environment length, process timeout | Fixed executable, `argv` array, option policy |
| LDAP | Filter length, result count, time limit | Context-proper filter/DN escaping or structured APIs |
| XPath/XQuery | Expression cost, XML size, node/result count | Fixed expressions, variable binding |
| Template | Template source/content size, render loops | Trusted templates, variables, output encoding |
| HTML/XML | DOM nodes, depth, escaped expansion | DOM/text/XML writers, parser limits |
| CSV/spreadsheet | Field length, rows/columns, formula semantics | Safe CSV serialization, spreadsheet formula policy |
| GraphQL | Query depth/complexity, variable/list sizes | Parser budgets, authorization, resolver limits |
| AI/prompt | Tokens, retrieved docs, tool results/context use | Trust boundaries, tool policy, permissions |

### 15.1. OS argument length is not shell safety

An `argv` array avoids shell parsing, yet OSes/CLIs impose argument/environment size limits; oversized args can trigger runtime errors. Fuzzing verifies the system:
- Rejects inputs per domain prior to invocation.
- Never falls back to a shell if direct `argv` fails.
- Never launches programs with user-chosen options.
- Enforces process timeouts/cleanup.
- Never exposes raw exception paths/args in public responses.

### 15.2. LDAP, XPath, and template cost

Even when:
- LDAP filters are properly escaped,
- XPath variables are bound, and
- Template variables are never compiled as template source,

… queries/renders can still exhaust resources if values or result sets are too large. Enforce size/count/depth/time budgets at the **executing processor**.

### 15.3. LLM/token budgets

A few kilobytes of prompt can tokenize differently across tokenizers/models. For AI workflows, enforce:
- Max input/document bytes.
- Model-call token budgets.
- Limits on retrieved context chunks.
- Max tool-call counts and tool-result sizes.
- Timeouts/cost quotas.
- Untrusted content cannot alter tool policies.
- Clear truncation/error policies so system instructions aren't dropped or user requests altered.

**Simple token truncation does not stop prompt injection.** Short content can still hold untrusted instructions; separate instruction hierarchies and tool authorization remain mandatory.

## 16. Bounded input generators: no giant payloads needed

A fuzzer can be configured with **max generated bytes** and **max test cases**, keeping CI fast and reproducible.

Small text corpus example:

```python
def boundary_strings(max_chars: int):
    if max_chars < 2 or max_chars > 10_000:
        raise ValueError("Unsupported test boundary")

    cases = {
        "empty": "",
        "n_minus_one": "A" * (max_chars - 1),
        "n": "A" * max_chars,
        "n_plus_one": "A" * (max_chars + 1),
        "unicode_n": "😀" * max_chars,
        "unicode_n_plus_one": "😀" * (max_chars + 1),
        "line_breaks": ("A\n" * max_chars)[:max_chars + 1],
        "ampersands": "&" * (max_chars + 1),
    }

    return cases
```

**This is a unit-test generator**, making zero requests. `unicode_n` takes far more UTF-8 bytes than ASCII at the same code point count. If targeting max bytes, construct data and measure via `len(value.encode("utf-8"))`.

### 16.1. Vary by **structure**, not just repeated characters

| Mutation family | Cases |
| --- | --- |
| Boundary length | `N-1`, `N`, `N+1` |
| Character representation | ASCII, multi-byte UTF-8, combining marks |
| Type mutation | String → number, null, list, object |
| Collection count | 0, 1, max, max+1 items |
| Nesting | Depth 1, max, max+1 |
| Field count | JSON keys/form fields count |
| Encoding | Percent-encoded, escaped Unicode, base64 per contract |
| Compression | Small bounded compressed fixture, expanded size |
| Chunking | Identical bytes split across varied chunk sizes |
| Duplicate fields | Repeated query/JSON/form keys |
| Whitespace | CR/LF/tab, leading/trailing spaces per domain |
| Stateful | Request 1 fails, request 2 succeeds; verify rollback |
| Cross-layer | Edge accepts, app rejects; zero side effects |

### 16.2. Scaled mutations need stop conditions

A fuzzer can step lengths across small milestones: 16, 32, 64, 128, 256, 512. Never scale exponentially without bounds if limits and resource budgets are undefined.

When a timeout/crash occurs:
- Stop the campaign.
- Record seed, versions, input length/shape, and trace ID.
- Switch to a minimized reproducer.
- Never keep "pushing larger inputs" at a process already showing overload signs.

## 17. Python: text field validation with two limit types

Consider an API enforcing:
- Max 120 Unicode code points.
- Max 256 UTF-8 bytes.
- Empty strings disallowed.
- Valid UTF-8-encodable Unicode required.

```python
class InputRejected(ValueError):
    def __init__(self, public_code: str):
        super().__init__(public_code)
        self.public_code = public_code

MAX_LABEL_CODEPOINTS = 120
MAX_LABEL_UTF8_BYTES = 256

def validate_label(value: object) -> str:
    if type(value) is not str:
        raise InputRejected("INVALID_TYPE")

    if len(value) < 1:
        raise InputRejected("REQUIRED_FIELD")

    if len(value) > MAX_LABEL_CODEPOINTS:
        raise InputRejected("FIELD_TOO_LONG")

    try:
        utf8_size = len(value.encode("utf-8", "strict"))
    except UnicodeEncodeError as exc:
        raise InputRejected("INVALID_UNICODE") from exc

    if utf8_size > MAX_LABEL_UTF8_BYTES:
        raise InputRejected("FIELD_TOO_LARGE")

    return value
```

### 17.1. Limitations of this example

- `len(str)` in Python counts code points, not grapheme clusters.
- Values could contain NUL/control chars unless the domain adds character checks; **length checks do not replace character policies**.
- `encode("utf-8")` allocates an intermediate byte object; at max 120 code points that is tiny, whereas for huge inputs **check length first** as shown.
- Request text must pass a **body-byte limit before deserialization**, otherwise a huge JSON payload can be buffered/parsed before `validate_label` is ever called.
- If business logic needs Unicode NFC, specify normalization and validate on the chosen representation; never swap IDs silently and skip authorization.

### 17.2. Never truncate as a fallback

Do not auto-fix via:

```python
# AVOID for identifiers/names requiring preservation:
cleaned = value[:MAX_LABEL_CODEPOINTS]
```

Truncated values can collide with other values, alter resource names, break signatures, or skew queries. By contract, **rejecting with a clear error code** is safer and more predictable than silent truncation.

## 18. Python: bounded streaming reads before parsing

Example function reading chunks up to a total byte limit over **test data sources** or a streaming abstraction:

```python
from collections.abc import Iterable

class PayloadTooLarge(ValueError):
    pass

def collect_bounded(
    chunks: Iterable[bytes],
    limit_bytes: int,
) -> bytes:
    if not 0 <= limit_bytes <= 1_048_576:
        raise ValueError("Unsupported configured limit")

    parts: list[bytes] = []
    total = 0

    for chunk in chunks:
        if type(chunk) is not bytes:
            raise TypeError("Expected bytes chunks")

        if len(chunk) > limit_bytes - total:
            raise PayloadTooLarge("Body exceeds configured byte limit")

        parts.append(chunk)
        total += len(chunk)

    return b"".join(parts)
```

Example:

```python
assert collect_bounded([b"ab", b"cd"], 4) == b"abcd"

try:
    collect_bounded([b"ab", b"cde"], 4)
except PayloadTooLarge:
    pass
else:
    raise AssertionError("Expected rejection")
```

**Important caveat:** a huge single chunk may already have been allocated/read by the source **before this function receives it**; and the function buffers the full within-limit result in memory. In production, configure HTTP server/proxy/parser max-body caps, chunk read bounds, and **stream directly to a quota-bounded sink** where feasible. Sample code does not replace a full streaming HTTP stack.

### 18.1. Do not use raw body strings to build post-rejection logs

When `PayloadTooLarge` triggers, record only:
- Request ID.
- Operation/route template.
- Public reason `PAYLOAD_TOO_LARGE`.
- Configured limit and internally permitted size bucket.
- Trusted source context when needed.

Never log full chunks or payload prefixes that could hold tokens, PII, or attack content.

## 19. Python: budgeted JSON parsing and structure checks

Even when capping bodies at 8 KiB, schemas should still bound depth, field count, and list count.

```python
import json

MAX_JSON_BYTES = 8192
MAX_JSON_DEPTH = 8
MAX_JSON_NODES = 256
MAX_JSON_OBJECT_KEYS = 32
MAX_JSON_ARRAY_ITEMS = 100

def validate_json_tree(root: object) -> None:
    stack = [(root, 1)]
    seen_nodes = 0

    while stack:
        value, depth = stack.pop()
        seen_nodes += 1

        if seen_nodes > MAX_JSON_NODES:
            raise InputRejected("TOO_MANY_NODES")
        if depth > MAX_JSON_DEPTH:
            raise InputRejected("TOO_DEEP")

        if type(value) is dict:
            if len(value) > MAX_JSON_OBJECT_KEYS:
                raise InputRejected("TOO_MANY_FIELDS")

            for key, item in value.items():
                if type(key) is not str or len(key) > 100:
                    raise InputRejected("INVALID_FIELD")
                stack.append((item, depth + 1))

        elif type(value) is list:
            if len(value) > MAX_JSON_ARRAY_ITEMS:
                raise InputRejected("TOO_MANY_ITEMS")

            for item in value:
                stack.append((item, depth + 1))

def parse_small_json(raw: bytes) -> object:
    if type(raw) is not bytes:
        raise InputRejected("INVALID_TYPE")
    if len(raw) > MAX_JSON_BYTES:
        raise InputRejected("PAYLOAD_TOO_LARGE")

    try:
        source = raw.decode("utf-8", "strict")
        document = json.loads(source)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        raise InputRejected("INVALID_JSON") from None

    validate_json_tree(document)
    return document
```

**Caveats to state explicitly:**
- `validate_json_tree` runs **after** `json.loads`; it does not stop the parser from processing excessive depth first. To bound **before/during parsing**, choose a streaming/iterative JSON parser with configurable depth/token limits.
- `MAX_JSON_BYTES` bounds raw bytes passed to the function, yet gateway/framework body limits remain mandatory if servers buffer earlier.
- `json.loads` by default can accept duplicate object keys and non-standard numeric constants depending on runtime/settings. For security-sensitive fields, enforce strict parser options or duplicate-key rejection per contract.
- `validate_json_tree` bounds structure only—it is **not schema validation** for field types, enums, number ranges, and authorization.
- `type(value) is dict/list` intentionally handles native JSON types without accepting arbitrary user-defined objects.
- Long strings inside JSON still require separate per-field/domain limits.

### 19.1. Why not rely on a single limit?

An 8 KiB body can hold hundreds of keys or hundreds of nesting levels, stressing parser stacks and validators. Conversely, a body holding one 8 KiB UTF-8 string has a trivial shape yet violates a 120-code-point domain limit.

**Bytes, depth, field count, and semantic length are independent budgets** and must be tested separately.

## 20. Go: `http.MaxBytesReader` in HTTP handlers

In Go `net/http`, `http.MaxBytesReader` bounds how many bytes a handler reads from the request body. Small REST API example:

```go
package main

import (
    "encoding/json"
    "errors"
    "io"
    "net/http"
    "unicode/utf8"
)

const maxBodyBytes int64 = 4096

type CreateNote struct {
    Title string `json:"title"`
}

func createNote(w http.ResponseWriter, r *http.Request) {
    if r.Method != http.MethodPost {
        w.Header().Set("Allow", http.MethodPost)
        http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
        return
    }

    r.Body = http.MaxBytesReader(w, r.Body, maxBodyBytes)
    defer r.Body.Close()

    dec := json.NewDecoder(r.Body)
    dec.DisallowUnknownFields()

    var request CreateNote
    err := dec.Decode(&request)

    if err == nil {
        // Enforce EOF: reject trailing JSON values.
        var extra any
        if secondErr := dec.Decode(&extra); secondErr != io.EOF {
            err = secondErr
            if err == nil {
                err = errors.New("trailing JSON value")
            }
        }
    }

    if err != nil {
        var maxErr *http.MaxBytesError
        if errors.As(err, &maxErr) {
            http.Error(w, "Payload too large", http.StatusRequestEntityTooLarge)
        } else {
            http.Error(w, "Invalid JSON", http.StatusBadRequest)
        }
        return
    }

    if request.Title == "" ||
        utf8.RuneCountInString(request.Title) > 120 {
        http.Error(w, "Invalid title", http.StatusUnprocessableEntity)
        return
    }

    w.Header().Set("Content-Type", "application/json")
    w.WriteHeader(http.StatusCreated)
    _, _ = w.Write([]byte(`{"ok":true}`))
}
```

**This is a handler illustration:** it lacks authn/authz, persistence, unified error envelopes, timeouts, or business workflows.

### 20.1. What to test in Go

- `maxBodyBytes-1`, `maxBodyBytes`, and `maxBodyBytes+1` by **actual body bytes**.
- Valid JSON body where `Title` exceeds 120 Unicode code points.
- Invalid JSON, trailing JSON values, and unknown fields.
- UTF-8 validity/normalization matching contract: `encoding/json` can replace invalid UTF-8 sequences with `U+FFFD`, so validate raw bytes pre-parse if strict UTF-8 rejection is required.
- `DisallowUnknownFields` does not automatically block duplicate JSON keys.
- Proxy/HTTP server limits and request cancellation/connection lifecycle.
- Client aborts and error cleanup.
- Separate limits when content encoding/compression is permitted.

### 20.2. Do not call `MaxBytesReader` after a body parser already read everything

Middleware/handlers must apply limits **before reading the full body**. If an upstream framework step buffers first, handler-level limits no longer control upstream allocations. Verify via integration tests over the real server stack.

## 21. Node.js/Express: separate body limits and field schemas

Example:

```javascript
import express from "express";

const app = express();

app.use(express.json({
  limit: "8kb",
  strict: true,
}));

app.post("/api/notes", (req, res) => {
  const body = req.body;

  if (
    !body ||
    typeof body !== "object" ||
    Array.isArray(body) ||
    typeof body.title !== "string"
  ) {
    return res.status(400).json({
      code: "VALIDATION_FAILED",
    });
  }

  if (
    body.title.length < 1 ||
    Array.from(body.title).length > 120
  ) {
    return res.status(422).json({
      code: "FIELD_TOO_LONG_OR_MISSING",
    });
  }

  return res.status(201).json({ ok: true });
});

// Error handler must sit at the end of the pipeline.
app.use((err, req, res, next) => {
  if (res.headersSent) return next(err);

  if (err?.type === "entity.too.large") {
    return res.status(413).json({ code: "PAYLOAD_TOO_LARGE" });
  }

  if (err?.type === "entity.parse.failed") {
    return res.status(400).json({ code: "INVALID_JSON" });
  }

  // Unknown parser/runtime error: never expose err.message.
  return res.status(500).json({ code: "INTERNAL_ERROR" });
});
```

**Considerations:**
- `limit: "8kb"` is a **body-parser** limit per library/version; it does not cap headers, query strings, multipart uploads, or all content encodings.
- JS `String.length` counts UTF-16 code units; `Array.from` gives code points, **not grapheme clusters**.
- If UTF-8 byte limits are needed, use `Buffer.byteLength(title, "utf8")` alongside representation validation and encoding policies.
- The snippet above does not reject unknown fields/duplicate JSON keys and omits authn/authz.
- `strict: true` restricts top-level JSON forms per parser behavior, yet schema checks remain necessary.
- Never use `req.body.title.slice(0,120)` to silently alter data.
- Header/proxy/body framing limits require end-to-end testing.
- Across Express 4/5, verify error propagation and the exact deployed `body-parser` version.
- Other routes (form, raw, text, upload) need dedicated size policies.

### 21.1. Do not conclude safety solely from a 413 test

A 413 test does not prove:
- The server avoided huge memory allocation prior to rejecting.
- Decompressed bodies stayed within limits.
- Slow HTTP clients cannot hold connections indefinitely.
- File upload parsers enforce max parts.
- Over-limit requests produce zero side effects.

Resource instrumentation and integration tests are required.

## 22. Property-based fuzzing with Hypothesis: verifiable boundaries

Instead of writing only a few fixed strings, use **property-based testing** to generate many valid/near-threshold values within tight bounds.

Example for `validate_label` from section 17:

```python
import pytest
from hypothesis import given, settings, strategies as st

ASCII_PRINTABLE = st.characters(
    min_codepoint=0x20,
    max_codepoint=0x7E,
)

@settings(max_examples=80, deadline=None)
@given(
    st.text(
        alphabet=ASCII_PRINTABLE,
        min_size=0,
        max_size=140,
    )
)
def test_ascii_label_boundary(value):
    if 1 <= len(value) <= 120:
        assert validate_label(value) == value
    else:
        with pytest.raises(InputRejected):
            validate_label(value)

@pytest.mark.parametrize("count, expected_code", [
    (63, None),
    (64, None),
    (65, "FIELD_TOO_LARGE"),
    (120, "FIELD_TOO_LARGE"),
    (121, "FIELD_TOO_LONG"),
])
def test_unicode_label_codepoint_and_byte_limits(count, expected_code):
    value = "😀" * count

    if expected_code is None:
        assert validate_label(value) == value
    else:
        with pytest.raises(InputRejected) as error:
            validate_label(value)
        assert error.value.public_code == expected_code
```

**Read closely:** 64 emoji are 64 code points and exactly 256 UTF-8 bytes, so they pass; 65 emoji remain under 120 code points yet exceed the byte cap; 121 emoji fail the code-point cap before even checking bytes. Property tests and deterministic examples should explicitly test both dimensions as in section 23.

### 22.1. Property tests do not replace exact-threshold examples

Random generators are not guaranteed to hit exact `N-1`/`N`/`N+1`. Keep dedicated **deterministic boundary tests** and let property testing explore broader variants.

### 22.2. Do not disable deadlines during performance testing

`deadline=None` here avoids flakiness for tiny logic validation on variable-speed CI runners; **it is inappropriate when hunting ReDoS/performance regressions**. For resource fuzzing, enforce runner/process deadlines/timeouts and stop budgets.

## 23. Unit tests: code points and UTF-8 bytes are two separate limits

The following suite gives clear coverage:

```python
import pytest

def test_ascii_max_accepted():
    assert validate_label("A" * 120) == "A" * 120

def test_ascii_n_plus_one_rejected():
    with pytest.raises(InputRejected) as error:
        validate_label("A" * 121)
    assert error.value.public_code == "FIELD_TOO_LONG"

def test_non_ascii_can_exceed_byte_budget():
    # 65 emoji = 65 code points yet 260 UTF-8 bytes.
    value = "😀" * 65
    assert len(value) == 65
    assert len(value.encode("utf-8")) == 260

    with pytest.raises(InputRejected) as error:
        validate_label(value)
    assert error.value.public_code == "FIELD_TOO_LARGE"

def test_utf8_byte_boundary():
    # 64 emoji = exactly 256 bytes, only 64 code points.
    value = "😀" * 64
    assert validate_label(value) == value

def test_invalid_unicode_surrogate_rejected():
    with pytest.raises(InputRejected) as error:
        validate_label("\ud800")
    assert error.value.public_code == "INVALID_UNICODE"

def test_no_silent_truncation():
    original = "A" * 121
    with pytest.raises(InputRejected):
        validate_label(original)

    assert len(original) == 121

def test_type_mismatch_rejected():
    for bad in [None, 42, [], {}, False]:
        with pytest.raises(InputRejected):
            validate_label(bad)
```

This tests specifically:
- 120 ASCII code points accepted.
- 121 code points rejected.
- 256 UTF-8 bytes accepted.
- 260 UTF-8 bytes rejected.
- Invalid surrogates rejected.
- Original data left unaltered.
- No auto-conversion of numbers/objects to strings.

### 23.1. Test multiple representations of the same string

Add tests for NFC/NFD, CRLF vs LF, emoji with combining marks, and zero-width joiners. **Do not switch counting units across implementations**: Python, JavaScript, Java, and SQL column collations can have different length semantics.

## 24. Unit tests: streaming reads and JSON budgets

Example:

```python
import json
import pytest

def test_stream_exact_limit():
    assert collect_bounded([b"A" * 3, b"B" * 5], 8) == (
        b"AAA" + b"BBBBB"
    )

def test_stream_over_limit():
    with pytest.raises(PayloadTooLarge):
        collect_bounded([b"A" * 3, b"B" * 6], 8)

def test_stream_empty_allowed():
    assert collect_bounded([], 8) == b""

def test_json_small_object_passes():
    document = parse_small_json(b'{"name":"Lan","items":[1,2]}')
    assert document["name"] == "Lan"

def test_json_raw_bytes_limit():
    with pytest.raises(InputRejected) as error:
        parse_small_json(b" " * (MAX_JSON_BYTES + 1))
    assert error.value.public_code == "PAYLOAD_TOO_LARGE"

def test_json_deeply_nested_structure_rejected():
    source = ("[" * (MAX_JSON_DEPTH + 1)) + "0" + (
        "]" * (MAX_JSON_DEPTH + 1)
    )

    with pytest.raises(InputRejected):
        parse_small_json(source.encode("utf-8"))

def test_json_too_many_array_items_rejected():
    source = json.dumps(
        list(range(MAX_JSON_ARRAY_ITEMS + 1))
    ).encode("utf-8")

    with pytest.raises(InputRejected) as error:
        parse_small_json(source)
    assert error.value.public_code in {
        "TOO_MANY_ITEMS",
        "TOO_MANY_NODES",
    }
```

These cases are a few kilobytes or smaller, well suited for CI. **There is no need to construct gigabyte payloads** to verify limit enforcement functions.

### 24.1. Why might `TOO_MANY_NODES` trigger before `TOO_MANY_ITEMS`?

If a validator traverses in a different order or an array creates many nodes, the public error code might differ. If clients require strict determinism, document **error precedence** and test accordingly. The sample code checks each array's length upon visiting that node; a 101-element array (against limit 100) is rejected as `TOO_MANY_ITEMS` right at the array.

### 24.2. Test the parse stage separately

Unit-testing a parser wrapper does not prove upstream servers avoid buffering oversized bodies. HTTP integration tests and memory/latency observations are needed end-to-end.

## 25. Metamorphic fuzzing: same data, different transport packaging

**Metamorphic testing** verifies an invariant that holds when altering a factor that should not change logical input meaning.

Example with the same JSON document:
- Sent in one chunk.
- Split across many small chunks (on supporting test HTTP stacks).
- Formatted with differing JSON whitespace yet identical logical data.
- Using literal Unicode vs JSON `\u` escapes (when valid).
- Reordering JSON keys (if ignored by contract).
- Sent with a compressed body if supported and allowed by policy.

Invariants to check:
- Identical logical value → identical business outcome, unless a **wire-size policy differs**.
- Zero bypasses across chunk boundaries.
- Zero reliance on spoofed `Content-Length`.
- Identical error classification when exceeding the same **decoded-size budget**.
- Zero side effects on rejection.
- Zero double-decoding altering identity.

### 25.1. Do not demand identical results when policies differ

A compressed body and an uncompressed body differ in wire bytes. If the edge enforces a wire limit, outcomes may legitimately differ. What must be proven is that **all published limit layers and runtime policies align**, not "every representation returns the exact same HTTP status".

### 25.2. JSON Unicode escapes change source byte count

```json
{"name": "A"}
```

and:

```json
{"name": "\u0041"}
```

parse into the same Unicode value `"A"`. If schema max length applies to the **decoded value**, outcomes must match; if body byte limits apply to **raw source bytes**, the two requests can cross thresholds differently. Fuzzers must record **which layer is being measured**.

## 26. Stateful fuzzing: rejection must leave zero partial state

An endpoint importing records or uploading files may span multiple steps:
1. Parse input.
2. Write temporary file.
3. Create DB draft.
4. Call dependent service.
5. Publish event.
6. Return response.

If a request exceeds limits at step 3, verify which side effects happened and whether rollback/cleanup succeeded cleanly.

### 26.1. A safe stateful sequence

Test inside a sandbox:
- Send a valid request creating 1 resource.
- Send an oversized request expecting rejection.
- Verify resource count is unchanged.
- Verify no temporary files linger.
- Send another valid request expecting success.
- Verify no locks/transactions/session state leaked from the failed run.
- Verify audit events record a rejection, never "created".
- Confirm idempotency key/retry behavior.

### 26.2. Failure after partial processing

If an API uses streaming imports committing in batches, "whole-request atomicity" may not be the contract. In that case, document **partial success semantics**, checkpoints, failure reports, and cleanup clearly. Never assume every bulk import rolls back completely when one field is oversized.

### 26.3. Multi-tenant isolation

If tenant A sends an oversized input, the system must never:
- Expose A's data to user B.
- Reuse DB connection/session state across tenants.
- Cancel tenant B's jobs outside policy.
- Exhaust the whole system when tenant quotas exist.
- Log A's content into tenant B's dashboard.

Size limits contribute to availability isolation, yet **authorization must remain independent**.

## 27. Error contracts: oversized inputs must be rejected safely and predictably

An error response may use Problem Details:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
```

```json
{
  "type": "https://api.example.com/problems/payload-too-large",
  "title": "Payload too large",
  "status": 413,
  "code": "PAYLOAD_TOO_LARGE",
  "request_id": "req_example_42"
}
```

**Requirements:**
- Stable public error code.
- HTTP status matching the rejecting boundary.
- Never echo raw input.
- No stack traces, SQL text, DB constraint names, or internal filesystem paths.
- Request ID generated/validated by trusted ingress.
- Do not leak sensitive max-size policies beyond what the API contract publishes.
- Do not log payloads on rejection.

### 27.1. Rejection may happen before route handlers

Proxies/CDNs may return their own 413 with a different shape than the application if no edge error adapter is configured. Do not weaken limits just to make the backend handle every oversized request; define a clear **edge error contract** and test the actual failing layer.

### 27.2. 5xx is an important signal

If a 121-character field causes the API to:
- Throw an unhandled exception,
- Return 500,
- Crash a worker,
- Hang the request, or
- Fail open and persist a truncated DB value,

… that is a failure requiring investigation. **Fuzzers only verify behavior**; they do not prove exploitability. Root-cause triage must inspect parsers, memory, dependencies, validation ordering, and side effects.

## 28. Instrumentation: measure what matters without logging raw payloads

An oversized-input fuzz campaign should measure per case:
- Case ID/seed.
- Operation/route template.
- Field/shape category.
- Raw byte count and decoded bytes (if known).
- Max depth/array length.
- Expected vs observed HTTP status/error code.
- Wall-clock latency.
- Peak memory/allocations if supported by the harness.
- CPU or request budgets if needed.
- Side-effect count.
- Trace/request ID.
- Parser/library version.
- Sanitized reproduction reference.

### 28.1. Example test event free of raw user text

```json
{
  "test_case": "label_utf8_bytes_n_plus_one",
  "operation": "notes.create",
  "input_shape": "json_object",
  "raw_body_bytes": 294,
  "decoded_label_codepoints": 65,
  "decoded_label_utf8_bytes": 260,
  "expected_code": "FIELD_TOO_LARGE",
  "observed_code": "FIELD_TOO_LARGE",
  "side_effects": 0,
  "duration_ms": 9
}
```

The numbers here are **illustrative**; in real tests, measure them from actual payloads/responses. Never estimate `raw_body_bytes` and report it as exact.

### 28.2. Post-error telemetry must not amplify load

Never serialize entire untrusted bodies into logs when a parser fails. An oversized request must never generate a log event larger than the request itself. Log short, capped, structured metadata to a safe sink.

### 28.3. Separate rejection metrics from internal failures

- `input_rejections_total{reason="FIELD_TOO_LONG"}`.
- `http_requests_total` by status family.
- `unexpected_parser_failures_total`.
- `request_body_bytes` histogram with fixed buckets.
- `request_duration_seconds` histogram.
- `upload_rejection_cleanup_failures_total` if applicable.

Never put payloads, IPs, request IDs, or full URLs into Prometheus labels due to cardinality and privacy.

## 29. Distributed services, queues, and deferred processing

An HTTP edge capping request bodies does not protect every consumer:

```text
Browser -> HTTP API -> DB/queue -> background worker -> ZIP/XML/PDF
                 |                            |
             8 KiB input                 expanded data
```

An event may:
- Originate from another source bypassing the HTTP API.
- Be transformed into a larger message.
- Be parsed by a different library at the consumer.
- Carry base64/compressed data that expands downstream.
- Be replayed multiple times.
- Fan out into many jobs or downstream requests.

### 29.1. Consumers must never blindly trust producers

Every consumer should enforce:
- Message size limits.
- Schema and version validation.
- Max nesting/collection counts.
- Operation timeouts and concurrency quotas.
- Retry budgets/dead-letter policies.
- Idempotency/dedup by business event ID.
- Per-tenant authorization or trusted origin mappings.
- Output file/report size caps.

A producer with valid input checks today can change versions tomorrow. **Never cite "already validated upstream" to skip consumer guards.**

### 29.2. Retry storms and oversized messages

If a worker repeatedly retries a large message causing OOM, the queue can enter a **poison-message loop**. Solutions:
1. Capped retry counts and exponential backoff.
2. Distinguish permanent validation failures from transient dependency outages.
3. Dead-letter or quarantine per privacy policy.
4. Never log raw messages.
5. Alert by stable category and source identity.
6. Tune visibility timeouts/quotas to workload.
7. Never silently truncate and treat the message as valid.

### 29.3. When a small valid request produces oversized output

A tiny request can ask to export an entire tenant's dataset. Input stays under size limits yet **output and CPU** exceed budgets.

Use pagination, asynchronous jobs, export row/byte quotas, bounded streaming, and resource authorization. Oversized fuzzing must check **output amplification**, not just input bytes.

## 30. Differential fuzzing across edge, application, and downstream parsers

**Differential fuzzing** tests whether representations processed by multiple components yield identical semantic decisions.

Example for a JSON request:
- CDN/WAF reads HTTP framing.
- Gateway decodes content.
- Application JSON parser parses body.
- Schema validator checks fields.
- Repository/queue consumer uses fields.

If the gateway sees a field as a string while the backend sees an array, validation and execution can diverge.

### 30.1. Invariants to uphold

- No layer executes out-of-contract data already rejected by the responsible layer.
- Edge-rejected requests never trigger side effects in the application.
- Application-rejected bodies never enqueue messages to workers.
- Tenant identity comes from authentication context, never from JSON fields with duplicate semantics.
- Proxy/backend agree on HTTP framing and request-splitting rules.
- Decompressed byte caps are enforced at the layer actually decompressing.
- Library upgrades never silently alter parsing defaults without regression tests.

### 30.2. Use controlled valid/invalid fixtures, never fuzz public endpoints blindly

Build small cases:
- Differing JSON whitespace/layouts.
- Duplicate parameters.
- Request bodies split across varied chunks in the test harness.
- Content-Type/charset mismatches.
- Bad Content-Encoding in a sandbox.
- Nested JSON near depth limits.
- Header/query sizes near configured caps.
- `N+1`-byte bodies against local integration servers.

**Never fire malformed HTTP request-smuggling tests at public systems.** Deep HTTP framing tests belong strictly on authorized topologies and targets with explicit safety guardrails.

## 31. CSV, spreadsheet, and log sinks: size is not safety encoding

Consider a CSV export with a field thousands of characters long. Fuzzing must check:
- Max field bytes/code points.
- Max rows and columns.
- CSV quoting/escaping.
- UTF-8 output.
- Spreadsheet formula policies.
- Output file size.
- Streaming writes.
- Never logging raw cell contents.

A value starting with a spreadsheet formula trigger needs a **formula-injection policy** even when the field is just one character long.

### 31.1. Length fuzzing does not replace CSV formula defenses

Do not defend CSVs by claiming "cells are capped at 32 characters". Small values can still act as formula triggers when opened in spreadsheet applications. Use proper CSV serialization and spreadsheet export policies; recognize that CSV quoting alone does not block formula execution in all spreadsheet apps.

### 31.2. Oversized logs are a separate sink

If validation errors log:

```python
# AVOID:
logger.error("Invalid input: %s", raw_input)
```

large inputs can flood logs and inject secrets/control characters. Instead:

```python
logger.warning(
    "Input rejected",
    extra={
        "reason": "FIELD_TOO_LONG",
        "input_size_bucket": "1-4kb",
        "operation": "customer.create",
    },
)
```

Still verify logging formatters/collectors for sanitization and access control; code-generated metadata fields are not automatically safe if keys come from users.

## 32. Controlled performance fuzzing: measuring limits without causing bottlenecks

A small performance campaign can check latency as inputs grow step by step.

Example (generating zero external load):

```python
from time import perf_counter

def measure_local_validator(validator, values):
    outcomes = []

    for label, value in values.items():
        start = perf_counter()

        try:
            validator(value)
            result = "accepted"
        except InputRejected as exc:
            result = exc.public_code

        elapsed_ms = (perf_counter() - start) * 1000

        outcomes.append({
            "case": label,
            "chars": len(value),
            "elapsed_ms": elapsed_ms,
            "outcome": result,
        })

    return outcomes

cases = {
    "small": "A" * 16,
    "near_limit": "A" * 120,
    "over_limit": "A" * 121,
    "moderate_over_limit": "A" * 256,
}
local_results = measure_local_validator(validate_label, cases)
```

**This is an illustrative measurement on a tiny function**, not a rigorous benchmark; real benchmarks need multiple iterations, runtime warm-up, noise control, and harness deadlines/budgets when testing hang-prone parsers.

### 32.1. Time-based tests are prone to flakiness

Assertions like "validator must finish under 1 ms on all CI runners" often fail due to:
- CPU contention.
- JIT/warm-up.
- Garbage collection.
- Container limits.
- Clock resolution.
- I/O noise.

In unit tests, prioritize **correctness invariants**. For performance tests, use stable benchmark rigs, percentile/variance tolerances, and empirically grounded resource ceilings.

### 32.2. ReDoS fuzzing should isolate processes

A pathological regex can hang a thread/process. When testing:
- Run in a separate process with a timeout.
- Bound RAM/CPU.
- Stop the campaign if any case crosses the deadline.
- Record minimized inputs and regex pattern versions in private issues.
- Never run with unbounded input sizes.
- Fix the regex/algorithm rather than relying solely on external request timeouts.

**Never treat an HTTP timeout as proof that backend computation stopped**; test actual cancellation.

## 33. Corpus structure and bug reproduction

A good corpus should be **small, categorized, and reproducible**.

Example case catalog:

```text
case_id: note_ascii_exact_limit
boundary: application_field
unit: codepoints
limit: 120
generator: ascii_repeat
size: 120
expected: accepted

case_id: note_utf8_over_byte_limit
boundary: application_field
unit: utf8_bytes
limit: 256
generator: emoji_repeat
size: 260
expected: FIELD_TOO_LARGE

case_id: json_depth_limit_plus_one
boundary: json_structure
unit: depth
limit: 8
generator: nested_arrays
size: 9
expected: TOO_DEEP
```

This illustrates **test data documentation**, not a required metadata file format. In real suites, each case needs a deterministic fixture or generator seed.

### 33.1. Metadata to store

- Case ID.
- Input generator and seed.
- Module/function/parser version.
- Boundary/limit/unit.
- Actual measured size/depth/count.
- Expected code/status/side effect.
- Observed outcome.
- Reproducer location in the test repository.
- Regression issue ID.
- Test environment/SLO budgets.

Never store secrets, PII, full auth headers, or raw payloads if a generator can recreate the fixture.

### 33.2. Minimization (shrinking) beats giant payloads

Suppose an 8 KiB input crashes a parser. **Shrink** it to discover:
- The smallest structure still reproducing the crash.
- Which parser rule triggers the fault.
- Which parts of the input are irrelevant.
- The resource cost needed to reproduce.

A reproducer of a few hundred bytes is far easier to debug and keep in CI than an 8 GB binary blob.

### 33.3. Sensitive data in bug reports

Before attaching a testcase, check whether it contains:
- Access tokens/cookies.
- Personal records.
- Internal URLs/hostnames.
- Proprietary partner data.
- Prompts or documents holding secrets.
- Raw database dumps.

If so, construct a **synthetic fixture** preserving the bug's structural property; never copy real data into public issue trackers.

## 34. End-to-end oversized input testing matrix

| Test | Unit/threshold | Expected outcome | Security invariant |
| --- | --- | --- | --- |
| ASCII text `N-1` | Code points | Accept | Data intact |
| ASCII text `N` | Code points | Accept | No truncation |
| ASCII text `N+1` | Code points | Reject | Zero side effects |
| Multi-byte UTF-8 at byte limit | Bytes | Accept | No Unicode corruption |
| UTF-8 over byte limit | Bytes | Reject | Proper error code |
| Unicode combining sequence | Representation | Per contract | Consistent canonicalization |
| Invalid UTF-8 | Encoding | Reject if policy strict | No parser ambiguity |
| Lone surrogate in runtime string | Unicode legality | Reject | No crash |
| NUL/control chars | Domain policy | Reject if disallowed | No log injection |
| Empty field | Business min length | Per contract | No auto-conversion |
| Wrong type | JSON schema | Reject | No implicit cast |
| Raw JSON `N+1` | Bytes | Reject | Parser/resources bounded |
| JSON depth `D+1` | Nesting | Reject | No stack overflow |
| JSON array `L+1` | Item count | Reject | No DB fan-out |
| JSON object many keys | Key count | Reject | No unbounded validation |
| Duplicate security-critical keys | Parser semantics | Reject per policy | No value mismatch |
| Oversized header value | Header limit | Edge reject | No raw header reflection |
| Too many headers | Count/bytes | Edge reject | No worker exhaustion |
| Long query string | URI bytes | Appropriate 414/400 | No query parser DoS |
| Too many query params | Count | Reject | No quadratic parser behavior |
| Repeated query params | Semantics | Reject or deterministic | Validation/use share value |
| Chunked body across boundaries | Actual bytes | Same size policy | No chunking bypass |
| Compressed request | Expanded bytes | Reject over limit | No unbounded decompression |
| ZIP extracted bytes | Expanded bytes | Reject | Disk/CPU quotas |
| ZIP entry count | Entry count | Reject | No inode exhaustion |
| Multipart too many parts | Parts count | Reject | No temp file leak |
| Multipart single oversized file | File bytes | Reject | Temp cleanup |
| Over-limit filename | Metadata bytes | Reject | No path traversal |
| Deeply nested XML | Depth | Reject | Secure parser settings |
| XML DTD/entity policy | Parser feature | Reject/disable | No external resources |
| Near-limit regex input | Runtime/complexity | Bounded | No catastrophic backtracking |
| Long bound SQL value | Query resources | Bounded/reject | Remains parameterized |
| Oversized SQL `IN` list | Count | Reject | No raw SQL list concat |
| Deep NoSQL filter object | Structure | Reject | No operator injection |
| Deep/expensive GraphQL query | Cost | Reject | Resolver skips execution |
| Long OS CLI arg | Arg length | Reject | No shell fallback |
| Many-token prompt/doc | Tokens | Reject/truncate per policy | Tool permissions intact |
| Oversized queue message | Message bytes | Reject/dead-letter | No poison-message loop |
| Oversized export result | Rows/bytes | Bounded/async | No cross-tenant leak |
| Heavy request from user A | Tenant quota | Scoped limit | Tenant B stays healthy |
| Rejected then valid request | Stateful | Recovery | No lingering lock/partial state |
| Oversized input to logger | Log size | Safe metadata | No log forging/PII |
| Repeated rejected test cases | Event budget | Bounded logs/metrics | No telemetry DoS |
| Library/parser upgrade | Regression corpus | Same contract | No default drift |

**This matrix is a test-selection framework**, not a command to run all heavy tests simultaneously. Pick tests matching actual sinks and approved budgets; prioritize small deterministic cases in CI.

## 35. Case study A: note-creation API with an overly long title

An application exposes:

```http
POST /api/notes
Content-Type: application/json
```

Request:

```json
{
  "title": "Daily report",
  "body": "A short note"
}
```

Policy:
- Raw JSON body ≤ 8 KiB.
- `title` ≤ 120 code points and ≤ 256 UTF-8 bytes.
- `body` ≤ 4,000 code points.
- Sender must be authenticated.
- Notes belong strictly to the caller's tenant.
- SQL values must be parameterized.
- Clients cannot self-assign owner/admin fields.

### 35.1. Weak design

```python
# AVOID:
def create_note(request):
    title = request.json["title"][:120]  # silently truncate
    sql = (
        "INSERT INTO notes(title, tenant_id) VALUES ('"
        + title + "', '"
        + request.json["tenant_id"]
        + "')"
    )
    execute(sql)
```

Risks:
- Silent string truncation alters data.
- SQL concatenation (injection) despite length capping.
- Client-supplied tenant ID permits cross-tenant writes.
- No byte/body budgets.
- High request rates can overload logging/DB.
- No transaction rollback/error contract.

### 35.2. Target design

```mermaid
flowchart TD
    A["Authenticated client"] --> B["Gateway body byte limit"]
    B --> C["Bounded JSON parse"]
    C --> D["Schema + UTF-8/codepoint limits"]
    D --> E["Authz: trusted tenant principal"]
    E --> F["Parameterized INSERT + DB timeout"]
    F --> G["Safe response"]
    D --> H["Typed validation reject + no side effects"]
    I["Metrics: code/size bucket only"] --- H
    J["No raw payload in logs"] --- I
```

Tests:
1. 120 ASCII characters preserved intact.
2. 121 ASCII characters rejected.
3. 64 emoji (256 UTF-8 bytes) accepted if title domain permits.
4. 65 emoji (260 bytes) rejected.
5. 8 KiB JSON request handled within limit; 8 KiB+1 rejected at parser/edge.
6. Mistyped fields rejected.
7. Rejected requests create zero DB rows and publish zero events.
8. A valid request after a rejection still succeeds.
9. Queries use placeholders + bound values.
10. Callers cannot override tenant via body fields.
11. Error responses do not echo long titles.
12. Logs contain only reason codes and size buckets.

### 35.3. Differing limits are not a bug

A 120-ASCII title may pass while a 120-emoji title fails the **UTF-8 byte budget**. That is expected behavior when an API contract enforces both limits.

Document units clearly in API docs so frontends do not assume every "120 characters" will always be accepted.

## 36. Case study B: compressed file import into a reporting system

A reporting service accepts uploads of small compressed archives containing multiple CSV files. Risks:
- Small compressed archive expands to huge bytes.
- Numerous entries/rows/columns.
- Long CSV fields and dirty data.
- Spreadsheet formula semantics on export.
- Heavy DB writes.
- Temp disk and worker pool exhaustion.

### 36.1. Multi-layer budgets

Illustrative policy example:

```text
Upload request bytes <= 8 MiB
Single archive compressed <= 6 MiB
Extracted total bytes <= 24 MiB
Archive entry count <= 100
Nested archive depth <= 1
CSV row count <= 50_000
CSV field UTF-8 bytes <= 8 KiB
DB insert batch size <= 500
Importer wall time <= 30 seconds
Tenant concurrent imports <= 2
```

**Note:** This is a sample policy, not universal values. A small document can still consume excessive CPU depending on parser/regex/encoding; time limits and instrumentation remain necessary.

### 36.2. Proposed pipeline

```mermaid
flowchart TD
    A["Authorized upload"] --> B["Edge request size bound"]
    B --> C["Temp file with disk quota"]
    C --> D["Safe archive reader + entry count"]
    D --> E["Incremental extraction, max expanded bytes"]
    E --> F["CSV reader + row/field budgets"]
    F --> G["Schema/tenant authz"]
    G --> H["Bounded batch insert with SQL params"]
    H --> I["Commit/import completion"]
    E --> J["Reject, cleanup, audit"]
    F --> J
    G --> J
    K["No raw CSV payload in logs"] --- J
```

### 36.3. Bounded fuzzing

Do not generate multi-gigabyte real zip bombs. Use **synthetic compressed fixtures** whose expanded size barely crosses test policy (e.g., 64 KiB test limit, 65 KiB expanded fixture) inside a container with filesystem/CPU quotas.

Verify:
- Detector halts extraction immediately upon crossing the cap.
- Temporary files are deleted/marked failed per contract.
- Zero off-policy partial data commits.
- DB transactions roll back/segment safely.
- Queue retries do not create infinite loops.
- Zero cross-tenant access.
- Stable rejection reasons/logging.
- Subsequent valid imports still run normally.

**Test limit enforcement principles on small fixtures** without overloading test infrastructure.

## 37. Integrating fuzzing into CI/CD and security regressions

Not every fuzzing tier runs at the same stage.

| Stage | Suitable cases | Budget |
| --- | --- | --- |
| Unit tests per commit | `N-1`/`N`/`N+1`, wrong types, Unicode, parser wrappers | Very small, deterministic |
| Property tests per PR | Bounded generators, seeds, schema invariants | Example/time caps |
| Integration tests | Gateway/app parser size limits, error mapping, DB state | Local/ephemeral isolated services |
| Scheduled security tests | Larger corpus, performance trends, parser libraries | Dedicated isolated runner |
| Pre-release soak/stress | Approved long-running capacity tests | Monitored test infra |
| Post-release monitoring | 413/422/500 rates, latency, queues, memory | Monitoring, no destructive load |

### 37.1. Start with clear-outcome tests, not unbounded fuzzing

A unit test checking 256/257 UTF-8 bytes runs in milliseconds and guards a concrete regression. Never replace it with a random fuzzer spinning through millions of strings without guaranteeing it hits the exact boundary.

### 37.2. Random seeds and reproducers

For property-based libraries:
- Record the seed or save the shrunk testcase.
- Record package/runtime/parser versions.
- Cap `max_examples`.
- Save failures as synthetic fixtures.
- Never save sensitive production payloads.
- Create a fixed regression test after fixing bugs.
- Re-verify measurement conventions in the right unit.

Non-reproducible random tests are hard to fix, especially when bugs hinge on Unicode normalization, streaming boundaries, or thread timing.

### 37.3. Timeouts are not a license to leave workers hung

CI runners must enforce:
- Per-case deadlines.
- Per-process/memory quotas when testing unpredictable parsers.
- Overall job timeouts.
- Cleanup/kill behavior.
- Log size caps.
- No calls to out-of-scope external endpoints.
- No unbounded archives/files written to disk.

If a suite flags a hang-prone test, isolate the process, bound resources, and create a minimized reproducer.

## 38. Failure classification: triage the right layer before fixing

Oversized-input tests can fail in several ways:

| Symptom | Likely cause | First investigation step |
| --- | --- | --- |
| `N+1` accepted | Missing size/domain validation | Check units and validation order |
| `N` rejected | Contract error or unit mismatch | Bytes vs code points, normalization |
| 413 after RAM spike | Body limit applied too late | Proxy/parser buffering |
| 500 on invalid JSON | Unhandled parser exception | Error mapping + parser safeguards |
| Handler hangs | Regex/parser/DB cost | Time profiling + bounded isolation |
| Worker crash/OOM | Expansion/unbounded allocation | Parser/decompression budgets |
| Input truncated | Hidden transformation | Check identity/DB schema semantics |
| Duplicate field bypass | Differing parsers disagree | Normalize/strict duplicate policy |
| Rejected upload leaves temp file | Incomplete cleanup | Temp storage/finalizer paths |
| Failed import committed rows | Partial state | Transaction/import contract |
| Subsequent valid request fails | Leaked state/connection | Connection and transaction cleanup |
| Cross-tenant impact | Shared quotas/authorization | Per-tenant isolation |
| 5xx only after gzip | Missing expanded-size budget | Content decoding pipeline |
| Logs exceed request bytes | Log amplification | Log body suppression/event caps |
| Error exposes stack/SQL | Diagnostic leakage | Safe error catalog |
| HTTP parser differs from proxy | Framing/encoding mismatch | Test actual proxy chain |

### 38.1. Separate root causes from symptoms

A 500 on a long input can result from:
- Null pointer post-truncation.
- DB column size mismatch.
- OOM inside the JSON parser.
- Regex backtracking.
- File writer hitting disk quota.
- Service timeout.
- External API limit.

Do not rush to "fix" by blocking any input containing a few suspicious characters. Identify the **boundary missing a limit or the faulty parser behavior**, while preserving valid data per business contract.

### 38.2. Shrink testcases before adding to regression suites

If a bug appears only at 8,001 bytes, keep a minimal near-boundary case. If it requires 65 levels of nesting, save a 65-level fixture with minimal bytes; never attach the full original request containing secrets.

### 38.3. Error codes and logging after the fix

After remediation, confirm:
- Public errors are stable.
- Internal alerts carry sufficient troubleshooting info.
- No raw inputs logged.
- Crash dumps do not expose PII/secrets beyond policy.
- Telemetry is not flooded by tests.
- All related parser paths have regression coverage.

## 39. Anti-patterns to avoid

| Anti-pattern | Why insufficient/unsafe? | Alternative |
| --- | --- | --- |
| Fuzz only `"A"*N` | Misses Unicode, structure, compression | Boundary families across units |
| Send 1 GB test for 256 B max field | Wastes resources/hurts CI | `N-1`/`N`/`N+1` and bounded multiples |
| Run unbounded fuzzer on production | Risk of DoS/scope violation | Local/ephemeral/approved staging |
| Limit only `Content-Length` | Chunking/decoding differs | Bound actual read bytes |
| Limit body in controller post-parse | Parser already allocated | Gateway/parser/bounded streaming |
| Compare `len` without stating unit | Python/JS/DB semantics differ | Document bytes/codepoints/graphemes |
| Truncate oversized identifiers | Collisions/authorization drift | Reject per contract |
| Count 120 emoji as 120 UTF-8 bytes | Multi-byte emoji | Separate byte and code-point budgets |
| Limit only compressed bytes | Expanded output can be huge | Max decompressed bytes + cost |
| Ratio limit as sole defense | Absolute size can still exceed budget | Expanded byte cap, count/time |
| Cap only JSON total size | Deep/numerous nodes still expensive | Depth/nodes/field counts |
| Validate JSON post-parse without bounding parser | Parse stage can overload | Streaming/parser limits |
| Complex regex filtering long inputs | ReDoS | Simple parser/linear regex/length cap |
| Regex timeout at HTTP while compute continues | Worker keeps burning CPU | Test cancellation/isolated processing |
| Skip query limits because using ORM | Valid queries can still be costly | Timeouts/pagination/result caps |
| Parameterize SQL yet allow arbitrary sort names | SQL structure stays user-controlled | Allowlist identifiers |
| Treat whole JSON object as bound NoSQL value | Query operators can be controlled | Typed filter schema |
| Use `shell=False` then pass arbitrary options | Argument injection | Fixed tool/options/path policy |
| Trust worker because API validated | Second-order bypass | Consumer-side limits |
| Drop authorization under overload | Weakens security boundary | Fail-safe security policies |
| Assert only status 413 | Misses memory/side effects | Resource + state assertions |
| Lump 400/413/422/500 into one error | Loses semantics and diagnostics | Stable error mapping |
| Echo raw oversized input in errors | Disclosure/reflection/log abuse | Safe public codes |
| Log full requests on parser failure | Log/PII DoS | Size buckets + structured metadata |
| Unbounded corpus/seeds | Flaky/unbounded CI | Max examples/time/bytes |
| Discard minimized reproducers | Bugs recur | Regression fixtures |
| Measure "input size" via raw Content-Length | Not actual decoded bytes | Measure at the exact boundary |
| Fuzz only inputs, ignore outputs | Fan-out/export amplification | Output rows/bytes/time limits |
| Skip cleanup testing | Temp files/transactions leak | Stateful tests |
| Forget false-positive tests | Breaks valid data | Boundary accept cases |
| Rely on status without measuring resources | 413 might fire too late | Observability/limits |

## 40. Review checklist: oversized input fuzzing

1. **Scope:** Is the target authorized for testing?
2. **Safety:** Are max generated bytes, attempts, concurrency, and timeouts enforced?
3. **Isolation:** Using local/ephemeral test services and synthetic data?
4. **Contract:** Which limits, which units, and at which layers?
5. **Boundary cases:** Included `N-1`/`N`/`N+1`?
6. **Body bytes:** Do gateway/server limit actual reads?
7. **Headers:** Max headers/bytes and cookie limits?
8. **URI:** Path/query length and parameter count?
9. **HTTP framing:** Do proxy/backend share consistent behavior?
10. **Compressed bodies:** Decoded-byte caps/ratios/costs?
11. **Unicode:** Distinguished bytes/code points/code units/graphemes?
12. **Normalization:** Does validation occur before data is consumed under canonical contracts?
13. **Strings:** Min/max lengths, allowed characters, no silent truncation?
14. **JSON:** Byte/depth/node/field/array limits?
15. **Duplicate keys:** Do layers share semantics and policies?
16. **XML:** DTD/external entities/depth/expansion policies?
17. **Multipart:** Max parts/files/individual bytes/total bytes?
18. **Archives:** Expanded bytes/count/depth/disk quotas?
19. **CSV:** Max rows/fields/field lengths, formula policies?
20. **Regex:** Tested runtime growth to prevent catastrophic backtracking?
21. **SQL:** Values remain bound parameters even when very long?
22. **Dynamic SQL:** Identifiers/operators/ORDER BY allowlisted?
23. **Query limits:** Statement timeouts/pagination/result budgets?
24. **NoSQL:** Operators/field names code-determined?
25. **GraphQL:** Depth/complexity and resolver costs?
26. **OS processes:** `argv`/no shell, option/path policies, and timeouts?
27. **LDAP/XPath:** Proper filter escaping/variables and resource budgets?
28. **Template/HTML/XML:** Safe output APIs and render limits?
29. **LLM:** Token/context/tool-result budgets and tool permissions?
30. **Queues:** Consumer-side checks, retries, and poison-message handling?
31. **Outputs:** Export/file/PDF/DB results bounded?
32. **Streaming:** Early rejection and cleanup active?
33. **Authorization:** Tenant/owner checks independent of input size?
34. **Atomicity:** Rejected inputs produce zero side effects?
35. **State recovery:** Valid requests after rejections still succeed?
36. **Error codes:** `413`/`400`/`422`/`429`/`5xx` mapped per boundary?
37. **Info leaks:** Public errors free of stacks/SQL/secrets/raw payloads?
38. **Logs:** Never log full bodies; finite metric labels?
39. **Resources:** CPU/RAM/disk/connection pools measured at the right stages?
40. **Regressions:** Seeds, shrinking, corpora, and parser versions recorded?
41. **CI:** Bounded functional fuzzing separated from performance tests?
42. **Proxy integration:** Tested across realistic topology when needed?
43. **Availability:** Fuzz campaigns stay within test environment budgets?
44. **False positives:** Valid near-limit data is not wrongly rejected?
45. **Version upgrades:** Regressions re-run when changing frameworks/parsers?
46. **Incidents:** Runbooks exist for crashes/OOM/timeouts and data exposure?
47. **Ownership:** Clear owners maintaining limits and alerts?
48. **Proof:** Verified data/syntax and permissions remain safe post-test?

## 41. Self-assessment questions

1. How does oversized input fuzzing differ from SQL injection fuzzing?
2. Why doesn't a very long string automatically prove injection?
3. When does a `413` still fail to prove an application is resource-safe?
4. How do bytes, code points, and grapheme clusters differ?
5. Why does `"😀".length` in JavaScript differ from `len("😀")` in Python?
6. If a field allows max 128 code points yet max 256 UTF-8 bytes, what should be tested?
7. Should over-limit strings be silently truncated? Why or why not?
8. Which layers need body byte limits before schema validation runs?
9. Why is trusting `Content-Length` alone wrong?
10. How do chunk boundaries affect byte measurement?
11. What cases use `431` and `414`?
12. Why can many query parameters pose a risk even when each value is tiny?
13. How does JSON depth differ from JSON body bytes?
14. Why doesn't validation after `json.loads` protect the full parse stage?
15. How do duplicate JSON keys impact semantics across gateway/app?
16. When does XML entity expansion cause amplification?
17. Why isn't XXE fixed by capping text length?
18. How can a small compressed body consume huge resources?
19. Why is checking compression ratio alone insufficient?
20. What count/byte limits does multipart upload require?
21. Where should an archive reader bound extracted bytes?
22. Does filename length validation replace path traversal defenses?
23. What is ReDoS and why can length caps fall short?
24. Do prepared statements guarantee low DB resource usage?
25. What policies do oversized `LIKE`/`IN` lists require?
26. Can a small nested NoSQL object cause operator injection?
27. How does GraphQL query complexity differ from input bytes?
28. OS `argv` arrays protect shell syntax—what do they leave unprotected?
29. Do prompt token budgets replace prompt-injection defenses?
30. Why must queue consumers re-validate sizes even when producers already did?
31. What is the benefit of `N-1`/`N`/`N+1` tests?
32. How does property-based fuzzing differ from deterministic boundary tests?
33. How do Hypothesis seeds/shrinking help explain failures?
34. Why should tests use small fixtures instead of massive compressed archives?
35. What invariants can metamorphic fuzzing check across chunked data?
36. Which side effects can a rejected request still leave behind?
37. Why is testing a valid request right after a rejection important?
38. How should a 500 response on an oversized input be classified?
39. What missing guard does a memory spike when returning 413 suggest?
40. Why must error responses never echo raw oversized values?
41. How should test telemetry avoid raw payloads and high-cardinality metric labels?
42. How can a fuzzer DoS its own runner?
43. What limits should be verified on export/report jobs?
44. Why shouldn't tenant A exceeding a size quota impact tenant B?
45. When should a campaign halt and produce a minimized reproducer?
46. Which cases belong in CI, and where should performance fuzzing run?
47. Which regressions should run after upgrading a JSON/XML parser version?
48. Which injection defenses remain mandatory even after size limits are met?

## 42. Summary

**Oversized input fuzzing** tests points where overly large, deep, numerous, or expensive inputs can cause applications to misbehave. A sound program starts not by firing gigantic payloads, but from **unit-explicit limit contracts**, `N-1`/`N`/`N+1` cases, generators with **max examples/bytes/time**, authorized environments, and **invariants over resources, data, and permissions**.

Enforce limits across **multiple layers**: HTTP edge/body/headers, streaming reads, decompression, JSON/XML/multipart parsers, schema/domain, databases/queues/OS tools, output rendering, and AI/tool workflows. Distinguish wire bytes, UTF-8 bytes, Unicode code points, nesting depth, part counts, expanded size, and query complexity. A limit checked too late can return the right status yet **still consume resources prior to rejection**.

In code, prefer bounded APIs, domain validators, bounded streaming/decompression, and controlled serializers. Unit tests verify near-threshold values; property tests generate bounded variants; integration tests confirm gateways/routes/DBs/queues reject out-of-contract requests with zero side effects. Measure CPU, RAM, latency, and event volume; emit stable error codes, avoid logging raw oversized inputs, and keep minimal regression reproducers.

**Size is not an injection-prevention mechanism.** A short input can still cause SQL/NoSQL/XPath/template/command injection; a long bound input can still cause availability issues. Maintain **parameterization, typed query builders, safe `argv`, XPath variables, output encoding, authorization, least privilege, parser security configurations, and resource budgets** together.

**Core code review question:** "Have we defined limits in exact units **before parsers allocate or expand data**, tested near-boundary thresholds in budgeted environments, and proven rejected requests produce zero side effects, leaks, or permission crossings—while all valid data remains intact?"

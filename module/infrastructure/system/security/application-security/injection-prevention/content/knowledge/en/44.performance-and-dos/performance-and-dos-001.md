# Input size limit: limiting input size to reduce DoS and injection risks

## 1. What is an input size limit?

An **input size limit** is a set of **measurable and enforceable** constraints on the amount of data a system accepts, decodes, parses, stores, or passes to downstream processors. Limits can apply to **HTTP requests, headers, URLs, JSON, forms, file uploads, archives, images/PDFs, batch APIs, query results, expressions, LLM prompts, and content arriving from queues/webhooks**.

In the **Performance and DoS** chapter of the **Injection Prevention** module, input limits serve two related goals:

1. **Mitigating resource-exhaustion attacks** (Denial of Service – DoS): preventing a single request or a group of requests from consuming uncontrolled CPU, RAM, disk, network, connections, or processing time.
2. **Reducing the surface for injection and parser abuse:** limiting the data and complexity fed into interpreters such as SQL/NoSQL, regex engines, XML parsers, template engines, command-line tools, HTML renderers, or LLM contexts.

However, **size limits are not a standalone injection prevention control**. A very short value can still break a SQL query if the code concatenates strings, or become a forged instruction in an LLM context. You must still apply **parameterization, validation, contextual encoding, authorization, and sandboxing at the appropriate trust boundaries**.

### Introductory example

A search endpoint receives JSON:

```json
{
  "searchText": "security engineering",
  "filters": ["OPEN", "PAID"],
  "pageSize": 50
}
```

The endpoint may be protected with SQL bound parameters, yet still suffer DoS if it accepts:

- A JSON body of hundreds of megabytes.
- A `filters` array with millions of elements.
- An overly long `searchText` passed into a CPU-intensive regex/full-text parser.
- An excessively large `pageSize` causing the DB to return massive amounts of data.
- Many concurrent requests, each tying up a worker for a long duration.

**A single `body <= 1 MiB` limit is not enough** if small compressed data expands to 1 GiB after decompression, or if tiny JSON has deeply nested structures that cause expensive processing. This lesson builds an approach to defining **multi-dimensional budgets** and verifying them at every transformation step.

## 2. Learning objectives

After this lesson, you will be able to:

1. Distinguish between **wire size, decompressed size, decoded bytes, character count, element count, and computational cost**.
2. Design limits per **endpoint, field, tenant, operation, and data format** rather than relying on a single system-wide default number.
3. Enforce limits **before buffering the entire input** and before expensive parse/normalize operations.
4. Understand why **Content-Length, chunked transfer, compression, Unicode, JSON nesting, multipart, and archives** each require dedicated limits.
5. Constrain **batch size, query complexity, pagination, regex, XML/YAML, image/PDF parsing, and LLM tokens/tool loops**.
6. Coordinate limits across **CDN/WAF, reverse proxy, API gateway, application framework, worker, storage, and database**.
7. Write code examples and tests for **413 responses, EOF/streaming, exact-limit boundaries, malformed input, concurrency, and side effects**.
8. Track false positives, monitoring, alerting, and rollout paths for tightening/loosening limits without breaking legitimate users.

## 3. Threat model: what can an attacker control?

Not all input arrives via an HTTP body. Identify **inputs that can be influenced externally or by a less-trusted component**:

| Source | Examples | Resources that can be consumed |
| --- | --- | --- |
| HTTP request | Body, headers, cookies, URL, query params | Network, memory, parser CPU, connections |
| File upload | Images, PDFs, Office docs, audio/video | Disk, decompression CPU, parsers, subprocess memory |
| Multipart/form | Fields, filenames, multiple file parts | Parser state, temp disk, FDs |
| Webhook/queue | JSON/XML events, batch messages | Async workers, retries, memory, DLQ |
| Database-stored text | Reports, comments, user templates | Render/regex/SQL query cost |
| Remote API/tool | Web pages, retrieval chunks, browser results | Context window, tokenizer/LLM cost, secondary parsers |
| GraphQL/search DSL | Nested fields, filters, expressions | DB complexity, joins, recursion |
| Archive/compressed data | gzip, ZIP, TAR, nested formats | Expansion ratio, disk, memory, CPU |
| Protocol metadata | HTTP headers, TLS/session metadata | Header parsers, routing, HPACK/QPACK state |

### Adversary classes and unintentional faults

- **Active attacker:** tries an input that triggers large allocations or long processing; repeats it to exhaust the worker pool.
- **Legitimate but misconfigured client:** accidentally uploads a huge file or batches too many objects.
- **Faulty downstream dependency:** a service returns an oversized response or infinitely looping metadata.
- **Internal but not fully trusted sources:** queue messages or DB content that originated from users and are replayed in another step.

**A properly bounded single request does not guarantee service-wide DoS protection.** An attacker can send **very many** size-compliant requests; you also need rate limits, per-tenant quotas, concurrency budgets, and resource isolation.

## 4. Trust boundaries and size transformations

```mermaid
flowchart TD
    A["Client / webhook / queue / remote tool"] --> B["Edge: header/request/connection limits"]
    B --> C["Streaming ingress: encoded byte limit"]
    C --> D{"Content-Encoding / transfer decoding?"}
    D --> E["Bounded decompression / decoded bytes"]
    E --> F["Parser quotas: depth, tokens, fields, parts"]
    F --> G["Schema & semantic budgets: strings, arrays, queries"]
    G --> H["AuthZ, operation/resource policy"]
    H --> I["Downstream: DB / regex / template / file / LLM"]
    I --> J["Bounded result + output validation"]
    C -.-> M["Structured size/denial telemetry"]
    E -.-> M
    F -.-> M
    G -.-> M
    I -.-> M
```

For example, a request with `Content-Encoding: gzip`:

```text
HTTP header & transport framing
       ↓
compressed payload bytes
       ↓ bounded decompressor
uncompressed bytes
       ↓ UTF-8 decoding
text/code points
       ↓ JSON parser
object nodes, keys, arrays, nesting depth
       ↓ business processing
database rows, regex operations, response bytes
```

**Limits must be placed at the appropriate boundaries.** Checking only the `Content-Length` of compressed data does not bound RAM after decompression. Checking only `len(parsed_json)` on a Python object fails to account for bytes, nested node counts, or prior parser cost.

## 5. Six metrics that cannot be used interchangeably

| Metric | Meaning | Where to measure? |
| --- | --- | --- |
| **Wire/encoded bytes** | Data arriving at the ingress layer, after proxy-dependent framing | Proxy/request stream counter |
| **Decoded/uncompressed bytes** | Size after decompression/transfer/content decoding | Bounded decompressor |
| **Text bytes** | UTF-8 bytes of a string after decoding | UTF-8 encoder/decoder |
| **Text length** | Code points or UTF-16 code units/grapheme clusters | Contract-aligned validator |
| **Structural complexity** | JSON nodes, depth, keys, fields, elements, expressions | Streaming parser/AST validator |
| **Execution cost** | CPU, memory, DB rows, regex steps, output bytes, tokens | Worker/runtime/DB/LLM quotas |

For instance, the letter `é` can be **one Unicode code point** while occupying multiple bytes in UTF-8; its decomposed version `e` + combining mark has a different code-point count. An emoji can take **two UTF-16 code units** in JavaScript `string.length`. Do not arbitrarily treat `length` as a "byte limit".

### Designing a "limit vector"

```yaml
# Illustrative policy, not a runnable framework configuration.
operation: search-orders
ingress:
  maxEncodedBodyBytes: 65536
  allowCompression: false
schema:
  maxSearchTextCodePoints: 256
  maxFilterItems: 20
  maxJsonDepth: 12
  maxTotalFields: 80
execution:
  maxPageSize: 100
  maxBatchConcurrency: 4
  maxDbDurationMs: 2000
  maxResponseBytes: 1048576
```

These numbers are only **fixtures to illustrate limit relationships**, not universal security standards. Choose limits after measuring legitimate traffic distributions, endpoint semantics, and actual resource capacity.

## 6. Setting limits using a resource budget formula

A simple model for memory usage when multiple requests are processed concurrently:

\[
M_\text{peak} \approx N_\text{concurrent} \times
(B_\text{buffer} + M_\text{parse} + M_\text{working}) + M_\text{base}.
\]

Where:

- \(N_\text{concurrent}\): number of requests/jobs processed concurrently.
- \(B_\text{buffer}\): bytes buffered in the app/SDK/proxy.
- \(M_\text{parse}\): additional memory when building the AST/object graph.
- \(M_\text{working}\): memory for business logic and intermediate results.
- \(M_\text{base}\): baseline memory of the process/runtime.

This is a **qualitative estimate**, not a guaranteed upper bound: garbage collection, allocations, fragmentation, native libraries, and decompressors can push memory higher.

### Budgeting must be paired with concurrency limits

If each request is allowed to load up to `8 MiB` into memory, 200 concurrent requests can consume around `1.6 GiB` in buffers alone, before counting parser objects, query results, and overhead. Lowering the body limit or using streaming helps, but does not replace **concurrency/rate limits** and **worker memory quotas**.

### Limits by role and operation

An approved admin import can process a large batch via a **background job with quotas and backpressure**; a public search endpoint should accept a very small payload. Do not create a "global unlimited mode" just because one legitimate workflow requires large data.

## 7. Defining thresholds in bytes and unambiguous units

Terms like `KB` and `MB` can be ambiguous. Specify clearly:

- **kB** = 1,000 bytes, **MB** = 1,000,000 bytes.
- **KiB** = 1,024 bytes, **MiB** = 1,048,576 bytes.
- For frameworks accepting strings like `"1mb"`, verify **how that library/version interprets the byte count** rather than guessing from the name.

### Example unified contract

```text
Endpoint: POST /api/orders/search
Raw JSON body cap: 64 KiB (65,536 bytes)
JSON depth cap: 12
searchText: max 256 Unicode code points
filters: max 20 items
pageSize: integer 1..100
Combined query cost: bounded by pre-reviewed filters
Response: max 1 MiB or pagination envelope
```

For text fields, specify whether the limit counts **bytes, code points, or grapheme clusters**. For users entering diacritic-heavy Vietnamese text, emojis, or combining characters, inconsistent `len` semantics across Python, JavaScript, and Java can cause hard-to-reproduce validation errors.

### Always test both at-threshold and over-threshold conditions

Given limit \(L\):

| Byte count | Expected |
| --- | --- |
| \(L-1\) | Processed further if data is valid |
| \(L\) | Processed further if rule is **≤ L** |
| \(L+1\) | Rejected before expensive parsing/side effects |
| No pre-declared size | Streaming counter must still enforce the limit |
| Small declared header, large stream | Do not trust the header; stop when exceeded |

**Do not use Content-Length as the sole source of truth**, and do not allocate large buffers based on a number declared by the client.

## 8. Request line, URL, headers, and cookies also need limits

An application may cap the JSON body yet still suffer resource exhaustion from **very long URIs, excessive headers, or oversized cookies**. These inputs are often parsed by the proxy/framework before the handler runs.

### Different dimensions

| Input | Limit to consider | Consequence if missing |
| --- | --- | --- |
| URL/request target | Total bytes and segment count | Routing/decoding, logging, regex matching |
| Query string | Total bytes, key count, values per key | Parser allocations, filter explosion |
| Header section | Total bytes and field count | Header compression/parse memory |
| Individual header value | Appropriate bytes/characters | Huge cookies, authorization header abuse |
| Cookies | Total bytes, cookie pair count | Parser/lookup overhead |
| Form field names | Name bytes, distinct name count | Hash-map growth, duplicate handling |
| Route/path params | Max length per schema | Log/DB query/filename handling |

HTTP servers, reverse proxies, and protocol versions have different configuration knobs. **Request line, query string, header section, and individual field limits** should not be treated as a single knob.

### Common HTTP statuses

- **413 Content Too Large**: request content/body exceeds policy. Many codebases still use the older name `Payload Too Large`.
- **414 URI Too Long**: request target/URI is too long.
- **431 Request Header Fields Too Large**: header fields exceed policy.
- **400 Bad Request**: invalid framing/syntax, depending on error type.
- **422 Unprocessable Content** or **400**: syntactically valid data that violates the contract, such as too many array elements; pick a consistent convention.
- **429 Too Many Requests**: request rate/quota enforced; **does not replace** body/complexity limits.

**Do not assume every proxy returns the exact same code**: depending on configuration, an error may close the connection before the app sees the request. More important than the specific HTTP code is **preventing bypass into the parser/worker**.

### Overly long values can still enable injection even when small

For example, a header containing CR/LF or a URL containing encoded separators requires **context-appropriate validation/normalization**. Capping headers at 4 KiB may reduce log/CRLF injection impact, but does not prevent a short string from causing response splitting when a framework uses the wrong APIs.

## 9. `Content-Length`, chunked transfer, and enforcing limits while reading streams

`Content-Length` is size metadata at the HTTP framing layer. When valid, the server can use it to **reject early** if above the threshold; however, it cannot be relied on as the sole protection.

### Why?

1. Clients can send data via **chunked transfer** in HTTP/1.1 without declaring total body size up front.
2. HTTP/2 and HTTP/3 have different framing/streaming semantics that do not rely on headers the way HTTP/1.1 does.
3. A reverse proxy may decompress or transform the request before the app sees it.
4. Invalid or conflicting HTTP framing must be **handled consistently by the protocol parser**, avoiding interpretation mismatches across layers.
5. Slow requests can tie up connections/workers even with small byte totals: **read/idle/total deadlines** and max concurrent streams are needed.

### Correct pattern

```text
if validated Content-Length > limit:
    reject early

for each incoming chunk:
    if chunk_bytes > remaining_budget:
        reject and terminate/read cleanup according to server semantics
    account bytes
    stream to bounded parser or temporary storage
```

**Important:** subtracting from `remaining_budget` avoids integer overflow when computing `total + chunk.length` on small integer types. In Go/Java/Python/JS, use appropriate numeric types and comparisons; never cast untrusted values directly into overflow-prone integers.

### Do not hand-roll raw HTTP framing parsing

Manually parsing `Transfer-Encoding` and `Content-Length` headers in application code instead of using a standard HTTP stack can cause **desynchronization/request smuggling**. Ensure the gateway/server uses an up-to-date parser with consistent semantics across layers, and enforce **actual stream bytes** at the abstraction provided by the HTTP server.

### Stream rejection and cleanup

When a limit is exceeded, the handler should return a safe error and **close/drain the connection per runtime guidance**, preventing unread bytes from corrupting the next request or holding a worker indefinitely. Once over-limit is detected, **do not keep reading the rest of the payload just to log it**, as that itself can be abused.

## 10. Streaming, buffering, and backpressure

A common but risky pattern is:

```js
// Anti-pattern: collect the entire stream before checking.
const chunks = [];
for await (const chunk of request) {
  chunks.push(chunk);
}
const body = Buffer.concat(chunks);
if (body.length > MAX_BYTES) throw new Error("TOO_LARGE");
```

In this pattern, the limit check happens **after the memory has already been allocated**. A large payload can OOM the process before the `if` statement runs.

### Correct ordering pattern

```text
read a chunk
  → account chunk size against remaining budget
  → reject if over budget
  → only then keep/parse/write the accepted chunk
  → apply backpressure instead of buffering unbounded queues
```

**Backpressure** means the consumer accepts data only at the rate its processing/resources allow; the producer must not push indefinitely into intermediate buffers. Across HTTP, Node streams, Go `io.Reader`, Python async streams, or Java reactive publishers, exact mechanisms differ; test with the **actual framework and reverse proxy**.

### Do not write to a temp file first and cap disk later

Streaming to disk can also cause **disk exhaustion** without quotas. Ensure:

- A counter of bytes actually written.
- Per-job temp directories, disk quotas, and cleanup on failure.
- Limits on file descriptors and file parts.
- Never using raw client filenames/paths as write permissions/targets.
- If large uploads are legitimate, separate **staging storage, multipart upload quotas, and background validation**.

### Buffer allocations must still be bounded

A stream may emit a single very large chunk; compare against the remaining budget **before storing**, and when truncating or rejecting a chunk, do not copy excess bytes into a buffer. Never multiply or convert a client-declared size directly into `new byte[...]`.

## 11. Multipart/form-data: limiting total, per-part, and part counts

Form uploads often contain **multiple files and multiple fields**. Setting only `maxFileSize` is insufficient:

```text
Total multipart request ≤ policy total bytes
  ├─ number of parts ≤ maxParts
  ├─ number of files ≤ maxFiles
  ├─ each file bytes ≤ maxFileBytes
  ├─ each field text bytes ≤ maxFieldBytes
  ├─ filename/header bytes ≤ maxMetadataBytes
  └─ aggregate temp/output bytes ≤ disk quota
```

### An easily overlooked scenario

An API allows up to 5 MiB per file but does not cap **file count**. An attacker sends huge numbers of tiny files, causing the parser to create hundreds of thousands of temp objects and FDs even though each individual file is valid.

### Practical limits

| Control | Why |
| --- | --- |
| Total request bytes | Blocks out-of-bounds body size |
| Total parts/fields | Limits parser allocations and hash maps |
| File count | Limits FD/inode/temp storage overhead |
| Bytes per file | Blocks single oversized files |
| Field name/filename bytes | Prevents metadata abuse/log flooding |
| Number of headers per part | Multipart has per-part headers |
| Time-to-first-byte, read duration | Prevents tying up connections with slow uploads |
| MIME/format policy | Avoids feeding arbitrary bytes into every interpreter |
| Temp storage quota and cleanup | Mitigates disk exhaustion |

### Do not trust `Content-Type` or filename

Client-supplied MIME types are only **hints**. A file named `photo.png` can contain an archive, XML, or malformed parser input. Format detection must be byte- and time-bounded and executed in a quota-constrained sandboxed worker. **Filename** should be treated as display data, never directly determining server paths.

### Error messages must not leak paths

Responses should return error codes like `FILE_TOO_LARGE` or `TOO_MANY_PARTS` and the allowed limit if appropriate, without dumping temp filesystem paths, parser stack traces, or full file contents.

## 12. Compression: compression limits and decompression limits are two separate problems

A payload with a **small compressed size** can still expand into a **very large decoded size**; this is commonly called a *decompression bomb*. You cannot rely solely on `Content-Length` to infer parser cost.

### Metrics to consider

```text
compressed_bytes ≤ C_max
decompressed_bytes ≤ U_max
expansion_ratio = decompressed_bytes / max(1, compressed_bytes)
decompression_CPU_time ≤ T_max
memory_peak ≤ M_max
nesting_layers ≤ D_max
```

**Do not use expansion ratio as the sole control.** A 1-byte file cannot represent the same baseline as a 1 MiB file; tiny denominators make ratios swing wildly. You need an **absolute output byte cap**, time/memory caps, and optionally a ratio policy for extra sensitivity.

### Checks before and during decompression

1. Limit input bytes on the wire or in file storage.
2. Accept only supported compression formats.
3. Use a **streaming/bounded decompressor**; check output bytes **as they are produced**.
4. Do not decompress everything into RAM before counting.
5. Limit nested compression/decompression layers and subsequent parsing.
6. If a proxy decompresses automatically, verify **whether the proxy enforces a decoded byte limit** and which representation the app receives.

### When request compression is unnecessary

A small JSON API can **reject unsupported Content-Encoding** instead of exposing a decompression surface just because HTTP clients can send gzip. Return the appropriate framework status; for example, `415 Unsupported Media Type` when representation/encoding is unsupported may fit the API contract.

## 13. JSON parsing: small byte payloads can still create complex object graphs

After passing the body byte limit, a parser may still face:

- **Nesting depth:** deeply nested objects/arrays.
- **Node count:** total number of objects, arrays, and scalar values.
- **Array lengths:** a single list with very many elements.
- **Object keys:** field counts, duplicate keys, long key names.
- **String/number tokens:** overly long values or numbers with thousands of digits.
- **Duplicate member behavior:** whether the parser keeps the first value, last value, or errors.
- **Unknown fields:** APIs accepting arbitrary fields, leading to allocations or mass assignment.

### Cost is not necessarily proportional to body bytes

A small but deeply nested JSON document can trigger recursion limits, stack exhaustion, or CPU-intensive validation in custom parsers. A large object with repeated keys can cause **duplicate interpretation mismatches** between gateway, validator, and service.

### Example contract

```json
{
  "q": "input text",
  "filters": ["OPEN", "PAID"],
  "cursor": null,
  "pageSize": 25
}
```

Accept at most 4 known fields, `q` up to 256 code points, `filters` up to 20 unique enum values, `cursor` matching a defined type/length, and `pageSize` from 1 to 100. **Do not just check `len(root) <= 4`**, because keys may be merged after the parser has already read large JSON or duplicate keys.

### Layered parser budgets

**Before parser:** byte limits, encoding validation, and read deadlines.

**Inside parser (if supported):** max depth, max string/token length, field count, and node count.

**After parser:** strict schema, unknown-field rejection, enum/range/array lengths, and domain validation.

If a parser/library can only check depth **after building the full object graph**, treat that as a **supplemental defense**, not a parse-time DoS control. Choose a streaming parser or a parser with built-in quotas for high-risk data paths.

## 14. XML, YAML, CSV, and parsers with custom grammars

Overall request size limits can still be bypassed via format-specific **parser semantics**:

| Format | Risk | Additional controls |
| --- | --- | --- |
| XML | Entity expansion, DTD/external entity access, deep nesting | Disable DTD/external entities when unneeded; depth/node/bytes/time caps |
| YAML | Aliases/anchors creating complex graphs, custom tags/deserialization | Safe loader, alias/depth/size limits, and strict schema |
| CSV | Overly long rows/columns, huge record counts, formula-like cells | Row/column/field caps, streaming parser, CSV injection policy |
| Markdown | Nested constructs, huge code blocks, raw HTML/plugins | Parser limits, sanitized HTML output, no arbitrary includes |
| GraphQL | Query depth, aliases, fields, resolver fan-out | Query complexity budgets, field-level authz, timeouts |
| HTML | Deeply nested DOM, external references, scripts | HTML parser budgets, sanitizer, and origin/network policy |
| Archive manifests | Nested metadata and complex paths | Count/size/depth/symlink policy |

### XML: size after entity expansion

A small XML file on disk can expand into massive text if entity resolution is enabled. **Entity expansion is not solved by Content-Length alone.** Prefer disabling unneeded parser features, restricting external resolution, and capping depth, nodes, and CPU/time.

### YAML: a safe loader does not automatically cap alias expansion

A loader that restricts object constructors reduces unsafe deserialization, but **does not automatically guarantee** that alias expansions, object references, or recursion stay bounded. Test limits on the **actual library/version**.

### CSV: input limit differs from output injection

A CSV with short cells can still be interpreted as **formulas** by spreadsheets when opened in Excel/Sheets. Size limits reduce DoS but do not replace a policy to **treat text as text** or escape according to the CSV consumer context.

## 15. Unicode, normalization, and string limits

The concept of "100 characters" **does not mean the same thing** across runtimes:

| Unit | Counting example | Caveats |
| --- | --- | --- |
| UTF-8 bytes | `len(s.encode("utf-8"))` in Python | One code point can take 1–4 bytes |
| Unicode code points | `len(s)` in Python for `str` | Combining marks are counted separately |
| UTF-16 code units | `s.length` in JavaScript | Non-BMP emojis typically take 2 units |
| Grapheme clusters | UI-perceived characters | Requires Unicode text segmentation; library/version dependent |
| Normalized representation | NFC/NFKC per contract | Can change byte/code-point count and semantics |

### Python example

```python
import unicodedata

def validate_display_name(raw: str) -> str:
    if not isinstance(raw, str):
        raise TypeError("NAME_MUST_BE_STRING")

    # Example policy: check raw bytes before normalization.
    if len(raw.encode("utf-8")) > 512:
        raise ValueError("NAME_RAW_BYTES_TOO_LARGE")

    normalized = unicodedata.normalize("NFC", raw)
    if not 1 <= len(normalized) <= 80:
        raise ValueError("NAME_LENGTH_INVALID")
    if len(normalized.encode("utf-8")) > 320:
        raise ValueError("NAME_UTF8_TOO_LARGE")

    return normalized
```

This is **example contract validation**, not a universal rule for all personal names. It does **not** yet handle grapheme clusters, control chars, spoofing/confusables, prohibited categories, or business rules. The point is separating a **raw byte budget** from a **normalized text budget**.

### Do not normalize after authorization

If an identifier used for authorization is checked in raw bytes while database lookup applies different Unicode normalization or case folding, **identity confusion** can occur. Define a stable canonical identity and apply it uniformly across validation, authorization, cache keys, and DB queries.

### Do not limit by JS character count and assume it equals bytes

```js
const s = "🔐";
console.log(s.length);                         // 2 UTF-16 code units
console.log([...s].length);                    // 1 Unicode code point
console.log(Buffer.byteLength(s, "utf8"));      // 4 UTF-8 bytes
```

**Valid Unicode content should not be blocked merely for being non-ASCII.** For opaque identifiers with a narrow grammar, ASCII-only may be right; for comments or Vietnamese names, use a field-appropriate policy.

## 16. Canonicalization and double decoding distort limits

A system may **percent-decode**, HTML-entity-decode, JSON-unescape, Base64-decode, or decompress content across multiple layers. Each transformation can change the size or meaning of the data.

### Scenario

```text
Client sends encoded input
  → gateway validates raw length
  → app decodes once
  → downstream tool decodes again
  → interpreted string differs from validated string
```

Not only size—authorization/allowlist logic can also diverge when **checking representation A while executing representation B**.

### Rules

1. Define the **canonical representation** for each field before downstream interpretation.
2. Every decode step has **maximum input/output bytes**.
3. Do not decode in a loop "until no escapes remain"; the number of decode passes must be fixed by contract.
4. Enforce limits **before parsing**, **after canonicalization**, and on the **parsed semantic structure**.
5. Logs/audits should reflect the validated representation, avoiding raw control chars that cause log spoofing.
6. For identifiers/paths/URLs, validator and consumer must share the **same canonical semantics**.

### Base64 is not compression, yet still needs budgets

Base64 usually makes a string **longer** than the original bytes, but a large Base64 field can still cause heavy memory copies and decode CPU. When accepting Base64-encoded binary inside JSON, cap the **JSON body**, **encoded string length**, and **decoded bytes**. Never allocate the decoded buffer before verifying the budget.

## 17. SQL/NoSQL queries: size limits cannot fix injection

A parameterized SQL query can still cause DoS if the user controls **filter count, ID count, time range, or page size**:

```sql
SELECT id, status
FROM orders
WHERE tenant_id = $1
  AND created_at >= $2
ORDER BY created_at DESC
LIMIT $3;
```

Even assuming the application properly parameterizes `tenant_id`, `created_at`, and `LIMIT` per driver/dialect, it still needs:

- Valid `LIMIT`, e.g., 1–100.
- Limits on conditions and `IN` list elements.
- Deadlines/statement timeouts, proper indexes, and query plans.
- Tenant/owner authorization and least privileges.
- Result row/byte caps and avoiding very deep OFFSETs.
- Concurrency caps for expensive queries.

### SQL injection is not prevented by field length

A very short string can still become **SQL syntax** if concatenated into a statement. Use **prepared/bound parameters**, allowlists for identifiers/operators, and tests against the actual ORM/driver.

### Batch `IN` list

```python
def validate_ids(ids: object) -> list[str]:
    if not isinstance(ids, list):
        raise ValueError("IDS_MUST_BE_ARRAY")
    if len(ids) > 100:
        raise ValueError("TOO_MANY_IDS")

    result: list[str] = []
    for item in ids:
        if not isinstance(item, str) or not 1 <= len(item) <= 64:
            raise ValueError("INVALID_ID")
        result.append(item)
    return result
```

After this validation, the query builder must still use **bound values**, apply the tenant filter, and handle empty lists explicitly. Never join `",".join(ids)` into SQL source to "optimize" the list.

### NoSQL and document filters

A `find()` query accepting a JSON object from the client may include unexpected operators or nested conditions. Byte/key/depth/array-item limits are necessary, but you must **reject raw operator objects** if business logic only permits simple values. Define an **allowlist schema** so users cannot choose `$where`/script/expression/query grammar.

## 18. Search, regex, and ReDoS: pattern size does not guarantee low cost

**Regular expression Denial of Service (ReDoS)** typically occurs when a regex engine must explore too many backtracking paths. A **short pattern** with poor structure can still take very long on short or moderate inputs.

### Three distinct policies

1. **Input length cap:** prevents the regex engine from receiving oversized data.
2. **Pattern grammar policy:** do not let users write arbitrary powerful regexes if only literal search is needed; escape as data or use a literal search API.
3. **Runtime budget:** use a regex engine with appropriate guarantees when possible; apply timeouts/resource limits for high-risk workloads.

### Do not just set `maxPatternLength = 100`

A 30-character pattern can still backtrack severely in some engines. Test **algorithmic complexity** and avoid nested ambiguous quantifier structures when reviewing code-owned regexes.

### Literal search

If the UI only needs substring matching, do not turn user text into regex source. Use `str.includes`, substring search, or escaped literal regex per API. If the business exposes regex search, restrict **pattern syntax, input length, run time, concurrent jobs, and memory**, and never grant arbitrary code execution.

### Full-text query languages

SQL parameter binding prevents user input from becoming SQL grammar, yet a bound value passed to a full-text parser can still act as **query-language syntax**. Cap term count, depth, and operators, or use plain-text query builders per UX contract. An overly complex search request can spike DB CPU even with zero SQL injection.

## 19. Pagination, sorting, and response-size limits

An API can receive a tiny body yet return an oversized response:

```json
{"pageSize": 999999999, "includeDetails": true}
```

### What to limit

- `pageSize` integer within an allowed range.
- Max number of selected fields/relations based on user permissions.
- Max query result rows and result **bytes**.
- Max nested relational expansion, e.g., `include`/`populate`.
- Max response serialization time and memory.
- Max offset, or keyset pagination for large datasets.
- Tenant/permission-scoped caching; never cache arbitrarily large responses.

### A small validation example

```python
def parse_page_size(value: object) -> int:
    # Python bool is a subclass of int, so use type() when contract requires int only.
    if type(value) is not int or not 1 <= value <= 100:
        raise ValueError("PAGE_SIZE_OUT_OF_RANGE")
    return value
```

### Large output can cause post-DB DoS

If the DB returns 100 rows, each containing a huge blob/JSON, serializing the entire object graph can blow past response quotas. Enforce **projection** and independent **output byte budgets**, not just row counts. For streaming responses, meter bytes and cancel downstream work when the client disconnects.

### Sorting carries two risks

An arbitrary sort field can cause **structural query injection** if concatenated into SQL, or **performance abuse** if sorting on an unindexed/expensive expression. Use an enum-to-trusted-column/expression mapping and measured query budgets.

## 20. File upload: raw bytes do not represent parse cost

A 500 KiB image file can declare huge pixel dimensions in metadata; a small PDF can make a renderer open many pages/fonts/resources; a short malformed audio file can stall or loop a decoder.

### Multi-dimensional media budgets

| Workload | Limits needed beyond file bytes |
| --- | --- |
| Images | Width/height, **pixel count**, frames, metadata, decoded bytes |
| PDF | Page count, render resolution, fonts, embedded objects, CPU/time |
| Video | Duration, frames, resolution, channels, transcoded output bytes |
| Audio | Duration, sample rate, channels, expanded PCM bytes |
| Office docs | Embedded media, ZIP expansion, worksheet cells, macros policy |
| OCR | Pages/tiles, concurrent workers, text output bytes, time |
| Image thumbnail | Number of outputs, output dimensions, temp disk, subprocess lifetime |

### Pixel multiplication

RGBA frame estimate:

\[
\text{raw pixel bytes} \approx \text{width} \times \text{height} \times 4.
\]

This is only an **estimate**: decoders also allocate buffers, color profiles, mipmaps, frames, and other overhead. Check **width × height** with overflow-safe arithmetic before allocating; enforce a max pixel count and worker memory budget.

### Do not use client-declared image dimensions

Dimensions must be read by a byte- and time-bounded parser, never trusted from HTTP metadata. For complex formats, even format identification should run inside an **isolated worker** without broad privileges.

## 21. Archive extraction: compressed bytes, file count, and nested budgets

ZIP/TAR/7z and packaging formats can contain **very many entries**, nested archives, symlinks/hardlinks, sparse files, or compressed data with high expansion ratios.

### Sample budget vector

```yaml
archivePolicy:
  maxUploadBytes: 10485760       # 10 MiB
  maxExtractedBytes: 104857600   # 100 MiB
  maxEntries: 1000
  maxSingleEntryBytes: 20971520  # 20 MiB
  maxNestedArchiveDepth: 2
  allowSymlinks: false
  allowHardlinks: false
  maxExtractionSeconds: 10
```

These numbers are **examples** and must be tuned per product. Enforcement during extraction is essential; **do not trust advertised uncompressed sizes** in archive metadata, as entries can misreport them.

### Safe approach

1. Extract only into a **job-scoped directory**.
2. For each entry, count uncompressed bytes **as they are written**, not just from metadata.
3. Track **aggregate extracted bytes**, including nested archives per policy.
4. Cap entry count, path length, nesting, CPU, memory, disk, and wall-clock time.
5. Reject or handle symlinks/hardlinks per policy; prevent path traversal/TOCTOU.
6. Keep outputs as **untrusted artifacts** until validated and published.

### Archive traversal and decompression bombs are two separate problems

Blocking `../` and symlink escapes is **path confinement**; capping extracted bytes/count is **resource protection**. Both are required, and sandbox mount boundaries limit blast radius if the extractor has bugs.

## 22. GraphQL and query languages: small body, large execution tree

A GraphQL request text can be short yet trigger huge numbers of database queries via **nested relationships, aliases, field fan-out, pagination, and recursive resolver calls**. With only a 64 KiB HTTP body cap, the application remains vulnerable to **query complexity DoS**.

### Necessary limits

- **Maximum query depth** of selections.
- **Total fields/selections**, aliases, and fragments, including fragment expansion.
- **Complexity score** based on resolver cost and expected cardinality.
- **Per-connection/per-request resolver concurrency**.
- **Pagination caps** on all nested collection fields.
- **Batching limits** if the API accepts multiple operations per request.
- **Execution deadline**, timeouts, and downstream query budgets.
- **Field-level authorization** so a short query cannot access unauthorized resources.

### Do not equate depth with cost

A depth-2 query can return millions of records if pagination caps are missing; a depth-6 query can be cheap if fields are known scalars. The complexity model should reflect **business cardinality and resolver cost**, alongside hard guards for depth/nodes.

### Persisted queries

Allowing clients to choose from **persisted, reviewed query IDs** constrains grammar/cost better than accepting arbitrary queries. However, `variables` still require **schema, lengths, array sizes, and authorization**. A persisted query can still be abused with a huge `first` value if left unbounded.

## 23. LLM and RAG: tokens, retrieval chunks, and tool-loop budgets

In an LLM agent, **byte size** does not equal **token count** or compute cost. Tokenization depends on model/version, language, markup, code, and multimodal inputs. A byte-small prompt can still trigger **tool loops** or retrieve massive documents.

### Budgets to track

| Cost source | Suggested limits |
| --- | --- |
| User message | Bytes/characters and actual token count |
| Retrieved context | Chunk count, total tokens, bytes per chunk |
| Conversation history | Maximum turns/tokens and truncation policy |
| Tool result | Max bytes/tokens and number of tool results fed back to model |
| Agent calls | Max model steps/iterations per request |
| Tool calls | Max count and allowed tool types per authorization |
| Output generation | Max output tokens, wall-clock time, response bytes |
| Cost | Per-user/tenant/job token/currency budget |
| Memory writes | Size, count, TTL, and scope of memory records |
| Multimodal | Image/audio/video processing limits per provider/runtime |

### Token limits do not stop prompt injection

A forged instruction can be only a few tokens long. Truncating retrieved context can lower cost, but does not replace **trust labeling, source provenance, and tool authorization**. Conversely, truncating legitimate long source documents mid-way can cause the model to misread text or cite missing context.

### Protecting the tool broker

If the model proposes a tool call to fetch 100,000 records, the broker must enforce an **independent request schema and resource budget**, never trusting the model's "just this once." For tools returning large responses, **cap response bytes before feeding into model context** and redact secrets per policy.

### The tokenizer must be the authoritative counter

Estimating tokens via `len(text)/4` or character counts is only useful for rough pre-estimates; **do not use it as the authoritative gate** when billing or provider limits require exact model tokens. Read usage from the corresponding model/tokenizer while keeping **byte caps on tool responses** and media budgets.

## 24. Queues, webhooks, and background jobs: size risks persist asynchronously

A queue message sent by an internal service can still contain user-originated data. If a worker assumes messages on an internal bus are trusted and skips limits, an oversized input can cause **consumer DoS** even if HTTP ingress had limits.

### Separating layers

```text
HTTP ingestion (body cap, tenant authorization)
  → producer (validated event schema, serialized byte cap)
  → message broker (native message size limits)
  → consumer (independent byte/decode/schema limits)
  → job worker (memory/time/output quotas)
  → result message (bounded payload or artifact reference)
```

### Common mistakes

- Producer embeds an entire Base64-encoded file in the message instead of an artifact reference.
- Broker caps message bytes, but the consumer **decompresses/decodes** it into huge data.
- Retrying a malformed message forever fills the queue.
- DLQ stores raw messages containing secrets with no retention policy.
- Consumer loads 10,000 events into RAM before processing one by one.
- Large job output goes back onto the queue and duplicates across hops.

### Recommended policy

1. Versioned message schemas with known fields.
2. Bounded serialized bytes, depth, field counts, and array sizes.
3. Consumers re-validate inputs, even from "internal" producers.
4. Bounded concurrency and processing deadlines.
5. Poison messages routed to DLQ/quarantine per retry policy, never retried indefinitely.
6. Large payloads stored in **tenant/job-scoped object storage**, with the queue carrying only an ID/short-lived capability.
7. Never treat validation success in service A as authorization in service B; each boundary enforces its own rights.

### Queue limits differ from product limits

A broker may allow up to 1 MiB per message while `search-orders` needs only 8 KiB. **Do not let the platform maximum become the application default.** Conversely, if a workflow legitimately emits 2 MiB events, design file/object references instead of raising the broker limit globally.

## 25. Aligning CDN, reverse proxy, API gateway, and application

In production, requests traverse multiple layers:

```text
Client
  → CDN/WAF
  → load balancer/reverse proxy
  → API gateway/ingress
  → application framework
  → multipart/JSON decoder
  → domain handler
  → downstream worker/DB
```

Each layer has its own limits: **max body, header bytes, URL length, request timeout, buffer size, streaming strategy, decompression behavior**. If layers disagree, legitimate users hit confusing errors, or attackers exploit gaps where data is decoded before a check.

### Configuration principles

- **Outer layers** can fast-reject clearly oversized data.
- **Inner layers** must still verify **actual received bytes** rather than assuming the proxy always enforces.
- Set **per-route limits** where the framework/proxy supports them; avoid raising global limits just for an upload endpoint.
- Document whether each limit applies to the **compressed or decoded representation**.
- For HTTP/2/3, also account for concurrent streams, header compression state, and flow-control budgets.
- When proxies buffer requests, check **disk/temp-file quotas** and idle/timeouts.
- When proxies decompress, decoded output limits must live at the **layer actually performing decompression**.

### Upload architecture example

**Small JSON API:** tight gateway body limit, application JSON size/depth/schema limits.

**Large file upload:** dedicated route to an upload service/object storage with upload/session quotas, multipart limits, streaming, and background scanning; do not raise global limits across all APIs.

### Do not treat a WAF as the only line of defense

A WAF can reject oversized requests or suspicious signatures, but **cannot know every semantic budget**, such as a GraphQL resolver fan-out or regex query. Applications and workers must protect their own **processing cost**.

## 26. Rate limiting, concurrency, and resource amplification

An attacker can send **many valid small requests** to occupy the worker pool. Therefore per-request limits must combine with:

| Quota | What it protects |
| --- | --- |
| Requests/second per principal/IP context | Prevents volume spikes |
| Concurrent requests/jobs per tenant | Reduces worker pool pressure |
| Active streaming uploads | Prevents holding connections open long-term |
| Queue depth and job throughput | Maintains backpressure on async pipelines |
| DB connections/queries | Preserves storage capacity |
| Bytes/sec and cumulative transfer quota | Limits network/disk usage |
| CPU-time/compute budgets | Stops expensive processing even on small inputs |
| Output bytes/tokens | Bounds large responses/LLM cost |

### Do not use IP as the sole identity

NAT/proxies cause many users to share an IP; attackers distribute traffic across many IPs. Combine **authenticated principal/tenant, API key, route, IP reputation, and risk context** as appropriate to the product; monitor false positives and avoid blindly penalizing shared networks.

### Amplification ratio

A 2 KiB request can trigger 500 database reads and a 20 MiB response. You can express an **amplification ratio**:

\[
A = \frac{\text{downstream bytes or work units}}{\max(1,\text{input bytes})}.
\]

Do not rely on a ratio alone as the standard; a small legitimate request may return a large report. You need **absolute budgets** per operation and business semantics.

## 27. Deadlines, cancellation, and fail-safe cleanup

An input within size limits can still tie up resources via parsers, networks, DB locks, downstream tools, or slow-reading clients.

### Distinct deadlines

1. **Header read timeout:** clients cannot drip headers indefinitely slowly.
2. **Body read/idle timeout:** prevents slow uploads from holding connections forever.
3. **Total request deadline:** gives the entire handler a bounded upper limit.
4. **Downstream DB/tool timeout:** prevents work from continuing after the client times out.
5. **Job execution deadline:** bounds CPU/memory consumption of background workers.
6. **Response write deadline:** avoids waiting forever on clients not reading results.

### Propagate cancellation

When a request is blocked for being too large or timing out:

```text
reject request
  → stop/cleanup body parser and temporary files
  → cancel DB query/remote tool where supported
  → close/release connection according to protocol
  → rollback transaction; no unauthorized partial write
  → mark job FAILED_LIMIT and emit structured event
```

**Timeouts do not automatically roll back all side effects.** An email may already have been sent before a worker times out; a DB write may have committed. Design **transaction boundaries, idempotency, output quarantine, and reconciliation** suited to the operation.

### Fail closed without self-DoS

When an over-limit condition is detected, do not read gigabytes more just to "verify" or log the entire payload. Return a **concise** error, release resources, and handle connections per framework semantics. Do not let error handlers invoke downstream parsers or raw fallbacks.

## 28. Go `net/http`: `MaxBytesReader` before JSON decoding

Go provides `http.MaxBytesReader` to **cap bytes readable from a request body**. The following example enforces the limit before `json.Decoder` reads, rejects unsupported content encodings, checks that the JSON has only one value, and caps individual fields.

```go
package main

import (
    "encoding/json"
    "errors"
    "io"
    "net/http"
    "unicode/utf8"
)

const maxBodyBytes int64 = 64 * 1024

type SearchRequest struct {
    Query    string   `json:"q"`
    Filters  []string `json:"filters"`
    PageSize int      `json:"pageSize"`
}

func searchHandler(w http.ResponseWriter, r *http.Request) {
    if r.Method != http.MethodPost {
        http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
        return
    }
    if r.Header.Get("Content-Encoding") != "" &&
       r.Header.Get("Content-Encoding") != "identity" {
        http.Error(w, "unsupported content encoding", http.StatusUnsupportedMediaType)
        return
    }
    if r.ContentLength > maxBodyBytes {
        http.Error(w, "content too large", http.StatusRequestEntityTooLarge)
        return
    }

    r.Body = http.MaxBytesReader(w, r.Body, maxBodyBytes)
    defer r.Body.Close()

    dec := json.NewDecoder(r.Body)
    dec.DisallowUnknownFields()
    var req SearchRequest
    if err := dec.Decode(&req); err != nil {
        var maxErr *http.MaxBytesError
        if errors.As(err, &maxErr) {
            http.Error(w, "content too large", http.StatusRequestEntityTooLarge)
        } else {
            http.Error(w, "invalid JSON", http.StatusBadRequest)
        }
        return
    }

    // Ensure there is only one JSON top-level value.
    var trailing any
    if err := dec.Decode(&trailing); err != io.EOF {
        var maxErr *http.MaxBytesError
        if errors.As(err, &maxErr) {
            http.Error(w, "content too large", http.StatusRequestEntityTooLarge)
        } else {
            http.Error(w, "extra or invalid JSON", http.StatusBadRequest)
        }
        return
    }

    if utf8.RuneCountInString(req.Query) > 256 ||
       len(req.Filters) > 20 ||
       req.PageSize < 1 || req.PageSize > 100 {
        http.Error(w, "input limit exceeded", http.StatusBadRequest)
        return
    }

    // Next steps: enum/domain validation, principal authz,
    // parameterized DB query, and result-size limit.
    w.WriteHeader(http.StatusNoContent)
}
```

**Snippet caveats:** This is a **body-size limit** example, not a complete endpoint: it still needs Content-Type validation, contract-defined invalid UTF-8 sequence checks, max length/allowed values for each filter, and a JSON duplicate-key policy. Go `encoding/json` does not reject all duplicate keys by default; use another parser/validator if required by contract. `utf8.RuneCountInString` counts code points, not grapheme clusters.

### Why proxy limits are still needed

`MaxBytesReader` takes effect only when the handler **is invoked**. Headers/URIs and ingress buffering may be processed **before the handler**; configure the HTTP server and reverse proxy separately for header/read/idle/time budgets.

### Response handling

When a request is too large, the HTTP stack/runtime may close the connection after the error; do not assume the connection stays reusable for subsequent requests. Test with both `Content-Length` and real streaming requests, not only `bytes.NewReader` with tiny payloads.

## 29. Node.js/Express: JSON body limit and strict semantic schema

Express provides body-parsing middleware with a `limit` option. In the following pattern, the endpoint **rejects compressed request bodies** at the parser layer, and schema validation runs after middleware has bounded the body.

```js
import express from "express";

export const app = express();

app.post(
  "/api/orders/search",
  express.json({
    limit: "64kb",
    strict: true,
    inflate: false,
    type: "application/json",
  }),
  (req, res) => {
    if (!req.is("application/json")) {
      return res.status(415).json({ code: "JSON_REQUIRED" });
    }

    const body = req.body;
    if (!body || typeof body !== "object" || Array.isArray(body)) {
      return res.status(400).json({ code: "INVALID_BODY" });
    }
    const keys = Object.keys(body);
    if (keys.some((k) => !["q", "filters", "pageSize"].includes(k))) {
      return res.status(400).json({ code: "UNKNOWN_FIELD" });
    }
    if (typeof body.q !== "string" ||
        [...body.q].length > 256 ||
        !Array.isArray(body.filters) ||
        body.filters.length > 20 ||
        !Number.isInteger(body.pageSize) ||
        body.pageSize < 1 || body.pageSize > 100) {
      return res.status(400).json({ code: "INVALID_LIMIT" });
    }
    if (!body.filters.every(
      (v) => typeof v === "string" && ["OPEN", "PAID"].includes(v)
    )) {
      return res.status(400).json({ code: "INVALID_FILTER" });
    }

    // Do not run queries before validation + authz.
    // Repo layer must use bind parameters, tenant scope, and query timeout.
    return res.status(200).json({ items: [], nextCursor: null });
  },
);

app.use((err, req, res, next) => {
  if (err?.type === "entity.too.large") {
    return res.status(413).json({ code: "BODY_TOO_LARGE" });
  }
  if (err?.type === "encoding.unsupported") {
    return res.status(415).json({ code: "UNSUPPORTED_ENCODING" });
  }
  if (err instanceof SyntaxError && err?.status === 400) {
    return res.status(400).json({ code: "INVALID_JSON" });
  }
  return next(err);
});
```

### What is protected?

The middleware caps the JSON body before constructing `req.body`; the semantic schema caps strings/arrays/pageSize and **unknown fields**. However:

- Verify `"64kb"` byte semantics for your exact **body-parser/Express version**.
- `[...body.q].length` counts Unicode code points, not UTF-8 bytes; the body limit covers the byte budget.
- Express's default JSON decoder does not reject duplicate keys; use an appropriate validator/parser if required by contract.
- A route-level `limit` does not replace header/URL/connection budgets at the Node HTTP server or proxy.
- `inflate: false` restricts content encoding **at the middleware**; an outer proxy may have already decompressed it.
- Add authentication, authorization, retry/timeouts, rate limits, and response quotas for a real service.

### Why not use a global `express.json({limit:"100mb"})`?

One large import endpoint should not loosen body caps for **every login, search, or webhook endpoint**. Apply route-specific policies and use a **streaming upload service** when large files are legitimately required.

## 30. Python: streaming helper with a byte budget

The following example separates **byte-counting logic** from any web framework for easier testing. The function takes an `AsyncIterable[bytes]` and yields chunks only after verifying the budget.

```python
from collections.abc import AsyncIterable, AsyncIterator

class InputTooLarge(Exception):
    pass

async def bounded_chunks(
    source: AsyncIterable[bytes],
    *,
    max_bytes: int,
) -> AsyncIterator[bytes]:
    if max_bytes < 0:
        raise ValueError("NEGATIVE_LIMIT")

    total = 0
    async for chunk in source:
        if not isinstance(chunk, bytes):
            raise TypeError("EXPECTED_BYTES")

        # Compare before retaining the chunk or adding to total.
        if len(chunk) > max_bytes - total:
            raise InputTooLarge("BODY_TOO_LARGE")

        total += len(chunk)
        yield chunk

async def collect_bounded(
    source: AsyncIterable[bytes], max_bytes: int
) -> bytes:
    chunks = [
        chunk async for chunk in bounded_chunks(
            source, max_bytes=max_bytes
        )
    ]
    return b"".join(chunks)
```

### Limitations and real integration

`collect_bounded` still **buffers all allowed data**, so use it only for small limits; for uploads, stream to quota-bounded file/storage and stop when exceeded. An upstream streaming API may supply a very large chunk; this helper does not prevent upstream allocation prior to yielding. You still need **server-level max body, chunk/flow control, request deadlines, and max concurrency**.

If the framework already parses JSON/forms before the handler receives `stream`, calling this helper **after that step is too late**. Place the limit in the **HTTP adapter/middleware appropriate** to the actual receive/body-parsing order.

### Bounded JSON parse after ingress

```python
import json

def parse_small_search_json(body: bytes) -> dict:
    if len(body) > 64 * 1024:
        raise InputTooLarge("BODY_TOO_LARGE")

    try:
        value = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
        raise ValueError("INVALID_JSON") from None

    if not isinstance(value, dict) or set(value) - {
        "q", "filters", "pageSize"
    }:
        raise ValueError("INVALID_SCHEMA")
    if not isinstance(value.get("q"), str) or len(value["q"]) > 256:
        raise ValueError("INVALID_QUERY")
    filters = value.get("filters")
    if not isinstance(filters, list) or len(filters) > 20:
        raise ValueError("INVALID_FILTERS")
    if any(v not in ("OPEN", "PAID") for v in filters):
        raise ValueError("INVALID_FILTERS")
    size = value.get("pageSize")
    if type(size) is not int or not 1 <= size <= 100:
        raise ValueError("INVALID_PAGE_SIZE")
    return value
```

**Important note:** `json.loads` already builds the object graph before semantic limits are checked; an input byte cap blocks oversized bodies, but **does not replace parse-time depth/token limits** for parsers under attack. Python's default JSON parser accepts duplicate keys as well as `NaN`/`Infinity` by default; production contracts may need custom hooks to reject them. This example is for small requests and is not automatically safe for arbitrary nested JSON.

## 31. Java/Spring: multipart, JSON, and validation at different layers

In Spring Boot MVC, properties like `spring.servlet.multipart.max-file-size` and `spring.servlet.multipart.max-request-size` apply to **multipart uploads in the Servlet stack**, not automatically capping every JSON request at the same level.

### Application configuration

```yaml
# Spring Boot Servlet MVC — example; verify on deployed version.
spring:
  servlet:
    multipart:
      max-file-size: 5MB
      max-request-size: 8MB
```

If using **Spring WebFlux**, `spring.codec.max-in-memory-size` can help limit data **buffered by codecs**, but **is not a universal total HTTP request body limit**. When using embedded Tomcat/Jetty/Undertow or running behind a proxy, configure **connector/server/proxy limits** as appropriate.

### Jakarta Bean Validation for semantic budgets

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;

public record SearchRequest(
    @NotNull @Size(max = 256) String q,
    @NotNull @Size(max = 20)
    List<@Pattern(regexp = "OPEN|PAID") String> filters,
    @NotNull @Min(1) @Max(100) Integer pageSize
) {}

@RestController
class SearchController {
    @PostMapping("/api/orders/search")
    public ResponseEntity<?> search(@Valid @RequestBody SearchRequest request) {
        // Check principal/tenant, bind SQL, and apply DB timeout in service/repository.
        return ResponseEntity.ok(java.util.Map.of("items", java.util.List.of()));
    }
}
```

**Note:** This snippet omits Spring annotation imports to focus on the contract; add `org.springframework.web.bind.annotation.*`, `ResponseEntity`, and the framework validation starter in your project. Jakarta `@Size` on a Java `String` counts length in Java/UTF-16 units, **not UTF-8 bytes or grapheme clusters**. If the business contract requires code points or bytes, write a corresponding validator.

### Avoid enforcing limits only inside the service after `@RequestBody`

By the time the method receives the DTO, the framework has already parsed the body. Checking `request.q().length()` in the controller does not eliminate **parser-time resource cost**; enforce request body size at the server/filter in the right order alongside decoder limits.

### Error handling

Map oversized multipart, JSON validation, and server limit errors to responses with **clear status/codes without exposing stack traces or raw bodies**. Test behavior against the actual proxy/container, because the same request may be rejected at an earlier layer before Spring.

## 32. ASP.NET Core/Kestrel: request body and multipart limits

In ASP.NET Core, **Kestrel** exposes `MaxRequestBodySize`; form parsing also has `FormOptions` with separate limits.

### Minimal app example

```csharp
using Microsoft.AspNetCore.Http.Features;

var builder = WebApplication.CreateBuilder(args);

builder.WebHost.ConfigureKestrel(options =>
{
    // 64 KiB — applies to request bodies managed by Kestrel.
    options.Limits.MaxRequestBodySize = 64 * 1024;
});

builder.Services.Configure<FormOptions>(options =>
{
    options.ValueCountLimit = 32;
    options.KeyLengthLimit = 128;
    options.ValueLengthLimit = 1024;
    options.MultipartBodyLengthLimit = 64 * 1024;
});

var app = builder.Build();

app.MapPost("/api/orders/search", (SearchRequest request) =>
{
    if (request.Q is null || request.Q.Length > 256 ||
        request.Filters is null || request.Filters.Length > 20 ||
        request.PageSize is < 1 or > 100)
    {
        return Results.BadRequest(new { code = "INVALID_LIMIT" });
    }
    // Use ORM binding, tenant authz, and DB budget.
    return Results.Ok(new { items = Array.Empty<object>() });
});

app.Run();

public record SearchRequest(string? Q, string[]? Filters, int PageSize);
```

### What these limits do not cover

- Kestrel's `64 KiB` body cap in this example is **server-wide**; dedicated upload endpoints need per-endpoint configuration instead of loosening the global limit indiscriminately.
- `FormOptions` applies only to **form/multipart parsing**; it is not a JSON structural-depth budget.
- `Request.Q.Length` counts **UTF-16 code units**; if the contract specifies Unicode scalar values, use a different counting API.
- When running behind IIS, nginx, YARP, ingress, or another hosting environment, **upstream layers have their own limits** and may process/buffer data before Kestrel.
- HTTP/2/3 requests also need connection/stream/header budgets, timeouts, and max concurrency.
- Authentication, authorization, and query semantics are not shown in this snippet.

### Large legitimate file uploads

Do not raise `64 KiB` to 1 GiB across all APIs. Design a dedicated upload route with **request streaming, file/part quotas, temp storage, content scanning, object authorization, and job processing**.

## 33. Quota-enforced streaming uploads: design before choosing a library

A sound design for large files **assigns an upload session** to an authenticated user/tenant, stops over-quota input while streaming, and publishes only after validation.

```mermaid
flowchart LR
    A["User creates upload session"] --> B["AuthZ + expected content policy"]
    B --> C["Preallocated size/disk/byte quota"]
    C --> D["Streaming receiver counts actual bytes"]
    D -->|"within budget"| E["Quarantined job-scoped artifact"]
    D -->|"exceeds budget"| X["Reject + cleanup temp data"]
    E --> F["Bounded format parser / scanner"]
    F --> G["Ownership + output validation"]
    G --> H["Publish authorized artifact ID"]
```

### Server-assigned IDs and paths

The client may send a `filename` for display, but **must never choose a host absolute path or another tenant's storage key**. The server generates an opaque upload session ID and quarantine key. Enforce upload ownership, expiry, idempotency, and authorization at finalization.

### Resumable/multipart uploads

If supporting resumable uploads:

1. Each chunk has a size limit and offset/range validation.
2. **Cumulative received bytes** must not exceed the session quota.
3. Overlaps, duplicate chunks, and out-of-order behavior must follow an explicit policy.
4. Completion verifies aggregate length, checksum, and parts.
5. Incomplete data has retention limits and garbage collection.
6. Temporary storage quotas apply per tenant and cluster-wide.

### Do not trust client-declared file sizes

`Content-Length` or `expectedSize` can help reserve quota or reject early, but **actual received bytes** must be counted and verified. A user may send fewer bytes than declared or exceed the declared size; both states must be handled.

### Upload concurrency

A 20 MiB file may be valid; 1,000 concurrent uploads will still exhaust network, disk, or inodes. Limit **active sessions per principal/tenant**, byte throughput, and storage reservations, not just max file bytes.

## 34. Logging, error responses, and privacy on oversized rejections

DoS protection fails if every rejected request **logs the entire rejected body** or builds a giant stack trace containing megabytes of user input.

### Recommended event schema

```json
{
  "event": "input.limit.rejected",
  "service": "search-api",
  "operation": "orders.search",
  "limitType": "JSON_BODY_BYTES",
  "configuredLimitBytes": 65536,
  "observedBytesAtRejection": 65537,
  "decision": "REJECTED",
  "httpStatus": 413,
  "tenantRef": "pseudonymous-tenant",
  "traceId": "trace-fixture-041",
  "policyVersion": "input-limits-v3"
}
```

This is a **fixture**, not a real log. `observedBytesAtRejection` may only be a **lower bound** if reading stopped at the first byte past the limit; do not interpret it as full body length without evidence.

### Do not log

- Raw request bodies, uploaded files, or unbounded first/last N bytes.
- Authorization headers/cookies, tokens, or client secrets.
- Full query strings if they contain PII or credentials.
- Stack traces or public errors containing server paths, parser internals, or connection strings.
- Metric labels containing user-supplied paths/IDs or raw payload fragments.

### Helpful public response

```json
{
  "code": "BODY_TOO_LARGE",
  "message": "Request content exceeds the limit for this operation.",
  "maxBytes": 65536
}
```

If limits are public, returning `maxBytes` helps clients adjust; never return server internals. For sensitive endpoints, a consistent error code alone may suffice.

### Avoid oversized error responses

Do not enumerate thousands of validation errors for a multi-field JSON payload. Cap **error count**, error text length, and response bytes. After a fatal limit error, stop business execution and clean up storage/transactions.

## 35. Selecting limits from legitimate data and safe rollout

Setting limits too low breaks legitimate user uploads/searches; setting them too high creates DoS exposure. Rollout methodology:

1. Group endpoints and clients/workflows.
2. Measure distributions of **encoded bytes, decoded bytes, field counts, depth, arrays, processing time, and response bytes** using redacted telemetry.
3. Identify legitimate large-payload use cases and provide **streaming/batch jobs** rather than raising every limit.
4. Propose thresholds and document **units, enforcement layer, and expected status**.
5. Run **shadow monitoring** or canary on sampled traffic where feasible, without recording raw payloads.
6. Check for false positives: mobile/network retries, file workflows, multilingual text, legacy clients.
7. Roll out by route/tenant cohort, monitoring 413/4xx rates, task completion, and latency.
8. Keep **controlled rollback** ready—do not automatically disable limits during spikes.
9. Provide support guidance: file caps, pagination, batch splitting, and compliant compression.
10. Review periodically alongside dependency/framework upgrades and evolving attack patterns.

### A limit is not an immutable constant forever

As systems update parsers or add features, max depth or array counts may need adjustment. Every change should have an **owner, policy version, evidence, regression tests, and resource-budget impact assessment**.

### Two effects to measure together

**Security effect:** fewer memory/CPU/timeout incidents, fewer oversized requests reaching parsers, bounded cost.

**Product effect:** legitimate-request rejection rate, upload success rate, task completion, latency, and support tickets. Only by watching both can you tell whether a limit fits.

## 36. Input size limit test matrix by boundary

A good test has **clear preconditions, valid input at threshold, over-threshold input, expected error, and no unauthorized side effects**. Do not merely assert HTTP 413 while ignoring downstream state.

| Boundary | Test scenario | Expected oracle |
| --- | --- | --- |
| Request bytes | \(L-1\) bytes | Processed if schema is valid |
| Request bytes | Exact \(L\) bytes | Follows ≤ L policy, no off-by-one bug |
| Request bytes | \(L+1\) bytes | Rejected before business execution |
| Request bytes | `Content-Length` > L | Rejected early when metadata is valid |
| Request bytes | Missing `Content-Length` | Stream counter still enforces limit |
| Request bytes | HTTP/1.1 chunked, total > L | Rejected based on actual received bytes |
| Request bytes | Interrupted body stream | Cleaned up, no partial artifacts published |
| Request bytes | Slow client | Read/idle deadline enforced |
| HTTP headers | Total header bytes too large | Rejected by HTTP layer |
| HTTP headers | Too many header fields/cookies | Header count/size limits enforced |
| HTTP request target | Very long URL | URI cap / appropriate error |
| Query params | Many keys/values or repeated keys | Parser/endpoint policy covers all |
| Compression | Valid encoded bytes, decoded > cap | Bounded decompressor rejects |
| Compression | Disallowed nested compression | Rejected per policy |
| Compression | High ratio, small output | No false block if allowed by contract |
| Compression | Decompressor timeout | Cleanup does not hold worker |
| Encoding | Malformed UTF-8 | Rejected/handled per contract |
| Unicode | Vietnamese combining marks | Counted in correct unit and normalized consistently |
| Unicode | Emoji UTF-16 surrogate pair | JS length not confused with bytes |
| Canonicalization | Encoded input grows after decode | Post-decode cap enforced |
| Canonicalization | Double-encoded field | Not decoded beyond contract passes |
| JSON | Deeply nested array/object | Parse-time depth budget/rejection |
| JSON | Array > maxItems | Rejected before expensive business logic |
| JSON | Many fields | Field count/unknown-field policy enforced |
| JSON | Duplicate keys | Consistent policy across parser and validator |
| JSON | Overly long string token | String length cap / parse quota |
| JSON | NaN/Infinity/huge numeric literal | Number grammar and parser resource policy |
| Multipart | Single file > maxFileBytes | Rejected, partial temp data deleted |
| Multipart | Many tiny files > maxFiles | Part/file count cap enforced |
| Multipart | Many form fields | Field count/metadata budget enforced |
| Multipart | Overly long filename/header | Metadata cap, no unsafe file path |
| Multipart | Total bytes > cap while each part < cap | Aggregate budget rejects |
| Multipart | MIME name differs from actual content | Format validator rejects or selects parser safely |
| Upload | Resumable chunks exceed session quota | Cumulative byte cap enforced |
| Upload | Duplicate overlapping chunks | Offset/idempotency policy enforced |
| Upload | Two tenants, mixed artifact IDs | Cross-tenant authorization denied |
| Archive | Uncompressed bytes exceed cap | Extractor rejects during write |
| Archive | Entry count exceeds cap | Bounded extraction |
| Archive | Nested archive too deep | Depth cap enforced |
| Archive | Symlink/traversal-like entry | File isolation and path validation |
| Archive | Small advertised size, large output | Actual written bytes counted |
| Media | Image width × height too large | Preallocation pixel budget enforced |
| Media | Many animation frames | Frame count/duration cap |
| PDF | Many pages or complex resources | Page, time, memory budgets |
| Video/audio | Duration/output exceeds cap | Decoder job bounded |
| Regex | Long input with complex pattern | Timeout budget, no worker exhaustion |
| Regex | Short but expensive pattern | Complexity controls beyond byte caps |
| SQL | `IN` list exceeds maxIDs | Rejected before query |
| SQL | Large page size | Range cap, DB row/response limits |
| SQL | Field value contains SQL-like text | Still bound data, not SQL source |
| SQL | Query too slow despite small input | DB statement timeout |
| NoSQL | Nested operator objects | Strict schema and depth/field limits |
| GraphQL | Query depth exceeds cap | Rejected before execution |
| GraphQL | Alias/fan-out exceeds complexity budget | Cost limiter enforces |
| GraphQL | Persisted query with oversized variables | Variables schema + budget enforced |
| LLM | Huge retrieved document | Chunk/token/tool-response caps |
| LLM | Short prompt causing many tool calls | Agent iteration/quota policy |
| LLM | Token count diverges from bytes | Model-specific tokenizer used |
| Queue | Small message, large decoded object | Consumer decode budget enforced |
| Queue | Poison message retry loop | Bounded retries / DLQ |
| Queue | Batch with too many messages | Consumer concurrency/backpressure |
| Gateway | Proxy rejects before app | Zero app-side effects |
| Gateway | Proxy/handler limit disagreement | Documented behavior; no bypass |
| Response | Small query returns large rows/blobs | Row/byte cap on output |
| Concurrency | N parallel individually valid requests | Per-tenant/job/concurrency quota |
| Deadline | Client disconnects during DB work | Cancellation or bounded completion |
| Timeout | Side effect occurs before timeout | Transaction/idempotency reconciliation |
| Observability | Oversized content includes fake secret | Logs contain no raw payload |
| Observability | Error burst | Bounded event emission and metric labels |
| Policy rollout | Legitimate legacy upload | Dedicated route-specific workflow |
| Policy failure | Limit config unavailable | Defined fail policy, no unlimited fallback |

### Preparing accurate fixtures

To test `L+1` bytes, construct **data with the exact byte length** at the layer under test. Do not use a multilingual string and assume `length === byte length`. With JSON, whitespace, escaping, and UTF-8 encoding also alter body bytes.

### Two non-negotiable test oracles

1. **Positive baseline:** valid input below the limit succeeds and returns expected data.
2. **No side effects:** rejected input creates no DB mutations, published uploads, sent emails, or unintended background jobs.

A test checking only HTTP 413 can still pass even if the API creates a background job **before** the parser notices the payload is oversized.

## 37. Python/pytest: unit tests for streaming byte budgets

Using `bounded_chunks` from section 30. Tests use **in-memory async generators**, requiring no real network or DB.

```python
import pytest

async def make_chunks(parts):
    for part in parts:
        yield part

@pytest.mark.asyncio
async def test_exact_limit_passes():
    result = await collect_bounded(
        make_chunks([b"1234", b"5678"]),
        max_bytes=8,
    )
    assert result == b"12345678"

@pytest.mark.asyncio
async def test_one_byte_over_limit_rejected():
    with pytest.raises(InputTooLarge, match="BODY_TOO_LARGE"):
        await collect_bounded(
            make_chunks([b"1234", b"56789"]),
            max_bytes=8,
        )

@pytest.mark.asyncio
async def test_no_content_is_allowed_with_zero_limit():
    assert await collect_bounded(
        make_chunks([]),
        max_bytes=0,
    ) == b""

@pytest.mark.asyncio
async def test_single_chunk_over_budget_is_rejected():
    with pytest.raises(InputTooLarge):
        await collect_bounded(
            make_chunks([b"x" * 9]),
            max_bytes=8,
        )

@pytest.mark.asyncio
async def test_multibyte_utf8_is_counted_as_bytes():
    text = "🔐".encode("utf-8")
    assert len(text) == 4
    assert await collect_bounded(make_chunks([text]), 4) == text
    with pytest.raises(InputTooLarge):
        await collect_bounded(make_chunks([text]), 3)
```

### What does this test not cover?

This helper checks only **bytes already received**. It does not test HTTP framing, proxies, decompression, parser depth, temporary files, or cancellation. When integrating into a framework, add **E2E tests through a real HTTP server** covering `Content-Length`, chunked/streaming, and missing-length cases.

### Semantic schema unit tests

```python
import json

def test_search_json_within_budget():
    body = json.dumps({
        "q": "Nguyễn",
        "filters": ["OPEN"],
        "pageSize": 25,
    }, ensure_ascii=False).encode("utf-8")
    assert parse_small_search_json(body)["q"] == "Nguyễn"

def test_array_over_limit_is_rejected():
    body = json.dumps({
        "q": "ok",
        "filters": ["OPEN"] * 21,
        "pageSize": 25,
    }).encode("utf-8")
    with pytest.raises(ValueError, match="INVALID_FILTERS"):
        parse_small_search_json(body)

def test_page_size_bool_must_not_be_accepted():
    body = b'{"q":"ok","filters":[],"pageSize":true}'
    with pytest.raises(ValueError, match="INVALID_PAGE_SIZE"):
        parse_small_search_json(body)

def test_unknown_fields_are_rejected():
    body = b'{"q":"ok","filters":[],"pageSize":2,"unsafe":true}'
    with pytest.raises(ValueError, match="INVALID_SCHEMA"):
        parse_small_search_json(body)
```

In these tests, **do not duplicate validator logic inside the test**; import the production function. Do not assert only HTTP codes: integration tests must observe parser, DB/queue, and output state.

## 38. Go `httptest`: testing body limits before the business handler

Using `searchHandler` from section 28, tested with `net/http/httptest`:

```go
package main

import (
    "net/http"
    "net/http/httptest"
    "strings"
    "testing"
)

func TestOversizedRequestIsRejected(t *testing.T) {
    payload := `{"q":"` + strings.Repeat("x", 70*1024) +
        `","filters":[],"pageSize":25}`

    req := httptest.NewRequest(
        http.MethodPost, "/api/orders/search", strings.NewReader(payload),
    )
    recorder := httptest.NewRecorder()
    searchHandler(recorder, req)

    if recorder.Code != http.StatusRequestEntityTooLarge {
        t.Fatalf("expected 413, got %d", recorder.Code)
    }
}

func TestSmallRequestSucceeds(t *testing.T) {
    body := `{"q":"ok","filters":["OPEN"],"pageSize":25}`
    req := httptest.NewRequest(
        http.MethodPost, "/api/orders/search", strings.NewReader(body),
    )
    recorder := httptest.NewRecorder()
    searchHandler(recorder, req)

    if recorder.Code != http.StatusNoContent {
        t.Fatalf("expected 204, got %d", recorder.Code)
    }
}

func TestUnsupportedEncodingIsRejected(t *testing.T) {
    req := httptest.NewRequest(
        http.MethodPost, "/api/orders/search",
        strings.NewReader("{}"),
    )
    req.Header.Set("Content-Encoding", "gzip")
    recorder := httptest.NewRecorder()
    searchHandler(recorder, req)

    if recorder.Code != http.StatusUnsupportedMediaType {
        t.Fatalf("expected 415, got %d", recorder.Code)
    }
}
```

**Note:** In Go, valid raw string literals use **backticks**, for example:

```go
payload := `{"q":"ok","filters":[],"pageSize":25}`
```

The tests above exercise the handler directly; to test streaming/chunked behavior, use a **real HTTP server** with a client streaming the body. `httptest.NewRequest` with `strings.NewReader` usually sets `ContentLength` up front; an over-limit test may only exercise **early Content-Length rejection**. Add test cases with unknown-length bodies or custom readers at the integration layer.

### Testing actual side effects

Replace the end of the handler with a fake repository recording call counts. Assert that oversized requests result in **0 calls**. On real services, inspect DB state, queue jobs, and file artifacts; an HTTP 413 response alone does not prove zero side effects.

## 39. Node.js integration tests and monitoring for input limits

For the Express handler in section 29, you can use an HTTP testing client such as `supertest` to verify that middleware rejects the body before returning a JSON response. The example below assumes `app` is exported from the implementation module and the testing library is installed.

```js
import assert from "node:assert/strict";
import test from "node:test";
import request from "supertest";
import { app } from "./server.js";

test("valid small search succeeds", async () => {
  const response = await request(app)
    .post("/api/orders/search")
    .set("Content-Type", "application/json")
    .send({ q: "Nguyễn", filters: ["OPEN"], pageSize: 25 });
  assert.equal(response.status, 200);
});

test("oversized JSON is rejected", async () => {
  const response = await request(app)
    .post("/api/orders/search")
    .set("Content-Type", "application/json")
    .send({
      q: "x".repeat(70 * 1024),
      filters: [],
      pageSize: 25,
    });
  assert.equal(response.status, 413);
  assert.equal(response.body.code, "BODY_TOO_LARGE");
});

test("too many filter elements are rejected", async () => {
  const response = await request(app)
    .post("/api/orders/search")
    .send({
      q: "ok",
      filters: Array.from({ length: 21 }, () => "OPEN"),
      pageSize: 25,
    });
  assert.equal(response.status, 400);
  assert.equal(response.body.code, "INVALID_LIMIT");
});
```

### Test reliability

`supertest` tests the HTTP app handler directly, which can **bypass CDN, API gateway, load balancer, and hosting network behavior**. In CI, add E2E tests through staging ingress to verify real header/URL/body/connection behavior and confirm **no DB/queue/file side effects** occur after rejection.

### Metrics to track

| Metric | Purpose |
| --- | --- |
| `input_limit_rejections_total` by operation/limitType | Detect quota breaches and rollout issues |
| `request_body_bytes` histogram | Calibrate byte caps from legitimate traffic |
| `decoded_bytes` histogram | Detect decompression expansion |
| `parser_depth_rejections_total` | Assess nested JSON/XML/GraphQL rejections |
| `multipart_parts_rejected_total` | Form field/file count anomalies |
| `upload_temp_bytes` and cleanup failures | Monitor disk/resource leakage |
| `query_cost_budget_exceeded_total` | Surface GraphQL/search/DB amplification |
| `worker_timeout_total`/OOM | Availability risks |
| `llm_token_budget_exceeded_total` | Cost/agent loop protection |
| `too_large_valid_client_rate` by cohort | Measure false positives and UX impact |

Do not include **raw URLs, user text, full filenames, or unauthorized tenant IDs** in metric labels. Record details in RBAC-protected logs with pseudonymous correlation IDs, using **low-cardinality enums** for labels.

### Do not treat a 413 spike as a confirmed attack

An app update may accidentally send larger JSON; legitimate users may try uploading to the wrong route; a crawler may send unusual requests. Investigate by **endpoint, client version, tenancy/quota, raw-vs-decoded size, time, and policy changes** rather than assuming intent.

## 40. Twenty-six real-world input size limit scenarios

### A — Small JSON body with an extremely long filter array

A search endpoint accepts thousands of filters and builds a huge SQL `IN` list. The body is below the global cap, yet DB CPU spikes.

**Analysis:** Cap max list items and values; use bound parameters, tenant filters, query timeouts, and bounded result sizes. **Do not** expand `IN` arbitrarily just because the JSON parser accepted it.

### B — Request with valid `Content-Length` policy, but no pre-declared body length

A client streams chunks over HTTP/1.1 or HTTP/2; the handler only checks `Content-Length` and buffers everything.

**Analysis:** Check **actual bytes while reading the stream**, not relying on `Content-Length`; test chunked/streaming requests and cleanup on over-limit.

### C — A small gzip file expands into hundreds of MiB

The gateway blocks compressed bodies over 1 MiB, but the decompressor is allowed to allocate without bounds.

**Analysis:** Limit both compressed and uncompressed bytes, CPU/time, and recursion layers **inside the decompressor**; if the API does not need gzip, reject the encoding.

### D — Valid-sized request sent very slowly

A client holds many open connections, sending a few bytes per interval.

**Analysis:** A byte cap alone does not stop slow clients. Enforce header/body read deadlines, idle timeouts, concurrent connection limits, and backpressure.

### E — A form with huge numbers of tiny files

The upload endpoint allows 5 MiB/file, but does not cap file count or metadata.

**Analysis:** Add `maxFiles`, `maxParts`, aggregate total, per-file and per-field budgets, FD/inode/temp quotas, and partial-file cleanup.

### F — JS code counts emojis using `string.length`

The UI advertises a 100-character limit, while the backend counts UTF-8 bytes and rejects valid emoji strings early.

**Analysis:** Define the contract in bytes/code points/graphemes; align client and server validation while keeping a separate body-byte cap for DoS protection.

### G — Deeply nested JSON arrays

Payload is only a few kilobytes, yet a recursive parser/validator hits stack exhaustion.

**Analysis:** Enforce parser depth/token/node quotas rather than only checking `len(parsed_json)` after parsing; test in a lab with small depth caps.

### H — Duplicate JSON keys yield different values between gateway and app

The gateway inspects one field value for limits, while the downstream JSON parser picks a different value when keys repeat.

**Analysis:** Use consistent parser policy; reject duplicates if required by the field contract. Do not apply limits solely to pre-canonicalization representations.

### I — Uploaded archive declares a small uncompressed size but writes far more to disk

The extractor trusts entry metadata sizes and permits extraction; actual output exceeds quota.

**Analysis:** Count **actual bytes as written**, aggregate across entries, depth, and disk quotas; never trust archive metadata.

### J — A small image with huge pixel dimensions

The image file is only a few kilobytes, yet declares dimensions that make the decoder allocate a massive buffer.

**Analysis:** Enforce max pixel count, frames, decoded bytes, and worker memory/time; check multiplication overflow before allocating.

### K — Short regex pattern with expensive backtracking

A pattern under 100 characters causes a single request to take seconds of processing.

**Analysis:** Size limits help, but do not replace grammar restrictions, safe engines, and execution deadlines; test algorithmic complexity without harming production.

### L — GraphQL alias fan-out

A request of only a few hundred bytes uses many aliases to invoke expensive resolvers repeatedly.

**Analysis:** Enforce complexity scores/alias counts, depth, pagination caps, per-request resolver concurrency, and downstream query budgets.

### M — Database returns a massive blob for a small page size

The API returns only 10 records, but each record includes a binary document tens of MiB in size.

**Analysis:** Use field projection and response byte caps; do not treat row count as the sole proxy for memory/network cost.

### N — Queue message embeds a Base64 file

The producer puts a Base64 image in a JSON message; the consumer decodes the whole payload into RAM and passes it to OCR.

**Analysis:** Enforce message size caps, decoded byte caps, artifact references, consumer validation, OCR job quotas, and bounded retries.

### O — Poison message retried infinitely

An invalid event consistently crashes the parser and the queue retries it endlessly, congesting the system.

**Analysis:** Distinguish invalid data from transient errors; enforce retry budgets, DLQs, quarantine, and alert coverage. DLQs must also have retention and data-privacy controls.

### P — Internal batch API exposed to the Internet

An endpoint originally accepting 100,000 records from a trusted ETL job becomes public after a routing change.

**Analysis:** Separate internet-facing paths, authentication, per-role quotas, background imports, and scope-specific limits; never make internal limits the public default.

### Q — API Gateway rejects with 413, yet the application still creates a job

Async middleware creates a job as soon as upload starts, before the parser detects the payload exceeds the limit.

**Analysis:** Reserve quotas with expiry, and publish/dispatch jobs only after complete validation; on rejection, cancel pending work and assert zero side effects.

### R — CDN and application decompress at different points

The CDN checks compressed bytes; the application receives the decoded representation and has no post-decompression cap.

**Analysis:** Document the representation at each boundary, enforce both encoded and decoded quotas, and test through the actual CDN/ingress.

### S — User text normalized after validation

The validator measures length in form A, while the business parser normalizes/decodes further into form B before processing.

**Analysis:** Enforce limits on the canonical representation while maintaining raw byte budgets and capping each transformation; avoid double decoding.

### T — A tiny LLM prompt triggers a tool loop

A 20-byte user message causes the agent to loop search→summarize→search dozens of times.

**Analysis:** Enforce max agent iterations/tool calls, token/cost/wall-clock budgets, and executor authorization. Prompt injection can trigger loops that byte limits cannot stop.

### U — RAG tool result returns megabytes of text

The agent needs only 3 excerpts, yet the retrieval service returns full documents, exhausting context/memory.

**Analysis:** Cap chunk count, per-chunk/total bytes, model-specific token limits, and source provenance. Do not assume truncating documents removes forged instructions.

### V — CSV with millions of short columns

An export/import pipeline streams CSV and caps only each field at 64 bytes.

**Analysis:** Enforce max columns, rows, total bytes, parser CPU/time, and output formula policy. A file compliant per cell can still be structurally huge.

### W — Oversized input rejected, but error logger records the entire body

The app returns 413 yet logs the payload, filling disk/SIEM and leaking tokens.

**Analysis:** Emit bounded structured events with no raw body, low-cardinality metrics, and retention policies.

### X — Concurrency blows the budget even though each request is valid

One request using 2 MiB RAM is fine, but thousands of concurrent requests cause OOM.

**Analysis:** Enforce per-tenant concurrency, queueing/backpressure, memory quotas, rate limits, and load tests; body caps do not replace resource budgets.

### Y — Timeout returns an error while the child process keeps running

A PDF rendering worker exceeds its deadline; the HTTP handler returns a timeout, but the child subprocess retains FDs and CPU.

**Analysis:** Kill the entire process group/job cgroup/sandbox, release FDs/temp files, and verify no orphan processes remain; HTTP timeouts alone are insufficient.

### Z — Sudden limit reduction breaks legitimate clients

The security team lowers a global limit from 20 MiB to 1 MiB, breaking mobile uploads and batch imports.

**Analysis:** Use route-specific budgets, measure legitimate traffic, use canary/shadow monitoring, build dedicated upload paths, and provide client migration support. Security limits need owners and UX regression checks.

## 41. Incident response, remediation, and measuring limit effectiveness

An input-size DoS incident may surface via **OOM kills, queue backlogs, 5xx spikes, parser timeouts, full disks, DB query latency, or LLM token cost surges**. Do not assume every spike is an attack; gather evidence first.

### Eight-step runbook

1. **Identify symptoms:** request paths, body/decoded byte distributions, user/task cohorts, error codes, CPU/memory, worker restarts, and queue lag.
2. **Selectively contain:** rate limits/routing protection, lower concurrency, temporarily disable high-risk endpoints if needed—avoid blocking all legitimate users indiscriminately.
3. **Locate the boundary:** gateway buffer? decompression? parser? DB? regex? file decoder? LLM tool loop? outbound response?
4. **Protect data:** never copy raw bodies/secrets into incident tickets; use trace IDs, redacted metadata, and synthetic test fixtures.
5. **Verify side effects:** did rejected requests create DB rows, emit messages, store files, or enqueue background jobs?
6. **Fix root cause:** enforce limits **before** expensive allocations/parsing, and add downstream semantic budgets and cancellation.
7. **Isolated regression tests:** test `L-1`, `L`, `L+1`, compressed expansion, concurrent traffic, valid-client baselines, and cleanup.
8. **Roll out and monitor:** policy version/canary, 413 false positives, latency, memory/queue health, and affected customers.

### Root-cause investigation table

| Observation | Hypotheses to check |
| --- | --- |
| Memory spikes before 413 | App/proxy buffers before checking limit; decompressor allocates large buffer |
| High CPU on small bodies | Regex, GraphQL fan-out, parser nesting, DB query cost |
| Disk fills after rejected uploads | Temp files not cleaned up, missing aggregate quota |
| 413 spike after deploy | Client version changed, policy limit too tight, proxy config drift |
| Queue backlog | Consumer decode/validation too costly, poison-message retries |
| OOM only under high traffic | Concurrency/memory amplification rather than per-request bytes |
| LLM cost spike | Tool loops, retrieval chunks, model output budget |
| Data leak in logs | Error handler/instrumentation logging raw payloads |

### Do not treat scanner or proxy logs as complete proof

A request returning 413 at a proxy while the client retries infinitely can still create **availability pressure**. Measure **rate/retry behavior, capacity**, and behavior under concurrent failures. A worker OOM may be caused by a library memory leak unrelated to request size; rely on **timelines, resource profiles, and reproducible fixtures**.

### Limit change procedure

Each change should record:

```yaml
changeType: INPUT_LIMIT_POLICY
operation: orders.search
limitKey: maxBodyBytes
oldValue: 131072
newValue: 65536
unit: bytes
enforcementLayer: app-ingress
reason: parser-memory-budget
owner: api-platform-team
expectedError: 413
tests:
  - exact-limit
  - one-byte-over-limit
  - streaming-without-content-length
  - valid-unicode-request
  - no-downstream-side-effects
rollout: staged-canary
```

This is a **policy-change fixture**, not a real product configuration. The process matters more than field names: implementers need to know **who owns it**, **which metric** the limit measures, **where** it is enforced, and **which tests** prove it cannot be bypassed.

## 42. Architecture, code review, and operations checklist for input size limits

### A. Threat model and budget design

1. Are HTTP, queues, webhooks, files, tool results, DB-stored data, and LLM context all listed as untrusted sources to check?
2. Is the first **parse/interpret point** vulnerable to DoS identified?
3. Are raw bytes, decompressed bytes, decoded text, and semantic complexity distinguished?
4. Are limits scoped by **operation/route** rather than using a global max as every default?
5. Do limits have an owner, policy version, units, and expected error?
6. Are KiB/MiB distinguished from kB/MB, and is framework string-limit parsing verified?
7. Are per-request, per-tenant, and concurrency budgets all applied?
8. Are worker memory/CPU/disk quotas accounted for when choosing size caps?
9. Is there a positive baseline ensuring legitimate data still succeeds?
10. Are the actually needed input types and semantics defined?

### B. HTTP ingress, framing, and streaming

11. Are request target/URL/query string and header sections bounded separately?
12. Are counts of headers, cookies, params, and repeated keys limited?
13. Is an over-limit validated `Content-Length` rejected early?
14. Are **actual stream bytes** counted even when `Content-Length` is absent?
15. Is buffering the full body avoided before checking limits?
16. Are allocations based on raw client-declared sizes prevented?
17. Are HTTP/1.1 chunked, HTTP/2, and HTTP/3 semantics reviewed across the gateway?
18. Do edge, proxy, and app share consistent parser/protocol behavior?
19. Are responses/codes clear for 413/414/431 and semantic 400/422 per contract?
20. Are rejection and connection cleanup handled properly per runtime?
21. Are read/header/idle/write deadlines configured appropriately?
22. Is backpressure applied when clients stream faster than consumers?

### C. Decompression and canonicalization

23. Are compressed bytes and uncompressed bytes limited independently?
24. Is expansion stopped **during decompression**, rather than after allocating a full buffer?
25. Do decompressors have CPU/time/memory quotas?
26. Are nested compression layers and ratio policies controlled where appropriate?
27. Is it explicit which layer decompresses: CDN/proxy/app/worker?
28. Are unsupported `Content-Encoding` values rejected before costly parsing?
29. Are post-decode limits enforced after Base64/percent/HTML/JSON decoding per contract?
30. Are double decoding and post-validation/post-authz re-normalization avoided?
31. Are Unicode code points/UTF-8 bytes/UTF-16 units checked per field contract?
32. Are raw bidi/control chars kept out of logs to prevent log-viewer spoofing?

### D. Parser and semantic limits

33. Does JSON cap depth, nodes, keys, tokens, arrays, and field lengths where needed?
34. Do you know which parsers build the entire object graph before schema validation?
35. Are unknown fields and duplicate keys rejected per a consistent policy?
36. Are per-field strings and enums capped, not just total body bytes?
37. Does multipart cap total bytes, per-file bytes, file count, part count, and metadata?
38. Are disk quotas/temp cleanup and upload session limits enforced?
39. Has XML disabled external entities/DTDs when unneeded and bounded expansion?
40. Does the YAML safe loader enforce alias/depth/size budgets beyond constructor allowlists?
41. Does CSV enforce row/column/field counts and an output formula policy?
42. Does GraphQL cap depth, field/alias counts, complexity, batching, and pagination?
43. Do search/regex/full-text query grammars have complexity budgets and timeouts?
44. Do SQL/NoSQL still use typed parameterization/allowlists rather than treating length caps as injection fixes?
45. Do URL/path/identifier validators share canonicalization with consumers?
46. Are invalid types, nulls, huge numbers, duplicate arrays, and Unicode tested?

### E. File/media/archive workloads

47. Are actual file bytes validated instead of raw filename/MIME/headers?
48. Are media dimension/pixel/frame/page/duration limits enforced before allocation where feasible?
49. Is integer overflow guarded when computing pixel counts or decoded sizes?
50. Does archive extraction count actual output bytes and aggregate size?
51. Are entry counts, nesting depth, single-entry bytes, and symlink/hardlink policies capped?
52. Has the extractor undergone separate path confinement/TOCTOU review?
53. Do complex parsers and converters run sandboxed with least privilege?
54. Are stdout/stderr, subprocess lifetimes, and process-tree cleanup bounded?
55. Are outputs quarantined and checked for size/type/owner before publishing?
56. Are parallel decode/render jobs limited per tenant?

### F. Database, LLM, queues, and downstream cost

57. Are `IN` lists/filter counts, page sizes, and result rows/bytes capped?
58. Are DB query timeouts, tenant scopes, and concurrency limits enforced?
59. Are user-controlled raw sorting/query expressions outside allowlists blocked?
60. Are LLM token budgets model-specific, and are retrieval chunk/tool result sizes capped?
61. Are max agent iterations/tool calls/cost and tool-broker authorization enforced?
62. Are message size limits enforced at producer/broker/consumer, including decoded/semantic costs?
63. Are DLQ/retry quotas configured so poison messages do not loop infinitely?
64. Are artifact references used for large payloads instead of embedding Base64 in messages?
65. Are output response bytes/serialization budgets enforced?
66. Are cancellation propagation and zero partial side effects ensured when limits are exceeded?

### G. Tests, telemetry, and operations

67. Are `L-1`, `L`, and `L+1` tested against the exact byte metric being limited?
68. Are streaming-without-length and chunked integration tests run through a real HTTP server?
69. Are compressed/decompressed, nested JSON/XML, multipart, and media fixtures bounded in tests?
70. Are tests run against proxy/CDN/ingress rather than only direct handlers?
71. Are high numbers of concurrent legal-sized requests tested against resource ceilings?
72. Is it verified that rejections produce zero DB writes, queue jobs, files, or external side effects?
73. Are cleanup paths tested for temp files, sockets, child processes, and canceled jobs?
74. Is it guaranteed that parser/gateway failures never fall back to an unlimited mode?
75. Are logs structured with `limitType` and observed thresholds, without raw payloads?
76. Are metric labels bounded, with no user-controlled paths/text causing cardinality explosion?
77. Are dashboards monitoring 413/4xx, parser timeouts, OOMs, queue lag, and valid-client reject rates?
78. Do alerts distinguish suspected attacks from rollout/client compatibility issues?
79. Are major limit changes evaluated via canary/shadow mode first?
80. Does client/API documentation clearly state valid limits and split/stream upload mechanisms?
81. Are owners, incident runbooks, and periodic reviews tied to dependency/framework upgrades?
82. Are payload privacy/retention and forensic reference policies evaluated?
83. Are test outcomes distinguished as PASS/FAIL/INCONCLUSIVE/SKIPPED, never counting skipped as pass?
84. Is it documented which limits protect performance versus injection grammar or authorization?

### Short pre-release self-check

```text
[ ] I know which layer enforces body/header/URL limits.
[ ] I count actual bytes before buffering or parsing.
[ ] Decompressed, normalized, and semantic budgets are checked independently.
[ ] Multipart, nested JSON/XML, GraphQL, and archives have separate limits.
[ ] File/media decoding has pixel/page/entry/time/memory quotas.
[ ] Query/regex/LLM tool loops have execution budgets, not just input byte caps.
[ ] Authentication/authorization, parameterization, and output encoding are still enforced.
[ ] Concurrency/rate/disk/output/CPU quotas align with the body limit.
[ ] Rejection happens before side effects and cleans up completely.
[ ] Tests cover exact limit, one-byte-over, chunked/no-length, and positive baseline.
[ ] Raw oversized payloads, secrets, and high-cardinality identifiers are never logged.
[ ] A rollout plan, monitoring, and legitimate-client guidance are in place.
```

## 43. Summary

**Input size limits** are an essential control in **Performance and DoS**, preventing systems from processing unbounded volumes or complexity of data from untrusted sources. Yet a single global `maxBodyBytes` cannot solve every problem: data can be **compressed, decoded, transformed, parsed into graphs, fanned out into DB calls, expanded in renderers, or trigger repeated tool invocations**.

Key principles:

1. **Limit where resources are consumed:** count bytes on streaming ingress, decoded bytes during decompression, depth/nodes in parsers, and cost in downstream interpreters.
2. **Do not rely on client metadata:** `Content-Length` is useful for early rejection, but **actual bytes** must be metered, including chunked/streaming requests.
3. **Limit across multiple dimensions:** total request, per-field, array/part counts, nesting depth, archive expansion, media dimensions, DB rows, LLM tokens, CPU/time, and output bytes.
4. **Enforce before buffering or allocating:** check remaining budget, use streaming/backpressure, and clean up temp storage; rejecting after full parsing is too late for parse-time DoS.
5. **Coordinate across layers:** CDN/WAF, reverse proxy, framework, parser, worker, DB, and object storage must agree on representations and enforcement.
6. **Stop request-volume DoS:** rate/concurrency/tenant quotas and deadlines remain necessary even when each individual body is bounded.
7. **Do not equate size limits with injection prevention:** a short string can still trigger SQLi, XSS, SSTI, or prompt injection when interpreted as syntax or privilege; still apply binding, allowlists, encoding, authorization, and sandboxing.
8. **Test at the right trust boundaries:** `L-1`, `L`, `L+1`, missing Content-Length, compressed expansion, deep structures, real proxy/server, and **zero side effects** on rejected inputs.
9. **Minimize blast radius and protect privacy:** structured logging, no raw payload dumps, bounded errors, cancellation, and incident response.
10. **Tune with data:** per-endpoint/workflow limits, measuring valid-client distributions, canary rollouts, and reviews as products/frameworks evolve.

**Remember:** *A limit only has value when it is enforced **before** the resource-consuming step it is meant to protect.* Set budgets across **size, complexity, time, concurrency, and privilege**—and prove through testing that over-budget inputs are rejected **without exhausting resources or causing unintended side effects**.

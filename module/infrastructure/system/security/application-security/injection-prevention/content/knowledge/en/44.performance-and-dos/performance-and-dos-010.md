# Memory budget: Designing memory budgets to prevent resource-exhaustion DoS in injection defense

> **Chapter:** Performance and DoS  
> **Lesson:** Memory budget  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — preventing injection when untrusted data is interpreted as queries, commands, or executable syntax. Topics connect SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection alongside parameterization, output encoding, resource limits, testing, and context-aware defense.

## Learning objectives

After this lesson, readers can:

1. Distinguish **input size limits**, **decoded size limits**, **in-memory representation limits**, **per-operation memory budgets**, and **process/pod memory limits**.
2. Explain why even small inputs can trigger DoS via decompression, XML entity expansion, JSON nesting, GraphQL alias fan-out, template expansion, regex, or database result fan-out.
3. Build a memory budget accounting for **baseline**, runtime overhead, headroom, concurrent requests/jobs, and per-stage memory usage.
4. Enforce limits **before large allocations or object construction**, instead of waiting for OOM to handle failures.
5. Apply streaming, backpressure, admission control, bounded queues, pagination, and cancellation with accurate semantics.
6. Understand differences between heap, RSS, native/off-heap buffers, cgroups, and memory controls in JVM, Node.js, Python, Go, and .NET.
7. Write security tests for oversized bodies, excessive nesting, queries returning excessive rows, large decompressed archives, and worker fan-out.
8. Monitor memory saturation, OOM events, GC activity, queue depth, parse rejections, and endpoint-level amplification.
9. Design over-limit responses that **fail closed** on protected actions while avoiding retry storms.
10. Turn DoS and resource-exhaustion lessons into owned budgets, automated tests, and staged rollout processes.

## 1. What is a memory budget?

A **memory budget** is an explicit limit on the memory resources an operation or group of operations may consume, backed by mechanisms to **estimate, measure, enforce, and respond** when limits are reached.

A design may specify:

- An HTTP request may receive at most a defined byte count.
- After decompression, the decoded payload must stay within a separate limit.
- A JSON/XML document cannot create more than a bounded number of nodes or nesting levels.
- A query must not materialize millions of rows into RAM at once.
- A conversion worker runs with a cgroup cap and only executes a calculated number of concurrent jobs.
- The overall service reserves headroom for GC, buffers, threads, logging, and traffic bursts.

Key point: **a memory budget is a measurable, enforceable constraint**, not a vague slogan like "process reasonable data."

## 2. Connection to injection prevention

Injection is commonly described as **data turning into syntax**. Yet even without exfiltrating unauthorized data, an input can trigger memory-intensive processing:

```text
Untrusted bytes / structured input
     |
     v
Decompress / decode / deserialize
     |
     v
Parse and construct objects / AST
     |
     v
Evaluate query / regex / template / graph
     |
     v
Materialize response / render / tool output
     |
     v
Shared memory, CPU, queues and downstream systems
```

Examples:

- **SQL/NoSQL:** syntactically safe query that returns an enormous result set, materialized wholly in RAM by an ORM.
- **XML/XXE:** entity expansion or parser tree construction consumes memory before validation completes.
- **Templates:** recursion or output expansion produces huge strings even inside a sandboxed engine.
- **Regex:** catastrophic backtracking mostly burns CPU, while input buffers, captures, and retries also raise memory pressure.
- **Prompt/tool:** long inputs, many retrieved chunks, tool responses, and conversation history create token, cache, and buffer amplification.
- **OS commands:** a subprocess emitting unbounded stdout/stderr gets buffered completely into memory by its parent.

**Preventing data→code is the direct defense; a memory budget bounds consumption whenever parsers or evaluators still have to handle low-trust data.**

## 3. Threat model: who controls what?

Before picking limit numbers, determine:

| Factor | Questions |
|---|---|
| Actor | Anonymous user, authenticated user, partner, background producer, or compromised service? |
| Source | HTTP body, multipart, archive, file, WebSocket, GraphQL, queue, DB-stored content, or tool output? |
| Transform | Decompression, UTF-8 decoding, JSON/XML parsing, object mapping, template rendering, or query execution? |
| Memory sink | Heap object graph, native buffer, temp storage cache, DB result array, or process output? |
| Concurrency | How many requests, jobs, or chunks can reside in memory together? |
| Authority | How much fan-out can a single request induce across resources or actions? |
| Control | Body cap, parser depth, per-tenant quota, semaphore, cgroup, timeout, or abort? |
| Observable result | Rejection, cancellation, 429/413/422/503, OOM/restart, or partial side effects? |

A small uploaded file is not automatically low-risk if it contains compressed archives or expressions whose parsed representation balloons.

## 4. Types of memory to distinguish

- **Wire bytes:** bytes received over the network prior to decoding/decompression.
- **Decoded bytes:** data after decompression, character decoding, or base64 decoding.
- **Logical payload size:** number of characters, items, nodes, or records in the content.
- **Heap allocations:** objects, arrays, strings, maps, and parser ASTs.
- **Native/off-heap memory:** buffers, native libraries, image decoders, TLS state, mmap, and JVM direct buffers.
- **Resident Set Size (RSS):** physical memory resident in the process, with OS/runtime-specific behavior.
- **Cgroup-accounted memory:** memory charged to the container/cgroup, which may include page cache or items outside heap.
- **Peak live set:** data genuinely retained concurrently during a processing phase.
- **Peak allocated/resident footprint:** the real maximum that triggers OOM.

**Limiting a `maxBodyBytes` setting is not equivalent to capping heap or RSS.** A 100 KiB string can spawn numerous objects and copies during parsing and transformation.

## 5. Basic budgeting formula

Assuming components are accounted for **without double-counting**, a simple model is:

\[
M_{\text{available}}
= M_{\text{limit}}
- M_{\text{baseline}}
- M_{\text{runtime reserve}}
- M_{\text{headroom}}
\]

Additional memory limit per concurrent operation:

\[
B_{\text{operation}}
\leq \frac{M_{\text{available}}}{C_{\text{peak}}}
\]

Where:

- `M_limit`: process/container/pod memory cap per deployment model.
- `M_baseline`: resident memory at idle/background load without the target workload.
- `M_runtime reserve`: reserve for native buffers, GC, threads, and runtime variability **not already included in baseline**.
- `M_headroom`: safety margin for traffic spikes and telemetry.
- `C_peak`: concurrency reached at peak memory demand.

This is an **estimation method**, not an exact equation across every garbage collector or allocator. Validate against peak RSS and cgroup memory under load.

## 6. Example API budget calculation

**Illustrative** assumptions:

| Component | Expected allocation |
|---|---:|
| Container hard limit | 512 MiB |
| Measured process baseline | 160 MiB |
| Additional runtime/native reserve | 96 MiB |
| Operational headroom | 64 MiB |
| Remaining for request allocations | 192 MiB |
| Peak concurrent heavy requests | 8 |
| Average budget per request | 24 MiB |

Calculation:

\[
512 - 160 - 96 - 64 = 192\text{ MiB}
\]

\[
192 / 8 = 24\text{ MiB/request}
\]

Notes:

1. These numbers are **illustrative**, not production defaults.
2. `baseline` and `runtime reserve` must not double-count; if hard to separate, use measured peak plus safety headroom.
3. Account for sidecars within the **appropriate quota scope**; Kubernetes pod vs container boundaries have distinct semantics.
4. One request might use over 24 MiB if guarded by dedicated admission control or when concurrent requests are light, but **never rely on luck** when all 8 concurrent requests are heavy.
5. Runtime GC and allocator fragmentation raise peak usage above live object sizes alone.

## 7. Peak memory across processing stages

A 4 MiB request can exist in multiple forms simultaneously:

```text
HTTP raw buffer           4 MiB
Decompressed body        12 MiB
Decoded strings           variable
Parsed JSON objects       variable
Validated DTO             additional copy?
Query result array        10 MiB
Serialized output         8 MiB
Logging/tracing buffers   variable
```

Do not blindly sum every stage: some allocations **overlap in time**, while earlier versions may be freed before later stages run. A memory budget must evaluate **peak concurrent live allocations**, not raw input bytes alone.

Prefer streaming and zero/low-copy processing where possible, while tracking buffer ownership and lifetime. Even a "streaming" API can end up buffering the full payload in upstream middleware.

## 8. Multi-layer budgets: each layer stops a different growth vector

| Layer | Sample budget | Primary threat |
|---|---|---|
| CDN/gateway | HTTP header/body wire limits | Oversized ingress |
| Decompression | Decoded bytes and ratio | Compression expansion |
| JSON/XML parser | Depth/nodes/tokens/string length | Parser/object expansion |
| Domain DTO | Field count/array length | Large valid structures |
| Query engine | Rows/bytes/time/concurrency | Massive materialization |
| Template/regex | Output steps/time/size | Recursive or unbounded evaluation |
| Tool/subprocess | stdout bytes/RSS/time | Untrusted tool output |
| Queue/worker | In-flight jobs/prefetch | Resident backlog |
| Container/cgroup | Memory hard cap | Last-resort process protection |
| Tenant/account | Concurrent expensive operations | Fairness and abuse |

A **hard OOM cap** at the cgroup layer is an outer backstop, not a substitute for inner guards. By the time the kernel kills a process, many legitimate requests may already fail.

## 9. Amplification patterns: wire bytes do not reflect decoded bytes

Steps that amplify size include:

- Gzip/brotli decompression.
- Base64 decoding followed by binary/JSON parsing.
- Unicode normalization and internal string representations.
- XML entity expansion.
- JSON nesting into high-overhead object graphs.
- YAML aliases/references.
- GraphQL aliases/fragments causing resolver fan-out.
- Image dimensions expanding into raw pixel buffers.
- PDF/office document rendering.
- SQL result fan-out.
- Template loop expansion.

A 1 MiB **compressed body cap** does not keep decoded output under 1 MiB. Place limits before, during, and after each transformation your API supports.

## 10. Input amplification ratio is not the sole limit

Simple definition:

\[
A = \frac{\text{decoded size}}{\max(\text{compressed size}, 1)}
\]

Verify two conditions:

\[
\text{decoded size} \leq B_{\text{decoded}}
\]

and where applicable:

\[
A \leq A_{\max}
\]

Ratios help catch extreme compression bombs, yet are **insufficient alone**: a 50 MiB compressed archive with an ordinary ratio still decompresses past memory budgets, while a tiny payload with a high ratio might yield negligible decoded size. Likewise, image pixel expansion can be huge without involving HTTP body compression ratio.

**Absolute decoded bytes + structural/resource budgets + concurrency caps** matter far more than any single ratio check.

## 11. Parser depth, breadth, and node counts

An object can be shallow yet extremely wide:

```json
{
  "items": [
    {"id": 1},
    {"id": 2},
    {"id": 3}
  ]
}
```

To bound memory, control at least:

- Maximum nesting depth.
- Maximum total fields, elements, and nodes.
- Maximum array length.
- Maximum string and field-name bytes.
- Maximum numeric token length.
- Maximum total decoded bytes.
- Maximum per-request parsing time.
- Safe handling of duplicate keys and unsupported tokens.

Bounding depth alone fails against flat objects with millions of fields; bounding field count alone fails against one gigantic string.

## 12. Object overhead: 100,000 items cost more than source bytes

When parsers instantiate objects:

- Every object carries header, metadata, and allocator overhead.
- Hash maps allocate bucket arrays, slots, and hashes.
- Strings carry backing storage and encoding overhead.
- Arrays/lists allocate capacity often exceeding logical length.
- References/pointers consume memory.
- Key duplication vs interning varies by runtime.
- Garbage collection adds metadata, generational buffers, and fragmentation.

Consequently, 10 MiB of JSON can consume **far more than** 10 MiB of heap. Never assume a single universal multiplier across Java, Python, Node.js, and Go; **benchmark your actual parser and object shapes**.

## 13. Unicode: character counts are not byte or memory sizes

Keep distinct concepts straight:

- UTF-8 bytes.
- Unicode scalar values / code points.
- Grapheme clusters.
- JavaScript UTF-16 code units.
- Runtime string representation bytes/memory.

`len(text)`, `text.length`, or character-counting helpers can diverge from wire and decoded byte lengths. One visual glyph can consist of multiple code points.

Budgets must name exact units: **bytes**, **code points**, **UTF-16 units**, **array length**, **nodes**. At network and memory boundaries, enforce byte limits at the right layer; UI character caps mainly enforce UX and domain rules.

## 14. Streaming does not automatically guarantee constant memory

Streaming stays memory-safe only when:

1. The pipeline avoids reading the full body upfront.
2. Total wire bytes and decoded bytes are both capped.
3. Parsers genuinely operate incrementally.
4. Consumers process each chunk/record and release ownership.
5. Consumer backpressure slows the producer.
6. Unprocessed queues/buffers have bounded capacity.
7. Cancellation and timeouts cleanly close upstream and downstream handles.
8. Results are not collected into a list just to "render at the end."
9. Full payloads are not buffered into logs.
10. Tests observe peak memory.

A generator yielding record by record still materializes everything if the caller runs `list(generator)` or `readAllBytes()`.

## 15. Node.js: check limits before buffering chunks

**Illustrative sketch for raw HTTP bodies in Node.js**:

```javascript
async function readBounded(req, maxBytes) {
  if (!Number.isSafeInteger(maxBytes) || maxBytes <= 0) {
    throw new TypeError("Invalid maxBytes");
  }

  const chunks = [];
  let total = 0;

  for await (const chunk of req) {
    total += chunk.length;
    if (total > maxBytes) {
      throw new Error("BODY_TOO_LARGE");
    }
    chunks.push(chunk);
  }

  return Buffer.concat(chunks, total);
}
```

Key characteristics:

- Checks **before pushing the chunk** into the array, avoiding retaining oversized data.
- The current chunk already arrived in memory; sockets or upstream middleware may also buffer ahead.
- Account for peak Buffer + array + concatenated Buffer: `Buffer.concat` creates a copy.
- Production handlers must also handle parsers, HTTP 413 responses, stream abort/cleanup, slow clients, and compressed bodies separately.
- If simply forwarding to object storage, avoid `Buffer.concat` altogether.

This is not a complete body parser; do not deploy it instead of vetted production middleware.

## 16. Python: bounded async reading without unnecessary joins

**Illustrative sketch** on a framework-provided async stream:

```python
async def read_limited(stream, max_bytes: int) -> bytes:
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive")

    chunks = []
    total = 0

    async for chunk in stream:
        total += len(chunk)
        if total > max_bytes:
            raise ValueError("payload too large")
        chunks.append(chunk)

    return b"".join(chunks)
```

Limitations:

- Retaining `chunks` and calling `b"".join` pushes peak memory above `total`.
- The underlying stream must truly stream; many frameworks buffer the body before handlers run.
- For record-by-record workflows, parse incrementally and skip `join`.
- Enforce a separate decoded cap on compressed payloads.
- Handle connection, stream, and job cleanup on exceptions per framework conventions.
- Use framework 413 handlers and request-lifecycle guards in production.

Checking `len(request.body)` after the framework has read the entire payload is **too late** to prevent the initial allocation.

## 17. Java/JVM: heap cap is not total process memory

A JVM process allocates across:

- Java heap.
- Metaspace, code cache, and thread stacks.
- Direct ByteBuffers and off-heap/native allocations.
- JNI and native decoders.
- GC and runtime structures.
- Memory-mapped files and TLS buffers.
- Container/cgroup accounting.

Setting `-Xmx` equal to the full container memory limit risks native/cgroup OOM kills before Java heap hits its cap.

Guidelines:

1. Reserve headroom outside `-Xmx`.
2. Verify parsing constraints of Jackson, XML, and protobuf libraries for your exact versions.
3. Use streaming APIs for large payloads.
4. Cap request bodies across proxy, servlet, and app layers.
5. Configure query fetch sizes and pagination; avoid collecting all rows.
6. Monitor both heap used/committed and process/container memory.
7. Load-test with GC logs enabled under high concurrency.
8. Never treat `OutOfMemoryError` as a reliably recoverable validation exception.

## 18. Go: stream from `http.Request` with a hard byte cap

`net/http` example:

```go
func handle(w http.ResponseWriter, r *http.Request) {
    const maxBytes = 64 << 10 // Example 64 KiB budget.
    r.Body = http.MaxBytesReader(w, r.Body, maxBytes)
    defer r.Body.Close()

    var input struct {
        Status string `json:"status"`
    }

    decoder := json.NewDecoder(r.Body)
    decoder.DisallowUnknownFields()

    if err := decoder.Decode(&input); err != nil {
        http.Error(w, "invalid or oversized body", http.StatusBadRequest)
        return
    }
    // Also reject trailing JSON values in production.
    // Apply domain limits and authorization before side effects.
}
```

This is an **illustrative snippet**, omitting imports and production error mapping:

- `MaxBytesReader` limits bytes read from the request body at this boundary; if earlier middleware decompresses or decodes, apply limits **before** size expansion.
- Map `MaxBytesError` properly to HTTP 413 in production instead of a generic 400.
- `DisallowUnknownFields` does not cap nesting depth, string length, item counts, or duplicate JSON keys.
- Calling `Decode` once does not reject trailing JSON values; verify EOF / trailing bytes.
- `json.Decoder` still allocates objects and strings; benchmark peaks and add domain limits.

## 19. .NET: bound transport/body sizes and downstream allocations

For ASP.NET Core / managed runtimes:

- Kestrel request-body limits and reverse-proxy limits may apply at different layers.
- Multipart/form limits do not substitute for raw body caps across all routes.
- `System.Text.Json` offers max depth and config options; also add field, array, and domain limits.
- `IAsyncEnumerable` and streaming APIs avoid full materialization only if consumers stream too.
- `ArrayPool`/`MemoryPool` cut allocations but require strict buffer ownership and lifetimes.
- Image, PDF, and native libraries allocate off-heap memory.
- Monitor LOH, GC activity, process RSS, and container memory.
- Propagate cancellation tokens to DBs, network calls, and workers.
- Response writes and buffering also consume memory under concurrency.

**Never assume typed DTO serialization enforces a memory budget**; a type-valid string or array can still be huge.

## 20. Container/cgroup memory limits are the last line of defense

Kubernetes and Docker memory limits impose cgroup caps; breaching them can trigger OOM kills depending on kernel, runtime, and configuration. Consequences include:

- Dropped in-flight requests and jobs.
- Crash-restart loops degrading availability.
- Retries re-running non-idempotent work.
- Queue backlogs shifting onto surviving replicas.
- Slow or load-amplifying autoscaling reactions.
- Immediate memory spikes during post-restart cache warm-up.
- Alert storms obscuring the triggering workload.

Pair cgroup limits with **early rejection, per-operation budgets, concurrency caps, bounded queues, and cancellation**. Never rely on OOM kills as normal input validation.

## 21. HTTP ingress: `Content-Length` is not a sole source of truth

Check:

- Whether `Content-Length` is present, valid, and parsed identically by proxies and backends.
- Whether `Transfer-Encoding: chunked` and streaming bodies enforce hard byte caps.
- Whether HTTP/2 or HTTP/3 flow-control windows are confused with application allocation caps.
- Whether reverse proxies buffer full bodies before passing requests to the app.
- Whether client disconnects halt parsing and queued work.
- Whether header counts, total header bytes, cookies, and URL lengths have dedicated caps.
- Whether compressed bodies are decompressed at the proxy or inside the app.
- Whether route overrides for uploads/webhooks stay within overall memory budgets.

`Content-Length` can be absent or fail to match the **decoded representation**. Never trust client headers instead of counting bytes read.

## 22. Multipart uploads: per-file caps differ from aggregate limits

Multipart payloads can carry many parts, many small files summing to huge sizes, huge text form fields, oversized filenames/headers, or compressed archives parsed downstream.

Enforce budgets on:

1. Total decoded request bytes.
2. Maximum part count.
3. Per-part header bytes and counts.
4. Per-file and aggregate file bytes.
5. In-memory buffering threshold before spilling to disk.
6. Temporary disk capacity and retention.
7. Maximum concurrent uploads per tenant/service.
8. Downstream archive/document parser budgets.

**Spilling to disk reduces RAM pressure without eliminating DoS**: temp disk space, I/O bandwidth, and file descriptors still need caps. A middleware "file size limit" does not automatically cap form-field counts or aggregate multipart sizes.

## 23. JSON: type-valid inputs can still be oversized

A JSON parser may receive:

- An extraordinarily long string.
- An array with huge element counts.
- Repeated or excessively long keys.
- Deeply nested objects and arrays.
- Extremely long numeric tokens.
- Type-valid nested structures creating huge fan-out.

Example domain contract:

```json
{
  "status": "open",
  "ids": [1, 2, 3],
  "limit": 20
}
```

Do not just check that `ids` is an array; cap its length, restrict `status` to an enum, bound `limit` to a range, reject unknown fields if required by contract, and cap total decoded bytes, depth, and duplicate security-sensitive keys.

**JSON parsing never acts as a sanitizer for NoSQL operator injection or memory exhaustion.**

## 24. XML/XXE: prevent expansion before huge allocations

XML entity expansion, DTDs, or DOM tree construction can heavily amplify memory usage.

Practices:

- Disable or reject DTDs and external entities per use case.
- Disable external file/network resolvers unless explicitly required.
- Cap decoded bytes, element counts, nesting depth, attributes, and text-node lengths.
- Use SAX/StAX incremental parsers when appropriate.
- Audit XInclude/XSLT imports and URI resolvers separately.
- Enforce across all consumers: APIs, workers, ETL pipelines, and legacy batch jobs.
- Never fall back to a permissive parser after parse failures.
- Enforce memory/time quotas on native XML libraries.
- Test with synthetic dummy DOCTYPE and bounded large fixtures in a sandbox.

**Disabling XXE alone does not secure XPath expressions; XPath variable binding alone does not stop XML entity expansion.**

## 25. YAML aliases and unsafe deserialization

YAML anchors/aliases, custom tags, and constructors can cause memory spikes or code execution.

Budget controls:

- Use a safe loader limited to approved primitive/collection types for untrusted inputs.
- Cap total bytes, nesting depth, aliases, and node counts.
- Avoid unbounded deep-copy expansion of shared alias graphs.
- Disallow arbitrary class/object constructors.
- Detect cycles during traversal or serialization.
- Cap output size when transforming YAML → JSON/HTML.
- Never dump full documents into parser error logs.
- Never fall back to an unsafe loader.

Aliases are often represented internally as **references**; actual memory amplification depends on the library and whether downstream steps clone or expand nodes. Avoid claiming all YAML aliases always amplify memory by one fixed factor.

## 26. CSV/TSV/NDJSON: record-by-record streaming

Line-oriented formats favor streaming, yet still require controls for:

- Max bytes per record/line.
- Max fields/columns per record.
- Max total records.
- Max field length.
- Parser state when quoted CSV fields span newlines.
- Number of records buffered concurrently.
- Character encoding and invalid UTF-8 handling.
- Batch sizes for downstream writes.
- Partial-write, rollback, and idempotency semantics.

Calling `readlines()` or `list(csv_reader)` materializes the entire dataset. Use bounded batches and backpressure.

**CSV spreadsheet formula injection** is an output-interpretation vulnerability distinct from memory exhaustion; handle both explicitly.

## 27. GraphQL: depth caps fail against alias fan-out

A shallow GraphQL query can still pack many aliases and fragments, huge connection pagination limits, N+1 resolvers, or batched operations.

Controls:

| Budget | What it bounds |
|---|---|
| Query bytes/depth | Parser recursion |
| AST nodes/operations | Parse and validation memory |
| Estimated complexity | Field and alias fan-out |
| Per-connection page size | Result cardinality |
| Resolver concurrency | DB and in-flight memory |
| Response bytes | Serialization output |
| Deadlines/cancellation | Long-lived execution |
| Subscription state | Long-lived allocations |

Calibrate complexity estimators to actual resolver cost, not raw field counts. One scalar field running a DB aggregation can cost far more than an already-cached nested object.

## 28. Protobuf/gRPC: typed messages can still exceed budgets

Memory pressure sources include:

- Large `bytes` and `string` fields.
- Large `repeated` and `map` fields.
- Deep nested messages and unknown fields.
- Message compression (gzip/snappy).
- Long-lived streams.
- Oversized metadata/headers.
- Bounded vs unbounded producer buffers.

Enforce max received/decompressed message bytes, nesting and array caps, in-flight stream message caps, deadlines, concurrency caps, and per-principal quotas.

**Valid Protobuf typing does not guarantee authorized or bounded execution.** Any field can trigger query, CLI, or code-interpretation risk if passed into an interpreter.

## 29. Regex/ReDoS: CPU and memory interact

Catastrophic backtracking burns CPU/time first, while keeping request contexts and buffers alive, growing queues, and consuming RAM via captures and retries.

Budget controls:

1. Cap input length before running regexes.
2. Prefer low-backtracking patterns or linear-time non-backtracking engines where suitable.
3. Enforce real execution timeouts/cancellation.
4. Isolate untrusted user-supplied patterns in constrained workers if supported.
5. Enforce bounded concurrency and queues.
6. Run bounded synthetic worst-case tests.
7. Monitor CPU, memory, and latency together.

**Raising RAM caps never fixes exponential CPU complexity.** Fix the regex/engine and constrain work.

## 30. Template rendering: output expansion and interpreter state

Risks:

- User-controlled template source.
- Recursive includes and loops.
- Massive collections passed in render context.
- Filters allocating repeated string copies.
- HTML escaping expanding output size.
- Renderers buffering full output before streaming.
- Custom helpers invoking DB, filesystem, or network calls.

Controls:

- Allow only trusted templates unless user authoring is genuinely required.
- Use a vetted constrained/sandboxed engine if user templates are supported.
- Cap maximum rendered output bytes.
- Enforce max loop iterations, depth, and runtime if supported, or run inside restricted workers.
- Bound collection sizes in DTOs.
- Remove unneeded file/network functions.
- Enforce runtime memory and CPU quotas.

Context-aware output encoding stops XSS, **not memory exhaustion**.

## 31. SQL query results: `LIMIT` does not guarantee low memory

A `LIMIT 100` query can still join, sort, or hash huge row volumes in the database, return rows containing multi-megabyte blobs, or execute across high concurrency.

Controls:

- Bind scalar parameters; allowlist dynamic identifiers.
- Cap maximum page size and row count.
- Use projections to omit large blob columns where unnecessary.
- Set DB statement and transaction timeouts.
- Configure DB workload memory settings (engine/provider-specific).
- Use streaming cursors / fetch sizes when genuinely supported by the driver.
- Review query plans and indexes.
- Enforce app-level concurrency controls.
- Enforce tenant/resource authorization.

**DB server memory and API process memory are distinct budgets.** Never assume `LIMIT` guarantees bounded DB memory.

## 32. NoSQL: operator injection and memory exhaustion are separate checks

Two risks:

1. Untrusted objects parsed into query operator trees.
2. Valid queries or aggregations returning gigantic result sets.

Review checks:

- Strict DTOs and server-owned operator/field mappings.
- Tenant scope taken from verified principals.
- Limits on pipeline stages and aggregation complexity.
- Bounded `$in` arrays, `sort`, `skip`, and `limit`.
- Cursor batch size and lifecycle management.
- Projections excluding large blobs.
- Cursor streaming instead of `.toArray()` for large results.
- Provider-specific query time and memory settings.
- Client buffer and concurrency budgets.

Even a non-injected `find(filter).toArray()` can trigger OOM on huge result sets.

## 33. ORM eager loading and object graphs

ORMs quietly accumulate memory via:

- Deep eager loading of nested relations.
- Identity maps / unit-of-work tracking.
- Unbounded `all()`, `ToList()`, and `findAll()` calls.
- N+1 query storms.
- Recursive serialization.
- Lazy loading inside HTML/template rendering.
- Long-lived sessions and transactions.
- Reference cycles and internal caches.

Mitigations:

- Project into lean DTOs fetching only required fields.
- Cap pagination, child collection sizes, and relation depth.
- Use streaming queries when supported by the provider.
- Clear/detach identity maps periodically in batch work.
- Keep session/transaction lifetimes short.
- Enforce DB timeouts and pool caps.
- Measure heap, RSS, GC pauses, and query counts.

**ORM parameterization protects SQL values against injection; it does not stop object-graph memory bloat.**

## 34. Caching: preventing stampedes and unbounded cardinality

Cache-driven memory DoS arises from:

- Arbitrary query strings spawning near-infinite cache keys.
- Oversized cached values/entries.
- Missing eviction or overly long TTLs.
- Missing per-tenant cache quotas.
- Canonicalization mismatches generating duplicate entries.
- Cache stampedes on expensive cache misses.
- Unbounded negative caches.
- Cache keys missing tenant/authz scope causing cross-tenant leaks.

Controls: hard cache memory caps, eviction policies, max entry sizes, key cardinality controls, tenant quotas, bounded TTLs, request coalescing, cache telemetry, and authorization-safe cache keys.

**Caching only improves resilience when both object lifetimes and footprint are bounded.**

## 35. Queues/brokers: prefetch and live working set

Even when brokers store payloads externally, worker prefetch and in-flight decoding consume process memory.

Estimation model:

\[
M_{\text{worker live}}\approx
N_{\text{prefetch}}\times M_{\text{decoded message}}
+
N_{\text{active}}\times M_{\text{job working set}}
\]

In practice, also include client buffering, copies, retries, and GC overhead.

A worker prefetching 16 messages (2 MiB decoded each) while executing 4 concurrent jobs (24 MiB working set each) already demands considerable memory before counting baseline and runtime buffers.

Cap prefetch counts, in-flight messages, active jobs, and ack/retry behavior. Do not pull thousands of large messages into client buffers simply because the broker permits it.

## 36. Worker concurrency: sizing from peak job memory

Suppose a worker container has 256 MiB **available for jobs**, and each heavy job peaks at 80 MiB:

\[
C_{\max} \leq \left\lfloor \frac{256}{80}\right\rfloor=3
\]

This is only a rough arithmetic ceiling. Reserve overhead for runtime variance; never assume concurrency 3 is safe before verifying real peak usage.

Design principles:

- Per-job-type concurrency caps.
- Per-tenant quotas.
- Separate prefetch settings from active execution slots.
- Idempotent retry/DLQ workflows.
- Cancellation and orphan cleanup.
- Dedicated isolated pools for heavy file converters.
- Cgroup limits per worker container.
- Autoscaling driven by memory and queue signals.

Workers that OOM and indefinitely retry the same job create a **self-sustaining retry storm**.

## 37. Archive decompression: preventing memory/disk amplification

Archives can hide huge total extracted sizes, huge entry counts, nested archives, traversal paths, or symlinks.

Budgets:

1. Total compressed bytes.
2. Actual **extracted** byte count tracked live during decoding.
3. Per-entry byte limit and total entry count limit.
4. Maximum nested archive depth.
5. Time limits and cancellation.
6. Temp disk capacity and file count quotas.
7. Safe extraction path validation preventing traversal/symlinks.
8. Restricted converter memory.
9. Output validation and scanning policies.
10. Never trust archive header metadata claiming uncompressed size.

Use bounded synthetic archives in testing; never run destructive payloads on production.

## 38. Image, PDF, and office converters: pixel and page budgets

Small compressed image or PDF files can unpack into enormous raw raster buffers.

Model:

\[
M_{\text{pixels}}\approx W\times H\times C
\]

`W` and `H` are pixel dimensions; `C` is bytes per pixel depending on color format. Native libraries allocate intermediate buffers, metadata structures, and copies on top.

Controls:

- Enforce dimension/pixel limits prior to full pixel decoding when supported.
- Cap page and frame counts.
- Cap DPI and render scale.
- Limit concurrently processed pages/frames.
- Enforce time and memory quotas.
- Disable unneeded external resource fetches.
- Run converters sandboxed, non-root, with constrained filesystem and egress.
- Collect native memory telemetry.

**An upload megabyte limit alone is insufficient** if a decoder unpacks gigantic bitmaps.

## 39. WebSockets and long-lived streaming sessions

Risks:

- Fragment reassembly prior to size enforcement.
- Unbounded inbound/outbound session buffers.
- Slow clients pinning queued messages in memory.
- Long-lived subscriptions retaining state.
- Fan-out amplifying copies across many connected clients.
- Missing resource cleanup upon disconnect.
- Skipping per-message authorization after initial handshake.
- Unbounded event queues.

Budgets: decoded message byte limits, per-session outbound byte caps, concurrent session/subscription caps, queued event limits, idle timeouts, slow-consumer drop policies, and memory telemetry.

Passing the initial handshake **does not mean** subsequent messages are authorized or small enough.

## 40. Response serialization: tiny requests can generate huge responses

A tiny `GET /reports?id=123` with an empty body can load thousands of entities and serialize megabytes of JSON.

Controls:

- Per-resource authorization.
- Projections and pagination.
- Maximum response bytes where applicable.
- Bounded streaming JSON/NDJSON serialization.
- Serializer depth and cycle protections.
- Bounded error payloads.
- Audit reverse-proxy response buffering behavior.
- Cancel work when clients disconnect.
- Header size bounds.
- Per-tenant expensive-response quotas.

Request-body caps never protect against **output-side memory exhaustion**. Streaming helps only when earlier code avoids building the entire object graph prior to writing the first chunk.

## 41. LLM/RAG and prompt injection: token budgets differ from memory budgets

LLM systems introduce distinct memory consumers:

- Conversation history and retrieved document chunks.
- Tokenization buffers.
- Model KV caches and batch serving memory.
- Embedding vectors and search metadata.
- Tool request/response JSON payloads.
- Streamed response chunks accumulated in gateways or UIs.
- Concurrent inference sessions, tool loops, and retries.
- Expanding context from repeated agent self-correction loops.

Distinguish each budget:

| Budget | Role |
|---|---|
| Context/token limit | Tokens accepted/emitted per model API |
| Request decoded bytes | Raw text and tool JSON prior to tokenization |
| Per-tool output bytes | Prevents unbounded tool return payloads |
| Max retrieval chunks | Bounds RAG materialization |
| Max tool iterations | Stops runaway tool loops |
| Model-serving memory | GPU/CPU KV cache and batch memory |
| Per-user concurrent runs | Prevents one principal monopolizing workers |
| Egress/authorization policy | Blocks unauthorized model-proposed actions |

**Prompt injection is an instruction/authority-boundary failure** that does not disappear simply by setting token limits. Conversely, even an authorized tool gateway still needs memory and output size caps.

## 42. Vector search and embeddings: scaling with `k` and dimensionality

An embedding vector has fixed dimensions per model, yet buffering too many vectors or associated text metadata consumes substantial RAM.

Rough estimate:

\[
M_{\text{raw vectors}}\approx N\times D\times B
\]

- `N`: vectors materialized.
- `D`: dimensions per vector.
- `B`: bytes per numeric element.

Real usage adds index structures, metadata, pointers, allocator overhead, and copies.

Design controls:

- Cap `topK` per use case.
- Cap returned metadata and document bytes.
- Fetch full documents only for authorized IDs.
- Avoid holding full corpora in request-handling processes.
- Enforce per-tenant retrieval quotas and timeouts.
- Bound chunking output sizes.
- Never allow untrusted retrieved text to elevate tool authority.

## 43. Temp storage, page cache, and `mmap`

Memory pressure also stems from:

- Memory-backed `tmpfs` / `emptyDir` volumes.
- OS page cache generated during I/O.
- Memory-mapped files (`mmap`).
- Native libraries retaining mapped surfaces.
- Upload spool files.
- Temporary raster buffers from image processing.
- Large in-memory log/trace queues.

Data written to `tmpfs` is often **charged against the container's memory cgroup**, not cleanly offloaded from RAM to disk. Exact behavior depends on filesystem, container runtime, and kernel.

Controls:

- Pick appropriate disk-backed storage media.
- Enforce temp byte and inode quotas.
- Enforce lifetimes, cleanup, and file descriptor caps.
- Never mount sensitive host paths.
- Monitor memory cgroup metrics.
- Bound size where data is generated, not solely where it is saved.

## 44. Authorization guards need resource budgets too

Authorization evaluation may:

- Load large ACLs or role sets.
- Traverse resource hierarchies/graphs.
- Call remote policy engines.
- Evaluate thousands of object IDs per batch request.
- Fetch permissions in batches.
- Deserialize policy inputs.
- Cache authorization decisions.

Never allow a caller to send millions of object IDs forcing the authz layer to buffer them all in RAM. Bound:

- IDs/objects per request.
- Policy input byte size.
- Graph traversal depth and edge counts.
- Parallel policy evaluations.
- Cache entry counts and key cardinality.
- Timeouts and cancellations.
- Never return `Permit` on errors or indeterminate results for protected actions.

**Rejections due to exhausted authz budget must fail closed on privileged actions**, never falling back to "allow all to save latency."

## 45. Garbage collection cannot replace admission control

Garbage-collected runtimes reclaim unreachable objects, yet:

- Allocation bursts can breach memory caps before GC keeps pace.
- Objects referenced inside queues or caches stay live.
- Long GC pauses inflate p95/p99 latency.
- Fragmentation and high-water marks exceed live sets.
- Native/off-heap allocations bypass managed GC.
- Process state after an `OutOfMemoryError` is often unreliable.
- Thrashing under low-memory pressure triggers retries and latency amplification.

Optimize **data lifetimes** and **concurrency**, not merely GC tuning flags. Monitor both heap allocation rates and RSS/cgroup peaks.

## 46. Fragmentation, pooling, and buffer ownership

Services pooling buffers to cut allocation churn can suffer from:

- Retaining oversized buffers after workload spikes subside.
- Leaking leased buffers on exceptions or cancellations.
- Reusing a buffer while an old consumer still holds a reference.
- Retaining sensitive user data inside pooled memory across requests.
- Triggering memory peaks as pools expand capacity.
- Pinning off-heap/native memory permanently.

Review questions:

1. Who owns the buffer after each stage?
2. When must buffers be released or returned?
3. Do all error paths guarantee cleanup via `try`/`finally`/`defer`?
4. Is maximum pool capacity capped?
5. Are zeroing or redaction rules required for sensitive payloads?
6. Are pool size, leased, free, and leak metrics collected?
7. Are double-release and use-after-free bugs prevented?

Pooling is a **performance optimization**, never a justification for accepting unbounded input sizes.

## 47. Designing a budgeted streaming pipeline

A well-structured pipeline:

```text
Ingress bytes
  → count wire bytes, reject excess
  → bounded decompress + decoded-byte count
  → incremental parser + depth/node/string cap
  → domain schema validation
  → per-principal authorization
  → bounded processing batches
  → streaming sink with backpressure
  → explicit cleanup/cancellation
```

At every step:

- Track bytes, nodes, or records consumed.
- Avoid converting all untrusted data into an in-memory graph unnecessarily.
- Perform no side effects prior to validation and policy checks.
- Where partial processing is unavoidable, enforce transactional or idempotent semantics.
- Cancel downstream work cleanly when upstream closes.

One streaming layer loses its benefit immediately if **the next layer calls `readAll()`**.

## 48. Backpressure: throttling producers to match consumer speed

**Backpressure** ensures slow consumers make producers pause or slow down instead of filling unbounded intermediate buffers.

Examples:

```text
Fast client upload
    → bounded ingress stream
    → slow validation/DB/object-storage sink
    → backpressure toward client
```

Or:

```text
DB cursor
    → serializer
    → slow HTTP client
    → bounded output buffer and cursor pause/cancel
```

Anti-patterns:

- Event handlers unconditionally calling `chunks.push(chunk)`.
- Fire-and-forget async tasks spawned for every row.
- Producers writing into unbounded channels or queues.
- Ignoring `write()` returning `false` and continuing to push data.
- Producers continuing to serialize after the consumer disconnects.

Backpressure must span **end-to-end across the pipeline**, not exist solely on one isolated stream wrapper.

## 49. Cancellation: stopping upstream work when clients disconnect

A client disconnect does not automatically halt running DB queries, subprocesses, or background workers.

Practices:

- Propagate request deadlines and cancellation tokens into database drivers, HTTP clients, renderers, and tools.
- Abort streaming/parsing immediately and free buffers.
- Terminate or manage child processes cleanly.
- Avoid arbitrarily aborting committed transactions mid-cleanup.
- For asynchronous jobs, manage cancellation explicitly via state, capabilities, and idempotency.
- Guarantee `finally`/`defer` cleanup along error and timeout paths.
- Bound retry policies so cancelled work does not immediately re-run.

**Test cancellation semantics directly**, since many libraries accept timeout/cancel tokens while downstream work keeps executing silently.

## 50. CPU, memory, and throughput interact without replacing one another

Resource dimensions include:

- Memory bytes and live object counts.
- CPU time and regex/evaluation complexity.
- Wall-clock deadlines.
- Open connections, sockets, and file descriptors.
- Temp disk capacity.
- Network bandwidth.
- DB query time and workspace memory.
- Concurrent execution slots.
- Queue depth.
- External tool call budgets.

A ReDoS input stalls workers, causing requests to pile up and **indirectly inflating memory**. Conversely, allocation-heavy JSON parsing causes GC churn that consumes CPU. Never judge system safety from one metric alone.

## 51. Per-user/tenant quotas and fairness

With only a global hard memory cap, one abusive tenant can starve all other tenants.

Enforce:

- Max concurrent heavy operations per tenant.
- Per-action upload and decoded byte limits.
- In-flight job counts and queue quotas.
- Per-tenant expensive search/report quotas.
- Cost-weighted rate limits.
- Partitioned isolation between authenticated principals and anonymous traffic.
- Policy-governed burst allowances.
- Fairness and priority across tenants.
- Approval workflows for quota increases or revocation.
- Audit and metric labels that avoid raw high-cardinality user IDs.

Never trust a raw `tenantId` inside the request body for quota accounting; derive tenant identity from the verified principal.

## 52. Admission control before heavy allocations

**Admission control** decides whether to start resource-intensive work based on remaining budget capacity.

Illustrative flow:

```text
Estimate operation class:
  lightweight-read
  medium-search
  heavy-export
  document-convert

At admission:
  authenticate and authorize
  validate cheap bounds
  reserve memory/work slot
  if no slot:
    reject/defer with bounded retry guidance
  else:
    parse/process within deeper budget
  finally:
    release reservation
```

Exact future byte counts do not need to be known upfront; combine **workload cost classes + benchmarked peak memory from fixtures** alongside runtime hard caps.

Place admission **before** loading entire documents or query results. Reserving slots after expensive parsing finishes happens too late.

## 53. Bounded semaphores: useful tools, not magic bullets

A semaphore bounds running tasks, yet:

- Waiting for a semaphore inside an unbounded queue still holds request contexts and RAM.
- Leaking permits on exceptions starves all traffic.
- One huge job can still trigger OOM at concurrency = 1.
- Multiple replicas still contend on shared downstream services.
- Priority and fairness still require explicit policy.
- Waiting tasks need strict wait deadlines.
- Do not hold open DB connections while blocked waiting on a semaphore.
- Support queue cancellation when clients disconnect.

Combine controls:

- Bounded pending queue.
- Bounded active slots.
- Per-operation byte and object caps.
- Workload priority classes.
- Timeouts and cleanup.
- Saturation and rejection metrics.

## 54. Load shedding and circuit breakers

Under rising memory pressure, a service can:

- Reject new heavy requests early.
- Throttle concurrency of converter/report workers.
- Temporarily pause optional features.
- Lower search/page size defaults **within documented API contracts**, without silently distorting data semantics.
- Defer non-critical batch workloads.
- Open circuits toward overloaded dependencies to avoid retry storms.
- Return `429` or `503` matching the active constraint and policy.
- Include stable reason codes and `Retry-After` when appropriate.

**Load shedding must never bypass authorization or parser validation.** Never switch to raw queries or unsafe serializers just because they look like a "faster path."

## 55. Fail closed when budgets are exceeded

Anti-pattern:

```python
try:
    return validate_and_process(payload)
except MemoryError:
    return unsafe_fast_path(payload)  # Anti-pattern.
```

Right mindset:

1. Reject oversized or over-complex inputs **before running out of memory**.
2. Reject or defer/queue strictly per API contract.
3. Never trigger protected side effects if validation/policy evaluation did not finish.
4. Clean up temporary files, streams, and DB transactions.
5. Return bounded, generic errors (never echo raw payloads).
6. Never dump giant object graphs or stack payloads into logs.
7. Never retry repeatedly when the input permanently exceeds budget.
8. Audit bounded reason codes.
9. Verify error-handling paths stay within memory budgets too.

**Never design around catching `MemoryError`/OOM as ordinary recoverable exceptions**; once OOM triggers, runtime state may already be corrupt.

## 56. Response codes and contracts on limit violations

Typical mappings by layer:

| Condition | Common response | Notes |
|---|---|---|
| HTTP body too large | `413 Content Too Large` | Enforce at gateway or app; handle connection cleanup cleanly |
| Invalid domain arrays/fields | `400` or `422` | Per API contract |
| Quota exceeded on requests/jobs | `429 Too Many Requests` | Rate/quota policy; optionally include `Retry-After` |
| Temporary resource saturation | `503 Service Unavailable` | Load shedding; distinct from bad client input |
| Upstream timeout | `504 Gateway Timeout` | Downstream side effects might still be running |
| Backend parser/resource failure | Appropriate `5xx` | Never echo raw internal details |

An HTTP status alone does not guarantee **absence of side effects**. Returning 413 after a background job was already enqueued signals an ordering bug: admission checks must precede protected actions.

## 57. Telemetry: measure both early warning signs and impacts

Recommended metrics:

- Container/cgroup current and peak memory.
- Process RSS and managed heap used/committed.
- Native/off-heap buffers where supported by runtime.
- GC pause duration and allocation rate.
- OOM kills and pod restart counts.
- Wire bytes received and decoded bytes per route class.
- Parser rejections labeled by `reasonCode`.
- Queue in-flight counts, prefetch depth, and oldest item age.
- Concurrent heavy operations.
- DB result bytes/rows and query timeouts.
- Response payload size distributions.
- Tool output bytes and token/context utilization.
- Cache memory consumption and eviction counts.
- Temp disk and inode usage.
- Abort, cancellation, and cleanup outcomes.

Use bounded labels like `routeId`, `workloadClass`, and `reasonCode`. Never place raw payloads, API tokens, full URLs, or user IDs in metric labels.

## 58. Distinguishing heap OOM, cgroup OOM, and node pressure

Failure modes differ:

- JVM heap `OutOfMemoryError`.
- Process RSS surge driven by native image/PDF decoders.
- Cgroup `memory.max`/limit breached, causing kernel OOM kill.
- Kubernetes node memory pressure eviction.
- Swap effects (OS/cluster-dependent).
- Process killed by an external watchdog.
- Python workers restarted after memory leaks.
- Shared queue backlogs driving simultaneous resident growth across replicas.

Triage requires knowing **which limit fired, which process died, and which memory category grew**. Healthy heap metrics do not rule out native or cgroup exhaustion.

## 59. Alerts: tie thresholds to headroom and growth rate

Effective alert criteria combine:

- Memory utilization above workload-specific thresholds.
- Memory/allocation growth velocity.
- GC pressure and pause times.
- Concurrent active operations approaching admission caps.
- OOM kills and unexpected restarts.
- Queue lag and high prefetch utilization.
- Spikes in decoded-size rejections.
- Sustained native buffer expansion.
- Oversized response bursts.
- Correlation with recent deployment, config, or parser upgrades.

Do not alert only when memory hits 99% of hard limit; by then **it is often too late**. At the same time, overly low thresholds create noise—derive baselines from real load and test against false positives.

## 60. Testing capacity, boundaries, and memory amplification

A solid test suite covers:

1. Normal valid small inputs continue working.
2. Payloads just below, at, and just above each boundary.
3. Very large yet syntactically valid JSON strings.
4. Deep vs broad JSON/XML document shapes.
5. Compression: moderate and large decoded outputs in bounded fixtures.
6. Multi-part requests with many parts and long headers.
7. Huge DB result sets and gigantic single blob fields.
8. GraphQL alias and resolver cost amplification.
9. Template expansion using bounded loops.
10. Extreme image dimensions and high page counts.
11. Long-lived WebSocket slow consumers.
12. Bursts of concurrent heavy jobs.
13. Client disconnects mid-processing.
14. Retries following timeouts.
15. Policy and validator failure paths.
16. GC and native memory behavior under sustained request loops.

Measure **peak process/container memory, latency, rejection behavior, and side effects**. Keep fixtures synthetic in isolated test environments; never run damaging payloads against production.

## 61. Property-based tests for memory invariants

Instead of testing only fixed payloads, assert system properties:

- Whenever decoded bytes > limit, parsing rejects **before creating any protected side effect**.
- Whenever field/array lengths exceed schema bounds, no DB query executes.
- Whenever nesting depth exceeds budget, parsing stops cleanly with a bounded error.
- Whenever a job is cancelled, active allocations and reservations are released.
- Rejected inputs never retain raw bodies in logs or traces.
- In-flight heavy job count never exceeds configured admission slots.
- Against slow consumers, buffered output never grows unboundedly.
- Any non-`Permit` authorization outcome executes zero protected actions.
- Semantically equivalent encodings accepted by contract cannot bypass size limits.
- Small valid requests continue succeeding immediately after rejections.

Property-based generators like Hypothesis or `fast-check` can produce **bounded** adversarial structures; constrain seeds, timeouts, and example counts so test generation itself does not exhaust local RAM.

## 62. Controlled fuzzing of parser and resource boundaries

Useful mutations inside an isolated harness:

- Shallow yet wide JSON arrays.
- Progressively deeper JSON nesting.
- Duplicate keys and canonicalization edge cases.
- Long Unicode strings and invalid byte sequences.
- Compressed payloads with known decoded sizes.
- XML attribute, element, and DTD rejection triggers.
- YAML aliases and cycles (when supported by library).
- Multipart requests with many parts or truncated boundaries.
- GraphQL alias and fragment combinations.
- Long quoted CSV fields spanning many line breaks.
- Repeated Protobuf message fields.
- Manipulated image dimension and page-count metadata.
- Streaming client disconnects mid-chunk.
- Template loop output growth.
- Downstream outages paired with slow consumers.

Verify oracles covering **rejection categories, peak memory, CPU/time budgets, zero unintended side effects, and resource cleanup**. Never turn fuzz corpora into weaponized payloads targeting out-of-scope environments; keep fixtures synthetic and bounded.

## 63. Integration test: oversized requests must never touch the repository

Example FastAPI/Starlette test pattern using project fixtures:

```python
from unittest.mock import AsyncMock
import pytest

@pytest.mark.asyncio
async def test_oversized_input_rejected_before_db(
    api_client, repo_stub
):
    repo_stub.search = AsyncMock()

    response = await api_client.post(
        "/api/orders/search",
        json={
            "ids": list(range(1_000)),
            "status": "open"
        },
    )

    assert response.status_code in (400, 413, 422)
    repo_stub.search.assert_not_awaited()
```

**There is nothing magical about `1,000`**: this fixture assumes your real schema bounds the array below 1,000 and injects `repo_stub` properly. Integration tests should also verify:

- Valid authentication fixtures so *size limits* are actually exercised rather than rejecting unauthenticated calls.
- No background worker jobs, files, or network requests are emitted on rejection.
- Bounded error responses that do not echo raw payloads.
- Valid inputs just beneath the limit still pass.
- Compressed vs decompressed boundaries at the actual handling layer.
- Timeouts, cancellation, and cleanup behavior.

## 64. Profiling: measure real peaks, not just payload size

Baseline profiling steps:

1. Pin target service version, runtime, CPU, and memory limits.
2. Deploy into an isolated environment with realistic cgroup caps.
3. Warm up caches and JIT/runtime state with realistic traffic.
4. Measure idle/baseline resident memory.
5. Run workload tiers: small, typical, near-limit, and oversized.
6. Ramp concurrency in controlled steps.
7. Record peak heap, process RSS, and cgroup-accounted memory.
8. Inspect native, mapped, and temporary disk allocations where applicable.
9. Monitor GC pauses, latency, errors, and worker queues.
10. Compare current vs patched or parser-upgraded versions.
11. Document assumptions and measurement variance.
12. Set headroom and concurrency limits from observed data.

Never use **post-GC heap** as a proxy for peak resident footprint. Use runtime-appropriate profilers while respecting privacy/security rules, since heap dumps may hold secrets or PII.

## 65. Rollout: tightening limits must protect legitimate users

Lowering max body sizes or memory budgets can:

- Break valid bulk imports or reporting jobs.
- Increase `413`, `422`, `429`, or `503` responses.
- Alter execution order between streaming and validation.
- Trigger extra client retries and queue backlogs.
- Force fallback onto legacy unsafe paths.
- Break partner webhooks whose contracts have not been updated.
- Interrupt active sessions during rolling deployments.

Rollout process:

1. Inventory real-world request and decoded size distributions.
2. Define legitimate business maximums and an exception approval workflow.
3. Write positive/negative tests and stage rollout.
4. Canary with representative traffic alongside synthetic probes.
5. Track rejection reasons, memory peaks, p95/p99 latency, and customer impact.
6. Never resolve alerts by setting `unlimited` or switching to permissive parsers.
7. Update client documentation, error guidance, and support playbooks.
8. Roll back to the **last-known-good safe configuration**, never re-opening a known vulnerability.
9. Track owner, approval, and expiry dates for every exception.

## 66. Incident response for input-related OOM or memory spikes

Short runbook:

1. **Scope:** Identify version, service, pods, tenants, and affected routes/jobs.
2. **Classify event:** Heap OOM, native pressure, cgroup kill, or node eviction?
3. **Preserve evidence:** Collect metrics, traces, deployment markers, and bounded logs; never dump raw secrets.
4. **Inspect inputs:** Check compressed/decoded sizes, parser rejections, and query result volumes.
5. **Inspect behavior:** Check concurrency spikes, queue prefetch, retries, tool outputs, and conversion tasks.
6. **Attribute cause:** Legitimate traffic surge, code regression, malicious input, or downstream slowdown?
7. **Contain:** Lower concurrency, pause heavy actions, rate-limit per policy, or isolate workers with owner approval.
8. **Never fail open:** Never disable authz/validation or fall back to raw queries.
9. **Prevent retry storms:** Pause/redrive queues cleanly with idempotency checks.
10. **Assess side effects:** Audit DB, queue, file, and network effects triggered prior to failure.
11. **Fix root cause:** Enforce parsed-size limits, structural caps, streaming, and bounded query/worker outputs.
12. **Verify:** Run stress and regression tests confirming bounded peak memory and intact normal traffic.
13. **Deploy:** Roll out via canary and confirm effective caps across every replica.
14. **Postmortem:** Examine why early guards, alerts, and capacity models missed the issue.

**Never declare a "DoS attack" solely because OOM happened**; memory leaks or genuine load spikes produce identical symptoms. Attribution requires concrete evidence.

## 67. Case study 1: Small gzip HTTP body unpacks into massive JSON

### Simulated scenario

An API enforced only `Content-Length` on compressed HTTP bodies. After decompression, a JSON body exceeded what handlers expected. The JSON parser built a massive object graph, spiking worker RSS.

### Where did it fail?

```text
Wire body limit passes
  → decompression allocates decoded body
  → JSON parser builds nested objects
  → schema validator rejects too late
```

### Remediation and verification

- Cap compressed wire bytes at ingress.
- Count actual decoded bytes live during decompression.
- Cap parser depth, node count, and string lengths.
- Cap domain array lengths and field counts.
- Reject before emitting DB or queue side effects.
- Test boundaries right below, at, and above each limit using synthetic payloads.
- Measure peak process and cgroup memory, not just HTTP status codes.

### Lesson

**Wire bytes and decoded bytes are separate budgets.** Validating after an entire object graph has already been instantiated happens too late.

## 68. Case study 2: Type-valid JSON triggers object-graph bloat

### Simulated scenario

A search API accepted an unbounded `filters` array. Each element was a small valid object, yet requests packed huge numbers of filters and deep validation cloned data repeatedly.

### Remediation

- Cap maximum `filters` length.
- Cap nesting depth and total AST/object nodes.
- Enable streaming/early schema checks where supported.
- Refactor DTO validation to eliminate unnecessary deep copies.
- Construct query DSL strictly from approved bounded fields.
- Never spread raw client objects into NoSQL queries.
- Benchmark memory and CPU with arrays right near limits.
- Verify invalid filters trigger zero DB calls.
- Refuse blind requests to "raise the limit to infinity" for one customer; evaluate legitimate batching/pagination alternatives.

### Lesson

**Schema type safety does not guarantee bounded data shapes.** Pair structural/count limits with safe query construction.

## 69. Case study 3: Worker XML parser fails to block expansion

### Simulated scenario

An API rejected DTDs in XML uploads yet persisted raw bytes to a queue for a worker using a differently configured XML library. Lacking decoded/node caps, the worker spiked in memory.

### Investigation

- Inventory all XML parser instances and versions across APIs and workers.
- Inspect DTD, external entity, and XInclude settings everywhere.
- Verify whether queues carry raw XML or pre-validated typed records.
- Check what filesystem/network egress permissions the worker holds.
- Review worker prefetch and concurrent job counts.
- Reproduce in a sandbox using dummy XML without contacting real external hosts.

### Remediation

- Standardize hardened XML parser settings across all consumers.
- Enforce decoded byte, node, depth, and processing time limits.
- Use streaming parsers or incremental tree limits.
- Apply least privilege and strict egress restrictions on workers.
- Test zero network/file access and zero job side effects on rejected inputs.
- Never fall back to permissive parsers on errors.

### Lesson

Hardening a parser at ingress **does not protect downstream consumers** if raw untrusted payloads remain unverified at later parse points.

## 70. Case study 4: Syntactically safe SQL returns massive result sets

### Simulated scenario

```python
cursor.execute(
    "SELECT id, body FROM reports WHERE tenant_id=%s",
    (verified_tenant,)
)
rows = cursor.fetchall()
```

Although tenant isolation is parameterized, one large tenant accumulates huge reports and blobs. Calling `fetchall()` and serializing everything to JSON triggers sharp memory spikes.

### Remediation

- Implement pagination or driver-supported cursor streaming.
- Use field projections omitting `body` on list endpoints.
- Enforce result row and byte caps.
- Set DB statement deadlines and review query plans.
- Stream bounded output chunks with backpressure.
- Enforce per-tenant expensive-operation quotas.
- Test against realistic large-tenant fixtures.
- Keep DB roles, RLS, and per-resource authorization intact.

### Lesson

**SQL injection safety and memory safety are separate invariants.** Parameterization never prevents oversized result materialization.

## 71. Case study 5: Shallow GraphQL query causes massive resolver fan-out

### Simulated scenario

A GraphQL API enforced max depth 6 and request rate limits, yet a shallow query packed dozens of aliases repeating an expensive resolver. Resolvers executed concurrently, pinning large DB result objects in heap.

### Remediation

- Enforce operation complexity and alias/field count caps.
- Cap pagination on every GraphQL connection field.
- Enforce resolver concurrency budgets.
- Bound DataLoader batching and per-request caches.
- Enforce query-level response byte caps.
- Bound error extensions without echoing raw payloads.
- Apply per-principal query-cost quotas.
- Test both shallow-wide and deep-narrow AST shapes.

### Lesson

A **depth limit** alone does not bound **query breadth, resolver invocations, or memory consumption**.

## 72. Case study 6: PDF preview blows up native memory

### Simulated scenario

A document converter received uploads within allowed MB limits, yet PDFs packed hundreds of pages at high render DPI. Native rasterizers allocated large buffers outside managed heap while dashboards watched managed heap only.

### Remediation

1. Cap page count, page dimensions, DPI, and render scale.
2. Render only needed pages in small batches.
3. Isolate converters in dedicated processes or containers.
4. Enforce cgroup memory, CPU, time quotas, and non-root execution.
5. Restrict filesystem access and network egress.
6. Release images/frames immediately once written to output.
7. Monitor RSS, cgroup, and native allocations.
8. Test concurrent jobs and client cancellation.
9. Quarantine failed outputs and clean up temp artifacts.

### Lesson

**Healthy managed heap does not rule out native memory OOM**, and small file uploads do not imply small decoded bitmaps.

## 73. Case study 7: Prompt/tool responses exhaust agent memory

### Simulated scenario

An AI assistant read untrusted web content and called tools summarizing documents. One tool returned multi-megabyte responses. The gateway retained full history plus raw tool outputs every turn, driving memory exhaustion across concurrent sessions.

### Remediation

- Cap retrieved chunk counts/bytes and per-tool response bytes.
- Enforce context/token caps at the model API.
- Stream, summarize, or truncate safely per policy without silently altering tool action meaning.
- Separate untrusted retrieved data from high-trust system instructions.
- Enforce principal/action/resource authz and output schemas in the tool executor.
- Cap maximum tool iterations and concurrent agent runs.
- Keep secrets out of tool outputs and logs.
- Clean up on cancellation and bound conversation history retention.
- Verify prompt injection / tentative tool calls trigger zero unauthorized side effects.

### Lesson

**Token budgets, process memory budgets, and authorization boundaries are three independent controls.** A tiny prompt can still induce huge tool responses.

## 74. Case study 8: Aggressive queue prefetch drives OOM and retry storms

### Simulated scenario

Workers prefetched 200 messages while executing 4 concurrent jobs. Messages carried nested JSON parsed eagerly in memory by the client library. Whenever a worker OOM-killed, the broker redelivered jobs, cascading OOM across remaining replicas.

### Remediation

- Lower prefetch to match measured active capacity.
- Cap message bytes and decoded object sizes.
- Cap active worker slots and local waiting queues.
- Align ack, retry, and DLQ behavior with idempotency contracts.
- Isolate heavy job classes onto dedicated worker pools.
- Enforce per-tenant fairness and quotas.
- Apply producer backpressure when queues saturate.
- Preserve job provenance across retries.
- Monitor cgroup memory, prefetch counts, active jobs, and redelivery rates.
- Test bounded load including worker restarts and cleanup.

### Lesson

**Off-process queues still consume RAM inside consumers.** Prefetching + eager decoding + retries compound across layers.

## 75. Worksheet: building a budget for a target service

Complete the table:

| Item | Value / verification method |
|---|---|
| Service/workload | `report-export-worker` |
| Runtime/container limit | Value from running deployment manifest |
| Baseline memory | Measured after warm-up |
| Native/GC reserve | Peak components not captured in baseline |
| Operational headroom | Reserve matched to variance and SLO |
| Available memory for jobs | Limit − non-overlapping reserves |
| Active heavy job peak | Profiled in sandbox |
| Concurrent heavy jobs | Bounded admission slots |
| Prefetch/queued payload bytes | Measured + protocol cap |
| Max decoded input per job | Enforced at decoder |
| Max parser depth/nodes | Enforced before building large graphs |
| Max DB result rows/bytes | Enforced at query and consumer |
| Max output artifact bytes | Streaming output contract |
| Timeout/cancellation | Verified downstream enforcement |
| OOM/reject telemetry | Metrics and bounded reason codes |
| Tenant quota | Derived from verified principal |
| Owner/review date | Owning team, release, and test evidence |

Worked exercise: 512 MiB container, 160 MiB baseline, 96 MiB additional native reserve, and 64 MiB headroom ⇒ 192 MiB remaining for heavy requests. At 30 MiB peak per request, arithmetic gives at most 6 concurrent heavy jobs, **which should be reduced further for runtime overhead and concurrency variance**. Never copy 6 to production without load profiling.

## 76. Quick decision table: where should limits go?

| Symptom | First layer to inspect | Key control |
|---|---|---|
| Oversized client body | Ingress/gateway/app | Wire bytes cap |
| Small body decompressing huge | Decompressor | Decoded bytes, ratio, and timeout |
| JSON array with excessive items | Parser/DTO | Item count, depth, and total nodes |
| XML entity expansion | XML parser | Disable DTD/external entities; node/byte caps |
| YAML alias graph bloat | Loader/consumer | Safe loader, depth, node, and cycle caps |
| Shallow GraphQL alias fan-out | GraphQL validator/resolvers | Complexity and resolver quotas |
| SQL `fetchall` OOM | DB/query/serializer | Pagination, projection, and streaming |
| Huge NoSQL aggregation | Repository/driver/DB | Typed pipelines, cursor/result caps |
| PDF preview native OOM | Converter worker | Pixel, page, DPI, and RSS caps |
| Slow WebSocket clients | Session output buffers | Backpressure and drop policies |
| Unbounded cache growth | Cache layer | Size, entry size, cardinality, and TTL caps |
| Giant JSON from agent tool | Tool gateway | Response bytes, chunks, and iteration limits |
| Repeated worker OOM restarts | Queue + runtime | Prefetch, concurrency, ack, and retry caps |
| Slow regex piling up requests | Validator / regex engine | Safer patterns, input/time/concurrency budgets |
| Healthy heap, cgroup OOM | Runtime/native/filesystem | RSS, cgroup, `tmpfs`, and native telemetry |

Place limits **as early as feasible**, without expecting one single layer to observe every decoded representation.

## 77. Common misconceptions

### "Small `Content-Length` means a request cannot cause OOM"

False. Data can expand during decompression/parsing or trigger heavy downstream fan-out.

### "Valid JSON schema types guarantee memory safety"

False. Type-valid strings, arrays, and object graphs can still exhaust memory.

### "A maximum nesting depth alone is enough"

False. Shallow, ultra-wide JSON/XML documents can still instantiate millions of nodes.

### "Streaming always uses O(1) memory"

False. Middleware, client SDKs, or consumers can buffer streams; true backpressure and ownership control are needed.

### "Kubernetes memory limits are the request memory budget"

False. Cgroup limits are a last resort; OOM kills disrupt concurrent requests and provoke retries.

### "Adding more RAM fixes every input amplification bug"

False. It merely raises the crash threshold; bound growth rates, sizes, and concurrency instead.

### "Free JVM heap means zero memory pressure"

False. Native/off-heap allocations, thread stacks, page cache, and cgroup usage can dominate.

### "Parameterized SQL guarantees memory-efficient queries"

False. Queries can still execute expensive joins/sorts or return giant result sets.

### "Catching HTTP timeouts stops all backend execution"

False. DB queries, subprocesses, workers, and tool operations can keep running.

### "Typed NoSQL JSON eliminates operator injection"

False. Raw nested client objects can slip into query DSLs; schemas must enforce allowed operators and fields.

### "An LLM token cap protects the tool gateway"

False. Tool outputs, RAG retrieval, and concurrent sessions need dedicated memory budgets alongside separate authz policies.

### "IP rate limiting alone is enough"

False. One expensive request can spike memory; NAT/shared IPs and per-tenant fairness also require handling.

### "Receiving 413/429 guarantees zero side effects occurred"

Not necessarily. If background jobs were enqueued prior to validation, side effects already happened.

### "Flat heap growth means zero leaks"

False. Native buffers, memory mappings, and cgroup usage can keep climbing.

### "Any OOM guarantees an attack occurred"

False. Legitimate traffic bursts, regressions, allocator leaks, or misconfiguration produce the same result.

## 78. Implementation checklist: memory budgets for injection and DoS defense

- [ ] Untrusted input sources and parser/interpreter sinks inventoried.
- [ ] Per-service, per-operation, and per-tenant memory budgets defined.
- [ ] Units explicitly stated (bytes, MiB, nodes, items, frames, tokens).
- [ ] Container caps, baselines, and headroom measured on real deployments.
- [ ] Native, off-heap, GC, threads, and `tmpfs` accounted for or reserved.
- [ ] Max concurrent heavy operations strictly enforced.
- [ ] Pending queues and prefetch depths bounded.
- [ ] Wire bytes capped prior to large allocations.
- [ ] Compressed and decoded limits enforced separately.
- [ ] Decoded byte and item counts tracked live during extraction/decompression.
- [ ] JSON/YAML/XML depth, node, string, and alias limits enforced.
- [ ] Duplicate security-critical keys handled by explicit policy.
- [ ] Strict DTO limits on arrays, fields, numeric ranges, and unknown fields.
- [ ] GraphQL depth, complexity, aliases, and resolver concurrency bounded.
- [ ] gRPC/Protobuf message, stream, and metadata limits enforced.
- [ ] Multipart part counts, headers, per-file/total bytes, and temp disk quotas enforced.
- [ ] Regex input size, execution time, and engine complexity bounded.
- [ ] Trusted templates or constrained renderers used with output-byte limits.
- [ ] SQL queries parameterized with allowlisted identifiers.
- [ ] DB row/byte caps, statement timeouts, and least-privilege roles configured.
- [ ] NoSQL DSL typed with bounded aggregations, cursors, and results.
- [ ] ORMs configured not to materialize unbounded collections by default.
- [ ] Response serializers enforce pagination, streaming, and output bounds.
- [ ] Caches enforce memory caps, entry caps, key cardinality limits, and eviction.
- [ ] Worker queues bound message size, prefetch, and concurrent execution.
- [ ] Archive/image/PDF converters enforce separate budgets inside sandboxes.
- [ ] LLM retrieval, context, tool outputs, and call iterations independently budgeted.
- [ ] Policy/authz failures never fail open on protected actions.
- [ ] End-to-end backpressure propagates upstream from sinks.
- [ ] Client disconnects/cancellations free in-flight work.
- [ ] Retries bounded and idempotent to avoid post-OOM storms.
- [ ] Error responses and logs bounded, never echoing raw payloads or secrets.
- [ ] Per-tenant quotas keyed from verified principals.
- [ ] Valid near-limit traffic verified to succeed cleanly.
- [ ] Oversized inputs rejected before DB, queue, or tool side effects.
- [ ] Tests cover large, deep, broad, compressed, and slow-consumer synthetic inputs.
- [ ] Tests measure peak RSS/cgroup usage, GC, latency, and cleanup.
- [ ] Telemetry tracks container memory, OOM kills, rejects, in-flight work, and queue lag.
- [ ] Alert thresholds tied to headroom with owners and runbooks.
- [ ] Configuration changes rolled out via canary, contract review, and safe rollback.
- [ ] Limits never raised blindly nor validation disabled just to turn CI or dashboards green.
- [ ] Telemetry gaps / missing signals documented during investigations.
- [ ] Specialist content QA conducted as a separate workflow step.

## 79. Practical exercise: designing budgets for a search and export API

Hypothetical architecture:

```text
POST /search
  → JSON body parse
  → DTO filter validation
  → NoSQL/SQL repository
  → paginated results

POST /export
  → authorized job
  → bounded queue
  → report worker
  → PDF/image renderer
  → object storage
```

### Requirements

- Worker containers have deployment memory limits.
- Search requests supply filter and ID arrays.
- Exports can render multi-page PDFs.
- Workers consume from a prefetch-enabled queue.
- API invokes an LLM tool to summarize portions of reports on request.
- Tenants may only process their own resources.

### Questions

1. Which memory metrics should be measured when selecting caps?
2. What limits must execute before `JSON.parse` or framework DTO instantiation?
3. Where and in what units should ID arrays and query results be bounded?
4. Is `fetchall`/`toArray` acceptable for large exports?
5. Who governs PDF page counts, DPI, and native memory allocations?
6. How should queue prefetch and active worker concurrency be sized?
7. If a client cancels an export, which side effects need reconciliation?
8. Why doesn't an LLM token budget replace a tool output byte cap?
9. How do you stop tenant B from exhausting tenant A's capacity?
10. What test proves 413/422/429 responses never enqueue unwanted jobs?
11. Which telemetry surfaces memory pressure prior to OOM kills?
12. If lowering limits breaks legitimate partner imports, how should rollout proceed?

### Reference answers

- Establish a **total budget**, reserves, and profiled per-job memory peaks.
- Layer ingress wire caps, decoded caps, structural parser limits, and domain DTO limits.
- Cap repository result rows/bytes while enforcing tenant and resource authorization.
- Stream/batch exports in isolated workers enforcing PDF pixel, page, and render-scale caps.
- Enforce bounded prefetch, cancellation, ack/retry policies, and concurrency slots.
- Enforce response byte, token, and iteration caps plus per-action authz at the tool gateway.
- Add negative tests proving oversized or denied inputs trigger **zero protected side effects**.
- Deploy via canary with memory, OOM, rejection, latency, and queue telemetry, keeping approved exceptions owned.

No single MiB constant works across every service; **how you profile peaks and assign layered enforcement** is the real outcome of this exercise.

## 80. Summary

A **memory budget** constrains resource consumption so untrusted inputs cannot drive parsers, query engines, renderers, tools, or workers past system capacity. It complements injection defenses at the data–syntax boundary without replacing parameterization, output encoding, or authorization.

Six core principles:

1. **Measure the right representation.** Wire bytes, decoded bytes, node counts, object graphs, heap, off-heap, and cgroup memory are distinct quantities.
2. **Limit early and across layers.** Guard body, decoder, parser, DTO, query, output, and tool stages; cgroup OOM is only a last resort.
3. **Budget concurrency.** A single safe request can still OOM when dozens execute concurrently.
4. **Pair streaming with backpressure and cancellation.** Avoid hidden full buffering in middleware or consumers; govern buffer lifetimes and side effects.
5. **Fail closed when safe execution is impossible.** Reject or defer predictably without dropping validation, authz, or security invariants, and prevent retry storms.
6. **Verify using real memory peaks and observable outcomes.** Combine positive/negative tests, synthetic amplification fixtures, telemetry, canaries, incident runbooks, and per-workload reviews.

Recommended workflow:

```text
Threat model and dataflow inventory
  → measure baseline and peak allocations
  → assign per-layer bytes/structure/output limits
  → reserve concurrency slots and headroom
  → enforce streaming/backpressure/cancellation
  → test normal, near-limit, over-limit and outage paths
  → verify no unexpected DB/queue/file/tool effects
  → deploy with telemetry, canary and safe rollback
  → revise budgets as traffic, parser and runtime change
```

The goal is not picking one huge `maxMemory` value just to keep the process running, but **proving each input source and operation consumes only bounded, intentional, observable resources without degrading valid functionality under malformed data or traffic spikes**.

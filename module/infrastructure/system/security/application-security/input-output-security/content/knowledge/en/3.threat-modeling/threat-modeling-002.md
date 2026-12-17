# Input That Breaks Parsers or Overloads Resources

In the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` module, untrusted data must be controlled from the moment it is ingested, parsed, and passed across processing components. A request can be well-formed at the outer layer yet contain structures that cause parsers to interpret it differently, enter abnormal execution paths, or consume excessive CPU, memory, storage, and connections. This class of risks must be included in the threat model because it can compromise data flow integrity, cause Denial of Service (DoS), or enable subsequent security flaws.

This lesson focuses on two related attacker objectives:

- **Breaking or distorting parsing:** input causes components to interpret the same data differently, forces a parser to process invalid structures, or triggers a bug in a parsing library.
- **Exhausting resources:** input causes an operation to incur disproportionately high cost relative to data size, or forces the system to hold too much concurrent work.

Controls must be placed across multiple layers: protocol and size limits, strict and consistent parsers, structural and cost limits, isolation of complex processors, concurrency management, and monitoring for anomalous behavior. Checking a few characters in a controller is insufficient to protect the entire data path.

## 1. Parsers as a Security Boundary

A parser transforms bytes or characters into structures meaningful to a program: an HTTP request into headers/body, JSON into objects, XML into a node tree, multipart into parts, an archive into a file list, an image into pixels, or a document into pages and objects. After parsing, applications usually assume they are working with meaningful structures. Therefore, parser bugs or discrepancies between parsers can directly impact security decisions.

An application typically has multiple parsers chained in sequence:

```mermaid
flowchart LR
    A[Bytes from client] --> B[Proxy or gateway parser]
    B --> C[HTTP server parser]
    C --> D[Framework body parser]
    D --> E[Schema and business validation]
    E --> F[Services and database]
    E --> G[File parser or external library]
```

Layers can differ in versions, configuration, and edge-case handling. If a proxy and an origin server disagree on how to determine request boundaries, a byte stream can be split into different requests at the two places. If two JSON parsers handle duplicate keys differently, one layer may validate the first value while another uses the last value. If one processor ignores trailing data while another continues interpreting it, policies enforced at an earlier layer may not apply to the structure seen downstream.

Consequently, parsers must be treated as part of the trust boundary. The threat model must inventory parsers at the gateway, framework, format libraries, conversion services, and file-processing tools, while specifying where parsing, validation, and rejection of ambiguous data take place.

## 2. Ways Input Can Break or Distort Parsers

### Ambiguous Syntax and Parser Differentials

Two components may accept the same input yet interpret it differently. Discrepancies can arise from precedence rules, duplicate fields, whitespace, character encoding, handling of invalid bytes, delimiters, or trailing data after parsing.

Examples of points requiring control:

- HTTP intermediaries interpreting body length or request framing inconsistently.
- Duplicate header names, malformed headers, or values normalized differently between proxy and server.
- JSON with duplicate keys, oversized numbers, unexpected types, or nesting depth exceeding limits.
- URLs with multiple layers of percent-encoding or components decoded at different layers.
- Multipart payloads with invalid boundaries, part headers, or field names; layers disagreeing on how parts are separated.
- Unicode text containing invalid byte sequences or different normalization forms leading to inconsistent comparisons.

When layers disagree on a request, the system may inspect one object while processing another. For HTTP, use proxies and servers configured to agree on framing rules, reject ambiguous or non-compliant requests, bound headers, and close invalid connections. Never write custom HTTP parsers or infer message boundaries via string concatenation.

### Deeply Nested or Oversized Structures

Parsers may use recursion, allocate objects, hold the entire data tree in memory, or perform multiple transformations. Deeply nested JSON/XML, lists with huge element counts, giant strings, or documents with many objects can cause stack exhaustion, memory exhaustion, or sharp spikes in processing time.

Limits must be enforced both before and during parsing. Body size limits at the gateway do not replace depth, node count, element count, string length, and post-decode total size limits in the parser. For large inputs, prefer streaming parsers and abort early when budgets are exceeded.

### Buggy Parsers or Outdated Libraries

Parsers handling complex formats such as images, PDFs, fonts, archives, video, and office documents may contain bugs in memory management, arithmetic, bounds checking, or nested object handling. Input crafted to trigger a flaw in a vulnerable library can lead to crashes, memory corruption, or code execution inside the processing process.

Mitigate by maintaining supported libraries/parsers, tracking security patches, removing unnecessary formats, using dedicated parsers for allowed formats, and running processing in an isolated environment with least privilege. Never treat valid magic bytes or file extensions as proof that a parser will handle a file safely.

## 3. Input Patterns That Cause Resource Exhaustion

Input-driven DoS does not necessarily require large data volumes. A small input can generate a massive amount of work or trigger an algorithm with high worst-case complexity.

| Risk pattern | Load mechanism | Control examples |
|---|---|---|
| Oversized payload | Consumes bandwidth, memory, parse time, and storage | Byte limits at gateway, server, and parser; total field/element count limits |
| Deeply nested structures | Consumes stack, memory, and tree traversal time | Limits on depth, node count, element count; avoid unbounded recursion |
| High expansion-ratio compression | Small data on the wire expands into huge data upon decompression | Limits on decompressed bytes, compression ratio, entry count, and archive depth |
| Worst-case algorithmic complexity | A single input triggers rapidly growing computation | Avoid ReDoS-prone regexes; bound length; use algorithms with predictable cost |
| High concurrency or concurrent tasks | Holds connections, workers, threads, file descriptors, or memory | Rate limits, concurrency limits, queue bounds, timeouts, and backpressure |
| Multi-object files | Parser must process many pages, frames, layers, fonts, or metadata | Limits on page/frame/object count and processing time |
| Retries or fan-out | One request spawns many tasks or retries on failure | Fan-out limits, retry budgets, idempotency, and dead-letter queues |

### Compression and Archive Bombs

Compressed files can have a small transfer size yet decompress into massive payloads. Archives can also contain many entries, nested structures, or anomalous path names. Checking only the compressed file size is insufficient.

When processing archives:

- Bound the input archive size, total decompressed bytes, individual entry size, and entry count.
- Bound the compression ratio and nested archive depth; abort immediately when any budget is exceeded.
- Stream decompression into an isolated area, avoiding full-content allocation before checks.
- Validate paths after canonicalization and resolution; block absolute paths, `..` components, and symlinks escaping the target directory.
- Set timeouts and CPU/memory limits on the extraction process; clean up temporary data on failure.

### Regular Expressions and Algorithms with Anomalous Cost

Certain regular expressions can exhibit exponential or very high runtime when input fails to match. If an application applies a regex to user-controlled strings without bounding length, a single request can occupy CPU for a long time and starve workers.

Prefer parsers or linear-time algorithms for complex structures. When using regexes, avoid patterns with nested backtracking branches and ambiguous quantifiers, bound input length, configure engine timeouts if supported, and test worst-case inputs. Do not run unbounded regex tasks on the main request-handling thread.

### Concurrency and Work Amplification

A single request can trigger multiple queries, downstream service calls, messages, or spawned processes. If each request has a large fan-out and the server allows too many concurrent requests, the system can exhaust connection pools, threads, memory, or downstream quotas.

Set both global and per-caller limits: concurrent requests, tasks per request, queue depth, outbound connections, child processes, and retry counts. Use backpressure to reject or defer work when overloaded, rather than continuing to accept work and accumulating unbounded queues.

## 4. Building Resource Budgets for Every Boundary

A single limit cannot protect an entire pipeline. Establish resource budgets for each input type and each processing stage.

| Stage | Budgets to define |
|---|---|
| Network ingestion | Request bytes, header bytes, header count, read timeout, connection count, and request rate |
| Protocol/body parsing | Body bytes, parse time, depth, field count, element count, and string length |
| Decoding/decompression | Post-decode bytes, expansion ratio, archive entry count, nesting levels, and time |
| Business processing | Query count, record count, fan-out, CPU time, and operations per request |
| File processing | File size, page/frame/object count, pixel count, duration, CPU, and memory |
| Queue/worker | Queue length, concurrency, message age, retry count, and processing time |
| Output | Response size, export row count, file count, and content generation time |

Budgets must have clear units and measurement methods. Distinguish wire size from decompressed size; I/O wait time from CPU time; request count from actual generated tasks. Choose thresholds based on business needs, measure against normal data, and load test before deployment. Do not pick one universal number for all formats because an image, a JSON payload, and an archive have very different resource profiles.

Enforce limits in layers to fail fast. The gateway bounds raw requests; the framework bounds bodies/parsers; services bound business operations; workers bound CPU/memory and time; storage systems enforce quotas. Each layer needs an appropriate error response and must never silently bypass an upstream layer's limits.

## 5. Designing Safe Parsers and Validation

### Parse Strictly and Consistently

- Use standard, maintained, and explicitly configured parsers; avoid hand-rolling parsers for complex protocols.
- Parse using a single rule set at each boundary; reject malformed syntax, unsupported trailing data, dangerous duplicate fields, and ambiguous representations.
- Align behavior across proxies, gateways, frameworks, and services; verify versions and configurations of intermediaries.
- Do not decode or normalize repeatedly across multiple layers. Clearly designate which layer is responsible for each encoding layer.
- Do not continue processing a partial object if the parser reports an error mid-stream, unless the format and business logic explicitly define safe recovery semantics.

### Post-Parse Schema Validation

Once the parser produces a structure, validate data types, required fields, enums, value domains, lengths, counts, and cross-field relationships. Prefer allowlists for control values such as operation type, sort field name, export format, and processing mode.

Do not let schema validation automatically turn a user-supplied field into privileged configuration. Prevent mass assignment; explicitly map permitted fields into command/domain objects. Check resource authorization independently of schema validation.

### Controlled Decoding and Canonicalization

Decode exactly once per protocol layer and normalize according to domain rules. When comparing paths, URLs, or identifiers, compare the canonical form the application will actually use. Reject data with malformed or ambiguous encoding sequences. Avoid validating a raw string and then passing a multiply-decoded version to another parser.

Canonicalization does not replace validation. After normalizing, still verify that the value belongs to the permitted domain and stays within limits. Do not apply NFKC or case folding indiscriminately if doing so alters identifier semantics.

## 6. Controls by Parser Type

| Parser type | Risks to include in threat model | Defensive controls |
|---|---|---|
| HTTP | Framing mismatch between proxy and origin, ambiguous headers, oversized request/body | Compatible proxy/server, reject malformed requests, bound header/body/time, explicit connection management |
| JSON | Duplicate keys, unusually large numbers, excessive depth and element counts | Maintained parser, duplicate-key policy, depth/size/count limits, schema validation |
| XML | External entities, entity expansion, DTDs, and deep nesting | Disable DTD/external entities if unneeded, bound entities/nodes/depth, use safe and updated parser |
| URL/form | Repeated decoding, duplicate parameters, malformed encoding, large parameter counts | Consistent decode rules, parameter count limits, explicit handling of duplicate parameters |
| Multipart | Excessive part count, oversized parts, abnormal part headers, rapid temp file growth | Limits on total body, part count, part size, part headers, temp storage, and upload timeout |
| Archive | Decompression bombs, excessive entries, path traversal, nested archives | Limits on decompressed bytes, entries/depth/ratio, path validation, and sandboxing |
| Image/video | High pixel/frame/object counts, complex metadata, codec library flaws | Limits on dimensions/pixels/frames/duration, updated parsers, sandboxed processing |
| PDF/document | High page/object/font counts, complex structures, parser vulnerabilities | Limits on pages/objects, updated parsers, sandboxed conversion with timeouts |

For XML, if the application does not require DTDs or external entities, disable them in the parser. If required for business needs, restrict reference origins, forbid out-of-scope network or file access, and bound entity counts and expansion resources. For document formats, support only truly necessary types and update processing libraries on a regular patching schedule.

## 7. Isolation and Processing Time Management

Complex parsers and file conversion jobs should run in dedicated workers or constrained separate processes. Isolation prevents a parser bug or load-inducing input from consuming all resources of the web server.

Measures to combine:

- **Least privilege:** processing workers must not run with administrative privileges; grant read/write access only to required directories; deny secrets or network access if unnecessary.
- **Resource limits:** enforce maximum CPU, memory, file size, file descriptors, process count, and execution time via the deployment platform.
- **Timeouts and cancellation:** abort tasks upon expiration; ensure child jobs are canceled and resources are released.
- **Bounded queues:** configure max depth, concurrency, and wait time; apply backpressure under overload.
- **Temporary storage:** use dedicated directories, quotas, and cleanup; prevent temporary files from lingering indefinitely after errors.
- **Updates and monitoring:** track parser versions, security patches, crashes, and abnormal parse error rates.

Client-side timeouts are insufficient if the server continues processing after the client disconnects. The system should propagate cancellation down to parsers, workers, and dependencies where possible. If a task cannot be safely canceled, constrain its concurrency and isolate resources so it cannot impact other requests.

## 8. Rate Limiting, Quotas, and Backpressure

Rate limiting bounds request frequency; quotas bound total resources a principal may consume; concurrency limits bound simultaneously executing jobs; backpressure prevents queues from growing unchecked. These mechanisms complement one another.

Designs should specify:

- Limits by IP or network source at the gateway, alongside limits by user, API key, tenant, and operation type at the application layer.
- Quotas for upload volume, total decompressed bytes, export counts, processed pages, and compute time.
- Limits on concurrent requests, per-tenant tasks, and outbound connections to dependencies.
- Bounded queues with full-queue rejection policies, retries with backoff, and dead-letter queues for repeatedly failing jobs.
- Prioritization for critical workloads and fairness across tenants so one customer cannot monopolize all workers.
- Actionable error responses, such as 413 for oversized payloads, 429 for quota/rate breaches, and 503 when a service is temporarily overloaded; use `Retry-After` where appropriate.

IP-only rate limits can be insufficient for applications behind NAT or multiple tenants sharing an address. Conversely, user-only limits can be abused across multiple accounts. Choose multi-dimensional limits tailored to the identity model and per-operation cost.

## 9. Example: Archive Upload for Document Processing

Suppose a user uploads an archive containing documents for the application to extract and index. A safe flow can be designed as follows:

1. **Gateway:** authenticate the request, enforce rate limits, upload timeouts, total bytes, and concurrent connections. Reject requests with invalid framing or headers.
2. **Upload service:** parse multipart using a standard parser; limit part count, per-part size, and total body size. Generate a random server-assigned object key, store the file in an isolated area, and associate it with the authenticated tenant/user.
3. **Job creation:** create only a bounded job per upload; store server-managed metadata and enqueue a minimal message to a bounded queue. Include an event ID and schema version in the message.
4. **Worker:** validate the message, object access permissions, and job state; download the file within limits; run the archive parser inside a sandbox with bounded CPU, memory, time, and temporary storage.
5. **Extraction:** check entry count, total decompressed bytes, per-entry size, archive depth, and resolved paths. Abort immediately upon exceeding any budget or encountering invalid structures.
6. **Document parser:** process only permitted file types, using updated libraries and bounding page/object counts. Do not execute macros or active content. If conversion is needed, use a separate least-privilege process.
7. **Indexing:** bound document count and total extracted content; prevent unbounded fan-out to search or other services.
8. **Cleanup and audit:** delete temporary files, mark failed jobs with non-sensitive error codes, record duration/sizes/resource usage, and retain necessary operational evidence.

If the archive exceeds limits, the worker stops processing and marks the job invalid or over quota. Do not attempt partial extraction and still publish the results as a complete document set. Users receive an appropriate message, while logs omit full file contents or sensitive data.

## 10. Error Handling and Operational Observability

Parser errors and resource limit breaches are operational events that must be measured. Logging only a generic error makes it hard for operations teams to distinguish bad user data, application bugs, failing dependencies, or DoS activity.

Structured logging should record:

- Parser type and library version; format type and processing stage.
- Input size, post-decode/decompression size, field/entry/page counts, and processing duration.
- Type of limit exceeded, CPU time, peak memory, queue wait time, and retry count.
- Caller/tenant via appropriate internal identifiers, request/job ID, and processing outcome.
- Rates of parse failures, timeouts, worker crashes, queue depth, rate-limit rejections, and dependency saturation.

Do not log raw payloads, tokens, cookies, file contents, or full personal data merely for diagnostics. Apply sampling and log access controls to prevent a wave of malicious input from ballooning logs or leaking data. Alert on sudden shifts in size, error rates, parse duration, CPU/memory, or queue depth.

Errors returned to clients must remain stable and never leak stack traces, internal paths, library names, or system details. Distinguish syntax errors, limit breaches, and system errors in internal error codes to aid operational investigation.

## 11. Threat Modeling and Testing

When incorporating parser breakage and resource exhaustion into the threat model, identify:

- **Assets:** availability of APIs, data, worker pools, storage, queues, databases, and dependent services.
- **Entry points:** HTTP requests, webhooks, imports, uploads, message queues, batch jobs, internal APIs, and admin tasks.
- **Parsers and dependencies:** which parsers run, which versions are used, and whether complex formats or nested parsers are invoked.
- **Trust boundaries:** proxy → origin, API → service, queue → worker, upload → file processor, and service → dependency.
- **Abuse cases:** ambiguous input, malformed syntax, excessive depth, oversized payloads, high compression ratios, CPU-heavy regexes, large fan-out, concurrent bursts, or repeated retries.
- **Impacts:** crashes, memory/CPU exhaustion, queue backlogs, connection pool exhaustion, full storage, misprocessed data, or bypassed controls at another layer.
- **Mitigations:** consistent parsers, schemas, multi-layer bounds, timeouts, quotas, backpressure, sandboxing, patch management, and monitoring.

Testing should cover:

1. Malformed, truncated, duplicate-field, invalid-encoding, and trailing-data inputs.
2. Structures near and above thresholds for depth, element count, string length, and part count.
3. Large files, high page/frame/object counts, high entry-count archives, and high expansion-ratio inputs in a controlled test environment.
4. Long-running requests, high concurrency, full queues, slow dependencies, worker timeouts, and repeated retries.
5. Cancellation, temporary file cleanup, connection release, and worker recovery after parser errors.
6. Consistency across proxy, framework, and service using protocol test suites; confirming all layers reject the same ambiguous input.
7. Verifying that alerts fire and logs contain no raw secrets or sensitive payloads.

Fuzz testing can help uncover unexpected parser edge cases, but must run in an isolated environment with an input corpus, CPU/memory/time limits, and crash collection. Never fuzz production systems directly. When updating a parser or configuration, rerun regression tests covering previously discovered edge cases.

## 12. Design Checklist

- [ ] All entry points and parsers along the data path are inventoried.
- [ ] Proxy, HTTP server, and framework layers agree on parsing semantics and reject ambiguous inputs.
- [ ] Parsers are actively maintained with a process for tracking CVEs and applying patches.
- [ ] Limits are enforced on requests/headers/bodies, depth, field count, element count, and string length.
- [ ] Limits are enforced on post-decode/decompressed data, entry/page/frame/object counts, and processing time.
- [ ] Regexes and input-processing algorithms have predictable cost or appropriate timeouts/bounds.
- [ ] Workers, file parsers, and conversion processes run with least privilege, CPU/memory/time quotas, and appropriate sandboxes.
- [ ] Queues, concurrency, fan-out, retries, storage, and dependency pools are bounded; backpressure is implemented.
- [ ] Rate limits/quotas are enforced by source, user, tenant, and operation type.
- [ ] Cancellation, cleanup, idempotency, and consistent error handling are in place.
- [ ] Logs and metrics capture sufficient detail for investigation without storing unnecessary raw payloads or secrets.
- [ ] Parser differentials, malformed inputs, edge cases, concurrent load, and recovery have been tested.

Input that breaks parsers or overloads resources is a cross-cutting risk across application layers. Effective protection requires combining strict parsers, explicit schemas, measurable resource budgets, concurrency limits, isolation, and operational observability. Every boundary must reject ambiguous or over-budget data before it can consume uncontrolled resources or alter how downstream components interpret the data.

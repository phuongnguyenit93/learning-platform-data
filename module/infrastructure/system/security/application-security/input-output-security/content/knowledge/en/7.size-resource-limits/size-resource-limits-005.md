# Preventing Parser Bombs and CPU-Exhausting Inputs

This lesson falls within the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` scope, in the **Size and Resource Limits** chapter. This scope designs controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. These controls prevent injection and XSS, handle dangerous files safely, and limit data leakage via logs, APIs, and shells.

A parser bomb is an input crafted to force a parser or downstream step to consume resources far exceeding the actual size or value of the data. A small request can generate an extremely deep data tree, a massive number of nodes, a huge volume of decompressed data, or a computation whose runtime grows rapidly with input size. When CPU, memory, threads, or queues are saturated, the application slows down, exhausts resources, or stops serving legitimate requests. This is a form of application-layer denial of service.

The defensive goal is to **enforce limits before and during parsing, and continue bounding every operation on the parsed structure**. Checking file size or validating schemas only after the parser finishes is usually too late: the parser may have already consumed most of the CPU and memory. Limits must apply per request and system-wide, from the gateway to parsers, workers, and final sinks.

## 1. Why Inputs Can Amplify Processing Cost

Byte size does not fully reflect processing cost. Certain compressed formats or nested structures can represent vast amounts of work within a small input. Cost also depends on parser algorithms, number of instantiated objects, recursion depth, backtracking steps, decompression passes, and downstream operations on the data.

For example, a JSON payload can contain many nested object or array layers. A parser might allocate thousands of objects, while a recursive validator or serializer can overflow the stack when traversing too deep a tree. A compressed archive can hold countless entries or expand to data far larger than its original size. A regular expression with backtracking constructs can see match time explode when the input string grows slightly longer. These scenarios can exhaust resources even when requests remain small under standard byte limits.

Common amplification sources:

- **Structural depth:** deeply nested JSON, XML, YAML, multipart, or object graphs.
- **Element count:** large arrays, objects with excessive properties, millions of tiny tokens, or multipart bodies with too many parts.
- **Field length:** overly long strings, key names, numeric literals, or headers forcing parsers and validators to process large volumes of data.
- **Decompression:** gzip, ZIP, document formats, or images whose decompressed data is vastly larger than received bytes.
- **Recursion and references:** parsers evaluating entities, references, nested archives, or structures that trigger repeated expansion.
- **High-complexity algorithms:** regex backtracking, recursive schema/validators, or matching/sorting algorithms unsuited for large data.
- **Fan-out:** a single input spawning numerous queries, tasks, processes, or downstream service calls.

A safe parser must do more than reject invalid syntax. It needs configurable limits and predictable behavior when inputs hit those limits.

## 2. Distinguishing Input Limits, Parser Limits, and Validation

Three control layers serve distinct roles:

| Layer | Question | Example Limits | Timing |
|---|---|---|---|
| Ingestion limits | Should we accept more of this data? | Request bytes, headers, timeout, receive rate | Before and while reading the request |
| Parser limits | How much structure and resource may the parser allocate? | Depth, token count, part count, decompressed size, parse duration | During parsing or decompression |
| Business validation | Is the parsed structure valid for the feature? | Max items, required fields, value ranges, cross-field rules | After bounded parsing |

Validation does not replace parser limits. For instance, checking `items.length <= 100` after `JSON.parse()` does not protect the parser from a massive JSON body or an overly deep nested structure. Similarly, a recursive schema validator can itself become a CPU exhaustion vector if depth and node counts are unbounded.

Canonicalization unifies representation before comparison or inspection; it does not limit parsing cost by itself. Sanitization preserves allowed structures in formatted content; it can also consume heavy resources and needs bounded inputs. Output encoding protects data in output contexts, not against parser bombs. Each technique addresses a specific problem and must work together with resource limits.

## 3. Designing Multi-Layer Resource Budgets

There is no single limit value that fits every system. Values must reflect the API contract, largest legitimate payload, server capacity, concurrent request volume, and parser overhead. Define explicit budgets for each request type alongside global caps so multiple individually valid requests cannot aggregate into an outage.

A reference control flow:

```mermaid
flowchart TD
    A[Client / untrusted source] --> B[Gateway: bytes, headers, timeout, rate]
    B --> C[Parser: depth, tokens, parts, expansion]
    C --> D[Validation: schema, element count, value range]
    D --> E[Business logic: CPU, fan-out, deadline]
    E --> F[Database / file / process]
    F --> G[Bounded response and safe logging]
    C -->|Exceeds limit| H[Reject and release resources]
    D -->|Invalid| H
    E -->|Budget exhausted| H
```

Budgets should cover:

- **Bytes:** request size, decompressed body, individual files, and combined size across all parts.
- **Structure:** maximum depth, token/node count, property count, array element count, part count, and key/string lengths.
- **Time:** request receive duration, parsing, decompression, validation, and business processing.
- **Memory:** maximum memory per request, parser, or worker.
- **Concurrency:** active heavy parsing tasks, worker count, queue length, and requests per client or account.
- **Generated work:** queries, service calls, open files, or spawned processes per request.

Enforce both absolute limits and aggregate limits. For instance, a request might allow up to 20 files, yet total size across all files must stay within the request budget. An archive has a per-entry decompressed limit, but also needs a total decompressed size limit and entry count cap. Limiting individual elements alone will not stop senders from packing huge numbers of small elements.

Enforcing limits at the gateway rejects requests early, yet the backend still needs its own limits because internal requests, batch jobs, or alternate entry points can bypass the gateway. Layers must share consistent contracts on units, enforcement timing, and exceedance behavior.

## 4. Limiting JSON Depth and Structure Size

JSON is widely used in APIs and message queues. A JSON body can contain nested objects, arrays, strings, and numbers. Deep nesting can overflow the stack in recursive parsers, validators, mappers, loggers, or serializers. High node counts increase memory and traversal time even at shallow depths.

### Limits to Specify

For every endpoint accepting JSON, consider:

- Maximum body bytes before parsing.
- Maximum object/array depth required by the API contract.
- Maximum total tokens or nodes in a single document.
- Maximum properties per object and total properties.
- Maximum elements per array and total elements.
- Maximum length of strings, key names, and numeric representations.
- Duplicate key limits and duplicate rejection policy.
- Maximum time and memory for parsing, validation, mapping, and serialization.

JSON Schema provides keywords like `maxItems`, `maxProperties`, `maxLength`, and `maximum` to constrain data by schema. However, standard JSON Schema lacks a universal `maxDepth` keyword that guarantees the parser limits depth while reading bytes. Depth and token counts must be enforced at the parser or streaming layer; post-parse schema validation is a secondary layer.

### Enforcing Limits Directly in the Parser

Prefer parsers supporting depth, token count, string length, and processing time limits. With a streaming parser, you can abort immediately when nesting levels or token counts exceed budgets before materializing the full object tree in memory.

The example below illustrates the contract of a bounded parser; function names are illustrative and should be replaced with the chosen library's actual API:

```js
const limits = {
  maxBodyBytes: 1_000_000,
  maxDepth: 32,
  maxTokens: 50_000,
  maxStringBytes: 64_000,
  maxObjectProperties: 200,
  maxArrayItems: 500
};

// The parser must enforce limits while reading the stream.
const value = await boundedJsonParser.parse(requestStream, limits);
```

This is pseudocode showing requirements for a parser, not a built-in JavaScript API. Check library documentation to confirm limits apply during parsing and that exceeding them aborts reading/decoding. Never assume an option named `maxDepth` exists in every library.

### Post-Parse Structural Checks as an Additional Defense Layer

If a JSON object is already parsed, the application can traverse the structure iteratively to enforce depth and node limits before executing business logic. This avoids adding recursion inside the validator itself:

```js
function assertBoundedJsonTree(root, maxDepth = 32, maxNodes = 50_000) {
  const stack = [{ value: root, depth: 0 }];
  let visited = 0;

  while (stack.length > 0) {
    const current = stack.pop();
    visited += 1;

    if (visited > maxNodes || current.depth > maxDepth) {
      throw new Error("JSON structure exceeds limits");
    }

    const value = current.value;
    if (value === null || typeof value !== "object") {
      continue;
    }

    const children = Array.isArray(value)
      ? value
      : Object.values(value);

    for (const child of children) {
      stack.push({ value: child, depth: current.depth + 1 });
    }
  }
}
```

This check runs after the object is built. It helps bound subsequent steps and detect out-of-contract structures, yet **does not replace depth limits inside the parser**: `JSON.parse()` has already finished before this function executes. If untrusted data can exhaust parser resources, enforce byte limits and use a parser capable of early termination or isolate parsing inside a budgeted worker/process.

### Schemas Must Bound Both Width and Depth

Conceptual schema example:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["name", "items"],
  "properties": {
    "name": { "type": "string", "maxLength": 80 },
    "items": {
      "type": "array",
      "maxItems": 100,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "properties": {
          "code": { "type": "string", "maxLength": 40 },
          "quantity": { "type": "integer", "minimum": 1, "maximum": 1000 }
        },
        "required": ["code", "quantity"]
      }
    }
  }
}
```

The schema constrains fields and element counts per business rules. If a schema uses `$ref`, recursive references, or arbitrary nesting, the validator still requires depth, step, and time budgets. Never let senders supply arbitrary schemas or validation expressions unless the system runs them inside an appropriately bounded sandbox.

## 5. Preventing Decompression and Archive Bombs

Compression saves bandwidth but can yield massive expansion upon decompression. Risks occur across HTTP content encodings, gzip, ZIP, Office documents, PDFs, images, and formats embedding compressed content.

Do not check compressed size alone. Limit:

- Compressed input size received.
- Total decompressed bytes and per-entry decompressed bytes.
- Ratio between decompressed and compressed size, used as a supplementary signal.
- Entry count, nested archive levels, and processed file count.
- Directory depth, entry name length, and metadata items to parse.
- CPU time, wall-clock time, and memory for decompression tasks.

Compression ratio alone is insufficient as a sole limit. An archive can have a low ratio yet still produce massive total data; many small entries can add up to substantial volume. Conversely, some legitimate data compresses at high ratios. Combine absolute caps, entry counts, timeouts, and total budgets.

Decompress via stream and stop immediately on reaching thresholds; avoid buffering the full output in RAM before checking. Do not automatically extract nested archives without limits. If business logic requires nested archives, cap nesting depth and enforce an aggregate budget across the entire archive tree.

When extracting files, never use sender-controlled entry names directly as filesystem paths. Normalize and verify the final resolved path stays within the destination directory; handle symlinks, duplicate names, path separators, and race conditions. Disallow overwriting sensitive files or traversing outside the storage directory. Use a dedicated temporary directory with least privileges, then move verified files into primary storage.

## 6. XML, YAML, and Parsers Supporting References or Expansion

Some formats support entities, aliases, references, or nested constructs that can expand into far larger data than the source text. XML can use DTDs and external entities; YAML can use aliases and anchors. Unsafe parser configurations can let a tiny document generate countless data copies, access external resources, or consume heavy CPU/memory.

Defensive measures:

- For XML not needing DTDs, disable DTDs and external entities; disable XInclude if unused. Prevent the parser from accessing local files or networks based on declarations in untrusted documents.
- If business logic requires entities or references, limit count, depth, total expanded size, and processing time; verify the library enforces those bounds.
- For YAML, limit aliases/anchors, depth, node counts, and scalar sizes; consider using a restricted subset of the format if expansion features are unneeded.
- Never configure parsers with broad filesystem or network access when processing user-submitted documents.
- Keep parser libraries updated and run document processing in a least-privilege environment.

Disabling external entities also mitigates internal resource access risks (XXE), but does not replace resource limits. A document making zero network calls can still exhaust CPU or memory through nested structures and internal expansion.

## 7. Preventing ReDoS and High-Complexity Processing Algorithms

Regular Expression Denial of Service (ReDoS) occurs when a regex exhibits excessive backtracking on a crafted string. A seemingly short pattern can make match time explode when the input is slightly longer or nearly matches before failing at the end. If regex runs on the request handling path, concurrent requests can saturate worker CPUs.

Mitigation principles:

- Never accept arbitrary user-provided regex unless strictly required and executed in an isolated environment.
- Prefer dedicated parsers or string operations with predictable complexity for structured formats.
- Avoid nested quantifiers or branches capable of matching the same substring in multiple ways; review regex for backtracking hazards.
- Cap string length before applying regex and use linear-time regex engines where suitable.
- If a backtracking engine must be used, enforce execution timeouts or limits inside a terminable worker. Do not rely on a timer on the same event loop to interrupt synchronous work blocking that loop.

Algorithmic risk extends beyond regex. A validator might walk the same data tree repeatedly; comparisons or sorting can grow expensive as element counts increase; one request can spawn thousands of queries or service calls. Evaluate complexity across the entire pipeline, not just the initial parser.

## 8. Images, PDFs, and Multimedia Formats

Files can contain declared dimensions, metadata, frames, layers, pages, or object streams that induce parsers to allocate massive resources. An image can have huge pixel dimensions despite a small compressed file; animated images can carry thousands of frames; PDFs can contain huge page or object counts; documents can embed numerous files or complex reference graphs.

For images, limit byte size, width, height, total pixels, frame count, decoded buffer size, and processing duration. Inspect header dimensions before allocating large buffers if the library permits. Do not blindly trust declared metadata; parsers must verify consistency while decoding data.

For PDFs and documents, limit page count, object count, embedded files, decompressed stream size, structural depth, and render/conversion duration. Use updated libraries running in workers or sandboxes without access to sensitive data or internal networks. If a feature only needs text extraction, avoid full page rendering or executing macros/scripts.

Isolating multimedia parsers from the main web process prevents crashes or heavy tasks from starving all API workers. Workers must enforce CPU, memory, concurrency, and time bounds; when budgets expire, terminate the task and clean up temporary files.

## 9. Multipart Requests, APIs, and Downstream Work

A multipart request can contain many parts, long part headers, duplicate field names, or multiple files. Limit part count, file count, per-file size, total size, part header length, and read duration. Use streaming parsers so the full body is not held in memory. Validate structure and reject duplicate fields when the API contract expects a single value.

For JSON APIs, limit depth, element counts, and field counts as covered earlier. For query or filter APIs, limit query depth, node counts, branch counts, page sizes, and estimated total cost. If a request triggers multiple downstream services, enforce fan-out limits and an overall deadline; never let each step spawn unbudgeted work.

Key operational measures:

- Use bounded queues and backpressure; reject or defer new work when queues are full.
- Cap heavy-parsing workers and concurrent tasks per tenant/client.
- Enforce rate limits by identity, network address, or appropriate quota; avoid relying solely on IP when users share NAT.
- Attach an end-to-end deadline to requests and propagate remaining time to downstream services.
- Cancel child tasks when a request is aborted or times out, if supported by libraries.
- Run high-risk parsers in separate processes/containers with restricted CPU, memory, and filesystem access.

Rate limits do not replace per-request cost bounds. A single request can still exhaust CPU if the parser lacks a budget; conversely, per-request limits cannot stop moderate concurrent requests from exceeding overall capacity.

## 10. Example Design of a Bounded Pipeline

A pipeline accepting JSON and file attachments can execute these steps:

1. Gateway limits header/body size, receive duration, concurrent requests, and send rates.
2. Server reads the body via stream; a byte counter aborts immediately upon exceedance. Never buffer unboundedly before checking.
3. JSON parser enforces depth, token, string length, and element count limits; multipart parser bounds parts, headers, and total file size.
4. Application validates schema and business rules on the parsed object; tree traversals bound node counts and use iterative loops for potentially deep structures.
5. Files are stored temporarily under server-generated names, analyzed inside resource-limited workers, and moved to primary storage only after passing checks.
6. Business logic bounds queries, fan-out, time, and memory; no input may trigger unbounded work.
7. Responses return only required fields; logs record error codes, sizes, durations, and correlation IDs without logging full bodies or secrets.

Illustrative Node.js stream reader with byte limits:

```js
async function readBodyWithLimit(stream, maxBytes) {
  const chunks = [];
  let totalBytes = 0;

  for await (const chunk of stream) {
    totalBytes += chunk.length;
    if (totalBytes > maxBytes) {
      throw new Error("Request body exceeds byte limit");
    }
    chunks.push(chunk);
  }

  return Buffer.concat(chunks, totalBytes);
}
```

This snippet only illustrates byte-limiting while reading a stream; it still buffers the entire body in RAM up to `maxBytes`. For large files or directly processable streams, pipe data via stream to a parser or bounded temporary storage instead of holding everything in memory. Byte checks do not replace depth, token, parse duration, or post-decompression limits.

## 11. Handling Limit Violations

When a limit is exceeded, the application must halt work early, release resources, and return a consistent result. Do not attempt to keep parsing the remainder once the parser reports an exceedance. Never automatically relax limits or retry the same input, as that repeats the resource cost.

Depending on the API contract, return `413 Payload Too Large` when body size limits are exceeded, `400 Bad Request` for invalid syntax or framing, or `422 Unprocessable Content` when syntactically valid input violates schema/business rules. Return `429 Too Many Requests` when quotas or rate limits apply. Do not include stack traces, internal parser state, or sensitive configuration details in responses.

Logs and metrics should record:

- Request correlation ID, endpoint, and parser type.
- Received byte size and decompressed size where applicable.
- Depth, token/part/node count, or element count at the point of termination, if exposed by the parser.
- Parse/validation duration, CPU, and memory per worker or task.
- Violated limit type and categorized error code.
- Rejection rate, queue depth, and busy worker count.

Never log full request bodies, tokens, passwords, cookies, file contents, or personal data purely for diagnostics. If reproduction samples are needed, store them in a controlled test system with masked sensitive data, strict access controls, and retention limits. Structured logs must also bound field lengths and neutralize control characters to prevent log injection.

## 12. Testing and Reviewing Limits

Limits must be tested just below, right at, and above thresholds. Do not verify response codes alone; measure time, CPU, memory, resource cleanup, and impact on concurrent legitimate requests.

Recommended test matrix:

| Input Type | Test Cases | Expected Result |
|---|---|---|
| JSON | Near-limit and over-limit depth; very wide arrays/objects; long strings; high token count | Parser stops cleanly at limit without stack overflow or unbounded memory growth |
| Schema | Recursive references, many validation errors, extra fields, and duplicate fields | Validator enforces step/time limits; errors returned cleanly |
| Compression/archive | Small compressed input expanding huge; many entries; nested archives; huge entries | Halts by total bytes, entry count, nesting depth, and duration |
| XML/YAML | Heavy entities/aliases/references, deep structures, large documents | External access disabled if unneeded; expansion and depth bounded |
| Regex | Long strings, near-match cases, and boundary inputs | Stable processing time; engine or timeout prevents runaway tasks |
| Image/PDF | Large declared dimensions, many frames/pages/objects, complex metadata | Parser stays within budget and worker terminates if overdue |
| Multipart | Many parts, long headers, large files, large total payload | Streaming parser halts when part/byte/time limits are hit |
| Concurrent load | Many requests each sitting near limits | Queues, concurrency, and quotas protect overall capacity |

Run load testing and fuzzing in a dedicated quota-controlled environment; never run resource-exhausting corpora against production. Save discovered edge cases as regression tests. Re-run tests whenever upgrading parsers, runtimes, or proxies because behavior and resource cost may change.

## 13. Common Mistakes

| Mistake | Why It Is Insufficient | Mitigation |
|---|---|---|
| Limiting only request size | Small inputs can expand into huge structures or data volumes | Limit bytes, depth, tokens, nodes, expansion, and duration |
| Checking depth only after parsing | Parser already built the structure and may exhaust resources | Use parsers/streaming layers enforcing limits during parsing; post-parse checks are supplementary |
| Setting only `maxItems` in schema | Does not bound parser depth, tokens, or validation cost | Combine parser limits with schema and validator budgets |
| Using compression ratio alone | Fails to bound total bytes, entry counts, or nested archives | Combine absolute limits, totals, counts, depth, and time |
| Running heavy parsers in main web workers | One synchronous task can block many requests | Isolate workers/processes and cap CPU, memory, concurrency |
| Setting timeouts without task cancellation | Timers cannot interrupt synchronous work blocking an event loop | Use cancellation-capable APIs or terminable workers/processes |
| Rate limiting solely by IP | A single request can be very expensive; multiple users share IPs | Bound per-request cost and enforce identity/resource quotas |
| Logging full input on error | Causes data leaks and bloats log storage | Log metadata, error codes, sizes, and correlation IDs |

## 14. Design and Review Checklist

- [ ] Byte limits configured for requests, headers, bodies, individual files, and total files.
- [ ] Depth, token/node counts, property counts, item counts, and string lengths limited in suitable parsers.
- [ ] Limits enforced during parsing/streaming before building large full structures.
- [ ] Validators and mappers have dedicated depth, step, and time budgets.
- [ ] Decompression bounds pre/post bytes, auxiliary ratios, entry counts, nesting levels, and time.
- [ ] XML/YAML parsers do not expand entities/aliases or access out-of-contract resources.
- [ ] Regex and processing algorithms have predictable complexity; inputs have length bounds.
- [ ] Image/PDF/file parsers run with least privilege and dedicated CPU/memory budgets.
- [ ] Queues, backpressure, concurrency limits, deadlines, and task cancellation mechanisms exist.
- [ ] Exceedance handling is consistent, fails fast, and frees resources.
- [ ] Logs/metrics support observability without storing unnecessary raw payloads or secrets.
- [ ] Tests cover just below, at, and above thresholds; regression tests run after parser updates.

## Conclusion

Parser bombs and CPU-exhausting inputs exploit the gap between input size and the parsing or processing cost they generate. Defense requires multi-dimensional limits: bytes, depth, node/token counts, decompressed size, duration, memory, concurrency, and downstream work. Enforce limits directly at the parser or streaming layer to stop early; continue bounding schema validation and business logic; isolate high-risk parsers; and monitor and test behavior on limit violations. For JSON, checking depth after `JSON.parse()` is only a secondary layer because the parser has already finished. Safe design ensures no single input can force the application to perform work beyond its defined budget.

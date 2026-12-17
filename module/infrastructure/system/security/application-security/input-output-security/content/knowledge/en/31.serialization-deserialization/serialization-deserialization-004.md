# Limit Parse Depth, Size, and Time

Serialization converts in-memory data into a format suitable for storage or network transmission. Deserialization reads that format and recreates the corresponding objects, arrays, strings, or structures. This is a critical boundary between external data and application memory. A syntactically valid payload can still consume excessive CPU, RAM, stack space, file descriptors, or processing time.

An attacker does not need to send a malformed payload. A deeply nested JSON document, an array with millions of elements, a massive string, a complex XML document, a YAML file with repeated aliases, or a compressed file with an extreme decompression ratio can exhaust the resources of the parser or downstream steps. This category of risk is commonly known as parser resource exhaustion or deserialization denial of service.

Limits must be enforced across multiple layers: byte limits before parsing, expanded-size limits after decompression, depth and node/token limits inside the parser, string and collection length limits, plus time deadlines and concurrency caps. Post-parse schema validation remains necessary, but it cannot replace parser limits because the application may already exhaust resources before reaching validation.

This lesson explains how to design resource budgets for parsing, choose appropriate limits per endpoint and format, handle synchronous/streaming parsers, prevent resource-amplifying payloads, and test boundaries in a controlled manner.

## 1. Why can valid data still be dangerous?

A parser must read bytes, recognize tokens, construct structures, and allocate memory. After parsing, the application typically still needs to validate schemas, convert types, resolve references, compute values, or persist data. A payload may be syntactically valid yet far exceed the resource budget an endpoint was designed to handle.

Examples of input shapes:

| Data shape | Resource-consuming structure | Potential consequence |
|---|---|---|
| Deep JSON | Objects or arrays nested many levels deep | Deep recursion, stack exhaustion, slow parsing |
| Wide JSON | Objects with vast key counts or arrays with many elements | High RAM, CPU, and validation time usage |
| Large string | A single field containing tens of MB of text | Large allocations, repeated copying |
| Large token | Unbounded numbers, keys, or strings | Prolonged parser and validator processing |
| Complex XML | Deep/wide nodes, entities, or DTDs | Increased memory, CPU, or external resource access |
| YAML aliases | Multiple aliases referencing repeated structures | Massive structure expansion or complex graph processing |
| Compressed payload | Decompressed size vastly exceeding wire size | Decompression bomb and disk/memory exhaustion |
| Object graph | References, polymorphic types, or cycles | Unwanted object creation, recursion, or gadget chains |

Do not judge safety merely by whether the parser succeeds. A payload may parse successfully while consuming seconds of CPU, hundreds of MB of RAM, or producing an object graph that downstream steps process exponentially.

The goal is not to set the smallest conceivable limits. The goal is to define the endpoint's real data contract, allocate sufficient budget for legitimate requests, and reject over-budget data early before it impacts the service.

## 2. Four essential budgets

A sound design separates at least four types of limits:

1. **Size budget:** incoming bytes, decompressed bytes, token/string lengths, and object sizes.
2. **Structure budget:** nesting depth, node count, field count, collection element count, and reference count.
3. **Time budget:** body read time, parse time, validation time, and total request deadline.
4. **Concurrency budget:** number of concurrent parsing requests, worker count, and total memory/CPU allocated to parsers.

Additional format-specific limits may be needed: XML entity count, YAML alias count, archive entry count, multipart part count, repeated field count, numeric literal length, binary field size, or permitted polymorphic variant count.

| Layer | Question to answer | Control examples |
|---|---|---|
| Transport | How many bytes can the client send? | Request body limit, read timeout |
| Decompression | How many bytes does the data expand to? | Expanded size cap, ratio cap |
| Parser | How complex can the structure be? | Max depth, tokens, nodes, aliases |
| Schema | Are business values valid? | Required fields, enums, ranges, array lengths |
| Processing | How long can post-parse steps run? | Deadlines, bounded work, cancellation |
| Runtime | How many requests are parsing simultaneously? | Semaphores, worker pools, queue limits |

A transport size limit does not replace a structure limit. A small payload can nest very deeply. Conversely, a flat JSON payload can contain an extremely wide array. Dimensions must be controlled independently.

## 3. Limiting bytes before parsing

The first step is bounding the request body size before converting the entire content into a string or object. If an application reads the full body into RAM before checking length, the limit is applied too late.

Principles:

- Configure maximum request body sizes at both edge/proxy and application servers.
- Count bytes actually received from the stream; do not trust client-declared `Content-Length` alone.
- Enforce limits even when requests use chunked transfer encoding or streaming.
- Stop reading immediately once the limit is exceeded; abort the stream and release buffers.
- Do not concatenate chunks into an unbounded buffer.
- Bound headers separately from the body; header size is outside the body budget.
- Choose distinct limits for small JSON endpoints, large uploads, and streaming endpoints.

Pseudocode example for bounded stream reading:

~~~javascript
async function readBodyWithLimit(stream, maxBytes, signal) {
  const chunks = [];
  let total = 0;

  for await (const chunk of stream) {
    if (signal?.aborted) {
      throw new Error("request_aborted");
    }

    total += chunk.byteLength;
    if (total > maxBytes) {
      throw new Error("body_too_large");
    }

    chunks.push(chunk);
  }

  return concatenate(chunks, total);
}
~~~

This is pseudocode. In real applications, use the runtime's native stream APIs, cancel the stream when exceeding limits, and ensure stored chunks are freed. If the goal is streaming parsing, you do not need to buffer all chunks in RAM; feed each chunk to a bounded parser.

### Do not trust Content-Length

`Content-Length` is request metadata, not proof that the actual body matches that exact byte count. Requests may omit `Content-Length`, use different framing, or pass through proxies that buffer or transform payloads. The server must enforce limits on actual bytes received and handle framing via the HTTP server/proxy.

If `Content-Length` exceeds the limit, reject early. If it is smaller but the actual stream exceeds the limit, still halt once the byte counter hits the threshold. Never permit unbounded bodies simply because the header is missing or untrusted.

## 4. Bytes, characters, and decompressed size

String length in a programming language does not necessarily equal wire bytes. Unicode characters can occupy multiple bytes in UTF-8; some runtimes count UTF-16 code units, code points, or bytes depending on the API. Clarify which quantity each limit measures.

Distinguish among:

- **Wire bytes:** bytes received over the network.
- **Decompressed bytes:** bytes after decompression.
- **Decoded characters:** characters after charset decoding.
- **Parser tokens/nodes:** structural elements created by the parser.
- **In-memory size:** actual object footprint and runtime overhead.

In-memory size cannot be inferred solely from JSON bytes. A small JSON payload can allocate numerous objects and properties, each carrying runtime overhead. A single string may be copied multiple times across the decoder, parser, validator, and application model.

### Compressed payloads and decompression bombs

If an API accepts gzip, brotli, or other compression formats, cap both compressed size and expanded size. A small network payload can expand into massive data.

Required controls:

- Cap incoming compressed bytes.
- Cap total decompressed bytes.
- Cap the expansion ratio where appropriate for the format and workload.
- Cap decompression duration.
- Cap nested compression layers or nested archives.
- Decompress via streams with counters, never writing unboundedly to RAM or disk.
- Abort immediately if expanded size or deadline thresholds are crossed.

Do not rely solely on file extensions or `Content-Type` to decide whether content is compressed. Determine encoding from supported protocol headers and handle framing errors explicitly.

## 5. Limiting structural depth (maximum depth)

Depth is the number of nested levels in a data structure—for example, objects containing objects, or arrays containing objects that in turn contain arrays. A very small payload can create a chain nested thousands of levels deep.

Excessive depth can cause:

- Stack overflow in recursive parsers.
- High traversal and validation costs.
- Recursion errors when re-serializing or logging objects.
- Difficulties mapping into models or databases.
- Amplified processing costs if each level triggers validation or transformation.

Define clearly how depth is counted. A common convention is that the root container has depth 1, and each nested object/array increments depth by 1. However, parsers differ in their definitions, so tests must match the actual implementation.

Structure example:

~~~json
{
  "profile": {
    "preferences": {
      "display": {
        "theme": "dark"
      }
    }
  }
}
~~~

If the root object is depth 1, `profile` is depth 2, `preferences` is depth 3, and `display` is depth 4. A `maxDepth=4` limit accepts this structure under that convention; other parsers may count the root differently, so verify behavior.

### Enforce limits in the parser, not only post-parse

If the parser finishes constructing the entire object graph before the application traverses it to count depth, the payload may already have overflowed the parser stack or exhausted memory. Prefer parsers with a maximum depth option or streaming parsers that track depth while reading tokens.

If a parser lacks a depth limit:

- Limit bytes before parsing.
- Consider switching to a streaming parser or another parser with explicit limits.
- Run parsing inside a worker/process with stack, memory, and time limits if data risk is high.
- Do not write a custom regex to count brackets before parsing; JSON strings, escapes, and nested grammars make this unreliable.
- Track depth during tokenization/parsing rather than solely on the constructed model.

Never raise depth limits simply to accommodate a malformed payload. Determine the maximum depth actually required by the business schema.

## 6. Limiting width, node counts, and element counts

Depth alone is insufficient. A shallow object can still hold hundreds of thousands of keys; a flat array can still hold millions of items.

Enforce limits on:

- Maximum properties per object.
- Maximum elements per array.
- Total nodes/tokens across the entire document.
- Total keys and total key length.
- Nested collection counts.
- Reference/alias counts if supported by the format.
- Multipart parts or archive entries if the parser handles containers.

For example, an array of 500,000 primitives is shallow yet still consumes RAM, validation CPU, and potentially triggers hundreds of thousands of database operations. An object with many short keys carries far greater memory overhead than its raw text byte count suggests.

Post-parse schema validation should include `maxItems`, `maxProperties`, `maxLength`, and similar constraints. However, if the parser already builds the entire collection before the schema validator runs, also enforce parser-level token/node limits or streaming validation to halt early.

## 7. Limiting token and field lengths

A document may be small overall yet contain a single enormous token—for instance, a long key, a massive string, or a number with millions of digits.

Recommended limits:

- Maximum string length per field.
- Maximum property/key length.
- Maximum numeric token length.
- Maximum binary/base64 field size.
- Maximum total characters and decoded bytes.
- Maximum elements in enums or maps.

Per-field post-parse checks protect business logic, yet the parser still has to scan the token before building the string. For fields that could be very large, use a streaming parser with a token-length limit or keep the total body limit small enough to prevent oversized tokens.

For numbers, do not check only the converted value. A numeric literal with millions of digits can burn parser CPU or get rounded when converted to floating point. Bound literal length, check range, and use decimal/integer representations aligned with the data contract.

## 8. Limiting parse time and overall deadlines

A request under the maximum size can still keep a parser busy for a long time due to complex structures, unusual tokens, or high-complexity algorithms. A time budget is therefore necessary.

Distinguish among:

- **Read timeout:** time limit for the client to transmit the body.
- **Parse deadline:** time limit for the parser to process data.
- **Validation deadline:** time limit for schema and business rule checks.
- **Request deadline:** total elapsed time from receiving the request to completing processing.
- **Queue wait deadline:** time limit spent waiting for a parser worker.

Do not add individual timeouts together into unbounded independent intervals. Steps must share one overall deadline or remaining budget. If reading the body consumed nearly the entire request budget, parsing must not start a fresh, longer deadline.

### Synchronous parsers and timeouts

An easily overlooked pitfall: synchronous parsing APIs, such as a blocking full-JSON parse call on an event loop, cannot be interrupted mid-flight by a timer on the same event loop. While parsing occupies the CPU, timeout callbacks cannot execute until parsing finishes.

To enforce time limits on CPU-bound work:

- Use a streaming parser supporting cancellation or bounded work increments where available.
- Run parsing in a worker thread/process that can be terminated.
- Set process/container memory and CPU quotas where appropriate.
- Propagate request deadlines down into workers.
- Bound size and structure prior to handing input to the parser.
- When the deadline expires, terminate the work and discard partial parse results.

Never rely on `Promise.race` with a timer to conclude that a synchronous parse call has stopped. The promise may return a timeout to the caller while the CPU task continues blocking the event loop or worker.

## 9. Streaming parsing and backpressure

Streaming parsers read and process data incrementally rather than holding the entire document in memory. They fit large files or payloads when the format and business logic allow sequential processing.

Benefits:

- Reduced peak memory.
- Ability to enforce size, depth, and token counts while reading.
- Immediate termination upon exceeding a budget.
- Backpressure across network, parser, and downstream consumers.
- Avoids building an entire object graph if the application needs only certain records.

However, streaming does not guarantee safety by itself. A streaming parser can still permit huge tokens, excessive depth, or unbounded record counts. Counters and deadlines must still be configured.

Pipeline model:

~~~text
Request stream
     |
     v
Byte counter + body deadline
     |
     v
Decompression limit (if enabled)
     |
     v
Streaming parser
  - max depth
  - max token length
  - max node count
  - parse deadline
     |
     v
Schema validation per record
     |
     v
Bounded queue / downstream consumer
~~~

Backpressure must be preserved end-to-end. If the parser outpaces the database or downstream queue, do not buffer all records in an unbounded array. Use a bounded queue, pause reading when downstream is busy, and abort the stream if deadlines or quotas are exceeded.

## 10. Schema validation must accompany parser limits

The parser verifies syntax and builds structures. Schema validation verifies that data matches the business shape. The two steps serve different goals.

For example, a schema may require:

- `items` is an array of at most 100 elements.
- `name` is a string of at most 120 characters.
- `quantity` is an integer within a defined range.
- `metadata` contains only a permitted set of keys.
- `tags` has bounded item count and per-tag length.
- Unknown fields or undeclared polymorphic types are disallowed.

Schema validation constrains accepted application structures, but it does not replace parser limits. If the parser already constructed an array of several million elements, the validator will consume even more RAM and CPU rejecting it.

The best approach is enforcing structural constraints inside a streaming parser or decoder where supported, followed by full schema validation on parsed objects. For large payloads, validate record-by-record or chunk-by-chunk instead of waiting for the entire document.

## 11. Format-specific considerations

### JSON

JSON has objects, arrays, strings, numbers, booleans, and null. Limit body bytes, depth, total tokens/nodes, object properties, array items, string/key lengths, and numeric token lengths. Decide how duplicate keys are handled; never let different layers pick different values. Avoid parsers that construct unbounded object graphs before checks occur.

Some default JSON parsers do not offer every limit. Check library documentation; if depth/token caps are missing, consider a streaming parser or isolate parsing inside a resource-bounded worker.

### XML

XML can reference entities and DTDs. For untrusted data, disable DTDs and external entity resolution if not required by business logic. This prevents XXE and certain entity expansion attacks. Also bound document size, depth, node count, attribute count, text node size, and parse time.

If DTD processing is required for compatibility, enforce a strict policy, allowlist resolvers, prohibit arbitrary file/network access, and cap entity expansion. Never enable external entities simply to make the parser accept arbitrary documents.

### YAML

YAML supports anchors and aliases, which can build reference graphs or expand structures. Cap alias counts, expansion size, depth, and node counts; consider disabling aliases if unneeded. Use only safe loaders that do not execute arbitrary object constructors. Never use YAML loaders that instantiate classes from input-supplied tags.

### Binary serialization and object mapping

Binary formats may use length prefixes, nested messages, references, or type metadata. Validate lengths before allocating buffers, cap nesting/repeated fields, and allow only predefined types. Avoid generic object deserialization capable of instantiating arbitrary classes or triggering gadget chains. Use fixed DTOs/schemas and explicit mapping.

### Archives and file containers

Archives are not object serialization formats, yet they are often processed in the same upload pipelines. Cap entry counts, total expanded bytes, per-entry size, path depth, and extraction time. Defend against path traversal, symlink escapes, and nested archive expansion.

## 12. Avoid uncontrolled polymorphic deserialization

Some serializers let payloads specify the type/class to instantiate. If an application trusts input type metadata, clients can request instantiation of out-of-contract classes, leading to unexpected constructors, callbacks, or gadget chains.

Principles:

- Never enable default typing or arbitrary type resolution on untrusted data.
- Use fixed DTOs and schemas.
- Where polymorphism is required, use a discriminator from an exact type allowlist.
- Map discriminators to application-controlled constructors.
- Never resolve class names from arbitrary strings or package names in payloads.
- Validate versions and fields before mapping to business models.
- Enforce depth/size/time limits just as with any other format.

Parser resource limits do not replace type controls. Even a small payload can trigger dangerous behavior if allowed to select an unsafe class.

## 13. Choosing limits per endpoint contract

No single depth, size, or timeout value fits every endpoint. Base limits on the largest legitimate payload, network latency, server capacity, proxy limits, and downstream cost.

Illustrative policy matrix:

| Endpoint type | Body budget | Structure budget | Time budget |
|---|---|---|---|
| Small JSON API | A few hundred KB or lower per contract | Low depth, small array/property counts | Short deadline |
| Bulk import | Larger, with dedicated quota | Streaming, bounded records and fields | Longer, finite deadline |
| Webhook | Tightly bounded per provider | Fixed schema, shallow depth | Short read/parse deadline |
| Config upload | Small/medium size | Bounded aliases/depth/fields | Short parse deadline |
| XML document | Per document type | DTD/entity policy, depth/node caps | Worker deadline |
| File archive | Separate compressed and expanded caps | Entry count/path depth | Extraction deadline |

Concrete thresholds must be measured and documented in the API contract. Examine p95/p99 sizes and processing times of legitimate traffic, then add bounded headroom. Do not set thresholds solely from the largest request observed in a single test run.

### Shared total budget

A single request can share one deadline:

~~~text
Request deadline
  |
  +-- read body
  |
  +-- decompress (if applicable)
  |
  +-- parse
  |
  +-- schema validation
  |
  +-- application processing
  |
  +-- response
~~~

Each stage consumes part of the budget. When the deadline expires, the request must stop, workers must be cancelled, and resources freed. Long-running background tasks should move to jobs with dedicated quotas and lifecycles rather than holding synchronous requests indefinitely.

## 14. Concurrency and aggregate parser resources

An individual request may obey every limit while many concurrent requests still exhaust the system. If each parser is allowed 100 MB and 200 requests parse concurrently, total demand can far exceed available RAM.

Controls required:

- Limit concurrent parse jobs.
- Use fixed-size worker pools.
- Bound queue length and queue wait time.
- Apply per-user/tenant quotas where appropriate.
- Shed new work when the service is overloaded.
- Never spawn an unbounded worker/process per request.
- Measure memory, CPU, and latency per payload class.
- Reserve capacity for normal traffic and health/control traffic.

When the queue is full, return a controlled overload error or ask callers to retry later per contract. Do not queue unboundedly, as that merely shifts resource exhaustion from the parser to the queue.

## 15. Handling parse errors and releasing resources

When a limit is exceeded, the application must terminate processing cleanly:

1. Stop accepting additional bytes or tokens.
2. Abort the stream/decompressor/parser if supported by the API.
3. Close files/streams and release buffers.
4. Terminate the parse worker/process if the deadline expired.
5. Clean up temporary files or intermediate objects.
6. Never pass partially parsed objects into business logic.
7. Record metrics and error events with reason codes.
8. Return an appropriate error response without leaking stack traces or sensitive contents.

Distinguishing error categories helps operations and clients respond accurately:

| Cause | Possible response | Notes |
|---|---|---|
| Body exceeds byte limit | `413 Content Too Large` | Reject before or while reading |
| Invalid syntax | `400 Bad Request` | Do not echo raw payload in response |
| Depth/node/token limit | `400` or validation error per API contract | Can use a specific internal error code |
| Parse deadline expired after receiving full body | `400`/`422` per data contract or `503` if server temporarily overloaded | Use `408` only when the request message was not fully received within wait time; do not confuse with upstream `504` |
| Worker/queue overload | `429` or `503` | Include `Retry-After` if appropriate |
| Decompression exceeds expanded limit | `413` or content error per contract | Stop writing files |

Status codes must align with the protocol and API contract. Never return internal parser details, file paths, or stack traces to clients. Do not automatically retry payloads that exceeded limits without modifying the request.

## 16. Testing limits and boundary behavior

Tests must verify cases just below, exactly at, and above each limit. Testing only small valid payloads does not prove limits are enforced.

| Category | Test case | Expected result |
|---|---|---|
| Body size | `N` bytes, `N+1` bytes | `N` processed; `N+1` rejected |
| Chunked body | Stream exceeding limit without reliable `Content-Length` | Parser halts when byte counter crosses threshold |
| Decompression | Small compressed payload expanding past cap | Decompression halts and cleans up |
| Depth | Max depth and max+1 | Limit enforced during parsing |
| Width | Array/object at limit and over limit | Halts before creating oversized collection |
| Token length | String/key/number at and above limit | Rejects oversized token |
| Node count | `N` and `N+1` nodes | Does not construct over-budget object graph |
| Parse time | Slow-parsing payload in test harness | Deadline actually terminates the work |
| Cancellation | Client disconnects during stream parse | Worker/stream is cancelled |
| Concurrency | Multiple concurrent requests | Worker pool and queue hold limits |
| Format-specific | XML entities, YAML aliases, archive entries | Format-specific policies enforced |
| Schema | Wrong field type or exceeding `maxItems` | Validator rejects before business operation |
| Cleanup | Failure mid-parse or mid-decompression | Temporary files, buffers, and permits are freed |

### Controlled depth testing

Use a test generator to build nested JSON at depth `N` and `N+1`, without running extreme payloads against production. Verify the parser rejects immediately at the depth limit without stack overflows or hung workers.

### Size and decompression testing

Use small fixtures in CI to verify byte counters. For expanded-size limits, use test data with a high compression ratio but controlled overall size. Never generate massive files or run stress tests against production.

### Real-time timeout testing

Measure both wall-clock and CPU time. If parsing runs in a worker, verify that the timeout genuinely terminates or cancels the worker. If only the Promise/caller times out while CPU work keeps running, the test must flag a resource-control failure.

## 17. Observability and operations

Track metrics by endpoint and data type:

- Received body bytes and expanded bytes after decompression.
- Parse duration and validation duration.
- Counts of depth, node, token, and size limit violations.
- Worker utilization, queue depth, and queue wait time.
- CPU/memory usage per parse job or worker pool.
- Timeout/cancellation counts.
- Parse error rates by content type/version.
- Temporary file counts and active storage usage.

Do not use raw user input as metric labels because cardinality can grow without bound. Never log full payloads, secrets, or personal data to debug parsers. Logging request ID, endpoint template, content type, byte count, violated limit type, and parser version is sufficient in most cases.

When changing parsers or upgrading versions, compare latency distributions, memory, parse failures, and limit violations across legitimate traffic. Do not raise limits automatically just because a single client repeatedly sends large payloads; verify the contract and product requirements first.

## 18. Implementation checklist

- [ ] Body byte limits are configured at edge/proxy and application servers.
- [ ] Actual received bytes are counted rather than trusting `Content-Length` alone.
- [ ] Expanded-size caps are enforced when compression is supported.
- [ ] Depth limits are enforced in the parser or streaming tokenizer.
- [ ] Object properties, array items, and total nodes/tokens are bounded.
- [ ] String, key, numeric token, and binary field lengths are bounded.
- [ ] Schema validation includes appropriate `maxLength`, `maxItems`, `maxProperties`, and range constraints.
- [ ] Parsing/validation uses finite deadlines tied to the overall request deadline.
- [ ] Synchronous parsers are not mistakenly assumed interruptible by timers on the same event loop.
- [ ] High-risk CPU-bound work runs in terminable workers/processes with quotas.
- [ ] Streaming parsers enforce backpressure, counters, and cancellation.
- [ ] XML DTDs/external entities are disabled if unneeded; YAML aliases/type constructors are controlled.
- [ ] Arbitrary classes/types are never deserialized from client-sent metadata.
- [ ] Concurrency, queue length, and queue wait time are bounded.
- [ ] Limit errors stop parsing, free buffers/temp files, and never pass partial objects into business logic.
- [ ] `N`/`N+1` tests exist for size, depth, width, tokens, and expanded bytes.
- [ ] Tests verify timeouts genuinely halt CPU work, cancellation, and cleanup.
- [ ] Metrics/logs exclude raw payloads and unnecessary sensitive data.

Limiting parse depth, size, and time is part of the security contract for every endpoint accepting structured data. Cap bytes before parsing, control decompressed sizes, enforce depth/node/token/field limits while the parser runs, and use deadlines plus concurrency caps to protect total resources. Schema validation subsequently checks business meaning; it never replaces the limits needed for a parser to safely reject oversized or overly complex data.

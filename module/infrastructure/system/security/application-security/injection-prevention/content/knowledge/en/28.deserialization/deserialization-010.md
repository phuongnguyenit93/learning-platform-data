# Resource Limits During Deserialization: Stopping Resource Amplification Before, During, and After Deserialization

> **Chapter:** Deserialization  
> **Lesson:** Resource limits during deserialization  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — studying injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax. Covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-specific defenses.

## Learning Objectives

After this lesson, the reader will be able to:

1. Describe **deserialization** as converting a data representation into values, objects, or object graphs in memory; recognize steps consuming resources before business logic runs.
2. Distinguish **serialized bytes**, **decompressed bytes**, **decoded text**, **parser tokens**, **nesting depth**, **node/reference counts**, **collection element counts**, **object allocations**, and **downstream resources**.
3. Explain why a small input can lead to **CPU/memory exhaustion**, stack overflow, blocking I/O, alias/entity expansion, or excessive object allocation even without executing malicious code.
4. Design **multi-phase** limiters: upload size, capped decompression, parse-time parser limits, schema/type/shape bounds, quotas, and process isolation.
5. Understand boundaries of specific APIs: Python `json`/`pickle`, Java Jackson and `ObjectInputFilter`, .NET `System.Text.Json`, Node.js `JSON.parse`, YAML aliases, XML entities, and binary formats.
6. Write defensive code examples and **small bounded tests**, without building actual deserialization bombs.
7. Ensure appropriate timeouts/cancellation, multi-tenant fairness, retries, logs, and monitoring.
8. Distinguish **resource-limit DoS** from **unsafe deserialization leading to code execution**, as well as injection at downstream sinks.

## 1. What Is Deserialization and Why Does It Consume Resources?

**Serialization** converts in-memory data into a storable or transmittable representation: JSON, XML, YAML, Protocol Buffers, MessagePack, Java serialized object streams, .NET-specific binary formats, etc.

**Deserialization** performs the reverse:

```text
Bytes on network/disk/queue
          |
          v
      Decode/parse
          |
          v
   Values, collections, objects
          |
          v
   Business logic / DB / renderer
```

A parser can allocate strings, arrays, dictionaries, objects, buffers, or reference structures before the application ever sees the final data. A "small-looking" file does not guarantee low memory cost: **source representation and target representation have different costs**.

JSON example:

```json
{
  "records": [
    {"id": 1, "name": "A"},
    {"id": 2, "name": "B"}
  ]
}
```

The parser does not just hold raw bytes; it may allocate a map for the root object, an array, two child objects, strings, and numbers. With large, deeply nested, or element-heavy inputs, allocation counts climb rapidly.

**Resource limits during deserialization** mean ensuring no low-trust source can force parsers and pipelines to consume **CPU, RAM, stack, I/O, time, or concurrency** beyond the service's permitted budget.

## 2. Why Is This a Security Issue?

A request need not carry code or SQL injection to cause **denial of service (DoS)** if parsing consumes excessive resources.

Potential consequences include:

- API workers hanging/slowing down due to CPU-bound parsing.
- RAM and garbage collection spikes, followed by OOM kills.
- Stack exhaustion or recursion errors from deeply nested structures.
- Large collection/object graph allocations stalling the allocator.
- Decompressing far beyond sustainable capacity.
- Unintended external resource or schema/DTD reads.
- Spawning too many downstream tasks when mapping objects into work.
- Queue backlogs, cascading retries, and cross-tenant impact.
- High cloud/resource costs from small inputs repeated many times.

Adequate limits must prevent both **single-message explosion** and **aggregate exhaustion** from hundreds of byte-size-valid requests.

**Deserialization DoS** does not require RCE; a parser that cannot execute code **is not immune** to being forced to process resource-expensive structures.

## 3. Distinguishing Unsafe Deserialization from Resource-Exhaustion DoS

| Flaw Category | Mechanism | Core Mitigation |
|---|---|---|
| **Unsafe object deserialization** | Object metadata/hooks/gadgets during restoration can cause side effects/code execution depending on format and runtime | Avoid native object serialization from external sources; type allowlists, isolation |
| **Parser resource exhaustion** | Large byte/token/depth/allocation counts or disproportionate parser work | Pre-parse and in-parse budgets, format limits |
| **Decompression bomb** | Small compressed content expands into huge byte volumes | Cap compressed and decompressed bytes, quotas |
| **XML entity expansion** | DTD entity references expand text | Reject DTDs when unneeded; entity/expansion limits |
| **YAML alias amplification** | Alias/graph references create complex structures or loops | Alias/depth/node limits, safe schemas, finite traversal |
| **Business amplification** | One valid array triggers excessive DB writes/notifications | Per-request item/work limits and authorization |
| **Secondary injection** | Deserialized data concatenated into SQL/templates/commands/HTML | Bind/escape per new sink; separate from parser limits |

An application may use JSON typed DTOs with zero object gadgets yet still lose availability parsing an array of hundreds of thousands of elements. Conversely, tiny inputs into an **unsafe native deserializer** pose distinct risks that memory limits cannot solve.

This lesson therefore focuses on **resource budgets**, while warning never to treat budgets as a "safety certificate" for formats capable of triggering code.

## 4. Threat Model: Boundary from Data to Workload

```text
HTTP / queue / upload / cache / DB / object storage
                      |
                      v
          Byte/frame size enforcement
                      |
                      v
        Decompression / transcoding
                      |
                      v
         Format parser / token reader
                      |
             +--------+--------+
             |                 |
             v                 v
      Collection/object   External resolution,
      graph allocation    hooks/custom converters
             |                 |
             +--------+--------+
                      |
                      v
             Schema validation
                      |
                      v
         Business work / DB / render
                      |
                      v
            Response / job outcome
```

Each step can consume resources **before the next step can reject**. A max-length check on a DTO after deserialization helps business rules, yet arrives too late if the parser already allocated millions of nodes.

Low-trust sources include:

- HTTP bodies, multipart uploads.
- WebSocket/message bus frames.
- Third-party webhooks.
- JSON/XML/YAML config imports.
- Serialized cache entries or session tokens.
- Database records previously entered by users.
- Redis/queue payloads replayed multiple times.
- Compressed files holding serialized data.
- AI-tool-generated content or external API responses.

**"From our own server" does not mean trusted** if the data originated from a user or partner system.

## 5. There Are at Least Four Distinct Sizes

A system accepting a compressed JSON body may pass through:

```text
HTTP compressed body             20 KiB
              |
              v
Decompressed bytes              600 KiB
              |
              v
Decoded code points / tokens     many thousands
              |
              v
In-memory objects/strings        many MiB
              |
              v
Downstream rows/reports          potentially larger
```

Numbers are illustrative, not fixed amplification ratios.

Separate these limits:

1. **Input bytes:** data read from transport.
2. **Decompressed bytes:** bytes after gzip/ZIP/deflate or multi-layer compression.
3. **Parsed structure:** nodes, depth, strings, arrays, maps, references, object count.
4. **Business expansion:** DB rows, files, emails, events, rendered pages, or outbound requests.

Limiting only Layer 1 does not control Layers 2–4. **Limits must be checked before the corresponding resource is over-consumed.**

## 6. Multi-Dimensional Budget Table

| Budget | What to Measure | Where to Enforce |
|---|---|---|
| Request/message bytes | Actual bytes read | Proxy, body reader, queue consumer |
| Compressed size | Compressed stream size | Network/attachment reader |
| Decompressed size | Actual bytes emitted | Streaming decompressor |
| Expansion ratio | Decompression ratio if needed | Decompression policy plus absolute ceiling |
| Nesting depth | Array/map/object depth | Parser or event/token reader |
| Total nodes/tokens | Total nodes/events/object count | Streaming parser / quota-aware decoder |
| String length | Bytes/chars per string | Parser/string reader, plus schema |
| Number digits | Numeric literal digits | Number parser/token constraints |
| Array length | Items per collection | Parser/container builder |
| Map entries | Key/value entries | Parser/schema builder |
| Alias/reference count | Aliases/refs/cycles | YAML/object graph/filter |
| Memory | RAM/heap/allocations | Worker/process/container |
| CPU/elapsed time | Parse and conversion duration | Deadline with execution-termination mechanism |
| Concurrency | Concurrent parsing jobs | Queue/worker pool/rate limiting |
| Downstream operations | Rows, files, emails, RPCs | Business service transactions/quotas |

Budget values depend on valid data and product SLAs. **Never copy illustrative numbers into production** without observing legitimate sizes and load tolerance.

## 7. Example of a Tiered Budget

Suppose an endpoint accepts only small metadata for an order. An **illustrative** policy:

```text
compressed_request_bytes     <= 128 KiB
uncompressed_payload_bytes   <= 512 KiB
json_nesting_depth           <= 24
max_string_length            <= 4,096 characters
max_array_items              <= 100 per business collection
max_total_nodes              <= 5,000
max_object_properties        <= 50 per object
max_operations_generated     <= 100
per-job CPU/wall budget      <= deployment-specific
concurrent_parsers_per_node  <= deployment-specific
```

These values are not universal standards. A product supporting 100 MB document uploads requires a completely different design: chunking, streaming parsers, batch quotas, and isolated workers.

Consider:

- Is `max_string_length` measured in **characters or UTF-8 bytes**?
- How does `max_total_nodes` count alias references?
- Is "100 items" per array or across the whole batch?
- Does the deadline actually stop a CPU-bound parser?
- Does the parser instantiate the whole object before you can count?
- Are concurrent requests and queue retries bounded?

**A written limit table is not proof it is enforced at the proper stage.**

## 8. Before Parsing: Limit Actual Bytes, Not Just `Content-Length`

An HTTP client may omit `Content-Length`, or the body may arrive via streaming/chunked transfer. Proxies/frameworks may also see the body after transformations.

Avoid writing solely:

```text
if Content-Length > MAX:
    reject
else:
    read_all_body()
```

because the header may be absent or fail to reflect the size the application actually processes after decompression.

Right approach:

- Configure request body limits at the edge/framework.
- **Count actual bytes read**, stopping immediately when exceeding quota.
- Never buffer the entire stream in memory before checking.
- Handle read timeouts, slow clients, and transport cancellation.
- Limit multipart files and individual parts if uploads exist.
- If a proxy decompresses, know exactly which stage applies the limit.

**Do not rely on a self-declared header to prove input is within budget.** The parser may receive data only after the reader has actually enforced the byte ceiling.

## 9. Python: Reading Streams with an Actual Byte Ceiling

Example for a synchronous binary stream:

```python
MAX_JSON_BYTES = 256_000

class PayloadTooLarge(ValueError):
    pass

def read_bounded(stream, max_bytes=MAX_JSON_BYTES) -> bytes:
    if max_bytes < 1:
        raise ValueError("Invalid limit")

    data = stream.read(max_bytes + 1)

    if len(data) > max_bytes:
        raise PayloadTooLarge("Input size limit exceeded")

    return data
```

Key points:

- `read(max_bytes + 1)` requests at most **one byte past the ceiling** to detect oversized input.
- `stream` must be a binary stream with matching read semantics; some streams return fewer bytes than requested before EOF. On network streams, **loop until EOF/budget**, never treating a short read as completion.
- In web frameworks, generally use the framework's body-size limiting API and verify the middleware's actual ceiling.
- This function does not bound **read time**; transport-level read deadlines are still needed.
- Never call unbounded `stream.read()` first and inspect `len` afterward.

Where streams can return short reads, production implementations should count bytes across chunks and stop at EOF or upon exceeding quota.

## 10. Chunked Reading Version to Handle Short Reads

A more general function:

```python
class PayloadTooLarge(ValueError):
    pass

def read_bounded_chunks(stream, max_bytes: int) -> bytes:
    if max_bytes <= 0:
        raise ValueError("Limit must be positive")

    chunks = []
    total = 0

    while True:
        remaining_plus_one = max_bytes - total + 1
        chunk = stream.read(min(8192, remaining_plus_one))

        if not chunk:
            break
        if not isinstance(chunk, bytes):
            raise TypeError("Binary stream expected")

        total += len(chunk)
        if total > max_bytes:
            raise PayloadTooLarge("Input exceeds byte budget")

        chunks.append(chunk)

    return b"".join(chunks)
```

Inside the loop, exceeding the limit rejects **without reading the rest** of the input. Each chunk is capped at remaining budget plus one byte.

Notes:

- `read()` may block; enforce timeouts at the transport layer.
- Special streams may signal temporary no-data differently from EOF; use APIs suited to async/nonblocking I/O.
- The chunk list and `join` can temporarily hold up to **twice** the data copy in memory; consider streaming parsers to avoid buffering on large payloads.
- This cap controls **raw bytes** only, not object allocations.

## 11. Decompression Must Have Its Own Output Ceiling

A small compressed request can decompress into huge data. This can happen before JSON/XML parsers ever inspect the input.

Avoid:

```python
# Unsuitable for compressed data from external sources:
decoded = gzip.decompress(compressed)
if len(decoded) > MAX:
    reject()
```

Decompressing everything first can allocate huge amounts of memory **before** checking `len`.

Output-bounded pattern:

```python
import gzip
from io import BytesIO

MAX_COMPRESSED_BYTES = 128_000
MAX_DECOMPRESSED_BYTES = 512_000

def decompress_gzip_bounded(compressed: bytes) -> bytes:
    if len(compressed) > MAX_COMPRESSED_BYTES:
        raise PayloadTooLarge("Compressed input too large")

    with gzip.GzipFile(fileobj=BytesIO(compressed)) as gz:
        decoded = gz.read(MAX_DECOMPRESSED_BYTES + 1)

    if len(decoded) > MAX_DECOMPRESSED_BYTES:
        raise PayloadTooLarge("Decompressed input too large")

    return decoded
```

The function uses `GzipFile.read(max + 1)` to cap **the output requested by the application**; subsequently, pass output into a parser with its own limits.

**Warning:** checksum verification/truncated-data handling may need to read to EOF depending on format/library, and a decompressor may allocate internal buffers larger than the returned size. For strict security boundaries, use tested streaming decompression APIs enforcing output ceilings **while emitting bytes**, timeouts, and process quotas.

## 12. Expansion Ratio Does Not Replace an Absolute Ceiling

A ratio limit can be added:

\[
\text{ratio} = \frac{\text{decompressed bytes}}{\max(1, \text{compressed bytes})}
\]

For example, reject if output is disproportionately large compared to input. Yet relying on ratio alone has two flaws:

1. A **fairly large** compressed input with a low ratio still expands into output exceeding RAM.
2. Legitimate highly compressible input (e.g., repetitive text) may be rejected even when output sits safely below an absolute ceiling.

Therefore in many products:

- **Absolute decompressed bytes cap** is the primary limit.
- **Ratio cap** can serve as an extra layer depending on workload.
- **Compressed bytes cap** bounds network/storage input.
- **CPU/time cap** protects when decompression is CPU-heavy or input is abnormal.
- **Nested archives** must enforce a cumulative budget across the entire tree rather than resetting limits per entry.

Never treat a ratio as mathematical proof that post-parse memory allocations stay low.

## 13. ZIP/TAR: Bound the Whole Archive, Not Just Single Entries

When importing a ZIP containing JSON/XML files:

```text
archive.zip
    |
    +-- part-1.json
    +-- part-2.json
    +-- nested-archive.zip
    +-- ...
```

A policy checking only "each file under 1 MiB" can still allow **thousands of entries**, summing to several GBs extracted.

Limit:

- Total compressed input bytes.
- Entry count.
- **Cumulative** total decompressed bytes.
- Max bytes per entry.
- Total nesting depth of nested archives.
- Decompression and decoding time.
- Entry names/paths: path traversal, absolute paths, symlinks, overwrites.
- File/process/temporary storage counts.
- Inner JSON/XML contents must still enforce parser limits.

**Archive path traversal and decompression DoS are separate issues**. An extractor with an output byte budget still needs path confinement; an extractor blocking `../` still needs a total decompressed budget.

## 14. Nesting Depth

Valid JSON can nest arrays/objects many levels deep:

```json
{"a": {"b": {"c": [1, 2]}}}
```

When depth is huge, the parser or mapping/validation step may:

- Consume call stack via recursive descent.
- Allocate many frames and objects.
- Hit recursion/stack limits.
- Spend excessive time traversing the structure.
- Cause infinite output-rendering recursion if cycles exist in graph formats.

**Depth limits** should ideally be enforced **during parsing**, before the engine constructs the full object graph. A recursive `validate_depth(parsed)` running post-parse may arrive too late.

Know exactly how your parser counts depth across array/object nesting, root levels, and special tokens; do not assume "32" means the exact same thing across Jackson, .NET, XML, and YAML.

## 15. Total Node Count Differs from Depth

Shallow JSON can still hold a massive number of elements:

```json
{"items": [1, 2, 3, 4, 5]}
```

If `items` holds vast elements at nesting depth 2, **depth limits do not bound allocation counts**.

Independent budgets needed:

- Max depth.
- Max nodes/tokens.
- Max array items.
- Max object properties.
- Max string length.
- Max total text bytes.
- Max decoded output bytes.
- Max business records/actions.

In a streaming parser, the application can count tokens/events and reject before inserting into collections. With DOM/tree decoders, the result is constructed **before** post-parse traversal runs; in that case, enforce a tight raw byte cap or a parser with built-in limits.

## 16. Strings and Numbers Can Also Incur Cost

JSON may carry a very long string:

```json
{"description": "content..."}
```

Or a numeric literal with many digits, huge exponents, or expensive-to-parse formatting.

Risks:

- Converting UTF-8 to Unicode strings allocates differently from raw bytes.
- String duplication/copying during framework DTO mapping.
- Unicode normalization or regex running over long strings.
- Parsing big integers/decimals burning CPU and RAM.
- Custom converters performing I/O or heavy computation.
- Logs/debug output inadvertently duplicating content.
- Render loops/SQL operating on out-of-quota long text.

Check:

1. Max string bytes/chars **in the parser where supported**.
2. Max numeric literal length.
3. DTO numeric range/type policies.
4. Max cumulative string bytes.
5. Input encoding and invalid UTF sequences.
6. Downstream field constraints.

**The digit count of a JSON number does not equal its arithmetic magnitude**; exponents can use few bytes yet overflow ranges. Handle both **lexical limits** and **semantic ranges**.

## 17. Object Graphs, References, Aliases, and Cycles

Not all serialization formats describe simple trees. Some support **shared references** or **cycles**.

Conceptual example:

```text
root
  | \
  |  \
  v   v
object A ----> object B
  ^               |
  +---------------+
```

A deserializer may involve:

- Mapping tables for object identifiers/references.
- Large object counts.
- Cycles in the graph.
- Array/collection allocations.
- Hook/converter logic during rehydration.
- Post-parse recursive traversal risking infinite loops without a `visited` set.

**A tree-traversal depth limit does not measure the cost of graphs with cycles.** Bound unique objects, references, edges, and permitted structures.

Plain JSON has no standard identity references, so parsers construct trees. Yet frameworks may support special reference metadata or custom converters; review that layer's policy when used.

## 18. YAML Aliases: Safe Loaders Are Not Automatically Resource Limits

YAML supports anchors and aliases. A simple form:

```yaml
defaults: &defaults
  retries: 2
  enabled: true
service_a: *defaults
service_b: *defaults
```

This is a valid feature. However, aliases can build **complex shared structures**, chains, or cycles depending on parser/representation.

Notes:

- `safe_load` generally reduces arbitrary Python object instantiation risk, yet **does not automatically enforce all alias, depth, node, and time limits**.
- Aliases might not copy subgraphs immediately upon parsing; memory/CPU amplification can happen **later** when the application deep-copies, re-serializes, or flattens.
- Tree traversal without cycle detection can hang infinitely on reference graphs.
- Use loader/streaming APIs with appropriate alias/depth limits, or **a policy forbidding anchors/aliases** if the config contract does not need them.
- Never trust YAML merely because a build pipeline generated it; it may originate from a user-edited record/config.

If the business needs only a small subset of YAML, **restricting the subset** is easier to review than supporting full YAML features.

## 19. XML Entity Expansion and Deserialization Budgets

In XML, DTDs/entities can make output far larger than input via **entity expansion**, even when networking is blocked.

Tiny example to understand semantics, not a load-generating payload:

```xml
<!DOCTYPE data [
  <!ENTITY a "ha">
  <!ENTITY b "&a;&a;">
]>
<data>&b;</data>
```

If the parser allows DTDs and expansion, post-parse text can outgrow the source representation at reference sites. Multi-level or repeated entity variants can generate severe CPU/memory pressure.

Defenses:

- For XML APIs not needing DTDs, **reject DOCTYPE**.
- Disable external general/parameter entities and external DTD loads.
- Set entity expansion limits if DTDs are strictly mandatory.
- Limit overall bytes, depth, nodes, and text lengths.
- Control XInclude, schema imports, and XSLT resource loading at every stage.
- Enforce CPU/memory quotas and test the exact parser version.

**JSON depth limits do not protect XML parsers.** Each format has its own amplification mechanisms.

## 20. JSON Lacks YAML Aliases Yet Still Suffers DoS

Basic JSON defines no references/cycles as standard values. That eliminates one risk class, yet JSON can still cause:

- Huge nesting depth.
- Arrays/objects with massive element counts.
- Huge strings or hordes of tiny strings.
- Expensive numeric conversions.
- UTF decoding errors and pathological Unicode.
- Post-parse business workload amplification.
- Duplicate keys causing semantic divergence across parsers.
- Framework-specific custom polymorphic type handling or converters.
- Parser recursion/stack exhaustion.

**JSON is safer than native object deserialization in not rehydrating arbitrary runtime classes by default, yet is not "DoS-proof."**

When using typed JSON DTOs, check depth and counts during parsing, then validate schemas/authorization. If payloads are legitimately large, choose streaming/event parsers over unconditional tree loads.

## 21. Duplicate Keys and Parser Discrepancies

A JSON object may contain duplicate keys:

```json
{"role": "viewer", "role": "admin"}
```

This is not directly a resource bomb, yet duplicate keys can cause **schema confusion** if gateways, validators, and business services interpret them differently.

Risk example:

1. Gateway/validator reads the **first value**.
2. Application parser reads the **last value**.
3. The system checks one role yet acts on another.

Regarding resource budgets, numerous duplicate keys can still be processed individually by the parser even though the final map retains only one entry.

Defenses:

- Enforce a **reject duplicate keys** policy on message metadata requiring unambiguous interpretation.
- Use parsers with duplicate-reporting options, or streaming token validation.
- Enforce max properties/tokens on the **raw token stream**, not only counting keys in the final object.
- Test gateway + application parsing together for consistency.
- Never assume a post-parse `dict`/map preserves how many times a key appeared.

This illustrates why **limits and schema interpretation** must operate consistently with how parsers process input.

## 22. Python `json.loads`: Cap Bytes First, Then Parse

Python stdlib `json.loads` is a convenient API for building in-memory objects, lacking built-in options for **max depth/total nodes during parsing**.

A wrapper can be built for **small payloads with a tight byte cap**:

```python
import json
import math

MAX_BODY_BYTES = 64_000

class InvalidPayload(ValueError):
    pass

def reject_nonfinite_constant(token):
    raise InvalidPayload("Non-finite number is not allowed")

def bounded_integer(token):
    digits = token.removeprefix("-")
    if len(digits) > 18:
        raise InvalidPayload("Integer literal too long")
    return int(token)

def bounded_float(token):
    if len(token) > 48:
        raise InvalidPayload("Float literal too long")
    value = float(token)
    if not math.isfinite(value):
        raise InvalidPayload("Non-finite number is not allowed")
    return value

def reject_duplicate_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise InvalidPayload("Duplicate JSON key")
        out[key] = value
    return out

def parse_small_json(raw: bytes):
    if type(raw) is not bytes:
        raise InvalidPayload("Expected bytes")
    if not (1 <= len(raw) <= MAX_BODY_BYTES):
        raise InvalidPayload("JSON byte size limit exceeded")

    try:
        text = raw.decode("utf-8")
        return json.loads(
            text,
            parse_int=bounded_integer,
            parse_float=bounded_float,
            parse_constant=reject_nonfinite_constant,
            object_pairs_hook=reject_duplicate_pairs
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError,
            OverflowError) as exc:
        raise InvalidPayload("Invalid JSON") from exc
```

In this example, `parse_int` and `parse_float` enforce lexical limits on numbers; `parse_constant` blocks non-standard values like NaN/Infinity that Python's JSON decoder accepts by default.

**Critical limitation:** `json.loads` **still constructs most or all of the tree before the application can check total nodes/depth**. This wrapper fits when raw bytes are capped small enough to tolerate worst-case parser memory. For large payloads or highly adversarial senders, use a **streaming parser enforcing limits while reading**, rather than post-parse validation alone.

## 23. Python: Post-Parse Depth/Node Checks Are Defense in Depth

For small byte-capped JSON trees, structure can be checked post-parse:

```python
class InvalidPayload(ValueError):
    pass

def validate_tree_budget(root,
                         max_depth=24,
                         max_nodes=2000,
                         max_array_items=100,
                         max_properties=50,
                         max_text_chars=4096):
    stack = [(root, 1)]
    nodes = 0

    while stack:
        node, depth = stack.pop()
        nodes += 1

        if nodes > max_nodes or depth > max_depth:
            raise InvalidPayload("JSON structure too large")

        if isinstance(node, str) and len(node) > max_text_chars:
            raise InvalidPayload("JSON string too long")

        if isinstance(node, list):
            if len(node) > max_array_items:
                raise InvalidPayload("Too many array items")
            stack.extend((child, depth + 1) for child in node)

        elif isinstance(node, dict):
            if len(node) > max_properties:
                raise InvalidPayload("Too many properties")
            for key, value in node.items():
                if len(key) > max_text_chars:
                    raise InvalidPayload("Key too long")
                stack.append((value, depth + 1))

    return root
```

**Major caveat:** this is a **post-parse** validator; it cannot prevent allocations already made inside `json.loads`. It stops out-of-contract data from entering business logic and bounds downstream work after the parser finishes.

Plain JSON trees have no cycles. **Never apply this function as-is to YAML/object graphs with aliases/cycles** without adding visited-node tracking and edge budgets.

## 24. Python: Building a Two-Tier Protected Boundary

Combining both:

```python
def parse_small_business_payload(raw: bytes):
    data = parse_small_json(raw)
    validate_tree_budget(data)

    if not isinstance(data, dict):
        raise InvalidPayload("Expected JSON object")

    if set(data) != {"orderId", "items"}:
        raise InvalidPayload("Unexpected properties")

    if not isinstance(data["orderId"], str):
        raise InvalidPayload("Invalid order ID")

    if not isinstance(data["items"], list):
        raise InvalidPayload("Invalid items")

    if len(data["items"]) > 50:
        raise InvalidPayload("Too many order items")

    return data
```

A proper request pipeline:

```text
HTTP size cap
      |
      v
Bounded reader / decompressor
      |
      v
parse_small_json()
      |
      v
validate_tree_budget()
      |
      v
Exact schema/type checks
      |
      v
Authorization / transactional business logic
```

For small data, combining a very tight byte cap + parser + post validation can be practical and maintainable. For large payloads, depth/node limits must be **enforced before or inside the parser** via streaming/event parsers or libraries with native constraints.

## 25. Python Pickle: Do Not Use with Untrusted Data

Python's `pickle` is **native object serialization** capable of restoring objects via broader mechanisms than JSON. For data from users or non-fully-trusted sources:

- **Never call `pickle.loads`/`pickle.load`** to convert external data into objects.
- Never rely on `len(payload) <= MAX` to call pickle safely.
- Never treat a post-deserialization validation layer as sufficient; side effects may have already run earlier.
- Signatures/MACs can verify integrity when keys are protected, yet do not resolve bugs/DoS in a complex format or compromised trusted producers.
- Migrate to schema-driven formats and typed DTOs whenever possible.

If a legacy system must use native formats from high-trust sources, **separate trust boundaries, isolate processes, enforce format/type policies, and apply resource limits** per threat model. No universal `safe_pickle_loads` exists merely by removing a few classes.

**Resource budgets are not sufficient mitigation for unsafe deserialization capable of executing code.**

## 26. Java Jackson: `StreamReadConstraints` for JSON Parsers

In modern Jackson versions supporting `StreamReadConstraints`, structural limits can be configured **while the parser reads JSON**.

Illustrative example:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(
        StreamReadConstraints.builder()
            .maxNestingDepth(24)
            .maxStringLength(4096)
            .maxNumberLength(48)
            .build()
    )
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
mapper.configure(
    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
    true
);

// raw must be read from a tightly byte-capped body
// with bounded decompression prior to this step.
OrderRequest dto = mapper.readValue(raw, OrderRequest.class);
```

Key points to understand:

1. Configure constraints **before the parser runs**.
2. `maxNestingDepth`, `maxStringLength`, and `maxNumberLength` bound specific dimensions of JSON tokenization per Jackson version.
3. They **do not automatically cap total array elements, properties, object instances, or business work**.
4. The `OrderRequest` DTO must still enforce its own schema validation on `items.size()`, field lengths, and ranges.
5. `raw` must be byte-capped at transport; this snippet omits the HTTP reader.
6. Jackson versions vary in APIs/default limits; pin and test your deployed version.
7. Never use untrusted polymorphic type metadata allowing callers to pick arbitrary runtime classes.

An upstream byte cap + Jackson parser constraints + post-parse DTO validation form three independent layers.

## 27. Java: `ObjectInputFilter` for Native Serialization

Java native serialization (`ObjectInputStream`) has a far more dangerous threat model than typed JSON DTOs. If a legacy system still uses it across partially trusted boundaries, `ObjectInputFilter` (JEP 290) provides filtering on **depth, references, bytes, array lengths, and classes**.

Illustrative policy example, **rejecting unapproved classes by default**:

```java
import java.io.ByteArrayInputStream;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;

public final class LegacyReader {
    public static Object decode(byte[] raw) throws Exception {
        if (raw == null || raw.length == 0 ||
            raw.length > 128_000) {
            throw new IllegalArgumentException("Invalid size");
        }

        try (ObjectInputStream input = new ObjectInputStream(
                new ByteArrayInputStream(raw))) {

            ObjectInputFilter filter = info -> {
                if (info.depth() > 20 ||
                    info.references() > 2000 ||
                    info.streamBytes() > 128_000 ||
                    info.arrayLength() > 1000) {
                    return ObjectInputFilter.Status.REJECTED;
                }

                Class<?> type = info.serialClass();
                if (type == null) {
                    return ObjectInputFilter.Status.UNDECIDED;
                }

                // SafeRecord must be a system-owned DTO
                // with no custom deserialization hooks.
                if (type == SafeRecord.class ||
                    type == String.class ||
                    type == SafeRecord[].class) {
                    return ObjectInputFilter.Status.ALLOWED;
                }

                return ObjectInputFilter.Status.REJECTED;
            };

            input.setObjectInputFilter(filter);
            Object value = input.readObject();

            if (!(value instanceof SafeRecord)) {
                throw new IllegalArgumentException("Unexpected type");
            }

            return value;
        }
    }
}
```

**Safety and completeness warnings:**

- `SafeRecord` is a **hypothetical DTO** undefined in the snippet; the example only shows filter placement.
- Filters see only the callbacks emitted by the implementation; **not every `String` or primitive value triggers a class callback as you might assume**.
- `streamBytes()` is reported by the stream inside the filter; **it does not replace an actual raw input byte ceiling**.
- Object graphs carrying other collections/arrays/primitives require practical allowlist design and testing.
- An allowed class can still carry **custom hooks or logic flaws**; an allowlist alone does not guarantee safety.
- Other runtime components, streams, and libraries may have separate deserialization paths needing individual checks.
- **Prefer removing native object deserialization from untrusted boundaries.** Filters mitigate impact when unavoidable, not an absolute substitute.

## 28. Java `ObjectInputFilter` Does Not Replace Business Object-Graph Filtering

A Java native stream filter can bound **properties observed by the parser**. Yet after `readObject()`, verify:

- Does the root type match the contract DTO?
- Does any child list exceed permitted business counts?
- Are there abnormal cyclic graphs/references?
- Do fields hold overlong text or out-of-range numbers?
- Are there expensive lazy initializers, hooks, custom `readObject`, or converters?
- Does the root object hold an allowed type yet **wrong data authorization**?

An object can exceed budgets during **traversal/rendering**, even when parsing finishes.

For example, if `SafeRecord` has `items`, check:

```java
SafeRecord record = (SafeRecord) value;

if (record.items() == null ||
    record.items().size() > 100) {
    throw new IllegalArgumentException(
        "Too many items"
    );
}
```

This is **post-parse validation**: combine it with prior filters/byte caps/process isolation. If arbitrary structures remain permitted, traversing them only post-parse means memory/CPU may already have been over-consumed.

**Do not dismiss warnings about native serialization merely because `maxdepth`/`maxrefs` are configured.** Reduce privileges and migrate to schema-driven serialization whenever feasible.

## 29. Java Jackson: Count Streaming Tokens Before Building DTOs

If business requirements demand limiting **total token counts** beyond depth/string/number caps, run a **streaming preflight pass** over small byte-capped inputs:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.JsonFactory;

public static void checkTokenBudget(
        JsonFactory factory,
        byte[] raw,
        long maxTokens) throws Exception {

    try (JsonParser parser = factory.createParser(raw)) {
        long tokens = 0;

        JsonToken token;
        while ((token = parser.nextToken()) != null) {
            tokens++;

            if (tokens > maxTokens) {
                throw new IllegalArgumentException(
                    "Too many JSON tokens"
                );
            }
        }
    }
}
```

In this example:

- Reuse **the same `JsonFactory` configured with `StreamReadConstraints`** from the earlier section.
- `raw` must already be byte-capped upstream.
- After preflight, parse into the typed DTO via `ObjectMapper`; parsing twice carries CPU cost, so measure it and limit to small payloads.
- Each token does not necessarily equal one object instance; define budgets consistently.
- You may also need to reject duplicate keys via the appropriate parser setting.
- For large payloads, prefer **single-pass streaming parse + token/state counters + bounded materialization**, rather than parsing everything twice.
- Verify error handling and never fall back to an unbounded parser when preflight fails.

**The goal is blocking prior to object allocation**, rather than adding another traversal after the DTO is already built.

## 30. Java: Parsing Typed DTOs Still Needs Strict Schemas

A JSON DTO may contain a collection:

```java
public record OrderRequest(
    String orderId,
    java.util.List<LineItem> items
) {}

public record LineItem(
    String sku,
    int quantity
) {}
```

After Jackson mapping, a validator should check:

```java
public static void validate(OrderRequest order) {
    if (order == null ||
        order.orderId() == null ||
        order.orderId().length() > 64 ||
        order.items() == null ||
        order.items().size() > 100) {
        throw new IllegalArgumentException(
            "Order shape exceeds limits"
        );
    }

    for (LineItem item : order.items()) {
        if (item == null ||
            item.sku() == null ||
            item.sku().length() > 64 ||
            item.quantity() < 1 ||
            item.quantity() > 1000) {
            throw new IllegalArgumentException(
                "Invalid line item"
            );
        }
    }
}
```

Points to remember:

- `List.size()` is checked post-mapping; to stop **huge arrays before allocation**, enforce token/event-level limits or keep raw inputs genuinely small.
- Even if one order allows 100 items, total orders in a batch still need quotas.
- DTOs must not let callers pick arbitrary classes; avoid enabling broad polymorphic default typing for external data.
- Any field used to write DBs, send emails, or call external APIs still needs authorization and business limits.
- For Java records/beans with custom setters/converters, review costs and side effects of those hooks.

**Schema validation lets data enter business logic; parser resource limits let schema validation run safely.**

## 31. .NET `System.Text.Json`: `MaxDepth` and Byte Caps

`System.Text.Json` provides `JsonSerializerOptions.MaxDepth` and `JsonReaderOptions.MaxDepth` to bound nesting via the API.

C# example:

```csharp
using System;
using System.Text.Json;

public static class SafeJson
{
    private const int MaxBytes = 64_000;

    private static readonly JsonSerializerOptions Options =
        new JsonSerializerOptions
        {
            MaxDepth = 24,
            PropertyNameCaseInsensitive = false
        };

    public static OrderRequest Decode(byte[] raw)
    {
        if (raw is null ||
            raw.Length == 0 ||
            raw.Length > MaxBytes)
        {
            throw new ArgumentException(
                "JSON byte budget exceeded"
            );
        }

        OrderRequest? result =
            JsonSerializer.Deserialize<OrderRequest>(
                raw, Options
            );

        if (result is null)
        {
            throw new ArgumentException(
                "Invalid JSON root"
            );
        }

        ValidateOrder(result);
        return result;
    }
}
```

`OrderRequest` and `ValidateOrder` are hypothetical DTO/business-policy components. Technical points:

- `MaxDepth` must be set **before deserializing**.
- `raw.Length` is a byte cap; if the body was decompressed, enforce byte limits on **post-decompression data**.
- `MaxDepth` does not limit shallow array item counts, property counts, or string lengths.
- `ValidateOrder` is post-parse and does not replace parser-internal limits.
- Control polymorphic configs and custom converters per version/runtime.
- Never use unsafe legacy binary deserializers on untrusted data simply because the system runs modern .NET.

For APIs handling large streams, consider `Utf8JsonReader`/streaming approaches with budget counters instead of loading massive arrays into memory.

## 32. .NET `Utf8JsonReader`: Counting Tokens While Reading

A concept-level example over UTF-8 JSON bytes **already byte-capped**:

```csharp
using System;
using System.Text.Json;

public static void ValidateTokenBudget(
    ReadOnlySpan<byte> raw)
{
    var options = new JsonReaderOptions
    {
        MaxDepth = 24,
        CommentHandling = JsonCommentHandling.Disallow
    };

    var reader = new Utf8JsonReader(raw, options);
    int tokens = 0;

    while (reader.Read())
    {
        tokens++;

        if (tokens > 5_000)
        {
            throw new ArgumentException(
                "Too many JSON tokens"
            );
        }

        if (reader.TokenType == JsonTokenType.String &&
            reader.HasValueSequence)
        {
            // When spanning multiple segments, measure length via
            // ValueSequence/corresponding reader APIs.
        }
    }
}
```

This is a **token preflight** pass, not complete code for measuring max-string bytes. For single contiguous spans, `HasValueSequence` is typically not the main branch. In practice, check `ValueSpan`, decoded lengths, and API string semantics before allocating large strings.

Important:

1. `Utf8JsonReader` enforces depth limits.
2. Node/token counts are supplemental application-counted budgets.
3. Raw byte lengths must be capped upstream.
4. If the parser loads all bytes first, the raw buffer already exists; consider pipeline streaming for large payloads.
5. After token preflight, type/schema validation and authorization remain mandatory.
6. Never treat "tokens checked" as proof that all business side effects are bounded.

## 33. Node.js Express: Body Limits Help, Yet Are Not Enough

In Node.js, synchronous `JSON.parse` constructs the object graph in memory. A common middleware:

```javascript
const express = require("express");
const app = express();

app.use(express.json({
  limit: "64kb",
  strict: true,
  inflate: false
}));
```

Meaning:

- `limit` caps the body the middleware will read/parse per middleware/runtime semantics.
- `strict: true` requires the JSON root to be an array/object in that middleware; **does not validate schemas automatically**.
- `inflate: false` rejects compressed bodies in this middleware when the application **has no need to accept compressed bodies**; if gzip is genuinely needed, design dedicated decompressed-byte ceilings.
- This middleware provides no general `maxArrayLength`/`maxTotalNodes` option across all JSON structures.
- `JSON.parse` can still burn CPU/memory before custom validation executes.
- Effective limits also depend on proxies, CDNs, and other middleware.

**Never call `JSON.parse(req.rawBody)` on another route to bypass body-size middleware**, and never let a plugin parse unbounded contents.

## 34. Node.js: Iterative Post-Parse Budget Checker

For small bodies already byte-capped by middleware, graphs can be bounded prior to business logic:

```javascript
function validateJsonTreeBudget(root) {
  const stack = [{ value: root, depth: 1 }];
  let visited = 0;

  while (stack.length > 0) {
    const { value, depth } = stack.pop();
    visited++;

    if (visited > 2000 || depth > 24) {
      throw new Error("Structure limit exceeded");
    }

    if (typeof value === "string") {
      if ([...value].length > 4096) {
        throw new Error("String too long");
      }
      continue;
    }

    if (typeof value === "number") {
      if (!Number.isFinite(value)) {
        throw new Error("Invalid number");
      }
      continue;
    }

    if (Array.isArray(value)) {
      if (value.length > 100) {
        throw new Error("Too many array items");
      }

      for (const item of value) {
        stack.push({ value: item, depth: depth + 1 });
      }
      continue;
    }

    if (value !== null && typeof value === "object") {
      const entries = Object.entries(value);
      if (entries.length > 50) {
        throw new Error("Too many properties");
      }

      for (const [key, child] of entries) {
        if ([...key].length > 4096) {
          throw new Error("Property name too long");
        }

        stack.push({ value: child, depth: depth + 1 });
      }
    }
  }

  return root;
}
```

**Limitation to note explicitly:** `validateJsonTreeBudget` runs **after `JSON.parse`**. It cannot prevent memory/CPU already consumed by the parser. Pair it with a very tight body cap, and choose a **streaming token parser with read-time limits** for large payloads.

Standard `JSON.parse` does not produce circular references from JSON text, so the snippet omits a `visited Set`. **Never use this function on arbitrary JavaScript object graphs containing cycles** without adding cycle/edge handling.

## 35. Node.js: Accept Typed Shapes, Never Turn Arbitrary Objects into Work

A route processing only a concrete request schema:

```javascript
app.post("/api/orders/import", (req, res) => {
  try {
    const data = validateJsonTreeBudget(req.body);

    if (data === null ||
        typeof data !== "object" ||
        Array.isArray(data)) {
      return res.status(400).json({
        error: "INVALID_SHAPE"
      });
    }

    const keys = Object.keys(data);
    if (keys.length !== 2 ||
        !keys.includes("orderId") ||
        !keys.includes("items") ||
        typeof data.orderId !== "string" ||
        !Array.isArray(data.items) ||
        data.items.length > 50) {
      return res.status(400).json({
        error: "INVALID_SHAPE"
      });
    }

    // Still must validate every item and authorization
    // before generating DB writes or queue jobs.
    return res.status(202).json({
      status: "VALIDATED_SHAPE"
    });
  } catch {
    return res.status(400).json({
      error: "INVALID_PAYLOAD"
    });
  }
});
```

This is a **shape validation illustration**, not a complete order-creation endpoint. Never return 202 for unperformed business actions if the API contract requires otherwise; the example uses `VALIDATED_SHAPE` to emphasize the demo step.

Remember:

- JSON body parsers may reject before the route -> handle `413`/`400` centrally per middleware.
- Valid object shape does not confirm tenant/order ownership.
- Never automatically enqueue batches of tasks from `items` without quotas.
- Never pass all of `req.body` into uncontrolled ORM/model constructors.
- If streaming large batches is required, design item-by-item processing with an aggregate budget.

## 36. Binary Formats: Protocol Buffers and MessagePack

Binary formats save wire bytes, yet **wire compactness does not guarantee small object counts**.

For Protocol Buffers, inspect:

- Max message bytes at transport and decoder.
- Nesting/recursion limits per API/version.
- Repeated fields with huge item counts.
- Large strings/bytes fields.
- Unknown fields and how the runtime retains/ignores them.
- Maps and nested messages.
- Schema evolution and field cardinality.
- Decompression if messages are pre-compressed.

For MessagePack/CBOR, inspect:

- Max array/map length.
- Max string/bin/ext size.
- Nesting depth.
- Type extension hooks/custom decoders.
- Total bytes/nodes.
- Whether references/object tags or custom classes are permitted.

Some SDKs expose corresponding options, yet **API names and protections vary by version**. Enabling `maxMessageSize` on gRPC alone **does not block all nested/repeated structures** after the codec decodes.

**Schema-driven binary formats reduce certain type-construction risks yet still require multi-dimensional resource budgets.**

## 37. gRPC: Limit Message Size and Total Work

A gRPC service may accept a valid protobuf message. Still:

```text
client
  |
  v
gRPC receive limit
  |
  v
Protobuf parse
  |
  v
repeated items / nested messages
  |
  v
N database writes / downstream RPC calls
```

Enforce:

1. Max inbound message bytes on the server.
2. Max decoded collections/records per business policy.
3. Deadlines and cancellation propagation.
4. Per-tenant concurrency/request quotas.
5. Max downstream calls and batch sizes.
6. Idempotency and retry policies avoiding duplicate work.
7. Observability for record counts and parse latency.

**A gRPC transport deadline does not guarantee all CPU-bound application work is cancelled.** If parsers/converters ignore cancellation, jobs can keep running even after clients time out.

Test large repeated fields, deeply nested data, and legitimate high-volume batches using streaming/server-side quotas.

## 38. Streaming Deserialization: Constrain Before Materializing

A streaming/event parser processes tokens along the data stream and can halt before building the full object graph:

```text
Byte-capped input stream
          |
          v
Streaming token reader
  + max depth
  + max tokens
  + max scalar bytes
  + max array/map entries
          |
          v
One record at a time
          |
          v
Schema/authorization
          |
          v
Bounded business processing
```

Counters should be updated **before allocating or storing the next node** wherever the API allows.

Pseudocode example:

```text
for token in parser:
    check_deadline()

    token_count += 1
    if token_count > MAX_TOKENS: reject()

    if token begins map or list:
        depth += 1
        if depth > MAX_DEPTH: reject()

    if token adds a collection element:
        current_collection_count += 1
        if current_collection_count > MAX_ITEMS: reject()

    if token contains scalar data:
        if scalar_bytes > MAX_SCALAR_BYTES: reject()

    if token ends map or list:
        depth -= 1
```

This is an algorithm sketch. Implementations need per-container stack counters and must handle duplicate keys, nulls, arrays, Unicode/scalar representations, and parser-specific events. Never assume every streaming library yields tokens prior to allocating full strings.

## 39. Streaming Does Not Automatically Guarantee Constant Memory

An application can use `JsonParser`/`Utf8JsonReader` yet still:

- Append every token to a `List`.
- Concatenate all text into a `StringBuilder`.
- Hold references to every read object.
- Enqueue unbounded downstream work.
- Log full contents.
- Read the whole file into RAM upfront.
- Deep-copy every record multiple times.
- Spawn unbounded per-item async tasks.

The parser API is streaming, yet **the pipeline remains memory-amplifying**.

A sound design measures:

- Max records held in memory simultaneously.
- Max per-record byte size.
- Max total records/batch.
- Queue/buffer sizes between stages.
- Backpressure and downstream throughput.
- Timeouts/cancellation.
- Transaction boundaries, partial failures, and retries.

**Streaming is a technical capability; a bounded pipeline is an architectural commitment.**

## 40. JSON Lines / NDJSON: Per-Record and Aggregate Budgets

For very large datasets, some systems use **JSON Lines/NDJSON** (each line is one JSON value/record per contract).

Strengths:

- Can bound **bytes per line/record**.
- Parse and validate one record at a time.
- Avoid holding the entire batch in RAM.
- Stop once record count exceeds a ceiling.

Still require:

- Max total bytes across the stream.
- Max record count.
- Max single-line bytes.
- Max nesting/objects per record.
- Max business work per batch.
- Rate limiting and backpressure.
- Explicit newline/encoding rules.
- Idempotency/partial-commit strategies.

Example:

```text
max_line_bytes       = 32 KiB
max_records          = 1,000
max_total_bytes      = 8 MiB
max_inflight_records = 8
```

Numbers are illustrative. A 32 KiB line does not guarantee JSON parser depth is bounded; parse-time structural checks still apply per use case.

## 41. Parser Timeouts and Cancellation: Do Not Confuse Deadlines with Halting CPU

A 2-second HTTP timeout does not necessarily make a CPU-bound parser **stop at that moment**:

- Java `Thread.interrupt()` may fail to interrupt synchronous parsers/regexes.
- Blocking JavaScript's main event loop delays timers/Promise timeouts.
- Python thread cancellation has no universal mechanism to forcibly stop a running C extension.
- .NET `CancellationToken` takes effect only when the operation **checks cancellation**.
- A reverse proxy returning 504 does not mean the backend worker stopped parsing.

For adversarial inputs with hard latency requirements:

1. Pick parsers/formats less prone to amplification.
2. Enforce **parser-internal limits** for early rejection.
3. Limit raw/decompressed bytes.
4. Isolate parsing into **quota-bounded worker processes/containers** if necessary.
5. Maintain safe worker termination on deadline expiry.
6. Enforce concurrency limits and controlled process recycling.
7. Ensure retry policies do not amplify failures.

**Never wrap synchronous `JSON.parse` in `Promise.race` and claim CPU usage is bounded.**

## 42. Concurrency and Multi-Tenant Fairness

Even when each message obeys byte/node/depth limits, concurrent requests can exceed total budgets.

Example:

```text
One request: parsing uses 30 MiB temporarily
100 concurrent requests: may require several GiB
```

Numbers are illustrative; actual allocations depend on runtime. Also enforce:

- Max concurrent parsers/process.
- Per-tenant in-flight jobs.
- Per-user/IP rate limiting where appropriate.
- Request admission control under memory pressure.
- Queue length/buffer bounds.
- Worker/tenant CPU/memory quotas.
- Fair scheduling between large and small workloads.
- Circuit breakers when downstream falls behind.
- Bounded retries and exponential backoff with jitter.

A customer allowed to send large batches must not starve other tenants.

**Per-request limits are local; service-level concurrency limits protect the system as a whole.**

## 43. Garbage Collection and Peak Memory

An object graph can occupy many times more memory than raw JSON due to:

- Object headers/pointers and alignment.
- Dictionary/hash table capacity.
- String/UTF representations.
- Temporary parser buffers.
- Copies during DTO mapping/validation.
- Object churn and garbage collection.
- Logs/caches/retries holding references long-term.
- Memory not immediately reclaimed by GC when a request ends.

Never budget RAM using `heapBytes == inputBytes`.

Measure with **representative, bounded** payloads:

1. Raw input bytes.
2. Peak resident memory/heap.
3. Allocations per operation.
4. GC pauses/duration.
5. P50/P95/P99 parse latency.
6. Concurrent parse job counts.
7. Resource cost of rejected payloads.

**A payload rejected after 10 seconds and 2 GiB peak memory is still a defensive failure**, even if the API ultimately returns `400`.

## 44. Resource Budgets in Custom Converters and Hooks

Not all cost sits in the main parser. A deserializer can invoke:

- Custom field converters.
- Polymorphic type resolvers.
- Object constructors/setters.
- Post-deserialization callbacks.
- Schema validation hooks.
- Date/time parsing or locale conversions.
- Text regexes/normalization.
- Remote lookups or DB access (avoid at parse stage).
- Decryption/decompression for embedded fields.

These callbacks can consume resources or cause side effects prior to business authorization.

Defenses:

- Minimize custom hooks on low-trust inputs.
- Separate **parsing data** from **business enrichment**.
- Never perform I/O in constructors/deserialization callbacks.
- Limit work per item and total item counts.
- Forbid attacker-controlled polymorphic class selectors.
- Apply deadlines/budgets covering conversions as well.
- Audit APIs that auto-invoke code when instantiating objects.

**"JSON does not execute code" does not mean application custom converters cannot execute dangerous actions.** That is application code running on newly parsed data and requires privilege restrictions.

## 45. Schema Validation Is a Business Guardrail, Not a Replacement for Parse Limits

A JSON Schema or DTO validator may specify:

```text
items: max 50
orderId: maxLength 64
quantity: 1..1000
allow unknown properties: false
```

Yet many validators are invoked **only after the parser has already constructed the object graph**.

Multi-layered design:

```text
raw byte cap
    |
    v
format-specific parse limits
    |
    v
typed DTO/schema validation
    |
    v
authorization
    |
    v
business work quota
```

If a JSON Schema validator supports direct streaming, some constraints may be checked during parsing; verify the exact implementation.

Also note: an **overly complex schema** with many branches/refs/regexes can burn CPU even when the parser is safe. Inspect recursion, validation regex ReDoS, and remote schema resolution if present.

## 46. Why Post-Parse Node Counting Easily Misbehaves on Graphs

For standard JSON, post-parse tree traversal is relatively straightforward. With YAML aliases or object identity references:

```text
root:
  left  -> same node X
  right -> same node X
```

Counting **unique objects** and **traversal visits** answers different questions:

- Unique object count relates to memory allocations.
- Edge/reference count relates to links requiring processing.
- Traversal visits relate to downstream algorithm CPU.
- A cycle can make recursive renderers loop forever without detection.

A validator using a `visited Set` may visit each object once to avoid looping, yet if downstream flattens the graph across **all paths**, amplification still occurs. Define **graph semantics** or reject cycles/alias structures outside the contract.

Never use a generic recursive walker lacking cycle handling across arbitrary formats and call it a "resource limit."

## 47. Retries, Idempotency, and DLQs Can Amplify Attacks

A queue consumer might parse the same failing payload repeatedly:

```text
Poison message
      |
      v
Deserialize -> timeout / OOM
      |
      v
Automatic retry
      |
      v
Deserialize again
      |
      v
Retry storm / queue backlog
```

Defenses:

- Distinguish **permanent invalid input** from transient infrastructure errors.
- Never retry infinitely when payloads violate size/depth/schema limits.
- Configure max attempts and dead-letter queues.
- Use backoff/jitter for temporary errors.
- Enforce per-producer/tenant quotas.
- When saving poison messages for investigation, cap bytes/permissions and never auto-reparse repeatedly.
- Enforce idempotency for downstream work when retrying after partial failures.
- Alert on error classes and resource usage rather than raw payload logs.

**One failed deserialization should never turn into thousands of additional failed deserializations** due to retry policies.

## 48. Error Handling and Observability

Parser/resource errors can include:

- Input too large.
- Invalid compression.
- Depth limit exceeded.
- Number/string length exceeded.
- Invalid JSON/YAML/XML.
- Duplicate key.
- Unexpected object type.
- Quota/timeout.
- Conversion error.
- Memory pressure/worker terminated.

On HTTP APIs, depending on contract, use:

- `400`/`422` for syntax/schema-invalid input.
- `413` for payloads exceeding size limits.
- `429` when rate/tenant quotas are exceeded.
- `503`/`Retry-After` for controlled temporary overload.

No single status code is mandatory for all systems; stay consistent and do not expose parser internals.

Example response:

```json
{
  "error": {
    "code": "DESERIALIZATION_LIMIT_EXCEEDED",
    "message": "Input exceeded permitted processing limits.",
    "requestId": "opaque-request-id"
  }
}
```

Avoid reflecting raw payloads, secrets, filesystem paths, sensitive class names, or stack traces in responses.

## 49. Logging and Metrics: Never Create Another Resource Bomb

A rejected payload is already oversized; never log it verbatim:

```python
# Anti-pattern:
logger.error("Rejected payload: %s", raw_payload)
```

Harm caused:

- Copies large extra byte volumes.
- Burns CPU/I/O.
- Exceeds log quotas.
- Exposes PII/secrets.
- Causes log injection via newlines/control characters.
- Creates high-cardinality metrics if raw input becomes a label.

Log **capped metadata**:

```text
request_id
tenant_id (authorized for log visibility)
content_type
compressed_bytes
decompressed_bytes
max_depth_observed
tokens_observed
error_code
parse_elapsed_ms
worker_resource_budget_id
```

Never log raw tokens, cookies, credentials, or entire object graphs. For forensic audits needing evidence, use encrypted/quarantined storage with appropriate permissions, retention, and byte caps.

**Error handling must be lighter than the blocked operation**, never inadvertently re-parsing/re-serializing payloads just to build logs.

## 50. Python Unit Tests: Byte Caps, Numbers, and Duplicate Keys

Using `parse_small_json` from section 22:

```python
import pytest

def test_small_json_accepted():
    data = parse_small_json(
        b'{"orderId":"A1","items":[]}'
    )
    assert data["orderId"] == "A1"
    assert data["items"] == []

def test_duplicate_keys_rejected():
    with pytest.raises(InvalidPayload):
        parse_small_json(
            b'{"orderId":"A1","orderId":"A2"}'
        )

def test_overlong_integer_rejected():
    with pytest.raises(InvalidPayload):
        parse_small_json(
            b'{"quantity":123456789012345678901}'
        )

def test_nonfinite_constant_rejected():
    with pytest.raises(InvalidPayload):
        parse_small_json(b'{"number":NaN}')

def test_exponent_overflow_rejected():
    with pytest.raises(InvalidPayload):
        parse_small_json(b'{"number":1e999}')

def test_byte_cap_rejected_before_parse():
    with pytest.raises(InvalidPayload):
        parse_small_json(b"x" * 64_001)
```

Note one nuance in the snippet above: `parse_small_json` currently **does not convert every error into `InvalidPayload`**. For instance, `json.loads` can raise another `ValueError` from decoding/conversion. In production code, normalize parser errors per API contract without writing `except Exception` and swallowing OOMs/bugs.

**Test oracles must match the exact exception/error code promised by the wrapper**, rather than writing `except Exception: pass` where tests pass on any error.

## 51. Python Unit Tests: Depth and Collection Budgets

Using `validate_tree_budget` from section 23:

```python
import pytest

def test_depth_budget_rejects_small_nested_data():
    data = 0

    for _ in range(26):
        data = [data]

    with pytest.raises(InvalidPayload):
        validate_tree_budget(
            data,
            max_depth=24
        )

def test_array_item_budget_rejects():
    values = list(range(101))

    with pytest.raises(InvalidPayload):
        validate_tree_budget(
            {"items": values},
            max_array_items=100
        )

def test_basic_shape_accepted():
    data = {
        "orderId": "O42",
        "items": [{"sku": "A1", "qty": 2}]
    }

    assert validate_tree_budget(data) is data
```

These fixtures use only 26 levels and 101 items — enough to verify limit behavior, **not load-generating payloads**.

For real JSON, also test before parsing—e.g., an over-byte-limit body must be rejected **without invoking the decoder**. Use mocks/spies to assert ordering.

## 52. Java/Node/.NET: Test Parser Configurations, Not Just DTOs

A shared test suite should verify:

| Test Type | Objective |
|---|---|
| Parser config initialized | Depth/string/number constraints enforced prior to parsing |
| Body-size middleware | Oversized requests stopped before materialization |
| Compressed body policy | No unbounded decompression |
| Small deep nesting | Parser rejects at max depth |
| Small long string | Parser/string budget rejects |
| Repeated shallow array | Item/node cap activates |
| Duplicate keys | Consistent policy between gateway and app |
| Polymorphic selector | Zero arbitrary class/converter calls |
| Native object graph | `ObjectInputFilter`/type allowlist effective |
| Parser error handling | Zero fallback to unbounded parsers |
| Streaming mode | Does not accumulate all records |
| Timeout/cancellation | Worker actually halts, not only client timeout |
| Multi-tenant load | Small tenants stay served within quota |

Especially in Java Jackson, tests must use the exact `JsonFactory`/`ObjectMapper` injected by the application. Constructing a separate safe factory in unit tests while controllers use a default mapper gives **false confidence**.

In .NET, verify options on `JsonSerializer`/`Utf8JsonReader` at every endpoint. In Node, verify all routes, including plugins/raw-body/GraphQL/WebSocket handlers.

## 53. Positive/Negative Testing Matrix for Deserialization Limits

| Fixture | Expected Outcome | Related Limit |
|---|---|---|
| Small valid JSON object | Accepted | Positive control |
| Out-of-contract JSON primitive | Reject | Schema/root type |
| Invalid UTF-8 | Reject | Decoder |
| Missing required field | Reject | Schema |
| Duplicate key | Reject per policy | Parser semantics |
| Raw bytes 1 byte over ceiling | Reject before parsing | Input bytes |
| Small compressed, output 1 byte over ceiling | Reject before JSON parse | Decompressed bytes |
| JSON depth 1 level over ceiling | Reject | Depth |
| Array with 101 items, limit 100 | Reject | Collection cardinality |
| Object with 51 keys, limit 50 | Reject | Map properties |
| String exceeding quota | Reject | Scalar bytes/chars |
| Overlong integer literal | Reject | Numeric parser |
| Exponent yielding non-finite value | Reject | Numeric semantic range |
| XML with DTD when schema forbids | Reject | DTD/entity policy |
| Cyclic YAML alias graph | Reject or bounded traversal | Graph references |
| Archive with too many entries | Reject | Archive aggregate |
| File ID belonging to another tenant | Reject | Authorization |
| Single item spawning too many jobs | Reject | Business work |
| Poison queue message | DLQ after bounded attempts | Retries |
| Many small concurrent requests | Fair scheduling | Concurrency |
| Cancel in-flight parse job | Stops per engine/process contract | Deadline |
| Runtime/library version upgrade | Regression suite PASS | Configuration drift |

Negative fixtures should be **the smallest size needed to trigger the limit**; avoid generating huge nesting levels or GBs of data on shared machines.

## 54. Property-Based Testing and Budgeted Fuzzing

Property-based tests are useful for exploring structural combinations, yet **fuzzers themselves can cause DoS** if left unbounded.

Choose:

- Fixed random seeds for reproducibility.
- Very small max input bytes for units.
- Max nesting around policy threshold + 1.
- Max object keys/array items around policy threshold + 1.
- Max test cases and per-case runtime.
- Disable untrusted native decompression/deserialization outside sandboxes.
- Never write sensitive raw cases into logs.
- Shrink failing cases into small fixtures.
- Differential tests across multiple parser layers (gateway + app).

Properties:

```text
If input exceeds an enforced preparse byte limit:
  parser invocation count == 0

If parser accepts a document:
  all observed parser-level limits hold
  schema and auth checks pass before side effects
  business work count stays within quota

If input is rejected:
  no partial persistent state remains
  no unbounded retries are scheduled
  memory/CPU remain within worker budget
  response/logs disclose no raw payload
```

**Performance fuzzing must run in isolated environments with genuinely enforced quotas and deadlines.** Never point tests at production or shared databases.

## 55. Performance Testing Without Using "Deserialization Bombs"

To evaluate improvements:

1. Pick representative inputs from **anonymized valid data** or small synthetic fixtures.
2. Identify budget boundaries (e.g., 32 KiB, 64 KiB; depth 23–25).
3. Include both positive and negative tests.
4. Run inside an isolated process with CPU/memory caps.
5. Measure peak memory, parse duration, allocations, and GC.
6. Measure rejection cases: **they must fail fast and cheaply**.
7. Separate timings for body read, decompression, parsing, DTO validation, and business stages.
8. Test concurrency rather than single requests alone.
9. Stop once a test hits the ceiling; do not scale payloads further.
10. Re-check semantics and side effects, not benchmarks alone.

For instance, creating an array with **101 items when the quota is 100** suffices to prove the parser/validator enforces the limit. There is no need to build an array of millions of items.

A test asserting "request returns `413`" is insufficient: verify **whether the parser ran beforehand**, whether memory/CPU spiked abnormally, and whether the worker properly released resources.

## 56. Enforcing Limits at the Right Stage

A very common mistake:

```text
Incoming bytes
    |
    v
Deserialize full object graph
    |
    v
if len(items) > 100: reject
```

If the array holds vast items, that check arrives **after** allocation.

Comparison:

| Rule | Enforced Late | Enforced Early |
|---|---|---|
| Raw bytes | `len(full_body)` after unbounded read | Bounded reader/edge limit |
| Decompressed bytes | `len(gzip.decompress(...))` | Bounded decompressor output |
| Nesting | Recursive walk post-load | Parser max depth |
| Scalar size | `len(field)` after string creation | Parser scalar length limit |
| Node count | Walk DTO post-materialization | Event/token counter |
| Array items | `len(dto.items)` | Streaming collection counter |
| Object type | Check class post-native deserialize | Avoid native formats / pre-read type filter |
| Business work | Count DB writes post-commit | Authorization + per-batch quotas pre-effects |

Post-parse validation remains necessary for schemas/logic. **It cannot replace mechanisms blocking what the parser already consumed.**

## 57. `Content-Type` and Parser Dispatch

An API supporting JSON, XML, and YAML may pick parsers via `Content-Type`. However:

- Clients can misdeclare MIME types.
- Some frameworks sniff content unless configured otherwise.
- An endpoint might route `application/octet-stream` into an unsafe native deserializer.
- Each parser has different limits/defaults.
- XML has DTDs, YAML has aliases, JSON has deep arrays.
- Custom "auto-detect" logic might try **multiple parsers sequentially**, multiplying cost.

Defenses:

1. Allow only formats the endpoint genuinely needs.
2. Bind fixed parsers per **API contract**, never letting callers select arbitrary deserializers.
3. Block unsupported MIME types before reading/parsing full bodies where feasible.
4. Enforce shared byte/decompressed limits plus parser-specific limits.
5. Never fall back to native object formats when JSON parsing fails.
6. Keep errors generic and audit parser selection without reflecting raw payloads.

**Never let a client field like `format=pickle` or `typeName=...` choose arbitrary runtime deserializers.**

## 58. Post-Deserialization Business Amplification

A JSON-schema-valid request can still contain:

```json
{
  "campaignId": "C1",
  "recipients": ["user1@example.test", "user2@example.test"]
}
```

If the service sends an email, runs a DB transaction, or issues an API call per recipient, limit **permitted business work**, not merely parsing capacity.

An array of 100 recipients can violate policy if the user is limited to 5 recipients or lacks campaign permissions.

Enforce:

- Authorization for actions/tenants/recipients.
- Max items per request and per day.
- Outbound call quotas.
- Batch sizes and concurrency controls.
- Idempotency to avoid resending on retries.
- Input validation and duplicate detection.
- Transaction boundaries for imports.
- Audit counts without logging full sensitive lists.

**An object graph fitting within parser resource limits can still cause downstream DoS/abuse** if business workloads remain unbounded.

## 59. Case Study: Compressed Webhook for Product Import

### Context

A service receives compressed JSON webhooks from partners, decompresses, maps to DTOs, and updates the catalog:

```text
Partner webhook
      |
      v
HTTP handler
      |
      v
Full gzip.decompress
      |
      v
JSON.parse / DTO mapping
      |
      v
for each product: DB update
```

Initially, the system enforced only `Content-Length` at the reverse proxy and `items.length <= 100` post-parse.

### Root Causes

1. No limit on **decompressed bytes**.
2. No JSON depth/token-count limits in the parser.
3. Collections could materialize completely before checking item counts.
4. Libraries/converters could generate many temporary allocations.
5. Workers shared the main API process with no separate concurrency budget.
6. Webhook retries could recreate work after timeouts.
7. Failing payloads were logged verbatim, increasing memory/I/O.
8. No aggregate business budget capped DB writes.

### Improved Design

```text
Authentication / webhook signature
            |
            v
Bounded compressed byte reader
            |
            v
Streaming decompression:
  cap absolute output bytes
            |
            v
JSON parser:
  max depth / scalar size / tokens
            |
            v
Typed DTO + exact schema
            |
            v
Product/tenant authorization
            |
            v
Max item/DB write count
            |
            v
Bounded worker pool + idempotency
            |
            v
Transaction / audit / response
```

### Regression Tests

| Test | Expected Outcome |
|---|---|
| Small valid webhook | Imports properly |
| Bad signature | Rejects before deep parsing where possible |
| Compressed input over ceiling | Rejects |
| Decompressed output over ceiling | Rejects before JSON parse |
| Nesting depth 1 over limit | Parser rejects |
| Product array over item quota | Rejects with zero DB writes |
| Duplicate product IDs | Handled per business contract |
| Unknown JSON properties | Rejects under strict schema |
| Payload with oversized numbers | Rejects numeric range/lexical cap |
| 100 concurrent webhooks | Worker preserves quotas/fairness |
| Job cancel/timeout | Stops burning CPU indefinitely |
| Provider retries same event | Idempotency prevents duplicate effects |
| Error logs | Records bounded metadata only |

### Lessons Learned

**Small wire size does not guarantee small deserialization cost, and successful parsing does not guarantee business work sits within permissions.** Budgets belong at every stage, and **limit enforcement ordering** must be verified.

## 60. Common Misconceptions

### "Limiting `Content-Length` makes it safe"

No. Bodies can be delivered via other transfer modes, decompress into huge data, and allocate more objects than raw bytes.

### "Setting `maxDepth` stops all memory DoS"

No. A shallow array holding vast items can still cause memory to spike sharply.

### "Schema validator `maxItems=100` stops the parser from allocating over 100 items"

Not automatically. When schema validation runs **after deserialization**, the parser may have already allocated huge arrays.

### "JSON doesn't execute code so it cannot have DoS vulnerabilities"

False. JSON arrays, strings, nesting, numeric parsing, and business amplification can cause CPU/memory exhaustion.

### "YAML `safe_load` blocks all YAML bombs"

No. Safe loaders restrict dangerous object construction per their policy; aliases/cycles/resource limits are separate concerns.

### "With network disabled, XML entity expansion is harmless"

False. Internal XML entities can amplify without network access.

### "Using a stream parser guarantees O(1) memory"

No. Applications can still accumulate all tokens/objects or build unbounded queues.

### "HTTP client timeouts stop the parser"

Not necessarily. Backends can continue running; genuine cancellation or isolation is required.

### "Java `ObjectInputFilter` has `maxdepth`, so we can accept pickle or Java streams from the Internet"

No. Native deserializers carry distinct code-execution/hook risks; filters do not turn all formats safe.

### "A 400/413 response proves zero amplification"

No. Measure how much CPU/RAM was spent **before returning the error**.

### "Small input bytes mean concurrency limits are unnecessary"

False. Many small concurrent requests can still saturate workers, queues, or downstream services.

### "Data from DB/cache is always trustworthy"

False. Persisted data can originate from untrusted input and cause **second-order deserialization** when re-read.

### "Enabling one `secure processing` flag suffices for all parsers"

No. JSON, XML, YAML, Protobuf, and native objects have distinct semantics and limits.

### "Just reject oversized payloads; infinite retries don't matter"

False. Poison messages can amplify CPU via retry storms even when rejected every time.

## 61. Resource Limits During Deserialization Implementation Checklist

- [ ] Identify all serialized data sources: HTTP, uploads, queues, caches, DBs, object storage, and webhooks.
- [ ] Identify the exact format/parser/version used at each entry point.
- [ ] Never allow clients to select arbitrary native deserializers or runtime types.
- [ ] For untrusted data, prefer typed/schema-driven formats over native object streams.
- [ ] Request/message readers count **actual bytes**, never trusting `Content-Length` alone.
- [ ] Cap compressed bytes when accepting compressed payloads.
- [ ] Decompressors enforce **absolute output byte ceilings while decompressing**.
- [ ] Nested archives enforce cumulative byte/entry/depth limits.
- [ ] Parsers enforce max nesting depth where supported by APIs.
- [ ] Enforce max total nodes/tokens if required by workload.
- [ ] Enforce max string/scalar bytes and numeric literal lengths.
- [ ] Enforce max array items/map properties/repeated fields.
- [ ] Enforce duplicate-key policies and parser consistency between gateway/app.
- [ ] For YAML, enforce alias/reference/cycle policies and safe graph traversal.
- [ ] For XML, reject unneeded DTDs/entities and cap expansion.
- [ ] For Java native streams, avoid on untrusted input; if legacy requires it, enforce filters/type allowlists and isolation.
- [ ] For Jackson, configure `StreamReadConstraints` on each route's actual `JsonFactory`.
- [ ] For .NET, configure `MaxDepth`/reader constraints prior to parsing.
- [ ] For Node, enforce body-limit middleware with zero raw `JSON.parse` bypasses.
- [ ] Never treat post-parse validation as a substitute for parser-level budgets.
- [ ] Enforce schema/DTO validation and type/range checks after parsing.
- [ ] Custom converters/hooks perform zero unintended I/O or unbounded work.
- [ ] Enforce authorization and budgets for post-parse business side effects.
- [ ] Streaming pipelines do not retain all items in memory.
- [ ] Enforce parse cancellation or terminable worker processes on timeout.
- [ ] Enforce memory/CPU limits and concurrent parser quotas per node/tenant.
- [ ] Queue retries enforce max attempts/DLQs; never infinitely retry poison messages.
- [ ] Error responses never reflect raw data/class names/stack traces.
- [ ] Logging/metrics are bounded, creating no high-cardinality labels from payloads.
- [ ] Positive control tests: small valid payloads succeed properly.
- [ ] Threshold +/-1 tests for byte/decompressed/depth/string/number/item/token limits.
- [ ] Tests verify parser invocation never occurs when preparse limits fail.
- [ ] Tests verify rejected inputs generate zero DB writes/emails/queue events.
- [ ] Tests verify queue retry/idempotency and multi-tenant fairness.
- [ ] Performance tests remain bounded without running bombs on shared hosts.
- [ ] Maintain regression tests across runtime, parser, proxy, and serializer upgrades.
- [ ] Maintain dashboards for parse errors, rejection latency, peak memory, and concurrency.

## 62. Connection to Other Injection Categories

Resource limits during deserialization illustrate how **low-trust data can force an interpreter to exhaust resources or bypass boundaries**, even when the parser executes no commands.

| Category | Sink/Parser | Core Mitigation |
|---|---|---|
| **Deserialization resource DoS** | JSON/YAML/XML/binary/native decoders | Byte/depth/node/reference/CPU limits, isolation |
| **Unsafe object deserialization** | Native object rehydration | Avoid untrusted native formats, type allowlists, privilege reduction |
| **XML entity expansion/XXE** | XML DTD/entity processors | Reject DTD, disable external resolution, expansion caps |
| **YAML alias amplification** | YAML graph construction | Alias/reference policies, graph limits |
| **Regex ReDoS** | Regex matchers/validators | Simplify ambiguous patterns, bounded input, engine policies |
| **SQL injection** | Database SQL parsers | Prepared statements/parameter binding |
| **NoSQL injection** | Query operator structures | Schema/DSL allowlists |
| **OS command/argument injection** | Shell/CLI parsers | Fixed executable/argv, operand validation |
| **LDAP/XPath injection** | LDAP/XML query grammars | Field binding, context-specific escaping |
| **Template injection/SSTI** | Template source compilers | Trusted templates, data binding |
| **XSS/HTML injection** | Browser/HTML interpreters | Contextual output encoding, safe DOM APIs |
| **Header/CRLF injection** | HTTP/email metadata grammars | Structured header APIs, field validation |
| **CSV formula injection** | Spreadsheet formula parsers | Formula-safe export policies |
| **Prompt injection** | LLM/agent/tool workflows | Instruction/data separation, authorized tools |

A JSON request can sit well below parser limits yet carry strings concatenated into SQL queries, HTML pages, or shell commands. **Deserialization limits protect only the processing budget; data still requires validation and per-sink encoding/binding downstream.**

## 63. Summary

**Resource limits during deserialization** ensure messages from low-trust sources cannot force services to spend **bytes, CPU, RAM, stack, references, or work counts** outside budget — before, during, or after turning serialized data into object graphs.

Three most critical principles:

1. **Limit at the right stage:** read bytes with a ceiling; decompress with an output ceiling; enforce parser depth/token/scalar/collection limits; cap business item counts and side effects. Post-parse checks cannot undo allocations that already occurred.
2. **Know the exact format and engine:** JSON, YAML aliases, XML entities, Protobuf/MessagePack, and Java/Python native serialization each have distinct amplification and privilege mechanisms; no single flag protects all cases.
3. **Bound the whole system:** timeouts must genuinely halt work, workers need CPU/memory quotas, concurrency and retries must be finite, logs must stay lightweight, and tests should use small fixtures confirming early rejection.

A solid pipeline does not merely return errors on abnormal input; it must **fail early enough, cheaply enough, cause zero side effects, and prevent denying service to other users**. This integrates resource limits cleanly into injection prevention and controlled deserialization design.

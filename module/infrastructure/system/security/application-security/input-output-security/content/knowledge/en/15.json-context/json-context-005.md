# Limiting Depth, Size, and Element Count

JSON is a popular data interchange format, yet valid JSON syntax does not automatically mean a payload is safe to process. A request can contain millions of small elements, deeply nested objects, huge strings, or structures that cause the parser and downstream processing steps to consume excessive CPU, memory, and I/O. If an application parses the entire payload before checking, resources may already be exhausted before validation runs.

Within the scope of SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, this lesson belongs to the **JSON context** chapter and focuses on limiting nesting depth, size, and element counts when receiving or producing JSON. The goal is to establish clear structural budgets at the boundary, halt processing before exceeding those budgets, maintain a consistent contract across gateways, parsers, business layers, and APIs, and prevent JSON data from causing resource exhaustion or discrepancies in how systems interpret the same payload.

## 1. Syntactically Valid JSON Can Still Exhaust Resources

JSON describes objects, arrays, strings, numbers, booleans, and null. The format itself sets no universal limit suited for every application regarding byte count, nesting depth, element count, or string length. Parsers and runtimes impose their own limits; some parsers materialize an entire object tree in memory, while streaming parsers can process token by token. Therefore, limits must be defined by the application per use case and enforced where early termination is possible.

Examples of payloads that may be syntactically valid yet unsafe:

- An array containing hundreds of thousands of identifiers, causing downstream validation and queries to execute too many operations.
- A deeply nested object, causing parsers or recursive traversal functions to overflow the call stack.
- A very long string, spiking memory usage during decoding, copying, normalization, logging, or serialization.
- An object with a huge number of keys, inflating hashing, allocation, and schema-checking costs.
- An array of many small objects; each individual object is valid, yet the total node count exceeds the budget.
- A small JSON payload compressed in HTTP or an archive that expands to a massive size upon decompression.
- A payload accepted at the gateway yet interpreted differently by downstream parsers or services regarding duplicate keys, encoding, or limits.

This is a resource-control and data-consistency issue. Verifying that JSON parses successfully only proves the syntax was accepted by the parser; it does not prove the request has an allowable size, complexity, or business meaning.

## 2. Defining a Multi-Dimensional JSON Budget

Do not rely on a single limit such as "max body 1 MB" to represent all risks. A payload small in bytes can still contain many tokens; a payload with few elements can hold a very long string. Define independent budgets for each dimension:

| Limit | Measurement | Purpose |
|---|---|---|
| Body bytes | Actual bytes received from transport | Bounds transmitted data and input memory. |
| Decoded bytes | Bytes after decompression or transport-layer decoding | Prevents small compressed payloads from expanding massively. |
| Nesting depth | Levels of nested objects/arrays | Prevents deep structures from overflowing stacks or inflating traversal cost. |
| Token count | Number of tokens read by the JSON parser | Bounds overall syntactic complexity. |
| Array length | Number of items in each array | Bounds local collection sizes. |
| Object properties | Number of key/value pairs in each object | Bounds field count of an individual object. |
| Total nodes | Total objects, arrays, and leaf values | Bounds the entire JSON tree. |
| Total properties | Total property count across all objects | Prevents many small objects from aggregating into an oversized structure. |
| String length | Length of each key and value in defined units | Prevents oversized individual fields. |
| Total string bytes | Total bytes across keys and string values | Bounds memory and text-processing cost. |
| Number length/range | Digit count and allowed numeric range | Prevents huge numbers, precision loss, or business overflow. |
| Processing budget | Time, CPU, memory, and downstream operations | Bounds actual post-parse execution cost. |

Thresholds must be chosen per feature. For example, a search endpoint may allow a shallow filter object with a few dozen keys; an import endpoint may need larger batches processed via streaming and quota-bounded jobs. Do not copy the same threshold to every endpoint without evaluating load and cost.

### 2.1. Local Limits vs. Global Limits

Local limits apply to each individual collection: each array has at most N items, and each object has at most M properties. Global limits apply to the entire payload: total nodes, total properties, total string bytes, and token count stay within budget.

Local limits alone are insufficient. A payload can contain many arrays, each below the threshold, yet total items far exceed expectations. Global limits alone are also insufficient: a single oversized array can create concentrated cost or trigger overly heavy batch queries. Combine both alongside body bytes and depth.

### 2.2. Defining Counting Units Explicitly

Specify clearly:

- Whether bytes are counted before or after decompression, and which encoding is required.
- Whether string length is measured in UTF-8 bytes, Unicode code points, or runtime code units.
- Whether depth counts root as 0 or 1; whether only objects/arrays increment depth.
- Whether token count includes delimiters, key names, and scalar tokens or only values.
- Whether node count counts objects, arrays, keys, and scalars separately.
- Whether array length counts null and duplicate items.

There is no universal node-counting convention. What matters is that the parser, validator, and monitoring layers share the same definition so thresholds are not interpreted inconsistently.

## 3. Bounding Bytes Before Full Parsing

Body limits must be enforced while receiving data, before the parser materializes the entire JSON structure. At the HTTP boundary:

1. Accept only content types supported by the endpoint, typically application/json or declared JSON media types.
2. Check Content-Length if present, yet still count actual bytes while reading the stream because the header may be absent or fail to reflect data modified by a proxy.
3. Stop reading and reject when the byte budget is exceeded.
4. Enforce timeouts and read-rate limits to defend against slow requests.
5. If the body is compressed, bound both compressed bytes and decoded bytes after decompression.

Content-Length is useful for early rejection, but it is not the sole proof of size. With chunked transfers or proxy pipelines, the application must track actual bytes read. If a gateway decompresses before the application, specify which layer is responsible for counting compressed and decoded sizes.

Do not read an unbounded body into a buffer and check its length afterward. The body reader should halt immediately once the budget is exceeded. Upon rejection, close or drain the connection following safe server behavior so resources are not held indefinitely.

## 4. Limiting Depth, Tokens, and Element Counts in the Parser

### 4.1. Nesting Depth

Depth is the number of object/array structural levels from the root to the current element. JSON can nest arrays inside objects, objects inside arrays, and so forth. Recursive parsers can consume call stack proportional to depth; non-recursive parsers still require memory for internal stacks and the resulting tree.

Set max depth according to the actual schema. A profile API might only need a few levels; a complex query filter might require more depth but must still have explicit limits and grammar. Reject structures exceeding depth before passing them to business logic. Do not raise depth limits merely to accept undesigned payloads.

### 4.2. Token Count

Token count bounds the total syntactic units the parser must process. A payload can have many tokens even when each array/object is small. For instance, an array of many objects with a few properties generates tokens scaling with item and field counts.

Streaming parsers typically provide token callbacks or iterators. You can increment a counter on each token read and stop when the threshold is exceeded. This controls parse cost better than parsing the whole payload first and counting the object tree afterward.

### 4.3. Array Length and Object Property Count

Verify the element count of each array and the property count of each object. If the parser offers collection-limit options, configure them in the parser. Otherwise, use a streaming parser to count before storing each element in a collection. With JSON.parse materializing complete objects, post-parse checks remain necessary for schemas, though they do not fully protect the parsing phase.

### 4.4. Total Nodes and Total Properties

A payload can have many small nested branches. Track total objects, arrays, scalars, and properties according to your system's definitions. Set max total nodes and max total properties to prevent splitting a payload into many small collections to bypass local limits.

## 5. Post-Parse Inspection Example

In some applications, the JSON body is parsed by the framework before the controller receives the object. In those cases, post-parse schema and structural checks remain necessary to keep oversized data out of the business layer. The TypeScript example below illustrates limits on arrays, objects, depth, nodes, properties, and strings:

~~~ts
type JsonLimits = {
  maxDepth: number;
  maxNodes: number;
  maxArrayItems: number;
  maxObjectProperties: number;
  maxTotalProperties: number;
  maxStringCodePoints: number;
};

function exceedsCodePointLimit(value: string, maximum: number): boolean {
  let count = 0;
  for (const codePoint of value) {
    count += 1;
    if (count > maximum) return true;
  }
  return false;
}

function enforceJsonLimits(root: unknown, limits: JsonLimits): void {
  const rootDepth =
    root !== null && typeof root === "object" ? 1 : 0;
  const stack: Array<{ value: unknown; depth: number }> = [
    { value: root, depth: rootDepth }
  ];
  let scheduledNodes = 1;
  let totalProperties = 0;

  function push(value: unknown, depth: number): void {
    if (scheduledNodes >= limits.maxNodes) {
      throw new RangeError("JSON has too many nodes");
    }
    scheduledNodes += 1;
    const isContainer = value !== null && typeof value === "object";
    stack.push({ value, depth: depth + (isContainer ? 1 : 0) });
  }

  while (stack.length > 0) {
    const current = stack.pop()!;
    if (current.depth > limits.maxDepth) {
      throw new RangeError("JSON is nested too deeply");
    }

    const value = current.value;
    if (typeof value === "string") {
      if (exceedsCodePointLimit(value, limits.maxStringCodePoints)) {
        throw new RangeError("String is too long");
      }
      continue;
    }

    if (Array.isArray(value)) {
      if (value.length > limits.maxArrayItems) {
        throw new RangeError("Array has too many elements");
      }
      for (let index = 0; index < value.length; index += 1) {
        push(value[index], current.depth);
      }
      continue;
    }

    if (value !== null && typeof value === "object") {
      let localProperties = 0;
      for (const key in value) {
        if (!Object.prototype.hasOwnProperty.call(value, key)) continue;
        const descriptor = Object.getOwnPropertyDescriptor(value, key);
        if (!descriptor || !descriptor.enumerable) continue;
        if (!Object.prototype.hasOwnProperty.call(descriptor, "value")) {
          throw new TypeError("Accessors are not allowed in JSON objects");
        }

        localProperties += 1;
        totalProperties += 1;
        if (
          localProperties > limits.maxObjectProperties ||
          totalProperties > limits.maxTotalProperties
        ) {
          throw new RangeError("JSON has too many properties");
        }
        if (exceedsCodePointLimit(key, limits.maxStringCodePoints)) {
          throw new RangeError("Key name is too long");
        }
        push(descriptor.value, current.depth);
      }
    }
  }
}
~~~

This is an example of checking a JSON-like object after parsing, not a streaming parser. The function counts code points via an iterator and stops as soon as the limit is exceeded without allocating an intermediate array. Depth in the example treats the root object/array as 1; scalars do not increase depth, while each nested object/array adds one level. The function assumes no circular references and avoids executing getters. Objects produced by JSON.parse do not contain getters defined by the JSON payload, though objects constructed by internal code may have custom accessors or prototypes.

Important: post-parse limits cannot prevent the parser from having already spent memory creating the object. If you need to protect the parser itself, use body limits and parsers supporting max depth/token/collection limits or a streaming parser. Post-parse checks act as an additional defense layer for schemas and business logic.

## 6. Streaming JSON Parsing for Large Payloads

A streaming parser reads data token-by-token or event-by-event instead of materializing the entire JSON tree. The application can track bytes, depth, tokens, array items, object properties, and string lengths while reading. Whenever any budget is exceeded, the parser halts and the request is rejected.

A streaming flow can operate as follows:

1. Receive the byte stream with a body limit and timeout.
2. Decode UTF-8 in strict mode per the contract.
3. Parser emits tokens: start object, key, scalar, start array, end array, end object.
4. Update depth, token count, item count, property count, and string bytes.
5. Validate schema at the corresponding position; stop immediately on malformed structure or limit violation.
6. Forward only valid records to the next processing step, with controlled batch size and transactions.

Streaming does not make a system automatically safe. If the application stores every read record in a large array, total memory still grows with the payload. If each token triggers a query or message, downstream cost can still blow past budgets. Combine backpressure, batch limits, concurrency limits, and quotas.

For endpoints that must process an entire object as an atomic unit, a streaming parser can still validate before committing; stage temporarily in a bounded buffer or staging area and then run the transaction. Do not trigger irreversible side effects before knowing the entire payload is valid if the contract requires all-or-nothing semantics.

## 7. Schema and Semantic Validation After Structural Limits

Size and depth limits only answer whether a payload stays within budget. Schema validation further checks:

- Only permitted keys are present; required and nullable fields are clearly distinguished.
- Each field type matches the contract; do not ambiguously coerce strings into numbers or booleans.
- Array items match types, value ranges, and uniqueness per policy.
- Nested objects have their own schemas and depth bounded to realistic structure.
- Numbers have digit limits, ranges, and precision bounds; prevent parsers or clients from losing precision on large numbers.
- Strings have valid encoding, length bounds, and explicit Unicode rules.
- Cross-field business relationships are checked in the business layer.

Do not use a JSON object directly as a database model or merge it into configuration objects. Use use-case-specific DTOs/schemas and explicitly map allowed fields. This reduces mass assignment and prevents out-of-contract keys from affecting internal properties.

## 8. Duplicate Keys and Parser Differentials

A JSON object is described as a set of member name/value pairs, yet when the same key appears multiple times, parsers may keep the first value, keep the last value, keep all, or reject. For example:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

If the gateway, signature verification layer, application parser, and downstream services handle duplicate keys differently, layers may make conflicting decisions on the same payload. This can cause validation bypasses, authorization discrepancies, or signature-verification errors.

For sensitive APIs, the clear policy is usually to reject duplicate object keys. Choose a parser or strict mode that can detect repeated keys; if the default parser does not support it, consider a streaming parser or pre-object validator. Do not assume JSON.parse throws an error on repeated keys; the common behavior is keeping the last occurrence.

Duplicate-key testing must pass through the same production pipeline: proxy/gateway, signature verification, body parser, and business service. If a system signs raw payloads, canonical JSON rules and duplicate-key handling must agree between signer and verifier.

## 9. UTF-8, Strings, and Numbers in JSON

### 9.1. Text Encoding

JSON exchanged over networks is typically encoded in UTF-8. The boundary must handle invalid byte sequences per an explicit policy; for sensitive APIs, reject malformed UTF-8 rather than silently substituting U+FFFD if replacement could alter identifiers or signed content. Bound strings in both bytes and the character unit specified by the contract; do not use a single metric for both payload memory and UI display.

### 9.2. String Length

Bound individual strings as well as total string bytes. A key is also a string and requires bounds. Even when using Unicode code point counts for the API contract, byte limits are still needed to control memory. When bounding display content, grapheme clusters may be needed at the presentation layer; that differs from parser limits.

### 9.3. Number Precision and Range

JSON numbers carry no integer/decimal type or precision/scale metadata. JavaScript clients typically parse numbers as IEEE 754 doubles, so large integers can lose precision. Bound digit counts and value ranges; for large IDs or exact monetary values, consider numeric strings in an invariant format or structures with explicit units/currencies. Do not allow NaN or Infinity in standard JSON; serializers and parsers must follow JSON syntax.

## 10. Compression, Decompression, and Expanding Payloads

A compressed body can be very small in transit yet produce massive data upon decompression. If a gateway or application automatically decompresses, limit both compressed and decoded sizes. Enforce timeouts, compression ratio or total output byte limits, and abort decompression as soon as the budget is exceeded.

Similarly, if JSON contains base64 data or a field representing compressed content, bound both encoded length and decoded length. Do not trust that a small base64 string or a single archive entry will always remain a safe size after decoding. Avoid decoding or decompressing everything into memory when streaming through a byte counter is possible.

## 11. Bounding Post-Parse Cost

A JSON payload with 100 items can trigger 100 queries, 100 messages, or 100 external API calls. Parser budgets must connect to business budgets:

- Use batch queries to prevent N+1 queries.
- Limit the number of records created or updated in a single use case.
- Set concurrency limits for external service calls.
- Use pagination or quota-controlled background jobs for large lists.
- Apply rate limits per actor, API key, or tenant.
- Set timeouts and cancellation for processing tasks.
- Enforce authorization on each object or set of objects per policy.

Do not offload an oversized payload into hundreds of background jobs without bounding queue depth, worker concurrency, and quotas. Moving work asynchronously does not eliminate resource exhaustion risk; it merely shifts the budget to another component.

### 11.1. Limiting Output JSON

Limits must apply to responses as well. A query returning hundreds of thousands of records, an ORM object with deeply nested relations, or a huge text field can cause the serializer to build massive responses and exhaust memory. You should:

- Use response DTOs/projections containing only needed fields; do not directly serialize entire internal objects or relation graphs.
- Paginate and cap page size server-side; do not let clients request unbounded page sizes.
- Limit item counts, depth, and string lengths before serializing.
- If streaming serialization, count output bytes and stop at budget; apply backpressure and timeouts.
- Define error handling when an error occurs after a response stream has started, since a truncated JSON document will no longer parse.

For large data streams, consider pagination, export jobs, or record-oriented formats such as NDJSON if the API contract permits. Do not change response formats arbitrarily, as clients need to know how to read each record and handle errors/partial output. Avoid serializing object graphs with circular references or uncontrolled lazy loading; explicitly select data to return and limit queries right at the database.

## 12. Error Responses and Logging

Categorizing errors helps clients and operations understand what occurred:

- Body exceeds byte limit: may return 413 per the API contract.
- Malformed JSON syntax, invalid UTF-8, or forbidden duplicate keys: return an invalid-request error.
- Depth, token, array, or property count exceeds limits: return a structural or validation error per API conventions.
- Valid schema but unauthorized action: return an appropriate business or authorization error.

Messages must not expose stack traces, internal parser names, filesystem paths, or the entire payload. You can return a stable error code and a concise description such as "Payload exceeds structural limits". Diagnostic details are logged in a controlled manner.

Logs should record endpoint/use case, correlation ID, verified actor if present, limit category, configured threshold, observed count, and processing outcome. Do not log full JSON payloads that could contain tokens, passwords, personal data, or secrets. Limit log entry sizes and rate-limit repeated error logs to avoid turning logging into another resource exhaustion vector.

When rejecting a payload, ensure no side effects occurred outside the contract. If processing batches partially, explicitly define atomicity, per-item outcomes, and safe retry semantics. Do not return a generic error after partially writing data without reconciliation mechanisms.

## 13. Testing JSON Limits

Tests should cover values just below, equal to, and just above each threshold. Test both local and global structures:

| Category | Test case | Expected outcome |
|---|---|---|
| Body bytes | Body under max, at max, and one byte over max. | Counts actual bytes; stops reading when exceeded. |
| Decoded bytes | Small compressed body expanding past threshold. | Rejected on decoded size; does not expand fully into memory. |
| Depth | Structure at max depth and one level deeper. | Parser stops safely; no stack overflow. |
| Token count | Many small scalars or key/value pairs. | Total tokens do not exceed budget. |
| Array length | Empty array, max - 1, max, max + 1 items. | Min/max policy enforced accurately. |
| Object properties | Object with key count at and over threshold. | Rejected when local limit exceeded. |
| Total nodes/properties | Many small branches summing past global threshold. | Rejected even though each branch alone is valid. |
| String length | Long keys/values measured in bytes and code points. | Each unit verified per contract. |
| Numeric input | Numbers with many digits, large values, exponents, and boundary values. | No precision loss; out-of-range rejected. |
| Duplicate keys | Same key appearing multiple times at nested positions. | Rejected or handled under one consistent policy. |
| Encoding | Malformed UTF-8 and Unicode edge cases. | Rejected or handled per contract without silent alteration. |
| Streaming | Parser stops mid-stream when token/depth exceeds limit. | Does not read or materialize remainder; no side effects. |
| Downstream cost | Each item triggers a query/job/API call. | Batching, concurrency, quotas, and timeouts enforced. |
| Repeated requests | Many max-sized requests back-to-back. | Rate limits and quotas protect service capacity. |
| Failure atomicity | Item fails mid-batch or before commit. | No out-of-contract partial updates. |

Beyond unit tests for schemas, integration tests with real body readers, parsers, proxies/gateways, and database drivers are necessary. Measure CPU, memory, and processing time on near-threshold payloads to validate chosen thresholds. Test HTTP, webhooks, message queues, imports, and internal tools if they invoke the same use case.

## 14. Design and Review Checklist

1. Does the endpoint enforce a body byte limit and count actual bytes while reading the stream?
2. If compression is enabled, are both compressed size and decoded size bounded?
3. Does the parser limit depth, token count, array length, property count, and string length?
4. Are total nodes, total properties, and total string bytes bounded to prevent many small branches from accumulating?
5. Are counting units for bytes, code points, depth, tokens, and nodes clearly defined?
6. Can the parser stop early when thresholds are exceeded, or does the application only check after parsing everything?
7. Are duplicate object keys rejected or handled consistently across gateway, parser, and service?
8. Does the schema enforce a field allowlist, check types/ranges, and prevent mass assignment?
9. Are there clear policies for number precision, Unicode, and malformed UTF-8?
10. Does element count create downstream costs; are batching, concurrency, rate limits, quotas, and timeouts appropriate?
11. Do errors respond safely, are logs bounded, and do failed requests avoid unintended side effects?
12. Do tests cover max - 1/max/max + 1 boundaries, nesting, tokens, duplicate keys, compression, and repeated requests?

A safe JSON context requires explicit budgets for bytes, depth, tokens, arrays, objects, strings, and total structure. Enforce limits as early as possible in the body reader and parser; then validate schemas, permissions, and business rules before causing side effects. When every layer uses the same definitions and boundary tests are in place, even a syntactically valid JSON payload stays within a processing budget the application can control.

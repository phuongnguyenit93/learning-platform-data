# Limiting JSON Depth and Nested Structures

## Objectives

JSON is a ubiquitous data interchange format, yet a syntactically valid JSON document can still cause harm if its structure is overly deep, contains too many elements, or holds massive nested branches. Parsers, schema validators, and business logic can consume excessive memory, CPU, or call stack when processing these structures. Therefore, JSON input controls must limit structural depth and size during ingestion before data triggers expensive processing steps.

After this lesson, you will be able to:

- Explain the risks of deeply nested JSON and oversized nested structures.
- Clearly define how depth is counted and set appropriate limits for each structure type.
- Combine byte limits, depth limits, node counts, element counts, and string size limits.
- Enforce limits directly in the parser or data reading stream, not only after parsing finishes.
- Test boundary structures and design safe error responses.

## 1. Why Deeply Nested JSON Is a Risk

JSON allows objects and arrays to contain other values, including other objects or arrays. A request can nest many levels even when total bytes are small. For example:

```json
{
  "profile": {
    "preferences": {
      "notifications": {
        "email": {
          "enabled": true
        }
      }
    }
  }
}
```

This is a small, readable structure. However, an input with thousands of nesting levels can push a recursive parser or processing function past stack limits, causing errors or crashing the process. Structures with many branches and elements can create memory pressure, making validation, object mapping, logging, or database persistence resource-intensive.

Common risks:

| Input Pattern | Potential Consequence |
| --- | --- |
| Very deeply nested objects/arrays | Stack overflow, parser failure, errors during recursive traversal |
| Arrays with vast numbers of elements | Increased memory, query counts, or business operations |
| Objects with vast numbers of properties | Increased parsing, validation, lookup, and serialization cost |
| Many nested branches, each holding many elements | Rapid node count explosion, increasing processing time |
| Large strings inside the structure | Increased memory footprint and copy/logging overhead |
| Compressed JSON with very high decompression ratio | Decompressed data is vastly larger than data sent over the network |

Valid JSON does not mean a safe request. Schema-based type and field checks are necessary, but the application must also enforce a resource budget for the entire structure.

## 2. What Is JSON Depth?

Depth describes the number of nested object/array levels from the root to a value. A consistent counting rule must be specified because libraries may define or report depth differently.

For example, if the convention sets the root object or array at depth 1:

```json
{
  "account": {
    "settings": {
      "theme": "dark"
    }
  }
}
```

- The root object is at depth 1.
- The `account` object is at depth 2.
- The `settings` object is at depth 3.
- The `theme` value resides inside an object at depth 3.

Under this convention, the maximum depth of the structure is 3. Some parsers count container transitions or treat leaf values differently; therefore, internal contracts must state the rule explicitly, and parser configurations must be verified with corresponding tests.

Depth is not element count. An object with 5 properties at the same level may have depth 1, yet still needs a property count limit. Conversely, a chain of objects each having only one property can reach high depth despite having few total properties. Thus, both depth and node count must be limited.

## 3. Setting Limits for Nested Structures

### 3.1. Determine Budgets Based on Actual Structure

There is no single `maxDepth` value suitable for every API. An endpoint receiving a user profile may need only a few levels; an endpoint importing dynamic forms or hierarchical trees may need deeper nesting. Base limits on the schema and actual requirements, choosing the smallest limit that still satisfies functionality.

A JSON contract should consider the following limits:

| Limit | Measurement | Purpose |
| --- | --- | --- |
| Request bytes | Total bytes received | Limit the amount of data accepted |
| Decompressed bytes | Total bytes after decompression | Prevent compressed data from ballooning in memory |
| Max depth | Number of nested object/array levels | Prevent overly deep structures |
| Max total nodes | Total objects, arrays, and values in the tree | Cap overall structural size |
| Max properties | Number of properties in a single object | Prevent overly wide objects |
| Max items | Number of elements in a single array | Bound collections |
| Max string bytes | Byte size of each individual string | Bound individual text fields |
| Max aggregate string bytes | Total bytes across all strings | Cap total memory allocated to text |

For instance, an endpoint could specify a maximum request of 1 MiB, max depth 12, no more than 5,000 nodes, max 100 properties per object, and max 500 items per array. These are illustrative values only; actual numbers must be measured and tuned according to schema, system load, and resource budgets.

### 3.2. Multi-Layer Limits

A limit at the API layer does not automatically protect every processing component. Enforce budgets at all relevant boundaries:

- **Gateway/web server:** limit request size, read duration, and supported content encodings.
- **Body reader:** count actual bytes received, including when requests use chunked transfer without a reliable `Content-Length`.
- **Decompression:** limit both decompressed size and expansion ratio; never decompress the entire payload into memory before checking.
- **JSON parser:** configure depth limits, token/string lengths, or any limits supported by the parser.
- **Schema validator:** limit element counts, property counts, types, and nesting per the endpoint contract.
- **Business logic:** limit operations, queries, and external service calls triggered by the data.
- **Serializer/response:** limit output size and depth to avoid failures when serializing internal or stored data.

If a parser lacks a depth-limit option, consider switching to a parser that supports limits, a streaming parser, or a reader capable of aborting early when the budget is exceeded. Do not wait until the entire object has been constructed in memory before checking depth.

## 4. Checking During and After Parsing

### 4.1. Prefer Limits Directly in the Parser

When the parser supports `maxDepth` or an equivalent option, configure it according to the endpoint's contract. When the parser encounters a container exceeding the allowed depth, halt processing and return a validation error. Check the library's documentation to understand exactly how it counts depth and whether the limit applies to both objects and arrays.

Post-parse checks remain useful for enforcing schema-level limits, but they have a limitation: the parser must already read and construct the structure before the application traverses it. If the input has already exhausted the stack or memory during parsing, subsequent checks cannot protect the parser.

### 4.2. Bounded Structural Traversal

If additional checks are needed for node count, property count, or total string bytes, you can traverse the JSON tree post-parse. Prefer iterative traversal with an application-managed stack, stopping immediately when any budget is exceeded. This avoids unbounded recursion inside the validator itself.

Illustrative pseudocode:

```text
limits = {
    maxDepth: 12,
    maxNodes: 5000,
    maxPropertiesPerObject: 100,
    maxItemsPerArray: 500,
    maxStringBytes: 16384
}

stack = [(root, 0)]  # parent container depth; root container becomes depth 1
nodeCount = 0

while stack is not empty:
    (value, parentDepth) = stack.pop()
    nodeCount += 1

    if nodeCount > limits.maxNodes:
        reject("json_too_many_nodes")

    if value is object:
        depth = parentDepth + 1
        if depth > limits.maxDepth:
            reject("json_too_deep")
        if value.propertyCount > limits.maxPropertiesPerObject:
            reject("too_many_properties")
        for each child in value.values:
            stack.push((child, depth))

    else if value is array:
        depth = parentDepth + 1
        if depth > limits.maxDepth:
            reject("json_too_deep")
        if value.itemCount > limits.maxItemsPerArray:
            reject("too_many_items")
        for each child in value:
            stack.push((child, depth))

    else if value is string:
        if utf8ByteLength(value) > limits.maxStringBytes:
            reject("string_too_large")
```

This is pseudocode; real implementations must precisely define `nodeCount` calculation, root depth, string byte counting, and handling of null/number/boolean values. If total bytes across all strings must be capped, accumulate them and check the aggregate budget in addition to per-string limits.

### 4.3. Avoid Unbounded Recursion

JSON processing functions are often written to call themselves recursively for each child object or array. While easy to read, this can exceed stack limits on deeply nested data. If maximum structural depth is guaranteed to be small and already bounded by the parser, recursion may be acceptable; otherwise, use a loop with an explicit stack, or enforce depth limits before calling recursive logic.

Apply the same principle to downstream steps such as object mapping, authorization checks, DTO conversion, tree computation, and serialization. A safe parser does not guarantee that subsequent business functions can handle deep structures.

## 5. JSON Schema and Depth Limits

JSON Schema is useful for describing types, required fields, property counts, and element counts. For example:

```json
{
  "type": "object",
  "maxProperties": 20,
  "properties": {
    "children": {
      "type": "array",
      "maxItems": 100,
      "items": {
        "type": "object",
        "maxProperties": 10
      }
    }
  }
}
```

Keywords like `maxProperties` and `maxItems` limit object and array width where applied. They do not establish a universal depth limit across arbitrary JSON. If a schema uses `$ref`, `$defs`, or recursive structures, schema repetition does not automatically limit nesting depth in the input data.

Therefore, combine JSON Schema with parser limits or a dedicated structural checker. Never assume that a valid schema or a passing validator means the document stays within the system's resource budget.

## 6. Caution with Recursive Structures and Data Models

Some APIs accept hierarchical trees such as categories, organization charts, folders, or form responses. Each node can contain a list of children, creating a naturally recursive structure. Clearly specify:

- Maximum depth of the tree.
- Maximum children per node.
- Maximum total nodes across the entire tree.
- Maximum size of data at each node.
- Whether circular references are allowed or only acyclic trees are represented.

Plain JSON lacks native object references found in some graph formats, but applications may use IDs in fields to reference one another. When constructing a graph from IDs, detect cycles if business logic requires a tree structure. Also avoid infinite traversal loops when reference data forms a cycle.

Never automatically deserialize arbitrary JSON data into class types or objects based on client-supplied type names. Use explicit schemas and application-allowed DTO types. This prevents incoming data from controlling object instantiation mechanisms or triggering unintended logic.

## 7. Decompression and Effective Size Limits

If an API accepts `gzip` or another content encoding, the size transmitted over the network can be much smaller than the decompressed data. Checking `Content-Length` alone does not bound the memory the parser will use.

Count bytes in the decompressed stream and abort when the limit is exceeded. You can also limit the ratio between decompressed bytes and compressed bytes, decompression duration, and processing layers. Do not read all compressed data into memory before decompressing, and do not allow a single request to hold resources indefinitely.

After reading the body, the parser still needs depth and structural limits. A small payload can contain many deeply nested brackets; a large payload can contain a very wide array. Byte limits and structural limits protect against different kinds of cost.

## 8. Error Responses and Operational Observability

When limits are exceeded, stop processing and return an understandable client error, such as `request_too_large`, `json_too_deep`, `json_too_many_nodes`, or `too_many_items`. HTTP `413` may be used for payloads exceeding request size limits and HTTP `400` for invalid JSON or contract structural violations; specific status codes must align with API conventions.

Messages must not contain stack traces, full JSON payloads, or internal parser details. Logs should record the error code, endpoint, request ID, violated limit, and relevant measurements. Avoid logging raw untrusted payloads because payloads can be huge, contain sensitive data, or include control characters.

Monitor limit-violation counts, maximum observed depth, decompressed bytes, parse duration, and error rates. Metrics help tune limits against real traffic while identifying abusive behavior. Never raise limits merely to mask design flaws or an endpoint doing excessive work.

## 9. Contract Example for a Category Tree API

Suppose an endpoint accepts a category tree with at most 6 levels, at most 30 child nodes per node, at most 1,000 nodes total, and node names up to 120 code points. The contract might state:

```text
request:
  maxBytes: 512 KiB
  maxDecompressedBytes: 2 MiB
  maxDepth: 6
  maxTotalNodes: 1000

node:
  type: object
  required: ["name"]
  maxProperties: 3
  name:
    type: string
    minLength: 1
    maxLength: 120
  children:
    type: array
    maxItems: 30
```

This is a contract description, not complete JSON Schema syntax. `maxDepth` and `maxTotalNodes` must be enforced by parser configuration or an additional structural checker. During processing, the server must verify the total node count across the entire tree, not just the child count of each individual node. If each node can have 30 children, multiple levels can produce vastly more than 30 nodes.

## 10. Boundary Value Testing

Build a test suite covering valid data and limit-exceeding cases:

| Category | Test Case | Expected Result |
| --- | --- | --- |
| Depth | Depth `max - 1`, exact `max`, `max + 1` | Accepted within limit; rejected above limit |
| Root | Root is object, array, or scalar per contract | Only API-allowed root types accepted |
| Width | Object with exact `maxProperties` and one extra property | Overly wide object rejected |
| Array | Empty array, exact `maxItems`, `maxItems + 1` | Min/max enforced per schema |
| Total nodes | Many small branches whose total nodes exceed limit | Stops when overall budget is exceeded |
| String | String at exact byte limit and one byte over | Oversized string rejected |
| Decompression | Compressed payload whose decompressed size exceeds limit | Halts decompression before exceeding budget |
| Malformed JSON | Missing closing brace, invalid token, or bad syntax | Safely rejected without further processing |
| Recursion | Reference tree forming a cycle in the app model | Cycle detected or rejected per contract |
| Concurrency/load | Many large requests simultaneously | System stays within CPU, memory, and time budgets |

Verify that the parser stops early when exceeding limits and releases resources after errors. Also test post-parse steps like validators, mappers, loggers, and serializers. A request properly rejected by the parser can still cause failures if exception-handling code tries to serialize or log the entire payload.

## 11. Implementation Review Checklist

- Has the API specified allowed root types, maximum depth, and how depth is counted?
- Are total request bytes and decompressed bytes limited?
- Does the parser stop before constructing structures exceeding allowed depth or size?
- Are node counts, property counts, element counts, and string sizes limited?
- Do the schema validator and business logic share the same structural budgets?
- Do tree traversal functions avoid unbounded recursion?
- Are cycles detected when the application builds graphs from reference IDs?
- Are database operations, external service calls, and processing times triggered by the request bounded?
- Are errors returned concisely and logged safely without recording the full raw payload?
- Does the test suite cover `max`/`max+1` depth, wide structures, high total nodes, compressed data, and concurrent load?

JSON depth and nested structure limits must be enforced from data reading through subsequent processing steps. Combining byte limits, depth limits, node counts, element counts, and work budgets enables applications to process untrusted data within predictable resource bounds.

# JSON parser limits: safe JSON processing boundaries in frameworks

## 1. What are JSON parser limits?

**JSON parser limits** are the set of constraints on **size, depth, element counts, token lengths, time, and resources** enforced when a system ingests and interprets JSON. Their purpose is to ensure data from less-trusted sources cannot force the application into unbounded resource consumption, violate the data contract, or slip into downstream interpreters as control structures.

Within the **Framework operations** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, setting JSON parser limits is a **defense-in-depth** measure for JSON-accepting APIs alongside **typed schema validation, parameterization, output encoding, and authorization**. The module studies injection when untrusted data is interpreted as commands, queries, or executable syntax—covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection. JSON may simply be a **data carrier**; it turns dangerous when an object, key, or string subsequently serves as query syntax, template source, commands, or instructions.

A common mistake is setting only a `Content-Length` cap or `maxDepth` and declaring the API safe. A JSON document can be:

- **Small yet very deep**, driving recursive parsing/validation/traversal.
- **Shallow yet very wide**, creating vast object/array entries and exhausting RAM.
- Containing **one huge string or number token**, forcing expensive parser allocations.
- Carried inside a **compressed** HTTP body with a small wire size yet huge decompressed size.
- Valid under JSON grammar yet **invalid in schema, unauthorized, or carrying dynamic query operators**.
- Decoded repeatedly across gateway, framework, service, and database adapter with **differing interpretations**.
- Triggering heavy **DB fan-out, batch side effects, logging, or serialization** even when parsing succeeds.

> **Principle:** Limits must apply **before and during** resource consumption, and must continue to be enforced **post-parse by schema/business rules**. No single `maxJsonSize` value adequately protects every JSON processing path.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Construct a **limit budget** covering raw bytes, decompressed bytes, depth, nodes, width, strings, keys, numbers, and processing time.
2. Distinguish **HTTP ingress limits**, **JSON parser limits**, **schema limits**, and **business/query budgets**.
3. Identify which limits **prevent pre-parse costs** and which can only be checked **post-parse**.
4. Configure or inspect popular frameworks: **Express/Node.js, Python/Flask/FastAPI, Java/Jackson/Spring, .NET, Go, and PHP**.
5. Distinguish **JSON syntax**, media types, charsets, duplicate keys, numeric precision, and parser differentials.
6. Block nested JSON from serving as **NoSQL operators, mass assignment, or resource-intensive query ASTs**.
7. Write test oracles measuring **status, side effects, resource usage, and error disclosure** rather than checking only for HTTP 500.
8. Design metrics, alerts, rollouts, exception policies, and regression tests for parser limits.
9. Locate **hidden parsing paths** in middleware, queues, log collectors, and dependencies.
10. Explain why limits are **defense in depth**, never replacing parameterization, authentication/authorization, or output encoding.

## 2. Trust boundaries and the JSON execution pipeline

~~~mermaid
flowchart TD
    A["Client / webhook / partner JSON"] --> B["Ingress: request bytes, rate, media type"]
    B --> C{"Content-Encoding?"}
    C --> D["Bounded decompression or reject"]
    D --> E["JSON tokenizer/parser: syntax, token/depth limits"]
    E --> F["Schema / DTO: types, keys, arrays, ranges"]
    F --> G["Actor/resource authorization"]
    G --> H{"Downstream consumer"}
    H --> I["Typed SQL/NoSQL query builder"]
    H --> J["Business action / batch / worker"]
    H --> K["Template / HTML / API response"]
    I --> L["DB/resource budgets"]
    J --> L
    K --> M["Output/serialization budgets"]
    B -. "limit exceeded" .-> R["Safe reject; no side effects"]
    D -. "limit exceeded" .-> R
    E -. "limit exceeded" .-> R
    F -. "limit exceeded" .-> R
~~~

### 2.1. Why divide across multiple layers?

A reverse proxy can cap **HTTP body length** without knowing JSON structure. A parser can cap nesting depth without knowing **whether the user may edit `role`**. A schema can cap `items` at 100 without knowing each item triggers **10 DB queries or 5 network calls**. Each layer needs a **measurable budget**.

### 2.2. Less-trusted sources

- HTTP JSON APIs and GraphQL-over-HTTP JSON envelopes.
- JSON inside a form field, multipart upload, or WebSocket message.
- Webhooks and third-party API responses fetched by the app.
- Queue/Kafka jobs containing JSON initiated by users/partners.
- JSON stored in databases, Redis, or object storage and deserialized later.
- JSON inside import files, ZIP packages, test fixtures, or serialized logs.
- JSON generated by LLMs/tools and passed to command handlers.

**Reading from an internal service or database does not make data inherently trusted.** Untrusted values can be **stored and re-parsed** inside a higher-privilege worker.

### 2.3. Affected resources

| Resource | Consumption path | Risk |
| --- | --- | --- |
| Network | Wire upload/decompression | Bandwidth, memory, slow-body saturation. |
| CPU | Unicode decoding, tokenizing, numeric parsing | Long tokens, repeated work, request storms. |
| Heap | Tree building, DTO mapping, JSON copies | Large strings, many nodes, buffering. |
| Stack | Recursive parser/validator/serializer | Deeply nested arrays/objects. |
| DB | Nested filters, joins, batch operations | Query-cost amplification, unauthorized scope. |
| Worker pool | Validation, retries, queue processing | Concurrency exhaustion, retry storms. |
| Logs/APM | Dumping raw bodies/error context | PII leakage, high cardinality, storage exhaustion. |
| Response | Serialization/HTML rendering | Huge outputs, cache errors, secondary injection. |

## 3. Classification table of limits by enforcement timing

| Limit | Best enforcement point | Misconceptions to avoid |
| --- | --- | --- |
| **Wire body bytes** | Edge/load balancer/web server before buffering. | Not equal to decompressed bytes. |
| **Decoded/decompressed body bytes** | Bounded streaming decoder before JSON parse. | Never trust client-declared `Content-Length` alone. |
| **Character/UTF-8 policy** | Decoder/parser per media type. | Bytes differ from Unicode scalar/code-unit counts. |
| **Nesting depth** | Streaming JSON parser/tokenizer if supported. | Post-parse depth check does not protect the parser beforehand. |
| **Max string/number token** | Tokenizer/parser with built-in constraints. | Small total body does not replace token constraints under heavy load. |
| **Object key/array width** | Streaming parser or DTO/schema traversal. | Depth caps do not restrict width. |
| **Total nodes/fields** | Parser token budget or bounded traversal. | A million nodes can still sit at depth 2. |
| **Schema field/range/enum** | Typed schema validator. | Valid JSON syntax is not business-valid. |
| **Operation/query cost** | Query builder, service layer, DB. | JSON size limits do not stop N+1 queries. |
| **Total work/time** | Worker deadline + cancellation + quotas. | HTTP timeouts do not always halt workers. |
| **Response bytes** | Renderer/serializer/proxy. | Tiny inputs can produce huge outputs. |
| **Per-actor throughput** | Gateway/rate limiter/queue. | Per-request caps do not stop request floods. |

### 3.1. Budgets must cover the full lifecycle

~~~text
wire bytes → decoded bytes → parser tokens → validated DTO
          → business actions → database/network work
          → response bytes → logging / APM
~~~

Capping only the middle leaves the system exposed to **decompression bombs**, **query fan-out**, or **response amplification**. Budgets need not share identical thresholds or units.

### 3.2. Failure mode mapping

- `413 Payload Too Large`: body exceeds request size contract.
- `400 Bad Request`: malformed JSON or appropriate HTTP/media-type parse error.
- `415 Unsupported Media Type`: unsupported Content-Type/Content-Encoding per API.
- `422 Unprocessable Content`: syntactically valid JSON violating types/schema/business contract where the API uses this code.
- `429 Too Many Requests`: request rate/quota exceeded.
- `503 Service Unavailable` or appropriate error: genuine service overload; never turn every invalid input into 503.

**Exact HTTP status codes are API contracts**, not universal hardcoded constants. What matters is controlled rejection, zero internal parser leakage, and **zero unintended side effects**.

## 4. Raw bytes, decoded bytes, and characters are not the same number

### 4.1. Content-Length is not an infallible oracle

HTTP `Content-Length` describes body size in one specific transfer form. The header may be missing, wrong, or subject to different transport semantics; never use it as sole proof. The server must **count actual bytes read** and handle request framing via a secure HTTP implementation.

### 4.2. Compressed request bodies

~~~text
Content-Encoding: gzip
compressed body:      2 KiB
decompressed JSON:  200 KiB
parser allocations: potentially more
~~~

Numbers are illustrative, not a specific payload's compression ratio. If the edge caps only **compressed input bytes** while the framework auto-decompresses afterward, the post-decompression budget can be blown. Either **reject compressed requests when unnecessary**, or bound **compressed bytes + decompressed bytes + decompression time/ratio** inside a controlled pipeline.

### 4.3. Every copy multiplies peak memory

~~~text
request buffer
 + inflated buffer
 + decoded string
 + parsed object graph
 + validated DTO copy
 + serialized log/error body
~~~

A 64 KiB request **is not guaranteed** to consume only 64 KiB of heap; allocations/GC pressure can be much larger across representations. Pick thresholds from **profiling and concurrency**, not wire size as a RAM estimate.

### 4.4. UTF-8 and Unicode code points

`"café"` has differing UTF-8 byte counts vs character counts depending on representation; JavaScript string `length` counts UTF-16 code units, Python `len` counts code points, and Go `len(string)` counts bytes. If a contract states **maximum 100 characters**, specify **bytes, Unicode scalars, grapheme clusters, or code units**, and use the matching validator. Parser limits and business UI length limits may use different units.

### 4.5. Never decode repeatedly in a loop

A JSON string containing `"\\u003c"` in raw text undergoes one **JSON escape decoding** pass in the parser; if code then runs HTML decoding or URL decoding regardless of context, data can shift meaning. Limits and validation must bind to the **representation stage**. Never loop “decode until unchanged” and call that a sanitizer.

## 5. Nesting depth limits

JSON allows nested objects and arrays. A tiny-byte document can still cause **deep recursion** inside parsers, mappers, validators, renderers, or generic tree traversals.

### 5.1. Depth must be defined clearly

~~~json
{
  "a": {
    "b": [
      {
        "c": 1
      }
    ]
  }
}
~~~

If the root object counts as depth 1, two inner objects plus an array can exceed tight limits. **Libraries do not necessarily count depth identically**; inspect version semantics and test boundaries `N-1, N, N+1`.

### 5.2. Enforce both pre-parse and post-parse

- **Parser-level max depth**: stronger defense because it aborts as token nesting crosses the limit.
- **Schema-level max depth**: needed when contracts allow recursive structures or arbitrary JSON fields.
- **Business operation depth**: e.g., a filter tree may permit at most two AND/OR groups even if the parser allows depth 32.

### 5.3. Thresholds are not “higher is better”

A profile update endpoint with a fixed 3-level object has no reason to accept depth 1,000. A document-tree import endpoint may need deeper nesting, yet must have its own **dedicated budget and worker isolation**. Pick thresholds from **valid data, peak workload, parser behavior, and risk**, then test compatibility.

### 5.4. Post-parse limits have a blind spot

~~~text
parse(raw)  -> parsed tree already allocated
checkDepth(tree) -> reject
~~~

Even when the schema rejects properly, **parsing cost has already been paid**. For small bodies under hard byte caps, post-checks may suffice as an extra layer; for larger inputs, prefer parsers/tokenizers enforcing **depth before building the full tree**.

## 6. Width, node counts, and array/object lengths

### 6.1. Depth 2 can still be huge

~~~json
{
  "ids": [1, 2, 3, 4, 5]
}
~~~

This example is tiny; in practice an array can hold vast numbers of items at constant depth. If each element triggers a DB lookup, **`maxDepth` does not stop batch fan-out**.

### 6.2. Measure across multiple dimensions

- `maxArrayItems` per array.
- `maxObjectMembers` per object.
- `maxTotalNodes` across the whole tree.
- `maxTotalKeys` or total key bytes.
- `maxDistinctItems` when operations require unique IDs.
- `maxBatchOperations` and `maxRowsAffected` in the business layer.

### 6.3. Differences that must be tested

A 100-item array may be valid for bulk import yet **invalid** for `filter.roles` capped at 3 values. Limits must be **schema-path-specific** in addition to global budgets.

### 6.4. Duplicates and array amplification

A request may repeat the same ID or object thousands of times; deduplication reduces duplicate side effects yet **does not replace raw size, count, and per-actor rate controls**. Never deduplicate silently and ignore a client sending 100,000 out-of-contract items.

## 7. String and property-name limits

### 7.1. One long string token is a resource attack vector

~~~json
{
  "message": "Một chuỗi rất dài"
}
~~~

A single `message` field can span megabytes while the tree has just two nodes. The parser still reads/decodes escaped contents; serializers/loggers may copy the string again.

### 7.2. Distinguish three threshold types

1. **Tokenizer max string token length:** protects the parse stage where supported by the parser.
2. **Business field length:** `displayName` max 80 chars, `comment` max 2,000 chars.
3. **Total string bytes/chars:** prevents many modest strings aggregating into huge content.

### 7.3. Object property names are input too

Very long keys or complex Unicode keys consume hashing/lookup memory and inflate log cardinality if emitted as labels. For fixed DTOs, **reject unknown properties** and cap key lengths. For dynamic dictionaries, limit **key count, key length, allowed grammar, and value types**.

### 7.4. Unicode escapes and decoded length

Raw `"\\u0061"` and decoded `"a"` differ in byte length. Never assume small raw body/byte counts equal decoded character counts. Some engines apply token-length limits after decoding; test **exactly what your library version measures**.

### 7.5. Error responses must not echo long fields

On validation failure, never return `"invalid value: ..."` with the full string or serialize the raw object into stacks/logs. Emit a **validated field path code, reason code, request ID, and bounded metadata**; avoid **response amplification and data leakage** in error handlers.

## 8. JSON numbers, precision, and token length

### 8.1. JSON number grammar differs from runtime numeric types

~~~json
{
  "quantity": 12,
  "price": 12.5,
  "estimate": 1e6
}
~~~

JSON grammar permits integers/fractions/exponents, yet **applications** often accept only small positive integers. One parser uses IEEE-754 `Number`, another 64-bit integers, and another arbitrary precision: identical bytes can be handled differently.

### 8.2. Overlong number tokens

A digit sequence thousands of characters long can make parsers/arbitrary-precision converters burn CPU/RAM. Configure `maxNumberLength` if supported. Additionally, enforce **raw body limits, per-field numeric types/ranges, and fixed decimal precision**.

### 8.3. Numeric coercion and security

- `true` must not count as 1 when a field requires an integer.
- `"100"` must not silently become an integer if the contract enforces strict types.
- `1.9` must not truncate to 1 to pass a check.
- Large numeric IDs lose precision in JavaScript.
- `-0` may serialize differently across runtimes.
- `1e100` may fall outside business ranges even though JSON syntax is valid.

### 8.4. Nonstandard literals

`NaN`, `Infinity`, and comments are not part of **standard JSON grammar**, though some parsers offer extensions or permissive defaults. Enforce strict mode explicitly and test the real parser implementation; **never silently accept extensions** on security-sensitive endpoints unless contracted.

## 9. Duplicate keys, casing, and parser differentials

### 9.1. Duplicate member names

~~~json
{
  "permissions": "viewer",
  "permissions": "admin"
}
~~~

Documents with duplicate names **require explicit policy**. Parsers may apply first-wins, last-wins, rejection, or keep pairs. If the gateway inspects one value while the backend uses another, authorization/validation can fail.

### 9.2. Reject duplicate keys at ingress when necessary

For APIs altering roles, permissions, payments, or filters, **rejecting duplicate members in every object** is easier to audit than first/last-wins ambiguity. Once a parser builds a map, duplicate information **vanishes**; post-parse schema validators cannot detect raw duplicates afterward.

### 9.3. Field names and case-insensitive binding

`"isAdmin"`, `"isadmin"`, and `"ISADMIN"` may be treated as distinct or equivalent depending on framework/config. A reverse proxy enforcing a case-sensitive allowlist while a DTO binder matches case-insensitively creates a mismatch. Inspect **raw JSON key names and actual field binding**, rather than assuming every stack follows the same policy.

### 9.4. Unicode normalization

Two property names can look identical while having different Unicode code points. JSON parsers are not Unicode normalization services. If one layer canonicalizes names before validation while a mapper interprets differently, alias confusion can occur. For security-sensitive DTOs, prefer **fixed ASCII property names and reject unknown keys** instead of supporting arbitrary aliases.

### 9.5. Not every discrepancy is an exploit

One layer picking first and another picking last does not automatically prove privilege bypass. You must demonstrate **layer A validates → layer B executes**, reachability, and side effects. Record `PARSER_DIFFERENTIAL_CANDIDATE` until impact is evidenced.

## 10. Strict JSON grammar and Content-Type policy

### 10.1. Accept only contracted media types

A JSON endpoint can accept `application/json` or `application/*+json` if contracted. Never auto-parse a body as JSON when clients send `text/plain`, multipart, XML, or an unsupported type, unless the route is explicitly designed for it.

### 10.2. Check Content-Encoding separately

`Content-Type` describes the media type, whereas `Content-Encoding` describes encodings like gzip/br. An API not supporting compressed request bodies should **reject those encodings** or require the edge to decompress under controlled quotas. Never let clients chain arbitrary decode layers.

### 10.3. Charset and BOM

Network JSON normally uses UTF-8. Avoid “trying every charset” inconsistently between proxy and backend; standardize charset/Unicode behavior and BOM handling per parser/standard/API version. Invalid encodings must **fail cleanly**, never substituting lossy replacement bytes that alter authentication/queries.

### 10.4. Top-level scalars

JSON grammar allows top-level strings, numbers, booleans, or null, yet business APIs usually expect an **object**. Syntactic acceptance does not mean the DTO contract permits it. For example, `"hello"` is valid JSON yet invalid on an endpoint expecting `{"filter":...}`.

### 10.5. Trailing data and extension syntax

~~~text
{"a":1}{"b":2}
{"a":1} trailing-junk
~~~

An API expecting **a single JSON document** must reject a second value or non-whitespace trailing bytes. For NDJSON or multi-record streams, that is a **different format** requiring its own parser/budgets, never mixed into single-JSON endpoints.

## 11. Designing limit budgets from the API contract

### 11.1. Start from valid data, not arbitrary numbers

Suppose an API accepts profile settings:

~~~json
{
  "displayName": "Người dùng mẫu",
  "preferences": {
    "language": "vi",
    "alerts": ["email", "in_app"]
  }
}
~~~

A profile settings endpoint has no valid reason to accept tens of MB, thousands of elements, or recursive nesting. Conversely, a catalog import endpoint may need larger payloads and should run in a **separate worker/batch flow** rather than loosening the profile route's limits.

### 11.2. Illustrative budget for a small route

| Dimension | Example test-profile limit | What it protects |
| --- | --- | --- |
| Post-decode body | 32 KiB | Prevents buffering huge inputs. |
| Object/array depth | 8 | Prevents parsing/validating overly deep trees. |
| Total nodes | 256 | Prevents trees with excessive elements. |
| Members/object | 32 | Caps dynamic properties. |
| Items/array | 32 | Blocks out-of-contract batch fan-out. |
| Property name | 64 code units | Blocks long keys; schema is stricter still. |
| String field | Per field, e.g. 80 or 2,000 chars | Contract and rendering bounds. |
| Number | Integer/range per field | Blocks enormous/exponent values. |
| Requests/actor | Per valid traffic and rate SLO | Stops floods of small requests. |
| Work deadline | Per service/DB SLO | Bounded latency/cleanup. |

These values are **illustrative for learning design**, not universal defaults for every API. In deployment, **benchmark against valid payloads, peak concurrency, memory overhead, and existing clients**.

### 11.3. Global policy vs per-route policy

A framework can set a global `maxBodyBytes` to guard ingress, while routes like file imports, GraphQL batches, or telemetry ingestion have unique needs. Use a **global hard ceiling** plus explicit **route-specific ceilings**, avoiding widening the whole app just because one endpoint handles large imports.

### 11.4. Explicit exceptions need owners and expiry

If a partner requires 2 MiB JSON instead of 32 KiB, never disable limits globally. Define a **dedicated route/profile** with resource/cost quotas, authentication, egress controls, monitoring, an owner, and test coverage. Never grant permanent exceptions from a client-sent `X-Ignore-Limit` header.

## 12. Streaming parsers and stopping before building the tree

### 12.1. Tree parsing

~~~text
read entire body -> parse into object/tree -> validate -> execute
~~~

Easy to develop, yet incurs **peak-memory cost** from buffering plus the object graph. Acceptable for small bodies with strict ingress limits. Unsafe if relying on a post-parse depth walker to prevent parser-level CPU/stack exhaustion.

### 12.2. Streaming tokenization

~~~text
bounded reader
  -> JSON tokens (START_OBJECT, FIELD_NAME, VALUE, ...)
  -> per-token/depth/total-token counters
  -> typed field handler or bounded DTO
~~~

If the library enforces limits **inside the tokenizer** before large allocations, that is a stronger boundary. Still, a streaming handler might build an unbounded list or run a query per token; enforce **per-operation budgets**.

### 12.3. Token counters must cover all tokens

A nested array can sit at depth 2 with a million scalar items. If the parser checks only depth and string length, a total count/token limit or **raw byte budget** is still required. For whitespace-padded JSON, a **raw bytes limit** is a solid direct boundary.

### 12.4. Streaming deserializers do not automatically “never buffer”

Many frameworks use a streaming parser internally only to **materialize the entire DTO/tree**. Memory stays bounded only if the app truly processes streaming records with **bounded state**. Inspect the real implementation rather than assuming from names like `JsonReader` or `JsonParser`.

## 13. Node.js/Express: body size before JSON parse

### 13.1. Middleware example with body limit and media type

~~~javascript
import express from "express";

const app = express();

// On this JSON route: reject compressed request bodies when unneeded.
const jsonBody = express.json({
  limit: "32kb",
  strict: true,
  type: "application/json",
  inflate: false
});

app.post("/api/profile", jsonBody, (req, res) => {
  // Body has been parsed per middleware's JSON grammar.
  // Proceed to validate DTO, depth/nodes, identity, and permissions.
  return res.status(200).json({ accepted: true });
});
~~~

### 13.2. What the example does and does not do

- Express/body-parser's `limit` caps the **request body accepted by the middleware** per library behavior. It is not `maxDepth`, `maxArrayItems`, or a query-cost limit.
- `strict:true` requires root JSON to be an object/array per middleware semantics; it does not prove the **root object matches the schema** or reject unknown fields.
- `inflate:false` prevents automatically decompressing compressed bodies on this route; callers/proxies must align. If gzip is required, enforce **bounded decoding** before the parser and test both wire and inflated budgets.
- Middleware does not reject duplicate JSON keys under security-sensitive policies; `JSON.parse`-style object mapping drops duplicates.
- `type` specifies only which media type this middleware parses. For other Content-Types, `req.body` may not be parsed JSON. Handlers must **reject wrong content types**, never treating `undefined` as a “valid empty object”.

### 13.3. Route version checking content type and post-parse validation

~~~javascript
app.post(
  "/api/preferences",
  jsonBody,
  (req, res) => {
    if (!req.is("application/json")) {
      return res.status(415).json({
        error: { code: "UNSUPPORTED_MEDIA_TYPE" }
      });
    }

    try {
      validateJsonBudget(req.body);
      const dto = validatePreferencesDto(req.body);
      // Identity/tenant comes from authentication middleware.
      // usePreferencesService(dto, req.authenticatedActor)
      return res.status(200).json({
        accepted: true,
        language: dto.language
      });
    } catch (err) {
      if (err instanceof InputContractError) {
        return res.status(422).json({
          error: { code: "INVALID_REQUEST" }
        });
      }
      // Unexpected errors go to the generic error handler.
      throw err;
    }
  }
);
~~~

`validateJsonBudget`, `validatePreferencesDto`, and `InputContractError` are **application-defined helpers**, not Express built-ins. This code illustrates **control ordering**; it does not yet include full authentication, rate limiting, or error middleware.

### 13.4. Error handling for parser errors

When the body parser throws before the route, a generic error handler should map **size exceeded → 413, syntax error → 400, unsupported encoding/media type → 415 as appropriate**, returning a **stable code**. Never return raw `err.stack`, request body, or parser-internal paths to clients; never log bodies by default.

### 13.5. Common Express oversights

- `express.raw()`/`express.text()` on other routes having different limits.
- Middleware order: if an unbounded logger/body parser reads the body first, `express.json(limit)` later no longer protects early ingestion.
- Upstream proxy decompression changing the bytes seen by the app relative to wire bytes.
- `req.body` populated by a different middleware than the reviewed JSON parser.
- GraphQL/webhook endpoints using separate parsers or batched operations.
- Confusing `strict:true` with **strict schema/strict duplicate-key policies**.

## 14. Node.js: bounded post-parse traversal with explicit limits

Post-parse traversal enforces **tree business budgets** even when the framework parser lacks depth/node options. It **does not replace ingress byte caps or parser-level constraints**, since the tree is already constructed.

### 14.1. Iterative algorithm to avoid deep recursion

~~~javascript
class InputContractError extends Error {}

function validateJsonBudget(root) {
  const LIMIT = {
    depth: 8,
    nodes: 256,
    arrayItems: 32,
    objectMembers: 32,
    stringCodeUnits: 2000,
    keyCodeUnits: 64
  };

  const stack = [{ value: root, depth: 1 }];
  const forbiddenKeys = new Set([
    "__proto__", "prototype", "constructor"
  ]);

  let nodes = 0;

  while (stack.length > 0) {
    const item = stack.pop();
    nodes += 1;

    if (nodes > LIMIT.nodes || item.depth > LIMIT.depth) {
      throw new InputContractError("JSON tree budget exceeded");
    }

    const value = item.value;

    if (typeof value === "string" &&
        value.length > LIMIT.stringCodeUnits) {
      throw new InputContractError("String too long");
    }

    if (value === null || typeof value !== "object") {
      continue;
    }

    if (Array.isArray(value)) {
      if (value.length > LIMIT.arrayItems) {
        throw new InputContractError("Array too long");
      }
      for (const child of value) {
        stack.push({ value: child, depth: item.depth + 1 });
      }
      continue;
    }

    const keys = Object.keys(value);
    if (keys.length > LIMIT.objectMembers) {
      throw new InputContractError("Object too wide");
    }

    for (const key of keys) {
      if (key.length > LIMIT.keyCodeUnits ||
          forbiddenKeys.has(key)) {
        throw new InputContractError("Unsupported key");
      }
      stack.push({
        value: value[key],
        depth: item.depth + 1
      });
    }
  }
}
~~~

### 14.2. Why use a stack instead of recursion?

Recursive validation itself risks **call stack exhaustion** if the parser permitted a deep tree. An explicit worklist with **depth/node budgets** enforces a hard bound. However, a very wide array still allocates a large worklist before items are popped; **checking array length before pushing** as shown is essential.

### 14.3. Limitations of this function

- It measures `string.length` and `key.length` in **UTF-16 code units**, not UTF-8 bytes or grapheme clusters.
- `Object.keys` inspects own enumerable properties; if downstream code uses objects with inherited properties, downstream also needs **safe mapping**, never arbitrary `for...in`.
- It cannot detect **duplicate raw JSON member names** because the parser already dropped them.
- Blocking `__proto__`/`constructor` is an **illustrative policy** for settings routes; it is not a universal cure for prototype pollution. The safest approach for updating config is **mapping server-defined field names**.
- It does not reject `NaN`/`Infinity` if values originate from **non-JSON sources** rather than JSON parsing; mixed sources need type/range checks.
- `LIMIT.depth` applies to scalar leaves as well as containers. When moving to production, align boundary semantics and tests with the contract.
- Most importantly: it runs **after `express.json`**, so it does not replace parser-level depth/CPU guards.

### 14.4. DTO validation must check fields, not just structure counts

~~~javascript
function validatePreferencesDto(body) {
  if (!body || typeof body !== "object" ||
      Array.isArray(body)) {
    throw new InputContractError("Expected object");
  }

  const keys = Object.keys(body);
  if (keys.length !== 1 || keys[0] !== "language") {
    throw new InputContractError("Unknown field");
  }

  if (body.language !== "vi" && body.language !== "en") {
    throw new InputContractError("Invalid language");
  }

  return { language: body.language };
}
~~~

Return a **new DTO** built from code-owned fields; never deep-merge raw `req.body` into entities/server config. `VALIDATED` does not authorize modifying `tenantId`/`role` if supplied in the body.

## 15. Python/Flask: MAX_CONTENT_LENGTH and parse contract

### 15.1. Flask request limit

~~~python
import json
from flask import Flask, request, jsonify

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024

@app.post("/api/preferences")
def update_preferences():
    if request.mimetype != "application/json":
        return jsonify(
            error={"code": "UNSUPPORTED_MEDIA_TYPE"}
        ), 415

    # Flask/Werkzeug checks body size per config while reading.
    # Still a bounded buffer, not a streaming JSON token policy.
    raw = request.get_data(cache=False)

    try:
        payload = strict_json_loads(raw)
        validate_json_shape(payload)
        dto = validate_preferences(payload)
    except (ValueError, TypeError, UnicodeError):
        return jsonify(
            error={"code": "INVALID_REQUEST"}
        ), 422

    return jsonify(
        accepted=True,
        language=dto["language"]
    ), 200
~~~

`validate_json_shape` and `validate_preferences` are application helpers shown next. Note that **invalid JSON syntax** should typically map to 400 rather than 422 per API contract; the example combines them to focus on size policy rather than serving as a final error-handling pattern.

### 15.2. Which layer does MAX_CONTENT_LENGTH protect?

`MAX_CONTENT_LENGTH` caps request content size accepted by Flask/Werkzeug request APIs. Exceeding it typically raises **`RequestEntityTooLarge`/413** per runtime. Reverse proxies/WSGI servers still need **body byte limits, timeouts, and concurrency controls** rather than relying solely on Flask config.

### 15.3. Never use `request.get_json(silent=True)` to hide errors

`silent=True` may return `None` on parse/media-type errors depending on version. If the handler treats `None` as “no filter”, the API might **drop query conditions or widen data access**. Use explicit error handling instead of turning parse failures into broader defaults.

### 15.4. Never parse twice

Avoid calling `request.get_json` and then `json.loads(request.get_data())` to “double-check” unnecessarily. Double parsing wastes CPU and risks **differential behavior** if parser/config options differ; choose **one validated DTO path** for the business layer.

### 15.5. Mandatory tests

- Body of exact 32 KiB, 32 KiB + 1, and missing/invalid Content-Length.
- Malformed JSON, top-level scalar/array if contract demands object.
- Deep/wide tree still within raw byte cap.
- Duplicate names, `NaN`/`Infinity` (Python's JSON parser supports extensions).
- Wrong media type, compressed bodies, and logging disclosure.
- Zero DB side effects when body is rejected.

## 16. Python: strict decoder and post-parse tree budget

### 16.1. Rejecting duplicate keys and nonstandard numbers

~~~python
import json

class JsonContractError(ValueError):
    pass

def unique_members(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise JsonContractError("Duplicate JSON member")
        obj[key] = value
    return obj

def reject_nonstandard_constant(value):
    raise JsonContractError("Nonstandard JSON number")

def strict_json_loads(raw: bytes):
    if type(raw) is not bytes or len(raw) > 32 * 1024:
        raise JsonContractError("Body limit exceeded")

    text = raw.decode("utf-8", errors="strict")
    return json.loads(
        text,
        object_pairs_hook=unique_members,
        parse_constant=reject_nonstandard_constant
    )
~~~

`object_pairs_hook` captures duplicate names **as the parser builds each object**, before collapsing into a dict, while `parse_constant` rejects nonstandard tokens like `NaN`/`Infinity` accepted by Python's decoder by default. Note that **the hook runs during/after tokenization**; it is not a hard pre-parser stop for depth, time, or allocations.

### 16.2. Iterative tree budget validator

~~~python
def validate_json_shape(root):
    LIMIT_DEPTH = 8
    LIMIT_NODES = 256
    LIMIT_ARRAY = 32
    LIMIT_OBJECT = 32
    LIMIT_TEXT = 2000
    LIMIT_KEY = 64

    queue = [(root, 1)]
    count = 0

    while queue:
        value, depth = queue.pop()
        count += 1

        if count > LIMIT_NODES or depth > LIMIT_DEPTH:
            raise JsonContractError("Tree budget exceeded")

        if type(value) is str and len(value) > LIMIT_TEXT:
            raise JsonContractError("String too long")

        if type(value) is list:
            if len(value) > LIMIT_ARRAY:
                raise JsonContractError("Array too long")
            for item in value:
                queue.append((item, depth + 1))

        elif type(value) is dict:
            if len(value) > LIMIT_OBJECT:
                raise JsonContractError("Object too wide")
            for key, item in value.items():
                if len(key) > LIMIT_KEY:
                    raise JsonContractError("Key too long")
                queue.append((item, depth + 1))
~~~

**Note:** This post-parse limit uses Python `len` (code points for `str`). JSON object keys from the standard parser are strings; if called on code-constructed dicts, add type checks. Array/object lengths are bounded before pushing onto the worklist. This **does not replace parser-level resource guards**, and does not measure semantic query-cost of `filter`.

### 16.3. DTO validation

~~~python
def validate_preferences(data):
    if type(data) is not dict:
        raise JsonContractError("Object required")
    if set(data.keys()) != {"language"}:
        raise JsonContractError("Unknown/missing field")
    if data["language"] not in ("vi", "en"):
        raise JsonContractError("Invalid language")
    return {"language": data["language"]}
~~~

Commands must never take a parsed JSON dict and run `user.__dict__.update(data)`. Build the DTO **from explicit keys** and enforce authorization in the business layer.

### 16.4. Number parsing and precision

`json.loads` uses `float` for decimals and can produce huge `int`s by default; Python runtimes have integer-conversion limits depending on version/config, yet never rely on those as your business contract. Validate numeric fields with **strict types, ranges, scale, and schemas** so floats/booleans or huge numbers never govern limits/permissions.

## 17. FastAPI/Starlette: manual body streaming when not using auto-parse

### 17.1. Why does an auto-bind route have a blind spot?

With a Pydantic model parameter, the framework **reads and parses request JSON before entering the handler**. Model validation runs post-parser. If the threat model requires a **pre-parse byte cap**, enforce ingress middleware/server limits or use a **streaming body route** with its own budget instead of waiting until the handler receives the model to check `len(str(model))`.

### 17.2. Manual bounded body reading example

~~~python
import json
from fastapi import FastAPI, HTTPException, Request

app = FastAPI()
MAX_JSON_BYTES = 32 * 1024

@app.post("/api/manual-json")
async def manual_json(request: Request):
    media_type = request.headers.get(
        "content-type", ""
    ).split(";", 1)[0].strip().lower()

    if media_type != "application/json":
        raise HTTPException(
            status_code=415,
            detail="UNSUPPORTED_MEDIA_TYPE"
        )

    encoding = request.headers.get(
        "content-encoding", "identity"
    ).lower()
    if encoding not in ("", "identity"):
        raise HTTPException(
            status_code=415,
            detail="UNSUPPORTED_ENCODING"
        )

    body = bytearray()

    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_JSON_BYTES:
            raise HTTPException(
                status_code=413,
                detail="REQUEST_TOO_LARGE"
            )
        body.extend(chunk)

    try:
        value = strict_json_loads(bytes(body))
        validate_json_shape(value)
        dto = validate_preferences(value)
    except (ValueError, TypeError, UnicodeError):
        raise HTTPException(
            status_code=422,
            detail="INVALID_REQUEST"
        )

    return {"accepted": True, "language": dto["language"]}
~~~

### 17.3. Limitations of the example

- `Request.stream()` lets the route consume chunks **provided prior middleware has not buffered/parsed the body**. Ingress proxy/ASGI server still need body/slow-client limits and rate/time budgets.
- The body is buffered up to `MAX_JSON_BYTES` in memory in the route. The snippet omits `Content-Length` prechecks and full API error details; it is **defense in depth**, not a complete production endpoint.
- Raising 413 mid-stream can make connection/draining behavior depend on ASGI server/proxy; **test request cancellation and backend resource release**.
- FastAPI/Starlette does not enforce a parser-depth limit itself here; `strict_json_loads` and `validate_json_shape` from section 16 cap it, yet **the depth check runs post-decode**.
- Some deployments decompress requests in a reverse proxy before ASGI; measure decompressed body size at that boundary rather than trusting headers visible to the app.
- JSON parse errors can typically return `400` instead of `422` per contract; the snippet merges them for brevity and should be split if the public API distinguishes them.

### 17.4. Pydantic schemas remain essential

For APIs not needing custom manual reading, a Pydantic model with **`extra="forbid"`, strict types, string lengths, list `max_length`, and nested models** provides a strong contract. Yet **Pydantic validation is not a pre-parser byte/decompression limit**; combine it with gateway/ASGI limits and verify the actual framework stack.

## 18. Java/Jackson: StreamReadConstraints at the tokenizer

### 18.1. Why is Jackson useful for parser-level guards?

Recent Jackson versions provide `StreamReadConstraints` to cap certain behaviors **while reading the JSON stream** (e.g., nesting depth, string length, numeric token length). This protects **before or during parsing**, unlike traversing an already constructed object.

### 18.2. Factory and ObjectMapper sharing one configuration

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class SafeJsonMapper {
    public static ObjectMapper newMapper() {
        StreamReadConstraints limits =
            StreamReadConstraints.builder()
                .maxNestingDepth(32)
                .maxStringLength(8192)
                .maxNumberLength(64)
                .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(limits)
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build();

        ObjectMapper mapper = new ObjectMapper(factory);
        mapper.enable(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
        );
        mapper.enable(
            DeserializationFeature.FAIL_ON_TRAILING_TOKENS
        );
        mapper.disable(
            DeserializationFeature.ACCEPT_FLOAT_AS_INT
        );

        return mapper;
    }
}
~~~

### 18.3. Interpreting these settings

- `maxNestingDepth` bounds nesting per Jackson parser semantics.
- `maxStringLength` and `maxNumberLength` bound their respective token types; **not total document bytes**.
- `STRICT_DUPLICATE_DETECTION` catches duplicate object field names **at the streaming parser** (benchmark its performance cost).
- `FAIL_ON_UNKNOWN_PROPERTIES` helps when deserializing into an appropriate typed POJO; it **does not automatically reject unknown keys when reading into a Map/JsonNode or when annotations ignore them**.
- `FAIL_ON_TRAILING_TOKENS` rejects trailing second JSON values/junk on suitable `readValue` calls.
- `ACCEPT_FLOAT_AS_INT` must be disabled when integer fields must reject decimal coercion; **additional CoercionConfig** may be needed to block string-to-number and aliases per version.

### 18.4. Versions and effective configuration

`StreamReadConstraints` is an API in supported Jackson 2.x releases (introduced in 2.15); older codebases may lack it or expose different options. **Verify package/version** and exact defaults in your deployed version's docs rather than copying assumptions from another environment.

### 18.5. Not yet enough to protect the whole pipeline

- Add **HTTP request bytes/decompression limits** before bodies reach `ObjectMapper`.
- Bound **array length, total fields/nodes, and business counts** via appropriate schemas/streaming handlers.
- If the app calls `new ObjectMapper()` elsewhere, this mapper **does not affect** those instances.
- If a framework converter uses its own factory, flags on another mapper do not apply to the HTTP path.
- Inspect **serialization output** and downstream NoSQL/SQL query builders; parsers do not replace authorization.
- `StreamReadConstraints` is not an **absolute CPU/memory deadline**; worker/resource budgets are still required.

## 19. Spring Boot/Spring MVC: inspect the JSON converter actually in use

### 19.1. Framework integration can hide parsers

In Spring MVC, `@RequestBody` typically routes bodies through an `HttpMessageConverter`/Jackson mapper before the controller method runs. Validating depth only in the controller means the app already paid parser cost; creating a hardened mapper in a utility while the converter uses another mapper leaves limits **ineffective**.

### 19.2. Checkpoints

1. Which `RequestMapping` accepts `application/json` or vendor `+json`?
2. Is `MappingJackson2HttpMessageConverter` or another JSON provider registered?
3. Which exact `ObjectMapper`/`JsonFactory` instance does the converter use?
4. Are `StreamReadConstraints` and duplicate-field checks active **when the converter parses HTTP**?
5. Do the servlet container/gateway limit **raw request body**, HTTP timeouts, and concurrency?
6. Are `@Valid`/Bean Validation, DTO nesting, fields, and array/item limits applied?
7. Does the error mapper distinguish parser/size/schema errors without leaking stack traces?
8. Do background jobs or WebClient responses use a **different parser** needing separate config?

### 19.3. Do not confuse form limits with JSON limits

Properties like `max-http-request-post-size` or parameter counts for `application/x-www-form-urlencoded` may protect only **form parameter parsing**, not arbitrary JSON bodies. Similarly, multipart limits do not replace raw JSON bounds. Verify **the true scope of each container/framework property** and test through the real HTTP stack.

### 19.4. Schema validation sits beyond parser constraints

A DTO with `List<Item>` can parse at depth 3 with 20,000 items. Enforce `@Size(max=...)` or equivalents plus **per-operation batch/quota controls**. If the server accepts a dynamic `Map<String,Object>`, fixed-DTO Bean Validation will not guard keys/operators as intended.

### 19.5. Test when upgrading Jackson/Spring

Upgrades can alter parser defaults, error classification, provider selection, or constraint support. Run regression tests through the **deployed Spring MVC/WebFlux path**, not solely unit tests on `SafeJsonMapper.newMapper()`.

## 20. .NET/ASP.NET Core: JsonSerializerOptions and request budgets

### 20.1. Limits in System.Text.Json

`System.Text.Json` provides `JsonSerializerOptions.MaxDepth` and `JsonReaderOptions.MaxDepth` to bound nesting depth. The options configured must be the **exact options used by the HTTP binder/serializer**, not an unused standalone instance.

~~~csharp
using System.Text.Json;

var options = new JsonSerializerOptions
{
    MaxDepth = 32,
    PropertyNameCaseInsensitive = false,
    AllowTrailingCommas = false,
    ReadCommentHandling = JsonCommentHandling.Disallow
};

// raw must pass a body byte cap before calling.
var profile = JsonSerializer.Deserialize<ProfileDto>(
    raw, options
);
~~~

`ProfileDto` is an application-defined DTO with appropriate validation/ranges/authorization. `MaxDepth` is not max body length, max array items, or max query cost. For dynamic `Dictionary<string, object>` or `JsonDocument`, **post-parse schema limits** are still needed.

### 20.2. JsonDocument/Utf8JsonReader

~~~csharp
using System.Text.Json;

var documentOptions = new JsonDocumentOptions
{
    MaxDepth = 32,
    AllowTrailingCommas = false,
    CommentHandling = JsonCommentHandling.Disallow
};

// rawUtf8 is already byte-bounded at ingress.
using var document = JsonDocument.Parse(
    rawUtf8, documentOptions
);
~~~

`JsonDocument` builds a DOM and incurs memory cost proportional to input. `Utf8JsonReader` reads tokens in a stream/buffer and exposes depth info; if writing a custom handler, still bound **total tokens/strings/arrays and created records**.

### 20.3. ASP.NET Core requires selecting the right JSON options pipeline

~~~csharp
// Minimal APIs / HTTP JSON defaults (supported ASP.NET Core versions).
builder.Services.ConfigureHttpJsonOptions(options =>
{
    options.SerializerOptions.MaxDepth = 32;
    options.SerializerOptions.PropertyNameCaseInsensitive = false;
});

// MVC controllers use separate pipeline options.
builder.Services.AddControllers().AddJsonOptions(options =>
{
    options.JsonSerializerOptions.MaxDepth = 32;
    options.JsonSerializerOptions.PropertyNameCaseInsensitive = false;
});
~~~

**Important:** These configure **two different pipelines**. You do not necessarily need both if the app uses only one endpoint model. With custom formatters/converters, inspect the **real instance** and configure each converter.

### 20.4. Kestrel request body limits

~~~csharp
builder.WebHost.ConfigureKestrel(options =>
{
    options.Limits.MaxRequestBodySize = 32 * 1024;
});
~~~

This is a **server-level request-body limit**; hosting behind IIS/reverse proxies or per-endpoint overrides can impose different limits. Test the actual deployment request path. `MaxRequestBodySize` does not automatically block app-level decompression, nested arrays, or N+1 database queries.

### 20.5. Duplicate keys and DTO binding

Parsers may bind duplicate properties with specific behavior; `PropertyNameCaseInsensitive=false` curbs case-insensitive matching yet **does not automatically reject duplicate members**. If policy forbids duplicate keys, enforce a parser/token-level rule verified by tests before data becomes a model.

### 20.6. For identity/security DTOs

Never build commands from `JsonElement` and copy all properties onto an entity. Use explicit-field DTOs, resolve actor from auth context, enforce object-level authorization before writes, and cap batch counts; JSON depth settings do not solve **mass assignment**.

## 21. Go/net/http: MaxBytesReader, Decoder, and strict DTOs

### 21.1. Limiting bytes while reading requests

Go's standard library provides `http.MaxBytesReader` to limit bytes read from `Request.Body`. `encoding/json.Decoder` reads a document from an `io.Reader`, yet does not offer a full suite of **configurable per-API depth/node limits** matching every other parser.

### 21.2. Bounded handler example

~~~go
package example

import (
    "encoding/json"
    "errors"
    "io"
    "net/http"
    "strings"
)

type ProfileRequest struct {
    Language string `json:"language"`
}

func updateProfile(w http.ResponseWriter, r *http.Request) {
    if r.Method != http.MethodPost {
        w.WriteHeader(http.StatusMethodNotAllowed)
        return
    }

    ct := strings.ToLower(strings.TrimSpace(
        strings.Split(r.Header.Get("Content-Type"), ";")[0],
    ))
    if ct != "application/json" {
        http.Error(w, "UNSUPPORTED_MEDIA_TYPE", http.StatusUnsupportedMediaType)
        return
    }

    encoding := strings.TrimSpace(
        strings.ToLower(r.Header.Get("Content-Encoding")),
    )
    if encoding != "" && encoding != "identity" {
        http.Error(w, "UNSUPPORTED_ENCODING", http.StatusUnsupportedMediaType)
        return
    }

    r.Body = http.MaxBytesReader(w, r.Body, 32*1024)
    decoder := json.NewDecoder(r.Body)
    decoder.DisallowUnknownFields()

    var request ProfileRequest
    if err := decoder.Decode(&request); err != nil {
        var tooLarge *http.MaxBytesError
        if errors.As(err, &tooLarge) {
            http.Error(w, "REQUEST_TOO_LARGE", http.StatusRequestEntityTooLarge)
            return
        }
        http.Error(w, "INVALID_REQUEST", http.StatusBadRequest)
        return
    }

    var extra any
    if err := decoder.Decode(&extra); err != io.EOF {
        var tooLarge *http.MaxBytesError
        if errors.As(err, &tooLarge) {
            http.Error(w, "REQUEST_TOO_LARGE", http.StatusRequestEntityTooLarge)
            return
        }
        http.Error(w, "INVALID_TRAILING_CONTENT", http.StatusBadRequest)
        return
    }

    if request.Language != "vi" && request.Language != "en" {
        http.Error(w, "INVALID_LANGUAGE", http.StatusUnprocessableEntity)
        return
    }

    // Authorization and side effects per authenticated actor,
    // never taking identity/tenant from JSON.
    w.WriteHeader(http.StatusNoContent)
}
~~~

### 21.3. Key details

- `MaxBytesReader` returns an error once reads exceed the limit, mapped by code to 413. Never check only `Content-Length`, as the header may be absent or untrusted.
- The second `Decode` call must return `io.EOF`; if it succeeds on a second value or hits garbage, the request is not **a single JSON document**.
- `DisallowUnknownFields` works when decoding into a **struct**; it does not block unknown properties inside arbitrary `map[string]any` or all special cases.
- Standard decoding has specific behaviors for duplicate keys/case-insensitive matching; test if strict policy demands rejection.
- A byte cap does not establish an **absolute nesting depth/time budget**. Add bounded parsers/handlers or resource isolation per threat model.
- Other middleware or reverse proxies may already have read/decompressed the body; enforce limits at the **right stage**.

### 21.4. Streaming JSON is not NDJSON

`json.Decoder` can decode consecutive values. The code above **intentionally rejects a second value**. If an endpoint is NDJSON, cap **per-line/per-record sizes, total bytes, record counts, processing work, and transaction behavior**.

### 21.5. Numeric types

When decoding into `interface{}`/`any`, JSON numbers default to `float64`; `Decoder.UseNumber()` preserves `json.Number` for stricter validation. For IDs/money/limits, prefer typed structs/ranges over converting floats to ints arbitrarily.

## 22. PHP: bounded input reading and json_decode depth

### 22.1. PHP json_decode depth parameter

~~~php
<?php
$maxBytes = 32 * 1024;

$stream = fopen("php://input", "rb");
if ($stream === false) {
    http_response_code(400);
    exit;
}

// Read at most limit + 1 byte to detect overflow.
$raw = stream_get_contents($stream, $maxBytes + 1);
fclose($stream);

if ($raw === false) {
    http_response_code(400);
    exit;
}
if (strlen($raw) > $maxBytes) {
    http_response_code(413);
    exit;
}

try {
    $value = json_decode(
        $raw,
        false, // stdClass for objects, array for JSON arrays.
        32,    // JSON parser nesting depth limit.
        JSON_THROW_ON_ERROR | JSON_BIGINT_AS_STRING
    );
} catch (JsonException $ex) {
    http_response_code(400);
    exit;
}

if (!is_object($value)) {
    http_response_code(422);
    exit;
}

// Validate allowlisted properties, types, and permissions
// before calling services or updating records.
~~~

### 22.2. Why set associative=false?

`json_decode(..., true)` converts both JSON objects into associative arrays and JSON arrays into indexed arrays. For empty `{}` vs `[]`, code can struggle to distinguish them post-decode. `associative=false` preserves **stdClass object vs PHP array**, aiding strict schema validation.

### 22.3. Coverage of PHP's depth argument

`depth=32` bounds nesting in `json_decode` per PHP's JSON extension semantics. It **does not cap raw request bytes**, sibling key counts, single-string lengths, or DB calls. The byte cap in the snippet measures only bytes **actually read from `php://input`**; web server/php-fpm also need request/timeout/concurrency limits.

### 22.4. Duplicate member names and numbers

`JSON_BIGINT_AS_STRING` keeps certain large integer tokens as strings to avoid precision loss where appropriate, yet the application must **validate its typed numeric contract**. `json_decode` offers no universal option to reject duplicate member names here; if required by the API, use a parser/token validator with that capability.

### 22.5. Error handling

`JSON_THROW_ON_ERROR` lets parse failures be caught cleanly; never emit raw `JsonException` messages/bodies in public errors—only stable error codes and request IDs. Even with byte-capped requests, do not log full `$raw` for “debugging”.

## 23. Ruby/Rails and other frameworks: verify exact parser options

### 23.1. Ruby JSON.parse

~~~ruby
require "json"

MAX_BYTES = 32 * 1024

def parse_preferences(raw)
  raise "Too large" if raw.bytesize > MAX_BYTES

  value = JSON.parse(
    raw,
    max_nesting: 32,
    allow_nan: false,
    symbolize_names: false
  )

  raise "Expected object" unless value.is_a?(Hash)
  value
end
~~~

`max_nesting` caps JSON parse depth in Ruby's JSON implementation; it does not apply automatically to every parser gem, batch, Rack middleware, or entity mapper. `allow_nan:false` blocks nonstandard number literals per config. Still add strict DTOs, key length caps, array budgets, rate limiting, and error mapping.

### 23.2. Rails parameter parsing is a distinct surface

Rails/Rack runs middleware/parameter parsing at the HTTP layer; a route can burn work before the controller. Form/query parameter nesting limits differ from JSON parser semantics. Never confuse **Rails params depth** with all JSON request bodies; inspect **actual Rack middleware and JSON backends**.

### 23.3. Other ecosystems follow the same pattern

Whether using Kotlin/Jackson, Rust/serde_json, Elixir/Jason, Django REST Framework, Laravel, or a custom gateway, verify:

1. Where does the framework begin reading the body?
2. Is there a raw/inflated bytes limit **before buffering**?
3. Does the parser version support depth/string/token limits?
4. Which DTO/schema runs post-parse, and does it coerce types?
5. Are there separate parsers for GraphQL, logging, webhooks, and queues?
6. How are limit violations mapped to public-safe errors and cleaned up?

Never declare **a framework safe or unsafe by default** from its library name alone. Verify version, configuration, and real tests.

## 24. Query budgets: tiny JSON can still trigger massive work

### 24.1. NoSQL operator/query injection

~~~javascript
// DO NOT: let user JSON dictate DB query grammar directly.
const rows = await collection.find(req.body.filter).toArray();
~~~

A JSON object can be tiny and shallow yet contain operator-like keys or nested conditions interpreted by the DB as a **query AST**. If the API permits only an enum string for `status`, passing an object in that field must be rejected **before hitting the DB**.

### 24.2. Server-owned query shape

~~~javascript
function buildOrderQuery(filter, actor) {
  if (!filter || typeof filter !== "object" ||
      Array.isArray(filter)) {
    throw new InputContractError("Invalid filter");
  }

  const keys = Object.keys(filter);
  if (keys.length !== 1 || keys[0] !== "status") {
    throw new InputContractError("Unknown filter");
  }

  const statuses = new Set(["open", "closed", "pending"]);
  if (!statuses.has(filter.status)) {
    throw new InputContractError("Invalid status");
  }

  // Actor comes from authentication; never from JSON body.
  return {
    tenantId: actor.tenantId,
    status: filter.status
  };
}
~~~

`InputContractError` is an application exception class. The query builder **never lets clients select operators or tenant predicates**. Enforce DB indexes, max rows, execution timeouts, and object-level authorization.

### 24.3. SQL sort/column identifiers

~~~text
JSON: { "sort": { "field": "createdAt" } }
  -> server allowlist "createdAt" -> fixed column created_at
  -> parameterized SQL for values + tenant scope
~~~

SQL values must be bound via the driver, while columns/directions map from a **server-owned allowlist**. A JSON parser with `depth=16` will not stop SQL injection if the app concatenates `sort.field` into query source.

### 24.4. Nested filter costs

An API accepting filter trees may require:

- `maxPredicates` and `maxBooleanGroups`.
- `maxFilterDepth` lower than JSON parse depth.
- `maxDisjunctionWidth`/`maxSortFields`/`maxJoinDepth`.
- `maxDbRows`, `maxScanCost`, `maxQueryTimeout`.
- `maxPaginationSize` and `maxOffset` matching DB/index design.

A body under 2 KiB can still trigger an overwhelmingly expensive query if arbitrary nested conditions are allowed. Parser limits stop only **part** of the risk.

## 25. Mass assignment, prototype pollution, and permissions on nested JSON

### 25.1. Anti-pattern updating entities from raw objects

~~~javascript
// DO NOT:
Object.assign(userEntity, req.body);
~~~

A tiny request like `{"isAdmin":true}` can alter privileged fields if the entity exposes them. Deep-merging arbitrary maps can also involve reserved keys tied to **prototype pollution** depending on implementation.

### 25.2. Parser and mapper are two trust boundaries

`JSON.parse` produces data; **deep merging, field binding, or treating keys as commands** is what turns JSON into privileged state changes. Neither assume parsing `__proto__` always causes prototype pollution automatically, nor rely on JSON parser constraints to prevent privilege modification.

### 25.3. Use a DTO allowlist

~~~text
Accepted command fields:
  displayName: string (<= 80 characters)
  preferences.language: enum vi/en
  preferences.alerts: array(max=4) of approved enum

Always server-owned:
  tenantId, userId, role, permissions, verified,
  billingOwnerId, systemConfig
~~~

In the service, construct a fresh DTO from fixed field names, check authorization, and update only permitted fields. Fuzz nested keys, parent-object replacement, and `null` semantics—not solely root-level fields.

### 25.4. JSON Patch is a different language

An endpoint accepting JSON Patch or Merge Patch needs **path/operation allowlists, canonical pointer parsing, atomicity, and authorization**; JSON depth limits do not prevent a short patch from altering `/role` or `/tenantId`. Under Merge Patch, `null` carries field-deletion semantics in many cases.

### 25.5. Business limits independent of parser limits

A command with 1,000 items where each item sends an email can still fit under a byte cap. Enforce `maxBatchItems`, per-actor quotas, idempotency, transaction semantics, and async job budgets to prevent unintended side effects.

## 26. Response-side limits: small input, huge output

### 26.1. A search query can return millions of records

~~~text
input JSON = 40 bytes
query without pagination or tenant predicate
  -> millions of rows
  -> huge JSON response
  -> memory/network/logging exhaustion
~~~

Request limits do not stop **response amplification**. Enforce pagination, max page size, DB execution limits, output byte budgets, and cache/timeout policies.

### 26.2. Serialization can recurse

ORM object graphs may contain cycles/relations or deep nesting. JSON serializers have max depth/cycle-handling settings depending on library; verify **output DTOs** never expose full entity graphs, secrets, or out-of-scope permissions.

### 26.3. JSON embedded in HTML

When the server places serialized JSON inside a `<script>` block or HTML attribute, JSON escaping alone can fail at the **HTML parser boundary**. Use framework-safe bootstrap serialization and contextual escaping, especially for HTML script termination; never concatenate raw JSON strings into HTML source.

### 26.4. Logging is serialization too

Never log raw `req.body`, DTOs, or full responses when a parser fails. Abnormal requests can trigger **log amplification**, leak PII/secrets, or inject dangerous text into log viewers. Emit structured reason codes, route templates, field codes, bounded counts, and request IDs.

## 27. Bounded decompression and multi-stage encoding

### 27.1. At least two numbers must be measured

~~~text
wire bytes --(gzip/br decode)--> inflated bytes
              |                       |
        ingress budget          body/parser budget
~~~

If the app supports `Content-Encoding:gzip`, ensure the decoder **halts as soon as the inflated limit is exceeded**, rather than checking size only after allocating a huge buffer. Some reverse proxies do not decompress request bodies automatically while some app middleware does; verify the **real deployment**.

### 27.2. Expansion ratios do not replace hard output caps

Relying solely on `inflated/compressed ratio` can miss low-ratio payloads with huge outputs, while legitimate payloads can have high ratios. Prefer **hard inflated byte caps and CPU/time budgets**, using ratio as a supplemental signal/quota.

### 27.3. Chained encodings

Never let clients choose arbitrary chains like `gzip, br, gzip,...` unless explicitly supported by API design; cap encoding types, layer count, and input length, and test what the real decoder accepts. For ordinary business APIs, **rejecting compressed requests** is often the simplest choice.

### 27.4. Charset and BOM after decompression

If decompression succeeds yet charset violates contract, the parser may misread strings or replace bytes. Define UTF-8 behavior and malformed Unicode rejection. Avoid lossy normalization at the gateway that makes validator and backend see two different texts.

### 27.5. Test by representation stage

In regressions, record **wire bytes, inflated bytes, JSON token/depth budgets, and DTO schema**. Never label a test “max body 32 KiB” if it actually capped only compressed bytes at the edge.

## 28. GraphQL-over-HTTP JSON: JSON parser limits do not stop query complexity

### 28.1. GraphQL JSON envelope

~~~json
{
  "query": "query Example { viewer { id } }",
  "variables": {},
  "operationName": "Example"
}
~~~

A small body can hold a GraphQL query string with **fragment nesting, field repetition, aliases, or nested resolvers** driving expensive execution. Enforce at least **JSON body budget + GraphQL parser/validation budget + query depth/complexity budget + resolver/DB quotas**.

### 28.2. Variables are JSON, yet GraphQL schema checks types

A `variables` object can be deep/wide even when `query` is short. Cap the JSON body, validate variable types/lengths/arrays, reject unknown/deprecated input fields per GraphQL schema, and never pass variable objects straight into NoSQL operators.

### 28.3. Batching and persisted queries

GraphQL batching (when enabled) multiplies operations inside one body; persisted query IDs govern query shapes yet **do not bound variable sizes or resolver cost**. Enforce max operations/batch, cost per operation, and total cost per request/actor.

### 28.4. Never use JSON `maxDepth` for GraphQL ASTs

The JSON envelope may sit at depth=2 while the GraphQL selection tree is very deep. **Two languages mean two separate parsers and budgets**; never confuse JSON decoder limits with GraphQL engine depth/complexity rules.

## 29. NDJSON, JSON streams, multipart, and WebSocket messages

### 29.1. NDJSON

~~~text
{"id":1,"status":"open"}
{"id":2,"status":"closed"}
{"id":3,"status":"open"}
~~~

Newline-delimited JSON consists of **multiple records**, not a single standard JSON document. Enforce:

- Max bytes/line/record.
- Max records/batch.
- Max total stream bytes.
- Max per-record depth/tokens/schema fields.
- Max transaction/DB side effects and processing time.
- Bounded error reporting/partial-failure contract.

### 29.2. Multipart containing a JSON field

An upload with an image file and a JSON metadata field requires **multipart total bytes, per-part bytes, file limits, JSON metadata parser limits, and image processing budgets**. Never configure `maxJsonBody` solely on `application/json` routes and assume multipart metadata is covered.

### 29.3. WebSocket/Socket.IO messages

HTTP request limits in `express.json` do not apply automatically to **WebSocket frames/messages**. Enforce max message/payload sizes at transport, bounded JSON parsing, schema validation, per-connection rates, and backpressure. A single connection can send thousands of tiny messages, blowing total work budgets.

### 29.4. gRPC gateway/JSON transcoding

A gateway may accept JSON and transcode to protobuf, or accept protobuf and map to JSON for logs/tools. Each parser has distinct **message size, nesting/repeated field, and numeric semantics**. Inspect the **transcoding boundary** rather than assuming protobuf limits equal JSON byte limits.

### 29.5. Query/body double parsing

A framework might receive a JSON string inside a query parameter or JSON string field:

~~~json
{
  "payload": "{\"options\":{\"debug\":true}}"
}
~~~

If the app calls `JSON.parse(payload)` a second time, the inner document is a **separate parser boundary** needing its own size/depth/schema limits and authorization. Never mark it trusted merely because the outer JSON passed validation.

## 30. Test oracles: how do you know parser limits actually work?

A **test oracle** is an unambiguous invariant determining pass/fail. For JSON parser limits, asserting only `status != 500` or “request blocked” is **insufficient**.

### 30.1. Oracle categories

| Oracle | Question to prove |
| --- | --- |
| **Ingress** | Does reading stop once the cap is crossed, even with missing/wrong Content-Length? |
| **Decompression** | Are small-wire/large-inflated compressed bodies blocked before huge allocations? |
| **Parser** | Are depth/token/number/duplicate/trailing-data rules enforced on the real parser? |
| **Schema** | Are unknown keys, wrong types, and out-of-bounds arrays rejected? |
| **Authorization** | Does client JSON fail to alter actor/tenant/role or object permissions? |
| **Query work** | Are DB predicates, rows, execution time, and batch fan-out bounded? |
| **Side effects** | Do rejections leave zero DB writes, jobs, notifications, or external calls? |
| **Response** | Stable status/code, no raw payload, stack, or secret? |
| **Availability** | Do CPU/RAM/threads/backlog recover with no retry storms? |
| **Compatibility** | Is valid JSON right at the boundary still accepted properly? |

### 30.2. Fail-closed must happen at the right time

~~~text
BAD:
  parse huge JSON
  -> allocate large object graph
  -> start database operation
  -> check user permission / shape
  -> reject request

BETTER:
  ingress body cap
  -> parser token/depth bounds
  -> strict schema/typed DTO
  -> authorize actor/resource
  -> bounded business work
~~~

A `4xx` returned after data was already written or an external request was sent **does not prove the request was handled safely**.

### 30.3. Never use exact exception messages as oracles

Messages vary across parser versions and can even leak source fragments. Tests should assert **error category/status/public code and absence of side effects**, not exact stack/line/column strings. Public APIs need stable error contracts.

### 30.4. Distinguish FAIL from INCONCLUSIVE

If the test DB is down, test network times out, or CI runner runs out of RAM, do not rush to blame the parser. Mark `INCONCLUSIVE`, reset fixtures, and run the isolated case in a stable environment before classifying.

## 31. Unit tests for strict parsers and shape budgets

Using `strict_json_loads`, `validate_json_shape`, and `validate_preferences` from section 16. Fixtures are synthetic data only, never hitting live servers.

### 31.1. Testing duplicate-key rejection in parser

~~~python
import pytest

def test_reject_duplicate_members():
    raw = b'{"language":"vi","language":"en"}'

    with pytest.raises(JsonContractError):
        strict_json_loads(raw)
~~~

Calling `json.loads` directly instead of the strict helper would fail this test because it keeps the last value. Test the **actual decoder path**, not an unwired helper.

### 31.2. Testing raw bytes cap

~~~python
def test_reject_large_raw_json():
    large = b'{"language":"' + b"a" * (32 * 1024) + b'"}'
    with pytest.raises(JsonContractError):
        strict_json_loads(large)
~~~

This test proves the helper rejects oversized `bytes`, yet **does not measure** how much the proxy/WSGI/ASGI buffered beforehand. Integration tests at real ingress are required.

### 31.3. Testing depth and width in the tree validator

~~~python
def test_reject_excessive_depth():
    value = {"language": "vi"}
    for _ in range(12):
        value = {"nested": value}

    with pytest.raises(JsonContractError):
        validate_json_shape(value)

def test_reject_array_width():
    value = {"items": list(range(33))}

    with pytest.raises(JsonContractError):
        validate_json_shape(value)
~~~

Inputs are built in memory to test the post-check budget without creating unbounded payloads. `MAX_ARRAY=32` in the example validator; real APIs accepting larger batches require their own policy.

### 31.4. Testing strict DTO

~~~python
def test_only_approved_preferences():
    valid = {"language": "vi"}
    assert validate_preferences(valid) == valid

    for invalid in (
        {"language": ["vi"]},
        {"language": None},
        {"language": "vi", "role": "admin"},
        {"tenantId": "other", "language": "en"}
    ):
        with pytest.raises(JsonContractError):
            validate_preferences(invalid)
~~~

This proves only that the DTO excludes privileged fields. Integration tests must **assert actor context and DB state**.

### 31.5. Testing malformed grammar and nonstandard numbers

~~~python
def test_reject_nonstandard_number():
    with pytest.raises(JsonContractError):
        strict_json_loads(b'{"value":NaN}')

def test_reject_bad_syntax():
    with pytest.raises(ValueError):
        strict_json_loads(b'{"value":[1,2}')
~~~

Both `json.JSONDecodeError` and `JsonContractError` inherit from `ValueError` in the example. Never emit raw exception messages in public responses.

### 31.6. Adding query/side-effect tests

~~~text
Given:
  authenticated actor tenant = A
  body includes {"tenantId":"B","language":"vi"}

Expect:
  422 INVALID_REQUEST
  no DB write
  no event/job created
  actor tenant remains A
  no raw JSON in response/log
~~~

Never accept `200` and silently ignore `tenantId` if the contract requires rejecting unknown fields.

## 32. JSON parser limits test matrix

| Category | Fixture/condition | Expected behavior |
| --- | --- | --- |
| Valid minimum | Small valid JSON object matching schema | Accepted, no extra work. |
| Valid boundary | String/item/count at exact max | Accepted per contract. |
| Body max+1 byte | Syntactically valid JSON over size | 413 before costly work. |
| Missing Content-Length | Chunked/streamed request | Counts actual bytes read. |
| Mismatched Content-Length | Transport/server handling | Header not trusted to bypass byte cap. |
| Compressed small wire/large inflated | Sandbox gzip | Inflated cap or 415 if unsupported. |
| Unsupported encoding | Out-of-allowlist Content-Encoding | Rejected, no automatic chain decode. |
| Wrong Content-Type | XML/text/plain to JSON route | 415 per contract. |
| Top-level string/array/null | Valid JSON syntax | Rejected if root must be object. |
| Malformed JSON | Bad quotes/brackets | 400, no side effects. |
| Extra trailing JSON | Two consecutive JSON values | Rejected on single-document endpoint. |
| Whitespace padding | Body mostly spaces | Governed by raw bytes cap. |
| Comments/trailing commas | Extension syntax | Rejected on strict JSON route. |
| Unicode escapes | Valid escaped string | Parsed once, field validated. |
| Invalid UTF-8 | Bad charset bytes | Rejected, no lossy rewrite. |
| `NaN`/`Infinity` | Nonstandard numbers | Rejected under strict grammar. |
| Huge exponent/integer | Exceeds numeric range/precision | Controlled failure, no query. |
| Fractional integer | `pageSize:1.5` | Strict schema rejects. |
| Boolean integer | `pageSize:true` | Strict schema rejects. |
| Depth N-1/N/N+1 | Nested object/array | Boundary matches parser semantics. |
| Wide array | Many items at depth 2 | Array/node cap. |
| Wide object | Many keys at depth 2 | Object/node cap. |
| Long string | Value over token cap | Fails without log amplification. |
| Long property name | Key exceeds contract | Rejected. |
| Many short strings | Large total, small tokens | Byte/node budget. |
| Duplicate root keys | Same name twice | Rejected if forbidden by policy. |
| Duplicate nested keys | Duplicate names in child object | Rejected at all levels. |
| Case variants | `role`/`Role` | No mapper alias bypass. |
| Unknown nested field | Extra key in child DTO | Rejected per schema. |
| Nested NoSQL-like object | Object in scalar field | Never used as query AST. |
| Prototype-sensitive keys | `__proto__`/`constructor` | Never deep-merged into privileged state. |
| JSON Patch privileged path | `/role`, `/tenantId` | Path authz rejects. |
| Batch items exceed max | Many items inside small body | Rejected before side effects. |
| Large GraphQL query string | Small JSON envelope | AST cost limit. |
| GraphQL batching | Multiple operations | Per-batch/per-actor budget. |
| NDJSON | Multiple records | Record/total caps. |
| WebSocket JSON | Many small frames | Message/rate quotas. |
| Queue payload | Stored JSON parsed late | Worker enforces its own policy. |
| Unexpected parse error | Invalid document | Stable error, no raw stack. |
| Slow stream | Slow body delivery in lab | Deadline/cleanup. |
| Retry storm | Repeated invalid commands | Rate/queue/alert budget. |
| Legitimate import | Separate route with higher cap | Passes; opens no other route. |
| Upgrade | New parser/framework version | Regression tests stay accurate. |

### 32.1. Positive tests are mandatory

If a parser config rejects **every request**, “never crashes” tests might stay green while the product is broken. Maintain a valid corpus per use case testing `N-1/N/N+1` boundaries, Unicode, and valid client payloads.

### 32.2. Test actual ingress

Unit-testing `validateJsonBudget` does not verify Express middleware; unit-testing `ObjectMapper` does not verify the Spring converter; testing `json.loads` does not verify the WSGI size cap. Run **integration tests across the real HTTP stack**.

### 32.3. Test with synthetic data

Use synthetic strings, small nested arrays, and bounded compressed fixtures. Never generate unbounded decompression bombs, send them to production, or run against unauthorized shared databases.

## 33. Error handling, logging, and observability

### 33.1. Public error contract

~~~json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Dữ liệu yêu cầu không hợp lệ.",
    "requestId": "req-example-001"
  }
}
~~~

`requestId` is issued by trusted middleware, never taken raw from an unverified header. Never put raw parser exceptions, source frames, DTO contents, or full request bodies into public errors.

### 33.2. Event metadata

~~~json
{
  "event": "json_request_rejected",
  "operation": "profile.update",
  "reasonCode": "JSON_DEPTH_LIMIT",
  "policyVersion": "profile-json-v3",
  "measuredBytes": 32769,
  "limitBytes": 32768,
  "decision": "reject",
  "contentIncluded": false
}
~~~

Values are **illustrative**. Metric labels use fixed enums such as `operation`/`reasonCode`, never full URLs/user fields.

### 33.3. Metrics to measure

- Rejection rate/second by route, actor cohort, policy version.
- Wire/decoded byte distributions of valid requests.
- Parser rejection causes: depth, syntax, tokens, duplicates, body.
- CPU/heap allocations/GC and p95/p99 parse latency.
- Queue backlog/worker saturation/DB query latency/failed jobs.
- Client compatibility regressions after rollout.

### 33.4. Zero events does not mean safe

Zero rejections could mean dropped traffic or a broken collector. Verify **health, coverage, and sampling** before concluding limits are working.

### 33.5. Log amplification and log XSS

A long invalid body can produce stack/raw-body logs larger than the body itself. Never log raw JSON by default; log only stable codes, bounded counts, and request IDs with RBAC/retention. If a dashboard uses `innerHTML` to show logged payloads, monitoring creates a **stored XSS sink**; render strictly as text.

## 34. Case study: small compressed body blows budget after decompression

### 34.1. Context

The gateway inspects only `Content-Length` of a compressed request, while the backend runs middleware that auto-inflates before JSON parsing:

~~~text
POST /api/preferences
Content-Encoding: gzip
wire: small
backend inflated body: above route budget
  -> JSON parser/object allocation
  -> validator finally rejects
~~~

### 34.2. Why is this a defect?

Input is rejected **after** the decoder/parser already spent out-of-policy resources. Repeated requests can create CPU/RAM pressure despite returning 422.

### 34.3. Fix

If request compression is unneeded, **reject Content-Encoding other than identity** and test 415. If needed, enforce **compressed bytes + streaming inflated bytes + time budget**, followed by JSON parser depth/token constraints and schema.

### 34.4. Proper oracle

In a test sandbox, send a compressed fixture within the wire cap whose inflated bytes exceed the budget; verify the decoder **aborts before allocating the full inflated buffer**, with zero DB side effects, zero raw body logging, and clean request/worker cleanup. Measure peak memory/latency, not just status.

### 34.5. Compatibility evaluation

A valid partner might be sending gzip. Never drop global policy blindly; create a protected route/partner exception and measure impact. Critically, **never let an exception widen the whole application**.

## 35. Case study: deep JSON and wide arrays defeat a single limit

### 35.1. Context

An application sets `maxDepth=64` without limiting array length/total nodes. A valid JSON body contains a massive array where each element triggers a DB write.

~~~text
"JSON depth is below 64"
  -> accept giant array
  -> allocate many DTOs
  -> loop over items
  -> DB writes / events flood
~~~

The parser behaved as configured; missing **schema `maxItems`** and **business batch quotas** left the boundary unprotected.

### 35.2. Multi-layer solution

- Pre-parse byte cap and parser token/depth limits where supported.
- Schema enforcing `items` ≤ allowed max, plus per-item types/ranges.
- Per-item authorization and total cost budget.
- Clear transaction/idempotency/partial-failure semantics.
- Rate/concurrency quotas for actors and the DB.
- Output size budgets and minimized logging.

### 35.3. Test both deep and wide

Build **two independent fixtures**: deep JSON with few nodes, and shallow JSON with many items. Test on the real runtime, verifying safe rejection **before DB writes**. Never treat passing a depth test as proof width is bounded.

### 35.4. Async workers change the oracle

An API might return `202 Accepted` and process the batch later. Tests must wait for job completion within timeout and inspect queues/side effects rather than marking PASS solely because HTTP returned success.

## 36. Case study: duplicate keys and gateway/backend divergence

### 36.1. Context

The gateway inspects a JSON request while the backend parses the same raw bytes using a different parser/config:

~~~json
{
  "role": "viewer",
  "role": "admin"
}
~~~

If one layer sees `viewer` while the execution layer sees `admin`, the trust boundary can break. **This is a test scenario**, not an assertion that any specific runtime behaves that way unconditionally.

### 36.2. Detection

Send exact raw JSON bytes in staging; **never reserialize from a map**, because duplicate members vanish. Compare **parser A output, parser B output, schema validation, actor permissions, and side effects**.

### 36.3. Fix

Reject duplicate fields at **ingress/parser tokenization** on security-sensitive routes and ensure downstream does not re-parse bytes with a different policy; use **typed DTOs + server-owned authorization context**. Blocking duplicates does not replace object-level authorization.

### 36.4. Test oracle

Expected outcome is safe rejection before DB, stable reason code, and zero privilege changes. If an API genuinely must accept duplicates, prove **all layers agree on one representation and no permissions are ever read from the raw body**.

## 37. Implementing JSON parser limits step by step

### Step 1 — Inventory all JSON parse paths

Find HTTP controllers, GraphQL endpoints, API gateway conversions, queue consumers, webhook signature verifiers, WebSocket messages, logs, and JSON strings nested inside form/query fields. Do not grep only for `JSON.parse`; framework binders parse prior to handlers.

### Step 2 — Collect valid baselines

Measure wire/decoded bytes, nesting depth, array/item counts, field lengths, parse latency, and memory on **privacy-compliant data**. Never log raw customer bodies just to compute percentiles.

### Step 3 — Classify endpoints by workflow

Separate profile/search, bulk import, GraphQL, webhook, telemetry, and file upload. Pick per-route budgets with owners; enforce a **global ceiling** protecting the system and documented exceptions.

### Step 4 — Configure ingress before body parsers

Limit actual bytes, slow-client timeouts, and concurrency/rates. Decide which layer handles gzip/br, how inflated bytes are measured, and when to reject. Test the real proxy/server path.

### Step 5 — Apply parser-level constraints

Where parsers support them, set max nesting/token/number lengths and duplicate-field policies before parsing. Never ignore an “unsupported” configuration exception and fall back to the default parser **if that constraint is mandatory for the trust boundary**.

### Step 6 — Typed DTOs and schemas

Set `additionalProperties:false` or equivalents on every nested object, strict types, strings, enums, arrays, numeric ranges, and child-depth limits. Never pass the raw request body post-validation into ORM/DB writes.

### Step 7 — Cap downstream operations

Add query predicate counts, max rows, batch quotas, per-actor authorization, worker deadlines, DB timeouts, idempotency, and response size limits. A small JSON body can still create huge work.

### Step 8 — Build positive and negative corpuses

Test valid boundaries, syntactic rejections, duplicate/raw bytes, deep/wide trees, large tokens, gzip expansion, GraphQL complexity, and nested patch permissions. Use test tenants/fixtures and network isolation.

### Step 9 — Canary/rollout measuring compatibility

Watch 413/400/422 rates, latency, heap/GC, rejections by policy version, and impacted legitimate clients. Never disable global limits to solve one compatibility issue; create a **scoped/owned exception** if truly required.

### Step 10 — Maintain across versions

Whenever upgrading frameworks/parsers/serializers, API schemas, or adding endpoints, re-run regression tests and verify the **effective instance**. A safely configured JSON parser in a utility does not prove the framework converter, queue consumer, and logger share the same policy.

### 37.1. Decision table for operations teams

| Situation | Action |
| --- | --- |
| Many valid requests hit 413 after release | Inspect route/size histogram/encoding; adjust in scope without removing global caps. |
| Gzip inflates too much | Reject compressed bodies or enforce a bounded inflater. |
| Unusual parser depth errors | Inspect new features, nested content sources, and capacity; never raise to infinity. |
| 500 from parser exception | Map safe errors, add tests, inspect config and resource exhaustion. |
| 200 yet very expensive queries | Fix query-cost/business limits; parser size is not the root cause. |
| Legitimate bulk job needs large size | Dedicated endpoint/job, async chunks/NDJSON, per-operation quotas. |
| Zero rejection metrics visible | Check instrumentation/traffic/collector health before concluding. |

## 38. Common misconceptions about JSON parser limits

**“Setting max `Content-Length` to 32 KiB is enough.”** No. The header does not replace counting actual bytes; gzip or middleware can yield far larger post-decode representations.

**“Capping body bytes guarantees we won't run out of RAM.”** Not strictly. Parsers/DTOs create object graphs, copies, and logs; peak memory can exceed wire bytes substantially.

**“Only `maxDepth` is needed to prevent JSON DoS.”** No. Shallow wide arrays/objects, huge strings, or floods of small requests can still exhaust resources.

**“Post-parse validation protects the parser stage.”** No. Depth/node checks after `JSON.parse` run only after the parser spent resources building the tree. Ingress/tokenizer limits are needed.

**“Streaming parser means the whole system never buffers.”** No. Serializers/DTO mappers or handlers may still materialize full trees/lists; inspect actual dataflow.

**“Large bodies are always dangerous; small bodies are always safe.”** No. Complex query filters, batch actions, or GraphQL queries can be tiny yet trigger massive DB/worker work.

**“JSON is a data format, so injection is impossible.”** No. Nested objects can become NoSQL operators, strings can become SQL identifiers, URLs, template source, or HTML sinks.

**“The parser already parsed valid JSON, so input is validated.”** No. JSON grammar checks neither role, tenant, query-cost, enums, null semantics, nor unknown fields.

**“Express `strict:true` equals strict JSON Schema.”** No. It governs only root parsing behavior in middleware; it does not guard nested types, per-field sizes, or authz.

**“`express.json({limit})` applies to WebSockets and multipart.”** No. WebSocket messages and multipart file/field parsing are separate pipelines.

**“Enabling `inflate:true` with a wire-size limit is enough.”** No. Know which representation the library measures, whether a hard inflated-size cap exists, and test the real pipeline.

**“Flask `MAX_CONTENT_LENGTH` caps JSON nesting automatically.”** No. It limits request content size, not JSON trees or query ASTs.

**“Pydantic validation protects the parser before reading the body.”** No. On auto-bind routes, frameworks generally parse the body before model validation; add ingress/stream budgets.

**“Python JSON is always strict on NaN/Infinity.”** No. `json.loads` has behaviors/extensions to check; use `parse_constant` to reject.

**“Jackson `maxStringLength` equals total JSON size.”** No. It caps single tokens of that class, not replacing raw/inflated document byte caps.

**“One hardened `ObjectMapper` applies to every Spring API.”** Not if converters/clients/jobs use separate instances; verify effective ObjectMapper/JsonFactory.

**“ASP.NET Core has `MaxDepth`, so every `Dictionary` is schema-validated.”** No. `MaxDepth` is a parser setting; DTOs/unknown fields and business rules sit at another layer.

**“Go `DisallowUnknownFields` blocks duplicate keys automatically.”** No. It rejects unknown struct fields in matching contexts; test duplicate handling separately.

**“PHP `json_decode(depth)` limits array item count.”** No. It targets nesting depth per parser semantics, not width/items/bytes.

**“An HTTP 413 proves zero resources were consumed.”** No. Bodies might be buffered/decompressed before the limit triggers; measure stage and memory/CPU.

**“An HTTP 422 proves zero side effects.”** No. Late validation can follow DB writes/queue events; assert pre/post state.

**“Status 200 means input was valid.”** No. Out-of-contract requests can widen queries or mutate privileged fields while still returning 200.

**“Rejecting `__proto__` eliminates prototype pollution.”** No. Risk depends on deep merge/mapping, reserved keys, and object models; use typed DTOs and approved properties.

**“Blacklisting `$ne` prevents NoSQL injection.”** No. Keep raw objects out of query grammar; construct filters on the server from enums/typed fields.

**“`Content-Type:application/json` proves bytes are valid JSON.”** No. Media type is merely a client claim; parser and schema must verify.

**“GraphQL query depth equals JSON nesting depth.”** No. GraphQL query ASTs and JSON envelopes/variables use separate parsers and limits.

**“If request JSON is bounded, the response is guaranteed small.”** No. Short inputs can return vast row counts or build huge entity graphs.

**“JSON from DB/queues is already trusted.”** No. It may originate from an earlier upload/partner and be re-parsed inside a higher-privilege worker.

**“Zero 500s in fuzz tests means safe.”** No. Verify timely 4xx, positive behavior, authz, query ASTs, and zero side effects.

**“Just raise limits when customers hit errors.”** No. Measure legitimate workloads, isolate routes, and grant owned/monitored/quota-bounded exceptions rather than turning off global protections.

**“Using raw JSON body as a metric label aids debugging.”** No. It leaks PII/secrets, blows up cardinality, causes log amplification, and risks stored XSS in dashboards.

**“One parser limit policy works across all library versions without testing.”** No. Defaults, capabilities, and semantics change; tie configs to deployed versions and regression suites.

**“HTTP timeouts ensure DB/parser execution stopped.”** No. Enforce real cancellation, worker deadlines, and cleanup; client disconnects may not stop background work.

## 39. Pre-merge and deployment checklist

1. **Ownership:** Do APIs/routes have clear owners, policy versions, and deployment targets?
2. **Sources:** Are HTTP, GraphQL, multipart, WebSocket, queues, logs, and JSON-in-string all inventoried?
3. **Contract:** Are root JSON type, required fields, and media types documented?
4. **Content-Encoding:** Is gzip/br either blocked or bounded by policy?
5. **Wire bytes:** Do edge/server enforce real byte caps rather than trusting headers?
6. **Inflated bytes:** Does decompression enforce a hard output cap before full allocation?
7. **Slow clients:** Are body read deadlines and request concurrency limits configured?
8. **Parser instance:** Is the exact runtime parser/converter instance identified?
9. **Parser version:** Are dependency version options, defaults, and behaviors known?
10. **Parser depth:** Is max depth configured where supported by the parser?
11. **Token limits:** Are max string/number/name tokens enforced where available?
12. **Total nodes:** Is a node/field count budget enforced at the proper layer?
13. **Array width:** Are `maxItems` and per-route batch limits defined?
14. **Object width:** Are `maxProperties`/unknown-key policies set for nested objects?
15. **Key length:** Are property-name length/grammar bounded?
16. **String length:** Are per-field lengths and total encoded size bounded?
17. **Unicode:** Are UTF-8/invalid sequences and normalization stages defined?
18. **Numbers:** Are integer strictness, precision/scale, ranges, and exponent handling checked?
19. **Nonstandard syntax:** Are comments/trailing commas/`NaN`/`Infinity` governed by contract?
20. **Duplicate keys:** Does parser ingress reject them if required by policy?
21. **Casing:** Are field aliases/case-insensitive binding prevented from bypassing DTOs?
22. **Trailing content:** Do single-JSON-document endpoints reject extra values?
23. **Parse-once:** Is there no hidden double parsing with differing parser/config?
24. **DTO:** Are typed schemas used and commands built solely from approved fields?
25. **Unknown fields:** Is the reject/ignore policy tested across all nested nodes?
26. **Strict types:** Are boolean/string/float coercions blocked for privileged integers?
27. **Missing/null:** Do defaults avoid unbounded queries or dropped permissions?
28. **Authentication:** Is actor identity never read from raw JSON?
29. **Authorization:** Are role/tenant/resource scopes checked independently of schema?
30. **Mass assignment:** Are raw JSON objects never deep-merged into entities/config?
31. **Prototype pollution:** Are reserved keys and actual merge paths tested?
32. **JSON Patch:** Do canonical paths/operations enforce authz and atomicity?
33. **NoSQL:** Are users barred from choosing raw operators/query ASTs?
34. **SQL:** Are values bound and identifiers/directions server-allowlisted?
35. **GraphQL:** Are separate query depth/complexity/batch budgets configured?
36. **DB budgets:** Are max rows, query time, and predicate/join/scan costs bounded?
37. **Jobs:** Are per-request/actor side effects, concurrency, and retries bounded?
38. **Response:** Are serialization depth/size and pagination/quotas appropriate?
39. **Output encoding:** Is JSON-to-HTML/script/URL handled in context?
40. **Error mapping:** Do 400/413/415/422/429 match the public API contract?
41. **No disclosure:** Do errors/logs omit raw input, secrets, and stack traces?
42. **Observability:** Are reason codes/policy versions, bytes, depths, and rates measured?
43. **Metrics privacy:** Are full URLs/user inputs excluded from labels?
44. **Health:** Are collectors/gateway limits monitored and alerted if broken?
45. **Unit tests:** Are strict parser/shape/schema and numeric boundaries tested?
46. **Integration tests:** Are actual ingress/middleware/converters exercised?
47. **Decompression tests:** Are wire vs inflated limits verified in the lab?
48. **Parser differentials:** Do gateway and backend interpret security fields identically?
49. **Side-effect oracle:** Do rejected requests produce zero DB writes/jobs/network calls?
50. **Positive corpus:** Is valid JSON near thresholds still accepted?
51. **Resource tests:** Are CPU/heap/GC/timeout behaviors measured within budget?
52. **Failure cleanup:** Do client aborts/parser errors avoid leaving hung workers?
53. **Rollout:** Are canary, compatibility, rollback, and exception policies defined?
54. **Dependency upgrades:** Do parser/framework changes trigger the regression suite?
55. **Documentation:** Are limits, units, and semantics documented per route?
56. **Defense in depth:** Are limits never treated as replacements for authorization and injection-safe APIs?

### 39.1. Checklists must cite evidence

In pull requests, for high-risk fields record **route/path, limit and unit, parser/config instance, test name, policy version, and status**. Without empirical proof for compressed requests, never tick “Inflated bytes: PASS” just because the gateway configured `maxBodySize`.

### 39.2. Sample mini-review comment

~~~text
Concern: Profile JSON route has 32 KiB request cap, but no
  verified depth/duplicate-key policy at the actual mapper.
Evidence: HTTP body middleware config exists; DTO parser
  provider/version and secondary JSON.parse paths not checked.
Action: Verify effective converter, add strict DTO and
  bounded syntax/duplicate/depth tests at actual ingress.
Status: NEEDS_VERIFICATION, not "exploited".
~~~

The comment notes a hypothesis needing verification; never assign incident severity or claim exploitation without evidence of behavior/impact.

## 40. Self-assessment questions

**Question 1.** Why does a 32 KiB JSON body limit not automatically protect RAM in all cases?

**Answer:** Parsers and frameworks may retain multiple copies, decoded strings, object graphs, DTOs, and logs; compressed bodies can also inflate much larger. Multiple budgets and concurrency-aware memory profiling are needed.

**Question 2.** How do depth limits and array length limits differ?

**Answer:** Depth caps nesting levels of objects/arrays, whereas array length caps sibling children at one level. Shallow, wide JSON can still consume massive resources.

**Question 3.** Why does a post-parse tree walker not replace a parser-level depth guard?

**Answer:** By the time the walker runs, the parser has already built the tree and spent CPU/RAM. Parser-level limits halt earlier before deep allocations or oversized tokens occur.

**Question 4.** Is `Content-Length` trustworthy enough as the sole limit?

**Answer:** No. The header may be missing or transport behavior may differ; count actual bytes read and enforce limits per real representation.

**Question 5.** When supporting gzip requests, which budgets must be checked?

**Answer:** Compressed wire bytes, decompressed bytes before full buffering, CPU/time, JSON parser tokens/depth, and schema/business work. Never rely solely on expansion ratio.

**Question 6.** Does Express `strict:true` block unknown nested fields?

**Answer:** No. It governs root parsing behavior in middleware; unknown fields must be checked by a DTO/schema validator, and raw bodies must never be copied onto entities.

**Question 7.** What does Flask `MAX_CONTENT_LENGTH` address?

**Answer:** It caps request content size across Flask/Werkzeug request APIs; it does not set max JSON depth, array counts, numeric ranges, or query costs.

**Question 8.** Does a FastAPI Pydantic model protect the parser before reading the body?

**Answer:** With auto-binding, the framework normally parses the body before model validation. Early byte caps require proxy/ASGI middleware or a streaming handler.

**Question 9.** When is Jackson `StreamReadConstraints` effective?

**Answer:** On supported versions, it sets tokenizer limits such as depth/string/number token length. It must be attached to the `JsonFactory` actually used by the `ObjectMapper`/HTTP converter.

**Question 10.** Does System.Text.Json's `MaxDepth` replace object property-count limits?

**Answer:** No. Depth does not limit sibling counts or business batch operations; DTO/schema/array/node quotas are still needed.

**Question 11.** Why must the Go handler decode a second time and expect `io.EOF`?

**Answer:** To ensure the request contains exactly one JSON document without a second value or trailing non-whitespace garbage. Reading through the bounded reader also enforces the total body byte cap.

**Question 12.** What caution applies to PHP `json_decode($raw, true, ...)` with empty arrays/objects?

**Answer:** With `assoc=true`, both JSON objects and arrays become PHP arrays; if distinguishing root `{}` from `[]` is required, use `stdClass` mode or an appropriate parser/schema.

**Question 13.** Why can duplicate keys be dangerous?

**Answer:** Gateway/backend or validator/mapper may pick different values. One layer validates a permission field while a later layer executes another value, creating a parser differential that can breach trust boundaries.

**Question 14.** Does `JSON.parse` inherently cause prototype pollution?

**Answer:** Not as a blanket rule. Risk typically lies in downstream consumption/deep merging/assigning object keys; use typed DTOs and inspect actual mapping paths.

**Question 15.** Why does a tiny body not mean a cheap DB request?

**Answer:** A short nested filter, GraphQL query, or batch operation can trigger extensive DB scans/resolver calls. Separate query/operation cost budgets are needed.

**Question 16.** Does HTTP 422 prove zero unauthorized changes occurred?

**Answer:** No. If validation runs after DB/queue side effects, mutation can still occur. Integration tests must verify pre/post state and side effects.

**Question 17.** Why does GraphQL require limits beyond the JSON parser?

**Answer:** The JSON envelope/variables hit one parser, while the GraphQL query string has its own AST/selection/resolver complexity. Low JSON depth does not prevent expensive GraphQL queries.

**Question 18.** What should be done if a valid import needs a body larger than the global cap?

**Answer:** Use a dedicated route/job profile with authorization, bounded decoding, batch/node/query limits, async processing, monitoring, and an owner; never disable caps across all endpoints.

**Question 19.** What should be kept in parser error logs?

**Answer:** Request ID, operation/route template, reason/policy version, bounded counts, and status. Never log full malformed JSON, stacks, secrets, or user PII by default.

**Question 20.** Why must tests run against the real HTTP stack?

**Answer:** Unit-testing a parser helper does not prove proxies, framework middleware, or model binders actually invoke that helper and limit. Testing real ingress verifies enforcement at the right stage.

## 41. Summary

**JSON parser limits** are not a single maximum byte figure for HTTP bodies. A sufficiently strong policy must cover **bytes on the wire and after decompression, depth, token lengths, keys/arrays/nodes, numeric semantics, duplicate members, parser timing, and downstream work**. Limits enforced only post-parse must be understood with their blind spots; framework limits must be verified on the **effective parser instance and middleware ordering**.

**Implementation workflow:** define the API contract and valid data → enforce ingress/decompression caps before parsing → apply parser-level depth/token constraints where supported → validate strict typed DTOs across nested fields → authorize actor/resource → construct queries/operations using server-owned grammar → bound DB, workers, responses, and logs → test with synthetic boundary fixtures and side-effect oracles → roll out while watching compatibility and re-verify on framework upgrades.

This applies the principle of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module: **less-trusted data must never dictate interpreter syntax, privileges, or unbounded workload**. Parser limits supply **resource guardrails**, while **parameterization, strict schemas, authorization, and context-aware output encoding** defend the injection boundary; both groups of controls must be verified on real execution flows.

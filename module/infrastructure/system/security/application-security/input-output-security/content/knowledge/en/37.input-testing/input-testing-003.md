# Testing oversized, deeply nested, and malformed payloads

Input payloads are not dangerous solely because they contain wrong values. A request can be well-formed yet oversized, deeply nested, packed with too many elements, or crafted to force a parser to consume more CPU and memory than expected. Malformed payloads can also cause proxy, framework, and application layers to interpret the same data differently.

Input testing must prove that the application safely handles all three groups: payloads exceeding size limits, overly deep or complex payloads, and syntactically/encoding-malformed payloads. The objective is early rejection, per-layer resource limits, zero side effects on parse failure, and consistent error responses. Schema checks after parsing do not substitute for parser limits, because resources may already have been exhausted during parsing.

## 1. Distinguishing the three payload groups to test

| Group | Examples | Primary risks |
|---|---|---|
| Oversized | Body exceeding byte limit, oversized file, very long text field | Exhausting memory, disk, bandwidth, or connections |
| Deeply nested / overly complex | Deeply nested objects, huge arrays, excessive nodes/parts | Slow parsing, stack/resource exhaustion, expensive validation |
| Malformed | Invalid JSON/XML syntax, bad UTF-8, invalid percent-encoding, multipart missing boundary | Parser exceptions, parser differentials, validation bypass, or inconsistent error handling |

These three groups can combine. A JSON body can be both large and deeply nested; a multipart body can contain thousands of small parts; an XML document can be structurally valid yet force the parser to expand entities or access external resources. Tests should exercise each dimension individually as well as representative combinations.

## 2. Defining limits at each boundary

There is no single `max body size` protecting the entire request pipeline. A request traverses multiple layers, each with its own resources, parsers, and semantics:

1. CDN, load balancer, or reverse proxy receiving bytes from the network.
2. HTTP server handling the request line, headers, and body stream.
3. Middleware decompressing, decoding charset, or transforming representation.
4. Body parser constructing objects, fields, or file parts.
5. Schema validator checking types, lengths, depth, and cross-field rules.
6. Business logic calling databases, filesystems, queues, or external services.

Set appropriate limits at each layer. A proxy can block an overall body, yet knows nothing about field count or JSON depth. A schema validator knows field lengths, yet runs only after the parser has constructed the structure. A multipart parser needs separate limits for files, fields, parts, and per-part headers.

Limits should be grounded in business requirements and actual measurements. For example, a profile update endpoint may need only a few tens of kilobytes; a document import endpoint may need a higher limit and dedicated streaming processing. Do not apply a single very high threshold across all routes.

## 3. Measuring size in bytes, not just characters

HTTP bodies are transmitted as bytes. Unicode character counts and UTF-8 byte counts are not the same: a single character can take multiple bytes. Therefore, request body limits must be enforced on actual received bytes; per-field character limits are an additional rule applied after decoding.

Example in JavaScript:

~~~js
const value = 'Xin chào';
const characterCount = [...value].length;
const byteCount = Buffer.byteLength(value, 'utf8');
~~~

Do not rely solely on `Content-Length`: the header may be absent in streaming/chunked requests, untrustworthy across intermediate proxies, or unreflective of decompressed size. The server must count actual bytes while reading the stream and stop when the limit is exceeded.

If `Content-Encoding` such as `gzip` or `br` is accepted, limit both incoming compressed bytes and decompressed bytes. A small compressed body can expand dramatically. Bound compression ratios, decompression time, and total decompressed bytes as supported by the stack; if an endpoint does not need compressed requests, reject that encoding.

## 4. Defining per-endpoint request budgets

An API contract should explicitly list testable limits:

| Component | Example limits to configure |
|---|---|
| Request line and URL | URL length, query parameter count |
| Request headers | Total header bytes, header count, individual value length |
| Overall body | Maximum bytes before and after decompression |
| JSON | Bytes, nesting depth, object key count, array item count, string length |
| URL-encoded form | Bytes, parameter count, key/value length, nesting if supported by parser |
| Multipart | Total bytes, part count, file count, file size, field count/size, part header size |
| XML | Bytes, depth, element/node count, attribute count, text size, and entity policy |
| Post-parse processing | CPU/time budget, query count, file count, and side-effect count |

Limits must be tested on both normal and error requests. For instance, a 64 KiB body is accepted while 64 KiB + 1 byte must be rejected; a field at exact max length must be handled consistently compared to one exceeding the limit by one character or byte.

## 5. Testing oversized payloads

Basic test cases:

- Empty body, small body, and body exactly at the limit.
- Body exceeding the limit by exactly one byte.
- Body several times larger than the limit while staying safe for the test environment.
- Body without `Content-Length` or sent via chunked transfer.
- Declared `Content-Length` mismatching actual byte count.
- Multiple concurrent requests, each approaching the limit.
- Long text fields, long field names, large arrays, and many query parameters.
- File uploads right at the limit and above the limit.
- Compressed bodies whose decompressed size exceeds the threshold.

There is no need to send massive payloads to prove the control works. Use sizes just below, right at, and just above the limit; measure time, memory, and responses. Large-scale stress tests should run separately in a controlled environment to avoid affecting shared systems.

When a body exceeds the limit, the server should stop reading/parsing early as supported by the framework, release streams/sockets properly, and return `413 Content Too Large`. Do not store a partial payload as if it were a valid request and do not execute business logic.

## 6. Configuring bounded body parsers

Express example for an endpoint that accepts only JSON and does not require compressed request bodies:

~~~js
app.post(
  '/api/profile',
  express.json({
    type: 'application/json',
    limit: '64kb',
    strict: true,
    inflate: false
  }),
  (req, res) => {
    const input = validateProfile(req.body);
    return res.json(await updateProfile(input));
  }
);
~~~

In this example, `limit` caps the body read by the parser; `inflate: false` rejects bodies with a content encoding requiring decompression. If the product requires `gzip`/`br`, enable support deliberately and verify the decompressed limit of the exact middleware version. The proxy still needs incoming byte limits and timeouts.

`strict: true` in Express's JSON parser restricts top-level JSON to objects or arrays. It does not restrict depth, key count, or individual field sizes. Those limits must be enforced by a parser supporting depth/token limits or an appropriate check before building large structures.

Do not install one broad global parser for all endpoints if some routes accept multipart, XML, or raw bytes. Choose the parser per endpoint `Content-Type`, reject unsupported media types, and do not fall back to another parser when parsing fails.

## 7. Testing JSON depth and complexity

JSON can be syntactically valid yet overly deep or large. For example, objects nested across many layers, arrays with huge numbers of items, or objects with tens of thousands of keys.

Dimensions to test:

- Maximum nesting depth of objects and arrays.
- Total node/token count in the document.
- Number of keys in a single object and total keys.
- Number of elements in each array and total elements.
- Length of each string and total string length.
- Count and magnitude of numeric values.
- Duplicate keys and keys outside the schema.

Checking depth after `JSON.parse` finishes can help business validation, but does not protect the parser from the cost already incurred while constructing objects. For untrusted data, prefer a parser/tokenizer that aborts when exceeding depth, token count, or string length, combined with a body byte limit upstream.

If using a parser without depth limit support, consider switching parsers or using streaming/token-based validation. Scanning JSON with a regex is not a safe parser because brackets can appear inside strings, escape sequences, and Unicode.

## 8. Recursive schema validation after parsing

Once the parser has built a structure within bounds, the schema must check nested objects and arrays as well—not only top-level fields.

Example simple schema:

~~~js
const orderSchema = {
  type: 'object',
  additionalProperties: false,
  required: ['items'],
  properties: {
    items: {
      type: 'array',
      maxItems: 50,
      items: {
        type: 'object',
        additionalProperties: false,
        required: ['sku', 'quantity'],
        properties: {
          sku: { type: 'string', maxLength: 40 },
          quantity: { type: 'integer', minimum: 1, maximum: 20 },
          options: {
            type: 'array',
            maxItems: 10,
            items: { type: 'string', maxLength: 30 }
          }
        }
      }
    }
  }
};
~~~

This is an illustrative JSON Schema-style definition. The validator must be configured with appropriate limits and the schema should not allow unbounded recursive references. `maxItems`, `maxLength`, `additionalProperties: false`, and `required` fields help constrain data shape; body/depth/token limits are still needed at the parser.

Do not automatically coerce types or drop invalid fields and proceed if doing so changes the meaning of the request. Define clearly whether unknown fields are rejected or ignored, how duplicate keys are handled, and whether `null` differs from a missing field.

## 9. Duplicate JSON keys and parser differentials

A JSON object can contain the same key multiple times in raw text. Different parsers or libraries may keep the first value, the last value, or behave differently. If the WAF, gateway, and application do not agree, one layer may inspect one value while a downstream layer uses another.

For critical fields such as `role`, `tenantId`, `amount`, `permissions`, or `redirect`, reject duplicate keys at the parse layer or use a parser with a clear duplicate policy. Do not rely on the default output of `JSON.parse` if duplicates need to be detected, because the parsed object no longer preserves how many times a key appeared.

Test duplicate keys at nested positions, not only in the top-level object. Align parsers and policies across gateway, service, and consumer; do not let one layer canonicalize differently from another.

## 10. Testing URL-encoded forms and query parameters

Form parsers can construct nested objects depending on configuration. A request containing many keys, repeated keys, or bracket-syntax field names can produce deep structures and many nodes.

Test:

- Parameter counts just below, equal to, and above the limit.
- Long keys/values, empty keys, and empty fields.
- Scalar keys repeated multiple times.
- Deeply nested bracket notation if the parser supports nested objects.
- Malformed percent-encoding such as `%`, `%2`, or invalid UTF-8 byte sequences.
- Plus signs (`+`), `%2B`, Unicode characters, and double-encoding.
- Field names with dots, brackets, or special keys per parser semantics.

Configure `parameterLimit`, cap body bytes, and run the parser in simple mode if nested forms are unnecessary. For scalar parameters, reject repeated keys; for list parameters, cap element count and validate each element.

Do not decode percent-encoding multiple times. Parse URL/form data exactly once using a standard library, then validate the decoded value. If proxy and application layers decode different numbers of times, there is a risk of validation bypass.

## 11. Testing multipart and file uploads

Multipart involves more than a single file size limit. A request can contain many tiny parts, very long text fields, long filenames, or large part headers.

Configure and test separately:

- Total body bytes.
- Maximum file count.
- Size of each file.
- Number of text fields and size of each field.
- Total part count.
- Field name and filename length.
- Header size of each part.
- Upload duration and concurrent uploads.

A boundary must be present and the body must conform to multipart syntax. Test missing, malformed, duplicated, or improperly terminated boundaries; the parser must reject them and clean up temporary files. Do not split multipart manually by searching for the boundary string in the body.

Example Multer configuration:

~~~js
const upload = multer({
  storage: multer.diskStorage({
    destination: '/srv/app/quarantine',
    filename: (_req, _file, callback) => {
      callback(null, crypto.randomUUID());
    }
  }),
  limits: {
    fileSize: 10 * 1024 * 1024,
    files: 3,
    fields: 10,
    parts: 13,
    fieldNameSize: 100,
    fieldSize: 16 * 1024
  }
});
~~~

These numbers are examples only. Check the documentation of your middleware version to understand the exact semantics of each limit, behavior when thresholds are exceeded, and temporary file cleanup. Uploaded files still require real content verification, storage outside the web root, and processing in a quarantine area.

## 12. Testing XML and safe parsers

XML has numerous parser features that can increase cost or open external resource access if misconfigured. Beyond body byte limits, testing should include:

- Malformed documents: missing closing tags, improper nesting, invalid attributes.
- Element depth, node count, attribute count, and text length.
- DTDs and external entities must be disabled unless the application has an explicit use case.
- Prevent the parser from accessing external files or URLs via entities/resolvers.
- Limits on entity expansion, parse time, and memory.
- Namespaces, encoding declarations, and invalid byte sequences.

Use an XML parser configured securely, disabling DTDs/external entities and setting depth/node/size limits if supported by the library. Do not use regexes to filter `DOCTYPE` or entities before parsing; the parser may interpret syntax differently from the filter.

If an endpoint does not need XML, reject XML media types. If needed, accept only specific XML media types and validate against a schema after safe parsing.

## 13. Malformed encoding and syntax errors

Malformed input must not crash the process, expose stack traces, or proceed with a partially decoded value. Cases to test:

- JSON with missing brackets, trailing commas, unclosed strings, or invalid escape sequences.
- UTF-8 with invalid continuation bytes, truncated sequences, or unsupported encodings.
- Incomplete percent-encoding or invalid byte representations.
- Multipart missing boundaries, unclosed delimiters, or malformed part headers.
- Malformed XML, encoding declarations mismatching bytes, and forbidden entities.
- `Content-Type` mismatching the body or unsupported charsets.
- Unsupported `Content-Encoding`, corrupted compressed data, or truncated streams.

Specify accepted charsets explicitly. For JSON APIs, UTF-8 is typically required; reject invalid byte sequences rather than silently substituting replacement characters if doing so can alter the checked value.

Do not try multiple parsers or charsets sequentially until one succeeds. Automatic fallback can cause the gateway and application to interpret the same request differently.

## 14. Timeouts and post-parse resource limits

A payload can be small yet CPU-intensive to parse, validate, or process. Size limits must be paired with:

- Request read timeouts and parser execution timeouts.
- CPU or concurrency limits for heavy parsing tasks.
- Limits on node count, element count, and recursion depth.
- Limits on database queries and outbound service calls.
- Limits on output size after transformation/decompression.
- Cancellation when the client disconnects, while still cleaning up resources properly.

Do not run heavy synchronous work on the event loop or request threads if it can stall the entire service. For large imports, use streaming or background jobs with quotas instead of parsing everything into RAM inside a single request.

Timeouts do not replace byte/depth limits. A parser can consume significant memory before timing out; conversely, a small payload triggering an expensive business loop may need its own execution budget.

## 15. Checking errors and guaranteeing no side effects

When parsing or validation fails, the request must stop before updating the database, writing permanent files, emitting events, or calling payment/email providers.

A sound pipeline:

1. Check method, media type, headers, and request size.
2. Read stream with byte limits and timeout.
3. Decode under supported charset; decompress with bounds if permitted.
4. Parse using a parser with depth/token/part limits.
5. Validate schema, field lengths, enums, and cross-field rules.
6. Verify authentication, authorization, and business invariants.
7. Only then perform side effects inside a controlled transaction or workflow.

Error responses should be consistent:

| Case | Commonly used HTTP status |
|---|---|
| Body exceeds limit | `413 Content Too Large` |
| Malformed JSON/XML/form/multipart | `400 Bad Request` |
| Unsupported media type or charset | `415 Unsupported Media Type` |
| Parsed successfully but invalid schema/fields | `400` or `422 Unprocessable Content` per API contract |
| Rate limit or quota exceeded | `429 Too Many Requests` |
| Parser/service temporarily unavailable | Appropriate `5xx`, never masquerading as input error |

Do not return raw parser exceptions, stack traces, internal paths, or full payloads to clients. Log request ID, route, parser, error category, and redacted sizes; do not record tokens, passwords, or sensitive content.

## 16. Boundary and malformed test suite

For each limit, build a three-point test set: just below, exactly at, and just above the limit. For instance, if `maxItems = 50`, test 49, 50, and 51 elements. For body byte limits, test actual encoded bytes, not just character count.

| Area | Valid cases | Cases to reject |
|---|---|---|
| Body | Below/at byte limit | Exceeding byte limit, slow stream timeout |
| JSON | Valid schema, depth and item count within bounds | Malformed, too deep, too many tokens, duplicate keys if disallowed by policy |
| Form | Valid parameters and count within bounds | Duplicate scalar, too many keys, bad percent-encoding |
| Multipart | Valid boundary, file/field within limits | Bad boundary, too many parts, oversized file/field |
| XML | Valid document, compliant DTD policy | Malformed, forbidden DTD/entity, depth/node limits exceeded |
| Encoding | Valid UTF-8 per contract | Bad byte sequences, unsupported charset, double decode |
| Concurrency | Concurrent requests within quota | Burst exceeding quota, timeouts, worker saturation |

Beyond status codes, verify:

- Zero database writes, file publishes, queue events, or external calls when input is rejected.
- Memory/CPU/latency remain within expected budgets.
- Connections, streams, temporary files, and parser resources are released.
- Error responses contain no stack traces or sensitive data.
- Proxy, gateway, and application agree on body, encoding, and duplicate-field interpretation.

## 17. Fuzzing and property-based testing

Fuzzing helps find malformed combinations that handwritten tests easily miss. Prioritize fuzzing parser boundaries and schema validators in a resource-bounded test environment.

Useful strategies:

- Mutation-based fuzzing: alter bytes, delimiters, escape sequences, boundaries, and encodings of valid samples.
- Grammar-based fuzzing: generate JSON, XML, forms, or multipart per grammar, then vary depth, node count, and nesting.
- Property-based testing: generate diverse valid/invalid structures and check validator invariants.
- Differential testing: compare how the proxy, parser, and application interpret the same corpus.
- Regression corpus: retain samples that caused bugs to re-run after parser upgrades.

Properties to verify:

- Out-of-bounds input is always rejected before business side effects.
- Parsers never crash the process on malformed input.
- Every accepted input has a structure within published limits.
- Parsing the same request across instances of the same version yields consistent results.
- Rejection leaves no temporary files or open transactions behind.
- Time and memory do not grow uncontrollably with depth/item count within the accepted range.

Fuzzers can generate huge inputs or hang parsers. Run them in isolated containers/workers with CPU/memory/time limits, cap test case counts, and do not use sensitive production data.

## 18. Test example with Supertest

Illustrative test checking the body limit for an Express route configured with `express.json({ limit: '64kb' })`:

~~~js
import request from 'supertest';
import { app } from '../app.js';

describe('POST /api/profile body limits', () => {
  it('accepts a body within the configured limit', async () => {
    const response = await request(app)
      .post('/api/profile')
      .set('Content-Type', 'application/json')
      .send({ displayName: 'An' });

    expect(response.status).toBe(200);
  });

  it('rejects a body larger than the configured limit', async () => {
    const body = { note: 'x'.repeat(70 * 1024) };
    const response = await request(app)
      .post('/api/profile')
      .set('Content-Type', 'application/json')
      .send(body);

    expect(response.status).toBe(413);
  });
});
~~~

This test demonstrates a body larger than the limit; when testing exact byte boundaries, serialize JSON to a `Buffer` and measure `Buffer.byteLength` to craft samples one byte below, exact, and one byte above. Also verify that the framework's error middleware maps entity-too-large errors to 413 and does not execute the route handler.

For depth, duplicate keys, and malformed UTF-8, construct raw byte bodies instead of using `.send(object)`, because the client test library serializes objects and may strip out the malformed structure you want to test. Use a parser test harness capable of sending raw bytes with timeouts.

## 19. Common testing mistakes

| Wrong approach | Why it is insufficient | Better approach |
|---|---|---|
| Testing only post-parse field schemas | Parser already consumed resources before validation | Enforce byte/depth/token limits at the parser |
| Checking only `Content-Length` | Header can be missing or not reflect decompressed bytes | Count actual stream bytes and cap decompressed size |
| Capping only total body size | A small body can still contain many fields/nodes | Limit parameters, parts, nodes, depth, and item counts |
| Testing only malformed JSON | Form, multipart, XML, and encodings have separate parsers | Test every media type the endpoint supports |
| Testing only one extreme huge payload | Does not pinpoint exact boundaries and near-limit behavior | Test below, at, and above each limit |
| Using regex to check nesting | Does not understand strings, escapes, and grammar | Use a proper format parser/tokenizer |
| Falling back to another parser/charset on error | Creates parser differentials | Reject representations violating the contract |
| Asserting only HTTP 400/413 | Request may have caused side effects before failing | Inspect database, files, queues, and external calls |
| Running unbounded fuzzing | Fuzzer can exhaust the test environment itself | Sandbox, quotas, and timeouts |

## 20. Implementation and testing checklist

- [ ] Define body/header/query limits per endpoint.
- [ ] Count actual bytes; do not rely solely on `Content-Length`.
- [ ] Bound both compressed and decompressed bytes; set decompression timeouts.
- [ ] Configure parsers for supported `Content-Type`, charsets, and encodings.
- [ ] Enforce JSON depth/token/key/array/string limits before or during parsing where possible.
- [ ] Validate nested objects/arrays against schema after parsing; bound recursion and item counts.
- [ ] Detect duplicate keys/parameters per policy and align across layers.
- [ ] Bound form parameters, multipart files/fields/parts/headers, and XML nodes/depth.
- [ ] Disable DTDs/external entities and external resolvers in XML parsers when unneeded.
- [ ] Reject malformed encoding, invalid syntax, and unsupported media types; do not fall back across parsers.
- [ ] Return appropriate 400/413/415/422/429 responses; never expose parser stack traces.
- [ ] Ensure parse/validation failures happen before any side effects.
- [ ] Clean up streams, transactions, temporary files, and parser resources on request failure.
- [ ] Test below/at/above every limit and test concurrent requests.
- [ ] Fuzz in an isolated environment with CPU, memory, and time budgets.
- [ ] Keep a regression corpus and re-run after upgrading parsers/frameworks.
- [ ] Monitor 4xx rates, parser latency, memory, timeouts, and limit-triggered rejections.

Testing oversized, deeply nested, and malformed payloads must cover the entire path from incoming bytes to parser, schema, and business logic. Byte limits do not replace depth/token/part limits; post-parse schema validation does not protect the parser from costs already incurred. Set per-endpoint budgets, reject non-contract input early, guarantee zero side effects on parse failure, and combine boundary testing with controlled fuzzing to catch bugs before production.

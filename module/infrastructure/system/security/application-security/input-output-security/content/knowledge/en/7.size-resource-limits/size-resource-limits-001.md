# Request Body and Field Length Limits

A small request can contain an extremely long field, a large request can force the application to hold multiple copies in memory, and a small compressed file can expand into massive amounts of data. Therefore, protecting APIs requires limiting both the size of the entire request body and the size and count of each internal component.

Request body and field length limits are part of controlling untrusted data when it enters an application. The goal is to enforce intentional limits before data consumes expensive resources, then validate structure and business rules before processing. Limits must be consistent across the reverse proxy, web server, parser, application, storage, and database.

## 1. Why Are Multi-Level Limits Needed?

If you only limit the total body, a request can still contain tens of thousands of small fields, an array with too many elements, or a deeply nested structure that makes the parser CPU-intensive. If you only limit individual fields, a sender can send a large number of fields or files. If you only check after the framework has read the entire body into RAM, the limit arrives too late to prevent memory exhaustion.

Different limits protect different resources:

| Limit Type | Unit to Define | Risk Controlled |
|---|---|---|
| Total request body | Bytes before and after decompression when compressed | Memory, bandwidth, read and parse time |
| Field value | Bytes, code points, or graphemes depending on contract | Oversized strings, storage errors, resource-intensive processing |
| Field name | Bytes or parser-supported limit | Long key names and parse/lookup overhead |
| Number of fields and parts | Count | Hash/array bloat, parser CPU and memory consumption |
| Number of array elements | Element count | Bulk queries, loops, and uncontrolled fan-out |
| Structural depth | Nesting levels | Deeply recursive parser, validator, or serializer |
| File upload | Bytes per file, number of files, and total bytes | Storage, malware scanning, decoding, and file processing |
| Receive time and rate | Seconds, bytes/second | Slow requests, holding connections and workers too long |
| Post-decompression/conversion resources | Bytes, entry count, pixels, pages, or CPU time | Zip bombs, huge images, resource-exhausting documents |

A limit only applies to the exact layer and unit it measures. For example, a 1 MB limit on the HTTP body does not mean every field within the body is allowed to be 1 MB long.

## 2. Limiting Total Request Body Before Parsing

### Measuring in Bytes

An HTTP body is a sequence of bytes. `Content-Length`, when present, indicates the number of bytes of the message body per the protocol; it is not the number of visible characters on screen. A single Unicode character can occupy multiple bytes in UTF-8. For streaming requests or `Transfer-Encoding: chunked`, there may be no `Content-Length` to rely on.

Therefore, do not rely solely on client-sent `Content-Length`. The server or middleware must count the actual bytes received and stop reading when the limit is exceeded. For compressed bodies, control both the compressed data size and the decompressed size; a small payload can expand dramatically.

Enforcing limits at the reverse proxy or API gateway helps reject oversized requests before forwarding them deeper into the system. The application still needs its own limits because it might be called via internal paths, other proxies, or changing gateway configurations. Layers should have compatible values; if the gateway allows a larger size than the application's parser, 413 errors or parse errors may occur inconsistently.

### Enforcing Before Buffering the Entire Body in Memory

A risky pattern is reading the entire request, assembling it into one large buffer, and only then checking its size. By then, the application has already paid the RAM cost before rejecting it.

For uploads or large bodies, process via streaming: count bytes per chunk, check the limit before writing or passing the chunk to the next step, and abort/close the stream when the threshold is exceeded. If using a framework, choose a parser or middleware that enforces body limits while reading, rather than only checking the parsed object.

Size limits must be paired with read timeouts, idle timeouts, and reasonable minimum data rates. With only a byte limit, a client can send data very slowly to hold connections and worker resources for a long time.

### Handling Limit Violations

HTTP `413 Content Too Large` (formerly commonly called `Payload Too Large`) is appropriate when the total body exceeds the threshold. For fields with invalid types or violating business limits after parsing, return a validation error per the API contract, usually `400 Bad Request` or `422 Unprocessable Content`. Do not echo back the entire offending body and do not include sensitive data in error messages.

If the parser detects an oversized body, ensure the stream is stopped or drained safely according to the server's behavior to avoid holding resources. Do not continue parsing a rejected body just to build a detailed error message.

## 3. Field Length: Precisely Defining String Limits

The word "length" has multiple meanings. Before setting a number, determine what the application wants to limit:

| Unit | Meaning | When Appropriate |
|---|---|---|
| UTF-8 bytes | Number of bytes needed to transmit or store in UTF-8 | Request limits, byte-limited storage columns, message queues |
| Code unit | Internal unit of some runtimes; JavaScript `.length` counts UTF-16 code units | When matching API/library limits defined in code units |
| Unicode code point | Number of Unicode code points | Technical length rules based on code points |
| Grapheme cluster | User-perceived character unit, which may consist of multiple code points | Limiting names or content by visible character count |

For example, an emoji outside the Basic Multilingual Plane may be counted by JavaScript as two UTF-16 code units but is one code point. An accented character can be represented as one precomposed code point or multiple combining code points. Therefore, `value.length` does not necessarily equal the number of characters the user sees.

For text fields, the contract should specify whether the limit is measured in code points, grapheme clusters, or bytes. For display name fields, a grapheme limit may align closer to user expectations. For stored or transmitted data, byte limits are still needed to control resources and avoid exceeding database or message broker limits.

Example in JavaScript:

~~~js
function codePointLength(value) {
  return Array.from(value).length;
}

function utf8ByteLength(value) {
  return Buffer.byteLength(value, 'utf8');
}

const normalized = input.normalize('NFC');

if (codePointLength(normalized) > 80) {
  throw new Error('displayName is too long');
}

if (utf8ByteLength(normalized) > 320) {
  throw new Error('displayName exceeds storage byte limit');
}
~~~

`Array.from` counts code points, not grapheme clusters. If the requirement is user-perceived characters, use a Unicode grapheme segmenter such as `Intl.Segmenter` and test on supported runtimes. NFC normalization in the example is a domain decision; apply it only when the system's storage, search, and comparison rules are consistent with that normalization.

Do not only check length before normalization if normalization can change the number of code points or bytes. Determine the canonical representation the application will store and apply limits against it. Also check database limits: a byte-limited column may reject a value even if the character count is within UI limits.

## 4. Limiting Internal Body Structure

### JSON

Limit the total bytes of the JSON body before parsing, then validate the object schema. The schema should specify:

- Required and optional fields.
- Data types and value ranges for each field.
- Minimum/maximum string length in the chosen unit.
- Maximum number of array elements.
- Maximum number of properties and object/array nesting depth if supported by the parser or application.
- Whether to reject undeclared fields.

A small JSON body can still contain a deeply nested structure or many small elements. That can cause the validator, mapper, or business logic to consume high CPU and memory. Body limits are the first layer; schema and complexity limits are the next.

Do not use `eval` to read JSON. Use a standard JSON parser, catch syntax errors, and validate the parsed object. If depth must be limited during parsing because the current parser lacks appropriate controls, consider a parser with explicit limits or a simpler format/schema.

### Form URL-encoded

A form can send many key/value pairs, repeated keys, or nested structures depending on the parser. Limit total body size, number of parameters, field name length, value length, and structural depth if nested objects are supported. Clearly define how duplicate keys are handled: reject, take first/last value, or convert to an array; do not let the proxy, framework, and business logic interpret them differently.

### Multipart and File Uploads

Multipart requests contain multiple parts; each part has its own headers, field name, and content. Limits should cover total body size, number of parts, number of text fields, size of each field, number of files, size of each file, and total upload size. Separate limits for field names and part headers also help prevent oversized metadata.

Do not trust client-provided `Content-Type` or filenames as proof of format. Size limits do not replace file type allowlists, signature checks, safe parsing, quarantined storage, and download authorization controls. If files are decompressed or converted, additional limits must apply to output size and count.

## 5. Enforcing Limits Across Layers

A layered design can be organized as follows:

| Layer | Controls Needed | Purpose |
|---|---|---|
| CDN / WAF / API gateway | Total body bytes, timeouts, rate limits, connection limits | Block oversized or slow requests early |
| Reverse proxy / web server | Body limit, header limit, read duration, and connection count | Protect the server before forwarding requests to the app |
| HTTP framework / parser | Byte limit while reading, field/parameter/part limits, parser timeout | Prevent buffering and parsing past thresholds |
| Schema validation | Field length, types, array count, nesting, field allowlist | Ensure request complies with the API contract |
| Business logic | Per-user/tenant quotas, operation count, total files, quotas | Prevent syntactically valid abuse that exceeds service capacity |
| Database / object storage | Column/object size, quotas, transaction limits | Protect final storage and prevent write failures |

Do not set only a single global limit. A document upload endpoint, a profile name update endpoint, and a search endpoint have different needs. Choose thresholds based on functionality, valid data sizes, real client/device behavior, processing cost, and storage capacity.

When multiple layers exist, document which layer is the source of truth for each limit. Configuration should be centrally managed or verified during deployment to avoid the gateway allowing 20 MB while the application only allows 2 MB without reason.

## 6. Configuration and Validation Examples

The example below uses Express to illustrate JSON and URL-encoded form parser limits. The numbers are sample thresholds and must be adjusted to each API's contract.

~~~js
import express from 'express';

const app = express();

app.use(express.json({
  limit: '1mb'
}));

app.use(express.urlencoded({
  extended: false,
  limit: '64kb',
  parameterLimit: 100
}));
~~~

The parser limits the body while reading. `parameterLimit` restricts the number of parameters in the URL-encoded parser; it does not replace total body limits or individual field length validation. If the application supports multipart, dedicated upload middleware is needed to limit field count, file count, part count, field size, and file size.

Example Multer configuration for an upload endpoint:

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
    files: 5,
    fields: 20,
    parts: 25,
    fieldNameSize: 100,
    fieldSize: 16 * 1024
  }
});
~~~

The quarantine directory must be configured with appropriate access permissions and lifecycle policies; the example merely illustrates isolated temporary storage. Server-generated storage names avoid using client-provided filenames directly as paths. After upload, you still need to inspect content, file type, ownership, scan or process per policy, and move to permanent storage once requirements are met.

Example field check at the business layer:

~~~js
function validateDisplayName(value) {
  if (typeof value !== 'string') {
    throw new ValidationError('displayName must be a string');
  }

  const normalized = value.normalize('NFC').trim();
  const points = Array.from(normalized).length;
  const bytes = Buffer.byteLength(normalized, 'utf8');

  if (points < 1 || points > 80 || bytes > 320) {
    throw new ValidationError('displayName is outside allowed limits');
  }

  return normalized;
}
~~~

This example assumes the application already has `ValidationError` and intends to count code points. For a real API, align trimming and normalization with storage rules; do not silently alter data if whitespace or representation carries business meaning.

## 7. Streaming and Processing Large Data

Not every body needs to be loaded completely into RAM. For file uploads, data imports, or large content, process via stream and write to a quota-controlled temporary area. A safe pipeline typically includes these steps:

1. Verify the sender's permissions and quota before receiving large data.
2. Check `Content-Length` if present as an early signal, but still count actual bytes in the stream.
3. Enforce total byte limits and timeouts while reading.
4. Write to a quarantine area with a server-generated name; stop writing when thresholds are exceeded.
5. After receiving everything, verify format and content using a safe parser.
6. Enforce post-upload processing limits such as page count, image dimensions, archive entry count, and CPU time.
7. Move data to primary storage only after validation and permission checks succeed.

When thresholds are exceeded, abort the pipeline and clean up temporary files safely. Do not leave temporary files around indefinitely for rejected requests. Cleanup must handle client disconnects, worker crashes, and process restarts.

If the data is compressed, track compressed bytes, decompressed bytes, entry count, and decompression time. Do not rely solely on `.zip` extensions or `Content-Encoding` headers. For archives, verify each normalized entry path stays inside the destination directory; limit total expanded size and file count.

## 8. Preventing Resource Exhaustion Beyond Body Size

Size is only part of processing cost. A small request can still consume heavy resources if it triggers regex backtracking, unbounded database queries, multiple downstream service calls, or complex document conversions.

Combine the following measures:

- **Rate limit:** limit requests per IP, user, API key, or tenant, accounting for NAT and legitimate users.
- **Concurrency limit:** limit concurrent uploads, parses, or CPU-intensive tasks.
- **Timeout:** set timeouts for body reading, parsing, and business processing.
- **Quota:** limit storage capacity, file count, imported record count, and total resources per tenant.
- **Fan-out limit:** limit the number of elements that cause the application to call downstream services or spawn jobs.
- **Query limits:** paginate, cap result sizes, and avoid building queries without an upper bound.
- **Decoder limits:** limit image pixels, PDF page count, XML depth, archive entry count, and decompressed size.
- **Parser/regex limits:** avoid regular expressions with catastrophic backtracking and parsers lacking depth or time limits.

Limits must account for retry impact. If clients automatically retry large or failed requests without backoff, load can spike sharply. APIs should return consistent errors, support idempotency where appropriate, and guide safe retries.

## 9. Common Design Mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Checking only `Content-Length` | Header may be missing or not reflect actual bytes in stream | Count actual bytes while reading; use Content-Length only as an early check |
| Reading the entire body before checking | RAM is already consumed before rejection | Limit inside parser or stream before full buffering |
| Limiting only total body | Many small fields, large arrays, or deep nesting still cause overload | Limit field length, field count, array count, depth, and parts |
| Using JavaScript `.length` as user character count | Counts UTF-16 code units, not grapheme clusters | Explicitly choose bytes/code points/graphemes and test Unicode |
| Limiting only compressed file size | Decompressed content can be vastly larger | Limit compressed bytes, decompressed bytes, entry count, and time |
| Using one threshold for all endpoints | Small endpoints are overly permissive or valid endpoints are rejected | Set thresholds per function and API contract |
| Validating only on the client | Can be bypassed with crafted requests | Enforce limits and validation on the server; client is UX only |
| Echoing the full body in errors | Adds overhead, bloats logs, or reflects sensitive data | Return error code and minimal field name to fix |

## 10. Observability, Errors, and Operations

Log the violated limit type, endpoint, measured size, enforcement layer, and correlation ID. Do not log the entire request body or uploaded files for investigation. Avoid logging field values that might contain tokens, personal data, or sensitive content.

Monitor metrics such as 413 rates, schema errors, body size percentiles, parse duration, RAM, active body-reading connections, concurrent uploads, quarantine disk usage, and timed-out requests. These metrics help identify limits that are too low (breaking UX) or too high (increasing risk).

When changing limits, verify synchronization across gateway, proxy, framework, and database. Deploy monitoring first, update API documentation, and notify clients when changes could affect legitimate requests. Do not relax limits system-wide just to handle a single exception; consider a dedicated endpoint, session-based upload, or direct-to-object-storage with policies and quotas.

## 11. Design Checklist

- [ ] Each endpoint has a total body limit in bytes appropriate for its functionality.
- [ ] Limits are enforced during receive/parse before buffering all data.
- [ ] Do not rely solely on `Content-Length`; count actual bytes for streaming or chunked bodies.
- [ ] Appropriate read timeouts, data rate limits, and connection limits are configured.
- [ ] For compressed bodies, both compressed and decompressed data are limited.
- [ ] Each field has clear type, length unit, min/max values, and normalization rules.
- [ ] Limits exist for field count, part count, file count, array element count, and structural depth.
- [ ] Multipart has separate limits for files, text fields, field names, and total size.
- [ ] Files are stored in quarantine with server-generated names, and content and access permissions are checked before use.
- [ ] Per-user/tenant quotas, concurrency limits, and downstream processing limits are in place.
- [ ] Limit violations return consistent errors without echoing the entire payload.
- [ ] Logs and metrics record limit events without exposing sensitive data.
- [ ] Boundary tests cover: exact threshold, one byte over, empty fields, Unicode, many fields, deep nesting, chunked bodies, client disconnects, and high-expansion archives.

Good design starts by identifying which resources can be consumed and at which layer. Body limits protect the data ingestion path; field and structural limits protect parsers and business logic; quotas, timeouts, and concurrency protect the system during processing. When limits have clear units, are enforced early, and remain consistent from gateway to storage, the application can reject excessive data before it becomes a resource incident.

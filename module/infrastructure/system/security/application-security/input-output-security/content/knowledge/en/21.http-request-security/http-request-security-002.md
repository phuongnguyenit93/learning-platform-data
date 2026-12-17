# Limiting Header Count, Length, and Duplicated Headers

HTTP headers carry routing, authentication, content, caching, and request interpretation metadata. Headers are sent by the client, traverse a proxy or gateway, and reach the web server and application. A request can contain too many fields, a field with an excessively long value, or the same field name appearing multiple times. If layers enforce different limits or merging rules, the system may consume excessive resources or interpret the request in conflicting ways.

Within the scope of SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, this lesson belongs to the **HTTP request security** chapter and focuses on three control groups: header count, header length, and duplicate header handling. The objective is to bound parsing cost, prevent ambiguous requests, maintain consistency between proxies and origin servers, and protect routing, authentication, content framing, and authorization decisions.

## 1. Why Do Headers Need Separate Limits?

Body size limits do not constrain the size of the header section. A request can have an empty body while carrying thousands of headers or a single massive header value. Before the application even processes the body, HTTP layers must read, parse, store, and potentially decompress the headers.

Common risks:

- **Header flooding:** too many fields increase CPU, memory, allocations, and parsing time.
- **Oversized field:** an excessively long header name or value increases memory usage, copying overhead, logging volume, and string processing cost.
- **Header ambiguity:** the same field appears multiple times, and the proxy and origin merge or select values differently.
- **Request smuggling:** layers disagree on body boundaries, especially when `Content-Length` and `Transfer-Encoding` have conflicting or ambiguous values.
- **Authentication confusion:** headers such as `Authorization` or cookies are duplicated, merged, or resolved to different values between the gateway and application.
- **Routing confusion:** inconsistent `Host`, `:authority`, or forwarded headers can route a request to the wrong virtual host or policy.
- **Log amplification:** oversized or repeated headers rapidly inflate log volume and may expose tokens or sensitive data.

Syntactically valid headers can still exhaust resource budgets or violate an endpoint's contract. Therefore, limits must be enforced at the HTTP layer before passing the request into business logic.

## 2. Three Limit Dimensions to Define

Do not set a single total limit and ignore individual fields. A policy typically requires at least the following bounds:

| Limit Type | Measurement | Purpose |
|---|---|---|
| Total header bytes | Total bytes of the header section per server rules | Bound memory and read/parse time. |
| Header field count | Number of field lines or parsed fields | Prevent requests with too many small fields. |
| Field name length | Length of each header name | Prevent abnormal or excessively long field names. |
| Field value length | Length of each header value | Bound an individual field. |
| Total decoded field-section size | Header size after decompression in HTTP/2 or HTTP/3 | Bound cost after HPACK/QPACK decompression. |
| Trailer count/size | Number and size of trailers if supported | Prevent unbounded data at the end of a message. |
| Read time / rate | Time and rate for receiving headers | Mitigate slow-header or Slowloris-style exhaustion. |

Units must be clearly documented in configuration and operational runbooks. Length may be measured in bytes on the wire, bytes after decoding, or according to how a specific parser accounts for field sections. Do not compare an HTTP/1.1 wire-byte threshold with an HTTP/2 decompressed size threshold without understanding how each is calculated.

### 2.1. Total Limits and Per-Field Limits

Total limits prevent many small fields from summing past the budget. Per-field limits prevent a single oversized value. Both are required:

- A request with 200 fields of 100 bytes each may exceed the count limit even if total bytes remain modest.
- A request with 2 fields where one field is several megabytes long will breach the field-value limit and total bytes.
- An HTTP/2 header block may be small on the wire due to compression yet expand substantially after decompression.

Additionally, restrict field counts per endpoint where feasible. Public endpoints rarely need hundreds of arbitrary headers; however, account for headers added by browsers, proxies, tracing, authentication, and infrastructure.

### 2.2. Choosing Thresholds Based on Requirements

There is no single right number for every system. Measure real valid requests, identify headers added by proxies and middleware, and set a budget with reasonable headroom. For example, an illustrative policy might cap total header section size at a few tens of kilobytes, field count at a few dozen to one hundred fields, alongside individual per-field bounds. This is only a starting point for benchmarking; do not copy numbers across different traffic patterns, protocols, or infrastructure.

Thresholds set too low can break valid requests carrying cookies, tracing metadata, or authentication context. Thresholds set too high weaken protection. Document the rationale for each threshold, its configuration owner, and how to monitor it before adjusting.

## 3. Header Field Names and Values Follow Different Rules

HTTP field names are case-insensitive. For instance, `Content-Type` and `content-type` are the same field name under HTTP semantics. When comparing names, applications and proxies must normalize case-insensitively; do not treat casing variants as separate independent headers.

Field names must conform to HTTP token syntax. Whitespace before the colon is invalid in an HTTP/1.1 field line; parsers should reject it rather than attempting to fix it, since other parsers may interpret it differently. Field values have field-specific grammar; never assume all values are arbitrary strings or can all be trimmed, split, and joined identically.

### 3.1. Validating Field Names

- Reject empty field names or names containing characters outside the HTTP-allowed token set.
- Reject whitespace before the colon in HTTP/1.1.
- Compare field names case-insensitively.
- Enforce a maximum field name length.
- Prevent clients from supplying header names that overwrite internal metadata such as identity, tenant, role, or routing unless explicitly defined by contract.

### 3.2. Validating Field Values

- Enforce a per-value length limit.
- Reject CR or LF characters inside field values per HTTP rules; prevent injecting additional field lines via data.
- Handle whitespace according to the field's grammar rather than trimming all values arbitrarily.
- Do not log full sensitive values such as `Authorization`, `Cookie`, `Set-Cookie`, or tokens.
- For structured fields, parse using a dedicated grammar parser and reject ambiguous inputs.

Do not apply a single generic string validation function to every header. `Content-Type`, `Accept`, `Authorization`, `Cookie`, `Host`, and `Content-Length` have distinct semantics. The HTTP parser should handle framing and basic syntax; application middleware continues enforcing per-field policy.

## 4. Duplicate Headers Have No Single Blanket Rule

Because HTTP field names are case-insensitive, lines differing in casing can still refer to the same field. Some fields may appear multiple times or be combined into a comma-separated list; some must remain separate; and sensitive fields should be rejected if duplicated under the application contract.

Never apply a blanket "take first line," "take last line," or "join with commas" rule to all headers. Handling must follow each field's definition and remain consistent across the entire path.

### 4.1. List-Based Fields

Some fields have list-based grammar, such as `Accept` or `Cache-Control`. Multiple field lines can be combined into a single list according to the field's rules. During parsing, preserve delimiters, order, and semantics; do not blindly split on commas if the grammar permits quoted strings or complex structures.

### 4.2. Fields That Must Not Be Arbitrarily Merged

`Set-Cookie` is a special case: multiple `Set-Cookie` field lines typically need to remain separate values. Joining them with commas breaks structure because the `Expires` attribute can contain a comma. Never apply generic comma-joining to `Set-Cookie`.

Fields such as `Authorization`, `Content-Type`, and `Host` should generally have a single effective value under an application's contract. If duplicates appear, the safe choice is usually to reject the request rather than guessing which value takes precedence. Exact decisions must align with RFCs, the framework, and endpoint policy.

### 4.3. Cookie and Forwarded Fields

`Cookie` has its own syntax, and some intermediary protocols split or combine `Cookie` fields according to specialized rules. Do not apply standard comma-joining to `Cookie`. Use a reliable cookie parser, bound cookie count and total size, and handle duplicate cookie names under an explicit policy.

Headers such as `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, and `X-Forwarded-Proto` may carry chains of values from multiple proxies. Trust them only when the request originates from a proxy inside the trust boundary and the proxy is configured to strip or overwrite client-supplied values. Do not arbitrarily take the first or last value to determine a trusted IP, host, or scheme.

## 5. Special Headers Requiring Strict Handling

| Header | Risk When Duplicated or Ambiguous | Recommended Policy |
|---|---|---|
| Host (HTTP/1.1) | Virtual host misrouting or proxy-origin discrepancy. | Require a single valid authority; reject multiple `Host` headers or conflicting values. |
| :authority (HTTP/2/3) | Identifies request authority; duplicate pseudo-headers are invalid. | Enforce exact count and ordering per protocol; check consistency with `Host` if `Host` is sent. |
| Content-Length | Multiple differing values make body framing ambiguous. | Reject invalid or conflicting values; handle identical duplicates strictly per chosen HTTP rule. |
| Transfer-Encoding | Can conflict with `Content-Length` or differ across parsers. | Accept only protocol-valid codings; enforce strict handling when `Content-Length` is also present. |
| Authorization | Multiple credentials can cause gateway and app to choose different ones. | Usually reject if multiple values exist; do not pick one arbitrarily. |
| Content-Type | Multiple media types can cause layers to parse the body differently. | Accept only a single effective value per contract. |
| Cookie | Improper joining/splitting can alter sessions or duplicate cookie names. | Use a cookie parser; limit count and size; define duplicate cookie behavior. |
| Connection | Declares hop-by-hop fields; can cause intermediaries to process headers differently. | Enforce hop-by-hop semantics and do not forward fields listed by `Connection`. |
| Set-Cookie (response) | Comma-joining breaks `Expires` and cookie boundaries. | Keep each `Set-Cookie` as a separate field. |

## 6. Content-Length, Transfer-Encoding, and Request Smuggling

Body framing is an especially sensitive area. If a reverse proxy and an origin server disagree on where the request body ends, bytes treated as part of the body at one layer can be interpreted as the next request at another layer. Request smuggling typically exploits this discrepancy.

### 6.1. Duplicate Content-Length

`Content-Length` declares the octet length of the message body. When multiple `Content-Length` values are present:

- If all values are valid and identical, the HTTP/1.1 RFC allows the recipient to either reject the request or normalize them to a single valid `Content-Length` before determining body length.
- If any value is invalid or values differ, this is an unrecoverable framing error; it must be rejected.
- Never allow the proxy to take the first value while the origin takes the last.

Illustrative example of two conflicting fields:

~~~http
Content-Length: 12
Content-Length: 40
~~~

A request with such values must be rejected. Do not pick one value and continue processing. When framing is unclear, close or reset the connection per protocol/server behavior so remaining bytes cannot be interpreted as another request.

### 6.2. Transfer-Encoding Alongside Content-Length

A sender must not send both `Transfer-Encoding` and `Content-Length`. In HTTP/1.1, when both appear, `Transfer-Encoding` takes precedence in determining framing per protocol rules; the recipient should treat this as an error and close the connection after responding because it may indicate request smuggling. Proxies must strip or handle `Content-Length` consistently per RFC when forwarding.

Do not configure a proxy and origin such that one prioritizes `Content-Length` while the other prioritizes `Transfer-Encoding`. Do not write a custom framing parser when the HTTP server already provides a maintained and security-tested parser.

### 6.3. Proxy-to-Origin Chain

Checking framing at a single layer is insufficient if requests traverse multiple layers. Verify:

- Does the proxy parse and reconstruct the request into a canonical representation?
- Does the proxy strip conflicting framing headers before forwarding?
- Does the origin share the exact same semantics as the proxy?
- Are keep-alive connections left open after a framing error?
- Where are HTTP/2 or HTTP/3 translated to HTTP/1.1, and how are headers mapped?

Test end-to-end across the actual production path. Do not test only directly against the origin if real traffic always passes through a CDN or reverse proxy.

## 7. HTTP/2 and HTTP/3 Have Distinct Header Limits

HTTP/2 and HTTP/3 transmit headers as field sections compressed with HPACK or QPACK. The wire size can be significantly smaller than the decompressed size. Therefore, capping frame bytes or compressed block bytes is not enough to control the total data the parser must materialize.

Key controls:

- Cap the total decompressed field-section size in server configuration.
- Cap field count and individual field lengths.
- Bound resources allocated to the dynamic compression table and header block processing.
- Reject duplicate or out-of-order pseudo-headers; pseudo-headers must precede regular headers per protocol rules.
- Reject connection-specific headers in HTTP/2/3 per specification; `TE` is only permitted with the value `trailers` in HTTP/2.
- When translating HTTP/2/3 to HTTP/1.1, re-normalize and re-verify duplicates, framing, and authority.

Do not assume HTTP/2 or HTTP/3 eliminates header flooding risks. Header compression reduces transmitted bytes but can introduce decompression, allocation, and parser CPU work. Enforce decoded field-section limits and test against your actual server and proxy.

## 8. Trailers Must Not Override Critical Headers

HTTP trailers appear after the body in certain message framings. Trailers can carry supplementary metadata but should not replace information needed prior to body processing, such as `Content-Length`, `Host`, `Authorization`, or routing and authentication fields. Servers must validate trailers per protocol rules, cap their count and size, and accept only permitted trailer fields.

Do not merge trailers back into initial headers in a way that tricks the application into treating a trailer as a field present before the body was processed. If the application supports checksums or metadata in trailers, explicitly define permitted fields, verification timing, and handling for missing or invalid trailers.

## 9. Enforcing Limits at Gateway and Origin

Limits should be enforced as early as possible, typically at the CDN/load balancer/reverse proxy or HTTP server before a request reaches application middleware. The application still needs to validate business semantics and must not assume all traffic enters through the same gateway.

A multi-layer configuration should define:

1. **Edge/gateway:** total header bytes, header-read timeout, field count, and field-value limits.
2. **HTTP server:** strict parser, header section limits, and rejection behavior for malformed/duplicate framing.
3. **Framework/application:** per-field duplicate checks, allowlist of accepted headers, and cookie/authentication metadata bounds.
4. **Downstream services:** receive canonicalized data; do not re-parse raw headers under different rules.

Layers do not necessarily require identical internal numbers, but there must be an end-to-end contract: a request accepted at the edge must not become ambiguous or exceed budgets at the origin. Edge limits may be stricter than origin limits for defense-in-depth, provided they do not introduce differing interpretations.

### 9.1. Example Application-Layer Header Validation Middleware

A Node.js example illustrating policy checks on headers already parsed by the HTTP server:

~~~js
function validateRequestHeaders(req) {
  const rawHeaders = req.rawHeaders;
  const maxFieldLines = 80;
  const maxNameChars = 128;
  const maxValueChars = 8_192;

  if (rawHeaders.length / 2 > maxFieldLines) {
    throw new Error("Too many header fields");
  }

  for (let index = 0; index < rawHeaders.length; index += 2) {
    const name = rawHeaders[index];
    const value = rawHeaders[index + 1];

    if (name.length > maxNameChars || value.length > maxValueChars) {
      throw new Error("Header field exceeds limit");
    }
  }
}
~~~

This is only an additional layer of checks after the Node.js HTTP parser has read the headers. `rawHeaders` stores the name/value pairs provided by the parser, but it does not represent exact wire bytes and does not replace HTTP server/proxy limits. The thresholds in this example are illustrative; measure your traffic and tune per endpoint. Never use this middleware to handle `Content-Length`/`Transfer-Encoding` framing; that belongs to the HTTP parser.

### 9.2. Field-Specific Duplicate Checks

For sensitive fields requiring a single value, the application can count occurrences in the server-provided raw header representation and reject duplicates. Conceptual logic example:

~~~js
function countHeaderOccurrences(rawHeaders, expectedName) {
  const expected = expectedName.toLowerCase();
  let count = 0;

  for (let index = 0; index < rawHeaders.length; index += 2) {
    if (rawHeaders[index].toLowerCase() === expected) {
      count += 1;
    }
  }
  return count;
}

function requireSingleHeader(req, name) {
  if (countHeaderOccurrences(req.rawHeaders, name) !== 1) {
    throw new Error("Header must appear exactly once");
  }
}
~~~

Use this type of check only for fields where the contract genuinely requires a single value, such as when an application enforces a strict single-value policy for `Authorization` or `Content-Type`. Do not apply `requireSingleHeader` to every field: `Accept`, `Cache-Control`, or list-based fields may legitimately appear multiple times; response `Set-Cookie` must remain separate lines. The server may already normalize or reject certain cases before middleware runs.

## 10. Handling Client Headers and Generating Output Headers

Never trust a header merely because its name looks like internal metadata. A client can send `X-Forwarded-For`, `X-User-Role`, or `X-Tenant-ID`. Use only values overwritten by a trusted proxy and verify proxy identity via the trust boundary. Never use client-controlled headers as authorization evidence without server-side verification.

When the application constructs response headers from dynamic data:

- Do not concatenate untrusted data into header values without validating against CR, LF, and disallowed control characters.
- Use the framework's response header API to set names and values; never construct raw response lines manually.
- Validate URLs in `Location` against the redirect policy.
- Cap `Set-Cookie` size and the number of cookies emitted.
- Do not place tokens, passwords, or personal data in unnecessary headers.
- Do not write sensitive values into logs or traces.

Output header controls prevent response splitting and data leakage. They complement request header controls; both must obey the same field syntax and size contract.

## 11. Responses When Headers Exceed Limits or Are Malformed

Choose responses appropriate to the protocol and error severity:

- Header section too large: HTTP `431 Request Header Fields Too Large` is appropriate for many HTTP APIs.
- Malformed header syntax or prohibited duplicate fields: typically return `400 Bad Request`.
- Framing error or suspected request smuggling: reject and close/reset the connection per HTTP server behavior; never reuse a connection with uncertain remaining bytes.
- Header read timeout: the server may time out and close the connection per configuration.

Do not return stack traces, parser internals, or all received headers. Client-facing messages should be brief and stable; operational details belong in access-controlled logs.

Logs should record the error type, endpoint, correlation ID, protocol, detecting layer, and observed counts/sizes. Redact `Authorization`, `Cookie`, `Set-Cookie`, proxy credentials, and tokens. Cap log bytes, line count, and error logging rate so header flooding does not cause log flooding.

## 12. Testing Header Count, Length, and Duplicates

Tests must traverse the actual gateway, protocol termination, and origin server. Middleware unit tests alone cannot prove that the proxy and backend agree on framing.

| Category | Test Case | Expected Outcome |
|---|---|---|
| Total size | Header section below limit, at limit, and one byte over. | Accepted within budget; rejected above limit. |
| Field count | 0, at limit, limit + 1 fields. | Counted accurately; excessive field count rejected. |
| Field name | Long, empty, invalid characters, mixed casing. | Invalid syntax rejected; names compared case-insensitively. |
| Field value | Very long value, CR/LF, or invalid control characters. | Rejected before reaching business logic. |
| Duplicate list field | `Accept` or `Cache-Control` spanning multiple lines. | Parser preserves list semantics without breaking delimiters. |
| Duplicate Set-Cookie | Multiple response cookies. | Kept as separate fields, never comma-joined. |
| Duplicate Authorization | Two credentials or two casing variants. | Strict policy rejects; layers do not choose first vs. last. |
| Duplicate Host / :authority | Multiple values or conflicting authority. | Request rejected or handled under uniform protocol rules. |
| Content-Length | Identical duplicates, differing values, malformed values. | Handled per RFC; conflicting values rejected. |
| TE + CL | Both `Transfer-Encoding` and `Content-Length` present. | Framing anomaly detected; ambiguous request not forwarded. |
| HTTP/2/3 size | Small compressed header block with large decoded size. | Post-decompression limit enforced and compression resources bounded. |
| Pseudo-header | Duplicate, out-of-order, or missing required pseudo-header. | Rejected per HTTP/2/3 rules. |
| Trailer | Oversized trailer or disallowed field in trailer. | Rejected or ignored per policy; does not overwrite framing/auth headers. |
| Slow header | Headers sent very slowly or byte-by-byte. | Timeout/rate controls prevent holding connections indefinitely. |
| Proxy differential | Same request sent through edge and origin. | Identical parsing, canonicalization, and accept/reject decisions. |
| Logging | Headers containing tokens and long values. | Logs redacted and bounded; no log amplification. |

For `Content-Length` and `Transfer-Encoding`, use a request framing test suite approved by the security team in an isolated environment. Never test ambiguous requests against production systems or shared infrastructure. Verify connection reuse after an error to confirm leftover bytes are not interpreted as another request.

## 13. Design and Review Checklist

1. Do both gateway and origin enforce a total header bytes limit?
2. Are field count, field name length, and field value length limited individually?
3. For HTTP/2/3, is decoded field-section size bounded after HPACK/QPACK decompression?
4. Does the header parser reject malformed field names, invalid whitespace, and CR/LF in values?
5. Are field names compared case-insensitively?
6. Are duplicate policies defined per field instead of using a single blanket rule?
7. Do `Host`/`:authority`, `Authorization`, `Content-Type`, `Cookie`, and forwarded headers have explicit policies?
8. Are duplicate `Content-Length` and `Transfer-Encoding` + `Content-Length` handled per RFC consistently across proxy and origin?
9. Are HTTP/2/3 pseudo-headers and trailers validated per protocol rules?
10. Does the proxy strip spoofed client headers before attaching trusted metadata?
11. Are dynamic response headers checked for CR/LF, URL validity, and size limits?
12. Do logs redact secrets, limit volume, and prevent log amplification?
13. Do tests cover the full proxy-to-origin path including connection reuse?

Limiting header count and length protects resources; duplicate policies protect semantic consistency. Define thresholds for the total section, individual fields, and field counts; then handle duplicates according to each header's grammar. In particular, framing headers such as `Content-Length` and `Transfer-Encoding` must be parsed strictly and consistently across all HTTP layers. Testing across the full proxy-to-origin path verifies that a request accepted at one layer carries the exact same interpretation at the next.

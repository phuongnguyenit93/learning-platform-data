# Consistent Parsing Between Proxy and Origin

An HTTP request can traverse multiple components before reaching an application: CDN, WAF, load balancer, reverse proxy, service mesh, API gateway, and origin server. Each component may parse the request, normalize headers, decode the path, determine body boundaries, or translate HTTP versions. If the proxy and origin interpret the same byte stream in two different ways, one component may consider the request finished while the other believes the body continues. This desynchronization creates request desynchronization and can lead to HTTP request smuggling, access control bypasses, cache poisoning, or routing requests to the wrong handler.

**Consistent parsing between proxy and origin** means every hop in the processing chain agrees on how request boundaries are determined, how headers are interpreted, how request targets are canonicalized, and how protocols are translated. Proxies must send upstream a cleanly structured request rather than letting the origin re-interpret an ambiguous representation under different rules. If a request cannot be interpreted uniquely and consistently, the system should reject the request and close the associated connection.

## 1. Why Do Parser Differences Become a Security Issue?

HTTP is text-framed in HTTP/1.1 and binary-framed in HTTP/2. A request has a method, target, headers, and optionally a body. Proxies typically terminate client connections, parse the request, and open another connection to the origin. Those two connections need not share the same HTTP version or parser library.

A critical flaw arises when the proxy and origin disagree on where the current request ends. For example, the proxy uses one rule to determine body length while the origin uses another. Bytes the proxy treats as body data can be parsed by the origin as the next request on the same connection. That next request can then be merged, split, or attributed to another user's session.

Potential consequences include:

- Request smuggling and request queue desynchronization.
- Bypassing WAFs or proxy authentication checks because the origin receives a different request than the proxy inspected.
- Cache poisoning or cache key mismatches when cache and origin normalize URLs differently.
- Misrouting tenants, virtual hosts, or backend services.
- Splicing requests into shared connections, causing data leakage or state corruption.
- Bypassing size limits, method restrictions, or content policies when hops evaluate differing representations.

The core requirement is that **one logical request must have one unique interpretation across the entire path**. Testing only the proxy or only the origin is insufficient when requests pass through multiple parsers.

## 2. HTTP/1.1 Framing: Determining Exactly Where the Body Ends

In HTTP/1.1, a request body can be delimited by `Content-Length` or `Transfer-Encoding`. This is the most critical part of request framing and a frequent source of request smuggling when two components handle it inconsistently.

### 2.1. `Content-Length`

`Content-Length` declares the number of octets in the message body. Parsers must count bytes per protocol rules, not Unicode characters after decoding to a string. A UTF-8 body can have a different byte count than the code point or character count displayed by a programming language.

For instance, a request carrying `Content-Length: 12` requires the parser to read exactly 12 body octets for framing. If the proxy and origin transcode charsets or recompute length on decoded strings instead of raw bytes, body boundaries break.

Required controls:

- Parse the value per HTTP grammar; reject negative numbers, integer overflows, extra characters, or invalid syntax.
- Reject duplicate or conflicting `Content-Length` values under a strict edge policy; if a system normalizes identical duplicates, every hop must apply the exact same rule.
- Enforce body size limits before buffering the full payload.
- Never recompute `Content-Length` from a decoded string if the body is forwarded as different bytes.

### 2.2. `Transfer-Encoding: chunked`

Chunked transfer coding splits the body into chunks whose lengths are encoded inline in the message. The parser must accurately decode chunk syntax, chunk data, CRLF delimiters, the terminal chunk, and trailers if supported. Only explicitly defined and configured transfer codings may be accepted.

For requests, if `Transfer-Encoding` is present and the final coding is not `chunked`, the server cannot determine body boundaries normally; under HTTP/1.1, it must reject the request and close the connection. Never guess a fallback length.

If a proxy decodes chunked encoding and forwards a new request, it must emit accurate new framing, remove stale framing headers, and ensure the origin never receives conflicting framing headers. Never forward partial framing already consumed by the proxy alongside a transformed body.

### 2.3. When `Content-Length` and `Transfer-Encoding` Appear Together

A request carrying both framing mechanisms is ambiguous and must be handled strictly. Under HTTP/1.1, `Transfer-Encoding` takes precedence for framing; however, the simultaneous presence of `Content-Length` is a signal that can be exploited if hops behave differently. A proxy might follow length while the origin follows chunked, or vice versa.

The safe edge policy is to reject requests containing both headers and close the upstream/client connections appropriately. If a system must accept and normalize them under a compatible rule, it must parse completely under the chosen rule, strip conflicting headers, and build a fresh upstream request with a single framing mechanism. Never pass the raw ambiguous request through to the origin.

### 2.4. Duplicate Headers and Value Lists

HTTP permits some fields to appear multiple times or as comma-separated lists, though not every header shares those semantics. Never apply one generic concatenation rule to all headers.

- For authority headers such as `Host` in HTTP/1.1, multiple or conflicting values must be rejected.
- For framing headers such as `Content-Length` and `Transfer-Encoding`, follow exact HTTP rules and strict parsing policies.
- Combine field lines only when the specific header's definition allows it; preserve order when order matters.
- Certain response headers like `Set-Cookie` cannot be merged into a standard comma-separated value. Request `Cookie` headers also have specialized rules.

Libraries, proxies, and applications must share the exact same semantics. If a proxy merges duplicate headers while the origin picks only the first or last value, a request can be validated on one value and executed on another.

## 3. Request Smuggling Variants and Control Points

Technical labels typically describe how two parsers disagree on framing:

| Desync Pattern | Typical Discrepancy | Primary Control |
|---|---|---|
| CL.TE | One hop relies on `Content-Length`, the other on `Transfer-Encoding` | Reject requests with conflicting framing; forward only normalized requests |
| TE.CL | Two hops prioritize framing headers in opposite order | Align strict parsers; strip old framing when forwarding |
| TE.TE | Hops detect or parse `Transfer-Encoding` differently due to syntax/normalization | Accept only standard codings; reject malformed or unsupported variants |
| H2 downgrade/desync | Proxy translates HTTP/2 to HTTP/1.1 with non-equivalent framing or headers | Validate pseudo-header mapping, body length, and hop-by-hop headers during downgrade |
| Header/target ambiguity | Proxy and origin select different `Host`, path, or duplicate header values | Parse once, canonicalize uniformly, reject ambiguous cases |

Do not rely on a static blocklist of attack strings for defense. Attackers can exploit differences in whitespace, casing, duplicate fields, parser versions, chunk extensions, trailers, or protocol translation. Defenses must rely on standard grammar, patched parsers, and differential testing across hops.

## 4. Header Parsing Must Be Uniform

### 4.1. Header Names and Whitespace

HTTP header names are case-insensitive in ASCII. Parsers should normalize header lookups without arbitrarily altering values. Whitespace around field values follows specific grammar; never strip all whitespace or decode control characters arbitrarily.

Abnormal whitespace, control characters, NUL, or misplaced CR/LF must be rejected. Never sanitize a malformed header by stripping characters and continuing, because the proxy and origin may sanitize in two different ways.

### 4.2. Obsolete Line Folding

Older HTTP/1.1 permitted `obs-fold` in certain cases, but line folding has been removed from standard message generation. Legacy parsers may interpret a continuation line starting with whitespace as part of the previous header, while newer parsers reject or normalize it differently.

At public edges, reject `obs-fold` in requests. Never let a proxy unfold headers one way while forwarding raw bytes that an origin parses differently. If legacy systems require support, normalize at one authoritative boundary and test the full chain.

### 4.3. Hop-by-Hop Headers and `Connection`

Certain headers apply only to a single connection rather than end-to-end. In HTTP/1.1, `Connection` can list fields to be treated as hop-by-hop. Proxies must strip fields named by `Connection` along with standard hop-by-hop headers per protocol rules, then generate appropriate headers for the upstream connection.

Never blindly forward `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, `Upgrade`, or other connection headers to a hop with different semantics. In HTTP/2, connection-specific headers such as `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, and `Upgrade` are disallowed in HTTP/1.1 form; `TE` is permitted only with value `trailers` in its defined context.

### 4.4. Forwarded Headers and Trust Boundaries

Headers such as `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, and `X-Forwarded-Proto` are commonly used by proxies to pass original client metadata. The origin should trust only values written by proxies inside the trusted list. Edge proxies must strip or overwrite client-supplied values instead of appending to an unverified chain.

Never use `X-Forwarded-Host` to resolve tenants or absolute URLs without verifying proxy trust and host allowlists. If the proxy and origin pick different elements (first vs. last) from a forwarded chain, routing, redirects, or audit logs become inconsistent.

## 5. HTTP/2 and Translation to HTTP/1.1

HTTP/2 uses frames and pseudo-headers instead of HTTP/1.1 text request lines. A reverse proxy may terminate HTTP/2 on the client side and issue HTTP/1.1 requests to the origin. This translation boundary requires strict controls.

### 5.1. Pseudo-Headers and Authority

Pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path` carry request metadata. They must appear in valid HTTP/2 order before regular headers. Disallow duplicate or structurally invalid pseudo-headers.

When both `Host` and `:authority` appear, the gateway must enforce a consistent rule to resolve authority. If the two values conflict, reject the request rather than letting the proxy route on one and the origin process the other.

### 5.2. Body Length and `Content-Length`

In HTTP/2, body boundaries are determined by `DATA` frames and stream termination. If `Content-Length` is sent, its value must match the total `DATA` payload length per HTTP/2 rules. The gateway must verify this condition before constructing an upstream HTTP/1.1 request.

Never compute an HTTP/1.1 `Content-Length` from character count after decoding text. If the gateway transforms or decompresses the body, it must recompute the exact byte length of the actual forwarded representation and ensure no stale conflicting header remains.

### 5.3. Never Forward Connection-Specific Headers from HTTP/2

HTTP/2 does not use HTTP/1.1 connection-control headers. The gateway must reject or properly handle forbidden fields rather than forwarding them verbatim to the backend. `Transfer-Encoding` is forbidden in HTTP/2; `TE` is allowed only with the value `trailers` per specification.

When downgrading, the gateway must construct a fresh HTTP/1.1 request from the parsed HTTP/2 structure rather than forwarding unverified raw bytes. Rebuilding the request ensures framing, `Host`, and connection semantics are unambiguously defined.

## 6. Consistent Request Target and Canonicalization

Proxies frequently route based on the request target, while origins may perform additional decoding or path normalization. If the two disagree, a WAF can inspect one path while the application handles another.

Common sources of divergence:

- Percent-encoding decoded once at the proxy and again at the origin.
- Encoded slashes or backslashes treated as literal data at one hop but path separators at another.
- Dot segments such as `.` and `..` resolved at one component yet preserved at another.
- Differing Unicode normalization or path case sensitivity.
- Semicolons/path parameters, repeated slashes, or trailing slashes interpreted differently by routers.
- Absolute-form request targets routed by the proxy using the URL authority while the origin uses `Host`.

### 6.1. One Canonical Representation for Routing and Authorization

Standardize on one URL/request-target parser at the edge or a shared library used across components. Explicitly define:

- Supported request-target forms: origin-form, absolute-form, authority-form for `CONNECT`, and asterisk-form for `OPTIONS`.
- When percent-decoding occurs and that double-decoding is forbidden.
- Rules for encoded slashes, backslashes, dot segments, repeated slashes, and Unicode characters.
- Application path case-sensitivity rules.
- How authority, port, scheme, and virtual hosts are resolved.

Produce a single canonical request representation and use that exact value for routing, authorization, cache keys, rate limiting, and auditing. Never let individual middleware layers re-decode or re-normalize paths independently.

### 6.2. Never Inspect One Path and Execute Another

If a WAF inspects the raw path while the router uses the decoded path, or authorization uses a different canonical form than filesystem mapping, bypasses occur. Inspection and execution must operate on the exact same canonicalized representation.

If an application maps paths to the filesystem, enforce dedicated filesystem path-traversal controls: canonicalize via OS rules, confine within a root directory, and mitigate symlinks/race conditions. URL path normalization alone does not prove a filesystem path is safe.

## 7. Body Parsing, Content Encoding, and Resource Limits

Even after body boundaries are accurately framed, components can still diverge on how payload content is interpreted.

- **`Content-Type`:** parse media types per grammar rather than simple substring checks. Explicitly reject or handle unsupported charsets.
- **Charset:** standardize on supported charsets; never let the proxy and origin decode the same byte stream under two different charsets.
- **`Content-Encoding`:** when `gzip` or other codings are permitted, bound both compressed and decompressed sizes, compression ratios, and processing time.
- **Multipart:** align boundary parsing, part headers, filenames, and duplicate field handling. Do not let a WAF split parts one way while the application framework constructs different parts.
- **JSON/XML:** use standard parsers, bound depth and size, and reject ambiguous structures. For XML, disable external entities unless strictly required.
- **Body size:** enforce bounds at both edge and origin; never allow the proxy to accept larger bodies than the backend can safely handle.

If a proxy decompresses or transforms a body, it must emit a fresh representation with accurate `Content-Encoding`, `Content-Length`, and related metadata. Never forward headers describing the old representation after modifying the body.

## 8. How Proxy and Origin Policies Should Coordinate

A secure architecture typically follows these principles:

1. **Standardize parsers:** use maintained HTTP implementations with strict configuration; avoid multiple layers custom-parsing raw requests.
2. **Parse completely at the edge:** resolve framing, headers, target, and protocol version before applying WAF rules or routing.
3. **Reject ambiguity:** duplicate `Host`, framing conflicts, bad whitespace, invalid CR/LF, `obs-fold`, and unsupported request-targets must be explicitly rejected.
4. **Reconstruct upstream requests:** forward the parsed, normalized structure; never forward unverified raw bytes or conflicting framing headers.
5. **Align configuration:** share body limits, timeouts, header limits, parser compatibility, path normalization, and permitted header lists.
6. **Protect connection integrity:** if framing fails or boundaries are uncertain, never reuse connections with questionable state; close per protocol rules.
7. **Restrict trust:** origins should accept traffic only from trusted proxies; do not allow clients to bypass the edge directly if architecture relies on edge enforcement.
8. **Maintain observability:** log request IDs and canonical metadata without logging raw secrets or sensitive bodies; track parser rejections and protocol downgrades.

If multiple proxies are chained, test the entire chain. A gateway may normalize properly while a downstream service mesh or sidecar re-parses under a different configuration.

## 9. Differential Testing Between Proxy and Origin

Parser testing must compare how components interpret the same request, not merely check response status codes. For each case, inspect framing, normalized headers, canonical target, body length, and which request actually reaches the origin.

### 9.1. Test Matrix

| Category | Test Case | Expected Outcome |
|---|---|---|
| Framing | Valid `Content-Length` only | Proxy and origin read the exact same body byte count |
| Framing | Valid chunked body | Both sides agree on chunk boundaries and body termination |
| Framing conflict | `Content-Length` alongside `Transfer-Encoding` | Edge rejects and closes connection per policy |
| Duplicate length | Identical or differing multiple `Content-Length` headers | Strict, documented, identical behavior across hops; prefer rejecting duplicates |
| Transfer coding | Unsupported coding or invalid ordering | Rejected without guessing framing |
| Header syntax | Mixed-case header names, odd whitespace, `obs-fold`, invalid CR/LF | Identical normalization or rejection; zero divergence |
| Host/authority | Duplicate, missing, or `:authority`-conflicting `Host` | Ambiguous case rejected; single unambiguous route |
| Path | Percent-encoding, encoded separators, dot segments, repeated slashes | WAF, cache, router, and origin share one canonical path |
| Protocol translation | HTTP/2 to HTTP/1.1 | Accurate pseudo-header, body length, and hop-by-hop header mapping |
| Content encoding | Compressed, large bodies, high decompression ratios | Aligned compression/decompression bounds; no resource exhaustion |
| Connection reuse | Framing error on a keep-alive connection | Connection is never reused in an indeterminate state |
| Multi-hop | CDN → WAF → gateway → service mesh → origin | Every hop agrees on request boundaries and target semantics |

### 9.2. Comparing Parsers with Controlled Telemetry

In staging environments, capture parse metadata at each hop:

- Inbound and forwarded HTTP versions.
- Method, authority, and canonical path.
- Normalized header names/metadata, stripping sensitive values.
- Framing mode and accepted body byte count.
- `Content-Encoding` before and after transformation.
- End-to-end request ID across the chain.
- Rejection reasons and parser implementation/version.

Never log raw `Authorization`, `Cookie`, tokens, or personal body data. The goal is comparing request structure, not duplicating secrets.

### 9.3. Fuzzing and Regression

Use test corpora and differential fuzzing to generate variations in headers, whitespace, duplicate fields, request targets, chunk boundaries, and protocol translation. Replay corpora across proxy and origin in an isolated environment and compare parse results. Whenever upgrading a proxy, HTTP library, WAF, or runtime, re-run the regression suite before deployment.

Do not test only a single default configuration. Test production-like settings including keep-alive, connection pooling, HTTP/2 negotiation, TLS termination, compression, and active middleware.

## 10. Example Safe Normalization Flow

The pseudocode below illustrates how a gateway should logically process requests. Exact APIs depend on your HTTP server/proxy:

```ts
async function handleIncomingRequest(rawConnection: Connection): Promise<void> {
  // Standard parser handles byte stream and framing; never custom-parse with regex.
  const parsed = await strictHttpParser.readRequest(rawConnection, {
    maxHeaderBytes: 32 * 1024,
    maxBodyBytes: 10 * 1024 * 1024,
    rejectDuplicateHost: true,
    rejectConflictingFraming: true,
    rejectObsoleteLineFolding: true,
    rejectInvalidWhitespace: true
  });

  // Parser returns a single structured representation.
  const canonical = canonicalizeRequestTarget(parsed, {
    allowedForms: ['origin-form'],
    decodePercentEncodingOnce: true,
    rejectEncodedSeparators: true,
    rejectDotSegments: true
  });

  validateAuthority(canonical.authority, allowedHosts);
  validateHeaders(canonical.headers, headerPolicy);

  // Build a fresh upstream request; never forward ambiguous raw framing.
  const upstreamRequest = buildUpstreamRequest(canonical, {
    removeHopByHopHeaders: true,
    setSingleBodyFraming: true,
    overwriteForwardedHeaders: true
  });

  await upstream.send(upstreamRequest);
}
```

This pseudocode illustrates responsibility boundaries rather than a specific library's API. Options such as `rejectConflictingFraming` or `decodePercentEncodingOnce` must be backed by a parser/router with well-defined semantics. Never write an HTTP parser using regex or rely on hypothetical option names in production. For HTTP/2, the parser must resolve frames and pseudo-headers per HTTP/2 before constructing the upstream representation.

## 11. Implementation Checklist

- [ ] Proxy and origin run maintained HTTP parsers with strict settings and are tested together.
- [ ] Body boundaries are determined consistently; `Content-Length`, `Transfer-Encoding`, and chunked encoding are handled cleanly.
- [ ] Requests with both `Content-Length` and `Transfer-Encoding` are rejected or normalized under one consistent rule prior to forwarding.
- [ ] Duplicate `Host`, duplicate framing headers, and ambiguous headers are rejected per policy.
- [ ] Header syntax, whitespace, CR/LF, and `obs-fold` are handled consistently.
- [ ] Hop-by-hop headers are stripped properly; forwarded headers are trusted only from configured proxies.
- [ ] HTTP/2 pseudo-headers, `:authority`, `Content-Length`, and HTTP/1.1 downgrades are verified.
- [ ] Request targets are canonicalized once; routing, WAF, authorization, and caching share the same representation.
- [ ] `Content-Type`, charset, `Content-Encoding`, multipart, and body sizes enforce unified semantics and limits.
- [ ] Framing errors never leave connections open for reuse in an indeterminate state.
- [ ] Origin accepts traffic only from trusted proxies per deployment architecture.
- [ ] Differential testing/fuzzing covers the entire proxy chain with regression runs on every upgrade.
- [ ] Logs include request IDs and parse metadata without storing tokens, cookies, or sensitive bodies.

Consistent parsing between proxy and origin ensures that the WAF, routing, cache, authentication, and application all protect the same logical request. Use standard parsers, reject ambiguous framing and headers, canonicalize request targets consistently, construct fresh upstream requests after parsing, and run differential tests across the full chain. When every hop agrees on body boundaries and header/path semantics, the risk of request desynchronization and request smuggling drops substantially.

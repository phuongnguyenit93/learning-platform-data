# Testing parser differentials between proxy and application

An HTTP request typically passes through a CDN, WAF, load balancer, or reverse proxy before reaching the application server. Each component may parse the request, normalize headers, decode the request target, determine body boundaries, or translate the HTTP version. If the proxy and application interpret the same byte stream in two different ways, one component may inspect request A while the next executes request B. This discrepancy can cause request desynchronization, request smuggling, cache poisoning, misrouting, or security policy bypasses.

**Testing parser differentials between proxy and application** is controlled testing to determine whether components along the path share the same understanding of request structure and semantics. For accepted valid requests, components must agree on request boundaries, method, authority, target, headers, and body after documented transformations. For ambiguous or syntactically invalid requests, the system must reject consistently and never allow leftover bytes to be interpreted as another request.

This is defensive testing in an isolated environment. Never run desynchronization-inducing corpora against production or third-party systems. The goal is to prove that the proxy, WAF, gateway, and application enforce the same contract, without creating test traffic that could interfere with other users' connections.

## 1. Why test parser differentials?

Proxies and applications rarely share the same parser or library version. A proxy may terminate the client connection, parse the request, and construct a new request on an upstream connection. The application server then parses the upstream representation under its own rules. Some components also decode, normalize, or transform the body before forwarding.

Discrepancies can occur in:

- Request/body boundaries and length calculation.
- Duplicate headers, casing, whitespace, ordering, or line folding across field lines.
- Request targets, percent-encoding, dot segments, slashes, and Unicode.
- `Content-Type`, charset, content coding, and multipart boundaries.
- HTTP/2 pseudo-headers and translation to HTTP/1.1.
- Duplicate keys in JSON/XML/forms and how parsers select values.
- Trailers, hop-by-hop headers, and proxy-injected metadata.

If the WAF inspects one representation while the router or business layer uses another, protective rules can be misapplied. For example, the WAF may believe a path is under `/public`, while the router after decoding selects a resource under `/admin`; or the proxy considers the body finished while the application continues reading bytes on the same connection.

### 1.1. Consequences to prevent

| Consequence | Discrepancy mechanism that can lead to it |
|---|---|
| HTTP request smuggling/desynchronization | Hops disagree on which byte ends the current request |
| WAF bypass | WAF inspects a different method, path, or body than the application executes |
| Cache poisoning | Cache key and origin route use different paths/queries or headers |
| Authorization mismatch | Middleware checks one canonical path/resource while handler accesses another |
| Tenant/host confusion | Proxy and application select different authority/`Host` values |
| Request mix-up | Leftover bytes or merged requests on keep-alive connections |
| Audit inconsistency | Edge logs describe a different request than the one the application processed |

## 2. Defining the contract and observation points

Before creating tests, map the exact request path in the target environment: test client -> CDN/WAF (if any) -> ingress/reverse proxy -> service mesh/sidecar -> application server -> router/middleware. Record the protocol on each segment, parser versions, normalization settings, header/body limits, and where TLS terminates.

Every hop does not have to preserve an identical byte stream. A proxy may parse HTTP/2 and emit new HTTP/1.1, dechunk bodies, or add forwarded headers. What must be compared is **request semantics after documented transformations**, not byte-for-byte identity at every hop.

### 2.1. Choosing measurement points

At each observable point, record a safe parse summary:

| Observation field | What to record |
|---|---|
| Test case/request ID | Harness-generated ID; do not trust client input as the authoritative ID |
| Protocol | HTTP/1.1, HTTP/2, or upstream protocol after translation |
| Method | Method accepted by the parser |
| Authority | `Host`/`:authority` selected after validation |
| Request target | Raw target if safe to store, and canonical target used for routing |
| Header metadata | Normalized header names, occurrence counts, and policy-relevant headers; redact sensitive values |
| Framing | `Content-Length`, chunked, or protocol-level body framing |
| Body length | Body bytes accepted by the parser after transformations |
| Content metadata | `Content-Type`, charset, `Content-Encoding`, and decode status |
| Routing result | Upstream/service/route selected via non-sensitive ID |
| Outcome | Accepted/rejected, status, parser error category, and connection disposition |

Do not log `Authorization`, `Cookie`, tokens, passwords, raw bodies, or full header values solely for parser comparison. Use synthetic markers and dummy values for test data. Store hashes of test bodies if byte verification is needed without logging raw content.

### 2.2. Defining invariants

Before running the corpus, document the invariants that must hold:

1. One accepted request at the edge produces exactly one logical request at the application, unless the contract intentionally performs fan-out.
2. Body boundaries and byte counts match after declared transformations.
3. Method, authority, canonical path, and query used for routing/authorization are consistent.
4. Security-relevant headers are not altered or resolved to different values across hops.
5. Requests rejected for framing/grammar errors are never partially forwarded or leave the connection in an undefined state.
6. Any allowed differences, such as HTTP/2 downgrade or stripping hop-by-hop headers, are documented and tested.

## 3. Setting up a safe test environment

Parser differential testing requires visibility at both the edge and the application. Use staging or a lab with the same proxy, WAF, gateway, application server versions, and production-like configuration.

### 3.1. Components of the test harness

- **Corpus generator:** produces valid, boundary, and malformed requests across grammar categories.
- **Raw-capable client:** sends controlled bytes/headers when tests need exact casing, duplicate fields, or framing. Standard HTTP clients often normalize requests before sending.
- **Edge observer:** records the request parsed by the proxy and its accept/reject decision.
- **Application echo/test endpoint:** lab-only, returns or records parse summaries such as method, path, header names, body length, and case ID; performs no sensitive business logic.
- **Comparator:** compares parse summaries across hops against expected outcomes.
- **Connection monitor:** checks whether rejected requests close the connection or get unintentionally reused.

The test endpoint must not echo full request bodies or secrets in responses. It only needs minimal metadata and a harness-generated marker identifying which request reached the backend.

### 3.2. Isolating connections and data

For malformed framing cases, use a dedicated connection per test case. Do not send multiple independent tests over one keep-alive connection unless you have proven the parser and harness preserve boundaries. After a framing or parse error, verify the connection is closed or reset per policy; never let leftover bytes affect the next test case.

Bound rate, corpus size, timeouts, and connection counts. Do not send massive payloads or infinite loops to test DoS. Test resource limits using synthetic thresholds configured in the lab.

## 4. HTTP/1.1 framing test matrix

HTTP/1.1 must unambiguously determine where the message body ends. The following cases belong in the corpus; ambiguous or syntactically invalid cases must be rejected safely.

| Group | Test case | Expected result |
|---|---|---|
| Content-Length | Single valid `Content-Length`, body matches exact byte count | Proxy and application agree on body byte count |
| Chunked | Valid chunked body, properly terminated per grammar | Same body boundary; if proxy dechunks, upstream framing is accurate |
| Duplicate length | Multiple identical `Content-Length` headers | Strict behavior documented; prefer rejecting duplicates at the edge |
| Conflicting length | Multiple differing `Content-Length` headers | Reject and never forward ambiguous requests |
| CL and TE | Both `Content-Length` and `Transfer-Encoding` present | Reject per strict policy; never let hops pick different framing |
| Transfer coding | Unsupported coding or malformed coding syntax | Reject; never guess body length |
| Chunk syntax | Invalid chunk size, delimiter, or terminator | Reject; connection must not be reused in an ambiguous state |
| Truncated body | Connection closes before full body arrives | Must not produce a complete application request |
| Extra bytes | Trailing bytes after request where framing forbids pipelining/body | Must not be silently interpreted as another request |
| Trailer | Valid trailers and forbidden/unsupported trailers | Both hops agree on which fields are accepted and processed |
| Expect | `Expect: 100-continue` per contract | Consistent interim responses and body handling |

When both `Transfer-Encoding` and `Content-Length` appear, many architectures reject immediately at the public edge to eliminate ambiguity. If an architecture has a compatibility normalization rule, it must parse completely under a single rule, strip old framing, and generate a fresh upstream request. Never forward an ambiguous request as-is to the application.

### 4.1. Checking duplicate headers

Do not apply a single string-joining rule to every header. `Content-Length`, `Host`, `Cookie`, `Set-Cookie`, `Forwarded`, and list-valued headers have distinct semantics. The corpus should test:

- Header names with differing casing.
- A field appearing multiple times.
- Identical repeated values vs. conflicting values.
- Comma-separated lists in headers that permit list syntax.
- Headers where occurrence order matters.
- Headers listed in `Connection` as hop-by-hop.

Results must match each header's semantics and the proxy/application configuration. If the proxy merges a critical header while the application selects the last occurrence, that is a discrepancy to fix or reject at the edge.

### 4.2. Whitespace and header syntax

Check whitespace before/after field values, unusual spaces between header name and colon, control characters, misplaced CR/LF, and obsolete line folding (`obs-fold`). The public edge should reject malformed syntax rather than trying to repair it by stripping characters, because proxy and application may repair it differently.

## 5. Request target and canonicalization matrix

Proxies often route based on request target; application routers may decode or normalize further. If the two sides use different paths, the WAF, cache, and authorization may evaluate the wrong resource.

| Group | Test case | Expected result |
|---|---|---|
| Request-target form | `origin-form`, `absolute-form`, `authority-form` for CONNECT, and `asterisk-form` for OPTIONS | Only forms supported by the endpoint/proxy are accepted |
| Percent-encoding | Encoded characters and differing hex casing | One unified decoding rule; no repeated decoding outside contract |
| Separators | Encoded slash/backslash | Rejected or canonicalized under a single rule |
| Dot segments | `.` and `..` in path | Proxy and router resolve or reject identically per policy |
| Repeated slashes | Consecutive slashes and trailing slashes | Routing/cache/authorization use the same canonical path |
| Unicode | NFC/NFD or visually similar characters | Normalization rule defined upfront and applied consistently |
| Case sensitivity | Paths with differing case | Behavior matches actual router/filesystem semantics |
| Query | Duplicate parameters, `+` vs. `%20`, parameter order | Parser and business layer follow documented semantics |
| Authority | Mismatched `Host` and `absolute-form` authority | Reject ambiguous cases; never route on conflicting values |

### 5.1. Comparing raw path and canonical path

In the lab, record both the raw request target and the canonical path used by the router. Do not store sensitive query values; log parameter names, counts, or a redacted test form. Verify that the WAF, cache key, rate limiter, and authorization use the same canonical representation.

Do not decode percent-encoding in multiple independent middleware layers. Pick one canonicalization point, define exactly how many decode passes occur, and specify how encoded separators, dot segments, backslashes, and Unicode are handled. If a unique interpretation is impossible, reject the request.

### 5.2. Testing routing and authorization together

Parsers may agree, yet the application may still use two different path representations in middleware and handlers. Add an assertion that the authorized resource ID/route matches the resource accessed by the handler. Do not compare only status codes; inspect resource markers in the lab and verify no unintended side effects occurred.

## 6. Header semantics and proxy transformations

A proxy may strip hop-by-hop headers, add `Forwarded` or `X-Forwarded-*`, normalize `Host`, and alter connection metadata. Those transformations must have an explicit contract.

### 6.1. `Host`, `:authority`, and forwarded headers

In HTTP/1.1, `Host` identifies the authority. In HTTP/2, `:authority` carries authority information. If both `Host` and `:authority` appear invalidly or conflict, the gateway must reject rather than letting each hop pick a different value.

`Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and `X-Forwarded-For` are trustworthy only when overwritten or appended by a trusted proxy under a deterministic rule. Clients must not be able to supply values that the application treats as authoritative. Test direct-to-origin paths to ensure internal headers cannot be spoofed.

### 6.2. Hop-by-hop headers

HTTP/1.1 `Connection` can nominate fields meaningful only on a single hop. The proxy must remove nominated fields and connection-specific headers per protocol rules before constructing an upstream request. Do not blindly forward `Connection`, `Keep-Alive`, `Proxy-Connection`, `Upgrade`, or `Transfer-Encoding` to a hop speaking a different protocol.

Test which headers are stripped, preserved, or regenerated. Applications should not rely on a hop-by-hop header removed by the proxy. For end-to-end headers, ensure the proxy does not accidentally drop or alter values in ways that change authorization or business semantics.

## 7. HTTP/2 and translation to HTTP/1.1

Many systems accept HTTP/2 from browsers but forward HTTP/1.1 to backends. The proxy must translate frames/pseudo-headers into a new upstream request. This is a parser boundary requiring dedicated tests.

| Group | Test case | Expected result |
|---|---|---|
| Pseudo-headers | Missing, duplicate, or misordered `:method`, `:scheme`, `:authority`, `:path` | Gateway rejects invalid requests |
| Authority | `:authority` conflicting with `Host` | Reject; never yield two different routing values |
| Body length | `Content-Length` mismatching total DATA frame bytes | Reject stream/request per protocol |
| Forbidden fields | Connection-specific headers invalid in HTTP/2 | Reject or handle per protocol; never forward broken semantics |
| Downgrade | HTTP/2 request translated to HTTP/1.1 | Method, authority, target, body, and end-to-end headers preserve meaning |
| Stream lifecycle | Stream reset or incomplete body | Never emit an unintended complete upstream request |

HTTP/2 does not use `Transfer-Encoding: chunked` framing like HTTP/1.1. Bodies are delimited by DATA frames and stream end. When the gateway constructs an upstream HTTP/1.1 request, it must emit valid new framing, compute length from actual byte representation, and strip obsolete headers.

## 8. Body parsers: Content-Type, charset, and nested formats

Even when body boundaries agree, the proxy/WAF and application can still parse the content differently. Test every format the API genuinely supports.

### 8.1. JSON

Cases to include:

- Valid and malformed JSON.
- Duplicate object keys.
- Large numbers exceeding safe integers or decimal precision.
- Strings with Unicode, escape sequences, and JSON-permitted control characters.
- Overly deep nested objects/arrays or excessive element counts.
- Valid/invalid `Content-Type` and unsupported charsets.

Some parsers keep the last key on duplicate JSON keys, while other tools error or preserve multiple occurrences. If the WAF inspects the first occurrence while the application uses the last, policies can be bypassed. For sensitive endpoints, reject duplicate keys or guarantee every parser shares identical semantics.

### 8.2. Form URL-encoded

Check duplicate parameters, `+` vs. `%20`, invalid percent-encoding, charsets, and parameter ordering. For example, `role=user&role=admin` may be parsed as first value, last value, array, or error. The contract must define behavior explicitly; never let proxy and application choose differently.

### 8.3. Multipart/form-data

Check valid boundaries, part headers, duplicate field names, filenames, charsets, file sizes, part counts, and nested parts if supported. WAF and application must agree on which fields are files, which are text, and how filenames are handled. Never trust client-supplied extensions or `Content-Type` to determine file safety.

### 8.4. XML

If an endpoint accepts XML, check namespaces, duplicate elements per schema, encoding declarations, and malformed structures. Disable DTDs/external entities and XInclude when unneeded; never let proxy and application use different resolvers. Bound entity expansion, depth, and document size to prevent resource exhaustion.

### 8.5. Content-Encoding and decompression

If the proxy decompresses `gzip` or another content coding, verify body byte lengths before and after decompression, and check that `Content-Encoding` and `Content-Length` headers are updated accurately. Bound compressed size, decompressed size, compression ratio, and processing time. Never let the proxy inspect one representation while the application processes another outside the contract.

## 9. Comparing results and classifying discrepancies

A test case is not simply pass/fail by HTTP status. The comparator must identify where in the chain behavior diverged and whether that divergence is permitted by design.

| Observed result | Interpretation | Action |
|---|---|---|
| Edge and application produce matching semantic summaries | Request parsed consistently for that case | Save as regression case |
| Edge rejects, but application accepts when called directly | Bypass path around edge policy exists | Block direct origin access or enforce policy at origin |
| Edge accepts, but application parses differently | Parser differential | Fix parser/config or normalize into a fresh upstream request |
| Edge accepts, but application fails to receive | Possible protocol/limit mismatch | Identify hop and contract; avoid blind retries |
| One request produces multiple requests at application | Potential desynchronization or unintended retry/fan-out | Halt test, isolate connection, and investigate framing |
| Rejected request allows leftover bytes to be processed next | Unsafe connection state | Close/reset connection and add regression test |
| Canonical paths differ | Routing/cache/auth can diverge | Unify canonicalization or reject ambiguity |
| Sensitive header altered/dropped | Policies may evaluate different values | Fix forwarding/normalization and verify trust boundaries |

### 9.1. Counting requests at each hop

Each test case should carry a harness-generated case ID. Count how many times the case ID appears at the edge and at the application. For an accepted request, expect one logical handling at the application unless the contract permits retries/fan-out. For a request rejected at the edge, the application must never receive it.

If a connection carries multiple valid requests, verify ordering and boundaries stay intact. For malformed framing, use a dedicated connection and do not send subsequent cases on that connection.

### 9.2. Comparing side effects

Test endpoints should only record markers in a test store or return parse summaries. Never trigger payments, emails, provisioning, or real-world actions. When testing authorization, use dummy resources and verify no unintended changes occurred.

## 10. Differential fuzzing and regression

Once a manual corpus exists, property-based testing or differential fuzzing can generate variants around the grammar. The fuzzer should mutate one property at a time or record seeds for reproduction.

Useful mutation dimensions:

- Header casing, ordering, whitespace, and occurrence counts.
- `Content-Length`, chunk boundaries, and message termination across valid/invalid cases.
- Percent-encoding, encoded separators, dot segments, and Unicode normalization.
- `Content-Type`, charset, compression, and body nesting.
- HTTP/2 pseudo-headers, stream end, and downgrade mappings.
- Duplicate keys/parameters in JSON, forms, or multipart.

Safe workflow:

1. Run only on approved lab/staging environments.
2. Use synthetic payloads; never use credentials or real user data.
3. Bound rate, size, time, and connection counts.
4. Use separate connections for malformed framing tests.
5. Record seeds, parser/proxy versions, and configurations for reproduction.
6. When a discrepancy is found, minimize the case to its smallest reproducing variant.
7. Convert the case into a regression test and re-run after upgrades.

Do not treat a fuzzer finding zero discrepancies as absolute proof of safety. A corpus covers only a slice of the grammar, configuration, and code paths. Combine RFC-driven tests, realistic test cases, configuration reviews, and end-to-end testing.

## 11. Example comparator structure

The pseudocode below illustrates comparing semantic summaries without sending exploit payloads or depending on a specific proxy:

```ts
type ParseSummary = {
  caseId: string;
  accepted: boolean;
  method?: string;
  authority?: string;
  canonicalPath?: string;
  framing?: 'content-length' | 'chunked' | 'protocol-stream';
  bodyBytes?: number;
  routeId?: string;
  errorCategory?: string;
};

function compareSummaries(
  edge: ParseSummary,
  application: ParseSummary
): string[] {
  const differences: string[] = [];

  if (edge.caseId !== application.caseId) {
    differences.push('case identity mismatch');
  }
  if (edge.accepted && !application.accepted) {
    differences.push('edge accepted but application rejected');
  }
  if (!edge.accepted && application.accepted) {
    differences.push('application accepted a request rejected by edge');
  }

  if (edge.accepted && application.accepted) {
    if (edge.method !== application.method) differences.push('method mismatch');
    if (edge.authority !== application.authority) differences.push('authority mismatch');
    if (edge.canonicalPath !== application.canonicalPath) differences.push('path mismatch');
    if (edge.bodyBytes !== application.bodyBytes) differences.push('body length mismatch');
    if (edge.routeId !== application.routeId) differences.push('route mismatch');
  }

  return differences;
}
```

In real systems, edge and application summaries may differ in fields or framing because the proxy intentionally translates protocols. Compare against the post-transformation contract; for example, if the edge receives chunked encoding while upstream uses `Content-Length`, differing framing labels are valid as long as body byte counts and request semantics match. The comparator must model permitted transformations rather than demanding absolute field-for-field equality.

## 12. When a parser differential is detected

Prioritize remediation in order:

1. Stop running the corpus on the affected connection if there are signs of desynchronization; never reuse that connection.
2. Save the case ID, seed, versions, and redacted parse summaries; do not save production secrets or raw payloads.
3. Identify the first hop whose parse result diverges from the contract.
4. Inspect parser versions, framing configuration, header normalization, request targets, and protocol downgrades.
5. Prefer rejecting ambiguous requests at both edge and origin; avoid fixing them with conflicting ad-hoc rules.
6. If the proxy normalizes, emit a fresh upstream request with consistent framing/headers.
7. Ensure the origin cannot be called directly to bypass edge policies, or enforce essential controls at the origin itself.
8. Add regression tests covering the entire chain and roll out with monitoring.

Do not remediate solely by adding a WAF signature string when the root cause is differing parsers. WAF rules can be evaded with syntactic variants; fix the parse/normalization boundary and control the exact request the application actually processes.

## 13. Testing checklist

- [ ] Mapped the full proxy/WAF/gateway/service-mesh/application path and protocol at each hop.
- [ ] Documented parser versions, configurations, and permitted normalizations/transformations.
- [ ] Synthetic case IDs and parse summaries exist at both edge and application.
- [ ] Invariants cover request counts, body boundaries, method, authority, canonical path, headers, and routes.
- [ ] HTTP/1.1 framing tests cover `Content-Length`, chunked, duplicates/conflicts, truncated bodies, and trailers.
- [ ] Header tests cover duplicates, casing, whitespace, `obs-fold`, and hop-by-hop semantics.
- [ ] Request-target tests cover percent-encoding, separators, dot segments, Unicode, and query duplicates.
- [ ] HTTP/2 tests cover pseudo-headers, authority, DATA length, and downgrade to HTTP/1.1.
- [ ] Body parser tests cover JSON duplicate keys, form duplicates, multipart, XML, and content encodings if supported.
- [ ] Parser/resource limits include body size, depth, counts, timeouts, and decompression bounds.
- [ ] Malformed requests are rejected consistently; connections are never reused in an ambiguous state.
- [ ] Direct-origin paths are controlled so edge policies cannot be bypassed.
- [ ] Logs/telemetry redact tokens, cookies, bodies, and personal data.
- [ ] Differential fuzzing runs only in lab/staging with rate/size/time limits.
- [ ] Every discrepancy is converted into a regression test and re-run on proxy/parser upgrades.

Parser differential testing detects where proxies, WAFs, and applications disagree on the meaning of the same request. Compare semantic parse summaries across the entire path, test framing/headers/targets/bodies and protocol downgrades, and reject ambiguous requests or normalize at a single authoritative point. Combine controlled corpora, differential fuzzing, request-count observation, and post-upgrade regression testing to ensure the request inspected is the exact request executed by the application.

# Introspection Payload Size

**Chapter:** Performance  
**Lesson:** Introspection Payload Size  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Language:** English

When an API uses an **opaque access token** in OAuth 2.0, the Resource Server (RS) usually does not decode the token into permissions itself. Instead, it calls **Token Introspection** on the Authorization Server (AS) per **RFC 7662**, sending the token in an authenticated HTTP request and receiving JSON describing its state and potential metadata. This is a critical security boundary, and at the same time can become a source of **latency, bandwidth, JSON processing CPU, memory allocation pressure, garbage collection, and load on the AS**.

**Introspection payload** refers to the entire content the application needs to send and receive in this exchange: the opaque token length in the form request, response fields, JSON representation, the metadata needed for the RS to make authentication/authorization decisions, and the size transmitted across HTTP layers. When designing for performance, you cannot only ask “how many bytes is the JSON?”—you must ask **whether those bytes are necessary, permitted to be disclosed to this caller, bounded by limits, and processed according to the right token state/profile.**

This lesson belongs to the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module, helping explain how opaque tokens differ from JWTs, how an RS verifies via introspection, and how to manage scopes/audience/expiration/revocation/caching and fault tolerance. Payload optimization is only one part of total cost. If trimming the response saves 1 KB but causes the RS to skip audience or sender-binding checks, that “optimization” is unacceptable.

> **Principle:** The AS returns **enough evidence for the RS to make the right decision**, not the entire user profile or unnecessary grant state. The RS bounds size, data types, JSON depth, and processing time; unverified tokens or contract-violating metadata must be safely rejected and never granted access by default.

**Example context:** one AS `https://auth.example.test` and three RSs: Orders (`orders-api`), Billing (`billing-api`), and Reports (`reports-api`). The illustrative opaque tokens, payloads, hosts, latencies, QPS, versions, and limits are synthetic data; they **are not default values mandated by RFC 7662**. Examples use Java 17+, Spring Boot 3.x, Spring Security 6.x, JUnit 5, and HTTP clients; verify versions before compiling or deploying. `SPECIAL_NOTE` has no additional constraints.

## Learning Objectives

1. Accurately describe the **POST request** and **JSON response** of RFC 7662, especially the required `active` field and optional metadata.
2. Distinguish **application payload size**, HTTP size on the wire, TLS overhead, and JSON parsing/CPU cost.
3. Identify minimum required fields per the **AS–RS contract**, including scope/audience/expiry/client identity/token binding.
4. Explain why metadata reduction must be coordinated between the AS and RS; **never drop authorization evidence or break the token profile**.
5. Design response budgets, parser limits, timeouts, content-type checks, and controlled streaming/buffering.
6. Estimate bandwidth, memory churn, and AS load from QPS, response size, cache hit ratio, and latency.
7. Distinguish p50/p95/p99 latency, queueing, cold starts, handshakes, and network transfer.
8. Evaluate payload compression, keep-alive, HTTP/2, and caching based on measurement rather than guesswork.
9. Verify revocation staleness, fail-closed behavior, and response privacy when caching/optimizing.
10. Build metrics and a benchmark/test matrix covering large payloads, malformed JSON, AS errors, and multiple RSs.

---

## 1. What is the introspection payload?

In a typical flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server

    C->>RS: GET /api/orders/123 + Authorization: Bearer T
    RS->>AS: POST /introspect (token=T, caller auth)
    AS->>AS: Look up token state and caller rights
    AS-->>RS: HTTP 200 + {"active":true,"scope":...}
    RS->>RS: Verify issuer/audience/exp/profile/scope
    RS-->>C: Resource response, or 401/403
```

Components of the exchange:

| Part | Example | Purpose | Performance / security risk |
| --- | --- | --- | --- |
| Request URL | `/oauth2/introspect` | Routes to trusted endpoint | SSRF/redirect if taken from client |
| Caller authentication | Basic, mTLS, or AS-required method | Authorizes RS to introspect | Secret exposure/handshake |
| Form body | `token=T&token_type_hint=access_token` | Specifies token | Bandwidth, raw bearer leak |
| HTTP headers | Content-Type, Accept, Authorization | Declares media type, authenticates | Header size, credentials |
| Response status | HTTP 200 or HTTP errors | Transport/protocol signal | 200 does not by itself mean active |
| Response `active` | `true` or `false` | Token status | Boolean required by RFC |
| Response metadata | scope, client_id, sub, exp, aud, iss, cnf... | RS checks trust/permission | Size, privacy, parsing |
| TLS/transport | HTTPS, keep-alive | Protects confidentiality and performance | RTT, handshake/connection pool |

**Request payload** and **response payload** are two different optimization axes. The request is usually very short compared to a metadata-rich response, but can spike when the token string is abnormally long or a large client assertion is used. A sender can control token input, so the RS must bound token length before forwarding to the AS.

### 1.1. Opaque tokens do not necessarily have a fixed length

An opaque access token may be a random reference string, but **OAuth does not mandate a fixed length** across all providers. Do not build a parser assuming “it's definitely only 32 characters”; nor should you allow a 10 MB token to produce huge outbound forms and logs. Set a **maximum accepted token size** per the AS issuance contract and test its boundary.

### 1.2. Introspection is not JWT validation

Self-contained JWTs often let the RS validate signatures/claims locally, at the cost of signature verification, JWKS caching, and revocation state lag. Opaque tokens require an AS lookup or shared trusted state. Thus, optimizing the payload/HTTP path directly impacts p99 when the RS calls the AS per request; overall comparisons must include **freshness, revocation, network trust, and security policy**, not just bytes.

### 1.3. Not every request has to call the AS

If the RS has a policy-approved **positive introspection cache**, some requests can reuse unexpired verified evidence without calling the AS. Cache hits reduce payload/AS QPS, while introducing a revocation window. Benchmarks must therefore separate the **AS-call path** from the **cache-hit path**.

## 2. Request structure per RFC 7662

### 2.1. HTTP POST form-urlencoded

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <SYNTHETIC_RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_SYNTHETIC_TOKEN>&token_type_hint=access_token
```

Key points:

- `token` is the required form parameter identifying the token to introspect.
- `token_type_hint` is **optional**; the AS may use it for faster lookup, but must not rely on the hint as proof of token type.
- The RS must be authenticated/authorized per AS policy and cannot use the user's bearer token in place of the caller secret.
- Do not send the token via GET/query string, as it easily leaks into URLs/history/proxy logs.
- Do not log the HTTP form body or Basic client credentials when measuring payload.
- If the token contains `+`, `&`, `=`, `%`, or special characters, **form encoding** must be handled properly.

### 2.2. How is form request size calculated?

Example synthetic token string of 64 ASCII characters and form:

```text
token=<64 ASCII characters>&token_type_hint=access_token
```

Total form body bytes depend on:
- Length **after form encoding**, not just Java `token.length()`.
- Field names and `=`/`&` delimiters.
- Whether `token_type_hint` is included.
- Character encoding, typically UTF-8.

Beyond the body, there is header/TLS/TCP/HTTP framing overhead; when reporting “payload KB”, always specify the **measurement layer**.

### 2.3. Invalid input must not be amplified to the AS

If a client sends an oversized Bearer token or characters invalid under parser policy, the RS should reject it **before making an outbound call**. Test:
- Missing Authorization header.
- Empty token.
- Token at exact limit.
- Token exceeding limit.
- Header exceeding reverse proxy/Servlet bounds.
- Token containing characters requiring percent encoding.
- Random token spraying with many unique values.

**Never** truncate an oversized token and send the truncated value to the AS: truncation can cause aliasing, inaccurate auditing, or token collisions. Reject the entire invalid input.

## 3. Response structure per RFC 7662

### 3.1. Inactive token

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Per RFC 7662, `active` is a **required boolean**. An inactive response is usually minimal and should not disclose grants/subject to an unauthorized caller. HTTP 200 here indicates success of the **introspection request**, not that the token is active.

### 3.2. Active token

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "orders-web",
  "token_type": "Bearer",
  "exp": 1893456900,
  "iat": 1893456000,
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test"
}
```

This is an **illustrative payload**. Fields other than `active` are optional under RFC 7662 or defined by extensions/profiles. If the Orders contract requires `iss`/`aud`/`exp`, that is an **application requirement** to enforce and test, not a claim that every RFC-compliant AS returns them.

### 3.3. Common fields

| Field | Meaning | Required for every RS? | Performance / privacy notes |
| --- | --- | --- | --- |
| `active` | Whether token is valid per AS verdict | Yes, required by RFC | Boolean, reject wrong type |
| `scope` | Granted scopes, space-delimited string on the wire | Depends on authorization policy | Length grows with scope count |
| `client_id` | OAuth client issued the token | If client/workload policy needs it | Do not assume it is a human subject |
| `token_type` | Token type (e.g., Bearer) | Per token profile | Do not auto-convert unknown to Bearer |
| `exp` | Expiry NumericDate seconds | If RS uses expiry/cache guard | Do not confuse seconds/milliseconds |
| `iat` | Issued-at | When AS/RS contract needs it | Not a required field |
| `nbf` | Not-before | When policy requires it | Do not ignore in profiles that need it |
| `sub` | Principal subject | If user identity policy needs it | PII/correlation |
| `aud` | Audience/resource | If RS checks target resource | May be String/list per profile |
| `iss` | Issuer | If multi-AS/trust policy needs it | Exact trust match |
| `jti` | Token ID | When an authorized use case needs it | Stable correlation/privacy |
| `username` | Human-readable name | Usually unnecessary in APIs | PII, do not include by default |
| `cnf` | Sender-constrained token confirmation | If mTLS/DPoP-bound | Requires separate request proof |
| Custom entitlements | Grant/role/tenant claims | Only per contract | Can bloat payload significantly |

**Every retained field must have a reason:** authentication, authorization, token binding, audit contract, or an approved workflow. A “full user profile” should not travel with every introspection response if the RS only needs `sub`, `aud`, `exp`, and a few scopes.

### 3.4. An AS response is not an authoritative user directory

User profile data changes frequently and is sensitive. Packing dozens of claims such as email, address, hundred-element groups, and per-object permissions into introspection inflates payload size and increases stale-claim risk. If the RS needs RBAC/ABAC, clarify which data the AS owns versus what belongs to **domain policy/Directory**, and check freshness separately. Do not trim security-essential fields by letting all requests through.

## 4. Per-Resource-Server payloads, not “one giant JSON”

Suppose the AS issues tokens for Orders, Billing, and Reports:

| RS | Required authorization | Example minimal AS metadata | Unnecessary by default |
| --- | --- | --- | --- |
| Orders | `orders:read`/`orders:write`, valid audience, expiry | `active`, `iss`, `aud`, `exp`, `scope`, `sub`/`client_id` per profile | Email, address, full role tree |
| Billing | `payments:read`/`payments:approve`, valid audience, sender proof | Above fields + `cnf` when bound | Orders object permissions |
| Reports | `reports:read`/`reports:export`, workload profile | `active`, `iss`, `aud`, `exp`, `scope`, `client_id`, binding metadata if applicable | Human username/profile |

### 4.1. Caller-scoped response

The AS knows the **authenticated RS caller** and can apply a **visibility policy** to return only metadata that the caller is permitted to see. This reduces size while protecting privacy. However, response limits/formats must be documented in the AS–RS contract and must never wrongly return `active:true` to a caller that should not introspect that token.

### 4.2. Do not distort scope via arbitrary “scope filtering”

If a token holds scopes for multiple resources, the AS should not return inappropriate scopes just to “make it smaller” in a way that misleads the RS about grants. Only emit required scopes once a **resource-specific authorization policy** is defined and aligned with the contract. The RS must still verify `aud`/scopes accordingly; never treat a missing field as default permission.

### 4.3. Never drop `cnf` to save bytes

An AS response contains `cnf.jkt` for DPoP or `cnf["x5t#S256"]` for certificate-bound mTLS tokens. If a proxy/decorator strips `cnf` to shrink payload size and the RS treats the token as a plain bearer token, that is a **sender-binding downgrade**. Never optimize by removing information that drives request proof verification.

## 5. “Small” is not enough: JSON quality matters more than byte count

Short JSON containing the wrong field type is a risk. A larger response with a clear, bounded contract can be safer than an “optimization” that confuses the parser.

### 5.1. Minimum validation

- Response must be a JSON object per contract.
- `active` is a **boolean**, not string `"true"` or integer `1`.
- Reject duplicate security-sensitive keys with differing semantics (e.g., two `active` keys) unless the parser/profile defines safe behavior; reject ambiguous JSON.
- `exp` on the wire is NumericDate; an adapter may normalize it to `Instant`. Test units and overflow.
- `scope` has a clear schema (String on the wire; internal normalized Collection may be supported).
- `aud`/`iss` are verified against the AS–RS contract.
- Bound tokens must retain/validate `cnf` and request proofs.
- Unknown fields must never auto-map to `ROLE_ADMIN` or new scopes.

### 5.2. Depth and cardinality bounds

Responses may contain unexpected arrays/nested objects. Bound:
- max **decompressed** response bytes;
- max JSON nesting depth;
- max string length;
- max property count / array elements;
- max scope count, scope length, and claim types;
- parse deadline/CPU budget;
- HTTP read timeout and connection limits.

Do not treat a “small-looking JSON object” as safe if it holds huge strings/arrays or compresses at a thousand-to-one ratio.

### 5.3. ASCII, UTF-8, and byte units

`String.length()` in Java counts UTF-16 code units; UTF-8 payload bytes can differ. To measure actual application payload bytes, encode as UTF-8 and check `byte[]` length, or count bytes in transport instrumentation. Scope names are typically ASCII in examples, whereas custom claims/usernames may use multibyte UTF-8.

## 6. Distinguishing size layers

When saying “the introspection payload is 2 KB”, specify what is being measured:

| Size | Where measured | Includes |
| --- | --- | --- |
| Request body bytes | Body before network | `token=...` after form encoding |
| Response body bytes | UTF-8 JSON after decoding | JSON metadata |
| Encoded body bytes | After Content-Encoding if used | Can differ from decompressed bytes |
| HTTP message bytes | Headers + body/framing | Basic headers, content-type, status |
| Transport bytes | Network counters | TLS/TCP/HTTP overhead, retransmissions |
| Heap allocation bytes | JVM allocation profiler | Strings, JSON tree, wrapper objects, copies |
| Log/trace bytes | Observability pipeline | Safe metadata only, no raw body |

### 6.1. Content-Length is not parser memory

`Content-Length` describes entity body length at that transport layer, not the heap allocations of the JSON parser, the decompressed body, or additional application copies. For compressed responses, **bound both encoded and decompressed sizes**.

### 6.2. Framing/MTU and round trips

Smaller responses can reduce frames/segments, but never claim “1 KB is always faster than 2 KB.” Over fast links, **RTT, TLS handshakes, queueing, and AS database lookups** can dominate latency; measure component contributions before optimizing payload size.

### 6.3. Stripping whitespace does not solve everything

JSON minification removes spaces/newlines and saves some bytes, yet **does not remove semantically redundant data**. An array of 200 roles or long custom claims remains large. Prioritize removing **unnecessary fields and values** per contract; minification is only a minor secondary optimization.

## 7. Estimating payload cost by QPS

Let:

- `Q` = protected requests arriving at the RS per second;
- `h` = cache hit ratio of verified introspection results;
- `m = 1-h` = cache miss fraction;
- `S_req` = average request body/form bytes;
- `S_res` = average response body bytes, which can differ for active/inactive;
- `N` = number of RS instances, affecting concurrency, not multiplying Q again if Q is cluster-wide traffic.

Estimated AS introspection request rate:

\[
Q_{\mathrm{AS}} \approx Q \times (1-h)
\]

Total two-way body bandwidth:

\[
B_{\mathrm{body}} \approx Q_{\mathrm{AS}}(S_{\mathrm{req}}+S_{\mathrm{res}})
\]

The unit of `B_body` is bytes/second, **excluding** HTTP/TLS/TCP overhead, retries, failed requests, error response bodies, or push invalidation.

### 7.1. Illustrative example

Suppose:
- `Q = 20,000` protected requests/s (cluster-wide);
- `h = 0.90`;
- request body `S_req = 150 B`;
- active response body `S_res = 1,200 B`.

Then:

\[
Q_{\mathrm{AS}} = 20.000 \times 0,10 = 2.000/s
\]

\[
B_{\mathrm{body}} = 2.000 \times (150+1.200)
= 2.700.000\text{ B/s}
\]

This equals roughly **2.7 MB/s** (decimal) of two-way body traffic and about **233 GB/day** if sustained continuously for 24 hours—**not** total network billing due to framing overhead and other traffic.

Without caching (`h=0`), body bandwidth rises to **27 MB/s**, about **2.33 TB/day**. Caching yields huge savings, yet must trade off against freshness/revocation policy—never set `h=0.9` by caching for 24 hours.

### 7.2. Reducing active response from 1,200 B to 500 B

At `Q_AS=2,000/s`:
- Savings: `700 B × 2,000 = 1,400,000 B/s` ≈ **1.4 MB/s**.
- Savings: ≈ **121 GB/day** of body egress assuming constant traffic.

However, p99 gains may be small if DB lookup/RTT dominates. **Check a performance profiler before and after**; never trade away scope/audience/expiry checks just to shave 700 bytes.

### 7.3. Active and inactive payload sizes differ

When many random invalid tokens arrive, the AS usually returns minimal `{"active":false}` so average response size drops, yet QPS/DB lookups/rate limiting can climb. Therefore do not look only at `avg_response_bytes` and conclude the AS load fell; measure **QPS, CPU, inbound RPS, decision latency, and denial categories** together.

## 8. Latency budget from request to response

Token validation latency on the cache-miss path can be decomposed as:

\[
L_{\mathrm{total}}
= L_{\mathrm{pool}}
+ L_{\mathrm{connect/TLS}}
+ L_{\mathrm{network}}
+ L_{\mathrm{AS\ lookup}}
+ L_{\mathrm{serialization}}
+ L_{\mathrm{transfer}}
+ L_{\mathrm{parse}}
+ L_{\mathrm{policy}}
\]

This is a **decomposition model**; in practice some steps overlap, keep-alive/HTTP2 changes the structure, and instrumentation adds its own overhead.

### 8.1. Do not blame JSON bytes for all latency

Illustrative cache-miss breakdown:
- Connection pool wait: 4 ms.
- Network RTT/transfer: 18 ms.
- AS token store lookup + caller policy: 9 ms.
- JSON serialize + parse: 2 ms.
- RS policy mapping: 1 ms.

Total is roughly **34 ms**. Cutting JSON parse from 2 ms to 1 ms saves 1 ms; if pool queueing spikes from 4 to 50 ms during a burst, p99 remains bad. Measure the actual components before building a custom binary introspection protocol.

### 8.2. Analyzing p50/p95/p99

- p50 reflects the median and often hides bursts.
- p95/p99 are sensitive to queueing, cache miss storms, GC pauses, TLS re-handshakes, and slow AS replicas.
- Cache-miss p99 latency differs from overall protected request p99 latency.
- Histogram buckets must have sufficient resolution around target SLOs; never infer p99 from averages.

**Never** use the average `(p99_cache_hit + p99_cache_miss)/2` to estimate overall p99; mixture percentiles cannot be computed that way.

### 8.3. End-to-end SLO

An Orders API might set an example SLO: p99 authn latency under 100 ms when the AS is healthy, which is a **hypothetical internal target**. If AS calls in another region take 200 ms, no amount of “payload compression” guarantees 100 ms. Locality/network, connection pooling, caller policy, and cache freshness must be designed appropriately.

## 9. CPU, JSON parsing, and Java heap churn

### 9.1. Every introspection miss creates allocations

A pipeline can allocate:
- encoded form body bytes;
- HTTP request objects + headers;
- response bytes/buffers;
- JSON parser tokens/tree model;
- Map/Collection for claims;
- `OAuth2AuthenticatedPrincipal`;
- `SCOPE_*` authority objects;
- immutable/copied structures;
- cache entry.

Each step can copy data; **bytes allocated per request** can be many times the response body size. Watch the allocator/profiler rather than only HTTP `Content-Length`.

### 9.2. Streaming parse vs. buffering

A streaming parser can lower peak memory for some payloads, but introspection responses are typically small and frameworks often buffer anyway. Do not assume a custom streaming implementation is always better: code complexity, correctness, and attacker input limits can outweigh the benefits.

In particular, **streaming does not exempt** max-bytes, max-depth, and JSON semantics limits (duplicate keys/types). Never accept `active:true` and skip the rest of the metadata before parsing/validating the full response.

### 9.3. G1/ZGC and GC metrics

Java GC choice depends on service workload. Measure:
- allocation rate (bytes/s);
- GC pause p95/p99;
- live heap and old-generation pressure;
- per-request allocations via JFR/profiler;
- serialization/deserialization CPU time;
- connection pool utilization.

Do not choose ZGC, heap settings, or swap JSON libraries based solely on this example; benchmark with production-like traffic, JVM version, and actual AS profiles.

## 10. Security boundary: how should oversized responses be handled?

Even a legitimate AS can return abnormal payloads due to misconfiguration, scope explosion, or bugs. If the AS is compromised or an untrusted intermediary exists, huge/deeply nested JSON is also a DoS vector.

### 10.1. Contract-based limits, not one number for every system

Example parameter definitions:

```text
MAX_BEARER_TOKEN_BYTES            = 4096
MAX_INTROSPECTION_RESPONSE_BYTES  = 16384  (decompressed)
MAX_JSON_DEPTH                   = 16
MAX_SCOPE_COUNT                  = 64
MAX_SCOPE_LENGTH                 = 128
MAX_AUDIENCE_COUNT               = 32
HTTP_RESPONSE_TIMEOUT            = 500 ms
```

**These numbers are purely illustrative, not Spring/RFC defaults.** They must be chosen after surveying legitimate AS responses—accounting for UTF-8, multi-audience, sender-binding metadata, and contract compliance—followed by review and rollout policies. Too tight a bound can cause 401/availability incidents for valid tokens; too loose a bound enables DoS.

### 10.2. Bound bytes before parsing

- Bound network/buffer bytes; for decompression, bound **output bytes**.
- Do not check `Content-Length` alone, as the header may be missing/wrong or the payload chunked/compressed.
- Never call `readAllBytes()` on an unbounded response.
- Never build a full response `String` before checking byte size.
- Validate Content-Type/charset per contract; reject non-JSON/malformed payloads.
- Reject duplicate security-relevant fields if the parser/policy has ambiguity.
- When bounds are exceeded: **never** fall back to an active principal.
- Error logging: record `response_too_large`, AS alias, and request ID; do not log the response body.

### 10.3. Compression bomb warning

A gzip-compressed JSON of a few KB can expand to tens of MB via repeated content, exhausting parser memory. Bound both raw encoded bytes **and** decoded bytes, and limit expansion ratio/CPU if needed. Compression must never create a “shortcut” skipping field validation.

### 10.4. Never truncate AS responses

If the body exceeds max, **reject the whole response**; never truncate to `{"active":true,...}` and parse partially, because security fields can sit after the cutoff. Never use regex scanning for an active flag on raw JSON to “go faster.”

## 11. Authorization Server optimization: return only required fields

The smallest meaningful response **is not always `{"active":true}`**. If Orders needs issuer/audience/expiry/scopes to authorize, dropping those fields leaves the RS without sufficient evidence. Design the **data contract** before measuring bytes.

### 11.1. Tiering metadata

| Group | Illustrative fields | Decision |
| --- | --- | --- |
| Status | `active` | Required by RFC 7662, boolean |
| Access restrictions | `iss`, `aud`, `exp`, `nbf` if policy uses | Required per RS profile |
| Permissions | `scope`/trusted entitlements | Only necessary grants |
| Identity/profile | `sub`, `client_id`, `token_type` | Per human/workload profile |
| Sender constraint | `cnf` | Never drop for mTLS/DPoP-bound tokens |
| Audit/lifecycle | `iat`/`jti` | Only when required by contract |
| Human profile | `username`/`email`/`name` | Avoid by default |
| Custom groups/tenants | lists of roles/entitlements | Can bloat payload significantly |

### 11.2. Caller-scoped projection

The AS authenticates `orders-rs` and can return the subset of metadata that caller is permitted to see. Billing may need different `cnf`/audience. Projection policies must bind to the **authenticated RS caller**, the real token, and AS authorization policy—never take a “requested audience” from a client-supplied header to disclose data.

### 11.3. Contracts must remain stable

If the AS wants to change `scope` from a wire String to an internal Collection, add an `aud` array, or drop `sub`, tests and compatibility reviews are required. RFC 7662 has optional fields, yet if the RS contract requires them, **dropping a field is a breaking change** and the RS must fail closed per policy.

### 11.4. Do not stuff object permissions into introspection

`orders:read` does not mean the user can view every order. The AS need not send thousands of object IDs for the RS to perform BOLA/owner checks. Place domain authorization at the proper source and cache it separately per its freshness needs; never treat a missing tenant list as default permission.

## 12. Resource Server optimization: accurate projection and parsing

After the AS returns a response, the RS must verify:
1. The response came from a **trusted AS endpoint** and the RS caller is authenticated/authorized by the AS.
2. `active` is boolean true.
3. Issuer/audience/expiry/profile satisfy the AS–RS contract.
4. Scope mapping is exact, granting no authority beyond verified grants.
5. For bound tokens, the current request carries a valid proof.
6. Domain authorization still enforces tenant/object checks.

### 12.1. Minimal authenticated principal

The RS may retain only the trusted issuer, audience, expiry, required subject/client ID, approved scopes/authorities, necessary binding metadata, and cache deadline/policy version. Do not copy raw introspection JSON into `SecurityContext` or Redis without a clear use case and retention policy.

### 12.2. Do not use substrings for scopes

AS `scope="orders:reader orders:read payments:approve"`: Orders grants `SCOPE_orders:read` only if other trust checks pass and the allowlist contains that exact scope. `String.contains("orders:read")` would wrongly match `orders:reader`. Add unit/property-based exact-equality tests.

### 12.3. Never drop `cnf` to save bytes

Token `cnf.jkt` or `cnf.x5t#S256` requires sender-proof verification. If the AS/decorator removes `cnf` and the RS treats the token as Bearer, that is a **binding downgrade**. A cache hit does not allow skipping proof verification on a new request.

### 12.4. Do not use regex as a JSON fast path

```java
// SAI: có thể match string literal/duplicate field/malformed JSON.
boolean active = json.contains("\"active\":true");
```

Use a JSON parser with bounds on bytes/depth/types/duplicate keys, reading the whole payload and validating required metadata before creating a principal.

## 13. HTTP connection pooling, keep-alive, and HTTP/2

At high introspection QPS, connection reuse can save far more than trimming a few hundred bytes.

### 13.1. HTTP/1.1 keep-alive

- Reuse trusted TCP/TLS connections, reducing handshakes.
- Bound the pool per AS route (active/pending/idle).
- Evict idle/stale connections per transport configuration.
- Never reuse across wrong peer trust or silently disable TLS verification.
- Measure pool wait, connect timeout, and read timeout separately.

### 13.2. HTTP/2 multiplexing

HTTP/2 can cut connection overhead and increase concurrency, yet is not always faster: head-of-line blocking on a single connection, TCP loss, AS max concurrent streams, proxy/ALPN incompatibilities, and backpressure still affect p99. Test with real clients, AS, and ingress before enabling.

### 13.3. Cache miss bursts and pool saturation

When hundreds of pods have cold caches simultaneously, pending requests climb and AS queues grow. Monitor leased/available connections, stream slots, pool wait p95/p99, AS in-flight counts, and response deadlines. Do not grow pool size unboundedly and overload the AS.

### 13.4. SSRF and redirect security

Introspection endpoints come from **trusted config**. Do not take URLs from a client `X-Issuer` header or unverified token prefix. If an HTTP client follows a 302 to another host, ensure raw tokens and caller auth are never sent to untrusted endpoints; typically enforce a strict redirect policy or reject per contract.

## 14. Deadlines, timeouts, and retry budgets

An RS must enforce an **overall deadline** for protected requests; all AS calls/retries fit inside that budget.

```text
Ví dụ giả định request deadline 400 ms:
  domain work reserved              180 ms
  final response/network reserved    50 ms
  authentication budget             170 ms
    connection pool wait             20 ms
    cold connect/TLS                 40 ms
    AS read                          100 ms
    parse/policy                      10 ms
```

This is illustrative; steps do not always run sequentially. Connection reuse/HTTP2 can skip or overlap several steps.

### 14.1. Distinct timeouts

- Pool acquire timeout: waiting for a connection/stream slot.
- Connect timeout: establishing TCP/TLS connection.
- Response/read timeout: AS returning the full body.
- Overall deadline: API does not block beyond budget.
- Parse CPU/size budget: JSON cannot consume unbounded CPU/heap.

Setting only a socket timeout while leaving queue wait unbounded can still exhaust servlet threads.

### 14.2. Bounded retries

- Verified AS `active:false`: **do not retry hoping for `active=true`**.
- AS HTTP 401 bad caller credentials: fix configuration, do not retry per user request.
- AS 429/503/timeout: retry only a few times if deadline remains, AS contract permits, and backoff/jitter is applied.
- Honor `Retry-After` within deadline limits; do not trigger a retry storm.
- An open circuit breaker must fail closed if no fresh cached evidence exists.
- Never synthesize `SCOPE_orders:read` or fall back to an active principal to save availability.

### 14.3. Overly long timeouts worsen p99

Raising read timeout from 1 second to 30 seconds can pin threads and pool slots for too long, causing cascading failures. Measure pool wait, AS CPU, backlog, and timeout distributions before adjusting.

## 15. Compression: fewer bytes, but CPU cost and risk

Gzip/Brotli can shrink JSON with many repeated fields, though introspection responses are usually small. Compression/decompression CPU, buffering, and Content-Encoding interoperability can worsen latency.

### 15.1. When is it useful?

- Responses exceed a measured threshold.
- Cross-region networks are bandwidth-constrained.
- AS/RS have spare CPU.
- HTTP clients/proxies handle Content-Encoding accurately.
- Max **encoded and decoded bytes**, depth/time/ratio limits are enforced.
- Compression side-channels have been evaluated when response length depends on secrets and attacker-controlled values.

### 15.2. When is it unhelpful?

- Inactive `{"active":false}` is only a few bytes.
- Active responses are already a few hundred bytes.
- JSON serialization/parsing, AS DB lookup, or RTT dominates.
- AS CPU is saturated.
- Compression increases allocations/GC.
- Decompression bombs are untested.

### 15.3. Measure both directions

Compare encoded bytes, decoded bytes, compression CPU, parser CPU, allocated bytes/op, AS p99, RS p99, and error rates. Never judge from compression ratio alone.

### 15.4. Compression bombs

An HTTP `Content-Length=5 KB` payload can expand to megabytes after gzip. Bound **decompressed bytes** before the parser reads the full body rather than relying solely on headers. When exceeded, reject the entire response; do not partially parse `active:true`.

## 16. Positive introspection cache: lower QPS, added stale window

Caching verified `active:true` can cut AS payload traffic most dramatically, while obeying security semantics:
- Cache only after AS-backed introspection and RS checks succeed.
- Never extend TTL on read hits.
- Never use past `exp`.
- Context includes issuer, caller, audience, token profile, and policy version.
- Bound-token proofs must be verified **per request**.
- Never convert AS 503/timeouts into an active or inactive verdict.
- Revoke SLOs bound the freshness window.

### 16.1. TTL formula

\[
TTL_{\mathrm{positive}} \le
\max\left(0,\min(
TTL_{\mathrm{risk}},TTL_{\mathrm{RS}},TTL_{\mathrm{AS}},
exp-now-\Delta)\right)
\]

If the AS provides no `TTL_AS` contract, do not invent an AS limit; compute from grounded bounds. `exp` is optional per RFC, yet if the AS–RS contract requires it, a missing `exp` → reject. `Δ` is a policy-defined clock-skew margin.

### 16.2. Revocation enforcement

AS revocation at `t1` does not mean every RS immediately denies; positive caches can be stale during TTL. Measure AS revoke commit → RS deny per pod/region against the accepted SLO. If Billing requires near-instant revocation, long TTLs may be invalid.

### 16.3. Absolute L1/L2 deadlines

If a Redis entry has `cacheUntil=10:00:05`, an L1 load at 10:00:04 gets only 1 second remaining—never reset it to 5 seconds. Test absolute deadlines even when Redis eviction lags.

### 16.4. Cache keys must not leak tokens

Do not use raw access tokens in Redis keys/logs. HMAC cache keys can namespace by issuer/RS caller/audience/profile/policy, yet **do not log HMAC digests** since they are stable tracking handles; an HMAC key does not encrypt/protect cache values. ACLs/TLS/value integrity require separate review.

### 16.5. Negative caching and token spraying

Verified `active:false` may be short-negative-cached per policy to cut repeated misses, whereas AS HTTP 429/503 is not an inactive verdict. Against 10,000 random unique tokens, negative caching does not help either; rate/in-flight limits, AS caller quotas, circuit breakers, and admission control are required.

## 17. Single-flight / request coalescing

If 100 concurrent requests carry **the same token** on a cache miss, AS calls can be coalesced per context-scoped cache key into one in-flight future.

```text
A, B, C: same verified context/token; cache miss
    -> single-flight leader A calls AS
    -> B/C await with their own bounded deadlines
    -> AS returns valid active response
    -> validate schema, trust, TTL
    -> share verified token metadata only
    -> each request checks its OWN route/tenant/proof
```

### 17.1. Single-flight boundaries

- Coalescing inside one JVM does not automatically coalesce across pods.
- Identical token strings with different audiences/callers must not share a verdict.
- One waiter timing out/canceling must not break the leader for remaining waiters.
- Exceptional futures must be evicted rather than caching an AS outage indefinitely.
- Never share `proof_verified=true` across different DPoP/mTLS requests.
- If 100 requests carry **100 different tokens**, single-flight does not reduce AS QPS.

### 17.2. Post-rollout cache stampede

Simultaneous L1 warm-up can spike AS load. Controlled rollouts/warm-up/jittered TTLs **not exceeding expiry**, rate budgets, and pool sizing help mitigate this. Never pre-populate fake active token metadata.

## 18. AS lookup and serialization often matter more than JSON bytes

The AS may:
1. Authenticate the RS caller and check caller authorization.
2. Look up token state/expiry/revocation.
3. Load grant scope/audience/binding metadata.
4. Apply caller-specific data-minimization policies.
5. Build the JSON response and return it over TLS.

When p99 is high, separate AS DB lookups/indexes/locks, directory joins, caller auth, AS replica lag, serialization, CPU/GC, and TLS/pool/queue—never jump to assuming JSON is the bottleneck.

### 18.1. N+1 entitlement hydration

If the AS must join hundreds of roles/permissions on every introspection call, shrinking response bytes will not cut query latency enough. Use broad scopes/AS token state, put domain object authorization at the appropriate source, or cache entitlements with separate freshness; never stuff thousands of object IDs into responses.

### 18.2. Lookup keys and security

Token state lookups should use a secure indexed representation, not raw tokens in query logs/DB slowlogs. The AS must never skip caller authorization just because it saw the same token cached earlier. Keep `db_lookup_p99` and `as_response_bytes` metrics separate.

### 18.3. Read replicas and revocation consistency

An AS replica returning stale `active:true` after a primary revocation can cause an RS to refresh its cache wrongly. Regional replicas improve RTT, yet require a revocation consistency policy; measure end-to-end lag and stale-fill races. “10 ms faster” is no reason to drop trust boundaries.

## 19. Multi-region and data locality

| Architecture | Performance benefit | Cost / risk |
| --- | --- | --- |
| Every RS request calls central AS | Fresh state if AS consistency is strong | RTT/AS dependency/QPS |
| Short-TTL RS positive cache | Reduces AS QPS/network bytes | Bounded revoke lag |
| Regional AS introspection replicas | Reduces geographic RTT | Replica consistency/trust/privacy |
| Shared token state pushed to multiple RSs | Can reduce network hops | Increases blast radius/ACL/authorization complexity |

`scope`/`sub`/`cnf` payloads have privacy and data residency implications. Never replicate the entire AS token database to all services just to shave a few ms. Verify authenticated caller visibility, encryption, access controls, and revocation propagation.

### 19.1. Multi-audience and scope

Orders/Billing/Reports may share an AS yet differ in audience/grants. An “active” cache hit in Orders cannot be reused as a principal in Billing. Network optimizations must preserve caller isolation, exact audience, and scope mapping.

## 20. Metrics to measure payloads and performance with evidence

| Illustrative metric | Unit | Meaning |
| --- | --- | --- |
| `oauth_introspection_request_body_bytes` | bytes histogram | Encoded form request |
| `oauth_introspection_response_decoded_bytes` | bytes histogram | UTF-8 JSON after decompression |
| `oauth_introspection_response_encoded_bytes` | bytes histogram | Encoded bytes over HTTP |
| `oauth_introspection_latency_seconds` | seconds histogram | End-to-end AS call |
| `oauth_introspection_pool_wait_seconds` | seconds histogram | Connection pool queue |
| `oauth_introspection_parse_seconds` | seconds histogram | JSON decode/schema validation |
| `oauth_introspection_parse_rejections_total` | counter | Malformed/type/too large |
| `oauth_introspection_active_total` | counter | AS verified active |
| `oauth_introspection_inactive_total` | counter | AS verified inactive |
| `oauth_introspection_transport_errors_total` | counter | 429/503/timeout/TLS |
| `oauth_introspection_cache_hits_total` | counter | Fresh verified cache hits |
| `oauth_introspection_cache_misses_total` | counter | Misses |
| `oauth_introspection_inflight` | gauge | Concurrent AS calls |
| `oauth_introspection_singleflight_waiters` | gauge | Coalesced waiters |
| `oauth_as_caller_auth_failures_total` | counter | Caller credentials/config issue |
| `oauth_revoke_enforcement_lag_seconds` | seconds histogram | AS revoke → RS deny |
| `oauth_introspection_bound_rejections_total` | counter | Response size/decompression |
| `jvm_gc_pause_seconds` | seconds | Heap/GC behavior |

Labels should only be low-cardinality AS alias/RS/cache tier/outcome/reason enums/route groups. **Never log/label raw tokens, HMAC token digests, `sub`, `jti`, DPoP proofs, or exact URL queries.** Histograms and byte sizes must be defined cleanly across encoded/decoded/network measurements without mixing sources.

### 20.1. AS error taxonomy

`active:false` differs from AS HTTP 401 caller auth failed, HTTP 429 rate-limited, 503 unavailable, and invalid JSON. These categories have completely different response lengths and latencies; lumping all errors into “inactive” corrupts both security and performance analysis.

### 20.2. SLO baselines

Set SLOs for `p99 AS-call latency`, `p99 authn latency`, `response decoded bytes p99`, `parse rejections`, `revoke enforcement lag`, and `AS QPS`. Thresholds must come from production-like data and risk appetite, not RFC defaults.

## 21. Java: reading introspection JSON with a response-size budget

The example below handles only **a response body already received by the HTTP client**. It aims to illustrate three check layers: **decoded byte limit**, **JSON parser constraints**, and **`active` boolean**. It **does not replace AS caller authentication, HTTPS, audience/scope/expiry, or sender-proof validation**.

**Precondition:** the HTTP client/proxy has already bounded the encoded body, handled Content-Encoding safely, and passed a decompressed `InputStream` if the response was compressed. The decoded byte limit here complements—and does not replace—the encoded limit.

```java
import java.io.IOException;
import java.io.InputStream;

import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class BoundedIntrospectionJson {

    // Ví dụ: do AS-RS contract quy định, không phải RFC defaults.
    public static final int MAX_DECODED_BYTES = 16 * 1024;

    private final ObjectMapper mapper;

    public BoundedIntrospectionJson() {
        StreamReadConstraints limits =
            StreamReadConstraints.builder()
                .maxNestingDepth(16)
                .maxStringLength(8192)
                .maxNumberLength(64)
                .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(limits)
            .build();

        this.mapper = new ObjectMapper(factory);

        // Cùng field bảo mật xuất hiện hai lần không được
        // âm thầm chọn first-wins hoặc last-wins.
        mapper.enable(JsonParser.Feature.STRICT_DUPLICATE_DETECTION);
        mapper.enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    }

    public JsonNode parse(InputStream decoded)
            throws IOException {

        // Không readAllBytes unbounded.
        byte[] bytes =
            decoded.readNBytes(MAX_DECODED_BYTES + 1);

        if (bytes.length > MAX_DECODED_BYTES) {
            throw new InvalidIntrospectionPayloadException(
                "response_too_large");
        }

        JsonNode root = mapper.readTree(bytes);

        if (root == null || !root.isObject()) {
            throw new InvalidIntrospectionPayloadException(
                "expected_json_object");
        }

        JsonNode active = root.get("active");

        if (active == null || !active.isBoolean()) {
            throw new InvalidIntrospectionPayloadException(
                "active_not_boolean");
        }

        if (!active.booleanValue()) {
            // AS đã xác minh inactive: caller không được tạo principal.
            return root;
        }

        // Ví dụ contract Orders: scope nếu có phải là String.
        if (root.has("scope") &&
                !root.get("scope").isTextual()) {
            throw new InvalidIntrospectionPayloadException(
                "scope_type_invalid");
        }

        // Orders yêu cầu exp là integer NumericDate seconds.
        JsonNode exp = root.get("exp");
        if (exp == null ||
                !exp.isIntegralNumber() ||
                !exp.canConvertToLong()) {
            throw new InvalidIntrospectionPayloadException(
                "exp_type_invalid");
        }

        // Các policy checks issuer/aud/exp/trust nằm ở bước kế tiếp.
        return root;
    }

    public static final class InvalidIntrospectionPayloadException
            extends RuntimeException {
        public InvalidIntrospectionPayloadException(String safeCode) {
            super(safeCode);
        }
    }
}
```

### 21.1. Limitations and conditions to understand

- `readNBytes(limit+1)` materializes at most roughly budget + 1 bytes; it can wait on network reads until EOF. **Timeouts/bounded reads must be configured separately on the HTTP client.**
- Jackson `StreamReadConstraints` exists in specific versions; when using another version, verify the class/builder/behavior and run regression tests.
- `STRICT_DUPLICATE_DETECTION` helps avoid ambiguity from duplicate object keys in the parser in use.
- The parser does not verify signatures or AS activeness from network trust; it only **interprets the body** received from the AS.
- `scope` is optional per RFC 7662, whereas `exp` is required **in the example Orders contract**.
- The code does not yet bound all counts (properties/arrays). Add application-specific bounds post-parse or use reviewed streaming validation.
- If the HTTP client decompresses automatically, do not decompress twice. If a caller passes raw gzip bytes directly, use a separate bounded decoding path.
- `InputStream` lifecycle belongs to the HTTP client; callers must close/release the body and connection even when parsing fails.
- Do not log `bytes`, `root`, or raw tokens to measure performance.

### 21.2. `{"active":true}` alone is not enough for Orders

The parser above only confirms the `active` field and a few types. The main pipeline must still check:
- `iss` from a trusted issuer;
- `aud` containing `orders-api`;
- `exp` after now;
- `scope` containing the required permission;
- token profile/client identity per contract;
- `cnf`/current request proof if sender-constrained.

**Do not treat a `parse()` method returning JSON as “token authenticated” before these checks complete.**

### 21.3. A parser error is not an inactive token verdict

AS HTTP 200 with malformed JSON, duplicate keys, or an oversized body is a **protocol/dependency error**, not an AS-verified `active:false`. The system must **not create a principal**. Telemetry should record `payload_rejected`/`protocol_error` rather than silently logging “revoked token”.

## 22. Java: measuring payloads without logging raw tokens or metadata

Internal example recording counters/histograms across low-cardinality dimensions.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.Timer;

public final class IntrospectionPayloadMetrics {

    private final DistributionSummary decodedBytes;
    private final DistributionSummary encodedBytes;
    private final Timer parseTime;

    public IntrospectionPayloadMetrics(MeterRegistry registry) {
        this.decodedBytes =
            DistributionSummary.builder(
                "oauth.introspection.response.decoded.bytes")
                .baseUnit("bytes")
                .tag("resource_server", "orders")
                .register(registry);

        this.encodedBytes =
            DistributionSummary.builder(
                "oauth.introspection.response.encoded.bytes")
                .baseUnit("bytes")
                .tag("resource_server", "orders")
                .register(registry);

        this.parseTime =
            Timer.builder("oauth.introspection.parse")
                .tag("resource_server", "orders")
                .register(registry);
    }

    public void decodedSize(int bytes) {
        if (bytes >= 0) decodedBytes.record(bytes);
    }

    public void encodedSize(int bytes) {
        if (bytes >= 0) encodedBytes.record(bytes);
    }

    public <T> T timedParse(java.util.concurrent.Callable<T> action)
            throws Exception {
        // Timer records duration; no body/token in a tag or log.
        return parseTime.recordCallable(action);
    }
}
```

**Note:** `recordCallable` API/class support must be checked against the actual Micrometer version; instrumented wrappers calling the parser can throw exceptions and must close HTTP responses properly. Exported Prometheus metric names may be normalized differently from raw Micrometer meter names; build dashboards against actual backend names. Do not treat decoded `byte[].length` as network bytes.

### 22.1. Sampling without capturing token IDs

If measuring 100% of parse durations adds too much overhead at very high load, reduce sampling or use a suitable histogram; **never** use a token hash as a logged sample key. Sampling decisions must be independent of auth outcomes, and security rejections must still be counted accurately.

### 22.2. Alerting on payload explosion

An incident can push `response_decoded_bytes_p99` from 800 B to 20 KB because the AS started adding `groups`. Set safe alerts per AS alias/RS/policy version and parser budget; never raise the max payload in production without reviewing the claim schema and privacy.

### 22.3. Do not record raw JSON in traces to measure bytes

Byte counts are enough for performance analysis; trace spans can record:
`oauth.introspection.body_bytes.decoded=840`, `duration_ms=24`, `status=200`, `outcome=active_verified`. Never put the body or Authorization header into OTel attributes.

## 23. JUnit 5: verifying size, types, and duplicate fields

The following tests target the **parser component** from Section 21, without making AS HTTP calls.

```java
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class BoundedIntrospectionJsonTest {

    private final BoundedIntrospectionJson parser =
        new BoundedIntrospectionJson();

    private ByteArrayInputStream input(String json) {
        return new ByteArrayInputStream(
            json.getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void inactiveTrueBooleanSemantics() throws Exception {
        var inactive = parser.parse(
            input("{\"active\":false}"));
        assertFalse(inactive.get("active").asBoolean());
    }

    @Test
    void activeWithExpParses() throws Exception {
        var active = parser.parse(input("""
            {
              "active": true,
              "scope": "orders:read",
              "exp": 1893456900
            }
            """));
        assertTrue(active.get("active").asBoolean());
    }

    @Test
    void activeAsStringRejects() {
        assertThrows(
            BoundedIntrospectionJson
                .InvalidIntrospectionPayloadException.class,
            () -> parser.parse(
                input("{\"active\":\"true\"}")));
    }

    @Test
    void duplicateActiveKeyRejects() {
        assertThrows(Exception.class, () ->
            parser.parse(input(
                "{\"active\":false,\"active\":true}")));
    }

    @Test
    void tooLargeDecodedPayloadRejects() {
        String extra = "A".repeat(
            BoundedIntrospectionJson.MAX_DECODED_BYTES);

        String json = "{\"active\":false,\"x\":\""
            + extra + "\"}";

        assertThrows(
            BoundedIntrospectionJson
                .InvalidIntrospectionPayloadException.class,
            () -> parser.parse(input(json)));
    }

    @Test
    void expAsStringRejectsUnderOrdersContract() {
        assertThrows(
            BoundedIntrospectionJson
                .InvalidIntrospectionPayloadException.class,
            () -> parser.parse(input("""
                {"active":true,"exp":"1893456900"}
                """)));
    }

    @Test
    void malformedJsonRejects() {
        assertThrows(Exception.class, () ->
            parser.parse(input("{\"active\": true")));
    }
}
```

### 23.1. Difference between parser errors and policy errors

A passing test for `active:true` with a future `exp` only proves the parser accepts a well-typed body; it **does not prove** the RS accepts the active token. Add pipeline tests for issuer/audience/scope/exp relative to the clock.

### 23.2. Testing the exact 16 KiB limit

Boundary tests:
- decoded bytes = max budget → may accept if the whole body/schema is valid;
- decoded bytes = max + 1 → reject;
- declared Content-Length small while actual bytes large → reject;
- chunked response > max → reject;
- compressed raw bytes small while decoded bytes > max → reject.

Build fixtures with syntactically valid JSON under budget so “limit” tests do not accidentally fail due to malformed payloads.

### 23.3. Testing deep nesting

Depth limits must catch very deep JSON; do not treat `StackOverflowError` as an expected denial. Generate nested array/object levels in bounded test code and verify the parser throws a controlled exception, creates no principal, and leaks no body into logs.

## 24. HTTP contract tests: distinguishing payload, protocol, and authentication

A WireMock-style AS test can return various response forms for **the same synthetic token** to verify RS behavior. Never use a production bearer token in tests. Cases to check:

| AS test response | Expectation |
| --- | --- |
| HTTP 200, `{"active":false}` | No principal, small response |
| HTTP 200, valid active small JSON | Principal when policy passes |
| HTTP 200, valid active large JSON under budget | Parseable, while measuring latency/allocations |
| HTTP 200, body over budget | Reject protocol/size |
| HTTP 200, malformed JSON | Reject, no principal |
| HTTP 200, duplicate `active` | Reject ambiguity |
| HTTP 200, `active:"true"` | Reject type |
| HTTP 200, `active=true` wrong audience | RS rejects |
| HTTP 200, `active=true` expired | RS rejects |
| HTTP 200, `active=true` `cnf`, missing proof | Reject bound request |
| HTTP 200, Content-Encoding mismatch | Protocol error |
| HTTP 200, gzip bomb | Decoded size bound |
| HTTP 204 No Content | Reject as no active verdict |
| HTTP 401 wrong RS caller auth | Dependency/caller error, no principal |
| HTTP 429 with Retry-After | Rate limited, bounded retry |
| HTTP 503/timeout | Fail closed if no fresh evidence |
| HTTP redirect to untrusted host | No token/caller-secret exfiltration |
| TLS trust/hostname mismatch | No verification bypass |

### 24.1. Verify the HTTP request

Test:
- POST to the right path;
- form-urlencoded Content-Type;
- token body encoded properly (`+`/`&`/`%` characters);
- caller auth per AS contract;
- token not sent in query string;
- no auto-follow redirect to an unknown host with credentials;
- HTTP body/headers not logged.

### 24.2. Do not mock `OpaqueTokenIntrospector` if you want to test HTTP bytes

`with(opaqueToken())` in Spring Security Test creates a synthetic `Authentication` to test route authorization. It may **not call the HTTP AS**, and therefore does not measure payloads, client auth, or the real JSON parser. Use a real Bearer header + AS HTTP stub to test latency/response budgets in integration tests.

### 24.3. Test AS schema extensions

The AS may add `jti`, `cnf`, token binding metadata, or custom grants. Test:
- unknown fields are not automatically mapped to authorities;
- fields needed for sender binding are not dropped;
- payload stays bounded;
- call contract privacy is appropriate;
- version compatibility does not fail open.

## 25. Microbenchmarks: separating CPU parsing from HTTP latency

An HTTP integration test should not be used as an accurate JSON parser benchmark; network variability masks CPU. Split into three layers:

| Layer | Measures | Watch out for |
| --- | --- | --- |
| JMH / parser microbenchmark | ns/op, bytes/op, alloc/op | Warmup, JVM, input distributions |
| Local HTTP/AS contract load | p50/p95/p99, pool queue, AS QPS | TLS, connection reuse, CPU |
| Production-like E2E | RS latency, error rates, revoke lag | Cache, regions, autoscaling, network |

### 25.1. Illustrative JMH with synthetic fixtures

```java
// Cần dependencies jmh-core và jmh-generator-annprocess
// tương thích Java/JMH version, cùng class parser ở mục 21.
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Fork(2)
@State(Scope.Thread)
public class IntrospectionParseBench {
    private final BoundedIntrospectionJson parser =
        new BoundedIntrospectionJson();

    private byte[] smallActive;
    private byte[] mediumActive;

    @Setup(Level.Trial)
    public void setup() {
        smallActive = """
            {"active":true,"scope":"orders:read","exp":1893456900}
            """.getBytes(StandardCharsets.UTF_8);

        mediumActive = (
            "{\"active\":true,\"scope\":\"orders:read\","
          + "\"exp\":1893456900,\"synthetic_metadata\":\""
          + "A".repeat(1500) + "\"}"
        ).getBytes(StandardCharsets.UTF_8);
    }

    @Benchmark
    public Object smallPayload() throws Exception {
        return parser.parse(new ByteArrayInputStream(smallActive));
    }

    @Benchmark
    public Object mediumPayload() throws Exception {
        return parser.parse(new ByteArrayInputStream(mediumActive));
    }
}
```

The fixtures use synthetic data with no real tokens; `synthetic_metadata` merely creates a longer response to compare parsing cost. The benchmark snippet must be placed in a project with JMH annotation processor/dependencies and the parser class from Section 21. When executed, JMH manages warmup/forks/measurement itself; never wrap a single invocation in `System.nanoTime()` and draw conclusions.

### 25.2. Apples-to-apples comparisons

Change one factor at a time:
- payload 500 B → 2 KB → 8 KB;
- streaming vs. buffered decoder (with identical validation);
- gzip on/off;
- pooled HTTP/1.1 vs. HTTP/2;
- active/inactive ratios;
- cache hits/misses;
- AS endpoint regions;
- JSON library/GC configuration.

Every variant must keep **the same security assertions** (issuer/aud/exp/scope/cnf). Never benchmark a “fast mapper” that skips checks against a safe parser and call it a valid optimization.

### 25.3. Benchmark results must be reported clearly

```text
JVM / GC / CPU:
AS implementation/version:
TLS HTTP version:
RS/AS regions:
Payload body decoded p50/p99:
Active vs inactive ratio:
Cache hit ratio:
Concurrency:
p50/p95/p99 latency:
Allocated bytes/op:
Parser reject rate:
AS CPU/QPS:
Revocation enforcement lag:
```

Without stating these conditions, a claim like “20% faster” is hard to reproduce and may fail on production workloads.

## 26. Load testing: throughput, tail latency, and failure under stress

### 26.1. Scenario matrix by payload distribution

| Workload | Active ratio | Payload | Goal |
| --- | --- | --- | --- |
| Baseline read | 90% active | Small | Steady p99 |
| Mixed user/workload | 75% active | Small/medium | Profile correctness |
| Large claims | 95% active | p99 near max | Parser/allocations |
| Invalid token spray | 1% active | Small inactive | AS QPS/rate control |
| Burst traffic | 80% active | Mixed | Pool queue/stampede |
| Cold cache after rollout | 90% active | Mixed | AS capacity |
| Slow AS responses | 90% active | Mixed | Deadlines/retries |
| AS 429 | N/A | Error | No retry storm |
| AS 503 | N/A | Error | Fail-closed |
| AS malformed/oversized | N/A | Large/bad | Bounded resource use |
| Multi-region AS latency | 80% active | Medium | RTT/caching |
| Revocation storm | Varies | Small | Invalidation/lag |

### 26.2. Measure fail-closed behavior under load

An RS achieving 40k RPS when the AS is down by returning a fake principal is a security failure, not a performance win. Load tests must assert **zero protected business actions** for unverified tokens, not merely HTTP throughput.

### 26.3. Do not load-test production AS with arbitrary random tokens

Large-scale token spraying can cause a DoS or impact users. Run tests in a dedicated test/staging AS with provisioned budget, rate limits, and operational approval. Use synthetic token fixtures, log redaction, and cleanup.

### 26.4. The p99 mixing trap

An environment with 99% fast cache hits and 1% slow misses has an overall p99 near the miss threshold; shifting the hit ratio by a couple of points swings p99 sharply even though the AS did not change. Dashboards must separate hits from misses to avoid blaming the parser by mistake.

## 27. Optimizing without weakening OAuth security

| Idea | Benefit | Security condition |
| --- | --- | --- |
| Per-caller AS response projection | Fewer bytes/PII | Do not drop required claims or `cnf` |
| Compact JSON encoding | Fewer bytes | Accurate parsing/validation |
| Connection pooling | Fewer TLS handshakes | Preserve TLS/peer verification |
| HTTP/2 | Multiplexing | Bounds, stream deadlines |
| Compression | Fewer encoded bytes | Decoded size/CPU/side-channel review |
| Positive caching | Lower AS QPS | Bounded TTL/revoke SLO |
| Single-flight | Fewer duplicate concurrent AS calls | Per-token/per-context isolation |
| Local AS replica | Lower RTT | Revocation consistency |
| Streaming parser | Lower peak memory | Full validation, no truncation |
| Minimal principal | Lower heap/PII | Accurate authorities/proof metadata |
| Remove unused roles/groups | Smaller payloads/fewer DB lookups | Domain policy still enforced |
| Tune pool/timeouts | Less queueing | No fail-open, bounded retries |
| AS DB index/projection | Lower lookup cost | Lookup/authorization semantics unchanged |

### 27.1. Forbidden “optimizations”

- Skipping introspection and accepting a token just because the string has a valid format.
- Skipping the `active` boolean check.
- Dropping issuer/audience/expiry/scope checks to save parse CPU.
- Treating HTTP 200 as an active token verdict.
- Dropping sender proofs for `cnf` tokens.
- Caching active infinitely or renewing TTL on every hit.
- Using stale active during an outage past the freshness policy.
- Sending tokens to an AS URL taken from a client header.
- Logging raw tokens to find “hot keys”.
- Parsing partial JSON or only checking substring `active:true`.
- Returning `ROLE_USER` by default on an AS timeout.

### 27.2. Definition of success

An optimization is valid when the same security test suite PASSES, p95/p99/CPU/memory/network/QPS improve meaningfully, and revocation/fail-closed SLOs remain satisfied. If bandwidth drops 20% while accepted revoked tokens increase, that is a **regression**.

## 28. Matrix of 80 test cases for introspection payload size

The table below lists **test requirements**, not a claim that 80 tests have already been run. Each ID must be assigned a layer (parser unit, AS HTTP contract, Spring integration, load, chaos), fixture, limit/policy, expected decision, owner, and CI evidence.

| # | Case to test | Expected outcome |
| ---: | --- | --- |
| 1 | RFC 7662 POST form contains `token` | AS receives exact synthetic token |
| 2 | Form includes `token_type_hint` | AS uses hint per contract, does not trust hint for authorization |
| 3 | Optional `token_type_hint` omitted | AS handles per contract |
| 4 | Token contains `+` | Form encodes/decodes accurately |
| 5 | Token contains `&`, `=`, `%` | Does not split token into new fields |
| 6 | Token length at exact maximum | Parser accepts if format valid |
| 7 | Token length exceeds maximum by one byte | Reject before calling AS |
| 8 | Empty Bearer token | Reject, no outbound call |
| 9 | Extremely long Authorization header | Bounded/rejected at ingress/RS |
| 10 | Client puts `token` in query string | Policy rejects / does not log raw query |
| 11 | AS HTTP 200 `active:true` | Verified candidate |
| 12 | AS HTTP 200 `active:false` | Do not create principal |
| 13 | AS HTTP 200 missing `active` | Reject malformed contract |
| 14 | AS `active:"true"` String | Reject |
| 15 | AS `active:1` Number | Reject |
| 16 | JSON with two `active` keys | Reject duplicate ambiguity |
| 17 | JSON with trailing tokens | Reject |
| 18 | Top-level JSON is an array | Reject |
| 19 | Malformed/unterminated JSON | Reject |
| 20 | Empty JSON body / HTTP 204 | No active verdict, reject |
| 21 | Standard active `scope` String | Exact `SCOPE_*` mapping |
| 22 | Missing `scope` | No default scope granted |
| 23 | `scope` Array on the wire differs from contract | Reject/normalize only if contract allows |
| 24 | Very long `scope` | Bound scope count/length |
| 25 | `scope` contains near-match `orders:reader` | Do not grant read |
| 26 | Active but wrong issuer | Reject before authorization |
| 27 | Active but wrong audience | Reject |
| 28 | Active but `exp==now` | Reject |
| 29 | Active but `exp` in the past | Reject |
| 30 | `exp` seconds interpreted as milliseconds | Test detects unit error |
| 31 | Missing `exp` field when Orders contract requires it | Reject |
| 32 | `exp` overflow / wrong type | Reject |
| 33 | Token has `cnf` but proof missing | Reject bound profile |
| 34 | DPoP `ath` mismatch | Reject per request |
| 35 | mTLS client cert mismatch | Reject per request |
| 36 | AS returns privacy metadata outside allowlist | Do not copy into principal/logs |
| 37 | AS caller Orders asks about Billing token | AS/RS caller policy prevents leak |
| 38 | Large response just below byte limit | Parse/authorize per policy, measure |
| 39 | Decoded response at exact max bytes | Passes size check if schema valid |
| 40 | Decoded response at max+1 bytes | Reject |
| 41 | Missing Content-Length / chunked oversized | Reject when stream exceeds budget |
| 42 | Declared Content-Length smaller than actual | Do not trust header alone |
| 43 | Small gzip-encoded body, decoded exceeds limit | Reject decompression bomb |
| 44 | JSON nesting exceeds max depth | Controlled reject |
| 45 | JSON string exceeds max length | Controlled reject |
| 46 | JSON array with thousands of entries | Bound count/size |
| 47 | JSON with multibyte UTF-8 | Measure bytes accurately, not Java length |
| 48 | AS response non-JSON Content-Type | Reject per contract |
| 49 | AS HTTP redirect to unknown host | Do not exfiltrate token/secret |
| 50 | TLS hostname mismatch | Reject, do not disable verification |
| 51 | AS HTTP 401 wrong caller secret | Fail closed, separate telemetry |
| 52 | AS HTTP 403 caller lacks permission | Fail closed / no leak |
| 53 | AS HTTP 429 | Bounded retry, no storm |
| 54 | AS HTTP 503 | Fail closed on cache miss |
| 55 | AS timeout | Bound total deadline |
| 56 | Connection pool exhausted | Bounded queue wait / deny safely |
| 57 | HTTP/1.1 keep-alive on/off | Measure handshakes/p99 in controlled test |
| 58 | HTTP/2 multiplexing | Measure streams, latency, and correctness |
| 59 | Gzip on/off | Compare decoded/encoded bytes, CPU, p99 |
| 60 | JSON streaming/buffered | Equivalent security checks |
| 61 | Small/medium/large payloads | JMH parse ns/op + allocations |
| 62 | Slow AS DB lookup | Separate lookup from parse latency |
| 63 | Slow AS response serialization | Measure AS CPU/serializer time |
| 64 | 90% positive cache hits | AS QPS ~10% of protected QPS |
| 65 | First-time cache miss | Exactly 1 AS introspection call |
| 66 | Cached positive within TTL | Use fresh metadata only |
| 67 | Cache past `exp` | Reject |
| 68 | L2→L1 near expiry | Do not reset absolute deadline |
| 69 | Token revoked while cache still fresh | Measure revoke lag against policy |
| 70 | Cache expired, AS 503 | Fail closed, no stale extension |
| 71 | AS HTTP error does not synthesize negative inactive | Proper error taxonomy |
| 72 | Same-token concurrency burst | Bounded single-flight per context |
| 73 | Unique random token spraying | Rate/in-flight limits protect AS |
| 74 | Orders vs. Billing context | Do not share cached principal/call |
| 75 | Same token string, different issuer | Separate cache namespaces |
| 76 | AS replica stale active after revocation | Measure/guard consistency |
| 77 | Async waiter cancels single-flight | Does not corrupt other waiters |
| 78 | Retry exhaustion | No fake principal / no retry storm |
| 79 | Metrics cardinality and logs | No raw token/HMAC/sub/jti labels |
| 80 | Rollout shrinks payload but drops `aud`/`cnf` | Regression test blocks release |

### 28.1. Classifying mandatory cases

**P0:** 1–20 for protocol/active, 25–35 for scope/trust/proof, 38–50 for bounds/schema/TLS, 51–55 for fail-closed, 67–70 for expiry/AS outage, and 80 for breaking security fields.

**P1:** Performance p95/p99, AS caller-scoped projection, cache TTL/invalidation, concurrency/bursts, HTTP transport, and AS replica lag per architecture.

**P2:** Deep profiler/JMH/hyper-scale, multi-region chaos, and exhaustive fuzzing, depending on risk policy. For payment systems, P1/P2 cases related to mTLS/revocation may need to be P0.

### 28.2. What does a test prove?

A passing `BoundedIntrospectionJson` unit test proves **parser policy**, not that the AS endpoint protects caller credentials. A passing MockMvc `with(opaqueToken())` test proves synthetic authorization, not network introspection. A k6/Gatling/Locust benchmark reaching 50k RPS does not prove fail-closed behavior without negative security assertions.

### 28.3. Do not turn a test table into “80 tests passed”

Each row's status must be `NOT_IMPLEMENTED`, `PASS`, `FAIL`, or `NOT_APPLICABLE` (with justification); move to PASS only when execution evidence exists. This Markdown lesson does not execute load/CI and does not replace real test reports.

## 29. Gherkin: small payloads, strict validation, fail closed

```gherkin
Feature: Performance và giới hạn payload OAuth introspection

  Scenario: Token active với response nhỏ vẫn đủ quyền
    Given AS test đã phát hành opaque token T cho orders-api
    And AS trả active true, issuer, audience, exp và scope orders:read
    When Orders gọi introspection với T
    Then RS tạo đúng SCOPE_orders:read
    And HTTP response size được đo không chứa token trong metrics
    And request được kiểm object authorization theo policy

  Scenario: Inactive response tối thiểu
    Given AS trả HTTP 200 với JSON {"active":false}
    When RS introspect T
    Then RS không tạo authenticated principal
    And payload được đo theo decoded bytes
    And protected handler không chạy

  Scenario: Token gần giống scope không được nâng quyền
    Given AS trả active true với scope orders:reader
    And issuer, audience, exp hợp lệ
    When Orders xử lý token
    Then không có SCOPE_orders:read
    And phép kiểm GET yêu cầu read bị từ chối

  Scenario: Response quá large decoded budget
    Given AS trả JSON lớn hơn max decoded bytes
    When RS nhận response theo streaming HTTP
    Then RS dừng đọc và reject toàn response
    And RS không parse partial active true để tạo principal
    And metrics ghi response_too_large không chứa raw JSON

  Scenario: Gzip bomb nhỏ trên dây
    Given AS trả compressed body nhỏ nhưng decoded JSON vượt budget
    When RS decompress
    Then giới hạn decoded bytes làm request fail closed
    And RS không exhaust heap

  Scenario: Response trùng active keys
    Given AS trả {"active":false,"active":true}
    When JSON parser strict duplicate detection xử lý
    Then response bị reject với safe error
    And không tạo principal

  Scenario: HTTP form encoding có ký tự đặc biệt
    Given synthetic token chứa ký tự + và & và =
    When RS gọi POST introspection
    Then AS nhận đúng một token field theo form encoding
    And token không xuất hiện trong query hoặc logs

  Scenario: Giảm response projection theo caller
    Given authenticated Orders caller chỉ được xem Orders metadata
    When AS trả active true cho token Orders
    Then response có các fields AS-RS contract cần
    And response không chứa dữ liệu human profile không cần thiết
    And Orders kiểm issuer audience exp scope đầy đủ

  Scenario: Không được bỏ cnf để giảm bytes
    Given AS đã phát token mTLS-bound với cnf x5t S256
    And client current request trình certificate sai
    When Billing xử lý introspection response đã tối ưu
    Then metadata ràng buộc vẫn được giữ
    And request bị từ chối trước protected business action

  Scenario: Connection pool queue timeout
    Given AS client pool đã đầy
    And protected request deadline chỉ còn một khoảng ngắn
    When RS muốn introspect token T
    Then pool wait bị giới hạn
    And RS không cấp principal giả
    And telemetry ghi pool_wait_timeout

  Scenario: Cache active không vượt expiry
    Given AS đã xác minh T active và exp tại thời điểm E
    And RS cache positive evidence theo absolute deadline
    When request đến sau E
    Then RS từ chối token dù Redis chưa evict entry
    And không refresh TTL do cache hit

  Scenario: Revoked token và cache freshness
    Given AS đã commit revoke T tại t1
    And RS có positive cache theo policy
    When RS revalidate sau cache deadline
    Then AS trả active false
    And RS từ chối trong revocation SLO

  Scenario: AS outage và cache miss
    Given AS HTTP 503
    And RS không có fresh cached evidence
    When client dùng opaque token T
    Then RS fail closed
    And HTTP logs/metrics ghi as_unavailable không ghi token T

  Scenario: Single-flight cùng token
    Given nhiều requests đồng thời dùng cùng synthetic token T
    And cache miss và AS healthy
    When RS cần xác minh T
    Then số AS calls được giảm theo single-flight implementation
    And mỗi request vẫn có sender-proof và domain authz riêng

  Scenario: Token spraying khác nhau không đánh lừa cache
    Given kẻ tấn công gửi rất nhiều random opaque tokens
    When RS áp quota và bounded AS in-flight requests
    Then AS QPS không vượt guardrails được cấu hình
    And RS không reuse active verdict của token khác

  Scenario: AS replica stale sau revoke
    Given AS primary đã revoke T
    And regional replica còn active stale
    When RS hỏi replica
    Then test đo re-acceptance/revocation lag so với SLO
    And cache policy không được âm thầm tăng stale allowance

  Scenario: Tối ưu bytes không bỏ issuer audience hoặc scope
    Given phiên bản AS response v2 giảm các fields không cần
    When contract tests chạy với Orders Billing Reports
    Then mỗi RS vẫn kiểm đầy đủ required trust metadata
    And số bytes giảm được đo riêng với security assertions
```

**Gherkin scenarios are specifications.** They require step definitions, an AS stub/test instance, clock/ticker control, HTTP instrumentation, synthetic tokens, payload generators, and assertions to become executable tests.

## 30. Case study: one AS serving Orders, Billing, and Reports

**Architectural assumptions:**
- One AS in a central region, RFC 7662 endpoint.
- Orders has audience `orders-api`, read/write scopes.
- Billing has audience `billing-api`, payment scopes, and certificate-bound tokens for approvals.
- Reports has audience `reports-api`, `client_credentials` workload, and optionally DPoP.
- Combined RS traffic is **20,000 protected requests/s** in the example.
- Before optimization, active responses average **1,200 decoded bytes**; request body is 150 B.
- Assumed cache hit ratio is 90% with a risk-policy-approved TTL.

### 30.1. A — Baseline bytes

`Q_AS = 2,000/s`; average two-way payload `2,000 × (150+1,200)=2.7 MB/s`, roughly 233 GB/day body. Network monitoring will report higher due to HTTP/TLS/retries; these figures are not an actual measurement.

### 30.2. B — AS projection shrinks payload

The AS drops `username`/human groups and unnecessary custom claims, keeping `active,iss,aud,exp,scope` plus identity/binding fields per profile. Average response shrinks to 500 B, body payload ~1.3 MB/s (2,000 × 650 B). Savings ~1.4 MB/s; verify parser correctness and per-RS contracts before rollout.

### 30.3. C — Orders HTTP/2 and connection pooling

Instead of opening a new TLS connection per request, Orders uses persistent connections with bounded concurrency. Test p99 connect/pool wait, AS limits, and TLS peer verification; if AS lookup takes 30 ms, payload projection does not remove lookup cost.

### 30.4. D — Billing `cnf` must not be dropped

Billing responses are larger than Orders due to sender-binding metadata; those are **security-essential bytes**. If the client cert mismatches, reject even though active. Optimizing Billing means avoiding redundant human profile fields, **not dropping `cnf.x5t#S256`** just to match Orders' size.

### 30.5. E — Reports workload needs no human profile

Reports uses `client_id=reports-worker` and `reports:export`; it needs no user email/username. The AS returns minimal workload-profile metadata per contract; Reports does not assume client ID is a human `sub`.

### 30.6. F — Random token spray

An attacker sends 100,000 unique invalid strings/s. AS responses are minimal `active:false`, so average bytes drop while AS QPS overloads. RS rate/admission limits, AS caller quotas, and overload protection are needed; small payloads do not solve amplification.

### 30.7. G — Cache TTL and revocation

If positive cache TTL is 5 seconds and a token is revoked after 1 second, the RS can accept up to the policy deadline; check the SLO. If payment policy only allows 1-second revocation lag, a 5-second cache is unsuitable unless an invalidation/consistency mechanism meets it.

### 30.8. H — AS 503

AS unavailable, cache expired: fail closed. Log `as_unavailable`; never return a fake principal just to inflate requests/s in a benchmark. Monitor p99 and fail-closed rates without treating tokens as verified inactive.

### 30.9. Choosing optimizations based on the bottleneck

| Finding | Priority choice |
| --- | --- |
| Very large AS response JSON with many profile claims | Caller-scoped projection |
| High parser allocation/GC | Minimal principal, parser/limits benchmark |
| High cross-region RTT | Regional AS option/caching within revoke SLA |
| High pool wait | Pool/concurrency/backpressure |
| High AS DB lookup p99 | AS index/store query, consistency |
| Many concurrent same-key requests | Single-flight |
| Many unique random token misses | Rate/AS caller quotas |
| High AS CPU due to compression | Disable/tune compression |
| Revoked tokens accepted too long | Lower TTL/push invalidation/stronger state |
| AS 503 causes RS 200 for every token | Fix fail-open before perf tuning |

## 31. Anti-patterns in introspection payload optimization

| Anti-pattern | Consequence | Alternative |
| --- | --- | --- |
| Optimizing only `response.length()` | Ignores RTT/lookup/GC | Measure breakdown |
| Measuring Java String chars as UTF-8 bytes | Wrong size | Count encoded bytes |
| Using `Content-Length` as the sole hard limit | Chunked/compression bypass | Bounded stream of decoded bytes |
| Reading unbounded body before checking max | Heap DoS | Bound before parsing |
| Parsing partial JSON `active:true` | Wrong verdict/metadata bypass | Validate full body |
| Using regex `contains("active":true)` | Ambiguous/malformed JSON | Strict JSON parser |
| Accepting `active:"true"` | Wrong RFC type | Require boolean |
| Dropping `aud` to shrink payload | Cross-resource substitution | Required contract |
| Dropping `exp` to shrink payload | Accept expired/cache forever | Expiry policy |
| Dropping `cnf` to shrink payload | Sender-binding downgrade | Preserve proof metadata |
| Copying all claims into principal/Redis | Heap/privacy/correlation | Minimal projection |
| Putting 10,000 object IDs into scopes | Payload explosion | Domain authorization |
| AS returning full user profile to every caller | Data oversharing | Caller-scoped response |
| Caching positive indefinitely | Revocation ineffective | TTL/revoke SLO |
| Cache resetting TTL on every hit | Endless stale authority | Absolute deadline |
| Turning AS 503 into `active:true` | Fail-open | Fail closed |
| Turning AS 503 into `active:false` | Wrong taxonomy | Separate unavailable state |
| Unbounded retries | Retry storm | Bounded budget/jitter |
| Growing pool unboundedly | AS overload | Backpressure/bounds |
| Assuming HTTP/2 is always faster | Wrong workload assumptions | Benchmark |
| Assuming gzip is always better | CPU/latency/compression bombs | Measure decoded/encoded |
| Global single-flight by token String | Context mixing | Namespace caller/audience |
| Single-flighting `proof_verified` responses | Reusing wrong PoP | Per-request proof |
| Caching random unique tokens under one entry | Authentication bypass | Exact token/cache keys |
| Redis key = raw token | Credential leak | HMAC key + ACL |
| Logging raw bodies to measure bytes | Token/PII leak | Numeric histograms |
| Using cache hit ratio as the sole SLO | Hidden revocation lag | Security + perf SLOs |
| Looking only at p50 | Hidden p99 queue/GC | Histograms/p99 |
| Benchmarking with an AS mock returning active for all tokens | Fails to verify security flow | Realistic contracts |
| JMH benchmark on a single invocation | JIT/noise | Warmup/forks |
| Not testing decoded compression bounds | Decompression bomb | Bound output |
| Stale AS replica because it is “fast” | Reuses revoked grants | Revoke consistency tests |
| Disabling TLS verification to save a few ms | MITM/token theft | Keep secure TLS |
| Following untrusted redirects | Token/caller-secret exfiltration | Trusted endpoint policy |
| Disabling issuer/audience checks to save 1 ms | Privilege escalation | Optimize safe components |
| Shrinking timeouts by failing open | Unverified grants | Safe unavailable handling |
| No per-sink log redaction | Token leaks via diagnostics | Safe telemetry |

### 31.1. Questions to review a proposal

A proposal to “shrink response from 1.2 KB to 400 B” must answer: **Which fields are removed? Which RS uses them? Which security tests prove behavior stays correct? How many p99 ms actually improve? Does revocation lag change? Does it affect caller privacy, binding, SLOs, or error rates?**

## 32. Verified performance optimization workflow

A payload change can make the AS/RS faster while introducing parse failures, missing authorities, or revocation staleness. Follow an iterative process with baselines and release gates.

### 32.1. Step 1 — Lock down contracts and security invariants

Specify what each RS needs:
- `active` boolean;
- issuer/caller trust;
- exact audience match;
- expiry/not-before/clock skew;
- scope/entitlements;
- identity per human/workload profile;
- `cnf` and request proof if bound;
- visibility/privacy policy;
- fail-closed semantics;
- TTL/revocation freshness SLO.

From there, identify **removable** fields and **non-removable** fields before optimizing. A small payload that strips information the RS needs to verify is invalid.

### 32.2. Step 2 — Baseline with representative traffic

Collect over a sufficiently long period:
- AS QPS by RS and active/inactive/error class;
- encoded/decoded body size p50/p95/p99/max;
- RS authn latency p50/p95/p99;
- AS lookup/serialization duration;
- pool wait/connection reuse/TLS handshakes;
- parse time/allocations/GC;
- cache hits/misses, cold-start spikes;
- AS caller errors 401/403, 429/503/timeouts;
- revoke enforcement lag;
- cross-region latency.

Do not log raw tokens to measure; use numeric histograms with low-cardinality labels.

### 32.3. Step 3 — Find the bottleneck

```mermaid
flowchart TD
    A["Introspection p99 exceeds SLO"] --> B{"Which component dominates?"}
    B -->|"AS lookup"| C["Index/store/claim hydration"]
    B -->|"Pool wait"| D["Bounded pooling/backpressure"]
    B -->|"Network bytes"| E["Projection/compression benchmark"]
    B -->|"RTT"| F["Connection reuse/regional options"]
    B -->|"JSON CPU/GC"| G["Minimal claims/parser/allocation"]
    B -->|"Repeated calls"| H["Safe caching/single-flight"]
    C --> I["Rerun security + latency suite"]
    D --> I
    E --> I
    F --> I
    G --> I
    H --> I
```

Do not pick “gzip” when the bottleneck is an AS token-store lock; do not raise Redis TTL when immediate revocation is required.

### 32.4. Step 4 — Pick **one** measurable change

Examples:
- remove `username`/`groups` from caller-scoped AS projection;
- trim custom claims lists;
- enable connection keep-alive and pool bounds;
- tune timeouts/retries;
- test HTTP/2 with benchmarks;
- reduce JSON allocations;
- short positive cache TTL per SLO;
- single-flight same key;
- optimize AS DB lookup;
- use a regional AS where consistency policy permits.

Write down the hypothesis, expected p99/bandwidth/CPU savings, and regression risks.

### 32.5. Step 5 — Test correctness, safety, and failure paths

Run unit/parser tests, AS HTTP contracts, Spring real-Bearer integration, cache TTL/revocation, PoP proofs, and AS error taxonomy. For compression/size-limit changes, include oversized/decoded bomb/duplicate JSON/invalid type tests.

### 32.6. Step 6 — Production-like benchmarking

Run realistic concurrency and active/inactive ratios, warmed/cold caches, and production-equivalent network/AS regions. Measure **before-after** with the same load generator; avoid upgrading the JVM and changing the AS schema simultaneously, which muddies attribution.

### 32.7. Step 7 — Canary and rollback

Deploy to a small share of traffic, monitoring:
- parse reject rates;
- 401/403, AS timeouts, 503;
- p95/p99 authn/AS;
- decoded response bytes p99;
- CPU/GC/pool queue;
- cache hits/misses;
- revoke enforcement lag;
- privilege/domain denials.

Rollback must **restore a safe contract**, never dropping issuer/audience/proof checks to preserve throughput.

### 32.8. Definition of Done

- Security invariants and AS–RS contract tests PASS.
- No fail-open when AS is unavailable or payload is malformed.
- Decoded response bounds are enforced accurately.
- No logging of raw tokens/claims/AS caller secrets.
- Before/after metrics exist for p50/p95/p99, CPU, bytes, QPS, and error rate.
- Revocation SLO and sender proofs are unweakened.
- Backward compatibility with running RSs.
- Owner, alerts, rollback plan, and test evidence are in place.

## 33. CI/CD: separating correctness, load, and chaos tests

### 33.1. Tier 1 — Fast unit tests (every commit)

- Token input length/form encoding.
- RFC 7662 `active` boolean and JSON schema.
- UTF-8 byte-size, max+1 boundary.
- Duplicate keys/trailing junk/depth/strings.
- Exact scope parsing/allowlist.
- Issuer/audience/expiry/identity fields.
- Bound `cnf` preserved/missing policy.
- Cache TTL formula/absolute deadline.
- Metrics label allowlist.
- Pure AS projection snapshot/schema tests.

These are deterministic tests using synthetic fixtures and `Clock.fixed`.

### 33.2. Tier 2 — AS HTTP + Spring integration (pull request)

- AS caller credentials/TLS trust contract.
- POST form-urlencoded, token encoding.
- Active true/false, minimal inactive response.
- AS 401/403/429/503/timeout/protocol error.
- Real `Authorization: Bearer` through the security filter.
- Decoded JSON/bounds behavior under chunked/compressed responses.
- Cache hit/miss/expired/revalidated tokens.
- Zero protected business side effects when denied.
- Credential redaction in HTTP client/gateway/RS logs.
- Contract compatibility with new AS schema versions.

### 33.3. Tier 3 — Scheduled perf/chaos/staging

- JMH parser benchmarks with proper warmup/forks.
- AS throughput/lookup/serialization profiling.
- Separate cache-miss vs. cache-hit p99.
- HTTP/1.1 vs. HTTP/2 pooled connections.
- Gzip on/off encoded+decoded/CPU p99.
- AS 429/503 and Redis outages, retries/stampedes.
- Multi-region RTT and AS replica stale/revocation lag.
- Concurrent same-token single-flight and unique token spraying.
- Production-like p99/max claims payload distributions.
- Resource budgeting/heap/GC/CPU stress.
- Ingress/external log redaction.
- Canary rollback behavior.

### 33.4. Do not point load generators at production AS arbitrarily

High-QPS perf tests require a dedicated environment or an approved production canary with a rate budget, safe synthetic tokens, and rollback readiness. Random token spraying against production AS can become a self-inflicted DoS.

### 33.5. Measurement report template, **not an execution report**

```text
Change: AS projection removes unused profile metadata
Target: Orders RS
Workload: 20k protected RPS; cache hit 90% (synthetic)
Before decoded body p99: 1.2 KB
After decoded body p99: 0.5 KB
Before AS p99: to be measured
After AS p99: to be measured
Parser alloc/op: to be measured
AS caller auth negative tests: NOT_RUN
active false/size/trust/PoP tests: NOT_RUN
Revocation SLO evidence: NOT_RUN

Decision: NOT_READY until real benchmarks + security tests PASS
```

Keep `NOT_RUN` if not yet executed; never fill in fake p99 numbers or sign off on a release solely from byte reduction.

## 34. Runbook when introspection is slow or payloads suddenly bloat

### 34.1. Symptoms

- Authn p99 rises even though Orders RPS did not increase.
- AS QPS spikes during RS cache misses.
- Decoded JSON body jumps from hundreds of bytes to tens of KB.
- JVM allocation/GC climbs after an AS schema release.
- HTTP pool pending queue grows, AS 429/503.
- JSON compression unexpectedly worsens p99.
- RS rejects valid tokens due to a newly enabled `response_too_large` limit.
- Some revoked tokens are still accepted at a regional RS.
- DPoP/mTLS-bound tokens are accepted without proof after an optimization.
- AS caller secret rotation causes widespread HTTP 401s.

### 34.2. 12-step investigation procedure

1. **Triage:** Identify the RS, AS alias, region, policy/schema version, start time, and affected routes using safe request IDs—never grab raw bearer tokens.
2. **Compare p99:** Split cache-hit/cold-miss, connect/pool wait, AS lookup/serialization/network/parser.
3. **Inspect decoded bytes:** Compare before/after p50/p95/p99/max body sizes; check for newly added custom fields/caller projections.
4. **Inspect encoded bytes:** If gzip is enabled, measure ratio/CPU; never equate `Content-Length` with parser memory.
5. **AS QPS:** Look for cache miss storms, token spraying, retry amplification, or credential/TTL issues.
6. **AS caller auth:** Separate AS 401 bad client secret, 429 overload, and `active:false` inactive tokens.
7. **Parsing:** Check Content-Type, JSON `active` type, duplicate keys, depth, and max decoded size.
8. **Trust:** Verify issuer/audience/expiry/scope, and ensure `cnf`/sender proofs are still checked.
9. **Cache:** Check L1/L2 absolute deadlines, policy versions, invalidation, and stale AS replicas.
10. **Profile:** If slowed by `groups/tenant entitlements`, identify fields to drop and domain lookups to keep.
11. **Reproduce:** Build synthetic AS fixtures matching the size and chaos scenario, and run tests/benchmarks in a test environment.
12. **Remediate:** Change one variable, canary, measure p99/errors/revoke lag, and roll back on any security/perf regression.

### 34.3. When the AS is overloaded

Load can be reduced via rate limiting, pooled connections, bounded in-flight counts, single-flight, projection, DB lookup tuning, and positive caching within the freshness SLO. **Never** fail open, **never** cache active indefinitely, and **never** log raw tokens to build a custom blocklist.

### 34.4. When the RS rejects valid oversized payloads

Do not simply bump `MAX_INTROSPECTION_RESPONSE_BYTES` from 16 KiB to 10 MiB and disable depth limits. First:
- check which field caused the growth;
- check AS rollouts/contracts;
- determine legitimate RS needs;
- remove unused metadata;
- if raising the budget is needed, size by real distribution and threat model;
- add boundary/DoS tests;
- run a staged canary monitoring heap/CPU/p99.

### 34.5. When revoke lag exceeds SLO

Do not raise TTL to relieve AS load. Check AS replica consistency, invalidation delivery, L1/L2 deadlines, stale-fill races, and workload regions. For high-risk operations, consider fresh introspection, shorter TTLs, or AS-provided invalidation with guarantees; AS capacity must be evaluated.

### 34.6. When disabling compression

If tests show decompression CPU/allocations outweigh network savings, turning off compression for introspection can improve p99. Keep TLS, proper Content-Type, parser limits, and caller auth; check encoded/decoded metrics after the change.

### 34.7. Confidentiality in runbooks

Tokens, HTTP forms, and AS credentials must never go into traces, debug logs, tickets, or CI artifacts. Only use `request_id`/AS alias/outcome/byte size. Use synthetic tokens against a test AS instance if raw payload inspection is needed.

## 35. Checklist for designing and testing introspection payloads

### RFC 7662 and AS–RS contract

- [ ] `POST` form-urlencoded, `token` parameter required, hint optional.
- [ ] RS caller authentication and authorization match the AS profile.
- [ ] `active` boolean true/false handled accurately.
- [ ] HTTP 200 `active:false` does not create a principal.
- [ ] Required issuer/audience/expiry/profile fields defined per RS.
- [ ] Optional RFC fields distinguished from application-required fields.
- [ ] Exact scope matching grants no authority beyond AS grants.
- [ ] `cnf` preserved and sender proof verified per request when bound.
- [ ] AS projection protects caller-specific privacy and backward compatibility.
- [ ] No raw tokens/credentials in URLs/logs/metrics.

### Input/response parsing

- [ ] Raw Bearer token input has a reasonable max bytes limit; oversize rejected.
- [ ] Form encoding handles `+`/`&`/`=`/`%` properly.
- [ ] Content-Type/charset/JSON top-level object verified.
- [ ] Response encoded body bytes bounded.
- [ ] Response decoded body bytes bounded **before parsing**.
- [ ] Do not trust `Content-Length` alone.
- [ ] Duplicate JSON keys/trailing tokens rejected.
- [ ] Max depth/string/array/scope count enforced.
- [ ] `exp` NumericDate units/overflow/clock boundary tested.
- [ ] Partial response never parsed when over limit.
- [ ] Gzip/Content-Encoding mismatch/bomb cases tested.
- [ ] Response body never logged on parser errors.

### Transport, concurrency, and faults

- [ ] Connection pool max/idle/acquire timeouts defined.
- [ ] TLS peer/hostname verification never disabled for perf.
- [ ] HTTP/1.1 keep-alive / HTTP/2 measured rather than assumed.
- [ ] Overall authn deadline covers queue/connect/read/parse.
- [ ] Retry budget/backoff/Retry-After cannot trigger storms.
- [ ] AS 401/403/429/503/timeouts classified properly.
- [ ] AS unavailable + cache miss/expired fails closed.
- [ ] Single-flight same key never shared across issuer/audience/caller.
- [ ] Unique token spraying bounded by admission/rate/in-flight limits.
- [ ] Cancellation/exception cleans up connections/futures properly.
- [ ] No token/caller secret exfiltration via HTTP redirects.

### Cache, revocation, and privacy

- [ ] Positive cache TTL bounded by exp/risk/AS contract.
- [ ] L1/L2 preserve absolute `cacheUntil`.
- [ ] Inactive verdict separated from AS transport errors.
- [ ] Cache key context-scoped/HMAC, raw tokens/hashes never logged.
- [ ] `proof_verified` never cached as token-wide state.
- [ ] Revoke lag measured across every RS region per SLO.
- [ ] AS replicas/stale-fill races evaluated.
- [ ] Principal/cache store only necessary metadata.
- [ ] Never log `sub`/`jti`/opaque tokens in Prometheus labels.
- [ ] User profile/tenant groups excluded from payload unless needed.

### Performance and release

- [ ] AS QPS/cache hit ratio/response bytes baseline stratified.
- [ ] Decoded/encoded/network byte metrics clearly separated.
- [ ] p50/p95/p99 measured for both cache-hit and AS-call paths.
- [ ] Pool wait/AS lookup/serialize/parse/GC measured separately.
- [ ] JMH uses proper warmup/forks/fixtures, never single-invocation timing.
- [ ] HTTP/1.1/HTTP/2/compression benchmarks keep identical security checks.
- [ ] Concurrency, cold cache, AS outages, and token spraying tested.
- [ ] 80-case matrix has execution evidence; Markdown is not treated as test results.
- [ ] Staging/canary has SLO alerts, and rollback preserves security policy.
- [ ] Change proposal states bytes/CPU/p99 savings and security tradeoffs clearly.

## 36. Self-check questions

1. Which HTTP components are included in the introspection payload?
2. How do opaque tokens differ from JWTs in how the RS verifies them?
3. Is `token_type_hint` required in an RFC 7662 request?
4. Why must form encoding of tokens containing `+` and `&` be tested?
5. How should HTTP 200 with `active:false` be interpreted?
6. Which field is required in an RFC 7662 response?
7. Why can `scope`/`exp` be optional in the RFC while Orders requires them?
8. Why can the AS not simply return `{"active":true}` to every RS?
9. How does AS caller-scoped projection improve both performance and privacy?
10. May `cnf` be dropped when optimizing the payload of a bound token?
11. Why should the entire user profile not be included in every introspection response?
12. How does JSON minification differ from claim minimization?
13. Where do response body bytes and network bytes differ?
14. Why is Java `String.length()` not equal to UTF-8 bytes?
15. Does `Content-Length` bound decompressed JSON?
16. Why is a max decoded body size required?
17. What problems can deep JSON nesting or large arrays cause?
18. How should duplicate `active` keys be handled?
19. Is a parser that only searches for substring `"active":true` safe?
20. Why must oversized responses never be truncated?
21. How is body bandwidth approximated from QPS, hit ratio, and payload size?
22. At 20k RPS and 90% cache hit, what QPS does the AS receive?
23. Reducing active responses from 1,200 to 500 bytes at 2k AS QPS saves how many B/s?
24. Why does shrinking JSON size not necessarily lower p99 latency?
25. How do AS lookup, RTT, and pool queueing affect latency differently?
26. Can p99 of cache hits and misses simply be averaged?
27. At which layers does connection pooling help?
28. Is HTTP/2 guaranteed to be faster than HTTP/1.1?
29. Which timeouts belong inside the overall request deadline?
30. Why is retrying an AS HTTP 401 bad-caller-credentials response inappropriate?
31. When is it acceptable to retry AS HTTP 429/503?
32. Why can gzip worsen p99 even while reducing network bytes?
33. What is a compression bomb?
34. Does a streaming parser eliminate the need to limit JSON depth?
35. When AS scope contains `orders:reader`, may Orders grant `SCOPE_orders:read`?
36. What metadata should a minimal principal retain?
37. Can an AS `active:true` response with the wrong audience be used by Orders?
38. How does single-flight help when 100 requests carry the same token?
39. Does single-flight reduce AS QPS for 100 different tokens?
40. Why must `proof_verified` not be cached across all DPoP requests?
41. What must bound a positive cache's TTL?
42. What must an L1 cache do when receiving an L2 entry near its deadline?
43. What can cause an RS to keep accepting a token after the AS revokes it?
44. What can a stale AS replica corrupt in caching?
45. May an HMAC Redis key be logged in metrics?
46. Which metrics distinguish a slow AS lookup from a slow JSON parser?
47. Why must `sub`/token fingerprints not be used as Prometheus labels?
48. How does a JMH parser benchmark differ from an HTTP load test?
49. When payload size spikes suddenly, in what order should you investigate?
50. When can a payload change be claimed to be both faster and safer?

## 37. Key takeaways

**An introspection payload is not “the smaller the JSON, the better”; it is an evidence contract between AS and RS.** The AS must return enough data for the RS to verify the token is active and check issuer/audience/expiry/scope/profile, including `cnf` when sender-constrained. The RS must bound inputs/responses, parse types/bytes strictly, fail closed when the AS is unavailable, and never extend stale grants past the revocation SLO.

Invariants:

- RFC 7662 requires `active` to be a **boolean**; HTTP 200 can contain `active:false`.
- `scope`/`aud`/`iss`/`exp` are optional per the RFC yet may be required in a specific contract.
- Form tokens may contain characters needing encoding; never log raw bearer tokens or RS caller secrets.
- Distinguish **encoded bytes**, **decoded bytes**, **wire bytes**, **allocated bytes**, and **latency**.
- Parsers must enforce decoded size/depth/type bounds; never trust `Content-Length` or parse partial JSON.
- Claim minimization takes priority as long as required permission/trust metadata stays intact; minification/compression help only when targeting the matching bottleneck.
- Connection pooling/HTTP2/retries/timeouts help performance while preserving TLS and fail-closed behavior.
- Caching and single-flight lower AS QPS, yet must never exceed `exp`/revoke SLOs or share bound proofs across requests.
- Metrics must track p95/p99, byte sizes, pool wait, AS lookup, parse time, cache/AS QPS, and revoke lag.
- Good performance only matters when **the same security assertions still PASS**.

```text
Client sends opaque token T
       |
       v
RS parses/bounds Bearer header
       |
       +-- fresh verified cache? -> use within absolute deadline
       |
       +-- no fresh evidence -> POST /introspect via trusted AS
                                 caller auth + TLS + bounded HTTP
                                      |
                                      v
                         bounded decoded JSON + strict parse
                                      |
                                      v
                         active:true + valid contract metadata?
                         /                               \\
                      YES                                 NO
                       |                                   |
                  issuer/aud/exp/scope/profile              reject
                  + per-request sender proof                fail closed
                       |
                  route/method/domain authorization
                       |
                  legitimate protected operation
```

**Conclusion:** To optimize introspection payloads, **eliminate redundant data, measure where time is actually spent, and block abnormal payloads**. Never trade a bit of CPU, bandwidth, or p99 for accepting a token without sufficient evidence.

### Standards and references

**OAuth/OIDC and token security:**

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): POST request, `active`, metadata, authorization, privacy, and caching.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header, token confidentiality, and errors.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, scopes, and grants.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke state and policy.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): `cnf.x5t#S256` and proof verification.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender constraint, `cnf.jkt`, `ath`, `jti`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth threat mitigations.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods/statuses, content representation, caching semantics.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): multiplexing and flow control.

**Spring/Java, JSON, and performance tooling:**

- [Spring Security — OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): AS introspection and custom introspector.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): principal, provider, SecurityContext.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer metrics/observability.
- [Jackson Core — StreamReadConstraints](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/StreamReadConstraints.html): JSON parser size/depth bounds.
- [Jackson Databind — ObjectMapper](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectMapper.html): JSON parser/data binding API.
- [Micrometer Reference](https://docs.micrometer.io/micrometer/reference/): `Timer`, `DistributionSummary`, histograms, and tags.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): tracing, metrics, HTTP attributes.
- [JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh): JVM benchmark methodology.
- [WireMock Documentation](https://wiremock.org/docs/): AS HTTP stubbing and contract tests.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): API authorization/security risks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): preventing tokens/PII in logs.

*All payloads, addresses, QPS, 16 KiB, timeouts, JWT/opaque token strings, Java code, and numbers here are examples. For implementation, verify the AS–RS contract and actual Spring/Jackson/Micrometer/JMH versions, test with synthetic data, and measure on production-like workloads. This STEP 4 lesson only authors the learning material; test execution and domain Content QA/refactoring belong to the subsequent processing step.*

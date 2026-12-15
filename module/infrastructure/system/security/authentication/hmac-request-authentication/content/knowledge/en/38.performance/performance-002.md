# Canonicalization Cost in HTTP HMAC Authentication: Measure Accurately, Optimize Safely, and Preserve Request Integrity

> **Chapter:** Performance  
> **Lesson:** Canonicalization Cost  
> **Module:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`  
> **Scope:** Authenticating HTTP requests via HMAC with a shared secret and a canonical request covering method, URI, headers, and/or body; replay protection via timestamp/nonce, key lifecycle/rotation management, gateway/proxy testing, and separating authentication from authorization.

This lesson uses Java 17+, HTTP/1.1–HTTP/2, and two deployment contexts: **Spring MVC (Servlet)** / **Spring Cloud Gateway (WebFlux)**. The numbers in size, threshold, and timing examples are **illustrative input values**, not benchmark measurements of a specific system. To claim "x% faster" or define an SLO, you must measure on your actual request mix, JDK, hardware, network path, credential store, and gateway.

## 1. The Problem: Why Can a Short HMAC-SHA256 Come with Very High p99?

A payment request passes through a gateway:

```http
POST /v1/tenants/merchant-a/payments?currency=VND&orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: pay-order-42
X-Key-Id: merchant-a-k2
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
X-Signature: v1=<BASE64URL_NO_PADDING_HMAC_TAG>

{"amount":100000,"currency":"VND"}
```

The verifier must answer: "Which byte sequence **was signed**, and does the signature match the secret of the selected credential?" To build this byte sequence, it typically must:

1. Obtain the HTTP method, external authority, and raw path/query from the proper trust boundary.
2. Check grammar, percent-encoding/normalization policy, and length limits.
3. Extract covered headers, handling case, duplicates/OWS per the contract.
4. Normalize/sort query parameters or signed headers **using a deterministic algorithm**.
5. Read/compute `SHA-256` of the **raw body bytes** if the body is signed.
6. Assemble the canonical representation, UTF-8 encode it, and compute `HMAC-SHA256`.
7. Strict-decode the signature/Base64URL and compare tags.
8. Check the signed timestamp and atomically claim the nonce before letting the request proceed.
9. Attach the verified identity; Spring Security/backend enforces tenant/resource authorization.

**The HMAC primitive may process only a few hundred bytes** of the canonical request, while the system has to read many KiB/MiB of body, allocate temporary objects, sort queries, wait on a secret manager, and hit a replay database. Thus "HMAC-SHA256 is CPU-expensive" is rarely the right latency hypothesis.

### Real-World Scenario

A team observes API p99 rising after releasing a new gateway. On-call engineers discover the new code:

- Parses the query with a URL decoder multiple times.
- Creates numerous `String.split` / `Map` / `Stream` instances just to sort 3 parameters.
- Deserializes the JSON body to "canonicalize" before HMAC, then re-serializes it for forwarding.
- Reads the entire body into a String, re-encodes to UTF-8, and computes the digest.
- Creates a second body buffer in Spring MVC so `@RequestBody` can still read it.
- Looks up the Vault secret and Redis nonce over the network for every request.
- Writes raw canonical strings into DEBUG logs on 401.

Several of these cause **allocation, GC, I/O, or integrity bugs**, rather than sitting inside HMAC cryptography. This lesson shows how to separate them and prioritize optimizations that **do not alter signing semantics**.

### After This Lesson, Learners Can

- Build a cost model for canonical method/path/query/headers/body, SHA-256/HMAC, and remote dependencies.
- Identify overhead sources: decode/re-encode, sorting, map/string allocation, duplicate header handling, body buffering, GC, and event-loop blocking.
- Optimize input representation, streaming digests, and immutable request snapshots without shrinking the scope of signed data.
- Set length/count bounds on query/headers/body to protect CPU and memory against unauthenticated traffic.
- Write a **Java 17 strict canonicalizer** with predictable complexity.
- Design JMH benchmarks that isolate canonicalization cost from cryptography, body reading, and network I/O.
- Read JFR/GC traces and determine p50/p95/p99, tail amplification, and serving capacity.
- Verify correctness via golden bytes, tampering tests, HTTP/2 proxy fixtures, and race tests.
- Understand why caching canonical requests by raw keyId, disabling nonces, or dropping body/path signing are **not** safe optimizations.
- Select an optimization plan grounded in measurements and reproducible experiments.

## 2. What Work Does Canonicalization Do?

**Canonicalization** is the transformation of an HTTP request into a **deterministic, unambiguous** byte sequence according to a versioned signing contract. Two independent implementations inspecting the same accepted request must produce the **exact same bytes**; if bytes differ, the verifier must reject rather than "guess what the client meant."

Example custom contract `PERF-HMAC-V1` (not a Spring Security built-in standard):

```text
POST
api.example.test
/v1/tenants/merchant-a/payments
currency=VND&orderId=42
content-type:application/json
idempotency-key:pay-order-42
x-key-id:merchant-a-k2
x-nonce:87a3d56ea72d40af89f5b68cb3e831d4
x-timestamp:1767225600
content-type;idempotency-key;x-key-id;x-nonce;x-timestamp
<SHA256_LOWERCASE_HEX_OF_EXACT_RAW_BODY>
```

Lines are joined by **LF (0x0A)**, UTF-8, with no trailing LF. Prefix and tag:

```text
bytesToSign = UTF8("HMAC-SHA256/PERF-HMAC-V1\n" + canonical)
tag         = HMAC-SHA256(secretBytesForKeyId, bytesToSign)
wire        = "v1=" + Base64URLNoPadding(tag)
```

**Protocol note:** This is a custom teaching contract in this lesson. `RFC 9421` defines HTTP Message Signatures using different conventions; do not treat `PERF-HMAC-V1` as an RFC implementation.

### 2.1. The Same HTTP Action Can Have Multiple Byte Representations

| Representation A | Representation B | Must Decide Before Optimizing |
| --- | --- | --- |
| `POST` | `post` | HTTP method is case-sensitive; e.g., accept only `POST`, do not blindly uppercase arbitrary input. |
| `/a/%7E/b` | `/a/~/b` | Is percent-encoding canonicalization allowed? E.g., strict mode accepts only a safe literal subset. |
| `b=2&a=1` | `a=1&b=2` | Is query order canonically sorted? Both sides must agree. |
| `a=1&a=2` | `a=2&a=1` | Duplicate key semantics; e.g., strict mode rejects duplicate keys. |
| `Content-Type` | `content-type` | Header **names** are case-insensitive; lowercase ASCII. |
| `application/json` | `application/json; charset=utf-8` | May header **values** vary? E.g., strict mode requires exact `application/json`. |
| `{"a":1,"b":2}` | `{ "b": 2, "a": 1 }` | JSON semantics may match, but raw body bytes differ; e.g., sign raw bytes. |
| LF `\n` | CRLF `\r\n` | Canonical output uses LF only; do not rely on OS line endings. |

**"Optimizing" by normalizing extra fields on your own** is only safe when it is **a new protocol version** with updated signers, verifiers, fixtures, and gateway semantics. Do not change canonicalization on one side and expect interoperability.

### 2.2. Trust Boundary Before Performance Numbers

A gateway may terminate TLS and rewrite the public Host/path/query before the backend verifies. If the signature signs the external target while the verifier computes over the internal target, no matter how fast the cost model runs, it is **incorrect**.

```mermaid
flowchart LR
    C["Client freezes signed bytes"] --> G["TLS/HTTP gateway"]
    G -->|Verify at edge| V["Canonicalizer on original target/body"]
    G -->|Forward untouched| B["Backend verifier with trusted original target"]
    V --> N["HMAC + timestamp + nonce"]
    N --> A["Trusted principal assertion"]
    A --> P["Backend authorization + idempotency"]
    B --> BN["Backend HMAC + nonce claim"]
    BN --> P
```

**One authoritative nonce claim point**: if the gateway has already verified and claimed the nonce, the backend should verify an **internal trusted assertion** and authorization rather than re-claiming the same external nonce. If the backend verifies, the gateway must preserve covered bytes or forward the original target over an authenticated channel.

## 3. Modeling Cost by Request Size

Let:

- `M`: bytes of the HTTP method.
- `P`: bytes of canonical path/authority.
- `Q`: total query bytes; `q`: number of query parameters.
- `H`: total bytes of covered header names/values; `h`: number of covered header occurrences.
- `B`: raw request body bytes to hash.
- `C`: total bytes of assembled canonical request.
- `K`: cost of secret/key state lookup in the credential directory (possibly remote).
- `R`: cost of atomic nonce claim (possibly remote).
- `A`: downstream authorization/business cost (not canonicalization, but contributes to latency).

With strict parsing + sorting:

\[
T_{\mathrm{local}} = T_{\mathrm{parse}}
  + T_{\mathrm{sort\ query}}
  + T_{\mathrm{normalize\ headers}}
  + T_{\mathrm{body\ digest}}
  + T_{\mathrm{serialize}}
  + T_{\mathrm{HMAC}}
  + T_{\mathrm{compare}}
\]

Complexity estimate:

\[
T_{\mathrm{local}} \in
 O\big(M+P+Q+q\log q+H+h\log h+B+C\big)
\]

Because `C` typically contains short fields and a fixed 64-hex-char body digest, in most small requests **body digest O(B)** and **parse/sort/allocations O(Q+H)** can matter more than `HMAC(O(C))`. This is a *cost analysis*, not an actual measurement.

End-to-end time:

\[
T_{\mathrm{request}} =
 T_{\mathrm{edge}}
 + T_{\mathrm{body\ receive}}
 + T_{\mathrm{local}}
 + T_{\mathrm{credential\ lookup}}
 + T_{\mathrm{replay\ claim}}
 + T_{\mathrm{authz}}
 + T_{\mathrm{business}}
 + T_{\mathrm{network/queue}}
\]

This is a sum of **conceptual critical-path phases**; in a real implementation, steps may overlap or run asynchronously, part of `T_local` overlaps with `T_body_receive`, and p99 **cannot be computed by summing individual p99 values**. Actual request trace latency and separate phase histograms must be measured.

### 3.1. CPU, Memory, and I/O Table

| Component | Work Performed | Computational Cost | Notable Allocations/I/O |
| --- | --- | --- | --- |
| Read method | Validate ASCII, exact method. | `O(M)` | Very small if String copying is avoided. |
| Authority/path | Validate grammar and canonical target. | `O(P)` | URL decode/re-encode can allocate Strings and diverge from proxy semantics. |
| Query | Split/validate/sort `q` pairs. | `O(Q + q log q)` | Arrays, strings, maps; duplicate + oversize checks for DoS protection. |
| Covered headers | Enumerate `h` occurrences, lowercase names, validate values, sort fixed fields. | `O(H + h log h)` | Framework may materialize collections; copies/GC. |
| Raw body digest | SHA-256 over exact body bytes. | `O(B)` | Buffering, copies, spooling, GC; **does not** need JSON objects. |
| Canonical serialization | Append fixed lines + digest hex. | `O(C)` | `StringBuilder`, UTF-8 output bytes, intermediate Strings. |
| HMAC-SHA256 | MAC over canonical bytes. | `O(C)` | `Mac` creation/init/`SecretKeySpec`, per-request state. |
| Base64URL & compare | Strict tag decode and `MessageDigest.isEqual` on raw bytes. | `O(tag length)` | Usually fixed 32 bytes, very small. |
| Secret lookup | KeyId → credential state/secretRef. | Depends on store/cache | DNS, TLS, DB/Vault RTT, and cache misses. |
| Nonce claim | Shared atomic `SET NX`/unique DB insert. | Depends on store | Network RTT, partitions, locks/I/O, cluster consistency. |

### 3.2. Caveat on "O(n)" and Real-World CPU

Big-O helps avoid broken algorithms, but is not enough to decide:

- `String.split` uses regex and allocations; many short strings behave differently from an index-scanning loop.
- A `Map` for 3 headers allocates more than a 3-entry array, yet keeping the code readable and correct may be worth it.
- `TreeMap` sorts in `O(q log q)`, but for small `q`, `ArrayList.sort` can be faster due to locality; measure it.
- `StringBuilder` with repeated appends is amortized linear; `String += value` in a loop can trigger unfavorable copies.
- Java `String` stores UTF-16 logical characters; UTF-8 encoded bytes depend on the characters. **Byte** limits must be enforced at the HTTP boundary, not just `String.length()`.
- `MessageDigest.digest(body)` produces a 32-byte output, yet **reading the body** typically entails buffering/streaming/lifecycle costs that outweigh those 32 bytes.
- Any optimization that drops duplicate or overlong input rejection may raise benign throughput while creating **parser differentials or CPU DoS**.

### 3.3. Memory Under Concurrency

If the gateway buffers a raw body of `B` bytes and keeps `k` simultaneous copies, live body bytes are approximately:

\[
M_{\mathrm{body}} \approx N_{\mathrm{in\ flight}}\times B\times k
\]

With bodies capped at 64 KiB and 5,000 in-flight requests, **one** raw body copy already consumes about 327.68 MB (312.5 MiB), excluding Netty pooled buffers, Java objects, String duplicates, network buffers, heap metadata, or GC overhead. Additional copies scale memory pressure proportionally.

This is a simple capacity calculation (64 KiB × 5,000 = 320,000 KiB ≈ 312.5 MiB), **not an actual heap benchmark**. Production design must measure allocation rate, peak in-flight bytes, and backpressure.

## 4. Where Is the Bottleneck? Don't Confuse Crypto with I/O

A typical HMAC request timeline:

```mermaid
flowchart TD
    A["Ingress HTTP framing/body receive"] --> B["Validate request limits & covered fields"]
    B --> C["Credential lookup + state"]
    C --> D["Canonicalize query/headers/path"]
    D --> E["Body SHA-256 (raw bytes)"]
    E --> F["HmacSHA256 over canonical bytes"]
    F --> G["Signed timestamp freshness"]
    G --> H["Atomic nonce claim"]
    H --> I["SecurityContext / trusted identity"]
    I --> J["Authorization & business/idempotency"]
```

**This path and order are illustrative**; implementations are not required to look up credentials before digesting the body or receive the entire body before parsing metadata. An optimized order must preserve invariants: **never claim a nonce before verifying the proof**; never run business side effects before authentication/authorization; never look up arbitrary secrets from input; and never consume unbounded resources before rejecting.

### 4.1. Distinguishing 6 Symptom Patterns

| Symptom | Check First |
| --- | --- |
| CPU increases when `queryParamCount` is high | Query parsing/sorting, duplicate handling, regex, and allocations. |
| GC pauses, young-gen allocation rate rises | `String.split`, decode/re-encode, JSON serialization, raw-body copies. |
| p99 rises despite low CPU | Remote credential/replay store latency, connection pools, thread/event-loop contention. |
| Throughput drops with body size | Body receipt, SHA-256, memory buffering, transport backpressure. |
| 401 spikes only after a gateway release | Canonical mismatch from authority/path/query/header/body transformation, **not** a mere "performance regression." |
| Slow in only one region | Clock skew, cold/missed key cache, store partition, network path, or topology. |

### 4.2. Separating Authentication Time from Business Time

For an HMAC API, do not measure a single `request_duration` and assume every millisecond belongs to the canonicalizer. Metrics/traces should record distinct phases, for instance:

```text
request_received
hmac_metadata_parse_completed
credential_lookup_completed
body_digest_completed
canonical_bytes_completed
hmac_verification_completed
nonce_claim_completed
authorization_completed
business_completed
response_sent
```

Use monotonic `System.nanoTime()` for internal durations, not `System.currentTimeMillis()`, to measure elapsed time. Do not add request ID/nonce/full keyId as Prometheus labels; record them in access-controlled logs/traces when correlation is needed.

### 4.3. Bottlenecks Must Not Be "Solved" by Failing Open

- **Slow replay store:** Optimize connection pooling/batching operations without altering semantics, or scale the store. Never fall back to local per-pod in-memory maps or skip the claim.
- **Slow Vault/registry:** Cache credentials per policy/revision/hard expiry, but never resurrect a REVOKED key or mix tenants.
- **Large bodies:** Bound payload size/signed contract or support proper streaming/spooling; do not drop body integrity.
- **Gateway rewrite causes mismatches:** Fix signed-target provenance or verification boundary; do not remove path/Host from the canonical request.
- **Invalid signatures cause CPU load:** Reject malformed/oversized/duplicate inputs before crypto and rate-limit anonymous traffic; do not return the expected tag.

## 5. Bounding Inputs Before Canonicalization: The Most Effective Anti-CPU-DoS Tool

Client inputs are **unauthenticated** until the verifier finishes. For malicious callers, computational cost is itself an attack surface.

**Illustrative policy table**, to be tuned to your API contract and workload:

| Component | Example Limit | Purpose |
| --- | --- | --- |
| HTTP request target (path + query) | 4 KiB | Block oversized parsing/percent-encoding; gateway/nginx/servlet limits must align. |
| Query parameter count | 32 | Prevent sort/duplicate-key explosion. |
| Query key bytes | 64 | Prevent huge key names. |
| Query value bytes | 256 | Prevent huge values, DoS/logging bloat. |
| Covered security header occurrences | Exactly 1 per field | Avoid first/last/coalescing ambiguity. |
| Signed header value bytes | Per field, 64–1024 | Reduce memory and parser overhead. |
| Request body | 64 KiB | Avoid excessive buffered bytes for simple payment endpoints. |
| Signature | `v1=` + 43 Base64URL chars | Full HMAC-SHA256; do not accept truncated tags. |
| Nonce | 32 lowercase hex chars | Represents a 128-bit random nonce per client contract. |
| Timestamp | Unix epoch seconds, strict grammar | Prevent parsers accepting milliseconds/Unicode/overflow. |
| Route/HTTP method | Explicit allowlist | Prevent multiple interpretations and route bypass. |
| Outstanding request bodies | Bounded concurrency | Cap memory/CPU prior to authn. |

### 5.1. Handling Limit Violations

- `414 URI Too Long` or `400`: request target/query malformed or too long depending on gateway contract.
- `431 Request Header Fields Too Large` or `400`: too many/too long header fields depending on where rejected.
- `413 Content Too Large`: body exceeds limit.
- `401`: missing proof/invalid HMAC per the authentication contract.
- `503`: key/nonce dependency unavailable, **fail closed**.
- `403`: valid HMAC but insufficient authorization.

**Do not** return status 401 for every failure just to simplify metrics: quotas, parser errors, and infrastructure outages need operational separation, though responses must not disclose secret/key existence.

### 5.2. Does Rejecting Before Sorting Reduce Complexity?

Yes. If `q`/`h`/body are unbounded, an attacker can craft requests with huge numbers of parameters/headers. Enforce counts/bytes **during scanning**, before sorting or retaining full intermediate arrays. For instance, when the parser sees `q+1`, reject immediately without materializing a list of millions of entries.

However, **do not normalize by discarding duplicate keys and continuing**. If the client signs one interpretation while Spring MVC parses another, the optimization creates signature confusion.

### 5.3. Header Parsing at Reverse Proxies

A Servlet `HttpServletRequest.getHeaders("X-Nonce")` may receive headers after a proxy has already merged occurrences. Detecting duplicate **raw wire headers** at the backend cannot be guaranteed if ingress coalesced them earlier. Enforce duplicate rejection at the **edge before merging**, combined with HTTP/1.1 and HTTP/2 tests. Optimizing a Java parser cannot recover information stripped by the gateway.

---

## 6. Frequently Overlooked Sources of Cost

### 6.1. URI Path: Do Not Decode and Re-Encode Repeatedly

A naive pipeline may invoke a URL decoder, split path segments, remove dot segments, normalize Unicode, and then percent-encode again before building the canonical request. This generates intermediate strings and, more importantly, **can cause the signer, gateway, and backend to operate on different targets**.

```text
/v1/tenants/A/payments
/v1/tenants/%41/payments
/v1/tenants/A/../B/payments
/v1/tenants/A%2FB/payments
```

If the protocol allows only lowercase ASCII tenant slugs and literal paths, the fast and safe policy is to **reject paths outside the grammar**, rather than flexibly decoding/re-encoding. If percent-encoding must be supported, freeze the version, trusted original target, normalization rules, and golden vectors. An "optimization" that alters path semantics breaks compatibility.

### 6.2. Query: Parse Once, Sort Per Contract

If the contract canonically sorts the query—for example, `orderId=42&currency=VND` to `currency=VND&orderId=42`:

1. Bound raw query bytes and pair count upfront.
2. Scan `&` and `=` delimiters **once**, validating grammar.
3. Reject duplicate keys or define duplicate semantics with independent tests; do not assume `Map.put` overwrites safely.
4. Sort only the elements that need sorting instead of re-parsing across multiple frameworks.
5. Assemble with `StringBuilder` and UTF-8 encode once.

Forms such as `a=1&a=2`, `a=1%26role%3Dadmin`, `x=a+b`, and `x=a%20b` require explicit policies. Differences in plus-as-space or percent-encoding can cause **signature confusion**. Never skip duplicate rejection to save CPU.

### 6.3. Header Canonicalization: Only Covered Fields Are Needed

If a request carries dozens of headers while the HMAC contract only signs `Content-Type`, `Idempotency-Key`, `X-Key-Id`, `X-Nonce`, `X-Timestamp`, the verifier can scan fields in one pass, assert exactly one occurrence each, and append according to a **pre-sorted fixed array of names**. Sorting all HTTP fields per request is unnecessary.

**However:** the gateway must still reject duplicate security fields **before coalescing**. HTTP field names are case-insensitive; values must not be normalized beyond the signing contract. Do not sign arbitrary hop-by-hop transport headers, nor drop `Idempotency-Key` or `X-Key-Id` if they affect request semantics.

### 6.4. Body: SHA-256 Over Raw Bytes, Not JSON Objects

**Incorrect for a raw-body contract:**

```java
PaymentDto dto = objectMapper.readValue(body, PaymentDto.class);
byte[] reserialized = objectMapper.writeValueAsBytes(dto);
byte[] digest = MessageDigest.getInstance("SHA-256")
    .digest(reserialized);
```

JSON parsing can alter whitespace, key order, numeric formatting, or Unicode escapes. Identical object semantics **do not guarantee identical bytes**. The right approach: hash the **raw body bytes once**, check HMAC/freshness/nonce, and then replay the **exact signed bytes** to the controller.

Streaming `MessageDigest.update` with a small buffer avoids an **extra hash-buffer copy**, though the HTTP gateway must still ensure downstream receives the exact body and no business side effects run before authn. If large bodies must be replayed, apply bounded spooling/immutable bytes and an appropriate admission policy.

### 6.5. StringBuilder, UTF-8, JCA, and GC

```java
StringBuilder sb = new StringBuilder(512);
sb.append(method).append('\n')
  .append(authority).append('\n')
  .append(path).append('\n')
  .append(query).append('\n');
// Append the remaining canonical fields in protocol order.
byte[] canonical = sb.toString()
    .getBytes(StandardCharsets.UTF_8);
```

Avoid `String += value` in loops over many fields if a profiler shows high copy cost. `StringBuilder` is an easily reviewable baseline. Writing directly to a `ByteArrayOutputStream` can eliminate the intermediate `String` but changes how LF/encoding are appended; do so only after golden tests are in place.

Java `String.length()` counts UTF-16 code units, not UTF-8 bytes. Enforce byte limits at HTTP ingress; under a strict ASCII-only policy, validated char count equals byte count. Never share a mutable `Mac` across threads; pooling/`ThreadLocal<Mac>` adds complexity around credential mix, rotation, and secret retention. The HMAC primitive typically processes short canonical bytes; **measure before micro-optimizing JCA**.

### 6.6. Do Not Cache Canonical Strings by Unauthenticated Headers

Using `X-Key-Id`, `X-Request-ID`, or raw query as an unbounded cache key invites memory abuse and cache confusion. If a body or URI changes after cache lookup and the verifier uses stale canonical bytes, integrity validation breaks.

Safe optimization: **within a single immutable request snapshot**, reuse the parsed target and body SHA-256 across functions of the same verifier. Never share an "auth success" cache across requests in place of HMAC/timestamp/nonce verification.

## 7. Three Optimization Tiers: Do Not Change the Protocol Inside a Refactor

| Tier | Impact | Prerequisite |
| --- | --- | --- |
| Baseline correctness | Strict parse, rule-compliant sort, one body digest, one HMAC, atomic nonce store. | Golden bytes, negative tests, and metrics must exist first. |
| Safe implementation optimization | Early bounds, single-pass scan, pre-sized buffers, fixed header array, no body reserialization, streaming hash. | Byte output **identical** for all accepted requests. |
| Protocol change | Altering URI/query/header normalization, field coverage, body representation, or signature encoding. | New version, migration, security review, independent interop tests. |

### 7.1. Safe to Optimize

- Parse and validate HTTP signing metadata once at the request boundary.
- Cap headers/queries/body/concurrency at ingress.
- Pre-declare covered headers in fixed sorted order instead of re-sorting.
- Compute body `SHA-256` once without JSON re-serialization.
- Reuse per-request trusted immutable digests/fields without global mutable signer state.
- Use proper connection pools/non-blocking clients for registry/replay stores and measure remote RTT separately.
- Choose byte-buffer lifecycles suited to Servlet/WebFlux and ensure exact replay of verified bytes.
- Reduce raw-input logging and debug-formatting allocations.

### 7.2. Never Treat as Valid Optimizations

- Dropping method/path/query/amount/body or `Idempotency-Key` from signing when they affect integrity.
- Accepting divergent duplicate header/query interpretations across client/gateway/backend.
- Dropping the replay store, shortening nonce TTL below `T+P+margin`, or falling back to per-pod maps on Redis failure.
- Trying every secret/key version instead of the single selected credential.
- Accepting a REVOKED key because its material remains cached.
- Trusting raw `Forwarded`, raw tenant headers, or unauthenticated keyId as authority.
- Returning idempotency responses before authentication and resource authorization.
- Logging expected tags or secrets to debug faster.
- Failing open on Vault/nonce/issuer outages to lower p99.

---

## 8. Java 17: A Strict Canonicalizer as a Performance Baseline

The `PERF-HMAC-V1` example below uses an illustrative contract: it accepts only method `POST`, authority `api.example.test`, path `/v1/tenants/{ascii-lowercase-tenant}/payments`, unreserved ASCII query parameters, and fixed covered headers. Query pairs are sorted by key and duplicate keys are rejected. The body is hashed **separately**; the canonicalizer receives the 32-byte SHA-256 digest. This contract **does not support** percent-encoding, Unicode queries, gzip, or arbitrary URIs, and does not replace RFC 9421.

### 8.1. `StrictCanonicalizer.java`

```java
package com.example.hmacperf;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class StrictCanonicalizer {
    private static final int MAX_QUERY_CHARS = 4096;
    private static final int MAX_QUERY_PAIRS = 32;
    private static final int MAX_HEADERS = 64;
    private static final int MAX_VALUE_CHARS = 1024;

    private static final Pattern PATH = Pattern.compile(
        "^/v1/tenants/[a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?"
        + "/payments$");
    private static final Pattern KEY = Pattern.compile(
        "[A-Za-z0-9._~-]{1,64}");
    private static final Pattern VALUE = Pattern.compile(
        "[A-Za-z0-9._~-]{0,256}");

    private static final List<String> COVERED = List.of(
        "content-type", "idempotency-key",
        "x-key-id", "x-nonce", "x-timestamp");
    private static final String SIGNED_NAMES =
        String.join(";", COVERED);
    private static final HexFormat HEX = HexFormat.of();

    private StrictCanonicalizer() {}

    public record Field(String name, String value) {}

    public record Parts(
            String method, String externalAuthority,
            String rawPath, String rawQuery,
            List<Field> headerOccurrences) {
        public Parts {
            Objects.requireNonNull(method);
            Objects.requireNonNull(externalAuthority);
            Objects.requireNonNull(rawPath);
            headerOccurrences = List.copyOf(headerOccurrences);
        }
    }

    private record Pair(String key, String value) {}

    public static byte[] build(Parts p, byte[] bodyDigest) {
        if (bodyDigest == null || bodyDigest.length != 32) {
            throw new IllegalArgumentException(
                "Expected 32-byte SHA-256 digest");
        }
        if (!"POST".equals(p.method())
                || !"api.example.test".equals(
                    p.externalAuthority())
                || !PATH.matcher(p.rawPath()).matches()) {
            throw new IllegalArgumentException(
                "Unsupported signed target");
        }
        String query = canonicalQuery(p.rawQuery());
        Map<String, String> headers =
            coveredHeaders(p.headerOccurrences());

        StringBuilder sb = new StringBuilder(
            400 + query.length() + p.rawPath().length());
        sb.append("POST").append('\n')
          .append("api.example.test").append('\n')
          .append(p.rawPath()).append('\n')
          .append(query).append('\n');

        // Stable order: no sort of all HTTP headers per request.
        for (String name : COVERED) {
            sb.append(name).append(':')
              .append(headers.get(name)).append('\n');
        }
        sb.append(SIGNED_NAMES).append('\n')
          .append(HEX.formatHex(bodyDigest));
        return sb.toString().getBytes(StandardCharsets.UTF_8);
    }

    public static String canonicalQuery(String raw) {
        if (raw == null || raw.isEmpty()) return "";
        if (raw.length() > MAX_QUERY_CHARS) {
            throw new IllegalArgumentException("Query too long");
        }

        List<Pair> pairs = new ArrayList<>(8);
        Set<String> unique = new HashSet<>();
        int start = 0;
        while (start < raw.length()) {
            if (pairs.size() >= MAX_QUERY_PAIRS) {
                throw new IllegalArgumentException(
                    "Too many query parameters");
            }
            int end = raw.indexOf('&', start);
            if (end < 0) end = raw.length();
            if (end == start) {
                throw new IllegalArgumentException(
                    "Empty query parameter");
            }

            int separator = -1;
            for (int i = start; i < end; i++) {
                if (raw.charAt(i) == '=') {
                    if (separator != -1) {
                        throw new IllegalArgumentException(
                            "Multiple '=' in query component");
                    }
                    separator = i;
                }
            }
            if (separator <= start) {
                throw new IllegalArgumentException(
                    "Expected query key=value");
            }

            String key = raw.substring(start, separator);
            String value = raw.substring(separator + 1, end);
            if (!KEY.matcher(key).matches()
                    || !VALUE.matcher(value).matches()
                    || !unique.add(key)) {
                throw new IllegalArgumentException(
                    "Invalid or duplicate query key");
            }
            pairs.add(new Pair(key, value));

            if (end == raw.length()) break;
            start = end + 1;
            if (start == raw.length()) {
                throw new IllegalArgumentException(
                    "Trailing '&' in query");
            }
        }

        pairs.sort(Comparator.comparing(Pair::key));
        StringBuilder out = new StringBuilder(raw.length());
        for (int i = 0; i < pairs.size(); i++) {
            if (i > 0) out.append('&');
            Pair pair = pairs.get(i);
            out.append(pair.key()).append('=')
               .append(pair.value());
        }
        return out.toString();
    }

    private static Map<String, String> coveredHeaders(
            List<Field> fields) {
        if (fields.size() > MAX_HEADERS) {
            throw new IllegalArgumentException("Too many headers");
        }
        Map<String, String> found = new HashMap<>();
        for (Field f : fields) {
            String rawName = f.name();
            if (rawName == null || rawName.isEmpty()
                    || !rawName.matches("[A-Za-z0-9-]+")) {
                throw new IllegalArgumentException(
                    "Invalid header name");
            }
            String name = rawName.toLowerCase(Locale.ROOT);
            if (!COVERED.contains(name)) continue;

            String value = f.value();
            if (value == null || value.isEmpty()
                    || value.length() > MAX_VALUE_CHARS
                    || !value.equals(value.strip())) {
                throw new IllegalArgumentException(
                    "Invalid signed value");
            }
            for (int i = 0; i < value.length(); i++) {
                char c = value.charAt(i);
                if (c < 0x21 || c > 0x7e) {
                    throw new IllegalArgumentException(
                        "Noncanonical signed value");
                }
            }
            if (found.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                    "Duplicate signed header");
            }
        }

        if (found.size() != COVERED.size()
                || !"application/json".equals(
                    found.get("content-type"))
                || !found.get("idempotency-key")
                    .matches("[A-Za-z0-9._-]{1,64}")
                || !found.get("x-key-id")
                    .matches("[A-Za-z0-9._-]{1,64}")
                || !found.get("x-nonce")
                    .matches("[0-9a-f]{32}")
                || !found.get("x-timestamp")
                    .matches("[1-9][0-9]{9,10}")) {
            throw new IllegalArgumentException(
                "Missing/invalid covered field");
        }
        return found;
    }
}
```

### 8.2. Why Is This Code Suitable as a Baseline?

- `Parts` holds an immutable snapshot of the field list; external authority/path must be taken at **trusted ingress**. Never trust a caller-supplied `X-Forwarded-Host`.
- `canonicalQuery` caps the number of pairs **before sorting**, scans the query once, and rejects duplicate keys. Allowed characters are ASCII, so accepted query character length equals UTF-8 byte length.
- `coveredHeaders` iterates at most 64 occurrences, selecting the 5 signed fields; `COVERED` is fixed and **already sorted**, avoiding per-request sorting.
- `StringBuilder` appends in fixed order and UTF-8 encodes once; the 32-byte SHA-256 digest is computed separately.
- It does not log raw canonical bytes, cache authentication results by key ID/request ID, or modify the signed method/target/body.

**Limitation:** A Java adapter cannot detect raw duplicates that a gateway coalesced before creating `List<Field>`. Route/gateway integration must still ensure original target, body integrity, duplicate rejection, and HTTP/1.1↔HTTP/2 mapping. This code **was not executed in STEP 4**; compile, test, and benchmark it in your environment.

---

## 9. Java 17: Size-Bounded Body SHA-256 and Full HMAC Tag

### 9.1. `BoundedSha256.java`

The body digest can be computed in chunks, but **Servlet request bodies are normally read once**. The helper below illustrates digesting and bounding, **not** storing/replaying bytes for downstream:

```java
package com.example.hmacperf;

import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Objects;

public final class BoundedSha256 {
    private static final int BUFFER_BYTES = 8192;

    private BoundedSha256() {}

    public static byte[] of(
            InputStream input, long maxBytes) throws IOException {
        Objects.requireNonNull(input);
        if (maxBytes < 0 || maxBytes > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                "Unsupported body size limit");
        }

        MessageDigest sha;
        try {
            sha = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException unavailable) {
            throw new IllegalStateException(
                "SHA-256 unavailable in this JVM", unavailable);
        }

        long total = 0;
        byte[] buffer = new byte[BUFFER_BYTES];
        while (true) {
            // At most (limit + 1) bytes are read from the
            // stream before the over-limit decision.
            int toRead = (int) Math.min(
                BUFFER_BYTES, maxBytes - total + 1);
            int count = input.read(buffer, 0, toRead);
            if (count == -1) break;
            if (count == 0) {
                throw new IOException(
                    "Unexpected non-progressing input stream");
            }
            total += count;
            if (total > maxBytes) {
                throw new BodyTooLarge(
                    "HMAC request body exceeds configured limit");
            }
            sha.update(buffer, 0, count);
        }

        return sha.digest();
    }

    public static final class BodyTooLarge
            extends IOException {
        public BodyTooLarge(String message) {
            super(message);
        }
    }
}
```

If `maxBytes=65536`, the method accepts 0–65536 bytes and detects overflow on byte `65537`. In a synchronous Servlet filter, the body has been consumed, so you need a **bounded replayable request wrapper** or verified temporary spool; otherwise `@RequestBody` will see EOF. Do not pick `ContentCachingRequestWrapper` assuming the input stream resets itself: that class caches bytes already read but does not automatically replay a stream consumed by a filter.

**Do not run this blocking loop on a Netty/WebFlux event loop.** WebFlux uses `Flux<DataBuffer>`, `DataBufferUtils.join(..., limit)` for small bodies, proper release of pooled buffers, recreating the publisher downstream, or a dedicated streaming verification design. Lock down cancellation/backpressure behavior before going to production.

### 9.2. `HmacTagVerifier.java`

The verifier can avoid allocating one more large `String` by calling `Mac.update` with the prefix bytes and `Mac.doFinal` with the canonical bytes; the output remains **byte-for-byte equivalent** to the signing contract:

```java
package com.example.hmacperf;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacTagVerifier {
    private static final byte[] DOMAIN =
        "HMAC-SHA256/PERF-HMAC-V1\n"
            .getBytes(StandardCharsets.UTF_8);

    private HmacTagVerifier() {}

    // secret must be a trusted, per-credential key, not a keyId
    // header. Caller owns its secure lifecycle and cleanup.
    public static boolean matches(
            byte[] secret, byte[] canonical,
            String wireSignature)
            throws GeneralSecurityException {

        if (secret == null || secret.length != 32
                || canonical == null || wireSignature == null
                || !wireSignature.matches(
                    "v1=[A-Za-z0-9_-]{43}")) {
            return false;
        }

        String encoded = wireSignature.substring(3);
        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        if (supplied.length != 32
                || !encoded.equals(
                    Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied))) {
            return false;
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        mac.update(DOMAIN);
        byte[] expected = mac.doFinal(canonical);

        return MessageDigest.isEqual(expected, supplied);
    }

    public static String signTestFixture(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        if (secret == null || secret.length != 32) {
            throw new IllegalArgumentException(
                "Expected a 32-byte test key");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        mac.update(DOMAIN);
        byte[] tag = mac.doFinal(canonical);
        return "v1=" + Base64.getUrlEncoder()
            .withoutPadding().encodeToString(tag);
    }
}
```

**Security invariants outside this class:**

1. `secret` comes from a trusted registry selected by **one** globally unique key ID, not from user input mixed into Vault paths.
2. Credential must be `ACTIVE` or `VERIFY_ONLY` within its deadline; reject `REVOKED/PREPARED` even if raw tags match.
3. The canonicalizer must read the **exact HTTP request representation** validated by the gateway/Servlet and the finalized body digest.
4. `MessageDigest.isEqual` compares two raw 32-byte tags; grammar/decode/re-encode are strictly checked beforehand.
5. Signed timestamp is within the freshness window, followed by an **atomic nonce claim** in the shared store with TTL ≥ `T + pastWindow + margin`.
6. Only after all these conditions succeed is an `Authentication`/verified principal created; resource authorization is separate.
7. Crypto provider/registry/nonce store failures **fail closed**—never fall back to an old secret or return the expected tag.
8. Never log `secret`, `canonical`, `supplied`, `expected`, or production payment bodies.

### 9.3. Comparing Prefix Concatenation Techniques

Two equivalent approaches given the same inputs:

```java
// A: one combined array (may allocate one more buffer).
byte[] toSign = concat(domainBytes, canonicalBytes);
byte[] tagA = mac.doFinal(toSign);

// B: streaming Mac API; does not need concatenation.
mac.update(domainBytes);
byte[] tagB = mac.doFinal(canonicalBytes);
```

`tagA` and `tagB` can only be compared after `Mac` has been **re-initialized with the same key and algorithm** between calls. HMAC and `Mac` are stateful; do not call both on the same unreset instance assuming equivalence.

**Optimization B** eliminates one copy of the canonical input, though canonical bytes are usually short. Before changing the implementation, validate with benchmarks and independent known-answer vectors so prefix LF/encoding/order never change.

### 9.4. Verifying the Full Request Without Mixing Cost Categories

```text
HTTP adapter:
  - reject ambiguous framing/duplicate signed headers
  - freeze trusted method, external authority, raw URI/query
  - bound body bytes / memory
  - extract exactly one keyId/timestamp/nonce/signature

Credential policy:
  - trusted directory resolves exactly one keyId
  - ACTIVE / VERIFY_ONLY deadline / REVOKED checks
  - secret copy under controlled lifecycle

Local verification:
  - sha256(rawBody), bounded, once
  - canonicalBytes(fields, digest), once
  - HmacTagVerifier.matches(...), once
  - freshness check on SIGNED timestamp

Distributed anti-replay:
  - atomic claim (stableCredentialId, nonce)
  - TTL based on signed T+P+margin
  - fail closed on unavailable/ambiguous store result

Application:
  - trusted principal + authorities
  - resource/tenant authorization
  - durable business idempotency
```

Optimizing canonicalization does not mean optimizing every step of the pipeline. Measure only local building to know building cost; measure end-to-end to know customer-facing latency.

## 10. Why Can a Very Fast Parser Still Be Insecure?

### 10.1. First/Last Duplicate-Key Confusion

```http
X-Key-Id: merchant-a-k2
x-key-id: merchant-b-k1
```

If the gateway canonicalizer picks the first header while backend routing/controller picks the last, a signature may verify under credential A while another layer acts as B. Optimizing with `Map.putIfAbsent` or `Map.put` without seeing raw occurrences **is unsafe**. This lesson's contract rejects duplicate signed headers, and the edge must reject before proxy coalescing.

### 10.2. Cache Collisions Between Tenants/Keys

Suppose the cache key is only `rawQuery` or `X-Request-ID`:

```text
Merchant A: query=orderId=42, body=A, principal=A
Merchant B: query=orderId=42, body=B, principal=B
```

Never reuse A's canonical bytes or verified identity for B. Request IDs may be client-controlled in some systems, and even a server-issued ID **does not** prove equivalence of body/credential/nonce.

### 10.3. The Replay Store Is a Mandatory Cost in the Threat Model

A valid HMAC signature does not prevent an attacker from replaying the **same request** within the freshness window. A shared atomic nonce store adds latency, but is a requirement. It cannot be replaced by a UUID request ID or a `ThreadLocal` cache.

### 10.4. Multi-Tenant Authorization Must Not Become an HMAC Cache

Client A owning `K_A` can validly sign a request targeting tenant B. Passing HMAC still must not execute operations for tenant B. Never cache "allowed" solely by key ID: permissions across resources, tenants, and time can change. Business authorization and durable idempotency belong to separate layers.

---

## 11. Benchmarking Canonicalization with JMH Instead of a Single `System.nanoTime`

The JVM performs JIT compilation, escape analysis, GC, CPU frequency scaling, thread scheduling, and warmup. Measuring once with `System.nanoTime()` suffers from noise or dead-code elimination by the optimizer. **JMH** is OpenJDK's microbenchmark harness suited for **pure-CPU** code, providing warmup, forks, measurement, and dead-code avoidance.

However, JMH **does not capture full HTTP gateway latency**: it lacks TLS termination, HTTP parsing, body uploads, Redis RTT, Vault, Netty backpressure, or realistic application GC. Use JMH to answer narrow questions like "how long does building canonical bytes take," and use load tests/JFR/tracing for end-to-end behavior.

### 11.1. Splitting the Benchmark into Four Measurements

| Benchmark | Fixed Input | Includes | Intentionally Excludes |
| --- | --- | --- | --- |
| `bodySha256` | Raw body bytes `B`. | Body SHA-256 and digest allocation. | Query/header parsing, HMAC, and remote stores. |
| `canonicalOnly` | Parsed `Parts` + 32-byte digest. | Query sort, covered headers, `StringBuilder`, UTF-8 conversion. | Body read/hash, HMAC, network. |
| `verifyOnly` | Canonical bytes + prebuilt HMAC tag fixture. | Strict Base64URL decode, `Mac` init, HMAC, and compare. | Canonicalization/body, key lookup/nonce. |
| `fullLocalProof` | Body + parts + tag fixture. | SHA-256, canonicalization, tag verification. | HTTP/gateway/credential/replay I/O and authorization. |

Thus, if `canonicalOnly` is slow while `verifyOnly` is fast, optimizing JCA `Mac` targets the wrong spot. If `fullLocalProof` grows with `B`, investigate SHA, copies, and body ingestion. If HTTP p99 remains large while all four microbenchmarks are small, move to remote stores/network/queues.

### 11.2. `CanonicalizationBenchmark.java`

Example for JMH (requires `jmh-core` and `jmh-generator-annprocess` dependencies in a dedicated benchmark module). This code **was not executed** when writing this lesson.

```java
package com.example.hmacperf;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Fork(2)
@State(Scope.Thread)
public class CanonicalizationBenchmark {
    @Param({"0", "512", "8192", "65536"})
    public int bodyBytes;

    private byte[] rawBody;
    private byte[] bodyDigest;
    private byte[] canonical;
    private byte[] key;
    private String signature;
    private StrictCanonicalizer.Parts fields;

    @Setup(Level.Trial)
    public void setup() throws Exception {
        rawBody = new byte[bodyBytes];
        Arrays.fill(rawBody, (byte) 'x');
        bodyDigest = MessageDigest.getInstance("SHA-256")
            .digest(rawBody);
        key = new byte[32];
        Arrays.fill(key, (byte) 0x6a);

        fields = new StrictCanonicalizer.Parts(
            "POST", "api.example.test",
            "/v1/tenants/merchant-a/payments",
            "orderId=42&currency=VND",
            List.of(
                new StrictCanonicalizer.Field(
                    "X-Key-Id", "merchant-a-k2"),
                new StrictCanonicalizer.Field(
                    "Content-Type", "application/json"),
                new StrictCanonicalizer.Field(
                    "X-Timestamp", "1767225600"),
                new StrictCanonicalizer.Field(
                    "Idempotency-Key", "pay-order-42"),
                new StrictCanonicalizer.Field(
                    "X-Nonce",
                    "87a3d56ea72d40af89f5b68cb3e831d4")));

        canonical = StrictCanonicalizer.build(
            fields, bodyDigest);
        signature = HmacTagVerifier.signTestFixture(
            key, canonical);
    }

    @Benchmark
    public byte[] bodySha256() throws Exception {
        return MessageDigest.getInstance("SHA-256")
            .digest(rawBody);
    }

    @Benchmark
    public byte[] canonicalOnly() {
        return StrictCanonicalizer.build(
            fields, bodyDigest);
    }

    @Benchmark
    public boolean verifyOnly() throws Exception {
        return HmacTagVerifier.matches(
            key, canonical, signature);
    }

    @Benchmark
    public boolean fullLocalProof() throws Exception {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(rawBody);
        byte[] bytes = StrictCanonicalizer.build(
            fields, digest);
        return HmacTagVerifier.matches(
            key, bytes, signature);
    }
}
```

**How to interpret results when actually run:**

- `canonicalOnly` is virtually independent of `bodyBytes` because it uses a precomputed digest. If it varies strongly with body size in JMH, check your benchmark setup/measurement noise.
- `bodySha256` and `fullLocalProof` typically scale with body size in bytes; the actual curve can reflect hardware/JIT effects.
- `verifyOnly` checks the full 32-byte tag, without an invalid shorter signature or cache bypass.
- `fullLocalProof` **is not HTTP server throughput**, because payloads sit in memory, are not deserialized/replayed, and do not traverse the network.
- Add benchmarks for `q=0,1,8,32` and `h=5,32,64` to see parameter/field count costs; adjust `@Param` only inside the benchmark module while keeping the canonical byte contract intact.
- `@State(Scope.Thread)` creates per-benchmark-thread state; do not share a mutable `Mac` across threads.

### 11.3. Why Benchmark Negative Cases Too?

Invalid requests also consume CPU. If HMAC mismatches dominate traffic, the API can suffer DoS via signed-looking bodies and random key IDs.

Benchmark separately:

- Missing signature/rejected grammar **before lookup/crypto**.
- Unknown key ID (registry lookup/caching behavior).
- Body at limit with wrong tag (SHA+HMAC still execute).
- Stale timestamp and nonce replay (avoid claiming on invalid HMAC).
- Duplicate signed headers (reject before sorting).
- Worst-case `q=32`, header count=64.
- Credential store cache hit vs miss (measure in integration tests, **not** by having JMH call a remote Vault).
- `verifyOnly` with a wrong 32-byte tag to ensure negative paths do not accidentally fast-succeed or cache.

Negative-path optimizations must not expose secrets/state via error messages or exploitable timing oracles. Return a generic authn rejection; enforce rate limits and resource caps at ingress.

### 11.4. Benchmarking Mistakes

- Comparing a cold request against a warm request and claiming an x% speedup.
- Reading files or hitting the network inside JMH without isolating I/O.
- Using `@Benchmark public void test(){ compute(); }` and letting the JIT eliminate unused results.
- Changing protocol rules or skipping validations in the "optimized" variant while calling it an equivalent benchmark.
- Benchmarking `StringBuilder` in isolation and concluding HTTP HMAC p99 latency dropped.
- Running JMH on a busy/thermally unstable machine, under CPU throttling, or with too few forks.
- Omitting JVM/JDK flags, GC, CPU, data shapes, `q`/`h`/`B` distributions, and confidence intervals.
- Summing microbenchmark `p99` values to get overall request `p99`: **statistically invalid**.

## 12. Production Measurement: Java Flight Recorder, Metrics, and Traces

### 12.1. Breaking Down Latency by Phase

Recommended timers/histograms by phase, with bounded labels containing no secrets:

| Phase | Meaning | Valid Metric Labels |
| --- | --- | --- |
| `ingress_body_receive` | Waiting for full HTTP body arrival or timeout. | `route_template`, `size_bucket`. |
| `hmac_metadata_parse` | Target/query/header grammar validation, duplicate checks. | `route_template`, `outcome` category. |
| `credential_lookup` | Trusted registry/cache query, key state check. | `dependency_type`, `cache_hit` boolean, `outcome`. |
| `body_sha256` | Computing raw-body hash, **excluding** network receive if separable. | `body_size_bucket`. |
| `canonical_build` | Sorting query, canonicalizing headers, UTF-8 encoding. | `query_count_bucket`, `route_template`. |
| `hmac_crypto` | JCA MAC init/update/doFinal, strict tag decode/compare. | `algorithm/version`, `outcome` category. |
| `nonce_claim` | Shared atomic replay decision, including RTT. | `backend_type`, `outcome`, `region` (bounded). |
| `authorization` | Action/resource/tenant policy. | `route_template`, `decision`. |
| `business_idempotency` | Durable reservation/result retrieval. | `operation_class`, `state`. |
| `request_total` | Time from ingress to response/abort. | `route_template`, `status_class`. |

**Never put** `request_id`, full `keyId`, nonce, raw tenant header, raw URI/query, or signature into Prometheus/OTel aggregate metric labels. They cause high cardinality, privacy leaks, and monitoring DoS. Keep request IDs in RBAC-protected logs/traces with retention limits.

### 12.2. Monotonic Time in Synchronous Java

```java
long start = System.nanoTime();
try {
    byte[] canonical = StrictCanonicalizer.build(
        parts, bodySha256);
    // Forward canonical only to the verifier.
} finally {
    long durationNanos = System.nanoTime() - start;
    // Record in a low-cardinality histogram.
    // Never log the canonical bytes or shared secret.
}
```

This is **measuring a phase**, not a JMH benchmark. Recording every phase on every request carries overhead; choose an appropriate instrumentation/sampling policy and measure its own cost. Use `System.nanoTime()` for elapsed time and `Clock/Instant` for signed timestamp freshness and audit wall time; never treat the client's signed timestamp as a latency measurement source.

### 12.3. JFR and GC/Allocations

Java Flight Recorder is useful for observing:

- Java object allocation rate and allocation hot spots.
- GC events, pause times, and heap pressure.
- CPU samples and hot methods (URL decoding, regex, `StringBuilder`, JSON parsing, `MessageDigest`).
- Thread scheduling, blocked/waiting events, socket I/O.
- Lock contention in credential caches or local replay adapters.
- JVM/JIT behavior and safepoints under load.

Compare before/after changes **on the same workload** with recorded request mix, JDK/vendor, GC, instance CPU/memory, gateway config, dependency RTT, and security policy. Do not claim a speedup solely because "allocations decreased" if throughput/p99 and error rates did not improve.

### 12.4. CPU Profile ≠ Wall-Clock Profile

If the `nonce_claim` span takes high wall time but little CPU, Redis RTT/queueing may be the culprit. If a CPU flamegraph shows heavy `java.util.regex.Pattern` usage, precompiled patterns or a scanning parser may be worth testing. If `String.getBytes` dominates allocations, direct UTF-8 byte serialization can help while preserving identical canonical bytes.

### 12.5. Tail Latency and Queueing

When serving capacity nears saturation, small extra canonicalization CPU can drive **nonlinear** increases in queueing and p99. Conversely, shaving time off a local function may not reduce end-to-end p99 if a remote store is the bottleneck.

Set targets by request mix:

```text
p50/p95/p99 end-to-end (valid / invalid classes)
authn_local_cpu distribution
body_size / query_count / header_count histograms
credential lookup latency + cache-hit rate
shared nonce claim RTT and error rate
GC allocation rate, pause distribution
concurrency/in-flight buffered bytes
throughput and rejection/timeout rates
```

Do not use average `avg` in place of p99 for SLOs, nor optimize p99 at the expense of accuracy/availability/DoS safety.

## 13. Hypothesis-Driven Optimization Experiment Plan

### 13.1. Baseline → Change → Verify

```mermaid
flowchart TD
    A["Freeze canonical protocol + golden vectors"] --> B["Measure baseline with realistic workloads"]
    B --> C{"Where is the bottleneck?"}
    C -->|Query/header allocations| D["Bound + single scan + fixed covered fields"]
    C -->|Body/GC| E["Raw-body hash once + bounded replay/spool"]
    C -->|Credential/nonce RTT| F["Pool/async/caching per revoke/consistency"]
    C -->|Not local canonicalization| G["Do not micro-optimize the wrong target"]
    D --> H["Diff canonical bytes & security regression"]
    E --> H
    F --> H
    G --> H
    H --> I["A/B canary: p50/p95/p99 + security failures"]
    I --> J{"Byte-equivalent and SLO improved?"}
    J -->|Yes| K["Rollout and monitor"]
    J -->|No| L["Rollback or continue investigation"]
```

### 13.2. Experiment Hypothesis Table

| Hypothesis | Change to Test | Metrics to Observe | Invariant That Must Not Break |
| --- | --- | --- | --- |
| High `String.split` allocations | Bounded index scan. | `canonical_build` CPU/alloc/op, p99. | Duplicate/query byte rules unchanged. |
| Sorting all HTTP headers is costly | Fixed sorted covered names. | Headers normalization CPU/alloc. | Exact signed fields, duplicate rejection. |
| JSON reserialization is wasteful | Hash raw body bytes directly. | Body CPU, GC, signature success rates. | Body integrity and downstream byte match. |
| Multiple body copies | Bounded buffer/spool, reuse immutable bytes per request. | Peak memory, allocations, p99. | No forward before verify, no released-buffer reuse. |
| Repeated SHA-256 across filter layers | Compute once per immutable request snapshot. | `body_sha256` count/request, CPU. | Digest over the **same raw body**. |
| Repeated UTF-8 encoding | Single canonical builder, single conversion. | Allocations, CPU. | Canonical LF, exact covered values. |
| JCA initialization dominates profile | Benchmark alternative init strategy. | `hmac_crypto` allocations/latency. | No shared mutable `Mac` races/secret leakage. |
| High Vault cache misses | Bounded credential cache with revision/fencing. | Lookup p99, cache hit, revocation lag. | REVOKED rejected within SLA. |
| High Redis RTT/lock contention | Tune pool/replicas/partitioning **with atomic consistency**. | Nonce RTT, claim contention/failures. | One credential+nonce accepted at most once. |
| Logging allocates many Strings | Structured fixed fields, avoid raw bytes. | Allocation and logging latency. | Request ID/audit coverage; no secret leakage. |

### 13.3. When Is an Optimization Result Accepted?

A performance change **passes** only when all conditions hold simultaneously:

- Byte-for-byte canonical output and signature verification semantics are **unchanged** for all contract-accepted inputs.
- All ambiguous/duplicate/oversized inputs are rejected as before or more strictly per published policy.
- Key state, rotation, replay, and authorization regressions all pass.
- Under the same workload, there is a statistically meaningful improvement in the target metric/phase.
- No abnormal rise in GC pressure, error rates, timeouts/503, memory, or out-of-order downstream effects.
- No significant side channel introduced via logs/errors/timing/key enumeration.
- Clear rollback and canary monitoring exist.

**An optimization that changes byte output must be treated as a protocol migration**, no longer a "behavior-preserving refactor."

---

## 14. Gateway, Servlet, WebFlux, and Memory Pressure

### 14.1. Measure Memory by Concurrency, Not Only Allocation/Op

If the gateway must buffer raw bodies to verify before forwarding, actual cost includes transport buffers, copy to a bounded body store, SHA-256 digest, canonical request, HMAC, and downstream replay. Optimizing `MessageDigest.update` alone will not reduce in-flight body bytes if the system still holds multiple copies.

```text
HTTP ingress body
  -> pooled transport buffer
  -> bounded immutable body snapshot / spool
  -> SHA-256 once
  -> HMAC verification + nonce claim
  -> forward/replay exact verified bytes
  -> JSON parse after authentication
```

Set body limits, total buffered bytes/concurrent requests, timeouts, and backpressure. With a 64 KiB body and 5,000 in-flight requests, one raw-byte copy is already about **327.68 MB (312.5 MiB)**; 3–4 copies multiply that accordingly, excluding other overhead.

### 14.2. Servlet MVC: Controller Must Re-Read the Exact Body

If `OncePerRequestFilter` has read `HttpServletRequest.getInputStream()`, the controller's `@RequestBody` may hit EOF. Use a bounded replayable wrapper for `getInputStream`/`getReader` that replays the same bytes, or a verified spool. `ContentCachingRequestWrapper` **does not automatically reset the input stream** once consumed by a filter.

For Servlet async/`ReadListener`, multipart, or streaming uploads, a simple synchronous wrapper is insufficient. Measure body buffer lifecycle and ensure business logic does not execute before HMAC, timestamp, nonce, and authorization.

### 14.3. WebFlux Gateway: Pooled Buffers and Event Loop

- Use `DataBufferUtils.join(publisher, maxByteCount)` for bounded aggregation on small payloads; release pooled buffers after copying/consuming.
- `ServerHttpRequestDecorator.getBody()` needs a publisher that replays verified bytes; never reuse a released `DataBuffer` across subscribers.
- Do not block the Netty event loop with synchronous JDBC/Vault/Redis calls; use reactive drivers or a bounded scheduler with backpressure.
- Check `GlobalFilter` ordering relative to rewrite filters against a real gateway. If the verifier sees the original path/authority, the backend still needs an authenticated assertion to trust the original target.
- Client-supplied `Forwarded`/`X-Verified-*` headers are not provenance. Strip them at ingress; never assign a principal from raw headers.
- Have one authoritative nonce claim point: if the gateway claims it, the backend verifies the internal assertion without re-claiming.

### 14.4. Client SDK Must Sign After the Request Is "Frozen"

```text
Business DTO
  -> JSON serialize ONCE
  -> finalize method/URI/query/covered headers
  -> SHA256(EXACT serialized body) ONCE
  -> canonicalize ONCE
  -> HMAC sign ONCE
  -> send unchanged request representation
```

If an HTTP interceptor automatically adds `Content-Type`, gzips the body, reorders/encodes the query, or modifies `Host` **after signing**, signatures can mismatch. Do not fix this by dropping those fields from HMAC: fix the signing contract/trust boundary or freeze the send-ready representation.

### 14.5. Throughput, CPU, and p99 Are Distinct Quantities

| Metric | Meaning |
| --- | --- |
| CPU time per request | How much CPU does canonicalization actually use? |
| Wall p50/p95/p99 | Is time spent in parser, queue, remote lookup, body receive, or business logic? |
| Allocated bytes/request | Are excessive Strings/maps/body copies being created? |
| Peak in-flight memory | How many payload bytes stay live concurrently? |
| GC pause/allocation rate | Does allocation overhead drive tail latency? |
| Credential lookup cache miss | Is Vault/DB RTT dominating? |
| Shared nonce claim RTT/errors | Does the store have adequate capacity and atomic consistency? |
| Security acceptance criteria | Are there any false accepts, replays, revoked keys, or cross-tenant bypasses? |

An improvement in JMH's `canonicalOnly` **does not** prove HTTP p99 or production throughput improved proportionally; only canary/load tests combined with security regressions prove that.

---

## 15. Canonicalization, Performance, and Security Test Matrix (90 Scenarios)

This matrix combines **golden-byte tests**, JMH/JFR, HTTP/gateway integration, and multi-node/chaos tests. Every test must verify **exact signing bytes + exact security decision**, not merely microsecond timings. Outcomes depend on `PERF-HMAC-V1` or the finalized production contract.

### 15.1. Method, URI, Query, Headers, and Body (1–45)

| # | Scenario | Expected Outcome |
| --- | --- | --- |
| 1 | `POST` with valid method/authority/path. | Canonical bytes match golden fixture. |
| 2 | Change `POST` to `PUT` after signing. | Reject; do not normalize case to "save" signature. |
| 3 | Send lowercase method `post`. | Reject per contract. |
| 4 | Valid external authority `api.example.test`. | Trust authority only from ingress boundary. |
| 5 | Gateway rewrites `Host` to internal backend Host. | Verify over original target or trusted metadata; do not drop authority signing. |
| 6 | Caller sends spoofed `X-Forwarded-Host`. | Must not override trusted external signing authority. |
| 7 | Valid lowercase ASCII tenant path. | Strict match; no decode/re-encode. |
| 8 | Path contains trailing slash. | Reject/route deny; do not bypass HMAC. |
| 9 | Path contains `..` or dot segments. | Reject ambiguity. |
| 10 | Path contains `%2F` encoded slash. | Reject per strict ASCII literal contract. |
| 11 | Path contains percent-encoded `%41`. | Reject percent escapes in this demo contract. |
| 12 | Path contains Unicode slug/homoglyph. | Reject; never normalize into another tenant. |
| 13 | Query `orderId=42&currency=VND`. | Sort to `currency=VND&orderId=42`. |
| 14 | Query already in canonical order. | Produces identical bytes to case 13. |
| 15 | Single query pair. | Parsed cleanly, no extra delimiters. |
| 16 | Empty query. | Empty canonical line; business route policy checks further. |
| 17 | Duplicate query key `a=1&a=2`. | Reject before map overwrite. |
| 18 | Query `a=1&&b=2`. | Reject empty component. |
| 19 | Query `a=1&`. | Reject trailing delimiter. |
| 20 | Query `=1`. | Reject empty key. |
| 21 | Query pair with two `=` signs. | Reject ambiguity. |
| 22 | Query with `%` percent escape. | Reject per demo contract. |
| 23 | Query with `+`, space, or tab. | Reject; do not guess plus-as-space. |
| 24 | Query with Unicode and multi-byte UTF-8 chars. | Reject per ASCII contract; no char/byte confusion. |
| 25 | 32 valid query pairs. | Bounded sort, deterministic canonical bytes. |
| 26 | 33 query pairs. | Reject before sorting/large materialization. |
| 27 | Query value of 256 ASCII chars. | Boundary accept if total query is within limit. |
| 28 | Query value of 257 chars. | Reject. |
| 29 | Query longer than 4096 chars. | Reject before unbounded allocation/sort. |
| 30 | Mixed-case header field names. | Lowercase names, identical canonical bytes. |
| 31 | Exactly five valid covered fields. | Fixed output order, no whole-header sorting. |
| 32 | Extra unsigned innocuous header. | Covered bytes unchanged; ingress cap still enforced. |
| 33 | 64 total HTTP header occurrences. | Bounded scan, do not sort all headers. |
| 34 | 65 total headers. | Reject per demo cap. |
| 35 | Duplicate `X-Key-Id` with differing case. | Reject, no first/last selection. |
| 36 | Duplicate `X-Signature` at ingress. | Reject before coalescing, even though signature is not in covered headers. |
| 37 | Duplicate `X-Nonce` or `X-Timestamp`. | Reject before replay state mutation. |
| 38 | Duplicate `Idempotency-Key`. | Reject business namespace confusion. |
| 39 | Header value containing CRLF/control chars. | Reject, no log injection. |
| 40 | Header value with leading/trailing spaces. | Reject per exact-value contract. |
| 41 | `Content-Type` altered after signing. | Signature mismatch; do not drop covered field. |
| 42 | Empty raw body. | Exact SHA-256 of empty bytes; business schema may still reject. |
| 43 | 512-byte body. | Exact digest, size bucket for benchmark. |
| 44 | 8 KiB body. | Exact digest, benchmark body-size scaling. |
| 45 | Body of exactly 64 KiB. | Bounded hash passes; remaining checks still apply. |

| 46 | Body 64 KiB+1. | 413, never forwarded to business logic. |
| 47 | Missing `Content-Length` with over-limit body. | Bounded stream reader still detects 413. |
| 48 | `Content-Length` conflicts with actual framing. | Edge rejects per HTTP framing policy. |
| 49 | Modify JSON whitespace after signing. | Raw-body SHA-256 mismatch. |
| 50 | Reorder JSON fields after signing. | Raw-byte digest mismatch. |
| 51 | Change numeric representation/Unicode escaping. | Raw digest mismatch or explicit representation policy. |
| 52 | Gateway gzips/decompresses outside contract. | Reject/mismatch; never silently accept. |
| 53 | Two filters re-hash the body. | Profiling detects redundant SHA/copies; one digest per immutable request. |
| 54 | Filter consumes body, controller reads EOF. | Regression test fails; replay wrapper needed. |
| 55 | `ContentCachingRequestWrapper` used as auto-reset stream. | Detect missing downstream bytes, fix wrapper. |
| 56 | WebFlux pooled `DataBuffer` not released. | Resource leak test fails; release properly across lifecycle. |
| 57 | WebFlux publisher subscribed multiple times. | Publisher yields fresh buffer; never reuses released data. |
| 58 | 5,000 concurrent requests with large bodies. | Bounded memory/concurrency/backpressure, no OOM. |
| 59 | Slow clients/partial uploads. | Timeouts, quotas, and cancellation cleanup. |
| 60 | Client disconnects while hashing body. | No authenticated principal created and no stale buffer retained. |
| 61 | Full 32-byte HMAC tag, 43 Base64URL chars. | Strict decode/re-encode and byte comparison. |
| 62 | Signature with `=` padding or `+`/`/`. | Reject noncanonical signature encoding. |
| 63 | Valid HMAC-SHA256 over canonical bytes. | Tag matches; key state/time/nonce/authz checks still run. |
| 64 | Tag off by one byte despite valid grammar. | Reject; do not skip full-tag compare for speed. |
| 65 | Key ID altered after signing. | Reject; never trial-and-error all secrets. |
| 66 | `PREPARED` credential with valid tag. | Reject per lifecycle policy. |
| 67 | `VERIFY_ONLY` credential within overlap deadline. | Verify per key rotation policy. |
| 68 | Expired `VERIFY_ONLY` credential. | Reject; never use stale key cache. |
| 69 | `REVOKED` credential while secret remains cached. | Reject; revoked state is authoritative. |
| 70 | Credential directory/Vault cache miss or timeout. | Measure RTT; fail closed 503 when unable to verify. |
| 71 | Stale timestamp with valid signature. | Reject freshness; do not claim nonce. |
| 72 | Future timestamp outside acceptance window. | Reject freshness. |
| 73 | Nonce modified after signing. | HMAC mismatch; do not write replay store. |
| 74 | Repeat identical signed request. | Shared atomic replay store rejects second attempt. |
| 75 | Two gateway nodes claim the same nonce concurrently. | At most one accepted in authoritative store. |
| 76 | Wrong nonce TTL `now+P` for early-arriving request. | Test catches premature expiration; use `T+P+margin`. |
| 77 | Replay store timeout/partition. | 503/fail closed; no local-map fallback. |
| 78 | Gateway and backend both claim external nonce. | Test catches false replay; pick one authority. |
| 79 | Key rotation `k1→k2` between business retries. | New timestamp/nonce/tag; stable principal/idem scope. |
| 80 | Retry same `Idempotency-Key` with changed amount. | 409 fingerprint conflict, no side effect. |
| 81 | Tenant A key validly signs target for tenant B. | HMAC may pass, resource authorization denies. |
| 82 | JMH `canonicalOnly` across body sizes 0/512/8192/65536. | Canonical phase uses precomputed digest, isolating body cost. |
| 83 | JMH `bodySha256` across body sizes. | Measure scaling; do not infer HTTP p99 from microbenchmark. |
| 84 | Baseline parser vs optimized parser. | Golden bytes + rejection semantics identical. |
| 85 | Query counts 1/8/32 with fixed total bytes. | Separate sorting/allocation cost from raw byte count. |
| 86 | Header counts 5/32/64 with fixed covered fields. | Measure scan cost; avoid sorting all headers. |
| 87 | CPU profile shows high regex/`getBytes` allocations. | Test precompiled/byte-output with golden tests. |
| 88 | HTTP p99 rises when Redis claim RTT rises. | Traces identify remote bottleneck; avoid misdirected JCA tuning. |
| 89 | Metrics have `request_id`/nonce/full `keyId` labels. | Cardinality audit fails; switch to bounded labels. |
| 90 | Upgrade JVM/Spring Security/gateway. | Golden bytes, replay, authorization, and latency tests all pass. |

### 15.2. Security Assertions Matter More Than HTTP Status

```text
invalid HMAC    -> 401, nonce claims=0, payments=0
stale timestamp -> reject, payments=0
same nonce      -> replay reject, no second payment
REVOKED key     -> reject despite mathematically correct tag
nonce store down -> 503, fail closed, payments=0
tenant A signs for B -> authentication may pass,
                       authorization denies, payments=0
valid first attempt -> one durable business operation
valid retry new nonce + same Idempotency-Key -> same operation
```

A change passes only when **all acceptance/rejection behaviors are correct** and a measurable, repeatable performance benefit is achieved. Never accept false positives to shave microseconds.

### 15.3. Worst-Case Performance Tests

- Queries with many pairs and few total bytes, and queries with few pairs and long values: separate `q` vs `Q` complexity.
- 64 headers with only 5 covered: measure scan/allocations and memory caps.
- Invalid signatures on bodies up to 64 KiB, high-rate unknown key IDs: test CPU quotas prior to authentication.
- Long malformed Base64URL, duplicate security headers, and percent-encoded paths: fast bounded rejection.
- 5,000 concurrent small-body requests, slow clients, cancellations, and partial body streams.
- Credential cache churn when callers send random key IDs: no unbounded cache entries.
- Vault outages/Redis latency spikes while many legitimate requests are waiting.
- Concurrent key rotation/revocation load test: never accept revoked keys from stale cache.
- HTTP/1.1/HTTP/2 proxy rewrites/field coalescing: byte equivalence or exact rejection.
- Logging/tracing pipeline overload: never log raw secrets/tags/bodies, never use high-cardinality labels.

---

## 16. Runbook When HMAC Authentication Cost Rises

### 16.1. Investigating p99 After a Gateway Release

```text
1. Separate success, invalid signature, stale, replay,
   revoked key, store unavailable, and authz denied.
2. Compare end-to-end p50/p95/p99 and phase metrics.
3. Inspect JFR/GC CPU samples, allocations, and heap pressure.
4. Compare body size, query count, and header count distributions.
5. Check external authority/path/query before and after rewrites.
6. Diff against independent public golden canonical bytes/SDK fixtures.
7. Inspect Redis/SQL atomic nonce claim p99, timeouts/partitions.
8. Inspect credential registry/Vault RTT, key state/cache revision.
9. Check HTTP/1.1, HTTP/2, duplicate headers, content coding.
10. Canary rollback if a security or latency regression appears.
11. Never drop signed body/path, disable nonces, or fail open.
12. Roll out only when byte-equivalence and security tests PASS.
```

### 16.2. Symptom Table

| Symptom | Hypothesis to Measure | Appropriate Remediation |
| --- | --- | --- |
| High CPU with large `q` | Repeated split/sort/regex allocations. | Bounded scan + single sort, preserving exact query rules. |
| Heavy GC on large POST bodies | JSON reserialization, body copies. | Single raw SHA, bounded replay/spool. |
| High HTTP p99 despite low CPU | Redis/Vault RTT, connection pools, queueing. | Optimize dependency path without skipping verification. |
| Gateway update spikes 401 | Original target/header/body was rewritten. | Fix trust boundary and canonical fixtures. |
| High cache hit yet `REVOKED` key still accepted | Stale state/revision. | Invalidation/fencing aligned with revoke SLA. |
| Replays still pass across two pods | Local maps/eventual write conflict. | Shared atomic nonce store, multi-node tests. |
| Better JMH yet p99 unchanged | Canonicalization is not the bottleneck. | Stop micro-optimizing; measure the critical path. |
| Overloaded logs and high metric cardinality | Raw IDs/body/signature in labels/events. | Bounded labels, protected structured audits. |

**Do not confuse 403 with 401:** valid HMAC where the principal lacks resource/tenant permissions is an authorization denial, not broken canonicalization. **Do not confuse 503 with an optimization opportunity:** if the nonce store cannot decide safely, failing closed is right.

## 17. Secure Implementation Checklist

### Signing Contract and Parser

- [ ] Freeze method, external authority, raw path, query, covered headers, body representation, and protocol version.
- [ ] Maintain independent golden vectors, not merely signer/tester sharing the same canonicalizer.
- [ ] Bound URI/query/header/body before sorting and large allocations.
- [ ] Reject duplicate security fields at the edge before proxy coalescing.
- [ ] Enforce explicit Unicode/UTF-8/percent-encoding/delimiter grammar.
- [ ] Do not confuse query canonicalization with backend parser semantics.
- [ ] Never change covered fields/canonical bytes during a "performance refactor."

### Java, Body, and Concurrency

- [ ] One raw-body SHA-256 digest per immutable request snapshot.
- [ ] Bounded input/body buffering, exact downstream replay.
- [ ] Servlet wrapper replays body after HMAC; do not treat `ContentCachingRequestWrapper` as auto-reset.
- [ ] WebFlux properly releases pooled `DataBuffer`s and never blocks the Netty event loop.
- [ ] `StringBuilder`/UTF-8 serialization covered by golden byte tests.
- [ ] Never share mutable `Mac` across threads; never retain stale credential secrets in `ThreadLocal`.
- [ ] Concurrency/memory/GC/CPU quotas load-tested with malicious traffic.

### Credential, Replay, and Authorization

- [ ] `keyId` selects exactly one trusted credential/secret/state/revision.
- [ ] `PREPARED`/`REVOKED` never verify; `VERIFY_ONLY` enforces deadline.
- [ ] Credential cache enforces revocation consistency without resurrecting old keys.
- [ ] Full 32-byte HmacSHA256 tag, strict unpadded Base64URL, raw byte comparison.
- [ ] Timestamp/nonce are signed and freshness window tested at boundaries.
- [ ] Atomic nonce claim after proof/freshness, TTL ≥ `T+P+margin`.
- [ ] Never fail open on registry/nonce store outages.
- [ ] Tenant/action/resource authorization and business idempotency are separate layers.
- [ ] Retries use a fresh nonce while keeping `Idempotency-Key` and business intent.

### Measurement and Rollout

- [ ] JMH isolates `bodySha256`, `canonicalOnly`, `verifyOnly`, `fullLocalProof`.
- [ ] JFR/GC and production traces distinguish CPU, memory, remote RTT, and queueing.
- [ ] Baseline recorded on identical JDK/CPU/GC/request mix/concurrency before changes.
- [ ] Never put request ID/full `keyId`/nonce/signature into metric labels.
- [ ] Compare p50/p95/p99, allocations, throughput, error/replay/503 rates.
- [ ] Test gateway HTTP/1.1/HTTP/2, Host/path/body rewrites, mixed-case headers.
- [ ] Load + key rotation/revoke + nonce store outage negative regressions executed.
- [ ] Canary rollback and production incident runbook in place.
- [ ] Never log raw payment bodies, shared secrets, expected tags, or Vault tokens.

---

## 18. Practice Exercises

### Exercise A — Cost Breakdown of an HMAC Request

A request has a 4-byte method, 48-byte path, 120-byte/8-pair query, 240-byte/5-field covered headers, and an 8 KiB body. Write the expression in terms of `M,P,Q,q,H,h,B,C`.

**Task:** Identify which steps are `O(B)`, `O(q log q)`, `O(C)` and which depend on network RTT. Do not infer microseconds from Big-O.

**Success criteria:** Model separates body digest, canonical build, HMAC primitive, credential lookup, and nonce claim, while identifying memory allocations/copies.

### Exercise B — Canonical Query Golden Vectors

Write unit tests for `StrictCanonicalizer.canonicalQuery` with `orderId=42&currency=VND`, already-sorted input, 32 pairs, duplicate keys, trailing `&`, Unicode, percent-encoding, and multiple `=` signs.

**Success criteria:** Accepted inputs produce the **exact same canonical UTF-8 bytes** as independent fixtures; malformed inputs are rejected in a controlled manner.

### Exercise C — Swapping the Parser Without Changing the Protocol

Try replacing `ArrayList`/`HashSet` with fixed-size structures or precompiled patterns without altering duplicate/query/header grammar rules.

**Success criteria:** Golden vectors, property-based tests, and negative cases yield identical results; report benchmark improvements only from real JMH/JFR runs, not inferred from shorter code.

### Exercise D — Raw Body SHA-256 and Replay Wrapper

Build a Servlet HMAC filter that reads a bounded body, computes SHA-256 over raw bytes, and lets a `@RequestBody byte[]` controller read the same bytes. Send bodies with Unicode, whitespace, trailing LF, empty body, 64 KiB, and 64 KiB+1.

**Success criteria:** Controller receives the exact verified bytes, 64 KiB+1 yields 413, no sensitive payloads are logged, and nonces are not claimed for invalid bodies.

### Exercise E — Four-Phase JMH Isolation

Write JMH `@Benchmark` methods for body digest, canonical only, verify only, and full-local path; `@Param` body 0/512/8192/65536 bytes, query count 1/8/32, and header count 5/32/64.

**Success criteria:** Results report JDK/CPU/GC/forks/warmup/time and allocation/op; no network RTT mixed into microbenchmarks, and no performance claims before running.

### Exercise F — Identifying the p99 Bottleneck

Stand up a mock credential directory and shared replay store with controllable latency, and compare request traces when increasing body size versus increasing nonce-store RTT.

**Success criteria:** Separate local CPU/allocations from remote wall latency; do not estimate total p99 by summing component p99s.

### Exercise G — Gateway Rewrite Boundary

The client signs public authority `api.example.test` and path `/v1/tenants/A/payments`. The gateway rewrites path/Host to an internal target. Try two designs: verifying at the gateway and verifying at the backend with authenticated original target metadata.

**Success criteria:** Never drop target signing to "fix 401"; the backend accepts identity assertions/trusted original targets only from an authenticated gateway.

### Exercise H — Replay TTL and Key Rotation Under Load

Simulate signed timestamp `T`, acceptance windows `P=F=300`, early arrival `N=T-F`, and `k1→k2` rotation between retries. Test two gateway instances claiming the same nonce concurrently.

**Success criteria:** TTL ≥ `T+P+margin`, one nonce claim accepted, `REVOKED` key rejected, retry uses a fresh nonce and stable `Idempotency-Key`.

### Exercise I — Spotting a Cache Optimization Bug

Implement an experimental cache keyed solely by `X-Key-Id` or request ID, then simulate two tenants and two different bodies; demonstrate the security/memory bug.

**Success criteria:** Identify cross-request confusion/memory DoS; reuse only immutable per-request intermediate state, and never cache authenticated success in place of nonces.

### Exercise J — WebFlux Bounded Body and Netty

Write a gateway `GlobalFilter` using `DataBufferUtils.join(..., limit)`, `ServerHttpRequestDecorator`, and reactive credential/nonce clients. Run a load test with slow clients and concurrent POSTs.

**Success criteria:** Never block the event loop, release pooled buffers, no forwarding before verification, preserve original signing bytes, and bound in-flight memory.

### Exercise K — Negative Performance Tests

Generate traffic with invalid signatures, unknown key IDs, duplicate signed headers, oversized bodies, malformed Base64URL, and random query keys.

**Success criteria:** Resources remain bounded, rate limits engage, no business side effects occur, and error responses do not reveal credential existence/expected tags.

### Exercise L — Optimization with Canary and Rollback

Plan replacing `StringBuilder` with direct byte serialization or swapping the query parser. Pair with independent golden vectors, JMH, JFR, p99 SLO, error/replay/authorization metrics, and canary rollback.

**Success criteria:** Roll out only when canonical bytes/negative behavior are **unchanged**, latency genuinely improves, and security invariants pass.

---

## 19. Self-Check Questions

**Q1.** How does canonicalization differ from the HMAC primitive?

*Answer:* Canonicalization builds deterministic bytes from HTTP method, target, headers/body digest; HMAC-SHA256 uses a secret to compute a tag over those bytes. Wrong canonicalization can make HMAC mathematically valid while checking the wrong request semantics.

**Q2.** Why can't you inspect HTTP p99 and blame all of it on `HmacSHA256`?

*Answer:* p99 includes HTTP body receive, parsing, allocations/GC, credential/Vault lookup, nonce-store RTT, authorization, business logic, and queueing. Separate phases must be measured.

**Q3.** What is the complexity of query sorting with `q` parameters?

*Answer:* `O(Q)` scan over bytes and `O(q log q)` sort using string comparisons; real cost also depends on key lengths, allocations, and bounds.

**Q4.** Does `O(n)` mean an implementation cannot cause CPU DoS?

*Answer:* No. If input `n` is unbounded, even linear work can consume huge resources, alongside memory copies, GC, and network cost. Early limits are essential.

**Q5.** Why shouldn't `String.split("&")` be used unconditionally?

*Answer:* It can allocate many Strings/array entries and incur regex overhead. For untrusted queries, a bounded single scan rejects count/size early, though any optimization must preserve grammar.

**Q6.** Should duplicate query keys be dropped to reduce parsing cost?

*Answer:* No. If signer, gateway, and backend choose first/last differently, signature confusion results. Reject them or define explicit canonical rules with tests.

**Q7.** Can header names and values be normalized identically?

*Answer:* No. HTTP header **names** are case-insensitive, whereas **values** carry field- and contract-specific semantics; do not alter values outside policy.

**Q8.** Why sort only the covered headers?

*Answer:* HMAC uses only the signed field list; if that fixed list is already sorted, sorting the entire header set is unnecessary. However, ingress must still reject raw duplicate security fields and cap total headers.

**Q9.** Why shouldn't the raw body hash be computed from a parsed JSON object?

*Answer:* JSON reserialization can alter whitespace, field order, or number/Unicode encoding. A raw-byte contract must hash the exact representation sent by the sender and processed by the backend.

**Q10.** Does computing body SHA-256 in chunks always save all body memory?

*Answer:* No. Digest state may be small, yet downstream still needs the exact body bytes; the gateway/Servlet must still buffer/spool/replay under concurrency limits.

**Q11.** Does `ContentCachingRequestWrapper` automatically reset `ServletInputStream` after a filter reads it?

*Answer:* Not by default. It caches bytes that were read, without guaranteeing downstream `@RequestBody` can re-read the body if the stream was consumed.

**Q12.** Why not use a single `static Mac` instance for all requests?

*Answer:* `Mac` is mutable/stateful and not guaranteed thread-safe. Shared state also risks mixing secrets across credentials and breaking key rotation lifecycles.

**Q13.** How long is a full HMAC-SHA256 tag?

*Answer:* 32 bytes, encoded as 43 unpadded Base64URL characters; e.g., with a `v1=` prefix. Never accept truncated tags for speed.

**Q14.** Why must the `HMAC-SHA256/PERF-HMAC-V1` prefix be inside the string-to-sign?

*Answer:* Domain separation/version binding per custom contract, preventing identical canonical bytes from being misapplied to another scheme. Sender and verifier must produce the exact prefix bytes (including LF if specified).

**Q15.** Is replacing `StringBuilder` with `ByteArrayOutputStream` automatically faster?

*Answer:* Cannot be assumed upfront. It may cut intermediate Strings while adding complexity/bugs. Use JMH/JFR and independent golden vectors to decide.

**Q16.** Can a `Map`→array optimization change field order?

*Answer:* No. Field order and canonical LF/UTF-8 bytes are protocol; swap data structures only if output matches byte-for-byte.

**Q17.** Why are request ID or key ID insufficient as a global canonicalization cache key?

*Answer:* They do not prove identical method/URI/headers/body/time/secret; untrusted callers can trigger collisions/cache explosion. Reuse only within an immutable per-request snapshot is safer.

**Q18.** Can a signed request pass through a proxy rewrite and still pass HMAC?

*Answer:* Yes, when the verifier uses the exact signed original target from a trusted boundary, or verifies at the gateway before rewriting. Never simply drop path/Host from the signature to hide errors.

---

**Q19.** How does JMH differ from `System.nanoTime()` inside a request?

*Answer:* JMH controls warmup, forks, measurement, JIT/optimizer behavior, and benchmark state for CPU microbenchmarks. `System.nanoTime()` in a service measures phase elapsed time—useful for telemetry, not a replacement for JMH.

**Q20.** Does faster JMH prove HTTP p99 decreases?

*Answer:* No. JMH typically omits transport/remote I/O, body uploads, queues, key lookup, and nonce store. You need load tests and canaries with realistic request mixes.

**Q21.** What does Java Flight Recorder reveal?

*Answer:* CPU hot methods, allocations, GC pauses, lock contention, thread waits/safepoints, and certain I/O events; used to locate measured bottlenecks, not to guess signing semantics.

**Q22.** Why shouldn't canonicalization p99 and Redis p99 be added to estimate total request p99?

*Answer:* Percentiles of distinct distributions do not add linearly; correlation, overlap, and scheduling/queueing alter tail latency. Measure the actual end-to-end critical path.

**Q23.** Why shouldn't request ID or nonce be placed in metric labels?

*Answer:* They are nearly unique, causing high-cardinality time-series explosions that hurt monitoring performance and privacy. Use fixed route, outcome, size bucket, and dependency labels.

**Q24.** How do timestamp freshness and nonce TTL relate?

*Answer:* If signed timestamp `T` is accepted when server time satisfies `N-P ≤ T ≤ N+F`, the replay record must persist at least until `T+P+margin`. Using `now+P` for early-arriving requests can reopen the replay window.

**Q25.** If `k1` is `VERIFY_ONLY` and `k2` is `ACTIVE`, can "auth good" be cached by principal to skip HMAC each time?

*Answer:* No. Every request has distinct signed bytes/timestamp/nonce/key ID. Key rotation/revocation and request integrity must be enforced per attempt.

**Q26.** Does a valid HMAC from tenant A grant permission to pay for tenant B?

*Answer:* No. Authentication proves possession of `K_A` and request integrity; authorization independently checks tenant grants and resource ownership.

**Q27.** What should be kept and what should change when retrying a POST after a timeout?

*Answer:* Keep business intent, body, and `Idempotency-Key` per contract; change timestamp/nonce and recompute the signature using an active credential. Business idempotency returns the prior result without double-charging.

**Q28.** Nonce store 503s hurt p99; can we fail open?

*Answer:* No. When single-use cannot be safely verified, fail closed per policy and optimize the store/network/capacity instead of dropping anti-replay.

**Q29.** Does a bounded body hash in Servlet guarantee the controller sees the right body?

*Answer:* No. The filter consumes the input stream; a replayable wrapper/spool is required. In WebFlux, re-emit a publisher and release pooled buffers properly.

**Q30.** Why is blocking Redis/JDBC inside the WebFlux Netty event loop so dangerous?

*Answer:* It stalls the event-loop thread, causing head-of-line blocking and spiking tail latency across many requests, potentially causing DoS. Use async/reactive clients or a quota-bounded scheduler.

**Q31.** When the gateway verifies HMAC itself, does the backend also need to claim the same nonce?

*Answer:* Not by default. Pick one authoritative claim. The backend validates the assertion issued by the gateway over a trusted channel, then enforces resource authorization and idempotency.

**Q32.** If an optimization changes canonical bytes yet all 200 tests still pass, can it be rolled out silently?

*Answer:* No. The signer and tests may share the same bug; independent golden vectors, cross-language tests, and a protocol version migration are required if behavior/bytes change.

**Q33.** Why doesn't 64 KiB × 5,000 requests mean the heap only needs 312.5 MiB?

*Answer:* That accounts for only **one copy of body bytes**. Add transport buffers, multiple copies, JVM objects, parsing/GC, concurrency spikes, and other allocations.

**Q34.** Are input limits directly tied to performance?

*Answer:* Yes. They cap work prior to authentication and prevent malicious query/header/body growth. Enforce exact byte/count bounds without losing covered fields or duplicate checks.

**Q35.** What is the single most important optimization invariant?

*Answer:* **Identical allowed requests must yield identical canonical bytes and verification results; disallowed requests must still be rejected**, including at edge cases. CPU/memory/p99 gains count only when HMAC integrity, freshness/nonces, credential lifecycle, authorization, and business idempotency remain intact.

---

## References

These sources support engineering and performance evaluation. `PERF-HMAC-V1` is a **custom teaching contract**, not a standard protocol of Spring Security or RFC 9421.

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): HMAC fundamentals.
- [RFC 4231 — HMAC-SHA-2 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): independent known-answer tests for HmacSHA256.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method, fields, target, and HTTP authentication semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP message framing and request-target.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers, field semantics, and protocol mapping.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI, authority, query, percent-encoding.
- [RFC 4648 — Base-N Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64URL, canonical encoding.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): standard for signing HTTP covered components, distinct from the custom scheme in this lesson.
- [Java SE 17 — Mac API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HmacSHA256, `update/doFinal`, and stateful MAC.
- [Java SE 17 — MessageDigest API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): SHA-256, `update/digest`, and `isEqual`.
- [Java SE 17 — StandardCharsets](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html): UTF-8/ASCII byte representation.
- [Java SE 17 — Base64](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Base64.html): Base64URL encoding and decoding.
- [Java SE 17 — StringBuilder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/StringBuilder.html): mutable concatenation and capacity.
- [Java SE 17 — HexFormat](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HexFormat.html): lowercase SHA-256 hex.
- [Java SE 17 — JFR Tool](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jfr.html): Java Flight Recorder recording/profiling tooling.
- [OpenJDK JMH](https://github.com/openjdk/jmh): Java microbenchmark harness, warmup/forks/profilers.
- [Spring Framework — OncePerRequestFilter Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/OncePerRequestFilter.html): Servlet filter lifecycle.
- [Spring Framework — ContentCachingRequestWrapper Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/util/ContentCachingRequestWrapper.html): caching read bytes, not default replay.
- [Spring Framework — DataBufferUtils Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): bounded reactive body join/release.
- [Spring Cloud Gateway Reference](https://docs.spring.io/spring-cloud-gateway/reference/): gateway routing/filter ordering/rewrites.
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `SecurityFilterChain`, filter order.
- [Spring Security — Reactive Architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html): `SecurityWebFilterChain` on WebFlux.
- [Micrometer Observability](https://docs.micrometer.io/micrometer/reference/observation.html): metrics/traces/observations in Java.
- [OpenTelemetry — Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): instrument types and metric aggregation semantics.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): API security, authentication, request bounds.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and resource-level authz.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): never logging secrets and preventing log injection.
- [Redis — SET command](https://redis.io/docs/latest/commands/set/): atomic `NX` and expiry options for replay stores.
- [PostgreSQL — INSERT](https://www.postgresql.org/docs/current/sql-insert.html): unique constraint/`ON CONFLICT` support for atomic nonce claims.

**Takeaway:** **Canonicalization cost is not just a single HMAC-SHA256 operation.** It comprises parsing/validating HTTP method, trusted authority, path/query, covered headers, UTF-8 serialization, raw-body SHA-256, buffers/copies, GC, and sometimes surrounding credential/nonce store latency. Lock down the signing contract and independent golden bytes first, bound query/headers/body at ingress, hash the body **once on exact bytes**, use bounded parsing/streaming, and measure both locally with JMH/JFR and end-to-end p99. Optimize implementation only when canonical output **does not change**; any change to normalized URI/query/headers/body is a **protocol migration** requiring versioning and security review. Never improve performance by dropping request target/body signing, removing the nonce/replay store, trusting raw forwarded headers, accepting `REVOKED` keys, conflating tenant authorization with HMAC, or failing open during dependency outages.

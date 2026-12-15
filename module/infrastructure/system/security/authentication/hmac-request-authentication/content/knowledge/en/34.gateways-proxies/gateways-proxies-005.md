# Proxy Header Preservation: Protecting HMAC Authentication Data Across Gateways and Reverse Proxies

## 1. Context and Objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, a client sends an HTTP request accompanied by an **HMAC signature based on a shared secret**. Client and server agree on a **canonical request**, which may include the HTTP method, URI/query, signed headers, and a body digest. The server must verify the signature, block replays using timestamps/nonces, support key rotation, and check permissions after authentication.

When an application sits behind an **API gateway, load balancer, ingress, or reverse proxy**, requests typically pass through one or more components authorized to modify headers. If a proxy drops `X-Hmac-Signature`, alters `X-Hmac-Timestamp`, merges duplicate headers, or modifies a signed header signed by the client, authentication can fail. More dangerously, if the gateway and backend **interpret a header differently**, an attacker can craft a request that passes the front layer yet is interpreted differently downstream.

This is a Knowledge lesson in the **Gateways and Proxies** chapter focusing directly on **"Proxy Header Preservation."** Learners should achieve the following competencies:

1. Distinguish preserving **signed semantics and values** from preserving every raw HTTP byte on the wire.
2. Identify the list of HMAC headers that must be consistently forwarded, validated, and canonicalized.
3. Recognize protocol-compliant HTTP transformations versus transformations that break signatures or hollow out trust boundaries.
4. Configure and verify gateways/NGINX against the client and backend contract.
5. Read and validate headers in Java Servlet/Spring Security or WebFlux without blindly trusting self-declared client data.
6. Test through real proxies: duplicate headers, casing, whitespace, HTTP/2, forwarding, URI rewrites, body digests, replays, and key rotation.

> **Scope:** This lesson assumes an HMAC signing mechanism for a machine-to-machine API. Header names, signature formats, timestamp units, and algorithms are examples; they become an official contract only when **client, gateway, and verifier** are configured consistently.

## 2. What Does "Header Preservation" Actually Preserve?

### 2.1. Every Hop Cannot Be Required to Preserve Raw Header Bytes

An HTTP header has a **name** and a **value**. Field names are **case-insensitive**: `X-Hmac-Nonce` and `x-hmac-nonce` are the same name in HTTP. A reverse proxy may:

- Translate an HTTP/2 request to HTTP/1.1, or vice versa.
- Change uppercase/lowercase in header names.
- Reorder headers.
- Represent multi-valued headers differently depending on the gateway and field type.
- Strip hop-by-hop headers; synthesize `Host`, `Forwarded`, or `X-Forwarded-*`.
- Normalize the request target, alter path prefixes, or adjust the body if configured.

Therefore, the HMAC design goal is typically to **preserve signature-relevant values under a canonicalization contract**, rather than requiring proxies to forward every byte of the original *wire-format header block*. If a signing protocol depends on original header capitalization or wire order, changing protocol versions can render signatures unverifiable.

For example, these two requests must be treated **equivalently regarding header names** if the canonicalization contract lowercases names:

```http
X-Hmac-Key-Id: client-key-17
X-Hmac-Timestamp: 2026-11-28T03:00:00Z
X-Hmac-Nonce: n-7c3e
```

```http
x-hmac-key-id: client-key-17
x-hmac-timestamp: 2026-11-28T03:00:00Z
x-hmac-nonce: n-7c3e
```

Conversely, the following **values** must not be treated as equivalent by default:

```text
X-Hmac-Key-Id: client-key-17
X-Hmac-Key-Id: client-key-17<SPACE>
X-Hmac-Key-Id: client-key-17,client-key-18
```

Values with trailing whitespace or multiple entries may be normalized only if header policy and the signing contract specify it. For single-valued token HMAC fields, the safest and most testable approach is to **constrain the format**, require exactly one valid value, and reject ambiguous inputs.

### 2.2. Values to Preserve vs. Data That May Be Regenerated

| Category | Examples | Recommended rule |
|---|---|---|
| Authentication-carrying headers | `X-Hmac-Key-Id`, `X-Hmac-Timestamp`, `X-Hmac-Nonce`, `X-Hmac-Signature` | Do not drop, alter, regenerate, or arbitrarily merge; enforce single-value rules |
| Business headers covered by signature | `Content-Type`, `X-Tenant-Id`, `X-Content-SHA256` | Preserved/normalized per contract; backend must verify signed values |
| Routing/authority headers | `Host` or `:authority`; headers holding defined external target | If affecting permissions or canonical target, protect via signing contract or trusted boundary |
| Proxy-added headers | `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Prefix` | Trust only data set by authenticated proxies; strip client-forged data before adding |
| Observability headers | `traceparent`, `X-Request-Id` | May change per observability policy; never use as authentication proof |
| Hop-by-hop and transport headers | `Connection`, `Keep-Alive`, `Transfer-Encoding`, `Upgrade`, fields listed in `Connection` | Do not attempt to "preserve" as end-to-end signed headers |

**Note:** `X-Hmac-Signature` is typically the HMAC **output** and does not appear inside the canonical request itself to avoid a circular self-signing problem. Headers such as key ID, timestamp, nonce, and body digest should be included in the signed content if the contract relies on them.

## 3. Request Flow Through the Gateway and Verification Point

```mermaid
flowchart TD
    A["Client signs canonical request"] --> B["HTTPS to gateway"]
    B --> C{"Does gateway transform signed header / URI / body?"}
    C -- "No, contract preserved" --> D["Forward request with controlled metadata"]
    C -- "Yes, allowed transformation" --> E["Apply consistent canonical target rule or verify at edge"]
    C -- "Transformation outside contract" --> F["Reject / fix config; signature will mismatch"]
    D --> G["Backend HMAC verifier"]
    E --> G
    G --> H{"Key, signature, timestamp, nonce valid?"}
    H -- "No" --> I["401 Unauthorized"]
    H -- "Yes" --> J["Create Authentication"]
    J --> K{"Authority / tenant / resource permitted?"}
    K -- "No" --> L["403 Forbidden"]
    K -- "Yes" --> M["Controller / service"]
```

There are two common models, each requiring a distinct contract:

**Model A — HMAC verification at the backend:** The gateway forwards signed fields so the backend can reconstruct the exact canonical request. If the proxy rewrites `/public/orders` to `/internal/orders`, client and backend must agree on which path representation is signed and have a trusted mechanism for the backend to know it. Never infer the public path from untrusted headers supplied by an Internet client.

**Model B — HMAC verification at the gateway:** The gateway verifies the request before altering signed components. The backend trusts that result only if the gateway → backend connection is protected, the gateway strips client-supplied "authenticated" headers, and identity/permissions are conveyed via an internal contract unforgeable from the Internet. If the backend also performs independent HMAC verification, preserve or redefine the canonical representation for that verification.

Both models must handle replays, key lifecycles, and authorization; placing HMAC at the gateway does not automatically solve fine-grained tenant/resource authorization at the backend.

## 4. Designing an HMAC Header Contract for Proxies to Preserve

Suppose a client sends:

```http
POST /internal/payments?mode=fast HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Hmac-Key-Id: payments-key-2026-b
X-Hmac-Timestamp: 2026-11-28T03:00:00Z
X-Hmac-Nonce: aa670e90-7d83-4f1a-9f6e-c5ac7d8a6830
X-Content-SHA256: <base64-of-body-sha256>
X-Hmac-Signature: <base64-of-hmacsha256>

{"paymentId":"P-1001","amount":100000}
```

So that client, proxy, and backend agree identically, define a **byte-level contract** for the signed message, such as:

```text
HMAC-REQUEST-V1
POST
/internal/payments?mode=fast
content-type:application/json
x-content-sha256:<base64-of-body-sha256>
x-hmac-key-id:payments-key-2026-b
x-hmac-nonce:aa670e90-7d83-4f1a-9f6e-c5ac7d8a6830
x-hmac-timestamp:2026-11-28T03:00:00Z
```

This is only a **format example**, not an existing HMAC standard. A real protocol must specify: UTF-8 or raw byte encoding, line order, `\n`/`\r\n` delimiters, trailing newline presence, per-field encoding, query normalization, header names, whitespace, duplicate headers, digest computation, and signature encoding. Never construct a specification by looking at an example and guessing the missing parts.

### 4.1. Minimal Invariants for Proxies

1. **Do not alter signed header values:** A proxy must not replace `X-Hmac-Nonce` with a new nonce or adjust the timestamp to compensate for clock skew. Doing so prevents the backend from verifying the bytes the client signed.
2. **Do not drop required headers:** `X-Hmac-Key-Id`, `X-Hmac-Signature`, `X-Hmac-Timestamp`, and `X-Hmac-Nonce` must reach the verifier or be actively rejected by gateway policy.
3. **Do not merge ambiguous data:** If the protocol requires a single value, requests with duplicate field names must be rejected at the boundary able to observe them; once a proxy merges them, the backend may no longer detect the original duplicates.
4. **Do not alter the signed body representation:** If the client signs a raw body hash, decompressing, normalizing newlines, or re-serializing JSON changes the hash. If infrastructure must transform the body, move the verification point or define another explicitly versioned protocol.
5. **Do not let unsigned headers decide identity/permissions:** For example, `X-Tenant-Id` used to select a tenant must be bound to the verified key and policy permissions, not trusted solely from the client's value.
6. **Do not break path/authority semantics:** Headers can stay intact while a gateway rewrites the URI or `Host`, changing the entire canonical request. This is a **request signing protocol** issue that cannot be solved merely by keeping the signature header.

### 4.2. Why Bind Key ID, Timestamp, and Nonce?

`X-Hmac-Key-Id` typically helps the server select the right shared secret during **key rotation**. Clients may use the old key during a configured transition window; the server accepts only keys within their validity window and matching the client's scope. If a proxy replaces the key ID, the signature will no longer match and the wrong secret could be selected.

Timestamps reject requests that are too old or too far in the future beyond clock-skew thresholds. Nonces prevent replays within the allowed time window. Both fields must be inside the **signed** portion, yet preserving headers alone is not enough: the verifier must validate the timestamp and **atomically check-and-record the nonce** scoped by key/client in a shared store when multiple instances run.

Never let a proxy "fix the timestamp to current time." The proper operational fix is clock synchronization, defining a reasonable skew window, and rejecting out-of-window requests; altering the timestamp violates message integrity.

## 5. Header Transformations That Cause Mismatches or Risks

### 5.1. Header Names, HTTP/2, and Protocol Translation

HTTP/2 requires lowercase header field names on the wire, whereas HTTP/1.1 does not enforce fixed ordering or casing. Canonicalization should therefore lowercase **signed header names** under a deterministic rule and sort them in a single canonical order.

Never directly sign the output of `getHeaderNames()` joined in the order returned by the container. Wire header order is not stable across proxies.

HTTP/2 also has pseudo-headers such as `:authority`. When translating to an HTTP/1.1 backend, a proxy may synthesize `Host`. If host/authority affects the routing contract, define which **public authority** is signed and how it is reliably conveyed to the verifier; never assume internal `Host` always equals the client's `:authority`.

### 5.2. Duplicate Headers and Header Merging

Example request arriving at the edge:

```http
X-Hmac-Key-Id: billing-a
x-hmac-key-id: billing-b
```

One component might take the first value, another the last, or merge them into `billing-a, billing-b`. This creates risk because the verifier might authenticate under key A while another application layer processes tenant/identity under key B.

For **single-valued** security headers, enforce this policy:

- Reject if missing, multi-valued, invalid in format, or containing unexpected separators.
- Perform checks at the gateway while raw header occurrences are still observable; repeat validation at the backend on the representation it receives.
- Never assume `getHeader(name)`, `HttpHeaders.getFirst(name)`, or NGINX's `$http_...` variable preserves original duplicate counts.

If an intermediary has already merged duplicates into one field, the backend cannot reliably tell how many occurrences existed originally. Therefore, validating only at the backend **cannot replace** edge policy.

### 5.3. Whitespace, Encoding, and Header Validity

A proxy may trim optional whitespace at header boundaries, reject control characters, or normalize certain fields. HTTP parsers may reject values containing CR/LF; never build a signing scheme that depends on preserving control characters.

For token-style HMAC headers, enforce **explicit regex/formats** (e.g., key ID using allowed ASCII characters, canonical ISO-8601 UTC timestamp, UUID or random token nonce, standard Base64 signature without whitespace). Canonicalize values only according to specified transformations; if an exact representation is required, reject non-standard values.

Do not decode and re-encode arbitrary header values without a requirement; Unicode, whitespace, or comma-containing values can change bytes and meaning.

### 5.4. Hop-by-Hop Headers Are Not End-to-End

Headers serving a **single connection hop** may be stripped or regenerated by intermediaries. For instance, `Connection` lists fields that must not be forwarded to the next hop. `Transfer-Encoding`, `Keep-Alive`, `Upgrade`, and HTTP/2 vs. HTTP/1.1 mechanisms follow protocol-specific rules.

Do not design an end-to-end signing contract that requires proxies to preserve a hop-by-hop header. These fields are also tied to request smuggling if two hops interpret framing differently; use strictly configured parsers/gateways and reject ambiguous requests.

### 5.5. Headers Modified by Gateway Policies

API management gateways may actively add or remove `Authorization`, replace `Host`, inject trace IDs, alter `Content-Type`, or filter headers via an allowlist. Each modification must be evaluated against the set of **signed headers**.

An **unsigned** header can still be dangerous if it drives authorization, tenant selection, or resource access. Ensure any security-impacting field is signed, controlled by a trusted proxy, or validated server-side independently of untrusted values.

## 6. Example NGINX Configuration for Forwarding HMAC Headers

An NGINX reverse proxy generally forwards request headers, though actual behavior depends on location configuration, `proxy_pass_request_headers`, `proxy_set_header`, invalid-header policies, and upstream gateway layers. The sample below illustrates a backend verifying HMAC **behind NGINX**:

```nginx
upstream internal_hmac_api {
    server hmac-api.internal:8080;
}

server {
    listen 443 ssl;
    server_name api.example.test;

    # TLS certificates/keys and hardening directives are configured
    # per actual infrastructure; this snippet focuses on forwarding.

    location /internal/ {
        proxy_pass http://internal_hmac_api;
        proxy_http_version 1.1;

        # Forward end-to-end headers (usually enabled by default).
        proxy_pass_request_headers on;

        # Internal Host may differ from the public authority.
        # This example's HMAC protocol does not sign Host.
        proxy_set_header Host hmac-api.internal;

        # Do not forward a client-controlled Connection header.
        proxy_set_header Connection "";

        # Proxy sets forwarding metadata at the trust boundary.
        proxy_set_header X-Forwarded-Proto $scheme;

        # Do not reset X-Hmac-Key-Id, X-Hmac-Timestamp,
        # X-Hmac-Nonce, X-Content-SHA256, X-Hmac-Signature here.
        # They pass through header forwarding, provided
        # the edge has validated the request per contract.
    }
}
```

This is **illustrative**, not a production-ready configuration file. Specifically:

1. If your project uses an **allowlist** or a configuration variant that forwards only selected headers, explicitly declare all HMAC headers and any other signed headers. Verify on the live path instead of assuming all ingress layers behave alike.
2. `proxy_set_header` directives can overwrite header contents; for signed headers, do not manually copy values with `$http_...` variables without understanding how NGINX handles duplicates, casing, and empty values. With an empty value, NGINX drops the header; that aligns with rejecting missing headers, not treating them as valid signatures.
3. `proxy_set_header Host hmac-api.internal` intentionally changes Host when calling the backend. Accordingly, **this example does not sign Host**; if your application signs the public host/authority, design a controlled, mutually agreed mechanism to retrieve authority—never sign one Host and expect the backend to see the original Host automatically.
4. `proxy_pass` with or without a URI or trailing slash affects the upstream path in certain setups. Combined with prefix rewrites, it can make the request target differ from what the client signed.
5. Do not enable `underscores_in_headers` casually just to "rescue" headers containing `_`. The example uses **hyphens** in HMAC field names. With non-standard names, some servers may drop headers before NGINX constructs the upstream request.
6. TLS settings, header/body limits, timeouts, method/path allowlists, duplicate-handling policies, and forwarding trust boundaries must be configured appropriately outside this snippet.

### 6.1. When Explicit Forwarding Is Required

An operations team may enforce a policy that forwards only a specific set of headers. In that case, the allowlist should include:

```text
X-Hmac-Key-Id
X-Hmac-Timestamp
X-Hmac-Nonce
X-Hmac-Signature
X-Content-SHA256
Content-Type
```

Plus all business headers **included in the canonical request** under the API contract. Allowing them through the gateway does not mean the headers are authenticated: the backend must still verify the signature, freshness, nonce, and permissions.

Never add `X-Verified-Client-Id` to an Internet-facing allowlist and let the backend treat it as an authenticated identity. If edge verification uses an internal identity assertion header, the gateway must **strip client-supplied inputs of the same name**, generate it only after verification, and the backend must accept that header only over a trusted gateway channel (e.g., network isolation combined with mTLS and appropriate policies).

## 7. Reading Headers in Spring Security: Validate Both Values and Trust Scope

### 7.1. Servlet/MVC: Reading Single-Valued Headers With Validation

An HMAC filter using `HttpServletRequest` can define a helper to reject missing or duplicate headers at the Servlet API level:

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Collections;
import java.util.List;
import java.util.regex.Pattern;
import org.springframework.security.authentication.BadCredentialsException;

final class HmacHeaderReader {
    private static final Pattern KEY_ID =
        Pattern.compile("[A-Za-z0-9._-]{1,80}");

    static String singleKeyId(HttpServletRequest request) {
        List<String> values =
            Collections.list(request.getHeaders("X-Hmac-Key-Id"));

        if (values.size() != 1) {
            throw new BadCredentialsException(
                "Missing or ambiguous HMAC key ID"
            );
        }

        String keyId = values.get(0);
        if (keyId == null || !KEY_ID.matcher(keyId).matches()) {
            throw new BadCredentialsException(
                "Invalid HMAC key ID format"
            );
        }
        return keyId;
    }
}
```

This is an example of **validating one header** against an application-chosen format. In practice, apply equivalent checks for timestamp, nonce, and signature (including maximum lengths, encoding, time format, and consistent patterns). Do not use `request.getHeader("X-Hmac-Key-Id")` to silently pick one value when multiple values exist.

Note: a proxy may already have merged multiple values into a single string; backend code will not observe the **original occurrence count**. Trust the format only if the edge gateway enforces ambiguity rejection, or design fields that forbid ambiguous separators like commas and validate strictly.

### 7.2. WebFlux: Reading HttpHeaders Without Treating getFirst as a Validator

In Spring WebFlux:

```java
import java.util.List;
import org.springframework.http.HttpHeaders;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.web.server.ServerWebExchange;

static String requiredHeader(
    ServerWebExchange exchange,
    String name
) {
    HttpHeaders headers = exchange.getRequest().getHeaders();
    List<String> values = headers.get(name);

    if (values == null || values.size() != 1 ||
        values.get(0) == null || values.get(0).isBlank()) {
        throw new BadCredentialsException(
            "Missing or ambiguous HMAC header"
        );
    }
    return values.get(0);
}
```

This snippet checks only visible counts and non-blankness, not encoding, length, field names, or upstream-merged duplicates. `getFirst(name)` is convenient for ordinary fields, yet **does not verify** that a security header is truly single-valued.

### 7.3. Verifying Signatures With Canonical Headers, Not Directly Over a Header Map

A complete verifier can follow this sequence:

```text
1. Check that method/path belong to an HMAC-required endpoint.
2. Read and validate key ID, timestamp, nonce, and signature;
   reject missing, malformed, or ambiguously duplicated headers.
3. Retrieve key by key ID from the registry; check owner, status, scope,
   key rotation window, and revocation timestamp.
4. Collect signed headers matching the contract list;
   normalize names, whitespace, and order per signing version.
5. Build canonical method + path/query + headers + body digest.
6. Compute HmacSHA256 from defined bytes and compare signatures
   in a manner resistant to timing leaks.
7. Verify timestamp within allowed window; atomically record nonce
   scoped by key/client in a shared store to prevent replay.
8. Only then construct Authentication with server-side authorities.
9. Authorization checks endpoint and specific tenant/resource permissions.
```

**Distinguishing errors:** Missing or invalid signature, timestamp, or nonce typically returns **401 Unauthorized**; a valid HMAC where the client lacks the required permissions returns **403 Forbidden**. Gateway header validation may return 400 for syntactically invalid requests per policy, but must never turn infrastructure failures into default-allow fallthrough.

## 8. Headers Can Be Preserved While the Signature Still Fails

This is often overlooked when debugging HMAC.

### 8.1. Proxy Rewrites the URI

Client signs:

```text
POST /public/v1/payments?currency=VND
```

Gateway rewrites to:

```text
POST /internal/payments?currency=VND
```

Every HMAC header may be forwarded intact, yet the backend verifier constructs the canonical request from `/internal/payments`, causing a mismatch. Do not fix this by having the client sign based on an `X-Forwarded-Prefix` header supplied by an Internet client.

Deliberate options are:

- Sign the URI the backend actually verifies, published upfront in the contract and permitted only via matching route mappings.
- Verify HMAC at the edge **before rewriting**, then securely pass the verified identity to the backend.
- Forward the public target via metadata set exclusively by trusted gateways, protect the channel, and bind canonicalization and route mapping; backend rejects client-forged metadata.

### 8.2. Host, Scheme, and Port

A client may sign `https://api.example.test`, while the gateway terminates TLS and the backend receives `http://hmac-api.internal:8080`. If canonicalization reads scheme/host from the request seen by the backend, the signature will mismatch.

If the contract signs method + canonical path/query + stable headers rather than the absolute URL, some transport changes are avoided. However, if host determines the tenant or target service, **authority** must be bound securely; never omit it from the signature and let an untrusted `Host` header dictate authorization.

### 8.3. Content-Type and Body

A proxy might preserve `X-Hmac-Signature` and `X-Content-SHA256` while altering the body by decompressing or re-serializing JSON. When the verifier computes the digest from **actual received body bytes**, the digests fail to match. Rejecting here is the correct behavior.

If `Content-Type: application/json` is signed, having a gateway append `; charset=UTF-8` alters the canonical header. The contract must define value canonicalization or forbid intermediaries from modifying that header. Do not drop signed headers merely to make verification pass, because dropping a header that affects business processing can leave integrity unprotected.

### 8.4. Query and Percent-Encoding

Two requests:

```text
/internal/payments?name=red%20fox&amount=10
/internal/payments?amount=10&name=red+fox
```

May appear equivalent after application query parsing, yet differ in raw target, parameter order, and space representation. If the client signs the raw query while the backend reconstructs it from `getParameterMap()`/`getQueryParams()`, signatures may mismatch or divergences in interpretation may arise. Define query encoding and sorting rules in the contract independently of gateway/router handling.

## 9. Establishing Trust Boundaries for Forwarded Headers

`Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, and `X-Forwarded-Prefix` are useful for routing, absolute URLs, and logging. However, **they are HTTP headers**: an Internet client can supply arbitrary values before reaching the gateway.

A reliable policy typically requires:

1. The edge gateway strips or overwrites forwarding fields that clients are not permitted to set.
2. The gateway writes metadata only from connections and configurations it directly controls.
3. The backend accepts traffic only through trusted proxies or appropriate network/mTLS controls; never expose the backend directly to the Internet.
4. The application configures proxy trust explicitly so `ForwardedHeaderFilter` or framework logic cannot consume forged scheme/host/path values.
5. If gateway metadata determines the canonical URI or tenant, enforce corresponding integrity and authorization bindings.

Never use `X-Forwarded-For` as proof of HMAC identity. Source IP can help risk scoring or rate limiting, but it never replaces the shared secret, signature, and permission checks.

Dangerous example:

```http
X-Forwarded-Host: trusted.example.test
X-Verified-Client: admin-service
```

If the backend trusts these two fields when a client can supply them, an attacker can spoof the public authority or gateway-attested identity. "Verified" fields may be accepted only after the gateway **strips client-supplied copies**, generates fresh values upon successful verification, and transmits them over a trusted connection.

## 10. Testing Whether Proxies Preserve Headers Properly

### 10.1. Two Complementary Testing Layers

**At the gateway/edge:** Test behavior when raw requests contain duplicates, oversized headers, control characters, invalid header names, or fields listed in `Connection`. This is where data is visible before intermediaries merge or normalize it.

**At the backend:** Inspect the data the application actually receives (`HttpServletRequest` or `ServerWebExchange`), canonicalization output, and signature checks. Confirm especially that body digests, route matchers, principals, and authorities are accurate after traversing the full pipeline.

Do not rely solely on unit tests invoking the verifier directly, as those tests do not simulate NGINX/load balancers, HTTP/2, or real ingress filters.

### 10.2. Required Test Matrix

| Scenario | What to verify | Expected outcome |
|---|---|---|
| Valid HMAC headers sent directly to backend | Baseline signature and canonical bytes | Authenticates successfully with appropriate authorities |
| Same request routed through gateway | Signed headers and body/target preserved per contract | Same authentication result as baseline |
| Change casing of `X-Hmac-Nonce` name | Case-insensitive header matching | Identical result when value is unchanged |
| Reorder headers | Canonical header order independent of wire order | Signature valid per contract |
| Missing `X-Hmac-Signature` | Gateway forwarding and verifier enforcement | 401 |
| Missing or altered `X-Hmac-Timestamp` | Freshness and signed metadata | 401 |
| Two different `X-Hmac-Key-Id` headers | Edge detects ambiguity; backend does not pick arbitrarily | Rejected |
| Key ID value contains whitespace/commas outside format | Strict encoding validation | Rejected |
| Header merged by gateway | Consistent duplicate/list field policy | Ambiguous fields rejected |
| HTTP/2 client → HTTP/1.1 backend | Lowercase names/pseudo-headers handled per contract | No false failures across protocol translation |
| Gateway modifies `Host` | Whether Host is in the signed contract | Valid when allowed by contract; rejected if signed host mismatches |
| Gateway rewrites `/public` → `/internal` | Canonical path at client and backend | Result matches published policy |
| Query reordered or percent-encoded differently | Query canonicalization | Does not alter signed meaning outside contract |
| Proxy appends charset to `Content-Type` | Signed header normalization | Contract decides accept vs. reject |
| One byte of body modified | Digest of raw body | 401 |
| Expired or overly future timestamp | Clock-skew policy | 401 |
| Replay same key/nonce across two backend instances | Distributed nonce store, atomic check-and-record | Only first request valid per policy |
| Old key inside/outside rotation overlap | Key lifecycle | Accepted/rejected per validity window |
| Valid signature but lacking authority | Separation of authentication and authorization | 403 |
| Client injects `X-Verified-Client` toward gateway | Proper gateway stripping/overwriting | Cannot spoof principal |
| Client calls backend directly, bypassing gateway | Network/mTLS boundary | Blocked per architecture |
| Oversized header or malformed framing from client | Gateway limits and parser | Rejected early, no request smuggling |

### 10.3. Manual Testing Example

Send a **validly signed** test request through both the public gateway and permitted backend integration environments. For example, over HTTP/1.1:

```bash
curl --http1.1 -i \
  -X POST "https://api.example.test/internal/payments?mode=fast" \
  -H "Content-Type: application/json" \
  -H "X-Hmac-Key-Id: payments-key-test" \
  -H "X-Hmac-Timestamp: 2026-11-28T03:00:00Z" \
  -H "X-Hmac-Nonce: nonce-generated-by-test" \
  -H "X-Content-SHA256: BODY_DIGEST_FROM_TEST" \
  -H "X-Hmac-Signature: SIGNATURE_FROM_TEST" \
  --data-binary '{"paymentId":"P-1001","amount":100000}'
```

`BODY_DIGEST_FROM_TEST` and `SIGNATURE_FROM_TEST` are **placeholders**; generate digests/signatures in a test fixture from the **exact body bytes** and a fresh timestamp. Do not reuse a nonce across two comparison requests if they hit a shared nonce store: the second request will be **rightfully** rejected as a replay. Generate a fresh nonce/signature per request or use suitably isolated test environments.

To test duplicate headers, pass two `-H "X-Hmac-Key-Id: ..."` flags in a test request and observe whether the proxy rejects them or what the backend receives. Never place production secrets into shell commands, logs, or public echo services.

### 10.4. Observing Without Leaking Secrets

An internal diagnostic endpoint can record **header name present/missing**, the value count *observed by the backend*, lengths, canonicalization version, request ID, and HMAC outcome code. When comparing against the gateway in a test environment, keyed internal fingerprints can be used if values genuinely need comparison; never log raw signatures, shared secrets, bearer tokens, sensitive bodies, or uncontrolled header dumps.

Backend logs see requests only **after the proxy**. Determining which hop dropped a header requires safe per-hop telemetry. Do not jump from a 401 error to concluding "the proxy dropped the signature" when the cause could be an expired timestamp, nonce replay, inactive key, or canonical URI mismatch.

## 11. Pre-Production Review Checklist for HMAC APIs Behind Gateways

1. **List all signed fields:** method, canonical URI/query, signed headers, and body digest; specify version, encoding, and duplicate rules.
2. **Choose a clear verification point:** edge or backend; if post-rewrite, establish a trusted canonical target contract.
3. **Verify real forwarding behavior:** do all proxies/ingresses forward `X-Hmac-Key-Id`, timestamp, nonce, signature, and other signed headers per policy?
4. **Block ambiguity at the edge:** duplicates, unusual header names, oversized headers, non-contract whitespace/encoding, malformed framing.
5. **Protect forwarded metadata:** strip untrusted inputs, trust only authenticated gateways, and secure the gateway → backend link.
6. **Enforce freshness and anti-replay:** timestamp/nonce are covered by the signature, clocks are synchronized, and the nonce store performs atomic operations with sufficient TTL.
7. **Manage key rotation:** key ID is bound in the signed data; the registry tracks key owner, validity window, revocation state, and scope.
8. **Separate authentication and authorization:** 401 for invalid signature/freshness/replay; 403 when authenticated client lacks authority or tenant access.
9. **Test along a production-like path:** HTTP/1.1 vs. HTTP/2, gateway rewrites, header transformations, raw body bytes, and multiple backend instances.
10. **Limits and monitoring:** TLS/mTLS per architecture, body/header limits, timeouts, log redaction, and metrics for rejection reasons without leaking secrets.

**Remember:** "Proxy header preservation" in an HMAC authentication system means proxies **do not alter the values and semantics signed by the client**, and do not create divergent header interpretations between the edge and backend. Header name casing, protocol versions, and wire order may change, but canonicalization must remain consistent. Only by preserving the signing contract, properly verifying signatures and nonces, and authorizing based on verified identity will HMAC operate securely across gateways and multiple proxies.

# Proxy Path Preservation in HMAC HTTP Request Authentication

## 1. The Problem: Client Signs One Path, Which Path Does the Server See?

Suppose a payment partner sends an HTTP request:

```http
POST /api/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: kid_a1
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: <CSPRNG nonce>
X-Signature: <HMAC-SHA256 of canonical request>

{"paymentId":"P-42","amount":90000}
```

The client signs the bytes of the canonical request, including the `POST` method, path `/api/payments`, relevant headers, and body digest. Yet real APIs often sit behind a CDN, reverse proxy, API gateway, ingress controller, or service mesh:

```text
Client signer
  POST /api/payments
       |
       v
CDN/WAF -- reverse proxy -- API Gateway
       |            |
       |     rewrite, decode, normalize,
       |     mount context path, route prefix
       v
Spring Security HMAC filter
  request.getRequestURI() = ?
       |
       v
AuthorizationFilter -> Controller -> Business
```

If a proxy transforms `/api/payments` into `/internal/payments` before the HMAC verifier computes the MAC, **the exact same HTTP attempt** can end up with two path representations:

```text
client canonical path: /api/payments
server canonical path: /internal/payments

HMAC(secret, clientCanonicalBytes) !=
HMAC(secret, serverCanonicalBytes)
```

The common result is that valid requests receive `401`/signature mismatch. More dangerously, if an implementation "fixes" the error by **dropping the path from the signature** or trusting a client-supplied `X-Original-URI`, an attacker can change the execution target while keeping the HMAC valid.

**Proxy path preservation** means intermediaries **do not arbitrarily alter the path representation bound by the HMAC contract** on the way to the verifier, or they use a separately authenticated **trusted original-target** mechanism when rewriting is unavoidable. "Preservation" must be defined **under the canonical contract**, not merely by saying "both URLs route to the same controller."

The **Proxy Path Preservation** lesson belongs to the **Gateways and Proxies** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. Module scope: designing HTTP request authentication with **HMAC and shared secrets**, signing canonical requests comprising method, URI, signed headers, or body; verifying signatures; preventing replay with timestamp/nonce; key rotation; proxy/gateway testing; and distinguishing authentication from authorization. This lesson focuses on **path flow, representation, and trust boundaries** within that chain. There are no extra special notes for this lesson.

### Learning Objectives

After this lesson, learners should be able to:

1. Distinguish the **path received from the client**, **request target on the wire**, **path at the proxy**, **URI in the Servlet container**, and **route handled by business logic**.
2. Explain why `/api/a`, `/api/%61`, `/api//a`, `/api/a/`, and `/api/./a` can have different signing semantics even if a router treats them as equivalent.
3. Analyze the impact of NGINX `proxy_pass`, prefix rewrites, context paths, percent-encoding, HTTP/2 `:path`, and `X-Forwarded-*` on canonical HMAC.
4. Choose among **verifying before rewrite**, **preserving exact targets across hops**, or **verified original-target metadata** from a gateway.
5. Design checks in Java 17/Spring Security, golden fixtures, raw HTTP tests, and redacted logging without inadvertently introducing bypasses.
6. Maintain replay protection, key lifecycles, authorization, and business semantics when paths are transformed.

## 2. First: "Path" Has Multiple Forms

There is no default "normalize URL" function guaranteed safe for every HMAC contract. Name each representation explicitly:

| Representation | Example | Source / location |
| --- | --- | --- |
| **Public target** | `/api/payments?dryRun=false` | HTTP request target sent by the client to the public origin. |
| **Raw path component** | `/api/payments` | Portion before `?` in an origin-form target. |
| **Raw query component** | `dryRun=false` | Portion after `?`, before application-level parsing or sorting. |
| **HTTP/2 `:path`** | `/api/payments?dryRun=false` | Pseudo-header representing path + query for standard requests. |
| **Gateway downstream target** | `/internal/payments?dryRun=false` | Post-rewrite target when proxy forwards to upstream. |
| **Servlet `getRequestURI()`** | Possibly `/internal/payments` | URI path exposed by the Servlet container **after prior hops**. |
| **Servlet `getContextPath()`** | `/app` or empty string | Context path where the application is mounted. |
| **Spring handler mapping** | `POST /api/payments` | Matched route after URL/servlet mapping/framework processing. |
| **HMAC canonical target** | `/api/payments` or `/api/payments?...` | String mandated by the **signing contract**; not automatically equal to a route ID. |

### 2.1 `request.getRequestURI()` Is Not Raw Internet Wire Bytes

In Servlets, `getRequestURI()` generally returns a container-represented URI path without the query. However, it is **the value after proxies, load balancers, and HTTP parsers have processed the request**. It **does not prove** the original external bytes were preserved, and different containers can have different rejection or URL-encoded interpretation policies.

To use `request.getRequestURI()` as signing input, at least these conditions must hold:

- The endpoint falls under a **published signature profile**.
- All preceding proxies preserve paths compatible with the profile.
- The container does not silently decode/normalize into a different path that the backend treats as identical.
- Context paths and gateway route prefixes are controlled.
- Actual tests run through **the exact deployment topology**, not just `MockHttpServletRequest`.

### 2.2 Do Not Conflate Path and Query

An origin-form HTTP request target has the structure:

```text
/api/payments?merchant=b&region=vn
------------ --------------------
    path            query
```

If a profile signs the full raw target, the query is also signed bytes. If a profile signs the path and canonicalized query separately, it must specify exact rules for ordering, encoding, and duplicate keys. **Never strip the query** from the request when the HMAC contract signs the full URI; if the query determines resource or behavior, omitting it enables tampering.

In the Java example later in this lesson, profile `hmac-path-v1` **supports only the fixed path `/api/payments` and rejects all queries**. This is an intentional constraint to teach path preservation, not a recommendation to drop queries across all APIs.

### 2.3 A Logical Route Is Not a Raw Canonical Path

Multiple URIs can match the same Spring handler—for instance, `/api/payments/` and `/api/payments` when trailing-slash matching is enabled, or `/api/%70ayments` and `/api/payments` when decoding occurs:

```text
Same controller?       Possibly yes.
Same canonical bytes?  Not necessarily.
Same HMAC signature?   No, if path bytes differ under the contract.
```

If the signature binds the **raw target**, two URIs with differing bytes must be signed separately. If the signature binds a **normalized target**, the contract must define normalization explicitly and every component—especially router, authorization, and business logic—must agree. "Natural" application-level normalization is **insufficient** as a security standard.

## 3. Why Do Proxies Easily Alter Paths Accidentally?

| Proxy/container transformation | Before | After | Impact on path-bound HMAC |
| --- | --- | --- | --- |
| Strip prefix | `/api/payments` | `/payments` | MAC mismatch if backend signs downstream path. |
| Prepend prefix | `/api/payments` | `/internal/api/payments` | MAC mismatch; may hit a different route. |
| Trailing slash redirect/rewrite | `/api/payments/` | `/api/payments` | Bytes cannot be treated as identical when signing raw path. |
| Collapse repeated slashes | `/api//payments` | `/api/payments` | Can bypass path separation if two hops differ. |
| Decode percent-encoding | `/api/%70ayments` | `/api/payments` | Bytes differ even though `p` represents the same character. |
| Canonicalize percent hex case | `/%2f` | `/%2F` | Raw bytes differ; encoded slashes also carry routing risks. |
| Decode encoded slash | `/a%2Fb` | `/a/b` | One segment becomes two; resource authorization may diverge. |
| Remove dot segments | `/a/../payments` | `/payments` | Path traversal/parser differential across layers. |
| Double URL-decode | `/%252e%252e/` | `/../` | Can turn safe input at the first hop into traversal at a later hop. |
| Change service context path | `/api/payments` | `/service/api/payments` | `getRequestURI()` may change. |
| Rewrite route per tenant | `/v1/payments` | `/tenant-a/payments` | Downstream path cannot serve as public canonical path without a contract. |

**There are two distinct failure modes:**

1. **False reject:** a legitimate client signs the public path properly, yet a proxy alters it, causing the server to compute HMAC over a different string.
2. **False accept / authorization confusion:** the server over-normalizes, removes the path from the MAC, or trusts an untrusted original-path header; an attacker reuses the same signature to hit a different resource or route.

The security goal is not "every similar path passes," but that **the exact same signed logical target is interpreted consistently by the HMAC verifier, authorization, and business handler**. Whenever consistency cannot be proved, **reject**.

## 4. Threat Model: Three Trust Boundaries

```mermaid
flowchart LR
    U["Untrusted client"] -->|Raw HTTP target + signed HMAC| G["Trusted ingress / gateway"]
    G -->|Validated canonical target| V["HMAC verifier"]
    V -->|Authenticated principal + signed target| A["Authorization + router"]
    A -->|Authorized operation| B["Business transaction"]
    X["Client-supplied X-Original-URI"] -. "UNTRUSTED" .-> G
```

### Boundary 1: Internet → Gateway

A client can supply:

```http
X-Original-URI: /api/admin/refunds
X-Forwarded-Host: internal.example.test
X-Forwarded-Prefix: /admin
```

These headers **carry no inherent trust**. If the gateway or backend uses `X-Original-URI` as the target for MAC computation while actual HTTP routing targets another path, an attacker exploits the split between **what was signed** and **what gets executed**. Strip or reject inbound untrusted path assertions before attaching internal metadata.

### Boundary 2: Gateway → Backend

Even a "trusted" gateway can have misconfigured rewrites. Specify **which hop defines the canonical target**, who is authorized to create original-target metadata, and how it is **protected across hops** (mTLS/workload identity, trusted mesh enforcement, or a gateway-signed internal assertion with audience, expiry, and request binding). Trusting a header merely because the request arrives from `10.0.0.0/8` while the backend remains directly reachable is insufficient.

### Boundary 3: Verifier → Router → Authorization

If the verifier validates the MAC over `/api/users/123` while the router executes `/api/users/456`, HMAC no longer binds the accessed resource. For multi-tenant APIs, policies must verify **verified principal ↔ actual resource/operation**, never assuming HMAC grants access to every path.

**Critical invariant:**

```text
The target interpreted by authorization/business
must be the same logical target covered by the valid HMAC,
or an explicitly verified and authorized transformation of it.
```

## 5. Three Secure Implementation Strategies

### 5.1 Strategy A — Verify HMAC at Public Ingress **Before Rewrite**

```text
Client signed:   POST /api/payments
                         |
                         v
Gateway HMAC verifier validates signed public target
  - exact key ID + ACTIVE secret + audience/route
  - method + public target + signed headers/body
  - timestamp + atomic nonce claim
                         |
                         v
Gateway routing translates trusted operation:
  POST /api/payments --> POST /internal/payments
                         |
                         v
Backend receives authenticated gateway context
                         |
                         v
Backend authorization and business idempotency
```

**Advantages:** the gateway sees the **public target** early, preserving the client's signing protocol while allowing internal routing to evolve. Rewriting happens **after** the gateway knows exactly which path the client signed.

**Security conditions:**

- The gateway must actually verify the HMAC and credential state before creating a verified context.
- The gateway's nonce store must enforce proper atomicity and scoped TTL, never a per-instance in-memory map.
- The gateway **must never promote** an inbound `X-Verified-Principal` header into the authenticated context.
- The backend must accept verified context only over an **authenticated internal channel**; prevent clients from calling the backend directly and bypassing the gateway.
- The gateway must bind the public target to its corresponding internal route, preventing clients from picking an arbitrary `X-Upstream-Path` after verification.
- The backend must still enforce **resource-level authorization** and business idempotency, never treating a verified HMAC as permission for every operation.

**Trade-off:** the gateway needs key/secret access or connectivity to a trusted HMAC verification service; credential lifecycles and replay stores must stay consistent across edge regions. Protecting secrets and auditing at ingress is just as critical as at a backend verifier.

### 5.2 Strategy B — Preserve the Public Path Across Hops to the Backend Verifier

```text
Client:         POST /api/payments
Reverse proxy:  POST /api/payments
Ingress:        POST /api/payments
Servlet:        getRequestURI() == "/api/payments"
HMAC verifier:  canonical path == "/api/payments"
Controller:     handler matched operation POST /api/payments
```

**Advantages:** no separate original-path assertion transport is needed; the backend verifies the exact path it receives, making golden fixtures straightforward. For stable public APIs, this is often the simplest model.

**Conditions:**

- Reverse proxies **do not strip or add prefixes**, rewrite, or normalize encoded paths outside the contract.
- Backend routing **genuinely accepts** the public path; the HMAC filter must not fake that path while the handler dispatches a different route.
- Servlet containers and proxies share compatible policies for repeated slashes, dot segments, percent-encoded characters, and context paths.
- Ingress handles ambiguous URIs **by rejecting**, rather than silently mutating bytes in ways difficult to reconstruct.
- E2E tests run against the real proxy configuration, especially when upgrading gateways, switching ingress controllers, or upgrading Servlet containers.

### 5.3 Strategy C — Trusted Original-Target Metadata Through the Gateway

When rewriting before a backend HMAC verifier is unavoidable, design an internal protocol carrying a **gateway-attested original public target**:

```text
Internet request:
  POST /api/payments
  X-Original-URI: /api/admin/refunds   <-- caller can forge this

Ingress:
  1. Reject/strip inbound identity/original-target headers
  2. Validate raw public target and parse ambiguity
  3. Create trusted originalTarget=/api/payments
  4. Rewrite downstream path=/internal/payments
  5. Protect internal assertion (authenticated channel/binding)

Backend:
  1. Authenticate assertion issuer and request binding
  2. Verify HMAC against approved originalTarget=/api/payments
  3. Verify downstream route is an allowed mapping of originalTarget
  4. Apply credential lifecycle, nonce, principal/resource authorization
```

Metadata must be bound to the **specific request**—e.g., method, public audience, original target, signed body digest, and target service—alongside gateway identity and freshness against internal assertion replays. If using mTLS and identity headers in a trusted mesh, ensure only the gateway can emit those headers and the backend is unreachable from other sources. A plain self-declared `X-Original-URI` **is not proof**.

**Never re-sign using the client HMAC over the internal path:** the client cannot know every internal proxy rewrite, and the server must not accept an old signature on a new message just because two endpoints look "similar." An original-path assertion solely serves to **recover the exact bytes signed by the client** across a verified responsible hop.

### 5.4 Which Strategy Should You Choose?

| Topology requirement | Preferred option | Major risk to test |
| --- | --- | --- |
| Backend can receive `/api/payments` verbatim. | **B: Preserve public path.** | Implicit rewrites, context path, percent normalization. |
| Gateway has an HMAC verifier and clear route mappings. | **A: Verify before rewrite.** | Authenticated context spoofing, gateway bypass, stale registry/nonce. |
| Gateway must rewrite, while backend owns HMAC verification. | **C: Trusted original target.** | Forged/unsigned original URI, wrong binding to actual upstream route/body. |
| Client SDK and gateway disagree on URL canonicalization. | **Do not rush extra normalization rules.** | Undetermined signatures, parser differentials, access mismatches. |

Never choose a fourth option of "dropping the path from HMAC so all proxies work." If the path can change without invalidating the signature, anyone holding one signed request can redirect it to another route within the timestamp/nonce window, unnecessarily widening the attack surface.

## 6. NGINX: `proxy_pass` Can Preserve or Strip Prefixes

This is a classic reason why path-bound HMAC "works locally but fails after deploy."

### 6.1 Two Similar-Looking Configurations With Different Behavior

Given an NGINX reverse proxy and a public request:

```http
POST /api/payments HTTP/1.1
```

**Example 1 — Proxy to upstream without a URI suffix:**

```nginx
# Illustrative snippet; NOT a complete TLS/security config.
location /api/ {
    proxy_pass http://hmac_backend;
}
```

For normal requests **whose URI has not been altered by special rewrites or processing**, a `proxy_pass` **without a URI suffix** typically passes the original request URI intact to upstream. The backend sees `/api/payments`, fitting the path-preservation strategy.

**Example 2 — Proxy to upstream with a `/` URI suffix:**

```nginx
location /api/ {
    proxy_pass http://hmac_backend/;
}
```

In a standard prefix `location /api/`, NGINX can replace the portion of the URI matching the location prefix with the `/` URI in `proxy_pass`. Public `/api/payments` then becomes upstream `/payments`. **If the Spring backend computes HMAC over `getRequestURI()="/payments"`**, a MAC signing `/api/payments` will mismatch.

| Illustrative configuration | Client target | Possible upstream target | Fits public-path signing profile? |
| --- | --- | --- | --- |
| `location /api/ { proxy_pass http://hmac_backend; }` | `/api/payments` | `/api/payments` absent special rewrites | Yes, subject to E2E verification. |
| `location /api/ { proxy_pass http://hmac_backend/; }` | `/api/payments` | `/payments` when prefix is replaced | No, unless verifying before rewrite or using trusted metadata. |
| `rewrite ... break;` before `proxy_pass` | `/api/payments` | Potentially the rewritten URI | Must inspect the exact live configuration. |

**Warning:** NGINX has exceptions involving **regex/named locations, `rewrite`, variables inside `proxy_pass`, query strings, and normalized URIs**. The table interprets only two illustrative cases and **does not guarantee byte preservation in every scenario**. Confirming against documentation for your running version and testing raw requests through the proxy are mandatory.

### 6.2 `$request_uri` and `$uri` Are Not Identical

In NGINX, distinguish:

- `$request_uri`: original full request URI received by the proxy, generally including path and query as originally requested.
- `$uri`: current normalized URI at the point of processing, **which can change via rewrites/internal redirects**, typically excluding the query.

If logs show these two variables differing, investigate path preservation immediately. **Do not assume** that because `$request_uri` exists, forwarding settings automatically transmit it or that Servlet can recover the exact wire target. Additionally, logging `$request_uri` can leak query credentials or PII; log only under strict security controls.

### 6.3 Illustrative Configuration for Path Preservation

```nginx
# Location snippet inside a hardened HTTPS server block.
# Backend must route public /api/payments and avoid path rewrites.
location /api/ {
    proxy_pass http://hmac_backend;

    # Accept only the public authority defined by trusted edge.
    # Host header must not replace canonical audience policy.
    proxy_set_header Host api.example.test;

    # Do not forward self-declared original-path headers as trusted data.
    proxy_set_header X-Original-URI "";
    proxy_set_header X-Verified-Principal "";
}
```

This is a **discussion snippet**, not a complete production NGINX configuration: TLS, HTTP framing policies, body/header size limits, upstream timeouts, connection controls, network ACLs, and tests are still required. `proxy_set_header ... ""` illustrates **stripping** untrusted headers from the upstream request; do not rely on it alone to secure the entire system. In particular, avoid accidentally resetting or altering signed `Content-Type` or other signed headers.

### 6.4 Other Components Also Have Rewrite Rules

Kubernetes ingress controllers, Envoy, Traefik, cloud API gateways, and service meshes commonly apply **prefix strip/add, target rewrites, route matching, and normalization policies**. Even a rule named "preserve prefix" can behave differently alongside virtual hosts, path prefixes, HTTP/2 `:path`, or gRPC transcoding. Whenever changing gateways:

1. Export the configuration **from the actual deployment environment** via operational workflows rather than guessing from another manifest.
2. Identify the public path, upstream path, and canonical target used by the verifier.
3. Run the path test fixture suite across all hops.
4. Roll out only when **HMAC, router, and authorization** all observe the permitted target.

Never assume a local `curl localhost:8080` proves how an Internet-facing ingress behaves.

## 7. A Signature Profile With an Explicitly Signed Path

To enable testing and explanation, this lesson defines **`hmac-path-v1`** exclusively for **`POST /api/payments`**, no query, audience `https://api.example.test`. This is an **illustrative** contract, not a built-in Spring Security HTTP HMAC standard.

### 7.1 What the Client Must Sign

```http
POST /api/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
X-Key-Id: kid_AAAAAAAAAAAAAAAAAAAAAA
X-Signature-Version: hmac-path-v1
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
X-Signature: <64 lowercase hex characters>

{"paymentId":"P-42","amount":90000}
```

V1 specifies:

- Key ID is `kid_` + canonical unpadded Base64URL of **16 random bytes**; a public lookup hint that **is signed**.
- Nonce is canonical unpadded Base64URL of **24 CSPRNG bytes**, fresh for every new HTTP attempt.
- UTC timestamp at second precision, no fractional seconds, permitting **`serverNow - 300s <= timestamp <= serverNow + 30s`**.
- `Idempotency-Key` is a lowercase UUID v4; signed to bind logical payments across retries.
- Signed headers `Content-Type`, `Idempotency-Key`, `X-Key-Id`, `X-Signature-Version`, `X-Timestamp`, `X-Nonce` must appear on **exactly one** raw field line at ingress; `X-Signature` is the MAC carrier and is excluded from the canonical message itself.
- Body is the **exact byte array** received at ingress after valid framing, prior to JSON parsing/serialization; V1 rejects `Content-Encoding`, maximum 1 MiB.
- Audience comes from **trusted configuration**, never from Internet-supplied `Host` or forwarded headers.
- Canonical strings are UTF-8 encoded, joined by **LF byte `0A`**, with no trailing LF. Header names are lowercased and ordered deterministically.

Canonical message:

```text
HMAC-PATH-V1
POST
https://api.example.test
/api/payments
content-type:application/json
idempotency-key:550e8400-e29b-41d4-a716-446655440000
x-key-id:kid_AAAAAAAAAAAAAAAAAAAAAA
x-signature-version:hmac-path-v1
x-timestamp:2026-11-28T10:00:00Z
x-nonce:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
<lowercaseHex(SHA-256(exactBodyBytes))>
```

The final line is a **placeholder** that must be replaced by the exact 64 hex characters of the body digest. All-`A` strings merely show structure; they **lack sufficient entropy** for production secrets or nonces. `X-Signature` is computed as:

```text
bodyHash      = SHA-256(bodyBytes)
canonical     = UTF8(joinWithLF(profile, method, audience, rawPath,
                                signedHeaders, lowercaseHex(bodyHash)))
expectedMac   = HMAC-SHA256(secretForExactKeyId, canonical)
signatureHex  = lowercaseHex(expectedMac)
```

A `POST /internal/payments` request does not conform to V1 even when body, timestamp, and Key ID match identically; the backend must not rewrite `rawPath` to `/api/payments` to let it pass unless a trusted transformation like Strategy C is used.

### 7.2 Path Binding Does Not Replace Anti-Replay and Authorization

HMAC verification must coordinate:

```text
HTTP framing/size/duplicate header checks
    -> exact Key ID lookup in credential registry
    -> credential ACTIVE + notBefore/expiry + audience/route/profile
    -> HmacSHA256(expected canonical bytes), constant-time comparison
    -> timestamp freshness
    -> atomic nonce claim + TTL
    -> verified principal
    -> authorization + per-client rate policy + business idempotency
```

If a proxy strips `/api`, storing nonces or generating new signatures at the backend **does not fix the path mismatch**. Conversely, a request verifying the right path with a revoked secret must still be **rejected**. HMAC proves **who holds the secret and that the signed request was not altered**; authorization determines whether the principal has permissions on the payment/resource.

## 8. Java 17: Verifying the Canonical Path With a Strict Contract Verifier

The sample code below uses **JCA `Mac`**, credential lookup, a fixed-clock-friendly interface, and a nonce store with no external HMAC libraries. It highlights exactly where **raw path** sits inside the signature. `RequestView` is a snapshot **already normalized per contract by a trusted HTTP adapter** (not an arbitrary raw Internet parse); the adapter must reject duplicate signed field lines **before merging**.

**Sample code scope:** API accepts only `POST /api/payments` with no query; fixed ASCII path; max 1 MiB body; HMAC-SHA256, test/profile V1. HTTP framing, `Content-Encoding`, body buffering, and Spring Security filter-chain checks belong in the ingress/Servlet adapter. This is not a production gateway implementation.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacPathV1 {
    static final String PROFILE = "hmac-path-v1";
    static final String AUDIENCE = "https://api.example.test";
    static final String PATH = "/api/payments";
    static final String OPERATION = "POST /api/payments";
    static final Duration MAX_AGE = Duration.ofSeconds(300);
    static final Duration FUTURE_SKEW = Duration.ofSeconds(30);
    static final Duration NONCE_TTL = Duration.ofSeconds(360);
    static final HexFormat HEX = HexFormat.of();

    public record RequestView(
            String method, String path, String query,
            String trustedAudience, Map<String, String> signedHeaders,
            byte[] body) {
        public RequestView {
            signedHeaders = Map.copyOf(signedHeaders);
            body = body.clone();
        }
        @Override public byte[] body() { return body.clone(); }
    }

    // SERVER metadata only; never construct from self-declared X-Client-Id.
    public record Credential(
            String keyId, String credentialId,
            String clientId, String principalId,
            byte[] secret, boolean active,
            Instant notBefore, Instant expiresAt,
            String audience, Set<String> operations,
            Set<String> profiles, Set<String> authorities) {
        public Credential {
            secret = secret.clone();
            operations = Set.copyOf(operations);
            profiles = Set.copyOf(profiles);
            authorities = Set.copyOf(authorities);
        }
        @Override public byte[] secret() { return secret.clone(); }
    }

    public record VerifiedClient(
            String clientId, String principalId, String credentialId,
            Set<String> authorities, String idempotencyKey) {}

    // Multi-instance deployments: registry and nonce store must share a
    // consistency contract; never use local HashMaps in production.
    public interface CredentialRepository {
        Credential findExact(String keyId) throws DependencyUnavailable;
    }
    public interface NonceStore {
        boolean claim(
                String credentialId, String nonce,
                Instant now, Duration ttl) throws DependencyUnavailable;
    }
    public static final class DependencyUnavailable extends Exception {
        public DependencyUnavailable(String message) { super(message); }
    }

    private static boolean canonicalUrlBase64(String value, int byteCount) {
        if (value == null || !value.matches("[A-Za-z0-9_-]+")) {
            return false;
        }
        try {
            byte[] raw = Base64.getUrlDecoder().decode(value);
            return raw.length == byteCount
                    && value.equals(Base64.getUrlEncoder()
                            .withoutPadding().encodeToString(raw));
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    private static boolean validKeyId(String keyId) {
        return keyId != null
                && keyId.matches("kid_[A-Za-z0-9_-]{22}")
                && canonicalUrlBase64(keyId.substring(4), 16);
    }
    private static boolean validNonce(String nonce) {
        return nonce != null && nonce.matches("[A-Za-z0-9_-]{32}")
                && canonicalUrlBase64(nonce, 24);
    }
    private static Instant timestamp(String text) {
        if (text == null || !text.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Noncanonical timestamp");
        }
        try {
            Instant t = Instant.parse(text);
            if (!t.toString().equals(text) || t.getNano() != 0) {
                throw new IllegalArgumentException("Fractional time");
            }
            return t;
        } catch (DateTimeParseException malformed) {
            throw new IllegalArgumentException(
                    "Invalid UTC timestamp", malformed);
        }
    }

    private static byte[] canonical(
            RequestView request, Map<String, String> h)
            throws GeneralSecurityException {
        String digest = HEX.formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(request.body()));
        return String.join("\n",
                "HMAC-PATH-V1",
                request.method(),
                AUDIENCE,
                request.path(), // INVARIANT: signed public path.
                "content-type:" + h.get("content-type"),
                "idempotency-key:" + h.get("idempotency-key"),
                "x-key-id:" + h.get("x-key-id"),
                "x-signature-version:" + h.get("x-signature-version"),
                "x-timestamp:" + h.get("x-timestamp"),
                "x-nonce:" + h.get("x-nonce"),
                digest).getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] mac(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(message);
    }

    private static String field(Map<String, String> h, String name) {
        String s = h.get(name);
        if (s == null || s.isEmpty()
                || s.length() > 512) {
            throw new IllegalArgumentException("Bad signed header");
        }
        for (int i = 0; i < s.length(); i++) {
            char ch = s.charAt(i);
            if (ch < 0x21 || ch > 0x7e) {
                throw new IllegalArgumentException(
                        "Invalid signed header character");
            }
        }
        return s;
    }

    public static Optional<VerifiedClient> verify(
            RequestView request, CredentialRepository registry,
            NonceStore replay, Clock clock)
            throws GeneralSecurityException, DependencyUnavailable {
        Objects.requireNonNull(request);
        Objects.requireNonNull(registry);
        Objects.requireNonNull(replay);
        Objects.requireNonNull(clock);

        // Never "fix" received path to match public path.
        if (!"POST".equals(request.method())
                || !PATH.equals(request.path())
                || request.query() != null
                || !AUDIENCE.equals(request.trustedAudience())
                || request.body().length == 0
                || request.body().length > 1_048_576) {
            return Optional.empty();
        }

        Map<String, String> h = request.signedHeaders();
        if (!h.keySet().equals(Set.of(
                "content-type", "idempotency-key", "x-key-id",
                "x-signature-version", "x-timestamp",
                "x-nonce", "x-signature"))) {
            throw new IllegalArgumentException(
                    "Unexpected/missing signed headers");
        }
        String contentType = field(h, "content-type");
        String idempotencyKey = field(h, "idempotency-key");
        String keyId = field(h, "x-key-id");
        String version = field(h, "x-signature-version");
        String timestampText = field(h, "x-timestamp");
        String nonce = field(h, "x-nonce");
        String signature = field(h, "x-signature");

        if (!"application/json".equals(contentType)
                || !PROFILE.equals(version)
                || !validKeyId(keyId)
                || !validNonce(nonce)
                || !idempotencyKey.matches(
                    "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-"
                    + "[89ab][0-9a-f]{3}-[0-9a-f]{12}")
                || !signature.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException(
                    "Noncanonical signed field");
        }
        Instant issuedAt = timestamp(timestampText);
        Instant now = clock.instant();

        Credential c = registry.findExact(keyId);
        if (c == null || !c.active()
                || !keyId.equals(c.keyId())
                || c.credentialId() == null || c.clientId() == null
                || c.principalId() == null
                || c.notBefore() == null || c.expiresAt() == null
                || now.isBefore(c.notBefore())
                || !now.isBefore(c.expiresAt())
                || !AUDIENCE.equals(c.audience())
                || !c.operations().contains(OPERATION)
                || !c.profiles().contains(PROFILE)) {
            return Optional.empty();
        }
        byte[] secret = c.secret();
        if (secret.length < 32) return Optional.empty();
        byte[] expected = mac(secret, canonical(request, h));
        byte[] received = HEX.parseHex(signature);
        if (expected.length != 32 || received.length != 32
                || !MessageDigest.isEqual(expected, received)) {
            return Optional.empty();
        }
        // Client timestamp must already have been HMAC-signed.
        if (issuedAt.isBefore(now.minus(MAX_AGE))
                || issuedAt.isAfter(now.plus(FUTURE_SKEW))) {
            return Optional.empty();
        }
        // Claim nonce after policy/MAC/time; storage UNKNOWN -> throw.
        if (!replay.claim(
                c.credentialId(), nonce, now, NONCE_TTL)) {
            return Optional.empty();
        }
        return Optional.of(new VerifiedClient(
                c.clientId(), c.principalId(), c.credentialId(),
                c.authorities(), idempotencyKey));
    }
}
```

### 8.1 Reading the Example Through the Lens of Path

The comparison:

```java
if (!PATH.equals(request.path())) {
    return Optional.empty();
}
```

must never be replaced with:

```java
// WRONG: silently stripping a prefix to "rescue" HMAC.
String pathToSign = request.path().replaceFirst("^/internal", "");

// WRONG: URLDecoder can turn %2F into "/" and alter segments.
String pathToSign = URLDecoder.decode(
        request.path(), StandardCharsets.UTF_8);

// WRONG: signed target supplied arbitrarily by an attacker.
String pathToSign = requestHeader("X-Original-URI");
```

In V1, the verifier accepts **exactly one path**. Any variant outside the contract must be rejected. For real endpoints with path parameters or queries, preserve the principle: the canonical target must come from a **trusted snapshot carrying the agreed encoding**, fully signed; never replace the raw target with a route pattern like `/api/payments/{id}` in HMAC if the ID affects the resource.

### 8.2 Small Yet Crucial Note on Java String Escaping

To join lines with LF, Java must use:

```java
String canonical = String.join("\n", line1, line2);
```

In real Java source, that literal represents a single **newline character** (`0A`), **not two characters backslash + n**. Using `"\\n"` in Java source produces a backslash followed by `n`, causing HMACs to diverge from every LF-signed golden fixture. Likewise, never use `System.lineSeparator()`: Windows CRLF will produce different signatures than Linux.

### 8.3 Error Mapping and Security

This example verifier returns `Optional.empty()` for invalid credentials, mismatched paths, wrong MACs, stale timestamps, or replays. The HTTP adapter may map **malformed signed requests** to `400`, credential/MAC/replay failures to `401`, and storage/crypto unavailability to `503` (fail closed). Never leak "whether a Key ID exists" in public responses. MAC comparison uses `MessageDigest.isEqual` over 32 bytes; that alone does not make **the entire pipeline constant-time**.

When verification passes, return the **verified client/principal from the server-side registry**. Never treat `X-Key-Id` itself as a principal/role, and never infer `payments:write` from the HTTP caller. Filters and Spring Security proceed to authorize using server-granted authorities and payment/tenant ownership checks.

## 9. Spring MVC/Servlet: Which Path Should Be Passed to the HMAC Verifier?

The Spring Boot 3 / Spring Security 6 Servlet stack uses `HttpServletRequest`. For profile V1, the adapter should have a **single path** to read the container-observed raw path **without silent rewriting**:

```java
String receivedPath = request.getRequestURI();
String receivedQuery = request.getQueryString();
String contextPath = request.getContextPath();

if (!contextPath.isEmpty()
        || !"/api/payments".equals(receivedPath)
        || receivedQuery != null) {
    // Do not use client-declared X-Original-URI to patch mismatches.
    rejectRequest();
}
```

**This is a strict choice for a simple profile**; not every Servlet deployment must have an empty context path. If an app is mounted under `/payments-service`, **redesign and re-test the contract/gateway topology** rather than calling `substring(contextPath.length())` to patch the path.

### 9.1 Why Should Other Path APIs Not Be Substituted Arbitrarily?

| API / value | Primary purpose | Warning for path-bound HMAC |
| --- | --- | --- |
| `getRequestURI()` | Path received by container after upstream routing. | Excludes query and may differ from public request target due to proxies. |
| `getQueryString()` | Raw query representation per container. | Must be signed/checked per contract; V1 rejects if non-null. |
| `getContextPath()` | Servlet application mount prefix. | Can shift public paths and route comparisons upon deployment. |
| `getServletPath()` | Path used for servlet mapping. | Not guaranteed to match raw target; may already be split/decoded. |
| `getPathInfo()` | Extra path after servlet mapping. | Depends on mapping and is not the full original target. |
| Spring MVC `@PathVariable` | Value after route matching and binding. | Parsed resource parameter only, not the signed byte representation. |
| `getRequestURL()` | URL built by container from scheme/host/port/path. | May rely on Host/forwarded metadata; should not replace trusted audience. |
| `getHeader("X-Original-URI")` | An HTTP header. | Untrusted unless **created by a gateway, protected, and authenticated by backend**. |

### 9.2 Small Custom Filter Example Following Profile V1

The code below illustrates wiring with `HmacPathV1.verify` from Section 8. It does not auto-fix paths, reads signed headers as **a single unique value**, and creates a size-capped repeatable body wrapper. This is a **synchronous example**; production needs ingress rules rejecting ambiguous HTTP framing/headers before Servlet and dedicated async/body-streaming evaluation.

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.util.Enumeration;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;

public final class StrictPathHmacFilter extends OncePerRequestFilter {
    private final HmacPathV1.CredentialRepository registry;
    private final HmacPathV1.NonceStore nonceStore;
    private final Clock clock;
    private final AuthenticationEntryPoint entryPoint;
    private static final int MAX_BODY = 1_048_576;
    private static final List<String> REQUIRED = List.of(
            "Content-Type", "Idempotency-Key",
            "X-Key-Id", "X-Signature-Version",
            "X-Timestamp", "X-Nonce", "X-Signature");

    public StrictPathHmacFilter(
            HmacPathV1.CredentialRepository registry,
            HmacPathV1.NonceStore nonceStore,
            Clock clock,
            AuthenticationEntryPoint entryPoint) {
        this.registry = registry;
        this.nonceStore = nonceStore;
        this.clock = clock;
        this.entryPoint = entryPoint;
    }

    // Accept only visible ASCII values after stripping leading/trailing OWS.
    // Never trim CR/LF before checking control characters.
    private static String oneSignedHeader(
            HttpServletRequest req, String name) {
        Enumeration<String> values = req.getHeaders(name);
        if (values == null || !values.hasMoreElements()) {
            throw new IllegalArgumentException("Missing signed header");
        }
        String raw = values.nextElement();
        if (raw == null || values.hasMoreElements()) {
            throw new IllegalArgumentException("Duplicate signed header");
        }
        for (int i = 0; i < raw.length(); i++) {
            char ch = raw.charAt(i);
            if ((ch < 0x20 && ch != '\t') || ch > 0x7e) {
                throw new IllegalArgumentException("Bad header byte");
            }
        }
        int start = 0, end = raw.length();
        while (start < end && (raw.charAt(start) == ' '
                || raw.charAt(start) == '\t')) start++;
        while (end > start && (raw.charAt(end - 1) == ' '
                || raw.charAt(end - 1) == '\t')) end--;
        String value = raw.substring(start, end);
        if (value.isEmpty() || value.length() > 512
                || value.indexOf(',') >= 0) {
            throw new IllegalArgumentException("Noncanonical header");
        }
        return value;
    }

    private static Map<String, String> signedHeaders(
            HttpServletRequest request) {
        Map<String, String> fields = new HashMap<>();
        for (String name : REQUIRED) {
            fields.put(name.toLowerCase(Locale.ROOT),
                    oneSignedHeader(request, name));
        }
        return Map.copyOf(fields);
    }

    // Preserve verified body bytes for downstream handlers.
    private static final class CachedBody
            extends HttpServletRequestWrapper {
        final byte[] bytes;
        CachedBody(HttpServletRequest original) throws IOException {
            super(original);
            bytes = original.getInputStream().readNBytes(MAX_BODY + 1);
            if (bytes.length > MAX_BODY) throw new BodyTooLarge();
        }
        byte[] copyBody() { return bytes.clone(); }

        @Override public ServletInputStream getInputStream() {
            ByteArrayInputStream input = new ByteArrayInputStream(bytes);
            return new ServletInputStream() {
                @Override public int read() { return input.read(); }
                @Override public boolean isFinished() {
                    return input.available() == 0;
                }
                @Override public boolean isReady() { return true; }
                @Override public void setReadListener(
                        ReadListener listener) {
                    throw new UnsupportedOperationException(
                            "Synchronous Servlet demo");
                }
            };
        }
        @Override public BufferedReader getReader() {
            return new BufferedReader(new InputStreamReader(
                    getInputStream(), StandardCharsets.UTF_8));
        }
    }
    private static final class BodyTooLarge extends IOException {}

    @Override protected void doFilterInternal(
            HttpServletRequest req, HttpServletResponse resp,
            FilterChain chain) throws ServletException, IOException {
        // HMAC-only chain; must not inherit any prior context.
        SecurityContextHolder.clearContext();

        // Reject early; DO NOT rewrite path into the public path.
        if (!req.getContextPath().isEmpty()
                || !"POST".equals(req.getMethod())
                || !HmacPathV1.PATH.equals(req.getRequestURI())
                || req.getQueryString() != null
                || req.getHeader("Content-Encoding") != null) {
            resp.sendError(HttpServletResponse.SC_BAD_REQUEST);
            return;
        }
        if (req.getContentLengthLong() > MAX_BODY) {
            resp.sendError(
                    HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE);
            return;
        }
        final CachedBody wrapped;
        try {
            wrapped = new CachedBody(req);
        } catch (BodyTooLarge oversized) {
            resp.sendError(
                    HttpServletResponse.SC_REQUEST_ENTITY_TOO_LARGE);
            return;
        }
        if (wrapped.bytes.length == 0) {
            resp.sendError(HttpServletResponse.SC_BAD_REQUEST);
            return;
        }

        final Optional<HmacPathV1.VerifiedClient> verified;
        try {
            HmacPathV1.RequestView signedRequest =
                    new HmacPathV1.RequestView(
                            wrapped.getMethod(),
                            wrapped.getRequestURI(),
                            wrapped.getQueryString(),
                            HmacPathV1.AUDIENCE, // trusted config
                            signedHeaders(wrapped), wrapped.copyBody());
            verified = HmacPathV1.verify(
                    signedRequest, registry, nonceStore, clock);
        } catch (IllegalArgumentException malformed) {
            resp.sendError(HttpServletResponse.SC_BAD_REQUEST);
            return;
        } catch (HmacPathV1.DependencyUnavailable
                 | GeneralSecurityException unavailable) {
            // Never fall back to a default key or anonymous user.
            resp.sendError(
                    HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            return;
        }
        if (verified.isEmpty()) {
            entryPoint.commence(wrapped, resp,
                    new BadCredentialsException("HMAC rejected"));
            return;
        }
        HmacPathV1.VerifiedClient client = verified.get();
        List<SimpleGrantedAuthority> authorities =
                client.authorities().stream()
                        .map(SimpleGrantedAuthority::new).toList();
        Authentication auth =
                UsernamePasswordAuthenticationToken.authenticated(
                        client, null, authorities);
        SecurityContext context =
                SecurityContextHolder.createEmptyContext();
        context.setAuthentication(auth);
        SecurityContextHolder.setContext(context);
        try {
            chain.doFilter(wrapped, resp);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

### 9.3 Crucial Point: Do Not Let Security Matchers Skip the Rewritten Path

If the backend has **only** a `SecurityFilterChain` matching `/api/**`, while the gateway rewrites `/api/payments` to `/internal/payments`, that chain **may not be selected**, meaning the custom HMAC filter never runs. An overly narrow `shouldNotFilter("/api/**")` creates the same risk.

Therefore, **even before fixing a MAC mismatch**, ensure a **default-deny chain** covers all internal routes and no `permitAll` rule accidentally admits rewritten requests. Example for an HMAC-only service exposing a single protected endpoint:

```java
@Bean
SecurityFilterChain protectedApp(
        HttpSecurity http,
        HmacPathV1.CredentialRepository registry,
        HmacPathV1.NonceStore nonceStore,
        Clock clock,
        AuthenticationEntryPoint entryPoint) throws Exception {
    StrictPathHmacFilter filter =
            new StrictPathHmacFilter(registry, nonceStore, clock, entryPoint);
    return http
            .securityMatcher("/**") // entire demo service
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .formLogin(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(a -> a
                    .requestMatchers(HttpMethod.POST, "/api/payments")
                    .hasAuthority("payments:write")
                    .anyRequest().denyAll())
            .addFilterBefore(
                    filter, UsernamePasswordAuthenticationFilter.class)
            .build();
}
```

This is a **configuration snippet**, importing `HttpSecurity`, `SecurityFilterChain`, `HttpMethod`, `SessionCreationPolicy`, and `AbstractHttpConfigurer` from Spring Security 6 / Spring Framework. In multi-chain deployments, test `@Order` and `securityMatcher` per route. Disabling CSRF here makes sense only because the service is **stateless machine-to-machine HMAC without browser cookie credentials**—it is not a safe default for browser UIs.

**Warning:** do not annotate `StrictPathHmacFilter` as a Servlet `@Component`/`@Bean` while also adding it to the security chain if that causes the filter to **auto-register twice**. The demo instantiates the filter inside `SecurityFilterChain`; if you need a filter bean, disable Servlet auto-registration via `FilterRegistrationBean#setEnabled(false)`. The authentication filter runs before authorization and must invoke `AuthenticationEntryPoint` explicitly when placed before downstream `ExceptionTranslationFilter` catches errors.

### 9.4 A Verified Principal Is Not Business Authorization

The filter creates `Authentication` only once HMAC, key policy, timestamp, and nonce pass. `payments:write` may permit calling the route, yet controllers/services must still verify whether the payment belongs to this principal/tenant, whether the idempotency key corresponds to the same logical payment, and all business preconditions.

**Never trust** a self-declared `X-Tenant-Id` or `X-Authorized-Route` because a client can sign those strings with its own secret; a signature proves **the client chose the value**, not that the client **is authorized to use that value**.

## 10. Unit Tests: Same Signature After Proxy Changes the Path

This is the most important test layer of the lesson. Tests must prove that **a request signed for path A and forwarded by a proxy to path B → backend rejects**, rather than merely confirming HMAC-SHA256 outputs 32 bytes.

### 10.1 Java 17/JUnit 5: Golden Request, Test Key, and Fake Nonce Store

The test below defines a **test-only 32-byte shared secret**, Key ID/nonce matching the Base64URL grammar, a fixed timestamp, and a UTF-8 body. The client test signer is implemented **independently** via JCA; no production secrets appear in the fixture.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class HmacPathContractTest {
    static final Instant NOW =
            Instant.parse("2026-11-28T10:00:00Z");
    static final Clock CLOCK = Clock.fixed(NOW, ZoneOffset.UTC);
    static final String ID = "kid_AAAAAAAAAAAAAAAAAAAAAA";
    static final String NONCE = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA";
    static final String IDEMPOTENCY =
            "550e8400-e29b-41d4-a716-446655440000";
    static final byte[] BODY = (
            "{\"paymentId\":\"P-42\",\"amount\":90000}")
            .getBytes(StandardCharsets.UTF_8);

    static byte[] testSecret() {
        byte[] bytes = new byte[32];
        Arrays.fill(bytes, (byte) 0x42);
        return bytes;
    }

    static HmacPathV1.Credential credential() {
        return new HmacPathV1.Credential(
                ID, "credential-test-1", "integration-a",
                "merchant-a", testSecret(), true,
                NOW.minusSeconds(3600), NOW.plusSeconds(3600),
                HmacPathV1.AUDIENCE,
                Set.of(HmacPathV1.OPERATION),
                Set.of(HmacPathV1.PROFILE),
                Set.of("payments:write"));
    }

    // Independent client signer: canonical target fixed on the client side.
    static String testSignature(
            String signedPath, byte[] body,
            String nonce, String timestamp) throws Exception {
        String hash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        String canonical = String.join("\n",
                "HMAC-PATH-V1", "POST", "https://api.example.test",
                signedPath, "content-type:application/json",
                "idempotency-key:" + IDEMPOTENCY,
                "x-key-id:" + ID,
                "x-signature-version:hmac-path-v1",
                "x-timestamp:" + timestamp,
                "x-nonce:" + nonce,
                hash);
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(testSecret(), "HmacSHA256"));
        return HexFormat.of().formatHex(mac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8)));
    }

    static HmacPathV1.RequestView requestAsSeenByBackend(
            String downstreamPath, String signedPath)
            throws Exception {
        String timestamp = "2026-11-28T10:00:00Z";
        Map<String, String> headers = new HashMap<>();
        headers.put("content-type", "application/json");
        headers.put("idempotency-key", IDEMPOTENCY);
        headers.put("x-key-id", ID);
        headers.put("x-signature-version", "hmac-path-v1");
        headers.put("x-timestamp", timestamp);
        headers.put("x-nonce", NONCE);
        headers.put("x-signature",
                testSignature(signedPath, BODY, NONCE, timestamp));
        return new HmacPathV1.RequestView(
                "POST", downstreamPath, null,
                "https://api.example.test", headers, BODY);
    }

    static HmacPathV1.CredentialRepository registry() {
        return key -> ID.equals(key) ? credential() : null;
    }

    static HmacPathV1.NonceStore localTestNonceStore() {
        // Unit tests only; never use in distributed production.
        Set<String> used = ConcurrentHashMap.newKeySet();
        return (credentialId, nonce, now, ttl) ->
                used.add(credentialId + ":" + nonce);
    }

    @Test void pathPreservedAcrossProxyCanAuthenticate()
            throws Exception {
        var request = requestAsSeenByBackend(
                "/api/payments", "/api/payments");
        var verified = HmacPathV1.verify(
                request, registry(), localTestNonceStore(), CLOCK);
        assertTrue(verified.isPresent());
        assertEquals("merchant-a", verified.get().principalId());
        assertEquals("credential-test-1",
                verified.get().credentialId());
    }

    @Test void strippedPrefixCannotReusePublicSignature()
            throws Exception {
        // Client signed /api/payments.
        // Proxy stripped /api before the backend observed the request.
        var request = requestAsSeenByBackend(
                "/payments", "/api/payments");
        var verdict = HmacPathV1.verify(
                request, registry(), localTestNonceStore(), CLOCK);
        assertTrue(verdict.isEmpty());
    }

    @ParameterizedTest
    @ValueSource(strings = {
            "/payments",
            "/internal/payments",
            "/api/payments/",
            "/api//payments",
            "/api/%70ayments",
            "/api/./payments",
            "/api/payments%2F"
    })
    void unexpectedPathIsNotSilentlyNormalized(
            String seenByBackend) throws Exception {
        var request = requestAsSeenByBackend(
                seenByBackend, "/api/payments");
        assertTrue(HmacPathV1.verify(
                request, registry(), localTestNonceStore(), CLOCK)
                .isEmpty());
    }

    @Test void hmacIsActuallyBoundToPathBytes() throws Exception {
        String publicPathSignature = testSignature(
                "/api/payments", BODY, NONCE, NOW.toString());
        String internalPathSignature = testSignature(
                "/internal/payments", BODY, NONCE, NOW.toString());
        assertNotEquals(publicPathSignature, internalPathSignature);
        // Not merely a strict allowed-path guard:
        // canonical message genuinely includes path bytes.
    }

    @Test void sameSignedAttemptIsRejectedAsReplay() throws Exception {
        var store = localTestNonceStore();
        var request = requestAsSeenByBackend(
                "/api/payments", "/api/payments");
        assertTrue(HmacPathV1.verify(
                request, registry(), store, CLOCK).isPresent());
        assertTrue(HmacPathV1.verify(
                request, registry(), store, CLOCK).isEmpty());
    }
}
```

**Test limitations:** `localTestNonceStore()` omits TTL to keep the unit test simple, whereas production requires atomic claims with a TTL covering the full freshness window. The `@ValueSource` cases exercise **strict profile V1**; behind real servers/proxies, some encoded paths may already be rejected or normalized by the container **before** reaching `RequestView`, requiring dedicated wire-level tests.

### 10.2 Do Not Write Negative Tests Where the Signer Defeats the Path Test

Bad test example:

```text
Want to test: proxy changes public /api/payments -> /payments
But test signs: /payments
Then backend verifies: /payments
```

That **no longer tests a proxy-modified request**; it merely tests a client signing the downstream path. Keep the **client's canonical path** fixed at `/api/payments`, then simulate a hop altering `downstreamPath` **after signing**. Also, rejecting `/payments` via a strict path guard does not alone prove the canonicalizer puts the path in the MAC: add a test verifying two different signatures for two signed paths, like `hmacIsActuallyBoundToPathBytes`.

### 10.3 Mocking Servlet Requests for the Path Observed by the Backend

`MockHttpServletRequest` can simulate:

```java
import org.springframework.mock.web.MockHttpServletRequest;
import static org.junit.jupiter.api.Assertions.*;

MockHttpServletRequest request =
        new MockHttpServletRequest("POST", "/internal/payments");
assertEquals("/internal/payments", request.getRequestURI());
assertNotEquals("/api/payments", request.getRequestURI());
```

In Spring Security integration tests, requests like this must **not bypass the HMAC filter** by matching another `permitAll` chain. Use `MockMvc` configured with the **real `springSecurityFilterChain`**, rather than standalone controller tests lacking security filters. Nevertheless, MockMvc **does not prove how NGINX actually forwards paths**; that requires the next testing layer.

## 11. Golden Fixtures for Paths and Wire-Level HTTP Tests

### 11.1 Fixture Suites Must Include Byte Representations

A test-only fixture suite should include:

```yaml
profile: hmac-path-v1
method: POST
trustedAudience: "https://api.example.test"
publicPath: "/api/payments"
rawQuery: null
expectedDownstreamPath: "/api/payments"
contentType: "application/json"
keyId: "kid_<test-only canonical Base64URL>"
credentialId: "cred-fixture-a"
secretBytesHex: "<test-only fixed bytes>"
timestamp: "2026-11-28T10:00:00Z"
nonce: "<test-only 24-byte canonical Base64URL>"
idempotencyKey: "550e8400-e29b-41d4-a716-446655440000"
bodyBytesHex: "<exact bytes actually transmitted>"
bodySha256Hex: "<computed SHA-256 test vector>"
canonicalBytesHex: "<expected exact UTF-8 LF-joined bytes>"
signatureHex: "<expected HMAC-SHA256 hex>"
expectedAuthVerdict: "PASS"
```

**Angle-bracket strings are placeholders**, not directly signable/verifiable vectors. Generate canonical fixtures independently of the verifier, then record known-good `canonicalBytesHex`. When changing NGINX/ingress, compare the public target at the edge against the target observed by the backend and the expected canonical bytes. Never compare only parsed JSON or handler names.

### 11.2 Distinguishing "Preserve" Tests From "Rewrite" Tests

```text
Fixture A:
  clientSignedPath     = /api/payments
  observedAtGateway    = /api/payments
  observedAtBackend    = /api/payments
  expected             = authentication may PASS

Fixture B:
  clientSignedPath     = /api/payments
  observedAtGateway    = /api/payments
  observedAtBackend    = /payments
  expected             = reject under strategy B

Fixture C:
  clientSignedPath     = /api/payments
  observedAtGateway    = /api/payments
  gatewayVerified      = yes
  observedAtBackend    = /internal/payments
  expected             = allowed ONLY with strategy A's
                         authenticated gateway context + route binding

Fixture D:
  clientSignedPath     = /api/payments
  observedAtGateway    = /api/payments
  observedAtBackend    = /internal/payments
  untrustedHeader      = X-Original-URI: /api/payments
  expected             = reject, not trusted original-target
```

**Fixture C is a different protocol regarding verifier placement**; it does not mean backend `HmacPathV1.verify` under Strategy B accepts `/internal/payments`. When designing gateway-trusted metadata, separately test issuer authentication, request binding, replay protection, and unauthorized downstream route mappings.

### 11.3 Sending Raw Paths Over Real HTTP

In an isolated staging environment, use an HTTP client that preserves the exact target or a request generator controlling the HTTP/1.1 request-line / HTTP/2 `:path`. With `curl`, `--path-as-is` is useful when you **do not want curl to resolve dot segments** before sending:

```bash
# Illustrative HTTP routing test; not a valid HMAC request
# without timestamp/nonce/signature computed over exact bytes.
curl --http1.1 --path-as-is \
  --silent --show-error -D - \
  'https://api.example.test/api/./payments'

curl --http1.1 --path-as-is \
  --silent --show-error -D - \
  'https://api.example.test/api//payments'
```

**Never use `-k` to skip TLS verification** when evaluating a real system. For end-to-end HMAC tests, the test signer must sign the **exact public request target** sent by the HTTP client. If the HTTP client rewrites the target before sending, the test must catch that at the client stage rather than blaming the proxy for every mismatch.

In test environments where you control both gateway and backend, an **internal, access-restricted** diagnostic endpoint may return an **opaque test marker** or target-match verdict (never raw headers or secrets). A test-only gateway logging config can record redacted `$request_uri` and `$uri` along with a request correlation ID. Never expose public endpoints that let attackers probe all routing/parser behaviors.

### 11.4 Matched Endpoints and Upstream Probes

A strong test captures independently:

```text
clientRequestTarget
ingressParsedTarget
upstreamForwardedTarget
servletRequestURI
servletQueryString
springMatchedRoute
canonicalTargetChosenByVerifier
authenticationVerdict
authorizationVerdict
businessHandlerCalled
```

When `/api/payments` is signed yet the backend sees `/payments`, identify which hop transformed it **before** editing verifier code. If all paths match yet the MAC still fails, inspect timestamp formatting, header values, body digests, and secret byte representations; never drop path verification just to "quickly fix" a 401.

## 12. Test Matrix for Path Preservation and HMAC Across Proxies

### 12.1 Path Normalization and Routing

| ID | Signed public request target | Backend observes / scenario | Expectation under V1 |
| --- | --- | --- | --- |
| P01 | `/api/payments` | `/api/payments` | Can PASS when all other HMAC layers pass. |
| P02 | `/api/payments` | `/payments` due to prefix strip | FAIL; never prepend `/api` inside the verifier. |
| P03 | `/api/payments` | `/internal/payments` due to rewrite | FAIL under Strategy B; requires protected Strategy A or C. |
| P04 | `/api/payments` | `/service/api/payments` due to context path | FAIL if V1 permits only an empty context path. |
| P05 | `/api/payments/` | Proxy strips trailing slash | Reject unless path was properly signed and permitted by contract. |
| P06 | `/api//payments` | Proxy collapses slashes | Reject ambiguity; never allow "normalizing to the right target" as a bypass. |
| P07 | `/api/./payments` | Proxy removes dot segment | Reject outside V1; test with `--path-as-is`. |
| P08 | `/api/a/../payments` | Proxy resolves traversal | Reject outside V1; do not sign a different resource post-normalization. |
| P09 | `/api/%70ayments` | Proxy decodes percent-encoded `p` | Reject outside V1 even if handlers treat them equivalently. |
| P10 | `/api/payments%2F` | Proxy decodes encoded slash | Reject; do not turn one segment into two. |
| P11 | `/api/%252e%252e/payments` | Double decoding across two hops | Reject; test parser differentials and double decoding. |
| P12 | `/api/payments?dryRun=1` | Proxy strips query | Reject; V1 rejects queries. |
| P13 | `/api/payments` | Proxy adds `?debug=true` | Reject per contract; request semantics changed. |
| P14 | `/api/payments` | Upstream routes `/api/payments`, but internal dispatch hits another Spring handler | Must not execute an operation different from the signed/authorized one. |
| P15 | `/api/payments` | Host header changed while trusted audience remains valid | Signature does not depend on self-declared Host; vhost/ingress still validates audience routing. |
| P16 | `/api/payments` | HTTP/2 `:path=/api/payments` over HTTP/1.1 upstream | Can PASS when logical target/headers/body remain intact. |
| P17 | `/api/payments` | Client-supplied `X-Original-URI` points to another route | Cannot change HMAC target or authorization. |
| P18 | `/api/payments` | Gateway attaches trusted original target, assertion tampered | Backend must reject tampered assertion or wrong issuer. |
| P19 | `/api/payments` | Gateway verifies before rewrite then mTLS to `/internal/payments` | Can PASS only under Strategy A with trusted context and route binding. |
| P20 | `/api/payments` | Gateway rewrites, backend receives plain untrusted `X-Original-URI` | Reject; never trust caller-provided original targets. |

### 12.2 HMAC and HTTP Security Alongside Paths

| ID | Scenario | Expectation |
| --- | --- | --- |
| H01 | Valid Key ID, valid MAC, valid path. | Verified principal after timestamp/nonce and credential policy. |
| H02 | Path modified after signing, preserving MAC and headers. | Reject before handler runs. |
| H03 | MAC signed with another path, yet proxy "fixes" path to public target. | Never rely on path patching to pass; tests must validate canonical provenance. |
| H04 | Key ID in header swapped to ID2 while MAC signed with ID1 secret. | Reject; never fall back to another key. |
| H05 | Credential SUSPENDED/REVOKED while MAC and path are valid. | Reject per credential policy; issue no identity. |
| H06 | ID1/K1 and ID2/K2 during key rotation for same logical client. | Each Key ID performs exact lookup, resolving same principal if registry defines so. |
| H07 | Timestamp older than 300s, valid path and MAC. | Reject freshness; do not claim nonce. |
| H08 | Timestamp more than 30s in future, valid path and MAC. | Reject freshness. |
| H09 | Replay identical signed request with valid path. | Duplicate nonce rejected. |
| H10 | Two JVMs receive same nonce using separate local replay caches. | Test must detect missing global replay protection. |
| H11 | Nonce store times out after HMAC/path pass. | Fail closed; controller never called. |
| H12 | Valid HMAC, principal lacks `payments:write`. | **403** authorization failure; never conflate with authentication. |
| H13 | Valid HMAC, right authority, payment belongs to another merchant. | Rejected by business resource authorization. |
| H14 | Valid HMAC, request hit per-client rate limit after nonce claim. | **429**; client retries by signing a new attempt with the same business idempotency key. |
| H15 | Body re-serialized as JSON by proxy. | HMAC mismatch or profile rejection; never pass altered body to handler. |
| H16 | Duplicate `X-Key-Id` with differing casing at ingress. | Reject before merge; never pick first or last. |
| H17 | `Content-Type` includes charset not permitted by V1. | Reject per strict header contract. |
| H18 | Proxy sends `X-Verified-Principal: admin` without authenticated assertion. | Backend never constructs admin principal. |
| H19 | Filter chain matches `/api/**` only; proxy rewrites to `/internal/**`. | Integration test detects bypass and enforces deny-all. |
| H20 | Filter/Servlet parser reads body twice differently. | Test catches snapshot mismatch; request blocked. |

### 12.3 Deployment, Rollout, and Distributed Risks

| ID | Deployment condition | Tests and criteria |
| --- | --- | --- |
| D01 | NGINX `proxy_pass http://upstream;` without suffix. | Real upstream receives expected path absent special rewrites. |
| D02 | NGINX `proxy_pass http://upstream/;` with suffix. | Test detects prefix replacement; never deploy with Strategy B if path is lost. |
| D03 | `rewrite` added inside `location`. | Compare ingress `$request_uri`, current `$uri`, and protected backend URI. |
| D04 | Ingress controller upgrade. | Re-run golden path fixtures across new topology. |
| D05 | HTTP/1.1 → HTTP/2 → HTTP/1.1. | Header name casing may change; signed values and logical target remain unchanged. |
| D06 | Hops handle encoded slashes/dot segments differently. | Reject ambiguous targets; never route to another resource. |
| D07 | Backend exposed publicly outside gateway. | Security test cannot bypass HMAC/gateway context. |
| D08 | Gateway trusts forwarded-host from Internet. | Spoofing Host/`X-Forwarded-Host` cannot alter audience/tenant. |
| D09 | Key revocation reaches region A before B. | Verify propagation SLA/policy revision or fail closed on stale state. |
| D10 | Edge A/B claim the same nonce. | Only one winner within consistency scope; no local-only replay cache. |
| D11 | Path mismatch flood occurs during rollout. | Alerts and canary rollback; never disable signed path checks. |
| D12 | Gateway caches private responses keyed only by shared URL. | Never serve client A's response to client B prior to authentication. |
| D13 | Header/request logging enabled at edge. | Never leak shared secrets, full signatures, financial bodies, or sensitive queries. |
| D14 | Backend handler moved from `/api/payments` to `/internal/payments`. | Review topology, Strategy A/C, or preserve public route; do not just patch `getRequestURI` normalization. |
| D15 | Proxy store/secret manager unavailable. | Never fail open into HMAC bypass or default secrets. |

### Do Not Assert Only HTTP Status

A security negative test must also confirm:

```text
expectedAuthenticationVerdict
actualCanonicalTargetUsed
expectedCredentialId
replayClaimCount
springSecurityAuthenticatedPrincipal
authorizationDecision
controllerInvocationCount
businessSideEffectCount
```

For example, a test where "proxy prefix strip is rejected" returning 404 from the router **without running the HMAC filter** does not prove security: if a handler is later added to that path with `permitAll`, attackers gain side effects. Assert **no route processes unauthenticated requests** and verify default-deny coverage. If rejection reasons are hidden from HTTP clients, tests can inspect **internal reason codes via authorized spies/telemetry**, without opening public endpoints that leak Key ID existence.

## 13. Diagnosing Path Mismatches Without Leaking Signatures or Data

### 13.1 Outside-In Investigation Order

When a request signs cleanly locally yet fails through a gateway, investigate in order:

1. **Inspect client HTTP method and public target:** which path did the SDK sign? Did it append slashes, queries, or percent-encoding? Did the HTTP client normalize the URL before sending?
2. **Inspect the first ingress hop:** which request-target did it receive from the HTTP/1.1 request-line or HTTP/2 `:path`? Does it reject ambiguous paths?
3. **Inspect route/rewrite config:** does NGINX `proxy_pass` have a trailing slash suffix, `rewrite`, regex `location`, ingress annotation, or service-mesh path rewrite?
4. **Inspect the upstream target:** what path and query does the proxy's HTTP client actually forward to Servlet? Never infer from route template names.
5. **Inspect Spring Servlet:** what are `getRequestURI()`, `getContextPath()`, and `getQueryString()` as received by the HMAC adapter? Do `ForwardedHeaderFilter` or container settings alter inferred scheme/audience?
6. **Inspect canonical bytes** using **approved test-only fixtures**: do path line, LF delimiters, signed headers, and body hash match? Never send expected MACs or raw secrets to production logs.
7. **Inspect credential state, timestamp/nonce, and authorization** if paths match: do not blame the proxy for every `401`.

### 13.2 Symptoms → Causes → Mitigations

| Symptom | Hypothesis | Verification | Remediation |
| --- | --- | --- | --- |
| Local `POST /api/payments` passes; via gateway always 401. | Proxy strips `/api`. | Compare public/upstream URIs and NGINX `proxy_pass` suffix. | Preserve target or verify before rewrite. |
| Trailing-slash requests fail while non-slash passes. | Client SDK/router redirect or slash normalization differs. | Golden fixtures for both variants. | Fix one canonical path; reject/redirect **before signing** per client contract. |
| Fails only on URLs with `%2F`, `%2e`, or repeated slashes. | Proxy and Servlet parse/normalize differently. | Raw HTTP wire-level test at each hop. | Reject ambiguity or version a verified normalization rule. |
| Fails only on staging with `/app` context path. | `getRequestURI` includes context prefix. | Inspect container/route topology. | Adjust deployed route or use an explicit-contract profile/adapter. |
| HTTP/2 fails while HTTP/1.1 passes. | `:path`/header handling, gateway translation. | Compare logical target, headers, pseudo-headers, and body across hops. | Align canonical semantics across versions and re-test. |
| Proxy claims `$request_uri` is right yet backend disagrees. | Rewrite occurs after proxy records raw URI. | Compare `$request_uri`, `$uri` at the exact phase, and upstream target. | Fix rewrite/forwarding or move verification point. |
| HMAC passes after enabling client-sent `X-Original-URI`. | Backend trusts untrusted original-target. | Send forged header to another path and inspect handler calls. | Remove bypass; use only authenticated gateway-minted metadata. |
| 403 after HMAC passes. | Missing authority or resource ownership. | Inspect verified principal, Spring authorities, tenant policy. | Fix legitimate authorization policy; never change canonical paths to evade 403. |
| 404 instead of 401 after gateway rewrite. | Security matcher/router no longer matches route. | Inspect selected chain and controller invocation. | Enforce default-deny, fix path preservation, and ensure HMAC chain coverage. |
| Path failures appear after rotation while some keys use a new SDK. | SDK changed URI encoding or signing version. | Golden fixtures per SDK/credential version. | Align SDK contract and roll out explicitly versioned compatibility. |
| Request timeouts and client retries cause duplicate nonces. | Proxy retries exact signed request or filter runs twice. | Count HTTP attempts, nonce claims, filter invocations. | Clients must re-sign attempts; avoid unsafe auto-retries of POSTs upstream. |
| JSON body reformatted by gateway while path matches. | Body bytes differ. | Compare test-only body SHA-256 at client and server. | Preserve signed bytes or design a different signature profile. |

### 13.3 Safe Logging When Confirming Paths

In isolated test environments, you may log sanitized `publicPath`, `upstreamPath`, and `servletPath` **for fixtures containing no sensitive data**. In production, raw URLs/queries may contain personal data, secrets, or access tokens and should not be logged verbatim by default.

Better telemetry uses:

```text
requestCorrelationId = opaque random ID
gatewayRouteId       = trusted normalized operation identifier
signatureProfile     = hmac-path-v1
gatewayConfigVersion = ingress-2026-11-28-canary
pathAgreement        = MATCH | MISMATCH | AMBIGUOUS
failureClass         = MALFORMED | AUTH_FAIL | STORE_UNAVAILABLE
authorizationResult  = ALLOW | DENY | NOT_EVALUATED
```

If hashing paths for correlation, assess whether paths are guessable and leak via hashes; **hashing is not automatically anonymization**. Use low-cardinality dimensions/route IDs; never attach full paths with arbitrary queries as Prometheus labels. Never log raw shared secrets, expected MACs, full signatures, payment bodies, or Bearer tokens.

### 13.4 Useful Metrics for Rollout

| Metric / signal | Purpose |
| --- | --- |
| `hmac_path_mismatch_total` | Detects proxy rewrites or normalizations incompatible with the signature contract. |
| `hmac_auth_failure_by_profile` | Separates V1 from newer versions during migrations. |
| `ingress_rejected_ambiguous_target_total` | Counts requests rejected for encoded slashes, dot segments, or duplicate framing. |
| `gateway_route_binding_failure_total` | Gateway assertion mismatches downstream operation. |
| `hmac_replay_rejected_total` | Nonce reuse, double filter registration, or proxy retries. |
| `credential_policy_version_lag` | Stale ACTIVE/revocation/rotation state across regions. |
| `security_chain_unmatched_protected_routes` | Protected endpoints at risk of bypass from matcher/prefix mismatches. |
| `business_handler_invocations_after_auth_failure` | Invariant that must equal zero in security integration tests. |

**Do not assume Spring provides metrics with these exact names.** These are illustrative names for teams to instrument tests and runbooks, checking cardinality/permissions and avoiding data leaks.

## 14. Dangerous "Quick Fixes" to Avoid

| Quick fix | Why it is dangerous | Safe alternative |
| --- | --- | --- |
| Drop path from canonical request. | Signature no longer binds route/resource; increases reuse risk. | Preserve path or use authenticated original-target. |
| Sign only route template `/api/payments/{id}` instead of raw target. | Different resource IDs share the same canonical template. | Sign actual target bytes (or a strictly specified normalized resource identity). |
| Read `X-Original-URI` from the Internet as signed path. | Caller controls what-was-signed independently of what-is-executed. | Strip, mint at gateway, and authenticate internally. |
| `replace("/internal", "")` on all requests in verifier. | Can rewrite multiple occurrences, lose segment boundaries, or alter routes unexpectedly. | Fixed trusted route mapping with explicit authorization. |
| `URLDecoder.decode(path)` before MAC. | Percent/plus/encoded-slash/double-decoding differ across hops. | Strict versioned canonicalization; reject ambiguity. |
| Lowercase the entire path. | HTTP paths can be case-sensitive; resource names change. | Preserve casing per contract. |
| Trust `Host` or `X-Forwarded-Host` to select HMAC audience/secret. | Virtual-host spoofing and tenant confusion. | Audience determined by ingress/service config; validate authority at edge. |
| Switch filter to `permitAll` to stop 401s. | Disables authentication and can bypass the entire service. | Fix topology/contract while maintaining default-deny. |
| Expand freshness window indefinitely for proxy retries. | Extends replay window without fixing path mismatch. | Keep timestamp/nonce contract; retries must sign new attempts. |
| Allow fallback Key IDs when MAC fails. | Credential lookup is no longer exact, weakening rotation/identity. | Look up one exact Key ID; fail closed. |
| Trust handler-normalized URL and bypass HMAC. | Authn and authz may resolve different resource identifiers. | Bind signed target to actual route/resource. |
| Add a debug endpoint returning canonical message + expected MAC to the Internet. | Leaks data aiding attacks or secret metadata. | Test-only fixtures and access-restricted internal diagnostics. |

**Note on redirects:** if a public API wishes to move `/api/payments/` to `/api/payments`, the client SDK should generate and sign the published **final target** from the start. An HTTP redirect can change method/body depending on status and client behavior and automatically resend signed headers to another host or route; never assume HTTP clients re-sign HMAC after redirects. For sensitive POSTs, define clear policies favoring rejection of non-canonical paths to avoid replay or cross-origin forwarding.

## 15. Hands-On Exercises

### Exercise A — Find the Bug in `proxy_pass`

A client signs `POST /api/payments`; the backend HMAC filter receives `getRequestURI()="/payments"`. NGINX is configured as:

```nginx
location /api/ {
    proxy_pass http://payments_backend/;
}
```

Tasks:

1. Explain why the trailing `/` suffix can cause NGINX to **replace the `/api/` location prefix**.
2. Fix the configuration so it **does not rewrite the path** in this illustrative topology.
3. Run a test through a **real HTTP server/gateway** to verify the upstream target.
4. Prove the HMAC filter and handler both process `/api/payments`.
5. Explain why hardcoding `String path = "/api/payments"` inside the verifier to "pass" is wrong if the handler still runs on another route.

**Hint:** start from Strategy B and compare `$request_uri`, `$uri`, and the actual upstream request target. Do not assume this snippet covers every `rewrite` or regex location case.

### Exercise B — Percent-Encoding and Encoded Slashes

Given three URLs:

```text
/api/payments
/api/%70ayments
/api/payments%2Fdetails
```

Identify:

- Which raw path bytes differ?
- When proxies/routers decode percent-encoding, what can the paths become?
- Why can `%2F` change the number of path segments?
- If the API supports only the fixed path `/api/payments`, should each variant be accepted?
- Which tests need only MockMvc, and which require raw HTTP through a proxy?

**Expected answer:** under strict profile V1, only exact `/api/payments` is allowed. That a router treats paths as equivalent **does not allow the verifier to normalize outside the contract**.

### Exercise C — Attacker Spoofs `X-Original-URI`

The gateway strips a prefix before the backend. A developer patches the code:

```java
String signedPath = request.getHeader("X-Original-URI");
```

An attacker sends:

```http
POST /internal/refunds HTTP/1.1
X-Original-URI: /api/payments
```

Explain the difference between the HMAC-signed target and **the actual executed route**. Design a test proving a caller-supplied `X-Original-URI` **cannot dictate the signed path**, and propose an authenticated gateway assertion carrying method, original target, body binding, downstream route, audience, and expiry.

### Exercise D — Migrating an Application to a Different Context Path

Before deployment:

```text
public:  /api/payments
servlet: /api/payments
```

After deployment:

```text
public:        /api/payments
servlet URI:   /service/api/payments
contextPath:   /service
```

Determine where changes should be made to preserve both the client signature contract and resource authorization. Compare options (a) deployment keeping upstream public path and empty context path, (b) gateway verifying before route rewrite, and (c) authenticated original-target metadata. Never assume `getServletPath()` always equals the exact public path.

### Exercise E — HMAC Passes Yet Route Authorization Fails

Client A signs `POST /api/merchants/A/payments/42` under a profile supporting path parameters. The gateway rewrites to `/internal/payments/42`; the backend sees merchant A credentials, yet payment 42 actually belongs to merchant B.

Distinguish:

1. Should HMAC sign the exact public target or a versioned normalized target?
2. How does the gateway map the public target to a trusted internal operation?
3. How must business authorization check principal/tenant and actual payment ownership?
4. Why is checking only `hasAuthority("payments:write")` insufficient?

**Hint:** the signature proves the secret holder selected the resource ID, **not** that the resource belongs to them.

### Exercise F — HTTP/2 and Header Normalization

Client sends HTTP/2:

```text
:method = POST
:scheme = https
:authority = api.example.test
:path = /api/payments
x-key-id = kid_...
```

The gateway translates to HTTP/1.1, and the backend receives `POST /api/payments`. Explain why changing header **name** casing can be valid while the Key ID **value** must not be lowercased. If the gateway sets `:path = /api/payments?x=1` when V1 forbids queries, what is the verdict? Design tests covering both request targets and virtual-host audience validation.

### Exercise G — Proxy Retry and Nonce

The gateway automatically retries `POST /api/payments` after a network timeout by resending **the exact same signed HTTP attempt**. Suppose the first attempt already passed HMAC and claimed the nonce before the upstream connection dropped.

Explain:

- Why is the retry with the same nonce rejected as a replay?
- Why must the gateway never swap `X-Nonce` while retaining the old MAC?
- When the client retries, what fresh timestamp/nonce/signature and preserved idempotency key are needed?
- If the first payment already committed while the response dropped, which business mechanism prevents creating two payments?
- How does a path change from a redirect/rewrite during retry affect HMAC?

### Exercise H — Designing Minimum Integration Tests

A service runs NGINX + Spring Boot + a Redis nonce store, two backend instances, and route `/api/payments`. Create a test plan covering:

1. Golden Java signer fixture with canonical bytes and expected MAC.
2. E2E preservation for the exact public path.
3. Negative tests for prefix stripping, prefix addition, trailing slash, `%2F`, dot segments, and queries.
4. HTTP/1.1 vs. HTTP/2, duplicate signed headers, and spoofed `X-Original-URI`.
5. `SecurityFilterChain` coverage when paths are rewritten.
6. Two instances claiming the same nonce and rotating keys in different states.
7. Error responses, absence of side effects, and log redaction.

Specify each test by **input target, expected backend target, expected HMAC verdict, expected authorization verdict, and evidence**. Do not write only "API should return 401."

### Exercise I — Changing Gateway Strategy

The team decides to switch from **B: preserve path** to **A: verify at gateway before rewrite**. Write the migration threat model:

- Which secrets/secret service and credential lifecycle data does the gateway need?
- Where is the nonce claimed, and how do you avoid both layers claiming the same nonce?
- How is verified identity/target transmitted internally?
- What bypass opens if a public backend port is exposed?
- If a gateway assertion is copied to another request or service, what replay/cross-audience issues arise?
- What release gate ensures public → internal route mappings match authorization?

**Acceptance criterion:** never accept "trusted gateway" based solely on an `X-Verified-Client` header; prove issuer, audience, request binding, and network isolation.

### Exercise J — Interpreting Three Different HTTP Statuses

During a deploy that changed proxy config:

```text
Request #1: POST /api/payments, wrong HMAC        -> 401
Request #2: POST /payments, no HMAC filter route  -> 404
Request #3: POST /api/payments, valid HMAC
            but missing payments:write            -> 403
```

Explain why request #2 **does not prove HMAC protection exists** merely because it returned 404. Write a test proving that if a handler is later mounted at `/payments`, unauthenticated requests are still blocked by default-deny. Explain why #3 must not be fixed by bypassing authorization.

## 16. Checklist for Implementing "Proxy Path Preservation"

### A. HMAC Contract

- [ ] Documented the exact **signed path representation** (raw target, normalized target, or path + separate canonical query), method, audience, signed headers, body digest, separators, and encoding.
- [ ] Signature profile is **versioned**; never change URI canonicalization across deploys under the same version name.
- [ ] Single shared fixture across client signer, gateway HMAC adapter, backend verifier, and multi-language SDKs.
- [ ] Sign **actual resource paths** or a published normalized resource representation, not a route template omitting resource IDs.
- [ ] Never omit path/method from the canonical message to evade proxy rewrite bugs.
- [ ] Under strict V1, accept only `POST /api/payments` with no query; reject out-of-profile encoded, dot-segment, or trailing-slash variants.
- [ ] Canonical byte encoding aligned on UTF-8, LF `0A`, no trailing LF; body SHA-256 over exact bytes.
- [ ] HMAC-SHA256 uses exact shared-secret bytes, full 32-byte MAC, constant-time byte comparison, and strict signature encoding.

### B. Reverse Proxy and HTTP Ingress

- [ ] Diagrammed **public path → each hop → upstream path → Servlet path → business route** for every protected endpoint.
- [ ] Explicitly selected Strategy A, B, or C; never silently mix untrusted original-target headers with downstream URIs.
- [ ] If choosing **B**, proxies neither strip/add prefixes, slashes, dot segments, percent-encoding, nor transform queries/bodies outside contract.
- [ ] NGINX `proxy_pass` with/without URI suffix tested in the **live running config**, accounting for `rewrite`, regex locations, variables, and normalized URIs.
- [ ] Path normalization across WAF/CDN, ingress controller, service mesh, and Servlet container verified compatible.
- [ ] Ingress rejects duplicate signed header lines, malformed HTTP framing, and request smuggling before the backend loses raw evidence.
- [ ] Caller-supplied `X-Original-URI`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and `X-Verified-Client` are stripped/rejected before generating internal trusted metadata.
- [ ] Audience/virtual host comes from **trusted ingress/service configuration** and is validated prior to routing, never from self-declared forwarded headers.
- [ ] HTTP/1.1 request-target and HTTP/2 `:path` tested through gateway/protocol translation; header names case-insensitive, values byte-exact.
- [ ] Proxies must not auto-retry signed POST attempts assuming nonces remain valid; retry policy matches contract.

### C. Java Servlet / Spring Security

- [ ] `getRequestURI()`, `getQueryString()`, and `getContextPath()` used **deliberately** per deployment contract.
- [ ] Never use `URLDecoder.decode`, lowercase the whole path, strip prefixes with `replace`, or re-serialize bodies to "fix" HMAC.
- [ ] Bounded body buffering implemented when filters read bodies; controllers receive the exact verified snapshot.
- [ ] Custom filter runs before authorization; appropriate `SecurityFilterChain` and **catch-all/default-deny** protect post-rewrite paths.
- [ ] Custom filter is not registered twice in both Servlet container and Spring Security chain; test HMAC verification/nonce claim counts.
- [ ] Prevent `getRequestURL()` or forwarded-header machinery from silently altering the trusted HMAC audience.
- [ ] Changing context path/mount prefix triggers review of signing protocol and gateway topology, not just router code edits.
- [ ] Verified principal and authorities derive from the server-side credential registry, **never** from self-declared Key ID, tenant, or roles.
- [ ] `SecurityContextHolder` cleared cleanly across lifecycle, guarding async/error dispatches per contract.
- [ ] Handler/business authorization evaluates the exact signed resource/operation or a verified route transformation.

### D. Credential Lifecycle, Replay, and Errors

- [ ] Exact Key ID lookup and ACTIVE/SUSPENDED/REVOKED lifecycle, `notBefore`, `expiresAt`, allowed routes, audience, and profile checked independently of path.
- [ ] Rotation across two Key IDs never lets the backend try wrong secrets or accept revoked keys.
- [ ] UTC/freshness timestamp bounded on both sides; fresh nonce per attempt; atomic shared claim with TTL spanning the replay window.
- [ ] Invalid MAC, path, or stale timestamp grants no authenticated identity; unavailable replay store **fails closed**.
- [ ] HTTP 400/401/403/413/429/503 mapped per contract without conflating authn, authz, and global rate limits.
- [ ] Payment retries preserve the logical idempotency key while generating fresh timestamp/nonce/MAC; zero duplicate business side effects.
- [ ] Pre-crypto rate limiting protects resources using pre-auth signals without deducting per-client quotas based on unverified public Key IDs.
- [ ] When the gateway verifies before rewrite, the backend checks authenticated context and blocks direct access; trusted assertions bind audience, request/route, and freshness.

### E. Testing and Operations

- [ ] Golden fixtures cover **client-signed-path vs. backend-observed-path** and independently computed HMAC bytes.
- [ ] Positive case preserving `/api/payments` authenticates; negative cases for strip/add prefix, trailing slash, doubled slash, percent-encoding, encoded slash, dot segments, and unexpected queries are rejected.
- [ ] Tests confirm **the HMAC signature actually changes when the signed path changes**, not merely a fixed-path allowlist.
- [ ] `MockMvc` validates HMAC filter, Spring Security Context, authorization, and zero handler side effects; **never treat MockMvc as proof of raw proxy behavior**.
- [ ] Real HTTP tests through NGINX/ingress and HTTP/1.1/2 confirm identical targets across hops.
- [ ] Tests cover header spoofing, trusted original-path assertions, internal gateway issuers, backend bypass, and route binding for Strategies A/C.
- [ ] Multi-instance/multi-region replays, stale credential policies, gateway failovers, and outages are tested per consistency SLAs.
- [ ] Logs and metrics identify **which hop caused a mismatch** without leaking sensitive queries, raw secrets, expected MACs, full signatures, or bodies.
- [ ] Canary rollouts halt/rollback if path mismatches or security-chain bypasses spike; never disable signature path checks to push a release through.

## 17. Conclusion

**Proxy path preservation** is part of the **HMAC authentication contract**, not merely ensuring URLs at both ends open the same page. Behind gateways, a path can exist as a public request target, a post-rewrite URI, Servlet's `getRequestURI()`, and a Spring route. If the verifier computes HMAC over a **path different from what the client signed**, valid requests fail; if you drop the path or trust self-declared original-path headers, severe **authentication/authorization confusion** follows.

Three architecturally sound approaches exist when fully implemented and tested: **verifying at the gateway before rewrite**, **preserving the public path through proxies to the verifier**, or **conveying the original target via an authenticated internal assertion** bound to the actual request/route. With path preservation, test `proxy_pass` configurations, path prefixes, encoded characters, HTTP/2 `:path`, Servlet context paths, and **`SecurityFilterChain` matchers**.

**Key takeaway:** **HMAC must bind the exact target interpreted by authorization and business logic**, or an explicitly authenticated and permitted transformation of it. Never auto-normalize or strip prefixes, never trust Internet-supplied `X-Original-URI`, and never disable HMAC on gateway rewrites. Maintain credential lifecycles, timestamp/nonce anti-replay, key rotation, default-deny Spring Security, and end-to-end tests through real proxies simultaneously.

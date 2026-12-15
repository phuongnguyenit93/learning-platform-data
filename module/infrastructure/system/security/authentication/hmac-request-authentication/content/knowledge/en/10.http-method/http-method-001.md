# GET Requests in HTTP Authentication with HMAC

## 1. What is a GET request, and why does GET still need authentication?

**GET** is the HTTP method used to request the current representation of a resource. By HTTP semantics, GET is a **safe method**: the client is not requesting a business state change through this method. GET is also **idempotent** at the level of intended effect: multiple identical GET requests have the same intended effect as a single request. However, the server may generate logs, compute metrics, or perform internal side effects; "safe" does **not** mean "zero side effects," nor does it mean "no security needed."

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the goal is to design **HTTP request authentication using HMAC with a shared secret** and a **canonical request** containing the method, URI, headers, or body according to a signing contract. Learners need to know how to verify signatures, prevent replay with timestamps/nonces, manage key rotation, test proxy/gateway paths, and distinguish **authentication** from **authorization**. This lesson belongs to the **HTTP method** chapter and focuses specifically on **GET requests** in that model.

Example:

```http
GET /v1/accounts/A123/transactions?from=2026-11-01&limit=20 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The API may return transaction history, balances, personal information, or private documents. A GET request does not initiate a money transfer, yet it can still **read sensitive data**. The server needs to check *who is making the request* and *which resources that caller is permitted to view*. HMAC can authenticate the credential and protect the integrity of the signed request components; **authorization** then decides permission to read resource `A123`.

Distinguishing the properties:

| Property | What is special about GET? | Impact on HMAC |
| --- | --- | --- |
| **Safe** | Designed for read operations; does not request state changes. | Does not exempt authentication or read permissions. |
| **Idempotent** | Repeating the read operation does not change the intended effect of the operation. | Does not mean an old signature should be replayable indefinitely. |
| **Cacheable** | GET responses can be cached under HTTP caching rules. | Must prevent caches from returning another user's private data or bypassing authentication. |
| **Usually has no request body** | Content in a GET request has no generally defined semantics; many intermediaries do not support it or handle it differently. | The signing contract should choose **GET without a body**, using the SHA-256 of an empty byte array if a body digest line is included. |
| **May be automatically retried/prefetched** | Browsers, networking libraries, and proxies may resend or prefetch GET requests. | Replay-prevention nonces and retry behavior must be designed carefully. |

**Key rule:** GET is not a "public API" by default. A GET endpoint may require the same level of authentication, transport protection, and permission checks as POST or DELETE.

## 2. Which exact components of GET must be signed?

A signing approach based only on the query or body digest is insufficient. For GET, **the path and query are especially critical business content**: they typically identify the target entity, scope, filters, pagination, and returned data format.

Suppose the server receives:

```text
GET /v1/accounts/A123/transactions?from=2026-11-01&limit=20
```

If the signature does not protect the query, an attacker could try changing `limit=20` to `limit=10000` or `from=2026-11-01` to `from=2010-01-01` while the MAC still matches. If the signature omits the path, they could try `A123` -> `B999`. Even if authorization later blocks an unauthorized request, allowing a request to be modified undetected remains a flaw in the **integrity contract**.

For an HMAC-authenticated account read API, the following fields can be chosen:

| Field | Include in canonical GET? | Significance |
| --- | --- | --- |
| HTTP method `GET` | **Yes**. | Prevents a signature from being used with a different method on the same path/query. |
| Raw path | **Yes**. | Binds the exact route and resource, including the account ID. |
| Raw query | **Yes**. | Binds filters, pagination, sort, cursor, and parameters affecting returned data. |
| Origin/audience | **Yes**, or an equivalent binding via key/route policy. | Prevents reusing the signature for the wrong service or environment. |
| `Accept` | **Yes in the example**. | Binds the requested representation format if the API depends on this header. |
| `X-Key-Id` | **Yes**. | Lets the server look up the credential and constrain key scope. |
| `X-Signature-Version` | **Yes**. | Fixes the algorithm and canonicalization rules of the profile. |
| `X-Timestamp` | **Yes**. | Prevents changing the signing time without the secret. |
| `X-Nonce` | **Yes**. | Binds the nonce into the signature for replay checks. |
| Empty-body digest | **Yes in the example**. | Maintains a consistent canonical schema: hash of the empty byte sequence. |
| `X-Signature` | **No**. | The MAC is the **output** of signing, sent outside the signed message. |

For optional headers such as `If-None-Match`, `If-Modified-Since`, `Range`, or `Accept-Language`, you must decide whether they meaningfully affect content, policy, or permission scope. If the endpoint supports them, the contract should **sign them under explicit rules** or define equivalent controls. To keep the example focused, the contract below **does not support those optional headers**; the HTTP adapter will reject them before the verification step.

**Do not mechanically sign every header.** Headers such as `Connection`, `Transfer-Encoding`, or `Content-Length` can be altered across hops by the HTTP stack/gateway. Sign fields whose end-to-end values are stable and consequential, while ensuring unsigned parts **cannot alter the meaning of the verified request**.

## 3. GET without a body: which digest is used?

In a unified signing protocol across GET and POST, a `bodyDigest` line can be kept for all methods. For **GET with no request body**:

```text
bodyBytes = byte[0]
SHA-256(bodyBytes)
= e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

This is the standard digest of an empty byte array. It is **not** equal to an empty string, `null`, the hash of `"{}"`, or the hash of a newline character. If a client signs with the standard empty digest while the server omits the digest line entirely in canonical GET, the two sides will produce different MACs.

Different options can exist across different protocols:

- **Always include the digest line:** bodyless GET uses SHA-256(empty); convenient when all methods share the same canonical schema.
- **Omit the digest line for GET:** also feasible if the contract is versioned and specified precisely; neither side may guess.
- **GET with a body:** avoid in new APIs unless truly necessary and backed by an end-to-end client/proxy/server contract. Content in GET has no universal semantics in HTTP; some components will reject it or handle it inconsistently, increasing the risk of request parsing discrepancies.

In this lesson, **GET is required to have no body**, and the canonical request still contains the `SHA-256(empty)` line. Do not send `Content-Type` just to sign an empty body: because there is no payload to parse, the example contract **has no signed `Content-Type`**, though it does have a signed `Accept` header to request a JSON response.

## 4. Example signing contract: HMAC-GET-V1

Consider a request to fetch 20 transactions for account `A123` starting in early November:

```http
GET /v1/accounts/A123/transactions?from=2026-11-01&limit=20 HTTP/1.1
Host: api.example.test
Accept: application/json
X-Key-Id: client-a-2026-11
X-Signature-Version: hmac-get-v1
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: Y0Qh5tWuN6oR3jXp8cz7KA
X-Signature: <64 lowercase hex characters>
```

**This is a self-defined illustrative protocol**, not a universal signing standard for all APIs. Assume the client and server have agreed that:

1. `hmac-get-v1` maps strictly to **HMAC-SHA256**, full 32-byte MAC, transmitted as 64 lowercase hex characters. The server allows this version only if the credential is authorized for it.
2. The method must be `GET`. The exact raw target is `/v1/accounts/A123/transactions?from=2026-11-01&limit=20`. Do not automatically sort query parameters, decode/re-encode the path, or convert `%2F` into `/`.
3. The origin is bound to `https://api.example.test` from **trusted destination configuration**. The server must match the audience against the route and credential, never blindly trusting caller-supplied `Host`/`X-Forwarded-Host`.
4. The `Accept` header is required to have the **single** value `application/json`. The signed headers `X-Key-Id`, `X-Signature-Version`, `X-Timestamp`, and `X-Nonce` must be **single-valued**, valid, and free of CR/LF.
5. GET **has no body**. The digest line is always the 64 lowercase hex characters of `SHA-256(empty)`. If the HTTP adapter sees a GET payload, it rejects the request rather than stripping the body and verifying a different request.
6. The canonical message consists of the lines below joined by **LF** (`0A`), UTF-8 encoded, with **no trailing LF**:

```text
HMAC-GET-V1
GET
https://api.example.test
/v1/accounts/A123/transactions?from=2026-11-01&limit=20
accept:application/json
x-key-id:client-a-2026-11
x-signature-version:hmac-get-v1
x-timestamp:2026-11-28T02:05:00Z
x-nonce:Y0Qh5tWuN6oR3jXp8cz7KA
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Final signature:

```text
signatureHex = lowercaseHex(
    HMAC-SHA256(sharedSecretBytes, UTF8(canonicalMessage))
)
```

**Do not sign `X-Signature`** because it is the output MAC. Do not place the shared secret in the request or query string. The server selects the secret using `X-Key-Id` from a trusted secret store and reconstructs the canonical bytes itself from the **actually received** request.

### Avoiding ambiguity when canonicalizing URIs

Signature mismatch errors often stem from URI representation rather than the HMAC algorithm:

| Two request targets | How can they be interpreted differently? |
| --- | --- |
| `?a=1&b=2` and `?b=2&a=1` | The queries have the same parameter pairs but **different raw bytes**; some apps even depend on order. |
| `?tag=a&tag=b` and `?tag=b&tag=a` | Duplicate parameters may be interpreted by frameworks as "take first", "take last", or take both. |
| `/files/a%2Fb` and `/files/a/b` | A percent-encoded slash may be decoded by a proxy into `/` and change the resource. |
| `?q=a+b` and `?q=a%20b` | With form-encoded parsers, `+` may become a space; the raw query differs. |
| `/path%2fpart` and `/path%2Fpart` | Different percent-encoding hex case yields different bytes even though a router may decode them identically. |
| A URL with `#fragment` | The fragment is a client-side component and **is not sent in the HTTP request target**; do not include it in the outbound request's canonical string. |

Therefore, you must decide whether to use the **raw target** or a representation normalized according to a specific standard; the client, gateway, server, and handler must all agree. The illustrative contract chooses **preserving the raw target**, while the endpoint also rejects duplicate query parameters or unsupported characters when needed. Do not sign one target and let the router process another.

## 5. Java 17+: client generating an HMAC signature for GET

The example below uses the standard JDK `HttpClient`, default TLS verification, **no automatic redirects**, and sends only GET **without a body**. The URI is fixed in the demo environment to avoid turning a signing API into a signing oracle for arbitrary hosts.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedGetClient {
    private static final URI ENDPOINT = URI.create(
            "https://api.example.test/v1/accounts/A123/transactions"
            + "?from=2026-11-01&limit=20");
    private static final String AUDIENCE = "https://api.example.test";
    private static final String KEY_ID = "client-a-2026-11";
    private static final String VERSION = "hmac-get-v1";
    private static final HexFormat HEX = HexFormat.of();

    public static HttpResponse<byte[]> getTransactions(byte[] secret)
            throws Exception {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Invalid demo key");
        }
        if (!"https".equalsIgnoreCase(ENDPOINT.getScheme())
                || !"api.example.test".equalsIgnoreCase(ENDPOINT.getHost())
                || (ENDPOINT.getPort() != -1 && ENDPOINT.getPort() != 443)
                || ENDPOINT.getUserInfo() != null
                || ENDPOINT.getFragment() != null) {
            throw new IllegalArgumentException("Untrusted origin");
        }

        String rawTarget = ENDPOINT.getRawPath()
                + (ENDPOINT.getRawQuery() == null
                    ? "" : "?" + ENDPOINT.getRawQuery());
        String timestamp = Instant.now().truncatedTo(ChronoUnit.SECONDS).toString();
        byte[] nonceBytes = new byte[24];
        new SecureRandom().nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);

        byte[] emptyDigest = MessageDigest.getInstance("SHA-256")
                .digest(new byte[0]);
        String canonical = String.join("\n",
                "HMAC-GET-V1",
                "GET",
                AUDIENCE,
                rawTarget,
                "accept:application/json",
                "x-key-id:" + KEY_ID,
                "x-signature-version:" + VERSION,
                "x-timestamp:" + timestamp,
                "x-nonce:" + nonce,
                HEX.formatHex(emptyDigest));

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        String signatureHex = HEX.formatHex(
                mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8)));

        HttpClient http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build(); // Default TLS certificate and hostname verification
        HttpRequest request = HttpRequest.newBuilder(ENDPOINT)
                .timeout(Duration.ofSeconds(15))
                .header("Accept", "application/json")
                .header("X-Key-Id", KEY_ID)
                .header("X-Signature-Version", VERSION)
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", signatureHex)
                .GET() // GET with empty body per contract.
                .build();

        return http.send(request, HttpResponse.BodyHandlers.ofByteArray());
    }
}
```

`api.example.test` is only an illustrative hostname; to run integration tests, replace it with a real endpoint having a valid TLS certificate and a contract-compliant backend. `secret` is supplied to the method from a secure secret store, not hard-coded in source, logs, or headers. In real applications, do not assemble URLs from untrusted user fragments without controlling origin, query encoding, and service scope.

**If a request times out and must be retried**, the client must treat this as a **new transmission**, generate a new timestamp/nonce, and re-sign the canonical message. Replaying the exact same `X-Nonce` header can be rejected by the nonce store even though GET is read-only and idempotent. Do not automatically switch to POST or redirect to another hostname and reuse the old signature.

## 6. Java 17+: verifier checking GET on the server

The server must not accept a raw canonical string sent by the client and verify against that. It must build the canonical string from the **method, raw target, signed header values, and body snapshot** of the actually received request, while also checking route/audience and credential scope against trusted configuration. The following example assumes the HTTP adapter:

- Enforces **exactly one** `Accept`, `X-Key-Id`, `X-Signature-Version`, `X-Timestamp`, `X-Nonce`, and `X-Signature`; rejects duplicates and CR/LF injection.
- Disallows a body, `Content-Type`, `Content-Encoding`, `Range`, or conditional headers on GET requests in this demo contract; does not strip them if a downstream layer would still process them.
- Supplies the method/raw target with the exact bytes the router actually uses; `trustedAudience` metadata must come from a trusted ingress route.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.HexFormat;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedGetVerifier {
    private static final String AUDIENCE = "https://api.example.test";
    private static final String VERSION = "hmac-get-v1";
    private static final String RAW_TARGET =
            "/v1/accounts/A123/transactions?from=2026-11-01&limit=20";
    private static final Duration MAX_SKEW = Duration.ofMinutes(5);
    private static final Duration NONCE_TTL = Duration.ofMinutes(11);
    private static final HexFormat HEX = HexFormat.of();

    // Headers are verified by the HTTP adapter to be single-valued and unambiguous.
    public record Request(
            String method, String rawTarget, String trustedAudience,
            String accept, String keyId, String version,
            String timestamp, String nonce, byte[] body,
            String signatureHex) {}

    public record Credential(
            byte[] secret, boolean active, String allowedAudience,
            Set<String> allowedVersions) {}

    public interface CredentialStore {
        Credential find(String keyId);
    }

    public interface NonceStore {
        // Atomic insert-if-absent on a shared store, with TTL.
        boolean claim(String keyId, String nonce, Duration ttl);
    }

    public static boolean verify(Request r, CredentialStore keys,
                                 NonceStore nonces, Clock clock)
            throws GeneralSecurityException {
        if (r == null || r.method() == null || r.rawTarget() == null
                || r.trustedAudience() == null || r.accept() == null
                || r.keyId() == null || r.version() == null
                || r.timestamp() == null || r.nonce() == null
                || r.body() == null || r.signatureHex() == null) return false;

        // Demo contract supports only one GET route, with no body.
        if (!"GET".equals(r.method())
                || !RAW_TARGET.equals(r.rawTarget())
                || !AUDIENCE.equals(r.trustedAudience())
                || !"application/json".equals(r.accept())
                || !VERSION.equals(r.version())
                || !r.keyId().matches("[A-Za-z0-9._-]{1,128}")
                || !r.nonce().matches("[A-Za-z0-9_-]{16,128}")
                || r.body().length != 0
                || !r.signatureHex().matches("[0-9a-f]{64}")) return false;

        Instant issued;
        try {
            issued = Instant.parse(r.timestamp());
        } catch (DateTimeParseException ex) {
            return false;
        }
        if (issued.getNano() != 0
                || !issued.toString().equals(r.timestamp())
                || Duration.between(clock.instant(), issued)
                        .abs().compareTo(MAX_SKEW) > 0) return false;

        Credential key = keys.find(r.keyId());
        if (key == null || !key.active()
                || key.secret() == null || key.secret().length == 0
                || !AUDIENCE.equals(key.allowedAudience())
                || key.allowedVersions() == null
                || !key.allowedVersions().contains(VERSION)) return false;

        String bodyHash = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        String canonical = String.join("\n",
                "HMAC-GET-V1",
                r.method(),
                AUDIENCE,
                r.rawTarget(),
                "accept:" + r.accept(),
                "x-key-id:" + r.keyId(),
                "x-signature-version:" + r.version(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                bodyHash);
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key.secret(), "HmacSHA256"));
        byte[] expected = mac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));
        byte[] provided = HEX.parseHex(r.signatureHex());
        if (!MessageDigest.isEqual(expected, provided)) return false;

        // Replay protection must use atomic storage. Claim only after HMAC passes.
        return nonces.claim(r.keyId(), r.nonce(), NONCE_TTL);
        // After returning true, the HTTP handler MUST still verify the caller's
        // authorization for account A123 and the returned data.
    }
}
```

**Limitations of the illustrative verifier:** it supports only a single fixed `rawTarget` to avoid bringing a full URL parser and account authorization engine into the lesson. A real system must extract the account ID from the verified route and check that the caller has read permission for that ID, even when the MAC is valid. Determining an empty body and forbidding optional headers must be enforced at the **HTTP adapter**. Exceptions from the secret store or nonce store must be handled **fail closed** at the calling layer, never converted into a successful request.

## 7. Replay, retry, and idempotent GET: not the same concept

A signed GET does not by itself prevent someone from capturing the exact request and resending it. When the fields are unchanged, the HMAC result still matches:

```text
same method + target + signed headers + timestamp + nonce + body digest
                         |
                         v
                 same canonical bytes
                         |
                         v
                 same HMAC (with same key)
```

With **replay protection** via timestamp/nonce:

1. The client generates a fresh random nonce for each transmission and signs both the timestamp and the nonce.
2. The server checks the clock window (for example ±5 minutes) and performs an **atomic insert-if-absent** on `(keyId, nonce)` in shared storage.
3. The first valid request claims the nonce successfully; subsequent requests with the same nonce are rejected, even though the HMAC still matches.
4. If the client retries a read request after a timeout, it should **generate a new nonce and re-sign**. You should not blindly retry every GET if the response has side effects or business limits have not been properly designed.

**Note:** a nonce store typically cannot distinguish the original request from a relayed copy **that arrives first**. Therefore, replay protection does not replace TLS, hostname verification, and secret management. Furthermore, an expensive GET query can be abused using **multiple freshly signed valid requests**; replay protection does not replace rate limiting, quotas, and authorization.

### GET, idempotency, and caching

`GET` is idempotent in terms of requested semantics, but:

- The signature and nonce are bound to **each transmission**, not a business idempotency key.
- Read data can change over time; two valid GETs for the same target can return different responses.
- Conditional GET with `If-None-Match`/ETag and `304 Not Modified` requires an appropriate signing profile and caching policy. The demo contract **does not allow** signed requests to carry arbitrary conditional headers.
- Some SDKs/proxies automatically follow GET redirects or retry requests; when using single-use-nonce HMAC, that automatic behavior must be configured so it does not silently resend an old signature or forward a signature to a new origin.

## 8. Cache, CDN, and proxy/gateway: GET-specific risk points

GET is a method commonly cached. This introduces **another trust boundary** beyond the HMAC verifier.

```mermaid
sequenceDiagram
    participant C as Client
    participant CDN as CDN / shared cache
    participant G as API Gateway
    participant A as Backend verifier

    C->>CDN: GET + X-Key-Id + HMAC
    alt Cache returns response immediately
        CDN-->>C: Cached response
        Note over CDN,A: Backend may never see the request
    else Cache miss / bypass
        CDN->>G: Forward request
        G->>A: GET over trusted upstream
        A->>A: HMAC + replay + authorization
        A-->>G: Response and Cache-Control
        G-->>CDN: HTTP response
        CDN-->>C: HTTP response
    end
```

If a CDN caches a response containing account `A123` transactions using a cache key consisting only of the URL, another user calling the same URL could receive that response **without the backend re-checking the signature and permissions**. HMAC at the origin **does not** protect a response served by a cache in front of the origin.

For GET endpoints containing private data, the straightforward approach is:

```http
Cache-Control: no-store
```

At the same time, inspect the **CDN/reverse proxy configuration** to ensure it does not cache this endpoint and does not allow cached results to bypass authentication. `private` only restricts shared caches in certain contexts; `no-store` is clearer when sensitive responses must not be retained in caches. Headers are part of HTTP policy, not the sole line of defense against a misconfigured cache.

When authenticated GET responses genuinely need to be cached, you must design explicitly for it:

- The cache key and caching conditions must match **caller identity/authorization scope**, representation, and data policy.
- Place a **trusted enforcement point before a cache hit** if every request must be authenticated/nonce-checked; or restrict caching to public data that does not require HMAC.
- Handle `Vary`, ETag, `If-None-Match`, `Range`, and invalidation consistently; do not assume `Vary: X-Key-Id` alone is safe for multi-tenant data.
- Do not log shared secrets or sensitive data in URLs/cache keys; determine precisely which headers can appear in edge/CDN logs.

### Gateway transformations to check

| Transformation | Risk | Mitigation |
| --- | --- | --- |
| Gateway rewrites path prefix | Signature mismatch, or route handles an unsigned resource. | Verify at a boundary that knows the signed raw target; define a trusted mapping. |
| Proxy sorts query or decodes `%2F` | Client and verifier build different canonical bytes. | Preserve the raw target or specify a shared canonicalizer, verified with golden fixtures. |
| `Host` / `X-Forwarded-Host` added/modified | Audience spoofed or routed to wrong service. | Do not trust client-supplied forwarding headers; match against route and key scope. |
| Proxy adds conditional GET headers | Changes response without being reflected in MAC. | For the demo contract, reject these headers; extended profiles must sign/control them. |
| CDN caches GET before HMAC verification | Sensitive response served to another caller. | Bypass cache/`no-store` or enforce authentication/authorization at the edge with equivalent policy. |
| Redirect `301/302/307/308` | SDK may resend the request or leak headers to another host. | Disable auto-redirect on client for signed GET; verify target and re-sign per policy. |

**Do not fix signature mismatches by dropping method/path/query from the canonical request.** Inspect the exact bytes before and after the gateway, then fix the contract/routing. HTTPS verifies the public server endpoint; if TLS terminates at the gateway, the upstream connection to the backend also needs an appropriate trusted channel.

## 9. Should HMAC be passed in a GET query string?

For APIs where the client controls HTTP headers, **send the signature, key ID, timestamp, and nonce in headers** as in the example above. Avoid placing the shared secret in the query string, fragment, or response. Query URLs are much more likely to be recorded in **access logs, analytics, browser history, referrers, or cache keys** than dedicated headers, and HMAC does not encrypt the signed data.

Some systems use **pre-signed URLs** for browser file downloads where setting headers is inconvenient. That is **a different design**, not simply moving `X-Signature` into the query string while keeping the same contract:

- The signature must protect the method, URL/destination, expiry, key scope, and relevant parameters; there must be a query canonicalization rule that excludes **the signature parameter itself**.
- You must restrict TTL, audience, permitted accessor, and download permissions; consider one-time-use if risk warrants/permits it, though that complicates caching and retries.
- A signed URL typically acts as a **bearer capability** during its validity window: anyone holding the URL can use it within the granted scope even without knowing the secret.
- Watch out for logs and unintended URL sharing; do not treat a pre-signed URL as equivalent to shared-secret client authentication.

For this lesson's account-reading endpoint, **use HMAC headers and TLS**, not query-string signatures.

## 10. Test matrix for HMAC-signed GET requests

A good **golden fixture** set contains test secret bytes, raw request target, all signed header values, the canonical string (or hex of canonical UTF-8 bytes), expected MAC, and verification outcome. Run the fixtures through the client, gateway, and backend.

| Case | Expected outcome |
| --- | --- |
| Valid GET, standard empty-body digest, active key, fresh timestamp, unused nonce. | HMAC passes; proceed to account authorization. |
| Change `GET` to `POST` while keeping the signature. | Rejected because method violates contract or MAC differs. |
| Change account `A123` to `B999` in path. | Old MAC rejected; even if re-signed validly, must check permission for `B999`. |
| Change `limit=20` to `limit=200` or change `from` while keeping MAC. | Canonical string no longer matches. |
| Reorder query parameters or change percent-encoding. | Different raw target; HMAC fails if contract signs raw bytes. |
| Add duplicate query key, empty query, or invalid path. | HTTP adapter/route policy handles per published rules, without guessing. |
| Send a body in GET when contract requires empty. | Rejected; do not silently discard the body. |
| Hash `"{}"` instead of SHA-256(empty). | Signature mismatch. |
| Missing/duplicate `Accept`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature-Version`. | Rejected before constructing a canonical request from ambiguous data. |
| MAC in Base64 or hex that is not 64 lowercase characters. | Rejected for invalid encoding/length under contract. |
| Timestamp outside window; replay exact request with same nonce. | HMAC may still match, but replay layer rejects. |
| Revoked key, disallowed version, or mismatched audience. | Rejected per credential policy. |
| Valid MAC, but caller lacks read permission for account `A123`. | Authorization rejects. |
| GET request includes `Range` or `If-None-Match` unsupported by profile. | Rejected per contract; do not alter semantics outside signed fields. |
| Gateway rewrites URL or CDN serves cache hit before verifier. | Tests catch canonical mismatch or security bypass; fix configuration. |
| SDK automatically follows redirect to another hostname. | Must not forward signature to unfamiliar target; require re-signing after verifying allowed target. |
| All headers and MAC valid, but nonce storage fails. | Fail closed; do not process as a successful request. |

### Hands-on exercises

1. For the sample request, compute `SHA-256(empty)`, build `HMAC-GET-V1` with exact LF delimiters, and obtain the MAC using JCA `Mac.doFinal`. Print the **hex of canonical bytes** to verify newlines.
2. Change `limit=20` to `limit=50`; verify that the old signature is rejected even though the method and key remain unchanged.
3. Route the request through a gateway rewriting `/v1/accounts/` to `/accounts/`. Determine where verification must occur and which route metadata needs protection.
4. Send the same HMAC request twice with the same nonce; distinguish the outcomes of **signature verification** and **replay protection**. Then resend with a new nonce and new signature.
5. Simulate two callers with permissions to different accounts using the same GET URL. Test whether caching can leak responses across callers; configure `no-store` responses and verify at the CDN.

## 11. Signed GET design checklist

- [ ] GET is used for read behavior; do not use GET to create transactions, delete resources, or perform client-requested business state changes.
- [ ] Signing contract protects **GET method, raw path, query, audience, signed headers, and body digest** with explicit encoding/order/delimiters.
- [ ] Bodyless GET is explicitly specified; if a body digest line is still included, use **SHA-256(empty)** and never drop the digest line arbitrarily.
- [ ] Key ID, signature version, timestamp, and nonce all have valid values, are signed, and are verified by the server against key scope and profile.
- [ ] Server recomputes the canonical request from the actually received request; compares MAC bytes with an appropriate function and never falls back to weak algorithms.
- [ ] Nonce store uses **atomic insert-if-absent** across instances; retries must carry a new nonce/signature per policy.
- [ ] After HMAC, check **authorization** against the specific resource, rate limits, and protections against expensive queries.
- [ ] Control caches/CDNs: never cache private responses prior to authentication; consider `Cache-Control: no-store` and test the real edge path.
- [ ] Prevent redirects from leaking signed headers to a new host; never put secrets in URLs; distinguish pre-signed URLs from HMAC headers.
- [ ] Test URI parsers, duplicate queries, percent-encoding, optional headers, proxy rewrites, TLS, and rolling key rotation.

**Key takeaway:** For **GET requests**, HMAC must bind **the exact method and the resource being read**, especially the **path/query**. The signing contract must specify how bodyless GET is represented, how signed headers and timestamp/nonce are checked, and the server must still enforce **authorization**. Because GET can traverse caches/CDNs, redirects, and retries, protecting the request at the backend is **not enough** if the HTTP path allows caches to serve sensitive data or alters the request before verification.

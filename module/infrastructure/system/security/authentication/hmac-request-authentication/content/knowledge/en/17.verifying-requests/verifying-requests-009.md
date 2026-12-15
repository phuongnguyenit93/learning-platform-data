# Producing the Authentication Result When Verifying an HTTP Request with HMAC

In an HMAC HTTP request authentication system, comparing `MessageDigest.isEqual(expectedTag, suppliedTag)` returns a boolean. Yet **that boolean is not a complete authentication result**: the request could have a valid MAC while its timestamp is expired, its nonce is spent, its credential is revoked, its audience is wrong, or an HTTP gateway routed the request to a different resource than the signed data.

**Producing the authentication result** is the step of turning a multi-condition verification pipeline into a **strongly typed security outcome**, issuing a trusted identity only when every authentication condition passes. That outcome is then passed to authorization, business logic, auditing, and HTTP response mapping without leaking the shared secret or MAC.

This lesson belongs to the **Verifying Requests** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module scope covers designing HTTP authentication via **HMAC with a shared secret**, canonical requests containing method, URI, headers, or body per signing contract; signature verification, replay protection via timestamp/nonce, key rotation management, proxy/gateway testing, and **distinguishing authentication from authorization**. This lesson focuses on the verifier's output, when the principal is created, and how to ensure downstream layers do not misuse that result.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why `MAC_VALID = true` is insufficient to return `Authenticated` for an HTTP request.
2. Design an `AuthenticationResult` model with **Authenticated**, **Rejected**, and **Unavailable** branches (infrastructure failures must never be treated as successful authentication).
3. Define the preconditions for **creating a principal**: ACTIVE credential, valid audience/policy, canonical request, full HMAC, valid timestamp, and **atomic nonce claim**.
4. Distinguish **untrusted** data from `X-Key-Id` from trusted metadata obtained from the verified credential registry.
5. Propagate the authentication result into filters/gateways and internal security contexts without trusting client-supplied identity headers.
6. Write a Java 17 example featuring a `sealed interface` result, HMAC-SHA256, and an in-memory nonce store to test success, replay, tampering, expiration, missing credentials, and store unavailability.
7. Separate mapping of authentication failures from **403 authorization**, business errors, and operational failures; verify consistency across proxies/gateways.

## 2. What Is an Authentication Result?

An **authentication result** is a structured conclusion emitted by a specific request verifier—not a copy of the request and not a client-declared "identity".

Conceptually:

```text
authenticate(httpRequest, credentialRegistry, nonceStore, clock)
    ├── Authenticated(principal, credentialRef, scheme, verifiedAt)
    ├── Rejected(reasonCode)
    └── Unavailable(serviceFailureCode)
```

Meaning of the three branches:

| Branch | When Emitted? | Trusted Principal Present? | Next Layer |
| --- | --- | --- | --- |
| **Authenticated** | ACTIVE credential/matching audience; valid signature over canonical bytes; fresh timestamp; nonce claimed successfully; auth policies satisfied. | **Yes**, constructed from verified registry. | Proceed to **authorization**, validation, and business logic. |
| **Rejected** | Malformed request, invalid key ID, wrong signature, expired timestamp, or duplicate nonce. | **No**. | Reject; zero business side effects. |
| **Unavailable** | Unable to complete verification due to secret manager/provider/nonce store or other trusted dependency failure. | **No**. | **Fail closed**, return service error and alert operations. |

**Design choice of this lesson:** splitting results into three branches distinguishes **"checked and failed"** from **"unable to check"**. Other systems may use different class names or states, yet must uphold the invariant: **no failure path ever defaults to authenticated**.

### Why Not Return Just a `boolean`?

```java
boolean valid = verifyHmac(request);
if (valid) {
    processBusiness(request); // WRONG if skipping freshness, nonce, and authz
}
```

This style tempts callers into reading `valid` as "permitted to execute". Meanwhile, `verifyHmac` may have checked only byte-level MAC validity without knowing whether the key is active, the nonce was spent, or the client has permission on the endpoint. An `Authenticated` object instantiated **only after all authentication gates pass** clarifies the trust boundary; authorization still remains independent.

## 3. Sequence of Preconditions Before Creating `Authenticated`

Suppose an API exposes `POST /v1/orders` under `HMAC-SHA256-V1`. A secure pipeline passes through these gates:

| Gate | Mandatory Check | On Failure |
| --- | --- | --- |
| **1. HTTP ingress** | Valid framing; singleton signed headers and signature; method/raw target/body per contract; size limits; no ambiguity. | `Rejected`, never pass invalid request to business logic. |
| **2. Credential** | `X-Key-Id` exists in registry; key ACTIVE, unrevoked/unexpired; matching audience, protocol version, and client. | `Rejected`; do not attach principal. |
| **3. Canonical request** | Server **builds itself** UTF-8 bytes from method, raw URI/query, signed headers, SHA-256(raw body), timestamp, nonce, and audience. | `Rejected` if data cannot be canonicalized per contract. |
| **4. MAC** | Strict decode of full 32-byte HMAC-SHA256 signature; compute expected MAC with **exact secret** and compare bytes securely. | `Rejected`; never consume nonce for an invalid signature. |
| **5. Freshness** | Signed UTC timestamp within allowed time window; valid nonce format. | `Rejected` as expired or non-fresh. |
| **6. Replay** | **Atomically** claim `(audience, keyId, nonce)` in shared store prior to side effects. | `Rejected` if spent; `Unavailable` if store is down. |
| **7. Publish result** | Read `clientId`, `tenantId`, and trusted metadata from registry; construct `Authenticated` without secrets. | Executed only when **all six prior gates pass**. |
| **8. Authorization** | Is principal permitted for the actual **method + resource + tenant + field/scope** being processed? | `403` or authorization error; **never** turn authentication result into "unauthenticated". |

Verifying MAC **before claiming the nonce** limits the ability of someone without the secret to burn legitimate nonces or flood the nonce store with forged requests. Systems still need rate limiting, quotas, body limits, and registry protection against high-volume requests.

### Intermediate Per-Stage States Are Not the Final Result

```text
signatureFormatOk   = true
credentialExists    = true
macMatches          = true
timestampFresh      = false
nonceClaimed        = false

AuthenticationResult = Rejected(EXPIRED_REQUEST)
```

Even when the MAC matches, **never return Authenticated** before freshness and nonce claim complete. If the nonce store goes down, the proper outcome is **Unavailable**, never `Authenticated` carrying a `replayCheckSkipped=true` flag.

## 4. From Which Trusted Source Is the Principal Created?

A request may carry:

```http
X-Key-Id: partner-a-202611
X-Client-Id: admin
X-Tenant-Id: tenant-root
X-Authenticated-Client: root-user
```

All of these are **externally supplied data** upon arrival. `X-Key-Id` serves as the **credential lookup key**, yet **does not authenticate identity**. Headers like `X-Client-Id`, `X-Tenant-Id`, and `X-Authenticated-Client` do not become trustworthy simply because the client included an HMAC.

The trusted registry may hold:

```text
keyId:       partner-a-202611
clientId:    partner-a
tenantId:    tenant-42
audience:    orders-api-prod
scheme:      HMAC-SHA256-V1
status:      ACTIVE
secret:      <managed by secret manager>
scopes:      [orders:read, orders:create]
```

Only after the request clears every authentication gate does the verifier emit:

```text
Authenticated(
  principal = {
    clientId = "partner-a",
    tenantId = "tenant-42",
    scopes = ["orders:read", "orders:create"]
  },
  credentialId = "partner-a-202611",
  scheme = "HMAC-SHA256-V1",
  verifiedAt = 2026-11-28T02:00:10Z
)
```

Secrets, raw MACs, wire signatures, raw bodies, or full canonical strings **are not principal fields**. For auditing, retain an internal request ID, timestamp, and protocol version; avoid propagating sensitive cryptographic material to every controller.

### Distinguishing `clientId`, `keyId`, and `tenantId`

| Field | Meaning | Trustworthiness |
| --- | --- | --- |
| `keyId` received in request | Declared credential used for lookup. | **Untrusted** until verified. |
| `clientId` from credential registry | System-provisioned partner application identifier. | Published only after HMAC/freshness/replay pass. |
| `tenantId` from registry or trusted mapping | Tenant bound to client/credential. | Never taken directly from arbitrary headers. |
| `scopes` / entitlements | Permissions **potentially** granted to client, declared by registry. | Input to **authorization**, not a blanket allow decision per request. |
| `credentialId` post-authentication | Reference to verified credential for audit/rotation. | Contains no secret. |
| `signature` | MAC proof sent in header. | Never placed into principal/session context. |

**Never equate an authenticated principal with access permission.** A client authenticated with `orders:read` scope might be disallowed from `POST /v1/orders`. That decision belongs to authorization, based on scope, tenant, method, resource, and business state.

## 5. HMAC Contract Must Be Frozen Before Concluding

To keep verifier and client from constructing divergent signing strings, this lesson defines an **illustrative contract** `HMAC-SHA256-V1`:

| Data Portion | Rule |
| --- | --- |
| Signature algorithm | `HmacSHA256`, full 32-byte tag, no truncated tags accepted. |
| Signature wire format | `X-Signature: v1=<Standard padded Base64 of 32 bytes>`. |
| Audience | Exact `orders-api-prod` on canonical line two. |
| Method | Exact `POST`, case-sensitive. |
| Target | Origin-form raw target `/v1/orders?channel=partner`, no decoding/query reordering. |
| Content-Type | Singleton, exact `application/json`; lowercase canonical header name. |
| Content-Encoding | V1 disallows this field or body compression. |
| Key ID | Singleton, within character allowlist; included in canonical string. |
| Timestamp | `YYYY-MM-DDTHH:mm:ssZ`, freshness checked within ±300 seconds. |
| Nonce | 16 random bytes as **unpadded** Base64URL; signed, single-use. |
| Body | Lowercase hex SHA-256 of **raw content bytes** after HTTP transfer framing, before JSON parser. |
| Canonical encoding | UTF-8, LF between lines, **no trailing LF**. |

HTTP request:

```http
POST /v1/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_FULL_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

Canonical string:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?channel=partner
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<LOWERCASE_HEX_SHA256_OF_RAW_BODY>
```

The `<...>` strings are placeholders, **not** actual digests/signatures. The sender computes:

\[
\begin{aligned}
D &= \operatorname{SHA256}(\mathrm{rawBodyBytes}),\\
C &= \operatorname{UTF8}(\mathrm{canonicalString\ with\ hex}(D)),\\
T &= \operatorname{HMAC}_{\mathrm{SHA256}}(K,C),\\
S &= \texttt{v1=} \Vert \operatorname{Base64}_{\mathrm{padded}}(T).
\end{aligned}
\]

The receiver **builds `C` itself** from the actually received HTTP request, never trusting a client-declared `X-Canonical-Request` header. The signature header is **excluded** from signed data. `X-Key-Id`, timestamp, nonce, and media type **are** included in signed data because they govern identification, replay, and parsing.

### Why Bind Target and Audience?

Signing only the body allows a request to be redirected from `POST /v1/orders` to another action undetected at the cryptographic layer. Sharing the same secret across APIs without binding audience allows replaying signatures where they carry different business meaning. Thus the verifier must know **the exact endpoint/environment being verified**, rather than picking an audience arbitrarily sent by the client.

## 6. Flow for Producing Authentication Result in Gateway/Filter

```mermaid
sequenceDiagram
    participant C as HMAC Client
    participant G as Trusted HTTP Ingress
    participant V as HMAC Verifier
    participant R as Credential Registry
    participant N as Shared Nonce Store
    participant B as Backend/Authorization

    C->>G: POST + signed fields + signature
    G->>G: HTTP parsing/framing, duplicate validation, raw bytes
    G->>V: RequestView from trusted ingress
    V->>R: Look up keyId, ACTIVE/audience/version
    R-->>V: Credential + secret + principal metadata
    V->>V: Canonical bytes and verify HMAC-SHA256
    V->>V: Check signed timestamp in window
    V->>N: Claim (audience, keyId, nonce) atomically
    alt All authentication checks pass
        N-->>V: Claim success
        V-->>G: Authenticated(principal, evidence)
        G->>B: Propagate principal over trusted security context
        B->>B: Authorize method/resource/tenant/scope
        B-->>C: Business result or 403
    else Invalid MAC/freshness/replay
        N-->>V: Invalid/replayed (if nonce checked)
        V-->>G: Rejected(reason)
        G-->>C: Reject, zero side effects
    else Registry/provider/nonce store unavailable
        V-->>G: Unavailable(failureCode)
        G-->>C: Fail closed, service error
    end
```

**Note:** The diagram groups branches for readability; when HMAC fails, the verifier **never calls the nonce store**. For replayed requests, the nonce store fails the claim even though the MAC is valid. When the backend returns 403, the prior authentication result was still `Authenticated`—**authorization** issued the denial.

### Who Is Responsible for What?

| Component | Responsibility | Must Not Do |
| --- | --- | --- |
| HTTP ingress | Safe parsing/framing, block duplicate headers, body limits, capture raw target, control rewrites. | Trust client-declared `X-Original-URI`/principal headers. |
| HMAC verifier | Pick right policy, canonical bytes, compare MAC, timestamp, nonce, and emit result. | Decide all business permissions solely by MAC. |
| Credential registry | Manage key ID, secret, ACTIVE/REVOKED, audience, client/tenant metadata. | Let client declare `clientId` in place of mapping. |
| Nonce store | Atomic claim, retain until timestamp ceases to be acceptable. | Use a per-instance set believing cluster-wide replay is blocked. |
| Security context adapter | Accept only `Authenticated` results, pass principal across trust boundary. | Create principal from `X-Key-Id` before verifying. |
| Authorization/business | Check scope, tenant, resource, fields, and business rules. | Treat `Authenticated` as permission for every action. |

## 7. Java 17: Strongly Typed Authentication Result Model

We use a Java 17 **`sealed interface`** to represent the three outcomes. This example is **self-contained**, with zero dependency on Spring, Servlet, or external libraries. It uses:

- `Mac.getInstance("HmacSHA256")` with a 32-byte test secret, full 32-byte tag.
- Standard padded `Base64` for signature and unpadded Base64URL for nonce.
- `MessageDigest.isEqual` to compare raw MAC bytes.
- `Clock.fixed` for repeatable timestamp tests.
- An in-memory nonce store with `synchronized claim` for a single-JVM demo; **never use in place of a distributed nonce store** in production.
- `Authenticated` is instantiated **only after** MAC, freshness, and nonce claim all pass.
- `Rejected` and `Unavailable` branches hold no principal.

Save as `AuthenticationResultHmacDemo.java` and run with Java 17. Mock/test fields must never be copied as production credentials.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class AuthenticationResultHmacDemo {
    private static final String SCHEME = "HMAC-SHA256-V1";
    private static final String AUDIENCE = "orders-api-prod";
    private static final String TARGET = "/v1/orders?channel=partner";
    private static final String TYPE = "application/json";
    private static final String PREFIX = "v1=";
    private static final long WINDOW_SECONDS = 300;
    private static final long NONCE_GRACE_SECONDS = 30;

    private AuthenticationResultHmacDemo() {}

    public sealed interface AuthenticationResult
            permits Authenticated, Rejected, Unavailable {}

    public record Principal(
            String clientId, String tenantId, Set<String> scopes) {
        public Principal {
            scopes = Set.copyOf(scopes);
        }
    }

    public record Authenticated(
            Principal principal, String credentialId,
            String scheme, Instant verifiedAt)
            implements AuthenticationResult {}

    public enum RejectCode {
        BAD_REQUEST, INVALID_CREDENTIAL, INVALID_SIGNATURE,
        EXPIRED_REQUEST, NONCE_REPLAY
    }

    public record Rejected(RejectCode reason)
            implements AuthenticationResult {}

    public enum FailureCode {
        CRYPTO_PROVIDER, NONCE_STORAGE
    }

    public record Unavailable(FailureCode reason)
            implements AuthenticationResult {}

    // Secret stays in registry; never enters Principal or result.
    public record Credential(
            String clientId, String tenantId, String audience,
            boolean active, byte[] secret, Set<String> scopes) {
        public Credential {
            secret = secret.clone();
            scopes = Set.copyOf(scopes);
        }
        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    public record SignedRequest(
            String method, String rawTarget, String contentType,
            boolean contentEncodingPresent, String keyId,
            String timestamp, String nonce, byte[] rawBody,
            String signature) {
        public SignedRequest {
            if (rawBody != null) {
                rawBody = rawBody.clone();
            }
        }
        @Override
        public byte[] rawBody() {
            return rawBody == null ? null : rawBody.clone();
        }
    }

    public interface NonceStore {
        boolean claim(String key, Instant expiresAt, Instant now)
                throws NonceStoreUnavailableException;
    }

    public static final class NonceStoreUnavailableException
            extends Exception {}

    public static final class LocalNonceStore implements NonceStore {
        private final Map<String, Instant> expiries = new HashMap<>();

        // Atomic inside one JVM only. Production uses DB/Redis
        // atomic insert-if-absent with TTL in shared storage.
        @Override
        public synchronized boolean claim(
                String key, Instant expiresAt, Instant now) {
            if (!expiresAt.isAfter(now)) {
                return false;
            }
            expiries.entrySet().removeIf(
                    entry -> !entry.getValue().isAfter(now));
            if (expiries.containsKey(key)) {
                return false;
            }
            expiries.put(key, expiresAt);
            return true;
        }
    }

    private static boolean validShape(SignedRequest r) {
        if (r == null
                || !"POST".equals(r.method())
                || !TARGET.equals(r.rawTarget())
                || !TYPE.equals(r.contentType())
                || r.contentEncodingPresent()
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9_-]{1,80}")
                || r.timestamp() == null
                || !r.timestamp().matches(
                    "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                    + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
                || r.nonce() == null
                || r.rawBody() == null
                || r.rawBody().length > 8192) {
            return false;
        }
        try {
            byte[] nonce = Base64.getUrlDecoder().decode(r.nonce());
            return nonce.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(nonce).equals(r.nonce());
        } catch (IllegalArgumentException invalidNonce) {
            return false;
        }
    }

    private static byte[] canonicalBytes(SignedRequest r)
            throws GeneralSecurityException {
        String hash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.rawBody()));
        String canonical = String.join("\n",
                SCHEME, AUDIENCE, r.method(), r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "sha256:" + hash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] bytes)
            throws GeneralSecurityException {
        // Key length is the example's provisioning policy.
        if (secret == null || secret.length < 32) {
            throw new GeneralSecurityException("Invalid HMAC credential");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(bytes);
    }

    private static byte[] decodeSignature(String header) {
        if (header == null || header.length() != 47
                || !header.startsWith(PREFIX)) {
            return null;
        }
        String encoded = header.substring(PREFIX.length());
        if (!encoded.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] supplied = Base64.getDecoder().decode(encoded);
            return supplied.length == 32
                    && Base64.getEncoder().encodeToString(supplied)
                            .equals(encoded)
                    ? supplied : null;
        } catch (IllegalArgumentException malformed) {
            return null;
        }
    }

    // Return Principal ONLY after MAC, freshness, and nonce all pass.
    public static AuthenticationResult authenticate(
            SignedRequest r, Map<String, Credential> registry,
            NonceStore nonceStore, Clock clock) {
        if (!validShape(r)) {
            return new Rejected(RejectCode.BAD_REQUEST);
        }

        Credential credential = registry.get(r.keyId());
        if (credential == null || !credential.active()
                || !AUDIENCE.equals(credential.audience())) {
            return new Rejected(RejectCode.INVALID_CREDENTIAL);
        }

        byte[] supplied = decodeSignature(r.signature());
        if (supplied == null) {
            return new Rejected(RejectCode.INVALID_SIGNATURE);
        }

        try {
            byte[] expected = hmac(
                    credential.secret(), canonicalBytes(r));
            if (!MessageDigest.isEqual(expected, supplied)) {
                return new Rejected(RejectCode.INVALID_SIGNATURE);
            }
        } catch (GeneralSecurityException providerFailure) {
            return new Unavailable(FailureCode.CRYPTO_PROVIDER);
        }

        Instant requestTime;
        try {
            requestTime = Instant.parse(r.timestamp());
        } catch (DateTimeParseException badTimestamp) {
            return new Rejected(RejectCode.BAD_REQUEST);
        }
        Instant now = clock.instant();
        if (requestTime.isBefore(now.minusSeconds(WINDOW_SECONDS))
                || requestTime.isAfter(now.plusSeconds(WINDOW_SECONDS))) {
            return new Rejected(RejectCode.EXPIRED_REQUEST);
        }

        // Retain nonce until after timestamp ceases to be acceptable.
        Instant expiresAt = requestTime.plusSeconds(
                WINDOW_SECONDS + NONCE_GRACE_SECONDS);
        try {
            String nonceKey = AUDIENCE + ":" + r.keyId() + ":" + r.nonce();
            if (!nonceStore.claim(nonceKey, expiresAt, now)) {
                return new Rejected(RejectCode.NONCE_REPLAY);
            }
        } catch (NonceStoreUnavailableException storeFailure) {
            return new Unavailable(FailureCode.NONCE_STORAGE);
        }

        Principal principal = new Principal(
                credential.clientId(), credential.tenantId(),
                credential.scopes());
        return new Authenticated(principal, r.keyId(), SCHEME, now);
    }

    // Test client builds signature over exact fields it will send.
    public static SignedRequest signForTest(
            byte[] secret, String timestamp, String nonce, byte[] body)
            throws GeneralSecurityException {
        SignedRequest unsigned = new SignedRequest(
                "POST", TARGET, TYPE, false,
                "partner-a-202611", timestamp, nonce, body, null);
        String signature = PREFIX + Base64.getEncoder().encodeToString(
                hmac(secret, canonicalBytes(unsigned)));
        return new SignedRequest(
                unsigned.method(), unsigned.rawTarget(),
                unsigned.contentType(), false, unsigned.keyId(),
                timestamp, nonce, body, signature);
    }

    public static void main(String[] args) throws Exception {
        byte[] key = new byte[32];  // Mock secret for TESTING ONLY.
        Arrays.fill(key, (byte) 0x5a);
        Map<String, Credential> registry = Map.of(
                "partner-a-202611",
                new Credential("partner-a", "tenant-42",
                        AUDIENCE, true, key, Set.of("orders:read")));
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T02:00:30Z"), ZoneOffset.UTC);
        LocalNonceStore nonceStore = new LocalNonceStore();
        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);

        SignedRequest original = signForTest(
                key, "2026-11-28T02:00:00Z",
                "Zq8DxKtUokcwPGNj3d_yvQ", body);
        AuthenticationResult first = authenticate(
                original, registry, nonceStore, clock);
        if (!(first instanceof Authenticated)) {
            throw new AssertionError("Valid request not authenticated");
        }
        Authenticated success = (Authenticated) first;
        if (!"partner-a".equals(success.principal().clientId())) {
            throw new AssertionError("Wrong trusted principal");
        }

        // Same nonce and signature: MAC still matches yet must fail replay.
        AuthenticationResult replay = authenticate(
                original, registry, nonceStore, clock);
        if (!(replay instanceof Rejected reject)
                || reject.reason() != RejectCode.NONCE_REPLAY) {
            throw new AssertionError("Replay was not rejected");
        }

        // Same signature yet altered body: reject MAC, do not claim nonce.
        SignedRequest tampered = new SignedRequest(
                original.method(), original.rawTarget(),
                original.contentType(), false, original.keyId(),
                original.timestamp(), original.nonce(),
                "{\"sku\":\"BK-42\",\"quantity\":3}"
                    .getBytes(StandardCharsets.UTF_8),
                original.signature());
        AuthenticationResult altered = authenticate(
                tampered, registry, new LocalNonceStore(), clock);
        if (!(altered instanceof Rejected invalid)
                || invalid.reason() != RejectCode.INVALID_SIGNATURE) {
            throw new AssertionError("Modified body accepted");
        }

        // Valid signature over old timestamp must still be rejected.
        SignedRequest stale = signForTest(
                key, "2026-11-28T01:54:00Z",
                "5gsAL91CkDQI84aZlgfSBg", body);
        AuthenticationResult old = authenticate(
                stale, registry, new LocalNonceStore(), clock);
        if (!(old instanceof Rejected expired)
                || expired.reason() != RejectCode.EXPIRED_REQUEST) {
            throw new AssertionError("Expired request accepted");
        }

        // Store unavailable: never issue principal.
        SignedRequest fresh = signForTest(
                key, "2026-11-28T02:00:00Z",
                "AvWX9nvJrt_I43yOBt4AFg", body);
        NonceStore unavailable = (nonceKey, expiry, now) -> {
            throw new NonceStoreUnavailableException();
        };
        if (!(authenticate(fresh, registry, unavailable, clock)
                instanceof Unavailable)) {
            throw new AssertionError("Store failure authenticated a request");
        }

        // Authentication passes, yet scopes contain only orders:read.
        // Downstream authorization MUST NOT be considered passed.
        if (success.principal().scopes().contains("orders:create")) {
            throw new AssertionError("Unexpected order creation permission");
        }
        System.out.println(
                "Authenticated / Rejected / Unavailable checks passed.");
    }
}
```

### Explaining the Java Design

- **`sealed interface AuthenticationResult`** restricts returned states. Callers can use `instanceof` pattern matching to handle each branch exhaustively.
- **`Authenticated`** holds an immutable-by-usage `Principal` and verified credential reference, **without** secrets, raw signatures, or bodies.
- **`Rejected`** carries a controlled internal reason code. The server can collapse these reasons into a generic `401` response to prevent credential probing.
- **`Unavailable`** represents "unable to verify due to infrastructure". Never convert this branch into `Authenticated` or skip the nonce store.
- **`Credential.secret()`** and `SignedRequest.rawBody()` return defensive copies to limit array mutation. Production must also manage secret lifecycles and memory appropriately.
- **`LocalNonceStore.claim`** is `synchronized` so two threads within the **same demo JVM** cannot both claim a nonce. Multi-node clusters require atomic operations in a shared store.
- **`Clock.fixed`** makes timestamp tests deterministic regardless of wall-clock run time. Production uses synchronized system clocks and clock-skew policies.
- **Nonce claim occurs after MAC and freshness**, before instantiating `Principal`; requests with invalid signatures are not allowed to "pre-occupy" valid nonces.
- The `orders:read` scope in the test demonstrates **authentication passing while authorization for order-creating `POST` still fails**.

**Limitations:** This is a core authentication sample without an HTTP parser, servlet filter, secret manager, logging/audit pipeline, rate limiting, or real router. `Map<String, Credential>` is a mock registry and does not simulate registry outages; production systems must treat an unavailable registry as **Unavailable**. The code does not verify client nonce entropy, nor handle raw request-target ambiguity or wire-level duplicate headers; those must be guaranteed by ingress and the HTTP contract.

## 8. Publishing the Result into the Security Context Safely

Once the verifier returns `Authenticated`, the integration layer (gateway/filter) usually informs the backend of the principal. However, **never turn arbitrary `X-Authenticated-Client` headers into trusted identities**.

Java pseudocode example:

```java
AuthenticationResult result = verifier.authenticate(
        requestView, credentialRegistry, nonceStore, clock);

if (result instanceof Authenticated success) {
    // Use ONLY the verifier-created principal; never read clientId
    // from a client-supplied header.
    TrustedRequestContext context =
            trustedContext.withPrincipal(success.principal());

    // Separate next step:
    authorizationService.assertAllowed(
            context.principal(),
            requestView.actualMethod(),
            resolvedResource,
            requiredScope);
    businessHandler.handle(context);
} else if (result instanceof Rejected rejected) {
    sendAuthenticationFailure();  // Never leak sensitive reason externally.
} else if (result instanceof Unavailable unavailable) {
    sendServiceUnavailable();      // Fail closed, alert operations.
}
```

This is an **architectural fragment**, not a standalone compilable class: `verifier`, `TrustedRequestContext`, `authorizationService`, and the methods are application-implemented interfaces. Use it only after the HTTP adapter has built `requestView` from trusted sources.

### Gateway → Backend

If the gateway verifies HMAC and forwards the result to the backend, protect the boundary between both tiers:

1. **Strip beforehand** all internal headers sent by Internet clients, especially `X-Authenticated-Client`, `X-Auth-Scopes`, and `X-Original-URI`.
2. **Create a new principal** from `Authenticated` and pass it over an authenticated/protected internal channel, such as mTLS or a short-lived signed internal assertion.
3. **Bind the assertion** to the backend audience, request identity, and verified method/resource/route; prevent the backend from applying an assertion to another request.
4. **Ensure the effective route** executed by the backend matches the method/raw URI signed and checked by the gateway.
5. Disallow bypassing the gateway to call the backend directly with spoofed headers; enforce network policies and service authentication.

Passing `clientId` via an internal header **does not by itself make that header trusted**. Trust comes from the gateway **having verified**, stripped spoofed inputs, and using a channel the backend accepts strictly from trusted peers.

## 9. Internal Error Codes, HTTP Responses, and Auditing

An authentication result is valuable because it lets callers **decide responses and auditing cleanly**, without mixing cryptographic, infrastructure, and authorization reasons.

| Result / Scenario | Suggested Internal Code | HTTP Response per Contract |
| --- | --- | --- |
| Malformed signature/header | `BAD_REQUEST` or `INVALID_SIGNATURE` | `400` or `401` depending on protocol; do not leak parser internals. |
| Missing, revoked, or wrong-audience Key ID | `INVALID_CREDENTIAL` | Usually generic `401`, avoiding enumeration. |
| Full HMAC mismatch | `INVALID_SIGNATURE` | `401 Unauthorized`. |
| Timestamp outside window | `EXPIRED_REQUEST` | `401` or API-defined authentication/freshness code. |
| Nonce already claimed | `NONCE_REPLAY` | `401` or API-contract replay error code. |
| Nonce store error | `NONCE_STORAGE` | **`503`/5xx**, fail closed; alert operations. |
| JCA provider/secret manager error | `CRYPTO_PROVIDER` | **5xx**, never tell client their signature is wrong. |
| Authenticated yet lacking scope/tenant/resource permission | Not an authentication `Rejected` | `403 Forbidden` or resource-hiding policy. |
| Authenticated and authorized yet invalid business body | Not an authentication error | `400`/`409`/`422` per contract. |
| Authenticated and authorized, business success | `Authenticated` (security) + business success | `200`/`201`/`204` appropriate to operation. |

**HTTP note:** If returning `401` strictly under HTTP authentication semantics, the server needs a `WWW-Authenticate` challenge matching the API's defined scheme. With custom HMAC over `X-Signature`, publish the challenge and status behavior in the API contract rather than assuming every system uses `401` identically.

### Do Not Expose Overly Detailed Reasons Publicly

Externally, multiple failures can share a generic message such as:

```json
{"error":"request_authentication_failed"}
```

Internal telemetry can record `requestId`, sanitized `credentialId`, `schemeVersion`, `failureCategory`, nonce claim outcome, processing duration, and server instance. Never log **shared secrets, full signatures, raw bodies with PII, or canonical strings containing sensitive data**. Even body digests can aid data correlation; establish an explicit logging policy.

**Observing infrastructure conditions:** A spike in `Unavailable(NONCE_STORAGE)` signals a broken anti-replay dependency, totally distinct from a spike in `Rejected(INVALID_SIGNATURE)` caused by client SDK canonicalization drift. Separating them yields accurate alerting without weakening security to mask failure rates.

## 10. Replay: Result Succeeds Only After Atomic Claim

Suppose a client sends a request with timestamp `2026-11-28T02:00:00Z`, nonce `N`, and a valid MAC. At `02:00:10Z`, the server accepts it. If the same request is replayed at `02:00:20Z`, the MAC still matches—yet nonce `N` was already claimed, so the result must be:

```text
Rejected(NONCE_REPLAY)
```

If two requests arrive at **two different gateways** concurrently, a separate `HashSet` per JVM is insufficient. A production nonce store needs **atomic insert-if-absent** keyed with audience/key ID/nonce, TTL, and adequate consistency. At most one request may claim successfully for the same key.

### Nonce TTL Relates to Timestamp

With a `±300`-second time window, a timestamp **300 seconds in the future** can be accepted immediately and remain valid until the server clock advances nearly **600 seconds** past that early arrival. Storing the nonce for only 300 seconds from claim time allows replaying the request once the entry expires while the timestamp stays valid.

Illustrative rule:

```text
nonceExpiresAt = signedTimestamp + allowedPastWindow + safetyMargin
```

Upon claiming, the store must retain the key until this deadline or longer per policy. Base TTL on **timestamp expiration**, not on a fixed offset from first arrival if shorter than remaining request validity. The Java example uses 300 seconds + 30 seconds safety margin; clusters must account for clock skew, TTL semantics, and real clock synchronization.

### Handling Errors After Claiming the Nonce

If authentication succeeds and the nonce is claimed, yet authorization returns `403` or business validation returns `422`, the nonce is **spent**. Never release the nonce because "no order was created": allowing reuse of the same request can enable replays or races. The client must generate a fresh timestamp/nonce/signature when sending another request.

Conversely, bad HMACs must be rejected **before claiming**, preventing someone without the secret from consuming nonces of legitimate requests.

## 11. Rotation and Updating Credential Metadata in the Authentication Result

During key rotation, multiple key IDs may map to the **same client**:

| Credential ID | Client Principal | Secret | Status |
| --- | --- | --- | --- |
| `partner-a-202611` | `partner-a` | Secret A | ACTIVE during overlap. |
| `partner-a-202702` | `partner-a` | Secret B | New ACTIVE. |
| `partner-a-202608` | `partner-a` | Revoked | REVOKED. |

The verifier must pick **exactly one credential** by `X-Key-Id`, use that ID's secret, and check ACTIVE/audience/expiry. Never try all secrets until a MAC matches. When valid, the result can carry the **actual `credentialId` used** for auditing, while the business principal remains `partner-a`.

If A was revoked just before the request, the result must be `Rejected(INVALID_CREDENTIAL)` even if the request was validly signed. If a registry/cache error leaves A's active status unknown, **fail closed** per policy—returning `Unavailable` instead of accepting based on a stale cache.

### Principal Metadata Can Change

Scopes, tenant assignments, and client status can change. The authentication result reflects registry data as of the **verified trust point** per cache/consistency policy. The authorization layer may still need to check live permission state for sensitive operations rather than trusting an overly stale scope list.

If the protocol switches from HMAC-SHA256 to HMAC-SHA512 or alters canonicalization, that is a **protocol version change**, not mere key rotation. The result should record the verified scheme/version; never accept downgrades based on client-chosen algorithms.

## 12. Avoiding Producing Authentication Results from Wrong-Layer Data

| Mistake | Consequence | Right Fix |
| --- | --- | --- |
| Emitting principal immediately upon reading `X-Key-Id`. | Unverified header can impersonate a client. | Look up credential only to verify; publish principal after all checks. |
| Treating successful Base64 decode as authenticated. | Any arbitrary 32-byte tag can decode cleanly. | Compute expected HMAC and compare raw bytes, then freshness/nonce. |
| Checking MAC only without timestamp and nonce. | Valid requests get replayed. | Atomically claim nonce before returning `Authenticated`. |
| Skipping checks if nonce store fails. | Loses replay protection while still issuing principal. | Return `Unavailable`, fail closed. |
| Rejecting bad MAC after already claiming nonce. | Outsiders can consume legitimate nonces. | Claim only after MAC/freshness pass. |
| Trusting Internet-sent `X-Authenticated-Client`. | Client spoofs internal principal. | Ingress strips header and forwards principal over protected channel. |
| Using `Authenticated` to skip authorization. | Read-only client can write/delete any data. | Authorize principal + resource/tenant/method/scope separately. |
| Signing raw target at edge while backend routes elsewhere. | MAC valid for one path yet handler runs another. | Unify route/effective resource and policy across gateway/backend. |
| Placing shared secret or full signature in result. | Credential leaks via logs/tracing/context. | Result holds only principal and minimal evidence. |
| Swallowing provider/registry errors as "invalid HMAC". | Infrastructure outages go unseen, wrong root-cause debugging. | Separate `Rejected` and `Unavailable`. |

## 13. Testing the Authentication Result at the Verifier Boundary

Verify **typed results**, **step ordering**, and **absence of side effects** across every scenario.

| Test Case | Expected Result | Additional Verification |
| --- | --- | --- |
| Complete request, ACTIVE key, valid HMAC, fresh timestamp, unused nonce. | **Authenticated** | Principal comes from registry, not client headers. |
| Keep signature unchanged yet flip one body byte. | `Rejected(INVALID_SIGNATURE)` | **Nonce not claimed**. |
| Change `POST` to `PUT`. | `Rejected(BAD_REQUEST)` or invalid signature per policy. | Backend never processes PUT. |
| Alter raw URI/query after signing. | `Rejected` | Never use client-declared URI to "fix" signature. |
| Unknown or revoked Key ID. | `Rejected(INVALID_CREDENTIAL)` | Never expose registry state in response. |
| Valid secret yet timestamp older than window. | `Rejected(EXPIRED_REQUEST)` | No nonce claimed, no principal emitted. |
| Valid MAC and previously spent nonce. | `Rejected(NONCE_REPLAY)` | Never execute business logic twice. |
| Two requests with same nonce hit two instances concurrently. | At most one **Authenticated** | Atomicity of **distributed** nonce store. |
| Nonce store fails. | `Unavailable(NONCE_STORAGE)` | Never fall back to in-memory or skip check. |
| Provider/HSM/secret manager fails. | `Unavailable` | Never turn server outage into "client bad signature". |
| Duplicate `X-Key-Id` or `X-Signature` with different casing. | `Rejected(BAD_REQUEST)` | Blocked at HTTP ingress before merging. |
| Valid Base64 yet bad MAC. | `Rejected(INVALID_SIGNATURE)` | Passing format must not emit principal. |
| Base64 missing padding or wrong variant. | `Rejected(INVALID_SIGNATURE)` | Never try alternative decoders. |
| Both new and old keys ACTIVE during rotation. | Authenticated when using matching key ID–secret pair. | Result contains used credentialId, same principal when valid. |
| Credential revoked between calls. | Subsequent call rejected per registry policy. | Check cache/consistency and revocation propagation. |
| Authenticated with `orders:read` scope only, `POST` create order request. | **Authenticated**, then **403 authorization** | Never turn 403 into MAC mismatch. |
| Gateway verifies yet backend receives different route/tenant. | Rejected by trust/routing policy | Never apply request A's principal to resource B. |
| Request resent after business returns 422. | `Rejected(NONCE_REPLAY)` if old nonce. | Client must create a fresh request to fix error. |

### What Should Test Vectors Store?

For a **non-sensitive** sample request, store:

- `keyId`, credential status, and mock principal registry.
- Method/raw target, signed headers, raw body bytes, SHA-256(body).
- Canonical UTF-8 bytes, 32-byte raw HMAC-SHA256 in hex, Base64 signature.
- Timestamp, nonce, mocked clock instant, and claim outcome.
- **Expected Result**: branch type, principal (if success), internal failure code (if failure).
- Independent **HTTP mapping** and authorization outcome.

Test vectors catch bugs across Java, Node.js, Go SDKs, and diverse gateways. Testing only `Mac.doFinal` without building **`AuthenticationResult`** misses security-context and replay bugs.

## 14. Self-Practice Exercises

### Exercise 1 — Is a Boolean Enough to Issue a Principal?

A verifier returns `true` from `MessageDigest.isEqual(expected, supplied)`, and the filter immediately constructs `Principal("partner-a")`. Right or wrong?

**Suggested answer:** Insufficient. Must verify ACTIVE credential, audience/version, in-window timestamp, atomic nonce claim, and HTTP boundaries. Principal must come from the registry only after authentication checks pass; authorization stays separate.

### Exercise 2 — Nonce Store Disconnected

HMAC and timestamp are valid, yet the nonce Redis store is down. A developer proposes returning `Authenticated` with a `replayNotChecked=true` flag to avoid downtime.

**Suggested answer:** Unsafe if the endpoint requires replay protection. Return `Unavailable(NONCE_STORAGE)` and fail closed. Execute no side effects; alert operations and follow store recovery procedures.

### Exercise 3 — Unverified Key ID

A request sends `X-Key-Id: admin-2026` and `X-Client-Id: root`, yet the signature is invalid. Can `clientId=root` be put into the security context for the controller to check later?

**Suggested answer:** No. Both headers are untrusted; there is no successful authentication result, so no principal may reach the controller. Return `Rejected` and halt business execution.

### Exercise 4 — Authenticated Yet Lacking Permissions

A `PATCH /v1/orders/42` request has a valid HMAC, fresh nonce, and ACTIVE credential. The client's scope is only `orders:read`. What is the authentication result, and what is the final HTTP response?

**Suggested answer:** Authentication can be `Authenticated`; afterward authorization denies the update, typically `403`. Never report this as "invalid HMAC", and never release the claimed nonce.

### Exercise 5 — Key Rotation and Auditing

Both key A and key B are ACTIVE, mapping to client `partner-a`. A request validly signs with B. Which `clientId` and `credentialId` should the result record?

**Suggested answer:** `clientId=partner-a` from the registry and `credentialId` of **key B** actually used. Never place secret B or the signature in the principal. This supports auditing and targeted revocation.

### Exercise 6 — Gateway Rewriting URI

The edge verifies HMAC for `POST /public/v1/orders`, while the backend executes `POST /v1/orders` after stripping the prefix. Can the principal from the edge be kept?

**Suggested answer:** Yes, **if** the rewrite is a trusted, consistent internal mapping that cannot shift to out-of-scope resources, the backend accepts the principal only over a protected channel, and authorization still checks the real resource. You cannot simply trust a client-sent `X-Original-URI` header.

### Exercise 7 — Nonce Claimed Then Business Error

The server returns `422` after valid HMAC and claimed nonce. The client fixes the body and resends with the old nonce and signature. Will it be accepted?

**Suggested answer:** No. The body changed so the old MAC is wrong; the old nonce is also already spent. The client generates a fresh timestamp/nonce, re-signs the corrected body, and sends per retry/validation policy.

## 15. Implementation Checklist and Summary

Before shipping authentication results to production:

- [ ] Every request has an explicit **protocol version, audience, and canonicalization contract** for method/URI/signed headers/body.
- [ ] HTTP ingress rejects ambiguous framing, duplicate security headers, invalid raw path/query, and oversized bodies.
- [ ] `keyId` is merely a claim for credential lookup; the registry verifies ACTIVE/revoked/expiry/audience and picks **exactly one secret**.
- [ ] Signature header is decoded under exact encoding, full tag; HMAC compared against expected bytes using a secure API.
- [ ] Timestamp/nonce are signed data; timestamp is in-window and nonce is claimed **atomically** in a shared store.
- [ ] Construct **`Authenticated` only after all authentication gates pass**, never creating principals from unverified headers.
- [ ] `Rejected` and `Unavailable` strictly carry **no** principal and have no path into business handlers.
- [ ] Store/provider/registry errors must **fail closed**; logs/metrics separate invalid input from infrastructure outages.
- [ ] Authentication result carries minimal metadata only: trusted principal, credential reference, scheme, verified timestamp; no secret/MAC/body.
- [ ] Gateway/filter forwards principal via security context or authenticated internal channel; block header spoofing and backend bypass.
- [ ] Effective method, route, and resource ID/tenant on the backend match the verified request.
- [ ] Authorization runs **after** authentication for every method/resource/tenant/scope and business rule.
- [ ] Key rotation and revocation have explicit cache/consistency policies; result records the verified credentialId without leaking secrets.
- [ ] Test success, tampering, expiration, replay, concurrent claims, provider/store unavailability, gateway rewrites, and authenticated-but-forbidden.
- [ ] Never log secrets, full production signatures, or PII-bearing canonical bytes; classify errors internally while keeping external responses safe.

**Conclusion:** **An authentication result is not a "valid HMAC" boolean.** It is a security verdict issued **only after** valid credential, consistent canonical request, matching MAC, fresh timestamp, and atomically claimed nonce. Separating **Authenticated**, **Rejected**, and **Unavailable** lets filters, gateways, and backends act clearly and *fail closed*, never assuming a principal when dependencies fail. Even once `Authenticated` is emitted, **authorizing the action and resource remains an independent decision**.

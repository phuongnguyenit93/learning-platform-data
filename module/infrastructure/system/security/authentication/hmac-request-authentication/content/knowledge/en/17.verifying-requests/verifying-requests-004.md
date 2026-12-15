# Building the Server-Side Canonical Request When Verifying HTTP Requests with HMAC

## Learning Objectives

After this lesson, you will be able to:

- Explain **server-side canonicalization**: the verifier **reconstructs the signed message itself** from the actually received HTTP request, rather than trusting a client-declared canonical string.
- Identify where data comes from at each **trust boundary**: HTTP method, raw request-target (path/query), Host or `:authority`, signed headers, timestamp/nonce, key ID, and raw body bytes.
- Define a versioned byte-level contract: line ordering, LF, UTF-8, header name/value normalization, whitespace, absent/empty/duplicate fields, and body SHA-256.
- Write Java 17+ using `MessageDigest`, `javax.crypto.Mac`, `SecretKeySpec`, and `MessageDigest.isEqual` to build server-side canonical bytes, look up the right secret, and verify the HMAC-SHA256 tag.
- Detect discrepancies caused by API gateways/reverse proxies altering Host, rewriting URIs, decoding percent-encoding, merging headers, or reserializing bodies.
- Combine HMAC verification with **timestamp/nonce replay protection**, key rotation, and **authorization by principal and resource**.
- Build test vectors and test matrices proving **the client signs the exact bytes the server reconstructs and the backend executes**.

**Context:** This lesson belongs to the **Verifying Requests** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module covers designing HTTP request authentication using HMAC with a shared secret and a canonical request containing method, URI, headers, or body per contract; learners verify signatures, prevent replays via timestamp/nonce, rotate keys, test proxies/gateways, and distinguish authentication from authorization. The direct topic here is **building the server-side canonical request**—the central step enabling the server to recompute HMAC over the same data signed by the client.

> The `X-*` headers and `hmac-canonical-v1` contract below are an **illustrative protocol**. They are not an HMAC standard automatically supported by services; real systems must publish their contract and test interoperability across clients, gateways, and verifiers.

## 1. What Does "Building the Server-Side Canonical Request" Mean?

In HMAC request authentication, the client computes a **MAC tag** over a byte sequence derived from the HTTP request. On the server side, the verifier must **reconstruct the exact same message** from the request that arrived at the server and the provisioned secret:

```text
Client:
  clientCanonicalBytes = canonicalize(outgoing HTTP request)
  sentTag = HMAC-SHA256(clientSecret, clientCanonicalBytes)

Server:
  serverCanonicalBytes = canonicalize(incoming HTTP request)
  expectedTag = HMAC-SHA256(storedSecret, serverCanonicalBytes)
  accept only if expectedTag == decoded(sentTag)
```

The essential condition is:

```text
client canonical bytes == verifier canonical bytes
```

If the bytes do not match, the tag will normally differ. If the server builds the canonical request from **different fields than the ones the backend executes**, the HMAC may pass while **authenticating the wrong action or wrong resource**. The goal is not merely matching a signed string; it is matching **executed semantics**.

### Never Trust a Client-Submitted Canonical String

Classic mistake:

```http
POST /v1/orders HTTP/1.1
X-Canonical-Request: POST\n/v1/orders\n...
X-Signature: <tag>
```

and then the server computes HMAC directly over the client-sent `X-Canonical-Request`. If the backend executes a method, path, header, or body **different** from the values inside the client's self-declared string, the server could verify a valid tag for **a different message than the one executed**.

**Principle:** the client may send **the signature and metadata needed to select the key**, while the server **must derive signed fields itself from the actually received HTTP request at a trusted verification point**. You may use a frozen request snapshot or metadata created by a trusted gateway, but never treat a self-declared "canonical" string as ground truth.

| Concept | Created By | Role |
|---|---|---|
| Client-side canonical request | Legitimate client before sending | Byte sequence the client uses to compute HMAC |
| Server-side canonical request | Verifier from received data | Byte sequence used to recompute HMAC |
| Received signature | Client sends in header per contract | Tag to compare; untrusted before verification |
| Shared secret | Securely provisioned to client/verifier | HMAC key, **never inside the request** |
| Authenticated principal | Verifier emits after valid HMAC | Identity used for authorization |
| Backend operation | Router/handler executed after checks | Must match verified method, resource, and signed semantics |

## 2. Where Must Data Be Taken From to Build the Server-Side Canonical Request?

Do not start from `request.toString()` or `URI.toString()` and guess fields. Establish a **data provenance map**.

| Component | Trusted Source to Use | Common Pitfalls |
|---|---|---|
| HTTP method | Method **actually executed by router** at verification point, after method override policy | Client signs `POST` while backend runs `PUT` via `X-HTTP-Method-Override` |
| Path and query | **Raw request-target** per contract, or original validated and safely forwarded by ingress | Client signs `/public/v1/orders`, verifier sees `/v1/orders` after rewrite |
| Host / authority | HTTP/1.1 `Host` or HTTP/2 `:authority` parsed, validated, and matched to allowed route by ingress | Using internal `Host` or client-spoofed `X-Forwarded-Host` |
| Content-Type | Header value **checked for cardinality/grammar** and actually governing handler's parser | Verifier signs JSON while backend parses form data |
| Client ID, key ID | Auth headers with format/length bounds; **untrusted** until MAC passes | Global lookup by key ID or treating client ID as principal early |
| Timestamp, nonce | Strictly formatted headers, included in canonical request | Omitting nonce from signature; attacker swaps nonce to bypass replay store |
| Idempotency-Key | Locked business header value, signed if backend uses it | Intermediary alters idempotency key, causing duplicate execution |
| Body | **Representation body bytes** right after HTTP framing, before non-contract transforms | Parsing JSON then reserializing, altering whitespace/charset/compression |
| Signature | Single `X-Signature` header matching specified format | Duplicate headers, comma merging, or permissive Base64 decoding |

**Specifically:** HTTP/1.1 has different request-target forms (origin-form, absolute-form in proxy contexts); HTTP/2 uses `:path`, `:method`, `:authority`. The HTTP adapter must normalize these into the same **contracted representation**, never assuming every API request exposes a ready-made raw URI.

### HTTP Framing Boundary and Body Bytes

With `Transfer-Encoding: chunked`, the bytes encoding chunk lengths are **not representation body bytes** seen by the application after the HTTP parser strips framing. If the contract signs a digest over the representation body, client and server must hash the **exact same bytes after framing removal**. With `Content-Encoding: gzip`, compressed representation bytes **differ** from decompressed bytes—you must specify whether content encodings are accepted and when the body is captured.

Never allow hops to interpret `Content-Length`/`Transfer-Encoding` or request boundaries differently; that introduces request smuggling risks that HMAC alone cannot fix.

## 3. Server-Side Canonical Contract Must Be Versioned with Byte-Level Rules

For precise learning and testing, we define the `hmac-canonical-v1` contract for the Orders API using **HMAC-SHA256**. The profile's properties are intentionally restrictive to eliminate ambiguity.

### 3.1. Signed Fields

| Order | Canonical Line | Rule |
|---|---|---|
| 1 | `hmac-canonical-v1` | Version/domain separation, exact literal |
| 2 | `POST` | Exact method, no method override |
| 3 | `/v1/orders?currency=VND` | Allowlisted raw target: `/v1/orders` or `?currency=VND`/`?currency=USD` |
| 4 | `host:api.example.test` | Ingress-verified public authority; no port in profile |
| 5 | `content-type:application/json` | Single value; no charset/variants in profile |
| 6 | `idempotency-key:order-20261128-01` | Client-supplied header value, signed |
| 7 | `x-client-id:partner-17` | Self-declared client ID, signed |
| 8 | `x-key-id:k2` | Key version belonging to client/env, signed |
| 9 | `x-timestamp:<unix-seconds>` | Canonical decimal timestamp, signed |
| 10 | `x-nonce:<base64url-nonce>` | 16-byte random nonce, signed |
| 11 | `body-sha256:<base64url-digest>` | SHA-256 of **exact raw body bytes**, unpadded Base64URL |

**Meaning of the version line:** the contract version is pinned per endpoint on the server; clients cannot send `alg=none` or an arbitrary protocol name to coerce the verifier. If you later change header, URL, or body canonicalization, introduce a new version and enforce safe version negotiation/allowlisting to prevent downgrades.

### 3.2. Byte-Level Rules

- Lines are joined by **one LF byte** (`0x0A`), **no trailing LF**.
- Lines contain only ASCII per this lesson's grammar, so UTF-8 encoding yields deterministic bytes; never add a UTF-8 BOM.
- Canonical header names are **fixed lowercase**, and values are preserved in their parsed and validated format; **do not auto-trim, lowercase, or sort** values unless specified by the contract.
- `X-Signature` **is not inside the signed message**; including the tag inside its own signed input creates a cycle. Scheme and algorithm are bound via the `hmac-canonical-v1` line.
- The server **computes** SHA-256 of the raw body bytes itself; never trust a client-sent `X-Body-Digest` and ignore the actual body.
- Any field that determines action/resource/permissions must be **signed** or bound by a protected context; never let the backend silently honor an out-of-contract query param or header.
- `Content-Encoding` is disallowed in this illustrative profile; if an API uses compression, it must define another profile specifying pre/post-compression bytes and test end-to-end from client to backend.
- Do not use `System.lineSeparator()`, because Windows CRLF differs from LF.

Example canonical data:

```text
hmac-canonical-v1
POST
/v1/orders?currency=VND
host:api.example.test
content-type:application/json
idempotency-key:order-20261128-01
x-client-id:partner-17
x-key-id:k2
x-timestamp:<unix-seconds>
x-nonce:<nonce-22-char-base64url>
body-sha256:<sha256-body-base64url>
```

Items in `<...>` are placeholders; real requests must substitute valid values.

## 4. Server Must Distinguish Raw HTTP Data from Normalized Data

### 4.1. Path and Query

The following request-targets **differ on the wire**:

```text
/v1/orders?currency=VND
/v1/orders?currency=USD
/v1/orders?currency=VND&
/v1/orders?currency=VND&currency=USD
/v1/%6Frders?currency=VND
/v1/orders?currency=%56ND
```

If the server automatically decodes/encodes the URI, sorts query params, or strips empty/duplicate parameters, it may sign a different string than the client—or worse, **sign string A while the handler executes request-target B**.

This example's `hmac-canonical-v1` contract accepts only:

```text
/v1/orders
/v1/orders?currency=VND
/v1/orders?currency=USD
```

It **rejects** percent-encoding, duplicate query keys, trailing `&`, arbitrary query ordering, encoded slashes, and dot segments. This is a **learning profile**; a production API needing multiple query parameters must define an extended canonicalization contract covering encoding, sorting, duplicates, empty vs. absent values, and path normalization.

### 4.2. Host and `:authority`

HTTP/1.1 uses `Host`, while HTTP/2/HTTP/3 uses `:authority` to carry the authority. A gateway may rewrite:

```text
Client public:  Host: api.example.test
Upstream:       Host: orders.internal.svc
```

If the server verifier puts the internal Host into the canonical message while the client signed the public Host, the tag will fail. If the server **hard-codes** the public Host without verifying that the request actually routed to that public authority, a signature could be accepted for the wrong destination.

**Solution:** ingress validates the public authority against an allowlist, rejects missing/duplicate `Host` and `Host`/`:authority` conflicts per policy, and forwards the **verified authority** via trusted context/hop to the verifier; or verify directly at the edge before rewriting.

`X-Forwarded-Host` and `Forwarded` from the Internet are **untrusted by default**. An authorized proxy must strip/overwrite self-declared headers before using them. After verification, the backend must not route to a different audience than the signed authority.

### 4.3. Header Values and Whitespace

HTTP header names are case-insensitive. However, **values** may be case-sensitive (`keyId=k2` differs from `K2`), and whitespace significance varies by field.

- `X-Key-Id: k2` and `x-key-id: k2` share the same header name, meaning two occurrences → reject duplicate.
- `X-Client-Id: partner-17` is signed as exact literal `partner-17`; never lowercase automatically if provisioned IDs are case-sensitive.
- OWS (*optional whitespace*) at field value boundaries may be handled by the HTTP parser. The adapter must extract **parsed values using consistent rules**, rather than trimming arbitrarily at one hop and hashing raw bytes at another.
- Reject CR/LF/control characters, merged headers, unexpected `,`, or oversized values in signed headers.
- `Content-Type` must match the media type/charset actually used by the handler. If the header is altered or the backend chooses another parser, HMAC over body bytes alone does not bind its interpretation.

**Safe approach for this example:** accept only fixed ASCII grammars for client/key ID, timestamp, nonce, and idempotency key; Host and Content-Type are allowlisted literals. This reduces the need for complex semantic value normalization.

## 5. Server Canonical and Body: Hash Bytes, Not Objects

HTTP bodies carry business data; servers can easily lose exact bytes when frameworks parse eagerly.

Consider two JSON bodies:

```json
{"orderId":"O-42","amount":120000}
```

and:

```json
{ "amount": 120000, "orderId": "O-42" }
```

A JSON parser yields equivalent objects, yet the **raw body bytes differ**. Under raw-body SHA-256 signing, their HMACs must differ. Never reserialize from a `Map`/DTO and verify against an arbitrary library-generated "canonical" JSON string.

### A Controlled Body Lifecycle

1. HTTP ingress properly parses framing and enforces body size limits, including chunked transfer requests.
2. The verifier reads the **exact representation body bytes** defined by the contract (in this example: no `Content-Encoding`).
3. Computes `SHA-256(rawBody)` and places the digest on a line in the canonical string.
4. Only after valid HMAC and replay check does the backend execute side effects.
5. The handler parses **the exact verified bytes** and checks schema, tenant/resource, idempotency, and authorization. Never let middleware mutate the body between steps.

For large uploads, you can **stream SHA-256**, while still ensuring the handler consumes the exact same bytes and the verifier blocks business execution until checks complete; enforce size/time/part-count limits and safe buffering/spooling.

### Absent Body, Empty Body, and Literal `null` Text Body

- **No representation body** and a **0-byte body** may be treated as equivalent or distinct depending on the API contract. When hashing raw bytes, an empty byte sequence has a well-defined SHA-256.
- A body containing literal text `null` is **4 ASCII bytes**, so its hash differs from a 0-byte body.
- A body containing a single newline is **1 LF byte**, differing from an empty body.
- In this illustrative `POST /v1/orders` profile, a **non-empty** bounded JSON body is required; if another endpoint allows empty bodies, its hashing and business rules must be explicitly defined.

## 6. Verification Pipeline: At Which Step Does the Server Build the Canonical Request?

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / Ingress
    participant V as HMAC Verifier
    participant K as Secret Store
    participant N as Shared Nonce Store
    participant B as Backend
    C->>C: Serialize raw body once; lock method/target/headers
    C->>C: Build canonical v1 and HMAC tag
    C->>G: HTTPS POST + metadata + X-Signature
    G->>G: HTTP parsing, header/body limits, authority/route
    G->>V: Frozen request snapshot across trust boundary
    V->>V: Format: method, raw target, headers, signature
    V->>V: Timestamp window (untrusted until MAC is verified)
    V->>K: Lookup(env, clientId, keyId, audience)
    K-->>V: Key record, owner, status, secret reference
    V->>V: SHA256(raw body); build canonical bytes from snapshot
    V->>V: HMAC-SHA256 with right key and compare tag bytes
    alt Invalid key or wrong MAC
        V-->>G: Reject authentication
        G-->>C: Error
    else Valid HMAC
        V->>N: Atomic insert-if-absent(principal, nonce)
        alt Duplicate nonce or store error
            V-->>G: Reject replay / fail closed
            G-->>C: Error
        else Fresh nonce
            N-->>V: Reserved
            V->>B: Principal + verified request snapshot
            B->>B: Authorization by tenant/resource/action
            B->>B: Idempotency + transaction + validation
            B-->>G: Business response
            G-->>C: HTTPS response
        end
    end
```

**Sequencing note:** format validation and expired-timestamp checks can run before HMAC computation to save load. However, the client-declared timestamp **is only authenticated once the tag matches**. Nonces must only be **claimed after valid MAC**, otherwise an attacker can occupy nonces using forged requests.

Some systems define the nonce scope as `(environment, audience, principal, nonce)`, while others use `(clientId, nonce)`. The contract must be clear and prevent replays across key ID/version changes for the same signed command. The nonce store must be shared across replicas and claim operations must be **atomic**.

## 7. Java 17+: Building Canonical Bytes Independently from a Trusted Request Snapshot

The example below illustrates a **server-side canonical builder**, format validation, HMAC verification, and a hook for a nonce store. The HTTP adapter is responsible for creating `RequestSnapshot` from the **actually received HTTP request after verifying header cardinality, authority, and framing**. Key lookup is modeled via a scoped interface.

### 7.1. Self-Contained Java Code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.util.Base64;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ServerCanonicalV1 {
    private static final String CONTRACT = "hmac-canonical-v1";
    private static final String HOST = "api.example.test";
    private static final String CONTENT_TYPE = "application/json";
    private static final String AUDIENCE = "orders-api";
    private static final long CLOCK_SKEW_SECONDS = 300;
    private static final long NONCE_TTL_SECONDS = 601;

    private static final Pattern TARGET = Pattern.compile(
            "/v1/orders(?:\\?currency=(?:VND|USD))?");
    private static final Pattern ID = Pattern.compile(
            "[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern TS = Pattern.compile(
            "[1-9][0-9]{0,11}");
    private static final Pattern NONCE = Pattern.compile(
            "[A-Za-z0-9_-]{22}");
    private static final Pattern SIGNATURE = Pattern.compile(
            "[A-Za-z0-9_-]{43}");
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();

    private ServerCanonicalV1() {}

    // Snapshot created by TRUSTED HTTP adapter from received request.
    // Defensive copy prevents caller from mutating rawBody after creation.
    public record RequestSnapshot(
            String method,
            String rawTarget,
            String publicAuthority,
            String contentType,
            String idempotencyKey,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            byte[] rawBody) {

        public RequestSnapshot {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing body");
            }
            rawBody = rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public record KeyRecord(
            String environment,
            String clientId,
            String keyId,
            String audience,
            String principal,
            boolean mayVerify,
            byte[] secret) {}

    public interface KeyStore {
        Optional<KeyRecord> find(
                String environment, String clientId,
                String keyId, String audience);
    }

    // Production impl must support atomic claim + TTL, shared across replicas.
    public interface NonceStore {
        boolean claim(String scope, String nonce, long ttlSeconds);
    }

    // Decode unpadded Base64URL, re-encode to reject improper pad bits.
    private static byte[] decodeCanonical(
            String text, Pattern grammar, int expectedBytes) {
        if (text == null || !grammar.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid Base64URL format");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException("Bad Base64URL");
        }
        if (bytes.length != expectedBytes ||
                !B64.encodeToString(bytes).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return bytes;
    }

    // Strict checks before putting any metadata into HMAC.
    private static void validate(RequestSnapshot r) {
        if (r == null ||
                !"POST".equals(r.method()) ||
                r.rawTarget() == null ||
                !TARGET.matcher(r.rawTarget()).matches() ||
                !HOST.equals(r.publicAuthority()) ||
                !CONTENT_TYPE.equals(r.contentType()) ||
                r.idempotencyKey() == null ||
                !ID.matcher(r.idempotencyKey()).matches() ||
                r.clientId() == null ||
                !ID.matcher(r.clientId()).matches() ||
                r.keyId() == null ||
                !ID.matcher(r.keyId()).matches() ||
                r.timestamp() == null ||
                !TS.matcher(r.timestamp()).matches() ||
                r.rawBody().length == 0 ||
                r.rawBody().length > 16 * 1024) {
            throw new IllegalArgumentException("Invalid signed fields");
        }
        decodeCanonical(r.nonce(), NONCE, 16);
    }

    // SERVER builds from request snapshot; never accept client-sent canonical.
    public static byte[] buildCanonicalBytes(RequestSnapshot r)
            throws GeneralSecurityException {
        validate(r);

        byte[] bodyDigest = MessageDigest.getInstance("SHA-256")
                .digest(r.rawBody());
        String canonical = String.join("\n",
                CONTRACT,
                "POST",
                r.rawTarget(),
                "host:" + r.publicAuthority(),
                "content-type:" + r.contentType(),
                "idempotency-key:" + r.idempotencyKey(),
                "x-client-id:" + r.clientId(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "body-sha256:" + B64.encodeToString(bodyDigest));
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeTag(
            byte[] secret, RequestSnapshot r)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256"); // Fresh Mac per invocation.
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(buildCanonicalBytes(r));
    }

    // Only to simulate CLIENT/test vectors; server only VERIFIES.
    public static String signForTest(byte[] secret, RequestSnapshot r)
            throws GeneralSecurityException {
        return B64.encodeToString(computeTag(secret, r));
    }

    // Return principal ONLY AFTER HMAC and replay checks pass.
    public static Optional<String> verify(
            RequestSnapshot received, String signature,
            String serverEnvironment, Clock clock,
            KeyStore keyStore, NonceStore nonceStore)
            throws GeneralSecurityException {
        final byte[] supplied;
        try {
            validate(received);
            supplied = decodeCanonical(signature, SIGNATURE, 32);
        } catch (IllegalArgumentException malformed) {
            return Optional.empty();
        }

        long timestamp;
        try {
            timestamp = Long.parseLong(received.timestamp());
        } catch (NumberFormatException invalidTime) {
            return Optional.empty();
        }
        long now = clock.instant().getEpochSecond();
        if (timestamp < now - CLOCK_SKEW_SECONDS ||
                timestamp > now + CLOCK_SKEW_SECONDS) {
            return Optional.empty();
        }

        // env and audience are SERVER-configured, not from client.
        Optional<KeyRecord> candidate = keyStore.find(
                serverEnvironment, received.clientId(),
                received.keyId(), AUDIENCE);
        if (candidate.isEmpty()) {
            return Optional.empty();
        }
        KeyRecord key = candidate.get();
        if (!key.mayVerify() ||
                !serverEnvironment.equals(key.environment()) ||
                !received.clientId().equals(key.clientId()) ||
                !received.keyId().equals(key.keyId()) ||
                !AUDIENCE.equals(key.audience()) ||
                key.principal() == null ||
                key.secret() == null || key.secret().length < 16) {
            return Optional.empty();
        }

        byte[] expected = computeTag(key.secret(), received);
        if (!MessageDigest.isEqual(expected, supplied)) {
            return Optional.empty();
        }

        // Record nonce only after HMAC; scope does not depend on keyId.
        String nonceScope = serverEnvironment + "|" + AUDIENCE +
                "|" + key.clientId();
        boolean fresh = nonceStore.claim(
                nonceScope, received.nonce(), NONCE_TTL_SECONDS);
        if (!fresh) {
            return Optional.empty();
        }

        return Optional.of(key.principal()); // Authn, not authz yet.
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);
        byte[] nonceBytes = new byte[16];
        new SecureRandom().nextBytes(nonceBytes);

        Clock clock = Clock.systemUTC();
        RequestSnapshot request = new RequestSnapshot(
                "POST", "/v1/orders?currency=VND", HOST, CONTENT_TYPE,
                "order-20261128-01", "partner-17", "k2",
                Long.toString(clock.instant().getEpochSecond()),
                B64.encodeToString(nonceBytes),
                "{\"orderId\":\"O-42\",\"amount\":120000}"
                        .getBytes(StandardCharsets.UTF_8));
        String signature = signForTest(secret, request);

        KeyStore keys = (env, client, kid, audience) -> {
            if (!"production".equals(env) ||
                    !"partner-17".equals(client) ||
                    !"k2".equals(kid) ||
                    !AUDIENCE.equals(audience)) return Optional.empty();
            return Optional.of(new KeyRecord(
                    env, client, kid, audience, "partner-17",
                    true, secret));
        };

        // In-memory fixture for TESTING ONLY; no TTL or shared state.
        Set<String> claimed = ConcurrentHashMap.newKeySet();
        NonceStore nonceStore = (scope, nonce, ttl) ->
                claimed.add(scope + "|" + nonce);

        if (!"partner-17".equals(verify(
                request, signature, "production", clock, keys, nonceStore)
                .orElse(null))) {
            throw new AssertionError("Valid request rejected");
        }

        // Resend same request/tag/nonce: HMAC still matches, nonce is blocked.
        if (verify(request, signature, "production", clock,
                keys, nonceStore).isPresent()) {
            throw new AssertionError("Replay accepted");
        }

        // Alter query after signing: business data changed, HMAC mismatches.
        RequestSnapshot modified = new RequestSnapshot(
                request.method(), "/v1/orders?currency=USD",
                request.publicAuthority(), request.contentType(),
                request.idempotencyKey(), request.clientId(),
                request.keyId(), request.timestamp(), request.nonce(),
                request.rawBody());
        if (verify(modified, signature, "production", clock,
                keys, nonceStore).isPresent()) {
            throw new AssertionError("Tampered query accepted");
        }
        System.out.println("Server canonicalization HMAC: PASS");
    }
}
```

### 7.2. Guarantees and Limitations of the Code

- `RequestSnapshot` captures body bytes at creation time (defensive copy). This prevents other Java code from mutating hashed body contents; it **does not replace** trust-boundary or byte-stream protection at the gateway.
- `buildCanonicalBytes()` is the **server-side canonical builder**: it fixes protocol version, method, target, host, signed headers, body hash, LF, and UTF-8. It reads solely from the snapshot, never from a client-supplied canonical string.
- `decodeCanonical()` restricts the unpadded Base64URL signature (**43 characters**, decoding to **32 bytes**) and nonce (**22 characters**, decoding to **16 bytes**), verifying canonical encoding via decode → re-encode.
- `KeyStore` must look up by **environment + clientId + keyId + audience**. `keyId` is an identifier, not a secret; revoked state must cause the verifier to reject even if the HMAC matches.
- `MessageDigest.isEqual()` compares tag bytes; using an appropriate tag comparison function does not make the entire endpoint strictly constant-time, as parsing, lookups, and I/O errors still have differing timing branches.
- `NonceStore.claim()` is an interface representing **atomic insert-if-absent + TTL**. The `ConcurrentHashMap.newKeySet()` implementation in `main()` is **for testing only**, has no TTL, and is not shared across replicas; never use it in production.
- `verify()` returns the principal **only after** HMAC and nonce checks; it **does not** check permissions on orders, tenants, inventory, or roles.

### 7.3. Mandatory Requirements for a Production HTTP Adapter

`ServerCanonicalV1` does not parse raw network bytes itself. When deploying with Servlet, Spring, Netty, or a gateway, the adapter must:

1. Read method, request-target, and Host/`:authority` per protocol and define the exact **effective request** the backend will handle.
2. Block duplicate/ambiguous headers before collapsing into a single `String` value; especially `Host`, `Content-Type`, `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `Idempotency-Key`, and `X-Signature`.
3. Reject invalid header characters/sizes, method overrides, out-of-allowlist raw URIs, and out-of-contract `Content-Encoding`. Handle framing/`Content-Length`/`Transfer-Encoding` consistently at the edge.
4. Enforce byte count and body read timeouts, capture **raw body bytes** at the agreed point, and construct the snapshot.
5. Never alter URI/headers/body between verification and handler. If a gateway forwards a principal or snapshot, secure the internal hop and block callers from forging `X-Authenticated-*` headers.
6. Look up keys within exact scope; check key state/revocation; use a shared, atomic nonce store with TTL; enforce authz by principal/resource.

A **stricter design** may drop all non-allowlisted business headers, or include influential headers in signed headers and bump the version. Never let the backend honor an un-signed header to change currency, warehouse, tenant, or permissions.

## 8. Server-Side Canonical Across Proxies/Gateways: What Invariants Must Hold?

```mermaid
flowchart LR
    C["Client<br/>POST /v1/orders?currency=VND<br/>Host: api.example.test"] --> G["Gateway<br/>HTTP/TLS parse + route"]
    G --> V["Verifier<br/>server canonical bytes"]
    V --> B["Backend<br/>effective method/URI/resource"]
    G -.-> M["May rewrite Host/path,<br/>body, headers"]
```

Key **invariants**:

```text
client-signed method           == backend-executed method
client-signed request-target   == target canonicalized per contract
client-signed public authority == public audience used by verifier
client-signed body bytes       == representation handler is permitted to parse
signed header semantics        == backend-executed semantics
```

The `==` sign means identical **under the published canonicalization contract**; in this lesson's narrow profile, they match byte-for-byte. Behind a proxy, the internal Host may differ from the public Host, yet the **verified public authority** must still map to the target service.

### Four Common Operational Pitfalls

**A. Host rewrite:** client signs `host:api.example.test` while the verifier behind the proxy reads `host:orders.internal.svc`. The signature fails if both sides do not agree on the Host source. If the resolver blindly uses client-sent `X-Forwarded-Host`, an attacker can spoof that source.

**B. URI rewrite:** client signs `/public/v1/orders` while upstream receives `/v1/orders`. A client-declared `X-Original-URI` header is untrusted; the gateway must pass a protected context or place the verifier before rewriting.

**C. Body transform:** client signs raw JSON with whitespace, proxy parses/reserializes JSON or decompresses the body before the verifier hashes; body digests diverge. Never "fix" this by dropping the body from signing.

**D. Parser disagreement:** ingress reads the first `X-Client-Id`, the framework reads the last value, or the backend permits method override. The verifier may then sign **one value** while the backend executes **another**.

The solution is **establishing a clear trust boundary**, normalizing per contract, rejecting ambiguous input, and testing through the real stack. There is no magic `normalizeAllHeaders()` call safe for every API.

## 9. Why Building the Canonical Request Is Not the Whole Authentication Process

Separate the verification layers:

| Layer | Question | Possible Outcomes |
|---|---|---|
| Wire parser | Are headers/method/target/body valid and drawn from the right source? | Reject ambiguous requests |
| Server canonical | Were the **exact message bytes** reconstructed per contract? | Bytes fed into HMAC |
| Key lookup | Does key match client/env/audience and remain valid? | Secret/handle permitted to verify |
| HMAC verification | Does expected tag match received tag? | Proves ability to use the shared secret |
| Replay policy | Are signed timestamp/nonce valid and nonce unused? | Allows request to proceed once per policy |
| Authorization | Does principal have permission on action/resource/tenant? | Business allow or deny |
| Idempotency | Does a retry repeat an existing operation? | Return prior result or handle per business state |

**Canonical bytes do not prove who the client is.** An attacker can build a format-valid canonical string for any request. Only when HMAC computed with the provisioned secret matches the received tag does the server have proof of authentication.

**Replay vs. idempotency:** a valid `POST` request can be resent with a **fresh timestamp/nonce/tag**, passing the replay gate and risking a duplicate order. You need a signed `Idempotency-Key` bound to the principal and operation content, enforced atomically in business storage. Never treat `nonce` as a substitute for idempotency.

### Key Rotation and Scope of Permissions

When a client rotates from `k1` to `k2`:

- Both `x-key-id` and `x-client-id` are inside canonical bytes, so an attacker cannot swap this metadata and reuse an old tag.
- Key store checks `ACTIVE`/`VERIFY_ONLY`/`REVOKED` state per policy; both keys may be accepted temporarily during a bounded overlap.
- Once `k1` is revoked, the verifier must reject it across all replicas even if caches retain an older version.
- Never try secrets across multiple tenants until a MAC matches; lookup must be scoped by client/env/audience.
- If a shared secret leaks, an attacker can compute **new tags for new canonical bytes** with new nonces. You must revoke/rotate the key; the nonce store cannot stop key compromise.

A client with a valid HMAC on `orders-api` still has no automatic right to create orders for another tenant. **Authorization** takes the principal from the verified key record and enforces permissions on the actual resource/action/tenant.

## 10. Comparing Canonical Bytes to Debug Without Leaking Secrets

When a client reports "signature mismatch", never start by weakening HMAC checks or disabling body signing. Inspect in observable order:

1. **Version:** do client and verifier share `hmac-canonical-v1`, the same algorithm, and the same tag encoding?
2. **Input provenance:** does the server receive the exact method/URI/Host/body/headers source the client signed?
3. **Canonical lines:** is the line order exact, using LF vs. CRLF, and no trailing LF?
4. **Text encoding:** is there a UTF-8 BOM, Unicode normalization, default charset, or out-of-contract whitespace?
5. **Raw body:** differences in trailing newline, JSON field order, charset, content encoding, or streaming body reads?
6. **Metadata:** were IDs, key ID, timestamp/nonce, or idempotency key altered or duplicated by a gateway?
7. **HMAC:** correct key bytes for version and scope, `HmacSHA256` provider, unpadded Base64URL 32-byte tag?
8. **Replay:** did HMAC actually pass while being rejected due to duplicate nonce/expired timestamp?
9. **Authorization:** was the request authenticated yet denied due to tenant/resource?

In **non-sensitive test environments**, both sides can compute SHA-256 of the **canonical bytes** to compare fingerprints:

```text
clientCanonicalHex = HEX(canonicalRequestBytes)
serverCanonicalHex = HEX(canonicalRequestBytes)

clientFingerprint = SHA256(clientCanonicalBytes)
serverFingerprint = SHA256(serverCanonicalBytes)

If fingerprints differ -> compare exact bytes/lines in test fixture
If fingerprints match  -> inspect key bytes, tag encoding, HMAC, and policy
```

Never rely on fingerprints for authentication (they involve no secret), and avoid logging production canonical bytes since they may contain sensitive data. Above all, **never log the shared secret**, nor log errors containing full `Authorization` headers or raw customer bodies.

### What Should a Test Vector Contain?

```yaml
# Illustrative fixture structure; <...> placeholders must be filled in real tests.
contract: hmac-canonical-v1
method: POST
rawTarget: /v1/orders?currency=VND
publicAuthority: api.example.test
contentType: application/json
idempotencyKey: order-20261128-01
clientId: partner-17
keyId: k2
timestamp: "<unix-seconds>"
nonce: "<22-char-base64url>"
rawBodyHex: "<exact-utf8-json-bytes-as-hex>"
canonicalHex: "<exact-canonical-utf8-bytes-as-hex>"
hmacSha256Hex: "<expected-32-byte-tag-as-hex>"
signatureBase64Url: "<43-char-tag>"
```

Java clients, other-language clients, and the verifier must produce **identical `canonicalHex` before comparing tags**. Separate RFC 4231 tests verify the HMAC-SHA256 primitive works, while integration tests verify canonical request alignment; never conflate the two layers.

## 11. Test Matrix for Building the Server-Side Canonical Request

| Test | How to Test | Expected |
|---|---|---|
| Happy path | Valid method, raw target, public Host, headers, body, key, and nonce | Canonical bytes match, MAC passes, right principal emitted |
| Method tampering | Sign `POST`, switch to `PUT` or use method override | Reject or MAC mismatch; backend never executes another method |
| Query tampering | `currency=VND` → `currency=USD` after signing | MAC mismatch |
| Out-of-contract query | Add duplicate, trailing `&`, percent-encoded value, or empty parameter | Format rejection at server canonicalizer |
| Path rewrite | Gateway strips prefix or decodes path | Use trusted original target per contract or reject |
| Host rewrite | Client signs public Host while verifier sees internal Host | Must use verified public authority, never blindly hard-coded |
| Host spoof | Client-sent `X-Forwarded-Host` | Does not affect canonical authority |
| HTTP/2 mismatch | Conflicting `:authority` and `Host` | Reject at HTTP adapter |
| Duplicate signed header | Two differing `X-Key-Id` or `Idempotency-Key` headers | Reject before canonicalization |
| Header value casing differs | `keyId=k2` → `K2` | Never lowercase value; key lookup/MAC per contract |
| Body modified | Change `amount` or add JSON whitespace/newline | Body digest and MAC differ |
| Body parsed and reserialized | JSON field order altered | Never verify using reserialized object; preserve raw body |
| Empty/truncated body | Missing JSON/incomplete body bytes read | Reject per contract/size policy |
| Out-of-contract Content-Encoding | Gzip or body decompressed before hashing | Reject or use a version specifying another rule |
| Malformed signature | Padded Base64URL, too short, noncanonical pad bits | Format rejection |
| Cross-tenant key | Client ID A, key ID owned by B, or staging key in production | Never emit out-of-scope principal |
| Revoked key | Valid HMAC under a revoked secret | Reject on key state |
| Stale/far-future timestamp | Signed metadata outside window | Reject |
| Replay same nonce | Resend request/tag a second time | Reject after MAC; handler never runs twice |
| Cross-replica race | Two concurrent requests with same principal/nonce | Atomic store permits at most one |
| Over-privileged signed request | Principal A signs order for tenant B | Authentication may pass, authorization denies |
| Tampered idempotency key | Alter header after signing, keep tag | MAC fails; if retried with fresh nonce, idempotency prevents duplicate creation |
| Backend bypass | Call service directly with `X-Authenticated-Client: admin` | Cannot bypass verifier or internal permissions |

The test suite should include **unit tests for the canonical builder**, **integration tests for HTTP adapter and key/nonce stores**, and **end-to-end tests** from client through the real CDN/proxy/gateway/backend. Seeing the right method and URL in a debugger **is not enough**; compare the actual request bytes at the defined boundary.

## 12. Pitfalls to Avoid

1. **Using a client-sent canonical text** instead of building from the incoming request: the signature could bind a different request than the backend executes.
2. **Signing the route template** `/v1/orders/{id}` instead of the actual request-target containing the resource ID.
3. **Omitting query strings from signing** when the backend uses query params to choose currency, tenant, filter, or operation.
4. **Trusting Internet `X-Forwarded-Host`** or hard-coding a static public host without verifying actual routing.
5. **Reading one header value without detecting duplicates**: proxy and verifier might pick first vs. last differently.
6. **Normalizing header values with `trim()`/`toLowerCase()`** outside contract rules, especially case-sensitive client IDs and key IDs.
7. **Hashing a JSON object** instead of exact raw body bytes; parsers and serializers change whitespace, Unicode, and field order.
8. **Letting middleware mutate the request after verification**: signed semantics diverge from executed semantics.
9. **Using default charset or CRLF in canonical text** instead of the agreed UTF-8/LF.
10. **Omitting protocol version, key ID, or nonce** from the canonical request: risks context confusion or partially bypassing replay policy.
11. **Accepting multiple arbitrary signature encodings**: padded/unpadded Base64, hex, noncanonical pad bits; accept only one wire format.
12. **Recording nonce before HMAC**: attackers can occupy legitimate nonces using forged requests.
13. **Treating a valid signature as full authorization or full replay protection**: missing key lifecycle, nonce store, and authorization.
14. **Using stale cached keys after revocation** or looking up secrets without client/environment/audience scoping.

## 13. Hands-On Lab: Server Canonical Builder for a Multi-Replica Orders API

A `POST /v1/orders?currency=VND` API runs behind an API gateway. Clients sign HMAC-SHA256 with a shared secret scoped by `clientId`/`keyId`. The server stack has two verifier replicas, a shared nonce store, a rotating key store, and a multi-tenant backend.

Implement:

1. **`hmac-canonical-v1` contract spec:** method, raw request-target, public Host, Content-Type, Idempotency-Key, client/key ID, timestamp, nonce, body SHA-256, line order, LF, UTF-8, and Base64URL signature format.
2. **HTTP adapter:** read exact method/URI/Host/headers/body from the HTTP parser, reject duplicate signed headers, method overrides, out-of-profile targets, and oversized bodies; produce an immutable request snapshot.
3. **Server canonical builder:** construct exact canonical bytes from the snapshot; **no client-declared canonical string parameter** in the verifier API.
4. **Key lookup and HMAC:** look up `(environment, clientId, keyId, audience)`, check key state, compute HMAC via `javax.crypto.Mac`, compare 32-byte tags via `MessageDigest.isEqual`.
5. **Replay gate:** check timestamp, and only after valid MAC claim the nonce atomically in the shared store; enforce a TTL policy covering the window.
6. **Authorization and idempotency:** derive principal strictly from the verified key record, check tenant/order permissions; bind signed Idempotency-Key to principal and operation content.
7. **Proxy tests:** rewrite public Host to internal, strip path prefix, alter query, duplicate headers, reserialize JSON, and send an HTTP/2 request with conflicting `:authority`.
8. **Negative tests:** tamper currency after signing, swap key ID, tamper body, replay same nonce to two replicas, sign with a revoked key, sign validly yet attempt cross-tenant operation.
9. **Cross-language test vector:** produce a fixture with rawBodyHex, canonicalHex, HMAC hex, and Base64URL tag; verify the server and at least one client produce identical bytes.

**Completion criteria:** Demonstrate the invariant **client-signed request → server canonical bytes → HMAC verification → backend-executed request**. No request is accepted whose signed semantics differ from business semantics; the server never trusts client-supplied canonical strings; key scope, nonce, and authorization operate independently and in the right order.

---

## Key Takeaway

In `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, **building the server-side canonical request** is the process where the verifier **independently reconstructs the exact signed bytes** from the received HTTP request and trusted post-ingress metadata. Rules for method, raw URI, Host/authority, signed headers, timestamp/nonce, key ID, body SHA-256, LF, and UTF-8 must align across client, proxy, and backend. The server then recomputes HMAC-SHA256 using the **properly scoped shared secret**, compares tags securely, blocks replays with an atomic nonce store, and enforces **authorization** by principal and resource—**never treating a valid canonical request or valid signature as automatic access permission**.

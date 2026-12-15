# Required Components of an HTTP Request in HMAC Authentication

## 1. "Required" by the Signing Contract, Not by HMAC Itself

HMAC is an algorithm that computes a **Message Authentication Code (MAC)** from a **secret key** and **a byte sequence representing a message**:

```text
macBytes = HMAC-SHA256(sharedSecretBytes, canonicalRequestBytes)
```

HMAC has no awareness of HTTP methods, URLs, headers, bodies, timestamps, or nonces. Consequently, there is no universal list of "mandatory HTTP fields for every HMAC" dictated by the algorithm itself. In HTTP request authentication, **required components** must be defined by the **signature contract** between client and server, based on which data determines API behavior and which threats must be mitigated.

This lesson belongs to the **Request components** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module teaches HTTP request authentication using a **shared secret and canonical request** covering method, URI, headers, or body per contract; learners practice verifying signatures, preventing replay with timestamp/nonce, managing key rotation, testing proxies/gateways, and distinguishing **authentication** from **authorization**.

In practice, distinguish three groups:

1. **Components that must be present in the HTTP request:** e.g., method, request target, contract-specified header names, the transmitted signature, and body if required by the endpoint.
2. **Components that must be bound into the signed message:** method, target resource, body or digest, headers affecting parsing/context, key/version/timestamp/nonce metadata; some values may come from **trusted configuration** rather than directly from HTTP.
3. **Conditions the server must check beyond computing HMAC:** key still active, service/tenant scope, valid timestamp, unused nonce, access permissions, and how the client verifies the server via HTTPS.

For example, `X-Signature` is a **header required to be sent**, yet **the signature value itself cannot be placed inside the signed message** because it is the output of the computation. Conversely, a service/audience identifier may be a **mandatory component of the canonical request** even if it does not appear as a separate HTTP header.

## 2. Minimum Component Matrix for an HMAC Request Contract with Replay Protection

The table below is a **recommended configuration for sensitive APIs** using HMAC-SHA256 and timestamp/nonce, not a universal standard for every system:

| Component | In HTTP Request? | In Canonical Request? | What Does the Server Check? |
| --- | --- | --- | --- |
| **HTTP method** | Yes, e.g., `POST`. | **Yes.** | Signed method must match the method executed by the handler; reject out-of-route actions. |
| **Path + query (request target)** | Has path; query may be empty. | **Yes**, per fixed raw/normalized rule. | Resource and behavior-affecting parameters match what was verified. |
| **Origin/audience** | Usually reflected via URL/authority; may be determined by gateway from route. | **Yes, or equivalently bound via key/route scope.** | Matches permitted service, environment, tenant, and destination host; never trust unverified forwarding headers. |
| **Content-Type** | Required for example endpoint with JSON body. | **Yes**, if it affects body parsing. | Exactly one valid value; never guess when headers are duplicated. |
| **Body bytes / digest** | Body required for POST in example; other endpoints may be empty. | **Yes**, typically `SHA-256(bodyBytes)`. | Server independently hashes **the exact payload bytes to be processed**. |
| **X-Key-Id** | **Yes**. | **Yes**. | Looks up secret in trusted store; verifies active key and tenant/service scope. |
| **X-Signature-Version** | **Yes** under a versioned contract. | **Yes** or domain separation/equivalent binding. | Accepts only profiles in the key's allowlist; no fallback. |
| **X-Timestamp** | **Yes** under a replay-protected contract. | **Yes**. | Parses strict UTC format; within permitted time window. |
| **X-Nonce** | **Yes** under a replay-protected contract. | **Yes**. | Sufficiently random and unclaimed nonce; stored atomically in shared store. |
| **X-Signature** | **Yes** to carry MAC. | **No**, this is the output. | Checks format/length and compares server-computed MAC. |

**Not every endpoint needs a body or Content-Type.** A `GET` without a body can still sign the digest of an empty byte array; if the contract specifies that, the body digest **remains a mandatory canonical line**, even though HTTP carries no content. For `Content-Type` on bodyless requests, the contract must explicitly specify **absent** vs. **empty**; never leave client and server guessing differently.

### Minimum requirements by goal

| Goal | Required Data / Mechanisms |
| --- | --- |
| Detect payload tampering only | Body bytes/digest **signed**; still insufficient to bind method, path, or caller. |
| Authenticate API requests | Key ID/credential context, MAC, and canonical request protecting behavior-affecting components; server verifies key scope. |
| Bind to exact resource and operation | Sign method, path/query, and audience/authority or equivalent trusted controls. |
| Prevent replay | Timestamp and nonce **signed** **and** enforced with time-window/atomic nonce checks. |
| Authorization | Server enforces **authorization** after authentication; cannot be replaced by a signed header. |
| Transport security / server authentication | HTTPS/TLS with certificate and hostname verification; HMAC does not encrypt the body. |

## 3. HTTP Method and Request Target: Defining "What" and "Where"

Two requests with identical bodies can trigger completely different effects:

```http
POST /v1/accounts/A123/transfer?currency=VND HTTP/1.1
Content-Type: application/json

{"amount":500000}
```

```http
POST /v1/accounts/B999/transfer?currency=USD HTTP/1.1
Content-Type: application/json

{"amount":500000}
```

If only `{"amount":500000}` is signed, the same signature can be reused against another account or currency when other conditions permit. A secure contract must cover:

- **Method:** sign the exact method token the server will handle (e.g., `POST`, `PUT`), never switching `POST` to `GET` and still accepting the old signature.
- **Path:** sign the route/resource path, including resource IDs. Know whether the framework uses **raw path** or **decoded path**.
- **Query:** sign all parameters affecting behavior; ordering, duplicate parameters, and percent-encoding must have fixed rules.
- **Authority/audience:** bind the request to the right API/service, especially when keys risk being accepted across multiple hostnames, environments, or tenants.

For instance, `/files/a%2Fb` and `/files/a/b` can be interpreted differently by some routers; `?a=1&b=2` and `?b=2&a=1` also differ byte-for-byte. **Signing one URL while routing on a differently interpreted URL** breaks the integrity boundary. Unify one representation across verification and execution, and reject ambiguous or malformed URIs.

**Never use caller-declared `Host` / `X-Forwarded-Host` to infer an authenticated service.** If the canonical request signs origin, the verifier must match it against **the route/authority established by trusted ingress** and the credential's scope. Gateways must strip caller-provided forwarding headers before emitting trusted metadata.

## 4. Signed Headers: Headers Affecting Request Semantics

Headers can change how the server parses the body, identifies the caller, or applies policy:

- `Content-Type`: determines the parser, e.g., `application/json`; `application/json; charset=utf-8` is **byte-different** if the contract accepts only the exact first string.
- `Content-Encoding`: governs decompression/interpretation of payload; must be specified and protected if the application relies on it.
- `X-Key-Id`: selects the credential from the secret store; signed to bind key context.
- `X-Signature-Version`: identifies canonical schema, algorithm, and encoding per server registry.
- `X-Timestamp`, `X-Nonce`: replay-protection metadata; must appear in signed input.
- `Idempotency-Key`: if an endpoint uses it for safe retries, sign it so attackers cannot swap request identity while keeping a valid MAC.

Do not sign every header indiscriminately. Hop-by-hop headers like `Connection` or `Transfer-Encoding` often change across proxies; if they lack end-to-end meaning, omit them from the contract unless specifically justified.

**More important than header count is how header values are extracted.** Normal HTTP header names are case-insensitive, whereas values, whitespace, commas, duplicate headers, header order, and obsolete line folding can be interpreted differently by different stacks. The signing contract must specify:

1. Which headers **must appear exactly once**; reject duplicate signed headers and CR/LF injection.
2. Which case header names take in canonical form (e.g., lowercase), and whether values are trimmed or must match **exact** specified syntax.
3. Whether missing fields and empty-valued fields are equivalent; how absence is encoded if permitted by the contract.
4. Which headers come from the client, which are added by an **authenticated gateway**, and which are looked up from server config.

If a framework merges multiple headers into one string while the contract demands a single value, reject ambiguous requests **before verification**. Calling `getHeader(name)` which returns only the first value can hide additional values used downstream.

## 5. Body: Signing the Exact Bytes Business Logic Will Use

When the body determines business behavior, protect its content. A common pattern:

```text
bodyDigest = lowercaseHex(SHA-256(bodyBytes))
canonical  = buildCanonical(method, target, signedHeaders, bodyDigest, ...)
signature  = lowercaseHex(HMAC-SHA256(secret, UTF8(canonical)))
```

`bodyBytes` is the payload byte snapshot the application handles after HTTP transfer framing is removed, **before parsing and re-serializing JSON**, unless the contract explicitly specifies otherwise. The server must compute this digest itself; never trust a client-sent `X-Body-Hash` without checking it against the received body.

Two JSON bodies can share the same meaning yet produce different digests:

```json
{"amount":500000,"currency":"VND"}
```

```json
{ "currency": "VND", "amount": 500000 }
```

Under **raw-body signing**, whitespace, field order, UTF-8, Unicode normalization, and newlines are part of the signed bytes. If canonical JSON is needed, adopt a standardized representation independent of each framework's default serializer.

For requests without a body, you can mandate a digest line for an **empty byte array**:

```text
SHA-256(empty) =
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

When a proxy automatically decompresses `gzip` or transcodes the body before the verifier, client and server may compute digests over **two different byte sequences**. Establish a unified signing and verification boundary; if the gateway verifies HMAC on behalf of the backend, it must pass the verified caller identity over a protected channel and the backend must verify metadata provenance.

## 6. Illustrative Contract: Which Fields Are Truly Mandatory?

Suppose we deploy a transfer API accepting only `POST` with a JSON body and a single origin `https://api.example.test`. To make verification easy to trace, we define **HMAC-REQUEST-V1** as a **custom illustrative** contract, not a built-in HTTP standard.

**Illustrative request:**

```http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-2026-11
X-Signature-Version: hmac-request-v1
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: e1ixWyEAK6uAnv0iKqNyaQ
X-Signature: <64 lowercase hex chars>

{"from":"A123","to":"B456","amount":500000}
```

The contract requires all headers `Content-Type`, `X-Key-Id`, `X-Signature-Version`, `X-Timestamp`, `X-Nonce`, `X-Signature` to **each have exactly one value**, along with valid method/target and a JSON body. Origin `https://api.example.test` comes from a **trusted configured destination**, bound to the server's target route. The server accepts `hmac-request-v1` only for keys authorized to use this profile.

**Canonical message v1:**

```text
HMAC-REQUEST-V1
POST
https://api.example.test
/v1/transfers?currency=VND
content-type:application/json
x-key-id:merchant-2026-11
x-signature-version:hmac-request-v1
x-timestamp:2026-11-28T02:05:00Z
x-nonce:e1ixWyEAK6uAnv0iKqNyaQ
<64 lowercase hex chars of SHA-256(bodyBytes)>
```

**The last line is a placeholder** for the real 64-character digest; do not sign literal `<`, `>`. Lines are joined by **LF** (`0A`), **UTF-8** encoded, **no trailing LF**. `X-Signature` is omitted from the canonical message because the signature is the output of `HMAC-SHA256(secret, canonicalBytes)`.

Fixed rules for the example:

| Rule | Meaning |
| --- | --- |
| `HMAC-REQUEST-V1` | Versioned prefix for contract separation. |
| `POST` + raw target | Protects operation and resource; in the example raw target is `/v1/transfers?currency=VND`. |
| Routed origin | Protects audience; must match route and key scope, never blindly trusting forwarded `Host`. |
| `Content-Type: application/json` | Exact value; empty fields or extra parameters are unsupported in this example. |
| `X-Key-Id` | Signed and used to select corresponding trusted secret; never contains the secret itself. |
| `X-Signature-Version` | Signed, exact `hmac-request-v1`; server never falls back to another version on MAC mismatch. |
| `X-Timestamp` | UTC ISO-8601 to second precision, signed, within ±5 min of server clock. |
| `X-Nonce` | Unpadded base64url string of 16–128 chars in example; client must generate with strong randomness. |
| Body digest | SHA-256 of body bytes; 64 lowercase hex chars, never letting client pick hash algorithm. |
| `X-Signature` | Full **32-byte** HMAC-SHA256 MAC encoded as 64 lowercase hex chars, untruncated. |

What counts as "required" varies across APIs: e.g., `GET /v1/resources` might omit `Content-Type` and body, yet the signing contract should still have an explicit rule for empty-message digests. If an API adds streaming or multipart bodies, define exact signed bytes and resource limits before rollout.

## 7. Java 17+ Example: Validating Required Components Before Processing

The example below decouples logic from HTTP frameworks to clarify **which fields are checked, which are signed, and which are policy**. The HTTP adapter is responsible for detecting missing/duplicate signed headers, rejecting CR/LF injection, supplying **raw request target**, and snapshotting body bytes **exactly as the handler will use them**. `trustedAudience` must come from a verified route/ingress, never from an arbitrary `X-Forwarded-Host`.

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

public final class RequiredHmacRequestComponents {
    private static final String VERSION = "hmac-request-v1";
    private static final String PREFIX = "HMAC-REQUEST-V1";
    private static final String ALGORITHM = "HmacSHA256";
    private static final String AUDIENCE = "https://api.example.test";
    private static final Duration MAX_SKEW = Duration.ofMinutes(5);
    private static final Duration NONCE_TTL = Duration.ofMinutes(11);
    private static final HexFormat HEX = HexFormat.of();

    // Values are snapshots taken by an HTTP adapter; fields are single-valued.
    public record SignedRequest(
            String method, String rawTarget, String trustedAudience,
            String contentType, String keyId, String signatureVersion,
            String timestamp, String nonce, byte[] body,
            String signatureHex) {}

    public record Credential(
            byte[] secret, boolean active, String audience,
            Set<String> allowedVersions) {}

    public interface CredentialStore {
        Credential find(String keyId);
    }

    public interface NonceStore {
        // Atomic put-if-absent on shared storage with an expiry.
        boolean claim(String keyId, String nonce, Duration ttl);
    }

    public static byte[] canonicalBytes(SignedRequest r)
            throws GeneralSecurityException {
        String bodyDigest = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        String canonical = String.join("\n",
                PREFIX,
                r.method(),
                AUDIENCE,
                r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-signature-version:" + r.signatureVersion(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                bodyDigest);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] sign(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(message);
    }

    public static boolean verify(
            SignedRequest r, CredentialStore credentials,
            NonceStore nonces, Clock clock)
            throws GeneralSecurityException {
        // (1) Mandatory fields must exist before canonicalization.
        if (r == null || r.method() == null || r.rawTarget() == null
                || r.trustedAudience() == null || r.contentType() == null
                || r.keyId() == null || r.signatureVersion() == null
                || r.timestamp() == null || r.nonce() == null
                || r.body() == null || r.signatureHex() == null) return false;

        // (2) Contract-specific shape and route. HTTP adapter must also
        // reject duplicate signed headers and ambiguous parsing.
        if (!"POST".equals(r.method())
                || !"/v1/transfers?currency=VND".equals(r.rawTarget())
                || !AUDIENCE.equals(r.trustedAudience())
                || !"application/json".equals(r.contentType())
                || !VERSION.equals(r.signatureVersion())
                || !r.keyId().matches("[A-Za-z0-9._-]{1,128}")
                || !r.nonce().matches("[A-Za-z0-9_-]{16,128}")
                || !r.signatureHex().matches("[0-9a-f]{64}")
                || r.body().length == 0
                || r.body().length > 1_048_576) return false;

        // (3) Verify timestamp is canonical UTC with second precision.
        Instant sent;
        try {
            sent = Instant.parse(r.timestamp());
        } catch (DateTimeParseException ex) {
            return false;
        }
        if (sent.getNano() != 0 || !sent.toString().equals(r.timestamp())
                || Duration.between(clock.instant(), sent)
                        .abs().compareTo(MAX_SKEW) > 0) return false;

        // (4) Key and permitted audience/version are server-side policy.
        Credential credential = credentials.find(r.keyId());
        if (credential == null || !credential.active()
                || credential.secret() == null
                || credential.secret().length == 0
                || !AUDIENCE.equals(credential.audience())
                || credential.allowedVersions() == null
                || !credential.allowedVersions().contains(VERSION)) {
            return false;
        }

        // (5) Reconstruct signed bytes from the actual received request.
        byte[] expected = sign(credential.secret(), canonicalBytes(r));
        byte[] received = HEX.parseHex(r.signatureHex());
        if (!MessageDigest.isEqual(expected, received)) return false;

        // (6) Only accept each signed nonce once. Authorization follows.
        return nonces.claim(r.keyId(), r.nonce(), NONCE_TTL);
    }
}
```

**Important limitations explained:** the sample code pins method, route, origin, `Content-Type`, and version, so it applies only to the described endpoint. A multi-route system must generalize policy/adapters explicitly. The example does not parse/validate JSON against business schemas, implement the nonce store, handle service exceptions, or perform authorization. Real adapters must ensure **a single value** per signed header; the nonce regex validates syntax only and **does not prove the nonce was generated randomly**.

### How does the client generate the signature?

After constructing the request object containing valid fields and **the exact body bytes to be sent**, the client applies the same contract:

```java
byte[] canonical = RequiredHmacRequestComponents.canonicalBytes(request);
byte[] mac = RequiredHmacRequestComponents.sign(secret, canonical);
String signatureHex = HexFormat.of().formatHex(mac);
// Send signatureHex in X-Signature; never put secret on HTTP.
```

On the client, `trustedAudience` reflects the **configured HTTPS origin**; on the server, it must be determined from the trusted destination route prior to verification. If the client signs a target or body different from what is actually transmitted, a signature mismatch is the intended behavior.

### Server verification sequence

```mermaid
flowchart TD
    A["HTTP request reaches gateway / server"] --> B["Validate HTTP parse + mandatory fields"]
    B --> C{"Complete and valid syntax?"}
    C -->|No| R["Reject"]
    C -->|Yes| D["Resolve trusted route/audience and key ID"]
    D --> E{"Key active and profile/route allowed?"}
    E -->|No| R
    E -->|Yes| F["Rebuild canonical request from method, URI, headers, body bytes"]
    F --> G["Compute HMAC-SHA256 and compare MAC"]
    G --> H{"MAC valid?"}
    H -->|No| R
    H -->|Yes| I["Timestamp freshness + atomic nonce claim"]
    I --> J{"No replay?"}
    J -->|No| R
    J -->|Yes| K["Authorization + business handler"]
```

Timestamps may be checked before MAC to reject invalid data cheaply, provided **no security side effect occurs** before the signature is valid. In particular, claim nonces **only after verifying a valid MAC** so forged requests cannot easily occupy slots in the nonce store. If the key store or nonce store is unavailable, the server must **fail closed**, never bypassing authentication/replay checks.

## 8. Replay Protection: Timestamp and Nonce Have Two Responsibilities

Including timestamp and nonce in the canonical request **only prevents modifying those two fields**. A signed request can still be replayed verbatim multiple times with a valid HMAC. To block replays, the server needs:

1. **Freshness:** parse `X-Timestamp` in the specified UTC format and reject if outside the window, e.g., ±5 minutes; synchronize clocks across nodes.
2. **Uniqueness:** client generates a sufficiently strong random nonce per request; server atomically stores `(key ID, nonce)` via insert-if-absent in a shared store.
3. **Adequate TTL:** when allowing skew both in the future and past by ±5 minutes, a request arriving early can remain valid for nearly 10 minutes; an 11-minute TTL in the example adds a small safety margin.
4. **Replay vs. retry:** for transfer transactions, enforce a business-layer **idempotency** policy for legitimate retries. Sign the idempotency key if it governs processing state.

The nonce store blocks **the second use**, yet cannot distinguish an original request from a relayed copy **that arrives first**. HTTPS/TLS, server identity verification, and secret protection remain essential layers. HMAC verifies the caller/credential and integrity of signed data; it **does not grant permission to transfer funds**.

## 9. Gateways, Proxies, and Components Prone to Drift

Treat this request path as part of the contract design:

```text
Client --HTTPS--> API gateway --TLS/mTLS or trusted transport--> Backend
                     |                |
                     |                +-- HMAC verifier + handler
                     +-- rewrites? / headers? / decompress?
```

Scenarios that must be verified:

| Scenario | Affected Component | Requirement |
| --- | --- | --- |
| Proxy turns `/v1/a%2Fb` into `/v1/a/b`. | Raw path / resource. | Verification and routing must agree on target; reject ambiguous cases. |
| Gateway reorders `?b=2&a=1` to `?a=1&b=2`. | Raw query. | Contract must state whether sorting/normalization happens; test against fixtures. |
| Gateway overwrites `Host` or `X-Forwarded-Host`. | Audience/route. | Never trust caller-set forwarding headers; bind audience to authenticated route. |
| Framework merges duplicate headers or trims whitespace. | Signed header values. | Explicit extraction rules; reject ambiguous signed headers. |
| Proxy decompresses gzip before backend computes digest. | Body bytes, possibly Content-Encoding. | Sign the exact bytes and interpretation the backend actually uses. |
| Client uses HTTP/2, backend sees HTTP/1.1. | Method, authority, target, headers. | Adapter normalizes to the same canonical contract; never sign hop-by-hop framing. |
| Body parser parses and re-serializes JSON. | Raw body digest. | Verify on the byte snapshot the handler uses, or publish a concrete canonical JSON scheme. |

If the gateway performs HMAC verification, the backend must trust authentication/identity results only when passed over a protected channel and route. The backend must prevent clients from calling it directly and injecting `X-Authenticated-Client`.

## 10. Test Matrix for Required Components

Every client and verifier should use **golden fixtures** containing HTTP request, canonical UTF-8 bytes, body bytes, test secret, expected MAC, and expected result. For negative tests, mutate **one field** while keeping the signature to confirm whether it is within the protected scope.

| Test Case | Expected Result |
| --- | --- |
| Request conforms to contract, active key, fresh nonce, valid timestamp. | MAC passes; forwarded to business authorization. |
| Missing `X-Key-Id` or unknown key ID. | Rejected; never iterate through all secrets to guess key. |
| Missing `X-Signature`, 63-char hex, uppercase when contract mandates lowercase. | Rejected for missing/invalid format. |
| Missing/duplicate `X-Signature-Version`, or version outside allowlist. | Rejected; never fall back to legacy versions. |
| Missing `X-Timestamp` or `X-Nonce`, malformed timestamp, or duplicate nonce. | Rejected per contract / anti-replay. |
| Change `POST` to `PUT` or alter signed path/ID/query. | Rejected by route/schema or MAC mismatch. |
| Change `Content-Type` to `text/plain` or add a duplicate signed header. | Rejected; never let parser pick a different interpretation. |
| Flip one body byte, add JSON whitespace, or reorder fields. | Digest/MAC differs; old signature invalid. |
| Change origin, route, or audience while keeping old signature. | Rejected by key scope, route binding, or canonical MAC. |
| Empty body on POST endpoint requiring a body. | Rejected per contract and business validation. |
| Empty body on GET endpoint with an empty-body digest rule. | Uses SHA-256 digest of empty byte array; never drop digest line. |
| Unsigned header modified. | MAC may still match; assess security impact and update contract if needed. |
| Gateway rewrites path, query, or decompresses body before verifier. | Fixture discrepancy caught; fix signing/verify point, never drop critical signed fields. |
| Valid HMAC request replayed with old nonce. | MAC still matches, yet nonce store must reject replay. |
| Revoked key or caller lacks authorization. | Rejected even when MAC is computed accurately. |

### Applied exercises

Using the sample request in section 6, perform four experiments:

1. Remove `X-Timestamp`; explain why the verifier must reject **before** attempting to assemble an incomplete canonical message.
2. Keep the JSON body, change `currency=VND` to `currency=USD`, and check the old signature. Distinguish route policy errors from HMAC errors.
3. Change `amount` from `500000` to `500001`, recompute SHA-256(body), and compare MACs before and after.
4. Resend the exact request with the same nonce within the time window; explain why a valid signature **does not** mean it may be processed a second time.

For each experiment, record **the changed field, corresponding canonical bytes, MAC result, replay result, and authorization result**. That is how you determine precisely whether a field is signed, policy-checked, or unprotected.

## 11. Design Checklist

- [ ] Publish **the required list per endpoint and signature version**, instead of assuming HMAC itself dictates HTTP fields.
- [ ] Protect **method, target, audience/route, signed headers, and body** matching business semantics; clearly define empty vs. absent fields.
- [ ] Use a key ID pointing to a secret from a trusted store, with active/revoked states and tenant/service scope; never send secrets in requests.
- [ ] Signature version must select **one** server-permitted canonicalizer/algorithm; never fall back on MAC failure.
- [ ] Timestamp and nonce are **signed** fields checked for freshness/uniqueness; nonce store uses atomic operations across instances.
- [ ] Signature is HMAC output, transmitted in consistent encoding, checked for exact length, and compared with an appropriate function.
- [ ] Independently compute body digest over the bytes the handler will use; specify JSON, compression/decompression, and empty-body handling.
- [ ] Reject duplicate signed headers, CR/LF, ambiguous URL/percent-encoding, and untrusted forwarding metadata.
- [ ] Test identical canonical bytes across client, API gateway, reverse proxy, and backend; verify policy, replay, and authorization operate independently.
- [ ] Keep using HTTPS/TLS for transport security and server authentication; **HMAC request authentication does not replace authorization**.

**Key takeaway:** "Required components" in an HMAC HTTP request operate at two levels: **values required to be present to create/verify the signature** and **components governing request behavior that must be bound by the signature or an equivalent trusted policy**. A secure design demands an explicit canonical request, verified key/version/timestamp/nonce, consistent business data across gateways, and post-authentication permission checks.

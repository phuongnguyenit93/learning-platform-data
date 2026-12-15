# Choosing Request Components — Designing HMAC Signing Scope for HTTP APIs

## 1. The Most Important Decision Is Not Choosing SHA-256 or SHA-512

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, the client and server use a *shared secret* to compute and verify an HMAC over a **canonical request**. You can use HMAC-SHA256 with a strong secret and a proper signature comparison, yet the system remains vulnerable if **essential request components needing protection are left unsigned**.

For instance, if the signature is computed over `method + timestamp + nonce + body` while omitting `path`: the same signature can be used against a different path before the nonce is consumed, even though the HMAC computation itself is flawless. Conversely, signing every header byte without a canonicalization contract causes the client, gateway, and backend to produce different signatures simply because headers were reordered or forwarded differently.

**"Choosing request components"** is a design decision: which parts determining *who*, *calling what action*, *on which resource*, *with what data*, and *on which attempt* must be bound by the MAC? Which parts may legitimately change in transit and should be excluded from the signature?

Learning outcomes:

- From the threat model, identify fields that are **mandatory to sign**, **contextually signed**, and **intentionally unsigned**.
- Define a signature profile precise enough at the byte level for SDKs, gateways, and backends to implement identically.
- Distinguish raw path/query from decoded/normalized URIs; determine the trust point across proxies.
- Know when to sign `Content-Type`, tenant, idempotency key, authority, and body digest.
- Design timestamp/nonce, key ID, version, key rotation, and permission checks as complementary mechanisms that do not replace one another.
- Use Java 17/JUnit 5 to prove that altering a **signed component** invalidates the signature while avoiding false test passes from replay or clock skew.

> **Principle:** If a component changes the security meaning of a request, its integrity must be bound via the signing contract or an equivalent trusted mechanism, verified at the exact processing boundary. There is no single universal list of mandatory HMAC fields for all systems.

## 2. Start from the Threat Model and HTTP Path

Before writing `Mac.getInstance("HmacSHA256")`, map where the request travels:

```mermaid
flowchart LR
    A["Client SDK: build request & sign"] --> B["TLS / HTTP"]
    B --> C["CDN / gateway / reverse proxy"]
    C --> D["HTTP parser & HMAC verifier"]
    D --> E["Timestamp, replay store, principal"]
    E --> F["Authorization"]
    F --> G["Router & business handler"]
```

At each point, answer:

1. **What changes the action?** Method, path, query, or functional headers that can lead to a different route, tenant, or operation.
2. **What changes the data?** Body bytes, `Content-Type` format, payload-version headers, or idempotency keys.
3. **What determines credential identity?** Key ID, client/tenant scope, and signature profile.
4. **What distinguishes the attempt?** Signed timestamp and nonce; the replay store must actually enforce anti-replay rules.
5. **What is modified by proxies?** Path prefixes, percent-encoding, host, headers, transfer encoding, body compression, or query ordering.
6. **What may stay outside the MAC?** Observability metadata such as trace IDs if they have zero impact on authentication, authorization, or business content.

Attackers cannot always tamper with a request over a TLS connection. However, requests can be altered in the client SDK, misconfigured proxies, overly trusted intermediaries, or where a valid signature is reused with unprotected fields. The threat model must consider the case where **the received components differ from what the client intended to sign**.

### Two Failure Modes to Distinguish

- **False acceptance:** the server successfully verifies the signature even though the target request changed in a security-meaningful part. For example, the client signs `/orders/123`, but the backend processes `/orders/999` without checking path integrity.
- **False rejection:** legitimate requests are rejected because parties selected the same fields but canonicalized them differently. For example, the client signs `/a%2Fb`, while the gateway decodes it to `/a/b` before the backend constructs the signing string.

The design goal is both to prevent false acceptance and to establish a consistent contract that avoids unnecessary false rejections.

## 3. Request Component Selection Matrix

| Component | Recommendation | Rationale | Contract Details to Lock Down |
| --- | --- | --- | --- |
| Signature profile/version | **Sign** | Prevents silent reinterpretation or downgrade | Version name, algorithm, canonical schema |
| Key ID | **Sign** | Binds message to selected credential | Key scope per client/tenant; key rotation |
| HTTP method | **Sign** | Distinguishes `GET`, `POST`, `DELETE`… | Case, method token, allowed normalization |
| Path | **Sign** | Binds endpoint/resource | Raw/canonical path, proxy prefix, percent-encoding |
| Query string | **Sign** if it affects resource, data, or action; usually sign all | Prevents tampering with filters, IDs, amounts, or behavior | Ordering, duplicates, `+` sign, percent-encoding, empty values |
| Authority/Host | **Sign when it affects routing, tenant, or target API** | Prevents virtual-host or host-based tenant confusion | Host/port, casing, trusted ingress |
| `Content-Type` | **Sign when it controls body decoding/meaning** | Switching parser mode can alter semantics | Whitespace, charset, parameters, duplicates |
| Body | **Sign digest of exact body bytes** if body is meaningful | Prevents payload tampering after client signs | Raw bytes, compression boundary, streaming, size limits |
| Timestamp | **Sign** if used for freshness | Prevents extending request validity time | Epoch seconds/millis, grammar, clock window |
| Nonce | **Sign** if used for anti-replay | Prevents swapping the nonce on a signed request | Nonce generation, namespace, TTL, atomic reserve |
| Client/tenant ID in header | **Sign or bind via trusted credential and policy** | Prevents scope confusion, cross-tenant access | Header origin, key lookup, authorization |
| `Idempotency-Key` | **Sign if header governs business idempotency** | Prevents swapping deduplication keys | Grammar, scope, TTL, duplicate headers |
| `Content-Encoding` and body-interpretation headers | **Sign or control via trusted contract** | Prevents byte-meaning confusion pre/post decompression | Where body bytes are captured, decompression rules |
| `X-Trace-Id`, `Traceparent` | **May omit from signing** if used strictly for observability | Avoids breaks when proxies inject trace headers | Never use them as identity or permissions if unprotected |
| `Connection`, `Transfer-Encoding`, hop-by-hop headers | **Do not sign directly** in most contracts | Legitimately modified by proxies | Protect payload meaning at the appropriate layer |
| `Authorization` / credential headers | **Design explicitly**, do not self-referentially sign the signature itself | Avoids self-reference loop | Sign version, key ID, timestamp, nonce; specify exact included headers |

"**Sign**" here means including the component in the canonical message prior to computing the HMAC; signing is effective only for the **value actually verified**, not a value residing in another untrusted header.

### Selection Rule via the Question "What If This Field Changes?"

For each field, run a counterfactual check: hold everything else constant, change only that field, and ask whether the request selects a different **resource, action, permission, or data**. If yes, the field must be signed or bound by another provable trust mechanism.

For example, `X-Trace-Id` used only for logging can remain unsigned. But if the engineering team later uses the trace ID as an idempotency key, the design must be re-evaluated: that same field now affects business state, making the original decision obsolete.

## 4. An Illustrative, Self-Contained, Byte-Deterministic Signature Profile

Suppose an API only serves on a fixed authority `api.example.test` behind a trusted gateway. Signed requests look like:

```http
POST /v1/orders?customer=a%2Fb HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Version: hmac-v2
X-Key-Id: partner-42-key-a
X-Timestamp: 1795800000
X-Nonce: nonce-4f0b92ec47a1
X-Signature: <base64url-without-padding>

{"sku":"A1","quantity":2}
```

This example uses a **placeholder signature**, not a literal request you can send verbatim. The timestamp is illustrative only; HTTP tests must use timestamps within the allowed window.

The illustrative `hmac-v2` contract defines:

- Algorithm: **HMAC-SHA-256**; full 32-byte MAC, encoded as **unpadded Base64url** on the wire.
- Key: looked up by `(client/tenant, keyId, profile)`; clients cannot choose arbitrary secrets. Each profile/client has strong-entropy keys with ACTIVE/REVOKED state and rotation policy.
- Body digest: **SHA-256** of body bytes at the finalized signing boundary, formatted as **64 lowercase hex characters**.
- Canonical string: **10 lines**, UTF-8 encoded, joined by LF (`\n`), **no trailing LF**; invalid LF/CR inside field values are forbidden.
- Authority: lowercase hostname from **trusted ingress**; the example has no port and accepts only `api.example.test`. Multi-host/port systems must define explicit normalization rules.
- Target: **raw origin-form request-target** containing path and query per contract, without fragment. In this example, `/v1/orders?customer=a%2Fb` and `/v1/orders?customer=a/b` are distinct values.
- `Content-Type`: requires a **single value**; the illustrative contract supports only `application/json` or `application/octet-stream`, exact lowercase without parameters. Real projects may need explicit charset/parameter rules.
- Timestamp: epoch **seconds** as ASCII digits; checked against a time window. Nonce: 8–64 ASCII characters matching a strict grammar; after valid HMAC, reserved atomically.
- Signature version, key ID, method, authority, target, content type, timestamp, nonce, and digest are all **signed**.

A concrete canonical request:

```text
HMAC-REQUEST
hmac-v2
partner-42-key-a
POST
api.example.test
/v1/orders?customer=a%2Fb
application/json
1795800000
nonce-4f0b92ec47a1
<lowercase-hex-SHA256-of-raw-body>
```

**Why sign version and key ID?** Switching `hmac-v2` to another profile or swapping key ID after signing must alter the verified message. Server-side key registration and allowed profiles act as an **additional control**: a mathematically valid signature with a legacy secret cannot bypass a decision to retire an old profile.

**Why put `HMAC-REQUEST` on the first line?** It serves as a *domain separator* distinguishing HTTP authentication signatures from other uses. Secrets should never be shared across different protocols even with domain separation; keeping keys separate per purpose remains best practice.

**Limitations of this contract:** It does not sign headers other than `Content-Type`. If `Accept-Language`, `X-Tenant-Id`, `Idempotency-Key`, or a business-version header affects authorization, side effects, or body interpretation, it must be added to a **versioned signature profile** or protected by another trusted mechanism. Never assume HMAC automatically protects all HTTP headers.

## 5. Method, Path, and Query: Protecting "Where to Go, What to Do"

### 5.1. Method

Two requests with identical URI/body but different methods can carry very different security semantics: `GET /orders/123` and `DELETE /orders/123` cannot share a signature. Signing the method binds the HTTP action.

The contract must define representation: e.g., accept method tokens without implicit case-folding in the verifier, or enforce an agreed method set. Do not sign `request.getMethod()` on one side and an untrusted method-override header on the other.

### 5.2. Path

The path typically identifies the endpoint and resource. Omitting the path can leave a signature valid for a resource other than the intended signed target. Signing a route template `/orders/{id}` is **not enough** to protect `id` when the ID identifies the resource. You must protect the path value the router actually dispatches on.

When a gateway rewrites `/api/v1/orders/123` to `/v1/orders/123`, decide whether the verifier runs **before rewrite** or the backend receives a trusted canonical target post-rewrite. Never accept a client-supplied `X-Original-URI` as proof of the original path.

### 5.3. Query String

Query parameters are not merely "optional extras": `?customer=a`, `?amount=100`, or `?action=cancel` can alter request semantics. Omitting the query allows altering the query while retaining a valid HMAC even though business behavior changed.

When signing the query, explicitly decide:

- Sign the **raw query verbatim** in wire order, or parse and sort it? This lesson's example uses raw target, so changing `a=1&b=2` to `b=2&a=1` changes the signature.
- How are duplicate `id=1&id=2` handled? Client and server must not apply "first-wins" on one side and "last-wins" on the other.
- Are `+` and `%20` treated as equivalent? That is an encoding/parser rule, not something to guess.
- When there is no query, is the representation `/orders` or `/orders?`? The contract must pick one deterministic value.
- Are percent-encoding hex case, encoded slashes, and dot segments normalized?

If normalization is chosen, publish the **exact canonicalization algorithm** and test the bytes received on both sides. Never fix mismatches by trying multiple target variants until a signature happens to match.

## 6. Authority and Signed Headers: Sign What Matters Without Missing Trust Boundaries

### When Should Authority Be Signed?

If a single IP/gateway serves multiple virtual hosts or host-based tenants, changing `api.tenant-a.test` to `api.tenant-b.test` can route the request into a different data scope. In that case, authority (normalized hostname/port per contract) should be a signed component or bound to the client/route via trusted ingress policy.

In HTTP/1.1, authority typically relates to `Host`; in HTTP/2 it is `:authority`. Do not sign an arbitrary string from a client-supplied `X-Forwarded-Host`. The gateway must validate and determine the authoritative host, strip forged forwarding headers, and pass a trusted value if the backend verifies.

### Which Headers Should Be Signed?

Ask whether a header can alter:

- **Payload semantics:** `Content-Type`, `Content-Encoding`, schema version.
- **Identity/permission scope:** `X-Tenant-Id`, client-specific routing.
- **Business behavior:** `Idempotency-Key`, request-type or impactful feature headers.
- **Cache / signing contract:** Headers that could alter processed/signed content where confusion risk exists.

Hop-by-hop or trace headers that proxies are permitted to generate should usually **not** be signed if they do not affect security or business logic. If they are genuinely relied upon for trust decisions, move that decision to an authenticated source or add the corresponding field to the contract.

### Header Normalization Rules Are Part of the Contract

HTTP field names are **case-insensitive**, while field values may be case-sensitive depending on definition. For example:

```http
Content-Type: application/json
content-type: application/octet-stream
```

If an API permits only one `Content-Type`, the two lines above are **duplicates** by header name and must be handled per policy—do not let the gateway pick one value while the backend picks the other.

Requirements to establish:

1. List the exact **signed header names** (canonical names usually lowercase) and value rules.
2. Check for missing, duplicate, oversized headers, control characters, CR/LF, obs-fold, or invalid formats.
3. Do not implicitly trim, merge, or sort values unless permitted by contract.
4. If multi-value headers are allowed, define serialization and ordering; if unnecessary, it is simpler to **reject duplicates** on signed headers.
5. Run differential tests through reverse proxies and frameworks, as Java `Map<String, String>` representations may already discard duplicate information beforehand.

Do not include `X-Signature` itself inside the canonical string in a self-referential loop; normally **version, key ID, and request metadata** are signed, and the signature is attached afterward.

## 7. Body: Raw Bytes, Digest, Content Encoding, and Streaming

Most `POST`/`PUT`/`PATCH` APIs use the body to create or update data. Omitting the body from the HMAC allows modifying the payload while preserving the signature over the rest, absent equivalent protection. A common approach is signing the **SHA-256 digest of the body bytes** rather than concatenating large bodies into the canonical string.

Clearly define which bytes constitute **"body bytes"**:

- Captured **before or after** `Content-Encoding: gzip` decompression?
- HTTP entity bytes after transfer framing (`chunked`) has been stripped, or raw bytes before framing?
- Does any middleware read, deserialize, and re-serialize JSON—altering whitespace or field order—before the verifier reads it?
- For multipart, file uploads, binary payloads, and non-UTF-8 charsets, is hashing raw bytes mandatory?
- For an empty body, must the digest be the SHA-256 of the **empty byte array**?
- At which layer are size limits, streaming, cancellation, and timeouts enforced?

In this lesson's example, sign the `SHA-256` of body bytes **after HTTP transfer framing is handled but before any application-level content transformation**. If a gateway or HTTP stack decompresses automatically before the verifier receives the body, specify the verifier placement and `Content-Encoding` consistently; never assume the SHA-256 of compressed bytes equals the SHA-256 of decompressed bytes.

To handle large bodies, the verifier can compute the digest in a **streaming** manner with size and time bounds; there is no need to buffer the entire body in memory solely for MAC computation. If downstream handlers need to read the body again, design appropriate bounded caching/spooling/stream-wrapping. Never let the filter drain the stream leaving the handler with an empty body or different bytes than what were signed.

### Semantically Identical JSON with Different Bytes

Two bodies:

```json
{"amount":100,"currency":"VND"}
```

and

```json
{"currency":"VND", "amount":100}
```

usually represent identical business data, yet have **different raw bytes**. Under a raw-body-bytes signing contract, the signatures must differ. If you want to sign a semantic canonical JSON form, you need a formal canonical JSON standard specifying numbers, Unicode, key ordering, nulls, duplicate keys, etc. Do not simply parse and re-serialize on client and server using framework defaults.

## 8. Timestamp, Nonce, Key ID, and Version: Don't Confuse Integrity with Authentication

### Timestamp and Nonce Must Be Signed AND Verified

If the timestamp is unsigned, someone can alter the time to extend the request's validity. If the nonce is unsigned, it can be swapped to evade replay checks. Yet **putting timestamp/nonce into the canonical message only binds them to the signature**; it is not enough by itself to stop replay.

The server must:

- Parse the timestamp per fixed unit and grammar, checking against current time and clock skew.
- Verify the nonce has sufficient uniqueness per contract; reserve it via an atomic operation (`SET NX`/`putIfAbsent` or equivalent) in a shared replay store.
- Set a TTL at least covering the defined acceptance window; prevent races when concurrent requests hit different nodes.
- Define the nonce namespace by verified principal/tenant or agreed scope; do not inadvertently allow the same principal to replay across another key ID/profile simply because the replay key embeds the version.
- Define fail-closed/failure behavior when the replay store is unavailable, especially for side-effecting endpoints.

Ideally, reserve the nonce **only after** MAC and freshness pass, **before** invoking business logic. That prevents forged requests with bad signatures from consuming legitimate nonces. A request that passed nonce reservation but suffered a network error can be retried with a **new nonce**, paired with a **business idempotency key** to prevent duplicate business creation.

### Key ID and Version: Selecting the Right Credential/Profile

Client-supplied key ID and version are **not yet proof of authentication**. The server uses them to look up the **registered and currently eligible** key and profile scoped to that client/tenant. Each request is verified against **only one** allowed profile; never try multiple algorithms, secrets, or canonicalizations in sequence until one happens to match.

During key rotation, multiple `ACTIVE`/`VERIFY_ONLY` keys may overlap per policy, but a compromised secret must be revoked; continuing to verify with a leaked secret lets an attacker holding it mint new requests. Profile version binds the signature to a signature contract, not to authorization grants.

### Authentication Is Not Authorization

Once the key, MAC, and anti-replay checks succeed, the principal can be authenticated. **Authorization** must still verify permissions over method, route, tenant, object ownership, and action. If a MAC is valid for a path the principal is forbidden to access, the system must reject at the authorization layer—that is not an HMAC mismatch.

## 9. Java 17: Building Canonical Bytes Under an Explicit Contract

The snippet below is a **minimal reference signer/verifier** for `hmac-v2` from Section 4 using only JDK 17. It illustrates signing all selected fields; it is not production-ready code. HTTP parsing, resource limits, key retrieval, timestamp freshness, atomic nonces, reverse-proxy trust, and Spring Security filters must be implemented at their respective layers.

To keep the example independently testable, input rules are intentionally strict: authority must be `api.example.test`; `Content-Type` accepts only two values; request-target is ASCII origin-form with valid percent-encoding and no CR/LF/fragment. Production may have multiple hosts, ports, Unicode/IDN, and more content types; version those rules rather than copying demo constraints mechanically.

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;

public final class HmacRequestComponents {
    private HmacRequestComponents() {}

    public record Parts(
            String profile,
            String keyId,
            String method,
            String authority,
            String rawTarget,
            String contentType,
            String timestamp,
            String nonce,
            byte[] body) {}

    private static void requireValid(Parts p) {
        if (p == null || !"hmac-v2".equals(p.profile())
                || p.keyId() == null
                || !p.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || p.method() == null
                || !p.method().matches("[A-Z]{1,16}")
                || !"api.example.test".equals(p.authority())
                || p.rawTarget() == null
                || p.rawTarget().length() > 2048
                || !p.rawTarget().startsWith("/")
                || !( "application/json".equals(p.contentType())
                    || "application/octet-stream".equals(p.contentType()))
                || p.timestamp() == null
                || !p.timestamp().matches("[0-9]{1,19}")
                || p.nonce() == null
                || !p.nonce().matches("[A-Za-z0-9_-]{8,64}")
                || p.body() == null || p.body().length > 1024 * 1024) {
            throw new IllegalArgumentException("Invalid signed request fields");
        }

        // Demo raw request-target: allow only printable ASCII,
        // no fragments, and percent-escapes must have 2 hex digits.
        String target = p.rawTarget();
        for (int i = 0; i < target.length(); i++) {
            char c = target.charAt(i);
            if (c < 0x21 || c > 0x7e || c == '#') {
                throw new IllegalArgumentException("Invalid request-target");
            }
            if (c == '%') {
                if (i + 2 >= target.length()
                        || !isHex(target.charAt(i + 1))
                        || !isHex(target.charAt(i + 2))) {
                    throw new IllegalArgumentException("Invalid percent escape");
                }
                i += 2;
            }
        }

        // Ensure timestamp is a representable positive integer.
        try {
            if (Long.parseLong(p.timestamp()) <= 0) {
                throw new IllegalArgumentException("Invalid timestamp");
            }
        } catch (NumberFormatException overflow) {
            throw new IllegalArgumentException("Invalid timestamp", overflow);
        }
    }

    private static boolean isHex(char c) {
        return (c >= '0' && c <= '9')
                || (c >= 'a' && c <= 'f')
                || (c >= 'A' && c <= 'F');
    }

    // Package-private for dedicated golden canonical bytes testing.
    static String canonical(Parts p) throws GeneralSecurityException {
        requireValid(p);
        String bodySha256 = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(p.body()));

        return String.join("\n",
                "HMAC-REQUEST",
                p.profile(),
                p.keyId(),
                p.method(),
                p.authority(),
                p.rawTarget(),
                p.contentType(),
                p.timestamp(),
                p.nonce(),
                bodySha256);
    }

    private static byte[] mac(byte[] secret, Parts p)
            throws GeneralSecurityException {
        if (secret == null || secret.length == 0) {
            throw new IllegalArgumentException("Missing HMAC secret");
        }
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return hmac.doFinal(
                canonical(p).getBytes(StandardCharsets.UTF_8));
    }

    public static String sign(byte[] secret, Parts p)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(mac(secret, p));
    }

    public static boolean verify(
            byte[] secret, Parts p, String encodedSignature)
            throws GeneralSecurityException {
        if (encodedSignature == null || encodedSignature.length() > 128) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(encodedSignature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(encodedSignature)) {
            return false;
        }

        return MessageDigest.isEqual(mac(secret, p), supplied);
    }
}
```

**What the example actually guarantees:** identical valid `Parts` and secret yield the same 32-byte HMAC; altering method, authority, target, content type, key ID, timestamp, nonce, or body changes the canonical message so the old signature cannot be reused (barring negligible MAC collisions).

**What the example does not yet guarantee:** whether `Parts` was constructed from real HTTP request bytes; whether `api.example.test` was confirmed by a trusted gateway; whether the key ID belongs to the principal and is ACTIVE; whether the timestamp is fresh, the nonce unused, permissions sufficient, or the handler invoked safely. Also `byte[] body` inside the record can be mutated by other code after creation: production should ensure an immutable snapshot or streaming digest at a controlled boundary. Never pass a client-constructed `Parts` object into the verifier and treat that as complete HTTP authentication.

## 10. JUnit 5: Proving Selected Fields Participate in the MAC

The following tests use `HmacRequestComponents` from Section 9. The timestamp is a **fixed fixture**; this is a MAC unit test, not an HTTP freshness test. The secret is a dummy string for testing only.

```java
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class HmacRequestComponentsTest {
    private static final byte[] TEST_SECRET =
            "test-only-secret-for-signer-verifier"
                    .getBytes(StandardCharsets.UTF_8);

    private static byte[] bytes(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    private static HmacRequestComponents.Parts parts(
            String keyId, String method, String authority,
            String rawTarget, String contentType,
            String timestamp, String nonce, byte[] body) {
        return new HmacRequestComponents.Parts(
                "hmac-v2", keyId, method, authority, rawTarget,
                contentType, timestamp, nonce, body);
    }

    private static HmacRequestComponents.Parts baseline() {
        return parts(
                "partner-42-key-a", "POST", "api.example.test",
                "/v1/orders?customer=a%2Fb", "application/json",
                "1795800000", "nonce-4f0b92ec47a1",
                bytes("{\"sku\":\"A1\",\"quantity\":2}"));
    }

    @Test
    void baselineIsValidAndVersionedCanonicalStringIsDeterministic()
            throws GeneralSecurityException {
        var p = baseline();
        String signature = HmacRequestComponents.sign(TEST_SECRET, p);
        assertTrue(HmacRequestComponents.verify(TEST_SECRET, p, signature));

        var empty = parts(
                "partner-42-key-a", "POST", "api.example.test",
                "/v1/orders?customer=a%2Fb", "application/json",
                "1795800000", "nonce-4f0b92ec47a1", new byte[0]);
        String knownEmptySha256 =
                "e3b0c44298fc1c149afbf4c8996fb924"
              + "27ae41e4649b934ca495991b7852b855";
        assertEquals(
                String.join("\n",
                        "HMAC-REQUEST", "hmac-v2",
                        "partner-42-key-a", "POST", "api.example.test",
                        "/v1/orders?customer=a%2Fb", "application/json",
                        "1795800000", "nonce-4f0b92ec47a1",
                        knownEmptySha256),
                HmacRequestComponents.canonical(empty));
    }

    @Test
    void changingTargetOrMethodInvalidatesOriginalSignature()
            throws GeneralSecurityException {
        var p = baseline();
        String signature = HmacRequestComponents.sign(TEST_SECRET, p);

        assertFalse(HmacRequestComponents.verify(
                TEST_SECRET,
                parts(p.keyId(), p.method(), p.authority(),
                        "/v1/orders?customer=a/b", p.contentType(),
                        p.timestamp(), p.nonce(), p.body()),
                signature));

        assertFalse(HmacRequestComponents.verify(
                TEST_SECRET,
                parts(p.keyId(), "PUT", p.authority(),
                        p.rawTarget(), p.contentType(),
                        p.timestamp(), p.nonce(), p.body()),
                signature));
    }

    @Test
    void changingContentTypeOrBodyInvalidatesOriginalSignature()
            throws GeneralSecurityException {
        var p = baseline();
        String signature = HmacRequestComponents.sign(TEST_SECRET, p);

        // In this fixture only api.example.test is allowed as authority.
        // Test changing the signed header value across both valid content types.
        assertFalse(HmacRequestComponents.verify(
                TEST_SECRET,
                parts(p.keyId(), p.method(), p.authority(),
                        p.rawTarget(), "application/octet-stream",
                        p.timestamp(), p.nonce(), p.body()),
                signature));

        assertFalse(HmacRequestComponents.verify(
                TEST_SECRET,
                parts(p.keyId(), p.method(), p.authority(),
                        p.rawTarget(), p.contentType(),
                        p.timestamp(), p.nonce(),
                        bytes("{\"sku\":\"A1\",\"quantity\":9}")),
                signature));
    }

    @Test
    void unexpectedAuthorityIsRejectedByTheFixturePolicy() {
        var p = baseline();
        assertThrows(IllegalArgumentException.class,
                () -> HmacRequestComponents.sign(
                        TEST_SECRET,
                        parts(p.keyId(), p.method(), "other.example.test",
                                p.rawTarget(), p.contentType(),
                                p.timestamp(), p.nonce(), p.body())));
    }

    @Test
    void keyTimestampAndNonceAreBoundToTheSignature()
            throws GeneralSecurityException {
        var p = baseline();
        String signature = HmacRequestComponents.sign(TEST_SECRET, p);

        assertFalse(HmacRequestComponents.verify(
                TEST_SECRET,
                parts("partner-42-key-b", p.method(), p.authority(),
                        p.rawTarget(), p.contentType(),
                        p.timestamp(), p.nonce(), p.body()),
                signature));

        assertFalse(HmacRequestComponents.verify(
                TEST_SECRET,
                parts(p.keyId(), p.method(), p.authority(),
                        p.rawTarget(), p.contentType(),
                        "1795800001", p.nonce(), p.body()),
                signature));

        assertFalse(HmacRequestComponents.verify(
                TEST_SECRET,
                parts(p.keyId(), p.method(), p.authority(),
                        p.rawTarget(), p.contentType(),
                        p.timestamp(), "nonce-4f0b92ec47a2", p.body()),
                signature));
    }
}
```

`changingContentTypeOrBodyInvalidatesOriginalSignature` verifies changing `Content-Type` and body; `unexpectedAuthorityIsRejectedByTheFixturePolicy` checks the policy blocking out-of-scope hosts. Authority is fixed by the fixture grammar; to test **two valid authorities** yielding different MACs, extend the profile to multi-host, bind authority resolved by trusted ingress, and add a negative test changing host while keeping the old signature. Do not treat an arbitrary client-sent `Host` field as trusted evidence merely to enable testing.

The unit tests above prove only that the fields appear in the **HMAC formula**. Since signer and verifier share the canonical function, both could harbor the same bug; **independent golden vectors** from a separate client SDK implementation or verified byte-level specification are required.

## 11. Integration Testing Through Spring Security and Proxies/Gateways

When implementing with Spring MVC (`OncePerRequestFilter`) or WebFlux (`WebFilter`), test along the real chain:

1. The HTTP stack reads the request and rejects malformed, oversized, duplicate headers/targets, or control characters.
2. The HMAC filter determines version, client scope/key ID, and authority/target/body bytes per contract.
3. The key registry looks up the active secret for the valid profile, computes the MAC, and compares against the properly decoded signature.
4. Timestamp freshness is checked; the nonce is reserved atomically before creating an authenticated principal.
5. Authorization checks method, route, principal, tenant, and resource.
6. The handler runs only after the preceding steps succeed.

```mermaid
flowchart TD
    A["Parse HTTP + check grammar/duplicates"] --> B["Select profile/key per policy"]
    B --> C["Build canonical method + authority + target + headers + body hash"]
    C --> D{"HMAC matches?"}
    D -->|No| X["Reject: no principal, no side effects"]
    D -->|Yes| E{"Timestamp and nonce valid?"}
    E -->|No| X
    E -->|Yes| F["Create principal"]
    F --> G{"Authorized for resource?"}
    G -->|No| Y["403 per API policy"]
    G -->|Yes| H["Business handler"]
```

### Mandatory Test Cases

| Mutation / Scenario | Expected Outcome |
| --- | --- |
| Valid request, ACTIVE key, fresh timestamp, fresh nonce | HMAC and anti-replay pass; authorization proceeds |
| Change method while keeping signature | HMAC mismatch |
| Change path `/orders/123` → `/orders/999` | HMAC mismatch |
| Change raw query, order, or duplicate parameter | Under raw-target contract: HMAC mismatch if bytes differ |
| Change authority while backend still routes differently | Rejected by authority binding or HMAC |
| Change `Content-Type` between two valid profile values | HMAC mismatch |
| Change body bytes, JSON whitespace, or UTF-8 | HMAC mismatch if contract signs raw bytes |
| `gzip` body decompressed at gateway across signing boundary | Canonical mismatch detected; no bypass |
| Modify signed timestamp | MAC mismatch or freshness reject; verify exact branch |
| Reuse reserved nonce | Replay rejected; no side effects |
| Two requests with same nonce hit multiple nodes | At most one nonce reservation succeeds in defined namespace |
| Change key ID or version after signing | Policy reject or MAC mismatch; no fallback |
| Revoked key still produces valid signature | Must be rejected due to key policy |
| Missing/duplicate signed header (including different casing) | Rejected per parser contract |
| Proxy-added trace header | Does not break HMAC if trace is outside signing profile |
| Client-set `X-Original-URI` header | Never treated as trusted original target |
| Authenticated `GET`/`POST` lacking principal permissions | Rejected by authorization, not confused with HMAC error |
| Request fails authentication | No principal, handler execution, or side effects |
| URL containing `%2F`, `%2E`, double slashes, empty query | Consistent across client/gateway/backend per golden vectors |

**Preventing false tests:** Do not reuse a nonce already consumed by a positive request when testing mutations; negative requests must use a **fresh nonce**, be re-signed over the *original* content, and then mutate exactly one field. If the same nonce is reused, the server may reject due to replay, failing to prove the MAC covers that field. For timestamp mutation cases, separate MAC-binding tests from freshness-window tests.

MockMvc/WebTestClient can normalize the request-target or headers before the application sees them. Cases involving **raw HTTP bytes, HTTP/2 `:path`, Host/authority, and gateway rewrites** must also run against a real HTTP server/gateway in a test environment.

## 12. Anti-Patterns When Selecting Signed Fields

**Signing only the body.** Endpoint/path or method are unbound; the same payload can carry a different meaning on another route. Fix by signing method, target, and relevant routing components.

**Signing path while omitting query.** Queries can contain IDs, filters, operations, or business values. If query alters request meaning, protect it.

**Signing the post-proxy-rewrite URI while the client signs the external URI.** Both sides disagree on bytes, triggering widespread 401s. Pick a clear verification boundary or trusted mapping and test across the gateway.

**Signing headers arbitrarily in library iteration order.** Header field names are case-insensitive, and duplicates/whitespace may be handled differently across client/gateway/backend. Define a fixed signed-header list and normalization contract.

**Hashing the body after deserializing JSON.** Body bytes or field order may differ across sides. If signing raw body, compute the digest before transformations; if signing semantic JSON, use an explicitly specified canonical JSON format.

**Relying on client-supplied `X-Forwarded-Host`/`X-Original-URI`.** These headers do not become trusted merely by existing. Trust them only after a trusted gateway sanitizes, overwrites, and protects the internal channel.

**Leaving timestamp or nonce unsigned while claiming anti-replay.** An attacker can swap anti-replay fields when the MAC does not bind them. Signing alone is also insufficient: freshness checks and an atomic replay store are still required.

**Treating a valid HMAC as permission for every action.** Credentials may belong to another tenant or lack permissions on the resource. Authorization must run separately after authentication.

**Fixing mismatches by trying every canonical variant.** Trying raw/decoded/normalized paths, multiple algorithms, or multiple secrets until one matches creates algorithm/canonicalization confusion. Version the signature profile and verify only one server-permitted profile.

## 13. Design Exercises and Completion Criteria

### Exercise A — Build a Component Selection Table

Design HMAC for `POST /tenants/{tenantId}/payments?dryRun=false` with a JSON body and `Idempotency-Key` header. State precisely which fields are signed and why, how they serialize into the canonical request, what must be checked by authorization, and how retries are handled when the response is lost.

### Exercise B — Proxy Boundary

A gateway rewrites the public path `/api/v1/orders/123` to `/v1/orders/123`. Choose the verification location, write a golden canonical request, describe how the backend verifies the handled route matches the signed route, and explain why client-sent `X-Original-URI` cannot be trusted.

### Exercise C — Header and Body Mutation

Extend `HmacRequestComponentsTest` to add tests for: content type with charset, empty body, semantically equivalent JSON with different whitespace, duplicate query keys, and malformed percent escapes. Distinguish **parser-invalid** cases from **syntactically valid but HMAC-mismatch** cases.

### Exercise D — Timestamp/Nonce/Key Rotation

Design an end-to-end test with one valid request, one request with the nonce mutated after signing, one replaying a valid nonce/MAC, and one validly signed with a revoked key. For each scenario, state the exact rejection step and assert the handler was never invoked.

### Design Acceptance Criteria

An HMAC signing scope is considered well designed when:

- Every field determining action, resource, tenant, body parsing, and business logic is protected or backed by a provable independent trust mechanism.
- The contract specifies byte encoding, newlines, ordering, signed headers, duplicate policy, raw/canonical path/query, and body digest boundary.
- SDKs, gateways, and backends share **the same independent test vectors** for both valid cases and intentional mutations.
- Signature version, key ID, timestamp, and nonce are bound into the MAC; key policy, freshness, and replay store are still enforced independently.
- Changing any signed field causes rejection **for the right reason**, rather than because a test nonce was reused or the clock skewed.
- Successful authentication never bypasses authorization; failures never create a principal or side effects.
- Plans exist for key rotation, signature profile migration, safe telemetry, and testing through supported proxy/gateway paths.

**Remember:** HMAC protects **exactly the components present in the canonical request**. Field selection must be driven by security semantics and the HTTP processing point: **method, target, authority when routing-relevant, signed headers, body digest, version, key ID, timestamp, and nonce**. A strong signing contract prevents tampering with request meaning while remaining deterministic enough for client, gateway, and backend to reconstruct identical bytes, followed by independent anti-replay and authorization checks.

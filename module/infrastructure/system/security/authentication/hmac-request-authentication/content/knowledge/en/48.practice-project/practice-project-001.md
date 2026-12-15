# Hands-on Project: Designing a Signature Scheme for HMAC HTTP Request Authentication

## 1. Project Context and Requirements

You are responsible for designing a request signing mechanism for an orders API that receives integrations from partners. Each client is issued a **shared secret** and a `keyId` to generate an HMAC message authentication code. The API handles both order read requests and order creation requests; some requests pass through a CDN, an API gateway, and a reverse proxy before reaching the Java/Spring Security application.

This lab belongs to the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module: designing HMAC-based HTTP request authentication built on a **canonical request** comprising the HTTP method, URI, headers, and body per the signing contract; verifying signatures, preventing replay via timestamp/nonce, managing key rotation, and testing across multiple proxy/gateway routes. After successful authentication, the backend must still perform **authorization** checks.

Your task is to build and defend a **first-version signature scheme**, called `HMAC-HTTP-V1`, precise enough that two teams writing SDKs in different languages can produce the **exact same MAC from the same request** without exchanging source code.

### Target Deliverables

The project is complete when you can demonstrate that:

1. There is protocol documentation specifying **which bytes are signed**, field ordering, encoding, parsing rules, and invalid input handling.
2. A Java client generates an HMAC-SHA-256 signature and sends requests according to the published format.
3. An independent verifier reconstructs the canonical request, validates the MAC, timestamp, nonce, and credential status, and creates an authenticated principal.
4. Requests with a modified method, path, query, signed header, or body are rejected; requests reusing a nonce are also rejected.
5. The gateway and backend do not interpret the same request differently; the system does not accept duplicate headers or ambiguous canonicalization.
6. After authentication, the application still rejects clients lacking business permissions; revoked keys are no longer accepted.

**Assumed scope:** Two APIs `GET /v1/orders` and `POST /v1/orders`, HTTPS mandatory, and the client is not a public browser JavaScript application. The sample scheme below is a **project-defined contract**, not a default Spring Security HTTP HMAC standard or a specification that can be inferred solely from header names.

## 2. Threat Model and Security Properties to Preserve

Before writing code, answer: which components can an attacker control, what does the system trust, and what happens if a component is modified?

| Actor / Scenario | Capability | Property to Protect |
| --- | --- | --- |
| Outsider without the secret | Craft requests, modify URL/query/header/body, send forged signatures | Cannot forge an authenticated request for a legitimate client |
| Observer of a valid request | Replay the request or alter part of the request | Timestamp/nonce limit replay; modifying signed bytes invalidates the MAC |
| Proxy/gateway | Rewrite paths, reorder query parameters, change `Host`, add/remove headers | Client and verifier use the same canonicalization contract at the trust boundary |
| Compromised client or leaked secret | Arbitrarily sign requests with the leaked secret | Revoke key, block client, rate-limit, investigate; HMAC alone does not solve secret leakage |
| Valid but low-privilege client | Sign requests accessing another tenant's orders | Authorization denies based on principal, route, and resource |
| Parallel running instances | Process two requests with the same nonce nearly simultaneously | Nonce is claimed atomically via a shared store |
| Operations rotating keys | Allow old and new keys during a transition window | Each `keyId` maps to its exact secret/profile; revoked keys are always rejected |

HMAC provides proof that the sender **has the ability to use the shared secret** and that the signed content has not been altered beyond someone able to recompute the tag. It **does not encrypt the body**, does not grant access rights on its own, does not replace TLS, and does not stop an attacker holding a stolen secret from generating new signatures.

Invariants to check during review:

- **Same permitted semantics → same signing representation** for variants declared equivalent by the profile, such as the order of single-valued query parameters.
- **Different security semantics → different signed bytes** or early input rejection. There must be no situation where the verifier uses the first parameter while the controller uses the last parameter.
- **One request selects one profile.** Do not try multiple MAC computation variants until one matches.
- **A valid signature does not equate to authorization.** The principal is created after MAC/replay checks, while access decisions are performed in a separate step.

## 3. Freezing the `HMAC-HTTP-V1` Design

### 3.1. Algorithm, Keys, and Tag

| Property | Convention for This Lab |
| --- | --- |
| Signature profile | `HMAC-HTTP-V1`, immutable rules within the same version |
| MAC | HMAC-SHA-256; JCA algorithm name is `HmacSHA256` |
| Secret | 32 random bytes from a CSPRNG per client/key; stored via secret manager/KMS |
| MAC tag | Full 32 bytes, truncation disallowed |
| Wire encoding | Standard RFC 4648 Base64 with padding; 44 characters for 32 bytes |
| Key identifier | Header `X-HMAC-Key-Id`, ASCII value `[A-Za-z0-9._-]` from 1 to 64 characters |
| Timestamp | Header `X-HMAC-Timestamp` as Unix UTC seconds in minimal decimal form, no plus sign or leading zeros |
| Nonce | Header `X-HMAC-Nonce`, 16 random bytes represented as **32 lowercase hex digits** |
| Signature | Header `X-HMAC-Signature`, containing only the Base64-encoded tag |
| Clock skew | Accepted when `abs(serverNowSeconds - timestamp) <= 300` |
| Replay | Only one claim allowed for the same `keyId + nonce`; stored in a shared store, TTL at least 660 seconds in this lab |
| Audience | Constant `orders-api.prod` on both client and verifier; separate staging/prod environments |

**Why choose HMAC-SHA-256?** The algorithm has broad library support, a 32-byte tag is sufficient for this design when the secret has good entropy, and it is easy to test across multiple SDKs. Do not use `SHA256(secret + request)` or an unkeyed request hash as a homegrown MAC.

**Why sign `keyId` and audience?** `keyId` binds the credential identifier into the signed content; audience acts as a domain separator binding the signature to the target API. If the same server hosts two environments/applications with different security meanings, each must use a distinct audience or secret to prevent cross-system replay.

During key rotation, issue a new `keyId` and secret; the old key may remain active for an **approved** overlap period. When a secret is compromised, revoke the key immediately without extending acceptance for migration.

### 3.2. Header Syntax

A signed request must have **exact one** value for each HMAC header:

~~~http
X-HMAC-Key-Id: partner-demo-k1
X-HMAC-Timestamp: 1795860000
X-HMAC-Nonce: 00112233445566778899aabbccddeeff
X-HMAC-Signature: JNnP/SRwQQP9QlRekAGdtXSONTJX+YN8jqH85cJOvo8=
~~~

These names are examples for the project. HTTP header names are case-insensitive; the verifier must treat `x-hmac-nonce` and `X-HMAC-Nonce` as the same name. Values must undergo **strict parsing**: no CR/LF, unexpected whitespace, duplicate values, or invalidly coalesced values. Do not silently take the first value when a request supplies two headers with the same name.

Do not let the client freely pick `alg=none`, `HMAC-SHA1`, or an arbitrary algorithm. Profile `V1` fixes HMAC-SHA-256. Changing the algorithm requires a new profile authorized by the server via key/client policy.

### 3.3. Exact Canonical Request Format

The canonical request is a UTF-8 string of **10 lines**, joined by exact LF (`0A`) bytes, **with no trailing LF**. A line may be empty (for example, `Content-Type` on GET); the order must never change.

| Line | Value |
| ---: | --- |
| 1 | Constant `HMAC-HTTP-V1` |
| 2 | Audience constant `orders-api.prod` |
| 3 | Uppercase HTTP method, only `GET` or `POST` in this lab |
| 4 | Canonical path |
| 5 | Canonical query; empty string if no query |
| 6 | Canonical `Content-Type`; empty string for GET, `application/json` for POST |
| 7 | SHA-256 of **raw body bytes**, 64-character lowercase hex |
| 8 | `keyId` |
| 9 | Decimal Unix seconds timestamp |
| 10 | Lowercase hex nonce |

Formula:

~~~text
canonicalBytes = UTF8(joinWithLF(
  "HMAC-HTTP-V1",
  "orders-api.prod",
  method,
  canonicalPath,
  canonicalQuery,
  canonicalContentType,
  lowerHex(SHA256(rawBodyBytes)),
  keyId,
  timestamp,
  nonce
))  // do not append a trailing newline

signature = Base64WithPadding(HMAC_SHA256(sharedSecret, canonicalBytes))
~~~

Forbid CR/LF characters and invalid values in every input field; keeping a **fixed line count** and validating inputs prevents two field combinations from merging into the same signed string. Do not merely state "sign the URL, body, and headers" while omitting ordering, delimiters, or encoding.

### 3.4. Canonical Path, Query, and Body

**Path** for this project is the request path at the trusted verifier boundary, supporting strictly `/v1/orders` or `/v1/orders/{orderId}` where `orderId` contains only ASCII unreserved characters (letters, digits, `-._~`). Disallow encoded slashes `%2F`, dot-segments `..`, double slashes, or paths rewritten by a proxy without rules. In a real product, a richer RFC 3986 canonical path can be chosen, provided it is documented as a **versioned profile with test vectors**. Do not take a path decoded by the router differently from the signed data.

**Query** in this lab uses **single-valued, order-independent** parameters with the following rules:

1. Take the raw query (excluding `?`); a missing or empty query has an empty string as its canonical query.
2. Split on raw `&`; each component must be `name=value` with a non-empty name; empty values are allowed, but missing `=` or extra delimiters are disallowed.
3. Only ASCII unreserved characters may appear unencoded; all other bytes must be percent-encoded as `%HH`. Raw `+` is invalid; a literal plus sign must be `%2B`.
4. Percent-decode exactly once; validate UTF-8 strictly, rejecting malformed bytes and control characters. Do not apply Unicode NFC/NFD automatically in this sample profile.
5. Re-percent-encode the UTF-8 bytes: keep unreserved characters as-is, and write all other bytes as `%HH` with **uppercase hex**.
6. Reject duplicate names **after normalized decode/encode**, including `a` and `%61`.
7. Sort pairs by the encoded name using ASCII lexicographical order; join `name=value` with `&`.

Examples:

| Raw query | Canonical query / Result |
| --- | --- |
| `status=paid&page=2` | `page=2&status=paid` |
| `page=2&status=paid` | `page=2&status=paid` |
| `q=a%20b` | `q=a%20b` |
| `x=%7e` | `x=~` |
| `x=%2f` | `x=%2F` |
| `x=a+b` | **Reject**: raw `+` |
| `id=1&id=2` | **Reject**: duplicate |
| `id=1&%69d=2` | **Reject**: duplicate after normalize |
| `flag=` | `flag=` |
| `flag` or `a=1&` | **Reject**: invalid syntax |

**Body:** sign the **SHA-256 of the intact body bytes**, without parsing and re-serializing JSON. Changing whitespace, JSON key order, charset, or newlines in the body alters the digest. GET must have an empty body; POST requires exact `Content-Type: application/json` and a JSON body accepted by the application. The verifier must never trust a body digest declared by an external header alone: it must compute the digest itself from the **actual received bytes**.

In this project, the Content-Type line is `application/json` for POST and empty for GET. `application/json; charset=utf-8` is not accepted in V1; supporting header parameters requires publishing canonicalization rules in a new profile or a contract with proven compatibility.

## 4. Mandatory Golden Vector for the Project

This is an independently runnable test vector to verify MAC generation code. **The secret is public test data**—never use it in production.

| Field | Value |
| --- | --- |
| Key hex (32 bytes) | `000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f` |
| Method | `GET` |
| Raw path | `/v1/orders` |
| Raw query | `status=paid&page=2` |
| Canonical query | `page=2&status=paid` |
| Body | Empty byte sequence |
| Content-Type | Not sent; empty canonical line |
| Key ID | `partner-demo-k1` |
| Timestamp | `1795860000` = `2026-11-28T10:00:00Z` |
| Nonce | `00112233445566778899aabbccddeeff` |
| Audience | `orders-api.prod` |

SHA-256 of the empty body:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

Exact canonical request, **containing one blank line immediately after `page=2&status=paid`** and no trailing LF:

~~~text
HMAC-HTTP-V1
orders-api.prod
GET
/v1/orders
page=2&status=paid

e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
partner-demo-k1
1795860000
00112233445566778899aabbccddeeff
~~~

HMAC-SHA-256 output computed from the **188 ASCII characters / 188 UTF-8 bytes** of the canonical request above:

~~~text
MAC hex:
24d9cffd24704103fd42545e90019db5748e353257f9837c8ea1fce5c24ebe8f

MAC Base64 (X-HMAC-Signature header value):
JNnP/SRwQQP9QlRekAGdtXSONTJX+YN8jqH85cJOvo8=
~~~

To run an e2e test with this fixed timestamp, **pin the verifier clock to `2026-11-28T10:00:00Z`** and clear the test nonce before the first run; in real time outside the ±300-second window, this request must be rejected as expired even though the MAC is valid. Sending it a second time with the already-claimed nonce must be rejected as a replay.

Example HTTP request:

~~~http
GET /v1/orders?status=paid&page=2 HTTP/1.1
Host: api.example.test
X-HMAC-Key-Id: partner-demo-k1
X-HMAC-Timestamp: 1795860000
X-HMAC-Nonce: 00112233445566778899aabbccddeeff
X-HMAC-Signature: JNnP/SRwQQP9QlRekAGdtXSONTJX+YN8jqH85cJOvo8=
~~~

Although HTTP `Host` may be `api.example.test`, the v1 policy binds the request to the fixed audience `orders-api.prod`. If the system runs multiple virtual hosts sharing the same audience but differing in permissions, separate audiences/secrets must be used or a strictly defined canonical authority added; never let host differences create an unintended replay path.

## 5. Designing the Client, Gateway, and Server Processing Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant SDK as Client SDK
    participant GW as Gateway / WAF
    participant AUTH as HMAC verifier
    participant KEYS as Credential store
    participant NONCE as Shared nonce store
    participant API as Orders API

    SDK->>SDK: Normalize URI, headers, raw body
    SDK->>SDK: Build canonical bytes and HMAC
    SDK->>GW: HTTPS request + keyId/timestamp/nonce/signature
    GW->>AUTH: Forward request along trust boundary
    AUTH->>AUTH: Strictly parse profile, headers, path, and query
    AUTH->>KEYS: Look up keyId, status, and secret
    KEYS-->>AUTH: Credential, clientId, scopes
    AUTH->>AUTH: Recompute body hash, MAC, timestamp
    AUTH->>NONCE: Atomically claim keyId + nonce
    NONCE-->>AUTH: Accepted or duplicate
    alt Auth failure / replay
        AUTH-->>SDK: 401 with generic message
    else Auth valid
        AUTH->>API: Authenticated trusted principal
        API->>API: Check route/tenant permissions
        alt Insufficient permissions
            API-->>SDK: 403 Forbidden
        else Permitted
            API-->>SDK: Business result
        end
    end
~~~

The flow above is the logical design. In practice, Spring Security may validate certain key/timestamp conditions before computing the MAC to reduce cost, but it must never create an authenticated principal or attribute accountability to a client **solely** from a self-declared `keyId` or header.

**Verifier placement:** Choose either the gateway or the backend as the verification boundary. If placed at the backend, the gateway must preserve the exact representation to be signed or pass the original request-target via authenticated metadata after stripping external headers of the same name. If the gateway verifies and forwards the principal to the backend, the gateway–backend connection must be trusted (e.g., mTLS and appropriate ACLs), and the backend must not trust spoofed identity headers injected by clients.

**Processing invariant:** Block requests with invalid HMAC or replay **before** the controller creates orders, writes data, or enqueues jobs. If a request was already enqueued before blocking a client, a dedicated policy for pending jobs is needed; HTTP checks do not automatically roll back side effects that have already occurred.

## 6. Reference Implementation in Java 17

The code below computes canonical bytes and HMAC and can be included in both the SDK and the test verifier. It is **not a complete HTTP filter**; the parser, canonical path/query, credential lookup, nonce store, and authorization must be added per the project steps.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacHttpV1 {
    private static final String PROFILE = "HMAC-HTTP-V1";
    private static final String AUDIENCE = "orders-api.prod";
    private static final String JCA_MAC = "HmacSHA256";
    private static final int TAG_BYTES = 32;

    private HmacHttpV1() {}

    public static byte[] canonicalBytes(
            String method,
            String canonicalPath,
            String canonicalQuery,
            String contentType,
            byte[] rawBody,
            String keyId,
            long timestampSeconds,
            String nonce) throws GeneralSecurityException {

        // Caller must validate all fields and pass canonicalQuery
        // from the v1 parser; rawBody must never be re-serialized.
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(rawBody);
        String bodySha256 = HexFormat.of().formatHex(digest);

        String canonical = String.join("\n",
                PROFILE,
                AUDIENCE,
                method,
                canonicalPath,
                canonicalQuery,
                contentType,
                bodySha256,
                keyId,
                Long.toString(timestampSeconds),
                nonce);

        // No trailing LF.
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] mac(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        Mac hmac = Mac.getInstance(JCA_MAC);
        hmac.init(new SecretKeySpec(secret, JCA_MAC));
        // Mac is stateful: create per request or isolate per thread.
        return hmac.doFinal(canonicalBytes);
    }

    public static String signBase64(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        return Base64.getEncoder().encodeToString(
                mac(secret, canonicalBytes));
    }

    public static boolean verifyBase64(
            byte[] secret,
            byte[] canonicalBytes,
            String signature) throws GeneralSecurityException {

        if (signature == null || signature.length() != 44) {
            return false;
        }

        final byte[] received;
        try {
            received = Base64.getDecoder().decode(signature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        // Verify full 32-byte tag and canonical Base64 representation.
        if (received.length != TAG_BYTES
                || !Base64.getEncoder().encodeToString(received)
                        .equals(signature)) {
            return false;
        }

        byte[] expected = mac(secret, canonicalBytes);
        return MessageDigest.isEqual(expected, received);
    }
}
~~~

**Usage with the golden vector:**

~~~java
import java.util.HexFormat;

byte[] testSecret = HexFormat.of().parseHex(
        "000102030405060708090a0b0c0d0e0f"
      + "101112131415161718191a1b1c1d1e1f");

byte[] canonical = HmacHttpV1.canonicalBytes(
        "GET",
        "/v1/orders",
        "page=2&status=paid",
        "",
        new byte[0],
        "partner-demo-k1",
        1795860000L,
        "00112233445566778899aabbccddeeff");

String signature = HmacHttpV1.signBase64(testSecret, canonical);
assert signature.equals("JNnP/SRwQQP9QlRekAGdtXSONTJX+YN8jqH85cJOvo8=");
~~~

**Implementation note:** The code intentionally accepts already-normalized values and a test secret; the application must enforce body size, header limits, query syntax, and validation before invoking it. The verifier fetches the secret from the credential store by `keyId`, checks profile/status, and builds `canonicalBytes` from the **actual received request**. Never accept `canonicalBytes` sent directly by the client.

### 6.1. End-to-End Verifier Pseudocode

~~~text
require HTTPS at public boundary
rateLimitUntrustedSourceIfNecessary(request)
envelope = parseStrictHmacV1Headers(request)          // forbid duplicates/mixed
credential = credentialStore.lookup(envelope.keyId)
require credential exists and status == ACTIVE
require credential.allowedProfiles contains "HMAC-HTTP-V1"

path = validateCanonicalPath(getTrustedRawPath(request))
query = canonicalizeRawQuery(getTrustedRawQuery(request))
contentType = validateContentType(request)
rawBody = readBodyWithSizeLimit(request)
require method/body/contentType agree with route contract
canonical = canonicalBytes(method, path, query, contentType,
                           rawBody, envelope.keyId,
                           envelope.timestamp, envelope.nonce)

expected = HMAC_SHA256(credential.secret, canonical)
provided = strictDecodeFullBase64Tag(envelope.signature)
require constantTimeEqual(expected, provided)
require timestampWithinWindow(envelope.timestamp, serverClock, 300s)
require nonceStore.claimOnce(credential.keyId, envelope.nonce, ttl=660s)

principal = authenticatedClient(credential.clientId, credential.scopes)
require client is not blocked
require principal is authorized for route and business resource
execute business operation
~~~

This is **algorithmic pseudocode**, not an HTTP response policy or runnable program snippet. Clearly invalid timestamps may be rejected early, but the nonce must only be recorded **after the MAC is valid** to prevent an attacker from exhausting another client's nonce space with forged requests.

## 7. Timestamp, Nonce, and Key Lifecycle

### 7.1. Multi-Instance Replay Prevention

The scheme accepts timestamps within a ±300-second window, meaning a request with timestamp `T` may be accepted as early as `T - 300` and as late as `T + 300`. Therefore, a nonce claimed at the earliest point must be retained for at least **600 seconds**, plus margin for processing/latency. This lab chooses **660 seconds**, not a 300-second TTL.

This can be implemented via an equivalent atomic Redis operation:

~~~text
SET hmac:nonce:<key-id>:<nonce> 1 NX EX 660
~~~

Accept only when the operation succeeds; duplicate results or nonce store access errors must block business processing. For multi-region deployments, use a single replay-prevention domain or a consistent coordination design; independent per-region nonce caches create replay paths.

**Do not use timestamp alone as the replay key**, because an attacker could replay the same nonce with different valid timestamps if able to sign; the project policy is that each `keyId + nonce` is claimed once within the TTL. Nonces must be generated via CSPRNG for every new request. When a client retries a transaction to avoid duplicate execution, combine this with a business-layer **idempotency key**; replay protection and idempotency solve two different problems.

### 7.2. Credential Management

Minimum credential data design:

~~~yaml
# Illustrative project data, not lesson metadata
keyId: partner-demo-k1
clientId: partner-demo
profile: HMAC-HTTP-V1
status: ACTIVE
notBefore: "2026-11-01T00:00:00Z"
notAfter: "2027-01-01T00:00:00Z"
scopes:
  - orders:read
  - orders:create
secretReference: "secret-manager://example/partner-demo-k1"
~~~

- **Key provisioning:** generate 32 random bytes from a CSPRNG, deliver via a controlled secret channel, and never re-send secrets in logs or tickets.
- **Rotation:** issue a new `keyId` and secret, verify the client has switched, and retire acceptance of the old key on schedule; compromised keys must be revoked immediately.
- **Revocation/blocking:** revoked keys must never produce a principal even if the MAC computes correctly. If an entire client is blocked, enforce it across both old and new keys.
- **Audit:** record trusted `keyId`/`clientId`, request ID, policy version, and internal reason; never log secrets, full MACs, or sensitive bodies.
- **Authorization:** check `orders:read` for GET and `orders:create` for POST; enforce tenant/resource permissions independently if the API holds multi-tenant data.

### 7.3. Response Codes and Error Behavior

| Condition | Expected Behavior |
| --- | --- |
| Missing/invalid credential, bad MAC, out-of-window timestamp, duplicate nonce | Return `401 Unauthorized` with a generic error message; do not run business logic |
| Authenticated but missing scope/resource permission or suspended | Return `403 Forbidden`; log internal reason |
| Rate limit exceeded | `429 Too Many Requests` per gateway/application policy |
| Nonce store or critical verification dependency unavailable | Refuse to process protected requests, return appropriate infrastructure error such as `503`; do not fail open |
| Malformed query or headers | Return a consistent error code per API contract (`400` or `401`), avoiding credential disclosure |

Avoid publicly distinguishing "key exists but wrong secret" from "key does not exist", as this aids client enumeration. The system must still audit the specific reason on a restricted internal channel.

## 8. Milestone-Based Project Implementation Plan

### Milestone A — Lock Down the Contract Before Coding

Write a one-page specification covering version, headers, algorithm, the 10-line canonical request, body digest, query/path handling, malformed input rules, timestamp window, and nonce policy. Attach the golden vector from Section 4. Someone unfamiliar with the client code must be able to reproduce the MAC result.

**Acceptance criteria:** A reviewer can answer five questions: how an empty body is signed; whether the timestamp is in seconds or milliseconds; how duplicate queries are handled; whether the string has a trailing LF; and whether the client can choose an arbitrary algorithm.

### Milestone B — Client Signer

Write an SDK that produces raw body bytes and query per the contract, generates a fresh nonce, reads the timestamp from the clock, builds canonical bytes, computes HMAC, and places the tag in the header. Never sign a JSON object and re-serialize it again for transmission.

**Acceptance criteria:** The SDK produces the exact golden vector signature; randomized inputs can be verified by an independent verifier.

### Milestone C — Server Verifier

Implement strict parsing, credential lookup, canonicalization using **actual received data**, byte-level MAC comparison, clock checks, and atomic nonce claiming. Execute inside a filter/security chain before controllers; produce a principal carrying `clientId`/`scopes` upon success.

**Acceptance criteria:** Zero side effects occur on bad MAC, replay, revoked key, or policy-blocked client. Tests for `401`/`403` clearly separate authentication from authorization.

### Milestone D — Gateway and Cross-System Testing

Test across the client → gateway → backend path. Log profile and reason in a controlled manner; verify the proxy does not rewrite paths, queries, or bodies in a way that invalidates signed data. If the gateway authenticates centrally, pass the attested principal to the backend and strip spoofed Internet headers.

**Acceptance criteria:** The same request yields the same MAC over HTTP/1.1, HTTP/2, and across instances/regions as supported by the gateway; of two requests racing on one nonce, only one is accepted.

### Milestone E — Operations and Maintenance

Create runbooks for key rotation, revocation, clock skew handling, monitoring `INVALID_MAC`, `REPLAY`, and `KEY_REVOKED` rates, and alerting on error spikes after proxy changes. Define how to roll back while keeping revoked keys revoked.

**Acceptance criteria:** Evidence of issuing a new key, migrating the SDK, expiring the old key, and detecting requests signed with the old key after revocation.

## 9. Test Matrix and Acceptance Criteria

| ID | Test Case | Required Outcome |
| --- | --- | --- |
| T01 | Golden vector GET from Section 4 | Base64 MAC matches exactly |
| T02 | GET query with reversed order but identical semantics | Same canonical query, verifies with corresponding signature |
| T03 | Change `GET` to `POST`, keep signature | Rejected |
| T04 | Change `/v1/orders` to another route | Rejected or route disallowed by grammar |
| T05 | Change `page=2` to `page=200` | Invalid MAC |
| T06 | Add `id=1&id=2` or `id=1&%69d=2` | Reject duplicate |
| T07 | Send `q=a+b`, malformed escapes, or invalid UTF-8 query | Reject before business logic |
| T08 | Alter 1 byte of POST body after signing | Invalid MAC |
| T09 | POST Content-Type other than `application/json` | Rejected per contract |
| T10 | Alter signed timestamp or nonce, keep signature | Invalid MAC |
| T11 | Valid MAC, timestamp outside ±300 seconds | Rejected |
| T12 | Replay an accepted request with the same nonce | Rejected on second attempt |
| T13 | Two instances receive the same nonce nearly simultaneously | One claim succeeds, the other is rejected |
| T14 | Send two duplicate signature/timestamp headers | Rejected; do not arbitrarily pick the first value |
| T15 | Malformed Base64 signature, wrong padding, or truncated tag | Rejected |
| T16 | Non-existent or revoked `keyId` | Rejected; no principal issued |
| T17 | New key works while old key is revoked | New request succeeds; old key rejected |
| T18 | Client with valid MAC lacks `orders:create` | `403`; order not created |
| T19 | Blocked client with multiple active keys | All keys belonging to the client rejected |
| T20 | Proxy alters path/query/body representation | Mismatch detected or trust boundary configured properly |
| T21 | Attacker sends `X-Forwarded-Host`, `X-Original-URI` | Verifier does not trust metadata from unconfigured sources |
| T22 | Nonce store disconnected | Sensitive API not executed; infrastructure error reported |
| T23 | Client retries same transaction with a new request | Business idempotency prevents duplicate order creation |
| T24 | Staging key signs production request | Fails authentication due to separate audience/credentials |
| T25 | Load test and large request body | Stays within memory limits; preserves body for controller; meets defined SLOs |

Beyond the table, run **fuzz/property-based tests** over queries, header fields, percent-encoding, and Unicode: if two queries share the same canonical bytes, the verifier and handler must agree on semantics; otherwise, reject that query form.

Security testing must look beyond HTTP status codes; verify **zero side effects**, ensure keys/secrets never appear in logs, and confirm metrics do not carry high-cardinality labels from externally supplied `keyId`s.

## 10. Design Mistakes to Avoid During Project Defense

1. **Using `SHA256(secret + request)` as a MAC.** Choose the standard HMAC-SHA-256 primitive and independent test vectors.
2. **Signing `Map.toString()` of query parameters or a JSON object.** Define exact raw bytes and canonical encoding; never rely on map or serializer ordering.
3. **Dropping query/body from the signature to "fix gateway errors".** This destroys business parameter integrity; fix the canonical contract and proxy handling instead.
4. **Signing the URL seen by the client and verifying a rewritten URL without a trust boundary.** Determine the valid request-target at the verifier or pass protected original metadata.
5. **Using `clientId` from a header as the principal before MAC verification.** Use `keyId` initially only to look up the credential; create the principal only after full authentication.
6. **Comparing only the first few bytes of a signature or comparing signatures with `String.equals`.** Strictly decode Base64, require all 32 bytes, and compare MACs byte-by-byte.
7. **Storing nonces in per-pod memory.** A request can be replayed against another pod. Use a shared store with atomic insertion.
8. **Setting nonce TTL to 300 seconds with a ±300-second clock window.** A request can be valid over a 600-second span from earliest to latest. Choose a TTL covering the full window plus margin.
9. **Confusing a valid MAC with access authorization.** Check scopes, tenant/resource ownership, and block policies after creating a trusted principal.
10. **Sharing secrets between production and staging.** Separate keys and audiences with independent lifecycles and revocation.
11. **Falling back to another version/algorithm when the MAC fails.** Enforce a single valid profile per credential policy, with versioned migrations and sunset dates.
12. **Logging secrets, raw Authorization/signatures, or customer data.** Apply redaction, internal audit reasons, and least-privilege log access.

## 11. Project Handover Checklist

- [ ] Self-contained signature scheme document with version and list of signed components.
- [ ] 10 canonical lines finalized, UTF-8 encoding, LF delimiters, no trailing newline.
- [ ] Independent client signer and verifier implemented for HMAC-SHA-256.
- [ ] Golden vector in Section 4 matches both MAC hex and Base64.
- [ ] Strict parser blocks duplicate headers, duplicate queries, ambiguous percent-encoding, and out-of-grammar paths.
- [ ] Body digest computed from actual received payload bytes; empty GET body and POST Content-Type conform to profile.
- [ ] ±300-second timestamp check and atomic shared nonce claims across instances; appropriate TTL.
- [ ] Credential metadata includes key ID, owner, profile, status, and rotation/revocation schedule.
- [ ] HMAC authentication and business authorization tested independently.
- [ ] Tests run across proxy/gateway, HTTP/1.1/HTTP/2, and key rotation scenarios.
- [ ] Zero side effects on authentication failure; secrets and MACs never leak via logs or responses.
- [ ] Runbook available for signature errors, replay, clock skew, and key compromise incidents.

### Suggested Evaluation Rubric

| Criterion | Suggested Weight | Evidence |
| --- | ---: | --- |
| Clear, unambiguous protocol | 30% | Byte-level spec, canonicalization, header/parser |
| Secure authentication and replay defense | 25% | MAC verification, timestamp, nonce store, revocation |
| Multi-environment integration | 20% | Vectors, gateway/proxy, key rotation, multi-client tests |
| Testing and error handling | 15% | Positive/negative matrix, no-side-effect, audit |
| Authorization and operations | 10% | Scopes, block policy, logs, incident runbook |

The lab is complete when another team can implement a new client **purely from the specification** and produce signatures matching the verifier; a request with altered business meaning must be rejected or yield a different MAC, replay must be prevented, and access permissions must still be enforced independently. That is the measure of a production-grade signature scheme—not merely calling `Mac.getInstance("HmacSHA256")`.

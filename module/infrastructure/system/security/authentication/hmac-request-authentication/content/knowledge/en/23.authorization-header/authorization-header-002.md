# Key identifier field in the Authorization header for HMAC HTTP request authentication

## Learning objectives

In the **Authorization header** chapter, the **Key identifier field** lesson focuses on the key identifier field, denoted `keyId`, sent alongside the HMAC signature so the server identifies **which client's provisioned secret key** to use when verifying the request. `keyId` is not the secret key, not the signature, and also not proof that the request is authorized to access a resource.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: designing HTTP request authentication with **HMAC using a shared secret** and a **canonical request** including method, URI, headers, or body per contract; practicing signature verification, anti-replay via timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing **authentication** from **authorization**.

After this lesson, you can:

- Correctly explain the roles of the HTTP `Authorization` field, authentication scheme, `keyId`, `clientId`, raw shared secret, and signature.
- Design `keyId` syntax in a **custom HTTP Authorization scheme**, distinguishing it from `Bearer`, `Basic`, and `Proxy-Authorization`.
- Look up credentials by the tuple `(audience, clientId, keyId)`, ensuring `keyId` is never used as a password or permission proof.
- Include **the exact parsed `keyId` value** in the HMAC canonical request, avoiding key confusion, aliasing, key substitution, and rotation downgrades.
- Handle errors: missing `keyId`, duplicate parameters, casing differences, invalid characters, duplicate headers, unsupported schemes, or gateway rewrites of `Authorization`.
- Write illustrative Java 17 code to construct and validate the header, strict-decode the HMAC, look up the registry, check timestamp/nonce, key status, and authorization.
- Design tests across proxies/gateways, rotation, multiple clients sharing a key ID, replay, and requests with a valid MAC but insufficient permissions.

## 1. Authorization header and the key identifier field

### 1.1. Authorization in HTTP carries credentials

HTTP provides the `Authorization` field for a user agent to send *credentials* to an origin server. A value may start with an **authentication scheme** such as `Basic` or `Bearer`. For a custom HMAC design, a service may define a **dedicated scheme** to transmit key identification information and the signature.

Illustrative example (**not a widely registered standard HMAC scheme**):

```http
POST /v1/reports?tenant=merchant-42 HTTP/1.1
Host: reports.example.test
Content-Type: application/json
Authorization: HMAC-SHA256 clientId="report-worker-prod", keyId="key-2026-11", timestamp="1700000000", nonce="BVLOV3evw9S3Zewpz5JgYQ", signature="<43-char-base64url>"
X-Content-SHA256: <body-sha256-base64url>

{"reportType":"monthly"}
```

Here:

- **`HMAC-SHA256`:** scheme name of the example API, determining how to read the credential; the scheme name itself does not prove the signature.
- **`clientId`:** identifier of the client provisioned to use one or more credentials.
- **`keyId`:** identifier of the client's **key version/record**, e.g. `key-2026-11`, helping the server locate the right raw shared secret.
- **`timestamp`:** Unix epoch seconds signed by the client for the server to check whether the request is fresh enough.
- **`nonce`:** signed random value, which must be claimed at most once within the anti-replay window.
- **`signature`:** unpadded Base64URL representation of the raw HMAC-SHA256 MAC (32 bytes → 43 characters).
- **`X-Content-SHA256`:** SHA-256 digest of the **exact HTTP body bytes**, which the server must recompute and verify.

`1700000000` and `<...>` strings are **test fixtures/placeholders**, not requests that can be sent to production. Actual timestamps must correspond to signing time; nonces and signatures must be generated from real data.

**Key point:** `Authorization` is the **credential carrier**. It does not mean the backend has granted access. Only after the HMAC is valid and anti-replay succeeds does the server have grounds to establish an authenticated principal, and then check **authorization by scope, tenant, resource, and action**.

### 1.2. A custom authentication scheme is a specific contract

HTTP provides generic syntax for `Authorization`, but **does not predefine** that a custom HMAC signature must use the exact name `HMAC-SHA256`, `keyId`, or parameter order in this example. Systems might choose:

```http
Authorization: HMAC-SHA256 clientId="C", keyId="K", timestamp="T", nonce="N", signature="S"
```

or an entirely different scheme and grammar. Senders and verifiers must **follow the same published contract**, including canonicalization, algorithm, encoding, signed fields, accepted syntax, and replay policy.

Do not confuse this example with **HTTP Message Signatures (RFC 9421)**, **AWS Signature Version 4**, or other service schemes. They have their own contracts, fields, and canonicalization; one cannot rename a header and treat the protocols as compatible.

### 1.3. `Authorization` differs from `Proxy-Authorization` and business authorization

| Concept | Function | What must not be inferred |
| --- | --- | --- |
| HTTP field `Authorization` | Carries credentials to the origin/server under a scheme. | Does not automatically grant access to every resource. |
| `Proxy-Authorization` | Credentials intended for an **HTTP proxy** when requested by the proxy. | Do not substitute for origin API `Authorization`. |
| `WWW-Authenticate` | Challenge used by the server when authentication is required, especially in 401 responses. | Does not contain the server's raw shared secret. |
| `keyId` | Points to a credential record to look up. | Not a secret, MAC, bearer token, or scope. |
| **Authorization (access control)** | Decides whether an authenticated principal is permitted to act. | Must not rely solely on a client-claimed `keyId` header. |

A `401 Unauthorized` response per HTTP semantics relates to an authentication challenge; custom APIs should publish appropriate error/challenge handling, for example in a deployment:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC-SHA256 realm="reports-api-prod"
```

This is only a **challenge for the illustrative scheme**, not a claim that generic HTTP clients inherently know how to sign this HMAC. `403 Forbidden` is generally appropriate when credentials are authenticated but the principal lacks permission under policy.

## 2. `keyId` is a public identifier, not a shared secret

### 2.1. Which key does the `keyId` string help find?

Suppose a system provisions client `report-worker-prod` with two credentials during a rotation phase:

| Audience | Client ID | Key ID | Status | Server-side secret |
| --- | --- | --- | --- | --- |
| `reports-api-prod` | `report-worker-prod` | `key-2026-10` | RETIRING | Raw secret A, stored securely. |
| `reports-api-prod` | `report-worker-prod` | `key-2026-11` | ACTIVE | Raw secret B **independent**. |
| `reports-api-prod` | `other-worker-prod` | `key-2026-11` | ACTIVE | Raw secret C **different**. |
| `reports-api-staging` | `report-worker-prod` | `key-2026-11` | ACTIVE | Raw secret D in another environment. |

Key ID `key-2026-11` may appear across **multiple clients/audiences** if the system allows it. It only has meaning within the corresponding **credential namespace**. Therefore, the server should look up at least:

```text
credential = registry.lookup(
    expectedAudience,
    claimedClientId,
    claimedKeyId
)
```

`expectedAudience` is the **server-known** service identity/realm and must not be taken unverified from a client-claimed field.

If the registry has no matching record or the key is revoked/expired, the server **must not** try arbitrary keys of other clients or treat `keyId` as proof of authentication.

### 2.2. Signer and verifier data flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client SDK
    participant E as Gateway / Edge
    participant V as HMAC Verifier
    participant R as Credential Registry
    participant N as Shared Nonce Store
    participant A as Authorization Policy
    C->>C: Select credential (clientId, keyId, raw secret)
    C->>C: Build canonical request including keyId
    C->>C: HMAC-SHA256 and Base64URL signature
    C->>E: Authorization: HMAC-SHA256 ... keyId=K ...
    E->>V: Request at trusted boundary
    V->>V: Parse scheme/params, reject duplicates and bad syntax
    V->>R: Lookup (audience, clientId, keyId)
    R-->>V: Key record + secret + status/scopes
    V->>V: Independently hash body, build canonical, verify HMAC
    V->>V: Check timestamp against server clock
    V->>N: Atomically claim nonce
    N-->>V: CLAIMED or REPLAYED
    V->>A: Authenticated principal + effective resource/action
    A-->>V: Allow or deny by tenant/scope
```

The `clientId` and `keyId` fields are **untrusted when initially parsed**. They are solely *routing hints for credential lookup*. Only when the record is valid, the HMAC matches, and replay policy succeeds does the server create an authenticated principal from the registry.

### 2.3. Do not use `keyId` as the HMAC key

Wrong:

```java
// Wrong: using UTF-8 bytes of a public ID as the HMAC secret.
byte[] wrongSecret = keyId.getBytes(StandardCharsets.UTF_8);
mac.init(new SecretKeySpec(wrongSecret, "HmacSHA256"));
```

Right:

```java
// Right: look up credential then obtain the record's RAW SECRET BYTES.
CredentialRecord credential = registry.lookup(audience, clientId, keyId);
byte[] rawSecretBytes = credential.loadSecretBytesFromProtectedStore();
mac.init(new SecretKeySpec(rawSecretBytes, "HmacSHA256"));
```

The second snippet is **pseudocode**, not a built-in JDK API: `CredentialRecord` and `registry` are application-implemented.

If the secret is provisioned as **Base64URL in a secret manager**, it must be **decoded to raw secret bytes** before passing to `SecretKeySpec`. Taking UTF-8 bytes of the Base64URL string instead of decoding produces a **different key**.

### 2.4. `keyId`, `nonce`, and `Idempotency-Key` do not replace one another

| Field | Lifecycle | Question answered |
| --- | --- | --- |
| **`keyId`** | May remain stable across many requests until rotation/revocation. | Which shared secret record should verify this attempt? |
| **`nonce`** | Fresh on **each signed attempt**. | Has this signed attempt already been used in the replay window? |
| **`Idempotency-Key`** | Stable for **one logical business operation**, even across retries. | Are different attempts part of the same operation to avoid duplicate side effects? |
| **`signature`** | Recomputed per signed attempt from canonical bytes and secret. | Does the MAC match the request and credential? |

Do not use `keyId` as a replay key or Idempotency-Key: thousands of requests can share **the same keyId** yet each needs a distinct nonce and may belong to many different operations.

## 3. Designing `keyId` syntax in Authorization

### 3.1. Example contract using required auth-params

The `authorization-keyid-v1` contract specifies:

```http
Authorization: HMAC-SHA256 clientId="report-worker-prod", keyId="key-2026-11", timestamp="1700000000", nonce="BVLOV3evw9S3Zewpz5JgYQ", signature="<valid43characters>"
```

For simplicity, this version **allows only ASCII values from an allowlist**; it does not support Unicode characters, commas inside quoted-strings, slashes, or escape characters `\"` or `\\` inside auth-params. This is an **intentional subset** of general auth-param grammar. A generic parser might support more complex quoted-strings, but this API's verifier must **reject** out-of-contract values rather than processing them under differing interpretations.

| Parameter | Value grammar | Constraint |
| --- | --- | --- |
| `clientId` | `[A-Za-z0-9_-]{1,64}` | Identifier of the credentialed client. |
| **`keyId`** | **`[A-Za-z0-9_-]{1,64}`** | Case-sensitive value, signed and used for registry lookup. |
| `timestamp` | `[1-9][0-9]{0,11}` | Unsigned Unix epoch seconds decimal without leading zero; length is demo policy. |
| `nonce` | `[A-Za-z0-9_-]{22}` | Unpadded Base64URL, decodes to exactly 16 bytes. |
| `signature` | `[A-Za-z0-9_-]{43}` | Unpadded Base64URL, decodes to exactly 32-byte MAC. |

Auth-param **names** are matched **case-insensitively** per HTTP authentication syntax; however, **values** `keyId`, `clientId`, `nonce`, and `signature` are **case-sensitive**. For example, `key-2026-11` and `KEY-2026-11` are **two different identifiers** if the registry defines them that way. Do not automatically lowercase values before lookup or signing.

Authentication scheme names are also matched case-insensitively. For example, `hmac-sha256` and `HMAC-SHA256` can refer to the same illustrative scheme; **client signers** should emit consistent canonical spelling, while **verifiers** parse the scheme per the chosen HTTP rules.

### 3.2. Auth-param order vs. canonical order

```http
Authorization: HMAC-SHA256 keyId="key-2026-11", clientId="report-worker-prod", nonce="BVLOV3evw9S3Zewpz5JgYQ", signature="<valid43characters>", timestamp="1700000000"
```

Parameter order on the wire **is not** the signing order. If the scheme grammar supports order-independent auth-params, the server must:

1. Parse into **explicitly named fields**, not fetch via `split(",")[2]`.
2. Reject duplicate names, including `keyId` and `KEYID` appearing together.
3. Reject unknown parameters if the contract is not extensible.
4. Validate each parameter's **value** against the published allowlist.
5. Build the canonical request in the **contract's fixed order**, not the header appearance order.

Clients may emit a standard order for easy debugging; the backend should not rely on parameter positions as though `keyId` is always second. In the Java example below, the parser accepts parameter reordering and casing, without altering values.

### 3.3. Duplicate headers and comma-joining

`Authorization` must not be treated as a list field whose values can be freely joined with commas. If a request contains **two Authorization field lines**, the server should reject at the HTTP adapter layer before handing off to the verifier.

```http
Authorization: HMAC-SHA256 clientId="C", keyId="K1", ...
Authorization: HMAC-SHA256 clientId="C", keyId="K2", ...
```

Do not pick the **first header**, **last header**, join two strings into one text, or let gateway and backend choose differently. This is crucial because two layers might interpret `keyId` differently, creating **credential confusion**.

Similarly, reject:

```text
keyId="key-A", keyId="key-B"          # duplicate same name
keyId="key-A", KEYID="key-B"          # duplicate by case-insensitive name
keyId=""                              # empty outside grammar
keyId="../secrets/prod"               # outside allowlist
keyId="key-A%2Fkey-B"                 # do not auto percent-decode
keyId=" key-A "                       # spaces inside value
keyId="key-A", unknownParam="x"       # out-of-contract parameter
```

With restricted value characters, the parser may split the auth-params list on commas **after** guaranteeing commas are disallowed inside quoted values. If a future API supports complex quoted values, write a proper grammar parser rather than blindly applying `split(",")`.

### 3.4. Data received at the edge must be bounded

Do not allow senders to send multi-megabyte `Authorization` headers or thousands of auth-params to exhaust verifier CPU/memory. The edge layer must:

- Cap total HTTP header bytes and `Authorization` specifically.
- Block CR/LF injection and control characters; handle OWS (space/tab where allowed) consistently.
- Reject duplicate fields and duplicate auth-params **before credential lookup**.
- Never automatically URL-decode, Unicode-normalize, trim **inside values**, or case-fold `keyId`.
- Ensure only one scheme is permitted on the endpoint; never fall back from `HMAC-SHA256` to `Basic`/`Bearer` because a signature failed to match.

Syntax checks do not replace signature verification. A grammatically valid `keyId` only shows that the string has a valid shape.

## 4. Binding `keyId` with HMAC: preventing key and algorithm confusion

### 4.1. Key ID is selected before MAC passes — why is this still safe?

To compute the expected HMAC, the server must **know which secret to use**. Thus it typically takes `clientId`/`keyId` from the **unauthenticated** header to look up the credential. This is a form of authentication **bootstrap**:

```text
1. Parse keyId as UNTRUSTED data.
2. Look up a credential record in the registry under an explicit scope.
3. Verify record: audience, client, status, algorithm/contract.
4. Use the record's raw secret to compute expected MAC over canonical request.
5. Compare with the MAC sent by the client.
6. Only then trust the client identity bound to the record.
```

Crucially, **keyId must be inside the signed canonical request**. If an attacker swaps `keyId` after the client signs, either the expected MAC changes, or the lookup resolves to another secret and the MAC fails to match.

### 4.2. Sample canonical request `authorization-keyid-v1`

Illustrative endpoint:

```http
POST /v1/reports?tenant=merchant-42 HTTP/1.1
Content-Type: application/json
Authorization: HMAC-SHA256 clientId="report-worker-prod", keyId="key-2026-11", timestamp="1700000000", nonce="BVLOV3evw9S3Zewpz5JgYQ", signature="<signature>"
X-Content-SHA256: <body-sha256-base64url>

{"reportType":"monthly"}
```

The contract uses **11 UTF-8 lines**, joined by LF (`\n`), **with no trailing LF**:

```text
HMAC-SHA256
authorization-keyid-v1
reports-api-prod
report-worker-prod
key-2026-11
POST
/v1/reports?tenant=merchant-42
application/json
<body-sha256-base64url>
1700000000
BVLOV3evw9S3Zewpz5JgYQ
```

| Line | Field | Rule |
| --- | --- | --- |
| 1 | `HMAC-SHA256` | Fixed algorithm label per contract/registry. |
| 2 | `authorization-keyid-v1` | Canonicalization and encoding version. |
| 3 | `reports-api-prod` | Verifier-known audience, required to match credential. |
| 4 | `clientId` | Parsed **value** from Authorization, untrusted prior to verification. |
| **5** | **`keyId`** | Parsed **value** from Authorization, bound by MAC. |
| 6 | Method | Exact `POST` per endpoint. |
| 7 | Raw request-target | Exact `/v1/reports?tenant=[A-Za-z0-9_-]{1,64}`. |
| 8 | Content-Type | Exact `application/json`; contract does not accept charset suffix. |
| 9 | Body hash | Unpadded Base64URL of SHA-256 over **exact body bytes**. |
| 10 | Timestamp | Canonical decimal Unix epoch seconds. |
| 11 | Nonce | Unpadded Base64URL of 16 CSPRNG bytes. |

Formula:

```text
bodyHashBytes = SHA256(exactHttpBodyBytes)
bodyHashText = Base64URL_NoPadding(bodyHashBytes)

canonicalText = join("\n", 11 signed fields)
canonicalBytes = UTF8(canonicalText)

rawMac = HMAC_SHA256(registeredRawSecretBytes, canonicalBytes)
signatureText = Base64URL_NoPadding(rawMac)  # 32 bytes -> 43 chars
```

**Do not put the raw `Authorization` string into the canonical request**, because it contains `signature` itself, leading to a circular relation. Instead, parse it into **named fields**, and sign `clientId`/`keyId`/timestamp/nonce, algorithm, and version alongside the request data. `signature` is the **output**, not an input to compute itself.

### 4.3. Why sign `keyId` even if different keys usually have different secrets?

If a client changes `keyId=key-A` to `keyId=key-B`, most systems with independent secrets will fail MAC verification with key-B. Yet **one should not rely solely** on the assumption that every different record has a different key:

- Legacy aliases may point to the same secret.
- A provisioning bug might reuse a raw secret across two key IDs.
- Migration/rotation systems might have distinct key names sharing key material due to misconfiguration.
- A service might have an inconsistent credential registry between gateway/backend.
- If `keyId` is unsigned, audit/mapping of which key was used may not be cryptographically bound to the request.

**Putting `keyId` in canonical** guarantees that changing the key ID after signing alters the MAC input, even when **two records accidentally share the same secret**. Still, that **does not fix secret reuse**: independent secrets must be provisioned, the registry protected, and permissions scoped.

### 4.4. Do not allow client-chosen algorithms

If an API adds `algorithm="..."` in Authorization, it is a **protocol assertion**, not permission for any arbitrary algorithm. The verifier must validate the algorithm against **the contract and credential allowlist**, never doing:

```text
if signedAlgorithm fails:
  try HMAC-SHA1
  try HMAC-SHA256
  try SHA256-without-key
  try every available key...
```

Do not downgrade to unkeyed hashes, compare truncated signatures, or ignore key status just to “let the request pass”. This lesson **pins HMAC-SHA256** in both the scheme and the first canonical line. To change algorithm or canonicalization, publish a **new version**, migration rules, and corresponding test vectors.

## 5. Key rotation: keep identity stable, rotate only the key record

### 5.1. Lifecycle of a `keyId`

```text
PROVISIONED --> ACTIVE --> RETIRING --> REVOKED
                     \               /
                      \--> REVOKED --/
```

This is an illustrative lifecycle. Each record should carry metadata:

```text
audience
clientId
keyId
algorithm + contractVersion
secretReference (never print raw secret in logs)
status (ACTIVE, RETIRING, REVOKED)
notBefore / notAfter or rotation deadlines
scopes / permitted tenants / resource policies
createdAt / rotatedAt / revokedAt
```

A new key should be generated with an **independent raw secret of suitable entropy**; renaming an ID or Base64-re-encoding an old secret **does not create a new key**.

### 5.2. Two keys can be simultaneously valid during a bounded overlap

Example:

```text
2026-11:
    key-2026-10 -> RETIRING, accepted only until deadline
    key-2026-11 -> ACTIVE

After deadline:
    key-2026-10 -> REVOKED
    key-2026-11 -> ACTIVE
```

The client must select `keyId` matching the **right secret**; the server must look up the record and its status. When the client switches to the new key, `Authorization` sends the new key ID and a new signature. The canonical contract and MAC decoding can **stay unchanged** if algorithm/version do not change.

**Revoked keys:** Even if an attacker knows an old secret and computes a valid HMAC with the old key and current timestamp, the verifier must **reject** because the registry marks it `REVOKED`. Mathematical validity does not mean the credential is still authorized to authenticate.

### 5.3. Retries during rotation

```text
Logical operation: K (if the API supports Idempotency-Key)

Attempt 1:
  clientId=C, keyId=key-old, timestamp=T1, nonce=N1, MAC1

Attempt 2 after timeout:
  clientId=C, keyId=key-new, timestamp=T2, nonce=N2, MAC2
```

For retries with side effects:

- Keep **method, effective URI, body bytes, semantic headers, and operation key** stable for the **same logical operation**.
- Generate a fresh timestamp/nonce and **re-sign** using the new key ID's secret.
- The registry must identify both keys (pre- and post-rotation) as belonging to the **same authenticated principal/audience** if they represent the same client.
- The idempotency store should be scoped by **principal/audience/operation key**, not solely by key ID, to avoid creating duplicate side effects during rotation.
- The nonce replay scope can use **(audience, authenticatedPrincipal, nonce)** rather than partitioning by key ID, so that switching keys does not make a reused nonce acceptable.
- If the operation is a creation `POST`, **do not auto-retry** on uncertain outcomes unless the API supports idempotency/reconciliation.

Do not try every ACTIVE/REVOKED secret until one signature matches. `keyId` is provisioned and signed specifically to **pinpoint exactly which record** to verify against; multi-key fallback complicates the threat model and enables key/credential guessing.

### 5.4. Public metadata and operational security

`keyId` is generally **not secret**, yet it remains **valuable metadata** for credential enumeration. Therefore:

- Never log the **full Authorization header**, raw secrets, expected MACs, or sensitive payloads.
- Syntactically validated client/key IDs may be logged under a **masking/hashing policy**, alongside correlation ID and internal reason, rather than exposing metadata to every log consumer.
- For non-existent key ID, revoked key, or MAC mismatch errors, return a **uniform public authentication message** per contract; internal logs distinguish the cause.
- Enforce rate limits, quotas, input size limits, and alerts on failed credential lookups to curb enumeration and DoS.
- Never use `keyId` as a guessable access token: the ID is merely a record name with no standalone authentication capability.

## 6. Java 17: reading keyId in Authorization and verifying the signature

The `AuthorizationKeyIdDemo.java` example uses **JDK 17+** with no frameworks. It demonstrates `keyId` as an *untrusted lookup hint* prior to verification and a **required field inside the canonical request** after parsing. Test cases include: ACTIVE key, rotated new key, REVOKED key, altered `keyId` after signing, duplicate auth-params, duplicate headers, scheme/param name casing changes, replay, and missing tenant permission.

The program has three boundaries:

- **Client signer:** selects credential `clientId + keyId + rawSecret`, builds canonical, creates the `Authorization` header containing the signature.
- **Verifier:** strictly parses the header, looks up the exact registry record, checks body hash, timestamp, and MAC; only then claims the nonce.
- **Policy:** checks the actual tenant from the authenticated principal; a valid MAC does not itself grant resource access.

**Note:** The demo's registry and nonce store are **single-JVM** for teaching purposes only; they are not multi-node and do not fully cover HTTP framing, duplicate headers beyond `Authorization`, key expiration deadlines, or `POST` idempotency.

### 6.1. Complete Java source code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class AuthorizationKeyIdDemo {
    private static final String AUDIENCE = "reports-api-prod";
    private static final String CLIENT = "report-worker-prod";
    private static final long PAST_SECONDS = 300;
    private static final long FUTURE_SECONDS = 60;

    private static final Pattern TARGET = Pattern.compile(
            "/v1/reports\\?tenant=[A-Za-z0-9_-]{1,64}");
    private static final Pattern ID = Pattern.compile(
            "[A-Za-z0-9_-]{1,64}");
    private static final Pattern TIMESTAMP = Pattern.compile(
            "[1-9][0-9]{0,11}");
    private static final Pattern SCHEME = Pattern.compile(
            "(?i)^HMAC-SHA256[ \\t]+(.+)$");
    private static final Pattern PARAM = Pattern.compile(
            "^[ \\t]*([A-Za-z][A-Za-z0-9_-]*)[ \\t]*=[ \\t]*"
            + "\"([A-Za-z0-9_-]+)\"[ \\t]*$");

    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DECODER =
            Base64.getUrlDecoder();

    private AuthorizationKeyIdDemo() {}

    record RequestData(
            String method, String rawTarget,
            String contentType, byte[] body) {
        RequestData {
            body = Objects.requireNonNull(body).clone();
        }

        @Override public byte[] body() {
            return body.clone();
        }
    }

    record AuthFields(
            String clientId, String keyId, String timestamp,
            String nonce, String signature) {}

    record WireHeaders(String authorization, String bodyHash) {}

    record CredentialId(
            String audience, String clientId, String keyId) {}

    record Credential(
            String audience, String clientId, String keyId,
            String status, byte[] rawSecret) {
        Credential {
            rawSecret = Objects.requireNonNull(rawSecret).clone();
        }

        @Override public byte[] rawSecret() {
            return rawSecret.clone();
        }
    }

    static final class Registry {
        private final Map<CredentialId, Credential> entries =
                new HashMap<>();

        void put(Credential credential) {
            entries.put(new CredentialId(
                    credential.audience(),
                    credential.clientId(),
                    credential.keyId()), credential);
        }

        Credential lookup(String audience, String client, String key) {
            return entries.get(new CredentialId(audience, client, key));
        }
    }

    static final class DemoNonceStore {
        private final Set<String> claimed =
                ConcurrentHashMap.newKeySet();

        boolean claim(String audience, String principal, String nonce) {
            return claimed.add(audience + "|" + principal + "|" + nonce);
        }
        // No TTL, durability, or cross-node consistency.
    }

    enum Verdict {
        ACCEPTED, INVALID_REQUEST, INVALID_CREDENTIAL,
        OUTSIDE_WINDOW, BAD_MAC, REPLAYED, FORBIDDEN
    }

    static boolean matches(Pattern pattern, String value) {
        return value != null && pattern.matcher(value).matches();
    }

    static byte[] strictBase64Url(String text, int textSize, int byteSize) {
        if (text == null || text.length() != textSize ||
                !text.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Base64URL syntax");
        }
        byte[] raw = DECODER.decode(text);
        if (raw.length != byteSize ||
                !ENCODER.encodeToString(raw).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return raw;
    }

    static AuthFields parseAuthorization(List<String> headers) {
        // HTTP adapter must not auto-merge two Authorization field lines.
        if (headers == null || headers.size() != 1
                || headers.get(0) == null) {
            throw new IllegalArgumentException(
                    "Exactly one Authorization header required");
        }
        String input = headers.get(0);
        if (input.length() > 512) {
            throw new IllegalArgumentException("Header too large");
        }
        for (int i = 0; i < input.length(); i++) {
            char c = input.charAt(i);
            if (c > 126 || (c < 32 && c != '\t')) {
                throw new IllegalArgumentException("Header control char");
            }
        }

        Matcher scheme = SCHEME.matcher(input);
        if (!scheme.matches()) {
            throw new IllegalArgumentException("Wrong auth scheme");
        }

        // Contract ONLY permits [A-Za-z0-9_-]+ inside quoted values,
        // so commas can only be delimiters between auth-params.
        String[] pieces = scheme.group(1).split(",", -1);
        if (pieces.length != 5) {
            throw new IllegalArgumentException("Five params required");
        }

        Map<String, String> params = new HashMap<>();
        Set<String> allowed = Set.of(
                "clientid", "keyid", "timestamp", "nonce", "signature");
        for (String piece : pieces) {
            Matcher param = PARAM.matcher(piece);
            if (!param.matches()) {
                throw new IllegalArgumentException("Bad auth-param");
            }
            String name = param.group(1).toLowerCase(Locale.ROOT);
            if (!allowed.contains(name)) {
                throw new IllegalArgumentException("Unknown param");
            }
            if (params.putIfAbsent(name, param.group(2)) != null) {
                throw new IllegalArgumentException("Duplicate param");
            }
        }

        AuthFields auth = new AuthFields(
                params.get("clientid"), params.get("keyid"),
                params.get("timestamp"), params.get("nonce"),
                params.get("signature"));
        if (!matches(ID, auth.clientId()) ||
                !matches(ID, auth.keyId()) ||
                !matches(TIMESTAMP, auth.timestamp())) {
            throw new IllegalArgumentException("Bad ID/timestamp");
        }
        strictBase64Url(auth.nonce(), 22, 16);
        strictBase64Url(auth.signature(), 43, 32);
        return auth;
    }

    static void validateRequest(RequestData request) {
        if (request == null ||
                !"POST".equals(request.method()) ||
                !"application/json".equals(request.contentType()) ||
                !matches(TARGET, request.rawTarget())) {
            throw new IllegalArgumentException("Method/URI/Content-Type");
        }
        if (request.body().length == 0 ||
                request.body().length > 1_048_576) {
            throw new IllegalArgumentException("Body size");
        }
    }

    static byte[] sha256(byte[] bytes)
            throws GeneralSecurityException {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    }

    static String canonical(
            RequestData request, AuthFields auth, String bodyHash) {
        validateRequest(request);
        if (!matches(ID, auth.clientId()) ||
                !matches(ID, auth.keyId()) ||
                !matches(TIMESTAMP, auth.timestamp())) {
            throw new IllegalArgumentException("Canonical auth field");
        }
        strictBase64Url(auth.nonce(), 22, 16);
        strictBase64Url(bodyHash, 43, 32);

        return String.join("\n",
                "HMAC-SHA256",
                "authorization-keyid-v1",
                AUDIENCE,
                auth.clientId(),
                auth.keyId(), // Important: keyId is included in the MAC.
                request.method(),
                request.rawTarget(),
                request.contentType(),
                bodyHash,
                auth.timestamp(),
                auth.nonce());
        // 11 UTF-8 lines, LF, no trailing LF.
    }

    static byte[] hmac(byte[] secret, String canonicalText)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(
                canonicalText.getBytes(StandardCharsets.UTF_8));
    }

    static String formatAuthorization(AuthFields auth) {
        return "HMAC-SHA256 "
                + "clientId=\"" + auth.clientId() + "\", "
                + "keyId=\"" + auth.keyId() + "\", "
                + "timestamp=\"" + auth.timestamp() + "\", "
                + "nonce=\"" + auth.nonce() + "\", "
                + "signature=\"" + auth.signature() + "\"";
    }

    static String freshNonce(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return ENCODER.encodeToString(bytes);
    }

    static WireHeaders sign(
            RequestData request, Credential credential,
            Clock clock, SecureRandom random)
            throws GeneralSecurityException {
        String time = Long.toString(
                Instant.now(clock).getEpochSecond());
        String nonce = freshNonce(random);
        String bodyHash = ENCODER.encodeToString(sha256(request.body()));

        AuthFields unsigned = new AuthFields(
                credential.clientId(), credential.keyId(),
                time, nonce, "");
        String macText = ENCODER.encodeToString(
                hmac(credential.rawSecret(),
                     canonical(request, unsigned, bodyHash)));
        AuthFields signed = new AuthFields(
                unsigned.clientId(), unsigned.keyId(),
                time, nonce, macText);
        return new WireHeaders(formatAuthorization(signed), bodyHash);
    }

    static Verdict verify(
            RequestData request, List<String> authorizationHeaders,
            String bodyHashHeader, Registry registry,
            Clock clock, DemoNonceStore nonceStore)
            throws GeneralSecurityException {
        try {
            validateRequest(request);
            AuthFields auth = parseAuthorization(authorizationHeaders);

            // Not yet authenticated: clientId/keyId only locate the key.
            Credential credential =
                    registry.lookup(AUDIENCE, auth.clientId(), auth.keyId());
            if (credential == null ||
                    !"ACTIVE".equals(credential.status())) {
                return Verdict.INVALID_CREDENTIAL;
            }

            long now = Instant.now(clock).getEpochSecond();
            long t = Long.parseLong(auth.timestamp());
            if (t < Math.subtractExact(now, PAST_SECONDS) ||
                    t > Math.addExact(now, FUTURE_SECONDS)) {
                return Verdict.OUTSIDE_WINDOW;
            }

            byte[] actualBodyHash = sha256(request.body());
            byte[] declaredBodyHash =
                    strictBase64Url(bodyHashHeader, 43, 32);
            if (!MessageDigest.isEqual(actualBodyHash, declaredBodyHash)) {
                return Verdict.BAD_MAC;
            }

            // Do not take canonical text from client; build from request.
            String bodyHash = ENCODER.encodeToString(actualBodyHash);
            byte[] expectedMac = hmac(
                    credential.rawSecret(),
                    canonical(request, auth, bodyHash));
            byte[] suppliedMac =
                    strictBase64Url(auth.signature(), 43, 32);
            if (!MessageDigest.isEqual(expectedMac, suppliedMac)) {
                return Verdict.BAD_MAC;
            }

            // Nonce is claimed only after MAC has been verified.
            if (!nonceStore.claim(
                    AUDIENCE, credential.clientId(), auth.nonce())) {
                return Verdict.REPLAYED;
            }

            // Authorization uses principal from registry, not keyId.
            if (!"/v1/reports?tenant=merchant-42"
                    .equals(request.rawTarget())) {
                return Verdict.FORBIDDEN;
            }
            return Verdict.ACCEPTED;
        } catch (IllegalArgumentException | ArithmeticException ex) {
            return Verdict.INVALID_REQUEST;
        }
    }

    static RequestData withTarget(RequestData r, String target) {
        return new RequestData(
                r.method(), target, r.contentType(), r.body());
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        Clock clock = Clock.fixed(
                Instant.ofEpochSecond(1_700_000_000L), ZoneOffset.UTC);
        SecureRandom random = new SecureRandom();

        byte[] a = new byte[32];
        byte[] b = new byte[32];
        byte[] revokedBytes = new byte[32];
        random.nextBytes(a);
        random.nextBytes(b);
        random.nextBytes(revokedBytes);

        Credential oldKey = new Credential(
                AUDIENCE, CLIENT, "key-2026-11", "ACTIVE", a);
        Credential rotatedKey = new Credential(
                AUDIENCE, CLIENT, "key-2026-12", "ACTIVE", b);
        Credential revokedKey = new Credential(
                AUDIENCE, CLIENT, "key-2026-09", "REVOKED",
                revokedBytes);
        Registry registry = new Registry();
        registry.put(oldKey);
        registry.put(rotatedKey);
        registry.put(revokedKey);
        DemoNonceStore store = new DemoNonceStore();

        RequestData request = new RequestData(
                "POST", "/v1/reports?tenant=merchant-42",
                "application/json",
                "{\"reportType\":\"monthly\"}"
                        .getBytes(StandardCharsets.UTF_8));

        WireHeaders first = sign(request, oldKey, clock, random);
        System.out.println("Valid keyId + HMAC: "
                + verify(request, List.of(first.authorization()),
                        first.bodyHash(), registry, clock, store));
        System.out.println("Replay original: "
                + verify(request, List.of(first.authorization()),
                        first.bodyHash(), registry, clock, store));

        String changedKey = first.authorization()
                .replace("keyId=\"key-2026-11\"",
                         "keyId=\"key-2026-12\"");
        System.out.println("Changed keyId, old MAC: "
                + verify(request, List.of(changedKey),
                        first.bodyHash(), registry, clock, store));

        WireHeaders newKeyAttempt = sign(
                request, rotatedKey, clock, random);
        System.out.println("Rotated key: "
                + verify(request, List.of(newKeyAttempt.authorization()),
                        newKeyAttempt.bodyHash(), registry, clock, store));

        WireHeaders revokedAttempt = sign(
                request, revokedKey, clock, random);
        System.out.println("Revoked key: "
                + verify(request, List.of(revokedAttempt.authorization()),
                        revokedAttempt.bodyHash(), registry, clock, store));

        WireHeaders repeated = sign(request, oldKey, clock, random);
        System.out.println("Repeated keyId param: "
                + verify(request,
                        List.of(repeated.authorization()
                                + ", KEYID=\"key-2026-11\""),
                        repeated.bodyHash(), registry, clock, store));

        WireHeaders duplicate = sign(request, oldKey, clock, random);
        System.out.println("Two Authorization fields: "
                + verify(request, List.of(
                        duplicate.authorization(),
                        duplicate.authorization()),
                        duplicate.bodyHash(), registry, clock, store));

        WireHeaders caseTest = sign(request, oldKey, clock, random);
        String differentCase = caseTest.authorization()
                .replace("HMAC-SHA256 ", "hmac-sha256 ")
                .replace("keyId=", "KEYID=");
        System.out.println("Scheme/param name case: "
                + verify(request, List.of(differentCase),
                        caseTest.bodyHash(), registry, clock, store));

        RequestData anotherTenant = withTarget(
                request, "/v1/reports?tenant=merchant-99");
        WireHeaders forbidden = sign(
                anotherTenant, oldKey, clock, random);
        System.out.println("Valid MAC, wrong tenant: "
                + verify(anotherTenant, List.of(forbidden.authorization()),
                        forbidden.bodyHash(), registry, clock, store));

        Arrays.fill(a, (byte) 0);
        Arrays.fill(b, (byte) 0);
        Arrays.fill(revokedBytes, (byte) 0);
    }
}
```

Expected output:

```text
Valid keyId + HMAC: ACCEPTED
Replay original: REPLAYED
Changed keyId, old MAC: BAD_MAC
Rotated key: ACCEPTED
Revoked key: INVALID_CREDENTIAL
Repeated keyId param: INVALID_REQUEST
Two Authorization fields: INVALID_REQUEST
Scheme/param name case: ACCEPTED
Valid MAC, wrong tenant: FORBIDDEN
```

**Why does the example omit `RETIRING`?** For simplicity, `verify` accepts only `ACTIVE`. In production, `RETIRING` may be accepted **within a bounded overlap period**, checking `notBefore/notAfter` and policy, rather than treating every RETIRING key as ACTIVE indefinitely.

### 6.2. Schema-pinned parser, never relying on substring positions

Anti-pattern:

```java
// Do not use: position-dependent, breaks easily on duplicates/escaping.
String keyId = authorization.substring(
        authorization.indexOf("keyId=") + 6,
        authorization.indexOf(", timestamp="));
```

A string like `keyId="K1", KEYID="K2"`, or a different `nonce`/`timestamp` order, can make substring logic grab the wrong slice. The parser above:

- Requires **exactly one Authorization field line** and a 512-character limit.
- Checks ASCII, blocking CR/LF and dangerous control characters.
- Parses **scheme** then each **parameter name**, normalizing **names** with `Locale.ROOT` without normalizing **`keyId` values**.
- Rejects unknown, duplicate (including `keyId` vs `KEYID`), empty, improperly quoted params, and noncanonical Base64URL.
- Rebuilds canonical in the **contract** order, not the params' appearance order.

Using `split(",")` in the demo is valid only because the contract **disallows commas inside quoted values**. If the grammar expands to allow commas/escapes/Unicode, replace it with a properly tested full HTTP authentication parser rather than keeping this splitting shortcut.

### 6.3. Boundaries of the Java example

`DemoNonceStore` records nonces only in a single-process `ConcurrentHashMap.newKeySet()`, **with no TTL or durability**, so it cannot be used across multiple pods/regions. A production model needs atomic claim + expiration in a shared store with appropriate consistency guarantees, e.g. Redis `SET ... NX EX` with awareness of failover/replication or a transactional database/linearizable service.

`Registry` is only an in-memory `HashMap`, lacking a secret manager, credential TTL, cross-node key change control, quotas, auditing, or dynamic authorization policies. `RequestData` already separates fields and **is not a real HTTP parser**: real HTTP ingestion must also block duplicate `Content-Type`, `X-Content-SHA256`, out-of-contract `Content-Encoding`, ambiguous chunk framing, and route normalization.

The POST example also **lacks an Idempotency-Key**, so it **must not automatically retry** after an uncertain timeout if side effects could occur. A production API creating report jobs needs a **signed** Idempotency-Key storing results/operations atomically to prevent creating two jobs when the client signs a new attempt.

### 6.4. Why is `keyId` still untrusted data before HMAC?

The code reads `keyId` from the header **before** computing the HMAC, yet grants no authority from it. The server:

1. Uses the ID to **locate** the credential under `AUDIENCE` and client.
2. Rejects disallowed key states.
3. Independently computes the expected MAC using the record's raw secret.
4. Only when the MAC is valid uses the record's client principal for the nonce store and authorization.

If the `keyId` value is altered, the validator/registry or canonical HMAC will detect it. If the key exists but the principal lacks permission for the target tenant, **authorization** must still deny it at the end.

### 6.5. Testing the same keyId across two clients

In a real system, add credentials:

```text
(reports-api-prod, report-worker-prod, key-2026-11) -> secret A
(reports-api-prod, other-worker-prod,  key-2026-11) -> secret B
```

Both records share the **same keyId** but have **different clientIds**. A request signed with secret A whose `clientId` is changed to `other-worker-prod` must be rejected because canonical includes the new `clientId` and the registry fetches secret B. Conversely, a request genuinely signed by the second client using secret B may pass **authentication**, and then must still have its own authorization policy applied. Never look up by `keyId` alone while ignoring client/audience.

## 7. Key identifier field across proxies, gateways, and HTTP layers

### 7.1. The header may be stripped or replaced even if the client's HMAC is valid

Some gateways have built-in authentication that understands only `Bearer`, automatically strips `Authorization`, replaces it with its own credential, or moves authentication info into an internal header. If a client signs a request for the `HMAC-SHA256` scheme yet the backend receives:

```http
Authorization: Bearer <gateway-token>
```

then the backend **cannot** verify the original HMAC MAC by parsing this text as `keyId`. Decide the architecture **before implementation**:

- **Gateway is the HMAC verifier:** the gateway receives `Authorization: HMAC-SHA256 ...`, parses/looks up/verifies per contract, checks replay, and forwards the authenticated principal to the backend over a protected internal channel. The backend never blindly trusts external `X-Authenticated-Client` headers.
- **Backend is the HMAC verifier:** the gateway must preserve the **Authorization value** and all necessary signed method/raw request-target/header/body data; or forward the exact signed data via trusted metadata bound to the request.
- **Two layers use different mechanisms:** an explicit delegation/credential translation contract is needed. Do not assume a gateway Bearer token and an HMAC `keyId` belong to the same authentication scheme.

In every model, clients cannot alter `keyId` or the scheme at a gateway and expect the old raw signature to remain valid.

### 7.2. Do not confuse header names with signed values

`Authorization` and `authorization` are **case-insensitive** HTTP field names. Field name casing may vary across HTTP/1.1, HTTP/2, HTTP/3, and frameworks.

Conversely, **`keyId="key-2026-11"`** holds a **case-sensitive value** per contract; `KEY-2026-11` must not automatically be treated as the same key. Base64URL signatures are also case-sensitive. The parser must distinguish:

```text
authorization     ~ Authorization       # Same field name per HTTP
KEYID             ~ keyId               # Same auth-param name
HMAC-SHA256       ~ hmac-sha256         # Same scheme name

"key-2026-11"     != "KEY-2026-11"      # Different keyId values
signatureTextA    != signatureTextB     # Never lower-case MAC text
```

If a real API **specifies case-insensitive key IDs**, that must be defined simultaneously across signer, registry, and canonicalization. This lesson's contract pins `keyId` as **case-sensitive** to eliminate ambiguity.

### 7.3. Gateway rewrites URI, alters Content-Encoding, or normalizes headers

```text
Client signs:
POST /public/v1/reports?tenant=merchant-42
Authorization: HMAC-SHA256 keyId="key-2026-11", ...
Body bytes = B1

Gateway forwards:
POST /internal/v1/reports?tenant=merchant-42
Body bytes = B2 after transformation
```

Even if `keyId` stays intact, the expected HMAC at the backend may differ because the raw URI/body no longer matches what was signed. **Do not fix this by signing only keyId + timestamp** and dropping method/URI/body from the MAC. Agree on **the verification point** and **identity/effective operation** between gateway and backend.

Checkpoints:

| Change at intermediate layer | Impact |
| --- | --- |
| Replacing `Authorization` with `Bearer` | HMAC scheme is lost; backend lacks original keyId and signature. |
| Merging two `Authorization` headers | Can introduce ambiguity; must reject rather than picking one value. |
| Lowercasing the **name** `authorization` | Valid per HTTP; does not alter values. |
| Lowercasing the **value** `keyId` | Wrong lookup or canonical, potentially causing MAC mismatch. |
| Removing/altering `keyId` | Different secret/different canonical; must reject. |
| Rewriting raw path/query | HMAC mismatch if signer/verifier see different targets. |
| Mutating JSON body | Body SHA-256 differs; must use exact signed byte snapshot. |
| Appending `Content-Type` suffix | Signed header changed; check policy and canonicalization. |
| Automatically retrying old request | Already-claimed nonce may be blocked; signer must create a new attempt. |
| Sending request to different audience/host | Never reuse keyId/secret/signature; check destination and re-sign per contract. |

### 7.4. Credentials in headers and logging/caching

`Authorization` can hold signatures, IDs, and sensitive metadata regarding authentication activity. Although `keyId` is not a secret, **never log the raw Authorization header**, as it also contains the signature/nonce and could be replayed if other conditions permit.

When using HTTP caches/shared intermediaries, responses to requests bearing `Authorization` follow HTTP-specific caching rules (e.g., shared caches require explicit permitting directives where appropriate). Never assume every HMAC-authenticated response is cacheable just because the method is GET, and never put key ID into a public cache key and treat it as access control. Cache security and access control must be designed independently.

## 8. Key identifier field in anti-replay, retries, and state control

### 8.1. A Key ID can outlive a single signed attempt

`keyId` typically represents a credential record lasting across many requests, e.g., days or months. Conversely:

```text
Request #1: keyId=K, timestamp=T1, nonce=N1, MAC1
Request #2: keyId=K, timestamp=T2, nonce=N2, MAC2
Request #3: keyId=K, timestamp=T3, nonce=N3, MAC3
```

One key ID can be used **many times**; a nonce must be **fresh per signed attempt**. Never implement “reject if key ID already used”, as a client could then send only one request per credential.

### 8.2. What scope does the nonce replay store have during rotation?

The example contract uses:

```text
replayKey = (audience, authenticatedPrincipal, nonce)
```

For illustration, pick `past=300s`, `future=60s`, and nonce TTL around **370 seconds** (300 + 60 + 10s margin). The shared nonce store must apply **atomic claim-once**, with a TTL covering the entire period a timestamp could be valid; if the store fails, fail closed.

If storing only `(keyId, nonce)`:

- Two clients sharing a `keyId` collide across tenants.
- Key rotation creates a fresh nonce namespace for the **same principal**, complicating policy auditing.
- When a key ID is improperly reused, replay keys can be misinterpreted.

Scope by the **authenticated principal** after MAC, not by the unauthenticated raw `clientId` claimed by the request.

### 8.3. Retries and Idempotency-Key

Suppose a request creating a report job can trigger side effects. If the response is lost, the client needs a clear **retry policy** and business idempotency:

```text
Logical operation:
    Idempotency-Key = OP-123   # Kept constant, if supported by API.

Attempt 1:
    keyId = K1, timestamp = T1, nonce = N1, MAC = M1

Attempt 2 on retry (possibly across rotation):
    keyId = K2, timestamp = T2, nonce = N2, MAC = M2
    Idempotency-Key = OP-123   # Not regenerated for the same operation.
```

**If an API uses `Idempotency-Key` to control side effects, that key must be protected by the canonical HMAC.** The `authorization-keyid-v1` contract in this lesson **does not yet sign Idempotency-Key**, so it serves only to illustrate signing and key selection; to implement real idempotent POSTs, extend the version/contract and bind Idempotency-Key alongside an operation fingerprint, atomic store, and transactions.

Do not conclude a retry is safe simply because a new MAC passes: two attempts with different nonces can both create report jobs if the server lacks business deduplication. Do not alter keyId or attach an arbitrary `Idempotency-Key` post-signing if the contract does not protect that field.

### 8.4. Authentication differs from authorization

For instance, key ID `key-2026-11` belongs to `report-worker-prod`, permitted by the registry to call the report-creation API in tenant `merchant-42`. A client holding a real secret can still sign a request targeting tenant `merchant-99`.

HMAC with the proper key ID proves **which client signed that request**, yet **does not grant permission on the new tenant**. The server must check:

- The principal taken from the **verified credential record**.
- Scopes/permissions applying to `reports:create`, `reports:read`, or the actual action.
- The **effective** tenant and resource the backend will access, not merely the pre-rewrite signed raw URI string.
- Quotas, state, and data policies separately; neither Idempotency-Key nor nonce is an entitlement.
- Current permissions when returning a stored result on retry, not just permissions at the first attempt.

`Authorization` is the HTTP header name, yet **authorization deciding permissions** remains an independent policy step.

## 9. Anti-patterns with `keyId` and how to fix them

| Mistake | Consequence | Proper design |
| --- | --- | --- |
| Using `keyId.getBytes(UTF_8)` as secret | Public key; MAC can be forged. | Use raw secret bytes from the credential record. |
| Looking up registry only by `keyId` | Mixes up clients/audiences, cross-tenant credential confusion. | Look up by `(audience, clientId, keyId)`. |
| Trusting `keyId` means client is authenticated | Nobody proved possession of the secret. | Create principal only after verifying HMAC/key policy. |
| Omitting `keyId` from canonical request | Key ID is not bound into the MAC. | Sign the exact parsed `keyId` value. |
| Altering casing of `keyId` value | Lookup and canonical become inconsistent. | Preserve exact value casing. |
| Forcing one exact casing for auth-param names | Can conflict with HTTP authentication syntax. | Accept names case-insensitively; do not alter values. |
| Reading positionally via `split(",")[1]` | Picks wrong keyId when param order changes. | Parse auth-params by name, reject duplicates. |
| Accepting multiple `Authorization` headers and picking last | Parser/gateway may interpret differently. | Reject before credential lookup. |
| Falling back from Bearer to HMAC on bad MAC | Scheme and principal downgrade/mix-up. | Pin scheme per route and contract. |
| Trying every key in the registry | Increases CPU, key enumeration/oracle, mixes revocation state. | Use exact composite keyId lookup. |
| Accepting `REVOKED` key because HMAC is valid | Revoked credential retains authentication ability. | Enforce status/deadline, fail closed. |
| Rotating by changing only keyId while keeping secret | No actual key material rotation. | Generate independent secret and revoke old one. |
| Logging raw `Authorization` | Exposes signature, metadata, and replay risk. | Redact raw header, log IDs in controlled fashion. |
| Gateway strips header yet backend still verifies | Missing keyId/signature or broken canonical. | Pick HMAC trust boundary and forwarding contract. |
| Modifying timestamp/nonce after signing | Signature mismatch or replay defense defeated. | Re-sign new attempt with valid raw secret. |
| Using `keyId` as Idempotency-Key | All requests share the key, cannot distinguish operations. | Independent Idempotency-Key, protected by MAC. |
| Reading self-claimed scope in Authorization as permission | Client can self-elevate privileges. | Read scopes/tenants from registry/policy. |
| Comparing signatures with `String.equals` | Not an appropriate timing-safe MAC primitive. | Strict Base64URL decode and `MessageDigest.isEqual`. |

### 9.1. Do not solve failures by “ignoring keyId”

If the verifier cannot find the key ID sent by a client, never try a service-wide default secret or skip the key ID check to make the signature “pass”. The system must distinguish data errors, rotated/revoked credentials, and inconsistent config across nodes.

For instance, a client picks a new key before a gateway finishes syncing its registry: sync config/rollout in a controlled manner rather than letting the HMAC verifier accept arbitrary keys or use a shared “fallback” secret.

### 9.2. Do not let the Authorization header directly control permissions

Even if a contract adds `scope="admin"` and signs that field, a client holding a secret could sign `admin` even if its key was issued for lower privileges. The server must still check whether the requested scope belongs to the actual **credential policy/entitlement**. “Being signed” proves the **origin** of the claim; it does not prove the claim is **permitted by policy**.

## 10. Key identifier field test matrix

Use **parser unit tests**, **credential registry tests**, and **HTTP integration tests across gateways/proxies**.

| Test case | Input | Expected outcome |
| --- | --- | --- |
| Valid key ID | `keyId="key-2026-11"`, valid HMAC, key ACTIVE | Authenticates if timestamp/nonce/body pass. |
| Missing key ID | No `keyId` auth-param | Schema reject, no default key lookup. |
| Empty key ID | `keyId=""` | Rejects per grammar. |
| Key ID outside alphabet | `keyId="../secret"` | Rejects, never used as secret path/filename. |
| Oversized key ID | Over 64 characters | Rejects before registry lookup. |
| Key ID different casing | `KEY-2026-11` instead of `key-2026-11` | Different lookup or MAC fail; never lowercase value. |
| `keyId` name different casing | `KEYID="key-2026-11"` | Parser recognizes same name; HMAC succeeds if value kept. |
| Scheme name different casing | `hmac-sha256` | Same scheme per HTTP authentication syntax. |
| Reordered params | `keyId` precedes `clientId` | Parse by name, build canonical in fixed order. |
| Duplicate params | `keyId=K1` and `KEYID=K2` | Rejects, chooses neither K1 nor K2. |
| Duplicate Authorization field | Two field lines | Rejects before flattening/parsing. |
| Different scheme | `Bearer` or `Basic` | Rejects for this endpoint; no automatic fallback. |
| Unknown param | `alg="none"` or `scope="admin"` | Rejects if outside contract. |
| CR/LF in header | Header injection or obs-fold | Rejects at parser/edge. |
| Key ID changed post-signing | From K1 to K2, old MAC | Rejects because MAC/canonical/secret no longer match. |
| Key ID duplicated across clients | C1/K, C2/K have different secrets | Lookup by client/audience, no credential mix-up. |
| Audience mismatch | Key for staging only, request on prod | Fails to authenticate on prod. |
| Key REVOKED | MAC computed accurately with old secret | Rejects per credential policy. |
| Key RETIRING within overlap | Deadline still valid | May accept if policy permits and MAC matches. |
| Key RETIRING past deadline | Overlap ended | Rejects, never widens timestamp window to rescue. |
| Key ID exists, bad MAC | Valid header grammar, differing MAC | Rejects; response leaks neither secret nor differing bytes. |
| Base64URL signature with padding | 44 characters with `=` | Rejects because contract requires 43 unpadded. |
| Body hash differs from payload | Body bytes altered after signing | Rejects on body digest/HMAC. |
| Raw URI rewritten by gateway | Signer/verifier see two different targets | Rejects or verifies at chosen trust boundary. |
| Authorization header stripped by gateway | Backend lacks HMAC credential | No bypass; requires explicit gateway verification/delegation. |
| Nonce replayed | Same signed attempt already claimed | Rejects replay, even while HMAC remains valid. |
| Retry after key rotation | New keyId + secret + nonce + signature | Can verify; idempotency preserves same operation if supported. |
| Unauthorized tenant | Valid HMAC, principal lacks scope | Authentication may pass; authorization returns 403. |

### 10.1. Test vectors across multiple SDKs

When integrating Java, Go, Node.js, or different gateway SDKs, publish a **test-secret-only** vector suite containing:

1. Audience, client ID, **key ID**, algorithm, and contract version.
2. Dummy raw shared secret (hex or Base64URL) and **raw byte length**.
3. Method, raw URI/path/query, Content-Type, exact body bytes, and body SHA-256.
4. Timestamp/nonce, **11-line UTF-8** canonical request, LF with no trailing LF.
5. Raw 32-byte HMAC-SHA256, 43-character unpadded Base64URL signature.
6. Example Authorization headers with **reordered parameters / varied parameter name casing but identical values**, all producing the same MAC.
7. Rejection vectors for altered keyId/clientId/audience, revoked key, duplicate headers, invalid padding, query rewrites, and denied authorization.

A failure to obtain matching expected raw MAC bytes should be debugged in order: **raw secret → canonical bytes → body digest → algorithm → Base64URL text → HTTP transport**, rather than staring at two displayed Authorization strings and guessing.

## 11. Hands-on lab: building a credential registry and Authorization verifier

Build an experimental API accepting `POST /v1/reports?tenant={tenantId}` and authenticating via the `HMAC-SHA256` scheme in `Authorization`.

1. **Define the key namespace:** the registry stores `(audience, clientId, keyId)`, status, algorithm/version, raw secret reference, and policy. Issue two distinct key IDs for the same client during rotation, and the same key ID for another client to test namespace collisions.
2. **Provision raw secrets safely:** generate each 32-byte secret via `SecureRandom`, storing it in the test environment's secret manager; if stored as Base64URL, decode to raw bytes before using `SecretKeySpec`.
3. **Define the `Authorization` contract:** scheme `HMAC-SHA256`, auth-params `clientId`, `keyId`, `timestamp`, `nonce`, `signature`; case-insensitive names, case-sensitive values, ASCII allowlist, no duplicates.
4. **Write the parser:** preserve field line counts, enforce size limits, block CR/LF/unknown params, and return explicitly named `AuthFields`; avoid positional `String.substring`.
5. **Write the canonical builder:** 11-line `authorization-keyid-v1`, including **exact keyId** and clientId, method/raw URI, Content-Type, body SHA-256, timestamp, nonce, audience.
6. **Write the signer:** pick the right keyId + raw secret, generate 16-byte CSPRNG nonce, Unix epoch seconds, body SHA-256, and HMAC-SHA256. Convert MAC to 43-character unpadded Base64URL.
7. **Write the verifier:** 3-tuple lookup, check ACTIVE/RETIRING within deadline, independently build canonical, strict-decode signature, `MessageDigest.isEqual`, timestamp freshness, and atomic nonce claim.
8. **Test keyId substitution:** edit `keyId` in the header after signing while keeping the signature; prove authentication fails.
9. **Test parameter names:** change `keyId` to `KEYID`, reorder auth-params; verify the parser still extracts the same key ID value and canonical stays unchanged.
10. **Test duplicates:** two Authorization fields or two differently cased key ID names; reject before MAC.
11. **Test rotation:** new key ACTIVE, old key RETIRING until deadline then REVOKED. Same `clientId` with different keyId/secret; outcome obeys policy, never falling back to a revoked key.
12. **Test proxy/gateway:** enable stripping/replacing Authorization, path rewrites, body transforms, duplicate headers; confirm verification point and signed data match.
13. **Test replay and retries:** old request with claimed nonce is rejected; new attempt uses fresh nonce/HMAC. For `POST` with side effects, add a **signed** Idempotency-Key design before enabling automatic retries.
14. **Test authorization:** a client holds a valid secret authorized only for `merchant-42`; sign a request for another tenant and verify authorization denies after authentication.
15. **Review monitoring:** log internal reason codes and correlation ID, never log raw Authorization, secrets, expected MACs, or sensitive payloads; alert on spikes in failed key lookups.

**Self-assessment questions:**

- Why must the server know `keyId` **before** checking HMAC, yet never trust that value as proof of authentication?
- Why should `keyId` **not** be a raw shared secret or a bearer-like token granting access merely by knowing the ID?
- If `keyId="key-A"` and `keyId="key-B"` point to the same secret due to a provisioning bug, what benefit remains from signing `keyId` in canonical?
- Why should the registry look up `(audience, clientId, keyId)` instead of `keyId` alone?
- When `keyId` changes from lowercase to uppercase, when can lookup/canonical differ? What when **auth-param names** change case?
- Why must **the entire Authorization string containing signature** not go into the HMAC canonical input?
- If a gateway replaces Authorization with Bearer, does the backend still have enough data to independently verify the original HMAC?
- Why is a REVOKED key still rejected even if the client computes a mathematically valid MAC with the old secret?
- Why does an `Authorization` header not imply the client has permissions across all tenants?
- When retrying a POST with a new keyId after rotation, should Idempotency-Key stay the same or change, and must it be signed?

## 12. References

- **RFC 9110 — HTTP Semantics:** `Authorization`, `WWW-Authenticate`, `Proxy-Authorization`, authentication schemes, auth-param syntax, HTTP field handling, 401, and 403.
- **RFC 4648 — The Base16, Base32, and Base64 Data Encodings:** Base64URL for MAC, nonce/body digests, and canonical encoding.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** MAC construction using a shared secret.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA Algorithms:** HMAC-SHA256 test vectors for verifying the primitive independently of HTTP parsing.
- **RFC 9421 — HTTP Message Signatures:** a **different** standard for HTTP message signatures from this lesson's custom HMAC scheme; do not assume compatibility.
- **Java SE 17 API — `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`, `java.security.SecureRandom`, `java.util.Base64`, `java.util.regex.Pattern`:** JCA MAC, binary-to-text, and structured parsing.
- **Documentation of your credential manager, API gateway, and reverse proxy:** platforms differ in Authorization forwarding, header normalization, key rotation, security policies, or caching; verify against your actual architecture and test across layers.

## 13. Summary

**The key identifier field** in `Authorization` should do one vital job: **pinpoint exactly which credential record may be used to verify the HMAC**. Parse the field strictly, reject ambiguity, look up the credential by **audience + clientId + keyId**, verify key state, and **sign the exact keyId value into the canonical request**. The real secret must come from a registry/secret manager, never from the ID text.

A valid `keyId`, matching HMAC, and syntactically valid Authorization header are still not enough to run business logic: timestamp/nonce replay protection, gateway trust boundaries, key rotation, principal/tenant/resource authorization, and retry idempotency remain required. Only when those boundaries are clear does the HTTP Authorization header support **trustworthy request authentication** rather than becoming a source of key or permission confusion.

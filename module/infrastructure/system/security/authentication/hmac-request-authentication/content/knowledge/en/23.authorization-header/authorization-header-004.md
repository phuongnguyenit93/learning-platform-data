# Signed headers field in the Authorization header for HMAC authentication

> **Chapter:** Authorization header  
> **Lesson:** Signed headers field — specifying exactly which HTTP headers participate in the canonical request and are protected by the HMAC signature.  
> **Scope:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — building HTTP request authentication using a shared secret and a canonical request containing method, URI, signed headers, or body per contract; anti-replay via timestamp/nonce, key rotation, proxy/gateway testing, and distinguishing authentication from authorization.

## 1. What is SignedHeaders and what problem does it solve?

An HTTP request carries many headers, yet not all headers have the same significance. Some headers route traffic, some govern how the body is read, some identify the client, some hold timestamp/nonce, and some are added automatically by proxies. During HMAC verification, the server must know **exactly which fields the client signed**.

An illustrative profile uses HTTP `Authorization` with a custom authentication scheme:

```http
POST /v1/transfers?mode=commit HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Timestamp: 1795800000
X-Nonce: QW7TqnhFEcB7hKrLNZ5IQA
X-Idempotency-Key: transfer-101
Authorization: HMAC-SHA256 Credential="partner-01/key-2026-11", SignedHeaders="content-type;host;x-idempotency-key;x-nonce;x-timestamp", Signature="<base64url-hmac-tag>"

{"transferId":"transfer-101","amountMinorUnits":100000}
```

In the `Authorization` header, the three illustrative parameters have the following roles:

| Parameter | Meaning | Security rule |
| --- | --- | --- |
| `Credential` | Client ID and key ID for server to select shared secret | **Bound into canonical bytes**, not proof of identity prior to MAC verification |
| `SignedHeaders` | List of **HTTP header names** participating in HMAC | Must be canonical, exact required set, never let clients silently drop sensitive headers |
| `Signature` | HMAC-SHA256 tag in unpadded Base64URL | Decoded to bytes and compared against server-computed MAC |

`SignedHeaders` **is not an independent HTTP header** in the example. It is a **parameter of the HTTP `Authorization` field**. Saying “signed headers field” here means the parameter identifying which fields enter the signing input, not signing the entire `Authorization` header verbatim.

**This is a custom signing profile for learning purposes**, not a universal format applied across all services. Some systems like AWS Signature Version 4 have their own `SignedHeaders` concept, yet their syntax/algorithms must not be arbitrarily substituted for the current API contract.

### 1.1 Why not sign “every header”?

Some headers can change as a request traverses the HTTP stack:

- `Connection`, `Keep-Alive`, `Transfer-Encoding`, and other *hop-by-hop headers*;
- `Content-Length` when a proxy changes transfer framing or decompresses;
- `User-Agent`, `Via`, tracing/correlation headers;
- Headers added by CDNs, API gateways, or load balancers;
- Headers carrying the same semantics with different representations across HTTP/1.1 and HTTP/2.

Unselective signing causes clients and servers to constantly compute different MACs because infrastructure alters non-business fields.

### 1.2 Why not sign only the body?

If only the raw JSON body is signed:

```text
HMAC(secret, SHA256(body))
```

an attacker could change `POST` to another method, swap the target, `Host`, Content-Type, timestamp, tenant/operation header, or nonce. The HMAC would still match if those fields **were not inside canonical bytes**, leading to a wrong authentication context.

**SignedHeaders binds critical metadata into the tag**, while method, URI, and body hash remain separately signed under the signing contract.

### 1.3 Learning objectives

After this lesson, learners should be able to:

1. Understand the difference between the `Authorization` header, the `SignedHeaders` parameter, and the actual signed HTTP headers.
2. Design required/optional signed header lists that prevent *header stripping* or *unsigned-header confusion*.
3. Canonicalize header names/values per **explicit, versioned** rules.
4. Bind `SignedHeaders` and `Credential` into the HMAC so they cannot be altered under an old tag.
5. Detect missing headers, duplicate names with different casing, multi-value headers, whitespace, and CRLF injection.
6. Test HTTP/1.1 `Host` against HTTP/2 `:authority` across proxies/gateways.
7. Implement and test a Java 17 signer/verifier with timestamp, nonce, key policy, and anti-replay.

## 2. Authorization header structure: what gets signed?

Illustrative `hmac-signedheaders-v1` profile:

```text
Authorization: HMAC-SHA256 Credential="<clientId>/<keyId>", SignedHeaders="<semicolon-separated-names>", Signature="<base64url-tag>"
```

Example value:

```text
HMAC-SHA256 Credential="partner-01/key-2026-11", SignedHeaders="content-type;host;x-idempotency-key;x-nonce;x-timestamp", Signature="bVd8...example..."
```

The string `bVd8...example...` is illustrative only, **not a valid Base64URL signature**. In real testing, replace it with a 32-byte tag computed by HMAC-SHA256 and encoded as **43 unpadded Base64URL characters**.

### 2.1 Illustrative grammar, do not guess

A **fixed** grammar prevents client, gateway, and verifier from parsing one header in conflicting ways:

```text
authorization-value =
    "HMAC-SHA256 Credential=\"" credential "\", "
    "SignedHeaders=\"" signed-header-names "\", "
    "Signature=\"" signature-base64url "\""

credential = client-id "/" key-id
client-id = 1..64 ASCII chars [A-Za-z0-9._-]
key-id = 1..64 ASCII chars [A-Za-z0-9._-]

signed-header-names =
    "content-type;host;x-idempotency-key;x-nonce;x-timestamp"

signature-base64url = exactly 43 chars [A-Za-z0-9_-]
```

This is a **narrow API-chosen syntax**, not the full HTTP authentication framework grammar. Other services may use different scheme names, parameter orders, tokens/quoted-strings, and escaping; such variants must not be allowed when not defined by the current profile.

Under this profile, the verifier must reject:

- Other schemes, such as `Bearer`, `Basic`, or misnamed `HMAC`.
- Missing `Credential`, `SignedHeaders`, or `Signature`.
- Repeated parameters, reordered parameters, inserted commas, extra spaces, or escaped quotes outside the specified format.
- Client/key IDs not matching the grammar or out of policy.
- `Authorization` appearing multiple times, even with differing casing.
- Tag with wrong alphabet, wrong length, padding, or non-canonical decoding.

**Never carelessly write `authorization.split(",")`** when a broader grammar could include quoted-strings or escapes. For this lesson's narrow profile, **a regex/parser strictly anchored across the entire string** may be used; more complex grammars require a proper standard/structured parser.

### 2.2 Why not sign the entire Authorization string?

Because the Authorization string contains `Signature=<tag>`, using the whole string as HMAC input creates a **circular dependency**: you need the tag to build the input, yet you need the input to compute the tag.

The solution:

- **Exclude** the `Signature` value itself from the canonical message.
- Include **Credential and SignedHeaders** (parsed/validated) in the canonical message as bound fields.
- Use the **actual HTTP header values** matching SignedHeaders to construct the canonical lines.
- Include method, target, audience, body digest, and profile version in the message.
- Compute the MAC and only then build the final Authorization string.

This is one design approach; other protocols use different credential scopes or canonical formats. What never changes is **preventing signed-field selection from being altered outside the MAC's coverage**.

## 3. Selecting the signed headers set: security over arbitrary flexibility

The lesson's profile requires **exactly five headers**:

```text
content-type;host;x-idempotency-key;x-nonce;x-timestamp
```

This list is **lowercase ASCII**, **sorted in ascending lexicographical byte order**, separated by `;`, **with no spaces**, and no duplicates. The list string itself also appears in the canonical request.

| Header | Why sign? | Note |
| --- | --- | --- |
| `content-type` | Determines raw body interpretation | Profile picks exact `application/json` |
| `host` | Binds target authority | HTTP/2 requires mapping `:authority` per policy |
| `x-idempotency-key` | Binds business operation on retry | Retries of same operation keep this key |
| `x-nonce` | Binds a signed attempt, prevents nonce tampering | 16 random bytes Base64URL, server claims once |
| `x-timestamp` | Binds signing time to bound replay window | Strict Unix epoch seconds |

Beyond these five headers, **method, raw target, profile, audience, and body digest are also signed**, though not listed in `SignedHeaders` because they are **not HTTP field names** in the list.

### 3.1 A client-declared list must not govern protection policy

A flawed design:

```text
Server:
  fields = Authorization.SignedHeaders
  verify only fields listed by client
  accept when MAC matches
```

If a client holds a secret but is not policy-trusted, it could sign a request omitting `x-nonce` or `x-timestamp` and tell the server to verify only two other headers. Replay protection would then be bypassed **with a validly signed request**.

The server must:

1. Maintain a **mandatory policy** on header names per endpoint/signing profile.
2. Verify all required fields actually appear once.
3. Verify `SignedHeaders` matches the policy set; in this lesson's profile, it must also match **canonical order**.
4. Reject field names outside the allowlist if they could influence authentication/business logic.
5. Never skip checking signed timestamp/nonce merely because the client sent a shorter list.

In a profile supporting optional signed headers, an allowed superset can be permitted, yet **the required set cannot be omitted** and every addition/removal changes canonical bytes/signature. Permitting rules must be designed/tested against backend semantics; never apply an optional model to a fixed-list profile unthinkingly.

### 3.2 An unsigned business field can break all protection

Suppose the backend relies on:

```http
X-Tenant-Id: tenant-A
```

yet this field is **not** in signed headers, not derived from a trusted principal, and not pinned by the gateway. An attacker can change it to `tenant-B` while the MAC over the remaining fields stays valid.

There are two safe designs:

- Put `x-tenant-id` into required signed headers and bind authorization to principal/tenant; or
- Ignore client-sent values and derive the tenant from the authenticated client identity and server-side policy.

**An unsigned field is not by default a field safe to trust**. Fields that do not affect security or business decisions can be excluded from the signed set, yet must be intentionally classified.

### 3.3 Do not auto-select SignedHeaders from whatever headers are present

A client mistake:

```text
signedHeaders = sort(allPresentRequestHeaders())
```

HTTP client headers may be added after the signer runs: `Content-Length`, `User-Agent`, trace context, or proxy metadata. If the signer depends on “every header present” while the wire request differs, the server will compute a different canonical.

**Lock down the signed field allowlist before building the request**, generate signed values once, and ensure those exact values reach the verifier. Any infrastructure mutation to signed fields must be handled at the trust boundary or rejected.

## 4. Header names: lowercase ASCII and stable ordering

HTTP field names are **case-insensitive**. The following names refer to the same semantic field name:

```http
Content-Type: application/json
content-type: application/json
CONTENT-TYPE: application/json
```

The signing profile can normalize **names** to lowercase ASCII:

```text
Content-Type       -> content-type
HOST               -> host
X-Idempotency-Key  -> x-idempotency-key
X-Nonce            -> x-nonce
X-Timestamp        -> x-timestamp
```

Yet it must **not** auto-lowercase values or Unicode text.

### 4.1 Sorting SignedHeaders

The lesson's canonical list:

```text
content-type;host;x-idempotency-key;x-nonce;x-timestamp
```

Using only lowercase ASCII and `-`, ordinal byte sorting is stably defined across Java, Go, Python, and Node.

Never use locale-specific collation for field names; never turn `-` into `_`, and never apply Unicode case folding before validating ASCII tokens.

### 4.2 Do not ignore duplicate names just because casing differs

Request:

```http
X-Nonce: QW7TqnhFEcB7hKrLNZ5IQA
x-nonce: AAAAAAAAAAAAAAAAAAAAAA
```

If the verifier reads the first value while the backend reads the second, the signature could verify for **a different nonce than the one processed**.

This lesson's profile **rejects all duplicate signed fields**, including:

- Exact-case duplicate names.
- Two names differing only by case.
- A framework returning a list of multiple values.
- A gateway merging into a comma-separated string when the field lacks list semantics.

There is no universal rule that every HTTP header may be comma-joined. For `Authorization` and this lesson's `x-nonce`/`x-timestamp` fields, **exactly one value** must be required.

## 5. Header values: canonicalize explicitly, avoid parser differentials

HTTP field names and field values follow different rules. One may lowercase the `Content-Type` name, yet **cannot by default lowercase values** or arbitrarily transform Unicode.

The illustrative profile specifies for the five signed header values:

1. Data in the profile is **printable ASCII** (`U+0020` to `U+007E`).
2. Reject `CR`, `LF`, `NUL`, control characters, `DEL`, non-ASCII Unicode, and `HTAB` tabs inside **this profile's signed field values**.
3. Strip leading/trailing **ASCII space U+0020**.
4. Collapse every run of multiple internal U+0020 spaces into **one** space.
5. The final value must be non-empty and pass that header's validation.
6. The backend must use the exact post-canonicalization semantic value, never a raw value differing from the verifier's.
7. If another field requires quoted-strings, structured fields, or complex byte values, create a **separate canonicalization profile**.

Examples:

```text
"   application/json   " -> "application/json"
"transfer-101"          -> "transfer-101"
"transfer  101"         -> "transfer 101" (but rejected by idempotency grammar)
"\ttransfer-101"        -> REJECT (tabs forbidden by profile)
"part\r\nX-Role:admin"  -> REJECT (CR/LF injection)
```

Because all five values are bound by strict grammars, most internal whitespace is rejected by validation. Canonical space rules are still explicitly stated so no two implementations choose differently.

### 5.1 Why isn't calling `String.trim()` enough?

`String.trim()`, `strip()`, `replaceAll("\\s+", " ")`, and HTTP parsers can treat different whitespace characters differently. For signed data, **exactly which characters** are removed/kept must be defined.

In this profile, only ASCII space `0x20` is trimmed/collapsed. Tabs are rejected rather than silently normalized. This prevents a client from accepting a variant that a proxy/backend interprets differently.

### 5.2 Header values containing commas or multiple values

Some HTTP fields are valid lists, others are not. In the current profile, `Content-Type`, `Host`, timestamp, nonce, and idempotency key must each supply **a single canonical value**.

```http
X-Timestamp: 1795800000, 1795800001
```

Must be rejected for failing timestamp grammar, **never selecting the first or last item**.

Another profile wishing to sign list-valued headers (e.g., `Accept`) must specify exact parsing, ordering, quoting, repeated lines, and canonical formatting. Never copy comma-joining logic from another header without a specification.

### 5.3 Unicode header values

Do not allow arbitrary Unicode text in a field value and assume HTTP/1.1, HTTP/2, Java Servlets, and gateways all preserve UTF-8 identically. HTTP header field values have their own grammar and wire-format constraints.

If business logic needs to sign Unicode text, choose an application field with a specified ASCII representation or sign raw JSON body/canonical JSON bytes per contract. **Never use `new String(headerBytes, UTF_8)` with automatic malformed-data replacement** as security canonicalization.

## 6. Host, authority, and HTTP/2: easy to mis-sign across gateways

In HTTP/1.1 clients typically send:

```http
Host: payments.example.test
```

In HTTP/2, authority typically appears as a pseudo-header:

```text
:authority = payments.example.test
:method    = POST
:path      = /v1/transfers?mode=commit
:scheme    = https
```

**Never blindly sign the raw pseudo-header `:authority` as an HTTP field named `host`**. The signing profile needs rules mapping HTTP/1.1 and HTTP/2 fields to the corresponding **canonical authority**.

The lesson's profile specifies:

- Canonical signed field `host` represents the **trusted target authority**, `payments.example.test` in the example.
- In HTTP/1.1, the adapter checks `Host` matches grammar, single value.
- In HTTP/2, the adapter checks `:authority` and any `Host` values if present per protocol; rejects conflicts/ambiguity.
- The gateway protects the trust boundary, passing the verified canonical authority to the canonicalizer.
- The Java 17 demo uses a synthetic `Host` to focus on field signing, **without implementing an HTTP/2 parser**.

### 6.1 Default ports, domain names, IPv6

```text
payments.example.test
payments.example.test:443
PAYMENTS.EXAMPLE.TEST
[2001:db8::1]:8443
```

Representations may be equivalent in some URL contexts, yet **must not automatically be treated as the same signed string**. If a profile allows default-port normalization, host case normalization, IDNA/punycode, or IPv6 formatting, it must specify the algorithm/version, test alongside the HTTP stack, and prevent Host-header injection.

The example profile is simple: it accepts only exact `payments.example.test`, disallowing implicit `:443` additions or case changes to avoid guesswork.

### 6.2 Proxy altering Host

If the client signs `payments.example.test` yet a reverse proxy forwards to `backend.internal` and replaces `Host`, a backend verifier may see a different authority and compute a mismatched MAC.

Design options:

1. **Verify before rewrite** at a trusted gateway.
2. Gateway forwards the canonical authority over a protected internal channel, never trusting an external client-sent `X-Forwarded-Host`.
3. Re-verify or issue a new signature between gateway and backend using a dedicated identity/key if transformations are needed.

Never silently drop `host` from `SignedHeaders` merely because the gateway is hard to configure: determine whether host affects routing, tenant, audience, and authorization policies.

## 7. Canonical request format with SignedHeaders list

A self-contained `hmac-signedheaders-v1` contract defines:

```text
hmac-signedheaders-v1
payments-api-prod
partner-01/key-2026-11
POST
/v1/transfers?mode=commit
content-type;host;x-idempotency-key;x-nonce;x-timestamp
content-type:application/json
host:payments.example.test
x-idempotency-key:transfer-101
x-nonce:QW7TqnhFEcB7hKrLNZ5IQA
x-timestamp:1795800000
<sha256-lowercase-hex-of-raw-body-bytes>
```

Complete rules:

1. Lines 1–2 are the profile version and audience permitted by server policy.
2. Line 3 is **Credential** parsed from `Authorization`; this is a value bound into the HMAC, not a secret.
3. Method and raw target are determined at a trust boundary; the demo profile requires exact `POST` and `/v1/transfers?mode=commit`.
4. The `SignedHeaders` line appears **in exact canonical form** as validated.
5. Each header name in SignedHeaders creates a `lowercase-name:canonical-value` line, in list order.
6. Values contain no CR/LF, so line boundaries are unambiguous.
7. Finally comes the SHA-256 digest as **64 lowercase hex characters** of the raw body bytes.
8. All lines are joined by **one LF `0x0A`**, UTF-8 encoded, **with no trailing LF and no BOM**.
9. The tag is computed with HMAC-SHA256 using the shared secret of the matching client/key/audience/profile.
10. The 32-byte tag is encoded in unpadded Base64URL into 43 characters in `Signature`.

```text
bodyDigestHex = lowercase_hex(SHA256(rawBodyBytes))
signedHeaderNames = "content-type;host;x-idempotency-key;x-nonce;x-timestamp"

canonicalText = joinWithLF(
    version, audience, credential, method, rawTarget,
    signedHeaderNames,
    "content-type:" + canonical(contentType),
    "host:" + canonical(authority),
    "x-idempotency-key:" + canonical(idempotencyKey),
    "x-nonce:" + canonical(nonce),
    "x-timestamp:" + canonical(timestamp),
    bodyDigestHex
)

expectedTag = HMAC_SHA256(secret, UTF8(canonicalText))
authorizationSignature = BASE64URL_NO_PADDING(expectedTag)
```

**Key security point:** Both `SignedHeaders` **and** the header value lines are in the canonical bytes. If an attacker alters any name or value while keeping the tag, the server must reject.

### 7.1 Why not sign the entire `Authorization`?

`Credential` and `SignedHeaders` enter the canonical text as **input data**, while `Signature` is the **output**, avoiding a cycle. The server uses Credential solely to **select a policy-permitted candidate key**, then verifies via MAC before considering the client authenticated.

### 7.2 SignedHeaders does not include the raw body

Raw body bytes are bound via `bodyDigestHex`. If the JSON body's `amountMinorUnits` changes while SignedHeaders stays identical, the digest changes → canonical bytes change → old MAC mismatches.

Never auto-re-serialize JSON before hashing if the profile specifies signing raw bytes. For JSON payloads with equivalent meaning across whitespace/property ordering to sign identically, a **separate** JSON canonicalization protocol must be versioned and cross-language tested.

### 7.3 Avoid confusing headers with authority/path data

`host` is a signed HTTP field, while method and raw target are separate fields of the canonical request. HTTP/2 pseudo-headers do not necessarily map 1:1 to HTTP/1.1 structure. A profile-compliant adapter must precede canonical byte construction.

## 8. Attacks when SignedHeaders is mishandled

### 8.1 Dropping x-nonce from the list

A signer holding the shared secret tries sending:

```text
SignedHeaders="content-type;host;x-idempotency-key;x-timestamp"
```

If the server accepts a self-chosen field set, the nonce may go unsigned. An attacker could swap an old request's nonce or a buggy client could drop replay control.

**Lesson's safe policy:** the verifier compares the list against the **fixed required string**; missing `x-nonce` → reject immediately, even if an HMAC could be computed for the remaining subset.

### 8.2 Dropping x-timestamp

If a client signs the nonce while timestamp is unprotected, an attacker can edit `X-Timestamp` to a new time to extend request lifetime. This is a binding flaw. Choose a required set containing `x-timestamp` and check the time window after MAC.

### 8.3 SignedHeaders has duplicates

```text
SignedHeaders="content-type;host;host;x-idempotency-key;x-nonce;x-timestamp"
```

Duplicate names in the list must not be accepted. If parser A keeps duplicates while parser B uses a Map deduplicating them, signing/processing outcomes can diverge. The profile requires **exact order and exact five names**.

### 8.4 Case/whitespace variants

```text
SignedHeaders="Content-Type;Host;X-Nonce"
SignedHeaders="content-type; host;x-nonce"
SignedHeaders="x-timestamp;x-nonce;host;content-type;x-idempotency-key"
```

The profile rejects because the list is non-canonical, lacks the required set, or has wrong order. **HTTP header names in the request** may still have different casing, yet **the `SignedHeaders` string** must be exact lowercase/sorted.

### 8.5 Adding unsigned permission-controlling headers

```http
X-Role: admin
X-Tenant-Id: tenant-other
X-HTTP-Method-Override: DELETE
```

If the backend trusts these fields when they are unsigned or unpinned by trusted policy, an attacker can alter semantics without changing the HMAC.

This lesson's profile **disallows headers outside the defined set from affecting business logic**; the Java demo rejects any field outside `Authorization` and the five signed fields. Production may permit insensitive `User-Agent`/trace headers, yet must enforce an allowlist and block fields controlling identity, routing, or authorization.

### 8.6 Confusing SignedHeaders with key rotation

If a client changes `Credential="partner-01/key-2026-11"` to another key, the server must not try arbitrary secrets until a tag matches. Credential is bound into canonical bytes; the resolver must verify the key ID belongs to the right client, audience, profile, and is active.

**A valid MAC cannot replace resource/tenant authorization.** A client with a valid key yet lacking permission must still be rejected by the backend.

## 9. Java 17: signer and verifier with SignedHeaders field

The lab below uses **only JDK 17** and **record-simulated** HTTP requests without opening network connections. Reason: to focus on canonical signed headers, we need to observe each field accurately before an HTTP framework auto-rewrites it.

The program demonstrates:

- Fixed Authorization grammar, including `Credential`, `SignedHeaders`, and `Signature`.
- Lowercased field names; rejecting case-differing duplicate header names and multi-values.
- Canonical header values per ASCII space rules; rejecting CR/LF, tabs, and out-of-profile Unicode.
- Required list `content-type;host;x-idempotency-key;x-nonce;x-timestamp`, **refusing clients dropping a field**.
- Binding `Credential` and `SignedHeaders` into HMAC-SHA256.
- Verifying unpadded Base64URL tags using `MessageDigest.isEqual`.
- Signed timestamp/nonce, in-memory replay store for simulation only.
- Testing modified signed values, altered lists, swapped key IDs, duplicate headers, exact replay, and expired timestamps.

**Intentional limitations:** no HTTP server/parsing, no HTTP/2 adapter, no Redis TTL or business authorization. Those aspects are discussed separately; the demo must not be treated as production code.

Save as `SignedHeadersDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.HexFormat;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedHeadersDemo {
    private static final String PROFILE = "hmac-signedheaders-v1";
    private static final String AUDIENCE = "payments-api-prod";
    private static final String CREDENTIAL =
            "partner-01/key-2026-11";
    private static final String METHOD = "POST";
    private static final String TARGET =
            "/v1/transfers?mode=commit";
    private static final String HOST = "payments.example.test";
    private static final String REQUIRED =
            "content-type;host;x-idempotency-key;"
            + "x-nonce;x-timestamp";
    private static final String ALGORITHM = "HmacSHA256";
    private static final long PAST = 300;
    private static final long FUTURE = 60;

    private static final Set<String> SIGNED = Set.of(
            "content-type", "host", "x-idempotency-key",
            "x-nonce", "x-timestamp");

    // This is a NARROW grammar for the demo profile, not a
    // general parser for arbitrary Authorization schemes.
    private static final Pattern AUTH = Pattern.compile(
            "^HMAC-SHA256 Credential=\""
            + "([A-Za-z0-9._-]{1,64}/[A-Za-z0-9._-]{1,64})"
            + "\", SignedHeaders=\""
            + "([a-z0-9-]+(?:;[a-z0-9-]+)*)"
            + "\", Signature=\"([A-Za-z0-9_-]{43})\"$");

    private SignedHeadersDemo() {}

    enum Result {
        ACCEPTED, BAD_FORMAT, BAD_AUTHORIZATION,
        BAD_CREDENTIAL, BAD_SIGNATURE, EXPIRED,
        FUTURE_TIMESTAMP, REPLAY, STORE_UNAVAILABLE
    }

    static final class StoreFailure extends Exception {
        StoreFailure(String reason) {
            super(reason);
        }
    }

    interface ReplayStore {
        boolean claimOnce(String key) throws StoreFailure;
    }

    // Single-JVM illustration only; no TTL/durability.
    static final class DemoReplayStore implements ReplayStore {
        private final Set<String> claimed =
                ConcurrentHashMap.newKeySet();

        @Override
        public boolean claimOnce(String key) {
            return claimed.add(key);
        }
    }

    // Snapshot record: header map and body unchanged after signing.
    public record WireRequest(
            String method,
            String rawTarget,
            Map<String, List<String>> headers,
            byte[] body) {

        public WireRequest {
            if (headers == null) {
                throw new IllegalArgumentException("Missing headers");
            }
            Map<String, List<String>> copy =
                    new LinkedHashMap<>();
            for (Map.Entry<String, List<String>> e
                    : headers.entrySet()) {
                if (e.getKey() == null || e.getValue() == null) {
                    throw new IllegalArgumentException("Null header");
                }
                copy.put(e.getKey(), List.copyOf(e.getValue()));
            }
            headers = Collections.unmodifiableMap(copy);
            body = body == null ? null : body.clone();
        }

        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    record AuthorizationParts(
            String credential, String signedHeaders,
            String signature) {}

    static Map<String, String> singleHeaders(WireRequest r) {
        Map<String, String> normalized = new LinkedHashMap<>();

        for (Map.Entry<String, List<String>> e
                : r.headers().entrySet()) {
            String sourceName = e.getKey();
            if (!sourceName.matches("[A-Za-z0-9-]{1,64}")) {
                throw new IllegalArgumentException(
                        "Invalid header name");
            }
            String name = sourceName.toLowerCase(Locale.ROOT);
            if (!name.equals("authorization")
                    && !SIGNED.contains(name)) {
                // This profile simulates only 6 headers.
                // Real servers allow other headers when safe.
                throw new IllegalArgumentException(
                        "Unsigned field not allowed");
            }
            if (e.getValue().size() != 1
                    || e.getValue().get(0) == null
                    || normalized.containsKey(name)) {
                throw new IllegalArgumentException(
                        "Duplicate or missing header value");
            }
            normalized.put(name, e.getValue().get(0));
        }
        return normalized;
    }

    static AuthorizationParts parseAuthorization(String value) {
        if (value == null) {
            throw new IllegalArgumentException("Missing Authorization");
        }
        Matcher matcher = AUTH.matcher(value);
        if (!matcher.matches()) {
            throw new IllegalArgumentException("Invalid Authorization");
        }
        return new AuthorizationParts(
                matcher.group(1), matcher.group(2), matcher.group(3));
    }

    // Printable ASCII only; trim/collapse ASCII SPACE.
    static String canonicalValue(String raw) {
        if (raw == null || raw.length() > 1024) {
            throw new IllegalArgumentException("Bad header value size");
        }
        StringBuilder canonical = new StringBuilder();
        boolean pendingSpace = false;

        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            if (c < 0x20 || c > 0x7E) {
                // Reject CR/LF, HTAB, DEL, and non-ASCII.
                throw new IllegalArgumentException(
                        "Unsupported header character");
            }
            if (c == ' ') {
                if (canonical.length() > 0) {
                    pendingSpace = true;
                }
                continue;
            }
            if (pendingSpace) {
                canonical.append(' ');
                pendingSpace = false;
            }
            canonical.append(c);
        }
        if (canonical.length() == 0) {
            throw new IllegalArgumentException("Blank header value");
        }
        return canonical.toString();
    }

    static boolean validNonce(String nonce) {
        if (nonce == null
                || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }
        try {
            byte[] raw = Base64.getUrlDecoder().decode(nonce);
            return raw.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(raw).equals(nonce);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    static byte[] canonicalBytes(
            WireRequest request, AuthorizationParts authorization)
            throws GeneralSecurityException {
        if (request == null
                || !METHOD.equals(request.method())
                || !TARGET.equals(request.rawTarget())
                || !CREDENTIAL.equals(authorization.credential())
                || !REQUIRED.equals(authorization.signedHeaders())
                || request.body() == null
                || request.body().length == 0
                || request.body().length > 1_048_576) {
            throw new IllegalArgumentException("Invalid signed fields");
        }

        Map<String, String> headers = singleHeaders(request);
        Map<String, String> values = new LinkedHashMap<>();
        for (String name : REQUIRED.split(";")) {
            String value = headers.get(name);
            if (value == null) {
                throw new IllegalArgumentException(
                        "Missing signed header: " + name);
            }
            values.put(name, canonicalValue(value));
        }

        if (!"application/json".equals(values.get("content-type"))
                || !HOST.equals(values.get("host"))
                || !values.get("x-idempotency-key")
                        .matches("[A-Za-z0-9._-]{1,80}")
                || !values.get("x-timestamp")
                        .matches("[1-9][0-9]{9,11}")
                || !validNonce(values.get("x-nonce"))) {
            throw new IllegalArgumentException(
                    "Invalid signed header semantics");
        }

        String bodyHashHex = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(request.body()));

        List<String> lines = new ArrayList<>();
        lines.add(PROFILE);
        lines.add(AUDIENCE);
        lines.add(authorization.credential());
        lines.add(request.method());
        lines.add(request.rawTarget());
        lines.add(authorization.signedHeaders());

        for (String name : REQUIRED.split(";")) {
            lines.add(name + ":" + values.get(name));
        }
        lines.add(bodyHashHex);

        return String.join("\n", lines)
                .getBytes(StandardCharsets.UTF_8);
    }

    static byte[] hmac(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(message);
    }

    static String newNonce(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    static String authorizationHeader(String signature) {
        return "HMAC-SHA256 Credential=\"" + CREDENTIAL
                + "\", SignedHeaders=\"" + REQUIRED
                + "\", Signature=\"" + signature + "\"";
    }

    static WireRequest signForDemo(
            byte[] secret, byte[] body, Clock clock,
            SecureRandom random, String idempotencyKey)
            throws GeneralSecurityException {
        Map<String, List<String>> headers = new LinkedHashMap<>();
        headers.put("Host", List.of(HOST));
        headers.put("Content-Type", List.of("application/json"));
        headers.put("X-Idempotency-Key", List.of(idempotencyKey));
        headers.put("X-Nonce", List.of(newNonce(random)));
        headers.put("X-Timestamp", List.of(
                Long.toString(clock.instant().getEpochSecond())));

        WireRequest draft = new WireRequest(
                METHOD, TARGET, headers, body);
        AuthorizationParts unsigned =
                new AuthorizationParts(CREDENTIAL, REQUIRED, "");

        String signature = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(hmac(
                        secret, canonicalBytes(draft, unsigned)));

        headers.put("Authorization",
                List.of(authorizationHeader(signature)));
        return new WireRequest(METHOD, TARGET, headers, body);
    }

    static Result verify(
            byte[] resolvedSecret, WireRequest request,
            Clock clock, ReplayStore store)
            throws GeneralSecurityException {
        if (resolvedSecret == null || resolvedSecret.length < 32
                || request == null || clock == null || store == null) {
            return Result.BAD_FORMAT;
        }

        final Map<String, String> headers;
        try {
            headers = singleHeaders(request);
        } catch (IllegalArgumentException badWireHeaders) {
            return Result.BAD_FORMAT;
        }

        final AuthorizationParts auth;
        try {
            auth = parseAuthorization(headers.get("authorization"));
        } catch (IllegalArgumentException badAuth) {
            return Result.BAD_AUTHORIZATION;
        }

        // Demo simulates resolver accepting only one Credential.
        // Production: resolve by client/key/audience/profile.
        if (!CREDENTIAL.equals(auth.credential())) {
            return Result.BAD_CREDENTIAL;
        }
        if (!REQUIRED.equals(auth.signedHeaders())) {
            return Result.BAD_AUTHORIZATION;
        }

        final byte[] provided;
        try {
            provided = Base64.getUrlDecoder().decode(
                    auth.signature());
        } catch (IllegalArgumentException invalidTag) {
            return Result.BAD_AUTHORIZATION;
        }
        if (provided.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(provided)
                        .equals(auth.signature())) {
            return Result.BAD_AUTHORIZATION;
        }

        final byte[] expected;
        try {
            expected = hmac(
                    resolvedSecret, canonicalBytes(request, auth));
        } catch (IllegalArgumentException invalidSignedFields) {
            return Result.BAD_FORMAT;
        }

        if (!MessageDigest.isEqual(expected, provided)) {
            return Result.BAD_SIGNATURE;
        }

        // Signed timestamp and nonce come from the exact signed headers.
        long signedAt = Long.parseLong(
                canonicalValue(headers.get("x-timestamp")));
        long now = clock.instant().getEpochSecond();

        long oldest;
        long newest;
        try {
            oldest = Math.subtractExact(now, PAST);
            newest = Math.addExact(now, FUTURE);
        } catch (ArithmeticException overflow) {
            return Result.BAD_FORMAT;
        }

        if (signedAt < oldest) {
            return Result.EXPIRED;
        }
        if (signedAt > newest) {
            return Result.FUTURE_TIMESTAMP;
        }

        String nonce = canonicalValue(headers.get("x-nonce"));
        String replayKey = "hmac-replay:v1:" + AUDIENCE
                + ":partner-01:" + nonce;
        try {
            return store.claimOnce(replayKey)
                    ? Result.ACCEPTED
                    : Result.REPLAY;
        } catch (StoreFailure unavailable) {
            return Result.STORE_UNAVAILABLE;
        }
    }

    static WireRequest replaceHeader(
            WireRequest source, String name, String value) {
        Map<String, List<String>> headers =
                new LinkedHashMap<>(source.headers());
        headers.put(name, List.of(value));
        return new WireRequest(
                source.method(), source.rawTarget(),
                headers, source.body());
    }

    static String header(WireRequest request, String name) {
        return singleHeaders(request).get(name);
    }

    public static void main(String[] args) throws Exception {
        SecureRandom rng = new SecureRandom();
        byte[] secret = new byte[32];
        rng.nextBytes(secret);

        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T02:00:00Z"),
                ZoneOffset.UTC);
        byte[] body = (
                "{\"transferId\":\"transfer-101\","
                + "\"amountMinorUnits\":100000}"
        ).getBytes(StandardCharsets.UTF_8);

        WireRequest first = signForDemo(
                secret, body, clock, rng, "transfer-101");
        DemoReplayStore store = new DemoReplayStore();

        System.out.println("First: "
                + verify(secret, first, clock, store));
        System.out.println("Exact replay: "
                + verify(secret, first, clock, store));

        // Alter signed idempotency key while keeping signature.
        WireRequest changedValue = replaceHeader(
                first, "X-Idempotency-Key", "transfer-102");
        System.out.println("Tampered signed value: "
                + verify(secret, changedValue, clock, store));

        // Alter SignedHeaders while keeping old tag.
        String oldAuth = header(first, "authorization");
        String changedList = oldAuth.replace(
                "SignedHeaders=\"" + REQUIRED + "\"",
                "SignedHeaders=\"content-type;host;x-nonce;x-timestamp\"");
        WireRequest missingField = replaceHeader(
                first, "Authorization", changedList);
        System.out.println("Removed required signed field: "
                + verify(secret, missingField, clock, store));

        // Header has two differently cased names with same meaning.
        Map<String, List<String>> duplicated =
                new LinkedHashMap<>(first.headers());
        duplicated.put("x-nonce",
                List.of(header(first, "x-nonce")));
        WireRequest duplicateNonce = new WireRequest(
                first.method(), first.rawTarget(),
                duplicated, first.body());
        System.out.println("Duplicate nonce header: "
                + verify(secret, duplicateNonce, clock, store));

        // Verify case-insensitive field name handling.
        Map<String, List<String>> recased =
                new LinkedHashMap<>(first.headers());
        String v = recased.remove("X-Idempotency-Key").get(0);
        recased.put("x-idempotency-key", List.of(v));
        WireRequest sameHeaderDifferentCase = new WireRequest(
                first.method(), first.rawTarget(),
                recased, first.body());
        System.out.println("Header name casing normalized: "
                + verify(secret, sameHeaderDifferentCase,
                        clock, new DemoReplayStore()));

        // Change Credential to key ID outside policy.
        String changedCredential = oldAuth.replace(
                "partner-01/key-2026-11",
                "partner-01/key-2026-10");
        WireRequest wrongKey = replaceHeader(
                first, "Authorization", changedCredential);
        System.out.println("Unrecognized key ID: "
                + verify(secret, wrongKey, clock, store));

        // Validly sign an expired timestamp.
        WireRequest expired = signForDemo(
                secret, body,
                Clock.offset(clock, Duration.ofSeconds(-301)),
                rng, "transfer-101");
        System.out.println("Expired but valid HMAC: "
                + verify(secret, expired, clock, store));

        WireRequest retry = signForDemo(
                secret, body, clock, rng, "transfer-101");
        System.out.println("Re-signed new attempt: "
                + verify(secret, retry, clock, store));

        ReplayStore unavailable = key -> {
            throw new StoreFailure("timeout");
        };
        WireRequest forFailure = signForDemo(
                secret, body, clock, rng, "transfer-101");
        System.out.println("Replay store unavailable: "
                + verify(secret, forFailure, clock, unavailable));
    }
}
```

Compile and run with JDK 17:

```bash
javac -encoding UTF-8 SignedHeadersDemo.java
java SignedHeadersDemo
```

Expected output for **verdicts** (nonce/signature values change on each run):

```text
First: ACCEPTED
Exact replay: REPLAY
Tampered signed value: BAD_SIGNATURE
Removed required signed field: BAD_AUTHORIZATION
Duplicate nonce header: BAD_FORMAT
Header name casing normalized: ACCEPTED
Unrecognized key ID: BAD_CREDENTIAL
Expired but valid HMAC: EXPIRED
Re-signed new attempt: ACCEPTED
Replay store unavailable: STORE_UNAVAILABLE
```

### 9.1 Why are these tests meaningful?

- Changing `X-Idempotency-Key` to another syntactically valid value alters canonical bytes → old MAC is rejected.
- Deleting `x-idempotency-key` from `SignedHeaders` does not just alter MAC; it **violates required-set policy**.
- `X-Nonce` and `x-nonce` do not create two distinct fields; the adapter must catch duplicates.
- Changing header name casing **does not** alter the canonical name, so the fresh request still authenticates (using a fresh store to avoid replay).
- Changing `Credential` hits key policy before MAC; the demo rejects unauthorized key IDs.
- An expired signed timestamp still has a valid HMAC yet is rejected by the time gate.
- Verbatim replay of a request has a valid MAC yet already-claimed nonce; re-signed retries pass anti-replay, after which business idempotency is still needed.
- An indeterminate replay store outcome must **fail closed**.

### 9.2 Assumptions of the demo code

This code cannot replace a full HTTP server:

1. `WireRequest` is simulated data; production requires compliant HTTP/1.1 and HTTP/2 adapters at the trust boundary.
2. The demo accepts **only five signed fields and one Authorization**; real servers must safely handle extra headers, framing, Host/:authority, and hop-by-hop semantics.
3. `DemoReplayStore` has no TTL, is not shared across instances, is not durable, and does not handle multi-region failover.
4. Credential and key ID are hardcoded; production needs a key resolver, rotation/revocation policies, and principal isolation.
5. The demo does not parse JSON/schemas, check duplicate JSON keys, or implement business authorization or an idempotency store.
6. The example canonicalizes ASCII spaces per profile; production must ensure handlers consume **the exact verified value**.
7. Signed requests containing sensitive data must not be sent over plaintext HTTP; TLS and safe secret management remain independent requirements.

## 10. When should SignedHeaders allow optional headers?

Some systems need to sign additional headers like `x-tenant-id`, `x-operation-mode`, `content-encoding`, or another business header on certain routes.

There are two intentional patterns:

### 10.1 Fixed signed set (easy to audit)

```text
Required == SignedHeaders
```

This is this lesson's policy. Every request under a signing profile must sign the exact header set, curbing arbitrary field selection and minimizing canonical variants.

Pros: simple, easy to create golden vectors, prevents header omission. Cons: endpoint changes may need a new profile if business fields change.

### 10.2 Required set + allowed optional set

```text
required = {content-type, host, x-nonce, x-timestamp}
optionalAllowed = {x-idempotency-key, x-tenant-id}

policy:
  required ⊆ signedHeaderNames
  signedHeaderNames ⊆ required ∪ optionalAllowed
  unsigned fields affecting behavior must be rejected or ignored
```

This approach is safe only when **per-endpoint semantics** explicitly specify which headers are mandatory. If `POST /transfers` needs an idempotency key, `x-idempotency-key` must be in the required set for that route, never merely optional.

The optional list must also be canonically sorted, unique, bounded in count/bytes, and **the entire list must be MAC-protected**.

### 10.3 Does changing the list require changing the profile?

Not every change to the optional set requires a new version if the profile already defines per-route syntax and policy, yet changing **how headers are parsed/normalized**, mandating a new header, or shifting trust boundaries **can break compatibility**. Analyze versioning, golden vectors, SDK rollout, and downgrades before deployment.

Never add fallbacks like “try the current list, if that fails try an old list” without an explicit policy and migration deadline; that raises the risk of header stripping or signature confusion.

## 11. SignedHeaders and anti-replay: timestamp + nonce must be signed

In this lesson, `x-timestamp` and `x-nonce` are required fields. They serve distinct roles:

- Signed timestamp bounds request age.
- Signed nonce identifies a single network attempt.
- The replay store uses the authenticated nonce to block reused requests.

### 11.1 Illustrative timestamp window

`X-Timestamp` is Unix epoch seconds, canonical decimal string:

```text
[1-9][0-9]{9,11}
```

The server accepts:

\[
now - 300 \le signedAt \le now + 60.
\]

If too old or too far in the future, the request must be rejected **even if the MAC is valid**. The `now` clock is the server's wall clock, not time claimed by the client or a proxy.

### 11.2 Nonce uniqueness and TTL

The nonce in this profile encodes 16 bytes generated by `SecureRandom` into 22-character unpadded Base64URL. Never use `Random` or timestamps as a nonce source because the profile requires unpredictability and negligible collision probability.

The server checks the nonce **after MAC and time pass**, via atomic insert-if-absent in a shared replay store.

Example:

```redis
SET hmac-replay:v1:payments-api-prod:partner-01:<nonce> 1 NX EX 420
```

With `PAST=300` seconds and `FUTURE=60` seconds, a request can be accepted earliest at `signedAt-60` and latest at `signedAt+300`: a maximum span of **360 seconds** from earliest acceptance. The `420` TTL in the example adds a 60-second margin, suitable only if the architecture has evaluated clock skew, TTL precision, and failure modes.

Redis `SET NX EX` is atomic on a single primary, yet is not automatically durable across failover with asynchronous replication or consistent across multiple primaries/regions. Sensitive operations must evaluate store consistency and separate transactions/idempotency.

### 11.3 Verification order

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant V as HMAC verifier
    participant R as Replay store
    participant B as Business handler
    C->>C: Select required SignedHeaders
    C->>C: Generate timestamp + nonce; canonical; HMAC
    C->>G: Authorization + signed headers + body
    G->>V: Forward at trust boundary
    V->>V: Parse Authorization, required headers, canonical
    V->>V: Resolve key, verify HMAC
    alt MAC mismatch / bad format
        V-->>C: Reject
    else Valid MAC
        V->>V: Check signed timestamp
        V->>R: Atomically claim signed nonce
        alt Duplicate nonce or store error
            V-->>C: Reject
        else Claim NEW
            V->>B: Authenticated principal + verified request
            B->>B: Authorization and idempotency
        end
    end
```

**Never claim the nonce before MAC:** an attacker can send bogus nonces to fill or lock out the replay store. If the store times out or the claim outcome is uncertain, never execute business logic (*fail closed*).

## 12. SignedHeaders and safe retries

When a signed request's response is lost, the client cannot tell whether the server processed it. Every new attempt requires:

- Method/target/body/idempotency key **unchanged** for the same operation.
- A fresh timestamp suited to send time; may match the same second on fast retries.
- A **fresh** nonce generated with CSPRNG.
- A **fresh** signature, since timestamp/nonce are inside SignedHeaders.
- Key ID may change if keys rotate, provided an active secret/key ID is used.
- The `SignedHeaders` list still conforms to the permitted profile.

```text
Attempt A:
  X-Timestamp=T1
  X-Nonce=N1
  X-Idempotency-Key=transfer-101
  Signature=M1

Attempt B:
  X-Timestamp=T2
  X-Nonce=N2  (fresh)
  X-Idempotency-Key=transfer-101  (preserved)
  Signature=M2  (recomputed from canonical bytes)
```

**Do not resend the exact old Authorization header and nonce** and call it a safe retry. If the server already claimed N1, the replay store rejects that request. A fresh attempt N2 can pass anti-replay, yet a business idempotency store must prevent transferring funds twice.

A business idempotency key **is not a nonce**; the same operation must hold the key steady while the nonce changes per attempt.

## 13. Testing proxies/gateways and trust boundaries

| Component / hop | Risk with SignedHeaders | Required test |
| --- | --- | --- |
| Java HTTP client | Auto-adds/modifies Content-Type or Host | Actual wire header values match canonical |
| Reverse proxy | Rewrites `Host` or path | Verifier at proper boundary; standardized authority mapping |
| HTTP/2 gateway | `:authority` ↔ `Host`; lowercase header names | Same canonical `host` field, no ambiguity |
| CDN | Auto-adds tracing/`Via` headers | Does not affect signed set; new fields do not govern security |
| Gateway retries | Resends same Authorization/nonce | Replay store rejects; retry policy sits at signer layer |
| Middleware | Merges duplicate `X-Nonce` | Rejects duplicates at hop where observable |
| JSON handler | Re-parses/re-serializes body | Digest matches exact payload raw body bytes used by handler |
| Compression | Decompresses gzip or alters Content-Encoding | Profile explicitly defines body bytes/encoding |
| Key resolver | Slow propagation during rotation | Consistent client/key/audience/profile policy |
| Multi-region | Unshared replay store, key state drift | Global uniqueness/failover per threat model |
| Backend authorization | Trusts unsigned `X-Tenant-Id` | Use principal/verified fields, never trust out-of-contract data |

### 13.1 Test even pure casing changes

HTTP/2 requests typically use lowercase field names. If a client signs `Content-Type` and the backend sees `content-type`, the canonical SignedHeaders list must remain identical. Yet if **both fields appear as duplicates**, reject rather than treating them as two distinct fields.

### 13.2 Host and X-Forwarded-Host are not synonymous

Never let external clients send:

```http
Host: payments.example.test
X-Forwarded-Host: other-tenant.example.test
```

where the verifier signs Host while the backend routes tenants via untrusted `X-Forwarded-Host`. The gateway must strip/recreate forwarded headers per trust policy, or the backend must ignore that data.

### 13.3 Wire ordering of signed headers may be changed by frameworks

**The appearance order of header lines on the wire need not match SignedHeaders order**. The canonicalizer must collect, validate, and order them according to the signed list, independent of the order sent by the HTTP library.

What must remain fixed is **the list of names and how each canonical header line is built**, not the physical header position inside the HTTP message.

## 14. Negative testing: catching header stripping and canonicalization bugs

| Test case | Input / action | Expected outcome |
| --- | --- | --- |
| All five required headers | Valid Authorization, matching MAC | Passes MAC; proceeds to time/nonce |
| Missing `x-nonce` in SignedHeaders | Shortened list | Policy reject |
| Missing `x-timestamp` | Incomplete list | Policy reject |
| Missing `x-idempotency-key` | Incomplete list | Policy reject |
| Reordered SignedHeaders | Same names, different order | Rejects non-canonical list |
| Uppercase header name in SignedHeaders | `Content-Type` | Rejects per lowercase grammar |
| Duplicate name in SignedHeaders | `host;host` | Rejects |
| Altered Content-Type value | `application/json` → `text/plain` | Rejects format/MAC |
| Altered idempotency key | Grammatically valid new string, old tag | BAD_SIGNATURE |
| Altered timestamp | Grammatically valid new timestamp, old tag | BAD_SIGNATURE |
| Altered nonce | Grammatically valid new nonce, old tag | BAD_SIGNATURE |
| Altered Host | Different host, old tag | Rejects validation/MAC |
| Changed header name casing | `X-Nonce` → `x-nonce` | Still yields identical canonical |
| Case-differing duplicate names | Both `X-Nonce` and `x-nonce` | Rejects duplicate |
| Comma-merged header | `X-Timestamp: t1,t2` | Rejects grammar |
| CRLF injection | Value contains `\r\nX-Role: admin` | Rejects control characters |
| Tab/Unicode in signed value | Outside printable ASCII profile | Rejects |
| Extra leading/trailing spaces | `"  transfer-101  "` | Canonical trims SP per policy; handler uses same value |
| Multiple internal spaces | Disallowed by field grammar | Rejects after canonicalization |
| Disallowed optional header | `X-Tenant-Id` affecting permissions | Rejects or ignores per policy; demo rejects |
| Altered Credential | Different key ID, old tag | Key policy rejects or MAC fails |
| `=` tag padding | Base64URL padding disallowed | Rejects |
| Hex tag instead of Base64URL | Wrong encoding | Rejects |
| JSON body reformatted | Different raw bytes, old tag | MAC mismatches |
| Expired timestamp with valid fresh HMAC | Client signed old time | Time gate rejects |
| Exact replay | Resending same Authorization/nonce | Replay store rejects |
| Re-signed retry | Fresh nonce/signature, same operation key | Passes anti-replay, business idempotency evaluates next |
| Store failure | Nonce claim times out | Fails closed |
| Host rewrite across proxy | Client/server canonical authority differs | MAC fails or rewrite handled per contract |
| HTTP/2 / HTTP/1.1 | `:authority`/`Host` mapped | Matches defined canonical semantics |
| Valid Authorization yet unauthorized tenant | Principal lacks resource permission | Business authorization denies |

### 14.1 Golden vectors must record bytes, not just text

```text
profile: hmac-signedheaders-v1
algorithm: HmacSHA256
test_secret_hex: <32-byte-test-key>
audience: payments-api-prod
credential: partner-01/key-2026-11
method: POST
raw_target: /v1/transfers?mode=commit
content_type: application/json
signed_headers: content-type;host;x-idempotency-key;x-nonce;x-timestamp
canonical_header_1: content-type:application/json
canonical_header_2: host:payments.example.test
canonical_header_3: x-idempotency-key:transfer-101
canonical_header_4: x-nonce:<fixed-22-char-base64url>
canonical_header_5: x-timestamp:<fixed-epoch-seconds>
raw_body_utf8_hex: <exact-json-bytes>
body_digest_hex: <64-lowercase-hex>
canonical_request_utf8_hex: <exact-bytes>
hmac_tag_hex: <64-lowercase-hex>
signature_base64url: <43-char-tag>
authorization_header: <exact-value>
```

`<...>` values are placeholders only, **not computed vectors**. When generating real test vectors, pick test-only fixed secret/nonce/timestamp, compute digests and tags with an independent implementation, cross-check between Java/Go/Node/Python, and test gateway transformations.

### 14.2 Negative tests must fail at the right layer

If modifying `X-Timestamp` while keeping the tag, the right verdict is **BAD_SIGNATURE** before concluding the timestamp expired (assuming valid format). To test the time window, you must **genuinely sign** a request bearing an old timestamp using the test secret.

If removing `x-nonce` from `SignedHeaders`, the outcome must be **BAD_AUTHORIZATION / POLICY_REJECTED**, never trying to compute a MAC over the incomplete set “to preserve compatibility”.

## 15. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Trusting client-selected `SignedHeaders` | Client with key omits mandatory fields | Required-set policy and sign the list itself |
| Signing values only, omitting names/list | Header confusion/stripping | Canonical name:value and SignedHeaders in MAC |
| Signing entire `Authorization` including Signature | Circular dependency | Bind only Credential + SignedHeaders, never Signature |
| Ordering headers by wire appearance | Client/server order diverges | Canonical sorted names |
| Lowercasing header values as well | Alters application content | Normalize names only; values per profile |
| Arbitrary Unicode whitespace normalization | Parser differential | Specific ASCII SP rule and reject controls |
| Allowing duplicate headers | Verifier/backend pick differently | Reject duplicates at ingress |
| Trusting `X-Forwarded-Host` from client | Host/tenant spoofing | Gateway strips/recreates and enforces trust boundary |
| Signing unstable hop-by-hop headers | MAC mismatches across proxies | Pick stable fields and adapter semantics |
| Dropping Host because gateway rewrites | Signature may apply to wrong authority | Resolve mapping/trust, sign appropriate audience/authority |
| Body digest not based on raw bytes | Signer/verifier/hash disagrees with handler | Use exact bytes per contract |
| Trying multiple keys/formats until MAC matches | Downgrade, key confusion | Resolve right key/profile policy |
| Unsigned timestamp/nonce | Editable to evade replay | Required SignedHeaders and time/nonce gate |
| Non-atomic or unshared replay store | Exact replay across other instances | Shared atomic claim + TTL/consistency |
| Unsigned idempotency key | Attacker alters business operation | Required header and business fingerprint |
| Valid MAC ⇒ authorized | Client accesses unauthorized tenant/resource | Independent authorization |

## 16. Code review checklist for SignedHeaders

When reviewing a Java/Spring/Servlet API implementation:

1. **Profile:** are scheme, version, audience, algorithm, and tag encoding/length tightly defined?
2. **Credential:** are client ID/key ID bound in the MAC and resolved via active policy?
3. **SignedHeaders:** are required and optional sets defined per endpoint?
4. **Header parser:** does it reject duplicate Authorization, signed headers, and differently cased duplicates?
5. **Names:** are they lowercased ASCII and ordinally sorted per contract?
6. **Values:** are canonical whitespace, CRLF rejection, encoding, and single-value semantics consistent with the backend?
7. **Authority:** how are Host/HTTP/2 :authority mapped at the gateway?
8. **Method/URI:** are raw target, percent-encoding, and query duplicates handled per contract?
9. **Body:** how are raw bytes/canonical JSON and Content-Encoding bound?
10. **MAC:** does it use `Mac.getInstance("HmacSHA256")` and compare tag bytes with `MessageDigest.isEqual`?
11. **Replay:** are timestamp and nonce signed, time window strict, nonce claim atomic, and behavior fail-closed?
12. **Rotation:** do key ID/version/algorithm policies prevent downgrades and preserve proper nonce scoping?
13. **Rights:** is a secret-holding client checked for action/tenant/resource before processing?
14. **Idempotency:** do retries use fresh nonces yet stable business keys, preventing duplicate side effects?
15. **Gateway:** have HTTP/1.1/HTTP/2, proxy rewrites, auto retries, forwarded headers, and request smuggling been tested?
16. **Observability:** are shared secrets, expected MACs, raw Authorization signatures, and sensitive bodies excluded from logs?
17. **Interoperability:** are concrete byte golden vectors and cross-language negative tests present?

**Review note:** Having the verifier succeed with a single SDK **does not prove** canonicalization survives proxies or blocks all header confusion. Negative testing is as important as happy-path testing.

## 17. Hands-on exercises

**Exercise 1 — Basic SignedHeaders:** Write canonical headers for an HTTP request with `Content-Type`, `Host`, `X-Timestamp`, `X-Nonce`, and `X-Idempotency-Key`. Sort lowercase names properly, format `name:value` lines, and add profile/audience/method/target/body digest.

**Exercise 2 — Header stripping:** Edit `SignedHeaders` to omit `x-nonce` while keeping the old tag. Prove a fixed-set verifier rejects at policy before claiming the nonce.

**Exercise 3 — Optional policy:** Design a profile for `POST /v1/transfers` requiring `x-tenant-id` and `GET /v1/status` needing fewer fields. Clarify route-specific required sets and prevent clients from arbitrarily dropping permission-affecting fields.

**Exercise 4 — Case-insensitive names:** Sign with `X-Timestamp` then send with `x-timestamp`. Why does the MAC remain valid? If both appear together, why must the request be rejected?

**Exercise 5 — Whitespace/CRLF:** Test `"  application/json  "`, tabs, CRLF, and non-ASCII. Compare canonical output under the profile and analyze consistency between server verifier and business handler.

**Exercise 6 — HTTP/2 :authority:** Design an adapter extracting `:authority` and mapping it to canonical `host`. Test conflicting Host/:authority and proxy rewrites to internal hostnames.

**Exercise 7 — HMAC binding:** Change `X-Idempotency-Key` or `Content-Type` post-signing while keeping the signature; explain why the tag mismatches or format is rejected.

**Exercise 8 — Key rotation:** Switch Credential to a revoked key ID or a new key while keeping the old tag; implement a policy-checking resolver and prove it never tries every secret or format to “rescue” the request.

**Exercise 9 — Replay:** Send a valid request twice and inspect the nonce store. On the second attempt, HMAC may still succeed yet must be rejected. Build a new attempt with a fresh nonce/tag and the same idempotency key to show the business layer handles retries cleanly.

**Exercise 10 — Canonical digest:** Sign raw JSON body bytes, then have a gateway reformat JSON or decompress before the verifier; identify what Content-Encoding/trust-boundary versioning is needed.

**Exercise 11 — Fuzz header parsing:** Generate inputs with duplicate Authorization, wrong ordering, unknown params, quote escaping, commas, newlines, and huge strings. Ensure the parser fails closed without unhandled exceptions or unbounded allocations.

**Exercise 12 — Cross-language vectors:** Write a signer in Java 17 and a verifier in another language; compare canonical hex bytes, SHA-256 digests, HMAC bytes, and Base64URL. Specifically test differing header name casing and wire field ordering.

## 18. Self-check questions

1. In the example, is `SignedHeaders` a separate HTTP header or a parameter inside `Authorization`?
2. Why is the entire `Authorization` containing `Signature` excluded from the canonical message?
3. Why must `Credential` and the `SignedHeaders` string itself be bound inside the MAC?
4. What happens if a server accepts an arbitrary client-chosen signed fields list without a required set?
5. Do differently cased HTTP header names create distinct fields?
6. Why must duplicated `X-Nonce` and `x-nonce` be rejected?
7. Should header names be lowercased, or values as well?
8. Why are `String.trim()` or `replaceAll("\\s+", " ")` insufficient for a signing contract?
9. Must `SignedHeaders` use the wire header order or canonical order?
10. How must `Host` in HTTP/1.1 and `:authority` in HTTP/2 be handled?
11. Under what conditions can an unsigned `X-Tenant-Id` be dangerous?
12. Why are method, raw URI target, and body hash signed even though they are not inside `SignedHeaders`?
13. Why must timestamp and nonce be required signed fields for anti-replay?
14. If the replay store times out while the MAC is valid, may it be skipped to run business logic?
15. When retrying the same operation, how do the nonce and idempotency key change?
16. Does rotating the key ID during a rotation window create a new client identity/operation?
17. Are a valid HMAC, fresh timestamp, and unused nonce enough to prove a client may modify another tenant's resource?
18. How do you test gateway rewrites without confusing a MAC error with a timestamp error?
19. Given `content-type;host;x-idempotency-key;x-nonce;x-timestamp`, which headers are added as `name:value` canonical lines?
20. Why does a single canonical signed header list help cross-language testing and prevent signature confusion?

**Takeaway:** `SignedHeaders` in `Authorization` is a **public contract declaring which HTTP fields are protected by HMAC**, not a license for clients to omit timestamp, nonce, authority, or critical business headers. The server must enforce a required-set policy, verify **the exact list** and each canonical `name:value` alongside Credential, method, URI, and body digest; reject duplicate/ambiguous headers; and control HTTP/2–gateway authority mapping. Even after the MAC matches, it must still verify the signed timestamp, atomically claim the nonce, enforce key policy, authorize against resource/tenant, and preserve retry idempotency.

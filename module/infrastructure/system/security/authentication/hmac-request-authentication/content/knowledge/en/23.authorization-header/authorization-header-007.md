# Version field

## 1. What is the Version field in the Authorization header for?

In an **HMAC HTTP request authentication** system, client and server must agree on the **signing contract**: HTTP method, URI, selected headers, body or body digest, canonicalization order, charset, HMAC computation, and signature representation. Changing even one rule can produce a different signature even when both parties use the same shared secret.

To upgrade the contract without guessing the version from the shape of the signature, an API can design a **Version field** inside the `Authorization` header. This lesson's example:

```http
POST /v1/invoices?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Timestamp: 1790000015
X-Nonce: ICEiIyQlJicoKSorLC0uLw
Authorization: HMAC Version=1,ClientId=merchant-42,KeyId=key-2026-b,Signature=r-ZKVheTUVfxxzhZAXd_SB4lPivFVGfg2rDLBfikUv8

{"invoiceId":"inv-809","amount":340000}
```

Here `Version=1` is a **parameter of an API-defined HMAC authentication scheme**, not a standard HTTP header named `Version`. It tells the verifier: “Read and verify this request under exact signing contract version 1.” It is **not** an access permission, key ID, API version number, or HTTP/1.1.

The **Version field** lesson sits in the *Authorization header* chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module scope is designing HMAC request authentication using a shared secret and a canonical request from method, URI, headers/body; verifying signatures, preventing replay with timestamp/nonce, managing key rotation, testing proxies/gateways, and distinguishing **authentication** from **authorization**.

Objectives:

- Explain the Version field as a **protocol selector**, not proof of authentication.
- Design `Authorization` syntax combining auth scheme, version, client/key ID, and tag **without creating parser ambiguity**.
- **Cryptographically bind the version** to the canonical request to prevent post-signing version swapping, cross-protocol confusion, and downgrades.
- Distinguish **authentication protocol version**, **API version**, **HTTP version**, **algorithm**, and **credential/key version**.
- Build decision tables for supported/unsupported versions, migration, deprecation, key policy, duplicate headers, and error responses.
- Program a Java 17 parser + verifier with **exactly one code path per version**, raw HMAC comparison, and timestamp/nonce protection.
- Test independent golden vectors, altering `Version` while keeping tag, gateways/proxies, HTTP/2/3, key rotation, and authorization.

**Rule number one:** never silently drop `Version` and “try v1 if v2 fails to match”. The version selector is **untrusted input until the MAC matches**, yet the version choice itself must be **included in the signed message**.

## 2. “Versions” that are easily confused

| Version kind | Example | What does it change? | Controlled by whom? |
| --- | --- | --- | --- |
| **HMAC auth protocol version** | `Version=1` | Canonical fields, format, algorithm policy, nonce and signature contract | Both sides per server contract |
| **HTTP protocol version** | HTTP/1.1, HTTP/2, HTTP/3 | Framing, transport/header field representation | HTTP stack, gateway |
| **API/resource version** | `/v1/invoices` | Endpoint and business schema | API router/product |
| **Key ID/key version** | `KeyId=key-2026-b` | Which shared secret record is used | Server credential store, client SDK |
| **Algorithm** | `HmacSHA256` | Cryptographic MAC primitive | Server/version policy |
| **Application/SDK version** | `client-sdk/4.2.0` | Client software release | SDK engineering team |

For example, a client using `POST /v1/invoices HTTP/2`, signed under `Authorization: HMAC Version=1,...` with `KeyId=key-2026-b`, is completely normal. There is no rule forcing all these numbers to match.

Specifically:

- `/v1/` in the URI is the **API version**; it does not implicitly select the HMAC algorithm.
- HTTP/2 typically presents **lowercase field names**; that does not mean auth protocol `Version=2`.
- `KeyId=key-2026-b` is the secret selector during rotation; **rotating secrets does not require changing the Version field**.
- `Version=1` does not mean `Algorithm=HmacSHA1`; never derive algorithms by slicing version strings or letting callers pick arbitrary JCA algorithms.
- The `Authorization` header name carries authentication data and **does not grant a user access to a resource**; business authorization is still required after verification.

### 2.1. Distinguishing scheme from version field

There are at least two conceptually valid designs:

```text
Approach A:  Authorization: HMAC Version=1,ClientId=...,KeyId=...,Signature=...
Approach B:  Authorization: HMAC-V1 Credential=...,Signature=...
```

This lesson chooses **Approach A** because its goal is studying the **Version field** itself. Never accept both A and B simultaneously on the same endpoint “for compatibility” without explicitly managed version/route migration.

`HMAC` is a custom auth scheme in the example; it is not a default standard syntax understood by every gateway/JDK. Parameter names and grammar are likewise defined by the **application contract**. Real APIs require official version documentation rather than guessing from arbitrary HTTP examples.

## 3. How does the Version field fit into HTTP Authorization structure?

### 3.1. Auth scheme and auth parameters

Shape of the header in `HTTP-HMAC-AUTHZ-V1`:

```text
Authorization: HMAC Version=1,ClientId=merchant-42,KeyId=key-2026-b,Signature=<43-char-Base64url>
               └─┬─┘ └──┬───┘ └──────┬────────┘ └──────┬───────┘ └──────┬────────────┘
                scheme   version   client selector    key selector       HMAC tag
```

In HTTP authentication, auth scheme and parameter **names** are matched case-insensitively per HTTP syntax; however, **values** `ClientId`, `KeyId`, and `Signature` in this contract are case-sensitive. For example, `merchant-42` and `Merchant-42` can be two distinct client IDs.

Breakdown:

| Component | Example | Meaning |
| --- | --- | --- |
| Header name | `Authorization` | HTTP credential carrier |
| Auth scheme | `HMAC` | Selects custom authentication family |
| Auth param `Version` | `1` | Selects V1 canonicalization / verification |
| `ClientId` | `merchant-42` | Selects tenant/client candidate (unauthenticated) |
| `KeyId` | `key-2026-b` | Selects secret version candidate |
| `Signature` | `r-ZKV...Uv8` | Encoded HMAC-SHA256 tag to verify |

**Never send the shared secret in Authorization.** The header holds only selectors and the output MAC. The secret stays in the server-side credential store and the client's secure provisioning system.

### 3.2. Lab contract picks one canonical wire form

For reproducible tests, this lesson pins an **unquoted form** and **fixed parameter order**:

```text
HMAC Version=<version>,ClientId=<clientId>,KeyId=<keyId>,Signature=<tag>
```

Details:

1. Exactly **one** `Authorization` field occurrence; detect duplicates at HTTP parser/ingress before merging.
2. Auth scheme `HMAC` and auth-param names `Version`, `ClientId`, `KeyId`, `Signature` are case-insensitive per HTTP. SDK serializers use the illustrated casing; verifiers may accept casing variants of **names**.
3. **Exactly one** ASCII space separates scheme and the first parameter; commas separate parameters **with no surrounding whitespace**. This is a **strict subset** of HTTP auth-param syntax so the lab avoids a general quoted-string parser.
4. **Exactly four parameters in this order**. Never add/omit parameters, repeat Version, repeat Signature, repeat KeyId, or ignore unknown params.
5. `Version` has canonical decimal form `[1-9][0-9]{0,3}`. **V1 supports only `1`**. `01`, `1.0`, `v1`, and `+1` are rejected for bad grammar; `2` is grammatically valid yet **unsupported**.
6. `ClientId` and `KeyId` match `[A-Za-z0-9._-]{1,64}`; values must never be arbitrarily lowercased, trimmed, or Unicode-normalized.
7. `Signature` matches `[A-Za-z0-9_-]{43}` and must decode to **32 raw bytes** then Base64url re-encode unpadded to reject noncanonical aliases.
8. No `=` padding, `+`, `/`, quoted-strings, escape sequences, CR/LF, internal SP/HTAB, or commas inside values in the V1 protocol.
9. The HTTP parser handles standard syntactic OWS at header edges properly. The verifier never calls `trim()` to mask header injection or turn invalid input into valid input.
10. For valid requests, client and server use one **semantic** parameter representation rather than signing raw Authorization text containing `Signature`.

**This is not a universal Authorization parser.** HTTP syntax for auth-params can be broader (e.g., whitespace around delimiters or quoted-strings). If a product supports broader syntax, it needs a fully grammar-compliant parser handling duplicates/quoted commas/escaping and signing an explicitly canonicalized representation. Never claim all valid HTTP Authorization headers match the lab subset.

### 3.3. Why is `String.split(",")` error-prone?

If a protocol permits quoted-strings:

```http
Authorization: HMAC Version="1",ClientId="merchant,west",KeyId="a",Signature="..."
```

the comma inside quotes is **not** a parameter delimiter. A parser using `split(",")` misparses it. A repeated field like:

```http
Authorization: HMAC Version=1,Version=2,ClientId=merchant-42,KeyId=key-2026-b,Signature=...
```

can make a gateway pick `Version=1` while a service picks `Version=2` if two parsers differ. V1 **rejects both inputs outright** as outside the canonical subset.

**Lab solution:** use a tightly anchored regex for the exact wire grammar, validating all fields and formats. **Production solution for broader grammar:** a stateful auth-param parser tested for duplicates/quotes/OWS/escaping and cross-component parity. Never “just add another split” to support complex cases.

## 4. Version is an untrusted selector; it must be signed and policy-enforced

### 4.1. Why is merely inspecting the Version field insufficient?

An attacker can alter:

```text
Authorization: HMAC Version=2,ClientId=...,KeyId=...,Signature=...
                                      ↓ change version
Authorization: HMAC Version=1,ClientId=...,KeyId=...,Signature=...
```

If the server uses the same canonical input and only varies checks by `Version`, flipping one digit outside the MAC could make the verifier **skip fields required by v2**, apply a weaker timestamp window, or omit nonces. That is **downgrade/cross-protocol confusion**, even when the original HMAC tag was validly produced under another code path.

Version must be **cryptographically bound** to the signed data, typically via **domain separation** in the string-to-sign:

```text
HTTP-HMAC-AUTHZ-V1
auth-version:1
...
```

The client signs these exact bytes; the server recomputes strictly under the V1 contract. Never “try v2 then fall back to v1”, omit version from input, or accept signatures computed under a different contract.

### 4.2. Two layers of version binding

This lesson's contract uses **both**:

1. **Version-specific domain prefix**: line one `HTTP-HMAC-AUTHZ-V1` separates V1 from V2, signed URLs, or other tokens/callbacks.
2. **Canonicalized version field**: line `auth-version:1` binds the exact `Version` value parsed from Authorization.

Consequently, changing `Version=1` to `Version=2` cannot pass a V1 verifier merely because method/URI/body match. A V2 verifier, if present, must have its **own independently reviewed prefix and signed-field rules per v2 design**.

**Do not feed the entire raw `Authorization` into HMAC input**, because it contains `Signature` (the very output being computed), creating a circular dependency. Include only the **auth-params needing protection** in canonical input alongside fixed protocol context.

### 4.3. Preventing confusion across endpoints and purposes

A domain prefix separates protocol versions; it **does not protect endpoints/resources** if the canonical request omits method/URI/body. V1 signs all of:

- Exact method `POST`.
- Raw path `/v1/invoices` and raw query `currency=VND` per contract.
- Trusted external authority `api.example.test`.
- `content-type`, `x-timestamp`, and `x-nonce`.
- `ClientId` and `KeyId` from Authorization, each acting solely as a pre-verification selector.
- SHA-256 digest of exact body bytes, lowercase hex-encoded.

For multi-tenant applications or sensitive operations, other values influencing routing/authorization (account ID, action, role-like metadata) **must also be signed or come from a trusted security context**, not merely relying on a generic signature.

## 5. How does the Version field relate to algorithms and key rotation?

### 5.1. Version dictates the algorithm; clients never pick arbitrarily

This lesson's V1:

```text
Version field: 1
HMAC algorithm: HmacSHA256 (JCA)
MAC tag: full 32 bytes
Signature encoding: Base64url without padding
Encoded length: exactly 43 ASCII characters
Time window: past 300s, future 30s
Nonce: 16 random raw bytes -> Base64url 22 chars
```

Do not offer `Algorithm=HmacSHA1` as a free choice in Authorization. If one day migrating to another algorithm/canonicalization, define a new version and appropriate credential/endpoint policies.

If the server lets callers send `Algorithm`, an attacker can swap in a weak/incompatible primitive, creating **algorithm confusion or downgrade**. Algorithm policy must come from the **approved version** and trusted credential store; never call `Mac.getInstance(userProvidedAlgorithm)` uncontrolled.

### 5.2. Key ID differs from Version field

For example, client `merchant-42` has:

```text
(environment, clientId, keyId)                 key status
(prod, merchant-42, key-2026-a)               ACTIVE (migration)
(prod, merchant-42, key-2026-b)               ACTIVE
(prod, merchant-42, key-2025-revoked)         REVOKED
```

All may use **Version=1** if policy permits. The client rotates `KeyId` and secret during rotation without needing to change `Version`. Conversely, if a V1 credential is revoked, a mathematically valid tag must still be **rejected**.

If a new version is enabled only for specific credentials or scopes, the server must check **allowedVersions** in the credential record and endpoint policy. Never let any V1 key ID automatically enable V2 merely because the header claims `Version=2`.

### 5.3. When V1 and V2 are accepted concurrently

A migration can include a phase:

```text
Parser: accepts syntax Version=1 or Version=2
Dispatch:
  V1 -> V1 verifier, ONLY if route/key policy still allows V1
  V2 -> V2 verifier, ONLY if route/key policy allows V2
  others -> reject

Never:
  try V2; if mismatch -> try V1
  treat missing Version as 1
  accept V1 on an endpoint marked V2_ONLY
  decode tag using every algorithm until one matches
```

For sensitive actions, upgrade plans generally require a **deadline and minimum allowed version** per client/endpoint. Both versions may coexist briefly, yet a weak V1 path must not remain open indefinitely. Upgrades need metrics broken down by verified version, cross-SDK testing, and controlled V1 retirement.

## 6. Golden vector HTTP-HMAC-AUTHZ-V1

This lesson chooses a **self-contained illustrative contract**, without assuming it represents any specific product's standard HMAC protocol.

### 6.1. Request fixture and canonicalization rules

```http
POST /v1/invoices?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Timestamp: 1790000015
X-Nonce: ICEiIyQlJicoKSorLC0uLw
Authorization: HMAC Version=1,ClientId=merchant-42,KeyId=key-2026-b,Signature=r-ZKVheTUVfxxzhZAXd_SB4lPivFVGfg2rDLBfikUv8

{"invoiceId":"inv-809","amount":340000}
```

Fixture specifications:

- Method, raw path/query, and trusted authority are exact components processed by gateway/server, without out-of-contract path/query normalization.
- Body is the exact UTF-8 bytes of the JSON string above **with no trailing LF**; SHA-256 digest is lowercase hex-encoded.
- `X-Timestamp` is canonical epoch seconds `[1-9][0-9]{0,18}`; `X-Nonce` is a 16-byte raw nonce encoded as 22-char unpadded Base64url.
- `Version=1` is confirmed by the parser; `ClientId` and `KeyId` are looked up in the trusted credential store. Even though in Authorization, these values **are not yet treated as identity** before HMAC matches.
- HMAC input has **12 lines**, joined by LF byte `0x0A`, UTF-8, **no trailing LF**.
- `Signature` is **excluded** from canonical input; it is strict-decoded to 32 bytes and compared with the server-computed HMAC.

### 6.2. Exact 12-line canonical request

```text
HTTP-HMAC-AUTHZ-V1
auth-version:1
POST
/v1/invoices
currency=VND
authority:api.example.test
content-type:application/json
client-id:merchant-42
key-id:key-2026-b
x-timestamp:1790000015
x-nonce:ICEiIyQlJicoKSorLC0uLw
11d314083dd177285e7ec09a39e07825a7305e92ca860df2b1b0b12548854e2d
```

Line 12 is `SHA-256(body)`, not HMAC of the body. The full string-to-sign is **280 UTF-8 bytes**. Never turn LF into CRLF, append blank lines, re-sort lines, or change casing of `ClientId`/`KeyId` values.

### 6.3. Independently computed expected bytes

**Public** test secret — strictly never use in production:

```text
Test secret (32 raw bytes, hex):
000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f

Nonce raw bytes, hex:
202122232425262728292a2b2c2d2e2f

Nonce encoded Base64url no padding (22 chars):
ICEiIyQlJicoKSorLC0uLw

Exact body:
{"invoiceId":"inv-809","amount":340000}
Exact body UTF-8 byte count: 39

SHA-256(body) lowercase hex:
11d314083dd177285e7ec09a39e07825a7305e92ca860df2b1b0b12548854e2d

Canonical input: 12 lines, 280 UTF-8 bytes

HMAC-SHA256 raw tag lowercase hex (32 bytes):
afe64a5617935157f1c7385901777f481e253e2bc55467e0dab0cb05f8a452ff

Encoded signature Base64url no padding (43 chars):
r-ZKVheTUVfxxzhZAXd_SB4lPivFVGfg2rDLBfikUv8
```

A test server clock fixture can be set to `now=1790000000` (2026-09-21 14:13:20 UTC), `signedTs=1790000015` (+15 seconds). The V1 window allows 300s past and 30s future, so **the timestamp can pass the clock test**, subject to HMAC, active credential, nonce, and authorization. Never reuse this fixed timestamp for real requests on another day.

**4 required assertions:**

1. Exact body hash matches the published digest.
2. String-to-sign has **12 lines / 280 bytes**, LF bytes between lines, no trailing LF.
3. HMAC-SHA256 with the test key matches the raw tag hex.
4. Unpadded Base64url of the tag matches `r-ZKVheTUVfxxzhZAXd_SB4lPivFVGfg2rDLBfikUv8` exactly.

A test calling `sign()` and `verify()` from the same class can pass even if both **forgot to sign the Version field**. Independent golden vectors and tampering tests are mandatory.

## 7. Handling supported, unsupported versions, and error responses

### 7.1. Decision table

| Scenario | Decision |
| --- | --- |
| `HMAC Version=1`, valid header/credential, valid HMAC/time/nonce | Authentication may succeed; authorization still required |
| Missing `Authorization` | Missing credential; reject authn |
| Authorization appears **twice** | Reject at ingress before coalescing |
| `Authorization: Basic ...` | Different scheme, must not enter HMAC V1 verifier |
| `HMAC` missing `Version` | Reject; never default to V1 |
| `Version=01`, `Version=v1`, or `Version=1.0` | Malformed, reject |
| `Version=2` valid schema yet system only supports V1 | **Unsupported version**; reject, no fallback |
| `Version=9999` not enabled | Reject; no auto-negotiation |
| Two `Version` params in one Authorization | Reject duplicate, pick neither first nor last |
| Unknown param or wrong order in V1 subset | Reject per V1 grammar |
| `ClientId` / `KeyId` changed post-signing | Credential miss or HMAC mismatch |
| `Version` changed post-signing | Old tag cannot verify under another version |
| Supported version yet `REVOKED` key | Authn reject even though MAC may match |
| Valid MAC yet invalid timestamp/nonce | Authn/freshness reject |
| Valid MAC yet lacks invoice permission | Authorization deny, typically `403` |
| Credential store/JCA/nonce store failure | Fail-closed, classify infrastructure error |

### 7.2. Should supported versions be returned to the client?

For an unsupported `Version=2` request, the server may record an internal metric/log `UNSUPPORTED_AUTH_VERSION`. Externally, response bodies must avoid leaking sensitive details about key IDs, tenants, credential states, or weak downgrade paths. An API can return `401 Unauthorized` for invalid credentials with a custom scheme `WWW-Authenticate` challenge if defined; malformed HTTP syntax may be `400`. Do not mechanically return `426 Upgrade Required` — it is meant for transport protocol upgrades, not necessarily suitable for HMAC auth versions.

**Absolute secrecy of all version names is unnecessary.** Publishing versions in SDK docs is normal. What to avoid is **auto-negotiating down to a weaker version on error** or returning credential owner/key state details to unauthenticated callers.

### 7.3. Do not let version errors become a timing/format oracle

Different errors can produce distinct response shapes, latencies, `WWW-Authenticate` headers, or bodies. A `Version=999` request may reject early, whereas `Version=1` with a bad key goes through lookup and HMAC; that is a path difference. Never claim the entire endpoint is constant-time solely because MAC comparison uses `MessageDigest.isEqual`.

Practical measures: input size limits, rate limiting, uniform public error responses for sensitive credential categories, no key-existence leaks, sensible internal metrics, and timing analysis per threat model. **Do not run dummy HMACs for every malformed Authorization header** if doing so widens DoS exposure.

## 8. Java 17: safely reading Authorization and the Version field

The Java 17 example below focuses on **a single protocol version** with fixed wire grammar. Every signed component can be inspected and tested; `Version` may select **V1 only**.

Responsibility layers:

1. **HTTP adapter/ingress** must parse framing, enforce size limits, and preserve every header occurrence before merging.
2. **Version parser** checks auth scheme, exact parameter count/names/order, and version schema; no fallback.
3. **Credential lookup** uses only `(environment, clientId, keyId)`; the actual secret is server-managed.
4. **MAC verifier** builds the V1 canonical request containing `auth-version:1`, computes HMAC-SHA256, and compares raw tag bytes.
5. **Replay/freshness** checks epoch seconds and atomically claims the nonce after valid MAC.
6. **Authorization** lives **outside the verifier class**, using the verified principal and resource/action permissions.

The illustrative code assumes a single route and single content type so it stays focused on the Version field; it is not a comprehensive HTTP parser/canonicalizer.

### 8.1. `AuthorizationVersionVerifierV1` class

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class AuthorizationVersionVerifierV1 {
    private static final String CONTEXT = "HTTP-HMAC-AUTHZ-V1";
    private static final String HMAC_ALGORITHM = "HmacSHA256";
    private static final long PAST_SECONDS = 300;
    private static final long FUTURE_SECONDS = 30;
    private static final long NONCE_MARGIN_SECONDS = 60;

    // LAB contract: fixed order, exactly 1 SP after scheme,
    // no quoted strings / internal OWS, 4 auth params.
    // Only scheme/param name casing is treated as equivalent.
    // Group values are preserved as-is, NEVER lowercased.
    private static final Pattern AUTH = Pattern.compile(
        "^HMAC Version=([1-9][0-9]{0,3}),"
      + "ClientId=([A-Za-z0-9._-]{1,64}),"
      + "KeyId=([A-Za-z0-9._-]{1,64}),"
      + "Signature=([A-Za-z0-9_-]{43})$",
        Pattern.CASE_INSENSITIVE
    );

    private static final List<String> REQUIRED = List.of(
        "authorization", "content-type", "x-timestamp", "x-nonce"
    );

    public record Header(String name, String value) {}

    public record Request(
        String method, String rawPath, String rawQuery,
        String trustedAuthority,
        List<Header> headerOccurrences,
        byte[] exactBodyBytes
    ) {}

    public record AuthParams(
        String version, String clientId,
        String keyId, String signature
    ) {}

    public record Parsed(
        String contentType, String timestamp,
        String nonce, AuthParams authorization
    ) {}

    public record Credential(
        String ownerClientId, String keyId, String algorithm,
        boolean active, long notBefore, long expiresAt,
        byte[] secret
    ) {}

    public record VerifiedPrincipal(
        String clientId, String protocolVersion
    ) {}

    public interface CredentialStore {
        Optional<Credential> find(
            String environment, String clientId, String keyId);
    }

    public interface NonceStore {
        // Implementation MUST be atomic/shared across replicas.
        // Timeout/unknown outcome is a failure, never fail-open.
        boolean claim(
            String environment, String verifiedClientId,
            byte[] rawNonce, long expiresAtEpochSeconds);
    }

    private AuthorizationVersionVerifierV1() {}

    private static String lowerHttpToken(String name) {
        if (name == null || name.isEmpty() || name.length() > 128) {
            throw new IllegalArgumentException("Bad HTTP field name");
        }
        String punctuation = "!#$%&'*+-.^_`|~";
        StringBuilder result = new StringBuilder(name.length());
        for (int i = 0; i < name.length(); i++) {
            char c = name.charAt(i);
            boolean upper = c >= 'A' && c <= 'Z';
            boolean lower = c >= 'a' && c <= 'z';
            boolean digit = c >= '0' && c <= '9';
            if (!upper && !lower && !digit
                    && punctuation.indexOf(c) < 0) {
                throw new IllegalArgumentException("Invalid HTTP token");
            }
            result.append(upper ? (char) (c + 32) : c);
        }
        return result.toString();
    }

    // Input must be occurrences supplied by HTTP parser/ingress.
    // A pre-coalesced Map CANNOT detect duplicates.
    public static Parsed parse(Request request) {
        if (request == null
                || request.headerOccurrences() == null
                || request.headerOccurrences().size() > 100
                || request.exactBodyBytes() == null
                || request.exactBodyBytes().length > 1_048_576) {
            throw new IllegalArgumentException("Invalid request size");
        }

        Map<String, String> values = new HashMap<>();
        for (Header header : request.headerOccurrences()) {
            if (header == null) {
                throw new IllegalArgumentException("Null header occurrence");
            }
            String name = lowerHttpToken(header.name());
            if (!REQUIRED.contains(name)) continue;

            String value = header.value();
            if (value == null || value.isEmpty()
                    || value.length() > 512) {
                throw new IllegalArgumentException("Invalid signed header");
            }

            // Authorization needs exact 1 SP between scheme and params.
            // Remaining signed fields may not have SP/HTAB/CR/LF.
            int min = "authorization".equals(name) ? 0x20 : 0x21;
            for (int i = 0; i < value.length(); i++) {
                char c = value.charAt(i);
                if (c < min || c > 0x7e) {
                    throw new IllegalArgumentException(
                        "Non-ASCII or control char in signed header");
                }
            }
            if (values.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                    "Duplicate signed header: " + name);
            }
        }

        for (String required : REQUIRED) {
            if (!values.containsKey(required)) {
                throw new IllegalArgumentException(
                    "Missing signed header: " + required);
            }
        }

        String contentType = values.get("content-type");
        String timestamp = values.get("x-timestamp");
        String nonce = values.get("x-nonce");
        if (!"application/json".equals(contentType)
                || !timestamp.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Bad content type/time");
        }
        try {
            Long.parseLong(timestamp);
        } catch (NumberFormatException invalid) {
            throw new IllegalArgumentException(
                "Timestamp outside signed long", invalid);
        }
        strictDecode(nonce, 22, 16, "nonce");

        Matcher match = AUTH.matcher(values.get("authorization"));
        if (!match.matches()) {
            throw new IllegalArgumentException(
                "Authorization grammar not canonical");
        }

        // Version=2 is grammatically valid, yet NOT enabled in V1.
        // Reject rather than trying V1 with caller's tag.
        AuthParams auth = new AuthParams(
            match.group(1), match.group(2),
            match.group(3), match.group(4)
        );
        strictDecode(auth.signature(), 43, 32, "signature");
        return new Parsed(contentType, timestamp, nonce, auth);
    }

    public static byte[] strictDecode(
            String encoded, int encodedLength,
            int rawLength, String field) {
        if (encoded == null
                || encoded.length() != encodedLength
                || !encoded.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException(
                "Invalid " + field + " format");
        }
        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException(
                "Malformed " + field, invalid);
        }
        String canonical =
            Base64.getUrlEncoder().withoutPadding()
                .encodeToString(raw);
        if (raw.length != rawLength
                || !canonical.equals(encoded)) {
            throw new IllegalArgumentException(
                "Noncanonical " + field + " encoding");
        }
        return raw;
    }

    private static void validateRoute(Request request) {
        if (!"POST".equals(request.method())
                || !"/v1/invoices".equals(request.rawPath())
                || !"currency=VND".equals(request.rawQuery())
                || !"api.example.test".equals(
                    request.trustedAuthority())) {
            throw new IllegalArgumentException(
                "Unsupported method/path/query/authority");
        }
    }

    public static byte[] canonicalBytes(Request request, Parsed p)
            throws GeneralSecurityException {
        validateRoute(request);
        if (!"1".equals(p.authorization().version())) {
            throw new IllegalArgumentException(
                "Unsupported authentication version");
        }
        String bodyHash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256")
                .digest(request.exactBodyBytes())
        );

        // Version both picks the right verifier and enters MAC input.
        String canonical = String.join("\n",
            CONTEXT,
            "auth-version:" + p.authorization().version(),
            request.method(),
            request.rawPath(),
            request.rawQuery(),
            "authority:" + request.trustedAuthority(),
            "content-type:" + p.contentType(),
            "client-id:" + p.authorization().clientId(),
            "key-id:" + p.authorization().keyId(),
            "x-timestamp:" + p.timestamp(),
            "x-nonce:" + p.nonce(),
            bodyHash
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeHmac(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException(
                "Server credential secret missing or weak");
        }
        // Mac must not be shared as a singleton across threads.
        Mac mac = Mac.getInstance(HMAC_ALGORITHM);
        mac.init(new SecretKeySpec(secret, HMAC_ALGORITHM));
        return mac.doFinal(canonical);
    }

    // Lab only; real signer must manage secret/key rotation separately.
    public static String signForTest(
            Request request, byte[] secret)
            throws GeneralSecurityException {
        Parsed p = parse(request);
        byte[] tag = computeHmac(
            secret, canonicalBytes(request, p));
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(tag);
    }

    public static Optional<VerifiedPrincipal> verify(
            Request request,
            String environment,
            CredentialStore credentials,
            NonceStore nonceStore,
            Clock trustedClock
    ) throws GeneralSecurityException {
        Parsed p = parse(request);
        AuthParams auth = p.authorization();

        // Version is a selector, not proof of authentication.
        // V2 though syntactically valid MUST NOT fall back to V1.
        if (!"1".equals(auth.version())) {
            return Optional.empty();
        }

        byte[] received = strictDecode(
            auth.signature(), 43, 32, "signature");
        byte[] canonical = canonicalBytes(request, p);

        Optional<Credential> found = credentials.find(
            environment, auth.clientId(), auth.keyId());
        if (found.isEmpty()) return Optional.empty();

        Credential c = found.get();
        long now = trustedClock.instant().getEpochSecond();
        if (!c.active()
                || !auth.clientId().equals(c.ownerClientId())
                || !auth.keyId().equals(c.keyId())
                || !"HmacSHA256".equals(c.algorithm())
                || now < c.notBefore()
                || now >= c.expiresAt()) {
            return Optional.empty();
        }

        byte[] expected = computeHmac(c.secret(), canonical);
        if (!MessageDigest.isEqual(expected, received)) {
            return Optional.empty();
        }

        long ts = Long.parseLong(p.timestamp());
        final long oldest, newest, nonceExpiry;
        try {
            oldest = Math.subtractExact(now, PAST_SECONDS);
            newest = Math.addExact(now, FUTURE_SECONDS);
            nonceExpiry = Math.addExact(
                ts, PAST_SECONDS + NONCE_MARGIN_SECONDS);
        } catch (ArithmeticException overflow) {
            throw new IllegalStateException(
                "Cannot evaluate trusted freshness window", overflow);
        }

        if (ts < oldest || ts > newest) return Optional.empty();

        byte[] nonce = strictDecode(p.nonce(), 22, 16, "nonce");
        if (!nonceStore.claim(
                environment, c.ownerClientId(), nonce, nonceExpiry)) {
            return Optional.empty();
        }

        // Principal comes from stored credential, NOT from caller-claimed
        // Version/ClientId; authorization runs in the business layer.
        return Optional.of(
            new VerifiedPrincipal(c.ownerClientId(), "1"));
    }
}
```

### 8.2. What belongs to the example vs. what is mandatory in production?

The illustrative class clarifies **trust boundary limits**:

- `Request.headerOccurrences` must be built after the HTTP parser bounds header count/size and preserves occurrences; a `Map<String,String>` already merged by a gateway cannot prove absence of duplicates.
- The parser accepts only **one canonical subset** of HTTP auth-params; to support standard optional whitespace or quoted-strings, a general parser and separate test suite are needed. Never add `split(",")` to “support more”.
- `Pattern.CASE_INSENSITIVE` applies to **scheme/param names**, while captured client/key IDs and tags **keep their casing unchanged**. Wire value `Version=01` is rejected; `Version=2` parses yet is **unsupported**.
- `canonicalBytes` does not cover general URI and query canonicalization; production must standardize percent-encoding, duplicate query parameters, post-proxy authority, and body content coding.
- `CredentialStore.find` must scope by environment/client/key ID from a trusted store, checking owner, status, not-before, expiry, revocation, and allowed versions policy. A record with just `active` is simplified.
- `NonceStore.claim` is only an interface. Real implementations must be **atomic**, shared across replicas, with TTL up to `signedTs+pastTolerance+margin` and fail-closed on unknown outcomes.
- `verify` rejects bad versions/credentials/MACs/replays yet performs no **authorization**. The service must verify scope, owner/resource, action, and business limits.
- KMS, credential store, nonce backend, or `Mac.getInstance`/`mac.init` failures are verification infrastructure errors and must never be caught to fabricate a principal.

**Never copy the class verbatim as a production filter** without adding a real HTTP parser, key rotation policy, durable replay store, and error protocol. It illustrates the **byte-level path of the Version field** for study and testing.

## 9. Java 17: golden vector and version tampering tests

Below is a test harness using a fixed clock. It proves:

1. Canonical string with Version=1 is exactly **280 bytes** and its HMAC tag matches the independent golden vector.
2. `Authorization: HMAC Version=2` is not verified under V1 even while the v1 tag is present.
3. `Version=01`, missing Version, or duplicate Version is rejected by the parser.
4. The same authenticated request claims its nonce **once**; resending is a replay.
5. Changing method/nonce/key ID without re-signing is rejected.

### 9.1. `AuthorizationVersionChecksV1` class

```java
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public final class AuthorizationVersionChecksV1 {
    private static final String GOLDEN =
        "r-ZKVheTUVfxxzhZAXd_SB4lPivFVGfg2rDLBfikUv8";
    private static final String RAW_TAG_HEX =
        "afe64a5617935157f1c7385901777f48"
      + "1e253e2bc55467e0dab0cb05f8a452ff";

    private static final Clock FIXED_CLOCK = Clock.fixed(
        Instant.ofEpochSecond(1790000000L), ZoneOffset.UTC
    );

    private static byte[] testKey() {
        return HexFormat.of().parseHex(
            "000102030405060708090a0b0c0d0e0f"
          + "101112131415161718191a1b1c1d1e1f");
    }

    private static String authorization(String version, String tag) {
        return "HMAC Version=" + version
            + ",ClientId=merchant-42"
            + ",KeyId=key-2026-b"
            + ",Signature=" + tag;
    }

    private static AuthorizationVersionVerifierV1.Request request(
            String authValue) {
        return new AuthorizationVersionVerifierV1.Request(
            "POST", "/v1/invoices", "currency=VND",
            "api.example.test",
            List.of(
                new AuthorizationVersionVerifierV1.Header(
                    "Content-Type", "application/json"),
                new AuthorizationVersionVerifierV1.Header(
                    "X-Timestamp", "1790000015"),
                new AuthorizationVersionVerifierV1.Header(
                    "X-Nonce", "ICEiIyQlJicoKSorLC0uLw"),
                new AuthorizationVersionVerifierV1.Header(
                    "Authorization", authValue)
            ),
            "{\"invoiceId\":\"inv-809\",\"amount\":340000}"
                .getBytes(StandardCharsets.UTF_8)
        );
    }

    private static AuthorizationVersionVerifierV1.CredentialStore
            credentials() {
        return (env, clientId, keyId) ->
            "test".equals(env)
            && "merchant-42".equals(clientId)
            && "key-2026-b".equals(keyId)
            ? Optional.of(
                new AuthorizationVersionVerifierV1.Credential(
                    "merchant-42", "key-2026-b", "HmacSHA256",
                    true, 1789990000L, 1790100000L, testKey()))
            : Optional.empty();
    }

    private static AuthorizationVersionVerifierV1.NonceStore
            nonceStore(AtomicInteger claimCount) {
        // Single-process fake only, no TTL/persistence.
        Set<String> seen = ConcurrentHashMap.newKeySet();
        return (env, clientId, nonce, expiry) -> {
            claimCount.incrementAndGet();
            return seen.add(
                env + "|" + clientId + "|"
                + HexFormat.of().formatHex(nonce));
        };
    }

    private static void expectParseReject(String header) {
        try {
            AuthorizationVersionVerifierV1.parse(request(header));
            throw new AssertionError("Expected Authorization reject");
        } catch (IllegalArgumentException expected) {
            // OK: invalid grammar.
        }
    }

    public static void main(String[] args) throws Exception {
        var fixture = request(authorization("1", GOLDEN));

        var parsed = AuthorizationVersionVerifierV1.parse(fixture);
        byte[] canonical = AuthorizationVersionVerifierV1.canonicalBytes(
            fixture, parsed);
        byte[] supplied = AuthorizationVersionVerifierV1.strictDecode(
            GOLDEN, 43, 32, "signature");
        if (canonical.length != 280
                || !RAW_TAG_HEX.equals(
                    HexFormat.of().formatHex(supplied))
                || !GOLDEN.equals(
                    AuthorizationVersionVerifierV1.signForTest(
                        fixture, testKey()))) {
            throw new AssertionError(
                "Independent canonical/HMAC golden mismatch");
        }

        expectParseReject(authorization("01", GOLDEN));
        expectParseReject(authorization("v1", GOLDEN));
        expectParseReject(
            "HMAC ClientId=merchant-42,KeyId=key-2026-b,"
          + "Signature=" + GOLDEN);
        expectParseReject(
            "HMAC Version=1,Version=1,ClientId=merchant-42,"
          + "KeyId=key-2026-b,Signature=" + GOLDEN);
        expectParseReject(
            "HMAC Version=1,ClientId=merchant-42,"
          + "KeyId=key-2026-b,Signature=" + GOLDEN + ",Extra=x");

        AtomicInteger claims = new AtomicInteger();
        var replay = nonceStore(claims);

        // Version=2 is grammatically valid yet UNSUPPORTED; claimCount=0.
        var v2 = request(authorization("2", GOLDEN));
        if (AuthorizationVersionVerifierV1.verify(
                v2, "test", credentials(), replay, FIXED_CLOCK)
                    .isPresent() || claims.get() != 0) {
            throw new AssertionError("V2 must never fallback to V1");
        }

        // V1 verifies validly at test clock; second reuse rejects replay.
        if (AuthorizationVersionVerifierV1.verify(
                fixture, "test", credentials(), replay, FIXED_CLOCK)
                    .isEmpty()) {
            throw new AssertionError("Golden V1 signature should pass");
        }
        if (AuthorizationVersionVerifierV1.verify(
                fixture, "test", credentials(), replay, FIXED_CLOCK)
                    .isPresent()) {
            throw new AssertionError("Nonce replay should fail");
        }

        // Change signature by 1 char, keep valid schema -> bad HMAC.
        var tampered = request(
            authorization("1", "A" + GOLDEN.substring(1)));
        AtomicInteger badMacClaims = new AtomicInteger();
        if (AuthorizationVersionVerifierV1.verify(
                tampered, "test", credentials(),
                nonceStore(badMacClaims), FIXED_CLOCK)
                    .isPresent() || badMacClaims.get() != 0) {
            throw new AssertionError(
                "Bad HMAC must not claim nonce");
        }

        // Duplicate Authorization header: reject before picking version.
        List<AuthorizationVersionVerifierV1.Header> duplicate =
            new ArrayList<>(fixture.headerOccurrences());
        duplicate.add(
            new AuthorizationVersionVerifierV1.Header(
                "authorization", authorization("2", GOLDEN)));
        var duplicateRequest =
            new AuthorizationVersionVerifierV1.Request(
                fixture.method(), fixture.rawPath(),
                fixture.rawQuery(), fixture.trustedAuthority(),
                duplicate, fixture.exactBodyBytes());
        try {
            AuthorizationVersionVerifierV1.parse(duplicateRequest);
            throw new AssertionError("Duplicate Authorization accepted");
        } catch (IllegalArgumentException expected) {
            // OK
        }

        System.out.println(
            "Version, golden HMAC, replay and tamper checks OK");
    }
}
```

### 9.2. What integration tests can this Java test not replace?

- `AuthorizationVersionChecksV1` uses **a mock credential store** and a local set-only nonce store. It does not prove cross-replica atomicity, TTL, Redis/DB failover, or key revocation propagation.
- Testing `Version=2` in Authorization with an old tag verifies **rejection**, yet confirming V2 safety requires writing **a separate V2 golden vector suite** once V2 is designed.
- In the Java class, version is an untrusted selector and the V1 verifier only has V1; production migration needs a **per-version dispatcher**, server-policy allowed versions, and end-to-end anti-downgrade.
- Add real proxy/gateway tests for HTTP auth-param casing, quoted/OWS variations if supported by the API, duplicate fields, HTTP/2, and Authorization stripping/rewriting.
- The fixed clock at `1790000000` is for deterministic testing, not real time; production tests need fresh timestamps, fresh nonces, test keys, and re-signing.
- Never use `System.nanoTime()` or single-run latencies as proof that the system is constant-time; only the raw MAC comparison primitive has dedicated bounds.

## 10. V1 → V2 migration: version negotiation is not “try until one passes”

### 10.1. Why is V2 a new contract?

Suppose V2 adds `content-digest`, requires signing `X-Account-Id`, changes query canonicalization, or alters tag encoding. V2 is a **different signed message**, not just changing the digit `Version=1` to `Version=2`.

A proper dispatcher:

```text
Version=1 -> V1Parser -> V1Canonicalizer -> V1CredentialPolicy -> HMAC V1
Version=2 -> V2Parser -> V2Canonicalizer -> V2CredentialPolicy -> HMAC V2
Version=3 (unsupported) -> reject unsupported version
Missing/malformed Version grammar -> reject malformed input

NEVER:
  try V2, if mismatch -> try V1
  treat missing Version as 1
  try every supported algorithm/key until tag matches
```

Each version has **domain separation**:

```text
V1 first signed line: HTTP-HMAC-AUTHZ-V1
V2 first signed line: HTTP-HMAC-AUTHZ-V2
```

V2 can still use HMAC-SHA256 if only canonicalization changed. If changing primitives, conduct security review, set clear credential policies, and publish separate golden vectors. Rotating `KeyId`/secret does not automatically mean changing protocol version.

### 10.2. Preventing downgrades on both sides

**Case A — attacker alters a V2 request to claim V1:** if each version has domain-separated signed input and no canonical/key confusion, **a V2 tag cannot verify under V1** merely by changing the Version field. That is the goal of cryptographic version binding.

**Case B — a client with valid credentials intentionally sends V1:** if the server still allows V1, the client can sign V1 and obtain a valid signature. Version binding **does not** stop this on its own. A **minimum accepted version policy** on the endpoint, tenant, or credential is needed:

```text
Endpoint /v1/invoices:
  Allowed authentication versions: {2}
  Version=1 + valid V1 HMAC -> REJECT (minimum version policy)

Legacy endpoint during migration:
  Allowed versions: {1,2}
  Each version has an independent verifier, time limit, and telemetry
```

Never accept a caller-claimed `X-Min-Version` as the minimum version. Policy must come from **trusted server/credential configuration**.

### 10.3. A sound migration state machine

```mermaid
flowchart LR
    A["V1 only"] --> B["Dual V1 + V2 acceptance with separate code paths"]
    B --> C["SDK picks V2 by default, V1 deprecated"]
    C --> D["V2-only policy per endpoint/tenant"]
    D --> E["Retire V1 across all verifiers"]
```

Conditions during dual-acceptance:

- Contract tests have **independent golden vectors** for both versions.
- Gateway and backend select **the exact same version** from the same semantic Authorization header, without coalescing duplicates.
- Credential store specifies `allowedVersions` per owner/key/policy; revocation applies to both.
- Timestamp and nonce have consistent policies; **the same principal cannot reuse a nonce** merely by switching versions.
- SDK never auto-downgrades V2 → V1 after a `401` due to bad signature.
- Have a retirement deadline for V1 and an emergency kill-switch when flaws are found.
- Track metrics separately by **verified version** and claimed version to spot issues without high cardinality.

**Never use “backwards compatible” to skip security review.** If V1 omitted body signing or nonces, leaving V1 enabled indefinitely on sensitive endpoints preserves the vulnerability no matter how strong V2 is.

### 10.4. Version migration and replay-key namespace

A common question: can the same principal use `nonce=N` in V1 and re-sign with it in V2?

If the goal is **one nonce once across the entire client**, the replay key should be scoped by `(environment, verifiedClientId, rawNonce)`, **without putting Version or KeyId in the namespace**. If V2 uses a different nonce length/encoding, define a shared namespace representation or an explicit anti-reuse migration policy.

The replay store may be claimed **only after the right version's HMAC and valid timestamp**; never substitute nonce lookup for MAC. Nonce TTL must still cover the full request acceptance window, including future skew.

## 11. Gateways/proxies and the Authorization header: where Version gets altered

### 11.1. Authorization is a sensitive header

`Authorization` carries credential selectors and the HMAC tag. It contains no raw secret, yet a signed request **can be replayed** if the freshness/nonce layer fails. Therefore:

- Use **TLS** up to the authentication boundary; never log full `Authorization` or put it into URLs/analytics.
- Do not forward the credential header to services that do not need it. After gateway verification, downstream receives the verified principal via a security context/authenticated internal channel.
- Never accept `Proxy-Authorization` as a fallback for `Authorization`: they serve different purposes/trust boundaries.
- Block direct backend access bypassing the gateway, or have the backend perform full verification under equivalent policy.
- Never use shared HTTP caches for responses carrying principal-private data without isolated cache policies and proper `Cache-Control`.

### 11.2. Header names and auth-param names are case-insensitive, values are not

HTTP/2/3 can convert the `Authorization` field name to `authorization`. That **does not** alter values:

- `hmac` and `HMAC` are the same auth scheme in the contract.
- `version` and `Version` are the same param **name**.
- Value `1` differs from `01` under canonical numeric representation.
- `ClientId=merchant-42` differs from `ClientId=Merchant-42` under the ID schema and credential store.
- `KeyId=key-2026-b` differs from `KeyId=Key-2026-B`.
- Base64url `Signature` is **case-sensitive**; lowercasing the tag changes raw bytes.

Never call `toLowerCase()` on **the entire Authorization value**. Only the parser normalizes **names** per HTTP grammar, keeping values intact and applying explicitly versioned signed-input canonicalization.

### 11.3. Testing transformations across gateways

| Transformation | Risk | Expected behavior |
| --- | --- | --- |
| Gateway strips `Authorization` | Missing Version/Signature | Reject; never default to V1 |
| Gateway coalesces two Authorization occurrences | Hides duplicates / lets parser pick first/last | Reject **before coalescing** |
| Gateway lowercases field **name** | HTTP/2 field casing | Read same semantic field |
| Gateway lowercases **value** | Alters client ID, key ID, or tag | HMAC rejects / lookup mismatches |
| Gateway injects `Version=1` | Bypasses missing-version policy | Reject; never patch credentials |
| Gateway reorders params/changes OWS | V1 subset is no longer canonical | Reject, or another version defines a broader parser |
| Gateway appends `Algorithm=...` | Algorithm confusion | Reject unknown param |
| Gateway maps `Proxy-Authorization` to `Authorization` | Mixes proxy/client credentials | Never do this without a trusted dedicated protocol |
| Gateway rewrites method/path/query/Host | Canonical input differs from executed request | Verify at ingress / trusted original representation |
| Proxy re-serializes JSON body | Body digest differs | Hash exact bytes at right boundary |
| Caller sends `X-Original-Authorization` | Tries to override selector | Never trust self-claimed headers |
| Caller sends `X-Verified-Client: admin` | Principal spoofing | Strip/distrust; backend requires trusted security context |
| V1 gateway, V2 backend with mismatched policy | Request has two interpretations | Sync verifier policies, test cross-version |
| CDN caches per-user response | Cross-tenant data leak | Isolated cache policy or no-store |

**Use original request data from trusted sources only.** If the gateway passes external authority/original path to the backend, an authenticated internal channel (e.g., mTLS/internal assertion) is required, stripping similar headers sent by Internet callers.

### 11.4. Authentication differs from authorization despite the header name Authorization

`Authorization` is the HTTP field carrying authentication data. A valid HMAC proves only that the caller holds the matching shared secret and that the request is unaltered within **the scope of signed components**:

```text
Authorization: HMAC Version=1,ClientId=merchant-42,...

After HMAC + key state + timestamp + nonce:
  VerifiedPrincipal("merchant-42")

After business policy:
  Whether permitted to create invoice for a specific account
```

Client `merchant-42` can have a valid HMAC while trying to create an invoice owned by `merchant-73`. The service must still verify owner, scope/action, account, and business limits. `Version=1` is **not** an access permission or role.

## 12. Version field test matrix

Tests must check **parser**, **signed version binding**, **allowed-version policy**, and **HTTP integration**. For Version errors, assert both outcome and side effects: **no verified principal created, no nonce claimed, and no business handler run**.

### 12.1. Parser and Authorization syntax

| Test | Input / mutation | Expected outcome |
| --- | --- | --- |
| P01 | `Authorization: HMAC Version=1,...` matching contract | Parses 4 params, no principal assigned yet |
| P02 | Lowercase `authorization` header name | Same semantic field |
| P03 | `hmac` or `HMAC` in scheme | Same auth scheme |
| P04 | Differing case for `version`/`clientid`/`keyid`/`signature` | Parses same names, **preserves values** |
| P05 | Missing Version | Rejects; never defaults to V1 |
| P06 | `Version=01` | Rejects noncanonical numeric |
| P07 | `Version=v1` | Rejects bad grammar |
| P08 | `Version=1.0` or `Version=+1` | Rejects |
| P09 | `Version=0`, `Version=-1` | Rejects |
| P10 | `Version=2` | Parses grammar, V1 verifier rejects unsupported |
| P11 | Version with 5+ digits | Rejects schema size |
| P12 | Two `Version` params in one header | Rejects duplicate |
| P13 | Two `Authorization` occurrences differing in case | Rejects at ingress |
| P14 | Two `Authorization` with identical value | Still rejects duplicate |
| P15 | `Bearer`/`Basic` instead of `HMAC` | Must not enter HMAC V1 verifier |
| P16 | Adding `Algorithm=HmacSHA1` | Rejects unknown parameter |
| P17 | Missing `ClientId`, `KeyId`, or `Signature` | Rejects |
| P18 | Reordering params / inserting internal OWS | V1 strict subset rejects |
| P19 | Quoted-string, escaped comma inside auth-param | V1 strict subset rejects |
| P20 | CRLF, obs-fold, Unicode, or oversized Authorization | HTTP parser/ingress rejects |

### 12.2. Signed version binding and cryptography

| Test | Input | Expected outcome |
| --- | --- | --- |
| C01 | V1 canonical golden | **12 lines, 280 UTF-8 bytes** |
| C02 | Exact JSON body fixture | SHA-256 `11d31408...54e2d` |
| C03 | Raw test secret `00..1f` | Raw HMAC `afe64a56...a452ff` |
| C04 | Encode full tag | `r-ZKVheTUVfxxzhZAXd_SB4lPivFVGfg2rDLBfikUv8` |
| C05 | Raw nonce `20..2f` | Base64url `ICEiIyQlJicoKSorLC0uLw` |
| C06 | Omit `auth-version:1` line from canonical input | MAC differs from golden |
| C07 | Change domain prefix to `HTTP-HMAC-AUTHZ-V2` | MAC differs from golden |
| C08 | Change `Version=1` to `Version=2` keeping tag | V1 rejects, no fallback |
| C09 | Change ClientId post-signing | Credential reject or MAC mismatch |
| C10 | Change KeyId post-signing | Credential reject or MAC mismatch |
| C11 | Change method/path/query/authority post-signing | Route reject or MAC mismatch |
| C12 | Change Content-Type/body post-signing | HMAC mismatch |
| C13 | Change X-Timestamp/X-Nonce post-signing | HMAC mismatch |
| C14 | Signature has `+`, `/`, `=`, or whitespace | Rejects V1 Base64url |
| C15 | Signature alias noncanonical pad bits | Re-encode mismatch, rejects |
| C16 | Tag truncated to 16 bytes | Rejects raw/encoded length |
| C17 | Include Signature field in MAC input | Golden test fails, exposes circular dependency |
| C18 | Use HMAC-SHA1/MD5 instead of HMAC-SHA256 | Rejected |
| C19 | Change casing only of scheme/param names, keeping values | Same V1 canonical semantics |
| C20 | Valid version yet different key secret | Rejects MAC |

### 12.3. Version policy, key rotation, and migration

| Test | Condition | Expected outcome |
| --- | --- | --- |
| V01 | Endpoint policy `V1_ONLY`, Version=1 | Can verify V1 |
| V02 | Endpoint policy `V2_ONLY`, Version=1 | Rejects even with valid V1 HMAC |
| V03 | `Version=2` before V2 is deployed | Rejects, never tries V1 |
| V04 | V2 SDK auto-re-signs V1 after 401 | Downgrade test catches and blocks behavior |
| V05 | Caller claims `Algorithm=HmacSHA1` | Rejects, never swaps primitive |
| V06 | Key ID belongs to another client | No cross-tenant lookup |
| V07 | Key is `REVOKED` | Rejects across all verifiers |
| V08 | V1 key not in allowedVersions for V2 | Rejects V2 per credential policy |
| V09 | V1 and V2 dual-accept during migration | Two separate verifiers/code paths |
| V10 | V1 tag tried with V2 (or vice versa) | Cross-protocol MAC rejected |
| V11 | V2 adds signed account header | Rejects V1 tag omitting signed field |
| V12 | Key rotation A → B within V1 | Version stays 1, selects right secret B |
| V13 | Nonce reuse between V1 and V2 by same principal | Replay namespace policy rejects |
| V14 | Server raises minimum version to 2 | Valid V1 HMAC is rejected |
| V15 | Valid numeric version yet unsupported | Generic public rejection, internal telemetry |
| V16 | Key algorithm policy incompatible with version | Fail-closed, no fallback |
| V17 | One replica still accepts V1 past deprecation deadline | Test detects policy propagation lag |
| V18 | Emergency kill-switch for V1 after security bug | All gateways/regions reject V1 |

**Note:** Cases for `V2_ONLY`/dual-accept are **test scenarios for a later phase** and do not imply the Java lab class in section 8 implements V2. The current lesson **implements only the V1 verifier** and must reject Version=2.

### 12.4. Gateways, replay, and authorization

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| I01 | HTTP/1.1 → HTTP/2 lowercases header name | Authorization still parses properly |
| I02 | Gateway lowercases entire Authorization value | Different ID/signature; rejects |
| I03 | Gateway merges two Authorization fields | Ingress rejects duplicates |
| I04 | Gateway adds `Version=1` when missing | Never auto-repair, reject |
| I05 | Proxy strips Authorization | Credential missing, reject |
| I06 | Proxy rewrites method/path/query/body | MAC mismatch or verify at right boundary |
| I07 | Host rewritten to internal hostname | Trusted external authority matches contract |
| I08 | Caller sends `X-Original-Authorization` | Never trust as credential source |
| I09 | Caller sends `Proxy-Authorization` | Never confuse with client Authorization |
| I10 | Caller sends `X-Verified-Client: admin` | No principal spoofing |
| I11 | Gateway and backend both claim same nonce | Test finds double-claim, assigns single replay owner |
| I12 | Two replicas concurrently claim same nonce | At most one atomic claim succeeds |
| I13 | Nonce store times out after valid MAC | Fail-closed, no business execution |
| I14 | Valid V1 HMAC yet missing invoice-create scope | Authorization rejects `403`/policy |
| I15 | Right principal yet invoice belongs to another tenant | Authorization rejects |
| I16 | Recently revoked key, replica holds stale active cache | Test catches revocation lag |
| I17 | Flood of unknown/unsupported versions | Rate limiting, protects KMS/nonce store |
| I18 | Logs contain raw Authorization/signature/secret | Redaction test catches leak |

### 12.5. Property-based tests and cross-language vectors

- For all **casing variations** of scheme/param names, the parser must yield the same semantic `Version=1` when values stay constant.
- For any change to client ID/key ID/tag **values**, the parser never auto-lowercases; old tags never verify altered signed data.
- For any missing, malformed, or unsupported Version, the verifier has no fallback path and claims no nonce.
- V1 canonical requests always begin with `HTTP-HMAC-AUTHZ-V1`, followed by `auth-version:1`; no trailing LF.
- For any Version change V1→V2 keeping the tag, cross-version verification must fail.
- For any revoked credential, even with a mathematically valid MAC under the old secret, grant no principal.
- For bad HMAC requests, the replay store stays untouched; valid HMAC with duplicate nonce is rejected.
- Changing business fields (method/URI/body) post-signing must fail the old tag (barring negligible MAC collision probability).
- Authenticated requests lacking resource permissions must execute zero business side effects.

Run golden vectors on the Java SDK and at least one other client stack if multi-language is supported. Never test solely with `sign()` then `verify()` from the same implementation: both could omit Version and still pass round-trip.

## 13. Observability and operating the Version field

### 13.1. Internal errors should have distinct codes

Causes to separate in **internal** logs/metrics:

```text
AUTHORIZATION_HEADER_MISSING
AUTHORIZATION_HEADER_DUPLICATE
AUTHORIZATION_GRAMMAR_INVALID
AUTH_VERSION_MISSING_OR_MALFORMED
AUTH_VERSION_UNSUPPORTED
AUTH_VERSION_FORBIDDEN_BY_POLICY
CREDENTIAL_UNKNOWN_OR_INVALID
CREDENTIAL_REVOKED_OR_EXPIRED
INVALID_HMAC_SIGNATURE
TIMESTAMP_OUT_OF_WINDOW
NONCE_REPLAY
NONCE_STORE_UNAVAILABLE
AUTHORIZATION_DENIED
```

**Public responses need not name these exact codes.** Returning “key ID exists yet this version is forbidden” to an unauthenticated caller enables tenant/key state probing. Return neutral authentication-failure messages per policy; malformed HTTP parser errors may use `400`, authn errors typically `401`, authenticated principals lacking permissions typically `403`. Never turn a KMS/nonce store outage into “bad HMAC” or, worse, let the request through.

In HTTP authentication, a `401` response usually carries a fitting `WWW-Authenticate` challenge. For a custom HMAC scheme, public challenge syntax and policy must be separately specified; never disclose secrets/credentials or suggest falling back to weak V1 merely because a client sent unsupported V2.

### 13.2. Parser limits and backend protection

Limits to enforce at ingress:

```text
Authorization field occurrences: exactly 1
Authorization value size: bounded by endpoint/protocol
Auth params: exactly Version, ClientId, KeyId, Signature in V1
Version numeric: canonical 1..9999 grammar; V1 only 1
ClientId/KeyId: ASCII token-shaped ID, 1..64 chars
Signature: Base64url no-padding 43 chars, raw 32 bytes
X-Timestamp: canonical signed Unix epoch seconds
X-Nonce: Base64url no-padding 22 chars, raw 16 bytes
Body/request size: bounded
Credential lookup: scoped/indexed/rate-limited
Replay claim: atomic, TTL, fail-closed
```

**Never guess Version from tag length** or try HMAC across all versions/secrets for a single request. Doing so creates complexity scaling with version/key counts, downgrade risk, and DoS surface.

### 13.3. Unauthenticated vs. verified version telemetry

Separate at least two streams:

- **Claimed version:** caller-declared input, potentially malformed/spoofed. Bucket only into an allowlist like `1`, `2`, `other`, avoiding unbounded metric labels.
- **Verified version:** emitted only when HMAC + credential policy + freshness/replay succeed. Use this to track adoption and migration readiness.

Useful operational metrics:

| Metric | Purpose |
| --- | --- |
| `auth_version_claimed_total` (bounded buckets) | Spot buggy clients / migration attempts |
| `auth_version_verified_total` | Actual V1/V2 traffic usage |
| `auth_version_unsupported_total` | Spot unenabled new SDKs or abuse |
| `auth_header_duplicate_total` | Detect proxy/parser ambiguity |
| `auth_signature_mismatch_total` | Locate canonicalization/key provisioning mismatches |
| `auth_nonce_replay_total` | Monitor replays and broken SDK retries |
| `auth_credential_revoked_total` | Detect clients still using revoked keys |
| `auth_gateway_policy_drift_total` | Detect nodes with mismatched allowedVersions |

Never log **raw Authorization, shared secrets, full signatures**, or canonical requests containing personal data. Per-key/client metrics are used only with bounded cardinality, access control, and privacy review.

### 13.4. Error timing leaks must not be ignored

An unsupported `Version=2` may reject faster than `Version=1` with a valid key ID and bad HMAC, because the latter runs credential lookup and crypto. Over public networks, timing gaps can leak guesses if stable enough.

Evaluate the **threat model**, enforce rate limits, measure p50/p95/p99 per error class in controlled tests, and unify public responses where suitable. Still, not every malformed input should execute a dummy HMAC, as that amplifies DoS. `MessageDigest.isEqual` reduces raw tag content dependence during comparison, **without making the whole pipeline constant-time**.

## 14. Scenarios with answers

### A. “Missing Version, just default to V1”

A legacy client omits Version; the server sees a 43-character tag and defaults to V1.

**Analysis:** Signature length **does not identify the contract**: V1 and V2 can both use HMAC-SHA256 yet sign different canonical bytes. Missing Version under V1 is an error and must reject; if legacy clients need support, migration requires a controlled, explicit parser/route with no hidden fallback.

### B. “Change Version=2 to Version=1, keep the same tag”

A buggy gateway edits the Version param from 2 to 1 without recomputing the signature.

**Analysis:** Each version has domain separation and a signed Version field, so the old tag fails V1. Yet to stop clients from **validly signing weak V1**, the server still needs a minimum-version policy once V2 rolls out.

### C. “If HMAC passes, let the client choose any algorithm”

A request adds `Algorithm=HmacSHA1`; the team wants to pass that value directly to `Mac.getInstance`.

**Analysis:** That creates algorithm confusion/downgrade risk. V1 pins `HmacSHA256` and exact four auth params. Unknown Algorithm must be rejected, never negotiating primitives from untrusted input.

### D. “Version=01 is also the number 1”

The gateway parses `01` to integer 1, while the backend signs the string `auth-version:01`, producing two contracts on one request.

**Analysis:** Noncanonical representations breed parser disagreements. V1 allows only the string `Version=1`. Reject leading zeros/decimals/exponents rather than “fixing strings to match” per layer.

### E. “Gateway lowercases the entire Authorization value”

The gateway converts every character in `Authorization` to lowercase to “follow HTTP/2”.

**Analysis:** HTTP/2 lowercases **field names**, not values. ClientId/KeyId/signature values are case-sensitive. Altering header values can pick a different credential or cause MAC mismatch; fix the gateway rather than loosening the parser.

### F. “When V2 fails, the SDK auto-retries with V1”

The client sends Version=2, receives 401, automatically drops to Version=1, and re-signs using its secret.

**Analysis:** This is an SDK-driven downgrade rather than an attacker altering tags. Never auto-fallback on HMAC/authn failures. If an endpoint mandates V2, server policy must reject V1 even with a valid V1 MAC.

### G. “Rotating secrets means changing Version”

A client rotates from `key-2026-a` to `key-2026-b`; the SDK bumps Version from 1 to 2.

**Analysis:** Key rotation and auth protocol version are orthogonal axes. If both keys belong to the V1 contract, Version stays 1 while KeyId/secret change and the request is re-signed under V1.

### H. “Key is revoked yet Version=1 and HMAC still pass”

An old shared secret leaked. One replica holds a stale `ACTIVE` credential cache and accepts requests, while another node knows it is `REVOKED`.

**Analysis:** Mathematical HMAC correctness does not validate a revoked credential. Revocation propagation is mandatory across all verifiers regardless of Version field. When cache state is untrusted, fail-closed per policy.

### I. “Valid Version means the user has permissions on every invoice”

`merchant-42` uses Version=1 with valid HMAC/timestamp/nonce yet tries to create an invoice for `merchant-73`'s account.

**Analysis:** Version/HMAC handles authentication only. The service must verify authorization against the verified principal, scope, action, and owner/resource, denying if unauthorized.

### J. “Two Authorization headers, yet the first value is valid”

A caller sends two headers with the same name in different casing, one declaring Version=1 and the other Version=2. The gateway takes the first line; the service takes the last.

**Analysis:** This duplicates a case-insensitive HTTP field name. Reject **before** the HTTP framework/coalescing picks a single value. Never allow one request to select two versions across two trust boundaries.

## 15. Version field implementation checklist

- [ ] Documentation defines **auth protocol version** separately from HTTP version, API route version, SDK version, and key ID.
- [ ] `Version` has **one authoritative location in Authorization**, with no fallback from query/cookies/forwarded headers.
- [ ] HTTP parser/ingress detects duplicate `Authorization` occurrences before coalescing; enforces size limits and rejects CRLF/obs-fold.
- [ ] Scheme/auth-param parser follows contract: case-insensitive names, **values never auto-lowercased**, duplicate params rejected.
- [ ] `Version` uses canonical numeric form; missing, malformed, and unsupported values are rejected with no implicit default.
- [ ] Never use `split(",")` on grammar with quoted params; use strict subset or a full HTTP auth-param parser.
- [ ] Each version has its own canonicalizer and security policy; never try multiple verifiers/algorithms until MAC matches.
- [ ] Version is **MAC-bound** via domain prefix and signed `auth-version:N` line; never sign the raw header containing output Signature.
- [ ] Key lookup by environment + client ID + key ID; verifies owner, active, expiry, revoked, and allowedVersions.
- [ ] Algorithm/tag format comes from **trusted version/credential policy**, not arbitrary client parameters.
- [ ] Full raw 32-byte HMAC-SHA256 tag, 43-char unpadded Base64url; strict decode and `MessageDigest.isEqual`.
- [ ] Method, URI/query, trusted authority, selected headers, and exact body digest are signed under a byte-level contract.
- [ ] Timestamp/nonce signed, clear freshness window, **atomic** nonce claim **after HMAC**.
- [ ] Nonce scope does not accidentally reset when the client switches Version/KeyId during migration.
- [ ] V2 migration includes version-specific golden vectors, minimum accepted version, deadline, and V1 retirement plan.
- [ ] SDK **never auto-downgrades** on V2 errors; server blocks V1 on V2-required endpoints.
- [ ] Gateway/HTTP/2/3 never strips/alters Authorization values; external authority/original URI protected across trust boundary.
- [ ] Backend never trusts self-claimed `X-Verified-Client` or proxy identity headers; blocks direct-backend bypass.
- [ ] Principal created only after authn; **separate authorization by principal/scope/action/resource**.
- [ ] Internal logging/metrics distinguish **claimed** and **verified version**; never log raw Authorization/secrets/signatures.
- [ ] Test parser, golden HMAC, version tampering, migration/downgrade, rotation/revocation, replay, gateway, and multi-replica.
- [ ] KMS/JCA/credential/nonce-store outages all **fail-closed**; no bypass or algorithm fallback.
- [ ] Error responses leak no key existence/revocation; timing risks evaluated per threat model.
- [ ] Mark a new version production-ready only when SDK, ingress, verifier, and business handler **agree on the exact signed request**.

**Conclusion:** The *Version field* in `Authorization` is an **HMAC authentication contract selector**, not a key, API version, or authorization proof. A secure system must **parse version unambiguously, reject missing/duplicate/unsupported versions, bind version into canonical HMAC input, and verify through the exact server-permitted code path**. During V1/V2 upgrades, cryptographic binding must be paired with a minimum-version policy to prevent downgrades, while credential state, timestamp/nonce, gateway integrity, and **independent authorization** remain mandatory before business execution.

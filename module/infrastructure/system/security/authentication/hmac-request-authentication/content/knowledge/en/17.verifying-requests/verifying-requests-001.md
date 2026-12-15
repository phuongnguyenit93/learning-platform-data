# Reading the Authentication Header When Verifying an HTTP Request with HMAC

## 1. Which Step Is Reading the Authentication Header?

In HTTP request authentication, the server needs to receive **credential identification information** and **authentication proof** from the client, then recompute the signature itself to verify it. With a design using **HMAC (Hash-based Message Authentication Code)**, the information typically includes key ID, signing contract version, timestamp, nonce, and MAC. These values may be transmitted in the `Authorization` header or across multiple separate headers, depending on the agreed **signature contract**.

The lesson **Reading the Authentication Header** belongs to the **Verifying Requests** chapter, in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module focuses on authenticating HTTP requests using a **shared secret** and a **canonical request** that protects method, URI, headers, or body according to the contract; practicing HMAC verification, replay protection via timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing **authentication** from **authorization**.

The focus of this lesson is **reading and parsing the header unambiguously**. This is the first step of verification; the fact that a header is **present and syntactically valid** does not prove the client knows the shared secret. Only after the server:

1. Parses the header according to a single contract;
2. Looks up the key ID in a **trusted credential store**;
3. Reconstructs the canonical request from the **actual received HTTP request**;
4. Computes HMAC and compares the MAC;
5. Checks timestamp/nonce, key scope, and then authorization;

... is the request eligible to proceed to business processing.

### Which Headers Are Commonly Used?

| Header | Role | Common Pitfalls |
| --- | --- | --- |
| `Authorization` | Request header carrying the caller's authentication information to the origin server. | There are many different **authentication schemes**; having `Authorization` does not automatically mean HMAC. |
| `WWW-Authenticate` | Response header typically used to issue an authentication challenge when returning `401 Unauthorized`. | **Not** a request header carrying the client's MAC. |
| `Proxy-Authorization` | Credentials intended for a proxy when proxy authentication is required. | **Does not replace** `Authorization` intended for the origin API. |
| `X-Key-Id`, `X-Signature`, `X-Timestamp`, `X-Nonce` | A way to pass HMAC information as separate fields in some APIs. | Valid only if the **API's signing contract** specifies it; there is no universal HMAC format applied automatically. |
| `Authentication-Info` | Response feedback information associated with certain authentication mechanisms. | Not where the server obtains the request's HMAC signature. |

**There is no single universal `Authorization: HMAC ...` standard for all APIs.** The examples in the following sections are **a custom profile defined for learning purposes**. Do not assume it is compatible with AWS SigV4, OAuth Bearer, HTTP Message Signatures, or HMAC systems with their own custom formats.

## 2. Distinguishing Authentication Scheme from Credential Data

The `Authorization` header typically has the form:

```text
Authorization: <auth-scheme> <credentials>
```

Examples:

```http
Authorization: Basic dXNlcjpwYXNz
Authorization: Bearer eyJhbGciOi...
Authorization: HMAC keyId="merchant-2026-11",version="hmac-auth-v1",timestamp="2026-11-28T02:05:00Z",nonce="wJ0Npw6W_Q7tWbX8Fkp0SgABCdef0123",signature="<64 lowercase hex>"
```

The three lines above merely illustrate **three possible values of the same header across three different requests**, **not three headers that should be sent in a single request**.

- **Basic** uses its own credentials format; Base64 is **not secure encryption**, nor is it HMAC.
- **Bearer** carries an access token; anyone holding a valid token can use it within its granted scope. A token does not inherently have HMAC request signing syntax.
- **HMAC** in this lesson is an **illustrative scheme name**. Credentials include key ID, version, timestamp, nonce, and signature—never the shared secret.

The HTTP field name `Authorization` is **case-insensitive**, and the **authentication scheme** name is also case-insensitive under the HTTP auth framework. However, **parameter values** such as key ID, timestamp, nonce, and signature must be validated **against the exact schema and encoding of the profile**, without automatically lowercasing or modifying them.

Some applications use `Authorization: HMAC ...`, while others use `Authorization: Signature ...` or `X-` headers. **Do not change the scheme or format between client and server** without issuing/selecting a compatible signature version.

## 3. Data That Must Be Read vs. Data That Must Be Verified

Suppose a request is sent as:

```http
POST /v1/payments?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: HMAC keyId="merchant-2026-11",version="hmac-auth-v1",timestamp="2026-11-28T02:05:00Z",nonce="wJ0Npw6W_Q7tWbX8Fkp0SgABCdef0123",signature="<64 lowercase hex>"

{"account":"A123","amount":250000}
```

Each piece of data plays a different role:

| Component | Read From Where? | Server-Side Check | Included in Canonical HMAC? |
| --- | --- | --- | --- |
| Scheme `HMAC` | `Authorization` header. | Accept only the profile's scheme; do not try Basic/Bearer. | Bound by a **domain separator** and a fixed scheme line. |
| `keyId` | Parameter in Authorization. | Syntactically valid; look up an active key matching the tenant/audience. | **Yes**, to bind the credential context. |
| `version` | Parameter in Authorization. | Must be in the registry/allowlist for the credential. | **Yes**, to prevent switching profiles without changing the MAC. |
| `timestamp` | Parameter in Authorization. | Parse UTC in the specified format and check the time window. | **Yes**, to prevent altering the timestamp. |
| `nonce` | Parameter in Authorization. | Valid syntax/length, client-side random, not yet claimed on the server. | **Yes**, to prevent altering the nonce. |
| `signature` | Parameter in Authorization. | Valid encoding and length; compare against the server-computed MAC. | **No**: the MAC is the **output** of signing. |
| HTTP method | HTTP parser/adapter. | Method matches route/contract. | **Yes**. |
| Raw path + query | Actual request target after the defined ingress boundary. | No ambiguous rewrite/decoding; matches route/params. | **Yes**. |
| Trusted origin/audience | Trusted route/ingress metadata. | Matches service/credential scope. | **Yes**, or an equivalent trusted binding. |
| `Content-Type` | Single-valued HTTP header. | Matches parser contract, no duplicates. | **Yes** in this example. |
| Body bytes | Payload snapshot after stripping transfer framing, before JSON parsing. | Size limits, valid content encoding, exact same bytes the handler processes. | **SHA-256(bodyBytes)** is included in canonical. |

**Key takeaway:** Successfully reading `keyId` **does not mean the caller is authenticated**. Before HMAC verification, every field read from the request is **untrusted data**. The server may use the key ID for controlled credential lookup, but must never use `keyId` alone or a self-declared `X-Authenticated-User` header to grant a verified identity.

## 4. Header Syntax Design: An Illustrative, Unambiguous Profile

To write a strict, testable parser, this lesson selects **`hmac-auth-v1`** with the following rules:

1. The HTTP request must have **exactly one `Authorization` field line**, regardless of casing. If missing or duplicated, **reject**; do not take the first or last line.
2. After stripping **optional whitespace SP/HTAB at the start/end of the field value**, the value must start with `HMAC ` (one ASCII space) followed by **five parameters in a fixed order**.
3. The exact parameter order is `keyId`, `version`, `timestamp`, `nonce`, `signature`; each pair has the form `name="value"` separated by a comma **with no extra whitespace**. Do not accept duplicate, missing, extra, or reordered parameters.
4. The scheme **`HMAC` is case-insensitive**. Meanwhile, **parameter names** under this profile must use the exact published spelling/casing; parameter values must not have their case altered automatically.
5. Escaped quotes, backslashes, arbitrary quoted-strings, commas inside values, or non-ASCII Unicode are not supported in this header. Each value must match the strict grammar below.
6. `keyId` matches `[A-Za-z0-9._-]{1,128}`; `version` is exact `hmac-auth-v1`; UTC timestamp `YYYY-MM-DDTHH:mm:ssZ`; nonce is **32 unpadded base64url characters**, decoding to **24 bytes**; signature is **64 lowercase hex**, i.e., 32-byte HMAC-SHA256.
7. The `signature` value itself **must not be included in the canonical request**, to avoid a self-referential cycle. Instead, all remaining authentication components (key ID/version/timestamp/nonce/scheme) must be signed alongside method/target/headers/body digest.

**Note on HTTP standards:** In the HTTP authentication framework, an auth scheme can use `auth-param` syntax with name/value pairs separated by commas. This profile intentionally requires **a single canonical subset** of that syntax, rather than accepting all equivalent forms of whitespace/quoted-string/casing. This is an **interoperability policy specific to the client and server in this example**, not a mandatory general HTTP rule. Real systems must verify whether HTTP clients/proxies preserve the chosen credential representation.

### Parsing Examples Table

| Authorization Field Value | Result Under Profile |
| --- | --- |
| `HMAC keyId="A",version="hmac-auth-v1",timestamp="2026-11-28T02:05:00Z",nonce="wJ0Npw6W_Q7tWbX8Fkp0SgABCdef0123",signature="<hex>"` | Valid only if `<hex>` is replaced with **64 actual lowercase hex characters**. |
| `hmac keyId="A",...` | Scheme is case-insensitive; must still have **all five real parameters** in the exact format. |
| `Bearer abc` | Rejected: different scheme. |
| `HMAC keyId="A", keyId="B",...` | Rejected: duplicate/extra parameter and whitespace outside grammar. |
| `HMAC keyId="A", version="hmac-auth-v1",...` | Rejected under strict profile: space after comma. |
| `HMAC keyId=A,version=...` | Rejected: value is not enclosed in quotes per profile. |
| `HMAC keyId="A",version="legacy",...` | Rejected: version outside contract. |
| Two `Authorization` headers with different casing | Rejected, even if both values are identical. |
| One `Authorization: HMAC ... , HMAC ...` header merged by a proxy | Rejected because credentials do not match grammar. |

In a real product, you may choose a different transmission format, but you must **publish the corresponding parser, canonical schema, and policy**. Never allow one layer to interpret the header as style A while another layer interprets it as style B.

## 5. Parsing the Authentication Header Is Not Verification

There are four consecutive trust boundaries to keep distinct:

```mermaid
flowchart TD
    A["HTTP request arrives at ingress"] --> B["HTTP parsing + duplicate/header validation"]
    B --> C{"Exactly one Authorization field, valid grammar?"}
    C -->|No| R["Reject / 401"]
    C -->|Yes| D["Untrusted ParsedAuth: keyId, version, time, nonce, MAC"]
    D --> E["Look up trusted credential + check scope/profile"]
    E --> F["Reconstruct canonical from method, target, headers, body"]
    F --> G["Mac.init(secret) + doFinal + compare"]
    G --> H{"MAC valid?"}
    H -->|No| R
    H -->|Yes| I["Check timestamp + atomic nonce claim"]
    I --> J{"Fresh and nonce unused?"}
    J -->|No| R
    J -->|Yes| K["Authenticated identity + verified request snapshot"]
    K --> L["Authorization + business validation"]
```

The **parser** only returns a structure containing data from the request, for example:

```java
record ParsedAuth(
        String keyId, String version, String timestamp,
        String nonce, String signatureHex) {}
```

The word `Parsed` is intentional: it is **not `AuthenticatedUser`**. A key ID that matches the regex may still not exist or may be revoked; the timestamp may be expired; the signature may be wrong; the credential may not be authorized for the route.

### Do Not Use `firstValue` to Prove a Single-Valued Header

For example, an HTTP adapter like:

```java
String auth = request.getHeader("Authorization");
```

may return only the **first value**, or a value already merged by a proxy/framework. Do not infer that the header appeared only once just because `auth != null`. At a boundary that still retains raw field lines, you must check the count by **case-insensitive name**; if raw data is no longer available, move duplicate validation to the gateway/HTTP ingress and trust only a protected snapshot.

With some APIs, the framework provides `getHeaders("Authorization")`, `allValues("Authorization")`, or a multi-value collection, but those APIs **only reflect what upstream layers forwarded**, not proof that there were no duplicates on the wire. Always verify the actual behavior of the gateway and HTTP stack.

### Do Not Automatically Merge Multiple Credentials or Try Multiple Schemes

In particular, do not:

- Arbitrarily pick the first or last `Authorization` header.
- Join two `Authorization` headers with a comma and parse them as one credential.
- Accept both `Authorization: Bearer ...` and `Authorization: HMAC ...` simultaneously with an undefined fallback.
- Take `signature` from one header and `keyId` from another if the profile does not allow it.
- Allow the caller to send `X-Verified-User` so middleware skips HMAC computation.

Different authentication schemes have their own specifications; this lesson's HMAC profile intentionally **accepts only one scheme and one grammar** to avoid ambiguity.

## 6. Canonical Request Binding the Fields Read from Authorization

For the illustrative request in Section 3, the server builds the canonical message **after syntax validation**:

```text
HMAC-AUTH-V1
POST
https://api.example.test
/v1/payments?dryRun=false
content-type:application/json
auth-scheme:hmac
key-id:merchant-2026-11
signature-version:hmac-auth-v1
timestamp:2026-11-28T02:05:00Z
nonce:wJ0Npw6W_Q7tWbX8Fkp0SgABCdef0123
<SHA-256 body digest as 64 lowercase hex chars>
```

**Exact rules of the `hmac-auth-v1` profile:**

| Item | Illustrative Rule |
| --- | --- |
| Domain separation | First line `HMAC-AUTH-V1`; changing the contract requires changing the profile. |
| Method | Exact `POST`. |
| Origin/audience | `https://api.example.test`, obtained from trusted routing and checked against key scope. |
| Raw target | `/v1/payments?dryRun=false`, including both path **and** query; do not rewrite, decode, or sort during verification. |
| Content-Type | Single field line `application/json`; `Content-Encoding` is not supported in this example. |
| Auth scheme | Canonical `auth-scheme:hmac` whether the header sent `HMAC` or `hmac`; only this scheme is accepted. |
| Auth parameters | Key ID, version, timestamp, and nonce each have their own line **in a fixed order**; do not sign raw `Authorization` containing the MAC. |
| Body | SHA-256 over the **actual received body bytes that the handler will process**, 64 lowercase hex characters. |
| Canonical encoding | Lines joined by **LF (0A)**, UTF-8, **no trailing LF**. |
| MAC | `HmacSHA256`, **32 bytes**, encoded as `64 lowercase hex`. |

The last line in the example is a **placeholder** for the actual digest; do not sign the `<`, `>` characters. Client and server must compute:

```text
bodyDigestHex  = lowercaseHex(SHA-256(bodyBytes))
canonicalBytes = UTF8(canonicalRequest)
macBytes       = HMAC-SHA256(sharedSecret, canonicalBytes)
signatureHex   = lowercaseHex(macBytes)
```

**Why not sign the raw `Authorization` header as-is?** Including `signature="..."` in the input used to compute its own signature creates a self-referential cycle. Instead, the profile signs **each security-relevant parameter** and the fixed scheme; the MAC is then sent as output data. This is a concrete way to avoid signing only the body while omitting credential/replay metadata.

The `Authorization` header remains **untrusted input** until the server recomputes the MAC using a secret fetched from a trusted store. Having the `HMAC` scheme or a key ID in the header **does not guarantee** any caller has been authenticated.

## 7. Java 17+: Reading and Verifying `Authorization` Safely

The example uses Java 17+ and JCA. The primary goal is **never losing duplicate headers and avoiding ambiguous parsing**; the HMAC section afterward demonstrates how the parser output is properly used.

HTTP adapter assumptions:

- Provides **each individual HTTP field line** before they are merged or dropped; `Authorization` and `Content-Type` must be checked for single occurrence this way.
- Has already handled HTTP message framing and rejected conflicting `Content-Length`/`Transfer-Encoding`; provides a raw request target consistent with routing.
- `trustedOrigin` comes from an **authenticated ingress route**, not merely `Host`/`X-Forwarded-Host` self-declared by the caller.
- The body snapshot is a byte array after removing transfer framing, before JSON parsing, and **is not modified after verification**.
- Headers capable of altering request semantics that are outside the signing profile (such as `Content-Encoding` or untrusted forwarding headers) must be stripped/rejected by ingress per policy. The code explicitly rejects `Content-Encoding`.

To keep the example verifiable, the verifier accepts strictly `POST /v1/payments?dryRun=false` and supports only the `hmac-auth-v1` profile. Multi-route production systems need a route/profile registry and specific authorization, never expanding by dropping method/path signing.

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
import java.util.List;
import java.util.Optional;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacAuthorizationVerifier {
    private static final String SCHEME = "HMAC";
    private static final String VERSION = "hmac-auth-v1";
    private static final String ORIGIN = "https://api.example.test";
    private static final String TARGET = "/v1/payments?dryRun=false";
    private static final HexFormat HEX = HexFormat.of();
    private static final Duration MAX_SKEW = Duration.ofMinutes(5);
    private static final Duration NONCE_TTL = Duration.ofMinutes(11);

    public record FieldLine(String name, String value) {}

    public record Request(
            String method, String rawTarget, String trustedOrigin,
            List<FieldLine> headers, byte[] body) {
        public Request {
            body = body == null ? null : body.clone();
            headers = headers == null ? null : List.copyOf(headers);
        }
        @Override public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    // ParsedAuth is NOT yet an authenticated identity.
    public record ParsedAuth(
            String keyId, String version, String timestamp,
            String nonce, String signatureHex) {}

    public record Credential(
            String keyId, byte[] secret, boolean active,
            String audience, Set<String> allowedVersions,
            Set<String> allowedTargets) {
        public Credential {
            secret = secret == null ? null : secret.clone();
        }
        @Override public byte[] secret() {
            return secret == null ? null : secret.clone();
        }
    }

    public interface CredentialStore {
        Credential find(String keyId);
    }

    public interface NonceStore {
        // Production: atomic insert-if-absent on shared storage with TTL.
        boolean claim(String keyId, String nonce, Duration ttl);
    }

    public record VerifiedRequest(String keyId, byte[] body) {
        public VerifiedRequest {
            body = body.clone();
        }
        @Override public byte[] body() { return body.clone(); }
    }

    private static String trimOws(String value) {
        if (value == null) {
            throw new IllegalArgumentException("Null field value");
        }
        int start = 0, end = value.length();
        while (start < end
                && (value.charAt(start) == ' '
                    || value.charAt(start) == '\t')) start++;
        while (end > start
                && (value.charAt(end - 1) == ' '
                    || value.charAt(end - 1) == '\t')) end--;
        return value.substring(start, end);
    }

    // Uses a narrower field name subset than general HTTP token grammar;
    // HTTP ingress must enforce full HTTP grammar beforehand.
    private static void validateFieldLine(FieldLine line) {
        if (line == null || line.name() == null
                || !line.name().matches("[A-Za-z0-9-]{1,128}")
                || line.value() == null) {
            throw new IllegalArgumentException("Malformed field");
        }
        for (int i = 0; i < line.value().length(); i++) {
            char c = line.value().charAt(i);
            // Demo accepts only ASCII field values:
            // HTAB allowed at edges, but disallowed inside auth params.
            if ((c < 0x20 && c != '\t') || c > 0x7E) {
                throw new IllegalArgumentException("Unsafe field value");
            }
        }
    }

    // Never use firstValue as it can hide duplicate field lines.
    private static String readSingleHeader(
            List<FieldLine> lines, String requiredName) {
        if (lines == null) {
            throw new IllegalArgumentException("Headers unavailable");
        }
        String found = null;
        for (FieldLine line : lines) {
            validateFieldLine(line);
            if ("content-encoding".equalsIgnoreCase(line.name())) {
                throw new IllegalArgumentException("Unsupported encoding");
            }
            if (requiredName.equalsIgnoreCase(line.name())) {
                if (found != null) {
                    throw new IllegalArgumentException(
                            "Duplicate field: " + requiredName);
                }
                found = trimOws(line.value());
            }
        }
        if (found == null || found.isEmpty()) {
            throw new IllegalArgumentException(
                    "Missing/empty field: " + requiredName);
        }
        return found;
    }

    // Profile intentionally disallows escaped quoted-strings or embedded commas.
    private static String param(String item, String expectedName) {
        String prefix = expectedName + "=\"";
        if (item.length() <= prefix.length()
                || !item.startsWith(prefix) || !item.endsWith("\"")) {
            throw new IllegalArgumentException("Wrong auth parameter");
        }
        String value = item.substring(prefix.length(), item.length() - 1);
        if (value.indexOf('"') >= 0 || value.indexOf('\\') >= 0
                || value.indexOf(',') >= 0) {
            throw new IllegalArgumentException("Ambiguous auth parameter");
        }
        return value;
    }

    public static ParsedAuth readAuthorization(List<FieldLine> lines) {
        String value = readSingleHeader(lines, "Authorization");
        if (value.length() > 2048) {
            throw new IllegalArgumentException("Authorization too long");
        }
        // Case-insensitive scheme, separator is exactly one SP.
        if (!value.regionMatches(true, 0, SCHEME + " ", 0, 5)) {
            throw new IllegalArgumentException("Unsupported auth scheme");
        }
        String credentials = value.substring(5);
        String[] items = credentials.split(",", -1);
        if (items.length != 5) {
            throw new IllegalArgumentException("Wrong parameter count");
        }
        String keyId = param(items[0], "keyId");
        String version = param(items[1], "version");
        String timestamp = param(items[2], "timestamp");
        String nonce = param(items[3], "nonce");
        String signature = param(items[4], "signature");

        if (!keyId.matches("[A-Za-z0-9._-]{1,128}")
                || !VERSION.equals(version)
                || !timestamp.matches(
                    "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                    + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
                || !nonce.matches("[A-Za-z0-9_-]{32}")
                || !signature.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Invalid auth format");
        }
        // 32 base64url chars must decode to 24 bytes, canonical/no padding.
        try {
            byte[] decoded = Base64.getUrlDecoder().decode(nonce);
            if (decoded.length != 24
                    || !Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(decoded).equals(nonce)) {
                throw new IllegalArgumentException("Invalid nonce bytes");
            }
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid nonce", ex);
        }
        return new ParsedAuth(keyId, version, timestamp, nonce, signature);
    }

    private static byte[] canonicalBytes(
            Request request, ParsedAuth auth, String contentType)
            throws GeneralSecurityException {
        byte[] body = request.body();
        String bodyDigestHex = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        String canonical = String.join("\n",
                "HMAC-AUTH-V1",
                request.method(),
                ORIGIN,
                request.rawTarget(),
                "content-type:" + contentType,
                "auth-scheme:hmac",
                "key-id:" + auth.keyId(),
                "signature-version:" + auth.version(),
                "timestamp:" + auth.timestamp(),
                "nonce:" + auth.nonce(),
                bodyDigestHex);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmacSha256(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    public static Optional<VerifiedRequest> verify(
            Request r, CredentialStore credentials,
            NonceStore nonces, Clock clock)
            throws GeneralSecurityException {
        if (r == null || credentials == null || nonces == null
                || clock == null || r.method() == null
                || r.rawTarget() == null || r.trustedOrigin() == null
                || r.body() == null || r.headers() == null) {
            return Optional.empty();
        }
        // Profile applies only to exact endpoint and small, non-empty body.
        if (!"POST".equals(r.method())
                || !TARGET.equals(r.rawTarget())
                || !ORIGIN.equals(r.trustedOrigin())
                || r.body().length == 0
                || r.body().length > 1_048_576) {
            return Optional.empty();
        }

        final ParsedAuth auth;
        final String contentType;
        try {
            auth = readAuthorization(r.headers());
            contentType = readSingleHeader(r.headers(), "Content-Type");
        } catch (IllegalArgumentException invalid) {
            // Never use just-parsed fields as identity.
            return Optional.empty();
        }
        if (!"application/json".equals(contentType)) {
            return Optional.empty();
        }

        Instant sentAt;
        try {
            sentAt = Instant.parse(auth.timestamp());
        } catch (DateTimeParseException invalid) {
            return Optional.empty();
        }
        // Reject fractional seconds, +00:00 timezone, or text
        // differing from the published canonical UTC format.
        if (sentAt.getNano() != 0
                || !sentAt.toString().equals(auth.timestamp())
                || Duration.between(clock.instant(), sentAt)
                        .abs().compareTo(MAX_SKEW) > 0) {
            return Optional.empty();
        }

        Credential key = credentials.find(auth.keyId());
        if (key == null || !key.active()
                || !auth.keyId().equals(key.keyId())
                || !ORIGIN.equals(key.audience())
                || key.allowedVersions() == null
                || !key.allowedVersions().contains(auth.version())
                || key.allowedTargets() == null
                || !key.allowedTargets().contains(TARGET)) {
            return Optional.empty();
        }
        byte[] secret = key.secret();
        if (secret == null || secret.length < 32) {
            // Key provisioning policy of the illustrative profile.
            return Optional.empty();
        }

        // Signature is excluded from canonical to avoid self-reference.
        byte[] expected = hmacSha256(
                secret, canonicalBytes(r, auth, contentType));
        byte[] supplied = HEX.parseHex(auth.signatureHex());
        if (!MessageDigest.isEqual(expected, supplied)) {
            return Optional.empty();
        }

        // Replay protection: claim only after valid MAC, must be atomic.
        if (!nonces.claim(auth.keyId(), auth.nonce(), NONCE_TTL)) {
            return Optional.empty();
        }
        // Only now emit verified identity/snapshot.
        // Downstream handler MUST still check authorization.
        return Optional.of(new VerifiedRequest(auth.keyId(), r.body()));
    }
}
```

### Why Retain `List<FieldLine>` Instead of `Map<String,String>`?

Suppose the raw request contains:

```http
Authorization: HMAC keyId="merchant-A",version="hmac-auth-v1",timestamp="2026-11-28T02:05:00Z",nonce="wJ0Npw6W_Q7tWbX8Fkp0SgABCdef0123",signature="<64 hex>"
authorization: HMAC keyId="merchant-B",version="hmac-auth-v1",timestamp="2026-11-28T02:05:00Z",nonce="wJ0Npw6W_Q7tWbX8Fkp0SgABCdef0123",signature="<64 hex>"
```

In `readSingleHeader`, both names match `Authorization` via `equalsIgnoreCase`, so the **duplicate** is immediately rejected; it picks neither key ID A nor B. If the data had already been forced into a `Map<String,String>` using a "last wins" rule, the duplicate header information could be lost. `List.copyOf` and copying the body bytes in `Request` reduce the risk of the data source being mutated after the parser collects it.

**Warning about code limitations:** `validateFieldLine` intentionally restricts header names/values more tightly than general HTTP grammar. In production, HTTP ingress must parse validly according to HTTP first, then the adapter enforces the **specific profile**. Do not treat the demo as a general HTTP parser: it does not automatically solve request smuggling, forwarded metadata, other signature schemes, duplicate JSON keys, or network stream timeouts/size limits.

### At Which Step Is `Mac` Initialized and Where Does the Secret Come From?

```java
Credential key = credentials.find(auth.keyId());
byte[] secret = key.secret();
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secret, "HmacSHA256"));
byte[] expectedMac = mac.doFinal(canonicalBytes);
```

`auth.keyId()` **only selects** the credential; it is not the secret. Never do `Mac.init(new SecretKeySpec(auth.keyId().getBytes(...), ...))` or take the secret directly from a header. The `HmacSHA256` algorithm must be dictated by the **server's profile registry**, not by calling `Mac.getInstance` with a client-sent `X-Algorithm`. If the JCA provider, credential store, or nonce store fails, the request **must not be accepted**.

### Client Building a Profile-Compliant Authorization Header

The client produces the **final body bytes to be sent**, a fresh timestamp and nonce, builds the canonical message per Section 6, and computes HMAC with `Mac`. It then places the result in the header:

```java
import java.util.HexFormat;

// keyId, timestamp, nonce, signatureHex already have valid values
// and signatureHex = lowercaseHex(HmacSHA256(secret, canonicalBytes)).
String authorization =
        "HMAC keyId=\"" + keyId
        + "\",version=\"hmac-auth-v1"
        + "\",timestamp=\"" + timestamp
        + "\",nonce=\"" + nonce
        + "\",signature=\"" + signatureHex + "\"";

// Set exactly ONE Authorization field.
// httpRequestBuilder.header("Authorization", authorization);
// Sent body must be the exact snapshot used during signing.
```

With this snippet, **never print authorization or signature to production logs**. Never send the shared secret. When a request must be retried, the client should generate a **new nonce and a new signature**; replaying the exact same Authorization header may be rejected by the nonce store even if the MAC is still valid.

## 8. Authentication Header, Replay Protection, and Key Management

Reading an `Authorization` header with valid grammar is not enough to prevent a **replay attack**. An HTTP request with a valid HMAC can still be copied **verbatim** and re-sent:

```text
Valid Authorization + unchanged method/target/body
                    |
                    v
           canonical bytes unchanged
                    |
                    v
           HMAC can still succeed
                    |
                    v
       Timestamp and nonce store decide replay
```

Replay protection requires **two coexisting layers**:

1. **Signed anti-replay data:** `timestamp` and `nonce` are inside the canonical message. If someone modifies them without knowing the shared secret, the HMAC will not match.
2. **Checked anti-replay data:** the server requires the timestamp to be fresh (e.g., ±5 minutes) and claims the nonce via **atomic insert-if-absent** in a store shared across instances. A previously used nonce is never accepted again, even if the MAC is still valid.

In the example, the nonce TTL is 11 minutes: with a ±5 minute timestamp skew in both directions, a request whose timestamp is **in the future** when first received can still be valid nearly 10 minutes later. The TTL must cover the effective validity window plus clock margin. If a client retries after a timeout, it should generate a **new nonce** and **re-sign**. A nonce cannot distinguish an original request from a relayed copy **that arrives first**, so TLS and credential protection remain essential.

### Key ID Is Read, But Where Must the Secret Be Retrieved From?

When the parser returns:

```text
keyId = merchant-2026-11
version = hmac-auth-v1
```

the server must **look up the exact key ID** in its own credential store. Do not read the secret from Authorization, do not use the key ID as a secret key, and do not scan all keys looking for a matching signature. For each credential, check:

- Key is still **active**, not expired/revoked.
- Matches **tenant/service/audience**, allowed method or route.
- `hmac-auth-v1` is in the **signature-version allowlist**; the `HmacSHA256` algorithm is decided by the server registry, not from a caller-chosen header.
- Correct secret bytes per the secret store's encoding; if stored as Base64, it must be **decoded to bytes**, not used as UTF-8 bytes of the Base64 string.
- **Key rotation** rules: old and new keys may be active concurrently during a transition period, but **each request references only one key ID**. A revoked key must be rejected even if the HMAC mathematically computes correctly.

**Do not automatically fall back when a MAC fails.** A request declaring a new version whose signature does not match **must not** automatically try a legacy canonicalizer, HmacSHA1, or other secrets until one works. If migration support is needed, there must be an **explicit per-key policy**, a sunset date, and downgrade tests.

### Authentication Is Not Authorization

`VerifiedRequest(keyId, body)` only indicates that the request passed the example's authentication/replay policy. It does **not** confirm that the caller is permitted to create a payment for `account=A123`, spend another tenant's funds, or exceed limits. The handler must still:

- Look up permissions based on the **verified identity from the credential**, not an arbitrary `X-User-Id`.
- Check resource ownership, action/scope, business constraints, idempotency, and quotas.
- Parse JSON from the **same protected body snapshot**; avoid parser ambiguity, duplicate JSON keys, or body transforms after HMAC.

HMAC also does not encrypt the body or header contents; the system still needs **HTTPS/TLS** to authenticate the server and protect transport confidentiality.

## 9. Gateways, HTTP Versions, and Common Pitfalls When Reading Authorization

In production, clients typically pass through multiple layers:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as CDN / API Gateway
    participant V as Backend verifier
    participant H as Handler

    C->>G: HTTPS + Authorization: HMAC ...
    G->>G: HTTP parsing, duplicate check, route/audience
    Note over G: May strip / rewrite / normalize headers
    G->>V: Authorization + trusted target/body metadata
    V->>V: Strict parse, key lookup, canonical HMAC
    V->>V: Check timestamp + nonce store
    alt Auth fails
        V-->>C: 401 / policy error
    else Auth succeeds
        V->>H: Verified credential + same request snapshot
        H->>H: Authorization + business logic
        H-->>C: Response
    end
```

| Error Along the HTTP Path | What Can Happen | Mitigation |
| --- | --- | --- |
| Gateway **strips Authorization** before backend. | Backend sees missing header, verification fails. | Configure explicit forwarding or perform HMAC at the gateway before stripping. |
| Gateway replaces `Authorization` with an upstream token. | Backend no longer has the original MAC, cannot verify per contract. | Define a single trusted verification point; pass verified identity over a protected channel. |
| Client sends two `Authorization` headers with different casing. | Proxy/servlet picks first/last or merges them, causing a parser differential. | Reject duplicates immediately at ingress where field lines are still visible. |
| Framework automatically merges headers into one string. | Backend cannot reliably recover the original field line count. | Check duplicates at the gateway/HTTP parser before merging. |
| HTTP/2 uses lowercase field names and `:authority`, `:path`. | Adapter relies incorrectly on `Host`/request target. | Derive consistent trusted route/target, handling pseudo-headers per HTTP version. |
| Client sends `Proxy-Authorization` instead of `Authorization`. | Origin does not receive the HMAC credential. | Separate proxy auth from origin auth; use only the specified contract header. |
| Proxy rewrites path/query after signing. | Client and server canonicals differ, MAC mismatch. | Verify before rewrite or publish a clear logical canonical target. |
| Proxy adds untrusted `X-Forwarded-Host`. | Server uses wrong audience or service. | Trust forwarding headers only when generated by authenticated ingress; strip client values. |
| Gateway decompresses/alters body. | Body digest signed by client differs from body received by backend. | Keep snapshot/verification point consistent; version if transforms are allowed. |
| Browser/SDK auto-redirects to another host. | May inadvertently forward Authorization/identity to an out-of-policy destination. | Do not auto-forward HMAC credentials to unfamiliar origins; verify destination and create a new request and signature. |
| Cache/CDN serves private response before auth step. | Backend never sees the request and cannot check permissions. | Do not cache sensitive data under shared URLs; consider `Cache-Control: no-store` and edge enforcement. |
| Proxy or application logs full Authorization. | Leaks MAC and metadata that could aid replay within the validity window. | Redact Authorization, signature, secret, and PII in logs/traces. |

### Should HMAC Be Verified at the Gateway or the Backend?

**Gateway verification:** the gateway still sees the raw request before rewrites, and can check duplicate headers and centralized key/nonce policies. However, the backend must **only trust verified identity from the gateway** over TLS/mTLS or an equivalent trust mechanism, and block network bypass. If the backend trusts a caller-supplied `X-Authenticated-Client`, the entire authentication layer can be bypassed.

**Backend verification:** the backend performs key lookup and MAC calculation on the received request itself. The gateway must preserve **signed fields, raw target, body bytes, and trusted audience** per contract, or forward protected original metadata. Do not trust `X-Original-URI` set by Internet clients; ingress must strip untrusted headers before generating backend metadata.

Every option requires testing against **the actual HTTP stack**. APIs like `getHeader`, `getHeaders`, HTTP/2 pseudo-headers, and proxy mappings do not necessarily preserve the exact field lines or raw characters the client originally sent.

### Returning HTTP Errors and Minimizing Information Leaks

Typically:

| Outcome | Typically Appropriate Response | Notes |
| --- | --- | --- |
| Missing/invalid Authorization, wrong MAC, or invalid credential. | `401 Unauthorized` per authentication policy. | If returning `401`, handle `WWW-Authenticate` according to the system-defined scheme/challenge; e.g., do not impose an undesigned challenge. |
| Invalid HTTP request framing/headers. | May return `400 Bad Request` from HTTP ingress. | Do not attempt HMAC verification on a request that two layers might parse differently. |
| Caller is authenticated but lacks permission. | `403 Forbidden` or response matching resource-hiding policy. | Do not confuse missing authorization with an invalid signature. |
| Key store or nonce store unavailable. | Service error per policy, usually 5xx class, but **never accept the request**. | Fail closed; avoid leaking key existence, signature correctness, or internal mechanisms. |

The client may need to know "the request was rejected", but should not receive details like "this key ID exists", "MAC is valid but tenant A's nonce was already used", or full canonical bytes of a sensitive request. Internal logs can categorize errors by event code, request ID, signature version, and hop, with appropriate **redaction**.

## 10. Test Matrix for Reading the Authentication Header

A solid **golden fixtures** suite should include: HTTP method, raw request target, every field line (including casing and duplicates), body bytes, test secret, parsed parameters, canonical UTF-8 bytes, expected HMAC, nonce-store outcome, authorization outcome, and final verdict.

| Test Case | Expected Result |
| --- | --- |
| Exactly one `Authorization: HMAC ...` with five parameters, valid MAC, active key, fresh nonce. | Parser PASS; MAC PASS; replay PASS; only then proceed to authorization. |
| Missing `Authorization`. | Reject due to missing authentication header. |
| Empty `Authorization:` or OWS only. | Reject; do not fall back to a default credential. |
| Two `Authorization` headers, including `authorization` with different case, identical values. | Reject duplicate, **even with identical values**. |
| Two headers with different schemes: HMAC and Bearer. | Reject, do not pick precedence or fallback arbitrarily. |
| `Authorization: Basic ...` or `Bearer ...`. | Reject since profile only accepts HMAC. |
| `Authorization: hmac ...` with all valid parameters. | Case-insensitive scheme; parser may accept. |
| Missing keyId, extra parameter, or reordered parameters. | Reject profile syntax. |
| Extra comma, space after comma, or unsupported quoted escapes. | Reject; do not fix the header on caller's behalf. |
| Extra `Authorization` line injected via proxy or merged into one string. | Ingress/parser rejects non-canonical representation. |
| Key ID with comma, CR/LF, space, or longer than 128 chars. | Reject per grammar/HTTP parser. |
| Version other than `hmac-auth-v1`. | Reject; do not fall back to another algorithm. |
| Timestamp not in exact UTC format, has fractional seconds, or invalid date. | Reject format or time parsing. |
| Timestamp too old or in the future outside ±5 minute window. | Reject freshness even if MAC matches. |
| Nonce contains `+`, `/`, `=`, or length is not 32 chars. | Reject per unpadded base64url policy. |
| Nonce does not decode to exactly 24 bytes or fails canonical round-trip. | Reject at parser. |
| Uppercase hex signature, 63/65 chars, or non-`0-9a-f` chars. | Reject encoding before HMAC comparison. |
| Signature of 64 `0`s, but not the real MAC. | **Parser PASS; HMAC FAIL** — demonstrates separation of parsing and verification. |
| Alter `keyId`, timestamp, or nonce while keeping old signature. | Canonical/MAC differs; reject. |
| Alter method, path, query, Content-Type, or body while keeping old signature. | Reject via policy, body digest, or HMAC. |
| Duplicate `Content-Type` signed header or containing CR/LF. | HTTP adapter rejects; do not pass ambiguous request to handler. |
| Valid MAC, but `NonceStore.claim` rejects as already used. | Replay FAIL; request is not processed. |
| Valid MAC, but key ID is revoked or outside target scope. | Credential policy rejects. |
| Valid MAC, fresh nonce, but caller lacks permission to create payment. | Authentication PASS; **authorization FAIL**. |
| Proxy strips Authorization or rewrites signed URL/body. | End-to-end test detects missing header/mismatch. |
| Nonce store or key store failure. | Fail closed; do not grant verified identity. |

### Small Unit Test for the Java 17 Parser Alone

The example below illustrates that **a syntactically valid hex signature does not mean a valid HMAC**:

```java
import java.util.List;

String demoValue =
        "HMAC keyId=\"merchant-2026-11\",version=\"hmac-auth-v1\","
        + "timestamp=\"2026-11-28T02:05:00Z\","
        + "nonce=\"wJ0Npw6W_Q7tWbX8Fkp0SgABCdef0123\","
        + "signature=\"" + "0".repeat(64) + "\"";

var one = List.of(
        new HmacAuthorizationVerifier.FieldLine(
                "Authorization", demoValue));
var parsed = HmacAuthorizationVerifier.readAuthorization(one);
System.out.println(parsed.keyId()); // merchant-2026-11
// Even though parsing PASSES, 64 zeros is NOT a valid MAC for a real request.

var duplicated = List.of(
        new HmacAuthorizationVerifier.FieldLine(
                "Authorization", demoValue),
        new HmacAuthorizationVerifier.FieldLine(
                "authorization", demoValue));
try {
    HmacAuthorizationVerifier.readAuthorization(duplicated);
    throw new AssertionError("Expected duplicate rejection");
} catch (IllegalArgumentException expected) {
    System.out.println("Duplicate Authorization rejected");
}
```

## 11. Hands-on Exercises

1. Send three separate requests: `Authorization: Basic ...`, `Bearer ...`, and `HMAC ...`. Write logic to distinguish the **auth scheme** before parsing credentials; prove the `hmac-auth-v1` profile does not attempt fallback.
2. Send two identical `Authorization` headers with different field-name casing, then inspect how the **gateway** and **backend** represent them. Identify where duplicates must be blocked.
3. Construct a grammatically valid credential string with `signature="000...0"` (64 zeros). Prove that **parser PASSES** while **MAC verification FAILS**; never emit an authenticated identity from the parser.
4. Mutate `keyId`, `version`, `timestamp`, and `nonce` individually while keeping the old MAC. Verify which canonical lines change and the verifier's outcome.
5. Modify the JSON body amount or change `dryRun=false` to `dryRun=true` while keeping Authorization unchanged. Distinguish failures caused by route policy from signature mismatches.
6. Use a valid timestamp at the ±5 minute boundary, then replay the same nonce a second time; explain why the HMAC succeeds yet the second request is rejected by the replay layer.
7. Simulate an active credential A and a revoked credential B; ensure the server does not try B when `keyId=A` has a bad MAC, and revoked keys are never accepted.
8. Design a cache/CDN that may receive private GET requests. Identify where authentication/authorization must execute before a cache hit, or configure it not to cache sensitive data.
9. Simulate a proxy stripping `Authorization` when forwarding to the backend; choose one of two architectures: gateway verification or backend verification, and state which metadata must be protected.
10. Build a golden fixture with canonical bytes, **test** secret, expected MAC, and parsed fields; run the same fixture across the Java client, gateway, and backend. Never use production secrets or bodies in fixtures/logs.

## 12. Checklist Before Shipping an HMAC Parser to Production

- [ ] Choose **one versioned signature scheme/profile**, publish the Authorization syntax or separate headers; never mix with Basic/Bearer.
- [ ] Count **exactly one `Authorization` field line** by case-insensitive name; reject missing/empty/duplicate before information is lost to proxy/framework merging.
- [ ] Parse credentials against an exact grammar with length and syntax bounds; reject missing/extra/duplicate parameters and ambiguous commas/quotes/whitespace.
- [ ] Use the scheme only to select the parser; **never treat header presence as an authenticated identity**.
- [ ] Validate key ID, version, timestamp, nonce, signature encoding, and length; never trust caller-supplied data as secret or permissions.
- [ ] Reconstruct canonical bytes from **method, target, trusted audience, signed headers, body snapshot, and bound auth parameters**.
- [ ] Never sign the signature value itself to avoid self-reference; instead sign key ID/version/timestamp/nonce and scheme/domain separation.
- [ ] Look up the secret from a trusted credential store; verify active/revocation status, tenant/service/route scope, allowed versions, key rotation, and sunset dates.
- [ ] Call `Mac.init` with the right secret and `HmacSHA256` determined by the server registry; compute MAC over UTF-8 canonical bytes and compare bytes with `MessageDigest.isEqual`.
- [ ] Sign and check timestamp freshness; sign and claim nonce via atomic insert-if-absent in a shared store with sufficient TTL.
- [ ] Ensure HTTP ingress handles `Host`/`:authority`, CL/TE framing, duplicate signed headers, URI normalization, and body transformations before verification.
- [ ] Have the gateway strip spoofed forwarding headers and protect identity/route if verifying at the gateway; backend must not trust Internet-sent `X-Authenticated-Client`.
- [ ] Never log `Authorization`, MAC, secrets, or sensitive bodies; implement rate limiting, timeouts, and fail-closed behavior.
- [ ] Separate authentication (`401` per policy) from authorization (`403` or corresponding policy); still enforce HTTPS/TLS server verification.
- [ ] Test negative cases and golden fixtures end-to-end across client, HTTP/1.1/HTTP/2, API gateway, backend, nonce store, and business handler.

**Key takeaway:** **Reading the authentication header** is the act of **receiving and parsing caller-sent data**, not proof that the caller is authenticated. A secure HMAC verifier must reject duplicate headers, enforce a fixed grammar/version, verify auth parameters inside the canonical request using a **secret fetched from a server-side credential store**, and then check freshness/nonce and access permissions. Crucially, the **exact same method, URI, signed headers, body, and authenticated identity** must be understood consistently from ingress to business handler—even when requests traverse proxies/gateways.

# Handling Null Signatures in Constant-Time HMAC Comparison

## 1. Why Is `signature == null` a Security Issue?

When a server authenticates an HTTP request with HMAC, it receives a client-supplied signature, recomputes the **expected MAC** from the shared secret and canonical request, and compares the two byte sequences. An often-overlooked case is **a missing signature**: the HTTP adapter does not find `X-Signature` and returns `null` or an uninitialized object.

When a signature is missing, the server has no authentication proof. **The proper outcome is rejecting the request**, without falling back to a default secret, skipping comparison, or letting a `NullPointerException` turn into success. How the rejection is performed also matters: code must avoid comparing MAC strings with checks that stop at the first differing character.

The lesson **Handling Null Signatures** belongs to the **Constant-time comparison** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module covers designing HTTP request authentication using **HMAC with a shared secret** and a **canonical request** signing method, URI, headers, or body per contract; verifying signatures, preventing replay via timestamp/nonce, managing key rotation, testing proxies/gateways, and separating **authentication** from **authorization**. This lesson focuses on **input signature flow, null handling, and MAC comparison**, without treating timing checks as a replacement for the remaining defense layers.

### Common Bug Examples

```java
String submitted = request.getHeader("X-Signature");

// Wrong: may throw NullPointerException if header is absent.
if (submitted.equals(expectedSignatureHex)) {
    allowRequest();
}
```

Another even more dangerous pattern:

```java
// WRONG: using an OR condition can skip auth when signature is missing.
if (submitted == null || submitted.equals(expectedSignatureHex)) {
    allowRequest();
}
```

Never let `null` mean “no signature needed,” unless the endpoint is explicitly designed as **public** and takes an entirely separate policy path before the HMAC verifier is ever invoked. On an endpoint requiring HMAC, a missing signature is always an **authentication failure**.

## 2. Distinguishing Null, Empty, the String `"null"`, and Invalid Signatures

A system receiving HTTP headers should distinguish accurately:

| State | HTTP / Java Example | Proper Handling |
| --- | --- | --- |
| **Absent header** | No `X-Signature`; `getHeader` may return `null`. | Reject for missing credential; do not compare MACs. |
| **Null field value** | `new Header("X-Signature", null)` from an unchecked adapter. | Reject for invalid input; `null` is not a MAC. |
| **Empty field** | `X-Signature:` → `""` after parser. | Reject; do not accept 0-length MACs. |
| **OWS only** | `X-Signature:   ` → empty after SP/HTAB trimming. | Reject per grammar. |
| **Literal string `null`** | `X-Signature: null`. | Reject; four ASCII characters are neither Java null nor a 64-char hex MAC. |
| **Literal `"null"`** | `X-Signature: "null"`. | Reject; the profile disallows quotes around the MAC. |
| **Wrong length** | 63 or 65 hex characters. | Reject before decoding or before comparison. |
| **Wrong encoding** | Base64, uppercase hex, character `g`, embedded tab. | Reject per encoding contract; never fall back. |
| **64 hex chars, wrong MAC** | 64 `0` characters or MAC of another body. | Decode into 32 bytes then **constant-time compare** with expected MAC. |
| **Header appears twice** | Two `X-Signature` headers differing in case or sharing value. | Reject duplicate; do not pick first/last. |
| **Valid** | Exactly one `X-Signature` in 64 lowercase hex chars, MAC matches. | Still must check timestamp, nonce, key policy, and authorization. |

In Java, `String.valueOf((Object) null)` produces the **string `"null"`**. Never use this conversion to “sanitize” a missing signature:

```java
String signature = String.valueOf(request.getHeader("X-Signature"));
// If header is missing, signature = "null" rather than null.
```

In JSON payloads or message brokers, `null` may be a valid data value; however, **the HMAC signature in an HTTP header under this profile is a required byte-encoded string**, not JSON `null`. If a system supports another authentication transport, it must have a **separate contract** rather than treating `null` as a “skip” flag.

### Watch Out for `getHeader` and `firstValue`

`request.getHeader("X-Signature")` may return `null` when the field is absent; another API returns `Optional.empty()`. Both only reflect **the state observed at that layer**, and do not prove the client never sent two field lines with the same name.

Example:

```http
X-Signature: 0123...
x-signature: 4567...
```

HTTP field names are **case-insensitive**; that is a **duplicate header**. Proxies/frameworks might take the first line, take the last line, join values with a comma, or reject. If the HMAC verifier picks one signature while another layer uses the other, consistency breaks down. Therefore, **count field lines case-insensitively before canonicalization** or perform the check at ingress where raw field lines remain visible.

## 3. What Constant-Time Comparison Protects and Does Not Protect

MAC comparison should not **stop at the first differing byte**. If execution time depends on **matching prefix length**, an attacker under certain timing-observation models can glean signals about MAC bytes.

Code patterns to avoid:

```java
// No constant-time guarantee; return may depend on wrong byte position.
boolean equal = submittedHex.equals(expectedHex);

// Arrays.equals also makes no constant-time guarantee for MACs.
boolean equalBytes = java.util.Arrays.equals(submitted, expected);
```

In Java 17+, use **`MessageDigest.isEqual(byte[] expected, byte[] received)`** after verifying both are **non-null and share the fixed MAC length**:

```java
import java.security.MessageDigest;

boolean authentic = MessageDigest.isEqual(expectedMacBytes, receivedMacBytes);
```

Under this lesson’s contract, `HmacSHA256` produces **32 bytes**. Valid input is **64 lowercase hex characters** decoded into **strictly 32 bytes**. Comparing byte arrays avoids text case dependence and avoids comparing an unnormalized string representation.

**Scope of timing guarantee:** `MessageDigest.isEqual` on modern JDKs is designed to inspect the bytes of the first digest without stopping at the first match/mismatch; computation time may depend on **the first array’s length**. Hence we always pass the **32-byte expected MAC** as the first argument after checking the received MAC is exactly 32 bytes. Never state that **overall request verification** always takes constant time: header parsing, key lookup, version checks, body hashing, HMAC, storage, and network responses still have branches.

### Does Rejecting Null Signatures Early Break “Constant-Time”?

**There is no need** to fabricate a dummy MAC array to compare when the signature is missing. Null/missing, wrong length, and invalid encoding are **public, sender-controlled properties**. They can be rejected early without leaking any bytes of the expected MAC. Constant-time comparison matters most when an attacker supplies a **syntactically valid, right-length MAC** whose **secret value** is wrong.

```java
if (submittedHex == null) return false;        // Missing input: fail closed.
if (!submittedHex.matches("[0-9a-f]{64}")) {
    return false;                               // Wrong input shape: fail closed.
}
byte[] submitted = java.util.HexFormat.of().parseHex(submittedHex);
byte[] expected = computeHmacSha256(secret, canonicalBytes);
return java.security.MessageDigest.isEqual(expected, submitted);
```

**Do not skip validation in the name of constant-time.** Code should validate null, missing/duplicate, encoding, and length **before decoding**, then constant-time compare **two fixed full-length MAC arrays**. If a stricter threat model applies (e.g., hiding key ID existence), evaluate **pipeline-wide timing**, error responses, and network observations with dedicated design; a single `isEqual` call does not solve key enumeration or other side channels.

## 4. Flow for Handling Null Signatures: Fail Closed Without System Errors

For an endpoint **requiring HMAC authentication**, verification can be structured into stages:

```mermaid
flowchart TD
    A["HTTP request from client"] --> B["HTTP ingress checks framing, headers, body"]
    B --> C{"Exactly one X-Signature?"}
    C -->|Missing or duplicate| R["Reject: authentication failure"]
    C -->|Present| D{"Non-null value, exactly 64 lowercase hex?"}
    D -->|Wrong shape| R
    D -->|Valid| E["Decode signature into 32 bytes"]
    E --> F["Check signed fields, key ID, profile, and route"]
    F --> G["Build canonical bytes from actual received request"]
    G --> H["Mac.init(secret), doFinal(canonicalBytes)"]
    H --> I["MessageDigest.isEqual(expected, supplied)"]
    I -->|Mismatch| R
    I -->|Match| J["Timestamp freshness + atomic nonce claim"]
    J -->|Fails| R
    J -->|Passes| K["Verified caller + authorization + business handler"]
```

In the diagram, rejecting missing, duplicate, or malformed signatures happens **before computing HMAC**; this is intentional. Only when both MAC byte arrays have **valid length** is constant-time comparison used.

### Why Not Catch `NullPointerException` and Treat It as a Bad Signature?

Wrapping the entire verifier in `try/catch` with `catch (Exception ex) { return true; }` is a critical flaw. Yet even `catch (NullPointerException ex) { return false; }` is poor design:

- It can mask null bugs in **the credential store, canonical request, or body snapshot**, not only the signature.
- It conflates invalid input errors with programming bugs, hurting observability.
- It makes it hard to guarantee the nonce store was untouched or no side effects occurred before the exception.

**Check for null directly at boundaries**, use explicit types (`Optional`, a parse result, or a dedicated validation exception), and return a safe rejection. Failing security dependencies must **fail closed** while alerting operations per service policy. Never convert store/provider errors into request acceptance.

### Three-Layer Diagram: HTTP Input, MAC Verification, Business Authorization

| Layer | Question | Example Outcome |
| --- | --- | --- |
| HTTP parser / header validation | Is there a single syntactically valid signature? | Missing `X-Signature` → reject; no MAC compare needed. |
| HMAC authentication | Does the signature match the secret and actual canonical request? | Wrong 32-byte MAC → constant-time compare returns `false`. |
| Authorization | Is the authenticated caller permitted on this account/resource? | Valid MAC yet caller lacks account access → `403` or resource-hiding policy. |

## 5. Illustrative Contract `HMAC-COMPARE-V1`: Signature Must Appear Exactly Once

To show null handling across a full request, this lesson uses a balance-lookup endpoint:

```http
GET /v1/accounts/A123/balance?currency=VND HTTP/1.1
Host: api.example.test
Accept: application/json
X-Key-Id: client-a-2026-11
X-Signature-Version: hmac-compare-v1
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: wJ0Npw6W_Q7tWbX8Fkp0SgABCdef0123
X-Signature: <64 lowercase hex characters>
```

**This is a self-defined teaching signature profile**, not a generic HMAC format supported by HTTP or gateways out of the box.

### Rules of `hmac-compare-v1`

1. **Method, target, audience:** allow only `GET /v1/accounts/A123/balance?currency=VND` with audience `https://api.example.test`. Audience comes from **trusted routing configuration**, not solely from caller-declared `Host` or `X-Forwarded-Host`. In a real system, the account ID is resolved by the route and read permission is checked separately.
2. **GET without body:** payload must be empty; canonical request uses lowercase hex `SHA-256(empty)`, without omitting the digest line. The HTTP adapter forbids GET from carrying bodies or `Content-Encoding` violating the contract.
3. **Signed field lines:** `Accept`, `X-Key-Id`, `X-Signature-Version`, `X-Timestamp`, `X-Nonce` must each have **exactly one line**. HTTP field names are case-insensitive; header values follow published grammar.
4. **Signature carrier:** `X-Signature` must also have **exactly one field line**, decoded into 32 bytes from **64 lowercase hex characters**. Null, missing, empty, duplicate, `"null"`, `"NULL"`, uppercase hex, Base64, or wrong length are all rejected.
5. **Key/profile:** `X-Key-Id` is a **public identifier**, not a secret. The server looks up the matching secret in the credential store and verifies the credential is active and allowed for the audience, route, and version. The profile pins `HmacSHA256`, never letting clients pass arbitrary algorithms.
6. **Replay:** UTC ISO-8601 timestamp to seconds and unpadded Base64URL nonce of 24 random bytes; both must be **signed**. The server checks freshness (e.g., ±5 minutes) and atomically claims the nonce in a shared store.
7. **Canonical encoding:** lines are joined by `LF` (`0A`), the entire message is UTF-8 encoded with **no trailing LF**. Header names are lowercased. MAC = HMAC-SHA256 over canonical bytes, **full 32 bytes**, no truncation.

Canonical request:

```text
HMAC-COMPARE-V1
GET
https://api.example.test
/v1/accounts/A123/balance?currency=VND
accept:application/json
x-key-id:client-a-2026-11
x-signature-version:hmac-compare-v1
x-timestamp:2026-11-28T02:05:00Z
x-nonce:wJ0Npw6W_Q7tWbX8Fkp0SgABCdef0123
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

**`X-Signature` is excluded from the canonical message** because the MAC is the **result** of signing. However, omitting the signature itself from signing does **not** make the field optional: HTTP requests still strictly require **exactly one** signature to authenticate.

### Detecting Null Before Comparison Without Altering Signed Content

The server recomputes from the request:

```text
expectedMacBytes = HMAC-SHA256(serverSecret, UTF8(canonicalRequest))
submittedText    = HTTP header X-Signature, exactly 1 field line
submittedBytes   = strictLowercaseHexDecode(submittedText), 32 bytes
valid            = MessageDigest.isEqual(expectedMacBytes, submittedBytes)
```

If `submittedText == null`, do not build `submittedBytes`; return authentication failure. **Never** substitute `SHA-256(empty)`, a 32-byte zero array, a “default” signature, or the HMAC of an empty string for `null` and treat it as valid. Also never call `MessageDigest.isEqual(null, null)`: even though an equality API may treat two null references as equal, **null is not a verified MAC**.

A request with a single `X-Signature` carrying a valid signature for a **different method, query, or body** must still be rejected. Proper MAC byte comparison detects integrity violations, provided **canonicalization across client, gateway, server, and business handler** stays consistent.

## 6. Java 17+ Example: Checking Null and Verifying HMAC Safely

The code below is **a standalone Java 17 class** demonstrating:

- Preserving **each HTTP field line** in `List<Header>` to detect missing/duplicate headers case-insensitively.
- Never dereferencing `null` signatures; rejecting empty strings, `"null"`, and anything other than **64 lowercase hex**.
- Never letting clients pick the algorithm: server uses `Mac.getInstance("HmacSHA256")` and the secret authorized for that key ID/version.
- Building the canonical request from **actual received method/URI/headers/body**, recomputing the MAC, and comparing via `MessageDigest.isEqual(expected, supplied)`.
- Claiming the nonce only after a valid MAC; after authentication, **authorization** at the handler remains mandatory.

**Clearly stated limits:** `Request` in the code simulates a snapshot supplied by a **trusted HTTP adapter**. A real adapter must validate HTTP framing, `Host`/`:authority`, duplicate signed headers **before framework coalescing**, canonical target, `Content-Encoding`, and any fields affecting semantics. The demo picks **a bodyless GET endpoint** to keep focus on null signatures; it is not a general-purpose HTTP parser. `NonceStore` in `main` is in-memory merely to illustrate replay without TTL or cross-machine sync.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class NullSignatureVerifierDemo {
    private static final String VERSION = "hmac-compare-v1";
    private static final String ORIGIN = "https://api.example.test";
    private static final String TARGET =
            "/v1/accounts/A123/balance?currency=VND";
    private static final HexFormat HEX = HexFormat.of();
    private static final Duration MAX_SKEW = Duration.ofMinutes(5);
    private static final Duration NONCE_TTL = Duration.ofMinutes(11);
    private static final Set<String> REQUIRED = Set.of(
            "accept", "x-key-id", "x-signature-version",
            "x-timestamp", "x-nonce", "x-signature");

    public record Header(String name, String value) {}

    // Preserves raw field lines; body snapshot is defensively copied.
    public record Request(
            String method, String rawTarget, String trustedOrigin,
            List<Header> headers, byte[] body) {
        public Request {
            headers = headers == null ? null : List.copyOf(headers);
            body = body == null ? null : body.clone();
        }
        @Override public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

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
        // Production: atomic insert-if-absent, shared store and TTL.
        boolean claim(String keyId, String nonce, Duration ttl);
    }

    private static String stripOws(String value) {
        if (value == null) {
            throw new IllegalArgumentException("Null field value");
        }
        int begin = 0, end = value.length();
        while (begin < end &&
                (value.charAt(begin) == ' '
                        || value.charAt(begin) == '\t')) begin++;
        while (end > begin &&
                (value.charAt(end - 1) == ' '
                        || value.charAt(end - 1) == '\t')) end--;
        return value.substring(begin, end);
    }

    // Do not use getHeader/firstValue as they can hide duplicates.
    public static Map<String, String> readRequiredHeaders(
            List<Header> rawLines) {
        if (rawLines == null) {
            throw new IllegalArgumentException("Headers unavailable");
        }
        Map<String, String> found = new HashMap<>();
        for (Header line : rawLines) {
            if (line == null || line.name() == null
                    || !line.name().matches("[A-Za-z0-9-]{1,128}")
                    || line.value() == null) {
                throw new IllegalArgumentException("Malformed header line");
            }
            for (int i = 0; i < line.value().length(); i++) {
                char c = line.value().charAt(i);
                // Demo uses ASCII only; forbid CR/LF/control and obs-text.
                if ((c < 0x20 && c != '\t') || c > 0x7E) {
                    throw new IllegalArgumentException("Unsafe header");
                }
            }
            String name = line.name().toLowerCase(Locale.ROOT);
            if ("content-encoding".equals(name)) {
                throw new IllegalArgumentException("Unexpected encoding");
            }
            if (REQUIRED.contains(name)) {
                String value = stripOws(line.value());
                // putIfAbsent does not mask duplicates: value is non-null.
                if (found.putIfAbsent(name, value) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate signed header: " + name);
                }
            }
        }
        if (!found.keySet().equals(REQUIRED)) {
            throw new IllegalArgumentException(
                    "Missing required signed header");
        }
        return Map.copyOf(found);
    }

    private static byte[] canonicalBytes(
            Request request, Map<String, String> fields)
            throws GeneralSecurityException {
        String emptyBodyDigest = HEX.formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(request.body()));
        String message = String.join("\n",
                "HMAC-COMPARE-V1",
                request.method(),
                ORIGIN,
                request.rawTarget(),
                "accept:" + fields.get("accept"),
                "x-key-id:" + fields.get("x-key-id"),
                "x-signature-version:"
                        + fields.get("x-signature-version"),
                "x-timestamp:" + fields.get("x-timestamp"),
                "x-nonce:" + fields.get("x-nonce"),
                emptyBodyDigest);
        return message.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] macSha256(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    public static boolean verify(
            Request request, CredentialStore credentials,
            NonceStore nonces, Clock clock)
            throws GeneralSecurityException {
        if (request == null || credentials == null || nonces == null
                || clock == null || request.method() == null
                || request.rawTarget() == null
                || request.trustedOrigin() == null
                || request.body() == null) {
            return false;
        }

        if (!"GET".equals(request.method())
                || !TARGET.equals(request.rawTarget())
                || !ORIGIN.equals(request.trustedOrigin())
                || request.body().length != 0) {
            return false;
        }

        final Map<String, String> fields;
        try {
            fields = readRequiredHeaders(request.headers());
        } catch (IllegalArgumentException ex) {
            // Missing/duplicate/null header: fail closed, no NPE.
            return false;
        }

        String signatureHex = fields.get("x-signature");
        // Explicit null check even though parser requires all headers.
        if (signatureHex == null
                || !signatureHex.matches("[0-9a-f]{64}")) {
            return false; // empty, "null", Base64, uppercase, wrong length.
        }
        byte[] receivedMac = HEX.parseHex(signatureHex); // 32 bytes.

        String keyId = fields.get("x-key-id");
        String version = fields.get("x-signature-version");
        String timestampText = fields.get("x-timestamp");
        String nonce = fields.get("x-nonce");
        if (!"application/json".equals(fields.get("accept"))
                || !keyId.matches("[A-Za-z0-9._-]{1,128}")
                || !VERSION.equals(version)
                || !nonce.matches("[A-Za-z0-9_-]{32}")) {
            return false;
        }

        // Nonce is unpadded base64url of strictly 24 random bytes.
        try {
            byte[] nonceBytes = Base64.getUrlDecoder().decode(nonce);
            if (nonceBytes.length != 24
                    || !Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(nonceBytes).equals(nonce)) {
                return false;
            }
        } catch (IllegalArgumentException invalid) {
            return false;
        }

        Instant issuedAt;
        try {
            issuedAt = Instant.parse(timestampText);
        } catch (DateTimeParseException invalid) {
            return false;
        }
        if (issuedAt.getNano() != 0
                || !issuedAt.toString().equals(timestampText)
                || Duration.between(clock.instant(), issuedAt)
                        .abs().compareTo(MAX_SKEW) > 0) {
            return false;
        }

        Credential key = credentials.find(keyId);
        if (key == null || !key.active() || !keyId.equals(key.keyId())
                || !ORIGIN.equals(key.audience())
                || key.allowedVersions() == null
                || !key.allowedVersions().contains(VERSION)
                || key.allowedTargets() == null
                || !key.allowedTargets().contains(TARGET)) {
            return false;
        }
        byte[] secret = key.secret();
        if (secret == null || secret.length < 32) {
            return false; // Demo key policy.
        }

        byte[] expectedMac = macSha256(
                secret, canonicalBytes(request, fields));
        if (expectedMac.length != 32 || receivedMac.length != 32) {
            return false;
        }
        // Expected has fixed length and sits as first argument.
        if (!MessageDigest.isEqual(expectedMac, receivedMac)) {
            return false;
        }

        // Claim nonce only after valid MAC, no side effects before this.
        return nonces.claim(keyId, nonce, NONCE_TTL);
        // After true: authorization on resource A123 remains mandatory.
    }

    private static Request signForDemo(
            byte[] secret, Instant now, SecureRandom random)
            throws GeneralSecurityException {
        byte[] nonceBytes = new byte[24];
        random.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);
        String timestamp = now.truncatedTo(ChronoUnit.SECONDS).toString();
        String keyId = "client-a-2026-11";
        List<Header> lines = new ArrayList<>(List.of(
                new Header("Accept", "application/json"),
                new Header("X-Key-Id", keyId),
                new Header("X-Signature-Version", VERSION),
                new Header("X-Timestamp", timestamp),
                new Header("X-Nonce", nonce)));

        Request draft = new Request(
                "GET", TARGET, ORIGIN, lines, new byte[0]);
        Map<String, String> signedFields = Map.of(
                "accept", "application/json",
                "x-key-id", keyId,
                "x-signature-version", VERSION,
                "x-timestamp", timestamp,
                "x-nonce", nonce);
        byte[] signature = macSha256(
                secret, canonicalBytes(draft, signedFields));
        lines.add(new Header("X-Signature", HEX.formatHex(signature)));
        return new Request("GET", TARGET, ORIGIN, lines, new byte[0]);
    }

    // For testing missing, null, or malformed signatures.
    private static Request replaceSignature(
            Request original, boolean omit, String newValue) {
        List<Header> updated = new ArrayList<>();
        for (Header h : original.headers()) {
            if (!"X-Signature".equalsIgnoreCase(h.name())) {
                updated.add(h);
            }
        }
        if (!omit) updated.add(new Header("X-Signature", newValue));
        return new Request(original.method(), original.rawTarget(),
                original.trustedOrigin(), updated, original.body());
    }

    public static void main(String[] args) throws Exception {
        SecureRandom rng = new SecureRandom();
        byte[] secret = new byte[32]; // Test secret, never log.
        rng.nextBytes(secret);
        Credential key = new Credential(
                "client-a-2026-11", secret, true, ORIGIN,
                Set.of(VERSION), Set.of(TARGET));
        CredentialStore credentials = id ->
                key.keyId().equals(id) ? key : null;

        // In-memory demo: atomic in one JVM, NO TTL/distribution.
        Set<String> used = ConcurrentHashMap.newKeySet();
        NonceStore nonces = (id, nonce, ttl) ->
                used.add(id + ":" + nonce);
        Clock clock = Clock.systemUTC();
        Request good = signForDemo(secret, clock.instant(), rng);

        // Invalid requests must not claim nonces.
        System.out.println("Missing: " + verify(
                replaceSignature(good, true, null),
                credentials, nonces, clock)); // false
        System.out.println("Null: " + verify(
                replaceSignature(good, false, null),
                credentials, nonces, clock)); // false
        System.out.println("Empty: " + verify(
                replaceSignature(good, false, ""),
                credentials, nonces, clock)); // false
        System.out.println("Literal null: " + verify(
                replaceSignature(good, false, "null"),
                credentials, nonces, clock)); // false
        System.out.println("Wrong MAC: " + verify(
                replaceSignature(good, false, "0".repeat(64)),
                credentials, nonces, clock)); // false

        System.out.println("Good request: " + verify(
                good, credentials, nonces, clock)); // true
        System.out.println("Replay: " + verify(
                good, credentials, nonces, clock)); // false

        // Two X-Signature headers (differing in case) must be rejected.
        List<Header> duplicated = new ArrayList<>(good.headers());
        duplicated.add(new Header("x-signature", "0".repeat(64)));
        Request duplicateRequest = new Request(
                good.method(), good.rawTarget(), good.trustedOrigin(),
                duplicated, good.body());
        System.out.println("Duplicate: " + verify(
                duplicateRequest, credentials, nonces, clock)); // false
    }
}
```

### Breakdown of Null-Signature Handling in the Code

| Step | Code / Meaning | Outcome if Signature Is Missing |
| --- | --- | --- |
| Collect field lines | `readRequiredHeaders(request.headers())` | Missing `x-signature` leaves required set incomplete → reject. |
| Null value check | `line.value() == null` | Reject without running `trim`/regex on null. |
| Duplicate check | `found.putIfAbsent(name, value) != null` | Two `X-Signature` headers are rejected, even with identical values. |
| Retrieve signature | `fields.get("x-signature")` | Re-checked for null via defense in depth. |
| Encoding check | `[0-9a-f]{64}` | `""`, `"null"`, uppercase hex, Base64, wrong-length MACs are all blocked. |
| Decode bytes | `HEX.parseHex(signatureHex)` | Runs only when signature has valid format. |
| Compute expected MAC | `Mac.init(secret)`, `doFinal(canonicalBytes)` | Runs only with valid credential and proper body/route policy. |
| Compare MACs | `MessageDigest.isEqual(expectedMac, receivedMac)` | Runs only on two 32-byte MAC arrays; does not stop on first differing byte. |
| Replay | `nonces.claim(keyId, nonce, NONCE_TTL)` | Never runs on missing/invalid signatures, preventing bogus requests from burning nonces. |

**Inspect null and duplicate conditions carefully:** Java’s `Map.putIfAbsent` has special semantics when the previous value is `null`; therefore `readRequiredHeaders` **forbids null values before inserting into the map**. Without that check, a key mapped to null could be overwritten by `putIfAbsent` without being flagged as duplicate. That is why parser invariants must be explicit, using `Map<String,String>` **only after checking raw field lines**.

### Safe Error Handling in the Application

In the example, `verify` returns `false` for missing, duplicate, syntactically invalid, or MAC-mismatched signatures. A real service should classify errors internally for operations, while keeping external responses **free of secrets, expected MACs, or key-enumeration details**. Errors from `CredentialStore`, `NonceStore`, or the JCA provider **must never** become `true`; callers must fail closed, typically returning a service error per policy.

The simulated code does not implement full HTTP parsing/authorization. Nor does it run timing benchmarks: **output only proves functional correctness** of null handling, strict encoding, and MAC comparison. Timing evaluation requires a threat model, real deployment environment, and reliable measurement methodology—not a single printed nanosecond number.

## 7. Anti-Patterns Around Null Signatures and Constant-Time Comparison

### Anti-pattern A: Comparing With `String.equals` or `Arrays.equals`

```java
// No proper timing guarantee for verifying secret MACs.
return submittedSignatureHex.equals(expectedSignatureHex);
```

Beyond `NullPointerException` risk, this conflates **text encoding** with **raw MAC byte identity**. For instance, lowercase and uppercase hex describe the same bytes yet are different strings; the demo profile intentionally mandates lowercase and checks explicitly. For proper-length MACs, parse hex and call `MessageDigest.isEqual(expectedBytes, submittedBytes)`.

### Anti-pattern B: Converting Null Into a “Default” Valid MAC

```java
// WRONG: masking absence by substituting expected signature.
String provided = rawSignature == null
        ? expectedSignatureHex : rawSignature;
return provided.equals(expectedSignatureHex);
```

This snippet lets a null signature **authenticate successfully**. Never use the expected MAC as a default fallback when the client omitted data.

### Anti-pattern C: Replacing Null With 32 Zero Bytes and Proceeding

```java
// No need to fabricate a dummy MAC just to handle null.
byte[] received = rawSignature == null
        ? new byte[32] : HEX.parseHex(rawSignature);
```

While this **does not itself create a bypass** if subsequent comparison is proper, it provides no needed benefit in this profile, obscures input errors, and misleads developers into thinking “constant-time on null” is the goal. The cleaner rule: **reject null early**; apply constant-time comparison only to syntactically valid 32-byte MACs.

In highly specialized threat models, systems may perform **dummy work/dummy keys** to smooth out nonexistent-key lookups. That is a **pipeline-wide** side-channel concern and should not be added solely for null signatures. Dummy work must never validate a request, grant identity, or claim nonces, and must not be marketed as guaranteeing strictly constant wall-clock time.

### Anti-pattern D: Checking Only for Null Before `parseHex`

```java
if (signature != null) {
    byte[] bytes = HEX.parseHex(signature); // Can still throw!
    ...
}
```

The input may be `""`, `"null"`, `"hello"`, odd-length hex, or contain characters outside `[0-9a-f]`. Validate **exact length and alphabet** first. If a profile uses Base64, it likewise needs a strict decoder and canonical padding/encoding rules rather than trying “hex, then Base64.”

### Anti-pattern E: Bypassing Null When an Endpoint Supports Multiple Auth Methods

```java
// Dangerous when fallback lacks rules and scoping:
if (hmacSignature == null) {
    return verifySomeOtherUntrustedHeader(request);
}
```

If an endpoint mandates HMAC, missing `X-Signature` must fail. If an endpoint intentionally accepts both HMAC and Bearer tokens, it needs an **explicit authentication policy** governing schemes, precedence, scopes, duplicate credentials, and downgrade prevention. Never use null as a “flag to pick a weaker algorithm.”

### Anti-pattern F: Overly Detailed Error Logging

```text
WARN HMAC failed: supplied=null,
expected=91e4...,
secret=base64:...
```

Never log expected HMACs, shared secrets, or sensitive bodies. Even full supplied signatures should not be logged: an attacker could replay a signature while valid, or logs might leak externally. Log **error categories** like `MISSING_SIGNATURE`, `BAD_SIGNATURE_FORMAT`, `MAC_MISMATCH`, or `REPLAY` alongside bounded/filtered request IDs, routes, and signature versions per security and retention policy.

## 8. When Signatures Disappear Across Proxies/Gateways

A `null` signature does not always mean the client **intentionally omitted the header**. At the backend, a signature can also be missing because:

- A reverse proxy or API gateway **stripped `X-Signature`** via header allowlists.
- A service mesh or middleware renamed headers, moved `X-Signature` into an `Authorization` field, or dropped `X-` prefixed headers.
- The client sent `Authorization: HMAC ...` while the backend only checked `X-Signature` (or vice versa).
- Code looked up `"X-Signature"` in a case-sensitive `Map`, whereas HTTP/2 typically transmits lowercase field names.
- A framework received two duplicate headers and rejected, or an upstream layer dropped/merged them so the backend lost the true state.
- A browser/WebSocket/gateway or SDK rebuilt a request across a redirect without forwarding credentials to a new origin—dropping credentials there can actually be **security-appropriate** to prevent leakage.

What to do when this happens:

1. **Never bypass HMAC when the backend sees a null signature.** Misconfigured gateways are no excuse to accept unauthenticated requests.
2. Define a **single verification owner**: either the gateway verifies before stripping headers, or the backend verifies over intact headers/body/URI per contract.
3. If the gateway verifies, the backend trusts identity/scope/route passed by the **authenticated gateway** over a secured internal channel; strip client-supplied headers like `X-Verified-Client` from the Internet and block direct bypasses.
4. If the backend verifies, the gateway must **preserve the signature**, signed headers, raw request target, and body snapshot per contract. Never trust client-supplied `X-Original-URI`.
5. Test identical requests across **HTTP/1.1 and HTTP/2** through the real ingress, CDN, service mesh, and backend; verify header counts at every hop in a **test environment**.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant V as HMAC verifier
    participant H as Handler

    C->>G: GET + X-Signature + signed metadata
    G->>G: Validate parsing, duplicate fields, trusted route
    alt Gateway drops X-Signature without verifying
        G->>V: GET without X-Signature
        V-->>C: Authentication failure
        Note over V,H: No verified identity, handler not invoked
    else Headers match contract
        G->>V: Signed request + trusted snapshot
        V->>V: Strict parse, HMAC compare
        V->>V: Check timestamp + nonce
        alt Invalid / replay
            V-->>C: Authentication failure
        else Verified
            V->>H: Authenticated caller + request snapshot
            H->>H: Authorization
            H-->>C: HTTP response
        end
    end
```

### GET Caching Can Also Bypass Verification

GET requests are often cacheable. If a CDN serves a sensitive response from cache **before the request reaches the HMAC verifier**, whether `X-Signature` is null at the backend becomes irrelevant: **the backend never saw the request**. For balances or private documents, configure **no shared caching**, consider `Cache-Control: no-store`, test cache keys/authorization scopes, and place the enforcement point ahead of cache hits.

## 9. Timing Side Channels Beyond MAC Comparison

Constant-time comparison is **a narrow defensive layer**. Other timing branches remain observable:

| Stage | May Vary Timing? | What to Control |
| --- | --- | --- |
| Parse `X-Signature` null/empty/64 hex. | Yes, missing requests skip decode/HMAC. | Generally acceptable: presence/absence and length are public data. |
| Check whether key ID exists. | Yes, store lookup for missing vs. active key differs. | Curb enumeration via errors/responses, rate limits; assess threat model if timing smoothing is needed. |
| Secret/KMS lookup or key rotation. | Yes, depends on network/cache/status. | Never leak secrets, avoid unsafe fallbacks, fail closed. |
| Body/URI/header canonicalization. | Yes, time depends on data length and parser. | Define contract, enforce size caps, avoid parser ambiguity. |
| `MessageDigest.isEqual` on 32-byte MACs. | Designed to avoid stopping by first wrong byte content. | Pass **32-byte expected** first and 32-byte decoded MAC second. |
| Check nonce store. | Yes, fresh vs. used nonces may follow different paths. | Atomic claim, TTL, rate limiting; never claim on wrong MAC. |
| Authorization and business logic. | Yes, permissions and resources may process differently. | Run only after authentication; apply resource/identity-hiding policy. |

**Never test constant-time by running one `System.nanoTime()` loop and declaring “safe.”** JIT, GC, CPU frequency, schedulers, network, branch predictors, and caches introduce massive noise; timing evaluation demands statistics, a threat model, and rigorous methodology. In this lesson, functional tests for **null/format/length/duplicate/MAC mismatch** plus proper API usage come first.

### HTTP Error Response Considerations

- **Missing or invalid HMAC signature:** typically an authentication failure, often returning `401 Unauthorized` per API contract. When using `401`, handle `WWW-Authenticate` per the designed authentication scheme/challenge rather than inventing an incompatible challenge header.
- **Malformed HTTP request or abnormal header framing:** ingress may return `400 Bad Request` prior to authentication.
- **Valid HMAC, caller lacks permission to read account:** `403 Forbidden` or appropriate resource-hiding policy.
- **Secret store or nonce store unavailable:** emit appropriate operational error, but **never let the request pass**.

Do not try to achieve “equal timing for all errors” by skipping syntax/key checks or letting every request reach the business handler. The objective is **preventing secret data leaks during MAC comparison**, avoiding sensitive credential disclosure, and rejecting all unauthenticated requests.

## 10. Test Matrix for Null Signatures and Constant-Time Comparison

A **golden fixture** suite should include **test-only** key bytes, method, raw target, signed headers (including field-line counts), body bytes, canonical UTF-8 bytes, expected 32-byte/64-lowercase-hex MAC, input signature, and verdict. When testing `null`/malformed inputs, include both **parser/HTTP adapter tests** and **HMAC verifier tests** so proxy-coalesced headers are never missed.

| Case | Expected Result |
| --- | --- |
| One valid signature, active key, fresh timestamp, unused nonce, valid route. | MAC PASS, replay PASS, proceed to authorization. |
| No `X-Signature` in request. | **Reject**; do not call `parseHex`, claim nonce, or invoke business logic. |
| HTTP adapter produces `Header("X-Signature", null)`. | **Reject**; never throw NPE out of `matches`/`trim` to handler. |
| Empty `X-Signature:` value. | Reject due to wrong length. |
| `X-Signature:   ` containing only SP/HTAB. | Empty after OWS stripping; reject. |
| `X-Signature: null` or `"null"`. | Reject: literal text is not a MAC. |
| `X-Signature` contains 63 or 65 hex characters. | Reject because length is not 64. |
| `X-Signature` has `G`, `+`, `/`, `=`, or non-hex chars. | Reject; no Base64 fallback. |
| **Uppercase** 64-hex signature. | Reject because profile accepts lowercase hex only. |
| Signature of 64 `'0'` characters. | **Parser PASSES**, but **MAC FAILS** at `MessageDigest.isEqual`. |
| 32-byte MAC wrong at first byte. | Reject during MAC comparison. |
| 32-byte MAC wrong only at last byte. | Reject during MAC comparison; never use early-exit byte compare. |
| Two `X-Signature` headers with identical value as `X-Signature` and `x-signature`. | Reject duplicate; do not pick first/last. |
| Two differing `X-Signature` headers; one valid, one invalid. | Reject duplicate; **never try the remaining value**. |
| Proxy merges two signatures into `sigA,sigB`. | Reject as non-canonical format; fix check at ingress. |
| Change only signature without changing signed fields. | Bad MAC; key/nonce not claimed by bad-MAC request. |
| Change path, `currency=VND`, `Accept`, or key ID while keeping signature. | Canonical differs or route/credential policy rejects. |
| Change signature version while keeping old MAC. | Reject; do not downgrade to weaker HMAC. |
| Nonexistent or revoked Key ID. | Reject; do not scan other keys for a MAC match. |
| Timestamp outside ±5-minute window. | Reject even if signature matches. |
| Replay intact request with valid MAC and already-claimed nonce. | MAC may match, **replay FAILS**. |
| Nonce store / credential store failure. | **Fail closed**; return no verified identity. |
| Valid MAC and nonce, caller lacks permission on `A123`. | Authentication PASSES; authorization FAILS. |
| Gateway strips `X-Signature` before backend verification. | Backend rejects; caught as misconfiguration in integration tests. |
| CDN serves cached balance response before auth. | Flagged as **auth/cache policy bypass**; valid backend verifier code alone is insufficient. |

### Testing MAC Value Comparison by Byte, Not by Time

In unit tests, given a 32-byte expected MAC, flip **the first byte** and **the last byte** in copies:

```java
import java.security.MessageDigest;
import java.util.Arrays;

byte[] expected = new byte[32]; // Real fixture has expected HMAC.
byte[] wrongFirst = expected.clone();
byte[] wrongLast = expected.clone();
wrongFirst[0] ^= 0x01;
wrongLast[31] ^= 0x01;

assert !MessageDigest.isEqual(expected, wrongFirst);
assert !MessageDigest.isEqual(expected, wrongLast);
assert MessageDigest.isEqual(expected, expected.clone());
```

These assertions verify **functional comparison correctness** only; they **do not prove** strictly constant wall-clock execution. In a real system, the expected MAC input must come from `HmacSHA256` and a properly provisioned secret, not an all-zero array as in this simple comparison test.

### Practice Exercises

1. Run `NullSignatureVerifierDemo`. Record outputs for **Missing**, **Null**, **Empty**, **Literal null**, **Wrong MAC**, and **Good request**; explain why only the last claims a nonce.
2. Modify the test harness to pass `String.valueOf((Object) null)` as the signature. Prove the string `"null"` **does not become a valid signature**.
3. Replace a single `X-Signature` with two field lines differing in case, one valid MAC and one wrong MAC. Verify `readRequiredHeaders` rejects before choosing either MAC.
4. Create a test fixture with a valid 32-byte MAC. Flip the first byte and last byte in two copies and verify `MessageDigest.isEqual` returns `false` for both.
5. Test wrong lengths (63/65 hex characters) and a Base64 string. Explain why the profile rejects before parsing rather than guessing encodings.
6. Resend the exact authenticated request a second time. Observe the signature still has a **valid HMAC** yet `NonceStore.claim` rejects the replay. Then generate a fresh nonce/timestamp and re-sign per contract.
7. Simulate a backend receiving no `X-Signature` because a gateway stripped it; identify where verification must live and propose how to pass verified identity over a trusted channel if the gateway verifies.
8. Have a caller with a valid HMAC request an account owned by another tenant. Prove **authorization** rejects even though `MessageDigest.isEqual` returns `true`.
9. Audit a codebase using `Arrays.equals` or `String.equals` for MACs. Replace it with strict decoding and `MessageDigest.isEqual`; explain why replacing one function does not prove “every path is constant-time.”

## 11. Implementation Checklist for Null Signature Handling

- [ ] Endpoints requiring HMAC must **fail closed** when signature is missing/null/empty; no default signatures, anonymous fallbacks, or bypasses.
- [ ] Define **one published carrier header** (`X-Signature` or specific `Authorization` format); do not mix undefined formats.
- [ ] At ingress where raw field lines are visible, require **strictly one signature header case-insensitively**; reject duplicates even with identical values.
- [ ] Check for null **before** trimming, regex matching, decoding, or comparing; distinguish Java null from literal `"null"`.
- [ ] Pin signature encoding and length: e.g., **64 lowercase hex → exact 32 bytes** for HmacSHA256.
- [ ] Reject Base64, uppercase hex, out-of-alphabet characters, and off-profile lengths; never auto-fall back to other encodings or algorithms.
- [ ] Compute expected MAC from a **trusted secret** and canonical method, target, audience, signed headers, and body digest; never trust client-declared expected MACs/headers.
- [ ] Use `MessageDigest.isEqual(expectedMac32, receivedMac32)` on **two right-length byte arrays**, never comparing MAC strings with `equals`.
- [ ] Do not treat constant-time comparison as a guarantee for **all request verification**; assess timing/key enumeration under a dedicated threat model.
- [ ] Validate key ID, signature version, route, tenant, revocation, and key rotation; never fall back on algorithms or scan all keys to “rescue” an invalid signature.
- [ ] Timestamp/nonce are inside the canonical string and checked for freshness, with **atomic nonce claim** in shared storage with TTL.
- [ ] Never claim nonces or invoke business handlers when signature is null/malformed/mismatched; store/provider outages must fail closed.
- [ ] Proxies/gateways preserve signatures per contract or verify prior to stripping, secure verified identity, and block spoofed forwarding headers.
- [ ] Include negative tests across HTTP/1.1, HTTP/2, gateways, caches, duplicate headers, and canonical URL/body transforms.
- [ ] Never log secrets, expected MACs, full supplied MACs, or sensitive bodies; return appropriate authentication/authorization responses.
- [ ] After HMAC, **resource-level authorization**, business validation, and HTTPS/TLS server authentication remain mandatory.

**Key takeaway:** For **null signatures**, the safe action is **rejecting the request before decoding or comparing**. Constant-time comparison **does not require** substituting a fake MAC for null; it matters when comparing **two syntactically valid, equal-length MACs** so mismatched byte positions are not leaked. A sound HMAC verifier must combine strict header parsing, `MessageDigest.isEqual`, secret/key policies, canonical requests, timestamp/nonce, gateway controls, and **authorization**—never mistaking a single comparison function for the entire authentication mechanism.

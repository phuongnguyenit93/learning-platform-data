# Nonce field in the Authorization header for HMAC HTTP request authentication

## Learning objectives

After this lesson, you can:

- Explain **`nonce` as an authentication parameter inside the `Authorization` header** of a custom-defined HMAC scheme, distinct from a nonce in a query string, JSON body, or separate `X-Nonce` header.
- Design `Authorization: HMAC-V1 ... nonce="..." ...` syntax with **a single required nonce field**, quoting rules, alphabet, length, duplicate-parameter detection, and case-insensitive scheme/parameter name handling.
- Distinguish **16 random nonce bytes**, **128-bit value space**, and **22 unpadded Base64URL characters**, and know why checking for 22 characters **is insufficient** without canonical decoding/re-encoding.
- Understand that **parsing a nonce does not prove its security validity**: only after the nonce enters the canonical request, the HMAC matches, and the nonce store claim succeeds can the request be said to have passed the replay gate.
- Write Java 17+ to **create and parse the Authorization header**, recompute HMAC-SHA256 from the incoming request, validate format, and compare MACs with `MessageDigest.isEqual`.
- Prevent discrepancies from **duplicate Authorization/nonce parameters**, proxies/gateways dropping headers or rewriting signed fields, cross-replica nonce replay, insufficient TTLs, and split namespaces on key rotation.
- Distinguish **authentication**, **replay protection**, **idempotency**, and **authorization**, producing a test matrix from parser to backend.

**Context:** This lesson belongs to the **Authorization header** chapter, **Nonce field** topic, in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module explores HTTP request authentication via **HMAC with a shared secret**, a canonical request containing method, URI, headers, and/or body per contract, signature verification, timestamp/nonce anti-replay, key rotation, proxy/gateway testing, and distinguishing authentication from authorization. This lesson focuses on **the position, syntax, and semantics of the nonce within the Authorization header itself** — not merely generating nonces or using a nonce store.

> **Convention:** `HMAC-V1` and the `auth-params` below are a **custom illustrative protocol**, not a universal wire format across all HMAC APIs. Client and verifier must share a published contract; never assume an SDK or gateway automatically understands `HMAC-V1`.

## 1. Why can the nonce live directly inside the Authorization header?

HTTP `Authorization` carries the client's authentication credentials under an **authentication scheme**. For example, a custom scheme can place all HMAC information inside **one header**:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-2026-001
Authorization: HMAC-V1 client="partner-17", keyid="k2", ts="<unix-seconds>", nonce="<22-char-base64url>", sig="<43-char-base64url>"

{"orderId":"O-42","amountMinor":120000}
```

Strings with `<...>` are **placeholders**, not valid signed requests.

The nonce portion is a **parameter** inside the Authorization credential:

```text
Authorization: HMAC-V1 client="...", keyid="...", ts="...", nonce="...", sig="..."
                   │         │           │         │          │          │
                   │         │           │         │          │          └─ HMAC tag
                   │         │           │         │          └─ nonce field
                   │         │           │         └─ signing time
                   │         │           └─ key version
                   │         └─ client claim (untrusted before HMAC)
                   └─ authentication scheme
```

**A nonce is neither a password nor a secret.** It is a per-attempt distinguishing value chosen by the client, **HMAC-bound**, and recorded by the **nonce store** after verification. If the full Authorization header is exposed within the validity window, an attacker can attempt to replay the request verbatim; **do not log raw headers** just because the nonce itself is non-secret data.

### Two valid layouts when contracted

| Layout | Example | What must be agreed upon |
| --- | --- | --- |
| **Inside Authorization** (this lesson) | `Authorization: HMAC-V1 ... nonce="N" ...` | Scheme/auth-param parser, unique parameter, nonce text entering canonical |
| Separate header | `X-Nonce: N` with `X-Signature: S` | Header cardinality, field name casing, how separate headers are signed |

The two protocols **are not automatically compatible**. If the client sends the nonce inside Authorization, the verifier must never silently grab an external `X-Nonce` as a substitute source. Conversely, middleware that copies nonce from Authorization to `X-Nonce` while the backend prioritizes the external header can create a **parser differential**.

### What does a nonce field actually signify?

When a client sends `nonce="N"`, it asserts: “Here is the nonce value I included in the signing input for this request.” The server must check that **N has the same canonical representation**, **HMAC actually covers N**, and **N has not yet been accepted in the replay namespace**. None of these three steps follows merely from the field's presence.

## 2. Defining the `HMAC-V1` wire contract for the nonce field

To avoid ambiguous interpretations, we pick a **narrow versioned profile**:

```text
Authorization: HMAC-V1 client="<client-id>", keyid="<key-id>", ts="<epoch-seconds>", nonce="<nonce-b64url>", sig="<tag-b64url>"
```

Specific constraints:

| Component | Rule |
| --- | --- |
| Header name | `Authorization`; **exactly one occurrence** on incoming HTTP request |
| Authentication scheme | `HMAC-V1`; **case-insensitive** scheme name, normalized to `hmac-v1` when signing |
| Parameter names | `client`, `keyid`, `ts`, `nonce`, `sig`; **case-insensitive** names, canonicalized to semantic names |
| Parameter count | **Exactly 5**, none missing, none extra, no duplicates even with different casing |
| Order | Profile serializer/parser accepts fixed order `client, keyid, ts, nonce, sig` |
| Delimiters | Exactly `, ` (comma then one space), one space after scheme |
| Values | **Quoted values** with `"`; narrow ASCII allowlist, forbidding escapes/backslashes/CR/LF |
| `client` and `keyid` | `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`; **case-sensitive values** |
| `ts` | Unix epoch seconds as ASCII decimal `[1-9][0-9]{0,11}`, within server clock window |
| **`nonce`** | **16 raw CSPRNG bytes → unpadded Base64URL exact 22 chars**, canonical decode/re-encode |
| `sig` | **32-byte** HMAC-SHA256 → unpadded Base64URL exact 43 chars, canonical |
| Shared secret | **Never appears in Authorization**; looked up from scoped key store/KMS |
| Algorithm | `HmacSHA256` fixed per server policy; no client `alg=none` |

**Clearly distinguish HTTP rules from profile rules:** under HTTP authentication, scheme and auth-param names are case-insensitive, and general auth-param syntaxes can permit more flexible whitespace/ordering/quoted-strings. This lesson **intentionally restricts to a single serialization** (aside from name casing) to ease testing and eliminate parser ambiguity. **Do not** infer from this profile that HTTP generally forbids other parameter orders or optional whitespace.

### The nonce field cannot appear twice

These strings **must be rejected**:

```http
Authorization: HMAC-V1 client="partner-17", keyid="k2", ts="1700000000", nonce="N1", nonce="N2", sig="S"
Authorization: HMAC-V1 client="partner-17", keyid="k2", ts="1700000000", nonce="N1", NONCE="N2", sig="S"
Authorization: HMAC-V1 client="partner-17", keyid="k2", ts="1700000000", sig="S"
```

`N1`, `N2`, and `S` are placeholders. Never pick the first or last nonce. A verifier taking `nonce=N1` while the replay store takes `nonce=N2` could **verify one value while claiming another**, defeating anti-replay.

**System requirement:** the parser returns **an immutable structure** containing one validated nonce text; both the canonical builder and the nonce store must use **that exact same value**.

## 3. Nonce field length: 16 bytes ≠ 22 characters

The profile uses a **CSPRNG** to generate **16 bytes** and encodes them as unpadded Base64URL.

```text
new SecureRandom().nextBytes(rawNonce[16])
                |
                v
rawNonce: 16 bytes = 128 random bits (assuming good RNG)
                |
                v
Base64URL without padding
                |
                v
nonceText: 22 ASCII characters
                |
                v
Authorization: ... nonce="<nonceText>" ...
```

**Why 22 characters?** 16 bytes consist of 5 groups of 3 bytes plus 1 remainder byte: 5×4 + 2 = **22** unpadded Base64 characters. With padding, it would be **24 characters ending in `==`**, which is forbidden by the profile.

| Data | Raw length | Unpadded Base64URL representation | Role |
| --- | ---: | ---: | --- |
| This profile's nonce | **16 bytes** | **22 chars** | Unique random data per window/scope |
| 12-byte nonce | 12 bytes | 16 chars | Out of profile, even if entropy suits another protocol |
| 24-byte nonce | 24 bytes | 32 chars | Out of profile |
| HMAC-SHA256 tag | **32 bytes** | **43 chars** | HMAC output used for verification |
| Hex nonce of 16 bytes | 16 bytes | 32 hex chars | Rejected when contract selects Base64URL |

Do not confuse **field length** with **entropy**. A 22-character nonce generated from a counter or timestamp can be trivial to predict; text length does not prove randomness. A UUIDv4 represents 16 bytes yet has only about **122 random bits** due to fixed version/variant bits, and its 36-character text with `-` dashes does not fit this grammar.

### An encoding-valid nonce is not necessarily a properly generated nonce

Example all-zero nonce:

```text
AAAAAAAAAAAAAAAAAAAAAA
```

It has **22 `A`s**, decodes to **16 zero bytes**, and satisfies the grammar. Yet if a client reuses this value on every signing attempt, the second request will be rejected by the replay gate. The verifier cannot “look” at nonce text to prove the client used a CSPRNG; it checks format, signature, **and observed uniqueness**.

## 4. Canonical Base64URL validation for the nonce parameter

The regex `[A-Za-z0-9_-]{22}` alone is insufficient. Because 16 bytes leave one remainder byte in Base64, the **4 low bits** in the final Base64 character must be 0 under canonical encoding. A lenient decoder can decode two distinct text strings into **the exact same 16 bytes**.

Example:

```text
Canonical, 16 zero bytes:
AAAAAAAAAAAAAAAAAAAAAA

Noncanonical pad bits, may decode to the same bytes:
AAAAAAAAAAAAAAAAAAAAAB
```

A solid validator:

1. Checks input is **non-null**, exactly 22 ASCII chars in the Base64URL alphabet.
2. Base64URL-decodes, requiring **exactly 16 bytes**.
3. Re-encodes using unpadded Base64URL.
4. Requires the re-encoded text to **strictly equal** the field text.
5. **Never normalizes** by fixing noncanonical text and feeding the repaired value into canonical HMAC. It must **reject**.

For 16 bytes, the final canonical character can only be one of **`A`, `Q`, `g`, `w`** (as only 2 data bits sit in the final position). This is a structural property of the format, **not** evidence of a weak RNG.

### Java strict decoder

```java
import java.util.Base64;
import java.util.regex.Pattern;

public final class NonceAuthParamFormat {
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Base64.Encoder BASE64URL =
            Base64.getUrlEncoder().withoutPadding();

    public static byte[] decode16Bytes(String nonceText) {
        if (nonceText == null || !NONCE.matcher(nonceText).matches()) {
            throw new IllegalArgumentException("Invalid nonce auth-param");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(nonceText);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException("Invalid Base64URL encoding");
        }
        if (bytes.length != 16 ||
                !BASE64URL.encodeToString(bytes).equals(nonceText)) {
            throw new IllegalArgumentException("Noncanonical nonce");
        }
        return bytes;
    }
}
```

**Important:** `String.equals` in the **re-encode check** compares only **the public representation of the nonce**, not a secret MAC. At HMAC verification time, compare **tag bytes** using `MessageDigest.isEqual`.

### Format error vs. already-used nonce

- `nonce=""`: missing value → **format reject**.
- `nonce="abc"`: too short → **format reject**.
- `nonce="<22 noncanonical chars>"`: invalid pad bits → **format reject**.
- `nonce="<22 canonical chars>"` already present in nonce store → **replay reject**, even though format and HMAC may be valid.
- Fresh 22-char canonical nonce with bad `sig` → **authentication reject**, **do not claim nonce**.

This distinction enables accurate metrics, HTTP status handling, and debugging.

## 5. Parsing Authorization: do not let the nonce be interpreted differently

An HTTP authentication header can contain multiple `auth-params`, commas, quotes, and case-insensitive names. Some naive parsers use:

```java
String[] fields = authorizationHeader.split(",");
```

That easily breaks on **quoted-strings** or escaped parameters in general protocols. If two parsing layers disagree, one side might sign `nonce=N1` while the other records `nonce=N2`.

In this lesson's **restricted profile**:

- Clients **always emit** exactly 5 auth-params in fixed order.
- Each value must match a narrow ASCII allowlist; **no escaped quotes, backslashes, or commas inside values**.
- The verifier uses a **full-match** parser or a state machine enforcing equivalent duplicate and grammar checks.
- Scheme/parameter names may vary in casing, yet nonce, client ID, and key ID **values are case-sensitive**.
- No extra parameters like `nonce2` or `algorithm` alter verifier policy.

### Harmful or ambiguous inputs

| Input | Why reject? |
| --- | --- |
| Two `Authorization` headers | One hop picks first, another picks last; must not merge |
| Two `nonce` params in one Authorization | Ambiguity between canonical builder and store |
| `nonce` and `NONCE` both present | Auth-param names are case-insensitive, effectively a duplicate |
| Unquoted `nonce=N` | Profile requires `nonce="N"` |
| `nonce="N,extra=..."` | Comma inside value is outside allowlist |
| `nonce="N\\"other"` | Backslash/escape is outside grammar |
| `nonce=""` | Empty nonce, no data |
| `nonce="N" , sig="S"` | Spacing outside profile serialization |
| `nonce="N"` with CR/LF | Header injection or invalid wire value |
| `nonce="N="` | Padding is forbidden |
| 32-char hex `nonce` text | Does not match 22-char Base64URL |
| Well-formatted but unsigned `nonce` | Can be swapped to bypass replay store |

**These are profile requirements, not a general claim that a valid HTTP auth-param can never contain escapes or vary in order.** If a system needs a more flexible parser, write grammar/normalization rules for every variant and test interoperability.

### Separating three kinds of identity

1. **Header name identity:** `Authorization` and `authorization` are the same HTTP header (matched case-insensitively).
2. **Auth-param name identity:** `nonce` and `NONCE` are the same parameter name.
3. **Nonce value identity:** `Abc...` and `abc...` are **two different values**; never lowercase or normalize values.

Confusing 2 and 3 is a very common way to introduce canonicalization or replay-detection bugs.

## 6. How must the nonce field be included in the canonical request?

If the server signs only method, URI, and body while **omitting the nonce**, an attacker can replace `nonce` inside Authorization with a fresh value while keeping the old HMAC tag. The replay store then sees an unseen value and may let the same request execute again.

**The right way:** after parsing Authorization, the verifier puts **the exact validated nonce text** into the canonical request alongside the other signed fields.

Contract `hmac-authorization-nonce-v1` for endpoint `POST /v1/orders`:

```text
hmac-authorization-nonce-v1
POST
/v1/orders
host:api.example.test
content-type:application/json
idempotency-key:order-2026-001
auth-scheme:hmac-v1
client:partner-17
keyid:k2
ts:<unix-seconds>
nonce:<base64url-22-chars>
body-sha256:<base64url-sha256-exact-raw-body>
```

**Byte rules:**

- Join lines with one **LF** byte (`0x0A`), with no trailing LF.
- Encode canonical text as **UTF-8 without BOM**.
- Line names are fixed and lowercase. `hmac-v1` is canonicalized from the scheme name, never letting the client force another algorithm.
- `client`, `keyid`, `ts`, and **`nonce`** are **parsed values**, without Authorization serialization quotes/commas.
- `sig` is **excluded from the signed message** to avoid a self-referential loop.
- `body-sha256` is computed from the **exact raw body bytes** consumed by the backend, never trusting a client-sent body hash.
- Method, target, Host/authority, Content-Type, and Idempotency-Key are signed because they affect processing destination/operation.
- The verifier **independently builds canonical bytes** from the received request plus parsed AuthClaims; never accept a client-sent “canonical” string and sign/verify over that.

### Example: altering a single nonce character

```text
Client signed:
nonce:Abc...A
sig:Base64URL(HMAC(secret, canonicalWithNonceA))

Attacker alters Authorization:
nonce:Abc...Q
sig:keeps old value
```

Even though the new nonce remains format-valid, server-side canonical bytes differ, the expected HMAC tag differs, and the verifier **rejects before claiming the new nonce**. This is the guarantee of signing the nonce. Never “verify HMAC first with a nonce normalized from old input” or let the nonce store use a different value than what was signed.

## 7. Client workflow for constructing Authorization with a nonce field

The client must **generate the nonce before computing the signature**, because the nonce is an input to the HMAC.

```mermaid
flowchart TD
    A["Client selects HTTPS endpoint, method, raw target"] --> B["Freeze signed headers and raw body bytes"]
    B --> C["Select provisioned clientId, keyId, and secret"]
    C --> D["Generate current timestamp and 16-byte CSPRNG nonce"]
    D --> E["Base64URL nonce -> 22 chars, validate contract"]
    E --> F["Build canonical bytes including nonce, excluding sig"]
    F --> G["HMAC-SHA256 secret + canonicalBytes"]
    G --> H["Base64URL tag -> 43 ASCII chars"]
    H --> I["Serialize single Authorization HMAC-V1"]
    I --> J["Send exact signed request over HTTPS"]
```

**Detailed workflow:**

1. Select published method/URI from trusted configuration. If a gateway rewrites path/Host, a contract must establish the verification point and trusted original data source.
2. Serialize the body once. Keep the exact `byte[]` for both hashing and HTTP sending; prevent interceptors from altering JSON, whitespace, or charset post-signing.
3. Obtain provisioned client/key ID and secret from the client's secret manager/config; never send the secret in Authorization.
4. Use `SecureRandom.nextBytes(new byte[16])`. Never substitute timestamps, `Random`, UUID text, or repeating counters for the profile's CSPRNG nonce.
5. Encode the nonce with `Base64.getUrlEncoder().withoutPadding()`; obtain Unix epoch seconds timestamp.
6. Build canonical text including `nonce:` + nonce text; compute HMAC-SHA256 via `Mac`.
7. Encode the 32-byte raw tag into 43-char unpadded Base64URL and insert into `sig`.
8. Serialize **one** Authorization header. Do not add an out-of-profile `X-Nonce` and never let the HTTP client copy `Authorization` to another origin on redirect.
9. On **every re-signed HTTP attempt**, generate a fresh timestamp/nonce/tag. If retrying the same *logical operation*, preserve `Idempotency-Key` and business payload per contract.

### Do a fresh nonce and a stable Idempotency-Key conflict?

No. The two values serve two distinct purposes:

```text
Logical operation "create-order-123":
  Idempotency-Key = I               // kept across retries
  body             = P              // kept unchanged

HTTP attempt 1:
  nonce = N1, timestamp = T1, sig = S1

HTTP attempt 2 (client re-signs after timeout):
  nonce = N2, timestamp = T2, sig = S2
```

The replay gate catches **verbatim replayed attempts**, while the idempotency ledger identifies **the same business intent**, even for an attempt carrying a new signature.

## 8. In what order does the server verify the nonce field?

```mermaid
sequenceDiagram
    autonumber
    participant C as HMAC Client
    participant G as Gateway / Ingress
    participant V as HMAC Verifier
    participant K as Scoped Key Store
    participant N as Shared Nonce Store
    participant B as Backend
    C->>C: Generate nonce N, sign including nonce, build Authorization HMAC-V1
    C->>G: HTTPS request + Authorization
    G->>G: Reject duplicate Authorization; HTTP/URI/body limits
    G->>V: Trusted request snapshot + single Authorization value
    V->>V: Parse scheme, client/keyid/ts/nonce/sig and strict formats
    V->>V: Time-window prefilter per server clock
    V->>K: Lookup(env, clientId, keyId, audience)
    K-->>V: Key record + secret + principal + key state
    V->>V: Canonicalize incoming method/URI/Host/headers/body + nonce
    V->>V: Compute HMAC; compare full 32-byte tags
    alt Invalid key, format, or MAC
        V-->>G: Reject authentication, do not claim nonce
        G-->>C: Error
    else Valid HMAC
        V->>N: Atomic claim(env,audience,client,nonce,TTL)
        alt Nonce already used or store error
            V-->>G: Reject replay / fail closed
            G-->>C: Error
        else Fresh nonce
            N-->>V: Claimed
            V->>B: Authenticated principal + verified request snapshot
            B->>B: Resource authorization + idempotency + transaction
            B-->>G: Business outcome
            G-->>C: HTTPS response
        end
    end
```

### Specific checks for the nonce field

| Stage | What to check | Why |
| --- | --- | --- |
| HTTP parser | **One** Authorization header, no duplicates or ambiguity | Verifier and backend must observe the same credential |
| Authorization parser | Correct scheme, **one** `nonce` param | No parser differential |
| Format | 22 Base64URL chars, decodes to 16 bytes, canonical re-encode | No multiple encodings for one nonce |
| Canonical builder | That exact nonce text is inside HMAC message | Stop attackers from swapping nonce with old sig |
| HMAC verifier | Scoped secret, full 32-byte tag, `MessageDigest.isEqual` | Prove nonce was signed by key-holding client |
| Replay gate | Atomic nonce claim in shared store with right TTL | Catch already-used nonces |
| Backend | Verified principal + authorization/idempotency | Fresh nonce does not mean permitted execution |

**Never claim the nonce before HMAC.** Recording a caller-claimed nonce prior to verifying the tag lets an attacker pre-occupy a legitimate request's nonce and cause DoS. Conversely, a valid HMAC does not self-prove an unused nonce; **state is required**.

## 9. Java 17+: creating, parsing, and verifying the Authorization nonce field

The self-contained snippet below includes a **client serializer**, **strict Authorization parser**, **canonical HMAC**, and **server verifier**. It applies strictly to the `POST /v1/orders` profile with fixed Host, Content-Type, and target to focus on the nonce field; a real HTTP adapter must still handle header cardinality, framing, and trust boundaries.

### 9.1. Complete Java code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class AuthorizationNonceV1 {
    private static final String VERSION = "hmac-authorization-nonce-v1";
    private static final String HOST = "api.example.test";
    private static final String TARGET = "/v1/orders";
    private static final String CONTENT_TYPE = "application/json";
    private static final String AUDIENCE = "orders-api";
    private static final long WINDOW_SECONDS = 300;
    private static final long NONCE_TTL_SECONDS = 605;
    private static final long MAX_EPOCH_SECONDS = 253402300799L;

    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern IDEMPOTENCY =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,79}");
    private static final Pattern TS =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern SIG =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    // Full string: scheme and PARAMETER NAMES case-insensitive,
    // values preserve exact casing; comma/space/quotes fixed.
    private static final Pattern AUTH = Pattern.compile(
            "(?i:HMAC-V1) (?i:client)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:keyid)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:ts)=\"([1-9][0-9]{0,11})\", " +
            "(?i:nonce)=\"([A-Za-z0-9_-]{22})\", " +
            "(?i:sig)=\"([A-Za-z0-9_-]{43})\"");

    private AuthorizationNonceV1() {}

    public record Claims(
            String clientId, String keyId, String timestamp, String nonce) {}

    public record Parsed(Claims claims, byte[] receivedTag) {}

    // Structure built by trusted HTTP adapter; body is cloned.
    public record Request(
            String method, String rawTarget, String verifiedPublicHost,
            String contentType, String idempotencyKey, byte[] rawBody) {
        public Request {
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
            String environment, String clientId, String keyId,
            String audience, String principal, boolean canVerify,
            byte[] secret) {}

    public interface KeyStore {
        Optional<KeyRecord> lookup(
                String environment, String clientId,
                String keyId, String audience);
    }

    // Production: atomic insert-if-absent + TTL, shared across replicas.
    public interface NonceStore {
        boolean claim(
                String environment, String audience,
                String authenticatedClientId, String nonce, long ttlSeconds);
    }

    public static String newNonce(SecureRandom csprng) {
        byte[] raw = new byte[16];
        csprng.nextBytes(raw);
        return B64.encodeToString(raw); // 22 characters.
    }

    private static byte[] decodeCanonical(
            String text, Pattern grammar, int requiredBytes) {
        if (text == null || !grammar.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid auth-param format");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException("Invalid Base64URL");
        }
        if (bytes.length != requiredBytes ||
                !B64.encodeToString(bytes).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return bytes;
    }

    private static long validateTimestamp(String text) {
        if (text == null || !TS.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid timestamp text");
        }
        long timestamp = Long.parseLong(text);
        if (timestamp > MAX_EPOCH_SECONDS) {
            throw new IllegalArgumentException("Unsupported timestamp");
        }
        return timestamp;
    }

    private static void validateClaims(Claims claims) {
        if (claims == null || claims.clientId() == null ||
                !ID.matcher(claims.clientId()).matches() ||
                claims.keyId() == null ||
                !ID.matcher(claims.keyId()).matches()) {
            throw new IllegalArgumentException("Invalid client/key ID");
        }
        validateTimestamp(claims.timestamp());
        decodeCanonical(claims.nonce(), NONCE, 16);
    }

    public static Parsed parse(String headerValue) {
        // PRIOR HTTP adapter must reject duplicate Authorization.
        if (headerValue == null || headerValue.length() > 512) {
            throw new IllegalArgumentException("Invalid Authorization");
        }
        Matcher match = AUTH.matcher(headerValue);
        if (!match.matches()) {
            throw new IllegalArgumentException("Invalid Authorization");
        }
        Claims claims = new Claims(
                match.group(1), match.group(2),
                match.group(3), match.group(4));
        validateClaims(claims);
        byte[] tag = decodeCanonical(match.group(5), SIG, 32);
        return new Parsed(claims, tag);
    }

    private static byte[] canonical(Request request, Claims claims)
            throws GeneralSecurityException {
        validateClaims(claims);
        if (request == null ||
                !"POST".equals(request.method()) ||
                !TARGET.equals(request.rawTarget()) ||
                !HOST.equals(request.verifiedPublicHost()) ||
                !CONTENT_TYPE.equals(request.contentType()) ||
                request.idempotencyKey() == null ||
                !IDEMPOTENCY.matcher(request.idempotencyKey()).matches() ||
                request.rawBody().length == 0 ||
                request.rawBody().length > 16384) {
            throw new IllegalArgumentException("Invalid signed request");
        }

        byte[] bodyHash = MessageDigest.getInstance("SHA-256")
                .digest(request.rawBody());
        String canonicalText = String.join("\n",
                VERSION,
                "POST",
                TARGET,
                "host:" + request.verifiedPublicHost(),
                "content-type:" + request.contentType(),
                "idempotency-key:" + request.idempotencyKey(),
                "auth-scheme:hmac-v1",
                "client:" + claims.clientId(),
                "keyid:" + claims.keyId(),
                "ts:" + claims.timestamp(),
                "nonce:" + claims.nonce(),
                "body-sha256:" + B64.encodeToString(bodyHash));

        return canonicalText.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeTag(
            byte[] secret, Request request, Claims claims)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical(request, claims)); // 32 bytes.
    }

    // Client: build header AFTER freezing signed request fields.
    public static String createAuthorization(
            byte[] secret, Request request, Claims claims)
            throws GeneralSecurityException {
        String signature = B64.encodeToString(
                computeTag(secret, request, claims));
        return "HMAC-V1 client=\"" + claims.clientId() +
               "\", keyid=\"" + claims.keyId() +
               "\", ts=\"" + claims.timestamp() +
               "\", nonce=\"" + claims.nonce() +
               "\", sig=\"" + signature + "\"";
    }

    // Server: return principal ONLY after valid MAC and successful nonce claim.
    public static Optional<String> authenticate(
            Request received, String authorizationValue,
            String serverEnvironment, Clock clock,
            KeyStore keys, NonceStore nonces)
            throws GeneralSecurityException {

        final Parsed auth;
        try {
            auth = parse(authorizationValue);
            canonical(received, auth.claims()); // Validate signed fields.
        } catch (IllegalArgumentException malformed) {
            return Optional.empty();
        }

        long timestamp = validateTimestamp(auth.claims().timestamp());
        long now = clock.instant().getEpochSecond();
        if (now < 0 || now > MAX_EPOCH_SECONDS ||
                timestamp - now < -WINDOW_SECONDS ||
                timestamp - now > WINDOW_SECONDS) {
            return Optional.empty();
        }

        // Use clientId/keyId from header only to look up candidate key.
        Optional<KeyRecord> candidate = keys.lookup(
                serverEnvironment, auth.claims().clientId(),
                auth.claims().keyId(), AUDIENCE);
        if (candidate.isEmpty()) return Optional.empty();

        KeyRecord key = candidate.get();
        if (!key.canVerify() ||
                !serverEnvironment.equals(key.environment()) ||
                !AUDIENCE.equals(key.audience()) ||
                !auth.claims().clientId().equals(key.clientId()) ||
                !auth.claims().keyId().equals(key.keyId()) ||
                key.principal() == null ||
                key.secret() == null ||
                key.secret().length < 32) {
            return Optional.empty();
        }

        byte[] expected = computeTag(
                key.secret(), received, auth.claims());
        if (!MessageDigest.isEqual(expected, auth.receivedTag())) {
            return Optional.empty();
        }

        // Claim nonce AFTER MAC. Scope does NOT include keyId.
        final boolean fresh;
        try {
            fresh = nonces.claim(
                    serverEnvironment, AUDIENCE,
                    key.clientId(), auth.claims().nonce(),
                    NONCE_TTL_SECONDS);
        } catch (RuntimeException storeFailure) {
            return Optional.empty(); // Fail closed; operational alert.
        }
        if (!fresh) return Optional.empty();

        return Optional.of(key.principal()); // Authn; not yet authz.
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom rng = new SecureRandom();
        byte[] secret = new byte[32];
        rng.nextBytes(secret);
        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"), ZoneOffset.UTC);

        Claims claims = new Claims(
                "partner-17", "k2",
                Long.toString(fixed.instant().getEpochSecond()),
                newNonce(rng));
        Request request = new Request(
                "POST", TARGET, HOST, CONTENT_TYPE, "order-2026-001",
                "{\"orderId\":\"O-42\",\"amountMinor\":120000}"
                        .getBytes(StandardCharsets.UTF_8));
        String header = createAuthorization(secret, request, claims);

        Parsed parsed = parse(header);
        if (!claims.nonce().equals(parsed.claims().nonce()) ||
                parsed.receivedTag().length != 32) {
            throw new AssertionError("Parser changed nonce or MAC");
        }

        KeyStore keys = (env, client, keyId, audience) ->
                "production".equals(env) &&
                "partner-17".equals(client) &&
                "k2".equals(keyId) &&
                AUDIENCE.equals(audience)
                ? Optional.of(new KeyRecord(
                    env, client, keyId, audience,
                    "partner-17", true, secret))
                : Optional.empty();

        // TEST ONLY: local, no TTL, not durable/multi-replica.
        Set<String> seen = ConcurrentHashMap.newKeySet();
        NonceStore store = (env, audience, client, nonce, ttl) ->
                seen.add(env + "|" + audience + "|" + client + "|" + nonce);

        if (!"partner-17".equals(authenticate(
                request, header, "production", fixed,
                keys, store).orElse(null))) {
            throw new AssertionError("Valid header rejected");
        }
        if (authenticate(request, header, "production",
                fixed, keys, store).isPresent()) {
            throw new AssertionError("Replay accepted");
        }

        // Modify nonce, keep old signature: HMAC must NOT match.
        byte[] changedBytes = decodeCanonical(claims.nonce(), NONCE, 16);
        changedBytes[0] ^= 1;
        String changedNonce = B64.encodeToString(changedBytes);
        String tampered = header.replace(
                "nonce=\"" + claims.nonce() + "\"",
                "nonce=\"" + changedNonce + "\"");
        Parsed changed = parse(tampered);
        if (MessageDigest.isEqual(
                computeTag(secret, request, changed.claims()),
                changed.receivedTag())) {
            throw new AssertionError("Changed nonce kept valid MAC");
        }

        // Scheme/param names in different case still parse;
        // nonce VALUE must NOT be lowercased.
        String otherCase = header.replace(
                "HMAC-V1 client=", "hmac-v1 CLIENT=");
        if (!parse(otherCase).claims().nonce().equals(claims.nonce())) {
            throw new AssertionError("Param case changed nonce");
        }

        for (String malformed : new String[] {
                header.replace("nonce=\"" + claims.nonce() + "\"",
                               "nonce=\"AAAAAAAAAAAAAAAAAAAAAB\""),
                header.replace("nonce=\"" + claims.nonce() + "\"",
                               "nonce=\"" + claims.nonce() +
                               "\", NONCE=\"" + claims.nonce() + "\""),
                header.replace("nonce=\"" + claims.nonce() + "\"",
                               "nonce=\"" + claims.nonce() + "==\"")
        }) {
            try {
                parse(malformed);
                throw new AssertionError("Malformed auth-param accepted");
            } catch (IllegalArgumentException expected) {
                // PASS.
            }
        }
        System.out.println("Authorization nonce field: PASS");
    }
}
```

### 9.2. Guarantees demonstrated by the example

- **Client:** `newNonce` uses `SecureRandom` to generate 16 raw bytes, unpadded Base64URL into 22 chars. `createAuthorization` runs only after freezing the signed request.
- **Parser:** a single full-match regex for the restricted profile; scheme and parameter names are case-insensitive, **values are case-sensitive**, exact 5 parameters with fixed order/spacing. `nonce` must decode to exactly 16 bytes and re-encode canonically.
- **Canonical:** nonce enters `nonce:...`, alongside timestamp, client/key ID, method, Host, Content-Type, Idempotency-Key, and raw body digest. `sig` does not appear in canonical text.
- **Cryptographic verification:** key looked up by `environment + clientId + keyId + audience`, HMAC-SHA256 yields full 32-byte MAC; `MessageDigest.isEqual` compares raw tag bytes.
- **Replay protection:** `NonceStore.claim` runs **after** MAC; scope contains client/audience/environment yet excludes key ID to maintain uniqueness across key rotation.
- **Negative cases:** verbatim header replay blocked, changing nonce while keeping tag blocked, duplicate `nonce` even with differing case blocked, noncanonical/padded Base64URL blocked.
- **Authorization:** returns principal after MAC and nonce gate; **does not** verify permissions on tenant, order, or operation.

### 9.3. Tasks the code cannot perform in place of an HTTP adapter

`parse(String headerValue)` receives only **a single header value** passed by the HTTP adapter. It **cannot detect on its own** whether upstream received **two Authorization headers**, two merged values, conflicting Host/`:authority`, or method overrides. The adapter must:

1. Inspect **all header occurrences** and reject duplicate `Authorization` before collapsing to one String.
2. Control raw request-target, public authority, Content-Type, Idempotency-Key, and body framing/size; never take Host from untrusted `X-Forwarded-Host`.
3. Freeze **raw body bytes** at the agreed signing point, without re-parsing/re-serializing before hashing.
4. Protect the internal hop to verifier/backend, never letting clients spoof `X-Authenticated-Principal` or bypass the verifier.
5. Use a production key store with state/rotation/revocation; a nonce store **shared across replicas** with tested atomic claim + TTL/durability.
6. Enforce rate limiting, safe error responses, and log redaction policies.

`ConcurrentHashMap.newKeySet()` in `main` is **solely a single-JVM fixture**; it has no TTL, is not shared across replicas, and does not prove anti-replay in real production.

## 10. Why claim the nonce after verifying the HMAC?

A request carrying `Authorization: HMAC-V1 ... nonce="N" ...` **has not yet proved that N was signed by the secret holder**. An attacker can craft a syntactically valid nonce, self-declare client ID/key ID, and send a random tag.

If the server records the nonce **before** comparing the HMAC:

```text
Attacker sends nonce N + wrong signature
Server claims N in store
Legitimate client sends request containing nonce N with valid HMAC
Server sees N already used -> rejects legitimate request
```

This is a **nonce preemption/DoS** risk. The proper order:

```text
1. Strict HTTP parse + Authorization parse
2. Validate timestamp/nonce/signature formats
3. Scoped key lookup + key state
4. Server canonical request + HMAC comparison
5. Atomic nonce claim (must succeed)
6. Principal + authorization + business side effect
```

A time-window prefilter can run early. Yet **the nonce is claimed only after the MAC matches**, and **side effects execute only after the claim succeeds**.

### What if an attacker holds the exact signed request?

An attacker can send the **exact** request and nonce N before the original request reaches the server; either request could win the claim. “First accepted claim wins” guarantees **no double processing** within the replay window (with a sound store), yet **does not guarantee the legitimate client wins the race**. TLS, log controls, and protected internal hops reduce the chance of copies leaking.

**Valid HMAC + fresh nonce is still not successful authorization.** The backend must still verify whether the principal is authorized to act on the signed resource/tenant.

## 11. Nonce store: namespace, atomicity, and TTL

Pick a scope shared across all replicas that may handle requests:

```text
(environment, audience, authenticatedClientId, nonce)
```

`authenticatedClientId` must come from the **key record after verification**, never treating the claimed client as principal prematurely. `keyId` selects the secret yet **should not partition the nonce namespace by key version** when the same client rotates k1→k2.

### 11.1. Atomic insert-if-absent

An illustrative Redis operation:

```redis
SET replay:<scope-encoded>:<nonce> 1 NX EX 605
```

In SQL, a unique constraint on `(environment, audience, client_id, nonce)` can support atomic claiming across concurrent insert transactions. If using Redis, watch out for **asynchronous replication/failover** losing acknowledged claims; if using multi-primary SQL, unique constraints only protect domains with suitable consistency.

**Do not:**

```text
if (redis.GET(key) == null) redis.SET(key, "1")
```

Two replicas can both see `null` and process the request. An **atomic decision** and fail-closed behavior when failing to get a reliable claim result are mandatory.

### 11.2. TTL must cover the time window

Given timestamp `t`, verifier clock `now`, and symmetric window `±W`:

\[
now-W\le t\le now+W
\]

The same timestamp can be accepted from `now=t-W` to `now=t+W`: a total span of **`2W`**. If a nonce claimed at earliest arrival has a store TTL of only `W`, the nonce may expire while the signature remains inside the time window.

Lab policy:

```text
W = 300 seconds
fixed nonce TTL >= 2*W + safetyMargin
                  >= 600 + 5 = 605 seconds
```

This is **not a universal value for all infrastructures**: account for clock drift between replicas/stores, expiration precision, network delay, and restarts/failovers. Another approach stores expiry at `t+W+margin` given a trusted clock source and worst-case skew evaluation.

### 11.3. Is storing the raw nonce necessary?

You may store the **canonical nonce text** with its scope, or a sufficiently long hash of a cleanly delimited structured tuple. Never truncate a nonce to a few characters as a store key due to false-positive collisions. If joining with `|` where values could contain `|`, use **length-prefixing** or structured tuples to prevent serialization collisions.

A nonce is not a shared secret, yet alongside client ID, timestamp, and context it still requires access and retention controls. Never expose nonce store deletion to clients — early deletion would re-enable replay.

## 12. Replay, retries, idempotency, and key rotation

### Verbatim Authorization replay

Resending an identical `nonce`, `ts`, `sig`, and body within the time window usually still passes **HMAC verification**. The nonce store must reject because the nonce is already claimed. Never compare MACs alone and trigger side effects.

### Retrying the same intent with a new Authorization

After a timeout, a client can generate a fresh timestamp/nonce/signature:

```text
Logical operation: create order O-42
  Idempotency-Key: order-2026-001    // PRESERVED

Attempt A:
  nonce=N1, ts=T1, sig=S1

Attempt B:
  nonce=N2, ts=T2, sig=S2            // fresh HMAC
```

Attempt B may **pass the replay gate** because N2 is fresh. Yet if the server already created order O-42 during attempt A, it must not create order O-43. The backend needs an **idempotency ledger** scoped by authenticated principal, tenant, and operation, with request fingerprint and atomic reservation/transaction.

**A nonce is not an Idempotency-Key.** One changes per transmission; the other holds steady per *logical operation*. Idempotency-Key must be inside signed semantics whenever the backend honors it.

### Key rotation

When rotating from `k1` to `k2`:

- `keyid` is an **Authorization auth-param** and must be HMAC-signed in the canonical request.
- The verifier looks up exact `(environment, clientId, keyId, audience)`; never try all secrets to find a matching HMAC.
- During a bounded overlap, both secrets may be accepted per key lifecycle; once revoked, reject the old key across all replicas.
- The nonce namespace should follow **authenticated client/audience**, never resetting merely because key ID changed.
- If a secret is leaked, an attacker can craft **new nonces, new timestamps, and new signatures**. The nonce store cannot stop someone holding the secret from forging valid requests; the secret must be revoked/rotated.

### Permissions do not originate from the nonce field

A client with a valid-format `nonce`, matching signature, and unused nonce can still try to edit another tenant's order. The principal from the verified key record must go through **authorization** by action/resource/tenant; the `Authorization` header carries credentials, not a license to touch every resource.

## 13. Proxies/gateways, logs, and ambiguity points with Authorization

`Authorization` often receives special handling across the HTTP stack: blocked, redacted, forwarded, or stripped on redirects. This directly affects the **nonce field**.

| Scenario | Risk | Correct behavior |
| --- | --- | --- |
| Gateway strips `Authorization` | Verifier cannot extract nonce/claims/tag | Reject and fix forwarding policy |
| Two `Authorization` headers | One side picks first, another picks last | Reject at ingress before parser |
| Comma-joining Authorization | Nonce parameter may be misparsed | Reject out-of-contract serialization |
| Default filter knows only `Bearer` | HMAC scheme ignored or falls back | Route endpoint to proper HMAC verifier scheme |
| Duplicate / differing-case `nonce` param | Layers pick different N1 vs N2 | Reject duplicates case-insensitively |
| Gateway injects `X-Nonce` | Backend reads different nonce source than Authorization | Never use out-of-profile header |
| Proxy replaces public Host with internal host | Canonical Host differs from client | Trusted public authority context |
| Path/query rewrite | Signed request-target differs from handler target | Verify before rewrite or use trusted original-target metadata |
| Middleware re-serializes JSON body | Body SHA-256 changes | Hash exact raw representation bytes |
| Automatic redirect to foreign host | Authorization may leak to wrong target | Never forward credentials cross-origin; controlled re-signing |
| Automatic retry keeps old nonce | Blocked by nonce store as replay | Re-sign a new attempt, keeping Idempotency-Key |
| System logs raw Authorization | Leaks signature/nonce/client metadata | Redact, restrict access, never log raw secrets |
| Gateway allows direct backend bypass | Caller spoofs internal principal | Protect internal hop, never trust client headers |
| HTTP/2 `:authority` differs from HTTP/1.1 `Host` | Audience/canonical confusion | Validate authority per ingress contract |

**Pinning the trust boundary:** the verifier reads the **nonce from one parsed Authorization value**, reads method/target/Host/headers/body from a **trusted request snapshot**, resolves the secret from a scoped key record, and claims the nonce after MAC. The backend must use **the exact signed semantics** or protected request context, never altering destination/tenant from unsigned headers.

### Auth header and error responses

When credentials are missing or invalid, an API can return `401 Unauthorized`. Under HTTP semantics, a `401` response should include a `WWW-Authenticate` challenge applicable to the resource; for a custom scheme, e.g.:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC-V1 realm="orders-api"
Cache-Control: no-store
Content-Type: application/json

{"error":"authentication_failed"}
```

When authenticated yet **lacking permission**, return an error per authorization policy (typically `403 Forbidden`). Some APIs use `409` or dedicated codes for replay/idempotency conflicts; keep the contract consistent and never disclose key existence, raw HMAC bytes, or internal nonce store state.

## 14. Test matrix for the nonce field in Authorization

| Test | Input / action | Expectation |
| --- | --- | --- |
| Happy path | Single Authorization with 22-char canonical `nonce`, valid HMAC, fresh nonce | Authentication + claim pass |
| Missing nonce | Only `client,keyid,ts,sig` | Parser rejects |
| Empty nonce | `nonce=""` | Rejects |
| Short nonce | 21 chars | Rejects |
| Long nonce | 23 chars | Rejects |
| Padded nonce | Base64URL with `==` | Rejects |
| Hex nonce | 32 hex chars of 16 bytes | Rejects format |
| UUID text nonce | UUID with `-` dashes | Rejects format |
| Noncanonical nonce | 21 `A`s + `B`, wrong pad bits | Decode/re-encode rejects |
| Canonical zero nonce | 22 `A`s | Passes format; does not prove CSPRNG |
| Duplicate nonce param | `nonce=N1, nonce=N2` | Rejects |
| Case-differing duplicate | `nonce=N1, NONCE=N2` | Rejects |
| Unquoted | `nonce=N` | Rejects per profile serializer |
| Escaped quote | `nonce="N\\"..."` | Rejects profile |
| Comma in value | `nonce="N,extra"` | Rejects |
| Extra parameter | `nonce2="N"` | Rejects |
| Reordered parameters | Placing `nonce` after `sig` | Rejects profile |
| Scheme case variant | `hmac-v1` | Parses; canonical scheme remains `hmac-v1` |
| Parameter name case variant | `NONCE="..."` in right position | Parses; value preserved |
| Nonce value case tampering | Lowercasing only nonce value | HMAC mismatch |
| Duplicate Authorization header | Two headers of same name | Rejects at ingress |
| Merged header | Two values joined by comma | Rejects |
| Wrong signature format | 31-byte tag, padded/noncanonical Base64 | Rejects format |
| Wrong signature bytes | 32 bytes differing from recomputed tag | HMAC mismatch |
| Nonce altered post-signing | Swap nonce N1→N2, keep `sig` | HMAC fails; N2 not claimed |
| Timestamp altered | Change `ts`, keep `sig` | HMAC fails or time-window rejects |
| Second replay | Resend exact Authorization + request | HMAC still matches, nonce claim fails |
| Race between two replicas | Same nonce/scope across two verifiers | **At most one** claim succeeds |
| Key rotation | k1→k2 same client/audience | Nonce scope does not reset by keyId |
| Revoked key | Valid HMAC with revoked secret | Rejects before nonce claim |
| Nonce store failure | Timeout/partition/indeterminate claim result | Fails closed |
| TTL too short | Nonce expires before time window | Test exposes replay risk |
| Host/path/body altered by proxy | Signed semantics diverge | HMAC mismatch or reject |
| Redirect to foreign origin | Client auto-forwards Authorization | Must not transmit old credential |
| Retry with new nonce | Re-sign with same Idempotency-Key and body | Passes replay gate if fresh; ledger prevents duplicate business action |
| Wrong tenant | Valid HMAC, fresh nonce, unauthorized principal | Authentication passes, **authorization denies** |

### Testing parser independently from HMAC tests

- `parse()` proves only valid **wire grammar and format**; any arbitrary 43-char tag **does not become a valid HMAC**.
- `MessageDigest.isEqual` proves only that raw tag bytes match the expected HMAC for the active message/key; it **does not** check whether the nonce was used.
- Shared nonce stores must be tested using **two real processes/replicas**, not solely two threads inside one JVM.
- E2E tests must confirm **Authorization is not dropped/merged/rewritten** and the backend executes no side effects prior to the replay gate.

### Canary test for Base64URL canonicality

You can use:

```text
canonical:    AAAAAAAAAAAAAAAAAAAAAA  // 22 'A's, 16 zero bytes
noncanonical: AAAAAAAAAAAAAAAAAAAAAB  // 21 'A's + 'B'
```

A decoder may return **the same raw bytes** for both strings; the parser must reject the noncanonical variant via re-encoding. Neither string is **a CSPRNG nonce suitable for real requests**; these are format test fixtures only.

## 15. Hands-on exercise: designing the nonce auth-param for an HMAC Orders API

Suppose a system has a Java client sending `POST /v1/orders` over HTTPS to an API gateway, then to three verifier replicas and a multi-tenant backend. Each client has `clientId`, `keyId`, and an HMAC-SHA256 shared secret. Timestamp window is `±300 seconds`, with a shared nonce store. The protocol specifies `Authorization: HMAC-V1 ... nonce="..." ...`.

**Requirements:**

1. **Publish wire contract:** choose `HMAC-V1`, params `client,keyid,ts,nonce,sig`, order, quotes, delimiters, name/value casing, required/missing/duplicate handling, total header limit, and scheme allowlist.
2. **Generate nonce:** Java `SecureRandom` generates **16 bytes**, unpadded Base64URL → exact 22 chars; never substitute timestamps/UUID text/`Random`.
3. **Parser:** strict full-match, **one nonce auth-param**, reject `nonce`/`NONCE` duplicates, unquoted values, escaped values, padding, wrong length, and noncanonical pad bits.
4. **Canonical:** bind `auth-scheme:hmac-v1`, client/key ID, **nonce text**, timestamp, method, raw request-target, trusted Host, Content-Type, Idempotency-Key, and raw body SHA-256, LF/UTF-8.
5. **Client sign and send:** serialize body once, create nonce before HMAC, compute HMAC-SHA256, 43-char Base64URL, then serialize Authorization. Send exact signed bytes.
6. **Verifier:** parse from **one Authorization value**, look up key by `(env,clientId,keyId,audience)`, verify full tag via `MessageDigest.isEqual`, and **only then** atomically claim the nonce.
7. **Replay store:** use Redis atomic `SET NX EX` or a SQL unique constraint with shared namespace; TTL ≥ `2W+margin` for fixed TTL, with durability/failover and fail-closed policies.
8. **Race:** send the same signed request to two replicas; prove only one claim succeeds. Test store timeouts and restarts.
9. **Tampering:** alter `nonce` in Authorization without changing `sig`; alter key ID, timestamp, signed Host/URI/body. Zero cases may bypass HMAC.
10. **Proxy:** test two Authorization headers, out-of-profile client `X-Nonce`, Host rewrites, stripped auth header, HTTP/2 authority conflict, cross-host redirects, and gateway re-serialization.
11. **Key rotation:** k1→k2 for the same client, same audience, keeping the nonce namespace across key versions and rejecting revoked keys.
12. **Idempotency/authorization:** retry with a fresh nonce yet same Idempotency-Key must not create duplicate orders; validly signed principal A still cannot access tenant B's order.

**Completion criteria:** demonstrate the chain **16-byte CSPRNG → 22-char canonical Base64URL nonce → unique Authorization auth-param → nonce in HMAC canonical request → MAC verified → atomic nonce claim → principal → authorization/idempotency**. Zero parser ambiguity, zero unsigned nonce fields, and zero second side-effect executions for the same nonce within the window.

---

## Takeaway

In the **Authorization header** chapter of `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, the **Nonce field** is an **authentication parameter** inside `Authorization: HMAC-V1 ... nonce="..." ...`. The contract must specify **a single field**, standard grammar/quoting/casing/encoding: **16 CSPRNG bytes → 22 unpadded Base64URL chars**, canonically decoded/re-encoded. The verifier must feed **the exact parsed nonce text** into the **server-side canonical request**, verify HMAC-SHA256 with the properly scoped secret, and only then **atomically claim the nonce** in a shared store with sufficient TTL. A nonce inside Authorization does not grant permissions; requests must still pass **key rotation policy, proxy/gateway integrity, idempotency, and resource-level authorization**.

# Creating the Authorization Header When Signing HTTP Requests with HMAC

## Learning objectives

After this lesson, you will be able to:

- Explain that the **`Authorization` header** is where the client sends **authentication credentials** under an *authentication scheme*, and distinguish it from the HTTP `401 Unauthorized` status or backend authorization checks.
- Design **an explicitly versioned Authorization format** carrying client ID, key ID, timestamp, nonce, and HMAC signature **without sending the shared secret**.
- Understand why you **cannot recursively sign the entire Authorization header** when the header itself contains the signature; instead, sign parsed claims and the algorithm/version inside a specified canonical request.
- Construct the Authorization header **after freezing** the method, request-target, business headers, and raw body bytes; validate Base64URL, character allowlists, quotes, duplicate parameters, and key lookup.
- Write a Java/JCA example using `javax.crypto.Mac` and `MessageDigest.isEqual` to build and verify an HMAC-SHA256 header under a concrete HTTP canonical contract.
- Analyze proxy/gateway failures, duplicate `Authorization` headers, secret leakage in logs/redirects, and differences among authentication, replay protection, idempotency, key rotation, and authorization.
- Design test suites covering both **header formatting** and **actual HMAC verification**, including tampered requests and identity spoofing.

**Context:** This lesson belongs to the **Signing Requests** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module builds HTTP request authentication with HMAC using a **shared secret** and a **canonical request** covering method, URI, headers, or body per signing contract. After signing, systems must still verify signatures, prevent replay via timestamp/nonce, manage key rotation, test proxies/gateways, and distinguish authentication from authorization. This lesson focuses on **creating the Authorization header** to carry the signature and required metadata to the verifier.

> **Scope:** `HMAC-V1` and the parameters `client`, `keyid`, `ts`, `nonce`, and `sig` below are a **custom authentication scheme defined for this lab**, not a universal standard like AWS Signature Version 4. Never assume an arbitrary server understands this header unless configured with the matching contract.

## 1. What role does the Authorization header play?

`Authorization` is the standard HTTP header field clients use to send **credentials** to a server under an authentication scheme such as `Basic` or `Bearer`. An HMAC-based protocol can likewise define its own scheme to carry the signature of **the exact request being sent**.

Conceptual example:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: HMAC-V1 client="partner-17", keyid="k2", ts="<unix-seconds>", nonce="<nonce>", sig="<hmac-tag>"

{"orderId":"O-42","amount":120000}
```

Items in `<...>` are placeholders; this is not yet a request with a valid signature.

| Component | Meaning | Is it a secret? |
|---|---|---|
| `Authorization` | HTTP header name carrying scheme credentials | No |
| `HMAC-V1` | Scheme name / signing contract version | No |
| `client="partner-17"` | **Self-declared** client ID used to scope key lookup | No |
| `keyid="k2"` | HMAC key version identifier for that client/environment | No |
| `ts="..."` | Timestamp included by the client in the signed message | No |
| `nonce="..."` | Single-use anti-replay value, also signed | No |
| `sig="..."` | Encoded HMAC tag transmitted in the header | Not a secret; tags can be observed or replayed |
| Shared secret `K` | Key material used for HMAC, stored on client/verifier | **Yes**; must never be sent in Authorization |

Upon receiving the header, the server **does not trust any claim yet**. It parses per contract, looks up the right secret, **independently reconstructs the canonical request from the actually received HTTP request**, computes HMAC, and compares tags. Only after that step passes can the client be assigned an **authenticated principal**.

### Authorization does not mean "authorized"

The header name is famously misleading: in HTTP, `Authorization` carries **authentication** credentials. A valid signature does not prove the client has permission to update every order, tenant, or resource. **Authentication** answers "which key holder signed this request?", whereas **authorization** answers "is that principal permitted to perform this action on this resource?"

For instance, partner A can validly sign a request targeting partner B's order. The server may authenticate A successfully, yet the backend must still **deny the operation on B's resource**.

## 2. Why choose Authorization instead of an X-Signature header?

The same HMAC value can sit in different places if the protocol specifies it:

```http
Authorization: HMAC-V1 ...
```

or:

```http
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: <unix-seconds>
X-Nonce: <nonce>
X-Signature: <signature>
```

These two forms are **not automatically compatible**; they are simply two transport layouts for credentials. Choosing `Authorization` brings several conveniences:

- A standard location recognized by many HTTP clients, frameworks, and gateways as credential-bearing.
- Explicit declaration of an *authentication scheme* to distinguish HMAC from `Basic`, `Bearer`, or another protocol version.
- Easy definition of a unified parser extracting `clientId`, `keyId`, timestamp, nonce, and signature from a single header.
- Some infrastructure already applies **redaction/log-scrubbing** rules to `Authorization`; however, never **assume** infrastructure automatically protects, forwards, or verifies the header properly.

On the flip side, web infrastructure can:

- Strip or mutate `Authorization` in reverse proxies, middleware, or load balancers.
- Run another filter prioritizing `Bearer`/`Basic` or failing before the HMAC verifier.
- Have logging misconfigurations that print the full header containing tag, client ID, and metadata.
- Accidentally forward credentials to another domain when an HTTP client automatically follows redirects.
- Permit duplicate headers or merge multiple field values, causing layers to parse differently.

**Principle:** placing the signature inside `Authorization` does not change HMAC properties. The server must still verify the **exact same canonical bytes**, block replays, and enforce separate authorization.

## 3. Defining a strict `HMAC-V1` format

A custom Authorization header needs an **unambiguous wire grammar**. This lesson's contract selects:

```text
Authorization: HMAC-V1 client="<clientId>", keyid="<keyId>", ts="<unixSeconds>", nonce="<base64urlNonce>", sig="<base64urlHmac>"
```

Where:

| Property | Lesson `HMAC-V1` contract |
|---|---|
| Header | **Exactly one** `Authorization` at the HTTP parser/ingress boundary |
| Scheme | `HMAC-V1`; scheme name matched **case-insensitively** per HTTP, canonicalized to `hmac-v1` when signing |
| Parameter names | `client`, `keyid`, `ts`, `nonce`, `sig`; case-insensitive names, canonicalized to lowercase |
| Parameter count | **Exactly five**; none missing, none extra, no duplicates even with differing case |
| Client serialization order/format | `client` → `keyid` → `ts` → `nonce` → `sig`, each field as `name="value"`, separated by `, ` |
| Verifier parsing in this profile | Accepts case variations in scheme/parameter names, yet **rejects any ordering, comma/space, or quoting variants** outside the grammar |
| `clientId`, `keyId` | ASCII `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`, **case-sensitive** values |
| `ts` | Canonical decimal Unix seconds, 1–12 digits, no leading zeros, no `+`/`-` signs |
| `nonce` | Unpadded Base64URL of 16 CSPRNG bytes: **22 chars**, decode/re-encode must be canonical |
| `sig` | Unpadded Base64URL of **32-byte HMAC-SHA256**: **43 chars**, canonical decode/re-encode |
| Quoted values | ASCII allowlist characters only; **forbids** `\"`, `\` escapes, newlines, control chars, or commas inside values |
| Algorithm | **Server-configured** HMAC-SHA256; no `alg=none` parameter |
| Secret | Never appears on the wire; looked up from key management via `(environment, clientId, keyId, audience)` |

Syntactically in HTTP authentication, `name="value"` parameters follow the `auth-param` model. **Scheme and auth-param names are case-insensitive**, whereas `clientId`, `keyId`, and Base64URL signature **values** are **never** case-folded. In an implementation supporting multiple valid header layouts, the parser must normalize consistently and detect duplicates. This lesson picks a **restricted serialization profile** to eliminate ambiguity; that is an implementation choice, not a claim that HTTP in general forbids all whitespace or parameter-order variants.

### Never parse headers by "guessing"

The following inputs must be rejected under the lesson profile:

```http
Authorization: HMAC-V1 client="partner-17", client="admin", keyid="k2", ts="123", nonce="...", sig="..."
Authorization: HMAC-V1 client="partner-17", keyid="k2", ts="123", sig="...", nonce="..."
Authorization: HMAC-V1 client="partner-17", keyid="k2", ts="123", nonce="...", sig="..." , extra="..."
Authorization: Bearer <some-token>
```

The `...` values merely illustrate bad syntax, not real signatures. Never:

- Pick the first or last `client` when duplicates appear.
- Split the header on commas without a quoted-string-aware parser; in this restricted profile, commas occur only at fixed positions.
- Infer an authenticated client ID merely because `client="admin"` appears in the header.
- Brute-force all key IDs or all secrets to find a matching tag.
- Fall back from HMAC to Bearer/Basic or a weaker algorithm because an input fails to parse.

## 4. What goes into the signature when Authorization contains the signature itself?

**Critical trap:** you cannot write a naive formula like:

```text
signature = HMAC(K, method + URI + rawAuthorizationHeader)
```

if `rawAuthorizationHeader` already contains **the exact signature value being computed**. The formula becomes self-referential: to compute the tag you would already need the tag.

The solution is to define **signed metadata** separately, excluding the `sig` parameter from the signed message. The lesson's `hmac-v1` contract builds the canonical string from:

1. Actual HTTP method.
2. Raw request-target including path/query per endpoint convention.
3. Public Host/authority verified by ingress.
4. Content-Type and business-significant signed headers.
5. Scheme/contract version **hmac-v1**.
6. `clientId`, `keyId`, `ts`, and `nonce` from the parsed claims.
7. SHA-256 of the **exact raw body bytes**.

Example canonical string:

```text
POST
/v1/orders
host:api.example.test
content-type:application/json
idempotency-key:order-20261128-01
auth-scheme:hmac-v1
client:partner-17
keyid:k2
ts:<unix-seconds>
nonce:<base64url-nonce-128-bit>
body-sha256:<base64url-sha256-of-exact-body>
```

Rules:

- Lines have a fixed order, joined by **LF (0x0A)** with no trailing LF; encode canonical text as **UTF-8 without BOM**.
- Version `hmac-v1` is bound into the signed data to prevent cross-protocol or cross-scheme tag confusion.
- `client` and `keyid` are signed as **values**, excluding quotes, commas, and wire-format parameter names.
- `ts` and `nonce` are signed so an attacker cannot modify anti-replay metadata while retaining an old signature.
- The `body-sha256` line is the Base64URL of SHA-256 over **raw body bytes**, not JSON parsed and re-serialized.
- `Idempotency-Key` (required in the order-creation example) is also signed so an attacker cannot alter business deduplication rules.
- **Never include `sig` in the signed input.** The server computes the expected MAC from the remaining data and compares it against the received `sig`.

**Do not confuse lookup with trust:** the server does not trust `client`/`keyid` before HMAC passes. Using them to **select candidate keys** is only a controlled lookup, not identity authentication.

## 5. Client workflow for creating the Authorization header

Operation order matters because HMAC binds to **one concrete request**, not a business object that an HTTP client might re-serialize later.

```mermaid
flowchart TD
    A["Select trusted HTTPS endpoint and request method/target"] --> B["Freeze Content-Type, Idempotency-Key, raw body bytes"]
    B --> C["Select provisioned clientId/keyId and secret"]
    C --> D["Capture timestamp + fresh 128-bit nonce"]
    D --> E["Build canonical bytes with hmac-v1 and claims (excluding sig)"]
    E --> F["HMAC-SHA256(secret, canonicalBytes)"]
    F --> G["Base64URL 32-byte tag -> 43 chars"]
    G --> H["Serialize Authorization: HMAC-V1 ... sig=..."]
    H --> I["Send exact signed request over HTTPS"]
```

### Step-by-step details

**Step 1 – freeze the endpoint.** Select `https://api.example.test/v1/orders` from trusted client configuration. Never sign for one host and let the HTTP library automatically follow redirects to an unrelated host carrying the credential. If redirecting to another authority is required, validate the destination, rebuild the request, and **re-sign per policy**.

**Step 2 – freeze business bytes.** Choose `POST`, request-target `/v1/orders`, `Content-Type: application/json`, `Idempotency-Key`, and the UTF-8 JSON body. Serialize the body to `byte[]` **once**. If an interceptor mutates headers or body after signing, the old signature must not be reused.

**Step 3 – select key and metadata.** The client holds `clientId` and `keyId` plus shared secret bytes received over a secure channel. Generate Unix seconds timestamp and a fresh **CSPRNG** nonce. Never derive the secret from the request or put the secret into URLs or headers.

**Step 4 – compute HMAC.** Assemble the published canonical string, convert to UTF-8 bytes, and compute `HMAC-SHA256`. Output is a **32-byte** tag.

**Step 5 – serialize the header.** Base64URL-encode the tag **without padding** into a 43-character string and place it in `sig` alongside the other four parameters. Never convert raw HMAC bytes into a `String` via UTF-8 or standard Base64 when the contract requires Base64URL.

**Step 6 – transmit over TLS.** Use HTTPS; ensure the transmitted request carries the exact same method, target, signed headers, and **raw body bytes** hashed into HMAC. Do not let URL builders sort queries or form serializers drop empty fields after signing.

## 6. Complete HTTP request and canonical string

Illustrative request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-20261128-01
Authorization: HMAC-V1 client="partner-17", keyid="k2", ts="<unix-seconds>", nonce="<22-char-base64url>", sig="<43-char-base64url>"

{"orderId":"O-42","amount":120000}
```

**Items in `<...>` are placeholders.** In a real request, `ts`, `nonce`, and `sig` must all be valid values, with `ts` within the acceptance window. The signed body is the **exact UTF-8 byte sequence** of the displayed JSON with no trailing newline.

Example:

```text
canonical =
"POST\n" +
"/v1/orders\n" +
"host:api.example.test\n" +
"content-type:application/json\n" +
"idempotency-key:order-20261128-01\n" +
"auth-scheme:hmac-v1\n" +
"client:partner-17\n" +
"keyid:k2\n" +
"ts:<unix-seconds>\n" +
"nonce:<22-char-base64url>\n" +
"body-sha256:<base64url-sha256-of-raw-utf8-json>"
```

- `LF` bytes are written illustratively as `\n` above.
- The last line has **no trailing `\n`**.
- The body digest is part of the canonical message so HMAC binds the body without embedding the entire JSON payload in the canonical text.
- The `Authorization` header is assembled **after** computing the tag; the verifier parses claims and signature out of the header and reconstructs **these exact canonical bytes**.
- The HTTP authorization scheme itself grants no permissions; the backend still checks the principal against the order/tenant.

### What if more headers need to be signed?

If a system adds `X-Tenant-Id`, `If-Match`, or business-significant query parameters, those fields must also be bound by a **versioned** signing contract. If the backend acts on a client-supplied field **outside the signed message**, modifying it will leave the HMAC valid.

Never add or remove signed headers ad hoc on one side only. A new contract version requires synchronized client/verifier tests and limits on where older versions remain permitted during transitions.

## 7. In what order should the server parse and verify Authorization?

The verifier must not call `split(",")` and accept arbitrary formatting. It needs a **formal parser** enforcing length bounds, header counts, duplicate detection, scheme syntax, and value rules.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / Ingress
    participant V as HMAC Verifier
    participant K as Key Store
    participant N as Shared Nonce Store
    participant B as Backend
    C->>C: Serialize body and HMAC-V1 Authorization
    C->>G: HTTPS POST + signed fields + Authorization
    G->>G: Header/body size limits; reject duplicate Authorization
    G->>V: Request with trusted internal Host/target/body
    V->>V: Parse scheme/claims/tag; validate format and timestamp window
    V->>K: Lookup(env, clientId, keyId, audience)
    K-->>V: Key state + secret + principal
    V->>V: Rebuild canonical request from received HTTP
    V->>V: HMAC-SHA256, constant-time style tag comparison
    alt Invalid key or bad signature
        V-->>G: Reject authentication
        G-->>C: Error response
    else Valid signature
        V->>N: Atomic insert-if-absent(principal, nonce)
        alt Reused nonce or store unavailable
            V-->>G: Reject replay / fail closed
            G-->>C: Error response
        else Fresh nonce
            N-->>V: Inserted
            V->>B: Authenticated principal + body/request context
            B->>B: Authorization + idempotency + transaction
            B-->>G: Business response
            G-->>C: HTTPS response
        end
    end
```

### Critical verification checks

1. **HTTP parser/ingress:** exactly one `Authorization`; enforce length, header count, and body size limits; reject coalesced headers or invalid CR/LF/control characters. Handle Host/`:authority` consistently across HTTP/1.1 and HTTP/2.
2. **Format:** exact `HMAC-V1`, all five parameter names present and exact, no duplicates, strict quoting, 43-char Base64URL signature decoding to 32 bytes, 22-char Base64URL nonce decoding to 16 bytes, canonical re-encoding.
3. **Time policy:** reject timestamps too old or too far in the future relative to the server clock. This acts as an early filter; only after HMAC passes is the timestamp confirmed to have been signed by the key holder.
4. **Key lookup:** look up `(environment, clientId, keyId, audience)` and check owner/state/validity window; never search across tenants or let untrusted input pick the algorithm.
5. **Canonical request:** build from the **actually received** method, target, host, and raw body—never from a client-sent `canonical` string. Use parsed claims and canonicalize scheme/field names per contract.
6. **MAC:** compute HMAC-SHA256 with the right secret, decode the tag, and compare bytes with `MessageDigest.isEqual` (or an equivalent primitive). Valid syntax does not prove a valid MAC.
7. **Replay:** only after HMAC succeeds, record the nonce via **atomic insert-if-absent** in a shared store; reject duplicate nonces.
8. **Principal and authorization:** principal comes from the verified key record; backend enforces tenant/resource/action permissions and handles idempotency separately.

### Error responses and challenges

When a request lacks credentials or fails HMAC, an API may return **`401 Unauthorized`**; per HTTP semantics, a 401 response must include **`WWW-Authenticate`** with at least one challenge applicable to the resource. For a custom scheme, an example is:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC-V1 realm="orders-api"
Cache-Control: no-store
Content-Type: application/json

{"error":"authentication_failed"}
```

`403 Forbidden` applies when authenticated yet unauthorized per policy; some APIs use other codes for malformed formats or replays per contract. Never expose secrets, key existence, canonical requests containing sensitive data, or byte-level HMAC diagnostics in public errors. Never echo the raw `Authorization` header in responses.

## 8. Java 17+: creating and parsing HMAC-V1 Authorization

The code below is self-contained for the **serializer, parser, canonical request, and HMAC-SHA256**. It does **not** pretend to be a full HTTP authentication middleware: an HTTP adapter must still enforce duplicate header checks, trusted route/host, key lookup, timestamp/nonce checks, and separate authorization.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacAuthorizationV1 {
    private static final String TARGET = "/v1/orders";
    private static final String HOST = "api.example.test";
    private static final String CONTENT_TYPE = "application/json";
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();

    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern TS =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern SIG =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    // Scheme/parameter names are parsed case-insensitively per HTTP.
    // Values and separators must match the illustrative profile.
    private static final Pattern AUTH = Pattern.compile(
            "(?i:HMAC-V1) (?i:client)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:keyid)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:ts)=\"([1-9][0-9]{0,11})\", " +
            "(?i:nonce)=\"([A-Za-z0-9_-]{22})\", " +
            "(?i:sig)=\"([A-Za-z0-9_-]{43})\"");

    private HmacAuthorizationV1() {}

    public record RequestData(
            String method, String rawTarget, String effectiveHost,
            String contentType, String idempotencyKey, byte[] rawBody) {}

    public record Claims(
            String clientId, String keyId, String timestamp, String nonce) {}

    public record ParsedAuthorization(Claims claims, byte[] receivedTag) {}

    private static byte[] decodeCanonical(
            String text, Pattern format, int expectedLength) {
        if (text == null || !format.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid auth parameter");
        }
        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException badBase64) {
            throw new IllegalArgumentException("Invalid auth encoding");
        }
        if (raw.length != expectedLength ||
                !B64.encodeToString(raw).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return raw;
    }

    private static void validateClaims(Claims c) {
        if (c == null || c.clientId() == null ||
                !ID.matcher(c.clientId()).matches() ||
                c.keyId() == null ||
                !ID.matcher(c.keyId()).matches() ||
                c.timestamp() == null ||
                !TS.matcher(c.timestamp()).matches()) {
            throw new IllegalArgumentException("Invalid HMAC claims");
        }
        decodeCanonical(c.nonce(), NONCE, 16);
    }

    // Authorization header value after HTTP cardinality check.
    public static ParsedAuthorization parse(String headerValue) {
        if (headerValue == null || headerValue.length() > 512) {
            throw new IllegalArgumentException("Invalid Authorization");
        }
        Matcher m = AUTH.matcher(headerValue);
        if (!m.matches()) {
            throw new IllegalArgumentException("Invalid Authorization");
        }

        Claims claims = new Claims(
                m.group(1), m.group(2), m.group(3), m.group(4));
        validateClaims(claims);
        byte[] tag = decodeCanonical(m.group(5), SIG, 32);
        return new ParsedAuthorization(claims, tag);
    }

    private static String canonical(RequestData r, Claims c)
            throws GeneralSecurityException {
        if (r == null || !"POST".equals(r.method()) ||
                !TARGET.equals(r.rawTarget()) ||
                !HOST.equals(r.effectiveHost()) ||
                !CONTENT_TYPE.equals(r.contentType()) ||
                r.idempotencyKey() == null ||
                !ID.matcher(r.idempotencyKey()).matches() ||
                r.rawBody() == null || r.rawBody().length > 16384) {
            throw new IllegalArgumentException("Invalid signed request");
        }
        validateClaims(c);
        String bodyHash = B64.encodeToString(
                MessageDigest.getInstance("SHA-256").digest(r.rawBody()));

        return String.join("\n",
                "POST",
                TARGET,
                "host:" + HOST,
                "content-type:" + CONTENT_TYPE,
                "idempotency-key:" + r.idempotencyKey(),
                "auth-scheme:hmac-v1",  // Canonicalized scheme, signed
                "client:" + c.clientId(),
                "keyid:" + c.keyId(),
                "ts:" + c.timestamp(),
                "nonce:" + c.nonce(),
                "body-sha256:" + bodyHash);
    }

    private static byte[] mac(
            byte[] secret, RequestData request, Claims claims)
            throws GeneralSecurityException {
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] canonicalBytes = canonical(request, claims)
                .getBytes(StandardCharsets.UTF_8);
        return hmac.doFinal(canonicalBytes);
    }

    // Client: sign the finalized request first, then attach Authorization.
    public static String createAuthorization(
            byte[] secret, RequestData request, Claims claims)
            throws GeneralSecurityException {
        byte[] rawTag = mac(secret, request, claims);
        String sig = B64.encodeToString(rawTag);
        return "HMAC-V1 client=\"" + claims.clientId() +
               "\", keyid=\"" + claims.keyId() +
               "\", ts=\"" + claims.timestamp() +
               "\", nonce=\"" + claims.nonce() +
               "\", sig=\"" + sig + "\"";
    }

    // Verifier calls AFTER looking up the secret for (env, client, keyid).
    public static boolean verifyWithKey(
            byte[] storedSecret, RequestData request,
            ParsedAuthorization auth) throws GeneralSecurityException {
        if (auth == null || auth.claims() == null ||
                auth.receivedTag() == null ||
                auth.receivedTag().length != 32) {
            return false;
        }
        final byte[] expected;
        try {
            expected = mac(storedSecret, request, auth.claims());
        } catch (IllegalArgumentException invalidFields) {
            return false;
        }
        return MessageDigest.isEqual(expected, auth.receivedTag());
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        // Local demo: production does not generate a new key per request at verifier.
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);
        byte[] nonce = new byte[16];
        new SecureRandom().nextBytes(nonce);

        Claims claims = new Claims(
                "partner-17", "k2",
                Long.toString(Instant.now().getEpochSecond()),
                B64.encodeToString(nonce));

        RequestData request = new RequestData(
                "POST", TARGET, HOST, CONTENT_TYPE,
                "order-20261128-01",
                "{\"orderId\":\"O-42\",\"amount\":120000}"
                    .getBytes(StandardCharsets.UTF_8));

        String header = createAuthorization(secret, request, claims);
        ParsedAuthorization parsed = parse(header);

        if (!verifyWithKey(secret, request, parsed)) {
            throw new AssertionError("Valid Authorization rejected");
        }

        // Alter only the body while keeping Authorization with old sig.
        RequestData tampered = new RequestData(
                request.method(), request.rawTarget(),
                request.effectiveHost(), request.contentType(),
                request.idempotencyKey(),
                "{\"orderId\":\"O-42\",\"amount\":999999}"
                    .getBytes(StandardCharsets.UTF_8));
        if (verifyWithKey(secret, tampered, parsed)) {
            throw new AssertionError("Tampered body was accepted");
        }

        // Alter keyid while keeping old sig; this claim is protected by HMAC.
        String changedKeyId = header.replace(
                "keyid=\"k2\"", "keyid=\"k3\"");
        if (verifyWithKey(secret, request, parse(changedKeyId))) {
            throw new AssertionError("Changed key ID was accepted");
        }

        System.out.println("Authorization HMAC-V1 demo: PASS");
    }
}
```

### Proper usage in a real HTTP application

**Client:** build `RequestData` from method, target, Host, Content-Type, Idempotency-Key, and **finalized `byte[]` body**; create `Claims` using provisioned client/key IDs and a fresh timestamp/nonce; call `createAuthorization()` and put the output in **one** `Authorization` header. Then send the **exact signed bytes** over HTTPS.

**Server:** read all header instances from the HTTP parser to confirm `Authorization` appears only once; call `parse(headerValue)`. Use `claims.clientId` and `claims.keyId` solely to **look up the key candidate** within scope; check key state, audience, and time window; then build `RequestData` from the **actually received request**. Next call `verifyWithKey()`. Only when the tag matches does the verifier atomically record the nonce and bind the key record's principal into the context.

**Code boundaries:** this class does not yet check the timestamp against the server clock, record nonces in a store, perform key lookups, detect duplicate headers, validate HTTP framing/public host, or enforce authorization. `validateClaims` only checks timestamp/nonce **syntax**, not that a nonce is fresh or a timestamp is currently valid. Production applications require dedicated HTTP filters and persistence policies.

### Why not parse using `String.split(",")`?

In general HTTP authentication syntax, parameter values can be quoted-strings with escaping rules. A comma inside a quoted-string breaks `split(",")`. The `HMAC-V1` example **deliberately forbids** escapes and off-allowlist characters, using a **single full-string regex** to parse a strict grammar. When designing a more flexible scheme, use a proper standards-compliant authentication parser or grammar parser—**never** patch around with ad-hoc `split` branches.

## 9. Common mistakes when creating Authorization headers

| Scenario | Consequence | Fix |
|---|---|---|
| Client signs the **entire** header including `sig` | Self-referential signature; no clean single-pass flow | Sign scheme/claims and request separately; exclude `sig` from canonical input |
| Sending `key`/`secret` in Authorization | Exposes credential allowing unlimited forgery | Send only key ID, never raw secret |
| Sending only `client` and `sig` without timestamp/nonce | Vulnerable to request replay | Sign timestamp and nonce; enforce shared replay store |
| Converting raw binary `sig` directly into a Java String | Byte corruption or invalid characters | Encode as Base64URL/hex per contract |
| Client uses Base64 with `+`, `/`, `=` | Format fails unpadded Base64URL rules | Enforce exact alphabet, length, and re-encode check |
| Key ID left unsigned | Weak version/audience binding; key confusion risk | Include `keyid` and `client` in canonical request |
| Trusting unverified client ID as principal | Identity spoofing | Create principal only after MAC succeeds |
| Omitting `Idempotency-Key` when backend relies on it | Deduplication criteria can be altered without breaking tag | Sign business-critical headers |
| Signing only body without method/URI/Host | Signature can be replayed against wrong action or target | Canonical request must cover all meaningful fields |
| Signing then letting HTTP client re-serialize body | Digest mismatch or altered semantics | Serialize body once; sign the exact bytes transmitted |
| Falling back to `Bearer` when `HMAC-V1` fails to parse | Authentication downgrade | Endpoint/server controls scheme allowlist |
| Duplicate `Authorization` or duplicate parameters | Parser/gateway and backend pick different values | Reject right at ingress and parser |
| Failing to redact Authorization in logs | Leaks tag and client metadata; aids replay within window | Redact header; restrict logging of signed fields |
| Auto-following redirects to another authority | Credentials forwarded to unintended destination | Never forward Authorization to foreign origins; re-sign with controls |
| Proxy strips Authorization | Requests fail even when client signs properly | Configure transport to preserve header; verify at trust boundary |
| Skipping permission checks once signature verifies | Cross-tenant requests can cause harm | Enforce authorization by principal, action, and resource |

## 10. Proxy/gateway and Authorization trust boundaries

In a multi-hop architecture:

```mermaid
flowchart LR
    C["Client signs HTTP request"] --> G["CDN / Gateway<br/>TLS termination"]
    G --> V["HMAC verifier<br/>parse Authorization + HMAC"]
    V --> B["Backend<br/>authorization + idempotency"]
```

Transformations to account for:

- **Host/authority:** client signs `api.example.test`, yet gateway forwards to `orders.internal`. Verifier must sign the public authority **established by trusted ingress**, or verify before rewrites. Never blindly trust `X-Forwarded-Host` from clients.
- **Path/query:** proxies may strip prefixes, decode percent-encoding, or reorder queries. Define **where the signed request-target is captured**; never let the backend execute a different resource than what was verified.
- **Body:** gateways or frameworks may compress/decompress, parse and re-serialize JSON, or alter charset or trailing newlines. Under raw-body contracts, those cause HMAC mismatches or parser differentials.
- **Authorization:** reverse proxies may strip the header, another auth filter may inspect `Bearer` first, or multiple `Authorization` headers may be merged. Control cardinality and routing; backends must never trust client-supplied identity claims.
- **HTTP framing:** define the body digest target as **representation bytes after removing framing** (excluding chunk-size bytes), while handling `Content-Length`/`Transfer-Encoding` consistently to prevent request smuggling.
- **Identity propagation:** the verifier passes the principal via internal context/mTLS or a header **only the gateway can set**; strip/overwrite any client-injected `X-Authenticated-*` headers.

**Architectural point:** if the verifier lives at the gateway, block direct access to the backend. If the verifier sits behind the gateway, ensure signed fields (method, target, host, headers, body) and **Authorization** arrive **free of out-of-contract mutations**.

### Logging and privacy

Redact `Authorization` completely before logging requests. Even though a signature is a tag rather than a secret, it can **be replayed** within the timestamp window if the nonce has not yet been consumed, or abused in coordinated attacks. Never log shared secrets, raw bodies containing personal data, sensitive tenant info, or full canonical requests in production unless strictly necessary.

## 11. Replay, rotation, idempotency, and authorization

### 11.1. Anti-replay is a separate step after HMAC verification

A request with a valid Authorization header can still be captured and re-sent. If the verifier only checks HMAC, the tag stays unchanged when replaying the exact request.

- Sign `ts` and `nonce` in the canonical request.
- Check timestamp against the **server clock**, e.g., a ±300-second window; synchronize system clocks.
- Only **after the HMAC tag passes**, record `(principal/clientId, nonce)` via **atomic insert-if-absent** in a store shared across all replicas.
- TTL must cover the full time that timestamp remains acceptable, including requests arriving early in the window.
- Sensitive endpoints should **fail closed** if the nonce store is unavailable.

If a client retries with a **fresh nonce**, it produces a valid new request and signature. That is not a replay per the nonce store; the backend still needs a signed **Idempotency-Key** and database transaction to prevent creating duplicate orders when the first response is lost.

### 11.2. Key ID and rotation

The verifier uses `client` + `keyid` from the header to look up `(environment, clientId, keyId, audience)`. These values are untrusted prior to verification, yet drive the lookup. During rotation you can:

1. Provision a new key `k2` with a new secret for the client while keeping `k1` temporarily verifiable.
2. Have the client switch to generating Authorization with `keyid="k2"` and signing with the new secret.
3. Have the verifier accept permitted keys per policy while monitoring remaining `k1` traffic.
4. Revoke `k1` and synchronize cache/replica state to stop accepting tags computed with the old key.

Never reuse a key ID for a different secret and never try every secret when `keyid` is missing. If a secret is compromised, an attacker can sign **new** requests with fresh `ts`/`nonce`; the replay gate cannot mitigate key compromise—you must revoke and rotate.

### 11.3. Authentication does not equal access permission

A request bearing `Authorization: HMAC-V1 ...` whose tag matches `partner-17`'s key may still target `partner-42`'s order. The backend must verify that the **authenticated principal** has permission on the target order/tenant. Never treat self-declared `client` in Authorization as a role, never treat `Host` as proof of admin privileges, and never treat a signed request as blanket authorization.

## 12. Test matrix for signed Authorization headers

| Test | Input or action | Expected result |
|---|---|---|
| Happy path | Valid header format, right key, unchanged body/headers, fresh nonce | MAC passes, principal authenticated |
| Missing Authorization | No header present | Reject authentication |
| Duplicate Authorization | Two headers with same name, even different casing | Reject before parser |
| Wrong scheme | `Bearer ...` or `Basic ...` on an HMAC-V1-only endpoint | Reject; no fallback |
| Scheme case variation | `hmac-v1` instead of `HMAC-V1` | May pass under case-insensitive scheme; canonical scheme remains `hmac-v1` |
| Parameter case variation | `CLIENT` instead of `client` | May pass per parser rules; value unchanged |
| Wrong parameter order | Put `sig` before `nonce` | Reject per strict profile |
| Duplicate or missing param | Two `keyid` params or missing `ts` | Reject format |
| Undefined extra parameter | `alg="none"` | Reject; never negotiate insecure algorithms |
| Bad quoting/escaping | Missing quotes, commas, backslashes, control chars | Reject format |
| Nonce too short | Base64URL does not decode to 16 bytes | Reject |
| Noncanonical nonce | Decode then re-encode differs from original string | Reject |
| Padded signature | `sig` ends with `=` | Reject per unpadded Base64URL |
| Wrong tag length | Not 43 chars or does not decode to 32 bytes | Reject |
| Noncanonical tag | Pad bits allow multiple encodings for same MAC bytes | Reject |
| Alter `client` after signing | `partner-17` → `partner-42` | MAC mismatch or scope lookup fails |
| Alter `keyid` after signing | `k2` → `k1` | MAC mismatch or key state rejects |
| Alter timestamp/nonce | Keep old tag while mutating claims | HMAC fails |
| Alter method/URI/Host | Sign `POST /v1/orders` then send another target | HMAC fails or contract rejects |
| Alter raw JSON body | Change `amount` or whitespace after signing | HMAC fails due to body digest |
| Alter Idempotency-Key | Change key while keeping old Authorization | HMAC fails |
| Proxy strips header | Gateway deletes Authorization | Reject; fix infrastructure config |
| Header leaked on redirect | Automatically sends credentials to non-allowlisted host | Must not send; client re-signs with controls |
| Replay across two replicas | Two requests with same nonce and signature | At most one passes nonce gate |
| Revoked key | Valid HMAC under revoked `k1` | Reject per key lifecycle |
| Valid HMAC across tenants | Principal A targets resource B | Authn passes, authz denies |
| Retry with fresh nonce | Same Idempotency-Key, new signature | Business idempotency avoids duplicate orders |

The test suite must cover **unit tests** for serializer/parser/HMAC and **integration tests** across HTTP client, proxy/gateway, verifier, shared nonce store, and backend. Unit-testing `HmacAuthorizationV1` does not prove duplicate headers are blocked or that body/Host survive proxies unchanged.

### Tip for testing format separately from HMAC

To test the format validator, construct a signature string of 43 `A` characters (decoding to 32 `0x00` bytes). A string of 42 `A`s ending with `B` can decode to the **exact same bytes** under some Base64URL decoders that ignore pad bits. `decodeCanonical` in the example **rejects** that variant when re-encoding fails to match. This is a **format test** only, not a valid HMAC test for a request.

## 13. Practice exercise

The `orders-api` system receives `POST /v1/orders` from multiple partners over HTTPS behind an API gateway using HMAC-SHA256. Each partner has its own `clientId`, `keyId`, and shared secret; the verifier runs three replicas sharing a nonce store.

Design and implement:

1. **Wire contract:** specify `Authorization: HMAC-V1 ...` with exactly five parameters, quoting/comma/space rules, scheme and parameter casing, IDs, timestamp, nonce, and Base64URL signature.
2. **Canonical request:** bind method, raw request-target, public Host, Content-Type, Idempotency-Key, scheme `hmac-v1`, client/key ID, timestamp, nonce, and SHA-256 of raw body. Specify UTF-8/LF and explain why `sig` is omitted from the signed message.
3. **Java client:** serialize JSON once, generate timestamp and CSPRNG nonce, compute HMAC-SHA256 with `javax.crypto.Mac`, Base64URL-encode the tag, and assemble Authorization **after finalizing the request**.
4. **Java verifier:** enforce exactly one Authorization header, parse the strict profile, look up the key scoped to `(env, clientId, keyId, audience)`, check key status, build canonical bytes from the actually received request, and compare MACs with `MessageDigest.isEqual`.
5. **Replay protection:** validate timestamp within window; only after valid HMAC, atomically insert the nonce into the shared store; test replaying the same nonce across three replicas.
6. **Idempotency:** explain why retrying with a fresh nonce can still duplicate operations; use a signed Idempotency-Key bound to principal + operation payload.
7. **Proxy/gateway:** test Host rewrites, duplicate Authorization, Bearer fallback, body re-serialization, query normalization, and redirects to foreign hosts.
8. **Rotation:** transition `k1 → k2` with bounded overlapping verification; revoke `k1` and test stale caches.
9. **Authorization:** have partner A send a validly signed request targeting partner B's order; require the backend to deny based on resource permissions.

**Completion criteria:** learners demonstrate the full flow **canonical request bytes → HMAC tag → Authorization string** and its matching verification pipeline, proving the header carries no secret, metadata (except `sig`) is signed, no fallback bypass exists, replays are blocked, and principals do not gain blanket access to all resources.

---

## Key takeaways

In `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, creating the **Authorization header** is the step of **packaging scheme version, identity/key version, timestamp, nonce, and HMAC tag** after the client has finalized the HTTP request and computed its signature. The header carries **verification inputs for the server**, never the **shared secret**, and by itself does not prove authentication until the verifier checks the HMAC within scope. Sign the claims (excluding `sig`) alongside method, URI, headers, and body per contract; enforce strict format parsing, preserve data across proxies, and combine **anti-replay nonces, key rotation, idempotency, and authorization**.

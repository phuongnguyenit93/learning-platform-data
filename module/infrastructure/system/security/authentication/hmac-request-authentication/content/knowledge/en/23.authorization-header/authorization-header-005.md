# Timestamp field in the Authorization header for HTTP HMAC authentication

The **timestamp field** is the parameter carrying **the time at which the client signed the HTTP request**. When a protocol places the timestamp **directly inside the `Authorization` header**, the verifier must parse this exact field from the **HMAC credential**, include **that exact parsed value** in the canonical request, and check freshness against the **server clock**. Never read the timestamp from another header, divide milliseconds by 1000 automatically, fix ambiguous formats silently, or allow a proxy to alter the timestamp while still treating the signature as valid.

This lesson belongs to the **Authorization header** chapter, **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The module teaches request authentication via HMAC using a shared secret and a canonical request binding method, URI, and signed headers/body; practicing signature verification, anti-replay timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization. The focus here is the **location, syntax, parsing, and cryptographic binding of the timestamp field in the Authorization header**; the freshness check is the indispensable next step.

**Core message:** There is no single `Authorization: HMAC ...` format with a timestamp field universally used across all HTTP APIs. This lesson defines an **illustrative HMAC-V1 contract**; real systems must publish the auth scheme name, parameter names, encoding, signed components, clock policy, canonical format, and error handling **before deploying clients/verifiers**.

## 1. Learning objectives

After this lesson, you can:

1. Explain the roles of `Authorization` and `ts` (timestamp) in a custom HMAC authentication scheme.
2. Distinguish **an auth-param timestamp** from `Date`, `X-Timestamp`, or `X-Forwarded-Date`; never mix signed and non-signed sources.
3. Design timestamp syntax as **Unix epoch seconds, ASCII decimal, no leading zeros**, parse strictly, and handle overflow.
4. Prove why the timestamp must enter **canonical request bytes** to stop attackers from “refreshing” an old signature by editing text in `Authorization`.
5. Design a parser resilient against **duplicate Authorization, duplicate auth-params, commas inside quoted-strings, whitespace, control characters, and header smuggling**.
6. Practice Java 17: generate `Authorization: HMAC-V1 ...`, parse timestamp, check the `now-300 <= ts <= now+60` window, HMAC-SHA256, and nonce store.
7. Test clock skew, replay, key rotation, proxies/gateways, and post-authentication authorization.

## 2. How does the Authorization header carry the timestamp?

The `Authorization` header carries **credentials** according to an HTTP authentication scheme. A familiar example is `Authorization: Bearer ...`; for HMAC, an API can design a **custom scheme** containing client ID, key ID, timestamp, nonce, and signature.

This lesson's contract uses **a single `Authorization` field line** with illustrative syntax:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: HMAC-V1 client="partner-42", keyid="key-2026-11", ts="1795831200", nonce="00112233445566778899aabbccddeeff", sig="<base64-hmac-sha256-tag>"

{"orderId":"ord-123","amount":50000}
~~~

The `<base64-hmac-sha256-tag>` value is a **placeholder**; real requests replace it with standard padded Base64 of the full 32-byte HMAC-SHA256 tag (44 characters). Timestamp `1795831200` corresponds to **2026-11-28 02:00:00 UTC**, expressed in **Unix epoch seconds**.

In the example, `Authorization` uses **quoted** auth-params:

| Parameter | Example | Role |
| --- | --- | --- |
| `client` | `partner-42` | Identity hint for key lookup; **untrusted** before HMAC. |
| `keyid` | `key-2026-11` | Selects shared secret and key version policy. |
| **`ts`** | **`1795831200`** | **Client signing time; HMAC-bound and checked for freshness.** |
| `nonce` | `00112233445566778899aabbccddeeff` | Random value for replay guard, must be inside canonical. |
| `sig` | `<base64-tag>` | Signature sent in header; decoded to bytes before HMAC comparison. |

**`Authorization` is the name of the HTTP credential field, not a conclusion that the client has been granted permission.** The verifier knows the credential is valid only after checking HMAC, freshness, nonce, and key policy. The backend must still perform **authorization** over tenant, action, and resource.

### 2.1. Why put timestamp in Authorization instead of a separate header?

Both approaches can be designed securely **if the contract is explicit**:

~~~http
# Approach A — timestamp is an auth-param of Authorization:
Authorization: HMAC-V1 client="partner-42", keyid="key-2026-11", ts="1795831200", nonce="00112233445566778899aabbccddeeff", sig="<base64-tag>"

# Approach B — a different contract uses a separate header:
X-Timestamp: 1795831200
X-Signature: <base64-tag>
~~~

**Never mix A and B arbitrarily.** Under contract A, the verifier reads the timestamp **solely** from `ts` in `Authorization`. If a client also sends `X-Timestamp: 1795831300`, a proxy or middleware must never substitute that value for `ts`. Competing out-of-contract timestamp sources on protected endpoints should be rejected, or ignored per published policy and never used for verification.

The advantage of approach A is that credential metadata lives in one place; the trade-off is that an **auth-param parser is more complex** than a simple timestamp header and is prone to commas, quotes, duplicate params, or inconsistent proxy/framework scheme support. Simplicity/difficulty depends on the system — pick one contract and test across every hop.

### 2.2. Authorization syntax framework: scheme and auth-params

HTTP authentication lets a credentials field carry an **auth-scheme** and authentication data, typically as token68 or an auth-param list. In this contract:

~~~text
Authorization = "HMAC-V1" SP HMAC-parameters

HMAC-parameters (illustrative profile):
  client="...", keyid="...", ts="...", nonce="...", sig="..."
~~~

That **does not** mean a parser can extract values with `split(",")` on arbitrary Authorization headers. HTTP `quoted-string` can contain escaped commas or other constructs depending on the profile; a general parser must distinguish commas **inside** vs **outside** quoted-strings.

**Compatibility note:** HTTP defines auth-scheme names and auth-param names as **case-insensitive**. Hence a production parser supporting general auth-param syntax should normalize parameter **names** and reject duplicates post-normalization. To give the exercise fixed test vectors, the Java demo below accepts only **one narrow serialization**: `HMAC-V1` scheme is case-insensitive, yet **param names are lowercase**, one space follows the scheme, fixed ordering, one comma + one space between pairs, and no escaping inside values. That is a **strict profile specific to the illustrative API**, not a full RFC parser; for multi-client APIs, use an RFC-aware parser and canonicalize parsed values.

## 3. Timestamp field format: units, ASCII, and limits

The HMAC-V1 contract specifies:

~~~text
ts = Unix epoch seconds
wire value = ASCII decimal string
regex = [1-9][0-9]{0,18}
Java parsing = Long.parseLong(...)
timezone = UTC instant (no local timezone in the field)
~~~

| `ts` value | Meaning | Contract verdict |
| --- | --- | --- |
| `1795831200` | Canonical epoch seconds | Allow parse; proceed to HMAC/freshness. |
| `1795831200000` | Epoch milliseconds, wrong unit | May parse syntactically, yet **freshness rejects** as too far in future. |
| `01795831200` | Leading zero | **Reject format**, never silently normalize. |
| `+1795831200` | Plus sign | **Reject format**. |
| `-1795831200` | Negative number | **Reject format** per this profile. |
| `1795831200.0` | Decimal/fraction | **Reject format**. |
| `2026-11-28T02:00:00Z` | ISO-8601 rather than epoch seconds | **Reject format**. |
| `1795831200 ` | Space inside quoted value | **Reject format**, never `trim()`. |
| `9999999999999999999` | Exceeds `Long.MAX_VALUE` | **Reject parse**, never overflow/wrap. |
| Two `ts=...` params | Duplicate timestamp in one Authorization | **Reject immediately in parser**. |

**Reason for keeping a single representation:** Canonical HMAC signs **bytes**, not an abstract date-time value. `"1795831200"` and `"01795831200"` mean the same number yet are **different bytes**. If the client signs format A and the server parses and reprints format B, the HMAC result can differ—or worse, two parsers may pick two different sources.

### 3.1. Client timestamp and server verification time

The client generates `ts` **immediately before sending** the request. The server **does not trust the client's timestamp as the actual current time**: it reads `now` from a trusted server clock for comparison. That is why the timestamp must be **signed** and **separately checked for freshness**.

`Clock.instant()`/`Instant.now()` in Java gives a wall clock for a UTC instant; `System.nanoTime()` measures local elapsed time and **must not** be used as an epoch timestamp comparable across two machines. Local display time in Vietnam (UTC+7) does not alter the epoch seconds of the same `Instant`.

### 3.2. Distinguishing HTTP Date from a signed timestamp

`Date` in HTTP describes the message's origination date/time for HTTP semantics, whereas `ts` in an HMAC scheme is a **signed credential parameter**. They are not the same field and are not guaranteed to match across proxies/caches. Never substitute `Date` or `X-Forwarded-Date` for `ts` in HMAC-V1 verification, and never take a client-claimed HTTP header to “adjust” the server clock.

## 4. How does the timestamp sit inside the canonical request?

The example **HMAC-AUTHORIZATION-TS-V1** signing contract targets the endpoint:

~~~http
POST /v1/payments?currency=VND
Content-Type: application/json
Authorization: HMAC-V1 ...
~~~

The **canonical request** is a fixed sequence of lines:

~~~text
HMAC-AUTHORIZATION-TS-V1
POST
/v1/payments?currency=VND
audience:payments-api
client:partner-42
keyid:key-2026-11
ts:1795831200
nonce:00112233445566778899aabbccddeeff
content-type:application/json
body-sha256:<64-hex-lowercase>
~~~

This is a **teaching contract**, not a universal HMAC standard:

- Join lines with **LF byte 0x0A**, **no trailing LF**; encode string as **UTF-8**.
- Method `POST` and raw request target `/v1/payments?currency=VND` must match what the backend executes.
- Audience `payments-api` comes from server policy; never trust client-set `X-Forwarded-Host` headers.
- `client`, `keyid`, **`ts`**, `nonce` are **values taken from the parsed Authorization credential**, preserving exact characters after validation.
- `content-type` is the validated value from the request; `body-sha256` is lowercase hex of SHA-256 over the **actual received body bytes**, never hashing re-serialized JSON.
- `sig` is **excluded** from canonical, avoiding self-reference since the signature is computed **from** canonical.
- Timestamp and nonce are signed in the same transcript; the verifier must never compute HMAC over `ts` while checking freshness of a different timestamp.

~~~mermaid
flowchart TD
    A["Client: Authorization contains client,keyid,ts,nonce"] --> P["Parse and validate values"]
    B["HTTP method, raw target, Content-Type, body bytes"] --> C["Build UTF-8 canonical per contract"]
    P --> C
    K["Shared secret for client+keyid"] --> H["HMAC-SHA256"]
    C --> H
    H --> E["Base64-encode tag -> sig in Authorization"]
    E --> W["HTTP request sent to verifier"]
    W --> V["Parse single Authorization, independently build actual canonical"]
    V --> M["Recompute HMAC, compare full 32-byte tag"]
    M --> F["Freshness of signed ts + atomic nonce claim"]
~~~

### 4.1. What happens if an attacker alters only `ts`?

Suppose a request has an old timestamp `1795831200` and a valid tag. The attacker changes:

~~~text
ts="1795831200"  ->  ts="1795831201"
sig stays unchanged
~~~

The verifier will construct **different canonical bytes**; the recomputed HMAC will not match the received signature. **A new timestamp that has not been re-signed cannot refresh an old request.** If code has a branch where “timestamp comes from the newest header, HMAC from the old canonical”, that is a **logic vulnerability**, not an HMAC algorithm issue.

## 5. Parsing Authorization safely: one field, one timestamp

Because `Authorization` is a credential field, the parser and ingress must reject **ambiguous multiple security values**:

~~~http
Authorization: HMAC-V1 client="partner-42", keyid="key-2026-11", ts="1795831200", nonce="...", sig="..."
authorization: HMAC-V1 client="partner-42", keyid="key-2026-11", ts="1795831201", nonce="...", sig="..."
~~~

HTTP header names are **case-insensitive**. Two field lines of the same name **must not** reach the verifier with the gateway picking the first and the backend picking the last, or merging into one string and letting the parser pick. **Reject duplicate Authorization at trusted ingress before the framework loses source provenance.**

### 5.1. Duplicate auth-params in one Authorization

~~~http
Authorization: HMAC-V1 client="partner-42", keyid="key-2026-11", ts="1795831200", ts="1795831201", nonce="...", sig="..."
~~~

If a client sends two `ts` parameters, which parser picks the first and which picks the last? Never use `Map.put` to silently overwrite the old value and keep going. **Reject duplicate param names after case normalization**. Disallow two `sig`, two `client`, or two `keyid` params to avoid selecting the wrong credential/policy.

### 5.2. Commas, quoted-strings, and whitespace

An auth-param Authorization credential may use commas to separate name/value pairs. Do not write a general parser using `header.split(",")`: commas inside quoted-strings are not necessarily delimiters, and quoted-pair escapes must follow HTTP rules if supported by the API.

In the **illustrative HMAC-V1 profile**:

~~~text
HMAC-V1 client="...", keyid="...", ts="...", nonce="...", sig="..."
~~~

Values are restricted by dedicated alphabets, **containing no commas, inner quotes, backslash escapes, CR/LF, TAB, or Unicode**. Accepting only serialized strings matching the exact format keeps demo testing straightforward; a multi-client production API can use a standard HTTP auth-param parser, extract parsed values, and canonicalize them, yet **must never silently fix malformed timestamps via trim/lowercase/unit conversion**.

### 5.3. Pre-parse guards

- Enforce a total `Authorization` size limit at ingress; never attempt to parse a multi-megabyte field.
- Reject CR/LF, obs-fold, and control characters; never allow a proxy to **unfold** a malicious header into a valid-looking value.
- Never auto-convert `Authorization: Bearer ...` or `Basic ...` into HMAC; only policy-configured schemes apply.
- Never try multiple parsing strategies sequentially when a scheme fails; restrict client-triggered compatibility modes.
- Never log raw `Authorization`, especially signatures, client credentials, or metadata aiding replay. Use error codes like `malformed-auth`, `invalid-timestamp`, `signature-mismatch`, and a request ID.
- Watch out for merged headers, reverse proxies, lowercase HTTP/2 `authorization`, and differing frontend/backend interpretations.

## 6. Freshness: is the parsed timestamp still fresh?

Let:

~~~text
ts  = signed epoch seconds in Authorization
now = epoch seconds from verifier server clock
P   = pastWindowSeconds = 300
F   = futureToleranceSeconds = 60
~~~

Illustrative policy:

\[
\operatorname{fresh}(ts,now) \iff now-P\le ts\le now+F
\]

**Inclusive bounds:** timestamps equal to `now-300` or `now+60` are accepted for freshness. These numbers are **illustrative** and must be tuned to SLA, actual latency, clock skew, and threat model.

*Assume verifier clock = 2026-11-28T02:00:00Z, i.e., now=1795831200.*

~~~text
Past                              Present                   Future
1795830899  1795830900             1795831200       1795831260  1795831261
    FAIL       PASS                     PASS             PASS         FAIL
   (-301)     (-300)                     (0)             (+60)        (+61)
                [------------- freshness window ------------]
~~~

| `ts` | Offset `ts-now` | Freshness check |
| ---: | ---: | --- |
| `1795830899` | -301 seconds | **Reject** too old. |
| `1795830900` | -300 seconds | **Accept** exact lower bound. |
| `1795830901` | -299 seconds | Accept. |
| `1795831200` | 0 | Accept. |
| `1795831259` | +59 seconds | Accept. |
| `1795831260` | +60 seconds | **Accept** exact upper bound. |
| `1795831261` | +61 seconds | **Reject** too far in future. |

### 6.1. Why asymmetric?

A client sends a request before the server receives it due to network delay/queuing, so `pastWindow` is typically larger than `futureTolerance`. A client whose clock runs slightly fast can generate a timestamp **in the future**, hence allowing a small `F` instead of rejecting every `ts>now`. However, accepting future timestamps also **extends a request's maximum lifetime**, requiring a sufficiently long nonce TTL.

Never use `Math.abs(now-ts) <= 300` for a `P=300,F=60` policy: it allows requests **up to 300 seconds in the future**. Use two explicit bounds and check for overflow when computing `now-P` or `now+F`.

### 6.2. A valid timestamp does not mean a valid HMAC

An attacker can craft a credential with `ts=now`, a well-formatted `nonce`, and a 44-character Base64 signature. That **does not** mean the attacker knows the secret. The verifier must independently compute the full HMAC-SHA256 tag from canonical and compare **32 bytes** against the decoded tag using `MessageDigest.isEqual`, alongside checking active key state, audience/route policy, and freshness.

## 7. Nonce store after freshness: blocking verbatim credential replay

Given a valid `Authorization` request, an attacker can replay the **entire header**, method, URI, and body while the timestamp remains fresh. HMAC and freshness will still match. Therefore the nonce must be signed in the same canonical and recorded in an **atomic nonce store** after HMAC succeeds:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Untrusted proxy
    participant V as Verifier
    participant N as Shared nonce store
    C->>V: Credential ts=T, nonce=N, sig=S
    V->>V: HMAC + freshness PASS
    V->>N: Atomic claim(audience,client,N)
    N-->>V: CREATED
    P->>V: Replay exact Authorization ts=T, nonce=N, sig=S
    V->>V: HMAC + freshness still PASS
    V->>N: Atomic claim(audience,client,N)
    N-->>V: ALREADY_EXISTS -> Reject replay
~~~

**Never claim the nonce before HMAC** because an attacker could burn a legitimate request's nonce using a fake signature. The storage key should be scoped by **audience + authenticated client ID + nonce**, **not by key ID by default**, so a nonce cannot be re-claimed across key rotation. The store must support **atomic claim-if-absent** across replicas (e.g., Redis `SET key 1 NX PX ttl` or a SQL unique constraint), handling errors **fail closed**.

### 7.1. TTL from signed timestamp and freshness window

With `P=300,F=60`, timestamp `ts` can be accepted from `now=ts-60` to `now=ts+300`: a total of **360 seconds**.

If the nonce is claimed at the start of the window yet evicted after exactly **300 seconds**, a replay could slip through in the final 60 seconds. Retain the nonce until after:

~~~text
expiresAt > signedTimestamp + P
expiresAt = signedTimestamp + P + safetyMargin
~~~

Or set a conservative **relative TTL** `P+F+safetyMargin` from claim time, e.g. **370 seconds** with a 10-second margin depending on operational conditions. Ensure no early eviction, no lost writes on failover, and no two regions claiming the same nonce independently. Server clock skew/backward jumps break TTL assumptions, requiring NTP monitoring and clock-error handling policies.

### 7.2. Nonce is not an idempotency key

A legitimate business retry after a timeout may use a **new timestamp, new nonce, and new HMAC**, yet still represent the **same payment intent**. The nonce store only blocks **replay of the same nonce**; a **signed `Idempotency-Key`**, durable response outcome, and unique business reference are needed to avoid creating two transactions on retries with different nonces.

## 8. Java 17: parsing `Authorization`, checking `ts`, and verifying HMAC

The example below is a **self-contained program** `AuthorizationTimestampExample.java` on Java 17. It illustrates:

- Client generating timestamp from `Clock.instant().getEpochSecond()` and 16-byte nonce via `SecureRandom`.
- Building canonical method, raw target, parsed credential fields, Content-Type, and body digest; full 32-byte HMAC-SHA256; standard padded Base64.
- Generating **one** `Authorization` under the illustrative strict profile; verifier parses `ts` directly from the credential, with no fallback `X-Timestamp` header.
- Using `Long.parseLong` with syntax/overflow guards, inclusive asymmetric freshness, key lookup, `MessageDigest.isEqual`, and simulated atomic nonce claim.
- Testing altered timestamp without re-signing, duplicate auth-param, missing padding, replay, key rotation, and window boundaries.

**Scope:** `Request` is a record simulating pre-parsed input; **it is not a general HTTP server/parser**. Production servers must reject duplicate `Authorization` right at trusted ingress, properly handle auth-param grammar/profile and actual received method/URI/body, and use a key manager and an atomic shared nonce store with TTL/durability.

### 8.1. Complete program

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class AuthorizationTimestampExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String METHOD = "POST";
    private static final String TARGET = "/v1/payments?currency=VND";
    private static final String AUDIENCE = "payments-api";
    private static final String CLIENT = "partner-42";
    private static final String OLD_KEY = "key-2026-11";
    private static final String NEW_KEY = "key-2026-12";
    private static final String CONTENT_TYPE = "application/json";
    private static final long PAST = 300L;
    private static final long FUTURE = 60L;
    private static final long MARGIN = 10L;

    // Strict teaching profile: lowercase parameter names, fixed order,
    // quoted values without escapes, exactly comma+SP separators.
    // Scheme itself is matched case-insensitively per HTTP auth grammar.
    private static final Pattern AUTH = Pattern.compile(
        "^(?i:HMAC-V1) client=\"(?<client>[a-z0-9-]{1,40})\", " +
        "keyid=\"(?<key>[a-z0-9-]{1,40})\", " +
        "ts=\"(?<ts>[1-9][0-9]{0,18})\", " +
        "nonce=\"(?<nonce>[0-9a-f]{32})\", " +
        "sig=\"(?<sig>[A-Za-z0-9+/]{43}=)\"$"
    );

    record Fields(
        String client, String keyId, String ts,
        String nonce, String signature
    ) {}

    record Request(
        String method, String rawTarget, String contentType,
        String authorization, byte[] body
    ) {}

    record Key(
        String client, String keyId, byte[] secret,
        Instant activeFrom, Instant expiresAt, boolean revoked
    ) {}

    // Unit-test store ONLY. Real store must support shared atomic claim
    // and TTL + durability across nodes.
    static final class DemoNonceStore {
        private final ConcurrentHashMap<String, Long> expiry =
            new ConcurrentHashMap<>();

        boolean claim(String audience, String client, String nonce,
                long now, long expiresAt) {
            if (expiresAt <= now) {
                return false;
            }
            // Length-prefix avoids collisions between tuple components.
            String k = audience.length() + ":" + audience
                + client.length() + ":" + client
                + nonce.length() + ":" + nonce;
            AtomicBoolean created = new AtomicBoolean(false);
            expiry.compute(k, (key, previous) -> {
                if (previous != null && previous > now) {
                    return previous;
                }
                created.set(true);
                return expiresAt;
            });
            return created.get();
        }
    }

    static Fields parseAuthorization(String authorization) {
        if (authorization == null || authorization.length() > 512) {
            return null;
        }
        Matcher matcher = AUTH.matcher(authorization);
        if (!matcher.matches()) {
            return null;
        }
        return new Fields(
            matcher.group("client"), matcher.group("key"),
            matcher.group("ts"), matcher.group("nonce"),
            matcher.group("sig")
        );
    }

    static Long parseEpochSeconds(String ts) {
        if (ts == null || !ts.matches("[1-9][0-9]{0,18}")) {
            return null;
        }
        try {
            return Long.parseLong(ts);
        } catch (NumberFormatException overflow) {
            return null;
        }
    }

    static boolean fresh(long signedTs, long serverNow) {
        try {
            return signedTs >= Math.subtractExact(serverNow, PAST)
                && signedTs <= Math.addExact(serverNow, FUTURE);
        } catch (ArithmeticException overflow) {
            return false;
        }
    }

    static String bodySha256Hex(byte[] body)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(body)
        );
    }

    static byte[] hmac(byte[] secret, String message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(message.getBytes(StandardCharsets.UTF_8));
    }

    static String canonical(String method, String rawTarget,
            String contentType, Fields fields, String actualBodyHash) {
        if (!METHOD.equals(method) || !TARGET.equals(rawTarget)
            || !CONTENT_TYPE.equals(contentType)
            || fields == null || !CLIENT.equals(fields.client())
            || !(OLD_KEY.equals(fields.keyId())
                || NEW_KEY.equals(fields.keyId()))
            || parseEpochSeconds(fields.ts()) == null
            || !fields.nonce().matches("[0-9a-f]{32}")
            || actualBodyHash == null
            || !actualBodyHash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Invalid canonical fields");
        }
        return String.join("\n",
            "HMAC-AUTHORIZATION-TS-V1",
            method,
            rawTarget,
            "audience:" + AUDIENCE,
            "client:" + fields.client(),
            "keyid:" + fields.keyId(),
            "ts:" + fields.ts(),
            "nonce:" + fields.nonce(),
            "content-type:" + contentType,
            "body-sha256:" + actualBodyHash
        );
    }

    static byte[] decodeSignature(String encoded) {
        if (encoded == null ||
            !encoded.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] tag = Base64.getDecoder().decode(encoded);
            if (tag.length != 32 ||
                !Base64.getEncoder().encodeToString(tag)
                    .equals(encoded)) {
                return null;
            }
            return tag;
        } catch (IllegalArgumentException malformed) {
            return null;
        }
    }

    static String renderAuthorization(Fields f) {
        return "HMAC-V1 client=\"" + f.client()
            + "\", keyid=\"" + f.keyId()
            + "\", ts=\"" + f.ts()
            + "\", nonce=\"" + f.nonce()
            + "\", sig=\"" + f.signature() + "\"";
    }

    static byte[] randomSecret() {
        byte[] secret = new byte[32];
        RNG.nextBytes(secret);
        return secret;
    }

    static String randomNonce() {
        byte[] nonce = new byte[16];
        RNG.nextBytes(nonce);
        return HexFormat.of().formatHex(nonce);
    }

    static Request sign(byte[] secret, String keyId,
            String timestamp, String nonce, byte[] body)
            throws GeneralSecurityException {
        String digest = bodySha256Hex(body);
        Fields unsigned = new Fields(
            CLIENT, keyId, timestamp, nonce, ""
        );
        String text = canonical(
            METHOD, TARGET, CONTENT_TYPE, unsigned, digest
        );
        String wireTag = Base64.getEncoder().encodeToString(
            hmac(secret, text)
        );
        String authorization = renderAuthorization(new Fields(
            CLIENT, keyId, timestamp, nonce, wireTag
        ));
        return new Request(
            METHOD, TARGET, CONTENT_TYPE, authorization, body.clone()
        );
    }

    static Request signNow(byte[] secret, String keyId,
            Clock clientClock, String nonce, byte[] body)
            throws GeneralSecurityException {
        return sign(
            secret, keyId,
            Long.toString(clientClock.instant().getEpochSecond()),
            nonce, body
        );
    }

    static boolean verify(Request request, Map<String, Key> keyring,
            Clock serverClock, DemoNonceStore nonces)
            throws GeneralSecurityException {
        // Real ingress: reject multiple Authorization field lines BEFORE
        // the HTTP framework coalesces or selects a field value.
        if (request == null || request.body() == null
            || request.body().length > 65536) {
            return false;
        }
        Fields fields = parseAuthorization(request.authorization());
        if (fields == null) {
            return false;
        }
        Long ts = parseEpochSeconds(fields.ts());
        byte[] supplied = decodeSignature(fields.signature());
        if (ts == null || supplied == null) {
            return false;
        }

        Instant verifiedAt = serverClock.instant();
        long now = verifiedAt.getEpochSecond();
        if (!fresh(ts, now)) {
            return false;
        }
        final String message;
        try {
            String hash = bodySha256Hex(request.body());
            message = canonical(
                request.method(), request.rawTarget(),
                request.contentType(), fields, hash
            );
        } catch (IllegalArgumentException invalid) {
            return false;
        }

        Key key = keyring.get(
            fields.client() + ":" + fields.keyId()
        );
        if (key == null || key.revoked()
            || !fields.client().equals(key.client())
            || !fields.keyId().equals(key.keyId())
            || key.secret() == null || key.secret().length < 32
            || key.activeFrom() == null || key.expiresAt() == null
            || verifiedAt.isBefore(key.activeFrom())
            || !verifiedAt.isBefore(key.expiresAt())) {
            return false;
        }

        byte[] expected = hmac(key.secret(), message);
        if (expected.length != 32 ||
            !MessageDigest.isEqual(expected, supplied)) {
            return false;
        }

        // Claim nonce AFTER successful HMAC and timestamp freshness.
        final long expiresAt;
        try {
            expiresAt = Math.addExact(
                ts, Math.addExact(PAST, MARGIN)
            );
        } catch (ArithmeticException overflow) {
            return false;
        }
        return nonces.claim(
            AUDIENCE, fields.client(), fields.nonce(), now, expiresAt
        );
    }

    static Request withAuthorization(Request src, String authorization) {
        return new Request(
            src.method(), src.rawTarget(), src.contentType(),
            authorization, src.body()
        );
    }

    static Request withBody(Request src, byte[] changed) {
        return new Request(
            src.method(), src.rawTarget(), src.contentType(),
            src.authorization(), changed
        );
    }

    static void require(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    static void rfc4231Vector() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        String actual = HexFormat.of().formatHex(
            hmac(key, "Hi There")
        );
        String expected =
            "b0344c61d8db38535ca8afceaf0bf12" +
            "b881dc200c9833da726e9376c2e32cff7";
        require(expected.equals(actual), "RFC 4231 test vector");
    }

    public static void main(String[] args) throws Exception {
        rfc4231Vector();
        byte[] oldSecret = randomSecret();
        byte[] newSecret = randomSecret();
        Instant from = Instant.parse("2026-01-01T00:00:00Z");
        Instant until = Instant.parse("2027-01-01T00:00:00Z");
        Map<String, Key> keys = Map.of(
            CLIENT + ":" + OLD_KEY,
            new Key(CLIENT, OLD_KEY, oldSecret, from, until, false),
            CLIENT + ":" + NEW_KEY,
            new Key(CLIENT, NEW_KEY, newSecret, from, until, false)
        );
        Clock server = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"),
            ZoneOffset.UTC
        );
        long now = server.instant().getEpochSecond();
        byte[] body =
            "{\"orderId\":\"ord-123\",\"amount\":50000}"
                .getBytes(StandardCharsets.UTF_8);

        Request signed = signNow(
            oldSecret, OLD_KEY, server, randomNonce(), body
        );
        HttpRequest sample = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + TARGET))
            .header("Content-Type", CONTENT_TYPE)
            .header("Authorization", signed.authorization())
            .POST(HttpRequest.BodyPublishers.ofByteArray(signed.body()))
            .build(); // Do not send HTTP request over network.
        require(METHOD.equals(sample.method()), "HTTP method");
        require(parseAuthorization(
            signed.authorization()) != null, "Valid auth field parse");
        require(verify(signed, keys, server, new DemoNonceStore()),
            "Valid HMAC Authorization must pass");

        // Replace ts but keep sig: same fresh window, HMAC MUST fail.
        Request alteredTimestamp = withAuthorization(
            signed, signed.authorization().replace(
                "ts=\"" + now + "\"",
                "ts=\"" + (now + 1) + "\""
            )
        );
        require(!verify(
            alteredTimestamp, keys, server, new DemoNonceStore()),
            "Unsigned timestamp modification must fail HMAC");

        // Strict profile rejects duplicate params, extra chars and
        // other schemes even if a generic HTTP parser could parse them.
        require(parseAuthorization(
            signed.authorization().replace(
                ", nonce=", ", ts=\"1795831201\", nonce="
            )) == null, "Duplicate ts rejected");
        require(parseAuthorization(
            signed.authorization() + ", ts=\"1795831200\""
        ) == null, "Extra ts rejected");
        require(parseAuthorization(
            signed.authorization().replace(
                "HMAC-V1 ", "Bearer "
            )) == null, "Wrong scheme rejected");
        require(parseAuthorization(
            signed.authorization().replace(
                "ts=\"" + now + "\"",
                "ts=\"0" + now + "\""
            )) == null, "Leading zero rejected");
        require(parseAuthorization(
            signed.authorization().replace(
                "ts=\"" + now + "\"",
                "ts=\"" + now + " \""
            )) == null, "Whitespace in timestamp rejected");
        require(parseAuthorization(
            signed.authorization() + "\r\nX-Timestamp: " + now
        ) == null, "CRLF injection rejected");
        require(parseAuthorization(
            signed.authorization().replace(
                "sig=\"", "sig=\"bad-"
            )) == null, "Invalid Base64 alphabet rejected");
        require(parseEpochSeconds("9999999999999999999") == null,
            "Overflow timestamp rejected");

        // Full, correctly signed timestamp at boundaries is accepted.
        for (long offset : new long[] {-300L, +60L}) {
            Request boundary = sign(
                oldSecret, OLD_KEY, Long.toString(now + offset),
                randomNonce(), body
            );
            require(verify(
                boundary, keys, server, new DemoNonceStore()),
                "Inclusive freshness boundary " + offset);
        }
        for (long offset : new long[] {-301L, +61L}) {
            Request outside = sign(
                oldSecret, OLD_KEY, Long.toString(now + offset),
                randomNonce(), body
            );
            require(!verify(
                outside, keys, server, new DemoNonceStore()),
                "Reject time outside window " + offset);
        }

        // The same signed credential may be replayed while fresh;
        // shared nonce storage must allow only its first claim.
        DemoNonceStore replayStore = new DemoNonceStore();
        require(verify(signed, keys, server, replayStore),
            "First nonce claim");
        require(!verify(signed, keys, server, replayStore),
            "Exact credential replay must fail");

        // Rotation: same client/audience/nonce is not fresh in store
        // merely because the signature uses a new key.
        Fields oldFields = parseAuthorization(signed.authorization());
        Request rotatedSameNonce = sign(
            newSecret, NEW_KEY, Long.toString(now),
            oldFields.nonce(), body
        );
        require(!verify(
            rotatedSameNonce, keys, server, replayStore),
            "Rotation cannot reset nonce history");
        Request newNonceAndKey = sign(
            newSecret, NEW_KEY, Long.toString(now),
            randomNonce(), body
        );
        require(verify(
            newNonceAndKey, keys, server, replayStore),
            "New key with fresh nonce accepted");

        // Tampered body does not consume a valid nonce.
        DemoNonceStore bodyStore = new DemoNonceStore();
        byte[] tampered = body.clone();
        tampered[0] ^= 1;
        require(!verify(
            withBody(signed, tampered), keys, server, bodyStore),
            "Changed body must fail HMAC");
        require(verify(signed, keys, server, bodyStore),
            "Invalid HMAC must not burn nonce");

        // Revoked key fails even with a valid timestamp and signature.
        Map<String, Key> revoked = Map.of(
            CLIENT + ":" + OLD_KEY,
            new Key(CLIENT, OLD_KEY, oldSecret, from, until, true)
        );
        require(!verify(
            signed, revoked, server, new DemoNonceStore()),
            "Revoked key rejected");
        System.out.println(
            "PASS: Authorization ts parse, HMAC, freshness, replay"
        );
    }
}
~~~

### 8.2. Why does the demo parser use a strict regex?

`parseAuthorization` accepts only **one strict serialization** of HMAC-V1. It does not guess the scheme, drop quotes, alter parameter ordering, trim timestamps, or accept repeated params. This allows exact testing of **which bytes are signed** and how out-of-contract inputs behave.

For multi-client production, the parser must **fully interpret HTTP Authorization/auth-param grammar** and can accept valid variations in casing/parameter names/OWS. Choosing to accept additional variants is a **public protocol decision**, never silently patched in middleware. After parsing into a `Fields` structure, canonicalize **only per the signed contract**, never feeding the raw serialized Authorization (containing `sig`) into the HMAC itself.

### 8.3. Why must field `ts` be processed once?

`Fields.ts()` feeds both into `canonical()` and into `parseEpochSeconds()` and `fresh()`. The verifier has no code path taking one `ts` for HMAC and another `X-Timestamp` for freshness. This is a defense against **parser differentials**, especially across multiple proxies/HTTP versions.

### 8.4. Limitations of the illustrative code

- `Request` cannot detect **two Authorization field lines**. Production ingress must reject case-insensitive duplicates before collapsing to one `String`.
- The regex is only the **example's wire subset contract**, not a complete HTTP auth-param parser. Bound header size, handle quoted-strings/OWS, and test against real HTTP libraries.
- `DemoNonceStore` synchronizes only within one JVM, with no TTL cleanup/durability. Multi-replica servers must use a **shared atomic store** whose retention never evicts early.
- The keyring `Map` only simulates a key manager; real systems need client status, audience/route scope, revocation/rotation policy, secret management, and validity checks against server verification time.
- The code fixes method/target and Content-Type to avoid ambiguity. Real APIs must sign the full route/query/body representation that the backend actually processes.
- `verify` returns a boolean for learning purposes; real systems also need HTTP status codes, contract-compliant `WWW-Authenticate` challenges, rate limiting, monitoring, and data protection.
- The program simulates **authentication/replay**; **authorization, idempotency, and real payment processing are not implemented**.

## 9. Key rotation, freshness, and timestamp inside the same credential

When a client rotates from `key-2026-11` to `key-2026-12`, it still puts `ts` and `nonce` in the Authorization credential, constructs canonical with the new key ID, and computes HMAC with the new key's secret.

The server checks:

1. Scheme, client/key ID/timestamp/nonce/signature conform to contract.
2. Key lookup by client ID + key ID from a **trusted key store**, rejecting client-sent secrets or arbitrary algorithms.
3. Key is active, not revoked, and matches audience/route scope **at server verification time** per policy.
4. Timestamp is fresh per server clock; canonical and full HMAC tag match.
5. Atomic nonce store prevents **the same client/audience/nonce** from being reused under a different key ID.

**Never** use the client-chosen `ts` value as the timestamp deciding whether a key is still active in the example. Allowing backdating to before a key was revoked would let an attacker with an old key extend its privilege. A policy for offline signing and delayed verification requires an independent threat model and contract, never an “accept any signed timestamp” switch to ease rotation.

## 10. Proxy/gateway, HTTP versions, and Authorization semantics

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Untrusted external proxy
    participant G as Trusted ingress
    participant V as HMAC verifier
    participant N as Shared nonce store
    participant B as Backend
    C->>P: Authorization HMAC-V1 with ts, nonce, sig
    P->>G: May retry, rewrite, or add headers
    G->>G: Reject duplicate, malformed, oversized Authorization
    G->>V: Single parsed credential and actual received request bytes
    V->>V: Canonical + full HMAC + signed ts freshness
    alt Valid
        V->>N: Atomic claim(audience, client, nonce)
        alt New nonce
            N-->>V: CREATED
            V->>B: Verified identity and exact request
            B->>B: Authorization + idempotency
        else Replay
            N-->>V: ALREADY_EXISTS
            V-->>C: Reject
        end
    else Invalid signature / timestamp / key
        V-->>C: Reject authentication
    end
~~~

| Issue | Impact | Protection |
| --- | --- | --- |
| Proxy alters `ts` inside Authorization | Canonical differs, HMAC must fail | Parse a single source, sign timestamp. |
| Proxy adds `X-Timestamp` differing from `ts` | Two layers could check different values | Never fall back to out-of-contract headers. |
| Proxy merges two Authorization field lines | Wrong credential chosen or parser ambiguity | Reject duplicates before merge. |
| HTTP/2 lowercases `authorization` name | Valid case-insensitive header name | Use case-insensitive header name parser; values per contract. |
| Reverse proxy strips Authorization | Backend cannot verify credential | Configure forwarding accurately or verify at gateway with clear trust boundary. |
| Gateway verifies then backend accepts `X-Verified: true` from client | HMAC bypass or identity spoofing | Strip untrusted forwarded identity, authenticate internal hop, block direct backend access. |
| Proxy normalizes raw path/query | HMAC covers different action than backend executes | Verify semantically matching method/raw target at boundary. |
| Content encoding/body changed | Body digest changes | Use signed byte representation, no unspecified transforms. |
| HTTP auth challenge/caching | Caches/proxies may treat Authorization specially | Prevent shared caches from serving sensitive responses to wrong identities. |
| Client timestamp too far in future | Freshness fails despite valid HMAC | NTP, tight tolerance, and uniform policy across replicas. |

### 10.1. Authorization header does not mean business authorization

`Authorization` carries **authentication credentials**. A client holding a secret and signing a request properly still does not automatically have permission to transfer another tenant's funds. Only after HMAC/freshness/nonce does the backend use the authenticated identity for **RBAC/ABAC/ACL**, verifying action, tenant, resource, limits, and idempotency keys for side-effecting operations.

### 10.2. HTTP errors and WWW-Authenticate

Per HTTP semantics, an authentication-related **401 Unauthorized** response should include at least one appropriate **`WWW-Authenticate` challenge** so the client knows the scheme. A custom HMAC API might publish a challenge like `WWW-Authenticate: HMAC-V1 realm="payments-api"` and a generic error code; never reveal secrets or raw signatures. For an authenticated identity lacking permissions, `403 Forbidden` is usually more appropriate.

Never return errors detailed enough for external callers to enumerate existing/non-existing keys or infer key policy details. Internal logging may record `malformed-authorization`, `stale-timestamp`, `invalid-signature`, `duplicate-nonce`, and a request ID, yet must redact raw Authorization, canonicals containing sensitive data, and bodies.

## 11. Common misunderstandings about the timestamp field

| Implementation mistake | Why it is dangerous | Remedy |
| --- | --- | --- |
| Checking `Date` while HMAC signs `ts` | Uses two different timestamps, easily manipulated by proxy/client | Use only **parsed signed ts** for freshness. |
| Reading `X-Timestamp` if `ts` is missing | Creates an unsigned fallback/downgrade path | Reject credentials missing `ts`. |
| Auto-converting milliseconds to seconds | Unsigned normalization, two clients diverge on contract | Reject wrong units or define a separate contract version. |
| `trim()`, stripping leading zeros, parsing floats | Multiple representations for one value, canonical skew | Pin canonical ASCII decimal. |
| Using `split(",")` on general auth-params | Fails on quoted-strings/escapes and commas | Use an RFC-aware parser or explicit strict wire subset. |
| Allowing duplicate `ts` and picking the last param | Parser differential across hops | Reject duplicates after name normalization. |
| Putting full `Authorization` (including `sig`) in canonical | Creates a self-referential loop | Sign parsed parameters, excluding signature. |
| Signing `ts` yet freshness checks a different timestamp | Attacker can “refresh” old requests | Reuse **one parsed field** for canonical/freshness. |
| Checking timestamp only, skipping HMAC | Anyone can forge a fresh ts | Must recompute HMAC and compare full tag. |
| Checking HMAC only, skipping nonce | Replay exact request within window | Atomic nonce claim with sufficient TTL. |
| Including key ID in nonce namespace | Same nonce can pass across rotation | Scope nonce by client + audience, not key ID. |
| Unbounded header size | CPU/memory abuse, parser DoS | Enforce pre-parse limits and rate limits. |
| Logging raw Authorization | Exposes replayable credentials | Redact, log only error code and request ID. |
| Skipping authorization because Authorization header exists | Confuses authn with authz | Check tenant/action/resource permissions after authentication. |

## 12. Test matrix for timestamp in Authorization

Tests apply to **this lesson's strict HMAC-V1 profile**. For a real HTTP parser/ingress, add integration tests across reverse proxies, HTTP/1.1 ↔ HTTP/2, and client libraries.

| Case | Action / input | Expectation |
| --- | --- | --- |
| Happy path | Single HMAC-V1 Authorization, `ts=now`, valid full HMAC tag | Parse, HMAC, freshness, nonce PASS. |
| RFC 4231 | HMAC-SHA256 test vector key `0x0b`, message `Hi There` | Tag hex `b0344c61...2e32cff7`. |
| Missing Authorization | No credential | Reject authentication. |
| Wrong scheme | `Bearer ...` or `Basic ...` | Reject per HMAC-V1 contract. |
| Wrong param name | `timestamp=...` instead of `ts=...` | Reject under strict profile. |
| Duplicate `ts` | Two timestamps in same Authorization | Reject, pick neither first nor last. |
| Duplicate Authorization header | Two field lines same name, differing case | Reject at trusted ingress. |
| Timestamp leading zero | `ts="01795831200"` | Reject format. |
| Timestamp with plus sign | `ts="+1795831200"` | Reject format. |
| ISO/millisecond timestamp | `ts="2026-..."` or `ts="1795831200000"` | Reject format or freshness. |
| Timestamp overflow | 19 digits exceeding `Long.MAX_VALUE` | Reject parse. |
| Exact past boundary timestamp | `ts=now-300` | Freshness PASS if HMAC matches. |
| 1 second too old | `ts=now-301` | Reject freshness. |
| Exact future boundary timestamp | `ts=now+60` | Freshness PASS if HMAC matches. |
| 1 second too far in future | `ts=now+61` | Reject freshness. |
| Modify `ts` keeping signature | Change `ts=now` to `now+1` without re-signing | HMAC FAIL. |
| Modify nonce keeping signature | Change `nonce` | HMAC FAIL. |
| Signature missing `=` | 43-char Base64 instead of 44 | Reject strict signature encoding. |
| CR/LF injection | Add newline inside Authorization | Reject before/at parser, never unfold. |
| Unusual comma/quoted-string | Param contains comma or backslash out of profile | Reject in strict demo; production parser uses proper grammar. |
| Extra credential parameter | Add unknown field after signature | Reject or require explicit version/profile, never silently accept. |
| Body tampering | Edit JSON post-signing | HMAC FAIL, do not claim nonce. |
| Raw URI/query rewrite | Proxy alters path/query | HMAC/route policy fails. |
| Replay identical Authorization | Resend immediately with same ts/nonce/sig | HMAC and freshness still match; **nonce rejects**. |
| Retry fresh nonce | Re-sign same business input with new ts/nonce | HMAC/nonce may PASS; **idempotency** must still check. |
| Key revoked | Credential validly signed with revoked key | Reject per key policy. |
| Key rotation | New key ID, fresh nonce | Verify new key if active, no freshness exemption. |
| Rotation reusing nonce | New key yet nonce already claimed under old key | Nonce store rejects. |
| Proxy clock skew | Replica drifts by several seconds | Test catches skew divergence; needs NTP/monitoring. |
| Backend authorization denied | Valid credential for client lacking tenant permission | Authentication PASS, authorization DENY. |

### Self-check questions

1. Does `Authorization` carry credentials or mean the client is permitted every business action?
2. In this lesson's HMAC-V1, is timestamp taken from `ts` or `Date`/`X-Timestamp`? Why is fallback forbidden?
3. If `ts` in Authorization is changed without changing `sig`, what must happen when the verifier recomputes HMAC?
4. Why must `ts="01795831200"` be rejected even though it parses to the same number as `1795831200`?
5. Why must the parser reject two `Authorization` headers or two `ts` auth-params before the application picks one value?
6. With `P=300` and `F=60`, why must the nonce store retain entries potentially up to **370 seconds** if claimed at the start of the window?
7. Is comparing Base64 signatures as text as good as decoding 32 bytes and using `MessageDigest.isEqual`?
8. Does a client with a valid HMAC across key rotation automatically gain access to another tenant's payments?

## 13. Implementation checklist

- [ ] Publish exactly one HMAC auth scheme/profile and `Authorization` structure, parameter names `client`/`keyid`/`ts`/`nonce`/`sig`, and how parsed values are extracted.
- [ ] Use a trusted HTTP parser; reject **duplicate Authorization** and duplicate auth-params, merged fields, CR/LF, obs-fold, malformed quotes, and oversized headers.
- [ ] If using a general auth-param parser, properly handle case-insensitive names, quotes/escapes/OWS; never carelessly use `split(",")`.
- [ ] Timestamp lives in the **parsed credential**, canonical Unix epoch **seconds**; reject leading zeros, wrong units, plus signs, floats, and overflows.
- [ ] **Sign that exact `ts` in canonical**, never reading a different timestamp from `Date` or `X-Timestamp` for freshness.
- [ ] Build canonical from method, raw URI/query, audience, client/key ID, timestamp, nonce, Content-Type, and actual received body hash; standardize LF/UTF-8/encoding.
- [ ] Exclude `sig` from canonical itself; decode standard padded Base64 to full **32-byte** HMAC-SHA256 and use `MessageDigest.isEqual`.
- [ ] Select shared secret by client/key ID from trusted keyring, check active/revoked, algorithm, audience, scope, and route.
- [ ] Check freshness against **server clock**, policy `now-P <= ts <= now+F` with clear inclusive/exclusive bounds; monitor clock skew/NTP.
- [ ] After valid HMAC, claim nonce **atomically** in a shared store, namespaced by audience+client, with TTL beyond `signedTs+P+margin`.
- [ ] Never skip the replay guard due to cache hit/idempotency or because the HMAC credential was previously signed.
- [ ] Gateway and backend operate on the same signed request semantics; block direct bypasses and untrusted forwarded identity headers.
- [ ] Never log raw `Authorization` or sensitive secrets/bodies; return 401/403 and `WWW-Authenticate` per HTTP policy.
- [ ] Check **authorization** by client, tenant, action, resource and use **idempotency** for side-effecting retries with fresh nonces.
- [ ] Test timestamps -300/-301/+60/+61, modifying timestamp without re-signing, duplicate parser, key rotation, clock drift, HTTP/2 proxy, and replay.

**Conclusion:** **The timestamp field in the Authorization header** is part of the **HMAC credential**, and must be **parsed unambiguously, formatted in the exact unit/format, and bound inside the canonical request**. That the timestamp falls within the server's allowed window is only one condition: the server must still verify the full HMAC tag, key policy, and anti-replay nonce before granting access. Pick one signed timestamp source, prevent parser differentials across proxies/gateways, and never confuse authentication with business authorization.

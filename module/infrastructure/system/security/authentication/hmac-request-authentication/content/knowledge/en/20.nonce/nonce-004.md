# Nonce Length in HMAC Request Authentication

## Learning Objectives

After this lesson, you will be able to:

- Explain a **nonce** (*number used once*) in HMAC-signed requests and distinguish **byte length**, **actual random bits**, **encoded string length**, and **uniqueness within usage scope**.
- Select an explicit profile: **16 random bytes from a CSPRNG = 128 bits**, encoded as **unpadded Base64URL = 22 ASCII characters**; without confusing 22 characters with 22 random bytes.
- Estimate **collision** probability using the *birthday bound*, understand the limits of short nonces in high-throughput systems, and recognize what those probabilities do **not** prove.
- Write a Java client using `SecureRandom.nextBytes`, plus a format validator requiring exactly 16 decoded bytes and re-encoding to reject **noncanonical** Base64URL.
- Bind the **exact nonce string** into the canonical HTTP request and verify HMAC-SHA256 against the right client/environment key.
- Design a shared nonce store across verifiers, **atomic insert-if-absent** operations, anti-replay key scoping, and TTLs covering the entire timestamp window.
- Distinguish replay protection, retries/business idempotency, key rotation, and **authorization**; test duplicate nonces sequentially and concurrently across replicas.

**Context:** This lesson belongs to the **Nonce** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module covers designing HTTP request authentication with a **shared secret** and a **canonical request** spanning method, URI, headers, or body per signing contract, alongside verifying HMACs, anti-replay via timestamps/nonces, key rotation, proxy/gateway testing, and separating authentication from authorization. The central focus of this lesson is **Nonce length**: choosing, issuing, encoding, and validating **nonce size** as part of a secure HTTP protocol.

> The `X-*` headers and profile name `hmac-nonce-v1` are a **custom contract for hands-on practice**. No single nonce length is mandatory across all HMAC schemes; length must be evaluated against the threat model, request volume, lifetime, and nonce store design.

## 1. What is a Nonce and How Does Length Relate to Security?

A nonce is a value a client attaches to **each new request signing** so the server can detect reuse. In a server-to-server HMAC model, the client generates a nonce, **includes it in the HMAC input message**, and sends it with the signature to the verifier.

Example:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: <unix-seconds>
X-Nonce: <22-char-base64url>
X-Signature: <43-char-hmac-tag>

{"orderId":"O-42","amount":120000}
```

Strings in `<...>` are **placeholders** to be replaced with actual values. A nonce **is not a secret**: it travels on the wire, may appear in controlled metadata logs, and can be read by observers. Essential protection comes from the nonce being **signed** and the verifier **recording used nonces**.

### Three properties to separate

| Property | Question | Meaning |
|---|---|---|
| **Unpredictability** | Can outsiders predict the next nonce? | Tied to CSPRNG quality, **not just** character count |
| **Probabilistic collision resistance** | Will two new requests accidentally generate the same nonce? | Depends on entropy bits and number of generations in the same scope/window |
| **Replay detection** | Does the server remember accepted nonces? | Depends on a **shared atomic nonce store + TTL**, not solved merely by longer nonces |

If a client repeatedly sends `nonce="AAAAAAAAAAAAAAAAAAAAAA"`, the header has **exactly 22 characters** and decodes to 16 bytes of `0x00`, yet the value is **not random at all**. Valid format **does not prove entropy**. When a client reuses a nonce, the server must reject the second request under replay policy, even if both are signed with a valid secret.

### Nonces differ from timestamps

- **Timestamp** bounds the time window during which a request is considered.
- **Nonce** distinguishes individual request attempts inside that window.
- **HMAC signature** protects both nonce and timestamp so attackers cannot swap either while retaining the old tag.
- **Nonce store** ensures the same nonce is never accepted twice within the defined scope.

Thousands of legitimate requests per second can share the same timestamp; that is normal. Each of those requests still needs its **own nonce**—never use the timestamp as the nonce.

## 2. Nonce Length: 16 Bytes, 128 Bits, or 22 Characters?

Length should be specified first in **raw random bytes**, since those bytes determine the value space and collision probability. Text is merely the transport representation.

Profile `hmac-nonce-v1`:

```text
nonceBytes    = 16 bytes from CSPRNG
nonceEntropy  ≈ 128 bits if bytes are uniform and independent
nonceText     = Base64URL_NoPadding(nonceBytes)
nonceTextLen  = 22 ASCII characters
nonceHeader   = X-Nonce: <nonceText>
```

Why 22 characters?

- 16 bytes = **128 bits**.
- Base64 encodes every 3-byte group into 4 characters; 16 bytes equals 5 full 3-byte groups plus 1 remainder byte.
- 5 full groups → 20 characters; 1 remainder byte → 2 data characters.
- Unpadded Base64URL has **20 + 2 = 22 characters**.
- **Padded** Base64URL would be **24 characters**, ending in `==`; this profile **rejects** padding.

```text
16 raw bytes  --->  22 Base64URL chars (no padding)
             --->  24 Base64URL chars (with "==")
             --->  32 lowercase hex chars if hex is chosen
```

**22 Base64URL characters do not carry 132 bits of entropy.** Twenty-two characters span 132 encoded bit positions, yet with only 128 source data bits, the **4 pad bits in the final character must be 0**. That is why re-encoding is needed when validating format.

### Conversion table for commonly cited lengths

| Raw Nonce Bytes | Nominal Space | Unpadded Base64URL | Lowercase Hex |
|---:|---:|---:|---:|
| 8 bytes | 64 bits | 11 characters | 16 characters |
| 12 bytes | 96 bits | 16 characters | 24 characters |
| **16 bytes** | **128 bits** | **22 characters** | **32 characters** |
| 24 bytes | 192 bits | 32 characters | 48 characters |
| 32 bytes | 256 bits | 43 characters | 64 characters |

This is a **representation size** table; it does not assert every byte in a nonce has good entropy. If a client uses a predictable generator, **16 output bytes do not equal 128 bits of entropy**. Conversely, a UUID version 4 has a 16-byte layout yet only **122 random bits** due to fixed version/variant bits; one cannot claim UUIDv4 provides "128 random bits" just because it occupies 16 bytes.

### Compared with HMAC signature length

A common configuration mistake:

```text
X-Nonce:     22 Base64URL chars  -> 16 random bytes
X-Signature: 43 Base64URL chars  -> 32 HMAC-SHA256 tag bytes
```

**Nonces and HMAC tags are not the same kind of data.** A nonce is **generated by the client** for a fresh request, whereas an HMAC tag is **computed from the secret and canonical request bytes**. Never reuse `X-Signature` as a nonce, truncate a signature to 16 bytes, or take the first 22 characters of an HMAC tag assuming it is "random enough".

## 3. How Long Is Enough? Birthday Bound and Request Volume

If nonces are generated **independently and uniformly** over a space of `2^b` values (with `b` random bits), the probability of **at least one collision** after `n` generations is approximately:

\[
P(\text{collision}) \approx 1-\exp\!\left(-\frac{n(n-1)}{2\cdot 2^b}\right)
\]

When the probability is very small:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{b+1}}
\]

This is the **birthday bound**. Collision probability depends on the **number of nonces generated in the same space and retention interval**; hence `n` in the table represents the volume of nonces produced by requests sharing a scope while collisions must be avoided.

| Requests Generating Nonces in Same Scope | 64 bits | 96 bits | **128 bits** |
|---:|---:|---:|---:|
| 1 million (`10^6`) | Around `2.7 × 10^-8` | Around `6.3 × 10^-18` | **Around `1.5 × 10^-27`** |
| 1 billion (`10^9`) | Around **2.7%** | Around `6.3 × 10^-12` | **Around `1.5 × 10^-21`** |

The table assumes a CSPRNG producing independent/uniform outputs; these are **mathematical estimates**, not measurements from a specific deployment. For `10^9` 64-bit values, the `1-exp(-x)` formula yields roughly 2.7%; never blindly use the small-probability approximation when probabilities grow large.

### Interpreting collision risk properly

- An accidental collision **does not leak the HMAC shared secret**.
- With a proper nonce store, the second request carrying an existing nonce is **rejected as a replay**, causing an availability failure for a legitimate client.
- Without a nonce store, a 128-bit nonce still **does not stop** anyone from replaying the exact same request; timestamp and signature remain unchanged.
- If a client uses predictable nonces that **do not repeat within the TTL**, a replay store can still block replays; however, a **CSPRNG** is simpler, operationally safer, and reduces collisions and predictability.
- With multiple clients, scoping the nonce store by client/principal ensures collisions between two independent clients do not conflict in the same scope. Still, scope design must not leave gaps across key rotation or audiences.

For most server-to-server APIs, **16 CSPRNG bytes (128 bits)** is a practical profile with ample headroom. Special endpoints with different traffic/nonce lifetimes should calculate `n` from their threat model, measure storage performance, and pick size as a **versioned** decision; never inflate nonce length indefinitely as a substitute for a nonce store or rate limiting.

## 4. Generating Nonces Properly: CSPRNG Instead of "Long Enough Strings"

In Java, use `java.security.SecureRandom` and `nextBytes`:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class NonceGenerator {
    private static final SecureRandom CSPRNG = new SecureRandom();

    public static String newNonce() {
        byte[] raw = new byte[16];                // 128-bit output.
        CSPRNG.nextBytes(raw);                   // CSPRNG.
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(raw);            // Exactly 22 chars.
    }

    public static void main(String[] args) {
        String nonce = newNonce();
        if (nonce.length() != 22) {
            throw new AssertionError("Wrong nonce length");
        }
        System.out.println("Nonce length: " + nonce.length());
        // Never arbitrarily print production request nonces into logs.
    }
}
```

Criteria:

1. Allocate **16 bytes** and fill with a CSPRNG. `SecureRandom` should be initialized per runtime/environment configuration; never set a fixed seed for production nonces.
2. Use `Base64.getUrlEncoder().withoutPadding()` for **one** wire representation.
3. Generate a **separate nonce per new request**, right before canonicalization/signing.
4. Never use `System.currentTimeMillis()`, per-process counters, or `Random` as a replacement for `SecureRandom`.
5. Never concatenate `clientId`, timestamp, hostname, or thread ID and claim 128 bits of entropy merely because the string happens to be 22 characters long.
6. Do not rely on partner replicas/clients sharing CSPRNG state. Each side generates nonces from its own CSPRNG; the server **cannot tell from format alone** whether the client actually used a secure RNG.

### Common anti-patterns

```java
// WRONG/unsuitable for 128-bit random nonces.
String fromTime = Long.toString(System.currentTimeMillis());
String fromCounter = Long.toString(sequence++);
String fromPseudoRandom = Long.toString(new java.util.Random().nextLong());

// UUIDv4 may work in a DIFFERENT protocol, yet format/entropy differ:
// UUID.randomUUID().toString() is 36 chars with '-', not
// unpadded Base64URL of 16 arbitrary CSPRNG bytes as in this profile.
```

Not every cryptographic protocol requires nonces to be **secret or random**. Some protocols use unique counters by design. Yet for HTTP HMAC across many clients and nodes, **16 CSPRNG bytes + a shared nonce store** is far simpler than maintaining global counters and managing resets/restarts. Choosing a counter requires dedicated protocols for uniqueness, scoping, and crash recovery.

## 5. Wire Format Contract for 16-Byte Nonces

To keep clients and verifiers aligned when parsing, define `hmac-nonce-v1`:

| Rule | Requirement |
|---|---|
| Header | `X-Nonce`, **exactly one** occurrence in the HTTP request |
| Value | **22 characters** from alphabet `A-Z a-z 0-9 - _` |
| Encoding | **Unpadded Base64URL** |
| Decoded data | **Exactly 16 bytes** |
| Canonical encoding | Decode then re-encode must **match the original text verbatim** |
| Case | **Case-sensitive** value; never lowercase |
| Whitespace | No whitespace inside value under profile after specified HTTP parsing |
| Duplicate headers | Reject duplicate `X-Nonce`/`x-nonce`, even with identical values |
| Empty/missing value | Reject |
| Other formats | Hex, UUID strings, padded Base64, standard Base64, and percent-encoded nonces all rejected |
| Replay scope | By `(environment, audience, authenticated client/principal)`, not arbitrarily split by key ID |
| Store insertion timing | **After HMAC verification**, before business side effects |

Regex:

```text
^[A-Za-z0-9_-]{22}$
```

The regex checks only **alphabet and text length**. Decoding 16 bytes and re-encoding is necessary to check **pad bits**.

### Why does re-encoding matter?

Because 16 bytes leave 1 remainder byte in 3-byte Base64 grouping, the final Base64URL character carries only **2 top data bits**; the low 4 bits are bit-level padding and must be zero. Hence a canonical final character can only be **`A`, `Q`, `g`, or `w`**. This is a mathematical consequence of Base64URL for 16 bytes, **not a sign of a weak RNG**.

```text
16 all-zero bytes:
    canonical unpadded Base64URL:
    "AAAAAAAAAAAAAAAAAAAAAA"       // 22 'A' characters

A permissive decoder might let:
    "AAAAAAAAAAAAAAAAAAAAAB"       // wrong pad bits
decode to the same 16 bytes.
```

Re-encoding the decoded bytes yields the canonical string ending in `A`, differing from the received string ending in `B`; the verifier must reject it. `"AAAAAAAAAAAAAAAAAAAAAA"` is only a **format example**, not a good nonce for repeated use.

### Strict Java decoder

```java
import java.util.Base64;
import java.util.regex.Pattern;

public final class NonceFormat {
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();

    public static byte[] parse16ByteNonce(String text) {
        if (text == null || !NONCE.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid nonce format");
        }
        final byte[] decoded;
        try {
            decoded = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException("Invalid Base64URL");
        }
        if (decoded.length != 16 ||
                !ENCODER.encodeToString(decoded).equals(text)) {
            throw new IllegalArgumentException("Noncanonical nonce");
        }
        return decoded;
    }
}
```

**Never** compare nonce text against the expected HMAC tag. The nonce is **input metadata to both signing and the replay store**, whereas the signature is the 32-byte HMAC-SHA256 output compared via binary tag comparison.

## 6. Nonce Must Reside Inside the HMAC-Signed Canonical Request

Suppose a client sends:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-20261128-01
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: <current-unix-seconds>
X-Nonce: <nonce-22-char-base64url>
X-Signature: <signature-43-char-base64url>

{"orderId":"O-42","amount":120000}
```

Under contract `hmac-nonce-v1`, the canonical string lines are:

```text
hmac-nonce-v1
POST
/v1/orders
host:api.example.test
content-type:application/json
idempotency-key:order-20261128-01
x-client-id:partner-17
x-key-id:k2
x-timestamp:<current-unix-seconds>
x-nonce:<nonce-22-char-base64url>
body-sha256:<base64url-sha256-exact-raw-body>
```

**Byte-level rules**:

- Lines have a fixed order, separated by **LF** (`0x0A`), with no trailing newline.
- Canonical text is encoded in **UTF-8 without BOM**.
- Method and raw request-target are taken from the **actual HTTP request**; this profile accepts only `POST /v1/orders` with no query string.
- Host is the **public authority verified at trusted ingress**; never trust client-supplied `X-Forwarded-Host`.
- `Content-Type` and `Idempotency-Key` are signed because they govern parsing and retry handling.
- `X-Client-Id`, `X-Key-Id`, timestamp, **and nonce** all enter the signed message.
- Body hash = `Base64URL_NoPadding(SHA256(exactRawBodyBytes))`.
- Signature = `Base64URL_NoPadding(HMAC-SHA256(secret, UTF8(canonicalString)))`; it **never** appears inside the canonical string itself.

### What happens if the nonce is not signed?

Broken model:

```text
HMAC(K, method + path + bodyDigest + timestamp)
X-Nonce: omitted from HMAC data
```

An attacker records a valid request, swaps `X-Nonce` for a **fresh 22-character** string, and retains the old signature. Since HMAC does not depend on the nonce, the verifier sees a matching signature within the timestamp window while the nonce store sees an unused nonce. That is a **replay bypass** caused by **missing nonce binding in the MAC**.

When the nonce is signed, changing a single character after signing changes the canonical bytes and expected HMAC tag. The verifier rejects before recording the nonce.

### Should you sign raw nonce bytes or text?

Either can be designed securely **with an explicit byte-level contract**. This profile signs the **canonical Base64URL nonce text** as it appears in the header because:

1. ASCII text integrates cleanly into canonical lines.
2. Decode/re-encode enforces a single text representation for 16 bytes.
3. Client and verifier share one clear text value for both signing and nonce-store lookup.

Never let the client sign the text while the server decodes and calls `new String(randomBytes, UTF_8)` or re-hex-encodes for HMAC. Never silently lowercase nonces or permit both padded and unpadded forms, as those produce different signing messages.

## 7. Anti-Replay: Nonce Length Only Works Together with a Shared Atomic Store

A 128-bit nonce can still be replayed **verbatim** by an attacker. If the server does not persist accepted nonces, it cannot know the request was already processed.

```mermaid
sequenceDiagram
    autonumber
    participant C as HMAC Client
    participant G as Gateway
    participant V as HMAC Verifier
    participant K as Key Store
    participant N as Shared Nonce Store
    participant B as Backend
    C->>C: Generate 16 random bytes, Base64URL 22 chars
    C->>C: Put timestamp + nonce in canonical bytes, compute HMAC
    C->>G: HTTPS request + X-Nonce + X-Signature
    G->>V: Validate HTTP headers, target, body and public Host
    V->>V: Decode 16B nonce, 32B signature; validate time window
    V->>K: Lookup(env, clientId, keyId, audience)
    K-->>V: Active/verify-only key + principal + secret
    V->>V: Server-side canonical request + HMAC comparison
    alt Invalid key or HMAC
        V-->>G: Reject authentication
    else Valid HMAC
        V->>N: Atomic insert-if-absent(scope, nonce, TTL)
        alt Nonce exists / store error
            V-->>G: Reject replay / fail closed
        else Claim succeeded
            N-->>V: Claimed
            V->>B: Trusted principal + signed request context
            B->>B: Authorization + idempotency + transaction
            B-->>G: Business response
        end
    end
```

### What should the replay scope contain?

A nonce store key can represent:

```text
(environment, audience, authenticated-client-id, nonce)
```

When client `partner-17` has overlapping secrets `k1` and `k2`, **do not** split the nonce namespace by `keyId` in a way that lets a request signed by the same client replay across keys. If scoping by authenticated principal instead of client ID, ensure principal mapping is unambiguous and key ownership is verified.

- **Environment** separates sandbox/production.
- **Audience/service** binds where the request may be processed.
- **Client/principal** comes from the key record **after verification**, never trusting an unverified `X-Client-Id` claim as identity.
- **Nonce** is the validated 22-character Base64URL value, or another canonical representation of the 16 bytes used consistently.

Some systems use a **global nonce namespace** and stay replay-safe when implemented properly, yet that can consume more memory or cause accidental cross-client interference. Scope must align with **key rotation**, load balancing, and multi-region topology.

### Why must nonce writes be atomic?

Broken pattern:

```text
Replica A: GET nonce -> not found
Replica B: GET nonce -> not found
Replica A: SET nonce -> accepted
Replica B: SET nonce -> accepted   // same request processed twice
```

You must use an **atomic insert-if-absent with TTL** in a shared store. In Redis, the corresponding idea is `SET key value NX EX seconds`; in SQL, a unique constraint with an appropriate transaction. This is a **design description**, not a claim that any arbitrary Redis/SQL topology automatically guarantees safety across failovers, network partitions, or lost state.

**Mandatory rule:** nonce claiming happens only **after** a valid HMAC. Recording nonces before verification lets an attacker send a bad tag with a nonce to "pre-occupy" the nonce a real client intends to use, causing denial of service.

## 8. Timestamp Window and Nonce Retention Time (TTL)

Suppose the verifier uses timestamp `t` (Unix epoch seconds), server clock `now`, and a symmetric window **`W = 300` seconds**:

\[
now-W\leq t\leq now+W
\]

The nonce store must retain its marker **until a request with timestamp `t` can no longer be valid**. If a nonce is claimed when the request arrives at the **earliest** moment `now=t-W`, that same timestamp remains valid until **`now=t+W`**.

```text
Request timestamp:                   t
Server earliest valid arrival:       t-W
Server latest valid arrival:         t+W
Maximum validity span:               2W

With W = 300s:
t-300 --------- t --------- t+300
        total 600-second span
```

### The single-window TTL mistake

If the system claims a nonce at `t-300` with a TTL of only `300` seconds, the nonce vanishes around `t` while the request's timestamp stays valid until `t+300`. An attacker can replay the exact request during the second half and get accepted again.

With a **fixed TTL measured from claim time**, a safer rule in this profile is:

```text
nonceTTL >= 2*W + safetyMargin
         >= 600s + safetyMargin
```

For example, **605 seconds** in a lab with consistent clock/TTL policy and a 5-second margin. That is **not** guaranteed sufficient for every system: replica clock skew, TTL granularity, replication/failover, or retry latency may demand a larger margin.

**Alternative:** compute expiry from the timestamp's deadline, e.g., `t + W + margin`, using a uniformly trusted clock at the store; TTL must ensure the marker is never lost before every verifier replica rejects the request.

### Do longer nonces need longer TTLs?

Not directly. **Nonce length** governs collision probability; **TTL** governs how long a nonce is remembered to block replay. Growing from 16 bytes to 32 bytes **does not** compensate for an overly short TTL or a non-distributed nonce store. Conversely, larger TTLs force the store to hold more active nonces; size capacity using:

```text
active concurrent nonces ≈ valid requests per second * TTL (seconds)
```

For instance, one client sending `1000` requests/second with a `605`-second TTL requires retaining around **605,000 nonces** at steady state for that client, excluding key/metadata and overhead. That affects memory/cost and store architecture, **not** the math of 128-bit nonces.

## 9. Java 17+: Generating, Checking Length, and Verifying Nonces with HMAC

The following example illustrates a server-to-server profile for `POST /v1/orders`. The Java code focuses on **16-byte / 22-character nonces**, **canonical encoding**, **signed nonces**, and a **shared nonce store interface**. To show the correct security order, it includes scoped key lookup and HMAC tag comparison.

### 9.1. Self-contained Java example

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
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class NonceLengthHmacV1 {
    private static final String VERSION = "hmac-nonce-v1";
    private static final String HOST = "api.example.test";
    private static final String TARGET = "/v1/orders";
    private static final String AUDIENCE = "orders-api";
    private static final long CLOCK_WINDOW = 300L;
    private static final long NONCE_TTL_SECONDS = 605L;
    private static final long MAX_EPOCH_SECONDS = 253402300799L;

    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern TS =
            Pattern.compile("(?:0|[1-9][0-9]{0,11})");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern SIGNATURE =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();

    private NonceLengthHmacV1() {}

    // Generate 16 CSPRNG bytes -> 22 unpadded Base64URL characters.
    public static String newNonce(SecureRandom rng) {
        byte[] bytes = new byte[16];
        rng.nextBytes(bytes);
        return B64.encodeToString(bytes);
    }

    // Check text length, 16 raw bytes, and canonical pad bits.
    public static byte[] decodeNonce(String text) {
        return decodeCanonical(text, NONCE, 16);
    }

    private static byte[] decodeCanonical(
            String text, Pattern pattern, int exactBytes) {
        if (text == null || !pattern.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid Base64URL grammar");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException("Malformed Base64URL");
        }
        if (bytes.length != exactBytes ||
                !B64.encodeToString(bytes).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return bytes;
    }

    public record RequestSnapshot(
            String method, String rawTarget, String publicHost,
            String contentType, String idempotencyKey,
            String clientId, String keyId, String timestamp,
            String nonce, byte[] rawBody) {
        public RequestSnapshot {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing raw body");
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
        Optional<KeyRecord> find(
                String env, String clientId, String keyId, String audience);
    }

    // Production: shared atomic insert-if-absent + TTL, fail closed on error.
    public interface NonceStore {
        boolean claim(String scope, String nonce, long ttlSeconds);
    }

    private static long parseTimestamp(String text) {
        if (text == null || !TS.matcher(text).matches()) {
            throw new IllegalArgumentException("Bad timestamp format");
        }
        long t = Long.parseLong(text);
        if (t > MAX_EPOCH_SECONDS) {
            throw new IllegalArgumentException("Unsupported timestamp");
        }
        return t;
    }

    private static void validate(RequestSnapshot r) {
        if (r == null ||
                !"POST".equals(r.method()) ||
                !TARGET.equals(r.rawTarget()) ||
                !HOST.equals(r.publicHost()) ||
                !"application/json".equals(r.contentType()) ||
                r.idempotencyKey() == null ||
                !ID.matcher(r.idempotencyKey()).matches() ||
                r.clientId() == null ||
                !ID.matcher(r.clientId()).matches() ||
                r.keyId() == null ||
                !ID.matcher(r.keyId()).matches() ||
                r.rawBody().length == 0 ||
                r.rawBody().length > 16 * 1024) {
            throw new IllegalArgumentException("Invalid signed fields");
        }
        parseTimestamp(r.timestamp());
        decodeNonce(r.nonce());
    }

    public static byte[] canonicalBytes(RequestSnapshot r)
            throws GeneralSecurityException {
        validate(r);
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(r.rawBody());

        String canonical = String.join("\n",
                VERSION,
                "POST",
                TARGET,
                "host:" + HOST,
                "content-type:application/json",
                "idempotency-key:" + r.idempotencyKey(),
                "x-client-id:" + r.clientId(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),  // Exact validated Base64URL text.
                "body-sha256:" + B64.encodeToString(digest));

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(
            byte[] secret, RequestSnapshot r)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes(r));
    }

    // For client/tests; production server only verifies.
    public static String signForTest(
            byte[] secret, RequestSnapshot r)
            throws GeneralSecurityException {
        return B64.encodeToString(hmac(secret, r));
    }

    // Returns principal only when HMAC is valid and nonce was not yet claimed.
    public static Optional<String> authenticate(
            RequestSnapshot r, String signature, Clock clock,
            String serverEnvironment, KeyStore keys, NonceStore nonces)
            throws GeneralSecurityException {

        final byte[] receivedTag;
        try {
            validate(r);
            receivedTag = decodeCanonical(
                    signature, SIGNATURE, 32);
        } catch (IllegalArgumentException malformed) {
            return Optional.empty();
        }

        long t = parseTimestamp(r.timestamp());
        long now = clock.instant().getEpochSecond();
        if (now < 0 || now > MAX_EPOCH_SECONDS ||
                t - now < -CLOCK_WINDOW ||
                t - now > CLOCK_WINDOW) {
            return Optional.empty();
        }

        // client/key ID are untrusted; used only to look up candidate key.
        Optional<KeyRecord> candidate = keys.find(
                serverEnvironment, r.clientId(), r.keyId(), AUDIENCE);
        if (candidate.isEmpty()) return Optional.empty();

        KeyRecord k = candidate.get();
        if (!k.canVerify() ||
                !serverEnvironment.equals(k.environment()) ||
                !AUDIENCE.equals(k.audience()) ||
                !r.clientId().equals(k.clientId()) ||
                !r.keyId().equals(k.keyId()) ||
                k.principal() == null ||
                k.secret() == null || k.secret().length < 32) {
            return Optional.empty();
        }

        byte[] expectedTag = hmac(k.secret(), r);
        if (!MessageDigest.isEqual(expectedTag, receivedTag)) {
            return Optional.empty();
        }

        // Do not split nonce namespace by keyId: preserves across rotation.
        String scope = serverEnvironment + "|" + AUDIENCE +
                "|" + k.clientId();

        final boolean fresh;
        try {
            fresh = nonces.claim(scope, r.nonce(), NONCE_TTL_SECONDS);
        } catch (RuntimeException unavailableStore) {
            return Optional.empty(); // Fail closed; log operational error.
        }
        if (!fresh) return Optional.empty();

        return Optional.of(k.principal()); // Authentication, not authz yet.
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom rng = new SecureRandom();
        String nonce = newNonce(rng);
        if (nonce.length() != 22 ||
                decodeNonce(nonce).length != 16) {
            throw new AssertionError("Nonce format incorrect");
        }

        byte[] secret = new byte[32];
        rng.nextBytes(secret); // Demo provisioning.
        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"), ZoneOffset.UTC);

        RequestSnapshot r = new RequestSnapshot(
                "POST", TARGET, HOST, "application/json",
                "order-20261128-01", "partner-17", "k2",
                Long.toString(fixed.instant().getEpochSecond()),
                nonce,
                "{\"orderId\":\"O-42\",\"amount\":120000}"
                        .getBytes(StandardCharsets.UTF_8));

        KeyStore keys = (env, client, kid, audience) ->
                "production".equals(env) &&
                "partner-17".equals(client) &&
                "k2".equals(kid) &&
                AUDIENCE.equals(audience)
                ? Optional.of(new KeyRecord(
                    env, client, kid, audience, "partner-17", true, secret))
                : Optional.empty();

        // Single-process fixture only: no TTL, not shared across replicas.
        Set<String> used = ConcurrentHashMap.newKeySet();
        NonceStore store = (scope, value, ttl) ->
                used.add(scope + "|" + value);

        String sig = signForTest(secret, r);
        if (!"partner-17".equals(authenticate(
                r, sig, fixed, "production", keys, store).orElse(null))) {
            throw new AssertionError("Valid request rejected");
        }

        // Tag still matches, but nonce already claimed: must reject.
        if (authenticate(r, sig, fixed, "production",
                keys, store).isPresent()) {
            throw new AssertionError("Replay accepted");
        }

        // Modify nonce after signing, keep old tag: must reject HMAC.
        RequestSnapshot changedNonce = new RequestSnapshot(
                r.method(), r.rawTarget(), r.publicHost(),
                r.contentType(), r.idempotencyKey(),
                r.clientId(), r.keyId(), r.timestamp(),
                newNonce(rng), r.rawBody());
        if (authenticate(changedNonce, sig, fixed, "production",
                keys, store).isPresent()) {
            throw new AssertionError("Nonce tampering accepted");
        }

        for (String invalid : new String[] {
                "", "AAAAAAAAAAAAAAAAAAAAA",
                "AAAAAAAAAAAAAAAAAAAAAAA",
                "AAAAAAAAAAAAAAAAAAAAAA==",
                "AAAAAAAAAAAAAAAAAAAAAB"
        }) {
            try {
                decodeNonce(invalid);
                throw new AssertionError("Accepted invalid nonce: " + invalid);
            } catch (IllegalArgumentException expected) {
                // PASS.
            }
        }
        System.out.println("Nonce length + replay checks: PASS");
    }
}
```

### 9.2. What the code demonstrates

1. **Nonce generation:** 16 bytes from `SecureRandom` → 22 unpadded Base64URL characters.
2. **Nonce validation:** length/character-set regex, decodes to exactly 16 bytes, re-encoding matches input text.
3. **Signing the nonce:** `x-nonce:` + the validated nonce text enters UTF-8 canonical bytes protected by HMAC-SHA256.
4. **Separate signature:** HMAC-SHA256 returns a **32-byte** tag → 43 Base64URL chars, canonically decoded before comparing via `MessageDigest.isEqual`.
5. **Scoped key lookup:** looks up by `environment + clientId + keyId + audience`, verifies owner/state, constructs principal **only after** tag match.
6. **Timestamp window:** timestamp parsed in seconds against server clock, rejected outside ±300 seconds.
7. **Replay gate:** checks nonce store **after HMAC**, with a scope excluding key ID to hold across key rotation.
8. **Negative tests:** invalid nonce length, padding, invalid pad bits, nonce altered after signing, and replayed nonce.

### 9.3. What a production HTTP adapter must add

The code assumes `RequestSnapshot` is produced by a trusted HTTP adapter from the **actual received** request. The adapter must enforce:

- Exactly one `X-Nonce`, `X-Signature`, `X-Timestamp`, `X-Key-Id`, `X-Client-Id`, `Host`/`:authority`, and signed headers; reject duplicate or ambiguous values.
- Method/path/query, content type, content encoding, HTTP framing, and raw body bytes; never re-serialize the body after signing/verifying.
- Trusted public Host through proxies; never use client-supplied `X-Forwarded-Host` to select audience.
- Body size, header count/length, CPU/timeout, rate limits, and log redaction.
- Real key store/KMS, key state/rotation/revocation, a **multi-replica shared** nonce store with **atomic claim + TTL**, and failover handling.
- The backend consumes the verified principal/context and enforces **authorization** by resource/action/tenant. `authenticate()` in the example does not call an authorization service.

`ConcurrentHashMap.newKeySet()` in `main` is strictly a test fixture: it does not expire nonces, is not durable, and is not shared across processes. Running a multi-replica app with an in-process `Set` like this **fails** anti-replay requirements.

## 10. Easily Misunderstood Nonce Length Scenarios

### 10.1. Is picking 22 characters from a 64-char alphabet equivalent to 16-byte CSPRNG?

If you draw **22 characters** independently/uniformly from the 64-character Base64URL alphabet, the nominal space is `64^22 = 2^132`, which differs from **`2^128` raw bytes → canonical 22-char encoding**.

In the 16-byte Base64URL profile, the **4 pad bits in the final character are fixed to 0**. Thus not every arbitrary 22-character string is a canonical encoding of 16 bytes. A "nonce generator" generating 22 random characters directly can produce a string matching the regex that **fails canonical re-encoding**; the verifier must reject it.

**Right approach:** generate **16 random bytes first**, then Base64URL-encode them. Never invert the process.

### 10.2. Can a timestamp replace a nonce to save bytes?

No, unless the protocol is designed with another verified uniqueness mechanism. Many requests share the same timestamp second; using the timestamp as a nonce would either block the second legitimate request or force loosening replay protection. Signing only a timestamp without storing nonces lets an attacker replay the entire request within the same window.

### 10.3. Does a longer nonce prevent an attacker from replaying?

No. An attacker holding a verbatim copy of a request carrying a 256-bit nonce can still replay **that exact nonce**. Only a **nonce store** detects reuse. A longer nonce mainly makes **accidental collisions** less likely given sound generation, while the HMAC signature stops altering the nonce without knowing the secret.

### 10.4. What about a very long nonce without a nonce store?

There is no basis to stop replay of the same request. Including the nonce in HMAC proves only that the nonce value was not altered—**not whether it was already used**. Logging nonces does not substitute for an atomic claim.

### 10.5. What if a client restarts and resets its counter?

With a counter-based nonce lacking persistent state, a restart can repeat nonces. With a proper CSPRNG, each new request independently generates 16 bytes without relying on a counter; collisions remain theoretically possible yet exceedingly rare per the analysis above. Still, ensure the entropy/DRBG environment operates properly and never clone fixed RNG state across machines.

### 10.6. Should nonces be stored hashed in the store?

Storing a hash/encoded fingerprint can reduce exposure in logs/store keys, yet **that does not replace replay uniqueness**. If the hash is over-truncated, distinct nonces can collide and cause false rejections. When hashing, specify scope, hash length, collision policy, and full TTL clearly; never truncate a nonce to a few characters for use as a store key.

## 11. Replay, Retry, Key Rotation, and Authorization: Four Different Problems

### Replaying a signed request

- An observer resends the **entire request** including nonce, timestamp, and signature.
- Expected HMAC still matches.
- The nonce store must reject it because the nonce in scope has already been claimed.
- If the attacker delivers the copy before the legitimate request arrives, **first accepted claim wins**: the legitimate client may receive a duplicate-nonce error. Longer nonces do not eliminate this race/DoS vector; TLS, limiting traffic observation, and operational controls are necessary.

### Retrying after a timeout

- Client resends **identically**: duplicate nonce, typically rejected by the replay gate.
- Client generates a fresh nonce/timestamp and **re-signs**: the replay gate treats it as a new request.
- If order/payment creation already ran before the response was lost, the new request can cause duplicate side effects.
- Dedicated solution: a **signed `Idempotency-Key`** and an idempotency/transaction state store atomically bound to the principal and request payload.

A nonce is not an idempotency key, even though both look like "unique" strings. Nonces prevent **the same signed request from appearing again**; idempotency prevents **the same business action from executing multiple times**, even when requests carry fresh nonces.

### Key rotation

While a client transitions from `k1` to `k2`, the verifier may temporarily accept both per the key lifecycle. **The nonce namespace should not reset by key ID** for the same client/audience when doing so would open cross-key-version replay gaps.

- Look up secret by `(environment, clientId, keyId, audience)`.
- `keyId` is inside the canonical request.
- Revoked keys must be rejected immediately per policy even if the nonce is fresh and the HMAC matches under the old secret.
- When a secret is compromised, an attacker can generate **new random nonces and new signatures**. A nonce store does not protect against someone holding the secret; revoke/rotate keys, restrict permissions, and audit.

### Authentication and authorization

A legitimate client can sign a request with a 128-bit nonce attempting to modify another tenant's order. HMAC may match and the nonce may be fresh, yet the backend must verify that the **authenticated principal** is authorized for the actual **resource/action/tenant**. Never treat a long nonce or valid signature as a system-wide access pass.

## 12. Test Matrix for Nonce Length and Full Pipeline

| Test | Input or Behavior | Expected under `hmac-nonce-v1` |
|---|---|---|
| 16-byte CSPRNG | `SecureRandom.nextBytes(new byte[16])` then Base64URL | **22 characters**, decodes to **16 bytes** |
| 12-byte nonce | 16-char Base64URL | Format rejected |
| 8-byte nonce | 11-char Base64URL | Format rejected |
| 24-byte nonce | 32-char Base64URL | Format rejected |
| 32-byte nonce | 43-char Base64URL | Rejected by **nonce** format, even though 43 chars is signature length |
| 16-byte hex | 32-char hex | Format rejected |
| UUIDv4 text | `xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx` | Rejected; profile does not accept UUID text |
| Padded Base64URL | 24 characters ending in `==` | Rejected |
| Standard Base64 with `+`/`/` | Alphabet outside profile | Rejected |
| Base64URL with whitespace | `nonce + " "` or newline | Rejected after HTTP parsing per policy |
| Empty/missing nonce | Missing `X-Nonce` or value `""` | Rejected |
| Duplicate nonce header | Two `X-Nonce` headers even differing in header-name case | Rejected at HTTP adapter |
| Noncanonical pad bits | 21 `A`s followed by `B` | Rejected after decode → re-encode |
| Canonical zero nonce | 22 `A`s | **Passes format**, yet violates random-generation policy if used statically |
| Bad timestamp format | Milliseconds, leading zero, ISO string | Rejected per timestamp profile |
| Nonce altered after signing | Client signs A, attacker changes `X-Nonce` to B | **HMAC mismatch** |
| Signature altered | Modify only tag, keep nonce | HMAC mismatch |
| Single-use nonce | First valid request/tag/nonce | Claim succeeds; proceeds to backend if authz passes |
| Sequential replay | Resend exact request with same nonce | Rejected at replay gate |
| Dual-replica replay | Two concurrent requests with same principal/nonce | **At most one** atomic claim succeeds |
| Overly short TTL | Claim at `now=t-W`, replay near `t+W` | Test must expose replay gap |
| Retry with new nonce | Same `Idempotency-Key` and payload, new timestamp/nonce/tag | Replay gate can pass; business idempotency prevents duplicate |
| Cross-client duplicate | Two clients accidentally pick same nonce string | Handled per published scope; do not conflate two principals |
| Key version change | Same client rotates from `k1` to `k2` | Nonce namespace stays consistent across rotation |
| Revoked key | Valid HMAC computed with old secret | Rejected by key state |
| Host/path/body rewrite | Proxy modifies signed field | Rejected or MAC mismatch; never misroute |
| Backend bypass | Client spoofs internal principal header | Cannot bypass verifier |
| Valid HMAC, wrong tenant | Legitimate client targets unauthorized resource | Authn passes; **authz denies** |

### Probabilistic tests do not prove entropy

A unit test observing 10,000 **distinct** generated nonces does not prove a CSPRNG has 128 bits of entropy. A counter generator also emits 10,000 distinct strings. Functional tests should verify **byte length, encoding, grammar, duplicate/replay behavior, and the RNG source used in implementation**; verifying DRBG/provider/entropy belongs to security architecture and operations, not a handful of test assertions.

### Testing at three levels

1. **Unit:** generate 16 bytes, decode 22 chars, reject padded/noncanonical/31-char hex, verify nonce tampering causes HMAC mismatch.
2. **Integration:** shared nonce store with atomic unique claims and TTL; real concurrency across multiple processes/replicas, testing store unavailability and clock skew.
3. **End-to-end:** HTTP client → CDN/gateway → verifier → backend; header cardinality, Host/`:authority`, URI/body canonicalization, key rotation, authz/idempotency. Passing HMAC in a unit test does not prove requests are handled safely across proxies.

## 13. Hands-On Exercise: Choosing Nonce Length for a Multi-Partner API

An `orders-api` system serves multiple server-to-server clients calling `POST /v1/orders`. Each client uses HMAC-SHA256 with its own secret; the verifier runs three replicas across two deployment regions behind an API gateway. Timestamps are signed and accepted within a `±300`-second window; the nonce store is shared, and keys rotate from `k1` to `k2`.

**Implementation requirements:**

1. **Lock format:** choose **16 CSPRNG bytes → 22 unpadded Base64URL characters**. Write a table distinguishing 16-byte nonce, 128 bits, and 32-byte / 43-char HMAC tag.
2. **Probability rationale:** compute approximate birthday collisions when a client generates `10^6` and `10^9` nonces within the same scope. Compare 64/96/128 bits and explain why collisions impact availability rather than enabling HMAC forgery.
3. **Write Java generator:** use `SecureRandom.nextBytes` with `byte[16]` and encode unpadded Base64URL; never substitute `Random`, timestamps, or arbitrary UUID text.
4. **Write strict parser:** require exact 22 ASCII chars, decode to exact 16 bytes, re-encode Base64URL and compare text to reject noncanonical pad bits. Test `22 'A's` and `21 'A's + 'B'`.
5. **Write canonical request:** include version, method, real URI, trusted Host, signed headers, timestamp, **nonce**, raw-body SHA-256, LF/UTF-8. Prove changing the nonce post-signing makes HMAC fail.
6. **Use scoped KeyStore:** look up `(env, clientId, keyId, audience)` and key state before comparing the 32-byte HMAC tag; create principal **only after verification**.
7. **Design NonceStore:** key namespace by client/principal and environment/audience, atomic claim, minimum TTL `2W + margin` if fixed from claim time; do not split by key ID creating gaps across rotation.
8. **Test races:** have two verifiers concurrently claim the exact same nonce, ensuring at most one proceeds to the backend. On nonce store errors, policy must **fail closed**.
9. **Test gateway:** duplicate `X-Nonce`, malformed header size, proxy changing method/Host/path/body, or spoofed forwarded headers. Never let client-supplied authentication context bypass checks.
10. **Business scenario:** resend a request with an old nonce, then retry with a fresh nonce and the same `Idempotency-Key`; explain how the replay gate and idempotency service differ. Test a validly signed principal accessing another tenant's order.

**Completion criteria:** demonstrate **16 random raw bytes → canonical 22-char Base64URL → HMAC-signed nonce → strict server decode/verify → atomic claim within TTL → authorization**. Learners must be able to explain why merely growing nonces from 16 to 32 bytes **cannot replace** storing used nonces or protecting compromised keys.

---

## Key Takeaways

In `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, **Nonce length** must be measured in **raw random bytes and entropy**, not merely visible character count. A common, easily testable profile is **16 bytes from a CSPRNG = 128 random bits**, carried as **unpadded Base64URL of exactly 22 characters**. The verifier checks decoding to **exactly 16 bytes** and canonical encoding, places the **nonce string inside the HMAC canonical request**, and only **after a valid HMAC** claims the nonce via a **shared atomic store whose TTL spans the entire timestamp window**. Good length lowers collisions; true anti-replay still requires **state**, and a complete system still requires key rotation, proxy/gateway consistency, idempotency, and **authorization**.
